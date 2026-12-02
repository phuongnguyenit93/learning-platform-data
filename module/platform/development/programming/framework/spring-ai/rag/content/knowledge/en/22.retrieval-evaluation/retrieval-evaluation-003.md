# Precision@K, Recall@K và ý nghĩa trên tập đã gán nhãn

Trong Retrieval-Augmented Generation (RAG), retriever nhận câu hỏi và trả về một danh sách tài liệu hoặc chunk được xếp hạng. Muốn biết danh sách đó có thực sự chứa bằng chứng cần thiết, cần đánh giá trên một tập câu hỏi đã được con người gán nhãn mức độ liên quan. Hai chỉ số cơ bản là **Precision@K** và **Recall@K**: một chỉ số cho biết trong K kết quả đầu có bao nhiêu kết quả liên quan; chỉ số còn lại cho biết đã tìm được bao nhiêu phần trong tổng số tài liệu liên quan đã biết.

Hai chỉ số này giúp trả lời những câu hỏi vận hành cụ thể: top 5 có quá nhiều chunk nhiễu không, retriever có bỏ sót điều khoản quan trọng không, tăng `topK` có giúp tìm đủ bằng chứng không, hoặc một thay đổi embedding model có cải thiện retrieval trên các nhóm truy vấn thực tế không. Chúng đo chất lượng danh sách được truy xuất, không đo trực tiếp chất lượng câu trả lời cuối cùng của LLM.

## 1. Đánh giá truy xuất cần tập dữ liệu đã gán nhãn

Một phép đo P@K/R@K cần ba thành phần:

1. **Query set:** tập câu hỏi đại diện cho nhu cầu tìm kiếm thực tế.
2. **Relevance judgments (qrels):** nhãn cho biết tài liệu hoặc chunk nào liên quan tới từng câu hỏi và mức độ liên quan ra sao.
3. **Run:** danh sách kết quả mà retriever trả về cho từng query, có thứ hạng rõ ràng.

Ví dụ, với câu hỏi “Thời hạn khóa tài khoản sau khi nhân viên nghỉ việc là bao lâu?”, một chunk nói về chính sách offboarding và nêu rõ thời hạn có thể là bằng chứng trực tiếp. Một chunk chỉ giải thích khái niệm IAM có liên quan chủ đề nhưng không trả lời câu hỏi. Một chunk nói về cấp quyền cho nhân viên mới không liên quan tới ý hỏi.

Không thể tính Precision@K hoặc Recall@K có ý nghĩa nếu chỉ nhìn kết quả tìm kiếm rồi tự đánh giá bằng cảm giác. Cần có nhãn tham chiếu độc lập, quy tắc gán nhãn nhất quán và lưu phiên bản của bộ dữ liệu đánh giá.

## 2. Định nghĩa Precision@K

**Precision@K (P@K)** là tỷ lệ kết quả liên quan trong K vị trí đầu của danh sách xếp hạng.

\[
P@K(q)=\frac{|TopK(q)\cap Rel(q)|}{K}
\]

Trong đó:

- `q` là một query.
- `TopK(q)` là tối đa K kết quả đầu tiên do retriever trả về, sau khi áp dụng quy tắc loại trùng đã chọn.
- `Rel(q)` là tập item được gán nhãn liên quan cho query đó.
- Tử số là số kết quả liên quan xuất hiện trong top K.
- Mẫu số là K theo quy ước P@K cố định được dùng trong bài này.

P@K nằm trong khoảng từ 0 đến 1. Giá trị cao nghĩa là danh sách đầu thường chứa ít kết quả không liên quan hơn.

Ví dụ: top 5 có 4 chunk được gán nhãn liên quan thì:

\[
P@5=\frac{4}{5}=0.8
\]

Điều đó có nghĩa 80% vị trí trong top 5 là kết quả liên quan theo bộ nhãn đang dùng. Nó không có nghĩa hệ thống đã tìm thấy 80% tổng số bằng chứng liên quan.

### Trường hợp retriever trả ít hơn K kết quả

Trong quy ước cố định ở đây, mẫu số vẫn là K. Nếu yêu cầu top 5 nhưng backend chỉ trả 3 kết quả, hai kết quả liên quan sẽ cho `P@5 = 2/5 = 0.4`. Hai vị trí không được trả về được tính như vị trí không có kết quả liên quan. Một số thư viện hoặc báo cáo dùng số kết quả thực tế làm mẫu số (`min(K, số kết quả trả về)`). Cả hai quy ước đều có thể gặp; phải ghi rõ và dùng nhất quán khi so sánh hệ thống.

## 3. Định nghĩa Recall@K

