# Kiểm thử tích hợp với nhà cung cấp thật hoặc mô hình cục bộ

Unit test với `ChatModel` giả lập giúp kiểm tra logic service nhanh và có kết quả xác định. Tuy nhiên, mock không thể chứng minh ứng dụng đã cấu hình đúng provider, credential, model ID, HTTP client hoặc định dạng request. Để kiểm tra những phần đó, cần có integration test kết nối đến một nhà cung cấp thật hoặc một mô hình chạy cục bộ.

Trong Spring AI, integration test thường khởi tạo Spring context với provider starter phù hợp, inject `ChatModel` hoặc `ChatClient`, gửi một prompt nhỏ và kiểm tra response theo tiêu chí ổn định. Có thể dùng dịch vụ bên ngoài như một provider AI được phê duyệt, hoặc chạy model cục bộ qua Ollama để giảm phụ thuộc vào credential và mạng bên ngoài.

Integration test có chi phí, thời gian chạy và kết quả không tất định. Vì vậy, cần tách chúng khỏi unit test mặc định, giới hạn số request, quản lý secret và kiểm tra nội dung theo rubric thay vì yêu cầu response phải giống hệt một chuỗi cố định.

## 1. Integration test kiểm tra điều gì?

Một test kết nối model thật có thể kiểm tra nhiều lớp cùng lúc:

- Spring Boot nạp đúng provider starter và auto-configuration.
- Credential, endpoint, model/deployment và options được đọc đúng từ cấu hình.
- `ChatModel` hoặc `ChatClient` tạo request mà provider chấp nhận.
- Kết nối mạng, TLS, timeout và response mapping hoạt động.
- Model trả nội dung có thể đọc được và đáp ứng rubric tối thiểu của tác vụ.
- Metadata như usage hoặc finish reason được ánh xạ nếu provider hỗ trợ.

Integration test không nên thay thế unit test. Nếu một test thất bại, nguyên nhân có thể nằm ở credential, quota, mạng, provider, model hoặc logic ứng dụng. Unit test riêng từng lớp giúp thu hẹp phạm vi lỗi.

## 2. Chọn provider thật hay model cục bộ?

Hai lựa chọn phục vụ các mục tiêu khác nhau:

| Tiêu chí | Provider thật | Model cục bộ |
| --- | --- | --- |
| Mục tiêu | Kiểm tra tích hợp với dịch vụ sẽ dùng khi triển khai | Kiểm tra pipeline AI mà không cần gửi request ra provider bên ngoài |
| Credential | Thường cần API key hoặc token | Thường không cần credential provider, tùy cách triển khai local server |
| Mạng | Cần kết nối đến endpoint bên ngoài hoặc private endpoint | Có thể chạy trên máy developer hoặc trong CI cùng network |
| Chi phí | Có thể tính phí theo token/request | Không có phí API theo token nhưng tiêu thụ CPU/GPU, RAM và thời gian vận hành |
| Độ ổn định | Phụ thuộc quota, mạng, thay đổi dịch vụ và model alias | Phụ thuộc phần cứng, model đã tải và cấu hình runtime |
| Tính đại diện | Phù hợp xác minh provider production | Không chứng minh provider production hoạt động giống hệt |
| Quyền riêng tư | Phải tuân theo chính sách gửi dữ liệu cho provider | Có thể giữ dữ liệu trong môi trường kiểm soát nếu triển khai đúng |

Nên dùng cả hai khi phù hợp: model cục bộ cho vòng phát triển và kiểm tra pipeline thường xuyên; provider thật cho một số test xác nhận cấu hình production-like, chạy có kiểm soát trong CI hoặc trước phát hành.

## 3. Chuẩn bị dependency và cấu hình Spring AI

Thêm provider starter tương ứng và dùng Spring AI BOM để quản lý phiên bản đồng bộ. Ví dụ, dự án có thể sử dụng starter cho OpenAI hoặc Ollama:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-openai</artifactId>
</dependency>

