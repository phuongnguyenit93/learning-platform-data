# Nâng cấp Spring AI và kiểm tra tương thích API, cấu hình

Nâng cấp Spring AI không chỉ là đổi số phiên bản dependency. Một bản nâng cấp có thể đồng thời thay đổi yêu cầu Java và Spring Boot, tên starter, package Java, API model, options, advisors, tool calling và cấu hình provider. Ứng dụng có thể biên dịch thành công nhưng vẫn gửi request sai endpoint, dùng model mặc định khác, ánh xạ metadata không đầy đủ hoặc thay đổi hành vi khi chạy production.

Trong module **SPRING_AI_CORE**, ứng dụng Spring Boot dùng các abstraction như **ChatModel**, **ChatClient**, **Prompt** và **ChatResponse** để tích hợp mô hình AI. Quy trình nâng cấp cần xác định phiên bản đích và ma trận tương thích trước, quản lý dependency theo một release train, rà soát API cùng cấu hình provider, rồi kiểm tra từ compile đến hành vi thực tế. Sau đó triển khai theo từng giai đoạn có telemetry và phương án rollback.

Sau bài học, người học có thể:

- Lập ma trận tương thích giữa JDK, Spring Boot, Spring AI và provider integration.
- Quản lý phiên bản Spring AI nhất quán bằng BOM trong Maven hoặc Gradle.
- Nhận diện thay đổi có thể ảnh hưởng đến ChatModel, ChatClient, Prompt, ChatResponse, tool calling và structured output.
- Rà soát starter artifact, package, model options và configuration properties.
- Kiểm tra auto-configuration, bean wiring, secret và profile môi trường.
- Xây dựng unit, context, adapter contract, integration và regression test.
- So sánh chất lượng, latency, token usage và chi phí trước/sau nâng cấp.
- Triển khai canary, theo dõi và rollback khi có regression.

## 1. Vì sao nâng cấp cần kiểm tra nhiều lớp?

Spring AI nằm giữa ứng dụng Spring Boot và API của nhà cung cấp mô hình. Một thay đổi ở một lớp có thể ảnh hưởng đến các lớp còn lại.

| Lớp | Thành phần cần kiểm tra | Rủi ro khi nâng cấp |
| --- | --- | --- |
| Java | JDK, compiler target, runtime image | Dependency mới yêu cầu Java cao hơn hoặc bytecode không tương thích |
| Spring Boot | BOM, auto-configuration, property binding | Release Spring AI đích không tương thích với Boot đang dùng |
| Spring AI core | ChatModel, ChatClient, Prompt, ChatResponse, converter, advisor | Method signature, package hoặc kiểu dữ liệu thay đổi |
| Provider integration | Starter, SDK, HTTP client, model options | Artifact hoặc property đổi tên; request mapping thay đổi |
| Model/provider API | Model ID, endpoint, tool schema, media, metadata | Request bị từ chối hoặc kết quả khác trước |
| Ứng dụng | Prompt, DTO, retry, security, metrics, persistence | Output parse khác, tool gọi lặp hoặc usage/latency tăng |

Hãy xem nâng cấp là thay đổi hợp đồng giữa các lớp. Mục tiêu không chỉ là giữ ứng dụng khởi động được, mà còn bảo đảm model được chọn đúng, request gửi đến đúng endpoint, dữ liệu được chuyển đổi đúng và kết quả vẫn đáp ứng yêu cầu nghiệp vụ.

## 2. Kiểm kê hệ thống và lập ma trận tương thích

Trước khi sửa dependency, ghi lại phiên bản hiện tại và phiên bản đích. Trong ứng dụng nhiều module, kiểm tra cả cấu hình ở root build và module chứa provider integration.

