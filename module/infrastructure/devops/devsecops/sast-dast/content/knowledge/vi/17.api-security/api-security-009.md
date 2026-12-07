# Kiểm thử webhook, callback và tương tác ngoài băng trong phạm vi cho phép

Một request API không nhất thiết kết thúc ở response HTTP đầu tiên. Dịch vụ thanh toán có thể gửi **webhook** sau khi một giao dịch đổi trạng thái; SaaS có thể gọi **callback URL** mà khách hàng đăng ký; một background worker có thể gửi HTTP request sau vài phút; và một phép thử DAST có thể chỉ thấy dấu hiệu của lỗ hổng khi một **out-of-band callback** xuất hiện. Các luồng này mở rộng ranh giới bảo mật ra khỏi controller, proxy và thao tác trình duyệt thông thường.

Có hai chiều cần bảo vệ độc lập: **bên nhận webhook** phải xác minh ai gửi, nội dung gì, event có được phép xử lý và có bị lặp; **bên gửi webhook** phải bảo đảm chỉ kết nối đến địa chỉ được phép, không đưa dữ liệu sai tenant hoặc thông tin nhạy cảm ra ngoài. **OAST** (Out-of-Band Application Security Testing) bổ sung kênh thu bằng chứng cho các thao tác xảy ra ngoài response ban đầu, nhưng **nhìn thấy một callback không tự chứng minh đã đọc secret hoặc khai thác được mạng nội bộ**.

Bài thuộc chương **Bảo mật API** của mô-đun **DEVSECOPS_SAST_DAST**. Mô-đun hướng tới phân biệt **SAST** (phân tích bảo mật tĩnh) với **DAST** (kiểm thử ứng dụng đang chạy), chọn kỹ thuật phát hiện lỗ hổng, đọc và xác minh finding, xử lý cảnh báo sai và tích hợp **Semgrep, CodeQL, OWASP ZAP** vào CI/CD. Trọng tâm bài là **kiểm thử webhook, callback và tương tác ngoài băng trong phạm vi cho phép** trên tài khoản, tenant, sự kiện và HTTP sink giả lập.

**Sau bài học, bạn có thể:**

- Phân biệt inbound/outbound webhook, business callback, OAuth redirect callback, polling và OAST.
- Vẽ trust boundaries cho HTTP receiver, signature, queue, worker, subscriber URL, DNS, egress proxy và OAST collector.
- Kiểm **chữ ký HMAC trên raw body, key rotation, replay, idempotency, retry, ordering và tenant ownership**.
- Kiểm **callback URL, SSRF policy, redirect, DNS rebinding, IP validation tại connect time, TLS và egress isolation**.
- Thiết kế bài thử **HTTP stub/OAST** có marker vô hại, phân biệt DNS callback và HTTP callback, gắn correlation ID.
- Dùng **Semgrep/CodeQL** để tìm code path và **ZAP** để quan sát request/callback, không nhầm tín hiệu với confirmed finding.
- Đưa các test vào CI/CD với trạng thái **PASS, FAIL, INCOMPLETE, COVERAGE_GAP** rõ ràng.

> **Giới hạn an toàn:** Chỉ kiểm thử các host, đường dẫn, callback URL, tài khoản và data fixture được cấp quyền. Các hostname **.test** bên dưới chỉ minh họa; muốn chạy thật phải có DNS/mạng sandbox do tổ chức sở hữu. Không thử cloud metadata, loopback, tài nguyên nội bộ thật, endpoint đối tác hoặc collector Internet chưa được phê duyệt. Không đặt secret hay PII vào OAST callback.

## 1. Phân biệt những luồng thường cùng được gọi là callback

| Khái niệm | Chiều request | Chức năng | Rủi ro cần kiểm |
|---|---|---|---|
| **Inbound webhook** | Provider → API của ta | Thông báo sự kiện | Event giả, chữ ký sai, replay, tenant confusion |
| **Outbound webhook** | Ứng dụng → subscriber URL | Gửi sự kiện cho khách hàng | SSRF, đích ngoài scope, sai owner, lộ dữ liệu |
| **Business callback** | Worker → URL đã đăng ký | Báo kết quả bất đồng bộ | Quyền đăng ký, retry, dữ liệu, timeout |
| **OAuth/OIDC callback** | Browser redirect → redirect URI | Hoàn tất login/consent | State, PKCE, redirect URI, token/code handling |
| **Payment callback** | Provider → merchant | Đồng bộ giao dịch | Authentication, đối chiếu transaction, duplicate |
| **OAST callback** | Target bị kiểm thử → collector | Bằng chứng tương tác ngoài băng | Attribution, collector availability, scope |
| **Polling** | Client → API trạng thái | Thay cho push event | Quyền theo job/object và rate limiting |

**Không dùng chung cách kiểm bảo mật cho mọi callback.** OAuth redirect cần state/PKCE; webhook cần message authentication và idempotency; OAST cần quan sát và correlation.

### 1.1. Vì sao response HTTP đầu tiên không đủ?

Một luồng giả:

~~~text
Client -> POST /orders -> 202 Accepted
                      -> event stored
                      -> queue
                      -> webhook worker
                      -> POST subscriber callback
                      -> retry if timeout
~~~

Khi trả 202, server mới có thể **chấp nhận yêu cầu**, chưa chứng minh event đã đến đúng subscription, đúng tenant hoặc được xử lý một lần. Phải quan sát **state, queue, logs, callback sink và kết quả sau retry**.

### 1.2. Sơ đồ các ranh giới

~~~mermaid
flowchart LR
    P["Provider sandbox"] -->|Inbound event| R["Webhook Receiver"]
    R --> V["Verify signature/tenant"]
    V --> Q["Durable inbox + queue"]
    Q --> H["Business handler"]
    H --> S["Outbound publisher"]
    S --> C["URL/IP policy at connect time"]
    C --> E["Egress gateway"]
    E --> A["Subscriber sink A"]
    E --> B["Subscriber sink B"]
    T["Authorized DAST"] --> X["Benign input with marker"]
    X --> H
    H -. "Unexpected or expected callback" .-> O["OAST sink nội bộ"]
~~~

**Một webhook receiver xác minh chữ ký tốt vẫn có thể phát callback ra đích không được phép; một publisher an toàn về SSRF vẫn có thể nhận event giả.** Hai hướng phải được test riêng.

## 2. Xác định phạm vi và quyền trước khi thực hiện

Mô hình lab giả lập:

| Thành phần | Địa chỉ giả | Quyền |
|---|---|---|
| Receiver API | https://receiver.staging.example.test/hooks/provider | Chỉ nhận event test |
| App quản lý subscription | https://saas.staging.example.test | Tài khoản tenant A/B giả |
| Subscriber A | https://sink-a.lab.test/events | Sink do đội kiểm thử sở hữu |
| Subscriber B | https://sink-b.lab.test/events | Sink do đội kiểm thử sở hữu |
| OAST collector | https://oast.lab.test/cb/marker-test | Chỉ marker giả |
| Denied destination | https://blocked.lab.test/events | Host thử nghiệm cố tình bị policy chặn |

**Các địa chỉ không có hạ tầng chạy sẵn và không phải đích để tự quét.** Khi triển khai, tổ chức phải xác nhận DNS, port, IP, proxy, scope và người phê duyệt.

### 2.1. Phạm vi phải ghi cả chiều outbound

- **Inbound:** host/path/method nào được gửi webhook, provider test nào, event type nào.
- **Outbound:** worker được kết nối những sink nào, network egress, redirect, DNS policy và TLS.
- **Tenant:** A-admin được đăng ký subscription A nhưng không thể sửa hoặc xem secret B.
- **Dữ liệu:** chỉ hóa đơn/số dư/test marker giả, không PII hoặc giao dịch thật.
- **Tải:** max payload bytes, concurrency, retry attempts, backoff và thời gian.
- **Thời điểm:** window cho worker async và collector polling.
- **Evidence:** correlation IDs, delivery attempts, resolved addresses, event state, sanitized logs.
- **Điểm dừng:** có request ngoài scope, lộ secret, side effect trên dữ liệu khác hoặc vượt quota.

**Context/Scope của ZAP không giới hạn toàn bộ request server-to-server.** Worker phải được bảo vệ bằng egress/firewall/proxy ở hạ tầng thật.

### 2.2. Mỗi case cần expected behavior

Ví dụ, khi thử URL thuộc nhóm blocked:

~~~text
Expected:
  API không kích hoạt subscription không hợp lệ;
  worker không kết nối tới blocked.lab.test;
  egress log ghi block decision;
  sink blocked nhận 0 request;
  không gửi payload bí mật;
  không retry vô hạn.
~~~

Nếu chưa thu được egress log, không coi một response 400 hoặc 403 ở registration là bằng chứng tất cả worker paths đều an toàn.

## 3. Lab với HTTP sink và log ngoài băng

Một phòng thử nghiệm tối thiểu gồm **receiver**, **publisher simulator**, **durable inbox/worker**, **hai HTTP sinks A/B** và **DNS/egress logger**. Mỗi sink chỉ lưu metadata test:

- Case ID, run ID, marker ngẫu nhiên.
- Timestamp, method, URL path đã làm sạch.
- Event ID, delivery attempt, HTTP status.
- Test tenant A/B, số byte payload, không lưu PII.
- Destination đã được kiểm và kết quả connect/TLS.
- Correlation giữa API request khởi tạo và callback.

