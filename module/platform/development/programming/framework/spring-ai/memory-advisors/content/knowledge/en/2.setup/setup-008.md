# Phân biệt cấu hình tự động với cấu hình bean thủ công

> **Chương:** Thiết lập  
> **Module:** SPRING_AI_MEMORY_ADVISORS  
> **Trọng tâm:** Phân biệt những thành phần Spring Boot/Spring AI có thể tạo từ starter và cấu hình với những thành phần ứng dụng chủ động khai báo bằng **@Bean**. Áp dụng trực tiếp vào **ChatClient**, **ChatMemory**, **ChatMemoryRepository** và các Memory Advisor, đồng thời cân nhắc quyền riêng tư, chi phí, giới hạn cửa sổ hội thoại và khả năng vận hành.

## 1. Mục tiêu của bài

Sau bài học, bạn có thể:

1. Giải thích **auto-configuration** trong Spring Boot hoạt động khi nào và khác gì với khai báo **@Bean**.
2. Xác định thành phần nào của ứng dụng Spring AI được tạo sẵn theo classpath/cấu hình, và thành phần nào cần chủ động nối vào **ChatClient**.
3. Cấu hình một ChatClient đơn giản bằng **ChatClient.Builder** do Spring AI cung cấp.
4. Tạo **ChatMemoryRepository**, **ChatMemory**, **MessageChatMemoryAdvisor** và **ChatClient** bằng Java Configuration để kiểm soát chính sách lưu lịch sử.
5. Kết hợp tự động và thủ công mà không tạo bean trùng, tiêm nhầm bean hoặc vô tình để nhiều hội thoại dùng chung bộ nhớ.
6. Chẩn đoán các lỗi thiết lập thường gặp bằng thông tin bean, điều kiện tự cấu hình và một phép thử hội thoại tối thiểu.

## 2. Hai cơ chế cấu hình là gì?

### 2.1. Cấu hình tự động (auto-configuration)

**Spring Boot auto-configuration** là cơ chế Spring Boot xem các thư viện có trên classpath, cấu hình môi trường và những bean đã được khai báo, rồi **có điều kiện** tạo các bean hoặc áp dụng thiết lập mặc định phù hợp.

Trong Spring AI, khi có starter cho nhà cung cấp mô hình và thông tin kết nối hợp lệ, hệ thống **có thể** tự tạo **ChatModel** tương ứng và cung cấp **ChatClient.Builder** để ứng dụng xây dựng client. Những bean thực sự có mặt phụ thuộc **phiên bản Spring AI**, starter đang sử dụng, thuộc tính được bật/tắt và các bean do ứng dụng đã khai báo.

**Điểm cần ghi nhớ:** auto-configuration không có nghĩa mọi tính năng đều bật. Đặc biệt, có ChatClient.Builder hoặc ChatModel **không đồng nghĩa** đã có Memory Advisor gắn vào mọi lời gọi, cũng không bảo đảm lịch sử hội thoại đang được lưu bền vững.

### 2.2. Cấu hình bean thủ công

**Cấu hình thủ công** là việc lập trình viên khai báo trực tiếp đối tượng và mối quan hệ phụ thuộc, thường bằng phương thức **@Bean** trong lớp **@Configuration**, hoặc bằng các stereotype như **@Component**, **@Service** khi phù hợp.

Ví dụ, ứng dụng có thể tự quyết định:

- Repository nào lưu thông điệp và lưu trong RAM hay lưu bền vững.
- ChatMemory nào áp dụng chính sách cửa sổ và giới hạn bao nhiêu message.
- Memory Advisor nào được gắn vào ChatClient và theo thứ tự nào.
- Có bao nhiêu ChatClient phục vụ các nghiệp vụ khác nhau, mỗi client có advisor gì.

Khi ứng dụng tự tạo **ChatMemory**, Spring không cần suy đoán chính sách “nhớ bao lâu” từ một lựa chọn mặc định. Chính sách được thể hiện rõ bằng mã.

### 2.3. Không phải lựa chọn “một trong hai”

Một hệ thống thông dụng kết hợp cả hai:

- **Tự động:** starter tạo kết nối đến nhà cung cấp và **ChatClient.Builder**.
- **Thủ công:** ứng dụng tạo **ChatMemory**, chọn Memory Advisor, dựng **ChatClient** và bảo vệ conversation ID.

Vì vậy, câu hỏi đúng hơn là: **“Bean nào được tạo bởi cơ chế nào, ai chịu trách nhiệm cấu hình và có thể kiểm tra nó ở đâu?”**

## 3. Mô hình tạo bean và luồng gọi ChatClient

~~~mermaid
flowchart TD
    D["Dependencies + cấu hình Spring Boot"]
    AC["Auto-configuration theo điều kiện"]
    B["Bean ChatModel / ChatClient.Builder<br/>(khi điều kiện phù hợp)"]
    JC["Java @Configuration do ứng dụng viết"]
    RM["ChatMemoryRepository + ChatMemory"]
    AD["Memory Advisor"]
    CC["ChatClient đã chọn các Advisor"]
    APP["Ứng dụng gọi ChatClient"]
    MODEL["ChatModel gọi nhà cung cấp"]
    D --> AC --> B
    JC --> RM --> AD
    B --> CC
    AD --> CC
    CC --> APP
    APP --> MODEL
