# Thu thập Request ID và chuẩn bị hồ sơ hỗ trợ kỹ thuật

Một ứng dụng **Spring Boot** trên Alibaba Cloud đôi khi gặp lỗi mà nhóm vận hành không thể xử lý chỉ từ dòng “403 Forbidden” hoặc “InternalError”. Ví dụ, Java gọi **Object Storage Service (OSS)** để tải hóa đơn và nhận `AccessDenied`, pipeline gọi **Elastic Compute Service (ECS) OpenAPI** bị từ chối sửa Security Group, hoặc tác vụ **RDS** tạo backup báo lỗi. Nhà cung cấp cần **Request ID** của lời gọi cụ thể để đối chiếu hệ thống xử lý yêu cầu. Nếu chỉ gửi ảnh chụp dòng 500 hoặc stack trace bị cắt, quá trình chẩn đoán mất nhiều vòng trao đổi.

Ngược lại, **không phải lỗi nào cũng có Request ID**. Khi DNS, TCP hoặc TLS thất bại trước lúc server xử lý request, client có thể không nhận mã nào từ Alibaba Cloud. `traceId` của **Application Real-Time Monitoring Service (ARMS)**, `slb_xtrace` trong log ALB và mã do ứng dụng tự sinh cũng **không mặc định là Request ID của OpenAPI/OSS**. Phải phân biệt rõ mỗi mã do ai phát hành và tra ở đâu.

Bài học thuộc chương **Khắc phục sự cố** của module **CLOUD_PROVIDERS_ALIBABA**, trong lộ trình xây dựng và vận hành ứng dụng Alibaba Cloud từ tài khoản/RAM, VPC, ECS, OSS, RDS đến container, serverless, tích hợp sự kiện, bảo mật, giám sát và quản lý chi phí. Nội dung hướng dẫn thu thập Request ID từ **Console, OpenAPI Explorer, CLI, Java SDK, OSS**, liên kết **ARMS/SLS/ActionTrail**, lập hồ sơ bằng chứng có timestamp và nộp **support ticket** với dữ liệu đã che thông tin nhạy cảm.

**Quy tắc an toàn:** Không chia sẻ AccessKey, STS token, Authorization/Cookie, signed URL còn hiệu lực, private key, mật khẩu DB, nguyên vẹn HAR/packet capture hoặc dữ liệu khách hàng trên kênh không được phê duyệt. Chỉ truy cập tài khoản, tài nguyên, log và request mà mình được cấp quyền; không tự tạo thao tác phá hủy chỉ để lấy Request ID.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **Alibaba Cloud RequestId**, `x-oss-request-id`, `x-acs-request-id`, `traceId`, `spanId`, app request ID, ALB trace field và ActionTrail event ID.
2. Lấy Request ID khi thành công/thất bại từ **OpenAPI, CLI, Console DevTools, Java SDK và OSS HTTP response**.
3. Biết khi không có Request ID do DNS/TCP/TLS, timeout hoặc client validation, từ đó thu thập bằng chứng thay thế.
4. Ghi đúng mã lỗi HTTP/service-specific, operation, Region, endpoint, principal, resource ID, UTC timestamp và retry attempt.
5. Dùng **OpenAPI Troubleshoot**, ActionTrail, ARMS và SLS để thu hẹp nguyên nhân trước khi liên hệ hỗ trợ.
6. Liên kết **appRequestId → traceId → cloud API RequestId** theo đúng phạm vi.
7. Tạo log có cấu trúc và correlation filter trong Spring Boot mà không lộ token hoặc dữ liệu người dùng.
8. Tạo support ticket có impact, expected/actual, steps to reproduce, time window, evidence và câu hỏi cụ thể.
9. Redact screenshots, command output, HAR và logs trước khi gửi; bảo vệ evidence gốc và retention.
10. Xác nhận bản sửa bằng health, SLI và business test, không chỉ status “ticket closed”.

## 2. Request ID giúp gì và giới hạn ở đâu?

**Request ID** là mã do hệ thống xử lý API phát sinh để hỗ trợ đối chiếu một call. Nó là **khóa tìm kiếm**, không phải bản giải thích nguyên nhân. Một ID riêng lẻ không cho biết:
- Lệnh nào được gọi, trong **product/API version/Region** nào?
- Request thực sự thành công hay thất bại? HTTP code, `Code`, `Message` là gì?
- Caller đang dùng **RAM role/STS principal** hoặc permission scope nào?
- Tài nguyên, account, VPC, cluster hoặc bucket nào liên quan?
- Lỗi xảy ra một lần hay hàng nghìn requests trong 10 phút?
- Retry có tạo thêm lời gọi thành công hoặc side effect không?
- Sự cố đã ảnh hưởng người dùng hay chỉ một môi trường staging?

Một hồ sơ hiệu quả kết hợp **RequestId + code + thời điểm + operation + account/Region/resource + tác động + bằng chứng**. Không giả định mọi dịch vụ sử dụng cùng định dạng UUID hoặc retention truy vết.

## 3. Phân biệt các loại định danh

| Định danh | Nguồn sinh | Tra ở đâu? | Có phải cloud Request ID? |
|---|---|---|---|
| `RequestId`/`requestId` trong OpenAPI JSON | Alibaba Cloud API | OpenAPI Troubleshoot, logs/audit khi có | **Có** |
| `x-acs-request-id` trong response header | Một số OpenAPI gateways | API headers/diagnostics | **Có nếu API trả** |
| `x-oss-request-id` / OSS XML `RequestId` | OSS | OSS diagnostics/real-time logs/support | **OSS Request ID** |
| `x-oss-ec` / `EC` | OSS | Fine-grained OSS error | **Không**, là error code |
| `traceId` / `spanId` | OpenTelemetry/ARMS instrumentation | Distributed traces/associated logs | **Không** |
| `X-App-Request-Id` | Java app hoặc gateway nội bộ | Application logs | **Không** |
| `slb_xtrace` | ALB Standard tracing nếu có | SLS ALB access logs | **Không mặc định** |
| `eventId` | ActionTrail | Audit event | **Không mặc định** |
| Pod UID / K8s event UID | ACK/Kubernetes | Cluster events/audit | **Không** |
| Ticket ID | Support portal | Tình trạng hỗ trợ | **Không** |

Một yêu cầu người dùng gọi Java API có thể tạo **một appRequestId, một distributed traceId, nhiều spanIds, nhiều OSS RequestIds và một RequestId của ECS API**. Đừng gắn mọi nơi một chuỗi chung rồi gọi là mã của nhà cung cấp.

### 3.1. Một sự cố thường có nhiều Request IDs

Khi 500 requests lỗi trong 5 phút, nên lấy **3–5 ID tiêu biểu**: lỗi đầu, lỗi thường gặp, lỗi khác mã và một request thành công nếu phù hợp. Ghi **time window và error rate**. Giữ ID gốc đầy đủ trong ticket bảo mật; không tự rút ngắn request ID hoặc thay bằng mã do mình đặt.

## 4. Hồ sơ bằng chứng tối thiểu

| Field | Ví dụ minh họa | Ý nghĩa |
|---|---|---|
| Incident ID | `INC-2026-1129-07` | Đối chiếu nội bộ |
| Product & operation | `ECS ModifySecurityGroupAttribute` | Đúng dịch vụ và API |
| Region / endpoint | `cn-hangzhou` / `ecs.cn-hangzhou.aliyuncs.com` | Đúng nơi tra |
| Resource ID | Instance/SG/ALB/RDS/bucket ID | Đối tượng bị lỗi |
| Cloud RequestId | `<ID_FROM_SERVICE>` | Phải ghi nguồn lấy |
| Status / Code | `403 / Forbidden.RAM` | Phân loại lỗi |
| Message | Trích đoạn đã redact | Dấu hiệu chẩn đoán |
| Principal | RAM role/principal type | Chỉ chia sẻ qua quyền phù hợp |
| UTC timestamp | `2026-11-29T02:15:23.310Z` | Tìm đúng event |
| Time window | `02:15–02:27 UTC` | Phạm vi sự cố |
| App ID / trace ID | `APP-1` / `TRACE-1` | Ghép log và call chain |
| Expected / actual | Đổi mô tả SG / nhận 403 | Hành vi mong đợi/thực tế |
| Recent changes | Deploy v2/đổi policy 10 phút trước | Giả thuyết cần kiểm chứng |
| Business impact | 18% pipeline jobs fail, không ảnh hưởng orders | Đặt ưu tiên |
| Evidence refs | Log SLS, screenshot, sanitized JSON | Cách xác minh |
| Owner / contact | Team platform/on-call | Phối hợp và xác nhận |

**Múi giờ:** Việt Nam UTC+07:00, vì vậy **09:15 giờ Việt Nam = 02:15 UTC** cùng ngày. Dùng ISO 8601 gồm timezone; không ghi “hôm nay 9 giờ” vì các hệ SLS, ARMS và browser có thể hiển thị timezone khác.

