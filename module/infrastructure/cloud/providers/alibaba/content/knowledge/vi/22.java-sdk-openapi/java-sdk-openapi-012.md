# Request ID, log an toàn và che thông tin xác thực

## 1. Bối cảnh và mục tiêu học tập

Khi ứng dụng Spring Boot gọi Alibaba Cloud qua Java SDK để truy vấn ECS, quản lý VPC, thao tác OSS hoặc kiểm tra tài nguyên, một lỗi `403`, timeout hay lỗi tham số thường chỉ xuất hiện tại tầng ứng dụng. Nếu chỉ ghi `API failed`, nhóm vận hành khó biết yêu cầu nào thất bại. Ngược lại, nếu bật log toàn bộ HTTP request/response để tìm lỗi, ứng dụng có thể làm lộ AccessKey, STS token, chữ ký, URL có chữ ký hoặc dữ liệu người dùng.

Bài này thuộc chương **SDK và OpenAPI cho Java** trong mô-đun **CLOUD_PROVIDERS_ALIBABA**. Trọng tâm là thiết kế khả năng truy vết cuộc gọi OpenAPI trong Java mà vẫn giữ an toàn thông tin xác thực. Sau bài học, người học có thể:

- Phân biệt `RequestId` do Alibaba Cloud trả về, mã tương quan nội bộ của ứng dụng và trace ID của hệ thống quan sát.
- Lấy `RequestId` trong đường thành công, lỗi nghiệp vụ và hiểu vì sao timeout có thể không có `RequestId`.
- Thiết kế log có cấu trúc, chỉ ghi những trường cần điều tra sự cố; không ghi nguyên request, response hay exception chứa dữ liệu chưa kiểm duyệt.
- Nhận diện thông tin xác thực trong header, URL, body, cấu hình, exception và thực hiện che/xóa trước khi ghi log.
- Dùng `RequestId` để tra cứu sự cố bằng OpenAPI Troubleshoot, đối chiếu nhật ký kiểm toán khi cần và kiểm thử khả năng chống rò rỉ thông tin.

Ví dụ sử dụng **Alibaba Cloud Java SDK V2.0 (Tea SDK)** và API `DescribeInstances` của ECS. SDK OSS độc lập, API Gateway và các sản phẩm khác có thể dùng kiểu đối tượng hoặc tên header khác; luôn đối chiếu tài liệu của sản phẩm đang tích hợp.

## 2. `RequestId` dùng để làm gì?

`RequestId` là định danh mà phía Alibaba Cloud gắn cho một lần xử lý yêu cầu OpenAPI. Nó giúp định vị một yêu cầu trong hệ thống của nhà cung cấp khi điều tra lỗi. Trong nhiều OpenAPI, trường này nằm ở `RequestId` của response body; tùy API cũng có thể thấy ở HTTP header `x-acs-request-id`. Các sản phẩm khác, chẳng hạn OSS hay API Gateway, có quy ước header riêng nên không nên viết logic phụ thuộc cứng vào một tên header cho mọi sản phẩm.

Không đồng nhất `RequestId` với các định danh khác:

| Định danh | Ai tạo? | Phạm vi và cách dùng |
| --- | --- | --- |
| `requestId` của Alibaba Cloud | Dịch vụ Alibaba Cloud xử lý OpenAPI | Tra cứu một yêu cầu ở phía nhà cung cấp; có thể chỉ xuất hiện khi đã nhận được phản hồi từ dịch vụ. |
| `callId` hoặc `correlationId` | Ứng dụng Java | Liên kết log của một thao tác nghiệp vụ xuyên qua bước gọi SDK, kể cả khi không nhận được response. |
| `traceId` / `spanId` | Hệ thống distributed tracing | Liên kết các đoạn xử lý trong hệ thống phân tán; không thay thế được `RequestId` của nhà cung cấp. |
| `clientToken` hoặc khóa idempotency, nếu API hỗ trợ | Ứng dụng gọi API | Ngăn tạo thao tác trùng lặp khi retry; mục tiêu khác với truy vết và không phải mọi API đều hỗ trợ. |

