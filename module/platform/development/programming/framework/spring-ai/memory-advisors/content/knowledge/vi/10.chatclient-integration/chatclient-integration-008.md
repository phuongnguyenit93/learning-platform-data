# Tránh gắn cùng Memory Advisor nhiều lần trong một chuỗi

Trong Spring AI, **MessageChatMemoryAdvisor** giúp ChatClient lấy lại các thông điệp đã lưu từ **ChatMemory**, bổ sung chúng vào prompt, rồi cập nhật bộ nhớ sau khi xử lý một yêu cầu hội thoại. Đây là cách thuận tiện để duy trì ngữ cảnh qua nhiều lượt. Tuy nhiên, khi cấu hình ChatClient ở nhiều lớp khác nhau, bạn có thể vô tình **đăng ký cùng một cơ chế Memory Advisor hai lần trong một chuỗi xử lý**. Khi đó, một yêu cầu có thể đi qua hai lớp cùng đọc và ghi lịch sử, dẫn đến ngữ cảnh lặp, thao tác lưu trùng, tăng token hoặc hành vi khó dự đoán.

Bài học thuộc chương **Tích hợp ChatClient** của module **SPRING_AI_MEMORY_ADVISORS**. Module tập trung vào **ChatMemory**, **ChatMemoryRepository**, các **Advisor** gắn với **ChatClient**, giới hạn cửa sổ ngữ cảnh, phối hợp với **Vector Store** và việc kiểm soát quyền riêng tư, chi phí, tính nhất quán. Riêng bài này giải quyết một quy tắc tích hợp quan trọng: **mỗi lời gọi hội thoại chỉ nên có một thành phần sở hữu chính sách đọc và ghi bộ nhớ**, trừ khi bạn thiết kế có chủ đích một quy trình khác và đã kiểm chứng từng tác động.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Chỉ ra các nơi Memory Advisor có thể được đăng ký: cấu hình **defaultAdvisors(...)**, cấu hình theo từng yêu cầu bằng **.advisors(...)** và các lớp tạo ChatClient dùng chung.
2. Phân biệt **dùng chung một ChatMemory** với **gắn cùng loại Advisor hai lần vào một request**.
3. Giải thích điều gì có thể xảy ra khi hai Memory Advisor liên tiếp cùng đọc, bổ sung và ghi lịch sử.
4. Tổ chức một **ChatClient bean** chỉ có một điểm đăng ký Memory Advisor.
5. Chọn phương án đăng ký mặc định hoặc đăng ký theo từng request, tránh kết hợp cả hai một cách vô ý.
6. Thiết lập conversation ID đúng phạm vi và không tự ghi thông điệp trùng với Advisor.
7. Kiểm tra cấu hình bằng quan sát repository, prompt và các lượt chat, kể cả khi có streaming hoặc retry.
8. Giảm nguy cơ lộ dữ liệu, tăng chi phí token và mất nhất quán khi dùng nhiều Advisor.

Kiến thức đầu vào: Java, Spring Boot, ChatClient, vai trò **UserMessage** và **AssistantMessage**, ChatMemoryRepository và khái niệm chuỗi Advisor.

## 2. Memory Advisor hoạt động như thế nào?

Một mô hình AI thường không tự nhớ những lần gọi API trước. Khi người dùng gửi câu hỏi mới, ứng dụng phải quyết định phần lịch sử nào được đưa vào prompt. **MessageChatMemoryAdvisor** đảm nhiệm việc tích hợp lịch sử khi được đăng ký với ChatClient.

~~~mermaid
sequenceDiagram
    participant U as Ứng dụng
    participant C as ChatClient
    participant A as MessageChatMemoryAdvisor
    participant M as ChatMemory
    participant L as ChatModel
    U->>C: message + conversationId
    C->>A: ChatClientRequest
    A->>M: Lấy lịch sử theo conversationId
    M-->>A: Các Message đã lưu
    A->>L: Prompt có lịch sử và câu hỏi mới
    L-->>A: Assistant response
    A->>M: Cập nhật thông điệp của lượt
    A-->>C: ChatClientResponse
    C-->>U: Câu trả lời
~~~

Đây là sơ đồ **logic** của lời gọi thông thường. Thời điểm cập nhật bộ nhớ, các message được lưu và cách xử lý streaming hoặc tool calling còn phụ thuộc phiên bản Spring AI và triển khai cụ thể.

Các thành phần liên quan:

| Thành phần | Trách nhiệm |
|---|---|
| **ChatClient** | Tạo request, áp dụng chuỗi Advisor rồi gọi ChatModel |
| **MessageChatMemoryAdvisor** | Đưa lịch sử vào ngữ cảnh và tham gia cập nhật lịch sử |
| **ChatMemory** | Giao diện thêm, lấy, xóa message theo conversation ID |
| **MessageWindowChatMemory** | Giữ số lượng message gần theo chính sách cửa sổ |
| **ChatMemoryRepository** | Lưu dữ liệu trong RAM, JDBC hoặc backend được phiên bản hỗ trợ |
| **ChatModel** | Gửi prompt tới mô hình và nhận phản hồi |

Một lần gọi có thể có nhiều **Advisor khác nhiệm vụ**, như ghi metric hoặc truy xuất tài liệu. Vấn đề của bài này xuất hiện khi có **nhiều lớp cùng thực hiện trách nhiệm bộ nhớ cho chính một lượt**.

## 3. Thế nào là “gắn cùng Memory Advisor nhiều lần”?

Xét ChatClient với chuỗi:

~~~text
ChatClient
  -> MemoryAdvisor A
     -> LoggingAdvisor
        -> MemoryAdvisor B
           -> ChatModel
