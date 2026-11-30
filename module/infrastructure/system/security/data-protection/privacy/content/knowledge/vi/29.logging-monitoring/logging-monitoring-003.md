# Masking identifier trong log

> **Chương:** Nhật ký và giám sát  
> **Học phần:** SECURITY_DATA_PROTECTION_PRIVACY — bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân: xác định mục đích, giảm thu thập, thông báo minh bạch, thực hiện quyền của chủ thể dữ liệu, Privacy by Design, chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Nhận diện các **identifier** (mã định danh) trong application log, audit log, trace, metrics, log truy cập và log của bên thứ ba.
2. Phân biệt **không ghi log**, **masking/redaction**, **token hóa**, **bút danh hóa bằng HMAC** và **ẩn danh hóa thực sự**; chọn cách phù hợp cho mục tiêu vận hành.
3. Thiết kế log có cấu trúc theo danh sách trường cho phép, bảo vệ dữ liệu từ lúc phát sinh đến khi xóa.
4. Giữ khả năng điều tra sự cố, đối soát và truy vết yêu cầu mà không thu thập tràn lan dữ liệu cá nhân.
5. Kiểm thử để phát hiện identifier bị lộ qua thông điệp tự do, exception, URL, header, metadata của trace và các đường xuất log.

## 1. Vấn đề: nhật ký có thể trở thành kho dữ liệu cá nhân thứ hai

Để chẩn đoán một lỗi, lập trình viên có thể ghi:

~~~text
Login failed for email=mai.nguyen@example.test, userId=938127,
ip=203.0.113.42, url=/login?email=mai.nguyen%40example.test
~~~

Dòng log này có ích cho việc tra cứu nhưng tiết lộ email, mã tài khoản, địa chỉ IP và nội dung URL. Khi log được gửi tới bộ tập trung, nền tảng giám sát, dashboard, công cụ cảnh báo hoặc nhà cung cấp dịch vụ, dữ liệu có thể tiếp tục bị sao chép, lập chỉ mục và giữ lâu hơn cơ sở dữ liệu nghiệp vụ.

**Masking identifier trong log** là biện pháp giảm khả năng nhận diện cá nhân hoặc lộ mã định danh nhạy cảm qua nhật ký. Điểm bắt đầu đúng là **xem lại dữ liệu nào thực sự phải ghi**. Nếu một trường không cần cho mục đích giám sát, hãy bỏ trường đó thay vì ghi rồi mới che.

Trong chương **Nhật ký và giám sát**, yêu cầu vừa đủ là: biết sự kiện gì xảy ra, ở thành phần nào, lúc nào, kết quả ra sao và cách liên hệ các sự kiện kỹ thuật khi cần; đồng thời chỉ dùng thông tin nhận diện cá nhân nếu đã có mục đích cụ thể, quyền truy cập và thời hạn lưu phù hợp.

### 1.1. Identifier nào cần chú ý?

Một identifier là giá trị có thể xác định, phân biệt hoặc liên kết bản ghi với một người, thiết bị, phiên hoặc tài khoản. Giá trị không hiển thị tên thật vẫn có thể trở thành **dữ liệu cá nhân** nếu tổ chức kết hợp được với bảng ánh xạ hay các thông tin khác.

| Nhóm | Ví dụ | Rủi ro trong log | Hướng xử lý mặc định |
| --- | --- | --- | --- |
| Định danh trực tiếp | Họ tên, email, số điện thoại, số giấy tờ tùy thân, số hộ chiếu | Chỉ một dòng log có thể nhận diện một người | **Không ghi** nếu không cần; nếu cần hiển thị, che theo ngữ cảnh và giới hạn người xem |
| Định danh tài khoản | `userId`, `customerId`, `employeeId`, mã hồ sơ | Liên kết lịch sử hành vi với cá nhân qua các hệ thống | Dùng mã bút danh có khóa theo phạm vi; cân nhắc bỏ hẳn nếu chỉ cần kiểm đếm |
| Định danh thiết bị, mạng | IP, cookie ID, advertising ID, device ID, fingerprint | Theo dõi thiết bị, vị trí gần đúng và hành vi | Chỉ ghi thông tin mạng/thiết bị cần cho an ninh; giảm độ chi tiết hoặc token hóa theo chính sách |
| Định danh phiên, giao dịch | Session ID, reset token, magic link, mã giao dịch, URL có token | Bị lợi dụng để truy cập, liên kết nhiều phiên hoặc lộ bí mật | Không ghi token xác thực; giao dịch chỉ ghi mã tham chiếu an toàn khi thật sự cần |
| Bí mật xác thực | Mật khẩu, API key, Bearer token, cookie phiên, private key | Có thể bị dùng để chiếm quyền ngay lập tức | **Redact hoàn toàn trước khi ghi**; không chỉ che vài ký tự |
| Dữ liệu gián tiếp trong nội dung | Địa chỉ giao hàng, free-text, stack trace chứa payload, thông tin trong query string | Định danh bị lộ dù không có trường `userId` rõ ràng | Không log payload mặc định; kiểm soát exception, URL, header, metadata tự động |

