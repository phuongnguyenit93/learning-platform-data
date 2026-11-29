# Khởi tạo ChatClient từ ChatClient.Builder do Spring cung cấp

`ChatClient` là API fluent mà service Spring Boot thường dùng để tạo prompt, gửi yêu cầu đến mô hình chat và lấy kết quả. Trong ứng dụng Spring AI có cấu hình Spring Boot phù hợp, provider integration tạo bean `ChatModel`, còn auto-configuration của Spring AI cung cấp `ChatClient.Builder` để ứng dụng xây dựng `ChatClient`.

Quy trình khởi tạo thường gồm ba việc: thêm starter của provider, cấu hình thông tin kết nối và inject `ChatClient.Builder` vào nơi cần tạo client. Sau khi gọi `build()`, ứng dụng có thể giữ `ChatClient` trong service hoặc đăng ký thành bean dùng chung. Việc hiểu điều kiện auto-configuration, vòng đời builder và cách chọn model giúp tránh lỗi thiếu bean, nhầm provider hoặc tạo client lặp lại theo từng request.

## 1. Phân biệt Builder và ChatClient

`ChatClient.Builder` là đối tượng cấu hình để tạo một `ChatClient`. Builder cho phép đặt các giá trị mặc định như chỉ dẫn hệ thống, advisor hoặc tùy chọn chat trước khi hoàn tất việc tạo client.

`ChatClient` là đối tượng ứng dụng sử dụng khi xử lý từng yêu cầu. Từ client, service bắt đầu một prompt mới, thêm message và chọn cách nhận kết quả:

```java
ChatClient chatClient = builder
    .defaultSystem("Bạn là trợ lý kỹ thuật, trả lời bằng tiếng Việt.")
    .build();

String answer = chatClient.prompt()
    .user("ChatClient trong Spring AI dùng để làm gì?")
    .call()
    .content();
```

Builder thuộc giai đoạn cấu hình và khởi tạo. `ChatClient` thuộc giai đoạn sử dụng. Thông thường, ứng dụng build client một lần khi tạo service hoặc khi khởi tạo Spring context, sau đó tái sử dụng client cho nhiều request. Mỗi request tạo một prompt riêng thông qua `chatClient.prompt()`.

## 2. Điều kiện để Spring cung cấp ChatClient.Builder

Auto-configuration chỉ hoạt động khi ứng dụng có đủ các thành phần cần thiết:

1. Ứng dụng chạy trên Spring Boot với các dependency Spring AI tương thích.
2. Classpath có starter hoặc integration của một provider chat.
3. Provider được cấu hình để Spring tạo được bean `ChatModel`.
4. Auto-configuration của Spring AI không bị loại trừ và các bean cần thiết không bị xung đột.

Provider starter thường đăng ký cấu hình kết nối, model chat và các thành phần hỗ trợ. Khi Spring context có một `ChatModel` phù hợp, Spring AI có thể auto-configure `ChatClient.Builder` dựa trên model đó.

Chỉ thêm `spring-ai-core` thường chưa đủ để kết nối một dịch vụ AI bên ngoài. Core cung cấp abstraction; provider integration mới cung cấp implementation và cấu hình kết nối cụ thể.

### 2.1. Thêm dependency của provider

Ví dụ với Maven và provider OpenAI trong dòng Spring AI sử dụng starter model:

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

`spring-ai.version` cần trỏ đến phiên bản Spring AI mà dự án chọn. BOM giúp các artifact Spring AI dùng cùng một phiên bản tương thích. Tên starter và cấu trúc dependency có thể khác ở những dòng Spring AI cũ; hãy theo tài liệu của đúng phiên bản đang dùng, không trộn starter cũ với artifact mới.

Nếu dùng provider khác, thay starter OpenAI bằng starter tương ứng. Chỉ thêm các provider thực sự cần thiết để tránh có nhiều cấu hình model cùng cạnh tranh trong Spring context.

### 2.2. Cấu hình thông tin kết nối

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

