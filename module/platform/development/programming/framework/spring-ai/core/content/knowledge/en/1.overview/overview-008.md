# Kiến thức tiên quyết và trình tự học Spring AI Core

Spring AI Core cung cấp các abstraction để ứng dụng Spring Boot gửi thông điệp đến mô hình AI, nhận câu trả lời, xử lý luồng phản hồi và chuyển kết quả thành dữ liệu mà ứng dụng có thể sử dụng. Để học hiệu quả, cần nắm nền tảng Java và Spring Boot trước, sau đó đi từ một lần gọi mô hình đơn giản đến prompt có cấu trúc, streaming, structured output, đa phương thức, lựa chọn provider, bảo mật và kiểm thử.

Bài này xác định kiến thức cần có, giải thích các thành phần cốt lõi và đưa ra lộ trình thực hành theo thứ tự. Các ví dụ dùng API Spring AI phổ biến; tên starter, cấu hình và một số khả năng có thể thay đổi theo phiên bản hoặc provider. Khi tạo dự án, hãy chọn một phiên bản Spring AI tương thích với phiên bản Spring Boot đang dùng và đối chiếu tài liệu đúng phiên bản đó.

## 1. Hiểu phạm vi của Spring AI Core

Spring AI tạo một lớp tích hợp giữa mã nghiệp vụ Spring và API của nhà cung cấp mô hình. Ứng dụng làm việc với các kiểu dữ liệu và interface chung của Spring AI; adapter của provider chuyển yêu cầu sang giao thức riêng của dịch vụ AI.

```mermaid
flowchart LR
    A[Controller hoặc tác vụ nền] --> B[Service nghiệp vụ]
    B --> C[ChatClient hoặc ChatModel]
    C --> D[Prompt và các Message]
    C --> E[Provider adapter]
    E --> F[API của mô hình AI]
    F --> G[ChatResponse hoặc luồng phản hồi]
    G --> B
    B --> H[Kết quả cho ứng dụng]
```

Các thành phần nên học theo vai trò:

| Thành phần | Vai trò | Điều cần hiểu |
|---|---|---|
| `ChatModel` | Interface cấp mô hình để gửi `Prompt` và nhận `ChatResponse`; thường có đường gọi đồng bộ và streaming | Đây là abstraction gần với thao tác của model, hữu ích khi cần kiểm soát request và response rõ ràng |
| `ChatClient` | API fluent cấp ứng dụng để xây dựng prompt, gọi model và lấy nội dung hoặc ánh xạ kết quả | Giúp mã service dễ đọc, dễ kết hợp system message, user message và các bước xử lý |
| `Prompt` | Đóng gói một hay nhiều message cùng các tùy chọn gọi model | Prompt không chỉ là một chuỗi văn bản; vai trò và thứ tự message có ý nghĩa |
| `ChatResponse` | Đại diện cho phản hồi từ model, gồm kết quả sinh và metadata nếu provider cung cấp | Cần biết cách đọc nội dung, trạng thái kết thúc và thông tin sử dụng tài nguyên khi có |
| `ChatOptions` | Chứa các tùy chọn điều khiển lần gọi, chẳng hạn giới hạn đầu ra hoặc tham số lấy mẫu | Một số tùy chọn là chung, một số phụ thuộc model hoặc provider |

`ChatModel` và `ChatClient` bổ trợ cho nhau. `ChatModel` giúp hiểu ranh giới tích hợp và cấu trúc request/response. `ChatClient` thường là điểm bắt đầu thuận tiện cho code nghiệp vụ. Dù dùng API nào, lời gọi cuối cùng vẫn phụ thuộc khả năng, cấu hình và giới hạn của model được chọn.

## 2. Kiến thức tiên quyết

### 2.1. Java và xử lý dữ liệu

Người học nên sử dụng Java ở mức có thể tự viết một service nhỏ và đọc được API generic. Các nội dung cần ôn gồm:

- Lớp, interface, composition, constructor injection và cách tổ chức package.
- Collection, generic, exception, `Optional`, lambda và Stream API.
- Record hoặc POJO, annotation và cách biểu diễn dữ liệu đầu vào/đầu ra.
- JSON serialization/deserialization, đặc biệt là cách Jackson ánh xạ JSON vào object.
- Kiến thức HTTP client ở mức hiểu request, response, header, status code, timeout và lỗi kết nối.

