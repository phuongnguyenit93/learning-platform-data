# Thử nghiệm kích thước đoạn, mô hình, topK và ngưỡng tương đồng

## Bối cảnh và mục tiêu thực hành

Trong module `SPRING_AI_EMBEDDINGS_VECTOR_STORE`, Spring AI hỗ trợ tạo embedding bằng `EmbeddingModel`, lưu vector qua `VectorStore` và truy xuất nội dung theo mức tương đồng ngữ nghĩa. Chất lượng tìm kiếm phụ thuộc vào nhiều quyết định liên quan với nhau: tài liệu được chia thành các chunk như thế nào, mô hình embedding biểu diễn văn bản ra sao, hệ thống lấy bao nhiêu kết quả và loại bỏ những kết quả có điểm tương đồng thấp ở ngưỡng nào.

Bài thực hành này xây dựng một thí nghiệm có thể lặp lại để so sánh bốn nhóm tham số:

- **Kích thước đoạn và overlap:** quyết định lượng ngữ cảnh nằm trong mỗi vector và mức trùng lặp giữa các đoạn.
- **Mô hình embedding:** ảnh hưởng đến cách biểu diễn ngữ nghĩa, số chiều vector, chi phí và độ trễ.
- **topK:** số kết quả tối đa được yêu cầu từ vector store.
- **Ngưỡng tương đồng:** mức điểm tối thiểu để một kết quả được giữ lại, theo semantics của vector store đang dùng.

Kết quả mong đợi là một cấu hình có bằng chứng: nhóm truy vấn nào được cải thiện, chất lượng tăng hoặc giảm bao nhiêu, độ trễ và chi phí thay đổi thế nào, và cấu hình đó có phù hợp với mục tiêu sản phẩm hay không. Không có một bộ tham số tối ưu cho mọi kho dữ liệu; lựa chọn phải dựa trên tập truy vấn đại diện và cách đánh giá nhất quán.

Sau bài thực hành, người học có thể tạo tập đánh giá retrieval, lập chỉ mục cho từng cấu hình, chạy các lượt tìm kiếm có kiểm soát, tính các chỉ số Precision@k/Recall@k/MRR/nDCG, so sánh chi phí và chọn cấu hình phù hợp.

## 1. Chuẩn bị dữ liệu và môi trường

### 1.1. Chọn một tập tài liệu đại diện

Tạo một corpus nhỏ nhưng phản ánh cấu trúc dữ liệu mà ứng dụng sẽ xử lý. Ví dụ, một kho tri thức nội bộ có thể gồm:

- Tài liệu hướng dẫn triển khai.
- Tài liệu API và cấu hình.
- Hướng dẫn xử lý sự cố.
- Quy trình vận hành.
- Câu hỏi thường gặp và các phiên bản tài liệu có nội dung gần nhau.

Nên có tài liệu dài, tài liệu ngắn, bảng, đoạn mã, tiêu đề, danh sách và những đoạn có thuật ngữ giống nhau nhưng ý nghĩa khác nhau. Nếu toàn bộ corpus chỉ gồm những đoạn văn ngắn, thí nghiệm kích thước chunk sẽ khó phản ánh hành vi thực tế.

Mỗi tài liệu cần có định danh ổn định, chẳng hạn `sourceId`, cùng phiên bản hoặc dấu thời gian nội dung. Lưu lại văn bản nguồn và vị trí của các đoạn để có thể liên hệ kết quả truy xuất với bằng chứng gốc. Khi nội dung thay đổi, cập nhật phiên bản corpus và chạy lại quy trình đánh giá.

Không đưa dữ liệu bí mật hoặc dữ liệu cá nhân vào tập thử nghiệm nếu chưa có quyền và biện pháp bảo vệ phù hợp. Có thể dùng dữ liệu tổng hợp hoặc dữ liệu đã được phép sử dụng để kiểm thử.

### 1.2. Tạo tập truy vấn và nhãn liên quan

Tập đánh giá cần chứa câu hỏi mà người dùng có thể thực sự đặt ra. Mỗi câu hỏi phải được gắn với một hoặc nhiều đoạn bằng chứng liên quan. Nên bao gồm:

- Truy vấn dùng đúng thuật ngữ trong tài liệu.
- Truy vấn diễn đạt lại bằng từ đồng nghĩa hoặc ngôn ngữ tự nhiên.
- Truy vấn ngắn, thiếu ngữ cảnh hoặc có lỗi chính tả thường gặp.
- Truy vấn cần tổng hợp thông tin từ nhiều đoạn.
- Truy vấn có nhiều tài liệu gần giống nhau.
- Truy vấn không có câu trả lời trong corpus.
- Truy vấn có metadata filter, ví dụ giới hạn theo sản phẩm, phiên bản hoặc tenant.

Ví dụ một mẫu đánh giá:

~~~json
{
  "queryId": "q-017",
  "query": "Làm sao cấu hình bộ lọc metadata khi tìm kiếm vector?",
  "relevantEvidence": [
    {
      "sourceId": "guide-vector-search",
      "startOffset": 2400,
      "endOffset": 3150,
      "relevance": 3
    },
    {
      "sourceId": "metadata-reference",
      "startOffset": 800,
      "endOffset": 1250,
      "relevance": 2
    }
  ],
  "filters": {
    "product": "knowledge-platform"
  },
  "category": "metadata-filter"
}
~~~

Trong ví dụ, mức liên quan có thể dùng thang 0–3: 0 là không liên quan, 1 là liên quan ít, 2 là phù hợp và 3 là rất phù hợp. `startOffset` và `endOffset` mô tả khoảng nội dung bằng chứng trong tài liệu nguồn. Cách gắn nhãn theo khoảng nội dung giúp đánh giá được các chunk khác nhau sau mỗi lần thay đổi kích thước hoặc overlap.

Nhãn cần được rà soát bởi người hiểu nội dung. Nếu chỉ gắn nhãn tên tài liệu, một chunk bất kỳ từ tài liệu đó có thể bị tính là liên quan dù nó không chứa câu trả lời. Với các truy vấn quan trọng, hãy đánh dấu đúng đoạn bằng chứng và thống nhất quy tắc xử lý khi hai người đánh giá bất đồng.

### 1.3. Tách tập điều chỉnh và tập kiểm tra cuối

Chia truy vấn thành hai nhóm:

- **Validation set:** dùng để thử tham số, chọn chunk size, model, topK và threshold.
- **Holdout test set:** chỉ chạy sau khi đã chọn cấu hình, dùng để kiểm tra khả năng tổng quát hóa.

Nếu liên tục điều chỉnh cấu hình theo cùng một tập truy vấn rồi báo cáo kết quả trên chính tập đó, cấu hình có thể bị tối ưu quá mức cho tập mẫu. Nên giữ holdout riêng, bao gồm các nhóm truy vấn và tài liệu chưa dùng trong quá trình điều chỉnh.

### 1.4. Cố định môi trường

Ghi lại các thông tin sau trước khi chạy:

- Phiên bản ứng dụng, Spring AI và adapter vector store.
- Nhà cung cấp, model ID, revision hoặc deployment của embedding model.
- Số chiều vector và các tham số tạo embedding.
- Phiên bản parser, preprocessing và chunker.
- Corpus version, query set version và nhãn đánh giá.
- Cấu hình PostgreSQL/PGvector hoặc vector store khác, metric khoảng cách và index.
- Tài nguyên chạy, khu vực triển khai và thời điểm đo.

Đảm bảo các thử nghiệm dùng cùng một snapshot corpus, cùng metadata filter và cùng quy tắc đánh giá. Khi so sánh hai mô hình, mỗi vector store phải được cấu hình với đúng mô hình dùng để tạo vector tài liệu và vector truy vấn của index đó.

## 2. Xác định các biến thí nghiệm

Một thí nghiệm tốt thay đổi những yếu tố đã xác định, đồng thời giữ các yếu tố khác ổn định. Bốn nhóm tham số có vai trò khác nhau:

| Biến | Giá trị thử nghiệm minh họa | Ảnh hưởng cần quan sát |
|---|---|---|
| Kích thước chunk | 256, 512, 768 token | Ngữ cảnh mỗi đoạn, số lượng vector, khả năng tìm đúng bằng chứng |
| Overlap | 10%, 15%, 20% kích thước chunk | Mức giữ ngữ cảnh qua ranh giới, số đoạn trùng lặp |
| Embedding model | Model A, Model B | Relevance, độ trễ, chi phí, số chiều và yêu cầu lưu trữ |
| topK | 3, 5, 10, 20 | Recall, Precision, lượng ngữ cảnh và thời gian xử lý |
| Similarity threshold | Ví dụ 0.55, 0.65, 0.75, 0.85 | Số kết quả được giữ, tỷ lệ truy vấn không có kết quả và relevance |

Các con số chỉ là điểm bắt đầu. Chọn kích thước chunk theo giới hạn token của mô hình, đặc điểm tài liệu và chiến lược chunking hiện có. Nếu tokenizer của các mô hình khác nhau, cần ghi rõ cách đo token; không nên so sánh một chunk 500 ký tự với một chunk 500 token như thể chúng tương đương.

### 2.1. Kích thước chunk và overlap

Chunk quá nhỏ có thể mất ngữ cảnh cần thiết, khiến một thuật ngữ hoặc bước hướng dẫn bị tách khỏi phần giải thích. Chunk quá lớn có thể chứa nhiều chủ đề, làm giảm độ tập trung của embedding và tăng lượng văn bản đưa vào bước sinh câu trả lời.

Overlap giúp giữ một phần nội dung ở hai phía của ranh giới chunk. Overlap quá thấp có thể làm mất mối liên hệ giữa các câu; overlap quá cao tạo nhiều chunk gần trùng nhau, tăng dung lượng index và khiến topK chứa các bản sao ngữ cảnh.

Khi thử nghiệm, hãy ghi cả kích thước và overlap. Ví dụ:

| Cấu hình | Chunk size | Overlap |
|---|---:|---:|
| C1 | 256 token | 26 token |
| C2 | 512 token | 51 token |
| C3 | 768 token | 77 token |

Có thể làm tròn overlap theo quy tắc của chunker. Quan trọng là dùng cùng tokenizer, cách xử lý tiêu đề, bảng và mã nguồn trong các lần chạy cùng một nhóm thí nghiệm.

### 2.2. Mô hình embedding

Mỗi mô hình có thể khác nhau về chất lượng biểu diễn, số chiều, tốc độ, giới hạn token, cách xử lý ngôn ngữ và chi phí. Với corpus tiếng Việt, hãy đưa vào tập đánh giá các truy vấn tiếng Việt tự nhiên, truy vấn có thuật ngữ tiếng Anh và truy vấn pha trộn hai ngôn ngữ nếu đó là cách người dùng thực tế tìm kiếm.

Khi đổi mô hình:

1. Tạo index riêng cho model revision và số chiều mới.
2. Tạo lại embedding cho toàn bộ tài liệu bằng mô hình đó.
3. Đảm bảo truy vấn cũng được embedding bởi cùng mô hình và cấu hình.
4. Không ghi vector từ các mô hình khác nhau vào cùng một không gian vector nếu chúng không tương thích.
5. Đo thời gian ingest, chi phí embedding và dung lượng index cùng với chất lượng truy xuất.

Không so sánh trực tiếp điểm similarity thô của hai mô hình như thể cùng một thang đo. Hai mô hình hoặc hai adapter có thể phân bố score khác nhau. Hãy so sánh chất lượng xếp hạng và hiệu quả truy xuất trước, sau đó hiệu chỉnh threshold riêng cho từng cấu hình.

### 2.3. topK và ngưỡng tương đồng

`topK` giới hạn số kết quả tối đa mà truy vấn yêu cầu. Tăng topK thường có thể cải thiện Recall vì hệ thống có cơ hội trả về thêm tài liệu liên quan, nhưng cũng có thể làm giảm Precision và tăng độ trễ hoặc lượng ngữ cảnh đưa vào bước sau.

