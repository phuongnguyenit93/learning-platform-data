# Starter, tự động cấu hình và cơ chế quản lý bean

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích starter Spring AI cung cấp những thành phần nào cho ứng dụng Spring Boot.
- Mô tả cách Spring Boot tự động cấu hình các bean của provider dựa trên classpath, thuộc tính và những bean đã tồn tại.
- Cấu hình một provider bằng dependency và externalized configuration.
- Inject, tùy chỉnh và thay thế `ChatModel`, `ChatClient.Builder` hoặc `ChatClient` thông qua Spring IoC.
- Nhận biết các vấn đề thường gặp khi có nhiều provider, nhiều bean cùng kiểu hoặc cấu hình thiếu.

## 1. Nhìn tổng thể kiến trúc tích hợp

Spring AI Core cung cấp các API chung để ứng dụng làm việc với mô hình AI. Để các API này kết nối được với một nhà cung cấp cụ thể, ứng dụng cần các thư viện tích hợp, cấu hình kết nối và những đối tượng Java được khởi tạo đúng cách. Spring Boot và Spring IoC đảm nhiệm phần lớn công việc lắp ghép đó.

Có thể nhìn kiến trúc theo các lớp:

| Lớp | Trách nhiệm |
| --- | --- |
| Ứng dụng Spring Boot | Chứa nghiệp vụ, controller, service và cấu hình riêng của ứng dụng. |
| Spring AI Core | Cung cấp abstraction như `ChatModel`, `Prompt`, `ChatResponse` và API `ChatClient`. |
| Provider integration | Chuyển yêu cầu Spring AI thành request của nhà cung cấp, gọi endpoint và chuyển response về abstraction chung. |
| Spring Boot starter và auto-configuration | Đưa dependency cần thiết vào ứng dụng và tự đăng ký các bean khi điều kiện phù hợp. |
| Nhà cung cấp / mô hình AI | Thực hiện suy luận và trả nội dung sinh cùng metadata khả dụng. |

Starter giúp khai báo tích hợp thuận tiện; auto-configuration tạo cấu hình mặc định; Spring IoC quản lý vòng đời và đưa các bean đến nơi sử dụng. Ba cơ chế này phối hợp với nhau nhưng có vai trò riêng.

## 2. Starter Spring AI là gì?

Trong hệ sinh thái Spring Boot, **starter** là một dependency đóng gói tập hợp thư viện thường dùng cho một khả năng cụ thể. Thay vì tự chọn từng thư viện nền tảng, adapter và thư viện HTTP, ứng dụng khai báo starter tương ứng với provider cần sử dụng.

Ví dụ, nếu ứng dụng muốn gọi mô hình qua OpenAI, có thể thêm starter model OpenAI. Một starter provider thường đưa vào:

- Các lớp tích hợp provider với abstraction của Spring AI.
- Các dependency cần thiết để tạo request, gọi dịch vụ và đọc response.
- Các lớp auto-configuration cùng metadata để Spring Boot có thể phát hiện.
- Những lớp cấu hình và thuộc tính dành riêng cho provider.

Starter không phải là bản thân mô hình AI và cũng không chứa API key của ứng dụng. Nó cung cấp mã tích hợp để ứng dụng có thể kết nối đến dịch vụ khi được cấu hình.

### Khai báo dependency với Maven

