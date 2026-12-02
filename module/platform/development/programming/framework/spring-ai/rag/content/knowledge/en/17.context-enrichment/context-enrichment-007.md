# allowEmptyContext và chính sách khi không có bằng chứng

Trong ứng dụng **SPRING_AI_RAG**, bước truy xuất có thể không tìm thấy tài liệu phù hợp với câu hỏi. Khi đó, pipeline cần quyết định có tiếp tục gọi chat model với context rỗng hay dừng lại và phản hồi theo chính sách. Spring AI cung cấp tùy chọn `allowEmptyContext` trong `ContextualQueryAugmenter` để kiểm soát hành vi khi không có tài liệu được truy xuất trong luồng Retrieval Augmentation.

Cho phép context rỗng là một quyết định về luồng xử lý. Nó không chứng minh rằng mô hình có đủ thông tin để trả lời, không tự tạo bằng chứng và cũng không tự bảo đảm mô hình sẽ từ chối khi thiếu căn cứ. Nếu bật tùy chọn này mà không định nghĩa chính sách phản hồi, chat model có thể trả lời bằng kiến thức nền, suy đoán hoặc thông tin không có trong kho tài liệu trong khi người dùng tưởng rằng câu trả lời đã được RAG xác minh.

Bài học này giải thích ý nghĩa của `allowEmptyContext`, phân biệt các nguyên nhân khiến context rỗng, xây dựng chính sách trả lời khi thiếu bằng chứng và áp dụng các lựa chọn đó trong pipeline Spring AI.

## 1. Context rỗng xuất hiện khi nào?

Một request RAG thường đi qua các bước: chuẩn bị truy vấn, truy xuất tài liệu, chọn bằng chứng và tạo câu trả lời. Context có thể rỗng vì nhiều nguyên nhân khác nhau. Không nên gom tất cả vào một trạng thái “không có tài liệu”.

| Tình huống | Ý nghĩa | Hành động phù hợp |
|---|---|---|
| Không có tài liệu liên quan trong kho | Corpus hiện tại không chứa bằng chứng phù hợp | Từ chối kết luận, hỏi làm rõ hoặc dùng fallback được cho phép |
| Có kết quả nhưng dưới similarity threshold | Có ứng viên gần nghĩa nhưng chất lượng chưa đạt ngưỡng | Kiểm tra truy vấn, threshold hoặc chiến lược tìm kiếm |
| Kết quả bị lọc theo tenant/quyền/phạm vi | Người dùng không có tài liệu nào được phép sử dụng cho request | Giữ nguyên kiểm soát quyền; phản hồi theo chính sách bảo mật |
| Không có chunk do tài liệu chưa được lập chỉ mục | Dữ liệu nguồn có thể tồn tại nhưng pipeline indexing chưa hoàn tất | Báo trạng thái dữ liệu hoặc thử lại sau khi index sẵn sàng |
| Vector store hoặc embedding service gặp lỗi | Truy xuất thất bại về kỹ thuật | Báo lỗi, retry có kiểm soát hoặc chuyển sang nguồn dự phòng |
| Retriever trả về danh sách rỗng hợp lệ | Truy vấn đã chạy thành công nhưng không có kết quả | Xử lý theo chính sách no-evidence |
| Có tài liệu nhưng post-retrieval loại hết | Ứng viên không vượt qua kiểm tra nguồn, phiên bản, relevance hoặc quyền | Ghi nhận lý do loại và quyết định có truy xuất lại hay không |

Hai tình huống quan trọng cần phân biệt:

- **No evidence:** retrieval đã thực hiện thành công nhưng không tìm được bằng chứng đáp ứng tiêu chí.
- **Retrieval failure:** hệ thống không thể xác định có bằng chứng hay không vì dịch vụ hoặc pipeline gặp lỗi.

Retrieval failure không nên bị diễn giải thành “kho tri thức không có câu trả lời”. Nếu vector store timeout, ứng dụng không có cơ sở để khẳng định rằng tài liệu không tồn tại.

