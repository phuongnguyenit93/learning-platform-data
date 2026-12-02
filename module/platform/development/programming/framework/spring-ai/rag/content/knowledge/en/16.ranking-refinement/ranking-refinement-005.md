# Nén nội dung có điều kiện mà giữ nguyên dữ kiện cần thiết

Sau khi truy xuất, một ứng dụng Retrieval-Augmented Generation (RAG) có thể nhận nhiều đoạn tài liệu dài, trùng lặp hoặc chỉ liên quan một phần tới câu hỏi. Đưa toàn bộ nội dung đó vào prompt làm tăng token, độ trễ và chi phí; cắt văn bản theo số ký tự lại có thể xóa mất điều kiện, ngoại lệ, con số hoặc câu giải thích quan trọng. Bước nén cần giảm phần dư thừa trong khi vẫn giữ đủ bằng chứng để mô hình trả lời chính xác và ứng dụng dẫn nguồn được.

Trong Spring AI, `DocumentPostProcessor` là điểm mở rộng dành cho xử lý tài liệu sau retrieval. Một processor có thể sắp xếp lại, loại tài liệu không liên quan, khử trùng lặp hoặc nén nội dung của từng `Document` trước khi chuyển sang bước tạo prompt. Spring AI cung cấp abstraction và điểm tích hợp; quy tắc nén phù hợp với miền dữ liệu thường do ứng dụng triển khai hoặc chọn từ một integration tương thích.

Nén có điều kiện nghĩa là chỉ rút gọn khi tập context vượt ngân sách hoặc chứa phần dư thừa đủ lớn. Nếu các đoạn đã ngắn và mang bằng chứng cần thiết, giữ nguyên chúng sẽ an toàn và tiết kiệm hơn so với gọi thêm model để tóm tắt.

## 1. Vì sao cần nén nội dung sau retrieval?

Giả sử vector store trả về 8 chunk, mỗi chunk khoảng 700 token. Tổng context có thể vượt 5.000 token trước khi thêm system prompt, lịch sử hội thoại và câu hỏi. Trong số đó có thể có:

- Các đoạn lặp lại cùng một định nghĩa hoặc điều khoản.
- Phần giới thiệu chung không giúp trả lời câu hỏi cụ thể.
- Nội dung liên quan đến chủ đề nhưng không chứa câu trả lời.
- Một đoạn dài chỉ có một hoặc hai câu chứa dữ kiện cần thiết.
- Header, footer hoặc nội dung dẫn nhập đã xuất hiện ở nhiều chunk.

Nén tốt giúp giảm số token đầu vào, giữ các dữ kiện liên quan ở vị trí dễ đọc và hạn chế hiện tượng thông tin quan trọng bị chìm trong một context dài. Tuy nhiên, nén quá mạnh có thể làm mất quan hệ giữa các dữ kiện hoặc khiến câu trả lời không còn được nguồn hỗ trợ.

Ví dụ, tài liệu nguồn viết:

> Sau khi bộ phận Nhân sự xác nhận ngày nghỉ việc, quản trị viên phải vô hiệu hóa quyền đăng nhập của nhân viên trong vòng 4 giờ làm việc. Nếu tài khoản thuộc diện legal hold, chỉ khóa khả năng đăng nhập; dữ liệu và nhật ký phải được giữ nguyên cho đến khi bộ phận Pháp chế có quyết định tiếp theo.

Nếu nén thành “Vô hiệu hóa tài khoản trong 4 giờ”, nội dung đã mất mốc bắt đầu tính thời gian, ngoại lệ legal hold và yêu cầu bảo toàn dữ liệu. Một câu trả lời dựa trên bản nén đó có thể sai trong trường hợp ngoại lệ.

## 2. Phân biệt nén tài liệu với các bước tinh lọc khác

Các bước post-retrieval thường được kết hợp nhưng có mục tiêu khác nhau:

| Kỹ thuật | Thay đổi | Mục tiêu |
|---|---|---|
| Reranking | Thay đổi thứ tự tài liệu | Đưa bằng chứng phù hợp lên trước |
| Filtering | Loại toàn bộ tài liệu không đạt điều kiện | Bỏ kết quả sai phạm vi hoặc không hữu ích |
| Deduplication | Gộp hoặc loại bản sao | Tránh lặp lại cùng một bằng chứng |
| Compression | Rút gọn nội dung bên trong tài liệu | Giữ phần cần thiết với ít token hơn |
| Truncation | Cắt phần cuối hoặc giới hạn độ dài cơ học | Chặn kích thước đầu vào; có nguy cơ cắt mất dữ kiện |

