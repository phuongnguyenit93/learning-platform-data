# Độ tương đồng khác xác suất câu trả lời đúng

Trong ứng dụng **SPRING_AI_RAG**, bộ truy xuất vector tìm các đoạn tài liệu có biểu diễn embedding gần với câu hỏi. Kết quả thường được sắp xếp theo similarity hoặc distance score. Một đoạn có điểm tương đồng cao cho biết biểu diễn của nó gần với truy vấn theo metric và cấu hình đang dùng. Điểm đó **không phải xác suất rằng câu trả lời do mô hình tạo ra là đúng**.

Sự khác biệt này rất quan trọng khi thiết kế ngưỡng truy xuất, đánh giá RAG và quyết định lúc nào ứng dụng nên trả lời hoặc từ chối. Một đoạn có thể rất gần về chủ đề nhưng sai đối tượng, sai phiên bản, thiếu điều kiện hoặc không chứa bằng chứng trực tiếp. Chat model cũng có thể diễn giải sai một đoạn phù hợp. Ngược lại, một đoạn có điểm thấp hơn vẫn có thể chứa chi tiết quan trọng mà câu hỏi diễn đạt bằng từ ngữ khác.

Bài học này giải thích ý nghĩa của similarity score, cách đọc các metric phổ biến, vì sao không thể coi điểm truy xuất là confidence của câu trả lời và cách hiệu chỉnh ngưỡng bằng dữ liệu đánh giá.

## 1. Similarity score đo điều gì?

Embedding model biến câu hỏi và đoạn tài liệu thành các vector. Bộ truy xuất so sánh các vector bằng một metric, sau đó xếp hạng các đoạn theo mức gần nhau.

Ví dụ, câu hỏi “Làm sao xác minh chữ ký webhook?” có thể tìm được đoạn “Máy chủ cần kiểm tra chữ ký của thông báo callback trước khi xử lý giao dịch”. Hai câu dùng từ khác nhau nhưng có ý nghĩa gần nhau, nên embedding có thể đặt chúng gần nhau trong không gian vector.

Similarity score trả lời một câu hỏi hẹp: **vector của đoạn này gần vector truy vấn đến mức nào theo cách đo đang được cấu hình?** Nó không tự trả lời các câu hỏi sau:

- Đoạn có nói về đúng sản phẩm, loại dữ liệu, tenant hoặc môi trường không?
- Nội dung có còn hiệu lực ở thời điểm được hỏi không?
- Đoạn có hỗ trợ trực tiếp kết luận cần đưa ra không?
- Nguồn có thẩm quyền và đáng tin cậy không?
- Chat model có diễn giải đúng đoạn và dẫn nguồn chính xác không?
- Toàn bộ câu trả lời cuối cùng có đúng hay không?

Một kết quả truy xuất gần về ngữ nghĩa là ứng viên để xem xét. Nó chưa phải bằng chứng đủ để kết luận.

## 2. Phân biệt similarity, distance, relevance và correctness

Các khái niệm này có liên quan nhưng đo những thuộc tính khác nhau:

| Khái niệm | Ý nghĩa | Điều không thể suy ra |
|---|---|---|
| Similarity score | Mức tương đồng giữa vector truy vấn và vector tài liệu theo metric | Xác suất câu trả lời đúng |
| Distance score | Khoảng cách giữa hai vector; thường nhỏ hơn nghĩa là gần hơn | Mức đầy đủ hoặc thẩm quyền của bằng chứng |
| Relevance | Mức phù hợp của tài liệu với câu hỏi theo đánh giá nghiệp vụ | Tài liệu chắc chắn hỗ trợ kết luận |
| Evidence sufficiency | Bằng chứng có đủ để trả lời đúng câu hỏi trong phạm vi yêu cầu không | Chat model chắc chắn sử dụng bằng chứng đúng |
| Answer correctness | Câu trả lời cuối cùng có đúng theo nguồn chuẩn và điều kiện áp dụng không | Chất lượng retrieval luôn tốt trên mọi câu hỏi |

Ví dụ, người dùng hỏi “Thời hạn lưu hồ sơ khách hàng là bao lâu?”. Hệ thống tìm thấy đoạn “Nhật ký ứng dụng được lưu trong 30 ngày”. Hai nội dung cùng liên quan đến lưu trữ và thời hạn, nên điểm tương đồng có thể cao. Nhưng đối tượng khác nhau: nhật ký ứng dụng không phải hồ sơ khách hàng. Nếu mô hình trả lời “30 ngày”, kết quả sai dù retrieval đã tìm thấy một đoạn có liên quan.

