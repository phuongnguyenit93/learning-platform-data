# Đánh giá thứ hạng bằng MRR hoặc nDCG khi dữ liệu phù hợp

Một retriever RAG có thể trả về đúng chủ đề nhưng đặt đoạn bằng chứng quan trọng ở vị trí quá thấp. Khi context chỉ lấy `topK` tài liệu đầu tiên, thứ hạng ảnh hưởng trực tiếp đến việc mô hình có nhìn thấy bằng chứng cần thiết hay không. Vì vậy, đánh giá retrieval không chỉ hỏi “có tìm thấy tài liệu liên quan không?” mà còn hỏi “tài liệu liên quan xuất hiện ở vị trí nào?”.

Hai metric thường dùng để đánh giá thứ hạng là **Mean Reciprocal Rank (MRR)** và **Normalized Discounted Cumulative Gain (nDCG)**. MRR phù hợp khi điều quan trọng nhất là kết quả liên quan đầu tiên xuất hiện sớm. nDCG phù hợp khi có nhiều tài liệu liên quan và mức độ liên quan khác nhau, đồng thời vị trí của từng tài liệu đều quan trọng. Không nên chọn metric chỉ vì nó phổ biến; phải dựa vào cách người dùng cần bằng chứng và cách hệ thống RAG tiêu thụ danh sách retrieval.

## 1. Từ kết quả retrieval đến bộ đánh giá thứ hạng

Một lượt retrieval có thể trả danh sách tài liệu theo điểm similarity hoặc thứ hạng đã hợp nhất. Để đánh giá, cần có một bộ câu hỏi chuẩn và nhãn liên quan cho các tài liệu có thể trả về. Nhãn này thường được gọi là *relevance judgment* hoặc *qrels* (query relevance judgments).

Một bộ đánh giá tối thiểu gồm:

| Thành phần | Nội dung | Ví dụ |
|---|---|---|
| Query set | Các câu hỏi đại diện cho người dùng | “Điều kiện nào phải đạt trước khi triển khai?” |
| Corpus/index snapshot | Tập tài liệu và phiên bản được truy xuất | `deployment-guide@v4`, `security-policy@v7` |
| Qrels | Mức độ liên quan của từng tài liệu với từng query | Tài liệu A có grade 3, tài liệu B có grade 1 |
| Run output | Danh sách tài liệu thực tế theo thứ hạng | A, C, B, D |
| Cutoff `k` | Số vị trí đầu được đánh giá | MRR@5, nDCG@10 |

Qrels phải được xây dựng độc lập với kết quả của model đang đánh giá. Nếu nhóm chỉ gắn nhãn các tài liệu mà một retriever hiện tại tìm thấy, những tài liệu liên quan mà retriever bỏ sót sẽ không được biết đến; điểm số có thể cao giả tạo.

## 2. Chọn đơn vị đánh giá: tài liệu hay chunk?

RAG thường truy xuất chunk, trong khi người dùng và chuyên gia đánh giá có thể suy nghĩ theo tài liệu hoặc nguồn. Trước khi tính MRR/nDCG, cần xác định đơn vị xếp hạng và đơn vị trong qrels có khớp nhau hay không.

| Đơn vị | Khi phù hợp | Lưu ý |
|---|---|---|
| Source/document | Người dùng cần mở đúng tài liệu hoặc câu trả lời chỉ cần một nguồn | Nhiều chunk của cùng tài liệu có thể phải gộp thành một kết quả |
| Chunk/evidence span | Mô hình cần đoạn bằng chứng cụ thể để trả lời chính xác | Qrels phải chỉ rõ chunk hoặc span hỗ trợ claim |
| Passage/section | Bằng chứng được đánh giá ở cấp mục, trang hoặc đoạn dài | Cần quy tắc ánh xạ chunk về passage ổn định |

Ví dụ, nếu `deployment-guide@v4` có năm chunk cùng liên quan, đánh giá ở cấp tài liệu không nên tính năm chunk đó như năm tài liệu độc lập. Có thể deduplicate theo `source_id + source_version` trước khi tính metric. Nếu đánh giá ở cấp chunk, phải dùng chunk ID ổn định và qrels gắn nhãn riêng cho từng chunk.

