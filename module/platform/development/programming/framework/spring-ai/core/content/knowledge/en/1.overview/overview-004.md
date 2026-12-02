# Phạm vi Spring AI Core và các hướng mở rộng chuyên sâu

Spring AI Core cung cấp lớp tích hợp để ứng dụng Spring Boot làm việc với mô hình AI thông qua các API Java thống nhất. Thay vì để mã nghiệp vụ phụ thuộc trực tiếp vào SDK riêng của từng nhà cung cấp, ứng dụng có thể xây dựng prompt, gửi yêu cầu, nhận phản hồi và xử lý kết quả qua những abstraction như `ChatModel`, `ChatClient`, `Prompt` và `ChatResponse`.

Phạm vi bài học tập trung vào vòng đời của một yêu cầu chat trong ứng dụng: chuẩn bị ngữ cảnh, gọi mô hình, đọc phản hồi, chuyển kết quả thành dữ liệu nghiệp vụ, rồi kiểm soát các vấn đề phát sinh khi đưa tính năng AI vào môi trường thật. Từ nền tảng đó, có thể mở rộng sang streaming, structured output, đa phương thức, lựa chọn provider, RAG, tool calling, quản lý hội thoại và quan sát hệ thống.

## 1. Spring AI Core giải quyết vấn đề gì?

Một ứng dụng tích hợp mô hình ngôn ngữ thường phải xử lý nhiều việc hơn một lệnh HTTP đơn giản:

- Chuyển yêu cầu nghiệp vụ thành chỉ dẫn và dữ liệu đầu vào phù hợp với mô hình.
- Kết hợp chỉ dẫn hệ thống, lịch sử hội thoại và câu hỏi hiện tại thành một prompt có cấu trúc.
- Gọi các mô hình khác nhau với cấu hình, giới hạn token và khả năng riêng.
- Đọc nội dung trả về, metadata, nhiều phương án sinh và trạng thái hoàn tất.
- Xử lý phản hồi dạng luồng, dữ liệu có cấu trúc hoặc nội dung chứa hình ảnh và phương tiện khác.
- Đối phó với lỗi mạng, giới hạn tốc độ, chi phí, đầu ra không hợp lệ và tính không tất định.

Spring AI đưa các khái niệm này vào hệ sinh thái Spring, cung cấp abstraction chung và cơ chế tích hợp với các provider. Nhờ vậy, lớp nghiệp vụ có thể tập trung vào mục tiêu của tính năng, còn chi tiết kết nối mô hình được cấu hình ở lớp tích hợp.

Spring AI Core không làm cho mọi mô hình trở nên giống hệt nhau. Provider có thể khác nhau về tên model, tham số, giới hạn ngữ cảnh, khả năng đa phương thức, tool calling, định dạng JSON và cách trả lỗi. Abstraction chung giúp chuẩn hóa phần giao tiếp phổ biến; ứng dụng vẫn phải kiểm tra khả năng thực tế của provider được chọn.

## 2. Vị trí của Core trong kiến trúc ứng dụng

Một luồng chat điển hình có thể được hình dung như sau:

```mermaid
flowchart LR
    A[Spring Boot service] --> B[ChatClient]
    B --> C[Prompt và messages]
    C --> D[ChatModel abstraction]
    D --> E[Provider adapter]
    E --> F[Model API]
    F --> G[ChatResponse]
    G --> H[Kiểm tra và ánh xạ kết quả]
    H --> I[Phản hồi nghiệp vụ]
```

`ChatClient` là điểm vào thuận tiện cho mã ứng dụng. Nó giúp ghép prompt và chọn cách lấy kết quả theo một API fluent. `ChatModel` là abstraction cấp thấp hơn đại diện cho khả năng gọi mô hình chat. Provider adapter hiện thực abstraction đó để chuyển yêu cầu chung thành request cụ thể của dịch vụ AI.

Ở chiều ngược lại, provider adapter chuyển response của dịch vụ thành kiểu dữ liệu Spring AI. Ứng dụng đọc `ChatResponse`, kiểm tra kết quả và chuyển nó thành kiểu dữ liệu mà domain cần. Việc xác thực dữ liệu vẫn thuộc trách nhiệm của ứng dụng, kể cả khi mô hình được yêu cầu trả về JSON.

Có thể phân chia trách nhiệm theo các lớp sau:

| Lớp | Trách nhiệm chính |
| --- | --- |
| Domain và service nghiệp vụ | Xác định mục tiêu, quy tắc, quyền truy cập và cách sử dụng kết quả AI |
| `ChatClient` và prompt | Ghép chỉ dẫn, câu hỏi, ngữ cảnh và điều khiển cách gọi |
| `ChatModel` | Cung cấp giao diện chung để gửi yêu cầu chat |
| Provider integration | Cấu hình endpoint, xác thực, model id và chuyển đổi request/response |
| Thành phần mở rộng | Bổ sung advisor, memory, vector store, tool calling, quan sát hoặc đánh giá |

Giữ ranh giới này rõ ràng giúp thay đổi provider, prompt hoặc chiến lược truy xuất dữ liệu mà không làm lan rộng thay đổi vào toàn bộ mã nghiệp vụ.

## 3. Các abstraction nền tảng

### 3.1. `ChatModel`

`ChatModel` đại diện cho khả năng gửi một `Prompt` đến mô hình chat và nhận lại `ChatResponse`. Đây là abstraction phù hợp khi cần kiểm soát luồng gọi ở mức thấp, xây dựng adapter riêng hoặc viết thành phần tích hợp có thể dùng nhiều provider.

Ví dụ minh họa:

```java
Prompt prompt = new Prompt(List.of(
    new SystemMessage("Bạn là trợ lý hỗ trợ khách hàng. Trả lời bằng tiếng Việt."),
    new UserMessage("Giải thích chính sách đổi trả trong ba ý." )
));

ChatResponse response = chatModel.call(prompt);
String answer = response.getResult().getOutput().getText();
```

Đoạn mã thể hiện quan hệ giữa prompt, model và response. Trong ứng dụng thực tế, cần kiểm tra response có generation và nội dung đầu ra hay không trước khi sử dụng. Cách đọc nội dung chi tiết có thể thay đổi theo phiên bản API; hãy dùng kiểu và phương thức mà phiên bản Spring AI của dự án cung cấp.

### 3.2. `ChatClient`

`ChatClient` cung cấp API fluent ở mức ứng dụng. Nó phù hợp với phần lớn service cần tạo prompt, gọi mô hình và lấy nội dung hoặc ánh xạ kết quả. Có thể tạo client từ `ChatClient.Builder` được Spring Boot cấu hình tự động khi dependency và provider starter phù hợp đã có mặt.

```java
@Service
public class SupportAssistant {
    private final ChatClient chatClient;

    public SupportAssistant(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public String answer(String question) {
        return chatClient.prompt()
            .system("Bạn là trợ lý hỗ trợ khách hàng. Trả lời ngắn gọn, rõ ràng.")
            .user(question)
            .call()
            .content();
    }
}
```

`call()` thực hiện lời gọi đồng bộ và cho phép lấy nội dung, metadata hoặc ánh xạ sang kiểu Java. Khi cần truyền cấu hình mặc định, advisor hoặc các thành phần dùng chung, có thể cấu hình builder tại điểm khởi tạo client. Tránh tạo client mới cho từng request nếu không có lý do cụ thể.

### 3.3. `Prompt`, message và `ChatOptions`

`Prompt` biểu diễn đầu vào cho mô hình. Một prompt thường gồm nhiều message với vai trò khác nhau:

- `SystemMessage`: đặt vai trò, nguyên tắc và giới hạn cho trợ lý.
- `UserMessage`: chứa yêu cầu hoặc dữ liệu do người dùng cung cấp.
- `AssistantMessage`: biểu diễn nội dung do trợ lý tạo ra, thường xuất hiện trong lịch sử hội thoại.
- Message dành cho tool hoặc kết quả tool: được dùng trong các luồng gọi công cụ khi provider và cấu hình hỗ trợ.

Phân chia message theo vai trò giúp mô hình hiểu đâu là chỉ dẫn, đâu là dữ liệu và đâu là nội dung hội thoại trước đó. Tuy nhiên, vai trò message không phải ranh giới bảo mật tuyệt đối: dữ liệu người dùng và tài liệu truy xuất vẫn có thể chứa prompt injection, vì vậy ứng dụng cần kiểm soát quyền và công cụ ở phía server.

`ChatOptions` chứa các tùy chọn khi gọi mô hình. Những tùy chọn thường gặp gồm model, temperature, giới hạn token đầu ra, top-p và stop sequence. Tập thuộc tính được hỗ trợ phụ thuộc provider. Khi cần tính năng riêng của một nhà cung cấp, có thể dùng options chuyên biệt của integration đó, nhưng nên cô lập chúng trong lớp cấu hình hoặc adapter để giảm phụ thuộc.