## 5. Quy trình triage ban đầu

~~~mermaid
flowchart TD
    A["Nhận lỗi / tác động khách hàng"] --> B["Ghi UTC + product + resource + region"]
    B --> C{"Có HTTP response từ Alibaba API?"}
    C -->|"Có"| D["Lấy RequestId: body/header/SDK"]
    C -->|"Không"| E["Ghi client exception + DNS/TCP/TLS evidence"]
    D --> F["Code, Message, status, attempt/retry"]
    E --> F
    F --> G["OpenAPI Troubleshoot / OSS docs / ActionTrail / SLS/ARMS"]
    G --> H{"Đã tìm được nguyên nhân và fix an toàn?"}
    H -->|"Có"| I["Fix kiểm soát + xác minh business"]
    H -->|"Không"| J["Sanitize evidence + support ticket"]
    J --> K["Theo dõi, bổ sung, xác nhận kết quả"]
~~~

Trong **5 phút đầu**:
1. Ghi thời gian lỗi theo UTC, service, Region, app correlation ID/RequestId nếu có.
2. Xác định **blast radius**, request success rate, API error code và đường phục hồi.
3. Giữ log/trace trước khi bị rotate/retention hoặc mất do restart.
4. Không bật SDK HTTP debug “all headers + body” trên production mặc định.
5. Với outage nghiêm trọng, chạy incident runbook/rollback **song song** với thu thập bằng chứng; không chờ support mới cứu hệ thống.

## 6. OpenAPI RequestId trong response thành công và lỗi

Alibaba Cloud OpenAPI thường có `RequestId` trong JSON (case có thể khác theo API), và một số gateway trả `x-acs-request-id` ở headers. Ví dụ **đã thay mọi ID bằng placeholder**:

~~~json
{
  "RequestId": "EXAMPLE-ID-FROM-SERVICE",
  "HostId": "ecs.cn-hangzhou.aliyuncs.com",
  "Code": "Forbidden.RAM",
  "Message": "User is not authorized for this operation",
  "Recommend": "https://api.alibabacloud.com/troubleshoot"
}
~~~

- `RequestId`: mã do provider trả.
- `Code`: tên lỗi cụ thể giúp tra cứu.
- `HostId`: endpoint xử lý nếu API cung cấp.
- `Message`: có thể chứa tên resource/role, cần redact.
- `Recommend`: liên kết chẩn đoán chính thức.
- `AccessDeniedDetail`: có thể chứa `AuthAction`, `AuthPrincipalType`, `NoPermissionType`, `EncodedDiagnosticMessage` cho lỗi RAM; giữ trong kênh an toàn.

Một HTTP `403` chưa đủ chứng minh là lỗi policy nào. Đối chiếu `Forbidden.RAM` và `AuthAction`; không cấp `AdministratorAccess` toàn tài khoản chỉ để xử lý nhanh.

## 7. Thu thập Request ID từ Alibaba Cloud Console

Nếu popup lỗi có **Request ID**, sao chép nguyên văn và lưu cùng thời gian. Nếu không:

1. Vào Console, chọn đúng **Region/product/resource**.
2. Mở **F12 → Network** trên browser được phép, trước khi tái hiện thao tác.
3. Chọn Fetch/XHR, lọc endpoint; tài liệu OpenAPI có ví dụ filter `api.json?` nhưng không phải mọi màn hình đều dùng tên đó.
4. Chọn request xảy ra đúng lúc lỗi, xem **Response/Preview/Headers**.
5. Ghi `RequestId/requestId` trong JSON hoặc `x-acs-request-id` nếu có.
6. Ghi `action/operation`, HTTP code, endpoint, UTC timestamp, resource ID.
7. Lưu ảnh/chứng cứ **đã che token và các header nhạy cảm**.

**Không xuất nguyên HAR** và gửi qua chat/ticket nếu chưa làm sanitization: nó có thể chứa Cookie, Authorization, CSRF token, signed URL và body chứa dữ liệu cá nhân. Giữ raw artifact trong kho nội bộ restricted và gửi bản redact qua kênh support được phê duyệt.

### 7.1. Khi không thấy RequestId

- Lỗi browser/CORS/DNS/TLS có thể xảy ra trước API response.
- Console có thể gọi BFF/proxy, RequestId nằm trong nested body hoặc chỉ hiển thị trong popup.
- Không phải mọi response header có `x-acs-request-id`.
- Nếu cần xác định service-side problem, dùng **OpenAPI Explorer** với read-only operation/sandbox, không tạo/xóa resources chỉ để test.

## 8. OpenAPI Explorer, Troubleshoot và tự chẩn đoán

**OpenAPI Explorer** cung cấp lựa chọn service, API operation và params; kết quả gọi API có thể cho `RequestId` và `Code/Message`. **OpenAPI Troubleshoot** tra theo RequestId/mã lỗi khi sản phẩm hỗ trợ.

Quy trình:
1. Chọn đúng Region, endpoint, API version và operation.
2. Với lỗi đang có, **tra RequestId gốc trước**, không gọi lại operation destructive.
3. Kiểm tra diagnostic result: AuthAction, principal type, required permission, quota, resource existence, invalid parameters.
4. Nếu công cụ cho link `Recommend`, xác minh domain chính thức và không chia sẻ URL chứa private parameters.
5. Nếu phải gọi thử, dùng read-only API hoặc sandbox có quyền; ghi RequestId **mới** của lần thử.
6. Nếu Troubleshoot trả “not found”/không hỗ trợ, vẫn giữ ID, timestamp và lỗi; không kết luận service chưa nhận request chỉ từ kết quả tra cứu.

Theo tài liệu OpenAPI Alibaba Cloud tháng 08/2026, có thể đối chiếu RequestId từ Console, Explorer, SDK, CLI và Terraform/provider errors. Tất cả công cụ đó đều có thể dùng **những tài khoản hoặc region khác nhau** nếu cấu hình nhầm; xác nhận nguồn trước khi kết luận.

## 9. Alibaba Cloud CLI và các lỗi client không có ID

Ví dụ **read-only** bằng CLI đã được cấu hình identity quyền tối thiểu:

~~~bash
# Thay Region cho phù hợp; chỉ chạy với tài khoản được phép.
aliyun ecs DescribeInstances \
  --region cn-hangzhou \
  --RegionId cn-hangzhou
~~~

Output thành công thường có `RequestId`. Nếu API bị từ chối, CLI có thể hiển thị:

~~~text
ERROR: SDK.ServerError
ErrorCode: Forbidden.RAM
RequestId: <ID_FROM_RESPONSE>
Message: User not authorized to operate on the specified resource
~~~

Các điểm lưu ý:
- CLI debug/verbose có thể lộ raw HTTP parameters, credentials và response bodies.
- Không công khai file `~/.aliyun/config.json`, môi trường chứa `ALIBABA_CLOUD_ACCESS_KEY_SECRET` hoặc STS token.
- `DescribeInstances` có thể trả nhiều resource metadata; chỉ trích thông tin liên quan.
- Nếu CLI fail do DNS/TLS/token provider **trước API**, sẽ không có RequestId của operation đang gọi.
- Lưu output lỗi trong restricted evidence store sau khi redact; gắn đúng **CLI profile/Region/UTC**.

## 10. Java Alibaba Cloud SDK V2: lấy RequestId từ TeaException

Tài liệu OpenAPI Alibaba Cloud có ví dụ Java với `com.aliyun.tea.TeaException`, `getRequestId()` và `getCode()`. Utility Java 17 dưới đây nhận một `Callable` có thể gọi SDK operation:

~~~java
import com.aliyun.tea.TeaException;
import java.util.concurrent.Callable;
import java.util.logging.Logger;

public final class CloudApiEvidence {
    private static final Logger LOG =
        Logger.getLogger(CloudApiEvidence.class.getName());

    private CloudApiEvidence() {}

    public static <T> T execute(Callable<T> apiCall) throws Exception {
        try {
            return apiCall.call();
        } catch (TeaException e) {
            LOG.warning(() -> "cloud_api_failed requestId="
                + compact(e.getRequestId())
                + " errorCode=" + compact(e.getCode()));
            throw e;
        }
    }

    private static String compact(String input) {
        if (input == null || input.isBlank()) return "unavailable";
        String safe = input.replaceAll("[^A-Za-z0-9._:-]", "_");
        return safe.substring(0, Math.min(safe.length(), 160));
    }
}
~~~

Caller có thể dùng `CloudApiEvidence.execute(() -> client.describeInstancesWithOptions(request, runtime))` khi đã tạo đúng client/request SDK. **Không log nguyên `e.getData()`, request body hoặc token** trong production; exception data có thể chứa tài khoản/role, diagnostic message và resource information. Nếu wrapper biến TeaException thành một generic exception, phải bảo tồn request ID/mã lỗi trước khi mất cause.

### 10.1. Khi TeaException không có ID