Không trộn qrels cấp tài liệu với ranking cấp chunk mà không có quy tắc chuyển đổi. Một chunk có nội dung trùng lặp cũng không nên tạo thêm nhiều vị trí có lợi cho retriever. Deduplication và ánh xạ đơn vị cần được cố định trước khi so sánh các hệ thống.

## 3. Xây dựng relevance judgments

Có thể dùng nhãn nhị phân hoặc nhãn nhiều mức (*graded relevance*).

### Nhãn nhị phân

- `1`: tài liệu/đoạn có bằng chứng đủ liên quan để hỗ trợ câu hỏi.
- `0`: không liên quan hoặc không hỗ trợ câu hỏi.

Nhãn nhị phân dễ gán và phù hợp với câu hỏi có một nguồn chính cần tìm. Tuy nhiên, nó không phân biệt một đoạn chỉ nhắc cùng chủ đề với một đoạn chứa trực tiếp điều kiện hoặc quy trình cần thiết.

### Nhãn nhiều mức

Một thang điểm ví dụ cho RAG:

| Grade | Ý nghĩa | Ví dụ |
|---:|---|---|
| 3 | Rất liên quan: chứa trực tiếp bằng chứng trả lời câu hỏi | Nêu rõ điều kiện readiness phải đạt trước khi nhận traffic |
| 2 | Có ích: hỗ trợ một phần hoặc cung cấp điều kiện quan trọng | Giải thích readiness probe nhưng không nêu đầy đủ điều kiện |
| 1 | Liên quan yếu: cùng chủ đề nhưng không đủ để trả lời | Mô tả health check tổng quát |
| 0 | Không liên quan hoặc không hỗ trợ câu hỏi | Hướng dẫn đối soát hóa đơn |

Thang điểm này chỉ là quy ước ví dụ. Nhóm cần viết hướng dẫn gán nhãn cụ thể và dùng cùng một quy tắc cho mọi retriever. Grade 1 không nên chỉ có nghĩa “có từ khóa giống nhau”; nó phải phản ánh mức hỗ trợ thực tế đối với câu hỏi.

Với câu hỏi cần nhiều bằng chứng, có thể cần qrels ở cấp evidence span hoặc một tập các tài liệu bắt buộc. Một tài liệu đơn lẻ có thể chỉ hỗ trợ một phần câu trả lời. Khi đó, ngoài nDCG/MRR, cần thêm Evidence Recall hoặc coverage để kiểm tra hệ thống đã tìm đủ các mảnh bằng chứng hay chưa.

## 4. Mean Reciprocal Rank (MRR)

MRR đo vị trí của kết quả liên quan đầu tiên. Với một query (q), Reciprocal Rank (RR) là nghịch đảo vị trí của tài liệu liên quan đầu tiên:

\[
RR(q) = \frac{1}{rank_{first}(q)}
\]

Nếu không có kết quả liên quan trong danh sách được xét, RR được quy ước bằng 0. MRR là trung bình RR trên tập query:

\[
MRR = \frac{1}{|Q|}\sum_{q \in Q} RR(q)
\]

Ví dụ:

| Query | Ranking | Vị trí kết quả liên quan đầu tiên | RR |
|---|---|---:|---:|
| Q1 | A(0), B(1), C(1) | 2 | 0.5 |
| Q2 | D(0), E(0), F(1) | 3 | 0.333 |
| Q3 | G(1), H(0), I(1) | 1 | 1.0 |

Trong bảng, số trong ngoặc là relevance nhị phân. Khi đó:

\[
MRR = \frac{0.5 + 0.333 + 1.0}{3} \approx 0.611
\]

MRR càng gần 1 càng tốt. Nếu kết quả liên quan đầu tiên luôn đứng ở vị trí 1, MRR bằng 1. Nếu thường phải cuộn xuống nhiều vị trí mới thấy bằng chứng, MRR giảm.

### MRR@k

Trong RAG, context thường chỉ lấy `k` kết quả đầu. MRR@k chỉ xét các vị trí từ 1 đến `k`; nếu không có tài liệu liên quan trong top-k thì RR@k bằng 0:

\[
RR@k(q) =
\begin{cases}
1/r, & \text{nếu kết quả liên quan đầu tiên ở vị trí } r \le k \\
0, & \text{nếu không có kết quả liên quan trong top-}k
\end{cases}
\]

`MRR@5` trả lời câu hỏi: trung bình hệ thống đưa được kết quả liên quan đầu tiên lên gần đầu đến mức nào trong năm vị trí mà ứng dụng có thể đưa vào context. Khi báo cáo, luôn ghi rõ cutoff; MRR không có cutoff và MRR@5 không phải cùng một phép đánh giá.

### Khi nào MRR phù hợp?

MRR hữu ích khi:

- Người dùng thường chỉ cần một tài liệu hoặc một đoạn bằng chứng chính.
- Có một kết quả “đáp án” rõ ràng cho mỗi câu hỏi.
- Kết quả đầu tiên có ảnh hưởng lớn nhất đến trải nghiệm.
- Nhóm muốn đo hệ thống có nhanh chóng tìm ra một bằng chứng đủ dùng hay không.

MRR không phản ánh đầy đủ chất lượng của các kết quả liên quan ở vị trí sau. Nếu một query cần ba tài liệu để trả lời, MRR có thể đạt 1 ngay cả khi hai tài liệu còn lại bị xếp cuối hoặc bị bỏ sót. Nó cũng không phân biệt grade 1 với grade 3 nếu cả hai đều được xem là “relevant”.

## 5. Discounted Cumulative Gain (DCG)

DCG đánh giá chất lượng của toàn bộ danh sách xếp hạng, đồng thời giảm trọng số của tài liệu ở vị trí thấp hơn. Với graded relevance, một dạng gain thường dùng là:

\[
gain(rel_i) = 2^{rel_i} - 1
\]

DCG tại cutoff (k):

\[
DCG@k = \sum_{i=1}^{k}
\frac{2^{rel_i}-1}{\log_2(i+1)}
\]

Trong đó:

- `rel_i` là grade của tài liệu ở vị trí `i`.
- `2^rel_i - 1` làm tài liệu có grade cao đóng góp lớn hơn.
- `log2(i+1)` giảm đóng góp của tài liệu ở vị trí thấp.

Có biến thể dùng gain tuyến tính `rel_i` thay cho `2^rel_i - 1`. Cần chọn một công thức và giữ nhất quán khi so sánh hệ thống. Với grade nhị phân 0/1, gain theo công thức trên tương đương 0/1.

DCG là điểm tích lũy chưa chuẩn hóa. Giá trị của nó phụ thuộc số tài liệu liên quan và phân bố grade trong query, nên không tiện so sánh trực tiếp giữa các query khác nhau.

## 6. Normalized Discounted Cumulative Gain (nDCG)

nDCG chuẩn hóa DCG bằng điểm DCG lý tưởng (IDCG), tức thứ hạng tốt nhất có thể đạt được nếu sắp xếp các tài liệu theo grade giảm dần:

\[
nDCG@k = \frac{DCG@k}{IDCG@k}
\]

IDCG được tính bằng cách sắp xếp các grade liên quan theo thứ tự giảm dần, lấy tối đa `k` grade rồi áp dụng cùng công thức DCG. Với query có ít hơn `k` tài liệu liên quan, phần vị trí còn lại đóng góp 0.

Với gain và discount không âm, nDCG@k thường nằm trong `[0,1]`:

- `1.0`: danh sách đạt thứ hạng lý tưởng trong cutoff.
- Gần `1.0`: các tài liệu quan trọng nằm gần đầu danh sách.
- Gần `0`: bằng chứng quan trọng bị xếp thấp hoặc không xuất hiện.

Nếu query không có tài liệu liên quan, `IDCG@k = 0` và nDCG không xác định. Hãy đánh dấu query đó là *unanswerable* hoặc thiếu judgment và báo cáo riêng. Không âm thầm chia cho 0 hoặc gán 1.0. Có thể quy ước gán 0 trong một hệ thống báo cáo cụ thể, nhưng phải công bố quy ước và không trộn với query có bằng chứng.

