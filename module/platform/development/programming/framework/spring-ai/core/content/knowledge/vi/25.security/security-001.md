# Quản lý bí mật và nguyên tắc cấp quyền tối thiểu

Ứng dụng Spring AI thường cần credential để gọi model hoặc dịch vụ AI bên ngoài, chẳng hạn API key, access token, service account hoặc thông tin xác thực cho endpoint riêng. Những giá trị này là bí mật vận hành: nếu bị lộ, người khác có thể sử dụng quota, phát sinh chi phí, truy cập dữ liệu hoặc gọi dịch vụ dưới danh nghĩa ứng dụng. Vì vậy, credential phải được lưu, cấp phát, xoay vòng và thu hồi theo một quy trình có kiểm soát.

Nguyên tắc cấp quyền tối thiểu (least privilege) yêu cầu mỗi thành phần chỉ có quyền cần thiết cho nhiệm vụ của nó. Service chỉ cần gọi một model không nên có quyền quản trị toàn bộ project/provider; worker xử lý một tenant không nên đọc dữ liệu tenant khác; model không được quyền tự chọn endpoint hoặc credential. Spring AI giúp kết nối ứng dụng với model, nhưng việc bảo vệ secret, định danh service và phân quyền vẫn thuộc trách nhiệm của hệ thống Spring Boot cùng nền tảng triển khai.

## 1. Xác định đâu là bí mật cần bảo vệ

Trong ứng dụng tích hợp AI, các dữ liệu sau thường phải được xem là secret:

- API key của provider AI.
- OAuth client secret, refresh token hoặc access token dài hạn.
- Private key, certificate hoặc credential dùng để xác thực với endpoint riêng.
- Credential của database, message broker, object storage và secret manager.
- Webhook signing secret và khóa dùng để xác minh callback.
- Encryption key và khóa ký nội bộ.

Không phải mọi cấu hình đều là secret. Model ID, tên region, timeout hoặc giới hạn token thường có thể là cấu hình thông thường, nhưng vẫn cần kiểm soát nếu chúng tiết lộ kiến trúc nội bộ. Tách cấu hình công khai khỏi secret giúp việc quản lý, review và luân chuyển credential rõ ràng hơn.

| Loại | Ví dụ | Cách quản lý |
|---|---|---|
| Cấu hình thông thường | Model ID, timeout, max output tokens | application config, profile hoặc config service |
| Secret | API key, client secret, private key | Secret manager, vault hoặc cơ chế secret của nền tảng |
| Dữ liệu nhạy cảm | Prompt chứa thông tin khách hàng, tài liệu nội bộ | Data access policy, encryption, retention và redaction |
| Metadata vận hành | Provider request ID, model version, latency | Log/trace/metric có kiểm soát |

Một giá trị không trở thành an toàn chỉ vì nó được đặt trong file cấu hình thay vì source code. Nếu file chứa credential có thể được commit, gửi qua chat, đưa vào artifact hoặc hiển thị trong log, nó vẫn có nguy cơ bị lộ.

## 2. Không hardcode API key trong source code

Không đặt API key trực tiếp trong Java:

```java
// Không làm như sau:
String apiKey = "sk-live-real-secret-value";
```

Không commit credential vào:

- Java source, test fixture hoặc script build.
- application.yml/application.properties chứa giá trị thật.
- Dockerfile, image layer hoặc file cấu hình được đóng gói vào JAR.
- Git history, pull request, issue, tài liệu hoặc ảnh chụp màn hình.
- Frontend JavaScript, mobile app hoặc request gửi từ trình duyệt.

Credential phía server phải được giữ ở backend. Nếu đưa API key vào frontend, người dùng có thể xem key qua DevTools, source map, network request hoặc gói ứng dụng. Hãy để backend xác thực người dùng, áp dụng quota và gọi provider bằng credential của service.

Nếu phát hiện secret đã được commit, xóa dòng đó trong commit mới là chưa đủ vì giá trị có thể còn trong Git history, fork, cache hoặc artifact. Hãy thu hồi/rotate credential trước, sau đó xử lý lịch sử và nơi đã phát tán theo quy trình incident của tổ chức.

## 3. Đưa secret vào Spring Boot qua cấu hình ngoài ứng dụng