Java record rất hữu ích khi mô tả DTO cho structured output. Tuy nhiên, việc model trả về JSON đúng hình dạng không tự động bảo đảm dữ liệu hợp lệ theo quy tắc nghiệp vụ; ứng dụng vẫn phải kiểm tra các trường và giá trị.

### 2.2. Spring Boot

Spring AI được dùng trong ứng dụng Spring, vì vậy cần hiểu:

- Dependency injection, bean, `@Configuration`, `@Bean` và constructor injection.
- Spring Boot auto-configuration và cách starter đưa bean vào application context.
- Cấu hình qua `application.yml` hoặc `application.properties`, biến môi trường và Spring profiles.
- Cách xây dựng REST controller, service, DTO, validation và xử lý exception.
- Cách chạy ứng dụng, đọc log và cấu hình test bằng Spring Boot Test.

Nếu chưa hiểu auto-configuration, người học dễ nhầm rằng chỉ thêm dependency là mọi provider đều tự hoạt động. Trên thực tế, cần có đúng starter, cấu hình cần thiết và thông tin xác thực cho provider được chọn.

### 2.3. HTTP, dịch vụ bên ngoài và vận hành

Một lần gọi AI thường đi qua mạng đến dịch vụ bên ngoài. Cần biết cách xử lý:

- API key hoặc cơ chế xác thực, HTTPS và cấu hình proxy nếu môi trường yêu cầu.
- Timeout, lỗi DNS/kết nối, HTTP 4xx và 5xx.
- Rate limit, quota, giới hạn kích thước request và chi phí theo mức sử dụng.
- Khác biệt giữa lỗi do request không hợp lệ, lỗi xác thực và lỗi tạm thời của dịch vụ.

Những kiến thức này giúp thiết kế hành vi lỗi có thể dự đoán được. Một request bị từ chối vì thiếu quyền hoặc sai định dạng thường không được giải quyết bằng cách retry liên tục.

### 2.4. Khái niệm cơ bản về mô hình ngôn ngữ

Không cần học sâu machine learning để bắt đầu Spring AI Core, nhưng cần hiểu các khái niệm sau:

- **Token và context window:** văn bản được xử lý theo token; tổng nội dung đầu vào và đầu ra bị giới hạn bởi model.
- **Message role:** system message đặt chỉ dẫn chung, user message chứa yêu cầu hoặc dữ liệu, assistant message biểu diễn nội dung do mô hình tạo ra.
- **Prompt:** cách tổ chức chỉ dẫn và dữ liệu ảnh hưởng mạnh đến kết quả.
- **Temperature và sampling:** tham số sinh có thể làm thay đổi mức độ đa dạng của câu trả lời; đặt giá trị thấp không biến kết quả thành hoàn toàn xác định.
- **Hallucination:** mô hình có thể tạo thông tin nghe hợp lý nhưng không được dữ liệu hỗ trợ.
- **Structured output:** yêu cầu mô hình tạo dữ liệu theo cấu trúc, ví dụ JSON; cần parse và validate trước khi sử dụng.
- **Prompt injection:** nội dung đầu vào không đáng tin có thể tìm cách làm mô hình bỏ qua chỉ dẫn hoặc tiết lộ dữ liệu.

Hãy xem đầu ra mô hình là dữ liệu bên ngoài cần kiểm tra, tương tự dữ liệu nhận từ một API khác.

### 2.5. Reactive và streaming

Để gọi đồng bộ bằng `call()` và đọc toàn bộ câu trả lời, chỉ cần nền tảng Spring Boot và Java ở trên. Khi học streaming, nên biết Reactor và hai kiểu dữ liệu thường gặp là `Mono` và `Flux`:

- `Mono` biểu diễn không hoặc một kết quả.
- `Flux` biểu diễn một chuỗi gồm không hoặc nhiều phần tử theo thời gian.
- Subscriber nhận từng phần tử; việc hủy subscription có thể dừng tiêu thụ luồng.
- Backpressure và cách chuyển luồng thành phản hồi HTTP giúp tránh giữ toàn bộ kết quả trong bộ nhớ.

Streaming là phần mở rộng có thể học sau lần gọi đồng bộ đầu tiên. Không nên bắt đầu bằng reactive nếu mục tiêu trước mắt chỉ là hiểu cách gửi một prompt và nhận một response.

## 3. Chuẩn bị môi trường học

