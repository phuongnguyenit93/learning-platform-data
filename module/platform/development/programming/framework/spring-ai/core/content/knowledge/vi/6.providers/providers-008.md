# Khác biệt về xác thực, vùng triển khai, hạn mức và quyền truy cập

Khi tích hợp Spring AI, cùng một lời gọi `ChatClient` có thể được gửi đến nhiều nhà cung cấp mô hình khác nhau. Tuy nhiên, cách xác thực, vị trí xử lý dữ liệu, hạn mức sử dụng và quyền gọi model không giống nhau giữa OpenAI, Azure OpenAI, Amazon Bedrock, Google Vertex AI hay một dịch vụ tự vận hành như Ollama.

Spring AI cung cấp các API chung như `ChatModel`, `ChatClient`, `Prompt` và `ChatResponse`, giúp mã nghiệp vụ ít phụ thuộc vào giao thức riêng của từng provider. Lớp trừu tượng này không làm cho thông tin xác thực, region, quota hay chính sách truy cập trở nên giống nhau. Nhóm phát triển cần cấu hình đúng theo provider, kiểm tra quyền từ môi trường triển khai thực tế và xử lý hạn mức ở cả tầng provider lẫn ứng dụng.

## 1. Bốn nhóm khác biệt cần kiểm tra

| Nhóm | Câu hỏi cần trả lời | Hậu quả nếu cấu hình sai |
|---|---|---|
| Xác thực | Ứng dụng dùng API key, OAuth token, workload identity hay IAM role? Credential được cấp và xoay vòng ra sao? | Lỗi 401/403, lộ secret hoặc ứng dụng phụ thuộc vào credential cá nhân |
| Vùng triển khai | Endpoint xử lý ở region nào? Model có sẵn tại đó không? Dữ liệu có bị chuyển sang vùng khác không? | Không gọi được model, độ trễ cao hoặc vi phạm yêu cầu lưu trú dữ liệu |
| Hạn mức | Provider giới hạn request, token, concurrency hoặc chi phí theo phạm vi nào? | Lỗi 429, timeout, hàng đợi tăng hoặc chi phí vượt ngân sách |
| Quyền truy cập | Tài khoản có quyền dùng project, deployment, model và tính năng cần thiết không? | Bị từ chối dù credential hợp lệ hoặc chỉ một số model hoạt động |

Các nhóm này liên quan nhưng không thay thế cho nhau. Một API key hợp lệ không có nghĩa tài khoản được phép gọi mọi model. Một region hợp lệ không có nghĩa model đã được cấp quyền trong region đó. Một quota còn dư cũng không giúp ích nếu IAM policy chặn thao tác.

## 2. Xác thực theo nhà cung cấp

### 2.1. API key và bearer token

Một số dịch vụ cung cấp API key gắn với project, organization hoặc workspace. Ứng dụng gửi key qua header xác thực để provider xác định danh tính và áp dụng quyền, quota, thanh toán. Một số tích hợp dùng bearer token ngắn hạn được lấy từ hệ thống cấp quyền.

Với API key, cần xác định:

- Key thuộc project hoặc workspace nào và có quyền gì.
- Key có giới hạn theo IP, endpoint, model hoặc môi trường không.
- Key có thời hạn, trạng thái thu hồi và quy trình xoay vòng không.
- Key có bị dùng chung giữa local, CI và production không.

Không đặt key trực tiếp trong mã Java, file cấu hình đã commit, image container hoặc tham số dòng lệnh có thể bị lưu trong lịch sử. Hãy đọc secret từ biến môi trường được bảo vệ hoặc secret manager. Khi xoay key, triển khai credential mới, xác nhận request thành công rồi mới thu hồi key cũ theo quy trình của tổ chức.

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

Tên thuộc tính cần đối chiếu với starter và phiên bản Spring AI đang dùng. `OPENAI_API_KEY` phải được cấp cho tiến trình ứng dụng trong runtime. Không ghi giá trị thật vào repository.

### 2.2. Azure OpenAI: endpoint, deployment và danh tính Azure