~~~

Sơ đồ minh họa kiểu cấu hình **kết hợp**. Dù ChatClient.Builder được tạo tự động, ứng dụng vẫn có thể tự cấu hình và tạo bean ChatClient. Sau khi ứng dụng khởi động, cơ chế dependency injection sẽ cung cấp các bean đã hoàn thiện cho service.

Đừng nhầm **thời điểm tạo bean** với **vòng đời từng yêu cầu**:

| Giai đoạn | Điều gì xảy ra? |
| --- | --- |
| Khởi động ứng dụng | Spring đọc cấu hình, đánh giá điều kiện, tạo bean và nối các dependency. |
| Gọi ChatClient | Ứng dụng tạo yêu cầu, các Advisor được kích hoạt theo chuỗi rồi gọi ChatModel. |
| Đọc/ghi bộ nhớ | Memory Advisor dùng ChatMemory theo conversation ID và chính sách của ứng dụng. |
| Khởi động lại | Bean được tạo lại; dữ liệu có còn hay không phụ thuộc repository dùng bộ nhớ tạm hay lưu trữ bền vững. |

**@Bean** tạo một bean được quản lý trong Spring context; **Memory Advisor** là đối tượng sẽ được ChatClient sử dụng khi xử lý yêu cầu. Hai khái niệm này nằm ở hai lớp trách nhiệm khác nhau.

## 4. Các thành phần cần phân biệt trong Spring AI

| Thành phần | Vai trò | Cách thiết lập phổ biến | Điều phải kiểm tra |
| --- | --- | --- | --- |
| **ChatModel** | Gửi prompt đến provider và nhận kết quả. | Starter/provider auto-configuration hoặc bean tự định nghĩa. | Model/provider được chọn, API key, endpoint và bean thực sự tồn tại. |
| **ChatClient.Builder** | Builder tạo ChatClient. | Spring AI có thể tự cung cấp khi điều kiện phù hợp. | Không tiêm được builder nếu auto-configuration bị thiếu hoặc tắt. |
| **ChatClient** | API ứng dụng để gọi mô hình và áp dụng Advisor. | Ứng dụng thường tự gọi **builder.build()** hoặc khai báo **@Bean**. | Có đúng advisor mong muốn và đúng bean cho từng service không? |
| **ChatMemoryRepository** | Lưu các thông điệp theo conversation ID. | Tự khai báo hoặc dùng auto-configuration của loại repository có hỗ trợ. | Đang dùng RAM, JDBC hay backend nào? Có dữ liệu bền vững không? |
| **ChatMemory** | Chọn, giữ hoặc quản lý thông điệp theo chính sách bộ nhớ. | Thường do ứng dụng khai báo để chọn chiến lược và tham số. | Cửa sổ tính theo message hay token? Thông điệp nào được giữ? |
| **Memory Advisor** | Đưa bộ nhớ vào luồng yêu cầu/phản hồi ChatClient. | Ứng dụng tạo và gắn bằng **defaultAdvisors(...)** hoặc **advisors(...)**. | Đã gắn thật chưa, đã truyền đúng conversation ID chưa? |
| **Vector Store** | Truy xuất thông tin tương đồng theo embedding. | Có thể auto-config với starter backend hoặc cấu hình thủ công. | Cấu hình embedding, quyền dữ liệu, bộ lọc theo tenant và chính sách truy xuất. |

Không nên suy từ tên interface rằng chắc chắn Spring AI đang cung cấp một bean mặc định của interface đó. Ví dụ, một bản cài có thể có **ChatMemoryRepository** được tự cấu hình nhưng vẫn chưa có **MessageChatMemoryAdvisor** trong ChatClient.

## 5. Chuẩn bị dự án cho cả hai cách cấu hình

Ví dụ sử dụng **Spring Boot** và **Spring AI** theo nhánh API có các lớp **ChatClient**, **MessageChatMemoryAdvisor**, **MessageWindowChatMemory** và **ChatMemoryRepository**.

### 5.1. Chọn dependency

Dự án cần tối thiểu:

- Starter Spring AI phù hợp với ChatModel định dùng, ví dụ **spring-ai-starter-model-openai**, hoặc starter của provider khác.
- Bộ phiên bản Spring AI phù hợp với Spring Boot thông qua BOM/dependency management của dự án.
- Dependency Spring AI cung cấp ChatClient và các kiểu ChatMemory; nhiều starter model đã kéo theo thư viện lõi cần thiết.
- Nếu muốn repository bền vững hoặc Vector Store: bổ sung starter/backend tương ứng và thông số kết nối.

Ví dụ một đoạn **Gradle** trong dự án đã thiết lập Spring Boot plugin và Spring AI BOM:

~~~groovy
dependencies {
    implementation "org.springframework.ai:spring-ai-starter-model-openai"

    // Chỉ thêm khi cần repository hoặc Vector Store cụ thể.
    // Các starter backend và phiên bản phải phù hợp với BOM dự án.
}
~~~

Đây là ví dụ chọn **starter model**, không phải một file build.gradle hoàn chỉnh. Tên artifact, điều kiện tạo bean và thuộc tính cấu hình có thể thay đổi giữa các phiên bản Spring AI; hãy đối chiếu tài liệu của **phiên bản thực tế** trước khi sao chép sang dự án khác.