Các thuộc tính trên là ví dụ riêng cho provider OpenAI. Provider khác có thể dùng tên thuộc tính, endpoint, cơ chế xác thực và cấu hình model khác nhau. Đặt API key trong biến môi trường hoặc secret manager; không ghi giá trị bí mật trực tiếp vào file cấu hình được commit.

Khi ứng dụng khởi động, Spring Boot đọc cấu hình, tạo các bean provider cần thiết và cung cấp `ChatModel`. Từ đó auto-configuration của Spring AI có thể tạo `ChatClient.Builder` để ứng dụng inject.

## 3. Inject ChatClient.Builder và build client trong service

Cách đơn giản nhất là inject `ChatClient.Builder` qua constructor, cấu hình mặc định rồi gọi `build()`:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
public class DocumentationAssistant {
    private final ChatClient chatClient;

    public DocumentationAssistant(ChatClient.Builder builder) {
        this.chatClient = builder
            .defaultSystem("Bạn là trợ lý tài liệu kỹ thuật. "
                + "Trả lời bằng tiếng Việt, rõ ràng và có ví dụ khi cần.")
            .build();
    }

    public String answer(String question) {
        return chatClient.prompt()
            .user(question)
            .call()
            .content();
    }
}
```

Spring giải quyết tham số constructor từ application context. Service không cần tự tạo provider client hoặc tự quản lý API key. `ChatClient.Builder` đã được cấu hình với `ChatModel` mà auto-configuration chọn.

`defaultSystem(...)` đặt chỉ dẫn hệ thống mặc định cho các prompt được tạo từ client. Vì chỉ dẫn này áp dụng rộng, hãy giữ nó ở mức vai trò và nguyên tắc chung của client. Những dữ liệu thay đổi theo người dùng hoặc từng request nên được truyền trong prompt tương ứng.

Trong các phiên bản Spring AI hiện đại, bean `ChatClient.Builder` được cung cấp ở scope prototype để mỗi điểm inject nhận builder riêng. Điều này cho phép mỗi service cấu hình builder theo nhu cầu trước khi build client. Hãy kiểm tra tài liệu đúng phiên bản nếu dự án đang dùng release cũ.

## 4. Đăng ký ChatClient thành bean dùng chung

Khi nhiều service cần cùng một client với cấu hình mặc định thống nhất, có thể tạo bean `ChatClient` trong lớp cấu hình:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AiClientConfiguration {

    @Bean
    ChatClient documentationChatClient(ChatClient.Builder builder) {
        return builder
            .defaultSystem("Bạn là trợ lý tài liệu nội bộ. "
                + "Chỉ trả lời dựa trên ngữ cảnh được cung cấp.")
            .build();
    }
}
```

Service sử dụng bean đã tạo:

```java
@Service
public class DocumentationService {
    private final ChatClient chatClient;

    public DocumentationService(ChatClient documentationChatClient) {
        this.chatClient = documentationChatClient;
    }

    public String summarize(String document) {
        return chatClient.prompt()
            .user("Tóm tắt tài liệu sau:\n" + document)
            .call()
            .content();
    }
}
```

Nếu ứng dụng có nhiều bean `ChatClient`, hãy dùng `@Qualifier` để chỉ rõ bean cần inject:

```java
public DocumentationService(
        @Qualifier("documentationChatClient") ChatClient chatClient) {
    this.chatClient = chatClient;
}
```

Tên mặc định của bean do phương thức `@Bean` tạo ra là tên phương thức, trong ví dụ này là `documentationChatClient`. Dùng tên bean có ý nghĩa theo mục đích nghiệp vụ giúp cấu hình và kiểm tra dễ dàng hơn.

Chọn cách inject builder hay inject client bean tùy vào phạm vi sử dụng. Nếu client chỉ phục vụ một service, build ngay trong constructor là đủ. Nếu nhiều service cần cùng cấu hình, đăng ký bean trong lớp `@Configuration` giúp tập trung quản lý và tránh lặp lại cấu hình.

## 5. Cấu hình mặc định trên Builder