**Recall@K (R@K)** là tỷ lệ tài liệu liên quan đã được tìm thấy trong top K so với tổng số tài liệu liên quan đã được gán nhãn cho query.

\[
R@K(q)=\frac{|TopK(q)\cap Rel(q)|}{|Rel(q)|}
\]

Mẫu số là số item liên quan trong qrels của query, không phải K. Recall@K cũng nằm trong khoảng từ 0 đến 1 khi query có ít nhất một item liên quan đã được gán nhãn.

Ví dụ: qrels xác định có 8 chunk liên quan trong corpus. Retriever tìm được 6 chunk trong top 10:

\[
R@10=\frac{6}{8}=0.75
\]

Retriever đã tìm thấy 75% số chunk liên quan được ghi nhận trong tập nhãn. Hai chunk còn lại chưa xuất hiện trong top 10.

Nếu `Rel(q)` rỗng, Recall@K không xác định vì mẫu số bằng 0. Không tự động gán giá trị 0 mà không ghi quy ước. Hãy báo số query không có item liên quan và xác định rõ có đưa chúng vào macro Recall hay không. Nếu qrels chưa đầy đủ, `Rel(q)` rỗng có thể chỉ có nghĩa là chưa có bằng chứng được gán nhãn.

## 4. Ví dụ tính P@K và R@K

Giả sử bộ đánh giá có một query `Q-01`. Nhóm chuyên gia đã xác định 5 chunk liên quan:

```text
Rel(Q-01) = {D1, D3, D5, D8, D9}
```

Retriever trả về thứ tự:

| Rank | Chunk ID | Nhãn liên quan? |
|---:|---|---|
| 1 | D3 | Có |
| 2 | D2 | Không |
| 3 | D1 | Có |
| 4 | D7 | Không |
| 5 | D4 | Không |
| 6 | D5 | Có |
| 7 | D8 | Có |
| 8 | D6 | Không |
| 9 | D9 | Có |
| 10 | D10 | Không |

| Cutoff | Số kết quả liên quan | Precision@K | Recall@K |
|---:|---:|---:|---:|
| 1 | 1 | 1/1 = **1.00** | 1/5 = **0.20** |
| 3 | 2 | 2/3 = **0.67** | 2/5 = **0.40** |
| 5 | 2 | 2/5 = **0.40** | 2/5 = **0.40** |
| 10 | 5 | 5/10 = **0.50** | 5/5 = **1.00** |

Ở `K=1`, kết quả đầu tiên rất chính xác nhưng chỉ tìm được một phần nhỏ bằng chứng. Ở `K=10`, retriever đã tìm đủ cả 5 chunk liên quan nhưng phải đưa thêm kết quả nhiễu vào danh sách. Vì vậy, P@K và R@K mô tả hai khía cạnh khác nhau.

## 5. Ý nghĩa khi chọn K

K xác định kích thước phần đầu của danh sách mà hệ thống quan tâm. Trong RAG, K thường liên quan trực tiếp đến số chunk ứng viên được đưa sang post-processing hoặc context augmentation.

| Mục tiêu | Chỉ số nên quan sát | Ý nghĩa |
|---|---|---|
| Giữ context gọn, giảm chunk nhiễu | P@K | Trong số chunk sắp đưa vào prompt có bao nhiêu chunk liên quan? |
| Hạn chế bỏ sót bằng chứng | R@K | Có tìm thấy phần lớn chunk cần thiết trong top K không? |
| Cần cả độ chính xác và độ bao phủ | P@K và R@K cùng nhau | Xem trade-off khi thay K, threshold hoặc retriever |

P@K thường quan trọng khi context window hoặc ngân sách token hạn chế. R@K quan trọng khi câu trả lời cần tổng hợp nhiều bằng chứng, ví dụ câu hỏi yêu cầu nhiều điều kiện, nhiều điều khoản hoặc nhiều bước của quy trình.

### P@K và R@K thay đổi theo K

- Khi K tăng, Recall@K không giảm nếu danh sách là một ranking không trùng lặp và tập nhãn không đổi: các kết quả ở top K nhỏ vẫn nằm trong top K lớn.
- Precision@K có thể tăng hoặc giảm khi K tăng, vì các vị trí mới có thể là liên quan hoặc không liên quan.
- P@1 cao không bảo đảm R@10 cao; kết quả đầu có thể đúng nhưng nhiều bằng chứng khác bị bỏ sót.
- R@10 cao không bảo đảm P@5 cao; muốn lấy đủ bằng chứng có thể phải chấp nhận nhiều chunk nhiễu.

