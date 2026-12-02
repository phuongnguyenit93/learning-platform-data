# Ghi đè giá trị mặc định tại từng lời gọi

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt cấu hình mặc định ở `ChatClient.Builder` với cấu hình riêng của một request.
- Đặt default system instruction, advisor và generation options cho một `ChatClient`.
- Ghi đè các tùy chọn như model hoặc temperature tại từng lần gọi bằng API request-level.
- Hiểu cách xử lý khi giá trị mặc định và giá trị riêng của request cùng xuất hiện.
- Giới hạn những giá trị được phép ghi đè để bảo vệ chi phí, dữ liệu và chính sách của ứng dụng.
- Kiểm thử để xác nhận request sử dụng đúng giá trị dự kiến.

## 1. Vì sao cần giá trị mặc định và ghi đè theo request?

Một ứng dụng thường có nhiều tác vụ dùng chung một `ChatClient`, nhưng mỗi tác vụ có thể cần cách sinh khác nhau. Ví dụ, trợ lý hỗ trợ khách hàng cần câu trả lời ngắn, trong khi chức năng tóm tắt báo cáo cần nhiều chi tiết hơn. Nếu lặp lại toàn bộ cấu hình trong từng service, mã nguồn dễ trùng lặp và khó điều chỉnh.

Spring AI `ChatClient.Builder` cho phép thiết lập các giá trị mặc định để mọi request tạo từ client dùng chung một cấu hình cơ sở. Khi một tác vụ cần hành vi khác, request có thể truyền giá trị riêng tại thời điểm gọi.

Có thể hình dung hai tầng:

- **Default ở cấp client:** chính sách chung được thiết lập khi xây dựng `ChatClient`, ví dụ system instruction mặc định, model hoặc temperature mặc định, advisors mặc định.
- **Override ở cấp request:** giá trị chỉ áp dụng cho một lần gọi, ví dụ model khác, temperature khác, system/user content riêng hoặc advisor bổ sung.

Việc ghi đè giúp tái sử dụng client mà vẫn linh hoạt theo tác vụ. Ứng dụng cần xác định rõ giá trị nào được phép thay đổi và ai có quyền quyết định chúng.

## 2. Thiết lập default khi xây dựng ChatClient

Ví dụ cấu hình một client dùng chung cho trợ lý hỗ trợ:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.openai.OpenAiChatOptions;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ChatClientConfiguration {

    @Bean
    ChatClient supportChatClient(ChatClient.Builder builder) {
        return builder
                .defaultSystem("""
                        Bạn là trợ lý hỗ trợ khách hàng.
                        Trả lời bằng tiếng Việt, lịch sự và rõ ràng.
                        Không suy đoán dữ kiện hoặc cam kết ngoài chính sách.
                        """)
                .defaultOptions(OpenAiChatOptions.builder()
                        .model("gpt-4o-mini")
                        .temperature(0.2)
                        .build())
                .build();
    }
}
```

Trong ví dụ, `defaultSystem(...)` đặt chỉ dẫn hệ thống mặc định và `defaultOptions(...)` đặt các generation options mặc định cho client. Tên model chỉ là ví dụ; ứng dụng phải chọn model mà provider và tài khoản thực tế hỗ trợ.

`OpenAiChatOptions` là kiểu tùy chọn riêng của OpenAI integration. Nếu dùng provider khác, hãy dùng kiểu options của provider đó hoặc `ChatOptions` chung khi phù hợp. Các package và builder method có thể thay đổi theo phiên bản Spring AI, vì vậy cần đối chiếu API của dependency đang dùng.

Không đặt dữ liệu theo từng người dùng, thông tin đơn hàng hoặc nội dung nhạy cảm vào default của singleton `ChatClient`. Default nên là chính sách ổn định; dữ liệu thay đổi theo request phải được truyền qua prompt của request đó.

## 3. Ghi đè generation options tại từng request

Một request có thể truyền `ChatOptions` qua `.options(...)`. Ví dụ client có temperature mặc định là `0.2`, nhưng tác vụ viết nội dung sáng tạo muốn tăng độ đa dạng:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.openai.OpenAiChatOptions;
import org.springframework.stereotype.Service;

@Service
public class ContentService {

    private final ChatClient chatClient;

    public ContentService(ChatClient supportChatClient) {
        this.chatClient = supportChatClient;
    }

    public String writeDraft(String topic) {
        return chatClient.prompt()
                .user("Viết bản nháp ngắn về chủ đề: " + topic)
                .options(OpenAiChatOptions.builder()
                        .temperature(0.7)
                        .build())
                .call()
                .content();
    }
}
```

