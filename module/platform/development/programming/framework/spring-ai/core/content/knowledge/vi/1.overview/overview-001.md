# Spring AI là gì và giải quyết vấn đề nào trong ứng dụng Java

## Mục tiêu bài học

Sau bài học này, bạn có thể:

- Giải thích vai trò của Spring AI trong một ứng dụng Java dùng Spring Boot.
- Nhận biết mối quan hệ giữa `ChatModel`, `ChatClient`, `Prompt` và `ChatResponse`.
- Mô tả cách gửi yêu cầu đến mô hình, dùng prompt template, nhận kết quả dạng streaming và chuyển đầu ra thành cấu trúc dữ liệu Java.
- Nhận biết các yếu tố cần cân nhắc khi chọn nhà cung cấp mô hình, xử lý lỗi, bảo vệ dữ liệu và kiểm thử kết quả AI.

## Bài toán: đưa mô hình AI vào ứng dụng Java

Một ứng dụng Spring Boot có thể cần nhiều khả năng dựa trên mô hình AI: trả lời câu hỏi của khách hàng, tóm tắt nội dung, phân loại yêu cầu hỗ trợ, trích xuất thông tin từ tài liệu hoặc phân tích hình ảnh. Ứng dụng thường phải gửi dữ liệu đến một dịch vụ mô hình, nhận phản hồi rồi kết hợp phản hồi đó với nghiệp vụ hiện có.

Nếu tự tích hợp từng nhà cung cấp, mã nguồn nghiệp vụ sẽ phải biết chi tiết về endpoint HTTP, cách xác thực, định dạng request và response, tham số riêng của từng mô hình, cũng như cách xử lý lỗi. Khi đổi nhà cung cấp hoặc mô hình, nhiều phần của ứng dụng có thể phải thay đổi. Các phần như quản lý prompt, streaming, chuyển JSON thành đối tượng Java và thu thập thông tin sử dụng cũng dễ bị triển khai rời rạc.

Spring AI cung cấp một lớp tích hợp theo phong cách Spring để ứng dụng Java làm việc với các mô hình AI thông qua những API nhất quán. Thay vì để nghiệp vụ phụ thuộc trực tiếp vào giao thức của một nhà cung cấp, ứng dụng có thể sử dụng các abstraction của Spring AI, cấu hình provider phù hợp và tập trung vào dữ liệu đầu vào, quy tắc nghiệp vụ cùng cách sử dụng kết quả.

Spring AI là framework tích hợp, không phải một mô hình AI và cũng không tự huấn luyện mô hình. Việc sinh câu trả lời vẫn được thực hiện bởi mô hình do nhà cung cấp hoặc hệ thống triển khai cung cấp. Spring AI giúp ứng dụng kết nối và sử dụng mô hình đó trong hệ sinh thái Spring.

## Spring AI giải quyết những vấn đề nào?

Spring AI hỗ trợ một số nhu cầu thường gặp khi xây dựng tính năng AI:

1. **Chuẩn hóa cách gọi mô hình:** ứng dụng làm việc với abstraction như `ChatModel`, thay vì tự viết HTTP client riêng cho từng API.
2. **Tổ chức hội thoại và chỉ dẫn:** `Prompt` biểu diễn nội dung gửi đến mô hình; các message có thể mang vai trò hệ thống, người dùng hoặc trợ lý.
3. **Đơn giản hóa mã nghiệp vụ:** `ChatClient` cung cấp API fluent để tạo yêu cầu, gọi mô hình và lấy nội dung phản hồi.
4. **Quản lý prompt có tham số:** prompt template giúp tái sử dụng chỉ dẫn và chèn dữ liệu đầu vào có kiểm soát.
5. **Hỗ trợ nhiều kiểu phản hồi:** có thể nhận nội dung đồng bộ, streaming hoặc chuyển kết quả sang cấu trúc dữ liệu Java.
6. **Kết nối nhiều loại mô hình:** abstraction chung giúp ứng dụng tích hợp các provider khác nhau, trong phạm vi tính năng mà từng provider hỗ trợ.
7. **Đưa tính năng AI vào quy trình phát triển Spring:** cấu hình, dependency injection, kiểm thử và quản lý cấu hình có thể phối hợp với cách tổ chức ứng dụng Spring Boot hiện có.

