# Các tác vụ nền tảng: hỏi đáp, tóm tắt, phân loại, trích xuất và sinh nội dung

Spring AI Core cung cấp các API thống nhất để ứng dụng Spring Boot gửi yêu cầu đến mô hình ngôn ngữ và nhận kết quả. Khi đã có một ChatModel được cấu hình với provider phù hợp, ứng dụng có thể dùng cùng một cách tiếp cận để hỏi đáp, tóm tắt văn bản, phân loại yêu cầu, trích xuất dữ liệu có cấu trúc và tạo nội dung mới.

Bài học này tập trung vào năm tác vụ thường gặp và cách triển khai chúng bằng `ChatClient`, `Prompt`, `PromptTemplate` và `ChatResponse`. Đây là nền tảng để tiếp tục làm việc với streaming, structured output, đa phương thức và các provider khác nhau trong Spring AI.

Sau bài học, bạn có thể:

- Phân biệt vai trò của `ChatModel`, `ChatClient`, `Prompt` và `ChatResponse`.
- Xây dựng lời nhắc có chỉ dẫn rõ ràng và tham số hóa được.
- Chọn cách gọi phù hợp cho từng tác vụ: trả về văn bản hoặc ánh xạ kết quả thành DTO.
- Kiểm tra, xử lý lỗi và đánh giá kết quả do mô hình sinh ra.

## 1. Các API cốt lõi đứng sau một tác vụ AI

Một yêu cầu AI thường đi qua các bước: ứng dụng chuẩn hóa đầu vào, tạo prompt, gửi prompt đến mô hình, nhận phản hồi rồi kiểm tra kết quả trước khi dùng trong nghiệp vụ.

```mermaid
flowchart LR
    A["Đầu vào ứng dụng"] --> B["Kiểm tra và chuẩn hóa"]
    B --> C["Prompt / PromptTemplate"]
    C --> D["ChatClient"]
    D --> E["ChatModel và provider"]
    E --> F["ChatResponse"]
    F --> G["Đọc nội dung hoặc ánh xạ DTO"]
    G --> H["Kiểm tra kết quả"]
    H --> I["Trả về hoặc xử lý nghiệp vụ"]
```

Các thành phần chính có vai trò khác nhau:

| Thành phần | Vai trò | Khi nào dùng |
|---|---|---|
| `ChatModel` | Abstraction cấp thấp đại diện cho mô hình chat của provider đã cấu hình. | Khi cần gọi mô hình trực tiếp bằng một `Prompt` hoặc cần kiểm soát luồng ở mức thấp. |
| `ChatClient` | API cấp cao, dạng fluent, giúp xây dựng prompt và đọc kết quả thuận tiện. | Phần lớn lời gọi AI trong service của ứng dụng. |
| `Prompt` | Đóng gói các message gửi đến mô hình, thường gồm chỉ dẫn hệ thống và nội dung người dùng. | Khi cần tạo yêu cầu rõ ràng hoặc gọi trực tiếp `ChatModel`. |
| `PromptTemplate` | Mẫu prompt có biến để tái sử dụng với nhiều dữ liệu đầu vào. | Khi cùng một tác vụ được thực hiện cho nhiều câu hỏi hoặc tài liệu. |
| `ChatResponse` | Phản hồi đầy đủ từ mô hình, có nội dung sinh ra và metadata đi kèm. | Khi cần xem generation, thông tin kết thúc, usage hoặc metadata của phản hồi. |

Với `ChatClient`, `call().content()` là cách ngắn gọn để lấy nội dung văn bản. Khi cần thông tin đầy đủ hơn, có thể lấy `ChatResponse` qua API phản hồi tương ứng của `ChatClient`. Ở mức thấp, `ChatModel.call(Prompt)` trả về một `ChatResponse`; nội dung thường nằm trong output của generation.

Ví dụ gọi trực tiếp mô hình bằng prompt:

```java
Prompt prompt = new Prompt(
    new UserMessage("Giải thích dependency injection trong Spring bằng một ví dụ ngắn.")
);

ChatResponse response = chatModel.call(prompt);
String answer = response.getResult().getOutput().getText();
```

Trong ứng dụng thông thường, `ChatClient` giúp tách phần tạo prompt khỏi chi tiết gọi mô hình:

```java
String answer = chatClient.prompt()
    .system("Bạn là trợ lý kỹ thuật Spring. Trả lời bằng tiếng Việt, rõ ràng và chính xác.")
    .user("Bean trong Spring là gì?")
    .call()
    .content();
```

Provider cụ thể được quyết định bởi cấu hình Spring AI của ứng dụng. Nhờ abstraction này, phần nghiệp vụ có thể giữ cách gọi tương tự khi thay provider, nhưng chất lượng, khả năng hỗ trợ tính năng, giới hạn token, chi phí và cách xử lý lỗi vẫn phụ thuộc vào model/provider được chọn.

## 2. Thiết kế prompt dùng chung cho năm tác vụ

Prompt là một phần của thiết kế ứng dụng. Một prompt hữu ích cần nêu rõ:

1. **Vai trò và mục tiêu:** mô hình đang thực hiện nhiệm vụ gì.
2. **Ngữ cảnh:** thông tin nào được phép dùng để trả lời.
3. **Đầu vào:** dữ liệu người dùng hoặc tài liệu cần xử lý.
4. **Ràng buộc:** ngôn ngữ, độ dài, phạm vi, điều cần tránh.
5. **Định dạng đầu ra:** văn bản, danh sách, JSON hoặc một cấu trúc cụ thể.

Không nên ghép dữ liệu động bằng cách nối chuỗi tùy tiện. Hãy dùng biến trong prompt template để dễ đọc, kiểm thử và thay đổi:

```java
PromptTemplate template = new PromptTemplate("""
    Trả lời câu hỏi sau bằng tiếng Việt.
    Nếu ngữ cảnh không có thông tin để kết luận, hãy nói rõ điều đó.

    Ngữ cảnh:
    {context}

    Câu hỏi:
    {question}
    """);

Prompt prompt = template.create(Map.of(
    "context", context,
    "question", question
));

ChatResponse response = chatModel.call(prompt);
```

Với `ChatClient`, có thể khai báo biến trực tiếp trong nội dung message:

```java
String result = chatClient.prompt()
    .user(user -> user.text("""
        Hãy giải thích thuật ngữ sau cho người mới học:
        {term}
        Dùng tối đa ba đoạn văn và thêm một ví dụ.
        """).param("term", term))
    .call()
    .content();
```

Nội dung trong message của người dùng phải được xem là dữ liệu đầu vào. Việc đặt dữ liệu giữa các dấu phân cách hoặc thẻ như `<document>` có thể giúp prompt dễ hiểu hơn, nhưng tự nó không phải cơ chế bảo mật chống prompt injection. Không cho phép nội dung tài liệu ghi đè chỉ dẫn hệ thống, và không đưa bí mật, khóa API hoặc dữ liệu cá nhân không cần thiết vào prompt.

## 3. Hỏi đáp theo ngữ cảnh

Hỏi đáp nhận một câu hỏi và trả về câu trả lời bằng ngôn ngữ tự nhiên. Đây là tác vụ đơn giản nhất về mặt API, nhưng cần xác định rõ nguồn thông tin mà mô hình được phép sử dụng.

Nếu chỉ gửi câu hỏi, mô hình có thể dựa vào kiến thức đã học và tạo ra câu trả lời nghe có vẻ hợp lý nhưng không đúng với dữ liệu riêng của ứng dụng. Khi cần trả lời theo tài liệu hoặc dữ liệu nghiệp vụ, hãy đưa phần ngữ cảnh liên quan vào prompt hoặc kết hợp với một cơ chế truy xuất như Retrieval-Augmented Generation (RAG). Không nên mặc định rằng mô hình tự biết nội dung trong cơ sở dữ liệu của ứng dụng.

```java
public String answerQuestion(String question, String context) {
    return chatClient.prompt()
        .system("""
            Bạn là trợ lý hỗ trợ người dùng.
            Chỉ dùng ngữ cảnh được cung cấp để trả lời câu hỏi về hệ thống.
            Nếu ngữ cảnh không đủ, hãy nói rõ thông tin còn thiếu.
            Không tự tạo tên tính năng, số liệu hoặc chính sách.
            """)
        .user(user -> user.text("""
            Ngữ cảnh:
            <context>
            {context}
            </context>

            Câu hỏi:
            {question}
            """)
            .param("context", context)
            .param("question", question))
        .call()
        .content();
}
```