~~~

Nếu A và B đều là **MessageChatMemoryAdvisor** dùng cùng **ChatMemory**, một request có thể bị xử lý bộ nhớ ở cả hai vị trí. Tên biến hoặc việc dùng đúng cùng một đối tượng Java không làm thay đổi bản chất: **hai lần đăng ký vào chuỗi** có thể là hai mắt xích xử lý.

Ngược lại, các trường hợp sau không nhất thiết là lỗi trùng:

| Tình huống | Có phải hai Memory Advisor trong cùng một request? | Giải thích |
|---|---|---|
| Hai ChatClient khác nhau chia sẻ cùng ChatMemoryRepository | **Không nhất thiết** | Mỗi ChatClient có thể chỉ có một Memory Advisor riêng |
| Một Advisor được đăng ký một lần trong **defaultAdvisors** | **Không** | Mỗi lần gọi đi qua một lớp memory |
| Một Advisor được đăng ký một lần bằng **.advisors(...)** tại request | **Không** | Memory chỉ tham gia request đó |
| Memory Advisor ở **defaultAdvisors**, rồi lại thêm ở request | **Có nguy cơ** | Cùng request có thể nhận hai lớp memory |
| Hai cấu hình khác nhau mỗi cấu hình đều thêm Memory Advisor cho cùng builder | **Có nguy cơ** | Phụ thuộc cách builder được tái sử dụng và ghép cấu hình |
| Một Memory Advisor kết hợp một Advisor truy xuất Vector Store | **Không mặc nhiên** | Hai Advisor có thể xử lý hai nguồn ngữ cảnh khác nhau |
| Có Memory Advisor và service tự gọi **memory.add(...)** cho cùng lượt | **Không phải hai Advisor**, nhưng vẫn có thể ghi trùng | Hai thành phần cùng sở hữu thao tác ghi |

**Phân biệt cần nhớ:** có nhiều nơi *sử dụng* bộ nhớ không đồng nghĩa với nhiều lần *đăng ký Advisor* vào cùng chuỗi. Hãy đánh giá theo **một request thực tế đi qua những mắt xích nào**, thay vì đếm số class hoặc số bean trong toàn bộ ứng dụng.

## 4. Điều gì xảy ra khi hai Memory Advisor chạy lồng nhau?

Giả sử repository đã có lịch sử:

~~~text
U1: "Tôi đang học Java."
A1: "Mình có thể hướng dẫn về Java."
~~~

Người dùng gửi tiếp:

~~~text
U2: "Hãy giải thích kỹ hơn."
~~~

Nếu có hai Memory Advisor A và B trong cùng chuỗi, luồng logic có thể giống:

~~~mermaid
flowchart TD
    R["Request U2"] --> A1["Memory Advisor A<br/>đọc lịch sử"]
    A1 --> B1["Memory Advisor B<br/>đọc và thêm lịch sử"]
    B1 --> L["ChatModel nhận prompt"]
    L --> B2["Memory Advisor B<br/>xử lý và lưu response"]
    B2 --> A2["Memory Advisor A<br/>xử lý và lưu response"]
    A2 --> O["Trả kết quả"]
~~~

Ví dụ minh họa **nguy cơ trùng ngữ cảnh**:

~~~text
Prompt mong đợi khi dùng một Memory Advisor:
  U1, A1, U2

Prompt có thể bị lặp khi hai Advisor cùng chèn lịch sử:
  U1, A1, U1, A1, U2
~~~

Đây là **tình huống giả định để giải thích rủi ro**, không phải cam kết mọi phiên bản Spring AI luôn tạo chính xác chuỗi trên. Tùy cách Advisor ghép prompt, cách repository cập nhật dữ liệu và chính sách cửa sổ, các triệu chứng có thể khác nhau.

Hệ quả thường cần kiểm tra:

1. **Prompt có lịch sử lặp:** token đầu vào tăng, câu trả lời có thể thiên lệch vì nội dung xuất hiện nhiều lần.
2. **Đọc bộ nhớ nhiều lần:** tăng truy vấn đến RAM/JDBC/Redis và độ trễ của request.
3. **Thao tác ghi lặp hoặc xung đột:** hai Advisor có thể cùng cập nhật UserMessage/AssistantMessage; repository có thể chứa bản sao, cắt cửa sổ sớm hoặc ghi đè tùy triển khai.
4. **Khó diễn giải message window:** maxMessages giới hạn message; việc thêm lặp làm cửa sổ dịch chuyển nhanh hơn dự kiến.
5. **Khó quan sát:** log của hai Advisor có thể trông giống hai lượt chat, dù người dùng chỉ gửi một yêu cầu.
6. **Kết quả thay đổi khi streaming hoặc retry:** thời điểm hoàn tất, hủy luồng và ghi lại lịch sử có thể tạo ra sự khác biệt.

**Không mặc định rằng hai Memory Advisor sẽ khiến ChatModel chạy hai lần.** Một chuỗi có hai Advisor thông thường vẫn có thể chỉ gọi ChatModel một lần, nhưng xử lý bộ nhớ hai lần. Số lần gọi mô hình tăng thường liên quan tới cách retry, subscribe nhiều lần hoặc tự gọi lại phần chain; cần phân tích riêng.

## 5. Nguyên nhân phổ biến: defaultAdvisors cộng thêm advisors theo request

Trong Spring AI, bạn có thể đăng ký Advisor **mặc định cho ChatClient** và **riêng cho từng lời gọi**. Mỗi cơ chế có trường hợp sử dụng hợp lý; lỗi xuất hiện khi ứng dụng dùng cả hai cho cùng chức năng mà không nhận ra.

