# Đánh giá precision, recall, MRR và NDCG trên tập truy vấn có nhãn

**Chương:** Điểm và xếp hạng  
**Module:** DATABASE_ENGINE_SEARCH_ELASTICSEARCH  
**Phạm vi:** Xây dựng tập truy vấn có nhãn relevance (query set và qrels), đo chất lượng thứ tự kết quả bằng Precision@k, Recall@k, Mean Reciprocal Rank (MRR) và Normalized Discounted Cumulative Gain (NDCG); dùng Elasticsearch Rank Evaluation API để so sánh các phương án Query DSL, analyzer, BM25 và ranking signals. Bài học bao gồm quy trình gán nhãn, ví dụ tính tay, đánh giá offline, kiểm soát sai lệch và tích hợp Java/Spring.

## 1. Vì sao không thể đánh giá search chỉ bằng số lượng hit hoặc _score?

Một hệ thống tìm kiếm tài liệu kỹ thuật nhận truy vấn:

- spring data elasticsearch
- lucene relevance scoring
- cách tối ưu query
- vector search

Mỗi truy vấn trả về một danh sách document đã được sắp xếp. Có thể một truy vấn trả 1.000 hit, truy vấn khác trả 20 hit; con số đó chưa cho biết kết quả có hữu ích hay không. Tương tự, _score của Elasticsearch là điểm nội bộ dùng để xếp hạng trong một lần tìm kiếm. Điểm 12.4 không tự chứng minh tốt hơn điểm 8.7 của một query khác, một index khác hoặc một phiên bản analyzer khác.

Để trả lời câu hỏi "kết quả có tốt không?", cần biết **document nào thực sự liên quan đến từng truy vấn** và đánh giá thứ tự trả về so với những đánh giá đó.

Ví dụ với truy vấn "spring data elasticsearch":

| Vị trí | Document | Đánh giá liên quan |
|---:|---|---|
| 1 | Hướng dẫn tích hợp Spring Data Elasticsearch | Rất liên quan |
| 2 | Tổng quan Elasticsearch Java API Client | Có liên quan |
| 3 | Hướng dẫn cài Spring Boot REST | Ít liên quan |
| 4 | Tối ưu BM25 cho Lucene | Không liên quan |

Một ranking tốt nên đưa tài liệu hữu ích lên trên. Một hệ thống có thể tìm được nhiều tài liệu liên quan nhưng xếp chúng ở cuối danh sách; ngược lại, nó có thể đưa đúng một tài liệu lên đầu nhưng bỏ sót nhiều tài liệu quan trọng. Vì vậy cần nhiều metric để nhìn các khía cạnh khác nhau.

### Mục tiêu học tập

Sau bài học, người học có thể:

- Xây query set đại diện cho nhu cầu tìm kiếm thực tế.
- Tạo qrels (query relevance judgments) với mức độ liên quan rõ ràng.
- Tính Precision@k, Recall@k, MRR@k và NDCG@k.
- Giải thích khi nào mỗi metric phù hợp và những giới hạn của nó.
- Phân biệt macro average, micro average và cách tổng hợp metric theo query.
- Sử dụng Elasticsearch _rank_eval để đo ranking theo tập nhãn.
- So sánh baseline với các biến thể query, boost, analyzer hoặc scoring.
- Thiết kế đánh giá có kiểm soát, tránh rò rỉ dữ liệu và thiên lệch nhãn.
- Tích hợp quy trình đánh giá vào Java/Spring và CI.

## 2. Query set và qrels: nền móng của đánh giá ranking

### 2.1. Query set là gì?

**Query set** là tập các truy vấn đại diện cho nhu cầu người dùng mà hệ thống cần phục vụ. Mỗi truy vấn nên có ID ổn định, nội dung, loại ý định và các metadata cần thiết để phân tích.

Ví dụ:

| Query ID | Nội dung | Ý định | Nhóm |
|---|---|---|---|
| q-001 | spring data elasticsearch | Tìm hướng dẫn tích hợp | Technical / Java |
| q-002 | lucene relevance scoring | Tìm hiểu xếp hạng | Technical / Search |
| q-003 | vector search | Tìm kiến thức semantic search | Technical / Vector |
| q-004 | lỗi mapping keyword | Khắc phục sự cố | Troubleshooting |
| q-005 | co so du lieu | Tìm kiếm tiếng Việt không dấu | Vietnamese |

Query set không nên chỉ lấy những truy vấn phổ biến nhất. Nó cần bao phủ:

- Truy vấn phổ biến và truy vấn ít gặp (head, torso, tail).
- Từ khóa ngắn, câu dài, cụm từ, mã định danh.
- Nhiều ngôn ngữ, có dấu/không dấu, lỗi gõ phổ biến.
- Ý định tìm hiểu, điều hướng, so sánh, troubleshooting.
- Truy vấn không có kết quả hoặc có rất ít tài liệu liên quan.
- Nhóm người dùng, tenant và phạm vi dữ liệu khác nhau nếu sản phẩm có các phân khúc đó.

### 2.2. Qrels là gì?

**Qrels** (query relevance judgments) là tập đánh giá cho biết document nào liên quan đến truy vấn nào và mức độ liên quan ra sao.

Một bản ghi qrels có thể được mô hình hóa:

| query_id | document_id | relevance |
|---|---|---:|
| q-001 | article-101 | 3 |
| q-001 | article-102 | 2 |
| q-001 | article-103 | 1 |
| q-001 | article-104 | 0 |
| q-002 | article-201 | 3 |
| q-002 | article-202 | 1 |

Trong bài này sử dụng thang nhãn minh họa:

| Nhãn | Ý nghĩa |
|---:|---|
| 0 | Không liên quan |
| 1 | Ít liên quan / chỉ hữu ích ở một phần nhỏ |
| 2 | Liên quan / đáp ứng phần lớn nhu cầu |
| 3 | Rất liên quan / đáp ứng trực tiếp nhu cầu |

Đây là **rubric của dự án**, không phải thang điểm bắt buộc của Elasticsearch. Nhóm sản phẩm phải định nghĩa tiêu chí cho từng miền dữ liệu. Có thể dùng thang nhị phân 0/1 nếu chỉ cần đánh giá relevant/not relevant, nhưng thang graded relevance sẽ hữu ích cho NDCG.

### 2.3. Một truy vấn cần nhiều judgments

Để đánh giá Recall hoặc NDCG có ý nghĩa, cần biết đủ các document liên quan trong phạm vi corpus được xét. Nếu chỉ gán nhãn cho ba hit đầu tiên của một ranking, ta chưa biết có tài liệu liên quan nào ở vị trí 50 hay không.

