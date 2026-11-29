# Evaluator, EvaluationRequest và EvaluationResponse

## Vai trò của bộ đánh giá trong RAG

Một ứng dụng Retrieval-Augmented Generation (RAG) cần kiểm tra câu trả lời sau khi mô hình sinh nội dung. Câu trả lời có thể đúng chủ đề nhưng không được tài liệu truy xuất hỗ trợ, bỏ sót một phần câu hỏi hoặc chứa thông tin không có trong context. Nếu chỉ kiểm tra response có văn bản hay không, hệ thống không biết câu trả lời có liên quan và có căn cứ hay không.

Spring AI cung cấp một abstraction nhỏ để tổ chức bước đánh giá này: `Evaluator` nhận `EvaluationRequest` và trả về `EvaluationResponse`. Ba kiểu này tạo thành hợp đồng chung giữa dữ liệu cần đánh giá, thuật toán đánh giá và kết quả đánh giá.

- **`EvaluationRequest`** đóng gói câu hỏi gốc, danh sách Document làm ngữ cảnh hỗ trợ và nội dung câu trả lời cần kiểm tra.
- **`Evaluator`** định nghĩa thao tác đánh giá. Có thể dùng evaluator dựng sẵn hoặc tự triển khai quy tắc riêng.
- **`EvaluationResponse`** biểu diễn kết quả gồm đạt/không đạt, điểm, phản hồi và metadata bổ sung.

Trong module **SPRING_AI_RAG**, các kiểu này giúp đánh giá câu trả lời dựa trên đúng tài liệu đã truy xuất, hỗ trợ phát hiện nội dung không có căn cứ, kiểm tra chất lượng trong integration test và theo dõi chất lượng RAG qua các lần thay đổi retriever, prompt hoặc model.

Cần phân biệt đánh giá câu trả lời với đánh giá truy xuất. Retrieval evaluation đo việc tìm được tài liệu phù hợp, thường bằng Recall@K, Precision@K hoặc MRR. Answer evaluation kiểm tra nội dung sinh ra có đáp ứng câu hỏi và được context hỗ trợ hay không. Hai bước bổ sung cho nhau: retriever có thể tìm đúng tài liệu nhưng model diễn giải sai; model có thể trả lời trôi chảy nhưng retriever đã bỏ sót bằng chứng quan trọng.

## Evaluator là hợp đồng đánh giá

Trong Spring AI, `org.springframework.ai.evaluation.Evaluator` là một functional interface. Hợp đồng cốt lõi có một phương thức:

~~~java
package org.springframework.ai.evaluation;

@FunctionalInterface
public interface Evaluator {

    EvaluationResponse evaluate(EvaluationRequest evaluationRequest);

}
~~~

Đây là phần chữ ký khái quát của API. Interface còn cung cấp phương thức mặc định `doGetSupportingData(...)` để lấy văn bản hỗ trợ từ danh sách Document trong request. Vì là functional interface, `Evaluator` có thể được triển khai bằng class, lambda hoặc method reference nếu logic đánh giá đơn giản.

Một evaluator có thể dựa trên:

- **Quy tắc xác định:** kiểm tra response không rỗng, có định dạng hợp lệ hoặc có citation marker bắt buộc.
- **Model-as-a-judge:** gửi câu hỏi, context và câu trả lời đến một model khác để đánh giá mức liên quan hoặc tính được hỗ trợ.
- **Kiểm tra nghiệp vụ:** xác minh một số điều kiện có cấu trúc, chẳng hạn số liệu, trạng thái hoặc trường bắt buộc.
- **Kết hợp nhiều phép kiểm tra:** dùng quy tắc để loại lỗi cấu trúc, sau đó dùng evaluator ngữ nghĩa cho các claim còn lại.

Evaluator chỉ chuẩn hóa cách gọi và trả kết quả. Nó không tự động biết tiêu chí nào quan trọng với sản phẩm. Ứng dụng cần chọn evaluator đúng mục tiêu, định nghĩa ngưỡng đạt và xử lý trường hợp kết quả không đủ tin cậy.

## EvaluationRequest chứa những gì?

`EvaluationRequest` thuộc package `org.springframework.ai.evaluation`. Trong API Spring AI hiện hành, lớp này chứa ba giá trị:

| Getter | Kiểu | Ý nghĩa |
|---|---|---|
| `getUserText()` | `String` | Câu hỏi hoặc nội dung gốc người dùng gửi |
| `getDataList()` | `List<Document>` | Các Document cung cấp bằng chứng/ngữ cảnh cho câu trả lời |
| `getResponseContent()` | `String` | Nội dung response của ChatModel cần đánh giá |

Có các constructor thường dùng:

~~~java
new EvaluationRequest(userText, responseContent);

new EvaluationRequest(dataList, responseContent);

new EvaluationRequest(userText, dataList, responseContent);
~~~

Constructor đầy đủ phù hợp với RAG vì evaluator nhận được cả câu hỏi, tài liệu và câu trả lời. Hai constructor ngắn hơn hữu ích khi bài đánh giá không cần một trong các thành phần đó.

Ví dụ:

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.evaluation.EvaluationRequest;

String question = "Khi API key bị lộ, cần xử lý thế nào?";

List<Document> retrievedDocuments = List.of(
        new Document(
                "Khóa bị lộ phải được thu hồi và thay thế theo quy trình ứng phó.")
);

String answer = """
        Cần thu hồi khóa bị lộ và cấp credential thay thế.
        Sau đó cập nhật các dịch vụ đang dùng khóa cũ.
        """;

EvaluationRequest request = new EvaluationRequest(
        question,
        retrievedDocuments,
        answer
);
~~~

Trong ví dụ, `dataList` là bằng chứng mà evaluator có thể đối chiếu với response. Ứng dụng nên truyền những Document thực sự được dùng để tạo câu trả lời, sau khi áp dụng filter quyền truy cập, deduplication, reranking và giới hạn context. Không đưa toàn bộ corpus hoặc mọi candidate retrieval vào request nếu model sinh chỉ nhận một tập con; evaluator sẽ đánh giá theo một context khác với context mà câu trả lời đã thấy.

Nếu context trong pipeline chỉ còn ở dạng chuỗi đã nối, hãy cân nhắc giữ lại danh sách Document gốc cùng metadata trong lúc điều phối request. Metadata nguồn hỗ trợ truy nguyên và kiểm tra citation, còn evaluator mặc định thường tập trung vào nội dung text.

## EvaluationResponse biểu diễn kết quả

`EvaluationResponse` cũng thuộc package `org.springframework.ai.evaluation`. Nó chứa kết quả đánh giá ở dạng có cấu trúc:

| Getter | Kiểu | Ý nghĩa |
|---|---|---|
| `isPass()` | `boolean` | Kết quả có đạt tiêu chí evaluator hay không |
| `getScore()` | `float` | Điểm do evaluator trả về |
| `getFeedback()` | `String` | Giải thích hoặc nhận xét về kết quả |
| `getMetadata()` | `Map<String, Object>` | Dữ liệu bổ sung phục vụ kiểm tra và quan sát |

Một constructor đầy đủ cho phép tạo kết quả tùy chỉnh:

~~~java
new EvaluationResponse(
        pass,
        score,
        feedback,
        metadata
);
~~~

Cũng có constructor không truyền score:

~~~java
new EvaluationResponse(
        pass,
        feedback,
        metadata
);
~~~

Ý nghĩa của `pass` phụ thuộc tiêu chí evaluator. `score` không nên được xem mặc định là xác suất câu trả lời đúng hoặc một thang đo có thể so sánh trực tiếp giữa mọi evaluator. Ví dụ, một evaluator có thể trả 0 hoặc 1 cho verdict YES/NO; evaluator khác có thể dùng điểm do ứng dụng định nghĩa. Hãy tài liệu hóa thang điểm và ngưỡng đạt của từng evaluator.

`feedback` nên giúp người phát triển hiểu lý do đạt hoặc không đạt. `metadata` có thể chứa tên tiêu chí, số Document, phiên bản evaluator, verdict chi tiết hoặc dữ liệu chẩn đoán. Không đưa prompt đầy đủ, nội dung nhạy cảm hoặc thông tin định danh người dùng vào metadata nếu không có nhu cầu và chính sách lưu giữ phù hợp.

## Luồng dùng ba kiểu trong một lần đánh giá

Luồng cơ bản:

1. ChatModel tạo câu trả lời từ câu hỏi và context RAG.
2. Ứng dụng giữ lại câu hỏi gốc, các Document đã đưa vào context và response.
3. Ứng dụng tạo `EvaluationRequest`.
4. Gọi `Evaluator.evaluate(request)`.
5. Đọc `EvaluationResponse` để quyết định test pass/fail, ghi nhận chất lượng hoặc yêu cầu xử lý tiếp.

