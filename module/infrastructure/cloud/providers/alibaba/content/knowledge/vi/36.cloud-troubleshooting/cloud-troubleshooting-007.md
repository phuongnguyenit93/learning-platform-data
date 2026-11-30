# Java SDK gặp throttling, timeout hoặc lỗi endpoint trên Alibaba Cloud

## 1. Bối cảnh: cùng một lệnh API nhưng ba kiểu lỗi rất khác nhau

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học xây dựng và vận hành ứng dụng trên Alibaba Cloud, từ tài khoản, phân quyền, VPC, ECS, OSS và cơ sở dữ liệu đến container, serverless, tích hợp sự kiện, bảo mật, giám sát và chi phí. Khi ứng dụng Spring Boot dùng **Alibaba Cloud Java SDK** để gọi ECS, OSS, RDS hoặc dịch vụ khác, một lỗi có vẻ giống nhau ở giao diện người dùng có thể xuất phát từ ba tầng hoàn toàn khác:

1. **Throttling:** API đã nhận đủ lưu lượng trong phạm vi giới hạn; nhà cung cấp từ chối hoặc yêu cầu giảm tần suất.
2. **Timeout:** client không hoàn tất một giai đoạn mạng hay chờ phản hồi trong thời gian được cấu hình; chưa chắc server chưa thực hiện thao tác.
3. **Endpoint error:** gọi nhầm service/region/địa chỉ mạng, DNS hoặc đường kết nối không hỗ trợ; yêu cầu có thể chưa tới API đích.

Ví dụ, một ứng dụng Java tạo ECS cho các môi trường thực hành. Giờ cao điểm, 30 worker cùng gọi **RunInstances**. Một phần yêu cầu trả **Throttling**, một phần **Read timed out**, trong khi một nhóm Pod ACK nhận **InvalidOperation.NotSupportedEndpoint**. Tăng mọi timeout lên 60 giây hay retry mọi exception không giải quyết được cả ba vấn đề, thậm chí còn tạo chi phí và instance trùng.

Mục tiêu sau bài học:

- Đọc được **error code, HTTP status, RequestId, exception chain** mà không lộ credential.
- Phân biệt giới hạn tốc độ API với quota tài nguyên, lỗi quyền và lỗi dịch vụ tạm thời.
- Cấu hình **connectTimeout, readTimeout, RuntimeOptions, retry** đúng cho Java SDK V2.
- Xác minh **endpoint, region, VPC/public network, DNS, TLS, proxy và routing**.
- Thiết kế **rate limiting, exponential backoff, jitter, idempotency** và deadline tổng.
- Tạo runbook, dashboard, test lỗi và phương án escalation có thể tái lập.

Ví dụ code tập trung vào **Alibaba Cloud SDK V2.0 for Java** với hệ sinh thái **Tea / Darabonba OpenAPI**. Không áp dụng nguyên xi tên class và cách cấu hình cho **Classic Java SDK V1** hoặc **Java asynchronous SDK** mới; mỗi dòng SDK có API, default và exception model riêng. Luôn đối chiếu Maven coordinates, phiên bản và API operation của service thực tế.

## 2. Bản đồ tầng lỗi trước khi sửa cấu hình

### 2.1. Hành trình một lần gọi OpenAPI

~~~mermaid
flowchart LR
    A["Spring Boot service"] --> B["Alibaba Cloud Java SDK"]
    B --> C["Credential provider + signing"]
    C --> D["Endpoint resolution + DNS"]
    D --> E["Proxy / VPC routing / NAT"]
    E --> F["TCP + TLS"]
    F --> G["Alibaba Cloud OpenAPI gateway"]
    G --> H["Service API: ECS / RDS / OSS ..."]
    H --> I["Response: status / code / RequestId"]
    I --> B
~~~

Mỗi tầng có thể làm lời gọi thất bại:

| Tầng | Triệu chứng | Câu hỏi đầu tiên |
| --- | --- | --- |
| Dependency/SDK | NoSuchMethodError, ClassNotFoundException | Có trộn SDK V1, V2 hoặc lệch phiên bản Tea? |
| Credential | CredentialException, token hết hạn | SDK lấy danh tính từ nguồn nào? |
| Region/endpoint | Host sai, API not found, NotSupportedEndpoint | Đúng product, region, public/VPC endpoint chưa? |
| DNS | UnknownHostException | Pod/ECS phân giải được hostname không? |
| TCP/routing | Connect timed out, No route to host | Có egress/NAT/security group/ACL/network policy? |
| TLS/proxy | SSLHandshakeException, certificate error | Truststore, hostname, CA, proxy interception đúng không? |
| API gateway/service | Throttling, 400, 403, 404, 5xx | Error code và RequestId cụ thể là gì? |
| Ứng dụng | Chờ thread pool, retry storm, sai request params | Có quá nhiều call, hết connection hoặc deadline? |

**Không suy nguyên nhân chỉ từ HTTP status.** Một lỗi 404 có thể là resource không tồn tại, API operation không đúng hoặc endpoint/region sai. Một HTTP 403 có thể là thiếu RAM permission hoặc policy sản phẩm; không nhất thiết lỗi mạng. Với request chưa nhận được response, thường chưa có RequestId đáng tin từ server.

### 2.2. Quy trình phân loại trong vài phút đầu

~~~mermaid
flowchart TD
    E["Java SDK call thất bại"] --> L["Ghi timestamp, operation,\nregion, endpoint, code,\nRequestId, latency"]
    L --> T{"Có HTTP response và API code?"}
    T -->|Có| C{"Phân loại code"}
    C -->|Throttling / 429 theo API| Q["Giảm tốc độ + backoff + queue"]
    C -->|Auth / InvalidParameter| V["Kiểm tra RAM / request"]
    C -->|Endpoint / region| R["Sửa host, region, service support"]
    C -->|5xx tạm thời| S["Retry có hạn + trạng thái operation"]
    T -->|Không| N{"Lỗi xảy ra ở đâu?"}
    N -->|DNS/TLS/connect| P["Kiểm tra mạng, proxy, truststore"]
    N -->|Read timeout| U["Kiểm tra latency, server status,\nidempotency, deadline"]
    Q --> Z["Đo lại và xác minh"]
    V --> Z
    R --> Z
    S --> Z
    P --> Z
    U --> Z
~~~

Trước khi sửa code, lấy mẫu **một request lỗi điển hình** và **một request thành công cùng API/region** để đối chiếu. Điều này giúp phát hiện khác biệt về host, identity, thời điểm, request frequency và môi trường chạy.

## 3. Chẩn đoán lỗi bằng exception, error code và RequestId

### 3.1. Hai nhóm exception quan trọng của Java SDK V2

Theo tài liệu Alibaba Cloud SDK V2:

- **TeaException**: biểu thị lỗi nghiệp vụ/API có thông tin như **code, message, data**, và có thể lấy **RequestId** từ exception/response.
- **TeaUnretryableException**: thường biểu thị lỗi mạng sau khi cơ chế retry đã cạn hoặc không thể hoàn tất; có thể truy cập thông tin request cuối qua **getLastRequest** khi cần phân tích nội bộ.

Các lỗi Java nền như **UnknownHostException**, **SocketTimeoutException**, **SSLHandshakeException** có thể nằm trong cause chain. Một SDK exception không tự chứng minh nguyên nhân cuối; phải kiểm tra chi tiết liên quan.

Đặc biệt **getLastRequest** có thể chứa URL, headers hoặc dữ liệu request nhạy cảm. Trong production chỉ ghi các trường cần thiết đã được **redact**, không serialize nguyên request và exception data ra log tập trung một cách tùy tiện.

### 3.2. Những trường nên ghi khi một call thất bại

