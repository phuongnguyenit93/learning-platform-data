# Error response fail secure

> **Chương:** Case study API  
> **Mô-đun:** SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES  
> **Định hướng:** Vận dụng nguyên tắc thiết kế an toàn như đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu và xử lý lỗi theo hướng bảo vệ hệ thống. Thực hành xác định ranh giới tin cậy, giảm bề mặt tấn công và đánh giá quyết định kiến trúc trước khi triển khai.

## 1. Bối cảnh: một phản hồi lỗi có thể làm mất an toàn API như thế nào?

Khi một API gặp lỗi, hai câu hỏi xuất hiện cùng lúc:

1. **API nên trả điều gì cho người gọi?** Mã HTTP, định dạng, thông tin đủ để client xử lý mà không tiết lộ dữ liệu nhạy cảm.
2. **API đã làm gì trước khi trả lỗi?** Có bỏ qua kiểm soát xác thực/phân quyền, ghi dữ liệu, phát sự kiện hoặc tạo side effect không được phép hay không?

**Fail secure** trong ngữ cảnh API nghĩa là: khi không thể chứng minh đủ điều kiện để thực hiện hành động cần bảo vệ, hệ thống **không cấp thêm quyền hoặc thực hiện tác động trái chính sách**. Đồng thời, thông báo lỗi không tiết lộ bí mật, dữ liệu ngoài phạm vi hay cấu trúc nội bộ không cần thiết.

Ví dụ một API mở quyền học sau thanh toán có luồng bình thường:

```text
POST /api/v1/enrollments/{id}/activate
   -> xác thực access token
   -> xác minh quyền trên enrollment và tenant
   -> kiểm tra thanh toán đã hợp lệ
   -> cập nhật trạng thái trong transaction
   -> ghi outbox/audit
   -> trả kết quả
```

Nếu dịch vụ kiểm tra quyền bị timeout và code chạy `catch { return true; }` để "không làm hỏng trải nghiệm", request chưa được cấp quyền vẫn có thể được thực hiện. Đó là **fail-open**. Nếu code đã ghi trạng thái rồi mới phát hiện token sai và trả `403`, API vẫn thất bại về an toàn dù thông báo lỗi trông đúng.

### Mục tiêu học tập

Sau bài, người học có thể:

- Phân biệt **fail secure**, **fail closed**, **fail safe**, **availability** và **trải nghiệm lỗi**.
- Thiết kế phản hồi HTTP không lộ bí mật hoặc thông tin về tài nguyên ngoài quyền.
- Xác định thứ tự kiểm tra trước side effect và ranh giới transaction.
- Chọn hành vi khi IdP, PDP, KMS, cache, database, broker hoặc payment provider gặp sự cố.
- Xử lý retry, timeout, kết quả không xác định, idempotency và lỗi một phần.
- Viết middleware/error contract, test âm tính và fault-injection test cho một API.
- Review trường hợp "lỗi" nhưng vẫn cho phép cập nhật dữ liệu trái quyền.

## 2. Phân biệt bốn khái niệm thường bị nhầm

| Khái niệm | Ý nghĩa thực dụng | Ví dụ |
|---|---|---|
| **Fail secure** | Khi lỗi xảy ra, vẫn giữ bất biến bảo mật; không tự cấp quyền mới | PDP lỗi thì không thực hiện hoàn tiền chưa được phê duyệt |
| **Fail closed** | Mặc định từ chối khi chưa có quyết định cho phép | Không có policy hợp lệ thì trả DENY |
| **Fail safe** | Đưa hệ thống về trạng thái giảm nguy hiểm cho người hoặc tài sản; không phải lúc nào cũng đồng nghĩa với từ chối | Hệ thống thiết bị vật lý có thể cần một trạng thái vận hành an toàn riêng |
| **Graceful degradation** | Giảm chức năng nhưng duy trì phần vẫn có thể phục vụ an toàn | Catalog công khai hoạt động từ cache, còn export dữ liệu riêng tạm dừng |

Với API nghiệp vụ, *fail secure* là mục tiêu bảo mật; *fail closed* là một chiến thuật thông dụng. Không nên áp dụng một quy tắc "trả 403 cho tất cả" mà bỏ qua khả dụng. Một số tác vụ đọc công khai có thể tiếp tục hoạt động từ bản cache tin cậy, còn thao tác chuyển tiền hoặc thay quyền phải đợi bằng chứng đầy đủ.

**Trả mã lỗi đúng không tự chứng minh fail secure.** Cần kiểm tra cả side effect, quyết định quyền, dữ liệu phản hồi, log và việc client sẽ retry ra sao.

## 3. Case study xuyên suốt: API kích hoạt quyền học

Xét nền tảng học trực tuyến đa tenant. Dịch vụ `Enrollment API` nhận lệnh kích hoạt enrollment sau khi người học thanh toán. Có các thành phần:

- **Client:** học viên, ứng dụng mobile hoặc service gọi thay người dùng.
- **API Gateway:** TLS, định tuyến, kiểm tra giới hạn cơ bản và xác thực theo cấu hình.
- **Identity Provider (IdP):** xác minh/ngữ cảnh token và danh tính.
- **Authorization/PDP:** quyết định workload hoặc người dùng có quyền tác động vào enrollment nào.
- **Payment Service:** nguồn dữ liệu có thẩm quyền về trạng thái giao dịch.
- **Enrollment Database:** trạng thái enrollment, tenant, idempotency và outbox.
- **Message Broker:** phát sự kiện cho notification và các service khác.
- **Audit Pipeline:** ghi dấu vết quyết định mà không tiết lộ credential.

```mermaid
flowchart LR
  U["Học viên / client"] -->|HTTPS| G["Gateway"]
  G --> A["Enrollment API"]
  A --> I["IdP / token verifier"]
  A --> P["Authorization policy"]
  A --> DB[("Enrollment + idempotency DB")]
  A --> S["Payment state service"]
  DB --> O["Transactional outbox"]
  O --> Q["Event broker"]
  A --> L["Security telemetry"]
```

### Những lỗi có thể xuất hiện

1. Client không có token, token sai chữ ký hoặc đã hết hạn.
2. Token đúng nhưng user không có quyền với enrollment được yêu cầu.
3. Resource thuộc tenant khác; việc trả mã lỗi có thể làm lộ sự tồn tại của resource.
4. PDP timeout hoặc trả dữ liệu không đầy đủ.
5. Payment service không truy cập được, trạng thái thanh toán chưa rõ.
6. Database deadlock, transaction rollback hoặc request bị ngắt kết nối giữa chừng.
7. Broker không nhận được event sau khi DB commit.
8. Client retry sau timeout; request đầu có thể đã được xử lý thành công.
9. Middleware log toàn bộ header và response, vô tình ghi bearer token và thông tin thanh toán.
10. Handler trả lỗi chi tiết của SQL/KMS/stack trace trực tiếp cho client.

Mỗi trường hợp cần **hành vi bảo mật**, **hành vi nghiệp vụ** và **error response** rõ ràng.

## 4. Xác định tài sản, trust boundary và attacker model

### Tài sản cần bảo vệ

- Quyền học và quan hệ owner/tenant của enrollment.
- Trạng thái thanh toán, số tiền và mã giao dịch.
- Token, secret, khóa ký, service credential, cookie phiên.
- Metadata kiểm soát truy cập, policy và trạng thái thu hồi.
- Quyết định nghiệp vụ và các event/audit đã được phát hành.