Trước khi viết code, hãy xác định một bộ phiên bản tương thích gồm JDK, Spring Boot, Spring AI và build tool. Dùng Spring AI BOM nếu dự án hướng dẫn phiên bản đó, tránh tự chọn các phiên bản module Spring AI rời rạc. Chọn một provider và thêm starter tương ứng; chỉ mở rộng sang provider thứ hai sau khi luồng cơ bản đã chạy ổn định.

Thiết lập thông tin xác thực qua biến môi trường hoặc secret manager của môi trường triển khai. Không ghi API key vào Git, file cấu hình được commit, log hoặc ví dụ gửi cho người khác. Tạo cấu hình riêng cho local, test và production; mỗi môi trường nên có quota và quyền truy cập phù hợp.

Trước khi tiếp tục, xác nhận ứng dụng khởi động được, Spring tạo được bean cần thiết, cấu hình provider được nạp và một request thử nghiệm có thể đến dịch vụ. Nếu chưa kết nối được, kiểm tra lần lượt dependency, phiên bản tương thích, tên property, biến môi trường, quyền API và kết nối mạng.

## 4. Trình tự học đề xuất

### Bước 1: Gọi model trực tiếp bằng `ChatModel`

Bắt đầu với một prompt ngắn và đọc nội dung trong `ChatResponse`. Ví dụ sau minh họa luồng đồng bộ; các import được lược bỏ:

```java
ChatResponse response = chatModel.call(new Prompt("Giải thích dependency injection trong Spring bằng một ví dụ ngắn."));
String answer = response.getResult().getOutput().getText();
```

Ở bước này, tập trung hiểu `Prompt` được gửi đi như thế nào, `ChatResponse` được nhận về ra sao và phần nào trong response chứa nội dung assistant. Thử thay đổi câu hỏi, xem cách ứng dụng xử lý response rỗng hoặc exception, và đọc metadata khi provider trả về.

Mục tiêu hoàn thành: viết được một service nhận chuỗi đầu vào, gọi `ChatModel` và trả lại nội dung phản hồi; biết request nào phát sinh lỗi và lỗi được truyền về tầng gọi như thế nào.

### Bước 2: Dùng `ChatClient` trong service Spring

Sau khi hiểu API cấp model, chuyển sang `ChatClient` để viết code nghiệp vụ dễ đọc hơn. Trong cấu hình Spring Boot có thể tạo client từ builder được auto-configure:

```java
@Configuration
class AiConfiguration {
    @Bean
    ChatClient chatClient(ChatClient.Builder builder) {
        return builder.build();
    }
}
```

Service có thể dùng client như sau:

```java
@Service
class ExplanationService {
    private final ChatClient chatClient;

    ExplanationService(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    String explain(String question) {
        return chatClient.prompt()
                .system("Bạn là trợ lý giải thích kiến thức Java rõ ràng và ngắn gọn.")
                .user(question)
                .call()
                .content();
    }
}
```

Builder và bean được cung cấp cụ thể có thể phụ thuộc cấu hình Spring AI của dự án. Nếu dự án đã có `ChatClient` được cấu hình, hãy dùng cấu hình đó thay vì tạo nhiều client không cần thiết.

Mục tiêu hoàn thành: hiểu chuỗi gọi `prompt()`, khai báo message, `call()` và lấy `content()`; phân biệt API fluent của client với interface `ChatModel` phía dưới.

### Bước 3: Tổ chức prompt, message và template

Không ghép mọi thứ vào một chuỗi dài. Tách chỉ dẫn ổn định khỏi dữ liệu do người dùng cung cấp. Dùng system message để xác định vai trò, phạm vi và định dạng mong muốn; dùng user message để truyền yêu cầu cụ thể. Đặt giới hạn rõ ràng và nói rõ model phải làm gì khi thiếu dữ liệu.

Khi prompt có biến, dùng template thay vì nối chuỗi thủ công:

```java
PromptTemplate template = new PromptTemplate(
        "Giải thích khái niệm {concept} cho người mới học bằng {style}."
);

Prompt prompt = template.create(Map.of(
        "concept", "dependency injection",
        "style", "một ví dụ Java ngắn"
));

ChatResponse response = chatModel.call(prompt);
```

Kiểm tra dữ liệu đưa vào template, đặc biệt khi biến chứa nội dung do người dùng nhập. Template giúp thay thế biến có chủ đích; nó không tự loại bỏ prompt injection hoặc xác minh tính đúng đắn của nội dung.

