# Lớp tích hợp nhà cung cấp và giới hạn tính tương thích

Spring AI cung cấp các abstraction chung để ứng dụng Spring Boot làm việc với mô hình AI qua những kiểu như `ChatModel`, `ChatClient`, `Prompt` và `ChatResponse`. Phía sau các abstraction đó là lớp tích hợp của từng nhà cung cấp (provider integration): lớp này chuyển yêu cầu của ứng dụng thành request theo giao thức của provider, gọi dịch vụ bên ngoài, rồi chuyển response trở lại các kiểu dữ liệu Spring AI.

Lớp tích hợp giúp ứng dụng giảm phụ thuộc trực tiếp vào SDK riêng của một nhà cung cấp. Tuy vậy, abstraction chung không làm cho mọi model có cùng tính năng, giới hạn, cách diễn giải tham số hoặc chất lượng đầu ra. Khi thiết kế kiến trúc, cần xác định rõ phần nào là hợp đồng chung của Spring AI, phần nào phụ thuộc provider/model và cách ứng dụng xử lý những khác biệt đó.

## 1. Vị trí của lớp tích hợp provider trong kiến trúc

Một lời gọi chat thường đi qua nhiều lớp. Controller hoặc tác vụ nền nhận yêu cầu; service nghiệp vụ xác định dữ liệu và chính sách; Spring AI tạo prompt; adapter của provider chuyển prompt thành request của dịch vụ AI; cuối cùng response được ánh xạ về cấu trúc mà ứng dụng hiểu.

```mermaid
flowchart TB
    A[Controller hoặc tác vụ nền] --> B[Service nghiệp vụ]
    B --> C[ChatClient]
    C --> D[Prompt / Message / ChatOptions]
    D --> E[ChatModel của Spring AI]
    E --> F[Provider integration / adapter]
    F --> G[SDK hoặc HTTP client]
    G --> H[API của provider]
    H --> G
    G --> F
    F --> I[ChatResponse / metadata]
    I --> B
```

Mỗi lớp có một trách nhiệm riêng:

| Lớp | Trách nhiệm | Ví dụ |
|---|---|---|
| Nghiệp vụ ứng dụng | Xác định mục tiêu, quyền truy cập, dữ liệu được phép gửi và cách dùng kết quả | Tóm tắt ticket, phân loại yêu cầu hỗ trợ |
| API ứng dụng Spring AI | Biểu diễn yêu cầu và kết quả bằng kiểu chung | `ChatClient`, `ChatModel`, `Prompt`, `ChatResponse` |
| Provider integration | Ánh xạ message, option, media và metadata sang định dạng provider | Chuyển system/user message thành payload API cụ thể |
| Giao vận | Quản lý HTTP, xác thực, timeout, retry ở tầng client và kết nối | SDK hoặc HTTP client của provider |
| Dịch vụ model | Sinh nội dung và áp dụng giới hạn, chính sách của model | Model chat được chọn trong tài khoản provider |

Ứng dụng nên đặt quy tắc nghiệp vụ và kiểm soát quyền ở tầng service. Provider adapter chịu trách nhiệm tích hợp giao thức; nó không thay thế authorization, validation hoặc chính sách dữ liệu của ứng dụng.

## 2. Hợp đồng chung của Spring AI

Các abstraction chính tạo ra điểm nối ổn định giữa mã ứng dụng và phần triển khai provider.

| Abstraction | Vai trò trong kiến trúc | Điều cần lưu ý |
|---|---|---|
| `ChatModel` | Giao diện cấp model để gửi prompt và nhận phản hồi chat | Đây là ranh giới quan trọng giữa ứng dụng và implementation của provider |
| `ChatClient` | API fluent cấp ứng dụng, giúp xây dựng prompt và đọc nội dung hoặc ánh xạ kết quả | Thường phù hợp với service nghiệp vụ; có thể cấu hình dựa trên một `ChatModel` cụ thể |
| `Prompt` | Đóng gói danh sách message và tùy chọn của một lần gọi | Vai trò, thứ tự message và option có thể ảnh hưởng đến cách adapter tạo request |
| `ChatResponse` | Mang kết quả sinh cùng metadata mà implementation cung cấp | Không phải provider nào cũng trả đủ cùng một loại metadata |
| `ChatOptions` | Biểu diễn các tham số điều khiển model ở mức chung | Phần option chung có thể không bao phủ hết tham số riêng của provider |