Lưu ý: chuỗi `requestId` sinh ngẫu nhiên để lần theo **một yêu cầu** thường hữu ích hơn nhiều so với việc ghi email hay số điện thoại. Tuy nhiên, nếu ghép được `requestId` với dữ liệu nhận diện qua hệ thống khác, nó vẫn cần quản trị truy cập và vòng đời phù hợp.

## 2. Phân biệt các kỹ thuật bảo vệ identifier

Không nên dùng từ “masking” để chỉ mọi biến đổi dữ liệu. Mỗi cách tạo ra mức bảo vệ và khả năng vận hành khác nhau.

| Kỹ thuật | Minh họa trên giá trị giả lập | Có khôi phục/liên kết được không? | Khi nên dùng |
| --- | --- | --- | --- |
| **Không ghi (data minimization)** | Không có trường `email` | Không có dữ liệu gốc trong log | Mặc định ưu tiên cho identifier không cần thiết |
| **Redaction** | `"authorization": "[REDACTED]"` | Không thể khôi phục từ trường đã redact | Token xác thực, cookie phiên, mật khẩu, bí mật truy cập |
| **Masking một phần** | `"email": "m***@e***.test"` | Có thể còn nhận diện khi kết hợp thông tin khác | Màn hình hỗ trợ có lý do cần xác minh một phần giá trị |
| **Token hóa có bảng ánh xạ** | `"subjectRef": "sub_tok_7K..."` | Bên có quyền truy cập kho ánh xạ có thể khôi phục hoặc tra cứu | Cần nối sự kiện với danh tính nhưng muốn cách ly định danh gốc |
| **Bút danh hóa bằng HMAC** | `"subjectRef": "sub_hmac_v3_5c..."` | Có thể liên kết sự kiện cùng phạm vi/khóa; người giữ khóa có thể tính lại giá trị từ ứng viên | Cần nhóm sự kiện theo cùng chủ thể mà không ghi `userId` gốc |
| **Ẩn danh hóa tổng hợp** | `"loginFailureCount": 27` | Chỉ khi không còn khả năng nhận diện hợp lý từ dữ liệu và bối cảnh | Dashboard tổng hợp, thống kê xu hướng |

**Masking một phần không đồng nghĩa ẩn danh hóa.** Email dạng `m***@e***.test` có thể vẫn đủ để người có kiến thức nền nhận diện người dùng. Một `userId` đã băm, token hóa hoặc HMAC cũng có thể còn là dữ liệu cá nhân nếu vẫn có thể liên kết với người thật.

### 2.1. Không ghi, redact hay che một phần?

Chọn mức bảo vệ theo mục đích:

- **Mục tiêu chỉ là đếm lỗi:** ghi `errorCode`, `service`, `timestamp`, `status`, số đếm; không ghi identifier.
- **Mục tiêu lần theo một yêu cầu giữa nhiều dịch vụ:** dùng `requestId`/`traceId` được sinh an toàn; không cần email.
- **Mục tiêu xem nhiều sự kiện thuộc cùng một chủ thể trong thời gian giới hạn:** cân nhắc `subjectRef` được bút danh hóa bằng khóa/không gian tên riêng, lưu ngắn hạn, cấp quyền tra cứu có kiểm soát.
- **Mục tiêu hỗ trợ xác minh cho người dùng:** có thể hiển thị một phần thông tin trên giao diện có phân quyền; **không suy ra rằng cần lưu phần thông tin đó trong mọi log**.
- **Mục tiêu điều tra gian lận/an ninh có yêu cầu cụ thể:** có thể cần dữ liệu chi tiết hơn ở một kho giám sát chuyên dụng với quyền, mục đích, thời hạn và kiểm toán chặt hơn; tránh đổ chung vào log ứng dụng phổ thông.

### 2.2. Vì sao không nên dùng `SHA-256(email)` trực tiếp?

Email, số điện thoại, mã định danh có định dạng dễ đoán hoặc các giá trị thuộc không gian nhỏ có thể bị thử theo từ điển. Nếu log công khai một hash thông thường của email, kẻ tấn công có thể băm danh sách email dự đoán rồi đối chiếu. Hash không có khóa cũng tạo cùng một kết quả tại nhiều hệ thống, làm tăng khả năng liên kết ngoài ý muốn.

