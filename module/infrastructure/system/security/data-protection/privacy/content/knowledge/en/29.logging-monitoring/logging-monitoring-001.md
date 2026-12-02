# Privacy-aware logging: ghi nhật ký và giám sát có bảo vệ quyền riêng tư

Một hệ thống cần nhật ký (log) để phát hiện lỗi, điều tra sự cố, giám sát truy cập trái phép và chứng minh hoạt động kiểm soát. Tuy nhiên, chính nhật ký có thể trở thành kho dữ liệu cá nhân khó quản lý: nội dung request, địa chỉ IP, email, mã định danh, vị trí, token đăng nhập và thông báo lỗi thường bị ghi lại mà người lập trình không chủ ý. **Privacy-aware logging** là cách thiết kế sự kiện, luồng thu thập, lưu trữ, truy cập và vòng đời log sao cho vẫn đáp ứng nhu cầu vận hành và an toàn hệ thống, đồng thời giảm dữ liệu cá nhân và khả năng sử dụng sai mục đích.

Trong phạm vi **SECURITY_DATA_PROTECTION_PRIVACY**, chủ đề này gắn với toàn bộ vòng đời dữ liệu cá nhân: xác định mục đích, giảm thu thập, Privacy by Design, thông báo minh bạch, quản lý chia sẻ, lưu giữ, xóa và đánh giá tác động quyền riêng tư. Đây là một phần của chương **Nhật ký và giám sát**, nên yêu cầu không dừng ở việc che một vài chuỗi nhạy cảm trong thông điệp log; phải kiểm soát dữ liệu khi được tạo ra, truyền đi, lưu lại, tra cứu, xuất ra và hết hạn.

## 1. Mục tiêu học tập

Sau khi học, người học có thể:

1. Giải thích vì sao nhật ký bảo mật và nhật ký ứng dụng vẫn có thể là dữ liệu cá nhân, ngay cả khi không chứa họ tên.
2. Thiết kế schema sự kiện chỉ gồm các trường cần thiết cho mục đích vận hành hoặc điều tra đã xác định.
3. Nhận diện và hạn chế rò rỉ từ request/response, exception, trace, header, thư viện, công cụ giám sát và hệ thống bên thứ ba.
4. Áp dụng giảm độ chi tiết, phân quyền, giả danh hóa có kiểm soát, giới hạn lưu giữ và kiểm tra tự động.
5. Xây dựng quy trình xử lý sự cố, thực hiện quyền của chủ thể dữ liệu và đánh giá lại rủi ro từ log.

## 2. Khái niệm và mâu thuẫn cần giải quyết

**Logging** là ghi nhận sự kiện tại một thời điểm: đăng nhập thành công, thay đổi quyền, truy cập tài nguyên, lỗi thanh toán, thao tác của quản trị viên. **Monitoring** là quan sát các sự kiện và chỉ số để phát hiện bất thường, đo độ ổn định hoặc kích hoạt cảnh báo. **Tracing** liên kết các thao tác qua nhiều dịch vụ để phân tích luồng xử lý. Ba loại có thể cùng chứa dữ liệu cá nhân và thường chia sẻ một nền tảng quan sát (observability).

Ví dụ, một kỹ sư viết:

```text
2026-11-30T08:15:26Z INFO login failed:
email=an.nguyen@example.test
password=ExamplePassword123!
ip=203.0.113.28
url=/login?redirect=/customer/874
session_cookie=abc...
```

Đây là **ví dụ giả lập** về log không an toàn. Việc ghi mật khẩu, cookie, email và URL chi tiết không cần thiết để đếm lần đăng nhập thất bại. Nó mở rộng bề mặt rò rỉ khi log bị chia sẻ cho nhóm hỗ trợ, hệ thống tổng hợp, nhà cung cấp giám sát hoặc bản xuất phục vụ điều tra.

Một sự kiện thiết kế lại có thể là:

```json
{
  "event": "auth.login_attempt",
  "schema_version": 1,
  "time": "2026-11-30T08:15:26Z",
  "outcome": "denied",
  "reason_code": "INVALID_CREDENTIALS",
  "service": "identity-api",
  "request_id": "a2d7b0f0-2d52-4cc3-9a9d-e1eec44c730c",
  "network_zone": "external"
}
```

Sự kiện trên cho phép tổng hợp số lỗi và theo dõi lần gọi mà không lưu mật khẩu, cookie, email hay URL đầy đủ. Nếu mục đích phát hiện lạm dụng thực sự cần liên kết các lần thử theo tài khoản hoặc nguồn mạng, phải thiết kế thêm thuộc tính có giới hạn, phân quyền và thời hạn rõ ràng; không mặc định ghi mọi định danh.

**Cân bằng cốt lõi:** Không phải «càng ít log càng tốt» một cách tuyệt đối; thiếu nhật ký cần thiết có thể khiến không phát hiện được xâm nhập hoặc không xác định được truy cập trái phép. Mỗi trường dữ liệu phải chứng minh được lý do cần thiết, ai được xem và giữ trong bao lâu.