| Field | Ví dụ minh họa | Ý nghĩa |
| --- | --- | --- |
| service | ECS | API thuộc dịch vụ nào |
| operation | DescribeInstances | Biết quy tắc rate limit riêng |
| region_id | cn-hangzhou | Xác định vùng tài nguyên |
| endpoint_host | ECS host đã xác minh | Phân biệt public/VPC và sai host |
| sdk_family/version | V2 + version từ dependency tree | Phát hiện khác biệt hành vi |
| request_id | ID trả từ OpenAPI nếu có | Truy vết trên OpenAPI Troubleshoot |
| error_code | Throttling hoặc mã cụ thể | Phân loại theo tài liệu API |
| http_status | 4xx/5xx nếu có | Tín hiệu bổ sung |
| exception_type | TeaException, SocketTimeoutException... | Phân biệt tầng lỗi |
| attempt_count | 1, 2, 3... | Phát hiện retry storm |
| duration_ms | 12250 | Xem timeout hoặc service latency |
| business_correlation_id | ID nội bộ không nhạy cảm | Liên kết với thao tác nghiệp vụ |

**Không log:** AccessKey Secret, security token, Authorization, cookie, raw password, full signed URL, private keys, dữ liệu cá nhân hoặc payload đầy đủ. Mask resource IDs và account identifiers khi gửi qua kênh hỗ trợ không được phép.

### 3.3. Code Java V2 minh họa xử lý exception

Đoạn sau dùng **DescribeRegions** của ECS, được chọn vì là operation đọc. Đội dự án cần khai báo dependency của ECS V2, Darabonba OpenAPI, Tea Util và credentials với các phiên bản tương thích từ tài liệu chính thức. Không chạy trên account thiếu quyền hoặc dùng Maven artifact version suy đoán.

~~~java
import com.aliyun.ecs20140526.Client;
import com.aliyun.ecs20140526.models.DescribeRegionsRequest;
import com.aliyun.tea.TeaException;
import com.aliyun.tea.TeaUnretryableException;
import com.aliyun.teaopenapi.models.Config;
import com.aliyun.teautil.models.RuntimeOptions;

public class EcsSdkDiagnostic {
    public static void main(String[] args) throws Exception {
        // Credentials từ default provider chain:
        // ECS RAM Role, OIDC, profile hoặc nguồn được phê duyệt.
        Config config = new Config()
                .setCredential(new com.aliyun.credentials.Client())
                .setRegionId("cn-hangzhou");

        config.setConnectTimeout(5000);
        config.setReadTimeout(10000);
        Client client = new Client(config);

        RuntimeOptions runtime = new RuntimeOptions();
        runtime.connectTimeout = 5000; // milliseconds
        runtime.readTimeout = 12000;   // milliseconds
        runtime.autoretry = false;      // kiểm tra lỗi trước khi bật retry

        try {
            client.describeRegionsWithOptions(
                    new DescribeRegionsRequest(), runtime);
            System.out.println("DescribeRegions succeeded");
        } catch (TeaUnretryableException e) {
            System.err.println("Network/SDK failure: "
                    + e.getClass().getSimpleName());
            // Chỉ log metadata an toàn; KHÔNG in nguyên getLastRequest().
            throw e;
        } catch (TeaException e) {
            System.err.println("OpenAPI code=" + e.getCode()
                    + ", requestId=" + e.getRequestId());
            // e.getData()/getMessage() có thể chứa thông tin nhạy cảm.
            throw e;
        }
    }
}
~~~

**Lưu ý:** đây là ví dụ học tập về cách gọi/quan sát SDK V2.0; cần đối chiếu version SDK, quyền đọc, endpoint và các tên package khi đưa vào dự án. Không hardcode khóa trong source. Khi xử lý trong Spring Boot, hãy chuyển lỗi thành lỗi miền nghiệp vụ phù hợp, gắn correlation ID và chỉ trả thông tin an toàn cho người dùng; không trả Java stack trace công khai.

### 3.4. Dùng RequestId để đối chiếu server-side

Khi có **RequestId**:

1. Ghi product, API operation, region, endpoint, thời điểm UTC, HTTP status và error code.
2. Vào **Alibaba Cloud OpenAPI Troubleshoot** và tra RequestId/error code theo chức năng đang hỗ trợ.
3. Đối chiếu thông tin quyền, nguyên nhân, tài nguyên và gợi ý của service.
4. Nếu phải tạo support ticket, gửi RequestId, chuỗi bước tái hiện và mô tả đã lược bỏ bí mật.
5. Với hoạt động quản trị tài nguyên, có thể đối chiếu audit từ **ActionTrail** theo quyền và tính năng được bật.

Nếu chỉ có timeout mạng trước khi nhận response, có thể **không có RequestId**. Đừng tự bịa RequestId, và đừng giả định thao tác thất bại ở server; cần kiểm tra kết quả bằng một thao tác đọc an toàn hoặc **ClientToken** khi API hỗ trợ.

## 4. Throttling: nguyên nhân và phạm vi giới hạn

### 4.1. API rate limit khác quota tạo tài nguyên

**API rate limit** giới hạn số lượt gọi trong một cửa sổ thời gian; **resource quota** giới hạn số tài nguyên hoặc lượng tài nguyên tài khoản có thể sử dụng.

Ví dụ:

- Gọi **DescribeInstances** quá thường xuyên có thể bị throttling dù account còn nhiều quota ECS.
- Gọi **RunInstances** với tốc độ hợp lý vẫn có thể thất bại vì vượt quota instance/vCPU hoặc thiếu capacity ở zone.
- Một API call có permission không hợp lệ thường trả lỗi phân quyền; giảm QPS không giúp.

Tài liệu **ECS API throttling** cập nhật tháng 6/2026 mô tả việc tính hạn mức theo **operation, region và Alibaba Cloud account**, đồng thời các lệnh từ console, RAM users, Terraform/Ansible và các nền tảng tự xây đều có thể góp vào cùng mức sử dụng.

Điều này nghĩa là 10 worker Java mỗi worker gọi 5 lần/giây không phải “mỗi worker chỉ 5 QPS”; tải thực tế của account/region/operation có thể là **50 QPS**, chưa tính công cụ khác.

### 4.2. Không tự đặt một ngưỡng QPS chung

Alibaba Cloud có thể công bố rate limits của từng sản phẩm/API tại **Quota Center > API Rate Limits**, API reference hoặc tài liệu dịch vụ. ECS có cơ chế throttling theo operation và region.

Một số hạn mức có thể thay đổi theo gói, region và thời gian. Không dùng ngưỡng giả định như “mọi ECS API đều 100 QPS” hoặc “mọi SDK bị 429 đều chờ 1 giây” mà không đọc rule của operation thực tế.

### 4.3. Các nguồn tạo burst phổ biến

| Nguyên nhân | Dấu hiệu | Cách giảm |
| --- | --- | --- |
| Polling từng instance | Describe* gọi theo vòng lặp sát nhau | Batch/list API, giảm polling, cache |
| Nhiều Pod/worker | Mỗi bản sao đều gọi cùng API | Rate limiter dùng chung, leader/scheduler |
| Retry đồng loạt | QPS tăng sau 429/5xx | Backoff + full jitter, giới hạn retry |
| Terraform/CLI/console cùng chạy | Lỗi SDK xảy ra dù traffic app không đổi | Tổng hợp usage cấp account/region |
| Cron chạy đầu phút | Throttle lặp theo chu kỳ | Stagger và queue |
| Status polling sau Create | Gọi quá sớm/quá nhiều | Event-driven hoặc polling interval hợp lý |
| Cache miss hàng loạt | Cùng lookup tài nguyên | Coalescing/single-flight, TTL |

### 4.4. Tại sao retry lập tức còn nguy hiểm?

Giả sử một operation có ngưỡng **20 request/giây** (giá trị giả định để tính toán) và 40 yêu cầu được gửi đồng thời. Nếu 20 request bị từ chối và mỗi request retry ngay thêm 3 lần, client có thể tạo thêm 60 request trong cửa sổ nghẽn, làm tỷ lệ lỗi tăng.