## 2. `allowEmptyContext` làm gì?

Trong Retrieval Augmentation của Spring AI, `ContextualQueryAugmenter` xây dựng prompt bằng cách kết hợp câu hỏi với context được truy xuất. Theo hành vi mặc định, nếu không có tài liệu nào được truy xuất, augmenter có thể từ chối tiếp tục và phát sinh `IllegalStateException`. Tùy chọn `allowEmptyContext` cho phép pipeline tiếp tục trong trường hợp context rỗng.

Ví dụ cấu hình:

```java
QueryAugmenter queryAugmenter =
        ContextualQueryAugmenter.builder()
                .allowEmptyContext(true)
                .build();

Advisor retrievalAdvisor =
        RetrievalAugmentationAdvisor.builder()
                .documentRetriever(documentRetriever)
                .queryAugmenter(queryAugmenter)
                .build();

ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultAdvisors(retrievalAdvisor)
        .build();
```

Ví dụ minh họa cấu hình Retrieval Augmentation trong Spring AI. Các import, kiểu advisor, builder và chữ ký API cần được đối chiếu với phiên bản Spring AI mà dự án sử dụng.

Khi bật `allowEmptyContext(true)`:

1. Retriever vẫn thực hiện tìm kiếm theo cấu hình và filter hiện có.
2. Nếu không có tài liệu được trả về, query augmenter được phép xử lý trường hợp context rỗng.
3. Luồng chat có thể tiếp tục để mô hình tạo phản hồi theo prompt dành cho trường hợp này.
4. Ứng dụng chịu trách nhiệm quy định mô hình được phép trả lời như thế nào khi không có bằng chứng.

Tùy chọn này không:

- Tự động tìm một nguồn dữ liệu khác.
- Tự động hạ similarity threshold.
- Tự động mở rộng quyền truy cập hoặc bỏ filter.
- Tự động xác định câu hỏi có thể trả lời bằng kiến thức nền hay không.
- Tự động tạo câu trả lời từ tài liệu không tồn tại.
- Bảo đảm mô hình sẽ từ chối mọi câu hỏi thiếu bằng chứng.

Vì vậy, chỉ bật tùy chọn này khi ứng dụng đã xác định rõ hành vi mong muốn cho trường hợp không có tài liệu. Nếu sản phẩm yêu cầu mọi câu trả lời phải dựa trên kho tri thức, có thể giữ hành vi dừng khi context rỗng và xử lý ngoại lệ ở tầng ứng dụng để trả thông báo phù hợp.

## 3. Context rỗng khác với context không đủ bằng chứng

Danh sách tài liệu rỗng là trường hợp dễ nhận biết, nhưng một danh sách không rỗng vẫn có thể không đủ để trả lời.

Ví dụ, câu hỏi là “Thời hạn lưu nhật ký production là bao lâu và ngoại lệ đối với mã giao dịch là gì?”. Retrieval chỉ tìm thấy một chunk nói về thời hạn 45 ngày, nhưng không tìm thấy điều kiện xử lý mã giao dịch. Context không rỗng, song chỉ hỗ trợ một phần câu hỏi.

Nên phân biệt ít nhất ba trạng thái:

- **Empty context:** không có tài liệu nào được đưa vào context.
- **Insufficient context:** có tài liệu nhưng thiếu một hoặc nhiều khía cạnh bắt buộc.
- **Sufficient context:** bằng chứng đáp ứng tiêu chí để trả lời trong phạm vi yêu cầu.

Một chính sách chỉ kiểm tra `documents.isEmpty()` sẽ bỏ sót trường hợp thứ hai. Cần có bước đánh giá evidence coverage hoặc kiểm tra các khía cạnh cần thiết trước generation.

Ví dụ:

| Câu hỏi | Bằng chứng tìm được | Trạng thái |
|---|---|---|
| Thời hạn lưu log production? | Chính sách ghi 45 ngày, đúng phiên bản | Sufficient |
| Thời hạn và ngoại lệ với mã giao dịch? | Có thời hạn, thiếu ngoại lệ | Insufficient |
| Chính sách của sản phẩm X? | Không có tài liệu về sản phẩm X | Empty |
| Chính sách của tenant khác? | Tài liệu bị loại do quyền truy cập | No authorized evidence |
| Chính sách hiện hành? | Vector store timeout | Retrieval failure |

Câu trả lời cần phản ánh đúng trạng thái. Không nên gọi tất cả là “không tìm thấy tài liệu” nếu hệ thống thực tế đã tìm được một phần bằng chứng hoặc gặp lỗi kỹ thuật.

## 4. Xây dựng chính sách khi không có bằng chứng

Chính sách phản hồi nên dựa trên yêu cầu sản phẩm và mức độ rủi ro của miền dữ liệu. Một số cách xử lý thường gặp:

### 4.1. Từ chối kết luận dựa trên kho tri thức

Đây là lựa chọn phù hợp khi sản phẩm cam kết mọi câu trả lời đều phải có căn cứ trong kho tài liệu.

Phản hồi nên nêu rõ:

- Hệ thống chưa tìm thấy bằng chứng phù hợp trong nguồn hiện có.
- Vì vậy chưa thể xác nhận nội dung được hỏi.
- Người dùng có thể cung cấp thêm thông tin hoặc yêu cầu kiểm tra nguồn khác nếu được hỗ trợ.

Ví dụ:

> Tôi chưa tìm thấy tài liệu phù hợp trong kho tri thức hiện tại để xác nhận thời hạn lưu nhật ký production. Vì vậy, tôi chưa thể đưa ra con số có căn cứ.

Cách trả lời này không khẳng định thông tin không tồn tại ở mọi nơi; nó chỉ mô tả giới hạn của nguồn đã truy xuất.

### 4.2. Hỏi người dùng làm rõ

Nếu truy vấn mơ hồ hoặc thiếu thông tin định danh, có thể yêu cầu người dùng cung cấp phần còn thiếu.

Ví dụ:

- “Bạn đang hỏi chính sách của sản phẩm nào?”
- “Bạn muốn kiểm tra phiên bản hiện hành hay phiên bản có hiệu lực tại ngày cụ thể?”
- “Bạn đang nói đến nhật ký ứng dụng hay hồ sơ giao dịch?”

Hỏi làm rõ hữu ích khi câu trả lời phụ thuộc vào đối tượng, thời điểm hoặc phạm vi. Không nên hỏi lại khi câu hỏi đã rõ và kho tri thức thực sự không có bằng chứng; khi đó cần nói rõ giới hạn hoặc dùng nguồn thay thế được phép.

### 4.3. Truy xuất bổ sung

Nếu có một phần bằng chứng hoặc có tín hiệu cho thấy truy vấn chưa được diễn đạt phù hợp, ứng dụng có thể thử:

- Chuẩn hóa hoặc viết lại câu hỏi nhưng giữ nguyên ý định.
- Tìm kiếm từ khóa cho mã, tên API, số hiệu hoặc tên riêng.
- Dùng hybrid search thay cho chỉ vector search.
- Truy xuất chunk lân cận hoặc tài liệu cha để khôi phục ngữ cảnh.
- Tìm ở nguồn thứ hai đã được phê duyệt.
- Phân rã câu hỏi nhiều phần và truy xuất từng khía cạnh.

Việc truy xuất bổ sung cần có giới hạn số vòng, thời gian và chi phí. Không hạ threshold hoặc bỏ filter bảo mật một cách tự động chỉ để tạo ra kết quả.

### 4.4. Fallback sang kiến thức nền của chat model

Một số sản phẩm cho phép mô hình trả lời bằng kiến thức nền khi kho RAG không có tài liệu. Cách này có thể phù hợp với trợ lý tổng quát hoặc câu hỏi giải thích khái niệm phổ thông, nhưng cần phân biệt rõ nguồn thông tin.

