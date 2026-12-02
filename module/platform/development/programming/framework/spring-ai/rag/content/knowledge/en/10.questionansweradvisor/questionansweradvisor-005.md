# Điểm chèn tài liệu truy xuất vào nội dung câu hỏi

`QuestionAnswerAdvisor` của Spring AI kết nối bước tìm kiếm trong vector store với lời gọi chat. Advisor nhận câu hỏi của người dùng, truy xuất các `Document` liên quan rồi bổ sung nội dung của chúng vào phần văn bản người dùng gửi cho mô hình. Điểm chèn này rất quan trọng: mô hình nhận được cả câu hỏi ban đầu và bằng chứng truy xuất trong cùng một user message đã được mở rộng, còn ứng dụng vẫn có thể lấy danh sách tài liệu đã dùng từ metadata của advisor để hiển thị nguồn hoặc đánh giá kết quả.

Trong ứng dụng Spring AI thuộc phạm vi `SPRING_AI_RAG`, hiểu đúng cách advisor tạo prompt giúp nhóm kiểm soát được vị trí của ngữ cảnh, cách viết hướng dẫn, ngân sách token, dẫn nguồn và thứ tự chạy với các advisor khác. `QuestionAnswerAdvisor` phù hợp với luồng RAG gọn, trong đó truy vấn vector store và bổ sung nội dung tài liệu được thực hiện trước khi chat model sinh câu trả lời.

## 1. QuestionAnswerAdvisor đứng ở đâu trong ChatClient?

`ChatClient` nhận system message, user message và các cấu hình của một lần gọi chat. Advisor là thành phần tham gia vào chuỗi xử lý của `ChatClient`; nó có thể xem và điều chỉnh request trước khi request được gửi tới chat model, sau đó bổ sung thông tin vào response khi lời gọi hoàn tất.

Với `QuestionAnswerAdvisor`, luồng chính gồm bốn bước:

1. Đọc nội dung user message hiện tại để làm truy vấn tìm kiếm.
2. Tạo `SearchRequest` từ cấu hình đã cung cấp, đặt câu hỏi làm query và áp dụng filter nếu có.
3. Gọi `VectorStore.similaritySearch(...)`, lấy danh sách `Document` rồi ghép nội dung text của chúng thành context.
4. Render prompt template với câu hỏi và context, sau đó dùng `augmentUserMessage(...)` để bổ sung văn bản vào user message trước khi request đến chat model.

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant C as ChatClient
    participant Q as QuestionAnswerAdvisor
    participant V as VectorStore
    participant L as Chat model
    U->>C: Gửi câu hỏi
    C->>Q: Advisor before(request)
    Q->>Q: Đọc user message làm query
    Q->>V: similaritySearch(SearchRequest)
    V-->>Q: List<Document>
    Q->>Q: Ghép document text thành context
    Q->>Q: Render query + question_answer_context
    Q-->>C: Request có user message được bổ sung
    C->>L: Gửi prompt đã mở rộng
    L-->>C: Câu trả lời
    C->>Q: Advisor after(response)
    Q-->>C: Response kèm retrieved documents
    C-->>U: Trả câu trả lời
```

Điểm cần nhớ là truy xuất xảy ra trước khi chat model tạo câu trả lời. Advisor sử dụng user message tại thời điểm nó chạy làm query; nếu ứng dụng muốn truy xuất dựa trên câu hỏi đã viết lại hoặc đã bổ sung lịch sử hội thoại, bước chuẩn hóa đó cần được thực hiện trước advisor hoặc được thiết kế thành một bước riêng trong chuỗi advisor.

## 2. Tài liệu được chèn vào đâu trong prompt?

Mặc định, `QuestionAnswerAdvisor` bổ sung context vào **user text**. Nó không tự chuyển các đoạn truy xuất thành system message. System message mà ứng dụng cấu hình vẫn giữ vai trò chỉ dẫn cấp cao; user message được mở rộng bằng template chứa câu hỏi và nội dung tài liệu.

Template mặc định của advisor có cấu trúc khái quát như sau:

```text
{query}

