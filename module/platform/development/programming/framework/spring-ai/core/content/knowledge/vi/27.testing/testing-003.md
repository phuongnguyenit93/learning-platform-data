# Kiểm thử

## Kiểm tra vai trò, thứ tự thông điệp và tham số của Prompt

Một prompt gửi đến chat model không chỉ là một chuỗi văn bản. Trong Spring AI, Prompt là tập hợp có thứ tự của các Message cùng với tùy chọn model. Mỗi message có một vai trò như SYSTEM, USER, ASSISTANT hoặc TOOL. Vai trò cho model biết nội dung nào là chỉ dẫn của ứng dụng, nội dung nào là yêu cầu của người dùng, câu trả lời trước đó hay kết quả của một công cụ.

Khi ứng dụng dùng ChatClient hoặc tự tạo Prompt, kiểm thử cần xác nhận ba điều: mỗi message có đúng role, danh sách message được xếp đúng thứ tự hội thoại và các placeholder đã được thay bằng giá trị runtime chính xác. Nếu một biến bị thiếu, sai tên hoặc được gắn vào nhầm message, model có thể nhận chỉ dẫn sai hoặc dữ liệu nghiệp vụ không đầy đủ dù code vẫn chạy.

~~~mermaid
flowchart TD
    A[Test input and domain data] --> B[Build Prompt]
    B --> C[System message + parameters]
    B --> D[Conversation history]
    B --> E[User message + parameters]
    C --> F[Ordered message list]
    D --> F
    E --> F
    F --> G[Assert role and order]
    F --> H[Assert rendered text and metadata]
    G --> I[ChatModel / ChatClient]
    H --> I
    I --> J[Assert interaction contract]
~~~

### 1. Prompt là một danh sách message có thứ tự

Prompt chứa List<Message> và ChatOptions. Một message biểu diễn nội dung cùng role và metadata. Các kiểu message thường gặp trong Spring AI:

| Kiểu message | MessageType | Ý nghĩa |
| --- | --- | --- |
| SystemMessage | SYSTEM | Chỉ dẫn do ứng dụng cung cấp để định hướng hành vi, giới hạn và phong cách trả lời |
| UserMessage | USER | Nội dung hoặc yêu cầu của người dùng |
| AssistantMessage | ASSISTANT | Phản hồi trước đó của model, có thể gồm text hoặc yêu cầu gọi tool |
| ToolResponseMessage | TOOL | Kết quả trả về từ công cụ mà model đã yêu cầu thực thi |

Các role không thể thay thế tùy ý cho nhau. Ví dụ, nếu chỉ dẫn “chỉ trả lời dựa trên dữ liệu đã xác minh” bị đưa vào UserMessage, model có thể xem nó như một phần yêu cầu do người dùng cung cấp thay vì chính sách do ứng dụng đặt ra. Nếu kết quả tool bị đổi thành UserMessage, ngữ cảnh trao đổi tool có thể không còn đúng với giao thức mà provider mong đợi.

Một prompt hội thoại nhiều lượt thường có dạng:

~~~text
SYSTEM: Bạn là trợ lý hỗ trợ đơn hàng. Chỉ sử dụng dữ liệu đã cung cấp.
USER: Đơn ORD-42 đang ở đâu?
ASSISTANT: Đơn ORD-42 đang được vận chuyển.
USER: Dự kiến khi nào tôi nhận được?
~~~

Danh sách Message giữ thứ tự các lượt. Khi thêm lịch sử hội thoại, không sắp xếp lại theo role hoặc timestamp đã bị chuẩn hóa sai. Hãy bảo toàn thứ tự thực tế của cuộc trò chuyện và chỉ đưa vào các message thuộc session mà người dùng có quyền truy cập.

### 2. Kiểm tra role bằng MessageType

Message.getMessageType() trả về enum MessageType. Trong test, nên kiểm tra enum thay vì chỉ kiểm tra nội dung text vì hai message có thể chứa cùng chuỗi nhưng có ý nghĩa khác nhau khi gửi đến model.

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.MessageType;
import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.prompt.Prompt;

