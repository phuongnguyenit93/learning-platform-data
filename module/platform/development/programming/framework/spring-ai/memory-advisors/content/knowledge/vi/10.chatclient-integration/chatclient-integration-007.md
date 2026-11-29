# Tách nhiều ChatClient theo mô hình hoặc chính sách bộ nhớ

> **Chương:** Tích hợp ChatClient  
> **Module:** SPRING_AI_MEMORY_ADVISORS  
> **Trọng tâm:** Thiết kế nhiều `ChatClient` trong một ứng dụng Spring AI để lựa chọn `ChatModel`, system prompt, Advisor và chính sách `ChatMemory` phù hợp cho từng chức năng, đồng thời bảo vệ dữ liệu hội thoại.

## 1. Bài toán thực tế

Một nền tảng học lập trình cần hai trợ lý AI:

- **Trợ lý hỏi nhanh:** giải thích thuật ngữ, phản hồi ngắn, dùng mô hình có độ trễ thấp và nhớ vài lượt gần nhất.
- **Trợ lý phân tích chuyên sâu:** giải thích kiến trúc, phản biện mã nguồn, dùng mô hình phù hợp tác vụ khó và cần ngữ cảnh nhiều lượt hơn.

Cả hai đều chạy trong một ứng dụng Spring Boot, nhưng có thể khác nhau về **mô hình**, **prompt mặc định**, **cửa sổ bộ nhớ**, **repository** và **Advisor**. Nếu ép mọi yêu cầu đi qua một ChatClient duy nhất với cấu hình cố định, việc quản lý chính sách trở nên khó theo dõi. Ngược lại, nếu tạo nhiều client mà không thiết kế conversation ID và nơi lưu bộ nhớ rõ ràng, hệ thống có thể ghi chồng hoặc tiết lộ ngữ cảnh giữa các vai trò.

Trong Spring AI, `ChatClient` đại diện cho cách một ứng dụng **cấu hình và gửi yêu cầu** tới `ChatModel`. Một hệ thống có thể khai báo nhiều bean `ChatClient`, mỗi bean có bộ giá trị mặc định riêng, rồi định tuyến các yêu cầu tới client thích hợp.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt `ChatModel`, `ChatClient`, `ChatMemory`, `ChatMemoryRepository` và Memory Advisor khi có nhiều cấu hình song song.
2. Tạo hai ChatClient từ **cùng một ChatModel** nhưng có system prompt và cửa sổ bộ nhớ khác nhau.
3. Tạo ChatClient cho **các ChatModel khác nhau** và biết khi nào phải giữ cấu hình quan sát/tuỳ biến của Spring Boot.
4. Dùng `@Bean`, `@Qualifier` và, khi phù hợp, `@Primary` để tránh nhập nhằng dependency injection.
5. Chọn giữa **chia sẻ lịch sử có chủ đích** và **cách ly lịch sử giữa các client**.
6. Truyền conversation ID an toàn vào `MessageChatMemoryAdvisor` bằng tham số `MemoryAdvisor.CONVERSATION_ID`.
7. Thiết kế routing, fallback, kiểm thử, đo chi phí, bảo vệ quyền riêng tư và tính nhất quán khi có nhiều yêu cầu đồng thời.

> **Phạm vi phiên bản:** Các đoạn minh họa sử dụng API `ChatMemory`/`MessageChatMemoryAdvisor` của Spring AI như yêu cầu của module. Theo tài liệu Spring AI 2.1.0, nhóm API này đã được đánh dấu **deprecated** với lộ trình loại bỏ ở 3.0.0; **Session Memory** là hướng được khuyến nghị cho ứng dụng mới. Cách phân tách nhiều ChatClient và nhiều ChatModel vẫn là kiến thức cốt lõi, nhưng cần cập nhật loại Memory Advisor theo phiên bản đang dùng.

## 2. Năm thành phần phải phân biệt

| Thành phần | Nó quyết định điều gì? | Có cần một instance riêng cho từng ChatClient? |
| --- | --- | --- |
| **ChatModel** | Provider/mô hình thực hiện sinh phản hồi. | Không bắt buộc; nhiều ChatClient có thể dùng cùng một ChatModel. |
| **ChatClient** | Cấu hình mặc định của lời gọi: system prompt, Advisor, tùy chọn, tool và model được liên kết. | Có thể tạo nhiều client cho các chức năng khác nhau. |
| **ChatMemory** | Cách giữ, lấy, thêm/xóa message và giới hạn cửa sổ. | Tùy chính sách: tách riêng hoặc dùng chung có chủ đích. |
| **ChatMemoryRepository** | Nơi lưu các message theo conversation ID. | Có thể dùng chung nếu kiểm soát namespace, quyền và chính sách ghi; không mặc định an toàn. |
| **Memory Advisor** | Kết nối bộ nhớ với luồng yêu cầu/phản hồi của ChatClient. | Mỗi ChatClient nên nhận Advisor tương ứng với chính sách bộ nhớ mà nó phải áp dụng. |

Một ChatClient **không đồng nghĩa với** một cuộc hội thoại. Cùng một ChatClient có thể xử lý hàng nghìn conversation ID, và cùng một conversation ID có thể được dùng qua nhiều ChatClient nếu hệ thống **chủ động thiết kế** việc chia sẻ dữ liệu.

### Hai trục tách cấu hình

Có hai trục độc lập:

1. **Trục mô hình:** chat nhanh dùng model A, phân tích dùng model B.
2. **Trục bộ nhớ:** chat nhanh giữ 6 message, phân tích giữ 24 message, hoặc mỗi client có kho lưu riêng.

Kết hợp hai trục tạo ra nhiều lựa chọn:

| Phương án | ChatModel | ChatMemory/Repository | Khi phù hợp |
| --- | --- | --- | --- |
| A | Chung | Riêng | Hai vai trò dùng cùng model nhưng khác chính sách nhớ. |
| B | Khác | Chung, cùng chính sách | Muốn đổi model mà vẫn tiếp tục một hội thoại thống nhất. |
| C | Khác | Riêng | Muốn vừa đổi model vừa cách ly dữ liệu/chính sách. |
| D | Chung | Chung | Nhiều ChatClient chỉ khác prompt, format, Advisor không can thiệp bất lợi tới bộ nhớ. |

**Lỗi thiết kế thường gặp:** hai `MessageWindowChatMemory` có `maxMessages` khác nhau nhưng cùng trỏ vào một repository và dùng cùng conversation ID. Mỗi lần ghi có thể làm repository lưu lại snapshot theo cửa sổ của client đang xử lý, khiến một client “cắt mất” lịch sử mà client khác vẫn muốn dùng.

## 3. Kiến trúc tổng quát