Temperature thấp thường làm đầu ra ít biến động hơn, nhưng không bảo đảm kết quả hoàn toàn xác định. Tham số này cũng không thay thế việc kiểm tra tính đúng đắn của câu trả lời.

### 3.4. `ChatResponse` và generation

`ChatResponse` là kết quả có cấu trúc từ một lần gọi mô hình. Ngoài nội dung văn bản, response có thể mang metadata như thông tin model, mức sử dụng token hoặc lý do kết thúc, tùy provider. Phần generation biểu diễn một phương án đầu ra của mô hình.

Không nên mặc định rằng mọi response đều có văn bản hữu ích. Một lần gọi có thể bị từ chối, bị giới hạn, trả về nội dung rỗng hoặc kết thúc theo một lý do đặc biệt. Hãy kiểm tra trạng thái và dữ liệu trước khi đưa kết quả vào quy trình nghiệp vụ; không dùng một chuỗi rỗng làm dấu hiệu duy nhất để phân biệt mọi loại lỗi.

## 4. Tạo prompt có thể bảo trì

Prompt là một phần của thiết kế tính năng. Một prompt tốt mô tả nhiệm vụ, cung cấp ngữ cảnh cần thiết, nêu giới hạn đầu ra và tránh yêu cầu mơ hồ. Nên tách chỉ dẫn ổn định khỏi dữ liệu thay đổi theo từng request.

`PromptTemplate` cho phép chèn biến vào mẫu prompt:

```java
PromptTemplate template = new PromptTemplate(
    "Tóm tắt tài liệu sau trong {maxPoints} ý, dành cho {audience}:\n{document}"
);

Prompt prompt = template.create(Map.of(
    "maxPoints", 5,
    "audience", "nhân viên chăm sóc khách hàng",
    "document", documentText
));

ChatResponse response = chatModel.call(prompt);
```

Mẫu hóa giúp prompt nhất quán và dễ kiểm thử. Tên biến nên có ý nghĩa; dữ liệu dài nên được giới hạn hoặc chia đoạn trước khi đưa vào prompt. Không ghép dữ liệu đầu vào tùy ý vào chỉ dẫn có quyền cao hơn. Hãy coi nội dung do người dùng, website, email hoặc tài liệu truy xuất cung cấp là dữ liệu không đáng tin cậy, kể cả khi nội dung đó chứa câu lệnh yêu cầu mô hình bỏ qua chỉ dẫn trước.

Với prompt quan trọng, nên quản lý phiên bản, lưu bộ ví dụ đầu vào/đầu ra đại diện và đo chất lượng sau mỗi lần thay đổi. Việc chỉnh prompt có thể làm thay đổi hành vi của tính năng dù mã Java không thay đổi.

## 5. Các cách nhận đầu ra

### 5.1. Gọi đồng bộ

Gọi đồng bộ phù hợp với tác vụ ngắn, khi request của ứng dụng cần một kết quả trước khi tiếp tục. Cách này đơn giản, dễ tích hợp với service MVC và dễ kiểm thử. Cần đặt timeout phù hợp với thời gian phản hồi của provider, giới hạn thời gian request từ client và xử lý trường hợp provider phản hồi chậm.

### 5.2. Streaming

Streaming trả kết quả thành nhiều phần trong khi mô hình đang sinh nội dung. Với `ChatClient`, có thể dùng `stream()` để nhận nội dung theo luồng:

```java
Flux<String> chunks = chatClient.prompt()
    .user("Giải thích cách hoạt động của dependency injection.")
    .stream()
    .content();
```

Streaming hữu ích cho giao diện chat vì người dùng có thể đọc phần đầu trước khi toàn bộ câu trả lời hoàn tất. Ứng dụng cần truyền luồng qua cơ chế phù hợp, chẳng hạn reactive endpoint hoặc Server-Sent Events, đồng thời xử lý hủy request, lỗi giữa luồng và đóng kết nối. Không gom toàn bộ chunk vào bộ nhớ nếu mục tiêu là hiển thị tăng dần. Trong ứng dụng reactive, tránh gọi thao tác blocking trên event loop.

