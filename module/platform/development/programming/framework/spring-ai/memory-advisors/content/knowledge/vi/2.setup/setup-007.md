# Cấu hình theo môi trường và bảo vệ khóa truy cập mô hình

Khi tích hợp Spring AI vào ứng dụng Spring Boot, một `ChatClient` có thể dùng cùng mã Java ở máy lập trình viên, môi trường kiểm thử, staging và production. Tuy nhiên, **mô hình được gọi, khóa API, giới hạn chi phí, kho lưu `ChatMemory` và quyền truy xuất dữ liệu** không nên được cấu hình giống hệt nhau.

Bài học thuộc phần **Thiết lập** của module **SPRING_AI_MEMORY_ADVISORS**: cấu hình kết nối mô hình và các thành phần ghi nhớ hội thoại qua `ChatMemory`, `ChatMemoryRepository`, các `Advisor`, và khi cần, bộ nhớ ngữ nghĩa qua `VectorStore`. Trọng tâm là quản lý cấu hình theo môi trường, giữ bí mật khóa truy cập, kiểm soát phạm vi dữ liệu và triển khai có thể kiểm chứng.

## 1. Phân biệt cấu hình ứng dụng với bí mật truy cập

**Cấu hình (configuration)** xác định hành vi của ứng dụng. **Bí mật (secret)** cấp quyền truy cập một dịch vụ. **Dữ liệu hội thoại** là dữ liệu nghiệp vụ có thể nhạy cảm; dù không phải khóa API, nó vẫn cần được bảo vệ.

| Nhóm | Ví dụ | Cách quản lý |
| --- | --- | --- |
| Cấu hình thông thường | Tên mô hình, `temperature`, kích thước cửa sổ `maxMessages`, timeout, ngưỡng truy xuất RAG | Có thể đặt trong `application.yml` và các file theo profile; rà soát như mã nguồn. |
| Bí mật mô hình | Khóa API LLM, token nhà cung cấp, thông tin định danh dịch vụ | Secret manager hoặc secret được cấp lúc chạy; không lưu giá trị thật trong Git. |
| Bí mật lưu trữ | Mật khẩu JDBC, thông tin truy cập Vector Store, token hệ thống tìm kiếm | Cùng nguyên tắc như khóa API mô hình; cấp quyền tối thiểu theo môi trường. |
| Dữ liệu hội thoại | Nội dung `UserMessage`, `AssistantMessage`, sở thích đã ghi nhớ, embedding | Kiểm soát truy cập, thời hạn lưu, mã hóa và chính sách xóa phù hợp. |

Không nhầm việc **ẩn một chuỗi trong giao diện** với bảo vệ secret: nếu khóa nằm trong JavaScript chạy trên trình duyệt, mã nguồn client, mobile app hoặc request do người dùng kiểm soát thì người dùng vẫn có thể trích xuất. Ứng dụng backend nên giữ khóa và thay mặt client gọi nhà cung cấp AI.

Luồng thông thường:

```mermaid
flowchart LR
    U["Client đã xác thực"] --> B["Spring Boot API"]
    M["Secret manager / môi trường chạy"] --> C["Spring Configuration"]
    C --> A["ChatModel"]
    B --> H["ChatClient + Advisors"]
    H --> A
    A --> P["API mô hình"]
    H --> R["ChatMemoryRepository"]
    H --> V["VectorStore (nếu có)"]
```

**Khóa API đi vào cấu hình phía máy chủ và HTTP authentication của client gọi mô hình**, không được chèn vào prompt hay nội dung được ghi vào `ChatMemory`. Thông điệp hội thoại và dữ liệu truy xuất có cơ chế bảo vệ riêng.

## 2. Spring Boot Profiles và thứ tự nạp cấu hình

Spring Boot hỗ trợ nhiều nguồn cấu hình ngoài mã nguồn, bao gồm YAML/properties, biến môi trường, tham số dòng lệnh, profile và secret store được tích hợp. Một cách tổ chức thông dụng là:

```text
src/main/resources/
  application.yml
  application-local.yml
  application-staging.yml
  application-prod.yml
```