Ví dụ một thao tác "đọc danh sách ECS" có thể có `callId=78e…` ở ứng dụng và `requestId=EB2D…` ở Alibaba Cloud. Khi SDK tự retry, cùng một `callId` có thể bao phủ nhiều lần thử gửi yêu cầu, mỗi lần được máy chủ tiếp nhận có thể có `RequestId` khác nhau. Response cuối cùng không nhất thiết cho phép truy xuất mọi `RequestId` của các lần thử trước.

```mermaid
sequenceDiagram
    participant U as Ứng dụng gọi
    participant A as Java/Spring Boot
    participant C as Alibaba Cloud OpenAPI
    U->>A: Yêu cầu nghiệp vụ (correlationId)
    A->>A: Tạo callId, bắt đầu đo thời gian
    A->>C: SDK: DescribeInstances
    alt Thành công hoặc lỗi nghiệp vụ có phản hồi
        C-->>A: Response/error + RequestId
        A->>A: Log callId + RequestId + kết quả
    else Lỗi mạng, không nhận được phản hồi
        A->>A: Log callId + loại lỗi; RequestId=unavailable
    end
    A-->>U: Kết quả hoặc lỗi an toàn
```

**Giới hạn quan trọng:** `RequestId` là dữ liệu phục vụ điều tra, không phải bằng chứng một thay đổi đã được hoàn tất hay bằng chứng danh tính người gọi. Với thao tác tạo/sửa/xóa tài nguyên, vẫn phải kiểm tra trạng thái thực tế của tài nguyên và cơ chế idempotency của API tương ứng.

## 3. Thu thập `RequestId` theo từng kết quả gọi SDK

### 3.1. Thành công

Với các response model của Java SDK V2.0 có trường `RequestId`, có thể đọc qua đối tượng `body`:

```java
DescribeInstancesResponse response = client.describeInstances(request);
String requestId = response.getBody().getRequestId();
```

Lưu ý rằng cấu trúc phản hồi được **sinh theo từng OpenAPI**. Khi dùng operation khác, cần kiểm tra lớp `*Response` và `*ResponseBody` tương ứng thay vì giả định mọi API đều có phương thức giống nhau. Không in toàn bộ `response.getBody().toMap()`, `response.toString()` hay JSON để lấy một trường duy nhất; các đối tượng phản hồi khác có thể mang dữ liệu nhạy cảm.

### 3.2. Lỗi nghiệp vụ (`TeaException`)

Java SDK V2.0 sử dụng `com.aliyun.tea.TeaException` cho lỗi do dịch vụ trả về, ví dụ sai quyền RAM, thiếu tham số hoặc xung đột tài nguyên. Thông tin thường có:

- `getCode()`: mã lỗi của API, chẳng hạn `Forbidden.RAM` hoặc `InvalidParameter`.
- `getMessage()`: nội dung lỗi, thường có cả Request ID, nhưng có thể chứa dữ liệu đầu vào hoặc chi tiết nội bộ nên **không ghi nguyên văn** vào log chia sẻ rộng.
- `getData()`: chi tiết lỗi trả về; có thể chứa `RequestId`, `Recommend`, `AccessDeniedDetail` và thông tin bổ sung. Không ghi trực tiếp toàn bộ map này.
- `getRequestId()`: phương thức lấy trực tiếp ID được minh họa trong tài liệu OpenAPI hiện hành; khi làm việc với phiên bản SDK cụ thể cần kiểm tra phương thức có sẵn hoặc lấy trường `RequestId` từ dữ liệu lỗi.

Khi đã có exception, chỉ trích xuất những trường cần thiết vào log: loại lỗi, mã lỗi đã chuẩn hóa và ID an toàn. `AccessDeniedDetail` có thể chứa thông tin định danh/quyền của tài khoản và thông điệp chẩn đoán mã hóa; chỉ chuyển cho công cụ chẩn đoán hoặc đội hỗ trợ qua kênh được phép khi thực sự cần.