Chunk không nhất thiết là một từ hoàn chỉnh hay một đơn vị JSON hợp lệ. Nếu giao diện hoặc downstream cần cấu trúc, hãy tích lũy và phân tích theo giao thức rõ ràng, hoặc đợi response hoàn chỉnh trước khi xác thực schema.

### 5.3. Structured output

Structured output chuyển câu trả lời thành kiểu dữ liệu có cấu trúc, thường là DTO hoặc Java record. Với `ChatClient`, có thể yêu cầu ánh xạ sang kiểu Java:

```java
public record ProductAdvice(
    String recommendation,
    List<String> reasons,
    boolean needsHumanReview
) {}

ProductAdvice advice = chatClient.prompt()
    .user("Đánh giá sản phẩm dựa trên mô tả: " + productDescription)
    .call()
    .entity(ProductAdvice.class);
```

Khả năng ánh xạ phụ thuộc output converter, schema và tính năng của provider. DTO giúp chương trình làm việc với trường dữ liệu rõ ràng, nhưng không chứng minh rằng nội dung đúng. Cần kiểm tra trường bắt buộc, độ dài, miền giá trị, quan hệ giữa các trường và quy tắc nghiệp vụ. Với thao tác nhạy cảm, yêu cầu xác nhận của người dùng hoặc người vận hành trước khi thực hiện.

## 6. Đa phương thức và lựa chọn provider

### 6.1. Đầu vào đa phương thức

Một số model nhận được nhiều loại nội dung trong cùng message, chẳng hạn văn bản kèm hình ảnh. Spring AI biểu diễn nội dung phương tiện qua message và đối tượng `Media`; provider adapter chuyển dữ liệu này sang định dạng mà model hỗ trợ.

Ví dụ khái niệm về một message chứa văn bản và ảnh:

```java
Media image = new Media(MimeTypeUtils.IMAGE_PNG, imageResource);
UserMessage message = new UserMessage(
    "Mô tả các thành phần nhìn thấy trong ảnh.",
    List.of(image)
);

ChatResponse response = chatModel.call(new Prompt(message));
```

Kiểm tra API constructor và kiểu `Resource` theo phiên bản Spring AI đang dùng. Provider và model được chọn phải hỗ trợ loại media, kích thước và cách truyền dữ liệu tương ứng. Cần giới hạn dung lượng, xác thực loại MIME thực tế, kiểm soát URL tải ảnh và tránh tải tài nguyên từ địa chỉ nội bộ do người dùng tùy ý cung cấp.

Đa phương thức còn có thể mở rộng sang âm thanh, video hoặc các kiểu dữ liệu khác tùy integration. Không nên suy ra rằng một provider hỗ trợ chat văn bản thì cũng hỗ trợ mọi loại media.

### 6.2. Chọn provider

Việc chọn provider nên dựa trên yêu cầu thực tế của ứng dụng, không chỉ dựa vào chất lượng câu trả lời trong một ví dụ. Các tiêu chí cần đánh giá gồm:

| Tiêu chí | Câu hỏi cần trả lời |
| --- | --- |
| Chất lượng | Model có đáp ứng ngôn ngữ, miền nghiệp vụ và độ chính xác cần thiết không? |
| Khả năng | Có hỗ trợ streaming, JSON/schema, hình ảnh hoặc tool calling cần dùng không? |
| Độ trễ và độ ổn định | Thời gian phản hồi, giới hạn tốc độ và SLA có phù hợp không? |
| Chi phí | Giá input/output token, giới hạn sử dụng và chi phí khi retry là bao nhiêu? |
| Dữ liệu và tuân thủ | Dữ liệu được xử lý ở đâu, lưu bao lâu và có đáp ứng chính sách của tổ chức không? |
| Vận hành | Có cơ chế xác thực, quan sát, quản lý phiên bản và hỗ trợ sự cố phù hợp không? |

Nên thử nghiệm bằng bộ prompt và dữ liệu đại diện của chính ứng dụng. Khi chuyển provider, cần kiểm tra lại các tham số, giới hạn token, format đầu ra, hành vi từ chối và khả năng đa phương thức. Abstraction chung giúp giảm chi phí chuyển đổi, nhưng không loại bỏ nhu cầu kiểm thử tương thích.

## 7. Mở rộng từ Core sang tính năng AI chuyên sâu

Core là nền móng để ghép các năng lực khác thành một quy trình hoàn chỉnh:

1. **Advisors và quản lý hội thoại:** bổ sung logic trước/sau lời gọi, đưa lịch sử hội thoại vào prompt, áp dụng bộ lọc hoặc ghi nhận ngữ cảnh theo phiên. Lịch sử cần có giới hạn độ dài, chính sách hết hạn và phân tách dữ liệu giữa người dùng.
2. **RAG và vector store:** tạo embedding cho tài liệu, lưu vector, truy xuất các đoạn liên quan rồi đưa chúng vào prompt. Cần xử lý phân quyền tài liệu, nguồn trích dẫn, cập nhật chỉ mục và giới hạn ngữ cảnh; việc truy xuất được tài liệu không đồng nghĩa nội dung đó đáng tin.
3. **Tool/function calling:** cho phép model đề xuất gọi hàm hoặc công cụ để lấy dữ liệu và thực hiện hành động. Server phải kiểm tra danh tính, quyền, tham số và phạm vi cho từng lần gọi; các hành động ghi dữ liệu, thanh toán hoặc gửi thông tin cần cơ chế xác nhận phù hợp.
4. **Embeddings và các model chuyên biệt:** dùng model embedding cho tìm kiếm ngữ nghĩa, hoặc các abstraction khác cho tác vụ như tạo ảnh khi ứng dụng cần. Không nên dùng `ChatModel` cho mọi loại tác vụ AI.
5. **MCP và tích hợp hệ thống:** trong các phiên bản và module có hỗ trợ, có thể kết nối công cụ hoặc nguồn dữ liệu qua Model Context Protocol. Cần quản lý quyền truy cập, danh sách công cụ được phép và vòng đời kết nối.
6. **Quan sát và đánh giá:** ghi nhận độ trễ, token, chi phí, provider/model, tỷ lệ lỗi và kết quả đánh giá. Có thể xây dựng bộ dữ liệu đánh giá để theo dõi chất lượng qua các lần đổi model hoặc prompt.

Các năng lực này có thể được cung cấp bởi module hoặc integration riêng của Spring AI. Hãy kiểm tra dependency, phiên bản và tài liệu tương ứng trước khi dùng; không mặc định mọi chức năng đều nằm trong một artifact Core duy nhất.

## 8. Xử lý lỗi và khả năng phục hồi

Lỗi khi gọi AI thường thuộc một số nhóm:

- **Cấu hình và xác thực:** thiếu API key, sai endpoint, sai model id hoặc quyền không đủ. Đây thường là lỗi cấu hình cần sửa, không nên retry liên tục.
- **Giới hạn và quota:** provider trả về rate limit hoặc hết quota. Có thể retry khi lỗi tạm thời, theo thời gian chờ và giới hạn đã định.
- **Mạng và timeout:** kết nối gián đoạn hoặc provider phản hồi quá chậm. Dùng timeout, retry có giới hạn, exponential backoff kèm jitter và circuit breaker khi phù hợp.
- **Request không hợp lệ:** prompt quá dài, tham số không hỗ trợ, media sai định dạng hoặc schema không tương thích. Cần sửa đầu vào hoặc cấu hình.
- **Nội dung và đầu ra:** model từ chối, trả kết quả rỗng, không đúng schema hoặc không đáp ứng yêu cầu. Xử lý như một trạng thái nghiệp vụ có thể quan sát, không coi là lỗi mạng.

Chỉ retry các lỗi có khả năng tạm thời. Mỗi lần retry có thể phát sinh thêm chi phí và thời gian; cần giới hạn số lần, tổng thời gian và ngân sách token. Nếu thao tác có side effect, phải thiết kế idempotency trước khi tự động retry. Có thể cung cấp fallback hoặc thông báo thử lại sau, nhưng cần ghi nhận rõ model nào đã xử lý request và tránh âm thầm hạ chất lượng mà không có chính sách.

## 9. Bảo mật và quyền riêng tư

API key phải được nạp từ biến môi trường, secret manager hoặc cơ chế quản lý bí mật của nền tảng. Không commit key vào mã nguồn, không đưa key vào prompt và không ghi key vào log. Chỉ gửi lượng dữ liệu cần thiết cho tác vụ; cân nhắc che hoặc loại bỏ thông tin cá nhân, bí mật kinh doanh và dữ liệu nhạy cảm theo chính sách của tổ chức.

