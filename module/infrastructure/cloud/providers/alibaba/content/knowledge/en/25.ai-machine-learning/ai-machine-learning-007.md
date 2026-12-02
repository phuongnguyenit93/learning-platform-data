# Lựa chọn inference endpoint và phương án co giãn

## 1. Bối cảnh và mục tiêu học tập

Trong mô-đun **CLOUD_PROVIDERS_ALIBABA**, người học xây dựng và vận hành ứng dụng trên Alibaba Cloud từ VPC, ECS, OSS, cơ sở dữ liệu, container đến giám sát, bảo mật và kiểm soát chi phí. Chương **AI và machine learning** bổ sung lớp suy luận (inference): ứng dụng Java/Spring Boot gửi dữ liệu tới một mô hình đã triển khai rồi nhận kết quả phân loại, dự đoán, embedding, thị giác máy tính hoặc nội dung được sinh ra.

Một nhóm làm dịch vụ chăm sóc khách hàng trên ACK muốn tích hợp mô hình ngôn ngữ lớn (LLM); một nhóm khác cần chạy mô hình phát hiện gian lận đã huấn luyện; hệ thống bán hàng còn muốn tạo embedding số lượng lớn vào ban đêm. Nếu cả ba nhóm chọn cùng một endpoint và cùng cơ chế autoscaling, có thể gặp tỷ lệ `429` cao, GPU nhàn rỗi tốn tiền, cold start gây timeout hoặc model không đáp ứng yêu cầu bảo mật dữ liệu.

Bài học trả lời ba câu hỏi:

1. **Mô hình được phục vụ ở đâu?** Gọi API mô hình do Alibaba Cloud quản lý, triển khai model riêng bằng PAI-EAS, hay tự vận hành trên ACK/ECS?
2. **Client truy cập endpoint theo đường nào?** Chọn vùng địa lý, public/VPC, shared/dedicated gateway, bảo mật, giao thức và vòng đời endpoint.
3. **Công suất thay đổi theo tải ra sao?** Dùng quota của dịch vụ quản lý, số replica cố định, horizontal autoscaling, scheduled scaling, xử lý bất đồng bộ hoặc scale-to-zero.

Sau bài học, người học có thể thiết kế endpoint và chính sách co giãn có **bằng chứng tải thực tế**, tính sơ bộ số replica, viết ứng dụng Java gọi dịch vụ an toàn, đo `p95/p99`, `TTFT`, throughput, tỷ lệ lỗi và chi phí rồi giải thích các đánh đổi.

Các dịch vụ, hình thức thanh toán và endpoint có thể thay đổi theo **region, edition, thời điểm và quota tài khoản**. Mọi URL, ngưỡng và tên model trong ví dụ phải được xác minh tại console của đúng vùng đang triển khai.

## 2. Inference endpoint là gì?

**Inference endpoint** là địa chỉ mạng và API contract để client gửi đầu vào tới dịch vụ đang phục vụ một mô hình. Một endpoint thường gắn với:

- **Access URL:** tên miền hoặc IP, giao thức HTTP/gRPC, port và path; một base URL có thể cần nối thêm path operation.
- **Model/deployment:** model ID, phiên bản, khả năng xử lý input/output, kích cỡ context hoặc schema do service xác định.
- **Authentication/authorization:** API key, service token, RAM/workspace permissions, private network policy và TLS.
- **Routing:** gateway, load balancer, nhiều replica, một vùng/nhóm tài nguyên, canary hoặc traffic splitting.
- **SLO và quota:** latency, throughput, concurrent requests, RPM/TPM, GPU/CPU, hàng đợi, tỷ lệ timeout hoặc error.
- **Lifecycle:** deploy, warming/model loading, readiness, update, autoscaling, failover và decommission.

Không đồng nhất **endpoint**, **model** và **replica**. Một base URL có thể phục vụ nhiều model; một model có nhiều bản triển khai; một deployment có thể chạy qua nhiều replica. Nếu tăng replica mà client vẫn bị quota API của dịch vụ quản lý giới hạn, nguyên nhân không nằm ở số Pod Java.

### 2.1. Đồng bộ, streaming và bất đồng bộ

| Kiểu gọi | Client đợi gì? | Phù hợp | Rủi ro cần quản lý |
| --- | --- | --- | --- |
| **Synchronous HTTP** | Nhận toàn bộ kết quả rồi kết thúc request | Phân loại ngắn, dự đoán giá, embedding ít dữ liệu | Request timeout; hàng đợi kéo dài khi burst. |
| **Streaming HTTP/SSE hoặc gRPC streaming** | Nhận từng phần kết quả khi model sinh | Chat, LLM cần phản hồi sớm, audio/video real-time | Connection sống lâu; proxy timeout, cancel, backpressure. |
| **Asynchronous queue/job** | Nhận job ID, tra/push kết quả về sau | OCR hàng loạt, embedding batch, sinh ảnh, ETL | Xếp hàng, retry, duplicate, TTL, kết quả/metadata nhạy cảm. |
| **Batch inference** | Hoàn thành tập dữ liệu theo lịch | Khối lượng lớn, ít nhạy latency | Thời gian hoàn tất, storage và chi phí vận hành. |

Với LLM streaming, **time to first token (TTFT)** và **time per output token (TPOT)** quan trọng hơn một con số HTTP duration đơn lẻ. Người dùng có thể cảm thấy nhanh nếu token đầu đến sớm, dù toàn bộ câu trả lời vẫn cần vài giây.

## 3. Chọn nơi triển khai mô hình

Alibaba Cloud có nhiều cách phục vụ mô hình; cần chọn theo **mức kiểm soát**, **chính sách dữ liệu** và **khả năng vận hành**.

| Phương án | Ai vận hành model server? | Khi nên chọn | Co giãn và thanh toán |
| --- | --- | --- | --- |
| **Alibaba Cloud Model Studio** (API model quản lý) | Nhà cung cấp quản lý hạ tầng/model; ứng dụng gọi API theo model ID | Chat/Qwen, embedding hoặc mô hình có sẵn; muốn tích hợp nhanh, không quản trị GPU | Quota/RPM/TPM do dịch vụ quản lý; thường tính theo token/loại tác vụ và chính sách model. Không tự tăng replica backend của dịch vụ. |
| **Platform for AI (PAI) – Elastic Algorithm Service (EAS)** | Nhóm chọn model/image, tài nguyên CPU/GPU và cấu hình; EAS vận hành phần triển khai/scheduling | Model tự huấn luyện hoặc tùy biến, inference online có SLO riêng, muốn tuning vLLM/SGLang/serving stack | Replica cố định hoặc autoscaling, tài nguyên pay-as-you-go/subscription/dedicated, gateway và storage có thể phát sinh phí. |
| **ACK + KServe/Knative/HPA/KEDA** | Nhóm quản lý phần lớn model-serving stack và Kubernetes workloads | Có platform engineering, cần tích hợp sâu service mesh, autoscaler hoặc policy doanh nghiệp | HPA/KEDA/Knative/KServe theo cấu hình; trả phí cluster/nodes/GPU/storage/network. Scale-to-zero tùy chế độ và thành phần đã cài. |
| **ECS tự quản lý** | Nhóm trực tiếp cài model server, reverse proxy và giám sát | PoC, môi trường đặc biệt, workload đơn giản ít thay đổi | Scale thủ công hoặc tự xây dựng; chịu trách nhiệm failover, bảo mật, cập nhật và hiệu quả tài nguyên. |