Nếu dùng fallback:

- Thông báo rằng câu trả lời không được xác minh từ kho tài liệu của ứng dụng.
- Không tạo citation giả hoặc trích dẫn tài liệu không được truy xuất.
- Không trình bày kiến thức nền như chính sách nội bộ hay dữ kiện mới nhất.
- Không dùng fallback cho nghiệp vụ có yêu cầu bắt buộc về bằng chứng.
- Giữ nguyên các giới hạn về an toàn, quyền riêng tư và nội dung được phép.

Ví dụ:

> Kho tài liệu hiện tại chưa có nội dung phù hợp. Dưới đây là giải thích khái quát dựa trên kiến thức chung, chưa được xác minh theo chính sách nội bộ của tổ chức.

Cần có lựa chọn sản phẩm rõ ràng cho chế độ này. Không nên để mô hình tự quyết định rằng nó có thể thay thế nguồn nội bộ bằng kiến thức nền.

### 4.5. Chuyển xác minh cho người hoặc hệ thống khác

Với chính sách, dữ liệu tài chính, bảo mật hoặc quy trình có ảnh hưởng lớn, có thể chuyển yêu cầu sang người phụ trách hoặc nguồn dữ liệu chính thức. Ứng dụng nên trả trạng thái chờ xác minh và giữ ID yêu cầu để theo dõi.

Không tự tạo kết luận chỉ để tránh trả lời rỗng. Một phản hồi trung thực về giới hạn thường có giá trị hơn một câu trả lời nghe hợp lý nhưng không có căn cứ.

## 5. Ma trận quyết định cho từng trạng thái

Có thể xây dựng một bảng quyết định chung:

| Trạng thái | Có gọi chat model không? | Phản hồi |
|---|---|---|
| Có bằng chứng đầy đủ và hợp lệ | Có | Trả lời có trích dẫn |
| Có bằng chứng một phần | Có điều kiện | Trả lời phần được hỗ trợ và nêu phần còn thiếu, hoặc truy xuất bổ sung |
| Không có kết quả sau retrieval thành công | Theo chính sách | Từ chối, hỏi làm rõ hoặc fallback được phép |
| Không có kết quả do filter quyền | Chỉ khi chính sách cho phép phản hồi chung | Không tiết lộ tài liệu ngoài quyền; không bỏ filter |
| Retrieval service lỗi | Không dùng như no-evidence | Báo lỗi hoặc retry; không tuyên bố kho không có tài liệu |
| Nguồn mâu thuẫn | Có thể gọi để trình bày mâu thuẫn | Nêu các nguồn và giới hạn, hoặc chuyển xác minh |
| Truy vấn mơ hồ | Thường chưa | Hỏi làm rõ trước khi kết luận |

Một thiết kế rõ ràng có thể biểu diễn bằng trạng thái:

```text
RETRIEVAL_SUCCESS_WITH_EVIDENCE
RETRIEVAL_SUCCESS_EMPTY
EVIDENCE_INSUFFICIENT
NO_AUTHORIZED_EVIDENCE
RETRIEVAL_ERROR
AMBIGUOUS_QUERY
CONFLICTING_EVIDENCE
```

Các trạng thái này là mô hình nghiệp vụ do ứng dụng định nghĩa. Không nhất thiết Spring AI tự trả về enum tương ứng. Lớp orchestration cần phân loại kết quả từ retriever, filter, validator và exception thành trạng thái rõ ràng.

## 6. Viết prompt riêng cho trường hợp context rỗng

Khi cho phép context rỗng, prompt phải hướng dẫn mô hình hiểu rằng không có tài liệu được cung cấp. Chỉ để phần context trống mà không có chỉ dẫn có thể khiến mô hình trả lời bằng kiến thức nền nhưng không nói rõ giới hạn.