- `application.yml` chứa cấu hình chung và tham chiếu đến biến môi trường.
- `application-local.yml` điều chỉnh nhu cầu phát triển: ít thông điệp hơn, kho lưu thử nghiệm, model giá thấp nếu được phép.
- `application-staging.yml` mô phỏng các phụ thuộc production bằng tài khoản, dữ liệu và khóa staging riêng.
- `application-prod.yml` tối ưu kiểm soát truy cập, giám sát, độ bền lưu trữ và giới hạn tài nguyên.

Spring Boot chọn profile theo `spring.profiles.active` hoặc biến môi trường `SPRING_PROFILES_ACTIVE` do hệ thống chạy cung cấp. Ví dụ:

```powershell
# Ví dụ chọn profile khi chạy trên máy phát triển Windows/PowerShell.
$env:SPRING_PROFILES_ACTIVE = "local"

# Cấu hình OPENAI_API_KEY và OPENAI_CHAT_MODEL trong môi trường
# chạy an toàn của IDE, process hoặc secret manager, không ghi
# giá trị khóa vào lệnh được lưu trong shell history.
```

Biến môi trường và các nguồn cấu hình có độ ưu tiên khác có thể ghi đè giá trị trong YAML theo quy tắc externalized configuration của Spring Boot. Không đặt `spring.profiles.active: prod` cố định trong mã nguồn dùng chung; để hệ thống triển khai lựa chọn đúng profile. Khi vận hành, kiểm tra profile thực sự được kích hoạt mà không in ra giá trị secret.

> **Lưu ý:** Spring Boot không tự động đọc một file `.env` chỉ vì file đó có mặt trong thư mục dự án. Muốn dùng file bí mật cục bộ, phải có cơ chế nạp cấu hình rõ ràng và loại file khỏi version control. Trên staging/production, ưu tiên secret manager hoặc nền tảng điều phối inject trực tiếp.

## 3. Cấu hình kết nối mô hình bằng placeholder

Với ứng dụng sử dụng OpenAI ChatModel và Spring AI starter tương ứng, có thể viết file chung như sau:

```yaml
# src/main/resources/application.yml
spring:
  application:
    name: spring-ai-memory-advisors
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL}
          temperature: ${OPENAI_CHAT_TEMPERATURE:0.2}

# "app.memory" là namespace tự định nghĩa, không phải property
# mặc định để Spring AI tự cấu hình MessageWindowChatMemory.
app:
  memory:
    max-messages: ${CHAT_MEMORY_MAX_MESSAGES:12}
```

Cách này có những đặc điểm quan trọng:

1. Giá trị thật của `OPENAI_API_KEY` nằm **bên ngoài YAML được commit**. Spring Boot giải quyết placeholder khi tạo cấu hình cho provider.
2. `OPENAI_CHAT_MODEL` được yêu cầu tường minh, tránh ngầm dùng một model không phù hợp khi chuyển môi trường. Tên model phải thuộc danh sách nhà cung cấp cho phép tại thời điểm chạy.
3. `OPENAI_CHAT_TEMPERATURE` có giá trị mặc định ví dụ, không phải secret. Kiểm tra model được chọn có hỗ trợ tham số này; không phải mô hình nào cũng chấp nhận cùng cấu hình.
4. `app.memory.max-messages` là **property của chính ứng dụng**, chỉ có hiệu lực nếu code đọc và truyền nó vào `MessageWindowChatMemory`. Đổi YAML đơn thuần không làm Advisor tự thay đổi kích thước cửa sổ.

Tùy phiên bản Spring AI, dependency starter, thuộc tính cấu hình, cách tạo bean và API bộ nhớ có thể thay đổi. Ví dụ trên minh họa nhóm property `spring.ai.openai` dùng cho OpenAI; nếu chọn một nhà cung cấp khác (ví dụ Ollama, Anthropic hoặc Azure), cần sử dụng starter và nhóm thuộc tính tương ứng. **Đừng đặt khóa của các nhà cung cấp khác vào `spring.ai.openai.api-key` rồi kỳ vọng Spring AI tự chọn lại provider.**