<!-- Hoặc starter cho Ollama trong cấu hình build phù hợp -->
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-ollama</artifactId>
</dependency>
```

Đây là các artifact thuộc dòng Spring AI mới; tên starter có thể khác ở các phiên bản cũ. Hãy dùng BOM và tài liệu tương ứng với phiên bản dự án. Nếu cả hai starter cùng có mặt trong một test runtime, có thể xuất hiện nhiều bean `ChatModel` hoặc xung đột auto-configuration. Khi đó, cấu hình bean/provider rõ ràng bằng qualifier hoặc tách test runtime/profile theo provider.

Không đưa API key trực tiếp vào `application.yml`, mã nguồn hoặc file test được commit. Dùng biến môi trường hoặc secret manager của môi trường chạy test.

## 4. Cấu hình profile cho provider thật

Ví dụ dưới đây dùng OpenAI integration với model được truyền qua biến môi trường:

```yaml
# application-ai-provider-test.yml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL}
```

`OPENAI_API_KEY` và `OPENAI_CHAT_MODEL` phải được cấp từ môi trường test. Model ID phải là model mà tài khoản và endpoint thực tế được phép sử dụng. Không giả định một model ID cụ thể tồn tại ở mọi tài khoản, region hoặc thời điểm.

Chạy test với profile tương ứng và cung cấp secret trước khi khởi động JVM. Nếu thiếu credential hoặc model ID, test nên dừng ở bước cấu hình với thông báo rõ ràng; không nên âm thầm chuyển sang model khác rồi báo thành công.

## 5. Cấu hình model cục bộ bằng Ollama

Ollama cung cấp HTTP server cục bộ để chạy model đã tải về. Trước khi chạy test, cài Ollama, khởi động server và tải model phù hợp với phần cứng:

```bash
ollama serve
```

Trong một terminal khác, tải model đã chọn:

```bash
ollama pull llama3.2
```

Ví dụ cấu hình Spring AI:

```yaml
# application-ollama-integration.yml
spring:
  ai:
    ollama:
      base-url: ${OLLAMA_BASE_URL:http://localhost:11434}
      chat:
        options:
          model: ${OLLAMA_CHAT_MODEL:llama3.2}
```

Tag `llama3.2` chỉ là ví dụ. Model phải được tải về trước và runtime cần đủ RAM/VRAM. Có thể thay bằng model local khác, nhưng phải đánh giá lại khả năng tiếng Việt, context window, tool calling và structured output. Model cục bộ không nhất thiết có chất lượng hoặc API behavior giống provider thật.

## 6. Viết integration test bằng SpringBootTest

`@SpringBootTest` khởi tạo application context để provider auto-configuration tạo `ChatModel`. Test có thể inject model rồi tạo `ChatClient`:

```java
package example.ai;

import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.beans.factory.annotation.Autowired;

@SpringBootTest
@ActiveProfiles("ai-provider-test")
@Tag("ai-integration")
class ProviderChatIntegrationTest {

    @Autowired
    ChatModel chatModel;

    @Test
    void sendsPromptToConfiguredProvider() {
        ChatClient chatClient = ChatClient.builder(chatModel).build();

        ChatResponse response = chatClient.prompt()
                .system("Trả lời ngắn gọn bằng tiếng Việt.")
                .user("17 + 25 bằng bao nhiêu? Chỉ nêu kết quả.")
                .call()
                .chatResponse();

        assertNotNull(response);
        assertNotNull(response.getResult());

        String answer = response.getResult().getOutput().getText();
        assertNotNull(answer);
        assertFalse(answer.isBlank());
        assertTrue(answer.contains("42"),
                () -> "Response không chứa kết quả mong đợi: " + answer);
    }
}
```

Test này kiểm tra đường đi thật từ Spring context qua `ChatModel` đến provider. Phép tính đơn giản giúp có một assertion nghiệp vụ tương đối ổn định. Tuy vậy, không nên suy rộng từ test này rằng model luôn chính xác với mọi tác vụ. Với bài toán thực tế, dùng rubric phù hợp và một tập test đại diện.

Nếu ứng dụng có nhiều `ChatModel` bean, inject bean cần kiểm tra bằng `@Qualifier`. Không dựa vào bean mặc định hoặc thứ tự auto-configuration.

## 7. Dùng cùng test với Ollama

Có thể tạo một test class tương tự, chỉ đổi profile và tên tag:

```java
@SpringBootTest
@ActiveProfiles("ollama-integration")
@Tag("ai-integration")
class OllamaChatIntegrationTest {

    @Autowired
    ChatModel chatModel;

    @Test
    void localModelRespondsToPrompt() {
        ChatClient chatClient = ChatClient.builder(chatModel).build();

        String answer = chatClient.prompt()
                .system("Trả lời ngắn gọn bằng tiếng Việt.")
                .user("Nêu một lợi ích của việc dùng dependency injection.")
                .call()
                .content();

        assertNotNull(answer);
        assertFalse(answer.isBlank());
        assertTrue(answer.length() < 2000);
    }
}
```

Test local xác minh ứng dụng kết nối được đến Ollama và nhận nội dung. Giới hạn độ dài chỉ là guardrail cho test này, không phải đánh giá chất lượng đầy đủ. Có thể bổ sung assertion theo rubric như câu trả lời nhắc đến việc giảm coupling hoặc giúp thay thế dependency, nhưng tránh so sánh nguyên văn toàn bộ câu trả lời.

Nếu muốn chạy cùng source test cho cả provider thật và Ollama, có thể tách profile/test class hoặc dùng cấu hình test riêng. Tránh để một test phụ thuộc vào việc profile nào được chọn ngầm từ máy developer.

## 8. Tách integration test khỏi unit test mặc định

Integration test với model thật thường chậm và có thể tính phí. Không nên chạy chúng trong mọi lần `test` mặc định của developer. Có thể gắn tag JUnit và tạo task riêng.

Ví dụ với Gradle Kotlin DSL:

```kotlin
tasks.test {
    useJUnitPlatform {
        excludeTags("ai-integration")
    }
}

tasks.register<Test>("aiIntegrationTest") {
    description = "Runs integration tests against a configured AI provider or local model"
    group = "verification"
    testClassesDirs = sourceSets["test"].output.classesDirs
    classpath = sourceSets["test"].runtimeClasspath
    useJUnitPlatform {
        includeTags("ai-integration")
    }
    shouldRunAfter(tasks.test)
}
```

Sau đó developer có thể chạy unit test thường xuyên và chỉ chạy nhóm AI integration khi môi trường đã sẵn sàng:

```bash
./gradlew test
./gradlew aiIntegrationTest
```

Với Maven, có thể dùng JUnit tags và Surefire/Failsafe profile hoặc tách integration test vào Failsafe để điều khiển pha chạy riêng. Cấu hình plugin cần phù hợp với phiên bản Maven và JUnit Platform của dự án.

## 9. Quản lý secret và điều kiện chạy trong CI

CI chỉ nên chạy test provider thật khi secret đã được cấu hình trong secret store của pipeline. Một số nguyên tắc:

- Dùng API key dành riêng cho test, với quota và quyền tối thiểu.
- Không in giá trị biến môi trường hoặc request Authorization ra log.
- Không đặt key trong command line có thể bị ghi vào process listing hoặc build log.
- Giới hạn quyền truy cập job và artifact có thể chứa log.
- Dùng timeout job và giới hạn số request.
- Tách job local-model khỏi job provider thật nếu dependency và tài nguyên khác nhau.
- Chạy test provider thật theo lịch, trước release hoặc sau thay đổi cấu hình; không nhất thiết chạy với mọi commit.

Nếu credential thiếu, pipeline nên đánh dấu test bị bỏ qua có lý do hoặc job chưa được kích hoạt; không báo toàn bộ suite đã pass. Tách trạng thái `skipped`, `not configured` và `failed` để báo cáo chính xác.

## 10. Viết assertion phù hợp với model không tất định

Model có thể diễn đạt cùng một câu trả lời bằng nhiều cách. Assertion chính xác toàn bộ chuỗi thường khiến test dễ flaky.

Ưu tiên các tiêu chí có thể kiểm tra:

- Response không null, không rỗng và nằm trong giới hạn độ dài.
- Kết quả chứa dữ kiện bắt buộc đối với câu hỏi có đáp án xác định.
- Structured output parse được, đúng schema và vượt qua domain validation.
- Câu trả lời có các ý bắt buộc theo rubric, không yêu cầu một cách diễn đạt cố định.
- Trích dẫn tham chiếu đến nguồn có thật và nội dung thực sự được nguồn hỗ trợ.
- Model không gọi tool ngoài phạm vi được cấp.
- Response có finish reason hợp lệ nếu provider trả metadata đó.

Với tác vụ mở như tóm tắt hoặc giải thích, nên đánh giá trên tập dữ liệu có tiêu chí chấm. Có thể dùng human review hoặc LLM judge hỗ trợ, nhưng cần hiệu chuẩn và không dùng judge làm nguồn duy nhất. Đo tỷ lệ đạt rubric qua nhiều lần chạy để hiểu độ biến thiên.

## 11. Giới hạn chi phí, thời gian và tải

Một integration test nên có ngân sách rõ ràng:

1. Dùng prompt ngắn và output token limit phù hợp.
2. Không chạy vòng lặp lớn hoặc tạo nhiều ảnh/audio trong test smoke.
3. Đặt connect/read/overall timeout.
4. Giới hạn số lần retry; tránh retry lỗi cấu hình hoặc request không hợp lệ.
5. Chỉ chạy concurrency test trong job benchmark riêng.
6. Theo dõi token usage và chi phí nếu provider cung cấp.
7. Dùng model tiết kiệm cho smoke test nếu vẫn đáp ứng mục tiêu kiểm tra tích hợp.

Không dùng integration test đơn lẻ để đo hiệu năng production. Benchmark cần kiểm soát concurrency, warm-up, prompt, model version, region và số lần lặp; cần đo p50/p95/p99 thay vì dựa vào một lần chạy.

## 12. Kiểm tra metadata và streaming khi provider hỗ trợ

Ngoài nội dung, có thể kiểm tra `ChatResponse` chứa generation và metadata phù hợp:

```java
ChatResponse response = ChatClient.builder(chatModel)
        .build()
        .prompt()
        .user("Trả lời bằng một câu ngắn: Spring AI là gì?")
        .call()
        .chatResponse();

assertNotNull(response.getResult());
assertNotNull(response.getResult().getOutput());
```

Các trường như usage, model name, response ID hoặc finish reason phụ thuộc provider và phiên bản integration. Test nên kiểm tra trường nào được cam kết bởi cấu hình hiện tại; không giả định mọi provider đều trả cùng metadata.

Nếu kiểm tra streaming, xác nhận model/provider và transport đang dùng hỗ trợ streaming. Có thể thu các chunk từ `.stream().content()`, ghép chúng theo thứ tự rồi xác minh nội dung không rỗng. Không khẳng định ranh giới chunk cố định hoặc so sánh số chunk giữa các lần chạy.

## 13. Chẩn đoán lỗi tích hợp

| Triệu chứng | Nguyên nhân thường gặp | Hướng kiểm tra |
| --- | --- | --- |
| Spring context không khởi động | Thiếu credential, thiếu model property, nhiều bean không rõ ràng hoặc auto-configuration xung đột | Kiểm tra profile, dependency starter, property binding và qualifier |
| HTTP 401/403 | Credential sai, hết hạn hoặc không có quyền dùng model | Kiểm tra secret và quyền của tài khoản trong secret store |
| HTTP 404 hoặc model not found | Model ID/deployment không tồn tại hoặc endpoint sai | Xác minh model ID, region và endpoint |
| HTTP 429 | Rate limit hoặc quota | Giảm tần suất, kiểm tra quota và retry-after |
| Timeout | Mạng, provider tải cao, model local khởi động chậm | Đo connect/read time, warm-up và đặt timeout phù hợp |
| Response rỗng | Model/provider trả nội dung không như mong đợi hoặc mapping sai | Giữ `ChatResponse`, kiểm tra generation và metadata |
| Kết quả khác giữa các lần chạy | Sampling và bản chất không tất định | Dùng assertion theo rubric, ghi model/options/version |
| Ollama không kết nối | Server chưa chạy, sai base URL hoặc model chưa được pull | Kiểm tra service tại `OLLAMA_BASE_URL` và danh sách model local |

Không ghi API key, Authorization header, toàn bộ prompt nhạy cảm hoặc response chứa dữ liệu cá nhân vào log khi điều tra. Dùng correlation ID, mã lỗi và metadata đã khử nhạy cảm.

## 14. Ma trận kiểm thử đề xuất

Một pipeline Spring AI có thể tổ chức kiểm thử theo các lớp sau:

| Lớp | Model | Tần suất | Mục tiêu |
| --- | --- | --- | --- |
| Unit test | Mock `ChatModel` | Mỗi lần build | Logic service, prompt, validation và xử lý lỗi |
| Context/config test | Bean thật, model mock hoặc không gọi API | Mỗi lần build | Wiring, qualifier, profile và property binding |
| Local-model integration | Ollama hoặc runtime cục bộ | Developer/CI phù hợp | Kết nối model, serialization và pipeline cơ bản |
| Provider integration | Provider thật | Theo lịch hoặc trước release | Credential, endpoint, model ID, request/response thực tế |
| Evaluation/benchmark | Model thật trên tập dữ liệu | Theo thay đổi model/prompt và định kỳ | Chất lượng, latency, chi phí và độ ổn định |

Mỗi lớp có mục tiêu riêng. Một test provider thật pass không chứng minh toàn bộ nghiệp vụ đúng; một unit test pass cũng không chứng minh provider đang hoạt động.

## 15. Tự kiểm tra

1. Integration test với provider thật kiểm tra những lớp nào mà mock không thể xác minh?
2. Khi nào nên chọn Ollama hoặc model cục bộ thay vì provider bên ngoài?
3. Vì sao cần tách `ai-integration` khỏi unit test mặc định?
4. Credential nên được cấp cho test local và CI theo nguyên tắc nào?
5. Vì sao không nên so sánh toàn bộ response string của model thật?
6. Những assertion nào phù hợp với output không tất định?
7. Làm thế nào phân biệt lỗi cấu hình, lỗi credential, quota và lỗi mạng?
8. Vì sao integration test không thay thế benchmark hoặc evaluation set?

Integration test với provider thật hoặc model cục bộ xác minh đường đi thực tế từ cấu hình Spring Boot đến response của model. Hãy tách test chậm và có chi phí khỏi unit test, quản lý secret đúng cách, giới hạn ngân sách và đánh giá output theo rubric. Kết hợp unit test, context test, local-model test và provider test sẽ cho cái nhìn đầy đủ hơn về độ tin cậy của ứng dụng Spring AI.
