# Advisor là gì và vai trò trong vòng đời yêu cầu ChatClient

> **Phạm vi bài học:** Spring AI, trọng tâm là cơ chế Advisor của **ChatClient** và cách cơ chế này tạo điểm mở rộng để quản lý ngữ cảnh hội thoại. Bài này đặt nền tảng cho việc sử dụng **ChatMemory**, **ChatMemoryRepository**, các Memory Advisor và, khi cần, **Vector Store** để ghi nhớ thông tin theo ngữ nghĩa.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích Advisor giải quyết vấn đề gì và vì sao nó nằm ở lớp ChatClient thay vì trong bản thân mô hình ngôn ngữ.
- Mô tả vòng đời một yêu cầu ChatClient: xây dựng yêu cầu, chạy chuỗi Advisor, gọi mô hình, xử lý phản hồi và trả kết quả.
- Phân biệt xử lý trước/sau lời gọi, thứ tự thực thi Advisor, dữ liệu hội thoại và ngữ cảnh kỹ thuật.
- Gắn Memory Advisor vào ChatClient, chỉ định conversation ID và giải thích nơi lịch sử được đọc/ghi.
- Nhận diện các giới hạn thường gặp về streaming, cách ly dữ liệu người dùng, độ trễ, chi phí token và tính nhất quán.

## 2. Advisor là gì?

Trong Spring AI, **Advisor** là một thành phần mở rộng quy trình xử lý yêu cầu và phản hồi của **ChatClient**. Mỗi Advisor có thể nhận yêu cầu trước khi gửi đến mô hình, chuẩn bị hoặc điều chỉnh thông tin cho lời gọi tiếp theo, và xử lý phản hồi khi lời gọi đi ngược trở lại qua chuỗi.

Hãy hình dung một ứng dụng có chức năng trợ lý học tập. Người dùng lần lượt hỏi:

1. “Tôi đang học Spring AI.”
2. “Vậy tôi nên bắt đầu từ khái niệm nào?”

Câu thứ hai chứa từ “vậy”, nên để trả lời đúng ngữ cảnh, hệ thống cần biết nội dung trước đó. Mô hình không tự duy trì trạng thái cho mọi người dùng giữa các yêu cầu API độc lập. Ứng dụng cần quyết định **lưu những thông điệp nào**, **truy xuất cho cuộc hội thoại nào** và **đưa phần lịch sử nào vào lần gọi tiếp theo**. Memory Advisor là nơi đóng gói công việc này quanh ChatClient.

Cơ chế Advisor không dành riêng cho bộ nhớ. Nó cũng có thể hỗ trợ quan sát độ trễ, chuẩn bị ngữ cảnh truy xuất tài liệu (RAG), áp dụng chính sách, điều chỉnh prompt hoặc xử lý kết quả. Điểm chung là chúng tham gia **quy trình gọi ChatClient** thông qua hợp đồng của Advisor.

| Thành phần | Vai trò chính | Có tự nhớ lịch sử hội thoại không? |
| --- | --- | --- |
| **ChatClient** | API cấp ứng dụng để tạo prompt, cấu hình lời gọi và nhận kết quả từ ChatModel. | Không tự bảo đảm lưu lịch sử qua các yêu cầu độc lập. |
| **ChatModel** | Giao tiếp với mô hình AI, xử lý yêu cầu sinh phản hồi. | Mỗi lời gọi phụ thuộc dữ liệu được gửi đến và khả năng của provider. |
| **Advisor** | Can thiệp vào quy trình trước và/hoặc sau khi gọi mô hình; kết hợp nhiều hành vi theo chuỗi. | Chỉ khi Advisor được thiết kế để làm việc đó. |
| **ChatMemory** | API lưu, lấy và xóa thông điệp theo cuộc hội thoại. | Có, trong phạm vi cấu hình của ứng dụng. |
| **ChatMemoryRepository** | Lớp lưu trữ các thông điệp phía sau ChatMemory. | Phụ thuộc loại repository và cơ chế lưu trữ. |
| **Vector Store** | Lưu embedding và truy xuất thông tin tương tự về ngữ nghĩa. | Có thể làm nền cho bộ nhớ ngữ nghĩa, nhưng không mặc nhiên thay thế lịch sử tuần tự. |

**Ý chính:** Advisor là **cơ chế tích hợp hành vi**; ChatMemory và các kho dữ liệu là **nơi quản lý nội dung ghi nhớ**. Một Advisor có thể dùng ChatMemory, nhưng bản thân thuật ngữ Advisor không đồng nghĩa với bộ nhớ.

## 3. Advisor nằm ở đâu trong vòng đời ChatClient?

Giả sử ứng dụng khai báo hai Advisor: **A** để đo thời gian và **B** để bổ sung lịch sử hội thoại. Khi ứng dụng gửi yêu cầu, các Advisor tạo thành một chuỗi bao quanh lời gọi bên dưới.