Spring Boot hỗ trợ externalized configuration. Một cách đơn giản là tham chiếu biến môi trường thay vì ghi giá trị secret vào file cấu hình:

```yaml
spring:
  ai:
    openai:
      api-key: ${SPRING_AI_OPENAI_API_KEY}
```

Ví dụ này minh họa property của OpenAI starter. Prefix và tên property cần khớp provider starter/version mà dự án sử dụng. Với provider khác, dùng property tương ứng trong tài liệu của integration đó.

Trên môi trường Linux, biến có thể được cấp bởi process manager hoặc runtime:

```bash
export SPRING_AI_OPENAI_API_KEY="<secret được cấp từ môi trường>"
java -jar app.jar
```

Trên PowerShell:

```powershell
$env:SPRING_AI_OPENAI_API_KEY = "<secret được cấp từ môi trường>"
java -jar app.jar
```

Các lệnh trên chỉ minh họa cách tham chiếu biến môi trường; không ghi secret thật vào shell history, tài liệu hoặc script dùng chung. Trong production, nên để orchestrator/secret manager cấp giá trị lúc runtime thay vì nhân viên tự nhập thủ công.

Không nên commit file .env có giá trị thật. Nếu cần file mẫu, chỉ ghi tên biến và placeholder không phải credential có thể sử dụng.

## 4. Dùng Secret Manager hoặc Vault trong production

Với production, ưu tiên nền tảng quản lý secret chuyên dụng như cloud secret manager, HashiCorp Vault, secret store tích hợp Kubernetes hoặc hệ thống tương đương đã được tổ chức phê duyệt.

Một secret manager thường cung cấp:

- Mã hóa khi lưu và khi truyền.
- Access policy theo service identity hoặc workload identity.
- Audit log cho thao tác đọc, cập nhật và xóa secret.
- Versioning và rotation.
- Khả năng cấp secret ngắn hạn hoặc dynamic credential ở hệ thống hỗ trợ.
- Phân tách môi trường và quyền giữa các ứng dụng.

Luồng tổng quát:

1. Service khởi chạy bằng workload identity hoặc service account.
2. Runtime xác thực identity với secret manager.
3. Secret manager kiểm tra policy và chỉ trả secret mà service được phép đọc.
4. Ứng dụng nạp secret vào cấu hình client/provider.
5. Secret không được trả về API công khai hoặc ghi vào log.

Không cấp quyền đọc toàn bộ secret store cho mọi service. Tạo path, namespace hoặc policy riêng cho ứng dụng và môi trường. Nếu một service chỉ cần một API key, quyền của nó không nên bao gồm database password hoặc signing key của hệ thống khác.

## 5. Kubernetes Secret, ConfigMap và giới hạn của biến môi trường

Trong Kubernetes, ConfigMap phù hợp với cấu hình không nhạy cảm; Kubernetes Secret dành cho dữ liệu nhạy cảm hơn nhưng không tự động giải quyết mọi yêu cầu bảo mật. Cần cấu hình encryption at rest cho datastore của cluster, RBAC phù hợp, giới hạn quyền đọc Secret và bảo vệ quyền truy cập control plane.

Các lựa chọn triển khai thường gặp:

- Mount secret qua volume được quản lý.
- Inject secret vào environment của container.
- Dùng CSI driver hoặc External Secrets Operator để đồng bộ từ secret manager bên ngoài.
- Dùng workload identity để service truy cập trực tiếp secret manager khi nền tảng hỗ trợ.

Biến môi trường thuận tiện nhưng có thể bị lộ qua process inspection, crash dump, diagnostic endpoint hoặc công cụ vận hành có quyền quá rộng. File được mount cũng cần permission, ownership và lifecycle phù hợp. Chọn cách truyền secret theo threat model và nền tảng triển khai.

Không đưa secret vào ConfigMap, image build argument hoặc Docker image layer. Không dump manifest hoặc command output chứa dữ liệu nhạy cảm vào log hỗ trợ nếu output có thể hiển thị secret.

## 6. Phân tách credential theo môi trường

Development, test, staging và production cần credential riêng. Không dùng API key production trên máy cá nhân hoặc trong CI test thông thường.