Một quy trình tạo qrels:

1. Thu thập truy vấn thật đã được ẩn danh và làm sạch dữ liệu nhạy cảm.
2. Chọn truy vấn đại diện theo intent, tần suất, ngôn ngữ và phân khúc.
3. Tạo candidate pool bằng nhiều phương án retrieval: baseline, query mới, lexical, semantic, hybrid hoặc kết quả từ người biên tập.
4. Hợp nhất document ID và loại trùng trong pool.
5. Cho người đánh giá gán nhãn theo rubric; không cho họ biết document đến từ ranking nào nếu có thể.
6. Với các trường hợp bất đồng, dùng người đánh giá thứ hai hoặc adjudication.
7. Lưu phiên bản query set, qrels, corpus và rubric.

~~~mermaid
flowchart TD
    A["Truy vấn người dùng đã ẩn danh"] --> B["Chọn query set đại diện"]
    B --> C["Chạy nhiều retrieval / ranking"]
    C --> D["Hợp nhất candidate pool"]
    D --> E["Gán nhãn relevance theo rubric"]
    E --> F["Qrels có phiên bản"]
    F --> G["Đánh giá các ranking trên cùng nhãn"]
    G --> H["Phân tích metric và lỗi"]
~~~

### 2.4. Unjudged không đồng nghĩa non-relevant

Một document không có trong qrels có thể là:

- Đã được đánh giá và xác nhận không liên quan (nhãn 0).
- Chưa từng được người đánh giá xem.
- Không nằm trong candidate pool lúc tạo judgments.

Hai trường hợp đầu và cuối không giống nhau. Nếu mặc định tất cả document chưa có nhãn là không liên quan, metric có thể phạt một hệ thống mới tìm ra tài liệu hữu ích mà hệ thống tạo qrels cũ chưa từng đưa vào pool.

Để giảm vấn đề:

- Mở rộng candidate pool khi có ranking mới.
- Đánh giá thêm các hit chưa có nhãn.
- Lưu riêng trạng thái "unjudged" và nhãn 0.
- Dùng cùng chính sách xử lý unjudged cho mọi hệ thống được so sánh.
- Ghi rõ unknown_doc_rating khi dùng metric DCG trong Rank Evaluation API.

### 2.5. Rubric và chất lượng nhãn

Một rubric tốt cần mô tả bằng ví dụ cụ thể:

| Tiêu chí | Nhãn 0 | Nhãn 1 | Nhãn 2 | Nhãn 3 |
|---|---|---|---|---|
| Đáp ứng nhu cầu | Không giải quyết | Chỉ liên quan gián tiếp | Giải quyết phần lớn | Giải quyết trực tiếp, đầy đủ |
| Độ chính xác | Sai chủ đề | Có phần đúng | Hầu hết đúng | Chính xác, có căn cứ |
| Mức hữu ích | Không dùng được | Cần tìm tiếp nhiều | Có thể áp dụng | Có thể dùng ngay |

Với tài liệu kỹ thuật, có thể thêm tiêu chí version compatibility, tính cập nhật và độ sâu. Với tìm kiếm sản phẩm, có thể cần availability, thuộc tính bắt buộc hoặc phù hợp nhu cầu.

Không để nhãn relevance bị đồng nhất với độ phổ biến, độ mới hoặc vị trí hiện tại của document. Một tài liệu cũ vẫn có thể rất liên quan cho truy vấn lịch sử; một tài liệu mới không tự động là câu trả lời tốt.

## 3. Precision@k — trong top k có bao nhiêu kết quả liên quan?

**Precision@k** đo tỷ lệ document liên quan trong k vị trí đầu.

Với nhãn nhị phân:

\[
P@k = \frac{\text{số document relevant trong top }k}{k}
\]

Ví dụ top 5 có 3 document liên quan:

\[
P@5 = \frac{3}{5} = 0.6
\]

### Cách hiểu

- Precision cao: ít kết quả không liên quan xuất hiện trong danh sách đầu.
- Precision thấp: người dùng phải bỏ qua nhiều kết quả nhiễu.
- Metric này phù hợp khi giao diện chỉ hiển thị một số kết quả đầu hoặc chi phí đọc kết quả nhiễu cao.

### Những điểm cần xác định

- Ngưỡng nào được xem là relevant? Ví dụ relevance từ 1 trở lên hay chỉ từ 2 trở lên.
- k là 5, 10 hay 20 theo UI thực tế?
- Nếu search trả ít hơn k hit, phần vị trí còn thiếu được tính thế nào? Theo định nghĩa Precision@k thông thường, mẫu số vẫn là k; các vị trí không có hit không được xem là relevant.
- Có tính document trùng ID hoặc duplicate content không? Nên xử lý ở tầng corpus/query protocol.

Precision@k không đo được tất cả document liên quan có được tìm ra hay không. Một hệ thống trả một tài liệu rất tốt ở vị trí đầu nhưng bỏ sót 100 tài liệu liên quan vẫn có thể có Precision@1 = 1.

## 4. Recall@k — tìm được bao nhiêu trong tổng số tài liệu liên quan?

**Recall@k** đo tỷ lệ tài liệu liên quan đã được tìm thấy trong top k so với tổng số tài liệu liên quan đã được gán nhãn cho truy vấn.

\[
R@k = \frac{\text{số document relevant trong top }k}
{\text{tổng số document relevant trong qrels của query}}
\]

Ví dụ một truy vấn có 10 document liên quan trong qrels; top 5 tìm được 4:

\[
R@5 = \frac{4}{10} = 0.4
\]

### Cách hiểu

- Recall cao: hệ thống tìm được nhiều tài liệu liên quan trong phạm vi corpus được đánh giá.
- Recall thấp: còn nhiều tài liệu liên quan bị bỏ sót.
- Phù hợp khi muốn người dùng có khả năng khám phá đầy đủ, ví dụ tra cứu pháp lý, tài liệu nghiên cứu hoặc catalog.

### Recall phụ thuộc chất lượng qrels

Nếu qrels chưa bao phủ đủ các tài liệu liên quan, mẫu số bị thiếu và Recall có thể bị ước lượng sai. Đây là lý do cần candidate pooling và quy trình mở rộng judgments khi ranking thay đổi.

Nếu một query không có tài liệu relevant nào được gán nhãn, Recall không có mẫu số hợp lệ. Cần xác định chính sách: loại query khỏi phép tính recall, báo riêng nhóm no-answer hoặc dùng quy ước của công cụ đánh giá; không tự chia cho 0.

## 5. MRR — kết quả liên quan đầu tiên xuất hiện ở vị trí nào?