- `UnknownHostException`, `ConnectException`, TLS handshake fail trước khi provider xử lý.
- Serialization/client validation fail.
- Credential provider/STS lookup fail trước API chính.
- HTTP response bị mất hoặc timeout mà client không parse được.
- Proxy lỗi trước upstream.

Ghi client exception class, endpoint host, UTC, timeout, retries, `appRequestId` và network path. **Không sinh UUID giả dưới tên `providerRequestId`.**

## 11. OSS: Request ID ở header, XML, SDK và logs

Với **OSS**, các vị trí thu thập chính:

| Vị trí | Tên field | Ghi chú |
|---|---|---|
| HTTP response header | `x-oss-request-id` | Server ID, kể cả nhiều phản hồi lỗi |
| HTTP response header | `x-oss-ec` | Error subcode, **không phải ID** |
| XML error body | `RequestId`, `Code`, `Message`, `HostId`, `EC` | Giữ RequestId đầy đủ |
| Java OSS SDK | `OSSException.getRequestId()` | Lỗi OSS service-side |
| Java OSS result | `PutObjectResult.getRequestId()` | Request thành công |
| OSS real-time logs | `request_id` | Phụ thuộc logging/index/retention |
| Browser Network | Response Headers | Lấy đúng request object bị lỗi |
| ossutil output | Request ID khi công cụ expose | Đúng command và object |

Ví dụ response lỗi OSS (minh họa):

~~~http
HTTP/1.1 403 Forbidden
Content-Type: application/xml
x-oss-request-id: EXAMPLE-OSS-ID
x-oss-ec: 0003-EXAMPLE

<Error>
  <Code>AccessDenied</Code>
  <Message>Access denied</Message>
  <RequestId>EXAMPLE-OSS-ID</RequestId>
  <HostId>example.oss-cn-hangzhou.aliyuncs.com</HostId>
  <EC>0003-EXAMPLE</EC>
</Error>
~~~

**`EC` có thể thay đổi, không dùng làm API compatibility contract.** `RequestId` là khóa để hỗ trợ tra sự kiện. Với OSS 403, ghi thêm bucket/Region, key hoặc prefix **đã che nếu chứa PII**, operation, method, KMS/bucket policy context, timestamp và `x-oss-ec`.

### 11.1. Browser và `curl`

Trên browser: F12 → Network → đúng request tới object → Response Headers → `x-oss-request-id`. Với sandbox object công khai:

~~~bash
# Chỉ dành cho object PUBLIC hoặc test được phép; không paste signed URL.
curl -sS -D - -o /dev/null \
  'https://example-bucket.oss-cn-hangzhou.aliyuncs.com/public/test.txt'
~~~

**GET/HEAD là operation khác PUT**: tạo GET mới không sinh RequestId của PUT lỗi ban đầu. Đừng gửi presigned URL đang còn hiệu lực vào chat, ticket, shell history hoặc screenshot.

### 11.2. Java OSS SDK: success và failure

~~~java
import com.aliyun.oss.OSS;
import com.aliyun.oss.OSSException;
import com.aliyun.oss.ClientException;
import com.aliyun.oss.model.PutObjectResult;
import java.io.ByteArrayInputStream;
import java.util.logging.Logger;

public final class OssEvidence {
    private static final Logger LOG =
        Logger.getLogger(OssEvidence.class.getName());

    public static String putSandbox(
        OSS client, String bucket, String key, byte[] bytes) {

        try {
            PutObjectResult result = client.putObject(
                bucket, key, new ByteArrayInputStream(bytes));
            LOG.info("oss_put_ok requestId=" + result.getRequestId());
            return result.getRequestId();
        } catch (OSSException e) {
            LOG.warning("oss_put_rejected requestId=" + e.getRequestId()
                + " errorCode=" + e.getErrorCode());
            throw e;
        } catch (ClientException e) {
            LOG.warning("oss_transport_error providerRequestId=unavailable"
                + " exception=" + e.getClass().getSimpleName());
            throw e;
        }
    }
}
~~~

**Chỉ chạy trên sandbox**: method có tác dụng ghi object, không được thực thi để “lấy ID” trên bucket production. Client và RAM role/STS credentials phải được thiết lập riêng; không hardcode AccessKey. `OSSException` cho response lỗi dịch vụ; `ClientException` có thể không có ID vì lỗi client/transport. Hãy dùng đúng phiên bản SDK/import trong dự án.

## 12. Khi không có provider Request ID: tạo evidence envelope

~~~yaml
# Mẫu báo cáo nội bộ, không phải Alibaba Cloud API object.
incidentId: "INC-EXAMPLE"
product: "OSS"
operation: "GetObject"
region: "cn-hangzhou"
endpointHost: "example.oss-cn-hangzhou.aliyuncs.com"
attemptTimeUtc: "2026-11-29T02:15:23.310Z"
appRequestId: "APP-0001"
providerRequestId: null
exceptionClass: "java.net.SocketTimeoutException"
stage: "read timeout; receipt status unknown"
clientTimeoutMs: 5000
retryAttempt: 2
evidenceRef: "restricted/INC-EXAMPLE/attempt-2"
~~~

Đừng ghi “server không xử lý” chỉ vì timeout. Request có thể **đã được server thực thi nhưng response bị mất**. Trước retry một operation tạo tài nguyên, cập nhật dữ liệu hoặc thanh toán, phải kiểm tra **idempotency token, trạng thái tài nguyên và semantics API**.

| Lỗi | Có Request ID? | Evidence thay thế |
|---|---|---|
| DNS NXDOMAIN/timeout | Thường không | Resolver, host, timestamp, VPC DNS |
| TCP refused/timeout | Thường không | IP/port, SG/NACL/route, SYN/RST |
| TLS handshake/cert failure | Thường không | SNI, CA, hostname, TLS version, exception |
| HTTP 403/5xx từ provider | Thường có | ID, Code, Message, attempt |
| Read timeout sau gửi request | Không chắc | Timing, client ID, retry/side-effect reconciliation |
| Proxy/WAF response | Có thể ID riêng của proxy | Product, rule, upstream stage |
| SDK serialization fail | Không | SDK version, sanitized parameters |

## 13. Retry có thể sinh nhiều Request IDs cho một nghiệp vụ

~~~mermaid
sequenceDiagram
    participant U as Browser
    participant A as Java order-api
    participant O as OSS API
    U->>A: GET invoice - appId=APP-1
    A->>O: Attempt 1
    O-->>A: HTTP 503, requestId=OSS-1
    A->>O: Attempt 2
    Note over A,O: Connection reset, không có ID nhận được
    A->>O: Attempt 3
    O-->>A: HTTP 200, requestId=OSS-3
    A-->>U: HTTP 200
~~~

Một request của user **APP-1** có thể có `OSS-1`, `unavailable`, `OSS-3`. Để tra HTTP 503 cần giữ **OSS-1**, không chỉ ID từ lần cuối thành công. Với SDK retry nội bộ, có thể không thấy mọi attempt ID từ public exception; ghi rõ **visibility limited** thay vì khẳng định server không nhận attempts trước.

Event log mỗi attempt nên có `appRequestId, traceId, cloudService, operation, region, attempt, providerRequestId, status, errorCode, UTC`. Không tự retry một lệnh không idempotent sau timeout mà chưa xác minh side effects.

## 14. ActionTrail: đối chiếu audit event theo RequestId

**ActionTrail** ghi audit events cho các hoạt động cloud có hỗ trợ. Với việc thay ECS Security Group, RAM permission hoặc cấu hình RDS, audit event có thể phản ánh **actor, source IP, operation, timestamp, responseElements**. Tài liệu OpenAPI Alibaba Cloud 28/08/2026 hướng dẫn dùng `LookupEvents` với lookup attribute tương ứng để tìm theo RequestId; ví dụ tài liệu minh họa `EventId` và giá trị ID request.

**Thận trọng:**
- ActionTrail **eventId** và API **RequestId** không tự giống nhau với mọi sản phẩm/loại event.
- Không phải mọi data-plane operation (như GET object) nằm trong cùng event stream.
- Call không đến service có thể không có audit event.
- Region, permission, trail settings và retention ảnh hưởng khả năng tra.
- Đọc event theo role tối thiểu, không cấp full admin để tra một lỗi.

Khi tìm thấy event, đối chiếu **principal, operation, errorCode, time, resource** và giữ tham chiếu. Với RAM `AccessDeniedDetail`, chỉ gửi chi tiết diagnostic qua kênh support an toàn.

## 15. ARMS traceId và SLS logs: nối đường xử lý Java

**ARMS Application Monitoring** ghi traces/spans khi agent hoặc OpenTelemetry instrumentation hoạt động. **Simple Log Service (SLS)** lưu logs. Cấu trúc điều tra:

~~~text
INC-001 (UTC 02:15:23)
  ├─ appRequestId: APP-1
  ├─ ARMS traceId: TRACE-1
  │    ├─ Span: HTTP GET /invoices/123
  │    ├─ Span: RDS query
  │    └─ Span: OSS GetObject  →  OSS RequestId: OSS-1
  └─ SLS logs: APP-1 + TRACE-1 + OSS-1