Không chọn K chỉ dựa trên một query mẫu. Hãy đo trên tập truy vấn đa dạng và tính đến context budget, latency cùng chi phí downstream.

## 6. Relevance judgments: gán nhãn điều gì là liên quan?

Trong RAG, “liên quan” nên được định nghĩa theo mục tiêu truy xuất. Một đoạn cùng chủ đề chưa chắc chứa bằng chứng có thể dùng để trả lời. Nếu đánh giá chỉ dựa trên chủ đề, retriever có thể đạt P@K cao nhưng LLM vẫn không tìm thấy câu trả lời.

Một thang nhãn graded relevance có thể dùng:

| Grade | Nhãn | Diễn giải trong RAG |
|---:|---|---|
| 0 | Không liên quan | Không hỗ trợ câu hỏi và không đóng góp bằng chứng cần thiết |
| 1 | Liên quan chủ đề | Cùng chủ đề hoặc cung cấp nền tảng, nhưng không có bằng chứng trực tiếp cho ý hỏi |
| 2 | Có bằng chứng một phần | Hỗ trợ một phần câu trả lời hoặc một khía cạnh của câu hỏi nhiều ý |
| 3 | Bằng chứng trực tiếp | Trực tiếp trả lời hoặc hỗ trợ rõ ràng một claim cần thiết |

P@K và R@K cơ bản là metric nhị phân. Với thang nhãn trên, cần công bố ngưỡng chuyển grade thành relevant. Ví dụ `grade >= 2` được tính là relevant; grade 0 và 1 được tính là non-relevant cho metric đó. Nếu một sản phẩm xem tài liệu nền grade 1 cũng hữu ích, có thể chọn ngưỡng `grade >= 1`, nhưng kết quả không thể so sánh trực tiếp với bộ dùng ngưỡng 2.

Không có ngưỡng phù hợp cho mọi miền. Nhóm đánh giá phải mô tả bằng ví dụ điều gì được coi là bằng chứng đủ dùng, đặc biệt với câu hỏi pháp lý, bảo mật, kỹ thuật và câu hỏi cần nhiều nguồn.

## 7. Qrels và cấu trúc tập dữ liệu

Qrels (query relevance judgments) lưu quan hệ giữa query và item được đánh giá. Có thể biểu diễn dưới dạng bảng:

| query_id | item_id | grade | note |
|---|---|---:|---|
| Q-01 | D1 | 3 | Nêu trực tiếp thời hạn 4 giờ |
| Q-01 | D3 | 2 | Nêu điều kiện bắt đầu tính thời hạn |
| Q-01 | D5 | 3 | Mô tả trách nhiệm của quản trị viên |
| Q-01 | D8 | 2 | Nêu ngoại lệ cho tài khoản legal hold |
| Q-01 | D9 | 2 | Xác nhận yêu cầu lưu audit log |
| Q-01 | D2 | 0 | Cùng chủ đề IAM nhưng nói về cấp quyền mới |

Một cấu trúc dữ liệu đơn giản có thể gồm ba file:

**`queries.csv`** — câu hỏi đánh giá:

```csv
query_id,query_text,query_type,language,expected_scope
Q-01,"Thời hạn khóa tài khoản sau khi nhân viên nghỉ việc?",policy_lookup,vi,offboarding
Q-02,"Mã lỗi AUTH-401 có nguyên nhân và cách xử lý nào?",exact_identifier,vi,authentication
```

**`qrels.csv`** — nhãn liên quan:

```csv
query_id,item_id,grade,judge_id,note
Q-01,D1,3,J01,"Nêu trực tiếp thời hạn"
Q-01,D3,2,J02,"Nêu điều kiện bắt đầu"
Q-01,D5,3,J01,"Nêu vai trò thực hiện"
Q-02,D18,3,J02,"Có đúng mã AUTH-401"
```

**`run.csv`** — kết quả của một phiên bản retriever:

```csv
run_id,query_id,rank,item_id,score,retriever_version
embedding-v4,Q-01,1,D3,0.91,embedding-v4
embedding-v4,Q-01,2,D2,0.88,embedding-v4
embedding-v4,Q-01,3,D1,0.86,embedding-v4
```

Trong một benchmark thực tế, qrels cần lưu cả các item được gán grade 0, không chỉ những item liên quan. Điều này giúp phân biệt “đã được đánh giá và không liên quan” với “chưa được đánh giá”.

## 8. Thiết kế query set đại diện

Một tập query chỉ gồm câu hỏi dễ hoặc lấy nguyên văn từ tiêu đề tài liệu sẽ làm kết quả đánh giá lạc quan. Query set cần phản ánh cách người dùng thực sự hỏi và các trường hợp retrieval thường thất bại.

