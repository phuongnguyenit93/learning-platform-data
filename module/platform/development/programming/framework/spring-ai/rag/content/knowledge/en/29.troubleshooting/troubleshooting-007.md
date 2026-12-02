# Prompt thiếu placeholder hoặc template của advisor không được áp dụng

Một request RAG có thể truy xuất được tài liệu nhưng model vẫn trả lời như thể không có context. Một trường hợp khác là ứng dụng gọi `ChatClient` và nhận lỗi khi render prompt vì thiếu biến, hoặc prompt cuối vẫn còn nguyên chuỗi `{query}`, `{context}` hay một placeholder nghiệp vụ. Những triệu chứng này thường xuất phát từ việc nhầm lẫn giữa các phạm vi template, truyền tham số không đúng nơi, cấu hình advisor không được gắn vào request hoặc dùng tên biến khác với tên mà template yêu cầu.

Trong Spring AI, prompt có thể được tạo từ template của system/user message, `PromptTemplate` độc lập hoặc template do một advisor sử dụng để ghép query và context. Các template này có thể có renderer và nguồn biến khác nhau. Việc truyền `.param("name", value)` cho user message không tự động cấp biến cùng tên cho một template riêng bên trong RAG advisor. Tương tự, khai báo advisor bean không có nghĩa mọi `ChatClient` request đều tự động chạy advisor đó.

Bài học thuộc chương **Chẩn đoán sự cố** của module **SPRING_AI_RAG**. Module hướng dẫn xây dựng ứng dụng Retrieval-Augmented Generation bằng Spring AI, kết hợp nạp và chia nhỏ tài liệu, embedding, vector store, truy xuất và bổ sung ngữ cảnh cho mô hình ngôn ngữ. Nội dung chú trọng đánh giá chất lượng câu trả lời, dẫn nguồn, bảo vệ dữ liệu, quan sát pipeline và tối ưu chi phí.

Sau bài học, người học có thể:

- Phân biệt template của system/user message với template do advisor sử dụng.
- Xác định placeholder nào thiếu và nguồn biến nào phải cung cấp.
- Dùng `.param(...)`, `.params(...)` và `PromptTemplate` đúng phạm vi.
- Xử lý literal JSON hoặc dấu ngoặc nhọn trong prompt template.
- Kiểm tra `ContextualQueryAugmenter` có nhận đúng `query` và `context` không.
- Xác minh `RetrievalAugmentationAdvisor` được gắn vào đúng `ChatClient` request.
- Chẩn đoán advisor bị bỏ qua do cấu hình, thứ tự hoặc nhầm client bean.
- Viết unit/integration test để kiểm tra prompt đã render và context thực sự đến model.
- Bảo vệ prompt, context và dữ liệu nhạy cảm trong log/trace.

## 1. Nhận diện triệu chứng

Các biểu hiện phổ biến:

| Triệu chứng | Dấu hiệu quan sát | Nguyên nhân thường gặp |
|---|---|---|
| Request lỗi trước khi gọi model | Exception khi tạo/render prompt | Template có biến chưa được cung cấp |
| Prompt còn nguyên `{query}` hoặc `{context}` | Model nhìn thấy placeholder literal | Renderer không chạy, delimiter không khớp hoặc biến không được resolve |
| Model trả lời như không có tài liệu | RAG advisor không chạy hoặc context rỗng | Advisor chưa được gắn vào request, retriever trả rỗng hoặc query augmenter không nhận context |
| User message có biến nhưng system message thiếu | Chỉ một phần prompt được render | `.param(...)` được gắn vào sai message/template |
| Prompt JSON bị lỗi hoặc mất dấu ngoặc | Dấu `{...}` bị hiểu thành placeholder | JSON literal xung đột delimiter template |
| Template tùy chỉnh không có tác dụng | Prompt vẫn theo nội dung mặc định | Custom augmenter/template chưa được đưa vào advisor đang chạy |
| Chạy `call()` có context nhưng `stream()` không giống | Khác biệt giữa hai đường thực thi | Client/advisor khác nhau, advisor không hỗ trợ cách gọi hoặc instrumentation chỉ bọc một nhánh |
| Advisor chạy nhưng không thấy context | Retrieval có kết quả nhưng prompt cuối thiếu | Sai template variable, context key hoặc advisor order |

