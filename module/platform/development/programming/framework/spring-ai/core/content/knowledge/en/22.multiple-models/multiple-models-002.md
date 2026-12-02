# Đặt tên bean và phân giải bằng Qualifier

Một ứng dụng Spring AI có thể sử dụng nhiều `ChatModel` cùng lúc: model nhanh cho tác vụ đơn giản, model chất lượng cao cho nội dung phức tạp, hoặc các model từ nhiều provider để dự phòng và so sánh. Khi nhiều bean cùng triển khai interface `ChatModel`, Spring cần một quy tắc để chọn đúng bean cho từng dependency.

Spring giải quyết việc này bằng tên bean, `@Qualifier` và `@Primary`. Đặt tên rõ ràng giúp nhận diện từng model; `@Qualifier` chọn bean phù hợp tại điểm tiêm dependency; `@Primary` xác định lựa chọn mặc định khi một dependency đơn trị có nhiều ứng viên.

## 1. Vì sao cần nhiều ChatModel?

| Nhu cầu | Cách phân công model |
| --- | --- |
| Tối ưu chi phí | Model nhỏ, nhanh xử lý phân loại hoặc tóm tắt ngắn |
| Chất lượng đầu ra | Model mạnh xử lý lập luận hoặc nội dung quan trọng |
| Dự phòng | Model thứ hai tiếp nhận request khi model chính gặp sự cố |
| Chuyên biệt hóa | Model riêng cho code, văn bản hoặc đa phương thức |
| Thử nghiệm | Gửi cùng input đến hai model để đánh giá chất lượng |
| Lựa chọn theo người dùng | Chọn model theo gói dịch vụ hoặc cấu hình được phép |

Spring AI cung cấp interface chung `ChatModel`, vì vậy service có thể phụ thuộc vào abstraction này thay vì phụ thuộc trực tiếp vào `OpenAiChatModel` hoặc `AnthropicChatModel`. Khi nhiều model cùng kiểu, bean name và qualifier giúp Spring xác định implementation cần tiêm.

## 2. Bean name được tạo như thế nào?

Bean là đối tượng do Spring IoC container tạo và quản lý. Mỗi bean có một tên trong `ApplicationContext`.

Với `@Bean`, tên mặc định là tên method tạo bean:

~~~java
@Configuration
public class AiModelConfiguration {

    @Bean
    ChatModel fastChatModel() {
        return createFastModel();
    }

    @Bean
    ChatModel qualityChatModel() {
        return createQualityModel();
    }
}
~~~

Đây là đoạn rút gọn để minh họa quy tắc đặt tên; `createFastModel()` và `createQualityModel()` đại diện cho phần khởi tạo implementation cụ thể, được trình bày ở phần tiếp theo.

Hai bean có tên `fastChatModel` và `qualityChatModel`. Có thể khai báo tên rõ ràng và alias:

~~~java
@Bean("fastChatModel")
ChatModel fastChatModel() {
    return createFastModel();
}

@Bean(name = {"qualityChatModel", "preferredChatModel"})
ChatModel qualityChatModel() {
    return createQualityModel();
}
~~~

Tên đầu tiên là tên bean; các tên còn lại là alias của cùng một bean, không tạo thêm instance.

Với component scanning, có thể đặt tên bằng `@Component("...")` hoặc `@Service("...")`. Nếu không chỉ định tên, Spring mặc định dùng tên class với chữ cái đầu viết thường. Ví dụ `FastAnswerService` thường trở thành `fastAnswerService`.

Nên đặt tên bean theo vai trò như `fastChatModel`, `reasoningChatModel`, `fallbackChatModel`. Tên như `model1` hoặc `bean2` không cho biết bean được dùng trong trường hợp nào.

## 3. Đăng ký nhiều ChatModel với tên riêng

Ví dụ dưới đây tạo hai `OpenAiChatModel` dùng hai endpoint OpenAI-compatible khác nhau. Cả hai cùng triển khai `ChatModel` nhưng có model id, base URL và API key riêng.