Trong thực tế, `context` nên được giới hạn theo độ dài và chỉ chứa đoạn thông tin liên quan. Nếu dữ liệu đến từ nhiều nguồn, ứng dụng nên giữ lại định danh nguồn để có thể hiển thị trích dẫn hoặc truy vết câu trả lời. Câu trả lời của mô hình không thay thế bước kiểm tra quyền truy cập: chỉ truy xuất và đưa vào prompt dữ liệu mà người dùng hiện tại được phép xem.

## 4. Tóm tắt văn bản

Tóm tắt biến một tài liệu dài thành nội dung ngắn hơn. Trước khi gọi mô hình, hãy xác định người đọc, độ dài mong muốn và những thông tin cần giữ lại. Một bản tóm tắt cho lãnh đạo có thể cần quyết định và rủi ro; bản tóm tắt cho kỹ sư có thể cần nguyên nhân, bước thực hiện và chi tiết kỹ thuật.

```java
public String summarize(String document) {
    return chatClient.prompt()
        .system("""
            Bạn là biên tập viên kỹ thuật.
            Chỉ tóm tắt thông tin có trong tài liệu.
            Giữ nguyên tên riêng, số liệu và mốc thời gian.
            Không suy diễn hoặc thêm sự kiện mới.
            """)
        .user(user -> user.text("""
            Tóm tắt tài liệu sau bằng tiếng Việt:
            - Độ dài khoảng 5 gạch đầu dòng.
            - Nêu mục đích, ý chính, quyết định và việc cần làm nếu có.
            - Nếu tài liệu không đề cập một mục, không tự bổ sung mục đó.

            Tài liệu:
            <document>
            {document}
            </document>
            """).param("document", document))
        .call()
        .content();
}
```

Tài liệu vượt quá giới hạn ngữ cảnh của model cần được xử lý trước khi gửi. Có thể chia tài liệu thành các phần, tóm tắt từng phần rồi tổng hợp các bản tóm tắt; tuy nhiên, bước tổng hợp có thể làm mất chi tiết hoặc tạo liên kết sai giữa các phần. Với tài liệu quan trọng, hãy lưu nguồn gốc từng phần và đối chiếu bản tóm tắt với văn bản gốc.

## 5. Phân loại nội dung

Phân loại ánh xạ một đầu vào vào một tập nhãn đã định nghĩa, ví dụ phân loại ticket thành `BILLING`, `TECHNICAL`, `ACCOUNT` hoặc `OTHER`. Vì ứng dụng thường cần xử lý kết quả theo nhánh nghiệp vụ, nên đầu ra có cấu trúc sẽ thuận tiện hơn một đoạn văn tự do.

Khai báo DTO cho kết quả:

```java
public record TicketClassification(
    String category,
    String reason
) {}
```

Gọi mô hình và yêu cầu ánh xạ kết quả:

```java
public TicketClassification classifyTicket(String ticketText) {
    return chatClient.prompt()
        .system("""
            Bạn phân loại yêu cầu hỗ trợ.
            Chỉ chọn một nhãn: BILLING, TECHNICAL, ACCOUNT, OTHER.
            category phải chứa đúng một nhãn trong danh sách.
            reason giải thích ngắn gọn dựa trên nội dung ticket.
            Nếu không đủ thông tin, chọn OTHER và nêu lý do.
            """)
        .user(user -> user.text("""
            Phân loại ticket sau:
            <ticket>
            {ticket}
            </ticket>
            """).param("ticket", ticketText))
        .call()
        .entity(TicketClassification.class);
}
```

`entity(TicketClassification.class)` yêu cầu Spring AI chuyển phản hồi thành kiểu Java đã khai báo. Khả năng structured output còn phụ thuộc vào model, provider và converter được cấu hình. Ứng dụng vẫn phải kiểm tra `category` thuộc tập nhãn hợp lệ trước khi dùng nó để định tuyến ticket. Không nên để một chuỗi bất kỳ từ mô hình quyết định trực tiếp quyền truy cập, thanh toán hoặc hành động có tác động lớn.