Với Azure OpenAI, cấu hình thường gắn với tài nguyên Azure cụ thể. Ứng dụng cần endpoint của tài nguyên, tên deployment đã tạo và cơ chế xác thực được bật cho tài nguyên. Tên deployment có thể khác tên model nền tảng; truyền nhầm tên model thay vì deployment có thể khiến yêu cầu không được định tuyến đúng.

Tùy cấu hình tổ chức và phiên bản tích hợp, xác thực có thể dùng key của tài nguyên hoặc Microsoft Entra ID thông qua danh tính ứng dụng/managed identity. Với workload chạy trên Azure, managed identity hoặc cơ chế workload identity giúp tránh lưu một credential dài hạn trong cấu hình ứng dụng.

Minh họa các giá trị cần cung cấp bằng biến môi trường:

```yaml
spring:
  ai:
    azure:
      openai:
        endpoint: ${AZURE_OPENAI_ENDPOINT}
        api-key: ${AZURE_OPENAI_API_KEY:}
        chat:
          options:
            deployment-name: ${AZURE_OPENAI_DEPLOYMENT}
```

Đây là ví dụ cấu trúc để nhận diện endpoint, key và deployment; thuộc tính chính xác phụ thuộc starter/release Spring AI và cơ chế xác thực được chọn. Nếu dùng Entra ID, hãy cấu hình credential chain hoặc token provider theo tài liệu tương ứng, không tự thêm API key giả để làm cho cấu hình khởi động.

### 2.3. Amazon Bedrock: AWS credential chain và IAM

Amazon Bedrock thường dựa vào danh tính AWS thay vì API key riêng theo kiểu dịch vụ API key. Ứng dụng có thể lấy credential qua AWS SDK credential provider chain, chẳng hạn IAM role gắn với compute workload, instance/task role hoặc cơ chế xác thực liên kết danh tính. Ứng dụng chạy trên AWS nên ưu tiên role với quyền tối thiểu phù hợp, tránh nhúng access key và secret key dài hạn vào file cấu hình.

Region là một phần quan trọng của kết nối Bedrock. Model, tính năng và inference profile có thể khả dụng khác nhau theo region. Chính sách IAM cũng cần cho phép các hành động phù hợp với API và model được gọi. Khi dùng cross-region inference, phải hiểu dữ liệu có thể được xử lý theo phạm vi region mà inference profile cho phép và xác minh yêu cầu residency trước khi bật.

Ví dụ cấu hình region:

```yaml
spring:
  ai:
    bedrock:
      aws:
        region: ${AWS_REGION}
```

Tên prefix và thuộc tính thay đổi theo starter Bedrock và phiên bản Spring AI. Credential thường được SDK tìm từ môi trường runtime; không cần đưa secret key vào YAML nếu workload đã có role phù hợp.

### 2.4. Google Vertex AI: project, region và Application Default Credentials

Vertex AI thường yêu cầu xác định Google Cloud project, region và danh tính được phép gọi dịch vụ. Ứng dụng có thể dùng Application Default Credentials (ADC), service account hoặc Workload Identity tùy môi trường. Khi chạy trên Google Cloud, nên dùng danh tính workload được gắn quyền phù hợp thay vì tải file service account key dài hạn vào container.

Region quyết định endpoint và khả năng truy cập model. Không phải model hoặc tính năng nào cũng có sẵn tại mọi region. Quota cũng có thể được tính theo project, region, model hoặc loại request. Vì vậy, cùng một credential có thể gọi được model ở project/region này nhưng bị từ chối hoặc hết quota ở nơi khác.

Ví dụ minh họa cấu hình project và location:

```yaml
spring:
  ai:
    vertex:
      ai:
        gemini:
          project-id: ${GOOGLE_CLOUD_PROJECT}
          location: ${GOOGLE_CLOUD_LOCATION}
```

Hãy kiểm tra tên thuộc tính đúng với starter Vertex AI Gemini của release đang sử dụng. Cấp role tối thiểu cần thiết cho service account hoặc workload identity và xác nhận ADC hoạt động từ chính tiến trình ứng dụng.

