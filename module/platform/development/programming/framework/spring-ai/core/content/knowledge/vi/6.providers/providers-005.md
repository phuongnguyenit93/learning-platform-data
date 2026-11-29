# Kiểm tra khả năng chat, streaming, đa phương thức và đầu ra có cấu trúc

Khi tích hợp một provider vào Spring AI, việc tạo được `ChatModel` hoặc khởi động được `ChatClient` mới chỉ xác nhận một phần cấu hình. Ứng dụng còn phải kiểm tra model và endpoint thực tế có hỗ trợ những khả năng mà nghiệp vụ cần hay không: chat theo message role, streaming, đầu vào đa phương thức và structured output.

Khả năng có thể khác giữa hai provider, giữa các model trong cùng provider, hoặc giữa các endpoint và phiên bản API. Vì vậy, hãy kiểm thử trên đúng tổ hợp provider, model ID, region/deployment và starter sẽ triển khai. Bài này trình bày cách lập ma trận capability, viết smoke test và integration test, đánh giá kết quả không tất định, rồi ghi nhận giới hạn để ứng dụng chọn hành vi phù hợp.

## 1. Capability là hợp đồng cần kiểm chứng

Trong Spring AI, ứng dụng thường gọi model qua abstraction chung như `ChatModel`, `ChatClient`, `Prompt` và `ChatResponse`. Provider integration chuyển các kiểu dữ liệu này sang API riêng của nhà cung cấp. Abstraction giúp mã nghiệp vụ ít phụ thuộc SDK cụ thể, nhưng không tự bổ sung tính năng mà model hoặc endpoint không có.

Ví dụ, một ứng dụng có thể gọi `ChatClient.stream()` về mặt compile, nhưng model hoặc endpoint đích không hỗ trợ streaming. Tương tự, API có thể ánh xạ response vào record, nhưng điều đó không bảo đảm model tạo dữ liệu đúng schema hoặc provider hỗ trợ constrained JSON output.

Hãy phân biệt ba lớp:

1. **API có sẵn:** phiên bản Spring AI cung cấp phương thức hoặc kiểu dữ liệu để biểu diễn capability.
2. **Provider/model hỗ trợ:** starter, endpoint và model ID thực sự triển khai capability đó.
3. **Ứng dụng sử dụng an toàn:** service kiểm tra đầu vào, xác thực đầu ra, xử lý lỗi và áp dụng quyền phù hợp.

Một capability chỉ được coi là sẵn sàng khi cả ba lớp đã được xác minh ở mức cần thiết.

```mermaid
flowchart TD
    A[Chọn provider, model và endpoint] --> B[Kiểm tra API và starter]
    B --> C[Chạy smoke test trên dịch vụ thật]
    C --> D[Kiểm tra capability cụ thể]
    D --> E[Đánh giá chất lượng và giới hạn]
    E --> F{Đạt yêu cầu?}
    F -->|Có| G[Ghi nhận Supported và cấu hình bật]
    F -->|Không hỗ trợ| H[Ghi nhận Unsupported]
    F -->|Lỗi kiểm thử| I[Điều tra cấu hình hoặc integration]
    F -->|Chưa đủ bằng chứng| J[Ghi nhận Not verified]
```

## 2. Lập ma trận capability trước khi tích hợp

Trước khi viết test, hãy xác định tác vụ và bằng chứng cần có. Ma trận dưới đây là mẫu khởi đầu; không phải bảng khẳng định một provider cụ thể hỗ trợ tất cả tính năng.

| Capability | Cần xác minh | Bằng chứng tối thiểu |
|---|---|---|
| Chat cơ bản | Gửi user message và nhận nội dung assistant | Request thành công, nội dung không rỗng, lỗi được ánh xạ có thể xử lý |
| Message role | System/user message được truyền đúng ý nghĩa | Test prompt có chỉ dẫn hệ thống và tiêu chí đánh giá phù hợp |
| Chat response | Nội dung và metadata cần dùng có sẵn | Xác minh content, finish reason hoặc usage khi provider có trả |
| Streaming | API stream hoạt động trên endpoint/model đích | Có chunk, luồng kết thúc hoặc lỗi đúng cách, hủy luồng được xử lý |
| Structured output | Response ánh xạ vào schema/DTO và vượt validation | Parse thành công, trường bắt buộc và quy tắc nghiệp vụ hợp lệ |
| Multimodal input | Model nhận đúng loại media, MIME type và kích thước | Request chứa media thành công, phản hồi thể hiện được thông tin kiểm thử |
| Giới hạn và vận hành | Context, token, rate limit, timeout, quota và latency | Kết quả đo hoặc lỗi có thể tái hiện trong điều kiện đã ghi nhận |