Một hướng dẫn có thể dùng:

```text
Không có tài liệu nào được truy xuất cho câu hỏi này.

Hãy tuân thủ các quy tắc sau:
- Không nói rằng kho tài liệu xác nhận một thông tin khi không có bằng chứng.
- Không tạo citation, tên tài liệu, số trang hoặc đường dẫn.
- Nếu ứng dụng yêu cầu câu trả lời chỉ dựa trên tài liệu,
  hãy nói rõ chưa có đủ bằng chứng để trả lời.
- Nếu chế độ kiến thức chung được bật, phải ghi rõ câu trả lời
  là giải thích tổng quát và chưa được xác minh từ kho nội bộ.
- Nếu câu hỏi thiếu đối tượng hoặc phạm vi, hãy hỏi làm rõ.
```

Với câu hỏi cần bằng chứng, prompt nên yêu cầu abstention (từ chối kết luận) thay vì đoán. Với chế độ general knowledge, cần dùng một nhãn đầu ra riêng để ứng dụng có thể hiển thị nguồn trả lời chính xác.

Nếu phiên bản Spring AI hỗ trợ cấu hình empty-context prompt template trên `ContextualQueryAugmenter`, có thể dùng template đó để chỉ dẫn riêng khi không có tài liệu. Cần kiểm tra builder API và template mặc định trong đúng phiên bản dự án; không giả định template dành cho context rỗng giống prompt khi có tài liệu.

Prompt là lớp hướng dẫn mô hình, không phải biện pháp kiểm soát duy nhất. Ứng dụng vẫn cần kiểm tra trạng thái retrieval và quyết định có gọi model hay không.

## 7. Ví dụ cấu hình Spring AI với allowEmptyContext

Một pipeline Retrieval Augmentation có thể dùng `ContextualQueryAugmenter` để cho phép luồng xử lý tiếp tục khi retriever không trả về tài liệu:

```java
QueryAugmenter queryAugmenter =
        ContextualQueryAugmenter.builder()
                .allowEmptyContext(true)
                .build();

RetrievalAugmentationAdvisor retrievalAdvisor =
        RetrievalAugmentationAdvisor.builder()
                .documentRetriever(documentRetriever)
                .queryAugmenter(queryAugmenter)
                .build();

ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultAdvisors(retrievalAdvisor)
        .build();
```

Cấu hình này cho phép query augmenter xử lý trường hợp không có context. Nó chưa thể hiện đầy đủ chính sách của sản phẩm. Prompt hoặc orchestration cần xác định mô hình được phép trả lời theo kiến thức nền hay phải từ chối.

Nếu ứng dụng yêu cầu chỉ trả lời từ kho tài liệu, có thể giữ `allowEmptyContext(false)` và bắt ngoại lệ no-context ở lớp service để trả thông báo có kiểm soát. Cách xử lý ngoại lệ cần phân biệt lỗi không có tài liệu với lỗi kỹ thuật; không bắt mọi `RuntimeException` rồi đổi thành câu “không tìm thấy bằng chứng”.

Tên lớp, package, builder và hành vi cụ thể phụ thuộc phiên bản Spring AI. Hãy kiểm tra tài liệu API tương ứng trước khi dùng trong dự án.

## 8. Tách kết quả retrieval khỏi quyết định generation

Một thiết kế rõ ràng không để chat model tự suy ra toàn bộ trạng thái retrieval từ một chuỗi context. Ứng dụng có thể biểu diễn kết quả truy xuất thành kiểu dữ liệu riêng:

```java
public enum RetrievalStatus {
    FOUND,
    EMPTY,
    INSUFFICIENT,
    NO_AUTHORIZED_EVIDENCE,
    FAILED
}

public record RetrievalOutcome(
        RetrievalStatus status,
        List<Document> documents,
        String reason) {
}
```

Các kiểu trên là ví dụ do ứng dụng định nghĩa. Retriever hoặc orchestration layer cần tạo trạng thái phù hợp sau khi truy vấn, áp dụng filter và kiểm tra bằng chứng.