Trước khi sửa, hãy xác định prompt cuối được gửi cho model có chứa nội dung gì. Không kết luận advisor không chạy chỉ từ câu trả lời của model; có thể advisor đã chạy nhưng retrieval trả rỗng hoặc template không render context.

## 2. Phân biệt ba phạm vi template

Trong một ứng dụng Spring AI RAG, thường có ít nhất ba phạm vi:

| Phạm vi | Ví dụ | Nguồn biến |
|---|---|---|
| ChatClient message template | System message hoặc user message có `{question}` | `.param(...)`, `.params(...)` hoặc dữ liệu truyền cho message spec |
| PromptTemplate độc lập | Template được render trong service trước khi tạo `Prompt` | Map biến truyền vào `PromptTemplate` |
| Advisor template | Template ghép query và retrieved context trong RAG advisor | Các giá trị mà advisor/augmenter cung cấp, ví dụ query và context |

Tên placeholder giống nhau không có nghĩa các phạm vi tự chia sẻ dữ liệu. Ví dụ, `.user(u -> u.text("{question}").param("question", question))` render user message. Nó không tự động cung cấp biến `question` cho một `PromptTemplate` khác bên trong service hoặc advisor.

Hãy ghi lại từng template cùng danh sách biến cần thiết và thành phần chịu trách nhiệm cấp biến. Đây là cách nhanh nhất để phát hiện lỗi “đã truyền param nhưng vẫn báo thiếu placeholder”.

## 3. Cách truyền biến cho system và user message

Với `ChatClient`, có thể gắn tham số ngay trong message spec:

```java
String answer = chatClient.prompt()
    .system(system -> system
        .text("Bạn là trợ lý của {organization}. Trả lời bằng {language}.")
        .param("organization", "Phòng nhân sự")
        .param("language", "tiếng Việt"))
    .user(user -> user
        .text("Chính sách {policyName} quy định {topic} như thế nào?")
        .param("policyName", "nghỉ phép năm")
        .param("topic", "thời hạn đăng ký"))
    .call()
    .content();
```

Mỗi `.param(...)` thuộc message spec đang cấu hình. Nếu placeholder nằm trong system message, hãy cấp biến cho system message; nếu nằm trong user message, cấp biến cho user message. Không nên giả định biến được khai báo ở message này sẽ luôn được chia sẻ sang message khác.

Khi có nhiều biến, có thể truyền map:

```java
Map<String, Object> userParams = Map.of(
    "policyName", "nghỉ phép năm",
    "topic", "thời hạn đăng ký"
);

String answer = chatClient.prompt()
    .user(user -> user
        .text("Chính sách {policyName} quy định {topic} như thế nào?")
        .params(userParams))
    .call()
    .content();
```

Kiểm tra tên key chính xác, bao gồm chữ hoa/chữ thường. `{policyName}` và `{policyname}` là hai tên khác nhau. Nếu biến có giá trị `null`, rỗng hoặc sai kiểu, cần xác định hành vi mong muốn thay vì mặc định renderer sẽ tự xử lý đúng.

## 4. Dùng PromptTemplate độc lập

Khi service tự dựng một prompt trước khi gọi model, hãy render template với map biến tường minh:

```java
import java.util.Map;

import org.springframework.ai.chat.prompt.PromptTemplate;

PromptTemplate template = new PromptTemplate("""
    Bạn là trợ lý tra cứu {domain}.
    Câu hỏi: {question}
    Hãy trả lời bằng {language}.
    """);

String rendered = template.render(Map.of(
    "domain", "chính sách nhân sự",
    "question", "Nhân viên cần đăng ký nghỉ phép trước bao lâu?",
    "language", "tiếng Việt"
));

String answer = chatClient.prompt()
    .user(rendered)
    .call()
    .content();
```

Ở đây `PromptTemplate` được render trước khi `ChatClient` nhận nội dung. `.param(...)` của `ChatClient` không thể sửa một template đã được render riêng nếu service không truyền biến vào `template.render(...)`.

