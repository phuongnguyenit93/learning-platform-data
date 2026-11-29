# Thêm starter theo nhà cung cấp bằng Maven hoặc Gradle

Spring AI tích hợp các mô hình AI vào ứng dụng Spring Boot thông qua những API như `ChatModel`, `ChatClient`, `Prompt` và `ChatResponse`. Để kết nối một nhà cung cấp cụ thể, dự án cần thêm starter tương ứng vào hệ thống build. Starter đưa các thư viện tích hợp và cấu hình tự động cần thiết vào classpath, giúp ứng dụng khởi tạo model mà không phải tự viết toàn bộ mã kết nối HTTP.

Mỗi nhà cung cấp có starter và nhóm cấu hình riêng. Ví dụ, ứng dụng có thể dùng OpenAI qua API từ xa hoặc Ollama chạy trong môi trường phát triển. Maven và Gradle đều quản lý dependency của Spring AI theo BOM để các thành phần cùng một release train sử dụng phiên bản tương thích.

## 1. Hiểu vai trò của starter và BOM

Một dependency starter thường đảm nhiệm các phần sau:

- Đưa adapter của Spring AI cho một provider vào classpath.
- Kéo theo SDK hoặc thư viện cần thiết để giao tiếp với provider.
- Cung cấp Spring Boot auto-configuration để tạo bean model khi điều kiện cấu hình phù hợp.
- Đưa các thuộc tính cấu hình chuẩn của provider vào hệ thống cấu hình Spring.

Starter không tự cấp quyền truy cập dịch vụ. Ứng dụng vẫn cần cấu hình endpoint, model hoặc deployment phù hợp và thông tin xác thực nếu provider yêu cầu.

**BOM (Bill of Materials)** là một tập quản lý phiên bản dependency. Spring AI cung cấp BOM `org.springframework.ai:spring-ai-bom`. Khi import BOM, dự án có thể khai báo các starter Spring AI mà không lặp lại version cho từng dependency. Điều này giảm nguy cơ trộn các module Spring AI từ những phiên bản khác nhau.

Hãy chọn một release Spring AI tương thích với phiên bản Spring Boot và Java của dự án. Tra cứu bảng tương thích và hướng dẫn nâng cấp của chính release đó trước khi chọn version; không mặc định mọi phiên bản Spring Boot đều tương thích với mọi release Spring AI. Giữ các module Spring AI trong cùng release train, trừ khi tài liệu chính thức hướng dẫn rõ cách ghi đè.

## 2. Chọn starter theo nhà cung cấp

Các artifact phổ biến có group ID `org.springframework.ai`:

| Nhà cung cấp hoặc runtime | Artifact starter | Trường hợp sử dụng |
|---|---|---|
| OpenAI | `spring-ai-starter-model-openai` | Gọi các model chat qua API OpenAI |
| Azure OpenAI | `spring-ai-starter-model-azure-openai` | Dùng deployment model được triển khai trên Azure OpenAI |
| Anthropic | `spring-ai-starter-model-anthropic` | Gọi model Claude qua dịch vụ Anthropic |
| Ollama | `spring-ai-starter-model-ollama` | Kết nối model được phục vụ bởi Ollama, thường dùng trong môi trường local hoặc hạ tầng tự quản lý |
| Google Vertex AI Gemini | `spring-ai-starter-model-vertex-ai-gemini` | Gọi Gemini thông qua Vertex AI |
| Google GenAI | `spring-ai-starter-model-google-genai` | Tích hợp API Google GenAI |
| Amazon Bedrock Converse | `spring-ai-starter-model-bedrock-converse` | Gọi model thông qua API Bedrock Converse |
| Mistral AI | `spring-ai-starter-model-mistral-ai` | Gọi model của Mistral AI |

Danh sách và tên artifact có thể thay đổi giữa các release. Hãy kiểm tra tài liệu starter của đúng phiên bản Spring AI mà dự án sử dụng. Trong ví dụ bên dưới, OpenAI được dùng làm provider minh họa cho dịch vụ từ xa và Ollama làm ví dụ cho endpoint tự quản lý.

## 3. Chuẩn bị dự án

Trước khi thêm starter, kiểm tra dự án đã có:

1. JDK đáp ứng yêu cầu của phiên bản Spring Boot và Spring AI đã chọn.
2. Spring Boot parent hoặc plugin và dependency management đang được cấu hình nhất quán.
3. Một hệ thống build đang được dùng: Maven hoặc Gradle.
4. Thông tin model, endpoint và thông tin xác thực của provider (nếu cần).

