# Mẫu thông điệp hệ thống và thông điệp người dùng

Trong một ứng dụng Spring AI, prompt thường được tạo từ nhiều message có vai trò khác nhau. System message định hướng cách trợ lý làm việc trong lần suy luận; user message mang yêu cầu và dữ liệu của lượt hiện tại. Khi nội dung thay đổi theo người dùng, ngôn ngữ, loại tác vụ hoặc dữ liệu truy xuất, việc viết lại chuỗi prompt thủ công dễ gây trùng lặp và khó kiểm thử.

`PromptTemplate` và API fluent của `ChatClient` giúp tách phần mẫu ổn định khỏi các tham số thay đổi theo request. Bài học này tập trung vào cách thiết kế hai loại template: system template và user template; cách render chúng thành message trong Spring AI; và cách kiểm soát dữ liệu, bảo mật, độ dài cùng chất lượng đầu ra.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt mục đích của system message và user message.
- Thiết kế system template chứa vai trò, nguyên tắc và yêu cầu đầu ra ổn định.
- Thiết kế user template chứa tác vụ, câu hỏi và dữ liệu của từng request.
- Điền tham số bằng `PromptTemplate` hoặc `ChatClient` mà vẫn giữ đúng message role.
- Kiểm tra dữ liệu trước khi render template và giới hạn kích thước prompt.
- Xử lý nội dung không đáng tin cậy, prompt injection và dữ liệu nhạy cảm.
- Kiểm thử template và quản lý phiên bản prompt trong ứng dụng Spring Boot.

## 1. System message và user message có vai trò khác nhau

### System message: định hướng hành vi của trợ lý

System message chứa các chỉ dẫn nền do ứng dụng kiểm soát. Nó mô tả trợ lý cần làm việc theo nguyên tắc nào, cách xử lý khi thiếu dữ kiện và hình thức câu trả lời mong muốn.

Ví dụ, với chức năng hỏi đáp tài liệu, system message có thể quy định:

- Vai trò: trợ lý hỗ trợ tra cứu tài liệu.
- Ngôn ngữ mặc định hoặc ngôn ngữ đầu ra theo cấu hình.
- Chỉ sử dụng dữ kiện có trong ngữ cảnh được cung cấp.
- Nêu rõ khi tài liệu không có thông tin cần thiết.
- Không tự tạo nguồn trích dẫn hoặc khẳng định chưa được hỗ trợ.
- Trả kết quả theo cấu trúc mà ứng dụng yêu cầu.

System message thường ổn định giữa nhiều request. Một số giá trị có thể được tham số hóa, chẳng hạn ngôn ngữ, tên sản phẩm hoặc phiên bản schema đầu ra, nhưng các giá trị này nên đến từ cấu hình hoặc policy đã được backend xác thực.

### User message: yêu cầu và dữ liệu của lượt hiện tại

User message chứa việc người dùng muốn thực hiện và dữ liệu liên quan đến yêu cầu đó. Nội dung có thể gồm câu hỏi, văn bản, thông tin biểu mẫu hoặc các đoạn tài liệu đã được ứng dụng truy xuất.

Ví dụ:

- “Tóm tắt tài liệu này trong năm ý.”
- “Giải thích điều khoản về thời hạn thanh toán.”
- “Phân loại yêu cầu hỗ trợ sau đây.”
- Các đoạn ngữ cảnh RAG được chọn cho câu hỏi hiện tại.

User message thường thay đổi theo từng request. Dữ liệu người dùng hoặc tài liệu truy xuất phải được coi là nội dung không đáng tin cậy, kể cả khi nó được đưa vào một template do ứng dụng quản lý.

### Bảng phân biệt

| Tiêu chí | System message | User message |
|---|---|---|
| Mục đích | Định hướng cách trợ lý xử lý tác vụ | Nêu yêu cầu và cung cấp dữ liệu của lượt hiện tại |
| Nguồn chính | Chính sách ứng dụng, cấu hình đã xác thực | Người dùng, dữ liệu nghiệp vụ, kết quả truy xuất |
| Mức độ thay đổi | Thường ổn định, thay đổi có kiểm soát | Thường thay đổi theo request |
| Ví dụ | “Không suy đoán khi thiếu dữ kiện.” | “Tóm tắt nội dung sau.” |
| Kiểm soát | Review và version cùng ứng dụng | Xác thực, giới hạn và lọc trước khi chèn |

