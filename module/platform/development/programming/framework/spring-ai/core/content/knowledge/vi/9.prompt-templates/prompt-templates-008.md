# Xử lý dấu ngoặc trong JSON, mã nguồn và văn bản mẫu

Spring AI sử dụng template để chèn dữ liệu động vào prompt. Với renderer mặc định, các cặp dấu ngoặc nhọn { và } được dùng để nhận diện biến. Quy tắc này thuận tiện cho những mẫu như “Xin chào {name}”, nhưng có thể xung đột với JSON, mã Java, biểu thức hoặc tài liệu kỹ thuật vốn dùng chính các dấu ngoặc đó như ký tự văn bản.

Ví dụ, một prompt yêu cầu model trả JSON có thể chứa { "status": "ok" }. Nếu gửi nguyên văn nội dung này qua PromptTemplate với renderer mặc định, template engine có thể hiểu phần trong ngoặc nhọn là biểu thức template thay vì JSON cần giữ nguyên. Cách xử lý phù hợp là chọn delimiter khác cho biến, truyền khối văn bản phức tạp như một giá trị dữ liệu, hoặc tắt render khi prompt đã hoàn chỉnh.

## 1. Vì sao dấu ngoặc nhọn gây xung đột?

PromptTemplate sử dụng TemplateRenderer để thay thế biến trong mẫu. Renderer mặc định của Spring AI là StTemplateRenderer, dựa trên StringTemplate. Trong cấu hình mặc định, biến được viết bằng cặp { và }:

~~~java
PromptTemplate template = new PromptTemplate(
    "Xin chào {name}. Hãy giải thích {topic} bằng tiếng Việt."
);

String prompt = template.render(Map.of(
    "name", "Lan",
    "topic", "dependency injection"
));
~~~

Kết quả được render:

~~~text
Xin chào Lan. Hãy giải thích dependency injection bằng tiếng Việt.
~~~

Đây là cú pháp dễ đọc khi nội dung mẫu chủ yếu là văn bản tự nhiên. Nhưng JSON và nhiều ngôn ngữ lập trình cũng dùng {}:

~~~text
Hãy trả lời theo cấu trúc JSON:
{
  "name": "string",
  "active": true,
  "roles": ["admin", "editor"]
}
~~~

Khi renderer mặc định phân tích đoạn này, các dấu ngoặc JSON có thể bị hiểu là dấu phân cách biểu thức template. Tùy nội dung, quá trình render có thể báo lỗi cú pháp template hoặc hiểu tên thuộc tính như biến cần truyền. Việc dùng Java text block, chuỗi nhiều dòng hay đọc prompt từ file không tự loại bỏ xung đột này: renderer vẫn phân tích nội dung template.

## 2. Cách 1: Đổi delimiter của StTemplateRenderer

Đây là cách phù hợp khi một template cần chứa nhiều JSON, mã nguồn hoặc văn bản có dấu ngoặc nhọn. Spring AI cho phép cấu hình ký tự bắt đầu và kết thúc của biến qua StTemplateRenderer.Builder.

Ví dụ dùng « và » làm delimiter:

~~~java
StTemplateRenderer renderer = StTemplateRenderer.builder()
    .startDelimiterToken('«')
    .endDelimiterToken('»')
    .build();

PromptTemplate template = PromptTemplate.builder()
    .renderer(renderer)
    .template("""
        Bạn là trợ lý trích xuất dữ liệu.
        Đọc yêu cầu và trả lời bằng một JSON object theo cấu trúc:
        {
          "customerName": "string",
          "orderId": "string",
          "isUrgent": true
        }

        Yêu cầu cần xử lý:
        «request»
        """)
    .build();

String prompt = template.render(Map.of(
    "request", "Khách hàng Nguyễn An hỏi về đơn hàng ORD-2048."
));
~~~

Sau khi render, phần JSON vẫn giữ nguyên dấu ngoặc nhọn, còn «request» được thay bằng nội dung đầu vào. Chọn delimiter ít xuất hiện trong JSON, mã nguồn và văn bản nghiệp vụ. Các ký tự « và » là ví dụ; dự án có thể chọn cặp ký tự khác miễn là hai ký tự phân biệt và không xuất hiện ngoài ý muốn trong mẫu.

Nếu template chứa mã Java với generic như Map<String, Integer>, cặp < và > cũng có thể gây xung đột khi được chọn làm delimiter. Khi prompt chứa nhiều ngôn ngữ hoặc cú pháp lồng nhau, hãy chọn delimiter hiếm gặp như « và » thay vì chọn dấu < và >.