**Model Studio không phải cùng loại tài nguyên với PAI-EAS.** Model Studio cung cấp API tới mô hình của nhà cung cấp; PAI-EAS cho phép người dùng triển khai và quản lý service của model riêng. Vì thế không lấy đơn giá token của Model Studio để ước tính phí một GPU EAS đang chạy 24/7.

**ACK/KServe không mặc nhiên rẻ hơn EAS.** Chi phí kỹ thuật, giám sát, nâng cấp inference runtime, scheduler GPU, cân bằng tải và khôi phục sự cố phải được tính cùng phí cloud.

### Quy tắc quyết định ban đầu

1. Nếu dùng được mô hình tiêu chuẩn và cần đưa tính năng ra thị trường nhanh, **thử Model Studio trước**, kiểm tra chất lượng, độ trễ, quota và vùng xử lý dữ liệu.
2. Nếu bắt buộc sở hữu weights, runtime hoặc tối ưu GPU cụ thể nhưng không muốn tự vận hành Kubernetes serving, **đánh giá PAI-EAS**.
3. Nếu có sẵn đội platform/Kubernetes mạnh và cần chính sách inference tùy biến cao, **đánh giá ACK/KServe**.
4. Nếu tác vụ không đòi phản hồi tức thời, **ưu tiên batch/async** trước khi thuê nhiều GPU luôn bật.

## 4. Kiến trúc tham khảo trên Alibaba Cloud

```mermaid
flowchart TB
    U["Web/mobile/ứng dụng doanh nghiệp"] --> A["ALB/API Gateway<br/>Java/Spring Boot trên ECS hoặc ACK"]
    A --> D{"Chọn serving path"}
    D -->|"Mô hình sẵn có"| M["Model Studio<br/>workspace-dedicated API"]
    D -->|"Mô hình tự triển khai"| G["PAI-EAS gateway<br/>public/VPC/dedicated"]
    D -->|"Tự quản lý"| K["ACK Service / KServe<br/>private ingress"]
    G --> E["EAS replicas CPU/GPU<br/>load balancer + autoscaling"]
    K --> N["Model server replicas<br/>GPU nodes + autoscaling"]
    A -->|"Tác vụ dài"| Q["Queue/job store"]
    Q --> W["Async workers"]
    W --> G
    W --> K
    E -. "Model artifacts" .-> O["OSS/NAS"]
    N -. "Model artifacts" .-> O
    A -. "Metrics/traces/logs" .-> R["ARMS / Prometheus / SLS"]
    E -. "Metrics" .-> R
    N -. "Metrics" .-> R
```

Trong kiến trúc này, Java API có thể **scale riêng** với inference backend. Tăng số Pod Java không tăng tốc model nếu EAS vẫn chỉ có một GPU; tăng số GPU không giải quyết `429` từ Model Studio nếu cùng một account đã đạt quota TPM.

Vì luồng có thể đi qua Internet hoặc VPC, cần xác nhận **địa điểm thực thi inference** và yêu cầu lưu trữ/xử lý dữ liệu theo region/deployment scope, đồng thời không để frontend lộ API key. Một endpoint đặt ở region gần người dùng chưa chắc model thật được chạy chỉ trong region đó; xem quy định service deployment scope của Model Studio.

## 5. Lựa chọn endpoint với Model Studio

### 5.1. Vùng, workspace, model và API key phải nhất quán

Theo tài liệu Model Studio cập nhật năm 2026, với **pay-as-you-go** có các loại base URL:

- **Workspace-dedicated domain:** khuyến nghị cho ứng dụng production, có mức cách ly traffic/quota theo workspace tốt hơn; URL gắn với region và workspace ID.
- **DashScope domain:** domain dùng chung cũ vẫn có thể phục vụ các API tương thích; khi thiết kế mới nên kiểm tra định hướng chuyển sang workspace-dedicated.
- **Trial domain:** dùng thử/kiểm chứng nhanh, có hạn mức và bảo đảm dịch vụ khác production.

Ví dụ base URL **OpenAI-compatible** của workspace ở Singapore:

```text
https://<workspace-id>.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1
```

