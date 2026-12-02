# Đo Precision@K, Recall@K, MRR và nDCG

Một hệ thống tìm kiếm vector có thể trả về kết quả nhanh nhưng chưa chắc đưa đúng tài liệu lên đầu danh sách. Khi đánh giá chất lượng retrieval trong Spring AI, cần một tập truy vấn có nhãn liên quan và các chỉ số phản ánh những khía cạnh khác nhau của thứ hạng. Bốn chỉ số thường dùng là **Precision@K, Recall@K, Mean Reciprocal Rank (MRR) và normalized Discounted Cumulative Gain (nDCG)**.

Precision@K cho biết trong K kết quả đầu có bao nhiêu kết quả liên quan. Recall@K đo tỷ lệ tài liệu liên quan đã tìm được trong tổng số tài liệu liên quan đã biết. MRR tập trung vào vị trí của kết quả liên quan đầu tiên. nDCG đánh giá thứ hạng với nhiều mức độ liên quan, đồng thời ưu tiên tài liệu phù hợp xuất hiện ở vị trí cao.

Các chỉ số này bổ sung cho nhau. Không nên dùng riêng một con số để kết luận hệ thống retrieval tốt hay kém. Kết quả cần được tính trên tập truy vấn đại diện, với nhãn relevance rõ ràng, cùng corpus và cấu hình được ghi phiên bản.

## 1. Chuẩn bị dữ liệu đánh giá retrieval

Trước khi tính metric, cần có một tập truy vấn và danh sách tài liệu được đánh giá mức độ liên quan cho từng truy vấn. Tập nhãn này thường được gọi là relevance judgments hoặc qrels.

Một bản ghi đánh giá nên chứa:

| Trường | Ý nghĩa |
|---|---|
| queryId | Định danh truy vấn ổn định |
| queryText | Nội dung câu hỏi hoặc truy vấn |
| expectedContext | Ngữ cảnh người dùng và điều kiện nghiệp vụ liên quan |
| relevantDocumentIds | Các tài liệu được đánh giá là liên quan |
| relevanceGrade | Mức độ liên quan của từng tài liệu nếu dùng nhãn nhiều mức |
| corpusVersion | Phiên bản tập dữ liệu được tìm kiếm |
| evaluatorVersion | Phiên bản hướng dẫn hoặc quy trình gán nhãn |

Ví dụ một truy vấn:

~~~json
{
  "queryId": "q-refund-001",
  "queryText": "Tôi có thể yêu cầu hoàn tiền trong bao lâu?",
  "relevance": {
    "policy-refund-eligibility": 3,
    "policy-refund-process": 2,
    "faq-refund-window": 2,
    "policy-payment": 1
  }
}
~~~

Mức relevance có thể được quy ước như sau:

| Điểm | Ý nghĩa gợi ý |
|---:|---|
| 3 | Trực tiếp trả lời câu hỏi, có đủ điều kiện hoặc thông tin cần thiết |
| 2 | Liên quan rõ ràng và hỗ trợ trả lời, nhưng chưa đầy đủ |
| 1 | Có ngữ cảnh hữu ích hoặc liên quan gián tiếp |
| 0 | Không liên quan hoặc không hỗ trợ trả lời |

Rubric phải được thống nhất với nghiệp vụ. Một tài liệu chỉ nhắc cùng chủ đề chưa chắc đã đủ liên quan để trả lời câu hỏi. Nếu câu hỏi yêu cầu thời hạn hoàn tiền, tài liệu nói về phương thức thanh toán có thể chỉ có liên quan gián tiếp.

## 2. Xây dựng qrels đáng tin cậy

Chất lượng metric phụ thuộc trực tiếp vào chất lượng nhãn. Nếu qrels thiếu tài liệu liên quan hoặc đánh giá không nhất quán, metric có thể phản ánh lỗi của tập nhãn thay vì lỗi retrieval.

Quy trình gán nhãn nên gồm:

1. Thu thập truy vấn thực tế hoặc truy vấn được xây dựng từ các nhu cầu nghiệp vụ đại diện.
2. Xác định tài liệu nào trong corpus có thể trả lời hoặc hỗ trợ từng truy vấn.
3. Tạo tập ứng viên bằng nhiều phương pháp, chẳng hạn lexical search, vector search và truy xuất hiện tại.
4. Đưa các ứng viên cho người có hiểu biết nghiệp vụ đánh giá theo rubric thống nhất.
5. Ghi nhận tài liệu liên quan bị bỏ sót và bất đồng giữa người đánh giá.
6. Rà soát các truy vấn có nhãn không đủ hoặc có nhiều cách hiểu.

