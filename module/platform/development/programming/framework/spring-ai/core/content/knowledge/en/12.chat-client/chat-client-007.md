# Sử dụng call để nhận kết quả đồng bộ

`ChatClient` là API fluent của Spring AI để xây dựng và thực hiện một lần gọi chat. Khi dùng `.call()`, ứng dụng thực hiện lời gọi đồng bộ: luồng xử lý chờ provider trả kết quả rồi mới tiếp tục đọc nội dung hoặc chuyển đổi response. Cách này phù hợp với tác vụ cần kết quả hoàn chỉnh trước khi trả HTTP response, lưu dữ liệu hoặc chạy bước nghiệp vụ tiếp theo.

Trong một ứng dụng Spring Boot, service thường inject `ChatClient` đã được cấu hình từ `ChatClient.Builder`. Service xây dựng system/user message, có thể thêm options hoặc advisor, gọi `.call()` rồi chọn cách lấy kết quả phù hợp. Ứng dụng vẫn chịu trách nhiệm kiểm tra đầu vào, xác thực response, xử lý lỗi và kiểm soát thời gian chờ.

## 1. Vòng đời của một lời gọi đồng bộ

Một lời gọi đồng bộ đi qua các bước chính:

```mermaid
flowchart TD
    A[Service nhận yêu cầu nghiệp vụ] --> B[Kiểm tra quyền và dữ liệu]
    B --> C[ChatClient.prompt: tạo message/options]
    C --> D[Advisor xử lý request nếu có]
    D --> E[ChatModel và provider integration]
    E --> F[Provider/model xử lý]
    F --> G[ChatResponse]
    G --> H[Advisor xử lý response nếu có]
    H --> I[call() trả quyền điều khiển cho ứng dụng]
    I --> J[Đọc content / DTO / response]
    J --> K[Kiểm tra và áp dụng nghiệp vụ]
```

Khi luồng gọi `.call()`, nó chờ quá trình gọi mô hình hoàn tất. Sau khi response sẵn sàng, ứng dụng mới tiếp tục với `.content()`, `.entity(...)` hoặc `.chatResponse()`. Nếu provider gặp lỗi trong lúc gọi, exception có thể được ném ra và cần được xử lý ở ranh giới service hoặc tầng API.

## 2. Tạo ChatClient từ builder

Khi starter của provider và cấu hình Spring AI đã được thiết lập, ứng dụng thường nhận được `ChatClient.Builder` đã được auto-configure dựa trên `ChatModel` trong Spring context. Có thể tạo bean dùng chung:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class AiClientConfiguration {

    @Bean
    ChatClient supportChatClient(ChatClient.Builder builder) {
        return builder
                .defaultSystem("Bạn là trợ lý hỗ trợ khách hàng. Trả lời rõ ràng và không tự suy đoán dữ kiện.")
                .build();
    }
}
```

`defaultSystem(...)` đặt chỉ dẫn mặc định cho client. Có thể cấu hình thêm advisor hoặc options mặc định nếu ứng dụng cần. Nếu có nhiều provider hoặc nhiều model bean, hãy tạo client tương ứng và inject đúng bean bằng qualifier; không giả định ứng dụng luôn chỉ có một `ChatClient.Builder`.

## 3. Gọi đồng bộ bằng call() và lấy nội dung văn bản

Trường hợp phổ biến nhất là cần chuỗi văn bản do model tạo ra:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
class ProductHelpService {

    private final ChatClient chatClient;

    ProductHelpService(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    String answer(String question, String productFacts) {
        return chatClient.prompt()
                .system("Chỉ trả lời dựa trên dữ kiện sản phẩm được cung cấp. Nếu thiếu thông tin, hãy nói rõ.")
                .user(user -> user
                        .text("Câu hỏi: {question}\nThông tin sản phẩm: {facts}")
                        .param("question", question)
                        .param("facts", productFacts))
                .call()
                .content();
    }
}
```

Các bước đáng chú ý:

1. `prompt()` bắt đầu tạo một request mới.
2. `system(...)` và `user(...)` xác định nội dung hội thoại.
3. `call()` thực hiện lời gọi đồng bộ và chờ kết quả.
4. `content()` lấy nội dung văn bản thuận tiện cho use case đơn giản.

`content()` không xác nhận câu trả lời đúng. Trước khi dùng nội dung để cập nhật dữ liệu hoặc hiển thị ở ngữ cảnh nhạy cảm, ứng dụng cần kiểm tra kết quả theo quy tắc của use case. Cũng cần xử lý đầu vào rỗng và trường hợp response không có nội dung như mong đợi.

## 4. Lấy ChatResponse khi cần metadata