### 5.1. Ví dụ cấu hình sai

Giả sử **memoryAdvisor** được tạo từ một ChatMemory:

~~~java
MessageChatMemoryAdvisor memoryAdvisor =
        MessageChatMemoryAdvisor.builder(chatMemory).build();

ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(memoryAdvisor)
        .build();
~~~

Đến tầng service, người viết thêm cùng Advisor lần nữa:

~~~java
String answer = client.prompt()
        .user("Hãy nhắc lại chủ đề tôi đang học.")
        .advisors(memoryAdvisor) // Đã có trong defaultAdvisors!
        .advisors(spec -> spec.param(
                ChatMemory.CONVERSATION_ID,
                conversationId
        ))
        .call()
        .content();
~~~

Việc thêm **memoryAdvisor** theo request là phần cần loại bỏ trong trường hợp này. Đừng kỳ vọng framework tự bỏ qua hai đăng ký chỉ vì chúng tham chiếu cùng một đối tượng Java.

### 5.2. Cách đúng: Advisor đăng ký mặc định một lần

~~~java
MessageChatMemoryAdvisor memoryAdvisor =
        MessageChatMemoryAdvisor.builder(chatMemory).build();

ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(memoryAdvisor)
        .build();

String answer = client.prompt()
        .user("Hãy nhắc lại chủ đề tôi đang học.")
        .advisors(spec -> spec.param(
                ChatMemory.CONVERSATION_ID,
                conversationId
        ))
        .call()
        .content();
~~~

Ở đây:

- **defaultAdvisors(memoryAdvisor)** quyết định **Advisor nào** có mặt trong chuỗi.
- **.advisors(spec -> spec.param(...))** chỉ truyền **tham số context cho Advisor** đang có, gồm conversation ID.
- Chỉ truyền **conversation ID** không có nghĩa đăng ký thêm một Memory Advisor.

Đây là mô hình đơn giản nếu **mọi lời gọi qua ChatClient đó đều cần bộ nhớ**.

### 5.3. Cách đúng khác: chỉ đăng ký Memory Advisor theo request

Nếu cùng một ChatClient phục vụ cả các lời gọi **có bộ nhớ** và **không cần bộ nhớ**, có thể không khai báo Advisor mặc định:

~~~java
MessageChatMemoryAdvisor memoryAdvisor =
        MessageChatMemoryAdvisor.builder(chatMemory).build();

ChatClient client = ChatClient.builder(chatModel)
        .build();

// Chỉ lời gọi này dùng bộ nhớ.
String answer = client.prompt()
        .user("Giải thích tiếp khái niệm trước.")
        .advisors(memoryAdvisor)
        .advisors(spec -> spec.param(
                ChatMemory.CONVERSATION_ID,
                conversationId
        ))
        .call()
        .content();
~~~

**Chọn một trong hai cách đăng ký cho từng request.** Khi code phân tán nhiều tầng, ghi rõ trong tài liệu thiết kế liệu ChatClient đã có Memory Advisor mặc định chưa.

## 6. Cấu hình Spring Boot: một điểm sở hữu rõ ràng

Một nguyên nhân khác là nhiều cấu hình Spring cùng thêm Memory Advisor vào ChatClient. Ví dụ nhóm hạ tầng tạo **ChatClient.Builder**, rồi module nghiệp vụ nhận builder và tiếp tục thêm Advisor bộ nhớ mà không biết cấu hình đã có từ trước.

Trong dự án tương đối nhỏ, có thể đặt việc xây dựng ChatMemory và ChatClient trong một cấu hình chung.

### 6.1. Bean ChatMemory và ChatMemoryRepository

Ví dụ theo các API phổ biến của Spring AI 1.x/2.0; cần có **ChatModel bean** từ model starter tương thích với dự án:

~~~java
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MemoryConfiguration {

    @Bean
    ChatMemoryRepository chatMemoryRepository() {
        return new InMemoryChatMemoryRepository();
    }

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(12)
                .build();
    }
}
~~~

Repository RAM giúp kiểm chứng nhanh; nếu dùng JDBC hay backend khác, thay **repository bean** và cấu hình hạ tầng tương ứng, không tự động thêm một Advisor mới.

### 6.2. Tạo đúng một Memory Advisor và ChatClient

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ChatClientConfiguration {

    @Bean
    MessageChatMemoryAdvisor memoryAdvisor(ChatMemory memory) {
        return MessageChatMemoryAdvisor.builder(memory).build();
    }

    @Bean
    ChatClient chatClient(
            ChatModel model,
            MessageChatMemoryAdvisor memoryAdvisor) {
        return ChatClient.builder(model)
                .defaultAdvisors(memoryAdvisor)
                .build();
    }
}
~~~

**Một bean Memory Advisor không tự chứng minh chuỗi chỉ có một Advisor.** Điều đó còn phụ thuộc các vị trí đăng ký trong code. Điểm mạnh của ví dụ là cấu hình **ChatClient bean** minh bạch: nó đăng ký Memory Advisor đúng một lần và các service chỉ nhận ChatClient.

Nếu ứng dụng đã có **ChatClient.Builder** được Spring Boot cung cấp và nhiều cấu hình dùng chung builder đó, hãy xác định rõ builder đã được tùy biến những gì. Khi không kiểm soát được lịch sử tùy biến, xây dựng cấu hình ChatClient tại một nơi có trách nhiệm rõ ràng và kiểm tra chuỗi trong kiểm thử tích hợp.