Similarity threshold lọc những kết quả có điểm thấp hơn ngưỡng. Ngưỡng cao thường làm danh sách ngắn và tập trung hơn, nhưng có thể loại bỏ tài liệu hữu ích. Ngưỡng thấp giữ lại nhiều kết quả hơn, kể cả kết quả nhiễu.

Hai tham số này tương tác với nhau: topK là giới hạn số lượng, threshold là điều kiện chấp nhận theo score. Nếu threshold quá cao, hệ thống có thể trả ít hơn topK hoặc không trả kết quả. Nếu threshold thấp, topK trở thành giới hạn chính của danh sách.

Cần kiểm tra semantics của score và threshold trong vector store đang dùng. Một adapter có thể chuyển khoảng cách thành điểm tương đồng; metric cosine, inner product hoặc Euclidean có cách diễn giải khác nhau. Không mặc định rằng cùng một giá trị threshold có ý nghĩa như nhau giữa mọi backend.

## 3. Thiết kế kế hoạch thử nghiệm

Không nên chạy mọi tổ hợp ngay từ đầu nếu số lượng mô hình, chunk size, topK và threshold lớn. Ví dụ 3 chunk size × 2 model × 4 topK × 4 threshold đã tạo 96 cấu hình, chưa tính overlap. Hãy chia thí nghiệm thành các vòng để giảm chi phí và dễ giải thích kết quả.

### Vòng A — Chọn chiến lược chunking

Giữ cố định một embedding model, topK và threshold ban đầu. Thử các cặp chunk size/overlap trên cùng corpus và query set.

Mục tiêu:

- Xác định chunk có đủ ngữ cảnh để trả lời truy vấn hay không.
- Quan sát số chunk và dung lượng index.
- Đo Recall@k, MRR hoặc nDCG.
- Kiểm tra các truy vấn cần bằng chứng nằm qua ranh giới đoạn.
- Theo dõi tỷ lệ kết quả trùng hoặc nhiều chunk từ cùng một tài liệu.

Chọn hai hoặc ba cấu hình tốt nhất để đưa sang vòng tiếp theo.

### Vòng B — So sánh embedding model

Giữ cố định một hoặc hai chiến lược chunking đã chọn. Tạo index riêng cho từng mô hình và chạy cùng tập truy vấn.

Mục tiêu:

- So sánh relevance trên cùng truy vấn và nhãn.
- Đo thời gian ingest và thời gian embedding truy vấn.
- Đo số token/request và chi phí theo bảng giá của nhà cung cấp.
- Kiểm tra riêng truy vấn tiếng Việt, thuật ngữ kỹ thuật và truy vấn đa ngôn ngữ.
- Ghi nhận dimensions và dung lượng lưu trữ.

Sau vòng này, chọn mô hình theo chất lượng, chi phí, độ trễ và khả năng vận hành. Không chọn chỉ vì một chỉ số relevance tăng nhẹ nếu chi phí hoặc độ trễ vượt mục tiêu sản phẩm.

### Vòng C — Hiệu chỉnh topK và threshold

Với mỗi mô hình/chunking được giữ lại, thử ma trận topK và threshold nhỏ hơn. Ví dụ:

| Lượt | topK | Threshold |
|---|---:|---:|
| T1 | 3 | 0.60 |
| T2 | 5 | 0.60 |
| T3 | 10 | 0.60 |
| T4 | 5 | 0.70 |
| T5 | 5 | 0.80 |
| T6 | 10 | 0.70 |

Đây là ma trận minh họa. Hãy điều chỉnh threshold theo phân bố score của chính mô hình và vector store. Với mỗi cấu hình, đo số kết quả thực tế, tỷ lệ truy vấn không có kết quả, Precision@k, Recall@k và MRR/nDCG.

Nếu hệ thống cần một kết quả cho mọi truy vấn, cần xác định fallback rõ ràng khi không có kết quả vượt threshold: trả trạng thái không tìm thấy, dùng truy vấn mở rộng, hoặc chuyển sang luồng tìm kiếm khác. Không tự động hạ threshold trong im lặng vì có thể đưa kết quả không liên quan vào ngữ cảnh.