**Reciprocal Rank (RR)** của một truy vấn là nghịch đảo vị trí của document relevant đầu tiên:

\[
RR@k =
\begin{cases}
\frac{1}{r}, & \text{nếu document relevant đầu tiên ở rank }r \leq k \\
0, & \text{nếu không có document relevant trong top }k
\end{cases}
\]

**Mean Reciprocal Rank (MRR)** là trung bình RR của nhiều truy vấn:

\[
MRR@k = \frac{1}{|Q|}\sum_{q \in Q} RR_q@k
\]

Ví dụ:

| Query | Rank của document relevant đầu tiên | RR |
|---|---:|---:|
| q-001 | 1 | 1.0 |
| q-002 | 2 | 0.5 |
| q-003 | 4 | 0.25 |
| q-004 | Không có trong top 5 | 0 |

\[
MRR@5 = \frac{1 + 0.5 + 0.25 + 0}{4} = 0.4375
\]

### Khi nào MRR hữu ích?

MRR phù hợp với truy vấn có một câu trả lời chính hoặc một tài liệu điều hướng mà người dùng muốn tìm nhanh:

- Tìm trang hướng dẫn cụ thể.
- Tìm sản phẩm theo mã/tên.
- Tìm bài viết có câu trả lời trực tiếp.
- Tìm endpoint hoặc tài liệu API cụ thể.

MRR chỉ quan tâm **document relevant đầu tiên**. Nó không quan tâm các kết quả relevant ở vị trí sau. Nếu một query có 10 tài liệu hữu ích, MRR không đo được độ phong phú của 10 kết quả đó.

Vì vậy MRR thường được xem cùng Precision/Recall hoặc NDCG, không nên dùng một mình cho mọi hệ thống search.

## 6. NDCG — chất lượng thứ tự với mức độ liên quan nhiều cấp

Precision, Recall và MRR thường quy relevance thành hai trạng thái relevant/not relevant theo một ngưỡng. Trong thực tế, hai tài liệu đều có thể liên quan nhưng một tài liệu hữu ích hơn tài liệu còn lại.

**Normalized Discounted Cumulative Gain (NDCG)** sử dụng nhãn relevance có cấp và ưu tiên kết quả liên quan hơn khi chúng xuất hiện ở vị trí cao.

### 6.1. Gain

Một công thức gain thường dùng:

\[
gain(rel_i) = 2^{rel_i} - 1
\]

Với thang nhãn 0–3:

| Relevance | Gain |
|---:|---:|
| 0 | 0 |
| 1 | 1 |
| 2 | 3 |
| 3 | 7 |

Một document được gán nhãn 3 có gain cao hơn document nhãn 1; việc đưa nó lên đầu ranking có giá trị lớn hơn.

### 6.2. Discounted Cumulative Gain (DCG)

Vị trí càng thấp thì đóng góp càng bị giảm:

\[
DCG@k = \sum_{i=1}^{k}
\frac{2^{rel_i}-1}{\log_2(i+1)}
\]

Trong đó:

- rel_i là relevance của document ở vị trí i.
- Vị trí đầu tiên có i = 1, discount là log2(2) = 1.
- Vị trí thấp hơn được chia cho hệ số lớn hơn.

Có một số biến thể DCG sử dụng gain/discount khác. Khi so sánh với công cụ cụ thể, phải dùng cùng định nghĩa và cấu hình.

### 6.3. Ideal DCG (IDCG)

IDCG là DCG tối đa có thể đạt được nếu sắp xếp các document đã gán nhãn theo relevance giảm dần:

\[
IDCG@k = DCG@k \text{ của thứ tự lý tưởng}
\]

### 6.4. NDCG

\[
NDCG@k = \frac{DCG@k}{IDCG@k}
\]

Nếu IDCG bằng 0 (không có document relevant trong judgments), NDCG không có mẫu số hợp lệ. Cần thống nhất chính sách loại query hoặc báo riêng nhóm đó.

NDCG thường nằm trong khoảng 0 đến 1 theo công thức và dữ liệu relevance không âm. Giá trị gần 1 biểu thị ranking gần với thứ tự lý tưởng theo judgments.

### 6.5. Ví dụ tính tay

Giả sử qrels của query có ba tài liệu liên quan:

| Document | Relevance | Gain |
|---|---:|---:|
| A | 3 | 7 |
| B | 2 | 3 |
| C | 1 | 1 |
| X | 0 | 0 |

Ranking hệ thống trả về:

| Rank | Document | Relevance |
|---:|---|---:|
| 1 | A | 3 |
| 2 | X | 0 |
| 3 | B | 2 |
| 4 | C | 1 |

Với k = 3:

\[
DCG@3 = 7 + \frac{0}{\log_2 3}
 + \frac{3}{\log_2 4}
= 7 + 0 + 1.5 = 8.5
\]

Thứ tự lý tưởng là A, B, C:

\[
IDCG@3 = 7 + \frac{3}{\log_2 3}
 + \frac{1}{\log_2 4}
\approx 9.3928
\]

Do đó:

\[
NDCG@3 = \frac{8.5}{9.3928} \approx 0.905
\]

Trong cùng ranking:

- P@3 = 2/3 ≈ 0.667 nếu ngưỡng relevant là 1.
- R@3 = 2/3 ≈ 0.667, vì có 2 trong 3 document relevant được tìm thấy.
- MRR@3 = 1, vì document relevant đầu tiên ở rank 1.
- NDCG@3 ≈ 0.905, vì tài liệu relevance 2 bị xếp sau tài liệu không liên quan.

Các metric nhìn cùng một ranking từ các góc khác nhau. MRR@3 bằng 1 không có nghĩa ranking hoàn hảo; nó chỉ nói rằng tài liệu relevant đầu tiên ở vị trí 1.

## 7. Chọn metric theo mục tiêu sản phẩm

| Metric | Câu hỏi chính | Phù hợp khi | Điểm mù |
|---|---|---|---|
| Precision@k | Top k có sạch không? | Kết quả đầu cần ít nhiễu | Không đo tổng tài liệu relevant bị bỏ sót |
| Recall@k | Tìm được bao nhiêu tài liệu relevant? | Muốn bao phủ tài liệu | Không đo thứ tự chi tiết trong top k |
| MRR@k | Kết quả relevant đầu tiên có sớm không? | Có một câu trả lời/đích chính | Bỏ qua các kết quả relevant phía sau |
| NDCG@k | Thứ tự có ưu tiên tài liệu hữu ích hơn không? | Relevance nhiều cấp, danh sách dài | Phụ thuộc rubric và độ đầy đủ của judgments |

