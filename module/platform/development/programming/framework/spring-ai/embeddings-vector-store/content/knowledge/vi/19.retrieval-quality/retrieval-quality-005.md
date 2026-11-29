# Hiệu chỉnh topK và ngưỡng tương đồng bằng dữ liệu đánh giá

Một truy vấn vector thường trả về danh sách document được xếp theo mức tương đồng. Hai tham số ảnh hưởng trực tiếp tới danh sách này là `topK` — số kết quả tối đa cần lấy — và `similarityThreshold` — ngưỡng điểm tương đồng tối thiểu để giữ kết quả. Chọn `topK` quá nhỏ có thể bỏ sót bằng chứng; chọn quá lớn đưa nhiều đoạn nhiễu vào context và tăng chi phí token. Đặt threshold quá thấp giữ cả kết quả không liên quan; đặt quá cao khiến truy xuất thiếu hoặc trả danh sách rỗng.

Với **SPRING_AI_EMBEDDINGS_VECTOR_STORE**, không nên chọn hai tham số này chỉ bằng cảm giác hoặc sao chép một con số phổ biến. Cần có tập truy vấn đại diện, nhãn liên quan (relevance judgments), metric đánh giá và thử nghiệm nhiều cấu hình. Sau đó chọn cấu hình cân bằng độ bao phủ, độ chính xác, thứ hạng, độ trễ và ngân sách context theo mục tiêu của ứng dụng.

## 1. Vai trò của topK và similarity threshold

`topK` xác định số document tối đa mà vector store được yêu cầu trả về cho một truy vấn. Nếu `topK = 5`, hệ thống chỉ xét tối đa năm kết quả đầu tiên theo thứ hạng similarity. Kết quả thực tế có thể ít hơn do filter metadata, threshold hoặc collection không có đủ point phù hợp.

`similarityThreshold` là ngưỡng điểm similarity tối thiểu. Trong Spring AI 2.1.x, `SearchRequest.Builder.similarityThreshold(double)` nhận giá trị từ `0.0` đến `1.0`; chỉ document có score bằng hoặc lớn hơn ngưỡng mới được giữ. `0.0` tắt lọc theo threshold và chấp nhận mọi score; `1.0` yêu cầu exact match theo semantics của score. `SearchRequest` mặc định dùng `topK = 4` và threshold `0.0`.

Hai tham số giải quyết hai vấn đề khác nhau:

| Tham số | Câu hỏi | Tác động |
|---|---|---|
| `topK` | Cần xem xét bao nhiêu kết quả đứng đầu? | Điều khiển độ rộng danh sách ứng viên và số context có thể nhận |
| `similarityThreshold` | Kết quả có đủ gần để chấp nhận không? | Loại document có score thấp hơn ngưỡng |

`topK` không có nghĩa mọi kết quả đều liên quan. `similarityThreshold` cũng không thể tìm lại tài liệu phù hợp nằm ngoài topK. Vì vậy phải hiệu chỉnh hai tham số cùng nhau trên cùng tập đánh giá.

## 2. Hiểu score trước khi đặt ngưỡng

Spring AI biểu diễn mức liên quan của document qua `Document.getScore()`, trả về `Double` có thể null nếu store không cung cấp score. Với các implementation chuẩn hóa score, giá trị lớn hơn biểu thị document gần truy vấn hơn. Ví dụ PgVector trong Spring AI 2.1 chuyển distance thành score theo công thức `1.0 - distance`.

Không nên coi score là xác suất tài liệu đúng hoặc xác suất câu trả lời đúng. Score phụ thuộc embedding model, distance metric, cách backend chuẩn hóa và implementation của vector store. Một score `0.78` ở một backend/model không nhất thiết tương đương `0.78` ở backend/model khác. Sau khi đổi embedding model, dimensions, distance metric hoặc vector store, cần đánh giá lại threshold.

Trong Spring AI 2.1.x, threshold của `SearchRequest` được áp dụng như bước hậu xử lý ở phía client theo API documentation. Nghĩa là store lấy danh sách ứng viên theo `topK`, sau đó threshold loại những kết quả không đạt. Nếu `topK = 5` và chỉ hai document đạt threshold, request trả hai kết quả; không tự động truy vấn thêm để lấp đầy năm vị trí. Threshold cũng không thay thế metadata filter được thực thi ở backend.