Nếu chỉ cần văn bản, `content()` thường là đủ. Khi cần thông tin chi tiết hơn, có thể lấy `ChatResponse`:

```java
import org.springframework.ai.chat.model.ChatResponse;

ChatResponse response = chatClient.prompt()
        .system("Tóm tắt nội dung thành các ý chính.")
        .user(documentText)
        .call()
        .chatResponse();

String summary = response.getResult().getOutput().getText();
```

`ChatResponse` chứa generation cùng metadata do provider cung cấp. Tùy integration, metadata có thể bao gồm model, thông tin usage hoặc lý do kết thúc. Không phải provider nào cũng trả về cùng tập trường; hãy kiểm tra null và khả năng có nhiều generation trước khi đọc sâu.

Khi điều tra chi phí hoặc chất lượng, metadata có thể giúp liên kết request với model và token usage. Tránh ghi toàn bộ prompt/response chứa dữ liệu nhạy cảm vào log chỉ để có thông tin chẩn đoán.

## 5. Chuyển kết quả sang kiểu Java

Nếu use case cần cấu trúc thay vì chuỗi, `call()` có thể kết hợp với `entity(...)` để chuyển kết quả thành DTO:

```java
record TicketCategory(String category, String priority, String reason) {}

TicketCategory result = chatClient.prompt()
        .system("Phân loại ticket. category thuộc BILLING, TECHNICAL hoặc OTHER. priority thuộc LOW, NORMAL hoặc HIGH.")
        .user(ticketDescription)
        .call()
        .entity(TicketCategory.class);
```

DTO giúp tầng ứng dụng làm việc với kiểu dữ liệu rõ ràng. Tuy nhiên, việc chuyển đổi thành công không chứng minh giá trị đúng. Cần kiểm tra:

- `category` và `priority` có thuộc tập giá trị được phép không.
- Các trường bắt buộc có bị null hoặc rỗng không.
- `reason` có nằm trong giới hạn độ dài và không chứa dữ liệu ngoài phạm vi không.
- Kết quả có nhất quán với dữ kiện ticket và quy tắc nghiệp vụ không.

Nếu dữ liệu không hợp lệ, trả lỗi nghiệp vụ hoặc yêu cầu làm rõ; không tự động thực hiện hành động dựa trên DTO chưa được xác thực.

## 6. Gắn options hoặc advisor cho lần gọi

`ChatClient` cho phép cấu hình options ngay trong chuỗi xây dựng request. Ví dụ:

```java
import org.springframework.ai.openai.OpenAiChatOptions;

String label = chatClient.prompt()
        .options(OpenAiChatOptions.builder()
                .temperature(0.1)
                .maxTokens(80)
                .build())
        .system("Chọn một nhãn hợp lệ: BUG, QUESTION hoặc REQUEST. Chỉ trả về nhãn.")
        .user(ticketText)
        .call()
        .content();
```

Đoạn minh họa cho thấy có thể gắn options theo request; API và các trường cụ thể cần đối chiếu phiên bản Spring AI cùng provider đang sử dụng. Nếu cần dùng options class chuyên biệt của provider, có thể truyền đối tượng đó qua `.options(...)`.

Advisor đã đăng ký cho `ChatClient` cũng có thể tham gia trước và sau lời gọi, ví dụ bổ sung memory hoặc dữ liệu retrieval. Với lời gọi đồng bộ, advisor xử lý theo call flow của client. Khi có nhiều advisor, thứ tự có thể ảnh hưởng prompt cuối cùng và response; cần định nghĩa rõ thứ tự và tránh thêm cùng một ngữ cảnh hai lần.

## 7. Call đồng bộ và stream khác nhau thế nào?

| Đặc điểm | `call()` | `stream()` |
| --- | --- | --- |
| Kết quả | Chờ response hoàn chỉnh | Nhận các phần response theo thời gian |
| Cách tiêu thụ | `content()`, `entity(...)`, `chatResponse()` | Flux hoặc luồng nội dung/response tùy API |
| Trải nghiệm | Phù hợp khi cần kết quả cuối trước khi đi tiếp | Phù hợp khi muốn hiển thị dần |
| Xử lý lỗi | Lỗi thường xuất hiện trong quá trình gọi trước khi trả kết quả | Lỗi có thể xảy ra sau khi một số chunk đã được phát |
| Tài nguyên | Giữ luồng gọi chờ cho đến khi hoàn tất hoặc timeout | Cần quản lý subscription, hủy luồng và backpressure |

Không nên dùng `call()` nếu endpoint cần phát nội dung dần cho giao diện. Ngược lại, nếu nghiệp vụ cần xác thực toàn bộ DTO hoặc quyết định trước khi trả response, lời gọi đồng bộ có thể đơn giản hơn.