## 3. Xác định mục đích trước khi thêm sự kiện

Trước khi ghi một sự kiện mới, hãy viết ngắn gọn câu trả lời: «Sự kiện này giúp ra quyết định gì?». Từ câu trả lời đó mới chọn trường dữ liệu.

| Loại log | Câu hỏi phải trả lời | Ví dụ trường nên cân nhắc | Rủi ro cần quản lý |
|---|---|---|---|
| **Vận hành** | Dịch vụ nào lỗi, lỗi ở bước nào, trong phiên bản nào? | Mã sự kiện, service, phiên bản, trạng thái, thời gian, request ID ngẫu nhiên. | Stack trace hoặc thông điệp lỗi chứa dữ liệu request. |
| **Bảo mật** | Có đăng nhập bất thường, nâng quyền, truy cập không được phép không? | Loại hành động, kết quả, role, loại tài nguyên, nguồn mạng theo độ chi tiết cần thiết. | Định danh/timestamp/IP kết hợp thành hồ sơ hành vi. |
| **Audit** | Ai thực hiện hành động được kiểm soát, khi nào, trên đối tượng nào? | Mã chủ thể bị giả danh có thể tra cứu có kiểm soát, action, outcome, thời điểm, mã đối tượng phù hợp. | Nhân viên nội bộ dùng log để theo dõi cá nhân ngoài mục đích. |
| **Phân tích sản phẩm** | Tính năng được dùng ra sao, có ảnh hưởng tới trải nghiệm không? | Loại tính năng, số liệu đã tổng hợp, khoảng thời gian. | Ghi clickstream chi tiết có thể tái dựng hành vi từng người. |
| **Điều tra sự cố** | Hành vi nào dẫn tới sự cố, phạm vi ảnh hưởng tới đâu? | Trường bổ sung có lý do, thu thập giới hạn theo thời gian và đối tượng. | Bật chế độ debug quá rộng, quên tắt hoặc kéo dài lưu giữ. |

Không nên trộn dữ liệu log vận hành, audit và phân tích hành vi vào một kho rồi dùng tùy ý. Các mục đích khác nhau có thể đòi hỏi **schema, mức truy cập, thời hạn lưu và căn cứ xử lý khác nhau**.

### 3.1. Nhận diện dữ liệu có khả năng nhận dạng

Dữ liệu trong log thường rơi vào bốn nhóm:

- **Định danh trực tiếp:** họ tên, email, số điện thoại, mã khách hàng gắn với hồ sơ, số giấy tờ, địa chỉ cụ thể.
- **Định danh gián tiếp:** địa chỉ IP, định danh thiết bị, cookie, user agent, dấu thời gian chính xác, ID phiên, chuỗi URL, vị trí và các đặc trưng hành vi có thể kết hợp để nhận diện.
- **Bí mật bảo mật:** password, session cookie, access/refresh token, khóa API, mã OTP, header Authorization, URL chứa mã đặt lại mật khẩu. Đây là dữ liệu không được ghi vào log thông thường.
- **Nội dung có độ nhạy cao:** bệnh trạng, nội dung tin nhắn, thông tin tài chính, nội dung tệp, dữ liệu trẻ em, hoạt động nhạy cảm. Không ghi nguyên văn chỉ để chẩn đoán một lỗi kỹ thuật.

**Quy tắc:** Mã ngẫu nhiên không có nghĩa là vô danh. Một `request_id` nối với user ID ở dịch vụ khác, hoặc mã khách hàng được giữ ổn định nhiều tháng, vẫn có thể liên kết hành vi về một cá nhân.

## 4. Nguyên tắc Privacy by Design áp dụng cho log

| Nguyên tắc | Thực hiện trong logging | Câu hỏi kiểm tra |
|---|---|---|
| **Purpose limitation — giới hạn mục đích** | Định nghĩa mục đích cho nhóm sự kiện; kiểm soát tái sử dụng log. | Vì sao cần trường này để đáp ứng mục đích? |
| **Data minimization — tối thiểu hóa** | Chỉ ghi loại sự kiện, kết quả và thuộc tính thật sự cần; ưu tiên số liệu tổng hợp. | Có thể bỏ hoặc làm thô trường mà vẫn xử lý được sự cố? |
| **Privacy by default — riêng tư mặc định** | Không ghi body, header và query string theo mặc định; log lỗi có cấu trúc. | Nếu đội phát triển quên cấu hình, hệ thống có lộ dữ liệu không? |
| **Storage limitation — giới hạn lưu giữ** | Đặt TTL theo loại log, tự xóa trên kho chính và quy trình cho bản sao. | Dữ liệu còn lại sau thời hạn được phê duyệt không? |
| **Integrity & confidentiality** | Mã hóa khi truyền/lưu, quyền tối thiểu, log truy cập log, chống sửa đổi audit thích hợp. | Ai có thể đọc, xuất, sửa hoặc xóa log? |
| **Transparency & accountability** | Ghi nhận phạm vi xử lý trong tài liệu thông báo và hồ sơ quản trị thích hợp; có chủ sở hữu schema và quyết định. | Tổ chức giải thích được log nào được tạo và vì sao không? |
| **Data subject rights** | Có quy trình xác định nơi chứa dữ liệu và đánh giá yêu cầu truy cập/xóa theo luật áp dụng. | Có thể xử lý yêu cầu mà không phá hỏng nghĩa vụ lưu audit cần thiết? |