### 3.3. Lỗi kết nối (`TeaUnretryableException`)

`TeaUnretryableException` thường xuất hiện khi lỗi kết nối, DNS hoặc timeout kéo dài sau các lần retry của SDK. Ở tình huống máy khách chưa nhận được phản hồi từ máy chủ, **không thể tự suy ra một `RequestId` hợp lệ**. Ghi `requestId=unavailable` cùng `callId`, operation, loại lỗi, thời lượng và thời điểm để điều tra mạng, endpoint, timeout hoặc retry policy.

Một số tài liệu giới thiệu `getLastRequest()` để hỗ trợ kiểm tra lần gửi cuối, nhưng đối tượng này có thể chứa URL, header và chi tiết yêu cầu. **Không serialize hoặc đẩy đối tượng `lastRequest` vào hệ thống log**; chỉ kiểm tra cục bộ dưới quyền hạn thích hợp và rút ra những trường đã được cho phép.

## 4. Thiết kế log an toàn theo danh sách cho phép

Log có cấu trúc (structured logging) giúp truy vấn theo trường ổn định, tránh phải tìm chuỗi tự do. Một bản ghi tối thiểu cho mỗi lệnh gọi OpenAPI có thể chứa:

| Trường | Ví dụ | Quy tắc |
| --- | --- | --- |
| `timestamp` | `2026-11-29T03:10:00Z` | Dùng mốc UTC rõ múi giờ. |
| `cloud` / `product` | `alibaba` / `ecs` | Giá trị từ danh sách cho phép. |
| `operation` | `DescribeInstances` | Tên API, không trộn dữ liệu tham số. |
| `region` | `cn-hangzhou` | Chỉ ghi khi phù hợp chính sách và đã kiểm soát giá trị. |
| `callId` / `traceId` | UUID / trace ID | Phục vụ tương quan log của ứng dụng. |
| `requestId` | UUID do API trả về hoặc `unavailable` | Chỉ ghi ID, không ghi nguyên response. |
| `outcome` / `errorCode` | `success`, `business_error`, `transport_error` / `Forbidden.RAM` | Chuẩn hóa mã; không copy toàn bộ error message. |
| `durationMs` | `184` | Thời gian từ trước khi gọi đến khi nhận kết quả. |

Không cần ghi cùng lúc tất cả các trường trong mọi hệ thống. Ưu tiên **cho phép rõ từng trường**; chỉ đưa thêm `resourceId`, `accountId`, `userId` hoặc địa chỉ IP khi có mục đích vận hành xác định, chính sách lưu trữ và kiểm soát truy cập. Ngay cả một ID không phải mật khẩu cũng có thể là thông tin nội bộ không phù hợp với log công khai.

Ví dụ log tốt (giá trị định danh minh họa, không phải kết quả gọi thực tế):

```json
{
  "timestamp": "2026-11-29T03:10:00Z",
  "cloud": "alibaba",
  "product": "ecs",
  "operation": "DescribeInstances",
  "callId": "f2d97e5a-e7b6-4450-8cc6-b54bec19d2a1",
  "requestId": "EB2D2E3C-DE2D-5ABD-8F40-7FA3E6D31AF4",
  "outcome": "business_error",
  "errorCode": "Forbidden.RAM",
  "durationMs": 184
}
```

Ví dụ **không được dùng** trong ứng dụng sản xuất:

```java
// Có thể làm lộ thông tin xác thực và dữ liệu trả về.
log.debug("request={}", request);
log.debug("response={}", response);
log.error("Alibaba API failed; config={}; error={}", config, exception, exception);
log.debug("HTTP headers={}, url={}, body={}", headers, url, body);
```