Không cần thêm đồng thời cấu hình Maven và Gradle cho cùng một dự án. Hãy dùng hệ thống build hiện có để tránh hai nguồn dependency khác nhau.

## 4. Thêm starter bằng Maven

### 4.1. Import Spring AI BOM

Trong `pom.xml`, khai báo version Spring AI dưới dạng property và import BOM trong `dependencyManagement`. Ví dụ dưới đây minh họa các phần cần thêm vào một dự án Spring Boot đã có parent hoặc cấu hình quản lý dependency:

```xml
<properties>
    <java.version>17</java.version>
    <spring-ai.version>YOUR_SPRING_AI_VERSION</spring-ai.version>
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
```

Thay `YOUR_SPRING_AI_VERSION` bằng release Spring AI tương thích với Spring Boot của dự án. Ví dụ `java.version` cũng phải đáp ứng yêu cầu thực tế của release; không hạ phiên bản Java của một dự án chỉ để khớp đoạn minh họa.

Nếu dự án đã import Spring AI BOM ở parent POM hoặc một BOM nội bộ, không khai báo BOM lần thứ hai một cách tùy tiện. Kiểm tra dependency management hiện có trước khi thêm.

### 4.2. Thêm starter OpenAI

Thêm dependency sau vào phần `dependencies` của `pom.xml`:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-model-openai</artifactId>
    </dependency>
</dependencies>
```

Vì BOM đã quản lý version, dependency không cần khai báo `<version>`. Nếu muốn chuyển sang Ollama, có thể thay artifact bằng `spring-ai-starter-model-ollama` và cấu hình endpoint cùng model Ollama. Không thêm cả hai starter chỉ để thử cho nhanh nếu ứng dụng chưa có chủ đích cấu hình nhiều model.

### 4.3. Kiểm tra dependency

Chạy lệnh sau ở thư mục có `pom.xml`:

```bash
./mvnw dependency:tree -Dincludes=org.springframework.ai
```

Trên Windows có thể dùng `mvnw.cmd` thay cho `./mvnw`. Kết quả giúp xác nhận starter và các module Spring AI được phân giải. Nếu thấy nhiều version của các module Spring AI, hãy kiểm tra BOM, dependency được khai báo trực tiếp và các dependency transitively kéo vào.

## 5. Thêm starter bằng Gradle

Gradle cũng có thể import BOM thông qua `platform`. Ví dụ sau dùng Groovy DSL trong `build.gradle`:

```groovy
ext {
    springAiVersion = 'YOUR_SPRING_AI_VERSION'
}

dependencies {
    implementation platform("org.springframework.ai:spring-ai-bom:${springAiVersion}")
    implementation 'org.springframework.ai:spring-ai-starter-model-openai'
}
```

Thay placeholder bằng release tương thích với Spring Boot và Java của dự án. Nếu dự án dùng Spring Dependency Management plugin thay cho native Gradle platform, hãy theo cách import BOM mà dự án đang chuẩn hóa; không cấu hình hai cơ chế quản lý version chồng chéo nếu không có lý do rõ ràng.

Với Gradle Kotlin DSL trong `build.gradle.kts`, cú pháp tương ứng là:

```kotlin
val springAiVersion = "YOUR_SPRING_AI_VERSION"

dependencies {
    implementation(platform("org.springframework.ai:spring-ai-bom:$springAiVersion"))
    implementation("org.springframework.ai:spring-ai-starter-model-openai")
}
```

Kiểm tra dependency runtime bằng lệnh:

```bash
./gradlew dependencies --configuration runtimeClasspath
```

Trên Windows có thể dùng `gradlew.bat`. Nếu chỉ muốn lọc dependency, dùng `dependencyInsight` với tên module cần kiểm tra, chẳng hạn `spring-ai-starter-model-openai`.

## 6. Cấu hình thông tin kết nối provider

Thêm starter chỉ cung cấp phần tích hợp. Ứng dụng vẫn cần các thuộc tính runtime.

### 6.1. Ví dụ với OpenAI

Đặt cấu hình trong `application.yml`:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL}
```

Thiết lập biến môi trường `OPENAI_API_KEY` và `OPENAI_CHAT_MODEL` trong môi trường chạy ứng dụng hoặc secret manager của nền tảng triển khai. Giá trị model phải là model mà tài khoản và endpoint hiện tại được phép sử dụng. Không commit API key thật vào Git, không đưa key vào Docker image và không in key ra log.

