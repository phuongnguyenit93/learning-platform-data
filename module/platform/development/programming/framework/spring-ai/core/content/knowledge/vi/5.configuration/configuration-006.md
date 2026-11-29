# Bật, tắt hoặc thay thế tự động cấu hình khi cần

Spring Boot tự động tạo nhiều bean dựa trên dependency có trong classpath, cấu hình ứng dụng và những bean đã được khai báo. Spring AI tận dụng cơ chế này để cấu hình model, provider và các thành phần hỗ trợ. Nhờ auto-configuration, ứng dụng có thể bắt đầu gọi mô hình mà không phải tự tạo mọi đối tượng từ đầu.

Khi ứng dụng cần kiểm soát sâu hơn, bạn có thể loại trừ một auto-configuration, bật tính năng theo điều kiện hoặc cung cấp bean của riêng mình để thay thế cấu hình mặc định. Bài học này giải thích cách các lựa chọn đó hoạt động và cách kiểm tra bean thực tế trong Spring context.

Sau bài học, bạn có thể:

- Hiểu auto-configuration được kích hoạt như thế nào trong Spring Boot và Spring AI.
- Bật cấu hình thông qua starter và các điều kiện cần thiết.
- Loại trừ một auto-configuration bằng annotation hoặc application property.
- Thay thế ChatModel hoặc ChatClient bằng bean do ứng dụng quản lý.
- Bật/tắt phần tích hợp AI của ứng dụng theo property hoặc profile.
- Chẩn đoán vì sao một cấu hình được áp dụng hoặc bị bỏ qua.

## 1. Auto-configuration hoạt động như thế nào?

Spring Boot đăng ký các lớp auto-configuration được khai báo bởi thư viện trên classpath. Mỗi lớp có thể định nghĩa bean dựa trên các điều kiện. Các điều kiện thường gặp gồm:

| Điều kiện | Ý nghĩa |
|---|---|
| `@ConditionalOnClass` | Chỉ áp dụng khi class hoặc thư viện cần thiết có trên classpath. |
| `@ConditionalOnMissingBean` | Chỉ tạo bean mặc định khi chưa có bean phù hợp trong context. |
| `@ConditionalOnBean` | Chỉ áp dụng khi một bean phụ thuộc đã tồn tại. |
| `@ConditionalOnProperty` | Chỉ áp dụng khi property có giá trị đáp ứng điều kiện. |
| `@ConditionalOnWebApplication` | Chỉ áp dụng cho loại ứng dụng web tương ứng. |

Spring AI thường cung cấp auto-configuration thông qua starter của provider. Khi starter có trong dependency graph, các lớp cấu hình tương ứng có thể được xét đến. Việc bean có thực sự được tạo hay không còn phụ thuộc vào các điều kiện, property và bean do ứng dụng khai báo.

Trong một ứng dụng Spring Boot thông thường, `@SpringBootApplication` đã bao gồm `@EnableAutoConfiguration`. Bạn không cần thêm annotation này lần nữa chỉ để bật Spring AI.

Luồng khái quát:

~~~mermaid
flowchart TD
    A["Ứng dụng khởi động"] --> B["Đọc auto-configuration trên classpath"]
    B --> C["Đánh giá các điều kiện"]
    C --> D{"Điều kiện đạt?"}
    D -->|Không| E["Bỏ qua cấu hình đó"]
    D -->|Có| F{"Đã có bean người dùng?"}
    F -->|Có và cấu hình dùng MissingBean| G["Giữ bean người dùng"]
    F -->|Chưa có| H["Đăng ký bean mặc định"]
    G --> I["Spring ApplicationContext"]
    H --> I
    E --> I
~~~

Auto-configuration là cấu hình có điều kiện, không phải một bộ bean luôn được tạo vô điều kiện. Hiểu điều kiện của cấu hình đang dùng là bước đầu tiên trước khi loại trừ hoặc thay thế nó.

## 2. Bật auto-configuration của Spring AI