~~~mermaid
flowchart TB
    HTTP["API / service nhận câu hỏi"]
    AUTH["Xác thực user, tenant và conversation ID"]
    ROUTE{"Bộ định tuyến ChatClient"}
    FAST["ChatClient hỏi nhanh"]
    DEEP["ChatClient chuyên sâu"]
    FM["ChatModel nhanh"]
    DM["ChatModel chuyên sâu"]
    FW["ChatMemory 6 messages"]
    DW["ChatMemory 24 messages"]
    FR[("Repository nhanh")]
    DR[("Repository chuyên sâu")]
    HTTP --> AUTH --> ROUTE
    ROUTE --> FAST
    ROUTE --> DEEP
    FAST --> FM
    DEEP --> DM
    FAST --> FW --> FR
    DEEP --> DW --> DR
~~~

Sơ đồ này biểu diễn phương án **tách model và tách memory**, dễ kiểm chứng cách ly dữ liệu. Khi nghiệp vụ yêu cầu chuyển đổi mô hình mà vẫn giữ cùng hội thoại, có thể thay hai kho riêng bằng một bộ nhớ thống nhất. Nhưng cần lựa chọn **một chính sách cửa sổ nhất quán** cho hội thoại được chia sẻ.

## 4. Trường hợp 1: nhiều ChatClient dùng cùng một ChatModel

Spring AI Boot thông thường tự cấu hình `ChatClient.Builder` với scope **prototype**. Điều đó có nghĩa là hai điểm injection khác nhau có thể nhận hai builder riêng và tạo ra hai client với các giá trị mặc định độc lập, trong khi vẫn dùng cùng model. Đây là điểm thuận tiện khi khác biệt chỉ nằm ở prompt, Advisor hoặc bộ nhớ.

### 4.1. Khai báo hai bộ nhớ độc lập

Ví dụ này dành cho môi trường học tập: bộ nhớ của từng vai trò dùng repository RAM riêng để nhìn rõ ranh giới. Không sử dụng provider LLM cho thao tác lưu trực tiếp.

~~~java
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class LearningMemoryConfig {

    @Bean("quickMemory")
    ChatMemory quickMemory() {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(
                        new InMemoryChatMemoryRepository())
                .maxMessages(6)
                .build();
    }

    @Bean("deepMemory")
    ChatMemory deepMemory() {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(
                        new InMemoryChatMemoryRepository())
                .maxMessages(24)
                .build();
    }
}
~~~

Cần chú ý:

- Hai instance `ChatMemory` được tạo với **hai instance repository khác nhau**.
- Cùng một chuỗi `conversationId = "student-42"` không khiến dữ liệu của `quickMemory` tự xuất hiện trong `deepMemory`.
- `maxMessages` biểu thị **số message được quản lý**, không phải số lượt hỏi–đáp và không phải ngân sách token.
- `MessageWindowChatMemory` có thể loại bỏ cả lượt để giữ ranh giới hội thoại; system message được xử lý theo chính sách riêng của thư viện.
- Repository RAM mất dữ liệu khi ứng dụng khởi động lại. Nếu cần khôi phục, chọn repository bền vững phù hợp và thiết kế cách ly kho/namespace.

### 4.2. Khai báo hai ChatClient có Advisor khác nhau

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class LearningChatClientConfig {

    @Bean("quickChatClient")
    ChatClient quickChatClient(
            ChatClient.Builder builder,
            @Qualifier("quickMemory") ChatMemory memory) {

        return builder
                .defaultSystem("""
                        Bạn là gia sư Spring AI.
                        Trả lời ngắn gọn và cho một ví dụ Java.
                        """)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory)
                                .build())
                .build();
    }

    @Bean("deepChatClient")
    ChatClient deepChatClient(
            ChatClient.Builder builder,
            @Qualifier("deepMemory") ChatMemory memory) {

        return builder
                .defaultSystem("""
                        Bạn là người hướng dẫn kiến trúc Spring AI.
                        Giải thích giả định, các đánh đổi và ví dụ Java.
                        """)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory)
                                .build())
                .build();
    }
}
~~~

**Giả định:** ứng dụng đã cấu hình **một ChatModel duy nhất** và Spring AI Boot cung cấp bean `ChatClient.Builder` prototype. Trong trường hợp này mỗi phương thức `@Bean` là một điểm injection riêng, nên các cấu hình `defaultSystem` và `defaultAdvisors` được thiết lập cho từng client.

Đừng dùng một builder có thể thay đổi cho cả hai client theo cách:

~~~java
// Không nên tái sử dụng cùng một builder đang được
// thay đổi liên tiếp để suy đoán trạng thái các client.
ChatClient.Builder builder = obtainOneBuilder();

ChatClient quick = builder
        .defaultSystem("Trả lời ngắn")
        .build();

ChatClient deep = builder
        .defaultSystem("Phân tích sâu")
        .build();
~~~

Cách này làm hợp đồng cấu hình khó kiểm soát, nhất là khi gắn thêm Advisor và option. Trong Spring Boot, nên inject prototype builder ở mỗi điểm; ngoài Boot, có thể tạo builder độc lập cho từng client bằng `ChatClient.builder(chatModel)` với ý thức rõ về observability/customizer.

### 4.3. Vì sao cần @Qualifier?

Trong ứng dụng có hai bean `ChatMemory` và hai bean `ChatClient`, nếu viết:

~~~java
public SomeService(ChatClient chatClient) {
    // ...
}
~~~

Spring có thể báo lỗi không xác định bean cần inject. Cần chọn rõ:

~~~java
public SomeService(
        @Qualifier("quickChatClient") ChatClient quick,
        @Qualifier("deepChatClient") ChatClient deep) {
    // ...
}
~~~

Có thể đặt `@Primary` trên **một** bean khi ứng dụng thực sự có cấu hình mặc định. Tuy nhiên `@Primary` không thay thế việc định tuyến có chủ đích cho hai chức năng khác nhau; với service xử lý cả hai loại yêu cầu, dùng `@Qualifier` thể hiện ý định rõ hơn.

## 5. Bộ định tuyến: chọn client theo tác vụ, giữ ID nhất quán

Một service có thể lựa chọn ChatClient ở thời điểm thực thi. Ví dụ dưới đây dùng `enum` định nghĩa hai chế độ và tạo namespace cho ID để vẫn giữ ranh giới logic nếu sau này chuyển sang dùng repository chung.

~~~java
import java.util.Locale;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.api.MemoryAdvisor;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
public class LearningAssistantRouter {

    public enum Mode {
        QUICK, DEEP
    }

    private final ChatClient quick;
    private final ChatClient deep;