**Retry storm** cũng làm nghẽn thread pool, connection pool và mạng. Một hệ thống có retry ở SDK, HTTP client, service mesh và tầng ứng dụng có thể vô tình **nhân số lần thực hiện** theo tích các cấp. Cần biết chỗ nào thực sự chịu trách nhiệm retry.

## 5. Thiết kế rate limiter và retry cho throttling

### 5.1. Quy tắc phân loại lỗi trước retry

| Tình huống | Có nên retry? | Ghi chú |
| --- | --- | --- |
| Throttling theo API/code đã xác định | **Có, có điều kiện** | Backoff, jitter, deadline; kiểm tra hướng dẫn operation |
| 500/503 transient | **Có, có điều kiện** | Idempotency và kiểm tra trạng thái |
| DNS/TCP timeout thoáng qua | **Có, có giới hạn** | Có thể do egress/network chưa phục hồi |
| Read timeout với thao tác tạo tài nguyên | **Không retry mù** | Có thể server đã tạo thành công |
| InvalidParameter | **Không** | Sửa input/request |
| Forbidden.RAM, thiếu credential | **Không** | Sửa identity và policy |
| Resource quota exceeded | **Không retry liên tục** | Giảm usage/xin tăng quota |
| Endpoint/region sai | **Không** | Chọn đúng host và region |

Lấy **error code từ tài liệu product** làm tiêu chí phân loại, không chỉ kiểm tra HTTP status hoặc chuỗi message tự do. Cũng không suy ra mọi 4xx đều non-retryable: nhiều dịch vụ có response riêng cho throttling.

### 5.2. Exponential backoff với full jitter

Một công thức minh họa:

~~~text
attempt_index = 0, 1, 2, ...
cap = min(max_backoff, base_delay * 2^attempt_index)
sleep = random_between(0, cap)
~~~

Ví dụ **base_delay = 500 ms**, **max_backoff = 10 s**:

| Lần retry | Cap lý thuyết | Khoảng chờ thực với jitter |
| --- | --- | --- |
| 1 | 500 ms | 0–500 ms |
| 2 | 1.000 ms | 0–1.000 ms |
| 3 | 2.000 ms | 0–2.000 ms |
| 4 | 4.000 ms | 0–4.000 ms |

Đặt **max attempts** và **deadline tổng**: nếu một request có deadline 8 giây, không được cộng năm lần read timeout 10 giây rồi tiếp tục chờ. Khi HTTP response có header **Retry-After** có ý nghĩa và API hỗ trợ, ưu tiên sử dụng trong phạm vi deadline; không giả định mọi Alibaba Cloud API đều trả header này.

### 5.3. SDK V2 retry mặc định và cấu hình

Theo tài liệu Alibaba Cloud về SDK V2 Java:

- Cơ chế **automatic retry cho lỗi mạng** mặc định **không bật**.
- Có thể bật trên **RuntimeOptions** bằng **autoretry=true**.
- **maxAttempts** được dùng để kiểm soát số lần thử theo tài liệu của phiên bản.
- SDK không tự retry các lỗi nghiệp vụ như parameter sai hoặc resource không tồn tại.

~~~java
import com.aliyun.teautil.models.RuntimeOptions;

RuntimeOptions runtime = new RuntimeOptions();
runtime.connectTimeout = 5000;  // ms
runtime.readTimeout = 10000;    // ms
runtime.autoretry = true;
runtime.maxAttempts = 3;        // xem semantics của SDK version
~~~

**Không hiểu nhầm autoretry=true là SDK tự xử lý mọi Throttling của mọi product.** Khi API trả business error code Throttling, có thể cần retry ở application level theo code/error policy đã xác minh. Tránh bật **cả SDK automatic retry và custom retry** mà không tính tổng số lần gọi.

### 5.4. Rate limiter dùng chung

Với các ứng dụng nhiều Pod:

- Dùng **token bucket** hoặc hàng đợi với quota theo **service + operation + account + region**.
- Gán ngân sách gọi API cho từng worker để không một workload chiếm hết quota.
- Đặt concurrency limit cho các API chi phí cao, không chỉ requests/second.
- Dùng batch describe operations và cache theo thời gian hợp lý.
- Đặt queue length/deadline tối đa để tránh chất đống hàng triệu công việc lỗi.
- Theo dõi các tác nhân khác dùng cùng account như cron, Terraform, SDK của dịch vụ khác.

Rate limiter in-memory của mỗi Pod **không tự tạo giới hạn toàn cluster**. Nếu mỗi Pod tự cho phép 10 QPS, 20 Pod có thể gửi tổng 200 QPS. Khi cần kiểm soát cấp account, dùng cơ chế phân phối hạn mức/tập trung hoặc phân bổ cố định có quản trị.

### 5.5. Mẫu retry logic ở mức ứng dụng

Pseudocode sau cố ý **không ràng buộc vào một SDK operation cụ thể**:

~~~text
max_attempts = 3
overall_deadline = now + 8 seconds
idempotency_key = stable_key_for_one_logical_operation

for attempt in 1..max_attempts:
    if now >= overall_deadline:
        fail_with_deadline_exceeded()

    try:
        response = call_api_with_idempotency_if_supported(
            idempotency_key,
            remaining_deadline
        )
        return response
    catch api_error:
        if api_error.is_auth_or_bad_parameters_or_wrong_endpoint:
            fail_fast()
        if api_error.is_resource_quota_exceeded:
            fail_and_open_capacity_workflow()
        if not is_allowlisted_transient_or_throttling(api_error):
            fail_and_escalate()
        if attempt == max_attempts:
            fail_with_original_context()

        sleep = jittered_exponential_backoff(attempt)
        sleep = bound_by_retry_after_and_remaining_deadline(sleep)
        wait_or_reschedule(sleep)
~~~

Trong Java synchronous servlet code, **Thread.sleep** chiếm thread; với tải cao nên dùng scheduler/queue hoặc non-blocking retry được thiết kế thích hợp. Với giao dịch cần hoàn tất nhanh, tránh retry qua cả tầng web và tầng worker; hãy trả trạng thái pending để xử lý bất đồng bộ khi an toàn.

## 6. Idempotency: điều kiện bắt buộc với thao tác ghi

### 6.1. Timeout không có nghĩa server chưa xử lý

Ví dụ:

1. Client gửi **RunInstances** lúc 10:00:00.
2. Server nhận yêu cầu, bắt đầu tạo ECS.
3. Client hết **readTimeout** lúc 10:00:10 nên không nhận được response.
4. Ứng dụng retry như một request mới lúc 10:00:11.

Nếu không có cơ chế chống lặp, có thể tạo **hai ECS instances**, phát sinh chi phí và cấu hình sai. Tương tự với tạo disk, snapshot, tài nguyên mạng hoặc các thao tác quản trị khác.

### 6.2. ClientToken cho các ECS API được hỗ trợ

Alibaba Cloud ECS hỗ trợ **ClientToken** cho một số operations như **RunInstances, CreateInstance, CreateDisk, CreateSnapshot**, tùy API reference.

Quy tắc:

- Tạo một **ClientToken duy nhất cho một thao tác logic**, không tạo mới ở mỗi lần retry cùng thao tác.
- Giữ các tham số nghiệp vụ **giống nhau** khi dùng lại token.
- Không tái sử dụng token cho một yêu cầu khác; server có thể trả **IdempotentParameterMismatch**.
- Kiểm tra giới hạn độ dài/định dạng theo operation.
- Sau timeout, ưu tiên **truy vấn trạng thái resource** nếu chưa rõ server đã thực hiện hay chưa.
- Với các API không có ClientToken, dùng reconciliation với resource IDs/tags, trạng thái workflow và khóa nghiệp vụ nội bộ.