## 7. Ví dụ tính MRR và nDCG

Giả sử một query có bốn tài liệu được gán grade:

| Tài liệu | Grade | Ý nghĩa |
|---|---:|---|
| A | 3 | Bằng chứng trực tiếp |
| B | 2 | Hỗ trợ đáng kể |
| C | 1 | Liên quan yếu |
| D | 0 | Không liên quan |

Ranking lý tưởng là `A, B, C, D`. Xét hai retriever:

| Vị trí | Retriever X | Grade X | Retriever Y | Grade Y |
|---:|---|---:|---|---:|
| 1 | A | 3 | D | 0 |
| 2 | D | 0 | A | 3 |
| 3 | B | 2 | B | 2 |
| 4 | C | 1 | C | 1 |

Với MRR, Retriever X có kết quả liên quan đầu tiên ở vị trí 1 nên `RR = 1`. Retriever Y có kết quả liên quan đầu tiên ở vị trí 2 nên `RR = 0.5`. MRR ưu tiên X.

Với nDCG@4, dùng gain (2^{rel}-1):

\[
IDCG@4 = 7 + \frac{3}{\log_2 3} + \frac{1}{\log_2 4}
\approx 9.393
\]

Retriever X:

\[
DCG_X@4 = 7 + 0 + \frac{3}{\log_2 4}
+ \frac{1}{\log_2 5}
\approx 8.931
\]

\[
nDCG_X@4 \approx 8.931/9.393 = 0.951
\]

Retriever Y:

\[
DCG_Y@4 = 0 + \frac{7}{\log_2 3}
+ \frac{3}{\log_2 4}
+ \frac{1}{\log_2 5}
\approx 6.347
\]

\[
nDCG_Y@4 \approx 6.347/9.393 = 0.676
\]

Hai metric đều xếp X cao hơn Y trong ví dụ này, nhưng chúng trả lời hai góc nhìn khác nhau. MRR chỉ quan tâm tài liệu liên quan đầu tiên; nDCG còn xét mức độ liên quan và vị trí của B, C. Nếu X đưa A lên đầu nhưng bỏ B và C khỏi top-k, MRR vẫn có thể đạt 1 trong khi nDCG giảm.

## 8. Chọn MRR hay nDCG theo kiểu câu hỏi

| Đặc điểm bài toán | MRR | nDCG |
|---|---|---|
| Một tài liệu chính đủ trả lời | Rất phù hợp | Có thể dùng nhưng có thể phức tạp hơn cần thiết |
| Có nhiều tài liệu cùng hỗ trợ | Không đo đủ các tài liệu sau kết quả đầu tiên | Phù hợp hơn |
| Có mức độ liên quan khác nhau | Thường quy về relevant/not relevant | Hỗ trợ graded relevance |
| Vị trí top đầu rất quan trọng | Nhấn mạnh vị trí kết quả relevant đầu tiên | Giảm trọng số dần theo vị trí |
| Cần đủ nhiều bằng chứng cho câu trả lời | Cần metric bổ sung | Có thể phản ánh nhiều tài liệu, nhưng vẫn nên thêm evidence coverage |
| Có query không có tài liệu liên quan | Có thể quy ước RR = 0 hoặc tách nhóm | IDCG = 0, cần xử lý riêng |

Một cách chọn thực tế:

- Dùng MRR@k nếu người dùng cần tìm một tài liệu hoặc đoạn trả lời chính nhanh nhất.
- Dùng nDCG@k nếu nhiều kết quả có ích và có thể gán grade đáng tin cậy.
- Dùng cả hai khi muốn biết kết quả đầu tiên có xuất hiện sớm không và toàn bộ danh sách top-k có được sắp xếp tốt không.
- Bổ sung Recall@k hoặc Evidence Recall@k nếu câu trả lời cần thu thập đủ nhiều đoạn bằng chứng.

Không dùng MRR hoặc nDCG làm thước đo duy nhất cho chất lượng câu trả lời cuối. Chúng đo thứ hạng retrieval; chúng không xác nhận mô hình đã diễn giải đúng bằng chứng, không bịa dữ kiện hoặc dẫn citation chính xác.