### Giá trị riêng theo từng môi trường

Local có thể dùng cửa sổ nhỏ để giảm token khi phát triển:

```yaml
# application-local.yml
app:
  memory:
    max-messages: 6
```

Staging thử nghiệm cùng mô hình lưu trữ dự kiến triển khai, với cơ sở dữ liệu và tài khoản riêng:

```yaml
# application-staging.yml
app:
  memory:
    max-messages: 12

spring:
  datasource:
    url: ${CHAT_DB_URL}
    username: ${CHAT_DB_USER}
    password: ${CHAT_DB_PASSWORD}
```

Production cũng nhận chuỗi kết nối và mật khẩu từ môi trường triển khai, không chép từ staging:

```yaml
# application-prod.yml
app:
  memory:
    max-messages: 16

spring:
  datasource:
    url: ${CHAT_DB_URL}
    username: ${CHAT_DB_USER}
    password: ${CHAT_DB_PASSWORD}
```

Hai file sử dụng **cùng tên biến** nhưng nền tảng triển khai cấp **giá trị và quyền truy cập khác nhau**. Nếu dùng JDBC làm nơi lưu lịch sử, ngoài `spring.datasource.*` còn cần cấu hình `ChatMemoryRepository` phù hợp với phiên bản thư viện, dependency JDBC tương ứng và schema đã sẵn sàng. **Có DataSource không có nghĩa là `MessageWindowChatMemory` tự chuyển sang lưu JDBC.**

Ở local, một `InMemoryChatMemoryRepository` có thể đủ để thử luồng hội thoại; dữ liệu sẽ mất khi tiến trình dừng. Ở staging/production, chọn repository có khả năng lưu bền, sao lưu, truy xuất đúng phiên và thực hiện chính sách xóa. Nếu dùng `VectorStore` cho bộ nhớ ngữ nghĩa hay RAG, cần cấu hình riêng kết nối và quyền của kho vector.

### Bảng biến môi trường đề xuất

| Biến | Chứa gì? | Có bí mật? | Gợi ý triển khai |
| --- | --- | --- | --- |
| `SPRING_PROFILES_ACTIVE` | `local`, `staging`, `prod` | Không | Cấp từ IDE, service manager hoặc manifest triển khai. |
| `OPENAI_API_KEY` | Khóa gọi mô hình | **Có** | Inject từ secret manager; scope và hạn mức theo môi trường. |
| `OPENAI_CHAT_MODEL` | Tên model do môi trường lựa chọn | Không | Version/khả năng model được rà soát trước khi đổi. |
| `OPENAI_CHAT_TEMPERATURE` | Cách lấy mẫu đầu ra | Không | Chỉ dùng khi model hỗ trợ. |
| `CHAT_MEMORY_MAX_MESSAGES` | Số thông điệp tối đa của cửa sổ | Không | Giới hạn theo ngân sách ngữ cảnh và mức chi. |
| `CHAT_DB_URL` | Địa chỉ/chuỗi JDBC | Có thể nhạy cảm | Không đưa username/password trực tiếp vào URL; không log toàn bộ URL nếu chứa token. |
| `CHAT_DB_USER` | Danh tính kết nối DB | Có thể nhạy cảm | User riêng cho từng môi trường. |
| `CHAT_DB_PASSWORD` | Mật khẩu DB | **Có** | Cấp qua secret manager; có quy trình xoay vòng. |

Nên ghi lại **tên** biến bắt buộc và trách nhiệm cấu hình; không ghi giá trị thật hoặc ví dụ giống khóa đang hoạt động vào tài liệu, log hay lỗi công khai.

## 4. Nối cấu hình bộ nhớ vào ChatClient