~~~mermaid
flowchart TD
    Q[Câu hỏi gốc] --> R[Retrieval]
    R --> D[Document đã chọn]
    Q --> G[ChatModel]
    D --> G
    G --> A[Câu trả lời]
    Q --> E[EvaluationRequest]
    D --> E
    A --> E
    E --> V[Evaluator]
    V --> O[EvaluationResponse]
    O --> P[Pass, score, feedback, metadata]
~~~

Không nên đánh giá một response bằng cách chỉ truyền câu trả lời và bỏ context khi mục tiêu là kiểm tra tính được hỗ trợ trong RAG. Nếu không có bằng chứng đầu vào, evaluator không thể xác định câu trả lời có bám theo tài liệu đã truy xuất hay không. Đối với bài toán closed-book knowledge, cần một bộ tiêu chí và nguồn chuẩn khác.

## Dùng RelevancyEvaluator

`RelevancyEvaluator` là implementation của `Evaluator` trong package `org.springframework.ai.chat.evaluation`. Nó đánh giá câu trả lời có phù hợp với câu hỏi và context hay không. Evaluator dùng một ChatClient để yêu cầu model đánh giá verdict.

Ví dụ theo API Spring AI 2.1.0:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.evaluation.RelevancyEvaluator;
import org.springframework.ai.evaluation.EvaluationRequest;
import org.springframework.ai.evaluation.EvaluationResponse;
import org.springframework.ai.evaluation.Evaluator;

Evaluator relevancyEvaluator = new RelevancyEvaluator(
        ChatClient.builder(judgeChatModel)
);

EvaluationRequest request = new EvaluationRequest(
        question,
        retrievedDocuments,
        answer
);

EvaluationResponse result = relevancyEvaluator.evaluate(request);

if (!result.isPass()) {
    System.out.println("Câu trả lời cần xem lại: " + result.getFeedback());
}
~~~

`judgeChatModel` là ChatModel được chọn làm model đánh giá. Có thể dùng cùng loại model với model sinh, nhưng trong hệ thống cần độ tin cậy cao, nên cân nhắc một judge model riêng để giảm việc cùng một model tự đánh giá đầu ra của chính nó. Model đánh giá phải được kiểm thử trên tập mẫu có kết quả do con người xác nhận.

RelevancyEvaluator tập trung vào câu hỏi: response có phù hợp với query trong bối cảnh context được cung cấp không? Đây là một phép kiểm tra hữu ích cho RAG, nhưng verdict YES không chứng minh mọi phát biểu đều đúng, mọi con số đều chính xác hoặc citation đều trỏ đến đúng vị trí.

### Tùy chỉnh prompt của RelevancyEvaluator

Có thể cung cấp `PromptTemplate` riêng để điều chỉnh tiêu chí. Template cần giữ ba placeholder mà evaluator sử dụng:

- `query`: câu hỏi người dùng.
- `response`: câu trả lời được đánh giá.
- `context`: nội dung hỗ trợ từ Document.

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.evaluation.RelevancyEvaluator;
import org.springframework.ai.chat.prompt.PromptTemplate;

PromptTemplate promptTemplate = new PromptTemplate("""
    Đánh giá câu trả lời theo câu hỏi và bằng chứng.

    Chỉ trả lời YES nếu câu trả lời trực tiếp giải quyết câu hỏi
    và không mâu thuẫn với context.
    Trả lời NO nếu câu trả lời lạc đề hoặc đưa ra nội dung
    không được context hỗ trợ.

    Query:
    {query}

    Response:
    {response}

    Context:
    {context}

    Verdict:
    """);

RelevancyEvaluator evaluator = RelevancyEvaluator.builder()
        .chatClientBuilder(ChatClient.builder(judgeChatModel))
        .promptTemplate(promptTemplate)
        .build();
~~~

Prompt tùy chỉnh thay đổi tiêu chí và cách diễn đạt mà judge nhận được. Nếu thay placeholder bắt buộc hoặc yêu cầu đầu ra không tương thích với cách evaluator đọc verdict, việc đánh giá có thể thất bại hoặc cho kết quả sai. Hãy kiểm tra prompt với cả trường hợp đạt, không đạt và context rỗng.

