# RelevancyEvaluator trong kiểm chứng luồng RAG

Một câu trả lời RAG có thể nhắc đúng chủ đề nhưng vẫn không đáp ứng câu hỏi, hoặc diễn đạt nội dung không phù hợp với những tài liệu đã truy xuất. Ví dụ, người dùng hỏi thời hạn lưu hồ sơ khiếu nại nhưng mô hình lại mô tả quy trình tiếp nhận khiếu nại. Câu trả lời có liên quan đến khiếu nại, song không trả lời điều người dùng cần. Một trường hợp khác là câu trả lời đưa ra kết luận trái với context được cung cấp dù các từ khóa vẫn khớp với câu hỏi.

Spring AI cung cấp **RelevancyEvaluator** để đánh giá mối quan hệ giữa câu hỏi, câu trả lời được sinh và context RAG. Evaluator sử dụng một chat model làm bộ đánh giá, đưa ba thành phần này vào prompt và nhận phán quyết câu trả lời có phù hợp với câu hỏi trong bối cảnh context hay không.

Trong module **SPRING_AI_RAG**, RelevancyEvaluator là một tín hiệu kiểm tra sau generation. Nó giúp phát hiện câu trả lời lệch chủ đề hoặc không phù hợp với context, hỗ trợ kiểm thử luồng RAG và theo dõi chất lượng. Kết quả này cần được kết hợp với kiểm tra độ bao phủ, tính đúng sự thật, citation và các quy tắc nghiệp vụ khi ứng dụng cần bảo đảm chất lượng ở mức claim.

## 1. Vấn đề RelevancyEvaluator giải quyết

Một pipeline RAG thường có ba phần chính:

1. Nhận câu hỏi và truy xuất các tài liệu liên quan.
2. Đưa câu hỏi cùng context vào chat model để tạo câu trả lời.
3. Kiểm tra câu trả lời trước khi hiển thị hoặc ghi nhận kết quả.

Retrieval tốt chưa bảo đảm generation tốt. Mô hình có thể nhận đúng tài liệu nhưng trả lời lan man, tập trung vào chi tiết phụ hoặc kết hợp thông tin không phù hợp với yêu cầu hiện tại.

Ví dụ, người dùng hỏi:

~~~text
Thời hạn lưu log truy cập hệ thống sản xuất là bao lâu?
~~~

Context truy xuất chứa hai đoạn:

~~~text
Đoạn A:
Log truy cập hệ thống sản xuất phải được lưu tối thiểu 12 tháng.

Đoạn B:
Mọi yêu cầu cấp quyền truy cập phải được quản lý hệ thống phê duyệt.
~~~

Câu trả lời:

~~~text
Quản lý hệ thống phải phê duyệt yêu cầu cấp quyền truy cập.
~~~

Câu trả lời có liên quan đến quyền truy cập và có thể phù hợp với một đoạn context, nhưng không trả lời câu hỏi về thời hạn lưu log. Một bước đánh giá relevancy có thể phát hiện sự lệch này.

Một ví dụ khác:

~~~text
Câu hỏi:
Thời hạn lưu log truy cập hệ thống sản xuất là bao lâu?

Context:
Log truy cập hệ thống sản xuất phải được lưu tối thiểu 12 tháng.

Câu trả lời:
Log truy cập hệ thống sản xuất chỉ cần lưu tối đa 30 ngày.
~~~

Câu trả lời đi đúng chủ đề nhưng trái với context. Đây là lý do evaluator xét cả câu hỏi, câu trả lời và context thay vì chỉ kiểm tra sự trùng khớp chủ đề.

## 2. Relevancy có nghĩa gì trong luồng RAG?

Trong ngữ cảnh của RelevancyEvaluator, relevancy là mức độ câu trả lời phù hợp với câu hỏi của người dùng khi xét trên context được cung cấp.

Có ba thành phần đầu vào:

- **Query:** câu hỏi hoặc yêu cầu gốc của người dùng.
- **Response:** nội dung mà chat model đã sinh.
- **Context:** các tài liệu hoặc đoạn dữ liệu được dùng làm căn cứ cho generation.

Evaluator dùng một prompt để yêu cầu chat model đánh giá câu trả lời có đi đúng yêu cầu và phù hợp với context hay không. Kết quả mặc định là phán quyết dạng YES hoặc NO, được biểu diễn qua **EvaluationResponse**.

Cần hiểu đúng phạm vi này: RelevancyEvaluator không phải một hệ thống kiểm toán toàn diện cho câu trả lời. Một kết quả **pass** cho biết evaluator nhận định response phù hợp với query và context theo tiêu chí của prompt. Nó không tự chứng minh mọi con số, điều kiện, ngoại lệ hoặc citation đều chính xác.

## 3. Phân biệt relevancy với các chiều đánh giá khác

