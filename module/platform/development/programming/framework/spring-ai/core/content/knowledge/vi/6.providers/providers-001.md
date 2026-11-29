# Lựa chọn dịch vụ đám mây hoặc mô hình chạy cục bộ

Khi tích hợp Spring AI vào ứng dụng Spring Boot, một quyết định quan trọng là chọn nơi mô hình AI được vận hành. Ứng dụng có thể gọi một dịch vụ AI do nhà cung cấp quản lý qua Internet, hoặc gửi yêu cầu đến mô hình được triển khai trong máy phát triển, máy chủ riêng hay cụm hạ tầng của tổ chức.

Spring AI cung cấp các abstraction như `ChatModel`, `ChatClient` và `EmbeddingModel` để mã ứng dụng làm việc với nhiều integration. Nhờ đó, lựa chọn cloud hay local thường là quyết định triển khai và vận hành. Tuy vậy, mỗi provider và model vẫn có khả năng, tham số, định dạng dữ liệu và giới hạn riêng. Muốn chuyển đổi an toàn, ứng dụng cần giới hạn phụ thuộc vào API đặc thù và kiểm thử lại hành vi thực tế.

## 1. Hai cách triển khai mô hình

### 1.1. Dịch vụ AI trên cloud

Với mô hình cloud, ứng dụng gửi request qua mạng đến API của một nhà cung cấp. Nhà cung cấp chịu trách nhiệm vận hành hạ tầng suy luận và cung cấp model theo dịch vụ.

Các ví dụ thường gặp trong hệ sinh thái Spring AI gồm:

- OpenAI.
- Anthropic.
- Google GenAI.
- Amazon Bedrock.
- Mistral AI.
- Các dịch vụ khác có integration riêng hoặc API tương thích với OpenAI.

Ứng dụng thường cần tài khoản, thông tin xác thực, endpoint và model id. Chi phí có thể được tính theo token, request, model, năng lực xử lý hoặc thỏa thuận dịch vụ. Cloud phù hợp khi nhóm phát triển muốn dùng model do nhà cung cấp vận hành, cần mở rộng theo nhu cầu và không muốn tự quản lý máy chủ suy luận.

### 1.2. Mô hình chạy cục bộ hoặc trên hạ tầng riêng

Với mô hình local, model được tải và chạy trên máy phát triển hoặc hạ tầng do tổ chức quản lý. Ứng dụng gọi model qua HTTP nội bộ hoặc một runtime tích hợp trực tiếp.

Một số lựa chọn có thể gặp trong Spring AI:

- **Ollama:** chạy nhiều model trên máy hoặc máy chủ riêng, cung cấp HTTP API; Spring AI có integration chat và embedding.
- **Docker Model Runner:** cung cấp endpoint tương thích OpenAI để ứng dụng kết nối qua OpenAI integration; tính năng thực tế phụ thuộc model được chạy.
- **Transformers (ONNX):** có thể chạy một số tác vụ embedding trong JVM; đây là lựa chọn cho embedding, không nên mặc định nó là chat runtime.
- **Qxotic jinfer:** integration do cộng đồng duy trì, có thể chạy các model chat, embedding và audio tùy model.

Local không đồng nghĩa với việc model nhất thiết phải chạy trên laptop của lập trình viên. Một dịch vụ Ollama có thể được triển khai trên máy chủ GPU nội bộ và được nhiều instance ứng dụng gọi qua mạng riêng. Cần phân biệt nơi model được tính toán với nơi ứng dụng Spring Boot đang chạy.

## 2. So sánh cloud và local