Spring AI không làm cho mọi mô hình trở nên tương đương. Mỗi provider vẫn có giới hạn, tính năng, chi phí, độ trễ và cách diễn giải tham số riêng. Abstraction giúp giảm phụ thuộc vào giao thức, còn việc chọn mô hình và xác minh hành vi vẫn là trách nhiệm của đội phát triển.

## Vị trí của Spring AI trong kiến trúc ứng dụng

Một luồng xử lý cơ bản thường diễn ra như sau:

```mermaid
flowchart LR
    A[Client hoặc người dùng] --> B[REST Controller]
    B --> C[Service nghiệp vụ]
    C --> D[ChatClient hoặc ChatModel]
    D --> E[Spring AI provider adapter]
    E --> F[Nhà cung cấp mô hình AI]
    F --> E --> D
    D --> C --> B --> A
```

Controller tiếp nhận yêu cầu và kiểm tra dữ liệu ở mức API. Service áp dụng quy tắc nghiệp vụ, chuẩn bị ngữ cảnh cần thiết và gọi Spring AI. Adapter của provider chuyển yêu cầu sang giao thức tương ứng, gửi đến mô hình rồi chuyển phản hồi về dạng mà ứng dụng có thể xử lý.

Nên giữ lời gọi mô hình trong một service hoặc một thành phần chuyên trách. Cách tổ chức này giúp controller không phải biết chi tiết provider, đồng thời tạo một điểm tập trung để áp dụng timeout, giới hạn đầu vào, logging an toàn, kiểm tra kết quả và xử lý lỗi.

## Bốn abstraction nền tảng

| Thành phần | Vai trò | Khi nào cần quan tâm |
|---|---|---|
| `ChatModel` | API cấp thấp để gửi một `Prompt` đến mô hình hội thoại và nhận `ChatResponse`. | Khi cần làm việc trực tiếp với prompt, response hoặc API của model. |
| `ChatClient` | API fluent cấp cao được xây dựng trên `ChatModel`, giúp tạo lời gọi dễ đọc và tích hợp vào service. | Khi viết mã nghiệp vụ gọi mô hình thường xuyên. |
| `Prompt` | Đại diện cho đầu vào gửi đến mô hình, thường gồm một hoặc nhiều message và tùy chọn gọi model. | Khi cần kiểm soát vai trò, nội dung hội thoại hoặc tham số yêu cầu. |
| `ChatResponse` | Đại diện cho phản hồi từ mô hình, có nội dung sinh ra và metadata nếu provider cung cấp. | Khi cần đọc kết quả, thông tin sử dụng hoặc trạng thái hoàn tất. |

### `ChatModel`: cổng gọi mô hình

`ChatModel` định nghĩa cách ứng dụng gửi một prompt đến mô hình chat. Spring AI cung cấp implementation tương ứng với các provider được hỗ trợ. Mã gọi `ChatModel` có thể giữ cách sử dụng tương đối ổn định khi provider thay đổi, miễn là tính năng cần dùng có abstraction tương ứng.

Ví dụ gọi trực tiếp:

```java
Prompt prompt = new Prompt(
    new UserMessage("Hãy giải thích dependency injection trong Spring.")
);

ChatResponse response = chatModel.call(prompt);
String answer = response.getResult().getOutput().getText();
```

Đây là cách tiếp cận trực tiếp và hữu ích khi cần làm việc với `Prompt` hoặc `ChatResponse`. Trong service thông thường, `ChatClient` thường giúp mã dễ đọc hơn.