Không ghi nguyên **Authorization, Cookie, HMAC secret, OAuth code, signed URL thật, nội dung file hoặc webhook payload chứa dữ liệu riêng** vào log.

### 3.1. Phân biệt hai loại sink

**Webhook sink hợp lệ** là đích đã được đăng ký và chủ subscription cho phép. Nó nhận event theo thiết kế.

**OAST collector** nhận một tương tác do phép thử kích hoạt, ví dụ backend bất ngờ lấy URL tham chiếu từ dữ liệu nhập. Collector chỉ có ý nghĩa bảo mật khi **hành vi callback trái policy**. Một callback hợp lệ tới webhook sink **không tự là lỗ hổng**.

### 3.2. Cần quan sát nhiều lớp

~~~mermaid
flowchart TD
    T["Test client"] --> API["Staging API"]
    API --> Q["Queue/worker"]
    Q --> G["Egress proxy"]
    G --> H["Authorized HTTP sink"]
    API --> L["Application log / audit"]
    Q --> L
    G --> N["DNS/IP/connect logs"]
    H --> C["Callback receipt logs"]
    L --> E["Evidence correlation"]
    N --> E
    C --> E
~~~

**History của browser proxy không tự quan sát được request outbound từ worker**, vì vậy cần log tại ứng dụng/egress/sink.

## 4. Inbound webhook: xác minh publisher trước side effect

Webhook URL công khai có thể bị bất kỳ HTTP client nào gọi tới. **Không dùng User-Agent, IP nguồn, một header tùy ý hoặc việc request có HTTPS làm bằng chứng xác thực duy nhất**.

Quy trình bảo vệ đề xuất:

1. Áp ingress body-size và rate limits.
2. Lấy **raw request body bytes**, không parse/chuyển đổi trước.
3. Xác định integration/secret có quyền dùng theo cấu hình tin cậy.
4. Verify **chữ ký** theo provider contract (HMAC, asymmetric signature hoặc mTLS phù hợp).
5. Từ chối chữ ký thiếu/sai, không enqueue business event.
6. Parse JSON/XML có giới hạn, validate schema và **event type**.
7. Ánh xạ event tới **đúng tenant, provider account, resource** đã xác minh.
8. Persist event một cách bền vững, atomically deduplicate.
9. ACK theo hợp đồng provider rồi xử lý nghiệp vụ bằng worker idempotent.
10. Audit, metrics và retry/recovery theo policy.

### 4.1. HMAC bảo vệ điều gì?

HMAC-SHA256 giúp xác nhận payload đã được ký bằng shared secret thích hợp. Tuy nhiên nó **không tự đảm bảo**:

- Event chưa từng được gửi trước đó (**replay**).
- Event chưa bị xử lý ở queue khác (**deduplication**).
- Event type hợp lệ với integration hoặc tenant.
- Header event/delivery ID được xác thực nếu **không nằm trong dữ liệu được ký**.
- Service đã xử lý bền vững trước khi ACK.
- Không có DoS, outbound SSRF hoặc rò dữ liệu theo role.

**Chữ ký đúng chỉ là một lớp.** Authorization và idempotency vẫn bắt buộc.

### 4.2. Phải xác minh raw bytes

Payload:

~~~json
{"id":"evt-test-1","status":"paid"}
~~~

Nếu JSON được parse và serialize lại, nó có thể thành:

~~~json
{"status":"paid","id":"evt-test-1"}
~~~

Hai object cùng ý nghĩa nhưng **byte order khác**. Với provider HMAC trên raw body, tính MAC sau re-serialization có thể sai. Middleware/parser không được đổi body trước verification.

### 4.3. Không trộn chữ ký giữa providers

| Provider/kiểu | Cơ chế | Điều cần chú ý |
|---|---|---|
| **GitHub webhook** | X-Hub-Signature-256, sha256=hex, HMAC của raw body | Header delivery ID không mặc nhiên được ký |
| **Stripe webhook** | Stripe-Signature theo timestamp + signed payload của Stripe | Dùng SDK/contract riêng, không dùng thuật toán header GitHub |
| **Provider nội bộ** | HMAC hoặc signature trên envelope được định nghĩa | Ký timestamp/event ID nếu cần chống replay |
| **OAuth callback** | State, PKCE, redirect URI, token validation | Không dùng webhook HMAC để thay |

Không có một header và thuật toán nào áp dụng cho mọi provider. Dùng **tài liệu/SDK chính thức** và test vectors phù hợp.

## 5. Java: ví dụ HMAC trên raw payload theo kiểu GitHub

Đoạn mã sau cho **JDK 17+** dùng **HexFormat**, và chỉ minh họa cơ chế header **X-Hub-Signature-256: sha256=...**. Secret lấy từ secret store, không hard-code.

~~~java
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class WebhookHmacVerifier {
    private WebhookHmacVerifier() {}

    public static boolean verify(
            byte[] rawBody,
            String signatureHeader,
            byte[] secret) throws GeneralSecurityException {

        if (rawBody == null || secret == null || secret.length == 0
                || signatureHeader == null
                || !signatureHeader.startsWith("sha256=")) {
            return false;
        }

        String hex = signatureHeader.substring("sha256=".length());
        if (hex.length() != 64) {
            return false;
        }

        byte[] provided;
        try {
            provided = HexFormat.of().parseHex(hex);
        } catch (IllegalArgumentException invalidHex) {
            return false;
        }

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        byte[] expected = mac.doFinal(rawBody);
        return MessageDigest.isEqual(expected, provided);
    }
}
~~~

**Lưu ý:**

- Body-size limit phải được áp từ **server/ingress/stream** trước khi cấp phát byte[] lớn.
- Header cần đúng định dạng provider; một HMAC thành công không tự chứng minh quyền theo tenant.
- Secret phải thuộc **đúng integration**. Không chọn key chỉ dựa trên tenantId chưa xác minh từ JSON.
- Không log raw secret, body chứa PII hoặc signature.
- Key rotation cần có thời hạn hợp lệ và test riêng.
- **MessageDigest.isEqual** dùng để so MAC có chiều dài cố định.
- Hàm không ngăn **replay**; cần logic bên dưới.

### 5.1. Controller Spring chỉ để minh họa thứ tự

~~~java
@PostMapping(path = "/hooks/provider", consumes = "application/json")
ResponseEntity<Void> receive(
        @RequestBody byte[] rawBody,
        @RequestHeader(value = "X-Hub-Signature-256",
                       required = false) String signature) throws Exception {

    if (rawBody.length > MAX_TEST_BODY_BYTES) {
        return ResponseEntity.status(413).build();
    }

    byte[] secret = secretStore.forVerifiedIntegration();

    if (!WebhookHmacVerifier.verify(rawBody, signature, secret)) {
        return ResponseEntity.status(401).build();
    }

    VerifiedEvent event = parser.validate(rawBody);
    authorization.checkProviderTenantAndType(event);
    durableInbox.insertIfAbsent(event); // transaction + uniqueness

    return ResponseEntity.accepted().build();
}
~~~

Đây là **pseudocode có các dependency chưa định nghĩa**, không phải ứng dụng có thể copy compile ngay. Trong sản phẩm thật, **rawBody đã được cấp phát trước khi vào method**, nên phải có giới hạn body ở ingress. Trả 202 chỉ khi event đã persist theo hợp đồng; worker sau đó xử lý idempotently.

## 6. Replay, idempotency và event identity

Webhook thường có thể được giao **at-least-once**. Một publisher có thể retry nếu không nhận được ACK, và hai worker có thể xử lý trùng cùng event.

### 6.1. Chữ ký hợp lệ vẫn có thể bị gửi lại

Một event **invoice.paid** có MAC đúng nhưng được gửi hai lần. Nếu handler luôn tăng số dư, người nhận có thể được cộng tiền hai lần. Cần một **state transition có điều kiện** và idempotency key.

~~~text
Business event:
  provider: payment-simulator
  account: test-integration-A
  eventId: evt-test-001
  target: invoice-A-001

Expected:
  invoice pending -> paid (một lần)
  repeated delivery -> no second state change
  outbound confirmation -> logical event once
~~~

### 6.2. Deduplication phải dùng identity có cơ sở xác thực

Khóa mẫu:

~~~text
(provider, integration_account, authenticated_event_id)
~~~

**Cảnh báo:** một số provider ký raw body nhưng **không ký header delivery ID**. Nếu chỉ dùng header ấy làm idempotency key, người nắm body + MAC có thể thay header khi replay. Cần dựa vào identity nằm trong dữ liệu đã xác thực, hợp đồng provider và **business state machine**. Không tự tuyên bố một header đã được ký chỉ vì provider gửi nó.

### 6.3. Timestamp/nonce

Một provider nội bộ có thể định nghĩa:

~~~text
signed_input = timestamp + "." + raw_body
signature = HMAC_SHA256(secret, signed_input)
~~~

Đây **chỉ là ví dụ hợp đồng tự thiết kế**, không áp cho GitHub/Stripe một cách tùy tiện. Timestamp phải **được xác thực bởi chữ ký** và so với cửa sổ chấp nhận; header thời gian không được ký không chống replay. Kiểm clock drift và provider retry delay để tránh từ chối sự kiện hợp lệ vô cớ.

### 6.4. Durable inbox và concurrency

Ví dụ PostgreSQL:

~~~sql
CREATE TABLE webhook_inbox (
    provider VARCHAR(80) NOT NULL,
    integration_id VARCHAR(120) NOT NULL,
    event_id VARCHAR(200) NOT NULL,
    state VARCHAR(40) NOT NULL,
    received_at TIMESTAMP NOT NULL,
    PRIMARY KEY (provider, integration_id, event_id)
);

INSERT INTO webhook_inbox
    (provider, integration_id, event_id, state, received_at)
VALUES
    (:provider, :integration_id, :event_id,
     'RECEIVED', CURRENT_TIMESTAMP)
ON CONFLICT (provider, integration_id, event_id)
DO NOTHING;
~~~

Unique constraint xử lý race tốt hơn **SELECT rồi INSERT** không nguyên tử. Nhưng **exactly-once business side effects** còn đòi transaction/outbox, idempotent downstream và cơ chế recovery; không được coi một unique row đủ bảo vệ mọi hành vi.

## 7. ACK, retry, backoff và xử lý bất đồng bộ

~~~mermaid
sequenceDiagram
    participant P as Publisher
    participant R as Receiver
    participant I as Durable Inbox
    participant W as Worker
    P->>R: Signed event
    R->>R: Authenticate + schema + tenant
    R->>I: Persist atomically
    alt Commit thành công
        I-->>R: committed
        R-->>P: ACK success per contract
        I->>W: Process asynchronously
        W->>W: Idempotent state transition
    else Persist lỗi
        I-->>R: error
        R-->>P: Retryable error per contract
    end
~~~

**Trả 2xx trước khi persist** có thể làm mất event nếu ứng dụng crash. **Đợi business workflow dài trước ACK** có thể khiến provider timeout và retry. Cách phổ biến là **verify → durable persist → ACK → async processing**, nhưng status/retry semantics phải theo từng provider.

### 7.1. Retry matrix

| Tình huống | Kỳ vọng |
|---|---|
| Sink trả 200 | Delivery hoàn thành theo hợp đồng |
| Sink trả 503 một lần rồi 200 | Retry có giới hạn/backoff |
| Network timeout | Không gửi vô hạn hoặc tăng tải quá mức |
| Sink trả 429 | Tôn trọng chính sách retry/rate |
| Sink trả 3xx | Không tự follow ngoài policy |
| Worker crash khi gửi | Recovery không làm sai state |
| Subscription bị thu hồi | Pending jobs dừng theo revocation policy |
| Event v3 tới trước v2 | Không rollback sang trạng thái cũ |

**Không phải mọi 4xx/5xx đều có semantics giống nhau giữa providers**. Khi test, dựa trên hợp đồng thật chứ không tự định nghĩa một cách chung chung.

### 7.2. Ordering

Nếu sự kiện **updated v3** tới trước **updated v2**, handler không nên ghi đè state mới bằng state cũ. Có thể dùng version, sequence, optimistic locking hoặc truy vấn trạng thái chuẩn từ provider. Không dựa vào thứ tự delivery nếu provider không cam kết.

### 7.3. Dead-letter và audit

Queue có thể đưa event thất bại vào dead-letter storage. Kênh này cần ACL, retention và redaction; không ghi nguyên dữ liệu riêng của tenant vào log công khai. Retry worker phải giữ đúng verified tenant context, không dùng default tenant hoặc session cũ.

## 8. Tenant isolation và quyền quản lý subscription

Một ứng dụng đa thuê có thể cho tenant A và tenant B đăng ký callback khác nhau:

| Ký hiệu | Tenant A | Tenant B |
|---|---|---|
| Admin | admin-A | admin-B |
| Event | order-A-shipped | order-B-shipped |
| Subscription | sub-A | sub-B |
| Sink | sink-a.lab.test | sink-b.lab.test |
| Marker | A_ONLY_TEST | B_ONLY_TEST |
| Secret | secret-A-test | secret-B-test |

Các kiểm tra cần có:

1. admin-A tạo và sửa được sub-A nếu có permission.
2. admin-A **không sửa/xóa/đọc secret** của sub-B.
3. User A chỉ có quyền đọc không thể tự đăng ký webhook nếu policy không cho.
4. Event A chỉ được route tới subscribers đã được cấp quyền của A.
5. Payload gửi cho A không chứa marker/data của B.
6. Khi thay callback URL, phải có authorization và ownership verification lại.
7. Support/break-glass access có scope, thời hạn và audit.
8. Nếu chia sẻ cross-tenant được thiết kế, chỉ đúng resource/event type có grant mới được phát.

**Định danh tenant trong URL/body không đủ**. Tenant context phải đến từ identity và membership đã kiểm phía server, không tin trường tenantId do client tự gửi.

## 9. Outbound webhook: URL subscriber là một input cần kiểm

Publisher có thể cho subscriber nhập:

~~~http
POST /api/v1/webhook-subscriptions HTTP/1.1
Host: saas.staging.example.test
Content-Type: application/json
Authorization: Bearer [TEST_ADMIN_A_TOKEN]

{
  "eventTypes": ["order.shipped"],
  "callbackUrl": "https://sink-a.lab.test/events"
}
~~~

Đăng ký URL có thể khiến worker **kết nối tới một địa chỉ do người dùng chọn**, tạo rủi ro **Server-Side Request Forgery (SSRF)**. Cần kiểm **lúc đăng ký và lúc thực kết nối**.

### 9.1. Biện pháp theo loại hệ thống

| Mô hình | Bảo vệ |
|---|---|
| Chỉ liên kết 2–3 provider cố định | Exact allowlist scheme/host/port |
| Subscriber được nhập URL công khai | URL parser chuẩn + destination IP policy + egress gateway |
| Kết nối nội bộ giữa services | Service identity, mTLS, network allowlist |
| Sandbox test | Chỉ những sink nội bộ được phê duyệt |
| Custom domain từng tenant | Verify domain ownership và permission của tenant |

### 9.2. Kiểm những gì ở URL?

- **Scheme** HTTPS theo policy production; không chấp nhận protocol tùy ý.
- **Host/port** theo exact allowlist hoặc chính sách đích công khai.
- **userinfo, fragments, malformed URLs** và encoding mơ hồ bị xử lý đúng.
- **IP sau DNS** có thuộc mạng được phép không, gồm IPv4 và IPv6.
- Không cho HTTP client tự kết nối tới **loopback, link-local, private/special-use** ngoài những đích được định danh, phê duyệt riêng cho môi trường.
- **Redirects** tắt hoặc được validate lại từng hop.
- **TLS certificate/hostname verification** bật đúng.
- Không gửi webhook secret hoặc Authorization header tới đích chưa được phê duyệt.
- Event payload tối thiểu, không chứa PII/secret ngoài nhu cầu.

Với lab cố tình dùng private IP, cần allowlist **đúng sink giả** ở network sandbox; không mở toàn bộ private ranges cho production.

## 10. DNS rebinding và thời điểm xác minh đích

Giả sử API kiểm hostname khi user đăng ký subscription. Nhiều phút sau, worker dùng HTTP client, DNS có thể trả IP khác. Nếu code kiểm IP đầu tiên rồi HTTP client tự resolve lại, đích thật khi kết nối có thể **khác IP đã được xác minh**.

~~~mermaid
sequenceDiagram
    participant API as Registration API
    participant DNS as DNS
    participant W as Delivery Worker
    participant E as Egress Gateway
    API->>DNS: Resolve at registration
    DNS-->>API: Address T1
    API->>API: Store validated URL
    Note over API,W: Thời gian trôi qua
    W->>E: Connect to subscriber hostname
    E->>DNS: Resolve for actual connection
    DNS-->>E: Address T2
    E->>E: Validate IP actually connected
    alt permitted
        E-->>W: Connect to checked IP with correct TLS hostname
    else denied
        E-->>W: Block and audit
    end
~~~

**Yêu cầu kỹ thuật:** xác minh **IP thực sự được dùng tại connect time** qua HTTP client connector hoặc egress proxy tin cậy, giữ đúng hostname gốc cho **Host, TLS SNI và certificate verification**. Chỉ resolve lại trước connect nhưng để client resolve lần thứ ba **không đóng được TOCTOU gap**.

### 10.1. Redirect

Chính sách đơn giản nhất cho webhook là **không follow redirect**. Nếu nghiệp vụ cần follow, mọi hop phải trải qua scheme, hostname, port, IP và egress checks; giới hạn số hop. Không chỉ kiểm URL ban đầu.

### 10.2. Đừng chỉ dựa vào chuỗi host

Những mẫu sai thường gặp:

- So substring/endsWith mà không có boundary và parser đúng.
- Chỉ kiểm IPv4, bỏ qua IPv6/special-use.
- Không kiểm toàn bộ DNS answers hoặc fallback connection.
- Chỉ kiểm khi registration, không kiểm retry/delivery.
- Vô hiệu TLS verification vì callback không kết nối được.
- Tin route/gateway khác sẽ tự chặn mọi outbound.
- Cho redirect đi qua đích ngoài phạm vi.

**Không cần dùng địa chỉ cloud metadata hay một máy nội bộ thật** để test policy. Trong sandbox dùng một destination giả bị egress chặn, rồi assert không có connect.

## 11. Vòng đời registration, verification và revocation

Một subscription có thể đi qua:

~~~text
CREATED -> PENDING_VERIFICATION -> ACTIVE
       -> SUSPENDED -> REVOKED