| Thành phần | Nội dung cần ghi nhận | Nguồn xác minh |
| --- | --- | --- |
| JDK | Phiên bản dùng khi build và runtime | Build toolchain, container image |
| Spring Boot | Plugin/BOM và dependency management hiện tại | Spring Boot release notes |
| Spring Framework | Phiên bản được Boot quản lý | Spring Boot dependency management |
| Spring AI | BOM/release train hiện tại và đích | Spring AI compatibility matrix, release notes |
| Provider starter | Artifact và version đang dùng | Provider integration reference |
| Provider SDK/HTTP client | Version được resolve thực tế | Dependency tree |
| Model/API | Model ID, endpoint, API version, region | Tài liệu provider và contract test |
| Tính năng | Chat, tools, structured output, streaming, media, embeddings | Code và test hiện có |

Xác minh release đích hỗ trợ JDK và Spring Boot đang dùng. Nếu release train không hỗ trợ Boot hiện tại, cần nâng Boot theo một bước có kiểm soát hoặc chọn Spring AI release tương thích. Không suy ra tương thích chỉ vì Maven hoặc Gradle resolve dependency thành công.

Ghi cả plugin build và dependency transitive. Tránh để mỗi module trong một ứng dụng tự khai báo một version Spring AI khác nhau. Với mỗi provider, ghi rõ endpoint, model/deployment, credential source, region và capability cần thiết.

## 3. Quản lý phiên bản bằng Spring AI BOM

Spring AI phát hành BOM để quản lý version nhất quán giữa core và provider integrations. Dùng BOM giúp tránh việc module core và starter provider bị kéo từ các release train khác nhau.

### 3.1. Maven

Ví dụ khai báo BOM trong dependency management:

~~~xml
<properties>
    <spring-ai.version>SPRING_AI_RELEASE</spring-ai.version>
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
~~~

Thay **SPRING_AI_RELEASE** bằng một release đã xác minh tương thích với JDK và Spring Boot của dự án. Sau khi import BOM, khai báo starter theo đúng artifact ID của release train đó và thường không cần gắn version riêng cho từng artifact do BOM quản lý.

Không tự pin một version khác cho module core hoặc provider SDK nếu release train đã quản lý chúng, trừ khi migration guide yêu cầu override cụ thể. Override dependency transitive có thể tạo lỗi runtime dù compile thành công.

### 3.2. Gradle

Với Gradle Kotlin DSL, có thể import BOM qua platform:

~~~kotlin
dependencies {
    implementation(platform("org.springframework.ai:spring-ai-bom:$springAiVersion"))
    implementation("org.springframework.ai:spring-ai-starter-model-openai")
}
~~~

Khai báo springAiVersion trong version catalog hoặc cấu hình tập trung. Artifact **spring-ai-starter-model-openai** minh họa quy ước starter ở các dòng phát hành mới; dòng cũ có thể dùng artifact khác. Luôn xác minh artifact ID trong tài liệu của release đích.

### 3.3. Kiểm tra dependency đã resolve

Sau khi đổi BOM, kiểm tra dependency tree:

~~~bash
mvn dependency:tree -Dincludes=org.springframework.ai
~~~

Với Gradle:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
~~~

Có thể dùng dependencyInsight để tìm dependency kéo một version cụ thể. Chú ý:

- Nhiều version Spring AI core hoặc module cùng nhóm.
- Provider SDK bị override bởi dependency trực tiếp.
- Hai starter cùng tạo một loại auto-configuration ngoài dự kiến.
- Spring Framework hoặc Spring Boot bị ép version ngoài BOM.
- HTTP/JSON library bị nâng hoặc hạ ngoài kế hoạch.
- Test runtime và application runtime dùng các API khác version.

Lưu kết quả trước và sau nâng cấp để review. Không giải quyết xung đột bằng cách ép mọi dependency lên phiên bản mới nhất; cần xác định module nào được BOM quản lý và chỉ override khi có căn cứ tương thích.

## 4. Đọc release notes và migration guide

Không cần rà mọi tính năng Spring AI nếu ứng dụng chỉ dùng một phần nhỏ. Trước hết, lập danh sách API và capability đang thực sự được sử dụng:

- ChatModel.call(Prompt) và/hoặc ChatModel.stream(Prompt).
- ChatClient builder, default system prompt, advisors và fluent request API.
- Prompt, message roles, UserMessage, AssistantMessage và Media.
- ChatResponse, generation, metadata, finish reason và usage.
- Model options, sampling parameters và model selection.
- PromptTemplate, output converters và entity conversion.
- Tool calling, @Tool, @ToolParam và tool execution callbacks.
- Embedding, vector store, document reader hoặc RAG nếu có.
- Streaming, observation, tracing và metrics.
- Provider-specific properties, HTTP client và retry behavior.

Với mỗi mục, ghi API đang dùng, API thay thế nếu có, thay đổi hành vi và test cần chạy.

| Loại thay đổi | Điều cần tìm trong migration guide |
| --- | --- |
| API removed/deprecated | Method cũ còn tồn tại không, khi nào bị loại bỏ và API thay thế |
| Package/class moved | Import mới, module chứa class và dependency cần thiết |
| Signature changed | Kiểu tham số, kiểu trả về, generic type và exception |
| Default changed | Model mặc định, timeout, options, retry hoặc serialization |
| Behavior changed | Tool call, finish reason, usage, content mapping hoặc streaming |
| Configuration changed | Property prefix, tên field, kiểu dữ liệu và precedence |
| Starter changed | Artifact ID, auto-configuration và dependency transitive |
| Capability changed | Model/API hỗ trợ modality, structured output hoặc tool calling |

Tìm các annotation @Deprecated, compiler warning, import cũ, constructor/builder thay đổi, property không còn được bind và test fixture theo signature cũ. Nếu nâng qua nhiều release, đọc các migration note trung gian có ảnh hưởng đến API đang sử dụng. Đừng chỉ tìm method bị xóa: thay đổi default hoặc mapping có thể gây regression mà không tạo compile error.

## 5. Rà soát API cốt lõi của Spring AI

| API | Vai trò | Điểm cần xác minh |
| --- | --- | --- |
| ChatModel | Gọi chat model ở mức abstraction | Signature call/stream, model options và response metadata |
| ChatClient | API fluent xây dựng lời gọi chat | Builder, default prompt, advisors, tools và response spec |
| Prompt | Mang message và options của request | Constructor, message collection và cách truyền options |
| ChatResponse | Kết quả model gồm generation và metadata | Output, usage, finish reason và response metadata |
| Message/UserMessage | Biểu diễn message và nội dung người dùng | Role, media, constructor và serialization |
| ChatOptions | Tùy chọn sinh nội dung | Generic options và provider-specific options |
| ToolCallback | Cầu nối thực thi tool | Annotation, schema, callback provider và tool result |
| Advisors/ChatMemory | Bổ sung hành vi quanh lời gọi chat | Thứ tự advisor, API memory và repository configuration |

Ví dụ một lời gọi cấp cao:

~~~java
ChatResponse response = chatModel.call(prompt);

String answer = chatClient.prompt()
        .user("Giải thích dependency injection trong Spring.")
        .call()
        .content();
~~~

Đây là ví dụ khái niệm; xác minh method, package và cách khởi tạo theo phiên bản đích. Kiểm tra cả code gọi API lẫn test fixture tạo ChatResponse, Generation và Message. Nếu ứng dụng dùng ChatModel trực tiếp, rà cách tạo Prompt và đọc ChatResponse. Nếu dùng ChatClient, kiểm tra builder defaults và request-level options.

### 5.1. Model options không dùng thay thế tùy tiện giữa provider

Provider có thể khác tên tham số, miền giá trị hoặc cách diễn giải temperature, top-p, token limit, stop sequence và response format. Không dùng một ChatOptions của provider A cho model/provider B nếu integration không hỗ trợ kiểu đó.

Giữ cấu hình model-specific gần bean ChatModel tương ứng. Ưu tiên immutable configuration hoặc tạo options theo request; không sửa object options dùng chung trước mỗi request vì request đồng thời có thể ảnh hưởng lẫn nhau. Kiểm tra default value vì provider hoặc Spring AI có thể thay đổi mặc định sau nâng cấp.

