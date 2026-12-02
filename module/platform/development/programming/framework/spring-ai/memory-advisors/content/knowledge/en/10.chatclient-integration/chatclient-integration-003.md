# Truyền tham số bằng param và params theo từng lời gọi

Một ứng dụng Spring AI thường dùng **một ChatClient** để phục vụ nhiều người dùng và nhiều hội thoại. Tuy nhiên, mỗi lần gọi cần mang những thông tin riêng: conversation ID để ChatMemory truy xuất đúng lịch sử, phạm vi người dùng/tenant, hoặc các tham số mà một Advisor tùy chỉnh sử dụng. Cơ chế **param** và **params** trong phần cấu hình Advisor của ChatClient giúp cung cấp các giá trị đó **theo từng lời gọi**.

Bài học thuộc chương **Tích hợp ChatClient** của module **SPRING_AI_MEMORY_ADVISORS**. Trọng tâm là cách kết nối ChatClient với Memory Advisor, ChatMemory và ChatMemoryRepository, truyền các tham số đúng phạm vi, kiểm soát cửa sổ ngữ cảnh, phối hợp truy xuất Vector Store và tránh các lỗi về quyền riêng tư, chi phí hoặc tính nhất quán.

Sau bài học, bạn sẽ phân biệt được việc **đăng ký Advisor** với việc **truyền dữ liệu cho Advisor tại runtime**, biết chọn param hay params, viết service cho nhiều hội thoại đồng thời, và kiểm tra một yêu cầu chỉ dùng tham số của chính nó.

## 1. Tại sao tham số cần gắn với từng lời gọi?

Giả sử ứng dụng có hai cuộc trò chuyện:

~~~text
Người dùng A, thread-1:
  Lượt 1: Tôi muốn ví dụ Java.
  Lượt 2: Tôi vừa chọn ngôn ngữ nào?

Người dùng B, thread-2:
  Lượt 1: Tôi muốn ví dụ Kotlin.
  Lượt 2: Tôi vừa chọn ngôn ngữ nào?
~~~

Một ChatClient dùng chung có thể xử lý cả hai, nhưng bộ nhớ cần phân biệt thread-1 và thread-2. Nếu Advisor truy xuất lịch sử bằng cùng một conversation ID mặc định, A có thể nhìn thấy thông tin của B; nếu mỗi lượt tự tạo một ID khác nhau, người dùng không còn được nhớ giữa các lượt.

Điều kiện cần có là **tham số hội thoại nhất quán trong cùng thread và khác nhau giữa các thread cần cách ly**. Tham số này được truyền **vào từng request**:

~~~java
String answer = chatClient.prompt()
        .user("Tôi vừa chọn ngôn ngữ nào?")
        .advisors(spec -> spec.param(
                ChatMemory.CONVERSATION_ID,
                conversationId
        ))
        .call()
        .content();
~~~

Ở ví dụ trên, ChatClient không phải là nơi lưu toàn bộ lịch sử. Memory Advisor sử dụng conversationId để trao đổi với ChatMemory; ChatMemory dùng repository tương ứng để lưu hoặc lấy các Message.

## 2. Phân biệt đăng ký Advisor và truyền tham số runtime

Có hai việc khác nhau nhưng thường bị nhầm:

| Công việc | Cấu hình ở đâu? | Vòng đời | Ví dụ |
| --- | --- | --- | --- |
| **Đăng ký Advisor** | Khi tạo ChatClient hoặc trong lời gọi cụ thể | Xác định Advisor nào tham gia xử lý | Gắn MessageChatMemoryAdvisor với ChatMemory |
| **Truyền tham số cho Advisor** | Trong AdvisorSpec của lần gọi ChatClient | Giá trị dành cho request đang thực thi | Truyền conversation ID của thread hiện tại |
| **Chọn nguồn lưu trữ** | Khi khởi tạo ChatMemory và repository | Theo cấu hình ứng dụng/bean | Dùng in-memory hoặc JDBC repository |
| **Chọn dữ liệu Prompt** | System/User message, template hoặc Advisor | Được tổng hợp cho mỗi lần gọi | Câu hỏi hiện tại cùng lịch sử phù hợp |

Mô hình cấu hình:

~~~mermaid
flowchart TD
    CONFIG["Khởi tạo ứng dụng"] --> CLIENT["ChatClient dùng chung"]
    CONFIG --> MEM["ChatMemory"]
    MEM <--> REPO[("ChatMemoryRepository")]
    CLIENT --> AD["Memory Advisor đã đăng ký"]
    AD <--> MEM
    A["Request A: conversationId A"] --> CLIENT
    B["Request B: conversationId B"] --> CLIENT
    CLIENT --> MODEL["ChatModel"]
    MODEL --> RESULT["Phản hồi của từng request"]
~~~

Sơ đồ chỉ minh họa kiến trúc. Cơ chế cô lập dữ liệu đến từ việc Advisor nhận đúng ID cùng với kiểm tra quyền và cấu hình bộ nhớ đúng; **không thể chỉ dựa vào việc ChatClient là một bean dùng chung để có cách ly tự động**.

