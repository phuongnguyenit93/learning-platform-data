# Thiết lập defaultSystem, defaultUser và defaultOptions

`ChatClient` cho phép cấu hình các giá trị mặc định ngay khi xây dựng client. Ba thiết lập `defaultSystem`, `defaultUser` và `defaultOptions` giúp ứng dụng dùng lại chỉ dẫn chung, tác vụ mặc định và tham số sinh cho nhiều lần gọi. Nhờ vậy, code nghiệp vụ không phải lặp lại cùng một system message hoặc cùng một cấu hình model ở mọi request.

Trong Spring AI, các giá trị mặc định được thiết lập trên `ChatClient.Builder`, sau đó được đóng gói vào một `ChatClient`. Khi gọi client, ứng dụng có thể dùng các giá trị mặc định hoặc cung cấp nội dung và tùy chọn riêng cho request. Cần hiểu rõ ranh giới này để tránh đưa dữ liệu của request vào cấu hình dùng chung hoặc vô tình áp dụng sai model options.

Các ví dụ dưới đây theo API phổ biến của Spring AI 1.x. Tên package, chữ ký builder và tùy chọn cụ thể có thể thay đổi theo phiên bản Spring AI và provider.

## 1. Vì sao cần cấu hình mặc định?

Một ứng dụng thường có nhiều yêu cầu hội thoại nhưng vẫn dùng chung một số quy tắc:

- Trợ lý luôn đóng vai trò hỗ trợ kỹ thuật hoặc hỗ trợ khách hàng.
- Câu trả lời mặc định dùng tiếng Việt, giọng điệu rõ ràng và lịch sự.
- Model có temperature thấp để giảm biến động trong tác vụ phân loại.
- Model đầu ra có giới hạn token phù hợp với giao diện.

Nếu lặp lại những giá trị này trong từng lời gọi, code dễ bị không nhất quán. `ChatClient.Builder` cho phép định nghĩa một bộ mặc định và tạo client dùng lại trong ứng dụng.

| Thiết lập | Dùng để | Ví dụ |
|---|---|---|
| `defaultSystem(...)` | Chỉ dẫn hệ thống mặc định cho client | Vai trò, ngôn ngữ, quy tắc và giới hạn chung |
| `defaultUser(...)` | Nội dung user mặc định khi request không cung cấp user message riêng | Một tác vụ cố định cho client chuyên biệt |
| `defaultOptions(...)` | Tùy chọn model mặc định | Model ID, temperature, giới hạn token nếu provider hỗ trợ |

Các giá trị mặc định phù hợp với hành vi ổn định của một use case. Dữ liệu thay đổi theo người dùng, đơn hàng hoặc request vẫn cần được truyền trong từng lời gọi.

## 2. Thiết lập defaultSystem

System message mô tả vai trò, mục tiêu và các quy tắc chung mà mô hình cần tuân theo. Có thể thiết lập nó khi xây dựng `ChatClient`:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AiClientConfiguration {

    @Bean
    ChatClient supportChatClient(ChatClient.Builder builder) {
        return builder
            .defaultSystem("""
                Bạn là trợ lý hỗ trợ khách hàng của cửa hàng.
                Trả lời bằng tiếng Việt, rõ ràng và lịch sự.
                Chỉ sử dụng dữ liệu được cung cấp hoặc kết quả công cụ.
                Nếu thiếu căn cứ, hãy nêu rõ thông tin còn thiếu.
                Không tự tạo chính sách, thời hạn hoặc cam kết.
                """)
            .build();
    }
}
```

Sau khi client được tạo, những request không khai báo system message riêng sẽ dùng chỉ dẫn mặc định:

```java
String answer = supportChatClient.prompt()
    .user("Tôi muốn biết điều kiện đổi trả sản phẩm.")
    .call()
    .content();
