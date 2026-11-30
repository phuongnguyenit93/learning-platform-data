# Masking, tokenization và bảo vệ dữ liệu trong log

Khi triển khai ứng dụng trên Alibaba Cloud, log giúp theo dõi request, tìm lỗi, điều tra truy cập trái phép và tối ưu vận hành. Tuy nhiên, log cũng có thể trở thành **bản sao không chủ đích của dữ liệu nhạy cảm**. Một câu lệnh debug như `log.info("request={}", request)` có thể đưa mật khẩu, access token, số điện thoại, địa chỉ giao hàng hoặc AccessKey Secret vào file trên ECS, stdout của pod ACK, Simple Log Service (SLS), hệ thống giám sát và bản lưu trữ lâu dài.

Bài học thuộc chương **Bảo vệ dữ liệu và bí mật** của module `CLOUD_PROVIDERS_ALIBABA`. Trong bối cảnh một nền tảng Spring Boot chạy trên ECS/ACK, dùng ApsaraDB RDS, Object Storage Service (OSS), RAM, Key Management Service (KMS) và Simple Log Service, mục tiêu là giữ đủ dữ liệu để vận hành, nhưng hạn chế tối đa khả năng suy ra thông tin cá nhân hoặc chiếm quyền truy cập từ log.

Ba kỹ thuật cần phân biệt là **masking** (che một phần hoặc toàn bộ giá trị), **tokenization** (thay giá trị thật bằng token được quản lý) và **loại bỏ dữ liệu ngay từ nguồn**. Mã hóa và hash cũng hỗ trợ bảo vệ dữ liệu, nhưng có tính chất và rủi ro khác.

## Mục tiêu học tập

Hoàn thành bài này, người học có thể:

1. Phân loại dữ liệu có thể xuất hiện trong log: dữ liệu vận hành, PII, thông tin tài chính, token và secret.
2. Chọn giữa không ghi log, redaction, masking, tokenization, keyed hashing và encryption theo nhu cầu truy vết.
3. Thiết kế luồng log an toàn từ Java/Spring Boot trên ECS/ACK đến LoongCollector, SLS và các hệ thống quan sát.
4. Áp dụng quy tắc ghi log theo **allowlist**, không log raw request/response và hạn chế dữ liệu trong exception.
5. Cấu hình masking bổ sung bằng SLS ingest processor, đánh giá điểm hở khi processor lỗi và kiểm soát người truy cập Logstore.
6. Xây dựng bài kiểm thử chứng minh secret và PII không tồn tại ở những điểm lưu trữ hoặc xuất dữ liệu đã xác định.

## 1. Vì sao dữ liệu trong log là một tài sản cần bảo vệ?

Hãy xét API `POST /orders` nhận thông tin người mua, địa chỉ giao hàng và thông tin thanh toán. Một developer ghi toàn bộ request để tìm lỗi:

~~~java
// PHẢN VÍ DỤ: không sử dụng trong production.
log.debug("createOrder request={}", request);
~~~

Giả sử `request.toString()` trả về thông tin khách hàng và chuỗi bí mật. Khi log được xuất ra:

~~~mermaid
flowchart LR
    A[Spring Boot<br/>request / exception] --> B[stdout hoặc file<br/>ECS / ACK]
    B --> C[LoongCollector<br/>thu thập log]
    C --> D[SLS Logstore]
    D --> E[Truy vấn / Dashboard]
    D --> F[Export / SIEM / OSS]
    B --> G[Hệ thống hỗ trợ<br/>hoặc bản sao file]
~~~

Dữ liệu nhạy cảm có thể tồn tại ở nhiều lớp: bộ nhớ ứng dụng, file container, disk ECS, log collector, Logstore, bản export và các dịch vụ phân tích. **Chỉ masking ở giao diện truy vấn không làm biến mất dữ liệu gốc đã lưu**, và xóa một dòng trên dashboard không xóa được mọi bản sao.

Một số rủi ro điển hình:

- **Chiếm quyền truy cập:** `Authorization: Bearer ...`, cookie phiên, refresh token, AccessKey Secret, khóa ký JWT hoặc connection string có password.
- **Lộ thông tin cá nhân:** tên, số điện thoại, email, địa chỉ, giấy tờ tùy thân, định danh tài khoản.
- **Lộ dữ liệu tài chính:** số thẻ thanh toán, tài khoản ngân hàng, hóa đơn, giao dịch; có thể phát sinh yêu cầu kiểm soát theo chuẩn/nghĩa vụ áp dụng.
- **Tái nhận dạng:** dù đã bỏ tên, việc kết hợp địa chỉ IP, thời điểm, mã đơn hàng, URL và đặc điểm thiết bị có thể nhận diện một người.
- **Mở rộng phạm vi sự cố:** một hệ thống log thường gom dữ liệu từ nhiều ứng dụng và có nhiều người được phép đọc hơn cơ sở dữ liệu nghiệp vụ.

**Nguyên tắc trung tâm:** log là dữ liệu vận hành, không phải nơi sao chép payload nghiệp vụ. Hãy quyết định **cần câu hỏi điều tra nào được trả lời** trước khi chọn dữ liệu và mức chi tiết đưa vào log.

## 2. Phân loại và lập chính sách dữ liệu log

Không có một quy tắc che chung phù hợp cho mọi trường. Phân loại theo mức độ nhạy cảm, yêu cầu truy vấn và quy định lưu trữ áp dụng.

| Dữ liệu | Ví dụ | Chính sách khuyến nghị |
|---|---|---|
| **Secret xác thực** | Password, API key, AccessKey Secret, `Authorization`, session cookie, OTP, private key, refresh token | **Không ghi** giá trị; bỏ trường hoặc ghi cờ như `credential_type=oauth`. Nếu đã lộ, kích hoạt quy trình ứng cứu và rotation. |
| **Thông tin thanh toán nhạy cảm** | Số thẻ đầy đủ, CVV/CVC, dữ liệu xác thực thanh toán | Không đưa vào log; chỉ dùng mã giao dịch hoặc token do bên xử lý thanh toán cấp khi được phép. |
| **PII trực tiếp** | Email, điện thoại, địa chỉ giao hàng, số giấy tờ | Không ghi nếu không cần; nếu cần hỗ trợ, dùng masking đã đánh giá hoặc token có kiểm soát. |
| **Định danh nghiệp vụ** | Customer ID, order ID, payment ID | Cân nhắc ID thay thế, token có khả năng tương quan hoặc HMAC theo mục đích điều tra. Không tự giả định ID nội bộ là dữ liệu công khai. |
| **Dữ liệu kỹ thuật có thể nhạy cảm** | IP, URL/query string, SQL bind parameter, stack trace, header tùy biến | Chỉ ghi trường được duyệt; loại query secret, làm sạch exception và cắt/chuẩn hóa định danh. |
| **Dữ liệu vận hành ít nhạy cảm** | Service name, HTTP method, route template, status code, latency, mã lỗi chuẩn hóa, trace ID | Thường hữu ích và có thể ghi theo chính sách; vẫn quản lý quyền truy cập, retention và tính toàn vẹn. |

