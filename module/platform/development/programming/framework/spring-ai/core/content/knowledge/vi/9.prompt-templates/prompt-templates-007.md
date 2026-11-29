# TemplateRenderer và lựa chọn dấu phân cách biến

Trong Spring AI, `PromptTemplate` giữ nội dung mẫu và các placeholder cần thay bằng dữ liệu lúc chạy. **`TemplateRenderer` quyết định cách nhận diện và thay thế các placeholder đó**. Việc chọn dấu phân cách phù hợp rất quan trọng khi prompt chứa JSON, mã nguồn, biểu thức hoặc nội dung có nhiều dấu ngoặc nhọn.

Mặc định, Spring AI dùng `StTemplateRenderer` với cú pháp `{variable}`. Cú pháp này dễ đọc trong prompt văn bản thông thường, nhưng có thể xung đột với dấu ngoặc nhọn vốn xuất hiện trong JSON hoặc code. Ta có thể cấu hình dấu phân cách khác, dùng renderer không thực hiện thay thế, hoặc tự triển khai `TemplateRenderer` khi cần một cơ chế riêng.

Các ví dụ dưới đây dựa trên Spring AI 2.1.0. Hãy đối chiếu API với release train của dự án nếu đang sử dụng phiên bản cũ hơn.

## 1. TemplateRenderer nằm ở đâu?

`PromptTemplate` không tự quy định cách thay biến. Nó ủy quyền công việc đó cho một đối tượng `TemplateRenderer`. Renderer nhận chuỗi template và map giá trị, sau đó trả về chuỗi đã render.

Có thể hình dung luồng xử lý:

```mermaid
flowchart LR
    A[Template text] --> C[PromptTemplate]
    B[Map biến runtime] --> C
    C --> D[TemplateRenderer]
    D --> E[Rendered text]
    E --> F[Message / Prompt]
    F --> G[ChatModel]
```

Các thành phần chính:

| Thành phần | Trách nhiệm |
|---|---|
| `PromptTemplate` | Giữ template và cung cấp API `render`, `create`, `createMessage` |
| `TemplateRenderer` | Hợp đồng thay placeholder trong template bằng giá trị từ map |
| `StTemplateRenderer` | Renderer mặc định, dựa trên StringTemplate v4 |
| `NoOpTemplateRenderer` | Trả nguyên template, không thực hiện thay thế |
| Renderer tự triển khai | Cho phép dùng quy tắc hoặc template engine khác |

`TemplateRenderer` là một interface chức năng dựa trên `BiFunction`. Lược trích hợp đồng:

```java
public interface TemplateRenderer
        extends BiFunction<String, Map<String, Object>, String> {

    String apply(String template, Map<String, Object> variables);
}
```

Tham số thứ nhất là nội dung template; tham số thứ hai là map có tên biến và giá trị tương ứng. Kết quả là chuỗi sau khi renderer xử lý.

## 2. Cú pháp mặc định của StTemplateRenderer

Spring AI dùng `StTemplateRenderer` làm renderer mặc định cho `PromptTemplate`. Biến được nhận diện bằng cặp dấu ngoặc nhọn `{` và `}`.

Ví dụ:

```java
import java.util.Map;
import org.springframework.ai.chat.prompt.PromptTemplate;

PromptTemplate template = new PromptTemplate(
    "Giải thích {topic} cho người mới học bằng {language}."
);

String rendered = template.render(Map.of(
    "topic", "dependency injection",
    "language", "tiếng Việt"
));
```

Chuỗi sau khi render có dạng:

```text
Giải thích dependency injection cho người mới học bằng tiếng Việt.
```

Tên biến trong template phải khớp với key trong map. Mặc định, renderer kiểm tra các biến cần thiết; nếu thiếu biến, nó ném `IllegalStateException`. Cách kiểm tra nghiêm ngặt này giúp phát hiện lỗi cấu hình sớm, trước khi gửi prompt tới model.

Ngoài thay biến đơn giản, `StTemplateRenderer` dựa trên StringTemplate nên có thể hỗ trợ cú pháp biểu thức và function của engine. Nếu chỉ cần placeholder đơn giản, nên giữ template dễ đọc và tránh dùng cú pháp nâng cao khi không cần thiết.