Khi debug, phân biệt lỗi xảy ra ở `PromptTemplate.render(...)` hay ở `ChatClient.prompt()`. Hai vị trí này có thể dùng template renderer và nguồn biến khác nhau.

## 5. Kiểm tra tên placeholder và map tham số

Một template yêu cầu biến phải khớp với key được cấp. Ví dụ:

```text
Template:
Tài liệu {documentName} có hiệu lực từ {effectiveDate}.

Params:
document_name = "Chính sách nghỉ phép"
effectiveDate = "2026-11-01"
```

Template yêu cầu `documentName`, nhưng map chỉ có `document_name`. Đây là hai key khác nhau. Cách sửa là thống nhất naming convention và kiểm tra key ở ranh giới service:

```java
Map<String, Object> params = new HashMap<>();
params.put("documentName", documentName);
params.put("effectiveDate", effectiveDate);

String rendered = template.render(params);
```

Các lỗi thường gặp:

- Sai chữ hoa/chữ thường.
- Tên biến ở template khác DTO field.
- Biến nằm trong nested map nhưng template truy cập như biến top-level.
- Dùng `.param("query", ...)` cho user template nhưng advisor template cần biến do augmenter cung cấp.
- Đổi tên placeholder trong template nhưng không cập nhật test và caller.
- Truyền map rỗng do code tạo map ở nhánh khác hoặc quên gắn vào request.

Nên có một hằng số hoặc DTO cho các key quan trọng nếu template được dùng ở nhiều nơi. Tránh rải chuỗi tên biến tùy ý trong nhiều class.

## 6. Phân biệt biến thiếu với giá trị rỗng

Hai trường hợp cần được xử lý khác nhau:

- **Missing variable:** key không tồn tại trong map tham số.
- **Empty value:** key tồn tại nhưng giá trị là `null`, `""` hoặc chỉ có khoảng trắng.

Missing variable thường gây lỗi khi renderer cần giá trị. Empty value có thể render thành chuỗi rỗng hoặc bị xử lý tùy renderer/version. Vì vậy, không nên chỉ kiểm tra việc render thành công; cần validate nghiệp vụ trước khi render.

Ví dụ:

```java
static void requireNonBlank(Map<String, Object> params, String key) {
    Object value = params.get(key);
    if (!(value instanceof String text) || text.isBlank()) {
        throw new IllegalArgumentException(
            "Thiếu giá trị hợp lệ cho prompt parameter: " + key);
    }
}
```

Chỉ validate những biến bắt buộc. Với biến tùy chọn, cung cấp default rõ ràng hoặc dùng nhánh template riêng. Không để model tự đoán giá trị bắt buộc khi backend không có dữ liệu.

## 7. Dấu ngoặc nhọn trong JSON và nội dung literal

Template renderer mặc định của Spring AI thường dùng `{` và `}` làm delimiter cho placeholder. Nếu prompt chứa JSON literal, ví dụ:

```json
{
  "status": "ANSWERED",
  "claims": [],
  "citations": []
}
```

renderer có thể diễn giải các phần trong ngoặc nhọn như tên biến. Triệu chứng có thể là lỗi thiếu biến, nội dung bị thay thế hoặc template không render như mong đợi.

Có hai cách xử lý:

1. Dùng delimiter khác cho template, ví dụ `<` và `>` hoặc một cặp token riêng không xuất hiện trong JSON.
2. Tách JSON schema thành phần literal được ghép sau khi render template, nếu kiến trúc cho phép.

Ví dụ đổi delimiter trên `ChatClient` builder:

```java
import org.springframework.ai.template.st.StTemplateRenderer;

var templateRenderer = StTemplateRenderer.builder()
    .startDelimiterToken('<')
    .endDelimiterToken('>')
    .build();

ChatClient chatClient = ChatClient.builder(chatModel)
    .defaultTemplateRenderer(templateRenderer)
    .build();
```

Sau đó template dùng `<question>` thay cho `{question}`. JSON literal vẫn giữ nguyên `{` và `}`:

```text
Trả lời câu hỏi: <question>

Output JSON:
{
  "status": "ANSWERED",
  "claims": []
}
```