Nên bao gồm:

- Câu hỏi diễn đạt tự nhiên và câu hỏi dùng đúng thuật ngữ trong tài liệu.
- Câu hỏi chứa mã lỗi, tên class, phiên bản, số hiệu chính sách hoặc từ khóa hiếm.
- Câu hỏi dùng từ đồng nghĩa, viết tắt, lỗi gõ hoặc cách diễn đạt khác nguồn.
- Câu hỏi tiếng Việt có dấu, không dấu và trộn thuật ngữ tiếng Anh.
- Câu hỏi nhiều ý cần bằng chứng từ nhiều chunk hoặc nhiều tài liệu.
- Câu hỏi cần điều kiện, ngoại lệ, thời hạn, con số hoặc phạm vi cụ thể.
- Câu hỏi không có câu trả lời trong kho tri thức.
- Câu hỏi có filter theo tenant, trạng thái, phiên bản hoặc quyền truy cập.

Mỗi query nên có `query_id` ổn định, câu hỏi gốc, ngôn ngữ, nhóm ý định, filter mong đợi và phiên bản query nếu có thay đổi. Không tạo lại query set sau mỗi lần thử retriever theo cách loại bỏ những query khó.

## 9. Quy tắc gán nhãn nhất quán

Chất lượng metric bị giới hạn bởi chất lượng qrels. Trước khi gán nhãn, cần viết guideline để hai người đánh giá hiểu “liên quan” theo cùng cách.

Một quy trình gán nhãn có thể gồm:

1. Xác định đơn vị đánh giá là chunk hay tài liệu nguồn.
2. Đọc câu hỏi và tiêu chí bằng chứng cần có.
3. Đọc toàn bộ item được đưa ra để gán nhãn, không chỉ tiêu đề hoặc điểm similarity.
4. Chọn grade theo rubric đã thống nhất.
5. Ghi lý do ngắn cho grade 0, 1 và các trường hợp mơ hồ.
6. Gán nhãn độc lập bởi ít nhất hai người cho một phần tập dữ liệu quan trọng.
7. Đo mức đồng thuận, phân tích các bất đồng và adjudicate bằng người có chuyên môn.
8. Lưu phiên bản qrels cùng người đánh giá, ngày gán nhãn và guideline version.

Nếu hai người không đồng ý, không nên âm thầm lấy grade cao hơn hoặc thấp hơn. Cần biết bất đồng do guideline chưa rõ, tài liệu mâu thuẫn hay kiến thức miền chuyên môn khác nhau. Có thể dùng Cohen's kappa hoặc weighted kappa cho nhãn phân loại khi điều kiện áp dụng phù hợp; với nhãn nhiều mức, weighted kappa phản ánh mức độ khác biệt giữa grade tốt hơn so với chỉ đếm tỷ lệ đồng ý.

## 10. Chunk-level và document-level evaluation

Trong RAG, retriever thường trả về chunk, nhưng người dùng cuối thường quan tâm tới tài liệu nguồn. Cần chọn đơn vị đánh giá đúng với mục tiêu:

| Đơn vị | Cách gán nhãn | Câu hỏi được trả lời |
|---|---|---|
| Chunk-level | `item_id` là `chunkId` | Các đoạn cụ thể có chứa bằng chứng cần thiết không? |
| Document-level | `item_id` là `sourceId` hoặc `documentId` | Các tài liệu nguồn phù hợp có được tìm thấy không? |

Một tài liệu có thể có 20 chunk. Nếu 5 chunk cùng thuộc một tài liệu xuất hiện trong top 10, chunk-level metric có thể tính cả 5 nếu chúng thực sự là những đơn vị bằng chứng riêng. Document-level metric thường collapse các chunk về một `sourceId` và giữ rank tốt nhất của nguồn đó trước khi tính P@K/R@K.

Không trộn qrels ở cấp tài liệu với run ở cấp chunk. ID phải cùng namespace và cùng định nghĩa. Nếu mục tiêu của RAG là tìm đúng đoạn để đưa vào context, chunk-level thường phù hợp. Nếu mục tiêu là khám phá nguồn tài liệu hoặc xây giao diện kết quả theo tài liệu, document-level có thể phù hợp hơn.

## 11. Unjudged documents và qrels chưa đầy đủ

Một item không xuất hiện trong qrels không nhất thiết là không liên quan. Có thể chưa ai đánh giá item đó. Đây là vấn đề quan trọng khi corpus lớn hơn nhiều so với số tài liệu được con người gán nhãn.

Phân biệt ba trạng thái:

- **Relevant:** đã đánh giá và có grade trên ngưỡng relevant.
- **Non-relevant:** đã đánh giá và grade dưới ngưỡng.
- **Unjudged:** chưa có nhãn.

Nếu coi mọi item unjudged là non-relevant, P@K có thể bị đánh giá thấp khi top K chứa bằng chứng tốt nhưng chưa được gán nhãn. Recall@K cũng có thể bị đánh giá cao nếu qrels bỏ sót nhiều tài liệu liên quan khỏi mẫu số.

Trong benchmark có qrels đầy đủ cho tập corpus cố định, có thể coi các item không relevant đã được xác nhận là non-relevant. Với qrels tạo từ pooling hoặc tập nhãn chưa đầy đủ, cần báo số unjudged trong top K và diễn giải metric như một ước lượng theo nhãn hiện có.

### Pooling để mở rộng qrels

Một cách thực tế là lấy hợp các kết quả top N từ nhiều hệ thống khác nhau (BM25, vector search, hybrid, reranker), sau đó đưa các item duy nhất vào danh sách để chuyên gia đánh giá. Cách này gọi là pooling. Nó giúp qrels bao phủ nhiều loại kết quả hơn so với chỉ lấy output của một retriever.

Pooling vẫn có thể thiên lệch về các hệ thống đã tham gia tạo pool. Một hệ thống mới có thể tìm ra item liên quan nằm ngoài pool và bị coi là unjudged. Hãy định kỳ mở rộng pool, lấy mẫu thêm từ corpus và đánh giá các kết quả mới.

## 12. Macro average và micro average

Metric trước tiên được tính riêng cho từng query. Khi cần một con số tổng hợp cho cả tập, phải chọn cách average.

### Macro average

Macro average lấy trung bình các điểm theo query:

\[
Macro\ P@K=\frac{1}{|Q|}\sum_{q\in Q}P@K(q)
\]

\[
Macro\ R@K=\frac{1}{|Q'|}\sum_{q\in Q'}R@K(q)
\]

`Q` là tập query được đưa vào phép tính P@K. `Q'` là tập query có ít nhất một item relevant đã được gán nhãn, vì Recall không xác định với query có mẫu số bằng 0.

Macro average cho mỗi query trọng số như nhau. Một query hiếm và một query phổ biến đóng góp ngang nhau vào điểm tổng.

### Micro average

Micro average cộng các hit trước rồi mới chia:

\[
Micro\ P@K=\frac{\sum_q hits_q}{K\cdot |Q|}
\]

\[
Micro\ R@K=\frac{\sum_q hits_q}{\sum_q |Rel(q)|}
\]

Micro average khiến query có nhiều tài liệu liên quan hoặc nhiều kết quả đóng góp nhiều hơn. Nó hữu ích khi muốn đo tổng thể theo lượng item, nhưng có thể che giấu nhóm query có chất lượng kém.

Trong báo cáo retrieval, nên công bố macro P@K/R@K làm kết quả chính và bổ sung phân bố theo query type hoặc micro average khi có lý do. Không so sánh một con số macro với một con số micro mà không ghi nhãn.

## 13. Tính metric bằng Java

Ví dụ dưới đây triển khai metric nhị phân từ ranked item IDs và qrels dạng `itemId -> grade`. Hàm giữ thứ tự xuất hiện đầu tiên khi loại trùng, lấy top K duy nhất và dùng mẫu số P@K cố định là K.

```java
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.OptionalDouble;
import java.util.Set;

public record RetrievalMetricResult(
    int k,
    int hits,
    int relevantCount,
    int returnedUniqueCount,
    int unjudgedInTopK,
    double precisionAtK,
    OptionalDouble recallAtK
) {}

public final class RetrievalMetrics {

    private RetrievalMetrics() {}

    public static RetrievalMetricResult evaluate(
        List<String> rankedItemIds,
        Map<String, Integer> qrels,
        int k,
        int relevanceThreshold
    ) {
        if (k <= 0) {
            throw new IllegalArgumentException("k must be greater than zero");
        }
        if (relevanceThreshold <= 0) {
            throw new IllegalArgumentException("threshold must be greater than zero");
        }

        Set<String> relevantIds = qrels.entrySet().stream()
            .filter(entry -> entry.getValue() >= relevanceThreshold)
            .map(Map.Entry::getKey)
            .collect(java.util.stream.Collectors.toSet());

        LinkedHashSet<String> uniqueRanking = new LinkedHashSet<>();
        for (String id : rankedItemIds) {
            if (id != null && !id.isBlank()) {
                uniqueRanking.add(id);
            }
        }

        List<String> topK = uniqueRanking.stream()
            .limit(k)
            .toList();

        int hits = (int) topK.stream()
            .filter(relevantIds::contains)
            .count();

        int unjudged = (int) topK.stream()
            .filter(id -> !qrels.containsKey(id))
            .count();

        double precision = hits / (double) k;
        OptionalDouble recall = relevantIds.isEmpty()
            ? OptionalDouble.empty()
            : OptionalDouble.of(hits / (double) relevantIds.size());

        return new RetrievalMetricResult(
            k,
            hits,
            relevantIds.size(),
            uniqueRanking.size(),
            unjudged,
            precision,
            recall
        );
    }
}
```