### `ChatClient`: API thuận tiện cho nghiệp vụ

`ChatClient` cung cấp cách ghép system message, user message, tham số, tùy chọn và thao tác nhận kết quả theo kiểu fluent. Có thể tạo bean từ `ChatModel` để tái sử dụng trong các service.

```java
@Configuration
class AiConfiguration {

    @Bean
    ChatClient chatClient(ChatModel chatModel) {
        return ChatClient.builder(chatModel).build();
    }
}
```

Một service có thể sử dụng bean đó như sau:

```java
@Service
class SpringAiExplanationService {

    private final ChatClient chatClient;

    SpringAiExplanationService(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    String explain(String question) {
        return chatClient.prompt()
            .system("Bạn là trợ lý kỹ thuật Java. Trả lời bằng tiếng Việt, rõ ràng và có ví dụ.")
            .user(question)
            .call()
            .content();
    }
}
```

`call()` thực hiện lời gọi đồng bộ. `content()` lấy nội dung văn bản thuận tiện cho trường hợp chỉ cần câu trả lời. Nếu cần metadata hoặc nhiều thông tin hơn về kết quả, hãy giữ và xử lý đối tượng response thay vì chỉ lấy chuỗi.

### `Prompt`: đầu vào có cấu trúc

Một prompt không chỉ là một chuỗi văn bản. Nó có thể chứa nhiều message với vai trò khác nhau:

- **System message:** đặt vai trò, mục tiêu và giới hạn hành vi mong muốn của mô hình.
- **User message:** chứa câu hỏi hoặc dữ liệu người dùng cung cấp.
- **Assistant message:** biểu diễn nội dung trước đó do trợ lý tạo ra trong một hội thoại nhiều lượt.

Việc tách vai trò giúp tổ chức ngữ cảnh rõ ràng. Tuy nhiên, system message không phải cơ chế phân quyền hay ranh giới bảo mật. Ứng dụng vẫn phải kiểm tra quyền truy cập và xác thực dữ liệu ở phía server.

### `ChatResponse`: đầu ra và metadata

`ChatResponse` chứa các kết quả sinh ra (generations) và metadata do provider trả về nếu có. Một generation thường chứa message do assistant tạo. Metadata có thể cung cấp thông tin như model, mức sử dụng token hoặc lý do kết thúc, tùy implementation và provider.

Không nên giả định mọi provider đều trả về đầy đủ cùng một metadata. Khi cần đo chi phí hoặc đặt giới hạn sử dụng, hãy kiểm tra dữ liệu thực tế từ provider đang triển khai và xử lý trường hợp metadata vắng mặt.

## Bắt đầu tích hợp trong Spring Boot

Thêm dependency của Spring AI BOM và starter tương ứng với provider. Ví dụ dưới đây minh họa cấu trúc Maven khi sử dụng một provider OpenAI; phiên bản BOM phải tương thích với phiên bản Spring Boot và Spring AI của dự án.

```xml
<properties>
    <spring-ai.version><!-- phiên bản Spring AI tương thích --></spring-ai.version>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.ai</groupId>
            <artifactId>spring-ai-bom</artifactId>
            <version>${spring-ai.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-model-openai</artifactId>
    </dependency>
</dependencies>
```

Tên starter và cấu trúc cấu hình có thể thay đổi giữa các dòng phiên bản. Hãy dùng tài liệu của đúng release đang chọn và giữ các dependency Spring AI trong cùng một BOM để tránh lệch phiên bản.

Không ghi API key trực tiếp vào source code hoặc file cấu hình được commit. Ví dụ cấu hình có thể tham chiếu biến môi trường:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL}
          temperature: 0.2