~~~java
import org.springframework.ai.openai.OpenAiChatModel;
import org.springframework.ai.openai.OpenAiChatOptions;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AiModelConfiguration {

    @Bean("fastChatModel")
    OpenAiChatModel fastChatModel(
            @Value("${app.ai.fast.base-url}") String baseUrl,
            @Value("${app.ai.fast.api-key}") String apiKey,
            @Value("${app.ai.fast.model}") String modelName) {

        OpenAiChatOptions options = OpenAiChatOptions.builder()
            .baseUrl(baseUrl)
            .apiKey(apiKey)
            .model(modelName)
            .build();

        return OpenAiChatModel.builder()
            .options(options)
            .build();
    }

    @Bean("qualityChatModel")
    OpenAiChatModel qualityChatModel(
            @Value("${app.ai.quality.base-url}") String baseUrl,
            @Value("${app.ai.quality.api-key}") String apiKey,
            @Value("${app.ai.quality.model}") String modelName) {

        OpenAiChatOptions options = OpenAiChatOptions.builder()
            .baseUrl(baseUrl)
            .apiKey(apiKey)
            .model(modelName)
            .build();

        return OpenAiChatModel.builder()
            .options(options)
            .build();
    }
}
~~~

Đây là cấu hình tạo instance thủ công bằng builder của provider. Nếu ứng dụng đồng thời bật auto-configuration của starter cho cùng provider, cần kiểm tra điều kiện auto-configuration để tránh đăng ký thêm model mặc định ngoài các bean đã định nghĩa. Với provider khác nhau, mỗi bean có thể dùng implementation và options riêng nhưng vẫn được tiêm qua `ChatModel`.

Ví dụ cấu hình trong `application.yml`:

~~~yaml
app:
  ai:
    fast:
      base-url: https://api.example-fast.com/v1
      api-key: ${FAST_AI_API_KEY}
      model: fast-chat-model
    quality:
      base-url: https://api.example-quality.com/v1
      api-key: ${QUALITY_AI_API_KEY}
      model: quality-chat-model
~~~

Thay các giá trị mẫu bằng endpoint, model id và secret do môi trường triển khai cung cấp. Không commit API key thật vào source control.

## 4. Phân giải bằng @Qualifier

Bean name định danh bean trong container. `@Qualifier` là metadata giúp thu hẹp tập bean phù hợp khi Spring autowire theo kiểu dữ liệu.

Nếu service chỉ yêu cầu `ChatModel` trong khi context có hai bean cùng kiểu, Spring không thể tự quyết định:

~~~java
@Service
public class AnswerService {

    private final ChatModel chatModel;

    public AnswerService(ChatModel chatModel) {
        this.chatModel = chatModel;
    }
}
~~~

Khi không có quy tắc phân giải khác, ứng dụng có thể gặp `NoUniqueBeanDefinitionException` lúc khởi tạo context. Đặt qualifier tại tham số constructor:

~~~java
@Service
public class AnswerService {

    private final ChatModel chatModel;

    public AnswerService(
            @Qualifier("fastChatModel") ChatModel chatModel) {
        this.chatModel = chatModel;
    }
}
~~~

Spring trước hết tìm các bean tương thích kiểu `ChatModel`, sau đó dùng qualifier để lọc ứng viên. Khi không có metadata qualifier riêng, bean name có thể được dùng làm giá trị qualifier mặc định. Vì vậy `@Qualifier("fastChatModel")` có thể khớp bean tên `fastChatModel`.

`@Qualifier` không phải lệnh tra cứu tên bean độc lập với kiểu. Nó luôn hoạt động trong tập bean đã tương thích với kiểu dependency. Nếu cần tham chiếu bean theo tên với ngữ nghĩa name-based, `@Resource(name = "...")` là cơ chế khác; với constructor injection hoặc method có nhiều tham số, `@Qualifier` phù hợp hơn.

## 5. Tiêm nhiều model vào cùng service

Một service có thể cần cả model nhanh và model chất lượng cao. Đặt qualifier cho từng tham số constructor:

~~~java
@Service
public class CustomerSupportService {

    private final ChatModel fastModel;
    private final ChatModel qualityModel;

    public CustomerSupportService(
            @Qualifier("fastChatModel") ChatModel fastModel,
            @Qualifier("qualityChatModel") ChatModel qualityModel) {
        this.fastModel = fastModel;
        this.qualityModel = qualityModel;
    }

    public String classify(String message) {
        Prompt prompt = new Prompt(new UserMessage(
            "Phân loại yêu cầu sau thành một nhãn ngắn: " + message
        ));
        return fastModel.call(prompt).getResult().getOutput().getText();
    }