~~~mermaid
flowchart TD
    U["Ứng dụng nhận câu hỏi và conversation ID"]
    C["ChatClient tạo request từ prompt và cấu hình"]
    A1["Advisor A: xử lý trước"]
    B1["Advisor B: lấy lịch sử, chuẩn bị prompt"]
    M["ChatModel / nhà cung cấp mô hình"]
    B2["Advisor B: xử lý phản hồi, cập nhật bộ nhớ"]
    A2["Advisor A: ghi nhận thời gian"]
    R["ChatClient trả kết quả cho ứng dụng"]

    U --> C --> A1 --> B1 --> M
    M --> B2 --> A2 --> R
~~~

Sơ đồ mô tả **luồng logic**: mỗi Advisor được quyền thực hiện công việc trước khi chuyển tiếp và sau khi nhận kết quả. Vị trí, thời điểm ghi bộ nhớ và những trường dữ liệu được thay đổi phụ thuộc cách triển khai cụ thể của Advisor.

### 3.1. Tám bước của một yêu cầu

1. **Ứng dụng xác định ngữ cảnh nghiệp vụ:** ai đang hỏi, thuộc tenant nào, cuộc hội thoại nào, chính sách nào áp dụng. Các thông tin này phải được xác thực ở phía máy chủ.
2. **Tạo lời gọi ChatClient:** thiết lập system/user message, cấu hình mô hình, tham số tùy chọn và các Advisor mặc định hoặc dành riêng cho yêu cầu hiện tại.
3. **Khởi tạo chuỗi Advisor:** ChatClient sắp xếp và thực thi các Advisor tương ứng với kiểu gọi đồng bộ hoặc streaming.
4. **Xử lý chiều đi:** Advisor có thể đọc tham số, truy xuất bộ nhớ, thêm thông điệp, bổ sung tài liệu hoặc đo thời gian.
5. **Gọi mô hình:** khi chuỗi tiếp tục đến điểm cuối, ChatModel nhận prompt đã được chuẩn bị và gọi provider.
6. **Nhận kết quả:** câu trả lời của mô hình quay lại qua các Advisor theo chiều ngược.
7. **Xử lý chiều về:** Advisor có thể ghi thông điệp mới vào bộ nhớ, bổ sung thông tin theo dõi hoặc xử lý lỗi theo hợp đồng hỗ trợ.
8. **Trả kết quả:** ứng dụng nhận nội dung và/hoặc metadata thông qua API của ChatClient.

Ví dụ với chuỗi A rồi B:

~~~text
Chiều đi:    A.before -> B.before -> ChatModel
Chiều về:    ChatModel -> B.after -> A.after
~~~

Đây là **cơ chế bao lồng**: Advisor bên ngoài bao quanh Advisor bên trong. Điều đó ảnh hưởng đến việc đo thời gian, thao tác với prompt và việc dữ liệu nào đã có sẵn ở từng điểm.

### 3.2. Thứ tự Advisor quyết định kết quả

Advisor có thứ tự thực thi (thường biểu diễn qua phương thức **getOrder()**). Theo cơ chế sắp xếp thông dụng của Spring AI, giá trị thứ tự nhỏ hơn sẽ chạy sớm hơn ở chiều yêu cầu; chiều phản hồi quay về theo thứ tự ngược.

Chẳng hạn:

| Advisor | Order | Chiều yêu cầu | Chiều phản hồi |
| --- | ---: | --- | --- |
| A – ghi nhận thời gian | 0 | Trước B | Sau B |
| B – bộ nhớ hội thoại | 10 | Sau A | Trước A |

Nếu A bao ngoài B, thời gian mà A đo thường bao gồm thao tác bộ nhớ bên trong B và lời gọi mô hình. Nếu đặt A ở trong B, thời gian đo có thể không bao gồm một phần công việc đọc/ghi bộ nhớ của B.

**Không mặc định rằng các Advisor có thể tùy ý hoán đổi.** Ví dụ, Advisor kiểm tra quyền truy cập cần chạy trước khi cho phép một Advisor truy xuất dữ liệu nhạy cảm; Advisor đo thời gian ở phía ngoài cần thấy toàn bộ thời gian của công việc phía trong. Khi ghép nhiều Advisor, phải xét thứ tự, dữ liệu dùng chung và từng kiểu gọi.

### 3.3. Advisor có thể không chuyển tiếp

Một Advisor thường gọi bước kế tiếp trong chuỗi. Tuy nhiên, một triển khai có thể chủ động trả kết quả sớm, từ chối yêu cầu hoặc ném lỗi khi vi phạm điều kiện. Trong trường hợp này, những Advisor phía sau và lời gọi mô hình có thể không diễn ra. Vì vậy, khi tự viết Advisor, cần biết rõ điều kiện nào cho phép dừng chuỗi và bảo đảm ứng dụng xử lý phản hồi/lỗi đúng cách.

## 4. Hai hướng xử lý: call và stream

ChatClient thường được dùng theo hai hình thức:

~~~java
String answer = chatClient.prompt()
    .user("Giải thích khái niệm Advisor")
    .call()
    .content();
~~~

Ở luồng **call**, ứng dụng đợi kết quả hoàn chỉnh rồi sử dụng. Một custom Advisor phục vụ luồng này có thể thực hiện hành vi trước và sau lời gọi đồng bộ.

~~~java
Flux<String> chunks = chatClient.prompt()
    .user("Giải thích khái niệm Advisor")
    .stream()
    .content();