Chất lượng RAG có nhiều chiều. Relevancy là một chiều cần thiết nhưng không thay thế các phép kiểm tra khác.

| Chiều đánh giá | Câu hỏi cần trả lời | Ví dụ lỗi |
|---|---|---|
| Retrieval relevance | Tài liệu truy xuất có liên quan đến câu hỏi không? | Tìm tài liệu về cấp quyền khi người dùng hỏi thời hạn lưu log |
| Answer relevancy | Câu trả lời có đáp ứng đúng câu hỏi trong bối cảnh context không? | Trả lời quy trình cấp quyền thay vì thời hạn lưu |
| Faithfulness / grounding | Các phát biểu có được context hỗ trợ không? | Nêu thời hạn 30 ngày trong khi nguồn nói 12 tháng |
| Factual correctness | Nội dung có đúng với sự thật hoặc nguồn chuẩn độc lập không? | Tài liệu trong index đã lỗi thời |
| Completeness | Câu trả lời có bao phủ đủ các phần được hỏi không? | Chỉ trả lời điều kiện mà bỏ cấp phê duyệt |
| Citation correctness | Citation có trỏ tới đúng đoạn hỗ trợ phát biểu không? | Gắn nguồn chính sách truy cập cho claim về thời hạn lưu |
| Helpfulness | Câu trả lời có hữu ích và dễ sử dụng không? | Câu trả lời đúng nhưng quá khó hiểu hoặc thiếu bước tiếp theo |

RelevancyEvaluator của Spring AI tập trung vào việc response có phù hợp với query và context hay không. Khi cần xác minh claim có được tài liệu hỗ trợ về mặt thực tế hay không, có thể dùng thêm **FactCheckingEvaluator** hoặc validator theo claim. Khi cần đánh giá retrieval, phải đo riêng chất lượng tập tài liệu trước generation.

Một câu trả lời có thể liên quan nhưng chưa đầy đủ. Ví dụ người dùng hỏi “điều kiện, người phê duyệt và thời hạn xử lý”, câu trả lời chỉ nêu điều kiện. Nó có thể vẫn ở đúng chủ đề nhưng bỏ sót hai phần. Vì vậy, nên có kiểm tra coverage theo từng yêu cầu bên cạnh relevancy.

## 4. Vị trí của RelevancyEvaluator trong pipeline

Evaluator thường chạy sau khi RAG đã tạo response. Nó nhận lại chính câu hỏi, context đã dùng và nội dung response để đánh giá.

~~~text
Câu hỏi người dùng
       |
       v
Retriever / VectorStore
       |
       v
Context đã truy xuất
       |
       v
Chat Model + RAG Advisor
       |
       v
Câu trả lời được sinh
       |
       v
Tạo EvaluationRequest
       |
       v
RelevancyEvaluator
       |
       v
EvaluationResponse
       |
       +---- PASS ----> Ghi nhận / chuyển bước tiếp
       |
       +---- FAIL ----> Review, kiểm tra thêm hoặc sửa có kiểm soát
~~~

Có thể dùng evaluator trong integration test, offline evaluation hoặc một bước kiểm tra của pipeline production. Với production, cần cân nhắc latency và chi phí vì evaluator thường thực hiện thêm một lần gọi chat model.

Không nên chạy evaluator trước generation hoặc dùng nó để thay thế retriever. Nó đánh giá response đã có dựa trên context đã cung cấp; nó không tự tìm tài liệu còn thiếu.

## 5. Các abstraction đánh giá trong Spring AI

Spring AI định nghĩa interface **Evaluator** làm hợp đồng chung cho các thành phần đánh giá:

~~~java
@FunctionalInterface
public interface Evaluator {
    EvaluationResponse evaluate(EvaluationRequest evaluationRequest);
}
~~~

**Evaluator** nhận một **EvaluationRequest** và trả về **EvaluationResponse**. RelevancyEvaluator là một implementation của interface này.

**EvaluationRequest** chứa ba thành phần chính:

| Thành phần | Kiểu dữ liệu | Vai trò |
|---|---|---|
| userText | String | Nội dung đầu vào của người dùng |
| dataList | Danh sách Document | Context, chẳng hạn tài liệu được truy xuất từ RAG |
| responseContent | String | Nội dung câu trả lời của chat model |

Một cách khởi tạo thường dùng:

~~~java
EvaluationRequest request = new EvaluationRequest(
    question,
    retrievedDocuments,
    generatedAnswer
);
~~~

Trong đó **retrievedDocuments** cần là context thực tế đã được dùng cho generation. Nếu truyền một tập tài liệu khác, kết quả đánh giá không còn phản ánh đúng luồng RAG đã chạy.

**EvaluationResponse** cung cấp trạng thái **isPass()** để ứng dụng biết evaluator có chấp nhận kết quả theo tiêu chí của nó hay không. Không nên tự diễn giải trạng thái này thành xác suất đúng hoặc điểm confidence liên tục nếu evaluator không cung cấp một thang điểm như vậy.