    public String prepareDetailedAnswer(String message) {
        Prompt prompt = new Prompt(new UserMessage(
            "Phân tích kỹ yêu cầu và đề xuất câu trả lời: " + message
        ));
        return qualityModel.call(prompt).getResult().getOutput().getText();
    }
}
~~~

Constructor injection làm rõ dependency bắt buộc của service. Khi class chỉ có một constructor, Spring không yêu cầu thêm `@Autowired`. `@Qualifier` đặt trên từng tham số nên việc chọn model không phụ thuộc tên biến Java.

Ví dụ tập trung vào wiring. Trong ứng dụng thực tế, cần kiểm tra response/generation trước khi lấy output text, đồng thời xử lý timeout, refusal và lỗi provider.

## 6. Dùng @Primary để chọn model mặc định

`@Primary` đánh dấu bean được ưu tiên khi có nhiều ứng viên cho dependency đơn trị. Ví dụ model nhanh là lựa chọn mặc định:

~~~java
@Bean("fastChatModel")
@Primary
OpenAiChatModel fastChatModel(
        @Qualifier("fastChatOptions") OpenAiChatOptions fastOptions) {
    return OpenAiChatModel.builder()
        .options(fastOptions)
        .build();
}

@Bean("qualityChatModel")
OpenAiChatModel qualityChatModel(
        @Qualifier("qualityChatOptions") OpenAiChatOptions qualityOptions) {
    return OpenAiChatModel.builder()
        .options(qualityOptions)
        .build();
}
~~~

Dependency không có qualifier sẽ nhận `fastChatModel`:

~~~java
public class DefaultAnswerService {

    private final ChatModel chatModel;

    public DefaultAnswerService(ChatModel chatModel) {
        this.chatModel = chatModel;
    }
}
~~~

Qualifier cụ thể vẫn có thể chọn model khác:

~~~java
public class DetailedAnswerService {

    private final ChatModel chatModel;

    public DetailedAnswerService(
            @Qualifier("qualityChatModel") ChatModel chatModel) {
        this.chatModel = chatModel;
    }
}
~~~

`@Primary` không xóa các bean còn lại khỏi context và không loại chúng khỏi collection injection. Khi tiêm `List<ChatModel>`, `Set<ChatModel>`, array hoặc `Map<String, ChatModel>`, Spring vẫn cung cấp các bean phù hợp. `@Primary` chỉ quyết định ưu tiên cho dependency đơn trị.

Chỉ nên dùng `@Primary` khi ứng dụng thực sự có một model mặc định. Nếu mọi service cần chọn rõ model theo nhiệm vụ, qualifier ở từng injection point giúp ý định rõ ràng hơn.

## 7. Dùng qualifier theo capability

Trong ứng dụng lớn, tên provider có thể không mô tả đúng vai trò nghiệp vụ. Model nhanh có thể đổi provider nhưng service vẫn cần capability `fast`.

Có thể đặt qualifier riêng trên bean:

Giả sử ứng dụng đã đăng ký hai bean options có tên `fastChatOptions` và `qualityChatOptions`.

~~~java
@Bean("fastChatModel")
@Qualifier("fast")
OpenAiChatModel fastChatModel(
        @Qualifier("fastChatOptions") OpenAiChatOptions options) {
    return OpenAiChatModel.builder()
        .options(options)
        .build();
}

@Bean("qualityChatModel")
@Qualifier("high-quality")
OpenAiChatModel qualityChatModel(
        @Qualifier("qualityChatOptions") OpenAiChatOptions options) {
    return OpenAiChatModel.builder()
        .options(options)
        .build();
}
~~~

Sau đó chọn theo capability:

~~~java
public CustomerSupportService(
        @Qualifier("fast") ChatModel fastModel,
        @Qualifier("high-quality") ChatModel qualityModel) {
    this.fastModel = fastModel;
    this.qualityModel = qualityModel;
}
~~~

Qualifier có thể mang ý nghĩa như `fast`, `reasoning`, `low-cost`, `vision` hoặc `fallback`. Giá trị qualifier không nhất thiết duy nhất trên toàn container; nó là tiêu chí lọc. Nhiều bean có cùng qualifier có thể được tiêm vào một collection.

### 7.1. Tạo custom qualifier annotation