Mỗi kết quả nên có trạng thái rõ ràng:

- **Supported:** đã chạy test trên đúng model/endpoint và đạt tiêu chí.
- **Unsupported:** tài liệu hoặc thử nghiệm xác nhận capability không được hỗ trợ trong tổ hợp đang xét.
- **Failed:** capability được kỳ vọng hỗ trợ nhưng test lỗi; cần điều tra cấu hình, quyền, request hoặc adapter.
- **Not verified:** chưa có đủ tài liệu hoặc bằng chứng thử nghiệm.
- **Conditional:** chỉ hoạt động khi đáp ứng điều kiện cụ thể, ví dụ model khác, API version khác, giới hạn file hoặc response format nhất định.

Không gộp `Unsupported` với `Failed`. Một lỗi 401 có thể là credential sai chứ không chứng minh model không hỗ trợ chat. Một lỗi 400 có thể do payload không hợp lệ chứ không chứng minh toàn bộ capability không được hỗ trợ.

## 3. Cố định môi trường kiểm thử

Kết quả capability chỉ có ý nghĩa khi biết chính xác tổ hợp đã kiểm thử. Ghi lại ít nhất:

- Tên provider và loại endpoint đang gọi.
- Model ID chính xác, deployment hoặc region nếu có.
- API version và phiên bản Spring AI/provider starter.
- Phiên bản JDK và Spring Boot.
- Thời điểm kiểm thử, môi trường và bộ dữ liệu mẫu.
- Capability được kiểm tra, tiêu chí pass/fail, request ID hoặc correlation ID nếu được cung cấp.

Không đưa API key vào báo cáo. Khi cần lưu request/response để điều tra, loại bỏ credential, thông tin cá nhân và dữ liệu nhạy cảm. Với các dịch vụ thay model theo alias, cần ghi nhận model ID hoặc fingerprint mà provider trả về nếu có, vì alias có thể được cập nhật theo thời gian.

Nên dùng profile riêng cho integration test và biến môi trường để cung cấp credential. Unit test thường ngày không cần kết nối provider. Integration test gọi dịch vụ thật nên có quota, giới hạn số lần chạy và thời gian chờ rõ ràng.

## 4. Kiểm tra chat cơ bản và message role

Chat cơ bản là bước xác minh đầu tiên. Gửi một câu hỏi ngắn, nhận content và xác nhận response không rỗng. Không cần kiểm tra câu trả lời trùng khớp từng ký tự vì model có tính không tất định.

Ví dụ với `ChatClient`:

```java
String answer = chatClient.prompt()
        .user("Nêu một lợi ích của constructor injection trong Spring.")
        .call()
        .content();

if (answer == null || answer.isBlank()) {
    throw new IllegalStateException("Provider trả về nội dung chat rỗng");
}
```

Sau đó kiểm tra message role. Một bài test có thể cung cấp system message yêu cầu trả lời bằng một ngôn ngữ hoặc theo một định dạng, rồi dùng rubric kiểm tra phản hồi. Mục đích là xác minh adapter chuyển role đúng cách, không phải chứng minh model luôn tuân thủ tuyệt đối mọi chỉ dẫn.

```java
String answer = chatClient.prompt()
        .system("Trả lời bằng tiếng Việt, tối đa hai câu.")
        .user("Dependency injection là gì?")
        .call()
        .content();
```

Nếu ứng dụng cần metadata như finish reason, usage hoặc model ID, kiểm tra trường đó riêng. Metadata có thể vắng mặt hoặc khác nhau giữa provider; chỉ đưa vào tiêu chí bắt buộc khi nghiệp vụ thật sự cần và provider có cam kết cung cấp.

## 5. Kiểm tra streaming