### 6.3. Service chỉ truyền conversation ID

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.stereotype.Service;

@Service
public class LearningChatService {

    private final ChatClient client;

    public LearningChatService(ChatClient client) {
        this.client = client;
    }

    public String ask(String conversationId, String question) {
        return client.prompt()
                .system("Bạn hỗ trợ học Java và Spring AI bằng tiếng Việt.")
                .user(question)
                .advisors(spec -> spec.param(
                        ChatMemory.CONVERSATION_ID, conversationId))
                .call()
                .content();
    }
}
~~~

Service không cần biết repository dùng RAM hay JDBC. Nó không tạo lại Memory Advisor và cũng không tự gọi **memory.add(...)**. Quyết định này giảm các điểm có khả năng ghi lặp.

Đây là ví dụ học tập: trong ứng dụng thật, trước khi gọi **ask(...)**, API phải xác thực người dùng và kiểm tra người đó có quyền với **conversationId**. ID do client tự nhập không phải bằng chứng sở hữu cuộc hội thoại.

## 7. Các nguồn đăng ký trùng cần rà soát

Khi thấy một request dùng nhiều lớp memory, hãy tìm những điểm cấu hình có thể chồng lên nhau:

| Nguồn | Dấu hiệu trong code | Cách khắc phục |
|---|---|---|
| ChatClient mặc định | **defaultAdvisors(memoryAdvisor)** | Chỉ đăng ký một lần tại nơi tạo client |
| Request cụ thể | **prompt().advisors(memoryAdvisor)** | Bỏ nếu client đã có cùng Memory Advisor mặc định |
| Tùy biến ChatClient.Builder | Nhiều cấu hình cùng gọi **defaultAdvisors(...)** | Quy định rõ ai sở hữu cấu hình bộ nhớ; không thêm lại |
| Factory và service | Factory thêm memory; service không biết và thêm lần nữa | Ghi rõ hợp đồng factory, chỉ truyền conversation ID trong service |
| Bộ thư viện chia sẻ của nhóm | Library tự gắn Memory Advisor; ứng dụng cũng gắn | Kiểm tra API cấu hình của library và chọn một chủ sở hữu |
| Kết hợp hai Memory Advisor khác kiểu | Hai Advisor đều đưa lịch sử cùng nguồn vào prompt | Định nghĩa rõ chính sách, tránh hai lớp cùng tái hiện một ngữ cảnh |
| Logic thủ công song song | Service tự **memory.get/add** bên cạnh Advisor | Chọn một cơ chế quản lý lịch sử cho cùng lượt |
| Luồng retry hoặc tool loop | Nhiều lần chạy qua đoạn ghi bộ nhớ | Xác định số lần xử lý và chống ghi trùng khi cần |

Chú ý: **Spring Bean tồn tại không nhất thiết đồng nghĩa bean đó đã được đăng ký vào Advisor Chain.** Ngược lại, một Advisor có thể được tạo trực tiếp bằng builder mà không phải bean. Vì thế, rà soát cả cấu hình Spring và những lời gọi ChatClient thực tế.

### 7.1. Hai loại Memory Advisor khác nhau không mặc nhiên là hợp lệ

Một dự án có thể dùng hai cơ chế xử lý lịch sử, chẳng hạn một Advisor đưa các message theo role vào prompt và một Advisor khác ghép lịch sử thành văn bản. Dù tên class khác nhau, nếu cả hai dựa trên **cùng lịch sử** và cùng tạo ngữ cảnh cho model, prompt vẫn có thể bị lặp.

Hãy mô tả rõ **nguồn dữ liệu, trách nhiệm đọc, trách nhiệm ghi và vị trí trong chain** của mỗi Advisor. Đừng chỉ kiểm tra trùng theo tên class hoặc so sánh tham chiếu đối tượng.

### 7.2. Nhiều ChatClient dùng chung bộ nhớ

Hai ChatClient có thể chia sẻ **ChatMemoryRepository** để các lần gọi từ hai kênh truy cập cùng cuộc hội thoại, ví dụ web và ứng dụng di động. Điều đó **khác** với việc một request đi qua hai Memory Advisor lồng nhau.

Tuy nhiên, khi nhiều ChatClient cùng ghi vào một conversation ID, ứng dụng vẫn phải xem xét thứ tự ghi, idempotency, phân quyền và cập nhật đồng thời. Chia sẻ repository không tự động giải quyết các yêu cầu này.

## 8. Phát hiện trùng bằng cách quan sát luồng thực tế

Chỉ nhìn thấy hai khai báo Memory Advisor trong mã nguồn chưa đủ để kết luận một request thực sự chạy qua cả hai. Cũng không nên chờ người dùng phản ánh “trợ lý nhắc lại câu cũ” mới bắt đầu kiểm tra. Cần quan sát **cấu hình, lời gọi đến bộ nhớ và prompt thực sự đi tới ChatModel**.

Một quy trình chẩn đoán có thể bắt đầu từ:

1. Xác định **ChatClient bean hoặc factory** mà endpoint đang dùng.
2. Liệt kê tất cả nơi thêm **defaultAdvisors** và **.advisors(...)** trên đường đi của endpoint đó.
3. Phân biệt **thêm Advisor** với **truyền tham số context** qua **.advisors(spec -> spec.param(...))**.
4. Xác định **ChatMemory** và **ChatMemoryRepository** mà từng Advisor sử dụng; kiểm tra chúng trỏ cùng kho hay khác kho.
5. Gửi một lượt có nội dung cố định trong một conversation ID mới; quan sát số lần đọc/ghi bộ nhớ và nội dung prompt.
6. Đọc lại lịch sử qua repository. Xem có message lặp, thứ tự khác thường hoặc mất nội dung do cắt cửa sổ sớm không.
7. Lặp lại với request thứ hai để quan sát việc đưa lịch sử vào prompt. Với streaming, kiểm tra cả trường hợp hoàn tất và hủy sớm.