Renderer được cấu hình trên `ChatClient` builder chỉ ảnh hưởng các template được render qua cấu hình đó. Một `PromptTemplate` độc lập hoặc advisor có renderer riêng có thể không dùng cấu hình này. Hãy kiểm tra renderer của đúng thành phần đang tạo prompt.

## 8. Advisor template là một phạm vi riêng

Trong RAG, advisor có thể bổ sung dữ liệu vào request hoặc tạo lại nội dung message trước khi gọi model. `RetrievalAugmentationAdvisor` phối hợp truy xuất tài liệu và ghép query với context thông qua query augmenter. Template của augmenter cần các biến mà chính augmenter cung cấp.

Một template RAG thường có các phần:

- Query hiện tại của người dùng.
- Context được dựng từ các document đã truy xuất.
- Hướng dẫn trả lời dựa trên context và xử lý khi context rỗng.

Tên biến cụ thể phải khớp với template contract của `ContextualQueryAugmenter` trong Spring AI version đang dùng. Trong cấu hình phổ biến, template sử dụng `{query}` và `{context}`. Không tự đổi tên thành `{question}` hoặc `{documents}` nếu augmenter không cấp các key đó.

Ví dụ cấu hình augmenter với template tùy chỉnh:

```java
import org.springframework.ai.chat.prompt.PromptTemplate;
import org.springframework.ai.rag.generation.augmentation.ContextualQueryAugmenter;
import org.springframework.ai.rag.advisor.RetrievalAugmentationAdvisor;

PromptTemplate ragPromptTemplate = new PromptTemplate("""
    Bạn là trợ lý trả lời dựa trên tài liệu.

    Câu hỏi:
    {query}

    Tài liệu tham khảo:
    {context}

    Chỉ khẳng định điều được hỗ trợ bởi tài liệu.
    Nếu tài liệu không đủ, hãy nêu rõ phần chưa thể xác nhận.
    """);

var queryAugmenter = ContextualQueryAugmenter.builder()
    .promptTemplate(ragPromptTemplate)
    .allowEmptyContext(false)
    .build();

var ragAdvisor = RetrievalAugmentationAdvisor.builder()
    .documentRetriever(documentRetriever)
    .queryAugmenter(queryAugmenter)
    .build();
```

Đây là cấu hình theo API Spring AI RAG phổ biến; package và builder option cần khớp BOM thực tế của dự án. `documentRetriever` là thành phần đã được cấu hình trong ứng dụng. Khi đổi template, hãy giữ các biến mà augmenter cung cấp và xác minh hành vi `allowEmptyContext` theo phiên bản.

### 8.1. Không nhầm query với context

`query` là câu hỏi cần được xử lý; `context` là nội dung tài liệu do retrieval tạo ra. Nếu template chỉ có `{query}` mà không có `{context}`, advisor có thể chạy retrieval nhưng không đưa bằng chứng vào prompt. Nếu template có `{context}` nhưng augmenter không tạo context do retrieval rỗng hoặc bị filter, cần xử lý trạng thái empty context theo policy.

Không nên đổi `{context}` thành `{documents}` chỉ vì tên biến đó dễ hiểu hơn. Template và augmenter phải tuân theo cùng một hợp đồng.

## 9. Đảm bảo custom advisor thực sự được gắn vào ChatClient

Khai báo bean không tự động gắn advisor vào mọi client. Có hai cách phổ biến:

**Gắn mặc định khi tạo client:**

```java
ChatClient ragChatClient = ChatClient.builder(chatModel)
    .defaultAdvisors(ragAdvisor)
    .build();
```

**Gắn cho một request cụ thể:**

```java
String answer = ragChatClient.prompt()
    .user(question)
    .call()
    .content();
```

Hoặc nếu client chưa có advisor mặc định:

```java
String answer = chatClient.prompt()
    .user(question)
    .advisors(ragAdvisor)
    .call()
    .content();
```

Lỗi thường gặp là tạo `ragAdvisor` bean nhưng service lại inject một `ChatClient` khác không có `.defaultAdvisors(ragAdvisor)`, hoặc tạo hai bean với tên tương tự và inject nhầm bean. Kiểm tra constructor injection, `@Qualifier`, cấu hình `ChatClient.Builder` và nơi tạo client.