Builder hỗ trợ đặt cấu hình mặc định để các prompt được tạo từ client có hành vi nhất quán. Những lựa chọn thường gặp gồm:

| Nhóm cấu hình | Mục đích |
| --- | --- |
| System message mặc định | Định nghĩa vai trò, ngôn ngữ, phong cách và giới hạn chung |
| User message mặc định | Cung cấp mẫu yêu cầu mặc định khi phù hợp với tác vụ |
| Advisor mặc định | Bổ sung xử lý trước/sau lời gọi, quản lý hội thoại hoặc truy xuất ngữ cảnh |
| Chat options mặc định | Chọn model hoặc tham số sinh được provider hỗ trợ |
| Tool mặc định | Khai báo các công cụ mà client được phép sử dụng, nếu phiên bản và provider hỗ trợ |

Ví dụ đặt system message chung:

```java
ChatClient chatClient = builder
    .defaultSystem("Bạn là trợ lý hỗ trợ kỹ thuật. "
        + "Không tự suy đoán thông tin không có trong ngữ cảnh.")
    .build();
```

Khi cần thay đổi theo từng yêu cầu, có thể bổ sung chỉ dẫn và nội dung trong prompt:

```java
String answer = chatClient.prompt()
    .system("Với câu hỏi này, hãy trình bày câu trả lời thành ba bước.")
    .user("Hướng dẫn tạo một REST controller trong Spring Boot.")
    .call()
    .content();
```

Quy tắc kết hợp giữa giá trị mặc định và giá trị theo request phụ thuộc API cụ thể. Hãy xác minh hành vi ghi đè hoặc bổ sung của phiên bản đang dùng bằng test. Không đặt dữ liệu người dùng, token truy cập hoặc thông tin riêng tư vào cấu hình mặc định của client.

## 6. Tạo nhiều ChatClient cho nhiều mục đích

Một ứng dụng có thể cần các trợ lý với vai trò khác nhau, ví dụ trợ lý tài liệu, trợ lý chăm sóc khách hàng hoặc trợ lý phân tích. Có thể tạo nhiều `ChatClient` từ cùng một builder auto-configured nhưng đặt system message và advisor khác nhau:

```java
@Configuration
public class AssistantClientsConfiguration {

    @Bean
    ChatClient supportChatClient(ChatClient.Builder builder) {
        return builder
            .defaultSystem("Bạn là trợ lý chăm sóc khách hàng. "
                + "Trả lời lịch sự và ngắn gọn.")
            .build();
    }

    @Bean
    ChatClient engineeringChatClient(ChatClient.Builder builder) {
        return builder
            .defaultSystem("Bạn là trợ lý kỹ thuật Spring. "
                + "Giải thích chính xác và kèm ví dụ Java khi phù hợp.")
            .build();
    }
}
```

Các client trên dùng model mà builder nhận được từ auto-configuration, nhưng có chỉ dẫn mặc định riêng. Khi inject, dùng `@Qualifier("supportChatClient")` hoặc `@Qualifier("engineeringChatClient")` để chọn đúng client.

Nếu cần gắn từng client với các model/provider khác nhau, hãy inject `ChatModel` tương ứng một cách tường minh rồi tạo client từ model đó:

```java
@Bean
ChatClient internalChatClient(
        @Qualifier("internalChatModel") ChatModel chatModel) {
    return ChatClient.builder(chatModel)
        .defaultSystem("Bạn là trợ lý xử lý tài liệu nội bộ.")
        .build();
}
```

Để cách này hoạt động, ứng dụng phải có bean `ChatModel` với qualifier tương ứng. Có thể tạo các bean model qua cấu hình provider riêng hoặc implementation phù hợp. Không giả định rằng thêm hai starter provider tự động tạo ra hai bean model được đặt tên theo ý muốn.

Nếu Spring không thể chọn duy nhất một `ChatModel` cho auto-configuration, hãy giải quyết tính mơ hồ bằng cấu hình bean rõ ràng, `@Primary`, `@Qualifier` hoặc tự tạo client từ model được chỉ định. Tránh phụ thuộc vào thứ tự khởi tạo bean.