Ví dụ bảng chính sách của ứng dụng `order-service`:

~~~yaml
logging_policy:
  allow:
    - service.name
    - environment
    - event_name
    - request_id
    - trace_id
    - http.method
    - http.route
    - http.status_code
    - duration_ms
    - business_error_code
    - order_token
  deny:
    - authorization
    - cookie
    - set-cookie
    - password
    - otp
    - access_key_secret
    - payment_card_number
    - payment_card_cvv
    - raw_request_body
    - raw_response_body
  max_field_length: 128
  unknown_fields: drop
~~~

Đây là **mẫu chính sách thiết kế**, không phải file cấu hình mà SLS hoặc Logback tự hiểu. Đội kỹ thuật phải hiện thực quy tắc ở ứng dụng/processor và kiểm thử chúng.

Cần bổ sung **retention** theo loại log. Ví dụ log ứng dụng ngắn hạn có thể dùng Logstore riêng với log audit cần giữ lâu hơn. Xác định người sở hữu, lý do lưu, thời hạn, quyền truy vấn và quy trình xóa đúng chính sách. Không đặt retention vô hạn chỉ vì chi phí trước mắt thấp.

## 3. Masking, redaction, tokenization, hashing và encryption

### 3.1. So sánh bản chất kỹ thuật

| Kỹ thuật | Biến đổi | Có thể lấy lại dữ liệu gốc? | Khả năng tìm kiếm/liên kết | Rủi ro cần lưu ý |
|---|---|---|---|---|
| **Không thu thập** | Không tạo trường nhạy cảm trong log. | Không, từ log. | Theo metadata hợp lệ khác. | Mất một phần chi tiết nếu chọn trường quá ít. |
| **Redaction** | Xóa trường hoặc thay bằng `[REDACTED]`. | Không, từ log. | Không phân biệt các giá trị đã xóa. | Quy tắc bỏ sót field lạ hoặc nested payload. |
| **Partial masking** | Giữ một phần giá trị, ví dụ `*******1234`. | Thường không khôi phục chính xác từ giá trị đã che, nhưng có thể **suy đoán**. | Có thể hỗ trợ đối chiếu thủ công. | Đuôi số/tiền tố, cấu trúc và metadata làm tăng nguy cơ tái nhận dạng. |
| **Tokenization** | Thay dữ liệu bằng token không mang nội dung gốc; dữ liệu thật nằm trong kho mapping an toàn. | **Có**, nếu dịch vụ được phép detokenize. | Có thể liên kết sự kiện qua token ổn định. | Kho ánh xạ, quyền detokenize, phạm vi tenant và vòng đời token. |
| **Hash không khóa** | SHA-256 hoặc hash tương tự tạo dấu vết một chiều. | Không theo thuật toán, nhưng dữ liệu miền nhỏ có thể bị đoán/brute-force. | Cùng input cho cùng hash. | Email/số điện thoại thường dễ dò qua từ điển. |
| **Keyed HMAC** | Tính digest dựa trên secret key do bên tin cậy nắm. | Không khôi phục trực tiếp. | Ổn định trong phạm vi cùng key và cách chuẩn hóa. | Lộ key làm mất lớp bảo vệ; token ổn định vẫn là định danh cần quản lý. |
| **Encryption** | Mã hóa với khóa và thuật toán phù hợp. | Có, khi được cấp quyền giải mã. | Không mặc nhiên hỗ trợ tìm theo giá trị. | Key management, phân quyền và nguy cơ đưa ciphertext lẫn key vào cùng log. |
| **Encoding** | Base64, URL encoding... đổi biểu diễn. | **Có ngay**, không cần khóa. | Không giải quyết bảo mật. | Dễ bị hiểu sai là masking/mã hóa. |

**Một số điểm phải nhớ:**

- Redaction toàn bộ thường phù hợp nhất với credential. Không giữ 4 ký tự cuối của **AccessKey Secret**, private key hay bearer token chỉ để “dễ debug”.
- Masking số điện thoại chỉ phù hợp khi phần được giữ thật sự cần thiết và đã đánh giá nguy cơ kết hợp thông tin. `*******1234` vẫn là dữ liệu phái sinh từ PII.
- Tokenization không có nghĩa là ẩn danh tuyệt đối. Token có thể liên kết nhiều hoạt động của cùng người và **kho ánh xạ có thể đảo ngược**.
- Hash SHA-256 thông thường của email/phone không bảo đảm bí mật: miền giá trị có thể bị thử hết. Nếu cần liên kết mà không khôi phục gốc, sử dụng **HMAC-SHA-256 với key bí mật** và giới hạn quyền truy cập key.
- Base64/URL encode không phải kỹ thuật bảo mật; mã hóa dữ liệu tại ổ đĩa cũng **không thay thế** việc loại bỏ secret khỏi bản ghi.

### 3.2. Ví dụ biến đổi cùng một giao dịch

Dữ liệu nghiệp vụ nhận được từ client (dữ liệu giả lập):

~~~json
{
  "orderId": "ORD-2026-000184",
  "customerEmail": "lan.nguyen@example.test",
  "phone": "0900001234",
  "accessToken": "<FAKE_BEARER_TOKEN>",
  "amount": 1250000
}
~~~

Một sự kiện log được thiết kế có thể là:

~~~json
{
  "event": "ORDER_CREATED",
  "service": "order-service",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "order_token": "tok_7Q9JmY3CLrA4",
  "phone_masked": "******1234",
  "amount_band": "1000000-1999999",
  "result": "SUCCESS",
  "duration_ms": 84
}
~~~