Ví dụ mang tính cấu trúc:

~~~text
logical_job_id = "provision-dev-user-123-20261129"
client_token = stable_UUID_for_job(logical_job_id)

RunInstances:
    RegionId = region_from_configuration
    InstanceType = approved_instance_type
    Amount = 1
    ClientToken = client_token

On timeout:
    query job/resource state
    only retry same request parameters and same ClientToken
~~~

Khi chuyển từ retry sang thay thế instance type/zone vì thiếu capacity, đây có thể là **một quyết định mới**, cần xem cách dùng token theo API. Không dùng lại token cũ với tham số thay đổi rồi mong server tự tạo yêu cầu mới.

### 6.3. Asynchronous operation và polling

Một số API tạo tài nguyên trả thành công khi **request được chấp nhận**, không có nghĩa instance đã **Running** hay tất cả dependency sẵn sàng. Ví dụ **RunInstances** có thể trả instance IDs trước khi ECS chuyển tới trạng thái Running.

Workflow hợp lý:

1. Gửi lệnh tạo với idempotency key khi API hỗ trợ.
2. Lưu operation ID/instance ID.
3. Poll status bằng Describe API với khoảng cách hợp lý, không liên tục hàng chục request/giây.
4. Có timeout tổng và trạng thái **pending/failed/needs-reconciliation** rõ ràng.
5. Nếu không nhận response, tra cứu theo thông tin đã lưu và xử lý trạng thái thay vì mù quáng tạo lần nữa.

## 7. Timeout: connect, read và deadline tổng

### 7.1. Connect timeout

**Connect timeout** là khoảng thời gian chờ thiết lập kết nối TCP theo HTTP stack đang dùng. Lỗi thường liên quan:

- Security group, firewall/NACL hoặc Kubernetes network policy chặn egress.
- Không có NAT/đường public khi gọi public endpoint từ private subnet.
- Proxy sai host/port hoặc proxy không hoạt động.
- DNS trả IP không tới được từ mạng nguồn.
- Network path có packet loss hoặc quá tải.

**Connect timeout không giải quyết bằng cách tăng readTimeout**. Trước hết phải xác định client có kết nối được tới đúng host:port hay không.

### 7.2. Read timeout

**Read timeout** là khoảng chờ đọc dữ liệu từ kết nối sau khi gửi yêu cầu theo HTTP client. Nó có thể xảy ra khi:

- Service API xử lý lâu hơn mức chờ.
- Kết nối bị chậm hoặc mất gói trong lúc chờ response.
- Proxy/NAT có vấn đề hoặc connection đã cũ.
- Client bị quá tải/thiếu connection và đo latency không đúng chặng.
- Thao tác ghi đã được xử lý nhưng response không đến đúng hạn.

**Không tăng readTimeout vô hạn**. Đầu tiên đo p95/p99 và phân tích operation; chờ quá lâu có thể giữ thread/connection khiến toàn ứng dụng suy giảm. Nếu API có tính chất bất đồng bộ, gửi command rồi poll status theo tài liệu thay vì giữ một request HTTP quá lâu.

### 7.3. Default của Java SDK V2

Theo tài liệu **Timeout mechanism** cho Java SDK V2.0:

| Thuộc tính | Default được công bố | Đơn vị |
| --- | ---: | --- |
| connectTimeout | 5.000 | ms |
| readTimeout | 10.000 | ms |

Thứ tự ưu tiên cấu hình:

1. **RuntimeOptions** ở lần gọi cụ thể.
2. **Config** khi khởi tạo client.
3. **Default** của SDK.

~~~java
import com.aliyun.teaopenapi.models.Config;
import com.aliyun.teautil.models.RuntimeOptions;

Config config = new Config();
config.setConnectTimeout(5000);
config.setReadTimeout(10000);

RuntimeOptions runtime = new RuntimeOptions();
runtime.connectTimeout = 3000; // override cho request này
runtime.readTimeout = 15000;
~~~

Đoạn trên chỉ thể hiện cấu hình timeout; **chưa đủ để khởi tạo client** vì còn credential/endpoint. Các giá trị phải phù hợp service SLO và operation. **Java asynchronous SDK** có các class và default khác (ví dụ RequestConfiguration/ClientOverrideConfiguration); không áp dụng bảng này cho mọi Java SDK.

### 7.4. Deadline tổng và timeout ở nhiều lớp

Một request có thể đi qua:

~~~text
API Gateway / ingress timeout
  -> Spring Boot server timeout
    -> business workflow deadline
      -> Java SDK connect/read timeout
        -> proxy / network / OpenAPI service
~~~

Nếu business deadline là 3 giây nhưng SDK read timeout 20 giây, servlet có thể tiếp tục chờ dù client bên ngoài đã bỏ cuộc. Nếu có 3 retries và mỗi lần chờ 15 giây, tổng thời gian có thể vượt xa SLO.

Thiết kế:

- Xác định **overall deadline** cho một thao tác nghiệp vụ.
- Mỗi attempt lấy timeout không vượt **remaining deadline**.
- Tính thời gian backoff vào tổng ngân sách.
- Phân biệt user-facing synchronous flow và background operation dài.
- Không khởi động thao tác cloud tạo tài nguyên dài ngay trong đường request người dùng nếu có thể dùng queue/job status.

### 7.5. Timeout do client pool

Đôi khi lỗi có vẻ là read timeout nhưng gốc là pool/threads:

- Quá nhiều tasks cùng chờ kết nối HTTP.
- Không đóng response stream theo SDK/client API.
- HTTP keep-alive không phù hợp với idle timeout của NAT/proxy.
- Thread pool hoặc event loop bị chặn bởi retry/sleep.
- Garbage collection pause hay CPU saturation làm chậm xử lý.

Thu metric active/idle connection, pending acquisition, thread count, latency và CPU/GC theo HTTP stack thực tế. Không tạo **một SDK client mới cho mỗi request** nếu SDK/client được thiết kế cho tái sử dụng an toàn; theo hướng dẫn của phiên bản đang dùng.

## 8. Endpoint: service, region, public và VPC

### 8.1. Endpoint không phải ResourceId

Endpoint là host dùng để gọi OpenAPI của một dịch vụ. Một resource thuộc **Region A** thường phải được truy cập/điều khiển qua API endpoint hỗ trợ region đó; dùng host của region khác có thể trả resource not found, endpoint not supported hoặc lỗi routing.

Tài liệu **Configure endpoints** Java SDK V2 cập nhật **29/08/2026** nêu hai cách:

1. **Set endpoint cụ thể:** phù hợp với public hoặc VPC endpoint; được tài liệu khuyến nghị khi cần địa chỉ xác định.
2. **Set regionId:** khi không set endpoint, SDK có thể resolve endpoint của product theo region.

**Không tự ghép hostname VPC** từ region bằng một quy tắc chung. Format khác theo product; hãy lấy host từ **OpenAPI Developer Portal / service endpoint list** và cấu hình đúng cách.

### 8.2. Ví dụ Config với region

~~~java
import com.aliyun.teaopenapi.models.Config;

Config config = new Config();
config.setRegionId("cn-hangzhou");

// Với app sử dụng public endpoint, SDK V2 có thể
// resolve endpoint từ regionId nếu product hỗ trợ.
~~~

### 8.3. Ví dụ Config với endpoint chính xác

~~~java
import com.aliyun.teaopenapi.models.Config;

Config config = new Config();
config.setRegionId("cn-hangzhou");
config.setEndpoint("ecs.cn-hangzhou.aliyuncs.com");

// Nếu chọn VPC endpoint, thay giá trị bằng host VPC
// được tài liệu product công bố, KHÔNG tự đoán host.
~~~