### 2.5. Ollama và dịch vụ tự vận hành

Ollama chạy local thường không yêu cầu API key khi dùng endpoint mặc định trên máy phát triển. Tuy nhiên, điều đó không có nghĩa endpoint an toàn để mở ra mạng công cộng. Nếu dịch vụ được truy cập qua mạng nội bộ, cần kiểm soát firewall, network policy, reverse proxy, TLS và xác thực ở lớp gateway nếu phù hợp.

Ứng dụng Spring AI có thể cấu hình `base-url` trỏ tới máy hoặc service Ollama. Trong Docker/Kubernetes, dùng hostname có thể phân giải trong network tương ứng; `localhost` thường chỉ container hiện tại. Nếu tự vận hành model ở nhiều region, nhóm vận hành cũng cần quản lý capacity, quyền truy cập, nhật ký, bản vá và dữ liệu lưu trên hạ tầng của mình.

## 3. Region, endpoint và nơi dữ liệu được xử lý

Region là vị trí địa lý hoặc vùng hạ tầng mà provider cung cấp endpoint hay tài nguyên model. Một số provider có endpoint theo region; một số có endpoint toàn cục hoặc cơ chế định tuyến qua nhiều vùng. Không nên suy luận vị trí xử lý dữ liệu chỉ từ hostname hoặc vị trí máy chủ ứng dụng.

Trước khi chọn region, cần kiểm tra:

1. Model và phiên bản model có được cung cấp tại region đó không.
2. API hoặc tính năng cần dùng (chat, embedding, streaming, tool calling, multimodal) có sẵn không.
3. Dữ liệu prompt, output và log được xử lý/lưu tại đâu; có chuyển vùng hoặc dùng cross-region inference không.
4. Điều khoản, chính sách tổ chức và yêu cầu pháp lý có cho phép vị trí xử lý đó không.
5. Endpoint có độ trễ và khả năng kết nối phù hợp từ nơi chạy ứng dụng không.
6. Quota và giá áp dụng cho model tại region đó như thế nào.

### 3.1. Region không chỉ là tối ưu độ trễ

Chọn region gần ứng dụng có thể giảm thời gian mạng, nhưng region gần nhất không nhất thiết là region phù hợp. Model có thể chưa được hỗ trợ, quota có thể thấp hoặc tổ chức có yêu cầu lưu trú dữ liệu cụ thể. Với dữ liệu nhạy cảm, phải kiểm tra luồng dữ liệu và điều khoản xử lý trước khi ưu tiên độ trễ.

### 3.2. Endpoint và model deployment

Phân biệt các khái niệm:

- **Provider endpoint:** địa chỉ API mà ứng dụng kết nối.
- **Region/location:** vùng cung cấp tài nguyên hoặc xử lý request.
- **Model ID:** định danh model mà API nhận diện.
- **Deployment name:** tên deployment do người dùng hoặc tổ chức tạo trên một nền tảng, ví dụ một deployment Azure.
- **Inference profile/route:** cấu hình định tuyến do provider quản lý, có thể ảnh hưởng region và quota.

Không thay thế các giá trị này cho nhau. Một endpoint đúng nhưng deployment name sai vẫn có thể trả lỗi model không tồn tại. Một model ID hợp lệ nhưng chưa được bật quyền trong project hoặc region vẫn có thể bị từ chối.

## 4. Hạn mức và quota của provider

Provider dùng hạn mức để bảo vệ năng lực dịch vụ, phân bổ tài nguyên và kiểm soát mức sử dụng. Tên và phạm vi quota khác nhau, nhưng thường gặp các dạng sau:

| Loại hạn mức | Ý nghĩa | Biểu hiện khi chạm giới hạn |
|---|---|---|
| Requests per minute (RPM) | Số request tối đa trong một khoảng thời gian | Request mới bị từ chối hoặc phải chờ |
| Tokens per minute (TPM) | Lượng token đầu vào/đầu ra được xử lý trong khoảng thời gian | Prompt dài hoặc nhiều request đồng thời bị throttling |
| Requests per day (RPD) | Số request trong ngày hoặc chu kỳ quota | Dịch vụ có thể từ chối đến khi chu kỳ được làm mới hoặc quota được tăng |
| Concurrent requests | Số request đang xử lý đồng thời | Request mới bị từ chối, xếp hàng hoặc timeout |
| Context/output limit | Số token tối đa cho một request hoặc phần sinh | Request quá dài hoặc output vượt giới hạn bị từ chối/cắt |
| Spending/budget limit | Ngân sách hoặc mức chi tiêu được cấu hình | Request có thể bị chặn khi đạt ngưỡng tài khoản/project |

Một request có thể bị giới hạn bởi nhiều quota cùng lúc. Ví dụ, ứng dụng chưa vượt RPM nhưng vẫn chạm TPM vì prompt chứa nhiều tài liệu. Quota có thể khác theo model, tier tài khoản, project, organization, region hoặc endpoint. Luôn đọc trang quota của đúng provider, tài khoản và model.

### 4.1. Phân biệt quota với giới hạn ngữ cảnh

Quota thường kiểm soát lượng sử dụng trong một khoảng thời gian hoặc số request đồng thời. Context window giới hạn lượng token trong một request. `max output tokens` giới hạn phần model được phép sinh. Ba loại giới hạn này có nguyên nhân và cách xử lý khác nhau:

- Nếu vượt context window, giảm nội dung prompt, lịch sử hoặc tài liệu được truy xuất.
- Nếu vượt output limit, điều chỉnh độ dài yêu cầu hoặc cấu hình giới hạn đầu ra trong phạm vi model hỗ trợ.
- Nếu vượt RPM/TPM/concurrency, điều tiết tốc độ gửi, giảm mức đồng thời, xếp hàng hoặc xin tăng quota.

Tăng quota không giải quyết một prompt vượt context window; rút gọn prompt cũng không giải quyết triệt để việc hàng trăm request đồng thời vượt concurrency.

## 5. Quyền truy cập: credential hợp lệ chưa đủ

Quyền truy cập được quyết định bởi nhiều lớp:

- **Danh tính:** API key, service account, IAM role, managed identity hoặc OAuth principal có hợp lệ không.
- **Project/account:** danh tính có thuộc đúng project, subscription, account hoặc organization không.
- **Quyền model:** model đã được bật, chấp thuận điều khoản, cấp quyền hoặc tạo deployment chưa.
- **Quyền API:** danh tính có được phép gọi hành động hoặc endpoint cụ thể không.
- **Region:** policy và model có được phép ở region đang chọn không.
- **Billing:** tài khoản/project có billing hợp lệ và không bị khóa do trạng thái thanh toán không.
- **Network:** firewall, private endpoint, VPC, proxy hoặc allowlist có cho phép kết nối không.

Ví dụ, một IAM role có thể gọi API Bedrock nhưng không có quyền invoke một model cụ thể. Một Azure key có thể xác thực được với resource nhưng deployment name không tồn tại. Một Google service account có thể đăng nhập thành công nhưng thiếu role hoặc quota trong project. Vì vậy, khi gặp 403, hãy kiểm tra policy và quyền model thay vì chỉ xoay credential.

### 5.1. Nguyên tắc quyền tối thiểu

Cấp quyền theo đúng workload và hành động cần thiết. Một service chỉ gọi chat model không cần quyền quản trị toàn bộ tài khoản cloud. Tách credential theo môi trường và service, hạn chế thời hạn hoặc phạm vi khi provider hỗ trợ, lưu lại người phê duyệt và có quy trình thu hồi.

Với IAM, ưu tiên role gắn với workload và policy chỉ cho phép các thao tác/model cần thiết. Với API key, dùng key riêng cho ứng dụng hoặc project phù hợp, giới hạn quyền nếu có thể và theo dõi hoạt động. Không chia sẻ credential cá nhân giữa các môi trường production.

