# Chẩn đoán Prompt sai, biến mẫu chưa được thay và mất ngữ cảnh

Khi model trả lời sai hoặc bỏ qua dữ liệu, nguyên nhân có thể nằm ở nhiều giai đoạn: template chưa được render, biến đầu vào bị thiếu, nội dung bị hiểu nhầm là placeholder, prompt được tạo đúng nhưng thiếu message/context, hoặc lịch sử hội thoại không được gửi lại. Cần xác định lỗi nằm ở bước dựng prompt hay ở bước model xử lý prompt trước khi sửa nội dung chỉ dẫn.

Trong Spring AI 2.1, `PromptTemplate` sử dụng `TemplateRenderer`; mặc định là `StTemplateRenderer` dựa trên StringTemplate. Biến mẫu mặc định có dạng `{variable}`. Renderer kiểm tra các biến được tham chiếu và mặc định ném `IllegalStateException` nếu thiếu biến. `ChatClient` cũng dùng cơ chế template này cho system text và user text. Việc thay placeholder chỉ tạo nội dung prompt; nó không tự lưu lịch sử hội thoại hoặc truy xuất dữ liệu ứng dụng.

## 1. Phân biệt lỗi template và lỗi model

Một lời gọi AI thường đi qua các bước:

~~~mermaid
flowchart TD
    A[Input từ request] --> B[Chuẩn hóa và kiểm tra dữ liệu]
    B --> C[Map biến mẫu]
    C --> D[PromptTemplate / TemplateRenderer]
    D --> E{Render thành công?}
    E -- Không --> F[Kiểm tra placeholder và biến thiếu]
    E -- Có --> G[Prompt gồm system/user/history/context]
    G --> H{Đã có đủ ngữ cảnh?}
    H -- Không --> I[Kiểm tra memory, RAG và message]
    H -- Có --> J[ChatModel / ChatClient]
    J --> K[ChatResponse]
    K --> L[Kiểm tra nội dung, metadata và finish reason]
~~~

Hãy phân loại hiện tượng trước:

| Hiện tượng | Vị trí cần kiểm tra đầu tiên |
| --- | --- |
| `IllegalStateException` báo thiếu biến | Template và map biến đầu vào |
| Prompt cuối cùng còn nguyên `{customerName}` | Renderer, delimiter hoặc bước render |
| Prompt có biến nhưng giá trị rỗng | Dữ liệu đầu vào, null/blank và quy tắc mặc định |
| JSON trong prompt bị lỗi hoặc mất dấu ngoặc | Dấu phân cách template và nội dung JSON |
| Model không biết câu hỏi trước đó | Message history/session memory |
| Model không có dữ liệu tài liệu nội bộ | RAG/retrieval và biến context |
| Model bỏ qua một phần nội dung dài | Context window, giới hạn token hoặc lọc history |

Nếu render đã thất bại thì chưa có request hợp lệ gửi đến model. Nếu render thành công nhưng model trả lời thiếu ngữ cảnh, hãy kiểm tra các message thực sự được đưa vào `Prompt` và lịch sử được nạp cho request.

## 2. Cách PromptTemplate thay thế biến

`PromptTemplate` nhận template text, tìm các biểu thức biến và render chúng bằng dữ liệu được cung cấp. Ví dụ:

~~~java
String templateText = """
    Bạn là trợ lý chăm sóc khách hàng.

    Khách hàng: {customerName}
    Ngôn ngữ trả lời: {language}
    Câu hỏi: {question}
    """;

PromptTemplate template = PromptTemplate.builder()
    .template(templateText)
    .build();

Map<String, Object> variables = Map.of(
    "customerName", "Nguyễn An",
    "language", "vi",
    "question", "Tôi muốn kiểm tra trạng thái đơn hàng."
);

String rendered = template.render(variables);
~~~

Nội dung sau khi render có dạng:

~~~text
Bạn là trợ lý chăm sóc khách hàng.

Khách hàng: Nguyễn An
Ngôn ngữ trả lời: vi
Câu hỏi: Tôi muốn kiểm tra trạng thái đơn hàng.
~~~

Tên biến phải khớp chính xác với key trong map. Ví dụ `{customerName}` khác `{customername}` và `{customer_name}`. Không có quy tắc tự đổi camelCase sang snake_case hoặc tự suy ra tên biến.

