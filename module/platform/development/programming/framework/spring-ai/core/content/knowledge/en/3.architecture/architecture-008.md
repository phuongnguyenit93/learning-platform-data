# Các điểm mở rộng và vòng đời một lời gọi mô hình

Một lời gọi mô hình trong ứng dụng Spring Boot gồm nhiều bước: ứng dụng chuẩn bị dữ liệu, Spring AI xây dựng prompt, các thành phần mở rộng có thể bổ sung hoặc biến đổi request, `ChatModel` chuyển yêu cầu đến provider, rồi response đi ngược về ứng dụng để được chuyển đổi và kiểm tra. Hiểu vòng đời này giúp đặt đúng logic ở đúng lớp, thêm khả năng như memory, retrieval, tool calling và observability mà không làm rối service nghiệp vụ.

Trong Spring AI, `ChatClient` là điểm vào thuận tiện cho luồng hội thoại. `Advisor` là một trong những cơ chế mở rộng quan trọng quanh lời gọi của client. `ChatModel` là abstraction thực hiện tương tác với mô hình; provider integration đảm nhiệm giao tiếp với dịch vụ hoặc runtime cụ thể. Mỗi lớp có một ranh giới trách nhiệm riêng.

## 1. Bức tranh tổng thể của một lời gọi

Luồng đồng bộ thường có dạng sau:

```mermaid
flowchart TD
    A[Service nghiệp vụ] --> B[ChatClient]
    B --> C[Tạo Prompt: system, user, context, options]
    C --> D[Advisor chain trước lời gọi]
    D --> E[ChatModel]
    E --> F[Provider integration]
    F --> G[API hoặc runtime của provider]
    G --> H[Model suy luận]
    H --> I[Response từ provider]
    I --> J[ChatResponse]
    J --> K[Advisor chain sau lời gọi]
    K --> L[content / entity / response]
    L --> M[Kiểm tra và áp dụng quy tắc nghiệp vụ]
```

Đây là sơ đồ khái niệm. Tùy tính năng đang bật, một số bước có thể lồng nhau hoặc được thực hiện bởi provider. Ví dụ, tool calling có thể tạo thêm một vòng trao đổi giữa model và công cụ trước khi hoàn tất câu trả lời.

## 2. Vòng đời chi tiết của lời gọi đồng bộ

### Bước 1: Ứng dụng nhận yêu cầu và chuẩn bị ngữ cảnh

Service nghiệp vụ xác định người dùng đang muốn làm gì, kiểm tra quyền và lấy dữ liệu cần thiết. Dữ liệu đưa vào prompt có thể đến từ request hiện tại, cơ sở dữ liệu, lịch sử hội thoại hoặc hệ thống retrieval.

Đây là nơi ứng dụng quyết định dữ liệu nào được phép gửi ra ngoài. Không nên để advisor hoặc model tự quyết định quyền truy cập dữ liệu nghiệp vụ. Trước khi gọi AI, cần giới hạn nội dung theo quyền của người dùng, mục đích xử lý và chính sách dữ liệu.

### Bước 2: ChatClient tạo request

`ChatClient` cung cấp API fluent để ghép system message, user message, template, tùy chọn model và các tham số theo từng lời gọi. Cấu hình mặc định có thể được đặt khi tạo client; thông tin thay đổi theo request được truyền tại thời điểm gọi.

```java
String answer = chatClient.prompt()
        .system("Bạn là trợ lý hỗ trợ khách hàng. Chỉ dùng thông tin được cung cấp.")
        .user(question)
        .call()
        .content();
```

Trong ví dụ này, `prompt()` mở đầu một lần xây dựng request, `system()` và `user()` thêm message, `call()` thực hiện lời gọi đồng bộ, còn `content()` lấy nội dung văn bản từ kết quả. Đến bước này, ứng dụng đã mô tả yêu cầu; việc gửi HTTP đến provider được thực hiện ở tầng model và provider integration.