`ChatClient` là API thuận tiện cho code ứng dụng, còn `ChatModel` là abstraction ở ranh giới model. Khi thay provider, ứng dụng có thể giữ nguyên phần lớn code gọi chung nếu chỉ dùng các khả năng tương thích. Nếu ứng dụng phụ thuộc vào tính năng riêng, cần cô lập phần đó và kiểm thử khi chuyển đổi.

Spring AI cũng có abstraction cho các tác vụ AI khác, tùy phạm vi dự án và phiên bản, chẳng hạn embedding hoặc image generation. Mỗi abstraction có hợp đồng riêng; không nên suy ra rằng một provider hỗ trợ chat thì cũng hỗ trợ đầy đủ mọi tác vụ khác.

## 3. Provider starter, auto-configuration và vòng đời bean

Provider integration thường được đưa vào dự án qua starter tương ứng. Starter khai báo các dependency cần thiết và kích hoạt auto-configuration khi điều kiện cấu hình phù hợp. Spring Boot có thể tạo `ChatModel` cùng các bean liên quan dựa trên property, credential và dependency hiện diện.

Luồng khởi tạo khái quát:

1. Build tool nạp Spring AI BOM hoặc bộ phiên bản tương thích và provider starter.
2. Ứng dụng nạp cấu hình provider từ file cấu hình, biến môi trường hoặc secret manager.
3. Auto-configuration kiểm tra điều kiện và tạo bean tích hợp.
4. Ứng dụng inject `ChatModel` hoặc `ChatClient` vào service.
5. Khi có request, provider integration dùng cấu hình và credential để gọi dịch vụ model.

Ví dụ tạo một `ChatClient` dựa trên builder được Spring cung cấp:

```java
@Configuration
class AiClientConfiguration {
    @Bean
    ChatClient supportChatClient(ChatClient.Builder builder) {
        return builder.build();
    }
}
```

Đây là cấu hình tối giản cho trường hợp ứng dụng có một model mặc định. Khi có nhiều `ChatModel`, cần chỉ rõ model mà client sử dụng theo API của phiên bản Spring AI đang cài đặt, chẳng hạn tạo client từ model đã inject có qualifier. Không nên dựa vào thứ tự bean hoặc giả định Spring tự chọn đúng provider.

Ví dụ sau minh họa cách tách cấu hình theo môi trường; tên property chỉ mang tính minh họa, phải đối chiếu tài liệu của starter và phiên bản cụ thể:

```yaml
spring:
  ai:
    # Khai báo cấu hình provider bằng property đúng với starter đang dùng.
    # Không lưu API key trực tiếp trong file được commit.
    provider:
      model: ${AI_MODEL_ID}
```

Trong dự án thực tế, property prefix và cấu trúc cấu hình do từng starter quy định, có thể thay đổi giữa các phiên bản. Không sao chép nguyên cấu hình của provider này sang provider khác. Hãy xác minh dependency, tên property, điều kiện auto-configuration và tên bean trong tài liệu đúng phiên bản.

Nếu có nhiều starter cùng tạo bean cùng kiểu, ứng dụng có thể gặp lỗi không xác định được bean hoặc vô tình dùng model không mong muốn. Khi đó, thiết kế rõ `@Qualifier`, `@Primary` hoặc cấu hình bean tường minh; đặt tên client theo mục đích nghiệp vụ để việc inject có thể đọc và kiểm tra được.

## 4. Adapter ánh xạ request và response

Provider integration thực hiện nhiều chuyển đổi mà ứng dụng không nên tự làm ở mọi service.

### 4.1. Ánh xạ message và prompt

Spring AI biểu diễn hội thoại qua message có vai trò và nội dung. Provider có thể dùng tên trường, cấu trúc payload hoặc quy tắc role khác nhau. Adapter chuyển đổi các message tương ứng và có thể phải xử lý những khác biệt như system instruction, thứ tự message, giới hạn số message hoặc định dạng nội dung.