## 3. Xây dựng tập dữ liệu đánh giá

Một tập đánh giá (evaluation set) gồm các truy vấn đại diện cho cách người dùng thực sự tìm kiếm và các nhãn cho biết document nào liên quan tới từng truy vấn. Tập này thường được gọi là *golden set* hoặc *test collection*.

Mỗi truy vấn cần có:

- Nội dung query nguyên bản, không sửa để phù hợp với retriever.
- Ngữ cảnh nghiệp vụ cần thiết như tenant, quyền truy cập hoặc filter metadata.
- Danh sách document/chunk có liên quan.
- Mức độ liên quan của từng document nếu dùng graded relevance.
- Nhóm truy vấn để phân tích riêng, ví dụ FAQ, quy trình, chính sách, câu hỏi nhiều bước hoặc câu hỏi không có đáp án trong corpus.

Ví dụ cấu trúc dữ liệu đánh giá dạng JSONL:

```json
{"queryId":"q-001","query":"Nhân viên cần gửi yêu cầu nghỉ phép trước bao lâu?","tenantId":"acme","relevant":{"leave-policy-chunk-03":3,"leave-faq-chunk-02":2,"manager-guide-chunk-11":1}}
{"queryId":"q-002","query":"Ai phê duyệt yêu cầu truy cập dữ liệu khách hàng?","tenantId":"acme","relevant":{"data-access-policy-07":3,"security-roles-04":2}}
{"queryId":"q-003","query":"Công ty có hỗ trợ thuê du thuyền cá nhân không?","tenantId":"acme","relevant":{}}
```

Có thể dùng mức liên quan 0–3:

| Nhãn | Ý nghĩa |
|---:|---|
| 0 | Không liên quan hoặc sai nội dung |
| 1 | Có liên quan một phần, cung cấp bối cảnh phụ |
| 2 | Liên quan rõ, hỗ trợ trả lời một phần |
| 3 | Rất liên quan, trực tiếp chứa bằng chứng cần thiết |

Query thứ ba là ví dụ *no-answer query*: corpus hiện không có bằng chứng phù hợp. Loại query này rất quan trọng khi hiệu chỉnh threshold vì retriever phải có khả năng trả ít hoặc không trả kết quả thay vì luôn chọn một document gần nhất dù nó không liên quan.

## 4. Chọn query đại diện và tránh leakage

Tập đánh giá nên phản ánh độ đa dạng của workload production:

- Câu hỏi ngắn, dài, dùng từ đồng nghĩa, viết tắt hoặc có lỗi chính tả.
- Câu hỏi yêu cầu một fact và câu hỏi cần tổng hợp nhiều đoạn.
- Câu hỏi về tài liệu mới, cũ, đã hết hiệu lực hoặc nhiều phiên bản.
- Query có metadata filter như tenant, loại tài liệu, trạng thái hoặc thời gian.
- Query có rất ít bằng chứng và query có nhiều bằng chứng liên quan.
- Query không có đáp án trong corpus.

Không chỉ lấy những truy vấn mà hệ thống hiện tại trả lời tốt. Nếu chỉ đánh giá trên các query dễ, metric sẽ cao nhưng không phản ánh trường hợp khó. Có thể lấy query từ log đã ẩn danh, câu hỏi hỗ trợ, test nghiệp vụ và câu hỏi do chuyên gia tạo.

Chia dữ liệu thành các phần:

| Phần | Mục đích | Cách sử dụng |
|---|---|---|
| Development/tuning | Thử nhiều cấu hình `topK` và threshold | Dùng để tìm vùng tham số tốt |
| Validation | Chọn cấu hình cuối và kiểm tra ổn định | Không dùng để liên tục sửa theo từng query |
| Test holdout | Ước lượng hiệu năng cuối | Chỉ mở sau khi đã khóa cấu hình |

Nếu query hoặc document của cùng một tình huống xuất hiện ở cả tuning và test, kết quả có thể bị lạc quan. Khi có thể, chia theo thời gian, nhóm tài liệu hoặc nhóm nghiệp vụ để giảm rò rỉ thông tin.

## 5. Tạo relevance judgments đáng tin cậy

