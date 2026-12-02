# So sánh truy xuất từ câu hỏi gốc với câu hỏi đã biến đổi

Trong ứng dụng **SPRING_AI_RAG**, query transformation có thể chuẩn hóa cách viết, làm rõ tham chiếu hội thoại, mở rộng từ đồng nghĩa hoặc phân rã một câu hỏi phức tạp thành nhiều truy vấn. Những thay đổi này chỉ có giá trị khi giúp hệ thống tìm được bằng chứng phù hợp hơn mà vẫn trả lời đúng mục đích ban đầu. Vì vậy, cần đo trực tiếp tác động của truy vấn đã biến đổi so với câu hỏi gốc trên cùng một tập tài liệu.

Một phép so sánh đáng tin cậy phải giữ cố định các yếu tố khác như chỉ mục, embedding model, bộ lọc, metric, top-k và cách đánh giá. Nếu đồng thời thay đổi query, chunking, embedding hoặc reranker, sẽ không thể xác định phần cải thiện đến từ biến đổi truy vấn hay từ thay đổi khác.

Bài học này hướng dẫn xây dựng benchmark theo cặp giữa câu hỏi gốc và câu hỏi đã biến đổi, đọc các chỉ số retrieval, kiểm tra ảnh hưởng đến câu trả lời cuối cùng và quyết định khi nào nên dùng transformation trong pipeline Spring AI.

## 1. Mục tiêu của phép so sánh

Giả sử người dùng hỏi:

“Còn production thì thời hạn lưu log là bao lâu?”

Trong hội thoại trước, người dùng đã nói về hệ thống thanh toán. Truy vấn viết lại có thể là:

“Thời hạn lưu nhật ký của hệ thống thanh toán trong môi trường production là bao lâu?”

Câu viết lại bổ sung ngữ cảnh đã được xác nhận và có thể giúp retrieval tìm tài liệu cụ thể hơn. Nhưng cũng có rủi ro: nếu hội thoại trước có nhiều hệ thống hoặc người dùng đã đổi chủ đề, việc thêm “hệ thống thanh toán” có thể làm sai phạm vi.

Benchmark cần trả lời các câu hỏi:

- Truy vấn đã biến đổi có tìm được nhiều bằng chứng đúng hơn không?
- Các bằng chứng quan trọng có được xếp ở vị trí cao hơn không?
- Có tăng kết quả nhiễu, sai đối tượng, sai phiên bản hoặc sai phạm vi không?
- Với câu hỏi vốn đã rõ, transformation có làm giảm chất lượng không?
- Câu trả lời cuối cùng có chính xác, đầy đủ và dẫn nguồn tốt hơn không?
- Mức cải thiện có xứng đáng với độ trễ, token và chi phí phát sinh không?

Không nên mặc định truy vấn đã biến đổi tốt hơn câu gốc. Câu gốc là baseline phản ánh đúng đầu vào của người dùng; transformation là một chiến lược cần được chứng minh bằng dữ liệu.

## 2. Thiết kế so sánh theo cặp

Với mỗi câu hỏi trong tập đánh giá, chạy retrieval ít nhất hai lần:

- **A — Original query:** sử dụng câu hỏi gốc sau các bước xử lý hình thức bắt buộc, không dùng rewriting hoặc expansion đang được đánh giá.
- **B — Transformed query:** sử dụng truy vấn đã qua kỹ thuật biến đổi cần thử, chẳng hạn query rewriting.

Hai lần chạy phải dùng cùng tập chunk, cùng phiên bản chỉ mục và cùng cấu hình retrieval. Khi so sánh riêng rewriting, không đưa thêm nhiều truy vấn expansion vào nhánh B. Nếu muốn đánh giá expansion, hãy tạo một thí nghiệm riêng vì số lượng truy vấn và cách hợp nhất kết quả cũng ảnh hưởng đến retrieval.

Có thể biểu diễn benchmark:

```mermaid
flowchart TD
    A["Tập câu hỏi và bằng chứng chuẩn"] --> B["Giữ nguyên câu hỏi gốc"]
    A --> C["Biến đổi câu hỏi"]
    B --> D["Retrieval A"]
    C --> E["Retrieval B"]
    D --> F["Đánh giá cùng bộ bằng chứng chuẩn"]
    E --> F
    F --> G["So sánh chỉ số theo từng câu hỏi"]
    G --> H["Đánh giá answer và chi phí nếu cần"]
```

So sánh theo cặp giúp giảm ảnh hưởng của độ khó khác nhau giữa các câu hỏi. Mỗi câu hỏi có kết quả A và B tương ứng, do đó có thể quan sát transformation đã cải thiện hoặc làm giảm kết quả ở chính câu hỏi đó.

### 2.1. Giữ cố định những yếu tố nào?

| Yếu tố | Cách kiểm soát |
|---|---|
| Corpus và tài liệu nguồn | Dùng cùng snapshot tài liệu |
| Chunking | Cùng chunk ID, kích thước, overlap và metadata |
| Embedding model | Cùng mô hình và phiên bản |
| Embedding profile | Cùng chuẩn hóa và cách tạo vector |
| Vector store/index | Cùng collection, index generation và metric |
| Metadata filter | Cùng tenant, quyền, phiên bản và phạm vi |
| Top-k | Dùng cùng giá trị trong lượt so sánh |
| Similarity threshold | Dùng cùng ngưỡng và cùng quy ước score |
| Reranker | Tắt ở cả hai nhánh hoặc dùng cùng cấu hình ở cả hai |
| Post-retrieval | Cùng deduplication, context selection và giới hạn |
| Bộ nhãn chuẩn | Cùng tập chunk hoặc bằng chứng được chấp nhận |
| Cách đo | Cùng công thức và cùng quy tắc xử lý kết quả rỗng |

Nếu mục tiêu là đo tác động của rewriting lên vector retrieval, có thể tắt reranker để thấy rõ tác động của query lên bước tìm kiếm ban đầu. Sau đó chạy một benchmark khác có reranker giống nhau ở cả hai nhánh để đánh giá pipeline hoàn chỉnh.

### 2.2. Lưu lại đầu ra transformation

Không chỉ lưu truy vấn cuối cùng. Mỗi mẫu nên có:

- Câu hỏi gốc.
- Ngữ cảnh hội thoại được phép sử dụng.
- Truy vấn đã chuẩn hóa.
- Truy vấn sau rewriting.
- Loại transformation và phiên bản transformer.
- Lý do biến đổi hoặc trạng thái giữ nguyên/yêu cầu làm rõ.
- Các trường ý định trước và sau biến đổi.

Lưu truy vấn đã biến đổi giúp tái lập benchmark. Nếu mỗi lần chạy lại gọi một chat model để rewrite, kết quả có thể thay đổi do model, prompt hoặc tính ngẫu nhiên. Khi đánh giá retrieval, hãy cố định đầu ra transformation của từng mẫu. Nếu muốn đánh giá độ ổn định của transformer, chạy lặp riêng và đo mức thay đổi giữa các lần.

## 3. Xây dựng tập đánh giá và bằng chứng chuẩn

Chất lượng phép so sánh phụ thuộc vào tập câu hỏi và nhãn bằng chứng. Một tập chỉ có những câu hỏi dễ, rõ ràng và luôn có đáp án sẽ không thể hiện được rủi ro của query transformation.

### 3.1. Mỗi câu hỏi cần có nhãn gì?

Một bản ghi đánh giá nên lưu:

| Trường | Ý nghĩa |
|---|---|
| `question_id` | ID ổn định của câu hỏi |
| `original_query` | Câu hỏi nguyên bản |
| `conversation_context` | Phần ngữ cảnh cần để hiểu câu hỏi phụ thuộc hội thoại |
| `transformed_query` | Truy vấn được biến đổi |
| `intent_label` | Loại yêu cầu như hỏi thông tin, so sánh, xác minh hoặc liệt kê |
| `required_constraints` | Phủ định, số liệu, thời gian, phiên bản, môi trường và điều kiện |
| `gold_evidence_ids` | Các chunk có thể hỗ trợ câu trả lời |
| `required_facets` | Các khía cạnh phải được tìm thấy cho câu hỏi nhiều phần |
| `answerable` | Có đủ bằng chứng trong corpus hay không |
| `expected_scope` | Tenant, sản phẩm, loại tài liệu hoặc phạm vi được phép |
| `reference_answer` | Đáp án chuẩn hoặc tiêu chí đánh giá |