Nếu dùng prompt template, các biến được kết hợp với dữ liệu đầu vào trước khi gửi. Cần kiểm tra dữ liệu chèn vào template và tránh đưa nguyên văn nội dung không đáng tin cậy vào vị trí có thể thay đổi chỉ dẫn hệ thống.

### Bước 3: Advisor chain xử lý request

Advisor là điểm mở rộng cho các xử lý dùng chung quanh lời gọi `ChatClient`. Một advisor có thể đọc hoặc biến đổi request, bổ sung ngữ cảnh, áp dụng memory, thực hiện retrieval, kiểm tra điều kiện hoặc xử lý response sau khi model trả về.

Một số advisor có sẵn trong Spring AI phục vụ các nhu cầu như chat memory và retrieval augmentation. Ứng dụng cũng có thể viết advisor riêng khi cần một quy tắc dùng chung cho nhiều lời gọi.

Có thể đăng ký advisor ở cấp client để áp dụng mặc định:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.api.Advisor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class AiClientConfiguration {

    @Bean
    ChatClient supportChatClient(
            ChatClient.Builder builder,
            Advisor conversationAdvisor) {
        return builder
                .defaultSystem("Bạn là trợ lý hỗ trợ khách hàng.")
                .defaultAdvisors(conversationAdvisor)
                .build();
    }
}
```

Ví dụ giả định `conversationAdvisor` đã được cấu hình thành bean phù hợp với ứng dụng. Một advisor có thể cần tham số theo từng cuộc hội thoại, chẳng hạn conversation ID hoặc tenant ID; những giá trị này phải lấy từ ngữ cảnh đã xác thực của ứng dụng.

Advisor có thứ tự thực thi. Khi có nhiều advisor, thứ tự ảnh hưởng cách request được biến đổi và cách response đi qua các lớp xử lý sau lời gọi. Hãy xác định rõ advisor nào cần chạy trước, advisor nào cần nhìn thấy kết quả đã được xử lý, và tránh để hai advisor cùng ghi đè một phần dữ liệu mà không có quy ước.

Với xử lý đồng bộ, các API advisor quanh lời gọi thường được gọi là call advisor. Với streaming, cần advisor hỗ trợ luồng; không nên giả định một advisor chỉ xử lý request/response đồng bộ sẽ tự động xử lý đúng từng phần tử của luồng.

### Bước 4: ChatModel và provider integration thực hiện lời gọi

Sau khi request đã được chuẩn bị, `ChatClient` chuyển yêu cầu đến `ChatModel`. `ChatModel` cung cấp hợp đồng Java chung để gọi mô hình. Implementation cụ thể của provider ánh xạ prompt, message, options và metadata sang request mà dịch vụ AI hoặc runtime hiểu được.

Provider integration thường đảm nhiệm:

- Thiết lập endpoint, xác thực và header cần thiết.
- Chuyển đổi system/user/assistant message và dữ liệu đa phương thức sang định dạng API.
- Ánh xạ các `ChatOptions` chung và tùy chọn riêng của provider.
- Gửi request, nhận response và chuyển đổi dữ liệu về các kiểu của Spring AI.
- Chuyển lỗi giao tiếp hoặc lỗi từ dịch vụ thành exception phù hợp ở tầng ứng dụng.

Provider gửi request đến model được chọn. Model thực hiện suy luận và sinh một hoặc nhiều kết quả theo khả năng, cấu hình và chính sách của dịch vụ. Spring AI không thể làm cho mọi provider có cùng giới hạn, khả năng hoặc hành vi.

### Bước 5: Response quay về và được xử lý

Provider trả dữ liệu về cho implementation `ChatModel`, sau đó response được biểu diễn bằng các kiểu của Spring AI như `ChatResponse` và generation. Response có thể mang nội dung, metadata model, thông tin kết thúc và usage nếu provider cung cấp.

Advisor chain có thể tiếp tục xử lý response. Sau đó ứng dụng chọn mức dữ liệu cần đọc:

- `content()` lấy nội dung văn bản thuận tiện cho trường hợp đơn giản.
- `entity(MyDto.class)` yêu cầu chuyển đổi kết quả sang kiểu Java.
- `chatResponse()` hoặc API response tương ứng được dùng khi cần kiểm tra metadata và generation chi tiết.

Chuyển đổi thành DTO không đồng nghĩa dữ liệu đã hợp lệ. Ứng dụng vẫn cần xác thực trường bắt buộc, miền giá trị, quyền và quy tắc nghiệp vụ trước khi sử dụng.

## 3. Các điểm mở rộng chính

| Điểm mở rộng | Vai trò | Ví dụ sử dụng |
| --- | --- | --- |
| `ChatClient.Builder` | Cấu hình mặc định dùng chung cho client | System message mặc định, advisor, options hoặc tool callback |
| Prompt template | Tạo message từ mẫu và dữ liệu đầu vào | Chuẩn hóa prompt tóm tắt đơn hàng hoặc trả lời theo chính sách |
| Advisor | Can thiệp request/response quanh lời gọi | Memory, retrieval, kiểm tra hoặc bổ sung ngữ cảnh, ghi nhận xử lý dùng chung |
| Tool callback | Cung cấp thao tác mà model có thể yêu cầu thực hiện | Tra cứu tồn kho, lấy trạng thái đơn hoặc tính toán qua service nghiệp vụ |
| Structured output | Chuyển nội dung sang kiểu Java hoặc cấu trúc xác định | DTO phân loại yêu cầu, bản tóm tắt hoặc kết quả trích xuất |
| `ChatModel` và `ChatOptions` | Tùy biến cách gọi model hoặc tích hợp provider | Chọn model, cấu hình tham số riêng hoặc bổ sung implementation cho provider chưa được hỗ trợ |
| Observation và tracing | Theo dõi hoạt động và hiệu năng | Đo thời gian, trạng thái, số lần gọi và usage khi có |

Không phải mọi xử lý đều nên trở thành advisor. Quy tắc nghiệp vụ chỉ có ý nghĩa trong một use case nên ở service nghiệp vụ. Advisor phù hợp với hành vi dùng chung cho nhiều lời gọi chat và có hợp đồng rõ ràng. Tool callback phù hợp khi model cần yêu cầu ứng dụng thực hiện một thao tác cụ thể. Provider integration phù hợp với khác biệt giao tiếp ở tầng dịch vụ AI.

## 4. Tool calling tạo thêm một vòng trong lifecycle

Tool calling cho phép model đề xuất gọi một công cụ đã được ứng dụng đăng ký. Ví dụ, trợ lý bán hàng có thể cần tra cứu tồn kho trước khi trả lời khách hàng.

```mermaid
sequenceDiagram
    participant App as Service Spring Boot
    participant AI as Spring AI / ChatModel
    participant Provider as Provider và model
    participant Tool as Tool callback
    App->>AI: Prompt + danh sách tool khả dụng
    AI->>Provider: Gửi request
    Provider-->>AI: Yêu cầu gọi tool
    AI->>Tool: Thực thi callback với tham số
    Tool-->>AI: Kết quả tool
    AI->>Provider: Gửi kết quả tool trong lượt tiếp theo
    Provider-->>AI: Câu trả lời hoàn tất
    AI-->>App: ChatResponse