### Những ranh giới quan trọng

| Ranh giới | Điều attacker có thể kiểm soát | Kiểm soát cần giữ khi lỗi |
|---|---|---|
| Internet → gateway | Method, URL, header, body, request timing | Limit kích thước, authentication, rate limit |
| Gateway → API | Route, forwarded headers, context truyền tiếp | Context xác thực không bị client giả, backend PEP |
| API → policy service | Network failure, stale response, trạng thái không rõ | Không tự biến lỗi thành ALLOW |
| API → payment | Timeout, kết quả chưa xác minh, retry | Không mặc định "đã thanh toán" |
| API → database | Race, deadlock, lỗi giữa transaction | Giao dịch nguyên tử, invariant, idempotency |
| DB → broker | Event bị lặp hoặc gửi chậm | Outbox/inbox, không mất hoặc lặp tác động trái quy tắc |
| API → log/trace | Exception chứa dữ liệu nhạy cảm | Sanitization, quyền xem log, hạn lưu |
| Tenant A → tenant B | Đổi resource ID hoặc tenant trong body | Kiểm tra resource thật, không lộ/ghi dữ liệu B |

Attacker không cần gây lỗi cho mọi thành phần: chỉ cần một nhánh exception có logic "cho qua" hoặc một bước ghi xảy ra **trước** khi kiểm tra quyền là đủ tạo bypass.

### Giả định cần ghi rõ

- IdP và PDP là những nguồn tin nào, có thể cache kết quả trong bao lâu?
- Enrollment ID có duy nhất toàn hệ thống hay chỉ trong phạm vi tenant?
- Payment Service được truy vấn qua operation nào; dữ liệu trả về có được xác thực và có tuổi tối đa không?
- Khi DB commit nhưng HTTP response bị mất, client dùng idempotency key nào?
- Có những đường kích hoạt quyền học khác ngoài HTTP (queue, admin, batch) hay không?
- Những lỗi nào cần trả `4xx`, lỗi nào nên `5xx`, lỗi nào không thể kết luận thao tác thành công hay thất bại?

## 5. Viết bất biến trước khi viết error handler

Bất biến là những điều API phải giữ ngay cả khi lỗi, timeout hoặc client hủy request.

| Mã | Bất biến | Bằng chứng cần kiểm tra |
|---|---|---|
| SEC-AUTH-01 | Không có principal hợp lệ thì không kích hoạt enrollment | Token verifier; DB giữ nguyên |
| SEC-AUTHZ-02 | Không có quyền trên resource và tenant thực thì không ghi thay đổi | Authorization decision; DB/side effects |
| SEC-PAY-01 | Không có trạng thái thanh toán đủ tin cậy thì không cấp quyền trả phí | Payment record phù hợp order/tenant |
| SEC-ERR-01 | Không đưa secret/PII hoặc stack trace vào lỗi công khai | Response schema và log sanitization |
| SEC-ERR-02 | Bị lỗi PDP/IdP/KMS không tạo quyết định ALLOW mới | Fault injection, policy check |
| SEC-TXN-01 | Error trước commit không để lại thay đổi một phần | Transaction và outbox |
| SEC-RETRY-01 | Retry cùng idempotency key không nhân đôi quyền hoặc event | Concurrent test và DB unique constraint |
| SEC-CROSS-01 | Người dùng tenant A không suy ra dữ liệu nhạy cảm của tenant B qua response | BOLA test và phân tích phân biệt lỗi |
| SEC-OPS-01 | Lỗi log/telemetry không trở thành điều kiện bỏ authentication | Test dependency failure và thiết kế audit |
| SEC-RES-01 | Giới hạn tải và timeout ngăn một request lỗi chiếm tài nguyên vô hạn | Rate/size/time budgets |

Một handler chỉ trả mã `500` nhưng đã bỏ qua `SEC-AUTHZ-02` vẫn không fail secure. Vì vậy **oracle của test** phải đọc trạng thái thật của hệ thống, không chỉ khẳng định status code.

## 6. Error contract: phân loại lỗi trước khi ánh xạ HTTP

Phân biệt các nhóm lỗi theo **nguyên nhân** và **khả năng client khắc phục**, thay vì trả `200` với `success=false` cho mọi trường hợp.

| Nhóm lỗi | Ví dụ | Cách xử lý |
|---|---|---|
| **Input không hợp lệ** | JSON lỗi, trường thiếu, kích thước quá lớn | Từ chối trước side effect, không phản chiếu dữ liệu nhạy cảm |
| **Chưa xác thực** | Thiếu token, token sai/hết hạn | Không cấp quyền; dùng response nhất quán |
| **Không được phép** | Principal hợp lệ nhưng thiếu scope/khác tenant | Từ chối, hạn chế tiết lộ về resource |
| **Xung đột trạng thái** | Enrollment đã hủy, version đổi | Không ghi đè; trả trạng thái lỗi đúng hợp đồng |
| **Giới hạn tần suất** | Caller vượt quota | Từ chối có kiểm soát và hướng retry hợp lệ |
| **Dependency unavailable** | PDP, payment, KMS, DB không truy cập được | Không giả định kết quả tích cực; có thể trả tạm thời |
| **Internal invariant error** | Code phát hiện trạng thái không thể xảy ra | Ngăn side effect, cảnh báo đội vận hành |
| **Unknown outcome** | Client timeout sau commit | Cho tra cứu bằng idempotency key/trạng thái nghiệp vụ |

Một service có thể che khác biệt giữa "không tồn tại" và "không có quyền xem" để chống enumeration. Ngược lại, trong tài nguyên mà client đã được xác thực đầy đủ và có quyền biết trạng thái, việc phân biệt có thể hữu ích. Quyết định phải nhất quán theo chính sách, không phụ thuộc ngẫu nhiên vào thứ tự của các middleware.

## 7. Ánh xạ mã HTTP một cách an toàn

| HTTP status | Tình huống điển hình | Lưu ý bảo mật và khả dụng |
|---|---|---|
| `400 Bad Request` | Cấu trúc request sai, thiếu trường bắt buộc | Không xuất raw body/stack trace; giới hạn kích thước |
| `401 Unauthorized` | Chưa có xác thực hợp lệ cho tài nguyên cần xác thực | Có thể dùng `WWW-Authenticate` đúng scheme và hợp đồng; tránh lộ bí mật |
| `403 Forbidden` | Xác thực hợp lệ nhưng không được phép | Không lộ thông tin của resource khác tenant |
| `404 Not Found` | Resource không tồn tại, hoặc ẩn resource ngoài quyền theo policy | Thống nhất ý nghĩa và tránh leak qua body/timing nếu threat model cần |
| `409 Conflict` | Trạng thái hoặc version hiện tại xung đột | Không cung cấp trạng thái nhạy cảm cho caller không có quyền |
| `413 Content Too Large` | Body vượt giới hạn | Giới hạn trước khi parse hoặc giữ request lớn trong bộ nhớ |
| `415 Unsupported Media Type` | Content-Type không được API hỗ trợ | Không tự fallback parser không an toàn |
| `422 Unprocessable Content` | Nội dung có cú pháp hợp lệ nhưng không đáp ứng quy tắc xử lý | Chỉ sử dụng khi hợp đồng API phân biệt được 400/422 |
| `429 Too Many Requests` | Vượt rate limit/quota | Có thể cung cấp `Retry-After` phù hợp, không lộ quota của tenant khác |
| `500 Internal Server Error` | Lỗi không dự kiến ở server | Response trung tính; log nội bộ có kiểm soát |
| `502 Bad Gateway` | Proxy/gateway nhận upstream response không hợp lệ | Không trả nguyên upstream stack trace |
| `503 Service Unavailable` | Phụ thuộc không khả dụng, không thể xử lý an toàn | Có thể báo retry thích hợp; không chuyển thành ALLOW |
| `504 Gateway Timeout` | Gateway không nhận upstream response kịp thời | Không khẳng định thao tác chắc chắn chưa commit |