Không chỉ gán nhãn những tài liệu mà hệ thống hiện tại đã trả về. Nếu chỉ đánh giá kết quả hiện có, tập qrels có thể bỏ sót tài liệu mà một hệ thống tốt hơn tìm được. Nên tạo candidate pool từ nhiều phương pháp và bổ sung đánh giá khi phát hiện tài liệu liên quan mới.

Tài liệu chưa được đánh giá không nhất thiết là tài liệu không liên quan. Trong một số bộ qrels, tài liệu không có nhãn được quy ước như non-relevant để tính metric; điều này có thể làm giảm độ tin cậy nếu candidate pool chưa đầy đủ. Cần ghi rõ chính sách đối với tài liệu unjudged.

## 3. Precision@K

Precision@K đo tỷ lệ kết quả liên quan trong K vị trí đầu của danh sách retrieval:

\[
P@K = \frac{\text{số tài liệu liên quan trong top K}}{K}
\]

Với đánh giá nhị phân, tài liệu được xem là liên quan khi relevance grade lớn hơn 0 hoặc đạt ngưỡng nghiệp vụ đã chọn.

Ví dụ, hệ thống trả 5 tài liệu và có 3 tài liệu liên quan:

\[
P@5 = \frac{3}{5} = 0.6
\]

Precision@5 bằng 0.6 nghĩa là 60% vị trí trong top 5 chứa tài liệu liên quan theo qrels.

### 3.1. Khi nào Precision@K hữu ích?

Precision@K phù hợp khi ứng dụng muốn hạn chế kết quả nhiễu trong danh sách ngắn mà người dùng hoặc LLM sẽ đọc:

- Chỉ hiển thị ba đến năm tài liệu đầu.
- Giới hạn số chunk đưa vào context window.
- Chi phí xử lý mỗi tài liệu cao.
- Kết quả không liên quan có thể làm câu trả lời sai lệch.

Precision cao cho biết danh sách đầu ít nhiễu. Tuy nhiên, precision cao không có nghĩa hệ thống tìm được tất cả tài liệu liên quan. Một truy vấn có 20 tài liệu liên quan nhưng hệ thống chỉ trả hai tài liệu đúng trong top 2 vẫn có P@2 bằng 1.0.

### 3.2. Trường hợp trả ít hơn K kết quả

Quy ước phổ biến của Precision@K dùng mẫu số K, ngay cả khi hệ thống trả ít hơn K tài liệu. Ví dụ, yêu cầu top 5 nhưng chỉ có hai kết quả và cả hai đều liên quan thì P@5 bằng 2/5 = 0.4. Một số công cụ hoặc báo cáo có thể dùng số kết quả thực trả làm mẫu số; nếu chọn cách đó, phải ghi rõ vì các giá trị không còn so sánh trực tiếp được với quy ước chuẩn.

Trong bài đánh giá retrieval, nên yêu cầu backend trả đủ K nếu có thể và thống nhất một quy ước cho mọi lần đo.

## 4. Recall@K

Recall@K đo tỷ lệ tài liệu liên quan đã tìm thấy trong K vị trí đầu, trên tổng số tài liệu liên quan đã biết:

\[
R@K = \frac{\text{số tài liệu liên quan trong top K}}{\text{tổng số tài liệu liên quan trong qrels}}
\]

Ví dụ, qrels có bốn tài liệu liên quan và top 5 tìm được ba tài liệu:

\[
R@5 = \frac{3}{4} = 0.75
\]

Recall@5 bằng 0.75 nghĩa là hệ thống tìm được 75% số tài liệu liên quan đã được gán nhãn.

### 4.1. Khi nào Recall@K hữu ích?

Recall@K quan trọng khi bỏ sót tài liệu có thể làm câu trả lời thiếu thông tin:

- Câu hỏi cần tổng hợp nhiều quy định hoặc nhiều nguồn.
- Quy trình nghiệp vụ có nhiều điều kiện nằm ở các tài liệu khác nhau.
- Hệ thống cần tìm đủ bằng chứng trước khi tổng hợp.
- Retrieval là bước candidate generation cho reranker hoặc bước xử lý tiếp theo.

Recall thấp có thể khiến tài liệu quan trọng không bao giờ tới được reranker hoặc LLM, dù các bước sau hoạt động tốt.

### 4.2. Recall phụ thuộc vào độ đầy đủ của qrels

Mẫu số của Recall@K là số tài liệu liên quan đã biết. Nếu qrels bỏ sót tài liệu liên quan, recall tính được có thể cao hoặc thấp sai lệch. Với truy vấn có nhiều tài liệu phù hợp, cần đầu tư vào việc tìm và đánh giá đủ candidate.