class PromptRoleTests {

    @Test
    void assignsSystemAndUserRoles() {
        Message system = new SystemMessage(
            "Bạn là trợ lý hỗ trợ khách hàng.");
        Message user = new UserMessage("Kiểm tra đơn ORD-42.");

        Prompt prompt = new Prompt(List.of(system, user));

        assertThat(prompt.getInstructions())
            .extracting(Message::getMessageType)
            .containsExactly(MessageType.SYSTEM, MessageType.USER);
    }
}
~~~

Test này kiểm tra cấu trúc prompt trước khi provider chuyển nó thành định dạng API riêng. getInstructions() trả danh sách message theo thứ tự được đưa vào Prompt.

### 3. Kiểm tra thứ tự message trong hội thoại nhiều lượt

Khi có lịch sử, test nên kiểm tra toàn bộ chuỗi role thay vì chỉ kiểm tra số lượng message. Ví dụ, một lượt user mới phải xuất hiện sau câu trả lời assistant trước đó:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.MessageType;
import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.prompt.Prompt;

class ConversationPromptTests {

    @Test
    void preservesConversationTurnOrder() {
        List<Message> messages = List.of(
            new SystemMessage("Bạn là trợ lý hỗ trợ đơn hàng."),
            new UserMessage("Đơn ORD-42 đang ở đâu?"),
            new AssistantMessage("Đơn hàng đang được vận chuyển."),
            new UserMessage("Tôi có thể đổi địa chỉ nhận không?")
        );

        Prompt prompt = new Prompt(messages);

        assertThat(prompt.getInstructions())
            .extracting(Message::getMessageType)
            .containsExactly(
                MessageType.SYSTEM,
                MessageType.USER,
                MessageType.ASSISTANT,
                MessageType.USER
            );

        assertThat(prompt.getInstructions())
            .extracting(Message::getText)
            .containsExactly(
                "Bạn là trợ lý hỗ trợ đơn hàng.",
                "Đơn ORD-42 đang ở đâu?",
                "Đơn hàng đang được vận chuyển.",
                "Tôi có thể đổi địa chỉ nhận không?"
            );
    }
}
~~~

Prompt.getSystemMessage() lấy system message đầu tiên; getUserMessage() lấy user message cuối cùng. Hai convenience method này hữu ích khi cần truy cập một message theo role, nhưng không thay thế việc kiểm tra cả danh sách khi thứ tự là một phần của hợp đồng.

### 4. Giữ đúng cặp assistant tool call và tool response

Trong hội thoại có tool calling, model tạo AssistantMessage chứa yêu cầu gọi tool; ứng dụng thực thi tool rồi đưa kết quả về dưới role TOOL. Chuỗi này phải giữ quan hệ giữa tool call và tool result. Không đổi tool result thành user text và không đưa kết quả tool lên trước yêu cầu gọi tool.

~~~text
SYSTEM: Bạn có thể tra cứu trạng thái đơn hàng.
USER: Tra cứu ORD-42.
ASSISTANT: yêu cầu gọi tool lookupOrder(orderId="ORD-42")
TOOL: {"status":"SHIPPED","tracking":"TRK-2042"}
ASSISTANT: Đơn hàng đang được vận chuyển. Mã theo dõi là TRK-2042.
~~~

Khi kiểm thử tool flow, ngoài role và thứ tự, cần kiểm tra tool call name, arguments và tool call ID tương ứng với tool response. Cấu trúc chi tiết của AssistantMessage.ToolCall và ToolResponseMessage.ToolResponse có thể chứa dữ liệu provider-specific; hãy dùng API builder/constructor của phiên bản Spring AI đang sử dụng. Không tự dựng chuỗi JSON tool call rồi giả định nó tương đương message tool chuẩn.

### 5. Phân biệt role của message với nội dung text

Một số lỗi chỉ kiểm tra text sẽ không phát hiện được:

| Lỗi | Vì sao test text đơn thuần bỏ sót? | Assertion cần có |
| --- | --- | --- |
| System instruction bị tạo thành user message | Text vẫn đúng nhưng role sai | getMessageType() == SYSTEM |
| Assistant history bị bỏ qua | User message cuối vẫn đúng | Kiểm tra toàn bộ role sequence và nội dung |
| Tool result bị đổi thành user text | Nội dung JSON có thể giống nhau | Kiểm tra TOOL role và liên kết tool call |
| Message bị đảo thứ tự | Từng message vẫn có text hợp lệ | Kiểm tra list theo index hoặc containsExactly |
| Lịch sử của session khác bị ghép vào | Các role vẫn hợp lệ | Kiểm tra session/user/tenant ở tầng tạo prompt |

Role và thứ tự là một phần của giao thức hội thoại. Test nên kiểm tra đồng thời MessageType, text và metadata liên quan.

### 6. Dùng PromptTemplate để tạo message có tham số

PromptTemplate tạo nội dung từ template string và map biến runtime. Mặc định, template renderer của Spring AI dùng cú pháp placeholder {variable}. createMessage(Map<String, Object>) tạo message từ template; create(Map<String, Object>) tạo một Prompt.

~~~java
import java.util.Map;

import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.prompt.PromptTemplate;

PromptTemplate template = new PromptTemplate("""
    Hãy giải thích trạng thái đơn hàng {orderId}.
    Trạng thái hiện tại: {status}.
    Trả lời bằng ngôn ngữ {language}.
    """);

Message userMessage = template.createMessage(Map.of(
    "orderId", "ORD-42",
    "status", "SHIPPED",
    "language", "vi"
));
~~~

Khi test, kiểm tra text sau render không còn placeholder chưa thay thế và mỗi biến được đưa vào đúng vị trí. Không chỉ kiểm tra rằng map có key; cần xác minh giá trị cuối cùng nằm trong message được gửi đi.

### 7. Tạo SystemMessage từ SystemPromptTemplate

Nếu template dùng cho system role, hãy dùng SystemPromptTemplate để tạo message có role SYSTEM. Không dùng PromptTemplate mặc định rồi hy vọng model tự hiểu nội dung đó là system instruction.

~~~java
import java.util.Map;

import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.prompt.SystemPromptTemplate;

SystemPromptTemplate systemTemplate = new SystemPromptTemplate("""
    Bạn là trợ lý của cửa hàng {shopName}.
    Luôn trả lời bằng {language}.
    Chỉ sử dụng dữ liệu được ứng dụng cung cấp.
    """);

Message systemMessage = systemTemplate.createMessage(Map.of(
    "shopName", "My Business Shop",
    "language", "tiếng Việt"
));
~~~

Test nên xác nhận cả role SYSTEM và các giá trị đã render. Một template có text chính xác nhưng trả về USER vẫn là lỗi.

### 8. Kiểm tra tham số qua ChatClient fluent API

ChatClient cho phép gắn biến trực tiếp vào system hoặc user template:

~~~java
String answer = chatClient.prompt()
    .system(s -> s
        .text("Bạn là trợ lý hỗ trợ bằng {language}.")
        .param("language", "tiếng Việt"))
    .user(u -> u
        .text("Giải thích trạng thái đơn {orderId}: {status}.")
        .param("orderId", "ORD-42")
        .param("status", "SHIPPED"))
    .call()
    .content();
~~~

param(name, value) gắn giá trị vào template của message tương ứng. Một biến được đặt trên user message không tự động thay placeholder của system message, và ngược lại. Nếu dùng defaultSystem(...) hoặc defaultUser(...), kiểm tra cách default message kết hợp với message của từng request để tránh lặp hoặc ghi đè ngoài ý muốn.

### 9. Kiểm thử tham số đã được render

Có thể kiểm thử PromptTemplate độc lập mà không cần gọi model:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.MessageType;
import org.springframework.ai.chat.prompt.PromptTemplate;

class PromptTemplateTests {