- `order_token` là **token minh họa** do một token service quản lý; không tự tạo bằng cách mã hóa Base64 của `orderId`.
- `phone_masked` chỉ giữ đuôi theo nhu cầu hỗ trợ giả định; nếu không cần, bỏ hoàn toàn.
- `amount_band` giúp phân tích phân khúc giao dịch khi tổng tiền chính xác không cần cho mục đích giám sát.
- Trường `accessToken` bị **loại bỏ**. Không lưu giá trị thật, prefix, suffix hay hash của token phiên.
- `trace_id` giúp nối log với trace OpenTelemetry/ARMS, nhưng vẫn cần kiểm soát quyền truy vấn và ngữ cảnh lan truyền.

## 4. Kiến trúc bảo vệ nhiều lớp trên Alibaba Cloud

~~~mermaid
flowchart LR
  subgraph App["Ứng dụng Spring Boot trên ECS / ACK"]
    A[HTTP request và nghiệp vụ]
    B[Structured logging theo allowlist<br/>redact / tokenize trước log]
    A --> B
  end
  B --> C[stdout / file đã lọc]
  C --> D[LoongCollector<br/>masking bổ sung]
  D --> E[SLS ingest processor<br/>SPL / mask / drop]
  E --> F[(SLS Logstore<br/>RAM + encryption + retention)]
  F --> G[Truy vấn, alert, dashboard]
  F --> H[Export có kiểm soát]
  K[KMS / secret quản trị<br/>key và credential] -. quyền hạn .-> B
  I[Audit / incident response] -. kiểm tra .-> F
~~~

Lựa chọn lớp bảo vệ dựa trên **thời điểm dữ liệu có thể bị lộ**:

1. **Tại nguồn:** tránh ghi hẳn trường nhạy cảm; dùng DTO/log event theo allowlist, thay ID nghiệp vụ bằng token. Đây là lớp quan trọng nhất vì chặn dữ liệu trước cả khi đi vào stdout/file/container.
2. **Trong quá trình thu thập:** LoongCollector có cơ chế processing/masking ở client; hữu ích nếu ứng dụng cũ chưa sửa được hết. Nhưng nếu file gốc đã chứa secret trên ECS thì vẫn phải bảo vệ hoặc xử lý file đó.
3. **Trước khi lưu vào Logstore:** SLS **ingest processor** xử lý log nhận từ LoongCollector/Logtail, SDK hoặc web tracking trước khi ghi Logstore. Đây là lớp giảm rủi ro phía dịch vụ, nhưng **raw data đã được gửi đến SLS** để xử lý.
4. **Sau khi lưu:** SLS data transformation có thể tạo Logstore đích đã che, song **Logstore nguồn có thể vẫn giữ dữ liệu nguyên bản**. Không chọn cách này làm lớp bảo vệ duy nhất nếu yêu cầu dữ liệu nhạy cảm không được lưu xuống đĩa.
5. **Khi truy vấn/xuất:** áp dụng phân quyền RAM, giới hạn access Logstore, kiểm toán, HTTPS, encryption at rest, lưu trữ đúng thời hạn. Nếu xuất sang OSS hoặc SIEM bên thứ ba, phải lặp lại đánh giá quyền và retention của đích.

Tài liệu Alibaba Cloud về các giai đoạn xử lý xác nhận rằng masking ở bước **collection/ingest** phù hợp hơn khi yêu cầu dữ liệu nhạy cảm không được ghi nguyên bản vào Logstore; masking ở bước **data transformation/consumer** diễn ra sau khi dữ liệu đã đi vào đường lưu trữ.

### 4.1. Thiết kế luồng log có thể điều tra mà vẫn tối thiểu hóa dữ liệu

Với yêu cầu `POST /payments/{paymentId}`, dữ liệu log nên gồm:

~~~text
time=2026-11-29T06:00:00Z
service=payment-service
event=PAYMENT_DECLINED
http.method=POST
http.route=/payments/{paymentId}
http.status_code=402
business_error_code=PAYMENT_REJECTED
request_id=req_7fd2e9
trace_id=4bf92f3577b34da6a3ce929d0e0e4736
payment_token=tok_Ptx9f3
duration_ms=37
~~~

Không ghi `Authorization`, `Cookie`, số thẻ, request body, toàn bộ đường dẫn `/payments/real-customer-id?token=...` hoặc thông báo lỗi từ đối tác nếu nó có thể chứa dữ liệu thanh toán. Ghi **route template** giúp tìm lỗi theo API mà không biến URL thành đường rò rỉ.

**Lưu ý đường xuất phụ:** application exception, access log của NGINX/Ingress, SQL logger, Hibernate parameter binding, HTTP client debug log, OpenTelemetry span attributes, baggage và hệ thống APM đều có thể chứa giá trị nhạy cảm. Việc đã lọc một `Logger` trong code không chứng minh toàn bộ đường telemetry an toàn.

## 5. Ghi log an toàn trong Java/Spring Boot

### 5.1. Lỗi thường gặp

~~~java
// PHẢN VÍ DỤ: chứa thông tin do client hoặc hệ thống khác cung cấp.
log.info("request body={}", requestBody);
log.debug("Authorization={}", authorizationHeader);
log.error("payment failed, request=" + paymentRequest, exception);
log.debug("SQL params: {}", sensitiveParams);
~~~

Các lỗi phổ biến gồm: gọi `toString()` trên DTO chứa mọi field, log toàn bộ headers, bật HTTP wire logging cho production, log URL bao gồm query string chứa secret, dùng `exception.getMessage()` không kiểm soát và tự động log bind parameters của ORM.

### 5.2. Dùng bản ghi theo allowlist và masking rõ ràng

Ví dụ Java 17 với SLF4J, minh họa một lớp helper chỉ cho phép những trường đã chọn:

~~~java
package com.example.shop.logging;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import java.util.regex.Pattern;

public final class SafeOrderAudit {
    private static final Logger LOG =
            LoggerFactory.getLogger(SafeOrderAudit.class);

    private static final Pattern SAFE_TOKEN =
            Pattern.compile("[A-Za-z0-9_-]{1,80}");

    private SafeOrderAudit() {}

    public static void recordOrderResult(
            String traceId,
            String orderToken,
            String resultCode,
            String phone) {

        // Không đưa request DTO hoặc exception message vào logger.
        LOG.info("event=ORDER_RESULT trace_id={} order_token={} result={} phone={}",
                safeField(traceId),
                safeField(orderToken),
                safeResult(resultCode),
                maskPhone(phone));
    }

    private static String safeField(String value) {
        if (value == null || !SAFE_TOKEN.matcher(value).matches()) {
            return "[INVALID]";
        }
        return value;
    }