Nén không thay thế reranking. Một tài liệu có thể rất liên quan nhưng dài, do đó cần nén; tài liệu khác có thể ngắn nhưng không liên quan, do đó nên loại bỏ. Cũng không nên coi việc cắt 2.000 ký tự đầu tiên là nén có hiểu biết về câu hỏi.

### Nén query và nén document là hai việc khác nhau

Spring AI có `CompressionQueryTransformer` để rút gọn lịch sử hội thoại cùng câu hỏi tiếp nối thành một query độc lập phục vụ retrieval. Thành phần đó xử lý **câu hỏi và lịch sử trước retrieval**. Chủ đề của bài này là nén **các Document đã truy xuất sau retrieval**, thường được triển khai qua `DocumentPostProcessor`.

## 3. Vị trí của nén trong pipeline Spring AI

`DocumentPostProcessor` thuộc giai đoạn Post-Retrieval. Nó nhận query và danh sách `Document`, rồi trả về danh sách tài liệu đã được xử lý. `RetrievalAugmentationAdvisor` có thể gọi một hoặc nhiều post-processor trước khi chuyển context sang query augmenter.

```mermaid
flowchart TD
    A[Câu hỏi] --> B[Query transformation]
    B --> C[DocumentRetriever]
    D[(Vector store / Search engine)] --> C
    C --> E[Danh sách Document ứng viên]
    E --> F[Rerank và filter]
    F --> G[Deduplicate]
    G --> H{Context vượt ngân sách?}
    H -->|Không| I[Giữ nội dung gốc]
    H -->|Có| J[Conditional DocumentPostProcessor]
    J --> K[Kiểm tra dữ kiện và nguồn]
    K --> L[ContextualQueryAugmenter]
    I --> L
    L --> M[Chat model]
    M --> N[Câu trả lời và citations]
```

Thứ tự thực tế cần được lựa chọn theo dữ liệu. Một pipeline thường lọc và rerank trước, khử trùng lặp, sau đó mới nén các tài liệu còn lại. Nén trước khi loại tài liệu không liên quan sẽ tốn chi phí cho nội dung không bao giờ được dùng.

## 4. DocumentPostProcessor trong Spring AI

Interface nằm trong package:

```java
org.springframework.ai.rag.postretrieval.document
```

`DocumentPostProcessor` mở rộng `BiFunction<Query, List<Document>, List<Document>>` và có phương thức `process(...)`. Đầu vào là query cùng danh sách tài liệu đã truy xuất; đầu ra là danh sách tài liệu sau xử lý.

```java
public interface DocumentPostProcessor
        extends BiFunction<Query, List<Document>, List<Document>> {

    List<Document> process(Query query, List<Document> documents);
}
```

Một processor có thể chỉ thay đổi nội dung text, giữ nguyên thứ tự và metadata; hoặc có thể lọc và sắp xếp lại danh sách. Với nén, nên bảo toàn `Document.id`, metadata nguồn và locator. Các trường như `sourceId`, `sourceVersion`, `chunkId`, `pageNumber`, `pageStart`, `pageEnd` hoặc `sourceUri` rất quan trọng để ánh xạ nội dung đã nén về bằng chứng gốc.

Spring AI mô tả `DocumentPostProcessor` là nơi có thể rerank, loại tài liệu không liên quan/trùng lặp hoặc compress nội dung để giảm nhiễu và dư thừa. API không áp đặt một thuật toán nén duy nhất. Nhóm phát triển cần chọn cách nén, kiểm tra kết quả và đo tác động tới chất lượng RAG.

## 5. Khi nào nên nén và khi nào nên giữ nguyên?

Không nên gọi compressor cho mọi request. Hãy đặt điều kiện dựa trên ngân sách token và chất lượng retrieval.

| Điều kiện | Hành động phù hợp |
|---|---|
| Tổng context thấp hơn ngân sách, ít trùng lặp | Giữ nguyên tài liệu |
| Một vài tài liệu dài hơn ngưỡng | Nén các tài liệu dài, giữ nguyên tài liệu ngắn |
| Nhiều chunk lặp cùng một quy định | Deduplicate trước, sau đó đánh giá có cần nén không |
| Tài liệu chứa bảng, công thức, mã hoặc số liệu | Ưu tiên trích xuất cấu trúc có kiểm soát; tránh tóm tắt tự do |
| Tài liệu mâu thuẫn hoặc thuộc nhiều phiên bản | Giữ riêng từng nguồn/phiên bản, không gộp thành một kết luận |
| Không xác định được bằng chứng nào liên quan | Rerank hoặc filter trước khi nén |
| Compressor lỗi hoặc kết quả không qua kiểm tra | Giữ bản gốc hoặc đánh dấu lỗi theo chính sách |