### 2.1. Cấu hình delimiter trên ChatClient

Khi tạo prompt qua API fluent của ChatClient, có thể cấu hình renderer cho một request:

~~~java
StTemplateRenderer renderer = StTemplateRenderer.builder()
    .startDelimiterToken('«')
    .endDelimiterToken('»')
    .build();

String answer = chatClient.prompt()
    .user(user -> user
        .text("""
            Hãy phân tích đoạn JSON sau và nêu các trường quan trọng:
            {
              "orderId": "ORD-2048",
              "status": "SHIPPED"
            }

            Câu hỏi: «question»
            """)
        .param("question", "Đơn hàng này đang ở trạng thái nào?"))
    .templateRenderer(renderer)
    .call()
    .content();
~~~

Nếu mọi prompt của một client đều dùng cùng quy ước, có thể đặt renderer mặc định trên builder:

~~~java
ChatClient jsonChatClient = ChatClient.builder(chatModel)
    .defaultTemplateRenderer(
        StTemplateRenderer.builder()
            .startDelimiterToken('«')
            .endDelimiterToken('»')
            .build()
    )
    .build();
~~~

Renderer được cấu hình trực tiếp trên request hoặc client áp dụng cho nội dung system/user do chuỗi gọi ChatClient tạo ra. Các template nội bộ của Advisor, ví dụ template của QuestionAnswerAdvisor, có cơ chế cấu hình riêng. Đổi delimiter trên ChatClient không tự động đổi delimiter trong template của Advisor.

## 3. Cách 2: Truyền khối JSON hoặc mã nguồn như một biến

Nếu chỉ có một vài đoạn JSON hoặc code cần giữ nguyên, có thể đặt chúng trong một biến rồi chèn biến đó vào template. Template chính vẫn dùng cú pháp {variable} mặc định, còn dấu ngoặc bên trong giá trị được truyền vào sẽ là dữ liệu được chèn.

~~~java
String jsonExample = """
    {
      "id": "string",
      "createdAt": "ISO-8601 timestamp",
      "items": []
    }
    """;

PromptTemplate template = new PromptTemplate("""
    Giải thích ý nghĩa từng trường trong JSON sau:
    {jsonExample}

    Câu hỏi: {question}
    """);

String prompt = template.render(Map.of(
    "jsonExample", jsonExample,
    "question", "Trường items nên chứa loại dữ liệu nào?"
));
~~~

Renderer phân tích template gốc và thay giá trị của biến vào vị trí tương ứng. Cách này giúp tách nội dung tĩnh phức tạp khỏi cấu trúc template. Cũng có thể áp dụng cho mã nguồn:

~~~java
String sourceCode = """
    public Map<String, Integer> countWords(String text) {
        Map<String, Integer> counts = new HashMap<>();
        for (String word : text.split("\\\\s+")) {
            counts.merge(word, 1, Integer::sum);
        }
        return counts;
    }
    """;

PromptTemplate template = new PromptTemplate("""
    Hãy giải thích đoạn Java sau theo từng bước:
    {sourceCode}

    Trọng tâm cần giải thích: {focus}
    """);

String prompt = template.render(Map.of(
    "sourceCode", sourceCode,
    "focus", "Cách Map.merge cập nhật số lần xuất hiện"
));
~~~

Đây thường là lựa chọn tốt khi code hoặc JSON được tạo từ dữ liệu ứng dụng, được lưu trong file riêng hoặc được đọc từ một nguồn khác. Đừng nối dữ liệu người dùng trực tiếp vào chuỗi template trước khi render; truyền dữ liệu qua map hoặc tham số của ChatClient để giữ ranh giới giữa mẫu và giá trị.

## 4. Cách 3: Dùng NoOpTemplateRenderer khi không cần thay biến

Nếu prompt đã hoàn chỉnh và không có biến template, có thể dùng NoOpTemplateRenderer. Renderer này trả lại nguyên văn chuỗi mẫu mà không phân tích dấu phân cách:

~~~java
String promptText = """
    Hãy đọc cấu trúc JSON sau:
    {
      "service": "spring-ai",
      "enabled": true
    }

    Giải thích vai trò của từng thuộc tính.
    """;

PromptTemplate template = PromptTemplate.builder()
    .renderer(new NoOpTemplateRenderer())
    .template(promptText)
    .build();

String prompt = template.render();
~~~