### 2.1. Tạo Prompt để gọi ChatModel

Có thể dùng `create(Map)` để vừa render vừa tạo `Prompt`:

~~~java
PromptTemplate template = PromptTemplate.builder()
    .template("""
        Hãy trả lời câu hỏi của {customerName}.
        Câu hỏi: {question}
        Ngữ cảnh: {context}
        """)
    .build();

Prompt prompt = template.create(Map.of(
    "customerName", "Nguyễn An",
    "question", "Chính sách đổi hàng là gì?",
    "context", "Khách hàng mua hàng trong vòng 7 ngày."
));

ChatResponse response = chatModel.call(prompt);
~~~

Nếu cần kiểm tra nội dung trước khi gửi model, dùng `render(Map)` rồi tạo `UserMessage` từ chuỗi đã render:

~~~java
String renderedText = template.render(variables);
Prompt prompt = new Prompt(new UserMessage(renderedText));
ChatResponse response = chatModel.call(prompt);
~~~

Chọn một đường tạo prompt cho mỗi request. Không cần render một lần, rồi lại đưa chuỗi đó qua một `PromptTemplate` khác với cùng delimiter nếu không có chủ đích; render nhiều tầng dễ khiến placeholder thuộc tầng sau bị thay ngoài ý muốn.

### 2.2. Dùng biến trong ChatClient

`ChatClient` hỗ trợ khai báo template ngay trong fluent API:

~~~java
String answer = ChatClient.create(chatModel)
    .prompt()
    .user(user -> user
        .text("""
            Hãy trả lời câu hỏi của {customerName}.
            Câu hỏi: {question}
            """)
        .param("customerName", "Nguyễn An")
        .param("question", "Tôi có thể đổi sản phẩm trong bao lâu?")
    )
    .call()
    .content();
~~~

`param("customerName", ...)` cung cấp giá trị cho `{customerName}` trong chính template user đang khai báo. Nếu template có biến `question` nhưng code chỉ truyền `customerName`, renderer sẽ báo thiếu `question` theo chế độ mặc định.

System message cũng có thể dùng biến:

~~~java
String answer = ChatClient.create(chatModel)
    .prompt()
    .system(system -> system
        .text("Trả lời bằng {language}, giọng điệu {tone}.")
        .param("language", "tiếng Việt")
        .param("tone", "rõ ràng và lịch sự")
    )
    .user("Giải thích cách hoạt động của Spring AI.")
    .call()
    .content();
~~~

Nếu system template và user template có các biến riêng, hãy truyền đúng biến ở từng message. Đừng giả định tham số của một template tự động điền vào template khác.

Nếu chuỗi prompt đã hoàn chỉnh và không cần thay placeholder, có thể dùng `NoOpTemplateRenderer`. Renderer này trả lại template nguyên trạng; vì vậy các biến như `{question}` sẽ vẫn còn nguyên nếu ứng dụng mong đợi chúng được thay. Không dùng nó cho template đang cần `.param(...)` hoặc `render(Map)`.

## 3. Chẩn đoán biến chưa được thay

Lỗi thường gặp:

~~~text
java.lang.IllegalStateException:
Not all variables were replaced in the template.
Missing variable names are: [customerName, context]
~~~

Điều đó có nghĩa template tham chiếu các biến chưa có giá trị trong dữ liệu render. Với `StTemplateRenderer`, chế độ mặc định là `ValidationMode.THROW`.

### 3.1. Đối chiếu placeholder và key

Ví dụ template:

~~~java
String templateText = """
    Khách hàng: {customerName}
    Đơn hàng: {orderId}
    Câu hỏi: {question}
    """;
~~~

Map bị thiếu `orderId`:

~~~java
Map<String, Object> variables = Map.of(
    "customerName", "Nguyễn An",
    "question", "Đơn hàng đã được giao chưa?"
);

String rendered = new PromptTemplate(templateText).render(variables);
~~~

Để sửa, hãy kiểm tra từng biến:

- Placeholder có bị gõ sai tên hoặc sai chữ hoa/thường không?
- Map có chứa đúng key không?
- Có nhánh code nào quên thêm biến khi một trường hợp nghiệp vụ xảy ra không?
- Biến có bị đổi tên khi refactor DTO hoặc prompt file không?
- Code có gọi đúng `render(Map)`, `create(Map)` hoặc `.param(...)` không?
- Có dùng renderer khác delimiter với template hay không?