## 3. Vì sao dấu ngoặc nhọn có thể gây xung đột?

JSON dùng `{` và `}` để bao object. Trong khi đó, renderer mặc định cũng dùng chính hai ký tự này để nhận diện biến. Khi prompt chứa một JSON mẫu, renderer có thể phân tích dấu ngoặc của JSON như một biểu thức template và báo thiếu biến hoặc render sai.

Ví dụ template có JSON literal:

```java
String templateText = """
    Phân loại yêu cầu và trả về JSON theo cấu trúc:
    {
      "category": "support",
      "priority": "high"
    }
    Yêu cầu cần phân loại: {question}
    """;
```

Trong ví dụ này, JSON object cần được giữ nguyên như nội dung hướng dẫn, còn `{question}` mới là biến cần thay. Với renderer mặc định, hai mục đích cùng sử dụng một cặp dấu phân cách, khiến template khó phân biệt phần literal và phần placeholder.

Tình huống tương tự có thể xuất hiện trong prompt chứa:

- JSON object hoặc JSON Schema.
- Đoạn JavaScript, Java, Python hoặc cấu hình dùng dấu `{}`.
- CSS rule hoặc đoạn code minh họa block.
- Nội dung hướng dẫn có nhiều cặp ngoặc nhọn cần giữ nguyên.

Giải pháp thường dùng là chọn delimiter riêng cho placeholder, để dấu ngoặc nhọn trong nội dung được giữ như văn bản thông thường.

## 4. Đổi delimiter bằng StTemplateRenderer

`StTemplateRenderer.Builder` cho phép chọn ký tự mở và ký tự đóng bằng `startDelimiterToken(...)` và `endDelimiterToken(...)`. Ví dụ chính thức của Spring AI dùng `<` và `>`.

```java
import java.util.Map;
import org.springframework.ai.chat.prompt.PromptTemplate;
import org.springframework.ai.template.st.StTemplateRenderer;

PromptTemplate template = PromptTemplate.builder()
    .renderer(StTemplateRenderer.builder()
        .startDelimiterToken('<')
        .endDelimiterToken('>')
        .build())
    .template("""
        Phân loại yêu cầu và trả về JSON theo cấu trúc:
        {
          "category": "<category>",
          "priority": "<priority>",
          "summary": "<summary>"
        }
        """)
    .build();

String rendered = template.render(Map.of(
    "category", "support",
    "priority", "high",
    "summary", "Người dùng không đăng nhập được"
));
```

Kết quả giữ nguyên dấu ngoặc nhọn và các dấu ngoặc kép của JSON; chỉ `<category>`, `<priority>` và `<summary>` được thay bằng dữ liệu. Nhờ vậy, cấu trúc JSON literal không còn bị nhầm với placeholder.

Cần nhớ `startDelimiterToken` và `endDelimiterToken` nhận một ký tự `char`, không phải một chuỗi nhiều ký tự. Chọn cặp ký tự rõ ràng và thống nhất trong toàn bộ template.

## 5. Chọn dấu phân cách phù hợp

Không có một cặp delimiter tối ưu cho mọi loại prompt. Hãy xem xét các ký tự đã xuất hiện trong nội dung tĩnh, loại dữ liệu được nhúng và cách nhóm duy trì template.

| Delimiter | Khi phù hợp | Điểm cần lưu ý |
|---|---|---|
| `{` và `}` | Prompt văn bản thông thường, không có nhiều JSON/code literal | Cú pháp mặc định, dễ đọc; có thể xung đột với object hoặc code block |
| `<` và `>` | Prompt có JSON hoặc JSON Schema | Dễ phân biệt với `{}`; tránh nếu template chứa nhiều HTML/XML hoặc thẻ dạng `<tag>` |
| `[` và `]` | Nội dung có JSON nhưng ít dùng cú pháp ngoặc vuông | Kiểm tra array, Markdown link và ký hiệu chỉ mục trong template |

Một quy trình chọn delimiter có thể thực hiện như sau:

1. Viết nội dung tĩnh hoàn chỉnh trước, bao gồm JSON, code block, ví dụ và ký hiệu đặc biệt.
2. Liệt kê những ký tự đã xuất hiện thường xuyên trong nội dung.
3. Chọn một cặp ký tự ít xuất hiện trong nội dung literal nhưng dễ nhận biết khi đọc template.
4. Dùng cùng cấu hình renderer khi render và khi tạo prompt.
5. Viết test xác nhận phần literal được giữ nguyên và các placeholder được thay đúng.

Ví dụ, nếu prompt chứa nhiều JSON object thì `<` và `>` thường là lựa chọn dễ hiểu. Nếu prompt lại chứa HTML/XML, hãy cân nhắc `[` và `]` hoặc một cặp khác phù hợp với nội dung thực tế.

Đừng chọn delimiter chỉ vì nó ngắn hoặc lạ mắt. Một delimiter hiếm nhưng khó nhận biết có thể làm template khó bảo trì hơn lợi ích mà nó mang lại.

## 6. Cấu hình renderer cho ChatClient

`ChatClient` cũng dùng `TemplateRenderer` để xử lý nội dung system và user được khai báo trực tiếp trong fluent API. Có thể cấu hình renderer riêng cho một lời gọi:

```java
import org.springframework.ai.template.st.StTemplateRenderer;

var renderer = StTemplateRenderer.builder()
    .startDelimiterToken('<')
    .endDelimiterToken('>')
    .build();

String answer = chatClient.prompt()
    .user(user -> user
        .text("""
            Phân tích JSON sau và giải thích trường <field>:
            {
              "field": "<field>",
              "value": "<value>"
            }
            """)
        .param("field", "status")
        .param("value", "pending"))
    .templateRenderer(renderer)
    .call()
    .content();
```

Trong trường hợp này, template renderer được cấu hình trên request `ChatClient` xử lý nội dung prompt được khai báo trực tiếp trong chuỗi fluent API, như `.user(...)` và `.system(...)`. Cấu hình đó không tự động thay đổi renderer của các template nội bộ do Advisor sử dụng. Ví dụ, `QuestionAnswerAdvisor` có cơ chế tùy chỉnh template riêng; cần cấu hình theo tài liệu của Advisor tương ứng.

Nếu nhiều lời gọi trong ứng dụng dùng cùng delimiter, có thể cấu hình renderer mặc định trên `ChatClient.Builder` thay vì lặp lại ở từng request. Hãy cân nhắc phạm vi ảnh hưởng để tránh áp dụng delimiter mới cho template không được viết theo cú pháp đó.

## 7. Kiểm soát biến thiếu bằng ValidationMode

`StTemplateRenderer` kiểm tra các biến xuất hiện trong template. Mặc định, `ValidationMode.THROW` ném `IllegalStateException` nếu map không cung cấp một biến cần thiết.

Ba chế độ được hỗ trợ:

| Chế độ | Hành vi | Khi sử dụng |
|---|---|---|
| `THROW` | Ném exception khi thiếu biến; đây là mặc định | Nên dùng trong đa số trường hợp để phát hiện lỗi sớm |
| `WARN` | Ghi cảnh báo rồi tiếp tục render | Dùng tạm thời khi đang chuyển đổi template hoặc cần quan sát dữ liệu thiếu |
| `NONE` | Bỏ qua bước kiểm tra biến thiếu | Chỉ dùng khi ứng dụng chủ động chấp nhận việc không kiểm tra |

Ví dụ cấu hình cảnh báo:

```java
import org.springframework.ai.template.ValidationMode;
import org.springframework.ai.template.st.StTemplateRenderer;

var renderer = StTemplateRenderer.builder()
    .validationMode(ValidationMode.WARN)
    .build();
```

Chế độ `WARN` hoặc `NONE` không thay thế việc cung cấp dữ liệu đầy đủ. Nếu biến quan trọng bị thiếu, prompt được render có thể không còn đúng ý nghĩa nghiệp vụ. Với dữ liệu bắt buộc như mã đơn hàng, trạng thái hoặc quyền truy cập, nên xác thực trước khi render.

StringTemplate có các function như `first`, `rest` hoặc `length`. Trong một số template, tên function có thể bị tính như biến đầu vào khi kiểm tra. Có thể gọi `validateStFunctions()` trên builder để loại tên function đã biết khỏi danh sách biến bắt buộc.