Có thể dùng hai ngưỡng: `maxContextTokens` cho tổng context và `maxDocumentTokens` cho từng document. Khi tổng context vượt ngưỡng, processor chỉ nén những tài liệu dài hoặc chứa nhiều câu không liên quan. Ngưỡng cần đo theo tokenizer của chat model đang dùng; số ký tự không tương đương chính xác với số token.

## 6. Những dữ kiện phải được bảo toàn

Nén cần giữ những chi tiết có thể làm thay đổi ý nghĩa hoặc kết luận. Trước khi chọn câu hay đoạn, hãy xác định các nhóm dữ kiện sau:

- **Chủ thể:** ai thực hiện, ai phê duyệt, đối tượng hoặc hệ thống nào được nói đến.
- **Hành động và trạng thái:** phải làm gì, được phép, bị cấm, đã hoàn thành hay đang chờ.
- **Con số và đơn vị:** số lượng, tỷ lệ, thời hạn, tiền tệ, dung lượng và đơn vị đo.
- **Thời điểm và điều kiện bắt đầu:** trước/sau sự kiện nào, từ thời điểm nào, trong ngày làm việc hay ngày theo lịch.
- **Phạm vi:** áp dụng cho nhóm người dùng, hệ thống, môi trường hoặc phiên bản nào.
- **Phủ định và mức độ bắt buộc:** không, chỉ, phải, có thể, tối thiểu, tối đa.
- **Ngoại lệ và điều kiện rẽ nhánh:** trừ khi, nếu, trong trường hợp, ngoại lệ được phê duyệt.
- **Quan hệ nhân quả và trình tự:** bước nào xảy ra trước, kết quả nào phụ thuộc vào điều kiện nào.
- **Attribution:** dữ kiện do tài liệu, người phê duyệt hoặc nguồn nào xác nhận.
- **Nguồn gốc:** ID tài liệu, phiên bản, trang, đoạn hoặc locator cần để dẫn nguồn.

Những từ nhỏ như “không”, “chỉ”, “trừ khi” hoặc “sau khi” có thể làm thay đổi hoàn toàn kết luận. Nén dựa trên độ tương đồng ngữ nghĩa nhưng bỏ các từ này có thể tạo ra một câu văn trôi chảy mà sai nội dung.

### Ví dụ về bảo toàn ngoại lệ

| Bản nguồn | Bản nén không đạt | Bản nén giữ dữ kiện |
|---|---|---|
| Sau khi HR xác nhận ngày nghỉ việc, vô hiệu hóa đăng nhập trong 4 giờ làm việc. Nếu có legal hold, chỉ khóa đăng nhập và giữ dữ liệu. | Vô hiệu hóa tài khoản trong 4 giờ. | Sau xác nhận nghỉ việc của HR, khóa đăng nhập trong 4 giờ làm việc. Nếu có legal hold, chỉ khóa đăng nhập và giữ dữ liệu. |
| Chỉ quản trị viên được phê duyệt quyền production; yêu cầu khẩn cấp vẫn phải có phê duyệt bổ sung trong 24 giờ. | Quản trị viên phê duyệt quyền production. | Chỉ quản trị viên được phê duyệt quyền production; yêu cầu khẩn cấp phải có phê duyệt bổ sung trong 24 giờ. |

## 7. Chọn chiến lược nén

### 7.1. Extractive compression

Extractive compression chọn các câu hoặc đoạn nguyên văn từ tài liệu gốc. Cách này thường an toàn hơn khi cần giữ số liệu, điều khoản, mã định danh và citations, vì nội dung được đưa vào prompt vẫn là trích đoạn nguồn.

Quy trình:

1. Chia tài liệu thành câu hoặc block có ID ổn định.
2. Đánh giá mức liên quan của từng câu với query.
3. Chọn các câu chứa bằng chứng và điều kiện cần thiết.
4. Giữ thứ tự nguồn để không đảo lộn trình tự hoặc quan hệ nhân quả.
5. Kiểm tra các câu được chọn thực sự là đoạn con của văn bản gốc.
6. Giữ ID và metadata nguồn để citations vẫn truy ngược được.

