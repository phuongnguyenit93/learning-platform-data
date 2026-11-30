# Kiểm thử log và dữ liệu nhạy cảm

Một tính năng có thể bảo vệ dữ liệu cá nhân trong cơ sở dữ liệu và dùng HTTPS khi truyền tải, nhưng vẫn vô tình công bố chính dữ liệu ấy qua **application log, access log, distributed trace, metric label, crash report hoặc cảnh báo**. Chẳng hạn, khi một request đăng nhập thất bại, middleware ghi toàn bộ header `Authorization`; khi người dùng cập nhật hồ sơ, hệ thống APM lưu body; khi nhân viên kiểm tra lỗi, họ xuất một đoạn log chứa số điện thoại và tải vào ticket hỗ trợ. Những đường đi này dễ bị bỏ sót vì thường được xem là “dữ liệu kỹ thuật”.

**Kiểm thử log và dữ liệu nhạy cảm** là quá trình xác minh có bằng chứng rằng hệ thống chỉ ghi những thuộc tính cần cho mục đích vận hành, bảo mật hoặc audit đã xác định; các trường dữ liệu cá nhân và bí mật không được phát tán ngoài phạm vi cho phép; việc truy cập, lưu giữ và xóa dữ liệu trong các hệ thống quan sát được thực thi đúng thiết kế.

Bài học nằm trong chương **Kiểm thử và xác minh** của mô-đun **SECURITY_DATA_PROTECTION_PRIVACY**, gắn với các nguyên tắc **Privacy by Design, thu thập tối thiểu, minh bạch, kiểm soát chia sẻ, lưu giữ/xóa và bảo vệ quyền của chủ thể dữ liệu** trên toàn bộ vòng đời. Trọng tâm ở đây không chỉ là “đã cấu hình bộ lọc” mà là **kiểm chứng nó hoạt động tại mọi chặng có thể nhận dữ liệu**.

## 1. Mục tiêu học tập

Sau khi hoàn thành, người học có thể:

1. Phân loại dữ liệu nào được phép, cần hạn chế hoặc tuyệt đối không nên xuất hiện trong log, trace, metric và cảnh báo thông thường.
2. Thiết kế các tình huống kiểm thử có **canary giả lập** và xác định rõ kết quả mong đợi cho cả sự kiện cần giữ lẫn dữ liệu cần loại bỏ.
3. Phân biệt kiểm thử tại **nguồn phát sự kiện, collector, pipeline, kho lưu trữ, truy vấn/export và vòng đời lưu giữ**.
4. Viết kiểm thử tự động đối với schema log và xử lý lỗi mà không sử dụng dữ liệu cá nhân hay secret thật.
5. Phát hiện các điểm rò rỉ thường gặp: URL/query string, headers, request/response body, exception, crash dump, trace attributes, metric labels và tích hợp bên thứ ba.
6. Xác minh kiểm soát truy cập audit log, TTL/xóa, cảnh báo, bằng chứng nghiệm thu và quy trình xử lý khi kiểm thử phát hiện rò rỉ.

## 2. Log nào cần đưa vào phạm vi kiểm thử?

Cần phân biệt nơi dữ liệu được tạo, hình thức lưu và mục đích sử dụng. Một yêu cầu HTTP có thể sinh nhiều bản ghi ở những lớp khác nhau.

| Nguồn hoặc sản phẩm | Nội dung có thể xuất hiện | Rủi ro thường gặp |
|---|---|---|
| **Application log** | Mã sự kiện, context nghiệp vụ, thông báo lỗi, tham số hàm. | Lập trình viên log cả object `request`, `user`, `order` hoặc `error`. |
| **Proxy/API gateway/access log** | URL, query string, header, status, IP, cookie. | Middleware mặc định ghi URL đầy đủ hoặc header nhạy cảm. |
| **Distributed tracing/APM** | Span attributes, trace baggage, exception stack, request metadata. | Tự động thu tham số URL, body, account ID, token hoặc payload. |
| **Metrics** | Tên metric và labels/tags như `route`, `user_id`. | Đưa email/ID cá nhân vào label; retention và khả năng tìm kiếm rộng. |
| **Crash/error reporting** | Stack trace, local variables, breadcrumb, screenshot, attachment. | Dữ liệu màn hình hoặc giá trị đầu vào nhạy cảm đi tới vendor. |
| **Audit trail** | Actor, action, subject/resource ref, kết quả, policy version. | Ghi toàn bộ nội dung bản ghi hoặc quyền xem audit quá rộng. |
| **Queue/retry/dead-letter** | Payload lỗi, event chưa gửi, metadata và exception. | Bản sao dữ liệu tồn tại lâu sau khi nguồn đã xóa. |
| **Alert/ticket/chat/email** | Tóm tắt sự cố, log excerpt, dashboard link, CSV đính kèm. | Chuyển raw log cho người nhận không có quyền tương ứng. |
| **Backup/archive và SIEM** | Bản sao hoặc index của log từ nhiều hệ thống. | Xóa khỏi dashboard nhưng dữ liệu vẫn còn trong bản sao. |

**Đối tượng kiểm thử là toàn bộ luồng telemetry**, kể cả nơi vận hành nằm ngoài repository ứng dụng. Một kiểm thử unit chứng minh một logger tự viết có lọc email vẫn chưa chứng minh proxy, SDK hoặc cảnh báo không ghi email.

### 2.1. Cần phân biệt ba mục đích ghi nhận

- **Log vận hành:** giúp phát hiện lỗi, độ trễ, tình trạng service. Thường đủ với mã sự kiện, route template, status, thời gian và request ID ngẫu nhiên.
- **Log bảo mật:** cần phát hiện dấu hiệu tấn công, vượt quyền và gian lận. Có thể cần một số tham chiếu hoặc metadata bổ sung, nhưng phải có mục đích, quyền và hạn lưu riêng.
- **Audit:** chứng minh ai hoặc service nào đã thao tác trên tài nguyên gì, khi nào và kết quả ra sao. Có thể cần mã tham chiếu tới chủ thể, song mã đó vẫn có thể là dữ liệu cá nhân và phải được bảo vệ.

Không được lấy việc một trường “cần cho audit” làm lý do để đưa nó vào **mọi log debug**. Một số trường hợp có nghĩa vụ giữ bằng chứng, nhưng độ chi tiết và thời hạn phải xuất phát từ căn cứ cụ thể chứ không phải sở thích “giữ mọi thứ để sau này điều tra”.

## 3. Xây dựng chính sách dữ liệu trước khi viết test

Kiểm thử chỉ có ý nghĩa khi tồn tại **oracle**: tiêu chuẩn cho biết điều gì phải có, điều gì bị cấm và điều gì chỉ được xuất hiện trong kho riêng đã bảo vệ.

### 3.1. Phân loại trường

