# Trace context: theo dõi luồng xác thực mà không làm lộ bí mật

Một lần đăng nhập có thể đi qua API gateway, dịch vụ xác thực, database, secret manager, thư viện Argon2id, MFA và dịch vụ tạo session. Khi người dùng báo đăng nhập lúc được lúc không, đội vận hành cần biết **request đã đi qua đâu, bước nào chậm hoặc lỗi, và các thành phần có cùng xử lý một yêu cầu hay không**. Trace context giúp liên kết các span trong một trace phân tán để trả lời những câu hỏi đó.

Tuy nhiên, luồng password hashing xử lý dữ liệu nhạy cảm: **mật khẩu ứng viên, password verifier, salt, pepper, reset token, session token và thông tin tài khoản**. Nếu đưa chúng vào trace attributes, baggage, header được thu thập, exception hoặc log liên kết, một hệ thống quan sát có thể trở thành bản sao của kho credential.

Trong module **Security Cryptography Password Hashing**, mục tiêu là lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến, phân biệt password hashing với mã hóa, so sánh Argon2id, bcrypt, scrypt, PBKDF2, điều chỉnh chi phí và bảo vệ luồng đăng nhập. Bài **“Trace context”** thuộc chương **Log và telemetry**: thiết kế ngữ cảnh truy vết để quan sát đường đi của xác thực, đồng thời giữ bí mật và giới hạn thông tin được truyền qua các hệ thống.

Nguyên tắc trung tâm: **trace context là metadata để liên kết hoạt động phân tán, không phải nơi truyền credential hoặc quyết định quyền truy cập**. Chỉ truyền các trường trace chuẩn và metadata đã được cho phép; không gắn password, token, pepper, verifier hoặc dữ liệu cá nhân vào context.

## 1. Trace context giải quyết vấn đề gì?

Một trace mô tả hành trình của một thao tác qua nhiều thành phần. Mỗi đơn vị công việc trong trace là một **span**, có thể có span cha/con hoặc liên kết với span khác.

```mermaid
flowchart TD
    A[HTTP POST login] --> B[API gateway]
    B --> C[Auth service]
    C --> D[Lookup credential row]
    C --> E[Password KDF verify]
    C --> F[MFA challenge]
    F --> G[Issue session]
    E --> H[Response]
    G --> H
    B -. trace context .-> C
    C -. trace context .-> D
    C -. trace context .-> E
    C -. trace context .-> F
    F -. trace context .-> G
```

Nếu không có trace context, mỗi service có thể ghi log riêng và đội vận hành phải ghép bằng timestamp, request ID hoặc phỏng đoán. Với trace context, các span có thể cùng mang **trace ID** để công cụ tracing hiển thị một hành trình thống nhất.

Trace có thể giúp trả lời:

- API gateway nhận request lúc nào và chuyển đến auth service ra sao?
- Database lookup mất bao lâu?
- Password KDF verify chiếm bao nhiêu thời gian?
- Request bị chậm ở Argon2id, queue, database, secret manager hay MFA?
- Một lỗi AUTH_UNAVAILABLE xuất hiện ở service nào?
- Rehash-on-login có làm tăng latency hay memory pressure không?
- Một job bất đồng bộ được phát sinh từ thao tác xác thực nào?

Trace **không tự trả lời** người dùng có quyền truy cập tài khoản hay không, password đúng hay sai, và **không phải nhật ký kiểm toán đầy đủ**. Quyết định xác thực vẫn thuộc logic của dịch vụ.

## 2. Phân biệt trace context, request ID và credential context

Ba khái niệm này thường bị trộn lẫn:

| Khái niệm | Mục đích | Ví dụ | Có chứa bí mật không? |
| --- | --- | --- | --- |
| **Trace context** | Liên kết span xuyên nhiều service | trace ID, parent span ID, trace flags | Không nên; chỉ là metadata truy vết |
| **Request/correlation ID** | Nhận diện một request hoặc sự kiện trong log | ID ngẫu nhiên do gateway tạo | Không; không dùng làm token truy cập |
| **Credential/authentication context** | Trạng thái nghiệp vụ của bước xác thực | account, MFA state, password candidate, session | Có thể nhạy cảm; không đưa vào trace context |

Một request ID thường hữu ích để tìm log, nhưng không nhất thiết thể hiện quan hệ cha/con giữa các service. Một trace có thể có nhiều span, retry hoặc nhánh song song. Ngược lại, một job bất đồng bộ có thể có trace link hoặc context được truyền từ message đã nhận.

**Không dùng trace ID làm session ID, reset token, password reset code hoặc bằng chứng người dùng đã xác thực.** Trace ID không được thiết kế làm bí mật xác thực; client có thể tự gửi hoặc sửa header truy vết.

## 3. W3C Trace Context: traceparent, tracestate và baggage

Chuẩn W3C Trace Context định nghĩa các header phổ biến để truyền ngữ cảnh truy vết qua HTTP.

### traceparent

Với version 00, một header có dạng:

```text
00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

Các thành phần:

| Thành phần | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Version | 00 | Phiên bản định dạng |
| Trace ID | 4bf92f3577b34da6a3ce929d0e0e4736 | 16 byte biểu diễn bằng 32 ký tự hex, dùng chung trong trace |
| Parent ID | 00f067aa0ba902b7 | 8 byte biểu diễn bằng 16 ký tự hex, định danh span cha |
| Trace flags | 01 | Các cờ truy vết; bit sampled thường được biểu diễn trong byte này |

Với version 00, định dạng thường dài **55 ký tự**. Trace ID và parent ID toàn số 0 là giá trị không hợp lệ theo quy tắc của phiên bản này. Các version khác có thể có quy tắc mở rộng riêng; không nên tự parse một header tương lai bằng cách giả định mọi version đều giống 00.

**Trace ID không phải hash mật khẩu, không phải nonce của password KDF và không phải secret.** Nó chỉ giúp hệ thống quan sát nhóm các span thuộc cùng một trace.

### tracestate

tracestate cho phép vendor hoặc hệ thống tracing truyền state riêng theo quy tắc chuẩn. Không nên dùng nó để chứa:

- email, username hoặc account ID;
- mật khẩu, password verifier hoặc salt;
- pepper, API key, reset token, session cookie;
- kết quả MFA chi tiết hoặc dữ liệu cá nhân;
- chuỗi SQL, request body hoặc thông tin nội bộ không cần thiết.

Một giá trị tracestate có thể được chuyển qua nhiều service và nhiều nền tảng quan sát. Coi nó là **metadata có thể được lưu, sao chép và chia sẻ**.

### Baggage

W3C Baggage là cơ chế truyền các cặp key-value bổ sung cùng trace context, ví dụ một nhóm triển khai hoặc phân loại dịch vụ đã được cho phép. Baggage **không tự động là nơi an toàn để truyền dữ liệu nghiệp vụ**.

Trong luồng xác thực, lựa chọn mặc định nên là **không truyền baggage** hoặc chỉ dùng một allowlist nhỏ, có giới hạn kích thước và giá trị. Không đặt user.email, account.id, password, token, pepper, auth.header hoặc thông tin MFA vào baggage. Một service downstream có thể tự động ghi baggage vào span hoặc log, khiến dữ liệu đi xa hơn dự kiến.

## 4. Trace context không phải ranh giới tin cậy

Header traceparent và tracestate từ request bên ngoài có thể do client tự tạo. Một kẻ tấn công có thể gửi:

- trace ID tự chọn để gây nhiễu việc điều tra;
- trace flags yêu cầu sampled nhằm tăng lượng telemetry được ghi;
- tracestate dài hoặc sai format để thử parser;
- baggage chứa PII, token hoặc chuỗi rất dài;
- các header lặp, không hợp lệ hoặc không nhất quán.

**Không dùng trace context để xác minh danh tính, phân quyền, chống CSRF hoặc chứng minh request đến từ một service đáng tin.** Xác thực service phải dùng TLS/mTLS, workload identity, credential và policy tương ứng.

### Chính sách tại ingress

Một API public có thể chọn một trong hai cách tùy mô hình tracing:

1. **Tiếp tục trace context hợp lệ từ client** để giữ khả năng theo dõi xuyên hệ thống, nhưng không tin trace flags/baggage từ client một cách mù quáng; áp dụng sampling và allowlist cục bộ.
2. **Tạo trace mới tại ranh giới tin cậy** nếu cần cô lập trace nội bộ khỏi context bên ngoài, hoặc nếu client không thuộc hệ sinh thái tracing được tin cậy.

Đây là quyết định vận hành; không có một cách bắt buộc cho mọi sản phẩm. Dù chọn cách nào, **trace context không được cấp thêm quyền hoặc làm thay đổi kết quả xác thực**.

### Kiểm soát đầu vào

- Giới hạn số lượng và tổng kích thước header.
- Dùng thư viện propagation chuẩn thay vì tự tách chuỗi bằng dấu gạch ngang.
- Bỏ qua hoặc tạo context mới khi header sai định dạng theo policy.
- Không tự động copy toàn bộ baggage từ client vào downstream.
- Chọn sampler ở phía dịch vụ/collector; không cho một client ép mọi request thành sampled.
- Giới hạn tốc độ và số span/trace để giảm nguy cơ telemetry flooding.

## 5. Mô hình span cho một luồng password hashing

Một trace có thể được chia thành các span ngắn, tên rõ và không chứa thông tin tài khoản:

| Span name | Phạm vi | Thuộc tính an toàn có thể cân nhắc |
| --- | --- | --- |
| http.server /login | Nhận và xử lý request | HTTP method, route template, status code |
| auth.credential.lookup | Đọc credential row | Kết quả tổng quát, thời gian DB |
| auth.password.verify | Chạy password KDF | Scheme bucket, kết quả tổng quát, thời gian |
| auth.password.rehash | Tạo verifier mới sau verify đúng | Rehash attempted/succeeded, policy version |
| auth.mfa.challenge | Khởi tạo/xác minh bước MFA | Loại bước tổng quát, kết quả enum |
| auth.session.issue | Tạo session sau khi đủ yếu tố | Thành công/thất bại, thời gian |
| http.server response | Trả kết quả | HTTP status code, route template |

Không nên tạo span name theo email, username, account ID hoặc giá trị password. Tên span phải **ổn định, có cardinality thấp**; nếu mỗi người dùng tạo một tên span khác nhau, trace backend có thể tăng kích thước và chi phí lưu trữ nhanh chóng.

### Thuộc tính nên tránh

| Không ghi vào span/log/baggage | Lý do |
| --- | --- |
| password, password_candidate, new_password | Mật khẩu bản rõ |
| password_hash, verifier, digest | Dữ liệu xác thực nhạy cảm, có thể bị dò đoán offline |
| salt | Không nhất thiết là bí mật nhưng không cần đưa vào telemetry; tránh lộ verifier metadata quá mức |
| pepper, pepper_key, secret_manager_value | Khóa bí mật |
| Authorization, Cookie, Set-Cookie | Bearer token/session có thể dùng để chiếm phiên |
| reset_token, mfa_secret, otp | Bí mật xác thực và khôi phục |
| email, phone, username, account_id | PII hoặc định danh có cardinality cao |
| Request body đăng nhập | Có thể chứa toàn bộ mật khẩu và dữ liệu cá nhân |
| SQL parameter values | Có thể chứa credential, email hoặc token |
| Exception string chưa lọc | Thư viện/middleware có thể đưa input hoặc biến vào thông báo |

**Không dựa vào việc dashboard chỉ hiển thị một số field để coi dữ liệu khác an toàn.** Collector, exporter, storage hoặc crash reporting có thể giữ attributes chưa được dashboard chọn hiển thị.

## 6. Thuộc tính an toàn và cardinality thấp

Để chẩn đoán hệ thống password hashing, có thể ghi metadata tổng quát nếu nó thực sự giúp vận hành:

| Attribute ví dụ | Giá trị hợp lệ minh họa | Lưu ý |
| --- | --- | --- |
| auth.method | password | Enum cố định |
| password.hash.scheme | argon2id, bcrypt, scrypt, pbkdf2 | Không ghi encoded verifier |
| password.verify.result | match, mismatch, unavailable | Không ghi password candidate |
| password.rehash.attempted | true / false | Boolean |
| password.rehash.result | success, skipped, conflict, unavailable | Enum cố định |
| auth.mfa.required | true / false | Không ghi mã OTP hoặc seed |
| auth.mfa.result | success, failure, unavailable | Không ghi factor secret |
| auth.failure.class | credential_mismatch, rate_limited, dependency_unavailable | Nhóm lỗi tổng quát |
| kdf.policy.version | v2, v3 | Chỉ khi không làm lộ cấu hình nhạy cảm theo policy |

Work factor có thể hữu ích để điều tra một lần nâng tham số, nhưng cân nhắc **bucket hoặc policy version** thay vì ghi mọi tổ hợp tham số lên mọi span. Nếu tổ chức xem cost là thông tin cấu hình nội bộ, chỉ lưu trong telemetry được giới hạn quyền.

**Không dùng giá trị động có hàng triệu khả năng làm metric label**. Ví dụ account_id, trace_id, email và request ID không phù hợp làm label Prometheus; trace ID có thể xuất hiện ở span context nhưng không nên biến thành chiều metric có cardinality cao.

## 7. Kết hợp trace, log, metric và audit event

Trace context giúp liên kết các loại telemetry, nhưng mỗi loại có mục tiêu riêng:

| Loại dữ liệu | Dùng để | Ví dụ trong password hashing |
| --- | --- | --- |
| **Trace** | Theo dõi một request qua nhiều service | Thời gian DB lookup, KDF verify, MFA |
| **Log** | Ghi sự kiện hoặc lỗi có ngữ cảnh | password_verify_unavailable, rehash_cas_conflict |
| **Metric** | Đo xu hướng tổng hợp | KDF latency p95, active KDF, 429/503 |
| **Audit event** | Ghi hành động bảo mật có ý nghĩa | Mật khẩu đã được đổi, MFA factor đã được reset, session bị thu hồi |

**Trace không thay audit log.** Sampling có thể loại bỏ trace; span có thể bị mất do exporter lỗi hoặc retention ngắn. Các sự kiện bảo mật cần bảo đảm tính bền vững, quyền truy cập và retention theo policy riêng.

### Liên kết log với trace

Log có thể ghi:

- trace_id và span_id do OpenTelemetry context cung cấp;
- service name, environment và deployment version;
- mã lỗi tổng quát;
- route template hoặc operation name;
- duration và policy version nếu được phép.

Không cần ghi lại toàn bộ request headers, request body, credential row hoặc exception locals chỉ để có thêm context. Trace ID trong log **chỉ là khóa tương quan**, không phải bí mật hay quyền truy cập trace.

### Audit event nên có gì?

Ví dụ một sự kiện đổi mật khẩu có thể lưu **account reference nội bộ theo chính sách audit**, actor, thời điểm, kết quả, source service và event ID; không lưu password cũ/mới, verifier, pepper hoặc reset token. Audit storage có thể cần integrity protection và retention riêng; trace chỉ giúp điều tra luồng thực hiện.

## 8. Sampling: không để tracing trở thành công cụ gây quá tải

Sampling quyết định trace/span nào được giữ lại. Có thể có:

- **Head sampling**: quyết định sớm ở đầu trace.
- **Parent-based sampling**: cân nhắc quyết định sampling của span cha.
- **Tail sampling**: collector quyết định sau khi có thêm thông tin từ trace.
- **Error/latency-aware sampling**: ưu tiên giữ trace lỗi hoặc chậm nếu cấu hình hỗ trợ.

Trong auth service, không nhất thiết phải giữ mọi lần login thành công. Một policy có thể lấy mẫu tỷ lệ nhỏ của request bình thường và tăng ưu tiên trace lỗi/latency cao. Nhưng **không được dựa vào trace sampling để lưu sự kiện audit**.

### Remote sampled flag không phải chỉ thị bắt buộc

Client gửi traceparent với sampled bit không có nghĩa service phải thu thập toàn bộ span. Một nguồn bên ngoài có thể cố ép tăng lượng telemetry. Dùng sampler và quota ở ranh giới tin cậy, giới hạn ingest và không để một header bên ngoài làm tăng chi phí vô hạn.

Tail sampling cũng tiêu tốn bộ nhớ và cần giữ trace fragments trước khi quyết định. Nếu dùng, cần đặt giới hạn queue, memory, thời gian giữ và fallback khi collector quá tải.

## 9. Propagation qua HTTP

Với HTTP, service gửi request downstream thường dùng OpenTelemetry propagator để inject context vào header; service nhận dùng propagator để extract và tạo span con.

Luồng minh họa:

```mermaid
sequenceDiagram
    participant C as Client
    participant G as API Gateway
    participant A as Auth Service
    participant D as Credential DB
    participant K as KDF Library
    C->>G: POST login (TLS)
    Note over G: Tạo hoặc tiếp nhận trace theo ingress policy
    G->>A: HTTP + traceparent/tracestate đã kiểm soát
    A->>D: Lookup credential
    Note over A,D: Trace context được propagate; không truyền password vào trace
    A->>K: verify(candidate, stored_verifier)
    Note over A,K: Password chỉ đi vào API KDF, không vào attributes
    K-->>A: match / mismatch / error
    A-->>G: Kết quả xác thực tổng quát
    G-->>C: HTTP response