```

Tên property phụ thuộc starter/provider và phiên bản Spring AI. Biến `OPENAI_API_KEY` cần được cấp qua môi trường triển khai hoặc secret manager. Model được chọn cũng cần được provider của tài khoản hiện tại hỗ trợ.

Sau khi starter được cấu hình, Spring Boot có thể tạo `ChatModel` tương ứng. Ứng dụng tiêm bean đó vào cấu hình `ChatClient` như ví dụ ở trên. Nếu có nhiều `ChatModel`, cần chỉ rõ bean bằng `@Qualifier` hoặc cấu hình bean riêng để tránh phụ thuộc vào lựa chọn ngầm.

## Prompt template và dữ liệu động

Trong ứng dụng thật, prompt thường kết hợp chỉ dẫn cố định với dữ liệu thay đổi theo yêu cầu. Nối chuỗi thủ công dễ gây khó đọc, khó kiểm thử và khó quản lý khi prompt dài. `PromptTemplate` cho phép khai báo biến rồi truyền giá trị khi tạo prompt.

```java
PromptTemplate template = new PromptTemplate("""
    Bạn là trợ lý hỗ trợ lập trình Java.
    Hãy giải thích chủ đề {topic} cho người đọc có trình độ {level}.
    Trả lời bằng tiếng Việt và đưa ra một ví dụ ngắn.
    """);

Prompt prompt = template.create(Map.of(
    "topic", "Spring dependency injection",
    "level", "mới bắt đầu"
));

ChatResponse response = chatModel.call(prompt);
String explanation = response.getResult().getOutput().getText();
```

Với `ChatClient`, có thể truyền tham số ngay trong user message:

```java
String answer = chatClient.prompt()
    .system("Bạn là trợ lý kỹ thuật. Không tự bịa thông tin nếu thiếu dữ liệu.")
    .user(user -> user
        .text("Giải thích {topic} bằng một ví dụ trong {language}.")
        .param("topic", "Spring AI ChatClient")
        .param("language", "Java"))
    .call()
    .content();
```

Giữ prompt template ở nơi có thể review và kiểm thử. Đặt tên biến dễ hiểu, kiểm tra dữ liệu đầu vào trước khi truyền vào prompt và tránh đưa bí mật hoặc dữ liệu cá nhân không cần thiết vào nội dung gửi cho provider. Dữ liệu được chèn vào template vẫn là dữ liệu không đáng tin cậy; không được xem nội dung đó như chỉ thị có quyền ghi đè quy tắc của ứng dụng.

## Streaming: nhận kết quả theo từng phần

Với lời gọi đồng bộ, người dùng thường phải chờ mô hình tạo xong toàn bộ câu trả lời. Streaming cho phép ứng dụng nhận các phần nội dung khi mô hình sinh chúng, nhờ đó giao diện có thể hiển thị tiến trình sớm hơn.

```java
Flux<String> answerParts = chatClient.prompt()
    .system("Trả lời ngắn gọn bằng tiếng Việt.")
    .user("Spring AI ChatModel có vai trò gì?")
    .stream()
    .content();
```

`Flux<String>` là kiểu reactive của Project Reactor. Có thể trả luồng này qua một endpoint hỗ trợ streaming hoặc chuyển tiếp đến một tầng giao tiếp phù hợp với ứng dụng. Khi thiết kế endpoint, cần tính đến client ngắt kết nối, hủy subscription, backpressure, timeout và giới hạn thời gian tạo phản hồi. Không nên gom toàn bộ các phần lại thành một chuỗi nếu mục tiêu của tính năng là hiển thị nội dung ngay khi có.

Streaming cũng không có nghĩa là từng phần nội dung đã hoàn chỉnh hoặc an toàn để sử dụng. Nếu ứng dụng hiển thị HTML, thực thi lệnh hoặc cập nhật dữ liệu dựa trên phản hồi, cần kiểm tra và xử lý nội dung theo quy tắc nghiệp vụ trước khi thực hiện hành động.

## Structured output: chuyển kết quả thành dữ liệu Java

Nhiều nghiệp vụ cần dữ liệu có trường rõ ràng thay vì một đoạn văn tự do. Ví dụ, hệ thống hỗ trợ khách hàng có thể cần nhóm yêu cầu, mức độ ưu tiên và danh sách hành động tiếp theo. Spring AI hỗ trợ chuyển đầu ra của mô hình sang kiểu Java bằng các converter và API entity của `ChatClient`.

```java
public record TicketSummary(
    String category,
    String urgency,
    String summary,
    List<String> suggestedActions
) {}
```

```java
TicketSummary summary = chatClient.prompt()
    .system("Phân tích yêu cầu hỗ trợ. Chỉ đưa ra giá trị phù hợp với các trường được yêu cầu.")
    .user("Phân loại yêu cầu sau: Khách hàng không thể đăng nhập sau khi đổi mật khẩu.")
    .call()
    .entity(TicketSummary.class);