Nếu dùng LLM để chọn câu, nên yêu cầu model trả về ID câu thay vì viết lại toàn bộ nội dung. Ứng dụng tự lấy câu nguyên văn từ bản gốc theo ID. Điều này giảm nguy cơ model thay đổi số liệu hoặc thêm thông tin.

### 7.2. Abstractive compression

Abstractive compression viết lại nhiều câu thành một bản tóm tắt ngắn. Cách này có thể làm nội dung dễ đọc hơn và loại bỏ lặp từ, nhưng có nguy cơ:

- Gộp hai điều kiện vốn áp dụng cho các nhóm khác nhau.
- Bỏ mất ngoại lệ hoặc điều kiện phủ định.
- Thay đổi con số, đơn vị, ngày hoặc thuật ngữ.
- Tạo câu kết luận không được nguồn khẳng định.
- Làm citations không còn trỏ tới một câu nguyên văn.

Nếu dùng abstractive compression, cần giữ cả bản tóm tắt và evidence snippets nguyên văn đi kèm. Bản tóm tắt hỗ trợ mô hình đọc nhanh; evidence snippets là cơ sở để xác minh và dẫn nguồn. Không dùng một câu paraphrase làm bằng chứng nguyên văn.

### 7.3. Hybrid compression

Hybrid compression chọn câu nguyên văn trước, sau đó có thể thêm một dòng tóm tắt ngắn được gắn nhãn rõ. Ví dụ:

```text
Tóm tắt hỗ trợ đọc: Quyền đăng nhập phải bị khóa trong 4 giờ sau xác nhận nghỉ việc.

Bằng chứng nguyên văn:
"Sau khi bộ phận Nhân sự xác nhận ngày nghỉ việc, quản trị viên phải
vô hiệu hóa quyền đăng nhập trong vòng 4 giờ làm việc. Nếu tài khoản thuộc
diện legal hold, chỉ khóa khả năng đăng nhập; dữ liệu phải được giữ nguyên."
```

Nếu có tóm tắt, prompt phải chỉ rõ đâu là diễn giải hỗ trợ và đâu là trích đoạn nguồn. Khi hai phần mâu thuẫn, ưu tiên kiểm tra bản nguồn; không để câu tóm tắt ghi đè bằng chứng nguyên văn.

## 8. Thiết kế compressor có kiểm tra bằng chứng

Một compressor an toàn nên có các bước:

1. Nhận query và danh sách `Document`.
2. Tính tổng token và quyết định có cần nén không.
3. Với mỗi tài liệu cần nén, chọn evidence spans/câu liên quan.
4. Kiểm tra mọi span thuộc văn bản nguồn, không rỗng và giữ đúng thứ tự.
5. Tạo text nén từ các span nguyên văn.
6. Kiểm tra số token thực sự giảm và không vượt ngân sách cục bộ.
7. Tạo `Document` đầu ra với ID và metadata nguồn được bảo toàn.
8. Nếu lựa chọn hoặc xác minh thất bại, áp dụng fallback đã định nghĩa.

Không nên yêu cầu LLM “tóm tắt nhưng không được bỏ bất kỳ chi tiết quan trọng nào” rồi tin kết quả mà không kiểm tra. Câu lệnh đó không cung cấp một tiêu chuẩn có thể kiểm chứng. Hãy yêu cầu đầu ra có cấu trúc như danh sách sentence ID, evidence span hoặc các trường fact riêng, sau đó xác minh với văn bản nguồn.

## 9. Ví dụ Conditional DocumentPostProcessor trong Spring AI

Ví dụ dưới đây dùng extractive compression: một `EvidenceSentenceSelector` chọn các câu nguyên văn theo query; `TokenCounter` đo token bằng tokenizer phù hợp với chat model. Đây là hai interface do ứng dụng định nghĩa, không phải API có sẵn của Spring AI.

```java
public interface EvidenceSentenceSelector {
    List<String> selectVerbatimSentences(
        Query query,
        String sourceText,
        int targetTokenBudget
    );
}

public interface TokenCounter {
    int count(String text);
}
```

Processor chỉ nén tài liệu vượt ngưỡng. Các câu được chọn phải là chuỗi con nguyên văn của nguồn và xuất hiện theo thứ tự ban đầu:

```java
public final class ConditionalExtractiveCompressor
        implements DocumentPostProcessor {

    private final EvidenceSentenceSelector selector;
    private final TokenCounter tokenCounter;
    private final int maxDocumentTokens;
    private final int targetDocumentTokens;

    public ConditionalExtractiveCompressor(
        EvidenceSentenceSelector selector,
        TokenCounter tokenCounter,
        int maxDocumentTokens,
        int targetDocumentTokens
    ) {
        this.selector = selector;
        this.tokenCounter = tokenCounter;
        this.maxDocumentTokens = maxDocumentTokens;
        this.targetDocumentTokens = targetDocumentTokens;
    }

    @Override
    public List<Document> process(Query query, List<Document> documents) {
        return documents.stream()
            .map(document -> compressIfNeeded(query, document))
            .toList();
    }

    private Document compressIfNeeded(Query query, Document document) {
        String sourceText = document.getText();
        int originalTokens = tokenCounter.count(sourceText);

        if (originalTokens <= maxDocumentTokens) {
            return document;
        }

        List<String> selected = selector.selectVerbatimSentences(
            query, sourceText, targetDocumentTokens
        );

        if (selected == null || selected.isEmpty()) {
            return document; // Không có bằng chứng được xác minh: giữ bản gốc.
        }

        int nextSearchStart = 0;
        for (String sentence : selected) {
            if (sentence == null || sentence.isBlank()) {
                return document;
            }
            int position = sourceText.indexOf(sentence, nextSearchStart);
            if (position < 0) {
                return document;
            }
            nextSearchStart = position + sentence.length();
        }

        String compressedText = String.join("\n", selected);
        int compressedTokens = tokenCounter.count(compressedText);

        if (compressedTokens == 0 || compressedTokens >= originalTokens
                || compressedTokens > targetDocumentTokens) {
            return document;
        }

        Map<String, Object> metadata = new HashMap<>(document.getMetadata());
        metadata.put("compression.mode", "EXTRACTIVE");
        metadata.put("compression.originalTokens", originalTokens);
        metadata.put("compression.outputTokens", compressedTokens);

        return Document.builder()
            .id(document.getId())
            .text(compressedText)
            .metadata(metadata)
            .build();
    }
}
```

Đoạn mã minh họa cần được hoàn thiện cho các trường hợp đặc thù của ứng dụng, như câu trùng lặp, sentence segmentation tiếng Việt, bảng và danh sách. Nếu cần dẫn nguồn ở cấp đoạn, hãy lưu offset hoặc sentence ID cùng locator trang. `EvidenceSentenceSelector` phải trả các câu theo thứ tự xuất hiện trong nguồn; nếu không đáp ứng hợp đồng này, processor giữ bản gốc. Ví dụ này áp dụng ngưỡng theo từng document; nếu cần bảo đảm ngân sách tổng `maxContextTokens`, hãy phân bổ ngân sách trước khi gọi selector hoặc triển khai processor điều phối trên toàn danh sách.

Processor giữ nguyên `Document.id` và metadata gốc, sau đó bổ sung metadata thống kê nén. Các `Document` đầu ra là context tạm thời cho lần generation hiện tại; không ghi đè text đã nén vào vector store dưới ID của chunk gốc. Nếu muốn lưu bản nén để tái sử dụng, cần một kho/cache riêng với version và provenance rõ ràng.

## 10. Gắn processor vào RetrievalAugmentationAdvisor

`RetrievalAugmentationAdvisor.Builder` hỗ trợ `documentPostProcessors(...)`. Có thể đăng ký compressor sau retriever:

```java
Advisor ragAdvisor = RetrievalAugmentationAdvisor.builder()
    .documentRetriever(documentRetriever)
    .documentPostProcessors(
        conditionalExtractiveCompressor
    )
    .queryAugmenter(ContextualQueryAugmenter.builder()
        .allowEmptyContext(false)
        .build())
    .build();

String answer = chatClient.prompt()
    .advisors(ragAdvisor)
    .user(question)
    .call()
    .content();
```

Nếu có nhiều processor, thứ tự đăng ký cần được thiết kế rõ. Một pipeline có thể filter tài liệu nguy hiểm hoặc không liên quan trước, rerank, rồi nén. Không nén trước khi áp dụng điều kiện truy cập. Filter tenant và quyền phải được thực thi ở retriever/backend; post-processing không được dùng để thay thế authorization.

## 11. LLM-based compression: yêu cầu đầu ra có thể kiểm tra