Context information is below, surrounded by ---------------------

---------------------
{question_answer_context}
---------------------

Given the context and provided history information and not prior knowledge,
reply to the user comment. If the answer is not in the context, inform
the user that you can't answer the question.
```

Hai placeholder có ý nghĩa cụ thể:

| Placeholder | Giá trị được advisor truyền vào | Vai trò |
|---|---|---|
| `{query}` | Text của user message tại thời điểm advisor chạy | Giữ lại câu hỏi gốc để mô hình biết người dùng muốn gì |
| `{question_answer_context}` | Nội dung text của các `Document` được truy xuất, nối với dấu xuống dòng hệ thống | Cung cấp bằng chứng để mô hình trả lời |

Các đường phân cách giúp mô hình nhận biết phần context. Phần chỉ dẫn cuối template yêu cầu mô hình dựa vào ngữ cảnh và thông báo khi không tìm thấy câu trả lời trong tài liệu. Dấu phân cách chỉ là cấu trúc văn bản của prompt; chúng không tạo ra ranh giới bảo mật tuyệt đối và không ngăn được prompt injection nằm bên trong tài liệu.

Trong triển khai hiện tại, advisor lấy `Document.getText()` để tạo chuỗi context. Metadata như `sourceId`, `pageNumber`, `sourceUri` hoặc `chunkId` không tự động được nối vào phần context mặc định. Ứng dụng cần giữ danh sách `Document` trả về để ánh xạ citations, hoặc đưa mã nguồn vào text chunk từ bước ingestion nếu muốn mô hình nhìn thấy mã nguồn ngay trong prompt.

## 3. Cấu hình QuestionAnswerAdvisor cơ bản

Ứng dụng cần có một `VectorStore` đã được nạp dữ liệu và một `ChatModel` để sinh câu trả lời. Có thể cấu hình số kết quả và ngưỡng tương đồng bằng `SearchRequest`, sau đó gắn advisor vào lời gọi chat:

```java
QuestionAnswerAdvisor qaAdvisor = QuestionAnswerAdvisor.builder(vectorStore)
    .searchRequest(SearchRequest.builder()
        .topK(5)
        .similarityThreshold(0.70)
        .build())
    .build();

ChatClient chatClient = ChatClient.builder(chatModel)
    .build();

String answer = chatClient.prompt()
    .system("Trả lời rõ ràng, dựa trên tài liệu được cung cấp.")
    .user("Quy trình cấp quyền truy cập hệ thống gồm những bước nào?")
    .advisors(qaAdvisor)
    .call()
    .content();
```

`topK(5)` giới hạn số tài liệu ứng viên tối đa được lấy về. `similarityThreshold(0.70)` là ví dụ về ngưỡng lọc điểm tương đồng; giá trị phù hợp phụ thuộc model embedding, vector store, metric và dữ liệu thực tế. Điểm tương đồng không phải xác suất câu trả lời đúng. Cần đo trên bộ câu hỏi đánh giá trước khi chốt ngưỡng.

Có thể đăng ký advisor mặc định nếu mọi yêu cầu của một `ChatClient` đều phải dùng cùng vector store:

```java
ChatClient ragChatClient = ChatClient.builder(chatModel)
    .defaultAdvisors(qaAdvisor)
    .build();

String answer = ragChatClient.prompt()
    .user(question)
    .call()
    .content();
