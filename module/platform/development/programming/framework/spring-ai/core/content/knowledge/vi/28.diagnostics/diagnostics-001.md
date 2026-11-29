# Kiểm tra dependency, bean và báo cáo tự động cấu hình

## Mục tiêu bài học

Sau bài học này, bạn có thể:

- Kiểm tra dependency Spring Boot và Spring AI để phát hiện thiếu thư viện hoặc lệch phiên bản.
- Đọc dependency tree và xác định module nào đưa một phiên bản không mong muốn vào runtime classpath.
- Chẩn đoán lỗi thiếu bean, nhiều bean cùng kiểu và lỗi tạo bean.
- Hiểu cách Spring Boot đánh giá điều kiện của auto-configuration.
- Đọc Condition Evaluation Report để biết cấu hình nào được áp dụng hoặc bị bỏ qua.
- Kiểm tra profile, property và cấu hình provider của Spring AI.
- Dùng Spring Boot Actuator để quan sát bean và condition một cách có kiểm soát.
- Xây dựng quy trình chẩn đoán có thể lặp lại mà không phải đoán nguyên nhân từ một dòng lỗi đầu tiên.

## Vì sao cần chẩn đoán theo từng lớp?

Một ứng dụng Spring AI có thể không khởi động hoặc không tạo được `ChatClient` vì nhiều nguyên nhân khác nhau. Ví dụ:

- Starter của provider chưa được thêm vào project.
- Spring AI modules đang dùng các phiên bản không tương thích.
- Spring Boot và Spring AI không thuộc một tổ hợp tương thích.
- Auto-configuration không được kích hoạt vì thiếu class hoặc property.
- Profile đang chạy không nạp file cấu hình chứa API key/model.
- Ứng dụng tự khai báo một bean khiến auto-configuration lùi lại.
- Có nhiều `ChatModel` nhưng injection không chỉ rõ bean nào cần dùng.
- Bean provider được tạo nhưng cấu hình credentials hoặc endpoint không hợp lệ.

Các nguyên nhân này thuộc những lớp khác nhau. Dependency tree giúp kiểm tra classpath; ApplicationContext và bean diagnostics giúp kiểm tra dependency injection; Condition Evaluation Report giúp giải thích auto-configuration; configuration diagnostics giúp xác nhận property và profile. Dùng đúng công cụ cho từng lớp sẽ rút ngắn thời gian tìm lỗi.

## Bức tranh khởi tạo Spring Boot và Spring AI

Khi Spring Boot khởi động, ứng dụng tạo ApplicationContext, đọc cấu hình, đánh giá auto-configuration và đăng ký bean. Các starter Spring AI đưa những thư viện cần thiết vào classpath và cung cấp auto-configuration cho provider tương ứng.

Một luồng khái quát:

```mermaid
flowchart TD
    A[Build dependencies] --> B[Runtime classpath]
    B --> C[Spring Boot auto-configuration]
    C --> D{Class và property conditions?}
    D -- Đạt --> E[Đăng ký provider beans]
    D -- Không đạt --> F[Bỏ qua auto-configuration]
    E --> G[ApplicationContext]
    F --> G
    G --> H{Dependency injection}
    H -- Đủ và duy nhất --> I[Ứng dụng khởi động]
    H -- Thiếu hoặc mơ hồ --> J[Startup exception]
```

Auto-configuration không phải cơ chế luôn tạo mọi bean. Nó chỉ đăng ký cấu hình khi các điều kiện của cấu hình đó được thỏa mãn. Một cấu hình có thể yêu cầu class cụ thể trên classpath, property được bật hoặc chưa có bean do ứng dụng tự khai báo.

## Kiểm tra dependency Spring AI

### Dùng BOM để đồng bộ phiên bản

Spring AI có nhiều module: core abstractions, model provider, vector store, document reader và các integration khác. Các module này cần được quản lý phiên bản tương thích với nhau.

Với Maven, có thể import Spring AI BOM và khai báo starter không ghi phiên bản riêng:

```xml
<properties>
    <spring-ai.version>YOUR_COMPATIBLE_SPRING_AI_VERSION</spring-ai.version>
</properties>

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

`YOUR_COMPATIBLE_SPRING_AI_VERSION` là placeholder. Chọn một release Spring AI tương thích với phiên bản Spring Boot đang dùng theo bảng hỗ trợ của release đó. Tên starter có thể thay đổi giữa các thế hệ Spring AI; ví dụ trên dùng cách đặt tên starter của các release mới. Với dự án cũ, hãy dùng artifact đúng theo tài liệu phiên bản đang cài, không trộn starter cũ và mới.

Với Gradle Kotlin DSL:

```kotlin
dependencies {
    implementation(platform("org.springframework.ai:spring-ai-bom:$springAiVersion"))
    implementation("org.springframework.ai:spring-ai-starter-model-openai")
}
```

Không nên chỉ nâng riêng `spring-ai-core` hoặc một adapter bằng version override tùy ý. Một adapter có thể gọi API nội bộ của module core ở phiên bản khác; lệch phiên bản có thể gây `NoSuchMethodError`, `ClassNotFoundException` hoặc lỗi tạo bean.

### Kiểm tra dependency tree với Maven

Lệnh cơ bản:

```bash
./mvnw dependency:tree
```

Lọc các dependency liên quan Spring AI:

```bash
./mvnw dependency:tree -Dincludes=org.springframework.ai
```

Xem POM hiệu lực để tìm dependency management hoặc profile đang tác động:

```bash
./mvnw help:effective-pom
```

Khi đọc kết quả, chú ý:

- Có starter provider mong muốn hay không.
- Có nhiều phiên bản `spring-ai-*` cùng xuất hiện hay không.
- Module nào kéo phiên bản cũ vào theo dependency bắc cầu.
- Dependency có scope `test` hoặc `provided` trong khi ứng dụng cần ở runtime hay không.
- Có exclusion hoặc dependency management override ngoài dự kiến không.

### Kiểm tra dependency với Gradle

Liệt kê runtime classpath:

```bash
./gradlew dependencies --configuration runtimeClasspath
```

Tìm lý do một module được chọn:

```bash
./gradlew dependencyInsight --dependency spring-ai-core --configuration runtimeClasspath
```

Có thể thay `spring-ai-core` bằng tên module provider hoặc module cụ thể đang nghi ngờ. `dependencyInsight` giúp thấy phiên bản được chọn và dependency nào yêu cầu phiên bản đó.

Không chỉ xem compile classpath. Một ứng dụng có thể biên dịch thành công nhưng thiếu dependency khi đóng gói hoặc chạy, đặc biệt nếu dependency bị đặt nhầm scope/configuration.

## Nhận biết lỗi dependency phổ biến

| Triệu chứng | Ý nghĩa thường gặp | Nơi kiểm tra |
|---|---|---|
| `ClassNotFoundException` | Class được yêu cầu nhưng classloader không tìm thấy. | Dependency thiếu, scope sai, artifact không có trong runtime package. |
| `NoClassDefFoundError` | Class không sẵn có khi JVM cần nạp hoặc khởi tạo; đôi khi lần khởi tạo trước đã thất bại. | Runtime classpath và nguyên nhân khởi tạo đầu tiên. |
| `NoSuchMethodError` | Class có tồn tại nhưng method mà code gọi không có trong phiên bản đang chạy. | Lệch phiên bản giữa Spring AI modules hoặc thư viện bắc cầu. |
| `NoSuchFieldError` | Class có nhưng field mong đợi không có. | Xung đột phiên bản binary. |
| `UnsupportedClassVersionError` | Bytecode được biên dịch bằng Java version mới hơn runtime. | JDK dùng build và JRE/JDK dùng chạy. |
| Lỗi auto-configuration không tìm thấy class | Một điều kiện hoặc cấu hình cần thư viện chưa có. | Starter, optional dependency và condition report. |

`NoClassDefFoundError` không phải lúc nào cũng chỉ là thiếu JAR. Nếu class khởi tạo lỗi ở lần đầu, JVM có thể báo lỗi này ở lần dùng sau. Hãy tìm exception đầu tiên trong log, không chỉ sửa theo dòng cuối.

## Kiểm tra tương thích Spring Boot, Java và Spring AI

Một tổ hợp dependency cần đồng bộ ít nhất:

- Java version mà Spring Boot release yêu cầu.
- Spring Boot release.
- Spring AI release và BOM.
- Spring Framework version được Spring Boot quản lý.
- Các starter/provider và thư viện client bắc cầu.

Không tự nâng Spring Framework độc lập khỏi dependency management của Spring Boot nếu không có yêu cầu rõ. Việc override có thể tạo ra binary incompatibility giữa Boot, Framework và auto-configuration.

Nếu ứng dụng dùng nhiều starter Spring AI, tất cả nên thuộc cùng một release line được quản lý bởi BOM. Không thêm version riêng cho một starter chỉ để giải quyết một lỗi compile mà chưa kiểm tra dependency tree.

## Kiểm tra bean trong ApplicationContext

Sau khi dependency đã đúng, cần xác nhận các bean được tạo như mong đợi. Với Spring AI, những kiểu thường được ứng dụng inject gồm:

- `ChatModel` cho provider chat.
- `ChatClient.Builder` để tạo client fluent từ model.
- `EmbeddingModel` nếu dùng embedding.
- `VectorStore` nếu dùng RAG.
- Các abstraction khác như image, transcription hoặc speech model khi starter tương ứng được cấu hình.

Ví dụ cấu hình client từ builder do auto-configuration cung cấp:

```java
@Configuration
public class AiClientConfiguration {