Nếu một truy vấn không có tài liệu liên quan trong qrels, Recall không xác định vì mẫu số bằng 0. Nên loại truy vấn đó khỏi phép tính Recall trung bình và báo cáo số truy vấn bị loại; hoặc xử lý nó trong nhóm truy vấn không có câu trả lời theo một quy ước riêng.

## 5. Mean Reciprocal Rank (MRR)

MRR đo vị trí của kết quả liên quan đầu tiên. Reciprocal Rank (RR) của một truy vấn là nghịch đảo vị trí của tài liệu liên quan đầu tiên:

\[
RR(q) = \frac{1}{rank_{\text{first relevant}}}
\]

Nếu không có kết quả liên quan trong danh sách được đánh giá, RR bằng 0. MRR là trung bình RR trên tập truy vấn:

\[
MRR = \frac{1}{|Q|}\sum_{q \in Q} RR(q)
\]

Ví dụ:

| Truy vấn | Vị trí tài liệu liên quan đầu tiên | RR |
|---|---:|---:|
| Q1 | 1 | 1.00 |
| Q2 | 2 | 0.50 |
| Q3 | 4 | 0.25 |
| Q4 | Không tìm thấy | 0.00 |

\[
MRR = \frac{1 + 0.5 + 0.25 + 0}{4} = 0.4375
\]

MRR cao hơn cho biết người dùng thường gặp một kết quả liên quan sớm hơn trong danh sách.

### 5.1. Khi nào MRR hữu ích?

MRR phù hợp với tình huống người dùng chỉ cần tìm thấy một kết quả tốt đầu tiên:

- Hỏi đáp có một tài liệu chính trả lời câu hỏi.
- Tìm một hướng dẫn hoặc một trang quy định phù hợp nhất.
- Search UI ưu tiên tài liệu đầu tiên để người dùng mở.
- Hệ thống cần đo khả năng đưa câu trả lời đầu tiên lên vị trí cao.

MRR không đo số lượng tài liệu liên quan sau kết quả đầu tiên. Một danh sách có một tài liệu tốt ở vị trí 1 và nhiều tài liệu liên quan khác ở cuối có thể có MRR cao dù recall thấp. Vì vậy, không dùng MRR thay cho Recall@K hoặc nDCG.

### 5.2. MRR theo cutoff

Nếu chỉ lấy top K, có thể tính reciprocal rank trên danh sách top K: tài liệu liên quan đầu tiên nằm ngoài K được xem như không tìm thấy và RR bằng 0. Cần ghi rõ cutoff, ví dụ MRR@10, nếu danh sách đánh giá bị giới hạn.

Với truy vấn vốn không có tài liệu trả lời, cần xác định có đưa vào MRR hay không. Nếu mục tiêu là đo khả năng tìm được câu trả lời cho các truy vấn có đáp án, nên tách nhóm no-answer ra khỏi mẫu số MRR và báo cáo riêng tỷ lệ false positive/no-result. Nếu đưa truy vấn no-answer vào, quy tắc tính cần được công bố rõ.

## 6. normalized Discounted Cumulative Gain (nDCG)

nDCG đánh giá thứ hạng khi tài liệu có nhiều mức độ liên quan. Chỉ số này thưởng cho tài liệu có relevance cao xuất hiện ở vị trí đầu và giảm điểm của tài liệu xuất hiện càng sâu trong danh sách.

Đầu tiên tính Discounted Cumulative Gain (DCG):

\[
DCG@K = \sum_{i=1}^{K}
\frac{2^{rel_i}-1}{\log_2(i+1)}
\]

Trong đó:

- \(rel_i\) là relevance grade của tài liệu ở vị trí i.
- \(2^{rel_i}-1\) là gain, thể hiện mức lợi ích của tài liệu.
- \(\log_2(i+1)\) là discount, làm giảm đóng góp của tài liệu ở vị trí thấp hơn.

Tiếp theo, sắp xếp các tài liệu theo relevance grade giảm dần để tính Ideal DCG (IDCG), tức DCG tối đa có thể đạt được với tập tài liệu liên quan đó:

\[
nDCG@K = \frac{DCG@K}{IDCG@K}
\]

Nếu IDCG bằng 0 vì không có tài liệu liên quan được gán nhãn, nDCG không xác định cho truy vấn đó. Cần loại khỏi phép tính trung bình hoặc xử lý theo chính sách đánh giá riêng.

Với quy ước gain trên, nDCG nằm trong khoảng 0 đến 1 khi thứ hạng được tính trên cùng tập qrels và chính sách nhãn. Giá trị càng gần 1 nghĩa là thứ hạng càng gần thứ tự lý tưởng.

## 7. Ví dụ tính cả bốn chỉ số

Giả sử một truy vấn có bốn tài liệu liên quan trong qrels:

| Document | Relevance grade |
|---|---:|
| doc-A | 3 |
| doc-C | 2 |
| doc-D | 1 |
| doc-F | 1 |