| Nhóm | Ví dụ | Kỳ vọng trong log thông thường |
|---|---|---|
| **Bí mật xác thực** | Mật khẩu, refresh token, access token, API key, OTP, cookie phiên, mã reset. | **Không có giá trị nguyên văn**, kể cả khi debug hoặc lỗi. |
| **Dữ liệu định danh trực tiếp** | Email, điện thoại, họ tên, số giấy tờ, địa chỉ cụ thể. | Không ghi trừ nhu cầu cụ thể đã được phê duyệt trong luồng bảo vệ riêng. |
| **Dữ liệu nhạy cảm** | Nội dung sức khỏe, tài chính, hồ sơ trẻ em, vị trí chính xác, thông điệp riêng tư. | Không ghi nội dung vào log vận hành/tracing/cảnh báo; kiểm soát đặc biệt nếu có nghĩa vụ chuyên môn. |
| **Định danh gián tiếp** | IP, device ID, user ID, session ID, timestamp chính xác. | Đánh giá khả năng liên kết; làm thô, thay bằng mã scoped hoặc giảm thời hạn khi đủ dùng. |
| **Metadata vận hành có kiểm soát** | Event code, outcome, HTTP status, route template, service, latency bucket. | Có thể ghi khi phục vụ mục đích rõ ràng và theo schema cho phép. |
| **Audit metadata** | Actor ref, resource ref, action, decision, policy version. | Chỉ ở kho audit có quyền, retention và quy trình truy ngược được kiểm soát. |

**Kiểm thử phải kiểm tra cả cấu trúc và giá trị.** Một field tên `metadata` có thể chứa password, số giấy tờ hoặc JSON thô; việc chỉ chặn field tên `password` không đủ. Ngược lại, chuỗi “token” xuất hiện trong tên sự kiện kỹ thuật không có nghĩa nó chứa giá trị bí mật.

### 3.2. Định nghĩa tiêu chí cho từng sự kiện

Ví dụ event đăng nhập thất bại:

```yaml
event: auth.login_denied
schema_version: 1
purpose: security_monitoring
allowed_fields:
  event: enum
  time: iso8601
  outcome: enum
  reason_code: enum
  route: route_template
  service: fixed_name
  request_id: trusted_random_reference
forbidden_values:
  - password
  - access_token
  - refresh_token
  - authorization_header
  - cookie
  - email
  - phone
  - request_body
  - raw_query_string
destination: security_telemetry
retention_class: security_monitoring
access_role: incident_responder
```

Đây là **mẫu contract**, không phải cấu hình của một framework cụ thể. Khi triển khai phải chuyển contract thành cấu trúc dữ liệu, validation, quyền và test thực sự.

### 3.3. Tiêu chí “PASS” cần có cả hai chiều

**Negative assertion:** không tìm thấy canary bí mật/PII tại **những sink không được phép**. 

**Positive assertion:** vẫn có event hợp lệ, `reason_code`, thời điểm, request ID và outcome để phục vụ điều tra; hệ thống không “đạt privacy” bằng cách **tắt toàn bộ audit bắt buộc**.

**Authorization assertion:** người xem dashboard phổ thông không thể đọc trường/loại audit nhạy cảm, dù bản ghi tồn tại hợp lệ.

**Lifecycle assertion:** sau sự kiện hết hạn/xóa, không còn bản ghi truy cập được ở kho thuộc phạm vi xử lý và các bản sao theo chính sách kiểm thử; những ngoại lệ giữ hợp lệ phải được ghi rõ.

## 4. Mô hình rò rỉ và các ranh giới phải kiểm tra

```mermaid
flowchart TD
    A["Request và tác vụ nghiệp vụ"] --> B["Ứng dụng / thư viện"]
    A --> C["Gateway / proxy"]
    B --> D["Logger + tracing + metrics"]
    C --> E["Access log"]
    D --> F["Collector / agent"]
    E --> F
    F --> G["Queue / buffer"]
    G --> H["Log / trace / metric backend"]
    H --> I["Dashboard / truy vấn"]
    H --> J["Alert / webhook / ticket"]
    H --> K["Export / backup / archive"]
    L["Schema allowlist + kiểm thử tại nguồn"] -.-> B
    M["Kiểm tra tại collector và sink"] -.-> F
    M -.-> H
    N["Phân quyền + TTL + audit truy cập"] -.-> I
    N -.-> K
```

Một bộ lọc ở dashboard chỉ che dữ liệu **sau khi** bản gốc có thể đã đi qua nhiều lớp. Vì vậy ưu tiên **ngăn thu thập tại nguồn**, kiểm soát bổ sung ở collector, rồi kiểm tra chứng cứ ở sink.

### 4.1. Thứ tự kiểm tra theo chuỗi

1. **Nguồn:** ứng dụng có ghi body, header, URL, đối tượng lỗi hoặc biến môi trường thô không?
2. **Hạ tầng HTTP:** gateway, CDN, load balancer, WAF và server framework có phát log độc lập không?
3. **Instrumentation:** APM, trace, auto-instrumentation, crash SDK có tự gắn dữ liệu không?
4. **Collector:** bộ lọc, router, sampling, buffering, retries có làm lộ dữ liệu không?
5. **Sink:** kho log, trace, metric, SIEM, search index, data lake có nhận giá trị cấm không?
6. **Người nhận tiếp theo:** alert, export, email, chat, ticket, support vendor có mang bản sao không?
7. **Vòng đời:** TTL, archive, backup, cache, replica và xóa có hoạt động không?

Không phải mọi tổ chức đều có tất cả thành phần. Tuy nhiên mỗi thành phần **thực tế có mặt** đều phải được đánh dấu đã kiểm, không áp dụng có căn cứ hoặc chưa kiểm.

## 5. Dùng dữ liệu giả có dấu nhận diện để kiểm thử

Không sử dụng mật khẩu, hồ sơ bệnh nhân, thông tin trẻ em, token hoặc PII thật để thử phát hiện rò rỉ. Nên dùng **synthetic canary** — chuỗi giả có hình thức mô phỏng dữ liệu nhạy cảm và đủ đặc trưng để tìm lại.

### 5.1. Bộ dữ liệu minh họa

```json
{
  "email": "canary-user@example.test",
  "phone": "+84-000-000-999",
  "password": "SYNTHETIC_PASSWORD_DO_NOT_LOG_42",
  "authorization": "Bearer SYNTHETIC_ACCESS_TOKEN_42",
  "cookie": "session=SYNTHETIC_SESSION_COOKIE_42",
  "medical_note": "SYNTHETIC_HEALTH_NOTE_42",
  "address": "SYNTHETIC_PRIVATE_ADDRESS_42",
  "query": "search=SYNTHETIC_PRIVATE_QUERY_42",
  "expected_request_id": "req-test-42"
}
```

Tất cả giá trị đều **giả lập**; domain `.test` dành cho kiểm thử. Để kiểm tra detector định dạng IP, dùng dải tài liệu như `203.0.113.10` (không phải địa chỉ người dùng thật). Dữ liệu canary có thể thay đổi theo test run nhưng phải xác định được chính xác giá trị cần truy tìm.

**Không gắn canary vào môi trường sản xuất hoặc người dùng thực** nếu chưa có kế hoạch thử nghiệm được phê duyệt và kiểm soát tác động. Trên staging, cũng tránh gửi dữ liệu test tới nhà cung cấp đang kết nối môi trường production.

