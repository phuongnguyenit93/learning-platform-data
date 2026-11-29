# similarityThreshold và cách hiệu chỉnh theo dữ liệu thực

Trong hệ thống Retrieval-Augmented Generation (RAG), tìm được một số chunk gần câu hỏi nhất chưa có nghĩa là các chunk đó đủ liên quan để đưa vào ngữ cảnh của mô hình. Vector store thường trả về các ứng viên theo độ tương đồng hoặc khoảng cách giữa embedding của câu hỏi và embedding của tài liệu. `topK` giới hạn số lượng ứng viên, còn `similarityThreshold` đặt ngưỡng để loại những kết quả có mức liên quan thấp hơn mức chấp nhận.

Chọn ngưỡng quá thấp có thể đưa nội dung không liên quan vào prompt, làm câu trả lời nhiễu hoặc suy diễn. Chọn ngưỡng quá cao có thể loại bỏ tài liệu hữu ích, khiến hệ thống trả lời thiếu thông tin dù kho tri thức có đáp án. Vì vậy, không có một giá trị `similarityThreshold` tối ưu cho mọi embedding model, vector store, ngôn ngữ và loại câu hỏi. Ngưỡng cần được hiệu chỉnh bằng dữ liệu truy vấn thực tế có gán nhãn, đánh giá đồng thời precision, recall, tỷ lệ không tìm thấy kết quả và chất lượng câu trả lời cuối cùng.

Trong **SPRING_AI_RAG**, Spring AI cung cấp `VectorStore` và `SearchRequest` để ứng dụng cấu hình truy xuất. Bài học này giải thích ý nghĩa của threshold, cách đọc score đúng theo backend, quy trình xây dựng tập đánh giá, lựa chọn ngưỡng theo mục tiêu nghiệp vụ và cách giám sát khi dữ liệu hoặc embedding model thay đổi.

## 1. Phân biệt topK và similarityThreshold

Hai tham số thường được dùng cùng nhau nhưng giải quyết hai vấn đề khác nhau:

- **`topK`** giới hạn số kết quả tối đa được trả về sau khi xếp hạng ứng viên.
- **`similarityThreshold`** loại kết quả không đạt mức liên quan tối thiểu theo cách diễn giải score của vector store hoặc adapter.

Ví dụ, hệ thống đặt `topK = 8` và threshold minh họa là `0.72`. Vector store có thể tìm các ứng viên, áp dụng điều kiện ngưỡng theo semantics mà adapter hỗ trợ, rồi chỉ trả về tối đa tám kết quả còn hợp lệ. Nếu chỉ có hai kết quả vượt ngưỡng, hệ thống có thể nhận hai kết quả thay vì cố lấp đầy đủ tám vị trí.

| Cấu hình | Tác dụng | Rủi ro nếu chọn không phù hợp |
|---|---|---|
| `topK` thấp | Giới hạn context và chi phí | Bỏ sót các chunk hữu ích ở thứ hạng thấp hơn |
| `topK` cao | Tăng cơ hội tìm được nguồn liên quan | Đưa nhiều chunk nhiễu hoặc trùng lặp vào context |
| Threshold thấp | Giữ lại nhiều ứng viên | Tăng false positive, giảm độ chính xác ngữ cảnh |
| Threshold cao | Chỉ giữ kết quả có score đạt mức nghiêm ngặt | Tăng false negative, bỏ qua nguồn có ích |

Threshold không thay thế `topK`, và `topK` cũng không bảo đảm mọi kết quả đều có liên quan. Một cấu hình truy xuất thường cần cả hai, sau đó có thể bổ sung reranking, khử trùng lặp hoặc giới hạn số chunk theo nguồn.

## 2. Score similarity không giống nhau giữa mọi backend

Trước khi chọn threshold, cần hiểu score mà backend trả về có ý nghĩa gì. Các hệ thống vector có thể dùng cosine similarity, dot product, cosine distance, Euclidean distance hoặc một dạng score đã được adapter chuyển đổi. Không thể giả định rằng score càng cao luôn càng liên quan.