### 2.1. Thêm starter phù hợp

Starter đưa các thư viện cần thiết của provider vào classpath và cho phép Spring Boot xét auto-configuration tương ứng. Ví dụ dưới đây minh họa một ứng dụng Maven sử dụng starter model OpenAI:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-openai</artifactId>
</dependency>
~~~

Phiên bản dependency được quản lý bởi Spring AI BOM đã cấu hình trong dự án. Tên starter có thể thay đổi theo dòng phát hành; hãy dùng đúng artifact của phiên bản Spring AI đang chọn.

Với Gradle, khai báo dependency tương ứng trong cấu hình ứng dụng:

~~~kotlin
dependencies {
    implementation("org.springframework.ai:spring-ai-starter-model-openai")
}
~~~

Chỉ thêm starter cho provider mà ứng dụng thực sự sử dụng. Một starter không tự bảo đảm rằng model đã sẵn sàng gọi; ứng dụng vẫn cần cấu hình thông tin xác thực, model name và các property cần thiết của provider.

### 2.2. Cấu hình provider

Thông tin cấu hình thường đặt trong `application.yml` hoặc nguồn cấu hình theo môi trường:

~~~yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL}
~~~

Đây là ví dụ minh họa cấu trúc property cho provider; hãy đối chiếu tên property với tài liệu của đúng phiên bản Spring AI và starter đã chọn. Đặt API key trong biến môi trường hoặc secret manager, không ghi khóa thật vào file cấu hình được commit.

Khi starter, classpath và cấu hình hợp lệ, auto-configuration có thể tạo `ChatModel` và các bean hỗ trợ. Sau khi khởi động, có thể inject `ChatClient.Builder` do Spring AI cung cấp:

~~~java
@Service
public class AssistantService {

    private final ChatClient chatClient;

    public AssistantService(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public String ask(String question) {
        return chatClient.prompt()
            .user(question)
            .call()
            .content();
    }
}
~~~

Nếu bean không xuất hiện, hãy kiểm tra dependency đã được phân giải, cấu hình provider, property và condition evaluation report trước khi thêm bean thủ công.

## 3. Tắt một auto-configuration

Có nhiều cách loại trừ auto-configuration. Chỉ loại trừ lớp cần thiết vì một cấu hình có thể cung cấp nhiều bean mà các phần khác của ứng dụng đang phụ thuộc.

### 3.1. Dùng `exclude` trong `@SpringBootApplication`

Khi class auto-configuration có trên compile classpath, có thể tham chiếu trực tiếp:

~~~java
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.autoconfigure.jdbc.DataSourceAutoConfiguration;

@SpringBootApplication(
    exclude = DataSourceAutoConfiguration.class
)
public class Application {
    public static void main(String[] args) {
        SpringApplication.run(Application.class, args);
    }
}
~~~

Ví dụ trên loại trừ auto-configuration của DataSource để minh họa cơ chế Spring Boot. Với Spring AI, hãy xác định đúng lớp auto-configuration của tính năng/provider cần tắt từ condition report hoặc tài liệu của phiên bản đang sử dụng, rồi thay vào danh sách `exclude`.

### 3.2. Dùng `excludeName`

Nếu không muốn tham chiếu trực tiếp class, có thể loại trừ theo tên đầy đủ:

~~~java
@SpringBootApplication(
    excludeName = "fully.qualified.AutoConfigurationClassName"
)
public class Application {
}
~~~

Chuỗi `fully.qualified.AutoConfigurationClassName` là placeholder để minh họa, không phải tên lớp có thể dùng nguyên trạng. Hãy thay bằng fully qualified class name chính xác của auto-configuration cần loại trừ. Dùng `excludeName` hữu ích khi cấu hình được chọn theo môi trường hoặc khi không muốn tạo tham chiếu compile-time đến class đó.

### 3.3. Dùng application property

Có thể cấu hình danh sách loại trừ trong `application.yml`:

~~~yaml
spring:
  autoconfigure:
    exclude:
      - fully.qualified.AutoConfigurationClassName
~~~

Hoặc truyền property khi chạy:

~~~bash
java -jar app.jar --spring.autoconfigure.exclude=fully.qualified.AutoConfigurationClassName
~~~

Tên lớp trong ví dụ vẫn là placeholder và phải được thay bằng tên auto-configuration thật. Property này phù hợp khi muốn thay đổi theo profile hoặc môi trường triển khai mà không sửa mã nguồn.

Ví dụ cấu hình theo profile:

~~~yaml
# application-test.yml
spring:
  autoconfigure:
    exclude:
      - fully.qualified.AutoConfigurationClassName
~~~

Không nên loại trừ một lớp Spring AI chỉ vì tên bean mặc định gây nhầm lẫn. Trước hết hãy kiểm tra bean nào được tạo và liệu cấu hình đó có hỗ trợ `@ConditionalOnMissingBean` để ứng dụng cung cấp bean thay thế hay không.

## 4. Thay thế bean mặc định bằng cấu hình của ứng dụng

Một cách thường dùng để tùy chỉnh auto-configuration là khai báo bean riêng. Nhiều cấu hình Spring Boot/Spring AI sử dụng `@ConditionalOnMissingBean`; nếu ứng dụng đã cung cấp bean phù hợp, bean mặc định có thể không được tạo.

Ví dụ khai báo một `ChatModel` do ứng dụng quản lý:

~~~java
@Configuration
public class CustomAiConfiguration {