```

Đây là luồng khái quát; số vòng trao đổi phụ thuộc model và quá trình tool calling. Ứng dụng đăng ký tool callback và mô tả chức năng, còn model có thể chọn yêu cầu gọi tool dựa trên prompt. Spring AI cùng provider integration phối hợp việc trao đổi tool call và kết quả.

Model chỉ đề xuất thao tác. Ứng dụng vẫn kiểm soát việc thao tác có được phép hay không. Tool callback cần kiểm tra tham số, danh tính người dùng, tenant, quyền truy cập và giới hạn dữ liệu. Với thao tác có tác động như tạo đơn, hủy giao dịch hoặc gửi thông báo, cần có bước xác nhận nghiệp vụ phù hợp và cơ chế chống thực thi lặp.

## 5. Streaming có lifecycle khác lời gọi đồng bộ

Với lời gọi đồng bộ, ứng dụng thường chờ response hoàn chỉnh rồi mới xử lý. Với streaming, model phát kết quả thành nhiều phần; Spring AI chuyển chúng thành luồng để ứng dụng tiêu thụ dần.

```java
Flux<String> answerStream = chatClient.prompt()
        .user(question)
        .stream()
        .content();
```

`stream()` khởi tạo luồng; `content()` lấy các phần nội dung văn bản. Ở tầng web, ứng dụng có thể chuyển các phần này đến client theo giao thức streaming phù hợp.

Lifecycle streaming cần chú ý các tình huống sau:

1. Advisor phải hỗ trợ streaming nếu cần quan sát hoặc biến đổi từng phần tử của luồng.
2. Lỗi có thể xuất hiện sau khi một số phần nội dung đã được gửi đi; client cần xử lý trạng thái kết thúc và lỗi giữa luồng.
3. Khi người dùng ngắt kết nối hoặc hủy subscription, ứng dụng nên để tín hiệu hủy được truyền xuống tầng gọi model nếu implementation hỗ trợ.
4. Không nên thực thi hành động nghiệp vụ chỉ dựa trên một phần nội dung đang phát. Nếu cần xác thực toàn bộ kết quả, hãy tích lũy luồng, chờ hoàn tất rồi kiểm tra.

Streaming cải thiện thời gian hiển thị phần đầu tiên, nhưng không loại bỏ độ trễ tổng thể, giới hạn token hoặc tính không tất định của model.

## 6. Lỗi có thể phát sinh ở nhiều giai đoạn

Không phải mọi lỗi đều xuất phát từ model. Phân loại theo giai đoạn giúp chọn cách xử lý:

| Giai đoạn | Ví dụ lỗi | Hướng xử lý |
| --- | --- | --- |
| Chuẩn bị ngữ cảnh | Thiếu dữ liệu, sai quyền hoặc template không có biến | Trả lỗi nghiệp vụ hoặc yêu cầu bổ sung dữ liệu trước khi gọi model |
| Advisor | Lỗi truy xuất, memory hoặc logic tùy biến | Ghi nhận advisor gây lỗi; áp dụng fallback chỉ khi use case cho phép |
| Kết nối provider | API key sai, timeout, lỗi mạng hoặc giới hạn tốc độ | Kiểm tra cấu hình; retry có giới hạn với lỗi tạm thời và backoff |
| Model inference | Model từ chối, response rỗng hoặc kết thúc bất thường | Xử lý trạng thái trả về; đưa ra thông báo phù hợp hoặc chuyển tuyến |
| Tool callback | Tham số không hợp lệ, thiếu quyền hoặc hệ thống nghiệp vụ lỗi | Xác thực tại tool; trả lỗi có kiểm soát và không lộ dữ liệu nội bộ |
| Chuyển đổi đầu ra | JSON không parse được hoặc DTO thiếu trường | Trả lỗi kiểm tra, thử sửa có giới hạn hoặc yêu cầu người dùng bổ sung |
| Streaming | Luồng bị ngắt hoặc lỗi sau một số chunk | Phát trạng thái lỗi/kết thúc rõ ràng; không coi phần kết quả dở dang là hoàn tất |

Không retry vô điều kiện mọi exception. Retry có thể tạo thêm chi phí và với lời gọi sinh nội dung có thể cho ra một kết quả khác. Đặc biệt, không tự động lặp lại tool callback có tác động nếu chưa bảo đảm tính idempotent.

## 7. Quan sát và truy vết vòng đời lời gọi

Khi một yêu cầu chậm hoặc trả kết quả bất thường, cần biết thời gian được tiêu tốn ở đâu: chuẩn bị dữ liệu, advisor, provider, model hay tool callback. Spring AI tích hợp với cơ chế observation của hệ sinh thái Micrometer để hỗ trợ thu thập thông tin quan sát cho các thao tác AI; mức chi tiết phụ thuộc cấu hình và provider.

Một dấu vết hữu ích thường gắn correlation ID của request nghiệp vụ với lần gọi model và các tool call liên quan. Có thể theo dõi:

- Tên provider, model hoặc deployment và loại thao tác.
- Thời gian thực hiện, trạng thái thành công/lỗi, timeout và số lần retry.
- Token usage hoặc metadata usage khi provider trả về.
- Thời gian và trạng thái của advisor, retrieval hoặc tool callback quan trọng.
- Phiên bản prompt/template và mã phiên bản ứng dụng để so sánh thay đổi.

Không ghi mặc định toàn bộ prompt, response hoặc dữ liệu tool vào log. Những nội dung này có thể chứa dữ liệu cá nhân, bí mật kinh doanh hoặc thông tin xác thực. Ưu tiên metadata, ID và dữ liệu đã khử nhạy cảm; giới hạn quyền truy cập và thời gian lưu theo chính sách hệ thống.

## 8. Nguyên tắc chọn đúng điểm mở rộng

Khi cần bổ sung một khả năng, hãy đặt nó tại lớp có trách nhiệm phù hợp:

- Cấu hình mặc định của ứng dụng như system message và options thuộc `ChatClient.Builder`.
- Logic dùng chung quanh nhiều lần gọi như memory, retrieval hoặc kiểm tra request/response phù hợp với advisor.
- Tác vụ mà model có thể yêu cầu ứng dụng thực hiện thuộc tool callback; quyền và xác thực vẫn do ứng dụng quyết định.
- Quy tắc của một use case cụ thể thuộc service nghiệp vụ.
- Khác biệt giao thức, xác thực và ánh xạ request/response của nhà cung cấp thuộc provider integration hoặc implementation `ChatModel`.
- Chuyển kết quả sang kiểu Java thuộc cơ chế structured output; xác thực giá trị vẫn thuộc ứng dụng.
- Đo thời gian và trạng thái thuộc observability, có thể kết hợp correlation ID xuyên suốt các lớp.

Tránh đặt cùng một trách nhiệm ở nhiều lớp. Ví dụ, nếu service đã thêm lịch sử hội thoại thì không nên để advisor khác tự động thêm cùng lịch sử lần nữa. Nếu retrieval advisor đã đưa tài liệu vào prompt, cần xác định rõ service không chèn lặp lại cùng tài liệu.

## 9. Tự kiểm tra

1. Vì sao `ChatClient` không trực tiếp đảm nhiệm mọi chi tiết HTTP của từng provider?
2. Advisor có thể can thiệp vào những phần nào của một lời gọi? Vì sao cần quan tâm đến thứ tự advisor?
3. Tool calling khác một lời gọi model thông thường ở điểm nào trong lifecycle?
4. Vì sao streaming cần xử lý riêng lỗi giữa luồng và tín hiệu hủy?
5. Nên đặt kiểm tra quyền truy cập dữ liệu ở advisor hay service nghiệp vụ? Giải thích trách nhiệm của mỗi lớp.
6. Khi điều tra một lời gọi chậm, những metadata nào giúp xác định giai đoạn gây chậm mà không phải ghi toàn bộ prompt vào log?

Khi nắm được lifecycle từ service, `ChatClient`, advisor chain, `ChatModel`, provider đến response, bạn có thể mở rộng ứng dụng Spring AI theo từng điểm rõ ràng, kiểm soát lỗi và quan sát được hành vi của mỗi lần gọi mô hình.