**Không nhầm lẫn:** Mã hóa bảo vệ log khỏi người không có khóa, nhưng không làm dữ liệu hết tính cá nhân. Giả danh hóa giảm việc lộ định danh trực tiếp nhưng cũng không đồng nghĩa ẩn danh hóa. Chỉ ẩn địa chỉ IP ở giao diện người xem vẫn không giải quyết được nếu bản gốc đã được chuyển vào nhiều kho bên dưới.

## 5. Thiết kế sự kiện theo whitelist thay vì ghi đối tượng thô

Một schema tốt chỉ cho phép trường đã định nghĩa rõ tên, kiểu dữ liệu và giới hạn giá trị. Ứng dụng không nên gọi `logger.info(request)`, `logger.error(error)` theo cơ chế tự động serialize toàn bộ đối tượng, hoặc ghi nguyên request/response chỉ để «tiện debug».

### 5.1. Ma trận giữ, giảm chi tiết hoặc loại bỏ

| Dữ liệu đầu vào | Gợi ý biểu diễn trong log | Khi nào cần đánh giá bổ sung |
|---|---|---|
| Email, điện thoại, họ tên | Không ghi; nếu bắt buộc liên kết sự kiện theo người, dùng định danh có kiểm soát. | Trường hợp audit phải chứng minh chủ thể thực hiện hành động. |
| Password, token, cookie, API key, OTP | **Loại bỏ hoàn toàn** khỏi log thường, trace, exception và cảnh báo. | Không có lý do vận hành phổ biến để giữ giá trị bí mật nguyên văn. |
| IP | Không ghi hoặc dùng vùng mạng/phân nhóm đã xác định; nếu cần IP đầy đủ để ứng phó, cấp quyền và thời hạn riêng. | Phát hiện brute force, DDoS hoặc truy cập gian lận. |
| URL | Chỉ ghi route template như `/orders/:id`, phương thức HTTP và status; bỏ query string, path parameter thực. | Đường dẫn hoặc query có ID, token, nội dung tìm kiếm. |
| User agent | Chỉ ghi loại trình duyệt/phiên bản lớn nếu đủ dùng. | Chỉ tiêu tạo fingerprint hoặc tương quan nhiều thuộc tính. |
| Payload | Không ghi body; thay bằng mã kiểm tra schema, byte size hoặc tên thao tác. | Debug dữ liệu lỗi theo phiên có phê duyệt và giới hạn. |
| Định danh người dùng | Mã giả danh có scope hoặc mã audit được bảo vệ; phân quyền truy ngược riêng. | Khả năng nối hành vi nhiều hệ thống hoặc nhiều kỳ. |
| Timestamp | Giữ độ chính xác đủ cho điều tra; chỉ làm tròn khi không ảnh hưởng phân tích. | Khi thời gian chính xác khiến người dùng dễ bị nhận diện. |
| Error | Error code hữu hạn, nhóm lỗi, component, thông tin kỹ thuật được kiểm soát. | Exception message/stack có thể chứa dữ liệu nhạy cảm. |
| Geolocation | Mức vùng/quốc gia nếu đáp ứng mục đích, hoặc bỏ. | Vị trí chính xác và chuỗi di chuyển có tính nhận dạng cao. |

Cần đặc biệt rà soát dữ liệu đầu vào nằm trong **message tùy ý**, tên nhãn (label/tag), breadcrumb, thuộc tính bổ sung của span, tên metric và thông báo cảnh báo; không chỉ các field được gọi là `user` hoặc `email`.

### 5.2. Một hợp đồng sự kiện có thể kiểm tra

```yaml
event: account.permission_changed
schema_version: 1
purpose: security_audit
required:
  - time
  - event
  - outcome
  - actor_ref
  - target_type
  - request_id
allowed_outcomes: [success, denied, error]
forbidden:
  - password
  - authorization
  - cookie
  - email
  - request_body
  - access_token
retention_class: security_audit
access_role: security_investigator
```

Đây là mẫu thiết kế minh họa, không phải cấu hình của một công cụ cụ thể. Khi triển khai, schema và bộ kiểm tra phải dùng **danh sách cho phép**, từ chối thuộc tính không được khai báo, hạn chế chuỗi tự do và giữ version để quản lý thay đổi.

## 6. Kiến trúc dòng log có chốt bảo vệ