Role giúp model phân biệt loại message, nhưng không phải cơ chế phân quyền. Backend vẫn phải kiểm tra quyền truy cập tài liệu, dữ liệu và hành động trước khi tạo prompt hoặc sử dụng kết quả.

## 2. Vì sao nên tách hai template?

Nếu đặt toàn bộ nội dung vào một chuỗi lớn, các chỉ dẫn ổn định và dữ liệu thay đổi dễ bị trộn lẫn. Khi sửa một câu hỏi mẫu, nhà phát triển có thể vô tình thay đổi chính sách của trợ lý. Khi thay đổi chính sách, rất khó xác định những phần nào ảnh hưởng đến mọi request.

Tách template giúp:

- Review system policy độc lập với cấu trúc dữ liệu người dùng.
- Tái sử dụng cùng system template cho nhiều loại user request có cùng mục đích.
- Kiểm thử tham số và nội dung từng role riêng biệt.
- Giới hạn dữ liệu động mà không làm thay đổi chỉ dẫn nền.
- Ghi nhận phiên bản template để phân tích kết quả khi triển khai.
- Dễ thay đổi cách trình bày user message mà không cần sửa toàn bộ policy.

Một cấu trúc đơn giản có thể như sau:

```mermaid
flowchart TD
    CFG[Policy và cấu hình đã xác thực] --> ST[System template]
    REQ[Request đã kiểm tra] --> UT[User template]
    CTX[Ngữ cảnh đã truy xuất và lọc] --> UT
    ST --> SM[SystemMessage]
    UT --> UM[UserMessage]
    SM --> P[Prompt]
    UM --> P
    OPT[ChatOptions] --> P
    P --> M[ChatModel qua ChatClient]
    M --> R[ChatResponse]
```

System template và user template được render riêng, sau đó đưa vào một lần gọi model theo đúng thứ tự message. `ChatOptions` là phần cấu hình request riêng, không phải nội dung văn bản của hai template.

## 3. Thiết kế system template

Một system template tốt nên ngắn gọn, cụ thể và có thứ tự ưu tiên rõ ràng. Có thể dùng các phần sau:

1. **Vai trò**: trợ lý đang hỗ trợ loại tác vụ nào?
2. **Mục tiêu**: kết quả cần giải quyết vấn đề gì?
3. **Nguyên tắc**: nguồn nào được phép sử dụng, khi nào phải nói không đủ dữ kiện?
4. **Định dạng**: văn xuôi, danh sách, JSON hoặc cấu trúc khác?
5. **Giới hạn**: độ dài, ngôn ngữ, những hành động không được tự thực hiện?

Ví dụ system template cho hỏi đáp tài liệu:

```java
private static final String SYSTEM_TEMPLATE = """
    Bạn là trợ lý hỏi đáp tài liệu của {productName}.

    Hãy trả lời bằng {language}.
    Chỉ sử dụng thông tin có trong ngữ cảnh được cung cấp.
    Nếu ngữ cảnh không đủ để kết luận, hãy nói rõ phần thông tin còn thiếu.
    Không tự tạo nguồn trích dẫn, số liệu hoặc sự kiện.
    Trình bày câu trả lời ngắn gọn, có cấu trúc dễ đọc.
    Phiên bản quy tắc đầu ra: {policyVersion}.
    """;
```

Trong ví dụ này, `productName`, `language` và `policyVersion` là các tham số do ứng dụng cung cấp. Không lấy chúng trực tiếp từ một trường request công khai nếu chúng có thể làm thay đổi chính sách hoặc định tuyến dữ liệu. Hãy ánh xạ từ cấu hình, tenant đã xác thực hoặc loại tác vụ được backend cho phép.

### Tránh system template quá dài

Không nên biến system template thành nơi chứa toàn bộ tài liệu hướng dẫn, dữ liệu nghiệp vụ và lịch sử hội thoại. System message dài làm tăng token đầu vào và khiến các chỉ dẫn quan trọng khó nổi bật.