## 6. Cấu hình Spring AI theo môi trường

Spring Boot hỗ trợ biến môi trường và Spring Profiles để tách cấu hình. Có thể giữ API key, endpoint, region và model bên ngoài mã nguồn.

Ví dụ OpenAI cho môi trường production:

```yaml
# application-prod.yml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL}
```

Ví dụ Ollama cho môi trường phát triển:

```yaml
# application-dev.yml
spring:
  ai:
    ollama:
      base-url: ${OLLAMA_BASE_URL:http://localhost:11434}
      chat:
        options:
          model: ${OLLAMA_CHAT_MODEL}
```

Kích hoạt profile bằng `SPRING_PROFILES_ACTIVE=prod` hoặc tham số `--spring.profiles.active=prod`. Cấu hình provider cụ thể phải theo đúng starter và release Spring AI; không sao chép nguyên thuộc tính OpenAI sang Azure, Bedrock hoặc Vertex AI vì cách xác thực và endpoint khác nhau.

Nếu có nhiều provider trong cùng ứng dụng, cấu hình bean `ChatModel` tường minh và dùng `@Qualifier` khi tạo `ChatClient`. Profile không tự thay đổi dependency trên classpath và cũng không bảo đảm auto-configuration chỉ tạo đúng một model. Kiểm tra danh sách bean, điều kiện auto-configuration và đường định tuyến trước khi triển khai.

### 6.1. Đừng đặt secret trong log hoặc prompt

Không đưa API key, OAuth access token, AWS secret key hoặc service account key vào prompt. Không log HTTP Authorization header, biến môi trường đầy đủ hay đối tượng cấu hình chứa secret. Log các trường đủ để điều tra như provider, model, region, request ID, mã trạng thái và thời gian; che dữ liệu định danh khi cần.

Secret nên được cấp cho workload từ secret manager hoặc hệ thống quản lý credential của nền tảng. Khi phát hiện key bị lộ, thu hồi/rotate theo quy trình và rà soát log, repository, image và lịch sử build có thể đã chứa key.

## 7. Xử lý rate limit và lỗi xác thực

### 7.1. Nhận diện mã lỗi

Các mã HTTP thường gặp:

| Mã | Ý nghĩa thường gặp | Hướng xử lý |
|---|---|---|
| 400 | Request sai định dạng, tham số không hỗ trợ hoặc vượt giới hạn request | Kiểm tra payload, model, tham số và context/output limit |
| 401 | Thiếu hoặc credential không hợp lệ | Kiểm tra API key/token, nguồn cấp credential và thời hạn |
| 403 | Danh tính được nhận diện nhưng không có quyền hoặc truy cập bị policy chặn | Kiểm tra IAM, model access, project, region, billing và network policy |
| 404 | Endpoint, model, deployment hoặc resource không tồn tại | Kiểm tra base URL, model ID, deployment name và region |
| 408/504 | Request hoặc gateway timeout | Kiểm tra timeout, tải provider, mạng và thời gian xử lý |
| 429 | Rate limit/quota/throttling | Giảm tốc độ, giới hạn concurrency, tôn trọng Retry-After và backoff |
| 5xx | Lỗi tạm thời ở provider hoặc gateway | Có thể retry có giới hạn với backoff; theo dõi trạng thái dịch vụ |

Mã và nội dung lỗi cụ thể có thể khác theo provider. Một số nhà cung cấp dùng 403 cho quota hoặc policy, trong khi nhà cung cấp khác dùng 429; hãy đọc error code và response body đã được lọc dữ liệu nhạy cảm, không chỉ dựa vào HTTP status.

### 7.2. Retry có kiểm soát

Khi gặp 429 hoặc lỗi 5xx có thể tạm thời, ứng dụng có thể thử lại với exponential backoff và jitter. Nếu response có `Retry-After`, nên tôn trọng giá trị đó trong giới hạn timeout tổng của request.

```text
delay = min(maxDelay, baseDelay * 2^attempt) + randomJitter
```