```mermaid
flowchart LR
    A["Ứng dụng / API"] --> B["Event schema + chỉ field cho phép"]
    B --> C["Bộ lọc bỏ bí mật và kiểm tra kiểu"]
    C --> D["Collector / Queue bảo vệ truyền dẫn"]
    D --> E["Kho theo mục đích + TTL"]
    E --> F["Metrics / cảnh báo tổng hợp"]
    E --> G["Truy vấn điều tra theo vai trò"]
    G --> H["Audit truy cập và xuất log"]
    I["Phê duyệt schema + quản trị vòng đời"] -.-> B
    I -.-> E
    I -.-> G
```

**Vị trí kiểm soát ưu tiên là trước khi gửi log ra khỏi tiến trình.** Chặn hoặc biến đổi tại nguồn làm giảm số nơi bản thô có thể xuất hiện. Collector vẫn cần thêm chốt lọc để xử lý thư viện và dịch vụ chưa tuân thủ. Bộ lọc tại kho lưu trữ chỉ là phòng tuyến cuối: dữ liệu có thể đã vào queue, bản đệm, telemetry hoặc hệ thống của nhà cung cấp.

Một pipeline hoàn chỉnh nên có:

1. **Schema bắt buộc:** từng loại sự kiện được cấp mã, version, mục đích và danh sách field hợp lệ.
2. **Nguồn log đã tối thiểu hóa:** thư viện ghi cấu trúc, không ghi object hay request thô.
3. **Thu thập có kiểm soát:** truyền được mã hóa, giới hạn nơi nhận, lọc giá trị bị cấm và quan sát lỗi collector.
4. **Kho tách theo mục đích:** không mặc định đưa audit nhạy cảm vào kho dành cho dashboard phân tích sản phẩm.
5. **Quản lý truy cập:** vai trò, cấp quyền có thời hạn, audit người đọc, xuất hoặc thay đổi bộ lọc.
6. **Lưu giữ/xóa:** TTL tự động, chính sách bản sao, backup, index, archive và kênh xuất.
7. **Giám sát chính hệ thống logging:** cảnh báo khi phát hiện field lạ, độ nhạy tăng, quyền xem rộng hoặc TTL thất bại.

### 6.1. Không bỏ quên các kênh phụ

Ngoài `logger` ở mã nghiệp vụ, kiểm tra: access log của reverse proxy, ingress/load balancer, API gateway, CDN, WAF, service mesh, database slow-query log, profiler, APM, distributed trace, báo lỗi crash, hệ thống ticket, chatbot hỗ trợ, email cảnh báo và công cụ thu thập phiên người dùng.

Một URL `/password-reset?token=...` có thể bị loại khỏi log ứng dụng nhưng vẫn nằm nguyên trong log của proxy hoặc trace. Một stack trace bị lộ có thể chứa tham số hàm. Các header telemetry như `baggage` và tag/span cũng có thể mang giá trị nhạy cảm. Phải đánh giá **toàn bộ chuỗi thu thập** tới nhà cung cấp ngoài tổ chức.

## 7. Mã minh họa: tạo log có cấu trúc và bảo vệ định danh

Ví dụ TypeScript/Node.js dưới đây sử dụng dữ liệu **giả lập**, minh họa ba điểm: chỉ cho phép mã sự kiện xác định, không serialize input thô, và dùng HMAC có khóa được quản lý riêng khi mục đích điều tra yêu cầu tham chiếu ổn định đến chủ thể.

```typescript
import { createHmac } from "node:crypto";

type Outcome = "success" | "denied" | "error";
type EventName = "auth.login_attempt" | "account.permission_changed";

type SafeEvent = Readonly<{
  event: EventName;
  time: string;
  outcome: Outcome;
  request_id: string;
  subject_ref?: string;
  reason_code?: "INVALID_CREDENTIALS" | "FORBIDDEN" | "INTERNAL_ERROR";
}>;

const secret = process.env.LOG_REF_HMAC_KEY;
if (!secret || secret.length < 32) {
  throw new Error("Missing logging reference key");
}

function subjectReference(internalId: string): string {
  // Khóa này phải lấy từ secret manager, hạn chế quyền và xoay theo chính sách.
  // Chuỗi tiền tố ràng buộc mục đích; thiết kế còn phải quản lý version/key scope.
  return createHmac("sha256", secret)
    .update("security-log:v1:")
    .update(internalId, "utf8")
    .digest("hex")
    .slice(0, 32);
}

function logEvent(event: SafeEvent): void {
  // Chỉ nhận SafeEvent được dựng từ các field đã xác định.
  // Adapter ghi log thực tế cũng phải chặn metadata tự động chứa PII.
  process.stdout.write(JSON.stringify(event) + "\n");
}

// Dữ liệu nhận từ nghiệp vụ: không chuyển nguyên object đăng nhập sang logger.
function recordDeniedLogin(input: {
  requestId: string;
  accountId?: string;
}): void {
  const event: SafeEvent = {
    event: "auth.login_attempt",
    time: new Date().toISOString(),
    outcome: "denied",
    request_id: input.requestId,
    reason_code: "INVALID_CREDENTIALS",
    ...(input.accountId
      ? { subject_ref: subjectReference(input.accountId) }
      : {}),
  };

  logEvent(event);
}
```