Không phải provider/model nào cũng hỗ trợ mọi role hoặc cùng cách xử lý system message. Nếu một model không hỗ trợ một role theo cách mong muốn, adapter hoặc dịch vụ có thể từ chối request, bỏ qua nội dung hoặc xử lý theo quy tắc riêng. Ứng dụng cần thử nghiệm trên model đích thay vì chỉ kiểm tra code biên dịch.

### 4.2. Ánh xạ tùy chọn

Các tùy chọn phổ biến có thể gồm temperature, giới hạn token đầu ra, top-p hoặc lựa chọn model. Adapter chuyển các option chung sang tham số provider hiểu được. Provider có thể đặt tên khác, dùng đơn vị hoặc phạm vi giá trị khác, hoặc không hỗ trợ một option.

Một option không được hỗ trợ có thể bị từ chối, bị bỏ qua hoặc được provider xử lý khác với kỳ vọng. Do đó, cần xác minh hành vi bằng tài liệu và integration test. Không nên cho rằng đặt một giá trị trong `ChatOptions` đồng nghĩa mọi model sẽ áp dụng giống nhau.

### 4.3. Ánh xạ response và metadata

Adapter chuyển nội dung sinh được về response chung, đồng thời có thể ánh xạ finish reason, usage, model ID, request ID hoặc metadata khác nếu provider trả về. Một số trường có thể vắng mặt, khác tên hoặc không có ý nghĩa tương đương giữa các dịch vụ.

Code nghiệp vụ nên dựa vào phần hợp đồng thực sự cần thiết và xử lý metadata tùy chọn một cách an toàn. Nếu logic tính chi phí dựa vào usage metadata, cần có cách xử lý khi provider không trả usage hoặc trả cấu trúc khác. Không dùng một trường metadata chưa được xác minh như bằng chứng duy nhất cho một quyết định quan trọng.

## 5. Các lớp tương thích cần đánh giá

Khả năng thay provider có nhiều cấp độ. Một dự án có thể biên dịch thành công nhưng vẫn thất bại khi khởi động hoặc cho kết quả khác về mặt nghiệp vụ.

| Cấp độ | Câu hỏi đánh giá | Ví dụ lỗi hoặc khác biệt |
|---|---|---|
| Tương thích build | Phiên bản JDK, Spring Boot, Spring AI, BOM và starter có tương thích không? | Xung đột dependency hoặc thiếu class khi chạy |
| Tương thích khởi tạo | Auto-configuration có tạo đúng bean với property hiện tại không? | Bean thiếu, bean trùng hoặc property không được nhận diện |
| Tương thích giao thức | Endpoint, credential, payload và API version có đúng không? | 401/403, 404, 400 hoặc lỗi deserialize |
| Tương thích tính năng | Model có hỗ trợ streaming, media, structured output hoặc tool calling cần dùng không? | Request bị từ chối hoặc tính năng không hoạt động |
| Tương thích ngữ nghĩa | Role, option, finish reason và kết quả có ý nghĩa như ứng dụng mong đợi không? | Prompt tương tự tạo hành vi khác hoặc option bị bỏ qua |
| Tương thích vận hành | Quota, rate limit, timeout, latency, khu vực dữ liệu và chính sách có phù hợp không? | Tăng độ trễ, vượt quota hoặc không đáp ứng yêu cầu lưu trữ dữ liệu |

Vì vậy, “đổi provider mà không sửa code” chỉ đúng trong phạm vi hợp đồng và khả năng mà cả hai implementation cùng hỗ trợ. Cần xác định trước mức tương thích mà ứng dụng yêu cầu.

## 6. Khác biệt về tính năng giữa provider và model

Tên provider không đủ để kết luận khả năng. Hai model trong cùng một provider có thể khác nhau; cùng một model có thể có khả năng khác tùy endpoint, khu vực, phiên bản API hoặc cấu hình tài khoản.

### 6.1. Streaming