### Vòng D — Xác nhận trên holdout

Đóng băng cấu hình tốt nhất và chạy một lần trên holdout set. So sánh với baseline, phân tích các truy vấn thất bại và xác nhận rằng cải thiện không chỉ xuất hiện trên validation set. Lưu cấu hình, kết quả và phiên bản dữ liệu để có thể tái lập.

## 4. Chuẩn bị index riêng cho từng cấu hình

Mỗi cấu hình cần một định danh dễ truy vết. Có thể tạo tên index theo các trường rút gọn, ví dụ:

~~~text
retrieval_<corpusVersion>_<modelRevision>_<chunkSize>_<overlap>
~~~

Ví dụ:

~~~text
retrieval_corpus-v3_model-a_512_51
retrieval_corpus-v3_model-b_512_51
~~~

Không nhất thiết phải tạo một database riêng cho từng cấu hình. Có thể dùng schema/table hoặc collection riêng tùy backend, miễn là dữ liệu và cấu hình không bị trộn lẫn. Nếu thay đổi số chiều vector, cấu trúc cột hoặc index có thể cần được tạo lại theo yêu cầu của backend.

Mỗi chunk nên lưu metadata đủ để phân tích:

- `sourceId`: định danh tài liệu nguồn.
- `sourceVersion`: phiên bản nội dung.
- `chunkIndex`: thứ tự chunk trong tài liệu.
- `startOffset`, `endOffset`: vị trí bằng chứng trong văn bản chuẩn hóa.
- `chunkerVersion`: phiên bản thuật toán chia đoạn.
- `modelRevision`: mô hình đã tạo vector.
- Các trường nghiệp vụ dùng cho filter, ví dụ loại tài liệu hoặc tenant.

Khi thay đổi chunking, tạo lại các chunk và index tương ứng. Khi thay đổi model, tạo lại toàn bộ vector của index đó bằng model mới. Không trộn vector của hai model vào cùng index chỉ vì số chiều tình cờ bằng nhau; cùng số chiều không chứng minh hai vector thuộc cùng không gian ngữ nghĩa.

## 5. Chạy truy vấn bằng Spring AI

Ở mức truy vấn, Spring AI cung cấp `VectorStore` và `SearchRequest`. Ví dụ dưới đây minh họa cách truyền query, topK và similarity threshold:

~~~java
public List<Document> search(
        VectorStore vectorStore,
        String query,
        int topK,
        double threshold) {

    SearchRequest request = SearchRequest.builder()
        .query(query)
        .topK(topK)
        .similarityThreshold(threshold)
        .build();

    return vectorStore.similaritySearch(request);
}
~~~

API builder có thể thay đổi theo phiên bản Spring AI; đối chiếu phiên bản dependency của ứng dụng khi tích hợp. `vectorStore` trong ví dụ phải gắn với index và embedding model tương ứng với cấu hình đang thử nghiệm. Không dùng cùng một bean được cấu hình cho Model A để truy vấn index đã được tạo bằng Model B.

Khi ingest, mỗi chunk được chuyển thành `Document` cùng metadata rồi thêm vào đúng vector store. Ví dụ khái niệm:

~~~java
List<Document> documents = chunks.stream()
    .map(chunk -> new Document(
        chunk.text(),
        Map.of(
            "sourceId", chunk.sourceId(),
            "chunkIndex", chunk.chunkIndex(),
            "startOffset", chunk.startOffset(),
            "endOffset", chunk.endOffset(),
            "chunkerVersion", chunkerVersion,
            "modelRevision", modelRevision
        )
    ))
    .toList();

vectorStore.add(documents);
~~~

Đoạn mã giả định ứng dụng đã có kiểu `Chunk` với các accessor tương ứng và một `VectorStore` được cấu hình đúng. Tùy phiên bản Spring AI, constructor hoặc builder của `Document` có thể khác; điều cần giữ là metadata của chunk phải được lưu cùng nội dung để đánh giá và truy vết.