Ví dụ theo sản phẩm:

- Search hỗ trợ kỹ thuật: NDCG@10 và Recall@20 có thể phù hợp vì có nhiều tài liệu liên quan với mức hữu ích khác nhau.
- Search điều hướng một tài liệu cụ thể: MRR@5 có thể quan trọng.
- Search catalog hiển thị 10 sản phẩm: Precision@10 và NDCG@10 có thể phản ánh chất lượng top page.
- Search pháp lý/nghiên cứu: Recall@50 có thể quan trọng để giảm bỏ sót.

Không chọn metric chỉ vì nó đang có giá trị cao nhất. Chọn metric gắn với hành vi người dùng và chi phí sai sót.

## 8. Tổng hợp metric trên nhiều truy vấn

### 8.1. Macro average

Tính metric riêng cho từng query rồi lấy trung bình:

\[
MacroMetric = \frac{1}{|Q|}\sum_{q \in Q} Metric(q)
\]

Mỗi query có trọng số ngang nhau. Một truy vấn hiếm nhưng quan trọng có thể đóng góp ngang truy vấn phổ biến.

Ví dụ:

| Query | NDCG@10 |
|---|---:|
| q-001 | 0.90 |
| q-002 | 0.60 |
| q-003 | 0.30 |

Macro NDCG@10:

\[
(0.90 + 0.60 + 0.30)/3 = 0.60
\]

### 8.2. Micro aggregation

Micro aggregation gộp các đơn vị đếm trước rồi mới tính tỷ lệ. Với precision/recall, query có nhiều hit hoặc nhiều judgments có thể đóng góp trọng số lớn hơn. Cách này trả lời câu hỏi khác macro average.

Ví dụ:

- Query A: 2 relevant trong top 5.
- Query B: 8 relevant trong top 10.

Macro Precision@k theo từng query: (0.4 + 0.8)/2 = 0.6. Nếu gộp số relevant và tổng vị trí: (2+8)/(5+10) = 0.667. Hai con số khác nhau vì cách gán trọng số khác nhau.

MRR và NDCG thường được báo cáo bằng trung bình theo query. Không gộp _score hoặc DCG thô giữa các query có corpus/độ khó khác nhau rồi gọi đó là NDCG tổng.

### 8.3. Báo cáo theo phân khúc

Một số hệ thống có điểm tổng tốt nhưng thất bại ở một nhóm người dùng. Hãy phân tích:

- Query head / torso / tail.
- Tiếng Việt có dấu / không dấu / tiếng Anh.
- Intent: navigational, informational, troubleshooting, transactional.
- Người dùng mới / người dùng chuyên sâu.
- Tenant, loại document, category.
- Truy vấn có zero-result hoặc ít tài liệu relevant.

Không chỉ báo cáo một số trung bình duy nhất.

## 9. Xây bộ đánh giá đáng tin cậy

### 9.1. Tách development set và test set

Nếu liên tục điều chỉnh boost, analyzer, synonym và query dựa trên cùng một tập qrels, hệ thống có thể overfit vào bộ đánh giá.

Nên chia:

- **Development set:** dùng để phát triển query/ranking và phân tích lỗi.
- **Validation set:** dùng để chọn tham số hoặc so sánh các phương án.
- **Test set:** giữ lại, chỉ dùng để đánh giá cuối cùng trước khi phát hành.

Nếu query set có nhiều truy vấn tương tự từ cùng một chủ đề/người dùng, cần tách theo nhóm phù hợp để tránh các truy vấn gần như giống nhau xuất hiện ở cả train và test.

### 9.2. Đánh giá mù và bất đồng giữa người gán nhãn

Người gán nhãn nên đánh giá document theo query và rubric, không biết document đứng thứ mấy trong ranking hoặc hệ thống nào trả về nếu quy trình cho phép. Điều này giảm thiên lệch do vị trí.

Với các truy vấn quan trọng:

- Có ít nhất hai người đánh giá độc lập cho một phần hoặc toàn bộ judgments.
- Ghi lại lý do bất đồng và có quy trình phân xử.
- Theo dõi inter-annotator agreement bằng chỉ số phù hợp (ví dụ Cohen's kappa cho hai người và nhãn phân loại; weighted kappa cho nhãn thứ bậc).
- Cập nhật rubric khi phát hiện cách hiểu khác nhau.

Không dùng một hệ số agreement để thay thế việc đọc các trường hợp bất đồng.

### 9.3. Candidate pooling

Qrels thường được xây từ một pool gồm kết quả top N của nhiều hệ thống. Ví dụ:

- Baseline BM25 top 20.
- BM25 với field boost top 20.
- Analyzer mới top 20.
- Semantic/vector retrieval top 20.
- Hybrid retrieval top 20.

Hợp nhất và loại trùng, sau đó đánh giá. Pooling giúp tăng độ bao phủ nhưng vẫn có thể bỏ sót document mà mọi hệ thống hiện tại không tìm thấy. Hãy bổ sung tài liệu từ nguồn biên tập hoặc sampling để giảm thiên lệch.

### 9.4. Lưu version và tái lập kết quả

Mỗi lần đánh giá cần ghi:

- Phiên bản Elasticsearch và Lucene.
- Index snapshot hoặc corpus version.
- Mapping, analyzer, synonym và index settings.
- Query DSL, boosts, rescore và ranking configuration.
- Query set/qrels version và rubric.
- Metric, k, relevance threshold, cách xử lý unjudged.
- Thời điểm chạy, tài nguyên, timeout và lỗi.

Nếu index hoặc qrels thay đổi, không so sánh số liệu như thể cùng một phép thử.

## 10. Elasticsearch Rank Evaluation API (_rank_eval)

Elasticsearch cung cấp Rank Evaluation API để chạy nhiều truy vấn và đánh giá thứ tự kết quả so với judgments do ứng dụng cung cấp.

API không tự tạo nhãn relevance. Bạn phải gửi:

- Danh sách request tìm kiếm.
- ID query.
- Danh sách document được đánh giá cùng rating.
- Metric và cutoff cần tính.

### 10.1. Cấu trúc tổng quát

~~~http
POST /_rank_eval
{
  "requests": [
    {
      "id": "q-001",
      "request": {
        "query": {
          "match": {
            "title": "spring data elasticsearch"
          }
        },
        "size": 10
      },
      "ratings": [
        {
          "_index": "articles",
          "_id": "article-101",
          "rating": 3
        },
        {
          "_index": "articles",
          "_id": "article-102",
          "rating": 2
        },
        {
          "_index": "articles",
          "_id": "article-103",
          "rating": 1
        },
        {
          "_index": "articles",
          "_id": "article-104",
          "rating": 0
        }
      ]
    }
  ],
  "metric": {
    "precision": {
      "k": 10,
      "relevant_rating_threshold": 1
    }
  }
}
~~~

Trong đó:

- requests[].id: ID truy vấn trong query set.
- requests[].request: phần body của Search API cho truy vấn đó.
- requests[].ratings: judgments gắn với index, document ID và mức relevance.
- metric: metric cần tính; tham số cụ thể phụ thuộc loại metric.

Ví dụ dùng precision với ngưỡng relevance 1: rating từ 1 trở lên được xem là relevant cho phép tính nhị phân. Document rating 0 là đã được đánh giá và không liên quan.

### 10.2. Precision@k

~~~http
POST /_rank_eval
{
  "requests": [
    {
      "id": "q-001",
      "request": {
        "query": {
          "multi_match": {
            "query": "spring data elasticsearch",
            "fields": ["title^3", "body"]
          }
        },
        "size": 5
      },
      "ratings": [
        { "_index": "articles", "_id": "article-101", "rating": 3 },
        { "_index": "articles", "_id": "article-102", "rating": 2 },
        { "_index": "articles", "_id": "article-103", "rating": 1 },
        { "_index": "articles", "_id": "article-104", "rating": 0 }
      ]
    }
  ],
  "metric": {
    "precision": {
      "k": 5,
      "relevant_rating_threshold": 1
    }
  }
}
~~~

### 10.3. Recall@k

Giữ nguyên query requests và ratings, thay metric:

~~~json
{
  "recall": {
    "k": 5,
    "relevant_rating_threshold": 1
  }
}
~~~

Recall dựa trên số tài liệu được đánh giá là relevant trong qrels của query. Vì vậy judgments cần đủ bao phủ cho phạm vi corpus mà bạn muốn đánh giá.

### 10.4. MRR@k

~~~json
{
  "mean_reciprocal_rank": {
    "k": 5,
    "relevant_rating_threshold": 1
  }
}
~~~

MRR dùng ngưỡng để xác định document relevant. Nó chỉ quan tâm vị trí của document relevant đầu tiên trong top k.

### 10.5. NDCG@k

Rank Evaluation API cung cấp metric dcg; đặt normalize: true để tính normalized DCG (NDCG):

~~~json
{
  "dcg": {
    "k": 5,
    "normalize": true,
    "unknown_doc_rating": 0
  }
}
~~~

unknown_doc_rating xác định rating dùng cho document trong kết quả nhưng không có judgment tương ứng. Giá trị 0 có nghĩa document chưa được gán nhãn được xử lý như gain 0 trong phép tính này. Đây là một lựa chọn đánh giá, không phải bằng chứng rằng document đó thực sự không liên quan. Nếu qrels chưa đầy đủ, hãy bổ sung judgments thay vì dựa hoàn toàn vào giá trị mặc định.

Các ví dụ metric ở trên là những object thay thế cho trường metric trong cùng request. Có thể chạy các lần đánh giá riêng cho Precision, Recall, MRR và NDCG để dễ lưu kết quả và so sánh.

### 10.6. Đọc response

Response Rank Evaluation thường cung cấp:

- metric_score: điểm metric tổng hợp theo các request được đánh giá.
- details: kết quả theo từng query ID.
- details[query_id].metric_score: điểm của query đó.
- details[query_id].hits: danh sách hit, rank, score và rating nếu có judgment.
- failures: lỗi của từng request hoặc metric nếu có.

Tên trường chi tiết và cấu trúc có thể thay đổi theo phiên bản; đọc response thực tế và API docs của cluster đang chạy.

Không chỉ lưu metric_score tổng. Lưu cả per-query details để tìm ra nhóm query bị giảm chất lượng.

## 11. Lab: tạo query set, qrels và đánh giá bằng _rank_eval

**Môi trường:** Elasticsearch development/staging có quyền tạo index và gọi Rank Evaluation API. Dữ liệu dưới đây là tài liệu giả lập để học cách đánh giá. Tên index articles-rank-lab chỉ dùng cho lab.

### Bước 1 — Tạo index

~~~http
PUT /articles-rank-lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "title": { "type": "text" },
      "body": { "type": "text" },
      "category": { "type": "keyword" },
      "status": { "type": "keyword" },
      "published_at": { "type": "date" }
    }
  }
}
~~~

### Bước 2 — Nạp tài liệu mẫu

~~~http
POST /articles-rank-lab/_bulk
{"index":{"_id":"a1"}}
{"title":"Spring Data Elasticsearch","body":"Integrate Spring Boot applications with Elasticsearch repositories and Java configuration.","category":"java","status":"published","published_at":"2026-10-10T00:00:00Z"}
{"index":{"_id":"a2"}}
{"title":"Elasticsearch Java API Client","body":"Use the Java client to index documents, execute searches and handle responses.","category":"java","status":"published","published_at":"2026-10-11T00:00:00Z"}
{"index":{"_id":"a3"}}
{"title":"Lucene Scoring and Relevance","body":"Understand BM25, term statistics, field boosts and ranking evaluation.","category":"search","status":"published","published_at":"2026-10-12T00:00:00Z"}
{"index":{"_id":"a4"}}
{"title":"Spring Boot REST APIs","body":"Build REST controllers and services with Spring Boot.","category":"java","status":"published","published_at":"2026-10-13T00:00:00Z"}
{"index":{"_id":"a5"}}
{"title":"Vector Search with Elasticsearch","body":"Explore dense vectors, semantic retrieval and hybrid search.","category":"search","status":"published","published_at":"2026-10-14T00:00:00Z"}
~~~

Kiểm tra Bulk response và refresh:

~~~http
POST /articles-rank-lab/_refresh
GET /articles-rank-lab/_count
~~~

Kỳ vọng 5 document nếu tất cả item Bulk thành công.

### Bước 3 — Xác định query set và judgments

Query q-001:

~~~json
{
  "id": "q-001",
  "text": "spring data elasticsearch",
  "ratings": {
    "a1": 3,
    "a2": 2,
    "a4": 1,
    "a3": 0,
    "a5": 0
  }
}
~~~

Query q-002:

~~~json
{
  "id": "q-002",
  "text": "lucene relevance scoring",
  "ratings": {
    "a3": 3,
    "a2": 1,
    "a5": 1,
    "a1": 0,
    "a4": 0
  }
}
~~~

Các rating là judgments được giả định trước cho lab, không phải đánh giá tự động của Elasticsearch. Trong dự án thật, chúng phải đến từ rubric và người đánh giá.

