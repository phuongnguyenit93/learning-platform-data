# Không coi response từ service khác là trusted tuyệt đối

## Mục tiêu

Trong kiến trúc nhiều service, một service thường gọi API của service khác để lấy hồ sơ, đơn hàng, quyền truy cập, trạng thái thanh toán hoặc dữ liệu nghiệp vụ. Response có thể đến từ service nội bộ, nhà cung cấp bên ngoài, API gateway, webhook hoặc hệ thống cũ. Việc service nằm trong cùng mạng, cùng tổ chức hoặc được gọi qua HTTPS không chứng minh mọi trường dữ liệu trả về đều đúng, đầy đủ và an toàn để sử dụng.

Response có thể bị sai schema, lỗi phiên bản, chứa giá trị vượt phạm vi, bị thao túng bởi tài khoản nguồn, bị stale, hoặc mang dữ liệu được chuyển tiếp từ người dùng cuối. Nếu service nhận sử dụng trực tiếp giá trị đó trong SQL, HTML, URL, đường dẫn file, lệnh hệ điều hành hay quyết định phân quyền, lỗi ở trust boundary có thể lan sang toàn hệ thống.

Sau bài học này, bạn có thể:

- Xác định trust boundary khi nhận dữ liệu từ service khác.
- Phân biệt xác thực service gửi với kiểm tra tính hợp lệ của response.
- Xác thực status, content type, schema, kiểu, phạm vi và quan hệ nghiệp vụ của dữ liệu.
- Kiểm tra quyền theo người dùng/tenant thay vì tin các ID hoặc role do service khác trả về.
- Giữ dữ liệu không tin cậy an toàn khi đưa vào HTML, SQL, URL, file path, log hoặc shell.
- Xử lý response lỗi, quá lớn, sai định dạng, stale hoặc không nhất quán một cách có kiểm soát.

## 1. Trust boundary không biến mất giữa các service nội bộ

Trust boundary là ranh giới nơi dữ liệu đi từ một miền kiểm soát sang một thành phần có trách nhiệm khác. Một lời gọi service-to-service vẫn đi qua ranh giới này vì service nhận không kiểm soát hoàn toàn:

- Code, cấu hình, dependency và quyền triển khai của service gửi.
- Dữ liệu mà service gửi đã nhận từ người dùng, nhà cung cấp hoặc database khác.
- Phiên bản API và schema mà service gửi đang sử dụng.
- Tính đúng đắn, tính mới và ngữ nghĩa của từng trường response.
- Các gateway, proxy, queue hoặc lớp chuyển đổi nằm giữa hai service.

Ví dụ, `OrderService` gọi `CustomerService` để lấy hồ sơ khách hàng. `CustomerService` có thể được xác thực bằng mTLS, nhưng trường `displayName` vẫn có thể chứa markup do khách hàng nhập; trường `creditLimit` vẫn có thể sai phạm vi; và trường `tenantId` vẫn cần được đối chiếu với tenant của request hiện tại.

Không nên phân loại dữ liệu thành “trusted” chỉ vì nó đến từ địa chỉ IP nội bộ hoặc service có tên quen thuộc. Hãy xác định dữ liệu được phép dùng cho mục đích nào và kiểm tra tại nơi nhận trước khi đưa vào logic nghiệp vụ hoặc output sink.

## 2. Phân biệt danh tính nguồn với độ tin cậy của nội dung

Có ít nhất ba câu hỏi khác nhau khi nhận response:

1. **Ai gửi response?** Xác minh danh tính service qua TLS/mTLS, token service-to-service hoặc cơ chế workload identity.
2. **Response có đúng hợp đồng không?** Kiểm tra status, content type, schema, kiểu dữ liệu, độ dài, phạm vi và các ràng buộc nghiệp vụ.
3. **Service hiện tại có được phép sử dụng dữ liệu này cho hành động đang xét không?** Kiểm tra authorization, tenant, owner, mục đích và trạng thái nghiệp vụ.

Xác minh danh tính nguồn giúp ngăn kết nối tới endpoint giả mạo hoặc service không được phép. Nó không chứng minh dữ liệu bên trong response là chính xác hoặc phù hợp. Tương tự, JSON parse thành công chỉ chứng minh body có cú pháp JSON; nó không chứng minh các trường đúng kiểu, đúng tenant hoặc an toàn để đưa vào HTML.

