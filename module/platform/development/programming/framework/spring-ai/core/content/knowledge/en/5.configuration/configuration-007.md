# Khai báo ChatModel và ChatClient thủ công

Trong module **SPRING_AI_CORE**, Spring AI cung cấp các abstraction để ứng dụng Spring Boot gửi yêu cầu đến mô hình AI. `ChatModel` là giao diện gọi mô hình ở mức thấp hơn: nhận `Prompt` và trả về `ChatResponse`. `ChatClient` là API fluent xây dựng trên `ChatModel`, giúp tạo yêu cầu, thêm system/user message, truyền tùy chọn và đọc kết quả thuận tiện.

Spring Boot có thể tự cấu hình các bean này khi ứng dụng thêm provider starter và khai báo thuộc tính cần thiết. Tuy nhiên, có những trường hợp cần chủ động tạo đối tượng: tùy chỉnh cách khởi tạo provider, dùng nhiều model trong cùng ứng dụng, thiết lập các cấu hình chat riêng theo nghiệp vụ hoặc kiểm soát rõ dependency được inject vào service. Khi đó, ta có thể khai báo `@Bean` trong một lớp `@Configuration`.

Sau bài học, người học có thể:

- Giải thích khi nào cần khai báo `ChatModel` và `ChatClient` thủ công.
- Tạo provider API, model và client thành các Spring bean.
- Cấu hình model cùng các tùy chọn mặc định mà không hard-code credential.
- Inject đúng model/client khi ứng dụng có nhiều cấu hình AI.
- Phân biệt cấu hình thủ công với cơ chế auto-configuration của Spring Boot.

## 1. Quan hệ giữa ChatModel và ChatClient

`ChatModel` là abstraction đại diện cho khả năng gọi một mô hình chat. Mỗi provider có implementation riêng, ví dụ OpenAI có `OpenAiChatModel`. Ứng dụng có thể gọi model trực tiếp bằng `call(Prompt)` để kiểm soát rõ đối tượng đầu vào và đọc `ChatResponse`.

`ChatClient` cung cấp giao diện dễ đọc hơn cho các luồng hội thoại thông thường. Nó được tạo từ một `ChatModel` và có thể cấu hình các mặc định như system message hoặc options. Một `ChatClient` không tự thay thế provider hay model; nó sử dụng `ChatModel` được truyền vào khi khởi tạo.

```mermaid
flowchart TD
    A[Spring configuration] --> B[Provider API client]
    B --> C[ChatModel implementation]
    C --> D[ChatClient]
    C --> E[Service dùng ChatModel trực tiếp]
    D --> F[Service dùng ChatClient]
```

| Thành phần | Trách nhiệm | Khi nào dùng |
|---|---|---|
| Provider API client | Giao tiếp với API cụ thể của nhà cung cấp. | Khi tự tạo model implementation hoặc cần tùy chỉnh client của provider. |
| `ChatModel` | Chuẩn hóa thao tác gọi mô hình, nhận `Prompt` và trả `ChatResponse`. | Khi cần kiểm soát rõ prompt, response, metadata hoặc muốn xây dựng abstraction riêng. |
| `ChatClient` | Cung cấp API fluent để xây dựng yêu cầu chat. | Khi triển khai service hội thoại, trợ lý hoặc tính năng sinh nội dung. |

Trong một ứng dụng thông thường, service nghiệp vụ có thể chỉ phụ thuộc vào `ChatClient`. Những tầng cần xử lý sâu response hoặc tích hợp đặc thù có thể dùng trực tiếp `ChatModel`.

## 2. Khi nào nên khai báo bean thủ công?

Khai báo thủ công hữu ích trong các tình huống sau:

- Cần tùy chỉnh cách tạo provider API client hoặc thiết lập model options mặc định.
- Ứng dụng sử dụng nhiều model, chẳng hạn một model cho hỗ trợ khách hàng và một model cho phân loại nội dung.
- Mỗi chức năng cần system prompt hoặc mặc định riêng, được đóng gói trong một `ChatClient` riêng.
- Cần thay thế model bằng implementation hoặc cấu hình do ứng dụng quản lý.
- Muốn khai báo rõ ràng dependency và lựa chọn model tại điểm inject.