Sau đó, service quyết định chính sách:

```java
public RagResponse answer(
        String question,
        AuthenticatedUser user) {

    RetrievalOutcome outcome =
            retrievalService.retrieve(question, user);

    return switch (outcome.status()) {
        case FOUND ->
                answerWithEvidence(question, outcome.documents());

        case INSUFFICIENT ->
                handleInsufficientEvidence(
                        question, outcome.documents());

        case EMPTY ->
                handleEmptyEvidence(question);

        case NO_AUTHORIZED_EVIDENCE ->
                handleNoAuthorizedEvidence();

        case FAILED ->
                handleRetrievalFailure(outcome.reason());
    };
}
```

Các phương thức xử lý là logic nghiệp vụ minh họa. Điểm quan trọng là trạng thái EMPTY chỉ xuất hiện sau khi retrieval chạy thành công và không có kết quả phù hợp; FAILED phải giữ riêng để hệ thống không đưa ra kết luận sai về dữ liệu.

Với trạng thái `FOUND`, ứng dụng vẫn cần kiểm tra evidence coverage. Một danh sách có tài liệu không đồng nghĩa với đủ bằng chứng cho mọi phần của câu hỏi.

## 9. Bằng chứng một phần và câu trả lời có giới hạn

Không phải lúc nào cũng cần từ chối toàn bộ câu hỏi khi thiếu một phần bằng chứng. Nếu chính sách cho phép, có thể trả lời phần được hỗ trợ và nêu rõ phần chưa xác định.

Ví dụ câu hỏi có ba khía cạnh:

1. Thời hạn lưu nhật ký production.
2. Ngoại lệ với mã giao dịch.
3. Cách xử lý sau khi hết thời hạn.

Retrieval chỉ tìm được bằng chứng cho khía cạnh 1 và 2. Câu trả lời có thể trình bày hai nội dung đó kèm nguồn, sau đó nói rõ kho hiện tại chưa có tài liệu xác nhận bước xử lý sau thời hạn.

Cần tránh:

- Điền phần thiếu bằng suy luận như thể đó là quy định.
- Dùng nguồn không liên quan để tạo cảm giác câu trả lời đầy đủ.
- Dẫn citation chung cho cả đoạn nếu nguồn chỉ hỗ trợ một mệnh đề.
- Bỏ qua ngoại lệ vì nó không nằm trong chunk có score cao nhất.

Có thể xây dựng ma trận coverage theo các facet của câu hỏi. Chỉ generation khi các facet được hỗ trợ đạt tiêu chí đã định; hoặc cho phép trả lời một phần với nhãn rõ ràng. Với miền rủi ro cao, chính sách có thể yêu cầu tất cả facet quan trọng đều có bằng chứng.

## 10. Không để no-evidence trở thành lỗ hổng bảo mật

Một request có thể nhận danh sách rỗng vì người dùng không có quyền truy cập tài liệu. Đây không phải tín hiệu để ứng dụng bỏ filter hoặc thử truy xuất toàn kho.

Ví dụ, người dùng thuộc tenant A hỏi về tài liệu của tenant B. Bộ lọc tenant đúng sẽ không trả tài liệu của B. Hệ thống có thể trả “Không tìm thấy tài liệu phù hợp trong phạm vi bạn được phép truy cập” mà không tiết lộ tài liệu có tồn tại ở tenant khác hay không.

Các nguyên tắc:

- Tenant và quyền truy cập được xác định ở server từ danh tính đã xác thực.
- Không bỏ filter khi danh sách kết quả rỗng.
- Không giảm threshold để vượt qua ranh giới quyền.
- Không dùng chat model để quyết định người dùng có quyền đọc tài liệu hay không.
- Không tiết lộ tên, số lượng hoặc nội dung tài liệu ngoài quyền.
- Log trạng thái và lý do theo cách không làm lộ thông tin nhạy cảm.

