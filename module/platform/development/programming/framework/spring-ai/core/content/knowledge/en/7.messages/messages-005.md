# ToolResponseMessage và vị trí trong luồng gọi công cụ

Khi mô hình yêu cầu ứng dụng gọi một công cụ (tool), kết quả của thao tác đó cần được gửi trở lại mô hình theo đúng vai trò và đúng lượt gọi. Trong Spring AI, `ToolResponseMessage` biểu diễn phần kết quả này trong lịch sử hội thoại. Nó cho mô hình biết công cụ đã trả về dữ liệu gì để mô hình có thể tiếp tục xử lý yêu cầu và tạo câu trả lời cuối cùng.

`ToolResponseMessage` là một message trong giao thức hội thoại, không phải bản thân công cụ, không phải yêu cầu gọi công cụ và cũng không phải câu trả lời cuối cùng cho người dùng. Phân biệt được ba phần `AssistantMessage`, thao tác thực thi tool ở backend và `ToolResponseMessage` giúp xây dựng luồng tool calling đúng thứ tự, giữ được liên kết giữa yêu cầu và kết quả, đồng thời kiểm soát được quyền thực thi.

Các ví dụ Java trong bài dùng API tool calling của Spring AI 1.1.x. Một số API và cách tổ chức vòng lặp tool đã thay đổi giữa các dòng 1.x và 2.x; phần cuối bài nêu rõ điểm cần kiểm tra khi nâng cấp.

## 1. Ba loại message trong một lượt tool calling

Trong hội thoại thông thường, ứng dụng thường gửi `SystemMessage` và `UserMessage`, sau đó nhận `AssistantMessage`. Khi có tool calling, lịch sử có thêm một message mang kết quả công cụ.

| Message | Ai tạo | Vai trò trong luồng |
|---|---|---|
| `UserMessage` | Ứng dụng từ nội dung người dùng | Nêu yêu cầu cần giải quyết |
| `AssistantMessage` có tool call | Mô hình | Yêu cầu gọi một hoặc nhiều tool, kèm tên và đối số |
| `ToolResponseMessage` | Spring AI sau khi backend thực thi tool, hoặc bộ điều phối tùy chỉnh | Trả kết quả tool về hội thoại để mô hình đọc |
| `AssistantMessage` cuối | Mô hình | Tổng hợp kết quả và trả lời người dùng |

Ví dụ người dùng hỏi: “Đơn hàng DH-2048 đang ở trạng thái nào?”. Mô hình có thể trả về yêu cầu gọi `lookupOrder` với đối số `orderId = DH-2048`. Backend xác thực quyền xem đơn hàng, truy vấn hệ thống đơn hàng và nhận kết quả `SHIPPED`. Kết quả được đóng gói thành `ToolResponseMessage`, sau đó gửi lại mô hình. Mô hình dùng kết quả này để trả lời “Đơn hàng DH-2048 đang được vận chuyển”.

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant A as Ứng dụng Spring Boot
    participant M as Mô hình AI
    participant T as Tool / Backend service
    U->>A: Hỏi trạng thái đơn hàng
    A->>M: UserMessage + tool definitions
    M-->>A: AssistantMessage chứa tool call
    A->>A: Kiểm tra tên tool, đối số và quyền truy cập
    A->>T: Thực thi lookupOrder(DH-2048)
    T-->>A: Kết quả SHIPPED
    A->>M: ToolResponseMessage gắn với tool call
    M-->>A: AssistantMessage trả lời cuối
    A-->>U: Trạng thái đơn hàng
```

Điểm quan trọng là mô hình chỉ đề xuất tên tool và đối số. Chính ứng dụng hoặc thành phần điều phối trong Spring AI mới thực thi phương thức Java hoặc gọi dịch vụ backend. Sau khi có kết quả, `ToolResponseMessage` cho mô hình biết yêu cầu công cụ đã được xử lý ra sao.

## 2. ToolResponseMessage là gì?

`ToolResponseMessage` nằm trong package `org.springframework.ai.chat.messages` và triển khai `Message`. Loại message của nó là `MessageType.TOOL`. Trong Spring AI 1.x, nó chứa danh sách `ToolResponseMessage.ToolResponse`; mỗi phần tử biểu diễn một kết quả tool với ba trường chính:

- `id`: mã định danh của lần gọi tool, cần khớp với ID do mô hình trả về trong tool call tương ứng.
- `name`: tên tool đã được gọi, ví dụ `lookupOrder`.
- `responseData`: dữ liệu kết quả đã được chuyển thành chuỗi để gửi lại mô hình, thường là văn bản hoặc JSON.

Một `ToolResponseMessage` có thể mang nhiều kết quả, chẳng hạn khi mô hình yêu cầu gọi nhiều tool trong cùng một lượt. Thứ tự và ID của từng kết quả cần được giữ đúng để provider có thể ghép phản hồi với các tool call ban đầu.

Ví dụ biểu diễn một message chứa kết quả truy vấn đơn hàng:

```java
import java.util.List;