### Đăng ký một lần bằng defaultAdvisors

Với các API Spring AI 1.x hỗ trợ mẫu cấu hình tương ứng:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ChatClientMemoryConfig {

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(20)
                .build();
    }

    @Bean
    ChatClient chatClient(ChatModel model, ChatMemory memory) {
        return ChatClient.builder(model)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build()
                )
                .build();
    }
}
~~~

Memory Advisor được đăng ký lúc tạo ChatClient. Nhưng ở đây **không thể xác định conversation ID của mọi người dùng tại thời điểm khởi tạo bean**. Mỗi lời gọi sau đó cần cung cấp ID riêng; đó là công việc của param hoặc params.

Để dùng ví dụ với ứng dụng thực, cần có ChatModel và ChatMemoryRepository phù hợp. Đường dẫn API và dependency cụ thể có thể khác giữa các phiên bản Spring AI; nên dùng bộ dependency đồng nhất với phiên bản dự án và đối chiếu tài liệu của chính phiên bản đó.

## 3. param: truyền một cặp tên–giá trị

Trong cú pháp:

~~~java
.advisors(spec -> spec.param(key, value))
~~~

**key** là tên tham số mà Advisor nhận diện; **value** là giá trị cần cung cấp tại lần gọi hiện tại.

Đối với Memory Advisor, khóa quan trọng là hằng số **ChatMemory.CONVERSATION_ID**:

~~~java
import org.springframework.ai.chat.memory.ChatMemory;

String conversationId = "user-42:thread-7";

String response = chatClient.prompt()
        .user("Giải thích ChatMemory.")
        .advisors(spec -> spec.param(
                ChatMemory.CONVERSATION_ID,
                conversationId
        ))
        .call()
        .content();
~~~

Ý nghĩa từng thành phần:

1. **chatClient.prompt()** khởi tạo yêu cầu mới.
2. **user(...)** cung cấp nội dung câu hỏi lần này.
3. **advisors(spec -> ...)** khai báo tham số cho các Advisor tham gia lời gọi.
4. **param(ChatMemory.CONVERSATION_ID, conversationId)** cung cấp ID để Memory Advisor xác định lịch sử.
5. **call().content()** gọi mô hình và lấy văn bản phản hồi, nếu mô hình trả về nội dung phù hợp.

Cần phân biệt: truyền param **không tự tạo một Memory Advisor**. Nếu ChatClient chưa được gắn Advisor đọc khóa này hoặc ứng dụng không tự xử lý, việc cung cấp khóa có thể không tạo ra bộ nhớ như mong đợi.

### Một hội thoại qua hai lượt

~~~java
String conversationId = "user-42:thread-7";