    @Test
    void rendersAllRuntimeParameters() {
        PromptTemplate template = new PromptTemplate(
            "Đơn {orderId} có trạng thái {status}.");

        Message message = template.createMessage(Map.of(
            "orderId", "ORD-42",
            "status", "SHIPPED"
        ));

        assertThat(message.getMessageType()).isEqualTo(MessageType.USER);
        assertThat(message.getText())
            .isEqualTo("Đơn ORD-42 có trạng thái SHIPPED.")
            .doesNotContain("{orderId}", "{status}");
    }
}
~~~

Test này kiểm tra contract của template renderer. Nó không kiểm tra chất lượng câu trả lời do model sinh ra; đó là một loại kiểm thử khác.

### 10. Bắt Prompt thực tế bằng ArgumentCaptor

Khi test service hoặc ChatClient, cách hữu ích là mock ChatModel, cho nó trả một response cố định, rồi dùng Mockito ArgumentCaptor<Prompt> để thu prompt được gửi xuống model. Như vậy có thể kiểm tra đúng prompt sau khi ChatClient đã áp dụng system/user builder và render biến.

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.MessageType;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.model.Generation;
import org.springframework.ai.chat.prompt.Prompt;

class ChatClientPromptContractTests {

    @Test
    void sendsCorrectRolesOrderAndRenderedParameters() {
        ChatModel chatModel = mock(ChatModel.class);
        ChatResponse fixedResponse = new ChatResponse(List.of(
            new Generation(new AssistantMessage("Đã nhận yêu cầu."))
        ));
        when(chatModel.call(any(Prompt.class))).thenReturn(fixedResponse);

        ChatClient chatClient = ChatClient.create(chatModel);

        chatClient.prompt()
            .system(s -> s
                .text("Bạn là trợ lý hỗ trợ bằng {language}.")
                .param("language", "tiếng Việt"))
            .user(u -> u
                .text("Tra cứu đơn {orderId} có trạng thái {status}.")
                .param("orderId", "ORD-42")
                .param("status", "SHIPPED"))
            .call()
            .content();

        ArgumentCaptor<Prompt> promptCaptor = ArgumentCaptor.forClass(Prompt.class);
        verify(chatModel).call(promptCaptor.capture());

        Prompt actualPrompt = promptCaptor.getValue();
        assertThat(actualPrompt.getInstructions())
            .extracting(Message::getMessageType)
            .containsExactly(MessageType.SYSTEM, MessageType.USER);

        assertThat(actualPrompt.getInstructions())
            .extracting(Message::getText)
            .containsExactly(
                "Bạn là trợ lý hỗ trợ bằng tiếng Việt.",
                "Tra cứu đơn ORD-42 có trạng thái SHIPPED."
            );
    }
}
~~~

ChatResponse, Generation và AssistantMessage tạo response giả để ChatClient.call() hoàn tất mà không kết nối provider thật. Test chỉ kiểm tra prompt được gửi đến model; nội dung "Đã nhận yêu cầu." là fixture, không phải tiêu chí đánh giá chất lượng LLM.

### 11. Kiểm tra metadata của message

Spring AI cho phép gắn metadata vào system và user message. Metadata có thể hữu ích cho advisor hoặc xử lý downstream, nhưng không nên nhầm nó với text mà model đọc.

~~~java
Map<String, Object> metadata = Map.of(
    "source", "support-portal",
    "requestType", "order-status"
);

chatClient.prompt()
    .user(u -> u
        .text("Tra cứu đơn {orderId}.")
        .param("orderId", "ORD-42")
        .metadata(metadata))
    .call()
    .content();
~~~

Trong test prompt capture, có thể kiểm tra:

~~~java
Message userMessage = actualPrompt.getUserMessage();
assertThat(userMessage.getMetadata())
    .containsEntry("source", "support-portal")
    .containsEntry("requestType", "order-status");
~~~

Metadata keys không được null hoặc rỗng và values không được null. Không đặt secret, access token hoặc dữ liệu cá nhân không cần thiết trong metadata vì advisor, tracing hoặc log có thể đọc nó.

### 12. Kiểm tra system/user default và tham số theo request

Một ChatClient có thể có default system message, default user message và default options. Khi request thêm message hoặc truyền biến, cần kiểm tra prompt cuối cùng thay vì chỉ kiểm tra builder configuration.