## 6. Kiểm tra provider starter, endpoint và auto-configuration

Mỗi provider integration có thể có starter artifact, configuration prefix, SDK và capability riêng. Xác minh:

- Artifact ID hiện tại và artifact ID của release đích.
- Auto-configuration class/condition và bean được tạo.
- Tên property, kiểu property và giá trị mặc định.
- Model ID, endpoint/base URL, API version và region.
- Cách truyền credential, organization/project và deployment.
- Timeout, connection pool, retry và HTTP client.
- Hỗ trợ image/audio/video/document, structured output và tool calling.

Một số dòng Spring AI cũ dùng artifact theo dạng spring-ai-openai-spring-boot-starter; các dòng mới chuyển sang quy ước spring-ai-starter-model-openai. Đây là ví dụ về thay đổi tên starter, không phải quy tắc bảo đảm cho mọi provider hoặc mọi release.

Không suy ra đổi tên starter đồng nghĩa property cũng đổi tên theo cùng quy tắc. Artifact naming và configuration property là hai hợp đồng độc lập. Kiểm tra reference của provider integration đúng phiên bản.

Sau nâng cấp, kiểm tra bean wiring:

- ChatModel nào được tạo và bean nào là primary.
- Nhiều provider có tạo nhiều bean cùng kiểu không.
- ChatClient.Builder có nhận đúng model mặc định không.
- Các @Qualifier còn trỏ đúng bean.
- Advisor, ChatMemory, ToolCallbackProvider và vector store có được khởi tạo không.
- Bean thủ công có khiến auto-configuration back off ngoài ý muốn không.
- Profile test, staging và production có nạp đúng property không.

Với ứng dụng nhiều model, đặt tên bean rõ ràng và inject bằng @Qualifier. Không dựa vào thứ tự auto-configuration hoặc một bean mặc định không được xác định.

## 7. Rà soát property binding, profile và secret

Provider starter thường dùng prefix riêng trong application.yml. Ví dụ cấu hình OpenAI theo một dòng starter mới có thể có dạng:

~~~yaml
spring:
  ai:
    openai:
      api-key: OPENAI_API_KEY_FROM_SECRET_STORE
      chat:
        options:
          model: OPENAI_CHAT_MODEL
~~~

Các giá trị trên là placeholder minh họa, không phải secret hoặc model ID dùng trực tiếp. Prefix, tên property và vị trí options có thể thay đổi giữa release hoặc loại model. Đối chiếu property reference của starter đích và xác minh bằng context test.

Rà soát các nhóm cấu hình:

- API key, endpoint/base URL và deployment/model ID.
- Chat options như temperature, token limit, response format và stop sequences.
- Embedding, image, audio và transcription/speech options nếu ứng dụng dùng.
- Connection timeout, response timeout, proxy và connection pool.
- Retry, backoff, rate limit và quota handling.
- Advisor, ChatMemory, vector store và tool callback.
- Observability, tracing và property liên quan nội dung nhạy cảm.

Property cũ có thể bị bỏ qua trong khi ứng dụng vẫn khởi động và dùng default ngoài dự kiến. Xác minh model và endpoint thực tế sau binding.

Có thể gom cấu hình riêng của ứng dụng bằng ConfigurationProperties để xác thực policy nội bộ:

~~~java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Positive;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "app.ai")
public record AiApplicationProperties(
        @NotBlank String defaultModel,
        @Positive int maxOutputTokens,
        @Positive int maxConcurrentRequests
) {}
~~~

Đây là cấu hình do ứng dụng định nghĩa, không phải property chuẩn của Spring AI. Đăng ký configuration properties bằng scanning hoặc EnableConfigurationProperties và thêm Bean Validation implementation. Việc validate app.ai không thay thế kiểm tra property của provider starter; cần kiểm tra cả hai lớp.

Tách cấu hình theo môi trường:

| Môi trường | Cấu hình phù hợp |
| --- | --- |
| Local development | Model cục bộ hoặc credential developer có quyền giới hạn |
| Automated test | Secret riêng cho test, quota nhỏ và model cố định |
| Staging | Endpoint/model gần production nhưng dùng dữ liệu thử nghiệm |
| Production | Secret manager, endpoint được phê duyệt, quota và policy vận hành đầy đủ |

Không commit API key vào YAML, Docker image hoặc file build. Khi đổi property name, cập nhật manifest, Helm values, Kubernetes Secret reference và CI variables cùng lúc. Không bật debug configuration theo cách làm lộ secret qua log hoặc Actuator endpoint không được bảo vệ.

## 8. Kiểm tra các tính năng phụ thuộc API

### 8.1. Tool calling và advisors

Với tool calling, xác minh annotation/package, cách đăng ký tool, tool name, description và parameter schema. Kiểm tra arguments được parse đúng kiểu, tool callback được gọi đúng số lần, tool result trở lại hội thoại đúng role/type và provider/model đích còn hỗ trợ tool calling.

Tool có side effect vẫn phải được bảo vệ bằng authorization, idempotency và audit. Một thay đổi adapter có thể làm tool schema hoặc chu kỳ thực thi khác trước dù code vẫn biên dịch.

Với advisors, kiểm tra thứ tự thực thi, context key/type, memory/retrieval tenant filter và cách exception được truyền. Đảm bảo advisor không vô tình ghi log nội dung nhạy cảm.

### 8.2. Structured output và PromptTemplate

Structured output phụ thuộc schema, provider capability, output converter, JSON parser và validation của ứng dụng. Kiểm tra:

- API entity(...) hoặc converter đang sử dụng.
- Package và constructor của output converter.
- Cách schema/format instructions được tạo.
- JSON Schema keyword mà provider hỗ trợ.
- Jackson configuration, enum mapping, date/time và numeric coercion.
- Trường optional, nullable và required có giữ cùng semantics không.
- Bean Validation và domain validation có tiếp tục chạy sau conversion không.

Với PromptTemplate, kiểm tra placeholder syntax, renderer, delimiter và cách xử lý biến thiếu/null. Nếu template có JSON literal hoặc code snippet chứa dấu ngoặc, xác minh renderer không diễn giải nhầm thành placeholder. Giữ test cho quote, backslash, newline, Unicode và nội dung người dùng cung cấp.

Không coi việc entity(MyDto.class) trả object là bằng chứng object hợp lệ. Parse/conversion và validation là hai giai đoạn khác nhau. Kiểm tra malformed JSON, missing field, enum lạ, giá trị ngoài miền và domain invariant.

### 8.3. Streaming và metadata

Streaming cần được kiểm tra riêng với request đồng bộ:

- Kiểu trả về của stream() và generic type.
- Nội dung phát ra là token, text chunk hay ChatResponse delta.
- Metadata được phát trong chunk hay chỉ ở event cuối.
- Finish reason có được cung cấp và ánh xạ không.
- Cancellation có truyền đến HTTP client/provider không.
- Error sau một số chunk được xử lý ra sao.
- Client disconnect có hủy subscriber không.
- Proxy/gateway có buffer response không.

Nếu ứng dụng đo TTFT/TTFC, xác minh đúng sự kiện được đo sau nâng cấp. “First chunk” không nhất thiết tương đương token đầu tiên. Đo riêng model stream completion và HTTP/client completion.

Với ChatResponse metadata, kiểm tra usage, finish reason, model ID và response ID. Nếu provider không còn trả một trường, ghi unavailable/unknown theo hợp đồng telemetry thay vì tự gán default khiến dashboard hiểu nhầm.

### 8.4. Media và các capability khác

Nếu dùng image, audio, video hoặc document input, kiểm tra MIME type, serialization, giới hạn payload và capability của đúng model/provider. Không suy ra model mới hỗ trợ modality chỉ vì abstraction Spring AI không đổi. Với embeddings và vector store, xác minh embedding model/version, vector dimension, distance metric và tính tương thích với index hiện tại.

## 9. Xây dựng bộ kiểm thử sau nâng cấp