Không dựa vào tên biến `ragChatClient` để kết luận advisor đã được gắn. Hãy kiểm tra cấu hình thực tế hoặc viết test xác nhận retriever được gọi khi request chạy.

## 10. Phân biệt `.advisors(...)` với `.params(...)`

Hai API có nhiệm vụ khác nhau:

| API | Vai trò |
|---|---|
| `.param(...)` / `.params(...)` trong message spec | Cấp biến cho template của message đang render |
| `.advisors(...)` | Gắn advisor vào request hoặc cấu hình advisor của request |
| `.defaultAdvisors(...)` | Đăng ký advisor mặc định trên ChatClient builder |
| `.advisors(spec -> spec.param(...))` | Truyền advisor parameters theo cơ chế advisor, không phải message template variables |
| `.toolContext(...)` | Truyền context cho tool execution; không phải prompt template parameters |

Nếu advisor cần cấu hình riêng, đọc đúng API của advisor đó. Không truyền `query` hoặc `context` vào `.param(...)` của user message rồi giả định `ContextualQueryAugmenter` sẽ đọc được chúng.

## 11. Kiểm tra advisor order và tương tác với memory

Khi request có nhiều advisor, thứ tự có thể ảnh hưởng dữ liệu nào được đọc hoặc bổ sung trước/sau. Ví dụ RAG advisor và memory advisor có thể cùng tác động đến nội dung prompt hoặc conversation context.

Khi prompt cuối thiếu history hoặc context:

1. Liệt kê advisor thực sự gắn vào client/request.
2. Kiểm tra `getOrder()` hoặc order configuration theo API release.
3. Kiểm tra mỗi advisor đọc và ghi phần nào của request.
4. Xác minh query/context/history ở điểm vào và điểm ra của từng advisor.
5. Thử tạm từng advisor riêng để khoanh vùng tương tác.

Không tự đổi order ngẫu nhiên để “thử cho chạy”. Ghi rõ thứ tự mong muốn và test hành vi của prompt cuối. Nếu một advisor yêu cầu context do advisor trước tạo, thứ tự phải phản ánh phụ thuộc đó.

## 12. Kiểm tra retrieval có trả dữ liệu trước khi sửa template

Nếu model trả lời như không có context, cần xác minh retrieval có thực sự trả document:

- Gọi retriever độc lập với cùng query và filter.
- Kiểm tra candidate count, source ID và metadata.
- Kiểm tra tenant/ACL/version filter.
- Xác minh document có text không rỗng.
- Kiểm tra post-processor hoặc reranker có loại hết candidate không.
- Kiểm tra context augmenter nhận đúng document list.

Nếu retrieval trả rỗng, đổi template sẽ không tạo ra bằng chứng. Hãy chẩn đoán vector store, query, filter và corpus trước. Nếu retrieval có document nhưng context template không nhận được, kiểm tra adapter/augmenter và template variable.

## 13. Phân biệt template không được áp dụng với empty context policy

`ContextualQueryAugmenter` có thể được cấu hình cho trường hợp không có document. Tùy phiên bản và cấu hình, augmenter có thể từ chối tạo prompt khi context rỗng hoặc dùng một template riêng cho trường hợp đó.

Nếu request không có context:

- Kiểm tra retriever có trả kết quả không.
- Kiểm tra `allowEmptyContext` và hành vi mặc định của release.
- Kiểm tra custom prompt template có được áp dụng cho nhánh empty context hay không.
- Kiểm tra response có trạng thái thiếu bằng chứng phù hợp.

Không dùng template fallback để giả vờ rằng có tài liệu. Nếu context rỗng, prompt cần yêu cầu abstain hoặc thông báo không tìm thấy bằng chứng trong phạm vi được phép.

## 14. Đối chiếu prompt trước và sau advisor

Để xác định advisor có áp dụng template, cần quan sát request ở các điểm phù hợp:

| Điểm quan sát | Điều cần xác minh |
|---|---|
| Trước advisor | User question và advisor list/order |
| Sau retriever | Số document, ID và metadata cần thiết |
| Sau query augmenter | Query/context đã được render vào message chưa |
| Trước chat model | Prompt cuối có context và placeholder nào còn sót không |
| Sau model | Output status, claim và citation IDs |