    private static String safeResult(String value) {
        // Chỉ các mã kết quả nghiệp vụ được đội ứng dụng phê duyệt.
        if ("SUCCESS".equals(value) || "FAILED".equals(value)) {
            return value;
        }
        return "UNKNOWN";
    }

    // Dùng trong chính sách chỉ được phép giữ bốn số cuối.
    static String maskPhone(String value) {
        if (value == null || !value.matches("[0-9]{9,15}")) {
            return "[REDACTED]";
        }
        return "*".repeat(value.length() - 4)
                + value.substring(value.length() - 4);
    }
}
~~~

Ví dụ gọi từ nghiệp vụ:

~~~java
SafeOrderAudit.recordOrderResult(
        traceIdFromTrustedTracingContext,
        orderTokenFromTokenService,
        "SUCCESS",
        customerPhone);
~~~

Đoạn này minh họa **lựa chọn field và kiểm soát định dạng**, không phải thành phần tự phát hiện mọi secret trong hệ thống. `traceIdFromTrustedTracingContext` và `orderTokenFromTokenService` là giá trị đã được kiểm soát nguồn; `safeField()` chỉ chặn chuỗi lạ và injection thô, **không chứng minh một chuỗi hợp lệ là vô hại**. Chỉ truyền token opaque sinh từ token service thực sự, không truyền AccessKey hoặc số định danh thực được sửa tên.

Nếu ứng dụng cần truy vết bằng `trace_id`, lấy từ OpenTelemetry context đã kiểm soát và định dạng theo spec thay vì sao chép header tùy ý của client. Với log JSON có cấu trúc, dùng encoder được kiểm soát schema, tránh ghép chuỗi không escape vì có thể bị **log injection** qua xuống dòng hoặc ký tự điều khiển.

### 5.3. Lỗi, stack trace và thư viện bên thứ ba

Với lỗi xử lý thanh toán, có thể log mã lỗi chuẩn hóa và request ID:

~~~java
try {
    paymentService.process(paymentCommand);
} catch (PaymentProviderException ex) {
    // Mã lỗi đã được chuẩn hóa theo danh sách cho phép.
    log.warn("event=PAYMENT_ERROR code=PROVIDER_UNAVAILABLE request_id={}",
             safeRequestId);
    throw ex;
}
~~~

Cần có luồng lưu stack trace phục vụ chẩn đoán khi thật sự cần, nhưng phải đánh giá dữ liệu trong exception message, cause, URL, HTTP body và các local debug attachments trước khi chuyển vào hệ thống log. Không mặc định stack trace là dữ liệu công khai. Cấu hình HTTP client, ORM, reverse proxy, ingress controller và APM phải được kiểm kê theo đường đi dữ liệu.

**Mục tiêu vận hành:** người trực ca vẫn trả lời được “request nào lỗi, lúc nào, service nào, mã lỗi nào, trace nào, độ trễ bao nhiêu?” mà không cần đọc mật khẩu, email hoặc payload thanh toán.

## 6. Tokenization: giữ khả năng tra cứu mà không ghi định danh thật

Masking giúp người xem nhận biết một phần giá trị, nhưng đôi khi vận hành cần liên kết các sự kiện từ nhiều dịch vụ trong cùng một đơn hàng. Nếu log tất cả `orderId` thật, mỗi Logstore trở thành nơi có thể tra cứu hành vi khách hàng. **Tokenization** cho phép ứng dụng dùng mã thay thế, còn dữ liệu gốc được bảo vệ trong dịch vụ riêng.

### 6.1. Kiến trúc token vault

~~~mermaid
sequenceDiagram
    participant O as order-service
    participant T as Tokenization Service
    participant V as Token Vault / RDS
    participant L as SLS Logstore
    participant A as Người được ủy quyền
    O->>T: tokenize(orderId, tenant, purpose)
    T->>V: Lưu mapping được mã hóa
    V-->>T: Kết quả ghi có kiểm soát
    T-->>O: token ngẫu nhiên
    O->>L: event + order_token, không có orderId thật
    A->>T: detokenize(token) khi có lý do hợp lệ
    T->>T: Kiểm tra danh tính, quyền, mục đích
    T->>V: Lấy mapping được phép
    T-->>A: Giá trị gốc qua kênh bảo vệ
~~~

Một **token vault** cần có các tính chất:

- **Opaque, khó đoán:** token được sinh từ nguồn ngẫu nhiên mật mã, ví dụ 128 bit; không mã hóa Base64 của `orderId` hoặc dùng ID tăng dần.
- **Không tự mang quyền:** token trong log chỉ là định danh thay thế. Nó không được đóng vai trò bearer token để gọi nghiệp vụ, mua hàng hoặc lấy dữ liệu.
- **Ánh xạ được bảo vệ:** lưu trong RDS hoặc kho dữ liệu phù hợp, mã hóa dữ liệu nhạy cảm bằng cơ chế được quản lý, giới hạn truy cập bằng RAM/role và quyền ở mức ứng dụng.
- **Tách quyền:** dịch vụ ghi log có thể gọi `tokenize` nhưng **không có quyền detokenize**; chỉ quy trình hỗ trợ/điều tra được phê duyệt mới có quyền mở mapping.
- **Phạm vi:** cân nhắc token khác nhau theo tenant, mục đích hoặc môi trường để hạn chế kết nối dữ liệu giữa các nguồn không liên quan.
- **Vòng đời:** có TTL, chính sách xóa, rotation key và cơ chế xử lý khi xóa dữ liệu gốc; token trong log cũng phải được xử lý như dữ liệu có thể liên kết cá nhân.
- **Độ sẵn sàng:** cân nhắc timeout, cache an toàn, retry có giới hạn và quyết định **không log ID thật để dự phòng** nếu token service mất kết nối.

### 6.2. Ví dụ sinh token ngẫu nhiên trong Java

Đoạn sau chỉ minh họa **cách sinh phần định danh token**. Nó chưa phải tokenization service hoàn chỉnh vì chưa ghi mapping, kiểm tra quyền, giới hạn tenant hoặc giải quyết vòng đời:

~~~java
import java.security.SecureRandom;
import java.util.Base64;

public final class TokenGenerator {
    private static final SecureRandom RANDOM = new SecureRandom();

    private TokenGenerator() {}

    public static String newOpaqueToken() {
        byte[] random = new byte[16]; // 128 bit ngẫu nhiên
        RANDOM.nextBytes(random);
        return "tok_ord_" + Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(random);
    }
}
~~~