Nên phân tầng kiểm thử để phát hiện lỗi sớm và không phụ thuộc hoàn toàn vào provider thật.

| Tầng test | Phạm vi | Mục tiêu |
| --- | --- | --- |
| Dependency resolution | BOM, starter và provider SDK | Không có version conflict ngoài chủ đích |
| Compile/API test | Main source và test source | Phát hiện method, package hoặc signature đã đổi |
| Unit test | Prompt factory, options mapping, policy, converter, exception mapping | Xác minh logic ứng dụng độc lập provider |
| Configuration/context test | Application context, profile và properties | Xác minh bean, property binding và auto-configuration |
| Adapter contract test | HTTP mock server hoặc provider test endpoint | Xác minh path, headers, payload, response và error mapping |
| Provider smoke test | Model/provider thật hoặc model local | Xác nhận capability và hành vi thực tế |
| Regression/evaluation | Tập prompt, tool, DTO và media đại diện | So sánh chất lượng, finish reason, usage và lỗi |
| Load/performance test | Workload tương đương trước/sau | Đo latency, concurrency, throughput và chi phí |

Không dùng integration test với model thật cho mọi trường hợp unit. Mock/HTTP stub phù hợp để kiểm tra mapping, timeout, status code và retry; provider thật cần thiết để xác nhận capability và API contract thực tế.

### 9.1. Kiểm tra cấu hình bằng Spring Boot test

Một context test có thể xác minh bean và cấu hình nội bộ được tạo đúng:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;

@SpringBootTest(properties = {
    "app.ai.default-model=test-model",
    "app.ai.max-output-tokens=800",
    "app.ai.max-concurrent-requests=4"
})
@ActiveProfiles("test")
class AiConfigurationTest {

    @Autowired
    AiApplicationProperties properties;

    @Test
    void bindsApplicationAiProperties() {
        assertThat(properties.defaultModel()).isEqualTo("test-model");
        assertThat(properties.maxOutputTokens()).isEqualTo(800);
        assertThat(properties.maxConcurrentRequests()).isEqualTo(4);
    }
}
~~~

Ví dụ kiểm tra property do ứng dụng định nghĩa. Nếu context cần provider bean nhưng test không gọi mạng, dùng mock/disabled auto-configuration hoặc cấu hình test provider phù hợp. Không đặt API key production trong test. Bổ sung test khi thiếu property bắt buộc hoặc giá trị nằm ngoài miền cho phép.

### 9.2. Kiểm tra provider adapter bằng HTTP mock

Dùng MockWebServer, WireMock hoặc HTTP test server phù hợp để xác minh:

- URL/path và HTTP method.
- Header xác thực và content type, không in secret trong assertion output.
- Model name và model options.
- Message roles, tool schema và media payload.
- Cách parse content, usage, finish reason và response ID.
- Mapping lỗi 400, 401, 403, 429, 5xx và timeout.
- Retry/Retry-After và cancellation behavior nếu adapter hỗ trợ.

Mock server giúp test xác định và không tốn token. Nó chỉ chứng minh ứng dụng gửi/đọc đúng hợp đồng mà test định nghĩa, không chứng minh provider thật vẫn chấp nhận payload. Cần một số smoke test có kiểm soát với endpoint thật trước rollout.

## 10. Provider smoke test và đánh giá regression

Provider smoke test nên dùng credential riêng, model ID cố định, prompt ngắn và giới hạn output. Kiểm tra request được chấp nhận, response có nội dung và metadata cần thiết. Nếu dùng model local, xác minh server đang chạy, base URL đúng và model đã được tải.

Cùng một prompt có thể cho kết quả khác sau nâng cấp vì model, API defaults, serializer, prompt rendering hoặc provider behavior thay đổi. So sánh:

- Tỷ lệ response hợp lệ và conversion failure.
- Finish reason như stop, length, refusal/content filter hoặc tool call.
- Structured output schema validation pass rate.
- Tool selection accuracy, arguments validity và số lần thực thi.
- TTFT, total completion latency và HTTP end-to-end latency.
- Input/output token usage và chi phí ước tính.
- Rate limit, timeout, retry và provider error rate.
- Kết quả trên các ngôn ngữ, modality và nhóm tác vụ đại diện.

Dùng tập prompt cố định có tiêu chí đánh giá, nhưng không yêu cầu output giống hệt từng ký tự. Có thể chạy nhiều lần cho tác vụ biến thiên cao và đánh giá theo schema, rubric, nguồn tham chiếu và điều kiện nghiệp vụ. Tách dữ liệu phát triển khỏi holdout set nếu dùng kết quả để quyết định rollout.

Test provider thật cần quota và ngân sách giới hạn. Nếu thiếu secret, báo test chưa chạy hoặc chưa được cấu hình; không đánh dấu toàn bộ integration suite là pass.

## 11. Triển khai theo giai đoạn và rollback

Một quy trình nâng cấp thực tế:

1. **Inventory:** ghi lại JDK, Spring Boot, Spring AI BOM, starter, model ID, property và API đang dùng.
2. **Compatibility check:** xác minh release đích hỗ trợ JDK/Boot và provider integration cần thiết.
3. **Migration review:** liệt kê breaking changes, deprecation, property rename, starter rename và default change.
4. **Dependency update:** đổi BOM ở một nơi và bỏ version override không cần thiết.
5. **API migration:** cập nhật import, signature, constructor, options và tool/structured output integration.
6. **Configuration migration:** chuyển property theo tài liệu, kiểm tra profile và secret mapping.
7. **Verification:** chạy compile, unit, context, adapter contract, integration và regression test.
8. **Comparison:** đối chiếu latency, usage, quality, finish reason và error rate.
9. **Canary rollout:** triển khai cho một phần traffic hoặc môi trường giới hạn, theo dõi dashboard và log.
10. **Expand or rollback:** mở rộng khi đạt tiêu chí; quay về artifact/config trước nếu có regression nghiêm trọng.

Giữ bản ghi commit, BOM version, provider model và config version của mỗi lần triển khai để xác định thay đổi gây ra sự cố.

### 11.1. Chuẩn bị rollback

Rollback không chỉ là đổi lại dependency version. Cần xem xét:

- Artifact và cấu hình của phiên bản ứng dụng trước đó còn sẵn sàng không.
- Property mới có còn được phiên bản cũ hiểu không.
- DTO/schema hoặc dữ liệu đã lưu có thay đổi format không.
- Prompt/template version có được ghi nhận để tái xử lý không.
- Model ID hoặc provider endpoint có bị thay đổi không.
- Tool side effect đã thực hiện có cần bù trừ không.
- Metric/log format có tương thích dashboard cũ không.
- Cache key có bao gồm model/config version để tránh dùng kết quả không tương thích không.

Với thay đổi schema lưu trữ, dùng migration có kế hoạch và bảo đảm phiên bản cũ/mới không ghi dữ liệu gây lỗi cho nhau trong giai đoạn rollout. Không rollback mù quáng nếu đã thực hiện side effect hoặc thay đổi dữ liệu không tương thích; kiểm tra trạng thái và cơ chế bù trừ theo domain.

### 11.2. Theo dõi sau khi phát hành

So sánh với baseline trước phát hành:

- Tỷ lệ request thành công và lỗi theo provider/model.
- p50/p95/p99 latency và time to first token.
- Token input/output và chi phí ước lượng.
- Tỷ lệ structured output parse/validation thành công.
- Tỷ lệ tool call lỗi, moderation block/review và context overflow.
- Chất lượng câu trả lời theo rubric và tỷ lệ cần human review.
- Lỗi property binding, timeout, rate limit hoặc connection pool.

Đặt ngưỡng rollback/canary stop trước khi triển khai. Nếu chất lượng giảm dù latency tốt hơn, không tự coi đó là nâng cấp thành công; quyết định phải dựa trên SLA và yêu cầu nghiệp vụ.