| Đại lượng | Cách diễn giải phổ biến | Hướng tốt hơn |
|---|---|---|
| Cosine similarity | Mức tương đồng góc giữa hai vector; thường nằm trong khoảng -1 đến 1 về mặt toán học | Cao hơn thường tương đồng hơn |
| Cosine distance | Khoảng cách suy ra từ cosine; quy ước cụ thể phụ thuộc backend | Thấp hơn thường gần hơn |
| Euclidean distance (L2) | Khoảng cách hình học giữa hai vector | Thấp hơn thường gần hơn |
| Dot product | Tích vô hướng; phụ thuộc độ lớn vector nếu không chuẩn hóa | Không có ngưỡng phổ quát; phải theo cách model và backend dùng |
| Score đã chuẩn hóa | Giá trị được adapter hoặc hệ thống biến đổi để thuận tiện so sánh | Phải đọc tài liệu và kiểm chứng cách chuẩn hóa |

Ví dụ, một backend có thể trả cosine distance trong khi API ứng dụng hiển thị similarity đã chuyển đổi. Nếu lấy ngưỡng của cosine similarity rồi áp dụng trực tiếp vào cosine distance, kết quả có thể đảo ngược: loại bỏ chunk gần nhất và giữ chunk xa nhất.

Ngoài metric, kết quả còn bị ảnh hưởng bởi việc chuẩn hóa vector. Với cosine similarity, độ lớn vector không phải yếu tố quyết định như dot product; với dot product hoặc L2, chuẩn hóa có thể thay đổi thứ tự và phân bố score. Cần xác nhận embedding model, cách tạo vector, cấu hình index và phép đo của backend nhất quán giữa lúc ingest và query.

**Không chọn threshold dựa trên tên trường `score` hoặc `similarity` đơn thuần.** Hãy kiểm tra tài liệu của vector store adapter đang dùng, xem score mẫu trên dữ liệu đã biết và xác minh bằng truy vấn tích hợp. Cũng cần lưu ý score từ hai model embedding hoặc hai backend khác nhau thường không thể so sánh trực tiếp.

## 3. similarityThreshold trong Spring AI

Spring AI cho phép cấu hình ngưỡng trong `SearchRequest` để giới hạn kết quả của `VectorStore`. Ví dụ dưới đây minh họa cách đặt `topK` và threshold:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

class KnowledgeRetriever {

    private final VectorStore vectorStore;