## 8. Khi nào dùng NoOpTemplateRenderer hoặc renderer riêng?

### 8.1. NoOpTemplateRenderer cho nội dung không có biến

Nếu chuỗi đã hoàn chỉnh và không cần thay placeholder, có thể dùng `NoOpTemplateRenderer`. Renderer này trả lại nguyên template mà không phân tích dấu phân cách.

```java
import org.springframework.ai.chat.prompt.PromptTemplate;
import org.springframework.ai.template.NoOpTemplateRenderer;

PromptTemplate template = PromptTemplate.builder()
    .renderer(new NoOpTemplateRenderer())
    .template("""
        Hãy giải thích cấu trúc JSON sau:
        {
          "enabled": true,
          "maxAttempts": 3
        }
        """)
    .build();

String rendered = template.render();
```

Cách này phù hợp với prompt tĩnh có JSON hoặc code literal nhưng không có dữ liệu cần thay. Nếu template có placeholder động, `NoOpTemplateRenderer` sẽ không thay chúng.

### 8.2. Tự triển khai TemplateRenderer

Nếu dự án cần một cú pháp khác, tích hợp một template engine khác hoặc áp dụng quy tắc render riêng, có thể triển khai interface `TemplateRenderer` rồi truyền implementation vào `PromptTemplate.builder().renderer(...)` hoặc cấu hình trên `ChatClient`.

Một implementation tự viết cần xác định rõ:

- Cú pháp placeholder và cách xử lý ký tự escape.
- Hành vi khi biến bị thiếu hoặc giá trị là `null`.
- Cách xử lý giá trị chứa chính delimiter.
- Quy tắc xử lý kiểu dữ liệu và chuyển đổi sang chuỗi.
- Tính an toàn khi nhiều request dùng chung renderer đồng thời.

Không nên tự viết phép thay chuỗi đơn giản bằng `String.replace()` cho template phức tạp mà chưa xét đến trường hợp tên biến trùng nhau, delimiter nằm trong giá trị hoặc dữ liệu có ký tự đặc biệt. Nếu chỉ cần đổi cặp delimiter, cấu hình `StTemplateRenderer` thường đơn giản và nhất quán hơn.

## 9. Lưu template thành resource

Với prompt dài hoặc cần được chỉnh sửa độc lập với mã Java, có thể lưu template trong resource của ứng dụng, chẳng hạn `src/main/resources/prompts/classify-request.st`, rồi nạp qua `Resource`.

Ví dụ template file:

```text
Phân loại yêu cầu theo dữ liệu sau:
{requestText}
Trả về nhóm {categorySet} và giải thích ngắn gọn.
```

Spring AI hỗ trợ tạo `SystemPromptTemplate` trực tiếp từ `Resource`. Với `PromptTemplate`, ứng dụng cũng có thể đọc nội dung resource thành chuỗi rồi truyền chuỗi đó vào constructor hoặc builder. Khi dùng delimiter mặc định, phần literal trong file vẫn cần tuân theo cú pháp `{...}`. Nếu file có nhiều JSON/code literal, hãy cấu hình renderer riêng hoặc dùng resource với template đã được thiết kế theo delimiter thống nhất.

Tách template ra resource giúp review nội dung prompt và quản lý phiên bản dễ hơn. Tuy vậy, file resource vẫn cần được kiểm tra placeholder, dữ liệu runtime và quyền truy cập giống như template viết trực tiếp trong Java.

## 10. Kiểm thử TemplateRenderer

Nên kiểm thử kết quả render trước khi tích hợp model. Một số trường hợp quan trọng:

- Placeholder có giá trị được thay đúng.
- Placeholder thiếu gây lỗi theo `ValidationMode.THROW`.
- JSON literal hoặc code block được giữ nguyên khi sử dụng delimiter riêng.
- Giá trị đầu vào có dấu phân cách hoặc ký tự đặc biệt không làm hỏng cấu trúc prompt.
- Renderer của ChatClient không bị nhầm với renderer riêng của Advisor.

Ví dụ kiểm thử phần render JSON:

```java
import static org.junit.jupiter.api.Assertions.assertTrue;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.prompt.PromptTemplate;
import org.springframework.ai.template.st.StTemplateRenderer;

class TemplateRendererTest {

    @Test
    void keepsJsonBracesAndReplacesOnlyVariables() {
        PromptTemplate template = PromptTemplate.builder()
            .renderer(StTemplateRenderer.builder()
                .startDelimiterToken('<')
                .endDelimiterToken('>')
                .build())
            .template("""
                {
                  "category": "<category>",
                  "priority": "<priority>"
                }
                """)
            .build();

        String result = template.render(Map.of(
            "category", "support",
            "priority", "high"
        ));

        assertTrue(result.contains("{\n"));
        assertTrue(result.contains("\"category\": \"support\""));
        assertTrue(result.contains("\"priority\": \"high\""));
        assertTrue(result.contains("\n}"));
    }
}
```

Unit test này kiểm tra hành vi của renderer, không kiểm tra chất lượng câu trả lời do AI sinh. Để đánh giá model, cần một bộ evaluation riêng với tiêu chí nội dung phù hợp.

## 11. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| `IllegalStateException` khi render | Thiếu key tương ứng với placeholder | So sánh tên placeholder và key trong map; giữ `THROW` để phát hiện lỗi sớm |
| JSON bị coi là template expression | Dùng `{}` mặc định trong nội dung JSON literal | Đổi delimiter hoặc dùng `NoOpTemplateRenderer` nếu template hoàn toàn tĩnh |
| Placeholder không được thay | Template dùng `<name>` nhưng renderer vẫn dùng `{}` | Cấu hình đúng `startDelimiterToken` và `endDelimiterToken` |
| Dấu HTML bị thay nhầm | Chọn `<` và `>` trong template chứa nhiều HTML/XML | Chọn cặp delimiter khác ít xuất hiện trong nội dung |
| ChatClient render đúng nhưng Advisor không đổi | Renderer trên ChatClient chỉ áp dụng cho nội dung khai báo trực tiếp | Cấu hình template riêng của Advisor |
| Template chạy ở môi trường này nhưng lỗi ở môi trường khác | Các lời gọi dùng renderer hoặc delimiter khác nhau | Chuẩn hóa cấu hình, chia sẻ cùng renderer và kiểm thử trong pipeline |

## 12. Tự kiểm tra kiến thức

1. `TemplateRenderer` chịu trách nhiệm gì trong quá trình tạo prompt?
2. Vì sao `StTemplateRenderer` mặc định có thể xung đột với JSON literal?
3. Cấu hình `startDelimiterToken('<')` và `endDelimiterToken('>')` thay đổi hành vi nào?
4. Khi nào nên dùng `NoOpTemplateRenderer` thay cho `StTemplateRenderer`?
5. Phân biệt `ValidationMode.THROW`, `WARN` và `NONE`.
6. Vì sao renderer cấu hình trên ChatClient không tự động áp dụng cho template nội bộ của Advisor?
7. Những trường hợp nào cần viết một implementation `TemplateRenderer` riêng?

## Kết luận

`TemplateRenderer` là chiến lược thay placeholder mà `PromptTemplate` sử dụng. Spring AI mặc định dùng `StTemplateRenderer` với `{variable}` và kiểm tra biến thiếu theo chế độ `THROW`. Khi template chứa JSON hoặc code có nhiều dấu ngoặc nhọn, hãy chọn delimiter khác như `<variable>` và cấu hình đồng bộ ở nơi tạo prompt. Với template tĩnh, `NoOpTemplateRenderer` giữ nguyên nội dung; với nhu cầu đặc thù, có thể triển khai renderer riêng. Chọn delimiter dựa trên nội dung literal, kiểm tra biến và viết unit test sẽ giúp template dễ đọc, ổn định và ít lỗi khi chạy.

## Tài liệu tham khảo

- [Spring AI 2.1.0 – Prompts và TemplateRenderer](https://docs.spring.io/spring-ai/reference/api/prompt.html)
- [Spring AI 2.1.0 – ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI API – StTemplateRenderer.Builder](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/template/st/StTemplateRenderer.Builder.html)
- [Spring AI API – TemplateRenderer](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/template/TemplateRenderer.html)
- [Spring AI API – ValidationMode](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/template/ValidationMode.html)