| Môi trường | Credential | Quyền đề xuất |
|---|---|---|
| Local development | Key sandbox/dev hoặc mock provider | Quota thấp, dữ liệu giả lập |
| Automated test | Fake credential hoặc mock server | Không cần quyền gọi production |
| Staging | Credential staging riêng | Model/deployment và dữ liệu đã được phê duyệt |
| Production | Secret do runtime cấp | Chỉ quyền gọi model/deployment cần thiết |

Spring Profiles có thể tách cấu hình model, endpoint và feature flag, nhưng profile không phải kho secret. Dù dùng profile nào, giá trị credential vẫn phải đến từ nguồn secret được kiểm soát.

Không copy file cấu hình production về máy local nếu trong đó có secret hoặc thông tin nhạy cảm. Dùng template và dữ liệu đã ẩn danh.

## 7. Cấp quyền tối thiểu cho provider identity

Credential dùng để gọi AI nên thuộc về service identity hoặc workload identity, không nên dùng tài khoản cá nhân của nhân viên làm credential lâu dài cho ứng dụng.

Khi provider hỗ trợ IAM, project, deployment hoặc scope, hãy giới hạn:

- Chỉ các model/deployment mà ứng dụng cần.
- Chỉ các API operation cần thiết, ví dụ inference thay vì quyền quản trị.
- Chỉ project, subscription, resource group hoặc region được phê duyệt.
- Quota và ngân sách theo ứng dụng hoặc môi trường.
- Quyền quản lý key tách khỏi quyền sử dụng key.

Một số provider chỉ cung cấp API key có phạm vi quyền tương đối rộng. Trong trường hợp đó, giảm rủi ro bằng cách tạo key riêng cho từng service/môi trường, giới hạn quota nếu có, kiểm soát egress, lưu audit metadata và rotate nhanh khi nghi ngờ bị lộ.

Không chia sẻ cùng một key cho nhiều ứng dụng không liên quan. Khi một key bị lộ, việc dùng key riêng giúp khoanh vùng ảnh hưởng và thu hồi mà không làm gián đoạn toàn bộ hệ thống.

## 8. Tách quyền giữa các thành phần trong ứng dụng

Không phải mọi thành phần Spring Boot đều cần biết secret của provider. Có thể tổ chức ranh giới như sau:

| Thành phần | Quyền nên có |
|---|---|
| Controller/API | Xác thực người dùng, kiểm tra request; không trả hoặc đọc raw provider key |
| AI application service | Gọi abstraction ChatClient/ChatModel đã cấu hình |
| Provider client/configuration | Nhận credential cần thiết từ secret source |
| Background worker | Chỉ xử lý loại job và tenant được phân công |
| Tool handler | Chỉ thực hiện thao tác nghiệp vụ nằm trong allowlist |
| Operations/admin | Quản lý rotation hoặc cấu hình theo quyền được cấp |

Có thể dùng constructor injection để truyền ChatClient hoặc service đã cấu hình, thay vì truyền API key qua nhiều lớp. Không tạo getter trả credential cho controller, DTO hoặc logging utility.

Nếu có nhiều provider/model, tách credential và client theo provider/deployment. Router chọn một client đã được cấu hình, không nhận key hoặc endpoint từ nội dung prompt.

## 9. Ví dụ cấu hình provider mà không để lộ secret

File application.yml chỉ chứa placeholder:

```yaml
spring:
  ai:
    openai:
      api-key: ${SPRING_AI_OPENAI_API_KEY}
      chat:
        options:
          model: gpt-4.1-mini
```

Model ID trong ví dụ là giá trị cấu hình minh họa, không phải secret. Chỉ định model bằng allowlist hoặc cấu hình deployment đã được phê duyệt. Property cụ thể có thể thay đổi theo phiên bản starter.

Ứng dụng chỉ inject abstraction:

```java
@Service
class SupportAnswerService {
    private final ChatClient chatClient;

    SupportAnswerService(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    String answer(String question) {
        return chatClient.prompt()
                .user(question)
                .call()
                .content();
    }
}
```

Service không cần đọc API key. Việc khởi tạo provider client và gắn credential được thực hiện bởi auto-configuration hoặc cấu hình riêng. Trong ứng dụng có nhiều ChatClient, inject đúng bean bằng Qualifier và không để request người dùng quyết định bean tùy ý.

## 10. Không để secret đi vào prompt, response hoặc log