~~~

**ARMS không tự bảo đảm sẽ ghi OSS RequestId vào từng span.** Cần SDK logging/instrumentation gắn ID thật. ARMS Java có cơ chế **MDC** để đưa trace ID vào Logback/Log4j/Log4j2, hỗ trợ liên kết với SLS khi agent/edition và Logstore đã cấu hình; tính năng có điều kiện theo edition/agent. Nếu không tìm thấy traces:
1. Kiểm tra sampling, agent, instrumented framework và trace context propagation.
2. Kiểm tra SLS project/Logstore/Region, ingestion và retention.
3. Kiểm tra MDC logging format/index.
4. Không coi “không có log” là “request chưa xảy ra”.

## 16. ALB request log khác cloud API RequestId

Với **Application Load Balancer**:
- Khi gọi **OpenAPI sửa listener/server group**, dùng **OpenAPI RequestId** trong response.
- Khi xử lý **HTTP user traffic**, dùng SLS ALB access logs: `status`, `upstream_status`, `request_uri`, `host`, `upstream_addr`, `request_time`.
- Một số ALB **Standard Edition** ghi `slb_xtrace`; field/edition khác nhau, không coi nó là OpenAPI RequestId.
- ALB access logs **không chứa các kết nối chưa thành HTTP request** như nhiều lỗi TCP/TLS handshake.
- Chỉ có log **sau khi bật access logging**; tính năng bật hôm nay không hồi phục log ngày hôm qua.

| Tình huống | Evidence ưu tiên |
|---|---|
| API sửa ALB listener trả `Forbidden.RAM` | API RequestId + Code/operation/principal |
| User GET qua ALB trả 502 | ALB `status/upstream_status`, Host/path, app ID/ARMS trace |
| TLS handshake fail trước HTTP | Client TLS logs, cert/SNI, network timing |
| API Java chậm dù ALB Healthy | ALB latency/target, ARMS span, RDS/OSS backend |
| ALB SLS trống | Kiểm tra logging on/off, time window, Region, TCP/TLS stage |

**Không lấy RequestId từ một lần `DescribeLoadBalancerAttribute` mới rồi gán cho HTTP 502 xảy ra với người dùng trước đó.**

## 17. Tìm sự kiện trong SLS đúng Region, Logstore và thời gian

SLS hỗ trợ lọc theo trường đã index, ví dụ **OSS real-time logs** có trường `request_id`:

~~~text
request_id: EXAMPLE-OSS-ID
~~~

Với **ALB access logs** đã bật:

~~~text
status:502 and request_uri:/api/orders
~~~

Cú pháp trên minh họa cách tìm kiếm, cần điều chỉnh theo field schema và **field-level index** của Logstore thật. Khi không tìm thấy:
1. Xác nhận **SLS Project/Logstore/Region**.
2. Kiểm tra dữ liệu có được ingested vào thời gian đó không; log store có bật trước sự cố không.
3. Đổi time picker sang UTC window chính xác, mở rộng ±15 phút nếu client clock có sai lệch.
4. Kiểm tra field tên gì: `request_id`, `RequestId`, `traceId`, `status`, `upstream_status`.
5. Xác nhận field index, ingestion delay, filters, retention và quyền query.
6. Không suy từ “0 kết quả” rằng provider chưa nhận request.
7. Lưu query/screenshot đã redact hoặc kết quả aggregate, không xuất toàn bộ log customer traffic.

ALB access logs gửi tới SLS phát sinh **chi phí ingest/storage/query** theo cấu hình. Không bật debug vô hạn trên mọi request chỉ vì một lỗi ngắn hạn.

## 18. Tạo app request ID riêng trong Spring Boot

Trong ứng dụng Java, tạo **application correlation ID** để liên kết request người dùng và API calls. Đừng đặt tên `providerRequestId` cho ID tự sinh. Ví dụ Spring Boot 3 / Jakarta Servlet:

~~~java
package example.support;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.util.UUID;
import org.slf4j.MDC;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

@Component
public final class AppCorrelationFilter extends OncePerRequestFilter {
    @Override
    protected void doFilterInternal(HttpServletRequest request,
                                    HttpServletResponse response,
                                    FilterChain chain)
            throws ServletException, IOException {
        String appId = UUID.randomUUID().toString();
        String previous = MDC.get("appRequestId");
        MDC.put("appRequestId", appId);
        response.setHeader("X-App-Request-Id", appId);
        try {
            chain.doFilter(request, response);
        } finally {
            if (previous == null) {
                MDC.remove("appRequestId");
            } else {
                MDC.put("appRequestId", previous);
            }
        }
    }
}
~~~

Mã này sinh ID **nội bộ** và trả về client, giúp người dùng báo “tôi lỗi với `X-App-Request-Id` này”. Không tự nhận header `X-Request-ID` do client Internet cung cấp là đáng tin cậy; nếu gateway nội bộ quản lý header, chỉ propagate theo trust boundary và kiểm tra giá trị đầu vào.

**Hạn chế:** MDC dùng ThreadLocal; `@Async`, CompletableFuture, WebFlux, Reactor hoặc RocketMQ consumers có thể chạy thread khác và **không tự thừa hưởng MDC**. Dùng context propagation/OTel instrumentation đúng framework. Application ID cũng không thay thế W3C `traceparent`; trace ID có chuẩn hình thức và quan hệ span riêng.

### 18.1. Log event cho từng cloud call

~~~json
{
  "timeUtc": "2026-11-29T02:15:23.310Z",
  "service": "order-api",
  "environment": "prod",
  "releaseVersion": "v2026-11-29",
  "appRequestId": "APP-1",
  "traceId": "TRACE-1",
  "cloudService": "OSS",
  "cloudOperation": "GetObject",
  "region": "cn-hangzhou",
  "attempt": 1,
  "providerRequestId": "OSS-1",
  "httpStatus": 403,
  "cloudErrorCode": "AccessDenied",
  "elapsedMs": 92
}
~~~

Các ID chỉ minh họa. Tránh log URL query, credential, object key chứa tên khách hàng, content, HTTP body hoặc nguyên error response. Ở API công khai, chỉ trả `X-App-Request-Id` và mã lỗi đã chuẩn hóa; không tiết lộ stack trace hoặc IAM diagnostic details.

## 19. Mapping từ app ID sang nhiều provider IDs

~~~mermaid
flowchart TD
    IN["Inbound HTTP - appRequestId APP-1"] --> TRACE["ARMS traceId TRACE-1"]
    TRACE --> ECS["SDK ECS Describe - RequestId ECS-1"]
    TRACE --> OSS["SDK OSS Get - attempt 1 RequestId OSS-1"]
    OSS --> RET["Retry attempt 2 - no response ID"]
    RET --> OK["Attempt 3 - RequestId OSS-3"]
    TRACE --> RDS["RDS JDBC query - SQL exception / trace span"]
    TRACE --> LOG["SLS structured events"]
~~~

**RDS JDBC/MySQL protocol exception** không tự là **RDS OpenAPI error**: lỗi SQL như `SQLState=23000`, `CommunicationsException` hoặc `Lock wait timeout` thường không chứa OpenAPI `RequestId`. Thu thập **SQLState, vendor error code, DB instance ID, connection endpoint, UTC timestamp, masked SQL/query digest, traceId**, không ép SDK/cloud RequestId vào JDBC exception.

Khi rollback/retry, một business transaction có thể tạo event logs trong RDS/OSS/queue không khớp đồng thời. Dùng `appRequestId`, `traceId` và **business idempotency key** (theo policy) để đối chiếu, không gọi Request ID là idempotency key.

## 20. Ma trận thu thập theo sản phẩm

| Sản phẩm/tình huống | ID chính | Evidence cần kèm |
|---|---|---|
| ECS/OpenAPI | `RequestId` JSON/`TeaException`/CLI | Operation, Region, instance/SG ID, Code, RAM principal |
| RAM/STS | API RequestId, `AccessDeniedDetail` khi có | AuthAction, resource scope, role/principal; **không gửi STS token** |
| RDS control-plane | API RequestId | Instance ID/Region, job/backup ID, engine/version |
| RDS JDBC/data-plane | SQLState/vendor code, traceId | DB endpoint, UTC, timeout, Hikari pool/slow query |
| OSS GET/PUT/COPY | `x-oss-request-id` hoặc OSS XML/SDK | Bucket, Region, operation, EC, metadata/version/KMS |
| ALB control-plane | API RequestId | Listener/server group, operation, account/Region |
| ALB HTTP user traffic | ALB SLS `slb_xtrace` nếu có và app correlation ID | `status/upstream_status`, host/path/backend/latency |
| ACK control-plane | Cloud API RequestId khi có | Cluster ID, operation, namespace |
| ACK Kubernetes errors | K8s resource UID/event, audit info | `kubectl describe`/events, Pod/container/Ingress |
| SAE/Function Compute | API response RequestId khi có | App/function version, Region, invoke/deployment time |
| VPC/EIP/NAT | API RequestId của change operation | VPC/vSwitch/route/ACL/ENI IDs và network timing |
| Security product | API RequestId hoặc policy/alert event ID | Matched rule/version, action, anonymized traffic |
| Terraform/CLI | Provider/API RequestId nếu được expose | Provider version, resource address, plan/action |
| Billing | Order/bill line ID hoặc support case ID; API RequestId khi có | Account qua ticket, product/item, invoice period |

