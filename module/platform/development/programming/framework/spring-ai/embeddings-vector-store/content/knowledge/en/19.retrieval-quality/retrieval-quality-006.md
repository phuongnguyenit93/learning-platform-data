# So sánh mô hình embeddings bằng thực nghiệm có kiểm soát

Chọn embedding model cho một hệ thống tìm kiếm ngữ nghĩa không nên dựa riêng vào tên model, số chiều vector hoặc một vài truy vấn thử. Hai model có thể tạo vector với cùng số chiều nhưng xếp hạng tài liệu rất khác nhau; model có kết quả benchmark tổng quát tốt cũng chưa chắc phù hợp với tài liệu và cách hỏi bằng tiếng Việt của ứng dụng.

Với `SPRING_AI_EMBEDDINGS_VECTOR_STORE`, cần so sánh model trên cùng corpus, cùng tập truy vấn có nhãn liên quan và cùng quy trình đánh giá. Mỗi model phải tạo lại embedding cho corpus và query trong không gian vector của chính nó. Sau đó đo chất lượng xếp hạng, độ trễ, chi phí, khả năng xử lý ngôn ngữ và độ ổn định để chọn cấu hình phù hợp với workload.

## 1. Mục tiêu của một thí nghiệm có kiểm soát

Một thí nghiệm so sánh embeddings cần trả lời các câu hỏi cụ thể:

- Model nào tìm được nhiều tài liệu liên quan hơn trong top-k?
- Tài liệu đúng có xuất hiện ở vị trí cao hay phải xem nhiều kết quả mới thấy?
- Chất lượng có giữ ổn định với câu hỏi tiếng Việt, tiếng Anh, truy vấn pha thuật ngữ và câu hỏi diễn đạt khác tài liệu không?
- Chi phí embedding corpus, chi phí query, latency và dung lượng vector khác nhau ra sao?
- Model có đáp ứng giới hạn token, quota, region xử lý dữ liệu và yêu cầu vận hành không?

Một thí nghiệm được xem là có kiểm soát khi chỉ thay đổi yếu tố đang muốn đánh giá. Nếu mục tiêu là so sánh embedding model, các yếu tố như corpus, chunking, metadata, query set, vector database, distance metric và quy tắc tính metric cần được giữ giống nhau trong một vòng thử nghiệm.

Không thể dùng vector của model A để truy vấn index được tạo bởi model B. Mỗi model có không gian embedding riêng; query vector và document vector phải được tạo bằng cùng model và cấu hình tương thích.

## 2. Xác định phạm vi và giả thuyết

Trước khi chạy, ghi rõ quyết định cần đưa ra và giả thuyết có thể kiểm chứng.

Ví dụ:

> Với corpus chính sách bảo mật và truy vấn tiếng Việt, model B có thể tăng Recall@5 so với model A, nhưng có chi phí mỗi triệu token cao hơn. Chỉ chọn B nếu mức tăng chất lượng đủ lớn và latency p95 vẫn trong SLA.

Xác định trước:

| Thành phần | Nội dung cần chốt |
|---|---|
| Mục tiêu | Tìm đoạn chính sách liên quan để cung cấp context cho RAG |
| Đơn vị đánh giá | Document nguồn hoặc chunk, phải thống nhất trong toàn bộ thí nghiệm |
| Candidate models | Model A, model B và baseline hiện tại |
| Tập dữ liệu | Snapshot corpus và phiên bản metadata |
| Tập truy vấn | Query có nhãn relevance, chia development và test |
| Top-k | Ví dụ k = 1, 3, 5, 10 |
| Metric chính | Chọn trước một metric chính, ví dụ nDCG@10 hoặc Recall@5 |
| Ràng buộc | Ngân sách, latency p95, giới hạn token, region và bảo mật dữ liệu |
| Quy tắc chọn | Ngưỡng chất lượng tối thiểu và mức cải thiện có ý nghĩa nghiệp vụ |

Việc chọn metric chính từ đầu giúp tránh tình trạng chạy nhiều chỉ số rồi chỉ báo cáo chỉ số thuận lợi cho một model.

## 3. Chuẩn bị corpus dùng chung

Corpus phải đại diện cho dữ liệu mà hệ thống thực sự tìm kiếm. Với ứng dụng quản lý tri thức, có thể bao gồm chính sách, quy trình, hướng dẫn vận hành, tài liệu kỹ thuật, FAQ và các tài liệu có phiên bản.