API key và credential không phải context cho model. Không đưa chúng vào:

- System prompt, user prompt hoặc conversation memory.
- Tool arguments, function schema hoặc retrieved document.
- Structured output, error response hoặc metadata gửi về client.
- Log, tracing span, metric label hoặc audit record không cần thiết.
- URL query string hoặc header do ứng dụng tự ghi lại.

Nếu người dùng vô tình gửi credential trong nội dung, cân nhắc phát hiện/che trước khi lưu history hoặc gửi sang provider tiếp theo. Không dựa vào prompt để yêu cầu model giữ bí mật một giá trị mà backend đã đưa vào context.

Đặc biệt, prompt injection có thể yêu cầu model tiết lộ nội dung system prompt hoặc dữ liệu được cung cấp. Không đưa secret vào prompt rồi trông chờ model từ chối tiết lộ. Secret phải được giữ ngoài vùng dữ liệu model có thể đọc.

## 11. Redaction và xử lý log an toàn

Log cần hỗ trợ điều tra nhưng không được trở thành nơi lưu credential. Hãy:

- Redact các header như Authorization, api-key và token trước khi ghi request/response.
- Không log toàn bộ cấu hình Spring Environment hoặc bean chứa secret.
- Không serialize object provider client hoặc credential properties để debug.
- Chuẩn hóa exception thành error code an toàn.
- Không ghi raw prompt/response nếu nội dung có thể chứa dữ liệu nhạy cảm.
- Hạn chế quyền đọc log, đặt retention và audit việc truy cập.

| Nên ghi | Tránh ghi |
|---|---|
| provider, modelId, operationId | API key đầy đủ |
| HTTP status đã chuẩn hóa | Authorization header |
| latency, retry count, token usage nếu có | Raw request body chứa secret |
| errorCode=PROVIDER_TIMEOUT | Exception message có URL/token |
| credential version hoặc key alias | Secret value |

Nếu cần xác định key nào đã được sử dụng, ghi một alias/version ID do secret manager cấp, không ghi chính giá trị key.

## 12. Rotation, expiration và thu hồi credential

Credential nên được xoay vòng định kỳ theo policy và ngay khi có dấu hiệu bị lộ. Quy trình rotation nên có các bước:

1. Tạo credential mới với quyền tối thiểu cần thiết.
2. Cấp credential mới vào secret manager.
3. Cập nhật workload để nạp phiên bản mới.
4. Xác minh ứng dụng gọi provider thành công bằng credential mới.
5. Theo dõi lỗi xác thực và usage trong khoảng chuyển tiếp.
6. Thu hồi credential cũ sau khi xác nhận không còn consumer sử dụng.
7. Lưu audit record về thời điểm, owner và phiên bản đã thay đổi.

Nếu provider hỗ trợ hai key hoạt động đồng thời, có thể chuyển đổi không gián đoạn: triển khai key mới, kiểm tra, rồi thu hồi key cũ. Nếu chỉ hỗ trợ một key, cần kế hoạch rollout/maintenance phù hợp.

Không đợi đến khi có sự cố mới xác định ai sở hữu key, key đang dùng ở workload nào và cách rotate. Mỗi secret cần có owner, mục đích, môi trường, ngày tạo, lịch rotate và quy trình thu hồi.

## 13. Xử lý khi credential bị lộ

Khi nghi ngờ secret bị lộ:

- Thu hồi hoặc disable key/token bị ảnh hưởng ngay theo quy trình incident.
- Tạo credential thay thế và cập nhật workload hợp lệ.
- Kiểm tra audit log, provider usage, chi phí và request bất thường.
- Xác định nơi secret đã xuất hiện: Git, CI logs, chat, artifact, crash dump hoặc frontend.
- Xóa/rotate các bản sao có thể kiểm soát và xử lý Git history khi cần.
- Kiểm tra các secret khác có thể bị lộ cùng thời điểm.
- Ghi nhận phạm vi ảnh hưởng và cải thiện quy trình phát hiện.

Không chỉ xóa secret khỏi file hiện tại rồi coi sự cố đã kết thúc. Nếu key vẫn còn hiệu lực, người khác vẫn có thể dùng nó.

## 14. Least privilege cho tool và quyền nghiệp vụ