~~~

Ở luồng **stream**, ứng dụng nhận dữ liệu dần theo một reactive stream. Việc thực thi thường diễn ra khi có subscription, có thể kết thúc bình thường, lỗi hoặc bị hủy giữa chừng.

Trong API Advisor hiện đại của Spring AI, hai hợp đồng quan trọng là:

- **CallAdvisor:** xử lý một yêu cầu đồng bộ qua phương thức **adviseCall(...)**, chuyển tiếp bằng **CallAdvisorChain.nextCall(...)** và nhận đối tượng phản hồi của ChatClient.
- **StreamAdvisor:** xử lý luồng qua **adviseStream(...)**, chuyển tiếp bằng **StreamAdvisorChain.nextStream(...)** và làm việc với **Flux** phản hồi.

Một triển khai chỉ hỗ trợ **CallAdvisor** không tự nhiên cung cấp cùng hành vi cho **stream()**. Khi yêu cầu cả hai chế độ, cần chọn Advisor hỗ trợ cả hai hoặc triển khai luồng tương ứng. Đặc biệt, đừng giả định rằng hủy stream giữa chừng sẽ sinh ra một câu trả lời hoàn chỉnh để lưu vào bộ nhớ; điều này phụ thuộc chính sách và cách triển khai.

> **Lưu ý phiên bản:** Tên interface và chữ ký API Advisor có thay đổi giữa các thế hệ Spring AI. Ví dụ Java trong bài minh họa kiểu API sử dụng **CallAdvisor** và **StreamAdvisor**. Khi làm việc trong dự án thực tế, đối chiếu tài liệu với đúng phiên bản Spring AI đang dùng.

## 5. Request, response và context: ba thứ dễ nhầm lẫn

Advisor có thể tiếp cận một đối tượng yêu cầu của ChatClient và trả về một đối tượng phản hồi của ChatClient. Các cấu trúc đó chứa thông tin cần thiết để tiếp tục xử lý, bao gồm dữ liệu prompt và **context** dành cho quá trình thực thi Advisor.

Cần phân biệt:

1. **Thông điệp gửi đến mô hình:** system/user/assistant messages hoặc prompt sau khi được chuẩn bị. Nội dung này mới tác động trực tiếp đến câu trả lời và thường chiếm token.
2. **Context của Advisor:** metadata và tham số trao đổi trong quy trình xử lý của ChatClient, ví dụ conversation ID. Một giá trị ở context **không tự động trở thành** nội dung prompt nếu không có thành phần chuyển nó vào prompt.
3. **Lịch sử lưu trữ:** thông điệp nằm trong ChatMemoryRepository hoặc nguồn lưu trữ khác giữa các lần gọi. Chúng chỉ được sử dụng cho lần gọi mới khi có cơ chế chọn và đưa chúng vào yêu cầu.

Ví dụ, một conversation ID có giá trị **course-room-42** không phải là nội dung mà mô hình bắt buộc phải đọc. Đó là **khóa** để Memory Advisor truy xuất đúng nhóm thông điệp. Muốn hệ thống nhớ cuộc hội thoại, cần sử dụng khóa nhất quán, cấu hình Memory Advisor, và duy trì kho lưu trữ phù hợp.

Sự phân biệt này giúp tránh hai lỗi:

- Chỉ gắn conversation ID vào metadata rồi mặc định mô hình đã có lịch sử.
- Tự sao chép toàn bộ lịch sử vào user message trong khi Memory Advisor cũng thêm lịch sử, làm trùng prompt và tăng token.

## 6. Memory Advisor sử dụng cơ chế Advisor như thế nào?

Đây là trường hợp trực tiếp của module **SPRING_AI_MEMORY_ADVISORS**: dùng Advisor để quản lý ngữ cảnh hội thoại quanh ChatClient.

Một vòng lặp hội thoại điển hình:

~~~mermaid
sequenceDiagram
    autonumber
    participant User as Người dùng
    participant App as Ứng dụng
    participant Advisor as Memory Advisor
    participant Mem as ChatMemory
    participant Repo as ChatMemoryRepository
    participant Model as ChatModel

    User->>App: Gửi câu hỏi + conversation ID
    App->>Advisor: ChatClient request
    Advisor->>Mem: Lấy lịch sử theo conversation ID
    Mem->>Repo: Đọc các thông điệp đã lưu
    Repo-->>Mem: Lịch sử
    Mem-->>Advisor: Lịch sử được chọn
    Advisor->>Model: Prompt có ngữ cảnh phù hợp
    Model-->>Advisor: Phản hồi
    Advisor->>Mem: Thêm thông điệp cần ghi nhớ
    Mem->>Repo: Lưu / áp dụng chính sách cửa sổ
    Advisor-->>App: Kết quả
    App-->>User: Trả lời
~~~

Sơ đồ thể hiện ý tưởng tổng quát cho một lượt hỏi–đáp hoàn chỉnh. Một số triển khai có thể khác ở thứ tự ghi thông điệp, cách lọc lịch sử, cách xử lý lỗi và cách lưu phản hồi khi streaming.