Trước khi tạo embedding, cố định các yếu tố sau:

- Danh sách tài liệu nguồn và phiên bản nội dung.
- Quy tắc làm sạch văn bản, chuẩn hóa Unicode, loại bỏ nội dung lặp và xử lý HTML/PDF.
- Cách giữ tiêu đề, heading, bảng, danh sách và thông tin nguồn.
- Chiến lược chunking, kích thước chunk, overlap và splitter version.
- Metadata được lưu cùng document, bao gồm source ID, category, tenant và version.
- Chính sách loại tài liệu trùng, rỗng, quá ngắn hoặc không được phép lập chỉ mục.

Nếu thay chunk size cùng lúc với embedding model, sẽ không biết chất lượng thay đổi do model hay do cách chia đoạn. Vòng thí nghiệm đầu tiên nên giữ chunking cố định. Sau khi chọn được một vài model tốt, có thể mở vòng factorial experiment để đánh giá tương tác giữa model và chunking.

### Cố định đơn vị đánh giá

Nếu kết quả được chấm ở mức chunk, mỗi query phải có nhãn cho các chunk liên quan. Nếu nhãn ban đầu ở mức tài liệu nguồn, cần quy tắc ánh xạ source document sang các chunk của nó. Không so sánh model A ở mức source document với model B ở mức chunk.

Giữ một `source_id` ổn định trong metadata để kết quả từ các vector store khác nhau có thể được đối chiếu:

```java
Document document = new Document(
    "Quyền truy cập phải được phê duyệt theo vai trò công việc.",
    Map.of(
        "source_id", "policy-001",
        "chunk_id", "policy-001-03",
        "category", "access-control",
        "corpus_version", "2026-11"
    )
);
```

ID nội bộ do mỗi vector store tạo có thể khác nhau; dùng `source_id` và `chunk_id` để so sánh kết quả giữa các model.

## 4. Xây dựng tập truy vấn có nhãn relevance

Chất lượng embedding cần được đo bằng truy vấn và phán đoán liên quan do con người hoặc quy trình đánh giá đáng tin cậy cung cấp. Không nên dùng chính kết quả của model đang thử làm nhãn ground truth.

Một query case nên có:

- `query_id`: ID duy nhất.
- `query_text`: câu hỏi hoặc cụm từ tìm kiếm.
- `relevant_ids`: các source/chunk ID được đánh giá là liên quan.
- `relevance_grade`: mức độ liên quan nếu dùng graded relevance.
- `query_type`: loại truy vấn, ví dụ paraphrase, exact terminology, multi-hop hoặc out-of-scope.
- `language`: ngôn ngữ và kiểu trộn ngôn ngữ.
- `notes`: lý do một tài liệu được xem là liên quan, khi cần cho adjudication.

Ví dụ query set:

| Query ID | Query | Tài liệu liên quan | Loại truy vấn |
|---|---|---|---|
| Q001 | Khi nhân viên nghỉ việc thì quyền hệ thống được xử lý ra sao? | `policy-offboarding`, `iam-lifecycle` | Paraphrase tiếng Việt |
| Q002 | Ai phê duyệt quyền truy cập production? | `access-approval` | Câu hỏi nghiệp vụ |
| Q003 | How are encryption keys rotated? | `key-rotation` | Tiếng Anh |
| Q004 | Quy trình revoke access khi offboarding | `policy-offboarding` | Việt-Anh pha trộn |
| Q005 | Mức lương của nhân viên phòng tài chính là bao nhiêu? | Không có | Out-of-scope |

Nên có nhiều kiểu câu hỏi:

- Diễn đạt lại nội dung tài liệu bằng từ đồng nghĩa.
- Dùng thuật ngữ chính xác, mã lỗi, tên sản phẩm hoặc acronym.
- Câu hỏi ngắn, câu hỏi dài và câu hỏi có ngữ cảnh.
- Tiếng Việt có dấu, không dấu nếu người dùng thực tế có thể nhập như vậy, tiếng Anh và câu pha hai ngôn ngữ.
- Truy vấn mơ hồ, truy vấn có nhiều tài liệu liên quan và truy vấn không có câu trả lời trong corpus.
- Query cần metadata filter, ví dụ chỉ tìm tài liệu đã phát hành hoặc trong một tenant.