### Bước 4 — Gọi Rank Evaluation API để đo Precision@3

~~~http
POST /_rank_eval
{
  "requests": [
    {
      "id": "q-001",
      "request": {
        "query": {
          "multi_match": {
            "query": "spring data elasticsearch",
            "fields": ["title^3", "body"]
          }
        },
        "size": 3
      },
      "ratings": [
        { "_index": "articles-rank-lab", "_id": "a1", "rating": 3 },
        { "_index": "articles-rank-lab", "_id": "a2", "rating": 2 },
        { "_index": "articles-rank-lab", "_id": "a4", "rating": 1 },
        { "_index": "articles-rank-lab", "_id": "a3", "rating": 0 },
        { "_index": "articles-rank-lab", "_id": "a5", "rating": 0 }
      ]
    },
    {
      "id": "q-002",
      "request": {
        "query": {
          "multi_match": {
            "query": "lucene relevance scoring",
            "fields": ["title^3", "body"]
          }
        },
        "size": 3
      },
      "ratings": [
        { "_index": "articles-rank-lab", "_id": "a3", "rating": 3 },
        { "_index": "articles-rank-lab", "_id": "a2", "rating": 1 },
        { "_index": "articles-rank-lab", "_id": "a5", "rating": 1 },
        { "_index": "articles-rank-lab", "_id": "a1", "rating": 0 },
        { "_index": "articles-rank-lab", "_id": "a4", "rating": 0 }
      ]
    }
  ],
  "metric": {
    "precision": {
      "k": 3,
      "relevant_rating_threshold": 1
    }
  }
}
~~~

Đọc metric_score tổng và details theo từng query. Không đặt trước một kết quả số cố định vì thứ tự hit phụ thuộc analyzer, mapping, similarity, dữ liệu và phiên bản Elasticsearch.

### Bước 5 — Đo Recall@3

Gửi lại cùng requests và ratings, thay metric:

~~~json
{
  "recall": {
    "k": 3,
    "relevant_rating_threshold": 1
  }
}
~~~

So sánh Recall với Precision. Một query có thể có Precision tốt nhưng Recall thấp nếu top 3 chỉ chứa một phần nhỏ trong tổng số tài liệu relevant.

### Bước 6 — Đo MRR@3

~~~json
{
  "mean_reciprocal_rank": {
    "k": 3,
    "relevant_rating_threshold": 1
  }
}
~~~

Xem vị trí của document relevant đầu tiên trong mỗi query. Nếu document đầu tiên ở rank 2, RR là 0.5; nếu không có document relevant trong top 3, RR là 0.

### Bước 7 — Đo NDCG@3

~~~json
{
  "dcg": {
    "k": 3,
    "normalize": true,
    "unknown_doc_rating": 0
  }
}
~~~

NDCG dùng cả mức relevance 0–3, nên phân biệt việc xếp tài liệu "rất liên quan" lên đầu với tài liệu "ít liên quan" lên đầu.

### Bước 8 — Tạo ranking variant để so sánh

Giữ nguyên query set và qrels; chỉ thay cấu hình query, ví dụ boost title:

~~~http
POST /_rank_eval
{
  "requests": [
    {
      "id": "q-001",
      "request": {
        "query": {
          "multi_match": {
            "query": "spring data elasticsearch",
            "fields": ["title^5", "body"]
          }
        },
        "size": 3
      },
      "ratings": [
        { "_index": "articles-rank-lab", "_id": "a1", "rating": 3 },
        { "_index": "articles-rank-lab", "_id": "a2", "rating": 2 },
        { "_index": "articles-rank-lab", "_id": "a4", "rating": 1 },
        { "_index": "articles-rank-lab", "_id": "a3", "rating": 0 },
        { "_index": "articles-rank-lab", "_id": "a5", "rating": 0 }
      ]
    },
    {
      "id": "q-002",
      "request": {
        "query": {
          "multi_match": {
            "query": "lucene relevance scoring",
            "fields": ["title^5", "body"]
          }
        },
        "size": 3
      },
      "ratings": [
        { "_index": "articles-rank-lab", "_id": "a3", "rating": 3 },
        { "_index": "articles-rank-lab", "_id": "a2", "rating": 1 },
        { "_index": "articles-rank-lab", "_id": "a5", "rating": 1 },
        { "_index": "articles-rank-lab", "_id": "a1", "rating": 0 },
        { "_index": "articles-rank-lab", "_id": "a4", "rating": 0 }
      ]
    }
  ],
  "metric": {
    "dcg": {
      "k": 3,
      "normalize": true,
      "unknown_doc_rating": 0
    }
  }
}
~~~

Lưu kết quả dưới tên variant, ví dụ baseline_title_3 và title_boost_5. Chỉ thay đổi một yếu tố mỗi lần nếu mục tiêu là hiểu nguyên nhân cải thiện/giảm sút.

### Bước 9 — Dọn index lab

~~~http
DELETE /articles-rank-lab
~~~

Chỉ xóa index thử nghiệm do bạn tạo trong môi trường phát triển, sau khi xác nhận không còn dữ liệu cần giữ.

## 12. So sánh ranking có kiểm soát

### 12.1. Giữ cố định các yếu tố ngoài biến đang thử

Khi so sánh BM25 baseline với query mới:

- Dùng cùng query set và qrels version.
- Dùng cùng corpus snapshot hoặc xác định rõ khác biệt corpus.
- Giữ cutoff k và threshold nhất quán.
- Giữ cấu hình shard/replica và phiên bản Elasticsearch nếu có thể.
- Ghi lại mapping/analyzer, similarity, synonym và query JSON.
- Không đổi đồng thời analyzer, field boost, query structure và corpus rồi kết luận một thay đổi đơn lẻ là nguyên nhân.

### 12.2. Ví dụ các biến thể

| Variant | Thay đổi | Câu hỏi cần trả lời |
|---|---|---|
| baseline | multi_match title/body | Chất lượng hiện tại là bao nhiêu? |
| title boost | Tăng title^3 lên title^5 | Tên tài liệu có nên ưu tiên mạnh hơn? |
| phrase boost | Thêm match_phrase trong should | Exact phrase có cải thiện top results? |
| synonym | Thêm synonym search-time | Từ đồng nghĩa tăng recall hay tạo noise? |
| analyzer | Thay tokenizer/filter | Tokenization mới có cải thiện query tiếng Việt? |
| semantic | Thêm vector retrieval | Query ngữ nghĩa có tìm thêm tài liệu hữu ích? |
| hybrid | Kết hợp lexical và semantic | Có cải thiện NDCG/Recall mà không giảm precision quá mức? |