Nếu cần lọc metadata, thêm filter expression vào `SearchRequest` theo cú pháp mà vector store adapter hỗ trợ. Giữ cùng filter trong mọi lượt so sánh tương ứng. Filter khác nhau làm thay đổi tập ứng viên nên có thể khiến kết quả thí nghiệm không còn so sánh trực tiếp được.

## 6. Tính các chỉ số đánh giá

Gọi `Retrieved(q, k)` là danh sách k kết quả được trả về cho truy vấn `q`, và `Relevant(q)` là tập bằng chứng liên quan đã gán nhãn.

### Precision@k

Tỷ lệ kết quả trong top k được đánh giá là liên quan:

`Precision@k = số kết quả liên quan trong top k / k`

Precision cao nghĩa là danh sách có ít kết quả nhiễu. Nếu hệ thống trả ít hơn k kết quả do threshold, cần thống nhất cách tính: có thể tính trên số kết quả thực tế và báo thêm result count, hoặc tính theo k với các vị trí còn thiếu xem như không liên quan. Không thay đổi quy tắc giữa các cấu hình.

### Recall@k

Tỷ lệ bằng chứng liên quan được tìm thấy trong top k:

`Recall@k = số bằng chứng liên quan được tìm thấy / tổng số bằng chứng liên quan`

Recall quan trọng khi ứng dụng cần thu thập đủ thông tin từ nhiều phần tài liệu. Nếu nhãn ở cấp khoảng văn bản, một chunk được tính là tìm thấy khi khoảng nội dung của nó giao với khoảng bằng chứng theo quy tắc đã định. Cần tránh tính nhiều chunk trùng nhau như nhiều bằng chứng độc lập nếu chúng chỉ bao phủ cùng một đoạn.

### MRR và nDCG

MRR (Mean Reciprocal Rank) đo thứ hạng của kết quả liên quan đầu tiên. Nếu kết quả liên quan đầu tiên đứng ở vị trí 1, reciprocal rank là 1; nếu đứng ở vị trí 4, giá trị là 1/4. MRR là trung bình trên toàn bộ truy vấn, truy vấn không tìm thấy kết quả liên quan có giá trị 0.

nDCG@k phù hợp khi nhãn có nhiều mức liên quan. Nó đánh giá việc xếp hạng các kết quả rất phù hợp lên cao hơn các kết quả chỉ liên quan ít, có chiết khấu theo vị trí. Dùng cùng thang relevance và cách tính IDCG trong mọi lượt thử.

### Chỉ số vận hành

Chất lượng retrieval không phải tiêu chí duy nhất. Thu thập thêm:

| Nhóm | Chỉ số |
|---|---|
| Kết quả | Số kết quả thực tế, tỷ lệ truy vấn không có kết quả, số chunk trùng, số nguồn tài liệu khác nhau |
| Chất lượng | Precision@k, Recall@k, HitRate@k, MRR, nDCG@k |
| Độ trễ | Thời gian embedding query, thời gian vector search, tổng latency p50/p95 |
| Chi phí | Thời gian ingest, số token embedding, số request, chi phí mô hình, dung lượng index |
| Ổn định | Lỗi provider, timeout, retry, lỗi filter và lỗi truy vấn |

Không chỉ lấy trung bình toàn bộ tập. Phân tích theo nhóm truy vấn để phát hiện cấu hình tốt với truy vấn ngắn nhưng kém với truy vấn cần nhiều đoạn, hoặc tốt với tiếng Việt nhưng yếu với thuật ngữ tiếng Anh.

## 7. Tạo bảng kết quả và chọn cấu hình

Mỗi lần chạy nên ghi một dòng kết quả với các trường:

~~~text
runId
corpusVersion
querySetVersion
modelId
modelRevision
dimensions
chunkSizeTokens
overlapTokens
chunkerVersion
topK
similarityThreshold
precisionAtK
recallAtK
mrr
ndcgAtK
noResultRate
latencyP50
latencyP95
embeddingCost
indexSize
notes
~~~