String first = chatClient.prompt()
        .user("Tôi đang học Spring AI.")
        .advisors(spec -> spec.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();

String second = chatClient.prompt()
        .user("Tôi đang học công nghệ gì?")
        .advisors(spec -> spec.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
~~~

Do ID giống nhau, Memory Advisor có thể đọc những Message vừa được ghi ở lượt đầu khi xử lý lượt thứ hai, nếu dữ liệu còn trong chính sách ChatMemory. Kết quả của mô hình vẫn có yếu tố xác suất; để kiểm chứng cơ chế, cần kiểm tra ChatMemory.get(conversationId) thay vì chỉ kỳ vọng mô hình trả lời một câu chính xác tuyệt đối.

### Mỗi lời gọi nên có ID riêng khi khác thread

~~~java
String answerA = chatClient.prompt()
        .user("Tôi thích ví dụ Java.")
        .advisors(spec -> spec.param(
                ChatMemory.CONVERSATION_ID, "user-42:thread-A"))
        .call()
        .content();

String answerB = chatClient.prompt()
        .user("Tôi thích ví dụ Kotlin.")
        .advisors(spec -> spec.param(
                ChatMemory.CONVERSATION_ID, "user-42:thread-B"))
        .call()
        .content();
~~~

Hai yêu cầu trên sử dụng cùng bean ChatClient nhưng mang tham số khác nhau. Mô hình không tự suy ra quyền sở hữu; ứng dụng cần bảo đảm người gọi thực sự có quyền với thread đã chọn.

## 4. params: truyền nhiều tham số trong một Map

Khi một lời gọi cần cung cấp nhiều tham số cho các Advisor, có thể dùng phương thức **params** trong AdvisorSpec, ở những phiên bản Spring AI hỗ trợ API này:

~~~java
import java.util.Map;

Map<String, Object> advisorParams = Map.of(
        ChatMemory.CONVERSATION_ID, conversationId,
        "app.request.traceMode", "metadata-only"
);

String answer = chatClient.prompt()
        .user("Hãy tiếp tục bài học.")
        .advisors(spec -> spec.params(advisorParams))
        .call()
        .content();
~~~

Ví dụ minh họa hai khóa. Trong đó:

- **ChatMemory.CONVERSATION_ID** là khóa thuộc hợp đồng sử dụng của Memory Advisor.
- **app.request.traceMode** là **khóa tùy chỉnh do ứng dụng giả định**, chỉ có ý nghĩa nếu ứng dụng đã triển khai một Advisor hoặc bộ xử lý đọc khóa này. Nó **không phải** một tham số logging chuẩn có sẵn của Spring AI.

Dùng params hợp lý khi có nhiều cấu hình runtime cần truyền cùng lúc hoặc cần xây Map từ đối tượng yêu cầu đã được kiểm tra.

### So sánh param và params

| Tiêu chí | param | params |
| --- | --- | --- |
| Số cặp dữ liệu | Một cặp tên–giá trị cho mỗi lần gọi phương thức | Nhiều cặp trong một Map |
| Cách viết | param(key, value) | params(Map<String, Object>) |
| Tình huống điển hình | Chỉ truyền conversation ID | Truyền conversation ID và vài khóa dành cho Advisor khác |
| Ý nghĩa | Cung cấp dữ liệu theo khóa cho Advisor | Cung cấp tập dữ liệu theo khóa cho Advisor |
| Giới hạn | Không thay thế đăng ký Advisor | Không tạo quyền truy cập hoặc tác động nếu khóa không được Advisor nhận diện |

Một Map có thể chứa nhiều kiểu giá trị; tuy nhiên không phải Advisor nào cũng chấp nhận mọi kiểu. Hãy tuân thủ **hợp đồng khóa và kiểu dữ liệu** của Advisor được dùng. Ví dụ, conversation ID cần là giá trị mà Memory Advisor và ChatMemory có thể sử dụng đúng theo API của phiên bản đang chạy.

### Nên dùng param hay params?

Nếu chỉ có conversation ID, **param** giúp code gọn, rõ ý định và ít nhầm tên khóa. Khi cần cung cấp nhiều tham số runtime đã được thiết kế rõ, **params** giúp gom chúng tại một nơi, phù hợp với việc kiểm tra đầu vào và dùng một Map bất biến.

Không nên dùng nhiều khóa tùy hứng trong Map rồi mặc định Spring AI sẽ hiểu hoặc tự áp dụng chúng. **Map chỉ là phương tiện truyền tham số; mỗi Advisor quyết định tham số nào nó sử dụng và sử dụng ra sao.**

## 5. Tham số Advisor không phải biến của prompt template

Spring AI còn có các phương thức thay thế biến trong văn bản template của SystemMessage hoặc UserMessage. Cú pháp đó cũng có thể mang tên **param**, nên rất dễ nhầm với tham số Advisor.

Ví dụ **tham số Advisor**:

~~~java
chatClient.prompt()
        .user("Tôi vừa nói gì?")
        .advisors(spec -> spec.param(
                ChatMemory.CONVERSATION_ID,
                conversationId
        ))
        .call()
        .content();
~~~

Khóa conversation ID được cung cấp để Memory Advisor tìm đúng lịch sử. Nó **không tự được in thành chuỗi trong câu hỏi người dùng**.

Ví dụ **biến template trong UserMessage**:

~~~java
String answer = chatClient.prompt()
        .user(userSpec -> userSpec
                .text("Hãy giải thích {concept} bằng tiếng Việt.")
                .param("concept", "ChatMemoryRepository"))
        .call()
        .content();
~~~

Ở đây **concept** là tên biến trong văn bản template, được thay thành ChatMemoryRepository khi xây prompt. Nó không chọn conversation ID và không định tuyến ChatMemory.

| Vị trí cấu hình | Ai tiêu thụ? | Ảnh hưởng |
| --- | --- | --- |
| advisors(spec -> spec.param(...)) | Advisor nhận diện khóa | Dữ liệu vận hành dành cho Advisor trong lời gọi |
| advisors(spec -> spec.params(...)) | Các Advisor nhận diện khóa tương ứng | Tập tham số runtime cho Advisor |
| user(spec -> spec.param(...)) | Bộ xử lý template của nội dung UserMessage | Thay giá trị vào văn bản user prompt |
| system(spec -> spec.param(...)) | Bộ xử lý template của nội dung SystemMessage | Thay giá trị vào văn bản system prompt |

Tương tự, **model options** như nhiệt độ hoặc giới hạn token thuộc cấu hình lời gọi mô hình, không mặc nhiên là tham số Advisor. Cần sử dụng API tùy chọn mô hình phù hợp, trừ khi một Advisor tùy chỉnh được thiết kế rõ để chuyển đổi tham số của nó thành model options.

## 6. Luồng xử lý từ param tới ChatMemory

Sơ đồ dưới đây minh họa một lời gọi có Memory Advisor:

~~~mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant App as Service ứng dụng
    participant C as ChatClient
    participant A as Memory Advisor
    participant M as ChatMemory
    participant R as ChatMemoryRepository
    participant L as ChatModel

    U->>App: Hỏi tiếp trong thread-X
    App->>App: Xác thực và kiểm tra quyền thread-X
    App->>C: prompt + params(conversationId=thread-X)
    C->>A: Request có tham số Advisor
    A->>M: get(thread-X)
    M->>R: Đọc Message của thread-X
    R-->>M: Message còn được quản lý
    M-->>A: Ngữ cảnh hội thoại
    A->>L: Prompt chứa câu hỏi và ngữ cảnh
    L-->>A: Phản hồi
    A->>M: add(thread-X, thông điệp cần lưu)
    M->>R: Ghi bộ nhớ
    A-->>C: Response
    C-->>App: Kết quả
    App-->>U: Câu trả lời
~~~

Đây là **mô hình khái niệm**, không phải cam kết về thứ tự mọi thao tác nội bộ. Tùy loại Advisor, lời gọi streaming hoặc lỗi, thời điểm ghi UserMessage và AssistantMessage có thể khác. Điểm cần nắm là **param được đọc trong ngữ cảnh của request** để xác định đúng bộ nhớ phải dùng.

### Tham số chỉ có tác dụng khi khớp hợp đồng

Nếu ứng dụng truyền:

~~~java
.advisors(spec -> spec.param("conversation", conversationId))
~~~

trong khi Memory Advisor đang tìm khóa ChatMemory.CONVERSATION_ID, hai khóa không khớp. Một số triển khai có thể dùng giá trị mặc định hoặc báo lỗi tùy cách Advisor được thiết kế. Không được mặc định rằng Spring AI tự hiểu tên khóa gần giống.

Sử dụng **hằng số do API công khai cung cấp** là cách giảm lỗi gõ sai. Với Advisor tùy chỉnh, nên định nghĩa hằng số tên khóa ngay trong Advisor đó và có test kiểm tra kiểu dữ liệu.

## 7. Xây service phục vụ nhiều hội thoại an toàn

Một service nên xác định conversation ID dựa trên danh tính đã xác thực và thread mà người dùng được phép truy cập. Trong ví dụ sau, **ThreadAccessService** là thành phần nghiệp vụ ứng dụng cần tự triển khai.

~~~java
import java.util.UUID;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.stereotype.Service;

@Service
public class ConversationChatService {

    private final ChatClient chatClient;
    private final ThreadAccessService threadAccess;

    public ConversationChatService(
            ChatClient chatClient, ThreadAccessService threadAccess) {
        this.chatClient = chatClient;
        this.threadAccess = threadAccess;
    }

    public String ask(
            String authenticatedUserId,
            UUID threadId,
            String question) {

        // Kiểm tra user thật sự có quyền đọc/ghi vào thread.
        threadAccess.assertCanUse(authenticatedUserId, threadId);

        String conversationId =
                authenticatedUserId + ":" + threadId;

        return chatClient.prompt()
                .user(question)
                .advisors(spec -> spec.param(
                        ChatMemory.CONVERSATION_ID,
                        conversationId))
                .call()
                .content();
    }
}
~~~

Ở hệ thống đa tenant, cần đưa **tenant** vào quy tắc định danh nếu thread ID không duy nhất toàn cục, đồng thời kiểm tra quyền sở hữu/chia sẻ theo tenant. Chuỗi trong ví dụ chỉ nhằm làm rõ cách truyền tham số; nó không thay thế mô hình phân quyền hoặc chính sách định danh của ứng dụng.

**Không truyền conversation ID trực tiếp từ input chưa được kiểm chứng.** Một người dùng có thể đoán ID của người khác, vì vậy ID không được coi là token bảo mật.

### Sử dụng params trong service

Nếu có một Advisor tùy chỉnh sử dụng tham số thứ hai, có thể tạo Map cho từng lời gọi:

~~~java
import java.util.Map;

String conversationId = authenticatedUserId + ":" + threadId;

Map<String, Object> runtimeParams = Map.of(
        ChatMemory.CONVERSATION_ID, conversationId,
        "app.response.format", "concise"
);

String answer = chatClient.prompt()
        .user(question)
        .advisors(spec -> spec.params(runtimeParams))
        .call()
        .content();
~~~

**app.response.format** trong ví dụ là khóa ứng dụng tự đặt. Muốn nó ảnh hưởng câu trả lời, phải có một Advisor được cài đặt để đọc và áp dụng giá trị này. Nếu không có Advisor tương ứng, đừng kỳ vọng Map thay đổi cách mô hình trả lời.

Nếu chỉ muốn yêu cầu mô hình trả lời ngắn mà không cần Advisor tùy chỉnh, có thể thể hiện hướng dẫn phù hợp trong system/user prompt hoặc cấu hình model, theo chính sách ứng dụng.

## 8. Phạm vi theo lời gọi khác với trạng thái dùng chung

Một ChatClient có thể được đăng ký như bean dùng chung và phục vụ nhiều request. Khi gọi:

~~~java
chatClient.prompt()
        .advisors(spec -> spec.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .user(question)
        .call()
        .content();
~~~

ta đang thiết lập thông tin cho **yêu cầu được tạo bởi prompt()**. Điều này khác với việc đặt conversationId vào một biến toàn cục có thể bị request khác sửa.

Ví dụ **thiết kế nguy hiểm**:

~~~java
@Service
class UnsafeConversationService {

    private String currentConversationId;

    public String ask(ChatClient client, String id, String question) {
        currentConversationId = id;

        return client.prompt()
                .user(question)
                .advisors(spec -> spec.param(
                        ChatMemory.CONVERSATION_ID,
                        currentConversationId))
                .call()
                .content();
    }
}
~~~

Khi hai luồng cùng gọi ask, một luồng có thể gán lại currentConversationId trước khi luồng còn lại xây xong yêu cầu. Kết quả là ChatMemory bị định tuyến sai thread.

**Cách đúng:** giữ conversationId trong biến cục bộ của từng lời gọi; không viết nó vào trường mutable dùng chung trên service singleton.

~~~java
public String ask(ChatClient client, String id, String question) {
    final String conversationId = id;

    return client.prompt()
            .user(question)
            .advisors(spec -> spec.param(
                    ChatMemory.CONVERSATION_ID,
                    conversationId))
            .call()
            .content();
}
~~~

Nếu dùng Map cho params, nên xây **Map riêng, bất biến** cho mỗi request. Không sử dụng một HashMap dùng chung mà các request liên tục ghi đè khóa conversation ID.

Cũng cần phân biệt hai vấn đề:

- **Cô lập tham số giữa nhiều request**: từng lời gọi mang đúng conversationId.
- **Thứ tự nhiều request cùng một conversation**: dù ID đúng, hai lời gọi song song có thể cùng đọc một lịch sử và ghi phản hồi theo thứ tự hoàn tất khác nhau.

param/params giải quyết việc **chuyển giá trị runtime**; chúng không tự mang lại transaction, khóa hoặc tuần tự hóa nhiều request.

## 9. Tham số và thứ tự chuỗi Advisor

Các Advisor trong ChatClient thường được tổ chức thành chuỗi; thứ tự xử lý request và response có thể ảnh hưởng tới dữ liệu mà từng Advisor nhìn thấy. Khi có thêm Advisor truy xuất tài liệu hoặc bảo vệ dữ liệu, cần xác định rõ Advisor nào dùng khóa nào.

Ví dụ:

~~~mermaid
flowchart TD
    REQ["Request của thread-7"] --> P["Advisor params theo request"]
    P --> MEM["Memory Advisor dùng conversationId"]
    P --> RET["Retrieval Advisor dùng tham số retrieval đã định nghĩa"]
    MEM --> H["Các Message gần nhất"]
    RET --> DOC["Tài liệu/Vector Store được lọc quyền"]
    H --> PROMPT["Ghép Prompt cuối"]
    DOC --> PROMPT
    PROMPT --> MODEL["ChatModel"]
    MODEL --> SAVE["Cập nhật bộ nhớ và trả kết quả"]
~~~

Sơ đồ thể hiện **các mối phụ thuộc dữ liệu**, không khẳng định Memory và Retrieval Advisor tự chạy song song. Thứ tự thực tế do chuỗi Advisor, getOrder và cách từng Advisor gọi bước tiếp theo quyết định.

Nếu muốn dùng lịch sử để viết lại câu hỏi trước khi tìm Vector Store, cần thiết kế rõ cách bước retrieval nhận lịch sử. Việc truyền cùng conversation ID cho hai Advisor không bảo đảm chúng tự chia sẻ dữ liệu hoặc tự hiểu đại từ “nó” trong câu hỏi.

### Tham số retrieval do ai định nghĩa?

Giả sử một Advisor tùy chỉnh có các khóa:

~~~java
public final class RetrievalKeys {
    public static final String MAX_DOCUMENTS = "app.retrieval.maxDocuments";
    public static final String TENANT_ID = "app.retrieval.tenantId";

    private RetrievalKeys() {}
}
~~~

Sau khi chính Advisor này được lập trình để sử dụng hai khóa đó, ứng dụng có thể truyền:

~~~java
Map<String, Object> parameters = Map.of(
        ChatMemory.CONVERSATION_ID, conversationId,
        RetrievalKeys.MAX_DOCUMENTS, 4,
        RetrievalKeys.TENANT_ID, verifiedTenantId
);

String result = chatClient.prompt()
        .user(question)
        .advisors(spec -> spec.params(parameters))
        .call()
        .content();
~~~

Hai khóa RetrievalKeys ở đây chỉ là **quy ước do ứng dụng tự tạo**; không đại diện cho các khóa bắt buộc hoặc mặc định của Spring AI Vector Store. Hơn nữa, việc truyền verifiedTenantId chỉ có hiệu quả bảo mật nếu Retrieval Advisor **thực sự kiểm tra và thực thi lọc quyền** trước khi đưa kết quả vào Prompt. Không được coi một tham số tùy ý là cơ chế kiểm soát truy cập.

## 10. Các trường hợp dễ nhầm khi gọi param và params

| Trường hợp | Vấn đề | Nguyên tắc xử lý |
| --- | --- | --- |
| Truyền conversation ID dưới tên khóa tự nghĩ | Memory Advisor có thể không nhận diện | Dùng hằng số ChatMemory.CONVERSATION_ID theo API phiên bản |
| Truyền param mà chưa đăng ký Memory Advisor | Không có thành phần tương ứng đọc khóa | Cấu hình Memory Advisor với ChatMemory trước |
| Coi param Advisor là biến template | Nội dung UserMessage không được thay thế như mong đợi | Dùng API param trong user/system spec cho template |
| Dùng Map chứa nhiều khóa chưa ai xử lý | Các khóa đó không tạo hiệu ứng mong đợi | Xác định hợp đồng Advisor tiêu thụ từng khóa |
| Dùng cùng conversation ID cho mọi người dùng | Có nguy cơ trộn lịch sử | Xác thực user/tenant và cách ly thread |
| Mỗi lượt sinh conversation ID mới | Trợ lý không tiếp nối lịch sử | Giữ ID ổn định suốt một thread |
| Thay conversation ID trong một trường shared mutable | Request song song định tuyến sai bộ nhớ | Biến cục bộ và Map riêng theo mỗi lời gọi |
| Truyền nhiều giá trị cho cùng một khóa qua nhiều nơi | Không rõ giá trị nào được áp dụng | Chỉ đặt một giá trị có chủ đích cho mỗi khóa; tránh phụ thuộc luật ghi đè không rõ |
| Đưa mật khẩu hoặc token bí mật làm param | Có nguy cơ bị lưu vào context/log hoặc lan qua Advisor | Hạn chế truyền bí mật, không log dữ liệu nhạy cảm |
| Cho rằng params có thể giới hạn token | Advisor không nhất thiết hỗ trợ khóa đó | Dùng model options hoặc Advisor thực sự được thiết kế cho việc giới hạn |
| Cho rằng param bảo đảm request tuần tự | Các lời gọi chung thread vẫn có thể chạy đồng thời | Điều phối riêng theo conversation ID |
| Truyền conversation ID cho stream nhưng không test | Hành vi ghi nhớ khi hủy stream có thể khác call | Kiểm tra đường streaming và trạng thái hoàn tất |

### Không phụ thuộc vào luật ghi đè khóa chưa xác minh

Nếu trong cùng lời gọi, ứng dụng đưa một khóa vào param rồi lại đưa khóa đó trong params với giá trị khác, kết quả phụ thuộc vào cơ chế hợp nhất và thứ tự xử lý của phiên bản API. Không nên thiết kế dựa trên hành vi không được xác minh.

**Nguyên tắc đơn giản:** mỗi khóa có một nguồn sự thật tại một điểm tạo yêu cầu; chuẩn hóa và kiểm tra giá trị trước khi gửi cho Advisor.

### Map không tự bảo vệ dữ liệu

Map.of tạo Map không thể thay đổi cấu trúc trong Java hiện đại, nhưng giá trị bên trong có thể là đối tượng mutable. Vì vậy, nếu truyền một danh sách hoặc object có thể bị sửa bởi luồng khác, cần cân nhắc bản sao/phương án bất biến và hợp đồng Advisor. Không đưa các cấu trúc nhạy cảm dùng chung vào params mà không kiểm soát vòng đời của chúng.

## 11. MessageWindowChatMemory, JDBC và ý nghĩa của conversation ID

Truyền đúng conversation ID giúp Memory Advisor biết **phải lấy lịch sử của cuộc hội thoại nào**. Nhưng dữ liệu nhận về còn phụ thuộc chính sách ChatMemory và kho lưu trữ.

Ví dụ:

- **MessageWindowChatMemory** có thể chỉ giữ các Message gần nhất theo maxMessages.
- **ChatMemoryRepository in-memory** lưu dữ liệu trong tiến trình, thường mất sau restart.
- **ChatMemoryRepository JDBC** có thể lưu bền vững để nhiều instance cùng đọc dữ liệu nếu cấu hình trỏ về cùng database.
- **Vector Store** có thể cung cấp trí nhớ theo ngữ nghĩa ngoài cửa sổ gần nhất, nhưng không tự trở thành một phần của ChatMemory chỉ vì có conversation ID.

Do đó, nếu dùng đúng ID nhưng chatbot vẫn không nhớ sở thích ở lượt rất cũ, chưa chắc là lỗi param. Có thể dữ kiện đã bị loại khỏi cửa sổ hoặc không được retrieval bổ sung.

Ngược lại, nếu ứng dụng gọi ChatMemory.clear(conversationId), sau đó một request cũ còn đang xử lý ghi Message trở lại, lịch sử có thể xuất hiện sau khi clear. Chỉ truyền đúng param không đủ ngăn race condition này; ứng dụng cần chính sách điều phối hoặc version theo hội thoại.

### Mở rộng với Vector Store theo quyền

Dữ kiện dài hạn được truy xuất phải có thông tin nguồn, thời điểm và phạm vi; nếu dùng nhiều tenant, truy vấn phải lọc theo tenant/user được xác thực. Một retrieval key trong params chỉ hữu ích nếu Advisor sử dụng nó **để thực sự thực thi kiểm tra và lọc**.

Kết quả từ Vector Store có thứ tự theo mức liên quan ngữ nghĩa, không bảo đảm thứ tự thời gian các Message. Vì vậy, khi ghép Prompt, cần phân biệt lịch sử hội thoại gần nhất với các trích đoạn ký ức/tài liệu được tìm lại.

## 12. Testing: chứng minh tham số không bị lẫn giữa lời gọi

Một test chỉ kiểm tra LLM trả lời “Tôi tên gì?” có thể không đủ: mô hình có thể đoán đúng ngay cả khi thiếu lịch sử, hoặc trả lời sai dù đã nhận ngữ cảnh. Kiểm thử có ý nghĩa là **đọc trạng thái bộ nhớ và quan sát tham số mà Advisor nhận**.

### Kiểm thử hai hội thoại độc lập với ChatMemory

Test sau không gọi mô hình, dùng cùng ChatMemory để xác định sự cách ly khi ID khác nhau:

~~~java
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.messages.UserMessage;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class MemoryConversationIsolationTest {

    @Test
    void separatesMessagesByConversationId() {
        ChatMemory memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(new InMemoryChatMemoryRepository())
                .maxMessages(10)
                .build();

        memory.add("user-A:thread-1", List.of(
                new UserMessage("Tôi dùng Java.")
        ));
        memory.add("user-B:thread-2", List.of(
                new UserMessage("Tôi dùng Kotlin.")
        ));

        assertEquals(1, memory.get("user-A:thread-1").size());
        assertEquals(1, memory.get("user-B:thread-2").size());
        assertTrue(memory.get("user-A:thread-1").get(0)
                .getText().contains("Java"));
        assertTrue(memory.get("user-B:thread-2").get(0)
                .getText().contains("Kotlin"));
    }
}
~~~

Test này xác minh sự phân chia của **ChatMemory**, chưa kiểm chứng ChatClient truyền đúng param. Để kiểm chứng integration, cần dùng ChatModel stub và Advisor thực tế, thực hiện hai lời gọi với hai conversation ID rồi đối chiếu ChatMemory.get cho từng ID.

### Ma trận kiểm thử cho param và params

| Ca kiểm thử | Điều cần xác minh |
| --- | --- |
| Một thread qua hai lượt | Hai lời gọi dùng cùng ID; Message mới xuất hiện trong bộ nhớ thread đó |
| Hai thread khác nhau | Nội dung không trộn khi ChatClient dùng chung |
| Gọi param với khóa hợp lệ | Memory Advisor nhận đúng giá trị và truy xuất đúng ID |
| Gọi params với nhiều khóa | Các Advisor được thiết kế tương ứng nhận đúng kiểu và giá trị |
| Chỉ truyền khóa tùy chỉnh nhưng không có Advisor tiêu thụ | Không giả định hệ thống tự thay đổi hành vi |
| Truyền template param | Giá trị thay trong UserMessage, không thay conversation ID |
| Thiếu hoặc không hợp lệ conversation ID | Ứng dụng xử lý theo chính sách rõ ràng, không âm thầm dùng chung bộ nhớ |
| Hai lời gọi thực hiện song song | ID không bị ghi đè bởi trạng thái mutable chung |
| Người dùng không có quyền với thread | Request bị từ chối trước khi Memory Advisor đọc/ghi |
| Truyền tenant vào retrieval | Vector Store áp dụng kiểm tra quyền và filter bắt buộc |
| Sau clear hoặc vượt cửa sổ | Phân biệt lỗi param và chính sách lưu giữ Message |
| Stream bị hủy hoặc gọi model lỗi | Không mặc định Message hoàn chỉnh đã được lưu |
| Retry | Không tạo bản ghi trùng hoặc dùng ID khác ngoài ý muốn |

### Thử nghiệm thực hành ba người dùng

1. Cấu hình ChatClient với MessageChatMemoryAdvisor và ChatMemory.
2. Tạo hai ID khác nhau A, B; gửi hai lượt hỏi đáp cho từng ID.
3. Dùng param để truyền ID trong mỗi lần gọi, đọc ChatMemory.get(A) và ChatMemory.get(B).
4. Thay bằng params chứa conversation ID và một khóa Advisor tùy chỉnh đã được định nghĩa rõ.
5. Chạy hai lời gọi đồng thời để xác nhận service không dùng trạng thái conversation ID toàn cục.
6. Thử dùng user không có quyền với thread B; đảm bảo yêu cầu bị từ chối.
7. Đổi repository in-memory sang JDBC phù hợp rồi thử restart để xem dữ liệu của từng ID được tiếp tục độc lập.

## 13. Chi phí, riêng tư và tính nhất quán của tham số theo request

**Chi phí:** conversation ID giúp Advisor lựa chọn lịch sử; nó không trực tiếp giới hạn token. Khi một thread dài, MessageWindowChatMemory có thể hạn chế số Message, nhưng từng Message có thể rất dài. Nếu params còn làm Retrieval Advisor lấy thêm nhiều tài liệu, chi phí embedding, truy vấn và prompt cũng tăng. Cần đo lượng token thực tế, số Message và số đoạn retrieval, thay vì coi số khóa trong Map là chi phí.

**Quyền riêng tư:** conversation ID hoặc tenant ID trong params có thể được lưu vào context, log hoặc telemetry tùy Advisor. Không ghi nội dung thô chứa thông tin nhạy cảm vào log và không dùng ID do client tự khai để xác định quyền truy cập. Quyền truy cập repository và Vector Store phải được thực thi tại lớp nghiệp vụ và truy xuất dữ liệu.

**Tính nhất quán:** hai lời gọi có cùng conversation ID nhưng chạy đồng thời có thể cùng đọc một lịch sử ban đầu rồi ghi phản hồi theo thứ tự hoàn thành khác nhau. Thao tác param/params không điều phối concurrency. Nếu ứng dụng cần một mạch hội thoại tuyến tính, phải có cơ chế điều phối theo thread hoặc kiểm soát phiên bản và giao dịch tại tầng lưu trữ.

**Vòng đời tham số:** mỗi lời gọi cần được tạo với giá trị đã được kiểm tra, tránh cập nhật Map dùng chung trong khi đang xử lý. Nếu thiết kế có retry, streaming hay tool call, phải kiểm thử đường truyền tham số và cách ghi bộ nhớ sau khi request kết thúc hoặc bị hủy.

## 14. Bài thực hành tổng hợp

Hãy xây dựng một endpoint hỏi đáp dùng chung ChatClient nhưng quản lý nhiều thread, có Memory Advisor và một tùy chọn retrieval do ứng dụng kiểm soát.

**Phần A — Truyền một tham số**

1. Tạo ChatClient với Memory Advisor và MessageWindowChatMemory có maxMessages nhỏ.
2. Viết service ask(userId, threadId, question), kiểm tra quyền rồi tạo conversation ID.
3. Truyền ID qua advisors(spec -> spec.param(...)).
4. Gửi hai lượt cùng thread và xác minh dữ liệu đúng ID trong ChatMemory.

**Phần B — Truyền nhiều tham số**

1. Định nghĩa một khóa do ứng dụng sở hữu, ví dụ app.retrieval.maxDocuments.
2. Thiết kế một Advisor tùy chỉnh thật sự đọc khóa đó và có hành vi có thể kiểm chứng.
3. Truyền Map qua advisors(spec -> spec.params(...)), gồm conversation ID và khóa tùy chỉnh.
4. Kiểm tra giá trị đúng tại Advisor, không dựa vào câu trả lời ngẫu nhiên của mô hình.
5. So sánh với template param trong UserMessage để phân biệt nơi xử lý.

**Phần C — Kiểm chứng trong hệ thống nhiều người dùng**

1. Tạo hai user và hai thread, gửi yêu cầu đồng thời.
2. Đảm bảo không có trường currentConversationId mutable dùng chung trên singleton service.
3. Thử user truy cập thread của người khác và xác minh request bị từ chối trước khi đọc bộ nhớ.
4. Thử clear một thread, kiểm tra thread khác còn dữ liệu.
5. Đo số token, độ trễ và kích thước cửa sổ khi lưu nhiều lượt.
6. Nếu dùng Vector Store, kiểm tra việc lọc tenant, nguồn và thời điểm trước khi đưa ký ức vào Prompt.

### Câu hỏi tự đánh giá

1. Vì sao đăng ký MessageChatMemoryAdvisor một lần chưa đủ để biết mỗi request thuộc conversation nào?
2. param và params khác nhau ra sao về cách viết và cách truyền dữ liệu?
3. Vì sao conversation ID nên được đặt bằng hằng số ChatMemory.CONVERSATION_ID?
4. Nếu truyền một khóa tùy chỉnh không có Advisor tiêu thụ, điều gì có thể xảy ra?
5. Advisor param khác template param trong UserMessage ở điểm nào?
6. Vì sao không được dùng một trường currentConversationId mutable trên service singleton?
7. Tại sao conversation ID không thể thay thế kiểm tra quyền truy cập?
8. Khi ID đúng nhưng mô hình vẫn quên dữ kiện cũ, nên kiểm tra những tầng nào?
9. Vì sao params không tự giúp Retrieval Advisor kiểm soát quyền truy cập Vector Store?
10. Tại sao hai request cùng conversation ID vẫn có thể gặp race condition dù mỗi request có Map tham số riêng?

**Ghi nhớ:** **param** truyền một cặp tên–giá trị, còn **params** truyền nhiều cặp trong Map vào ngữ cảnh Advisor của **từng lời gọi ChatClient**. Muốn bộ nhớ hoạt động đúng, trước hết phải đăng ký Memory Advisor với ChatMemory/ChatMemoryRepository, sau đó truyền đúng conversation ID cho mỗi thread và kiểm tra quyền truy cập. Các khóa tùy chỉnh chỉ có tác dụng khi Advisor được thiết kế để nhận chúng. Phân biệt tham số Advisor với biến template và model options, kiểm tra cạnh tranh giữa các request, cùng cách giữ giới hạn ngữ cảnh, nguồn dữ liệu và chi phí khi tích hợp Vector Store.