**Endpoint thường là hostname, không phải URL đầy đủ**; khi cần giao thức HTTPS sử dụng thiết lập protocol của SDK phù hợp. Không thêm chuỗi scheme, port, path một cách tùy tiện vào field endpoint khi API chỉ yêu cầu host.

### 8.4. Lỗi điển hình do endpoint

| Tình huống | Hiện tượng có thể thấy | Cách khắc phục |
| --- | --- | --- |
| Endpoint sai product | API/action không tồn tại | Xác minh product code và API version |
| Region ID không phù hợp | InvalidOperation.NotSupportedEndpoint hoặc resource not found | Chọn đúng service endpoint/region |
| Service chưa hỗ trợ region | Operation không available | Kiểm tra supported regions |
| VPC endpoint dùng từ mạng không kết nối | Connect timeout/DNS fail | Xác minh VPC route/DNS/PrivateLink theo sản phẩm |
| Public endpoint từ private ACK/ECS không có egress | Connect timeout | NAT/egress gateway/route theo thiết kế |
| Dùng HTTP cho API yêu cầu HTTPS | SSL/security error | HTTPS, TLS certificate valid |
| Tự set host cũ | Sai API route hoặc chứng chỉ | Lấy endpoint cập nhật từ OpenAPI Portal |
| Proxy rewrite Host/SNI | TLS/404/403 bất thường | Kiểm tra proxy config và trust |

Một số API là global endpoint, một số phân theo region và một số có VPC/private endpoints. **Không áp đặt một mẫu DNS cho mọi Alibaba Cloud service**.

### 8.5. Kiểm tra endpoint trước khi sửa ứng dụng

1. Ghi **service code, operation, API version và region resource**.
2. Đối chiếu OpenAPI Portal của product và danh sách regions.
3. Xác định client sử dụng **config.endpoint** hay **config.regionId**.
4. Kiểm tra đang gọi public hay VPC hostname.
5. Từ đúng môi trường chạy (ECS host, ACK Pod, CI runner), thử DNS/TCP/TLS đến host.
6. Chỉ thay endpoint sau khi biết request đang đi nhầm đường.

Trong lỗi **Specified API is not found** hoặc **InvalidOperation.NotSupportedEndpoint**, việc tăng readTimeout/retry không giải quyết vì request gửi tới **đích không hỗ trợ operation**.

## 9. Kiểm tra DNS, TCP, TLS và proxy từ môi trường thật

### 9.1. Đừng chỉ thử từ laptop

Laptop của developer có thể ra Internet, trong khi Java app nằm ở ACK private subnet không có NAT. Vì vậy phải chạy phép thử từ **cùng pod/node/VM hoặc debug container được phép**, không chỉ từ máy cá nhân.

Ví dụ khi đã biết endpoint hợp lệ của ECS:

~~~bash
# Chỉ đọc, kiểm tra phân giải tên miền.
nslookup ecs.cn-hangzhou.aliyuncs.com

# Kiểm tra đường HTTPS/TLS. 400/403 có thể cho thấy đã tới
# service nhưng chưa gửi API request được ký.
curl -v --connect-timeout 5 --max-time 15 \
  https://ecs.cn-hangzhou.aliyuncs.com/

# Nếu OpenSSL có sẵn, xem TLS handshake/certificate chain.
openssl s_client \
  -connect ecs.cn-hangzhou.aliyuncs.com:443 \
  -servername ecs.cn-hangzhou.aliyuncs.com \
  -brief
~~~

Không đưa header Authorization, token hay signed URL thật vào câu lệnh chia sẻ qua chat/log. **curl thành công ở tầng TLS chưa xác nhận SDK API call có RAM permission hoặc signature hợp lệ**.

Với Windows:

~~~powershell
Resolve-DnsName ecs.cn-hangzhou.aliyuncs.com
Test-NetConnection ecs.cn-hangzhou.aliyuncs.com -Port 443
~~~

PowerShell command availability khác theo version/OS. Với ACK, nếu container không có DNS/curl tools, dùng một **debug Pod/container do đội vận hành phê duyệt**, tránh cài tiện ích không cần thiết vào production image.

### 9.2. Diễn giải kết quả

| Kết quả | Kết luận sơ bộ | Tiếp tục điều tra |
| --- | --- | --- |
| DNS NXDOMAIN/UnknownHost | Host sai hoặc DNS resolver không hoạt động | Endpoint, DNS configuration, CoreDNS |
| DNS OK, TCP 443 timeout | Routing/egress/firewall | VPC route, NAT, SG, NetworkPolicy, proxy |
| TCP OK, TLS certificate error | Trust/SNI/CA/proxy TLS inspection | JVM truststore, chain, clock, proxy |
| TLS OK, HTTP 400/403 khi curl trần | Đường kết nối tới API hoạt động | Request signing, credential, operation |
| SDK 403 Forbidden.RAM | API từ chối quyền | RAM policy, role, resource scope |
| SDK 404/not supported endpoint | API endpoint/region không phù hợp | Product/region/API reference |
| Chỉ lỗi dưới tải | Rate limit/pool/NAT/CPU có thể nghẽn | Metrics, QPS, retries, connection pool |

**Không dùng ping thất bại làm bằng chứng chắc chắn endpoint chết.** Nhiều dịch vụ chặn ICMP nhưng vẫn phục vụ HTTPS.

### 9.3. Java TLS và đồng hồ hệ thống

Các lỗi như **SSLHandshakeException**, **PKIX path building failed** có thể do:

- JDK truststore thiếu CA/intermediate CA cần thiết.
- Proxy doanh nghiệp thực hiện TLS inspection và dùng CA riêng.
- Hostname/SNI không khớp certificate.
- Đồng hồ máy sai làm chứng chỉ chưa hiệu lực hoặc hết hạn.
- TLS policy/cipher không tương thích bản JDK cũ.

Khắc phục bằng **truststore và certificate chain được xác thực**, JDK phù hợp, đồng bộ NTP và đúng endpoint. **Không bật ignoreSSL=true trong production** để đi vòng xác thực chứng chỉ; nó làm mất kiểm tra danh tính server và tăng nguy cơ MITM.

### 9.4. Proxy và NO_PROXY

Java SDK V2 hỗ trợ cấu hình **httpProxy, httpsProxy và noProxy** ở Config hoặc RuntimeOptions theo tài liệu SDK. Cấu hình RuntimeOptions có thể có mức ưu tiên cao hơn đối với request hiện tại.

~~~java
import com.aliyun.teautil.models.RuntimeOptions;

RuntimeOptions runtime = new RuntimeOptions();
runtime.httpsProxy = "http://proxy.example.internal:8080";
runtime.noProxy = "127.0.0.1,localhost";
~~~

**proxy.example.internal** là placeholder. Nếu proxy cần authentication, dùng secret store/cấu hình bí mật, không đặt user:password trong source hoặc log. Cần kiểm tra chính xác định dạng URL mà bản SDK và proxy hỗ trợ. Đặc biệt private/VPC endpoints có thể cần bypass proxy nếu proxy không tới mạng private; không tự đặt NO_PROXY quá rộng làm mất kiểm soát egress.

### 9.5. Đặc thù mạng ECS và ACK

Với **ECS**:

- Xem VPC route, vSwitch, security group egress, NACL và NAT gateway.
- Kiểm tra có public egress khi dùng public endpoint hay không.
- Xem DNS resolver và proxy được triển khai trên OS.
- Theo dõi SNAT ports, connection count và NAT throughput nếu lưu lượng lớn.

Với **ACK**:

- Xác định Pod, node pool, CNI và Kubernetes NetworkPolicy.
- Kiểm tra CoreDNS, service mesh/egress gateway và sidecar.
- So sánh Pod chạy được với Pod lỗi: namespace, node, identity, env và route.
- Kiểm tra outbound path và NAT/egress policies; không mặc định Pod private có Internet.