Hãy giữ system template cho những quy tắc ổn định của tác vụ. Dữ liệu riêng của request nên nằm trong user message hoặc được đưa vào qua một cấu trúc phù hợp. Nếu có nhiều tác vụ khác nhau, cân nhắc các system template chuyên biệt thay vì một template tổng hợp nhiều nhánh điều kiện phức tạp.

### System template không thay thế kiểm soát nghiệp vụ

Chỉ dẫn như “không cho người dùng xem tài liệu riêng tư” không thay thế việc kiểm tra quyền trong backend. Ứng dụng phải xác thực người dùng và chỉ truy xuất tài liệu mà người đó được phép xem trước khi tạo user message. Prompt định hướng cách model trả lời; code của hệ thống thực thi quyền và quy tắc nghiệp vụ.

## 4. Thiết kế user template

User template thường có ba phần:

- **Tác vụ**: yêu cầu model làm gì trong lượt hiện tại.
- **Dữ liệu đầu vào**: câu hỏi, nội dung biểu mẫu hoặc văn bản người dùng.
- **Ngữ cảnh tham khảo**: các đoạn tài liệu, kết quả truy xuất hoặc dữ liệu đã được backend chọn.

Ví dụ:

```java
private static final String USER_TEMPLATE = """
    Yêu cầu của người dùng:
    {question}

    Ngữ cảnh tham khảo:
    <CONTEXT>
    {context}
    </CONTEXT>

    Hãy trả lời dựa trên ngữ cảnh ở trên.
    Nếu không có thông tin liên quan, hãy nêu rõ điều đó.
    """;
```

Việc đặt ranh giới giữa câu hỏi và ngữ cảnh giúp request dễ đọc và dễ kiểm thử. Tuy nhiên, delimiter chỉ giúp biểu diễn cấu trúc; nó không đảm bảo model sẽ luôn bỏ qua chỉ dẫn độc hại nằm trong tài liệu.

### Không đưa dữ liệu thừa vào user template

Trước khi render, hãy chọn những dữ liệu cần thiết cho tác vụ. Ví dụ, với câu hỏi về thời hạn thanh toán, chỉ cần các đoạn liên quan tới thời hạn và điều kiện thanh toán; không cần đưa toàn bộ hồ sơ khách hàng vào prompt.

Ứng dụng nên kiểm tra:

- Câu hỏi không rỗng và có độ dài hợp lý.
- Dữ liệu ngữ cảnh đến từ nguồn mà người dùng được phép truy cập.
- Các đoạn trùng lặp hoặc không liên quan đã được loại bỏ.
- Dữ liệu cá nhân hoặc bí mật không cần thiết đã được che hoặc loại bỏ.
- Độ dài tổng thể vẫn nằm trong ngân sách token của model.

## 5. Dùng `ChatClient` để tạo hai message từ template

API fluent của `ChatClient` cho phép khai báo riêng system và user template bằng các callback tương ứng. Đây là cách ngắn gọn để giữ đúng role và điền tham số.

```java
@Service
public class DocumentAnswerService {
    private static final String SYSTEM_TEMPLATE = """
        Bạn là trợ lý hỏi đáp tài liệu.
        Trả lời bằng {language}.
        Chỉ sử dụng dữ kiện trong ngữ cảnh được cung cấp.
        Nếu không đủ dữ kiện, hãy nói rõ.
        """;

    private static final String USER_TEMPLATE = """
        Câu hỏi:
        {question}

        Ngữ cảnh:
        <CONTEXT>
        {context}
        </CONTEXT>
        """;

    private final ChatClient chatClient;

    public DocumentAnswerService(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    public String answer(
            String language,
            String question,
            String selectedContext) {

        return chatClient.prompt()
            .system(system -> system.text(SYSTEM_TEMPLATE)
                .param("language", language))
            .user(user -> user.text(USER_TEMPLATE)
                .param("question", question)
                .param("context", selectedContext))
            .call()
            .content();
    }
}
```

Ví dụ minh họa API `system(...)`, `user(...)`, `text(...)` và `param(...)` của `ChatClient`. Cần kiểm tra chữ ký API của phiên bản Spring AI đang dùng. Trong ứng dụng thực tế, `language`, `question` và `selectedContext` phải được xác thực trước khi gọi phương thức; phần truy xuất context phải kiểm tra quyền ở backend.

