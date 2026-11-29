# Giá trị mặc định và cấu hình riêng cho từng yêu cầu

## Mục tiêu bài học

Sau bài học này, bạn có thể:

- Phân biệt cấu hình mặc định của provider/model, cấu hình mặc định của `ChatClient` và tùy chọn riêng của từng request.
- Thiết lập chỉ dẫn hệ thống và tham số sinh nội dung dùng chung cho một client.
- Ghi đè tùy chọn ở cấp request bằng API của Spring AI.
- Chọn tham số phù hợp với từng tác vụ mà vẫn kiểm soát model, chi phí và quyền sử dụng.
- Tổ chức cấu hình theo môi trường và kiểm thử hành vi khi các lớp cấu hình cùng tham gia.

## Vì sao cần nhiều mức cấu hình?

Một ứng dụng Spring Boot có thể phục vụ nhiều tác vụ AI. Ví dụ, chức năng phân loại yêu cầu hỗ trợ cần câu trả lời ngắn và ổn định; chức năng gợi ý nội dung cần đầu ra phong phú hơn; chức năng tóm tắt tài liệu có thể cần giới hạn độ dài; một số yêu cầu nội bộ có thể cần dùng model khác với yêu cầu thông thường.

Nếu mọi request dùng cùng một tham số, ứng dụng khó điều chỉnh theo mục tiêu của từng tác vụ. Ngược lại, nếu mọi giá trị đều do client tự gửi, ứng dụng khó kiểm soát chi phí, model được phép dùng và hành vi của hệ thống.

Spring AI cho phép đặt giá trị mặc định khi cấu hình provider hoặc xây dựng `ChatClient`, rồi cung cấp tùy chọn riêng khi tạo từng lời gọi. Cách tổ chức này giúp giữ một chính sách chung cho ứng dụng và chỉ thay đổi những tham số cần thiết của request hiện tại.

## Ba mức cấu hình thường gặp

| Mức | Được khai báo ở đâu | Phạm vi tác động | Ví dụ |
|---|---|---|---|
| Cấu hình provider/model | `application.yml`, biến môi trường hoặc cấu hình Spring Boot | Model bean và các lời gọi dùng bean đó | API key, endpoint, model mặc định, timeout hoặc tham số provider hỗ trợ. |
| Cấu hình mặc định của `ChatClient` | `ChatClient.Builder` khi tạo bean | Những lời gọi qua client đó | System message mặc định, temperature mặc định, advisor mặc định. |
| Cấu hình riêng cho request | `ChatClient.prompt()` trước khi gọi `call()` hoặc `stream()` | Một lần gọi cụ thể | Temperature khác, model trong danh sách cho phép hoặc giới hạn đầu ra khác. |

Ba mức này có thể phối hợp. Tuy nhiên, chi tiết hợp nhất tùy chọn và độ ưu tiên khi cùng một thuộc tính được đặt ở nhiều nơi có thể phụ thuộc phiên bản Spring AI và adapter. Nên tránh khai báo trùng một thuộc tính ở nhiều lớp nếu không có chủ đích; khi cần ghi đè, hãy kiểm thử request thực tế trên đúng phiên bản đang sử dụng.

## Cấu hình provider làm giá trị nền