Không mở mọi egress bằng 0.0.0.0/0 lâu dài chỉ để “test cho chạy”. Cấp đúng host/port/destination theo kiến trúc được duyệt.

## 10. Credential và IAM: nhóm lỗi dễ bị nhầm với endpoint

### 10.1. Default credential chain

Theo tài liệu **Configure credentials for OpenAPI calls (Java SDK)**, default credential provider chain có thể tra lần lượt các nguồn như:

- Java system properties.
- Environment variables.
- OIDC RAM role (khi có cấu hình phù hợp).
- Shared credentials profile.
- ECS instance RAM role qua instance metadata.
- Credential URI hoặc nguồn khác được SDK hỗ trợ.

**Thứ tự ưu tiên quan trọng:** một AccessKey cũ trong environment có thể được chọn trước RAM role gắn vào ECS, dẫn tới tài khoản/role ngoài dự kiến. Khi lỗi chỉ xảy ra tại production, hãy xác nhận **identity thực sự được dùng**, không chỉ xem giao diện RAM role của ECS.

### 10.2. Một số dấu hiệu

| Lỗi | Nguyên nhân khả dĩ | Cần kiểm tra |
| --- | --- | --- |
| Unable to get credentials from providers | Không có nguồn credential hợp lệ | Provider chain và env/profile/role |
| InvalidAccessKeyId | AccessKey sai hoặc đã bị vô hiệu | Account, credential source |
| SecurityTokenExpired | STS token hết hạn | Refresh mechanism, role/OIDC/clock |
| Forbidden.RAM | Không có action/resource permission | RAM policy và scope |
| SignatureDoesNotMatch | Signature/credential/clock/endpoint | Signing, proxy rewrite, system time |
| 403 từ service | Product policy hoặc resource ACL | Error code đầy đủ, không đoán chỉ từ status |

Với ECS production, ưu tiên **instance RAM role và STS credentials ngắn hạn**. Với ACK, ưu tiên mô hình **RAM role cho workload bằng OIDC** theo cách triển khai được hỗ trợ. Không hardcode AccessKey Secret hoặc dùng tài khoản root chỉ để sửa lỗi.

### 10.3. Debug credential an toàn

1. Xác định SDK V2/client khởi tạo từ **credential provider** nào.
2. Ghi **loại danh tính** (RAM role, OIDC, environment), không log secret hoặc token.
3. Xem role/policy có đủ action và scope tài nguyên.
4. Kiểm tra thời hạn STS và cơ chế refresh.
5. Dùng OpenAPI Troubleshoot/RequestId với lỗi 403 để xem action bị từ chối.
6. Sau khi sửa quyền, kiểm tra lại **một API read-only** trong phạm vi cho phép trước khi chạy operation thay đổi tài nguyên.

## 11. SDK version và dependency conflict

Lỗi như **NoSuchMethodError**, **NoSuchFieldError**, **ClassNotFoundException** thường thuộc về **dependency/classpath**, không phải throttling hay endpoint. Khi build Java có nhiều Alibaba Cloud SDK modules, versions của Tea, Darabonba OpenAPI, credentials hoặc HTTP transport có thể bị conflict.

Quy trình:

~~~bash
# Chạy trong project Java được phép, chỉ phân tích dependency.
mvn dependency:tree

# Kiểm tra JDK và Maven.
java -version
mvn -version
~~~

Sau đó:

1. Xác định đang dùng **SDK V2**, **Classic SDK V1** hay Java async SDK.
2. Đối chiếu groupId/artifactId/version từ tài liệu service và SDK.
3. Kiểm tra có nhiều phiên bản Tea/OpenAPI/httpclient cùng classpath không.
4. Dùng dependencyManagement/BOM nếu bộ thư viện cung cấp và đã xác minh tương thích.
5. Build lại với dependency tree đã thống nhất, không bỏ qua compile errors.
6. Không sửa endpoint/timeout khi lỗi xảy ra trước cả bước HTTP call.

**Cảnh báo:** Java SDK V2, Classic V1 và async có **default timeout, kiểu exception, tên class khác nhau**. Một đoạn code dùng **TeaException** không tự áp dụng cho **com.aliyuncs.exceptions.ClientException** của Classic V1.

## 12. Quan sát và chỉ số vận hành Java SDK calls

### 12.1. Metrics cần thu

| Metric khái niệm | Labels tối thiểu | Ý nghĩa |
| --- | --- | --- |
| openapi_requests_total | service, operation, region, result | Số call theo operation |
| openapi_errors_total | service, operation, error_class | Phân loại lỗi |
| openapi_throttling_total | service, operation, region | Phát hiện API rate limit |
| openapi_latency_ms | service, operation, percentile | Điều chỉnh timeout, theo dõi SLO |
| openapi_retry_attempts | service, operation, attempt | Phát hiện retry amplification |
| openapi_connect_errors | endpoint class/region | Lỗi kết nối |
| sdk_pool_pending | client/transport | Pool nghẽn |
| pending_cloud_operations | operation/job type | Workflow chưa hoàn tất |
| api_quota_headroom | account-safe label, operation, region | Khả năng chịu tải thêm, khi có nguồn dữ liệu |

**Tên metric ở trên là đề xuất tự instrument**, không khẳng định Alibaba Cloud SDK tự xuất chúng dưới tên tương ứng. Đừng gắn **RequestId, raw account ID, IP khách hàng, token hay resource ID** làm nhãn Prometheus có cardinality cao; lưu RequestId có kiểm soát trong logs/traces.

### 12.2. Dashboard và alert

Theo dõi:

- RPS/QPS và throttling ratio theo operation-region.
- p50/p95/p99 latency và tỷ lệ timeout.
- DNS/connect/TLS failure theo môi trường ECS/ACK.
- Retry count mỗi logical request và tổng attempts thực tế.
- Tỷ lệ request 4xx/5xx phân nhóm.
- Concurrency, queue depth, pending connections và NAT utilization.
- Số resource operations bị treo trong trạng thái pending.
- Mức lỗi người dùng và doanh thu/luồng nghiệp vụ bị ảnh hưởng.

Alibaba Cloud có thể hỗ trợ quan sát qua **CloudMonitor, Managed Service for Prometheus, Application Real-Time Monitoring Service (ARMS), SLS và ActionTrail** khi được tích hợp. Instrument ứng dụng để tạo tín hiệu riêng của Java SDK; không mặc định service logs chứa mọi dấu vết client-side timeout.

### 12.3. Mẫu ngưỡng minh họa

| Điều kiện | Mức cảnh báo | Hành động |
| --- | --- | --- |
| Throttling ratio > 2% liên tục 5 phút | Warning | Xem QPS, rate limit, deployment gần đây |
| Throttling ratio > 10% và request thất bại | Critical | Giảm concurrency, kích hoạt queue |
| Timeout p95 vượt SLO | Warning | Kiểm tra latency, egress, pool, server |
| DNS/connect failures tăng ở một node | Warning | Kiểm tra network path/node |
| Endpoint/region error sau release | Critical theo ảnh hưởng | Dừng rollout, kiểm tra config |
| Retry attempts/request tăng gấp đôi | Warning | Xem double retry và deadline |

Ngưỡng tùy hệ thống; không phải mức mặc định Alibaba Cloud. Với resource provisioning, một tỷ lệ thất bại nhỏ vẫn có thể nghiêm trọng nếu tác động tới autoscaling hoặc phục hồi sau sự cố.

## 13. Runbook A — Throttling sau khi tăng số Pod ACK

### 13.1. Triệu chứng

Ứng dụng Spring Boot chạy ở ACK tăng từ **4 lên 20 Pods**. Mỗi Pod poll ECS **DescribeInstances** năm lần/giây. Tổng lưu lượng lý thuyết tăng từ **20 lên 100 request/giây** cho cùng account/region/operation, chưa tính console hay Terraform.

Đây là số liệu minh họa, **không phải hạn mức thật** của DescribeInstances.