    @Bean
    ChatClient chatClient(ChatClient.Builder builder) {
        return builder.build();
    }
}
```

Ví dụ giả định ứng dụng có đúng một `ChatModel` phù hợp và release Spring AI đang dùng cung cấp `ChatClient.Builder` tự động. Nếu có nhiều provider hoặc nhiều model, cần xác định bean nguồn bằng `@Qualifier` và tạo client tương ứng.

### Kiểm tra bean theo kiểu

Có thể dùng một smoke test để xác nhận context có bean mong muốn:

```java
@SpringBootTest
class AiContextSmokeTest {

    @Autowired
    ApplicationContext applicationContext;

    @Test
    void chatModelIsRegistered() {
        assertThat(applicationContext.getBeansOfType(ChatModel.class))
            .isNotEmpty();
    }
}
```

Test này chỉ xác nhận có ít nhất một `ChatModel`; nó không chứng minh provider có thể gọi thành công hoặc credentials hợp lệ. Nếu thiết kế yêu cầu đúng hai model, hãy kiểm tra tên bean và số lượng theo hợp đồng ứng dụng.

Không nên gọi model thật trong mỗi test context smoke. Tách kiểm tra cấu hình bean khỏi integration test cần network/provider.

## Phân biệt các lỗi dependency injection

### `NoSuchBeanDefinitionException`

Spring không tìm thấy bean có kiểu hoặc tên được yêu cầu. Các nguyên nhân thường gặp:

- Chưa thêm starter tương ứng.
- Auto-configuration bị exclude.
- Điều kiện `@ConditionalOnClass` không đạt vì thiếu class.
- Điều kiện `@ConditionalOnProperty` không đạt vì property thiếu, sai tên hoặc đang tắt.
- Bean chỉ được khai báo trong profile không hoạt động.
- Component/configuration class không được component scan phát hiện.
- Bean được cấu hình theo tên khác hoặc kiểu khác với injection point.

Ví dụ, nếu service inject `ChatClient` nhưng chỉ có `ChatModel`, có thể cần tạo `ChatClient` bằng `ChatClient.Builder` hoặc khai báo bean `ChatClient` theo cấu hình ứng dụng.

### `NoUniqueBeanDefinitionException`

Spring tìm thấy nhiều bean cùng kiểu nhưng injection point không chỉ rõ bean cần dùng. Điều này thường xảy ra khi ứng dụng đăng ký nhiều provider hoặc nhiều `ChatModel`.

Dùng `@Qualifier` để xác định chính xác:

```java
@Bean("primaryChatClient")
ChatClient primaryChatClient(
    @Qualifier("primaryChatModel") ChatModel model
) {
    return ChatClient.builder(model).build();
}
```

`@Primary` có thể đặt một bean làm lựa chọn mặc định, nhưng không nên dùng nó để che giấu việc ứng dụng cần routing rõ ràng giữa các model. Với tác vụ cần model cụ thể, `@Qualifier` dễ đọc và an toàn hơn.

### `UnsatisfiedDependencyException`

Đây thường là exception bao ngoài cho biết một bean không thể được tạo vì dependency của nó không được inject. Hãy lần theo chuỗi `Caused by` để tìm bean hoặc constructor đầu tiên thất bại.

### `BeanCreationException`

Bean đã được Spring chọn tạo nhưng quá trình khởi tạo thất bại. Nguyên nhân sâu hơn có thể là property không hợp lệ, thiếu credentials, constructor ném exception, driver không có hoặc một dependency bên trong không khởi tạo được.

Không kết luận chỉ từ tên exception ngoài cùng. Tìm nguyên nhân gốc, bean name và điều kiện cấu hình đã dẫn đến việc tạo bean đó.

## Đọc Condition Evaluation Report

Spring Boot có thể in báo cáo điều kiện auto-configuration khi chạy với `--debug`:

```bash
./mvnw spring-boot:run -Dspring-boot.run.arguments=--debug
```

Hoặc với Gradle:

```bash
./gradlew bootRun --args='--debug'
```

Nếu chạy file JAR:

```bash
java -jar app.jar --debug
```

`--debug` bật báo cáo điều kiện của Spring Boot trong log khởi động. Nó không phải chế độ debug của Java debugger và không tự động bật mọi log HTTP hoặc log payload của provider.

Báo cáo thường có các nhóm:

- **Positive matches:** các condition đã đạt và cấu hình tương ứng được áp dụng.
- **Negative matches:** cấu hình không được áp dụng vì một hoặc nhiều condition không đạt.
- **Exclusions:** auto-configuration bị loại trừ.
- **Unconditional classes:** cấu hình không cần điều kiện thông thường.

### Cách đọc một negative match

Khi thấy một auto-configuration của Spring AI trong `Negative matches`, đọc phần lý do cụ thể. Ví dụ có thể là:

- Thiếu một class được yêu cầu trên classpath.
- Property bật tính năng không có hoặc có giá trị khác yêu cầu.
- Một bean đã tồn tại khiến điều kiện `@ConditionalOnMissingBean` không đạt.
- Profile hoặc cấu hình môi trường khiến nhánh cấu hình không được kích hoạt.

Negative match không luôn là lỗi. Nếu ứng dụng tự khai báo một bean thay thế, auto-configuration lùi lại theo `@ConditionalOnMissingBean` có thể là hành vi đúng. Cần so sánh kết quả thực tế với kiến trúc mong muốn.

### Các condition thường gặp

| Annotation | Ý nghĩa | Câu hỏi chẩn đoán |
|---|---|---|
| `@ConditionalOnClass` | Chỉ áp dụng khi class có trên classpath. | Starter/module cần thiết đã có trong runtime chưa? |
| `@ConditionalOnMissingClass` | Áp dụng khi class được nêu không có. | Có thư viện khác làm thay đổi nhánh cấu hình không? |
| `@ConditionalOnProperty` | Dựa trên property và giá trị của nó. | Tên property, giá trị, profile và biến môi trường có đúng không? |
| `@ConditionalOnBean` | Yêu cầu một bean khác đã tồn tại. | Bean phụ thuộc đã được đăng ký trước chưa? |
| `@ConditionalOnMissingBean` | Chỉ đăng ký nếu chưa có bean phù hợp. | Có bean custom làm auto-config back off không? |
| `@Profile` | Chỉ đăng ký khi profile tương ứng hoạt động. | Profile nào đang active? |

## Kiểm tra property và profile

Provider starter thường cần property để tạo bean hoặc chọn model. Ví dụ cấu hình theo một adapter OpenAI:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL}
```