```

`defaultSystem` là nơi phù hợp để đặt quy tắc ổn định của client. Không nên đưa dữ liệu riêng của một khách hàng hoặc một request vào đây vì client thường được dùng chung giữa nhiều request đồng thời. Khi cần dữ liệu thay đổi, hãy truyền nó qua user message hoặc ngữ cảnh được chuẩn bị riêng cho lần gọi.

Nếu một request có system message riêng, nội dung được khai báo cho request sẽ được dùng theo cơ chế của API phiên bản đó thay cho giá trị mặc định tương ứng. Vì vậy, hãy tránh để code gọi tùy tiện ghi đè các quy tắc nền tảng về bảo mật hoặc quyền truy cập. Những quy tắc này vẫn phải được thực thi ở backend, không phụ thuộc riêng vào prompt.

## 3. Thiết lập defaultUser

`defaultUser(...)` xác định nội dung user mặc định khi request không cung cấp user message riêng. Nó hữu ích cho một `ChatClient` chuyên thực hiện một tác vụ cố định, chẳng hạn một client chuyên giải thích khái niệm hoặc tạo bản tóm tắt theo một yêu cầu chuẩn.

Ví dụ:

```java
@Bean
ChatClient glossaryChatClient(ChatClient.Builder builder) {
    return builder
        .defaultSystem("Bạn là trợ lý giải thích thuật ngữ công nghệ bằng tiếng Việt.")
        .defaultUser("Hãy giải thích khái niệm dependency injection trong Spring bằng một ví dụ ngắn.")
        .build();
}
```

Có thể gọi client mà không cần cung cấp user message trong request:

```java
String explanation = glossaryChatClient.prompt()
    .call()
    .content();
```

Nếu request truyền user message riêng, nội dung user mặc định không được dùng làm nội dung thay thế hoặc tự động nối vào message đó. Ví dụ:

```java
String explanation = glossaryChatClient.prompt()
    .user("Giải thích inversion of control trong Spring.")
    .call()
    .content();
```

Ở lời gọi thứ hai, user message của request là câu hỏi được gửi đi. `defaultUser` không phải system instruction; không dùng nó để lưu các quy tắc bảo mật hoặc chính sách bắt buộc của ứng dụng. Với client tương tác thông thường, request gần như luôn có câu hỏi riêng, do đó `defaultUser` thường không cần thiết. Nó phù hợp hơn với client chuyên biệt có một tác vụ mặc định rõ ràng.

## 4. Thiết lập defaultOptions

`defaultOptions(...)` nhận một đối tượng `ChatOptions` để cấu hình tham số sinh mặc định. Các thuộc tính phổ biến có thể gồm model, temperature và giới hạn token đầu ra, tùy abstraction và provider hỗ trợ.

Ví dụ dùng options chung:

```java
import org.springframework.ai.chat.prompt.ChatOptions;

@Bean
ChatClient conciseChatClient(ChatClient.Builder builder) {
    ChatOptions defaults = ChatOptions.builder()
        .temperature(0.2)
        .maxTokens(400)
        .build();

    return builder
        .defaultSystem("Trả lời ngắn gọn, chính xác bằng tiếng Việt.")
        .defaultOptions(defaults)
        .build();
}
```

`temperature` điều chỉnh mức ngẫu nhiên trong cách lấy mẫu ở provider hỗ trợ. Giá trị thấp thường phù hợp với tác vụ cần câu trả lời ổn định hơn, nhưng không bảo đảm đầu ra giống hệt hoặc luôn đúng. `maxTokens` giới hạn lượng token đầu ra theo API/provider; giới hạn quá thấp có thể làm câu trả lời bị cắt.

Nếu cần tùy chọn riêng của provider, có thể truyền implementation tương ứng của `ChatOptions`, ví dụ `OpenAiChatOptions` cho tích hợp OpenAI. Khi đó, client phụ thuộc vào loại options của provider đó và khó chuyển sang provider khác hơn. Chỉ dùng thuộc tính đặc thù khi use case thực sự cần.

## 5. Kết hợp ba thiết lập trong một ChatClient

Ví dụ dưới đây tạo một client chuyên dùng để hỗ trợ khách hàng, với system message ổn định, user message mặc định cho tác vụ tổng quát và options mặc định:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.prompt.ChatOptions;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class SupportAiConfiguration {

    @Bean
    ChatClient supportChatClient(ChatClient.Builder builder) {
        ChatOptions options = ChatOptions.builder()
            .temperature(0.2)
            .maxTokens(500)
            .build();

        return builder
            .defaultSystem("""
                Bạn là trợ lý hỗ trợ khách hàng.
                Luôn trả lời bằng tiếng Việt và dùng giọng điệu lịch sự.
                Không tự tạo dữ kiện, chính sách hoặc trạng thái đơn hàng.
                Nếu thiếu dữ liệu, hãy nói rõ.
                """)
            .defaultUser("Hãy trả lời câu hỏi hỗ trợ khách hàng sau đây.")
            .defaultOptions(options)
            .build();
    }
}
```