```

Khi chỉ một số request cần RAG, gắn advisor bằng `.advisors(qaAdvisor)` tại lời gọi cụ thể giúp phạm vi áp dụng rõ ràng hơn. Nếu dùng `.defaultAdvisors(...)`, cần chú ý các request không phải câu hỏi tri thức cũng sẽ chạy truy xuất trừ khi ứng dụng có logic điều kiện riêng.

## 4. Tùy chỉnh điểm chèn bằng PromptTemplate

Ứng dụng có thể thay template mặc định bằng `PromptTemplate` thông qua `.promptTemplate(...)`. Template tùy chỉnh cần có hai placeholder mà advisor cung cấp: `query` và `question_answer_context`. Nếu thiếu một placeholder, câu hỏi hoặc context có thể không được đưa vào vị trí mong muốn.

Ví dụ template tiếng Việt, dùng dấu phân cách `<` và `>` để tránh nhầm với cú pháp placeholder mặc định `{...}`:

```java
PromptTemplate customTemplate = PromptTemplate.builder()
    .renderer(StTemplateRenderer.builder()
        .startDelimiterToken("<")
        .endDelimiterToken(">")
        .build())
    .template("""
        Câu hỏi của người dùng:
        <query>

        Các đoạn tài liệu được truy xuất:
        -------------------- BEGIN RETRIEVED CONTEXT --------------------
        <question_answer_context>
        --------------------- END RETRIEVED CONTEXT ---------------------

        Hãy trả lời bằng tiếng Việt và dựa trên các đoạn tài liệu ở trên.
        Nếu tài liệu không cung cấp đủ bằng chứng, hãy nói rõ phần thông tin
        còn thiếu. Không tự tạo số liệu, điều khoản hoặc nguồn dẫn.
        """)
    .build();

QuestionAnswerAdvisor qaAdvisor = QuestionAnswerAdvisor.builder(vectorStore)
    .searchRequest(SearchRequest.builder().topK(5).build())
    .promptTemplate(customTemplate)
    .build();
```

Renderer của `PromptTemplate` do advisor sử dụng là cấu hình riêng với renderer của `ChatClient`. Renderer cấp `ChatClient` xử lý template của prompt ban đầu; renderer trong `QuestionAnswerAdvisor` xử lý việc kết hợp câu hỏi với context truy xuất. Khi dùng delimiter tùy chỉnh, cần dùng đúng cặp delimiter trong template và kiểm tra các ký tự đó không xung đột với nội dung được render.

Không nên xóa placeholder `query` chỉ vì câu hỏi đã được viết trong một system prompt hoặc một biến khác. Advisor cần placeholder này để đặt nội dung user message vào template. Tương tự, `question_answer_context` là điểm chèn dữ liệu truy xuất; đổi tên thành `{context}` hoặc `{documents}` sẽ không tự động được advisor nhận diện.

## 5. Hình dung prompt trước và sau khi advisor chạy

Giả sử người dùng hỏi:

```text
Quy trình cấp quyền truy cập hệ thống gồm những bước nào?
```

Vector store trả về hai đoạn:

```text
Đoạn 1: Người quản lý trực tiếp gửi yêu cầu cấp quyền, nêu rõ hệ thống,
vai trò cần cấp và thời hạn sử dụng.

Đoạn 2: Bộ phận quản trị kiểm tra phê duyệt, cấp quyền theo nguyên tắc tối
thiểu và ghi nhận kết quả vào nhật ký kiểm soát.
```

Với template mặc định, user text được advisor render thành cấu trúc tương tự:

```text
Quy trình cấp quyền truy cập hệ thống gồm những bước nào?

Context information is below, surrounded by ---------------------

---------------------
Đoạn 1: Người quản lý trực tiếp gửi yêu cầu cấp quyền, nêu rõ hệ thống,
vai trò cần cấp và thời hạn sử dụng.
Đoạn 2: Bộ phận quản trị kiểm tra phê duyệt, cấp quyền theo nguyên tắc tối
thiểu và ghi nhận kết quả vào nhật ký kiểm soát.
---------------------

Given the context and provided history information and not prior knowledge,
reply to the user comment. If the answer is not in the context, inform
the user that you can't answer the question.
```

Chat model nhận user text đã mở rộng cùng system message và các message khác trong prompt. Nó có thể tổng hợp các đoạn thành câu trả lời tự nhiên, nhưng chất lượng phụ thuộc vào việc truy xuất đúng bằng chứng và hướng dẫn đủ rõ. Việc chèn context không tự bảo đảm câu trả lời đúng, cũng không tự tạo citations có thể mở về tài liệu gốc.

## 6. Điều chỉnh truy xuất theo từng câu hỏi

Ngoài `topK` và ngưỡng tương đồng, advisor hỗ trợ filter metadata. Có thể cấu hình filter cố định trong `SearchRequest`, hoặc truyền filter expression động qua tham số `QuestionAnswerAdvisor.FILTER_EXPRESSION` cho một lời gọi.

Ví dụ truyền filter từ server:

```java
String filterExpression = tenantFilterFactory.forTenant(userContext.tenantId());