Ví dụ bảng minh họa dưới đây chỉ thể hiện cách đọc kết quả, không phải benchmark của một nhà cung cấp cụ thể:

| Cấu hình | Recall@10 | nDCG@10 | No-result rate | p95 (ms) | Chi phí tương đối |
|---|---:|---:|---:|---:|---:|
| A: chunk 256, Model A | 0.72 | 0.68 | 8% | 420 | 1.0x |
| B: chunk 512, Model A | 0.81 | 0.77 | 5% | 450 | 1.2x |
| C: chunk 768, Model A | 0.78 | 0.73 | 6% | 470 | 1.3x |
| D: chunk 512, Model B | 0.84 | 0.80 | 4% | 510 | 1.8x |

Trong ví dụ, D có relevance cao nhất nhưng chi phí và p95 cũng cao hơn. B có thể là lựa chọn tốt nếu ngân sách và latency quan trọng; D có thể phù hợp cho luồng truy vấn có yêu cầu chất lượng cao. Quyết định cần dựa trên SLO và ngân sách thực tế, không chỉ chọn giá trị lớn nhất của một metric.

Một cách chọn thực tế:

1. Loại cấu hình vi phạm giới hạn cứng về p95, chi phí, kích thước index hoặc tỷ lệ không có kết quả.
2. Trong các cấu hình còn lại, so sánh Recall/nDCG và các nhóm truy vấn quan trọng.
3. Xem xét Precision và số lượng chunk đưa vào bước sinh để tránh tăng nhiễu hoặc token context.
4. Chọn cấu hình cân bằng chất lượng, độ trễ và chi phí.
5. Xác nhận lựa chọn trên holdout set và lưu cấu hình triển khai.

Nếu hai cấu hình có chất lượng gần nhau, ưu tiên cấu hình đơn giản hơn, dễ vận hành và có chi phí thấp hơn, trừ khi có yêu cầu nghiệp vụ khác.

## 8. Phân tích lỗi để biết cần điều chỉnh gì

Khi một truy vấn thất bại, đừng chỉ tăng topK hoặc giảm threshold ngay lập tức. Kiểm tra các nguyên nhân theo thứ tự:

- **Không có chunk chứa bằng chứng:** xem lại parser, preprocessing, chunk size và overlap. Có thể văn bản quan trọng bị bỏ khi trích xuất hoặc bị chia tách.
- **Chunk có bằng chứng nhưng không được xếp hạng cao:** xem xét embedding model, ngôn ngữ, thuật ngữ, cách chuẩn hóa và chất lượng nội dung.
- **Chunk liên quan có điểm thấp hơn threshold:** kiểm tra phân bố score và hiệu chỉnh threshold riêng cho cấu hình.
- **Có kết quả liên quan nhưng nằm ngoài topK:** tăng topK có thể cải thiện Recall, nhưng phải đo tác động tới Precision, latency và lượng context.
- **Nhiều kết quả gần trùng nhau:** xem lại overlap, chunking, deduplication và cách giới hạn số chunk trên mỗi tài liệu.
- **Trả về tài liệu sai phạm vi:** kiểm tra metadata filter và ranh giới tenant/quyền truy cập; đây là lỗi tính đúng đắn cần xử lý trước khi tối ưu relevance.
- **Không có kết quả cho truy vấn không có đáp án:** đây có thể là hành vi mong muốn. Không ép hệ thống trả tài liệu bằng cách hạ threshold thiếu kiểm soát.

Tạo một báo cáo lỗi có queryId, cấu hình, các kết quả topK, sourceId, khoảng bằng chứng, score theo adapter và nhận xét của người đánh giá. Không ghi nội dung nhạy cảm hoặc toàn bộ vector vào log dùng chung.

## 9. Các lỗi thí nghiệm thường gặp