Thiết lập số lần retry tối đa, thời gian chờ tổng và giới hạn request đồng thời. Không retry vô hạn hoặc retry tức thì vì có thể làm tình trạng throttling nặng hơn. Không retry tự động lỗi 401/403 cho đến khi credential hoặc quyền được sửa; lặp lại cùng request với cùng credential không làm nó hợp lệ.

Với request có side effect qua tool calling, cần kiểm soát idempotency trước khi retry. Việc gửi lại prompt có thể khiến model gọi lại công cụ hoặc lặp một hành động nghiệp vụ nếu hệ thống không có khóa idempotency và bước xác nhận phù hợp.

### 7.3. Điều tiết tải ở tầng ứng dụng

Provider quota là giới hạn bên ngoài; ứng dụng nên có cơ chế bảo vệ riêng:

- Rate limiter theo người dùng, tenant hoặc loại tác vụ.
- Semaphore/bulkhead giới hạn số lời gọi đồng thời.
- Hàng đợi cho công việc nền và xử lý theo tốc độ phù hợp.
- Timeout và circuit breaker để tránh giữ tài nguyên khi provider mất khả năng phục vụ.
- Ngân sách token theo request và giới hạn kích thước prompt.
- Cơ chế phản hồi rõ khi quá tải, thay vì để request chờ vô hạn.

Các cơ chế này nên được cấu hình theo năng lực thật của provider và nhu cầu người dùng. Không giả định quota chia đều cho mọi ứng dụng dùng chung một project; các workload khác có thể tiêu thụ cùng quota.

## 8. Đo lường và giám sát theo provider

Khi gọi model qua `ChatClient`, ứng dụng có thể thu thập thời gian, mã trạng thái và usage metadata nếu provider trả về. Ví dụ:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatResponse;

public class ProviderCallService {
    private static final Logger log = LoggerFactory.getLogger(ProviderCallService.class);

    private final ChatClient chatClient;