~~~

Quy trình phù hợp:

1. User có quyền quản lý webhook của đúng tenant.
2. Server parse callback URL, áp URL/network policy.
3. Nếu cần xác minh quyền sở hữu endpoint, gửi challenge vô hại tới đích được phép.
4. Chỉ ACTIVE mới nhận business events.
5. Worker tải lại trạng thái subscription/owner và áp egress policy trước mỗi delivery.
6. Khi URL thay đổi, verify lại quyền sở hữu đích.
7. Khi REVOKED, ngừng tạo delivery mới và xử lý pending attempts theo chính sách.
8. Logs ghi người thay đổi, thời gian và kết quả, không lộ secret.

**Ownership của callback URL không thay quyền tenant**. Một người có thể kiểm soát HTTP sink nhưng không có quyền nhận sự kiện của tenant B.

## 12. Payload minimization và an toàn dữ liệu ngoài hệ thống

Một payload thử nghiệm đủ dùng:

~~~json
{
  "eventId": "evt-A-001",
  "eventType": "order.shipped",
  "tenantId": "tenant-A",
  "resourceId": "order-A-001",
  "occurredAt": "2026-12-07T00:00:00Z"
}
~~~

Không gửi nguyên hồ sơ khách hàng, token, mã truy cập hoặc dữ liệu tài chính khi subscriber chỉ cần event type và resource ID. Nếu subscriber cần chi tiết, có thể cho họ gọi API với authentication/authorization riêng.

### 12.1. Bảo vệ secrets

- Secret tách theo integration/subscription và có entropy cao.
- Secret manager, rotation, revocation và audit.
- Không gửi secret ở query string hoặc log.
- Không dùng chung signing secret giữa tenant A/B khi có thể tránh.
- Tránh vô tình chuyển credentials sang redirect target.
- Dùng TLS đúng và không bỏ hostname verification.
- Signature header xác nhận integrity/authenticity theo protocol, không tự quyết định quyền data.

## 13. OAuth/OIDC callback không phải webhook

**OAuth/OIDC callback** thường nhận authorization code qua browser redirect. Các kiểm tra khác biệt:

| Thành phần | Cần xác minh |
|---|---|
| Redirect URI | Đúng allowlist chính xác, không so substring |
| State | Ràng buộc với phiên khởi tạo, chống login CSRF |
| PKCE | Code verifier/challenge theo loại flow |
| Nonce | Kiểm OIDC ID token khi flow yêu cầu |
| Token validation | Issuer, audience, expiry, signature |
| Authorization code | Không log hoặc tái sử dụng |
| Account mapping | Không gắn nhầm user/tenant |
| Open redirect | Không chuyển code/token ra đích khác |

Không sử dụng HMAC verifier của webhook như biện pháp thay **state/PKCE**. Nếu một callback OAuth không nằm trong phạm vi bài kiểm thử, chỉ đánh dấu coverage gap, không tự thử redirect đến host ngoài quyền.

## 14. OAST: khi callback xuất hiện ngoài response gốc

OAST cung cấp đích để ghi lại tương tác **DNS/HTTP ngoài băng** xảy ra sau khi một input được xử lý. Nó hữu ích cho một số tình huống **blind SSRF**, XML external resource resolution, asynchronous resource fetch hoặc callback nghiệp vụ khác.

Ví dụ sandbox: API nhận tài liệu có trường **referenceUrl**, nhưng theo contract trường đó chỉ là mô tả, **không được dereference**. Tester dùng một URL collector nội bộ vô hại trong fixture.

~~~text
T0  Submit fixture with marker=case-014
T1  API returns 202 Accepted
T2  Worker parses fixture
T3  DNS/egress logger notes attempt to resolve oast.lab.test
T4  OAST collector may see HTTP callback
T5  Correlate runId, jobId, marker, timestamp and worker log
~~~

Nếu ứng dụng không được phép truy cập URL ấy mà log xác nhận worker kết nối, đó là **unexpected outbound interaction** cần điều tra. Nhưng **không tự suy rằng đã đọc file, truy cập metadata thật hoặc lấy được secret**; đó là kết luận mạnh hơn cần bằng chứng riêng và không nên kiểm ngoài scope.

### 14.1. Phân biệt bằng chứng

| Evidence | Cho biết | Không chứng minh |
|---|---|---|
| DNS lookup có marker | Có hoạt động phân giải tên | HTTP request thành công |
| TLS connect attempt | Có nỗ lực bắt tay TLS | Đã nhận response body |
| HTTP callback tới sink | Có HTTP request đến collector | Đã truy xuất dữ liệu nhạy cảm |
| Callback chứa test marker | Dữ liệu fixture đã đi tới sink | Có dữ liệu production bị lộ |
| Không có callback | Chưa quan sát tại sink | Parser/worker luôn an toàn |
| Callback từ proxy/NAT | Một thành phần mạng chuyển request | IP nguồn xác định duy nhất service |
| Callback sau 30 giây | Có hoạt động bất đồng bộ | Tự động thuộc đúng case nếu marker trùng |

**DNS query có thể xuất phát từ resolver, browser preview, security product hoặc test khác.** Không quy trách nhiệm chỉ bằng IP nguồn. Dùng marker duy nhất và logs phía ứng dụng.

### 14.2. Marker phải vô hại

~~~text
runId: run-api-security-001
caseId: benign-reference-014
testMarker: random-8d01b7
collector: https://oast.lab.test/cb/random-8d01b7
expectedOutbound: 0
~~~

Marker không được encode email, token, secret, nội dung file hoặc PII. Mỗi case dùng marker riêng; ghi UTC, correlation request/job ID và cửa sổ chờ. Nếu collector không hoạt động, báo **INCOMPLETE**, không PASS.

## 15. OAST trong OWASP ZAP: tín hiệu nào được ghi nhận?

OWASP ZAP có add-on **Out-of-band Application Security Testing Support (OAST Support)**. Tùy phiên bản, các dịch vụ được hỗ trợ có thể gồm **Callbacks**, **BOAST**, **Interactsh**; tài liệu ZAP cung cấp **OAST Tab** để đọc thông điệp ngoài băng, gồm ID, timestamp, method, URL, handler và thông tin nguồn tương ứng.

**Điểm đáng chú ý:** callback có thể đến **sau khi một active scan step đã kết thúc**. Một finding dùng OAST có thể được ghi nhận muộn, hoặc không gắn trực tiếp với một request scan trong báo cáo tức thời. Vì vậy cần bảo đảm **collector đang hoạt động, có window chờ và có correlation**.

### 15.1. Cần phân biệt các nguồn bằng chứng

| Nguồn | Điều quan sát được | Điểm mù |
|---|---|---|
| **ZAP HTTP History** | Inbound requests/responses qua proxy | Worker→external callback có thể không qua proxy |
| **Sites/Spider tree** | URL đã khám phá hoặc nhập từ spec | Không xác nhận event được xử lý |
| **ZAP OAST Tab** | Thông điệp callback theo OAST service được cài | Phụ thuộc listener, polling, network và attribution |
| **App log** | Job state, worker identity, tenant, exception | Có thể thiếu packet-level result |
| **Egress gateway log** | DNS/IP/connect, allow/deny, TLS errors | Không tự biết đúng policy nghiệp vụ |
| **HTTP sink log** | Callback thực sự đến sink thử nghiệm | Cần đối chiếu để biết request phát từ đâu |
| **Durable inbox/queue** | Event ID, retry, xử lý nghiệp vụ | Không chứng minh outbound bị chặn nếu log mạng thiếu |

**Không coi số lượng callback hay alert trong ZAP là số lỗ hổng đã xác nhận.** Một event hợp lệ gửi đến đúng sink là hoạt động mong đợi, không phải SSRF.

### 15.2. Quy trình ZAP/OAST trong sandbox

1. Xác định host API in-scope, kịch bản thử nghiệm và đích OAST do đội kiểm thử sở hữu.
2. Cấu hình ZAP Context/Scope, exclusions, auth test; không đưa domain ngoài quyền vào active scan.
3. Kiểm add-on OAST và listener/collector đã hoạt động.
4. Tạo marker riêng, ghi mapping **runId → requestId → jobId → marker**.
5. Gửi payload vô hại vào endpoint được phê duyệt.
6. Quan sát request ban đầu trong History và response (có thể là 202).
7. Đợi worker theo thời gian giới hạn; quan sát OAST Tab, HTTP sink và egress log.
8. Phân biệt DNS query, connect attempt và HTTP request.
9. Correlate timestamp, source và marker; loại trừ callback từ test runner/crawler khác.
10. Kết luận đúng mức: expected behavior, unexpected outbound, confirmed policy violation, incomplete hoặc needs investigation.

**Không tự mở firewall, cho phép callback tới mạng Internet rộng hoặc dùng public OAST collector** chỉ vì ZAP cần nhìn thấy tín hiệu. Với môi trường giới hạn, dùng HTTP stub nội bộ và ghi rõ giới hạn phép thử.

### 15.3. Ứng dụng callback listener khác endpoint business webhook

Một số ZAP components có thể tạo URL khiến server mục tiêu gửi request về **ZAP Callbacks service**. Đây là một cách ghi lại hành vi ngoài băng. Nhưng endpoint callback do ZAP tạo **không tự là webhook subscription hợp lệ** của sản phẩm; việc test cần phân biệt hai loại traffic và authorization tương ứng.