API chat sẽ nối `/chat/completions` vào base URL. Với service có region khác, cần lấy URL chính xác từ [Base URL overview](https://www.alibabacloud.com/help/en/model-studio/base-url) và lựa chọn model khả dụng tại vùng đó. **API key phải cùng region, workspace và loại billing plan tương thích với base URL**; sai cặp có thể trả `401`/`403`. Không dùng endpoint của **Coding Plan/Token Plan** dành cho công cụ coding tương tác để chạy backend service; chọn pay-as-you-go hoặc dịch vụ được nhà cung cấp cho phép.

Chọn region không chỉ theo ping: xem quy định cư trú dữ liệu, deployment scope, danh sách model, quota, độ trễ từ Pod và tuyến mạng. Nếu ứng dụng trên ACK Singapore gọi Model Studio region Singapore thì ít nhất tránh được đường gọi xuyên lục địa; độ trễ cuối cùng vẫn phụ thuộc loại model, input/output tokens, traffic và queue ở nền tảng.

### 5.2. Rate limits không phải là replica count

Model Studio áp hạn mức theo **request per minute (RPM)**, **tokens per minute (TPM)** và một số giới hạn theo giây (`RPS/TPS`); nhiều model có soft/dynamic rate limiting còn model khác có static quotas. Quota có thể tính gộp theo Alibaba Cloud **primary account + model** dù có nhiều workspace/API keys; tách khóa không mặc nhiên nhân đôi công suất. Có thể cấu hình hạn mức workspace cụ thể theo tính năng được hỗ trợ.

Khi service trả `429`, điều tra quota và lượng token, không lập tức tạo thêm Pod. Hướng giảm áp lực:

1. Giảm input context/output tối đa nếu chất lượng vẫn đạt.
2. Dùng admission control và queue tốc độ đều; giới hạn concurrency theo cả RPM và TPM dự toán.
3. Retry có giới hạn, exponential backoff và jitter đối với lỗi có thể thử lại; tôn trọng `Retry-After` nếu phản hồi cung cấp.
4. Dùng batch API cho tác vụ không cần real-time khi model/region hỗ trợ.
5. Chọn model phù hợp tốc độ/chi phí hoặc làm việc với nhà cung cấp về quota, thay vì gửi burst vô hạn.

**Không nhầm `429` (rate limiting) với `403` do thiếu quyền/hết quota gói cụ thể hoặc `401` do sai API key.** Nếu nhận `429` liên tục, retry không kiểm soát sẽ làm tình hình tệ hơn.

### 5.3. Thử gọi endpoint qua Java 17

Ví dụ dùng Java HTTP Client có sẵn và Jackson (có thể dùng dependency từ Spring Boot `spring-boot-starter-web`). Chạy từ backend; truyền URL, model và key qua secret/config runtime. Mẫu **không** in prompt, response hoặc token vào log:

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.List;
import java.util.Map;

public final class ModelStudioClient {
    private final HttpClient http = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(5))
            .build();
    private final ObjectMapper json = new ObjectMapper();

    public String ask(String prompt) throws Exception {
        String baseUrl = requiredEnv("MODEL_STUDIO_BASE_URL");
        String apiKey = requiredEnv("MODEL_STUDIO_API_KEY");
        String model = requiredEnv("MODEL_STUDIO_MODEL");
        // Base URL phải là HTTPS, thuộc endpoint được nhóm vận hành duyệt.
        if (!baseUrl.startsWith("https://")) {
            throw new IllegalArgumentException("HTTPS endpoint required");
        }

        String body = json.writeValueAsString(Map.of(
                "model", model,
                "messages", List.of(Map.of("role", "user", "content", prompt)),
                "max_tokens", 128,
                "stream", false
        ));
        URI uri = URI.create(baseUrl.replaceAll("/+$", "")
                + "/chat/completions");
        HttpRequest request = HttpRequest.newBuilder(uri)
                .header("Authorization", "Bearer " + apiKey)
                .header("Content-Type", "application/json")
                .timeout(Duration.ofSeconds(60))
                .POST(HttpRequest.BodyPublishers.ofString(
                        body, StandardCharsets.UTF_8))
                .build();

        HttpResponse<String> response = http.send(
                request,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
        );
        // Đừng log response body khi lỗi: nó có thể chứa nội dung nhạy cảm.
        if (response.statusCode() != 200) {
            throw new IllegalStateException(
                    "Model Studio call failed, HTTP " + response.statusCode());
        }
        JsonNode root = json.readTree(response.body());
        JsonNode content = root.path("choices")
                .path(0).path("message").path("content");
        if (!content.isTextual()) {
            throw new IllegalStateException("Unexpected response schema");
        }
        return content.asText();
    }

    private static String requiredEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing configuration: " + name);
        }
        return value;
    }
}
```

Đây là ví dụ **non-streaming**. Với SSE, cần client và parser streaming, kiểm soát cancellation/backpressure/timeouts, đo TTFT và xử lý dữ liệu theo chunk. Trên production cần xác thực hostname đích theo **allowlist cấu hình** (không chỉ kiểm tra prefix HTTPS), giới hạn kích thước request/response, phân loại lỗi, retry/circuit breaker ở adapter và tái sử dụng `HttpClient`. Không dùng API key trong frontend browser hoặc gửi nguyên prompt/response tới logs.

## 6. Lựa chọn endpoint với PAI-EAS

### 6.1. Service invocation và gateway

EAS là nền tảng managed serving cho mô hình được triển khai: sau khi service ở trạng thái `Running`, vào PAI console → **Elastic Algorithm Service (EAS)** → service → **View Endpoint Information / Invocation Method** để lấy endpoint và token. Không tự tạo URL từ tên service, vì URL thực tế phụ thuộc gateway và phương thức truy cập.

| Cách truy cập EAS | Đường mạng | Lợi ích | Chi phí và điều kiện |
| --- | --- | --- | --- |
| **Shared gateway – Internet endpoint** | Từ client có Internet tới gateway dùng chung | PoC, kiểm tra từ laptop, tích hợp nhanh | Không nên mặc định làm endpoint production nhạy cảm; cần hạn chế quyền/địa chỉ nguồn và bảo vệ token. |
| **Shared gateway – VPC endpoint** | Truy cập nội bộ từ hệ thống cùng region có đường mạng phù hợp | Độ trễ/chi phí mạng thường tốt hơn public | Shared gateway phù hợp kiểm thử và lưu lượng thấp; kiểm tra region/VPC thực tế. |
| **Dedicated gateway – Internet/VPC** | Gateway riêng cho service/nhóm service | Ổn định, kiểm soát hơn, có allowlist tùy loại gateway | Cần tạo và trả phí gateway; network/region phải tương thích. |
| **VPC direct connection** | Client cùng VPC gọi các backend instances | Bỏ gateway, giảm overhead khi tải cao | Client phải thực hiện service discovery/load balancing; dùng **EAS SDK** để tránh tự duy trì IP instance. |
| **NLB hoặc Nacos** | Cùng VPC, phân phối qua load balancer hoặc service discovery | Tích hợp hệ thống hiện có, traffic lớn | Vận hành thêm thành phần; cấu hình security group/route cẩn thận. |

**Lưu ý security group rất dễ nhầm:** theo tài liệu EAS, khi gọi qua **shared/dedicated gateway**, security group của network gắn với EAS service **không** trực tiếp giới hạn traffic đi qua gateway; với **VPC direct, NLB, Nacos**, security group có hiệu lực với lưu lượng tương ứng. Vì vậy không thể nói “đã chọn security group nên shared public gateway tự được khóa”. Cần áp chính sách gateway, token, allowlist và TLS theo loại truy cập.

**Authentication bắt buộc:** client phải gửi `Authorization` bằng **EAS service token** đối với shared gateway theo định dạng dịch vụ quy định; không dùng Model Studio API key thay thế. Trong ví dụ gateway tiêu chuẩn, header có dạng:

```http
Authorization: <EAS_SERVICE_TOKEN>
Content-Type: application/json
```

Giá trị thật lấy từ console hoặc secret store; không commit vào repository. Nếu endpoint được cung cấp bằng HTTP nội bộ, token/payload có thể không được mã hóa ở lớp ứng dụng: chỉ dùng trong mạng tin cậy và đối chiếu lựa chọn **TLS/HTTPS** hoặc dedicated gateway phù hợp với yêu cầu bảo mật; không chuyển token qua Internet bằng HTTP plaintext. Endpoint/path đầy đủ và body JSON phụ thuộc custom model server (TensorFlow Serving, vLLM, SGLang, model tự viết...). Một endpoint `/api/predict/<service-name>` không mặc nhiên chấp nhận body `messages` hoặc OpenAI-compatible path.

### 6.2. Gọi EAS từ Java

Với **shared/dedicated gateway**, `java.net.http.HttpClient` như phần Model Studio thường đủ; thay `MODEL_STUDIO_BASE_URL` bằng **full invocation URL** của EAS, thay authentication theo token EAS và thay JSON schema theo model server. Ví dụ khung an toàn:

```java
// Khung minh họa; payload schema phụ thuộc API của model đã deploy.
String url = System.getenv("EAS_INVOKE_URL");       // Full URL từ console
String token = System.getenv("EAS_SERVICE_TOKEN");  // Secret
String payload = json.writeValueAsString(inputDto);  // Schema model yêu cầu

HttpRequest request = HttpRequest.newBuilder(URI.create(url))
        .header("Authorization", token)
        .header("Content-Type", "application/json")
        .timeout(Duration.ofSeconds(30))
        .POST(HttpRequest.BodyPublishers.ofString(payload))
        .build();
HttpResponse<String> response = http.send(
        request, HttpResponse.BodyHandlers.ofString());