**HMAC** với khóa bí mật do tổ chức quản lý phù hợp hơn khi thực sự cần một giá trị liên kết có tính xác định:

~~~text
subjectRef = HMAC-SHA256(secret_key, purpose || tenant_scope || canonical_identifier)
~~~

Trong đó `purpose` và `tenant_scope` là ngữ cảnh phân tách nhằm tránh dùng chung token giữa các mục đích hoặc tenant; cần quy định rõ cách chuẩn hóa identifier trước khi tính. Chỉ hệ thống có quyền dùng khóa mới tính được cùng giá trị từ một ứng viên. HMAC **không tự biến dữ liệu thành vô danh**: cùng token vẫn liên kết được các hoạt động trong phạm vi của nó, và tổ chức có khóa vẫn có thể nhận ra cá nhân.

Khóa HMAC nên do KMS hoặc hệ thống quản lý bí mật được chấp thuận kiểm soát. Không viết khóa vào source, không đưa vào log, không dùng chung khóa với chữ ký JWT hoặc các mục đích mật mã khác. Định nghĩa phiên bản khóa, phạm vi áp dụng và kế hoạch luân chuyển; khi đổi khóa, khả năng liên kết dữ liệu cũ với mới sẽ thay đổi, cần cân nhắc từ đầu.

## 3. Thiết kế log có cấu trúc theo Privacy by Design

**Privacy by Design** yêu cầu giảm rủi ro từ lúc thiết kế schema nhật ký. Cách hiệu quả là chỉ đưa vào log các trường đã được phê duyệt và tạo trường bút danh ngay tại điểm phát sinh sự kiện.

### 3.1. Schema gợi ý

Một sự kiện vận hành an toàn có thể gồm:

| Trường | Vai trò | Lưu ý |
| --- | --- | --- |
| `timestamp` | Xác định thứ tự sự kiện | Tránh làm lộ dữ liệu cá nhân qua nội dung trường |
| `eventName` | Tên sự kiện chuẩn hóa, ví dụ `profile.update` | Dùng mã sự kiện định nghĩa trước, không ghép dữ liệu người dùng vào tên |
| `severity` | `INFO`, `WARN`, `ERROR` | Giữ nhất quán để dễ phân tích |
| `service`, `environment` | Thành phần và môi trường phát sinh | Không đặt secret vào tên môi trường hoặc nhãn |
| `requestId`/`traceId` | Theo dõi luồng xử lý | Sinh ngẫu nhiên, quản lý cách truyền và validation; không dùng session token thay thế |
| `result`, `errorCode` | Kết quả, phân loại lỗi | Dùng mã lỗi cố định, tránh message chứa request body |
| `subjectRef` (tùy chọn) | Nối các sự kiện của cùng đối tượng khi có nhu cầu chính đáng | HMAC/token với phạm vi và khóa được bảo vệ; không cho phép mọi dashboard mặc nhiên xem |
| `durationMs` | Đo hiệu năng | Dùng số liệu, không gắn trực tiếp thông tin nhận diện cá nhân |

**Ví dụ không nên ghi** (giá trị dưới đây hoàn toàn là dữ liệu giả lập):

~~~json
{
  "level": "ERROR",
  "message": "Login failed for mai.nguyen@example.test",
  "userId": "938127",
  "phone": "0901234567",
  "ip": "203.0.113.42",
  "url": "/login?email=mai.nguyen%40example.test",
  "authorization": "Bearer eyJ...example..."
}
~~~

**Ví dụ thay thế cho log ứng dụng phổ thông:**

~~~json
{
  "timestamp": "2026-11-30T03:00:00Z",
  "severity": "WARN",
  "eventName": "auth.login",
  "service": "identity-api",
  "environment": "production",
  "requestId": "ab3bf0b9-902f-4dfa-89fb-6a8c6f99bb0a",
  "result": "denied",
  "errorCode": "AUTH_INVALID_CREDENTIALS"
}
~~~

Nếu thật sự phải liên kết các sự kiện theo chủ thể, thêm `subjectRef` theo chính sách riêng và hạn chế những người có thể tra cứu; không tự động thêm vào mọi dòng log. Với trường hợp **đăng nhập thất bại trước khi xác thực**, identifier nhập vào là dữ liệu chưa đáng tin; tránh tự ý tạo nhật ký theo email nhập sai vì có thể giúp theo dõi bên thứ ba hoặc làm lộ tài khoản.

### 3.2. Chọn đúng vị trí xử lý

~~~mermaid
flowchart LR
    A["HTTP / Event / Job"] --> B["Xử lý nghiệp vụ"]
    B --> C["Tạo log có cấu trúc<br/>theo allowlist"]
    C --> D["Bộ lọc an toàn<br/>độc lập"]
    D --> E["Collector / Queue"]
    E --> F["Lưu trữ / Index"]
    F --> G["Dashboard / Alert"]
    F --> H["Xuất báo cáo / Chia sẻ"]