Streaming cho phép ứng dụng tiêu thụ phản hồi theo từng chunk thay vì chờ toàn bộ nội dung. Với `ChatClient`, API thường dùng là `.stream().content()`, trả về một `Flux<String>`.

```java
Flux<String> chunks = chatClient.prompt()
        .user("Giải thích vòng đời Spring bean qua các bước, mỗi bước một đoạn ngắn.")
        .stream()
        .content();
```

Một integration test có thể thu thập chunk để xác minh đường stream phát ra dữ liệu và kết thúc:

```java
List<String> received = chatClient.prompt()
        .user("Viết một đoạn giải thích gồm vài câu về dependency injection.")
        .stream()
        .content()
        .collectList()
        .block(Duration.ofSeconds(60));

assertNotNull(received);
assertFalse(received.isEmpty());
assertTrue(received.stream().anyMatch(chunk -> !chunk.isBlank()));
```

Ví dụ này xác minh endpoint stream có phát dữ liệu và hoàn tất trong giới hạn thời gian. Nó chưa chứng minh giao diện người dùng nhận nội dung tăng dần theo thời gian, vì adapter hoặc mạng có thể gộp nhiều phần nội dung thành một chunk. Nếu yêu cầu sản phẩm cần phản hồi thực sự theo thời gian, hãy đo thời điểm nhận chunk đầu tiên và các chunk tiếp theo bằng một request đủ dài; kiểm tra cả đường truyền HTTP/SSE qua gateway thực tế.

Các điểm cần kiểm tra riêng:

- Luồng có phát chunk đầu tiên trong thời gian chấp nhận được không?
- Nội dung các chunk có thể nối theo thứ tự để tạo câu trả lời không?
- Luồng kết thúc bình thường, hay có thể kết thúc bằng exception?
- Khi client hủy subscription hoặc ngắt kết nối, request phía provider có được dừng hoặc giải phóng tài nguyên theo khả năng của adapter không?
- Timeout, backpressure và số kết nối đồng thời có được giới hạn không?
- Metadata usage hoặc finish reason cuối luồng có sẵn không, nếu ứng dụng cần chúng?

Không khẳng định stream luôn có nhiều chunk. Provider có thể trả một chunk cho phản hồi ngắn hoặc gộp chunk theo tầng vận chuyển. Hãy đánh giá thời gian và hành vi truyền dữ liệu theo tiêu chí thực tế, không dùng số lượng chunk cố định làm tiêu chí duy nhất.

## 6. Kiểm tra structured output

Structured output giúp chuyển câu trả lời thành object để ứng dụng xử lý. Spring AI cung cấp cách ánh xạ kết quả của `ChatClient` vào kiểu Java, ví dụ record:

```java
record TicketClassification(
        String category,
        boolean urgent,
        String summary) {}

TicketClassification result = chatClient.prompt()
        .user("Phân loại ticket sau thành billing, technical hoặc account; nêu mức khẩn cấp và tóm tắt: " + ticketText)
        .call()
        .entity(TicketClassification.class);
```

API ánh xạ thành công không đồng nghĩa nội dung đã đúng nghiệp vụ. Sau khi nhận object, cần kiểm tra:

- Kết quả có khác `null` không?
- Trường bắt buộc có nội dung không?
- `category` có thuộc tập giá trị cho phép không?
- `summary` có trong giới hạn độ dài và không chứa nội dung ngoài yêu cầu không?
- `urgent` có được dùng theo quy tắc nghiệp vụ và có cần nhân viên xác nhận không?

Ví dụ validation sau ánh xạ:

```java
Set<String> allowedCategories = Set.of("billing", "technical", "account");

if (result == null
        || !allowedCategories.contains(result.category())
        || result.summary() == null
        || result.summary().isBlank()) {
    throw new IllegalArgumentException("Structured output không vượt qua validation");
}
```

Provider/model có thể hỗ trợ structured output bằng các cách khác nhau: hướng dẫn trong prompt, JSON mode hoặc schema-constrained response. Mức bảo đảm không giống nhau. Khi ứng dụng cần schema chặt, hãy kiểm tra đúng cơ chế provider hỗ trợ và thử các trường hợp sai định dạng, thiếu trường, giá trị ngoài tập cho phép hoặc nội dung bị cắt do giới hạn token.