Trong implementation thực tế, token service phải **lưu ánh xạ atomically** cùng ràng buộc unique, chống trùng với xác suất rất thấp; có thể dùng ID idempotency khi cần cùng một token cho cùng đối tượng. Bên nhận log chỉ nhận token sau khi mapping được xác nhận theo quy trình an toàn. Nếu detokenize từ giao diện hỗ trợ, phải xác thực người dùng, ghi audit event đã tối thiểu hóa thông tin và giới hạn rate.

**Tình huống cần cân nhắc:** nếu nhiều sự kiện cần ghép theo cùng đơn hàng, mỗi lần sinh token mới sẽ không ghép được. Cần chính sách ánh xạ ổn định cho mục đích đó. Nếu token ổn định xuất hiện xuyên hệ thống, nó có thể trở thành **persistent pseudonymous identifier**, vì thế vẫn cần hạn chế quyền truy cập và retention.

### 6.3. Khi nào dùng HMAC thay token vault?

Nếu chỉ cần so khớp “hai sự kiện có cùng email/ID không?” và không có nghiệp vụ nào cần trả lại giá trị gốc, **HMAC-SHA-256** có thể phù hợp hơn token vault:

~~~text
normalized_value = normalize_for_domain(value)
digest = HMAC_SHA256(secret_key, normalized_value)
log_field = hex(first_16_bytes(digest))
~~~

Đây là **pseudocode**, không phải cú pháp của API KMS. Đội triển khai cần có quy tắc chuẩn hóa nhất quán, key lưu an toàn, quyền và chính sách rotation. Cắt digest 128 bit chỉ phù hợp khi đã đánh giá số lượng định danh và xác suất collision.

- Không dùng SHA-256 trần của số điện thoại/email vì attacker có thể băm từ điển các giá trị có khả năng xuất hiện.
- Không đưa HMAC key vào log, source code hoặc cùng file cấu hình không được bảo vệ; nếu dùng KMS, lựa chọn API/key type đáp ứng thao tác ký/MAC và chính sách quyền thích hợp.
- HMAC ổn định cho phép linkability; rotate key có thể làm mất khả năng ghép log trước/sau rotation trừ khi có cơ chế quản lý phiên bản key và giới hạn truy vấn.
- Với secret xác thực như mật khẩu/refresh token, **vẫn không nên log** kể cả dưới dạng hash/HMAC nếu không có nhu cầu và mô hình đe dọa được phê duyệt.

## 7. Masking ở Simple Log Service: xử lý đúng giai đoạn

Alibaba Cloud **SLS** hỗ trợ xử lý dữ liệu log ở các giai đoạn khác nhau:

| Giai đoạn | Vị trí xử lý | Dữ liệu thô có thể tồn tại ở đâu? | Dùng khi nào? |
|---|---|---|---|
| **Ứng dụng** | Trước logger/stdout/file | Chỉ trong vùng xử lý nghiệp vụ, nếu code không vô tình ghi ra nơi khác. | Mặc định ưu tiên, đặc biệt với secret và dữ liệu không được lưu. |
| **LoongCollector processing plugin** | Phía thu thập trước khi gửi SLS | File/stdout của workload có thể đã chứa raw data. | Bảo vệ bổ sung cho log nguồn khó sửa hoặc nhiều collector. |
| **SLS ingest processor** | Dịch vụ SLS xử lý trước khi ghi Logstore | Dữ liệu đầu vào đã truyền đến SLS, nhưng có thể được che trước lưu Logstore. | Áp chính sách tập trung khi ingest. |
| **SLS data transformation** | Sau khi log vào Logstore nguồn | **Raw log vẫn ở Logstore nguồn** nếu chưa có biện pháp khác. | Chuẩn hóa, tổng hợp, xuất ra Logstore đã che trong pipeline có kiểm soát. |
| **SLS consumer processor** | Khi client đọc log | Logstore vẫn có dữ liệu trước khi xử lý. | Trình bày dữ liệu cho consumer có quyền hạn khác nhau. |

Đừng nhầm một dashboard chỉ hiển thị giá trị đã che với việc **toàn bộ storage** đã được che. Muốn bảo vệ dữ liệu tại nguồn, phải tránh tạo bản ghi raw ngay từ ứng dụng.

### 7.1. Tạo ingest processor bằng SPL

Theo hướng dẫn SLS hiện hành, vào **Simple Log Service console → Project → Resources → Data Processor → Ingest Processor → Create**, cấu hình tên, SPL và **Error Handling**, sau đó gắn ingest processor vào Logstore qua cấu hình Logstore. Các thay đổi gắn processor có thể cần khoảng một phút để áp dụng lên log mới.

Ví dụ **minh họa SPL** khi Logstore nhận trường text `content` và một số trường top-level:

~~~sql
* | extend content = mask(
    content,
    '[{"mode":"keyword",
       "keys":["password","access_token","phone","email"],
       "maskChar":"*",
       "keepPrefix":0,
       "keepSuffix":0}]'
  )
  | project-away authorization, cookie, access_key_secret, request_body
~~~

Ở đây:

- `mask(content, ...)` hoạt động trên text ở trường `content`; chế độ `keyword` nhận diện các cặp key/value thông dụng được nêu trong tham số. Có thể dùng chế độ `buildin` cho các kiểu mẫu như email hoặc thẻ thanh toán theo quy tắc được SLS hỗ trợ.
- `project-away` bỏ các trường top-level nhạy cảm đã được xác định, nhưng **không tự xóa một key nằm trong JSON được nối vào chuỗi văn bản khác**.
- Đây là **một lớp bảo vệ bổ sung**. Ví dụ giả định tên trường và cấu trúc đầu vào cụ thể; phải chạy thử trong SLS với dữ liệu giả lập và xem bản ghi đầu ra. Nếu ứng dụng có field JSON lồng sâu, log do SDK thêm metadata hoặc alias khác như `authorizationHeader`, cần mở rộng allowlist và chính sách gốc.
- Hàm `mask` hiện được Alibaba Cloud hỗ trợ cho **ingest processor và data transformation phiên bản mới**. Không mặc định khả dụng trong mọi dạng SLS processing hoặc mọi cú pháp cũ.
- Với AccessKey Secret, bearer token, password và khóa mã hóa, mục tiêu vẫn là **bỏ cả field**, không dựa duy nhất vào regex hoặc giữ vài ký tự để gỡ lỗi.