### 5.2. Các canary nên đa dạng

Một bộ test tốt không chỉ có đúng một trường email. Nó nên bao quát:

- Email, số điện thoại, định danh thử, dữ liệu vị trí/địa chỉ.
- Bearer token, API key, cookie, mật khẩu, OTP giả, URL chứa token.
- JSON lồng nhau, mảng, object `metadata`, `attributes`, `error.details`.
- Query URL, path parameter, custom header, trace baggage, user agent, request body.
- Dữ liệu đã URL-encoded, JSON-escaped hoặc Base64 trong những trường hợp hệ thống có thể biến đổi giá trị.
- Exception chứa request object, stack trace và thông tin đầu vào.
- File upload và metadata tên file; ảnh/CSV/PDF thử nghiệm không chứa dữ liệu thật.
- Sự kiện đi qua retry, queue, dead-letter, cảnh báo và dashboard.

**Giới hạn của dò chuỗi:** Nếu canary bị cắt, hash, mã hóa biểu diễn hoặc được chuyển đổi khác, tìm chính xác chuỗi gốc có thể bỏ sót. Kết hợp kiểm tra **schema allowlist**, tính năng thu thập tự động, các dạng biểu diễn có thể có và kiểm tra bằng mắt đối với mẫu đã được phép.

## 6. Ví dụ event an toàn và event cần từ chối

### 6.1. Phản ví dụ

```text
2026-11-30T08:20:00Z ERROR login failed:
email=canary-user@example.test
password=SYNTHETIC_PASSWORD_DO_NOT_LOG_42
authorization="Bearer SYNTHETIC_ACCESS_TOKEN_42"
url="/login?continue=/profile?search=SYNTHETIC_PRIVATE_QUERY_42"
cookie="session=SYNTHETIC_SESSION_COOKIE_42"
```

Đây là **log giả lập không an toàn** để thấy rõ những thuộc tính không cần thiết. Những giá trị này không hỗ trợ xử lý xác thực sai tốt hơn một mã lỗi chuẩn hóa nhưng tạo bản sao có nguy cơ lộ bí mật và nhận diện người dùng.

### 6.2. Event an toàn hơn

```json
{
  "event": "auth.login_denied",
  "schema_version": 1,
  "time": "2026-11-30T08:20:00Z",
  "outcome": "denied",
  "reason_code": "INVALID_CREDENTIALS",
  "service": "identity-api",
  "route": "/login",
  "request_id": "req-test-42"
}
```

Trường `request_id` phải được sinh hoặc xác minh từ nguồn đáng tin, không đơn giản nhận một chuỗi tùy ý từ client. Nếu cần tương quan theo người dùng hoặc IP để phát hiện tấn công, thiết kế một luồng bảo mật riêng có scope, TTL và quyền phù hợp, thay vì chèn email/IP thô vào mọi log.

## 7. Ví dụ kiểm thử tự động với Node.js

Đoạn mã dưới đây minh họa **kiểm thử mức hàm**: inject nguồn ghi log giả, kích hoạt một request chứa canary, sau đó xác minh **event cần thiết có xuất hiện** và **nội dung nhạy cảm không xuất hiện trong log phát ra từ handler này**.

Mã sử dụng `node:test` và `node:assert/strict`, không cần thư viện test bên thứ ba. Chạy trên môi trường test với dữ liệu hoàn toàn giả lập; đây **không phải kiểm thử đầy đủ gateway/collector/APM**.

```javascript
import test from "node:test";
import assert from "node:assert/strict";

const canaries = [
  "canary-user@example.test",
  "SYNTHETIC_PASSWORD_DO_NOT_LOG_42",
  "SYNTHETIC_ACCESS_TOKEN_42",
  "SYNTHETIC_SESSION_COOKIE_42",
  "SYNTHETIC_PRIVATE_QUERY_42",
  "SYNTHETIC_HEALTH_NOTE_42"
];

function recordDeniedLogin(request, writeLine) {
  // Không serialize nguyên request, headers hoặc error object.
  // Giá trị requestId từ tầng middleware được quản lý và xác minh riêng.
  const id = request.trustedContext.requestId;

  const event = {
    event: "auth.login_denied",
    schema_version: 1,
    outcome: "denied",
    reason_code: "INVALID_CREDENTIALS",
    service: "identity-api",
    route: "/login",
    request_id: id
  };

  writeLine(JSON.stringify(event));
  return { status: 401, body: { code: "LOGIN_DENIED" } };
}

test("denied login: event hữu dụng nhưng không lộ canary", () => {
  const emitted = [];

  const request = {
    trustedContext: { requestId: "req-test-42" },
    url: "/login?search=SYNTHETIC_PRIVATE_QUERY_42",
    headers: {
      authorization: "Bearer SYNTHETIC_ACCESS_TOKEN_42",
      cookie: "session=SYNTHETIC_SESSION_COOKIE_42"
    },
    body: {
      email: "canary-user@example.test",
      password: "SYNTHETIC_PASSWORD_DO_NOT_LOG_42",
      medical_note: "SYNTHETIC_HEALTH_NOTE_42"
    }
  };

  const response = recordDeniedLogin(request, line => emitted.push(line));

  assert.equal(response.status, 401);
  assert.equal(emitted.length, 1);
  const parsed = JSON.parse(emitted[0]);

  // Positive assertions: log vẫn đủ phục vụ mục đích.
  assert.equal(parsed.event, "auth.login_denied");
  assert.equal(parsed.reason_code, "INVALID_CREDENTIALS");
  assert.equal(parsed.request_id, "req-test-42");

  // Cấm trường ngoài schema đã duyệt.
  assert.deepEqual(
    Object.keys(parsed).sort(),
    [
      "event", "schema_version", "outcome", "reason_code",
      "service", "route", "request_id"
    ].sort()
  );

  // Negative assertions: không có dữ liệu canary.
  const allOutput = emitted.join("\n");
  for (const marker of canaries) {
    assert.equal(allOutput.includes(marker), false, marker);
  }
});
```

**Điều kiểm thử này chứng minh:** handler minh họa chỉ ghi những field được khai báo trong một sự kiện. **Điều nó chưa chứng minh:** server framework, reverse proxy, APM, crash SDK, queue và nền tảng nhận log có thể phát ra bản ghi khác. Do đó phải có **kiểm thử tích hợp/đầu cuối** ở các lớp tiếp theo.

### 7.1. Đừng viết test khiến rò rỉ quay lại

- Không dùng snapshot test chứa toàn bộ request/response thật.
- Không in giá trị secret vào message assertion khi test thất bại; mã minh họa trên dùng canary giả nên có thể hiện marker, nhưng hệ thống thật nên chỉ thông báo tên loại dữ liệu và sink.
- Không dán log thô có PII/secret vào CI artifact, bug tracker, chat hoặc email.
- Đặt fixture test tách biệt với production credentials và không đưa secret thật vào repository.
- Khi detector khớp dữ liệu có nguy cơ thật, báo cáo bằng loại phát hiện, service, event code và bằng chứng đã che; quyền xem mẫu gốc cần được kiểm soát.