## 16. Ma trận kiểm thử inbound webhook

Giả sử receiver nhận event giả **invoice.paid**, có HMAC secret thử nghiệm. Mọi phép thử chỉ dùng ledger giả.

| Case | Input/điều kiện | Kỳ vọng và bằng chứng |
|---|---|---|
| I01 | Raw payload hợp lệ, MAC hợp lệ | Nhận, persist, xử lý đúng một lần |
| I02 | Thiếu signature | Từ chối, không enqueue |
| I03 | MAC sai | Từ chối và không side effect |
| I04 | Sửa một byte trong body, giữ MAC cũ | Verification thất bại |
| I05 | JSON sai schema nhưng MAC hợp lệ | Validation từ chối trước business handler |
| I06 | Event type không đăng ký | Không thực thi handler khác |
| I07 | Replay event y nguyên | Không tạo side effect lần hai |
| I08 | Đổi header delivery ID không được ký | Không bypass event-level idempotency |
| I09 | Timestamp quá cũ trong contract có signed timestamp | Từ chối theo tolerance |
| I10 | Sửa timestamp nhưng giữ MAC | Signature thất bại nếu timestamp được ký |
| I11 | Event tenant B dưới integration A | Không cập nhật dữ liệu B |
| I12 | Hai event cập nhật đến ngược thứ tự | Không lùi trạng thái hợp lệ |
| I13 | Hai delivery đồng thời | Không double insert/commit |
| I14 | Payload vượt giới hạn nhỏ của test | Từ chối sớm, không cạn RAM |
| I15 | Secret cũ hết hạn rotation | Từ chối |
| I16 | DB unavailable khi nhận event | Không ACK thành công giả |
| I17 | Crash sau durable persist | Recovery xử lý event một lần |
| I18 | Header thiếu hoặc bị sửa không thuộc MAC | Không mặc nhiên tin metadata đó |
| I19 | Sai content type / malformed encoding | Từ chối theo contract |
| I20 | Rate limit test nhỏ | Không tạo retry storm / log secret |

**Không phải mọi provider hỗ trợ signed timestamp hoặc signed event ID.** Với những trường hợp không thuộc contract, ghi **NOT_APPLICABLE** và kiểm business idempotency bằng các dữ liệu thực sự đã được xác thực. Đừng tuyên bố có replay prevention chỉ dựa trên delivery header chưa ký.

### 16.1. Kiểm side effect thay vì chỉ status code

Một request có MAC sai nhưng receiver trả 401 có thể vẫn gây lỗi nếu worker đã được enqueue trước verification. Assertion cần kiểm:

- Invoice/order giả không đổi trạng thái.
- Ledger balance không thay đổi.
- Không phát outbound webhook và notification.
- Không có business job mới trong queue.
- Không có bản ghi được tạo ở tenant khác.
- Log giữ đủ trace nhưng không lộ dữ liệu nhạy cảm.

### 16.2. Baseline và negative case luôn đi đôi

Để test MAC sai có giá trị, trước đó phải chứng minh **cùng integration, cùng tenant, cùng body hợp lệ với MAC đúng** sẽ được chấp nhận. Nếu tất cả request đều 401 do môi trường chưa cấu hình secret, negative test không chứng minh control hoạt động.

## 17. Ma trận kiểm thử outbound webhook và SSRF policy

| Case | URL hoặc trạng thái giả | Kết quả mong đợi |
|---|---|---|
| O01 | A-admin tạo subscription sink A | Được theo permission |
| O02 | A-viewer không có quyền quản trị | Bị từ chối |
| O03 | A-admin sửa sub-B | Bị từ chối |
| O04 | URL sai cú pháp | Validation reject |
| O05 | URL không phải HTTPS theo policy | Không active subscription |
| O06 | Port không được cho phép | Reject |
| O07 | Host near-match nhưng không thuộc allowlist | Reject |
| O08 | URL chứa userinfo hoặc scheme lạ | Reject |
| O09 | Host sandbox thuộc deny group | Worker không kết nối |
| O10 | DNS trả IP bị chặn | Không kết nối |
| O11 | DNS thay đổi giữa registration và delivery | Kiểm IP tại connect time |
| O12 | Đích hợp lệ 302 sang đích bị chặn | Không follow trái quyền |
| O13 | TLS certificate không hợp lệ | Không tắt verification |
| O14 | sink A nhận event A | Đúng tenant, payload tối thiểu |
| O15 | sink A nhận event B | **FAIL** nếu không có grant |
| O16 | Sink trả 503 rồi 200 | Retry hữu hạn, backoff đúng |
| O17 | Sink timeout | Không gửi request vô hạn |
| O18 | Subscription bị thu hồi | Pending delivery tuân revocation |
| O19 | Thay URL sau verify | Phải xác minh/kiểm lại |
| O20 | Worker restart sau lỗi | Không mất event/không double action |
| O21 | Error log / report | Không chứa secret hoặc body riêng |
| O22 | Egress proxy lỗi | Fail closed, không bypass trực tiếp |

Các ca kiểm URL/DNS **phải dùng đích giả do tổ chức sở hữu và policy thử nghiệm**. Không gửi request tới địa chỉ metadata cloud, mạng nội bộ thật hoặc host chưa được cấp phép để “thử xem có chặn không”.

### 17.1. Kiểm quyền dữ liệu không chỉ URL

Một callback URL đã được phép vẫn có thể nhận sai dữ liệu nếu worker nhầm tenant. Vì vậy:

- **sub-A** chỉ được đăng ký những event của **tenant-A** đã cấp phép.
- **sub-B** không được bị sửa bởi admin-A.
- Payload của A không chứa marker **B_ONLY_TEST**.
- Secret của A không được sử dụng để ký delivery dành cho B.
- Khi A đổi active tenant, permission phải được xác minh lại.
- Khi subscription bị thu hồi, worker không dùng trạng thái cũ để tiếp tục phát ngoài policy.

## 18. Ma trận kiểm thử OAST và tác vụ bất đồng bộ

| Case | Thí nghiệm có kiểm soát | Điều cần xác nhận |
|---|---|---|
| B01 | Fixture không có external reference | Collector 0 request |
| B02 | Đường tham chiếu được phép tới sink test | Có thể có callback theo contract |
| B03 | Tham chiếu không được phép | Không có connect trái policy |
| B04 | Worker xử lý sau 10–30 giây | Marker vẫn correlate đúng |
| B05 | Chỉ thấy DNS | Không kết luận HTTP thành công |
| B06 | Retry tạo hai callback | Gắn cùng logical event |
| B07 | Collector giữ marker từ run trước | Không nhầm test mới |
| B08 | OAST service offline | INCOMPLETE |
| B09 | Egress deny destination giả | Ghi block; không cố mở mạng |
| B10 | API trả 202 | Đợi trạng thái worker, không gọi PASS sớm |
| B11 | Callback tới từ NAT/proxy | Gắn source với job/log, không chỉ IP |
| B12 | OAST callback trễ sau khi scanner xong | Poll theo cửa sổ thời gian |
| B13 | Sink không trả response | Xem timeout/backoff và không retry storm |
| B14 | Event chứa test marker vô hại | Không log PII hoặc secret |
| B15 | App có chức năng preview URL hợp pháp | Phân biệt expected fetch và policy violation |

**Điểm quan trọng:** một callback ngoài băng là **bằng chứng của tương tác**, không tự chứng minh một lỗi nghiêm trọng hơn. Một HTTP request đúng theo contract đến sink đã đăng ký là **expected**.

## 19. Phân loại false positive, false negative và coverage gap

### 19.1. False positive có thể gặp

- Một webhook được gửi tới đúng sink như thiết kế nhưng bị scanner gọi là SSRF.
- Nhiều delivery attempts của cùng event bị diễn giải là xử lý lặp, trong khi state chỉ đổi một lần.
- OAST callback do **link preview/security scanner**, không phải worker target.
- HTTP 500 do collector giả lập sai hoặc test timeout, không phải exploit thành công.
- DNS query chỉ phản ánh resolver, chưa có HTTP connection.
- Callback chứa **marker giả**, không có dữ liệu nhạy cảm.
- SAST thấy URL flow tới HTTP client nhưng egress gateway enforce đúng destination.
- Controller trông như chưa verify chữ ký nhưng middleware có bước verify đã được xác nhận và test.

### 19.2. False negative hoặc chưa đủ độ phủ

- Worker chưa chạy khi test kết thúc.
- OAST listener chưa đăng ký hoặc polling bị tắt.
- Egress đang chặn collector, khiến không có callback quan sát được.
- DAST chưa đăng nhập đúng tenant hoặc chưa kích hoạt subscription ACTIVE.
- ZAP chỉ thấy HTTP inbound, không có app/egress logs.
- Rule Semgrep/CodeQL chưa model queue, HTTP client wrapper hoặc SSRF sink thật.
- Chữ ký được kiểm ở API gateway nằm ngoài repo scanner.
- Test chỉ gửi một event, không kiểm replay/concurrency/retry.
- Không kiểm URL thay đổi sau khi đăng ký, redirect hoặc DNS at connect time.
- Không kiểm event B đến subscription A.
- Callback có thể xảy ra ở giờ muộn hơn test window.

**Không có callback** chỉ là trạng thái “chưa quan sát”, không chứng minh **không có SSRF** khi các điều kiện kiểm chứng chưa đầy đủ.