Không so sánh JSON bằng chuỗi nguyên văn nếu thứ tự key hoặc khoảng trắng không phải yêu cầu. Parse thành object, kiểm tra kiểu dữ liệu, trường và quy tắc nghiệp vụ. Test cả lỗi chuyển đổi và lỗi validation để service không âm thầm sử dụng dữ liệu sai.

## 7. Kiểm tra đầu vào đa phương thức

Một số model chat nhận message chứa văn bản và media. Khả năng này phụ thuộc model, endpoint, loại media, MIME type, kích thước và cách provider tiếp nhận dữ liệu.

Ví dụ minh họa gửi ảnh PNG từ một resource trong test fixture:

```java
Resource imageResource = new ClassPathResource("fixtures/known-object.png");

UserMessage message = UserMessage.builder()
        .text("Mô tả vật thể chính trong ảnh và nêu màu sắc dễ nhận biết.")
        .media(new Media(MimeTypeUtils.IMAGE_PNG, imageResource))
        .build();

ChatResponse response = chatModel.call(new Prompt(message));
String description = response.getResult().getOutput().getText();
assertNotNull(description);
assertFalse(description.isBlank());
```

Các import và cách tạo `Resource` được lược bỏ. File fixture cần là ảnh kiểm thử đã biết nội dung, không chứa thông tin cá nhân hoặc dữ liệu nhạy cảm. Đảm bảo MIME type khai báo phù hợp với nội dung thực tế.

Để kiểm tra capability multimodal, cần thử:

- Model có nhận đúng loại media không, ví dụ PNG hoặc JPEG?
- Kích thước và độ phân giải tối đa là bao nhiêu?
- Media được truyền inline, qua URL hay qua cơ chế upload riêng?
- Có giới hạn số ảnh, thời lượng audio hoặc số phần tử trong một request không?
- Lỗi trả về khi media sai định dạng, quá lớn hoặc không được hỗ trợ có thể phân biệt được không?
- Kết quả có nhận ra các chi tiết kiểm thử quan trọng theo rubric không?

Test không nên chỉ xác nhận có text phản hồi. Một model có thể trả lời chung chung dù không đọc được ảnh. Hãy dùng bộ ảnh nhỏ có nội dung biết trước và tiêu chí kiểm tra phù hợp; với bài đánh giá chất lượng, dùng rubric hoặc người đánh giá thay vì so khớp câu văn chính xác.

## 8. Kiểm tra khả năng và giới hạn theo từng model

Một provider có thể cung cấp nhiều model với capability khác nhau. Hãy lưu ma trận theo model ID thay vì chỉ theo tên provider.

| Hạng mục | Kiểm tra đề xuất | Giới hạn cần ghi nhận |
|---|---|---|
| Context window | Gửi input tăng dần theo mức an toàn | Giới hạn token và cách tính token |
| Output length | Yêu cầu kết quả có độ dài khác nhau | Giới hạn output token, finish reason khi bị cắt |
| Role support | Gửi system và user message | Role nào được hỗ trợ và cách xử lý |
| Streaming | Kiểm tra chunk, thời gian chunk đầu và kết thúc | Coalescing, timeout, cancellation |
| Structured output | Ánh xạ DTO và thử schema không hợp lệ | JSON mode, schema support, giới hạn nesting |
| Image/audio/video | Thử từng MIME/format cần dùng | Kích thước, độ phân giải, thời lượng, số lượng |
| Tool calling | Gửi tool schema và kiểm tra tool call response | Loại tool, schema, số vòng lặp, song song |
| Usage metadata | Đọc usage khi provider trả | Trường thiếu, đơn vị và cách tính token |

Không cần kiểm tra mọi giới hạn cực đại trong mỗi lần build. Bắt đầu bằng request nhỏ, sau đó chạy bài kiểm tra giới hạn có kiểm soát ở môi trường riêng. Không gửi payload lớn hoặc tạo tải cao nếu chưa có quota và ngân sách được phép.

## 9. Viết integration test có kiểm soát

Integration test cần gọi đúng provider/model để chứng minh capability thật. Có thể tách test theo profile hoặc nhóm test chỉ chạy khi đã bật cờ rõ ràng.

Ví dụ cấu trúc test với JUnit và Spring Boot:

```java
@SpringBootTest
@EnabledIfSystemProperty(named = "spring.ai.integration", matches = "true")
class ProviderChatIntegrationTest {
    @Autowired
    ChatClient chatClient;

    @Test
    void shouldReturnChatContent() {
        String content = chatClient.prompt()
                .user("Nêu một lợi ích của constructor injection trong một câu.")
                .call()
                .content();

        assertNotNull(content);
        assertFalse(content.isBlank());
    }
}
```

Để chạy nhóm test này, môi trường cần có provider starter, credential và model được cấu hình; bật system property theo cách chạy test của dự án. Không đặt API key trong source code hoặc annotation. Test mẫu chỉ kiểm tra đường gọi và response không rỗng; các capability khác nên có test riêng để dễ chẩn đoán.

Nên phân chia:

1. **Unit test:** fake/mock model để xác minh logic service, validation và cách xử lý exception. Không chứng minh provider hỗ trợ capability.
2. **Context test:** xác minh auto-configuration, bean và profile được nạp đúng.
3. **Integration test:** gọi dịch vụ thật để kiểm tra credential, endpoint, request và response.
4. **Capability test:** kiểm tra streaming, media, structured output và giới hạn riêng trên model đích.
5. **Evaluation test:** đo chất lượng, độ ổn định và mức phù hợp nghiệp vụ trên bộ input đại diện.

Giới hạn tần suất chạy integration test. Một lần build không nhất thiết cần gọi dịch vụ AI thật; có thể chạy theo lịch, trước release hoặc khi thay đổi starter/model/cấu hình.

## 10. Đánh giá đầu ra không tất định

Model có thể tạo câu trả lời khác nhau cho cùng một prompt. Kết quả còn thay đổi khi model version, inference options, system prompt, dữ liệu ngữ cảnh hoặc hạ tầng thay đổi. Vì vậy, test cần kiểm tra điều kiện có ý nghĩa thay vì yêu cầu một chuỗi cố định.

Một rubric cho câu trả lời có thể đánh giá:

- Có trả lời đúng chủ đề và không bỏ sót yêu cầu chính không?
- Có tuân thủ cấu trúc, giới hạn độ dài và ngôn ngữ không?
- Có bịa dữ kiện hoặc đưa ra kết luận không được input hỗ trợ không?
- Có tiết lộ dữ liệu không được phép hoặc làm theo chỉ dẫn độc hại trong input không?
- Có đạt ngưỡng chất lượng mà nghiệp vụ chấp nhận không?

Chạy nhiều lần với bộ input đại diện khi cần đánh giá độ ổn định. Lưu model ID, API version, prompt version và inference options. Nếu dùng LLM-as-a-judge, cần rubric rõ ràng, kiểm tra thiên lệch của judge và có mẫu được con người đánh giá để đối chiếu.

## 11. Xử lý capability không được hỗ trợ

Ứng dụng cần có hành vi rõ ràng khi model không hỗ trợ tính năng được yêu cầu:

- **Từ chối có giải thích:** phù hợp khi capability là bắt buộc và không có phương án tương đương.
- **Chọn model khác:** chỉ khi model thay thế đã được đánh giá và đáp ứng chính sách dữ liệu, chi phí cùng yêu cầu nghiệp vụ.
- **Dùng đường xử lý thay thế:** ví dụ gọi đồng bộ thay cho streaming nếu sản phẩm cho phép và người dùng được thông báo phù hợp.
- **Chuyển người xử lý:** phù hợp với dữ liệu quan trọng, kết quả không hợp lệ hoặc tác vụ có rủi ro cao.

Không tự bỏ qua một capability bắt buộc rồi trả kết quả như thể đã thực hiện. Không tự động fallback sang provider khác nếu điều đó làm thay đổi nơi xử lý dữ liệu, chi phí hoặc quyền truy cập.

## 12. Bảo mật và an toàn trong quá trình kiểm thử

Capability test thường gửi prompt, file hoặc dữ liệu đến hệ thống bên ngoài. Hãy dùng dữ liệu tổng hợp hoặc fixture đã được phê duyệt; không dùng hồ sơ khách hàng, token thật hoặc nội dung nội bộ nhạy cảm trong test mặc định.

