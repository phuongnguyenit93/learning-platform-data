# Kiểm tra trực tiếp đoạn truy xuất trước khi gọi mô hình sinh

Trong ứng dụng Retrieval-Augmented Generation (RAG), mô hình ngôn ngữ chỉ có thể tạo câu trả lời có căn cứ nếu bước truy xuất cung cấp đúng bằng chứng. Một câu trả lời sai đôi khi bắt nguồn từ prompt hoặc mô hình sinh, nhưng cũng có thể do reader trích xuất thiếu nội dung, chunking tách mất điều kiện, embedding không phù hợp, filter sai hoặc vector store trả về những đoạn chỉ gần chủ đề.

Vì vậy, trước khi gọi mô hình sinh, cần có khả năng quan sát trực tiếp những đoạn mà retriever tìm được. Hãy xem câu hỏi thực tế, filter đã áp dụng, danh sách `Document` trả về, nội dung từng đoạn, metadata nguồn và điểm xếp hạng nếu backend cung cấp. Bước này giúp xác định hệ thống đã tìm đúng bằng chứng hay chưa, đồng thời tránh tiêu tốn token và chi phí generation cho một tập ngữ cảnh không đạt yêu cầu.

Spring AI cho phép gọi `VectorStore` trực tiếp để thực hiện similarity search. Đây là cách thuận tiện để kiểm tra retrieval độc lập với `ChatClient` hoặc advisor kết hợp retrieval và generation. Bài học này hướng dẫn cách tạo một luồng kiểm tra, đọc kết quả có hệ thống, nhận biết các tín hiệu xếp hạng, điều chỉnh `topK` và ngưỡng tương đồng, kiểm tra filter quyền truy cập và quyết định khi nào mới chuyển các đoạn đã xác minh sang mô hình sinh.

## 1. Tách retrieval khỏi generation để tìm đúng nguyên nhân

Một pipeline RAG cơ bản có thể được nhìn thành hai phần:

- **Retrieval:** nhận câu hỏi, tạo embedding cho truy vấn, tìm các chunk trong vector store, áp dụng filter và xếp hạng kết quả.
- **Generation:** tổ chức các chunk thành context, ghép prompt và gọi mô hình ngôn ngữ để tạo câu trả lời.

Khi kiểm tra trực tiếp retrieval, ứng dụng vẫn có thể gọi embedding model để biến câu hỏi thành vector. Điều cần tách riêng là lời gọi mô hình sinh (chat/generative model). Mục tiêu là biết chính xác những đoạn nào sẽ được đưa vào prompt trước khi phát sinh chi phí generation.

```mermaid
flowchart TD
    Q[Câu hỏi người dùng] --> N[Chuẩn hóa hoặc viết lại truy vấn]
    N --> F[Xác định filter quyền truy cập]
    F --> E[Embedding truy vấn]
    E --> V[VectorStore similarity search]
    V --> R[Danh sách Document truy xuất]
    R --> I[Kiểm tra text, metadata và xếp hạng]
    I --> D{Bằng chứng đủ phù hợp?}
    D -->|Chưa| T[Điều tra retrieval và điều chỉnh]
    T --> N
    D -->|Đạt| C[Context assembly]
    C --> G[Chat model sinh câu trả lời]
```

Nếu gọi một thành phần gộp cả retrieval và generation, chẳng hạn một advisor trả lời câu hỏi dựa trên vector store, việc quan sát trung gian có thể khó hơn. Trong giai đoạn phát triển và chẩn đoán, gọi `VectorStore` trực tiếp giúp xem kết quả trước khi gửi bất kỳ chunk nào đến `ChatClient`.

## 2. Truy xuất trực tiếp bằng VectorStore

Spring AI cung cấp `VectorStore` với thao tác tìm kiếm tương đồng. Một ví dụ cơ bản:

```java
SearchRequest request = SearchRequest.builder()
    .query(question)
    .topK(8)
    .similarityThreshold(0.70)
    .build();

List<Document> retrieved = vectorStore.similaritySearch(request);
```

Đoạn mã minh họa cách tạo `SearchRequest` và lấy danh sách `Document`. Tên phương thức, builder và cách cấu hình filter có thể thay đổi theo phiên bản Spring AI; hãy đối chiếu dependency mà dự án đang sử dụng. Một số phiên bản cũ có API cấu hình khác.

Lời gọi này thực hiện truy xuất. Tùy cấu hình, vector store có thể gọi embedding model để tạo vector cho câu hỏi, sau đó tìm kiếm trong index. Nó chưa gọi mô hình sinh câu trả lời. Đây là điểm tách hữu ích để kiểm tra chất lượng retrieval độc lập.

### 2.1. `topK` và similarity threshold

Hai tham số thường cần thử nghiệm:

- `topK` giới hạn số kết quả tối đa trả về. Giá trị lớn hơn có thể tăng khả năng chứa bằng chứng đúng, nhưng cũng có thể đưa thêm đoạn nhiễu vào context.
- `similarityThreshold` đặt ngưỡng tương đồng tối thiểu theo semantics của Spring AI và vector store implementation. Kết quả thấp hơn ngưỡng có thể bị loại.

Không nên mặc định `topK = 5` hay một ngưỡng cố định phù hợp với mọi index. Chọn chúng dựa trên bộ câu hỏi kiểm thử, embedding model, kích thước chunk, backend và ngân sách context.

### 2.2. Thêm filter vào truy vấn

Nếu kho tri thức có nhiều tenant hoặc nhóm quyền, truy vấn phải giới hạn dữ liệu ngay tại bước retrieval. Ví dụ minh họa một filter theo tenant:

```java
SearchRequest request = SearchRequest.builder()
    .query(question)
    .topK(8)
    .similarityThreshold(0.70)
    .filterExpression("tenant_id == 'company-a'")
    .build();
```

Filter phải được tạo từ danh tính và quyền đã xác thực ở phía máy chủ. Không ghép trực tiếp giá trị `tenant_id` do client gửi vào biểu thức filter. Cú pháp filter, kiểu dữ liệu hỗ trợ và khả năng kết hợp điều kiện phụ thuộc vector store; cần kiểm tra adapter và backend cụ thể.

Khi debug, ghi nhận filter logic đã dùng cùng mã định danh phạm vi phù hợp, nhưng không log dữ liệu nhạy cảm. Hãy kiểm tra cả hai phía: truy vấn đúng tenant phải tìm được tài liệu được phép; truy vấn của tenant khác không được trả về tài liệu đó.

## 3. Quan sát từng kết quả Document

Khi nhận danh sách `Document`, hãy kiểm tra ít nhất ID, nội dung và metadata. Ví dụ:

```java
List<Document> retrieved = vectorStore.similaritySearch(request);

for (int index = 0; index < retrieved.size(); index++) {
    Document document = retrieved.get(index);

    System.out.printf(
        "rank=%d id=%s chars=%d metadata=%s%n",
        index + 1,
        document.getId(),
        document.getText() == null ? 0 : document.getText().length(),
        document.getMetadata()
    );
}
```

Đây là ví dụ kiểm tra trong môi trường phát triển. API getter có thể khác theo phiên bản Spring AI. Trong môi trường có dữ liệu thật, không nên in toàn bộ text và metadata nhạy cảm vào log. Có thể tạo một diagnostic view chỉ hiển thị ID, số ký tự, tiêu đề, vị trí nguồn, phiên bản và một đoạn preview đã được che dữ liệu.

### 3.1. Các trường cần đọc