Hàm trên dùng qrels có thể chứa grade 0 và grade dương. `relevanceThreshold` xác định grade tối thiểu để coi là relevant. `unjudgedInTopK` giúp phát hiện kết quả chưa có nhãn; giá trị P@K trong ví dụ đang tính unjudged như không phải hit, nên cần công bố giả định này. Nếu benchmark yêu cầu qrels đầy đủ, nên fail validation khi top K có item chưa được gán nhãn thay vì chấp nhận metric có thể thiên lệch.

Đoạn code loại ID trùng trước khi cắt top K. Nếu backend trả cùng chunk nhiều lần, duplicate rate nên được ghi thành metric riêng; không nên để một ID lặp chiếm nhiều vị trí rồi làm sai số hit. Nếu mục tiêu đánh giá ở cấp tài liệu, hãy chuyển `chunkId` thành `sourceId` và collapse ranking trước khi gọi hàm.

## 14. Chạy đánh giá trên DocumentRetriever của Spring AI

`DocumentRetriever` cung cấp danh sách `Document` đã xếp hạng cho một `Query`. Có thể gọi retriever trực tiếp để đánh giá retrieval mà không cần gọi chat model tạo câu trả lời.

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.rag.Query;
import org.springframework.ai.rag.retrieval.search.DocumentRetriever;
import org.springframework.ai.rag.retrieval.search.VectorStoreDocumentRetriever;

DocumentRetriever retriever = VectorStoreDocumentRetriever.builder()
    .vectorStore(vectorStore)
    .topK(10)
    .similarityThreshold(0.50)
    .build();