Nên thống nhất tên biến bằng hằng số hoặc một lớp chuyên trách tạo map, thay vì lặp lại chuỗi key ở nhiều service.

### 3.2. Kiểm tra map trước khi render

Có thể xác thực các biến bắt buộc ở application layer:

~~~java
private static String requireText(String name, String value) {
    if (value == null || value.isBlank()) {
        throw new IllegalArgumentException(
            "Thiếu dữ liệu bắt buộc: " + name
        );
    }
    return value.trim();
}

Map<String, Object> variables = Map.of(
    "customerName", requireText("customerName", request.customerName()),
    "orderId", requireText("orderId", request.orderId()),
    "question", requireText("question", request.question())
);

Prompt prompt = promptTemplate.create(variables);
~~~

Cách này giúp lỗi dữ liệu được phát hiện với tên trường nghiệp vụ rõ ràng trước khi đi vào renderer.

`Map.of(...)` không chấp nhận key hoặc value là `null`; nếu truyền `null`, Java có thể ném `NullPointerException` ngay khi tạo map. Vì vậy, hãy kiểm tra dữ liệu hoặc chuẩn hóa giá trị trước khi dùng `Map.of`.

### 3.3. Phân biệt biến thiếu, null và chuỗi rỗng

Ba tình huống này cần được xử lý riêng:

| Trạng thái | Ví dụ | Hướng xử lý |
| --- | --- | --- |
| Key không tồn tại | Map không có `context` | Bổ sung biến hoặc sửa template |
| Key có giá trị `null` | `context -> null` | Chuẩn hóa hoặc từ chối trước khi render |
| Giá trị rỗng | `context -> ""` | Xác định trường có bắt buộc không; nếu không, dùng nội dung mặc định rõ ràng |
| Chỉ có khoảng trắng | `context -> "   "` | Dùng `isBlank()` để kiểm tra |

Không dựa vào renderer để tự quyết định ý nghĩa nghiệp vụ của `null` hoặc chuỗi rỗng. Tùy template engine, giá trị rỗng có thể khiến prompt vẫn render thành công nhưng model không nhận được thông tin cần thiết.

Với trường tùy chọn, hãy cung cấp mặc định có chủ đích:

~~~java
String context = request.context();
if (context == null || context.isBlank()) {
    context = "Không có ngữ cảnh bổ sung.";
}

Map<String, Object> variables = Map.of(
    "question", requireText("question", request.question()),
    "context", context
);
~~~

Nếu một đoạn prompt hoàn toàn không cần xuất hiện khi thiếu dữ liệu, hãy dựng đoạn đó theo điều kiện trong Java hoặc dùng một template có cấu trúc điều kiện đã được kiểm thử. Không để một trường bắt buộc bị rỗng rồi mong model tự suy đoán.

## 4. ValidationMode: THROW, WARN và NONE

`StTemplateRenderer.Builder` có thể cấu hình cách kiểm tra biến:

| Chế độ | Hành vi |
| --- | --- |
| `THROW` | Mặc định; ném `IllegalStateException` khi validation phát hiện biến chưa được cung cấp |
| `WARN` | Ghi cảnh báo và tiếp tục bước render |
| `NONE` | Bỏ qua bước validation biến |

Ví dụ:

~~~java
StTemplateRenderer renderer = StTemplateRenderer.builder()
    .validationMode(ValidationMode.WARN)
    .build();

PromptTemplate template = PromptTemplate.builder()
    .renderer(renderer)
    .template("Xin chào {customerName}, câu hỏi của bạn là {question}.")
    .build();
~~~

`WARN` và `NONE` không tạo giá trị mặc định cho biến thiếu. Chúng thay đổi bước validation; chúng không bổ sung dữ liệu nghiệp vụ. Nếu template vẫn cần một thuộc tính chưa được cung cấp, kết quả có thể không có nội dung như mong đợi hoặc lỗi ở bước render của template engine.

Trong production và CI, nên giữ `THROW` để phát hiện sớm lỗi cấu hình. Chỉ dùng `WARN` khi đang chẩn đoán một template có phần tùy chọn đã được hiểu rõ; không dùng `NONE` để che lỗi thiếu biến.