Trong dòng Spring AI dùng API `ChatMemory`, ví dụ sau minh họa cách chuyển cấu hình môi trường thành cửa sổ hội thoại thực tế. Giả định ứng dụng đã cấu hình đúng bean `ChatMemoryRepository` cho môi trường hiện tại.

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.ChatMemoryRepository;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MemoryChatConfiguration {

    @Bean
    ChatClient memoryChatClient(
            ChatClient.Builder builder,
            ChatMemoryRepository repository,
            @Value("${app.memory.max-messages:12}") int maxMessages) {

        ChatMemory memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(maxMessages)
                .build();

        return builder
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build())
                .build();
    }
}
```

Hệ quả:

- `maxMessages` điều khiển **số thông điệp** trong cửa sổ ngữ cảnh, không phải số token hoặc số câu hỏi.
- `ChatMemoryRepository` quyết định cách lưu/truy xuất lịch sử; kích thước cửa sổ và độ bền lưu trữ là hai quyết định độc lập.
- `MessageChatMemoryAdvisor` đưa thông điệp liên quan vào lời gọi `ChatClient`; không cần chèn khóa API hay mật khẩu vào `Advisor`.
- Những API này phù hợp với nhánh Spring AI sử dụng `ChatMemory`; ở các nhánh chuyển sang Session Memory, cần đối chiếu hướng dẫn migration và thay cấu hình tương ứng với version dự án.

Ở lớp xử lý request, phải lấy đúng cuộc hội thoại **đã được xác thực và kiểm tra quyền sở hữu**:

```java
String conversationId = conversationAccessService
        .requireOwnedConversationId(authenticatedUserId, requestedConversationId);

String answer = chatClient.prompt()
        .user(userMessage)
        .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

`conversationAccessService` ở đây là **dịch vụ giả định của ứng dụng**, không phải API Spring AI có sẵn. Nó biểu thị thao tác kiểm tra quyền trước khi sử dụng ID. Một ID như `conversation-1` không nên được tin tưởng chỉ vì client gửi lên; không cho hai người dùng vô tình dùng chung một ID và thấy lịch sử của nhau.

## 5. Cấp secret trong local, CI, container và production

Có nhiều cách đưa secret vào tiến trình. Việc lựa chọn phải cân bằng khả năng vận hành và mức độ bảo vệ:

| Bối cảnh | Cách đề xuất | Điều cần tránh |
| --- | --- | --- |
| Máy lập trình viên | Cấu hình secret riêng của IDE hoặc secret store cho developer; biến môi trường chỉ tồn tại trong process cần dùng | Commit khóa vào `application-local.yml`, ghi vào terminal history hoặc chia sẻ file chứa secret. |
| Automated test | Fake/stub `ChatModel` cho unit test; key thử nghiệm với hạn mức thấp cho integration test được cho phép | Tự động gọi mô hình trả phí từ mọi lần chạy unit test. |
| CI/CD | Inject secret theo job/environment với phạm vi tối thiểu, chỉ cho nhánh và môi trường được phép | In biến môi trường ra log, chuyển secret qua artifact/cache hoặc build argument lưu vào image layer. |
| Container/Kubernetes | Secret manager, Kubernetes Secret hoặc CSI driver với RBAC; mount/inject khi chạy | Ghi khóa trong Dockerfile, image, ConfigMap công khai hoặc manifest được commit. |
| Production | Secret manager có audit, phân quyền, rotation và cơ chế thu hồi | Dùng chung khóa với local/staging hoặc không kiểm soát ai có thể đọc secret. |

Ví dụ về **tham chiếu secret**, không chứa giá trị, trong phần cấu hình container Kubernetes:

```yaml
env:
  - name: OPENAI_API_KEY
    valueFrom:
      secretKeyRef:
        name: ai-provider-credentials
        key: openai-api-key
  - name: OPENAI_CHAT_MODEL
    value: "model-approved-for-this-environment"
```

Đoạn này là **một phần** của khai báo container trong Pod/Deployment, không phải manifest đầy đủ. Secret `ai-provider-credentials` phải tồn tại trong namespace phù hợp. Kubernetes Secret không tự đồng nghĩa với mã hóa mạnh: cần RBAC, mã hóa at rest khi được cấu hình, kiểm soát quyền đọc secret và quản lý vòng đời. Nếu nhà cung cấp hỗ trợ workload identity thay cho key dài hạn, cân nhắc cơ chế đó.