## Dùng FactCheckingEvaluator

`FactCheckingEvaluator` cũng triển khai `Evaluator`, nhưng tập trung vào việc một claim có được tài liệu hỗ trợ về mặt sự kiện hay không. Trong cách dùng này, `responseContent` được xem như claim cần kiểm tra và nội dung các Document là bằng chứng.

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.evaluation.FactCheckingEvaluator;
import org.springframework.ai.evaluation.EvaluationRequest;
import org.springframework.ai.evaluation.EvaluationResponse;

FactCheckingEvaluator factChecker =
        FactCheckingEvaluator.builder(ChatClient.builder(judgeChatModel))
                .build();

EvaluationRequest request = new EvaluationRequest(
        question,
        retrievedDocuments,
        answer
);

EvaluationResponse result = factChecker.evaluate(request);
~~~

Có thể dùng factory `forBespokeMinicheck(...)` khi cấu hình ChatClient với model Bespoke Minicheck tương thích:

~~~java
FactCheckingEvaluator factChecker =
        FactCheckingEvaluator.forBespokeMinicheck(
                ChatClient.builder(minicheckChatModel)
        );
~~~

FactCheckingEvaluator hữu ích khi cần kiểm tra phát biểu có được context hỗ trợ hay không. Nó không phải công cụ kiểm tra mọi loại chất lượng như văn phong, mức hữu ích, tính đầy đủ hoặc khả năng tuân thủ nghiệp vụ. Nếu response dài và chứa nhiều claim, một verdict tổng thể có thể che khuất claim đúng và claim sai; nên tách câu trả lời thành các claim nhỏ rồi kiểm tra từng claim khi độ chính xác quan trọng.

### Tùy chỉnh prompt fact-checking

Builder cho phép cung cấp prompt đánh giá riêng. Prompt mặc định dùng hai biến:

- `document`: nội dung bằng chứng.
- `claim`: phát biểu cần xác minh.

~~~java
FactCheckingEvaluator factChecker =
        FactCheckingEvaluator.builder(ChatClient.builder(judgeChatModel))
                .evaluationPrompt("""
                    Determine whether the claim is supported by the document.
                    Answer yes only when the document provides sufficient support.
                    If the document is silent or ambiguous, answer no.

                    Document:
                    {document}

                    Claim:
                    {claim}
                    """)
                .build();
~~~

Đầu ra của judge vẫn cần được kiểm thử. Một prompt chặt hơn có thể làm giảm sự mơ hồ nhưng không loại bỏ hoàn toàn lỗi đánh giá, thiên lệch hoặc việc model hiểu sai bằng chứng.

## So sánh RelevancyEvaluator và FactCheckingEvaluator

| Tiêu chí | RelevancyEvaluator | FactCheckingEvaluator |
|---|---|---|
| Câu hỏi chính | Câu trả lời có phù hợp với câu hỏi và context không? | Claim có được document hỗ trợ không? |
| Đối tượng đánh giá | Response trong quan hệ với query và context | Claim so với bằng chứng |
| Dữ liệu quan trọng | Query, response, Document context | Claim và Document context |
| Phù hợp với | Kiểm tra mức liên quan của câu trả lời RAG | Kiểm tra tính được hỗ trợ của phát biểu |
| Giới hạn | Không chứng minh mọi claim đúng hoặc citation chính xác | Không đo đầy đủ tính hữu ích, độ bao phủ hoặc phong cách |

Hai evaluator có thể được dùng cùng nhau. RelevancyEvaluator kiểm tra câu trả lời có đi đúng câu hỏi và phù hợp context hay không; FactCheckingEvaluator kiểm tra claim có căn cứ. Với các hệ thống quan trọng, có thể bổ sung evaluator riêng cho completeness, citation validity, policy compliance hoặc format.

Không nên cộng các verdict thành một score tổng mà không xác định trọng số và chính sách. Ví dụ, câu trả lời có thể liên quan nhưng chứa một claim không được hỗ trợ. Nếu tính trung bình giữa hai điểm, lỗi factuality nghiêm trọng có thể bị che bởi điểm relevancy cao.

## Tự triển khai Evaluator

Khi evaluator dựng sẵn không đáp ứng yêu cầu, có thể implement interface. Ví dụ dưới đây kiểm tra hình thức tối thiểu: câu trả lời không rỗng và có citation marker khi request có context. Đây chỉ là kiểm tra cấu trúc, không xác minh citation có hỗ trợ nội dung.