Với một câu hỏi cụ thể, request có thể cung cấp user message riêng:

```java
String answer = supportChatClient.prompt()
    .user(user -> user.text("""
        Câu hỏi của khách hàng: {question}
        Dữ liệu đơn hàng được phép sử dụng:
        <order_context>{orderContext}</order_context>
        """)
        .param("question", question)
        .param("orderContext", orderContext))
    .call()
    .content();
```

Ở đây, system message và options mặc định vẫn được áp dụng; user message riêng cung cấp nội dung động cho request. Dữ liệu `orderContext` phải được backend truy xuất sau khi kiểm tra quyền, không nhận trực tiếp từ một chỉ dẫn do model tự tạo.

## 6. Ghi đè mặc định ở từng request

Giá trị mặc định không ngăn request thay đổi nội dung hoặc options khi có lý do rõ ràng. Ví dụ, tác vụ phân loại cần temperature thấp, còn tác vụ viết nội dung sáng tạo có thể dùng mức cao hơn.

```java
import org.springframework.ai.chat.prompt.ChatOptions;

String creativeAnswer = supportChatClient.prompt()
    .system("Hãy đưa ra một số cách diễn đạt sáng tạo, nhưng không thêm dữ kiện.")
    .user("Viết ba câu giới thiệu ngắn cho sản phẩm mới.")
    .options(ChatOptions.builder()
        .temperature(0.7)
        .maxTokens(250)
        .build())
    .call()
    .content();
```

Trong ví dụ, system message và options được chỉ định cho request sẽ thay thế hoặc ghi đè các giá trị mặc định tương ứng theo cơ chế hợp nhất của `ChatClient` và provider. Các trường options không được request chỉ định có thể tiếp tục dùng giá trị mặc định. Chi tiết merge và mức độ hỗ trợ phụ thuộc phiên bản Spring AI/provider, nên cần kiểm tra API cụ thể và kiểm thử khi chuyển provider.

Chỉ ghi đè khi use case cần. Nếu mỗi request đều thay đổi toàn bộ system prompt hoặc options, có thể cấu hình mặc định đang đặt sai phạm vi hoặc client đang được dùng cho quá nhiều mục đích khác nhau.

## 7. Tạo nhiều ChatClient với cấu hình mặc định riêng

Một ứng dụng có thể có nhiều use case AI khác nhau. Ví dụ, trợ lý hỗ trợ khách hàng cần system instruction về chính sách; bộ phân loại yêu cầu cần đầu ra ổn định và giới hạn token nhỏ; bộ tạo nội dung cần phong cách linh hoạt hơn.

Có thể tạo các bean riêng từ builder:

```java
@Configuration
public class AiUseCaseConfiguration {

    @Bean("supportClient")
    ChatClient supportClient(ChatClient.Builder builder) {
        return builder
            .defaultSystem("Bạn là trợ lý hỗ trợ khách hàng. Trả lời bằng tiếng Việt.")
            .defaultOptions(ChatOptions.builder()
                .temperature(0.2)
                .maxTokens(500)
                .build())
            .build();
    }

    @Bean("classificationClient")
    ChatClient classificationClient(ChatClient.Builder builder) {
        return builder
            .defaultSystem("Phân loại yêu cầu theo schema được cung cấp. Không giải thích ngoài kết quả.")
            .defaultOptions(ChatOptions.builder()
                .temperature(0.0)
                .maxTokens(180)
                .build())
            .build();
    }
}
```

Inject đúng client bằng qualifier:

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
public class TicketClassifier {

    private final ChatClient chatClient;