Với provider OpenAI, ứng dụng có thể khai báo API key và model mặc định trong `application.yml`:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL}
```

Tên property phụ thuộc starter và phiên bản Spring AI. Kiểm tra tài liệu của release đang dùng khi cấu hình endpoint tùy chỉnh, timeout hoặc các tham số khác. Không lưu API key thật trong repository; cấp giá trị qua biến môi trường hoặc secret manager.

Trong cấu hình này, `OPENAI_CHAT_MODEL` xác định model mặc định cho bean chat model của provider. Ứng dụng vẫn có thể dùng các tùy chọn khác cho từng request nếu adapter và model hỗ trợ.

Có thể tách cấu hình theo môi trường bằng profile. Ví dụ `application-dev.yml` và `application-prod.yml` có thể tham chiếu các biến môi trường hoặc secret khác nhau. Tránh đưa key thật vào cả hai file; chỉ đưa tên biến hoặc cấu trúc cấu hình không chứa bí mật vào repository.

## Đặt mặc định khi tạo `ChatClient`

`ChatClient.Builder` cho phép thiết lập các mặc định dùng chung cho những request được gửi qua client. Có thể đặt system message mặc định và các tùy chọn của provider.

Ví dụ dưới đây dùng `OpenAiChatOptions` để minh họa tùy chọn riêng của provider OpenAI:

```java
package com.example.springai.config;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.openai.OpenAiChatOptions;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AiConfiguration {

    @Bean
    ChatClient chatClient(ChatClient.Builder builder) {
        return builder
            .defaultSystem("""
                Bạn là trợ lý kỹ thuật Java.
                Trả lời bằng tiếng Việt, rõ ràng và không tự tạo dữ kiện khi thiếu căn cứ.
                """)
            .defaultOptions(OpenAiChatOptions.builder()
                .temperature(0.2)
                .build())
            .build();
    }
}
```

`defaultSystem` đặt chỉ dẫn mặc định cho các prompt qua client. Đây là nội dung gửi cho model, không phải cơ chế bảo mật hoặc phân quyền. `defaultOptions` đặt các tham số mặc định mà provider hỗ trợ, ví dụ temperature. `ChatClient` không tự thay đổi năng lực của model; các giá trị này chỉ ảnh hưởng cách request được gửi và cách model sinh kết quả.

`OpenAiChatOptions` là kiểu tùy chọn dành cho adapter OpenAI. Nếu dùng provider khác, hãy dùng kiểu options tương ứng hoặc abstraction chung được phiên bản đó hỗ trợ. Không truyền options của một provider sang adapter khác và giả định chúng có cùng ý nghĩa.

Nếu chỉ muốn cấu hình model và temperature bằng Spring Boot properties, có thể đặt chúng trong `application.yml` thay vì lặp lại cùng giá trị trong `defaultOptions`. Chọn một nơi làm nguồn mặc định chính cho từng thuộc tính để dễ đọc và vận hành.

## Ghi đè tùy chọn cho một request

Khi tạo prompt, có thể gọi `.options(...)` để truyền tùy chọn riêng cho request hiện tại. Ví dụ một tác vụ sáng tạo cần temperature cao hơn mức mặc định:

```java
String suggestion = chatClient.prompt()
    .options(OpenAiChatOptions.builder()
        .temperature(0.8)
        .build())
    .user("Đề xuất năm tên sáng tạo cho ứng dụng học Java.")
    .call()
    .content();
```

Request này dùng tùy chọn được cung cấp trong lời gọi hiện tại. Các request khác tiếp tục được tạo từ client mặc định. Cách dùng `.options(...)` và quy tắc kết hợp với mặc định cần được xác minh theo phiên bản Spring AI/provider đang triển khai; nếu muốn giữ một số thuộc tính mặc định, hãy kiểm tra rõ hành vi merge hoặc khai báo tường minh các thuộc tính cần thiết.

Có thể truyền nhiều tham số trong cùng một options object nếu model/provider hỗ trợ:

```java
OpenAiChatOptions options = OpenAiChatOptions.builder()
    .temperature(0.3)
    .maxTokens(500)
    .build();

String summary = chatClient.prompt()
    .options(options)
    .user("Tóm tắt nội dung sau trong các ý chính: " + documentText)
    .call()
    .content();
```

Tên thuộc tính như `maxTokens` và giới hạn tương ứng có thể thay đổi theo model hoặc phiên bản API. Kiểm tra tài liệu của adapter đang dùng; một số model có thể dùng tham số giới hạn đầu ra khác hoặc không hỗ trợ một tùy chọn nhất định.

## Chọn cấu hình theo loại tác vụ

Thay vì nhận mọi tham số từ client, hãy để API nhận một lựa chọn nghiệp vụ có giới hạn, sau đó service ánh xạ lựa chọn đó thành options phù hợp.

Ví dụ định nghĩa các kiểu câu trả lời:

```java
public enum AnswerStyle {
    PRECISE,
    CREATIVE
}
```

DTO request:

```java
public record AskRequest(
    @NotBlank
    @Size(max = 4000)
    String question,
    AnswerStyle style
) {}
```

Service ánh xạ kiểu câu trả lời sang cấu hình:

```java
@Service
public class AiChatService {