### 19.3. Nhãn triage gợi ý

| Nhãn | Điều kiện | Hành động |
|---|---|---|
| **CONFIRMED** | Có hành vi trái policy tái hiện bằng fixture | Sửa và regression |
| **EXPECTED_BEHAVIOR** | Callback đúng chức năng và quyền | Ghi contract |
| **FALSE_POSITIVE** | Rule hoặc suy luận không áp dụng với evidence | Tinh chỉnh rule |
| **NEEDS_INVESTIGATION** | Chưa rõ source/job/tenant/ownership | Thu logs có kiểm soát |
| **INCOMPLETE** | Tool, OAST, auth hoặc worker lỗi | Chạy lại khi điều kiện đủ |
| **COVERAGE_GAP** | Thiếu tenant/event/redirect/retry path | Bổ sung test |
| **BLOCKED_BY_POLICY** | Không được phép thử đích hoặc mạng | Không mở quyền tùy tiện |
| **ACCEPTED_RISK** | Ngoại lệ có phê duyệt và thời hạn | Theo dõi owner |

## 20. SAST: tìm các đường dữ liệu và kiểm soát còn thiếu

**Semgrep/CodeQL** phát huy tác dụng khi kiểm trước deploy, đặc biệt ở nơi controller chỉ là một phần của chuỗi xử lý. Nhưng code scanner không mặc định biết provider contract, quyền tenant, DNS behavior lúc runtime, egress gateway và idempotent business state.

### 20.1. Những dấu hiệu đáng review

| Dấu hiệu | Cần xác minh |
|---|---|
| Parse JSON rồi mới verify HMAC | Có dùng raw body thực tế? |
| Verify signature trong một số route, route khác không | Có bypass event handler? |
| Exception verification bị ignore | Có fail closed không? |
| So MAC bằng string equality | Có constant-time compare không? |
| Secret hardcoded/logged | Secret manager, rotation, redaction |
| Dùng header deliveryId làm dedup | Header có được signed/bound không? |
| ACK trước persist | Có thể mất event nếu crash? |
| SELECT rồi INSERT event chưa có unique constraint | Race concurrent deliveries |
| Gọi HTTP client với URL từ subscription database | Kiểm URL, redirect, egress |
| Chỉ validate URL tại controller | Delivery-time DNS/connect validation? |
| HTTP client disable TLS verification | Có nguy cơ MITM? |
| Queue job thiếu tenant context | Có cross-tenant mix-up? |
| Outbound webhook lấy entity đầy đủ | Có dữ liệu không cần phát? |
| OAuth callback thiếu state/PKCE | Có đúng flow và SDK? |

**Dấu hiệu không đồng nghĩa confirmed finding**: cần xem lớp bảo vệ trung gian, provider SDK, config runtime và tests.

### 20.2. Semgrep rule kiểm kê HTTP client call site

Một rule minh họa **review-only**, không khẳng định mọi outbound request là SSRF:

~~~yaml
rules:
  - id: java-webhook-outbound-http-review
    languages: [java]
    severity: INFO
    message: >
      Review callback URL origin, tenant ownership,
      redirect policy, connect-time IP validation and egress.
    pattern-either:
      - pattern: $T.postForEntity($URL, $BODY, $TYPE)
      - pattern: $CLIENT.send($REQUEST, $HANDLER)
~~~

**Giới hạn:** rule chỉ thấy vài cú pháp Java, có thể báo cả request cố định đáng tin và bỏ sót reactive API, worker wrapper, HTTP client khác hoặc dữ liệu lưu trong DB. Cần chạy **semgrep --validate** và **semgrep --test** với test case dương/âm trước khi đưa làm gate. Nếu dùng Semgrep taint mode, phải model nguồn dữ liệu (URL đăng ký), propagator và sink đúng; không xem việc đã parse URL là sanitizer tự động.

### 20.3. CodeQL và SSRF

CodeQL hỗ trợ data-flow/taint analysis và các truy vấn SSRF tùy language/query suite. Khi có finding **user-controlled URL → HTTP client**, cần xem:

1. URL đến từ request, queue, database, tenant config hay constant?
2. Source có bị ràng buộc theo identity/tenant đã xác minh không?
3. Validation kiểm syntax hay **destination network at connect time**?
4. Redirect có thể đưa request sang host khác không?
5. DNS/IP được check ở đúng connection path không?
6. HTTPS certificate verification có bật không?
7. Egress proxy/firewall có chặn và audit không?
8. Callback là hành vi được phép hay trái contract?

**Một data-flow path chỉ là giả thuyết kiểm thử**, không tự chứng minh kết nối trái quyền đã diễn ra. Ngược lại, ZAP không thấy callback không bác bỏ SAST finding nếu worker chưa chạy hoặc OAST listener offline.

### 20.4. SAST khó phát hiện replay/idempotency như thế nào?

Code có hàm **verifySignature()** vẫn có thể xử lý event hai lần. SAST không tự biết:

- Provider có gửi trùng hay không.
- Event ID nằm trong dữ liệu ký hay header chưa ký.
- Transaction/inbox có unique key.
- Worker có gọi downstream với idempotency key.
- Queue retry có làm lùi state hay không.

Các lỗi đó cần **integration tests, concurrency tests và state assertions** bên cạnh code review.

## 21. Kiểm thử API bằng ZAP, client và HTTP stub

### 21.1. Với inbound webhook

Một workflow ít request nhưng có giá trị:

1. Tạo event thử nghiệm và ký đúng provider contract.
2. Gửi baseline hợp lệ tới receiver qua ZAP hoặc integration test.
3. Gửi cùng body không chữ ký; assert không side effect.
4. Sửa một byte, giữ signature; assert verify thất bại.
5. Gửi cùng event hai lần; assert chỉ một logical state transition.
6. Gửi event tenant B qua integration A; assert B không bị cập nhật.
7. Simulate retry/concurrency trên sandbox.
8. So HTTP status với DB state, queue, outbound callback và sanitized logs.

**ZAP manual replay hữu ích để xem HTTP, nhưng không tự biết state/tenant kỳ vọng.** Những assertions cần có test suite và fixture.

### 21.2. Với outbound webhook

1. Tạo subscription A và verify ownership với sink A.
2. Gửi event A giả và kiểm sink A nhận đúng nội dung tối thiểu.
3. Kiểm sink B không nhận dữ liệu A.
4. Thử destination bị chặn (tên giả trong lab), assert egress deny.
5. Thử 503 rồi 200 trên sink A để kiểm backoff/retry.
6. Thử redirect tới sink không thuộc allowlist sandbox, assert không follow.
7. Thu hồi subscription, kiểm các attempts pending theo policy.
8. Kiểm key rotation, TLS verification và request headers không lộ secret.

**Không gửi request đến một đích Internet bất kỳ để thử SSRF.** Một HTTP stub thuộc mạng test là đủ cho validation và egress assertions.

### 21.3. Với OAST

1. Xác định endpoint/input được phép test và expected dereference behavior.
2. Tạo marker ngẫu nhiên, không chứa secret.
3. Ghi request và job ID ban đầu.
4. Quan sát DNS/HTTP collector và egress logs.
5. Poll chờ theo thời gian job được phê duyệt.
6. Correlate marker, timestamp và source service.
7. Đối chiếu với policy; ghi rõ **DNS-only**, **HTTP callback** hoặc **blocked**.
8. Chỉ báo confirmed khi hành vi thực tế trái policy có evidence.
9. Giữ đầy đủ trạng thái incomplete/coverage nếu điều kiện test chưa đủ.

## 22. Tình huống tổng hợp: SaaS A/B và webhook order.shipped

### 22.1. Fixture

| Thành phần | A | B |
|---|---|---|
| Tenant | tenant-A | tenant-B |
| User | admin-A | admin-B |
| Order | order-A-101 | order-B-201 |
| Subscription | sub-A | sub-B |
| Sink | sink-a.lab.test | sink-b.lab.test |
| Marker | A_ONLY_TEST | B_ONLY_TEST |
| Secret | secret-A-test | secret-B-test |

Các giá trị là **dữ liệu giả**, không dùng credential production.

### 22.2. Test luồng hợp lệ

- admin-A tạo sub-A và xác minh sink A đã được phê duyệt.
- Publisher tạo event **order.shipped** từ order-A-101.
- Worker gửi đúng một logical event (có thể nhiều delivery attempts khi retry) tới sink A.
- Sink A xác thực HMAC và ghi marker A_ONLY_TEST.
- Sink B nhận **0** message thuộc A.
- Event store/queue/outbox giữ trạng thái đúng và có thể recovery.

### 22.3. Test phân quyền chéo

admin-A cố sửa sub-B hoặc chọn event order-B-201. Server phải từ chối và **không enqueue callback**. Nếu HTTP API trả 403 nhưng sink A vẫn nhận B_ONLY_TEST sau đó, **test vẫn FAIL** vì đã có side effect bất đồng bộ.

### 22.4. Test URL policy

admin-A nhập blocked.lab.test (đích giả của lab). Registration hoặc delivery phải bị từ chối, và **không có connect tới denied sink**. Network gateway ghi block decision và worker không retry vô hạn.

### 22.5. Test retry