```

Khả năng structured output phụ thuộc vào converter, model và provider. Một số trường hợp Spring AI cung cấp hướng dẫn định dạng cho mô hình rồi chuyển nội dung trả về thành kiểu Java. Đây không phải bảo đảm rằng mô hình luôn tạo dữ liệu hợp lệ.

Sau khi chuyển đổi, ứng dụng vẫn cần:

- Kiểm tra trường bắt buộc, độ dài, kiểu dữ liệu và giá trị trong tập cho phép.
- Xử lý trường hợp thiếu trường, sai định dạng hoặc không chuyển đổi được.
- Áp dụng validation nghiệp vụ, chẳng hạn chỉ chấp nhận `urgency` thuộc `LOW`, `MEDIUM` hoặc `HIGH`.
- Không dùng kết quả mô hình làm căn cứ duy nhất cho hành động nhạy cảm như hoàn tiền, khóa tài khoản hoặc cấp quyền.

Hãy xem dữ liệu do mô hình tạo ra như dữ liệu đầu vào từ một hệ thống bên ngoài: cần parse, validate và authorize trước khi sử dụng.

## Đa phương thức: làm việc với văn bản và hình ảnh

Một số mô hình nhận được nhiều loại dữ liệu trong cùng yêu cầu, chẳng hạn văn bản kèm hình ảnh. Spring AI biểu diễn nội dung media thông qua message và `Media`. Ví dụ sau gửi một hình ảnh từ classpath để yêu cầu mô hình trích xuất thông tin hóa đơn:

```java
Resource image = new ClassPathResource("images/receipt.png");
Media media = new Media(MimeTypeUtils.IMAGE_PNG, image);

UserMessage userMessage = new UserMessage(
    "Hãy đọc ngày lập hóa đơn và tổng tiền hiển thị trong ảnh.",
    List.of(media)
);