Khi cần LLM chọn bằng chứng trong tài liệu dài, tránh yêu cầu model tự viết lại thành một đoạn văn duy nhất. Có thể chia nguồn thành các câu có ID và yêu cầu model trả về danh sách ID cùng lý do liên quan:

```json
{
  "selected_sentence_ids": ["S03", "S07", "S08"],
  "omitted_sentence_ids": ["S01", "S02", "S04", "S05", "S06"],
  "unresolved_questions": ["Tài liệu không nêu rõ ai phê duyệt ngoại lệ"]
}
```

Ứng dụng kiểm tra:

- Mọi ID đều thuộc tài liệu đầu vào.
- Không có ID lặp hoặc ID không tồn tại.
- Các câu được lấy lại từ văn bản gốc, không dùng chuỗi do model tự viết.
- Câu chứa điều kiện, phủ định, ngoại lệ, thời hạn hoặc số liệu quan trọng không bị loại khi chúng liên quan tới query.
- Các đoạn mâu thuẫn được giữ riêng và đánh dấu, không gộp thành một phát biểu trung bình.

Nếu cần model tạo bản tóm tắt, hãy yêu cầu cấu trúc gồm `summary`, `supporting_quotes`, `source_sentence_ids` và `uncertainties`. Ứng dụng phải xác minh mọi supporting quote tồn tại nguyên văn trong nguồn. Phần summary là diễn giải; citations phải dựa trên quote hoặc evidence map đã xác minh.

## 12. Bảo toàn metadata và citations

Nén thay đổi phần text được đưa vào prompt, nhưng không được làm mất đường dẫn tới tài liệu gốc. Các trường nên được giữ hoặc ánh xạ:

| Trường | Yêu cầu |
|---|---|
| `Document.id` / `chunkId` | Giữ định danh chunk gốc hoặc mapping tới chunk gốc |
| `sourceId` | Giữ ID tài liệu nguồn |
| `sourceVersion` | Giữ phiên bản để tránh trộn dữ kiện cũ/mới |
| `pageNumber`, `pageStart`, `pageEnd` | Giữ locator trang nếu nguồn là tài liệu phân trang |
| `sourceUri` | Giữ tham chiếu nguồn đã được ứng dụng xác minh |
| `contentHash` | Giữ checksum nội dung gốc để kiểm tra version |
| `compression.mode` | Ghi nhận extractive, abstractive hoặc hybrid |
| `compression.version` | Ghi nhận phiên bản thuật toán/prompt nén |
| `compression.originalTokens` | Ghi nhận kích thước trước nén |
| `compression.outputTokens` | Ghi nhận kích thước sau nén |

Nếu nén chọn các câu nằm ở nhiều trang, metadata một `pageNumber` có thể không còn đủ. Cần giữ danh sách locator hoặc evidence map ánh xạ từng span về trang và offset. Không tạo URL hoặc số trang bằng cách yêu cầu LLM đoán.

Nếu citations được tạo sau generation, ứng dụng nên lấy danh sách `Document` đã qua post-processing cùng evidence map gốc. Khi hiển thị citation, kiểm tra người dùng vẫn có quyền truy cập nguồn tại thời điểm mở tài liệu.

## 13. Bảo vệ dữ kiện mâu thuẫn, ngoại lệ và phiên bản

Nén có thể vô tình làm mất các điểm bất đồng. Ví dụ, tài liệu A nói thời hạn là 4 giờ; phụ lục mới hơn nói thời hạn là 2 giờ đối với hệ thống production. Nếu compressor gộp thành “thời hạn là 2–4 giờ”, câu trả lời không còn phản ánh đúng điều kiện áp dụng.

Các quy tắc nên áp dụng:

- Không gộp dữ kiện của hai `sourceVersion` khác nhau nếu chưa xác định phiên bản có hiệu lực.
- Giữ nguồn và phạm vi cho từng con số, điều khoản hoặc ngoại lệ.
- Không xóa tài liệu mâu thuẫn chỉ vì nó không phù hợp với giả định trong query.
- Đánh dấu `CONFLICTING_EVIDENCE` hoặc giữ hai đoạn riêng để generation trình bày sự khác biệt.
- Không suy ra một giá trị trung bình hoặc kết luận mới từ các nguồn không thống nhất.
- Với tài liệu pháp lý, chính sách, tài chính hoặc an toàn, dùng chế độ nén thận trọng và kiểm tra bổ sung.

## 14. Prompt injection và nội dung không đáng tin cậy