**Giới hạn của ví dụ:**

- TypeScript kiểm tra kiểu ở thời điểm phát triển, nhưng dữ liệu runtime và adapter vẫn phải được validate bằng schema/allowlist thực sự. Một `as SafeEvent` hoặc spread đối tượng không kiểm tra có thể đưa field nhạy cảm trở lại.
- HMAC **không làm log thành dữ liệu vô danh**. Mã ổn định vẫn cho phép nối sự kiện; người sở hữu khóa có thể tính mã ứng với một ID đã biết. Nên tách khóa, phân quyền, lập kế hoạch xoay khóa và giới hạn phạm vi sử dụng.
- Hash không khóa của email hoặc số điện thoại dễ bị dò khi không gian đầu vào nhỏ. Mặt khác, chỉ cắt ngắn ID hay thay bằng mã tăng dần cũng không đủ bảo vệ.
- Trên hệ thống thật, không ghi trực tiếp mọi log ra stdout nếu hạ tầng thu thập còn gắn request headers, environment, trace baggage hoặc metadata nhạy cảm. Cần đánh giá và cấu hình collector tương ứng.
- Ví dụ không tự giải quyết quyền của chủ thể hoặc xóa log; phải có quy trình vòng đời bao phủ cả mã giả danh.

### 7.1. Bảo vệ log khi gỡ lỗi

Để điều tra sâu một lỗi khó tái hiện, nhóm phát triển có thể xin **chế độ debug giới hạn** thay vì bật ghi toàn bộ payload:

- Có ticket và người phê duyệt; nêu mục đích, phạm vi dịch vụ và lý do cần thêm field.
- Có TTL cấu hình rất ngắn và cơ chế tự tắt; quyền xem chỉ cấp cho người xử lý.
- Chỉ bật cho request/test account được phép hoặc lấy mẫu phù hợp; loại trừ trường bí mật ở mọi chế độ.
- Theo dõi lượng dữ liệu mới tạo; thu hồi quyền và xử lý dữ liệu sau điều tra theo lịch đã định.

Không bật chế độ debug rộng rãi trên production chỉ vì một thông báo lỗi thiếu chi tiết.

## 8. Giả danh hóa, liên kết và mức nhận dạng còn lại

Có ba nhu cầu khác nhau:

1. **Theo dõi một yêu cầu:** dùng `request_id` ngẫu nhiên để nối các bước của request; tránh gắn mặc định với danh tính người dùng.
2. **Đếm hành vi trong phiên:** cân nhắc ID phiên có thời hạn, chỉ trong một sản phẩm/mục đích, hạn chế khả năng ghép với nguồn khác.
3. **Audit hành động của một cá nhân:** có thể cần `subject_ref` ổn định và đường xác minh danh tính qua hệ thống được bảo vệ riêng, với quyền được phê duyệt.

Một mã giữ nguyên qua mọi phiên, dịch vụ và nhà cung cấp tạo thành khóa liên kết có giá trị cao. Cần quyết định **scope, thời hạn sống, khóa, nơi lưu bảng ánh xạ hoặc bí mật, quyền tái nhận dạng và thủ tục hủy**. Khi bắt buộc phải ghi ID thật cho mục đích điều tra được phép, nên tách luồng audit nhạy cảm với các log vận hành ít quyền hơn, thay vì dùng cùng schema cho mọi người nhận.

Giảm độ chính xác IP, thời gian hoặc vị trí có thể giảm khả năng liên kết, nhưng mức giảm còn phụ thuộc tổ hợp các trường khác. Chẳng hạn, tuyến đường hiếm và thời điểm hoạt động chính xác vẫn đủ xác định một người dù email đã bị xóa.

## 9. Bảo vệ khi lưu, truy vấn và chia sẻ log

Dữ liệu log thường tập trung lượng lớn sự kiện từ nhiều hệ thống nên **độ nhạy tích lũy** có thể cao hơn từng bản ghi riêng lẻ. Thiết kế vận hành nên quy định:

- **Truy cập tối thiểu:** phân vai người xử lý sự cố, điều tra bảo mật, quản trị nền tảng và người duyệt xuất; hạn chế tìm kiếm tùy ý theo subject và tải hàng loạt.
- **Phân tách môi trường/tenant:** tránh gộp log của nhiều khách hàng, môi trường thử nghiệm và production vào cùng quyền truy vấn.
- **Mã hóa:** bảo vệ luồng vận chuyển và dữ liệu lưu; quản lý khóa riêng, kiểm soát cách nhà cung cấp xử lý.
- **Audit truy cập log:** ghi ai tìm kiếm, xem, xuất, sửa chính sách hoặc bật debug; chính audit đó cũng tối thiểu hóa và có thời hạn lưu.
- **Chống sửa trái phép:** với log audit cần bằng chứng, cân nhắc tính toàn vẹn, cơ chế append-only hoặc lưu bất biến theo thời hạn phù hợp; đừng dùng bất biến như lý do giữ dữ liệu vô thời hạn.
- **Giới hạn chia sẻ:** xem xét quyền truy cập của bên thứ ba, vị trí lưu trữ, thỏa thuận xử lý, vai trò và thời hạn chia sẻ; bỏ thông tin nhận dạng không cần thiết trước khi gửi cho ticket hỗ trợ.
- **Theo dõi xuất dữ liệu:** cảnh báo truy vấn diện rộng, tải xuống bất thường hoặc người dùng nội bộ truy cập log không phù hợp nhiệm vụ.