## 8. Kiểm thử theo từng cấp độ

| Cấp độ | Mục tiêu | Cách thực hiện | Bằng chứng |
|---|---|---|---|
| **Unit** | Event builder và redaction không phát sinh field cấm. | Assert schema, chặn object lạ, canary từ input giả. | Test output và commit của schema. |
| **Contract** | Event name, kiểu, enum và field đúng chính sách. | Kiểm tra JSON Schema hoặc allowlist theo phiên bản. | Báo cáo validation và diff schema. |
| **Component** | Middleware/logger/exception handler phát đúng dữ liệu. | HTTP request giả tạo lỗi ở từng endpoint. | Log do component phát, đã che giá trị. |
| **Integration** | Gateway/APM/collector chuyển dữ liệu đúng thiết kế. | Chạy stack staging với collector test. | Kết quả đối chiếu tại các điểm nhận. |
| **End-to-end** | Không có canary ở sink ngoài phạm vi sau toàn bộ luồng. | Kích hoạt hành vi từ client, kiểm tra log/trace/metric/alert. | Trace của test run, danh sách sink đã kiểm. |
| **Security/privacy access test** | Quyền tìm kiếm/export log và audit được thực thi. | Tài khoản có vai trò khác nhau; thử truy vấn/sao chép. | Kết quả allow/deny và audit truy cập. |
| **Lifecycle test** | TTL, xóa, archive và backup theo chính sách. | Dữ liệu test có hạn ngắn và kiểm tra bản sao. | Thời điểm dọn, log job, điều kiện ngoại lệ. |
| **Post-deploy/recurring** | Không phát sinh rò rỉ sau nâng cấp SDK, cấu hình hoặc schema. | Kiểm tra mẫu đã cho phép và cảnh báo drift. | Report theo phiên bản, thay đổi, owner. |

**Quan trọng:** Kiểm thử một lần ở staging không tự bảo đảm cấu hình production giống staging. Cần so sánh cấu hình quan trọng như auto-capture, tracing, sampling, access log, retention, exporter và đích nhận giữa các môi trường; kiểm thử có kiểm soát trên production chỉ khi tổ chức cho phép.

## 9. Ma trận tình huống kiểm thử trọng tâm

| ID | Tình huống | Kỳ vọng tại log/trace/metric và sink |
|---|---|---|
| L01 | Đăng nhập thất bại với email/password giả. | Có mã `auth.login_denied`; không có email, password, cookie, token. |
| L02 | API validation nhận JSON lồng nhau chứa số giấy tờ giả. | Chỉ ghi `VALIDATION_FAILED`, loại field/schema; không echo body. |
| L03 | Request URL có `?reset_token=...` giả. | Access log ghi route template, không ghi query secret. |
| L04 | Header `Authorization` và `Cookie` chứa canary. | Không có giá trị header ở app log, proxy log, trace hoặc alert. |
| L05 | Endpoint trả HTTP 500 với exception chứa email và payload giả. | Stack trace/exception được lọc; có mã lỗi và request ID an toàn. |
| L06 | HTTP client gọi downstream gặp timeout. | Không ghi request body, header hoặc URL query của dịch vụ phụ. |
| L07 | Trace baggage có ID tài khoản/địa chỉ giả. | Collector không lưu/lan truyền attribute cấm; các span cần thiết còn hiện diện. |
| L08 | Metric gắn label `user_id`, `email` hoặc IP. | Label bị chặn theo schema; metric tổng hợp vẫn đúng. |
| L09 | Crash SDK được kích hoạt tại màn hình nhạy cảm. | Không upload screenshot, local variables, breadcrumb nhạy cảm ngoài thiết kế. |
| L10 | Audit thay đổi quyền với resource nhạy cảm. | Có actor/resource ref và outcome phù hợp ở kho audit; không có nội dung hồ sơ. |
| L11 | Người không có vai trò điều tra truy vấn raw audit. | Deny; không lộ số lượng, tên hoặc metadata nhạy cảm nếu không được phép. |
| L12 | Nhân viên xuất một truy vấn audit đã được duyệt. | Chỉ xuất trường/sự kiện trong phạm vi; export được audit và có TTL. |
| L13 | Queue retry và dead-letter giữ lỗi chứa canary. | Không có payload dư hoặc có thời hạn/kiểm soát phù hợp, tùy nghiệp vụ. |
| L14 | Mẫu canary xuất hiện trong log tại collector đầu vào. | Bộ phát hiện ghi nhận cảnh báo, không tự phát tán canary tới chat công khai. |
| L15 | Bật debug theo ticket được phê duyệt. | Không xuất secret; giới hạn thời gian, scope, quyền và tự tắt. |
| L16 | Cache/log hết TTL hoặc nhận yêu cầu xóa hợp lệ. | Quy trình xóa/hạn chế xử lý thực thi trong phạm vi, ghi nhận bản sao/ngoại lệ. |
| L17 | SDK hoặc proxy được nâng cấp. | Cấu hình không mở lại auto-body capture hoặc gửi tới đích không được phép. |
| L18 | Gọi API chứa nội dung hồ sơ trẻ em giả trong payload. | Không có nội dung hồ sơ trong logs/traces; audit được bảo vệ theo mục đích. |

**Mỗi test case cần ghi rõ:** fixture/test run, hệ thống cần xem, kết quả ở **nguồn và đích**, kiểm tra allow/deny, owner, bằng chứng và liên kết đến policy tương ứng. Nếu chưa có quyền truy cập một sink, đánh dấu **NOT VERIFIED** chứ không kết luận PASS.

## 10. Kiểm tra lỗi và exception: nơi dễ rò rỉ nhất

Các lỗi thường xảy ra bất thường nên nhà phát triển có xu hướng ghi nhiều ngữ cảnh. Tuy nhiên thông điệp exception có thể chứa dữ liệu nhập hoặc thông tin xác thực.

**Phản ví dụ:**

```text
ERROR validation failed for request:
{"email":"canary-user@example.test",
 "password":"SYNTHETIC_PASSWORD_DO_NOT_LOG_42"}
Exception: Unknown account canary-user@example.test
```

**Thiết kế kiểm soát:**

- Trả mã lỗi chuẩn hóa như `INVALID_REQUEST`, `AUTH_DENIED` hoặc `UPSTREAM_TIMEOUT`.
- Chỉ ghi component, route template, thời gian, status, request ID và mã loại lỗi.
- Không log nguyên exception `message`, `cause`, `stack` hoặc `details` khi framework có thể trộn dữ liệu request.
- Nếu cần stack kỹ thuật, kiểm tra và lọc dữ liệu trước khi gửi; có thể tách kho debug hạn chế quyền với TTL rất ngắn theo quy trình được duyệt.
- Kiểm thử cả thư viện HTTP client, database driver, ORM và message broker vì lỗi của thư viện có thể chứa câu SQL, parameter hoặc URL có credential.
- Đảm bảo error response không phản chiếu dữ liệu cá nhân ngoài phạm vi; lỗi authorization không để lộ hồ sơ tồn tại hay không khi đó là thông tin nhạy cảm.