~~~

Nên loại bỏ identifier **ngay khi tạo log** để giảm số nơi từng thấy bản rõ. Bộ lọc tại logging SDK hoặc collector là **lớp phòng vệ bổ sung** cho dữ liệu lọt qua từ thư viện/framework hoặc quy trình cũ. Chỉ làm masking sau khi index vào hệ thống tập trung là quá muộn: bản rõ đã được tiếp nhận, lưu và có thể sao chép.

Các nguồn phát sinh log cần cùng áp dụng chính sách: ứng dụng, reverse proxy, gateway, worker, message broker, database audit, hệ thống truy vết phân tán, agent giám sát và SDK của nhà cung cấp. Một cấu hình `logger.info` an toàn không bảo đảm access log của web server hay APM cũng an toàn.

## 4. Ví dụ triển khai: tạo sự kiện theo danh sách trường cho phép

Ví dụ TypeScript/Node.js dưới đây minh họa cách không đưa giá trị gốc vào logger. Hàm nhận khóa HMAC đã được cấp theo cơ chế quản lý bí mật của môi trường thực tế. Tên người dùng, email và dữ liệu request không được truyền trực tiếp vào object log.

~~~typescript
import { createHmac, randomUUID } from "node:crypto";

type Outcome = "success" | "denied";

type SafeAuditEvent = {
  timestamp: string;
  severity: "INFO" | "WARN";
  eventName: "profile.update";
  requestId: string;
  result: Outcome;
  subjectRef: string;
};

// Key phải đến từ hệ thống quản lý bí mật/KMS và chỉ được dùng cho mục đích này.
// Quy trình chuẩn hóa userId phải được quy định thống nhất ở các dịch vụ.
function makeSubjectRef(userId: string, hmacKey: Buffer): string {
  const digest = createHmac("sha256", hmacKey)
    .update("privacy-log-subject:v3\u0000", "utf8")
    .update(userId, "utf8")
    .digest("hex");

  // Minh họa mã tham chiếu 128 bit từ HMAC; không dùng chuỗi gốc.
  return `sub_hmac_v3_${digest.slice(0, 32)}`;
}

function createProfileAuditEvent(
  userId: string,
  hmacKey: Buffer,
  result: Outcome
): SafeAuditEvent {
  return {
    timestamp: new Date().toISOString(),
    severity: result === "success" ? "INFO" : "WARN",
    eventName: "profile.update",
    requestId: randomUUID(),
    result,
    subjectRef: makeSubjectRef(userId, hmacKey),
  };
}

// Ví dụ sử dụng:
// const event = createProfileAuditEvent(userId, scopedHmacKey, "success");
// structuredLogger.info(event); // logger chỉ được nhận object đã qua allowlist
~~~

**Giới hạn và điều kiện để dùng mẫu này:**

1. Đoạn mã chỉ minh họa cấu trúc sự kiện, **chưa phải giải pháp quản lý khóa hoặc audit hoàn chỉnh**. Với nhiều dịch vụ, `requestId` nên được tạo tại ranh giới đầu vào đáng tin và truyền xuyên suốt yêu cầu; không sinh lại ở mỗi bước nếu mục tiêu là theo dõi cùng một request.
2. Mã `subjectRef` là bút danh cố định trong một phạm vi, có thể dùng để liên kết hành vi; chỉ tạo khi cần, có quyền kiểm soát và thời hạn lưu. Việc rút gọn HMAC cần chọn độ dài đủ để hạn chế va chạm theo quy mô hệ thống.
3. Cách chuẩn hóa `userId`, prefix mục đích, tenant và phiên bản khóa phải được thống nhất; nếu mã định danh có thể trùng giữa tenant, đưa tenant vào miền HMAC theo cách có cấu trúc, không nối chuỗi mơ hồ.
4. Tránh truyền trực tiếp object `request`, `response`, `user`, `headers` hoặc exception đầy đủ vào logger. Không cho phép SDK tự serialize các trường không thuộc allowlist.
5. Kiểm thử toàn bộ đường log thực tế, bao gồm tầng logger, transport, formatter, collector và công cụ xem log. Cấu hình thực tế có thể cần bộ lọc an toàn độc lập ngay cả khi ứng dụng đã chuẩn hóa trường.

### 4.1. Vì sao allowlist an toàn hơn chỉ dùng regex?