Tên property và cấu trúc có thể khác theo provider và release Spring AI. Hãy kiểm tra reference của đúng adapter đang dùng. Không copy property của provider này sang provider khác.

Kiểm tra các điểm sau:

- Profile đang chạy có đúng không, ví dụ `local`, `test` hoặc `prod`.
- File `application-{profile}.yml` có được nạp không.
- Biến môi trường đã tồn tại trong process chạy ứng dụng chưa.
- Tên biến có đúng mapping relaxed binding không.
- Placeholder `${...}` có giá trị không.
- Property có bị override bởi command line, environment variable hoặc config import không.
- API key có được cấp cho provider/model tương ứng không.

Có thể truyền profile khi chạy:

```bash
java -jar app.jar --spring.profiles.active=local
```

Không in API key ra console để kiểm tra. Hãy xác nhận sự hiện diện bằng secret manager, kiểm tra biến đã được inject và xem lỗi xác thực đã được phân loại. Nếu cần chẩn đoán property, chỉ hiển thị trạng thái có/không hoặc giá trị đã che theo chính sách.

## Dùng Spring Boot Actuator để kiểm tra bean và condition

Actuator cung cấp endpoint hỗ trợ chẩn đoán như:

- `/actuator/beans`: danh sách bean trong ApplicationContext.
- `/actuator/conditions`: kết quả condition evaluation.
- `/actuator/configprops`: thông tin các `@ConfigurationProperties` đã bind.
- `/actuator/health`: trạng thái health indicator được cấu hình.