API chung có thể cung cấp cách nhận phản hồi theo luồng, nhưng model hoặc endpoint đích phải hỗ trợ streaming. Provider có thể gửi chunk, event, usage metadata cuối luồng hoặc finish reason theo cách riêng. Ứng dụng cần xử lý luồng rỗng, lỗi giữa chừng, hủy subscription và kết thúc không có metadata đầy đủ.

Nếu streaming là yêu cầu bắt buộc, hãy kiểm tra cả starter, endpoint, model ID và khả năng triển khai ở môi trường đích. Một lời gọi đồng bộ thành công không chứng minh streaming cũng hoạt động.

### 6.2. Structured output và JSON

Structured output có thể được thực hiện bằng hướng dẫn prompt, JSON mode, schema hoặc cơ chế riêng của provider. Các cách này có mức đảm bảo khác nhau. Một số model chỉ cố gắng tạo JSON; một số endpoint hỗ trợ định dạng hoặc schema chặt hơn.

Sau khi ánh xạ kết quả vào DTO, ứng dụng vẫn cần parse, validate trường bắt buộc, kiểm tra tập giá trị và áp dụng quy tắc nghiệp vụ. Không coi JSON hợp lệ về cú pháp là dữ liệu đúng.

### 6.3. Tool calling

Tool calling yêu cầu model trả về chỉ dẫn gọi công cụ theo cấu trúc mà adapter hiểu được. Khả năng này có thể phụ thuộc model, API version, loại tool, schema và cách provider thực hiện vòng lặp tool. Kết quả gọi tool cần được ứng dụng kiểm tra quyền và đối số trước khi thực thi; nội dung do model tạo không tự cấp quyền gọi công cụ.

### 6.4. Đầu vào đa phương thức

Một message có thể mang text và media, nhưng không phải model nào cũng nhận cùng loại ảnh, âm thanh, video hoặc file. Provider có thể giới hạn MIME type, kích thước, độ phân giải, thời lượng, cách truyền media hoặc số lượng phần tử.

Ứng dụng cần kiểm tra file trước khi gửi, giới hạn kích thước, xác minh nội dung thực tế và quyền truy cập. Tên file hoặc MIME type do client khai báo không đủ để chứng minh file an toàn. Cần kiểm thử đường đi media trên đúng model và endpoint sẽ triển khai.

### 6.5. Usage, giới hạn context và kết thúc

Context window, tokenizer, giới hạn input/output, cách đếm token và finish reason có thể khác nhau. Cùng một prompt có thể vượt giới hạn ở model này nhưng chạy được ở model khác. Không dùng một ngưỡng cố định cho mọi model nếu chưa có căn cứ.

Nếu ứng dụng cần giới hạn độ dài, nên đặt ngân sách thận trọng, rút gọn lịch sử và xử lý lỗi vượt context. Metadata usage chỉ nên dùng theo hợp đồng và mức độ đầy đủ mà provider cung cấp.

## 7. Cô lập khác biệt bằng cấu hình và adapter nghiệp vụ

Không nên rải điều kiện `if (provider == ...)` khắp service. Có thể tổ chức cấu hình theo profile, bean được đặt tên hoặc một interface nghiệp vụ mỏng để giữ khác biệt tại ranh giới tích hợp.

Ví dụ một interface cấp ứng dụng giúp service không phụ thuộc trực tiếp vào lựa chọn provider:

```java
public interface AnswerGenerator {
    String generate(String question);
}
```

Một implementation có thể dùng `ChatClient`:

```java
@Service
class SpringAiAnswerGenerator implements AnswerGenerator {
    private final ChatClient chatClient;

    SpringAiAnswerGenerator(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    @Override
    public String generate(String question) {
        return chatClient.prompt()
                .system("Trả lời rõ ràng và nêu rõ khi thiếu dữ kiện.")
                .user(question)
                .call()
                .content();
    }
}
```

Nếu một provider cần option riêng hoặc tính năng không có trong abstraction chung, đặt phần chuyển đổi đó trong cấu hình hoặc implementation chuyên biệt. Giữ interface nghiệp vụ ở mức vừa đủ; không tạo một abstraction khổng lồ cố gắng mô hình hóa mọi khả năng của tất cả provider.