## 8. Blocking và thread trong ứng dụng Spring Boot

`call()` là thao tác blocking: thread gọi nó sẽ chờ I/O mạng và xử lý từ provider. Trong ứng dụng Spring MVC truyền thống, mô hình request-per-thread thường phù hợp nếu timeout và số thread được quản lý đúng.

Trong ứng dụng reactive, không gọi `.call()` trực tiếp trên event-loop thread vì thời gian chờ mạng có thể chặn xử lý các request khác. Hãy dùng API streaming/reactive phù hợp hoặc chuyển tác vụ blocking sang scheduler dành cho công việc blocking theo kiến trúc của ứng dụng.

Lời gọi đồng bộ cũng tiêu thụ tài nguyên trong lúc chờ. Cần giới hạn đồng thời, timeout và kích thước request; không để số request chờ provider tăng không giới hạn khi hệ thống quá tải.

## 9. Timeout, retry và xử lý lỗi

Lỗi có thể xuất hiện khi xác thực, kết nối, provider xử lý hoặc chuyển đổi kết quả. Nên phân loại lỗi thay vì bắt mọi exception rồi trả cùng một thông báo:

| Tình huống | Cách xử lý |
| --- | --- |
| API key hoặc quyền không hợp lệ | Kiểm tra secret và quyền; không retry liên tục |
| Model ID không hợp lệ | Kiểm tra cấu hình model và quyền truy cập |
| Timeout hoặc lỗi mạng tạm thời | Dùng timeout hợp lý; chỉ retry có giới hạn với backoff khi thao tác có thể lặp an toàn |
| Rate limit hoặc quota | Giảm tốc độ, xếp hàng hoặc trả lỗi có thể thử lại; theo dõi quota và ngân sách |
| Provider 5xx | Có thể dùng retry có giới hạn hoặc circuit breaker theo chính sách vận hành |
| Đầu ra rỗng hoặc không đúng schema | Xử lý như lỗi đầu ra; kiểm tra hoặc yêu cầu bổ sung thông tin |

Đặt timeout ở tầng HTTP/provider theo khả năng cấu hình của starter đang dùng. Không giả định `call()` tự có timeout nghiệp vụ phù hợp. Retry có thể tạo thêm chi phí và kết quả khác vì model có tính không tất định. Với tool có tác động như tạo đơn hoặc gửi thông báo, cần idempotency và kiểm tra trạng thái trước khi lặp.

Ở tầng API, chuyển lỗi provider thành phản hồi phù hợp, không để lộ API key, header xác thực, stack trace hoặc dữ liệu nội bộ. Gắn correlation ID để truy vết giữa request nghiệp vụ và lần gọi model.

## 10. Kiểm thử lời gọi đồng bộ

Unit test nên tập trung vào logic ứng dụng và dùng mock/fake cho `ChatClient` hoặc `ChatModel` ở ranh giới thích hợp. Có thể kiểm tra:

1. Service tạo đúng system/user message và options.
2. Service đọc đúng nội dung hoặc DTO từ response.
3. Response rỗng, thiếu trường hoặc sai giá trị được xử lý rõ ràng.
4. Exception từ provider được ánh xạ thành lỗi nghiệp vụ/API phù hợp.
5. Quy tắc validation được áp dụng trước khi lưu hoặc thực thi hành động.

Integration test với provider thật nên chạy có kiểm soát credential, quota và ngân sách. Vì nội dung model có thể thay đổi giữa các lần chạy, hãy xác minh schema, nhãn, ràng buộc và chất lượng theo rubric thay vì so sánh toàn bộ câu chữ với một chuỗi cố định.

## 11. Tự kiểm tra

1. `.call()` khác `.stream()` ở cách trả kết quả và sử dụng thread như thế nào?
2. Vì sao `.call().content()` phù hợp với một số use case nhưng không đủ cho mọi trường hợp?
3. Khi nào nên lấy `ChatResponse` thay vì chỉ lấy nội dung văn bản?
4. Vì sao chuyển kết quả thành DTO không thay thế validation nghiệp vụ?
5. Tại sao không nên gọi `.call()` trực tiếp trên event-loop thread của ứng dụng reactive?
6. Những lỗi nào có thể retry và vì sao retry cần giới hạn?

Sử dụng `call()` giúp service nhận kết quả hoàn chỉnh theo cách tuần tự, dễ tích hợp với các bước nghiệp vụ đồng bộ. Hãy chọn cách đọc response phù hợp, quản lý blocking và timeout, phân loại lỗi, rồi xác thực nội dung trước khi trả về hoặc dùng trong hệ thống.