## 7. Vòng đời và cách tái sử dụng

Một cấu trúc phù hợp cho ứng dụng Spring Boot là:

1. Spring Boot khởi tạo application context.
2. Provider auto-configuration tạo `ChatModel` từ starter và thuộc tính cấu hình.
3. Spring AI cung cấp `ChatClient.Builder` dựa trên model đó.
4. Service hoặc lớp cấu hình nhận builder và gọi `build()`.
5. `ChatClient` được giữ trong bean của ứng dụng và tái sử dụng cho nhiều request.
6. Mỗi request gọi `prompt()` để tạo một luồng cấu hình prompt riêng.

Không cần gọi `builder.build()` cho mỗi request. Việc tạo client lặp lại không mang lại lợi ích cho vòng đời request và có thể làm cấu hình phân tán, khó kiểm soát. Hãy build ở constructor hoặc phương thức `@Bean`, rồi lưu client trong field `final`.

Builder là đối tượng cấu hình có thể thay đổi trước khi build. Không chia sẻ một builder đang được nhiều request sửa đồng thời. `ChatClient` đã được build là đối tượng dùng để bắt đầu prompt; không đưa trạng thái riêng của một người dùng vào cấu hình dùng chung. Lịch sử hội thoại và dữ liệu theo phiên phải được truyền qua cơ chế quản lý hội thoại phù hợp.

## 8. Kiểm thử việc khởi tạo ChatClient

Kiểm thử khởi tạo nên xác minh Spring context có thể cung cấp builder/client và service nhận đúng bean. Không cần gửi request đến model thật chỉ để chứng minh `build()` thành công.

Một số trường hợp nên có trong bộ kiểm thử:

- Application context khởi động được với provider starter và cấu hình test.
- Bean `ChatClient.Builder` tồn tại khi có `ChatModel` phù hợp.
- Service tạo được `ChatClient` và gọi được `prompt()`.
- Client dùng đúng system message mặc định và các cấu hình được dự kiến.
- Khi có nhiều client, qualifier ánh xạ đến đúng bean.
- Khi dùng nhiều `ChatModel`, ứng dụng chọn đúng model cho từng client.

Trong unit test, có thể mock `ChatModel` hoặc lớp service bao quanh để không gọi mạng. Trong context test, có thể cung cấp một model giả trong test configuration để kiểm tra việc tạo bean mà không cần API key thật. Integration test với provider thật nên được tách riêng, dùng credential từ môi trường kiểm thử và giới hạn số lần gọi để kiểm soát chi phí.

Ví dụ kiểm tra service ở mức unit test có thể tập trung vào hợp đồng nghiệp vụ: prompt chứa đúng câu hỏi, service lấy nội dung từ response và xử lý lỗi theo mong đợi. Cách tạo mock cho `ChatModel` hoặc `ChatClient` cần khớp API và phiên bản Spring Boot/Spring AI đang dùng.

## 9. Lỗi thường gặp khi inject Builder

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| `NoSuchBeanDefinitionException` cho `ChatClient.Builder` | Thiếu provider starter, chưa có `ChatModel` hoặc auto-configuration bị loại trừ | Kiểm tra dependency, cấu hình provider và điều kiện auto-configuration |
| Không tạo được `ChatModel` | Thiếu API key, sai endpoint/model hoặc cấu hình provider không hợp lệ | Kiểm tra thuộc tính theo provider và biến môi trường |
| Có nhiều bean `ChatModel` và injection bị mơ hồ | Spring không biết model nào được chọn | Dùng `@Primary`, `@Qualifier` hoặc tạo client từ model cụ thể |
| Nhiều service có chỉ dẫn mặc định khác nhau ngoài dự kiến | Dùng chung cấu hình client hoặc builder không đúng cách | Tạo client bean riêng theo vai trò và inject bằng qualifier |
| Ứng dụng khởi động được nhưng lời gọi model thất bại | Credential, mạng, quota hoặc model id sai | Kiểm tra log đã che bí mật, endpoint, quyền và trạng thái provider |
| Lỗi `NoSuchMethodError` hoặc `ClassNotFoundException` | Các artifact Spring AI không cùng phiên bản hoặc starter không tương thích | Dùng BOM thống nhất và kiểm tra dependency tree |