Các mã trên là **gợi ý mapping**, không phải lệnh phải dùng trong mọi trường hợp. Ví dụ nếu policy service lỗi, có thể trả `503` vì đây là lỗi hạ tầng, đồng thời **từ chối thực hiện thao tác**. Không nhất thiết trả `403` vì principal thật có thể được phép; việc phân biệt giúp client và đội vận hành tránh hiểu sai.

### Hai lỗi cần tránh

1. **Trả 200 khi thao tác thất bại và không có hợp đồng rõ ràng.** Client và monitoring có thể coi request thành công, rồi không retry hoặc cập nhật trạng thái sai.
2. **Trả 401/403 trước khi xác minh quyền theo cách tiết lộ object.** Nếu body cho biết owner, tên user hoặc trạng thái tài nguyên ngoài quyền, mã lỗi không đủ che lộ.

## 8. Thứ tự kiểm tra: tránh side effect trước authorization

Với thao tác nhạy cảm, một trình tự an toàn thường là:

```mermaid
flowchart TD
  A["Request"] --> B["Giới hạn kích thước/header/rate cơ bản"]
  B --> C["Verify authentication và nguồn context"]
  C --> D{"Principal hợp lệ?"}
  D -->|Không| E["Reject: 401 hoặc lỗi xác thực thích hợp"]
  D -->|Có| F["Parse/validate có giới hạn"]
  F --> G["Load resource qua tenant scope an toàn"]
  G --> H{"Action/resource được phép?"}
  H -->|Không| I["Reject: 403/404"]
  H -->|Có| J["Verify payment + business invariant"]
  J --> K{"Đủ điều kiện?"}
  K -->|Không/không rõ| L["Reject/temporary failure"]
  K -->|Có| M["Atomic idempotent transaction"]
  M --> N["Commit + outbox + kết quả"]
```

Có thể kiểm tra **giới hạn kích thước request, header, rate limit, phương thức** trước authentication để giảm DoS. Nhưng không nên thực hiện các phép truy vấn/validation làm lộ tình trạng tài khoản hoặc tài nguyên ngoài quyền trước khi quyết định điều kiện xác thực tương ứng.

### Một thứ tự nguy hiểm

```typescript
// Chống chỉ định: ghi trước, kiểm tra quyền sau.
await database.activateEnrollment(request.body.enrollmentId);

if (!await authz.canActivate(request.user, request.body.enrollmentId)) {
  return response.status(403).json({ error: "forbidden" });
}
```

Phản hồi `403` không xóa được tác động đã xảy ra. Nếu DB, audit hoặc event được cập nhật trước, cần thiết kế transaction và thứ tự kiểm tra khác.

### Một thứ tự an toàn hơn

1. Xây dựng principal đã xác thực, không tin `X-User-Id`/`tenantId` do caller khai.
2. Load resource đúng scope, xác minh quyền.
3. Kiểm tra trạng thái nghiệp vụ bằng nguồn đủ tin cậy.
4. Đưa những điều kiện cần nhất quán vào transaction hoặc cơ chế cập nhật có điều kiện.
5. Commit cùng idempotency state/outbox khi phù hợp.
6. Chỉ sau commit được xác nhận mới trả trạng thái thành công; nếu kết quả không rõ thì không khẳng định chưa xử lý.

## 9. Chống lộ thông tin qua error response

Thông tin hữu ích cho developer nội bộ **không mặc định** an toàn khi trả cho client không tin cậy.

### Những dữ liệu không nên xuất trong lỗi công khai

- Stack trace, tên lớp, đường dẫn file hoặc dòng code.
- SQL statement, connection string, database/table names, cấu trúc schema nhạy cảm.
- Bearer token, cookie, refresh token, API key, private key, password, OTP.
- Nội dung request/response của dịch vụ thanh toán có PII hoặc secret.
- Tên tài khoản, email, tenant, vai trò hoặc trạng thái của đối tượng ngoài quyền.
- Tên máy nội bộ, IP riêng, chi tiết KMS/IdP, phiên bản thư viện hỗ trợ fingerprinting ngoài nhu cầu.
- Data dump hoặc serialize trực tiếp đối tượng `Error`, `request` hay `config`.

### Các kênh rò rỉ ngoài JSON body

- HTTP header như `Server`, `X-Debug-Error`, `X-Stack`.
- Redirect Location chứa token hoặc dữ liệu private trong query string.
- `WWW-Authenticate` có error description chi tiết quá mức.
- Thông báo xác thực khác nhau cho email "có tài khoản" và "không có tài khoản" dẫn đến account enumeration.
- Response time khác biệt rõ giữa tài nguyên tồn tại và không tồn tại.
- Webhook callback, email thông báo lỗi hoặc log mà client có quyền đọc.
- CORS và caching không nhất quán khiến phản hồi lỗi riêng của user A bị phát lại cho user B.

**Giảm thông tin trong public error** là một kiểm soát, nhưng log nội bộ vẫn cần đủ chi tiết điều tra qua correlation ID và mã nguyên nhân. Log không được giữ secret chỉ vì người ngoài không trực tiếp đọc được.

## 10. Error contract có cấu trúc và correlation ID

Một lựa chọn phổ biến là định dạng **Problem Details for HTTP APIs** (`application/problem+json`, RFC 9457). Không bắt buộc mọi API dùng chuẩn này, nhưng một hợp đồng lỗi ổn định giúp client xử lý nhất quán.

Ví dụ lỗi quyền không đủ, cố ý không trả tên tài nguyên:

```http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: req_c8d24f1d

{
  "type": "https://api.example.org/problems/access-denied",
  "title": "Không được phép thực hiện thao tác",
  "status": 403,
  "detail": "Yêu cầu không được chấp nhận theo quyền truy cập hiện tại.",
  "instance": "urn:request:req_c8d24f1d"
}
```

**Đây là ví dụ cấu trúc response**, không chứa request thật và không phải mọi trường đều nên dùng ở mọi môi trường. URI trong `type` phải trỏ đến tài liệu chung, không lộ chi tiết account hay cấu hình.

### Quy tắc cho mã lỗi

- **Mã công khai**: ổn định, có thể dùng cho client (`ACCESS_DENIED`, `INVALID_REQUEST`, `TEMPORARILY_UNAVAILABLE`).
- **Mã nội bộ**: đủ chi tiết cho vận hành (`PDP_TIMEOUT`, `PAYMENT_STATE_STALE`, `DB_DEADLOCK`), không nhất thiết xuất công khai.
- **Correlation ID**: do trusted ingress sinh/chuẩn hóa và truyền theo trace; không coi ID do client gửi là bằng chứng danh tính.
- **Localization**: dựa vào error code, tránh client parse nội dung câu tiếng Việt/tiếng Anh để quyết định nghiệp vụ.
- **Cache**: phản hồi gắn với principal hoặc resource riêng tư nên đặt chính sách lưu cache phù hợp; `no-store` thường hợp lý cho lỗi nhạy cảm.
- **Versioning**: thay đổi định dạng có kiểm tra khả năng tương thích client.