| Lớp kiểm soát | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Transport/server identity | Có kết nối đúng service không? | TLS certificate hoặc workload identity hợp lệ |
| Service authentication | Caller có được service đích chấp nhận không? | OAuth client credentials, mTLS identity |
| Response validation | Body có tuân thủ hợp đồng không? | `amount` là số hữu hạn, `status` thuộc enum |
| Business validation | Dữ liệu có hợp lý trong nghiệp vụ không? | Tổng tiền không âm và currency được hỗ trợ |
| Authorization | Có quyền xem/thay đổi tài nguyên này không? | `tenantId` khớp tenant từ identity đã xác thực |
| Output handling | Dữ liệu được dùng an toàn ở sink tiếp theo không? | HTML encoding, SQL parameters, URL allowlist |

Các lớp này bổ sung cho nhau. Không bỏ qua validation hoặc authorization chỉ vì request đã dùng HTTPS hay token hợp lệ.

## 3. Xác minh response trước khi parse và sử dụng

### 3.1. Kiểm tra HTTP status

Không giả định mọi response đều là dữ liệu thành công. Xác định rõ status code mà API hợp đồng cho phép:

- Chỉ xử lý body thành công cho các status được công bố, thường là `2xx`.
- Xử lý `3xx` theo redirect policy; không tự động theo redirect tới host bất kỳ.
- Phân biệt lỗi xác thực/phân quyền, lỗi validation, lỗi giới hạn và lỗi tạm thời.
- Không parse trang lỗi HTML như JSON chỉ vì endpoint thường trả JSON.

Một số HTTP client không tự ném exception khi nhận `4xx` hoặc `5xx`. Caller phải kiểm tra `response.ok` hoặc status tương đương trước khi sử dụng body.

### 3.2. Kiểm tra Content-Type

Nếu hợp đồng yêu cầu JSON, xác minh response có media type JSON được chấp nhận, chẳng hạn `application/json` hoặc media type JSON cụ thể của API. Không dựa vào phần mở rộng URL hoặc giả định của client.

Không đưa body có `text/html` hoặc `application/javascript` vào JSON parser như thể đó là response hợp lệ. Ngược lại, không lấy JSON rồi đưa thẳng vào `innerHTML`. Content-Type là một tín hiệu hợp đồng; dữ liệu vẫn cần schema validation sau khi parse.

### 3.3. Giới hạn kích thước và thời gian

Đặt giới hạn cho:

- Thời gian kết nối và tổng thời gian chờ response.
- Kích thước header và body.
- Kích thước sau giải nén nếu client tự giải nén.
- Số phần tử trong array, độ sâu object và độ dài string.
- Số lần redirect, retry và tổng thời gian của chuỗi retry.

Response quá lớn hoặc lồng quá sâu có thể gây tiêu thụ CPU/bộ nhớ ngay cả khi JSON hợp lệ. Từ chối response vượt giới hạn trước khi đưa vào xử lý nghiệp vụ tốn tài nguyên.

## 4. Validate schema, kiểu và phạm vi

### 4.1. Parse không đồng nghĩa validate

JSON parser có thể trả về object bất kỳ gồm string, number, boolean, null, array hoặc object lồng nhau. Caller cần xác minh cấu trúc đúng với hợp đồng API trước khi đọc trường hoặc gọi logic nghiệp vụ.

Ví dụ response dự kiến:

```json
{
  "customerId": "cus_123",
  "tenantId": "tenant_42",
  "status": "active",
  "creditLimit": 25000000,
  "currency": "VND"
}
```

Schema cần quy định rõ:

- Trường bắt buộc và trường tùy chọn.
- Kiểu dữ liệu chính xác, kể cả cách biểu diễn số tiền và timestamp.
- Độ dài tối đa của string và số phần tử tối đa của array.
- Enum hợp lệ, pattern và giới hạn min/max.
- Cách xử lý `null`, trường bị thiếu và trường không biết.
- Version của schema và quy tắc tương thích khi service thay đổi.

Không tự ép kiểu tùy tiện. Ví dụ, không chuyển chuỗi `"true"` thành boolean bằng cách kiểm tra truthiness, không nhận `NaN` hoặc infinity như số hợp lệ, và không chuyển một object thành chuỗi mặc định rồi dùng trong logic nghiệp vụ.

### 4.2. Kiểm tra ràng buộc giữa các trường

Một response có thể từng trường đều đúng kiểu nhưng tổ hợp lại không hợp lệ. Ví dụ:

- `status` là `paid` nhưng `paidAt` bị thiếu.
- `currency` là `VND` nhưng giá trị tiền được diễn giải theo đơn vị khác.
- `startDate` nằm sau `endDate`.
- `tenantId` không khớp với tài nguyên mà caller đang xử lý.
- `itemCount` không khớp số phần tử thực tế trong `items`.
- `totalAmount` không khớp tổng các dòng chi tiết theo quy tắc làm tròn.

Định nghĩa invariant nghiệp vụ tại service sử dụng dữ liệu. Không dựa hoàn toàn vào việc service nguồn đã từng kiểm tra các điều kiện này, vì contract có thể thay đổi hoặc response có thể đến từ dữ liệu cũ.

### 4.3. Xử lý trường không biết

Với API có thể mở rộng, service có thể thêm trường mới. Chọn chính sách rõ:

- Bỏ qua trường không biết nếu hợp đồng cho phép và việc bỏ qua không làm thay đổi quyết định bảo mật.
- Từ chối trường không biết trong các message nhạy cảm hoặc schema cần đóng chặt.
- Không tự động ánh xạ mọi trường response vào model/database nội bộ.

Đặc biệt, không để trường mới như `isAdmin`, `approved`, `role` hoặc `canAccessAll` tự động thay đổi quyền của người dùng nếu service nhận chưa có logic xác minh và authorization tương ứng.

## 5. Ví dụ validate response ở ranh giới service

Ví dụ pseudocode TypeScript minh họa các bước chính:

```typescript
async function getCustomerSummary(customerId: string, tenantId: string) {
  const response = await fetchCustomerService(customerId, {
    timeoutMs: 3000,
    maxResponseBytes: 256 * 1024,
    followRedirects: false
  });

  if (response.status !== 200) {
    throw new UpstreamResponseError("customer_service_unavailable");
  }

  if (!isJsonMediaType(response.contentType)) {
    throw new UpstreamResponseError("unexpected_upstream_content_type");
  }

  const raw: unknown = parseJson(response.body);
  const customer = CustomerSummarySchema.parse(raw);

  if (customer.customerId !== customerId) {
    throw new UpstreamResponseError("upstream_identity_mismatch");
  }

  if (customer.tenantId !== tenantId) {
    throw new AuthorizationError("customer_outside_tenant");
  }

  return mapToInternalCustomerSummary(customer);
}
```

Đây là pseudocode, không phải API cụ thể của một HTTP client hoặc schema library. Điểm quan trọng là response ban đầu có kiểu `unknown`; chỉ sau khi kiểm tra schema và các invariant mới chuyển thành kiểu nội bộ mà phần còn lại của ứng dụng sử dụng.

Hàm `tenantId` phải nhận từ security context đã xác thực ở service hiện tại, không lấy từ request body hoặc tin trường do upstream tự khai báo. Việc đối chiếu tenant trong response là một kiểm tra nhất quán bổ sung; quyết định quyền vẫn thuộc service có trách nhiệm với tài nguyên.

## 6. Kiểm tra danh tính, quyền và nguồn gốc dữ liệu

### 6.1. Xác thực service-to-service

Khi gọi service nội bộ hoặc bên ngoài, xác minh danh tính peer theo kiến trúc triển khai:

- TLS với certificate validation đúng hostname và trust store.
- mTLS hoặc workload identity khi cần xác thực hai chiều.
- OAuth client credentials hoặc token service-to-service có audience, issuer, expiry và scope phù hợp.
- Secret và certificate được quản lý, luân chuyển và không ghi vào log.

Không tắt certificate validation để “sửa” lỗi kết nối. Không chấp nhận token chỉ vì chữ ký hợp lệ; kiểm tra issuer, audience, expiry, scope và danh tính caller.

### 6.2. Authorization ở service nhận

Service nhận vẫn phải quyết định caller được phép truy cập dữ liệu nào. Một service có quyền gọi `CustomerService` không đồng nghĩa nó được phép đọc mọi khách hàng hoặc mọi tenant.

Kiểm tra:

- Danh tính caller và service account.
- Quyền theo tài nguyên, tenant, owner và mục đích sử dụng.
- Scope hoặc audience của token.
- Trạng thái nghiệp vụ và quyền hiện tại, không chỉ quyền đã cache từ lâu.
- Việc trường nhạy cảm có cần được trả về cho caller hay không.