Không áp quy tắc OSS RequestId cho HTTP traffic ALB hoặc SQL query RDS. **Loại ID quyết định nơi tra**.

## 21. Khảo sát nguyên nhân sơ bộ trước khi mở ticket

| Mã lỗi/triệu chứng | Nguyên nhân ưu tiên kiểm tra | Evidence |
|---|---|---|
| `Forbidden.RAM` | Role/action/resource/condition sai | RequestId, AuthAction, role policy và UTC |
| `InvalidParameter` | Giá trị/Region/format/API version | Operation, sanitized params, RequestId |
| `ResourceNotFound` | Sai resource ID/Region/deleted object | Region, resource ID, operation, timestamp |
| `QuotaExceeded` / `Throttling` | Quota/QPS/limits | Code, usage, retry rate, RequestIds mẫu |
| OSS `AccessDenied` | RAM/bucket policy, ACL, KMS, signature, object owner | `x-oss-request-id`, `EC`, bucket/key scope |
| OSS `SignatureDoesNotMatch` | Canonical request, time skew, V4 region, signed headers | RequestId/EC, masked signing config, clock |
| HTTP 5xx service-side | Provider/service issue hoặc phụ thuộc | RequestId, time window, Region, retries |
| TLS handshake fail | Endpoint, CA/SNI, TLS protocol, network | Client logs, cert metadata, no provider ID |
| ECS timeout | SG/route/DNS/SNAT/port, client timeout | Network stage, source/dest, packet metadata |
| ALB 502/503 | Target/route/protocol/backend status/QPS | ALB logs + app trace, không phải API RequestId |
| ACK Pod CrashLoop | Image/env/secret, OOM, readiness | Pod UID/events/logs, release revision |
| RDS SQL deadlock | Transaction conflicts/index/queries | SQLState/vendor error, DB metrics/traces |
| Cost anomaly | Billing item, usage burst, discount mismatch | Bill/usage IDs, time window và tài khoản đúng |

Trước khi mở ticket, ghi những kiểm tra **đã làm và kết quả** để tránh Support yêu cầu làm lại. Phân biệt **facts**, **hypotheses** và **actions**; ví dụ “đổi RAM policy 10 phút trước” là fact, còn “policy đó gây lỗi” là giả thuyết.

## 22. Định nghĩa impact và severity theo nghiệp vụ

Một ticket tốt nêu **tác động đo được**, không chỉ tính từ cảm giác khẩn cấp:

- Phần trăm requests lỗi, số tài khoản/tenants bị ảnh hưởng và thời gian bắt đầu.
- App/API nào, Region/AZ/instance/cluster nào.
- Production hay staging; có workaround/failover không.
- Chức năng bị chặn: orders, payment, invoice, login, deployment hay monitoring.
- Data loss/data corruption có nghi ngờ không? **Tách incidents an toàn dữ liệu** khỏi performance.
- Mức độ khẩn cấp dựa trên **support plan/tiêu chí thật của nhà cung cấp**, không tự gắn tên “P0” để được cam kết SLA chưa mua.

Ví dụ mẫu: “Từ 02:15Z tới 02:27Z, khoảng 38% requests tải hóa đơn trên production tại Region A trả OSS 403; đơn hàng vẫn ghi nhận bình thường; không phát hiện mất dữ liệu, có workaround đọc bản lưu tạm.” Những con số này **chỉ là tình huống giảng dạy**.

### 22.1. Không chờ support mới xử lý SLO breach

Nếu lỗi ảnh hưởng khách hàng, làm incident response nội bộ: traffic shedding/rollback/circuit breaker/failover theo runbook, bảo đảm dữ liệu không bị ghi trùng. Support ticket là **kênh phối hợp chẩn đoán**, không thay thế trách nhiệm vận hành ứng dụng.

## 23. Mẫu hồ sơ support ticket đầy đủ

~~~text
TITLE:
[OSS][prod][cn-hangzhou] Intermittent AccessDenied on GetObject

ENVIRONMENT:
Alibaba Cloud product: OSS
Account / Organization: [provide only in secure ticket field]
Region: cn-hangzhou
Resource: [bucket / affected prefix redacted]
Client: Java 17, Spring Boot 3.x, OSS SDK version [actual version]
Network path: ACK pod -> VPC/private OSS endpoint (verified)

IMPACT:
Start UTC: 2026-11-29T02:15:00Z
End UTC / ongoing: 2026-11-29T02:27:00Z
Observed error rate: 38% of invoice downloads (example)
Business effect: invoices unavailable, order creation unaffected
Workaround: limited internal retry with backoff, no public exposure

EXPECTED:
Authorized role can read an existing invoice object.

ACTUAL:
HTTP 403, Code=AccessDenied, EC=[actual EC]
Alibaba Cloud request IDs:
- [ID 1 from x-oss-request-id, 2026-11-29T02:15:23Z]
- [ID 2 from OSSException.getRequestId(), timestamp]
Successful comparison request ID: [ID 3, if safe/relevant]

REPRODUCTION:
1. Use authorized application role from workload in Region.
2. Call OSS GetObject on a sandbox-safe representative object.
3. Observe error. Do not include access credentials or signed URL.

RECENT CHANGES:
- 02:05Z: RAM policy adjusted (change ticket ID)
- 02:12Z: Java deployment v2 completed (release ID)

CHECKS COMPLETED:
- Verified bucket Region and endpoint
- Verified object existence, KMS key state, SDK v4 signing
- Compared failing and successful roles
- Checked application trace + SLS log timestamps

EVIDENCE:
- redacted-error-response.json
- request-id-timeline.txt
- traces-links.txt (secure access)
- redacted-configuration-diff.txt

QUESTIONS FOR SUPPORT:
1. Which authorization condition rejected these specific RequestIds?
2. Is there any regional service-side event during the UTC window?
3. Which supported remediation can avoid weakening bucket policy?

CONTACT / UPDATE:
On-call team, next status checkpoint, ticket/incident reference.
~~~

Đây là **mẫu điền thông tin**, không chứa ID thật. Với ticket thuộc ECS/RDS/ALB, đổi trường và reproduction tương ứng; không copy `OSS GetObject` vào ticket khác. **Không gửi tài liệu bí mật chỉ để lấp đủ ô.**

## 24. Reproduction phải tối thiểu, có quyền và không phá dữ liệu

Một reproduction hữu ích đáp ứng:

1. Cùng **product, Region, endpoint, API version, operation**.
2. Cùng loại identity/permission điều kiện; có thể dùng role sandbox tương đương thay vì credential production.
3. Dùng resource **sandbox hoặc read-only** khi có thể.
4. Ghi expected-vs-actual, HTTP code, RequestId và UTC.
5. Chỉ thay **một yếu tố mỗi lần** để xác định nguyên nhân.
6. Nếu lỗi liên quan production data, trình bày rõ vì sao **không thể tái hiện** mà không gây rủi ro.
7. Không chạy `DeleteObject`, `ReleaseInstance`, `DropDatabase`, `ModifySecurityGroup` trên production chỉ để chứng minh lỗi.
8. Không post curl command chứa raw Authorization/token/signed URL.
9. Không tắt TLS verification hoặc mở SG `0.0.0.0/0` để “đi đường tắt”.
10. Ghi RequestId của **mỗi lần thử**, không dùng ID của operation mới để thay cho lỗi cũ.

### 24.1. Sử dụng cURL đúng mục đích

~~~bash
# Read-only request tới public/test object được phép.
curl -sS -D - -o /dev/null \
  -w 'http=%{http_code} duration=%{time_total}\n' \
  'https://example-bucket.oss-cn-hangzhou.aliyuncs.com/public/test.txt'
~~~

Lệnh này chỉ giúp kiểm tra operation GET tới **URL mẫu**; nó không tái hiện PUT/COPY/DELETE bị lỗi, không có authentication của production và không cho phép kết luận hệ thống thật đã phục hồi.

## 25. Timeline sự cố: lấy mốc có thể kiểm chứng

| UTC time | Sự kiện | Source | Độ tin cậy |
|---|---|---|---|
| 02:05:10 | RAM policy v3 apply | ActionTrail/change ticket | Đã xác nhận |
| 02:12:30 | Java v2 deploy | CI/CD commit/release ID | Đã xác nhận |
| 02:15:23 | OSS 403 RequestId A | OSS response/SDK | Đã xác nhận |
| 02:15:23 | App request APP-1 thất bại | SLS/ARMS | Đã xác nhận |
| 02:16:00 | 5xx tăng tới 38% | ARMS metrics | Đã xác nhận |
| 02:20:00 | Nghi ngờ IAM role change | On-call hypothesis | **Chưa xác nhận** |
| 02:27:00 | Rollback policy theo change approval | Audit | Đã xác nhận |
| 02:29:00 | SLI phục hồi | ARMS/SLS, synthetic test | Đã xác nhận |