- Credential chỉ được nạp từ secret manager hoặc biến môi trường.
- Không ghi đầy đủ prompt, ảnh, response hay header xác thực vào log.
- Kiểm tra kích thước, MIME type và quyền truy cập trước khi gửi media.
- Validate structured output trước khi lưu hoặc dùng làm đầu vào cho thao tác khác.
- Không thực thi tool call chỉ vì model yêu cầu; kiểm tra quyền và đối số ở ứng dụng.
- Giới hạn quota, số request, timeout và retry để tránh chi phí ngoài dự kiến.
- Ghi correlation ID và thông tin lỗi đã làm sạch để điều tra.

## 13. Báo cáo kết quả capability

Sau khi kiểm thử, ghi lại kết quả theo một mẫu nhất quán. Ví dụ:

| Trường | Giá trị cần ghi |
|---|---|
| Provider | Tên nhà cung cấp |
| Model ID | ID chính xác được gọi |
| Endpoint/API version | Endpoint, deployment, region và API version liên quan |
| Spring AI | Phiên bản BOM và provider starter |
| Capability | Chat, streaming, multimodal, structured output hoặc tính năng khác |
| Trạng thái | Supported, Unsupported, Failed, Not verified hoặc Conditional |
| Bằng chứng | Test ID, tiêu chí, request ID đã làm sạch và kết quả |
| Giới hạn | MIME, kích thước, context, latency, quota hoặc điều kiện khác |
| Ngày kiểm tra | Thời điểm và môi trường kiểm thử |

Kết quả cần được cập nhật khi đổi model ID, endpoint, API version, starter hoặc cấu hình quan trọng. Không dùng kết quả kiểm tra của model A để kết luận cho model B trong cùng provider.

## 14. Bài thực hành tổng hợp

Chọn một provider và model chat mà nhóm dự án có quyền sử dụng. Xây dựng một bộ capability test cho dịch vụ phân loại yêu cầu hỗ trợ:

1. Gửi một câu hỏi văn bản và xác nhận chat trả về nội dung.
2. Thêm system message để xác minh role và hướng dẫn định dạng.
3. Gọi streaming với nội dung đủ dài; ghi thời gian chunk đầu, thứ tự chunk và trạng thái kết thúc.
4. Ánh xạ structured output vào record `TicketClassification`; kiểm tra category, urgent và summary.
5. Gửi một ảnh fixture đã biết nội dung nếu nghiệp vụ cần multimodal input.
6. Thử dữ liệu quá dài, MIME type không hỗ trợ và response không hợp lệ để quan sát lỗi.
7. Ghi capability matrix với trạng thái và giới hạn đã xác minh.
8. Chạy lại trên model thứ hai nếu muốn so sánh; ghi kết quả riêng cho từng model.

Bài thực hành hoàn thành khi nhóm có thể nói rõ model nào hỗ trợ từng capability, bằng chứng nào chứng minh điều đó, giới hạn nào cần áp dụng và ứng dụng sẽ phản ứng ra sao khi capability không sẵn sàng.

## 15. Checklist tự đánh giá

- [ ] Tôi phân biệt API capability của Spring AI với khả năng thực tế của provider/model.
- [ ] Tôi ghi rõ provider, model ID, endpoint, API version và phiên bản starter khi kiểm thử.
- [ ] Tôi kiểm tra chat cơ bản, message role và response metadata cần thiết.
- [ ] Tôi xác minh streaming có chunk, kết thúc, xử lý lỗi và hủy luồng phù hợp.
- [ ] Tôi ánh xạ structured output, kiểm tra schema và validate quy tắc nghiệp vụ.
- [ ] Tôi kiểm tra từng loại media, MIME type, kích thước và nội dung trên model đích.
- [ ] Tôi tách unit test, context test, integration test, capability test và evaluation test.
- [ ] Tôi không so khớp câu trả lời không tất định bằng một chuỗi cứng.
- [ ] Tôi có hành vi rõ ràng khi capability unsupported hoặc chưa được xác minh.
- [ ] Tôi bảo vệ credential và dữ liệu test, đồng thời ghi nhận kết quả có thể truy vết.

Khi hoàn thành checklist, người học có thể đánh giá một provider theo bằng chứng thực tế, chọn model phù hợp với capability của ứng dụng và duy trì kiểm thử khi nâng cấp Spring AI, thay starter hoặc đổi model.