### 6.2. Ví dụ với Ollama

Nếu đã cài và khởi chạy Ollama, cấu hình endpoint cùng tên model đã được tải:

```yaml
spring:
  ai:
    ollama:
      base-url: ${OLLAMA_BASE_URL:http://localhost:11434}
      chat:
        options:
          model: ${OLLAMA_CHAT_MODEL}
```

Đảm bảo model được tải và Ollama có thể truy cập từ tiến trình Spring Boot. Khi ứng dụng chạy trong Docker, `localhost` thường trỏ về chính container ứng dụng; hãy dùng hostname hoặc service name mà container có thể truy cập thay vì mặc định dùng `localhost`.

Tên thuộc tính và tùy chọn có thể khác theo provider hoặc release. Đối chiếu trang cấu hình của starter tương ứng nếu Spring không nhận thuộc tính hoặc provider báo thiếu cấu hình.

## 7. Sử dụng ChatClient sau khi thêm starter

Với một model được auto-configure, Spring AI có thể cung cấp `ChatClient.Builder` để tạo client phục vụ nghiệp vụ:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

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
```

Ví dụ giả định starter, thông tin xác thực và model đã được cấu hình đúng, đồng thời ứng dụng chỉ có một model chat mặc định phù hợp. `ChatClient` xây dựng prompt và gọi model thông qua API của Spring AI; starter của provider chịu trách nhiệm tích hợp cụ thể.

Nếu ứng dụng cần nhiều provider hoặc nhiều model cùng lúc, không nên giả định chỉ cần thêm nhiều starter là Spring sẽ tự chọn đúng model. Nhiều bean `ChatModel` có thể gây xung đột khi inject theo kiểu. Hãy cấu hình bean model một cách tường minh, đặt tên hoặc dùng `@Qualifier`, rồi tạo `ChatClient` từ model được chọn. Quy tắc định tuyến cũng cần được kiểm thử để yêu cầu chứa dữ liệu nhạy cảm không vô tình chuyển sang provider chưa được phê duyệt.

## 8. Kiểm tra tích hợp theo từng bước

Sau khi khai báo dependency và cấu hình provider, kiểm tra theo trình tự:

1. **Build dependency:** chạy Maven hoặc Gradle để xác nhận artifact tồn tại và version được phân giải đúng.
2. **Khởi động ứng dụng:** kiểm tra Spring Boot tạo được các bean cần thiết, không có lỗi cấu hình hoặc xung đột bean.
3. **Xác minh kết nối:** kiểm tra endpoint, DNS, chứng chỉ TLS, proxy và quyền truy cập mạng từ đúng môi trường chạy ứng dụng.
4. **Gửi yêu cầu nhỏ:** gọi một prompt ngắn đến model đã cấu hình, xác nhận nhận được nội dung phản hồi.
5. **Kiểm tra usage và lỗi:** quan sát metadata nếu provider trả về, đồng thời kiểm tra hành vi khi thiếu key, sai model hoặc provider không sẵn sàng.
6. **Chạy kiểm thử ứng dụng:** kiểm tra service và luồng nghiệp vụ; dùng mock hoặc test double khi không muốn phụ thuộc mạng và chi phí của provider trong unit test.

Không nên coi việc build thành công là bằng chứng API key, endpoint hoặc model đã hoạt động. Build chỉ xác nhận dependency có thể được phân giải và biên dịch theo cấu hình hiện tại.

## 9. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
|---|---|---|
| Không tìm thấy artifact starter | Sai artifact ID, release chưa có artifact đó hoặc repository không truy cập được | Đối chiếu tên starter trong tài liệu đúng phiên bản, kiểm tra repository và proxy Maven/Gradle |
| Các module Spring AI có nhiều version | BOM không được import, version bị ghi đè hoặc dependency khác kéo phiên bản không tương thích | Xem dependency tree/insight, bỏ version khai báo riêng nếu BOM quản lý và căn chỉnh release train |
| Không tạo được `ChatClient.Builder` hoặc `ChatModel` | Starter chưa có trên runtime classpath, auto-configuration bị loại trừ hoặc thiếu cấu hình cần thiết | Kiểm tra dependency runtime, điều kiện auto-configuration và log khởi động |
| `NoUniqueBeanDefinitionException` | Có nhiều bean model cùng kiểu nhưng điểm inject không xác định được bean cần dùng | Dùng `@Qualifier`, cấu hình bean tường minh hoặc chọn model rõ ràng khi tạo `ChatClient` |
| Lỗi xác thực 401 hoặc 403 | API key sai, hết hạn, thiếu quyền hoặc tài khoản không được phép dùng model | Kiểm tra secret trong môi trường chạy và quyền của tài khoản; không ghi key vào log |
| Không tìm thấy model hoặc deployment | Tên model/deployment sai, model chưa được cấp quyền hoặc endpoint thuộc môi trường khác | Kiểm tra model ID, deployment name, vùng và endpoint theo provider |
| Connection refused hoặc timeout | Provider chưa chạy, URL sai, DNS/proxy/firewall hoặc dịch vụ không sẵn sàng | Kiểm tra kết nối từ máy/container chạy ứng dụng và trạng thái dịch vụ |
| Ollama không truy cập được trong container | `localhost` trỏ về container ứng dụng thay vì máy hoặc container Ollama | Dùng hostname/service name đúng trong network và xác minh cổng Ollama |
| `NoSuchMethodError` hoặc lỗi class | Các thư viện Spring Boot, Spring AI hoặc SDK provider không tương thích | Kiểm tra BOM và dependency tree, loại bỏ version override ngoài ý muốn |

Khi xử lý lỗi, giữ lại mã trạng thái, mã lỗi provider và correlation ID cần thiết. Che API key, access token, prompt nhạy cảm và dữ liệu người dùng trong log cũng như báo cáo sự cố.

## 10. Thực hành: chuyển từ OpenAI sang Ollama

Giả sử service đang sử dụng `ChatClient` được tạo từ `ChatClient.Builder`. Để thử Ollama trong môi trường phát triển:

1. Chọn release Spring AI tương thích và giữ nguyên BOM.
2. Thay dependency starter OpenAI bằng `spring-ai-starter-model-ollama` trong cấu hình build.
3. Đặt `OLLAMA_BASE_URL` và `OLLAMA_CHAT_MODEL` theo môi trường.
4. Khởi động Ollama, tải model cần dùng và xác nhận endpoint truy cập được.
5. Chạy lại ứng dụng và gửi cùng bộ prompt kiểm thử.
6. So sánh chất lượng, độ trễ, tài nguyên và hành vi lỗi trên cùng dữ liệu.

Vì `ChatClient` giữ cách gọi ở tầng ứng dụng, service đơn giản có thể tiếp tục dùng cùng kiểu API. Tuy nhiên, kết quả, giới hạn ngữ cảnh, hỗ trợ tính năng, cấu hình và hiệu năng của model thay đổi theo provider. Hãy kiểm thử lại structured output, streaming, tool calling và usage nếu ứng dụng sử dụng các tính năng đó.

## 11. Checklist hoàn tất thiết lập

- [ ] Đã chọn release Spring AI tương thích với Spring Boot và Java của dự án.
- [ ] Đã import `spring-ai-bom` trong Maven hoặc Gradle platform.
- [ ] Đã thêm đúng starter cho provider cần sử dụng.
- [ ] Đã xác nhận các module Spring AI dùng cùng release train.
- [ ] Đã cấu hình endpoint, model/deployment và thông tin xác thực qua biến môi trường hoặc secret manager.
- [ ] Đã khởi động ứng dụng và xác nhận các bean model/client được tạo đúng.
- [ ] Đã gửi thử một prompt và nhận phản hồi từ provider.
- [ ] Đã kiểm tra lỗi kết nối, xác thực, model không tồn tại và cấu hình nhiều bean nếu có.
- [ ] Đã bảo vệ API key và dữ liệu nhạy cảm trong cấu hình, log và quy trình triển khai.

## Kết luận

Thêm starter là bước kết nối Spring AI với một nhà cung cấp model. Maven import `spring-ai-bom` qua `dependencyManagement`, còn Gradle dùng `platform`; sau đó khai báo starter đúng provider và cấu hình endpoint, model cùng thông tin xác thực ở runtime. Khi build và khởi động thành công, hãy gửi prompt thử nghiệm để xác nhận tích hợp thực sự hoạt động. Nếu dùng nhiều provider, cấu hình model và định tuyến tường minh để ứng dụng chọn đúng dịch vụ cho từng yêu cầu.