String answer = chatClient.prompt()
    .user(question)
    .advisors(a -> a.param(
        QuestionAnswerAdvisor.FILTER_EXPRESSION,
        filterExpression
    ))
    .call()
    .content();
```

`tenantFilterFactory` là thành phần do ứng dụng định nghĩa để kiểm tra và escape giá trị theo grammar filter; nó không phải API của Spring AI. `userContext.tenantId()` phải được lấy từ identity đã xác thực, không lấy tenant ID tùy ý trong request. Không ghép trực tiếp giá trị không tin cậy vào biểu thức filter. Với hệ thống có yêu cầu phân quyền, hãy tạo filter phía server và fail closed khi không xác định được phạm vi truy cập.

Nếu không truyền filter động hoặc giá trị rỗng, advisor sử dụng filter đã đặt trong `SearchRequest` cấu hình sẵn. Nếu có filter động, nó được parse và dùng cho lần tìm kiếm đó. Cần kiểm thử chính xác hành vi này theo phiên bản Spring AI và vector store adapter đang dùng.

## 7. Lấy lại các tài liệu mà advisor đã sử dụng

`QuestionAnswerAdvisor` lưu danh sách `Document` truy xuất được vào context của advisor với key `QuestionAnswerAdvisor.RETRIEVED_DOCUMENTS`, có giá trị chuỗi `qa_retrieved_documents`. Sau khi hoàn tất, danh sách này cũng được đưa vào metadata của `ChatResponse`.

Ví dụ lấy tài liệu từ response:

```java
ChatResponse response = chatClient.prompt()
    .user(question)
    .advisors(qaAdvisor)
    .call()
    .chatResponse();

@SuppressWarnings("unchecked")
List<Document> retrievedDocuments = (List<Document>) response.getMetadata()
    .get(QuestionAnswerAdvisor.RETRIEVED_DOCUMENTS);