Ví dụ dưới đây dùng dependency management của Spring AI để các artifact Spring AI cùng phiên bản tương thích. Hãy thay `${spring-ai.version}` bằng phiên bản Spring AI phù hợp với phiên bản Spring Boot đang dùng trong dự án.

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.ai</groupId>
            <artifactId>spring-ai-bom</artifactId>
            <version>${spring-ai.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-model-openai</artifactId>
    </dependency>
</dependencies>
```

Tên starter có thể khác giữa các dòng phiên bản Spring AI. Hãy đối chiếu tên artifact và ma trận tương thích trong tài liệu đúng với phiên bản dự án, đồng thời tránh trộn các artifact Spring AI từ nhiều phiên bản.

Nếu muốn dùng provider khác, ứng dụng chọn starter tích hợp tương ứng, chẳng hạn Anthropic hoặc Ollama. Mỗi starter có tập thuộc tính và yêu cầu kết nối riêng. Chỉ thêm những provider thực sự cần để classpath dễ hiểu và tránh cấu hình dư thừa.

## 3. Cấu hình provider qua application.yml

Sau khi thêm starter, ứng dụng cần cung cấp thông tin kết nối và lựa chọn mô hình. Spring Boot hỗ trợ externalized configuration, nghĩa là giá trị cấu hình có thể được nạp từ file cấu hình, biến môi trường hoặc hệ thống quản lý cấu hình của môi trường triển khai.

Ví dụ cấu hình OpenAI trong `application.yml`:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL}
```

`OPENAI_API_KEY` và `OPENAI_CHAT_MODEL` là biến môi trường do môi trường chạy cung cấp. Tên mô hình cần là một model mà tài khoản và endpoint đã cấu hình có quyền sử dụng. Có thể đặt giá trị mặc định cho tên model nếu chính sách triển khai cho phép, nhưng không nên đặt API key thật trong mã nguồn hoặc commit vào repository.

Các thuộc tính cụ thể phụ thuộc provider và phiên bản starter. Ví dụ trên minh họa cấu trúc cấu hình cho OpenAI; không nên sao chép nguyên tên thuộc tính sang một provider khác. Hãy kiểm tra reference của provider đang dùng khi cấu hình endpoint, timeout, model options hoặc các thông tin xác thực bổ sung.

Spring Boot ánh xạ các thuộc tính vào cấu hình auto-configuration. Khi giá trị bắt buộc bị thiếu hoặc sai định dạng, ứng dụng có thể không khởi động được hoặc lần gọi đầu tiên có thể thất bại, tùy thời điểm thành phần kiểm tra giá trị đó.

## 4. Spring Boot auto-configuration hoạt động như thế nào?

**Auto-configuration** là cơ chế Spring Boot tự đăng ký cấu hình và bean dựa trên những điều kiện đã biết. Ứng dụng thường bật cơ chế này thông qua `@SpringBootApplication`, annotation bao gồm `@EnableAutoConfiguration`.

Auto-configuration của Spring AI thường xem xét các nhóm điều kiện sau:

1. **Classpath:** dependency của provider có hiện diện hay không. Nếu không có lớp tích hợp cần thiết, cấu hình của provider đó thường không được áp dụng.
2. **Thuộc tính cấu hình:** các giá trị như API key, endpoint hoặc tùy chọn model có được khai báo hay không và có đáp ứng điều kiện của cấu hình hay không.
3. **Bean hiện có:** ứng dụng đã tự khai báo bean tương ứng chưa. Nhiều cấu hình mặc định sử dụng điều kiện kiểu `@ConditionalOnMissingBean` để nhường chỗ cho bean do ứng dụng cung cấp.
4. **Điều kiện môi trường khác:** cấu hình có thể phụ thuộc vào kiểu ứng dụng, class có sẵn hoặc các điều kiện khác được khai báo trong auto-configuration.

Khi điều kiện phù hợp, auto-configuration đăng ký các bean tích hợp provider. Tùy phiên bản và provider, các bean đó có thể gồm implementation của `ChatModel`, cấu hình model options, client kết nối và `ChatClient.Builder` dùng với model đã được cấu hình.

Sơ đồ dưới đây mô tả luồng khái quát:

```mermaid
flowchart TD
    A[Ứng dụng Spring Boot khởi động] --> B[Đọc classpath và cấu hình]
    B --> C{Có starter provider?}
    C -- Không --> D[Không áp dụng auto-config provider đó]
    C -- Có --> E[Đánh giá điều kiện cấu hình]
    E --> F{Có bean tùy chỉnh phù hợp?}
    F -- Có --> G[Dùng bean của ứng dụng theo điều kiện tương ứng]
    F -- Không --> H[Đăng ký bean mặc định của provider]
    G --> I[Spring IoC hoàn tất ApplicationContext]
    H --> I
    I --> J[Inject bean vào service]
    J --> K[Gọi mô hình khi xử lý nghiệp vụ]
```

Auto-configuration giúp giảm mã cấu hình lặp lại, nhưng không làm mất quyền kiểm soát của ứng dụng. Khi cần tùy chỉnh, ứng dụng có thể khai báo bean riêng hoặc điều chỉnh thuộc tính được hỗ trợ.

## 5. Bean và Spring IoC quản lý đối tượng ra sao?

Trong Spring, **bean** là đối tượng được Spring IoC container tạo, cấu hình và quản lý vòng đời. Thay vì một service tự khởi tạo mọi dependency bằng `new`, service khai báo dependency qua constructor và container cung cấp đối tượng phù hợp.

Ví dụ, một service cần `ChatClient`:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
public class ProductDescriptionService {

    private final ChatClient chatClient;

    public ProductDescriptionService(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public String describe(String productName) {
        return chatClient.prompt()
                .system("Viết mô tả sản phẩm ngắn gọn, dựa trên thông tin được cung cấp.")
                .user("Tên sản phẩm: " + productName)
                .call()
                .content();
    }
}
```

Trong ví dụ, `ProductDescriptionService` được đăng ký nhờ `@Service`. Spring tìm bean phù hợp với kiểu `ChatClient.Builder` trong ApplicationContext và truyền vào constructor khi tạo service. Builder thường được auto-configuration của Spring AI cung cấp khi đã có chat model tương ứng và điều kiện cấu hình phù hợp.

Constructor injection có một số lợi ích:

- Dependency được thể hiện rõ trong chữ ký constructor.
- Trường `final` giúp dependency không bị thay thế ngoài ý muốn sau khi khởi tạo.
- Có thể tạo service trong unit test bằng cách truyền một dependency giả hoặc mock.
- Ứng dụng phát hiện sớm lỗi thiếu dependency hoặc có nhiều bean không thể phân giải.

### Vòng đời và scope

Mặc định, bean Spring có scope `singleton`: một instance được quản lý trong một ApplicationContext. Khi nhiều service inject cùng một bean singleton, container thường cung cấp cùng instance đó. Spring còn có các scope khác như `prototype`, `request` hoặc `session` trong những môi trường phù hợp.

Các thành phần client và service không giữ trạng thái riêng cho từng yêu cầu thường phù hợp với cách đăng ký singleton. Dữ liệu thay đổi theo từng lần gọi nên được truyền qua tham số của phương thức thay vì lưu vào field dùng chung. Cần xem tài liệu của từng implementation trước khi tự quản lý trạng thái hoặc chia sẻ đối tượng có hành vi không an toàn khi dùng đồng thời.

## 6. Đăng ký ChatClient thành bean riêng

Nếu nhiều service cần dùng cùng một cách thiết lập mặc định, ứng dụng có thể tạo `ChatClient` bean trong một lớp `@Configuration`. Khi đó, service nhận trực tiếp client đã cấu hình thay vì tự gọi `builder.build()`.

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AiClientConfiguration {

    @Bean
    ChatClient productChatClient(ChatClient.Builder builder) {
        return builder
                .defaultSystem("Bạn hỗ trợ nhóm thương mại điện tử viết nội dung sản phẩm.")
                .build();
    }
}
```

Service có thể inject `ChatClient` bean này qua constructor. Cách làm giúp tập trung cấu hình mặc định, đặt tên client theo mục đích nghiệp vụ và giữ service gọn hơn. Tùy phiên bản Spring AI, các phương thức builder có thể thay đổi; hãy dùng API của phiên bản đã khai báo trong dự án.

Khi ứng dụng chỉ có một bean `ChatClient` phù hợp, có thể inject theo kiểu. Khi có nhiều client, nên chỉ rõ bean cần dùng bằng `@Qualifier`:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
public class ProductCopyService {

    private final ChatClient chatClient;

    public ProductCopyService(
            @Qualifier("productChatClient") ChatClient chatClient) {
        this.chatClient = chatClient;
    }
}
```

Tên trong `@Qualifier` phải khớp với tên bean được đăng ký. Có thể dùng `@Primary` để chỉ định một bean mặc định khi có nhiều ứng viên cùng kiểu, nhưng `@Qualifier` thường diễn đạt ý định rõ hơn tại điểm inject.

## 7. Tùy chỉnh hoặc thay thế bean mặc định

Auto-configuration được thiết kế để cung cấp mặc định hợp lý. Khi ứng dụng cần cách tạo model hoặc client riêng, có thể khai báo bean trong `@Configuration`. Một số cấu hình Spring Boot dùng `@ConditionalOnMissingBean` nên sẽ không tạo bean mặc định cùng kiểu khi đã có bean do ứng dụng cung cấp.

Ví dụ khái quát về việc tạo một client từ một `ChatModel` đã có trong context:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class CustomChatClientConfiguration {

    @Bean
    ChatClient internalKnowledgeClient(ChatModel chatModel) {
        return ChatClient.builder(chatModel).build();
    }
}
```

Đoạn mã giả định ApplicationContext có đúng một bean `ChatModel` phù hợp để inject. Nếu có nhiều model, cần chỉ định model bằng `@Qualifier` hoặc một cấu hình có tên rõ ràng. Ngoài ra, việc khai báo bean tùy chỉnh có thể khiến một phần auto-configuration tương ứng lùi lại; cần kiểm tra điều kiện cụ thể của phiên bản Spring AI đang dùng.

Không nên khai báo bean thay thế chỉ để lặp lại cấu hình mặc định. Chỉ tùy chỉnh khi có yêu cầu cụ thể như dùng endpoint riêng, áp dụng chính sách retry hoặc timeout riêng, chọn model theo nghiệp vụ hay tích hợp một `ChatModel` tự triển khai.

## 8. Khi ứng dụng dùng nhiều provider hoặc nhiều ChatModel

Một ứng dụng có thể cần nhiều model cho các mục đích khác nhau, ví dụ một model xử lý hội thoại hỗ trợ khách hàng và một model khác tóm tắt tài liệu. Khi đó, mỗi model cần được quản lý với định danh rõ ràng.

Các nguyên tắc nên áp dụng:

- Chọn starter và cấu hình riêng cho từng provider cần sử dụng.
- Đặt tên bean có ý nghĩa nghiệp vụ hoặc thể hiện provider/model.
- Dùng `@Qualifier` tại constructor để chọn chính xác bean cần inject.
- Nếu muốn một ứng viên được inject mặc định, cân nhắc `@Primary` và ghi rõ lý do.
- Tạo `ChatClient` gắn với `ChatModel` mong muốn khi cần các client phục vụ những tác vụ khác nhau.
- Không giả định rằng mọi provider hỗ trợ cùng tham số, model options hoặc giới hạn context window.

Ví dụ, hai service có thể inject hai client bean khác nhau:

```java
public SupportService(
        @Qualifier("supportChatClient") ChatClient supportChatClient) {
    this.chatClient = supportChatClient;
}

public SummarizationService(
        @Qualifier("summaryChatClient") ChatClient summaryChatClient) {
    this.chatClient = summaryChatClient;
}
```

Đây là phần chữ ký constructor minh họa cách chọn bean. Các bean `supportChatClient` và `summaryChatClient` cần được khai báo trong cấu hình ứng dụng và gắn với model tương ứng. Khi thiết lập nhiều provider, hãy kiểm tra điều kiện auto-configuration để tránh vô tình làm một provider lùi lại vì một bean cùng kiểu đã được tạo.

## 9. Theo dõi và chẩn đoán auto-configuration

Khi ứng dụng không tạo được bean mong muốn, hãy kiểm tra theo thứ tự:

1. **Dependency:** starter có nằm trong runtime classpath không? Phiên bản Spring AI có tương thích với Spring Boot và các dependency khác không?
2. **Cấu hình:** tên property có đúng với provider không? Biến môi trường có được truyền vào tiến trình ứng dụng không?
3. **Điều kiện auto-configuration:** cấu hình provider có được áp dụng không? Có điều kiện class hoặc property nào chưa thỏa mãn không?
4. **Bean trong context:** ứng dụng đã khai báo bean cùng kiểu khiến auto-configuration lùi lại chưa? Có nhiều bean khiến constructor injection bị mơ hồ không?
5. **Kết nối provider:** endpoint, thông tin xác thực, quyền truy cập model và giới hạn dịch vụ có hợp lệ không?

Spring Boot có thể cung cấp báo cáo điều kiện auto-configuration khi bật chế độ debug lúc khởi động. Báo cáo này giúp xác định cấu hình nào được áp dụng hoặc bị loại và lý do. Log của ứng dụng cũng cần được kiểm tra để phân biệt lỗi khởi tạo context với lỗi phát sinh khi gửi request đến provider.

Một số tình huống thường gặp:

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Không inject được `ChatModel` | Thiếu starter, auto-configuration không thỏa điều kiện hoặc cấu hình provider chưa đúng. | Kiểm tra dependency, property và condition report. |
| Không inject được `ChatClient.Builder` | Chưa có chat model phù hợp hoặc auto-configuration cung cấp builder không được kích hoạt. | Kiểm tra bean `ChatModel` và cấu hình Spring AI. |
| `NoUniqueBeanDefinitionException` | Có nhiều bean cùng kiểu mà không có lựa chọn rõ ràng. | Dùng `@Qualifier` hoặc `@Primary` phù hợp. |
| Ứng dụng không khởi động vì thiếu API key | Biến môi trường hoặc property bắt buộc chưa được cung cấp. | Kiểm tra cấu hình môi trường mà không in bí mật vào log. |
| Context khởi động nhưng gọi model thất bại | Sai endpoint, credential, model, quyền truy cập hoặc lỗi mạng/dịch vụ. | Kiểm tra response lỗi, cấu hình kết nối và trạng thái provider. |

Không nên bật log nhạy cảm hoặc ghi request/response chứa dữ liệu riêng tư chỉ để chẩn đoán. Nếu cần quan sát cấu hình, chỉ ghi tên provider, tên model và trạng thái cần thiết; che API key, token xác thực và dữ liệu người dùng.

## 10. Kiểm thử cấu hình và service

Có thể kiểm thử service theo hai cấp độ:

- **Unit test:** tạo service với `ChatClient` giả hoặc mock để kiểm tra logic xử lý của ứng dụng mà không gọi provider thật.
- **Context test:** khởi tạo ApplicationContext với cấu hình phù hợp để xác minh bean được đăng ký và inject đúng. Có thể dùng cấu hình test hoặc mock bean cho những dependency không cần kết nối mạng.

Kiểm thử auto-configuration tích hợp thật với provider cần quản lý credential và chi phí. Trong pipeline thông thường, nên ưu tiên test không phụ thuộc mạng; các kiểm thử gọi provider thật nên chạy có chủ đích với credential được quản lý an toàn.

Khi kiểm tra nhiều provider, nên xác nhận service nhận đúng bean bằng qualifier. Một context khởi động thành công chưa chứng minh API key hợp lệ, model có quyền truy cập hoặc request thực tế luôn thành công; các điều kiện đó cần được kiểm tra ở tầng tích hợp phù hợp.

## 11. Ghi nhớ

Starter đưa các dependency tích hợp provider vào ứng dụng. Auto-configuration của Spring Boot đánh giá classpath, thuộc tính và bean đã có để đăng ký cấu hình mặc định. Spring IoC tạo và quản lý bean, sau đó inject chúng vào service thông qua constructor hoặc cơ chế dependency injection khác.

Với Spring AI, starter provider giúp ứng dụng có implementation của `ChatModel` và các thành phần hỗ trợ. `ChatClient.Builder` có thể được auto-configuration cung cấp để tạo client. Khi cần tùy chỉnh, ứng dụng khai báo bean riêng, dùng `@Qualifier` hoặc `@Primary` để phân giải nhiều ứng viên và kiểm tra điều kiện auto-configuration trước khi thay thế cấu hình mặc định.

## Câu hỏi tự kiểm tra

1. Starter Spring AI giải quyết phần việc nào trong tích hợp với provider?
2. Auto-configuration dựa trên những điều kiện chính nào để đăng ký bean?
3. Vì sao khai báo một bean tùy chỉnh có thể khiến bean mặc định của auto-configuration không được tạo?
4. Khi có hai bean `ChatClient`, làm thế nào để service chọn đúng bean?
5. Vì sao việc ApplicationContext khởi động thành công chưa đủ chứng minh lời gọi provider sẽ thành công?