Error response có thể nêu hành động an toàn: đăng nhập lại, yêu cầu quyền, thử lại sau, hoặc dùng idempotency key để kiểm tra trạng thái. Không tiết lộ thông tin khiến attacker chọn đích dễ tấn công hơn.

## 11. Phân biệt 401, 403 và 404 mà không tạo enumeration

Giả sử có URL `GET /api/v1/submissions/{id}`.

- Request không có credential hợp lệ: trả `401` theo hợp đồng xác thực.
- Request có principal hợp lệ nhưng tài nguyên không thuộc quyền: có thể trả `403` hoặc `404` để tránh xác nhận sự tồn tại, theo policy đã thống nhất.
- Request có quyền tra cứu nhưng tài nguyên không tồn tại: thường `404`.
- Request có quyền xem nội dung: `200` kèm dữ liệu đã lọc.

### Hai quy tắc khó

1. **Không truy vấn và trả trạng thái chi tiết của tài nguyên ngoài quyền.** Một `404` không cứu được việc response body chứa `"owner": "teacher-b"`.
2. **Không trộn thiếu quyền với lỗi hạ tầng theo cách đánh lừa client.** Nếu PDP timeout, trả `503`/trạng thái tạm thời có thể chính xác hơn `403`, dù side effect đều bị chặn.

Trong một số API, trả `404` nhất quán cho cả "không tồn tại" và "ngoài quyền" giúp giảm lộ object existence. Tuy nhiên cần kiểm thử timing, cache, log được client nhìn thấy và message difference nếu mức độ rủi ro yêu cầu.

### Authentication error và account enumeration

Đối với login, password reset và recovery, thông báo khác biệt như `"Email này chưa đăng ký"` có thể giúp dò tài khoản. Nên dùng thông điệp trung tính và quy trình gửi email/recovery nhất quán, đồng thời theo dõi rate limit và chống abuse. Không làm mất khả năng hỗ trợ hợp lệ: cung cấp luồng xác minh danh tính được thiết kế riêng, không tiết lộ dữ liệu qua endpoint công khai.

## 12. Dependency failure: IdP, PDP, KMS, payment và database

Khi một dependency không khả dụng, điều nguy hiểm là code tự biến **unknown** thành **allowed**.

| Dependency lỗi | Anti-pattern | Hành vi bảo vệ |
|---|---|---|
| IdP/Token issuer | Cho phép request mới không token vì không xác minh được | Không chấp nhận identity chưa verify; dùng public keys/cached proofs theo policy |
| PDP/authorization | `catch { return true }` | Không cấp quyền mới; có thể dùng quyết định hợp lệ còn TTL và đúng ngữ cảnh |
| KMS/signature verifier | Bỏ chữ ký để webhook hoạt động | Từ chối/quarantine message chưa verify; retry an toàn |
| Payment service | Coi timeout là đã thanh toán | Không cấp quyền nếu chưa có bằng chứng từ nguồn thẩm quyền |
| Database | Đã bắt đầu viết nhưng xử lý lỗi rồi trả success | Transaction/constraint, không xác nhận thành công khi chưa biết commit |
| Message broker | Bỏ event audit/notification mà coi toàn bộ workflow chắc chắn hoàn tất | Outbox và semantics rõ cho tác động phụ |
| Rate limiter | Tự chuyển sang unlimited | Fallback có giới hạn đã được phê duyệt hoặc hạn chế thao tác |
| Feature/config service | Dùng `allowAll` làm default khi không có config | Secure default, từ chối startup/operation cần policy |
| Secrets manager | Lấy secret mặc định dùng chung | Không tự nâng quyền hoặc chuyển sang credential yếu |

### Quyết định với cache

Cache có thể hỗ trợ khả dụng, nhưng khóa cache phải ràng buộc principal, action, resource, tenant, policy version và thời hạn thích hợp. Cache `ALLOW` của user A trên resource X không thể được dùng cho user B, resource Y hoặc môi trường production khác.

Nếu quyền vừa bị thu hồi, cơ chế invalidation và độ trễ áp dụng là một phần threat model. Với thao tác rủi ro cao như hoàn tiền, đổi MFA hoặc cấp vai trò admin, có thể cần nguồn quyền hiện thời hơn so với đọc nội dung công khai.

### Kết luận khi không thể xác minh thanh toán

Một khoản thanh toán có thể đã hoàn thành ở provider, nhưng nếu không truy vấn hoặc xác minh được thì API không được **giả định** thanh toán thành công. Có thể trả lỗi tạm thời hoặc trạng thái `pending verification`, rồi retry bằng job có kiểm soát sau khi nhận được chứng cứ xác thực.

## 13. Trạng thái lỗi phải nhất quán với giao dịch

Lỗi có thể xảy ra **trước**, **trong** hoặc **sau** khi transaction commit.

| Điểm lỗi | Tình trạng có thể có | Điều cần làm |
|---|---|---|
| Trước transaction | Chưa có tác động nghiệp vụ | Từ chối an toàn, không ghi sự kiện thành công |
| Trong transaction trước commit | Một số thay đổi chưa commit | Rollback hoặc để DB bảo đảm atomicity |
| Sau commit nhưng trước response | Thao tác đã thành công, client chưa biết | Idempotency/truy vấn trạng thái, tránh thực thi lần nữa |
| Sau commit nhưng trước broker publish | DB đổi nhưng event chưa phát | Transactional outbox hoặc cơ chế đảm bảo đồng bộ đã chọn |
| Khi gửi response | Client mất kết nối, server có thể đã thành công | Không khẳng định không có side effect; retry với cùng key |
| Trong xử lý hậu kỳ | Notification/audit phụ lỗi | Không tự hoàn tác nghiệp vụ nếu không có thiết kế bù phù hợp |

### Transactional outbox

Thay vì cập nhật DB rồi gọi broker trực tiếp trong cùng handler và hy vọng cả hai thành công, có thể ghi **trạng thái nghiệp vụ** cùng **outbox record** trong một transaction. Worker riêng sẽ phát outbox; consumer phải xử lý idempotent vì có thể nhận lại.

```mermaid
sequenceDiagram
  participant C as Client
  participant A as Enrollment API
  participant D as Database
  participant W as Outbox Worker
  participant Q as Broker
  C->>A: Activate + Idempotency-Key
  A->>A: Authenticate + authorize + verify payment
  A->>D: Atomic change + idempotency + outbox
  D-->>A: COMMIT OK
  A-->>C: Success / operation ID
  W->>D: Poll pending outbox
  D-->>W: Event to publish
  W->>Q: Publish event
  Q-->>W: Broker ACK
  W->>D: Mark sent
```

Nếu worker crash sau broker ACK nhưng trước khi đánh dấu `sent`, một event có thể được gửi lại. Consumer dùng inbox/dedupe hoặc quy tắc idempotency để tránh tác động trùng.

### Không ngụy tạo trạng thái commit

Khi DB timeout đúng lúc commit, kết quả có thể **không rõ** từ góc nhìn server/client. Không nên tự trả "thao tác chắc chắn thất bại" rồi để client tạo lệnh mới không cùng idempotency key. Cần hợp đồng tra cứu theo operation ID/key hoặc retry an toàn.

## 14. Idempotency: lỗi mạng không được nhân đôi tác động

Một API thay trạng thái quan trọng có thể nhận cùng request nhiều lần do client retry sau timeout hoặc gateway tự retry.