Model có thể đề xuất tool call, nhưng backend mới là thành phần thực thi. Không cấp cho model quyền rộng chỉ vì model có thể tạo function arguments.

Ví dụ:

- Tool tra cứu đơn hàng chỉ được đọc các đơn thuộc user/tenant đã xác thực.
- Tool tạo ticket chỉ được tạo ticket với loại và trạng thái cho phép.
- Tool hoàn tiền cần kiểm tra quyền, hạn mức, trạng thái đơn và xác nhận theo policy.
- Tool truy cập file phải kiểm tra quyền trên từng resource, không tin đường dẫn do model sinh.

Tool handler nên nhận context tin cậy do backend truyền vào, ví dụ authenticated user ID và tenant ID. Không để model tự khai báo identity hoặc tự cấp quyền bằng trường JSON.

API key của provider và quyền tool là hai miền khác nhau. Provider credential cho phép ứng dụng gọi model; nó không nên được dùng làm credential để truy cập mọi hệ thống nghiệp vụ. Mỗi integration nên có identity và scope riêng.

## 15. Kiểm soát outbound network và endpoint

Credential có thể bị đánh cắp qua request gửi đến endpoint giả mạo nếu ứng dụng cho phép endpoint tùy ý. Vì vậy:

- Cấu hình base URL/provider endpoint ở server và allowlist host.
- Không nhận endpoint từ prompt, tool argument hoặc request người dùng.
- Dùng TLS và xác minh chứng chỉ.
- Kiểm soát proxy, DNS và egress theo môi trường.
- Không chuyển Authorization header khi redirect sang host khác.
- Hạn chế truy cập từ workload đến mạng nội bộ không cần thiết.

Với endpoint tương thích OpenAI hoặc gateway nội bộ, xác minh hostname, chứng chỉ, quyền truy cập và chính sách logging của gateway. Không giả định endpoint có cùng bảo mật chỉ vì dùng chung API format.

## 16. Secret trong CI/CD và kiểm thử

CI pipeline có thể cần credential để chạy integration test, nhưng unit test không nên phụ thuộc key thật.

- Dùng mock/fake ChatModel hoặc ChatClient cho unit test.
- Dùng credential sandbox hoặc secret CI riêng cho integration test.
- Chỉ cấp secret cho job cần nó, không cho mọi pipeline step.
- Tắt shell tracing khi chạy lệnh có thể hiển thị biến môi trường.
- Mask secret trong CI log và tránh in environment.
- Không lưu secret vào artifact, test report hoặc cache.
- Thu hồi credential test khi pipeline hoặc môi trường thử nghiệm không còn dùng.

Nếu integration test thất bại do thiếu secret, báo rõ test được skip hoặc không chạy. Không thêm key giả có hình thức giống key thật vào repository để làm test pass.

## 17. Phân tách tenant và credential khi dùng nhiều model

Ứng dụng multi-tenant có thể dùng một credential service-level cho model provider, nhưng quyền dữ liệu của tenant phải được kiểm tra độc lập. Nếu hợp đồng hoặc policy yêu cầu credential tách theo tenant, dùng mapping tenant đến secret reference được backend quản lý.

Không để client gửi secret reference hoặc provider account ID tùy ý. Backend xác định tenant từ identity đã xác thực, kiểm tra allowlist và lấy secret tương ứng từ store. Khi tenant bị khóa hoặc hết quota, từ chối request trước khi gọi provider.

| Route | Provider identity | Dữ liệu được phép |
|---|---|---|
| public-chat | key/service account của public workload | Nội dung public |
| internal-summary | identity của internal workload | Dữ liệu nội bộ được phê duyệt |
| restricted-processing | deployment/identity riêng | Chỉ dữ liệu có policy cho phép |

Bảng chỉ là ví dụ về phân tách. Tên route, identity và phân loại dữ liệu phải được định nghĩa theo kiến trúc thật của ứng dụng.

## 18. Khởi động an toàn và xử lý secret thiếu

Ứng dụng nên phát hiện cấu hình credential thiếu hoặc không hợp lệ ngay khi khởi động, thay vì chỉ lỗi khi request đầu tiên đến. Tuy nhiên, thông báo lỗi phải an toàn:

- Log tên property/secret reference bị thiếu, không log giá trị.
- Không in toàn bộ Environment hoặc cấu hình provider.
- Fail fast nếu chức năng bắt buộc cần credential.
- Nếu provider là tùy chọn, disable feature rõ ràng và báo trạng thái health phù hợp.
- Không tự chuyển sang credential mặc định hoặc key của môi trường khác.

Readiness/health endpoint chỉ nên báo trạng thái như configured/unavailable. Không trả credential, token, endpoint nội bộ hoặc chi tiết secret manager cho client không có quyền.

## 19. Kiểm thử và rà soát bảo mật

Các kiểm tra nên có:

1. **Repository scan:** phát hiện pattern giống API key/private key trong source, config, test fixture và Git history.
2. **Configuration test:** xác minh ứng dụng đọc secret từ nguồn được cấp và fail fast khi thiếu.
3. **Permission test:** service identity chỉ đọc được secret được phép.
4. **Rotation test:** thay secret version và xác minh workload dùng credential mới theo cách triển khai.
5. **Log test:** xác minh Authorization header, API key và raw secret không xuất hiện trong log.
6. **Tool authorization test:** model không thể vượt quyền user/tenant qua arguments.
7. **Egress test:** endpoint không thể bị thay bằng URL tùy ý từ client.
8. **Incident drill:** thực hành thu hồi key, cấp key mới và xác minh hoạt động.

Có thể tích hợp secret scanning và dependency/security scanning vào CI. Scanner không thay thế review: cần xác minh cảnh báo, rotate secret đã lộ và ngăn tái diễn.

## 20. Bài thực hành: cấu hình provider bằng secret ngoài ứng dụng

Xây dựng một Spring Boot service gọi chat model:

1. Tạo property cấu hình provider với placeholder environment variable, không ghi giá trị thật vào YAML.
2. Tạo secret trong secret manager/dev environment và cấp quyền đọc cho đúng service identity.
3. Cấu hình ChatClient bằng auto-configured ChatModel; service chỉ inject client, không đọc API key.
4. Tách credential local, test, staging và production.
5. Giới hạn model ID, provider endpoint và quyền gọi theo allowlist.
6. Bổ sung redaction cho log HTTP và exception.
7. Thực hành rotation: cấp key mới, rollout, kiểm tra và thu hồi key cũ.
8. Viết unit test bằng fake model không cần secret.
9. Viết integration test chỉ lấy credential từ secret store của môi trường kiểm thử.
10. Kiểm tra tool handler dùng identity/authorization của ứng dụng thay vì tin arguments do model tạo.

Bài thực hành hoàn thành khi ứng dụng có thể gọi provider mà source/artifact/log không chứa secret, service chỉ đọc được credential cần thiết và có quy trình rotation/thu hồi có thể kiểm chứng.

## 21. Checklist tự đánh giá

- [ ] Tôi phân biệt cấu hình thông thường, secret và dữ liệu nhạy cảm.
- [ ] Tôi không hardcode API key trong source, YAML có giá trị thật hoặc frontend.
- [ ] Tôi biết tham chiếu secret qua externalized configuration của Spring Boot.
- [ ] Tôi dùng secret manager/Vault hoặc cơ chế secret của nền tảng trong production.
- [ ] Tôi phân tách credential giữa local, test, staging và production.
- [ ] Tôi cấp quyền tối thiểu cho service identity và provider credential.
- [ ] Tôi tách quyền controller, AI service, worker và tool handler.
- [ ] Tôi không đưa secret vào prompt, memory, response hoặc log.
- [ ] Tôi redaction header, exception và trace trước khi ghi.
- [ ] Tôi có owner, rotation schedule và quy trình thu hồi cho từng secret.
- [ ] Tôi biết xử lý incident khi credential bị lộ.
- [ ] Tôi kiểm soát endpoint, TLS và outbound network.
- [ ] Tôi dùng mock cho unit test và secret riêng cho integration test.
- [ ] Tôi kiểm tra authorization/tenant độc lập với credential gọi provider.

Khi hoàn thành checklist, người học có thể cấu hình Spring AI mà không đưa credential vào source code, cấp quyền vừa đủ cho từng thành phần, bảo vệ secret khỏi prompt/log/frontend và vận hành vòng đời credential từ cấp phát đến rotation và thu hồi.