**Lưu ý:** quyền xem dashboard không mặc nhiên tương đương quyền truy cập mọi raw log. Dashboard có thể dùng số đếm tổng hợp, còn raw log cần vai trò và lý do truy vấn cao hơn.

## 10. Chính sách lưu giữ, xóa và quyền của chủ thể dữ liệu

### 10.1. Thiết kế retention theo mục đích

Không đặt một TTL duy nhất cho toàn bộ log nếu loại dữ liệu, nhu cầu và nghĩa vụ khác nhau. Ví dụ, đây là **mẫu phân lớp để tổ chức tự quyết định**, không phải số ngày bắt buộc theo luật:

| Lớp | Mục đích | Cách xác định thời hạn |
|---|---|---|
| Log gỡ lỗi chi tiết | Chẩn đoán sự cố ngắn hạn | Rất ngắn, theo thời gian đủ để tái hiện và xử lý sự cố. |
| Log vận hành thường | Giám sát sức khỏe dịch vụ và SLO | Theo chu kỳ vận hành, thống kê nhu cầu tra cứu thực tế. |
| Log bảo mật | Phát hiện và điều tra bất thường | Theo độ trễ phát hiện, mô hình đe dọa và yêu cầu bảo mật. |
| Audit có nghĩa vụ lưu | Chứng minh thao tác hoặc đáp ứng yêu cầu áp dụng | Theo căn cứ pháp lý, hợp đồng, phân tích rủi ro và hạn lưu đã phê duyệt. |

Phải kiểm tra TTL của **index, bản sao replicated, cache, queue, cold storage, backup, snapshot, ticket xuất log và các bản phân tích dẫn xuất**. Xóa ở dashboard không chứng minh dữ liệu đã rời khỏi mọi bản sao. Cần làm rõ khi nào bản sao lưu hết hạn tự nhiên, khả năng xóa chọn lọc và điều kiện tạm giữ hợp lệ phục vụ điều tra.

### 10.2. Thực hiện quyền của chủ thể một cách có kiểm soát

Khi có yêu cầu truy cập, xóa hoặc hạn chế xử lý, tổ chức cần xác định:

1. Log nào thuộc phạm vi yêu cầu và có thể chứa dữ liệu liên quan đến cá nhân?
2. Có căn cứ nào yêu cầu hoặc cho phép lưu giữ một phần log trong thời hạn nhất định không?
3. Ai được phép dùng đường ánh xạ từ chủ thể sang `subject_ref` để tìm bản ghi? Việc tìm kiếm có bị ghi audit không?
4. Có thể xóa, che/giảm nhận dạng hoặc hạn chế quyền xử lý trên hệ thống và bản sao nào?
5. Làm thế nào lưu bằng chứng xử lý yêu cầu mà không tạo thêm dữ liệu cá nhân quá mức?

**Không hứa xóa tuyệt đối ngay lập tức trong mọi trường hợp.** Việc thực hiện quyền phụ thuộc quy định áp dụng, ngoại lệ hợp lệ, cơ chế backup và mục đích chứng minh bảo mật. Cần giải thích minh bạch về phạm vi xử lý và thời hạn có thể áp dụng theo chính sách thực tế.

## 11. Monitoring và cảnh báo không làm lộ thông tin

Cảnh báo tốt cho biết **điều gì xảy ra, mức độ ảnh hưởng và nơi xử lý** mà không đưa danh tính hoặc nội dung nhạy cảm ra kênh thông báo.

Ví dụ nên gửi:

```text
[SECURITY] auth.login_attempt/denied tăng bất thường
service=identity-api, region=ap-southeast
window=15m, count=427, baseline=62
dashboard=security/auth/denied
```

Không gửi danh sách email thất bại, token, cookie hoặc request body vào email/chat cảnh báo. Nếu người điều tra cần ID chi tiết, họ nên vào kho log được phân quyền với nhật ký truy cập. Bên cạnh đó, công cụ nhận cảnh báo có thể là nhà cung cấp khác: thông tin gửi ra ngoài cũng phải được kiểm soát.

**Metrics** thường dùng các nhãn như tên service, route template, HTTP status, outcome và vùng kỹ thuật. Tránh `user_id`, email, session ID hoặc IP làm label: vừa làm số tổ hợp label bùng nổ, vừa biến hệ thống metrics thành kênh lưu dữ liệu cá nhân khó xóa. Với biểu đồ theo nhóm nhỏ, cần xem xét nguy cơ suy ra hành vi của một người từ khác biệt giữa các lần thống kê.