Mốc là dữ liệu **giả định**. Cần giữ **timezone, nguồn gốc timestamp và clock skew**; một app node lệch đồng hồ 7 phút làm đối chiếu ID sai time window. Không che giấu những phép thử thất bại; giữ lần thay đổi/rollback nào đã xảy ra và người thực hiện.

## 26. Redaction: gửi đủ dữ liệu để chẩn đoán nhưng không lộ bí mật

| Dữ liệu | Xử lý trước khi gửi |
|---|---|
| **AccessKey ID/Secret, STS token, SessionToken** | **Không gửi**; revoke/rotate nếu đã lộ |
| HTTP `Authorization` / Cookie / Set-Cookie | Xóa giá trị, ghi `[REDACTED]` |
| Presigned URL/query signature | Chỉ gửi host/path đã che; bỏ query/token |
| DB password/JDBC URL chứa credential | Giữ loại DB/endpoint host cần thiết, xóa user/password |
| Customer names, email, phone, payment data | Remove/anonymize theo chính sách privacy |
| OSS object keys chứa PII | Chỉ giữ prefix không nhạy cảm hoặc pseudonym |
| Full account UID / resource IDs | Gửi **qua ticket được xác thực** khi thật sự cần, không trên public chat |
| Header `x-oss-request-id` / OpenAPI `RequestId` | Có thể cung cấp **đầy đủ trong ticket secure** |
| RAM `AccessDeniedDetail`/encoded diagnostic | Chỉ cung cấp theo hướng dẫn support qua kênh được duyệt |
| Code snippets | Loại credentials, endpoint private không cần thiết, customer payload |
| HAR/pcap | Lưu gốc ở restricted store; tạo bản **sanitized** đã review |
| SLS/ARMS direct links | Kiểm tra permission/expiry, không share public dashboard token |

Một chính sách dễ kiểm tra: **trích metadata có mục đích trước**, không “dump tất cả rồi tự hy vọng người nhận không đọc secret”. Nếu bắt buộc cần raw artifact để phân tích, dùng kênh upload bảo mật, retention và approval nội bộ; ghi ai được truy cập và khi nào phải xóa.

### 26.1. Redaction phải đi trước screenshot

Che token bằng công cụ chỉnh ảnh phải **thực sự xóa/flatten** vùng nhạy cảm; không chỉ vẽ một layer bán trong suốt có thể khôi phục. Không gửi SVG/PDF có raw text bí mật ở lớp ẩn. Với HAR/JSON, xóa trường ở **dữ liệu gốc được export ra bản chia sẻ**, không chỉ chỉnh hiển thị trong IDE.

## 27. Nộp ticket đúng kênh hỗ trợ

Theo tài liệu Alibaba Cloud After Sales Support cập nhật 02/06/2026:

1. Đăng nhập **Alibaba Cloud Console** bằng tài khoản có quyền quản lý ticket.
2. Trên thanh điều hướng, vào **Tickets → Submit Ticket** (tên menu có thể khác theo giao diện).
3. Chọn đúng **product và issue category**, mô tả impact, điền các thông tin cần thiết.
4. Dán các Request IDs đầy đủ đúng nguồn, UTC timestamp, Region, error Code/Message.
5. Đính kèm **bằng chứng đã redact**, giữ evidence gốc nội bộ theo policy.
6. Ghi steps to reproduce an toàn, các kiểm tra đã làm và câu hỏi cụ thể.
7. Sau khi gửi, lưu **ticket ID** trong incident record và chỉ định on-call/owner theo dõi.

**Mọi support plan có kênh ticket**, nhưng phone/web chat/TAM phụ thuộc cấp hỗ trợ (tài liệu hiện hành mô tả các kênh bổ sung ở Enterprise). Không hứa thời gian phản hồi cố định hoặc áp một SLA của plan cao hơn cho tài khoản chưa xác nhận. Nếu đang outage, dùng escalation channel **đúng support entitlement** cùng incident process nội bộ.

### 27.1. Gửi ticket không phải cấp quyền admin cho nhà cung cấp

Support có thể yêu cầu thêm thông tin/diagnostics. Chỉ cấp quyền truy cập sau khi xác thực danh tính, scope, thời hạn và approval; không gửi trực tiếp password hoặc AccessKey trong ticket. Nếu công cụ hỗ trợ yêu cầu encoded diagnostics, cung cấp **đúng trường/tài liệu** qua secure channel; không paste raw IAM policies có secret.

## 28. Phối hợp ticket hiệu quả sau khi đã gửi

Một ticket có thể kéo dài nhiều vòng; giữ cùng cấu trúc:

- **Known facts:** request IDs, timestamps, error codes, metric trends.
- **Hypotheses:** IAM condition, endpoint mismatch, regional quota — ghi rõ chưa được chứng minh.
- **Actions taken:** mỗi thay đổi có time/owner/change ID và outcome.
- **Requested action:** Alibaba kiểm tra request chain/quota/permission hay tư vấn sản phẩm.
- **Next update:** ai báo tiến độ nội bộ, mốc kiểm tra tiếp.
- **Escalation:** theo impact/plan, dùng ticket ID để tránh tạo nhiều case trùng.
- **Closure criteria:** API hoạt động, SLI đạt, business tests pass, không còn data inconsistency.

Không cập nhật “fixed” chỉ vì một request thành công. Nếu sự cố xảy ra ngẫu nhiên, cần **observation window** và số mẫu đủ. Một phản hồi từ Support chỉ xác nhận một nguyên nhân hạ tầng; với ứng dụng Java vẫn phải xác minh **idempotency, lost messages, payments và data integrity**.

## 29. Case study A: OSS 403 nhưng backend Java trả HTTP 500

**Tình huống giả định:** `POST /invoices` tạo hóa đơn, upload OSS bằng Java SDK; 38% requests thất bại sau một lần thay RAM role.

**Quan sát:**
1. Spring Boot app log `appRequestId=APP-91` và trace `TRACE-91`.
2. OSS SDK `OSSException` chứa `getRequestId()=OSS-91`, `getErrorCode()=AccessDenied`.
3. Response từ OSS có `x-oss-ec` cho biết lỗi cụ thể.
4. So role ARN/principal, bucket policy và KMS permission **qua hệ thống quyền nội bộ**, không gửi token.
5. Dùng OSS diagnostics/real-time logs tìm `request_id=OSS-91` nếu đã bật logs.
6. Đối chiếu ActionTrail gần thời điểm thay RAM policy và môi trường bị ảnh hưởng.
7. Sửa policy đúng action/resource condition, không cấp full bucket access.

**Bộ hồ sơ support:** OSS RequestId, EC, bucket/Region/prefix đã che, operation PutObject, SDK version, role type, UTC window, policy change ID, sanitized error, impact metrics.

**Xác nhận:** upload sandbox thành công, production order/invoice success rate đạt, không trùng invoice object. **RCA** cần chỉ ra chính sách nào thiếu quyền, không chỉ ghi “sửa OSS”.

## 30. Case study B: ECS `Forbidden.RAM` trong CI/CD

**Tình huống giả định:** pipeline thay mô tả Security Group của ECS sandbox, bị HTTP 403.

**Quan sát:**
1. API `ModifySecurityGroupAttribute` trả `Code=Forbidden.RAM` và RequestId `ECS-91`.
2. TeaException `getRequestId()` cho cùng giá trị nếu SDK parse response.
3. OpenAPI Troubleshoot theo RequestId chỉ ra `AuthAction` thiếu hoặc resource condition sai.
4. ActionTrail có thể phản ánh user/role đã gọi trong thời gian tương ứng.
5. Tài khoản thử bằng identity khác thành công **không chứng minh** automation role đúng.
6. Security team rà quyền tối thiểu cho đúng SG ID/resource group, không gán `AdministratorAccess`.
7. Rerun pipeline trên sandbox, giữ RequestId mới và phiên bản policy sau sửa.

**Hồ sơ support khi chưa tìm nguyên nhân:** ECS operation/Region, RequestId, `Forbidden.RAM`, principal type, redacted `AccessDeniedDetail`, policy version, exact time và ảnh hưởng deployment. Không gửi STS token hay full CI environment.

## 31. Case study C: ALB 502, client timeout, không có cloud RequestId

**Tình huống giả định:** Java API `GET /orders` thỉnh thoảng trả 502 qua ALB. Người dùng chỉ có `X-App-Request-Id=APP-220`. ALB access logs có `status=502`, `upstream_status=-`, request time và backend address; không có OpenAPI RequestId cho **data-plane request**.