Ở lần gọi này, temperature được chỉ định ở request-level sẽ được dùng cho request theo cơ chế hợp nhất options của Spring AI/provider. Những thuộc tính không chỉ định có thể tiếp tục nhận giá trị mặc định, tùy quy tắc merge và phiên bản adapter. Khi cần chắc chắn về một field quan trọng như model, hãy đặt field đó rõ ràng hoặc kiểm thử request cuối cùng với provider đang dùng.

Ví dụ khác, một request có thể chọn model cụ thể:

```java
String answer = chatClient.prompt()
        .user("Tóm tắt đoạn văn sau: " + text)
        .options(OpenAiChatOptions.builder()
                .model("gpt-4o")
                .temperature(0.1)
                .build())
        .call()
        .content();
```

Chỉ cho phép đổi model khi ứng dụng có danh sách model được phê duyệt. Không chuyển thẳng model ID do client bên ngoài gửi lên provider nếu điều đó có thể vượt giới hạn chi phí, quyền truy cập hoặc chính sách dữ liệu.

## 4. Phân biệt giá trị mặc định với nội dung prompt riêng

Default options và prompt content là hai khái niệm khác nhau. `defaultOptions(...)` thiết lập tham số gọi model; `.user(...)` và `.system(...)` cung cấp nội dung message cho một request.

Ví dụ, client có default system instruction về phong cách hỗ trợ, nhưng mỗi request có câu hỏi khác nhau:

```java
String answer = chatClient.prompt()
        .user(user -> user
                .text("Khách hàng hỏi: {question}\nMã đơn: {orderId}")
                .param("question", question)
                .param("orderId", orderId))
        .call()
        .content();
```

Nội dung `.user(...)` chỉ tồn tại trong request hiện tại. Nó không thay đổi default system instruction đã thiết lập trên builder.

Nếu cần system instruction khác cho một tác vụ, có thể truyền `.system(...)` tại request-level. Tuy nhiên, không nên mặc định rằng system message riêng sẽ xóa hoặc thay thế hoàn toàn `defaultSystem(...)`; tùy API/version, chúng có thể được đưa vào prompt như các system message cùng tồn tại. Hãy kiểm tra thứ tự message thực tế. Nếu hai chỉ dẫn xung đột, thiết kế client riêng cho từng chính sách hoặc chỉ cấu hình một system instruction rõ ràng cho request đó.

## 5. Ví dụ dùng default và override theo chế độ nghiệp vụ

Một service có thể xác định chế độ trả lời từ nghiệp vụ, rồi chọn options tương ứng. Không nên để người gọi API tùy ý truyền trực tiếp giá trị temperature hoặc model mà không kiểm tra.

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.openai.OpenAiChatOptions;
import org.springframework.stereotype.Service;

@Service
public class SummaryService {

    private final ChatClient chatClient;

    public SummaryService(ChatClient supportChatClient) {
        this.chatClient = supportChatClient;
    }

    public String summarize(String document, boolean detailed) {
        double temperature = detailed ? 0.2 : 0.0;

        return chatClient.prompt()
                .user(user -> user
                        .text("Tóm tắt tài liệu sau. {style}\n\n{document}")
                        .param("style", detailed
                                ? "Nêu bối cảnh, ý chính và kết luận."
                                : "Chỉ nêu các ý chính thật ngắn gọn.")
                        .param("document", document))
                .options(OpenAiChatOptions.builder()
                        .temperature(temperature)
                        .build())
                .call()
                .content();
    }
}
```

Trong ví dụ, service quyết định `temperature` và hướng dẫn theo một tham số nghiệp vụ `detailed`. Điều này giữ quyền kiểm soát ở server. Giá trị `0.0` không bảo đảm kết quả luôn giống nhau hoặc chính xác; nó chỉ làm chiến lược sinh ít biến thiên hơn trong những điều kiện hỗ trợ.

## 6. Ghi đè advisors và tools

Ngoài generation options, `ChatClient.Builder` còn hỗ trợ cấu hình các thành phần mặc định như advisors và tools tùy phiên bản Spring AI. Advisor có thể thêm chức năng như quản lý lịch sử hội thoại, quan sát request hoặc biến đổi prompt.

Một client có thể được cấu hình advisor mặc định ở builder, còn request có thể truyền tham số riêng cho advisor hoặc chọn cấu hình phù hợp với tác vụ. Ví dụ dạng gọi advisor theo request:

```java
String answer = chatClient.prompt()
        .user("Trả lời câu hỏi: " + question)
        .advisors(advisorSpec -> advisorSpec
                .param("conversationId", conversationId))
        .call()
        .content();