### 11.1. Giám sát chính việc tuân thủ logging

Cần có cảnh báo cho các dấu hiệu như:

- Xuất hiện field mới ngoài schema hoặc phát hiện định dạng bí mật trong mẫu log.
- Collector tăng đột biến kích thước sự kiện, bật debug quá thời gian hoặc phát sinh log từ endpoint nhạy cảm.
- Quyền tìm kiếm/export log thay đổi bất thường.
- Truy vấn truy ngược danh tính hoặc xuất khối lượng lớn ngoài luồng được duyệt.
- Job TTL, xóa archive hay dọn bản sao thất bại.
- Nhà cung cấp thay đổi cấu hình thu thập hoặc tích hợp tự động bật capturing payload.

## 12. Kiểm thử, xác nhận và hồ sơ kiểm soát

Privacy-aware logging cần kiểm tra tự động ở thời điểm phát triển **và** kiểm tra thực tế sau triển khai.

### 12.1. Kiểm thử ở giai đoạn phát triển

- **Test schema:** chỉ chấp nhận event name và các field đã định nghĩa; giá trị outcome/reason là enum thay cho chuỗi tùy ý.
- **Test đầu vào nhạy cảm:** gửi dữ liệu **giả lập** có password, OTP, bearer token, cookie, email, query string hoặc payload nhạy cảm; xác minh chúng không hiện trong log, trace và cảnh báo.
- **Test exception:** cố tình ném lỗi chứa input nhạy cảm; xác minh thông điệp và stack đi ra kênh thu thập đã được kiểm soát.
- **Test tích hợp:** kiểm tra access log của gateway, thư viện APM, collector, SIEM, dashboard và webhook cảnh báo.
- **Test quyền:** user thường không truy vấn được audit nhạy cảm; người có quyền bị ghi nhận khi tìm kiếm/xuất.
- **Test TTL:** tạo sự kiện thử nghiệm có vòng đời ngắn và xác minh job xóa thực sự hoạt động trên nơi lưu phù hợp.

Có thể dùng detector/regex dò mẫu dữ liệu nhạy cảm, nhưng đây là **lớp kiểm tra bổ sung**: regex có false positive và false negative, không biết mọi cấu trúc dữ liệu và không thay thế schema cho phép.

### 12.2. Ví dụ test tình huống

```text
Given:  request thử nghiệm có
        email=sample@example.test
        Authorization: Bearer synthetic-test-token
        path=/orders/123?search=private-value

When:   dịch vụ trả lỗi validation và pipeline ghi log

Then:   event chỉ có code=VALIDATION_FAILED, route=/orders/:id,
        status=400, request_id và dữ liệu kỹ thuật đã được phê duyệt.
        Không có email, token, private-value hay "123"
        trong application log, gateway log, trace và alert.
```

Các chuỗi ở trên là giả lập để kiểm tra; với dữ liệu sản xuất, tránh đưa bí mật thật vào bộ test hoặc bản báo cáo test.

### 12.3. Bảng kiểm nghiệm thu

| Hạng mục | Bằng chứng tối thiểu để nghiệm thu |
|---|---|
| Mục đích | Có catalog sự kiện, owner, mục đích và mức độ cần thiết của từng trường. |
| Thu thập | Schema/allowlist hoạt động; log request, header, body và exception được kiểm soát theo cấu hình thực. |
| Khả năng nhận dạng | Các mã định danh đã được phân tích về khả năng liên kết, bảng ánh xạ và quyền truy ngược. |
| Kho và chuyển giao | Sơ đồ dòng dữ liệu, danh sách điểm nhận, cấu hình truyền mã hóa và quyền truy cập. |
| Lưu giữ | TTL theo lớp, bằng chứng chạy job xóa, phạm vi backup/archive và chính sách ngoại lệ. |
| Quyền chủ thể | Quy trình xác định log liên quan, đánh giá nghĩa vụ, xử lý yêu cầu và ghi nhận kết quả. |
| Giám sát | Cảnh báo rò dữ liệu và truy cập bất thường; cảnh báo vận hành không đưa PII ra kênh phổ thông. |
| Thay đổi | Review khi thêm field, đổi vendor, mở rộng người nhận, thay TTL hoặc bật thu thập payload. |

## 13. Tình huống thực tế: lỗi thanh toán làm lộ thông tin vào log

Giả sử một API thanh toán trả HTTP 500. Framework tự ghi `request.body`, trong đó có tên chủ thẻ, địa chỉ hóa đơn và một token xử lý thanh toán. Collector đẩy log sang hệ thống tổng hợp; hệ thống này được chia sẻ cho cả nhân viên hỗ trợ và đội phát triển.

**Phân tích:** Dù mục tiêu ban đầu là chẩn đoán lỗi, việc ghi body vượt quá nhu cầu kỹ thuật. Rủi ro tăng qua nhiều chặng: tại ứng dụng, khi truyền sang collector, trong kho tập trung, trên dashboard, khi xuất CSV và khi gửi screenshot vào ticket. Chỉ che tên trên giao diện không sửa được tất cả bản sao.