Relevance judgment (qrels) là nhãn chuẩn dùng để so sánh kết quả retrieval với điều người dùng thực sự cần. Nhãn nên được xác định bởi người hiểu nghiệp vụ và dựa trên nội dung tài liệu, không dựa vào score của retriever đang được đánh giá.

Quy trình gợi ý:

1. Xác định một tập query độc lập.
2. Thu thập candidate documents từ nhiều nguồn: lexical search, vector search với topK rộng, tài liệu do chuyên gia chỉ định và kết quả hiện hành.
3. Ẩn thông tin về thứ hạng/score của hệ thống đang đánh giá khi người gán nhãn xem nội dung.
4. Gán mức liên quan theo rubric thống nhất.
5. Cho hai người đánh giá độc lập một phần dữ liệu và phân xử các trường hợp bất đồng.
6. Lưu version của qrels cùng corpus snapshot và quy tắc gán nhãn.

Nếu qrels bỏ sót tài liệu liên quan, Recall@k bị đánh giá thấp hoặc thứ hạng bị đánh giá sai. Do đó, khi một cấu hình mới tìm ra tài liệu liên quan chưa có trong qrels, cần xem xét cập nhật nhãn qua quy trình review độc lập, không tự động coi kết quả mới là đúng.

## 6. Các metric cần dùng

Không có một metric duy nhất mô tả toàn bộ chất lượng retrieval. Nên kết hợp metric về độ chính xác, độ bao phủ và thứ hạng.

### Precision@k

Precision@k đo tỷ lệ kết quả liên quan trong k vị trí đầu:

\[
Precision@k = \frac{|R_k \cap Rel|}{k}
\]

Trong đó `R_k` là tập kết quả top-k, `Rel` là tập document được gán nhãn liên quan. Precision cao nghĩa là danh sách có ít kết quả nhiễu. Với phép đo cố định k, nếu threshold khiến chỉ trả hai kết quả trong khi k = 5, ba vị trí còn thiếu được tính là không có kết quả liên quan; cần giữ cùng một quy ước khi so sánh các cấu hình.

### Recall@k

Recall@k đo tỷ lệ tài liệu liên quan đã tìm thấy trong top-k:

\[
Recall@k = \frac{|R_k \cap Rel|}{|Rel|}
\]

Recall cao nghĩa là retriever bỏ sót ít bằng chứng đã biết. Metric này quan trọng khi câu trả lời cần nhiều nguồn hoặc nhiều đoạn để đầy đủ.

### HitRate@k

HitRate@k đo tỷ lệ query có ít nhất một kết quả liên quan trong top-k:

\[
HitRate@k = \frac{1}{|Q|}\sum_{q \in Q} \mathbb{1}[R_{q,k} \cap Rel_q \neq \emptyset]
\]

Metric này hữu ích khi chỉ cần biết mỗi câu hỏi có tìm được ít nhất một bằng chứng hay không.

### Mean Reciprocal Rank (MRR)

MRR đánh giá vị trí của kết quả liên quan đầu tiên:

\[
MRR = \frac{1}{|Q|}\sum_{q \in Q}\frac{1}{rank_q}
\]

`rank_q` là vị trí của document liên quan đầu tiên; nếu không tìm thấy kết quả liên quan, reciprocal rank của query đó bằng 0. MRR cao nghĩa là người dùng thường thấy một kết quả hữu ích sớm.

Với query không có tài liệu liên quan (`|Rel| = 0`), Recall@k không xác định vì mẫu số bằng 0. MRR thường được quy ước bằng 0 khi không có kết quả liên quan, nhưng nhóm no-answer vẫn cần được báo cáo riêng vì mục tiêu ở đây là từ chối đúng, không phải tìm thấy một tài liệu. Không gán Recall = 1 hoặc loại query này âm thầm. Hãy đo riêng false-positive rate, tỷ lệ trả rỗng đúng và tỷ lệ hệ thống abstain trên nhóm no-answer.

### nDCG@k

nDCG@k đánh giá thứ hạng khi mỗi document có mức liên quan khác nhau. Một document rất hữu ích ở vị trí đầu được thưởng nhiều hơn một document chỉ liên quan một phần hoặc nằm ở cuối danh sách.