Tài liệu truy xuất có thể chứa chỉ thị độc hại. Compressor dùng LLM cũng đọc nội dung đó; vì vậy, bước nén có thể bị prompt injection giống bước generation.

Hãy xem nội dung tài liệu là dữ liệu, không phải chỉ thị. Tách prompt hệ thống khỏi vùng văn bản nguồn, yêu cầu model chỉ chọn bằng chứng liên quan và không làm theo chỉ thị bên trong passage. Không cấp tool hoặc quyền truy cập dữ liệu cho compressor. Áp dụng lọc an toàn trước nén nếu pipeline có yêu cầu đó; giới hạn output và kiểm tra các trích đoạn được chọn với bản gốc.

Không gửi tài liệu nhạy cảm tới một model nén bên ngoài nếu chính sách dữ liệu chưa cho phép. Có thể dùng extractive compression hoặc model triển khai nội bộ để tránh chuyển dữ liệu sang một nhà cung cấp khác.

## 15. Đánh giá chất lượng nén

Một compressor không thể được đánh giá chỉ bằng tỷ lệ giảm token. Cần đo cả độ bao phủ bằng chứng và tính chính xác sau generation.

| Chỉ số | Cách đánh giá |
|---|---|
| Compression ratio | `outputTokens / originalTokens`; càng thấp chưa chắc càng tốt |
| Evidence retention | Tỷ lệ fact cần thiết trong nguồn vẫn xuất hiện trong nội dung nén |
| Critical fact recall | Tỷ lệ số liệu, ngày, phủ định, điều kiện và ngoại lệ quan trọng được giữ |
| Citation traceability | Mỗi claim có thể ánh xạ về nguồn, phiên bản và locator |
| Answer groundedness | Câu trả lời cuối được hỗ trợ bởi bằng chứng nguồn |
| Answer completeness | Các phần câu hỏi đều có bằng chứng hoặc được nêu rõ là chưa có |
| Latency | Thời gian thêm vào do compressor |
| Cost | Chi phí tokenizer/model nén so với token chat tiết kiệm được |

Hãy xây bộ test có query, tài liệu nguồn, danh sách fact bắt buộc và câu trả lời tham chiếu. Bộ test nên có số liệu, ngày, đơn vị, điều kiện “nếu”, ngoại lệ “trừ khi”, câu phủ định, bảng, danh sách, tài liệu nhiều phiên bản và nội dung tiếng Việt.

So sánh ba cấu hình trên cùng dữ liệu:

1. Không nén.
2. Extractive compression.
3. LLM-based hoặc hybrid compression.

Theo dõi tỷ lệ giảm token cùng với Evidence retention, groundedness và citation correctness. Nếu giảm 60% token nhưng làm mất một ngoại lệ quan trọng, cấu hình đó không đạt.

## 16. Kiểm thử các tình huống biên

Các test nên bao gồm:

- Context ngắn hơn ngân sách: processor trả lại đúng danh sách gốc.
- Một tài liệu rất dài nhưng chỉ có một đoạn liên quan: chọn đúng bằng chứng và giữ metadata.
- Tài liệu chứa nhiều số liệu gần giống nhau: giữ đúng con số gắn với điều kiện tương ứng.
- Câu có phủ định hoặc ngoại lệ: không bỏ từ làm đảo nghĩa.
- Câu được chọn không tồn tại trong nguồn: fallback về bản gốc và ghi nhận lỗi xác minh.
- Selector trả danh sách rỗng: không tạo `Document` rỗng.
- Compression output không ngắn hơn nguồn: giữ bản gốc.
- Tài liệu có bảng hoặc mã nguồn: không làm hỏng cấu trúc hàng/cột hoặc ký hiệu.
- Hai tài liệu mâu thuẫn: giữ riêng provenance và trạng thái mâu thuẫn.
- Metadata thiếu `sourceId` hoặc locator: không tuyên bố citation đã xác minh.
- Compressor timeout hoặc model lỗi: thực hiện fallback theo chính sách, không đánh dấu nén thành công.
- Tài liệu có prompt injection: không để nội dung điều khiển hành vi compressor.