Khi cần hai model cho hai mục đích khác nhau, đặt tên rõ ràng, ví dụ model phân loại và model tạo câu trả lời. Chọn model theo tác vụ, yêu cầu dữ liệu và khả năng cần thiết; không mặc định model mạnh nhất luôn là lựa chọn phù hợp cho mọi request.

## 8. Lựa chọn provider và model có phương pháp

Trước khi chọn, viết ra yêu cầu bắt buộc và tiêu chí đánh giá. Một ma trận khả năng có thể gồm:

| Tiêu chí | Cách kiểm tra |
|---|---|
| Chất lượng tác vụ | Chạy bộ input đại diện, chấm theo rubric nghiệp vụ và kiểm tra bằng người khi cần |
| Streaming | Gọi endpoint streaming thật, đo thời gian có chunk đầu tiên và xử lý ngắt kết nối |
| Structured output | Thử schema/DTO thực tế, đo tỷ lệ parse thành công và tỷ lệ dữ liệu vượt validation |
| Multimodal | Kiểm tra đúng MIME type, kích thước, số lượng và định dạng media cần dùng |
| Context và output | Thử prompt gần giới hạn dự kiến, xác minh cách xử lý khi vượt giới hạn |
| Độ trễ và tải | Đo thời gian phản hồi ở tải bình thường và tải cao, quan sát phân vị chậm |
| Chi phí và quota | Đo usage trên tác vụ đại diện, so sánh giá, giới hạn tốc độ và quota |
| Bảo mật và dữ liệu | Đánh giá nơi xử lý, chính sách lưu trữ, điều khoản, vùng dữ liệu và quyền sử dụng |
| Vận hành | Xác minh log, request ID, metric, thông báo lỗi và quy trình hỗ trợ |

Đừng so sánh provider chỉ bằng một prompt minh họa. Dùng cùng một tập tác vụ, cùng tiêu chí và nhiều lần chạy khi đầu ra có tính không tất định. Ghi lại model ID, API version, cấu hình, prompt version và thời điểm đánh giá để kết quả có thể tái lập ở mức hợp lý.

## 9. Xử lý lỗi, retry và fallback giữa provider

Lớp tích hợp thường chuyển lỗi giao vận hoặc lỗi API thành exception mà ứng dụng có thể xử lý. Tuy nhiên, cách phân loại và thông tin chi tiết có thể khác nhau giữa implementation.

Nên phân biệt ít nhất các nhóm lỗi sau:

- **Cấu hình hoặc xác thực:** thiếu key, key hết hạn, sai quyền hoặc sai endpoint. Sửa cấu hình/quyền; retry liên tục thường không có ích.
- **Request không hợp lệ:** sai tham số, media không hỗ trợ, prompt quá lớn hoặc model không nhận tính năng yêu cầu. Cần sửa request hoặc chọn model phù hợp.
- **Rate limit hoặc quota:** giảm tốc độ, xếp hàng hoặc retry có backoff theo hướng dẫn provider; phân biệt giới hạn tạm thời với quota đã hết.
- **Lỗi tạm thời:** timeout, kết nối gián đoạn hoặc dịch vụ 5xx. Có thể retry giới hạn số lần với backoff và jitter nếu thao tác phù hợp.
- **Lỗi nội bộ hoặc lỗi ánh xạ:** response không đúng định dạng mong đợi, lỗi deserialize hoặc bug trong ứng dụng. Ghi nhận và xử lý như lỗi kỹ thuật cần điều tra.

Fallback sang provider khác có thể hữu ích, nhưng không nên thực hiện mù quáng. Provider thứ hai có thể không hỗ trợ cùng model capability, schema, tool, media hoặc chính sách dữ liệu. Fallback cũng có thể gửi dữ liệu sang một vùng xử lý khác hoặc làm thay đổi chi phí. Chỉ chuyển tuyến khi chính sách dữ liệu cho phép, provider thay thế đã được đánh giá và request có thể được diễn giải tương đương.

Với tác vụ không idempotent hoặc có side effect thông qua tool, retry/fallback có thể dẫn đến hành động lặp. Hãy đặt giới hạn retry, kiểm soát idempotency ở tầng ứng dụng và yêu cầu xác nhận cho hành động có tác động lớn.