Với hybrid ranking, phải đánh giá cả cách hợp nhất thứ hạng/score (ví dụ reciprocal rank fusion hoặc cách kết hợp được chọn) trên cùng qrels. Không so trực tiếp raw BM25 score với vector similarity như thể chúng cùng thang đo.

### 12.3. Đọc thay đổi theo từng query

Giả sử kết quả:

| Query group | Baseline NDCG@10 | Variant NDCG@10 | Thay đổi |
|---|---:|---:|---:|
| Java/Spring | 0.72 | 0.81 | +0.09 |
| Vietnamese no-diacritics | 0.68 | 0.61 | -0.07 |
| Troubleshooting | 0.75 | 0.76 | +0.01 |
| Long-tail | 0.55 | 0.58 | +0.03 |

Các số trên là dữ liệu minh họa. Tổng điểm tăng không có nghĩa mọi nhóm đều tốt hơn. Nếu truy vấn tiếng Việt không dấu là yêu cầu quan trọng, cần điều tra mức giảm đó trước khi phát hành.

### 12.4. Dùng paired comparison

Hai ranking được đánh giá trên cùng query set nên có thể so chênh lệch metric theo từng query:

\[
\Delta_q = Metric_{variant}(q) - Metric_{baseline}(q)
\]

Phân tích phân phối delta giúp nhận ra:

- Variant cải thiện bao nhiêu query.
- Variant làm giảm bao nhiêu query.
- Cải thiện tập trung ở nhóm nào.
- Có một số outlier kéo trung bình lên/xuống hay không.

Nếu cần ước lượng độ tin cậy thống kê, có thể dùng paired bootstrap trên query IDs hoặc phương pháp phù hợp với thiết kế thí nghiệm. Đừng coi chênh lệch 0.002 trên vài query là bằng chứng chắc chắn của cải thiện.

## 13. Offline evaluation và online evaluation

### Offline

Ưu điểm:

- Có thể tái lập trên query set/qrels cố định.
- So sánh nhanh nhiều phương án query/ranking.
- Không ảnh hưởng trực tiếp người dùng.
- Dễ tìm regression theo query.

Giới hạn:

- Qrels có thể chưa đầy đủ hoặc lỗi thời.
- Bộ truy vấn không bao phủ toàn bộ nhu cầu thực.
- Người gán nhãn không thể mô phỏng mọi bối cảnh sử dụng.
- Metric không phản ánh đầy đủ click, conversion hoặc mức hài lòng.

### Online

Có thể chạy A/B test hoặc interleaving khi đủ điều kiện:

- Click-through rate (CTR).
- Long click / dwell time theo chính sách đo lường.
- Search reformulation rate.
- Zero-result rate.
- Task completion hoặc conversion.
- Tỷ lệ bỏ trang tìm kiếm.

Click không phải relevance label hoàn hảo: kết quả ở vị trí đầu thường nhận nhiều click hơn do position bias; snippet, giao diện và thương hiệu cũng ảnh hưởng. Cần thiết kế experiment, randomization, guardrail và privacy policy phù hợp.

Offline và online bổ trợ nhau:

~~~mermaid
flowchart LR
    A["Query set + qrels"] --> B["Offline metrics"]
    B --> C{"Đạt guardrails?"}
    C -- Không --> D["Phân tích lỗi và sửa"]
    D --> A
    C -- Có --> E["Canary / A-B test"]
    E --> F["Online behavior + SLO"]
    F --> G["Quyết định rollout"]
~~~

## 14. Tích hợp Java và Spring Data Elasticsearch

### 14.1. Lưu query set và qrels độc lập với index

Một mô hình Java có thể biểu diễn:

~~~java
// Mô hình dữ liệu minh họa do ứng dụng định nghĩa.
record SearchEvaluationQuery(
    String id,
    String text,
    String intent,
    List<RelevanceJudgment> judgments
) {}

record RelevanceJudgment(
    String index,
    String documentId,
    int rating
) {}
~~~

Không nên lưu judgments như field trong document production chỉ để tiện đánh giá. Qrels là artifact của quy trình evaluation, có version, quyền truy cập và lịch sử chỉnh sửa riêng.

### 14.2. Xây request cho Rank Evaluation API

Pseudocode:

~~~java
// PSEUDOCODE: cấu trúc minh họa, tên builder/API phụ thuộc Elasticsearch Java Client version.
RankEvalRequest request = buildRankEvalRequest(
    querySet,
    qrels,
    Metric.precisionAt(10, 1)
);

RankEvalResponse response = elasticsearchClient.rankEval(request);
saveMetricReport(
    querySet.version(),
    qrels.version(),
    "precision@10",
    response.metricScore(),
    response.details()
);
~~~

RankEvalRequest, Metric.precisionAt, RankEvalResponse và các phương thức trên là abstraction minh họa, không phải API class được đảm bảo có trong mọi version. Hãy kiểm tra generated Java API Client tương ứng với cluster; nếu cần có thể gọi REST endpoint /_rank_eval bằng HTTP client được quản lý.

### 14.3. Tách query builder khỏi metric runner

Một kiến trúc dễ kiểm soát:

1. Query repository lưu query set có version.
2. Judgment repository lưu qrels và rubric version.
3. Ranking variant builder tạo Search API request.
4. Evaluation runner gọi /_rank_eval cho từng metric.
5. Result store lưu per-query metrics, aggregate và failures.
6. Report generator tạo bảng so sánh, regression và phân khúc.

Không để metric runner tự sửa query set hoặc judgments trong khi đánh giá. Đầu vào của phép đo phải bất biến trong suốt một run.

### 14.4. CI regression test

Có thể chạy một tập nhỏ ổn định khi thay:

- Mapping hoặc analyzer.
- Synonym dictionary.
- Query template.
- Boost hoặc rescore.
- Elasticsearch/Lucene version.
- Vector model hoặc hybrid fusion configuration.

Ví dụ chính sách:

- NDCG@10 tổng không giảm quá ngưỡng đã thống nhất.
- Recall@20 không giảm đáng kể ở nhóm troubleshooting.
- Precision@5 không giảm ở truy vấn điều hướng.
- Không có nhóm ngôn ngữ quan trọng bị regression nghiêm trọng.
- Search latency và resource usage không vượt SLO.

Ngưỡng cần dựa trên baseline và độ biến động của tập đánh giá, không copy một con số chung cho mọi sản phẩm.

## 15. Các lỗi và ngộ nhận thường gặp