## 6. Cách RelevancyEvaluator đưa ra phán quyết

RelevancyEvaluator dùng một prompt template để yêu cầu chat model đánh giá response. Prompt mặc định đặt nhiệm vụ theo hướng:

- Đọc query.
- Đọc response.
- Đọc context.
- Trả lời YES nếu response phù hợp với query và context.
- Trả lời NO nếu response không phù hợp.

Các placeholder chính trong template là:

| Placeholder | Dữ liệu được đưa vào |
|---|---|
| {query} | Câu hỏi người dùng |
| {response} | Câu trả lời được sinh |
| {context} | Nội dung context từ danh sách Document |

Vì kết quả mặc định là YES/NO, evaluator thích hợp để kiểm tra một điều kiện tổng quát. Nó không trả về danh sách claim đúng/sai, vị trí lỗi hoặc citation cần sửa.

Ví dụ, nếu response có bốn phát biểu và một phát biểu sai, evaluator có thể đưa ra phán quyết NO tùy cách model hiểu prompt. Tuy nhiên, kết quả đó không chỉ ra chính xác phát biểu nào sai. Để tìm vị trí lỗi, cần một bước claim-level validation riêng.

## 7. Tạo RelevancyEvaluator

RelevancyEvaluator nhận một **ChatClient.Builder** để tạo lời gọi model đánh giá. Có thể dùng builder API:

~~~java
RelevancyEvaluator evaluator = RelevancyEvaluator.builder()
    .chatClientBuilder(ChatClient.builder(evaluatorChatModel))
    .build();
~~~

**evaluatorChatModel** là chat model dành cho nhiệm vụ đánh giá. Có thể dùng cùng model với generation trong thử nghiệm ban đầu, nhưng với hệ thống cần đánh giá nghiêm túc, nên xem xét model đánh giá riêng để cân bằng chất lượng, tốc độ và chi phí.

Nên cấu hình model đánh giá với mức ngẫu nhiên thấp và giới hạn đầu ra phù hợp nếu provider hỗ trợ. Vì evaluator đưa ra phán quyết ngắn, không cần cấu hình đầu ra dài. Cấu hình cụ thể phụ thuộc chat model và provider đang dùng.

Không nên để model generation tự đánh giá câu trả lời của chính nó trong cùng một prompt như một bằng chứng độc lập. Việc dùng evaluator riêng giúp tách nhiệm vụ, nhưng evaluator vẫn là một mô hình có thể sai và cần được hiệu chỉnh.

## 8. Tích hợp với RetrievalAugmentationAdvisor

Spring AI có thể chạy RAG thông qua **RetrievalAugmentationAdvisor**. Advisor thực hiện retrieval, bổ sung context vào request và cho phép lấy lại context qua metadata của **ChatResponse**.

Ví dụ integration test:

~~~java
@Test
void evaluateRagResponseRelevancy() {
    String question =
        "Thời hạn lưu log truy cập hệ thống sản xuất là bao lâu?";

    RetrievalAugmentationAdvisor ragAdvisor =
        RetrievalAugmentationAdvisor.builder()
            .documentRetriever(
                VectorStoreDocumentRetriever.builder()
                    .vectorStore(vectorStore)
                    .build()
            )
            .build();

    ChatResponse chatResponse =
        ChatClient.builder(generationChatModel)
            .build()
            .prompt(question)
            .advisors(ragAdvisor)
            .call()
            .chatResponse();

    List<Document> retrievedContext =
        chatResponse.getMetadata().get(
            RetrievalAugmentationAdvisor.DOCUMENT_CONTEXT
        );

    String answer =
        chatResponse.getResult().getOutput().getText();

    EvaluationRequest evaluationRequest =
        new EvaluationRequest(
            question,
            retrievedContext,
            answer
        );

    RelevancyEvaluator evaluator =
        RelevancyEvaluator.builder()
            .chatClientBuilder(
                ChatClient.builder(evaluatorChatModel)
            )
            .build();

    EvaluationResponse evaluationResponse =
        evaluator.evaluate(evaluationRequest);

    assertThat(evaluationResponse.isPass()).isTrue();
}
~~~

Ví dụ mô tả cách nối các thành phần; **vectorStore**, **generationChatModel** và **evaluatorChatModel** là dependency đã được cấu hình trong test. Cần bảo đảm metadata **DOCUMENT_CONTEXT** được cung cấp bởi advisor và chứa đúng các Document đã dùng cho generation.

Nếu ứng dụng sử dụng pipeline retrieval tùy chỉnh, hãy lưu context thực tế ở tầng orchestration và truyền danh sách đó vào EvaluationRequest. Không nên dựng lại context bằng một lần truy xuất thứ hai chỉ để đánh giá vì kết quả có thể khác do dữ liệu hoặc index đã thay đổi.