    @Bean
    ChatModel customChatModel(ProviderSdkClient providerClient) {
        return new CustomProviderChatModel(providerClient);
    }
}
~~~

`ProviderSdkClient` và `CustomProviderChatModel` trong ví dụ là các kiểu minh họa cho adapter của ứng dụng. Trong dự án thực tế, adapter cần triển khai contract `ChatModel` phù hợp với phiên bản Spring AI đang dùng và chuyển đổi request/response theo API của provider.

Khi auto-configuration của provider có điều kiện `@ConditionalOnMissingBean(ChatModel.class)`, bean `ChatModel` của ứng dụng có thể khiến cấu hình mặc định lùi lại. Tuy nhiên, không nên giả định mọi auto-configuration đều có điều kiện giống nhau. Kiểm tra điều kiện của đúng cấu hình trước khi dựa vào hành vi back-off.

Nên khai báo kiểu trả về của phương thức `@Bean` là abstraction mà cấu hình cần phát hiện, ví dụ `ChatModel`, thay vì chỉ khai báo kiểu triển khai quá cụ thể. Điều này giúp condition evaluation nhận diện đúng bean trong quá trình đăng ký cấu hình.

### 4.1. Tùy chỉnh ChatClient

Nếu muốn dùng model đã được cấu hình nhưng áp dụng system prompt hoặc default option riêng, có thể tự tạo `ChatClient`:

~~~java
@Configuration
public class AssistantClientConfiguration {

    @Bean
    ChatClient assistantChatClient(ChatModel chatModel) {
        return ChatClient.builder(chatModel)
            .defaultSystem("""
                Bạn là trợ lý kỹ thuật.
                Trả lời rõ ràng bằng tiếng Việt.
                Nếu thiếu dữ liệu, hãy nói rõ giới hạn.
                """)
            .build();
    }
}
~~~

Bean trên tạo một client có cấu hình mặc định riêng dựa trên `ChatModel` được inject. Nếu ứng dụng vẫn inject `ChatClient.Builder` do auto-configuration cung cấp ở nơi khác, việc tạo bean `ChatClient` không nhất thiết thay thế builder đó. Hãy quyết định rõ thành phần nào là điểm dùng chung và inject đúng bean theo thiết kế.

### 4.2. Có nhiều ChatModel

Nếu ứng dụng dùng nhiều provider, khai báo tên bean và inject bằng `@Qualifier` để chọn model rõ ràng:

~~~java
@Configuration
public class MultiModelConfiguration {