Giả sử bộ lọc thay chuỗi trông giống email bằng `[MASKED]`. Nó có thể bỏ sót email được URL-encode, viết hoa khác quy tắc, nằm trong JSON lồng nhau, trong exception đã escape hoặc được chia thành nhiều đoạn. Tương tự, số điện thoại có nhiều định dạng và identifier nội bộ có thể không giống dữ liệu công khai.

Chính sách tốt hơn là:

1. **Chỉ cho phép** log các trường, kiểu dữ liệu và mã sự kiện đã định nghĩa.
2. Không cho phép message tự do chứa nội dung đến từ người dùng; dùng template cố định và mã lỗi.
3. Redact những trường cấm theo tên trường/nguồn dữ liệu tại điểm phát sinh và collector.
4. Dùng nhận diện theo mẫu (regex, DLP scanner) như lớp kiểm thử, giám sát để phát hiện rò rỉ, không xem là biện pháp duy nhất.
5. Mặc định từ chối trường lạ thay vì tự serialize rồi hy vọng regex sẽ phát hiện.

## 5. Những đường rò rỉ phổ biến

### 5.1. URL, query string và đường dẫn động

Đường dẫn `/users/938127/orders` hoặc URL `/search?email=mai%40example.test` có thể lọt vào access log, trace span, APM, metric label hoặc reverse proxy. Ngay cả khi ứng dụng không ghi email, hệ thống mạng vẫn có thể tự thu thập `http.target`, `url.full`, header hoặc body.

Ưu tiên log **route template** như `/users/{userId}/orders`, `http.method`, `statusCode`, thời gian đáp ứng và requestId. Tránh ghi raw URL và query string. Dữ liệu nhạy cảm không nên đặt trong query string ngay từ thiết kế API, vì URL còn có thể xuất hiện ở lịch sử trình duyệt hoặc các hệ thống trung gian.

### 5.2. Headers, cookies và token xác thực

Không ghi `Authorization`, `Cookie`, `Set-Cookie`, API key, secret, OTP, reset token hoặc session ID. Khi debug lỗi xác thực, dùng `errorCode` và thông tin trạng thái được phép thay vì in token để so sánh. Che kiểu `eyJ...abc` vẫn có thể để lộ dấu vết hoặc một phần bí mật; đối với credential, **redact toàn bộ** là mặc định.

### 5.3. Exception, stack trace và payload

Các thao tác như `logger.error(err)` có thể khiến thư viện ghi lại request body, câu truy vấn SQL có literal, dữ liệu biểu mẫu, tham số URL hoặc thông tin người dùng. Nên chuẩn hóa sự kiện lỗi thành `errorClass`, `errorCode`, vị trí mã nguồn và traceId; nếu cần stack trace, kiểm tra cơ chế sanitize và quyền truy cập trước khi chuyển tiếp.

Không ghi nguyên yêu cầu HTTP, đối tượng domain, payload thất bại, raw SQL có dữ liệu khách hàng hoặc ảnh/tệp đính kèm vào log vận hành. Với lỗi chỉ có thể tái hiện bằng dữ liệu cụ thể, hãy dùng môi trường kiểm thử và dữ liệu giả hoặc cơ chế điều tra đặc biệt được phê duyệt.

### 5.4. Trace, metrics, alert và công cụ bên thứ ba

Một trace có thể chứa `span attributes`, `baggage`, tên operation hoặc message sự kiện. Metrics có thể bị gắn `userId` vào label, làm vừa lộ danh tính vừa tăng số lượng chuỗi thời gian. Alert gửi qua email/chat có thể sao chép bản rõ đến người không được cấp quyền xem log gốc.

Chỉ đưa các nhãn tổng quát như route template, service và loại lỗi vào metrics; tránh identifier có số lượng giá trị lớn. Kiểm tra pipeline của OpenTelemetry/APM hoặc công cụ tương đương, chính sách export, quyền bên nhận và nội dung alert. Chụp màn hình dashboard, gửi log cho nhà cung cấp và tải CSV cũng là hoạt động **chia sẻ dữ liệu** cần kiểm soát.

## 6. Vận hành log đã che identifier trong toàn bộ vòng đời dữ liệu

Masking chỉ giải quyết một phần rủi ro. Log sau khi bút danh hóa vẫn có thể cho thấy lịch sử truy cập, hành vi đăng nhập hoặc trạng thái sức khỏe/tài chính nếu event và bối cảnh tiết lộ nội dung đó. Cần quản trị cả hệ thống log theo mục đích và vòng đời dữ liệu cá nhân.