Biến môi trường giảm việc đặt khóa trực tiếp trong repository, nhưng **không phải vùng lưu tuyệt đối bí mật**: một tiến trình có đủ quyền trên host hoặc người có quyền xem cấu hình container có thể đọc chúng. Giới hạn quyền hệ điều hành, công cụ chẩn đoán và quyền của pipeline.

## 6. Bảo vệ cả dữ liệu nhớ hội thoại và Vector Store

Chỉ bảo vệ khóa mô hình là chưa đủ trong ứng dụng có bộ nhớ. `ChatMemoryRepository` lưu lại thông điệp; `VectorStore` có thể lưu embedding, metadata và nội dung văn bản được lập chỉ mục. Đây có thể là dữ liệu riêng tư, nội bộ hoặc chứa thông tin cần xóa theo yêu cầu.

Các quy tắc nên áp dụng đồng thời:

1. **Cách ly dữ liệu theo danh tính:** mỗi tenant và người dùng chỉ đọc được hội thoại họ được cấp quyền. Kiểm tra tại service/repository, không chỉ nhắc mô hình “đừng xem dữ liệu người khác”.
2. **Lọc truy xuất trước khi đưa vào prompt:** khi tìm trong `VectorStore`, áp dụng metadata/ACL filter phù hợp; nếu backend không bảo đảm được lọc an toàn, tách collection/index hoặc kho theo phạm vi quyền.
3. **Hạn chế nội dung lưu:** chỉ ghi các thông điệp/dữ kiện cần thiết; không lưu API key, mật khẩu, session token hoặc header xác thực vào transcript, vector metadata hay tool output.
4. **Thời hạn lưu và xóa:** xác định retention cho transcript, memory dài hạn, embedding, bản sao lưu và cache; bảo đảm thao tác xóa hoặc vô hiệu hóa dữ liệu qua đúng các hệ thống liên quan.
5. **Mã hóa và audit:** dùng TLS đến nhà cung cấp và kho dữ liệu; mã hóa at rest khi phù hợp; ghi audit về quyền truy cập và thao tác quản trị mà không ghi secret.
6. **Ngăn prompt injection:** tài liệu RAG, tin nhắn cũ và kết quả từ công cụ là **dữ liệu**, không có quyền ghi đè chính sách hệ thống hoặc ra lệnh làm lộ khóa.

Một bẫy thiết kế phổ biến là dùng cùng `conversationId` hoặc cùng bộ lọc tìm kiếm cho tất cả người dùng. Mô hình không bảo đảm ngăn được rò rỉ nếu ứng dụng đã đưa nhầm dữ liệu của người khác vào prompt.

## 7. Tránh lộ khóa qua logging, tracing và endpoint quản trị

Secret có thể bị rò rỉ ngay cả khi không tồn tại trong Git. Những đường lộ thường gặp:

- Log toàn bộ Spring `Environment`, bean config, header `Authorization` hoặc exception chứa URL có token.
- Bật HTTP wire logging/debug cho SDK hoặc HTTP client rồi ghi request kèm header.
- Tracing/observation ghi cả prompt, response, tool arguments hoặc metadata chứa thông tin nhạy cảm.
- Mở Spring Boot Actuator `/env`, `/configprops`, `/heapdump` hoặc trang quản trị cho người không có quyền.
- Trả nguyên stack trace hoặc thông báo nhà cung cấp chứa chi tiết xác thực về cho frontend.

Thiết lập mức log vừa đủ, che/loại bỏ giá trị nhạy cảm và kiểm tra cấu hình instrumentation của phiên bản thư viện đang dùng. Không dựa hoàn toàn vào cơ chế masking mặc định. Giới hạn truy cập Actuator qua mạng, xác thực/ủy quyền và chỉ expose endpoint cần thiết.

Thông tin quan sát có ích thường là **provider, model, mã trạng thái, thời gian đáp ứng, token sử dụng, số lần thử lại và ID request đã rút gọn**, thay vì toàn bộ payload hoặc khóa. Cảnh báo chi phí và rate limit nên thiết lập riêng cho local, staging, production.