Lý do: nhiều lớp `toString()` và logger HTTP tự chuyển đối tượng thành chuỗi, khiến token hoặc chữ ký bị ghi vào log kể cả khi lập trình viên không gọi tên trường bí mật. Log có thể bị gửi tiếp tới SLS, hệ thống phân tích hoặc hệ thống cảnh báo với quyền truy cập rộng hơn ứng dụng gốc.

## 5. Ví dụ Java SDK V2.0: ghi log thành công, lỗi nghiệp vụ và lỗi mạng

Ví dụ dùng ECS `DescribeInstances` để minh họa **cách ghi log**, không thực hiện thay đổi tài nguyên. Phần phụ thuộc cần có: SDK `com.aliyun:alibabacloud_ecs20140526`, thư viện credentials tương thích, `tea` và SLF4J (thường do Spring Boot cung cấp). Lấy phiên bản tương thích từ trang hướng dẫn hoặc mã mẫu của OpenAPI Explorer; không khóa một số phiên bản không được kiểm chứng.

Thông tin xác thực được SDK đọc qua credential provider chain, không gắn cứng AccessKey trong mã:

```java
import com.aliyun.credentials.Client; // Credential client; khác với ECS Client
import com.aliyun.teaopenapi.models.Config;

com.aliyun.credentials.Client credentials = new Client();
Config config = new Config()
        .setCredential(credentials)
        .setEndpoint("ecs.cn-hangzhou.aliyuncs.com");
com.aliyun.ecs20140526.Client ecs =
        new com.aliyun.ecs20140526.Client(config);
```

Trong môi trường triển khai trên ECS hoặc nền tảng phù hợp, ưu tiên role và STS credentials ngắn hạn. Cần cấp đúng quyền đọc ECS theo nguyên tắc ít đặc quyền nhất, cấu hình endpoint và region khớp nhau. **Không log đối tượng `credentials` hoặc `config`.**

Lớp sau gom log theo một cấu trúc nhất quán. Phương thức chỉ đọc danh sách ECS; `callId` được tạo tại đầu cuộc gọi. Ví dụ dùng `getData()` để có thể kiểm soát riêng trường `RequestId`, tránh log toàn bộ exception:

```java
import com.aliyun.ecs20140526.models.DescribeInstancesRequest;
import com.aliyun.ecs20140526.models.DescribeInstancesResponse;
import com.aliyun.tea.TeaException;
import com.aliyun.tea.TeaUnretryableException;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import java.util.Map;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

public final class EcsRequestLogger {
    private static final Logger LOG = LoggerFactory.getLogger(EcsRequestLogger.class);

    private final com.aliyun.ecs20140526.Client ecs;

    public EcsRequestLogger(com.aliyun.ecs20140526.Client ecs) {
        this.ecs = ecs;
    }

    public DescribeInstancesResponse describeInstances(String regionId) throws Exception {
        String callId = UUID.randomUUID().toString();
        long start = System.nanoTime();

        try {
            DescribeInstancesRequest request = new DescribeInstancesRequest()
                    .setRegionId(regionId);
            DescribeInstancesResponse response = ecs.describeInstances(request);
            String requestId = response.getBody() == null
                    ? "unavailable"
                    : safeId(response.getBody().getRequestId());

            LOG.info("cloud=alibaba product=ecs operation=DescribeInstances "
                            + "outcome=success callId={} requestId={} durationMs={}",
                    callId, requestId, elapsedMs(start));
            return response;

        } catch (TeaUnretryableException ex) {
            // Chưa chắc đã nhận response: không suy đoán RequestId.
            LOG.warn("cloud=alibaba product=ecs operation=DescribeInstances "
                            + "outcome=transport_error callId={} requestId=unavailable durationMs={}",
                    callId, elapsedMs(start));
            throw ex;

        } catch (TeaException ex) {
            // Chỉ chọn ID và mã lỗi; tuyệt đối không log ex.getData(),
            // ex.getMessage() hay bản thân ex vào log thông thường.
            LOG.warn("cloud=alibaba product=ecs operation=DescribeInstances "
                            + "outcome=business_error callId={} requestId={} errorCode={} durationMs={}",
                    callId, requestIdFrom(ex), safeErrorCode(ex.getCode()), elapsedMs(start));
            throw ex;
        }
    }

    private static long elapsedMs(long start) {
        return TimeUnit.NANOSECONDS.toMillis(System.nanoTime() - start);
    }

    private static String requestIdFrom(TeaException ex) {
        Map<String, ?> data = ex.getData();
        if (data == null) return "unavailable";
        Object id = data.containsKey("RequestId")
                ? data.get("RequestId") : data.get("requestId");
        return safeId(id);
    }

    private static String safeId(Object value) {
        if (!(value instanceof String)) return "unavailable";
        String id = (String) value;
        // Chỉ cho ký tự thường gặp trong RequestId và giới hạn độ dài.
        return id.matches("[A-Za-z0-9_-]{8,128}") ? id : "unavailable";
    }

    private static String safeErrorCode(String value) {
        if (value == null) return "unknown";
        return value.matches("[A-Za-z0-9._-]{1,100}") ? value : "unknown";
    }
}
```