Để dùng các endpoint này, ứng dụng cần dependency `spring-boot-starter-actuator` và expose endpoint tương ứng. Ví dụ cấu hình chẩn đoán trong môi trường nội bộ:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,beans,conditions,configprops
```

Sau đó có thể kiểm tra:

```text
GET /actuator/beans
GET /actuator/conditions
GET /actuator/configprops
```

Không expose các endpoint này công khai trên Internet. Chúng có thể tiết lộ tên bean, cấu trúc ứng dụng, tên property và thông tin cấu hình. Bảo vệ bằng Spring Security, network policy, management port riêng hoặc profile nội bộ. Kiểm tra sanitization của `configprops` theo phiên bản Spring Boot và cấu hình hiện tại; không coi việc che giá trị mặc định là lý do để mở endpoint công khai.

Trong production, chỉ bật những endpoint thật sự cần và có audit truy cập. Không bật `/actuator/env` hoặc các endpoint nhạy cảm rộng hơn chỉ để tiện xem cấu hình nếu chưa có quy trình bảo vệ phù hợp.

## Kiểm tra bean được tạo theo điều kiện nào

Khi bean không xuất hiện, kết hợp ba nguồn:

1. **Dependency tree:** xác nhận class và auto-configuration module có trong runtime.
2. **Condition report:** xác định condition nào đạt hoặc không đạt.
3. **Bean inventory:** xác nhận bean nào thực sự tồn tại và tên/kiểu của nó.

Ví dụ: `ChatModel` không được tạo.

- Nếu starter provider không có trong dependency tree, sửa dependency trước.
- Nếu starter có nhưng auto-configuration không xuất hiện, kiểm tra package/version hoặc exclusion.
- Nếu auto-configuration có trong `Negative matches`, đọc condition cụ thể.
- Nếu condition đạt nhưng bean không có, kiểm tra lỗi khởi tạo sâu hơn hoặc bean đã bị thay thế/đổi tên.
- Nếu có nhiều `ChatModel`, sửa injection bằng qualifier hoặc cấu hình routing.

Không tạo bean thủ công ngay khi thấy `NoSuchBeanDefinitionException`. Làm vậy có thể bỏ qua auto-configuration đang thất bại và tạo một object thiếu options, provider client hoặc lifecycle cần thiết.

## Kiểm tra cấu hình custom và auto-configuration back-off

Spring Boot thường cho phép ứng dụng thay thế bean mặc định bằng bean tự khai báo. Một số auto-configuration dùng `@ConditionalOnMissingBean` để lùi lại khi đã có bean tương ứng.

Điều này hữu ích khi cần tùy biến, nhưng cũng là nguyên nhân phổ biến khiến bean mặc định không xuất hiện.

Ví dụ, ứng dụng tự khai báo `ChatModel` có thể khiến auto-configuration provider không tạo model mặc định nữa. Hãy kiểm tra:

- Bean custom có đúng kiểu và qualifier không.
- Bean custom có được tạo ở profile đang hoạt động không.
- Có nhiều configuration class đăng ký cùng loại bean không.
- Auto-configuration đang lùi lại vì bean nào.
- `@Primary` và `@Qualifier` có nhất quán với service injection không.

Không dùng `@Primary` tùy tiện để làm ứng dụng khởi động được khi có nhiều model. Nếu nghiệp vụ cần model theo tác vụ, tạo các `ChatClient` có tên rõ ràng và inject theo qualifier.

## Bật log có mục tiêu

Khi condition report chưa đủ, có thể tăng log cho package liên quan trong thời gian chẩn đoán:

```yaml
logging:
  level:
    org.springframework.boot.autoconfigure: DEBUG
    org.springframework.ai: DEBUG
