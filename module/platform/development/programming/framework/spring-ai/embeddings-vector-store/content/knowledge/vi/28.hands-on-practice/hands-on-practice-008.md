# Hoàn thiện báo cáo chất lượng, hiệu năng và quy trình vận hành

Trong module **Spring AI Embeddings & Vector Store**, một hệ thống tìm kiếm ngữ nghĩa chỉ sẵn sàng vận hành khi nhóm phát triển chứng minh được ba điều: kết quả truy xuất đáp ứng nhu cầu người dùng, hệ thống hoạt động trong giới hạn hiệu năng và chi phí, và đội vận hành có thể phát hiện, xử lý, khôi phục sự cố. Việc tạo embedding thành công hoặc truy vấn trả về một danh sách tài liệu chưa đủ để kết luận hệ thống hoạt động tốt.

Bài thực hành này hướng dẫn hoàn thiện một báo cáo vận hành cho pipeline gồm xử lý tài liệu, chunking, tạo embedding bằng `EmbeddingModel`, lưu trữ và truy vấn bằng `VectorStore`, có thể sử dụng PGvector làm backend. Báo cáo kết hợp đánh giá chất lượng truy xuất, đo hiệu năng, theo dõi chi phí, kiểm tra dữ liệu và runbook xử lý sự cố. Kết quả cuối cùng là một bộ bằng chứng để quyết định tiếp tục triển khai, tối ưu hoặc quay lại phiên bản index/model trước đó.

## 1. Mục tiêu và sản phẩm cần bàn giao

Giả sử nhóm đang vận hành một ứng dụng hỏi đáp tài liệu nội bộ. Người dùng đặt câu hỏi bằng ngôn ngữ tự nhiên; ứng dụng tạo embedding cho câu hỏi, tìm các chunk gần nghĩa trong vector store, lọc theo tenant và trạng thái tài liệu, rồi chuyển các đoạn phù hợp sang bước tạo câu trả lời.

Sau khi hoàn thành bài thực hành, nhóm cần có bốn sản phẩm:

1. **Báo cáo chất lượng truy xuất**: tập truy vấn đánh giá, nhãn liên quan, Recall@k, Precision@k, MRR hoặc nDCG, phân tích lỗi và đề xuất cải thiện.
2. **Báo cáo hiệu năng và chi phí**: latency p50/p95/p99, throughput, tỷ lệ lỗi, token, kích thước batch, số document/chunk, chi phí ước tính và giới hạn tài nguyên.
3. **Dashboard và cảnh báo**: các metric cần theo dõi, mục tiêu dịch vụ (SLO), ngưỡng cảnh báo và người chịu trách nhiệm.
4. **Quy trình vận hành**: các bước kiểm tra định kỳ, xử lý sự cố, đồng bộ dữ liệu, tái lập chỉ mục, triển khai thay đổi và rollback.

Báo cáo phải ghi rõ môi trường, thời điểm đo, phiên bản ứng dụng, embedding model, cấu hình chunking, vector index, dữ liệu đánh giá và tải thử nghiệm. Nếu thiếu những thông tin này, người đọc không thể so sánh kết quả giữa hai lần phát hành.

## 2. Chốt phạm vi và cấu hình hệ thống

Trước khi đo, lập một bảng cấu hình cho pipeline. Không thay đồng thời nhiều thành phần trong một lần thử nếu mục tiêu là xác định nguyên nhân thay đổi chất lượng.

| Thành phần | Thông tin cần ghi |
|---|---|
| Ứng dụng | Phiên bản build, commit hoặc release ID |
| Spring AI | Phiên bản dependency đang chạy |
| Embedding model | Provider, model ID, phiên bản hoặc snapshot |
| Vector store | SimpleVectorStore, PGvector hoặc backend khác |
| Vector index | Tên collection/table, số chiều, metric tương đồng |
| Chunking | Chunk size, overlap, cách chia theo cấu trúc |
| Tiền xử lý | Chuẩn hóa văn bản, loại bỏ nội dung, metadata enrichment |
| Truy xuất | topK, similarity threshold, filter expression |
| Dữ liệu | Số tài liệu nguồn, số chunk, số tenant, thời điểm đồng bộ |
| Hạ tầng | CPU, RAM, database instance, connection pool, network |
| Thử nghiệm | Số truy vấn, concurrency, thời lượng và môi trường |

Ví dụ một cấu hình thử nghiệm:

```yaml
app:
  retrieval:
    top-k: 5
    similarity-threshold: 0.70
  chunking:
    size: 800
    overlap: 120
  embeddings:
    provider: provider-a
    model: embedding-model-v2
  vector-store:
    type: pgvector
    index: knowledge_v2
```

Các con số chỉ minh họa cách ghi cấu hình. Hãy dùng đúng đơn vị mà chunker đang áp dụng, chẳng hạn ký tự hoặc token; không ghi tên trường `size` rồi để người đọc tự đoán. Ngưỡng tương đồng phải được hiệu chỉnh theo model, metric và tập dữ liệu. Không coi một giá trị như 0,70 là chuẩn chung cho mọi hệ thống.

Nếu so sánh hai cấu hình, hãy giữ nguyên tập dữ liệu và tập truy vấn. Chỉ thay đổi một yếu tố tại một thời điểm, ví dụ chunk size, topK hoặc embedding model. Với thay đổi có ảnh hưởng dây chuyền, ghi rõ toàn bộ biến số để có thể tái hiện thử nghiệm.

## 3. Xây dựng tập truy vấn và nhãn liên quan

Chất lượng retrieval phải được đánh giá trên tập câu hỏi đại diện cho nhu cầu thật. Không nên chọn câu hỏi chỉ vì chúng dễ tìm thấy tài liệu. Hãy thu thập từ log đã được xử lý quyền riêng tư, câu hỏi do chuyên gia nghiệp vụ soạn hoặc tình huống hỗ trợ thường gặp.

Mỗi truy vấn cần có danh sách tài liệu liên quan đã được xác nhận. Có thể biểu diễn dữ liệu đánh giá theo dạng:

| Query ID | Câu hỏi | Tài liệu liên quan | Mức liên quan |
|---|---|---|---|
| Q-001 | Cách cấu hình kết nối PGvector? | DOC-12, DOC-18 | 3, 2 |
| Q-002 | Khi nào cần chia nhỏ tài liệu? | DOC-04, DOC-09 | 3, 2 |
| Q-003 | Làm sao lọc kết quả theo tenant? | DOC-21 | 3 |
| Q-004 | Cách đo chi phí embedding? | DOC-31, DOC-32 | 3, 2 |

Mức liên quan có thể dùng thang điểm 0–3:

- **0**: không liên quan hoặc gây hiểu nhầm.
- **1**: có liên quan nhẹ, chỉ cung cấp bối cảnh.
- **2**: trả lời được một phần đáng kể.
- **3**: trực tiếp trả lời câu hỏi.

Nếu chỉ cần đánh giá nhị phân, đánh dấu tài liệu là liên quan hoặc không liên quan. Nếu muốn đánh giá thứ hạng có mức độ, dùng nhãn 0–3 để tính nDCG.

Chia tập truy vấn thành các nhóm theo chủ đề, ngôn ngữ, độ dài, độ khó và tenant. Giữ một tập kiểm thử cố định không dùng để điều chỉnh chunking hoặc threshold. Có thể dùng tập phát triển để thử cấu hình, rồi chỉ chạy báo cáo cuối trên tập kiểm thử. Cách này giảm nguy cơ tối ưu quá mức cho một nhóm câu hỏi đã biết.

Trước khi chạy, thống nhất quy tắc gán nhãn. Nếu hai người đánh giá bất đồng, cần có bước phân xử hoặc ghi nhận mức độ đồng thuận. Tài liệu liên quan phải được đánh giá theo nội dung và khả năng trả lời câu hỏi, không chỉ theo từ khóa trùng khớp.

## 4. Chọn chỉ số chất lượng truy xuất

Các chỉ số phổ biến bổ sung cho nhau. Không nên dùng một con số duy nhất để kết luận hệ thống tốt hay kém.

**Precision@k** đo tỷ lệ kết quả liên quan trong top k:

\[
Precision@k = \frac{\text{Số kết quả liên quan trong top k}}{k}
\]

**Recall@k** đo tỷ lệ tài liệu liên quan đã tìm thấy trong top k:

\[
Recall@k = \frac{\text{Số tài liệu liên quan tìm thấy trong top k}}{\text{Tổng số tài liệu liên quan đã gán nhãn}}
\]

**Mean Reciprocal Rank (MRR)** đo thứ hạng của kết quả liên quan đầu tiên:

\[
MRR = \frac{1}{|Q|}\sum_{q \in Q}\frac{1}{rank_q}
\]

Nếu truy vấn không có kết quả liên quan, reciprocal rank của truy vấn đó bằng 0.