- **Thay nhiều yếu tố cùng lúc nhưng không lưu cấu hình:** không xác định được nguyên nhân làm kết quả tăng hoặc giảm.
- **Dùng chung index cho các mô hình khác nhau:** vector có thể thuộc các không gian biểu diễn không tương thích.
- **Không tái lập index sau khi đổi chunking:** dữ liệu lưu không phản ánh cấu hình đang được ghi trong báo cáo.
- **So sánh threshold thô giữa các model:** phân bố score có thể khác nhau; cần hiệu chỉnh theo từng model/backend.
- **Đánh giá theo tên tài liệu thay vì đoạn bằng chứng:** một chunk không chứa thông tin vẫn có thể bị tính là liên quan.
- **Dùng cùng tập validation để chọn và báo cáo cuối:** kết quả có thể bị tối ưu quá mức theo tập đó.
- **Chỉ đo Recall:** topK lớn có thể tăng Recall nhưng đưa nhiều kết quả nhiễu và tăng chi phí bước sinh.
- **Chỉ đo latency trung bình:** p95/p99 mới thể hiện những truy vấn chậm mà người dùng dễ nhận thấy.
- **Không ghi phiên bản corpus và model:** kết quả cũ không thể tái lập sau khi dữ liệu hoặc nhà cung cấp thay đổi.
- **Bỏ qua truy vấn không có đáp án:** hệ thống có thể trả nhiều kết quả yếu dù không có bằng chứng phù hợp.

## 10. Bài tập hoàn thành

Thực hiện một vòng thí nghiệm với corpus và query set đã chuẩn bị:

1. Tạo baseline bằng chunk size 512 token, overlap khoảng 10%, một model embedding, topK 5 và threshold khởi điểm phù hợp backend.
2. Thử ít nhất ba cấu hình chunk size/overlap, giữ nguyên model và tham số tìm kiếm.
3. Chọn hai cấu hình chunking và so sánh ít nhất hai embedding model bằng index riêng.
4. Với cấu hình tốt nhất, chạy ma trận topK gồm 3, 5, 10 và 20.
5. Hiệu chỉnh ít nhất ba ngưỡng similarity trên validation set; báo cáo số kết quả thực tế và tỷ lệ không có kết quả.
6. Tính Precision@k, Recall@k, MRR hoặc nDCG trên cùng tập nhãn.
7. Đo p50/p95 latency, thời gian ingest, chi phí embedding và dung lượng index.
8. Chạy cấu hình đã chọn trên holdout set và so sánh với baseline.
9. Viết nhận xét cho ít nhất năm truy vấn thất bại hoặc có thay đổi thứ hạng đáng kể.
10. Đề xuất cấu hình triển khai cùng điều kiện cần theo dõi sau phát hành.

Bài nộp nên có bảng cấu hình, bảng metric, phiên bản dữ liệu, biểu đồ nếu cần, phân tích trade-off và giải thích tại sao chọn cấu hình cuối. Một kết quả tốt phải cho biết chất lượng được đo trên tập nào, điều kiện nào được giữ cố định và giới hạn nào còn tồn tại.

## 11. Tiêu chí tự đánh giá

- Có corpus và query set phiên bản hóa, nhãn liên quan ở cấp bằng chứng.
- Có baseline được lưu trước khi thay đổi tham số.
- Mỗi mô hình có index tương thích và được embedding bằng đúng model spec.
- Chunk size và overlap được thử có kiểm soát.
- topK và threshold được đánh giá riêng và kết hợp.
- Metric được tính theo cùng quy tắc trên mọi cấu hình.
- Có phân tích nhóm truy vấn và truy vấn không có kết quả.
- Có đo latency, chi phí ingest/embedding và dung lượng lưu trữ.
- Holdout set được giữ riêng đến bước xác nhận cuối.
- Có giải thích lựa chọn dựa trên mục tiêu chất lượng, chi phí và độ trễ.

Khi hoàn thành, người học có thể giải thích bằng số liệu vì sao chọn kích thước chunk, embedding model, topK và similarity threshold cho một workload cụ thể. Quy trình này giúp tối ưu retrieval một cách có kiểm soát, duy trì khả năng tái lập và phát hiện suy giảm chất lượng khi dữ liệu, mô hình hoặc cấu hình vector store thay đổi.