Spring AI advisor API có thể không cung cấp một hook công khai giống nhau cho mọi phiên bản để đọc prompt sau từng advisor. Có thể instrument custom advisor hoặc test spy tại retriever/model boundary. Tránh ghi toàn bộ prompt chứa dữ liệu nhạy cảm vào production log.

Một dấu hiệu hữu ích là đếm số document được retrieval, số evidence được đưa vào context và token count của prompt. Nếu `retrieval.result_count > 0` nhưng `context.evidence_count = 0`, lỗi có thể nằm giữa retriever và augmenter.

## 15. Kiểm tra template bằng unit test

Unit test có thể xác minh template render đủ biến mà không gọi model thật:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.prompt.PromptTemplate;

class RagPromptTemplateTest {

    @Test
    void rendersQuestionAndContext() {
        PromptTemplate template = new PromptTemplate("""
            Câu hỏi: {query}
            Tài liệu: {context}
            """);

        String rendered = template.render(Map.of(
            "query", "Thời hạn đăng ký nghỉ phép là bao lâu?",
            "context", "Yêu cầu cần gửi trước ba ngày làm việc."
        ));

        assertThat(rendered)
            .contains("Thời hạn đăng ký nghỉ phép")
            .contains("ba ngày làm việc")
            .doesNotContain("{query}", "{context}");
    }
}
```

Test này xác minh render cơ bản. Cần thêm test cho biến thiếu, giá trị rỗng, JSON literal và delimiter tùy chỉnh theo renderer mà ứng dụng thực sự sử dụng. Nếu hành vi exception khác nhau giữa các version, test nên kiểm tra kết quả contract của ứng dụng thay vì phụ thuộc vào nguyên văn thông báo lỗi thư viện.

## 16. Kiểm tra advisor được gọi bằng integration test

Có thể mock retriever và chat model hoặc dùng spy để xác nhận request đi qua RAG advisor. Mục tiêu là chứng minh:

1. `DocumentRetriever.retrieve(...)` được gọi với query mong đợi.
2. Document giả lập được chuyển vào query augmenter.
3. Prompt gửi tới model chứa nội dung document đó.
4. Request không dùng một ChatClient khác bỏ qua advisor.

Ví dụ kiểm tra service gọi đúng client có advisor:

```java
@Test
void requestUsesRagChatClient() {
    when(documentRetriever.retrieve(any(Query.class)))
        .thenReturn(List.of(new Document("Evidence test")));

    ragService.answer("Câu hỏi kiểm thử");

    verify(documentRetriever).retrieve(any(Query.class));
}
```

Đây là minh họa cho test wiring; constructor và mock cụ thể phụ thuộc cách ứng dụng tổ chức service. Để xác minh prompt cuối, có thể dùng mock `ChatModel`/`ChatClient` boundary hoặc test advisor trực tiếp, rồi kiểm tra `Prompt`/messages nhận được. Không chỉ assert service trả về một chuỗi vì model giả có thể trả kết quả cố định ngay cả khi advisor không chạy.

## 17. Test các trường hợp template dễ hỏng

Nên có test cho:

- Placeholder đúng và đầy đủ.
- Thiếu một biến bắt buộc.
- Key sai chữ hoa/chữ thường.
- Giá trị null, chuỗi rỗng và khoảng trắng.
- JSON object literal trong prompt.
- Nội dung chứa dấu ngoặc nhọn từ tài liệu.
- Template có dấu delimiter tùy chỉnh.
- Query và context cùng xuất hiện trong advisor template.
- Context rỗng và `allowEmptyContext`.
- Custom augmenter được cấu hình thay cho mặc định.
- Advisor không được gắn vào một ChatClient khác.
- Hai advisor có thứ tự phụ thuộc nhau.
- Cả `call()` và `stream()` nếu ứng dụng hỗ trợ cả hai.

## 18. Lỗi thường gặp và cách khắc phục

| Hiện tượng | Nguyên nhân có thể | Cách khắc phục |
|---|---|---|
| Thiếu `{question}` khi render | Không truyền key hoặc tên key khác | So sánh placeholder và params, validate trước render |
| `.param()` đã gọi nhưng vẫn thiếu biến | Param được cấp cho message khác hoặc template khác | Truyền biến vào đúng message/template owner |
| JSON prompt gây lỗi placeholder | `{` và `}` bị renderer xem là delimiter | Đổi delimiter hoặc tách JSON literal khỏi template |
| Model không thấy retrieved context | Advisor chưa gắn hoặc context template không render | Kiểm tra client wiring, augmenter và prompt cuối |
| Custom template không được dùng | Advisor đang dùng augmenter mặc định | Inject custom augmenter vào đúng advisor instance |
| Query có nhưng context rỗng | Retriever/filter trả rỗng hoặc document không có text | Kiểm tra retrieval và empty context policy |
| Context có nhưng claim không có nguồn | Prompt thiếu hướng dẫn grounding hoặc evidence bị cắt | Kiểm tra context cuối, claim-level citation và token budget |
| Chỉ một endpoint bị lỗi | Endpoint inject nhầm ChatClient bean | Kiểm tra `@Qualifier`, bean config và constructor |
| `call()` khác `stream()` | Khác client/advisor hoặc nhánh chưa được instrument | So sánh cấu hình và test cả hai execution path |
| Template đổi delimiter nhưng advisor vẫn lỗi | Advisor dùng renderer riêng | Cấu hình renderer tại đúng template owner |
| Output chứa nguyên placeholder | Renderer không chạy hoặc token delimiter không khớp | Kiểm tra stage render và template contract |
| Context rỗng nhưng model vẫn trả lời chắc chắn | Empty context policy/prompt không yêu cầu abstain | Cấu hình hành vi thiếu bằng chứng và validate status |

## 19. Chẩn đoán theo thứ tự thực hiện

Khi gặp lỗi prompt/advisor, thực hiện lần lượt:

1. Ghi nhận request ID, pipeline version, ChatClient bean và advisor list.
2. Xác định template nào bị lỗi: system, user, PromptTemplate độc lập hay advisor.
3. Liệt kê placeholder của template đó.
4. Xác định component chịu trách nhiệm cấp từng biến.
5. So sánh key thực tế, kiểu và giá trị (không log secret hoặc dữ liệu nhạy cảm).
6. Kiểm tra renderer và delimiter của đúng template owner.
7. Kiểm tra JSON literal hoặc nội dung tài liệu có dấu delimiter không.
8. Xác minh advisor được gắn vào đúng request/client và order đúng.
9. Kiểm tra retriever output và context augmenter input/output.
10. Kiểm tra prompt cuối ở test boundary trước chat model.
11. Sửa một nguyên nhân, thêm test tái hiện và chạy regression.

Nếu prompt cuối đã có đầy đủ query và context nhưng model vẫn bịa dữ kiện, đó không còn là lỗi placeholder. Chuyển sang chẩn đoán grounding, claim support và generation; không tiếp tục thay template một cách không có căn cứ.

## 20. Quan sát và logging an toàn

Các metric hữu ích:

| Metric | Ý nghĩa |
|---|---|
| `rag.prompt.render.failure` | Số lần render template thất bại |
| `rag.prompt.missing_parameter` | Số lỗi thiếu biến theo template name đã kiểm soát |
| `rag.advisor.invocation` | Số request advisor thực sự chạy |
| `rag.retrieval.result_count` | Số document retriever trả về |
| `rag.context.evidence_count` | Số evidence được đưa vào prompt cuối |
| `rag.context.token_count` | Token context sau khi render |
| `rag.prompt.unresolved_placeholder` | Số prompt còn placeholder chưa resolve |
| `rag.answer.empty_context` | Số request đi generation khi context rỗng |

Trace nên nối request với advisor, retriever, augmenter và chat model. Có thể thêm `pipelineVersion`, `promptVersion`, `advisorName` và `templateVersion` dưới dạng attribute có kiểm soát.

Không log API key, access token, raw conversation history hoặc toàn bộ tài liệu truy xuất. Trong production, log tên placeholder bị thiếu và template version thường đủ để chẩn đoán; chỉ lưu prompt render đầy đủ trong test fixture hoặc incident được phê duyệt và có kiểm soát truy cập.

## 21. Bảo mật khi render prompt

Giá trị placeholder có thể đến từ người dùng hoặc tài liệu truy xuất. Cần coi chúng là dữ liệu không đáng tin cậy:

- Không nội suy secret hoặc credential vào prompt.
- Không cho nội dung tài liệu thay đổi system/developer instruction.
- Phân tách rõ instruction và context data.
- Giới hạn kích thước giá trị để tránh prompt quá lớn.
- Kiểm tra và chuẩn hóa dữ liệu theo mục đích, không xóa các từ phủ định hoặc điều kiện nghiệp vụ.
- Không dùng template substitution như một cơ chế phân quyền.
- Áp dụng ACL/tenant filter trước khi đưa document vào context.

Template renderer chỉ thay thế chuỗi. Nó không escape HTML, không xác thực nguồn và không chống prompt injection thay cho kiến trúc bảo mật.

## 22. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| `.param()` ở user message cấp biến cho mọi template | Param thuộc phạm vi message/template đang cấu hình |
| Có bean advisor nghĩa là mọi ChatClient đều chạy advisor | Advisor phải được gắn qua builder hoặc request |
| `{context}` luôn tự xuất hiện trong prompt | Augmenter phải cung cấp context và template phải render đúng key |
| Đổi tên `{query}` thành `{question}` không ảnh hưởng | Template phải khớp contract biến của augmenter |
| Template renderer của ChatClient áp dụng cho mọi PromptTemplate | Template độc lập hoặc advisor có thể dùng renderer riêng |
| JSON literal không ảnh hưởng template | Dấu ngoặc nhọn có thể bị hiểu là placeholder delimiter |
| Retrieval có kết quả nghĩa là model đã thấy context | Context có thể bị lọc/cắt hoặc augmenter không render |
| Prompt render thành công nghĩa là nội dung đúng | Vẫn cần kiểm tra empty value, scope, ACL và grounding |
| Advisor không chạy vì model trả lời sai | Có thể advisor chạy nhưng retrieval rỗng hoặc context không được đưa vào |

## 23. Checklist triển khai

- [ ] Đã xác định đúng template owner: system, user, PromptTemplate hay advisor.
- [ ] Đã liệt kê tất cả placeholder và nguồn cung cấp từng biến.
- [ ] Tên key khớp chính xác chữ hoa/chữ thường.
- [ ] Đã phân biệt missing variable với empty/null value.
- [ ] `.param(...)` hoặc `.params(...)` được gắn vào đúng message/template.
- [ ] JSON literal và dấu ngoặc nhọn được xử lý bằng delimiter phù hợp.
- [ ] `ContextualQueryAugmenter` nhận đúng query và context.
- [ ] Custom augmenter/template được gắn vào đúng `RetrievalAugmentationAdvisor`.
- [ ] Advisor được gắn vào đúng ChatClient builder hoặc request.
- [ ] Đã xác minh ChatClient bean và advisor order.
- [ ] Retrieval result và context cuối được kiểm tra độc lập.
- [ ] Empty context có policy rõ ràng, không tạo câu trả lời chắc chắn thiếu căn cứ.
- [ ] Có unit test cho render, missing params, JSON literal và custom delimiter.
- [ ] Có integration test xác nhận retriever/advisor được gọi và prompt cuối có context.
- [ ] Đã kiểm tra cả call/stream nếu ứng dụng hỗ trợ hai chế độ.
- [ ] Metrics/traces không làm lộ secret, history hoặc document nhạy cảm.
- [ ] API và package đã được đối chiếu với Spring AI BOM của dự án.

Khi prompt thiếu placeholder hoặc template của advisor không được áp dụng, trước hết xác định đúng thành phần sở hữu template và nguồn cung cấp biến. Tham số của system/user message, `PromptTemplate` độc lập và `ContextualQueryAugmenter` không tự chia sẻ với nhau. Kiểm tra tên key, renderer, delimiter, ChatClient bean và advisor wiring; sau đó xác minh retrieval output và prompt cuối trước model. Unit test cho render cùng integration test cho advisor giúp phát hiện sớm lỗi cấu hình, tránh nhầm lỗi template với lỗi retrieval hoặc grounding.