Nhãn bằng chứng nên do người hiểu miền nghiệp vụ xác nhận. Có thể có nhiều chunk thay thế cùng hỗ trợ một nhận định; không nhất thiết chỉ có một ID duy nhất được xem là đúng.

### 3.2. Bao gồm nhiều loại câu hỏi

Tập benchmark nên có các nhóm:

- **Câu hỏi rõ ràng:** đủ đối tượng và phạm vi, không cần viết lại.
- **Câu hỏi phụ thuộc hội thoại:** dùng “nó”, “còn trường hợp kia”, “phiên bản đó”.
- **Câu hỏi có từ viết tắt hoặc lỗi gõ:** transformation có thể chuẩn hóa cách diễn đạt.
- **Câu hỏi dùng thuật ngữ khác tài liệu:** cần đồng nghĩa hoặc diễn đạt tương đương.
- **Câu hỏi nhiều điều kiện:** có phủ định, ngoại lệ, số liệu, đơn vị hoặc mốc thời gian.
- **Câu hỏi nhiều phần:** cần tìm bằng chứng từ nhiều mục hoặc nhiều tài liệu.
- **Câu hỏi mơ hồ:** cần làm rõ thay vì tự đoán.
- **Câu hỏi không có đáp án trong kho:** cần nhận biết thiếu bằng chứng.
- **Câu hỏi có tài liệu gần nghĩa nhưng sai phạm vi:** khác tenant, môi trường, đối tượng hoặc phiên bản.

Nên phân nhóm kết quả theo loại câu hỏi. Query rewriting có thể rất hữu ích cho câu hỏi phụ thuộc hội thoại nhưng không cần thiết với câu hỏi đã rõ. Một điểm trung bình trên toàn tập có thể che khuất hai xu hướng trái ngược này.

### 3.3. Xác định bằng chứng chuẩn cho câu hỏi nhiều phần

Ví dụ câu hỏi “So sánh thời hạn lưu log của production và staging, đồng thời nêu ngoại lệ cho dữ liệu khách hàng” có ba khía cạnh:

1. Thời hạn lưu log production.
2. Thời hạn lưu log staging.
3. Ngoại lệ đối với dữ liệu khách hàng.

Có thể gán một tập chunk bằng chứng cho từng khía cạnh. Khi đánh giá, ngoài việc có ít nhất một chunk đúng trong top-k, cần kiểm tra tỷ lệ khía cạnh được phủ. Một truy vấn đã biến đổi tìm được tài liệu production nhưng bỏ sót staging và ngoại lệ vẫn chưa đáp ứng đầy đủ câu hỏi.

## 4. Các chỉ số đánh giá retrieval

Không có một chỉ số đơn lẻ phản ánh toàn bộ chất lượng. Cần đo khả năng tìm thấy bằng chứng, tỷ lệ kết quả hữu ích và thứ tự xuất hiện.

### 4.1. Recall@k

Recall@k đo tỷ lệ bằng chứng chuẩn được tìm thấy trong top-k:

```text
Recall@k = số bằng chứng chuẩn xuất hiện trong top-k
           / tổng số bằng chứng chuẩn
```

Ví dụ, một câu hỏi có 4 chunk được gán là bằng chứng chấp nhận được. Nếu top-5 tìm thấy 3 chunk thì Recall@5 là 3/4 = 0,75.

Với câu hỏi có nhiều tập bằng chứng thay thế, cần xác định công thức phù hợp: đo tỷ lệ chunk chuẩn được tìm thấy, hoặc đo tỷ lệ câu hỏi có ít nhất một bằng chứng đủ để trả lời. Không trộn hai cách tính trong cùng một báo cáo.

### 4.2. Precision@k

Precision@k đo tỷ lệ kết quả trong top-k được đánh giá là liên quan:

```text
Precision@k = số kết quả liên quan trong top-k
              / số kết quả thực tế được trả về
```

Nếu hệ thống chỉ trả 3 kết quả và cả 3 đều liên quan, Precision@5 theo mẫu số số kết quả thực tế là 1,0. Một số benchmark định nghĩa mẫu số luôn là k; cần chọn và ghi rõ quy ước. Khi top-k có thể trả ít hơn k kết quả do threshold, báo cáo nên nêu rõ cách tính để so sánh công bằng.

### 4.3. MRR

Mean Reciprocal Rank (MRR) đánh giá vị trí của kết quả đúng đầu tiên:

```text
Reciprocal Rank = 1 / rank của kết quả đúng đầu tiên
MRR = trung bình Reciprocal Rank trên các câu hỏi
```

Nếu bằng chứng đầu tiên xuất hiện ở vị trí 1, reciprocal rank bằng 1. Nếu ở vị trí 4, giá trị bằng 0,25. MRR hữu ích khi ứng dụng thường cần một đoạn trả lời trực tiếp, nhưng không mô tả đầy đủ mức độ bao phủ nhiều bằng chứng.

### 4.4. nDCG

Normalized Discounted Cumulative Gain (nDCG) đánh giá chất lượng xếp hạng, có thể dùng mức độ liên quan theo nhiều cấp. Kết quả liên quan cao ở vị trí đầu đóng góp nhiều hơn kết quả ở vị trí thấp.

nDCG phù hợp khi chunk có mức độ hữu ích khác nhau, chẳng hạn:

- 3: trực tiếp hỗ trợ kết luận.
- 2: chứa điều kiện hoặc bằng chứng bổ sung quan trọng.
- 1: liên quan chủ đề nhưng chỉ hỗ trợ gián tiếp.
- 0: không liên quan hoặc sai phạm vi.

Cần thống nhất hướng dẫn gán nhãn giữa những người đánh giá. Không gán relevance cao chỉ vì đoạn có nhiều từ khóa giống câu hỏi.

### 4.5. Evidence coverage và scope error

Với câu hỏi nhiều phần, bổ sung các chỉ số:

- **Facet coverage:** tỷ lệ khía cạnh bắt buộc có bằng chứng trong tập kết quả.
- **Answerable question hit rate:** tỷ lệ câu hỏi có thể trả lời mà retrieval tìm được ít nhất một tập bằng chứng đủ.
- **Wrong-scope rate:** tỷ lệ kết quả sai đối tượng, tenant, môi trường hoặc phiên bản.
- **Stale evidence rate:** tỷ lệ kết quả từ tài liệu đã hết hiệu lực.
- **No-answer retrieval behavior:** tỷ lệ câu hỏi không có đáp án nhưng vẫn tạo ra tập kết quả dễ gây hiểu nhầm.

Các chỉ số này giúp phát hiện trường hợp truy vấn đã biến đổi làm tăng điểm liên quan tổng quát nhưng giảm tính chính xác theo phạm vi.

## 5. Đo mức thay đổi giữa hai nhánh

Với mỗi câu hỏi, tính chỉ số cho nhánh A và nhánh B, sau đó lấy chênh lệch:

```text
Delta(metric) = metric(transformed) - metric(original)
```

Ví dụ:

| Câu hỏi | Recall@5 gốc | Recall@5 biến đổi | Delta |
|---|---:|---:|---:|
| Q-001 | 0,50 | 1,00 | +0,50 |
| Q-002 | 1,00 | 1,00 | 0,00 |
| Q-003 | 0,75 | 0,50 | -0,25 |
| Q-004 | 0,00 | 0,50 | +0,50 |

Bảng này cho thấy transformation có thể giúp một số câu hỏi và làm giảm chất lượng ở câu hỏi khác. Cần xem từng trường hợp giảm, nhất là khi nguyên nhân liên quan đến mất phủ định, điều kiện, đối tượng hoặc phiên bản.

Báo cáo nên có:

- Điểm trung bình và trung vị của từng nhánh.
- Delta trung bình và phân bố delta theo câu hỏi.
- Tỷ lệ câu hỏi cải thiện, không đổi và suy giảm.
- Kết quả theo từng nhóm câu hỏi.
- Số trường hợp lỗi nghiêm trọng do sai phạm vi hoặc thay đổi ý định.
- Khoảng tin cậy nếu tập đủ lớn và cách lấy mẫu phù hợp.

Khi so sánh thống kê, ưu tiên phương pháp paired vì hai kết quả đến từ cùng câu hỏi. Có thể dùng bootstrap theo đơn vị câu hỏi để ước lượng khoảng tin cậy cho delta. Không coi các chunk trong cùng một câu hỏi là những quan sát độc lập nếu chúng phụ thuộc cùng truy vấn.

## 6. Đánh giá bảo toàn ý định trước khi đánh giá retrieval

Một truy vấn viết lại có thể cải thiện Recall@k nhưng vẫn sai nếu nó tìm được tài liệu cho một ý định đã bị thay đổi. Vì vậy, benchmark nên có một cổng đánh giá semantic preservation trước hoặc song song với retrieval.

Kiểm tra các trường:

| Trường ý nghĩa | Điều cần so sánh |
|---|---|
| Intent | Hỏi, so sánh, xác minh, liệt kê hay giải thích |
| Entity | Đúng sản phẩm, loại dữ liệu, hệ thống hoặc đối tượng |
| Polarity | Phủ định/khẳng định |
| Condition | Điều kiện và ngoại lệ |
| Scope | Tenant, môi trường, nhóm người dùng và phạm vi tài liệu |
| Temporal | Ngày, khoảng thời gian, quan hệ trước/sau |
| Numeric | Số, đơn vị, giới hạn và toán tử |
| Version | Phiên bản phần mềm hoặc tài liệu |
| Output requirement | Bảng, danh sách, câu trả lời ngắn hoặc định dạng khác |

Có thể tính tỷ lệ bảo toàn theo từng trường. Tuy nhiên, các lỗi nghiêm trọng như đổi tenant, bỏ phủ định hoặc thay đổi giới hạn phải được báo riêng và có thể được xem là điều kiện loại truy vấn đã biến đổi khỏi benchmark sử dụng.

Một mô hình rewriting không nên được thưởng chỉ vì nó tìm được nhiều kết quả hơn sau khi vô tình mở rộng phạm vi. Retrieval quality và intent preservation là hai điều kiện cùng cần đạt.

## 7. Đánh giá câu trả lời cuối cùng

Retrieval là một phần của pipeline. Để xác định transformation có cải thiện trải nghiệm thực tế, cần chạy thêm một đánh giá end-to-end.

Với mỗi câu hỏi, dùng kết quả retrieval tương ứng của A và B, sau đó giữ nguyên:

- Chat model và phiên bản.
- System prompt và template.
- Cách sắp xếp bằng chứng.
- Ngân sách context và chính sách cắt/nén.
- Cơ chế citation mapping và validation.
- Tham số generation, bao gồm temperature nếu có.
- Chính sách từ chối khi thiếu bằng chứng.

Đo các tiêu chí:

| Tiêu chí | Câu hỏi đánh giá |
|---|---|
| Correctness | Câu trả lời có đúng theo đáp án chuẩn không? |
| Groundedness | Các nhận định có được bằng chứng hỗ trợ không? |
| Completeness | Có đủ các khía cạnh, điều kiện và ngoại lệ không? |
| Citation accuracy | Trích dẫn có đúng nguồn và hỗ trợ nhận định không? |
| Abstention quality | Có từ chối đúng khi không đủ bằng chứng không? |
| User task success | Câu trả lời có đáp ứng loại yêu cầu và định dạng mong muốn không? |

Nếu nhánh B có Recall@k cao hơn nhưng answer correctness thấp hơn, cần xem lại việc chọn context, thứ tự chunk, nguồn mâu thuẫn hoặc prompt. Nếu retrieval không đổi nhưng câu trả lời đổi, có thể có biến số generation chưa được giữ cố định.

Đối với câu hỏi không có đáp án, đánh giá xem cả hai nhánh có nhận biết thiếu bằng chứng hay không. Không thưởng cho câu trả lời đoán đúng tình cờ nếu không có nguồn hỗ trợ.