## 10. Bảo mật và ranh giới tin cậy

Provider integration là nơi request rời khỏi ứng dụng và đi đến một hệ thống bên ngoài. Vì vậy, cần áp dụng chính sách dữ liệu trước khi gọi model:

- Lưu credential trong biến môi trường hoặc secret manager; không commit key và không ghi key vào log.
- Chỉ gửi trường dữ liệu cần thiết cho tác vụ; che hoặc loại bỏ thông tin nhạy cảm khi có thể.
- Xác định provider, vùng dữ liệu và chính sách lưu trữ được phép cho từng loại dữ liệu.
- Xem prompt, tài liệu đính kèm và kết quả model là dữ liệu không đáng tin; kiểm tra đầu ra trước khi hiển thị hoặc lưu.
- Không để nội dung model tự quyết định quyền truy cập hoặc tự kích hoạt hành động nhạy cảm.
- Giới hạn kích thước request, thời gian xử lý, số lần gọi và mức chi phí theo người dùng hoặc tác vụ.
- Log có chọn lọc model, thời gian, trạng thái, request/correlation ID và usage khi phù hợp; tránh ghi toàn bộ prompt/response nếu có dữ liệu riêng tư.

Việc thay provider là một thay đổi về luồng xử lý dữ liệu, không chỉ là thay endpoint. Trước khi chuyển, cần đánh giá lại điều khoản, vị trí xử lý, retention, quyền sử dụng dữ liệu và yêu cầu tuân thủ của hệ thống.

## 11. Kiểm thử hợp đồng và kiểm thử tích hợp

Không thể chứng minh tính tương thích chỉ bằng unit test hoặc việc ứng dụng biên dịch. Nên chia kiểm thử theo ranh giới:

1. **Unit test service:** thay `ChatClient`, `ChatModel` hoặc interface nghiệp vụ bằng fake/mock để xác minh service tạo đúng yêu cầu và xử lý kết quả/lỗi.
2. **Test cấu hình Spring:** khởi tạo application context với profile và bean dự kiến; phát hiện bean thiếu, bean trùng hoặc qualifier sai.
3. **Contract test cho adapter:** xác minh prompt, option và response được ánh xạ theo hợp đồng mà ứng dụng dựa vào. Có thể dùng response mẫu hoặc stub server cho các tình huống ổn định.
4. **Integration test với provider thật:** chạy có chọn lọc theo profile riêng, dùng credential được quản lý, request nhỏ và quota giới hạn; không buộc mọi build phải gọi dịch vụ bên ngoài.
5. **Capability/evaluation test:** chạy bộ input để xác nhận model thực tế hỗ trợ streaming, structured output, media và chất lượng cần thiết.

Đầu ra model không tất định, vì vậy tránh so sánh toàn bộ câu trả lời với một chuỗi cố định. Kiểm tra cấu trúc, trường bắt buộc, ràng buộc nghiệp vụ, ngưỡng chất lượng hoặc rubric. Lưu phiên bản model và prompt để có thể so sánh trước/sau khi nâng cấp.

## 12. Quan sát hoạt động của lớp tích hợp

Để chẩn đoán sự cố và quản lý chi phí, cần quan sát cả kết quả lẫn đường đi request. Các tín hiệu hữu ích gồm:

- Provider, model ID, môi trường và phiên bản cấu hình đang dùng.
- Thời gian chờ kết nối, thời gian có phản hồi đầu tiên, tổng độ trễ và trạng thái kết thúc.
- Số request, tỷ lệ lỗi theo nhóm, timeout, rate limit và số lần retry.
- Usage/token và chi phí ước tính nếu provider cung cấp metadata đáng tin cậy.
- Tỷ lệ parse/validation thành công, tỷ lệ fallback và kết quả cần người xem lại.
- Correlation ID để nối request từ controller qua service đến log của adapter.

Không phải provider nào cũng cung cấp cùng telemetry. Hãy biểu diễn trường thiếu như dữ liệu không có, không tự suy diễn thành zero. Tránh đưa prompt hoặc response đầy đủ vào metric label vì có thể làm lộ dữ liệu và tạo cardinality lớn.