### 6.1. Vai trò từng thành phần

**ChatMemory** cung cấp giao diện thao tác trên các thông điệp theo cuộc hội thoại. Ứng dụng hoặc Advisor có thể thêm, lấy hoặc xóa dữ liệu thông qua giao diện này.

**ChatMemoryRepository** là nơi lưu trữ mà ChatMemory sử dụng. Một repository trong RAM thuận tiện cho ví dụ, nhưng khi tiến trình dừng thì dữ liệu không còn; repository có lưu trữ bền vững phù hợp hơn cho dịch vụ thực tế.

**MessageWindowChatMemory** là ví dụ về chính sách bộ nhớ theo cửa sổ. Tham số **maxMessages** giới hạn số **thông điệp**, không phải số “lượt” hỏi–đáp và cũng không phải giới hạn token. Hai thông điệp user và assistant thường tương ứng một lượt, nhưng số lượng thực tế có thể khác khi xuất hiện các loại message khác.

**Memory Advisor** kết nối hai thế giới: nhìn thấy yêu cầu ChatClient, lấy phần bộ nhớ liên quan để chuẩn bị prompt, rồi cập nhật bộ nhớ theo thiết kế của Advisor.

### 6.2. Ba hướng tích hợp bộ nhớ thường gặp

| Hướng | Cách cung cấp ngữ cảnh | Phù hợp khi | Giới hạn cần lưu ý |
| --- | --- | --- | --- |
| **MessageChatMemoryAdvisor** | Đưa lịch sử dưới dạng các message của hội thoại. | Chatbot cần tham chiếu các lượt gần đây và giữ vai trò người nói. | Số message/token tăng khi cuộc hội thoại dài; cần chính sách cửa sổ. |
| **PromptChatMemoryAdvisor** | Đưa nội dung bộ nhớ vào phần văn bản prompt theo cơ chế của Advisor. | Tình huống cần biểu diễn lịch sử dưới dạng khối văn bản. | Ranh giới vai trò có thể kém rõ hơn; cần tránh xem văn bản lịch sử là chỉ thị đáng tin cậy. |
| **VectorStoreChatMemoryAdvisor** | Truy xuất thông tin tương tự về ngữ nghĩa từ Vector Store. | Muốn nhắc lại chi tiết liên quan từ nội dung đã có, kể cả không nằm trong các lượt gần nhất. | Kết quả phụ thuộc embedding, chiến lược truy xuất, lọc quyền truy cập và chất lượng dữ liệu; không bảo đảm đúng trình tự thời gian. |

Các lớp Advisor và khả năng hỗ trợ cụ thể cần được kiểm tra theo phiên bản Spring AI của dự án. Trong thực tế có thể kết hợp lịch sử gần nhất với truy xuất ngữ nghĩa, nhưng phải có chiến lược loại bỏ trùng lặp, ưu tiên thông tin mới và giới hạn token.

### 6.3. Cửa sổ hội thoại khác truy xuất ngữ nghĩa

Giả sử một cuộc trò chuyện kéo dài 100 thông điệp. Ở thông điệp thứ 5, người dùng cho biết họ muốn ví dụ bằng Java; ở thông điệp thứ 99, họ hỏi “hãy nhắc lại ngôn ngữ ví dụ tôi đã chọn”.

- Với cửa sổ gần nhất 20 thông điệp, chi tiết ở thông điệp thứ 5 có thể không còn trong prompt. Việc có lưu nguyên bản trong repository hay không phụ thuộc chính sách bộ nhớ; đừng nhầm “không có trong prompt” với “đã bị xóa khỏi mọi nơi”.
- Với bộ nhớ ngữ nghĩa, thông tin ở thông điệp thứ 5 có thể được truy xuất nếu nó đã được lưu và truy vấn đủ tương đồng. Tuy nhiên, truy xuất tương đồng có thể bỏ sót, lấy nhầm hoặc trả về thông tin đã lỗi thời.

Do đó, không nên dùng Vector Store như một sổ cái chuẩn cho trạng thái nghiệp vụ cần độ chính xác tuyệt đối. Với các giá trị quan trọng như quyền, số dư hoặc cấu hình hiện hành, hãy truy vấn nguồn dữ liệu có thẩm quyền.

## 7. Ví dụ hoàn chỉnh: gắn MessageChatMemoryAdvisor với ChatClient

Ví dụ dưới đây minh họa một ứng dụng Spring Boot có ChatModel đã được cấu hình. Ứng dụng dùng repository trong bộ nhớ cho mục đích học tập, một cửa sổ 20 message và conversation ID được truyền vào từng yêu cầu.

### 7.1. Cấu hình bộ nhớ và ChatClient

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AssistantConfiguration {

    @Bean
    ChatMemoryRepository chatMemoryRepository() {
        return new InMemoryChatMemoryRepository();
    }

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(20)
                .build();
    }

    @Bean
    ChatClient chatClient(ChatClient.Builder builder, ChatMemory chatMemory) {
        return builder
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(chatMemory).build()
                )
                .build();
    }
}
~~~

Giải thích:

- **ChatMemoryRepository** giữ các thông điệp cho ví dụ. Dữ liệu mất khi ứng dụng khởi động lại; nếu chạy nhiều instance, mỗi instance có thể có lịch sử khác nhau.
- **MessageWindowChatMemory** áp dụng chiến lược giữ tối đa số thông điệp trong cửa sổ đã cấu hình.
- **defaultAdvisors(...)** đưa Memory Advisor vào các lời gọi qua ChatClient này, giúp logic bộ nhớ được tái sử dụng.
- **ChatClient.Builder** được Spring AI cung cấp khi dự án có cấu hình ChatModel và starter tương ứng. Cần có dependency Spring AI phù hợp với provider đang sử dụng.

### 7.2. Gửi yêu cầu theo conversation ID

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.stereotype.Service;

@Service
public class LearningAssistant {

    private final ChatClient chatClient;

    public LearningAssistant(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    public String ask(String conversationId, String question) {
        if (conversationId == null || conversationId.isBlank()) {
            throw new IllegalArgumentException(
                    "conversationId khong duoc rong");
        }
        if (question == null || question.isBlank()) {
            throw new IllegalArgumentException(
                    "question khong duoc rong");
        }

        return chatClient.prompt()
                .user(question)
                .advisors(spec -> spec.param(
                        ChatMemory.CONVERSATION_ID, conversationId))
                .call()
                .content();
    }
}
~~~

Phần quan trọng nhất là lời gọi **advisors(spec -> spec.param(...))**. Nó cung cấp khóa để Memory Advisor biết đang thao tác với hội thoại nào. Cùng một **conversationId** ở các lần gọi cho phép truy xuất chuỗi lịch sử tương ứng.

**Conversation ID cần được kiểm soát từ máy chủ.** Trong ứng dụng nhiều người dùng, không nên tin hoàn toàn conversation ID do trình duyệt gửi lên: trước khi gọi ChatClient phải kiểm tra người dùng hiện tại có quyền truy cập cuộc hội thoại đó hay không, và cần chiến lược đặt khóa hoặc cách ly theo tenant.

### 7.3. Quan sát qua ba lượt hỏi

Ví dụ giả định ứng dụng gọi:

~~~java
assistant.ask("session-alice", "Tôi muốn học Spring AI bằng Java.");
assistant.ask("session-alice", "Tôi vừa nói muốn học bằng ngôn ngữ nào?");
assistant.ask("session-bob", "Tôi vừa nói muốn học bằng ngôn ngữ nào?");
~~~

Kỳ vọng về **ngữ cảnh được cung cấp**:

| Lời gọi | Lịch sử theo khóa | Điều hệ thống có thể sử dụng |
| --- | --- | --- |
| Alice, lượt 1 | Chưa có | Chỉ thông điệp hiện tại. |
| Alice, lượt 2 | Có thông điệp lượt 1 | Chi tiết “bằng Java” ở lượt trước. |
| Bob, lượt 1 | Không có lịch sử của Alice | Không được suy ra sở thích của Alice từ bộ nhớ của Bob. |

Mô hình có thể diễn đạt câu trả lời khác nhau ở mỗi lần thử, vì vậy cách kiểm chứng chính xác hơn là **xem các message được đưa vào prompt hoặc truy xuất bộ nhớ** trong môi trường kiểm thử có kiểm soát. Tránh kết luận tính đúng đắn chỉ dựa trên một chuỗi câu trả lời được tạo ngẫu nhiên.

### 7.4. Thêm Advisor tùy từng lời gọi

Ngoài cấu hình mặc định của ChatClient, có thể gắn Advisor cho một yêu cầu cụ thể qua **prompt().advisors(...)**. Ví dụ trong cùng một hệ thống, chỉ một số loại yêu cầu mới cần truy xuất ngữ nghĩa. Khi đó, tổ chức danh sách Advisor và context theo loại yêu cầu sẽ giúp giới hạn chi phí và dữ liệu được truy cập.

Đừng đăng ký lặp cùng một Memory Advisor ở cả cấu hình mặc định và từng lời gọi nếu mục đích chỉ là ghi nhớ một lần. Điều đó có thể dẫn đến truy xuất hoặc chèn thông tin trùng nhau, tùy cơ chế thực thi và phiên bản.

## 8. Tự viết một Advisor: đo độ trễ cho call()

Hiểu cách tự viết Advisor giúp nhìn rõ nguyên lý chuỗi. Ví dụ **LatencyAdvisor** dưới đây đo thời gian của phần xử lý bên trong nó. Nó không đọc nội dung prompt, câu trả lời hay lịch sử người dùng.

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ai.chat.client.advisor.api.CallAdvisor;
import org.springframework.ai.chat.client.advisor.api.CallAdvisorChain;
import org.springframework.ai.chat.client.advisor.api.ChatClientRequest;
import org.springframework.ai.chat.client.advisor.api.ChatClientResponse;

public final class LatencyAdvisor implements CallAdvisor {

    private static final Logger log =
            LoggerFactory.getLogger(LatencyAdvisor.class);

    @Override
    public String getName() {
        return "LatencyAdvisor";
    }

    @Override
    public int getOrder() {
        return 0;
    }