### Gán nhãn liên quan

Có thể dùng nhãn nhị phân `relevant`/`not relevant` để tính Recall và MRR. Nếu mức độ liên quan khác nhau, dùng thang điểm có quy tắc rõ ràng, ví dụ:

| Grade | Ý nghĩa |
|---:|---|
| 3 | Trả lời trực tiếp và đầy đủ câu hỏi |
| 2 | Có thông tin cần thiết nhưng thiếu một phần ngữ cảnh |
| 1 | Có liên quan chủ đề nhưng không đủ để trả lời |
| 0 | Không liên quan hoặc gây nhiễu |

Nên có ít nhất hai người đánh giá cho một phần query set, sau đó xử lý bất đồng bằng adjudication. Người gán nhãn nên xem nội dung nguồn và tiêu chí nghiệp vụ, không chỉ xem thứ hạng do một model đưa ra. Ghi lại hướng dẫn gán nhãn để các vòng đánh giá sau có thể tái sử dụng.

### Chia development và test

Tách query set thành:

- **Development set:** dùng để điều chỉnh threshold, topK, reranking hoặc các tham số phụ trợ.
- **Test set:** chỉ dùng để đánh giá cuối cùng sau khi đã chốt cấu hình.

Nếu có nhiều query gần giống nhau hoặc đến từ cùng một tài liệu, nên chia theo nhóm nguồn hoặc chủ đề để tránh leakage giữa development và test. Không chọn model chỉ vì nó khớp tốt với vài query đã dùng để tinh chỉnh.

## 5. Thiết kế thí nghiệm công bằng giữa các model

Trong một vòng so sánh embedding model, giữ cố định:

| Yếu tố | Quy tắc kiểm soát |
|---|---|
| Corpus | Cùng danh sách document và cùng snapshot nội dung |
| Chunking | Cùng splitter, chunk size, overlap và metadata propagation |
| Query set | Cùng query text và cùng relevance labels |
| Metadata filter | Cùng điều kiện filter và cùng dữ liệu metadata |
| Vector database | Cùng backend, phiên bản và tài nguyên |
| Distance metric | Cùng metric nếu backend/model cho phép so sánh tương đương |
| Retrieval settings | Cùng topK và cùng cách áp dụng ANN hoặc exact search |
| Evaluation code | Cùng cách chuẩn hóa ID, loại duplicate và tính metric |

Mỗi model có thể cần model-specific settings như task type, input type, output dimensions hoặc tokenizer. Những thiết lập bắt buộc để dùng model đúng cách phải được ghi lại và coi là một phần của cấu hình model. Không ép hai model dùng cùng một task type nếu tài liệu provider yêu cầu chế độ khác nhau cho document và query.

### Tách chất lượng embedding khỏi chất lượng ANN index

Để so sánh embedding model trước, nên dùng exact search hoặc một chế độ tìm kiếm không bị ảnh hưởng bởi ANN approximation. Điều này giúp giảm khả năng một model bị đánh giá thấp chỉ vì index được tune kém.

Sau khi xác định model tốt, chạy vòng đánh giá riêng cho HNSW/IVFFlat, `ef_search`, `probes`, filter và các tham số index. Nếu chỉ dùng ANN ngay từ đầu, cần bảo đảm cấu hình index và query-time settings tương đương, sau đó đo ANN recall so với exact ground truth.

## 6. Tạo index riêng cho từng model

Mỗi embedding model cần vector store/index riêng. Không ghi vector model A và model B vào cùng một collection/table nếu chúng thuộc hai không gian embedding khác nhau, kể cả khi cùng số chiều.

Ví dụ đặt tên index:

| Model | Vector store / collection | Dimensions | Model version |
|---|---|---:|---|
| Model A | `eval_model_a_v1` | Theo model A | `provider-a/model-a@version` |
| Model B | `eval_model_b_v1` | Theo model B | `provider-b/model-b@version` |
| Baseline | `eval_baseline_v3` | Theo baseline | `provider-c/model-c@version` |

Khi chạy thử nghiệm, mỗi store nhận cùng tập document nguồn, cùng chunk IDs và metadata; chỉ embedding model và cấu hình bắt buộc riêng của nó khác nhau. Khi query, dùng đúng store/model đã tạo index tương ứng.

## 7. Tổ chức VectorStore riêng trong Spring AI