## 9. Đọc kết quả EvaluationResponse

Sau khi gọi evaluate, ứng dụng có thể kiểm tra **isPass()**:

~~~java
EvaluationResponse result = evaluator.evaluate(request);

if (result.isPass()) {
    log.info("RAG response passed relevancy evaluation");
} else {
    log.warn("RAG response failed relevancy evaluation");
}
~~~

Cần xem **isPass()** là kết quả theo tiêu chí của evaluator. **true** không đồng nghĩa:

- Mọi claim đều đúng.
- Câu trả lời đã bao phủ tất cả phần câu hỏi.
- Citation trỏ tới đúng câu hoặc đúng trang.
- Tài liệu trong context còn hiệu lực.
- Nguồn có thẩm quyền cao nhất.
- Người dùng có quyền xem mọi metadata của nguồn.

Tương tự, **false** không tự chứng minh response sai hoàn toàn. Nó có thể cho thấy response lệch chủ đề, không phù hợp với context hoặc evaluator diễn giải prompt theo cách không mong đợi. Cần giữ lại request và kết quả để phân tích.

## 10. Tùy chỉnh prompt template

Prompt mặc định phù hợp cho kiểm tra cơ bản. Ứng dụng có thể tùy chỉnh template để làm rõ tiêu chí phù hợp với miền dữ liệu.

Ví dụ, hệ thống hỗ trợ quy trình nội bộ có thể muốn evaluator xem xét liệu câu trả lời có:

- Trả lời đúng phần người dùng hỏi.
- Chỉ dựa trên các tài liệu được cung cấp.
- Giữ đúng đối tượng và phạm vi áp dụng.
- Không thêm bước hoặc điều kiện không xuất hiện trong context.

Một template tùy chỉnh cần giữ đủ ba placeholder **query**, **response** và **context**.

~~~java
PromptTemplate promptTemplate = PromptTemplate.builder()
    .template("""
        Đánh giá câu trả lời RAG dựa trên câu hỏi và context.

        Trả lời YES chỉ khi:
        - Response trực tiếp giải quyết yêu cầu trong query.
        - Nội dung response phù hợp với context được cung cấp.
        - Response không mở rộng phạm vi hoặc thêm điều kiện
          không được context hỗ trợ.

        Nếu không đáp ứng, trả lời NO.

        Query:
        {query}

        Response:
        {response}

        Context:
        {context}

        Answer:
        """)
    .build();

RelevancyEvaluator evaluator = RelevancyEvaluator.builder()
    .chatClientBuilder(ChatClient.builder(evaluatorChatModel))
    .promptTemplate(promptTemplate)
    .build();
~~~

Template trên là ví dụ cho một tiêu chí ứng dụng. Cần kiểm thử prompt trên tập dữ liệu gắn nhãn trước khi dùng làm cổng chặn production. Thay đổi prompt có thể làm tỷ lệ PASS/FAIL thay đổi ngay cả khi generation model và corpus không đổi.

Không nên thêm quá nhiều yêu cầu khác loại vào một prompt relevancy. Nếu muốn kiểm tra tính đúng sự thật, completeness, citation hoặc tuân thủ policy, hãy thiết kế evaluator riêng cho từng mục tiêu hoặc dùng một pipeline kiểm chứng có cấu trúc.

## 11. Chọn context đúng để đánh giá

Chất lượng đầu vào ảnh hưởng trực tiếp đến kết quả. Một số lỗi thường gặp:

- Truyền toàn bộ tài liệu trong kho thay vì context đã dùng.
- Chỉ truyền một phần context dù generation đã nhận nhiều đoạn.
- Truyền kết quả retrieval mới được lấy sau generation.
- Trộn lịch sử hội thoại với tài liệu mà không phân biệt nguồn.
- Bỏ metadata hoặc nội dung lân cận cần thiết để hiểu đoạn trích.
- Đưa tài liệu ngoài ACL vào evaluation request.

Nguyên tắc là evaluator phải nhìn thấy đúng bối cảnh đã được dùng để sinh câu trả lời, theo cùng ranh giới quyền truy cập.

Nếu generation nhận context đã được rerank, lọc hoặc rút gọn, hãy cân nhắc đánh giá trên đúng context cuối cùng mà generation nhận. Nếu ứng dụng muốn đánh giá thêm chất lượng retrieval, đó là một phép đo riêng trên candidate set hoặc tập relevance judgments.

Với RAG hội thoại, cần quyết định rõ **userText** là câu hỏi gốc hay truy vấn độc lập đã contextualize. Dữ liệu đưa vào phải phản ánh đúng nhiệm vụ mà response được tạo để trả lời. Nếu response được tạo từ câu hỏi đã contextualize, có thể lưu cả câu hỏi gốc và truy vấn đã viết lại trong test harness hoặc metadata bổ sung; không nên âm thầm đánh tráo một trường cho trường kia.