Thực hành thêm với lịch sử hội thoại: xác định message nào cần giữ, giới hạn độ dài lịch sử và tránh gửi toàn bộ dữ liệu cũ nếu không liên quan. Khi context window gần đầy, cần rút gọn hoặc chọn lọc ngữ cảnh.

Mục tiêu hoàn thành: tạo prompt có system message, user message và biến; giải thích được vì sao mỗi phần được đưa vào request.

### Bước 4: Tùy chỉnh tùy chọn gọi model

Sau khi prompt hoạt động, học cách cấu hình các tùy chọn như temperature, giới hạn token đầu ra và các tham số model hỗ trợ. Ưu tiên tùy chọn chung khi có thể; chỉ dùng tùy chọn riêng của provider khi nghiệp vụ thật sự cần.

Không chọn tham số bằng cách thử ngẫu nhiên rồi coi một kết quả đơn lẻ là bằng chứng. Tạo một tập câu hỏi đại diện, chạy nhiều lần và đánh giá độ chính xác, độ ổn định, độ dài, độ trễ cùng chi phí. Một số model bỏ qua hoặc hỗ trợ khác nhau đối với cùng một tùy chọn.

Mục tiêu hoàn thành: cấu hình được tùy chọn phù hợp, biết tùy chọn nào phụ thuộc provider và ghi nhận được ảnh hưởng của chúng qua nhiều lần chạy.

### Bước 5: Nhận phản hồi dạng streaming

Khi muốn hiển thị câu trả lời dần dần, dùng API streaming. Ví dụ với Reactor:

```java
Flux<String> chunks = chatClient.prompt()
        .user("Giải thích vòng đời của một Spring bean theo từng giai đoạn.")
        .stream()
        .content();
```

`Flux` phát ra các đoạn nội dung theo thời gian. Một đoạn phát ra không nhất thiết tương ứng với đúng một token; ứng dụng nên coi đó là chunk dữ liệu. Với giao diện web, có thể chuyển luồng thành cơ chế truyền sự kiện phù hợp, chẳng hạn Server-Sent Events, nếu kiến trúc ứng dụng hỗ trợ.

Hãy xử lý trường hợp client ngắt kết nối, luồng kết thúc bằng lỗi, model không phát ra nội dung và thời gian phản hồi kéo dài. Không gom mọi chunk vào bộ nhớ nếu người dùng cần xem kết quả ngay. Nếu không cần streaming, gọi đồng bộ sẽ đơn giản hơn.

Mục tiêu hoàn thành: tiêu thụ `Flux`, hiển thị chunk theo thứ tự và xử lý được kết thúc hoặc hủy luồng.

### Bước 6: Ánh xạ structured output

Với nghiệp vụ cần dữ liệu có cấu trúc, định nghĩa DTO hoặc record và yêu cầu model trả về các trường cụ thể. Ví dụ:

```java
record TicketSummary(String category, String summary, boolean urgent) {}

TicketSummary result = chatClient.prompt()
        .user("Phân loại yêu cầu hỗ trợ sau và tóm tắt ngắn: " + ticketText)
        .call()
        .entity(TicketSummary.class);
```

Structured output giúp chuyển phản hồi thành object, nhưng không thay thế validation. Sau khi ánh xạ, kiểm tra trường bắt buộc, độ dài, tập giá trị cho phép và quy tắc nghiệp vụ. Nếu không thể parse hoặc kết quả không hợp lệ, trả lỗi có kiểm soát hoặc yêu cầu xử lý thủ công; không âm thầm dùng giá trị mặc định có thể gây sai nghiệp vụ.

Mục tiêu hoàn thành: ánh xạ được phản hồi vào DTO, validate dữ liệu và xử lý trường hợp model trả về thiếu hoặc sai trường.

### Bước 7: Thử nghiệm đầu vào đa phương thức

Sau khi làm chủ văn bản, thử gửi dữ liệu như hình ảnh hoặc loại media mà model và provider đang dùng hỗ trợ. Ví dụ minh họa một user message chứa ảnh:

```java
UserMessage message = UserMessage.builder()
        .text("Mô tả những thành phần nhìn thấy trong hình ảnh này.")
        .media(new Media(MimeTypeUtils.IMAGE_PNG, imageResource))
        .build();

ChatResponse response = chatModel.call(new Prompt(message));
```