Cũng có trường hợp đoạn tài liệu chứa đúng thông tin nhưng điểm similarity không đứng đầu do câu hỏi dùng thuật ngữ khác, tài liệu viết tắt hoặc embedding model chưa biểu diễn tốt miền dữ liệu. Vì vậy, không nên chỉ dựa vào một con số để quyết định tài liệu có được dùng hay không.

## 3. Điểm số phụ thuộc metric và cách triển khai

Không phải mọi vector store hoặc embedding model đều sử dụng cùng một cách tính và biểu diễn điểm. Cần hiểu metric trước khi diễn giải điểm số.

### 3.1. Cosine similarity

Cosine similarity so sánh góc giữa hai vector:

cosine(a,b) = (a · b) / (||a|| × ||b||)

Với vector khác 0, giá trị toán học thường nằm trong khoảng từ -1 đến 1. Giá trị càng lớn thường biểu thị hướng vector càng gần nhau. Tuy nhiên, phạm vi điểm thực tế còn phụ thuộc đặc tính embedding, chuẩn hóa vector và cách adapter trả kết quả.

Cosine similarity chú trọng hướng của vector hơn độ lớn. Nó thường được dùng trong tìm kiếm ngữ nghĩa, nhưng không có ngưỡng chung áp dụng cho mọi mô hình hoặc mọi kho dữ liệu.

### 3.2. Dot product

Dot product là tích vô hướng:

dot(a,b) = Σᵢ aᵢ × bᵢ

Nếu vector đã được chuẩn hóa về độ dài 1, dot product tương đương cosine similarity. Nếu không, độ lớn vector cũng ảnh hưởng đến kết quả. Vì vậy, điểm dot product của hai cấu hình có cách chuẩn hóa khác nhau không thể so sánh trực tiếp.

### 3.3. Euclidean distance

Euclidean distance đo khoảng cách hình học:

d(a,b) = √(Σᵢ (aᵢ − bᵢ)²)

Với distance, giá trị nhỏ hơn thường biểu thị vector gần nhau hơn. Khác với similarity, không nên giả định điểm càng cao thì càng phù hợp. Một số hệ thống chuyển distance thành một score đã biến đổi để sắp xếp hoặc hiển thị; cách chuyển đổi cụ thể tùy implementation.

### 3.4. Kiểm tra ý nghĩa điểm từ vector store

| Cách đo | Hướng xếp hạng thường gặp | Cần xác minh |
|---|---|---|
| Cosine similarity | Lớn hơn thường tốt hơn | Phạm vi giá trị, chuẩn hóa và quy ước adapter |
| Dot product | Lớn hơn thường tốt hơn | Vector có chuẩn hóa không, độ lớn có thay đổi không |
| Euclidean distance | Nhỏ hơn thường tốt hơn | Adapter có trả distance thô hay score đã đổi chiều |
| Score đã chuẩn hóa | Phụ thuộc định nghĩa của nhà cung cấp | Công thức chuyển đổi và ý nghĩa của ngưỡng |

Spring AI cung cấp abstraction chung để tạo yêu cầu tìm kiếm và nhận tài liệu từ ``VectorStore``. Cách tính, lọc và biểu diễn score có thể khác giữa các vector store và phiên bản integration. Hãy xem tài liệu của implementation cụ thể, kiểm tra cấu hình metric và xác nhận score trả về có phải score gốc, distance hay giá trị đã chuẩn hóa.

Không nên so sánh trực tiếp score từ hai embedding model, hai vector store hoặc hai cấu hình metric khác nhau. Ví dụ, score 0,82 trong một cấu hình không có nghĩa là tốt hơn score 0,76 trong cấu hình khác.

## 4. Vì sao điểm tương đồng cao vẫn có thể dẫn đến câu trả lời sai?

Một số nguyên nhân phổ biến:

### 4.1. Cùng chủ đề nhưng khác đối tượng

Các đoạn về khách hàng cá nhân và khách hàng doanh nghiệp có thể chứa nhiều thuật ngữ giống nhau. Điểm cao không chứng minh đoạn được tìm thấy áp dụng cho đúng nhóm khách hàng đang hỏi.

### 4.2. Khác phiên bản hoặc thời điểm hiệu lực