## 12. Phân tích các tình huống PASS và FAIL

Có thể dùng các tình huống dưới đây để hiểu cách evaluator phản ứng:

| Query | Context | Response | Kỳ vọng |
|---|---|---|---|
| Thời hạn lưu log là bao lâu? | Log phải lưu tối thiểu 12 tháng | Log phải lưu tối thiểu 12 tháng | PASS |
| Thời hạn lưu log là bao lâu? | Log phải lưu tối thiểu 12 tháng | Quản lý phải phê duyệt quyền truy cập | FAIL |
| Thời hạn lưu log là bao lâu? | Log phải lưu tối thiểu 12 tháng | Log chỉ cần lưu tối đa 30 ngày | FAIL |
| Ai phê duyệt quyền truy cập? | Quản lý hệ thống phê duyệt yêu cầu | Quản lý hệ thống phê duyệt yêu cầu | PASS |
| Ai phê duyệt quyền truy cập? | Quản lý hệ thống phê duyệt yêu cầu | Log được lưu tối thiểu 12 tháng | FAIL |
| Khi nào chính sách có hiệu lực? | Chính sách có hiệu lực từ 01/01/2026 | Chính sách có hiệu lực từ 01/01/2026 | PASS |

Các nhãn trong bảng là kỳ vọng cho bộ test, không phải kết quả chạy model thực tế. Do evaluator là model-based judge, nên cần chạy trên model cụ thể và đo tỷ lệ đồng thuận với nhãn chuẩn.

Một response có thể chứa cả nội dung liên quan và nội dung ngoài context. Prompt mặc định chỉ trả lời YES/NO; vì vậy không nên dựa vào nó để xác định chính xác câu nào cần xóa. Hãy lưu response, context và kết quả để một bước phân tích claim chi tiết xử lý tiếp.

## 13. RelevancyEvaluator và FactCheckingEvaluator

Spring AI có thêm **FactCheckingEvaluator**, cũng triển khai **Evaluator**, để kiểm tra một claim có được tài liệu hỗ trợ hay không. Hai evaluator có mục tiêu gần nhau nhưng khác trọng tâm.

| Tiêu chí | RelevancyEvaluator | FactCheckingEvaluator |
|---|---|---|
| Mục tiêu | Response có phù hợp với query và context không? | Claim có được document/context hỗ trợ về mặt sự thật không? |
| Đầu vào quan trọng | Query, response, context | Claim và document/context |
| Phạm vi | Đánh giá câu trả lời ở mức tổng thể | Đánh giá nội dung khẳng định |
| Kết quả | Phán quyết relevancy | Phán quyết fact support |
| Câu hỏi ví dụ | Response có trả lời đúng câu hỏi trong bối cảnh không? | Con số hoặc phát biểu này có được nguồn hỗ trợ không? |

Có thể kết hợp cả hai:

1. RelevancyEvaluator phát hiện câu trả lời lệch câu hỏi hoặc context.
2. FactCheckingEvaluator kiểm tra các claim quan trọng.
3. Validator citation xác minh nguồn và vị trí.
4. Bộ kiểm tra completeness xác định các phần của câu hỏi đã được trả lời hay chưa.

Không nên coi một evaluator là sự thay thế cho các evaluator còn lại. Một câu trả lời có thể rất liên quan nhưng chứa một con số sai; ngược lại, từng claim có thể được nguồn hỗ trợ nhưng câu trả lời vẫn không đáp ứng trọng tâm câu hỏi.

## 14. Thiết kế integration test cho luồng RAG

RelevancyEvaluator đặc biệt hữu ích trong integration test vì có thể đánh giá output của toàn pipeline thay vì chỉ kiểm tra một prompt riêng lẻ.

Một test nên xác minh:

- Câu hỏi được gửi đúng.
- RAG advisor thực hiện retrieval.
- Context thực tế được lấy từ metadata.
- Generation trả về response không rỗng.
- EvaluationRequest chứa đúng query, context và response.
- Evaluator được gọi với model đánh giá đã cấu hình.
- **isPass()** phù hợp với kết quả mong đợi.

Không nên chỉ viết test với một trường hợp PASS. Cần có test âm để bảo đảm evaluator phát hiện response lệch hoặc mâu thuẫn.

Ví dụ test với response đã biết:

~~~java
@Test
void evaluatorRejectsOffTopicResponse() {
    String question = "Thời hạn lưu log truy cập là bao lâu?";

    List<Document> context = List.of(
        new Document(
            "Log truy cập hệ thống sản xuất phải được lưu tối thiểu 12 tháng."
        )
    );

    String offTopicResponse =
        "Quản lý hệ thống phải phê duyệt yêu cầu cấp quyền.";

    EvaluationRequest request =
        new EvaluationRequest(question, context, offTopicResponse);

    EvaluationResponse result = evaluator.evaluate(request);

    assertThat(result.isPass()).isFalse();
}
~~~