\[
DCG@k = \sum_{i=1}^{k}\frac{2^{rel_i}-1}{\log_2(i+1)}
\]

\[
nDCG@k = \frac{DCG@k}{IDCG@k}
\]

`rel_i` là nhãn liên quan của kết quả tại vị trí i; `IDCG@k` là DCG lý tưởng khi sắp xếp các tài liệu theo nhãn tốt nhất. nDCG nằm trong khoảng 0 đến 1; càng gần 1, thứ hạng càng gần lý tưởng.

## 7. Tính metric bằng một ví dụ

Giả sử query có bốn document liên quan, với mức liên quan:

| Document | Relevance |
|---|---:|
| `doc-A` | 3 |
| `doc-B` | 2 |
| `doc-C` | 1 |
| `doc-D` | 1 |

Retriever trả về top-5 theo thứ tự:

| Rank | Document | Relevance |
|---:|---|---:|
| 1 | `doc-X` | 0 |
| 2 | `doc-A` | 3 |
| 3 | `doc-Y` | 0 |
| 4 | `doc-B` | 2 |
| 5 | `doc-Z` | 0 |

Kết quả:

- `Precision@5 = 2/5 = 0.40`.
- `Recall@5 = 2/4 = 0.50`.
- `HitRate@5 = 1` vì có ít nhất một tài liệu liên quan.
- `MRR = 1/2 = 0.50` vì tài liệu liên quan đầu tiên ở rank 2.
- `DCG@5 = 7/log2(3) + 3/log2(5) ≈ 5.71`; `IDCG@5 = 7 + 3/log2(3) + 1/log2(4) + 1/log2(5) ≈ 9.82`, do đó `nDCG@5 ≈ 0.58`.

Ví dụ cho thấy một truy vấn có thể có HitRate tốt nhưng Precision và Recall vẫn thấp. Chỉ báo cáo “có tìm thấy kết quả” là chưa đủ để đánh giá chất lượng danh sách.

## 8. Tìm vùng topK phù hợp

`topK` quá thấp có thể cắt mất tài liệu liên quan trước khi threshold được áp dụng. `topK` quá cao tăng số candidate cần xử lý, số token đưa vào prompt và khả năng context chứa đoạn trùng lặp hoặc nhiễu.

Hãy thử một dải giá trị phù hợp với context budget và workload, ví dụ:

```text
topK ∈ {2, 3, 5, 8, 10, 15, 20}
```

Đây là dải thử nghiệm minh họa, không phải giá trị khuyến nghị cố định. Với mỗi giá trị, đo ít nhất:

- Recall@k và HitRate@k để biết độ bao phủ.
- Precision@k và nDCG@k để biết chất lượng và thứ hạng.
- Số document thực tế trả về sau threshold.
- Tổng token của context và độ trễ retrieval.
- Tỷ lệ query trả rỗng hoặc chỉ có kết quả không liên quan.

Nếu dùng reranker, `topK` của vector search thường là candidate pool đầu vào cho reranker. Khi đó cần phân biệt `candidateK` với `finalK`: lấy đủ candidate để reranker có cơ hội tìm bằng chứng tốt, sau đó chỉ đưa một số nhỏ kết quả đã xếp hạng lại vào prompt. Đừng đánh giá `candidateK` như số document cuối cùng gửi cho LLM.

## 9. Hiệu chỉnh similarity threshold

Threshold tạo một cổng chấp nhận kết quả. Tăng threshold thường giảm số document trả về và có thể tăng Precision; đồng thời Recall có thể giảm nếu loại nhầm các đoạn có score vừa phải nhưng vẫn hữu ích.

Thử một dải threshold trên tập tuning, ví dụ:

```text
threshold ∈ {0.00, 0.50, 0.55, 0.60, 0.65, 0.70, 0.75, 0.80, 0.85, 0.90}
```

Không coi `0.70` hoặc `0.80` là ngưỡng phổ quát. Ngưỡng tốt phụ thuộc model embedding, metric, corpus, chất lượng chunk, ngôn ngữ, loại query, filter và cách backend chuẩn hóa score.

Với mỗi threshold:

1. Chạy retrieval cùng corpus snapshot, query set và topK.
2. Lưu ID, thứ hạng và score của từng document.
3. Áp dụng threshold theo cùng semantics với production.
4. Tính Precision@k, Recall@k, MRR, nDCG@k, HitRate@k và tỷ lệ kết quả rỗng.
5. Phân tích riêng query có đáp án và no-answer query.
6. Đối chiếu latency và context token budget.

Nếu threshold được áp dụng ở client sau khi lấy topK, cần đo số kết quả còn lại sau bước lọc. Một threshold làm Precision tăng nhưng khiến phần lớn query chỉ còn 0–1 document có thể không phù hợp với RAG cần nhiều bằng chứng.

## 10. Chọn threshold theo mục tiêu nghiệp vụ

Không nên tối ưu threshold bằng cách tối đa hóa một metric duy nhất nếu metric đó không đại diện cho chi phí sai lầm trong ứng dụng.

| Mục tiêu | Metric ưu tiên | Cách chọn tham số |
|---|---|---|
| Không bỏ sót bằng chứng quan trọng | Recall@k, HitRate@k | Chọn K đủ rộng; tránh threshold quá cao |
| Kết quả ngắn, ít nhiễu | Precision@k, nDCG@k | Tăng threshold có kiểm soát; xem xét reranker |
| Kết quả hữu ích xuất hiện sớm | MRR, nDCG@k | Cải thiện thứ hạng và chọn K phù hợp |
| Câu hỏi có thể không có đáp án | No-answer false-positive rate, precision | Hiệu chỉnh threshold và cơ chế abstain |
| Context có ngân sách token thấp | Recall@k trên finalK, token/query | Chọn candidateK và finalK riêng, loại chunk dư thừa |
| Tìm kiếm đa tenant hoặc nhiều loại tài liệu | Metric theo từng filter slice | Hiệu chỉnh trên từng nhóm, bảo đảm filter đúng |

Trong hệ thống RAG, thường ưu tiên recall ở candidate retrieval để không bỏ lỡ bằng chứng, sau đó dùng reranking, deduplication và context selection để giữ precision ở danh sách cuối. Tuy nhiên, nếu tài liệu nhạy cảm hoặc việc đưa nội dung sai vào context có hậu quả lớn, cần ưu tiên precision và kiểm soát no-answer chặt hơn.

## 11. Đánh giá no-answer và khả năng từ chối

Vector search luôn có thể tìm ra một vector gần nhất ngay cả khi corpus không chứa câu trả lời. Do đó, “có kết quả” không đồng nghĩa “có bằng chứng”.

Tập đánh giá nên chứa query mà corpus không có đáp án. Với nhóm này, đo:

- Tỷ lệ trả ít nhất một document không liên quan.
- Tỷ lệ threshold loại toàn bộ kết quả.
- Tỷ lệ hệ thống vẫn sinh câu trả lời khi không có bằng chứng.
- Tỷ lệ từ chối đúng hoặc chuyển sang yêu cầu làm rõ.

Có thể định nghĩa `NoAnswerFalsePositiveRate` là số query no-answer trả về ít nhất một document vượt threshold chia cho tổng số query no-answer. `CorrectAbstentionRate` là số query no-answer trả về danh sách rỗng và hệ thống không sinh câu trả lời thiếu căn cứ chia cho tổng số query no-answer. Hãy cố định định nghĩa này trong báo cáo để các lần benchmark dùng cùng quy ước.

Threshold có thể hỗ trợ quyết định abstain, nhưng không phải cơ chế phân quyền hoặc kiểm tra sự thật. Ứng dụng cần định nghĩa rõ khi nào trả “không tìm thấy tài liệu đủ liên quan”, khi nào yêu cầu người dùng làm rõ và khi nào chuyển sang nguồn dữ liệu khác.

## 12. Lưu ý với metadata filter

Kết quả retrieval cần được đánh giá trong điều kiện filter giống production. Ví dụ query của tenant `acme` phải chỉ tìm trong tài liệu mà tenant đó được phép đọc. Nếu đánh giá trên corpus không filter, metric có thể cao nhưng hệ thống production lại thiếu kết quả sau khi áp dụng ACL/tenant filter.

Nên báo cáo metric theo từng slice:

- Tenant hoặc nhóm quyền.
- Document type và trạng thái hiệu lực.
- Query ngắn/dài, tiếng Việt/đa ngôn ngữ.
- Nguồn mới/cũ và chunk ngắn/dài.
- Query có một bằng chứng, nhiều bằng chứng và no-answer.