Hệ thống trả top 4:

| Vị trí | Document | Relevance grade |
|---:|---|---:|
| 1 | doc-A | 3 |
| 2 | doc-X | 0 |
| 3 | doc-C | 2 |
| 4 | doc-D | 1 |

Với ngưỡng relevant lớn hơn 0:

\[
P@4 = \frac{3}{4} = 0.75
\]

Trong bốn tài liệu liên quan, hệ thống tìm được ba:

\[
R@4 = \frac{3}{4} = 0.75
\]

Tài liệu liên quan đầu tiên ở vị trí 1:

\[
RR = \frac{1}{1} = 1
\]

DCG@4:

\[
DCG@4 = (2^3-1) + \frac{0}{\log_2 3}
 + \frac{2^2-1}{\log_2 4}
 + \frac{2^1-1}{\log_2 5}
\]

\[
DCG@4 \approx 7 + 0 + 1.5 + 0.4307 = 8.9307
\]

Thứ tự lý tưởng là doc-A, doc-C, doc-D, doc-F với grade 3, 2, 1, 1:

\[
IDCG@4 = (2^3-1) + \frac{2^2-1}{\log_2 3}
 + \frac{1}{\log_2 4}
 + \frac{1}{\log_2 5}
\]

\[
IDCG@4 \approx 7 + 1.8928 + 0.5 + 0.4307 = 9.8235
\]

Do đó:

\[
nDCG@4 \approx \frac{8.9307}{9.8235} \approx 0.909
\]

Kết quả minh họa:

| Metric | Giá trị | Diễn giải |
|---|---:|---|
| Precision@4 | 0.75 | Ba trong bốn vị trí đầu là liên quan |
| Recall@4 | 0.75 | Tìm được ba trong bốn tài liệu liên quan |
| RR | 1.00 | Tài liệu liên quan đầu tiên ở vị trí 1 |
| nDCG@4 | 0.909 | Thứ hạng khá gần thứ tự lý tưởng nhưng có một vị trí nhiễu |

Ví dụ cho thấy MRR đạt 1.0 nhưng nDCG vẫn thấp hơn 1 vì các tài liệu liên quan còn lại chưa được xếp theo thứ tự tốt nhất. Chỉ số đầu tiên không phản ánh chất lượng của toàn bộ danh sách.

## 8. So sánh ý nghĩa của bốn metric

| Metric | Câu hỏi metric trả lời | Tập trung vào | Hạn chế chính |
|---|---|---|---|
| Precision@K | Trong top K có bao nhiêu kết quả đúng? | Độ sạch của danh sách đầu | Không phản ánh tài liệu liên quan bị bỏ sót ngoài top K |
| Recall@K | Đã tìm được bao nhiêu trong tổng tài liệu liên quan? | Độ bao phủ | Phụ thuộc qrels đầy đủ |
| MRR | Kết quả liên quan đầu tiên xuất hiện ở vị trí nào? | First useful result | Bỏ qua các kết quả liên quan phía sau |
| nDCG@K | Các tài liệu có mức liên quan khác nhau được xếp tốt đến đâu? | Chất lượng thứ hạng toàn danh sách | Cần rubric relevance nhiều mức đáng tin cậy |

Chọn metric chính theo mục tiêu sản phẩm:

- Nếu context window nhỏ và cần ít nhiễu, theo dõi Precision@K.
- Nếu cần thu thập đủ bằng chứng từ nhiều tài liệu, theo dõi Recall@K.
- Nếu người dùng cần một kết quả tốt đầu tiên, theo dõi MRR.
- Nếu mức độ liên quan khác nhau và vị trí tài liệu quan trọng, theo dõi nDCG@K.

Một dashboard retrieval nên hiển thị nhiều metric cạnh nhau thay vì gộp thành một điểm duy nhất. Nếu buộc phải có một mục tiêu tối ưu chính, hãy chọn theo rủi ro nghiệp vụ và giữ các metric còn lại làm guardrail.

## 9. Chọn K và ngưỡng relevance

K là số vị trí đầu được dùng để đánh giá. K nên phản ánh số tài liệu mà hệ thống thực sự sử dụng:

- Search UI có thể quan tâm P@3 hoặc MRR@5.
- RAG có thể cần Recall@10 hoặc nDCG@10 trước khi đưa context vào bước generation.
- Candidate generation cho reranker có thể cần Recall@50 hoặc Recall@100.

Không chỉ báo cáo một K. Đo ở nhiều cutoff như 1, 3, 5, 10 và 20 để thấy chất lượng thay đổi theo độ sâu. Khi so sánh hai cấu hình, dùng cùng cutoff và cùng tập truy vấn.