```

### Python: inject và extract trace context

Ví dụ sử dụng OpenTelemetry API. Tên module/package có thể cần cài đặt và cấu hình SDK/exporter theo ứng dụng.

```python
from opentelemetry import trace
from opentelemetry.propagate import inject, extract

tracer = trace.get_tracer("auth-service")


def call_profile_service(http_client, url):
    # Inject context của span hiện tại vào carrier HTTP.
    headers = {}
    inject(headers)

    # Chỉ gửi header truy vết và các header HTTP cần thiết.
    # Không thêm password, verifier, pepper hoặc token vào baggage.
    return http_client.get(url, headers=headers, timeout=2.0)


def handle_incoming_request(headers, request_metadata):
    # Extract W3C context qua propagator đã cấu hình.
    # headers cần là carrier đã được giới hạn/kiểm tra ở ingress.
    parent_context = extract(headers)

    with tracer.start_as_current_span(
        "auth.request",
        context=parent_context,
    ) as span:
        span.set_attribute("auth.method", "password")
        span.set_attribute("http.route", "/login")
        # Chỉ metadata không nhạy cảm; không ghi request body.
        return process_login(request_metadata)
```

Trong ví dụ, request_metadata phải là dữ liệu đã được lọc và không chứa mật khẩu bản rõ. **Không truyền toàn bộ request object vào span attributes hoặc baggage**. extract() chỉ khôi phục ngữ cảnh tracing; nó không xác minh caller hay làm request đáng tin hơn.

## 10. Propagation qua queue và background worker

Một số hệ thống tạo job sau login, ví dụ gửi thông báo bảo mật hoặc cập nhật metric tổng hợp. Trace context có thể được truyền qua message header để worker nối trace.

**Không đưa mật khẩu vào queue để rehash sau**. Password rehash phải diễn ra khi mật khẩu ứng viên còn trong luồng xác minh được bảo vệ, hoặc dùng quy trình reset để người dùng đặt bí mật mới. Queue chỉ nên mang metadata công việc cần thiết, không chứa plaintext password.

### Python: truyền context trong message headers

```python
from opentelemetry import trace
from opentelemetry.propagate import inject, extract