for (EvaluationQuery testCase : evaluationQueries) {
    Query query = new Query(testCase.queryText());

    List<Document> retrieved = retriever.retrieve(query);

    List<String> rankedIds = retrieved.stream()
        .map(Document::getId)
        .toList();

    RetrievalMetricResult result = RetrievalMetrics.evaluate(
        rankedIds,
        qrelsByQuery.get(testCase.queryId()),
        5,
        2
    );

    report.add(testCase.queryId(), result);
}
```

`EvaluationQuery`, `qrelsByQuery` và `report` là model/helper do ứng dụng định nghĩa. Ví dụ cấu hình retriever lấy tối đa 10 kết quả để có thể tính nhiều cutoff như 1, 3, 5 và 10 từ cùng một ranking. Ngưỡng similarity và `topK` cần được giữ cố định trong một run để phép so sánh có ý nghĩa.

Nếu đánh giá thêm `DocumentPostProcessor` hoặc reranker, lưu ranking trước và sau bước đó rồi tính metric riêng. Khi đó có thể biết retriever ban đầu tìm được bằng chứng hay chưa và reranker có đưa bằng chứng lên top K tốt hơn không. Không gộp mọi thay đổi thành một con số cuối nếu muốn chẩn đoán nguyên nhân.

## 15. Phân biệt retrieval metrics với evaluator của câu trả lời

P@K và R@K đánh giá danh sách tài liệu so với qrels. Chúng không cần câu trả lời do LLM sinh. Spring AI cũng cung cấp `Evaluator` và các implementation như `RelevancyEvaluator` hoặc `FactCheckingEvaluator` để đánh giá response dựa trên câu hỏi và context.

| Công cụ/chỉ số | Đầu vào chính | Đo điều gì? |
|---|---|---|
| Precision@K | Ranked IDs + qrels | Mức chính xác của top K |
| Recall@K | Ranked IDs + qrels | Độ bao phủ các item liên quan đã gán nhãn |
| RelevancyEvaluator | User query, retrieved context, generated response | Response có phù hợp với query trong bối cảnh context không? |
| FactCheckingEvaluator | Claim/response và document context | Claim có được context hỗ trợ không? |
| Groundedness evaluation | Response claims và evidence | Các phát biểu có được bằng chứng hỗ trợ không? |

Một hệ thống có thể có Recall@10 cao nhưng câu trả lời vẫn sai vì prompt quá dài, model bỏ qua bằng chứng hoặc tổng hợp sai. Ngược lại, câu trả lời có thể đúng trên một query đơn lẻ dù retriever có Recall thấp vì chỉ cần một đoạn đã đủ trả lời. Do đó, đánh giá RAG cần cả retrieval metrics và answer metrics.

Trong Spring AI 2.1.0, `RelevancyEvaluator` kiểm tra response có phù hợp với user input và context hay không; `FactCheckingEvaluator` kiểm tra claim với tài liệu. Các evaluator này bổ sung cho P@K/R@K, không tự tính P@K/R@K trên tập qrels. <https://docs.spring.io/spring-ai/reference/2.1.0/evaluation/evaluators.html>

## 16. Thiết kế thí nghiệm so sánh retriever

Để so sánh BM25, vector search, hybrid retrieval hoặc các embedding model, cần giữ các điều kiện khác giống nhau:

- Dùng cùng query set và qrels version.
- Dùng cùng corpus snapshot, chunking và ID mapping.
- Dùng cùng filter quyền và điều kiện thời gian.
- Dùng cùng cutoff K và quy ước tính metric.
- Lưu model/index/configuration version của mỗi run.
- Không thay qrels giữa các run trong cùng một bảng so sánh.

Ví dụ bảng báo cáo:

| Run | P@5 | R@5 | P@10 | R@10 | p95 latency |
|---|---:|---:|---:|---:|---:|
| BM25 baseline | 0.72 | 0.48 | 0.58 | 0.77 | 42 ms |
| Vector v1 | 0.68 | 0.61 | 0.54 | 0.84 | 65 ms |
| Hybrid v1 | 0.79 | 0.73 | 0.63 | 0.91 | 88 ms |

Các con số trên chỉ minh họa cách trình bày, không phải benchmark của Spring AI hay một vector store cụ thể. Hybrid trong ví dụ đạt cả P@5 và R@5 cao hơn, nhưng độ trễ cũng tăng. Cần kiểm tra phân bố theo query type và chi phí để quyết định có phù hợp với sản phẩm không.

### Ablation study

Thử tắt/bật từng thành phần để hiểu đóng góp:

1. Retriever gốc.
2. Retriever + query rewrite.
3. Retriever + multi-query expansion.
4. Hybrid retriever.
5. Hybrid + reranker.
6. Hybrid + reranker + filter/dedup.

Giữ các thành phần còn lại cố định khi đo một thay đổi. Nếu thay đồng thời chunk size, embedding model, topK và reranker, không thể xác định thành phần nào tạo ra cải thiện.

## 17. Phân tích kết quả theo nhóm query

Một điểm trung bình có thể che giấu các nhóm query có chất lượng rất khác nhau. Hãy phân đoạn theo:

- Loại query: exact identifier, semantic question, multi-hop, comparison, multi-intent.
- Ngôn ngữ: tiếng Việt, tiếng Anh, truy vấn trộn ngôn ngữ.
- Độ dài query: ngắn, trung bình, dài.
- Kiểu dữ liệu: prose, bảng, code, log, PDF scan.
- Độ khó: câu hỏi trực tiếp, nhiều điều kiện, ngoại lệ hoặc phủ định.
- Quyền truy cập: public, tenant-specific, restricted.

Nếu P@5 cao ở câu hỏi mã lỗi nhưng Recall@10 thấp ở câu hỏi nhiều ý, có thể cần decomposition hoặc multi-query. Nếu Recall cao nhưng P@5 thấp, có thể cần reranking hoặc lọc nhiễu trước context augmentation. Nếu chỉ nhóm tiếng Việt không dấu có metric thấp, cần kiểm tra analyzer, tokenizer và chuẩn hóa query.

Đừng dùng aggregate metric để che giấu lỗi bảo mật. Query trả về tài liệu ngoài tenant là lỗi nghiêm trọng ngay cả khi P@K tổng thể cao. Hãy có kiểm thử authorization riêng và coi mọi kết quả vượt quyền là lỗi chặn phát hành.

## 18. Những bẫy khi diễn giải Precision@K và Recall@K

### P@K không xét thứ tự bên trong top K

Hai ranking có cùng tập 5 kết quả nhưng đảo thứ tự vẫn có P@5 giống nhau. P@K không phản ánh kết quả liên quan xuất hiện ở rank 1 hay rank 5. Nếu thứ tự trong top K quan trọng, bổ sung MRR, MAP hoặc nDCG.

### Recall phụ thuộc độ đầy đủ của qrels

Nếu chuyên gia mới gán nhãn 3 chunk liên quan trong khi corpus còn 5 chunk liên quan khác chưa được phát hiện, Recall@K có thể trông cao hơn thực tế. Mở rộng qrels bằng pooling và sampling để giảm vấn đề này.

### Chunking ảnh hưởng trực tiếp tới đơn vị đo

Thay đổi chunk size có thể biến một chunk cũ thành nhiều chunk mới. Nếu dùng qrels cũ theo chunk ID, kết quả không còn cùng đơn vị so sánh. Khi thay chunking, cần xây lại mapping và gán nhãn hoặc đánh giá ở cấp document/source ổn định.

### Duplicate làm méo metric

Nếu cùng một ID xuất hiện nhiều lần, phải có chính sách dedup trước khi tính top K. Đồng thời theo dõi tỷ lệ duplicate để không che giấu lỗi join/retriever.

### Similarity score không phải relevance label

Cosine similarity hoặc distance là điểm do mô hình/backend tính. Nó không tự xác nhận tài liệu có trả lời query. Qrels cần được gán độc lập; không dùng ngưỡng similarity để tạo nhãn ground truth rồi lại dùng chính retriever đó để đánh giá.

### Threshold và K tương tác với nhau

Similarity threshold cao có thể làm backend trả ít hơn K kết quả. Với P@K dùng mẫu số cố định, các slot thiếu làm điểm giảm. Hãy báo cả số lượng kết quả thực tế và cấu hình threshold để hiểu vì sao.

## 19. Quy trình xây dựng benchmark retrieval

1. Chọn một corpus snapshot và xác định item ID ở cấp chunk hoặc document.
2. Thu thập query thực tế, loại dữ liệu nhạy cảm và tạo query ID ổn định.
3. Viết rubric relevance có ví dụ cho grade 0–3.
4. Tạo pool item từ nhiều retriever/phiên bản để chuyên gia đánh giá.
5. Gán nhãn độc lập, adjudicate bất đồng và lưu qrels version.
6. Chạy từng retriever với cấu hình được ghi lại, lưu ranking và score.
7. Tính P@K/R@K tại nhiều cutoff, đồng thời báo số unjudged và query không có relevant item.
8. Tính macro average và phân tích theo query type; thêm micro average nếu cần.
9. So sánh baseline và candidate trên cùng query set, qrels và corpus snapshot.
10. Kiểm tra riêng các lỗi nghiêm trọng như rò rỉ tenant, stale source và missing evidence.
11. Lưu report cùng code/configuration version để có thể tái lập.

## 20. Checklist trước khi công bố kết quả

- [ ] Query set đại diện cho cách người dùng thực sự hỏi.
- [ ] Qrels có rubric rõ ràng và đã xác định relevance threshold.
- [ ] Đã chọn nhất quán chunk-level hoặc document-level evaluation.
- [ ] Đã ghi số item relevant cho từng query.
- [ ] Đã phân biệt non-relevant với unjudged.
- [ ] Đã xác định quy ước P@K khi số kết quả trả về nhỏ hơn K.
- [ ] Đã xử lý duplicate IDs trước khi tính metric.
- [ ] Đã xử lý query không có relevant item cho Recall.
- [ ] Đã ghi macro/micro averaging và cutoff K.
- [ ] Đã lưu retriever, embedding, chunking, filter và corpus version.
- [ ] Đã phân tích theo query type thay vì chỉ nhìn điểm trung bình.
- [ ] Đã đánh giá answer quality riêng với retrieval quality.
- [ ] Đã kiểm thử tenant isolation và access filter độc lập.

Precision@K và Recall@K cung cấp hai góc nhìn bổ sung về chất lượng retrieval trên một tập query đã gán nhãn. P@K cho biết top K có sạch và hữu ích không; R@K cho biết danh sách đó đã bao phủ được bao nhiêu bằng chứng liên quan đã biết. Khi qrels được xây dựng cẩn thận, đơn vị đánh giá nhất quán và unjudged được xử lý minh bạch, hai chỉ số này giúp so sánh retriever, tuning `topK`, threshold, hybrid search và reranker một cách có thể tái lập. Chúng cần được kết hợp với đánh giá câu trả lời, citations, latency, chi phí và kiểm thử quyền truy cập để phản ánh đầy đủ chất lượng một hệ thống RAG.

## Tài liệu tham khảo

- [Spring AI 2.1.0 — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring AI 2.1.0 — Evaluators](https://docs.spring.io/spring-ai/reference/2.1.0/evaluation/evaluators.html)
- [Introduction to Information Retrieval — Evaluation in information retrieval](https://nlp.stanford.edu/IR-book/)
- [TREC — Relevance assessments and evaluation](https://trec.nist.gov/)