## 9. Tạo qrels có chất lượng

Qrels là nền tảng của metric. Nhãn thiếu, lệch hoặc không nhất quán có thể khiến việc tối ưu retriever đi sai hướng.

Một quy trình gán nhãn có thể gồm:

1. Lấy query đại diện từ log đã được làm sạch hoặc từ bộ câu hỏi do chuyên gia xây dựng.
2. Xác định đơn vị đánh giá là document, chunk hay evidence span.
3. Tập hợp ứng viên từ nhiều retriever, tìm kiếm thủ công và nguồn chuẩn.
4. Ẩn tên hệ thống và thứ hạng khi người đánh giá chấm relevance để giảm thiên lệch.
5. Dùng rubric thống nhất cho grade 0, 1, 2, 3.
6. Cho ít nhất hai người đánh giá một phần dữ liệu quan trọng; giải quyết bất đồng bằng adjudication.
7. Lưu lý do gán nhãn hoặc evidence span cho các grade cao.
8. Phiên bản hóa qrels cùng query set và corpus snapshot.

Khi có nhiều người gán nhãn, có thể đo mức độ đồng thuận bằng weighted Cohen's kappa hoặc Krippendorff's alpha phù hợp với nhãn thứ bậc. Điểm đồng thuận thấp thường báo hiệu rubric chưa rõ, query mơ hồ hoặc tài liệu không đủ ngữ cảnh; cần giải quyết trước khi dùng qrels để chọn mô hình.

### Tránh pooling bias

Nếu chỉ lấy top 10 của retriever hiện tại để gán nhãn, các hệ thống mới có thể tìm được tài liệu liên quan nằm ngoài pool mà qrels chưa biết. Khi đó, tài liệu tốt bị xem như grade 0 hoặc không được đánh giá.

Để giảm pooling bias:

- Kết hợp top-k của nhiều hệ thống có cách tìm kiếm khác nhau.
- Bổ sung tài liệu được chuyên gia tìm thủ công và các nguồn chuẩn đã biết.
- Gán nhãn lại các kết quả mới xuất hiện khi thêm retriever.
- Đánh dấu tài liệu chưa được đánh giá là `unjudged`, không mặc định chúng chắc chắn không liên quan trong phân tích sâu.

## 10. Xử lý query không có đáp án và query mơ hồ

Không phải mọi câu hỏi đều có bằng chứng trong corpus. Cần phân biệt:

| Trạng thái query | Ý nghĩa | Cách đánh giá |
|---|---|---|
| Answerable | Có ít nhất một tài liệu/evidence hỗ trợ | Tính MRR/nDCG theo qrels |
| Unanswerable | Corpus không có bằng chứng phù hợp | Đánh giá khả năng nhận biết không có bằng chứng, không xem nDCG là 1 |
| Unjudged/incomplete | Chưa đủ thông tin để kết luận tài liệu nào liên quan | Bổ sung judgment; không coi phần chưa gán nhãn là chắc chắn irrelevant |
| Ambiguous | Câu hỏi có nhiều cách hiểu hợp lý | Tách thành query rõ hơn hoặc gán nhiều nhóm evidence hợp lệ |

Với unanswerable query, đánh giá retrieval ranking có thể gây hiểu nhầm vì không có tài liệu liên quan để xếp hạng. Nên đo riêng tỷ lệ hệ thống trả về tài liệu không phù hợp, khả năng abstain và chất lượng câu hỏi làm rõ. Nếu vẫn đưa nhóm này vào MRR với RR bằng 0, phải báo cáo riêng số lượng và tỷ lệ query unanswerable.

## 11. Đo MRR và nDCG trong pipeline RAG

Đánh giá nên chạy trên output retriever trước khi context bị cắt, prompt được tạo hoặc mô hình sinh câu trả lời. Cần cố định:

- Query set và qrels version.
- Corpus/index snapshot, embedding model và preprocessing version.
- Retriever, filter, query transformation, topK và similarity threshold.
- Quy tắc deduplication và tie-break.
- Đơn vị ranking và cutoff `k`.
- Gain function, discount function và cách xử lý query không có qrels.