Có thể dùng `regexp_replace` cho mẫu cụ thể như số điện thoại hoặc email, nhưng regex dễ bỏ sót định dạng Unicode, JSON escaping, nhiều biến thể key hoặc dữ liệu bị chia qua nhiều trường. Cần có test với dữ liệu thực tế đã được giả lập và giám sát false negative; không xem regex đơn lẻ là giải pháp bao quát.

### 7.2. Chế độ lỗi của ingest processor ảnh hưởng trực tiếp đến bí mật

Tài liệu SLS nêu các lựa chọn khi **SPL processing thất bại**:

- **Retain Raw Data:** tiếp tục giữ dữ liệu gốc. Với pipeline nhận secret, lựa chọn này có thể khiến dữ liệu nhạy cảm lọt vào Logstore.
- **Discard Raw Data:** bỏ sự kiện gặp lỗi xử lý. Giảm nguy cơ lưu raw log nhưng có thể làm mất bằng chứng vận hành; cần cảnh báo, thống kê và kiểm tra tác động đến yêu cầu audit.
- **Lỗi cú pháp SPL:** tài liệu chỉ rõ lỗi phân tích cú pháp khiến hệ thống **giữ raw data theo mặc định**, ngay cả khi bạn đang dự tính cơ chế xử lý lỗi khác. Việc bỏ hoặc ngắt kết nối ingest processor cũng có thể khiến log mới đi thẳng vào Logstore không qua masking.

Do đó, với dữ liệu thuộc loại **không được phép xuất hiện trong log**, cách có khả năng bảo đảm cao hơn là **không ghi tại nguồn**. Với ingest processor, cần thử cả cấu hình hợp lệ, field không hợp lệ, thay đổi processor, tình huống rollback và chế độ lỗi; phân quyền chặt cho người có quyền sửa hoặc tháo processor.

### 7.3. Quy trình xác minh masking trong SLS

1. Tạo một Project/Logstore thử nghiệm, cấu hình retention ngắn phù hợp và quyền RAM chỉ đủ cho bài lab.
2. Gửi tập sự kiện **giả lập** gồm các key `password`, `access_token`, `email`, `phone` và log kỹ thuật sạch; không dùng secret thật.
3. Tạo và gắn ingest processor theo quy tắc đã duyệt. Đợi cấu hình có hiệu lực rồi gửi lại sự kiện.
4. Dùng truy vấn SLS kiểm tra bản ghi mới: các key bị bỏ, các giá trị cần mask đã được che, trường `service`, `event` và `trace_id` còn đủ để tìm lỗi.
5. Cố tình gửi sự kiện thiếu field, key viết hoa, nested JSON, chuỗi có line break, ký tự Unicode và dữ liệu không match pattern. Ghi nhận khả năng bỏ sót.
6. Kiểm tra đường truy xuất khác: API query, dashboard, alert webhook, export job và liên kết sang dịch vụ quan sát.
7. Chỉ khi đã xác minh mới điều chỉnh pipeline production; theo dõi cấu hình processor và tỷ lệ log bị loại sau mỗi lần đổi.

### 7.4. Bảo vệ Logstore, query và export

SLS có cơ chế **mã hóa dữ liệu truyền qua HTTPS/TLS** và **mã hóa tại nơi lưu trữ**. Theo thiết kế Logstore, có thể dùng khóa được dịch vụ quản lý hoặc BYOK tích hợp KMS khi cần kiểm soát key. Nếu dùng BYOK, việc vô hiệu hóa hoặc xóa master key có thể khiến thao tác đọc/ghi Logstore thất bại; phải đưa việc quản lý key vào kế hoạch vận hành và khôi phục.

Ngoài mã hóa, cần kiểm soát:

- **RAM least privilege:** người phát log không cần quyền đọc log; người đọc log không mặc nhiên được sửa Logstore/processor hoặc export dữ liệu; phân tách quyền theo project/logstore, môi trường và loại dữ liệu.
- **Retention:** cấu hình ngày lưu theo mục đích, yêu cầu pháp lý và kinh phí; tránh lưu mãi không cần thiết. Dùng Logstore riêng cho ứng dụng, security audit và access log nếu nhu cầu/quyền khác nhau.
- **Audit:** ghi nhận ai xem hoặc export log khi cơ chế audit hỗ trợ, phát hiện truy vấn rộng, export bất thường và thay đổi retention/policy/processor.
- **Mạng:** ưu tiên endpoint/VPC phù hợp khi workload ở Alibaba Cloud, dùng TLS cho truyền tải; không để endpoint ingestion hoặc dashboard trở thành dịch vụ công khai không xác thực.
- **Export và bản sao:** SLS → OSS, SIEM, ticket, email, screenshot hoặc CSV đều tạo thêm bản sao cần phân quyền, retention và kiểm tra masking tương tự.
- **Độ tin cậy:** nếu log bị loại khi processor lỗi, cần metric/cảnh báo riêng để tránh mất khả năng điều tra âm thầm; điều chỉnh dựa trên đánh giá rủi ro dữ liệu.

**KMS Secrets Manager** phù hợp lưu và xoay nhiều loại credential của ứng dụng, bao gồm RAM secrets trong phạm vi được hỗ trợ. Nó không tự “tẩy sạch” secret đã được ứng dụng ghi ra log. Quyền lấy secret của workload phải độc lập với quyền truy vấn log và quyền detokenize.

## 8. Kiểm thử và đo hiệu quả bảo vệ log

Không thể đánh giá giải pháp bằng việc nhìn thấy một dòng log đã che. Phải kiểm tra **điều kiện không được phép xuất hiện** ở từng điểm của pipeline, trên cả đường thành công và đường lỗi.

### 8.1. Bộ dữ liệu thử nghiệm an toàn

Tạo **canary values hoàn toàn giả lập**, có tiền tố dễ nhận biết như `LAB_ONLY_NEVER_REAL_SECRET`, email `tester@example.test`, số điện thoại thử nghiệm và token giả. Tránh dùng AccessKey hoặc token thật của môi trường Alibaba Cloud để kiểm tra.