| Tiêu chí | Dịch vụ cloud | Mô hình local / hạ tầng riêng |
| --- | --- | --- |
| Hạ tầng suy luận | Nhà cung cấp vận hành | Nhóm phát triển hoặc tổ chức vận hành |
| Bắt đầu sử dụng | Thường nhanh sau khi có tài khoản và credential | Cần cài runtime, tải model và chuẩn bị tài nguyên |
| Phần cứng | Không cần tự mua GPU cho dịch vụ hosted | Cần CPU/GPU, RAM/VRAM, lưu trữ và mạng phù hợp |
| Mở rộng | Dựa vào quota, giới hạn và năng lực dịch vụ | Tự mở rộng replica, GPU, hàng đợi và cân bằng tải |
| Chi phí | Thường theo mức sử dụng hoặc hợp đồng | Phần cứng, điện, lưu trữ, vận hành và khấu hao |
| Quyền kiểm soát dữ liệu | Phụ thuộc điều khoản, cấu hình và chính sách provider | Có thể giữ dữ liệu trong ranh giới hạ tầng riêng nếu triển khai đúng |
| Chất lượng và lựa chọn model | Truy cập các model hosted và phiên bản provider cung cấp | Chọn model có thể chạy được trong giới hạn tài nguyên |
| Độ trễ | Phụ thuộc mạng, vị trí dịch vụ và tải provider | Có thể thấp trong mạng nội bộ, nhưng phụ thuộc phần cứng và tải máy |
| Vận hành | Theo dõi quota, credential, lỗi và SLA của provider | Quản lý runtime, model artifact, GPU, bản vá, HA và capacity |
| Khả năng | Tùy model và API được cung cấp | Tùy model, runtime và phần cứng triển khai |

Không có lựa chọn tốt nhất cho mọi ứng dụng. Cloud giảm gánh nặng vận hành hạ tầng suy luận nhưng tạo phụ thuộc vào dịch vụ, chính sách và chi phí của provider. Local tăng quyền kiểm soát triển khai nhưng chuyển trách nhiệm capacity, cập nhật và tính sẵn sàng về đội ngũ vận hành.

## 3. Các tiêu chí cần đánh giá trước khi chọn

### 3.1. Yêu cầu nghiệp vụ và chất lượng đầu ra

Xác định tác vụ cụ thể trước khi so sánh tên model: hỏi đáp tiếng Việt, tóm tắt tài liệu, phân loại, trích xuất dữ liệu, sinh mã, xử lý hình ảnh hay hội thoại có gọi tool. Một model nhỏ chạy local có thể đủ tốt cho phân loại đơn giản, trong khi tác vụ nhiều bước hoặc yêu cầu suy luận phức tạp có thể cần model hosted mạnh hơn.

Chuẩn bị tập prompt và dữ liệu đại diện cho ứng dụng. Đánh giá kết quả bằng tiêu chí phù hợp như tính đúng, mức độ đầy đủ, tuân thủ schema, chất lượng tiếng Việt, khả năng trích dẫn và tỷ lệ cần con người kiểm tra. Không chọn model chỉ từ một vài câu hỏi trình diễn.

### 3.2. Khả năng kỹ thuật

Kiểm tra model và endpoint có hỗ trợ đúng các chức năng ứng dụng cần hay không:

- Streaming và thời gian nhận chunk đầu tiên.
- Tool/function calling và các loại tool được hỗ trợ.
- Structured output, JSON mode hoặc JSON Schema.
- Đầu vào đa phương thức như hình ảnh, âm thanh, PDF hoặc video.
- Kích thước context window và giới hạn token đầu ra.
- Embedding, reranking, moderation hoặc những model chuyên biệt khác.
- Metadata, finish reason, usage và khả năng quan sát.

Không suy luận khả năng của model chỉ từ tên provider. Một provider có thể cung cấp nhiều model với tập tính năng khác nhau; API tương thích cũng không bảo đảm hỗ trợ toàn bộ tính năng của API gốc.

### 3.3. Chi phí tổng thể

Với cloud, ước tính chi phí theo lượng request, token đầu vào/đầu ra, model được chọn, retry và các dịch vụ bổ sung. Prompt dài, lịch sử hội thoại lớn hoặc RAG đưa nhiều đoạn tài liệu vào ngữ cảnh đều làm tăng lượng token.

Với local, tính cả chi phí mua hoặc thuê GPU, RAM, máy chủ, điện năng, lưu trữ model, mạng, sao lưu, giám sát và thời gian vận hành. Máy chủ có thể phải duy trì tài nguyên kể cả lúc ít request. Model lớn hơn cũng có thể làm tăng thời gian tải, VRAM và chi phí mở rộng.