// Phân loại status, xử lý schema, giữ token/payload khỏi log.
```

Đoạn trên minh họa **phần thân trong adapter** giả định đã có `json`/`inputDto`/`http`; không phải ứng dụng Java hoàn chỉnh hay API schema áp dụng cho mọi EAS deployment. Nếu dùng **VPC direct connection**, ưu tiên EAS SDK Java (ví dụ `PredictClient` theo tài liệu SDK) để hỗ trợ discovery, load balancing và retry, thay vì ghép IP backend thủ công. Khi dùng HTTP URL từ config, thêm kiểm tra allowlist host và network/permission ở tầng deployment.

### 6.3. Public hay private endpoint?

Chọn dựa trên đường mạng:

- **ECS/ACK cùng region:** ưu tiên private/VPC access, kiểm tra DNS, route, vSwitch, security group (nếu dùng direct/NLB) và loại gateway.
- **Ứng dụng ngoài Alibaba Cloud:** Internet endpoint có kiểm soát hoặc đường riêng VPN/CEN; đo latency thực, TLS, egress và data residency.
- **Khác region:** không giả định shared gateway VPC endpoint hoạt động qua liên kết liên vùng; kiểm tra hỗ trợ từng loại gateway theo tài liệu. Dedicated gateway có cơ chế liên VPC/region riêng nhưng phát sinh cấu hình và chi phí.
- **Client di động/browser:** nên gọi **backend Java** hoặc gateway API đã kiểm soát, không trao EAS token/model key cho client.

Một private endpoint không thay thế xác thực; một endpoint TLS cũng không thay thế IAM/quyền truy cập.

## 7. Chọn phương án co giãn của inference backend

| Cơ chế | Cách hoạt động | Khi nên dùng | Điểm yếu |
| --- | --- | --- | --- |
| **Replica cố định (always-on)** | Giữ `N` instance sẵn sàng | QPS ổn định, SLO p99 thấp, model load lâu | Trả phí cả khi không có request; dư tài nguyên lúc thấp điểm. |
| **Horizontal auto scaling** | Thay `N` theo QPS/CPU/GPU/queue/custom metric | Traffic biến thiên, mô hình có thể nhân bản ngang | Scale không tức thì, warm-up GPU/model và giới hạn quota/capacity. |
| **Scheduled scaling** | Tăng/giảm replica theo thời gian dự báo | Cao điểm biết trước, campaign định kỳ | Không thích nghi tốt với đột biến bất ngờ. |
| **Scale-to-zero** | Giảm xuống 0 khi nhàn rỗi rồi khởi động lại | Dev, batch/async không nhạy latency | **Cold start** và nguy cơ không đáp ứng request đầu; không hỗ trợ ở mọi chế độ gateway. |
| **Async queue scaling** | Scale worker theo backlog và thời gian chờ | Inference kéo dài, job có thể chờ | Cần queue/result store/retry/idempotency; độ trễ xếp hàng. |
| **Vertical scale/model optimization** | Chọn GPU/CPU mạnh hơn, tăng memory, giảm precision/quantization | Replica cũ thiếu VRAM, một request quá nặng, throughput thấp | Có giới hạn chi phí/card, rollback và tính tương thích model. |

**Model Studio:** backend co giãn do nền tảng quản lý; phía ứng dụng điều khiển **tốc độ gửi**, concurrency, queue và quotas. Thêm instance Java chỉ làm nhiều request được phát ra, không tự tăng TPM của model. **PAI-EAS:** có auto scaling ở service theo QPS, CPU, GPU utilization và **asynchronous queue backlog**. **ACK/KServe:** có thể dùng HPA/KEDA/Knative/KServe theo addon và phiên bản hỗ trợ; không mặc định mọi cluster ACK đã bật scale-to-zero hoặc có GPU node sẵn.

### 7.1. Phân biệt scale ngang với scale dọc

- **Scale ngang:** tăng số replica có weights giống nhau. Với stateless classification hoặc inference độc lập, thường dễ tăng throughput; với LLM GPU phải cân nhắc model weights, KV cache, VRAM và request routing.
- **Scale dọc:** tăng CPU/RAM/GPU cho mỗi replica; giúp model lớn hơn hoặc batch/concurrency cao hơn nhưng có thể cần thay loại instance và khởi động lại service.
- **Model parallelism:** với model lớn hơn VRAM của một GPU, cần tensor/pipeline parallelism hoặc nhiều GPU trong một replica. Đây **không** đồng nghĩa tăng số replica; tăng replicas sau đó còn nhân chi phí mỗi nhóm GPU.
- **Dynamic batching:** gom các request nhỏ trong thời gian chờ ngắn để tăng sử dụng GPU, nhưng tăng queue wait và có thể làm TTFT/p99 tệ hơn khi tải thấp.
- **Quantization/optimization:** giảm VRAM và tăng throughput có thể giúp ít replica hơn, đổi lại cần đánh giá suy giảm độ chính xác/chất lượng.

### 7.2. Scale-to-zero trên EAS có điều kiện

Tài liệu EAS horizontal scaling cho phép `Minimum Replicas = 0` trong **một số** loại service. Tuy nhiên, dịch vụ synchronous production có SLO thấp nên giữ ít nhất **1 replica**, vì cold start có thể từ vài chục giây đến vài phút tùy tải model/image/GPU; **dịch vụ dùng dedicated gateway không hỗ trợ min=0** theo hướng dẫn hiện hành.

**Đừng nhầm auto scaling xuống 0 với sản phẩm tính tiền theo request.** EAS public-resource pay-as-you-go thông thường vẫn tính phí thời gian tài nguyên được cấp phát trong lúc replica đang chạy, kể cả không có inference. Tài liệu EAS Serverless billing theo thời gian xử lý có giới hạn sản phẩm/edition cụ thể; không được mặc định mọi PAI-EAS custom model đều chỉ trả tiền khi gọi API.

### 7.3. Giá trị nào nên kích hoạt autoscaling?

| Model/workload | Metric khởi đầu | Metric xác nhận SLO |
| --- | --- | --- |
| CPU-bound classification | QPS/replica và CPU usage | `p95/p99`, error rate, saturation |
| GPU inference ảnh/embedding | GPU utilization, memory, QPS | p95/p99, VRAM OOM, GPU busy time |
| LLM sinh token | GPU utilization, running/queued requests, token throughput | TTFT, TPOT, output tokens/s, p99 |
| Async OCR/batch inference | Queue backlog, age of oldest job, processing time | Thời gian hoàn tất job, DLQ, retry |
| Workload theo giờ | Scheduled scaling + QPS/GPU để bắt burst | Readiness trước cao điểm và chi phí idle |

**GPU utilization cao không luôn xấu**, vì có thể cho thấy batch dùng GPU hiệu quả; nhưng nếu **queue wait và TTFT** đang tăng thì đã vượt mục tiêu. Ngược lại GPU utilization thấp vẫn có thể p99 cao do CPU pre-processing, serialization, storage I/O hoặc một model đơn luồng.

## 8. Tính sơ bộ số replica từ SLO và load test

### 8.1. Từ QPS an toàn cho mỗi replica

Không dùng QPS cực đại ở mức bắt đầu lỗi làm công suất thiết kế. Trước hết **load test một replica** với dữ liệu đại diện, các độ dài input/output thực, warm-up đầy đủ và cùng tài nguyên CPU/GPU dự kiến.

Giả sử kết quả test:

- Một replica đạt **18 QPS** tại ngưỡng p95 chấp nhận được trong một khoảng đo ổn định.
- Để giữ headroom cho jitter và biến động, chỉ thiết kế sử dụng **70% công suất** đó.
- Dự kiến đỉnh traffic là **120 QPS**.

Khi đó:

```text
QPS mục tiêu mỗi replica = 18 × 70% = 12,6 QPS
Số replica tối thiểu ≈ ceil(120 / 12,6) = 10
```

Có thể chọn `min=3` hoặc `4` cho baseline đo được, `max=12` hoặc hơn để dành headroom cho đỉnh dự kiến. **Đây là công thức hoạch định ban đầu**, không phải cam kết chính xác: autoscaling cần thời gian cấp GPU, tải không đều giữa replicas, replica lỗi có thể làm công suất giảm, client có retries và độ dài tác vụ thay đổi. Thực nghiệm phải xác nhận mức `max`/warm-up có đáp ứng burst hay không.

### 8.2. Kiểm tra queueing và concurrency

Với một hệ thống ở trạng thái tương đối ổn định, **Little's Law** cho quan hệ trung bình:

```text
Concurrency trung bình ≈ QPS hoàn thành × response time trung bình (giây)
```

Ví dụ 50 QPS với thời gian trung bình 0,4 giây → xấp xỉ 20 request đồng thời. Với LLM cần nhìn riêng **prefill**, **decode**, KV cache, số token input/output và mức chia sẻ GPU; phép tính tổng quát trên không đủ để chọn concurrency cho vLLM/SGLang.

Đừng dùng `p99` thay cho latency trung bình trong Little's Law, và đừng cộng p95 của nhiều chặng rồi coi là p95 đầu cuối.

### 8.3. Sizing cho mô hình ngôn ngữ lớn

Đo ít nhất:

- `input_tokens`, `output_tokens` và phân phối độ dài `p50/p95`, không chỉ số request.
- **TTFT** từ lúc request gửi đến token đầu; **TPOT** cho quá trình sinh token.
- **Prefill throughput** và **decode throughput** (tokens/giây), queue wait, running/queued sequences.
- GPU compute utilization, GPU memory/VRAM (model weights + KV cache + runtime buffers), host RAM, CPU tokenization và storage I/O.
- Max context length, max concurrent requests/batch size, mức OOM/timeout, chất lượng model khi quantization.

Một GPU còn dư `20%` utilization nhưng KV cache gần hết VRAM vẫn có thể từ chối request context dài. Vì vậy **scaling bằng GPU utilization đơn độc** là chưa đủ; cần chỉ số queue, TTFT và lỗi cấp phát VRAM.

## 9. Ví dụ chính sách autoscaling cho PAI-EAS

Theo tài liệu [Horizontal auto scaling feature](https://www.alibabacloud.com/help/en/pai/enable-or-disable-the-horizontal-auto-scaling-feature), có thể vào **PAI console → EAS service → Auto Scaling → Enable/Update** hoặc dùng `eascmd`. Một chính sách mẫu cho **online CPU inference**:

```json
{
  "min": 2,
  "max": 8,
  "behavior": {
    "scaleUp": {
      "stabilizationWindowSeconds": 0
    },
    "scaleDown": {
      "stabilizationWindowSeconds": 300
    }
  },
  "scaleStrategies": [
    {
      "metricName": "qps",
      "threshold": 8
    },
    {
      "metricName": "cpu",
      "threshold": 70
    }
  ]
}
```

Các giá trị `min=2`, `max=8`, QPS 8/replica và CPU 70% là **giả định lab**. Với nhiều metrics, autoscaler EAS tính mục tiêu riêng và chọn số replica lớn nhất trong các mục tiêu. Quy tắc tính định hướng là:

```text
desiredReplicas ≈ ceil(currentReplicas × currentMetric / targetMetric)
desiredReplicas bị kẹp theo min/max và chịu chính sách delay/tolerance.
```

Ví dụ đang chạy 2 replica với QPS trung bình 20/replica, mục tiêu 8/replica → đề xuất `ceil(2 × 20/8)=5` replica (trước khi xét tolerance, cooldown và khả năng cấp tài nguyên). Đây là cách **tính replica đích**, không phải bảo đảm 3 replica GPU mới sẵn sàng tức thì.

Chính sách trên dành cho service CPU synchronous; với **GPU LLM** nên xem thêm `gpu[util]` và custom/queue metrics được hỗ trợ; `queue[backlog]` áp dụng cho **asynchronous inference**, không thêm vào policy synchronous không có queue. Với QPS trung bình thấp hơn 1, tài liệu dùng tham số `qps1k` để biểu diễn số thập phân khi cấu hình bằng client.

### 9.1. Dùng `eascmd` (chỉ khi có quyền)

Ví dụ cú pháp từ tài liệu:

```bash
# Lấy region và service name thật từ PAI console.
eascmd autoscale cn-shanghai/my-inference \
  -Dmin=2 -Dmax=8 -Dstrategies.qps=8