**Phạm vi của ví dụ:** `throws Exception` để tầng nghiệp vụ phía trên tự quyết định phục hồi hay trả lỗi. Khi xây dựng REST API, tầng xử lý lỗi cuối phải trả thông báo an toàn như `Không thể truy vấn ECS; mã tham chiếu: <callId>`, đồng thời tránh tự động đưa nguyên `TeaException`/stack trace ra response HTTP hoặc log của bộ xử lý lỗi toàn cục. Trong ứng dụng thật, nên nhận `correlationId` từ request context hoặc tracing hiện có thay vì tạo ID mới ở mọi lớp.

Ví dụ trên minh họa một phép gọi độc lập; số lần retry do SDK thực hiện bên trong không được thể hiện chi tiết. `safeId` chỉ đảm bảo định dạng trước khi log, **không** xác minh nguồn gốc hoặc độ tin cậy của ID. Với SDK phiên bản có `TeaException#getRequestId()`, có thể đọc trực tiếp trường đó thay vì xem map; luôn kiểm thử bằng phiên bản dependency thực tế.

## 6. Che thông tin xác thực: nên xóa gì và xóa ở đâu?

### 6.1. Phân loại thông tin

| Nhóm dữ liệu | Ví dụ | Cách xử lý với log vận hành |
| --- | --- | --- |
| **Bí mật xác thực** | `AccessKeySecret`, `SecurityToken` (STS), `Authorization`, bearer token, mật khẩu, private key, cookie phiên | Không ghi. Xóa hoàn toàn hoặc thay bằng `[REDACTED]` trước khi vào logger. |
| **Vật liệu ký và đường dẫn mang chữ ký** | `Signature`, `x-acs-security-token`, presigned URL, canonical request, query chứa credential | Không ghi nguyên vẹn, kể cả ở DEBUG hoặc trong exception. |
| **Định danh xác thực** | `AccessKeyId`, principal/account ID, tên role | Mặc định không ghi; chỉ khi có yêu cầu kiểm toán, phân quyền rõ ràng và quy tắc che phù hợp. |
| **Dữ liệu nghiệp vụ/cá nhân** | số điện thoại, email, nội dung SMS, tên object OSS, body yêu cầu hoặc phản hồi | Không ghi mặc định; nếu cần, chọn trường tối thiểu, ẩn hoặc băm theo chính sách dữ liệu. |
| **Thông tin hỗ trợ chẩn đoán** | tên sản phẩm, operation, thời lượng, loại kết quả, mã lỗi, `RequestId`, `callId` | Cho phép sau khi chuẩn hóa và giới hạn độ dài. |

