# Tạo ChatClient bằng create, builder hoặc bean được cấu hình

## Mục tiêu bài học

Sau bài học này, bạn có thể:

- Giải thích vai trò của `ChatClient` và mối quan hệ với `ChatModel`.
- Tạo một client nhanh bằng `ChatClient.create(chatModel)`.
- Tùy chỉnh client bằng `ChatClient.builder(chatModel)`.
- Khai báo `ChatClient` thành Spring bean và inject vào service.
- Chọn cách khởi tạo phù hợp khi ứng dụng có một hoặc nhiều model/provider.
- Kiểm thử cấu hình client và tổ chức việc sử dụng client trong ứng dụng Spring Boot.

## `ChatClient` làm gì?

`ChatClient` là API fluent cấp cao của Spring AI để xây dựng và gửi yêu cầu đến mô hình chat. Nó giúp ứng dụng ghép system message, user message, tham số, tùy chọn, advisor và cách nhận kết quả trong một chuỗi lời gọi dễ đọc.

`ChatClient` làm việc trên một `ChatModel`. `ChatModel` là abstraction đại diện cho model chat được cấu hình qua một provider; `ChatClient` cung cấp cách sử dụng thuận tiện hơn trong mã nghiệp vụ. Tạo một `ChatClient` không tự tạo ra model mới, không huấn luyện model và cũng không làm thay đổi năng lực của provider.

Luồng cơ bản:

```mermaid
flowchart LR
    A[Spring Service] --> B[ChatClient]
    B --> C[ChatModel]
    C --> D[Provider Adapter]
    D --> E[Chat Model]
    E --> D --> C --> B --> A
```

Spring AI cung cấp ba cách khởi tạo thường gặp:

1. `ChatClient.create(chatModel)` tạo client với cấu hình mặc định.
2. `ChatClient.builder(chatModel)` tạo builder để tùy chỉnh trước khi gọi `build()`.
3. Spring Boot cung cấp `ChatClient.Builder` đã được auto-configure; ứng dụng dùng builder đó để khai báo một `ChatClient` bean và inject vào các service.

## Chuẩn bị `ChatModel`

Các cách tạo client đều cần một `ChatModel`. Trong ứng dụng Spring Boot, starter của provider và cấu hình tương ứng thường giúp Spring AI auto-configure model bean.

Ví dụ cấu hình provider trong `application.yml`:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL}
```

API key và model ID được cấp từ môi trường chạy. Không ghi API key thật vào source code hoặc file cấu hình được commit. Tên property và starter phải khớp với phiên bản Spring AI đang sử dụng.

Sau khi starter được cấu hình hợp lệ, ứng dụng có thể inject `ChatModel`:

```java
@Service
public class ExampleService {

    private final ChatModel chatModel;

    public ExampleService(ChatModel chatModel) {
        this.chatModel = chatModel;
    }
}
```

Trong các ví dụ tiếp theo, `chatModel` là bean được Spring quản lý và cấu hình cho provider đã chọn.

## Cách 1: tạo nhanh bằng `ChatClient.create(...)`

Khi chỉ cần một client dùng cấu hình mặc định của `ChatModel`, có thể dùng phương thức tĩnh `ChatClient.create(chatModel)`:

```java
ChatClient chatClient = ChatClient.create(chatModel);
```

Sau đó gọi model:

```java
String answer = chatClient.prompt()
    .user("Spring AI ChatClient dùng để làm gì?")
    .call()
    .content();
```

`create(...)` là cách ngắn gọn để có một `ChatClient` mà không cần tùy chỉnh builder. Cách này phù hợp cho ví dụ nhỏ, thử nghiệm nhanh hoặc khi một thành phần chỉ cần client với hành vi mặc định.

Có thể khai báo bean trực tiếp từ `ChatModel`:

```java
@Configuration
public class AiConfiguration {