| Ngộ nhận / lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ so sánh _score | Điểm không cùng thang đo giữa query/index/corpus | Dùng judgments và ranking metrics |
| Query set chỉ có head queries | Bỏ qua long-tail và intent quan trọng | Lấy mẫu phân tầng theo intent/tần suất/ngôn ngữ |
| Chỉ gán nhãn top hits của baseline | Qrels thiên lệch về hệ thống cũ | Candidate pooling từ nhiều ranking |
| Unjudged được coi luôn là irrelevant | Phạt hệ thống tìm ra tài liệu mới | Tách unjudged khỏi explicit non-relevant, mở rộng qrels |
| Precision cao được xem là đủ | Có thể bỏ sót nhiều tài liệu liên quan | Theo dõi Recall@k |
| MRR cao được xem là ranking hoàn hảo | Chỉ đo relevant hit đầu tiên | Xem thêm NDCG/Precision/Recall |
| NDCG không ghi rõ gain/threshold | Không thể so sánh kết quả giữa nhóm | Lưu metric config và rubric |
| Qrels thay đổi giữa hai lần thử | So sánh không công bằng | Version hóa query set và judgments |
| Chỉ báo cáo metric tổng | Che giấu regression theo nhóm | Báo cáo per-query và segment |
| Điều chỉnh trên test set liên tục | Overfit bộ đánh giá | Tách dev/validation/test |
| Click được coi là nhãn relevance tuyệt đối | Position bias và presentation bias | Human judgments, debiasing và A/B test |
| Thay nhiều yếu tố cùng lúc | Không biết nguyên nhân cải thiện | Controlled experiments, thay từng yếu tố |
| Task rank_eval lỗi bị bỏ qua | Metric tổng thiếu query | Kiểm tra failures và coverage |
| Corpus thay đổi trong lúc so sánh | Thứ tự và judgments không còn tương ứng | Cố định snapshot hoặc ghi rõ corpus version |

## 16. Checklist trước khi công bố kết quả evaluation

- [ ] Query set đại diện cho intent, tần suất và ngôn ngữ thực tế.
- [ ] Qrels có rubric và thang relevance được định nghĩa.
- [ ] Unjudged được phân biệt với explicit non-relevant.
- [ ] Candidate pool bao gồm nhiều phương án retrieval.
- [ ] Có kiểm tra bất đồng giữa người gán nhãn.
- [ ] Có version cho corpus, query set, qrels và mapping.
- [ ] Metric, cutoff k và relevance threshold được ghi rõ.
- [ ] Báo cáo macro/per-query và segment, không chỉ một điểm tổng.
- [ ] Baseline và variant dùng cùng tập query/judgments.
- [ ] Đã đọc failures trong Rank Evaluation API response.
- [ ] Đã đánh giá latency/resource bên cạnh relevance metrics.
- [ ] Có test set chưa dùng để tinh chỉnh.
- [ ] Có kế hoạch online experiment nếu thay đổi ảnh hưởng lớn tới người dùng.

## 17. Câu hỏi tự kiểm tra

1. Query set khác qrels như thế nào?
2. Vì sao một query cần judgments cho cả document relevant và non-relevant?
3. Precision@k và Recall@k khác nhau ở mẫu số nào?
4. Nếu document relevant đầu tiên nằm ở rank 4, RR là bao nhiêu?
5. MRR có phản ánh các document relevant ở vị trí thứ hai trở đi không?
6. Vì sao NDCG phù hợp với relevance nhiều cấp?
7. DCG, IDCG và NDCG có quan hệ thế nào?
8. Tại sao NDCG cần xác định gain function và cách xử lý query không có relevant documents?
9. Unjudged document khác explicit rating 0 như thế nào?
10. Macro average và micro aggregation tạo trọng số cho query khác nhau ra sao?
11. Khi nào MRR phù hợp hơn NDCG? Khi nào NDCG phù hợp hơn MRR?
12. Elasticsearch _rank_eval cần những thành phần nào để tính metric?
13. relevant_rating_threshold ảnh hưởng Precision, Recall và MRR thế nào?
14. dcg.normalize=true có ý nghĩa gì?
15. Vì sao không nên thay analyzer, boosts và corpus cùng lúc trong một phép so sánh?
16. Click data có thể bị position bias như thế nào?
17. Tại sao phải lưu per-query metrics thay vì chỉ giữ metric tổng?
18. Làm thế nào để tránh overfit query set khi tinh chỉnh ranking?

### Bài tập tình huống

Một nền tảng kiến thức có 2 triệu tài liệu và 4 nhóm truy vấn: tìm tài liệu API, troubleshooting, tìm hiểu khái niệm và truy vấn tiếng Việt không dấu. Nhóm kỹ thuật muốn tăng NDCG@10; nhóm sản phẩm yêu cầu không giảm Recall@20 ở troubleshooting và giữ MRR@5 cho truy vấn điều hướng. Họ đang so sánh BM25 baseline, BM25 có title boost và hybrid lexical/vector.

Hãy lập kế hoạch đánh giá:

1. Xây query set phân tầng theo bốn nhóm và tần suất.
2. Định nghĩa rubric relevance 0–3 và quy trình gán nhãn mù.
3. Tạo qrels từ candidate pool của cả ba phương án.
4. Chọn Precision@10, Recall@20, MRR@5 và NDCG@10 với ngưỡng/gain rõ ràng.
5. Dùng _rank_eval để đo từng variant trên cùng query set/qrels.
6. Báo cáo macro, per-query và segment metrics.
7. Phân tích những query bị giảm, đặc biệt tiếng Việt không dấu và troubleshooting.
8. Đánh giá latency, resource và online A/B guardrails.
9. Đặt tiêu chí rollout và rollback dựa trên cả relevance lẫn SLO.

Giải thích vì sao không thể chọn hybrid chỉ vì một metric tổng tăng, nếu nhóm troubleshooting hoặc điều hướng giảm dưới ngưỡng chấp nhận.

## 18. Tài liệu tham khảo

- [Rank evaluation API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-rank-eval) — gửi search requests và relevance ratings để đánh giá ranking.
- [Relevance tuning](https://www.elastic.co/docs/solutions/search/relevance) — các hướng điều chỉnh relevance và ranking.
- [Query and filter context](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-filter-context) — phân biệt scoring và filter.
- [Explain API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-explain) — điều tra score của document.
- [Search profile](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-profile) — phân tích chi phí query.

**Tiêu chí hoàn thành:** Người học xây được query set và qrels có rubric/version; tính và giải thích được Precision@k, Recall@k, MRR@k và NDCG@k; chạy _rank_eval trên nhiều truy vấn; so sánh baseline và ranking variant bằng cùng judgments; phân tích được kết quả theo từng query/segment; và trình bày giới hạn của offline metrics trước khi quyết định rollout.