Nếu chỉ dùng một provider với cấu hình tiêu chuẩn, auto-configuration thường ít mã hơn. Khi đã có lý do cần tự quản lý bean, hãy tập trung cấu hình tại một lớp Spring configuration để vòng đời và dependency dễ kiểm soát.

## 3. Khai báo ChatModel cho một provider

Ví dụ dưới đây sử dụng OpenAI làm provider minh họa. Cần có provider starter tương thích với phiên bản Spring AI trong dự án. Mã dùng API builder của OpenAI integration; tên package và API khởi tạo cụ thể cần thống nhất với phiên bản dependency mà dự án quản lý.

Trước tiên, đặt các thuộc tính trong `application.yml`:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL:gpt-4o-mini}
```

API key được lấy từ biến môi trường. Tên model có thể có giá trị mặc định vì đây là cấu hình không bí mật; cần chọn model mà credential và tài khoản provider hiện tại được phép sử dụng.

Tạo lớp cấu hình:

```java
package com.example.ai.config;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.openai.OpenAiChatModel;
import org.springframework.ai.openai.OpenAiChatOptions;
import org.springframework.ai.openai.api.OpenAiApi;

@Configuration
public class AiModelConfiguration {

    @Bean
    OpenAiApi openAiApi(
            @Value("${spring.ai.openai.api-key}") String apiKey) {
        return OpenAiApi.builder()
                .apiKey(apiKey)
                .build();
    }

    @Bean
    ChatModel openAiChatModel(
            OpenAiApi openAiApi,
            @Value("${spring.ai.openai.chat.options.model}") String modelName) {
        OpenAiChatOptions options = OpenAiChatOptions.builder()
                .model(modelName)
                .temperature(0.2)
                .build();

        return OpenAiChatModel.builder()
                .openAiApi(openAiApi)
                .defaultOptions(options)
                .build();
    }
}
```

Các bean được tạo theo dependency:

1. Spring tạo `OpenAiApi` từ credential đã được nạp vào cấu hình.
2. Spring inject `OpenAiApi` và tên model vào phương thức tạo `ChatModel`.
3. `OpenAiChatModel` giữ provider API client cùng options mặc định và được đăng ký dưới kiểu abstraction `ChatModel`.

Việc khai báo kiểu trả về là `ChatModel` giúp service phụ thuộc vào abstraction chung. Nếu cần dùng API đặc thù của implementation, có thể khai báo kiểu cụ thể hoặc inject bằng qualifier phù hợp. Với cấu hình trên, không cần tạo model mới trong mỗi lần xử lý request; Spring quản lý bean và inject vào các thành phần sử dụng.

`temperature(0.2)` chỉ là giá trị minh họa. Hãy chọn options dựa trên tác vụ và khả năng provider. Tham số có thể được provider bỏ qua hoặc giới hạn; giá trị temperature thấp cũng không bảo đảm nội dung luôn đúng hay hoàn toàn tất định.

## 4. Khai báo ChatClient từ ChatModel

Sau khi có bean `ChatModel`, tạo `ChatClient` bằng `ChatClient.builder(...)`. Có thể thiết lập system message mặc định và những cấu hình dùng chung cho client:

```java
package com.example.ai.config;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AiClientConfiguration {

    @Bean
    ChatClient supportChatClient(
            @Qualifier("openAiChatModel") ChatModel chatModel) {
        return ChatClient.builder(chatModel)
                .defaultSystem("""
                    Bạn là trợ lý hỗ trợ khách hàng.
                    Trả lời bằng tiếng Việt, rõ ràng và ngắn gọn.
                    Nếu thiếu dữ liệu để kết luận, hãy yêu cầu bổ sung.
                    """)
                .build();
    }
}
```

`@Qualifier("openAiChatModel")` chỉ rõ bean `ChatModel` mà client phụ thuộc. Cách này không phụ thuộc vào việc tên tham số có được giữ trong bytecode khi biên dịch hay không, đồng thời giúp người đọc nhận ra quan hệ giữa hai bean.

Sau khi khai báo bean, service chỉ cần inject `ChatClient`:

```java
package com.example.ai.service;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
public class SupportAssistant {