Ví dụ, bản ghi `Authorization: ACS3-HMAC-SHA256 Credential=... Signature=...` có thể lộ dữ liệu dùng cho xác thực. Tương tự, URL đã ký cho OSS có thể cấp quyền truy cập trong thời hạn hiệu lực; chỉ xóa `AccessKeySecret` khỏi cấu hình vẫn chưa đủ nếu URL đó xuất hiện trong access log.

### 6.2. Áp dụng che/xóa tại nhiều lớp

1. **Ở nguồn dữ liệu:** dùng credential provider/role thay vì hardcode bí mật. Không truyền secret qua chuỗi log, message của exception hoặc tham số URL nghiệp vụ.
2. **Ở lớp SDK/HTTP client:** tắt ghi body/header thô trong môi trường vận hành; nếu cần bật tạm để điều tra, phải có cơ chế lọc trước khi phát log. Kiểm tra cả interceptor, proxy, APM agent và công cụ bắt request.
3. **Ở logger ứng dụng:** ghi các trường từ danh sách cho phép. Với cấu trúc lồng nhau, che bằng khóa trong DTO/map **trước** khi serialize; không dựa hoàn toàn vào regex chạy sau khi log đã được tạo.
4. **Ở hệ thống thu thập log:** thêm bộ lọc/phát hiện rò rỉ làm lớp bảo vệ bổ sung, giới hạn quyền truy cập, thời gian lưu giữ và xuất dữ liệu. Không coi việc che ở pipeline là cách thay thế kiểm soát tại nguồn.
5. **Ở giao diện trả lỗi và cảnh báo:** chỉ đưa thông điệp an toàn và mã tham chiếu; webhook, chatops và thông báo lỗi cũng là nơi có thể làm lộ bí mật.

Minh họa chính sách chọn trường khi chuẩn hóa một map metadata để ghi log:

```java
// Minh họa nguyên tắc allowlist: KHÔNG nhận nguyên toàn bộ headers vào logger.
Map<String, Object> logFields = new java.util.LinkedHashMap<>();
logFields.put("operation", "DescribeInstances");
logFields.put("requestId", safeRequestIdFromResponse); // Giá trị đã chuẩn hóa
logFields.put("durationMs", durationMs);
logFields.put("outcome", "success");
// Không thêm Authorization, x-acs-security-token, AccessKeyId, URL, body.
```

Nếu yêu cầu nghiệp vụ bắt buộc hiển thị phần cuối của một định danh, hãy định nghĩa riêng quy tắc mask, ví dụ `LTAI********XY` cho **định danh** AccessKey sau khi được phép ghi. Không áp dụng kiểu "giữ 4 ký tự cuối" cho AccessKey Secret hoặc STS token: các loại này cần bị loại bỏ hoàn toàn khỏi log.

## 7. Quy trình xử lý một sự cố thực tế

Giả sử dịch vụ quản trị ECS gặp lỗi khi truy vấn `DescribeInstances` trên region `cn-hangzhou`.