tracer = trace.get_tracer("auth-events")


def publish_security_notice(producer, event_id: str):
    headers = {}
    inject(headers)

    # Payload chỉ chứa ID sự kiện nội bộ; không chứa password,
    # session token, reset token hoặc password verifier.
    producer.send(
        topic="security-notices",
        value={"event_id": event_id},
        headers=list(headers.items()),
    )


def consume_security_notice(message):
    carrier = dict(message.headers or [])
    parent_context = extract(carrier)

    with tracer.start_as_current_span(
        "security_notice.process",
        context=parent_context,
    ) as span:
        span.set_attribute("messaging.operation", "process")
        # event_id được xử lý theo policy; không đưa PII/secret
        # vào span nếu không thực sự cần thiết.
        handle_notice(message.value)
```

### Những điểm cần kiểm tra

- Broker có giữ nguyên header hay đổi kiểu byte/string không?
- Header được giới hạn kích thước và validate trước khi extract không?
- Message có thể được phát lại hoặc do nguồn không tin cậy tạo không?
- Retry tạo span con mới hay dùng span link theo kiến trúc?
- Trace context có bị giữ lâu hơn retention của job không?
- Baggage có bị tự động copy sang log worker không?
- Job có vô tình chứa password hoặc token trong payload, DLQ hay retry store không?

Với batch xử lý nhiều message có nhiều trace cha, **span links** có thể phù hợp hơn ép tất cả vào một quan hệ cha/con giả tạo. Chọn cách biểu diễn theo ngữ nghĩa thực tế của công việc.

## 11. OpenTelemetry: đặt span quanh KDF mà không ghi input

Một span có thể đo thời gian chạy password KDF và ghi kết quả theo enum. Nó không cần biết mật khẩu là gì.

Ví dụ:

```python
from enum import Enum

from argon2 import PasswordHasher
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)
from opentelemetry import trace
from opentelemetry.trace import Status, StatusCode


class VerifyResult(str, Enum):
    MATCH = "match"
    MISMATCH = "mismatch"
    UNAVAILABLE = "unavailable"


tracer = trace.get_tracer("password-verification")
hasher = PasswordHasher(
    memory_cost=65536,  # KiB: ví dụ cần benchmark
    time_cost=3,
    parallelism=1,
)


def verify_with_trace(candidate: str, stored_verifier: str) -> VerifyResult:
    # Không đặt candidate hoặc stored_verifier vào span.
    with tracer.start_as_current_span("auth.password.verify") as span:
        span.set_attribute("auth.method", "password")
        span.set_attribute("password.hash.scheme", "argon2id")

        try:
            matched = hasher.verify(stored_verifier, candidate)
        except VerifyMismatchError:
            span.set_attribute("password.verify.result", "mismatch")
            return VerifyResult.MISMATCH
        except (InvalidHashError, VerificationError, ValueError, MemoryError):
            # Không record exception text/locals vì có thể chứa input.
            span.set_attribute("password.verify.result", "unavailable")
            span.set_attribute("error.type", "KDF_OR_FORMAT_FAILURE")
            span.set_status(Status(StatusCode.ERROR))
            return VerifyResult.UNAVAILABLE

        span.set_attribute(
            "password.verify.result",
            "match" if matched else "mismatch",
        )
        return VerifyResult.MATCH if matched else VerifyResult.MISMATCH