Một chính sách cũ có thể giống chính sách mới gần như hoàn toàn, chỉ khác một con số hoặc một ngoại lệ. Vector similarity có thể xếp cả hai ở vị trí cao vì phần lớn ngữ nghĩa giống nhau. Cần lọc phiên bản và thời hạn hiệu lực bằng metadata hoặc catalog.

### 4.3. Thiếu điều kiện hoặc ngoại lệ

Một chunk có thể chứa quy tắc chung, trong khi điều kiện loại trừ nằm ở chunk khác. Đoạn đầu có thể rất gần với câu hỏi nhưng chưa đủ để trả lời đầy đủ.

### 4.4. Nội dung trùng lặp hoặc mâu thuẫn

Nhiều tài liệu có thể lặp lại cùng một câu hoặc trích dẫn lại một quy định cũ. Nếu retrieval chỉ xếp hạng theo ngữ nghĩa, các đoạn trùng lặp có thể chiếm nhiều vị trí top-k và làm giảm đa dạng bằng chứng.

### 4.5. Câu hỏi ngoài phạm vi kho tri thức

Câu hỏi có thể chứa thuật ngữ gần với tài liệu nhưng thực tế không có đáp án trong kho. Bộ tìm kiếm vẫn phải trả về những vector gần nhất nếu không có cơ chế từ chối hoặc ngưỡng phù hợp. “Gần nhất trong tập ứng viên” không đồng nghĩa “đủ gần để trả lời”.

### 4.6. Chat model diễn giải sai bằng chứng

Ngay cả khi retrieval tìm đúng đoạn, mô hình có thể bỏ qua một điều kiện, ghép nhầm hai nguồn hoặc suy diễn thêm thông tin. Đánh giá retrieval tốt không thay thế đánh giá câu trả lời.

## 5. Vì sao similarity score không phải xác suất?

Xác suất có ý nghĩa xác suất cần gắn với một biến cố được xác định rõ, ví dụ “câu trả lời đúng theo tiêu chí đã thống nhất”. Một score tương đồng chỉ được tính từ vector và metric. Để diễn giải thành xác suất, cần một tập dữ liệu có nhãn và một quy trình hiệu chỉnh (calibration) chứng minh rằng các giá trị dự đoán tương ứng với tần suất đúng quan sát được trong phạm vi áp dụng.

Giả sử hệ thống thường trả score 0,85 cho các đoạn được truy xuất. Không thể tự kết luận rằng có 85% khả năng câu trả lời đúng. Có thể nhóm các kết quả trong khoảng score đó, kiểm tra bao nhiêu đoạn thực sự liên quan hoặc hỗ trợ trực tiếp, rồi đánh giá trên tập kiểm thử độc lập. Kể cả khi score đã được hiệu chỉnh để dự đoán relevance, nó vẫn chưa tự động trở thành xác suất answer correctness.

Cần phân biệt ít nhất ba đại lượng:

1. **Retrieval relevance:** đoạn có liên quan với câu hỏi không?
2. **Evidence support:** đoạn có hỗ trợ nhận định cụ thể không?
3. **Answer correctness:** câu trả lời cuối cùng có đúng và đầy đủ không?

Nếu muốn tạo một confidence estimate cho câu trả lời, cần định nghĩa nhãn đúng/sai, xây dựng dữ liệu đánh giá đại diện, chọn tín hiệu đầu vào phù hợp và hiệu chỉnh mô hình dự đoán. Tín hiệu có thể gồm chất lượng truy xuất, số lượng nguồn độc lập, mức nhất quán giữa nguồn, kết quả kiểm tra trích dẫn và đánh giá đầu ra. Không nên đặt tên similarity score thành ``confidence`` rồi hiển thị cho người dùng như xác suất đúng.

## 6. Ngưỡng similarity cần được hiệu chỉnh

Ngưỡng (threshold) giúp loại bớt các kết quả có mức phù hợp thấp theo thang điểm của cấu hình đang dùng. Nhưng ngưỡng quá cao có thể loại bỏ bằng chứng cần thiết; ngưỡng quá thấp có thể đưa nhiều đoạn nhiễu vào prompt.

- **Ngưỡng cao:** thường giảm kết quả yếu, có thể tăng precision nhưng làm giảm recall.
- **Ngưỡng thấp:** thường giữ lại nhiều ứng viên hơn, có thể tăng recall nhưng làm tăng nhiễu và chi phí.
- **Top-k lớn:** tăng số đoạn được xem xét nhưng có thể thêm nội dung trùng lặp, mâu thuẫn và chiếm context window.
- **Top-k nhỏ:** tiết kiệm token nhưng có nguy cơ bỏ sót bằng chứng hoặc ngoại lệ.