| Trường hợp thử | Input giả lập | Kết quả kỳ vọng |
|---|---|---|
| Request thành công | Payload đơn hàng có email, phone, token giả | Log giữ `event`, `status`, `trace_id`, `order_token`; không có raw payload. |
| Validation error | Trường `password` dài hoặc format sai | Log chỉ có mã `VALIDATION_FAILED`; không phản chiếu giá trị đầu vào. |
| Exception của SDK | Exception message chứa URL/query hoặc credential giả | Log vận hành không chứa chuỗi canary; vẫn biết service và mã lỗi. |
| Dữ liệu lồng nhiều cấp | JSON nested array chứa `secret`, `authorization` | Trường nhạy cảm bị loại ở nguồn; masking bổ sung không giả định chỉ có level 1. |
| Khác biệt chữ hoa/thường | `Authorization`, `authorization`, `AUTHORIZATION` | Không trường nào lọt qua chỉ vì alias. |
| Giá trị xuống dòng/Unicode | Chuỗi chứa CR/LF, ký tự escape, UTF-8 đặc biệt | Structured logger không tạo dòng log giả hoặc làm hỏng parse. |
| Access log | URL có `?access_token=LAB_ONLY...` | Log dùng route template hoặc bỏ query nhạy cảm. |
| APM/tracing | HTTP header chứa token giả | Span attributes/baggage không mang token; chỉ có metadata cần thiết. |
| Collector/SLS | Processor bị lỗi cấu hình hoặc bị tháo | Có cảnh báo và chính sách fail-safe; không âm thầm lưu raw secret. |
| Export | Truy vấn log được đưa sang OSS/SIEM | Bản xuất tiếp tục tuân thủ schema, phân quyền và retention. |

Ví dụ unit test cho phương thức masking ở mục 5, đặt test trong cùng package `com.example.shop.logging`:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class SafeOrderAuditTest {
    @Test
    void keepsOnlyLastFourDigitsForValidPhone() {
        assertEquals("******1234",
                SafeOrderAudit.maskPhone("0900001234"));
    }

    @Test
    void redactsUnexpectedInput() {
        assertEquals("[REDACTED]",
                SafeOrderAudit.maskPhone("not-a-phone"));
    }
}
~~~

Unit test trên chứng minh được **hàm masking đơn giản**, chưa chứng minh dữ liệu an toàn trong stdout, Logback encoder, LoongCollector hay SLS. Với hệ thống thật, nên bổ sung integration test ghi một request giả lập, đọc các bản ghi từ nguồn thu thập thử nghiệm và tìm canary qua **mọi trường**.

### 8.2. Chỉ số đo lường

- **Tỷ lệ sự kiện bị phát hiện vi phạm:** số log chứa canary/secret pattern chia cho số log kiểm tra; mục tiêu cho danh mục secret bị cấm là **0**.
- **Masking false negative:** các giá trị cần che nhưng vẫn xuất hiện; đây là lỗi có mức nghiêm trọng cao.
- **Masking false positive:** giá trị vận hành hợp lệ bị che không cần thiết; có thể làm giảm khả năng điều tra.
- **Dữ liệu bị loại do pipeline lỗi:** đếm và cảnh báo theo collector/ingest processor, không chấp nhận mất log âm thầm.
- **Dung lượng và chi phí:** bytes ingest/ngày, tỷ lệ dữ liệu bị bỏ, thời hạn giữ, lượng export, số request API query; đánh giá mức tiết kiệm khi không đưa raw payload vào log.
- **Quyền truy cập:** số principal có quyền đọc/xuất log, thay chính sách processor, detokenize hoặc truy cập vault; rà định kỳ.
- **Độ trễ và độ tin cậy:** chi phí CPU/latency do token service hoặc masking thêm vào request và tỷ lệ thất bại khi tokenization không khả dụng.

Không dùng một bộ regex quét log làm chứng nhận duy nhất; nó cũng có thể bỏ sót secret được chia nhỏ, mã hóa nhiều lớp, key lạ hoặc payload nhúng.

## 9. Ứng phó khi dữ liệu nhạy cảm đã lọt vào log

Nếu phát hiện mật khẩu, AccessKey Secret, bearer token hoặc PII đã được gửi vào SLS hay một nơi lưu trữ khác, coi đó là **sự cố bảo mật dữ liệu** cần xử lý theo mức ảnh hưởng.

1. **Ngăn nguồn phát:** tắt đoạn logging không an toàn, giảm mức log debug/wire logging, xử lý pipeline lỗi và triển khai bản vá đã thử nghiệm. Không tiếp tục xuất raw secret để “quan sát thêm”.
2. **Thu hồi credential:** với secret xác thực đã lộ, đánh giá xoay/thu hồi token, AccessKey, password, key và session liên quan theo khả năng lạm dụng. Masking dữ liệu trong Logstore **không khôi phục tính bí mật** của credential đã lộ.
3. **Hạn chế truy cập:** khóa quyền đọc/xuất không cần thiết ở SLS, OSS, SIEM và hệ thống giám sát; xác minh lại RAM policy, role, account, retention, alert destinations.
4. **Bảo toàn chứng cứ:** lập timeline, xác định Logstore, service, region, mốc đầu/cuối xuất hiện, ai đã đọc/export, bản sao nào đã tạo. Chỉ lưu mẫu đã che trong tài liệu điều tra khi không cần giá trị gốc.
5. **Đánh giá phạm vi:** có chứa dữ liệu tài chính/PII hay không, bao nhiêu bản ghi, tenant nào, thời gian tồn tại và khả năng đã bị truy cập trái phép. Sử dụng audit logs khi đã bật; công nhận giới hạn của log.
6. **Dọn và giảm tồn lưu:** phối hợp người sở hữu dữ liệu xác định quy trình xóa, rút ngắn retention, thu hồi link/export hoặc cô lập Logstore nguồn phù hợp với nghĩa vụ bảo toàn chứng cứ. Tránh xóa mù quáng dữ liệu forensic/audit khi chưa đánh giá.
7. **Đóng incident:** kiểm thử lại tại ứng dụng, collector, SLS, dashboard và các bản export; bổ sung detection rule, owner, deadline và đánh giá yêu cầu thông báo theo quy định áp dụng.

**Ví dụ:** một job Spring Boot bật HTTP debug log và ghi `Authorization: Bearer ...`. Việc cấu hình SLS ingest processor để che những log **từ hôm nay** không thay đổi những log đã có ở nơi khác và không làm token cũ hết hiệu lực. Phải dừng logging, thu hồi token thích hợp, hạn chế đọc bản ghi cũ và điều tra các điểm lưu.

## 10. Bài thực hành: bảo vệ log đặt hàng trên Alibaba Cloud

**Bối cảnh:** ba dịch vụ Spring Boot `order-service`, `payment-service` và `notification-service` chạy trên ACK hoặc ECS. Các log ứng dụng được thu thập bằng LoongCollector và đưa vào một SLS Project. Dữ liệu nghiệp vụ gồm email, số điện thoại, order ID và một token giả lập.