Với provider OpenAI, có thể đưa API key qua biến môi trường **SPRING_AI_OPENAI_API_KEY** để Spring Boot ánh xạ vào cấu hình **spring.ai.openai.api-key**. Không commit khóa thật vào Git và không ghi khóa trong tài liệu hoặc log.

### 5.2. Tách “cấu hình kết nối” khỏi “chính sách bộ nhớ”

- **Kết nối mô hình:** provider, endpoint, credential, model, retry và timeout.
- **Chính sách bộ nhớ:** lưu ở đâu, giới hạn cửa sổ, ID nào dùng cho hội thoại, bao giờ xóa lịch sử.
- **Kết nối vào yêu cầu:** Advisor nào đưa thông điệp vào prompt và ghi phản hồi.

Ba nhóm quyết định này không nên được mặc định xem là cùng một cấu hình.

## 6. Cách A — Dùng tự động cấu hình để có ChatClient cơ bản

Giả sử dự án đã thêm starter cho ChatModel, cấu hình kết nối hợp lệ và auto-configuration tạo được **ChatClient.Builder**. Ứng dụng có thể tận dụng builder mà không phải tự viết lớp **@Configuration** cho provider.

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
public class BasicAssistant {

    private final ChatClient chatClient;

    public BasicAssistant(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public String answer(String question) {
        return chatClient.prompt()
                .user(question)
                .call()
                .content();
    }
}
~~~

Khi Spring tạo **BasicAssistant**, nó tìm bean **ChatClient.Builder**, tiêm vào constructor rồi ứng dụng dùng builder tạo client.

**Điểm thuận lợi:** ít mã cấu hình, starter chịu trách nhiệm nhiều thiết lập phụ thuộc provider, thuận tiện làm ứng dụng thử nghiệm hoặc tính năng chat đơn giản.

**Điểm giới hạn:** client trong ví dụ **chưa gắn Memory Advisor**, vì vậy không có logic tự đọc và ghi lịch sử ChatMemory qua các lời gọi độc lập. Thêm một thuộc tính kết nối model không tự giải quyết yêu cầu ghi nhớ từng cuộc hội thoại.

Một lỗi thường gặp là thử:

~~~java
assistant.answer("Tôi đang học Spring AI");
assistant.answer("Tôi vừa nói đang học gì?");
~~~

rồi kết luận rằng auto-configuration “không hoạt động” vì câu thứ hai thiếu ngữ cảnh. Trong trường hợp này, ChatModel và ChatClient **vẫn có thể hoạt động bình thường**; ứng dụng chỉ chưa cấu hình cơ chế bộ nhớ.

### 6.1. Auto-configuration đã tạo ChatClient hay chưa?

Cần phân biệt hai việc:

1. **Spring tạo bean ChatClient.Builder** để bạn có thể xây dựng client.
2. **Ứng dụng tạo và sử dụng ChatClient**, có thể đặt vào một bean hoặc giữ trong một service.

Không nên giả định Spring luôn tự tạo một bean **ChatClient** đã gắn advisor. Nếu bạn tiêm trực tiếp ChatClient mà context không có bean phù hợp, lỗi tiêm phụ thuộc vẫn có thể xuất hiện dù ChatClient.Builder đã tồn tại.

## 7. Cách B — Khai báo bean thủ công để quản lý bộ nhớ

Bây giờ yêu cầu thay đổi: trợ lý phải nhớ các lượt hỏi, dùng **cửa sổ 20 message**, phân biệt conversation ID và chủ động quản lý cách lưu dữ liệu.

Ví dụ khai báo ba bean trong **@Configuration**, đồng thời **tiếp tục tận dụng ChatClient.Builder** do Spring AI auto-config. Đây là một ví dụ đầy đủ về cấu hình **thủ công ở tầng bộ nhớ** và **kết hợp ở tầng model**.

### 7.1. Cấu hình ChatMemoryRepository và ChatMemory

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
public class LearningMemoryConfiguration {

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

    @Bean("learningChatClient")
    ChatClient learningChatClient(
            ChatClient.Builder builder,
            ChatMemory chatMemory) {

        return builder
                .defaultSystem(
                        "Bạn là gia sư Spring AI, giải thích bằng tiếng Việt.")
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(chatMemory).build())
                .build();
    }
}
~~~

Diễn giải đường phụ thuộc:

~~~text
ChatMemoryRepository (in-memory)
      ↓
MessageWindowChatMemory (maxMessages = 20)
      ↓
MessageChatMemoryAdvisor
      ↓
ChatClient.Builder (Spring AI cung cấp nếu đủ điều kiện)
      ↓
ChatClient (bean: learningChatClient)
      ↓
Service nghiệp vụ
~~~

**Các điểm cần hiểu đúng:**

- **InMemoryChatMemoryRepository** lưu dữ liệu trong tiến trình ứng dụng; phù hợp học tập, không dùng để bảo đảm lưu lịch sử qua restart.
- **maxMessages(20)** giới hạn theo **số thông điệp** mà chính sách quản lý, không có nghĩa 20 lượt hỏi–đáp hoặc 20 token.
- **MessageChatMemoryAdvisor** dùng ChatMemory được cung cấp. Spring không tự biết phải chọn Advisor này chỉ vì có bean ChatMemory.
- Tên bean **learningChatClient** giúp định danh rõ client dành cho chức năng học tập.
- Cấu hình này không tự xử lý phân quyền conversation ID; ứng dụng vẫn phải xác minh quyền trước khi gọi client.