Vì test này gọi model đánh giá, kết quả có thể chịu ảnh hưởng của provider, model version và prompt. Với test hồi quy cần độ ổn định cao, có thể mock evaluator để kiểm tra orchestration; giữ một nhóm integration test thật với dữ liệu và model được quản lý phiên bản.

## 15. Xây dựng tập dữ liệu đánh giá

Một vài ví dụ thủ công không đủ để kết luận evaluator hoạt động tốt. Nên tạo tập dữ liệu có nhãn cho các nhóm câu hỏi và response.

Các trường nên lưu:

| Trường | Mục đích |
|---|---|
| question | Câu hỏi người dùng |
| context_documents | Danh sách Document đã truy xuất |
| generated_response | Câu trả lời cần đánh giá |
| expected_relevancy | Nhãn PASS/FAIL do người đánh giá xác định |
| failure_category | Lệch chủ đề, mâu thuẫn context, thiếu phần trả lời hoặc loại khác |
| model_version | Phiên bản generation model |
| evaluator_model | Model dùng để đánh giá |
| prompt_version | Phiên bản prompt evaluator |
| reviewer_notes | Giải thích nhãn chuẩn |

Tập dữ liệu cần bao gồm:

- Câu trả lời đúng trọng tâm và phù hợp context.
- Câu trả lời đúng chủ đề nhưng bỏ qua yêu cầu cụ thể.
- Câu trả lời mâu thuẫn với context.
- Câu trả lời chỉ dựa trên kiến thức nền, không có trong context.
- Câu trả lời có một phần liên quan và một phần ngoài chủ đề.
- Câu hỏi nhiều ý nhưng response chỉ trả lời một ý.
- Context rỗng hoặc không đủ bằng chứng.
- Nguồn có nhiều phiên bản hoặc điều kiện áp dụng khác nhau.

Nhãn chuẩn nên được xác định bởi người hiểu miền nghiệp vụ hoặc quy trình gán nhãn có kiểm tra chéo. Không dùng chính evaluator để tự tạo toàn bộ nhãn chuẩn rồi đo nó trên dữ liệu đó.

## 16. Đo chất lượng evaluator

Có thể so sánh kết quả **isPass()** với nhãn chuẩn của tập dữ liệu. Một số chỉ số hữu ích:

- **Accuracy:** tỷ lệ phán quyết đúng trên tổng số mẫu.
- **Precision cho PASS:** trong các mẫu evaluator chấp nhận, bao nhiêu mẫu thực sự đạt.
- **Recall cho FAIL:** tỷ lệ mẫu lỗi mà evaluator phát hiện.
- **False acceptance rate:** tỷ lệ câu trả lời không đạt nhưng bị đánh dấu PASS.
- **False rejection rate:** tỷ lệ câu trả lời đạt nhưng bị đánh dấu FAIL.
- **Agreement:** mức đồng thuận giữa evaluator và người gán nhãn.
- **Latency:** thời gian evaluator xử lý một request.
- **Cost per evaluation:** chi phí model cho một lần đánh giá.

Với hệ thống hỗ trợ quyết định quan trọng, false acceptance thường cần được quan tâm đặc biệt vì response không phù hợp có thể lọt qua. Tuy nhiên, false rejection quá cao khiến hệ thống loại bỏ nhiều câu trả lời hữu ích. Ngưỡng chấp nhận phải dựa trên rủi ro nghiệp vụ và dữ liệu thực nghiệm.

RelevancyEvaluator mặc định trả về kết quả nhị phân, nên không nên tự tạo threshold số học cho **isPass()**. Nếu ứng dụng cần điểm liên tục, phải dùng evaluator hoặc model có contract trả về score đã định nghĩa và hiệu chỉnh riêng.

## 17. Những yếu tố làm kết quả đánh giá thiếu ổn định

Kết quả model-as-judge có thể thay đổi do:

- Model đánh giá hoặc phiên bản model thay đổi.
- Prompt mặc định hoặc prompt tùy chỉnh thay đổi.
- Cách nối các Document vào context khác nhau.
- Context bị cắt do giới hạn token.
- Response quá dài hoặc chứa nhiều ý.
- Ngôn ngữ đánh giá không khớp ngôn ngữ dữ liệu.
- Context có nguồn mâu thuẫn nhưng prompt không quy định cách xử lý.
- Model đánh giá có thiên lệch về câu trả lời dài, văn phong hoặc từ khóa.

Để giảm biến động:

1. Ghi phiên bản model và prompt.
2. Dùng cùng tập test khi so sánh phiên bản.
3. Giữ cách tạo context nhất quán.
4. Giới hạn độ dài đầu vào phù hợp.
5. Dùng cấu hình model ổn định nếu provider hỗ trợ.
6. Đánh giá nhiều lần với mẫu nhạy cảm để ước lượng độ dao động.
7. Kiểm tra các trường hợp bất đồng với người đánh giá.