    private final ChatClient chatClient;

    public SupportAssistant(
            @Qualifier("supportChatClient") ChatClient supportChatClient) {
        this.chatClient = supportChatClient;
    }

    public String answer(String question) {
        return chatClient.prompt()
                .user(question)
                .call()
                .content();
    }
}
```

`defaultSystem` được áp dụng như mặc định của client. Request vẫn có thể cung cấp user message và những nội dung cần thiết cho từng lần gọi. Không đưa dữ liệu riêng của người dùng vào default system vì bean thường được dùng chung giữa nhiều request.

## 5. Dùng nhiều ChatModel và ChatClient trong cùng ứng dụng

Một ứng dụng có thể cần các cấu hình AI khác nhau. Ví dụ, model hỗ trợ khách hàng cần câu trả lời tiếng Việt tự nhiên, còn model phân loại yêu cầu cần đầu ra ngắn theo nhãn. Có thể khai báo nhiều bean `ChatModel`, sau đó tạo client riêng cho từng mục đích.

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.openai.OpenAiChatModel;
import org.springframework.ai.openai.OpenAiChatOptions;
import org.springframework.ai.openai.api.OpenAiApi;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MultiModelConfiguration {

    @Bean("supportChatModel")
    ChatModel supportChatModel(OpenAiApi openAiApi) {
        return OpenAiChatModel.builder()
                .openAiApi(openAiApi)
                .defaultOptions(OpenAiChatOptions.builder()
                        .model("gpt-4o-mini")
                        .temperature(0.4)
                        .build())
                .build();
    }

    @Bean("classificationChatModel")
    ChatModel classificationChatModel(OpenAiApi openAiApi) {
        return OpenAiChatModel.builder()
                .openAiApi(openAiApi)
                .defaultOptions(OpenAiChatOptions.builder()
                        .model("gpt-4o-mini")
                        .temperature(0.0)
                        .build())
                .build();
    }

    @Bean("supportChatClient")
    ChatClient supportChatClient(
            @org.springframework.beans.factory.annotation.Qualifier("supportChatModel")
            ChatModel model) {
        return ChatClient.builder(model)
                .defaultSystem("Bạn là trợ lý hỗ trợ khách hàng bằng tiếng Việt.")
                .build();
    }

    @Bean("classificationChatClient")
    ChatClient classificationChatClient(
            @org.springframework.beans.factory.annotation.Qualifier("classificationChatModel")
            ChatModel model) {
        return ChatClient.builder(model)
                .defaultSystem("Phân loại yêu cầu theo các nhãn đã cho.")
                .build();
    }
}
```

Trong mã thực tế, có thể import `Qualifier` để tránh dùng tên đầy đủ của annotation. Các bean có tên giúp phân biệt vai trò; khi inject vào service, hãy chỉ rõ qualifier:

```java
@Service
public class TicketClassifier {

    private final ChatClient chatClient;

    public TicketClassifier(
            @Qualifier("classificationChatClient") ChatClient chatClient) {
        this.chatClient = chatClient;
    }
}
```

Nếu có nhiều bean cùng kiểu mà injection không có qualifier hoặc bean mặc định, Spring có thể báo lỗi không xác định được ứng viên. `@Primary` có thể đánh dấu một bean ưu tiên chung, nhưng `@Qualifier` thường rõ ràng hơn khi mỗi service có mục đích khác nhau. Không nên dựa vào thứ tự khai báo bean để chọn model.

Ví dụ trên dùng chung `OpenAiApi` cho hai model để minh họa việc tách options và client. Nếu mỗi model cần endpoint, credential hoặc provider khác nhau, hãy tạo provider API client riêng và inject đúng client vào từng model. Không dùng chung credential nếu chính sách bảo mật yêu cầu tách theo tác vụ hoặc môi trường.