| Trường | Câu hỏi kiểm tra |
|---|---|
| `id` | ID có ổn định và duy nhất không? Có thể truy ngược đến chunk không? |
| `text` | Đoạn có thực sự chứa bằng chứng trả lời câu hỏi không? Có mất điều kiện hoặc ngoại lệ không? |
| `document_id` | Đoạn thuộc tài liệu nào? |
| `document_version` | Đó có phải phiên bản đang có hiệu lực không? |
| `title`, `section_path` | Chủ đề và mục chứa đoạn có đúng không? |
| `source_uri`, `page_number` hoặc `location` | Có thể mở và định vị nguồn gốc không? |
| `tenant_id`, `access_groups` | Đoạn có nằm trong phạm vi người dùng được phép xem không? |
| `chunk_index` | Đoạn đứng ở vị trí nào trong tài liệu? |

Không phải backend nào cũng trả về đầy đủ các trường hoặc cùng kiểu metadata. Nếu một trường cần cho citation hoặc bảo mật bị thiếu, hãy xác định đó là lỗi reader, transformer, schema index hay adapter trước khi generation.

### 3.2. Đọc nội dung, không chỉ đọc tiêu đề

Một kết quả có tiêu đề trùng với câu hỏi vẫn có thể không chứa bằng chứng cần thiết. Hãy đọc phần text để kiểm tra:

- Đoạn có trả lời trực tiếp câu hỏi hay chỉ nói về chủ đề liên quan?
- Có con số, đơn vị, đối tượng áp dụng và điều kiện đi kèm không?
- Có ngoại lệ hoặc phần phủ định nằm ở chunk khác không?
- Nội dung có bị cắt giữa câu, bảng, danh sách hoặc code block không?
- Có dấu hiệu parser làm sai thứ tự, lặp header/footer hoặc trộn phiên bản không?

Ví dụ, câu hỏi “Thời hạn xử lý yêu cầu hoàn tiền là bao lâu?” có thể nhận được một chunk chứa tiêu đề “Hoàn tiền” nhưng nội dung chỉ nói về điều kiện đủ tư cách hoàn tiền. Đó là kết quả liên quan chủ đề, nhưng chưa phải bằng chứng cho thời hạn xử lý.

## 4. Điểm similarity và thứ hạng kết quả

Một số vector store trả thêm điểm similarity, distance hoặc thông tin xếp hạng qua metadata hay API native. Tuy nhiên, không nên giả định mọi `Document` do `VectorStore.similaritySearch` trả về đều có một trường score thống nhất.

Khi backend cung cấp score, cần hiểu đúng semantics:

- Một số backend trả **similarity**, trong đó giá trị cao hơn thường biểu thị gần nhau hơn.
- Một số backend trả **distance**, trong đó giá trị thấp hơn thường biểu thị gần nhau hơn.
- Một số backend chuyển đổi distance thành score hoặc chuẩn hóa theo cách riêng.
- Thang điểm và ý nghĩa có thể phụ thuộc metric như cosine, dot product hoặc Euclidean distance.

Không so sánh trực tiếp score giữa hai vector database, hai metric hoặc hai embedding model nếu chưa xác nhận cách tính. Một score `0.82` không tự động có nghĩa là kết quả đúng 82%. Score chỉ là tín hiệu xếp hạng, không phải xác suất câu trả lời chính xác.

Nếu cần score để debug, hãy lấy từ trường được backend hoặc adapter tài liệu hóa, ghi rõ tên metric và hướng tốt hơn (cao hơn hay thấp hơn). Không tự suy ra score từ thứ tự trong danh sách. Thứ hạng cho biết backend đã sắp xếp kết quả thế nào; nó không cho biết khoảng cách giữa hai kết quả.

## 5. Đánh giá độ liên quan của từng đoạn

Một cách thực hành hữu ích là đọc từng kết quả và gán nhãn thủ công trong giai đoạn đánh giá. Có thể dùng rubric đơn giản:

| Nhãn | Ý nghĩa | Hành động gợi ý |
|---|---|---|
| `DIRECT` | Đoạn chứa bằng chứng trực tiếp cho câu hỏi | Giữ làm context ứng viên |
| `SUPPORTING` | Đoạn bổ sung điều kiện, định nghĩa hoặc ngoại lệ | Giữ nếu cần trả lời đầy đủ |
| `RELATED` | Cùng chủ đề nhưng không hỗ trợ kết luận được hỏi | Cân nhắc loại khỏi context |
| `IRRELEVANT` | Không liên quan đến ý định câu hỏi | Điều tra retrieval hoặc loại bỏ |
| `CONFLICTING` | Mâu thuẫn với đoạn khác hoặc phiên bản khác | Kiểm tra nguồn, thời điểm và chính sách ưu tiên |

Ví dụ với câu hỏi “Nhân viên thử việc có được nghỉ phép năm không?”:

| Kết quả | Nội dung tìm được | Nhận xét |
|---|---|---|
| Chunk A | “Nhân viên chính thức được nghỉ 12 ngày phép năm...” | `RELATED`; chưa trả lời phạm vi nhân viên thử việc |
| Chunk B | “Thời gian thử việc không tính vào thâm niên...” | Có thể `SUPPORTING`, cần xem chính sách liên quan |
| Chunk C | “Nhân viên thử việc được áp dụng quyền nghỉ...” | `DIRECT` nếu đúng tài liệu và phiên bản |
| Chunk D | “Quy trình gửi đơn xin nghỉ...” | `RELATED`; chỉ hữu ích nếu câu hỏi hỏi cách thực hiện |

Rubric này không thay thế đánh giá tự động hoặc chuyên gia nghiệp vụ. Nó giúp người phát triển phát hiện nhanh khi top K chứa nhiều đoạn gần chủ đề nhưng thiếu bằng chứng trực tiếp.

## 6. Kiểm tra tập kết quả trước khi generation

Sau khi đọc từng đoạn, hãy đánh giá cả tập kết quả:

- Có ít nhất một đoạn `DIRECT` không?
- Các đoạn `SUPPORTING` có bổ sung điều kiện cần thiết không?
- Có đoạn nào lặp nội dung hoặc cùng trỏ đến một phần nguồn không?
- Có mâu thuẫn giữa các phiên bản hoặc tài liệu không?
- Các đoạn có thuộc đúng tenant và nhóm quyền không?
- Tổng số token của context dự kiến có phù hợp giới hạn mô hình không?
- Mỗi nhận định dự kiến trong câu trả lời có thể gắn với một hoặc nhiều chunk cụ thể không?

Có thể đặt một cổng chất lượng trước generation. Ví dụ, nếu không có đoạn trực tiếp hoặc hỗ trợ đủ mạnh, pipeline trả trạng thái `INSUFFICIENT_EVIDENCE` và không gọi chat model. Nếu có bằng chứng mâu thuẫn, có thể chuyển sang quy trình ưu tiên phiên bản hoặc yêu cầu người dùng làm rõ.

```java
if (retrieved.isEmpty()) {
    return AnswerResult.insufficientEvidence();
}

List<RetrievedPassage> evidence = relevanceEvaluator.evaluate(
    question,
    retrieved
);

if (!evidenceGate.accepts(evidence)) {
    return AnswerResult.insufficientEvidence();
}

GenerationRequest context = contextAssembler.assemble(question, evidence);
return answerGenerator.generate(context);
```

`relevanceEvaluator`, `evidenceGate`, `RetrievedPassage` và `AnswerResult` là các kiểu nội bộ minh họa, không phải API có sẵn của Spring AI. Ứng dụng có thể thực hiện cổng chất lượng bằng quy tắc metadata, reranker, model đánh giá hoặc kiểm tra nghiệp vụ. Với các luồng quan trọng, cần xác định tiêu chí rõ ràng và kiểm thử để tránh từ chối quá nhiều câu hỏi hợp lệ.

## 7. Điều chỉnh topK và threshold dựa trên bằng chứng