Với Precision và Recall nhị phân, phải xác định ngưỡng grade được xem là relevant. Ví dụ:

- grade lớn hơn 0: mọi tài liệu có ích đều được tính.
- grade từ 2 trở lên: chỉ tài liệu có liên quan rõ ràng mới được tính.
- grade bằng 3: chỉ tài liệu trả lời trực tiếp mới được tính.

Ngưỡng thay đổi sẽ làm P@K và Recall@K thay đổi. Lưu ngưỡng trong cấu hình đánh giá và không thay giữa các lần benchmark mà không ghi nhận.

## 10. Macro-average và cách tổng hợp qua nhiều truy vấn

Thông thường, metric được tính riêng cho từng truy vấn rồi lấy trung bình:

\[
MacroMetric = \frac{1}{|Q|}\sum_{q \in Q} Metric(q)
\]

Macro-average cho mỗi truy vấn trọng số như nhau. Điều này phù hợp khi muốn đo chất lượng trải nghiệm trên các câu hỏi khác nhau, kể cả truy vấn có ít hoặc nhiều tài liệu liên quan.

Với Precision và Recall, có thể tính micro-average bằng cách cộng số hit và mẫu số trên toàn bộ truy vấn rồi chia. Micro-average khiến truy vấn có nhiều tài liệu liên quan hoặc nhiều vị trí được đánh giá có trọng số lớn hơn. Hai cách trả lời câu hỏi khác nhau; báo cáo phải ghi rõ dùng macro hay micro.

MRR và nDCG thường được tính trung bình theo truy vấn. Không cộng trực tiếp các RR hoặc nDCG của toàn bộ tài liệu rồi chia theo số tài liệu.

Nên báo cáo thêm:

- Số truy vấn được đánh giá.
- Số truy vấn bị loại vì không có qrels hợp lệ.
- Số truy vấn không tìm thấy tài liệu liên quan.
- Phân phối metric theo nhóm câu hỏi.
- Khoảng tin cậy hoặc độ biến động khi tập truy vấn đủ lớn.

## 11. Chú ý về tài liệu, chunk và ID trùng

Trong RAG, VectorStore thường trả về chunk, nhưng qrels đôi khi được gán ở cấp tài liệu. Hai cấp này không thể thay thế nhau một cách tùy tiện.

Ví dụ một tài liệu có 10 chunk. Nếu top 5 chứa năm chunk từ cùng một tài liệu, metric ở cấp chunk có thể tính năm hit trong khi người dùng chỉ nhận được một nguồn duy nhất. Cần quyết định đánh giá ở cấp nào:

- **Chunk-level:** mỗi chunk là một kết quả riêng; phù hợp khi LLM tiêu thụ trực tiếp các chunk.
- **Document-level:** gom chunk theo sourceId/documentId và chỉ tính một tài liệu; phù hợp khi giao diện hoặc nghiệp vụ quan tâm nguồn.
- **Passage-level:** đánh giá đoạn bằng chứng cụ thể, có thể khác ranh giới chunk hiện tại.

Nếu mục tiêu là đo tài liệu nguồn, hãy deduplicate theo documentId trước khi tính metric. Nếu mục tiêu là đo chất lượng chunk context, giữ chunk riêng và gán nhãn ở cấp chunk hoặc passage.

Không để nhiều chunk gần như giống nhau của cùng một nguồn chiếm toàn bộ topK mà không nhận biết. Có thể theo dõi thêm tỷ lệ nguồn duy nhất trong topK hoặc diversity, nhưng không dùng chỉ số này thay thế Precision/Recall.

## 12. Đánh giá retrieval trong Spring AI

Spring AI cung cấp abstraction VectorStore để thực hiện similarity search. Có thể dùng SearchRequest để cố định query, topK, filter expression và các tham số tìm kiếm được backend hỗ trợ:

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

public class RetrievalRunner {

    private final VectorStore vectorStore;

    public RetrievalRunner(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public List<Document> retrieve(String query) {
        SearchRequest request = SearchRequest.builder()
            .query(query)
            .topK(10)
            .build();

        return vectorStore.similaritySearch(request);
    }
}
~~~

Một evaluator bên ngoài nhận queryId, danh sách Document đã xếp hạng và qrels tương ứng, sau đó tính các metric. Giữ retrieval và metric calculation tách biệt để có thể so sánh nhiều VectorStore hoặc cấu hình mà không thay đổi cách tính.

Nếu truy vấn có metadata filter, cần đưa đúng filter vào SearchRequest và lưu điều kiện đó trong bộ dữ liệu đánh giá. Không đánh giá một truy vấn trong phạm vi tenant A bằng kết quả không filter hoặc filter tenant khác.

## 13. Ví dụ Java tính Precision@K, Recall@K, MRR và nDCG

Đoạn mã sau minh họa evaluator độc lập với backend. Danh sách rankedIds phải phản ánh đúng thứ tự kết quả sau khi áp dụng chính sách deduplication đã chọn. Map relevance chứa grade cho từng tài liệu được đánh giá:

~~~java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.OptionalDouble;
import java.util.Set;

public final class RetrievalMetrics {