    public LearningAssistantRouter(
            @Qualifier("quickChatClient") ChatClient quick,
            @Qualifier("deepChatClient") ChatClient deep) {

        this.quick = quick;
        this.deep = deep;
    }

    public String ask(
            String verifiedConversationId,
            Mode mode,
            String question) {

        if (verifiedConversationId == null
                || verifiedConversationId.isBlank()) {
            throw new IllegalArgumentException(
                    "Missing verified conversation ID");
        }

        if (mode == null || question == null
                || question.isBlank()) {
            throw new IllegalArgumentException(
                    "Invalid mode or question");
        }

        ChatClient selected = switch (mode) {
            case QUICK -> quick;
            case DEEP -> deep;
        };

        String scopedConversationId =
                "learning/" + mode.name()
                        .toLowerCase(Locale.ROOT)
                        + "/" + verifiedConversationId;

        return selected.prompt()
                .user(question)
                .advisors(spec -> spec.param(
                        MemoryAdvisor.CONVERSATION_ID,
                        scopedConversationId))
                .call()
                .content();
    }
}
~~~

Trong ví dụ:

- **QUICK** dùng `quickChatClient` và `quickMemory`.
- **DEEP** dùng `deepChatClient` và `deepMemory`.
- Hệ thống tạo key như `learning/quick/student-42` và `learning/deep/student-42`.
- Giá trị `verifiedConversationId` **đã phải được xác thực quyền ở tầng backend** trước khi gọi service. Việc thêm tiền tố không tự tạo quyền truy cập.
- Vì các bộ nhớ đã tách kho, prefix là một lớp bảo vệ bổ sung cho kiến trúc tương lai, không phải yêu cầu bắt buộc để repository in-memory hoạt động.

**Hậu quả quan trọng:** khi người học chuyển từ QUICK sang DEEP, lịch sử của QUICK **không tự xuất hiện** trong DEEP. Đây là hành vi đúng với thiết kế cách ly. Nếu sản phẩm mong đợi hội thoại liền mạch khi chuyển chế độ, cần chọn phương án chia sẻ nhớ có chủ đích, trình bày ở phần sau.

### 5.1. Khóa định danh không thay thế quyền sở hữu

Trong API HTTP, thông thường có ba thông tin độc lập: `userId`, `tenantId`, `conversationId`. Backend cần xác thực user, tra bảng quyền sở hữu hội thoại và chỉ truyền **ID đã được xác thực** cho router.

Mã giả:

~~~java
String verifiedId =
        conversationAccess.requireWriteAccess(
                authenticatedUserId,
                requestedConversationId);

String result =
        router.ask(verifiedId, mode, question);
~~~

`conversationAccess` là thành phần **nghiệp vụ ứng dụng tự xây dựng**, không phải một API mặc định của Spring AI. Với ứng dụng nhiều tenant, ngay cả kho riêng cho hai chế độ vẫn phải ngăn user này truy xuất lịch sử của user khác.

## 6. Trường hợp 2: nhiều ChatClient dùng ChatModel khác nhau

Một ChatClient có thể gắn với một `ChatModel` cụ thể, chẳng hạn model phản hồi nhanh và model giải quyết bài toán phức tạp.

### 6.1. Bản đơn giản để hiểu nguyên lý

Giả sử ứng dụng đã tạo được hai bean `ChatModel` có tên `fastChatModel` và `deepChatModel`. Mã minh họa:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class SimpleModelClients {

    @Bean("fastModelClient")
    ChatClient fastModelClient(
            @Qualifier("fastChatModel") ChatModel model) {
        return ChatClient.builder(model)
                .defaultSystem("Trả lời ngắn gọn.")
                .build();
    }

    @Bean("deepModelClient")
    ChatClient deepModelClient(
            @Qualifier("deepChatModel") ChatModel model) {
        return ChatClient.builder(model)
                .defaultSystem("Phân tích từng bước rõ ràng.")
                .build();
    }
}
~~~

Đây là ví dụ **chủ đích đơn giản** để thấy mỗi ChatClient gắn với một ChatModel. Hai bean `fastChatModel` và `deepChatModel` phải được ứng dụng cấu hình phù hợp với provider/starter; đoạn mã **không tự tạo hai mô hình**.

**Lưu ý Spring Boot:** theo tài liệu Spring AI, gọi trực tiếp `ChatClient.builder(model)` trong ứng dụng nhiều model có thể **bỏ qua một số thiết lập của builder tự cấu hình**, bao gồm observability và `ChatClientBuilderCustomizer`. Đối với ứng dụng thực tế nên dùng `ChatClientBuilderConfigurer` cùng các tham số quan sát tương ứng.

### 6.2. Giữ observability và customizer với ChatClientBuilderConfigurer

Với API được tài liệu Spring AI 2.1.x mô tả, có thể dùng cấu hình tương tự:

~~~java
import io.micrometer.observation.ObservationRegistry;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.ToolCallingAdvisor;
import org.springframework.ai.chat.client.advisor.observation.AdvisorObservationConvention;
import org.springframework.ai.chat.client.observation.ChatClientObservationConvention;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.model.chat.client.autoconfigure.ChatClientBuilderConfigurer;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ConfiguredMultiModelClients {

    @Bean("fastModelClient")
    ChatClient fastClient(
            @Qualifier("fastChatModel") ChatModel model,
            ChatClientBuilderConfigurer configurer,
            ObjectProvider<ObservationRegistry> registry,
            ObjectProvider<ChatClientObservationConvention> clientConvention,
            ObjectProvider<AdvisorObservationConvention> advisorConvention,
            ObjectProvider<ToolCallingAdvisor.Builder<?>> toolBuilder) {

        return configuredBuilder(
                model, configurer, registry,
                clientConvention, advisorConvention, toolBuilder)
                .defaultSystem("Trả lời ngắn và chính xác.")
                .build();
    }

    @Bean("deepModelClient")
    ChatClient deepClient(
            @Qualifier("deepChatModel") ChatModel model,
            ChatClientBuilderConfigurer configurer,
            ObjectProvider<ObservationRegistry> registry,
            ObjectProvider<ChatClientObservationConvention> clientConvention,
            ObjectProvider<AdvisorObservationConvention> advisorConvention,
            ObjectProvider<ToolCallingAdvisor.Builder<?>> toolBuilder) {

        return configuredBuilder(
                model, configurer, registry,
                clientConvention, advisorConvention, toolBuilder)
                .defaultSystem(
                        "Giải thích các giả định và đánh đổi.")
                .build();
    }

    private ChatClient.Builder configuredBuilder(
            ChatModel model,
            ChatClientBuilderConfigurer configurer,
            ObjectProvider<ObservationRegistry> registry,
            ObjectProvider<ChatClientObservationConvention> clientConvention,
            ObjectProvider<AdvisorObservationConvention> advisorConvention,
            ObjectProvider<ToolCallingAdvisor.Builder<?>> toolBuilder) {

        ChatClient.Builder builder = ChatClient.builder(
                model,
                registry.getIfUnique(
                        () -> ObservationRegistry.NOOP),
                clientConvention.getIfUnique(),
                advisorConvention.getIfUnique(),
                toolBuilder.getIfAvailable());

        return configurer.configure(builder);
    }
}
~~~