Không dùng ID, role hoặc tenant do request/client hoặc upstream không được tin cậy cung cấp làm nguồn duy nhất cho authorization. Lấy identity từ security context đã xác minh và kiểm tra quyền tại nơi có thẩm quyền với dữ liệu.

### 6.3. Không tin forwarded identity một cách mù quáng

Header như `X-User-Id`, `X-Roles`, `X-Tenant-Id` hoặc `X-Forwarded-User` có thể được dùng trong kiến trúc gateway, nhưng chỉ đáng tin nếu gateway được xác thực, xóa header do client tự gửi và ghi đè giá trị theo nguồn identity đã xác minh. Nếu backend có thể được gọi trực tiếp hoặc client có thể tự đặt header, các trường này không phải bằng chứng danh tính.

## 7. Dữ liệu upstream vẫn không tin cậy ở output sink

Sau khi response đã qua schema validation, các string và URL vẫn có thể chứa dữ liệu do người dùng cuối kiểm soát. Validation cấu trúc không thay output encoding.

| Nơi sử dụng tiếp | Rủi ro | Biện pháp |
| --- | --- | --- |
| HTML text | Stored/reflected XSS | Template auto-escape hoặc `textContent` |
| HTML attribute | Attribute injection hoặc URL nguy hiểm | Attribute encoding; URL validation riêng cho `href`/`src` |
| JavaScript | Dữ liệu trở thành mã | Tránh nhúng; dùng JSON serializer/API và không `eval` |
| CSS | Style injection hoặc tải tài nguyên | Class cố định, enum hoặc giá trị có kiểu đã kiểm tra |
| SQL | SQL injection | Parameterized query; allowlist identifier |
| URL/redirect | Open redirect, scheme nguy hiểm, SSRF | Parse URL, allowlist scheme/host và kiểm tra redirect |
| File path | Path traversal hoặc ghi đè file | Dùng storage key do server tạo; không ghép path từ response |
| Shell/process | Command injection | Không ghép command string; dùng executable cố định và argument array |
| Log | Log injection hoặc lộ PII/secret | Structured logging, giới hạn độ dài, redact và xử lý ký tự điều khiển |

Ví dụ, `displayName` từ CustomerService có thể hợp lệ theo schema string nhưng vẫn chứa `<` hoặc dấu nháy. Khi render HTML, phải encode tại HTML sink. `avatarUrl` có thể là string hợp lệ nhưng vẫn cần parse và allowlist scheme/host trước khi đặt vào `src`.

## 8. Tránh mass assignment và tin trường quyền từ upstream

Không ánh xạ toàn bộ response vào entity hoặc model nội bộ một cách tự động. Một service có thể thêm trường mới hoặc trả trường mà service nhận không nên cho phép cập nhật.

Ví dụ không an toàn:

```typescript
Object.assign(userRecord, upstreamResponse);
```

Nếu response có trường `role`, `isAdmin`, `tenantId`, `balance` hoặc `approved`, thao tác gán hàng loạt có thể thay đổi trạng thái nhạy cảm ngoài ý muốn.

Hãy chọn rõ các trường được phép ánh xạ:

```typescript
const update = {
  displayName: validated.displayName,
  locale: validated.locale
};

await userRepository.updateProfile(currentUser.id, update);
```

Các trường quyền, trạng thái phê duyệt, số dư hoặc tenant phải được cập nhật qua luồng nghiệp vụ có authorization và audit riêng. Không để response của service khác tự cấp quyền hoặc tự phê duyệt một hành động chỉ vì nó chứa boolean `true`.

## 9. Xử lý response lỗi, stale và không nhất quán

Một upstream có thể trả lỗi, dữ liệu cũ hoặc response một phần. Cần phân loại để hệ thống không chuyển lỗi thành quyết định cho phép.

| Tình huống | Cách xử lý |
| --- | --- |
| Timeout hoặc kết nối thất bại | Dùng timeout hữu hạn; trả lỗi có kiểm soát hoặc fallback an toàn |
| `4xx` từ upstream | Phân loại theo contract; không lặp retry mù quáng |
| `5xx` hoặc lỗi tạm thời | Retry có giới hạn, backoff và idempotency phù hợp |
| Body sai JSON/schema | Từ chối response, ghi mã lỗi và không dùng dữ liệu một phần |
| Response quá lớn hoặc lồng quá sâu | Dừng đọc/parse khi vượt giới hạn |
| Timestamp/version quá cũ | Từ chối hoặc yêu cầu refresh theo freshness policy |
| Dữ liệu mâu thuẫn giữa hai service | Không tự chọn giá trị có lợi cho quyền; chuyển sang trạng thái an toàn và điều tra |
| Service không sẵn sàng | Fail closed với quyết định bảo mật; chỉ dùng fallback đã được đánh giá |