Phân biệt lỗi khởi tạo bean với lỗi khi gọi provider. Lỗi khởi tạo thường xuất hiện trong quá trình tạo Spring context; lỗi gọi model có thể chỉ xuất hiện khi request đầu tiên được gửi ra ngoài.

## 10. Bảo mật và cấu hình theo môi trường

API key phải được quản lý bằng biến môi trường, secret manager hoặc hệ thống quản lý bí mật của nền tảng. Không commit key vào `application.yml`, không ghi key trong log và không đưa key vào system message hoặc user prompt.

Nên tách cấu hình theo môi trường bằng profile hoặc nguồn cấu hình bên ngoài. Ví dụ, môi trường phát triển, kiểm thử và production có thể dùng endpoint, model, timeout và giới hạn chi phí khác nhau. Khi khởi tạo nhiều client, chỉ chia sẻ cấu hình mặc định thực sự chung; các chính sách dữ liệu và quyền truy cập phải gắn với đúng service hoặc client nghiệp vụ.

Không đưa dữ liệu nhạy cảm vào `defaultSystem` vì chỉ dẫn mặc định có thể được áp dụng cho mọi request của client. Dữ liệu của người dùng phải được kiểm soát theo phiên và quyền truy cập, tránh rò rỉ chéo giữa các cuộc hội thoại. Log nên ghi trạng thái, model, thời gian và mã tương quan; nội dung prompt/response cần được che hoặc bỏ qua nếu chứa dữ liệu riêng tư.

## 11. Quy trình thiết lập trong dự án mới

Khi thêm Spring AI vào một ứng dụng Spring Boot, có thể thực hiện theo trình tự sau:

1. Chọn provider dựa trên khả năng model, chi phí, độ trễ, chính sách dữ liệu và tính năng cần dùng.
2. Chọn phiên bản Spring AI tương thích với Spring Boot và import BOM để quản lý phiên bản artifact.
3. Thêm provider starter phù hợp và cấu hình API key qua biến môi trường hoặc secret manager.
4. Khởi động context và xác nhận provider tạo được bean `ChatModel`.
5. Inject `ChatClient.Builder`, đặt các mặc định cần thiết và gọi `build()`.
6. Đăng ký client thành bean nếu nhiều service cùng sử dụng; đặt tên và qualifier rõ ràng khi có nhiều client.
7. Viết unit/context test để xác minh việc khởi tạo và cấu hình; chạy integration test có kiểm soát trước khi triển khai.

Khi gặp lỗi, hãy xác định lỗi xuất hiện ở bước tạo context, tạo client hay gửi request. Ba giai đoạn này có nguyên nhân và cách xử lý khác nhau. Cấu trúc rõ ràng giúp thay provider, thêm client mới và kiểm soát hành vi AI mà không làm rối các service nghiệp vụ.

## 12. Tài liệu tham khảo

- [Spring AI Reference — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): khởi tạo `ChatClient`, sử dụng `ChatClient.Builder`, cấu hình mặc định và thực hiện lời gọi.
- [Spring AI Reference — Model API](https://docs.spring.io/spring-ai/reference/api/chatmodel.html): vai trò của `ChatModel` và các abstraction mô hình chat.
- [Spring AI Reference — Getting Started](https://docs.spring.io/spring-ai/reference/getting-started.html): dependency, starter và cấu hình ứng dụng Spring AI.

API, tên starter và thuộc tính cấu hình phụ thuộc phiên bản Spring AI. Khi áp dụng vào dự án, hãy đối chiếu tài liệu của đúng phiên bản dependency và provider đang sử dụng.