Quy trình:
1. Tìm appRequestId trong Java/SLS logs và traceId trong ARMS nếu request tới app.
2. Tìm ALB access log theo Host/path/time, so `status/upstream_status/upstream_addr`.
3. Nếu backend không thấy request, kiểm tra target/SG/network/TLS/port/ALB backend protocol.
4. Nếu backend nhận rồi kẹt, xem JVM CPU/GC/Hikari pool/RDS slow queries và p95/p99.
5. Kiểm tra ALB access logging được bật trước thời điểm lỗi không; handshake failure có thể không xuất hiện.
6. Nếu cần Alibaba Cloud Support điều tra ALB, gửi **ALB instance/listener/server group ID, Region, UTC, client path/method, app ID, SLS ALB log references và network evidence**.
7. Không tạo một API call `DescribeLoadBalancerAttribute` chỉ để lấy RequestId rồi dùng mã đó làm ID của HTTP 502.

**Kết luận:** thiếu RequestId không làm hồ sơ vô giá trị; nhiều lỗi mạng phải dựa vào **timestamp, endpoint, topology, metrics và logs**.

## 32. Runbook xử lý từ cảnh báo tới đóng sự cố

~~~mermaid
flowchart TD
    A["Alert hoặc khách hàng báo lỗi"] --> B["Đánh giá impact và owner"]
    B --> C["Thu thập IDs đúng loại + UTC"]
    C --> D["Correlate SDK/OSS/ALB/SLS/ARMS/ActionTrail"]
    D --> E{"Có fix an toàn và đã xác minh?"}
    E -->|"Có"| F["Apply change theo runbook"]
    E -->|"Không"| G["Redact + Submit Ticket"]
    G --> H["Support response / additional diagnostics"]
    H --> F
    F --> I["Verify technical SLI + business invariants"]
    I --> J{"Đạt và ổn định trong observation window?"}
    J -->|"Không"| D
    J -->|"Có"| K["RCA / evidence retention / close incident"]
~~~

### Pha 1 — Preserve

- Ghi RequestId/EC/Code trước khi retry, vì stack trace/response có thể bị xoá.
- Chụp metric status/error rate theo UTC, lưu source of truth.
- Tránh restart/rotate logs trước khi có tối thiểu evidence, trừ khi cần ưu tiên khôi phục SLO.

### Pha 2 — Diagnose

- Xác định lỗi ở client/network, API auth, service response, proxy, Java/RDS hay business.
- Dùng OpenAPI Troubleshoot/OSS docs và ActionTrail khi phù hợp.
- So các lần fail và success có cùng Region/role/operation, tránh suy luận từ request khác.

### Pha 3 — Contact & mitigate

- Nếu chưa xác định/khắc phục, gửi ticket có câu hỏi rõ, không gửi dữ liệu bí mật.
- Khôi phục SLO bằng rollback/circuit breaker/traffic shift theo đúng approval.
- Lưu thay đổi đã làm trong ticket và incident, không chỉnh IAM/SG bừa.

### Pha 4 — Verify & learn

- Test đúng operation thành công, status/error rate hồi phục, Java/ACK/ALB/RDS health ổn.
- Kiểm tra DB/OSS/event queue consistency, transaction duplicates/missing effects.
- Đặt regression tests cho RequestId extraction, redaction, logging/tracing.
- Phân tích RCA, action owner và deadline, retention của artifacts.

## 33. Bài thực hành sandbox: tạo và xử lý hồ sơ hỗ trợ

**Phạm vi:** tài khoản Alibaba Cloud sandbox được cấp quyền, dịch vụ Spring Boot thử nghiệm có SLS/ARMS nếu sẵn. Không dùng dữ liệu khách hàng, không gửi ticket production giả để tiêu tốn nguồn lực hỗ trợ.

### Phần A — tạo evidence từ OpenAPI

1. Chọn API **read-only** như ECS `DescribeInstances` ở Region sandbox.
2. Ghi `RequestId` của response thành công, API operation, Region và UTC.
3. Tạo role sandbox thiếu quyền `DescribeSecurityGroupAttribute` có chủ đích (nếu được phê duyệt) và gọi API; ghi `Forbidden.RAM` + RequestId.
4. Tra OpenAPI Troubleshoot và mã lỗi; lưu screenshot/JSON đã redact.
5. Nếu có ActionTrail event, đối chiếu principal/action/time; nếu không, ghi limitations.

### Phần B — OSS

1. Dùng OSS bucket sandbox riêng, object test không nhạy cảm.
2. Gọi GET/HEAD hợp lệ, đọc `x-oss-request-id` từ Response headers.
3. Cấu hình policy sandbox tạo `AccessDenied` có kiểm soát, ghi `OSSException.getRequestId()` và `getErrorCode()`.
4. Tra OSS logs theo `request_id` nếu đã bật; nếu chưa bật, ghi tính năng không retroactive.
5. Phân biệt `EC` với `RequestId` và không lấy RequestId GET thay cho lỗi PUT.

### Phần C — Java/SLS/ARMS

1. Thêm Spring Boot filter tạo `X-App-Request-Id`, log dưới MDC.
2. Ghi một event cloud call có `appRequestId, cloudService, operation, attempt, providerRequestId`.
3. Nếu ARMS đã cấu hình, kiểm tra correlation `traceId` trong SLS.
4. Mô phỏng client timeout đến endpoint test và chứng minh `providerRequestId=null` khi không có response.
5. Thử retry 3 attempts, giữ ID lỗi đầu, ID thành công cuối, đánh dấu attempt không có ID.

### Phần D — hồ sơ và security

1. Điền mẫu ticket ở phần 23 với **dữ liệu giả, không thật sự gửi nếu không có incident**.
2. Tạo hai artifacts: bản gốc restricted, bản redact để chia sẻ.
3. Kiểm tra bản redact không còn Authorization, Cookie, STS token, signature, object key PII.
4. Đặt time window UTC, code/RequestIds và impact metrics.
5. Viết runbook đóng incident dựa trên API + business SLI; không chỉ “support replied”.
6. Cleanup **chỉ** các resource sandbox, lưu bằng chứng theo retention; không xóa shared project/bucket/RDS.

**Tiêu chí đạt:** phân loại đúng ID, lỗi không có provider ID được mô tả trung thực, evidence đủ để tái hiện hoặc thu hẹp nguyên nhân, không lộ secret, có timeline và acceptance/cleanup.

## 34. Ma trận kiểm thử chấp nhận

| ID | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| S01 | OpenAPI thành công có `RequestId` | Lưu đúng ID và operation |
| S02 | OpenAPI `Forbidden.RAM` | Lưu Code/RequestId/UTC/role |
| S03 | Console popup lỗi có Request ID | Sao chép đầy đủ, không tự rút ngắn |
| S04 | Console Network filter không thấy `api.json` | Tìm endpoint khác, không tự kết luận thiếu request |
| S05 | CLI `DescribeInstances` thành công | Lấy RequestId trong output hợp lệ |
| S06 | CLI DNS fail trước HTTP | Không sinh provider RequestId giả |
| S07 | TeaException `getRequestId()` | Log ID/code, không log raw token/data |
| S08 | SDK wrapper làm mất exception cause | Fix để bảo tồn evidence |
| S09 | OSS error XML có `RequestId/EC` | Phân biệt ID và error code |
| S10 | OSS browser GET có `x-oss-request-id` | Đọc đúng response request |
| S11 | OSS PutObject success | Lấy result.getRequestId() |
| S12 | OSS client network failure | Ghi exception và `unavailable` |
| S13 | GET mới thành công khi PUT cũ lỗi | Không dùng GET ID thay PUT ID |
| S14 | SDK retry 503 rồi success | Giữ RequestIds cho mỗi attempt nhìn thấy |
| S15 | Read timeout sau request PUT | Không kết luận operation chưa thực hiện |
| S16 | RDS JDBC SQL exception | Dùng SQLState/vendor code, không gán OpenAPI RequestId |
| S17 | ActionTrail có audit event tương ứng | Xác minh role/action/time; ghi event riêng |
| S18 | Không có ActionTrail event | Ghi giới hạn phạm vi/retention |
| S19 | ARMS traceId hiện diện | Không đổi tên thành providerRequestId |
| S20 | Spring filter sinh app ID | Không chấp nhận header client chưa được xác thực |
| S21 | Async Java executor mất MDC | Test propagation hoặc đánh dấu missing correlation |
| S22 | ALB `slb_xtrace` xuất hiện | Không coi là OpenAPI ID |
| S23 | ALB TLS handshake fail | Không giả định có HTTP access log |
| S24 | SLS query request_id trả 0 | Kiểm tra Region/index/ingest/retention |
| S25 | Chụp screenshot có AccessKey | Redaction gate FAIL |
| S26 | HAR chứa Cookie/Bearer | Không gửi raw HAR |
| S27 | Ticket thiếu Region/UTC | Hồ sơ chưa đủ |
| S28 | Ticket ghi “P0” nhưng không có impact | Yêu cầu impact & plan-appropriate severity |
| S29 | Ticket có nhiều RequestIds nhưng không có thời gian | Bổ sung timeline và operations |
| S30 | Ticket đã đóng nhưng 5xx còn cao | Incident chưa đạt acceptance |
| S31 | Case OSS AccessDenied | Có EC/RequestId/bucket policy context |
| S32 | Case ECS RAM | Có AuthAction/principal/request ID, không grant admin |
| S33 | Case ALB 502 | Có access log/upstream/trace dù không có OpenAPI ID |
| S34 | API retry non-idempotent sau timeout | Phải kiểm tra side effects |
| S35 | Cleanup sandbox | Chỉ xóa đúng tài nguyên thử nghiệm |