ChatResponse response = chatModel.call(new Prompt(userMessage));
String result = response.getResult().getOutput().getText();
```

Các import chính trong ví dụ thuộc Spring AI và Spring Framework: `Media`, `UserMessage`, `Prompt`, `Resource`, `ClassPathResource` và `MimeTypeUtils`.

Không phải model nào cũng hỗ trợ cùng loại media hoặc cùng giới hạn kích thước. Trước khi triển khai, cần kiểm tra modality mà model hỗ trợ, MIME type, giới hạn payload, độ phân giải, chi phí và chính sách lưu trữ dữ liệu của provider. Với tệp do người dùng tải lên, ứng dụng cần kiểm tra loại tệp và kích thước, giới hạn dung lượng, đồng thời tránh tin vào phần mở rộng tệp do client cung cấp.

## Chọn provider và model

Spring AI có thể kết nối các provider đám mây hoặc mô hình được triển khai trong hạ tầng riêng, tùy danh sách tích hợp của phiên bản đang sử dụng. Khi lựa chọn, cần đánh giá theo yêu cầu thực tế của tính năng:

| Tiêu chí | Câu hỏi cần trả lời |
|---|---|
| Chất lượng | Mô hình có đáp ứng ngôn ngữ, lĩnh vực và độ chính xác mong muốn không? |
| Tính năng | Có hỗ trợ streaming, structured output, hình ảnh hoặc tool calling cần thiết không? |
| Ngữ cảnh | Giới hạn context window có đủ cho prompt và dữ liệu nghiệp vụ không? |
| Độ trễ và độ sẵn sàng | Thời gian phản hồi, giới hạn tốc độ và khả năng phục hồi có phù hợp không? |
| Chi phí | Giá đầu vào, đầu ra, media và mức sử dụng dự kiến là bao nhiêu? |
| Quyền riêng tư | Dữ liệu được xử lý ở đâu, lưu trong bao lâu và có được dùng để cải thiện dịch vụ không? |
| Vận hành | Có thể theo dõi usage, quản lý quota, thay model và xử lý sự cố không? |

Abstraction `ChatModel` giúp giảm thay đổi ở tầng gọi mô hình, nhưng không loại bỏ khác biệt về hành vi. Cùng một prompt có thể tạo kết quả khác nhau giữa hai model. Các tùy chọn như temperature, giới hạn token, format đầu ra và hỗ trợ media cũng có thể khác nhau.

Nếu ứng dụng có nhiều provider, hãy cấu hình từng bean có tên rõ ràng và inject đúng bean vào service cần dùng. Có thể xây dựng cơ chế fallback, nhưng chỉ nên chuyển provider khi chính sách dữ liệu, vùng xử lý, chi phí và khả năng tương thích cho phép. Fallback cũng cần giới hạn số lần thử để tránh nhân đôi chi phí hoặc kéo dài thời gian chờ.

## Xử lý lỗi và giới hạn tài nguyên

Lời gọi mô hình là lời gọi đến một dịch vụ bên ngoài, vì vậy có thể gặp lỗi mạng, timeout, xác thực, hết quota, rate limit, model không khả dụng hoặc phản hồi không đúng định dạng. Ứng dụng cần chuyển những lỗi đó thành hành vi có thể dự đoán đối với người dùng.

Một cách tổ chức là bọc lời gọi trong service, ghi nhận lỗi kỹ thuật ở mức phù hợp và ném một exception thuộc miền ứng dụng. Tầng API có thể dùng `@ControllerAdvice` để chuyển exception đó thành HTTP status và thông báo an toàn.

```java
@Service
class AiSummaryService {

    private final ChatClient chatClient;

