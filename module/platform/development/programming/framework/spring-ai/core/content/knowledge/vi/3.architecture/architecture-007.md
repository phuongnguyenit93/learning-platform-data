# Ranh giới giữa mã ứng dụng, mô hình từ xa và mô hình cục bộ

Khi tích hợp AI vào Spring Boot, cần phân biệt ba phần của hệ thống: **mã ứng dụng**, **lớp tích hợp mô hình** và **nơi mô hình thực sự chạy**. Mã ứng dụng tiếp nhận yêu cầu, áp dụng quy tắc nghiệp vụ và quyết định dữ liệu nào được phép sử dụng. Lớp tích hợp Spring AI chuyển yêu cầu thành lời gọi mô hình và chuẩn hóa phản hồi. Mô hình có thể chạy trên hạ tầng của một nhà cung cấp từ xa hoặc trong môi trường do đội ngũ vận hành kiểm soát.

Ranh giới này giúp ứng dụng thay đổi nhà cung cấp hoặc chuyển giữa mô hình từ xa và mô hình cục bộ mà không phải đưa chi tiết của từng API vào logic nghiệp vụ. Tuy vậy, abstraction không xóa hết khác biệt về năng lực, cấu hình, chi phí, độ trễ và vận hành giữa các mô hình. Ứng dụng vẫn phải thiết kế rõ hợp đồng, kiểm soát dữ liệu và kiểm thử với từng cấu hình triển khai.

## 1. Ba phần có trách nhiệm khác nhau

### 1.1. Mã ứng dụng và quy tắc nghiệp vụ

Mã ứng dụng là phần Spring Boot phục vụ sản phẩm. Nó nhận yêu cầu từ controller, xác thực người dùng, kiểm tra quyền, lấy dữ liệu nghiệp vụ và điều phối use case. Ví dụ, khi nhân viên hỏi về một đơn hàng, backend phải xác định nhân viên đó có quyền xem đơn hàng hay không và lấy trạng thái đơn từ hệ thống quản lý đơn hàng.

Ứng dụng cũng quyết định cách dùng AI: có cần gọi mô hình không, cần đưa thông tin nào vào prompt, kết quả phải tuân theo cấu trúc nào, và khi mô hình không trả lời được thì luồng nghiệp vụ sẽ xử lý ra sao. Những quyết định này thuộc về ứng dụng vì chúng gắn với dữ liệu, quyền hạn và cam kết của sản phẩm.

Không nên giao cho mô hình quyền tự quyết định quyền truy cập. Mô hình có thể diễn giải dữ liệu hoặc đề xuất hành động, nhưng backend vẫn phải xác thực quyền và kiểm tra điều kiện trước khi đọc dữ liệu nhạy cảm hoặc thực hiện thay đổi có tác động.

### 1.2. Lớp tích hợp Spring AI

Spring AI cung cấp các abstraction và adapter để ứng dụng làm việc với nhiều hệ thống AI theo cách nhất quán hơn. Một số thành phần nền tảng thường gặp:

| Thành phần | Trách nhiệm |
|---|---|
| `ChatClient` | API fluent cấp cao để ghép chỉ dẫn, message, template, tùy chọn và cách lấy nội dung phản hồi |
| `ChatModel` | Abstraction cấp thấp đại diện cho mô hình hội thoại; nhận `Prompt` và trả `ChatResponse` |
| `Prompt` | Đóng gói các message và tùy chọn gửi đến mô hình |
| `Message` | Biểu diễn nội dung theo vai trò như system, user hoặc assistant; một số tích hợp hỗ trợ thêm loại message khác |
| `ChatOptions` | Biểu diễn các tùy chọn như model, temperature và giới hạn đầu ra nếu provider hỗ trợ |
| `ChatResponse` | Chứa kết quả sinh cùng metadata như thông tin lựa chọn, mức sử dụng token hoặc trạng thái kết thúc khi provider cung cấp |

`ChatClient` thường phù hợp với code ứng dụng cần mô tả một yêu cầu hội thoại ngắn gọn. `ChatModel` hữu ích khi cần làm việc trực tiếp với `Prompt`, `ChatResponse`, metadata hoặc các luồng tích hợp cấp thấp hơn. Hai abstraction này không phải hai mô hình riêng; chúng là hai cách làm việc ở các mức trừu tượng khác nhau.