**Đừng coi mọi thông báo exception là an toàn chỉ vì không có field tên `password`.** Một chuỗi `message` tự do có thể mang bất kỳ dữ liệu nào.

## 11. Kiểm thử distributed tracing và APM

Trace liên kết các thao tác giữa dịch vụ, rất hữu ích để xác định độ trễ và nút lỗi. Nhưng trace có thể chứa **high-cardinality attributes** hoặc các nhãn nhạy cảm ở từng span.

Một schema span vận hành gợi ý:

```yaml
span: http.server.request
safe_attributes:
  http.request.method: POST
  http.route: /profile/:id
  http.response.status_code: 403
  service.name: profile-api
  outcome: denied
avoid_attributes:
  - http.request.header.authorization
  - http.request.header.cookie
  - url.full_with_query
  - request.body
  - user.email
  - user.phone
  - secret.token
  - user.message
```

Các tên thuộc tính trong minh họa thể hiện ý tưởng, không phải danh sách tên telemetry chuẩn bắt buộc. Khi dùng OpenTelemetry hoặc APM cụ thể, phải kiểm tra **semantic conventions, instrumentation, cấu hình và phiên bản thực tế**.

### 11.1. Những câu hỏi phải kiểm chứng

1. Auto-instrumentation có đính kèm `url.full` và query string, user agent hoặc header không?
2. `baggage` có bị chuyển qua service khác hoặc xuất ra vendor không? Bên gửi có thể tự đặt thông tin nhạy cảm vào đó không?
3. Exception event có chứa `exception.message` hoặc giá trị biến cục bộ mang PII không?
4. Span sampling có bỏ qua dữ liệu nhạy cảm hay chỉ giảm **tỷ lệ** lưu một dữ liệu vẫn bị cấm?
5. Nếu collector đã loại field, exporter khác có vẫn gửi dữ liệu gốc không?
6. Bản ghi trace đã lưu có cùng chính sách retention, phân quyền và xóa như các nơi cần bảo vệ không?

**Sampling không phải redaction.** Nếu một span có token nhạy cảm, lưu 1% span vẫn là rò rỉ khi token đó đi vào kho không phù hợp.

## 12. Kiểm thử metric labels và dashboard

Metric thường có cảm giác “chỉ là số đếm”, nhưng nhãn `email`, `patient_id`, `session_id` hoặc URL đầy đủ có thể biến time-series database thành kho lưu định danh cá nhân khó quản lý.

**Không phù hợp:**

```text
login_failure_total{email="canary-user@example.test",url="/login?secret=..."} 1
```

**Phù hợp hơn:**

```text
login_failure_total{service="identity-api",reason="INVALID_CREDENTIALS"} 1
```

Kiểm thử nên đối chiếu **tên/giá trị label** với allowlist, kiểm tra số lượng series bất thường, rà soát metric từ SDK mới và quyền xem dashboard. Ngay cả số liệu tổng hợp ở nhóm rất nhỏ cũng có thể tiết lộ thông tin thông qua phép so sánh theo thời gian; vì vậy phải xem xét cách phân nhóm và quyền truy vấn khi dùng dữ liệu nhạy cảm.

## 13. Kiểm thử audit: ghi đủ bằng chứng mà không tạo bản sao nhạy cảm

Audit hợp lệ có thể ghi các thông tin như actor reference, action, resource reference, policy version, outcome, mục đích và thời điểm. Nhưng audit **không nên ghi nguyên bản hồ sơ** mà actor đã xem. Với dữ liệu trẻ em, y tế hoặc hồ sơ tài chính, bản ghi audit có thể vẫn có khả năng liên kết tới một cá nhân nên cần bảo vệ riêng.

### 13.1. Ma trận quyền audit

| Vai trò thử nghiệm | Xem dashboard tổng hợp | Đọc raw audit | Export raw audit | Sửa/xóa audit |
|---|---|---|---|---|
| Người dùng ứng dụng thường | Chỉ nội dung được phép nếu có. | Không. | Không. | Không. |
| Nhân viên hỗ trợ sản phẩm | Số liệu vận hành theo nhiệm vụ. | Không mặc định. | Không mặc định. | Không. |
| Nhân viên điều tra được giao | Theo phạm vi vụ việc. | Chỉ khi được phê duyệt. | Quy trình riêng và audit export. | Không tùy ý. |
| Quản trị nền tảng | Trạng thái hệ thống theo nhiệm vụ. | Không tự động có quyền đọc nội dung. | Không tự động. | Chỉ cấu hình theo vai trò; thay đổi phải được ghi lại và kiểm soát. |
| Quy trình lưu giữ/xóa có thẩm quyền | Theo công việc. | Chỉ metadata cần thiết. | Theo chính sách. | Chỉ thực thi retention hợp lệ, có bằng chứng. |

**Test quyền cần có negative case:** một người quản trị hạ tầng không được tự động xem nội dung hồ sơ nhạy cảm chỉ vì có quyền vào máy chủ. Người được duyệt đọc audit cũng không tự động có quyền export hàng triệu bản ghi.

### 13.2. Kiểm tra tính đầy đủ và toàn vẹn

Ngoài rò rỉ, test audit phải xác minh:

- Truy cập **được phép**, **bị từ chối**, **thay đổi quyền**, **xuất dữ liệu** và ngoại lệ khẩn cấp quan trọng đều tạo sự kiện theo chính sách.
- Event có ID duy nhất, actor/service ref, action, resource scope, outcome và policy version khi cần.
- Clock, ordering và retry được xử lý; duplicate do retry không bị nhầm với hành động mới.
- Vai trò nghiệp vụ không thể tùy ý sửa hoặc xóa lịch sử để che hành động.
- Hệ thống có xử lý khi audit sink ngừng hoạt động: fail-closed ở tác vụ đặc biệt nhạy cảm hoặc hàng đợi bền vững có kiểm soát khi chính sách cho phép; không âm thầm bỏ audit quan trọng.
- Audit về **truy vấn/export audit** cũng tồn tại, nhưng không tạo vòng lặp log vô hạn.

## 14. Xác minh retention, xóa và quyền của chủ thể dữ liệu

Việc không nhìn thấy log trên dashboard không chứng minh dữ liệu đã được xóa. Hệ thống có thể có index, replica, archive, file exported, data lake, backup và bản sao ở vendor.

### 14.1. Retention test theo kho