~~~java
import java.util.Map;

import org.springframework.ai.evaluation.EvaluationRequest;
import org.springframework.ai.evaluation.EvaluationResponse;
import org.springframework.ai.evaluation.Evaluator;

public class AnswerShapeEvaluator implements Evaluator {

    @Override
    public EvaluationResponse evaluate(EvaluationRequest request) {
        String answer = request.getResponseContent();

        boolean hasAnswer =
                answer != null && !answer.isBlank();

        boolean hasContext =
                request.getDataList() != null
                        && !request.getDataList().isEmpty();

        boolean hasCitationMarker =
                answer != null && answer.matches("(?s).*\\[S[0-9]+].*");

        boolean pass = hasAnswer
                && (!hasContext || hasCitationMarker);

        String feedback = pass
                ? "Response đáp ứng kiểm tra cấu trúc cơ bản."
                : "Response rỗng hoặc thiếu citation marker khi có context.";

        return new EvaluationResponse(
                pass,
                pass ? 1.0f : 0.0f,
                feedback,
                Map.of(
                        "hasAnswer", hasAnswer,
                        "hasContext", hasContext,
                        "hasCitationMarker", hasCitationMarker
                )
        );
    }
}
~~~

Cách dùng:

~~~java
Evaluator shapeEvaluator = new AnswerShapeEvaluator();

EvaluationResponse shapeResult =
        shapeEvaluator.evaluate(request);
~~~

Ví dụ này minh họa cách tạo `EvaluationResponse` tùy chỉnh. Nó không kiểm tra mã citation có thuộc tập nguồn của request hay không, cũng không kiểm tra nguồn có hỗ trợ claim. Trong hệ thống thực, cần kiểm tra membership bằng mapping server-side và thêm bước claim-evidence verification nếu muốn đo groundedness.

Vì `Evaluator` là functional interface, một logic ngắn cũng có thể viết bằng lambda. Khi quy tắc có nhiều nhánh, metadata hoặc yêu cầu kiểm thử riêng, class có tên thường dễ đọc và bảo trì hơn.

## Kết hợp nhiều evaluator trong một quy trình

Một ứng dụng có thể chạy nhiều evaluator trên cùng một EvaluationRequest. Ví dụ:

1. Kiểm tra cấu trúc response và citation marker.
2. Kiểm tra mức liên quan bằng RelevancyEvaluator.
3. Kiểm tra tính được hỗ trợ bằng FactCheckingEvaluator.
4. Tổng hợp kết quả theo policy của ứng dụng.

~~~java
import java.util.List;

public record EvaluationCheck(
        String name,
        EvaluationResponse response) {
}

List<EvaluationCheck> checks = List.of(
        new EvaluationCheck(
                "answer-shape",
                shapeEvaluator.evaluate(request)),
        new EvaluationCheck(
                "relevancy",
                relevancyEvaluator.evaluate(request)),
        new EvaluationCheck(
                "fact-check",
                factChecker.evaluate(request))
);

boolean allPassed = checks.stream()
        .allMatch(check -> check.response().isPass());
~~~

Đây là ví dụ điều phối đơn giản. Trong production, không nhất thiết chạy mọi evaluator cho mọi request. Có thể chọn evaluator theo mức rủi ro, loại câu hỏi hoặc giai đoạn phát triển. Một số evaluator gọi model nên làm tăng độ trễ và chi phí; nên chạy offline, trong integration test, shadow mode hoặc sampling nếu không cần chặn response đồng bộ.

Nếu một evaluator lỗi do timeout hoặc provider unavailable, hãy phân biệt lỗi đánh giá với verdict fail. Không tự chuyển lỗi judge thành `isPass=false` rồi kết luận câu trả lời sai; cũng không tự chuyển thành pass. Có thể trả trạng thái evaluation unavailable, retry theo chính sách hoặc lưu kết quả để đánh giá lại.

## Dùng Evaluator trong integration test RAG

Một cách dùng phổ biến là kiểm tra pipeline end-to-end bằng câu hỏi cố định. Sau khi gọi ChatClient cùng `RetrievalAugmentationAdvisor`, lấy câu hỏi gốc, context từ metadata và response text để tạo EvaluationRequest.

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.evaluation.RelevancyEvaluator;
import org.springframework.ai.evaluation.EvaluationRequest;
import org.springframework.ai.evaluation.EvaluationResponse;
import org.springframework.ai.rag.advisor.RetrievalAugmentationAdvisor;