## 6. Kết hợp cấu hình mặc định và tùy chọn theo request

Options được đặt khi tạo `ChatModel` thường là mặc định của model. Với tác vụ cần điều chỉnh riêng, có thể truyền options trong yêu cầu qua API của `ChatClient` hoặc tạo `Prompt` với chat options tương ứng. Ví dụ minh họa với `ChatClient`:

```java
String conciseAnswer = chatClient.prompt()
        .user("Tóm tắt lợi ích của dependency injection trong ba ý.")
        .options(OpenAiChatOptions.builder()
                .temperature(0.1)
                .build())
        .call()
        .content();
```

Các options theo request có thể ghi đè hoặc kết hợp với mặc định theo quy tắc của abstraction và provider. Hãy kiểm tra hành vi của phiên bản Spring AI đang dùng, đặc biệt khi options chứa model, giới hạn token hoặc tham số riêng. Không cho phép người dùng cuối tùy ý chọn mọi tham số provider nếu điều đó có thể làm tăng chi phí hoặc vượt chính sách vận hành.

Không nên tạo một `ChatClient` mới cho từng request chỉ để thay đổi một vài tham số. Giữ bean dùng chung cho cấu hình ổn định; truyền dữ liệu động và options được phép trong từng lần gọi. Nếu cần client với system prompt hoặc chính sách khác nhau, tạo bean riêng để ranh giới nghiệp vụ được thể hiện rõ.

## 7. Phân biệt cấu hình thủ công và auto-configuration

Khi thêm starter Spring AI cho provider, Spring Boot có thể tự tạo các bean như provider API client, `ChatModel` và builder của `ChatClient` dựa trên classpath cùng thuộc tính cấu hình. Cấu hình thủ công bổ sung bean do ứng dụng kiểm soát.

Hai cách có thể tương tác với nhau:

| Cách cấu hình | Đặc điểm | Lưu ý |
|---|---|---|
| Auto-configuration | Tạo bean theo starter và thuộc tính. | Ít mã, thuận tiện cho trường hợp tiêu chuẩn. |
| Khai báo `@Bean` thủ công | Ứng dụng chủ động tạo provider client, model và client. | Kiểm soát rõ hơn nhưng cần quản lý dependency và xung đột bean. |
| Kết hợp có chủ đích | Một số bean dùng mặc định, một số bean do ứng dụng tạo riêng. | Phải hiểu điều kiện auto-configuration và tên/kiểu bean để tránh tạo trùng hoặc inject nhầm. |

Nhiều auto-configuration sử dụng điều kiện như `@ConditionalOnMissingBean` để không tạo bean mặc định khi ứng dụng đã cung cấp bean tương ứng. Tuy nhiên, điều kiện chính xác phụ thuộc starter và phiên bản. Hãy kiểm tra báo cáo điều kiện auto-configuration hoặc log khởi động khi ứng dụng có bean trùng kiểu.

Tránh vô tình khai báo hai `ChatModel` cùng mục đích, hoặc tạo một `ChatClient` từ model khác với model mà service mong đợi. Nếu muốn tự quản lý hoàn toàn, cần xác định rõ những auto-configuration nào vẫn được bật và những bean nào thuộc trách nhiệm của ứng dụng. Không loại trừ toàn bộ auto-configuration của Spring AI một cách tùy tiện vì có thể làm mất các thành phần hỗ trợ khác.

## 8. Quản lý cấu hình và bảo mật

Khai báo thủ công không có nghĩa là ghi credential trực tiếp vào phương thức `@Bean`. Hãy lấy API key từ biến môi trường, secret manager hoặc nguồn cấu hình an toàn. Không đưa secret vào constructor literal, mã kiểm thử được commit, log hoặc exception.

Các giá trị có thể cấu hình bên ngoài gồm:

- API key và endpoint của provider.
- Tên model mặc định.
- Temperature, giới hạn token và các options phù hợp.
- Timeout, retry hoặc giới hạn kết nối ở lớp client nếu provider/API hỗ trợ.
- System prompt mặc định theo chức năng, nếu chính sách cho phép quản lý bằng cấu hình.