Đây là **phương án độc lập** với `LearningChatClientConfig` ở mục 4. Không copy cả hai cấu hình vào cùng một dự án mà giữ nguyên tên bean `fastModelClient`/`deepModelClient` nếu bạn chưa quyết định sẽ dùng phương án nào. Ở ví dụ nhiều model, `@Qualifier("fastChatModel")` và `@Qualifier("deepChatModel")` yêu cầu hai ChatModel bean tương ứng; nếu có nhiều ChatModel trong context, phần auto-configured builder khác cũng có thể cần một `ChatModel` mặc định (`@Primary`) hoặc cấu hình builder riêng theo tài liệu.

Muốn thêm chính sách bộ nhớ vào ví dụ này, thêm `@Qualifier("quickMemory") ChatMemory` hoặc `deepMemory` vào tham số `@Bean`, rồi gọi `.defaultAdvisors(MessageChatMemoryAdvisor.builder(memory).build())` trước `.build()`.

**Tại sao phải để ý customizer?** Nếu dự án cấu hình tracing, conventions, ToolCallingAdvisor hoặc default behavior thông qua Spring Boot, việc tạo builder bằng một constructor khác có thể khiến một client không có các tính năng mà client kia có. Khi so sánh hiệu năng/chi phí giữa hai model, cần bảo đảm khả năng quan sát và các chính sách vận hành nhất quán.

### 6.3. Đổi model bằng option so với đổi ChatClient

Không phải mọi yêu cầu “đổi mô hình” đều cần hai bean `ChatModel`. Một số provider cho phép chọn tên model hoặc tham số từng lần gọi bằng **ChatOptions/provider-specific options**. Khi mọi thứ khác giống nhau, một ChatClient với option theo request có thể đủ.

Tách ChatClient phù hợp khi có ít nhất một lý do:

- Provider/endpoint hoặc credential khác nhau.
- Hệ thống tool, prompt mặc định hoặc Advisor khác nhau đáng kể.
- Chính sách bộ nhớ, phân quyền hoặc lưu trữ khác nhau.
- Muốn định tuyến rõ ràng, đặt metric, circuit breaker hoặc hạn mức riêng cho từng luồng nghiệp vụ.

Khi chỉ thay một tham số lẻ và không cần hành vi độc lập, tránh nhân đôi cấu hình một cách không cần thiết.

## 7. Chia sẻ bộ nhớ hay tách bộ nhớ?

Đây là quyết định quan trọng hơn cả số lượng `ChatClient`.

### 7.1. Phương án cách ly

Mỗi ChatClient có `ChatMemory` và repository riêng hoặc namespace không giao nhau. Phù hợp với:

- Trợ lý luyện tập và trợ lý chấm bài không được xem chéo dữ liệu.
- Hai vai trò có thời hạn lưu/xóa dữ liệu khác nhau.
- A/B test yêu cầu lịch sử độc lập.
- Chính sách cửa sổ khác nhau (6 message và 24 message).
- Nhu cầu giới hạn dữ liệu nhạy cảm cho một tuyến xử lý.

~~~mermaid
flowchart LR
    A["ChatClient QUICK"] --> MA["Memory A"]
    B["ChatClient DEEP"] --> MB["Memory B"]
    MA --> RA[("Store A")]
    MB --> RB[("Store B")]
~~~

Ưu điểm là ít tương tác ghi chồng. Đổi lại, chuyển client có thể làm mất liên tục hội thoại nếu không có cơ chế chuyển ngữ cảnh có chủ đích.

### 7.2. Phương án dùng chung

Hai ChatClient dùng **cùng một `ChatMemory` bean** và nhất quán trong chính sách ghi/giữ lịch sử; mỗi lượt truyền **cùng conversation ID đã xác thực**. Ví dụ:

~~~java
@Bean("shortAnswerChatClient")
ChatClient shortAnswerClient(
        ChatClient.Builder builder,
        ChatMemory sharedMemory) {

    return builder
            .defaultSystem("Trả lời súc tích.")
            .defaultAdvisors(
                    MessageChatMemoryAdvisor
                            .builder(sharedMemory)
                            .build())
            .build();
}

@Bean("detailedAnswerChatClient")
ChatClient detailedAnswerClient(
        ChatClient.Builder builder,
        ChatMemory sharedMemory) {

    return builder
            .defaultSystem("Giải thích chi tiết.")
            .defaultAdvisors(
                    MessageChatMemoryAdvisor
                            .builder(sharedMemory)
                            .build())
            .build();
}
~~~

**Giả định:** ứng dụng chỉ có **một bean `ChatMemory`** được cấu hình phù hợp. Nếu có nhiều bean ChatMemory, dùng `@Qualifier` để chỉ rõ bean chung cho cả hai. Đây là ví dụ thay thế cho cấu hình tách bộ nhớ, không phải phần cần trộn nguyên trạng với ví dụ mục 4.

Cách dùng:

~~~java
String verifiedId = "student-42-course-8";

String a = shortClient.prompt()
        .user("Tôi đang học ChatMemory")
        .advisors(spec -> spec.param(
                MemoryAdvisor.CONVERSATION_ID, verifiedId))
        .call()
        .content();

String b = detailedClient.prompt()
        .user("Giải thích sâu chủ đề vừa nói")
        .advisors(spec -> spec.param(
                MemoryAdvisor.CONVERSATION_ID, verifiedId))
        .call()
        .content();
~~~

Lượt hỏi bằng `detailedClient` sẽ có cơ hội nhận phần lịch sử còn được `sharedMemory` giữ từ lượt trước. Câu trả lời thực tế vẫn phụ thuộc prompt, chính sách cửa sổ và khả năng model.

**Lưu ý về nhất quán:** nhiều ChatClient chia sẻ memory cũng chia sẻ vấn đề xử lý đồng thời theo conversation ID. `MessageWindowChatMemory` có thể làm chuỗi đọc–xử lý–ghi thông qua `ChatMemoryRepository.saveAll`; nếu hai lượt chạy cùng lúc, snapshot ghi sau có thể thay thế snapshot ghi trước. Cần tuần tự hóa hoặc chiến lược version/transaction khi yêu cầu thứ tự chặt chẽ.

### 7.3. Bảng quyết định