class RagEvaluationIntegrationTest {

    @Test
    void generatedAnswerShouldBeRelevantToRetrievedContext() {
        String question =
                "Quy trình xử lý API key bị lộ gồm những bước nào?";

        var chatResponse = ChatClient.builder(chatModel).build()
                .prompt(question)
                .advisors(ragAdvisor)
                .call()
                .chatResponse();

        EvaluationRequest request = new EvaluationRequest(
                question,
                chatResponse.getMetadata().get(
                        RetrievalAugmentationAdvisor.DOCUMENT_CONTEXT),
                chatResponse.getResult().getOutput().getText()
        );

        RelevancyEvaluator evaluator =
                new RelevancyEvaluator(ChatClient.builder(judgeChatModel));

        EvaluationResponse result = evaluator.evaluate(request);

        assertThat(result.isPass()).isTrue();
    }
}
~~~

Đây là mẫu integration test theo API Spring AI 2.1.0. `chatModel`, `judgeChatModel` và `ragAdvisor` là các dependency được cấu hình cho test. Metadata key `RetrievalAugmentationAdvisor.DOCUMENT_CONTEXT` cung cấp Document context đã được advisor dùng trong flow. Cần bảo đảm kiểu dữ liệu thực tế từ metadata tương thích với constructor `EvaluationRequest` trong phiên bản đang dùng.

Để test ổn định hơn:

- Dùng corpus test nhỏ, có nội dung xác định và không thay đổi trong lúc chạy.
- Kiểm tra trước rằng retrieval trả về đúng Document cần thiết.
- Dùng judge model có kết quả đủ ổn định hoặc mock evaluator trong unit test.
- Dành integration test riêng cho model judge thật.
- Không chỉ assert `isPass()`; khi fail, ghi feedback an toàn để chẩn đoán.
- Tránh phụ thuộc vào một câu trả lời chính xác từng chữ nếu model sinh có tính không xác định.

LLM-as-a-judge có thể thay đổi kết quả theo model version, prompt, sampling và nội dung context. Nếu cần CI ổn định, dùng deterministic checks cho các điều kiện cấu trúc và dùng judge model ở bộ integration/evaluation chuyên biệt với ngưỡng được kiểm soát.

## Đánh giá trên đúng context và giữ dữ liệu an toàn

Một EvaluationRequest đáng tin cậy phải phản ánh chính xác đầu vào mà model sinh đã nhận. Nếu context đã bị cắt theo token budget, evaluator nên nhận context sau cắt. Nếu reranker đã sắp xếp lại, evaluator nên nhận thứ tự và tập Document thực tế được gửi. Nếu tài liệu bị loại do filter quyền, tuyệt đối không đưa chúng vào request đánh giá.

Một số nguyên tắc:

- Dùng câu hỏi gốc trong `userText` để kiểm tra response có trả lời đúng ý người dùng.
- Truyền Document thực sự được dùng làm bằng chứng, không truyền cả corpus.
- Giữ metadata nguồn ở pipeline để phục vụ trace, nhưng chỉ gửi phần nội dung cần thiết đến judge.
- Áp dụng quyền truy cập trước khi tạo request đánh giá.
- Không gửi dữ liệu nhạy cảm đến judge provider chưa được phê duyệt.
- Không ghi toàn bộ câu hỏi, context và response vào log mặc định.
- Giới hạn số lần đánh giá và kích thước context để kiểm soát chi phí.

Nếu judge là một dịch vụ bên ngoài, nội dung câu hỏi, tài liệu và câu trả lời có thể rời khỏi môi trường ứng dụng. Cần áp dụng cùng chính sách phân loại dữ liệu và nhà cung cấp được phép như khi gọi model sinh.

## Diễn giải kết quả và tránh kết luận quá mức

`EvaluationResponse` là kết quả của một phép đánh giá cụ thể, không phải chứng nhận tổng thể rằng câu trả lời hoàn toàn đúng.

Ví dụ:

- `isPass() = true` từ RelevancyEvaluator cho biết judge đánh giá response phù hợp với query và context theo prompt của evaluator.
- `isPass() = true` từ FactCheckingEvaluator cho biết claim được xem là có hỗ trợ từ document theo tiêu chí của evaluator.
- `score` chỉ có ý nghĩa theo cách implementation tạo ra nó.
- `feedback` giúp giải thích verdict nhưng bản thân feedback cũng do evaluator tạo và có thể sai.
- `metadata` cung cấp dữ liệu phụ; ứng dụng cần xác định trường nào ổn định và được phép sử dụng.

Không suy ra rằng response có citation chính xác, đủ mọi ý, không vi phạm chính sách hoặc đúng ngoài phạm vi context chỉ từ một verdict pass. Những tiêu chí đó cần evaluator hoặc kiểm tra riêng.

Nên hiệu chỉnh evaluator trên một tập mẫu đã được người có chuyên môn đánh giá. Đo precision/recall của verdict pass/fail, tỷ lệ false positive và false negative, độ ổn định giữa lần chạy và chi phí. Khi thay judge model hoặc prompt, chạy lại bộ đánh giá để phát hiện thay đổi hành vi.

## Những lỗi thường gặp

**Chỉ truyền câu trả lời vào EvaluationRequest.** Evaluator thiếu query hoặc context nên không thể đánh giá đúng quan hệ giữa câu hỏi, bằng chứng và response. Dùng constructor đầy đủ cho RAG.

**Truyền toàn bộ corpus làm context.** Judge có thể thấy bằng chứng mà model sinh không được thấy, dẫn đến đánh giá quá dễ. Chỉ truyền Document thực sự dùng trong generation.

**Dùng câu hỏi đã rewrite thay cho câu hỏi gốc.** Đánh giá có thể bỏ qua ý định ban đầu của người dùng. Giữ câu hỏi gốc trong `userText`; nếu cần, lưu rewritten query riêng trong metadata của harness.

**Coi RelevancyEvaluator là fact checker toàn diện.** Response liên quan vẫn có thể chứa claim sai. Bổ sung FactCheckingEvaluator hoặc verifier theo claim.

**Coi score là xác suất đúng.** API chỉ cung cấp float; ý nghĩa phụ thuộc implementation. Tài liệu hóa thang điểm và hiệu chỉnh trên dữ liệu gán nhãn.

**Dùng cùng model sinh và judge mà không đánh giá thiên lệch.** Model có thể dễ chấp nhận kiểu diễn đạt của chính nó. Cân nhắc judge độc lập và so sánh với human review.

**Đánh giá lỗi dependency thành verdict fail.** Timeout không chứng minh response sai. Tách evaluation error khỏi pass/fail.

**Chạy nhiều evaluator đồng bộ cho mọi request.** Độ trễ và chi phí có thể tăng đáng kể. Chọn evaluator theo rủi ro hoặc chạy offline/shadow khi phù hợp.

**Tin metadata do model trả về.** Feedback hoặc metadata của evaluator vẫn là đầu ra model. Xác thực kiểu, giới hạn kích thước và không dùng trực tiếp làm lệnh hay quyết định phân quyền.

## Ghi nhớ

`Evaluator` định nghĩa phép đánh giá, `EvaluationRequest` mang câu hỏi gốc, danh sách Document hỗ trợ và response cần kiểm tra, còn `EvaluationResponse` trả verdict, score, feedback và metadata. RelevancyEvaluator kiểm tra mức phù hợp giữa câu trả lời, câu hỏi và context; FactCheckingEvaluator kiểm tra claim có được bằng chứng hỗ trợ. Hãy truyền đúng Document thực sự được dùng trong generation, tách lỗi judge khỏi verdict, hiệu chỉnh evaluator trên dữ liệu có nhãn và không xem một kết quả pass là bảo đảm toàn diện về độ đúng. Các kiểu này tạo nền tảng để kiểm thử và quan sát chất lượng câu trả lời RAG một cách có cấu trúc.

## Tài liệu tham khảo

- [Spring AI Reference – Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html)
- [Spring AI API – Evaluator](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/evaluation/Evaluator.html)
- [Spring AI API – EvaluationRequest](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/evaluation/EvaluationRequest.html)
- [Spring AI API – EvaluationResponse](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/evaluation/EvaluationResponse.html)
- [Spring AI API – RelevancyEvaluator](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/chat/evaluation/RelevancyEvaluator.html)
- [Spring AI API – FactCheckingEvaluator](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/chat/evaluation/FactCheckingEvaluator.html)