```

### Lưu ý về ví dụ

- stored_verifier phải được validate theo allowlist và giới hạn cost **trước khi gọi KDF**; ví dụ tập trung minh họa trace.
- Giá trị 64 MiB và 3 passes chỉ là cấu hình ví dụ, không phải khuyến nghị phổ quát.
- VerifyResult.MATCH chỉ là bước password; **chưa có nghĩa MFA đã xong hoặc session được cấp**.
- Không dùng record_exception(exc) một cách máy móc nếu exception có thể chứa nội dung input, SQL parameter hoặc secret. Có thể ghi **mã lỗi đã phân loại** và stack trace đã được kiểm soát ở kênh phù hợp.
- Tắt hoặc cấu hình lại instrumentation tự động nếu nó capture local variables, request body hoặc headers nhạy cảm.

## 12. Auto-instrumentation: tiện lợi nhưng cần review

OpenTelemetry auto-instrumentation có thể tự tạo span cho HTTP framework, database client, message broker và runtime. Điều đó giúp giảm code thủ công, nhưng cũng có thể tự thu thập metadata mà nhóm ứng dụng không chủ ý đưa vào trace.

| Instrumentation | Dữ liệu có thể bị thu thập | Cấu hình cần review |
| --- | --- | --- |
| HTTP server/client | URL, header, route, status, đôi khi request/response attributes | Chỉ capture header allowlist; loại Authorization, Cookie, Set-Cookie; không capture body đăng nhập |
| Database client | SQL statement, query parameters, connection attributes | Không ghi parameter values chứa email, token hoặc credential; dùng statement đã tham số hóa |
| Exception/error | Exception message, stack trace, local variables tùy agent | Không đính kèm locals/request body; phân loại lỗi trước khi export |
| Messaging | Topic, key, headers, payload metadata | Không capture message body chứa secret; kiểm tra baggage propagation |
| Runtime/profiler | Heap, thread, memory snapshot | Hạn chế snapshot đầy đủ; bảo vệ core/heap dump riêng |
| Framework auth | User ID, principal, session state tùy plugin | Tắt user context tự động hoặc chỉ dùng ID đã được phê duyệt |

**Redaction ở collector là lớp bổ sung**, không phải lý do để ứng dụng gửi toàn bộ bí mật lên collector. Ưu tiên không thu thập từ đầu và áp dụng filter ở SDK/collector như lớp phòng vệ bổ sung.

### Header capture allowlist

Nếu một service cần ghi header để điều tra, chỉ chọn những header vô hại đã được phê duyệt, ví dụ một mã phiên bản client không định danh. Không capture theo kiểu mọi header trừ vài cái đã biết, vì sau này có thể xuất hiện header mới chứa credential.

Các header phải được coi là nhạy cảm gồm:

- Authorization
- Cookie
- Set-Cookie
- Header nội bộ mang API key hoặc service token
- Header tùy biến có thể mang reset/MFA/session token
- traceparent/tracestate cần xử lý theo chính sách propagation, không phải credential; vẫn tránh ghi chúng vào metric labels

## 13. SQL tracing và credential lookup

Span database giúp đo latency lookup và connection pool, nhưng **không cần ghi toàn bộ query parameters** để xác định một câu truy vấn chậm.

Ví dụ truy vấn an toàn về cấu trúc:

```sql
SELECT password_verifier, credential_version
FROM local_password_credentials
WHERE account_id = :account_id;
```

Tên bảng/cột và cấu trúc truy vấn có thể được tracing ghi nếu policy cho phép; **giá trị account_id không cần xuất hiện trong span**. password_verifier cũng không nên được gắn vào span result hoặc query event.

### Vì sao không ghi verifier vào trace?

Password verifier không phải plaintext, nhưng là **dữ liệu xác thực nhạy cảm**. Nếu database dump và trace cùng bị lấy, trace có thể làm tăng khả năng xác định verifier theo account hoặc tiết lộ thuật toán/cost. Salt không cần giữ bí mật để password hashing an toàn, nhưng không có lý do đưa nó vào telemetry. Pepper là secret và phải được giữ ngoài cả trace lẫn log.

Nếu cần biết vì sao một record lỗi, có thể ghi:

- Scheme bucket đã được allowlist;
- policy version;
- lỗi format theo enum;
- byte length của encoded verifier theo bucket nếu thật sự cần;
- request/trace ID ngẫu nhiên để liên kết với log an toàn.

Không ghi giá trị verifier đầy đủ, salt, pepper hoặc account email.

## 14. Bảo vệ sampling, cardinality và chi phí telemetry

KDF đã tiêu tốn CPU/RAM. Tracing quá chi tiết có thể tạo thêm overhead trong lúc hệ thống đang chịu tải đăng nhập cao.

### Các rủi ro

- **Span quá nhiều:** mỗi bước nhỏ tạo span riêng, làm tăng exporter/collector throughput.
- **Attribute cardinality cao:** account ID, email, request ID làm tăng index và storage.
- **Baggage lớn:** mỗi downstream request mang thêm header, làm tăng kích thước mạng và parser overhead.
- **Remote sampling abuse:** client yêu cầu sampled cho mọi request.
- **Tail sampling pressure:** collector giữ nhiều trace fragments, tăng RAM.
- **Exception capture:** lỗi hàng loạt có thể tạo lượng lớn stack traces và metadata.

### Biện pháp

1. Đặt span ở **ranh giới nghiệp vụ có ích**, không instrument mọi hàm nhỏ trong password KDF.
2. Dùng enum, boolean, route template và policy version thay cho dữ liệu động.
3. Giới hạn baggage count, value length và tổng header bytes.
4. Áp dụng sampler và quota tại ranh giới tin cậy; không tin remote sampled flag vô điều kiện.
5. Dùng sampling theo lỗi/latency có giới hạn nếu collector hỗ trợ.
6. Cấu hình exporter batch, queue và timeout phù hợp; khi collector lỗi, auth service không được treo đăng nhập vô hạn.
7. Đo overhead tracing và so sánh với tracing tắt trong môi trường tải đại diện.

**Không được giảm work factor Argon2id chỉ để bù overhead telemetry** mà chưa có đánh giá bảo mật. Trước hết giảm số span/attribute, sửa sampling và điều chỉnh collector.

## 15. Trace context và lỗi trong luồng đăng nhập

Một trace hữu ích phải phân biệt được các loại kết quả:

| Kết quả nội bộ | Ý nghĩa | Gợi ý telemetry |
| --- | --- | --- |
| PASSWORD_MISMATCH | Candidate không khớp verifier hợp lệ | password.verify.result=mismatch |
| HASH_FORMAT_INVALID | Record không parse được hoặc scheme không hỗ trợ | error.type=HASH_FORMAT_INVALID |
| KDF_RESOURCE_UNAVAILABLE | Không đủ RAM/CPU hoặc KDF lỗi | error.type=KDF_RESOURCE_UNAVAILABLE |
| PEPPER_UNAVAILABLE | Không truy cập được khóa pepper cần thiết | error.type=PEPPER_UNAVAILABLE |
| RATE_LIMITED | Request không được phép chạy KDF do quota | auth.failure.class=rate_limited |
| MFA_REQUIRED | Password đúng, còn bước MFA | auth.mfa.required=true |
| CREDENTIAL_VERSION_STALE | Record đổi trong lúc rehash/login | auth.credential_update=conflict |
| SESSION_ISSUE_FAILED | Password/MFA đúng nhưng tạo session lỗi | auth.session.result=unavailable |

**Không gộp mọi lỗi thành mismatch.** Nếu KDF không chạy được hoặc pepper unavailable, hệ thống không thể kết luận mật khẩu sai. Trace giúp đội vận hành tìm nguyên nhân; response công khai vẫn phải được thiết kế để không tiết lộ account tồn tại.

### Exception handling

- Ghi mã lỗi tổng quát, không ghi raw password hay token.
- Tránh tự động capture exception locals.
- Không thêm nội dung request vào exception message.
- Không đính kèm full verifier hoặc query parameter values.
- Tách mismatch khỏi unavailable trong metric và trace.
- Không tạo span name theo exception message hoặc input.

## 16. Trace trong rehash-on-login

Khi mật khẩu cũ được xác minh đúng và verifier cần nâng cấp, trace có thể biểu diễn các bước:

```mermaid
flowchart TD
    A[auth.password.verify] --> B{Match?}
    B -->|Không| C[auth result mismatch]
    B -->|Có| D{Rehash được policy cho phép?}
    D -->|Không| E[MFA / session policy]
    D -->|Có| F[auth.password.rehash]
    F --> G[DB CAS update]
    G --> H{CAS success?}
    H -->|Có| E
    H -->|Không| I[credential version stale]
    I --> J[Re-read/reverify theo policy]