Nếu thay query transformation, hãy đánh giá cả query gốc lẫn query sau transformation trên cùng qrels. Nếu thay reranker, giữ nguyên candidate pool khi muốn đo tác động riêng của reranker; sau đó có thể chạy thêm phép đánh giá end-to-end của toàn pipeline.

Nên báo cáo metric theo nhiều cutoff, chẳng hạn MRR@5, nDCG@5 và nDCG@10, nếu các giá trị này phản ánh số tài liệu thực tế được đưa vào context. Không chọn cutoff chỉ vì nó làm kết quả trông đẹp; cutoff phải gắn với giới hạn token, topK và trải nghiệm sản phẩm.

## 12. Java implementation tham khảo

Đoạn mã sau tính MRR@k và nDCG@k từ danh sách đã xếp hạng và qrels dạng `documentId -> relevanceGrade`. Danh sách `ranked` phải được sắp xếp đúng thứ tự retrieval trước khi truyền vào.

```java
import java.util.Comparator;
import java.util.List;
import java.util.Map;

record RankedHit(String documentId) {}

final class RankingMetrics {

    private RankingMetrics() {}

    static double mrrAtK(
            List<RankedHit> ranked,
            Map<String, Integer> qrels,
            int k) {
        requirePositiveK(k);

        int limit = Math.min(k, ranked.size());
        for (int i = 0; i < limit; i++) {
            int relevance = relevanceOf(ranked.get(i).documentId(), qrels);
            if (relevance > 0) {
                return 1.0 / (i + 1);
            }
        }
        return 0.0;
    }

    static double ndcgAtK(
            List<RankedHit> ranked,
            Map<String, Integer> qrels,
            int k) {
        requirePositiveK(k);

        double dcg = 0.0;
        int limit = Math.min(k, ranked.size());
        for (int i = 0; i < limit; i++) {
            int relevance = relevanceOf(ranked.get(i).documentId(), qrels);
            dcg += gain(relevance) / log2(i + 2);
        }

        List<Integer> idealGrades = qrels.values().stream()
            .filter(grade -> grade > 0)
            .sorted(Comparator.reverseOrder())
            .limit(k)
            .toList();

        double idcg = 0.0;
        for (int i = 0; i < idealGrades.size(); i++) {
            idcg += gain(idealGrades.get(i)) / log2(i + 2);
        }

        // Query không có tài liệu liên quan: nDCG không xác định.
        if (idcg == 0.0) {
            return Double.NaN;
        }
        return dcg / idcg;
    }

    private static double gain(int relevance) {
        return Math.pow(2.0, relevance) - 1.0;
    }

    private static int relevanceOf(
            String documentId,
            Map<String, Integer> qrels) {
        Integer relevance = qrels.get(documentId);
        if (relevance == null) {
            throw new IllegalArgumentException(
                "Missing relevance judgment for document: " + documentId
            );
        }
        if (relevance < 0) {
            throw new IllegalArgumentException("Relevance grade must be non-negative");
        }
        return relevance;
    }

    private static double log2(int value) {
        return Math.log(value) / Math.log(2.0);
    }

    private static void requirePositiveK(int k) {
        if (k < 1) {
            throw new IllegalArgumentException("k must be positive");
        }
    }
}
```

Ví dụ sử dụng:

```java
List<RankedHit> ranked = List.of(
    new RankedHit("doc-A"),
    new RankedHit("doc-D"),
    new RankedHit("doc-B"),
    new RankedHit("doc-C")
);

Map<String, Integer> qrels = Map.of(
    "doc-A", 3,
    "doc-B", 2,
    "doc-C", 1,
    "doc-D", 0
);

double mrr = RankingMetrics.mrrAtK(ranked, qrels, 4);
double ndcg = RankingMetrics.ndcgAtK(ranked, qrels, 4);
```