Không mặc định “upstream lỗi thì cho phép” đối với authorization, thanh toán, xác minh danh tính hoặc kiểm tra quyền. Nếu sản phẩm cần chế độ degraded, hãy xác định trước dữ liệu nào có thể dùng tạm, TTL tối đa và hành động nào phải bị khóa.

## 10. Retry, replay và tính mới của response

Retry có thể tạo request lặp hoặc nhận response cũ. Với thao tác thay đổi trạng thái, dùng idempotency key hoặc cơ chế tương đương để ngăn thực hiện lặp. Không retry mọi method một cách tự động; xác định thao tác có idempotent hay không.

Với response dùng cho quyết định nhạy cảm:

- Kiểm tra timestamp, version hoặc sequence number theo contract.
- Xác định TTL tối đa cho dữ liệu quyền, trạng thái thanh toán và dữ liệu danh mục.
- Không dùng cache stale để cho phép thao tác khi trạng thái hiện tại cần được xác minh.
- Nếu dùng chữ ký message hoặc webhook signature, kiểm tra timestamp/nonce để giảm replay theo protocol.
- Ràng buộc response với request hoặc resource đã yêu cầu; không nhận response của một ID khác.

Chữ ký số hoặc MAC có thể giúp xác minh nguồn gốc và tính toàn vẹn của message, nhưng không chứng minh dữ liệu còn mới, đúng nghiệp vụ hoặc caller có quyền sử dụng. Vẫn cần schema validation, freshness check và authorization.

## 11. Deserialization và kiểu dữ liệu nguy hiểm

Không dùng cơ chế deserialize object tùy ý từ service khác nếu định dạng có thể khởi tạo class, gọi hook hoặc kích hoạt hành vi trong quá trình giải mã. Ưu tiên định dạng dữ liệu đơn giản như JSON cùng schema rõ ràng và parser chuẩn.

Các nguyên tắc:

- Không bật polymorphic deserialization hoặc type metadata tùy ý từ input nếu không có allowlist class.
- Không deserialize Java native object, .NET object graph hoặc định dạng tương tự từ nguồn không tin cậy.
- Giới hạn độ sâu, số node, kích thước string và số phần tử.
- Parse timestamp, decimal, tiền tệ và integer bằng quy tắc chính xác; tránh lỗi precision hoặc overflow.
- Từ chối `NaN`, infinity, số ngoài phạm vi và enum không biết khi chúng ảnh hưởng quyết định nghiệp vụ.

Một JSON object hợp lệ vẫn có thể gây lỗi tài nguyên hoặc sai nghiệp vụ nếu cấu trúc quá sâu, quá lớn hoặc chứa giá trị bất thường.

## 12. Logging và observability tại trust boundary

Log cần giúp điều tra response bất thường mà không sao chép toàn bộ dữ liệu nhạy cảm. Ghi nhận thông tin có cấu trúc:

- Service nguồn và service đích theo định danh đã xác minh.
- Request/correlation ID, endpoint và phiên bản contract.
- HTTP status, content type, latency và kích thước response.
- Mã lỗi validation cụ thể như `invalid_schema`, `unexpected_enum` hoặc `tenant_mismatch`.
- Quyết định xử lý: accepted, rejected, quarantined hoặc fallback.

Không log access token, cookie, secret, toàn bộ PII hoặc raw body không giới hạn. Nếu cần lưu mẫu response phục vụ điều tra, phải có quyền truy cập, thời hạn lưu, redaction và giới hạn kích thước. Xử lý ký tự CR/LF và ký tự điều khiển để dữ liệu upstream không giả mạo dòng log.

## 13. Ví dụ quy trình xử lý response hoàn chỉnh

```text
Gọi service bằng danh tính workload đã xác minh
                 |
                 v
Áp dụng timeout, giới hạn bytes và redirect policy
                 |
                 v
Kiểm tra status và Content-Type
                 |
                 v
Parse bằng JSON parser chuẩn thành dữ liệu chưa tin cậy
                 |
                 v
Validate schema, type, range, cardinality và version
                 |
                 v
Kiểm tra invariant nghiệp vụ, owner và tenant
                 |
                 v
Map allowlist sang model nội bộ
                 |
                 v
Authorization theo identity của caller và tài nguyên
                 |
                 v
Encode/parameterize theo output sink tiếp theo
                 |
                 v
Log metadata đã redact và trả kết quả
```