**nDCG@k** đánh giá chất lượng thứ hạng khi nhãn liên quan có nhiều mức. DCG được tính từ mức liên quan tại từng vị trí, sau đó chuẩn hóa bằng DCG lý tưởng:

\[
DCG@k = \sum_{i=1}^{k}\frac{2^{rel_i}-1}{\log_2(i+1)}
\]

\[
nDCG@k = \frac{DCG@k}{IDCG@k}
\]

Trong đó `rel_i` là mức liên quan của kết quả ở vị trí i; `IDCG` là điểm DCG nếu các tài liệu được sắp theo thứ tự lý tưởng.

Ngoài ra, theo dõi:

- **Empty-result rate**: tỷ lệ truy vấn không có kết quả.
- **Filter correctness**: tỷ lệ kết quả thỏa đúng tenant, trạng thái và điều kiện truy cập.
- **Freshness**: độ trễ từ lúc tài liệu thay đổi ở nguồn đến lúc thay đổi xuất hiện trong index.
- **Coverage**: tỷ lệ tài liệu nguồn hiện hành đã được lập chỉ mục.
- **Duplicate rate**: tỷ lệ kết quả lặp cùng tài liệu nguồn hoặc cùng nội dung.
- **Answer support rate**: nếu đánh giá cả RAG, tỷ lệ câu trả lời được hỗ trợ bởi các chunk đã truy xuất.

Precision thấp có thể khiến context chứa nhiều đoạn nhiễu. Recall thấp có thể làm mất tài liệu cần thiết trước khi LLM tạo câu trả lời. MRR và nDCG giúp nhận biết kết quả liên quan có được xếp lên đầu hay không. Cần chọn chỉ số chính dựa trên mục tiêu sản phẩm và theo dõi các chỉ số còn lại để hiểu tác động phụ.

## 5. Chạy retrieval evaluator trên Spring AI

Spring AI cung cấp giao diện `VectorStore` để tìm kiếm bằng `SearchRequest`. Có thể xây dựng evaluator đơn giản, chạy cùng tập truy vấn trên từng cấu hình rồi lưu kết quả theo query ID.

Định nghĩa dữ liệu đánh giá:

```java
import java.util.List;
import java.util.Map;

record EvaluationQuery(
    String id,
    String text,
    Map<String, Integer> relevanceByDocumentId
) {}

record QueryResult(
    String queryId,
    List<String> retrievedDocumentIds
) {}
```

Adapter truy vấn dùng `VectorStore`:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

class VectorStoreRetriever {

    private final VectorStore vectorStore;

    VectorStoreRetriever(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    List<String> retrieve(String query, int topK) {
        SearchRequest request = SearchRequest.builder()
            .query(query)
            .topK(topK)
            .build();

        List<Document> documents = vectorStore.similaritySearch(request);

        return documents.stream()
            .map(Document::getId)
            .toList();
    }
}
```

Nếu ứng dụng có metadata filter, hãy áp dụng cùng chính sách filter trong evaluator như trong luồng production. Ví dụ, tenant phải được lấy từ context thử nghiệm đã xác định, không gắn cứng một filter rồi kết luận toàn bộ hệ thống đã an toàn. Bộ dữ liệu đánh giá cũng cần bao gồm trường hợp tài liệu không được phép truy xuất.

Có thể tính Precision@k, Recall@k và Reciprocal Rank từ ID kết quả:

```java
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.stream.Collectors;

class RetrievalMetrics {

    double precisionAtK(
            List<String> retrieved,
            Set<String> relevant,
            int k) {
        if (k <= 0) {
            throw new IllegalArgumentException("k must be positive");
        }

        long hits = retrieved.stream()
            .limit(k)
            .distinct()
            .filter(relevant::contains)
            .count();

        return (double) hits / k;
    }

    double recallAtK(
            List<String> retrieved,
            Set<String> relevant,
            int k) {
        if (k <= 0) {
            throw new IllegalArgumentException("k must be positive");
        }
        if (relevant.isEmpty()) {
            return 0.0;
        }

        long hits = retrieved.stream()
            .limit(k)
            .filter(relevant::contains)
            .distinct()
            .count();

        return (double) hits / relevant.size();
    }

    double reciprocalRank(
            List<String> retrieved,
            Set<String> relevant) {
        for (int i = 0; i < retrieved.size(); i++) {
            if (relevant.contains(retrieved.get(i))) {
                return 1.0 / (i + 1);
            }
        }
        return 0.0;
    }