1. **Tìm bản ghi ứng dụng** theo `callId` hoặc `traceId`, ghi nhận thời điểm, sản phẩm `ecs`, operation, region (nếu được phép), loại lỗi và thời lượng. Không gửi file cấu hình credentials cho người hỗ trợ.
2. **Nếu là `TeaException`:** lấy `errorCode` và `requestId` đã trích xuất an toàn. Ví dụ `Forbidden.RAM` hướng tới kiểm tra quyền RAM của chính API đang gọi. Dùng ID để tra trong [OpenAPI Troubleshoot](https://next.api.alibabacloud.com/troubleshoot) hoặc gửi cho Alibaba Cloud Support qua kênh hỗ trợ chính thức.
3. **Nếu là timeout/`TeaUnretryableException`:** dựa vào `callId`, trace, mốc thời gian, endpoint, DNS, egress, proxy, timeout và chính sách retry. Không tự tạo ID giả để chẩn đoán ở Alibaba Cloud.
4. **Đối chiếu kiểm toán:** nếu cần biết thao tác từ tài khoản hoặc role nào, kiểm tra bản ghi liên quan trong ActionTrail (nếu có dữ liệu) với quyền truy cập phù hợp. Request ID hữu ích để đối chiếu, nhưng khả năng tìm kiếm cụ thể tùy dịch vụ và dữ liệu được thu thập.
5. **Đóng sự cố:** ghi nguyên nhân, thay đổi cần thiết và tham chiếu trong hệ thống ticket an toàn. Không sao chép nội dung secret, response đầy đủ hoặc URL có chữ ký vào ticket.

Ví dụ diễn giải kết quả:

| Dấu hiệu | Hướng kiểm tra đầu tiên |
| --- | --- |
| `Forbidden.RAM` cùng `RequestId` | Chính sách RAM, action của API, điều kiện quyền, role đang được sử dụng. |
| `InvalidParameter` cùng `RequestId` | Tên và ràng buộc tham số theo tài liệu API; log **tên tham số**, không log giá trị nhạy cảm. |
| `TeaUnretryableException`, `requestId=unavailable` | Kết nối mạng, endpoint/region, DNS/proxy, timeout và retry. |
| API trả thành công nhưng tài nguyên chưa đúng trạng thái mong đợi | Kiểm tra tính bất đồng bộ của thao tác, trạng thái tài nguyên và idempotency; `RequestId` không đồng nghĩa trạng thái cuối. |

## 8. Lưu ý dành cho ứng dụng Spring Boot trong môi trường vận hành

- **Tương quan xuyên luồng:** đưa `callId`/trace ID vào MDC hoặc tracing context, sau đó dọn MDC bằng `try/finally` ở ranh giới xử lý. Khi chạy `@Async`, Reactor hoặc executor, context không tự được truyền theo mọi cơ chế; cấu hình propagation phù hợp.
- **Log level:** thông thường `INFO` cho kết quả thành công tổng hợp, `WARN` cho lỗi có thể xử lý, `ERROR` cho lỗi ảnh hưởng hoạt động; tránh ghi lặp một exception ở mọi tầng. DEBUG cũng phải tuân chính sách xóa secret.
- **Metrics:** dùng product, operation, outcome, errorCode đã chuẩn hóa để tổng hợp tỷ lệ lỗi và độ trễ. Không dùng `RequestId`, `callId` hay ID người dùng làm nhãn metric vì độ phân mảnh cực lớn.
- **Phân quyền và lưu trữ:** giới hạn người đọc log, chính sách retention và quyền truy cập SLS/OSS đích nhận log. Cân nhắc mã hóa, audit truy cập và khả năng xóa dữ liệu theo chính sách tổ chức.
- **Kiểm soát quyền thật:** log an toàn chỉ giảm nguy cơ lộ dữ liệu; tiếp tục dùng RAM role/STS, least privilege, luân chuyển/thu hồi AccessKey khi cần. Nếu phát hiện secret đã xuất hiện trong log, xử lý như sự cố lộ credential: khoanh vùng, thu hồi/rotate credential, kiểm tra hoạt động bất thường và phạm vi log đã phát tán.

## 9. Bài thực hành và tiêu chí nghiệm thu

Thực hiện trong môi trường thử nghiệm có quyền RAM tối thiểu, dùng credential provider và không dùng AccessKey thật trong ví dụ tài liệu. Nếu không có tài khoản Alibaba Cloud, có thể dùng test double hoặc giả lập lớp `Client`/service adapter để kiểm chứng hành vi log mà không gọi cloud.

**Bài A — Thành công:** chạy một lần `DescribeInstances` hợp lệ hoặc mô phỏng response. Xác minh log chỉ chứa `operation`, `callId`, `requestId`, `outcome`, `durationMs`; không xuất hiện nội dung request/response hay chuỗi credential.

**Bài B — Lỗi phân quyền:** mô phỏng `TeaException` có mã `Forbidden.RAM` và `RequestId`. Xác minh `errorCode`, `requestId` được ghi đúng; `getMessage()`, `getData()` và `AccessDeniedDetail` không xuất hiện toàn bộ trong log. Đảm bảo lỗi trả về cho người dùng không lộ exception thô.

**Bài C — Lỗi mạng:** mô phỏng timeout/`TeaUnretryableException`. Xác minh `callId` vẫn có, `requestId=unavailable`, không phát tán `lastRequest`, header hoặc chuỗi URL chưa kiểm duyệt.

**Bài D — Chống rò rỉ:** đưa các giá trị giả như `ALIBABA_CLOUD_ACCESS_KEY_SECRET=FAKE_SECRET_123`, `Authorization=FAKE_SIGNATURE`, `x-acs-security-token=FAKE_TOKEN` vào dữ liệu giả lập từ nhiều nguồn (map, header, exception). Kiểm tra toàn bộ kết quả log và cảnh báo bằng việc tìm những chuỗi giả đó; kết quả kỳ vọng là **không tìm thấy**. Sử dụng fixture giả, không đưa credential đang hoạt động vào bài test.

Tiêu chí đạt:

- Có thể tra một lần gọi bằng `callId`; nếu có response thì tìm được `RequestId` phù hợp.
- Ghi được kết quả thành công, lỗi nghiệp vụ và lỗi mạng; không gán Request ID giả cho timeout.
- Không có secret, URL đã ký, body/headers chưa lọc, exception thô hoặc `lastRequest` trong log và thông điệp trả về cho người dùng.
- Trường log ổn định, ID được chuẩn hóa, không làm tăng cardinality của metric.
- Có hướng xử lý sự cố với `RequestId` bằng công cụ chẩn đoán chính thức và nguyên tắc phân quyền tối thiểu.

## 10. Câu hỏi tự kiểm tra

1. Vì sao cần ghi cả `callId` lẫn `RequestId`, nhất là khi SDK có cơ chế retry?
2. Sau một timeout, có được suy ra Alibaba Cloud đã không thực hiện thao tác hay không? Vì sao?
3. Tại sao `log.error("{}", exception)` và `log.debug("{}", response.toMap())` có thể gây rò rỉ?
4. Nếu `TeaException` chứa `AccessDeniedDetail`, những trường nào nên ghi trực tiếp vào log vận hành? Những trường nào chỉ nên giữ trong kênh xử lý được kiểm soát?
5. Có nên thêm `RequestId` làm nhãn Prometheus metric? Giải thích tác động tới cardinality.

## 11. Tài liệu tham khảo

Các nguồn chính thức để đối chiếu với phiên bản SDK và dịch vụ đang dùng:

1. Alibaba Cloud, [Get the RequestId of an API request](https://www.alibabacloud.com/help/en/openapi/support/how-to-get-requestid) — nguồn lấy và chẩn đoán Request ID của OpenAPI.
2. Alibaba Cloud SDK, [Exception handling for Java SDK V2.0](https://www.alibabacloud.com/help/en/sdk/developer-reference/exception-handling) — `TeaException`, `TeaUnretryableException` và cách xử lý.
3. Alibaba Cloud ECS, [Use SDK for Java](https://www.alibabacloud.com/help/en/ecs/developer-reference/use-sdk-for-java) — ví dụ Java `DescribeInstances` với request/response model.
4. Alibaba Cloud SDK, [Manage access credentials for Java SDK V2.0](https://www.alibabacloud.com/help/en/sdk/developer-reference/v2-manage-access-credentials) — credential provider và cách khởi tạo client.
5. Alibaba Cloud RAM, [Best practices for identity and access management](https://www.alibabacloud.com/help/en/ram/product-overview/best-practices-for-identity-and-access-control) — dùng RAM role/STS, bảo vệ AccessKey và nguyên tắc ít đặc quyền.
6. Alibaba Cloud OpenAPI, [Query OpenAPI logs](https://www.alibabacloud.com/help/en/openapi/query-logs) — truy vấn sự kiện qua ActionTrail và dữ liệu hoạt động OpenAPI.