# Hoặc lưu policy mẫu thành scaler.json rồi áp:
eascmd autoscale cn-shanghai/my-inference -s scaler.json
```

**Không áp lệnh vào production chỉ vì đã copy ví dụ.** Thực hiện theo quy trình thay đổi, kiểm tra command/version `eascmd`, quyền, quota, budget và test trên service riêng. Bản thân bước ghi policy không xác nhận replica đã scale; phải quan sát status `Scaling`, số replica ready, QPS thực tế, p99 và lỗi sau thay đổi.

### 9.2. Mua tài nguyên không đồng nghĩa có công suất ngay

Auto scaling có hai độ trễ:

1. **Decision latency:** thời gian lấy metric, vượt ngưỡng, cửa sổ quan sát và trigger.
2. **Provisioning/warm-up latency:** cấp instance/GPU, kéo image/model từ OSS/NAS, khởi động runtime, nạp weights, kiểm tra readiness.

Nếu lưu lượng tăng trong 10 giây nhưng model cần 120 giây để warm, autoscaler QPS phản ứng nhanh vẫn có khoảng thời gian backend thiếu capacity. Các lựa chọn xử lý gồm giữ baseline replica lớn hơn, scheduled pre-warming trước campaign, dự trữ tài nguyên, queue/circuit breaker và giảm max input/output tokens.

## 10. Scale-to-zero, batch và async: khi nào nên dùng?

Một inference service có thời gian load model dài có thể không phù hợp với real-time request đầu tiên nếu replica giảm về 0. Nên phân theo tính chất yêu cầu:

| Kịch bản | Mục tiêu | Gợi ý |
| --- | --- | --- |
| Chat realtime, TTFT dưới ngưỡng SLO | Đáp nhanh kể cả lúc ít người dùng | Giữ `min >= 1`, thường nhiều hơn một replica để giảm rủi ro mất sẵn sàng. |
| OCR tài liệu nền / sinh ảnh theo job | Chấp nhận chờ vài phút | Queue/async inference, worker scale theo backlog, có thể cân nhắc scale-to-zero nếu edition hỗ trợ. |
| Embedding hàng triệu dòng mỗi đêm | Hoàn tất trước giờ cắt | Batch hoặc scheduled scaling, tính tổng token/batch và chi phí. |
| Dev/test làm việc giờ hành chính | Tiết kiệm khi nhàn rỗi | Stop/delete service hoặc scale-to-zero đúng tính năng; dự trù cold start. |
| Sự kiện flash-sale dự báo trước | Bảo vệ p99 khi burst | Scheduled pre-scale + auto scale theo metric và load shedding. |

Với job async, cần các trạng thái rõ ràng `QUEUED/RUNNING/SUCCEEDED/FAILED/EXPIRED`; xác định ai sở hữu result store, timeout, retry count, dedupe key và quyền đọc kết quả. Retry không kiểm soát với job sinh nội dung có thể tăng chi phí và tạo duplicate. Đặt hạn mức thời gian/chi phí mỗi job và chính sách retention đầu vào/đầu ra.

## 11. Chính sách độ tin cậy ở client Java

### 11.1. Timeout, retry và lỗi

Một inference client nên có:

- **Connect timeout** (ví dụ 3–5 s trong cùng region) để tránh đợi DNS/TCP vô hạn.
- **Request deadline** theo SLO và đặc điểm model: classification ngắn khác LLM tạo báo cáo dài.
- **Concurrency limit** tại Java adapter, đặc biệt khi có nhiều Pod; cân nhắc tổng concurrency toàn hệ thống.
- **Retries có giới hạn** cho lỗi có thể phục hồi (`429`, `502/503`, transient network timeout) với exponential backoff/jitter, tôn trọng `Retry-After` khi được trả. Không retry `400` sai schema, `401` sai key hay `403` thiếu quyền.
- **Circuit breaker** và fail-fast khi downstream bão hòa, để không dồn hàng chờ request đến khi quá hạn.
- **Graceful cancellation** cho streaming; đóng kết nối và ngừng gửi khi client ngắt kết nối.
- **Idempotency/job ID** cho request có side effect hoặc kết quả được ghi vào database, vì retry có thể làm hệ thống tạo nhiều bản ghi hoặc tính phí nhiều lần.

Ví dụ timeout:

```text
SLO API người dùng: 3.000 ms
   ↳ budget route/security/serialization: 300 ms
   ↳ budget model call + queue + network: 2.400 ms
   ↳ headroom: 300 ms