    AiSummaryService(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    String summarize(String text) {
        try {
            return chatClient.prompt()
                .system("Tóm tắt nội dung bằng tiếng Việt, giữ lại các ý chính.")
                .user(text)
                .call()
                .content();
        } catch (RuntimeException ex) {
            // Ghi log đã loại bỏ dữ liệu nhạy cảm và chuyển thành lỗi nghiệp vụ.
            throw new AiProviderUnavailableException("Không thể tạo bản tóm tắt lúc này", ex);
        }
    }
}
```

Đoạn mã minh họa cách đặt ranh giới xử lý lỗi; exception cụ thể và chiến lược phân loại cần được điều chỉnh theo provider, phiên bản và quy ước của ứng dụng. Không trả nguyên văn lỗi từ provider, request header hoặc thông tin xác thực về cho client.

Một số nguyên tắc vận hành:

- Đặt timeout cho kết nối và toàn bộ thao tác; timeout phải phù hợp với trải nghiệm người dùng.
- Chỉ retry lỗi tạm thời như một số lỗi mạng hoặc rate limit. Dùng backoff có giới hạn và jitter; không retry lỗi xác thực hoặc dữ liệu đầu vào sai.
- Giới hạn kích thước prompt, số token đầu ra, số yêu cầu đồng thời và quota theo người dùng hoặc tenant.
- Phân biệt lỗi provider, lỗi chuyển đổi dữ liệu và lỗi nghiệp vụ để chọn cách xử lý phù hợp.
- Với streaming, xử lý việc client ngắt kết nối và hủy công việc đang chạy khi có thể.
- Cân nhắc circuit breaker hoặc fallback khi có bằng chứng về nhu cầu vận hành, đồng thời tránh tạo vòng retry giữa nhiều tầng.

## Bảo mật và quyền riêng tư

Tích hợp AI tạo thêm một luồng dữ liệu ra khỏi ứng dụng. Dữ liệu gửi đến provider có thể chứa nội dung người dùng, thông tin nội bộ hoặc dữ liệu cá nhân. Vì vậy, bảo mật cần được thiết kế cùng tính năng.

**Bảo vệ thông tin xác thực:** lấy API key từ biến môi trường hoặc secret manager; giới hạn quyền của key, luân chuyển khi cần và không đưa key vào repository, log hoặc phản hồi API.

**Giảm dữ liệu gửi đi:** chỉ gửi phần ngữ cảnh cần thiết cho tác vụ. Loại bỏ hoặc che thông tin định danh và bí mật nếu mô hình không cần chúng. Xác minh chính sách lưu trữ, vị trí xử lý và điều khoản sử dụng dữ liệu của provider trước khi chọn dịch vụ.

**Xem prompt và kết quả là dữ liệu không đáng tin cậy:** người dùng có thể đưa chỉ thị nhằm làm mô hình bỏ qua yêu cầu ban đầu hoặc tiết lộ dữ liệu trong ngữ cảnh. Phân tách chỉ dẫn với dữ liệu, giới hạn nguồn ngữ cảnh, kiểm tra kết quả và không dựa vào prompt để thực thi phân quyền. Nếu có tool hoặc thao tác thay đổi dữ liệu, server phải tự xác minh danh tính, quyền và tham số trước khi thực hiện.

**Kiểm tra đầu ra:** không đưa trực tiếp nội dung mô hình vào SQL, shell, HTML hoặc lệnh nghiệp vụ. Escape khi hiển thị, validate cấu trúc, giới hạn độ dài và yêu cầu xác nhận của người dùng đối với hành động có tác động lớn.

**Ghi log có chọn lọc:** có thể ghi request ID, provider, model, thời gian xử lý, số token và loại lỗi để quan sát vận hành. Tránh ghi toàn bộ prompt, response, API key hoặc dữ liệu cá nhân nếu không có lý do và chính sách lưu giữ rõ ràng.

## Kiểm thử và tính không tất định của mô hình

Kết quả mô hình AI có tính không tất định. Cùng một prompt có thể cho câu trả lời khác nhau do sampling, phiên bản model, thay đổi phía provider, thứ tự ngữ cảnh hoặc khác biệt nhỏ trong dữ liệu đầu vào. Đặt `temperature` thấp có thể giảm biến thiên ở một số model nhưng không bảo đảm kết quả luôn giống hệt.

Do đó, kiểm thử ứng dụng Spring AI nên chia thành nhiều lớp:

1. **Unit test nghiệp vụ:** thay `ChatModel` hoặc thành phần gọi AI bằng mock/fake để kiểm tra cách service xây dựng prompt, xử lý kết quả và phản ứng với exception. Test này không cần gọi dịch vụ thật.
2. **Test prompt template:** kiểm tra các biến bắt buộc được truyền đầy đủ, dữ liệu được giới hạn và prompt chứa đúng ngữ cảnh cần thiết.
3. **Test chuyển đổi cấu trúc:** cung cấp đầu ra mẫu hợp lệ, thiếu trường hoặc sai kiểu để xác minh converter và validation.
4. **Integration test:** gọi provider thật trong môi trường riêng, có quota và dữ liệu thử nghiệm; không chạy ngầm trong mọi unit test.
5. **Đánh giá chất lượng (evaluation):** dùng bộ tình huống đại diện, tiêu chí chấm rõ ràng và kiểm tra định kỳ khi đổi prompt hoặc model.

Ví dụ, thay vì yêu cầu một câu trả lời phải giống chính xác từng ký tự, hãy kiểm tra các thuộc tính ổn định hơn:

- Kết quả có parse được thành kiểu dữ liệu mong muốn không?
- Các trường bắt buộc có mặt và nằm trong tập giá trị cho phép không?
- Câu trả lời có đề cập đủ những dữ kiện cần thiết trong bộ dữ liệu kiểm thử không?
- Kết quả có tránh tiết lộ dữ liệu ngoài phạm vi hoặc tạo ra hành động không được phép không?
- Khi provider timeout hoặc trả lỗi, service có đưa ra phản hồi phù hợp không?

Với tác vụ cần độ chính xác cao, nên lưu phiên bản prompt, model và cấu hình dùng trong mỗi lần đánh giá. Khi so sánh phiên bản, chạy cùng một bộ dữ liệu nhiều lần nếu đầu ra có biến thiên đáng kể. Không dùng một lần chạy thành công làm bằng chứng duy nhất cho chất lượng của tính năng.

## Quan sát hoạt động trong môi trường thật

Sau khi triển khai, cần theo dõi cả chất lượng nghiệp vụ và sức khỏe kỹ thuật. Những chỉ số hữu ích gồm số yêu cầu, tỷ lệ lỗi theo loại, độ trễ, số token đầu vào/đầu ra, tỷ lệ timeout, số lần retry và tỷ lệ kết quả không vượt qua validation. Nếu hệ thống dùng nhiều model, phân tách chỉ số theo provider và model để xác định nguồn gây tăng chi phí hoặc suy giảm chất lượng.

Nên gắn request ID xuyên suốt controller, service và lời gọi AI để điều tra sự cố mà không cần lưu nội dung nhạy cảm. Có thể bổ sung tracing và metric theo khả năng của phiên bản Spring AI, provider và hệ thống quan sát đang dùng. Đặt cảnh báo cho lỗi tăng đột biến, quota gần cạn hoặc độ trễ vượt ngưỡng nghiệp vụ.

## Khi nào nên dùng Spring AI?

Spring AI phù hợp khi ứng dụng Java/Spring Boot cần tích hợp mô hình chat hoặc các khả năng AI được provider hỗ trợ, đồng thời muốn giữ cách tổ chức theo bean, service và cấu hình của Spring. Nó đặc biệt hữu ích khi cần thử nghiệm provider, quản lý prompt, streaming hoặc chuyển kết quả mô hình thành dữ liệu ứng dụng.

Trước khi chọn Spring AI, hãy xác định rõ tác vụ, dữ liệu cần gửi, tiêu chí chất lượng, yêu cầu độ trễ, chi phí và giới hạn bảo mật. Sau đó chọn model/provider đáp ứng các tiêu chí đó, thử nghiệm trên dữ liệu đại diện và thiết kế validation cùng xử lý lỗi trước khi đưa tính năng vào quy trình nghiệp vụ.

## Ghi nhớ

- Spring AI là lớp tích hợp AI cho hệ sinh thái Spring; mô hình thực tế vẫn do provider hoặc hạ tầng triển khai cung cấp.
- `ChatModel` là abstraction gọi mô hình, `ChatClient` giúp xây dựng lời gọi fluent, `Prompt` biểu diễn đầu vào và `ChatResponse` chứa kết quả cùng metadata.
- Prompt template, streaming, structured output và multimodal giúp mở rộng cách ứng dụng tương tác với mô hình.
- Abstraction chung không xóa bỏ khác biệt giữa provider và model; cần đánh giá tính năng, chất lượng, chi phí, độ trễ và chính sách dữ liệu.
- Phải kiểm tra đầu vào và đầu ra, bảo vệ API key, giới hạn tài nguyên, xử lý lỗi và kiểm thử theo tiêu chí phù hợp với kết quả không tất định.