Spring AI có các integration dành cho provider và runtime khác nhau. Adapter của provider chịu trách nhiệm chuyển đổi abstraction chung thành giao thức, request và response cụ thể. Ví dụ, adapter có thể gọi API HTTP của nhà cung cấp đám mây hoặc gọi một endpoint HTTP của máy chủ mô hình chạy trong mạng nội bộ.

### 1.3. Nơi mô hình chạy

Mô hình là thành phần tính toán tạo ra embedding hoặc nội dung sinh. Nơi chạy mô hình có thể là:

- **Dịch vụ từ xa:** nhà cung cấp vận hành model server, phần cứng, mở rộng năng lực và vòng đời mô hình. Ứng dụng gửi request qua mạng và nhận response.
- **Runtime cục bộ:** tổ chức tự vận hành một model server trong máy phát triển, máy chủ riêng, cụm nội bộ hoặc môi trường đám mây riêng. Ứng dụng gọi endpoint do tổ chức quản lý.

“Cục bộ” mô tả vị trí và quyền vận hành tương đối của runtime, không nhất thiết có nghĩa mô hình chạy cùng tiến trình JVM hoặc trên máy của người dùng cuối. Một dịch vụ Ollama chạy trong container riêng vẫn là runtime cục bộ đối với hệ thống nếu tổ chức kiểm soát hạ tầng đó.

## 2. Hai kiến trúc triển khai thường gặp

### 2.1. Gọi mô hình từ xa

Trong kiến trúc từ xa, ứng dụng Spring Boot dùng adapter Spring AI để gửi yêu cầu qua mạng đến dịch vụ của provider. Provider chịu trách nhiệm phục vụ mô hình và thường quản lý phần cứng, cập nhật model, năng lực mở rộng và một phần vận hành.

```mermaid
flowchart LR
    U[Người dùng] --> API[Controller và use case]
    API --> APP[Quy tắc nghiệp vụ và chuẩn bị ngữ cảnh]
    APP --> SAI[Spring AI ChatClient / ChatModel]
    SAI --> AD[Provider adapter]
    AD -->|HTTPS / API| CLOUD[Dịch vụ mô hình từ xa]
    CLOUD --> AD
    AD --> SAI
    SAI --> APP
    APP --> API
    API --> U
```

Luồng xử lý điển hình:

1. Controller nhận yêu cầu và xác thực danh tính.
2. Use case kiểm tra quyền, truy vấn dữ liệu nghiệp vụ và chuẩn bị ngữ cảnh cần thiết.
3. Thành phần tích hợp tạo `Prompt` hoặc dùng `ChatClient` để gửi yêu cầu qua Spring AI.
4. Adapter chuyển yêu cầu thành giao thức của provider và gọi endpoint từ xa.
5. Provider thực hiện suy luận rồi trả nội dung cùng metadata.
6. Ứng dụng kiểm tra, chuyển đổi kết quả thành kiểu dữ liệu mà use case cần và trả response.

Ưu điểm thường thấy là có thể bắt đầu nhanh, không phải tự quản lý GPU hoặc model server và dễ tiếp cận các mô hình có năng lực lớn. Đổi lại, hệ thống phụ thuộc vào kết nối mạng, giới hạn tốc độ, chính sách dữ liệu, giá dịch vụ và khả năng sẵn sàng của provider. Mỗi request có thể phát sinh chi phí theo token hoặc theo cách tính phí của dịch vụ.

### 2.2. Gọi mô hình cục bộ

Với mô hình cục bộ, ứng dụng vẫn có thể dùng các abstraction của Spring AI. Điểm khác biệt chính nằm ở adapter và endpoint: thay vì gửi request đến dịch vụ bên ngoài, ứng dụng gọi runtime do tổ chức vận hành, chẳng hạn một model server trong cùng máy, mạng nội bộ hoặc cụm riêng.

```mermaid
flowchart LR
    U[Người dùng] --> API[Controller và use case]
    API --> APP[Quy tắc nghiệp vụ và chuẩn bị ngữ cảnh]
    APP --> SAI[Spring AI ChatClient / ChatModel]
    SAI --> AD[Local model adapter]
    AD -->|HTTP trong mạng nội bộ| RUNTIME[Model server do tổ chức vận hành]
    RUNTIME --> MODEL[(Model weights)]
    RUNTIME --> AD
    AD --> SAI
    SAI --> APP
    APP --> API
    API --> U
```