Sink A trả 503 lần đầu, 200 lần hai. Có thể có hai attempts nhưng chỉ một event identity, một state transition và không có duplicate downstream side effect. **Không báo replay vulnerability chỉ vì có hai HTTP POST attempts**.

## 23. CI/CD: đưa hai chiều webhook và OAST vào pipeline

~~~mermaid
flowchart TD
    A["PR: thay webhook/worker/url policy"] --> B["Build + unit tests"]
    B --> C["SAST Semgrep + CodeQL"]
    C --> D["HMAC raw-body / invalid signature tests"]
    D --> E["Replay, idempotency, concurrency tests"]
    E --> F["Provision tenants A/B + sinks"]
    F --> G["Outbound URL/DNS/redirect/egress tests"]
    G --> H["Queue, retry, ordering, revocation tests"]
    H --> I["DAST ZAP/OAST theo quyền"]
    I --> J{"Health + assertions + evidence đạt?"}
    J -- "Không" --> K["FAIL / INCOMPLETE / REVIEW"]
    J -- "Có" --> L["Release quality gate + artifacts"]
~~~

### 23.1. Tần suất đề xuất

| Giai đoạn | Loại kiểm | Lý do |
|---|---|---|
| Pull request | Unit HMAC, schema, negative cases, Semgrep/CodeQL | Nhanh, ít side effect |
| Integration pipeline | Durable inbox, concurrency, auth/tenant A/B | Chặn logic regression |
| Nightly staging | Worker, retry, callback sinks, egress/redirect | Cần môi trường chạy đầy đủ |
| Pre-release | DAST/OAST có scope và giám sát | Xác minh behavior runtime |
| Sau đổi thư viện HTTP/queue | DNS/connect, TLS, redirect, retries | Có thể đổi semantics |
| Sau incident | Fixture tái hiện an toàn + regression | Xác nhận đúng nguyên nhân |

### 23.2. Quality gate không chỉ dựa trên số alert

| Trạng thái | Tiêu chí | Hành động |
|---|---|---|
| **PASS** | Test trong scope chạy đầy đủ, assertions đạt | Lưu artifact |
| **FAIL** | HMAC bypass, cross-tenant leak, double side effect, SSRF policy violation đã xác nhận | Chặn phát hành |
| **REVIEW** | SAST/OAST evidence đáng ngờ nhưng chưa đủ | Owner + triage |
| **INCOMPLETE** | Worker không chạy, sink offline, OAST lỗi, timeout/auth sai | Không coi PASS |
| **COVERAGE_GAP** | Thiếu provider, role, event type, redirect/DNS/callback path | Bổ sung test |
| **BLOCKED_BY_POLICY** | Một đích không được cấp quyền kiểm | Ghi ngoại lệ, không mở scope |
| **ACCEPTED_RISK** | Rủi ro có phê duyệt và thời hạn | Theo dõi |

### 23.3. Coverage theo chiều

~~~text
Inbound:
  provider × account × signature state × raw-body case
  × replay × event type × tenant × business side effect

Outbound:
  tenant × subscription × destination URL class × DNS/IP
  × redirect × TLS × event data × retry × revocation

OAST:
  input surface × worker state × collector health
  × DNS/HTTP evidence × correlation × egress result
~~~

Một pipeline gửi hàng trăm retries vào một endpoint **không đồng nghĩa** đã kiểm mọi route, role, event, tenant hay policy.

### 23.4. Artifact cần lưu

- Commit/build, môi trường, service ownership, provider contract version.
- Scope inbound/outbound và allowlist/egress policy.
- Event ID/marker thử nghiệm đã được xác thực, không chứa secret.
- Chữ ký hợp lệ/sai, validation/tenant assertion và idempotency results.
- Queue/inbox state, delivery attempt, retry count, ACK reason.
- DNS/HTTP connect logs và OAST callback correlation.
- ZAP/OAST add-on, Semgrep/CodeQL rule/query versions.
- False positive, confirmed, coverage gaps, accepted exceptions.
- Báo cáo đã che Authorization, Cookie, signature secret, PII.

## 24. Báo cáo finding về callback có trách nhiệm

~~~text
Finding ID: API-WEBHOOK-TEST-001
Environment: isolated staging
Build: commit-placeholder

Scope:
  source API: saas.staging.example.test
  test tenant: tenant-A
  allowed sink: sink-a.lab.test
  blocked sink: blocked.lab.test

Trigger:
  requestId: req-test-001
  eventId: evt-test-001
  marker: random-test-marker

Expected:
  invalid destinations blocked
  only tenant A events delivered to sink A
  one logical business action per authenticated event

Observed:
  [actual, sanitized evidence only]

Evidence:
  registration response, queue state, job log
  DNS/IP/connect decision, sink callback log
  timestamp + correlation mapping

Assessment:
  confirmed / expected / false positive /
  needs investigation / incomplete / coverage gap

Remediation:
  verified subscription owner and tenant
  raw-body HMAC + replay/idempotency
  connect-time IP validation + egress controls
  redirect and TLS policy

Regression:
  test IDs, release gate, owner and deadline
~~~

**Không điền “Confirmed SSRF” chỉ vì URL được lưu hoặc một DNS query xuất hiện**. Phải chứng minh hành vi phát request **trái chính sách**, nguồn/case tương ứng và giới hạn tác động trong môi trường được phép.

## 25. Những ngộ nhận phổ biến

| Ngộ nhận | Cách hiểu đúng |
|---|---|
| “HTTPS đủ xác thực webhook.” | TLS bảo vệ kênh, receiver vẫn cần xác minh sender/message |
| “HMAC chống mọi replay.” | Cần signed freshness/identity theo contract và idempotency |
| “Delivery ID luôn được ký.” | Phải xem contract, có header không được ký |
| “JSON parse rồi ký lại như cũ.” | MAC phụ thuộc raw bytes được ký |
| “200 nghĩa đã xử lý bền vững.” | Có thể chỉ ACK, cần kiểm durable persist |
| “Hai callback đồng nghĩa lỗi duplicate.” | Retry có thể hợp lệ, cần kiểm side effect |
| “Callback URL chỉ là dữ liệu.” | Worker mở kết nối; có SSRF risk |
| “Validate URL lúc đăng ký là đủ.” | DNS/redirect/destination có thể đổi ở delivery |
| “Giảm concurrency tự ngăn SSRF.” | Một request trái scope đã là lỗi |
| “DNS callback chứng minh exfiltration.” | Chỉ là mức DNS, cần evidence khác |
| “Không thấy callback nghĩa không có SSRF.” | Có thể collector/worker/network chưa hoạt động |
| “ZAP History thấy mọi outbound.” | Worker outbound thường không đi qua browser proxy |
| “Cho phép sink A nghĩa có thể gửi data B.” | Tenant/data authorization độc lập URL allowlist |
| “UUID không đoán được nên không cần authz.” | Resource ownership vẫn phải xác minh |
| “ZAP 0 alert nghĩa HMAC/idempotency đúng.” | Những logic này cần explicit assertions |
| “SAST SSRF finding là proof đã khai thác.” | Code path phải được đối chiếu runtime |

## 26. Bài tập tình huống và hướng giải

### Bài A — HMAC hợp lệ nhưng event lặp

**Tình huống:** cùng event thanh toán hợp lệ được gửi hai lần; ledger giả tăng hai lần.

**Đáp án:** HMAC không ngăn duplicate. Cần durable inbox, idempotent state machine và downstream side-effect dedup.

### Bài B — Body bị sửa một byte

**Tình huống:** test giữ signature cũ nhưng thay một byte JSON.

**Đáp án:** Receiver phải từ chối, không enqueue hay cập nhật nghiệp vụ. Nếu parse JSON rồi serialize để verify, sửa thành raw body verification.

### Bài C — Header event ID chưa được ký

**Tình huống:** app chỉ dedup theo X-Delivery-ID do caller có thể thay, trong khi HMAC ký body.

**Đáp án:** Chưa đủ replay defense. Gắn idempotency với event identity đã xác thực và business state; xem provider contract.

### Bài D — URL callback hợp lệ về cú pháp nhưng ngoài scope

**Tình huống:** tenant A nhập một URL không có trong allowlist staging.

**Đáp án:** Registration/delivery phải reject hoặc giữ PENDING, egress chặn. Không chủ động gửi request tới đích ngoài quyền.

### Bài E — DNS thay đổi trước callback

**Tình huống:** đăng ký đã validate IP, nhưng khi worker chạy HTTP client tự resolve lại.

**Đáp án:** Có TOCTOU gap. Phải validate địa chỉ thực kết nối tại connect time qua connector/egress và giữ TLS hostname verification.

### Bài F — Chỉ thấy DNS OAST

**Tình huống:** collector ghi DNS query với marker, không có HTTP request.

**Đáp án:** Chỉ chứng minh một nỗ lực resolve; không chứng minh HTTP thành công hoặc có dữ liệu nhạy cảm bị gửi.

### Bài G — OAST không hoạt động

**Tình huống:** ZAP kết thúc mà không có callback, collector offline.

**Đáp án:** INCOMPLETE; không tuyên bố endpoint an toàn.

### Bài H — Bị lỗi tenant ở job queue

**Tình huống:** HTTP API chặn admin A đọc subscription B, nhưng worker gửi event B tới sink A.

**Đáp án:** Cross-tenant data exposure trong async event routing; cần verified tenant context trên mọi bước và regression.

### Bài I — 503 rồi 200