import org.springframework.ai.chat.messages.ToolResponseMessage;

ToolResponseMessage toolResponseMessage = ToolResponseMessage.builder()
    .responses(List.of(
        new ToolResponseMessage.ToolResponse(
            "call_8f31",
            "lookupOrder",
            """
            {"orderId":"DH-2048","status":"SHIPPED"}
            """
        )
    ))
    .build();
```

Đây là cách tạo message minh họa cho API builder ở dòng Spring AI 1.1.x. Trong luồng thực tế, nên để `ToolCallingManager` tạo và đặt message vào lịch sử hội thoại để ID, tên tool và thứ tự kết quả được đồng bộ với yêu cầu mà mô hình đã phát ra. Không tự tạo ID mới hoặc ghép kết quả của một lần gọi vào một tool call khác.

`ToolResponseMessage` không tự thực hiện truy vấn, không xác nhận dữ liệu là đúng và không tự gửi request đến mô hình. Nó chỉ biểu diễn kết quả đã có trong lịch sử hội thoại. Backend vẫn phải thực hiện công việc và kiểm tra kết quả trước khi đưa message vào lượt tiếp theo.

## 3. ToolResponseMessage nằm ở đâu trong vòng đời gọi công cụ?

Một vòng tool calling đầy đủ thường có các bước:

1. Ứng dụng gửi prompt cùng định nghĩa tool. Định nghĩa gồm tên, mô tả và schema đối số để mô hình biết khả năng nào có thể yêu cầu.
2. Mô hình trả về `AssistantMessage` có một hoặc nhiều tool call. Mỗi tool call có ID, tên và đối số.
3. Bộ điều phối tìm tool tương ứng và chuyển đối số thành dữ liệu đầu vào cho phương thức hoặc callback.
4. Backend kiểm tra quyền, thực thi tool và thu kết quả.
5. Kết quả được chuyển đổi thành định dạng phù hợp và đóng gói trong `ToolResponseMessage`.
6. Ứng dụng gửi lịch sử có chứa cả tool call của assistant và tool response về mô hình.
7. Mô hình đọc kết quả, có thể tiếp tục yêu cầu tool khác hoặc tạo câu trả lời cuối cùng.

`ToolResponseMessage` nằm ở bước 5 và 6. Nó nối kết quả thực thi ở backend với lượt suy luận tiếp theo của mô hình.

Nếu mô hình yêu cầu nhiều tool, mỗi tool response phải khớp với một tool call tương ứng. Ứng dụng không nên chỉ giữ kết quả cuối cùng rồi bỏ những tool call còn lại, vì mô hình sẽ không có đủ lịch sử để hiểu các thao tác nào đã hoàn thành.

## 4. Để Spring AI quản lý vòng gọi tool bằng ChatClient

Với đa số ứng dụng, cách đơn giản là khai báo tool và truyền tool cho `ChatClient`. Spring AI điều phối việc gửi định nghĩa, nhận tool call, gọi phương thức và gửi kết quả lại mô hình. Các message nội bộ như `ToolResponseMessage` thường không được trả trực tiếp trong kết quả `.content()`.

Ví dụ khai báo tool tra cứu đơn hàng:

```java
package com.example.ai.tools;

import com.example.orders.OrderService;
import com.example.orders.OrderStatusView;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Component;

@Component
public class OrderTools {

    private final OrderService orderService;

    public OrderTools(OrderService orderService) {
        this.orderService = orderService;
    }

    @Tool(description = "Tra cứu trạng thái một đơn hàng mà người dùng hiện tại được phép xem")
    public OrderStatusView lookupOrder(
            @ToolParam(description = "Mã đơn hàng cần tra cứu") String orderId) {
        return orderService.findStatusForCurrentUser(orderId);
    }
}
```

Service gọi mô hình và cung cấp tool:

```java
package com.example.ai;

import com.example.ai.tools.OrderTools;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
public class OrderAssistant {

    private final ChatClient chatClient;
    private final OrderTools orderTools;

    public OrderAssistant(ChatClient.Builder builder, OrderTools orderTools) {
        this.chatClient = builder.build();
        this.orderTools = orderTools;
    }