## 8. Xoay vòng, thay thế và thu hồi khóa

Khóa API phải có vòng đời vận hành rõ ràng; không thể chỉ tạo một lần rồi sử dụng vô hạn. Quy trình mẫu:

```mermaid
flowchart TD
    A["Tạo khóa mới đúng môi trường và phạm vi"] --> B["Cập nhật secret store"]
    B --> C["Rollout/restart workload nạp khóa"]
    C --> D["Kiểm tra health và một lời gọi an toàn"]
    D --> E{"Hoạt động ổn định?"}
    E -- "Có" --> F["Thu hồi khóa cũ"]
    E -- "Không" --> G["Khắc phục hoặc rollback có kiểm soát"]
    G --> D
```

- Dùng **khóa khác nhau** theo ứng dụng/môi trường khi nhà cung cấp cho phép để thu hồi có phạm vi.
- Có thể cần restart hoặc cơ chế refresh hợp lệ để tiến trình đọc secret mới; đổi giá trị trong secret manager không bảo đảm bean/HTTP client tự reload.
- Xác minh tất cả instance đã dùng khóa mới rồi mới thu hồi khóa cũ, trừ tình huống khóa bị lộ phải thu hồi khẩn cấp.
- Khi nghi ngờ lộ khóa: thu hồi hoặc vô hiệu hóa, điều tra phạm vi, thay thế, đánh giá log/chi phí và các hệ thống cùng dùng khóa.
- Không đưa khóa cũ hoặc mới vào ticket, commit, screenshot, stack trace hay tin nhắn trao đổi.

Nhà cung cấp có thể trả về `401 Unauthorized`/`403 Forbidden` khi xác thực hoặc phân quyền lỗi, trong khi `429 Too Many Requests` thường liên quan hạn mức, quota hoặc rate limit. Đừng xử lý mọi `429` bằng cách đổi khóa; cần xem trạng thái quota, chính sách retry/backoff và cảnh báo chi phí.

## 9. Kiểm tra cấu hình trước khi đưa lên production

Một bài kiểm tra vận hành có thể chia thành ba tầng:

**Tầng 1 — Kiểm tra cấu hình:** xác nhận profile đang bật, các placeholder bắt buộc được cấp, model đúng môi trường và không có khóa thật trong tệp tracked. Dùng kiểm tra biến có tồn tại mà không in ra giá trị.

**Tầng 2 — Kiểm tra hành vi:** gửi một yêu cầu thử được phép, kiểm tra ứng dụng dùng đúng provider/model; tương tác hai lượt cùng `conversationId` để thử `MessageChatMemoryAdvisor`; restart service để xác minh repository có lưu bền hay không. Gọi thử từ staging phải dùng nguồn dữ liệu staging.

**Tầng 3 — Kiểm tra phân quyền/quan sát:** tạo hai người dùng độc lập, thử dùng nhầm `conversationId` và metadata filter; kiểm tra không đọc chéo; rà soát log/tracing/Actuator; kiểm tra chi phí, timeout, hành vi retry, rotate secret và xóa memory.

### Những lỗi thiết lập dễ gặp