## 12. Chẩn đoán lỗi thường gặp sau nâng cấp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Không tìm thấy class/method khi compile | Package hoặc API thay đổi, dependency module thiếu | Đọc migration guide và kiểm tra artifact chứa API |
| Ứng dụng không có ChatModel bean | Starter sai artifact, auto-configuration condition không thỏa hoặc property thiếu | Kiểm tra dependency tree, condition report và cấu hình provider |
| Model mặc định khác trước | Default model/property precedence thay đổi | Cấu hình model tường minh và kiểm tra request gửi đi |
| Provider trả 400 | Payload, endpoint, API version hoặc options mapping thay đổi | So sánh request contract bằng mock/trace đã che dữ liệu |
| Structured output parse lỗi tăng | Converter/schema/serializer hoặc model behavior thay đổi | Kiểm tra response an toàn, finish reason và validation metrics |
| Tool không được gọi hoặc gọi sai | Tool schema/annotation/callback mapping thay đổi | Kiểm tra tool definitions và integration contract |
| Property cũ bị bỏ qua | Prefix/tên property hoặc type binding thay đổi | Chuyển property theo reference release đích và viết context test |
| Latency hoặc chi phí tăng | Model/default options, retry, token usage hoặc HTTP client thay đổi | So sánh model/options/usage và từng attempt trước/sau |
| Streaming không kết thúc như mong đợi | Publisher semantics, metadata hoặc cancellation thay đổi | Test complete/error/cancel và kiểm tra client/proxy |
| Dependency conflict runtime | BOM bị trộn hoặc SDK bị override | Dùng một release train và kiểm tra dependency tree |

## 13. Checklist nâng cấp Spring AI

- [ ] Đã ghi lại JDK, Spring Boot, Spring AI và provider starter hiện tại.
- [ ] Phiên bản đích tương thích theo release notes/migration guide.
- [ ] BOM Spring AI được quản lý tập trung và không trộn release train.
- [ ] Dependency tree không có version conflict ngoài kế hoạch.
- [ ] Starter artifact và auto-configuration đã được xác minh.
- [ ] API ChatModel, ChatClient, Prompt và ChatResponse đã được rà soát.
- [ ] Tool calling, advisors và structured output đã có test hồi quy.
- [ ] PromptTemplate, converter và DTO validation vẫn đúng.
- [ ] Provider property, model ID, endpoint, region và API version được xác minh.
- [ ] Secret vẫn được inject server-side và không xuất hiện trong log.
- [ ] Timeout, retry, rate limit và cancellation có hành vi đúng.
- [ ] Usage, finish reason, latency và chi phí được so sánh trước/sau.
- [ ] Có unit, context, adapter contract và integration test.
- [ ] Có canary rollout, tiêu chí dừng và kế hoạch rollback.
- [ ] Schema, cache và tool side effect đã được xem xét cho rollback.

## 14. Tự kiểm tra

1. Vì sao cần kiểm tra ma trận JDK, Spring Boot và Spring AI trước khi nâng cấp?
2. Spring AI BOM giúp tránh vấn đề dependency nào?
3. Vì sao tên starter và property có thể thay đổi độc lập?
4. Những API cốt lõi nào cần rà soát sau khi nâng cấp?
5. Vì sao ChatOptions của các provider không nên dùng thay thế tùy tiện?
6. Làm thế nào phát hiện property cũ không còn được bind?
7. Vì sao cần cả context test, adapter contract test và provider smoke test?
8. Những chỉ số nào giúp phát hiện regression về chất lượng, latency và chi phí?
9. Vì sao cần canary, theo dõi baseline và chuẩn bị rollback?

Nâng cấp Spring AI an toàn cần đồng bộ nền tảng Java/Spring Boot, BOM, core, provider starter và cấu hình. Hãy đọc migration guide của đúng release, kiểm tra bean wiring cùng request/response mapping, chạy test theo từng tầng rồi triển khai có kiểm soát. Compile thành công chỉ là một cổng; tương thích vận hành và chất lượng model cần được xác minh riêng.