    @Bean
    ChatClient chatClient(ChatModel chatModel) {
        return ChatClient.create(chatModel);
    }
}
```

Bean được tạo khi Spring khởi tạo application context và có thể inject vào nhiều service. Không cần tạo client mới cho mỗi HTTP request. Mỗi lần gọi vẫn tạo prompt/request riêng bằng `chatClient.prompt()`.

## Cách 2: tùy chỉnh bằng `ChatClient.builder(...)`

Khi muốn đặt chỉ dẫn mặc định hoặc tùy chỉnh cách client hoạt động, dùng builder:

```java
ChatClient chatClient = ChatClient.builder(chatModel)
    .defaultSystem("""
        Bạn là trợ lý kỹ thuật Java.
        Trả lời bằng tiếng Việt, rõ ràng và có ví dụ ngắn.
        Nếu thiếu dữ kiện, hãy nêu rõ giới hạn.
        """)
    .build();
```

Builder cho phép cấu hình client trước khi tạo đối tượng hoàn chỉnh. Một số cấu hình thường gặp gồm:

- `defaultSystem(...)`: system message mặc định cho các prompt qua client.
- `defaultUser(...)`: user message mặc định nếu use case cần một nội dung nền dùng chung.
- `defaultOptions(...)`: các tùy chọn model/provider mặc định được adapter hỗ trợ.
- `defaultAdvisors(...)`: các advisor mặc định nếu ứng dụng sử dụng cơ chế advisor.

API cụ thể có thể thay đổi theo phiên bản Spring AI. Hãy kiểm tra Javadoc của release đang dùng trước khi áp dụng các phương thức builder ngoài ví dụ cơ bản.

Sau khi cấu hình, lời gọi có thể tập trung vào phần thay đổi theo request:

```java
String answer = chatClient.prompt()
    .user("Giải thích dependency injection trong Spring.")
    .call()
    .content();
```

System message mặc định đã được cấu hình trong client. Request vẫn có thể thêm chỉ dẫn riêng khi tác vụ cần, nhưng nên tránh các chỉ dẫn mâu thuẫn giữa mặc định và request.

## Cách 3: dùng builder được Spring Boot auto-configure

Khi sử dụng Spring Boot starter của Spring AI, auto-configuration thường cung cấp `ChatClient.Builder` dựa trên `ChatModel` được cấu hình. Ứng dụng có thể inject builder này vào một `@Configuration` class và tạo `ChatClient` bean.

```java
package com.example.springai.config;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AiConfiguration {

    @Bean
    ChatClient chatClient(ChatClient.Builder builder) {
        return builder
            .defaultSystem("""
                Bạn là trợ lý Java.
                Trả lời bằng tiếng Việt và giải thích thuật ngữ trước khi dùng.
                """)
            .build();
    }
}
```

Ở đây Spring tạo và inject `ChatClient.Builder`; ứng dụng chỉ cấu hình mặc định riêng rồi gọi `build()`. Bean `ChatClient` sau đó được Spring quản lý như các bean khác.

Lợi ích của cách này:

- Tận dụng cấu hình mặc định và các thành phần tích hợp mà Spring AI auto-configuration cung cấp.
- Tập trung system message, options hoặc advisors dùng chung tại một nơi.
- Inject cùng một client vào nhiều service mà không lặp mã khởi tạo.
- Có thể thay đổi cấu hình theo profile hoặc cấu hình ứng dụng.

`ChatClient.Builder` được auto-configure khi điều kiện của starter và các bean liên quan được đáp ứng. Nếu ứng dụng chưa thêm starter phù hợp, cấu hình provider thiếu hoặc có nhiều `ChatModel` gây mơ hồ, builder có thể không được tạo theo cách mong đợi. Khi đó cần kiểm tra điều kiện auto-configuration và chỉ rõ model cần dùng.

## Dùng `ChatClient` trong service

Sau khi khai báo bean, service chỉ cần inject `ChatClient`:

```java
package com.example.springai.service;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
public class JavaExplanationService {