    private final ChatClient chatClient;

    public AiChatService(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    public String ask(String question, AnswerStyle style) {
        OpenAiChatOptions options = optionsFor(style);

        return chatClient.prompt()
            .options(options)
            .user(question)
            .call()
            .content();
    }

    private OpenAiChatOptions optionsFor(AnswerStyle style) {
        AnswerStyle selected = style == null ? AnswerStyle.PRECISE : style;

        return switch (selected) {
            case PRECISE -> OpenAiChatOptions.builder()
                .temperature(0.1)
                .build();
            case CREATIVE -> OpenAiChatOptions.builder()
                .temperature(0.8)
                .build();
        };
    }
}
```

Các con số chỉ mang tính minh họa. Temperature thấp thường làm giảm mức biến thiên do sampling ở nhiều model; temperature cao có thể tạo kết quả đa dạng hơn. Cách diễn giải và khoảng giá trị hợp lệ phụ thuộc model. Temperature thấp không bảo đảm kết quả giống hệt giữa các lần gọi.

Controller có thể nhận `AskRequest` rồi chuyển `question` và `style` cho service. Nếu `style` không hợp lệ, validation hoặc quá trình parse enum sẽ từ chối request trước khi gọi mô hình. Ứng dụng nên xác định giá trị mặc định nghiệp vụ khi client không gửi style.

## Cấu hình riêng model theo request

Một số tác vụ có thể cần model khác nhau, ví dụ model nhanh cho phân loại và model có năng lực cao hơn cho phân tích dài. Có thể chọn model qua options nếu provider và adapter hỗ trợ.

```java
private OpenAiChatOptions optionsFor(TaskType taskType) {
    return switch (taskType) {
        case CLASSIFY -> OpenAiChatOptions.builder()
            .model("<model-id-cho-phan-loai>")
            .temperature(0.0)
            .build();
        case ANALYZE -> OpenAiChatOptions.builder()
            .model("<model-id-cho-phan-tich>")
            .temperature(0.2)
            .build();
    };
}
```

Các model ID trong ví dụ là chỗ giữ chỗ. Trong ứng dụng thật, lưu model ID trong cấu hình môi trường hoặc `@ConfigurationProperties`, sau đó ánh xạ từ loại tác vụ sang một danh sách model được quản trị. Không để client gửi tùy ý model ID rồi chuyển thẳng vào provider.

Việc chọn model theo request cần cân nhắc:

- Model có hỗ trợ tác vụ, ngôn ngữ và modality cần thiết không?
- Provider có cho phép tài khoản sử dụng model đó không?
- Giới hạn context, token đầu ra, tốc độ và chi phí có phù hợp không?
- Dữ liệu request có được phép gửi đến endpoint và khu vực xử lý của model đó không?
- Các tùy chọn cần thiết có cùng ý nghĩa trên những model được chọn không?

Không phải mọi provider đều hỗ trợ thay model bằng options trong từng request. Nếu adapter không hỗ trợ, có thể tạo bean/client riêng cho mỗi model rồi chọn bean bằng logic phía server.

## Phân biệt system prompt mặc định và model options

Hai khái niệm này thường bị nhầm lẫn:

| Thành phần | Tác động | Ví dụ |
|---|---|---|
| `defaultSystem(...)` | Thêm chỉ dẫn vào nội dung prompt gửi cho model. | “Trả lời bằng tiếng Việt và giải thích cho người mới học.” |
| `defaultOptions(...)` | Đặt tham số sinh nội dung mà model/provider hỗ trợ. | `temperature(0.2)`, chọn model hoặc giới hạn đầu ra. |
| `.system(...)` ở cấp request | Bổ sung chỉ dẫn phù hợp với tác vụ cụ thể. | “Chỉ phân loại yêu cầu thành một trong ba nhóm.” |
| `.options(...)` ở cấp request | Truyền tham số riêng cho lần gọi hiện tại. | Temperature hoặc model khác trong danh sách cho phép. |

System prompt là chỉ dẫn bằng ngôn ngữ tự nhiên. Nó không thể thay thế validation, authorization, quota hay kiểm soát truy cập dữ liệu. Model options là tham số kỹ thuật; chúng cũng không thể bảo đảm model luôn làm đúng yêu cầu nghiệp vụ.

Khi kết hợp system message mặc định và system message riêng của request, hãy thiết kế nội dung sao cho không mâu thuẫn. Đừng dựa vào thứ tự message để bảo vệ bí mật hoặc cưỡng chế quyền truy cập.

## Dùng cấu hình có kiểu với `@ConfigurationProperties`

Khi có nhiều use case, không nên rải model ID và tham số khắp service. Có thể gom các giá trị do ứng dụng quản lý vào một lớp cấu hình riêng.

Ví dụ cấu hình:

```yaml
app:
  ai:
    models:
      classify: ${AI_CLASSIFY_MODEL}
      analyze: ${AI_ANALYZE_MODEL}
    defaults:
      precise-temperature: 0.1
      creative-temperature: 0.8
```

Một record cấu hình:

```java
@ConfigurationProperties(prefix = "app.ai")
public record AiProperties(
    Models models,
    Defaults defaults
) {
    public record Models(String classify, String analyze) {}
    public record Defaults(Double preciseTemperature, Double creativeTemperature) {}
}
```

Đăng ký cấu hình bằng `@ConfigurationPropertiesScan` trên lớp ứng dụng hoặc `@EnableConfigurationProperties(AiProperties.class)` trong một configuration class.

Sau đó service có thể dùng `AiProperties` để ánh xạ loại tác vụ sang model ID và temperature. Nên xác thực giá trị cấu hình khi khởi động, chẳng hạn không chấp nhận temperature ngoài khoảng model cho phép hoặc model ID rỗng. Với dữ liệu cấu hình quan trọng, fail fast khi ứng dụng khởi động giúp phát hiện lỗi sớm.

Các giá trị `app.ai.*` là cấu hình do ứng dụng định nghĩa, không phải property chuẩn của Spring AI. Điều này giúp tách chính sách nội bộ khỏi namespace cấu hình của provider.

## Cấu hình theo môi trường

Có thể dùng profile để thay đổi giá trị nền cho môi trường phát triển, kiểm thử và production:

```yaml
# application.yml
spring:
  application:
    name: spring-ai-core

app:
  ai:
    defaults:
      precise-temperature: 0.1
      creative-temperature: 0.7
```

```yaml
# application-dev.yml
app:
  ai:
    models:
      classify: ${DEV_CLASSIFY_MODEL}
      analyze: ${DEV_ANALYZE_MODEL}
```

```yaml
# application-prod.yml
app:
  ai:
    models:
      classify: ${PROD_CLASSIFY_MODEL}
      analyze: ${PROD_ANALYZE_MODEL}
```

Kích hoạt profile qua `SPRING_PROFILES_ACTIVE` hoặc cấu hình triển khai. Mỗi môi trường có thể dùng model khác nhau, nhưng phải chạy lại đánh giá chất lượng và kiểm tra quyền sử dụng trước khi chuyển đổi. Profile không phải nơi lưu secret; API key vẫn cần được cấp qua secret manager hoặc biến môi trường bảo mật.

## Những điều cần kiểm soát khi cấu hình theo request

Cho phép điều chỉnh tham số theo request tạo ra tính linh hoạt, nhưng cũng mở ra rủi ro về chi phí và hành vi.

**Không nhận trực tiếp mọi tham số kỹ thuật từ client.** Một client có thể gửi temperature quá cao, yêu cầu giới hạn token lớn hoặc chọn model đắt tiền. Hãy cung cấp các lựa chọn nghiệp vụ hữu hạn như `PRECISE` và `CREATIVE`, sau đó ánh xạ ở server.

**Không cho phép vượt quyền bằng model ID.** Người dùng thuộc gói cơ bản có thể chỉ được dùng model nhanh; người dùng nội bộ hoặc tác vụ quản trị có thể có danh sách model khác. Kiểm tra quyền ở server trước khi chọn model.

**Giới hạn chi phí và tài nguyên.** Đặt trần token đầu ra, giới hạn độ dài prompt, timeout, số request đồng thời và quota theo người dùng/tenant. Theo dõi usage thực tế để điều chỉnh các mức mặc định.

**Giữ bí mật và dữ liệu đúng phạm vi.** Không đưa API key vào prompt hoặc options được gửi từ client. Chỉ gửi dữ liệu cần thiết đến provider; không dùng cùng một cấu hình endpoint nếu chính sách dữ liệu giữa các tenant khác nhau.

**Không chia sẻ trạng thái request.** Có thể tái sử dụng `ChatClient` đã cấu hình như một bean. Mỗi request nên tạo prompt/options riêng. Không lưu giá trị người dùng vào một builder dùng chung hoặc thay đổi biến cấu hình toàn cục trong lúc xử lý request đồng thời.

**Đừng xem temperature là công tắc độ chính xác.** Temperature điều chỉnh cách lấy mẫu ở model hỗ trợ tham số đó; nó không thay thế dữ liệu tốt, prompt rõ ràng, structured output, validation hay evaluation. Một temperature bằng 0 cũng không đảm bảo tính tất định tuyệt đối qua các phiên bản model hoặc môi trường provider.

## Kiểm thử giá trị mặc định và ghi đè

Kiểm thử nên xác minh cấu hình được chọn cho đúng loại tác vụ, đồng thời tránh phụ thuộc vào nội dung sinh ngẫu nhiên.

Một số trường hợp cần kiểm tra:

1. Request không chỉ định style sử dụng mặc định nghiệp vụ đã định.
2. Request `PRECISE` được ánh xạ sang temperature và model dự kiến.
3. Request `CREATIVE` chỉ thay đổi những tham số được cho phép.
4. Request có style hoặc model không hợp lệ bị từ chối trước khi gọi provider.
5. Cấu hình thiếu model ID hoặc chứa giá trị ngoài phạm vi được phát hiện khi khởi động.
6. Cấu hình của profile dev không vô tình được dùng trong production.
7. Khi provider không hỗ trợ một option, ứng dụng xử lý lỗi hoặc loại bỏ tính năng đó theo chính sách rõ ràng.

Có thể mock `ChatClient` hoặc tách một factory tạo options để unit test xác minh mapping. Với integration test, dùng đúng provider và model trong môi trường thử nghiệm để xác minh tùy chọn thực sự được adapter gửi đi. Không cần so sánh nguyên văn câu trả lời để kiểm tra temperature; hãy kiểm tra cấu hình request và đánh giá chất lượng trên một bộ tình huống nhiều lần.

## Ghi nhớ

- Cấu hình provider/model xác định giá trị nền của kết nối; `ChatClient.Builder` đặt mặc định cho client; `.options(...)` truyền tùy chọn riêng cho request.
- `defaultSystem` là chỉ dẫn trong prompt, còn `defaultOptions` và `.options(...)` là tham số model/provider.
- Tùy chọn cụ thể và quy tắc merge phụ thuộc phiên bản Spring AI, adapter và model; kiểm thử khi cùng một thuộc tính được cấu hình ở nhiều lớp.
- Ánh xạ lựa chọn nghiệp vụ sang options ở server; không cho client tùy ý chọn model hoặc tham số gây tăng chi phí.
- Dùng profile và `@ConfigurationProperties` để quản lý cấu hình theo môi trường, đồng thời giữ API key trong secret manager hoặc biến môi trường.
- Temperature ảnh hưởng cách sinh nội dung nhưng không bảo đảm tính chính xác hoặc kết quả giống hệt; cần kiểm thử và đánh giá trên tác vụ thật.