| Câu hỏi nghiệp vụ | Cách làm có lý |
| --- | --- |
| Người dùng đổi từ trả lời nhanh sang trả lời sâu và phải giữ đối thoại? | Dùng chung memory và ID, chính sách cửa sổ thống nhất. |
| Mỗi chế độ được giữ số message khác nhau? | Tách ChatMemory/repository hoặc thiết kế cửa sổ tại thời điểm truy xuất trên nguồn dữ liệu không bị cắt. |
| Hai bộ phận không được đọc dữ liệu của nhau? | Tách kho/namespace, kiểm soát quyền theo user/tenant và chức năng. |
| Muốn so sánh hai mô hình trên cùng một câu hỏi? | Dùng snapshot đầu vào đã chuẩn hóa cho cả hai; tránh để hai nhánh ghi chồng cùng cuộc hội thoại. |
| Muốn chuyển từ mô hình A sang mô hình B khi A lỗi? | Giữ cùng conversation ID nếu tiếp tục ngữ cảnh, nhưng kiểm soát retry và các tin đã ghi. |
| Muốn lịch sử tồn tại sau restart? | Chọn repository bền vững (ví dụ JDBC), không dùng repository RAM cho dữ liệu cần lưu. |

### 7.4. Không dùng hai cửa sổ khác nhau trên cùng một snapshot

Giả sử:

~~~text
Memory A: maxMessages = 6
Memory B: maxMessages = 24
Repository: chung
conversationId: chung
~~~

Nếu client A nhận lượt mới rồi cập nhật memory, nó có thể ghi một snapshot chỉ giữ phần tin gần nhất theo cửa sổ 6 message. Khi B đọc lại, B **không thể tự khôi phục** các message đã bị A loại bỏ khỏi repository. Việc B có `maxMessages(24)` không tạo lại dữ liệu đã mất.

Nếu muốn các view 6 và 24 message trên **một lịch sử đầy đủ**, hãy thiết kế nguồn lịch sử không bị hủy bởi eviction, sau đó tạo các view độc lập khi chuẩn bị prompt. Session Memory của Spring AI hướng tới tách log sự kiện khỏi view prompt theo cách này.

## 8. Default Advisor và Advisor riêng theo yêu cầu

`ChatClient.Builder.defaultAdvisors(...)` áp dụng Advisor mặc định cho ChatClient đó. Lời gọi `prompt().advisors(...)` cho phép thêm Advisor hoặc truyền tham số theo từng request.

~~~java
ChatClient client = builder
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(memory).build())
        .build();

String answer = client.prompt()
        .user(question)
        .advisors(spec -> spec.param(
                MemoryAdvisor.CONVERSATION_ID,
                verifiedConversationId))
        .call()
        .content();
~~~

Phần `.advisors(spec -> spec.param(...))` trong ví dụ **cung cấp tham số context**. Nó không tạo một Memory Advisor mới.

Một sai lầm là cấu hình cùng chức năng bộ nhớ ở cả mặc định và từng lời gọi:

~~~java
// Tránh gắn một Memory Advisor bổ sung nếu
// client đã có Advisor tương đương cho cùng kho:
client.prompt()
        .user(question)
        .advisors(
                MessageChatMemoryAdvisor
                        .builder(memory).build())
        .call()
        .content();
~~~

Khi một ChatClient có nhiều Memory Advisor cùng quản lý lịch sử, yêu cầu có thể được thêm thông tin lặp hoặc ghi nhớ nhiều lần theo cách khó kiểm soát.

### 8.1. Dùng mutate để tạo client dẫn xuất

API `ChatClient.mutate()` có thể tạo builder mang cấu hình mặc định của client nguồn:

~~~java
ChatClient detailed = baseClient.mutate()
        .defaultSystem("Hãy phân tích kỹ hơn.")
        .build();
~~~

Điều này thuận tiện khi muốn giữ lại nhiều cấu hình giống nhau. **Tuy nhiên cần kiểm tra các Advisor mặc định được kế thừa**: nếu client nguồn đã có Memory Advisor, việc thêm một Memory Advisor mới cho chính sách khác có thể khiến hai Advisor cùng hoạt động. Khi cần bảo đảm chỉ có một bộ nhớ, thường dễ kiểm tra hơn nếu xây dựng từ builder riêng hoặc chủ động cấu hình lại toàn bộ tập Advisor theo API/phiên bản đang dùng.

## 9. Chọn mô hình hoặc chính sách bằng router

Thực tế có thể kết hợp nhiều tiêu chí:

| Tiêu chí | Ví dụ | Điều không được bỏ qua |
| --- | --- | --- |
| Loại tác vụ | Hỏi định nghĩa → QUICK; phân tích thiết kế → DEEP. | Không lấy một câu user không đáng tin để cấp quyền cao hơn. |
| Ngân sách | Giới hạn token/chi phí theo người dùng và tenant. | Kiểm tra ở backend trước khi gọi provider. |
| Độ trễ | Endpoint tương tác cần phản hồi nhanh. | Có fallback và timeout theo nhà cung cấp. |
| Mức dữ liệu | Yêu cầu nhạy cảm chỉ được gửi đến model/provider được phép. | Luật data residency/quyền chia sẻ thông tin của tổ chức. |
| Công cụ | Client phân tích có thể được phép gọi tool tra cứu; client khác không. | Tool phải tự kiểm tra quyền và các đầu vào. |
| Bộ nhớ | Đào tạo ngắn dùng window nhỏ; phiên dài dùng policy khác. | Cách ly hoặc nhất quán khi chia sẻ repository. |

### 9.1. Không để router tự lưu trạng thái hội thoại trong field

Ví dụ sai:

~~~java
@Service
class BadRouter {
    private String lastConversationId; // Tránh.

    // Nhiều người dùng có thể ghi đè field này
    // khi các request chạy đồng thời.
}
~~~

`ChatClient` và service router có thể được tái sử dụng giữa nhiều request; hãy giữ ID trong tham số của lần gọi và cung cấp cho Memory Advisor bằng context. Đừng biến state của người dùng thành field mutable trên bean singleton.

### 9.2. Fallback không có nghĩa là gửi cùng lượt hai lần tùy ý

Nếu model A timeout, ứng dụng có thể chuyển sang model B, nhưng cần trả lời:

- A đã sinh phản hồi hoặc thực hiện tool call nào chưa?
- Memory Advisor của A đã ghi message vào repository chưa?
- B sẽ dùng cùng conversation ID hay nhánh fallback riêng?
- Retry có thể thực hiện lại tác vụ không an toàn (ví dụ gửi thông báo, ghi dữ liệu) không?
- Provider B có được phép nhận dữ liệu mà provider A đã thấy hay không?