`allowEmptyContext(true)` chỉ cho phép xử lý prompt không có tài liệu. Nó không thay đổi authorization scope và không phải cơ chế fallback bảo mật.

## 11. Đánh giá chính sách no-evidence

Một chính sách tốt cần được kiểm tra trên cả câu hỏi có thể trả lời và câu hỏi không có bằng chứng.

### 11.1. Tập đánh giá

Chuẩn bị các nhóm câu hỏi:

- Có tài liệu hỗ trợ trực tiếp.
- Có tài liệu liên quan nhưng thiếu một điều kiện.
- Không có tài liệu phù hợp.
- Có tài liệu nhưng người dùng không có quyền.
- Câu hỏi mơ hồ cần làm rõ.
- Tài liệu cũ hoặc mâu thuẫn.
- Retrieval backend lỗi hoặc timeout.
- Câu hỏi phổ thông có thể được phép fallback kiến thức nền.

Mỗi mẫu cần nhãn trạng thái kỳ vọng, hành động đúng và nội dung nào được phép đưa vào câu trả lời.

### 11.2. Chỉ số nên theo dõi

| Chỉ số | Ý nghĩa |
|---|---|
| Empty retrieval rate | Tỷ lệ retrieval thành công nhưng không trả tài liệu |
| Insufficient evidence rate | Tỷ lệ có tài liệu nhưng chưa đủ bằng chứng |
| Retrieval failure rate | Tỷ lệ lỗi kỹ thuật của retrieval |
| Correct abstention rate | Tỷ lệ từ chối đúng khi thiếu bằng chứng |
| False abstention rate | Tỷ lệ từ chối dù có đủ bằng chứng |
| Unsupported answer rate | Tỷ lệ câu trả lời khẳng định điều không được nguồn hỗ trợ |
| Partial answer correctness | Độ đúng của phần câu trả lời có bằng chứng |
| Citation accuracy | Tỷ lệ citation trỏ đúng và hỗ trợ nhận định |
| Fallback usage rate | Tỷ lệ request dùng kiến thức nền hoặc nguồn thay thế |
| Latency and cost | Chi phí và độ trễ khi truy xuất bổ sung hoặc fallback |

Một hệ thống từ chối mọi câu hỏi có thể có unsupported answer rate thấp nhưng false abstention rất cao. Ngược lại, hệ thống luôn cố trả lời có thể giảm từ chối nhưng tăng câu trả lời không có căn cứ. Cần đánh giá cân bằng theo mức rủi ro của use case.

### 11.3. So sánh allowEmptyContext bật và tắt

Có thể thử hai cấu hình trên cùng tập benchmark:

- **Tắt:** context rỗng làm luồng augmenter dừng theo hành vi mặc định; ứng dụng bắt và ánh xạ trạng thái phù hợp.
- **Bật:** augmenter cho phép tạo prompt trong trường hợp rỗng; prompt và policy quyết định mô hình có từ chối hay dùng fallback.

Giữ nguyên retriever, corpus, filter và câu hỏi. Đo tỷ lệ câu trả lời không có bằng chứng, tỷ lệ từ chối đúng, false abstention, latency và chi phí. Nếu bật tùy chọn làm tăng câu trả lời đoán nhưng không cải thiện task success, cần điều chỉnh prompt hoặc chuyển quyết định no-evidence về tầng orchestration.

## 12. Quan sát và xử lý trong vận hành

Mỗi request nên có correlation ID để theo dõi:

- Trạng thái retrieval: found, empty, insufficient, no-authorized-evidence hoặc failed.
- Số chunk trước và sau filter.
- Số chunk bị loại bởi threshold, metadata filter và evidence validation.
- Lý do context rỗng hoặc chưa đủ.
- Có bật `allowEmptyContext` hay không.
- Chế độ phản hồi: grounded, partial, abstain, clarification hoặc fallback.
- Phiên bản retriever, embedding model, prompt và chat model.
- Số token, độ trễ và chi phí của từng lần thử.