    private RetrievalMetrics() {
    }

    private static List<String> uniqueRanking(List<String> rankedIds) {
        return new ArrayList<>(new LinkedHashSet<>(rankedIds));
    }

    public static double precisionAtK(
            List<String> rankedIds,
            Set<String> relevantIds,
            int k) {

        if (k <= 0) {
            throw new IllegalArgumentException("k must be positive");
        }

        List<String> ranking = uniqueRanking(rankedIds);
        long hits = ranking.stream()
            .limit(k)
            .filter(relevantIds::contains)
            .count();

        // Standard P@K uses K as the denominator, even if fewer than K
        // unique results were returned.
        return (double) hits / k;
    }

    public static OptionalDouble recallAtK(
            List<String> rankedIds,
            Set<String> relevantIds,
            int k) {

        if (k <= 0) {
            throw new IllegalArgumentException("k must be positive");
        }
        if (relevantIds.isEmpty()) {
            return OptionalDouble.empty();
        }

        List<String> ranking = uniqueRanking(rankedIds);
        long hits = ranking.stream()
            .limit(k)
            .filter(relevantIds::contains)
            .count();

        return OptionalDouble.of(
            (double) hits / relevantIds.size()
        );
    }

    public static double reciprocalRank(
            List<String> rankedIds,
            Set<String> relevantIds) {

        List<String> ranking = uniqueRanking(rankedIds);
        for (int i = 0; i < ranking.size(); i++) {
            if (relevantIds.contains(ranking.get(i))) {
                return 1.0 / (i + 1);
            }
        }
        return 0.0;
    }

    public static OptionalDouble ndcgAtK(
            List<String> rankedIds,
            Map<String, Integer> relevanceById,
            int k) {

        if (k <= 0) {
            throw new IllegalArgumentException("k must be positive");
        }

        List<String> ranking = uniqueRanking(rankedIds);
        double dcg = 0.0;
        for (int i = 0; i < Math.min(k, ranking.size()); i++) {
            int grade = relevanceById.getOrDefault(ranking.get(i), 0);
            dcg += gain(grade) / log2(i + 2.0);
        }

        List<Integer> idealGrades = relevanceById.values().stream()
            .filter(grade -> grade > 0)
            .sorted(Comparator.reverseOrder())
            .limit(k)
            .toList();

        double idcg = 0.0;
        for (int i = 0; i < idealGrades.size(); i++) {
            idcg += gain(idealGrades.get(i)) / log2(i + 2.0);
        }

        if (idcg == 0.0) {
            return OptionalDouble.empty();
        }
        return OptionalDouble.of(dcg / idcg);
    }

    private static double gain(int relevanceGrade) {
        return Math.pow(2.0, relevanceGrade) - 1.0;
    }

    private static double log2(double value) {
        return Math.log(value) / Math.log(2.0);
    }
}
~~~

Evaluator này dùng grade lớn hơn 0 làm relevant cho Precision/Recall nhị phân và dùng grade nguyên cho nDCG. Cần kiểm tra dữ liệu qrels trước khi tính: grade không âm, ID không rỗng, mỗi tài liệu có một nhãn thống nhất cho một query và danh sách kết quả đã được xử lý duplicate theo đúng granularity.

Trong ví dụ, tài liệu không có trong map relevance được xem như grade 0. Điều đó chỉ hợp lý khi qrels đã đánh giá đủ candidate hoặc chính sách benchmark quy định tài liệu unjudged được xem là không liên quan. Nếu candidate pool chưa đầy đủ, hãy bổ sung đánh giá thay vì mặc định mọi tài liệu chưa có nhãn đều sai.

## 14. Tính trung bình metric qua tập truy vấn

Sau khi tính metric cho từng query, lấy trung bình các giá trị hợp lệ:

~~~java
import java.util.List;
import java.util.OptionalDouble;

public final class MetricAggregation {

    private MetricAggregation() {
    }