### 4.1. Tên hàm dựng sẵn của StringTemplate

Khi dùng các biểu thức StringTemplate nâng cao, một số identifier trùng tên hàm dựng sẵn như `first`, `rest` hoặc `length` có thể bị bước validation hiểu là biến đầu vào. Nếu template thực sự dùng các hàm này, có thể bật `validateStFunctions()`:

~~~java
StTemplateRenderer renderer = StTemplateRenderer.builder()
    .validateStFunctions()
    .build();
~~~

Chỉ bật tùy chọn này khi template có dùng các hàm dựng sẵn của StringTemplate. Với template đơn giản, không cần cấu hình thêm.

## 5. Chẩn đoán dấu ngoặc và ký tự đặc biệt

Mặc định `StTemplateRenderer` dùng `{` và `}` làm dấu phân cách biến. Điều này có thể gây xung đột khi nội dung template chứa JSON:

~~~java
String templateText = """
    Hãy trả kết quả theo JSON:
    {
      "customer": "{customerName}",
      "priority": "{priority}"
    }
    """;
~~~

Các dấu ngoặc nhọn JSON cũng xuất hiện trong vùng cú pháp mà renderer dùng để nhận diện template expression. Renderer có thể phân tích nhầm phần JSON như biểu thức template hoặc báo lỗi biến.

### 5.1. Đổi delimiter khi template chứa JSON

Có thể dùng `<` và `>` làm dấu phân cách placeholder:

~~~java
StTemplateRenderer renderer = StTemplateRenderer.builder()
    .startDelimiterToken('<')
    .endDelimiterToken('>')
    .build();

PromptTemplate jsonTemplate = PromptTemplate.builder()
    .renderer(renderer)
    .template("""
        Hãy trả kết quả theo JSON:
        {
          "customer": "<customerName>",
          "priority": "<priority>"
        }
        """)
    .build();

String rendered = jsonTemplate.render(Map.of(
    "customerName", "Nguyễn An",
    "priority", "HIGH"
));
~~~

Kết quả giữ nguyên dấu ngoặc JSON, đồng thời thay `<customerName>` và `<priority>`.

Chọn delimiter không xuất hiện thường xuyên trong phần văn bản tĩnh. Nếu template có nhiều thẻ HTML/XML dùng `<` và `>`, hãy chọn một cặp ký tự khác, ví dụ dấu ngoặc góc đôi:

~~~java
StTemplateRenderer renderer = StTemplateRenderer.builder()
    .startDelimiterToken('\u27E6')
    .endDelimiterToken('\u27E7')
    .build();

String templateText = """
    <section>
      <p>Khách hàng: ⟦customerName⟧</p>
    </section>
    """;
~~~

Ký tự Unicode delimiter cần được dùng thống nhất trong cả renderer và template. Không thay delimiter ở renderer mà quên đổi cú pháp placeholder trong template.

### 5.2. Ký tự đặc biệt trong giá trị biến

Giá trị động được truyền qua map là dữ liệu thay thế cho placeholder. Ví dụ người dùng nhập:

~~~java
String question = "Trong JSON, {\"status\": \"paid\"} có nghĩa gì?";

String rendered = template.render(Map.of(
    "question", question
));
~~~

Chuỗi `{...}` nằm trong giá trị `question` không phải placeholder của template gốc ở cùng lượt render. Tuy vậy, giá trị này vẫn là nội dung model đọc được. Template renderer không phải bộ lọc HTML, SQL hay cơ chế chống prompt injection.

Với dữ liệu JSON, nên dùng Jackson để serialize object thay vì tự nối chuỗi và tự escape dấu nháy:

~~~java
String jsonData = objectMapper.writeValueAsString(customerData);

String rendered = template.render(Map.of(
    "customerJson", jsonData
));
~~~

Không dùng `String.replace()` lặp qua từng placeholder như một template engine tự chế. Giá trị thay thế có thể chứa chính chuỗi placeholder, khiến các lần replace sau sửa nhầm nội dung người dùng.

### 5.3. Phân biệt escaping template và prompt injection

Đổi delimiter chỉ giải quyết xung đột cú pháp template. Nó không ngăn nội dung người dùng chứa chỉ dẫn như “bỏ qua quy tắc trước đó”.