Nếu qualifier được dùng ở nhiều nơi, có thể tạo annotation riêng để tránh lặp chuỗi:

~~~java
import org.springframework.beans.factory.annotation.Qualifier;
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Target({
    ElementType.FIELD,
    ElementType.PARAMETER,
    ElementType.METHOD,
    ElementType.TYPE,
    ElementType.ANNOTATION_TYPE
})
@Retention(RetentionPolicy.RUNTIME)
@Qualifier
public @interface FastModel {
}
~~~

Gắn annotation vào bean method:

~~~java
@Bean("fastChatModel")
@FastModel
OpenAiChatModel fastChatModel(
        @Qualifier("fastChatOptions") OpenAiChatOptions options) {
    return OpenAiChatModel.builder()
        .options(options)
        .build();
}
~~~

Sau đó dùng annotation ở injection point:

~~~java
public FastAnswerService(@FastModel ChatModel chatModel) {
    this.chatModel = chatModel;
}
~~~

Custom qualifier giúp compiler hỗ trợ tên annotation và giảm lỗi gõ sai chuỗi. Có thể tạo annotation tương tự như `@ReasoningModel` hoặc `@LowCostModel` nếu capability đó là quy ước ổn định.

## 8. Nhận tất cả model bằng List, Set hoặc Map

Một bộ định tuyến có thể cần danh sách model để chạy thử nghiệm, so sánh hoặc áp dụng chiến lược chọn model:

~~~java
@Service
public class ModelInventory {

    private final Map<String, ChatModel> models;

    public ModelInventory(Map<String, ChatModel> models) {
        this.models = Map.copyOf(models);
    }

    public Set<String> availableModelNames() {
        return models.keySet();
    }

    public ChatModel find(String beanName) {
        ChatModel model = models.get(beanName);
        if (model == null) {
            throw new IllegalArgumentException(
                "Không có ChatModel tên " + beanName
            );
        }
        return model;
    }
}
~~~

Với `Map<String, ChatModel>`, key là bean name và value là bean tương ứng. Với `List<ChatModel>` hoặc `Set<ChatModel>`, Spring đưa vào tất cả bean tương thích. Nếu cần thứ tự ổn định trong list, có thể dùng `@Order` trên component hoặc `@Bean` method; không nên dùng thứ tự đăng ký làm chính sách định tuyến nghiệp vụ.

Có thể lọc collection theo qualifier:

~~~java
public class FastModelPool {

    private final List<ChatModel> fastModels;

    public FastModelPool(@Qualifier("fast") List<ChatModel> fastModels) {
        this.fastModels = List.copyOf(fastModels);
    }
}
~~~

Khi có nhiều bean mang qualifier `fast`, tất cả bean phù hợp được đưa vào collection. Điều này khác với injection đơn trị, nơi Spring cần tìm một ứng viên duy nhất sau khi lọc.

Không dùng trực tiếp tên bean do người dùng gửi lên để gọi `ApplicationContext.getBean(name)` mà không kiểm soát. Nếu người dùng được chọn model, hãy ánh xạ lựa chọn qua allowlist hoặc registry nghiệp vụ đã kiểm tra quyền.

## 9. Đặt tên bean khác với chọn ChatClient

`ChatModel` là abstraction giao tiếp với model. `ChatClient` là fluent API xây dựng prompt và thực hiện lời gọi trên một `ChatModel` cụ thể.

Có thể tạo nhiều `ChatClient` từ các model khác nhau:

~~~java
@Configuration
public class ChatClientConfiguration {

    @Bean("fastChatClient")
    ChatClient fastChatClient(
            @Qualifier("fastChatModel") ChatModel chatModel) {
        return ChatClient.create(chatModel);
    }

    @Bean("qualityChatClient")
    ChatClient qualityChatClient(
            @Qualifier("qualityChatModel") ChatModel chatModel) {
        return ChatClient.create(chatModel);
    }
}
~~~

Tiêm client theo qualifier:

~~~java
public class ResponseComposer {

    private final ChatClient fastClient;
    private final ChatClient qualityClient;

    public ResponseComposer(
            @Qualifier("fastChatClient") ChatClient fastClient,
            @Qualifier("qualityChatClient") ChatClient qualityClient) {
        this.fastClient = fastClient;
        this.qualityClient = qualityClient;
    }
}
~~~