### 7.2. Truyền conversation ID theo từng yêu cầu

Không đưa conversation ID cố định vào bean singleton ChatClient: nhiều người có thể cùng dùng bean đó. Hãy truyền ID cho mỗi lời gọi:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
public class LearningAssistant {

    private final ChatClient chatClient;

    public LearningAssistant(
            @Qualifier("learningChatClient") ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    public String ask(String conversationId, String question) {
        if (conversationId == null || conversationId.isBlank()) {
            throw new IllegalArgumentException(
                    "conversationId không được rỗng");
        }
        if (question == null || question.isBlank()) {
            throw new IllegalArgumentException(
                    "question không được rỗng");
        }

        // Ứng dụng thực tế phải kiểm tra người dùng hiện tại có
        // quyền truy cập conversationId trước khi đến bước này.
        return chatClient.prompt()
                .user(question)
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID, conversationId))
                .call()
                .content();
    }
}
~~~

Một kiểm tra thủ công:

~~~java
assistant.ask("course-student-a", "Tôi đang học ChatMemory.");
assistant.ask("course-student-a", "Tôi đang học chủ đề nào?");

assistant.ask("course-student-b", "Tôi đang học Vector Store.");
assistant.ask("course-student-b", "Tôi đang học chủ đề nào?");
~~~

Với repository hoạt động đúng và hai conversation ID riêng biệt, **student-a** chỉ được truy xuất lịch sử của **student-a**; **student-b** chỉ được truy xuất lịch sử của **student-b**. Phản hồi mô hình có thể khác về câu chữ; muốn kiểm chứng chắc chắn, nên quan sát dữ liệu ChatMemory trong môi trường kiểm thử bằng thông tin giả.

### 7.3. Có phải đang “cấu hình thủ công toàn bộ” không?

Không. Ví dụ này **tự khai báo bean ở phần bộ nhớ và ChatClient**, đồng thời **tận dụng bean ChatClient.Builder tự cấu hình**. Đây là cách kết hợp phổ biến.

Nếu tự viết bean **ChatModel** của provider, lập trình viên còn phải xử lý các chi tiết như cấu hình client, xác thực, endpoint, model và các tùy chọn phiên bản API. Điều đó chỉ cần thiết khi starter mặc định không đáp ứng yêu cầu riêng. Vì chữ ký constructor và API của provider thay đổi theo phiên bản, không nên sao chép mẫu khởi tạo ChatModel thủ công từ một phiên bản khác.

## 8. Cách C — Dùng repository tự cấu hình, tự khai báo chính sách bộ nhớ

Khi chuyển từ ứng dụng thử nghiệm sang dịch vụ thực tế, ta thường muốn lưu lịch sử trong một backend bền vững như cơ sở dữ liệu. Một số backend ChatMemoryRepository trong Spring AI có cơ chế **auto-configuration** nếu cài đúng starter và cung cấp cấu hình cần thiết.

Khi đó, kiến trúc có thể là:

~~~mermaid
flowchart LR
    S["Starter repository + properties"]
    AR["ChatMemoryRepository<br/>(auto-config nếu có hỗ trợ)"]
    CM["ChatMemory<br/>(@Bean của ứng dụng)"]
    MA["Memory Advisor<br/>(tạo trong @Bean)"]
    CLIENT["ChatClient<br/>(@Bean của ứng dụng)"]
    S --> AR --> CM --> MA --> CLIENT
~~~

Ví dụ giả sử Spring context **đã có sẵn đúng một bean ChatMemoryRepository** từ backend đã chọn:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class PersistentMemoryConfiguration {

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(30)
                .build();
    }

    @Bean("persistentChatClient")
    ChatClient persistentChatClient(
            ChatClient.Builder builder,
            ChatMemory chatMemory) {

        return builder
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(chatMemory).build())
                .build();
    }
}
~~~

**Lưu ý điều kiện đầu vào:** ở cách C, ứng dụng **không khai báo @Bean ChatMemoryRepository**, vì mẫu giả định backend đã cung cấp bean đó. Nếu chưa có starter/cấu hình phù hợp, Spring sẽ báo thiếu bean khi tạo ChatMemory. Nếu đã có nhiều repository cùng kiểu, có thể phải sử dụng **@Qualifier** hoặc chọn một repository làm nguồn chính.

Khi chuyển từ cách B sang C, không nên giữ nguyên **@Bean InMemoryChatMemoryRepository** rồi mong Spring tự động chọn database. Hãy chủ động xác định repository thực sự được tiêm vào ChatMemory.

### 8.1. Bộ nhớ bền vững không tự giải quyết mọi vấn đề

Ngay cả khi repository đã dùng database:

- Cần định nghĩa thời gian lưu và quy trình xóa dữ liệu.
- Cần kiểm tra lịch sử có được phân vùng đúng user/tenant và conversation ID.
- Cần xem xét nhiều yêu cầu đồng thời cùng ghi một hội thoại.
- Cần xác định lưu những loại message nào và xử lý thế nào với thông điệp lỗi hoặc luồng bị hủy.
- Cần hạn chế chi phí token khi thêm lịch sử dài vào prompt.

Auto-configuration giúp tạo và nối bean; **chính sách nghiệp vụ** vẫn thuộc trách nhiệm ứng dụng.

## 9. So sánh theo tiêu chí thực tế

| Tiêu chí | Tự động cấu hình | Khai báo bean thủ công |
| --- | --- | --- |
| **Ai tạo bean?** | Lớp auto-configuration của thư viện khi các điều kiện đạt. | Mã cấu hình ứng dụng, thường bằng **@Bean**. |
| **Thời gian triển khai** | Nhanh khi yêu cầu trùng cấu hình chuẩn. | Tốn công hơn nhưng diễn đạt rõ thiết kế. |
| **Kiểm soát hành vi** | Phụ thuộc thuộc tính và extension point mà thư viện hỗ trợ. | Chọn trực tiếp implementation, constructor và quan hệ phụ thuộc. |
| **Nâng cấp phiên bản** | Thường giảm mã phải bảo trì nhưng điều kiện/default có thể đổi. | Chủ động hơn, song có thể phải cập nhật API/chữ ký constructor. |
| **Nhiều repository/model** | Có thể cần chọn bean hoặc tách cấu hình; dễ nhầm nếu không kiểm tra. | Có thể định danh bằng **@Bean**, **@Qualifier** và cấu hình riêng. |
| **Môi trường test** | Dễ tái sử dụng cấu hình ứng dụng, nhưng phải kiểm soát starter/bean ngoài ý muốn. | Thuận tiện thay bằng fake/stub hoặc repository test chuyên dụng. |
| **Memory Advisor** | Không được giả định sẽ tự gắn vào mọi ChatClient. | Chủ động gắn Advisor theo luồng nghiệp vụ. |
| **Phù hợp** | Demo, cấu hình provider chuẩn, backend có starter hỗ trợ. | Chính sách bộ nhớ riêng, nhiều ChatClient, kiểm soát dữ liệu và hành vi chi tiết. |

**Kết luận về lựa chọn:** dùng starter để xử lý phần hạ tầng đã được thư viện hỗ trợ tốt; viết @Bean khi cần xác định rõ cách phối hợp **ChatMemory**, **ChatMemoryRepository** và **Advisor** theo yêu cầu ứng dụng.

## 10. Điều kiện auto-configuration và thứ tự ưu tiên bean

Spring Boot sử dụng nhiều điều kiện; thường gặp là:

| Điều kiện | Ý nghĩa |
| --- | --- |
| **@ConditionalOnClass** | Chỉ kích hoạt cấu hình nếu có lớp liên quan trên classpath. |
| **@ConditionalOnMissingBean** | Chỉ tạo bean mặc định khi chưa có bean phù hợp theo điều kiện. |
| **@ConditionalOnBean** | Chỉ kích hoạt khi đã có bean phụ thuộc cần thiết. |
| **@ConditionalOnProperty** | Bật/tắt hoặc thay đổi cấu hình dựa trên thuộc tính. |

Không phải mỗi bean Spring AI đều dùng cùng bộ điều kiện. Các điều kiện ở trên là **cơ chế phổ biến của Spring Boot**, không phải cam kết rằng tất cả starter đều xử lý giống nhau.

### 10.1. Khi ứng dụng tự khai báo bean cùng loại

Giả sử starter có một auto-configuration tạo **ChatMemoryRepository** khi thiếu bean. Nếu ứng dụng tự khai báo repository trước khi điều kiện được xét, auto-configuration đó có thể **lùi lại (back off)**. Tuy nhiên, chỉ khi cấu hình thực tế **có @ConditionalOnMissingBean phù hợp** mới có thể tin vào hành vi này.

Nếu không có điều kiện hỗ trợ, có thể xảy ra:

- Nhiều bean cùng kiểu làm constructor không biết chọn bean nào (**NoUniqueBeanDefinitionException**).
- Trùng tên bean làm khởi động thất bại nếu ứng dụng không cho phép ghi đè định nghĩa bean.
- Một bean được tiêm không như mong đợi do **@Primary**, **@Qualifier** hoặc loại tham số khác nhau.

**@Primary** chỉ giúp ưu tiên lựa chọn khi tiêm bean theo kiểu; nó không xóa bean thừa và không bảo đảm hai repository có trạng thái nhất quán. **@Qualifier** giúp chọn đúng một bean bằng tên hoặc qualifier, phù hợp khi có chủ ý sử dụng nhiều implementation.

### 10.2. Ví dụ chọn rõ nhiều ChatClient

~~~java
@Bean("publicChatClient")
ChatClient publicChatClient(ChatClient.Builder builder) {
    return builder.build();
}

@Bean("learningChatClient")
ChatClient learningChatClient(
        ChatClient.Builder builder,
        ChatMemory memory) {
    return builder
            .defaultAdvisors(
                    MessageChatMemoryAdvisor.builder(memory).build())
            .build();
}
~~~

Ở service cần bộ nhớ:

~~~java
public LearningAssistant(
        @Qualifier("learningChatClient") ChatClient chatClient) {
    this.chatClient = chatClient;
}
~~~

Nếu có nhiều client, cần chú ý rằng **ChatClient.Builder có trạng thái cấu hình trong quá trình xây dựng**. Hãy dùng builder được tiêm đúng cách theo phạm vi do phiên bản Spring AI cung cấp; tránh tái sử dụng cùng một builder đã thêm default advisor để vô tình đem cấu hình bộ nhớ sang client khác. Ví dụ trên là hai **@Bean method** độc lập để mô tả ý tưởng định danh; khi triển khai nên xác nhận cách Spring AI cung cấp builder và cách các method nhận instance trong phiên bản dự án.

### 10.3. Cấu hình nào thực sự có hiệu lực?

Không thể trả lời chỉ bằng việc nhìn thấy một lớp **@Configuration**. Một cấu hình có thể bị vô hiệu hóa bằng property, không đạt điều kiện, không được component scan hoặc thất bại do dependency.

Muốn kết luận, cần kiểm tra **Spring ApplicationContext sau khi đã tạo bean**, thông tin điều kiện và đường gọi thực tế.

## 11. Chẩn đoán: Spring đã tạo những bean nào?

### 11.1. In tên bean trong môi trường phát triển

Đoạn sau giúp liệt kê những bean tương ứng với các interface quan trọng, không cần gọi API mô hình:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

import java.util.Arrays;

@Configuration
public class BeanInspectionConfiguration {

    @Bean
    ApplicationRunner inspectAiBeans(ApplicationContext context) {
        return args -> {
            System.out.println(
                    "ChatClient.Builder: " + Arrays.toString(
                            context.getBeanNamesForType(
                                    ChatClient.Builder.class)));

            System.out.println(
                    "ChatClient: " + Arrays.toString(
                            context.getBeanNamesForType(
                                    ChatClient.class)));

            System.out.println(
                    "ChatMemory: " + Arrays.toString(
                            context.getBeanNamesForType(
                                    ChatMemory.class)));

            System.out.println(
                    "ChatMemoryRepository: " + Arrays.toString(
                            context.getBeanNamesForType(
                                    ChatMemoryRepository.class)));
        };
    }
}
~~~

Chạy đoạn này **chỉ ở môi trường phát triển** để kiểm tra nguồn bean; tránh đưa công cụ debug không cần thiết vào sản phẩm. Tên bean cho biết **bean có mặt**, còn muốn biết **ai tạo ra** cần xem bean definition hoặc báo cáo điều kiện tự cấu hình.

### 11.2. Xem điều kiện auto-configuration

Spring Boot cho phép xem **Condition Evaluation Report**, thường thông qua chế độ debug khi khởi động hoặc endpoint **/actuator/conditions** nếu ứng dụng dùng Actuator, đã bật endpoint phù hợp và giới hạn quyền truy cập.

Hãy tìm:

- Cấu hình nào đã **matched** và tạo bean.
- Cấu hình nào **did not match** vì thiếu class, property, dependency hay đã tồn tại bean do người dùng khai báo.
- Có nhiều bean cùng kiểu khiến ứng dụng tiêm nhầm hoặc thất bại không.

Không đưa endpoint điều kiện ra Internet công khai; nó có thể tiết lộ chi tiết hạ tầng và cấu hình ứng dụng.

### 11.3. Kiểm tra hành vi thay vì chỉ kiểm tra tên bean

Một ứng dụng có bean ChatMemory và MessageChatMemoryAdvisor nhưng ChatClient đang gọi lại không gắn Advisor đó vẫn có thể **không nhớ hội thoại**.

Kiểm thử tối thiểu nên xác nhận:

1. Có **một ChatClient đúng nhu cầu** được service sử dụng.
2. Client đó có Memory Advisor đang hoạt động ở lời gọi cần nhớ.
3. Hai lượt trong cùng conversation ID chia sẻ được lịch sử.
4. Hai conversation ID khác nhau không lộ dữ liệu cho nhau.
5. Chính sách cửa sổ và nơi lưu dữ liệu đúng với cấu hình.
6. Khi khởi động lại, hành vi còn/mất lịch sử đúng loại repository.

Các bước kiểm thử cần sử dụng dữ liệu giả, không log prompt hoặc thông tin cá nhân thật.