    @Bean("supportChatClient")
    ChatClient supportChatClient(
            @Qualifier("supportChatModel") ChatModel model) {
        return ChatClient.builder(model).build();
    }

    @Bean("internalChatClient")
    ChatClient internalChatClient(
            @Qualifier("internalChatModel") ChatModel model) {
        return ChatClient.builder(model).build();
    }
}
~~~

Ví dụ giả định hai bean `supportChatModel` và `internalChatModel` đã được cấu hình từ hai provider hoặc hai cấu hình model khác nhau. Nếu có nhiều bean cùng kiểu mà injection không chỉ rõ bean, Spring có thể báo lỗi không xác định được candidate. Có thể dùng `@Qualifier` tại điểm inject hoặc `@Primary` để chọn mặc định, nhưng chỉ dùng `@Primary` khi thực sự có một model mặc định rõ ràng.

## 5. Bật hoặc tắt phần tích hợp AI theo property

Đôi khi ứng dụng vẫn cần dependency provider trong build nhưng chỉ muốn bật chức năng AI ở một số môi trường. Có thể đặt điều kiện cho cấu hình do ứng dụng sở hữu:

~~~java
@Configuration
@ConditionalOnProperty(
    prefix = "app.ai",
    name = "enabled",
    havingValue = "true",
    matchIfMissing = false
)
public class ApplicationAiFeatureConfiguration {

    @Bean
    AssistantService assistantService(ChatClient.Builder builder) {
        return new AssistantService(builder.build());
    }
}
~~~

Trong `application.yml`:

~~~yaml
app:
  ai:
    enabled: false
~~~

Khi property là `false` hoặc không được khai báo, cấu hình trên không đăng ký `AssistantService`. Khi đặt `app.ai.enabled=true`, bean được tạo nếu các dependency cần thiết cũng tồn tại.

Điều kiện này chỉ bật/tắt phần tích hợp do ứng dụng định nghĩa. Nó không tự động tắt mọi auto-configuration của Spring AI hoặc ngăn starter tạo bean model. Nếu mục tiêu là không khởi tạo provider ở một môi trường, hãy cân nhắc không đưa starter vào runtime của môi trường đó hoặc loại trừ đúng auto-configuration của provider sau khi đã xác minh tác động.

Có thể kết hợp profile:

~~~yaml
# application-dev.yml
app:
  ai:
    enabled: true
~~~

~~~yaml
# application-test.yml
app:
  ai:
    enabled: false
~~~

Đối với test, một lựa chọn khác là cung cấp bean giả/mock thay cho model thật để test không gọi dịch vụ bên ngoài. Cách này giúp kiểm tra luồng nghiệp vụ mà không cần API key hoặc chi phí provider.

## 6. Property riêng của Spring AI và khác biệt phiên bản

Spring AI có các property để cấu hình provider, model, options và một số tính năng của client. Tên property, giá trị mặc định và khả năng bật/tắt auto-configuration có thể thay đổi theo phiên bản.

Không nên tự suy ra một property bật/tắt chỉ từ tên bean hoặc từ ví dụ của một release khác. Trước khi thêm property như một công tắc auto-configuration:

1. Tra cứu reference của đúng phiên bản Spring AI trong dự án.
2. Xác nhận property có thực sự điều khiển auto-configuration cần tắt hay chỉ thay đổi hành vi của bean.
3. Kiểm tra giá trị mặc định và cách property tương tác với starter khác.
4. Chạy ứng dụng với cấu hình bật và tắt để quan sát bean trong context.

Nếu không có property chuyên biệt được tài liệu hóa cho mục tiêu đó, dùng cơ chế Spring Boot như `spring.autoconfigure.exclude` hoặc cung cấp bean tùy chỉnh theo điều kiện phù hợp.

## 7. Kiểm tra auto-configuration đã được áp dụng

Khi một bean xuất hiện hoặc không xuất hiện ngoài dự kiến, hãy xem condition evaluation report.

### 7.1. Bật debug report

Chạy ứng dụng với tham số `--debug`:

~~~bash
java -jar app.jar --debug
~~~

Spring Boot in ra báo cáo các auto-configuration khớp và không khớp. Tìm tên lớp cấu hình liên quan, sau đó đọc lý do điều kiện đạt hoặc thất bại. Báo cáo này giúp xác định:

- Class cần thiết có trên classpath hay không.
- Property có giá trị đúng hay không.
- Bean phụ thuộc đã tồn tại hay chưa.
- Một bean do ứng dụng khai báo đã khiến cấu hình mặc định back-off hay chưa.
- Cấu hình có bị loại trừ rõ ràng hay không.

Có thể dùng log level DEBUG cho package auto-configuration trong quá trình điều tra, nhưng nên tắt hoặc hạ mức log sau khi chẩn đoán nếu log quá nhiều.

### 7.2. Actuator conditions endpoint

Nếu ứng dụng đã dùng Spring Boot Actuator, endpoint conditions có thể cung cấp thông tin điều kiện ở runtime. Ví dụ cấu hình expose endpoint:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,conditions
~~~

Endpoint này có thể tiết lộ tên class, property và cấu trúc ứng dụng. Chỉ expose trong môi trường phát triển hoặc bảo vệ bằng xác thực và phân quyền phù hợp; không công khai endpoint chẩn đoán trên Internet.

### 7.3. Kiểm tra bean trong ApplicationContext

Có thể kiểm tra số lượng và tên bean theo kiểu:

~~~java
Map<String, ChatModel> models =
    applicationContext.getBeansOfType(ChatModel.class);

models.forEach((name, model) ->
    log.info("ChatModel bean registered: {}", name)
);
~~~

Trong môi trường thật, tránh log nội dung prompt, API key hoặc dữ liệu người dùng khi kiểm tra cấu hình. Tên bean và loại bean thường đủ để xác nhận cấu trúc context.

## 8. Kiểm thử cấu hình bật/tắt và thay thế

Kiểm thử cấu hình giúp phát hiện thay đổi dependency hoặc property làm bean biến mất ngoài dự kiến. Có thể dùng `@SpringBootTest` với các property khác nhau hoặc `ApplicationContextRunner` để kiểm tra cấu hình cô lập.

Ví dụ kiểm tra feature do ứng dụng quản lý:

~~~java
@SpringBootTest(properties = "app.ai.enabled=false")
class AiFeatureDisabledTest {