Đây là implementation tham khảo cho một query. Danh sách qrels phải có grade tường minh cho mọi document được trả về: grade `0` nghĩa là đã đánh giá và không liên quan; thiếu key nghĩa là `unjudged` và code chủ động báo lỗi thay vì âm thầm coi là irrelevant. Khi đánh giá cả tập, tính metric riêng cho từng query rồi lấy trung bình theo chính sách đã định nghĩa. Với nDCG, bỏ các query có `NaN` khỏi mẫu số và báo cáo riêng số query không có qrels liên quan; không để `NaN` bị chuyển âm thầm thành 0 hoặc bị bỏ qua mà không thống kê.

Trước khi tính metric, hãy deduplicate kết quả theo đơn vị đánh giá. Nếu cùng `documentId` xuất hiện nhiều lần, giữ vị trí tốt nhất theo quy tắc cố định. Không để một tài liệu được tính nhiều lần chỉ vì nó được trả về từ cả vector và keyword retriever.

## 13. Tổng hợp metric trên nhiều query

MRR và nDCG ở cấp tập dữ liệu thường là trung bình macro: mỗi query đóng góp một giá trị, sau đó lấy trung bình. Điều này giúp query dài hoặc có nhiều tài liệu liên quan không tự động có trọng số lớn hơn.

\[
MeanMetric = \frac{1}{|Q_{evaluated}|}
\sum_{q \in Q_{evaluated}} Metric(q)
\]

Với nDCG, `Q_evaluated` cần loại hoặc xử lý theo policy các query có `IDCG=0`. Báo cáo nên ghi:

- Tổng số query trong dataset.
- Số query answerable có qrels hợp lệ.
- Số query unanswerable.
- Số query chưa được đánh giá đầy đủ.
- Số query được đưa vào mẫu số MRR/nDCG.
- Cutoff, gain function và cách xử lý query rỗng.

Có thể báo cáo metric theo nhóm truy vấn như câu hỏi định nghĩa, troubleshooting, câu hỏi có mã lỗi, câu hỏi nhiều nguồn, câu hỏi đa ngôn ngữ và câu hỏi follow-up. Điểm trung bình toàn bộ có thể che giấu một nhóm query quan trọng đang suy giảm.

Khi so sánh hai retriever, nên tính chênh lệch theo từng query trên cùng tập test. Có thể dùng paired bootstrap để ước lượng khoảng tin cậy của chênh lệch MRR/nDCG. Nếu khoảng tin cậy rộng hoặc chênh lệch nhỏ, không nên kết luận hệ thống mới tốt hơn chỉ từ một lần chạy.

## 14. Những sai lầm khi dùng MRR và nDCG

| Sai lầm | Hệ quả | Cách tránh |
|---|---|---|
| Dùng MRR cho câu hỏi cần nhiều evidence | Điểm cao dù nhiều tài liệu cần thiết bị bỏ sót | Dùng nDCG và Evidence Recall@k |
| Dùng nDCG nhưng chỉ có nhãn nhị phân không đáng tin | Không tận dụng được mức độ liên quan, kết quả khó giải thích | Xây rubric graded relevance hoặc dùng metric nhị phân phù hợp |
| Gán mọi tài liệu cùng chủ đề là relevant | Metric khuyến khích kết quả topical nhưng không có bằng chứng | Chấm theo khả năng hỗ trợ câu hỏi/claim |
| Qrels chỉ lấy từ một retriever | Pooling bias làm hệ thống khác bị đánh giá thấp | Kết hợp nhiều nguồn candidate và bổ sung judgment |
| Đổi cutoff giữa các lần so sánh | Không còn phép so sánh tương đương | Cố định cutoff theo ứng dụng |
| Không deduplicate chunk/document | Một nguồn lặp chiếm nhiều vị trí và làm sai metric | Cố định đơn vị và quy tắc dedup trước đánh giá |
| Coi unjudged là irrelevant | Phạt nhầm tài liệu chưa được đánh giá | Phân biệt grade 0 với unjudged |
| Đưa query unanswerable vào nDCG mà không xử lý | IDCG bằng 0, phép chia không xác định | Tách nhóm và báo cáo chính sách rõ ràng |
| Chỉ báo cáo một điểm trung bình | Che giấu nhóm truy vấn kém | Báo cáo theo slice và confidence interval |
| Dùng MRR/nDCG để kết luận câu trả lời đúng | Nhầm retrieval ranking với generation quality | Đánh giá groundedness, correctness và citation riêng |