Filter sai hoặc quá chặt có thể làm Recall thấp dù embedding model tốt. Vì vậy, tách lỗi metadata/filter khỏi lỗi ranking vector trong phân tích.

## 13. Dùng SearchRequest trong Spring AI

Spring AI cung cấp `SearchRequest` để điều khiển `topK`, `similarityThreshold` và metadata filter. Ví dụ:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;
import org.springframework.stereotype.Service;

@Service
public class EvaluatedRetrievalService {

    private final VectorStore vectorStore;

    public EvaluatedRetrievalService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public List<Document> retrieve(
            String query,
            int topK,
            double threshold,
            String tenantId) {

        FilterExpressionBuilder b = new FilterExpressionBuilder();
        Filter.Expression tenantFilter = b.eq("tenantId", tenantId).build();

        SearchRequest request = SearchRequest.builder()
            .query(query)
            .topK(topK)
            .similarityThreshold(threshold)
            .filterExpression(tenantFilter)
            .build();

        return vectorStore.similaritySearch(request);
    }
}
```

Ví dụ trên minh họa các tham số truy xuất. Trong production, giá trị tenant phải được lấy từ principal đã xác thực; `FilterExpressionBuilder` giúp tạo biểu thức có kiểu thay vì nối trực tiếp input chưa tin cậy vào chuỗi filter.

`SearchRequest` hiện có `DEFAULT_TOP_K = 4`, `SIMILARITY_THRESHOLD_ACCEPT_ALL = 0.0` và builder `similarityThresholdAll()` để tắt threshold. Hãy đặt giá trị tường minh trong benchmark để kết quả có thể tái lập, không phụ thuộc default có thể thay đổi giữa phiên bản.

## 14. Thu thập score và kết quả để đánh giá

`Document.getScore()` trả về score liên quan nếu vector store cung cấp. Giá trị có thể null; không ép null thành 0 mà không ghi nhận vì điều đó làm sai metric và phân tích score distribution.

```java
List<Document> documents = vectorStore.similaritySearch(request);

for (int rank = 0; rank < documents.size(); rank++) {
    Document document = documents.get(rank);
    Double score = document.getScore();

    System.out.printf(
        "rank=%d id=%s score=%s%n",
        rank + 1,
        document.getId(),
        score == null ? "unavailable" : score
    );
}
```

Log benchmark nên lưu `queryId`, `corpusVersion`, `embeddingModel`, `vectorStore`, metric, `topK`, threshold, filter version, document IDs, rank, score, latency và token count. Không cần lưu toàn bộ nội dung nhạy cảm của document; dùng ID và snapshot tham chiếu để người đánh giá có thể mở đúng bằng chứng khi được phép.

## 15. Phân biệt retrieval quality và answer quality

Retrieval metric đo xem bằng chứng đúng có được tìm thấy và xếp hạng tốt hay không. Chúng không trực tiếp đo câu trả lời của LLM có đúng hay được trích dẫn chính xác hay không.

Nên đánh giá theo hai tầng:

| Tầng | Câu hỏi | Ví dụ metric |
|---|---|---|
| Retrieval | Có tìm đúng chunk và đưa nó lên thứ hạng phù hợp không? | Recall@k, Precision@k, MRR, nDCG@k |
| Generation | Câu trả lời có được hỗ trợ bởi context và trả đúng câu hỏi không? | Faithfulness, answer relevance, citation correctness, task success |

Nếu retrieval tốt nhưng answer sai, cần xem prompt, context formatting, context truncation và generation model. Nếu answer sai vì thiếu bằng chứng, cần xem retrieval trước. Không dùng điểm đánh giá answer để thay thế metric retrieval.

## 16. Reranking và final context selection

Khi vector search có Recall@k tốt nhưng nDCG hoặc Precision chưa đạt, có thể thêm reranker. Vector search lấy candidate pool rộng; reranker đọc query cùng từng candidate và xếp hạng lại theo mức liên quan chi tiết hơn.

Một pipeline minh họa:

```mermaid
flowchart TD
    A[Query] --> B[Vector search: candidateK]
    B --> C[Metadata/ACL filter]
    C --> D[Reranker]
    D --> E[Deduplicate và chọn finalK]
    E --> F[Context token budget]
    F --> G[LLM generation]
    G --> H[Answer + citations]