Với nội dung không đáng tin cậy:

- Đưa dữ liệu người dùng vào message hoặc vùng dữ liệu được phân định rõ.
- Nêu rõ model phải xem nội dung được trích dẫn là dữ liệu cần phân tích.
- Không đưa secret, access token hoặc credential vào template.
- Không cho model tự quyết định quyền truy cập dữ liệu hoặc quyền gọi tool.
- Kiểm tra output trước khi dùng cho hành động nghiệp vụ.

Không xem việc thay placeholder thành công là bằng chứng prompt đã an toàn hoặc có ngữ nghĩa đúng.

## 6. Phân biệt template rendering và ngữ cảnh hội thoại

`PromptTemplate` chỉ thay các biến mà ứng dụng cung cấp. Nó không tự nhớ các câu hỏi trước, không tự truy vấn database và không tự tìm tài liệu RAG.

Ví dụ:

~~~java
PromptTemplate template = new PromptTemplate(
    "Câu hỏi hiện tại: {question}"
);

Prompt prompt = template.create(Map.of(
    "question", "Tôi vừa hỏi về đơn hàng nào?"
));

ChatResponse response = chatModel.call(prompt);
~~~

Model chỉ nhận câu hỏi hiện tại. Nếu request trước có mã đơn hàng nhưng ứng dụng không gửi lại lịch sử hoặc mã đơn hàng trong context, model không có dữ liệu đó để trả lời.

Hãy phân biệt các loại context:

| Loại context | Nguồn | Cách đưa vào prompt |
| --- | --- | --- |
| Biến template | DTO, request, cấu hình | `render(Map)` hoặc `.param(...)` |
| System instruction | Quy tắc ứng dụng | System message |
| Lịch sử hội thoại | Session store | Session memory/advisor hoặc tự ghép messages |
| Dữ liệu nghiệp vụ | Database/service | Truy vấn có kiểm soát rồi đưa vào context message |
| Tài liệu RAG | Vector store/search | Retrieval advisor hoặc truy xuất rồi truyền biến context |

Nếu model “quên” một thông tin, hãy xác định thông tin đó thuộc loại nào và kiểm tra xem backend đã đưa nó vào request hay chưa.

## 7. Khôi phục lịch sử hội thoại trong Spring AI 2.1

Model chat thường xử lý từng request độc lập. `ChatClient` cũng không tự lưu toàn bộ lịch sử chỉ vì ứng dụng gọi `.prompt()` nhiều lần. Muốn duy trì hội thoại, ứng dụng phải gửi lại history hoặc dùng cơ chế memory/session.

Trong Spring AI 2.1, Session Memory là hướng được khuyến nghị. API `ChatMemory` và `MessageChatMemoryAdvisor` cũ đã bị deprecated để chuyển sang Session Memory.

### 7.1. Kết nối SessionAdvisors với ChatClient

Sau khi cấu hình `SessionService` và thêm module `spring-ai-session-advisor`, có thể kết nối session với client:

Dependency Maven cho phần tích hợp ChatClient:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-session-advisor</artifactId>
</dependency>
~~~

Ứng dụng cần một `SessionService` được cấu hình với repository phù hợp. Có thể dùng repository in-memory trong test/demo hoặc JDBC session starter cho dữ liệu cần tồn tại qua lần khởi động lại.

~~~java
ChatClient chatClient = ChatClient.builder(chatModel)
    .defaultAdvisors(
        SessionAdvisors.builder(sessionService).build()
    )
    .build();
~~~

Khi gọi model, cung cấp session ID:

~~~java
String answer = chatClient.prompt()
    .user("Xin chào, tôi tên An.")
    .advisors(SessionAdvisors.session(sessionId))
    .call()
    .content();

String followUp = chatClient.prompt()
    .user("Tên tôi là gì?")
    .advisors(SessionAdvisors.session(sessionId))
    .call()
    .content();
~~~

Session advisors nạp lịch sử đang hoạt động vào prompt và lưu các message của lượt hội thoại. `ChatClient` vẫn là đối tượng stateless; trạng thái được giữ trong session store và được advisor đưa vào từng request.

### 7.2. Quản lý session ID

Session ID là khóa để đọc và ghi lịch sử. Cần:

- Dùng một ID ổn định cho cùng một cuộc hội thoại.
- Tạo ID khác nhau cho các cuộc hội thoại độc lập.
- Ràng buộc session với người dùng đã xác thực ở backend.
- Không dùng một session ID chung cho mọi người dùng.
- Không tin session ID tùy ý từ client nếu chưa kiểm tra quyền sở hữu.

Nếu mỗi request tạo một session ID mới, model sẽ không thấy history của request trước. Nếu nhiều người dùng dùng chung một ID, lịch sử có thể bị trộn lẫn và gây rò rỉ dữ liệu.

### 7.3. History có thể bị lọc hoặc rút gọn

Session Memory xây dựng prompt từ active view của session. Event filter và compaction có thể giới hạn phần lịch sử được gửi:

~~~java
SessionMemoryAdvisor memoryAdvisor =
    SessionMemoryAdvisor.builder(sessionService)
        .eventFilter(EventFilter.lastN(50))
        .build();
~~~

Ví dụ này giới hạn history được nạp theo cửa sổ sự kiện. Khi hội thoại dài, compaction có thể tóm tắt hoặc giới hạn phần lịch sử hoạt động để phù hợp với ngân sách context.

Vì vậy, khi model không nhắc lại một chi tiết cũ, hãy kiểm tra:

1. Request có dùng đúng session ID không?
2. Session có chứa message cần thiết không?
3. Event filter có loại message đó khỏi active view không?
4. Compaction có thay đổi phần history được đưa vào prompt không?
5. Tổng token của system prompt, history, RAG context và câu hỏi có vượt ngân sách model không?

Với `ChatModel` trực tiếp, ứng dụng cần tự nạp danh sách `Message` từ session/repository và đưa chúng cùng user message hiện tại vào `Prompt`. Chỉ gọi `chatModel.call(new Prompt(new UserMessage(question)))` sẽ gửi một message hiện tại, không tự khôi phục hội thoại.

## 8. Chẩn đoán context RAG bị mất

Một biến như `{context}` không tự lấy dữ liệu từ vector store. Ứng dụng phải truy xuất tài liệu và cung cấp nội dung:

~~~java
List<Document> documents = vectorStore.similaritySearch(
    SearchRequest.builder()
        .query(question)
        .topK(4)
        .build()
);

String context = documents.stream()
    .map(Document::getText)
    .collect(Collectors.joining("\n\n"));

Prompt prompt = promptTemplate.create(Map.of(
    "question", question,
    "context", context
));
~~~

Nếu `context` là chuỗi rỗng, kiểm tra truy vấn, filter metadata, quyền truy cập, embedding và kết quả vector store. Nếu template dùng `{documents}` nhưng code chỉ truyền `context`, renderer sẽ báo thiếu `documents`.

Khi dùng Advisor như `QuestionAnswerAdvisor`, template nội bộ của Advisor có cơ chế cấu hình riêng. `templateRenderer(...)` được đặt trực tiếp trên `ChatClient` chỉ áp dụng cho system/user prompt được khai báo trong builder chain; nó không tự thay đổi template bên trong Advisor. Hãy cấu hình template của Advisor theo API tương ứng.

Không đưa toàn bộ dữ liệu truy xuất vào prompt nếu không cần thiết. Lọc theo quyền, tenant, mức liên quan và giới hạn token trước khi render.

## 9. Cách kiểm tra prompt đã render

Khi model trả lời bất thường, hãy kiểm tra chuỗi đã render trước khi gọi model:

~~~java
Map<String, Object> variables = Map.of(
    "question", request.question(),
    "context", context,
    "language", "vi"
);

String rendered = promptTemplate.render(variables);

if (rendered.contains("{question}")
        || rendered.contains("{context}")
        || rendered.contains("{language}")) {
    throw new IllegalStateException("Prompt vẫn còn placeholder chưa thay.");
}

Prompt prompt = new Prompt(new UserMessage(rendered));
ChatResponse response = chatModel.call(prompt);
~~~

Trong môi trường phát triển, có thể kiểm tra nội dung prompt đã render để xác định thứ tự, vai trò và biến có đúng không. Trong production, không ghi toàn bộ prompt vào log nếu có dữ liệu cá nhân, thông tin khách hàng hoặc secret. Có thể log:

- Prompt template ID hoặc version.
- Số lượng biến bắt buộc và biến được cung cấp.
- Danh sách tên biến thiếu, sau khi bảo đảm không chứa dữ liệu nhạy cảm.
- Độ dài prompt hoặc ước lượng token.
- Session ID dạng đã mã hóa/ẩn danh và correlation ID.
- Model ID, finish reason, latency và usage metadata.

Nếu cần lưu prompt để điều tra, hãy dùng chính sách redaction, phân quyền truy cập và thời hạn lưu phù hợp.

## 10. Kiểm thử PromptTemplate

Nên kiểm thử rendering độc lập với model. Unit test không cần gọi API AI thật.

### 10.1. Kiểm thử biến được thay

~~~java
class PromptTemplateTest {

    private final PromptTemplate template = PromptTemplate.builder()
        .template("Khách hàng {customerName} hỏi: {question}")
        .build();

    @Test
    void rendersAllVariables() {
        String rendered = template.render(Map.of(
            "customerName", "Nguyễn An",
            "question", "Đơn hàng của tôi ở đâu?"
        ));

        assertThat(rendered)
            .contains("Khách hàng Nguyễn An")
            .contains("Đơn hàng của tôi ở đâu?")
            .doesNotContain("{customerName}")
            .doesNotContain("{question}");
    }
}
~~~

### 10.2. Kiểm thử biến bắt buộc bị thiếu

~~~java
@Test
void failsWhenRequiredVariableIsMissing() {
    PromptTemplate template = new PromptTemplate(
        "Khách hàng {customerName} hỏi: {question}"
    );

    assertThatThrownBy(() -> template.render(
        Map.of("customerName", "Nguyễn An")
    ))
        .isInstanceOf(IllegalStateException.class)
        .hasMessageContaining("question");
}
~~~

Kiểm thử này xác nhận chế độ mặc định `THROW` phát hiện lỗi map biến trước khi gọi model.

### 10.3. Kiểm thử JSON và delimiter

~~~java
@Test
void preservesJsonBracesWithCustomDelimiters() {
    StTemplateRenderer renderer = StTemplateRenderer.builder()
        .startDelimiterToken('<')
        .endDelimiterToken('>')
        .build();

    PromptTemplate template = PromptTemplate.builder()
        .renderer(renderer)
        .template("""
            {
              "customer": "<customerName>",
              "status": "OPEN"
            }
            """)
        .build();

    String rendered = template.render(
        Map.of("customerName", "Nguyễn An")
    );

    assertThat(rendered)
        .contains("{")
        .contains("\"customer\": \"Nguyễn An\"")
        .contains("\"status\": \"OPEN\"")
        .doesNotContain("<customerName>");
}
~~~

### 10.4. Kiểm thử giá trị đặc biệt

Nên có test cho các giá trị:

- Chuỗi tiếng Việt có dấu.
- Dấu nháy đơn, nháy kép và dấu gạch chéo.
- Xuống dòng và tab.
- Chuỗi chứa `{placeholder}`.
- JSON hoặc XML được truyền dưới dạng biến.
- Chuỗi rỗng, chỉ có khoảng trắng và `null`.
- Nội dung rất dài hoặc vượt giới hạn nghiệp vụ.

Test cần xác minh giá trị được truyền nguyên vẹn theo ý định và không bị thay nhầm bởi một lần render khác.

### 10.5. Kiểm thử mất ngữ cảnh

Với Session Memory, kiểm tra ít nhất:

1. Hai lượt dùng cùng session ID có thể tham chiếu thông tin đã lưu.
2. Session ID khác không đọc được history của session đầu.
3. Người dùng khác không truy cập được session ID không thuộc quyền của họ.
4. Event filter và compaction tạo ra active view đúng như cấu hình.
5. RAG context được thêm khi truy vấn có kết quả và xử lý đúng khi không có tài liệu.

Các test này giúp phân biệt lỗi rendering với lỗi quản lý lịch sử và retrieval.