## 15. Kết hợp với các metric retrieval và generation khác

MRR và nDCG trả lời câu hỏi về thứ hạng. Một hệ thống RAG cần nhiều góc nhìn hơn:

| Metric | Đo điều gì? | Bổ sung cho MRR/nDCG ở điểm nào? |
|---|---|---|
| Recall@k | Có tìm được các tài liệu/evidence liên quan trong top-k không? | Đo độ bao phủ, không chỉ vị trí |
| Precision@k | Bao nhiêu kết quả top-k là liên quan? | Đo mức nhiễu trong context |
| Evidence Recall@k | Có đủ các đoạn bằng chứng cần thiết không? | Phù hợp câu hỏi cần nhiều mảnh evidence |
| Hit Rate@k | Có ít nhất một kết quả liên quan trong top-k không? | Đo khả năng tìm thấy tối thiểu một kết quả |
| Faithfulness/Groundedness | Câu trả lời có được context hỗ trợ không? | Đánh giá generation sau retrieval |
| Answer correctness | Câu trả lời có đúng với đáp án chuẩn không? | Đo kết quả cuối đối với người dùng |
| Citation precision/coverage | Citation có hợp lệ và hỗ trợ claim không? | Đo khả năng kiểm chứng nguồn |

Ví dụ, một retriever có MRR@5 cao nhưng Recall@5 thấp có thể tìm đúng một tài liệu đầu tiên nhưng bỏ lỡ các evidence còn lại. Một retriever có nDCG tốt nhưng context builder cắt bỏ tài liệu quan trọng vẫn có thể tạo câu trả lời sai. Vì vậy, cần đo cả output retriever và context thực tế được gửi cho mô hình.

## 16. Quy trình triển khai đánh giá thứ hạng

1. Chọn các loại câu hỏi đại diện cho mục tiêu của RAG.
2. Xác định đơn vị đánh giá: document, chunk hay evidence span.
3. Tạo qrels với nhãn nhị phân hoặc graded relevance và rubric rõ ràng.
4. Đánh dấu answerable, unanswerable, ambiguous và unjudged riêng biệt.
5. Chốt corpus/index snapshot, query transformation, filter, topK và quy tắc dedup.
6. Chạy retriever và lưu ranking có thứ tự cùng score, source và version.
7. Tính MRR@k khi kết quả liên quan đầu tiên là trọng tâm; tính nDCG@k khi thứ hạng nhiều kết quả và graded relevance quan trọng.
8. Tổng hợp macro average, báo cáo số query hợp lệ và phân tích theo nhóm.
9. So sánh các hệ thống trên cùng qrels và dùng paired analysis khi cần.
10. Đo thêm Recall/Evidence Recall, groundedness, answer correctness và citation quality trước khi kết luận chất lượng RAG.

MRR và nDCG giúp biến nhận xét “retriever có vẻ tìm đúng” thành phép đo có thể lặp lại. MRR cho biết kết quả liên quan đầu tiên xuất hiện sớm đến đâu; nDCG cho biết danh sách top-k được sắp xếp tốt thế nào khi có nhiều mức relevance. Chọn đúng metric, xây qrels đáng tin và giữ cố định quy trình đánh giá sẽ giúp nhóm cải thiện retrieval dựa trên bằng chứng thay vì chỉ tối ưu một con số.

## Tài liệu tham khảo

- [Introduction to Information Retrieval — Evaluation in information retrieval](https://nlp.stanford.edu/IR-book/html/htmledition/evaluation-in-information-retrieval-1.html)
- [NIST — Text REtrieval Conference (TREC)](https://trec.nist.gov/)
- [trec_eval — Evaluation software for TREC](https://github.com/usnistgov/trec_eval)
- [BEIR: A Heterogeneous Benchmark for Zero-shot Evaluation of Information Retrieval Models](https://arxiv.org/abs/2104.08663)
- [Spring AI Reference — Vector Stores and Search](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