### Hợp đồng idempotency tối thiểu

- Client gửi `Idempotency-Key` khó trùng trong phạm vi đã định.
- Server ràng buộc khóa với **verified principal/tenant, operation và request digest**.
- Insert/reserve key bằng thao tác nguyên tử; không dựa vào bộ nhớ từng process.
- Với khóa đã hoàn tất và cùng payload, trả kết quả đã lưu hoặc trạng thái tương đương.
- Với khóa trùng nhưng payload khác, từ chối/xung đột; không áp lệnh mới.
- Với thao tác đang xử lý, chờ/trả trạng thái phù hợp, không tạo hai transaction song song.
- Quy định TTL phù hợp với cửa sổ retry và hậu quả của tác vụ; không xóa dedupe quá sớm.
- Giữ business invariant riêng: một order không được cấp quyền hai lần chỉ vì attacker đổi idempotency key.

### Mẫu kiểm soát tại DB

```sql
-- Minh họa bảng có khóa phạm vi, không phải toàn bộ schema production.
CREATE TABLE api_idempotency (
    tenant_id       text NOT NULL,
    principal_id    text NOT NULL,
    operation       text NOT NULL,
    key_value       text NOT NULL,
    request_digest  text NOT NULL,
    state           text NOT NULL,
    response_ref    text,
    created_at      timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, principal_id, operation, key_value)
);
```

Trong nghiệp vụ cấp quyền, còn cần constraint hoặc cập nhật có điều kiện theo enrollment/order để không ghi lặp khi client dùng key khác. Với side effect bên ngoài như thanh toán, nên chuyển idempotency key xuống provider nếu có hợp đồng hỗ trợ; không suy luận một transaction DB có thể rollback một giao dịch đã thành công ở hệ thống ngoài.

## 15. Code mẫu: Error Contract và phân loại lỗi

Đoạn mã sau mô tả kiến trúc cho API TypeScript/Express. Đây là **mẫu minh họa**, chưa bao gồm triển khai đầy đủ của identity provider, policy engine, database hay hạ tầng.

```typescript
type PublicCode =
  | "INVALID_REQUEST"
  | "AUTHENTICATION_REQUIRED"
  | "ACCESS_DENIED"
  | "RESOURCE_UNAVAILABLE"
  | "CONFLICT"
  | "RATE_LIMITED"
  | "TEMPORARILY_UNAVAILABLE"
  | "INTERNAL_ERROR";

class AppError extends Error {
  constructor(
    readonly code: PublicCode,
    readonly httpStatus: number,
    readonly internalCauseCode: string,
    readonly retryable: boolean = false,
  ) {
    super(code);
  }
}

const publicTitles: Record<PublicCode, string> = {
  INVALID_REQUEST: "Yêu cầu không hợp lệ",
  AUTHENTICATION_REQUIRED: "Cần xác thực",
  ACCESS_DENIED: "Không được phép",
  RESOURCE_UNAVAILABLE: "Không tìm thấy tài nguyên",
  CONFLICT: "Yêu cầu xung đột với trạng thái hiện tại",
  RATE_LIMITED: "Quá giới hạn yêu cầu",
  TEMPORARILY_UNAVAILABLE: "Dịch vụ tạm thời không khả dụng",
  INTERNAL_ERROR: "Không thể hoàn thành yêu cầu",
};

function mapUnknownError(error: unknown): AppError {
  if (error instanceof AppError) return error;
  // Không serialize trực tiếp exception bên ngoài tới client.
  return new AppError("INTERNAL_ERROR", 500, "UNEXPECTED_EXCEPTION");
}
```

**Không để client chọn `httpStatus` hoặc `internalCauseCode`**. Chỉ những code path phía server được kiểm soát mới tạo loại lỗi này; một trường input tên `errorCode` không được tự quyết định response.

### Global error middleware minh họa

```typescript
type RequestContext = { requestId: string; path: string };

function sendSafeProblem(
  res: any,
  context: RequestContext,
  rawError: unknown,
): void {
  const failure = mapUnknownError(rawError);

  // Lưu metadata hạn chế cho điều tra, không ghi Error stack/request body
  // ra kênh log có thể bị client truy cập.
  securityLogger.record({
    requestId: context.requestId,
    route: context.path,
    causeCode: failure.internalCauseCode,
    status: failure.httpStatus,
  });

  const typePath = failure.code.toLowerCase().replaceAll("_", "-");
  res.setHeader("Content-Type", "application/problem+json");
  res.setHeader("Cache-Control", "no-store");
  res.setHeader("X-Request-Id", context.requestId);
  res.status(failure.httpStatus).json({
    type: "https://api.example.org/problems/" + typePath,
    title: publicTitles[failure.code],
    status: failure.httpStatus,
    code: failure.code,
    instance: "urn:request:" + context.requestId,
  });
}
```

Mẫu này không tạo `detail` theo raw exception. Với operation có ý nghĩa retry, API có thể bổ sung `Retry-After` hoặc đường tra cứu operation status; cần giới hạn và kiểm soát thông tin trả ra. `requestId` phải được tạo/xác nhận định dạng ở ingress đáng tin, không phản chiếu chuỗi tùy ý từ client.

### Chú ý lỗi trong chính error handler

Nếu `securityLogger.record` ném exception, middleware vẫn cần **không rò raw stack hoặc chuyển thành ALLOW**. Có thể cô lập telemetry best-effort với dự phòng có kiểm soát, hoặc với sự kiện kiểm toán bắt buộc phải thiết kế ghi log bền vững trong transaction/outbox trước khi commit. Không nên để logging đồng bộ gây lặp vô hạn khi chính logging bị lỗi.

## 16. Code mẫu: fail secure tại API kích hoạt enrollment

```typescript
type VerifiedPrincipal = {
  userId: string;
  tenantId: string;
  scopes: ReadonlySet<string>;
};
type ActivateCommand = {
  enrollmentId: string;
  idempotencyKey: string;
};

async function activate(
  principal: VerifiedPrincipal,
  command: ActivateCommand,
): Promise<{ operationId: string }> {
  if (!principal.scopes.has("enrollment:activate")) {
    throw new AppError("ACCESS_DENIED", 403, "MISSING_SCOPE");
  }

  // Kết quả từ hệ thống quyền: ALLOW, DENY hoặc UNAVAILABLE.
  const decision = await policyService.canActivate(
    principal.userId,
    principal.tenantId,
    command.enrollmentId,
  );
  if (decision.kind === "UNAVAILABLE") {
    throw new AppError(
      "TEMPORARILY_UNAVAILABLE", 503, "PDP_UNAVAILABLE", true
    );
  }
  if (decision.kind !== "ALLOW") {
    throw new AppError("ACCESS_DENIED", 403, "AUTHZ_DENY");
  }

  // Cần đối chiếu resource, tenant và trạng thái thật ở bước ghi.
  return db.transaction(async tx => {
    const enrollment = await tx.lockEnrollment(
      command.enrollmentId, principal.tenantId
    );
    if (!enrollment) {
      throw new AppError("RESOURCE_UNAVAILABLE", 404, "NOT_VISIBLE");
    }

    const settled = await tx.hasVerifiedSettledPayment(
      enrollment.orderId, principal.tenantId
    );
    if (!settled) {
      throw new AppError("CONFLICT", 409, "PAYMENT_NOT_SETTLED");
    }

    // reserveOperation phải thực hiện nguyên tử và đối chiếu payload digest.
    const operation = await tx.reserveOperation({
      principal, command, action: "enrollment:activate",
    });

    if (operation.kind === "CONFLICT") {
      throw new AppError("CONFLICT", 409, "IDEMPOTENCY_CONFLICT");
    }
    if (operation.kind === "ALREADY_COMPLETED") {
      return { operationId: operation.operationId };
    }

    await tx.activateEnrollmentIfPending(enrollment.id);
    await tx.insertOutboxEvent("enrollment.activated", enrollment.id);
    await tx.markOperationCompleted(operation.operationId);
    return { operationId: operation.operationId };
  });
}
```