Runtime cục bộ có thể là một tiến trình hoặc dịch vụ độc lập. Nó tải trọng số mô hình, chuẩn bị tokenizer và tài nguyên tính toán, sau đó cung cấp API cho ứng dụng. Tùy runtime, phần cứng có thể là CPU, GPU hoặc bộ tăng tốc khác; hiệu năng phụ thuộc vào kích thước mô hình, lượng tử hóa (quantization), bộ nhớ, số request đồng thời và cấu hình phục vụ.

Ưu điểm là tổ chức kiểm soát vị trí lưu trữ và đường đi của dữ liệu tốt hơn, có thể tùy chỉnh runtime và tránh phí gọi API theo từng request của nhà cung cấp. Tuy nhiên, tổ chức phải chịu trách nhiệm tải và quản lý model artifact, cập nhật phiên bản, phân bổ tài nguyên, giám sát, bảo mật endpoint và xử lý quá tải. Chạy cục bộ không tự động đồng nghĩa với miễn phí, nhanh hơn hoặc an toàn tuyệt đối.

## 3. Ranh giới kiến trúc bên trong ứng dụng Spring Boot

Một thiết kế dễ bảo trì thường đặt hợp đồng nghiệp vụ ở lớp ứng dụng, còn chi tiết Spring AI và provider nằm trong lớp hạ tầng. Ví dụ, use case cần khả năng tạo phần giải thích sản phẩm. Nó chỉ cần một cổng (port) mô tả khả năng đó, không cần biết request sẽ đi đến nhà cung cấp nào.

```mermaid
flowchart TB
    CTRL[Web controller] --> UC[Use case / application service]
    UC --> PORT[ProductExplanationPort]
    ADAPTER[Spring AI adapter] -. implements .-> PORT
    ADAPTER --> CLIENT[ChatClient hoặc ChatModel]
    CLIENT --> PROVIDER[Provider adapter]
    PROVIDER --> TARGET[Remote API hoặc local runtime]
```

Hợp đồng nghiệp vụ có thể được khai báo đơn giản:

```java
public interface ProductExplanationPort {
    String explain(String productName, String productFacts);
}
```

Adapter triển khai hợp đồng bằng Spring AI:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Component;