    KnowledgeRetriever(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    List<Document> retrieve(String question) {
        SearchRequest request = SearchRequest.builder()
            .query(question)
            .topK(8)
            .similarityThreshold(0.72)
            .build();

        return vectorStore.similaritySearch(request);
    }
}
```

Giá trị `0.72` chỉ là ví dụ cú pháp, không phải ngưỡng khuyến nghị. API, giá trị mặc định, phạm vi hợp lệ và cách adapter thực thi threshold có thể thay đổi theo phiên bản Spring AI và implementation vector store. Một số backend lọc trực tiếp trong truy vấn; một số adapter có thể áp dụng điều kiện sau khi nhận kết quả hoặc chuyển đổi score. Cần đối chiếu đúng phiên bản thư viện và backend trước khi dựa vào hành vi cụ thể.

Nếu adapter trả `Document` có score, hãy kiểm tra score đó được biểu diễn theo chiều nào và có được giữ lại sau bước lọc hay không. Không dùng một threshold toàn cục cho nhiều vector store chỉ vì chúng cùng được truy cập qua abstraction `VectorStore`.

## 4. Threshold ảnh hưởng precision và recall

Để hiệu chỉnh threshold, cần định nghĩa thế nào là một kết quả liên quan. Với mỗi câu hỏi đánh giá, xác định các tài liệu hoặc chunk chuẩn có thể hỗ trợ câu trả lời. Khi đó có thể phân loại kết quả:

- **True positive (TP):** chunk được truy xuất và thực sự liên quan.
- **False positive (FP):** chunk được truy xuất nhưng không hỗ trợ câu hỏi.
- **False negative (FN):** chunk liên quan có trong kho nhưng không được truy xuất.
- **True negative (TN):** chunk không liên quan và không được truy xuất; trong retrieval quy mô lớn, TN thường khó đếm đầy đủ vì số tài liệu không liên quan rất lớn.

Hai chỉ số nền tảng:

\[
Precision = \frac{TP}{TP + FP}
\]

\[
Recall = \frac{TP}{TP + FN}
\]

Threshold tăng thường làm tập kết quả nhỏ lại. Trong nhiều hệ thống, precision có thể tăng vì những kết quả yếu bị loại, nhưng recall có thể giảm vì một số chunk hữu ích không đạt ngưỡng. Đây là xu hướng thường gặp, không phải định luật bảo đảm cho mọi backend hay mọi tập dữ liệu.

Ví dụ, một trợ lý hỏi đáp chính sách có thể ưu tiên precision cao để tránh đưa điều khoản không liên quan vào câu trả lời. Một hệ thống tìm kiếm nội bộ cho phép người dùng xem nhiều tài liệu có thể chấp nhận recall cao hơn, sau đó hiển thị kết quả để người dùng tự đánh giá. Với câu hỏi về quy trình an toàn hoặc điều kiện pháp lý, cần tránh bỏ sót ngoại lệ quan trọng; ngưỡng quá cao có thể gây rủi ro dù các kết quả còn lại có vẻ rất chính xác.

## 5. Vì sao không thể chọn một con số threshold theo cảm tính?

Score phụ thuộc vào nhiều yếu tố:

- Embedding model, phiên bản model và tokenizer.
- Ngôn ngữ truy vấn và ngôn ngữ tài liệu; dữ liệu tiếng Việt, tiếng Anh hoặc song ngữ có thể có phân bố score khác nhau.
- Cách chunking, độ dài chunk, overlap và chất lượng parser.
- Metric và cấu hình vector index của backend.
- Cách chuẩn hóa vector và cách adapter chuyển đổi score.
- Loại câu hỏi, mức độ cụ thể, từ đồng nghĩa và thông tin người dùng cung cấp.
- Metadata filter, tenant, phiên bản tài liệu và tập ứng viên được tìm kiếm.

Một threshold hoạt động tốt trên câu hỏi tiếng Anh có thể loại bỏ các chunk tiếng Việt hữu ích. Một threshold hiệu quả cho tài liệu FAQ ngắn có thể không phù hợp với tài liệu kỹ thuật dài. Khi thay embedding model hoặc thay chiến lược chunking, phân bố score có thể thay đổi dù nội dung nguồn không đổi.

Vì vậy, không nên sao chép một giá trị từ ví dụ, blog hoặc môi trường khác rồi coi đó là chuẩn production. Hãy dùng dữ liệu của chính ứng dụng để xác định ngưỡng.

## 6. Xây dựng tập dữ liệu hiệu chỉnh có gán nhãn

Một tập đánh giá tốt cần phản ánh cách người dùng thực sự hỏi và cách hệ thống được phép trả lời. Với mỗi câu hỏi, lưu ít nhất:

| Trường | Ý nghĩa |
|---|---|
| `query_id` | ID ổn định của câu hỏi |
| `question` | Câu hỏi đã được ẩn hoặc làm sạch dữ liệu nhạy cảm |
| `language` | Ngôn ngữ hoặc nhóm ngôn ngữ |
| `query_type` | Tra cứu định nghĩa, quy trình, so sánh, câu hỏi cụ thể hoặc ngoài phạm vi |
| `relevant_source_ids` | Danh sách tài liệu nguồn có thể hỗ trợ câu trả lời |
| `relevant_chunk_ids` | Chunk chuẩn nếu có nhãn ở mức chunk |
| `answerable` | Có đủ bằng chứng trong kho hay không |
| `expected_behavior` | Trả lời, hỏi lại hoặc từ chối kết luận do thiếu nguồn |

Nên có các nhóm câu hỏi sau:

1. Câu hỏi có đáp án rõ ràng trong một chunk.
2. Câu hỏi cần tổng hợp nhiều chunk hoặc nhiều tài liệu.
3. Câu hỏi diễn đạt khác từ ngữ trong tài liệu.
4. Câu hỏi ngắn, mơ hồ hoặc thiếu thực thể cần thiết.
5. Câu hỏi không có đáp án trong kho tri thức.
6. Câu hỏi ở nhiều ngôn ngữ và có thuật ngữ chuyên ngành.
7. Câu hỏi có metadata filter như tenant, phiên bản hoặc loại tài liệu.
8. Câu hỏi về ngoại lệ, phủ định, điều kiện và mốc thời gian.

Nhãn liên quan nên được xác nhận bởi người hiểu miền nghiệp vụ. Có thể dùng đánh giá viên để hỗ trợ gán nhãn, nhưng cần rà soát các trường hợp mơ hồ và bất đồng. Không nên chỉ gán nhãn dựa trên việc một chunk có từ khóa giống câu hỏi; chunk phải thực sự hỗ trợ thông tin cần trả lời.

Chia dữ liệu thành tập hiệu chỉnh và tập kiểm tra độc lập. Tập hiệu chỉnh dùng để chọn threshold; tập kiểm tra dùng để đánh giá khả năng tổng quát hóa. Nếu cùng một tài liệu hoặc các câu hỏi gần như trùng lặp xuất hiện ở cả hai tập, kết quả có thể lạc quan giả tạo.

## 7. Quy trình tìm ngưỡng bằng thực nghiệm

Thực hiện hiệu chỉnh theo một quy trình có thể lặp lại:

1. Cố định embedding model, vector store, metric, cách chuẩn hóa, chunking và metadata filter.
2. Chạy toàn bộ câu hỏi trên tập hiệu chỉnh với threshold rất thấp hoặc chế độ lấy đủ ứng viên để quan sát phân bố score.
3. Lưu score, thứ hạng, chunk ID, source ID và nhãn liên quan cho từng kết quả.
4. Thử một dải threshold phù hợp với semantics score của backend.
5. Với từng threshold, tính precision, recall, số kết quả trung bình, tỷ lệ truy vấn không có kết quả và độ đa dạng nguồn.
6. Đánh giá thêm câu trả lời cuối cùng: tính đúng, mức bám nguồn, dẫn chứng và hành vi khi không đủ bằng chứng.
7. Chọn ngưỡng đáp ứng mục tiêu nghiệp vụ, xác nhận trên tập kiểm tra độc lập.
8. Ghi lại model, backend, metric, phiên bản dữ liệu và ngày hiệu chỉnh cùng threshold đã chọn.

Không chỉ chọn ngưỡng tối đa hóa F1 nếu chi phí của false positive và false negative khác nhau. F1 là trung bình điều hòa của precision và recall, hữu ích khi cần cân bằng hai chỉ số, nhưng không thể thay thế yêu cầu nghiệp vụ. Với hệ thống cần tránh kết luận sai, có thể đặt precision tối thiểu rồi tối ưu recall trong giới hạn đó. Với hệ thống khám phá tri thức, có thể đặt recall tối thiểu rồi kiểm soát số kết quả nhiễu.

## 8. Ví dụ đọc kết quả hiệu chỉnh

Giả sử tập đánh giá đã được chạy qua cùng một embedding model và backend. Bảng dưới đây chỉ là số liệu minh họa để giải thích cách đọc kết quả, không phải benchmark hoặc threshold khuyến nghị:

| Threshold | Precision@5 | Recall@5 | Truy vấn có ít nhất một kết quả | Số kết quả trung bình |
|---:|---:|---:|---:|---:|
| 0.50 | 0.68 | 0.94 | 98% | 4.7 |
| 0.60 | 0.76 | 0.89 | 94% | 4.1 |
| 0.70 | 0.84 | 0.80 | 86% | 3.2 |
| 0.80 | 0.91 | 0.62 | 69% | 2.0 |

Khi threshold tăng, bảng minh họa cho thấy kết quả trung bình ít đi, precision tăng và recall giảm. Nếu ứng dụng yêu cầu không bỏ sót nguồn chính sách, ngưỡng 0.80 có thể quá nghiêm ngặt dù precision cao. Nếu ứng dụng ưu tiên chỉ đưa các nguồn rất chắc chắn vào prompt, ngưỡng đó có thể đáng cân nhắc nhưng phải kiểm tra tỷ lệ câu hỏi không còn kết quả.

Tỷ lệ truy vấn có kết quả là một chỉ số quan trọng. Nếu threshold cao khiến nhiều truy vấn không có kết quả, ứng dụng cần có hành vi fallback: hỏi lại, thông báo chưa tìm thấy bằng chứng hoặc chuyển sang một chiến lược tìm kiếm khác được kiểm soát. Không nên tự động hạ threshold mà không ghi nhận lý do và phạm vi.

## 9. Đánh giá theo loại truy vấn và ngôn ngữ

Một threshold toàn cục dễ triển khai nhưng có thể che giấu nhóm truy vấn hoạt động kém. Hãy phân tích score và chất lượng theo các chiều:

- Ngôn ngữ câu hỏi và ngôn ngữ tài liệu.
- Loại truy vấn: định nghĩa, quy trình, so sánh, tra cứu phiên bản hoặc câu hỏi không có đáp án.
- Độ dài câu hỏi và mức độ cụ thể.
- Loại tài liệu: FAQ, hướng dẫn, chính sách, đặc tả kỹ thuật hoặc mã nguồn.
- Tenant, phạm vi dữ liệu và metadata filter.
- Truy vấn có cần nhiều nguồn hoặc nhiều chunk liền kề hay không.

Nếu phân bố score khác nhau rõ rệt giữa các nhóm, có thể cân nhắc threshold riêng theo nhóm truy vấn hoặc một bước reranking chung. Tuy nhiên, việc chọn threshold theo ngôn ngữ hoặc tenant phải dựa trên dữ liệu đủ lớn và được đánh giá độc lập; không nên tạo nhiều ngưỡng chỉ để khớp với một tập nhỏ.

Đặc biệt, threshold không được dùng để thay thế phân quyền. Tenant filter, quyền tài liệu và trạng thái xuất bản phải được áp dụng từ danh tính đã xác thực trước hoặc trong quá trình truy xuất. Một chunk có score cao vẫn phải bị loại nếu người dùng không có quyền truy cập.

## 10. Kết hợp threshold với reranking và hậu xử lý

Vector similarity thường là bước tìm ứng viên nhanh. Reranker có thể đánh giá lại cặp query-document bằng một mô hình khác để sắp xếp chính xác hơn. Khi có reranker, threshold có thể được áp dụng ở hai nơi:

1. Ngưỡng sơ bộ ở vector search để giới hạn ứng viên yếu.
2. Ngưỡng hoặc chính sách chọn kết quả sau reranking để quyết định chunk nào vào context.

Score của vector search và score của reranker có thể có thang đo hoàn toàn khác nhau. Không dùng chung một threshold cho cả hai. Hãy hiệu chỉnh riêng trên tập đánh giá tương ứng.

Hậu xử lý cũng có thể bao gồm:

- Khử trùng lặp các chunk có nội dung gần giống nhau.
- Giới hạn số chunk từ cùng một tài liệu.
- Hợp nhất các chunk liền kề khi chúng có cùng nguồn và vùng nội dung liên tục.
- Giữ lại metadata nguồn, vị trí, phiên bản và điểm liên quan để dẫn chứng.
- Kiểm tra tổng token context trước khi gọi chat model.

Threshold chỉ quyết định một tiêu chí liên quan dựa trên score. Nó không xác nhận rằng chunk đầy đủ, mới nhất, không mâu thuẫn hoặc đủ bằng chứng để trả lời. Các bước kiểm tra khác vẫn cần thiết.

## 11. Xử lý trường hợp không có kết quả vượt ngưỡng

Một câu hỏi có thể không có đáp án trong kho tài liệu, hoặc đáp án tồn tại nhưng score không đạt threshold. Hai trường hợp này không hoàn toàn giống nhau. Ứng dụng nên phân biệt:

- Không có ứng viên phù hợp trong kho.
- Có ứng viên nhưng tất cả đều dưới threshold.
- Có ứng viên nhưng bị metadata filter loại vì không thuộc phạm vi.
- Có kết quả nhưng nội dung mâu thuẫn hoặc phiên bản đã hết hiệu lực.
- Có kết quả đủ liên quan nhưng chưa đủ để kết luận câu hỏi phức hợp.

Một chính sách fallback có thể thực hiện như sau:

1. Nếu không có kết quả vượt threshold, trả thông báo chưa tìm thấy nguồn đủ liên quan.
2. Nếu phù hợp với nghiệp vụ, hỏi người dùng làm rõ thực thể, thời gian hoặc phạm vi.
3. Có thể chạy một chiến lược tìm kiếm bổ sung đã được kiểm soát, chẳng hạn hybrid search hoặc truy vấn metadata chính xác.
4. Nếu dùng ngưỡng dự phòng thấp hơn, ghi rõ đó là nhánh fallback và đánh giá riêng chất lượng của nó.
5. Không yêu cầu LLM tự suy đoán câu trả lời khi context không có bằng chứng.

Không nên bỏ threshold hoàn toàn trong trường hợp không có kết quả rồi đưa mọi ứng viên vào prompt. Fallback phải có giới hạn và có thể quan sát.

## 12. Theo dõi và hiệu chỉnh lại khi hệ thống thay đổi

Threshold không phải cấu hình đặt một lần rồi giữ mãi. Phân bố score có thể thay đổi khi:

- Thay embedding model hoặc phiên bản model.
- Thay tokenizer, chuẩn hóa văn bản hoặc chiến lược chunking.
- Thay overlap, metadata schema hoặc bộ lọc.
- Nạp thêm loại tài liệu, ngôn ngữ hoặc nguồn dữ liệu mới.
- Thay vector database, metric, index hoặc cấu hình chuẩn hóa.
- Câu hỏi người dùng thay đổi theo thời gian.

Nên theo dõi các metric vận hành:

| Nhóm | Metric |
|---|---|
| Retrieval | Score p50/p90, số kết quả vượt threshold, tỷ lệ không có kết quả |
| Chất lượng | Precision@k, Recall@k, MRR hoặc nDCG trên tập đánh giá định kỳ |
| Context | Số chunk, số nguồn, duplicate ratio và tổng token context |
| Generation | Answer faithfulness, citation coverage, tỷ lệ trả lời không đủ bằng chứng |
| Vận hành | Latency retrieval, latency reranking, lỗi backend và chi phí mỗi truy vấn |
| Công bằng dữ liệu | Các chỉ số tách theo ngôn ngữ, loại tài liệu và nhóm truy vấn |

Không ghi nội dung câu hỏi hoặc tài liệu nhạy cảm vào metric label. Dùng ID truy vấn giả danh hoặc trace có kiểm soát, và giới hạn thời gian lưu dữ liệu phục vụ đánh giá. Khi phát hiện drift, chạy lại bộ hiệu chỉnh trên tập dữ liệu cập nhật trước khi thay đổi threshold production.

Nên version hóa threshold cùng embedding model, vector store, metric, chunking version và tập đánh giá. Nếu rollback model hoặc index, cần khôi phục threshold tương ứng; không mang một ngưỡng đã hiệu chỉnh cho không gian embedding mới sang index cũ.

## 13. Quy trình thực hành trong ứng dụng Spring AI RAG

Khi đưa `similarityThreshold` vào ứng dụng, hãy thực hiện theo trình tự:

1. Xác định vector store backend, metric, chiều score và cách adapter biểu diễn kết quả.
2. Xác nhận embedding model dùng khi ingest giống model được dùng khi embed query, hoặc có chiến lược tương thích đã được kiểm chứng.
3. Chuẩn bị tập câu hỏi thực tế có nhãn nguồn liên quan, câu hỏi ngoài phạm vi và câu hỏi nhiều ngôn ngữ.
4. Chạy retrieval với threshold thấp để thu thập phân bố score, thứ hạng và kết quả.
5. Thử nhiều ngưỡng, tính precision, recall, coverage, số kết quả và độ đa dạng nguồn.
6. Đánh giá câu trả lời và dẫn nguồn ở mỗi cấu hình, không chỉ đo score retrieval.
7. Chọn ngưỡng theo chi phí của false positive/false negative và xác nhận trên tập kiểm tra độc lập.
8. Đặt `topK`, threshold, fallback và giới hạn context thành cấu hình có version.
9. Theo dõi score distribution, tỷ lệ không có kết quả, chất lượng theo ngôn ngữ và drift.
10. Hiệu chỉnh lại khi model, dữ liệu, chunking hoặc backend thay đổi.

Một threshold tốt là ngưỡng được chứng minh phù hợp với dữ liệu, model và mục tiêu của ứng dụng. Trong Spring AI, `similarityThreshold` giúp biểu đạt chính sách lọc ở tầng truy xuất; chất lượng thực tế còn phụ thuộc score semantics của backend, tập đánh giá có nhãn, metadata filter, reranking và cách ứng dụng xử lý khi không có đủ bằng chứng.

## 14. Tự kiểm tra

1. `topK` và `similarityThreshold` giải quyết hai vấn đề gì khác nhau?
2. Vì sao không thể lấy ngưỡng cosine similarity áp dụng trực tiếp cho cosine distance?
3. Threshold tăng thường tác động thế nào đến precision, recall và tỷ lệ truy vấn có kết quả?
4. Cần có những loại câu hỏi nào trong tập dữ liệu hiệu chỉnh threshold?
5. Vì sao cần tách tập hiệu chỉnh và tập kiểm tra độc lập?
6. Khi thay embedding model hoặc chiến lược chunking, vì sao cần đánh giá lại threshold?
7. Nếu không có chunk nào vượt threshold, ứng dụng nên xử lý thế nào để tránh mô hình tự suy đoán?