    double meanReciprocalRank(
            List<List<String>> resultLists,
            List<Set<String>> relevanceSets) {
        if (resultLists.size() != relevanceSets.size()
                || resultLists.isEmpty()) {
            throw new IllegalArgumentException("Invalid evaluation set");
        }

        double total = 0.0;
        for (int i = 0; i < resultLists.size(); i++) {
            total += reciprocalRank(
                resultLists.get(i),
                relevanceSets.get(i)
            );
        }
        return total / resultLists.size();
    }
}
```

Trong triển khai thực tế, bổ sung kiểm tra ID trùng trong kết quả, query không có nhãn liên quan và trường hợp ít hơn k kết quả. Công thức Precision@k ở đây dùng mẫu số cố định là k; nếu báo cáo dùng quy ước khác, phải ghi rõ để tránh so sánh sai giữa các công cụ. Với truy vấn không có tài liệu liên quan đã gán nhãn, cần phân loại riêng thay vì âm thầm đưa vào mẫu số Recall.

Với nDCG, sử dụng mức liên quan nguyên từ 0 đến 3. Sắp xếp danh sách mức liên quan thực tế theo thứ tự truy xuất để tính DCG; sắp xếp giảm dần cùng tập nhãn để tính IDCG. Nếu IDCG bằng 0, đánh dấu truy vấn không đủ nhãn để đánh giá nDCG.

## 6. Đọc kết quả và phân tích lỗi truy xuất

Sau khi chạy evaluator, không chỉ xem điểm trung bình. Hãy lưu kết quả từng query để tìm nhóm lỗi.

| Nhóm lỗi | Dấu hiệu | Hướng điều tra |
|---|---|---|
| Thiếu tài liệu | Recall@k thấp | Kiểm tra ingestion, chunking, metadata và threshold |
| Kết quả nhiễu | Precision@k thấp | Kiểm tra nội dung trùng, chunk quá rộng và filter |
| Xếp hạng kém | MRR/nDCG thấp | Đánh giá embedding model, topK và reranking |
| Không có kết quả | Empty-result rate cao | Kiểm tra threshold, ngôn ngữ, embedding và index coverage |
| Dữ liệu cũ | Freshness kém | Kiểm tra outbox, lịch đồng bộ, retry và checkpoint |
| Lộ dữ liệu ngoài phạm vi | Filter correctness thất bại | Kiểm tra tenant context và quyền truy cập ở mọi đường gọi |

Lấy một số truy vấn có điểm thấp nhất để phân tích thủ công. Với mỗi truy vấn, ghi lại câu hỏi, nhãn liên quan, top kết quả, metadata, điểm tương đồng nếu backend cung cấp và nguyên nhân dự đoán. Không ghi nội dung nhạy cảm vào báo cáo chia sẻ rộng; có thể dùng query ID và mã tài liệu đã ẩn danh.

Khi điều chỉnh chunking, hãy kiểm tra cả độ dài chunk, overlap, ranh giới theo heading hoặc đoạn văn, và khả năng giữ đủ ngữ cảnh. Chunk quá nhỏ có thể mất thông tin; chunk quá lớn có thể chứa nhiều chủ đề làm giảm độ chính xác. Thay đổi topK có thể tăng Recall nhưng đồng thời tăng context noise và chi phí bước sinh câu trả lời. Do đó, mọi thay đổi phải được đánh giá trên cùng tập truy vấn và cùng phiên bản dữ liệu.

## 7. Đo hiệu năng dưới tải đại diện

Một lần truy vấn thủ công không phản ánh hiệu năng production. Thiết kế tải thử nghiệm cần mô phỏng:

- Số truy vấn đồng thời và tốc độ request theo thời gian.
- Phân bố độ dài câu hỏi, topK và metadata filter.
- Truy vấn nóng lặp lại và truy vấn mới.
- Thời điểm index đang nhận ghi trong khi truy vấn diễn ra.
- Thời gian khởi động, cache lạnh và trạng thái ổn định.
- Các lỗi timeout, rate limit và retry từ embedding provider hoặc database.

Ghi nhận ít nhất các chỉ số:

| Chỉ số | Cách đọc |
|---|---|
| Throughput | Số truy vấn hoàn tất mỗi giây |
| Latency p50 | Trải nghiệm của request ở vùng trung vị |
| Latency p95/p99 | Độ trễ của nhóm request chậm |
| Error rate | Tỷ lệ request thất bại trên tổng request |
| Timeout rate | Tỷ lệ vượt giới hạn thời gian |
| Database pool usage | Mức sử dụng connection pool |
| CPU/RAM | Tài nguyên ứng dụng và database |
| Embedding API latency | Độ trễ tạo vector truy vấn |
| Search latency | Độ trễ truy vấn vector store |
| Indexing lag | Khoảng trễ giữa nguồn dữ liệu và index |

Đo riêng thời gian embedding query và thời gian tìm kiếm vector store nếu kiến trúc cho phép. Thời gian tổng của endpoint có thể bao gồm xác thực, tiền xử lý, embedding, truy vấn database, reranking và bước sinh câu trả lời. Nếu chỉ ghi một Timer tổng, nhóm sẽ khó xác định nút thắt.

Với PGvector, kiểm tra kế hoạch truy vấn và index phù hợp với metric tương đồng, số chiều và filter. Quan sát thời gian truy vấn, số hàng được đọc, số hàng trả về, tình trạng vacuum/analyze và mức sử dụng bộ nhớ. Thay đổi index hoặc tham số database phải được thử với dữ liệu có kích thước gần production.

Chạy ít nhất ba pha: tải tăng dần để tìm ngưỡng, tải ổn định để đo hành vi dài hạn, và spike test để quan sát khả năng phục hồi sau đợt tăng đột ngột. Ghi lại cấu hình generator và seed dữ liệu để có thể tái hiện kết quả.

## 8. Tổng hợp token và chi phí

Chi phí embedding cần được tính riêng theo model, provider và operation. Tách chi phí lập chỉ mục khỏi chi phí tạo embedding cho truy vấn. Nếu pipeline có retry, đo usage ở ranh giới request thực tế để tránh chỉ đếm một lô nghiệp vụ trong khi provider đã nhận nhiều lần gọi.

Nếu đơn giá được tính theo triệu token đầu vào:

\[
Cost = \frac{InputTokens}{1\,000\,000}
\times PricePerMillionTokens
\]

Ví dụ minh họa: 3.500.000 token với đơn giá 0,08 USD cho một triệu token tạo chi phí ước tính:

\[
3.500.000 / 1.000.000 \times 0,08 = 0,28\ USD
\]

Đây là phép tính minh họa; giá thực tế phải lấy từ bảng giá có hiệu lực của nhà cung cấp. Nếu provider trả usage thực tế, ưu tiên số liệu đó cho đối soát. Nếu dùng tokenizer để ước tính, đánh dấu rõ nguồn và sai số có thể có.

Báo cáo nên có các dòng:

- Token input theo model và operation.
- Số lô, số chunk và số tài liệu nguồn.
- Chi phí embedding của backfill.
- Chi phí embedding của dual-write.
- Chi phí embedding của truy vấn.
- Chi phí do retry hoặc request lỗi nếu provider tính phí.
- Chi phí lưu trữ, truy vấn database và hạ tầng được ghi riêng.

Không gộp chi phí vector database vào chi phí embedding nếu không có dữ liệu đo tương ứng. Ghi đơn vị tiền tệ và thời điểm bảng giá. Khi so sánh model, nên trình bày cả chi phí trên một nghìn truy vấn và chi phí trên một nghìn chunk, cùng chất lượng retrieval để tránh chọn model rẻ nhưng không đáp ứng yêu cầu.

## 9. Dashboard, SLO và cảnh báo

Dashboard cần phản ánh bốn góc nhìn: chất lượng retrieval, hiệu năng truy vấn, sức khỏe ingestion và chi phí. Các metric phải có tag hữu hạn như `model`, `provider`, `operation`, `index_generation` và `environment`. Không dùng query text, document ID, user ID hoặc tenant ID làm metric tag vì cardinality cao và có thể lộ dữ liệu.

Ví dụ nhóm dashboard:

1. **Retrieval quality**: Recall@k, Precision@k, MRR/nDCG trên tập đánh giá định kỳ, empty-result rate, filter correctness.
2. **Search performance**: throughput, p50/p95/p99, error rate, timeout rate, embedding latency và database latency.
3. **Ingestion health**: số tài liệu nhận vào, số chunk đã lập chỉ mục, batch errors, retry, queue lag và freshness.
4. **Cost**: token theo model/operation, chi phí ước tính theo ngày/tháng, chi phí trên một nghìn truy vấn.
5. **Infrastructure**: CPU, RAM, connection pool, database storage, index size và trạng thái backup.

SLO phải được thống nhất với yêu cầu sản phẩm và đo bằng dữ liệu nền. Ví dụ mục tiêu minh họa có thể là p95 retrieval dưới 500 ms ở tải chuẩn, tỷ lệ lỗi dưới 1% trong cửa sổ 30 phút và freshness dưới 10 phút. Không áp dụng các con số này máy móc; hệ thống, SLA và ngân sách thực tế quyết định ngưỡng.

Cảnh báo nên kích hoạt khi có hành động cụ thể:

- p95 hoặc p99 vượt SLO kéo dài.
- Error rate hoặc timeout rate vượt ngưỡng.
- Queue lag tăng liên tục, ingestion không tiến triển.
- Freshness vượt giới hạn nghiệp vụ.
- Provider rate limit hoặc lỗi xác thực tăng.
- Chi phí dự kiến tiến gần ngân sách.
- Filter correctness giảm hoặc phát hiện kết quả không đúng tenant.
- Dung lượng database hoặc index tiến gần giới hạn.

Với chỉ số chất lượng, không nên cảnh báo từ một truy vấn đơn lẻ. Chạy evaluation định kỳ trên tập cố định và cảnh báo khi điểm giảm đáng kể so với baseline hoặc confidence interval đã thống nhất. Mỗi cảnh báo phải có owner, mức độ nghiêm trọng, đường dẫn dashboard và runbook tương ứng.

## 10. Quy trình vận hành định kỳ

Một quy trình vận hành rõ ràng giúp phát hiện sai lệch trước khi người dùng báo lỗi.

| Tần suất | Công việc | Bằng chứng |
|---|---|---|
| Mỗi lần deploy | Smoke test search, filter và embedding provider | Kết quả test, release ID |
| Liên tục | Theo dõi latency, lỗi, token, queue lag | Dashboard và alert |
| Hằng ngày | Kiểm tra ingestion lag, retry, dead-letter và chi phí | Báo cáo vận hành |
| Hằng tuần | Chạy retrieval evaluation trên tập cố định | Recall@k, MRR/nDCG và phân tích lỗi |
| Hằng tháng | Đối soát usage/chi phí và dung lượng index | Báo cáo chi phí, tăng trưởng |
| Trước thay model/chunker | Backfill index mới, shadow search, canary và rollback plan | Báo cáo migration |
| Theo chính sách backup | Kiểm tra backup và thử phục hồi | Biên bản restore test |

Mỗi lần lập chỉ mục cần có ID sự kiện hoặc mã tương quan, trạng thái xử lý và khả năng retry. Khi nguồn dữ liệu thay đổi, cập nhật index phải có tính idempotent. Nếu dùng outbox, đảm bảo sự kiện được đánh dấu hoàn tất chỉ sau khi vector store xác nhận ghi thành công. Nếu có nhiều generation, lưu trạng thái đồng bộ riêng cho từng generation.

Quy trình xóa cũng phải được vận hành như một luồng dữ liệu: nhận sự kiện xóa, xóa các chunk thuộc tài liệu nguồn, xác minh không còn kết quả, ghi nhận trạng thái hoàn tất. Khi thay đổi tenant hoặc quyền truy cập, cập nhật metadata và kiểm tra filter ngay sau đồng bộ.

## 11. Runbook xử lý các tình huống phổ biến

**Tìm kiếm trả về ít kết quả hoặc không có kết quả**

1. Kiểm tra index coverage và freshness.
2. Kiểm tra query embedding có được tạo thành công.
3. Xác nhận topK, similarity threshold và filter expression.
4. Kiểm tra tenant context, metadata và trạng thái tài liệu.
5. Chạy lại truy vấn bằng ID trong tập đánh giá để xác định lỗi dữ liệu hay lỗi cấu hình.
6. Nếu cần, so sánh với baseline và rollback cấu hình truy xuất gần nhất.

**Kết quả chứa tài liệu không được phép truy cập**

1. Xử lý như sự cố phân quyền dữ liệu; giới hạn hoặc tạm dừng đường truy vấn bị ảnh hưởng theo quy trình incident.
2. Xác định request, generation, index và filter được sử dụng.
3. Kiểm tra tenant được lấy từ context xác thực, không từ tham số tùy ý của client.
4. Kiểm tra mọi đường gọi retrieval và cache có áp dụng cùng chính sách.
5. Khắc phục, chạy test âm tính cho tenant khác và xác minh không còn kết quả vi phạm.
6. Ghi nhận phạm vi ảnh hưởng và thực hiện quy trình thông báo nội bộ theo chính sách tổ chức.

**Ingestion bị chậm hoặc batch liên tục thất bại**

1. Kiểm tra queue lag, số retry và dead-letter.
2. Kiểm tra quota, rate limit, timeout và trạng thái provider.
3. Kiểm tra kích thước batch, concurrency và connection pool.
4. Giảm tốc độ gửi nếu provider hoặc database đang quá tải.
5. Khôi phục worker, chạy lại từ checkpoint và xác minh tính idempotent.
6. Đối chiếu số document/chunk ở nguồn và index sau khi xử lý.

**Latency tăng đột ngột**

1. Xác định thời gian tăng ở embedding API, vector query hay tầng ứng dụng.
2. Kiểm tra p95/p99, CPU/RAM, database connections và kế hoạch truy vấn.
3. Kiểm tra thay đổi gần nhất về model, topK, filter, chunking hoặc index.
4. Nếu có tương quan với release, chuyển về cấu hình ổn định trước đó.
5. Chạy lại tải chuẩn và xác nhận latency phục hồi.

**Chi phí embedding vượt dự kiến**

1. Phân rã token theo model và operation.
2. Kiểm tra retry, backfill lặp, chunk overlap và tài liệu trùng.
3. Đối chiếu số liệu tokenizer ước tính với usage provider.
4. Tạm giới hạn hoặc điều tiết batch không khẩn cấp nếu vượt ngân sách.
5. Xác định nguồn phát sinh và lập kế hoạch tối ưu có đánh giá chất lượng đi kèm.

Mọi thao tác rollback hoặc thay đổi cấu hình production cần có người chịu trách nhiệm, thời điểm, lý do và bằng chứng sau thay đổi. Runbook phải được cập nhật sau mỗi sự cố để lần xử lý tiếp theo không phụ thuộc vào trí nhớ cá nhân.

## 12. Mẫu báo cáo chất lượng, hiệu năng và vận hành

Có thể dùng cấu trúc sau làm báo cáo phát hành. Những giá trị trong ngoặc vuông cần được điền từ kết quả thực tế; không dùng số minh họa trong bài học làm bằng chứng production.

```markdown
# Báo cáo vận hành Vector Search

## 1. Thông tin phát hành
- Release:
- Thời gian đo:
- Môi trường:
- Spring AI version:
- Embedding provider/model:
- Vector store/index:
- Chunking configuration:
- topK / similarity threshold:
- Dataset version:

## 2. Chất lượng retrieval
- Evaluation queries:
- Labeled relevant documents:
- Precision@k:
- Recall@k:
- MRR:
- nDCG@k:
- Empty-result rate:
- Filter correctness:
- Freshness:
- Top failure cases:
- Comparison with baseline:

## 3. Hiệu năng
- Test duration:
- Concurrency / request rate:
- Throughput:
- Latency p50 / p95 / p99:
- Error / timeout rate:
- Embedding API latency:
- Vector query latency:
- CPU / RAM / DB connections:

## 4. Ingestion và chi phí
- Source documents:
- Indexed chunks:
- Failed batches / retries:
- Queue lag:
- Input tokens by model:
- Estimated or provider-reported usage:
- Embedding cost by operation:
- Database and infrastructure cost:

## 5. SLO và cảnh báo
- SLO status:
- Alerts triggered:
- Error budget consumed:
- Open incidents:

## 6. Quyết định
- Decision: GO / CONDITIONAL GO / NO-GO
- Evidence:
- Known risks:
- Required actions:
- Owner and due date:

## 7. Vận hành và rollback
- Dashboard:
- Runbook:
- Backup / restore evidence:
- Active model and index generation:
- Rollback trigger:
- Rollback procedure:
- Responsible owner:
```

Báo cáo nên đính kèm biểu đồ theo thời gian, bảng truy vấn lỗi đại diện, kết quả test filter và bằng chứng backup/restore. Nếu có so sánh baseline, giữ cùng dataset, cấu hình tải và cách tính metric. Ghi rõ các khác biệt khiến phép so sánh không hoàn toàn tương đương.

## 13. Ví dụ đọc báo cáo và ra quyết định

Bảng sau là dữ liệu giả lập để minh họa cách phân tích; không đại diện cho một hệ thống đã đo:

| Chỉ số | Baseline | Candidate | Nhận xét |
|---|---:|---:|---|
| Recall@5 | 0,78 | 0,84 | Candidate tìm được nhiều tài liệu liên quan hơn |
| MRR | 0,66 | 0,72 | Kết quả liên quan đầu tiên có thứ hạng tốt hơn |
| Precision@5 | 0,62 | 0,60 | Nhiễu tăng nhẹ, cần phân tích nhóm query |
| Search p95 | 410 ms | 470 ms | Vẫn cần đối chiếu SLO |
| Error rate | 0,3% | 0,4% | Cần theo dõi khi tăng tải |
| Chi phí / 1.000 query | 0,09 USD | 0,11 USD | Candidate đắt hơn theo giả định |

Candidate cải thiện Recall@5 và MRR nhưng Precision@5 giảm, latency và chi phí tăng. Không thể kết luận chỉ từ việc Recall cao hơn. Hãy kiểm tra xem kết quả nhiễu có làm giảm chất lượng câu trả lời cuối hay không, p95 có còn trong SLO không, và chi phí tăng có được ngân sách chấp nhận không.

Có thể đưa ra quyết định:

- **GO** khi các chỉ số chất lượng chính đạt mục tiêu, hiệu năng và chi phí nằm trong giới hạn, filter correctness đạt yêu cầu và runbook đã sẵn sàng.
- **CONDITIONAL GO** khi còn một số rủi ro có thể kiểm soát, có biện pháp giảm thiểu, owner và hạn xử lý rõ ràng; rollout cần giới hạn phạm vi.
- **NO-GO** khi chất lượng không đạt, có lỗi phân quyền, dữ liệu thiếu, SLO vi phạm kéo dài, hoặc không có phương án phục hồi đáng tin cậy.

Không cho phép điểm trung bình tốt che khuất một lỗi nghiêm trọng ở một nhóm người dùng hoặc tenant. Các điều kiện bảo mật và tính toàn vẹn dữ liệu cần được đánh giá riêng như cổng bắt buộc.

## 14. Bài thực hành hoàn chỉnh

Thực hiện theo trình tự sau trên môi trường phát triển hoặc staging:

1. Ghi lại phiên bản ứng dụng, model, vector store, chunking, topK, threshold và dataset.
2. Tạo tập truy vấn đại diện, gán nhãn tài liệu liên quan và giữ lại một tập test cố định.
3. Viết evaluator gọi `VectorStore.similaritySearch`, lưu danh sách ID và tính Precision@k, Recall@k, MRR; bổ sung nDCG nếu có nhãn nhiều mức.
4. Chạy baseline và candidate trên cùng dữ liệu, cùng cấu hình tải; lưu kết quả từng query để phân tích lỗi.
5. Chạy load test với concurrency tăng dần, tải ổn định và spike; thu p50/p95/p99, throughput, lỗi và tài nguyên.
6. Tổng hợp token, batch, document/chunk, retry và chi phí theo model cùng operation.
7. Tạo dashboard cho retrieval quality, search performance, ingestion health và cost; xác định SLO, alert owner và runbook.
8. Kiểm tra freshness, filter correctness, xóa tài liệu, backup và khả năng restore.
9. Điền mẫu báo cáo bằng số liệu đo được, ghi rủi ro và đưa ra quyết định GO, CONDITIONAL GO hoặc NO-GO.
10. Diễn tập ít nhất một tình huống lỗi ingestion hoặc latency, thực hiện khôi phục theo runbook và lưu bằng chứng.

## 15. Tiêu chí hoàn thành

Bài thực hành được xem là hoàn thành khi nhóm có thể trình bày và tái hiện:

- Tập truy vấn đánh giá có nhãn liên quan, có phân nhóm và có phiên bản.
- Kết quả Precision@k, Recall@k, MRR hoặc nDCG, cùng phân tích các query thất bại.
- Kết quả tải thử có p50/p95/p99, throughput, error rate và cấu hình thử nghiệm.
- Số liệu token, batch, document/chunk, retry và chi phí có nguồn rõ ràng.
- Dashboard và SLO gắn với người phụ trách, có cảnh báo và runbook.
- Kiểm tra ingestion freshness, tenant filter, xóa dữ liệu và backup/restore.
- Báo cáo phát hành có bằng chứng, rủi ro, hành động tiếp theo và quyết định GO/CONDITIONAL GO/NO-GO.
- Một tình huống vận hành được diễn tập và ghi nhận kết quả khôi phục.

Sau bài thực hành, người học có thể đánh giá vector search bằng dữ liệu, trình bày chất lượng và hiệu năng theo cách có thể so sánh, kiểm soát chi phí embedding, và tổ chức quy trình vận hành có khả năng phát hiện, xử lý và phục hồi. Đây là bước hoàn thiện để đưa pipeline Spring AI Embeddings & Vector Store từ một thử nghiệm kỹ thuật thành một dịch vụ có thể giám sát và cải tiến liên tục.