### 13.2. Các bước xử lý

1. Ghi **operation, account scope, region, error code, RequestId** của một số lỗi.
2. Kiểm tra Quota Center/API Rate Limits cho operation đang gọi.
3. Đếm QPS theo tất cả Pods và công cụ khác, không chỉ một instance.
4. Giảm polling ngay khi đang gây lỗi: tăng interval, dùng batch request/cache.
5. Áp dụng global rate limiter hoặc phân chia token budget theo replicas.
6. Nếu retry, dùng full jitter và max attempts/deadline hợp lý.
7. Kiểm tra cách xử lý status polling sau thao tác bất đồng bộ.
8. Theo dõi throttling ratio, queue backlog và độ trễ nghiệp vụ sau sửa.
9. Nếu vẫn vượt nhu cầu hợp lệ, kiểm tra quota API có hỗ trợ điều chỉnh hay không, chuẩn bị bằng chứng để làm việc với Alibaba Cloud.

**Không làm:** tăng timeout để che throttling, thêm retry 10 lần không backoff, bật thêm replicas để “chữa lỗi”, dùng AccessKey account khác để né policy ngoài quản trị.

## 14. Runbook B — Timeout chỉ xuất hiện trên ACK hoặc ECS

### 14.1. Triệu chứng

Java SDK gọi OpenAPI thành công từ laptop, nhưng Pod ACK báo **SocketTimeoutException: connect timed out** hoặc **TeaUnretryableException**. Có lúc request từ một node chạy được và node khác thất bại.

### 14.2. Chẩn đoán

1. Xác định host/port mà SDK thực sự gọi và environment khác biệt.
2. Từ Pod/node lỗi, chạy DNS lookup và curl HTTPS tới endpoint, **không gửi credential**.
3. Nếu DNS lỗi: kiểm tra CoreDNS/resolver, network policy, endpoint hostname.
4. Nếu DNS OK nhưng TCP timeout: xem NAT gateway, route, security group, NACL, egress policy, proxy và SNAT port exhaustion.
5. Nếu TLS handshake lỗi: kiểm tra SNI, JVM truststore, JDK version và proxy TLS inspection.
6. Nếu kết nối tốt ở tầng TCP/TLS: xem credentials, RAM, service error code, latency và client connection pool.
7. So với Pod thành công: namespace, node, service account/OIDC, env, proxy, route và Java runtime.
8. Khắc phục từng tầng, chỉ tăng readTimeout khi có bằng chứng service hợp lệ cần thời gian lâu hơn.

### 14.3. Khi chỉ Read timed out

Không đồng nhất read timeout với connect timeout. Xem:

- API operation có phải long-running command không.
- p95 latency có tăng theo thời điểm hay QPS?
- Proxy có reset idle connection hay NAT bị quá tải?
- Thread/connection pool đang nghẽn?
- Server có thể đã thực hiện write operation chưa?

Nếu timeout trên **CreateInstance**, phải **kiểm tra trạng thái và ClientToken** trước khi gửi lại để tránh tạo trùng.

## 15. Runbook C — Endpoint/region lỗi sau rollout

### 15.1. Triệu chứng

Ứng dụng sau deploy trả **InvalidOperation.NotSupportedEndpoint**, **Specified API is not found** hoặc **resource not found** chỉ ở một region.

### 15.2. Quy trình

1. So sánh cấu hình trước/sau deploy: regionId, config.endpoint, service API version.
2. Xác định tài nguyên đang nằm ở region nào bằng inventory được phép.
3. Mở OpenAPI Developer Portal của product, kiểm tra region list và endpoint chính xác.
4. Kiểm tra code có hardcode host global hoặc host của region khác.
5. Với VPC endpoint, xác minh hostname theo tài liệu chính thức và network path từ VPC.
6. Nếu endpoint đúng nhưng lỗi 403, chuyển sang nhánh IAM; nếu timeout, chuyển sang nhánh mạng.
7. Triển khai sửa cấu hình trên môi trường canary rồi gọi operation read-only.
8. Xác minh tạo/sửa/xóa tài nguyên chỉ chạy ở region và account được phép.

**Không làm:** đoán endpoint theo string concat hoặc đổi region một cách thử-sai trên production. API tạo tài nguyên tới region sai có thể tạo tài nguyên thật và phát sinh chi phí.

## 16. Bài thực hành: phân loại ba nhóm lỗi trong Java SDK V2

### 16.1. Điều kiện an toàn

Bài lab dùng account/region được phê duyệt, Java SDK V2 và **operation đọc** (ví dụ DescribeRegions/DescribeInstances được cấp quyền) hoặc sử dụng **mock HTTP server**. Không cố ý tạo 429 bằng cách spam API thật; không cố tạo instance trùng hoặc tắt egress của production.

### 16.2. Bước 1 — Tạo baseline thành công

1. Chuẩn bị JDK và Maven version phù hợp với SDK V2.
2. Dùng default credential chain với RAM role/profile hoặc OIDC đúng.
3. Chọn region và endpoint theo tài liệu product.
4. Gọi một operation đọc có quyền; ghi latency, RequestId nếu có, endpoint host và version SDK.
5. Kiểm tra dữ liệu log **không có AccessKey, token, Authorization hoặc payload nhạy cảm**.

### 16.3. Bước 2 — Mô phỏng throttling không tốn phí

Dùng mock server/test double trả JSON lỗi theo mẫu **Code=Throttling** với HTTP status mà công cụ test đã định nghĩa, gắn RequestId giả. Viết test xác minh:

- Client phân loại đúng code và không nhầm với quota ECS.
- Retry có max attempts và jitter, không lặp vô hạn.
- Nếu dùng request ghi có idempotency, ClientToken không đổi giữa retries.
- Metrics ghi số attempts; không log dữ liệu nhạy cảm.
- Khi hết deadline, application trả lỗi có kiểm soát.

Không suy ra mọi Alibaba Cloud API thật đều trả chính xác cùng HTTP status hoặc cấu trúc thử nghiệm; test double phải mô phỏng theo operation cần tích hợp.

### 16.4. Bước 3 — Mô phỏng timeout

Mock endpoint chấp nhận TCP nhưng trì hoãn response dài hơn readTimeout. Kiểm tra:

1. Có read timeout sau khoảng kỳ vọng.
2. Tổng request deadline không bị retry vượt quá nhiều lần.
3. Không tạo thao tác trùng khi server đã ghi nhận request.
4. Khi connect timeout, log đúng exception chain và endpoint.
5. Cấu hình RuntimeOptions override Config như tài liệu.

Không cần chặn mạng sản xuất để tạo timeout; dùng mock server/chaos environment được phép.

### 16.5. Bước 4 — Kiểm tra endpoint

Trong lab:

1. Kiểm tra SDK chọn endpoint từ regionId như thế nào.
2. Với host hợp lệ, xác minh DNS/TCP/TLS từ đúng môi trường.
3. Dùng hostname mock không tồn tại để kiểm tra đường đi **UnknownHostException**; không gửi request ký thật tới domain không tin cậy.
4. Đối chiếu với endpoint product được OpenAPI Portal công bố.
5. Nếu cần VPC endpoint, chỉ dùng host chính thức của product và VPC được phép.

### 16.6. Bước 5 — Ghi bảng điều tra

| Test | Tín hiệu đầu vào | Phân loại đúng | Hành động mong đợi |
| --- | --- | --- | --- |
| Throttling | Code Throttling giả lập | API rate limit | Backoff/rate limiter |
| Read timeout | Server delay > readTimeout | Chờ response quá lâu | Deadline, trạng thái operation |
| Connect timeout | Network path không kết nối | TCP/egress | Kiểm tra route/SG/proxy |
| UnknownHost | Host không phân giải | DNS/endpoint | Sửa host/resolver |
| NotSupportedEndpoint | API code từ mock/service test | Endpoint/region | Kiểm tra product/region |
| Forbidden.RAM | Code thiếu quyền | IAM | Kiểm tra identity/policy |
| InvalidParameter | Validation error | Request | Sửa tham số, không retry |