    private final ChatClient chatClient;

    public JavaExplanationService(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    public String explain(String topic) {
        return chatClient.prompt()
            .user(user -> user
                .text("Giải thích {topic} cho người mới học Java.")
                .param("topic", topic))
            .call()
            .content();
    }
}
```

Service không cần biết API key, endpoint hay cách provider chuyển request. Nó chỉ mô tả nội dung cần gửi và cách lấy kết quả. Việc cấu hình model được xử lý tại lớp cấu hình Spring.

Controller có thể gọi service và trả kết quả qua REST API. Nên giữ logic nghiệp vụ trong service thay vì tạo `ChatClient` trực tiếp trong controller.

## So sánh ba cách khởi tạo

| Cách | Cách viết | Điểm mạnh | Phù hợp khi |
|---|---|---|---|
| `ChatClient.create(chatModel)` | Tạo client trực tiếp với mặc định. | Ngắn, dễ đọc, ít cấu hình. | Demo, thử nghiệm hoặc use case không cần defaults riêng. |
| `ChatClient.builder(chatModel)` | Tạo builder từ model rồi cấu hình. | Kiểm soát defaults trước khi build. | Cần system message, options hoặc advisors riêng. |
| Inject `ChatClient.Builder` và tạo bean | Dùng builder do Spring Boot auto-configure. | Tích hợp DI, tập trung cấu hình và tái sử dụng. | Ứng dụng Spring Boot thực tế có nhiều service dùng client. |

Ba cách không loại trừ nhau. Ví dụ, có thể dùng builder tĩnh khi cần tạo client thứ hai từ một model khác, trong khi client mặc định vẫn được khai báo thành bean. Hãy chọn cách phù hợp với vòng đời và trách nhiệm của client.

## Khi ứng dụng có nhiều model hoặc provider

Một ứng dụng có thể dùng nhiều model cho các mục tiêu khác nhau, chẳng hạn model nhanh để phân loại và model khác để tạo bản giải thích dài. Khi có nhiều bean `ChatModel`, việc inject theo kiểu đơn thuần có thể gây lỗi do Spring không biết chọn bean nào.

Có thể đặt tên bean và dùng `@Qualifier`:

```java
@Configuration
public class AiConfiguration {

    @Bean("classificationChatClient")
    ChatClient classificationChatClient(
        @Qualifier("classificationChatModel") ChatModel chatModel
    ) {
        return ChatClient.builder(chatModel)
            .defaultSystem("Phân loại nội dung theo các nhãn được cung cấp.")
            .build();
    }

    @Bean("explanationChatClient")
    ChatClient explanationChatClient(
        @Qualifier("explanationChatModel") ChatModel chatModel
    ) {
        return ChatClient.builder(chatModel)
            .defaultSystem("Giải thích kỹ thuật bằng tiếng Việt, có ví dụ.")
            .build();
    }
}
```

Tên `classificationChatModel` và `explanationChatModel` là ví dụ về bean do ứng dụng đăng ký. Chúng phải tồn tại và được cấu hình tương ứng. `@Qualifier` giúp chỉ rõ bean cần inject.

Service nhận đúng client:

```java
@Service
public class TicketService {

    private final ChatClient classificationClient;