## 12. Những lỗi thiết lập thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Cách khắc phục |
| --- | --- | --- |
| **No qualifying bean of type ChatClient.Builder** | Chưa có provider starter phù hợp, chưa tạo ChatModel, hoặc auto-configuration không thỏa điều kiện. | Kiểm tra dependency, cấu hình provider và Condition Evaluation Report. |
| **No qualifying bean of type ChatMemoryRepository** | Mẫu cấu hình C giả định có bean repository nhưng chưa thêm starter/backend hoặc chưa khai báo thủ công. | Thêm backend phù hợp hoặc tạo bean repository rõ ràng. |
| **NoUniqueBeanDefinitionException** | Có nhiều bean cùng interface; service tiêm mà không chỉ rõ. | Dùng **@Qualifier**, xem lại bean thừa và cơ chế back off. |
| **BeanDefinitionOverrideException** | Hai cấu hình khai báo bean trùng tên, ghi đè bị chặn. | Đổi tên hoặc xóa cấu hình trùng không cần thiết; xác định một nguồn tạo bean. |
| **ChatClient trả lời nhưng không nhớ câu trước** | Có ChatClient nhưng thiếu Memory Advisor, không truyền conversation ID nhất quán hoặc lưu trữ bị reset. | Kiểm tra danh sách Advisor, ID và repository thực tế. |
| **Dữ liệu biến mất khi restart** | InMemoryChatMemoryRepository lưu dữ liệu trong RAM. | Dùng repository bền vững và kiểm tra cơ chế lưu thật. |
| **Lịch sử bị lẫn giữa người dùng** | Dùng chung ID hoặc không kiểm tra quyền truy cập hội thoại. | Sinh/kiểm soát ID ở server, xác minh quyền, phân vùng theo tenant. |
| **Ứng dụng chậm và token tăng** | Cửa sổ lịch sử rộng, chèn lịch sử trùng, kết hợp truy xuất ngữ nghĩa không có giới hạn. | Giới hạn message và token, tránh Advisor trùng, đo độ trễ từng khâu. |
| **Chỉ call() hoạt động như mong đợi** | Một Advisor hoặc cấu hình tùy chỉnh không hỗ trợ stream tương ứng. | Xem hợp đồng **CallAdvisor/StreamAdvisor** và kiểm tra streaming riêng. |

Một lỗi thiết kế khó phát hiện là đặt conversation ID cố định trong cấu hình của bean ChatClient dùng chung. Vì bean này thường sống qua nhiều yêu cầu, mọi người có thể cùng truy xuất một kho lịch sử. Conversation ID phải gắn với **phiên hội thoại đã được xác thực**, không gắn với vòng đời bean singleton.

## 13. Khi nào nên chọn cách nào?

### Tình huống 1: Ví dụ “Hello ChatClient”

Mục tiêu chỉ là gửi prompt đến một mô hình và nhận kết quả. Chọn **starter + auto-configuration cho ChatModel/ChatClient.Builder**, tạo ChatClient đơn giản trong service. Chưa cần Memory Advisor.

### Tình huống 2: Gia sư hội thoại nhớ 20 thông điệp gần đây

Giữ auto-configuration của model, **tự khai báo repository in-memory**, **MessageWindowChatMemory** và **MessageChatMemoryAdvisor**. Truyền conversation ID cho mỗi lượt. Đây là lựa chọn dễ quan sát để học cơ chế bộ nhớ.

### Tình huống 3: Ứng dụng nhiều người dùng chạy nhiều instance

Chọn repository bền vững có hỗ trợ và **xác nhận bean repository thực tế**, đồng thời tự định nghĩa chính sách ChatMemory và các Advisor. Bổ sung xác thực, phân quyền, quy định xóa dữ liệu, xử lý truy cập đồng thời và đo token/độ trễ. Repository dùng chung giải quyết lưu trữ; nó không tự bảo đảm thứ tự hội thoại khi hai lời gọi cùng conversation ID chạy song song.

### Tình huống 4: Một hệ thống có nhiều ChatClient

Chẳng hạn client xử lý FAQ không cần lịch sử, trong khi client gia sư cần Memory Advisor và client hỗ trợ tìm kiếm tài liệu cần Vector Store. Tạo **nhiều bean ChatClient có tên rõ ràng** và inject bằng **@Qualifier**. Cấu hình từng chuỗi Advisor theo chức năng, tránh bổ sung memory vào mọi client chỉ vì có sẵn một bean ChatMemory.

### Tình huống 5: Kết hợp bộ nhớ theo cửa sổ và Vector Store

Cửa sổ hội thoại giúp giữ ngữ cảnh gần nhất; Vector Store giúp truy xuất thông tin liên quan theo ngữ nghĩa. Tùy phiên bản Spring AI, ứng dụng có thể dùng các Memory Advisor hoặc cơ chế truy xuất phù hợp. Cần cân nhắc:

- Không đưa lịch sử và kết quả truy xuất trùng nhiều lần vào prompt.
- Không dùng kết quả tương đồng để quyết định quyền dữ liệu.
- Có chiến lược ưu tiên thông tin mới khi ký ức cũ mâu thuẫn.
- Không dùng Vector Store như hệ thống giao dịch chuẩn cho số dư, quyền truy cập hoặc trạng thái nghiệp vụ.

Lựa chọn auto-configuration hay @Bean chỉ là **cách nối thành phần**; độ tin cậy của bộ nhớ vẫn phụ thuộc chính sách truy xuất và kiểm soát dữ liệu.

## 14. Bài thực hành: tự chuyển đổi giữa hai cách

**Yêu cầu:** viết một ứng dụng trợ lý học Spring AI có thể chạy theo ba cấu hình.

**Pha A — ChatClient không nhớ lịch sử**

- Thêm starter ChatModel, cấu hình credential qua biến môi trường.
- Inject **ChatClient.Builder**, build ChatClient và gọi hai lượt hỏi liên tiếp.
- Ghi lại danh sách bean thực tế và lý giải vì sao yêu cầu thứ hai không nhất thiết biết lượt trước.

**Pha B — ChatMemory dùng RAM**