    public static OptionalDouble macroAverage(
            List<Double> queryScores) {

        if (queryScores.isEmpty()) {
            return OptionalDouble.empty();
        }

        double sum = queryScores.stream()
            .mapToDouble(Double::doubleValue)
            .sum();

        return OptionalDouble.of(sum / queryScores.size());
    }
}
~~~

Trong ứng dụng thực tế, nên lưu metric từng query cùng queryId và cấu hình benchmark. Khi một truy vấn không có qrels liên quan, Recall và nDCG có thể không xác định; không đưa giá trị NaN vào phép trung bình. Ghi rõ số query bị bỏ qua và lý do.

Không chỉ lưu số trung bình. Phân phối theo truy vấn giúp phát hiện một nhóm câu hỏi có chất lượng thấp bị che khuất bởi các nhóm dễ. Có thể báo cáo median, percentile hoặc tỷ lệ truy vấn đạt ngưỡng mục tiêu bên cạnh macro-average.

## 15. Đánh giá trước và sau reranking

Nếu pipeline có reranker, đo chất lượng ở hai điểm:

1. Candidate retrieval từ VectorStore.
2. Danh sách sau reranking và trước khi đưa vào context.

Candidate retrieval cần Recall@K đủ cao để không bỏ sót tài liệu cần thiết. Reranker có thể cải thiện Precision@K và nDCG@K bằng cách đưa tài liệu phù hợp lên đầu, nhưng không thể xếp hạng một tài liệu chưa được candidate retrieval tìm thấy.

Ví dụ:

| Giai đoạn | Recall@20 | nDCG@5 | Vai trò |
|---|---:|---:|---|
| Vector retrieval | 0.92 | 0.68 | Thu thập candidate đủ rộng |
| Sau reranking | 0.90 | 0.84 | Cải thiện thứ tự kết quả đầu |

Recall có thể giảm nhẹ nếu bước sau cắt danh sách từ 20 xuống 5. Điều cần kiểm tra là tài liệu thiết yếu có còn trong context cuối không và chất lượng xếp hạng đầu có cải thiện theo mục tiêu hay không. Không so sánh hai giai đoạn nếu cutoff và tập qrels khác nhau mà không ghi rõ.

## 16. Đánh giá theo nhóm truy vấn

Metric trung bình toàn bộ có thể che giấu điểm yếu theo ngôn ngữ, loại tài liệu hoặc kiểu câu hỏi. Nên phân nhóm:

- Truy vấn ngắn và truy vấn dài.
- Tiếng Việt có dấu, không dấu hoặc truy vấn đa ngôn ngữ.
- Câu hỏi tìm định nghĩa, tìm quy trình, tìm con số hoặc tìm điều kiện.
- Truy vấn có tên riêng, mã sản phẩm hoặc thuật ngữ chuyên ngành.
- Truy vấn cần một tài liệu và truy vấn cần tổng hợp nhiều tài liệu.
- Truy vấn có metadata filter và truy vấn không filter.
- Tenant, quyền truy cập hoặc collection khác nhau.

Ví dụ bảng phân tích:

| Nhóm truy vấn | Precision@5 | Recall@10 | MRR | nDCG@10 |
|---|---:|---:|---:|---:|
| Định nghĩa | 0.88 | 0.91 | 0.92 | 0.90 |
| Quy trình | 0.76 | 0.84 | 0.81 | 0.79 |
| Tìm con số/thời hạn | 0.69 | 0.72 | 0.74 | 0.70 |
| Thuật ngữ chuyên ngành | 0.71 | 0.80 | 0.77 | 0.75 |

Các giá trị trên chỉ minh họa cách trình bày. Nếu nhóm truy vấn có ít mẫu, metric dao động mạnh; cần báo cáo số lượng query trong từng nhóm và tránh kết luận từ vài ví dụ.

## 17. So sánh cấu hình retrieval một cách công bằng

Khi thay embedding model, chunk size, overlap, distance metric, filter hoặc topK, cần giữ các yếu tố khác ổn định để biết thay đổi nào tạo ra khác biệt.

Một benchmark có thể ghi:

| Thành phần | Thông tin cần cố định hoặc lưu phiên bản |
|---|---|
| Corpus | Snapshot hoặc corpusVersion |
| Parser | Tên và parserVersion |
| Chunking | Kích thước, overlap và chunkerVersion |
| Embedding | Provider, model, version, dimensions |
| VectorStore | Backend, index name, metric và index algorithm |
| SearchRequest | topK, threshold, filter và tham số tìm kiếm |
| Reranker | Model và cấu hình nếu có |
| Qrels | Phiên bản nhãn và rubric |
| Evaluator | Công thức, cutoff và chính sách unjudged |

Chạy cùng một tập query trên các cấu hình và dùng cùng qrels. Nếu corpus hoặc qrels thay đổi, đó là một benchmark mới hoặc cần đánh giá lại toàn bộ cấu hình cũ trên snapshot mới.

## 18. Những sai lầm thường gặp khi đọc metric

| Sai lầm | Vì sao sai | Cách khắc phục |
|---|---|---|
| Chỉ báo cáo Precision@K | Không thấy tài liệu liên quan bị bỏ sót | Báo cáo thêm Recall@K |
| Chỉ báo cáo MRR | Chỉ đo kết quả liên quan đầu tiên | Bổ sung nDCG hoặc Recall |
| Dùng nDCG nhưng không có rubric grade | Điểm relevance thiếu nhất quán | Chuẩn hóa hướng dẫn gán nhãn |
| Qrels chỉ chứa kết quả của hệ thống hiện tại | Candidate pool thiên lệch | Lấy ứng viên từ nhiều phương pháp |
| Không cố định cutoff K | Kết quả không thể so sánh trực tiếp | Ghi rõ K trong từng metric |
| Không nói cách tính khi trả ít hơn K | Precision có thể khác quy ước | Công bố mẫu số được dùng |
| Trộn chunk và document ID | Một nguồn có thể được tính nhiều lần | Chọn granularity và deduplicate nhất quán |
| Xem tài liệu unjudged là chắc chắn irrelevant | Qrels thiếu có thể làm sai metric | Mở rộng pool và ghi chính sách unjudged |
| Gộp mọi query thành một điểm | Nhóm truy vấn khó bị che khuất | Báo cáo metric theo nhóm |
| So sánh trên corpus khác nhau | Thay đổi dữ liệu làm thay đổi qrels | Cố định corpus snapshot |
| Xem kết quả rỗng là retrieval failure | Có thể không có tài liệu phù hợp | Tách no-result khỏi lỗi kỹ thuật |

## 19. Quy trình đánh giá chất lượng retrieval

~~~mermaid
flowchart TD
    A["Xác định mục tiêu retrieval"] --> B["Tạo tập query đại diện"]
    B --> C["Thu thập candidate từ nhiều phương pháp"]
    C --> D["Gán relevance grade và rà soát qrels"]
    D --> E["Cố định corpus và cấu hình"]
    E --> F["Chạy VectorStore similarity search"]
    F --> G["Lưu danh sách ID theo thứ hạng"]
    G --> H["Tính Precision@K, Recall@K, MRR, nDCG"]
    H --> I["Phân tích theo nhóm truy vấn"]
    I --> J["So sánh baseline và cấu hình mới"]
    J --> K{"Đạt mục tiêu và guardrail?"}
    K -->|Có| L["Lưu benchmark và cấu hình"]
    K -->|Không| M["Điều chỉnh embedding, chunking, filter hoặc reranking"]
    M --> E
~~~

Các bước thực hiện:

1. Chọn mục tiêu sản phẩm và metric chính.
2. Tạo query set có đại diện cho người dùng, ngôn ngữ và nghiệp vụ.
3. Xây dựng qrels có nhãn nhị phân hoặc nhiều mức.
4. Cố định corpus, model, chunker, index và SearchRequest.
5. Chạy retrieval và lưu ranked document IDs.
6. Tính các metric tại nhiều cutoff.
7. Phân tích kết quả tổng thể và theo nhóm.
8. Điều chỉnh từng thành phần, sau đó chạy lại cùng benchmark.
9. Lưu kết quả, phiên bản cấu hình và quyết định triển khai.

## 20. Nguyên tắc áp dụng

Khi đo Precision@K, Recall@K, MRR và nDCG, hãy nhớ:

1. Cần có query set và qrels đáng tin cậy trước khi tính metric.
2. Precision@K đo độ chính xác của danh sách đầu; Recall@K đo độ bao phủ tài liệu liên quan.
3. MRR tập trung vào kết quả liên quan đầu tiên.
4. nDCG đánh giá toàn bộ thứ hạng với nhiều mức relevance.
5. Công bố cutoff K, ngưỡng relevant và chính sách tài liệu unjudged.
6. Chọn granularity chunk/document nhất quán và xử lý duplicate đúng mục tiêu.
7. Tính metric theo từng query rồi tổng hợp; ghi rõ macro hoặc micro.
8. Đánh giá riêng candidate retrieval và reranking nếu pipeline có nhiều tầng.
9. Phân tích theo nhóm truy vấn để tìm điểm yếu bị trung bình che khuất.
10. Cố định corpus, embedding model, chunker, index và qrels khi so sánh cấu hình.

Spring AI cung cấp VectorStore và SearchRequest để lấy danh sách Document theo thứ hạng. Qrels và evaluator bổ sung lớp đo lường bên ngoài, cho phép biến kết quả retrieval thành các chỉ số có thể so sánh qua thời gian. Khi dùng đúng mục tiêu và đọc đồng thời cả Precision@K, Recall@K, MRR và nDCG, đội phát triển có thể xác định hệ thống đang thiếu độ chính xác, bỏ sót bằng chứng hay xếp hạng chưa tốt để chọn hướng cải thiện phù hợp.