Có thể khai báo từng `EmbeddingModel` và `VectorStore` thành bean riêng. Cấu hình provider cụ thể phụ thuộc starter, credentials và model ID, vì vậy ví dụ sau tập trung vào việc gắn mỗi store với đúng model:

```java
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.vectorstore.SimpleVectorStore;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class EmbeddingExperimentConfiguration {

    @Bean("modelAStore")
    VectorStore modelAStore(
            @Qualifier("modelAEmbeddingModel") EmbeddingModel modelA) {
        return SimpleVectorStore.builder(modelA).build();
    }

    @Bean("modelBStore")
    VectorStore modelBStore(
            @Qualifier("modelBEmbeddingModel") EmbeddingModel modelB) {
        return SimpleVectorStore.builder(modelB).build();
    }
}
```

Đoạn code giả định ứng dụng đã khai báo hai bean `EmbeddingModel` có tên `modelAEmbeddingModel` và `modelBEmbeddingModel`. Với corpus lớn hoặc cần lưu kết quả qua nhiều lần chạy, nên dùng hai collection PGvector/Qdrant riêng thay cho `SimpleVectorStore`; `SimpleVectorStore` chỉ phù hợp demo/test và không phải backend benchmark production.

Một service nạp cùng tài liệu vào hai store:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
public class ExperimentIndexer {

    private final VectorStore modelAStore;
    private final VectorStore modelBStore;

    public ExperimentIndexer(
            @Qualifier("modelAStore") VectorStore modelAStore,
            @Qualifier("modelBStore") VectorStore modelBStore) {
        this.modelAStore = modelAStore;
        this.modelBStore = modelBStore;
    }

    public void indexSameCorpus(List<Document> documents) {
        modelAStore.add(documents);
        modelBStore.add(documents);
    }
}
```

Trong pipeline thật, cần ghi trạng thái ingest riêng cho từng model để có thể tiếp tục khi một provider lỗi. Không đánh dấu toàn bộ corpus đã index nếu chỉ một store ghi thành công. Lưu số lượng document/chunk thành công, thất bại và version của từng collection.

## 8. Chạy cùng query set qua từng model

Định nghĩa một query case cùng danh sách ID liên quan:

```java
import java.util.Set;

public record QueryCase(
    String id,
    String text,
    Set<String> relevantSourceIds
) {}
```

Chạy một query qua vector store được cấu hình bằng model tương ứng:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

public List<String> retrieveSourceIds(
        VectorStore store,
        String query,
        int topK) {

    List<Document> documents = store.similaritySearch(
        SearchRequest.builder()
            .query(query)
            .topK(topK)
            .build()
    );

    return documents.stream()
        .map(document -> document.getMetadata().get("source_id").toString())
        .toList();
}
```

`source_id` phải có trong metadata của mọi chunk. Nếu đánh giá ở mức chunk, dùng `chunk_id` thay thế. Cần xác định cách xử lý nhiều chunk cùng source: giữ từng chunk, lấy chunk đầu tiên của mỗi source, hoặc gộp thứ hạng về source document. Quy tắc này phải giống nhau giữa các model.

## 9. Các metric đánh giá retrieval

### Precision@k

Tỷ lệ kết quả trong top-k được gán nhãn liên quan:

\[
Precision@k = \frac{|Retrieved_k \cap Relevant|}{k}
\]

Nếu truy vấn có ít hơn k kết quả, cần thống nhất mẫu số dùng k hay số kết quả thực tế; trong đánh giá IR thường dùng k để phản ánh số vị trí hiển thị, nhưng một số hệ thống báo cáo precision theo số kết quả trả về. Ghi rõ quy ước trong báo cáo.

### Recall@k

Tỷ lệ tài liệu liên quan được tìm thấy trong top-k:

\[
Recall@k = \frac{|Retrieved_k \cap Relevant|}{|Relevant|}
\]

Recall@k phù hợp khi muốn biết hệ thống có bỏ sót tài liệu quan trọng hay không. Query không có tài liệu liên quan cần được xử lý riêng và không đưa trực tiếp vào công thức với mẫu số bằng 0.

### Mean Reciprocal Rank (MRR)

MRR đánh giá vị trí của kết quả liên quan đầu tiên:

\[
RR(q) = \begin{cases}
1 / rank_q & \text{nếu tìm thấy kết quả liên quan đầu tiên} \\
0 & \text{nếu không tìm thấy}
\end{cases}
\]

\[
MRR = \frac{1}{|Q|}\sum_{q \in Q} RR(q)
\]

MRR phù hợp khi ứng dụng thường chỉ cần một đoạn tốt đầu tiên để trả lời câu hỏi.

### nDCG@k

Normalized Discounted Cumulative Gain đánh giá thứ hạng khi relevance có nhiều mức. Một tài liệu grade cao ở vị trí đầu đóng góp nhiều hơn tài liệu cùng grade ở vị trí thấp.

\[
DCG@k = \sum_{i=1}^{k}\frac{2^{rel_i}-1}{\log_2(i+1)}
\]

\[
nDCG@k = \frac{DCG@k}{IDCG@k}
\]

Trong đó `rel_i` là grade của kết quả ở vị trí i và `IDCG` là DCG lý tưởng khi sắp các tài liệu liên quan theo grade giảm dần. nDCG nằm trong khoảng 0 đến 1 khi quy tắc tính được xác định đúng.

### MAP và Hit Rate

- **Average Precision (AP):** tính trung bình precision tại mỗi vị trí có kết quả liên quan; **MAP** là trung bình AP trên các query.
- **Hit Rate@k:** tỷ lệ query có ít nhất một kết quả liên quan trong top-k.

Không cần báo cáo mọi metric cho mọi bài toán. Chọn metric chính theo hành vi sản phẩm: MRR/Hit Rate khi cần một kết quả đầu tốt, Recall@k khi không muốn bỏ sót tài liệu, nDCG khi có graded relevance và quan tâm thứ hạng.

## 10. Tính metric nhất quán

Ví dụ với một query có tập liên quan `{A, C, D}` và kết quả top-5 `{B, A, E, C, F}`:

- Precision@5 = 2/5 = 0,40.
- Recall@5 = 2/3 ≈ 0,67.
- Reciprocal Rank = 1/2 = 0,50 vì kết quả liên quan đầu tiên ở vị trí 2.

Khi triển khai evaluator, cần chú ý:

- Loại duplicate theo cùng một quy tắc.
- Chuẩn hóa source ID/chunk ID trước khi so sánh.
- Không tính một tài liệu không liên quan là liên quan chỉ vì nó có điểm cosine cao.
- Tách query không có kết quả phù hợp khỏi metric cần mẫu số số tài liệu liên quan.
- Macro-average theo query để mỗi câu hỏi có trọng số như nhau, trừ khi nghiệp vụ quy định trọng số khác.
- Báo cáo metric theo từng nhóm query và metric tổng hợp; trung bình toàn bộ có thể che khuất model yếu ở tiếng Việt hoặc truy vấn ngoài phạm vi.

## 11. Đo latency, throughput và chi phí

Chất lượng xếp hạng chỉ là một phần quyết định. Với mỗi model, đo riêng:

| Nhóm đo | Chỉ số |
|---|---|
| Ingestion | Tổng thời gian embedding corpus, token/giây, batch size, số lỗi/retry |
| Query embedding | Latency p50/p95/p99, token/query, tỷ lệ timeout và rate limit |
| Retrieval backend | Latency vector search, CPU/RAM, index size, số ứng viên |
| Storage | Số chiều vector, dung lượng vector và metadata, chi phí backup |
| Cost | Chi phí tạo corpus embeddings, chi phí query embeddings, chi phí hạ tầng |
| Reliability | Tỷ lệ request thành công, retry, lỗi provider và thời gian phục hồi |

Ước tính chi phí embedding:

\[
Cost_{total} = T_{corpus} \times P_{embed} + T_{queries} \times P_{embed} + Cost_{infra}
\]

Trong đó `T` là tổng token tính phí và `P_embed` là đơn giá trên mỗi token theo biểu giá của provider tại thời điểm đo. Nếu model có mức giá riêng theo batch, region hoặc loại input, cần tính đúng theo điều khoản thực tế. Không dùng một giá ước lượng cũ làm kết luận chi phí production.

Khi so sánh latency:

- Chạy warm-up trước khi đo.
- Phân biệt cold start, cache hit và steady state.
- Chạy nhiều vòng và báo median, p95 thay vì chỉ lấy một lần gọi.
- Giữ concurrency và vị trí mạng tương đương.
- Tách thời gian embedding query khỏi thời gian vector database search.
- Ghi nhận retry/rate limit vì chúng ảnh hưởng trực tiếp latency người dùng.