### 8.1. Instrument ChatMemory để đếm thao tác

Ví dụ sau tạo lớp bọc quanh **ChatMemory** để theo dõi số lần gọi **get** và **add** trong môi trường kiểm thử. Class chỉ đếm sự kiện; nội dung người dùng không bị đưa vào log.

~~~java
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.Message;

public final class CountingChatMemory implements ChatMemory {

    private final ChatMemory delegate;
    private final AtomicInteger reads = new AtomicInteger();
    private final AtomicInteger writes = new AtomicInteger();

    public CountingChatMemory(ChatMemory delegate) {
        this.delegate = delegate;
    }

    @Override
    public void add(String conversationId, List<Message> messages) {
        writes.incrementAndGet();
        delegate.add(conversationId, messages);
    }

    @Override
    public List<Message> get(String conversationId) {
        reads.incrementAndGet();
        return delegate.get(conversationId);
    }

    @Override
    public void clear(String conversationId) {
        delegate.clear(conversationId);
    }

    public int getReadCount() {
        return reads.get();
    }

    public int getWriteCount() {
        return writes.get();
    }
}
~~~

Sử dụng lớp bọc này khi tạo Memory Advisor trong bài kiểm thử:

~~~java
ChatMemory underlying = MessageWindowChatMemory.builder()
        .chatMemoryRepository(new InMemoryChatMemoryRepository())
        .maxMessages(20)
        .build();

CountingChatMemory countingMemory =
        new CountingChatMemory(underlying);

MessageChatMemoryAdvisor advisor =
        MessageChatMemoryAdvisor.builder(countingMemory).build();
~~~

Để đoạn trên chạy, thêm các import của **MessageWindowChatMemory**, **InMemoryChatMemoryRepository** và **MessageChatMemoryAdvisor** tương ứng. Khi kiểm tra, dùng **underlying.get(id)** để đọc trạng thái, tránh thao tác kiểm thử tự làm tăng biến đếm **reads** của lớp bọc.

**Cách diễn giải kết quả:** một request có hai Memory Advisor sử dụng chung CountingChatMemory có thể tạo nhiều lần đọc/ghi hơn cấu hình một Advisor. Dù vậy, không nên khẳng định chính xác “một request luôn gọi get một lần và add một lần” trên mọi phiên bản và mọi chế độ call/stream. Hãy lấy cấu hình **một Advisor** làm baseline, rồi so sánh với cấu hình bị nghi trùng trong cùng điều kiện.

Nếu hai Advisor sử dụng **hai ChatMemory khác nhau**, phải bọc và quan sát cả hai; một bộ đếm duy nhất sẽ không thấy mọi hoạt động.

### 8.2. Kiểm tra prompt thay vì chỉ nhìn phản hồi AI

Ví dụ người dùng đưa một câu độc nhất ở lượt đầu:

~~~text
U1: "Từ khóa ghi nhớ thử nghiệm là MUA-XANH-47."
A1: "Đã ghi nhận trong ngữ cảnh hiện tại."
U2: "Từ khóa vừa nhắc đến là gì?"
~~~

Khi dùng Memory Advisor đúng một lần, prompt của lượt 2 thường gồm một bản lịch sử phù hợp và câu hỏi hiện tại. Nếu hai Advisor cùng chèn lịch sử, chuỗi ở lượt 2 có thể lặp U1/A1.

**Đừng dùng câu trả lời của mô hình làm bằng chứng duy nhất**: mô hình có thể đoán đúng dù prompt chứa bản sao. Kiểm chứng đáng tin cậy nên quan sát **các Message được gửi vào ChatModel giả lập** trong test hoặc xem request đã được ghi nhận tại tầng kiểm thử có quyền phù hợp.

Không ghi toàn bộ prompt thật của người dùng vào log production chỉ để điều tra vấn đề này. Có thể dùng dữ liệu giả, thống kê độ dài prompt và số lần xuất hiện của một marker test.

### 8.3. Kiểm tra sau mỗi lần cập nhật

Đối với một lượt đã hoàn tất, so sánh message trong ChatMemoryRepository theo conversation ID. Quan sát số phần tử, loại và thứ tự message. Nếu là **MessageWindowChatMemory**, cần tính đến **maxMessages** và cách xử lý SystemMessage. Đừng mặc định mọi lần ghi trùng đều tạo ra hai bản sao có thể nhìn thấy: repository có thể thay thế danh sách, cắt bớt hoặc ghi lại theo cách khác.

## 9. Trùng Memory Advisor và message window

Giả sử cửa sổ cấu hình **maxMessages = 6**; mỗi lượt bình thường có USER và ASSISTANT. Sau ba lượt đơn giản, cửa sổ có thể đầy:

~~~text
U1, A1, U2, A2, U3, A3
~~~

Khi người dùng gửi lượt mới, MessageWindowChatMemory có thể loại cặp cũ nhất để giữ các message gần đây. Nếu logic lưu bị lặp hoặc nội dung prompt bị chèn hai lần, số message hữu ích có thể thấp hơn dự kiến và các thông điệp quan trọng ra khỏi ngữ cảnh sớm hơn.