## 13. Quy trình chuyển provider an toàn

Khi cần chuyển provider hoặc model, thực hiện theo trình tự có thể kiểm tra:

1. Ghi lại các capability ứng dụng đang sử dụng: role, option, streaming, structured output, tool, media, context và metadata.
2. Kiểm tra phiên bản Spring AI, starter, JDK và Spring Boot của dự án với implementation đích.
3. Cấu hình credential và endpoint ở môi trường thử nghiệm; xác minh bean được tạo đúng.
4. Chạy contract test để kiểm tra ánh xạ message, option và response.
5. Chạy capability test trên model ID và API version thực tế.
6. Chạy bộ evaluation cùng input, rubric và cấu hình đã ghi nhận; so sánh chất lượng, latency và chi phí.
7. Đánh giá chính sách dữ liệu, vùng xử lý, quota và quan sát vận hành.
8. Triển khai theo phạm vi nhỏ có thể giám sát; giữ khả năng quay lại cấu hình trước nếu chỉ số vượt ngưỡng đã định.

## 14. Bài thực hành: thay model phía sau cùng một service

Xây dựng `AnswerGenerator` dùng `ChatClient` để trả lời câu hỏi kỹ thuật. Ban đầu cấu hình một provider, viết unit test bằng fake và ghi lại bộ câu hỏi đánh giá. Sau đó cấu hình model thứ hai trong môi trường thử nghiệm.

Thực hiện các bước:

1. Giữ nguyên interface nghiệp vụ và bộ input.
2. Chọn rõ `ChatModel` cho từng cấu hình; xác nhận `ChatClient` được tạo từ đúng model.
3. Gọi đồng bộ và so sánh nội dung, lỗi, latency và usage metadata.
4. Kiểm tra streaming riêng; không suy luận từ kết quả đồng bộ.
5. Kiểm tra structured output bằng DTO thực tế và validation.
6. Nếu ứng dụng xử lý ảnh, kiểm tra media trên model thứ hai với file mẫu an toàn.
7. Mô phỏng rate limit, timeout và lỗi xác thực để xác minh retry/fallback.
8. Ghi nhận capability nào tương thích, capability nào cần xử lý riêng và dữ liệu nào được phép gửi.

Bài thực hành hoàn thành khi có thể giải thích chính xác phần code nghiệp vụ được giữ nguyên, phần cấu hình/adapter thay đổi, các capability đã kiểm chứng và những giới hạn còn lại. Một lần gọi trả về câu trả lời thành công chưa đủ để kết luận hai provider tương đương.

## 15. Checklist đánh giá lớp tích hợp

- [ ] Tôi xác định được ranh giới giữa service nghiệp vụ, abstraction Spring AI và provider adapter.
- [ ] Tôi hiểu starter và auto-configuration tạo bean provider như thế nào.
- [ ] Tôi biết chọn `ChatModel` rõ ràng khi ứng dụng có nhiều provider/model.
- [ ] Tôi phân biệt hợp đồng chung với option hoặc metadata riêng của provider.
- [ ] Tôi kiểm tra riêng streaming, structured output, tool calling và media trên model đích.
- [ ] Tôi đánh giá giới hạn context, token, rate limit, quota, latency và chi phí.
- [ ] Tôi phân loại lỗi và chỉ retry/fallback khi request cùng chính sách dữ liệu cho phép.
- [ ] Tôi có unit test, context test, contract test và integration/capability test phù hợp.
- [ ] Tôi quan sát được model, độ trễ, lỗi, usage và correlation ID mà không làm lộ dữ liệu nhạy cảm.
- [ ] Tôi có quy trình đánh giá trước khi nâng cấp hoặc thay provider.

Khi đáp ứng các mục này, ứng dụng có thể sử dụng abstraction Spring AI một cách có kiểm soát, đồng thời hiểu rõ giới hạn tương thích ở từng provider và model. Đây là nền tảng để mở rộng sang routing, fallback có chính sách, tool calling, retrieval-augmented generation và các kiến trúc AI phức tạp hơn.