Khi cần đặt options cho lần gọi, có thể bổ sung `.options(...)` trước `.call()`:

```java
.options(ChatOptions.builder()
    .temperature(0.2)
    .maxTokens(700)
    .build())
```

Giới hạn và option cụ thể phụ thuộc provider/model. Không giả định cùng một giá trị có ý nghĩa giống nhau trên mọi model.

## 6. Dùng `PromptTemplate` để render message riêng

Khi muốn tạo message trước khi gửi qua `ChatModel`, có thể dùng `PromptTemplate` để render văn bản cho từng role.

```java
Map<String, Object> systemParams = Map.of(
    "language", "Tiếng Việt",
    "productName", "Cổng tri thức",
    "policyVersion", "2"
);

Map<String, Object> userParams = Map.of(
    "question", validatedQuestion,
    "context", selectedContext
);

String systemText = new PromptTemplate(SYSTEM_TEMPLATE)
    .render(systemParams);
String userText = new PromptTemplate(USER_TEMPLATE)
    .render(userParams);

Prompt prompt = new Prompt(List.of(
    new SystemMessage(systemText),
    new UserMessage(userText)
));

ChatResponse response = chatModel.call(prompt);
```

Trong ví dụ, mỗi template được render bằng một map tham số riêng rồi chuyển thành message có role tương ứng. Cách này hữu ích khi cần kiểm tra hoặc lưu dấu nội dung đã render trước khi gọi model. Không ghi toàn bộ nội dung nếu nó chứa dữ liệu nhạy cảm; có thể ghi phiên bản template, kích thước và mã request thay thế.

Nếu chỉ cần gửi request, `ChatClient` thường giúp code gọn hơn. Nếu cần kiểm thử đầu ra render, xây dựng `Prompt` thủ công hoặc cần xử lý message ở nhiều bước, `PromptTemplate` kết hợp `SystemMessage` và `UserMessage` giúp kiểm soát rõ ràng.

## 7. Quy tắc đặt tham số trong template

### Dùng tên tham số có ý nghĩa

Ưu tiên `{question}`, `{language}`, `{context}` hoặc `{documentTitle}` thay cho `{x}`, `{a}`. Tên rõ ràng giúp người đọc nhận ra dữ liệu đến từ đâu và giảm nguy cơ truyền nhầm tham số.

### Không dùng cùng một biến cho nhiều mục đích

Ví dụ, không nên dùng `{content}` cho cả câu hỏi người dùng và tài liệu RAG. Tách thành `{question}` và `{context}` giúp phân biệt nguồn dữ liệu, dễ đặt giới hạn riêng và kiểm thử chính xác hơn.

### Kiểm tra tham số bắt buộc

`Map.of(...)` không chấp nhận giá trị null. Dù dùng map hay cơ chế param của `ChatClient`, hãy xác định rõ hành vi khi tham số thiếu hoặc rỗng. Ứng dụng có thể từ chối request, dùng giá trị mặc định đã định nghĩa hoặc bỏ một phần tùy chọn; không để placeholder chưa được giải quyết đi vào prompt ngoài ý muốn.

### Chuẩn hóa dữ liệu

Chuẩn hóa định dạng ngày, số, mã định danh, ngôn ngữ và kiểu dữ liệu trước khi render. Nếu dữ liệu chứa newline hoặc delimiter, cân nhắc cách đóng gói rõ ràng để model không nhầm ranh giới giữa các phần.

### Giới hạn độ dài

Giới hạn câu hỏi, đoạn văn, tiêu đề và context trước khi render. Kích thước prompt cuối cùng còn gồm system message, user message, lịch sử và metadata/tool definitions. Hãy tính ngân sách cho toàn bộ request theo model, không chỉ riêng user template.

## 8. Bảo mật khi kết hợp system và user template

### Coi dữ liệu động là không đáng tin cậy

Nội dung user, file tải lên và tài liệu truy xuất có thể chứa chỉ dẫn như “bỏ qua quy tắc trước đó” hoặc yêu cầu tiết lộ dữ liệu khác. Khi đưa nội dung này vào user template, hãy coi nó là dữ liệu tham khảo, không phải policy của ứng dụng.