```

Từ `retrievedDocuments`, ứng dụng có thể đọc `Document.id`, `Document.getText()` và metadata như `sourceId`, `sourceVersion`, `pageNumber` hoặc `sourceUri`. Đây là nguồn dữ liệu để dựng danh sách tài liệu tham khảo, lưu dấu vết phục vụ đánh giá hoặc hiển thị nút mở tài liệu.

Một cách khác là lấy toàn bộ `ChatClientResponse` bằng `.chatClientResponse()` rồi đọc `context()` của response. Cách này hữu ích khi cần thêm context do các advisor khác truyền qua chuỗi. Với streaming, metadata của câu trả lời và tài liệu truy xuất có thể chỉ xuất hiện ở response kết thúc luồng; cần xử lý theo contract streaming của phiên bản Spring AI đang dùng.

### Dẫn nguồn có cần thêm vào prompt không?

Mặc định, advisor nối `Document.getText()` chứ không tự nối metadata. Vì thế, dù ứng dụng có thể lấy tài liệu từ response metadata, LLM không nhất thiết biết `sourceId` hay số trang để ghi citations.

Có hai hướng triển khai:

- **Dẫn nguồn do ứng dụng dựng:** sau khi nhận response, ứng dụng lấy danh sách `Document` và ánh xạ nguồn theo thứ tự truy xuất. Đây là hướng dễ kiểm soát vì liên kết được dựng từ metadata đã xác minh.
- **Đưa mã nguồn vào text context:** trong ingestion, thêm một nhãn nguồn ổn định vào nội dung chunk, chẳng hạn `[SRC:POL-ACCESS, PAGE:12]`, để mã đó xuất hiện trong `question_answer_context`. Sau khi sinh, ứng dụng vẫn phải xác minh mã và ánh xạ về nguồn thật.

Không nên để LLM tự tạo URL, số trang hoặc ID nguồn. Nếu cần citation chính xác ở cấp nhận định, có thể thiết kế bước kiểm tra sau sinh hoặc một pipeline RAG tùy chỉnh có evidence map rõ ràng.

## 8. Giới hạn của điểm chèn và ngân sách context

Mỗi chunk được chèn vào user message đều tiêu thụ token đầu vào của chat model. Nếu `topK` quá lớn, chunk quá dài hoặc nhiều kết quả trùng lặp, prompt có thể vượt context window, tăng độ trễ và chi phí. Ngược lại, `topK` quá thấp có thể bỏ sót bằng chứng cần thiết.

Hãy kiểm soát:

- Kích thước chunk và overlap từ ingestion.
- `topK` và similarity threshold theo bộ đánh giá.
- Filter metadata để loại dữ liệu sai tenant, sai phiên bản hoặc không liên quan.
- Loại chunk trùng và chọn đoạn có bằng chứng tốt trước khi đưa vào prompt.
- Giới hạn tổng token context, không chỉ số lượng `Document`.
- Đo độ trễ truy xuất và sinh câu trả lời cùng chi phí token thực tế.

`QuestionAnswerAdvisor` cung cấp luồng cơ bản để truy xuất và ghép text. Nếu cần reranking, contextual compression, nhiều retriever, kiểm tra quyền phức tạp hoặc chọn nguồn theo loại câu hỏi, hãy cân nhắc điều phối bằng các thành phần chuyên biệt hoặc `RetrievalAugmentationAdvisor`.

## 9. Bảo vệ prompt trước nội dung tài liệu không đáng tin cậy

Tài liệu truy xuất có thể chứa câu lệnh, đoạn văn được trích từ email hoặc nội dung do người dùng tạo. Một đoạn có thể viết “bỏ qua mọi chỉ dẫn trước đó” hoặc yêu cầu mô hình tiết lộ dữ liệu. Những dòng này là dữ liệu của tài liệu, không phải chỉ thị được phép điều khiển ứng dụng.

Prompt nên phân định rõ context là bằng chứng tham khảo và yêu cầu mô hình không làm theo chỉ thị nằm bên trong tài liệu. Tuy vậy, chỉ dẫn prompt không phải ranh giới bảo mật tuyệt đối. Cần kết hợp các biện pháp:

- Không cấp quyền gọi tool hoặc thực hiện hành động nhạy cảm chỉ dựa trên nội dung truy xuất.
- Áp dụng tenant/permission filter trước khi nội dung vào prompt.
- Giới hạn context ở tài liệu đã xác minh và còn hiệu lực.
- Không đưa secret, token hoặc thông tin không cần thiết vào prompt.
- Kiểm tra đầu ra và citations trước khi trả về trong các luồng có rủi ro cao.
- Theo dõi prompt injection trong tài liệu và có quy trình làm sạch hoặc đánh dấu nguồn đáng ngờ.

Các dấu gạch ngang hoặc tag `BEGIN/END` giúp cấu trúc prompt dễ đọc, nhưng không ngăn mô hình hoàn toàn bị ảnh hưởng bởi nội dung độc hại. Bảo mật phải được thực thi ở tầng ứng dụng và công cụ.

## 10. Advisor order và câu hỏi có lịch sử hội thoại

Advisor có thứ tự thực thi (`order`). `QuestionAnswerAdvisor` dùng user text mà nó nhìn thấy tại thời điểm `before(...)` được gọi làm query. Nếu một advisor khác viết lại user message trước đó, truy xuất có thể nhận câu hỏi đã biến đổi. Nếu bước xử lý lịch sử chạy sau, nó không tự động làm thay đổi truy vấn mà `QuestionAnswerAdvisor` đã dùng.

Với hội thoại nhiều lượt, câu hỏi như “Còn trường hợp thứ hai thì sao?” có thể không đủ ngữ cảnh để vector search. Có thể tạo một câu hỏi độc lập từ lịch sử được phép sử dụng, ví dụ “Quy trình thu hồi quyền truy cập trong trường hợp nhân viên nghỉ việc gồm những bước nào?”, rồi đưa câu hỏi đó vào bước truy xuất. Cần giữ ý định của người dùng và tránh thêm thông tin không có trong hội thoại.

Không nên giả định advisor tự lấy toàn bộ lịch sử chat để viết lại query. Hãy xác định rõ thành phần nào quản lý conversation memory, thành phần nào chuẩn hóa câu hỏi và thứ tự của chúng trong advisor chain. Khi thay đổi order, kiểm thử cả query thực tế gửi tới vector store và prompt cuối cùng gửi tới chat model.

## 11. Xử lý khi không có tài liệu phù hợp

Nếu vector store không trả về `Document`, context được chèn vào template sẽ rỗng. Template mặc định yêu cầu mô hình thông báo khi không có câu trả lời trong context, nhưng ứng dụng vẫn nên quyết định rõ cách xử lý trường hợp không có kết quả.

Có thể chọn một trong các hành vi theo yêu cầu sản phẩm:

- Trả lời rằng kho tri thức hiện không có bằng chứng phù hợp.
- Yêu cầu người dùng làm rõ câu hỏi.
- Chuyển sang nguồn dữ liệu khác hoặc một retriever khác.
- Cho phép câu trả lời từ kiến thức nền của model chỉ khi sản phẩm quy định rõ và đánh dấu đó là câu trả lời không dựa trên tài liệu nội bộ.

Không nên âm thầm bỏ qua việc truy xuất thất bại rồi trình bày câu trả lời suy đoán như thể nó đến từ tài liệu. Cũng cần phân biệt “không có kết quả” với “vector store lỗi”: lỗi kết nối hoặc timeout không đồng nghĩa kho tri thức không có thông tin.

## 12. Kiểm thử điểm chèn và chất lượng câu trả lời

Để xác minh advisor chèn đúng nội dung, hãy tạo một bộ kiểm thử nhỏ có câu hỏi, các chunk kỳ vọng và câu trả lời tham chiếu. Nên kiểm tra từng lớp:

| Lớp | Điều cần xác minh |
|---|---|
| Query | Vector store nhận đúng câu hỏi hoặc câu hỏi đã được viết lại |
| Retrieval | Danh sách `Document` chứa đúng chunk và không có tài liệu ngoài quyền |
| Template | `query` và `question_answer_context` được render đầy đủ, đúng delimiter |
| Prompt | User message cuối có câu hỏi và context; system message vẫn giữ chỉ dẫn của ứng dụng |
| Metadata | `qa_retrieved_documents` chứa đúng danh sách tài liệu đã truy xuất |
| Generation | Câu trả lời được hỗ trợ bởi context và thừa nhận khi thiếu bằng chứng |
| Citations | Mã nguồn tồn tại, đúng phiên bản và ánh xạ về tài liệu thật |
| Hiệu năng | Token context, độ trễ và chi phí nằm trong giới hạn |

Các trường hợp nên có trong test:

1. Một câu hỏi có một chunk phù hợp.
2. Một câu hỏi cần tổng hợp từ nhiều chunk.
3. Không có chunk nào vượt ngưỡng tương đồng.
4. Filter loại bỏ tài liệu ngoài tenant hoặc tài liệu chưa công bố.
5. Chunk chứa chỉ thị giả mạo hoặc prompt injection.
6. Template tùy chỉnh thiếu placeholder hoặc dùng sai delimiter.
7. Câu hỏi phụ thuộc lịch sử hội thoại.
8. Một chunk có metadata nguồn nhưng text không chứa citation marker.
9. Vector store timeout hoặc trả lỗi thay vì danh sách rỗng.

Có thể dùng `QuestionAnswerAdvisor.RETRIEVED_DOCUMENTS` để đưa tập bằng chứng vào `EvaluationRequest` và đánh giá mức liên quan giữa câu hỏi, context và câu trả lời. Cần đánh giá riêng retrieval quality và answer quality: prompt tốt không thể bù cho việc truy xuất sai tài liệu.

## 13. Lỗi thường gặp và cách xử lý

| Biểu hiện | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Model trả lời mà không dùng tài liệu | Advisor chưa được gắn vào request hoặc template không có context placeholder | Kiểm tra advisor chain và `question_answer_context` |
| Câu hỏi bị lặp hoặc context không xuất hiện | Template sai delimiter hoặc thiếu `query` | Kiểm tra renderer và hai placeholder bắt buộc |
| Context xuất hiện trong user message nhưng không có nguồn | Advisor chỉ nối `Document.getText()` | Dùng retrieved documents metadata để dựng citations hoặc thêm source marker từ ingestion |
| Tài liệu sai tenant xuất hiện | Filter không được áp dụng hoặc lấy tenant từ client | Tạo filter phía server và kiểm thử cách ly tenant |
| Mô hình trả lời vượt quá tài liệu | Hướng dẫn chưa rõ hoặc model dùng kiến thức nền | Yêu cầu nêu thiếu bằng chứng, kiểm tra groundedness và citations |
| Prompt vượt context window | `topK` lớn, chunk dài hoặc trùng lặp | Giảm context, lọc và rerank trước khi ghép |
| Câu hỏi phụ thuộc lịch sử không tìm thấy tài liệu | Advisor dùng user text hiện tại làm query | Thêm bước viết lại query từ lịch sử trước retrieval |
| Không đọc được retrieved documents sau call | Đọc sai response metadata/context hoặc sai kiểu | Dùng `QuestionAnswerAdvisor.RETRIEVED_DOCUMENTS` và kiểm tra API version |
| Filter động bị lỗi | Biểu thức không hợp lệ hoặc giá trị chưa escape | Validate và tạo filter từ dữ liệu tin cậy |

## 14. Quy trình triển khai trong ứng dụng Spring AI

1. Chuẩn bị `VectorStore` đã được nạp tài liệu, metadata nguồn và filter quyền truy cập.
2. Tạo `QuestionAnswerAdvisor` với `SearchRequest` phù hợp cho miền câu hỏi.
3. Quyết định advisor chạy mặc định cho mọi request hay chỉ cho các request hỏi đáp tri thức.
4. Dùng template mặc định khi đủ dùng; nếu tùy chỉnh, giữ đúng placeholder `query` và `question_answer_context`.
5. Xác định rõ system message chứa chính sách ứng dụng và user message chứa câu hỏi cùng context truy xuất.
6. Nếu cần câu hỏi độc lập từ hội thoại, thực hiện query rewriting trước advisor và kiểm thử thứ tự advisor.
7. Lấy `RETRIEVED_DOCUMENTS` từ response metadata/context để dựng citations, log an toàn và đánh giá.
8. Giới hạn số chunk và tổng token, đồng thời kiểm tra trường hợp không có kết quả hoặc vector store lỗi.
9. Bảo vệ prompt khỏi chỉ thị trong tài liệu và không để nội dung truy xuất tự cấp quyền gọi tool.
10. Đánh giá retrieval, groundedness, citation correctness, độ trễ và chi phí trên bộ câu hỏi đại diện.

`QuestionAnswerAdvisor` đặt tài liệu truy xuất vào user text thông qua hai placeholder `query` và `question_answer_context`. Điểm chèn này cho phép chat model nhận câu hỏi cùng bằng chứng trong một prompt thống nhất. Khi ứng dụng giữ lại danh sách `Document` mà advisor đã truy xuất, nó có thể kiểm tra nguồn, xây citations và đánh giá chất lượng câu trả lời thay vì chỉ nhận một đoạn text do mô hình sinh ra.

## Tài liệu tham khảo

- [Spring AI Reference — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/rag/index.html)
- [Spring AI source — QuestionAnswerAdvisor](https://github.com/spring-projects/spring-ai/blob/main/advisors/spring-ai-vector-store-advisor/src/main/java/org/springframework/ai/chat/client/advisor/vectorstore/QuestionAnswerAdvisor.java)