## 8. Ví dụ benchmark bằng Java và Spring AI

Spring AI cung cấp `VectorStore` và `SearchRequest` để truy vấn tài liệu. Có thể dùng cùng một hàm retrieval cho hai chuỗi truy vấn nhằm giảm khác biệt trong cách cấu hình.

### 8.1. Định nghĩa mẫu benchmark

Các record dưới đây do ứng dụng định nghĩa:

```java
public record RetrievalCase(
        String questionId,
        String originalQuery,
        String transformedQuery,
        Set<String> goldChunkIds,
        Map<String, Set<String>> requiredFacets,
        boolean answerable) {
}

public record RetrievalRun(
        String questionId,
        String variant,
        List<Document> results,
        long latencyMillis) {
}
```

`goldChunkIds` chứa các chunk được người đánh giá xác nhận. `requiredFacets` cho phép kiểm tra câu hỏi nhiều phần, ví dụ mỗi khía cạnh cần một hoặc nhiều chunk hỗ trợ.

### 8.2. Chạy hai truy vấn với cấu hình giống nhau

```java
public RetrievalRun retrieve(
        RetrievalCase testCase,
        String variant,
        String query,
        VectorStore vectorStore) {

    long startedAt = System.nanoTime();

    SearchRequest request = SearchRequest.builder()
            .query(query)
            .topK(10)
            .build();

    List<Document> results =
            vectorStore.similaritySearch(request);

    long latencyMillis =
            (System.nanoTime() - startedAt) / 1_000_000;

    return new RetrievalRun(
            testCase.questionId(),
            variant,
            results,
            latencyMillis);
}
```

Chạy baseline và transformed:

```java
RetrievalRun originalRun = retrieve(
        testCase,
        "original",
        testCase.originalQuery(),
        vectorStore);

RetrievalRun transformedRun = retrieve(
        testCase,
        "transformed",
        testCase.transformedQuery(),
        vectorStore);
```

Ví dụ trên cố ý giữ top-k như nhau. Nếu hệ thống cần filter, metric hoặc threshold, hãy bổ sung cùng một cấu hình vào cả hai nhánh. Tên phương thức và cách biểu diễn filter/score có thể thay đổi theo phiên bản Spring AI và vector store.

Trong benchmark thực tế, không nên gọi hai nhánh theo thứ tự cố định nếu hệ thống chịu ảnh hưởng tải hoặc cache. Có thể đảo thứ tự theo mẫu hoặc chạy trong điều kiện tải được kiểm soát, ghi nhận cache state và độ trễ. Nếu cần so sánh chính xác, lưu kết quả thô và cấu hình của mỗi lần chạy.

### 8.3. Tính Recall@k minh họa

```java
static double recallAtK(
        List<Document> results,
        Set<String> goldChunkIds,
        int k) {

    if (goldChunkIds.isEmpty()) {
        return 0.0;
    }

    Set<String> retrievedIds = results.stream()
            .limit(k)
            .map(Document::getId)
            .collect(Collectors.toSet());

    long hits = goldChunkIds.stream()
            .filter(retrievedIds::contains)
            .count();

    return (double) hits / goldChunkIds.size();
}
```

Hàm minh họa giả định mỗi câu hỏi có một tập ID chunk chuẩn và ID của `Document` ổn định. Nếu nhiều nhóm chunk thay thế có thể trả lời cùng câu hỏi, cần điều chỉnh hàm đánh giá theo nhãn thay thế thay vì coi mọi chunk chuẩn là bắt buộc.

### 8.4. Lưu kết quả có thể tái lập

Mỗi lần chạy nên lưu:

- Benchmark run ID.
- Question ID và variant.
- Query text hoặc tham chiếu an toàn đến query.
- Retriever configuration và index generation.
- Danh sách document/chunk ID theo thứ tự.
- Score và metric nếu adapter cung cấp.
- Latency, số kết quả và lỗi.
- Phiên bản transformer, embedding model và vector store.