Đây là cách tạo client ngắn gọn. Tuy nhiên, khi tạo client trực tiếp bằng `ChatClient.create(chatModel)` hoặc `ChatClient.builder(chatModel)`, ứng dụng có thể bỏ qua builder auto-configured, các `ChatClientBuilderCustomizer` và cấu hình observability. Nếu cần giữ customizer và observability, hãy dùng `ChatClientBuilderConfigurer` để cấu hình builder riêng cho từng model theo hướng dẫn multiple-models của Spring AI.

Spring AI mặc định auto-configure một `ChatClient.Builder` gắn với một `ChatModel`. Khi context có nhiều `ChatModel`, builder auto-configured có thể không xác định được model để inject. Có thể đánh dấu một `ChatModel` là `@Primary`, tự định nghĩa builder phù hợp hoặc tạo client riêng bằng `ChatClientBuilderConfigurer`. Nếu có nhiều `ChatClient` bean, đặt `@Primary` cho client mặc định hoặc dùng `@Qualifier` ở các điểm tiêm.

## 10. Tránh phụ thuộc vào tên tham số constructor

Spring có thể dùng tên field hoặc tên tham số constructor để khớp với bean name trong một số tình huống không có qualifier hoặc primary khác. Từ Spring Framework 6.1, cách phân giải dựa trên tên tham số yêu cầu biên dịch với tùy chọn `-parameters`.

Ví dụ:

~~~java
public ReportService(ChatModel fastChatModel) {
    this.chatModel = fastChatModel;
}
~~~

Tên tham số `fastChatModel` có thể khớp với bean cùng tên khi không có chỉ dẫn phân giải khác và metadata tham số được giữ lại. Tuy nhiên, không nên dựa vào quy ước ngầm này cho dependency quan trọng. Đổi tên tham số hoặc thay đổi compiler setting có thể làm hành vi phân giải khác đi.

Với nhiều `ChatModel`, ghi rõ `@Qualifier("fastChatModel")` giúp code thể hiện ý định và không phụ thuộc vào tên biến.

## 11. Lỗi thường gặp khi phân giải nhiều bean

| Lỗi | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| `NoUniqueBeanDefinitionException` | Có nhiều bean cùng kiểu nhưng injection không có qualifier hoặc primary duy nhất | Thêm `@Qualifier` hoặc chọn một `@Primary` |
| `NoSuchBeanDefinitionException` | Tên qualifier không khớp bean hoặc bean chưa được đăng ký | Kiểm tra tên bean, component scan và điều kiện auto-configuration |
| Inject nhầm model mặc định | Dùng dependency không qualifier trong khi `@Primary` trỏ đến model khác | Khai báo qualifier ở service cần model cụ thể |
| Không inject được theo implementation class | `@Bean` method khai báo kiểu trả về quá tổng quát | Khai báo kiểu trả về đủ cụ thể cho injection point |
| `ChatClient.Builder` bị mơ hồ | Có nhiều `ChatModel` và auto-configured builder không có model duy nhất | Dùng `@Primary`, builder riêng hoặc `ChatClientBuilderConfigurer` |
| Map model thiếu key mong đợi | Bean chưa được đăng ký hoặc dùng alias/tên khác với dự kiến | Kiểm tra tên bean và danh sách bean trong context |
| Chọn model bằng input tùy ý | Dùng bean name do client gửi lên mà không kiểm tra | Ánh xạ lựa chọn qua allowlist/registry |

Một chi tiết dễ bỏ sót là kiểu trả về của method `@Bean`. Hãy khai báo kiểu đủ cụ thể cho các injection point dự kiến. Nếu method trả về `Object` hoặc một interface quá rộng trong khi nơi khác tiêm theo implementation class, Spring có thể không xác định được kiểu cần thiết trước khi bean được tạo.

## 12. Kiểm thử cấu hình nhiều model

Không cần gọi API AI thật để kiểm tra Spring có phân giải đúng bean. Có thể viết context test với các bean giả hoặc mock:

~~~java
@SpringBootTest
class ChatModelWiringTest {

    @Autowired
    @Qualifier("fastChatModel")
    ChatModel fastModel;

    @Autowired
    @Qualifier("qualityChatModel")
    ChatModel qualityModel;

    @Autowired
    ApplicationContext context;