Khi retrieval không đạt, hãy thay đổi từng tham số và so sánh trên cùng bộ câu hỏi.

### 7.1. Khi topK quá thấp

Nếu bằng chứng đúng thường nằm ngay sau vị trí cuối cùng được lấy, tăng `topK` có thể cải thiện recall. Nhưng cần kiểm tra context budget: lấy nhiều chunk hơn không có nghĩa là nên gửi tất cả cho LLM. Có thể truy xuất nhiều ứng viên rồi rerank và chọn tập nhỏ hơn.

### 7.2. Khi topK quá cao

Nếu danh sách có nhiều chunk `RELATED` hoặc `IRRELEVANT`, giảm `topK`, tăng chất lượng query, thêm filter, dùng hybrid search hoặc reranking. Tránh gửi quá nhiều đoạn nhiễu khiến mô hình chú ý sai bằng chứng.

### 7.3. Khi threshold quá cao

Nếu câu hỏi diễn đạt khác với tài liệu nhưng bằng chứng đúng không xuất hiện, ngưỡng quá cao có thể loại kết quả phù hợp. Hạ threshold trong môi trường đánh giá và kiểm tra recall, đồng thời quan sát mức tăng của kết quả nhiễu.

### 7.4. Khi threshold quá thấp

Nếu top K chứa nhiều đoạn chỉ liên quan lỏng lẻo, threshold thấp có thể làm tăng noise. Tăng ngưỡng có thể cải thiện precision nhưng cũng có nguy cơ loại bằng chứng đúng. Cần xác định threshold theo metric và backend thực tế, không sao chép một con số giữa các hệ thống.

Một ma trận thử nghiệm đơn giản:

| Lần thử | topK | Threshold | Mục tiêu |
|---|---:|---:|---|
| A | 5 | 0.75 | Baseline nghiêm ngặt |
| B | 10 | 0.75 | Kiểm tra bằng chứng nằm ngoài top 5 |
| C | 10 | 0.60 | Kiểm tra ảnh hưởng của threshold thấp hơn |
| D | 5 | 0.60 | Kiểm tra giảm noise khi giữ topK nhỏ |

Các giá trị trong bảng chỉ là ví dụ cho một thử nghiệm. Chỉ số cần so sánh gồm Recall@K, Precision@K, MRR/nDCG, tỷ lệ câu hỏi có đủ bằng chứng, token context và chất lượng câu trả lời sau generation.

## 8. Kiểm tra filter và quyền truy cập bằng truy vấn trực tiếp

Một retrieval đúng về ngữ nghĩa vẫn có thể sai nghiêm trọng nếu trả về tài liệu người dùng không được phép xem. Vì vậy, trong diagnostic view cần kiểm tra filter và metadata quyền cùng với nội dung.

Hãy thử ít nhất các trường hợp:

1. Người dùng thuộc tenant A hỏi về tài liệu tenant A: kết quả có chứa tài liệu được phép không?
2. Người dùng tenant A hỏi một câu có nội dung tương tự tài liệu tenant B: kết quả có loại dữ liệu tenant B không?
3. Người dùng không thuộc access group của một tài liệu: chunk đó có bị loại ngay tại retrieval không?
4. Tài liệu vừa bị thu hồi quyền: index, cache và các bản sao liên quan có được cập nhật không?
5. Filter metadata thiếu hoặc sai kiểu: hệ thống có fail closed theo chính sách không?

Không lấy toàn bộ kết quả rồi lọc ở giao diện hoặc chỉ dựa vào prompt yêu cầu LLM không tiết lộ nội dung. Filter phải được áp dụng trong truy vấn hoặc một lớp kiểm soát truy cập tương đương trước khi nội dung được đưa vào context.

## 9. Kiểm tra truy vấn và cách diễn đạt