- Thêm **@Bean InMemoryChatMemoryRepository**.
- Thêm **@Bean MessageWindowChatMemory** với **maxMessages(6)**.
- Thêm **@Bean ChatClient** với **MessageChatMemoryAdvisor**.
- Gọi hai hội thoại khác nhau, mỗi hội thoại từ hai lượt trở lên, và xác minh bộ nhớ được cách ly.
- Gửi đủ số message để vượt cửa sổ; kiểm tra message nào còn được lấy.

**Pha C — Repository bền vững**

- Chọn backend ChatMemoryRepository có cơ chế cấu hình rõ ràng cho phiên bản Spring AI đang dùng.
- Bỏ bean repository in-memory, dùng repository từ backend đã cấu hình.
- Giữ **ChatMemory** và **Memory Advisor** nhưng xác nhận bean tiêm vào thực sự là repository bền vững.
- Thử khởi động lại ứng dụng và kiểm tra lịch sử; kiểm tra chính sách xóa dữ liệu.

### Tiêu chí hoàn thành

| Tiêu chí | Cách xác minh |
| --- | --- |
| Phân biệt nguồn tạo bean | Mô tả được bean nào auto-config, bean nào do @Bean tạo trong từng pha. |
| Hiểu ranh giới auto-configuration | Không khẳng định mọi ChatClient mặc định đều tự nhớ lịch sử. |
| Không trùng repository | Kiểm tra ApplicationContext có đúng repository được lựa chọn. |
| Cách ly conversation ID | Hai cuộc hội thoại không nhận lịch sử của nhau. |
| Hiểu chính sách cửa sổ | Giải thích **maxMessages** theo message, không theo token. |
| Hiểu lưu trữ | Pha B mất dữ liệu qua restart; Pha C giữ dữ liệu khi backend đã lưu bền vững đúng cấu hình. |
| An toàn dữ liệu | Không ghi API key vào mã nguồn; xác minh quyền truy cập trước khi dùng conversation ID. |

## 15. Câu hỏi tự kiểm tra

**1. Có starter Spring AI nghĩa là đã có Memory Advisor tự chạy chưa?**

Không thể kết luận như vậy. Starter có thể tự cấu hình ChatModel hoặc bean khác, nhưng bạn phải **xác nhận cụ thể** Memory Advisor đã được gắn vào ChatClient đang sử dụng.

**2. Khi tự tạo @Bean ChatMemory, có cần tự tạo cả ChatModel không?**

Không nhất thiết. Ứng dụng có thể dùng ChatModel/ChatClient.Builder được auto-config, chỉ tự định nghĩa phần bộ nhớ và ChatClient dùng Advisor.

**3. Cần làm gì nếu có hai ChatMemoryRepository bean?**

Xác định vì sao có hai bean; loại bỏ cấu hình không cần thiết hoặc chọn rõ backend bằng **@Qualifier**. Đừng dùng **@Primary** để che đi sự tồn tại của một repository thừa.

**4. @ConditionalOnMissingBean có bảo đảm mọi bean thủ công ghi đè bean tự động không?**

Không. Hành vi phụ thuộc điều kiện thật của từng auto-configuration và thời điểm Spring đánh giá chúng. Cần xem báo cáo điều kiện và bean definition trong context.

**5. Vì sao dùng in-memory repository đúng lúc chạy nhưng mất lịch sử khi restart?**

Vì dữ liệu được giữ trong RAM của tiến trình. Để lưu bền vững phải sử dụng repository có backend lưu trữ phù hợp và cấu hình kết nối chính xác.

**6. Tại sao đã tạo ChatMemory nhưng người dùng vẫn bị quên?**

Có thể ChatClient chưa gắn Memory Advisor, conversation ID không nhất quán, cửa sổ quá ngắn hoặc lịch sử không được ghi/đọc như kỳ vọng. Cần kiểm tra cả **cấu hình bean** lẫn **đường gọi thực tế**.

**7. Cấu hình repository bền vững có tự bảo vệ quyền riêng tư không?**

Không. Ứng dụng vẫn cần xác thực, phân quyền theo conversation ID, cách ly tenant, thời hạn lưu và chính sách truy xuất dữ liệu.

## 16. Ghi nhớ cốt lõi

**Cấu hình tự động** để Spring Boot/Spring AI quyết định tạo bean khi các điều kiện được đáp ứng. **Cấu hình thủ công bằng @Bean** để ứng dụng chủ động định nghĩa implementation, tham số và quan hệ phụ thuộc. Hai phương pháp **có thể bổ sung cho nhau**.

Với **SPRING_AI_MEMORY_ADVISORS**, một lựa chọn dễ kiểm soát là tận dụng auto-configuration của ChatModel và ChatClient.Builder, rồi khai báo rõ **ChatMemoryRepository**, **ChatMemory** và **Memory Advisor** theo mục đích hội thoại. Khi đã dùng backend bền vững hoặc nhiều client, cần kiểm tra chính xác bean được tạo, bean được tiêm và chính sách dữ liệu áp dụng.

Hãy luôn trả lời được bốn câu hỏi khi đánh giá thiết lập: **Bean này do ai tạo? Nó được tiêm vào đâu? Advisor nào thực sự được áp dụng khi gọi ChatClient? Lịch sử hội thoại đang được đọc và lưu ở đâu?**