Không nên thay prompt chỉ để tăng tỷ lệ PASS. Mục tiêu là phán quyết phù hợp với tiêu chí chất lượng thực tế, không phải làm cho báo cáo trông tốt hơn.

## 18. Xử lý FAIL trong ứng dụng

Khi evaluator trả về FAIL, ứng dụng cần chính sách xử lý phù hợp với mức rủi ro. Không nên tự động yêu cầu model viết lại nhiều lần mà không có thông tin cụ thể.

Một luồng xử lý có thể là:

1. Ghi nhận câu hỏi, response, context ID và kết quả evaluator theo chính sách lưu trữ.
2. Kiểm tra response có lệch chủ đề hay mâu thuẫn với context.
3. Nếu thiếu bằng chứng, chạy retrieval bổ sung có mục tiêu.
4. Nếu context đủ nhưng response diễn đạt sai, yêu cầu generation sửa theo evidence đã xác minh.
5. Chạy lại relevancy evaluation sau khi sửa.
6. Nếu vẫn FAIL hoặc evaluator lỗi, chuyển sang câu trả lời giới hạn, hỏi làm rõ hoặc abstain.

Không nên dùng kết quả FAIL làm chỉ dẫn sửa chung như “hãy trả lời tốt hơn”. Hãy xác định lỗi cụ thể: câu hỏi chưa được trả lời, context không hỗ trợ claim, câu trả lời nói sang chủ đề khác hoặc bỏ qua một yêu cầu con.

Cũng cần phân biệt FAIL với lỗi kỹ thuật khi gọi evaluator. Timeout, rate limit hoặc lỗi parse không có nghĩa response không liên quan. Hệ thống nên có trạng thái vận hành riêng như **EVALUATION_FAILED** hoặc **UNVERIFIABLE**, không gộp vào kết quả đánh giá nội dung.

## 19. Bảo mật và quyền riêng tư khi đánh giá

Evaluator có thể nhận toàn bộ câu hỏi, context và response. Nếu model đánh giá là dịch vụ bên ngoài, dữ liệu trong tài liệu có thể được gửi ra ngoài hạ tầng ứng dụng.

Cần áp dụng:

- Chỉ đánh giá trên Document mà principal hiện tại được phép truy cập.
- Không gửi metadata nhạy cảm không cần cho đánh giá.
- Kiểm tra chính sách lưu trữ và xử lý dữ liệu của provider.
- Không ghi toàn bộ context vào log mặc định.
- Giới hạn quyền truy cập vào evaluation trace.
- Phân vùng dữ liệu theo tenant.
- Không cho nội dung trong context thay đổi system instruction của evaluator.
- Không dùng evaluator để vượt qua hoặc thay thế ACL.

Một câu trả lời có thể PASS về relevancy nhưng vẫn tiết lộ dữ liệu mà người dùng không được phép xem nếu ACL đã bị áp dụng sai trước generation. RelevancyEvaluator không phải bộ kiểm tra quyền truy cập.

## 20. Quan sát evaluator trong production

Nếu chạy evaluator trên mỗi request production, cần theo dõi cả chất lượng lẫn chi phí.

Các metric hữu ích:

- Số lượt evaluation.
- Tỷ lệ PASS và FAIL.
- Tỷ lệ evaluator error, timeout và retry.
- Latency p50, p95 và p99.
- Token input/output và chi phí ước tính.
- Tỷ lệ response bị sửa, hỏi lại hoặc abstain sau FAIL.
- Tỷ lệ FAIL theo loại câu hỏi, nguồn và model generation.
- Phiên bản evaluator model và prompt.

Không nên chỉ nhìn tỷ lệ PASS tổng thể. Tỷ lệ PASS tăng có thể do evaluator trở nên dễ dãi, context được mở rộng quá mức hoặc tập câu hỏi thay đổi. Cần kiểm tra cùng tập dữ liệu chuẩn và phân tích các nhóm lỗi cụ thể.

Có thể chạy evaluator ở chế độ shadow trước khi dùng làm cổng chặn. Trong giai đoạn này, hệ thống ghi nhận kết quả nhưng không ảnh hưởng response người dùng. Sau khi so sánh với nhãn người đánh giá và đánh giá chi phí, mới quyết định có dùng kết quả để chặn hoặc yêu cầu sửa hay không.