Các quan hệ này là xu hướng cần đo, không phải bảo đảm trong mọi hệ thống. Cách xếp hạng, metric, lọc metadata và phân bố dữ liệu đều ảnh hưởng kết quả.

### 6.1. Cách chọn threshold bằng dữ liệu

1. Chuẩn bị tập câu hỏi đại diện, có đáp án được xác nhận và các đoạn bằng chứng chấp nhận được.
2. Bao gồm cả câu hỏi có thể trả lời, câu hỏi thiếu bằng chứng, câu hỏi ngoài phạm vi và câu hỏi có tài liệu gần nghĩa nhưng sai đối tượng.
3. Chạy retrieval với nhiều ngưỡng và top-k trên cùng tập dữ liệu.
4. Tính Recall@k, Precision@k, MRR hoặc nDCG và tỷ lệ truy xuất sai phạm vi.
5. Kiểm tra riêng câu trả lời cuối cùng: correctness, groundedness, citation accuracy và khả năng từ chối.
6. Chọn ngưỡng đáp ứng mức recall/precision và giới hạn chi phí đã xác định.
7. Xác nhận trên tập kiểm thử giữ riêng trước khi đưa vào vận hành.

Không chọn ngưỡng chỉ vì nó tạo ra một tỷ lệ kết quả “đẹp” trên vài câu hỏi mẫu. Tập kiểm thử cần đại diện cho cách người dùng thực sự hỏi và được cập nhật khi dữ liệu hoặc mô hình thay đổi.

### 6.2. Ví dụ về đánh đổi precision và recall

Giả sử có 100 câu hỏi, trong đó 60 câu có bằng chứng phù hợp trong kho. Hai cấu hình truy xuất tạo kết quả như sau:

| Chỉ số minh họa | Ngưỡng A | Ngưỡng B |
|---|---:|---:|
| Câu hỏi có ít nhất một bằng chứng cần thiết trong top-k | 54/60 | 48/60 |
| Câu hỏi có ít nhất một kết quả nhiễu trong top-k | 20 | 5 |
| Recall trên câu hỏi có thể trả lời | 90% | 80% |

Trong ví dụ, cấu hình A giữ được nhiều bằng chứng hơn nhưng đưa vào nhiều kết quả nhiễu hơn. Cấu hình B sạch hơn nhưng bỏ lỡ một số câu hỏi có đáp án. Các con số chỉ minh họa cách phân tích; khi đánh giá thực tế cần tính precision ở cấp kết quả hoặc truy vấn theo định nghĩa thống nhất, không lấy số liệu minh họa làm tiêu chuẩn mặc định.

## 7. Đánh giá retrieval và answer ở hai tầng riêng

Một hệ thống RAG cần đánh giá riêng quá trình tìm tài liệu và quá trình tạo câu trả lời.

| Tầng | Chỉ số/tiêu chí | Câu hỏi đánh giá |
|---|---|---|
| Retrieval | Recall@k | Bằng chứng cần thiết có xuất hiện trong top-k không? |
| Retrieval | Precision@k | Có bao nhiêu kết quả thực sự liên quan? |
| Retrieval | MRR, nDCG | Bằng chứng quan trọng được xếp ở vị trí nào? |
| Retrieval | Scope accuracy | Kết quả có đúng đối tượng, phiên bản và phạm vi không? |
| Retrieval | Filter correctness | Kết quả có tuân thủ quyền và tenant không? |
| Answer | Correctness | Câu trả lời có đúng theo nguồn chuẩn không? |
| Answer | Groundedness | Các nhận định có được ngữ cảnh hỗ trợ không? |
| Answer | Completeness | Có bỏ sót điều kiện hoặc ngoại lệ không? |
| Citation | Citation accuracy | Nguồn dẫn có thực sự hỗ trợ nhận định không? |
| Abstention | Abstention quality | Hệ thống có nhận ra khi thiếu bằng chứng không? |

Một kết quả retrieval có Recall@k cao nhưng answer correctness thấp cho thấy có thể chat model đang sử dụng bằng chứng sai hoặc prompt/context assembly có vấn đề. Nếu answer correctness cao nhưng Recall@k thấp, mô hình có thể đang trả lời nhờ kiến thức nền; điều đó không chứng minh RAG đã cung cấp căn cứ.