Nếu bất kỳ bước bắt buộc nào thất bại, response không được đi tiếp như dữ liệu hợp lệ. Ghi nhận lý do, áp dụng fallback đã được thiết kế và tránh trả chi tiết nội bộ cho client cuối.

## 14. Kiểm thử response từ service khác

Kiểm thử cần mô phỏng cả service hợp lệ, service lỗi và dữ liệu bị thao túng:

| Nhóm | Trường hợp | Kết quả mong đợi |
| --- | --- | --- |
| Service identity | Certificate, token, issuer hoặc audience không hợp lệ | Không chấp nhận kết nối/response theo policy |
| HTTP status | `4xx`, `5xx`, redirect ngoài policy | Xử lý đúng contract; không dùng body như response thành công |
| Content type | HTML hoặc JavaScript thay vì JSON | Từ chối trước khi parse theo schema JSON |
| Schema | Thiếu trường bắt buộc, sai kiểu hoặc trường lạ | Từ chối hoặc bỏ qua theo policy đã công bố |
| Range/cardinality | Số âm, quá lớn, array quá nhiều phần tử, string quá dài | Từ chối theo giới hạn |
| Business invariant | `paid` nhưng thiếu `paidAt`, tenant không khớp | Từ chối hoặc chuyển trạng thái điều tra |
| Identity binding | Response chứa customer ID khác request | Từ chối response không khớp |
| Mass assignment | Response thêm `role`, `isAdmin` hoặc `tenantId` | Không tự động cập nhật trường nhạy cảm |
| Output sink | String có markup, URL scheme lạ hoặc path traversal | Xử lý theo HTML/URL/path policy riêng |
| Resource exhaustion | Body lớn, JSON sâu, array khổng lồ | Dừng đọc/parse trong giới hạn |
| Freshness/replay | Timestamp cũ, sequence lặp hoặc response stale | Từ chối hoặc yêu cầu xác minh lại |
| Resilience | Timeout, retry và partial failure | Không fail open cho quyết định bảo mật |
| Logging | Body có token/PII hoặc CR/LF | Redact, giới hạn và log có cấu trúc |

Dùng contract test giữa provider và consumer để phát hiện thay đổi schema. Ngoài test provider, consumer cần có test độc lập cho dữ liệu không hợp lệ vì service nguồn có thể triển khai sai hoặc bị xâm nhập.

## 15. Danh sách rà soát khi triển khai

- Service nguồn có được xác thực bằng TLS/mTLS hoặc workload identity phù hợp không?
- Token có được kiểm tra issuer, audience, expiry và scope không?
- Response có được kiểm tra status, Content-Type, kích thước và thời gian không?
- JSON có được parse thành `unknown` rồi validate bằng schema rõ ràng không?
- Kiểu, độ dài, phạm vi, cardinality, enum và invariant giữa các trường có được kiểm tra không?
- ID, owner, tenant và trạng thái có được đối chiếu với security context đã xác thực không?
- Trường mới hoặc trường quyền có bị tự động ánh xạ vào model nội bộ không?
- URL, HTML, SQL, path, shell và log có được xử lý riêng tại từng sink không?
- Redirect, retry, replay và dữ liệu stale có policy rõ không?
- Response quá lớn, quá sâu hoặc sai định dạng có bị từ chối trong giới hạn tài nguyên không?
- Fallback khi upstream lỗi có fail closed đối với quyết định bảo mật không?
- Log có ghi đủ metadata điều tra nhưng che secret và PII không?
- Contract test có bao gồm response hợp lệ, sai schema và dữ liệu bị thao túng không?

Không coi response từ service khác là trusted tuyệt đối. Xác minh danh tính nguồn chỉ là bước đầu; service nhận phải kiểm tra hợp đồng, kiểu, phạm vi, quan hệ nghiệp vụ, quyền và cách sử dụng tiếp theo. Khi mỗi trust boundary có validation rõ ràng và dữ liệu được xử lý đúng theo output sink, lỗi hoặc dữ liệu độc hại từ một service khó lan thành lỗ hổng trong toàn hệ thống.