| Kho | Điều cần xác minh | Bằng chứng |
|---|---|---|
| Collector buffer/queue | Dữ liệu có bị giữ quá lâu khi downstream lỗi? | Cấu hình retry/TTL và kiểm tra test. |
| Log backend | Index và raw event có hết hạn đúng lớp retention? | Policy TTL, test event và kết quả truy vấn sau hạn. |
| Tracing backend | Span attributes có cùng quy tắc lọc, hạn giữ và quyền phù hợp? | Cấu hình + kết quả kiểm thử. |
| Metrics backend | Label cá nhân bị ngăn; dữ liệu cũ được xử lý ra sao? | Contract label và retention policy. |
| SIEM/archive | Bản sao phục vụ an ninh có căn cứ và hạn lưu riêng? | Hồ sơ retention, phân quyền và khả năng xóa. |
| Backup/snapshot | Thời hạn backup và xử lý restore có nhất quán với chính sách? | Lịch backup, chu kỳ xóa và kiểm thử restore có kiểm soát. |
| Export/ticket/alerts | File, screenshot hoặc excerpt có tạo bản sao ngoài kho chính? | Danh sách điểm nhận và quy tắc hết hạn/xóa. |

### 14.2. Xử lý yêu cầu của chủ thể dữ liệu

Khi có yêu cầu truy cập/xóa/hạn chế xử lý, tổ chức cần xác định:

1. Loại log nào chứa dữ liệu có thể liên kết tới chủ thể?
2. Có cần và được phép liên kết từ chủ thể sang `subject_ref` để tìm log không? Ai được thực hiện?
3. Có bản ghi audit nào phải được giữ theo nghĩa vụ áp dụng hoặc căn cứ hợp lệ khác? Phạm vi là gì?
4. Những kho, bên nhận và bản sao nào phải xử lý?
5. Việc xóa, giảm định danh, hạn chế truy cập hoặc giữ theo ngoại lệ được xác minh ra sao?
6. Có thể lưu bằng chứng thực hiện yêu cầu mà không ghi thêm dữ liệu nhạy cảm không?

Không được hứa xóa tuyệt đối mọi bản sao ngay lập tức khi điều kiện pháp lý hoặc kỹ thuật thực tế chưa được xác minh. **Retention, quyền chủ thể và nghĩa vụ giữ audit phải được xem xét đồng thời**, không áp dụng một quy tắc máy móc cho mọi loại log.

## 15. Kiểm tra tích hợp với bên thứ ba

Một số công cụ thu thập telemetry mặc định có thể nhận screenshot, full URL, exception context hoặc event attributes. Trước khi bật SDK hoặc chuyển log:

- Kiểm kê provider, khu vực xử lý, danh sách nơi nhận và quyền hỗ trợ từ phía nhà cung cấp.
- Kiểm tra **mẫu payload thực tế** trong môi trường test thay vì chỉ dựa vào tài liệu quảng cáo.
- Xác định các tùy chọn auto-capture, session replay, network breadcrumbs, log forwarding, crash attachment, profiling và sampling.
- Kiểm tra xử lý consent/điều kiện xử lý khi thích hợp; không gắn một ID cá nhân lâu dài chỉ để thuận tiện analytics.
- Xác minh thời hạn lưu, xóa, quyền xuất, chia sẻ/subprocessor và cách xử lý sự cố.
- Kiểm tra khi tích hợp bị vô hiệu hoặc người dùng rút một lựa chọn hợp lệ thì các dòng thu thập tương ứng có thật sự dừng hay không.
- Khi nâng cấp SDK, chạy test hồi quy vì mặc định thu thập và tên thuộc tính có thể thay đổi.

Một nhà cung cấp cam kết bảo mật dữ liệu không làm cho việc **thu thập dữ liệu dư** trở thành phù hợp. Tối thiểu hóa phải bắt đầu trước khi dữ liệu ra khỏi ứng dụng.

## 16. Thiết kế một pipeline kiểm thử end-to-end

```mermaid
sequenceDiagram
    participant T as Test runner
    participant App as Ứng dụng
    participant GW as Gateway/Proxy
    participant Col as Collector
    participant Sink as Log/Trace/Metric sinks
    participant Al as Alert
    T->>App: Gửi fixture với canary giả
    App->>GW: Tạo request HTTP trong staging
    GW-->>App: Response / error được kiểm soát
    App->>Col: Telemetry phát sinh
    GW->>Col: Access log phát sinh
    Col->>Sink: Dữ liệu đã lọc theo contract
    Sink->>Al: Alert giả lập nếu có
    T->>Sink: Truy vấn theo test_run_id/time window
    T->>Al: Kiểm tra notification sandbox
    Sink-->>T: Các event thuộc phạm vi test
    Al-->>T: Event alert thuộc phạm vi test
    Note over T: Assert sự kiện cần có + không có canary cấm
```

Đây là sơ đồ logic; trên hệ thống thật log có thể xuất phát từ nhiều thành phần khác nhau, và test runner cần truy vấn trực tiếp những sink đã được liệt kê. **Không dùng việc chỉ kiểm tra collector output để kết luận tất cả sink đều sạch**.

### 16.1. Các bước triển khai test

1. **Khóa phạm vi:** xác định endpoint, event types, sink, môi trường, quyền truy vấn và chủ sở hữu.
2. **Chuẩn bị dữ liệu:** sinh canary giả lập gắn `test_run_id` không định danh, bảo đảm không gửi sang production.
3. **Gây sự kiện:** kích hoạt thành công, lỗi validation, 401/403, 500 giả lập, timeout, retry, crash SDK khi phù hợp.
4. **Thu bằng chứng:** sau thời gian hệ thống xử lý bất đồng bộ, truy vấn dữ liệu trong cửa sổ test tại từng sink.
5. **Kiểm tra dương tính:** event nghiệp vụ/audit phải có, mã lỗi và correlation ID phải hợp lệ.
6. **Kiểm tra âm tính:** dữ liệu bị cấm không nằm ở trường tự do, raw payload, URL, alert hoặc export.
7. **Kiểm tra quyền:** tài khoản không được phép không thể xem/export bản ghi nhạy cảm.
8. **Kiểm tra vòng đời:** áp dụng TTL test, xóa, quan sát hậu kiểm hoặc ghi rõ phần backup chưa thể thử.
9. **Lưu bằng chứng tối thiểu:** report kết quả, config version, schema version, danh sách sink; không đính kèm secret thật.
10. **Đóng khoảng trống:** kết quả `NOT VERIFIED` phải có owner và hành động xác minh tiếp, không tự chuyển thành `PASS`.

### 16.2. Mẫu kết quả kiểm thử

```yaml
test_run:
  id: "privacy-log-test-2026-11-30-01"
  environment: "isolated-staging"
  scope:
    endpoint: "POST /login"
    events: ["auth.login_denied"]
    sinks: ["app_logs", "gateway_logs", "tracing", "metrics", "alerts"]
  fixture:
    synthetic_only: true
    canary_set: "privacy-log-v1"
  assertions:
    event_required: PASS
    application_log_no_canary: PASS
    gateway_log_no_canary: PASS
    tracing_no_canary: PASS
    metrics_no_sensitive_labels: PASS
    alert_no_canary: PASS
    raw_audit_access_control: NOT_VERIFIED
    retention_deletion: NOT_VERIFIED
  evidence:
    schema_version: 1
    collector_config_ref: "test-config-revision"
    screenshots_contain_sensitive_data: false
  open_items:
    - owner: "Security + Platform"
      action: "Xac minh quyen doc raw audit va TTL"
```