**Thiết kế lại:**

1. Thay log body bằng `payment.provider_timeout`, mã kết quả, phiên bản API, request ID ngẫu nhiên và thời lượng xử lý.
2. Cấu hình thư viện HTTP, framework, proxy, trace và collector không capture trường nhạy cảm.
3. Nếu cần đối soát một giao dịch, dùng mã tham chiếu xử lý theo phạm vi và quyền được phê duyệt, ưu tiên lưu thông tin nhạy cảm trong hệ thống nghiệp vụ được bảo vệ.
4. Tách log audit giao dịch khỏi log debug; xác định retention và quyền truy cập riêng.
5. Truy tìm những log quá khứ đã chứa dữ liệu nhạy cảm, đánh giá phạm vi lộ, người nhận, bản xuất và biện pháp xử lý theo quy trình sự cố và nghĩa vụ áp dụng.
6. Thêm test hồi quy để endpoint tương tự không tái xuất hiện lỗi.

**Điểm mấu chốt:** Khi phát hiện PII trong log, phải xử lý như vấn đề vòng đời dữ liệu, không chỉ như lỗi format: xác định dữ liệu đã đi đâu, ai truy cập, có nghĩa vụ thông báo hay không, có thể hạn chế/xóa ở đâu và ngăn tái diễn thế nào.

## 14. Câu hỏi tự kiểm tra

**Câu 1.** Một dịch vụ dùng `SHA-256(email)` làm `user_id` trong log, giữ 12 tháng. Có thể coi log là ẩn danh không?

*Đáp án gợi ý:* Không. Email có thể bị đoán và băm để đối chiếu; mã cũng cho phép nối hành vi của cùng một người qua thời gian. Cần đánh giá mục đích, giới hạn liên kết, dùng tham chiếu có khóa và kiểm soát thích hợp khi thực sự cần; dữ liệu vẫn có thể là dữ liệu cá nhân.

**Câu 2.** Đội trực vận hành muốn xem toàn bộ request body mỗi khi HTTP 400 để tìm bug. Nên làm gì?

*Đáp án gợi ý:* Trước hết ghi mã lỗi validation, trường/schema lỗi và request ID ở mức cần thiết. Nếu phải điều tra payload cụ thể, thiết kế cơ chế debug giới hạn, phê duyệt, chặn bí mật, TTL ngắn và truy cập theo vai trò; thử bảo vệ cả gateway, trace và collector.

**Câu 3.** Log ứng dụng đã bỏ email, nhưng hệ thống gửi cảnh báo về chat vẫn kèm query string. Biện pháp nào còn thiếu?

*Đáp án gợi ý:* Kiểm soát toàn bộ pipeline và nội dung alert; schema tại ứng dụng không đủ nếu proxy, trace hoặc template alert còn serialize URL. Cần kiểm thử tại chặng phát cảnh báo và kiểm soát kênh nhận.

**Câu 4.** Một chủ thể yêu cầu xóa thông tin. Nhóm nói «log chỉ là kỹ thuật» nên không cần kiểm tra. Có hợp lý không?

*Đáp án gợi ý:* Không. Log có thể chứa định danh trực tiếp hoặc gián tiếp. Cần xác định phạm vi dữ liệu, nghĩa vụ và ngoại lệ pháp lý áp dụng, thực hiện các bước phù hợp và ghi nhận kết quả; không hứa xóa trái với yêu cầu lưu giữ hợp lệ.

**Câu 5.** Hệ thống giữ log audit bất biến 5 năm nhưng không có căn cứ lưu hoặc cách tìm dữ liệu liên quan. Vấn đề gì?

*Đáp án gợi ý:* Tính toàn vẹn không thay thế giới hạn lưu giữ, tối thiểu hóa và khả năng giải trình. Phải chứng minh căn cứ, phạm vi, thời hạn, quyền truy cập và quy trình xử lý yêu cầu cùng ngoại lệ nếu có.

## 15. Tổng kết

**Privacy-aware logging là thiết kế quyền riêng tư trên toàn bộ vòng đời quan sát hệ thống**, bắt đầu từ mục đích của từng sự kiện và kết thúc khi dữ liệu không còn được phép giữ. Một triển khai đáng tin cậy có **schema ít dữ liệu**, bí mật không được ghi, khả năng liên kết được đánh giá, đường truyền và kho được bảo vệ, quyền truy cập được giám sát, thời hạn lưu có kiểm chứng, cùng quy trình xử lý sự cố và quyền chủ thể dữ liệu.

Khi quyết định thêm bất kỳ trường log nào, hãy hỏi: **«Trường này giải quyết nhu cầu nào, rủi ro nhận dạng nào phát sinh, ai có thể truy cập, và khi nào nó sẽ bị xóa?»** Nếu chưa trả lời được, chưa nên đưa trường đó vào pipeline sản xuất.