    public TicketService(
        @Qualifier("classificationChatClient") ChatClient classificationClient
    ) {
        this.classificationClient = classificationClient;
    }
}
```

Nếu chỉ có một `ChatModel` chính, có thể dùng `@Primary` để xác định bean mặc định. Tuy nhiên, với các tác vụ cần model cụ thể, `@Qualifier` thể hiện ý định rõ hơn và tránh phụ thuộc vào lựa chọn ngầm.

Khi có nhiều model, cần kiểm tra khả năng hỗ trợ của từng model, chi phí, context window, modality, structured output và chính sách dữ liệu. Không giả định rằng hai `ChatClient` có cùng API nghĩa là hai model có hành vi hoặc tính năng giống nhau.

## Lưu ý về vòng đời và tái sử dụng

Thông thường, hãy tạo `ChatClient` ở thời điểm khởi tạo ứng dụng và tái sử dụng bean trong các service. Tạo một client mới trong mỗi request thường không mang lại lợi ích nếu cấu hình không đổi và làm phân tán logic khởi tạo.

Builder dùng để cấu hình client trước khi gọi `build()`. Không nên lưu dữ liệu riêng của người dùng vào builder dùng chung hoặc thay đổi cấu hình toàn cục trong lúc nhiều request đang chạy. Mỗi request nên tạo prompt, message và options riêng theo dữ liệu hợp lệ của request đó.

System message mặc định là chỉ dẫn gửi đến model, không phải cơ chế xác thực hoặc phân quyền. API key phải được quản lý bằng secret manager hoặc biến môi trường; quyền truy cập dữ liệu và tool phải được kiểm tra ở backend.

## Kiểm thử cấu hình `ChatClient`

Có thể chia kiểm thử thành các lớp:

1. **Kiểm thử bean:** khởi tạo application context với cấu hình thử nghiệm và xác minh `ChatClient` bean được tạo.
2. **Kiểm thử injection:** xác minh service nhận đúng bean, đặc biệt khi có nhiều client và dùng `@Qualifier`.
3. **Unit test service:** thay thành phần gọi model bằng mock/fake hoặc mock `ChatClient` phù hợp với API của phiên bản để kiểm tra xử lý kết quả và lỗi.
4. **Integration test provider:** gọi model thật trong profile riêng, sử dụng secret được cấp an toàn và quota giới hạn.
5. **Regression test defaults:** xác minh system message, model và options mặc định đúng với từng client sau khi thay đổi cấu hình.

Không cần gọi provider thật trong mọi unit test. Kiểm thử bean và dependency injection có thể chạy với cấu hình kiểm thử phù hợp. Khi đánh giá nội dung sinh ra, không so sánh nguyên văn câu trả lời như một hằng số vì model có đầu ra không tất định; hãy kiểm tra cấu trúc và tiêu chí nghiệp vụ.

## Lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Không tìm thấy `ChatClient.Builder` bean | Starter chưa đúng, auto-configuration không thỏa điều kiện hoặc cấu hình model lỗi. | Kiểm tra dependency, property và log khởi động. |
| Không inject được `ChatModel` | Chưa cấu hình provider hoặc có nhiều bean không xác định được bean chính. | Kiểm tra starter, API key, bean name, `@Primary` và `@Qualifier`. |
| Có nhiều client nhưng service nhận nhầm | Inject theo kiểu mà không chỉ rõ bean. | Dùng `@Qualifier` cho client có vai trò riêng. |
| Ứng dụng khởi động được nhưng lời gọi model thất bại | API key, model ID, quota hoặc endpoint không hợp lệ. | Kiểm tra cấu hình và lỗi trả về từ provider; không log secret. |
| Mỗi request lại tạo một client | Logic khởi tạo đặt trong controller hoặc method request. | Đưa cấu hình client vào `@Configuration` và tái sử dụng bean. |

## Ghi nhớ

- `ChatClient` là API fluent cấp cao xây dựng trên `ChatModel`.
- `ChatClient.create(chatModel)` tạo client nhanh với cấu hình mặc định.
- `ChatClient.builder(chatModel)` cho phép thiết lập defaults trước khi gọi `build()`.
- Spring Boot có thể cung cấp `ChatClient.Builder` đã auto-configure; ứng dụng dùng nó để tạo `ChatClient` bean.
- Inject và tái sử dụng bean trong service; tạo prompt riêng cho từng request.
- Khi có nhiều model/client, dùng bean name và `@Qualifier` để chọn đúng thành phần.
- Kiểm thử việc tạo bean, injection và defaults riêng; tách provider integration test khỏi unit test.