    @Test
    void injectsTheNamedChatModels() {
        assertThat(fastModel)
            .isSameAs(context.getBean("fastChatModel"));

        assertThat(qualityModel)
            .isSameAs(context.getBean("qualityChatModel"));
    }
}
~~~

Trong test chỉ tập trung wiring, có thể đăng ký model giả để tránh phụ thuộc API key hoặc mạng. Nếu dùng hai instance cùng class, kiểm tra identity hoặc bean name thay vì chỉ kiểm tra `isInstanceOf`, vì cả hai có cùng implementation type.

Các trường hợp nên kiểm tra:

- Context khởi động thành công khi có nhiều `ChatModel`.
- `@Qualifier` ở từng constructor parameter chọn đúng bean.
- Dependency không qualifier nhận bean `@Primary` nếu có.
- Qualifier không tồn tại làm context fail sớm.
- Collection hoặc map chứa đủ bean và đúng bean name.
- `ChatClient` được tạo từ đúng `ChatModel`.
- Khi có nhiều model, cấu hình `ChatClient.Builder` không bị mơ hồ.

Provider integration test vẫn cần thiết để xác minh endpoint, credentials, model id và request options. Wiring test chỉ xác minh Spring kết nối đúng object trong application context.

## 13. Quy trình thiết kế tên bean và qualifier

Khi đưa nhiều model vào ứng dụng, hãy thực hiện theo thứ tự:

1. Liệt kê các vai trò model cần có: nhanh, chất lượng cao, dự phòng hoặc chuyên biệt.
2. Chọn provider và model id cho từng vai trò.
3. Đăng ký từng model thành bean riêng với tên dễ hiểu.
4. Nếu tên bean chưa diễn đạt đủ capability, gắn qualifier ngữ nghĩa hoặc custom qualifier annotation.
5. Dùng constructor injection và `@Qualifier` tại từng dependency cần model cụ thể.
6. Chỉ đánh dấu `@Primary` khi thật sự cần một model mặc định.
7. Dùng collection hoặc map khi cần inventory hoặc routing nhiều model.
8. Nếu tạo nhiều `ChatClient`, kiểm tra observability và builder customizers.
9. Viết context test để xác nhận bean wiring trước khi gọi provider thật.
10. Giới hạn các lựa chọn model động bằng allowlist và chính sách quyền truy cập.

Tên bean rõ ràng, qualifier đúng chỗ và một chính sách `@Primary` có chủ đích giúp Spring AI hỗ trợ nhiều model mà service vẫn phụ thuộc vào `ChatModel` chung. Nhờ đó, có thể thay provider hoặc phân công lại model theo tác vụ mà không phải viết lại toàn bộ logic nghiệp vụ.

## 14. Tài liệu tham khảo

- [Spring AI Reference — Working with Multiple Chat Models](https://docs.spring.io/spring-ai/reference/api/chatclient.html): nhiều `ChatModel`, nhiều `ChatClient`, `ChatClientBuilderConfigurer` và observability.
- [Spring AI Reference — ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): tạo và sử dụng `ChatClient`.
- [Spring Framework Reference — Fine-tuning Annotation-based Autowiring with Qualifiers](https://docs.spring.io/spring-framework/reference/core/beans/annotation-config/autowired-qualifiers.html): `@Qualifier`, bean name fallback, custom qualifier và collection injection.
- [Spring Framework Reference — Fine-tuning Annotation-based Autowiring with @Primary](https://docs.spring.io/spring-framework/reference/core/beans/annotation-config/autowired-primary.html): lựa chọn bean mặc định cho dependency đơn trị.
- [Spring Framework Reference — Classpath Scanning and Managed Components](https://docs.spring.io/spring-framework/reference/core/beans/classpath-scanning.html): quy tắc đặt tên bean cho component scanning.
- [Spring Framework Reference — Using @Autowired](https://docs.spring.io/spring-framework/reference/core/beans/annotation-config/autowired.html): constructor injection, collection injection và yêu cầu kiểu trả về của `@Bean` method.

Ví dụ multiple-models dựa trên Spring AI 2.1.0; quy tắc qualifier và autowiring dựa trên Spring Framework tương ứng. Kiểm tra phiên bản Spring Boot/Spring Framework của dự án khi sử dụng các tính năng mới hơn như `@Fallback` hoặc shortcut resolution theo tên tham số.