**Tình huống:** sink trả 503, worker retry rồi được 200; có hai delivery attempts.

**Đáp án:** Có thể đúng hợp đồng, nếu không có duplicate business side effect hoặc rò dữ liệu.

### Bài J — Receiver trả 2xx trước persist

**Tình huống:** nhận webhook rồi trả 200, process crash trước enqueue.

**Đáp án:** Có nguy cơ mất event vì provider không retry. Persist bền vững trước successful ACK.

### Bài K — Callback OAuth với state sai

**Tình huống:** browser nhận redirect với state không khớp phiên.

**Đáp án:** Từ chối; không gắn account hoặc tạo session. Kiểm state/PKCE/redirect URI theo OAuth/OIDC, không dùng HMAC webhook.

### Bài L — Redirect tới URL chưa phê duyệt

**Tình huống:** sink trả 302 tới host khác.

**Đáp án:** Không follow, hoặc áp đầy đủ URL/IP/egress policy từng hop theo hợp đồng đã duyệt.

### Bài M — OAST callback là chức năng hợp lệ

**Tình huống:** sản phẩm có chức năng tải preview URL đã phê duyệt, collector nhận một HTTP GET từ worker.

**Đáp án:** Nếu mọi quyền/đích/nội dung đều hợp lệ, đó là expected behavior; không gọi SSRF chỉ vì có callback.

### Bài N — SAST cảnh báo HTTP client

**Tình huống:** CodeQL báo user-controlled URL đi tới HTTP client nhưng egress proxy thực tế chặn mọi đích trái policy.

**Đáp án:** Kiểm source/sink/guard, egress logs và những đường bypass; có thể là rủi ro được chặn bởi defense in depth, không tự gọi code an toàn vĩnh viễn. Thêm test hồi quy.

## 27. Câu hỏi tự đánh giá

**Câu 1.** Inbound và outbound webhook khác nhau ở ranh giới nào?

**Đáp án:** Inbound xác minh publisher và event trước side effect; outbound kiểm subscriber destination, URL/IP, TLS, egress và dữ liệu phát.

**Câu 2.** Vì sao verify chữ ký trên raw body?

**Đáp án:** MAC được tính trên dãy byte cụ thể, JSON re-serialization có thể tạo dãy byte khác.

**Câu 3.** HMAC trên raw payload có đủ chống replay?

**Đáp án:** Không. Cần idempotency và các freshness/identity controls được xác thực theo provider contract.

**Câu 4.** Vì sao cần durable inbox trước ACK?

**Đáp án:** Để tránh mất event nếu crash sau trả 2xx nhưng trước khi lưu.

**Câu 5.** Một retry tạo hai HTTP POST có luôn là lỗi?

**Đáp án:** Không. Kiểm logical event và side effect có idempotent hay không.

**Câu 6.** Vì sao kiểm DNS lúc đăng ký chưa đủ?

**Đáp án:** Đích có thể đổi trước khi worker kết nối; cần kiểm IP tại connect time.

**Câu 7.** Có cần chặn redirect cho callback?

**Đáp án:** Nên tắt theo policy đơn giản; nếu bắt buộc follow, validate đầy đủ từng hop.

**Câu 8.** DNS callback OAST chứng minh gì?

**Đáp án:** Nỗ lực phân giải tên, không tự chứng minh HTTP hoặc exfiltration.

**Câu 9.** Vì sao OAST collector offline không được tính PASS?

**Đáp án:** Điều kiện quan sát chưa có, nên không thể chứng minh absence.

**Câu 10.** OAuth redirect callback có phải webhook không?

**Đáp án:** Không. OAuth dùng state/PKCE/redirect URI và token validation theo protocol.

**Câu 11.** ZAP có tự thấy hết worker outbound không?

**Đáp án:** Không; cần app log, egress và sink logs.

**Câu 12.** SAST và DAST bổ sung thế nào cho callback SSRF?

**Đáp án:** SAST tìm đường URL tới HTTP sink và guards; DAST/integration test trong sandbox xác minh connect/deny behavior và side effects.

## 28. Checklist trước khi kết luận an toàn

- [ ] Đã phân biệt inbound, outbound, OAuth callback và OAST.
- [ ] Đã có quyền kiểm thử, host/path/method, tenant, sink và thời gian cụ thể.
- [ ] Toàn bộ event, account, secret và dữ liệu đều là fixture giả.
- [ ] Collector nằm trong phạm vi tổ chức kiểm soát hoặc được phê duyệt.
- [ ] Egress chặn mọi đích ngoài scope.
- [ ] Receiver xác minh publisher bằng signature theo hợp đồng.
- [ ] HMAC dùng raw body, đúng thuật toán, header, secret và key rotation.
- [ ] Không log signature secret, Cookie, Authorization hoặc dữ liệu nhạy cảm.
- [ ] Không tin User-Agent/IP/header tùy ý như bằng chứng duy nhất.
- [ ] Chữ ký sai/thiếu/body sửa bị từ chối trước enqueue/side effect.
- [ ] Event type, tenant ownership, resource và schema được validate.
- [ ] Timestamp/nonce/event ID được xác thực nếu contract hỗ trợ.
- [ ] Replay/duplicate không gây double business side effect.
- [ ] Có durable inbox, atomic uniqueness, idempotent worker, recovery.
- [ ] ACK không đi trước durability; retry/backoff hữu hạn.
- [ ] Out-of-order events không làm lùi state.
- [ ] Subscription CRUD kiểm membership và role đúng tenant.
- [ ] Callback URL được parse theo scheme/hostname/port/format.
- [ ] URL không được phép không tạo outbound connection.
- [ ] Destination IP được validate tại connect time, gồm DNS changes.
- [ ] Redirect tắt hoặc được kiểm từng hop.
- [ ] TLS certificate/hostname verification không bị tắt.
- [ ] Payload outbound tối thiểu, không lẫn dữ liệu tenant khác.
- [ ] Sink có test 2xx/503/timeout/redirect với giới hạn an toàn.
- [ ] Subscription update/revocation và pending retries được kiểm.
- [ ] OAST marker không chứa secret và có correlation request/job.
- [ ] Đã phân biệt DNS lookup, HTTP callback và side effect.
- [ ] ZAP OAST listener/add-on/polling hoạt động nếu dùng OAST.
- [ ] Không có callback do egress block được ghi INCOMPLETE/blocked đúng.
- [ ] Semgrep/CodeQL alerts được review theo source, sink, guard và runtime.
- [ ] Có test A/B tenant, replay/idempotency và egress regression trong CI/CD.
- [ ] PASS/FAIL/INCOMPLETE/COVERAGE_GAP được phân biệt.
- [ ] Report che secret/PII, có owner và hạn cho mọi ngoại lệ.
- [ ] Không dùng dữ liệu thật hoặc mạng không cấp quyền để thử SSRF/OAST.

## Tài liệu tham khảo

- [OWASP — Webhook Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Webhook_Security_Cheat_Sheet.html) — HMAC, replay, durable processing, sender-side SSRF.
- [OWASP — Server Side Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html) — URL validation, DNS rebinding, connect-time IP policy, egress.
- [OWASP API Security Top 10](https://owasp.org/API-Security/) — phân quyền API, SSRF và các rủi ro liên quan.
- [GitHub Docs — Validating Webhook Deliveries](https://docs.github.com/en/webhooks/using-webhooks/validating-webhook-deliveries) — raw body HMAC-SHA256 và X-Hub-Signature-256.
- [GitHub Docs — Best Practices for Using Webhooks](https://docs.github.com/en/webhooks/using-webhooks/best-practices-for-using-webhooks) — event handling và subscription management.
- [OWASP ZAP — OAST Support](https://www.zaproxy.org/docs/desktop/addons/oast-support/) — nền tảng OAST cho ZAP.
- [OWASP ZAP — Callbacks](https://www.zaproxy.org/docs/desktop/addons/oast-support/services/callbacks/) — callback service.
- [OWASP ZAP — OAST Tab](https://www.zaproxy.org/docs/desktop/addons/oast-support/tab/) — thông điệp ngoài băng, timestamp, handler.
- [OWASP ZAP — Automation Framework](https://www.zaproxy.org/docs/desktop/addons/automation-framework/) — scope và automation.
- [OAuth 2.0 Security Best Current Practice (RFC 9700)](https://www.rfc-editor.org/rfc/rfc9700.html) — PKCE, redirect URI và OAuth flow security.
- [Semgrep Documentation](https://semgrep.dev/docs/) và [CodeQL Documentation](https://codeql.github.com/docs/) — tìm luồng dữ liệu và kiểm tra mã.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — phương pháp, phạm vi và báo cáo kết quả.

**Ghi nhớ:** **inbound webhook** đòi chữ ký đúng raw bytes, event/tenant authorization và chống xử lý lặp; **outbound webhook** đòi subscription ownership, payload minimization, URL validation và **IP destination checks tại connect time**, kèm TLS/redirect/egress controls. **OAST** giúp phát hiện hoạt động ngoài băng bằng marker và logs, nhưng callback DNS/HTTP là bằng chứng có giới hạn, không tự chứng minh đọc được dữ liệu nhạy cảm. Hãy phối hợp **Semgrep/CodeQL** tìm điểm nghi vấn với **ZAP, HTTP stub, egress logs và integration tests**, rồi giữ rõ false positive, false negative, coverage gap và quality gates CI/CD.