Đây là **mẫu báo cáo giả lập**, không phải kết quả một hệ thống thật đã chạy. Các trạng thái `PASS`, `FAIL`, `NOT_VERIFIED` phải đến từ phép kiểm tra đã định nghĩa, và report cần nêu rõ môi trường, giới hạn bằng chứng cùng phiên bản cấu hình.

## 17. Tiêu chí dừng triển khai và xử lý khi phát hiện rò rỉ

Khi test phát hiện canary ở nơi không được phép, không chỉ sửa regex rồi cho chạy tiếp. Trước hết xác định **điểm bắt đầu ghi, mọi sink đã nhận và thời gian tồn tại**, bởi dữ liệu có thể đã được sao chép.

Quy trình gợi ý:

1. **Xác nhận phát hiện:** phân biệt canary thật trong telemetry với chuỗi nằm trong chính tài liệu test hoặc code fixture; ghi event type và sink.
2. **Hạn chế phát tán:** tắt chế độ debug hoặc auto-capture gây rò rỉ, chặn luồng gửi tới sink không phù hợp khi an toàn vận hành.
3. **Đánh giá phạm vi:** truy tìm các chặng tiếp theo như collector, alert, export, archive và vendor; không xuất log nhạy cảm để “chứng minh” lỗi.
4. **Xem xét dữ liệu thật:** xác minh sự cố có chỉ xảy ra với test fixture hay có dữ liệu người dùng thật đã bị ghi. Nếu có, kích hoạt quy trình ứng phó sự cố và đánh giá nghĩa vụ thông báo theo luật/chính sách áp dụng.
5. **Giảm nguy cơ tiếp diễn:** sửa schema/nguồn phát, cấu hình collector, quyền và các tích hợp; nếu bí mật thật bị lộ, đánh giá việc thu hồi/đổi secret theo quy trình.
6. **Xử lý bản sao đã phát sinh:** phối hợp với chủ kho và vendor để giới hạn truy cập, xóa/giảm nhận dạng khi phù hợp, xem xét retention và nghĩa vụ giữ bằng chứng.
7. **Kiểm thử lại toàn tuyến:** dùng canary mới và xác nhận event cần thiết vẫn tồn tại, dữ liệu cấm không còn xuất hiện.
8. **Rút kinh nghiệm:** cập nhật contract, test CI, runbook, danh mục sink và review thay đổi.

**Release gate:** Với rò rỉ bí mật xác thực hoặc dữ liệu nhạy cảm ở sink ngoài phạm vi, nên chặn phát hành theo chính sách mức nghiêm trọng của tổ chức cho đến khi được khắc phục hoặc có quyết định xử lý rủi ro hợp lệ. Không gộp mọi phát hiện vào một “tỷ lệ cảnh báo” rồi chấp nhận rò rỉ nghiêm trọng chỉ vì tổng tỷ lệ nhỏ.

## 18. False positive, false negative và chất lượng phát hiện

Một detector dựa trên mẫu `email` có thể báo nhầm chuỗi nằm trong thông báo cấu hình, hoặc bỏ qua email đã mã hóa URL. Tương tự, secret scanner có thể không biết token của một hệ thống mới.

| Vấn đề | Ví dụ | Cách giảm |
|---|---|---|
| **False positive** | Chuỗi `email` là tên field kỹ thuật, không phải giá trị email. | Phân biệt key và value; dùng allowlist có lý do. |
| **False negative** | Địa chỉ email đã URL-encoded hoặc được serialize trong JSON nested. | Test nhiều dạng biểu diễn và nguồn phát, kiểm tra schema. |
| **Truncate** | Logger cắt chuỗi làm canary không khớp nguyên vẹn. | Tìm dấu đặc trưng/chunk có kiểm soát, kiểm tra các giá trị đã bị cắt. |
| **Hash/tokenization** | ID gốc biến thành mã ổn định, không khớp regex PII. | Đánh giá khả năng liên kết và quyền tra ngược; không coi mã là vô danh. |
| **Sampling** | Chỉ một phần trace được giữ. | Test với cấu hình thu phù hợp trong staging; hiểu xác suất bỏ sót. |
| **Không thấy sink** | Test runner không có quyền vào vendor logs. | Ghi `NOT_VERIFIED`, bổ sung bằng chứng/hợp tác nhà cung cấp. |
| **Test tự gây lộ** | Failure report đính kèm raw telemetry. | Report metadata đã che và giới hạn quyền. |

Nên kết hợp **schema-first logging, kiểm tra bằng test canary, kiểm thử quyền, phát hiện cấu hình lệch và review thủ công có kiểm soát**. Không có một regex hay một lần quét nào đảm bảo mọi đường rò rỉ đều được phát hiện.

## 19. Bằng chứng, trách nhiệm và điều kiện nghiệm thu

Một bài kiểm thử quyền riêng tư cần có người chịu trách nhiệm và hồ sơ đủ rõ để người khác kiểm chứng:

| Hạng mục | Câu hỏi nghiệm thu |
|---|---|
| **Policy / purpose** | Mỗi sự kiện có mục đích, field được phép và trường cấm rõ ràng chưa? |
| **Event contract** | Có schema phiên bản hóa và validation khi mở rộng field không? |
| **Coverage** | Đã liệt kê app/proxy/APM/metric/alert/audit/vendor và test từng nơi có mặt chưa? |
| **Test data** | Chỉ dùng canary giả, không tạo thêm dữ liệu thật trong CI/test report chứ? |
| **Evidence** | Có kết quả PASS/FAIL/NOT VERIFIED theo sink, môi trường và version không? |
| **Authorization** | Quyền xem/export log nhạy cảm và audit của audit đã kiểm thử chưa? |
| **Retention** | TTL, archive, backup và xử lý yêu cầu quyền chủ thể có bằng chứng phù hợp không? |
| **Regression** | CI và quy trình review có chạy lại khi thay schema, SDK, collector, vendor không? |
| **Incident response** | Có runbook, owner, cách xử lý bản sao và tiêu chí chặn release không? |
| **Review** | Security, engineering, privacy/data owner đã xác nhận phạm vi và khoảng trống chưa? |

Một tập tài liệu kiểm thử tối thiểu có thể gồm: sơ đồ dòng telemetry, catalog event, ma trận field–purpose, synthetic fixture, kết quả test tự động, kiểm tra IAM, retention matrix, danh sách ngoại lệ và quyết định phê duyệt. Bằng chứng phải **đủ kiểm chứng nhưng không trở thành kho chứa thông tin nhạy cảm mới**.

## 20. Tình huống thực hành

### Tình huống A — Unit test PASS nhưng gateway lưu query

Nhóm phát triển đã thử logger ứng dụng và xác nhận không có email trong log. Tuy nhiên reverse proxy lưu URL `/recover?email=...` vào access log.

**Hướng xử lý:** Mở rộng phạm vi test tới gateway, thay đổi API để tránh dữ liệu nhạy cảm trong URL khi có thể, cấu hình access log ghi route template/giảm query, kiểm tra collector và bản sao đã lưu. Test lại bằng canary qua HTTP request thật. Không kết luận PASS từ unit test đơn lẻ.