Các ví dụ trên minh họa cách tổ chức benchmark, không phải bộ mã hoàn chỉnh cho mọi adapter. API lấy score, filter expression và SearchRequest cần đối chiếu với phiên bản Spring AI cụ thể. Nếu vector store trả score theo quy ước riêng, lưu cả tên metric và chiều xếp hạng để tránh diễn giải nhầm.

## 9. Kiểm soát sai lệch trong benchmark

Một benchmark tốt cần hạn chế các yếu tố làm kết quả không công bằng.

### 9.1. Tránh rò rỉ tập đánh giá

Không dùng cùng các câu hỏi kiểm thử để liên tục điều chỉnh prompt rewriting rồi báo cáo chính tập đó như kết quả cuối cùng. Chia dữ liệu thành:

- **Development set:** dùng để thiết kế và điều chỉnh transformation.
- **Validation set:** dùng để chọn cấu hình.
- **Test set:** giữ riêng để đánh giá cuối cùng.

Khi tài liệu thay đổi, ghi rõ snapshot corpus. Không để nhãn bằng chứng được tạo từ một phiên bản nhưng retrieval chạy trên một snapshot khác mà không ghi nhận.

### 9.2. Tránh thay đổi nhiều biến cùng lúc

Nếu nhánh B dùng query rewrite, top-k lớn hơn và reranker mới, không thể kết luận cải thiện đến từ rewrite. Hãy tách thí nghiệm:

1. Original query so với normalized query.
2. Normalized query so với rewritten query.
3. Rewritten query đơn lẻ so với query expansion.
4. Có và không có reranker, với query đã cố định.

Cách tách này cho biết mỗi kỹ thuật đóng góp bao nhiêu và chi phí đi kèm.

### 9.3. Kiểm soát tính ngẫu nhiên và cache

Chat model dùng để viết lại có thể tạo kết quả khác nhau giữa các lần. Lưu output rewriting và model/prompt version. Khi đánh giá retrieval, sử dụng chính output đã lưu.

Cache cũng có thể làm thay đổi độ trễ. Nếu đo latency, quyết định rõ đo cold cache hay warm cache và áp dụng cùng quy tắc cho cả hai nhánh. Không so sánh một nhánh có cache với nhánh còn lại không có cache.

### 9.4. Đánh giá theo nhóm, không chỉ điểm trung bình

Báo cáo kết quả theo loại câu hỏi, ngôn ngữ, độ dài, mức mơ hồ, số điều kiện và khả năng trả lời. Một transformation có thể cải thiện truy vấn ngắn phụ thuộc hội thoại nhưng làm giảm truy vấn kỹ thuật chứa mã định danh.

Cần xem xét riêng các trường hợp:

- Mất phủ định hoặc thay đổi điều kiện.
- Thay đổi con số, ngày tháng hoặc phiên bản.
- Thêm đối tượng không được xác nhận.
- Truy xuất tài liệu sai tenant hoặc quyền.
- Câu hỏi không có đáp án nhưng transformation tạo ra tiền đề giả.

Một lỗi bảo mật hoặc thay đổi ý định nghiêm trọng không nên bị che khuất bởi điểm Recall@k trung bình tăng.

## 10. Đọc kết quả và quyết định có bật transformation

Có thể phân loại kết quả:

| Kết quả quan sát | Diễn giải | Quyết định gợi ý |
|---|---|---|
| Recall, ranking và answer quality đều tăng; không có lỗi ý định | Transformation có lợi trên nhóm này | Có thể bật cho nhóm câu hỏi tương ứng |
| Recall tăng nhưng Precision giảm mạnh | Tìm được thêm bằng chứng nhưng nhiều nhiễu | Điều chỉnh rewrite, filter hoặc post-retrieval |
| Retrieval tốt hơn nhưng answer quality không tăng | Context hoặc generation chưa tận dụng bằng chứng | Kiểm tra context assembly, prompt và citation |
| Chỉ câu hỏi phụ thuộc hội thoại được cải thiện | Lợi ích có điều kiện theo loại câu hỏi | Chỉ rewrite khi phát hiện tham chiếu cần giải quyết |
| Câu hỏi rõ bị suy giảm | Transformation không cần thiết hoặc làm lệch truy vấn | Giữ nguyên câu gốc với nhóm này |
| Có lỗi phủ định, phạm vi hoặc quyền | Rủi ro nghiêm trọng | Không chấp nhận nhánh biến đổi gây lỗi |
| Chất lượng tương đương nhưng độ trễ/chi phí tăng | Lợi ích không bù chi phí | Giữ baseline hoặc dùng có điều kiện |