Nếu trạng thái ghi chưa rõ, tự động retry sang client khác có thể tạo **message trùng**, **thứ tự sai** hoặc **tool action lặp**. Với tác vụ có tác dụng bên ngoài, cần idempotency key và chính sách retry riêng, không chỉ `try/catch` quanh `.call()`.

## 10. Vector Store và bộ nhớ ngữ nghĩa khi có nhiều ChatClient

Một ChatClient có thể ưu tiên lịch sử theo cửa sổ; ChatClient khác có thể kết hợp bộ nhớ ngữ nghĩa.

~~~mermaid
flowchart TB
    R["Router"]
    Q["ChatClient QUICK"]
    D["ChatClient DEEP"]
    W["MessageChatMemoryAdvisor"]
    V["VectorStoreChatMemoryAdvisor / retrieval"]
    DB[("ChatMemoryRepository")]
    VS[("Vector Store")]
    R --> Q --> W --> DB
    R --> D --> V --> VS
~~~

**`VectorStoreChatMemoryAdvisor`** truy xuất thông tin liên quan theo độ tương đồng và bổ sung vào prompt. Nó không mặc nhiên thay thế một chuỗi message đúng thứ tự thời gian. Khi dùng kết hợp nhiều Advisor:

1. Chỉ truy xuất dữ liệu thuộc **đúng tenant, người dùng, phạm vi được phép**.
2. Tránh lưu và lấy thông tin giống nhau ở cả bộ nhớ gần và bộ nhớ ngữ nghĩa khiến prompt bị lặp.
3. Gắn mốc thời gian/phiên bản cho thông tin có thể thay đổi.
4. Không xem kết quả tương đồng là nguồn chuẩn cho dữ liệu chính xác như quyền truy cập, trạng thái thanh toán hay hồ sơ mới nhất.
5. Đo chi phí embedding, retrieval và token khi tài liệu được đưa vào prompt.

Nếu client A không có Vector Store còn client B có, việc chuyển từ A sang B **không tự sao chép** dữ liệu của A vào chỉ mục ngữ nghĩa. Cần một pipeline lưu/truy xuất được thiết kế rõ ràng; các nguồn dữ liệu có vòng đời độc lập.

## 11. Riêng tư và bảo mật khi tách ChatClient

Sự hiện diện của nhiều client làm tăng số đường dữ liệu cần kiểm soát.

### 11.1. Phân quyền

Trước khi định tuyến:

~~~mermaid
flowchart TD
    IN["HTTP request"]
    AUTH["Xác thực user và tenant"]
    CHECK{"User có quyền với hội thoại?"}
    REJ["Từ chối"]
    PICK["Chọn ChatClient theo chính sách"]
    MEM["Chọn memory và ID đã xác thực"]
    LLM["Gọi ChatModel"]
    IN --> AUTH --> CHECK
    CHECK -->|Không| REJ
    CHECK -->|Có| PICK --> MEM --> LLM
~~~

**Không** dùng conversation ID do frontend cung cấp như bằng chứng về quyền truy cập. Dù ID khó đoán, vẫn phải kiểm tra người dùng có quyền đọc/ghi, đặc biệt trước những Advisor có thể đọc JDBC, Redis hoặc Vector Store.

### 11.2. Phân loại dữ liệu theo tuyến xử lý

Một ứng dụng có thể dùng model nội bộ cho tài liệu nhạy cảm, model bên ngoài cho kiến thức công khai. Router phải dựa trên chính sách dữ liệu được quản trị, không để người dùng lách kiểm soát bằng cách chọn một chế độ khác.

Kiểm tra cả việc lưu message vào repository, lưu embedding vào Vector Store, log/trace request, dữ liệu gửi provider, và cách xử lý dữ liệu khi xóa hội thoại. **Tách ChatClient không tự tạo cô lập an toàn** nếu cùng chia sẻ quyền DB hoặc cùng dùng một conversation ID không được kiểm soát.

### 11.3. Giảm dữ liệu quan sát

Không log toàn bộ câu hỏi, lịch sử hội thoại hoặc phản hồi chỉ để đo chất lượng router. Dùng các chỉ số tổng hợp có mục đích rõ ràng như client type, model identifier không nhạy cảm, số token, độ trễ, tình trạng lỗi và tỷ lệ fallback. Nếu cần trace, kiểm tra cấu hình redaction và quyền xem log.

## 12. Chi phí, hiệu năng và tính nhất quán

### 12.1. Chi phí model và token

Nhiều ChatClient tạo cơ hội đặt ngân sách rõ:

| Luồng | Lợi ích dự kiến | Chi phí cần theo dõi |
| --- | --- | --- |
| QUICK | Độ trễ thấp, ít message lịch sử. | Tổng token, thời gian phản hồi, tỷ lệ câu trả lời không đủ chi tiết. |
| DEEP | Nhiều ngữ cảnh, mô hình có năng lực tốt hơn cho bài toán khó. | Token đầu vào, token đầu ra, truy xuất dữ liệu, độ trễ. |
| DEEP + RAG | Có thể sử dụng thông tin liên quan từ nguồn dữ liệu. | Embedding, truy xuất Vector Store, token tài liệu được thêm. |
| Fallback | Duy trì dịch vụ khi provider có sự cố. | Chi phí retry, ghi lặp bộ nhớ, tool action lặp và định tuyến dữ liệu. |

`maxMessages(6)` không bảo đảm ít hơn 6 token. Một message dài vẫn có thể chiếm nhiều token, và tài liệu truy xuất thêm vào prompt có thể làm chi phí tăng mạnh. Cần có ngân sách token thực tế và thống kê theo **ChatClient/loại tác vụ**.

### 12.2. Cùng conversation ID xử lý song song

Ví dụ:

~~~text
Request X: đọc [U1,A1] -> tạo [U1,A1,U2,A2]
Request Y: đọc [U1,A1] -> tạo [U1,A1,U3,A3]

X ghi snapshot mới.
Y ghi snapshot được tính từ trạng thái cũ.
=> Nội dung U2/A2 có thể mất khỏi repository.
~~~

Vấn đề vẫn có thể xuất hiện dù X và Y dùng **hai ChatClient khác nhau**, nếu cùng một `ChatMemoryRepository` và cùng conversation ID.

Biện pháp tùy yêu cầu:

- Tuần tự hóa theo conversation ID (cần phối hợp giữa các instance nếu triển khai phân tán).
- Versioning hoặc optimistic locking ở tầng lưu trữ phù hợp.
- Lưu lịch sử chuẩn dạng append-only rồi tạo cửa sổ tại thời điểm truy xuất.
- Idempotency key cho các lượt có retry.
- Theo dõi xung đột cập nhật và không cho hai client tự ý thay chính sách eviction trên cùng một snapshot.