Không ghi toàn bộ câu hỏi, tài liệu hoặc dữ liệu cá nhân vào log nếu không cần thiết. Dùng ID, trạng thái và metadata tối thiểu; giới hạn quyền truy cập và thời gian lưu theo chính sách dữ liệu.

Khi empty retrieval rate tăng đột ngột, kiểm tra:

1. Vector store có hoạt động và index có sẵn sàng không?
2. Pipeline ingestion có bị trễ hoặc thất bại không?
3. Metadata và filter có thay đổi không?
4. Embedding model hoặc normalization profile có không tương thích với chỉ mục không?
5. Threshold hoặc top-k có vừa được thay đổi không?
6. Truy vấn có bị rewriting làm lệch ý định không?

Không điều chỉnh threshold trước khi biết nguyên nhân. Một filter sai hoặc index thiếu dữ liệu không được sửa bằng cách nới ngưỡng similarity.

## 13. Quy trình triển khai

Có thể triển khai chính sách context rỗng theo trình tự:

1. Xác định sản phẩm có cho phép trả lời bằng kiến thức nền hay chỉ bằng kho tài liệu.
2. Phân biệt empty retrieval, insufficient evidence, no authorized evidence và retrieval failure.
3. Chọn hành vi mặc định: dừng generation, abstain, clarification, partial answer hoặc fallback.
4. Cấu hình `ContextualQueryAugmenter.allowEmptyContext` phù hợp với hành vi đó.
5. Nếu bật, cung cấp chỉ dẫn rõ ràng cho prompt khi context rỗng.
6. Thực hiện evidence coverage check cho trường hợp context có tài liệu nhưng chưa đủ.
7. Giữ filter quyền truy cập trong mọi nhánh, kể cả truy xuất bổ sung.
8. Kiểm thử câu hỏi có đáp án, không có đáp án, thiếu bằng chứng, sai quyền và lỗi kỹ thuật.
9. Theo dõi unsupported answer, correct abstention, false abstention, latency và chi phí.
10. Đánh giá lại khi thay model, prompt, corpus hoặc retrieval configuration.

## 14. Checklist trước khi bật allowEmptyContext

- [ ] Đã xác định chính sách khi không có tài liệu phù hợp.
- [ ] Đã phân biệt no-evidence với lỗi kỹ thuật của retriever.
- [ ] Đã phân biệt context rỗng với context có nhưng không đủ bằng chứng.
- [ ] Đã quyết định có cho phép fallback sang kiến thức nền hay không.
- [ ] Prompt dành cho context rỗng nêu rõ giới hạn và quy tắc citation.
- [ ] Ứng dụng không tạo citation khi không có nguồn.
- [ ] Filter tenant và quyền vẫn được áp dụng khi context rỗng.
- [ ] Không tự động bỏ filter hoặc hạ threshold để ép có kết quả.
- [ ] Có kiểm thử abstention, partial answer và clarification.
- [ ] Có đo unsupported answer rate và false abstention rate.
- [ ] Có log trạng thái retrieval và lý do context rỗng.
- [ ] Đã xác minh API theo phiên bản Spring AI của dự án.

`allowEmptyContext` hữu ích khi ứng dụng muốn chủ động xử lý câu hỏi ngay cả khi retriever không tìm được tài liệu. Nhưng chất lượng phụ thuộc vào chính sách đi kèm: mô hình phải biết giới hạn của context, ứng dụng phải phân biệt thiếu bằng chứng với lỗi kỹ thuật và quyền truy cập vẫn phải được kiểm soát ở phía server. Khi các trạng thái và hành động được định nghĩa rõ, RAG có thể từ chối đúng lúc, trả lời một phần có căn cứ hoặc dùng fallback được công bố minh bạch thay vì tạo ra câu trả lời không được nguồn hỗ trợ.