Model cần >2.400 ms khi output dài?
   → Giới hạn output / dùng streaming hoặc async job;
     không chỉ tăng HTTP timeout lên vô hạn.
```

**Retry không chữa được quá tải** nếu client tiếp tục gửi nhanh hơn capacity của model. Với burst kéo dài, cần giảm tốc, điều chỉnh quota/capacity, queue hoặc trả lỗi có thể hiểu được cho người dùng.

### 11.2. Versioning, canary và readiness

Đầu vào/đầu ra phải có schema version hoặc API version; pin model snapshot khi cần tái lập, vì alias model được cập nhật có thể thay đổi hành vi/chất lượng. Khi nâng model:

1. Đo chất lượng trên bộ dữ liệu kiểm thử offline, kiểm tra regression và bias/quality theo tiêu chí nghiệp vụ.
2. Deploy phiên bản mới song song; warm weights, kiểm tra health/readiness.
3. Chuyển phần nhỏ traffic qua canary hoặc routing policy phù hợp, so sánh `p99`, TTFT, token cost, error và chất lượng.
4. Chỉ tăng traffic nếu đạt tiêu chí; có rollback endpoint/version khi xuất hiện regression.

Không route vào replica chỉ vì process đã mở port: model có thể chưa load xong. Readiness probe nên xác nhận inference runtime đã sẵn sàng, nhưng không chạy phép suy luận quá nặng trên mỗi probe.

## 12. Bảo mật và vị trí dữ liệu

- **Credentials:** Model Studio API key khác EAS token. Dùng secret store/Kubernetes Secret có kiểm soát, RAM/permission tối thiểu, rotation, audit; không ghi key/token vào Git, log, trace, URL hoặc frontend.
- **Transport:** ưu tiên HTTPS/TLS và xác minh hostname/certificate. Khi EAS shared gateway chỉ cung cấp HTTP trên mạng nội bộ, đánh giá rủi ro, hạn chế network và chọn gateway/đường truy cập đáp ứng tiêu chuẩn bảo mật. Tránh truyền dữ liệu nhạy cảm trên public plaintext.
- **Network:** kết hợp VPC, security group, NLB/dedicated gateway allowlist, API Gateway/WAF khi cần. Quy tắc security group của EAS **khác nhau theo đường gọi gateway/direct**.
- **Data residency:** chọn region và inference deployment scope theo loại dữ liệu. Kiểm tra có log/training retention hay dịch vụ phụ trợ nào tiếp nhận input/output.
- **Data minimization:** lọc PII, secrets trong prompt, file và model output; kiểm tra injection/malicious content theo mô hình đe dọa. Tránh log prompt/embedding/vector chứa dữ liệu cá nhân khi không cần.
- **Access boundaries:** dùng service-to-service authentication và workload identity nếu có, mạng private, RBAC cho PAI/ACK, tách dev/staging/prod và quota/cost accounting.
- **Output validation:** kết quả do model sinh là dữ liệu **không đáng tin cậy** cho hành động có hậu quả lớn; xác thực schema, giới hạn quyền action/tool và có kiểm soát nghiệp vụ khi ghi dữ liệu hoặc gọi hệ thống ngoài.

## 13. Quan sát và vận hành inference

Theo dõi metric theo **service, model, version, region, route** có cardinality thấp. Tránh dùng `requestId`, `userId`, prompt hash hay raw model output làm metric labels.

| Nhóm | Metric | Dấu hiệu cần phân tích |
| --- | --- | --- |
| API experience | p50/p95/p99 latency, success/error rate, timeout, 429 | Có đạt SLO của client hay không? |
| LLM experience | TTFT, TPOT, tokens/sec, input/output tokens | Có chậm vì prefill/context lớn hay decode/queue? |
| Capacity | QPS per replica, in-flight requests, queue length/age | Số replica đủ cho burst và tuổi job? |
| Compute | GPU util, GPU memory/VRAM, CPU, RAM, disk I/O | GPU OOM/CPU preprocessing/model load bottleneck? |
| Autoscaling | desired/ready replicas, scale events, provisioning duration | Scale trigger có đúng lúc; replica mới sẵn sàng trước khi SLO hỏng? |
| Model lifecycle | cold start, readiness, deployment failures, rollout version | Nạp weights, init, failover và khả năng rollback? |
| Cost | token usage/model, GPU instance-minutes, gateway, OSS/NAS, network | Cost per 1.000 successful inferences hoặc cost per 1 triệu token? |
| Data quality | invalid output/schema, hallucination rate theo benchmark, drift | Model đúng nghiệp vụ không, dù latency thấp? |

**Không lấy trung bình p99 từng replica** làm p99 toàn service. Hãy dùng histogram hoặc công cụ percentiles có khả năng tổng hợp đúng theo số mẫu; so sánh cùng data distribution và cùng mốc tải.

Trong PAI-EAS có thể dùng service dashboard, monitoring/alerts và tính năng [stress testing](https://www.alibabacloud.com/help/en/pai/automatic-service-stress-testing). Với LLM, bài test hiện hỗ trợ TTFT, TPOT và tokens/sec; với general inference dùng QPS/RT. Nếu dùng ACK/KServe, tích hợp Managed Service for Prometheus, ARMS và SLS; nếu dùng Model Studio, khai thác usage/rate limit/monitoring do service cung cấp rồi ghép với Java client metrics.

### Chẩn đoán lỗi nhanh

| Dấu hiệu | Nguyên nhân khả dĩ | Bằng chứng nên kiểm tra |
| --- | --- | --- |
| `401/403` từ Model Studio | Sai region/base URL–API key/plan, scope model hoặc quyền | Base URL, region, loại key, workspace, model ID; không log key. |
| `429` từ Model Studio | RPM/TPM/RPS/TPS, burst hoặc nền tảng bảo vệ capacity | Rate limits theo model/account, token usage, queued calls, mã lỗi thực. |
| `401` từ EAS | Token EAS sai/thiếu | Header, loại gateway, endpoint/token từ console. |
| `404` từ EAS | Thiếu path operation hoặc sai service/model API | Full URL từ console và API contract của model server. |
| `502/503`/timeout tại EAS | Replica không ready, model load, gateway/backend hoặc quá tải | Service state, ready replicas, logs, CPU/GPU/queue, scale events. |
| TTFT cao nhưng TPOT bình thường | Queue wait, prefill/context lớn, cold start | Queue wait, input tokens, replica readiness, GPU prefill metrics. |
| TPOT cao và GPU/VRAM bão hòa | Decode throughput/competition, KV cache, batch | GPU memory, running requests, output tokens/s, OOM errors. |
| GPU util thấp nhưng p99 cao | CPU preprocessing, network/OSS load, batching wait, serialization | CPU/IO profile, network RTT, model load, client traces. |
| Autoscaler tăng desired nhưng ready chưa tăng | Hết quota/GPU inventory, kéo image/model lâu, readiness fail | Scheduling events, error, scale/provisioning duration, account quota. |
| Chi phí cao khi QPS thấp | Always-on replicas, không stop EAS public resources, gateway phí cố định | Billing EAS, thời gian resource provisioned, replica min và idle ratio. |

## 14. So sánh chi phí và công suất

### 14.1. Model Studio: chi phí theo model/usage

Tính sơ bộ từ số lượt gọi và token:

```text
Chi phí model API (khái quát)
  = input_tokens × giá đầu vào theo model
  + output_tokens × giá đầu ra theo model
  + các khoản phát sinh theo modality/batch/caching nếu dịch vụ áp dụng