Kết quả không liên quan đôi khi xuất phát từ câu truy vấn. Một câu hỏi ngắn có thể thiếu chủ thể hoặc bối cảnh. Ví dụ, “Còn trường hợp online?” phụ thuộc vào lượt hội thoại trước. Nếu gửi nguyên câu này đến embedding model, retrieval có thể tìm những tài liệu chứa từ “online” nhưng không liên quan đến chủ đề đang hỏi.

Có thể kiểm tra riêng các dạng truy vấn:

- Câu hỏi gốc do người dùng gửi.
- Câu hỏi đã chuẩn hóa khoảng trắng, thuật ngữ hoặc lỗi gõ.
- Câu hỏi đã viết lại thành truy vấn độc lập dựa trên lịch sử hội thoại.
- Nhiều truy vấn con nếu câu hỏi có nhiều ý hoặc cần tìm bằng chứng từ nhiều nguồn.

Trong diagnostic log, giữ cả câu hỏi gốc và truy vấn thực sự gửi đến retriever, nhưng áp dụng chính sách bảo vệ dữ liệu. Khi thử query rewriting, so sánh kết quả retrieval trước và sau để xác định việc viết lại có giữ đúng ý định hay làm lệch câu hỏi.

Ví dụ:

| Dạng | Truy vấn |
|---|---|
| Câu hỏi gốc | “Còn trường hợp mua online thì sao?” |
| Ngữ cảnh hội thoại | Lượt trước đang hỏi về điều kiện đổi trả |
| Truy vấn độc lập | “Điều kiện đổi trả sản phẩm khi mua hàng online là gì?” |

Nếu truy vấn viết lại giúp tìm đúng tài liệu, hãy lưu dấu vết để có thể điều tra. Không được bỏ câu hỏi gốc khỏi context generation nếu mô hình cần hiểu ý định và sắc thái người dùng.

## 10. Khi cần hybrid search hoặc reranking

Vector search hữu ích khi câu hỏi và tài liệu dùng cách diễn đạt khác nhau, nhưng có thể yếu với mã lỗi, số hiệu điều khoản, tên trường hoặc chuỗi chính xác. Nếu kết quả vector không chứa bằng chứng dù tài liệu có từ khóa chính xác, hãy thử:

- **Keyword search:** tìm cụm từ, mã lỗi hoặc số hiệu điều khoản chính xác.
- **Hybrid search:** kết hợp điểm vector và điểm từ khóa theo cơ chế của backend.
- **Reranking:** lấy một tập ứng viên rộng hơn rồi xếp hạng lại theo mức độ liên quan với câu hỏi cụ thể.
- **Query expansion:** tạo thêm biến thể truy vấn có kiểm soát để bao phủ thuật ngữ đồng nghĩa.

Khi debug, xem riêng danh sách trước và sau reranking. Nếu bằng chứng đúng có trong candidate set nhưng bị đẩy xuống thấp, vấn đề nằm ở ranking. Nếu bằng chứng không xuất hiện ngay từ đầu, cần kiểm tra ingestion, embedding, filter hoặc query.

Không nên thêm nhiều kỹ thuật cùng lúc rồi chỉ quan sát câu trả lời cuối. Hãy thay đổi từng bước để biết cải tiến nào tạo ra tác động.

## 11. Bộ dữ liệu kiểm thử retrieval

Để đánh giá ổn định, tạo bộ câu hỏi có nhãn bằng chứng chuẩn. Mỗi trường hợp nên lưu:

| Trường | Nội dung |
|---|---|
| `question_id` | ID câu hỏi kiểm thử |
| `question` | Câu hỏi nguyên gốc |
| `query_variant` | Truy vấn sau chuẩn hóa/rewriting nếu có |
| `expected_document_ids` | Tài liệu có bằng chứng liên quan |
| `expected_chunk_ids` | Chunk chuẩn nếu xác định được |
| `required_facts` | Những dữ kiện phải xuất hiện trong bằng chứng |
| `tenant_scope` | Phạm vi truy cập dùng trong test |
| `answerable` | Câu hỏi có thể trả lời từ kho tri thức hay không |