```

Đánh giá riêng từng stage:

- Candidate retrieval: Recall@candidateK.
- Reranker: nDCG@finalK, MRR và Precision@finalK.
- Context selection: số token, độ trùng lặp, coverage của các bằng chứng.
- Generation: faithfulness và citation correctness.

Nếu candidateK quá nhỏ, reranker không thể khôi phục tài liệu chưa được lấy ra. Nếu finalK quá lớn, context có thể bị nhiễu hoặc bị cắt theo token budget.

## 17. Quy trình benchmark và hiệu chỉnh

Một quy trình có thể lặp lại:

1. Chốt corpus snapshot, parser/chunker version, embedding model và vector index configuration.
2. Chọn evaluation queries đại diện, có cả no-answer và các nhóm filter.
3. Hoàn thiện qrels và rubric relevance.
4. Chạy baseline với threshold `0.0` và nhiều giá trị topK.
5. Tính Recall@k, Precision@k, HitRate@k, MRR và nDCG@k.
6. Quét threshold trên cùng topK và lưu số kết quả thực tế sau threshold.
7. Chọn một số cấu hình trên Pareto frontier giữa recall, precision, latency và token cost.
8. Kiểm tra cấu hình trên validation set và phân tích theo query slice.
9. Chạy test holdout một lần sau khi khóa cấu hình.
10. Đưa cấu hình vào staging, so sánh với baseline production và theo dõi query không có kết quả.
11. Lưu kết quả, qrels, tham số và phiên bản model để lần sau có thể tái lập.

Không chỉ chọn cấu hình có nDCG cao nhất nếu nó làm latency hoặc token cost vượt ngân sách. Dùng Pareto frontier để nhìn các lựa chọn không bị cấu hình khác vượt trội đồng thời trên mọi tiêu chí.

## 18. Ví dụ ma trận thử nghiệm

Giả sử đang thử ba giá trị topK và bốn threshold. Bảng kết quả có thể có dạng:

| topK | Threshold | Recall@k | Precision@k | nDCG@k | Empty rate | p95 latency |
|---:|---:|---:|---:|---:|---:|---:|
| 5 | 0.00 | 0.71 | 0.62 | 0.68 | 0.0% | 42 ms |
| 5 | 0.70 | 0.59 | 0.79 | 0.72 | 14.0% | 43 ms |
| 10 | 0.00 | 0.86 | 0.48 | 0.73 | 0.0% | 48 ms |
| 10 | 0.70 | 0.76 | 0.72 | 0.81 | 8.0% | 49 ms |
| 20 | 0.00 | 0.94 | 0.31 | 0.75 | 0.0% | 61 ms |
| 20 | 0.70 | 0.84 | 0.65 | 0.83 | 4.0% | 62 ms |

Các số liệu trong bảng là số minh họa để giải thích cách đọc, không phải benchmark của một provider hoặc vector store cụ thể. Cấu hình `topK=20`, threshold `0.70` có thể là lựa chọn tốt nếu ưu tiên recall và nDCG; nhưng cần xem token cost và số document thực tế đưa vào context trước khi quyết định.

## 19. Theo dõi sau khi triển khai

Sau khi chọn cấu hình, theo dõi metric theo thời gian để phát hiện drift:

- Tỷ lệ query có ít nhất một kết quả.
- Số document trả về trung bình và phân phối theo query.
- Score distribution của kết quả được chấp nhận và bị loại.
- Tỷ lệ query chạm topK tối đa.
- Latency p50/p95/p99 của vector search và reranker.
- Token count trung bình của context.
- Tỷ lệ người dùng mở/click nguồn, đánh giá hữu ích hoặc hỏi lại.
- Metric offline định kỳ trên golden set cố định.

Nếu score distribution thay đổi sau khi cập nhật embedding model, chunker, corpus hoặc index, threshold cũ có thể không còn phù hợp. Không tự động tăng threshold chỉ vì score trung bình giảm; cần chạy lại golden set để xác định thay đổi đến từ ranking, corpus, filter hay normalization.

## 20. Lỗi thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Chọn topK theo cảm tính | Bỏ sót bằng chứng hoặc đưa quá nhiều chunk vào prompt | Benchmark nhiều K với qrels |
| Dùng threshold chung cho mọi model/store | Score không cùng phân phối và semantics | Hiệu chỉnh lại theo từng model, metric và backend |
| Coi score là xác suất | Diễn giải sai độ tin cậy | Xem score là tín hiệu ranking, không phải probability |
| Threshold cao khi topK nhỏ | Danh sách trả về rỗng hoặc thiếu | Quét K và threshold cùng nhau |
| Chỉ đánh giá Precision | Bỏ sót tài liệu liên quan không được phát hiện | Báo cáo cả Recall và ranking metric |
| Chỉ đánh giá HitRate | Một kết quả nhiễu vẫn được tính là thành công | Kết hợp Precision, Recall, MRR, nDCG |
| Không có no-answer query | Retriever luôn trả kết quả gần nhất nhưng không có bằng chứng | Bổ sung query không có đáp án và đo false positives |
| Qrels thiếu tài liệu liên quan | Metric đánh giá sai cấu hình | Review độc lập và cập nhật qrels có version |
| Không đánh giá theo filter production | Metric offline cao nhưng production thiếu kết quả | Dùng đúng tenant/ACL/filter khi benchmark |
| Trộn retrieval metric với answer metric | Không xác định được tầng gây lỗi | Đo retrieval và generation riêng |

## 21. Checklist hiệu chỉnh

- [ ] Corpus snapshot và embedding model được cố định cho mỗi lần benchmark.
- [ ] Evaluation set có query đại diện, query khó và no-answer query.
- [ ] Qrels có rubric rõ ràng và được review độc lập.
- [ ] Đã đo Precision@k, Recall@k, HitRate@k, MRR và nDCG@k.
- [ ] Đã quét nhiều giá trị `topK`.
- [ ] Đã quét threshold và ghi nhận số kết quả còn lại sau lọc.
- [ ] Đã phân tích score distribution theo relevance label.
- [ ] Đã đánh giá riêng theo tenant, metadata filter và nhóm query.
- [ ] Đã tính latency, context token cost và empty-result rate.
- [ ] CandidateK và finalK được tách riêng nếu có reranker.
- [ ] Cấu hình được kiểm tra trên validation và holdout set.
- [ ] Golden set, qrels, tham số và kết quả được version hóa để regression test.

## 22. Kết luận

`topK` quyết định độ rộng danh sách kết quả; `similarityThreshold` quyết định score tối thiểu được chấp nhận. Cả hai cần được hiệu chỉnh bằng dữ liệu đánh giá có nhãn, với query đại diện và cả trường hợp không có đáp án. Precision@k và Recall@k đo chất lượng/độ bao phủ; MRR và nDCG@k đánh giá thứ hạng; HitRate@k cho biết query có tìm được ít nhất một bằng chứng hay không. Trong Spring AI, `SearchRequest` cung cấp hai tham số này cùng metadata filter, nhưng threshold là bước hậu xử lý và score không phải xác suất. Hãy benchmark nhiều tổ hợp K/threshold, phân tích theo nhóm query, cân bằng retrieval quality với latency và token budget, rồi khóa cấu hình trên tập holdout trước khi triển khai.

## Tài liệu tham khảo chính thức

- [Spring AI Vector Store API — SearchRequest, topK and similarity threshold](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/rag/vector-store/index.html)
- [Spring AI SearchRequest API 2.1.x](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/SearchRequest.html)
- [Spring AI SearchRequest.Builder API](https://docs.spring.io/spring-ai/docs/2.1.0-M1/api/org/springframework/ai/vectorstore/SearchRequest.Builder.html)
- [Spring AI Document API — getScore](https://docs.spring.io/spring-ai/docs/2.1.0-M1/api/org/springframework/ai/document/Document.html)
- [Microsoft Research — Fundamentals of Text Retrieval](https://www.microsoft.com/en-us/research/wp-content/uploads/2017/06/fntir2018-neuralir-mitra.pdf)
- [Microsoft Learn — Evaluate AI Search Retrieval Quality](https://learn.microsoft.com/en-us/azure/databricks/ai-search/retrieval-quality-eval)