**Nhiệm vụ của học viên:**

1. **Lập schema log:** ghi 8–12 trường cần thiết cho vận hành như `service`, `event`, `http.route`, `http.status_code`, `trace_id`, `order_token`, `error_code` và `duration_ms`. Viết chính sách deny riêng cho password, AccessKey, cookie, card number và raw body.
2. **Chọn kỹ thuật:** xác định vì sao order ID nên token hóa trong bài thực hành, điện thoại có thể mask khi hỗ trợ cần bốn số cuối, email không cần ghi và access token bắt buộc bỏ.
3. **Thực hiện trong ứng dụng:** áp dụng hàm log helper tương tự mục 5 cho event thành công/lỗi, dùng token generator minh họa và mô phỏng kho ánh xạ có phân quyền. Không sử dụng secret thực.
4. **Kiểm tra đường thu thập:** xác minh stdout/file của ứng dụng không có canary raw; nếu có LoongCollector, kiểm tra cấu hình processing trước truyền.
5. **Cấu hình SLS:** tạo ingest processor với quy tắc masking/field removal, gắn vào Logstore lab và chạy bộ dữ liệu ở mục 8. Thử một cấu hình lỗi trong **môi trường lab** để quan sát chính sách Error Handling.
6. **Bảo vệ vận hành:** cấu hình RAM least privilege, retention phù hợp, SSL/TLS, mã hóa lưu trữ theo yêu cầu và giới hạn quyền export. Ghi nhận điểm cần cân nhắc nếu sử dụng KMS BYOK.
7. **Đối chiếu quan sát:** từ một request bị lỗi, tìm được `trace_id`, service, mã lỗi và thời gian mà không cần raw email/phone/Authorization.
8. **Báo cáo:** lập bảng “đầu vào → chính sách → output → nơi kiểm tra → kết quả”; ghi false positive/negative và những trường hợp chưa thể chứng minh an toàn.

### Tiêu chí đạt

- **Không có credential thật hoặc canary bị cấm** trong log đã ghi và các tuyến export được kiểm tra.
- Các log vẫn cho phép đối chiếu sự kiện, mã lỗi, service và trace ID; không dựa vào request body để gỡ lỗi.
- Trình bày đúng sự khác biệt giữa **masking, tokenization, HMAC, encryption và encoding**.
- Giải thích được tại sao masking sau khi lưu vào Logstore nguồn không ngăn raw data đã có trong Logstore.
- Có phương án fail-safe khi SLS processor lỗi hoặc bị ngắt kết nối, cùng cảnh báo mất log.
- Nêu được quyền detokenize, quản lý token mapping, audit và retention.
- Chỉ dùng dữ liệu giả lập; giải phóng tài nguyên lab khi kết thúc.

## 11. Checklist áp dụng cho dự án thật

- [ ] Có inventory các nguồn log: app, web server, SDK, database, middleware, metrics/traces và thư viện bên thứ ba.
- [ ] Có ma trận phân loại dữ liệu và danh sách allowlist/denylist cho từng loại sự kiện.
- [ ] Không ghi credential, token xác thực, password, số thẻ đầy đủ và raw request/response nhạy cảm.
- [ ] Các định danh cần liên kết được token hóa hoặc xử lý bằng cơ chế phù hợp; kho mapping có quyền riêng và audit.
- [ ] Masking/redaction chạy **trước nơi lưu đầu tiên** có thể truy cập, bất cứ khi nào có thể.
- [ ] SLS ingest processor được gắn đúng Logstore và đã thử quy tắc cùng Error Handling.
- [ ] Logstore/OSS export có phân quyền RAM, mã hóa, retention, giám sát và người chịu trách nhiệm.
- [ ] Các test với canary giả lập đã kiểm tra nested fields, Unicode, exception, URL/query, debug log và đường export.
- [ ] Đội vận hành có quy trình xử lý khi phát hiện PII/secret đã có trong log, gồm thu hồi credential nếu cần.
- [ ] Nội dung chính sách được rà lại khi thêm API, SDK, service hoặc thay đổi cấu hình collector.

## Tài liệu tham khảo

Các liên kết sau phản ánh khả năng và thuật ngữ được công bố tại thời điểm biên soạn. Khi triển khai, kiểm tra lại phiên bản công cụ, region, quyền RAM và hướng dẫn dịch vụ.

1. [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): dữ liệu cần loại bỏ khỏi log, log injection, confidentiality, integrity và quyền truy cập.
2. [Alibaba Cloud SLS — Compare processing plugins, ingest processors, data transformation and consumer processors](https://www.alibabacloud.com/help/en/sls/comparison-of-processing-plug-ins-write-processors-data-processing-and-consumer-processors): khác biệt giai đoạn xử lý, dữ liệu raw và khả năng masking.
3. [Alibaba Cloud SLS — Manage ingest processors](https://www.alibabacloud.com/help/en/sls/manage-ingest-processors): tạo, gắn, tháo processor và hành vi Error Handling.
4. [Alibaba Cloud SLS — Use the mask function for data masking](https://www.alibabacloud.com/help/en/sls/data-masking-with-the-mask-function): tham số `mask`, chế độ `keyword`/`buildin`, phạm vi hỗ trợ.
5. [Alibaba Cloud SLS — Mask data using regular expressions](https://www.alibabacloud.com/help/en/sls/data-masking-with-regex): ví dụ `regexp_replace` cho số điện thoại, email, AccessKey, IP và các loại dữ liệu khác.
6. [Alibaba Cloud SLS — Encryption of data in transit](https://www.alibabacloud.com/help/en/sls/data-encryption): HTTPS/TLS, server-side encryption và tích hợp KMS BYOK.
7. [Alibaba Cloud SLS — Manage Logstores](https://www.alibabacloud.com/help/en/sls/manage-a-logstore): retention, tổ chức Logstore, giới hạn quyền và quản lý vòng đời.
8. [Alibaba Cloud KMS — Manage and use RAM secrets](https://www.alibabacloud.com/help/en/kms/key-management-service/user-guide/manage-and-use-ram-secrets): lưu và xoay AccessKey RAM qua Secrets Manager.
9. [Alibaba Cloud KMS — Secret management overview](https://www.alibabacloud.com/help/en/kms/key-management-service/user-guide/secret-management-overview): secret types, phiên bản secret và rotation.