No-op có nghĩa là không thực hiện thay thế biến. Nếu template có {question} hoặc delimiter tùy chỉnh cần thay giá trị, renderer này sẽ giữ nguyên phần placeholder. Vì vậy, chỉ dùng nó khi nội dung đã hoàn chỉnh hoặc ứng dụng tự thực hiện bước thay thế có kiểm soát trước đó.

Với ChatClient, cũng có thể dùng new NoOpTemplateRenderer() qua templateRenderer(...) hoặc defaultTemplateRenderer(...) nếu toàn bộ nội dung request đã hoàn chỉnh và không cần nội suy.

## 5. Xử lý mã nguồn có nhiều loại dấu ngoặc

Mã nguồn thường có nhiều ký tự có ý nghĩa đồng thời với template engine:

| Cú pháp trong mã | Ví dụ | Rủi ro khi dùng delimiter mặc định {} |
| --- | --- | --- |
| Khối lệnh | if (valid) { ... } | Dấu ngoặc khối có thể bị phân tích như biểu thức template |
| Class hoặc record | record User(String name) {} | Cặp ngoặc rỗng có thể làm template không hợp lệ |
| Generic Java | Map<String, List<Integer>> | Không xung đột với {} nhưng có thể xung đột nếu chọn < và > làm delimiter |
| JSON object | {"id": 10} | Dấu ngoặc nhọn xung đột trực tiếp với delimiter mặc định |
| Placeholder thật | {className} | Cần được render thành giá trị |

Ví dụ template yêu cầu giải thích một class Java có cả generic và block:

~~~java
String codeTemplate = """
    Hãy giải thích class Java sau:

    public class Repository<T, ID> {
        private final Map<ID, T> records = new HashMap<>();

        public Optional<T> findById(ID id) {
            return Optional.ofNullable(records.get(id));
        }
    }

    Tên lớp cần tập trung: «className»
    """;

PromptTemplate template = PromptTemplate.builder()
    .renderer(StTemplateRenderer.builder()
        .startDelimiterToken('«')
        .endDelimiterToken('»')
        .build())
    .template(codeTemplate)
    .build();

String prompt = template.render(Map.of("className", "Repository"));
~~~

Đổi delimiter giúp giữ nguyên cả dấu ngoặc khối và dấu < > của generic. Với các prompt dài chứa nhiều ngôn ngữ, nên chọn một cặp delimiter thống nhất cho cả bộ template và ghi rõ quy ước trong tài liệu dự án.

## 6. Dùng delimiter tùy chỉnh với ChatClient và PromptTemplate

Hai API có thể dùng cùng một renderer:

| API | Cách cấu hình | Khi phù hợp |
| --- | --- | --- |
| PromptTemplate | PromptTemplate.builder().renderer(renderer) | Tạo prompt hoặc message ở mức thấp, lưu template thành đối tượng riêng |
| ChatClient cho một request | .templateRenderer(renderer) | Một request có JSON/code đặc biệt |
| ChatClient.Builder | .defaultTemplateRenderer(renderer) | Mọi prompt trực tiếp của client dùng cùng delimiter |
| Không render | new NoOpTemplateRenderer() | Prompt hoàn chỉnh, không có biến cần thay |

Ví dụ dùng một renderer chung:

~~~java
private static final StTemplateRenderer TECHNICAL_RENDERER =
    StTemplateRenderer.builder()
        .startDelimiterToken('«')
        .endDelimiterToken('»')
        .build();

PromptTemplate promptTemplate = PromptTemplate.builder()
    .renderer(TECHNICAL_RENDERER)
    .template("""
        Phân tích đoạn cấu hình:
        {
          "spring": {
            "application": {
              "name": "«applicationName»"
            }
          }
        }
        """)
    .build();

Prompt prompt = promptTemplate.create(Map.of(
    "applicationName", "learning-platform"
));
~~~

Khi dùng renderer chung, bảo đảm mọi template được render bằng đúng quy ước delimiter. Một template dùng {name} sẽ không được nội suy nếu renderer của nó đã chuyển sang «name».

## 7. Kiểm tra biến thiếu và tên biến sai

StTemplateRenderer kiểm tra các biến trong template theo ValidationMode. Mặc định là THROW: nếu template có biến không được cung cấp, renderer ném exception. Hai chế độ còn lại là:

| Chế độ | Hành vi | Khuyến nghị |
| --- | --- | --- |
| THROW | Ném exception khi phát hiện biến thiếu hoặc không khớp | Phù hợp để phát hiện lỗi template sớm |
| WARN | Ghi cảnh báo rồi tiếp tục render | Chỉ dùng khi có lý do rõ ràng; không phù hợp làm mặc định production |
| NONE | Bỏ qua bước kiểm tra biến | Chỉ dùng khi ứng dụng tự kiểm soát đầy đủ dữ liệu |

Ví dụ cấu hình kiểm tra mặc định:

~~~java
StTemplateRenderer renderer = StTemplateRenderer.builder()
    .validationMode(ValidationMode.THROW)
    .build();
~~~

Với template dùng delimiter tùy chỉnh, kiểm tra đúng tên biến theo delimiter đó. Ví dụ «request» yêu cầu map có khóa request. Nếu viết sai thành «requset», lỗi sẽ xuất hiện khi render thay vì âm thầm gửi prompt thiếu dữ liệu.

Một số tên như first, rest hoặc length cũng có thể được nhận diện là tên hàm của StringTemplate. Nếu template thực sự dùng các hàm tích hợp, có thể gọi validateStFunctions() trên builder để validation không coi tên hàm đó là biến đầu vào bắt buộc.

## 8. Lưu template trong Resource hoặc file riêng

Prompt dài có JSON Schema, ví dụ mã nguồn hoặc chỉ dẫn nhiều dòng thường dễ quản lý hơn khi đặt trong file tài nguyên. Spring AI hỗ trợ Resource cho template:

~~~java
@Value("classpath:/prompts/review-code.st")
private Resource reviewCodeResource;

PromptTemplate promptTemplate = new PromptTemplate(reviewCodeResource);
~~~

Nếu file dùng delimiter mặc định, các dấu ngoặc JSON hoặc mã nguồn trong file vẫn có nguy cơ xung đột. Hãy chọn quy ước delimiter cho nội dung file và bảo đảm renderer dùng đúng quy ước đó. Khi cần renderer tùy chỉnh, tạo PromptTemplate bằng builder và gắn renderer tương ứng trước khi render.

Nên quản lý prompt như một phần của mã nguồn: đặt tên file có ý nghĩa, lưu ví dụ đầu vào, kiểm tra biến bắt buộc và version hóa các thay đổi có thể làm đổi hành vi model.

## 9. Phân biệt lỗi template với lỗi JSON đầu ra

Hai lỗi này xảy ra ở hai giai đoạn khác nhau:

| Giai đoạn | Ví dụ lỗi | Cách xử lý |
| --- | --- | --- |
| Render template | JSON literal bị coi là biến hoặc biểu thức template | Đổi delimiter, truyền JSON qua biến hoặc dùng NoOp renderer |
| Kiểm tra biến | Thiếu question, sai tên customerId | Đối chiếu tên placeholder và map tham số |
| Model sinh nội dung | Model trả thêm lời dẫn trước JSON | Cải thiện prompt hoặc dùng structured output nếu provider hỗ trợ |
| Parse JSON | Thiếu dấu phẩy, sai kiểu dữ liệu, JSON không hoàn chỉnh | Parse, validate schema và xử lý lỗi đầu ra |

Render thành công chỉ chứng minh template đã được ghép thành chuỗi. Nó không chứng minh model sẽ trả JSON hợp lệ. Nếu ứng dụng cần dữ liệu máy đọc được, hãy parse kết quả, kiểm tra schema và miền giá trị trước khi sử dụng. Khi phù hợp, ưu tiên structured output hoặc ràng buộc schema ở provider thay vì chỉ yêu cầu model bằng ngôn ngữ tự nhiên.

## 10. Kiểm thử template có dấu ngoặc

Không cần gọi model thật để kiểm tra việc render. Có thể viết unit test cho chuỗi sau render:

~~~java
class PromptTemplateTest {

    @Test
    void keepsJsonBracesAndRendersOnlyTheQuestion() {
        PromptTemplate template = PromptTemplate.builder()
            .renderer(StTemplateRenderer.builder()
                .startDelimiterToken('«')
                .endDelimiterToken('»')
                .build())
            .template("""
                Return JSON with this shape:
                {
                  "answer": "string",
                  "ok": true
                }
                Question: «question»
                """)
            .build();

        String rendered = template.render(Map.of(
            "question", "Giải thích ChatClient"
        ));

        assertThat(rendered).contains("{", "}", "\"answer\"", "\"ok\"");
        assertThat(rendered).contains("Question: Giải thích ChatClient");
        assertThat(rendered).doesNotContain("«question»");
    }
}
~~~