```

Đoạn mã minh họa truyền tham số cho advisor ở cấp request; advisor phải được đăng ký và hỗ trợ tham số đó. API cụ thể và cách hợp nhất advisors mặc định với advisors riêng phụ thuộc phiên bản. Hãy kiểm tra tài liệu của advisor đang sử dụng.

Với tools, chỉ cung cấp tool cần thiết cho tác vụ và kiểm tra quyền thực thi ở phía server. Không xem việc một request có thể thêm tool là lý do để cho phép client bên ngoài tự chọn bất kỳ hàm nào trong ứng dụng.

## 7. Quy tắc ưu tiên và tránh xung đột

Khi một thuộc tính xuất hiện ở cả cấp client và cấp request, request-level override được dùng cho lần gọi đó theo cơ chế của ChatClient và provider. Tuy nhiên, cách hợp nhất chi tiết có thể khác giữa các loại options và phiên bản.

Một số nguyên tắc thực hành:

- Chỉ đặt default cho các giá trị ổn định và dùng chung.
- Chỉ ghi đè những field mà tác vụ thực sự cần thay đổi.
- Dùng cùng loại options của provider cho default và request khi có thể.
- Không giả định field bỏ trống trong request sẽ luôn xóa hoặc giữ default theo cùng một cách ở mọi adapter; xác minh hành vi merge.
- Tránh cấu hình một giá trị ở nhiều tầng nếu không có lý do rõ ràng.
- Tạo `ChatClient` riêng khi hai nhóm tác vụ có system policy, provider hoặc quyền truy cập khác nhau đáng kể.

Ví dụ, nếu default options đặt model `gpt-4o-mini`, một request chỉ override temperature thì model mặc định thường vẫn được giữ lại. Nếu request cũng đặt model, model request-level sẽ được dùng cho lần gọi đó, miễn là provider hỗ trợ và tài khoản có quyền truy cập.

## 8. Không thay đổi trạng thái dùng chung trong mỗi request

`ChatClient` thường được chia sẻ như một bean singleton. Vì vậy, không nên thay đổi cấu hình builder hoặc biến dùng chung theo từng người dùng trong lúc ứng dụng đang xử lý đồng thời nhiều request.

Không nên làm theo cách sau:

```java
// Không dùng: minh họa một builder bị thay đổi theo request.
sharedBuilder.defaultOptions(
        OpenAiChatOptions.builder().temperature(userTemperature).build());
```

Nếu nhiều request đồng thời thay đổi default trên cùng builder hoặc cấu hình dùng chung, request có thể ảnh hưởng lẫn nhau và hành vi trở nên khó dự đoán.

Hãy tạo options cục bộ cho từng lần gọi:

```java
OpenAiChatOptions requestOptions = OpenAiChatOptions.builder()
        .temperature(0.4)
        .build();

return chatClient.prompt()
        .user(question)
        .options(requestOptions)
        .call()
        .content();