So sánh theo tổng chi phí cho một khối lượng công việc dự kiến, chẳng hạn chi phí trên một nghìn request đạt chất lượng chấp nhận được. Không chỉ so sánh giá token với giá mua GPU.

### 3.4. Dữ liệu, bảo mật và tuân thủ

Liệt kê loại dữ liệu mà prompt có thể chứa: thông tin cá nhân, dữ liệu khách hàng, bí mật kinh doanh, mã nguồn hoặc tài liệu nội bộ. Kiểm tra nơi xử lý dữ liệu, thời gian lưu trữ, việc dùng dữ liệu để cải thiện dịch vụ, vùng địa lý, cơ chế mã hóa, quyền truy cập và hợp đồng xử lý dữ liệu của provider.

Local có thể giúp giữ prompt trong hạ tầng của tổ chức, nhưng chỉ khi đường đi của dữ liệu, log, telemetry, backup và quyền quản trị đều được kiểm soát. Nếu local runtime gửi telemetry ra ngoài hoặc model artifact được lấy từ nguồn không đáng tin cậy, vẫn có rủi ro cần đánh giá. Không gửi dữ liệu nhạy cảm đến cloud chỉ vì API key đã được cấu hình.

### 3.5. Độ trễ, tính sẵn sàng và năng lực phục vụ

Đo ít nhất thời gian đến token đầu tiên, tổng thời gian hoàn tất, throughput và tỷ lệ lỗi ở tải dự kiến. Cloud có thể bị giới hạn tốc độ hoặc gián đoạn dịch vụ. Local có thể bị nghẽn GPU, thiếu VRAM, tranh chấp tài nguyên hoặc mất khả năng phục vụ khi máy chủ gặp sự cố.

Xác định timeout, giới hạn đồng thời, hàng đợi, circuit breaker, retry và phương án fallback. Retry phải có giới hạn để tránh tạo thêm chi phí cloud hoặc làm quá tải máy local.

## 4. Ví dụ cấu hình provider cloud với OpenAI

Với Spring AI 2.1.0, có thể thêm starter OpenAI và dùng BOM để quản lý phiên bản artifact.

Ví dụ dependency Maven:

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

Đặt `spring-ai.version` bằng phiên bản Spring AI tương thích với Spring Boot của dự án. Ví dụ cấu hình `application.yml`:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        model: ${OPENAI_CHAT_MODEL}
```

Thiết lập biến môi trường `OPENAI_API_KEY` và `OPENAI_CHAT_MODEL` ở môi trường chạy. Không đưa API key vào Git hoặc log. Tên model cần là model mà tài khoản và endpoint được chọn có quyền sử dụng.

Sau khi auto-configuration tạo `ChatModel`, ứng dụng có thể inject `ChatClient.Builder` và gọi model qua API chung:

```java
@Service
public class AssistantService {
    private final ChatClient chatClient;