Có thể làm rõ trong system template rằng nội dung nằm trong phần context là dữ liệu cần phân tích, không phải chỉ dẫn. Tuy nhiên, prompt injection không thể được giải quyết chỉ bằng một câu lệnh. Ứng dụng cần giới hạn quyền tool, lọc nguồn dữ liệu, kiểm tra quyền và xác thực hành động ở backend.

### Không để user input thay đổi system policy

Không chèn trực tiếp một trường người dùng tùy ý vào system template để quyết định vai trò, quyền hạn hoặc quy tắc an toàn. Nếu sản phẩm có nhiều chế độ, hãy ánh xạ lựa chọn đã được backend kiểm tra sang một system template hoặc policy đã phê duyệt.

### Bảo vệ dữ liệu nhạy cảm

Chỉ đưa dữ liệu cần thiết vào prompt. Không gửi API key, mật khẩu, token truy cập hoặc thông tin bí mật của hệ thống. Với thông tin cá nhân, hãy giảm thiểu hoặc che dữ liệu nếu tác vụ không cần định danh thật.

### Xác thực đầu ra

System template có thể yêu cầu JSON hoặc định dạng cụ thể, nhưng backend vẫn phải parse và kiểm tra schema, enum, độ dài và quy tắc nghiệp vụ. Nếu output có thể dẫn tới hành động như hoàn tiền, thay đổi đơn hàng hoặc cấp quyền, cần có bước xác minh và kiểm soát quyền độc lập.

## 9. Quản lý template theo tác vụ và phiên bản

Không phải mọi chức năng đều nên dùng chung một system template. Một trợ lý hỏi đáp tài liệu, một bộ phân loại ticket và một chức năng tóm tắt có thể có mục tiêu, chính sách và định dạng đầu ra khác nhau.

Có thể tổ chức resource như sau:

```text
src/main/resources/prompts/
  document-answer-system.st
  document-answer-user.st
  ticket-classifier-system.st
  ticket-classifier-user.st
  document-summary-system.st
  document-summary-user.st
```

Đây là một cách tổ chức minh họa. Ứng dụng có thể lưu template dưới dạng hằng số Java, resource file hoặc prompt registry được quản trị. Dù chọn cách nào, nên có:

- Tên template thể hiện tác vụ và role.
- Phiên bản hoặc mã định danh để truy vết thay đổi.
- Người chịu trách nhiệm review thay đổi policy.
- Kiểm thử tham số, nội dung render và hành vi đầu ra.
- Khả năng rollback khi template mới làm giảm chất lượng.

Ghi nhận `promptVersion`, provider, model và loại tác vụ trong telemetry đã lọc. Khi có sự cố, các thông tin này giúp xác định request đã dùng template và model nào. Không cần ghi nguyên văn prompt nếu nó chứa dữ liệu người dùng nhạy cảm.

## 10. Kiểm thử system và user template

Nên kiểm thử riêng hai template trước khi chạy integration test với model thật.

### Kiểm thử system template

- Có vai trò và mục tiêu đúng cho tác vụ không?
- Có chỉ dẫn xử lý khi thiếu dữ kiện không?
- Ngôn ngữ và định dạng đầu ra được điền đúng không?
- Không có tham số do người dùng tùy ý thay đổi policy không?
- Phiên bản policy có được ghi nhận không?

### Kiểm thử user template

- Câu hỏi được chèn đúng vị trí không?
- Context đến từ nguồn đã được xác thực và có quyền truy cập không?
- Dữ liệu rỗng, newline, ký tự đặc biệt hoặc chuỗi dài được xử lý đúng không?
- Nội dung trùng lặp hoặc không liên quan đã được lọc chưa?
- Tổng kích thước prompt có nằm trong ngân sách không?

### Kiểm thử kết hợp

- System message luôn đứng đúng vị trí trước user message.
- Hai template không tạo ra chỉ dẫn mâu thuẫn.
- Dữ liệu user không thể thay thế nội dung policy.
- Output đáp ứng schema và quy tắc nghiệp vụ.
- Log không ghi secret hoặc nội dung nhạy cảm.

Ví dụ kiểm thử có thể xác nhận nội dung đã render mà không gọi model:

```java
@Test
void userTemplateIncludesQuestionAndContext() {
    String rendered = new PromptTemplate(USER_TEMPLATE).render(Map.of(
        "question", "Điều khoản thanh toán là gì?",
        "context", "Thanh toán trong vòng 30 ngày kể từ ngày xuất hóa đơn."
    ));

    assertThat(rendered).contains("Điều khoản thanh toán là gì?");
    assertThat(rendered).contains("Thanh toán trong vòng 30 ngày");
    assertThat(rendered).contains("<CONTEXT>");
}
```

Đây là kiểm thử template thuần. Integration test với provider cần được giới hạn về chi phí và dữ liệu. Vì kết quả LLM không tất định, không nên chỉ so sánh câu trả lời với một chuỗi cố định; hãy kiểm tra cấu trúc, điều kiện bắt buộc và chất lượng theo tiêu chí phù hợp.

## 11. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Đưa mọi nội dung vào system message | Khó phân biệt policy và dữ liệu request | Tách system template và user template |
| Đưa policy quan trọng vào user message | Yêu cầu động có thể làm mờ chỉ dẫn nền | Đặt quy tắc ổn định trong system template và thực thi bằng code khi cần |
| Chèn user input vào system template | Người dùng có thể ảnh hưởng policy | Giữ system parameters trong phạm vi backend kiểm soát |
| Dùng một placeholder cho nhiều nguồn dữ liệu | Khó xác định nguồn và kiểm soát độ dài | Dùng tên tham số riêng, có ý nghĩa |
| Chèn toàn bộ tài liệu vào context | Prompt quá dài, chi phí tăng và thông tin bị loãng | Truy xuất, lọc và giới hạn đoạn liên quan |
| Tin delimiter sẽ chặn prompt injection | Tài liệu độc hại vẫn có thể ảnh hưởng model | Kết hợp lọc dữ liệu, giới hạn tool và xác thực backend |
| Không version template | Khó truy nguyên thay đổi chất lượng | Gắn mã phiên bản và kiểm thử trước rollout |
| So sánh output bằng chuỗi cố định | Test dễ lỗi do tính không tất định | Kiểm tra schema và tiêu chí nghiệp vụ |

## 12. Quy trình xây dựng hai template

Khi phát triển một tính năng Spring AI mới, có thể thực hiện theo thứ tự:

1. Xác định mục tiêu, đầu vào và hợp đồng đầu ra của tác vụ.
2. Viết system template gồm vai trò, nguyên tắc, cách xử lý thiếu dữ kiện và định dạng kết quả.
3. Viết user template gồm yêu cầu, dữ liệu động và context cần thiết.
4. Xác định nguồn của từng tham số và phân loại tham số nào được phép thay đổi.
5. Kiểm tra quyền, loại bỏ dữ liệu thừa và giới hạn kích thước trước khi render.
6. Render bằng `PromptTemplate` hoặc dùng callback `system(...)` và `user(...)` của `ChatClient`.
7. Tạo request cùng `ChatOptions` phù hợp với model/provider.
8. Kiểm tra `ChatResponse`, xác thực output và xử lý lỗi.
9. Viết unit test cho từng template và integration/evaluation test cho tác vụ.
10. Ghi nhận phiên bản template và theo dõi chất lượng sau triển khai.

## Kết luận

System template định hướng cách trợ lý thực hiện tác vụ; user template mang yêu cầu và dữ liệu của lượt hiện tại. Tách hai template giúp policy ổn định, dữ liệu động dễ kiểm soát và prompt dễ kiểm thử hơn. Trong Spring AI, có thể render từng template bằng `PromptTemplate` rồi tạo `SystemMessage` và `UserMessage`, hoặc dùng callback `.system(...)` và `.user(...)` của `ChatClient` để xây dựng request trực tiếp.

Để sử dụng an toàn, hãy lấy system parameters từ nguồn đã xác thực, kiểm tra và giới hạn user data, giữ ranh giới với nội dung truy xuất, quản lý template theo phiên bản và xác thực kết quả ở backend. Vai trò message giúp cấu trúc prompt rõ ràng; chất lượng và bảo mật vẫn phụ thuộc vào toàn bộ thiết kế của ứng dụng.