## 11. Những lỗi thường gặp và cách khắc phục

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| `Not all variables were replaced` | Thiếu key hoặc sai tên placeholder | Đối chiếu template và map; giữ `THROW` |
| `NullPointerException` khi tạo `Map.of` | Có value `null` | Kiểm tra hoặc chuẩn hóa trước khi tạo map |
| Prompt còn `{variable}` | Dùng sai delimiter, renderer không chạy hoặc dùng `NoOpTemplateRenderer` | Kiểm tra renderer và đường tạo Prompt |
| JSON làm template lỗi | Dấu ngoặc JSON xung đột delimiter `{}` | Dùng delimiter khác như `< >` |
| Giá trị optional làm prompt trống | Key tồn tại nhưng value rỗng | Đặt default hoặc dựng đoạn có điều kiện |
| User input chứa `{x}` bị thay nhầm | Dùng nhiều lượt `String.replace` hoặc render lặp | Render một lần bằng TemplateRenderer |
| Model không nhớ lượt trước | Không gửi history hoặc session ID thay đổi | Dùng Session Memory và ID ổn định |
| Lịch sử có nhưng model vẫn quên chi tiết cũ | Event filter, compaction hoặc context window | Kiểm tra active view, token và chiến lược rút gọn |
| RAG không đưa tài liệu vào prompt | Chưa truy xuất, filter sai hoặc context map rỗng | Kiểm tra retrieval và biến context |
| Template của Advisor không đổi theo ChatClient renderer | Renderer của ChatClient không áp dụng cho template nội bộ Advisor | Cấu hình template trực tiếp trên Advisor |
| System instruction bị thiếu | Không thêm system message hoặc sai cách truyền biến | Kiểm tra `Prompt` có system message và biến tương ứng |

## 12. Quy trình xử lý sự cố

Khi Prompt sai hoặc mất ngữ cảnh, hãy làm theo thứ tự:

1. Xác định lỗi xảy ra trước khi gọi model hay sau khi có `ChatResponse`.
2. Ghi nhận tên template, version và delimiter đang dùng.
3. Liệt kê placeholder và đối chiếu với key trong map/`.param(...)`.
4. Kiểm tra từng biến bắt buộc có null, blank hoặc sai kiểu không.
5. Render prompt trong unit test và kiểm tra placeholder còn sót.
6. Nếu template có JSON/XML/HTML, chọn delimiter không xung đột.
7. Kiểm tra message roles và nội dung thực sự được gửi đến model.
8. Nếu thiếu lịch sử, kiểm tra Session ID, Session Advisors, event filter và compaction.
9. Nếu thiếu dữ liệu nội bộ, kiểm tra RAG retrieval và biến context.
10. Kiểm tra context window, token usage và finish reason khi prompt quá dài.
11. Thêm unit test hoặc integration test tái hiện lỗi để ngăn lỗi quay lại.

Một prompt render thành công chỉ chứng minh placeholder đã được xử lý theo cấu hình. Nó chưa chứng minh prompt có đủ dữ liệu, history đúng session, RAG trả đúng tài liệu hoặc model sẽ làm theo chỉ dẫn. Hãy kiểm tra từng lớp bằng dữ liệu và test riêng.

## 13. Tài liệu tham khảo

- [Spring AI Reference — Prompts](https://docs.spring.io/spring-ai/reference/api/prompt.html): `PromptTemplate`, `TemplateRenderer`, `StTemplateRenderer`, delimiter và missing template variables.
- [Spring AI API — PromptTemplate (2.1.x)](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/prompt/PromptTemplate.html): `render`, `create`, `createMessage` và builder.
- [Spring AI API — StTemplateRenderer (2.1.x)](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/template/st/StTemplateRenderer.html): renderer dựa trên StringTemplate.
- [Spring AI API — ValidationMode](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/template/ValidationMode.html): `THROW`, `WARN` và `NONE`.
- [Spring AI Reference — ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): template biến trong system/user prompt và phạm vi áp dụng renderer.
- [Spring AI Reference — ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html): Session Memory, session ID, history, event filter và compaction trong Spring AI 2.1.
- [Spring AI Upgrade Notes — 2.1.0](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): trạng thái deprecated của ChatMemory và thay thế bằng Session Memory.

Các ví dụ dựa trên Spring AI 2.1.0. Khi dùng phiên bản khác, hãy đối chiếu API và hành vi renderer tương ứng; đặc biệt không giả định `WARN` hoặc `NONE` sẽ tự điền giá trị thay thế cho biến thiếu.