Bao gồm câu hỏi trực tiếp, câu hỏi dùng từ đồng nghĩa, câu hỏi đa bước, câu hỏi cần kết hợp nhiều tài liệu, câu hỏi mơ hồ và câu hỏi không có bằng chứng. Bộ test cũng cần có trường hợp hai tài liệu mâu thuẫn hoặc tài liệu cũ và mới cùng tồn tại.

### 11.1. Recall@K và Precision@K

Nếu có tập chunk liên quan đã gán nhãn, có thể đo:

\[
Recall@K = \frac{\text{số chunk liên quan được tìm thấy trong top K}}{\text{tổng số chunk liên quan chuẩn}}
\]

\[
Precision@K = \frac{\text{số chunk liên quan trong top K}}{K}
\]

Trong thực tế, nếu retriever trả ít hơn K kết quả, cần thống nhất cách tính mẫu số precision (K hay số kết quả thực tế) và dùng cùng quy ước cho mọi lần so sánh. Có thể bổ sung MRR hoặc nDCG để đánh giá thứ tự xếp hạng, đặc biệt khi bằng chứng tốt nhất cần xuất hiện sớm.

### 11.2. Đánh giá trường hợp không có câu trả lời

Một retriever tốt không chỉ tìm được bằng chứng mà còn phải cho phép nhận ra khi kho tri thức không có câu trả lời. Đưa câu hỏi không thể trả lời vào bộ test và kiểm tra hệ thống không lấy những đoạn gần chủ đề làm bằng chứng giả. Có thể đánh giá tỷ lệ từ chối đúng và tỷ lệ từ chối nhầm cùng với recall/precision.

## 12. Diagnostic view an toàn cho môi trường phát triển

Một màn hình hoặc endpoint nội bộ để kiểm tra retrieval có thể hiển thị:

- Câu hỏi gốc và truy vấn đã chuẩn hóa.
- Filter logic hoặc phạm vi quyền đã áp dụng.
- `topK`, threshold, embedding model và vector store/index.
- Số kết quả, thứ hạng và score/metric nếu backend cung cấp.
- Chunk ID, document ID, phiên bản, title, section path và vị trí nguồn.
- Preview nội dung đã được che dữ liệu.
- Nhãn relevance do người đánh giá gán.
- Quyết định cổng chất lượng: đủ bằng chứng, thiếu bằng chứng hay có xung đột.

Chỉ cấp quyền truy cập diagnostic view cho người có nhiệm vụ phù hợp. Nội dung chunk có thể chứa dữ liệu cá nhân, bí mật kinh doanh hoặc tài liệu hạn chế. Không mở endpoint debug công khai và không để người dùng tự thay filter nhằm đọc dữ liệu ngoài phạm vi.

Trong môi trường production, ưu tiên trace và metric tổng hợp. Nếu cần lưu payload retrieval để điều tra, hãy giới hạn thời gian lưu, kiểm soát quyền và che thông tin nhạy cảm. Diagnostic logging không nên trở thành một bản sao không kiểm soát của kho tri thức.

## 13. Các lỗi thường gặp và cách xác định tầng gây lỗi