| Giai đoạn | Câu hỏi cần giải quyết | Kiểm soát khuyến nghị |
| --- | --- | --- |
| **Xác định mục đích** | Cần sự kiện này để vận hành, kiểm toán hay an ninh? Có cách đạt mục tiêu bằng số liệu tổng hợp không? | Danh mục sự kiện và trường được phê duyệt; chỉ thu đúng mức cần thiết |
| **Thông báo minh bạch** | Người dùng có được giải thích phù hợp về việc xử lý dữ liệu phục vụ bảo mật, vận hành hay giám sát không? | Phối hợp chính sách quyền riêng tư, tài liệu nội bộ và căn cứ xử lý áp dụng |
| **Phát sinh và truyền log** | Trường nhạy cảm có bị đưa vào log trước khi sanitize không? Kết nối tới collector có được bảo vệ không? | Allowlist ở nguồn, bộ lọc bổ sung, kênh mã hóa và xác thực dịch vụ |
| **Lưu và phân tích** | Ai được tìm kiếm theo `subjectRef`, xuất dữ liệu và truy vấn diện rộng? | RBAC/ABAC, quyền tối thiểu, kiểm toán truy cập, bảo vệ khóa, mã hóa khi lưu |
| **Chia sẻ** | Nhà cung cấp APM/SIEM hoặc đội hỗ trợ thực sự cần những trường nào? | Giảm dữ liệu trước export, phân quyền, thỏa thuận và giới hạn mục đích |
| **Lưu giữ** | Có cần giữ toàn bộ log trong một năm hay chỉ 30 ngày cho mục tiêu cụ thể? | Phân loại log, thời hạn phù hợp mục đích/nghĩa vụ, tự động xóa/rotate và kiểm soát bản sao |
| **Quyền chủ thể dữ liệu** | Có xác định được dữ liệu liên quan khi có yêu cầu hợp lệ không? | Quy trình tra cứu bút danh có kiểm soát, phân biệt dữ liệu còn cần giữ theo nghĩa vụ |
| **Xóa và kết thúc vòng đời** | Log, index, archive, backup và dữ liệu chia sẻ đã hết hạn xử lý thế nào? | TTL, xóa theo vòng đời, chính sách backup, xử lý sự kiện sau restore và kiểm tra xóa |
| **Đánh giá tác động quyền riêng tư** | Khả năng liên kết hành vi, re-identification và lộ dữ liệu qua công cụ giám sát còn lại ra sao? | Ghi nhận luồng dữ liệu, rủi ro, biện pháp giảm thiểu và quyết định chấp nhận |

**Thời hạn lưu log không nên được quyết định chỉ bởi khả năng lưu trữ rẻ.** Log ứng dụng, log an ninh, audit log có thể có mục đích và thời hạn khác nhau. Nếu luật hoặc nghĩa vụ kiểm toán yêu cầu giữ một số log, quy trình thực hiện quyền xóa phải nhận diện những ngoại lệ hợp lệ thay vì hứa hẹn xóa ngay tất cả dữ liệu trong mọi hoàn cảnh.

### 6.1. Tổ chức điều tra khi cần nhận diện một chủ thể

Trong đa số sự cố kỹ thuật, `requestId` đủ để tìm chuỗi sự kiện. Với sự cố cần nối nhiều lần tương tác của cùng tài khoản, `subjectRef` có thể được dùng sau khi ghi nhận lý do chính đáng. Trường hợp phải chuyển từ `subjectRef` về danh tính người dùng, hoạt động ánh xạ hoặc tính lại HMAC cần được giới hạn theo vai trò, có cấp quyền và kiểm toán.

Không biến khóa HMAC thành “mật khẩu chung” cho mọi nhân viên muốn tra cứu. Người xem dashboard thường chỉ cần xem các mã bút danh; dịch vụ có quyền tính lại token hoặc kho ánh xạ cần nằm trong ranh giới bảo vệ cao hơn. Khi xây dựng dashboard, hạn chế truy vấn tùy ý có thể suy ra hành vi riêng tư chỉ bằng cách nối các token.

### 6.2. Đánh đổi giữa truy vết và quyền riêng tư

| Lựa chọn | Lợi ích vận hành | Rủi ro và cách bù đắp |
| --- | --- | --- |
| Không ghi identifier | Giảm mạnh dữ liệu có thể nhận diện, đơn giản hóa lưu giữ | Khó truy tìm sự kiện của một người; dùng requestId, traceId hoặc điều tra theo khoảng thời gian |
| Masking một phần | Hữu ích khi cần xác minh bằng mắt | Có thể suy ra danh tính; giới hạn phạm vi hiển thị, không xem là vô danh |
| HMAC ổn định theo người dùng | Dễ nối sự kiện cùng chủ thể | Tạo hồ sơ hành vi qua thời gian; phân tách khóa/phạm vi, thời hạn và quyền tra cứu |
| Token có kho ánh xạ | Có thể tra cứu ngược theo quy trình có quyền | Kho ánh xạ trở thành tài sản nhạy cảm; mã hóa, phân quyền và kiểm toán nghiêm ngặt |
| Log an ninh chi tiết trong kho tách biệt | Hỗ trợ điều tra hành vi đáng ngờ | Cần mục đích rõ, giới hạn người xem, lưu giữ riêng, rà soát định kỳ |