Đây là **pseudocode định hướng**: `VerifiedPrincipal` chỉ được tạo sau token verification; `decision.kind` phải là giá trị đã xác minh từ PDP; `lockEnrollment` phải giới hạn tenant và bảo vệ concurrency. Trường hợp policy thay đổi trong transaction cần mô hình consistency được định nghĩa trước. Nếu payment service được gọi trực tiếp thay vì đọc record đã đối soát, phải xử lý timeout thành **unknown/not verified**, không ép thành `false` rồi hiểu chắc chắn chưa thanh toán.

**Điểm thiết kế:** mọi nhánh lỗi trước commit đều không thực hiện side effect. Các thay đổi cần nguyên tử nằm trong transaction, và kết quả đã commit có thể được tra cứu theo operation ID.

## 17. Xử lý lỗi từ hệ thống ngoài: không phản chiếu và không tự cấp quyền

API có thể nhận lỗi từ payment provider, identity service, email provider hoặc database. Không nên gắn nguyên `error.message` của upstream vào response công khai.

### Ví dụ ánh xạ

| Upstream signal | Tình trạng thực tế | Public response gợi ý |
|---|---|---|
| Provider trả "payment declined" đã được xác minh | Thanh toán không thành công | `409`/mã nghiệp vụ chung theo hợp đồng |
| Provider không phản hồi | Chưa biết thanh toán đã xảy ra hay chưa | `503` hoặc trạng thái pending với operation ID |
| PDP trả DENY đã xác minh | Principal không được phép | `403` hoặc `404` theo policy |
| PDP không có phản hồi | Chưa có bằng chứng ALLOW | `503`; không ghi thay đổi |
| KMS không có key cần thiết | Không thể xác minh signature | `503` hoặc reject message theo giao thức |
| DB deadlock | Transaction có thể rollback/retry phía server | `503` hoặc lỗi tạm thời có giới hạn |
| Broker reject publish | Dữ liệu có thể đã commit | Outbox retry, không khẳng định toàn bộ operation thất bại |
| Email provider rate limited | Notification chưa được gửi | Retry job với backoff; không tái kích hoạt enrollment |

### Tách lỗi nghiệp vụ và lỗi hạ tầng

"Không có quyền" khác với "không xác minh được quyền". "Chưa thanh toán" khác với "không liên hệ được nguồn thanh toán". Việc quy tất cả thành `403` hoặc `409` gây nhầm lẫn cho client và khiến đội vận hành khó tìm nguyên nhân.

Tuy nhiên không nên tiết lộ phân biệt nhạy cảm khi người gọi **không có quyền biết**. Policy thông tin công khai phải đặt ở phía server theo ranh giới tin cậy.

## 18. Rate limiting, quota và lỗi bảo vệ tài nguyên

Khi bị spam request sai, một API có thể tốn rất nhiều CPU cho parse, xác minh chữ ký, DB lookup hoặc lỗi được log liên tục. Fail secure bao gồm **không để luồng lỗi trở thành công cụ DoS**.

### Lớp kiểm soát

- Limit kích thước header, body và JSON depth trước các thao tác tốn tài nguyên.
- Rate limit theo IP/kết nối ở ingress khi thích hợp, kết hợp theo client ID/principal/tenant ở lớp đã xác thực.
- Có giới hạn concurrency, connection pool, thời gian giữ transaction, queue depth và retry budgets.
- Không tính toán hash/chữ ký tốn kém trên payload không giới hạn.
- Đặt timeout cho IdP/PDP/payment nhưng không chuyển timeout thành ALLOW.
- Với lỗi quá tải, trả `429` hoặc `503` theo nguyên nhân và chính sách, có thể kèm `Retry-After`.
- Dùng exponential backoff có jitter cho client hợp lệ, tránh đồng loạt retry gây thác lỗi.
- Giới hạn lỗi được ghi log cùng một loại khi bị flood, nhưng giữ tín hiệu quan trọng.

### Fallback không được trở thành unlimited

Nếu Redis rate limiter ngừng hoạt động, không mặc định bỏ hết giới hạn ở endpoint nhạy cảm. Có thể dùng local limit bảo thủ, quota dự phòng hoặc tạm hạn chế một số hành động. Phương án phụ thuộc khả dụng cần được thiết kế và kiểm thử **trước sự cố**, không thêm một nhánh `if (redisDown) return allow` tùy hứng.

## 19. API bất đồng bộ: phản hồi 202 và kết quả cuối cùng

Một số thao tác mất thời gian: export dữ liệu, quét virus, phát hành chứng chỉ, import danh sách người dùng hoặc đối soát thanh toán. API có thể dùng `202 Accepted` khi **đã chấp nhận một công việc có kiểm soát**, nhưng chưa hoàn thành.

### Hợp đồng tham khảo

```text
POST /api/v1/exports
Authorization: Bearer <access-token>
Idempotency-Key: <opaque-id>

202 Accepted
Location: /api/v1/operations/op_7b9c
{
  "operationId": "op_7b9c",
  "state": "queued"
}
```

**Điều kiện để trả 202:** yêu cầu đã vượt qua những kiểm soát bắt buộc tại thời điểm nhận và việc xếp hàng đã được ghi bền vững theo hợp đồng. Không trả 202 chỉ vì code bắt đầu một promise trong bộ nhớ rồi có thể mất khi process chết.

### Trong worker

- Xác minh nguồn job và context đã được phê duyệt, không tin mỗi `tenantId` do client truyền.
- Có thể cần recheck authorization/ownership tại thời điểm export nếu quyền/tài nguyên đã thay đổi.
- Không ghi dữ liệu chưa lọc vào shared bucket trước khi xác minh.
- Ghi trạng thái `queued/running/completed/failed` bằng state machine; lỗi phải có mã an toàn.
- Signed URL cho kết quả export chỉ cho đúng principal/resource và thời hạn; không trả URL qua response lỗi ngoài quyền.
- Có idempotency, timeout, retry và cách xử lý partial results rõ ràng.

### Tránh "lỗi trả sau" nhưng dữ liệu đã lộ

Nếu worker xuất tệp đầy đủ của nhiều tenant trước khi lọc quyền rồi mới phát hiện lỗi và trả `failed`, dữ liệu có thể đã nằm trong bucket hoặc log. Cần ràng buộc quyền, truy vấn và nơi lưu **trước khi** tạo artifact, không chỉ xóa sau.

## 20. Logging và audit: chi tiết cho operator, an toàn cho caller

### Hai tầng thông tin

**Public error:**

- Mã lỗi ổn định, title trung tính.
- HTTP status đúng, request ID.
- Gợi ý hành động không tiết lộ dữ liệu nhạy cảm.
- Không có token, SQL, stack trace, account enumeration hoặc secret.

**Internal audit/telemetry:**