```

Không lưu dữ liệu người dùng hoặc conversation ID vào field của singleton service. Truyền chúng qua tham số request hoặc context phù hợp.

## 9. Kiểm soát các giá trị override từ client bên ngoài

Nếu API của ứng dụng cho phép client chọn chế độ sinh, hãy chuyển giá trị tự do thành lựa chọn nghiệp vụ có giới hạn. Ví dụ, client có thể gửi `style=concise` hoặc `style=detailed`; server ánh xạ các giá trị này thành options đã được phê duyệt.

Không nên công khai trực tiếp các trường sau nếu không có chính sách kiểm soát:

- Base URL hoặc provider endpoint.
- API key hoặc header xác thực.
- Model ID tùy ý.
- Temperature, top-p, giới hạn token hoặc số lần retry không giới hạn.
- Tool name hoặc tool callback bất kỳ.

Các giá trị này có thể làm tăng chi phí, gây từ chối dịch vụ hoặc mở rộng quyền truy cập ngoài ý muốn. Hãy validate enum, đặt giới hạn số, kiểm tra model allowlist và áp dụng quota theo người dùng/tenant.

## 10. Kiểm thử hành vi override

Kiểm thử cần xác nhận request thực sự dùng đúng options. Nên có ít nhất các trường hợp:

| Trường hợp | Điều cần xác minh |
| --- | --- |
| Không truyền override | Request dùng default của client. |
| Override một field | Field được chỉ định đổi theo request, các field khác tuân theo quy tắc merge đã xác định. |
| Override model | Chỉ model nằm trong allowlist được chấp nhận. |
| Giá trị không hợp lệ | Request bị từ chối trước khi gọi provider. |
| Hai request đồng thời | Options của request A không ảnh hưởng request B. |
| System instruction | Nội dung và thứ tự system message thực tế đúng với thiết kế. |
| Advisor/tool | Chỉ advisor và tool được phép được áp dụng. |

Có thể dùng mock `ChatModel` hoặc test double cho lớp tích hợp để ghi nhận `Prompt` và `ChatOptions` nhận được. Với kiểm thử provider thật, dùng môi trường test, credential riêng và model đã được xác nhận hỗ trợ các options cần thiết.

Không so sánh toàn bộ câu trả lời do model sinh bằng một chuỗi cố định nếu mục tiêu kiểm thử là xác nhận cấu hình override. Hãy kiểm tra cấu trúc request, option được chọn, số lần gọi và các tiêu chí đầu ra ổn định hơn.

## 11. Chẩn đoán khi override không có tác dụng

Nếu thay đổi ở request-level không tạo ra hành vi mong đợi, kiểm tra theo thứ tự:

1. Xác nhận service đang dùng đúng `ChatClient` bean và đúng builder configuration.
2. Xác nhận `.options(...)` được gọi trên đúng prompt trước `.call()` hoặc `.stream()`.
3. Kiểm tra kiểu options có tương thích với provider/model đang dùng không.
4. Xem provider có hỗ trợ field được override hay không; một số field có thể bị bỏ qua hoặc từ chối.
5. Kiểm tra giá trị default và request-level có xung đột hay không.
6. Kiểm tra request cuối cùng bằng log đã che dữ liệu nhạy cảm hoặc test double.
7. Kiểm tra model ID, quyền truy cập, giới hạn token và phiên bản Spring AI.

Nếu override system instruction không có tác dụng, kiểm tra xem client có default system message và request có đang thêm một system message thứ hai hay không. Khi cần chính sách khác biệt rõ ràng, dùng client riêng với system instruction được xác định từ đầu.

## 12. Ghi nhớ

`ChatClient.Builder` cho phép thiết lập default system instruction, generation options và các thành phần hỗ trợ cho một client dùng chung. Mỗi request có thể truyền nội dung riêng và override những options cần thay đổi bằng API request-level như `.options(...)`.

Hãy giữ default ổn định, tạo override cục bộ cho từng request, kiểm soát giá trị do client gửi và xác minh semantics merge của provider/version đang dùng. Không sửa trạng thái builder hoặc cấu hình singleton trong lúc xử lý request đồng thời. Với chính sách hoặc system instruction khác nhau đáng kể, nên dùng `ChatClient` riêng và kiểm thử rõ ràng.

## Câu hỏi tự kiểm tra

1. `defaultOptions(...)` và `.options(...)` khác nhau ở phạm vi áp dụng nào?
2. Vì sao nên tạo options cục bộ thay vì thay đổi builder dùng chung theo từng request?
3. Nếu chỉ override temperature, điều gì cần xác minh về các field default còn lại?
4. Vì sao `.system(...)` ở request-level không nên mặc định được hiểu là xóa `defaultSystem(...)`?
5. Những giá trị nào cần được allowlist hoặc giới hạn khi client bên ngoài có quyền chọn chế độ gọi model?
6. Nên kiểm thử những trường hợp nào để phát hiện request override ảnh hưởng lẫn nhau?