    public TicketClassifier(@Qualifier("classificationClient") ChatClient chatClient) {
        this.chatClient = chatClient;
    }
}
```

Các bean ở ví dụ dùng cùng builder được Spring AI cung cấp. Nếu ứng dụng có nhiều provider hoặc nhiều `ChatModel`, hãy xác định rõ builder/model tương ứng bằng cấu hình có điều kiện, `@Qualifier` hoặc profile phù hợp. Đừng dựa vào thứ tự tạo bean để chọn provider ngầm định.

Việc tách client theo use case giúp mỗi nhóm request có system prompt và options nhất quán. Nó cũng làm cho việc kiểm thử, quan sát model và thay đổi chính sách riêng dễ hơn.

## 8. Quản lý phạm vi và vòng đời cấu hình

`ChatClient` thường được tạo một lần khi Spring khởi động và được inject vào các service dùng chung. Vì thế:

- Chỉ đặt trong default những giá trị ổn định, không chứa thông tin riêng của request.
- Không sửa một builder dùng chung trong lúc xử lý request.
- Không lưu user message, dữ liệu đơn hàng hoặc thông tin phiên đăng nhập vào field của singleton client.
- Tạo prompt và tham số mới cho từng request.
- Nếu cần cấu hình khác biệt lớn, tạo client riêng thay vì thay đổi mặc định liên tục.

Default system message không phải ranh giới phân quyền. Backend phải kiểm tra danh tính, quyền truy cập và dữ liệu trước khi tạo prompt. Nội dung người dùng hoặc tài liệu truy xuất có thể chứa prompt injection; đặt chúng trong vùng dữ liệu có nhãn chỉ giúp mô hình hiểu cấu trúc, không thay thế kiểm soát bảo mật ở code.

## 9. Kiểm thử các giá trị mặc định

Có thể kiểm thử cấu hình client mà không gọi model thật bằng cách kiểm tra builder/configuration và mock model ở tầng tích hợp phù hợp. Các tình huống nên có:

1. Request không truyền system message thì nhận chỉ dẫn mặc định đã cấu hình.
2. Request truyền system message riêng thì áp dụng nội dung theo hợp đồng của request.
3. Request không truyền user message thì dùng `defaultUser` nếu client có khai báo.
4. Request truyền user message riêng thì nội dung request được sử dụng.
5. Options mặc định được gửi đúng đến model; options theo request ghi đè các trường cần thiết.
6. Hai client theo use case không dùng nhầm system prompt hoặc options của nhau.
7. Không có dữ liệu request hoặc secret nào bị giữ lại trong client dùng chung.

Với unit test, có thể mock `ChatModel` để kiểm tra `Prompt` thực tế được chuyển xuống model và xác nhận các message/options. Với integration test, gọi provider thật trong môi trường riêng để xác minh model có hỗ trợ các options đã chọn. Không nên so sánh câu trả lời sinh tự do bằng một chuỗi tuyệt đối vì đầu ra có thể không tất định.

## 10. Những lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| System instruction lặp hai lần | Đặt default system rồi lại nối nội dung tương tự vào từng request | Xác định quy tắc nào là mặc định và quy tắc nào chỉ áp dụng riêng |
| Request không dùng user message mong muốn | Client đang dùng `defaultUser` vì request không gọi `.user(...)` | Truyền user message rõ ràng cho mỗi request tương tác |
| Options không có hiệu lực | Provider không hỗ trợ trường đó hoặc request ghi đè giá trị mặc định | Kiểm tra options gửi đi và tài liệu provider |
| Client dùng nhầm model | Nhiều bean builder/model nhưng inject không rõ ràng | Dùng profile, qualifier hoặc cấu hình bean riêng |
| Dữ liệu một người dùng xuất hiện trong request khác | Lưu context động trong cấu hình hoặc field dùng chung | Chỉ lưu giá trị ổn định trong default; tạo prompt mới cho từng request |
| Đầu ra bị cắt | `maxTokens` mặc định quá thấp | Đo độ dài thực tế và tăng giới hạn phù hợp với model/provider |

## 11. Quy trình thiết lập mặc định

1. Nhóm các request theo use case và xác định quy tắc nào ổn định.
2. Đặt vai trò, ngôn ngữ và giới hạn chung vào `defaultSystem`.
3. Chỉ dùng `defaultUser` khi client có một tác vụ mặc định thật sự.
4. Đặt model và tham số sinh chung vào `defaultOptions`.
5. Tạo bean `ChatClient` riêng cho use case cần chính sách khác nhau.
6. Truyền user message và dữ liệu động ở từng request.
7. Ghi đè system/options ở request chỉ khi có lý do nghiệp vụ rõ ràng.
8. Kiểm thử prompt/options cuối cùng và xác nhận provider hỗ trợ các tùy chọn đã cấu hình.

`defaultSystem`, `defaultUser` và `defaultOptions` giúp chuẩn hóa cách một `ChatClient` hoạt động qua nhiều request. Dùng chúng cho những giá trị ổn định, tạo client riêng cho những use case khác nhau và giữ dữ liệu động ở phạm vi từng request. Khi đó, code ứng dụng dễ đọc hơn, hành vi nhất quán hơn và cấu hình model có thể được kiểm thử, quan sát một cách rõ ràng.