```

Span attributes an toàn có thể gồm:

- password.rehash.attempted=true
- password.rehash.result=success|skipped|conflict|unavailable
- password.hash.scheme=argon2id
- kdf.policy.version=v3
- db.operation=credential.cas_update

Không cần ghi password ứng viên, hash cũ/mới, salt, pepper hoặc account ID. Nếu cần phân tích nhóm tài khoản đang dùng hash cũ, dùng **metric tổng hợp theo scheme/policy version**, không tạo một span riêng cho từng account có chứa danh tính.

### Rehash và rollback

Khi write policy bị rollback, trace nên thể hiện **policy version đã chọn** và kết quả rehash. check_needs_rehash báo khác cấu hình không đồng nghĩa phải downgrade; không để trace instrumentation hoặc middleware tự gọi rehash theo mọi khác biệt.

Việc tạo verifier mới cần **password đã verify đúng**, CAS credential version và bảo toàn MFA. Trace chỉ quan sát tiến trình; nó không thay đổi policy hoặc tự sửa verifier.

## 17. Logging an toàn: correlation mà không copy secret

Một log event phù hợp có thể trông như:

```json
{
  "timestamp": "2026-11-29T10:15:30Z",
  "level": "INFO",
  "service.name": "auth-service",
  "event.name": "password.verify",
  "event.result": "mismatch",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "auth.method": "password",
  "password.hash.scheme": "argon2id"
}
```

Đây là **ví dụ log tổng hợp**. Không đưa email, username, password, verifier hoặc token vào event. Nếu cần account reference cho audit, dùng hệ thống audit riêng với access control và retention phù hợp, không biến mọi trace thành dữ liệu định danh.

### Redaction phải diễn ra trước export

Một số agent tự động gắn HTTP headers, SQL parameters hoặc exception data. Nếu chỉ ẩn field trong giao diện, dữ liệu vẫn có thể đã được gửi tới collector. Cấu hình cần kiểm tra:

- SDK instrumentation;
- exporter;
- collector processors;
- backend ingestion;
- retention và quyền truy cập;
- backup và bản sao dữ liệu telemetry.

Ưu tiên **không thu thập secret ở SDK**, rồi mới thêm redaction ở collector/backend. Test bằng giá trị giả có thể nhận diện rõ để xác nhận không xuất hiện ở bất kỳ tầng nào.

## 18. Trace context có thể bị dùng làm kênh rò rỉ không?

Có. Trace context tự nó không chứa bí mật, nhưng **baggage và custom attributes** có thể bị lạm dụng để mang dữ liệu nhạy cảm.

Ví dụ không an toàn:

```text
baggage: user.email=alice@example.test,
         password=CorrectHorseBatteryStaple,
         reset_token=...