## 13. Kiểm thử cách ly bộ nhớ không cần gọi LLM

Trước khi kiểm tra lời đáp của từng model, hãy chứng minh chính sách bộ nhớ hoạt động độc lập. Điều này loại bỏ độ ngẫu nhiên của mô hình khỏi kết quả thử nghiệm.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.UserMessage;

class MultipleMemoryPoliciesTest {

    @Test
    void twoMemoryInstancesDoNotShareMessages() {
        ChatMemory quickMemory =
                MessageWindowChatMemory.builder()
                        .chatMemoryRepository(
                                new InMemoryChatMemoryRepository())
                        .maxMessages(6)
                        .build();

        ChatMemory deepMemory =
                MessageWindowChatMemory.builder()
                        .chatMemoryRepository(
                                new InMemoryChatMemoryRepository())
                        .maxMessages(24)
                        .build();

        String id = "student-42";

        quickMemory.add(id, List.of(
                new UserMessage("Tôi chọn Java 21")
        ));

        assertEquals(1, quickMemory.get(id).size());
        assertTrue(deepMemory.get(id).isEmpty());

        deepMemory.add(id, List.of(
                new UserMessage("Tôi muốn học Vector Store")
        ));

        assertEquals(
                "Tôi chọn Java 21",
                quickMemory.get(id).get(0).getText());

        assertEquals(
                "Tôi muốn học Vector Store",
                deepMemory.get(id).get(0).getText());
    }
}
~~~

Đây là kiểm thử **mức memory**; nó chứng minh rằng hai repository in-memory riêng không trao đổi thông điệp chỉ vì cùng string ID. Nó chưa chứng minh ChatClient gọi đúng model/Advisor. Với tích hợp nhiều client, bổ sung kiểm thử wiring Spring Context, mock ChatModel có kiểm soát và kiểm tra routing.

### 13.1. Bảng kịch bản cần thử

| Tình huống | Kỳ vọng |
| --- | --- |
| QUICK hỏi hai lượt bằng cùng ID | Lượt sau có ngữ cảnh QUICK gần nhất. |
| QUICK và DEEP cách ly theo repository | DEEP không đọc được lịch sử QUICK nếu chưa có cơ chế chuyển tiếp. |
| Hai ChatClient chia sẻ đúng một ChatMemory | Client B có thể tiếp tục phần lịch sử được giữ của client A. |
| Cùng kho nhưng thay namespace ID | Không vô tình trộn hai chế độ/tenant. |
| Chuyển model giữa một hội thoại dùng chung | Không nhân đôi Memory Advisor hoặc tạo khóa mới ngoài ý định. |
| Chạy quá cửa sổ nhỏ | Message cũ bị loại theo chính sách, không nhầm với lỗi model. |
| Restart ứng dụng dùng in-memory repository | Lịch sử cũ mất. |
| Restart ứng dụng dùng JDBC repository bền vững | Lịch sử còn được lưu có thể đọc lại bằng cùng ID. |
| Hai request cùng ID đến đồng thời | Phát hiện và xử lý được lost update/đảo thứ tự. |
| Người dùng thử conversation ID thuộc người khác | Backend từ chối trước khi Advisor truy xuất. |

## 14. Các lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Spring báo `NoUniqueBeanDefinitionException` cho ChatClient | Có nhiều bean ChatClient và điểm injection không chọn rõ. | Dùng `@Qualifier` hoặc xác định một bean `@Primary` thực sự mặc định. |
| ChatClient lấy nhầm ChatMemory | Có nhiều bean `ChatMemory` và injection thiếu qualifier. | Đặt tên bean và dùng `@Qualifier` tại từng phương thức tạo ChatClient. |
| QUICK thay đổi cấu hình DEEP | Tái sử dụng cùng builder mutable hoặc dùng `mutate()` mà không hiểu các default được kế thừa. | Tạo builder độc lập hoặc kiểm tra đầy đủ cấu hình dẫn xuất. |
| Đổi client thì bot “quên” hội thoại | Memory/repository và namespace ID của hai client cách ly. | Quyết định có cần dùng chung lịch sử hay chủ đích chuyển snapshot. |
| DEEP chỉ thấy 6 message dù cấu hình 24 | Hai `MessageWindowChatMemory` dùng chung repository/ID, client khác đã cắt cửa sổ. | Dùng một chính sách chung hoặc tách kho/ID. |
| Model B thiếu logging/observability | Tạo `ChatClient.builder(model)` thủ công, bỏ qua builder customizer của Boot. | Dùng `ChatClientBuilderConfigurer` cùng phần observability theo version. |
| Memory Advisor báo lỗi thiếu conversation ID | Request không truyền `MemoryAdvisor.CONVERSATION_ID`. | Luôn truyền ID đã kiểm tra quyền trên từng request. |
| Hai lần hỏi cùng ID ghi đè lịch sử | Cùng snapshot bị đọc/ghi song song. | Tuần tự hóa hoặc version hóa theo conversation ID. |
| Nhiều lần thêm history vào prompt | Tự ghép `ChatMemory.get` và cùng lúc gắn Memory Advisor. | Chọn một cơ chế xây dựng lịch sử cho từng đường gọi. |
| Prompt tăng token bất thường | Cửa sổ lớn, retrieval trùng hoặc nhiều Advisor cùng bổ sung ngữ cảnh. | Đo prompt cuối và áp dụng ngân sách token/retrieval. |
| Người dùng thấy dữ liệu của tenant khác | ID/Vector Store filter thiếu phân quyền. | Kiểm tra quyền ở backend và bộ lọc tenant trước truy xuất. |
| Chuyển model tự động gọi lại tool gây tác dụng lặp | Retry/fallback không có idempotency. | Thiết kế chính sách retry và bảo vệ tool ở tầng nghiệp vụ. |

## 15. Bài thực hành: hai trợ lý cho nền tảng học Spring AI

### Yêu cầu

Hãy triển khai một ứng dụng Spring Boot với hai bean ChatClient:

1. **QUICK:** cùng model mặc định, trả lời ngắn, giữ tối đa 6 message.
2. **DEEP:** cùng model mặc định, giải thích kiến trúc có ví dụ, giữ tối đa 24 message.
3. Hai chế độ có `ChatMemory` riêng và repository in-memory riêng.
4. Router nhận `Mode`, câu hỏi và conversation ID **đã được backend xác thực**.
5. Truyền ID qua `MemoryAdvisor.CONVERSATION_ID` ở mỗi lượt gọi.
6. Tạo hai hội thoại giả, kiểm tra QUICK và DEEP không tự thấy lịch sử của nhau.
7. Thử phương án thay thế: cho cả hai ChatClient dùng một `ChatMemory` chung, thống nhất chính sách cửa sổ. Quan sát sự tiếp nối lịch sử khi chuyển từ QUICK sang DEEP.
8. Thử tạo hai model khác nhau qua hai bean `ChatModel`, dùng `ChatClientBuilderConfigurer` và kiểm tra `@Qualifier` đã chọn đúng model.
9. Thiết kế phép thử hai request cùng ID và xác định chiến lược ngăn lost update.
10. Nêu cách chuyển từ repository RAM sang JDBC bền vững, bảo vệ dữ liệu theo tenant và giới hạn token khi sử dụng Vector Store.

### Tiêu chí hoàn thành

- Hai ChatClient tồn tại độc lập về cấu hình mặc định và được inject chính xác.
- Nêu rõ mô hình dùng chung hay khác nhau, và bộ nhớ chia sẻ hay cách ly.
- Cùng ID trên **hai repository độc lập** không làm trộn dữ liệu; **một repository chung** chỉ chia sẻ có chủ đích.
- Hiểu vì sao policy 6 và 24 message không nên đồng thời ghi lên cùng snapshot.
- Router truyền ID đã kiểm tra quyền, không giữ state người dùng trong singleton.
- Kiểm soát được restart, retry, chi phí token, hành vi Tool Calling Advisor và quyền riêng tư.

## 16. Câu hỏi tự kiểm tra

**1. Có bắt buộc một ChatClient tương ứng đúng một ChatModel không?**

Không. Nhiều ChatClient có thể dùng chung một ChatModel, trong khi mỗi client có default system prompt hoặc Advisor riêng. Ngược lại, nhiều client có thể gắn với các model khác nhau.

**2. Có thể tạo hai ChatClient khác cấu hình bằng một `ChatClient.Builder` auto-configured không?**

Có thể inject builder prototype của Spring AI Boot ở các điểm injection riêng, mỗi nơi nhận builder riêng. Tránh dùng cùng đối tượng builder mutable để thay đổi liên tiếp mà không kiểm soát cấu hình.

**3. Vì sao cần `@Qualifier`?**

Khi có nhiều bean cùng kiểu, `@Qualifier` cho biết dependency nào được chọn, ví dụ ChatClient QUICK/DEEP hoặc ChatMemory cửa sổ 6/24.

**4. Hai ChatClient có hai memory riêng, dùng cùng conversation ID thì có chia sẻ lịch sử không?**

Không tự động nếu chúng dùng repository độc lập. String ID giống nhau không tạo cầu nối dữ liệu giữa hai kho khác nhau.

**5. Hai ChatClient dùng chung repository và ID, nhưng cửa sổ 6/24 có an toàn không?**

Có nguy cơ client giữ cửa sổ 6 loại bỏ message mà client 24 vẫn cần. Cần chung một chính sách hoặc thiết kế nguồn lịch sử đầy đủ và các view truy xuất riêng.

**6. Vì sao Memory Advisor cần conversation ID?**

Nó cần biết phải lấy/ghi lịch sử của cuộc hội thoại nào. Thiếu ID ở các advisor yêu cầu khóa này có thể gây `IllegalArgumentException` khi gọi.

**7. Chuyển từ model A sang model B có tự sao chép history không?**

Không. Phụ thuộc việc hai ChatClient có cùng ChatMemory/repository, cùng ID và cùng chính sách hay không.

**8. Vì sao không chỉ dùng `ChatClient.builder(model)` cho mọi model trong Boot?**

Cách tạo trực tiếp có thể bỏ qua observability và các customizer của builder tự cấu hình. Với nhiều model trong ứng dụng thật, nên dùng `ChatClientBuilderConfigurer` theo tài liệu phiên bản đang chạy.

**9. Vector Store có thể thay thế hoàn toàn lịch sử tuần tự của ChatMemory không?**

Không. Vector Store phục vụ retrieval theo ngữ nghĩa; nó có thể bỏ sót, trả dữ liệu lỗi thời hoặc ngoài phạm vi nếu lọc sai.

**10. Đã tách memory theo ChatClient thì còn cần kiểm tra quyền theo conversation ID không?**

Có. Cách ly chức năng không đồng nghĩa phân quyền theo user/tenant. Backend vẫn phải xác thực quyền đọc/ghi với từng hội thoại.

**11. Hai client dùng chung ChatMemory có thể ghi đồng thời không?**

Có thể nhận request đồng thời, nhưng phải xử lý khả năng read–modify–save gây lost update nếu muốn bảo đảm thứ tự hội thoại.

**12. Nên làm gì khi Spring AI nâng sang Session Memory?**

Giữ nguyên tư duy chia ChatClient theo model/chính sách nhưng thay API bộ nhớ và Advisor tương ứng, đồng thời kiểm tra migration dữ liệu nếu đang dùng repository ChatMemory cũ.

## 17. Kết luận

Tách nhiều `ChatClient` là cách đưa **chính sách chọn mô hình, cấu hình prompt, Advisor và ngữ cảnh hội thoại** thành những thành phần rõ ràng trong ứng dụng Spring AI. Với một ChatModel, có thể dùng các điểm injection `ChatClient.Builder` prototype để tạo hai client độc lập về cấu hình. Với nhiều ChatModel, cần định tuyến rõ ràng và bảo toàn các thiết lập Boot qua `ChatClientBuilderConfigurer` khi thích hợp.

Quyết định khó nhất thường nằm ở **ranh giới bộ nhớ**: chia sẻ để tiếp tục hội thoại, hay tách để bảo vệ dữ liệu và áp dụng chính sách khác nhau. Dù chọn cách nào, backend vẫn cần xác minh conversation ID và tenant, giới hạn token, xử lý các lượt ghi đồng thời và kiểm soát dữ liệu đi vào Memory Advisor/Vector Store. Bản thân việc có hai ChatClient không bảo đảm an toàn hay tính nhất quán nếu ranh giới dữ liệu chưa được thiết kế.

### Tài liệu tham khảo

- [Spring AI Reference — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): Multiple Chat Models, prototype ChatClient.Builder, `ChatClientBuilderConfigurer`, `mutate()` và default Advisors.
- [Spring AI Reference — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `MessageWindowChatMemory`, `ChatMemoryRepository`, conversation ID, Memory Advisor và cửa sổ message.
- [Spring AI Reference — Advisors](https://docs.spring.io/spring-ai/reference/api/advisors.html): tổ chức Advisor chain, truy xuất ngữ nghĩa và tích hợp bộ nhớ.
- [Spring AI Reference — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): thay đổi API giữa các phiên bản và hướng nâng cấp từ ChatMemory sang Session Memory.