## 7. Kiểm thử masking và giám sát dữ liệu rò rỉ

Không chỉ kiểm tra hàm `maskEmail()`. Cần chứng minh **đầu ra thực tế** của hệ thống log không còn chứa giá trị bị cấm trên từng đường truyền và nơi lưu.

### 7.1. Ma trận kiểm thử

| Tình huống | Dữ liệu thử nghiệm | Kỳ vọng |
| --- | --- | --- |
| Đăng nhập thất bại | Email, số điện thoại giả lập, mật khẩu giả lập | Không có email, số điện thoại, mật khẩu hay token trong log ứng dụng, proxy và APM |
| API bị lỗi validation | JSON lồng nhau chứa `customerId`, `address`, `notes` | Chỉ có mã lỗi và tên trường được phê duyệt, không có giá trị người dùng |
| Exception từ thư viện | Error object có URL, header, query string | Sanitizer lọc cả message/metadata hoặc từ chối ghi toàn bộ object |
| Truy vấn theo user | ID tài khoản xuất hiện trong route | Chỉ có route template và requestId, không có ID trên URL log |
| Truy vết nhiều dịch vụ | Cùng request đi qua gateway, worker và API | requestId nhất quán; không truyền token/PII qua trace baggage |
| HMAC theo mục đích | Cùng ID ở hai phạm vi hoặc phiên bản khóa khác nhau | Token khác nhau khi chính sách yêu cầu cách ly; cùng phạm vi có kết quả đúng dự kiến |
| Luân chuyển khóa | HMAC khóa cũ và khóa mới | Không hỏng khả năng điều tra được phê duyệt; lịch sử token được xử lý theo chính sách |
| Export và cảnh báo | Cảnh báo lỗi, file CSV, gửi sự kiện tới nhà cung cấp | Không tái đưa identifier gốc vào thông báo hoặc nơi chia sẻ |
| Lưu giữ và khôi phục | TTL của index, object archive, restore từ backup | Log hết hạn được xử lý đúng chính sách và không bị tái xuất hiện ngoài dự kiến |

### 7.2. Cách tổ chức test thực tế

Sử dụng **sentinel values** không thuộc người dùng thật, ví dụ `privacy.test.user@example.test`, `PII_CANARY_PHONE_001`, `SECRET_CANARY_TOKEN_001`. Tạo các tình huống API, request lỗi, tác vụ nền và event để bảo đảm dữ liệu đó đi qua những con đường có thể bị ghi log.

Sau đó kiểm tra bản ghi **đã đi qua collector, index và alert**, chứ không chỉ output của logger trong unit test. Tìm cả dạng raw, URL-encoded, escape JSON và các dạng biến đổi thường gặp. Cần xác nhận canary bị loại bỏ hoặc xử lý đúng chính sách; **không** đưa dữ liệu cá nhân thật hay secret thật vào hệ thống test.

Với HMAC, dùng khóa thử nghiệm riêng và các vector kiểm thử cố định cho tính ổn định; không kiểm tra tính “an toàn” chỉ bằng việc output trông khó đọc. Kiểm thử phân quyền truy cập index, dashboard, API tra cứu, khóa HMAC và quyền export cũng là phần thiết yếu.

### 7.3. Theo dõi sau triển khai

Những tín hiệu vận hành đáng theo dõi gồm:

- Số lượng hoặc tỷ lệ sự kiện bị chặn do chứa trường ngoài allowlist.
- Phát hiện dấu hiệu identifier, credential hoặc dữ liệu bất thường trong luồng log đã lọc bằng công cụ DLP phù hợp.
- Thay đổi schema từ SDK, gateway, APM, thư viện logger hoặc bản phát hành mới.
- Số lần truy cập bất thường vào log nhạy cảm, truy vấn diện rộng và hành động export.
- Mức độ hoàn thành xóa theo TTL ở index, archive, bản sao và hệ thống của bên nhận.
- Bất thường khi dùng khóa hoặc dịch vụ tạo `subjectRef`, cũng như lỗi luân chuyển khóa.

Đối với sự cố lộ PII trong log, nên chặn nguồn phát sinh trước, xác định những nơi đã nhận bản ghi, giới hạn quyền truy cập, đánh giá tác động và xử lý bản sao theo quy trình ứng phó sự cố. **Chỉ sửa regex cho log mới không xóa được dữ liệu đã lưu ở index, archive, dashboard hay alert.**