Nếu model A nhanh hơn vì endpoint ở cùng region còn model B phải đi qua mạng xa, báo cáo cần nêu rõ đó là khác biệt triển khai, không nhất thiết là tốc độ suy luận thuần của model.

## 12. Kiểm soát yếu tố gây nhiễu

Một số yếu tố có thể làm sai kết luận nếu không được ghi nhận:

**Task type hoặc input mode.** Một số provider yêu cầu phân biệt embedding cho document và embedding cho query. Cấu hình sai task type có thể làm giảm chất lượng đáng kể. Ghi rõ mode dùng cho từng model và áp dụng đúng cho hai phía.

**Dimensions.** Model có thể cho phép chọn output dimensions. Số chiều thấp hơn có thể giảm dung lượng và latency nhưng thay đổi chất lượng. Nếu mục tiêu là so sánh model mặc định, dùng cấu hình khuyến nghị của từng model; nếu mục tiêu là so sánh dimensions, tạo một thí nghiệm riêng.

**Tokenizer và giới hạn input.** Cùng một chunk có thể chiếm số token khác nhau ở các model. Kiểm tra giới hạn provider, tránh truncate âm thầm. Nếu phải thay chunking để phù hợp giới hạn một model, ghi nhận đó là một cấu hình hệ thống khác.

**ANN index.** HNSW/IVFFlat có thể tạo sai lệch recall riêng. Vòng đánh giá embedding nên dùng exact search hoặc đo ANN recall so với exact ground truth. Không tune index cho riêng một model rồi so kết quả với model khác dùng cấu hình chưa tune.

**Threshold.** Điểm similarity không nhất thiết có cùng phân phối giữa các model. Không dùng một threshold chung mà không hiệu chỉnh. So sánh ranking bằng top-k trước, sau đó tune threshold riêng trên development set và đánh giá trên test set.

**Cache và duplicate.** Cache query embedding có thể khiến một model có vẻ nhanh hơn nếu cache hit nhiều hơn. Dùng cùng chính sách cache và đo riêng cache hit/miss. Xử lý duplicate document thống nhất giữa các index.

**Thay đổi model version.** Provider có thể cập nhật model alias. Ghi model ID/version, thời điểm, dimensions, task type và response metadata nếu có; tránh chỉ lưu tên alias có thể trỏ sang model khác theo thời gian.

## 13. Phân tích kết quả theo nhóm truy vấn

Không chỉ xem điểm trung bình. Chia kết quả thành các lát cắt để tìm hiểu model nào phù hợp với trường hợp nào:

- Tiếng Việt thuần, tiếng Anh và câu hỏi pha ngôn ngữ.
- Truy vấn paraphrase so với truy vấn chứa đúng thuật ngữ.
- Câu hỏi ngắn so với câu hỏi dài.
- Nội dung kỹ thuật, mã lỗi, acronym và tên riêng.
- Tài liệu mới so với tài liệu cũ.
- Query có metadata filter và query không filter.
- Query có nhiều tài liệu liên quan và query chỉ có một tài liệu đúng.
- Query ngoài phạm vi corpus.

Ví dụ báo cáo theo nhóm:

| Nhóm query | Model A nDCG@10 | Model B nDCG@10 | Nhận xét |
|---|---:|---:|---|
| Tiếng Việt paraphrase | 0,78 | 0,84 | B tốt hơn |
| Thuật ngữ kỹ thuật | 0,86 | 0,82 | A tốt hơn |
| Việt-Anh pha trộn | 0,69 | 0,81 | B tốt hơn |
| Out-of-scope | Theo dõi tỷ lệ false positive | Theo dõi tỷ lệ false positive | Cần đánh giá threshold riêng |

Các con số trên chỉ minh họa cách trình bày. Khi báo cáo thực tế, luôn dùng kết quả đã chạy và ghi rõ số query trong từng nhóm.

## 14. Độ tin cậy thống kê

Chênh lệch nhỏ giữa hai model có thể đến từ tập query hữu hạn. Để tránh kết luận quá mức:

- Chạy cùng query trên cả hai model để tạo cặp kết quả so sánh.
- Tính chênh lệch metric theo từng query, không chỉ so sánh hai trung bình độc lập.
- Dùng paired bootstrap trên query IDs để ước lượng khoảng tin cậy của chênh lệch Recall@k, MRR hoặc nDCG@k.
- Báo cáo số query, khoảng tin cậy và mức cải thiện tuyệt đối/tương đối.
- Nếu test set nhỏ, coi kết quả là tín hiệu ban đầu và bổ sung query trước khi thay model production.

Ví dụ cách diễn giải:

> Model B tăng nDCG@10 thêm 0,025 so với A trên 500 query; khoảng tin cậy bootstrap 95% của chênh lệch là [0,010; 0,040]. Mức cải thiện tập trung ở nhóm query tiếng Việt paraphrase. Latency p95 tăng 12% và chi phí query embedding tăng 18%. Cần xác nhận mức cải thiện này đủ giá trị cho nghiệp vụ trước khi chuyển đổi.

Không coi p-value hoặc khoảng tin cậy là thay thế cho ý nghĩa nghiệp vụ. Một mức tăng metric có ý nghĩa thống kê vẫn có thể quá nhỏ để bù chi phí và độ phức tạp vận hành.

## 15. Chọn model theo ngưỡng và Pareto trade-off

Thay vì chỉ chọn model có metric cao nhất, xác định các ràng buộc tối thiểu:

| Tiêu chí | Ví dụ điều kiện chấp nhận |
|---|---|
| Chất lượng | nDCG@10 hoặc Recall@5 đạt ngưỡng nghiệp vụ |
| Latency | Query embedding + retrieval p95 trong SLA |
| Chi phí | Tổng chi phí ingest và query trong ngân sách |
| Reliability | Tỷ lệ lỗi và timeout dưới ngưỡng |
| Ngôn ngữ | Không có nhóm ngôn ngữ trọng yếu bị suy giảm nghiêm trọng |
| Vận hành | Có region, SLA, quota và quy trình rotation credentials phù hợp |

Một model bị trội hoàn toàn (dominance) nếu có model khác vừa chất lượng cao hơn hoặc bằng, vừa rẻ hơn hoặc bằng và nhanh hơn hoặc bằng, với ít nhất một tiêu chí tốt hơn. Các model còn lại tạo thành Pareto frontier. Từ frontier, chọn theo ưu tiên sản phẩm thay vì chỉ nhìn một con số.

Có thể áp dụng quy trình hai giai đoạn:

1. Loại model không đạt ràng buộc bắt buộc về chất lượng, latency, chi phí hoặc dữ liệu.
2. Trong các model còn lại, chọn model có trade-off tốt nhất theo metric chính và mức độ quan trọng của từng nhóm query.

Nếu một model chỉ cải thiện kết quả trên nhóm query hiếm nhưng làm chậm toàn bộ request, có thể cân nhắc dùng model đó cho một luồng chuyên biệt thay vì thay thế model mặc định cho toàn hệ thống.

## 16. Quy trình thực nghiệm từ đầu đến cuối

1. Chốt câu hỏi nghiên cứu, giả thuyết, metric chính và ngưỡng quyết định.
2. Tạo snapshot corpus, cố định cleaning, chunking, metadata và ID.
3. Tạo query set có nhãn relevance; chia development/test và xử lý bất đồng gán nhãn.
4. Ghi lại model ID, provider, dimensions, task type, tokenizer và giới hạn input của từng candidate.
5. Tạo vector store riêng cho mỗi model; embedding lại toàn bộ corpus bằng model tương ứng.
6. Chạy cùng query set qua đúng model/store; giữ topK, filter, distance metric và evaluator giống nhau.
7. Tính Precision@k, Recall@k, MRR, nDCG@k hoặc metric phù hợp; báo cáo theo nhóm query.
8. Đo ingestion time, query latency p50/p95, token usage, retry, cost và index/storage footprint.
9. Dùng exact search để tách chất lượng embedding khỏi ANN; sau đó đánh giá ANN settings riêng.
10. Ước lượng khoảng tin cậy của chênh lệch trên cùng query IDs và kiểm tra các trường hợp model thất bại.
11. Chọn model theo ràng buộc và Pareto trade-off; lưu cấu hình, dữ liệu, mã evaluator và kết quả để tái lập.
12. Trước khi rollout, chạy shadow/canary trên truy vấn thực đã được phép, theo dõi chất lượng và có kế hoạch quay lại model cũ.