| Cấu hình | Hành vi mong đợi | Nguy cơ khi ghi hoặc chèn trùng |
|---|---|---|
| **maxMessages=6**, không có tool call | Giữ các message gần nhất theo giới hạn | Nhiều vị trí dành cho nội dung lặp |
| Có **SystemMessage** | Chịu quy tắc xử lý riêng cho message hệ thống | Không được giả định đếm giống USER/ASSISTANT |
| Có **TOOL** và message trung gian | Phải quan sát đúng những message được lưu | Có thể thiếu quan hệ tool call/response sau khi cắt |
| Có **streaming** | Lưu khi phù hợp với vòng đời phản hồi | Hủy stream hoặc ghi lặp làm lịch sử khó dự đoán |
| Có **retry** | Quyết định rõ lượt nào được xem là hoàn tất | Có thể chạy lại thao tác không idempotent |

**maxMessages là giới hạn theo số thông điệp**, không phải cơ chế phát hiện và loại bỏ mọi thông điệp trùng nội dung. Không nên dùng việc giảm maxMessages để “chữa” lỗi trùng Memory Advisor; cần sửa ngay cấu hình chuỗi.

## 10. Streaming, retry và tool calling

### 10.1. Streaming khác call thông thường

Một ChatClient hỗ trợ cả:

~~~java
String response = client.prompt()
        .user("Giải thích tiếp.")
        .advisors(spec -> spec.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
~~~

và:

~~~java
Flux<String> chunks = client.prompt()
        .user("Giải thích tiếp.")
        .advisors(spec -> spec.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .stream()
        .content();
~~~

Ví dụ thứ hai cần import **reactor.core.publisher.Flux**. Luồng streaming chỉ có thể cập nhật lịch sử hoàn chỉnh khi Advisor và pipeline nhận được các tín hiệu phù hợp. Nếu stream bị lỗi hoặc hủy, dữ liệu lưu có thể khác với một lời gọi **call()** thành công.

Khi kiểm tra trùng đăng ký trong streaming, phải xác nhận cả **đường StreamAdvisor** chứ không chỉ CallAdvisor. Đừng gọi **subscribe()** nhiều lần trên một Publisher lạnh chỉ để “xem kết quả”, vì mỗi subscription có thể kích hoạt một lần xử lý mới. Trường hợp đó có thể tạo tác động lặp ngay cả khi chuỗi chỉ có một Memory Advisor.

### 10.2. Retry có thể tạo thao tác lặp dù chỉ có một Advisor

Giả sử request đã ghi lịch sử, nhưng client gặp timeout trước khi nhận phản hồi và gửi lại cùng yêu cầu. Một Memory Advisor được đăng ký đúng một lần cho mỗi request vẫn có thể xử lý **hai request riêng biệt**.

Với yêu cầu cần chống trùng nghiêm ngặt, ứng dụng phải xác định **idempotency key**, trạng thái lượt, điều kiện retry và cách hòa giải dữ liệu. Không nhầm vấn đề retry với vấn đề **hai Memory Advisor trong một chain**: chúng có thể cùng xuất hiện nhưng phải được chẩn đoán riêng.

### 10.3. Tool calling tạo thêm nhiều message

Một lượt có công cụ có thể bao gồm:

~~~text
USER: hỏi tình trạng đơn hàng
ASSISTANT: yêu cầu gọi công cụ
TOOL: trả trạng thái
ASSISTANT: trả lời cuối
~~~

Tùy phiên bản, **ToolCallingAdvisor**, vị trí các Advisor và cơ chế lưu, Memory Advisor có thể quan sát chỉ một phần hoặc nhiều message của chu kỳ này. Khi đăng ký trùng Memory Advisor, việc diễn giải lịch sử càng khó. Để phục vụ audit hoặc phát lại chính xác tool cycle, hãy kiểm tra luồng message thực tế và thiết kế lưu sự kiện riêng nếu cần.

## 11. Khi nào cần nhiều thành phần liên quan tới bộ nhớ?

Đôi khi một ứng dụng cần nhiều nguồn ngữ cảnh, nhưng mỗi thành phần phải có trách nhiệm độc lập và quy tắc phối hợp rõ ràng.

| Nguồn | Nhiệm vụ | Điều cần kiểm soát |
|---|---|---|
| **ChatMemory** | Lấy những message hội thoại gần theo conversation ID | Cửa sổ, thứ tự, quyền truy cập |
| **ChatMemoryRepository** | Lưu và truy xuất message cho ChatMemory | Vòng đời, khả năng phục hồi, đồng thời |
| **Vector Store** | Truy xuất thông tin liên quan theo ngữ nghĩa | Bộ lọc tenant/user, độ chính xác và thời hạn dữ liệu |
| **Kho transcript** | Lưu lịch sử đầy đủ để người dùng xem hoặc audit | Retention, quyền xóa, quyền đọc |
| **Kho hồ sơ người dùng có cấu trúc** | Lưu sở thích hoặc dữ kiện được phép tái sử dụng | Nguồn dữ liệu, xác nhận và quyền riêng tư |

Một Advisor dùng ChatMemory và một Advisor dùng Vector Store **không nhất thiết là đăng ký trùng**. Nhưng nếu cả hai đều đưa **cùng thông điệp lịch sử** vào prompt, chúng vẫn có thể tạo ngữ cảnh lặp. Giải pháp là phân định rõ dữ liệu và giới hạn mỗi nguồn, không đơn giản đếm số Advisor.

Ví dụ: lịch sử hội thoại gần lấy từ MessageWindowChatMemory; tài liệu tra cứu dùng Vector Store; transcript đầy đủ lưu ở kho nghiệp vụ riêng. Các cơ chế này phục vụ nhu cầu khác nhau. Không tạo thêm Memory Advisor chỉ vì muốn có persistence hoặc vector retrieval: đó là trách nhiệm của repository hoặc Advisor truy xuất thích hợp.

## 12. Bảo mật, chi phí và tính nhất quán

Việc đăng ký Memory Advisor nhiều lần không chỉ ảnh hưởng code mà có thể tác động tới trải nghiệm và vận hành:

**Chi phí:** nếu lịch sử bị chèn hai lần, số token đầu vào có thể tăng dù số lượt người dùng không thay đổi. Mỗi lần đọc/ghi bộ nhớ lặp còn làm tăng tải JDBC/Redis. Hãy theo dõi token thực tế của mô hình và số lần truy cập repository, không chỉ độ dài câu trả lời.

**Quyền riêng tư:** mỗi lần chèn lịch sử là thêm dữ liệu hội thoại vào prompt đi tới mô hình. Một Advisor ghi log hoặc truy xuất đứng ở vị trí khác trong chain có thể nhìn thấy tập message khác nhau. Nếu lịch sử bị nhân đôi, lượng dữ liệu nhạy cảm được xử lý cũng có thể tăng.

**Phân quyền:** conversation ID phải được gắn với người dùng/tenant đã xác thực trước khi đọc hoặc ghi. Hai Memory Advisor không bổ sung lớp bảo vệ; nếu thiếu kiểm tra quyền, chúng có thể làm tăng mức độ lộ dữ liệu.

**Tính nhất quán:** thao tác ghi nhiều lần, retry, streaming và nhiều request đồng thời có thể gây trùng, mất cập nhật hoặc thứ tự sai. Với các ứng dụng có yêu cầu nghiêm ngặt, cần kiểm chứng các bất biến của một lượt và chiến lược đồng bộ theo conversation ID.

**Quan sát vận hành:** khi ghi log, dùng marker tổng hợp, tên Advisor và thống kê số lần đọc/ghi; tránh log nguyên prompt, API key, message hệ thống, dữ liệu công cụ hoặc thông tin người dùng.

## 13. Bảng xử lý lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
|---|---|---|
| Câu hỏi cũ xuất hiện hai lần trong prompt | Có hai Memory Advisor cùng chèn lịch sử | Rà soát defaultAdvisors và advisors theo request; kiểm tra prompt test |
| Repository tăng số message nhanh bất thường | Có thao tác add lặp hoặc retry | Quan sát CountingChatMemory, kiểm tra trạng thái lượt |
| Lịch sử bị cắt sớm | MessageWindowChatMemory phải xử lý message lặp | Sửa nguồn trùng, kiểm tra maxMessages và thứ tự |
| Cùng một request gọi repository nhiều lần | Hai Advisor hoặc logic thủ công bổ sung | So sánh số thao tác với baseline một Advisor |
| Log hiển thị nhiều lần xử lý memory | Advisor lồng nhau, retry hoặc nhiều subscription | Gắn correlation ID, phân biệt request và lần đăng ký |
| ChatClient không nhớ lượt trước | Không đăng ký Memory Advisor hoặc conversation ID sai | Kiểm tra cấu hình ChatClient, ID và repository |
| Có ChatMemory bean nhưng không có hiệu quả | Bean chưa được gắn vào Advisor của ChatClient đang dùng | Kiểm tra nơi xây client thực tế |
| Mỗi request có lịch sử riêng | Tạo InMemoryChatMemoryRepository mới cho từng request | Dùng repository bean chia sẻ có vòng đời phù hợp |
| Lịch sử bị trộn giữa người dùng | Dùng chung ID hoặc bỏ qua kiểm tra owner/tenant | Xác thực và kiểm tra quyền theo ID |
| Streaming tạo kết quả lặp | Subscribe nhiều lần hoặc pipeline retry | Kiểm tra số subscription và lifecycle của Flux |
| Model vẫn gọi một lần nhưng token tăng | Hai Advisor cùng thêm lịch sử trước model | Kiểm tra số message trong prompt thực tế |
| Chuyển JDBC/Redis nhưng lỗi vẫn còn | Thay nơi lưu, chưa sửa chuỗi Advisor trùng | Kiểm tra logic đăng ký, không quy lỗi cho backend |

## 14. Thực hành kiểm chứng

### Bài 1 — Phân loại cấu hình

Với từng trường hợp sau, quyết định có nguy cơ gắn Memory Advisor trùng không:

1. ChatClient A dùng một Memory Advisor mặc định; ChatClient B dùng một Memory Advisor mặc định và cùng repository.
2. ChatClient A dùng một Memory Advisor mặc định; mỗi request của A lại thêm cùng Advisor.
3. ChatClient chỉ truyền **ChatMemory.CONVERSATION_ID** qua **.advisors(spec -> spec.param(...))**.
4. ChatClient A có một Memory Advisor nhưng service đồng thời tự gọi **memory.add(...)** cho cùng lượt.

**Đáp án gợi ý:** (1) không mặc nhiên trùng trong cùng chain; (2) có nguy cơ đăng ký trùng; (3) chỉ truyền tham số, không thêm Advisor; (4) có nguy cơ ghi trùng dù chuỗi có một Advisor.

### Bài 2 — Sửa ChatClient cấu hình sai

Được cho đoạn code:

~~~java
ChatClient client = ChatClient.builder(model)
        .defaultAdvisors(memoryAdvisor)
        .build();

String answer = client.prompt()
        .user(question)
        .advisors(memoryAdvisor)
        .advisors(spec -> spec.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
~~~

Hãy sửa để mỗi request chỉ đi qua một Memory Advisor mà vẫn truyền được conversation ID. Giải thích vì sao xóa **.advisors(memoryAdvisor)** theo request là thay đổi cần thiết, còn **.advisors(spec -> spec.param(...))** vẫn phải được giữ lại.

### Bài 3 — Quan sát thao tác bộ nhớ

Dùng CountingChatMemory ở mục 8.1 với một repository RAM. Gửi hai lượt trong cùng ID qua ChatClient đã đăng ký một Memory Advisor, ghi số lần đọc/ghi. Tạo thêm một cấu hình thử nghiệm có cùng Advisor ở cả default và request để so sánh.

**Tiêu chí đạt:** phân biệt được số lần gọi ChatModel với số lần xử lý ChatMemory; đọc lại message bằng đối tượng memory gốc để tránh làm sai bộ đếm.

### Bài 4 — Đối chiếu prompt với dữ liệu cố định

Tạo một ChatModel giả lập ghi nhận danh sách **Message** đầu vào thay vì gọi dịch vụ thật. Gửi hai lượt với conversation ID cố định và marker riêng như **MUA-XANH-47**. Kiểm tra marker chỉ xuất hiện theo số lần dự kiến trong prompt.

**Tiêu chí đạt:** đánh giá bằng dữ liệu thực sự đi vào ChatModel, không dựa vào khả năng mô hình trả lời đúng.

### Bài 5 — Streaming và retry

Cho ứng dụng trả nội dung bằng **stream().content()**. Thiết kế hai phép thử: stream hoàn tất và stream bị hủy sớm. Ghi lại số lần subscription và trạng thái lưu trong repository. Tiếp theo, giả lập retry cùng một request.

**Tiêu chí đạt:** phân biệt được một Memory Advisor được dùng nhiều lần bởi **những lần thực thi riêng** với hai Memory Advisor được đăng ký trong **cùng một chuỗi**.

### Bài 6 — Nhiều nguồn ngữ cảnh

Một trợ lý dùng ChatMemory cho các lượt gần, Vector Store cho tài liệu liên quan và kho transcript cho lịch sử đầy đủ. Hãy vẽ sơ đồ các thành phần và ghi rõ nơi nào **đọc**, nơi nào **ghi** và nơi nào **kiểm tra quyền**.

**Tiêu chí đạt:** không có hai thành phần cùng tự ý ghi lại một cặp USER–ASSISTANT; dữ liệu được lấy từ Vector Store có bộ lọc người dùng/tenant.

## 15. Câu hỏi tự kiểm tra

1. Memory Advisor được gắn mặc định và gắn theo request khác nhau như thế nào?
2. Vì sao **.advisors(spec -> spec.param(...))** không đồng nghĩa với đăng ký thêm một Advisor?
3. Hai ChatClient chia sẻ một ChatMemoryRepository có nhất thiết bị coi là gắn trùng Memory Advisor không?
4. Nếu hai Advisor cùng chèn lịch sử, điều gì có thể xảy ra với prompt và chi phí token?
5. Vì sao không thể kết luận luôn có hai lần gọi ChatModel khi một chuỗi có hai Memory Advisor?
6. Trường hợp nào service tự gọi **memory.add(...)** có thể gây tác động tương tự đăng ký trùng?
7. Làm sao biết một request đã thực sự dùng ChatClient bean nào?
8. Vì sao số bean Memory Advisor trong Spring Context không đủ để xác định số mắt xích trong chain?
9. Vì sao nên so sánh cấu hình một Advisor với cấu hình nghi trùng khi dùng bộ đếm read/write?
10. Tại sao không nên dùng câu trả lời tự nhiên của model làm bằng chứng duy nhất?
11. Vì sao **maxMessages** không phải công cụ chống thông điệp trùng?
12. Streaming, retry và tool calling tạo thêm khó khăn gì khi kiểm chứng lịch sử?
13. Khi nào Advisor truy xuất Vector Store không được xem là Memory Advisor trùng?
14. Conversation ID cần được kiểm tra như thế nào để tránh lộ lịch sử giữa các tài khoản?

## 16. Ghi nhớ

**Một Memory Advisor có thể dùng lại qua nhiều lượt hoặc nhiều ChatClient, nhưng với mỗi request cần biết rõ chuỗi đang chứa bao nhiêu lần xử lý bộ nhớ.** Nếu đã đăng ký **MessageChatMemoryAdvisor** bằng **defaultAdvisors(...)**, tầng gọi thông thường chỉ cần truyền **conversation ID** qua tham số Advisor, không thêm lại cùng Advisor theo request.

Khi nghi ngờ cấu hình trùng, hãy kiểm tra cả **nơi tạo ChatClient**, **defaultAdvisors**, **.advisors(...)**, các factory dùng chung và logic ghi thủ công. Sau đó quan sát số thao tác ChatMemory và prompt thật trong test. Sửa điểm đăng ký trùng giúp giữ lịch sử rõ ràng, giảm token, tránh ghi lặp và bảo vệ tính nhất quán; những yêu cầu như phân quyền, retention, streaming và retry vẫn cần được thiết kế riêng.

### Tài liệu tham khảo

- [Spring AI Reference — Chat Client](https://docs.spring.io/spring-ai/reference/api/chatclient.html): cách khai báo defaultAdvisors, advisors theo request và truyền tham số context.
- [Spring AI Reference — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): ChatMemory, ChatMemoryRepository và các Memory Advisor.
- [Spring AI Reference — Advisors](https://docs.spring.io/spring-ai/reference/api/advisors.html): chuỗi Advisor và thứ tự xử lý request/response.