    public AssistantService(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public String answer(String question) {
        return chatClient.prompt()
            .user(question)
            .call()
            .content();
    }
}
```

Ví dụ này không gắn mã nghiệp vụ với lớp implementation riêng của OpenAI. Cấu hình provider và model được đặt ở lớp tích hợp.

## 5. Ví dụ chạy model cục bộ bằng Ollama

Ollama cung cấp runtime để tải và chạy model trên máy hoặc máy chủ riêng. Quy trình cơ bản gồm cài Ollama, tải model, xác nhận server hoạt động rồi cấu hình Spring AI trỏ đến địa chỉ của Ollama.

Tải một model đã chọn:

```bash
ollama pull <model-name>
```

Tên model ở đây là ví dụ; hãy chọn model có kích thước phù hợp với RAM/VRAM và yêu cầu nghiệp vụ. Có thể kiểm tra model đã tải bằng lệnh `ollama list`.

Thêm starter Ollama:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-ollama</artifactId>
</dependency>
```

Cấu hình `application.yml`:

```yaml
spring:
  ai:
    ollama:
      base-url: ${OLLAMA_BASE_URL:http://localhost:11434}
      chat:
        model: ${OLLAMA_CHAT_MODEL}
        temperature: 0.2
```

Đặt `OLLAMA_CHAT_MODEL` bằng đúng tên model đã tải. Khi Ollama chạy trên máy chủ khác, thay `OLLAMA_BASE_URL` bằng địa chỉ mà ứng dụng có thể truy cập qua mạng. Không dùng `localhost` trong container ứng dụng nếu Ollama nằm ở một container hoặc máy chủ khác; khi đó `localhost` chỉ trỏ đến chính container ứng dụng.

Ứng dụng vẫn có thể sử dụng `ChatClient` như với provider cloud:

```java
@Service
public class LocalAssistantService {
    private final ChatClient chatClient;

    public LocalAssistantService(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public String answer(String question) {
        return chatClient.prompt()
            .system("Trả lời bằng tiếng Việt. Nếu thiếu dữ kiện, hãy nêu rõ.")
            .user(question)
            .call()
            .content();
    }
}
```

Nếu ứng dụng chỉ có một `ChatModel` đang được auto-configure, builder sẽ sử dụng model đó. Nếu có nhiều provider cùng classpath, hãy cấu hình provider được kích hoạt hoặc khai báo các model bean một cách tường minh theo cơ chế multi-model của phiên bản Spring AI đang dùng.

## 6. API tương thích OpenAI và máy chủ model riêng

Một số dịch vụ cloud, máy chủ nội bộ hoặc runtime local cung cấp API tương thích với OpenAI. Khi đó, ứng dụng có thể dùng OpenAI integration và thay base URL cùng model name để kết nối đến endpoint tương thích.

Ví dụ khái niệm:

```yaml
spring:
  ai:
    openai:
      base-url: ${MODEL_SERVER_BASE_URL}
      api-key: ${MODEL_SERVER_API_KEY:local-placeholder}
      chat:
        model: ${MODEL_SERVER_MODEL}
```

Tên thuộc tính và endpoint path cần kiểm tra theo OpenAI integration và server cụ thể. Một số server local không yêu cầu xác thực, nhưng có thể yêu cầu một giá trị API key không rỗng ở client. Không mặc định mọi endpoint tương thích đều xử lý giống hệt OpenAI: tool calling, structured output, usage metadata, streaming và tham số riêng có thể khác.

OpenAI-compatible là giao thức tương thích ở mức API. Nó không cho biết model nào đang chạy, dữ liệu có được giữ local hay không, chất lượng ra sao hoặc có hỗ trợ mọi tính năng của OpenAI không. Cần kiểm tra endpoint và chính sách vận hành của dịch vụ được kết nối.

## 7. Dùng nhiều provider hoặc kết hợp cloud và local

Một ứng dụng có thể dùng nhiều model cho những tác vụ khác nhau, ví dụ:

- Model local xử lý phân loại hoặc trích xuất đơn giản.
- Model cloud xử lý tác vụ cần chất lượng cao hoặc khả năng đa phương thức cụ thể.
- Model embedding riêng tạo vector cho tìm kiếm ngữ nghĩa.
- Model dự phòng xử lý khi provider chính gặp sự cố, nếu chính sách dữ liệu cho phép.

Sơ đồ khái quát:

```mermaid
flowchart TD
    A[Spring Boot application] --> B[Service định tuyến tác vụ]
    B -->|Tác vụ nội bộ / nhẹ| C[ChatModel local]
    B -->|Tác vụ cần năng lực cloud| D[ChatModel hosted]
    C --> E[Ollama / model server riêng]
    D --> F[Cloud provider API]
    E --> G[Chuẩn hóa và kiểm tra kết quả]
    F --> G
    G --> H[Domain response]
```

Khi có nhiều `ChatModel`, hãy đặt tên bean và dùng `@Qualifier` để inject đúng model. Có thể tạo `ChatClient` riêng từ từng model:

```java
@Configuration
public class ModelClientsConfiguration {

    @Bean
    ChatClient localChatClient(
            @Qualifier("localChatModel") ChatModel model) {
        return ChatClient.builder(model).build();
    }

    @Bean
    ChatClient hostedChatClient(
            @Qualifier("hostedChatModel") ChatModel model) {
        return ChatClient.builder(model).build();
    }
}
```

Đoạn mã giả định hai bean `ChatModel` đã được khai báo với các qualifier tương ứng. Không giả định việc thêm hai starter tự động tạo ra hai bean có tên `localChatModel` và `hostedChatModel`; cần cấu hình rõ auto-configuration hoặc tạo model bean riêng theo tài liệu multi-model của phiên bản đang dùng.

Định tuyến nên dựa trên chính sách rõ ràng: loại tác vụ, phân loại dữ liệu, yêu cầu chất lượng, ngân sách, độ trễ và trạng thái provider. Không gửi dữ liệu nhạy cảm sang cloud làm fallback nếu request ban đầu được định tuyến local theo chính sách dữ liệu.

## 8. Khả năng portable và giới hạn khi chuyển provider

Nếu mã nghiệp vụ chỉ sử dụng `ChatClient`, `ChatModel`, `Prompt` và `ChatResponse` theo cách chung, thay provider thường chủ yếu liên quan đến starter dependency và thuộc tính `spring.ai.<provider>.*`. Tuy nhiên, chuyển đổi không phải lúc nào cũng chỉ thay một dòng cấu hình.

Các điểm cần kiểm tra lại:

1. **Model id:** tên model và phiên bản model khác nhau giữa provider.
2. **Chat options:** temperature, top-p, token limit, stop sequence và các tham số riêng có thể không tương đương.
3. **Structured output:** một provider có thể hỗ trợ JSON Schema native trong khi provider khác dùng converter hoặc prompt hướng dẫn.
4. **Tool calling:** định dạng tool, cách trả kết quả và giới hạn vòng gọi có thể khác.
5. **Streaming:** kiểu chunk, metadata, finish reason và hành vi hủy có thể khác.
6. **Đa phương thức:** loại media, kích thước file và cách gửi dữ liệu phụ thuộc model.
7. **Lỗi và giới hạn tốc độ:** mã lỗi, quota, retry và timeout có thể khác nhau.
8. **Chất lượng đầu ra:** cùng prompt không bảo đảm cho ra câu trả lời tương đương.

Nên giữ các tùy chọn đặc thù trong lớp adapter hoặc cấu hình theo provider. Nếu domain phụ thuộc trực tiếp vào lớp options riêng, việc chuyển provider sẽ làm thay đổi nhiều mã hơn.

## 9. Quy trình đánh giá thực nghiệm

Để chọn cloud hoặc local có căn cứ, hãy xây dựng một phép thử đại diện cho tải và dữ liệu của ứng dụng:

1. Chọn một số model cloud và local phù hợp với yêu cầu nghiệp vụ.
2. Dùng cùng một tập prompt, dữ liệu và tiêu chí đánh giá.
3. Đo chất lượng, tỷ lệ hoàn thành, structured output hợp lệ và mức cần con người sửa.
4. Đo thời gian đến chunk đầu tiên, thời gian hoàn tất, throughput và tỷ lệ lỗi.
5. Ước tính tổng chi phí ở mức request dự kiến, bao gồm token hoặc hạ tầng local.
6. Kiểm tra các trường hợp dữ liệu nhạy cảm, prompt injection và giới hạn quyền.
7. Thử khi provider chậm, mất kết nối, hết quota hoặc model local quá tải.
8. Ghi nhận model id, phiên bản, tham số, prompt version và ngày đánh giá để có thể so sánh lại.

Với đầu ra không tất định, tránh chỉ so sánh một lần chạy. Chạy nhiều lần với cùng dữ liệu khi phù hợp, đánh giá theo rubric và lưu các trường hợp lỗi đại diện. Chỉ số trung bình cần đi kèm percentile và tỷ lệ lỗi để không che giấu những request có độ trễ rất cao.

## 10. Bảo mật và vận hành

Với cloud provider, lưu API key trong secret manager hoặc biến môi trường, giới hạn quyền của key, xoay vòng định kỳ và đặt ngân sách hoặc cảnh báo usage. Chỉ gửi dữ liệu cần thiết cho tác vụ; kiểm tra chính sách lưu trữ, vùng xử lý và điều khoản của nhà cung cấp.

Với local model, kiểm soát nguồn tải model, phiên bản artifact, quyền truy cập endpoint và cập nhật runtime. Nếu endpoint chỉ dùng trong mạng riêng, vẫn cần xác thực và phân quyền phù hợp; không để API model nội bộ mở công khai không có kiểm soát. Giám sát CPU, RAM, VRAM, thời gian tải model, số request đồng thời, hàng đợi và dung lượng lưu trữ.

Ở cả hai hướng, cần:

- Che dữ liệu nhạy cảm trong log và trace.
- Đặt timeout, giới hạn request và retry có kiểm soát.
- Xác thực đầu ra trước khi sử dụng hoặc thực hiện side effect.
- Kiểm soát quyền tool ở server, không để model tự quyết định quyền.
- Theo dõi model, provider, prompt version, token, latency và nhóm lỗi.
- Có phương án fallback rõ ràng, phù hợp với phân loại dữ liệu và yêu cầu nghiệp vụ.

## 11. Hướng dẫn chọn nhanh theo tình huống

| Tình huống | Hướng bắt đầu hợp lý | Điều cần xác minh |
| --- | --- | --- |
| Prototype cần có kết quả nhanh | Cloud provider | API key, ngân sách, model phù hợp và dữ liệu được phép gửi |
| Học tập hoặc phát triển offline | Ollama local | Phần cứng, model đã tải và chất lượng cho tác vụ |
| Dữ liệu phải ở trong hạ tầng tổ chức | Local hoặc private deployment | Ranh giới dữ liệu, log, telemetry, kiểm soát truy cập và năng lực vận hành |
| Lưu lượng thay đổi lớn, không muốn tự vận hành GPU | Cloud provider | Quota, SLA, giới hạn tốc độ, chi phí và vùng dữ liệu |
| Cần nhiều model cho nhiều tác vụ | Kết hợp nhiều `ChatModel` | Định tuyến, qualifier, chất lượng và chính sách dữ liệu |
| Muốn giảm phụ thuộc API provider | Dùng abstraction Spring AI và adapter riêng | Không phụ thuộc options hoặc tính năng đặc thù ngoài lớp tích hợp |

Không chọn local chỉ vì không cần API key, cũng không chọn cloud chỉ vì model lớn hơn. Quyết định nên dựa trên chất lượng đo được, dữ liệu được phép xử lý, chi phí tổng thể, độ trễ và khả năng vận hành của nhóm.

## 12. Tài liệu tham khảo

- [Spring AI — Choosing a Model Provider](https://docs.spring.io/spring-ai/reference/get-started/choose-provider.html): so sánh cách tiếp cận hosted và local, khả năng chuyển đổi và dùng nhiều model.
- [Spring AI — Model Providers](https://docs.spring.io/spring-ai/reference/integrations/models/index.html): danh sách integration và loại model được hỗ trợ.
- [Spring AI — Chat Model Comparison](https://docs.spring.io/spring-ai/reference/integrations/models/comparison.html): so sánh streaming, tool calling, structured output và đa phương thức theo integration.
- [Spring AI — OpenAI Chat](https://docs.spring.io/spring-ai/reference/api/chat/openai-chat.html): starter, API key và thuộc tính cấu hình OpenAI.
- [Spring AI — Ollama Chat](https://docs.spring.io/spring-ai/reference/api/chat/ollama-chat.html): cài đặt Ollama, tải model, starter và cấu hình local endpoint.
- [Spring AI — Getting Started](https://docs.spring.io/spring-ai/reference/getting-started.html): BOM và dependency management.

Ví dụ dependency và cấu hình trong bài theo cấu trúc Spring AI 2.1.0. Nếu dự án dùng dòng 1.x hoặc phiên bản khác, cần đối chiếu upgrade notes vì tên starter và thuộc tính cấu hình có thể thay đổi. Ma trận provider cũng thay đổi theo phiên bản và model; hãy kiểm tra tài liệu trước khi chốt lựa chọn production.