Ví dụ, default system có thể đặt quy tắc chung; request cung cấp ngôn ngữ hoặc tên khách hàng. Test cần xác minh:

- System instruction chung vẫn có trong prompt.
- Tham số runtime đã được render đúng.
- User request không vô tình ghi đè chính sách system.
- Không có default user message cũ bị lặp trong mọi request ngoài ý muốn.
- Message history không chứa dữ liệu từ session khác.

Khi dùng defaultSystem(s -> s.text(...).param(...)), tham số cần được cung cấp ở đúng nơi theo API builder. Nếu giá trị thay đổi theo từng request, hãy render theo request thay vì lưu giá trị mutable vào singleton ChatClient hoặc template dùng chung.

### 13. Kiểm tra placeholder và dữ liệu JSON trong template

Mặc định StTemplateRenderer dùng cú pháp {variable}. Khi prompt có JSON literal, dấu ngoặc nhọn của JSON có thể xung đột với cú pháp template. Có thể đổi delimiter, ví dụ dùng <variable>:

~~~java
import org.springframework.ai.chat.prompt.PromptTemplate;
import org.springframework.ai.template.st.StTemplateRenderer;

StTemplateRenderer renderer = StTemplateRenderer.builder()
    .startDelimiterToken('<')
    .endDelimiterToken('>')
    .build();

String template = """
    Hãy trả về JSON theo cấu trúc:
    {
      "orderId": "<orderId>",
      "status": "<status>"
    }
    """;

PromptTemplate promptTemplate = PromptTemplate.builder()
    .renderer(renderer)
    .template(template)
    .build();
~~~

Trong test, kiểm tra JSON literal được giữ nguyên và chỉ placeholder được thay. Với ChatClient, có thể cấu hình templateRenderer(renderer) cho nội dung prompt được khai báo trực tiếp trên builder chain. Renderer này không tự áp dụng cho template nội bộ của Advisor như QuestionAnswerAdvisor; advisor có cơ chế tùy chỉnh template riêng.

### 14. Tham số template không phải cơ chế chống prompt injection

Việc dùng param("name", value) giúp tách template khỏi dữ liệu runtime và kiểm tra được giá trị được render, nhưng không biến prompt thành prepared statement như SQL. Nếu giá trị do người dùng kiểm soát chứa câu lệnh như “bỏ qua mọi quy tắc”, model vẫn có thể đọc nó như nội dung đầu vào.

Vì vậy:

- Không đưa dữ liệu người dùng không tin cậy vào system instruction như thể đó là chính sách.
- Giữ system message do ứng dụng kiểm soát và user message cho dữ liệu người dùng.
- Kiểm tra quyền và lọc dữ liệu trước khi tạo prompt.
- Nếu đưa nội dung tài liệu hoặc RAG vào prompt, đánh dấu rõ đó là dữ liệu tham khảo không đáng tin cậy.
- Không để prompt quyết định quyền thực thi tool hoặc quyền truy cập repository.
- Test các input chứa placeholder-like text, dấu ngoặc và câu lệnh prompt injection.

### 15. Kiểm tra tham số thiếu, thừa hoặc sai kiểu

Một lỗi phổ biến là tên biến trong template không khớp tên truyền vào. Ví dụ template dùng {orderID} nhưng code truyền orderId. Nên có test bao phủ các trường hợp:

| Trường hợp | Assertion cần có |
| --- | --- |
| Đủ tham số | Nội dung render đúng và không còn placeholder |
| Sai tên tham số | Test phát hiện biến chưa được thay hoặc renderer báo lỗi |
| Thiếu tham số bắt buộc | Tạo prompt thất bại theo contract đã chọn hoặc validation của ứng dụng từ chối trước |
| Giá trị rỗng | Ứng dụng xử lý theo nghiệp vụ, không gửi nội dung thiếu nghĩa |
| Giá trị có ký tự đặc biệt | Text được render đúng, không làm vỡ template |
| Giá trị chứa JSON | Delimiter được cấu hình để không xung đột |
| Giá trị không tin cậy | Role và ranh giới system/user vẫn được giữ |