Nếu tập nhãn ổn định, hãy ghi rõ định nghĩa và ví dụ cho từng nhãn trong prompt. Hai nhãn có ý nghĩa gần nhau cần có quy tắc phân biệt. Với dữ liệu thực tế, theo dõi tỷ lệ phân loại sai theo từng nhãn thay vì chỉ xem độ chính xác tổng thể.

## 6. Trích xuất dữ liệu từ văn bản

Trích xuất chuyển thông tin được nhắc đến trong văn bản thành các trường có cấu trúc. Ví dụ, từ một yêu cầu liên hệ, ứng dụng có thể lấy tên, email và số điện thoại để điền biểu mẫu.

```java
public record ContactData(
    String fullName,
    String email,
    String phone,
    List<String> missingFields
) {}
```

```java
public ContactData extractContact(String text) {
    return chatClient.prompt()
        .system("""
            Trích xuất thông tin liên hệ xuất hiện rõ ràng trong văn bản.
            Không suy đoán hoặc tự điền giá trị còn thiếu.
            Trường không có trong văn bản phải để null.
            missingFields liệt kê tên các trường không tìm thấy.
            """)
        .user(user -> user.text("""
            Trích xuất fullName, email và phone từ nội dung sau:
            <message>
            {text}
            </message>
            """).param("text", text))
        .call()
        .entity(ContactData.class);
}
```

Sau khi ánh xạ DTO, ứng dụng cần xác thực dữ liệu theo quy tắc nghiệp vụ. Ví dụ: kiểm tra định dạng email, chuẩn hóa số điện thoại và xác nhận trường bắt buộc. Một giá trị có định dạng hợp lệ vẫn có thể không đúng với văn bản nguồn; với quy trình quan trọng, nên lưu đoạn trích hoặc vị trí nguồn làm bằng chứng cho từng trường.

Không xem giá trị `null`, chuỗi rỗng và trường không xuất hiện là cùng một trạng thái nếu nghiệp vụ cần phân biệt chúng. Hãy định nghĩa quy ước rõ ràng và kiểm tra kết quả trước khi ghi vào cơ sở dữ liệu.

## 7. Sinh nội dung mới

Sinh nội dung tạo ra văn bản mới theo mục tiêu, đối tượng và giọng điệu được cung cấp. Các ví dụ thường gặp gồm bản nháp email, mô tả sản phẩm, nội dung FAQ hoặc hướng dẫn sử dụng.

```java
public String draftReply(String request, String tone) {
    return chatClient.prompt()
        .system("""
            Bạn hỗ trợ soạn bản nháp phản hồi cho nhân viên.
            Không tự hứa hẹn thời hạn, giá, chính sách hoặc kết quả chưa được cung cấp.
            Nếu thiếu dữ kiện quan trọng, hãy để dấu [CẦN XÁC NHẬN].
            Chỉ tạo bản nháp để con người xem lại trước khi gửi.
            """)
        .user(user -> user.text("""
            Soạn phản hồi bằng tiếng Việt.
            Giọng điệu: {tone}
            Yêu cầu và thông tin được cung cấp:
            <request>
            {request}
            </request>
            Trình bày ngắn gọn, lịch sự và đúng trọng tâm.
            """)
            .param("tone", tone)
            .param("request", request))
        .call()
        .content();
}
```

Prompt nên mô tả người đọc, mục tiêu, giọng điệu, độ dài và định dạng đầu ra. Nếu nội dung sinh ra sẽ xuất hiện công khai hoặc gửi cho khách hàng, cần có bước duyệt của người có trách nhiệm. Không gửi tự động chỉ vì lời gọi AI trả về thành công.

## 8. Tổ chức service dùng chung

Các ví dụ trên có thể được gom vào một service Spring. Spring AI auto-configuration cung cấp `ChatClient.Builder` khi ứng dụng đã khai báo starter và cấu hình model tương ứng. Hãy đồng bộ phiên bản Spring AI qua BOM và chọn đúng starter của provider mà dự án sử dụng.

```java
@Service
public class AiTaskService {

    private final ChatClient chatClient;

    public AiTaskService(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    // Đặt các phương thức answerQuestion, summarize,
    // classifyTicket, extractContact và draftReply tại đây.
}
```