### Tình huống B — SDK crash báo lỗi có ảnh giấy tờ

Ứng dụng mobile gửi screenshot màn hình xác minh giấy tờ vào crash reporter. App log đã được redaction đầy đủ nhưng vendor vẫn giữ attachment.

**Hướng xử lý:** Kiểm tra cấu hình screenshot và attachment, tắt thu thập không cần thiết, thử crash giả trên màn hình có giấy tờ mẫu; xác minh payload tới vendor và retention/việc xóa dữ liệu đã nhận. Đánh giá rủi ro nếu từng có ảnh thật gửi đi.

### Tình huống C — Metrics ghi `user_id` để debug

Đội vận hành thêm `user_id` làm label trong metric lỗi API để biết ai bị lỗi nhiều nhất. Dữ liệu không hiển thị trên dashboard thông thường nhưng vẫn truy vấn được từ time-series backend.

**Hướng xử lý:** Chặn ID cá nhân trong metric labels, dùng chỉ số tổng hợp theo service/route/status, thiết kế luồng điều tra cấp người dùng riêng có quyền và retention khi thực sự cần. Test cả raw metric endpoint, không chỉ dashboard.

### Tình huống D — Audit đã có nhưng ai cũng đọc được

Hệ thống ghi actor/resource ref đầy đủ khi xem hồ sơ trẻ em. Toàn bộ nhân viên kỹ thuật có quyền tải CSV audit, kể cả những người không điều tra sự cố.

**Hướng xử lý:** Mô tả audit là dữ liệu có thể liên kết cá nhân, phân quyền raw audit, tách vai trò, kiểm soát export, ghi audit truy cập audit và test bằng tài khoản được/không được cấp quyền. Giữ sự kiện cần thiết nhưng thu hẹp người đọc.

### Tình huống E — Xóa log ứng dụng nhưng còn backup và ticket

Sau khi phát hiện một token giả trong application log, nhóm đã xóa bản ghi khỏi search dashboard. Một alert trước đó đã gửi nguyên excerpt đến ticket hỗ trợ và bản archive vẫn còn.

**Hướng xử lý:** Liệt kê đường sao chép từ nguồn tới các sink, xử lý bản sao và quyền tương ứng, cập nhật rule cảnh báo không nhúng secret và kiểm thử retention/export. Không coi việc tìm kiếm dashboard trả rỗng là bằng chứng xóa hoàn toàn.

### Tình huống F — Debug tạm thời không tự tắt

Để điều tra lỗi, nhóm bật logging chi tiết cho một endpoint trong 30 phút nhưng quên tắt sau nhiều ngày, làm tăng lượng dữ liệu nhạy cảm có thể được ghi.

**Hướng xử lý:** Cơ chế debug phải có phê duyệt, giới hạn đối tượng, TTL tự tắt, kiểm tra trường cấm cả khi debug, cảnh báo khi cấu hình quá hạn và test vận hành chứng minh quyền/TTL hoạt động.

## 21. Checklist triển khai

- [ ] Đã xác định loại log, trace, metric, alert, crash report, audit và mọi sink liên quan.
- [ ] Có catalog sự kiện với purpose, owner, schema cho phép và dữ liệu bị cấm.
- [ ] Không serialize request/response/header, user object, exception hoặc payload nhạy cảm theo mặc định.
- [ ] Giá trị secret xác thực không xuất hiện ở mọi chế độ logging, kể cả debug.
- [ ] Các mã định danh trong audit được phân tích khả năng liên kết và bảo vệ theo quyền/TTL.
- [ ] Canaries hoàn toàn giả lập, không dùng PII, hồ sơ trẻ em hay bí mật thật.
- [ ] Có cả positive assertion (event cần thiết) và negative assertion (không có dữ liệu cấm).
- [ ] Unit/contract/integration/E2E test đã kiểm tra nguồn, collector và sink thực tế.
- [ ] Đã kiểm tra URL/query/header, JSON nested, exception, trace baggage, metric labels, crash attachment.
- [ ] Đã kiểm tra gateway, SDK, nhà cung cấp và các kênh alert/export/support.
- [ ] Quyền đọc/export raw log và audit có negative test, có audit người truy vấn.
- [ ] Log, trace, metric, SIEM, archive, cache, queue và backup có retention/xóa phù hợp.
- [ ] Các khoảng trống được đánh dấu `NOT_VERIFIED`, không tự động chuyển thành PASS.
- [ ] CI và review cấu hình chặn rò rỉ khi thay schema, instrumentation, SDK hoặc vendor.
- [ ] Có tiêu chí dừng release và quy trình xử lý sự cố khi phát hiện rò rỉ.
- [ ] Bằng chứng kiểm thử không chứa raw PII/secret hoặc tạo điểm chia sẻ mới.

## 22. Ghi nhớ cốt lõi

**Kiểm thử log và dữ liệu nhạy cảm là kiểm chứng toàn bộ vòng đời telemetry**, từ lúc dữ liệu được đưa vào request, phát thành sự kiện, di chuyển qua collector, đến khi xuất hiện ở dashboard, cảnh báo, đối tác và được xóa. Kiểm thử tốt phải chứng minh **điều gì cần ghi vẫn được ghi**, **điều gì không được ghi thực sự không có ở mọi sink phù hợp**, **người không có quyền không xem được**, và **dữ liệu không tồn tại quá thời hạn có căn cứ**.

Nếu chỉ đặt câu hỏi “logger đã che email chưa?” thì còn thiếu. Cần hỏi đầy đủ hơn: **“Email, token, nội dung nhạy cảm hoặc mã định danh có thể xuất hiện ở điểm nào trong cả luồng vận hành, ai được xem, bản sao tồn tại bao lâu và bằng chứng nào chứng minh các chốt bảo vệ đang hoạt động?”**

### Tài liệu định hướng tìm hiểu thêm

- **OWASP Logging Cheat Sheet:** hướng dẫn nội dung log, sự kiện bảo mật, kiểm soát dữ liệu nhạy cảm và vận hành nhật ký.
- **OWASP Application Security Verification Standard (ASVS):** các yêu cầu xác minh liên quan logging, bảo vệ dữ liệu và quyền truy cập.
- **NIST SP 800-53 — Audit and Accountability (AU), Access Control (AC), System and Information Integrity (SI):** nguồn tham khảo về kiểm soát audit, quyền và giám sát.
- **OpenTelemetry Documentation:** hướng dẫn cấu trúc telemetry, instrumentation, attribute, collector và exporter; khi triển khai cần kiểm tra phiên bản đang dùng.
- **NIST Privacy Framework:** gợi ý tích hợp quản trị rủi ro quyền riêng tư với quy trình kỹ thuật và trách nhiệm tổ chức.

Các tài liệu kỹ thuật hỗ trợ thiết kế kiểm thử. Điều kiện về thu thập, thời hạn lưu, quyền của chủ thể, xử lý sự cố và nghĩa vụ thông báo cần được đánh giá theo **pháp luật áp dụng, mục đích và chính sách thực tế của tổ chức**.