    @Autowired
    ApplicationContext context;

    @Test
    void assistantServiceIsNotRegistered() {
        assertThat(context.getBeansOfType(AssistantService.class))
            .isEmpty();
    }
}
~~~

Với trường hợp thay thế model, kiểm tra bean tùy chỉnh được chọn và không có model mặc định ngoài dự kiến. Nếu ứng dụng cố ý chạy nhiều model, kiểm tra đủ các bean và xác nhận từng `ChatClient` nhận đúng model qua qualifier.

Một số tình huống cần có trong bộ test:

| Tình huống | Kết quả cần xác nhận |
|---|---|
| Starter và property hợp lệ | Model/client cần thiết được đăng ký. |
| Tắt feature của ứng dụng | Service AI cấp ứng dụng không được đăng ký. |
| Cung cấp bean tùy chỉnh | Auto-configuration có điều kiện back-off đúng như mong đợi. |
| Loại trừ provider auto-configuration | Bean của cấu hình đó không còn; các bean không liên quan vẫn hoạt động. |
| Có nhiều ChatModel | Qualifier chọn đúng model cho từng client. |
| Thiếu API key hoặc cấu hình bắt buộc | Ứng dụng báo lỗi cấu hình rõ ràng hoặc không khởi tạo provider theo hành vi đã thiết kế. |

Không cần gọi provider thật cho mọi bài test context. Dùng mock hoặc bean giả cho kiểm thử cấu hình; dành integration test riêng cho việc xác nhận kết nối provider và hành vi API.

## 9. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Không có `ChatModel` bean | Thiếu starter, property chưa hợp lệ, auto-configuration bị loại trừ hoặc thiếu điều kiện classpath. | Kiểm tra dependency graph, cấu hình provider và condition report. |
| Có nhiều bean `ChatModel` và injection bị ambiguous | Nhiều provider hoặc nhiều cấu hình model cùng đăng ký bean. | Dùng `@Qualifier` hoặc `@Primary` với chủ đích rõ ràng. |
| Bean mặc định vẫn xuất hiện sau khi thêm bean riêng | Auto-configuration không dùng `@ConditionalOnMissingBean` cho loại bean đó hoặc bean tùy chỉnh chưa được component scan. | Đọc điều kiện cấu hình, kiểm tra package scan và condition report. |
| Ứng dụng lỗi khi dùng `excludeName` | Tên lớp sai hoặc không phải auto-configuration có thể loại trừ. | Lấy fully qualified name từ report của đúng phiên bản. |
| Tắt service nhưng provider vẫn khởi tạo | Chỉ tắt cấu hình feature của ứng dụng; starter vẫn kích hoạt auto-configuration model. | Loại trừ đúng provider auto-configuration hoặc điều chỉnh dependency runtime theo môi trường. |
| Test hoạt động khác production | Profile, environment variable, property source hoặc dependency runtime khác nhau. | So sánh cấu hình đã nạp và dependency graph giữa các môi trường. |

Tránh bật bean overriding toàn cục chỉ để che lỗi trùng bean. Khi có hai bean cùng tên hoặc cùng vai trò, hãy quyết định bean nào cần tồn tại và điều chỉnh điều kiện, tên bean hoặc qualifier.

## 10. Bài tập thực hành

Tạo ứng dụng Spring Boot dùng một provider Spring AI và thực hiện các bước:

1. Thêm starter và cấu hình provider bằng biến môi trường.
2. Xác nhận `ChatModel` và `ChatClient.Builder` được auto-configure.
3. Tạo bean `ChatClient` riêng với system prompt mặc định cho trợ lý.
4. Thêm property `app.ai.enabled` để bật/tắt service AI của ứng dụng.
5. Viết test cho cả hai trạng thái property.
6. Tạo một cấu hình model thay thế hoặc mock, sau đó xác nhận bean mặc định back-off nếu auto-configuration hỗ trợ điều kiện đó.
7. Chạy ứng dụng với `--debug`, tìm điều kiện liên quan và ghi lại lý do cấu hình được áp dụng.
8. Thử loại trừ một auto-configuration trong profile test, rồi xác nhận các bean liên quan thay đổi đúng như dự kiến.

Kết quả cần có là cấu hình bật/tắt rõ ràng, bean được chọn có thể kiểm tra, và bộ test xác nhận hành vi của ApplicationContext.

## 11. Những điểm cần nhớ

- Starter đưa thư viện vào classpath; auto-configuration chỉ tạo bean khi các điều kiện phù hợp.
- `@SpringBootApplication` đã bao gồm `@EnableAutoConfiguration`.
- Có thể loại trừ cấu hình bằng `exclude`, `excludeName` hoặc `spring.autoconfigure.exclude`.
- Bean tùy chỉnh có thể khiến cấu hình mặc định back-off nếu auto-configuration dùng điều kiện như `@ConditionalOnMissingBean`.
- Dùng `@Qualifier` khi có nhiều ChatModel và cần chọn model cho từng ChatClient.
- `@ConditionalOnProperty` phù hợp để bật/tắt service AI do ứng dụng sở hữu; nó không tự tắt mọi auto-configuration của provider.
- Dùng `--debug`, Actuator conditions và kiểm tra ApplicationContext để biết cấu hình nào thực sự được áp dụng.
- Tên auto-configuration và property riêng của Spring AI phụ thuộc phiên bản; luôn xác minh với release đang dùng.