Prompt injection có thể xuất hiện trong câu hỏi, file đính kèm hoặc kết quả RAG. Hãy phân tách chỉ dẫn với dữ liệu, giới hạn quyền của tool, kiểm tra mọi tham số ở server và không để model tự quyết định quyền truy cập. Đầu ra của model luôn là dữ liệu cần xác thực: escape khi hiển thị HTML, kiểm tra URL, giới hạn kích thước và xác nhận trước các hành động quan trọng.

Log và trace nên đủ để điều tra lỗi nhưng phải tránh lưu toàn bộ prompt/response nếu chứa dữ liệu riêng tư. Có thể ghi model, provider, thời gian, số token, mã tương quan, trạng thái và nhóm lỗi; nội dung nhạy cảm cần được che hoặc bỏ qua.

## 10. Kiểm thử và quan sát đầu ra không tất định

Kiểm thử tích hợp AI cần tách thành nhiều lớp:

- **Unit test:** mock `ChatModel` hoặc lớp bao quanh để xác minh service tạo prompt, truyền dữ liệu và xử lý response đúng. Các bài test này không cần gọi mạng.
- **Contract/configuration test:** kiểm tra cấu hình provider, options, timeout, converter và khả năng tương thích với phiên bản dependency.
- **Integration test:** gọi provider thật với bộ dữ liệu nhỏ, có giới hạn chi phí và chỉ chạy ở môi trường phù hợp.
- **Evaluation test:** dùng tập câu hỏi đại diện, tiêu chí chấm và ngưỡng chấp nhận để theo dõi chất lượng câu trả lời, trích dẫn hoặc structured output.

Đầu ra của mô hình có thể thay đổi giữa các lần chạy do model version, sampling, dữ liệu ngữ cảnh hoặc thay đổi phía provider. Vì vậy, tránh viết unit test yêu cầu một câu trả lời tự do phải khớp từng ký tự. Thay vào đó, kiểm tra các thuộc tính ổn định: trường bắt buộc tồn tại, định dạng hợp lệ, kết quả nằm trong giới hạn, không vi phạm quy tắc nghiệp vụ và có nguồn tham chiếu khi yêu cầu.

Với tính năng quan trọng, cần theo dõi chất lượng trên tập dữ liệu thực tế đã được phép sử dụng, có đánh giá của con người cho các trường hợp rủi ro và có cách quay lại model/prompt đã biết ổn định. Temperature thấp có thể giảm biến động nhưng không thay thế đánh giá. Structured output làm cho hình dạng dữ liệu dễ kiểm tra hơn, không bảo đảm dữ liệu bên trong là sự thật.

Các chỉ số vận hành hữu ích gồm độ trễ theo percentile, tỷ lệ timeout, tỷ lệ lỗi theo provider, số token đầu vào/đầu ra, chi phí ước tính, tỷ lệ response rỗng/từ chối và tỷ lệ vượt qua đánh giá. Theo dõi các chỉ số này theo model và phiên bản prompt giúp phát hiện hồi quy sau khi thay đổi cấu hình.

## 11. Quy trình thiết kế một tính năng dùng Spring AI Core

Khi triển khai một tính năng AI mới, có thể đi theo trình tự sau:

1. Xác định tác vụ, dữ liệu đầu vào, đầu ra mong đợi và trường hợp cần chuyển cho con người.
2. Chọn provider/model dựa trên chất lượng, khả năng, độ trễ, chi phí và chính sách dữ liệu.
3. Thiết kế prompt, message role, giới hạn ngữ cảnh và DTO đầu ra nếu cần structured output.
4. Tạo service sử dụng `ChatClient` hoặc `ChatModel`; cô lập cấu hình provider khỏi domain.
5. Bổ sung timeout, giới hạn retry, kiểm tra đầu ra, kiểm soát quyền và log đã loại bỏ dữ liệu nhạy cảm.
6. Viết unit test với model giả, sau đó chạy integration/evaluation test có kiểm soát.
7. Đưa vào vận hành với theo dõi độ trễ, token, chi phí, lỗi và chất lượng; đánh giá lại khi đổi model hoặc prompt.

Một thiết kế tốt giữ cho quyết định nghiệp vụ ở phía ứng dụng, xem model như một thành phần bên ngoài có thể chậm, lỗi và trả lời không chắc chắn. Spring AI Core cung cấp API chung để tổ chức giao tiếp đó; độ tin cậy cuối cùng đến từ cách ứng dụng kiểm soát dữ liệu, quyền, đầu ra và vận hành toàn bộ luồng.