Nên có thêm các trường hợp:

- Template chứa JSON object lồng nhau và mảng.
- Template chứa Java class, block, annotation và generic.
- Giá trị truyền vào chứa dấu ngoặc nhọn, dấu nháy kép hoặc nhiều dòng.
- Thiếu biến bắt buộc và sai tên biến.
- Template không vô tình dùng delimiter đã chọn ở những vị trí văn bản thường.
- NoOp renderer giữ nguyên toàn bộ nội dung, kể cả placeholder chưa render.
- Template được đọc từ Resource vẫn dùng đúng renderer đã chọn.

Trong kiểm thử, xác minh cả phần dấu ngoặc được giữ nguyên và phần placeholder được thay đúng. Chỉ kiểm tra rằng không có exception là chưa đủ vì prompt vẫn có thể bị mất một phần JSON hoặc mã nguồn.

## 11. Những lỗi thường gặp và cách khắc phục

| Hiện tượng | Nguyên nhân | Cách khắc phục |
| --- | --- | --- |
| Template có JSON báo lỗi khi render | {} bị coi là cú pháp biến | Đổi delimiter sang cặp ký tự khác |
| Mã Java bị lỗi khi dùng delimiter < > | Generic List<String> bị coi là placeholder | Chọn delimiter ít xuất hiện như « » |
| Prompt gửi đi còn nguyên {question} | Dùng NoOp renderer hoặc sai delimiter | Chọn renderer có xử lý template và truyền đúng map |
| Lỗi thiếu biến | Placeholder và tên khóa map không trùng nhau | Dùng ValidationMode.THROW và kiểm tra tên biến |
| Đã đổi renderer trên ChatClient nhưng RAG template vẫn lỗi | Advisor có template riêng | Cấu hình renderer trong template của Advisor |
| Prompt render được nhưng JSON trả về sai | Model không tuân thủ định dạng được yêu cầu | Parse và validate, cân nhắc structured output |
| Nội dung người dùng làm hỏng template | Nối input trực tiếp vào chuỗi mẫu | Truyền input dưới dạng giá trị biến |

Không nên dùng cách nhân đôi dấu ngoặc như {{ và }} theo thói quen từ một template engine khác nếu chưa xác minh hành vi của StringTemplate. Spring AI cho phép cấu hình delimiter rõ ràng; dùng đúng renderer sẽ dễ đọc và dễ kiểm thử hơn.

## 12. Quy trình chọn cách xử lý

Khi prompt chứa JSON, mã nguồn hoặc văn bản có nhiều dấu ngoặc, có thể quyết định theo trình tự:

1. Xác định phần nào là biến thực sự cần thay và phần nào là nội dung phải giữ nguyên.
2. Nếu template có nhiều {} literal, đổi delimiter của StTemplateRenderer.
3. Nếu chỉ một khối JSON/code phức tạp, cân nhắc truyền khối đó như một biến dữ liệu.
4. Nếu không có biến nào, dùng NoOpTemplateRenderer hoặc tạo message trực tiếp.
5. Nếu dùng ChatClient với Advisor, kiểm tra riêng renderer của Advisor.
6. Render và kiểm thử chuỗi cuối cùng trước khi gửi đến model.
7. Parse và validate đầu ra nếu ứng dụng yêu cầu JSON hoặc cấu trúc dữ liệu chính xác.

## 13. Tài liệu tham khảo

- [Spring AI Reference — Prompt API](https://docs.spring.io/spring-ai/reference/api/prompt.html): PromptTemplate, TemplateRenderer, StTemplateRenderer, delimiter tùy chỉnh và validation biến.
- [Spring AI Reference — ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): template variables, templateRenderer() và defaultTemplateRenderer().
- [Spring AI API — StTemplateRenderer.Builder](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/template/st/StTemplateRenderer.Builder.html): cấu hình delimiter và validation.
- [Spring AI API — ValidationMode](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/template/ValidationMode.html): các chế độ THROW, WARN và NONE.
- [StringTemplate 4 — Templates](https://github.com/antlr/stringtemplate4/blob/master/doc/templates.md): cú pháp template và cách escape delimiter của StringTemplate.

Các ví dụ API trong bài dựa trên tài liệu Spring AI 2.1.0. Với phiên bản khác, hãy kiểm tra package và phương thức tương ứng trước khi áp dụng.