Nên lưu các ví dụ thất bại cùng câu hỏi, bộ lọc, danh sách chunk, score, prompt, câu trả lời và trích dẫn để phân loại nguyên nhân. Nếu score không có cùng quy ước giữa các adapter, hãy chuẩn hóa cách ghi nhận và lưu thông tin metric cùng với score.

## 8. Tổ chức retrieval trong Spring AI

Spring AI cung cấp abstraction ``SearchRequest`` và ``VectorStore`` để tạo yêu cầu và truy vấn tài liệu. Ví dụ sau minh họa việc lấy một tập ứng viên để kiểm tra. Giá trị top-k là lựa chọn thí nghiệm, không phải khuyến nghị cố định:

```java
SearchRequest request = SearchRequest.builder()
        .query(question)
        .topK(10)
        .build();

List<Document> candidates = vectorStore.similaritySearch(request);

// Kiểm tra metadata, phiên bản, phạm vi và quyền trước khi
// đưa tài liệu vào context cho chat model.
for (Document candidate : candidates) {
    Map<String, Object> metadata = candidate.getMetadata();

    Object documentId = metadata.get("document_id");
    Object version = metadata.get("document_version");
    Object source = metadata.get("source_uri");

    // Ghi nhận định danh, score nếu adapter cung cấp,
    // và lý do giữ hoặc loại ứng viên.
}
```

Cách lấy score, cấu hình threshold và filter expression phụ thuộc phiên bản Spring AI cùng vector store cụ thể. Nếu dùng `similarityThreshold(...)`, cần xác minh chiều điểm, thang điểm và hành vi lọc của adapter trước khi đặt ngưỡng. Không giả định cùng một giá trị threshold có cùng ý nghĩa trên mọi vector store.

Sau khi truy xuất, ứng dụng có thể áp dụng các kiểm tra:

1. Lọc quyền truy cập và tenant từ danh tính đã xác thực.
2. Kiểm tra phiên bản và thời gian hiệu lực của tài liệu.
3. Loại chunk không đúng đối tượng hoặc phạm vi.
4. Phát hiện kết quả trùng lặp và nguồn mâu thuẫn.
5. Kiểm tra bằng chứng có đủ hỗ trợ câu hỏi không.
6. Chỉ ghép các đoạn đạt điều kiện vào context.

Nếu các kết quả không đủ bằng chứng, ứng dụng nên yêu cầu làm rõ, thực hiện truy xuất bổ sung hoặc trả lời rằng chưa có thông tin phù hợp. Không chuyển mọi kết quả top-k thành bằng chứng mặc định.

## 9. Kết hợp similarity với các tín hiệu khác

Similarity hữu ích nhưng thường chỉ là một tín hiệu trong quyết định chọn bằng chứng. Có thể kết hợp:

- **Metadata filter:** lọc theo tenant, loại tài liệu, phiên bản, trạng thái và phạm vi.
- **Hybrid search:** kết hợp tìm kiếm vector với từ khóa để bắt mã lỗi, tên API, số hiệu hoặc thuật ngữ chính xác.
- **Reranking:** dùng mô hình xếp hạng lại các ứng viên theo cặp câu hỏi và đoạn văn. Reranker score cũng cần được hiệu chỉnh; nó không phải xác suất đúng.
- **Nguồn và thẩm quyền:** ưu tiên nguồn đã phê duyệt, có phiên bản và ngày hiệu lực rõ ràng.
- **Bằng chứng nhiều đoạn:** kiểm tra xem các đoạn có bổ sung cho nhau hay mâu thuẫn.
- **Kiểm tra hỗ trợ nhận định:** xác minh từng kết luận quan trọng có căn cứ trong đoạn trích dẫn.

Với câu hỏi về con số, mã định danh hoặc điều khoản, tìm kiếm từ khóa có thể bổ sung tốt cho vector search. Với câu hỏi tổng hợp, nhiều đoạn có thể cần được ghép lại theo cấu trúc. Không có một score đơn lẻ nào thay thế được các kiểm tra theo ngữ cảnh này.

## 10. Quyết định trả lời, truy xuất thêm hay từ chối

Có thể thiết kế chính sách phản hồi theo nhiều mức:

| Tình trạng bằng chứng | Hành động phù hợp |
|---|---|
| Có nguồn phù hợp, đúng phạm vi và hỗ trợ trực tiếp | Trả lời, dẫn nguồn |
| Có đoạn liên quan nhưng thiếu điều kiện hoặc ngoại lệ | Truy xuất bổ sung hoặc nêu rõ phần chưa xác định |
| Nhiều nguồn mâu thuẫn, chưa phân giải được | Trình bày mâu thuẫn hoặc chuyển xác minh |
| Không có bằng chứng đủ trong kho | Từ chối kết luận và nói rõ giới hạn |
| Người dùng không có quyền đọc nguồn | Không đưa nội dung nguồn vào câu trả lời |
| Câu hỏi thiếu đối tượng hoặc thời điểm | Hỏi làm rõ trước khi kết luận |

Không nên biến threshold thành một cổng duy nhất kiểu “score lớn hơn 0,8 thì trả lời, thấp hơn thì từ chối”. Có thể dùng ngưỡng như bước lọc ứng viên ban đầu, sau đó kiểm tra phạm vi, nguồn, tính đầy đủ và hỗ trợ nhận định. Đối với nghiệp vụ có rủi ro cao, có thể yêu cầu nhiều nguồn hoặc bước xác minh bổ sung.

Nếu ứng dụng muốn hiển thị mức tin cậy cho người dùng, cần phân biệt rõ “mức phù hợp của tài liệu truy xuất” với “mức tin cậy của câu trả lời”. Chỉ hiển thị xác suất câu trả lời khi đã có mô hình và quy trình calibration được đánh giá trên dữ liệu đại diện, theo dõi độ lệch và kiểm tra lại khi phân phối dữ liệu thay đổi.

## 11. Theo dõi score trong vận hành

Để phát hiện chất lượng retrieval thay đổi theo thời gian, nên theo dõi:

- Phân bố similarity/distance score theo phiên bản embedding model và vector store.
- Tỷ lệ câu hỏi không có kết quả vượt ngưỡng.
- Số lượng và tỷ lệ kết quả bị loại do sai phiên bản, sai phạm vi hoặc thiếu quyền.
- Recall@k, Precision@k và nDCG trên tập đánh giá định kỳ.
- Tỷ lệ câu trả lời có trích dẫn hợp lệ và tỷ lệ từ chối.
- Độ trễ, số chunk được đưa vào context, token và chi phí.
- Tỷ lệ câu trả lời sai dù retrieval có score cao.

Khi cập nhật embedding model, normalization profile, chunking, metric hoặc vector store, phân bố score có thể thay đổi. Không tiếp tục sử dụng ngưỡng cũ mà chưa đánh giá lại. Cũng cần lưu tên mô hình, phiên bản chỉ mục, metric và cấu hình truy xuất cùng log để so sánh có ý nghĩa.

Log không nên chứa toàn bộ nội dung nhạy cảm nếu không cần thiết. Dùng ID tài liệu, ID chunk, phiên bản, score và thông tin chẩn đoán tối thiểu; bảo vệ quyền truy cập và thời gian lưu log theo chính sách dữ liệu.

## 12. Nguyên tắc cần ghi nhớ

- Similarity đo độ gần của vector theo metric, không đo xác suất câu trả lời đúng.
- Điểm số phụ thuộc embedding model, metric, chuẩn hóa vector, vector store và adapter.
- Điểm cao vẫn có thể là tài liệu sai phạm vi, lỗi thời hoặc không đủ bằng chứng.
- Threshold và top-k phải được hiệu chỉnh trên tập đánh giá đại diện.
- Retrieval relevance, evidence sufficiency và answer correctness cần được đo riêng.
- Reranking, metadata filter và kiểm tra nguồn giúp cải thiện lựa chọn bằng chứng nhưng không biến score thành xác suất.
- Khi thiếu căn cứ, ứng dụng cần truy xuất thêm, hỏi làm rõ hoặc từ chối kết luận.

Một pipeline RAG đáng tin cậy sử dụng similarity score để xếp hạng ứng viên, sau đó kiểm tra nguồn, phạm vi, phiên bản và khả năng hỗ trợ kết luận. Khi nhóm phát triển hiểu đúng ý nghĩa điểm số và đánh giá cả retrieval lẫn generation, họ có thể chọn ngưỡng hợp lý, giảm câu trả lời thiếu căn cứ và giải thích rõ vì sao hệ thống quyết định trả lời hoặc từ chối.