```

Ví dụ này cho thấy một lỗi nghiêm trọng: các service downstream có thể propagate baggage và hệ thống telemetry có thể lưu lại nó. Không nên dùng baggage để mang thông tin đăng nhập hoặc trạng thái bảo mật chi tiết.

### Header injection và log injection

Header ngoài có thể chứa ký tự bất thường hoặc giá trị rất dài. Dùng parser chuẩn và xử lý theo policy; khi log, **không ghép trực tiếp chuỗi header thô** vào một dòng log không escape. Nếu cần log trạng thái propagation, chỉ ghi:

- header có hợp lệ hay không;
- trace context có được tiếp tục hay tạo mới;
- lý do reject theo enum;
- service/route đã xử lý.

Không ghi toàn bộ tracestate/baggage từ client vào log công khai.

### Cross-tenant và topology disclosure

Trace ID không cấp quyền, nhưng trace backend có thể tiết lộ **service topology, tên component, thời gian xử lý và hành vi hệ thống**. Phân quyền xem trace theo môi trường/tenant, bảo vệ endpoint truy vấn và tránh gửi trace production tới workspace dùng chung không phù hợp.

## 19. Quyền truy cập và retention của trace backend

Telemetry có thể chứa thông tin vận hành nhạy cảm ngay cả khi không chứa password. Hệ thống tracing cần:

- IAM/SSO và role riêng cho người xem, quản trị và export;
- tách production khỏi development/staging;
- giới hạn quyền tìm kiếm theo tenant/service khi có nhiều khách hàng;
- audit thao tác truy cập và export nếu nền tảng hỗ trợ;
- retention theo mục đích vận hành, không lưu vô hạn;
- mã hóa đường truyền và lưu trữ theo policy;
- backup, replication và xóa dữ liệu theo cùng chính sách;
- không cấp public link hoặc chia sẻ trace chứa dữ liệu nhạy cảm qua ticket/chat.

**Trace ID không phải bí mật**, nhưng quyền xem trace vẫn cần bảo vệ vì trace có thể tiết lộ topology, lỗi, trạng thái account và metadata vận hành.

## 20. Kiểm thử propagation và redaction

Một kế hoạch kiểm thử nên chứng minh cả **trace nối đúng** và **secret không bị truyền**.

| Ca kiểm thử | Kết quả mong đợi |
| --- | --- |
| HTTP request hợp lệ có traceparent | Downstream tạo span thuộc trace phù hợp theo policy |
| Không có traceparent | Ingress tạo trace mới |
| traceparent sai format hoặc all-zero ID | Bị bỏ qua/tạo context mới, không crash |
| Version header không được hỗ trợ | Xử lý theo chuẩn/policy, không tự parse sai |
| Remote sampled bit được bật | Sampler cục bộ vẫn áp dụng quota/policy |
| Baggage có password giả | Không được propagate hoặc export |
| Baggage quá dài/nhiều key | Bị giới hạn/từ chối theo policy |
| Authorization/Cookie header | Không xuất hiện trong span/log |
| Request body login có password giả | Không xuất hiện trong trace, log hoặc APM |
| SQL query credential lookup | Không capture parameter values hoặc verifier result |
| KDF mismatch | Ghi enum mismatch, không ghi candidate |
| KDF resource error | Ghi unavailable, không tính thành password mismatch |
| Rehash thành công | Ghi policy version và kết quả tổng quát, không ghi hash mới |
| CAS conflict | Ghi conflict, không cấp session dựa trên credential stale |
| Queue message | Trace context được truyền, payload không chứa password/token |
| Retry/dead-letter queue | Không lưu secret trong payload, header hoặc error dump |
| Collector không khả dụng | Auth request không bị treo vô hạn hoặc fail-open |
| Trace sampling cao bất thường | Ingest quota giới hạn được tải |
| Log correlation | Trace ID/span ID có thể liên kết log, không có PII/secret |
| Audit event | Vẫn tồn tại theo policy dù trace bị sampling/drop |
| Kiểm tra export/backup | Không phát hiện credential trong bản sao telemetry |

### Dùng canary secret giả

Trong staging, có thể tạo giá trị nhận diện như TRACE_REDACTION_TEST_PASSWORD_DO_NOT_USE và token giả. Gửi qua đường test có kiểm soát, sau đó kiểm tra:

1. SDK span attributes và events;
2. HTTP auto-instrumentation;
3. database spans;
4. collector/exporter;
5. log sink và crash reporting;
6. trace backend, query/export và backup test.

Giá trị giả phải **không được dùng làm credential thật**. Khi test xong, xóa fixture và kết quả theo quy trình. Không bao giờ cố kiểm thử redaction bằng mật khẩu production.

## 21. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Đưa password vào baggage để service sau dùng | Secret lan truyền qua nhiều service và telemetry | Không truyền password; xác thực trong service sở hữu luồng |
| Ghi encoded verifier vào span | Tạo thêm bản sao dữ liệu có thể dò đoán offline | Chỉ ghi scheme/policy bucket nếu cần |
| Capture toàn bộ HTTP request body | Lộ password, reset data và PII | Tắt body capture trên auth endpoint |
| Capture Authorization và cookie | Có thể lộ bearer/session token | Header allowlist, redact ở SDK |
| Dùng trace ID làm session token | Nhầm metadata truy vết với credential | Dùng session token CSPRNG và cơ chế session riêng |
| Tin sampled flag từ client | Attacker có thể tăng telemetry load | Sampling policy/quota tại ingress |
| Copy toàn bộ baggage downstream | Baggage không đáng tin đi xa khỏi ranh giới | Allowlist, size cap, bỏ baggage không cần thiết |
| Gắn email/account ID vào span name | Cardinality tăng và lộ danh tính | Span name ổn định, ID để ở audit store nếu cần |
| Gộp KDF unavailable thành password sai | Khóa nhầm account, che lỗi hạ tầng | Phân loại mismatch và unavailable |
| Dùng trace thay audit log | Sampling/retention làm mất sự kiện bảo mật | Audit event riêng, bền vững và có kiểm soát |
| Ghi exception đầy đủ mà không review | Exception có thể chứa input/locals | Error enum và stack trace đã kiểm soát |
| Chỉ redaction tại dashboard | Dữ liệu đã vào collector/backend | Không thu thập ở SDK, filter trước export |
| Ghi SQL parameter values | Lộ account, token hoặc verifier | Tắt capture parameter hoặc dùng query metadata |
| Không giới hạn baggage/header | Header bloat, parser abuse và ingest overload | Size/count limits và validation |
| Trace exporter chậm làm treo login | Observability gây ảnh hưởng auth availability | Bounded queue, timeout, non-blocking export |
| Giảm Argon2id cost để bù overhead tracing | Yếu đi khả năng chống dò đoán offline | Giảm instrumentation/sampling overhead, không hạ cost tùy tiện |
| Dùng trace context để tin service downstream | Header không xác thực caller | mTLS/workload identity và authorization riêng |
| Gửi trace production tới workspace chung | Mở rộng người có thể xem topology/metadata | Tách tenant/environment, IAM và retention |

## 22. Tình huống tự đánh giá

### Tình huống A — Đưa password vào baggage

Một nhóm muốn downstream worker xác minh lại password nên đưa password vào W3C baggage để tự động propagate.

**Câu hỏi:** Sai ở đâu?

**Gợi ý trả lời:** Baggage có thể được copy qua nhiều service, span và log. Không truyền plaintext password trong trace context hoặc queue. Password verify phải diễn ra trong luồng request được bảo vệ; nếu cần rehash, dùng candidate đã verify ngay trong service.

### Tình huống B — Trace ID làm session token

Frontend nhận trace ID từ response rồi gửi lại trong header ở request tiếp theo. Backend dùng ID đó để tìm session.

**Câu hỏi:** Vì sao không an toàn?

**Gợi ý trả lời:** Trace ID không phải bí mật xác thực và client có thể tự chọn/sửa. Session cần token ngẫu nhiên, entropy cao, cookie/header bảo vệ, expiration, rotation và revocation riêng.

### Tình huống C — Remote sampled bit

Một bot gửi hàng triệu login request với traceparent có sampled flag bật. Collector bắt đầu nhận lượng span tăng đột biến.

**Câu hỏi:** Cần kiểm soát gì?

**Gợi ý trả lời:** Sampler và quota tại ingress/SDK/collector, giới hạn request rate, không tin sampled bit bên ngoài vô điều kiện; tracing không được làm auth service quá tải.

### Tình huống D — APM capture request body

Dashboard không hiển thị password nhưng kiểm tra export cho thấy SDK đã gửi body đăng nhập tới collector.

**Câu hỏi:** Chỉ ẩn field trên dashboard có đủ không?

**Gợi ý trả lời:** Không. Dữ liệu đã được thu thập và lưu ở backend. Tắt body capture/redact ở SDK trước export, rà collector, storage, backup và retention.

### Tình huống E — KDF lỗi được ghi như password sai

Trace cho thấy 503 do thiếu RAM chạy Argon2id nhưng log nghiệp vụ ghi invalid_password, làm tài khoản bị lock.

**Câu hỏi:** Phải tách những kết quả nào?

**Gợi ý trả lời:** Mismatch chỉ khi verify chạy đúng và candidate không khớp; unavailable khi KDF/DB/pepper/resource lỗi. Không tăng failure counter password khi không thể xác minh.

### Tình huống F — Trace thay audit

Nhóm chỉ dùng sampled trace để ghi nhận sự kiện đổi password và thu hồi session.

**Câu hỏi:** Thiếu gì?

**Gợi ý trả lời:** Trace có thể bị drop hoặc hết retention; cần audit event riêng, bền vững, có quyền truy cập, integrity và retention theo policy. Trace chỉ giúp liên kết thao tác.

### Tình huống G — SQL span lộ verifier

Instrumentation tự capture query result và ghi password_verifier vào span để debug lỗi database.

**Câu hỏi:** Có thể giữ lại vì verifier không phải plaintext không?

**Gợi ý trả lời:** Không. Verifier vẫn là dữ liệu xác thực nhạy cảm và có thể bị dò đoán offline. Chỉ ghi scheme, policy version, lỗi phân loại và timing; tắt result/parameter capture.

### Tình huống H — Baggage từ tenant khác

Message queue nhận baggage tenant từ producer bên ngoài và worker dùng nó để chọn tenant database.

**Câu hỏi:** Có thể tin baggage không?

**Gợi ý trả lời:** Không. Baggage là metadata propagation, không phải identity hay authorization. Tenant phải được xác thực từ message contract/workload identity và policy riêng; baggage chỉ có thể là metadata quan sát sau khi đã kiểm tra.

## 23. Checklist triển khai Trace context cho dịch vụ xác thực

1. **Mục đích rõ:** dùng trace để liên kết span và đo latency; không dùng làm credential, session hay bằng chứng phân quyền.
2. **Propagation chuẩn:** dùng W3C Trace Context/OpenTelemetry propagator được duy trì, không tự parse header.
3. **Ingress trust policy:** quyết định tiếp tục hay tạo trace mới; không tin remote sampling/baggage mù quáng.
4. **Giới hạn đầu vào:** header size/count, baggage key/value và parser failure.
5. **Baggage mặc định tối thiểu:** allowlist; không email, account ID, password, verifier, pepper, token hay MFA secret.
6. **Span name ổn định:** không nhúng PII hoặc ID động; cardinality thấp.
7. **Attributes an toàn:** enum, scheme, policy version và kết quả tổng quát nếu cần.
8. **Không capture body:** tắt request/response body trên login/reset/MFA endpoints.
9. **Header allowlist:** loại Authorization, Cookie, Set-Cookie và header mang credential.
10. **Database instrumentation:** không capture SQL parameter values, verifier result hoặc pepper.
11. **Exception hygiene:** không ghi locals/input/raw exception message chưa review.
12. **KDF timing:** span riêng cho verify/rehash; không log password hoặc full PHC string.
13. **Kết quả chính xác:** mismatch khác unavailable, rate-limited, stale và MFA pending.
14. **Async propagation:** truyền trace headers trong queue, payload không chứa plaintext password.
15. **Sampling và quota:** local policy, bounded exporter/collector, chống trace flooding.
16. **Không thay audit:** sự kiện bảo mật quan trọng có audit store riêng.
17. **Bảo vệ backend:** IAM, tách environment/tenant, retention, encryption và audit export.
18. **Kiểm thử redaction:** canary secrets giả xuyên SDK, collector, backend, logs và backup.
19. **Đo overhead:** latency, CPU, memory, queue và ingest khi auth load tăng.
20. **Fail safely:** collector down không làm auth treo vô hạn hoặc bỏ verify/MFA.

**Trace context giúp quan sát một luồng xác thực xuyên nhiều thành phần, nhưng không cần biết bí mật nào đã được nhập.** Hãy truyền trace ID/span ID theo chuẩn, đặt span quanh database lookup, password KDF, rehash và MFA, ghi kết quả bằng enum có cardinality thấp, giới hạn baggage và tin cậy header theo ranh giới hệ thống. Khi kết hợp **không thu thập credential ở SDK, redaction trước export, audit log riêng, sampling có quota và kiểm thử canary secret**, đội vận hành có thể điều tra latency/lỗi mà không biến telemetry thành một kho password verifier hoặc token thứ hai.