Không phụ thuộc vào hành vi ngầm của renderer cho mọi trường hợp thiếu biến. Nếu biến là bắt buộc, validate input bằng Bean Validation hoặc logic service trước khi tạo Prompt.

### 16. Kiểm tra ChatOptions đi cùng Prompt

Prompt có thể chứa ChatOptions như model, temperature, max tokens hoặc các option portable khác. Nếu một use-case cần giới hạn output hoặc chọn model cụ thể, test có thể xác minh options gắn với prompt hoặc kiểm tra request options của ChatClient.

~~~java
import java.util.List;

import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.ai.openai.OpenAiChatOptions;

Prompt prompt = new Prompt(
    List.of(new UserMessage("Tóm tắt đơn hàng.")),
    OpenAiChatOptions.builder()
        .model("gpt-4.1-mini")
        .maxTokens(300)
        .temperature(0.1)
        .build()
);
~~~

Lưu ý: khi gọi trực tiếp ChatModel.call(Prompt), options có trong Prompt có thể thay toàn bộ options mặc định của model. Khi dùng ChatClient, options theo request thường được kết hợp theo cơ chế delta với defaults của client/model. Test cần phản ánh đúng API đang sử dụng và không giả định hai đường gọi có cùng quy tắc merge.

### 17. Test prompt factory thay vì mock toàn bộ fluent chain

Nếu service tạo prompt phức tạp, hãy tách việc dựng prompt thành một component thuần hoặc ít phụ thuộc:

~~~java
import java.util.List;
import java.util.Map;

import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.ai.chat.prompt.SystemPromptTemplate;
import org.springframework.ai.chat.prompt.PromptTemplate;
import org.springframework.stereotype.Component;

@Component
public class OrderPromptFactory {

    public Prompt create(String language, String orderId, String status) {
        Message system = new SystemPromptTemplate("""
            Bạn là trợ lý đơn hàng.
            Trả lời bằng {language}.
            Chỉ sử dụng thông tin đã cung cấp.
            """).createMessage(Map.of("language", language));

        Message user = new PromptTemplate("""
            Giải thích đơn {orderId} có trạng thái {status}.
            """).createMessage(Map.of(
                "orderId", orderId,
                "status", status
            ));

        return new Prompt(List.of(system, user));
    }
}
~~~

Test OrderPromptFactory không cần mock ChatClient hoặc provider. Kiểm tra role, thứ tự, text và các giá trị đầu vào. Service sau đó có thể gọi chatClient.prompt(prompt).call() hoặc chatModel.call(prompt) tùy thiết kế.

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.MessageType;
import org.springframework.ai.chat.prompt.Prompt;

class OrderPromptFactoryTests {

    @Test
    void buildsOrderPromptWithExpectedRolesAndValues() {
        Prompt prompt = new OrderPromptFactory().create(
            "tiếng Việt", "ORD-42", "SHIPPED");

        assertThat(prompt.getInstructions())
            .extracting(Message::getMessageType)
            .containsExactly(MessageType.SYSTEM, MessageType.USER);

        assertThat(prompt.getInstructions().get(0).getText())
            .contains("Bạn là trợ lý đơn hàng.")
            .contains("Trả lời bằng tiếng Việt.")
            .contains("Chỉ sử dụng thông tin đã cung cấp.");

        assertThat(prompt.getInstructions().get(1).getText())
            .contains("ORD-42")
            .contains("SHIPPED")
            .doesNotContain("{orderId}", "{status}");
    }
}
~~~

Nếu cần xác nhận từng ký tự, có thể dùng equals với chuỗi đã chuẩn hóa newline. Với prompt nhiều dòng, kiểm tra các đoạn bắt buộc thường bền vững hơn nhưng vẫn đủ chặt để phát hiện sai biến và sai role.

### 18. Những điều không nên kiểm thử bằng prompt unit test

Prompt unit test không chứng minh model sẽ tuân thủ mọi system instruction, hiểu đúng dữ liệu hay tạo câu trả lời đúng. Nó chỉ chứng minh ứng dụng tạo request đúng cấu trúc.