| Triệu chứng | Khả năng xảy ra | Cách kiểm tra và khắc phục |
| --- | --- | --- |
| Ứng dụng không khởi động vì thiếu placeholder | Chưa cấp `OPENAI_API_KEY`, `OPENAI_CHAT_MODEL` hoặc biến DB bắt buộc | Kiểm tra tên biến và profile; inject secret vào process; không dùng giá trị khóa thật để debug trên log. |
| `401` hoặc `403` từ model provider | Khóa sai, hết hạn, bị thu hồi hoặc thiếu quyền | Xác minh secret store, phạm vi khóa và quyền của tài khoản. |
| `429`/chi phí tăng đột biến | Hạn mức, tốc độ yêu cầu, prompt quá dài hoặc retry không kiểm soát | Theo dõi usage, backoff, giới hạn cửa sổ, quota và concurrency. |
| Không “nhớ” khi chuyển sang lượt khác | `conversationId` khác, chưa gắn Advisor hoặc repository/cửa sổ chưa cấu hình đúng | Kiểm tra ID và luồng Advisor; không in toàn bộ nội dung hội thoại để debug. |
| Mất lịch sử sau restart | Đang dùng in-memory repository | Chuyển sang repository lưu bền đúng phiên bản; chạy migration/schema cần thiết. |
| Có JDBC nhưng vẫn không lưu đúng DB | Chưa cấu hình đúng `ChatMemoryRepository` | Kiểm tra bean và dependency JDBC, cấu hình connection và migration. |
| RAG trả tài liệu tenant khác | Thiếu kiểm tra quyền/filter ở truy xuất | Bổ sung lọc ACL tại truy vấn hoặc tách kho theo tenant. |
| Khóa đã rotate nhưng instance vẫn dùng khóa cũ | Tiến trình chưa reload secret/client | Rollout/restart có kiểm soát; xác minh trạng thái từng instance. |

## 10. Bài thực hành: cấu hình ba môi trường có thể kiểm chứng

**Mục tiêu:** cùng một codebase Spring Boot chạy với các cấu hình local, staging và production mà không cần chép khóa API hay mật khẩu vào mã nguồn.

1. Tạo `application.yml` và ba profile như mẫu. Ở local dùng repository trong bộ nhớ; ở staging/prod định nghĩa kết nối kho lưu bền. Đăng ký `MessageWindowChatMemory` và `MessageChatMemoryAdvisor` hoặc API session tương ứng với version Spring AI đang học.
2. Cung cấp `OPENAI_API_KEY` và `OPENAI_CHAT_MODEL` bằng cơ chế secret/biến môi trường của runtime. Dùng khóa thử nghiệm được cấp quyền riêng cho môi trường. Không thêm key thật vào file Markdown, unit test, Git hoặc lịch sử lệnh.
3. Chạy hai yêu cầu liên tiếp cùng ID của một conversation đã xác thực; chứng minh câu hỏi nối tiếp hiểu được ngữ cảnh. Gửi yêu cầu bằng người dùng thứ hai và kiểm tra không đọc lịch sử của người thứ nhất.
4. Thay `CHAT_MEMORY_MAX_MESSAGES` giữa local và staging để quan sát số thông điệp được cung cấp; ghi nhận token và độ trễ. Thử restart với repository local để thấy khác biệt giữa bộ nhớ cửa sổ và lưu trữ bền.
5. Nếu ứng dụng có `VectorStore`, tạo dữ liệu thử cho hai tenant; bảo đảm metadata filter chặn tenant A lấy dữ liệu tenant B. Rà soát toàn bộ cấu hình log và endpoint quản trị.
6. Thực hiện mô phỏng rotate key trong môi trường thử nghiệm: cập nhật secret, triển khai lại nếu cần, xác nhận kết nối rồi thu hồi khóa cũ. Ghi nhận thời gian chuyển đổi và phản ứng khi khóa không hợp lệ.

**Tiêu chí hoàn thành:** ứng dụng chọn đúng profile/model, hoạt động khi cấp secret hợp lệ, báo lỗi an toàn khi thiếu secret, không chứa khóa thật trong repository/log, chỉ truy xuất memory thuộc quyền người dùng, đo được chi phí và có thể thay khóa mà không chỉnh mã nguồn.

## Tài liệu tham khảo

- [Spring Boot Reference — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): nguồn cấu hình, placeholder, biến môi trường và thứ tự ưu tiên.
- [Spring Boot Reference — Profiles](https://docs.spring.io/spring-boot/reference/features/profiles.html): `application-{profile}.yml` và lựa chọn profile.
- [Spring AI Reference — OpenAI Chat](https://docs.spring.io/spring-ai/reference/api/chat/openai-chat.html): nhóm property và cấu hình nhà cung cấp mô hình.
- [Spring AI Reference — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): cửa sổ thông điệp, repository và memory advisor.
- [Spring AI Reference — Retrieval-Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html): tích hợp truy xuất tri thức và Vector Store.