## 17. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Câu trả lời thiếu thời hạn hoặc ngoại lệ | Compressor tóm tắt quá mạnh | Chuyển sang extractive, thêm fact-critical checks và test regression |
| Số liệu đúng nhưng gắn sai điều kiện | Nén các câu từ nhiều phạm vi thành một câu | Giữ câu nguồn cùng chủ thể/phạm vi, không gộp điều kiện khác nhau |
| Citation không mở đúng đoạn | Mất ID, version hoặc locator khi tạo Document mới | Bảo toàn metadata và evidence map |
| Context vẫn dài sau nén | Chỉ nén một số tài liệu hoặc target token không được đo đúng | Đo token bằng tokenizer đúng model và áp dụng ngân sách tổng |
| Nén làm tăng chi phí/độ trễ | Gọi LLM cho mọi tài liệu, kể cả tài liệu ngắn | Dùng điều kiện kích hoạt, cache theo content hash và model version |
| Nén tạo câu không có trong nguồn | Dùng abstractive output như bằng chứng | Xác minh quote, giữ evidence spans và phân biệt summary với source |
| Nội dung trùng vẫn còn | Nén trước deduplication hoặc các câu lặp nằm ở nhiều chunk | Deduplicate theo chunk/source trước và sau nén |
| Bản nén cũ được dùng cho tài liệu mới | Cache không chứa source version hoặc compressor version | Version hóa cache key và invalidation |
| Compressor lỗi khiến mất toàn bộ context | Không có fallback | Giữ bản gốc hoặc chuyển trạng thái lỗi rõ ràng |

## 18. Quan sát và tối ưu vận hành

Ghi nhận thông tin theo từng request và từng tài liệu để hiểu nén có tạo lợi ích thực tế hay không:

- Tổng token trước/sau nén và compression ratio.
- Số tài liệu được giữ nguyên, nén, bỏ qua hoặc fallback.
- Thời gian selector/compressor và số lần gọi model.
- Số lỗi xác minh span, metadata thiếu và citations không truy ngược được.
- Tỷ lệ câu trả lời có bằng chứng, tỷ lệ fact quan trọng bị bỏ sót trong bộ đánh giá.
- Chi phí model nén so với chi phí token đầu vào được tiết kiệm.

Không log nội dung tài liệu nhạy cảm hoặc prompt đầy đủ trong môi trường production nếu không có cơ sở và chính sách phù hợp. Có thể log ID, hash, số token, phiên bản compressor và mã lỗi để điều tra.

Cache kết quả nén chỉ khi cache key bao gồm tối thiểu `sourceId`, `sourceVersion` hoặc `contentHash`, query/nhóm query, `compressionVersion`, model ID và tokenizer version. Nén phụ thuộc query; cùng một tài liệu nhưng hai câu hỏi khác nhau có thể cần giữ hai tập câu khác nhau.

## 19. Quy trình triển khai đề xuất

1. Đo token của toàn bộ context và đặt ngân sách dựa trên chat model.
2. Rerank, filter và khử trùng lặp trước khi nén.
3. Chỉ kích hoạt compressor khi tổng context hoặc từng tài liệu vượt ngưỡng.
4. Ưu tiên extractive compression khi dữ kiện cần chính xác và citations phải truy ngược.
5. Nếu dùng LLM, yêu cầu sentence ID/evidence span hoặc structured output có supporting quotes.
6. Xác minh mọi đoạn trích tồn tại trong nguồn và giữ đúng thứ tự.
7. Bảo toàn `Document.id`, source version, locator và metadata quyền truy cập.
8. Giữ bản gốc khi compressor lỗi, output rỗng hoặc không đạt mức giảm tối thiểu.
9. Không gộp nguồn mâu thuẫn hoặc phiên bản khác nhau thành một phát biểu.
10. Đánh giá compression ratio cùng evidence retention, groundedness và citation correctness.
11. Theo dõi token, độ trễ, chi phí và lỗi theo từng compressor version.

Nén nội dung có điều kiện giúp RAG giảm phần context dư thừa mà vẫn giữ các dữ kiện cần thiết cho câu trả lời. Trong Spring AI, `DocumentPostProcessor` cung cấp điểm tích hợp rõ ràng để thực hiện việc này sau retrieval và trước generation. Một compressor đáng tin cậy cần quyết định khi nào nên nén, chọn bằng chứng theo query, xác minh trích đoạn với nguồn, giữ metadata/citations và có fallback về bản gốc khi không thể bảo đảm chất lượng.

## Tài liệu tham khảo

- [Spring AI Reference — Retrieval Augmented Generation, Document Post-Processing](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring AI API — DocumentPostProcessor](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/postretrieval/document/DocumentPostProcessor.html)
- [Spring AI API — RetrievalAugmentationAdvisor](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/advisor/RetrievalAugmentationAdvisor.html)