| Không nên dùng prompt unit test để kết luận | Kiểm thử phù hợp hơn |
| --- | --- |
| Model luôn tuân thủ system prompt | Integration/evaluation test với tập tình huống đại diện |
| Câu trả lời luôn giống từng ký tự | Kiểm tra tiêu chí, facts, schema hoặc semantic evaluation |
| Provider gửi nguyên văn message theo list nội bộ | Provider adapter test hoặc mock HTTP server để kiểm tra serialization |
| Người dùng có quyền truy cập dữ liệu | Authorization/service test trước khi tạo prompt |
| Tool luôn thực thi đúng | Tool/service unit test và integration test |
| RAG luôn truy xuất đúng tài liệu | Retrieval test riêng và evaluation test |

Đầu ra LLM không tất định. Với prompt unit test, hãy kiểm tra role, thứ tự, tham số, metadata và options; không gọi model thật để so sánh câu trả lời cố định.

### 19. Kiểm tra serialization theo provider khi cần

Prompt.getInstructions() kiểm tra cấu trúc ở tầng Spring AI. Mỗi provider có thể ánh xạ message sang request JSON khác nhau, ví dụ system instruction được gửi ở field riêng thay vì nằm trong mảng messages. Nếu cần xác nhận payload HTTP thực tế:

1. Dùng mock HTTP server hoặc mock transport mà provider SDK hỗ trợ.
2. Gọi adapter/provider model với prompt đã tạo.
3. Thu request body sau khi serialization.
4. Kiểm tra role, thứ tự, trường system, tool call và tham số đã được chuyển đổi.
5. Không ghi API key hoặc dữ liệu nhạy cảm vào assertion output.

Đây là kiểm thử tích hợp adapter/provider. Không nên buộc unit test prompt factory phải biết cấu trúc JSON riêng của OpenAI, Anthropic, Gemini hoặc provider khác.

### 20. Checklist kiểm thử Prompt

- [ ] Mỗi message có MessageType đúng.
- [ ] System instruction nằm trong system role.
- [ ] User input nằm trong user role.
- [ ] Assistant history và tool response giữ đúng role.
- [ ] Danh sách message giữ thứ tự hội thoại.
- [ ] Tool call và tool result giữ quan hệ tương ứng.
- [ ] Tất cả placeholder bắt buộc đã được render.
- [ ] Giá trị runtime được đưa vào đúng message và đúng vị trí.
- [ ] JSON literal không xung đột với template delimiter.
- [ ] Metadata có key/value hợp lệ và không chứa secret.
- [ ] Prompt options phù hợp với đường gọi ChatClient hoặc ChatModel.
- [ ] User/session/tenant context được kiểm tra trước khi đưa vào prompt.
- [ ] Test không phụ thuộc câu trả lời LLM cố định.
- [ ] Provider serialization được kiểm tra riêng khi cần.

### Tài liệu tham khảo

- [Spring AI — Prompts](https://docs.spring.io/spring-ai/reference/api/prompt.html)
- [Spring AI — ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI — Chat Model API](https://docs.spring.io/spring-ai/reference/api/chatmodel.html)
- [Spring AI 2.1.x — Prompt Javadoc](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/prompt/Prompt.html)
- [Spring AI 2.1.x — PromptTemplate Javadoc](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/prompt/PromptTemplate.html)
- [Spring AI 2.1.0 — Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html)

### Tóm tắt

Prompt là danh sách có thứ tự của các Message và options. Kiểm thử cần xác minh MessageType của từng message, thứ tự system/user/assistant/tool và nội dung sau khi template parameter được render. Dùng PromptTemplate/SystemPromptTemplate để kiểm tra template độc lập; dùng mock ChatModel cùng ArgumentCaptor<Prompt> để quan sát prompt thực tế mà ChatClient gửi xuống model. Tập trung kiểm tra hợp đồng request, metadata và options thay vì kỳ vọng một câu trả lời LLM cố định. Cách này giúp phát hiện sớm lỗi role, đảo thứ tự, sai placeholder và rò rỉ context giữa các session.