### 16.7. Bước 6 — Bằng chứng hoàn thành

Gói bàn giao nên có:

- SDK family/version và dependency tree tối thiểu.
- Mô tả credentials provider (không có secret).
- Region/endpoint public hoặc VPC đã đối chiếu.
- Log mẫu đã redact với code, RequestId, duration, attempts.
- Bảng lỗi/thao tác và chính sách retry.
- Kết quả test về timeout override, retry budget, idempotency.
- Dashboard/metric cảnh báo theo operation và region.
- Runbook escalations và phương án rollback thay đổi config.

## 17. Những lỗi xử lý thường gặp

1. **Retry mọi exception:** làm lặp lỗi 400/403/endpoint mà không thay điều kiện.
2. **Bật retry ở nhiều lớp:** tổng attempts bùng nổ dù mỗi lớp giới hạn nhỏ.
3. **Retry write operation sau read timeout không có idempotency:** tạo ECS/disk/snapshot trùng.
4. **Chỉ tăng timeout:** che lỗi VPC route hoặc proxy mà không giải quyết nguồn.
5. **Nhầm resource quota và API throttling:** xin tăng tài nguyên nhưng vẫn vượt QPS.
6. **Chỉ test từ laptop:** không phản ánh DNS/NAT/NetworkPolicy của ACK Pod.
7. **Tự ghép VPC hostname:** service endpoints có quy tắc khác nhau.
8. **Cho rằng mọi HTTP 404 là resource không tồn tại:** có thể là wrong endpoint/region.
9. **Dùng ignoreSSL trong production:** mất kiểm tra certificate/server identity.
10. **Log getLastRequest nguyên vẹn:** nguy cơ rò signed headers/token/payload.
11. **Hardcode AccessKey để sửa 403:** tạo lỗ hổng bảo mật thay vì sửa RAM role.
12. **Không xét credential provider order:** môi trường dùng AK cũ thay RAM role.
13. **Bỏ qua async operation status:** API trả success nhưng tài nguyên chưa Ready.
14. **Không theo dõi RequestId:** khó dùng OpenAPI Troubleshoot và support.
15. **Dùng metric labels cardinality cao:** đưa RequestId/resource ID vào Prometheus.
16. **Trộn Classic SDK và V2 code:** sai class, timeout, exception và retry semantics.
17. **Không kiểm tra bill/resource state sau retry:** tăng chi phí ngoài ý muốn.
18. **Không giới hạn polling:** Describe API trở thành nguyên nhân throttling.

## 18. Checklist trước khi đưa xử lý lỗi Java SDK vào production

- [ ] Đã xác định SDK family (V2, Classic V1 hoặc async), version và dependency tree.
- [ ] Dùng default credential chain/RAM role phù hợp; không hardcode AccessKey.
- [ ] Có logging an toàn: service, operation, region, endpoint class, code, RequestId, duration, attempts.
- [ ] Error classification dựa trên **product API code**, không chỉ HTTP status.
- [ ] Đã kiểm tra rate limit theo operation/region/account, bao gồm traffic nhiều Pod và công cụ khác.
- [ ] Có batch/cache/rate limiter/queue để giảm polling và burst.
- [ ] Chỉ retry lỗi transient/throttling được cho phép, với max attempts, full jitter và deadline.
- [ ] Không bật hai hoặc nhiều retry layers mà không kiểm soát tổng attempts.
- [ ] Dùng ClientToken hoặc reconciliation với write APIs được hỗ trợ.
- [ ] Connect/read timeout được cấu hình đúng thứ tự RuntimeOptions > Config > defaults.
- [ ] Có overall deadline và kiểm soát thread/connection pool.
- [ ] Endpoint và region được đối chiếu từ OpenAPI Portal, không tự đoán VPC host.
- [ ] DNS, TCP, TLS, proxy, NAT, SG, NACL và NetworkPolicy được kiểm tra từ môi trường chạy thật.
- [ ] TLS certificate validation luôn bật trên production, không dùng ignoreSSL.
- [ ] Có dashboard và cảnh báo cho throttling, latency, retries, connect/TLS errors.
- [ ] Có test bằng mock/fault injection cho 429, 5xx, timeout và endpoint errors.
- [ ] Runbook có triage, RequestId lookup, escalation, rollback config và hậu kiểm chi phí.

**Kết luận:** Khi Alibaba Cloud Java SDK gặp **throttling, timeout hoặc lỗi endpoint**, không có một nút “tăng retries” hay “tăng timeout” giải quyết mọi vấn đề. Quy trình đúng là **lấy bằng chứng → phân loại tầng lỗi → kiểm tra API code/RequestId → điều chỉnh đúng rate limit, network hoặc endpoint → bảo vệ idempotency → xác minh bằng metric và kiểm thử**. Với cách tiếp cận này, ứng dụng Spring Boot trên ECS/ACK có thể xử lý lỗi tạm thời mà không tạo thêm áp lực lên API, không phát sinh tài nguyên trùng và không phải đánh đổi bảo mật.

## Tài liệu tham khảo chính thức

- [Alibaba Cloud SDK — Java SDK V2.0](https://www.alibabacloud.com/help/en/sdk/developer-reference/v2-java-sdk/) — Classes Config/RuntimeOptions và default parameters.
- [Alibaba Cloud SDK — Timeout mechanism for Java V2](https://www.alibabacloud.com/help/en/sdk/developer-reference/timeout-configuration) — Connect/read timeout và thứ tự cấu hình.
- [Alibaba Cloud SDK — Retry mechanism for Java V2](https://www.alibabacloud.com/help/en/sdk/developer-reference/configuration-for-retries) — Default automatic retries và RuntimeOptions.
- [Alibaba Cloud SDK — Exception handling in Java V2](https://www.alibabacloud.com/help/en/sdk/developer-reference/exception-handling) — TeaException, TeaUnretryableException và RequestId.
- [Alibaba Cloud SDK — Configure endpoints](https://www.alibabacloud.com/help/en/sdk/developer-reference/endpoint-configuration) — Region, public/VPC endpoint và chọn host.
- [Alibaba Cloud SDK — Java FAQ](https://www.alibabacloud.com/help/en/sdk/developer-reference/java-faq) — Common Java failures và cách điều tra.
- [Alibaba Cloud SDK — Credentials for Java](https://www.alibabacloud.com/help/en/sdk/developer-reference/v2-manage-access-credentials) — Default provider chain, ECS RAM Role/OIDC.
- [Alibaba Cloud SDK — Proxy configuration Java V2](https://www.alibabacloud.com/help/en/sdk/developer-reference/proxy) — Config, RuntimeOptions, noProxy.
- [Alibaba Cloud ECS — API throttling](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-throttling) — Rate limits theo operation và region.
- [Alibaba Cloud ECS — Idempotency](https://www.alibabacloud.com/help/en/ecs/developer-reference/how-to-ensure-idempotence) — ClientToken và retry an toàn.
- [OpenAPI Explorer — Get RequestId](https://www.alibabacloud.com/help/en/openapi/support/how-to-get-requestid) — Diagnostic và truy vết.
- [OpenAPI Explorer — Troubleshooting](https://www.alibabacloud.com/help/en/openapi/troubleshooting) — Tra error code và RequestId.

**Giới hạn áp dụng:** Tên class, tham số, default, API status và hạn mức trong tài liệu này cần đối chiếu lại với **Java SDK family/version, product, API operation, region và môi trường** đang sử dụng. Ví dụ, ngưỡng QPS và các mốc timeout dùng để giảng dạy không phải SLA hay giới hạn chung của Alibaba Cloud.