## 17. Mẫu báo cáo thí nghiệm

Mỗi lần so sánh nên lưu một báo cáo có thể tái lập:

| Trường | Giá trị cần ghi |
|---|---|
| Experiment ID | Mã thí nghiệm duy nhất |
| Corpus version | Snapshot hoặc checksum corpus |
| Chunking config | Splitter, chunk size, overlap và phiên bản |
| Query set version | Số query, nhãn, development/test split |
| Model config | Provider, model ID/version, dimensions, task type |
| Vector store | Backend, version, collection/index và distance metric |
| Retrieval config | topK, filter, ANN/exact, query-time parameters |
| Quality metrics | Precision@k, Recall@k, MRR, nDCG@k, Hit Rate |
| Performance | Ingest time, latency p50/p95, throughput, error rate |
| Cost | Token ingest/query và chi phí ước tính theo biểu giá ngày chạy |
| Decision | Chọn, loại hoặc cần thử thêm; lý do và người phê duyệt |

Lưu cả raw ranked results theo query ID, không chỉ lưu số trung bình. Khi một metric thay đổi sau này, raw results giúp kiểm tra query nào gây ra chênh lệch và tránh phải gọi lại provider nếu dữ liệu kết quả đã đủ để tính lại.

## 18. Những lỗi thường gặp

| Hiện tượng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Model mới có điểm thấp bất thường | Query vector và document vector được tạo bằng hai model khác nhau | Tạo lại toàn bộ corpus index bằng đúng model/config |
| Kết quả model không thể so sánh | Corpus, chunking hoặc query set khác nhau | Dùng cùng snapshot và evaluator |
| Model có score cao nhưng tài liệu sai | Score scale khác nhau hoặc nhãn relevance chưa tốt | Đánh giá ranking bằng qrels, không dùng raw score làm chất lượng |
| Recall thấp do ANN | Index/query parameters không tương đương hoặc ANN bỏ sót ứng viên | So sánh bằng exact search trước, sau đó tune ANN riêng |
| Một ngôn ngữ có kết quả rất kém | Query set không đại diện hoặc model không phù hợp ngôn ngữ | Báo cáo theo nhóm ngôn ngữ và bổ sung query có nhãn |
| Chi phí thực tế cao hơn dự kiến | Chunk quá nhỏ, query dài, retry hoặc batch không hiệu quả | Đo token usage thực tế và phân tích ingestion/query riêng |
| Kết quả benchmark không tái lập | Model alias thay đổi, corpus hoặc index đã đổi | Pin model/version, lưu snapshot và cấu hình thí nghiệm |
| Threshold loại hết kết quả | Dùng threshold của model khác hoặc score semantics khác | Tune threshold trên development set cho từng model |
| Kết quả bị duplicate | Một source có nhiều chunk hoặc ID không ổn định | Quy định đánh giá theo chunk/source và xử lý duplicate thống nhất |

## 19. Kết luận thực hành

So sánh embedding model là một thí nghiệm truy xuất thông tin, không phải cuộc thi giữa các con số dimensions hay similarity score. Chất lượng phải được đo trên query set có nhãn và corpus đại diện; hiệu năng, chi phí và giới hạn vận hành phải được đo cùng lúc.

Giữ cố định dữ liệu, chunking, filter và evaluator; tạo index riêng cho từng model; truy vấn mỗi index bằng đúng model đã tạo nó; dùng exact search để cô lập chất lượng embedding trước khi tune ANN. Khi có kết quả theo từng nhóm query và khoảng tin cậy, nhóm phát triển mới có cơ sở chọn model phù hợp với nhu cầu của hệ thống Spring AI.

## Tài liệu tham khảo

- [Spring AI – Embeddings Model API](https://docs.spring.io/spring-ai/reference/api/embeddings.html)
- [Spring AI – Vector Store API](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [MTEB: Massive Text Embedding Benchmark](https://github.com/embeddings-benchmark/mteb)
- [BEIR: A Heterogeneous Benchmark for Zero-shot Evaluation of Information Retrieval Models](https://github.com/beir-cellar/beir)
- [Stanford IR Book – Evaluation in information retrieval](https://nlp.stanford.edu/IR-book/html/htmledition/evaluation-in-information-retrieval-1.html)