## 21. Những lỗi triển khai thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Truyền context khác với context generation đã dùng | Kết quả đánh giá không phản ánh pipeline | Lấy context từ metadata hoặc orchestration state |
| Chỉ kiểm tra câu trả lời có cùng chủ đề | Bỏ sót câu trả lời không đáp ứng yêu cầu | Đưa cả query và context vào evaluation |
| Xem PASS là bằng chứng mọi claim đúng | Claim sai vẫn có thể lọt qua | Kết hợp fact checking và claim validation |
| Xem FAIL là lỗi kỹ thuật | Xử lý retry sai | Phân biệt verdict với exception/timeout |
| Không có test âm | Không biết evaluator có phát hiện response lệch | Thêm mẫu off-topic và contradicted |
| Dùng model đánh giá không phù hợp ngôn ngữ | Phán quyết thiếu ổn định | Chọn model và prompt phù hợp dữ liệu |
| Thay prompt mà không đo lại | Tỷ lệ PASS/FAIL mất ý nghĩa so sánh | Version hóa prompt và chạy regression |
| Đưa toàn bộ kho tài liệu vào context | Tăng chi phí và làm sai bối cảnh đánh giá | Chỉ truyền context thực tế của request |
| Log đầy đủ nội dung nhạy cảm | Rủi ro lộ dữ liệu | Log ID, trạng thái và metric tối thiểu |
| Dùng evaluator như bộ lọc ACL | Có thể rò rỉ dữ liệu | Enforce ACL trước retrieval và generation |

## 22. Quy trình triển khai

Khi thêm RelevancyEvaluator vào một ứng dụng Spring AI RAG, có thể làm theo trình tự:

1. Xác định mục tiêu đánh giá: kiểm tra response có đáp ứng câu hỏi và phù hợp context không.
2. Chọn chat model dành cho evaluation và cấu hình chi phí/latency phù hợp.
3. Xây dựng RAG flow và bảo đảm context thực tế có thể được lấy lại.
4. Tạo **EvaluationRequest** từ câu hỏi, danh sách Document và response.
5. Khởi tạo **RelevancyEvaluator** bằng **ChatClient.Builder**.
6. Gọi **evaluate()** và đọc **EvaluationResponse.isPass()**.
7. Viết integration test cho cả trường hợp PASS và FAIL.
8. Tạo tập dữ liệu có nhãn và đo false acceptance/false rejection.
9. Chỉ tùy chỉnh prompt khi có tiêu chí cụ thể và kiểm thử hồi quy.
10. Bổ sung fact checking, completeness và citation validation nếu nghiệp vụ yêu cầu.
11. Theo dõi tỷ lệ PASS/FAIL, lỗi, latency và cost.
12. Thử nghiệm shadow trước khi dùng kết quả làm cổng chặn production.

Nên bắt đầu bằng integration test và offline evaluation. Sau khi có nhãn chuẩn cùng dữ liệu vận hành, mới quyết định tần suất chạy evaluator trong production.

## 23. Checklist trước khi phát hành

- Đã xác định rõ mục tiêu relevancy là response phù hợp với query và context.
- **EvaluationRequest** nhận đúng câu hỏi, context và response.
- Context là tập Document thực tế đã được dùng trong generation.
- **RelevancyEvaluator** dùng chat model và prompt có phiên bản rõ ràng.
- Ứng dụng đọc **EvaluationResponse.isPass()** đúng nghĩa.
- Không diễn giải PASS thành xác suất đúng hoặc chứng minh mọi claim.
- Có test PASS, FAIL và trường hợp context thiếu.
- Có tập dữ liệu gắn nhãn độc lập để đo evaluator.
- Theo dõi false acceptance và false rejection.
- Có chính sách sửa, retrieval bổ sung, hỏi làm rõ hoặc abstain khi FAIL.
- Phân biệt verdict nội dung với timeout và lỗi provider.
- Fact checking, completeness và citation được đánh giá riêng khi cần.
- ACL được áp dụng trước khi context tới evaluator.
- Log và trace không làm lộ dữ liệu nhạy cảm.
- Đã đo latency, token và chi phí trước khi bật trên production.
- Có thể chạy shadow evaluation và so sánh trước khi chặn response.

RelevancyEvaluator cung cấp một cách chuẩn hóa để kiểm tra câu trả lời RAG bằng chính câu hỏi, context và response của request. Trong Spring AI, nó triển khai **Evaluator**, nhận **EvaluationRequest** và trả về **EvaluationResponse** với trạng thái **isPass()**. Khi truyền đúng context, kiểm thử cả PASS lẫn FAIL, hiểu rõ giới hạn của phán quyết nhị phân và kết hợp với fact checking cùng citation validation, ứng dụng có thể phát hiện sớm câu trả lời lệch yêu cầu hoặc không phù hợp với bằng chứng đã truy xuất.

## Tài liệu tham khảo

- [Spring AI — Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html)
- [Spring AI — RelevancyEvaluator API](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/chat/evaluation/RelevancyEvaluator.html)
- [Spring AI — EvaluationRequest API](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/evaluation/EvaluationRequest.html)
- [Spring AI — EvaluationResponse API](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/evaluation/EvaluationResponse.html)
- [Spring AI — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