Không nhất thiết phải bật transformation cho mọi request. Có thể dùng bộ phân loại nhẹ hoặc quy tắc xác định để phát hiện câu hỏi phụ thuộc hội thoại, lỗi định dạng hoặc nhiều khía cạnh. Với câu hỏi đã rõ, gửi nguyên văn thường tiết kiệm hơn và tránh nguy cơ biến đổi không cần thiết.

## 11. Theo dõi sau khi triển khai

Chất lượng benchmark ngoại tuyến có thể khác với dữ liệu thực tế. Sau khi triển khai, cần theo dõi các chỉ số vận hành và định kỳ lấy mẫu để đánh giá chất lượng.

Nên theo dõi:

- Tỷ lệ request được rewrite, normalize, expand hoặc giữ nguyên.
- Tỷ lệ transformation bị từ chối do thay đổi intent.
- Tỷ lệ người dùng phải sửa lại câu hỏi hoặc hỏi lại.
- Phân bố số chunk, score, Recall@k trên tập đánh giá định kỳ.
- Tỷ lệ câu trả lời có citation hợp lệ.
- Tỷ lệ thiếu bằng chứng và từ chối.
- Latency, token và chi phí phát sinh do transformation.
- Lỗi theo nhóm câu hỏi, ngôn ngữ và miền nghiệp vụ.

Không cần lưu toàn bộ nội dung câu hỏi hoặc tài liệu nhạy cảm trong telemetry. Có thể dùng ID, hash hoặc bản ghi đã che dữ liệu, cùng chính sách quyền truy cập và thời hạn lưu phù hợp.

Khi thay chat model, prompt, từ điển thuật ngữ, embedding model hoặc corpus, cần chạy lại benchmark. Kết quả cũ không bảo đảm transformer vẫn hoạt động tốt với dữ liệu và phân phối câu hỏi mới.

## 12. Checklist benchmark truy xuất từ câu hỏi gốc và câu hỏi đã biến đổi

- [ ] Có tập câu hỏi đại diện gồm câu hỏi rõ, mơ hồ, phụ thuộc hội thoại và không có đáp án.
- [ ] Mỗi câu hỏi có nhãn bằng chứng chuẩn và các khía cạnh bắt buộc.
- [ ] Đầu ra transformation được lưu để tái lập.
- [ ] Hai nhánh dùng cùng corpus, index, embedding, filter, metric và top-k.
- [ ] Reranker và post-retrieval được giữ giống nhau hoặc đánh giá riêng.
- [ ] Có Recall@k, Precision@k, MRR và nDCG theo quy ước đã ghi.
- [ ] Có đo facet coverage, wrong-scope rate và stale evidence rate.
- [ ] Có kiểm tra bảo toàn intent, phủ định, số liệu và điều kiện.
- [ ] Có đánh giá answer correctness, groundedness, completeness và citation accuracy.
- [ ] Có đo latency, token và chi phí cho từng nhánh.
- [ ] Kết quả được phân tích theo nhóm câu hỏi và theo cặp.
- [ ] Test set được giữ riêng và benchmark có thể tái lập.
- [ ] Không có lỗi nghiêm trọng về tenant, quyền truy cập hoặc thay đổi ý định.

So sánh truy xuất từ câu hỏi gốc với câu hỏi đã biến đổi giúp xác định liệu query transformation có thực sự cải thiện chất lượng bằng chứng. Khi benchmark theo cặp, giữ cố định các yếu tố khác, kiểm tra ý định và đánh giá cả câu trả lời cuối cùng, nhóm phát triển có thể quyết định dùng transformation ở đúng nơi nó tạo lợi ích, đồng thời kiểm soát chi phí và tránh thay đổi ý nghĩa câu hỏi của người dùng.