```

Không dùng một đơn giá chung cho mọi model: giá thay đổi theo model, region, input/output length, cached tokens và tính năng. Tài khoản có thể vẫn gặp quota/RPM/TPM dù ngân sách còn. Lập cảnh báo chi phí/quota và cap số tokens trên request.

### 14.2. PAI-EAS: chi phí tài nguyên và hạ tầng

Đối với EAS trả theo tài nguyên:

```text
Chi phí EAS ước tính
  ≈ Σ(replica_count_theo_thời_gian × giá instance × thời_gian)
  + chi phí gateway dedicated
  + disk/OSS/NAS và network (nếu phát sinh)
  + chi phí tài nguyên dedicated/subscription theo hợp đồng
```

Ví dụ **minh họa không phải giá Alibaba Cloud**:

| Phương án | Giả định | Ước tính giờ tài nguyên/ngày |
| --- | --- | ---: |
| Fixed 4 replica | 4 replica chạy 24 giờ | 96 instance-hours |
| Min 2 + peak 8 | 2 replica trong 20 giờ, 8 replica trong 4 giờ | 72 instance-hours |
| Scale-to-zero (nếu hỗ trợ) | 0 replica trong 18 giờ, 4 replica trong 6 giờ | 24 instance-hours |

Chỉ tính instance-hours ở trên, **chưa** tính phí gateway, disk, việc cấp phát, warm-up, sự thiếu hụt công suất, overhead/efficiency, chính sách min=0 hoặc yêu cầu sẵn sàng của SLO. Số tiền thật phải lấy từ [EAS billing](https://www.alibabacloud.com/help/en/pai/product-overview/billing-of-eas) và invoice, vì public/dedicated resources và serverless variant có quy tắc khác nhau.

Với workload baseline lớn, EAS dedicated/subscription có thể tối ưu giá; nếu có traffic burst, [elastic resource pool](https://www.alibabacloud.com/help/en/pai/elastic-resource-pool) có thể cho dedicated resources ưu tiên trước, rồi overflow sang pay-as-you-go public khi thiếu capacity. Cần xem quota, inventory và cấu hình resource type, không cho rằng burst luôn tự được cấp đủ GPU.

### 14.3. ACK/KServe: chi phí sở hữu giải pháp

Tính node/GPU reservations, phần idle, cluster management, OSS/NAS/PVC, ingress/NLB, monitoring và công vận hành. GPU utilization thấp kéo dài có thể do batch nhỏ hoặc model quá nhỏ; thử batching, nhiều model trên cùng GPU (nếu kiểm soát resource isolation), quantization hoặc chọn instance nhỏ hơn trước khi mở rộng.

## 15. Quy trình chọn giải pháp cho dự án

### Bước 1 — Ghi rõ workload và ràng buộc

Lập **hợp đồng inference** gồm: loại model, size, input/output schema, số tokens/request hoặc dữ liệu ảnh, peak QPS/concurrency, p95/p99/TTFT, error budget, data residency, thời gian giữ dữ liệu, budget tháng, RTO/RPO và đội chịu trách nhiệm vận hành.

### Bước 2 — So sánh phương án theo cùng bộ dữ liệu

Thử Model Studio nếu model sẵn có đáp ứng chất lượng. Thử PAI-EAS với model artifact và serving engine tương đương. Nếu dùng ACK/KServe, đo thêm chi phí vận hành/khả năng scale cùng SLO. Chạy load test với cùng dataset và thời gian warm-up; không so model 1B với model 70B rồi kết luận bản nào có “hạ tầng tốt hơn” chỉ từ QPS.

### Bước 3 — Chọn endpoint/network thực

Xác minh DNS, TLS, region, gateway/path, auth, IAM và giới hạn payload. Từ ECS/ACK kiểm tra kết nối ở **đúng mạng deploy**, không dùng kết quả curl trên laptop ngoài VPC để kết luận private endpoint hoạt động.

### Bước 4 — Xây policy co giãn

Chọn min/max replicas, QPS/GPU/CPU/queue threshold, scale-in/out delay, warm-up, reserved capacity. Với Model Studio, chọn traffic shaping, request/token budgets và quota thay vì cấu hình EAS autoscaler. Với KServe, kiểm tra addon/serverless mode thực sự đã sẵn có.

### Bước 5 — Test và rollback

Thử tải ổn định, burst, low traffic/cold start, failure, long context/large payload, provider 429, invalid token, timeout, rollout new model. Đặt alert khi SLO xấu đi hoặc chi phí tăng; giữ khả năng rollback model/endpoint nếu canary không đạt.

## 16. Bài thực hành

### Bài A — Chọn endpoint cho ứng dụng Java

**Tình huống:** cần chat AI trong cổng hỗ trợ khách hàng. Yêu cầu p95 TTFT dưới ngưỡng nhóm tự xác định, không được để API key ở frontend.

1. Chọn region phù hợp nhu cầu dữ liệu, tạo workspace/key Model Studio theo quyền được cấp và xác nhận model được hỗ trợ tại region.
2. Dùng `ModelStudioClient` với secret giả/thật được quản lý qua runtime, không commit key vào Git.
3. Chạy ba mẫu prompt ngắn/vừa/dài qua backend Java; ghi status, total latency, TTFT nếu streaming và token usage (không ghi nội dung nhạy cảm).
4. Tạo lưu lượng tăng dần với công cụ kiểm thử được phép; quan sát `429`, RPM/TPM, p95 và chi phí ước tính.
5. Trình bày vì sao tạo thêm Pod Java không giúp khi quota Model Studio đã bị giới hạn.

### Bài B — Thử PAI-EAS endpoint

**Tình huống:** cần triển khai mô hình classification custom cho ứng dụng trên ACK. Dùng model nhỏ/instance CPU trong tài khoản test để hạn chế chi phí.

1. Tạo service EAS bằng model hoặc image được phép; đợi trạng thái `Running`, ghi rõ model version và resource spec.
2. Lấy **public/shared** và **VPC/shared** endpoint từ console (nếu có), kiểm tra đúng full invocation path và service token.
3. Từ Pod trong ACK cùng region, gửi request mẫu schema đã xác minh; quan sát status, p95 latency và lượt request thành công.
4. Thử gọi sai token, sai path để phân biệt `401` và `404` (môi trường test, không log credentials).
5. Với service test phù hợp, bật min=2, max=4 và ngưỡng QPS thấp có chủ đích; chạy load test để thấy desired/ready replicas và scale-in delay.
6. Dừng hoặc xóa service test sau khi hoàn thành để tránh phí instance nhàn rỗi; kiểm tra Billing của EAS và tài nguyên phụ trợ.

### Bài C — So sánh policy scaling

Từ kết quả load test một replica, giả sử đạt 15 QPS ở p95 yêu cầu. Thiết kế ba chính sách: **fixed**, **autoscale min>0**, **async scale-to-zero** (chỉ nếu hệ thống hỗ trợ). Với peak 75 QPS và hệ số sử dụng mục tiêu 0,7:

```text
QPS thiết kế/replica = 15 × 0,7 = 10,5 QPS
Replica tối thiểu tại peak = ceil(75 / 10,5) = 8
```

Lập bảng min/max, thời gian khởi động model, chi phí instance-hours, p99 khi burst và khả năng đáp ứng sau một replica bị lỗi. Giải thích tại sao một policy `max=8` có thể đủ cho tải lý thuyết nhưng thiếu dự phòng khi phải rollout/khởi động lại GPU.

### Bài D — Chẩn đoán bottleneck

1. Tạo input dài hơn bình thường nhưng không có dữ liệu nhạy cảm; đo TTFT, TPOT và token throughput.
2. Tăng đồng thời request trong phạm vi tài khoản test; quan sát queue wait, GPU memory, `429`/`503` và timeouts.
3. Xác định một nguyên nhân làm p99 tăng: quota model API, CPU preprocessing, model queue hay thiếu VRAM; dựa trên **ít nhất hai nguồn số liệu**.
4. Thử một thay đổi (giảm output tokens, tăng replica, cải thiện batching hoặc queue) rồi đo lại với cùng workload.

### Tiêu chí nghiệm thu

- [ ] Chọn phương án Model Studio/PAI-EAS/ACK có lập luận theo model, dữ liệu, SLO, chi phí và khả năng vận hành.
- [ ] Endpoint có region, path, protocol, mạng, credential và TLS phù hợp; không đưa secret ra frontend/log.
- [ ] Phân biệt Model Studio quota/RPM/TPM với replica autoscaling của EAS/ACK.
- [ ] Tính được số replica ban đầu bằng QPS đo được và headroom, có kế hoạch capacity khi burst/cold start.
- [ ] Đọc được p95/p99, TTFT/TPOT, queue, ready replicas, GPU memory và error rate; có load test thực tế.
- [ ] Giải thích được scale-to-zero không phù hợp với nhiều ứng dụng realtime, và không đồng nhất với serverless billing.
- [ ] Có retry/backpressure/idempotency theo loại tác vụ, canary/rollback và alert chi phí.
- [ ] Dọn tài nguyên lab và xác nhận các khoản có thể tiếp tục bị tính phí.

## 17. Câu hỏi tự kiểm tra

1. Hai ứng dụng Java cùng gọi một Model Studio model nhưng dùng hai API key khác nhau: vì sao vẫn có thể cùng bị `429`?
2. Khi muốn chạy custom model có weights riêng và tối ưu vLLM trên GPU, nên đánh giá PAI-EAS hay Model Studio trước? Cần đo những gì?
3. EAS shared gateway và VPC direct connection khác nhau thế nào về routing, chi phí cấu hình và security group?
4. Vì sao một GPU sử dụng 55% vẫn có thể làm request context dài thất bại vì VRAM?
5. Một replica đạt 20 QPS trong stress test nhưng p99 xấu ở 20 QPS. Có nên chọn threshold 20 QPS để scale không?
6. Có 100 QPS peak, mỗi replica phục vụ an toàn 12,5 QPS. Cần tối thiểu bao nhiêu replica trước khi thêm dự phòng?
7. Tại sao scale-to-zero có thể làm time-to-first-token không đáp ứng SLO dù chi phí khi idle thấp?
8. Vì sao pay-as-you-go EAS đang chạy 2 replica vẫn có thể có phí khi không nhận request nào?
9. `TTFT` và `TPOT` phân biệt điều gì? Đâu là tín hiệu giúp phân biệt queue/prefill chậm với decode chậm?
10. Nếu tăng số Pod Spring Boot mà tỷ lệ lỗi `429` không giảm, hướng điều tra tiếp theo là gì?
11. Khi dùng EAS qua public/shared gateway, vì sao chỉ gắn security group cho instance chưa đủ giới hạn mọi luồng?
12. Trong roll-out model mới, làm thế nào để xác nhận chất lượng đầu ra và độ trễ không hồi quy trước khi chuyển toàn bộ traffic?

## 18. Tài liệu tham khảo

Tài liệu chính thức được đối chiếu đến **tháng 11/2026**. Nên kiểm tra lại trang theo region/edition vì giá, quota, model list và tính năng thay đổi:

1. Alibaba Cloud Model Studio, [Base URL overview](https://www.alibabacloud.com/help/en/model-studio/base-url) — workspace-dedicated/legacy/trial endpoints, khác biệt vùng và billing plan.
2. Alibaba Cloud Model Studio, [Regions and service deployment scopes](https://www.alibabacloud.com/help/en/model-studio/regions) — nơi lưu và thực thi inference, model/region availability.
3. Alibaba Cloud Model Studio, [OpenAI compatible — Chat](https://www.alibabacloud.com/help/en/model-studio/compatibility-of-openai-with-dashscope) — REST/OpenAI-compatible schema và model IDs.
4. Alibaba Cloud Model Studio, [Rate limiting](https://www.alibabacloud.com/help/en/model-studio/rate-limit) — RPM, TPM, giới hạn theo giây, dynamic/static throttling và `429`.
5. Alibaba Cloud PAI, [EAS overview](https://www.alibabacloud.com/help/en/pai/overview-2) — managed inference, GPU/CPU, monitoring, scaling và deployment.
6. Alibaba Cloud PAI, [Deploy and call a model service on EAS](https://www.alibabacloud.com/help/en/pai/product-overview/eas-quick-start) — triển khai thử và lấy endpoint/token.
7. Alibaba Cloud PAI, [Overview of invocation methods](https://www.alibabacloud.com/help/en/pai/methods-for-calling-services/) — shared/dedicated gateway, VPC direct, NLB/Nacos và gRPC.
8. Alibaba Cloud PAI, [Invoke through shared gateway](https://www.alibabacloud.com/help/en/pai/call-via-shared-gateway-public-network-intranet) — public/VPC addresses, token và full request path.
9. Alibaba Cloud PAI, [EAS client SDK](https://www.alibabacloud.com/help/en/pai/sdks/) — Java SDK cho direct connection/discovery.
10. Alibaba Cloud PAI, [Horizontal auto scaling](https://www.alibabacloud.com/help/en/pai/enable-or-disable-the-horizontal-auto-scaling-feature) — min/max, QPS/CPU/GPU/queue, delay, scale-to-zero.
11. Alibaba Cloud PAI, [Asynchronous inference](https://www.alibabacloud.com/help/en/pai/queue-service-and-asynchronous-inference) — queue service và scale theo backlog.
12. Alibaba Cloud PAI, [Service stress testing](https://www.alibabacloud.com/help/en/pai/automatic-service-stress-testing) — QPS/RT và TTFT/TPOT/tokens per second.
13. Alibaba Cloud PAI, [EAS billing](https://www.alibabacloud.com/help/en/pai/product-overview/billing-of-eas) — resource duration, subscription và giới hạn serverless billing.
14. Alibaba Cloud PAI, [Elastic resource pool](https://www.alibabacloud.com/help/en/pai/elastic-resource-pool) — dedicated baseline và burst sang public resources.
15. Alibaba Cloud ACK, [Deploy KServe model inference in serverless mode](https://www.alibabacloud.com/help/en/ack/cloud-native-ai-suite/user-guide/deploy-kserve-model-inference-service) — KServe, Knative/ASM prerequisites và scale-to-zero.