    public String ask(String question) {
        return chatClient.prompt()
            .system("""
                Bạn là trợ lý đơn hàng.
                Chỉ cung cấp thông tin đơn hàng có trong kết quả công cụ.
                Nếu không tìm thấy hoặc người dùng không có quyền xem, hãy nói rõ.
                """)
            .user(question)
            .tools(orderTools)
            .call()
            .content();
    }
}
```

Trong ví dụ, `ChatClient` quản lý chu trình gọi tool và trả về nội dung assistant cuối cùng. Ứng dụng không cần tự tạo `ToolResponseMessage`. Nếu muốn quan sát các message nội bộ, cần dùng cơ chế điều phối có kiểm soát hoặc instrumentation phù hợp thay vì giả định `.content()` chứa toàn bộ transcript.

Phương thức `findStatusForCurrentUser` đại diện cho một service đã áp dụng quyền truy cập. Mô hình không được tự quyết định user nào có quyền xem đơn hàng; danh tính và tenant phải được backend lấy từ security context đáng tin cậy.

## 5. Kiểm soát vòng lặp thủ công bằng ToolCallingManager

Khi cần can thiệp vào từng bước — ví dụ cần ghi audit, xin xác nhận trước khi thực thi hoặc lưu toàn bộ transcript — có thể tắt thực thi tool nội bộ và dùng `ToolCallingManager`.

Ví dụ dưới đây theo API Spring AI 1.1.x. Ứng dụng đăng ký tool callback, nhận response từ model, thực thi tool bằng manager và dùng `conversationHistory()` để tạo prompt kế tiếp:

```java
import java.util.List;

import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.ChatOptions;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.ai.model.tool.ToolCallingChatOptions;
import org.springframework.ai.model.tool.ToolCallingManager;
import org.springframework.ai.model.tool.ToolExecutionResult;
import org.springframework.ai.tool.ToolCallbacks;

public class ManualToolConversation {

    private final ChatModel chatModel;
    private final ToolCallingManager toolCallingManager;
    private final OrderTools orderTools;

    public ManualToolConversation(
            ChatModel chatModel,
            ToolCallingManager toolCallingManager,
            OrderTools orderTools) {
        this.chatModel = chatModel;
        this.toolCallingManager = toolCallingManager;
        this.orderTools = orderTools;
    }

    public String ask(String question) {
        ChatOptions options = ToolCallingChatOptions.builder()
            .toolCallbacks(ToolCallbacks.from(orderTools))
            .internalToolExecutionEnabled(false)
            .build();

        Prompt prompt = new Prompt(List.of(
            new SystemMessage("Trả lời dựa trên dữ liệu đơn hàng được truy xuất."),
            new UserMessage(question)
        ), options);

        ChatResponse response = chatModel.call(prompt);

        while (response.hasToolCalls()) {
            ToolExecutionResult result =
                toolCallingManager.executeToolCalls(prompt, response);

            if (result.returnDirect()) {
                return "Tool đã trả kết quả trực tiếp.";
            }

            prompt = new Prompt(result.conversationHistory(), options);
            response = chatModel.call(prompt);
        }

        return response.getResult().getOutput().getText();
    }
}
```

`ToolCallingManager.executeToolCalls(...)` xử lý các tool call trong `ChatResponse` và trả về `ToolExecutionResult`. `conversationHistory()` chứa lịch sử đã cập nhật, bao gồm message assistant có yêu cầu tool và message phản hồi tool. Trong lịch sử đó, kết quả được biểu diễn bằng `ToolResponseMessage`.

Ví dụ trên minh họa cách điều phối. Trong ứng dụng thực tế, cần xử lý `returnDirect()` bằng cách trả kết quả tương ứng của tool theo hợp đồng API; không nên trả một chuỗi thông báo cố định như trong ví dụ rút gọn. Cũng cần xử lý trường hợp model trả response rỗng, tool lỗi, số vòng lặp vượt giới hạn và yêu cầu cần xác nhận của con người.

## 6. Đọc ToolResponseMessage trong conversation history

Khi dùng vòng lặp thủ công, có thể kiểm tra lịch sử để hiểu tool nào đã được gọi và dữ liệu nào đã được trả về. Ví dụ:

```java
import java.util.List;

import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.ToolResponseMessage;

List<Message> history = result.conversationHistory();