`imageResource` là một Spring `Resource` trỏ đến ảnh đã được ứng dụng tiếp nhận và kiểm tra. Cần giới hạn kích thước file, xác minh MIME type, kiểm tra quyền truy cập và tránh tin vào tên file do người dùng gửi. Không phải model hoặc endpoint nào cũng hỗ trợ cùng loại media; kiểm tra ma trận khả năng của provider trước khi triển khai.

Mục tiêu hoàn thành: tạo message có media, gửi đến model tương thích và xử lý được lỗi do định dạng hoặc khả năng media không được hỗ trợ.

### Bước 8: So sánh và lựa chọn provider

Khi luồng ứng dụng đã chạy, mới nên so sánh các provider. Dùng cùng một tập tác vụ đại diện và đánh giá theo các tiêu chí:

| Tiêu chí | Câu hỏi cần kiểm tra |
|---|---|
| Chất lượng | Kết quả có đúng, đủ và phù hợp ngôn ngữ/nghiệp vụ không? |
| Khả năng | Model có hỗ trợ streaming, structured output và loại media cần dùng không? |
| Độ trễ | Thời gian phản hồi trung bình và ở phân vị cao có đáp ứng yêu cầu không? |
| Chi phí | Token đầu vào/đầu ra, giá theo request và quota có phù hợp tải dự kiến không? |
| Bảo mật và dữ liệu | Khu vực xử lý, chính sách lưu trữ, điều khoản và quyền sử dụng dữ liệu có đáp ứng yêu cầu không? |
| Vận hành | Có metric, usage metadata, giới hạn tốc độ và thông tin lỗi đủ để theo dõi không? |

Abstraction chung của Spring AI giúp giảm phụ thuộc vào API cụ thể, nhưng không bảo đảm mọi provider có hành vi hoặc tính năng giống nhau. Giữ phần cấu hình riêng trong profile hoặc lớp cấu hình rõ ràng, đồng thời kiểm thử lại prompt và kết quả khi đổi model.

Mục tiêu hoàn thành: chọn được provider dựa trên tiêu chí đo được, ghi lại tính năng phụ thuộc provider và có thể chuyển cấu hình trong môi trường thử nghiệm.

### Bước 9: Xử lý lỗi, bảo mật và giới hạn tài nguyên

Thiết kế luồng lỗi trước khi đưa tính năng AI vào môi trường thật:

- Đặt timeout cho lời gọi bên ngoài và trả thông báo phù hợp khi dịch vụ chậm hoặc không sẵn sàng.
- Phân biệt lỗi xác thực, request không hợp lệ, hết quota/rate limit, lỗi tạm thời và lỗi nội bộ.
- Chỉ retry lỗi tạm thời phù hợp; giới hạn số lần, dùng backoff và tránh tạo request lặp gây tăng chi phí.
- Có giới hạn kích thước prompt, file media, lịch sử hội thoại và thời gian streaming.
- Xử lý đầu ra như dữ liệu không đáng tin: validate, encode khi hiển thị và không thực thi trực tiếp câu lệnh do model tạo ra.
- Không đưa API key, mật khẩu, dữ liệu nhạy cảm hoặc thông tin không cần thiết vào prompt.
- Xem nội dung người dùng và tài liệu truy xuất là dữ liệu không đáng tin; thiết kế để prompt injection không thể tự cấp quyền hoặc vượt qua kiểm soát truy cập của ứng dụng.
- Ghi log có chọn lọc. Ưu tiên correlation ID, model, thời gian, trạng thái, mã lỗi và usage metadata; che hoặc loại bỏ nội dung nhạy cảm.

Model chỉ đề xuất hoặc tạo nội dung. Các quyết định có tác động như cấp quyền, thanh toán, xóa dữ liệu hay thay đổi trạng thái quan trọng phải được kiểm tra bằng quy tắc và quyền hạn do ứng dụng kiểm soát.

Mục tiêu hoàn thành: có timeout, phân loại lỗi, giới hạn retry, kiểm tra đầu ra và bảo vệ secret/dữ liệu trong đường đi của request.

### Bước 10: Kiểm thử và quan sát đầu ra không tất định

Không nên viết unit test phụ thuộc vào việc model phải trả về chính xác một câu văn. Đầu ra có thể thay đổi theo model, phiên bản, tham số, dữ liệu ngữ cảnh và thời điểm gọi.

Chia kiểm thử thành các lớp:

1. **Unit test:** thay `ChatModel` hoặc lớp bao quanh bằng fake/mock để xác minh service tạo đúng prompt, truyền đúng dữ liệu và xử lý response/lỗi.
2. **Test ánh xạ và validation:** dùng JSON mẫu để kiểm tra DTO, trường bắt buộc, giới hạn và quy tắc nghiệp vụ mà không gọi provider.
3. **Integration test:** chạy riêng theo profile hoặc nhóm test có cấu hình provider thật; dùng request nhỏ, kiểm soát quota và không chạy mặc định trong mọi lần build.
4. **Evaluation test:** dùng bộ input đại diện và tiêu chí chấm như tính đúng, độ bao phủ, định dạng, mức độ an toàn. Cho phép ngưỡng đánh giá thay vì so khớp toàn bộ câu trả lời.

Theo dõi model/provider, độ trễ, lỗi, lượng token hoặc usage metadata nếu có, tỷ lệ kết quả cần người xem lại và chi phí. Lưu phiên bản prompt cùng cấu hình model để có thể giải thích vì sao kết quả thay đổi. Nếu cần lưu mẫu request/response để đánh giá, phải loại bỏ dữ liệu nhạy cảm và tuân thủ chính sách lưu trữ của hệ thống.

Mục tiêu hoàn thành: unit test chạy không cần mạng, integration test được tách riêng và có bộ đánh giá đủ đại diện để phát hiện suy giảm chất lượng.

## 5. Bài thực hành tổng hợp theo lộ trình

Một bài tập phù hợp là xây dựng dịch vụ tóm tắt yêu cầu hỗ trợ khách hàng. Có thể triển khai tăng dần:

1. Tạo endpoint nhận nội dung ticket và dùng `ChatModel` để trả lời một câu hỏi đơn giản.
2. Chuyển service sang `ChatClient`; tách system message khỏi dữ liệu ticket.
3. Dùng template để thêm ngôn ngữ, độ dài và mục tiêu tóm tắt.
4. Ánh xạ kết quả thành `TicketSummary` gồm nhóm vấn đề, tóm tắt và cờ cần nhân viên xem xét; validate các trường.
5. Thêm streaming cho màn hình theo dõi tiến trình nếu trải nghiệm người dùng cần phản hồi từng phần.
6. Thử một ảnh đính kèm với provider có hỗ trợ media; kiểm tra kích thước và loại file trước khi gửi.
7. Cấu hình timeout, xử lý rate limit, bảo vệ API key và giới hạn dữ liệu đưa vào prompt.
8. Viết unit test bằng fake model, test validation bằng JSON mẫu và một integration test tùy chọn với provider thật.

Bài tập hoàn thành khi service có thể xử lý input hợp lệ, từ chối hoặc xử lý an toàn input không hợp lệ, trả lỗi có kiểm soát khi provider gặp sự cố và không dùng trực tiếp đầu ra chưa được kiểm tra để thay đổi dữ liệu nghiệp vụ.

## 6. Checklist tự đánh giá trước khi học chủ đề nâng cao

- [ ] Tôi có thể tạo Spring service và inject bean bằng constructor.
- [ ] Tôi hiểu starter, auto-configuration, profile và cách nạp biến môi trường.
- [ ] Tôi có thể giải thích sự khác nhau giữa `ChatModel`, `ChatClient`, `Prompt` và `ChatResponse`.
- [ ] Tôi đã gọi model đồng bộ và xử lý được response cùng exception.
- [ ] Tôi biết tách system message, user message và biến trong prompt template.
- [ ] Tôi hiểu `Flux` ở mức cần thiết để tiêu thụ và hủy streaming.
- [ ] Tôi có thể ánh xạ structured output và validate DTO.
- [ ] Tôi biết kiểm tra khả năng media của model/provider trước khi gửi dữ liệu đa phương thức.
- [ ] Tôi biết bảo vệ secret, giới hạn request và coi đầu ra model là dữ liệu cần xác minh.
- [ ] Tôi có unit test không phụ thuộc mạng và biết đánh giá kết quả không tất định bằng tiêu chí.

Nếu chưa đạt một mục, hãy quay lại bước tương ứng trước khi thêm nhiều tính năng. Khi nền tảng vững, có thể tiếp tục sang các chủ đề mở rộng của Spring AI như tool/function calling, retrieval-augmented generation, memory và tích hợp quan sát chuyên sâu.