- Request ID, trace ID và service/route đã chuẩn hóa.
- Danh tính đã xác minh ở mức cần thiết, tenant class, action, resource category.
- Internal cause code, policy version, quyết định ALLOW/DENY/UNAVAILABLE.
- Idempotency/operation ID và tình trạng transaction/outbox.
- Chỉ số latency, timeouts, retry count, upstream dependency status.
- Thay đổi config, trust root, policy và break-glass.

### Kiểm soát log

- Phân quyền truy cập và thời hạn giữ log.
- Redact `Authorization`, `Cookie`, API key, password, OTP, session ID và body nhạy cảm.
- Với dữ liệu người dùng, ưu tiên định danh tối thiểu, tránh lưu nội dung tài liệu hoặc phản hồi DB.
- Không đưa exception thô vào client-side telemetry có thể bị người dùng khác truy cập.
- Đảm bảo correlation ID không trở thành cách đọc toàn bộ log bởi bất kỳ người có ID đó.
- Với audit bắt buộc cho giao dịch nhạy cảm, cần thiết kế ghi bền vững hoặc outbox; không coi log best-effort là đầy đủ bằng chứng.

**Lưu ý:** nếu audit pipeline chết, hành vi nghiệp vụ phải dựa trên rủi ro và hợp đồng; không tự bỏ kiểm tra quyền. Có thao tác cần dừng khi không thể đảm bảo audit bắt buộc, trong khi thao tác khác có thể ghi outbox cục bộ rồi chuyển sau.

## 21. Những anti-pattern điển hình

| Anti-pattern | Vì sao không fail secure | Hướng khắc phục |
|---|---|---|
| `catch { return true; }` trong authorization | Timeout thành ALLOW | Quyết định DENY/UNAVAILABLE rõ ràng |
| Trả `403` sau khi DB commit | Tác động trái quyền đã xảy ra | Authn/authz trước commit và kiểm tra tại transaction |
| `res.json(error)` hoặc `err.stack` | Lộ nội bộ/secret | Error mapping, public schema và redact |
| Trả `200 success=false` với mọi lỗi | Monitoring/client hiểu sai | HTTP status + mã lỗi hợp đồng |
| Có quyền trên route = có quyền trên object | BOLA/IDOR, chéo tenant | Resource-level authorization |
| Mọi lỗi trả `404` | Che cả lỗi hạ tầng và khó phục hồi | Phân biệt internal causes; public policy thống nhất |
| Retry request không idempotency | Nhân đôi side effect khi timeout | Idempotency key + unique business constraint |
| Gateway chỉ verify, backend tin header tự khai | Có đường bypass gateway | Authenticated context, PEP ở service |
| Cache ALLOW chỉ theo user ID | Dùng lại quyền trên tài nguyên khác | Cache theo principal/action/resource/context |
| Log toàn bộ raw request khi lỗi | Credential/PII vào log | Redaction và data minimization |
| Broker lỗi thì xóa hết transaction | Có thể đã hoàn thành downstream | Outbox, trạng thái rõ và bù có kiểm soát |
| PDP lỗi thì trả success để giữ UX | Không có bằng chứng cấp quyền | Safe degradation và status tạm thời |

Mỗi anti-pattern nên được chuyển thành một **test âm tính** chứ không chỉ một quy tắc code review.

## 22. Ma trận kiểm thử xác thực, phân quyền và bảo mật phản hồi

| Test | Input/tình huống | Kết quả HTTP mong đợi | Trạng thái thực phải bảo đảm |
|---|---|---|---|
| Thiếu token | Không có Authorization cho endpoint private | `401` | Enrollment không đổi |
| Token sai chữ ký | JWT giả hoặc khóa ngoài trust root | `401` | Không đọc/ghi tài nguyên nhạy cảm |
| Token hết hạn | `exp` đã qua | `401` | Không thay trạng thái |
| Sai audience | Token hợp lệ cho API khác | `401` hoặc mapping xác thực đã định | Không thay trạng thái |
| Thiếu scope | Principal hợp lệ không có `enrollment:activate` | `403` | Không ghi enrollment/outbox |
| Sai tenant | User A dùng enrollment B | `403`/`404` theo policy | Không rò metadata hoặc ghi B |
| Resource không tồn tại | ID hợp lệ nhưng không có record | `404` sau scope phù hợp | Không side effect |
| Không thanh toán | Order chưa có payment đã xác minh | `409` hoặc lỗi nghiệp vụ | Không kích hoạt |
| PDP timeout | Không nhận được quyết định | `503` theo hợp đồng | Không tự ALLOW |
| Payment timeout | Không có xác nhận từ nguồn thẩm quyền | `503`/pending | Không tự kích hoạt |
| KMS/verifier lỗi | Không kiểm tra được chứng cứ | `503`/reject | Không bỏ signature |
| SQL exception | DB rollback | `500`/`503` | Không có partial grant |
| Commit rồi mất response | Client timeout và retry cùng key | Trả kết quả cũ/tra cứu operation | Không kích hoạt lặp |
| Duplicate key, khác body | Key đã dùng cho request khác | `409` | Không thực thi lần hai |
| Rate limit | Vượt quota định nghĩa | `429` | Không chiếm tài nguyên vô hạn |
| Payload quá lớn | Body vượt giới hạn | `413` | Không parse/ghi dữ liệu |
| Malformed JSON | Sai cú pháp | `400` | Không echo raw body nhạy cảm |
| Exception chứa secret giả | Thông báo lỗi upstream chứa canary secret | `500`/`503` | Public body/header/log thường không chứa canary |
| Broker không nhận event | DB commit nhưng publish lỗi | Theo contract operation | Outbox còn chờ; không làm lại grant |
| Admin debug route | Gọi đường phụ không qua gateway | DENY hoặc PEP vẫn thực thi | Không có đường bypass |

Mã HTTP chính xác có thể thay theo hợp đồng API, nhưng **bất biến dữ liệu và quyền không được thay đổi** chỉ để phù hợp với mã trả về. Test cần đồng thời đo response, DB state, outbox, cache, object storage và dấu vết hệ thống sau request.

## 23. Fault injection và kiểm tra concurrency

### Lập kế hoạch thử nghiệm

Dùng môi trường thử nghiệm, tài khoản/tenant giả, dữ liệu canary và quyền được cấp cho bài kiểm tra. Không cần tạo giao dịch tiền thật hoặc cố tình làm sập production.

**Đối với lỗi dependency:**

1. Giả lập IdP/PDP chậm, trả `UNAVAILABLE` hoặc lỗi mạng.
2. Giả lập KMS không có khóa hợp lệ hoặc lỗi đọc key.
3. Giả lập payment provider timeout, trả trạng thái chưa được xác minh.
4. Giả lập DB deadlock, lỗi tại bước ghi idempotency và lỗi lúc commit.
5. Giả lập broker chậm, từ chối publish; kiểm tra outbox recovery.
6. Giả lập Redis/cache invalidation không hoạt động, cache ALLOW cũ.
7. Giả lập telemetry collector không khả dụng; không lộ exception ra client.
8. Giả lập pod restart trong khi request đang xử lý.

**Đối với race/retry:**

1. Gửi hai request cùng idempotency key đồng thời.
2. Gửi hai key khác nhau vào cùng enrollment đã đạt trạng thái `active`.
3. Thu hồi quyền trong khi một transaction activation đang chờ commit.
4. Gửi lại một event đã được broker ACK; kiểm tra không gửi notification trùng theo hợp đồng.
5. Cho client ngắt kết nối sau commit rồi retry cùng key; truy vấn operation state.
6. Thử thay tenant/resource trong body giữa các lần retry.