    @Override
    public ChatClientResponse adviseCall(
            ChatClientRequest request, CallAdvisorChain chain) {

        long startedAt = System.nanoTime();

        try {
            return chain.nextCall(request);
        } finally {
            long elapsedMs =
                    (System.nanoTime() - startedAt) / 1_000_000;
            log.info("chatclient.call duration_ms={}", elapsedMs);
        }
    }
}
~~~

Đăng ký cùng Memory Advisor:

~~~java
@Bean
ChatClient chatClient(ChatClient.Builder builder, ChatMemory memory) {
    return builder.defaultAdvisors(
            new LatencyAdvisor(),
            MessageChatMemoryAdvisor.builder(memory).build()
    ).build();
}
~~~

Trong ví dụ, **getOrder() = 0** cho LatencyAdvisor khiến nó thường chạy ở lớp ngoài so với Advisor có order lớn hơn. Muốn kết luận chính xác khoảng thời gian đo bao gồm phần nào, cần xác nhận order của các Advisor đã đăng ký trong phiên bản thực tế.

**Vì sao dùng try/finally?** Nếu phần gọi phía trong ném exception, đoạn finally vẫn được thực thi để ghi nhận thời gian. Tuy nhiên, đây chỉ là mã cho **call()**. Với **stream()**, cần một StreamAdvisor riêng và đo trong vòng đời reactive stream (bao gồm hoàn thành, lỗi hoặc hủy). Chỉ đo lúc xây dựng Flux sẽ không phản ánh đúng thời gian sinh phản hồi.

Có thể mở rộng thành Advisor phân loại lỗi, bổ sung nhãn thống kê hoặc làm giàu context; nhưng khi log không nên ghi nguyên văn câu hỏi, lịch sử hay thông tin cá nhân nếu không có lý do và chính sách dữ liệu rõ ràng.

## 9. Những quyết định quan trọng khi kết hợp nhiều Advisor

### 9.1. Sắp xếp theo trách nhiệm

Một chuỗi có thể bao gồm kiểm tra quyền truy cập, Memory Advisor, Advisor truy xuất tri thức và đo độ trễ. Không có một thứ tự áp dụng cho mọi ứng dụng; hãy xác định thứ tự theo mục đích:

- **Kiểm soát truy cập:** dữ liệu chỉ được truy xuất sau khi tenant và quyền sở hữu hội thoại đã được xác minh.
- **Nạp ngữ cảnh:** phân biệt lịch sử hội thoại ngắn hạn với tài liệu truy xuất; không coi dữ liệu người dùng hoặc tài liệu bên ngoài là chỉ thị hệ thống.
- **Quan sát:** xác định bạn muốn đo toàn bộ thao tác ứng dụng, chỉ thời gian gọi mô hình hay phần truy xuất; đặt Advisor đo thời gian đúng vị trí.
- **Ghi bộ nhớ:** lựa chọn thời điểm và điều kiện ghi user/assistant message, nhất là khi có lỗi và hủy stream.

Điều quan trọng không chỉ là order dạng số, mà còn là **hợp đồng dữ liệu** của từng Advisor: ai tạo trường context nào, ai tiêu thụ, và bước nào có thể cập nhật prompt.

### 9.2. Không để các lớp lịch sử mâu thuẫn

Nếu vừa có MessageChatMemoryAdvisor vừa truy xuất ngữ nghĩa, một thông tin có thể xuất hiện hai lần hoặc hai phiên bản:

- Tháng trước người dùng nói “tôi học Java 17”.
- Hôm nay họ nói “tôi đã chuyển sang Java 21”.
- Kết quả Vector Store vẫn truy xuất thông tin cũ do độ tương đồng cao.

Ứng dụng cần có chính sách ưu tiên thông tin mới, đánh dấu mốc thời gian, giảm trùng lặp và phân biệt “sở thích đã từng nói” với “trạng thái hiện hành”. Không nên giả định mô hình sẽ luôn tự xử lý chính xác mâu thuẫn.

### 9.3. Tính nhất quán khi có yêu cầu đồng thời

Nếu cùng một conversation ID nhận hai yêu cầu song song, cả hai có thể đọc cùng trạng thái cũ và ghi kết quả theo thứ tự khó dự đoán. Một cửa sổ 20 message không tự động tạo ra giao dịch nguyên tử cho cả chuỗi đọc → gọi mô hình → ghi.

Với ứng dụng cần thứ tự hội thoại nghiêm ngặt, nên cân nhắc xếp hàng/tuần tự hóa theo conversation ID, cơ chế version hoặc giao dịch tại tầng lưu trữ phù hợp. Cũng cần xác định chính sách retry để tránh lưu lặp thông điệp khi mạng hoặc provider gặp lỗi.

## 10. Riêng tư, chi phí và giới hạn kỹ thuật

### 10.1. Riêng tư và bảo mật dữ liệu

Lịch sử chat có thể chứa thông tin cá nhân và dữ liệu nội bộ. Vì thế:

- Xác thực quyền sở hữu conversation ID trên mỗi yêu cầu; tách biệt tenant và người dùng ở lớp ứng dụng và lớp truy xuất.
- Đặt thời hạn lưu, cơ chế xóa hội thoại, quy tắc làm mờ dữ liệu nhạy cảm và quyền truy cập repository.
- Tránh đưa bí mật, token truy cập hoặc nguyên văn nội dung nhạy cảm vào log Advisor.
- Đối với Vector Store, mọi truy vấn truy xuất phải ràng buộc quyền truy cập; độ tương đồng cao không phải là bằng chứng về quyền được xem.
- Xem lịch sử, kết quả tìm kiếm và tài liệu bên ngoài là **dữ liệu không đáng tin cậy** để tránh prompt injection. Không để nội dung đã lưu tự nâng cấp thành chỉ thị hệ thống.

### 10.2. Chi phí token và độ trễ

Thêm lịch sử vào prompt giúp duy trì ngữ cảnh nhưng đồng thời làm tăng số token đầu vào. Thêm truy xuất Vector Store có thể phát sinh chi phí embedding, tìm kiếm và xử lý dữ liệu. Nhiều Advisor nối tiếp làm tăng công việc trước khi mô hình sinh câu trả lời.

Có thể tối ưu bằng cách giới hạn số message, giới hạn token, tóm tắt lịch sử, chỉ truy xuất khi cần, loại bỏ thông tin trùng và theo dõi các chỉ số:

| Chỉ số | Tín hiệu cần quan sát |
| --- | --- |
| Số message lịch sử đưa vào prompt | Có tăng quá dài hoặc vượt nhu cầu không? |
| Token đầu vào/đầu ra | Chi phí tăng ở loại yêu cầu nào? |
| Thời gian truy xuất bộ nhớ | Repository/Vector Store có gây chậm không? |
| Thời gian phản hồi tổng | Người dùng phải đợi thêm bao lâu? |
| Tỷ lệ truy xuất không phù hợp | Thông tin cũ, lạc chủ đề hoặc không đúng quyền có được đưa vào không? |
| Tỷ lệ lỗi/hủy luồng | Có các lần ghi bộ nhớ thiếu hoặc lặp không? |

Những chỉ số này cần được thu thập dưới dạng tổng hợp và tuân thủ chính sách riêng tư; không nhất thiết phải ghi toàn bộ prompt.

### 10.3. Ranh giới trách nhiệm

Advisor cung cấp điểm mở rộng của **ChatClient**, không tự động bảo đảm mọi hoạt động nội bộ của provider, toàn bộ vòng gọi tool hay mọi luồng phụ đều đi qua cùng một Advisor. Nếu hệ thống sử dụng tool calling hoặc nhiều ChatClient, cần kiểm tra từng đường thực thi và cấu hình các Advisor cần thiết ở đúng chỗ.

Bộ nhớ chỉ cung cấp **dữ liệu đầu vào** cho mô hình. Nó không bảo đảm mô hình sẽ nhắc lại đúng mọi chi tiết, phân biệt chắc chắn sự thật với thông tin sai hoặc tuân thủ chính sách nghiệp vụ. Những quyết định có hậu quả thực tế phải được kiểm tra bằng nguồn dữ liệu và logic ứng dụng.

## 11. Các lỗi thường gặp và cách kiểm tra

| Hiện tượng | Nguyên nhân cần kiểm tra trước | Hướng xử lý |
| --- | --- | --- |
| Bot “quên” câu trước | Conversation ID thay đổi, không có Memory Advisor, repository đã mất dữ liệu hoặc cửa sổ quá ngắn. | Kiểm tra ID, đăng ký Advisor, nội dung kho nhớ và chính sách cửa sổ. |
| Người dùng nhìn thấy ngữ cảnh của người khác | Không xác minh quyền truy cập conversation ID hoặc lọc Vector Store không theo tenant. | Chặn truy cập ở máy chủ; cách ly dữ liệu và kiểm thử chéo người dùng. |
| Prompt quá dài/chi phí tăng nhanh | Thêm lịch sử nhiều lần, cửa sổ quá rộng, nhiều kết quả truy xuất trùng. | Giới hạn thông điệp/token, loại trùng, kiểm tra thứ tự Advisor. |
| Gọi call() hoạt động nhưng stream() không có hành vi mong muốn | Advisor chỉ triển khai cho call hoặc không xử lý subscription/cancel. | Chọn/viết StreamAdvisor và thử các trường hợp hoàn thành, lỗi, hủy. |
| Sau khi khởi động lại mất lịch sử | Sử dụng InMemoryChatMemoryRepository. | Thay bằng repository lưu trữ bền vững phù hợp yêu cầu. |
| Thông tin ghi nhớ cũ mâu thuẫn với dữ liệu mới | Bộ nhớ ngữ nghĩa lấy thông tin lỗi thời hoặc thiếu chính sách cập nhật. | Gắn thời gian, ưu tiên dữ liệu mới, kiểm tra nguồn chuẩn. |
| Mất/lặp thông điệp khi có nhiều câu hỏi đồng thời | Cùng conversation ID đang được xử lý song song hoặc retry không có khóa chống lặp. | Xác định thứ tự xử lý và thiết kế cập nhật nhất quán. |

**Quy trình chẩn đoán tối thiểu:** xác nhận conversation ID → kiểm tra Advisor được áp dụng → kiểm tra dữ liệu trả về từ ChatMemory/Vector Store → kiểm tra prompt sau khi bổ sung ngữ cảnh → kiểm tra kết quả và trạng thái lưu. Ở môi trường thật, chỉ dùng log đã loại dữ liệu nhạy cảm hoặc môi trường kiểm thử với dữ liệu giả.

## 12. Bài thực hành và tiêu chí hoàn thành

**Bài tập:** tạo một trợ lý “Gia sư Spring AI” có khả năng nhớ chủ đề mà mỗi người học đã chọn.

1. Cấu hình **ChatClient** cùng **MessageChatMemoryAdvisor** và **MessageWindowChatMemory**. Dùng cửa sổ đủ nhỏ để có thể quan sát sự thay đổi.
2. Tạo hai cuộc hội thoại **student-a** và **student-b**. Ở student-a nói “Tôi đang học ChatMemory”; ở student-b nói “Tôi đang học Vector Store”. Gửi câu hỏi tiếp theo ở từng cuộc hội thoại: “Tôi đang học chủ đề gì?”. Kiểm tra thông điệp lịch sử được truy xuất theo từng ID.
3. Gửi nhiều lượt ở student-a để vượt cửa sổ, rồi kiểm tra những message nào còn được lấy. Thử khởi động lại khi dùng repository in-memory và ghi nhận sự khác biệt nếu đổi sang repository bền vững.
4. Tùy chọn: thêm **LatencyAdvisor**, đo thời gian, thử yêu cầu lỗi và so sánh hành vi call/stream nếu hệ thống hỗ trợ streaming.

**Tiêu chí đạt:** (a) hai hội thoại không chia sẻ lịch sử; (b) hiểu rõ giới hạn theo message, không nhầm với token; (c) giải thích được vì sao mất dữ liệu sau restart; (d) xác định được khi nào Advisor chạy trước/sau ChatModel; (e) không ghi nội dung nhạy cảm vào log và không chấp nhận conversation ID chưa xác thực trong ứng dụng nhiều người dùng.

## 13. Câu hỏi tự kiểm tra

**1. Một Advisor có phải là nơi lưu toàn bộ lịch sử chat không?**

Không. Advisor là cơ chế tham gia xử lý yêu cầu và phản hồi. Memory Advisor **sử dụng** ChatMemory hoặc kho dữ liệu khác để đọc/ghi lịch sử, còn dữ liệu tồn tại ở tầng lưu trữ tương ứng.

**2. Nếu truyền conversation ID vào context, mô hình đã tự biết câu hỏi trước chưa?**

Chưa. Conversation ID chỉ giúp hệ thống xác định đúng cuộc hội thoại. Lịch sử phải được truy xuất và đưa vào dữ liệu gửi đến mô hình thông qua Advisor hoặc cơ chế khác.

**3. Vì sao cùng một Advisor có thể chạy trước mô hình và xử lý cả phản hồi?**

Vì Advisor thường bao quanh bước kế tiếp trong chuỗi. Nó chuẩn bị yêu cầu trước khi gọi tiếp và nhận kết quả khi bước tiếp theo hoàn tất.

**4. Cửa sổ maxMessages = 20 có bảo đảm prompt không quá 20 token không?**

Không. Nó nói đến số message được chính sách bộ nhớ quản lý; một message có thể dài hàng nghìn token. Cần giới hạn token riêng nếu ngân sách prompt đòi hỏi.

**5. Vector Store có thay thế hoàn toàn bộ nhớ hội thoại tuần tự không?**

Không. Vector Store phục vụ truy xuất theo ngữ nghĩa, có nguy cơ bỏ sót và không mặc nhiên giữ đúng thứ tự trao đổi. Nhiều tình huống cần phối hợp lịch sử gần nhất với truy xuất ngữ nghĩa và dữ liệu nguồn đáng tin cậy.

**6. Vì sao Advisor đo thời gian cho call() chưa đủ để đo stream()?**

Vì stream tạo và xử lý dữ liệu theo vòng đời reactive, có thể hoàn tất, lỗi hoặc hủy sau khi subscription. Muốn đo đúng phải quan sát vòng đời luồng, thông thường bằng StreamAdvisor phù hợp.

## 14. Ghi nhớ

**Advisor là điểm mở rộng có thứ tự trong vòng đời ChatClient.** Nó cho phép ứng dụng xử lý yêu cầu trước khi gửi mô hình và phản hồi sau khi mô hình trả kết quả. Khi kết hợp **MessageChatMemoryAdvisor**, **ChatMemory** và **ChatMemoryRepository**, cơ chế này giúp một yêu cầu độc lập truy xuất đúng lịch sử cuộc hội thoại rồi cập nhật bộ nhớ cho lần tiếp theo.

Thiết kế tốt cần đồng thời trả lời bốn câu hỏi: **Ai có quyền truy cập? Lịch sử nào được chọn? Nội dung đó được đưa vào prompt như thế nào? Khi nào và ở đâu nó được lưu lại?** Những câu trả lời này quyết định mức độ hữu ích, an toàn, chi phí và tính nhất quán của bộ nhớ trong Spring AI.