## 35. Checklist production trước khi liên hệ hỗ trợ

- [ ] Đã xác định product, endpoint, Region, account (qua kênh secure) và resource IDs.
- [ ] Có UTC timestamp chính xác và start/end time window.
- [ ] Có API operation/method, HTTP status, `Code`, `Message` và EC nếu OSS.
- [ ] RequestId được lấy **từ chính response lỗi liên quan**, không từ request mới.
- [ ] Nếu không có provider ID, ghi rõ lý do/unknown stage và client/network evidence.
- [ ] Có appRequestId, traceId, retries và mối liên hệ giữa từng attempt.
- [ ] Có tỷ lệ lỗi, mức ảnh hưởng khách hàng, business impact và workaround.
- [ ] Đã tra OpenAPI Troubleshoot/OSS docs/ActionTrail nếu có quyền và phù hợp.
- [ ] Đã kiểm tra SLS/ARMS Region, logging enabled, index và retention.
- [ ] Các log/trace/headers đã loại token, signed URL, passwords, PII và dữ liệu nhạy cảm.
- [ ] Raw evidence được bảo vệ và có controlled access/retention.
- [ ] Reproduction có quyền, dùng sandbox/read-only khi có thể, không gây tác dụng phụ.
- [ ] Đã tách known facts, hypotheses và actions taken.
- [ ] Có last known good và recent changes kèm commit/change ticket.
- [ ] Hồ sơ có câu hỏi cụ thể để Alibaba Cloud Support kiểm tra.
- [ ] Nộp ticket qua Console đúng product/issue category và cấp hỗ trợ.
- [ ] Có owner/on-call, next update time và escalation path đúng entitlement.
- [ ] Khắc phục được test qua API/HTTP, error rate, latency và business invariants.
- [ ] Ticket closure kèm RCA, prevention, retention, không chỉ “trả lời đã nhận”.

## 36. Câu hỏi tự kiểm tra

1. Vì sao một RequestId không thể thay thế impact, Region và UTC timestamp?
2. `x-oss-request-id` khác `x-oss-ec` ở điểm nào?
3. Nếu SSL handshake fail trước khi OSS nhận request, có RequestId không?
4. Có thể lấy RequestId từ những vị trí nào trong Console DevTools?
5. Những field nào quan trọng trong OpenAPI `Forbidden.RAM`?
6. Tại sao không cấp full admin khi `AuthAction` thiếu quyền?
7. TeaException cung cấp các accessor nào hỗ trợ chẩn đoán?
8. `OSSException` khác `ClientException` về khả năng có server RequestId?
9. Tại sao không dùng RequestId của lần GET mới để giải thích lần PUT lỗi?
10. Một business request có thể có bao nhiêu provider RequestIds khi retry?
11. Tại sao timeout không chứng minh thao tác PUT/Create chưa được server thực hiện?
12. `traceId` của ARMS khác `RequestId` của ECS ra sao?
13. `slb_xtrace` có thể dùng để tra `ModifyListener` không?
14. Với RDS JDBC SQLException, cần lấy thông tin nào thay OpenAPI RequestId?
15. Khi không có SLS log, những yếu tố nào có thể là nguyên nhân?
16. Mã ứng dụng `X-App-Request-Id` có nên tin trực tiếp từ client bên ngoài không?
17. Tại sao MDC có thể mất khi Java chuyển sang `@Async`?
18. ActionTrail eventId có mặc nhiên giống API RequestId cho mọi API không?
19. Khi nào phải dùng UTC thay vì “9 giờ sáng” trong ticket?
20. Những dữ liệu nào cần xóa khỏi HAR trước khi hỗ trợ được phép xem?
21. Tại sao screenshot che token bằng layer mờ không đủ an toàn?
22. Một support ticket tốt phải có những mục bắt buộc nào?
23. Hỗ trợ phone/chat có mặc định với Basic Support không?
24. Trong lỗi OSS 403, EC và RAM policy được dùng thế nào để chẩn đoán?
25. Trong ALB 502, cần gửi gì khi không có OpenAPI RequestId?
26. Vì sao ticket có thông báo “resolved” chưa chắc business incident đã hết?
27. Cần kiểm tra gì trước khi retry API tạo tài nguyên sau read timeout?
28. Nếu không có quyền mở ActionTrail hoặc SLS, nên làm thế nào?
29. Khi nào nên escalation theo support entitlement?
30. Tiêu chí nào cho phép đóng incident và lưu hồ sơ RCA?

## 37. Tài liệu tham khảo chính thức

Những liên kết dưới đây là hướng dẫn gốc của Alibaba Cloud và các tiêu chuẩn logging/tracing, được đối chiếu theo nội dung năm 2026. **UI, SDK/API versions, Region, support-plan entitlements, retention và billing có thể thay đổi**; kiểm tra cấu hình thực của tài khoản trước khi thao tác.

### OpenAPI, Request ID và support

- [OpenAPI Explorer — Get the RequestId of an API request](https://www.alibabacloud.com/help/en/openapi/support/how-to-get-requestid) — Console F12/Network, OpenAPI Explorer, Java SDK TeaException, CLI, ActionTrail và Troubleshoot.
- [OpenAPI Explorer — Troubleshooting API calls](https://www.alibabacloud.com/help/en/openapi/troubleshooting) — cách tra Code/RequestId và gợi ý chẩn đoán.
- [Alibaba Cloud After Sales Support — How to request support](https://www.alibabacloud.com/help/en/after-sales-support/latest/how-do-i-request-support-from-alibaba-cloud) — Tickets → Submit Ticket và kênh hỗ trợ theo plan.
- [Alibaba Cloud ActionTrail documentation](https://www.alibabacloud.com/help/en/actiontrail/) — audit events và lịch sử thao tác control-plane.

### OSS RequestId/error và chẩn đoán

- [OSS — Error responses](https://www.alibabacloud.com/help/en/oss/user-guide/overview-14) — `x-oss-request-id`, `x-oss-ec`, `RequestId`, `EC` và `RecommendDoc`.
- [OSS — Obtain a request ID](https://www.alibabacloud.com/help/en/oss/user-guide/obtain-request-ids) — browser, Java SDK, ossutil và logs.
- [OSS — Monitoring, diagnosis and troubleshooting](https://www.alibabacloud.com/help/en/oss/user-guide/monitoring-diagnosis-and-troubleshooting) — liên kết server ID/timestamp và request evidence.
- [Alibaba Cloud SLS documentation](https://www.alibabacloud.com/help/en/sls/) — log collection, query, field indexes và retention.

### ALB, ARMS và Java logging

- [ALB — Access logs](https://www.alibabacloud.com/help/en/slb/application-load-balancer/access-logs) — `status`, `upstream_status`, `slb_xtrace`, Logstore và trường hợp không có log trước HTTP.
- [ARMS — Associate trace IDs with Java business logs](https://www.alibabacloud.com/help/en/arms/application-monitoring/use-cases/associate-trace-ids-with-business-logs-for-a-java-application) — MDC/agent/edition và SLS.
- [ARMS — Log analysis](https://www.alibabacloud.com/help/en/arms/application-monitoring/user-guide/log-analysis) — cách liên kết ARMS traces và SLS logs.
- [ARMS — Trace query](https://www.alibabacloud.com/help/en/arms/application-monitoring/user-guide/trace-query) — tìm theo traceId và operation.
- [Spring Boot — Logging](https://docs.spring.io/spring-boot/reference/features/logging.html) — logging frameworks/context.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/) — phân biệt traceparent/traceId với custom request ID.

**Ghi nhớ:** **Alibaba Cloud Request ID** phải được lấy từ **phản hồi của đúng dịch vụ và đúng request**. Khi không có ID, báo trung thực rằng **không nhận được provider RequestId**, rồi cung cấp timestamp UTC, endpoint, error class và network evidence. Hồ sơ hỗ trợ hiệu quả phải có **product/Region/operation, RequestId(s), Code, impact, reproduction, timeline, evidence đã redact và câu hỏi cụ thể**. Sau khi hỗ trợ cung cấp hướng xử lý, nhóm vận hành vẫn phải **xác minh SLO, dữ liệu và nghiệp vụ** trước khi đóng sự cố.