```

Mức log và category cụ thể tùy release. Không bật DEBUG lâu dài mà chưa xem xét nội dung log; một số client hoặc integration có thể ghi request metadata nhạy cảm. Không bật wire logging hoặc log body HTTP ở production nếu chưa có chính sách che dữ liệu.

Ưu tiên log có mục tiêu: auto-configuration decisions, bean creation và lỗi adapter. Khi đã tìm được nguyên nhân, trả log level về mức vận hành bình thường.

## Phân biệt lỗi khởi động và lỗi gọi provider

Một ứng dụng có thể khởi động thành công nhưng request đầu tiên đến provider mới thất bại. Hai trường hợp cần chẩn đoán khác nhau:

| Thời điểm | Ví dụ | Hướng kiểm tra |
|---|---|---|
| Startup | Không tạo được `ChatModel` hoặc `ChatClient.Builder`. | Dependency, condition, profile, property binding và bean graph. |
| Request time | 401/403 từ provider. | API key, quyền, project/account và endpoint. |
| Request time | 404 model hoặc deployment không tồn tại. | Model ID, deployment name và region. |
| Request time | 429 hoặc quota error. | Rate limit, quota, retry policy và concurrency. |
| Request time | Timeout hoặc DNS/connect error. | Network, proxy, endpoint, timeout và provider health. |
| Response handling | JSON parse hoặc mapping lỗi. | Output contract, converter và schema. |

Bean tồn tại không chứng minh credentials hợp lệ hoặc endpoint có thể truy cập. Có thể thêm một integration smoke test gọi provider bằng dữ liệu không nhạy cảm trong profile riêng, nhưng không cần gọi model thật trong mọi lần startup production.

## Quy trình chẩn đoán từng bước

Khi ứng dụng báo lỗi liên quan Spring AI, thực hiện theo thứ tự:

1. **Xác định thời điểm lỗi:** build, startup, injection hay request đầu tiên.
2. **Đọc exception chain:** tìm `Caused by` sâu nhất và bean/class đầu tiên thất bại.
3. **Kiểm tra dependency:** dùng dependency tree/insight để xác nhận starter và version.
4. **Kiểm tra Java/Boot/AI compatibility:** bảo đảm BOM và runtime JDK phù hợp.
5. **Bật `--debug`:** đọc positive/negative matches của auto-configuration liên quan.
6. **Kiểm tra profile/property:** xác nhận đúng file, environment và placeholder; không in secret.
7. **Kiểm tra bean inventory:** xem bean theo type/name và injection qualifier.
8. **Kiểm tra custom configuration:** tìm bean tự khai báo làm auto-config back off.
9. **Nếu startup thành công, kiểm tra request:** credentials, endpoint, model, quota và network.
10. **Tắt log chẩn đoán:** giữ lại mã lỗi và thông tin cần thiết, bỏ log nhạy cảm.

```mermaid
flowchart TD
    A[Spring AI error] --> B{Lỗi lúc nào?}
    B -- Build/runtime linkage --> C[Dependency tree và version alignment]
    B -- Startup/bean creation --> D[Exception chain + --debug]
    D --> E[Conditions + properties + profiles]
    E --> F[Bean inventory và qualifiers]
    B -- Provider request --> G[Credentials, model, endpoint, quota, network]
    C --> H[Khắc phục rồi chạy smoke test]
    F --> H
    G --> H
```

## Kiểm thử cấu hình auto-configuration

Ngoài kiểm tra thủ công, có thể viết test để phát hiện lỗi cấu hình sớm.

### Context smoke test

```java
@SpringBootTest
class AiApplicationContextTest {

    @Autowired
    ApplicationContext context;