    public ProviderCallService(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public String ask(String question) {
        long start = System.nanoTime();
        ChatResponse response = chatClient.prompt()
                .user(question)
                .call()
                .chatResponse();

        long elapsedMs = (System.nanoTime() - start) / 1_000_000;
        var usage = response.getMetadata().getUsage();

        if (usage != null) {
            log.info("providerCallMs={}, promptTokens={}, completionTokens={}, totalTokens={}",
                    elapsedMs,
                    usage.getPromptTokens(),
                    usage.getCompletionTokens(),
                    usage.getTotalTokens());
        } else {
            log.info("providerCallMs={}, usage=unavailable", elapsedMs);
        }

        return response.getResult().getOutput().getText();
    }
}
```

Đoạn mã giả định đã cấu hình provider và `ChatClient.Builder` theo phiên bản Spring AI đang dùng. Usage metadata có thể vắng mặt hoặc khác nhau theo provider. Trong ứng dụng thực tế, bổ sung provider/model/region đã chọn và request ID vào trace hoặc metric theo cách không tiết lộ secret. Đoạn mã trên đo thời gian lời gọi ở phía ứng dụng; để phân tích TTFT, retry, queue và thời gian mạng cần thêm instrumentation phù hợp.

Các chỉ số nên theo dõi:

- Request count và tỷ lệ thành công theo provider, model, region.
- Phân bố độ trễ p50/p95, timeout và số lần retry.
- Tỷ lệ 401, 403, 404, 429 và 5xx.
- Prompt/completion tokens, chi phí ước tính và mức sử dụng quota khi có dữ liệu.
- Số request đồng thời, độ dài hàng đợi và tỷ lệ bị từ chối ở rate limiter nội bộ.
- Sự kiện credential sắp hết hạn hoặc bị rotate nếu hệ thống danh tính hỗ trợ.

Đặt cảnh báo trước khi quota hoặc ngân sách chạm ngưỡng. Theo dõi theo từng model/region vì một model có thể gần hết quota trong khi model khác vẫn còn năng lực.

## 9. Quy trình chẩn đoán theo thứ tự

Khi ứng dụng không gọi được provider, kiểm tra lần lượt:

1. **Profile và cấu hình cuối cùng:** xác nhận profile active, endpoint, model/deployment và region được nạp đúng.
2. **Credential:** xác nhận secret hoặc identity có sẵn trong tiến trình; kiểm tra thời hạn và nguồn cấp credential mà không in giá trị ra log.
3. **Quyền:** kiểm tra project/account/subscription, quyền gọi model, deployment access, IAM policy và trạng thái billing.
4. **Network:** kiểm tra DNS, TLS, proxy, firewall, private endpoint và allowlist từ đúng máy hoặc container chạy ứng dụng.
5. **Quota:** xem RPM, TPM, concurrency, context limit và quota riêng của model/region.
6. **Payload:** xác nhận model hỗ trợ tham số, modality, tool calling hoặc định dạng đầu ra được yêu cầu.
7. **Provider status:** kiểm tra mã request, error code và trạng thái dịch vụ của nhà cung cấp.

Thứ tự này giúp tách lỗi cấu hình, quyền và năng lực dịch vụ. Đừng xoay key liên tục khi nguyên nhân thực tế là thiếu quyền model hoặc region không hỗ trợ deployment.

## 10. Ví dụ tình huống thực tế

Một ứng dụng Spring Boot chạy trên AWS gọi model Bedrock. Lúc phát triển trên máy cá nhân, nhóm dùng profile `dev` với một endpoint thử nghiệm. Khi triển khai production, ứng dụng nhận IAM role từ compute environment và gọi model ở region được phê duyệt.

Sau khi triển khai, request trả lỗi AccessDenied. Nhóm nên kiểm tra:

- Ứng dụng có đang chạy với IAM role production dự kiến không?
- Role có policy cho phép gọi đúng API và model/inference profile không?
- Model có được bật quyền trong account và region đó không?
- Region trong cấu hình có khớp với model và inference profile không?
- Nếu dùng cross-region inference, phạm vi region có đáp ứng chính sách dữ liệu không?

Nếu request sau đó trả 429, nhóm kiểm tra quota và mức concurrency, rồi điều tiết request và thêm backoff có jitter. Tăng quyền IAM không giải quyết rate limit; tăng quota không sửa lỗi AccessDenied. Hai sự cố cần được xử lý ở đúng lớp.

## 11. Checklist trước khi đưa provider vào production

- [ ] Đã xác định cơ chế xác thực của provider và cách cấp credential cho workload.
- [ ] Đã dùng secret manager hoặc workload identity thay cho credential dài hạn viết cứng.
- [ ] Đã xác nhận project/account/subscription và quyền truy cập model/deployment.
- [ ] Đã xác minh model và tính năng cần dùng có sẵn tại region được chọn.
- [ ] Đã kiểm tra vị trí xử lý dữ liệu, cross-region routing và yêu cầu residency.
- [ ] Đã ghi nhận quota RPM, TPM, concurrency, context/output limit và ngân sách.
- [ ] Đã cấu hình rate limiter, timeout, retry có giới hạn và backoff phù hợp.
- [ ] Đã bảo đảm retry không lặp side effect từ tool calling.
- [ ] Đã quan sát tỷ lệ lỗi, usage, latency và quota theo provider/model/region.
- [ ] Đã kiểm tra log không chứa API key, token, prompt nhạy cảm hoặc dữ liệu cá nhân không cần thiết.
- [ ] Đã thử quy trình rotate/revoke credential và xử lý provider không sẵn sàng.

## Kết luận

Spring AI thống nhất cách ứng dụng gọi model, nhưng mỗi provider có cách xác thực, region, quota và quyền truy cập riêng. Hãy xác minh danh tính và quyền model, chọn region đáp ứng cả khả năng cung cấp lẫn yêu cầu dữ liệu, hiểu quota theo request/token/concurrency, rồi bảo vệ ứng dụng bằng rate limiter và retry có kiểm soát. Khi vận hành, theo dõi lỗi và usage theo provider/model/region để phân biệt chính xác lỗi credential, policy, network và throttling.