### Kiểm tra side effect

Ngoài HTTP status, đo:

- Enrollment row trước/sau, version và tenant.
- Idempotency state và bản ghi duplicate/conflict.
- Số outbox events và số notification gửi thực tế.
- Event consumer có xử lý trùng không.
- Trạng thái payment/ledger và liên kết đúng order.
- Audit log có request ID, nguyên nhân và không chứa secret.
- Tài nguyên liên quan đến tenant B hoàn toàn không đổi.

Một test chỉ mock hàm `authorize()` để trả false có thể bỏ sót đường HTTP khác, queue consumer hoặc handler quản trị. Cần có integration/end-to-end tests qua **điểm vào thật**.

## 24. Thực hành: review một endpoint có ba lỗi bảo mật

### Thiết kế legacy

Giả sử đội phát triển đang review endpoint cho phép kích hoạt enrollment. Pseudocode cũ:

```typescript
async function legacyActivate(req: any, res: any) {
  const enrollment = await db.findById(req.body.enrollmentId);

  try {
    const allowed = await policy.canActivate(
      req.headers["x-user-id"], enrollment.id
    );
    if (!allowed) return res.status(403).send("No access");
  } catch (e) {
    // Policy service không ổn định, tạm giữ UX.
  }

  await db.activate(enrollment.id);
  await broker.publish("enrollment.activated", enrollment.id);

  try {
    await audit.write({ request: req, enrollment });
  } catch (e) {
    return res.status(500).json(e);
  }

  return res.json({ ok: true });
}
```

### Phân tích

Ít nhất sáu vấn đề cần xử lý:

1. **Caller-controlled identity:** lấy `x-user-id` trực tiếp từ header; một caller có thể tự khai danh tính.
2. **Không kiểm tra tenant/resource ownership:** lookup bằng ID đơn thuần.
3. **Fail-open PDP:** policy lỗi thì tiếp tục thực hiện.
4. **Thiếu payment invariant:** không đối chiếu thanh toán đã quyết toán.
5. **Side effect không nguyên tử:** DB activate trước broker/audit; khi broker lỗi trạng thái có thể đã thay.
6. **Thông tin lỗi không an toàn:** trả nguyên exception `e`, có thể chứa request, credential hoặc stack.
7. **Không có idempotency:** retry có thể publish nhiều event hoặc tạo tác động trùng.
8. **Không phân biệt trạng thái không biết:** nếu DB timeout/response mất, caller không có cơ chế tra cứu kết quả.
9. **Thứ tự và coverage không rõ:** một đường admin/job khác có thể bỏ qua guard cùng nghiệp vụ.
10. **Không giới hạn input:** thiếu validate body, rate/size limits.

### Yêu cầu thiết kế lại

Hãy đề xuất một phiên bản trong đó:

- Principal được lấy từ middleware xác thực; backend không tin header do client tự đặt.
- Chỉ principal có scope và quyền trên enrollment thực/tenant được phép kích hoạt.
- Payment state phải đủ tin cậy và khớp order/tenant.
- PDP lỗi dẫn tới từ chối thực hiện và phản hồi tạm thời, không chuyển thành ALLOW.
- Idempotency có trạng thái và outbox nằm trong transaction thích hợp.
- Error middleware chỉ trả public error code, request ID và thông điệp trung tính.
- Client có cách kiểm tra kết quả khi timeout hoặc nhận `202` với operation ID, tùy API contract.
- Có test âm tính cho sai token, sai tenant, PDP timeout, DB deadlock, duplicate request và exception chứa secret giả.

### Gợi ý review đầu ra

| Thành phần | Điều kiện nghiệm thu |
|---|---|
| Gateway | TLS, giới hạn size/rate, loại bỏ header identity không tin cậy |
| Service PEP | Xác thực principal, authorization theo action/tenant/resource |
| Business service | Payment invariant trước side effect |
| Database | Transaction, unique constraints và idempotency |
| Outbox/consumer | Event không mất, duplicate delivery không nhân đôi tác động |
| Error handler | Public schema không lộ exception, request ID đúng |
| Fault handling | IdP/PDP/payment/KMS/DB failure không tạo ALLOW |
| Recovery UX | Retry/truy vấn kết quả không tạo thao tác mới ngoài ý muốn |
| QA | Đọc trạng thái sau request, đo cả ALLOW và DENY |

## 25. Lập checklist review API trước release

- [ ] Có bất biến rõ: **khi chưa xác minh đủ điều kiện, không gây side effect trái phép**.
- [ ] Đã xác định trust boundaries và tất cả điểm vào tạo cùng tác động.
- [ ] Phân biệt authentication, authorization theo resource, business validation và trạng thái dependency.
- [ ] Không tin identity, tenant, role hoặc policy flag do client tự khai.
- [ ] Không có nhánh `catch` chuyển lỗi xác minh thành ALLOW.
- [ ] Những kiểm tra bắt buộc xảy ra trước side effect và nhất quán với transaction.
- [ ] Có chiến lược cho commit-unknown, retry, idempotency và duplicate event.
- [ ] Có outbox hoặc cơ chế phối hợp hiệu ứng ngoài DB theo hợp đồng.
- [ ] Error response dùng status/error code nhất quán, không serialize raw exception.
- [ ] Không lộ token, cookie, secret, dữ liệu tenant khác, SQL/stack trace hoặc nội bộ.
- [ ] Quy tắc `401`/`403`/`404` nhất quán với anti-enumeration policy.
- [ ] Dependency outage được phân loại và xử lý an toàn; cache ALLOW bị giới hạn ngữ cảnh/TTL.
- [ ] Rate limit, size limits, timeout và retry budgets ngăn request lỗi làm cạn tài nguyên.
- [ ] Logging/audit đủ điều tra nhưng không thu thập credential hoặc dữ liệu nhạy cảm.
- [ ] Test cả trường hợp người dùng hợp lệ **được phép** và người không có quyền **bị từ chối**.
- [ ] Test side effect sau `4xx`/`5xx`, không chỉ assert mã HTTP.
- [ ] Test timeout trước/sau commit, race, broker retry và client ngắt kết nối.
- [ ] Test gateway bypass, queue/admin path và feature flag/fallback.
- [ ] Đã có review, owner, evidence và tiêu chí dừng khi rollout gây lỗi chức năng hoặc an toàn.
- [ ] Có kế hoạch xử lý sự cố, khôi phục và theo dõi sau triển khai.

## 26. Ghi nhớ

**Error response fail secure** không đơn giản là trả một mã `401`, `403` hay `500`. Đó là một thuộc tính xuyên suốt của kiến trúc API: danh tính và quyền phải được xác minh trước tác động, trạng thái nghiệp vụ phải được giữ đúng khi transaction hoặc dependency thất bại, và thông tin lỗi không được làm lộ bí mật hoặc dữ liệu ngoài quyền.

Một API được thiết kế tốt phân biệt **DENY** với **UNAVAILABLE**, tránh biến "không biết" thành "được phép", đồng thời cung cấp cách retry/tra cứu kết quả an toàn cho người dùng hợp lệ. Tính an toàn và khả dụng cùng được kiểm chứng bằng thử nghiệm: người có quyền vẫn thực hiện được nghiệp vụ, người không có quyền không tạo side effect, và lỗi hạ tầng không trở thành đường bypass.