    @Test
    void expectedAiBeansExist() {
        assertThat(context.getBeansOfType(ChatModel.class))
            .isNotEmpty();
        assertThat(context.getBeansOfType(ChatClient.class))
            .containsKey("chatClient");
    }
}
```

Test này phù hợp khi ứng dụng tự khai báo bean `chatClient` có tên đó. Nếu chỉ inject `ChatClient.Builder` và tạo client theo từng service, hãy kiểm tra builder hoặc các bean thực tế theo thiết kế thay vì áp dụng assertion này nguyên trạng.

### Kiểm tra cấu hình trong môi trường test

- Dùng profile `test` với property giả hoặc mock provider.
- Không yêu cầu API key production trong unit test.
- Kiểm tra nhiều model bằng tên bean và qualifier.
- Kiểm tra auto-configuration back-off khi có bean custom.
- Dùng test riêng cho cấu hình provider thật với secret từ môi trường CI được bảo vệ.
- Không để test phụ thuộc vào endpoint provider công khai trong mỗi lần build.

Với auto-configuration do ứng dụng tự viết, `ApplicationContextRunner` có thể kiểm tra các điều kiện trong một context nhỏ và xác nhận bean xuất hiện hoặc bị bỏ qua theo property/classpath. Đây là cách hữu ích để kiểm thử `@ConditionalOnProperty`, `@ConditionalOnClass` và `@ConditionalOnMissingBean`.

## Lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Không tìm thấy `ChatModel` | Thiếu starter hoặc condition không đạt. | Kiểm tra dependency tree và condition report. |
| Không tìm thấy `ChatClient.Builder` | Chưa có model/auto-configuration tương ứng hoặc release API khác. | Kiểm tra starter, positive/negative matches và version docs. |
| Có nhiều `ChatModel` | Nhiều provider hoặc bean custom. | Dùng `@Qualifier`, tạo client theo model. |
| `NoSuchMethodError` | Spring AI modules lệch phiên bản. | Dùng BOM đồng bộ và xem dependencyInsight/tree. |
| Bean lỗi khi khởi tạo | Property, credentials hoặc dependency bên trong không hợp lệ. | Đọc root cause và kiểm tra profile/property. |
| Condition không đạt | Thiếu class, property sai hoặc bean khác đã tồn tại. | Đọc lý do trong `--debug` report. |
| App khởi động nhưng provider trả 401 | Credentials sai hoặc không có quyền. | Kiểm tra secret và quyền provider, không sửa bean. |
| App khởi động nhưng model trả 404 | Model/deployment/region không đúng. | Xác minh model ID và endpoint. |
| Actuator không có endpoint | Chưa thêm starter, endpoint chưa expose hoặc bị security chặn. | Kiểm tra dependency, exposure và quyền truy cập. |

## Checklist chẩn đoán

- [ ] Spring AI modules được quản lý bằng BOM tương thích.
- [ ] Starter provider có trong runtime classpath.
- [ ] Không có phiên bản Spring AI bị override ngoài ý muốn.
- [ ] Java và Spring Boot phù hợp với release Spring AI.
- [ ] Đã xác định lỗi xảy ra ở build, startup hay request time.
- [ ] Đã đọc exception chain đến nguyên nhân gốc.
- [ ] Đã kiểm tra Condition Evaluation Report bằng `--debug`.
- [ ] Profile và property provider được nạp đúng; secret không bị in ra log.
- [ ] Bean cần thiết tồn tại và injection không mơ hồ.
- [ ] Đã kiểm tra custom bean và auto-configuration back-off.
- [ ] Actuator diagnostics được bảo vệ và chỉ expose trong phạm vi cần thiết.
- [ ] Có context smoke test và provider integration test riêng.
- [ ] Đã tắt log chẩn đoán nhạy cảm sau khi xử lý xong.

## Ghi nhớ

- Dependency tree kiểm tra thư viện và phiên bản; bean diagnostics kiểm tra ApplicationContext; Condition Evaluation Report giải thích auto-configuration.
- Dùng Spring AI BOM để giữ các module tương thích và kiểm tra runtime classpath, không chỉ compile classpath.
- `NoSuchBeanDefinitionException` thường liên quan bean chưa được đăng ký; `NoUniqueBeanDefinitionException` thường do nhiều bean cùng kiểu.
- `--debug` hiển thị positive/negative matches và lý do condition không đạt; negative match có thể là hành vi back-off đúng.
- Kiểm tra profile, property và biến môi trường trước khi tạo bean thủ công.
- Bean tồn tại không chứng minh provider credentials, endpoint hoặc quota hoạt động.
- Actuator `/beans`, `/conditions` và `/configprops` hữu ích nhưng phải được bảo vệ; không expose công khai.
- Chẩn đoán theo thứ tự dependency → conditions → properties → beans → provider request để tìm đúng lớp gây lỗi.