@Component
public class SpringAiProductExplanationAdapter
        implements ProductExplanationPort {

    private final ChatClient chatClient;

    public SpringAiProductExplanationAdapter(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    @Override
    public String explain(String productName, String productFacts) {
        return chatClient.prompt()
            .system("""
                Bạn là trợ lý giải thích thông tin sản phẩm.
                Chỉ sử dụng dữ kiện được cung cấp.
                Nếu thiếu dữ liệu, hãy nêu rõ điều còn thiếu.
                """)
            .user(user -> user.text("""
                Sản phẩm: {name}
                Dữ kiện được phép sử dụng:
                <facts>{facts}</facts>
                Hãy viết phần giải thích ngắn gọn cho khách hàng.
                """)
                .param("name", productName)
                .param("facts", productFacts))
            .call()
            .content();
    }
}
```

Use case gọi `ProductExplanationPort` và chỉ xử lý kết quả theo quy tắc sản phẩm. Nó không cần import lớp provider cụ thể. Trong ứng dụng lớn, có thể đặt adapter vào package `infrastructure.ai`, còn port và use case nằm trong package application/domain phù hợp với cấu trúc dự án.

Ví dụ trên minh họa cách phân lớp, không phải một cấu hình hoàn chỉnh cho mọi phiên bản. `ChatClient.Builder` thường được Spring AI tự cấu hình khi có starter và provider tương ứng. Tên package, dependency starter và một số API có thể thay đổi theo phiên bản Spring AI; hãy dùng đúng phiên bản đã chọn cho ứng dụng.

## 4. Chọn remote hay local qua cấu hình

Nếu adapter nghiệp vụ chỉ phụ thuộc vào `ChatClient` hoặc `ChatModel`, phần cấu hình có thể quyết định provider. Ví dụ dưới đây minh họa hai cấu hình thường gặp của Spring AI 1.x. Chúng là hai profile triển khai riêng; ứng dụng phải có dependency starter tương ứng và chỉ nên kích hoạt cấu hình phù hợp với môi trường đang chạy.

Ví dụ profile gọi dịch vụ OpenAI từ xa:

```yaml
# application-remote.yml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL:gpt-4o-mini}
```

Ví dụ profile gọi runtime Ollama cục bộ:

```yaml
# application-local.yml
spring:
  ai:
    ollama:
      base-url: ${OLLAMA_BASE_URL:http://localhost:11434}
      chat:
        options:
          model: ${OLLAMA_CHAT_MODEL:llama3.2}
```

Có thể chọn profile bằng biến môi trường `SPRING_PROFILES_ACTIVE=remote` hoặc `SPRING_PROFILES_ACTIVE=local`. Tên property và model mặc định trong ví dụ cần được đối chiếu với phiên bản starter và model đã cài. Với ứng dụng chạy trong container, `localhost` trỏ về chính container ứng dụng; nếu model server là container khác, hãy dùng tên service hoặc địa chỉ mạng mà ứng dụng truy cập được.

Không nên giả định chỉ đổi một dòng URL là mọi provider tương đương. Provider có thể khác nhau về tên model, tham số được hỗ trợ, giới hạn token, hỗ trợ streaming, structured output, tool calling, hình ảnh hoặc audio. Cần chọn một tập năng lực chung mà use case thực sự yêu cầu, sau đó kiểm thử adapter với từng provider. Nếu hai starter cùng tạo bean `ChatModel`, cần cấu hình rõ bean nào được inject, chẳng hạn bằng profile, `@Qualifier` hoặc `@Primary` phù hợp; tránh để ứng dụng khởi động với nhiều bean không xác định được.

## 5. Những gì abstraction che giấu và những gì vẫn phải xử lý

Spring AI chuẩn hóa cách tạo prompt và đọc kết quả, nhưng các khác biệt quan trọng vẫn tồn tại:

| Khía cạnh | Mô hình từ xa | Mô hình cục bộ |
|---|---|---|
| Tài nguyên suy luận | Do provider quản lý | Do tổ chức phân bổ và vận hành |
| Kết nối | Thường qua Internet hoặc kết nối riêng đến provider | Thường qua loopback, mạng nội bộ hoặc mạng riêng |
| Chi phí | Theo token, request, gói dịch vụ hoặc mức sử dụng | Hạ tầng, điện năng, lưu trữ, vận hành và nhân sự |
| Mở rộng | Thường dựa vào quota và năng lực dịch vụ | Cần thiết kế replica, GPU, bộ nhớ và hàng đợi |
| Cập nhật model | Theo phiên bản và lịch phát hành của provider | Tổ chức quản lý model artifact và lịch nâng cấp |
| Quyền kiểm soát dữ liệu | Phụ thuộc hợp đồng và chính sách của provider | Có thể kiểm soát đường đi và lưu trữ trong hạ tầng riêng |
| Vận hành | Phụ thuộc SLA, quota và trạng thái dịch vụ | Tự giám sát runtime, thiết bị và năng lực phục vụ |

Một abstraction chung cũng không có nghĩa kết quả của các model sẽ giống nhau. Cùng một prompt có thể tạo câu trả lời khác về nội dung, cấu trúc, độ dài và độ ổn định. Khi đổi model hoặc provider, cần kiểm thử lại chất lượng và các hành vi mà sản phẩm phụ thuộc vào, kể cả structured output và cách xử lý trường hợp thiếu dữ liệu.

### 5.1. Ranh giới dữ liệu và bảo mật

Ứng dụng phải quyết định chính xác dữ liệu nào được gửi ra ngoài. Trước khi gọi model, hãy xác thực người dùng, kiểm tra quyền truy cập, lọc trường nhạy cảm và chỉ lấy phần dữ liệu cần thiết. Không gửi toàn bộ entity hoặc bản ghi cơ sở dữ liệu chỉ vì prompt có thể chứa chúng.

Với provider từ xa, API key phải được lưu trong secret manager hoặc biến môi trường của môi trường triển khai, không ghi cứng trong mã nguồn và không đưa vào log. Cần đánh giá chính sách lưu giữ, sử dụng dữ liệu, khu vực xử lý và thỏa thuận với provider trước khi gửi dữ liệu cá nhân hoặc dữ liệu nội bộ.

Với runtime cục bộ, dữ liệu có thể ở trong mạng riêng nhưng endpoint vẫn cần xác thực, phân quyền mạng, mã hóa kết nối khi phù hợp, giới hạn truy cập và cập nhật bản vá. Kiểm soát cả log, telemetry, bản sao lưu và quyền truy cập vào model artifact. “Chạy trong mạng nội bộ” không tự nó tạo ra một ranh giới bảo mật đầy đủ.

Đầu ra mô hình là dữ liệu chưa đáng tin cậy. Nếu ứng dụng dùng kết quả để tạo SQL, gọi tool, thay đổi đơn hàng hoặc gửi thông báo, backend phải kiểm tra schema, xác thực tham số và áp dụng quyền như với bất kỳ đầu vào bên ngoài nào. Không để văn bản do model tạo ra tự quyết định quyền hạn.

### 5.2. Độ trễ, lỗi và khả năng phục hồi

Lời gọi mô hình thường chậm hơn thao tác xử lý trong bộ nhớ và có thể thất bại vì nhiều nguyên nhân. Với provider từ xa, cần dự liệu lỗi mạng, timeout, giới hạn tốc độ, lỗi xác thực và sự cố dịch vụ. Với runtime cục bộ, cần dự liệu model chưa được tải, hết bộ nhớ, GPU quá tải, tiến trình dừng hoặc hàng đợi quá dài.

Ứng dụng nên đặt timeout phù hợp với trải nghiệm người dùng, giới hạn số request đồng thời và có cơ chế giới hạn tải. Retry chỉ nên thực hiện có giới hạn, với backoff và jitter khi phù hợp; không retry vô hạn hoặc retry mọi lỗi. Với thao tác có tác động, cần xem xét idempotency để việc gửi lại request không gây tác động lặp.

Có thể thiết kế fallback sang provider hoặc model khác, nhưng fallback phải có chủ đích. Model dự phòng có thể không hỗ trợ cùng năng lực, có giới hạn dữ liệu khác hoặc tạo đầu ra khác. Chỉ chuyển fallback khi use case cho phép, và ghi nhận model thực sự xử lý request để có thể điều tra chất lượng và chi phí.

### 5.3. Quan sát và kiểm soát chi phí

Theo dõi ít nhất thời gian xử lý, provider, model, số token vào/ra nếu có, trạng thái hoàn thành, số lần retry và tỷ lệ lỗi. Tách thời gian truy xuất dữ liệu khỏi thời gian gọi model để xác định điểm nghẽn. Không ghi toàn bộ prompt hoặc phản hồi chứa dữ liệu nhạy cảm vào log; dùng redaction và mã định danh tương quan để điều tra mà không phơi lộ nội dung.

Với mô hình từ xa, theo dõi quota, giá theo mức sử dụng và lỗi giới hạn tốc độ. Với mô hình cục bộ, theo dõi CPU/GPU, VRAM, RAM, thời gian tải model, độ dài hàng đợi và throughput. Đo trên workload đại diện vì một model nhỏ có thể phù hợp với tác vụ phân loại nhưng không đạt chất lượng cho tác vụ suy luận dài.

## 6. Streaming và các năng lực khác qua ranh giới provider

Một số ứng dụng muốn hiển thị câu trả lời ngay khi model đang sinh. Spring AI cung cấp cách làm việc theo luồng ở các abstraction phù hợp, nhưng khả năng streaming thực tế còn phụ thuộc vào provider và runtime. Ví dụ với `ChatClient`, API stream thường có dạng:

```java
Flux<String> answerStream = chatClient.prompt()
    .user("Giải thích ngắn gọn cách hoạt động của cache.")
    .stream()
    .content();
```

Đoạn mã minh họa luồng nội dung; cần có Reactor trên classpath và xác nhận provider đang dùng hỗ trợ streaming. Ở tầng web, có thể chuyển luồng này thành Server-Sent Events hoặc một giao thức phù hợp. Controller cần xử lý hủy kết nối, timeout, lỗi giữa luồng và giải phóng tài nguyên. Không phải provider nào cũng có cùng ngữ nghĩa chunk hoặc metadata cuối luồng.

Tương tự, structured output, tool calling và đa phương thức phải được xem là năng lực cần xác nhận. Một model có thể nhận hình ảnh nhưng model khác chỉ nhận văn bản; một provider có thể hỗ trợ JSON schema còn provider khác chỉ hỗ trợ định dạng hướng dẫn bằng prompt. Hãy khai báo yêu cầu năng lực của use case và kiểm thử hợp đồng thực tế trước khi đổi provider.

## 7. Kiểm thử theo từng ranh giới

Tách lớp ứng dụng khỏi model giúp kiểm thử nhanh và có kết quả ổn định hơn:

1. **Unit test use case:** mock `ProductExplanationPort` để kiểm tra quy tắc nghiệp vụ, xác thực dữ liệu và cách ứng dụng xử lý kết quả hoặc lỗi.
2. **Test adapter:** kiểm tra cách adapter tạo prompt, truyền tham số và chuyển phản hồi thành kiểu nghiệp vụ. Có thể mock `ChatModel` hoặc dùng test double phù hợp với API đã chọn.
3. **Test cấu hình:** xác minh đúng profile, endpoint, model và secret được nạp ở từng môi trường; không để thiếu cấu hình mà ứng dụng vẫn khởi động với model ngoài dự kiến.
4. **Integration test:** gọi provider từ xa hoặc runtime cục bộ trong một môi trường được kiểm soát để xác minh kết nối, timeout, streaming và định dạng response.
5. **Đánh giá chất lượng:** dùng bộ câu hỏi và tiêu chí chấm đại diện để so sánh model/provider, bao gồm độ đúng, tuân thủ định dạng, khả năng từ chối khi thiếu dữ liệu và độ ổn định qua nhiều lần chạy.

Không nên dùng một câu trả lời văn bản dài cố định làm tiêu chí duy nhất cho mọi kiểm thử tích hợp. Đầu ra có thể không tất định và có thể thay đổi theo phiên bản model. Với unit test, tập trung vào hợp đồng ứng dụng; với đánh giá model, dùng tiêu chí hoặc bộ dữ liệu có kiểm soát và ghi nhận phiên bản model cùng cấu hình.

## 8. Chọn kiến trúc phù hợp

Hãy chọn nơi chạy mô hình dựa trên yêu cầu của use case và khả năng vận hành của tổ chức:

- Chọn dịch vụ từ xa khi cần bắt đầu nhanh, cần model có năng lực cao, lưu lượng biến động hoặc không muốn tự vận hành hạ tầng suy luận; đồng thời chấp nhận việc phụ thuộc mạng, quota, chi phí và chính sách của provider.
- Chọn runtime cục bộ khi cần kiểm soát hạ tầng và đường đi dữ liệu, có yêu cầu vận hành nội bộ phù hợp, và tổ chức đủ khả năng quản lý model, phần cứng, bảo mật và giám sát.
- Kết hợp hai loại khi mỗi nhóm tác vụ có yêu cầu khác nhau, chẳng hạn tác vụ nhạy cảm chạy trong mạng riêng còn tác vụ khác dùng dịch vụ từ xa. Khi kết hợp, phải định tuyến dựa trên chính sách rõ ràng và không để dữ liệu nhạy cảm vô tình đi qua nhánh không được phép.

Trước khi quyết định, hãy đo chất lượng trên dữ liệu đại diện, độ trễ đầu-cuối, chi phí tổng thể và năng lực vận hành. Đừng chỉ so sánh tốc độ sinh token hoặc giá niêm yết; thời gian truy xuất ngữ cảnh, hàng đợi, chi phí hạ tầng, tỷ lệ lỗi và công sức bảo trì cũng ảnh hưởng đến kết quả.

Ranh giới thiết kế cần được giữ rõ: ứng dụng sở hữu quy tắc nghiệp vụ và quyền truy cập; Spring AI cung cấp abstraction và adapter cho giao tiếp với mô hình; provider hoặc runtime chịu trách nhiệm thực thi suy luận. Khi mỗi phần có hợp đồng rõ ràng, ứng dụng Spring Boot có thể thay đổi nơi chạy mô hình có kiểm soát, đồng thời vẫn đo lường và kiểm thử được hành vi thực tế.