## 8. Tình huống thực hành

Một nhóm phát triển hỗ trợ dịch vụ chăm sóc khách hàng. Khi cập nhật hồ sơ, họ ghi `customerId`, email, số điện thoại và request body để tiện debug. Dữ liệu được gửi từ service tới một nhà cung cấp APM trong 90 ngày, và toàn bộ đội kỹ thuật đều có quyền xuất CSV.

Yêu cầu mới: vẫn phải tra cứu được lỗi cập nhật hồ sơ của một yêu cầu cụ thể và điều tra các lần lỗi lặp của cùng một tài khoản trong phạm vi được phê duyệt.

**Phương án triển khai:**

1. Chuyển message tự do sang sự kiện `profile.update`, `result`, `errorCode`, `service`, `timestamp`, `requestId`; bỏ email, số điện thoại và request body.
2. Dùng `requestId` để liên kết các bước xử lý của một yêu cầu. Chỉ thêm `subjectRef` HMAC theo phạm vi khi việc điều tra nhiều yêu cầu cần tới danh tính liên kết và có căn cứ xử lý phù hợp.
3. Cấu hình sanitizer ở logger và collector; kiểm tra APM không tự lấy URL, request body, header hoặc span attribute có dữ liệu cá nhân.
4. Thu hẹp quyền tìm kiếm `subjectRef` và quyền xuất dữ liệu; phân quyền riêng cho thao tác ánh xạ về tài khoản thực.
5. Xem lại việc giữ 90 ngày có phù hợp mục đích, nghĩa vụ và mức rủi ro hay không; áp dụng TTL cho index, dữ liệu xuất và backup theo chính sách.
6. Kiểm thử bằng canary và rà soát log đã tồn tại, vì việc đổi code chỉ bảo vệ sự kiện phát sinh từ thời điểm triển khai trở đi.

Sau thay đổi, nhóm vẫn lần theo request và phân loại lỗi nhờ mã sự kiện, mã lỗi, trace và định danh có kiểm soát; đồng thời giảm cơ hội lộ thông tin cá nhân khi log bị truy cập, chia sẻ hoặc giữ quá lâu.

## 9. Checklist áp dụng cho một dịch vụ

- [ ] Mỗi sự kiện và trường log có mục đích vận hành/an ninh rõ ràng; các identifier không cần thiết đã bị loại bỏ.
- [ ] Có quy tắc phân loại định danh trực tiếp, gián tiếp, credential và dữ liệu nhạy cảm trong nội dung tự do.
- [ ] Log có cấu trúc sử dụng allowlist; không serialize tùy ý `request`, `response`, `user`, body, headers hoặc exception.
- [ ] Mật khẩu, token xác thực, khóa, cookie phiên và mã khôi phục được redact hoàn toàn.
- [ ] URL được xử lý bằng route template; query string, dynamic path, trace baggage và metric label không làm lộ identifier.
- [ ] Nếu dùng `subjectRef`, đã nêu rõ mục đích, phạm vi, thuật toán, phiên bản khóa, quyền tra cứu, thời hạn và chiến lược rotation.
- [ ] Kênh chuyển tiếp log và nơi lưu được bảo vệ; dashboard, alert và export tuân thủ quyền tối thiểu.
- [ ] Dữ liệu được giữ đúng thời hạn; quy trình xóa, archive, backup, yêu cầu của chủ thể dữ liệu và đánh giá tác động đã được xem xét.
- [ ] Canary test bao phủ logger, gateway, collector, index, APM và thông báo cảnh báo.
- [ ] Có quy trình xử lý khi phát hiện log cũ hoặc log mới chứa dữ liệu cá nhân ngoài mục đích.

## 10. Ghi nhớ

**Masking identifier trong log bắt đầu bằng quyết định không ghi dữ liệu không cần thiết.** Khi vẫn cần liên kết sự kiện, ưu tiên requestId cho từng yêu cầu; chỉ dùng token/HMAC có khóa để liên kết theo chủ thể khi có mục đích cụ thể và bảo vệ được khóa, phạm vi và quyền truy cập. Masking một phần hoặc băm identifier không tự làm dữ liệu trở thành vô danh.

Một thiết kế nhật ký tôn trọng quyền riêng tư phải được kiểm soát **từ lúc sinh sự kiện, qua collector, nơi lưu, dashboard, cảnh báo, chia sẻ đến khi xóa**. Cách tiếp cận này nối trực tiếp hoạt động giám sát với mục tiêu của học phần SECURITY_DATA_PROTECTION_PRIVACY: thu thập tối thiểu, minh bạch, quản lý chia sẻ, lưu giữ và thực hiện quyền của chủ thể dữ liệu trong toàn bộ vòng đời.