| Biểu hiện | Nguyên nhân có thể | Kiểm tra tiếp theo |
|---|---|---|
| Không có kết quả | Index rỗng, embedding lỗi, filter quá chặt hoặc threshold quá cao | Kiểm tra trạng thái index, query embedding, filter và threshold |
| Có kết quả nhưng sai chủ đề | Query mơ hồ, chunk quá rộng hoặc embedding không phù hợp | Đọc text, thử query rewrite và kiểm tra chunk boundary |
| Đúng tài liệu nhưng sai phiên bản | Metadata version thiếu hoặc filter active-version sai | Kiểm tra trạng thái tài liệu và metadata index |
| Đoạn liên quan nhưng thiếu dữ kiện | Chunk tách mất điều kiện hoặc đoạn hỗ trợ nằm ở vị trí khác | Kiểm tra chunk liền kề, heading và cấu trúc nguồn |
| Score cao nhưng đoạn không trả lời | Score chỉ đo tương đồng theo metric, không đo tính đầy đủ bằng chứng | Gán nhãn relevance thủ công và kiểm tra ranking |
| Đoạn đúng nằm ngoài top K | topK thấp hoặc ranking chưa phù hợp | Tăng candidate K và thử reranking |
| Kết quả tenant khác xuất hiện | Filter quyền không được áp dụng hoặc metadata sai | Dừng generation, kiểm tra access policy và filter ở backend |
| Citation không định vị được | Metadata nguồn hoặc vị trí bị mất | Kiểm tra reader, transformer và ánh xạ ID |
| Kết quả thay đổi giữa các lần chạy | Index đang cập nhật, dữ liệu không ổn định hoặc cấu hình khác nhau | Ghi model, index version, filter và tham số truy vấn |

Khi điều tra một câu trả lời sai, lưu dấu vết của một request: câu hỏi gốc, query thực tế, phạm vi quyền, tham số search, danh sách chunk, metadata và quyết định relevance. Sau đó xác định bằng chứng đúng đã vắng mặt ở giai đoạn nào. Chỉ khi retrieval đã cung cấp đủ bằng chứng mới nên chuyển sang kiểm tra prompt và generation.

## 14. Quy trình thực hành trước khi gọi mô hình sinh

Với một câu hỏi cụ thể, có thể làm theo trình tự:

1. Ghi nhận câu hỏi gốc và xác định truy vấn thực tế sẽ gửi đến retriever.
2. Xác minh danh tính, tenant và nhóm quyền; tạo filter từ dữ liệu tin cậy.
3. Gọi `VectorStore.similaritySearch` trực tiếp với `topK` và threshold đã chọn.
4. Hiển thị danh sách kết quả theo thứ hạng, ID, text preview và metadata nguồn.
5. Đọc từng đoạn, gán nhãn `DIRECT`, `SUPPORTING`, `RELATED`, `IRRELEVANT` hoặc `CONFLICTING`.
6. Kiểm tra phiên bản, vị trí nguồn và phạm vi quyền của từng chunk.
7. Nếu chưa đủ bằng chứng, điều chỉnh query, filter, chunking, topK hoặc threshold và chạy lại.
8. Nếu có đủ bằng chứng, loại đoạn nhiễu, khử trùng lặp và dựng context trong ngân sách token.
9. Chỉ sau đó mới gọi `ChatClient` hoặc thành phần generation.
10. Lưu trace và kết quả đánh giá theo chính sách dữ liệu của ứng dụng.

Một nguyên tắc hữu ích là luôn giữ một ví dụ retrieval tốt và một ví dụ retrieval thất bại trong bộ kiểm thử. Khi thay embedding model, chunking, filter hoặc vector database, chạy lại hai nhóm này để phát hiện hồi quy trước khi thay đổi được đưa vào sử dụng.

## Kết luận

Kiểm tra trực tiếp kết quả truy xuất giúp tách lỗi retrieval khỏi lỗi generation. Với Spring AI, có thể gọi `VectorStore.similaritySearch` để xem các `Document` trước khi gọi mô hình sinh, rồi kiểm tra nội dung, metadata, nguồn, quyền và score theo semantics của backend. Hãy đánh giá từng đoạn và toàn bộ tập bằng chứng, điều chỉnh `topK` và threshold trên bộ câu hỏi có nhãn, đồng thời giữ filter quyền ở ngay bước truy xuất. Chỉ chuyển sang generation khi context có đủ bằng chứng phù hợp, truy vết được và nằm trong ngân sách xử lý.