Chỉ những giá trị thực sự cần thay đổi theo môi trường mới nên đưa ra cấu hình. Không biến mọi tham số thành property nếu điều đó làm ứng dụng khó hiểu hoặc cho phép người vận hành thay đổi ngoài ý muốn. Credential cần quyền truy cập tối thiểu và được tách giữa môi trường phát triển, kiểm thử và production.

## 9. Kiểm thử cấu hình bean

Có thể kiểm tra cấu hình thủ công ở nhiều mức:

1. **Context test:** khởi tạo Spring context với cấu hình test và xác nhận các bean mong đợi được tạo, inject đúng qualifier.
2. **Unit test service:** mock `ChatClient` hoặc abstraction phù hợp để kiểm tra service truyền yêu cầu và xử lý kết quả.
3. **Kiểm thử model:** dùng fake/mock `ChatModel` để kiểm tra logic tạo prompt, xử lý `ChatResponse` mà không gọi provider thật.
4. **Integration test:** gọi provider trong môi trường có kiểm soát để xác minh credential, model ID và options thực sự được chấp nhận.

Integration test cần credential riêng, giới hạn chi phí và không nên mặc định chạy trong mọi vòng build nếu phụ thuộc dịch vụ bên ngoài. Không log giá trị cấu hình để chứng minh bean đã được tạo; chỉ kiểm tra kiểu bean, tên bean hoặc trạng thái cấu hình mà không tiết lộ secret.

## 10. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Không tạo được `OpenAiApi` | Thiếu API key hoặc cấu hình provider không hợp lệ. | Kiểm tra biến môi trường và placeholder; không in key ra log. |
| Không tạo được `ChatModel` | Sai API của phiên bản, thiếu dependency provider hoặc options không hợp lệ. | Kiểm tra starter/BOM và API builder tương ứng phiên bản. |
| `NoUniqueBeanDefinitionException` | Có nhiều bean `ChatModel` hoặc `ChatClient` mà injection không chỉ rõ ứng viên. | Dùng `@Qualifier` hoặc chọn một `@Primary` phù hợp. |
| Service dùng nhầm model | Client được tạo từ bean khác với bean dự kiến. | Đặt tên bean theo chức năng và inject qualifier tường minh. |
| Có bean trùng do auto-configuration | Cấu hình thủ công và starter cùng tạo bean hoặc điều kiện back-off không như dự kiến. | Xem condition report và cấu hình rõ bean thuộc ứng dụng hay starter. |
| Model từ chối hoặc lỗi khi gọi | Credential, model ID, quyền hoặc giới hạn provider không phù hợp. | Kiểm tra cấu hình provider và xử lý exception ở tầng gọi mô hình. |

## 11. Checklist trước khi sử dụng ChatModel và ChatClient thủ công

- [ ] Provider starter và API builder khớp với phiên bản Spring AI trong dự án.
- [ ] `ChatModel` được khai báo thành bean và nhận cấu hình từ nguồn bên ngoài.
- [ ] `ChatClient` được tạo từ đúng `ChatModel`.
- [ ] System prompt mặc định không chứa dữ liệu riêng của từng request.
- [ ] Các bean có tên và qualifier rõ ràng khi ứng dụng dùng nhiều model/client.
- [ ] Auto-configuration được kiểm tra để tránh bean trùng hoặc inject nhầm.
- [ ] API key không xuất hiện trong mã nguồn, file cấu hình được commit hoặc log.
- [ ] Options mặc định và options theo request được giới hạn phù hợp.
- [ ] Có kiểm thử context, service và integration ở mức cần thiết.

Khai báo `ChatModel` và `ChatClient` thủ công giúp ứng dụng kiểm soát rõ cách tạo model, tùy chọn mặc định và dependency của từng chức năng. Khi kết hợp bean configuration, qualifier và cấu hình bên ngoài một cách nhất quán, ứng dụng Spring Boot có thể tổ chức nhiều luồng AI dễ bảo trì, kiểm thử và vận hành hơn.