for (Message message : history) {
    if (message instanceof ToolResponseMessage toolMessage) {
        for (ToolResponseMessage.ToolResponse toolResponse
                : toolMessage.getResponses()) {
            System.out.printf(
                "Tool id=%s, name=%s, result=%s%n",
                toolResponse.id(),
                toolResponse.name(),
                toolResponse.responseData());
        }
    }
}
```

Đoạn mã này phù hợp cho kiểm tra trong môi trường phát triển. Khi ghi log production, không nên in toàn bộ `responseData` nếu nó có thể chứa dữ liệu cá nhân, thông tin đơn hàng hoặc nội dung nội bộ. Nên ghi tool ID, tên tool, trạng thái, thời gian và correlation ID; dữ liệu kết quả cần được che hoặc loại bỏ theo chính sách bảo mật.

Nếu lưu conversation history vào chat memory hoặc database, serializer và schema lưu trữ phải hỗ trợ message loại tool. Một số cơ chế lưu lịch sử cũ chỉ lưu user/assistant message; chúng có thể bỏ mất tool response hoặc không thể khôi phục transcript chính xác. Cần kiểm tra khả năng lưu `ToolResponseMessage` trước khi dùng nó qua nhiều lượt hội thoại.

## 7. Nhiều tool call trong một lượt

Một response của mô hình có thể yêu cầu nhiều tool, ví dụ tra cứu trạng thái đơn hàng và kiểm tra tồn kho của một sản phẩm. Backend có thể thực thi các tool độc lập song song nếu chúng không phụ thuộc dữ liệu của nhau và chính sách hệ thống cho phép.

Mỗi kết quả phải giữ đúng:

- ID của tool call tương ứng.
- Tên tool đã được thực thi.
- Nội dung kết quả dành cho mô hình.
- Thứ tự hoặc cấu trúc mà adapter/provider yêu cầu.

Không ghép hai kết quả khác tool vào một response không có định danh. Nếu một tool thất bại còn tool khác thành công, ứng dụng phải biểu diễn trạng thái lỗi cho đúng lần gọi hoặc dừng vòng lặp theo chính sách. Không tạo một kết quả giả để mô hình tiếp tục như thể thao tác đã thành công.

## 8. Xử lý lỗi và bảo mật kết quả tool

Tool response là dữ liệu được đưa trở lại mô hình, vì vậy nó cần được xử lý như một ranh giới dữ liệu riêng.

**Xác thực và phân quyền trước khi chạy tool.** Đối số do mô hình tạo ra không phải bằng chứng về quyền truy cập. Backend cần lấy danh tính người dùng từ security context, xác minh quyền trên từng tài nguyên và giới hạn dữ liệu trả về. Không nhận `tenantId`, `userId` hoặc vai trò đặc quyền từ nội dung mà mô hình tự sinh.

**Kiểm tra đối số.** Xác thực định dạng, độ dài, miền giá trị và quan hệ giữa các trường. Không dùng trực tiếp đối số mô hình tạo ra để ghép SQL, shell command, đường dẫn file hoặc URL mà không có kiểm tra và cơ chế an toàn phù hợp.

**Giới hạn dữ liệu trả về.** Chỉ đưa các trường cần thiết cho bước tổng hợp. Không gửi password, access token, khóa API, dữ liệu thanh toán hoặc thông tin cá nhân không cần thiết vào `responseData`. Kết quả lớn cần được rút gọn hoặc phân trang.

**Xử lý lỗi có chủ đích.** Khi tool thất bại, có thể gửi một thông báo lỗi đã làm sạch cho mô hình để mô hình giải thích hoặc yêu cầu thêm thông tin. Với lỗi nghiêm trọng, lỗi quyền hoặc thao tác có tác động, ứng dụng có thể dừng vòng lặp và trả lỗi đã chuẩn hóa cho người dùng. Không gửi stack trace, truy vấn nội bộ hay secret cho mô hình.

**Chống prompt injection qua dữ liệu tool.** Nội dung trả về từ database, tài liệu hoặc hệ thống bên ngoài có thể chứa văn bản giống chỉ dẫn. Hãy đánh dấu rõ đó là dữ liệu, giới hạn nguồn và không để kết quả tool tự thay đổi system instruction hoặc cấp quyền gọi tool khác.

**Xác nhận trước hành động nhạy cảm.** Các tool gửi email, thanh toán, hủy đơn, xóa dữ liệu hoặc thay đổi quyền nên có bước xác nhận và kiểm tra nghiệp vụ riêng. Không coi việc mô hình phát ra tool call là sự chấp thuận của người dùng.

## 9. returnDirect và trường hợp không cần gọi lại mô hình

Thông thường, tool response được gửi lại mô hình để mô hình tổng hợp câu trả lời. Tuy nhiên, có trường hợp kết quả tool đã là đầu ra mà ứng dụng cần trả về, ví dụ một truy vấn tìm kiếm trả danh sách tài liệu đã được định dạng. Spring AI hỗ trợ metadata `returnDirect` cho tool.

Khi `returnDirect = true`, bộ điều phối có thể kết thúc vòng lặp và chuyển kết quả tool trực tiếp cho caller, bỏ qua lượt gọi model tiếp theo. Với nhiều tool được gọi cùng một vòng, hành vi này phụ thuộc vào metadata của tất cả các tool trong batch. Hãy xác định rõ response contract để caller không nhầm dữ liệu thô của tool với câu trả lời ngôn ngữ tự nhiên của assistant.

## 10. Khác biệt phiên bản Spring AI cần lưu ý

Tool calling đã thay đổi qua các dòng Spring AI:

| Phiên bản | Cách điều phối thường gặp |
|---|---|
| Spring AI 1.0.x–1.1.x | `ChatClient` và `ChatModel` có thể dùng cơ chế tool execution nội bộ qua `ToolCallingManager`; có thể tắt `internalToolExecutionEnabled` để điều khiển thủ công |
| Spring AI 2.0.x | Vòng lặp thực thi tool nội bộ của `ChatModel` đã được loại bỏ; `ChatModel.call(...)` trả về tool call request để caller tự xử lý. `ChatClient` dùng `ToolCallingAdvisor` để điều phối tự động |
| Spring AI 2.x mới hơn | `ToolResponseMessage` vẫn biểu diễn kết quả tool, nhưng nội dung message được tổ chức theo các `MessagePart`, gồm `ToolResultPart`; `getResponses()` là góc nhìn tương thích cho các kết quả dạng text |

Do đó, khi nâng cấp major version, cần kiểm tra lại cách tạo `ChatClient`, advisor chain, `ToolCallingManager`, lưu conversation history và cách đọc các message part. Không bê nguyên vòng lặp thủ công 1.x sang 2.x mà không kiểm tra thay đổi API và trách nhiệm điều phối.

## 11. Kiểm thử luồng ToolResponseMessage

Nên kiểm thử riêng các phần có thể xác định được:

1. **Tool được gọi đúng:** với input hợp lệ, callback nhận đúng đối số và backend được gọi đúng một lần hoặc đúng số lần dự kiến.
2. **Liên kết ID được giữ nguyên:** mỗi `ToolResponse` khớp với ID và tên của tool call ban đầu.
3. **Conversation history đúng thứ tự:** có user message, assistant tool-call message, tool response và assistant message cuối.
4. **Nhiều tool call:** mọi kết quả được ghép đúng với từng ID, kể cả khi thực thi song song.
5. **Lỗi tool:** lỗi được chuyển thành response an toàn hoặc được ném ra caller theo chính sách đã chọn.
6. **Quyền truy cập:** người dùng không có quyền không thể lấy dữ liệu bằng cách yêu cầu mô hình gọi tool với ID tài nguyên khác.
7. **Dữ liệu nhạy cảm:** log và tool response không chứa secret hoặc trường dữ liệu không cần thiết.

Trong unit test, có thể kiểm tra `ToolResponseMessage` và `ToolExecutionResult.conversationHistory()` bằng dữ liệu giả, không cần gọi provider thật. Integration test với provider cần được tách riêng vì kết quả mô hình có thể không tất định và mỗi request có thể tiêu thụ quota.

## 12. Ghi nhớ

`AssistantMessage` nói cho ứng dụng biết mô hình muốn gọi tool nào và với đối số gì. Backend xác thực, thực thi tool và thu kết quả. `ToolResponseMessage` đưa kết quả đã xử lý trở lại lịch sử hội thoại theo vai trò tool, gắn với đúng lần gọi. Sau đó mô hình có thể dùng kết quả để trả lời hoặc yêu cầu một tool khác.

Khi hiểu đúng vị trí của `ToolResponseMessage`, ứng dụng Spring AI có thể giữ transcript nhất quán, quan sát được luồng thực thi, kiểm soát lỗi và bảo vệ dữ liệu trong quá trình phối hợp giữa mô hình với các dịch vụ nghiệp vụ.

## Tài liệu tham khảo

- [Spring AI 1.0.x — Tool Calling](https://docs.spring.io/spring-ai/reference/1.0/api/tools.html)
- [Spring AI 1.1.x API — ToolResponseMessage](https://docs.spring.io/spring-ai/docs/1.1.x/api/org/springframework/ai/chat/messages/ToolResponseMessage.html)
- [Spring AI 1.1.x API — ToolCallingManager](https://docs.spring.io/spring-ai/docs/1.1.x/api/org/springframework/ai/model/tool/ToolCallingManager.html)
- [Spring AI — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html)