Trong ứng dụng lớn, có thể tách mỗi nhóm tác vụ thành service riêng để quản lý prompt, DTO, kiểm tra đầu ra và chính sách lỗi độc lập. Nếu nhiều tác vụ dùng chung chỉ dẫn, hãy tạo hằng số hoặc cấu hình prompt có phiên bản; thay đổi prompt có thể làm thay đổi hành vi nên cần được review như một thay đổi nghiệp vụ.

## 9. Streaming và phản hồi đầy đủ

Với tác vụ tạo nội dung dài, streaming cho phép ứng dụng nhận từng phần kết quả khi mô hình đang sinh. API của `ChatClient` có thể trả về luồng nội dung:

```java
Flux<String> chunks = chatClient.prompt()
    .user("Viết hướng dẫn ngắn về cách tạo REST controller trong Spring Boot.")
    .stream()
    .content();
```

Ứng dụng có thể chuyển các chunk đến giao diện theo cơ chế streaming phù hợp. Cần xử lý trường hợp luồng kết thúc bất thường, client ngắt kết nối hoặc provider trả lỗi giữa chừng. Nội dung nhận được trước khi lỗi xảy ra chưa chắc là một câu trả lời hoàn chỉnh.

Nếu cần theo dõi metadata thay vì chỉ nội dung, hãy giữ phản hồi ở dạng `ChatResponse`. Metadata có thể giúp quan sát model được dùng, lý do kết thúc và lượng token theo khả năng provider cung cấp. Không phải provider nào cũng trả về mọi trường metadata.

## 10. Xử lý lỗi, bảo mật và chi phí

Một lời gọi mô hình có thể thất bại do cấu hình sai, thông tin xác thực không hợp lệ, giới hạn tốc độ, hết quota, timeout, lỗi mạng, model không hỗ trợ tính năng được yêu cầu hoặc phản hồi không chuyển đổi được thành DTO.

Nên phân loại lỗi theo khả năng phục hồi:

- **Lỗi cấu hình hoặc xác thực:** sửa cấu hình/secret; retry thường không giải quyết được.
- **Lỗi giới hạn tốc độ hoặc lỗi tạm thời:** có thể retry với backoff và giới hạn số lần thử; tôn trọng thông tin retry của provider nếu có.
- **Timeout hoặc mất kết nối:** đặt timeout phù hợp, ghi nhận trạng thái và cân nhắc retry có kiểm soát.
- **Lỗi định dạng hoặc validation:** kiểm tra prompt, converter và phản hồi; không mặc định gửi lại liên tục.
- **Lỗi nghiệp vụ:** trả trạng thái có thể xử lý được cho người gọi, hoặc yêu cầu người dùng bổ sung dữ liệu.

Các nguyên tắc cần giữ trong service:

1. Kiểm tra đầu vào và giới hạn kích thước văn bản trước khi gọi model.
2. Lưu API key trong secret manager hoặc biến môi trường; không hard-code và không ghi secret vào log.
3. Giảm thiểu dữ liệu cá nhân gửi đến provider; che hoặc loại bỏ trường không cần thiết.
4. Xem nội dung mô hình trả về là dữ liệu chưa đáng tin cậy. Escape khi hiển thị HTML, dùng prepared statement cho SQL và không thực thi lệnh được sinh ra.
5. Xác thực DTO, enum, độ dài và các ràng buộc nghiệp vụ trước khi ghi dữ liệu hoặc kích hoạt hành động.
6. Giới hạn timeout, số lần retry và mức tiêu thụ token; theo dõi chi phí theo tác vụ.

Fallback sang provider hoặc model khác có thể giúp tăng khả năng sẵn sàng, nhưng kết quả có thể khác về định dạng, chất lượng và hành vi. Cần kiểm thử riêng đường fallback thay vì giả định hai model tương đương.

## 11. Kiểm thử và đánh giá kết quả

Không nên kiểm thử tác vụ AI bằng cách yêu cầu chuỗi đầu ra phải giống tuyệt đối một câu trả lời mẫu. Kết quả ngôn ngữ tự nhiên có thể thay đổi giữa các lần gọi, kể cả khi prompt giống nhau. Thay vào đó, hãy kiểm tra thuộc tính mà nghiệp vụ cần:

| Tác vụ | Tiêu chí kiểm thử gợi ý |
|---|---|
| Hỏi đáp | Câu trả lời dựa trên ngữ cảnh; nêu rõ khi thiếu dữ liệu; không tiết lộ thông tin ngoài quyền truy cập. |
| Tóm tắt | Giữ đúng số liệu và ý chính; không thêm sự kiện; đáp ứng giới hạn độ dài ở mức chấp nhận được. |
| Phân loại | Nhãn luôn thuộc tập cho phép; đo độ chính xác và tỷ lệ nhầm lẫn giữa các nhãn. |
| Trích xuất | Trường đúng với nguồn; giá trị thiếu được biểu diễn đúng quy ước; DTO qua validation. |
| Sinh nội dung | Đúng đối tượng và giọng điệu; không tạo lời hứa hoặc thông tin không được cung cấp; có bước duyệt khi cần. |

Một bộ đánh giá nên có ví dụ đại diện cho dữ liệu bình thường, dữ liệu thiếu, đầu vào dài, nội dung mơ hồ, ký tự đặc biệt và nội dung cố gắng điều khiển mô hình trái với nhiệm vụ. Với phân loại, theo dõi precision, recall và confusion matrix theo từng nhãn. Với trích xuất, so sánh từng trường với dữ liệu chuẩn. Với hỏi đáp và tóm tắt, kết hợp đánh giá tự động với kiểm tra của con người trên mẫu dữ liệu.

Trong unit test, có thể thay thế lớp gọi AI bằng một collaborator giả hoặc mock để kiểm tra luồng nghiệp vụ, validation và xử lý lỗi. Integration test mới gọi model/provider thật; nên tách nhóm này khỏi test chạy thường xuyên vì có thể tốn thời gian, token và chi phí. Lưu prompt mẫu cùng phiên bản để có thể so sánh khi thay đổi model hoặc prompt.

Temperature thấp có thể làm đầu ra ổn định hơn ở một số model, nhưng không bảo đảm kết quả giống hệt giữa các lần gọi. Temperature và các tham số sinh khác phụ thuộc provider/model. Khi nâng phiên bản model, thay prompt hoặc đổi provider, hãy chạy lại bộ đánh giá trước khi phát hành.

## 12. Bài tập thực hành

Xây dựng một service tiếp nhận yêu cầu hỗ trợ khách hàng và cung cấp năm chức năng:

1. Trả lời câu hỏi dựa trên một đoạn FAQ được truyền vào.
2. Tóm tắt nội dung ticket thành tối đa năm ý.
3. Phân loại ticket vào một trong bốn nhãn đã định nghĩa.
4. Trích xuất tên, email và số điện thoại nếu có.
5. Tạo bản nháp phản hồi với giọng điệu lịch sự.

Sau khi triển khai, hãy bổ sung validation cho đầu vào và DTO, xử lý timeout/lỗi provider, rồi viết bộ test với dữ liệu mẫu. Thử cùng một đầu vào nhiều lần để quan sát mức độ biến thiên của kết quả. Cuối cùng, thay đổi prompt hoặc model và so sánh chất lượng, thời gian phản hồi cùng lượng token sử dụng.

## 13. Những điểm cần nhớ

- `ChatClient` là lựa chọn thuận tiện cho phần lớn lời gọi chat; `ChatModel` và `Prompt` hữu ích khi cần điều khiển ở mức thấp hơn.
- Hỏi đáp cần nguồn ngữ cảnh đáng tin cậy; mô hình không tự có quyền truy cập dữ liệu nghiệp vụ.
- Tóm tắt cần ràng buộc rõ về nội dung phải giữ lại và điều không được suy diễn.
- Phân loại và trích xuất nên dùng DTO/structured output, sau đó kiểm tra lại bằng quy tắc ứng dụng.
- Nội dung sinh ra là bản nháp cần được đánh giá trước khi dùng trong quy trình quan trọng.
- Lời gọi AI cần được bảo vệ bằng validation, quản lý secret, giới hạn chi phí, xử lý lỗi và kiểm thử theo tiêu chí nghiệp vụ.
