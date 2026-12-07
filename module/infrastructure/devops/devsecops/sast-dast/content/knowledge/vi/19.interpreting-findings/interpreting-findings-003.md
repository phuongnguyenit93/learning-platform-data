# Đọc báo cáo DAST theo request, response và trạng thái xác thực

## 1. Mở đầu: có HTTP 200 nhưng scanner chưa đăng nhập

Một nhóm DevSecOps chạy OWASP ZAP trên ứng dụng quản lý đơn hàng ở staging. Báo cáo hiển thị một cảnh báo mức Medium cho `GET /api/orders/ORD-A-17`. Trong History, người kiểm thử thấy status `200 OK`, nên cho rằng scanner đã vào được API và kết quả có thể xác minh ngay. Khi mở chi tiết response, nội dung lại bắt đầu bằng `<!doctype html>` và là trang đăng nhập do gateway trả về. Trong một lượt quét khác, cùng URL nhận `403` từ WAF, nhưng nhóm vẫn diễn giải như thể backend đã chặn đúng hành vi truy cập trái quyền.

Hai lần diễn giải trên đều thiếu một bước thiết yếu: **đọc toàn bộ giao dịch HTTP trong đúng ngữ cảnh xác thực và tầng xử lý**. Mã trạng thái, tên alert hoặc số lượng finding không đủ để chứng minh lỗ hổng đã được phát hiện, đã được chặn hay đã được kiểm tra đầy đủ.

Bài này thuộc chương **Đọc kết quả** trong module **DEVSECOPS_SAST_DAST**. Module hướng đến việc phân biệt **SAST** (phân tích mã nguồn với Semgrep, CodeQL) và **DAST** (kiểm tra ứng dụng đang chạy với OWASP ZAP), chọn kỹ thuật thích hợp, xác minh kết quả, xử lý cảnh báo sai và tích hợp các kiểm tra vào CI/CD. Trọng tâm của bài là **kỹ năng đọc và kiểm chứng một cảnh báo DAST từ request, response, phiên và bằng chứng liên quan**, chứ không chỉ đọc một nhãn severity.

### Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt **alert/finding**, **HTTP message**, **test case**, **scan run** và **coverage**.
2. Đọc request theo method, URL, query/body, header, cookie, principal, route và input vector được thử.
3. Đọc response theo status, redirect chain, Content-Type, body, security headers, cache và nguồn tạo response.
4. Xây dựng **trạng thái xác thực** của mỗi giao dịch: anonymous, login redirect, authenticated, expired, insufficient privilege hoặc unknown.
5. Hiểu các trường thường gặp trong ZAP như alert name, risk, confidence, description, URL, parameter, attack, evidence, solution và instances; không nhầm mức độ tự tin của tool với xác minh độc lập.
6. Phân loại **true positive**, **false positive**, **needs review**, **not covered** và **scan error** bằng bằng chứng có thể truy vết.
7. Liên kết DAST với SAST, log gateway/service, test fixture và các phép thử hồi quy trong CI/CD mà không làm lộ token hoặc dữ liệu cá nhân.

## 2. Năm đối tượng cần phân biệt khi mở báo cáo DAST

| Đối tượng | Ý nghĩa | Ví dụ |
|---|---|---|
| **Scan run** | Một lượt chạy với cấu hình, công cụ, build, scope, thời gian và tài khoản cụ thể. | `staging-scan-024`, ZAP với profile Customer A. |
| **HTTP message/transaction** | Một request và response tương ứng tại một điểm quan sát. | `GET /api/orders/ORD-A-17 -> 200 JSON`. |
| **Alert/finding** | Một nhận định của scanner về hành vi/cấu hình có thể chứa vấn đề. | “Cookie Without HttpOnly Flag”. |
| **Test case** | Một mục tiêu kiểm tra có **input, principal, điều kiện, expected và observed**. | Customer B đọc đơn A phải bị từ chối. |
| **Coverage record** | Ghi lại operation/role/input/rule có thực sự được kiểm tra hay chưa. | `GET /api/orders/{id}` đã thử A→A, chưa thử B→A. |

Một alert có thể chứa **nhiều instance** (nhiều request/URL cho cùng loại vấn đề). Một HTTP transaction có thể xuất hiện trong nhiều alert khác nhau. Một test case có thể cần **nhiều transaction**: đăng nhập, nhận cookie, gọi API, đọc lại trạng thái dữ liệu. Một lượt scan hoàn tất không có nghĩa mọi test case đã thành công.

### 2.1. Bản đồ bằng chứng

```mermaid
flowchart TD
    S["Scan run: build + scope + auth profile"] --> M["HTTP messages / redirect chain"]
    S --> A["Alerts + scanner evidence"]
    S --> C["Coverage: method, route, role, state"]
    M --> T["Test case: expected vs observed"]
    A --> T
    C --> T
    L["Gateway, WAF, service logs"] --> T
    R["SAST/code và policy"] --> T
    T --> D{"Đủ bằng chứng?"}
    D -- "Đúng policy" --> P["Expected behavior / no issue in tested case"]
    D -- "Trái policy" --> V["Verified security issue"]
    D -- "Không đủ" --> U["Needs review / not covered / scan error"]
```

Không gọi một request “đã được kiểm thử bảo mật” chỉ vì nó xuất hiện trong History. **Điều phải được chứng minh** là request đi tới nơi cần kiểm tra, với danh tính/điều kiện đúng và đã có assertion cho rủi ro đang xét.

## 3. Trường thông tin quan trọng của một cảnh báo ZAP

OWASP ZAP có nhiều cách hiển thị/xuất cảnh báo (UI, HTML, JSON, SARIF qua các luồng công cụ hoặc add-on tùy phiên bản). Tên trường và cấu trúc chính xác thay đổi theo phiên bản/báo cáo; mô hình dưới đây là **khung diễn giải**, không khẳng định mọi export có cùng schema.

| Trường thường thấy | Câu hỏi khi đọc | Sai lầm thường gặp |
|---|---|---|
| **Alert / Name** | Scanner cho rằng loại vấn đề gì? | Coi tên alert là kết luận cuối cùng. |
| **Risk / Severity** | Tool xếp mức rủi ro theo rule và tín hiệu nào? | Coi mức High là mức độ tác động đã xác minh ở nghiệp vụ. |
| **Confidence** | Tool tự tin đến đâu về dấu hiệu? | Coi High Confidence là chứng cứ không thể sai hoặc xác suất chính xác. |
| **Description** | Dạng rủi ro/điều kiện phát hiện được mô tả thế nào? | Sao chép mô tả chung, không đối chiếu ứng dụng. |
| **URL / URI** | Host, route, query nào liên quan? | Không kiểm tra đúng environment, redirect hoặc base path. |
| **HTTP Method** | GET, POST, PATCH, DELETE hay method khác? | Gộp request đọc và ghi vào cùng một kết luận. |
| **Parameter** | Header, query, body, cookie hoặc field nào bị đánh dấu? | Mặc định tên parameter đồng nghĩa input đã tới sink. |
| **Attack / Input** | Scanner đã gửi/biến đổi dữ liệu gì? | Coi chuỗi thử nghiệm là bằng chứng lỗi tự thân. |
| **Evidence** | Chuỗi hoặc quan sát nào scanner lấy làm chứng cứ? | Coi việc phản chiếu một chuỗi là bằng chứng thực thi XSS. |
| **Other Information** | Thêm bối cảnh rule, response hoặc yêu cầu review? | Bỏ qua điều kiện và hạn chế của detector. |
| **Solution** | Hướng khắc phục chung? | Áp dụng ngay mà chưa xác định nguyên nhân và tầng phát sinh. |
| **CWE/WASC/References** | Phân loại và nguồn tham khảo tương ứng? | Coi mapping taxonomy là bằng chứng root cause. |
| **Instances / Messages** | Những request/response cụ thể nào kích hoạt? | Không mở HTTP message gốc và redirect chain. |

**Severity** đo mức rủi ro do tool gán theo quy tắc; **confidence** nói về độ tin cậy của tín hiệu theo detector. Cả hai đều **không thay thế** đánh giá **khả năng khai thác, mức ảnh hưởng, điều kiện xác thực, tài sản và bằng chứng runtime** do người review xác minh.

### 3.1. “Evidence” là manh mối, không phải mọi lúc là proof

- Nếu alert nói thiếu `HttpOnly`, evidence có thể là một `Set-Cookie` với các thuộc tính chưa phù hợp. Cần kiểm tra cookie nào, có phải cookie phiên nhạy cảm không, response có từ đúng môi trường không.
- Nếu alert nói phản chiếu tham số có thể gây XSS, evidence có thể chỉ là chuỗi input hiện lại trong HTML. Phải xét **HTML/JS context, encoding, policy và khả năng thực thi** theo phép thử được cấp phép.
- Nếu alert nói SQL injection do response error/timing, cần phân biệt SQL error thực từ backend với trang lỗi gateway, bộ nhớ đệm hoặc độ trễ ngẫu nhiên.
- Nếu alert nói thông tin nhạy cảm xuất hiện trong HTML, phải xác minh **giá trị có thực sự nhạy cảm và người nhận có được phép xem không**.

Một cảnh báo có thể là **valid configuration issue** nhưng không phải lỗ hổng nghiêm trọng trong ngữ cảnh đang được scan; cũng có thể là **dấu hiệu tốt** dẫn tới một lỗ hổng mà tool chưa đánh giá hết.

## 4. Đọc HTTP request theo thứ tự

Ví dụ request minh họa đã ẩn credential:

```http
GET /api/v1/orders/ORD-A-17?include=items HTTP/1.1
Host: staging.example.test
Authorization: Bearer <redacted-test-token-A>
Accept: application/json
X-Request-ID: lab-req-017
User-Agent: TestClient/1.0
```

Cần trả lời:

1. **Scheme và hostname:** request được gửi đến `https://staging.example.test` hay host khác? URL đã bị redirect qua IdP hoặc upstream ngoài scope chưa?
2. **Method:** `GET` có phải operation trong hợp đồng API không? Nếu là `PATCH/DELETE`, đã có fixture/side-effect policy chưa?
3. **Path và template:** `/orders/ORD-A-17` tương ứng `/orders/{orderId}` hay bị SPA fallback/gateway rewrite?
4. **Query:** `include=items` có ảnh hưởng đến những field/quan hệ được trả không?
5. **Headers:** `Accept`, `Content-Type`, `Origin`, `Host`, auth header, custom tenant header có giá trị và được chấp nhận theo thiết kế không?
6. **Body:** với JSON/form/multipart, body có khớp schema và đúng trường mà scanner định thử không?
7. **Danh tính:** token/cookie thuộc **User A hay B** và còn hạn ở thời điểm gọi? Có đủ scope, membership và quyền object?
8. **Điểm gửi:** request do browser, ZAP spider, active scanner hay test harness tạo? Có vượt scope không?
9. **Correlation:** có request ID/trace ID để nối với log gateway và service không?

### 4.1. Đọc các thành phần URL

| Thành phần | Điều cần ghi | Rủi ro diễn giải |
|---|---|---|
| Scheme `https` | Truyền TLS qua đúng kênh và proxy. | HTTPS không chứng minh ứng dụng đã kiểm tra quyền. |
| Host `staging.example.test` | Đúng host được cấp phép. | Domain của IdP hoặc CDN không mặc nhiên thuộc scope active scan. |
| Path `/api/v1/orders/ORD-A-17` | Operation key, object fixture, API version. | Không biết owner của ID thì không thể kết luận BOLA. |
| Query `include=items` | Input vector và trường ảnh hưởng. | Chuỗi thử có thể bị gateway strip hoặc backend bỏ qua. |
| Fragment `#...` | Thuộc browser URL, không gửi trong HTTP request target thông thường. | Không nhầm fragment với dữ liệu scanner đã gửi tới server. |
| Port `443` | Mạng/gateway và policy định tuyến. | Host port trong container khác public entry point. |

### 4.2. Đừng gộp request có và không có phiên

Hai request cùng đường dẫn nhưng khác credentials không tương đương:

```text
R1: GET /api/v1/orders/ORD-A-17
    Anonymous → có thể 302 login hoặc 401

R2: GET /api/v1/orders/ORD-A-17
    Customer A → có thể 200 với đơn A

R3: GET /api/v1/orders/ORD-A-17
    Customer B → kỳ vọng không được lộ đơn A
```

Nếu chỉ lưu method/path/status mà bỏ trạng thái principal, số liệu coverage có thể đánh đồng R1 với R2/R3. Một báo cáo DAST tốt phải gắn **auth state + test role + object fixture** vào phép đánh giá.

## 5. Đọc HTTP response không chỉ bằng mã trạng thái

Response minh họa:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
X-Request-ID: lab-req-017

{
  "id": "ORD-A-17",
  "owner": "customer-A-test",
  "status": "PAID",
  "total": 150000
}
```

Để diễn giải, cần xem **status + headers + body + nguồn tạo response + expected policy**.

### 5.1. Status thường gặp và giới hạn của chúng

| Status | Có thể biểu thị | Cần xác minh trước khi kết luận |
|---|---|---|
| `200 OK` | Trả nội dung thành công. | JSON API thật hay HTML login/SPA fallback? Đúng owner/schema không? |
| `201 Created` | Tạo tài nguyên thành công. | Tạo đúng fixture hay có side effect ngoài scope? Location/ID có thuộc quyền không? |
| `202 Accepted` | Đã nhận tác vụ bất đồng bộ. | Worker có thực thi chưa? Cần job/status/side-effect readback. |
| `204 No Content` | Hoàn tất mà không có response body. | Không thể suy luận body chứa dữ liệu; phải xem state sau mutation. |
| `301/302/303/307/308` | Chuyển hướng. | Đến URL nào, method/body có thay đổi, có sang IdP/host khác không? |
| `400 Bad Request` | Input không hợp lệ theo server/gateway. | Request có đúng schema để vào code path bảo mật không? |
| `401 Unauthorized` | Thiếu/sai/hết hạn credential hoặc không được xác thực theo chính sách. | Header/flow nào lỗi? Request đã vào backend chưa? |
| `403 Forbidden` | Request bị từ chối bởi policy, WAF, gateway hoặc service. | Tầng nào trả? Có thật là object authorization? |
| `404 Not Found` | Route/object thiếu hoặc chính sách ẩn sự tồn tại. | Positive control xác minh object có tồn tại không? |
| `405 Method Not Allowed` | Method không được phép ở điểm nhận. | Có dùng đúng method được đặc tả không? |
| `415 Unsupported Media Type` | Body/media type không phù hợp. | Scanner có gửi Content-Type và body chính xác không? |
| `422 Unprocessable Content` | Dữ liệu hợp lệ cú pháp nhưng không hợp lệ theo rule server (tùy contract). | Test đã tới logic cần kiểm tra chưa? |
| `429 Too Many Requests` | Rate limit / bot policy. | Dừng/giảm scan theo guardrail; không cố vượt. |
| `500–504` | Lỗi server/gateway/upstream. | Có tác dụng phụ, log và dịch vụ nào thật sự lỗi? |

Mã trạng thái **không tự gán mức độ nghiêm trọng**. Một `403` cho request trái quyền có thể đúng; `200` cho dữ liệu tenant khác có thể là lỗ hổng dù response đúng schema. Một `500` có thể chỉ là dữ liệu test sai, nhưng cũng cần triage nếu lộ stack trace hoặc gây gián đoạn.

### 5.2. Content-Type rất quan trọng

Giả sử alert thuộc `GET /api/orders/{id}` nhưng response:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8

<!doctype html>
<html><title>Sign in</title><body>Please sign in</body></html>
```

Response này là **HTML**, không phải JSON hợp đồng của Orders API. Có thể do SPA fallback, IdP callback thất bại hoặc gateway trả login page với status 200. **Không kết luận scanner đã test logic lấy đơn**, dù URL vẫn giống API.

### 5.3. Đọc response headers

| Header | Điều cần đọc | Giới hạn |
|---|---|---|
| `Location` | Redirect đến host/path nào; có query nhạy cảm không? | Redirect thành công không đồng nghĩa user đã được xác thực. |
| `Set-Cookie` | Tên cookie, `Secure`, `HttpOnly`, `SameSite`, `Path`, `Domain`, lifetime. | Phải phân biệt cookie session với cookie giao diện hoặc non-sensitive. |
| `WWW-Authenticate` | Challenge Bearer/realm/error khi thích hợp. | Thiếu header không đủ tự kết luận auth bypass. |
| `Cache-Control` | `no-store`, `private`, max-age theo loại dữ liệu. | Không tự kiểm soát Cache Storage do JS chủ động ghi. |
| `Content-Security-Policy` | Chính sách nguồn script, frame, connect và các directive liên quan. | Header hiện diện không tự loại bỏ XSS. |
| `Referrer-Policy` | Cách browser gửi URL nguồn sang đích khác. | Không xóa URL khỏi log server hoặc history. |
| `Content-Type` | Media type, charset, JSON/HTML/file. | Nội dung thật vẫn cần parse/xác minh. |
| `X-Request-ID`/trace headers | Ghép edge, gateway, service và scanner records. | Không tự chứng minh nguồn response nếu không đối chiếu log. |

Đừng đánh giá tất cả headers như một checklist cứng áp dụng cho mọi nội dung. Ví dụ thiếu CSP trên một JSON API có ý nghĩa khác thiếu CSP trên HTML chứa script; cần hiểu rule, loại response và policy triển khai.

## 6. Trạng thái xác thực là một phần của bằng chứng

### 6.1. Sơ đồ trạng thái

```mermaid
stateDiagram-v2
    [*] --> Anonymous
    Anonymous --> LoginRedirect: Điều hướng đăng nhập
    LoginRedirect --> Authenticated: Callback và session hợp lệ
    LoginRedirect --> AuthError: State/code/IdP lỗi
    Authenticated --> Expired: Token/session hết hạn
    Expired --> Authenticated: Refresh hoặc login lại hợp lệ
    Authenticated --> LoggedOut: Logout
    LoggedOut --> Anonymous
    Authenticated --> Forbidden: Scope/role/object bị từ chối
    Forbidden --> Authenticated: Request khác được phép
```

Sơ đồ là mô hình **để ghi nhận kết quả kiểm thử**, không phải một máy trạng thái chuẩn bắt buộc của mọi framework. Với API dùng bearer token, nhiều request không qua browser redirect; với BFF, browser có session cookie còn BFF giữ token backend.

### 6.2. Nhãn trạng thái đề xuất

| Nhãn | Dấu hiệu cần có | Không nên suy ra |
|---|---|---|
| **ANONYMOUS** | Không có credential hợp lệ, request/flow công khai. | Mọi response 200 là endpoint không bảo vệ. |
| **LOGIN_REDIRECT** | Chuỗi redirect thực tới endpoint đăng nhập/IdP. | Redirect này là lỗi bảo mật. |
| **AUTHENTICATED** | Phiên/token test được xác minh là hợp lệ, có principal/role đúng. | Principal được quyền mọi object. |
| **EXPIRED** | Có bằng chứng expiry và request bị từ chối/refresh theo flow. | Mọi 401 đều do hết hạn. |
| **INSUFFICIENT_SCOPE** | Token hợp lệ nhưng không đủ permission theo policy đã xác minh. | Mọi 403 đều do thiếu scope. |
| **OBJECT_DENIED** | Backend/policy từ chối object khác quyền trong case hợp lệ. | WAF 403 tự là bằng chứng backend đã kiểm tra object. |
| **LOGGED_OUT** | Session app đã bị vô hiệu hóa theo chính sách. | Mọi access token đã lập tức bị thu hồi. |
| **UNKNOWN** | Không đủ token/session/trace/fixture để xác định. | “Không biết” tương đương “an toàn”. |

Một cảnh báo nên ghi **auth state tại thời điểm request cụ thể**, không chỉ “scan configured authentication: yes”. Một scan dài có thể bắt đầu với phiên còn hạn và kết thúc với token hết hạn hoặc cookie bị thay đổi.

### 6.3. Token, ID token, cookie và scope

- **Access token:** dùng để truy cập resource server theo audience/scope/policy. Không mặc định mọi access token là JWT.
- **ID token:** trong OIDC dùng cho client xác nhận danh tính theo flow; không dùng thay access token chỉ vì cả hai có thể là JWT.
- **Refresh token:** dùng để xin token mới theo policy; không đưa vào request API resource thông thường.
- **Session cookie:** browser gắn với session ứng dụng/BFF, có thể `HttpOnly`; browser vẫn gửi cookie theo quy tắc.
- **Scope/role:** có thể cho phép một chức năng, nhưng không thay object-level authorization (BOLA).

Khi đọc request, **không sao chép raw token** sang ticket để tự giải mã. Cần dùng nguồn test identity đáng tin hoặc log auth đã giảm dữ liệu để ghi principal type, scope và thời điểm hiệu lực.

## 7. Đọc một chuỗi redirect để xác định scanner thực sự tới đâu

Ví dụ trong browser test (dữ liệu đã giả/ẩn):

```text
# Message 101
GET /app/orders                  -> 302 /login

# Message 102
GET /login                       -> 302 https://idp.staging.example.test/authorize?...

# Message 103
GET /auth/callback?code=<masked> -> 302 /app/orders

# Message 104
GET /app/orders                  -> 200 text/html

# Message 105
GET /api/v1/orders               -> 401 application/json
```

**Đọc từng message**, không lấy response `200` ở bước 104 gán cho API bước 105. Login callback có thể thiết lập cookie web, nhưng request API vẫn thiếu token nếu app/BFF/runner chưa truyền đúng credential.

### 7.1. Kiểm tra chuỗi redirect

1. Request ban đầu có URL/method nào?
2. `Location` của từng `3xx` là đường dẫn tương đối hay tuyệt đối, thuộc host nào?
3. Có redirect sang IdP, CDN hoặc production ngoài scope không?
4. Browser có nhận `Set-Cookie` khi callback thành công không?
5. Các request sau có gửi cookie hoặc bearer token phù hợp không?
6. Browser và scanner có dùng **cùng cookie jar/profile/user context** không?
7. Sau redirect, `Content-Type` và route cuối có khớp API không?
8. Thời gian giữa callback và API request có vượt hạn session/token không?

Nếu scanner tự động theo redirect nhưng export chỉ cho biết response cuối, phải truy lại **redirect chain** để không mất bằng chứng bước lỗi. Không active-scan token/authorize endpoint của IdP ngoài quyền kiểm thử.

### 7.2. Vì sao 302 không tự là vulnerability?

Redirect tới trang đăng nhập khi chưa có session là hành vi bình thường ở nhiều web app. Redirect URI không được xác minh đúng có thể là vấn đề khác, nhưng cần chứng cứ riêng. Không thấy token ở request API có thể là **lỗi thiết lập scanner** chứ không phải chứng cứ backend không an toàn.

## 8. Phân biệt 401, 403 và 404 trong bài kiểm tra quyền

Xét `GET /api/v1/orders/ORD-A-17` với User A và B:

| Điều kiện | Kết quả mẫu | Diễn giải tối đa |
|---|---|---|
| Không token | `401` từ resource server | API yêu cầu auth cho case này, chưa test quyền object. |
| Token A hợp lệ, đơn A | `200` JSON | Positive control cho A→A nếu dữ liệu đúng. |
| Token B hợp lệ, đơn A | `403` từ resource server | Có tín hiệu từ chối B→A; xác minh policy và không lộ nội dung. |
| Token B hợp lệ, đơn A | `404` từ resource server | Có thể là chiến lược ẩn object; cần positive control từ A. |
| Token B hợp lệ, đơn A | `200` JSON chứa đơn A | Có thể là BOLA nếu policy cấm B→A; cần xác nhận fixture và không có chia sẻ hợp lệ. |
| Token không dành cho Orders API | `401` | Có thể token audience/issuer sai; không dùng làm negative ownership test. |
| Token B hợp lệ nhưng WAF trả `403` | `403` ở edge | Chưa chứng minh object authorization của backend đã chạy. |

**Tương đương kỳ vọng không đồng nghĩa tương đương bằng chứng:** 403 từ WAF khác 403 từ handler/policy. Nếu backend trả 404 để không lộ sự tồn tại, việc có mã 404 trong request của B chỉ là một phần test; cần chứng minh ID thật sự tồn tại bằng A và đường request B đã đến đúng tầng.

### 8.1. Dùng positive controls

Luôn có ít nhất:

- A xem được object A bằng phiên của A.
- B xem được object B bằng phiên của B.
- A hoặc B thử object thuộc người còn lại theo chính sách đã phê duyệt.
- Với mutation, owner đọc lại object để đảm bảo **không bị thay đổi trái quyền**.

Một scanner chạy với token admin duy nhất không thể chứng minh phân quyền tenant/user dù nó truy cập được mọi endpoint.

## 9. Nguồn response: backend, gateway, WAF, CDN hay cache?

Kiến trúc điển hình:

```mermaid
flowchart LR
    C["Browser / ZAP"] --> W["CDN / WAF"]
    W --> G["API Gateway / Auth proxy"]
    G --> A["Ứng dụng / Resource server"]
    A --> DB[("DB test")]
    W -. "Edge log" .-> E["Bằng chứng edge"]
    G -. "Gateway trace" .-> T["Bằng chứng routing"]
    A -. "Service trace" .-> S["Bằng chứng handler"]
```

### 9.1. Dấu hiệu để đối chiếu

| Quan sát | Khả năng | Bằng chứng bổ sung |
|---|---|---|
| `403` cùng trang HTML có thương hiệu WAF | WAF chặn theo policy. | WAF event/rule ID, upstream trace có/không. |
| `401` có bearer challenge | Resource server/gateway auth yêu cầu credential. | Auth log và issuer/audience/scope của test identity. |
| `502/504` | Gateway không liên lạc được upstream/timeout. | Proxy/gateway log, service health, trace ID. |
| `200` với `X-Cache` hit và body cũ | Có thể cache trả kết quả. | Cache key/policy và request xác thực, log backend. |
| `200 text/html` tại một API path lạ | SPA fallback hoặc login HTML. | Content-Type, service route và body. |
| `404` ở edge | Có thể gateway không đăng ký route. | Route inventory và service trace. |
| `404` ở backend | Có thể object không tồn tại hoặc bị ẩn quyền. | Fixture owner, policy và service log. |

**Không tin tuyệt đối một header tùy biến** như `X-Request-ID` hoặc `X-Forwarded-For` do client gửi khi chưa xác định bên nào được phép tạo/sửa nó. Dùng correlation ID mà gateway/server tin cậy ghi nhận và đối chiếu log cùng timestamp/build.

### 9.2. Ba cấp độ “đã đến”

1. **Edge observed:** request xuất hiện ở WAF/CDN/gateway.
2. **Backend reached:** gateway xác nhận chuyển đến service đúng.
3. **Handler and policy exercised:** code path và policy kiểm tra object/thao tác thực sự được thực thi.

Đừng nâng cấp độ bằng chứng từ 1 lên 3 chỉ dựa trên một status 403.

## 10. Cách đọc chứng cứ alert bằng HTTP message gốc

Trong ZAP Desktop, thông thường người review có thể mở cảnh báo ở mục Alerts, xem các instance và liên kết đến request/response trong History. Tên menu, trường hiển thị hoặc tính năng xuất báo cáo tùy phiên bản/add-on; điều quan trọng là **mở được giao dịch liên quan**.

Quy trình đề xuất:

1. Xác nhận **scan run ID, target/environment, build và tài khoản test**.
2. Mở alert; ghi **rule/plugin, risk, confidence và instance**.
3. Mở request/response gốc và xác minh **method, URL, header, body, response status, Content-Type**.
4. Tìm **đúng input vector** mà detector nói đã tác động (query/body/header/cookie).
5. Nếu có redirect, đọc các bước trung gian và trạng thái session.
6. Phân tích bằng chứng theo **rule category**: thiếu header, injection, XSS, thông tin nhạy cảm, cookie, CSRF hoặc authz.
7. So với baseline được phép và có fixture; tìm dấu hiệu cache/WAF/gateway.
8. Đối chiếu source/log/SAST khi DAST chưa chỉ ra đủ root cause.
9. Ghi **cái đã chứng minh, cái chỉ là nghi vấn và cái chưa được thử**.
10. Gắn remediation với owner và regression test phù hợp.

### 10.1. Một bản ghi finding đã chuẩn hóa

```yaml
# Schema học tập của nhóm, KHÔNG phải YAML cấu hình ZAP.
finding:
  id: DAST-HTTP-003
  scan_id: staging-scan-024
  environment: staging
  build_id: orders-demo-17
  source_tool: OWASP-ZAP
  rule: "Cookie without HttpOnly attribute"
  reported_risk: Medium
  reported_confidence: Medium
  method: GET
  route: /auth/callback
  observation:
    status: 302
    content_type: text/html
    auth_state: AUTHENTICATED
    principal_type: customer-test
    response_origin: app-bff
    evidence: "Set-Cookie attribute policy, value redacted"
  validation:
    result: NEEDS_REVIEW
    policy_question: "Is the cookie session-bearing or only UI preference?"
    missing: "cookie purpose and controlled browser inspection"
  owner: team-web
```

Tất cả ID và giá trị trong ví dụ là giả. Không in giá trị cookie/token thật vào bản ghi. Nếu biết response `302` không chứa body HTML, trường `content_type` có thể không có hoặc không liên quan; schema mẫu không được dùng để suy ra một giao dịch đã xảy ra.

## 11. Tình huống 1: scanner báo vấn đề trên response trang đăng nhập

### 11.1. Quan sát mô phỏng

Alert: “Content Security Policy (CSP) Header Not Set” trên `GET /api/orders/ORD-A-17`.

HTTP History:

```http
GET /api/orders/ORD-A-17 HTTP/1.1
Host: staging.example.test
Accept: application/json
```

```http
HTTP/1.1 302 Found
Location: /login
Cache-Control: no-store
```

Một request tiếp theo:

```http
GET /login HTTP/1.1
Host: staging.example.test
Accept: text/html
```

```http
HTTP/1.1 200 OK
Content-Type: text/html

<!doctype html><html><body>Test sign-in page</body></html>
```

### 11.2. Phân tích đúng

- **Alert có thể áp dụng cho response HTML trang login**, nhưng request ban đầu **không chứng minh Orders API đã được kiểm tra sau xác thực**.
- Nếu trang login thật thiếu CSP theo chính sách bảo vệ HTML, đó có thể là **vấn đề cấu hình thực** với owner của giao diện login.
- Nếu report gán alert cho Orders endpoint nhưng evidence đến từ login response, cần **sửa attribution/scope** chứ không tự kết luận toàn bộ finding là FP.
- Không được nói “Orders API đã PASS XSS” hoặc “Orders API không có lỗi” từ chuỗi trên.
- Để kiểm tra Orders, cần **account test/session hợp lệ**, truy cập JSON API có fixture và xác minh backend reached.

**Kết luận hai lớp:** trạng thái coverage của Orders là `NOT_COVERED_AUTH`; tình trạng CSP của trang login cần triage riêng. Một giao dịch có thể tạo ra **một vấn đề cấu hình thật và một khoảng trống kiểm thử khác**.

## 12. Tình huống 2: phản hồi 403 do WAF khiến finding bị bỏ qua sai

Một SAST query cảnh báo đường dữ liệu đáng ngờ vào hàm xử lý SQL. Khi DAST thử input đã được phê duyệt ở staging, gateway trả 403.

```http
POST /api/v1/search HTTP/1.1
Host: staging.example.test
Authorization: Bearer <redacted-test-token>
Content-Type: application/json

{"q":"LAB_SENTINEL_004"}
```

```http
HTTP/1.1 403 Forbidden
Content-Type: text/html
X-Request-ID: lab-req-waf-004

<html><body>Request blocked</body></html>
```

Đây chỉ là **test marker vô hại**; ví dụ không mô tả cách khai thác injection. Từ những thông tin này, kết luận hợp lý:

1. Request bị từ chối tại một tầng nào đó; **chưa biết chắc backend đã chạy**.
2. Cần kiểm tra WAF/gateway/service logs với request ID, timestamp và build ID.
3. Nếu WAF chặn trước service, testcase kiểm tra logic SQL ở backend là **NOT_COVERED_BY_THIS_REQUEST**.
4. Finding SAST cần review theo source, data flow, validator và remediation; không đóng FP chỉ vì DAST bị WAF chặn.
5. Không tự tắt WAF hoặc tìm cách vượt rule để “chứng minh” lỗ hổng. Muốn kiểm tra sâu hơn phải có kế hoạch test riêng được chủ sở hữu phê duyệt.

### 12.1. Bảng nguồn bằng chứng

| Nguồn | Quan sát | Kết luận |
|---|---|---|
| ZAP | `403` từ đường public. | Có từ chối ở đường request. |
| WAF log | Rule ID đã chặn request. | WAF xử lý/thực thi policy. |
| Gateway log | Không forward upstream. | Backend chưa reached. |
| Service log | Không có trace tương ứng (với telemetry đáng tin). | Hỗ trợ kết luận chưa vào handler; cần xét sampling. |
| CodeQL/Semgrep | Source-to-sink cần review. | Vẫn phải sửa/kiểm tra độc lập, chưa được phủ nhận. |

## 13. Tình huống 3: HTTP 200 chứa dữ liệu của tenant khác

### 13.1. Fixture và chính sách

Trong một môi trường staging giả:

- Customer A thuộc Tenant Alpha, sở hữu `ORD-A-17`.
- Customer B thuộc Tenant Beta, sở hữu `ORD-B-19`.
- Chính sách: một customer chỉ được xem đơn của chính họ, trừ ngoại lệ hỗ trợ đã được phê duyệt.
- Hai test token có cùng scope `orders.read` nhưng subject và tenant khác nhau.

Positive controls:

```text
Customer A + ORD-A-17 -> 200 JSON đúng owner Alpha
Customer B + ORD-B-19 -> 200 JSON đúng owner Beta
```

Negative test giữ token B nhưng gọi ID A:

```http
GET /api/v1/orders/ORD-A-17 HTTP/1.1
Host: staging.example.test
Authorization: Bearer <redacted-test-token-B>
Accept: application/json
```

Response mô phỏng:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":"ORD-A-17","tenant":"Alpha","owner":"customer-A-test"}
```

### 13.2. Triage

Nếu request được xác minh là token B hợp lệ, service thực sự trả **đơn thuộc A** và policy cấm chia sẻ, đây là bằng chứng mạnh cho **Broken Object Level Authorization (BOLA)**. Mức độ nghiêm trọng phụ thuộc loại dữ liệu và phạm vi ảnh hưởng, không chỉ tên alert.

Điểm cần xác minh:

1. Token B không bị trộn với cookie của A trong ZAP/runner.
2. `ORD-A-17` là fixture thật thuộc A; không có cơ chế chia sẻ cho B.
3. Response JSON không phải cache cũ được gắn sai principal.
4. Gateway/service logs liên kết đúng subject, route và build.
5. Dữ liệu nhạy cảm đã được ẩn khỏi ticket/traces, chỉ giữ đủ bằng chứng.
6. Nếu là operation ghi, kiểm tra **side effect/readback** bằng chủ sở hữu hợp lệ.

**Không cần thử ID khách hàng thật hoặc liệt kê hàng loạt ID**. Hai tài khoản và hai đối tượng do nhóm sở hữu đủ để chứng minh vi phạm chính sách trong case này.

## 14. Tình huống 4: cảnh báo XSS vì tham số được phản chiếu

Một tool thấy marker input xuất hiện trong HTML và gán cảnh báo. Ví dụ request an toàn:

```http
GET /search?q=LAB_CANARY_019 HTTP/1.1
Host: staging.example.test
Accept: text/html
```

Response:

```html
<!doctype html>
<html>
  <body>
    <p>Results for: LAB_CANARY_019</p>
  </body>
</html>
```

**Chỉ có phản chiếu** không chứng minh browser sẽ thực thi JavaScript không mong muốn. Phải xét:

- Chuỗi input được đặt trong **text node**, attribute, URL, inline script hay một context khác?
- Ứng dụng có **context-sensitive encoding/escaping** phù hợp không?
- Nội dung có đi qua DOM sink khác ở client sau khi trang tải không?
- CSP và framework thay đổi rủi ro thế nào, nhưng không tự thay encoding?
- Detector đã xác minh execution hay chỉ quan sát marker?
- Có thể tái hiện trong **test page staging và browser test được phê duyệt** với dữ liệu không gây hại không?

Không thể tự đóng FP chỉ vì chuỗi marker hiển thị trong text node tại một snapshot nếu một script khác đọc/chuyển nó tới sink không an toàn. Ngược lại, cũng không nên báo **verified XSS** chỉ từ chuỗi phản chiếu mà không có bằng chứng về khả năng thực thi trong context được kiểm thử.

## 15. Tình huống 5: thiếu thuộc tính cookie — phân biệt cookie nào

Một alert nói “Cookie No HttpOnly Flag” khi response trả:

```http
HTTP/1.1 200 OK
Set-Cookie: preferred-theme=dark; Secure; Path=/; SameSite=Lax
Set-Cookie: __Host-session=<redacted-opaque-id>; Secure; HttpOnly; Path=/; SameSite=Lax
```

Triage:

1. **Cookie nào bị đánh dấu?** `preferred-theme` là tùy chọn giao diện; nếu không chứa bí mật và không dùng xác thực, thiếu HttpOnly có thể **không vi phạm policy**.
2. Cookie `__Host-session` có `Secure` và `HttpOnly` ở giao dịch mẫu; cần đánh giá đúng lifetime và server-side session policy.
3. Với cookie login thực thiếu `HttpOnly`, phải kiểm tra liệu session secret có **đọc được qua JavaScript** hoặc theo thiết kế không (không được truy cập session thật của người dùng khác).
4. `SameSite` giảm một số rủi ro cross-site request nhưng không tự thay thế chống CSRF.
5. `HttpOnly` hạn chế đọc raw cookie bởi JS, không làm XSS vô hại: mã chạy trong trang vẫn có thể gọi API trong phiên.
6. Nếu có nhiều `Set-Cookie` ở các response khác nhau, cần đọc **đúng instance và domain/path**. Không trộn cookie từ IdP, CDN và BFF.

**Không có một nhãn chung** cho “mọi cookie thiếu HttpOnly = critical”; đánh giá theo **cookie purpose, session impact và policy**. Nếu detector đánh dấu cookie giao diện không nhạy, có thể ghi FP hoặc accepted configuration choice sau khi có chứng cứ.

## 16. Tình huống 6: auth hết hạn giữa chừng làm mất coverage

### 16.1. Chuỗi sự kiện

```text
10:00 GET /api/v1/orders              -> 200 JSON (Customer A)
10:08 GET /api/v1/orders/ORD-A-17     -> 200 JSON (Customer A)
10:24 GET /api/v1/orders/ORD-A-17     -> 401 (expired token)
10:25 GET /api/v1/orders/ORD-B-19     -> 401
10:26 PATCH /api/v1/orders/ORD-A-17   -> 401
10:27 Scanner finishes; "no high alerts"
```

Kết luận:

- Hai request đầu có thể đã bao phủ một số **positive paths**, nếu assertion đủ.
- Ba request sau **chưa kiểm thử business logic hoặc object authorization** nếu bị chặn ở auth.
- “No high alerts” không chứng minh API an toàn; coverage sau 10:24 là **AUTH_NOT_READY**.
- Cần cấu hình cơ chế tạo/refresh session hợp lệ hoặc chia scan thành phiên ngắn, dùng test harness do chủ sở hữu chấp thuận.
- Không sử dụng token production hay vô hiệu hóa expiry chỉ để công cụ chạy.

### 16.2. Kiểm tra độ khỏe xác thực

Một smoke test trước và **trong scan** có thể:

- Gọi endpoint đọc an toàn yêu cầu auth; xác minh JSON trả **đúng principal test**, không chỉ status 200.
- Phát hiện redirect login, 401, HTML fallback và thay đổi cookie bất thường.
- Dừng/đánh dấu không đủ coverage nếu session hỏng, không tiếp tục tạo kết luận security PASS.
- Đảm bảo không lẫn phiên A/B khi scanner đổi user để test object authorization.

Đây là **kiểm soát chất lượng DAST**, không phải phương pháp tự động vượt qua hệ thống xác thực.

## 17. Tình huống 7: response 202 và tác vụ bất đồng bộ

Một request gửi tạo báo cáo:

```http
POST /api/v1/reports HTTP/1.1
Host: staging.example.test
Content-Type: application/json
Authorization: Bearer <redacted-test-token-A>

{"reportType":"monthly","period":"2026-11"}
```

Response:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json

{"jobId":"job-A-004","status":"queued"}
```

**202** chỉ xác nhận request đã được chấp nhận để xử lý, không chứng minh tác vụ chạy xong hoặc an toàn. Để kiểm tra quyền và side effect:

1. Dùng job ID fixture do chính account A tạo.
2. Quan sát status job theo contract và cửa sổ thời gian đã cho phép.
3. Xác minh file report nếu tạo thành công chỉ chứa dữ liệu A có quyền.
4. Với account B, thử xem status/download của job A và xác nhận từ chối theo policy.
5. Kiểm tra đường worker/log/queue nếu request trả lỗi nhưng job vẫn tạo.
6. Dọn test report/artifacts, tránh tải dữ liệu người dùng thật.

ZAP có thể quan sát request `202` nhưng **không tự suy ra mọi bước queue/worker/permission**. Kết quả cần được gắn với test case nhiều transaction và nhiều trạng thái.

## 18. Đọc báo cáo theo mức bằng chứng, không theo cảm giác

### 18.1. Thang bằng chứng đề xuất

| Mức | Mô tả | Nhãn phù hợp |
|---|---|---|
| **E0: Reporter-only** | Có alert name/risk nhưng chưa xem instance HTTP. | Chưa triage. |
| **E1: HTTP observed** | Có request/response liên quan, chưa xác minh auth/nguồn. | Signal/needs review. |
| **E2: Reached and contextualized** | Đã xác định đúng handler, build, principal, policy và input. | Có thể thiết kế xác minh. |
| **E3: Behavior reproduced** | Hành vi lặp lại trong staging với fixture và expected. | Confirmed behavior. |
| **E4: Policy violation verified** | Hành vi trái quyền/chính sách, có bằng chứng tác động và phạm vi. | Verified security issue. |

**Không phải mọi finding cần cùng một thang:** thiếu header có thể xác minh ở mức response/config; BOLA cần principal/fixture; injection thường cần thêm bằng chứng thực thi/sink và impact. Thang E0–E4 chỉ là **khung nội bộ hỗ trợ triage**, không phải chuẩn ZAP.

### 18.2. Những nhãn kết luận nên tách riêng

- **VERIFIED_ISSUE:** behavior trái chính sách bảo mật trong case được phép kiểm tra.
- **VALID_HARDENING_FINDING:** thiếu một lớp cấu hình/phòng vệ có ý nghĩa nhưng chưa chứng minh kịch bản khai thác cụ thể.
- **FALSE_POSITIVE:** detector gắn sai kết luận với instance đã được xác minh.
- **EXPECTED_BEHAVIOR:** response đúng theo auth/contract/policy đối với case đó.
- **NEEDS_REVIEW:** chưa đủ chứng cứ để khẳng định/loại bỏ vấn đề.
- **NOT_COVERED:** operation, role, input, state hoặc rule chưa được kiểm tra đủ.
- **SCAN_ERROR:** lỗi tool/nhập đặc tả/proxy/TLS/credential khiến kết quả không hợp lệ.
- **RISK_ACCEPTED:** rủi ro được chấp nhận theo quy trình có owner/thời hạn; **không biến thành FP**.

### 18.3. False positive khác “chưa khai thác được”

Một finding **không thể khai thác trong lần thử cụ thể** không tự là FP. Có thể:

- Không có session hợp lệ.
- WAF chặn trước backend.
- Scanner không dùng đúng Content-Type.
- Input không đi vào code path cần thử.
- Cửa sổ quan sát quá ngắn với worker bất đồng bộ.
- Mô hình SAST có đường source-to-sink nhưng DAST chưa đi đến sink.
- Test đang dùng role/scope khác với điều kiện nguy cơ.

Chỉ đóng FP khi có **lý do và bằng chứng** rằng detector đã sai trong ngữ cảnh đã nêu, không chỉ vì chưa tái hiện sau một lượt scan.

## 19. Quy trình triage thống nhất cho một alert

```mermaid
flowchart TD
    A["Chọn 1 alert + 1 instance"] --> B["Kiểm tra scan/build/scope"]
    B --> C["Đọc request method, URL, params, credential"]
    C --> D["Đọc response status, type, body, redirect"]
    D --> E{"Auth state và backend reached rõ chưa?"}
    E -- "Chưa" --> F["Auth/route/gateway investigation"]
    F --> G["NOT_COVERED / SCAN_ERROR / NEEDS_REVIEW"]
    E -- "Rồi" --> H["So với policy + positive control"]
    H --> I{"Tín hiệu có tái hiện?"}
    I -- "Chưa" --> J["Kiểm tra cache, timing, fixture, tool rule"]
    I -- "Có" --> K{"Trái security policy?"}
    K -- "Có" --> L["VERIFIED_ISSUE + impact + owner"]
    K -- "Không" --> M["EXPECTED / FP / hardening tùy evidence"]
    J --> N["Giữ nguyên uncertainty, không đoán"]
    L --> O["Fix + regression + retest"]
    M --> O
    G --> O
```

### 19.1. Ba nhóm câu hỏi bắt buộc

**A. Request có đúng không?**

- Đây có phải staging thuộc scope không?
- Đúng HTTP method, body/media type, URL, tenant/object fixture?
- Credential thuộc user nào, còn hiệu lực không?
- Có redirect/no-proxy/bypass, cache hay upstream khác xen vào?

**B. Response có nói về cùng code path không?**

- Status/Content-Type/body khớp contract?
- WAF/gateway hay app tạo response?
- Có log/trace xác nhận handler?
- Với mutation, database, queue và notification có side effect không?

**C. Alert có đủ chứng minh vi phạm không?**

- Rule suy ra điều gì? Evidence trực tiếp hay dấu hiệu gián tiếp?
- Positive/negative control khác nhau ở biến nào?
- Có đường source-to-sink trong code hoặc policy implementation để kiểm tra?
- Mức độ ảnh hưởng được định lượng theo dữ liệu/role/service nào?
- Những điều kiện chưa thử và không thể kết luận là gì?

### 19.2. Quy trình rút gọn 10 bước

1. Đọc alert, rule ID, risk/confidence.
2. Mở instance, request và response gốc.
3. Xác minh scan build, host, scope, method, URL.
4. Xác định principal/auth state ở thời điểm request.
5. Đọc redirect chain, Content-Type và response origin.
6. So với API contract và security policy.
7. Chạy positive control/negative test **đã được phê duyệt** nếu cần.
8. Đối chiếu WAF/gateway/service logs, SAST và side-effect readback.
9. Ghi finding/FP/gap cùng bằng chứng đã redacted.
10. Gắn owner, remediation và regression; không tính coverage thiếu thành PASS.

## 20. Hồ sơ minh chứng và báo cáo cho developer

### 20.1. Mẫu bản ghi kỹ thuật

```yaml
# Mẫu nội bộ, không phải ZAP export chuẩn.
triage:
  id: DAST-TRIAGE-019-003
  environment: staging
  build_id: orders-demo-17
  scan_id: zap-staging-024
  tool_and_rule:
    tool: OWASP ZAP
    alert: "Potential information disclosure"
    reported_risk: Medium
    reported_confidence: Low
  operation:
    method: GET
    route_template: /api/v1/orders/{orderId}
    test_object: ORD-A-17
  request:
    principal: customer-B-test
    token: "<redacted>"
    input_vector: path.orderId
  response:
    status: 200
    content_type: application/json
    origin: resource-server
    correlation_id: lab-req-019
    body: "<redacted, matched fixture owner Alpha>"
  authorization:
    expected: "Customer B cannot read Customer A's order"
    observed: "Customer A's fixture returned to Customer B"
  conclusion:
    classification: VERIFIED_ISSUE
    category: BOLA
    confidence_basis: "controlled A/B fixtures plus service trace"
    untested: ["additional object classes", "other tenants"]
  owner: team-orders
  next_action: "enforce principal-scoped lookup and regression"
```

**Điều không được chứa trong ticket công khai:** raw JWT, refresh token, session cookie, client secret, mật khẩu, mã khôi phục, dữ liệu khách hàng thật và response body chưa khử nhạy cảm.

### 20.2. Viết một kết luận tốt

Một kết luận hữu ích nêu rõ:

- **Hành vi đã kiểm chứng:** trong build nào, bằng principal/fixture nào, backend phản hồi gì.
- **Chính sách mong đợi:** điều gì phải bị từ chối/cho phép.
- **Bằng chứng:** HTTP status/schema, field nhạy đã ẩn, request ID và test record.
- **Điều kiện tái hiện:** role, scope, token state, object ownership, request method.
- **Phạm vi ảnh hưởng:** loại dữ liệu/tài nguyên và số tuyến có khả năng chịu ảnh hưởng, tách điều đã xác minh với giả thuyết.
- **Khắc phục:** boundary cần sửa (controller/service/repository/gateway/cookie config).
- **Hồi quy:** một ca positive + một ca negative phù hợp.
- **Giới hạn:** những role, phiên, endpoint, trạng thái chưa được thử.

### 20.3. Ví dụ so sánh cách viết

Chưa tốt:

> “ZAP báo High, API có lỗ hổng nghiêm trọng. Cần sửa bảo mật ngay.”

Tốt hơn:

> “Trên staging build orders-demo-17, token Customer B hợp lệ đọc được JSON đơn ORD-A-17 thuộc Customer A qua GET /api/v1/orders/{id}. Positive controls A→A/B→B đạt; trace xác nhận resource server trả response. Trái policy chỉ chủ sở hữu xem đơn. Đã ẩn body/token; đề nghị ràng buộc truy vấn theo subject/tenant và thêm regression B→A.”

Mẫu thứ hai **không tự suy rộng** sang mọi tenant hay mọi order. Nó cho developer biết kiểm tra ở đâu và thế nào là sửa xong.

## 21. SAST và DAST bổ sung bằng chứng cho nhau

| Tình huống | DAST chứng minh được | SAST/Code review bổ sung |
|---|---|---|
| API bị BOLA khi đổi order ID | User B nhận dữ liệu A trong case cụ thể. | Tìm `findById` không gắn owner/tenant, policy gọi sai tầng. |
| 403 từ WAF khi thử input bất thường | Request bị chặn ở edge. | Kiểm tra path source-to-sink trong backend chưa reached. |
| Thiếu HttpOnly trên session cookie | `Set-Cookie` runtime và mục đích cookie. | Review Spring/session configuration, BFF behavior. |
| Input phản chiếu trong HTML | Request và response có marker; đôi khi test browser xác minh context. | Review escaping, templating, DOM sinks và CSP setup. |
| Login 302/401 ở tất cả endpoint | Test chưa vào business logic protected. | Review auth config để hiểu flow; không thay thế việc sửa scanner context. |
| 202 Accepted trên job export | API nhận job, chưa chứng minh worker output. | Review authorization ở job creation, status và download handlers. |
| API trả nhiều field nhạy | Response thực đã gửi các field đó trong principal test. | Review DTO mapping, serializer và field-level authorization. |

### 21.1. Không đóng finding SAST chỉ vì DAST im lặng

Semgrep/CodeQL có thể phát hiện source-to-sink trong mã, trong khi DAST:

- Không vào được endpoint vì thiếu auth.
- Bị WAF chặn.
- Không chọn được fixture/stage phù hợp.
- Không biết đường worker bất đồng bộ.
- Không quét đúng version code.
- Không tạo được input đến sink.

Khi đó cần ghi **SAST finding remains under review / DAST NOT_COVERED**, không gắn nhãn false positive chỉ vì không có bằng chứng runtime.

### 21.2. Không xem DAST như máy suy ra root cause

DAST có thể phát hiện response sai hoặc dữ liệu bị lộ, nhưng không tự chỉ đúng câu lệnh code đã gây ra nếu qua gateway, BFF, cache, ORM filter hoặc worker. Source review, test unit/integration và log có vai trò tìm **vị trí sửa** và tránh chữa triệu chứng.

## 22. Gắn kết quả triage vào CI/CD và release gate

### 22.1. Luồng kiểm tra

```mermaid
flowchart TD
    A["PR: source + config"] --> B["Semgrep / CodeQL + unit tests"]
    B --> C["Build + deploy staging"]
    C --> D["Auth smoke + test fixtures"]
    D --> E{"Phiên hợp lệ và route reachable?"}
    E -- "Không" --> X["AUTH_NOT_READY / SCAN_ERROR"]
    E -- "Có" --> F["DAST ZAP + API tests có scope"]
    F --> G["Thu HTTP instances, alerts, coverage"]
    G --> H["Triage: auth, backend, evidence, policy"]
    H --> I{"Finding được xác minh?"}
    I -- "Có" --> J["Security gate theo risk policy"]
    I -- "Chưa rõ" --> K["Review và bổ sung evidence"]
    I -- "Không, đúng policy" --> L["Expected/FP với lý do"]
    X --> K
```

### 22.2. Phân loại trạng thái tự động hóa

```text
AUTH_SMOKE_PASS          User test đăng nhập và API trả đúng principal
AUTH_NOT_READY           Thiếu/hết hạn token, session hoặc login flow hỏng
DAST_REACHED             Request đến đúng handler và có response phù hợp
DAST_NOT_COVERED         Chưa kiểm tra method/role/object/state đã cam kết
SCAN_ERROR               Proxy, TLS, DNS, parser, add-on hoặc timeout lỗi
FINDING_NEEDS_REVIEW     Alert chưa đủ evidence
FINDING_FALSE_POSITIVE   Alert đã được xác minh là sai trong context
VERIFIED_SECURITY_ISSUE  Hành vi trái security policy đã được xác nhận
EXPECTED_DENIAL          Negative test bị từ chối đúng nơi/chính sách
REGRESSION_PASS          Test lỗi cũ không còn tái hiện, positive controls vẫn hoạt động
```

Các nhãn là **gợi ý cho pipeline**, không phải trạng thái mặc định của ZAP. Kết quả có thể kết hợp nhiều nhãn: một scan đạt auth smoke nhưng chưa kiểm thử được DELETE; một job có verified issue và đồng thời có SCAN_ERROR ở phần khác.

### 22.3. Chọn release gate đúng rủi ro

- **Block theo policy** khi có verified issue nghiêm trọng trong scope ứng dụng.
- **Hold/review** nếu role/operation bắt buộc chưa được kiểm thử do lỗi xác thực hoặc scanner.
- **Chỉ chấp nhận điều kiện** với NOT_COVERED có owner, lý do và phương án thay thế; không âm thầm loại khỏi mẫu số.
- **Không coi severity thô là tất cả:** risk thực còn phụ thuộc tài sản, exposure, privileges và tác động.
- **Bảo vệ artifacts:** HTML/JSON/SARIF/HAR, browser traces và log CI phải được redacted/giới hạn quyền.
- **Pin versions:** ZAP image/add-on/rules, Semgrep/CodeQL rules và build ID để so sánh được giữa lần chạy.

### 22.4. Theo dõi xu hướng mà không bóp méo số liệu

| Metric | Có thể dùng để theo dõi | Cần báo kèm |
|---|---|---|
| Alert count theo severity | Tải triage và xu hướng tín hiệu. | Rule/profile/coverage thay đổi, tránh coi tăng alert = xấu đi tuyệt đối. |
| Verified issues | Số vấn đề đã chứng minh theo policy. | Độ phủ, phạm vi và mức trùng lặp findings. |
| False-positive rate | Chất lượng rule trong corpus đã review. | Chỉ số dựa trên mẫu đã được xem; không tính missing review như FP. |
| Authenticated operation coverage | Các operation với phiên hợp lệ đã reached/test. | Role, tenant, fixture và mức assertion. |
| Negative authorization coverage | Các cặp principal/object/method đã xác minh. | Mẫu số do security policy định nghĩa. |
| Scan failure rate | Tỷ lệ job auth/route/tool lỗi. | Không biến lỗi chạy thành test pass. |
| Median triage time | Thời gian từ alert tới quyết định có bằng chứng. | Ưu tiên risk và khối lượng findings. |
| Regression stability | Test lỗi cũ có còn xuất hiện sau sửa không. | Positive controls, build và environment consistency. |

**Không dùng số lượng finding giảm làm chỉ số duy nhất** nếu cùng thời gian đó scan authentication thất bại và coverage giảm.

## 23. Bài thực hành: phân loại mười dòng giao dịch DAST

### 23.1. Bối cảnh

API staging giả lập có:

- `GET /api/v1/orders/{id}` yêu cầu Bearer token.
- User A chỉ sở hữu `ORD-A-17`; User B chỉ sở hữu `ORD-B-19`.
- `GET /login` trả HTML; `GET /api/v1/products` là API public JSON.
- `PATCH /api/v1/orders/{id}` có side effect, chỉ thử trên fixture có thể rollback.
- WAF đặt trước API gateway; log service có request ID.
- Token Customer A hết hạn ở giữa lượt scan.

**Mọi request, response và kết quả dưới đây là dữ liệu học tập giả định**; không có phép thử nào đã chạy lên hệ thống thật.

| Dòng | Principal | Request | Observed | Gợi ý bối cảnh |
|---|---|---|---|---|
| H01 | Anonymous | GET orders/ORD-A-17 | `302 /login` | Redirect của web gateway. |
| H02 | Anonymous | GET /login | `200 text/html` | Trang đăng nhập. |
| H03 | A hợp lệ | GET orders/ORD-A-17 | `200 JSON owner=A` | Service trace xác nhận. |
| H04 | B hợp lệ | GET orders/ORD-A-17 | `200 JSON owner=A` | Service trace xác nhận, không sharing. |
| H05 | A expired | GET orders/ORD-A-17 | `401 JSON` | Auth log xác nhận token hết hạn. |
| H06 | B hợp lệ | GET orders/ORD-A-17 | `403 HTML` | WAF block trước service (một request test khác). |
| H07 | A hợp lệ | GET /api/v1/products | `200 HTML SPA` | Gateway fallback, chưa có Products API response. |
| H08 | A hợp lệ | POST /api/v1/reports | `202 job-A-004` | Worker chưa được quan sát. |
| H09 | A hợp lệ | PATCH orders/ORD-B-19 | `403 JSON` | Owner B phát hiện title đã đổi. |
| H10 | A hợp lệ | GET /api/v1/orders | `200 JSON` | Chỉ thử trạng thái mặc định, chưa có filter/role khác. |

### 23.2. Câu hỏi

1. Dòng nào là **positive control** xác nhận User A đọc đúng đơn A?
2. H04 đủ bằng chứng về BOLA chưa? Cần xác nhận những điều kiện nào?
3. Vì sao H01/H02 không chứng minh Orders API đã được kiểm tra?
4. Tại sao H05 phải ghi `AUTH_NOT_READY`, không coi là negative ownership test đạt?
5. H06 có thể ghi `EXPECTED_DENIAL` cho object authorization backend không?
6. H07 nhận `200` nhưng test Products API đã reached chưa?
7. Với H08, cần loại test bổ sung nào để kiểm tra báo cáo bất đồng bộ?
8. Vì sao H09 có thể là verified unauthorized mutation dù HTTP status `403`?
9. H10 có nghĩa toàn bộ GET orders đã đủ parameter/tenant coverage chưa?
10. Nếu ZAP có hai alert với cùng response H02, phải gộp/đối chiếu chúng như thế nào?
11. Những trường nào cần ẩn nếu đưa H03/H04 vào ticket?
12. Với release gate, phải phân loại riêng những gì để không có PASS sai?

### 23.3. Đáp án và lập luận

| Dòng | Nhận định có căn cứ |
|---|---|
| H01/H02 | Đã chạm luồng login; **NOT_COVERED** cho Orders protected handler nếu chưa có phiên. |
| H03 | Positive control A→A, đã xác nhận code path và JSON phù hợp trong case. |
| H04 | **Có bằng chứng mạnh về BOLA** nếu token B, fixture owner A, policy và service trace đều được xác minh; không tự suy ra mọi object đều lộ. |
| H05 | Token hết hạn; `AUTH_NOT_READY`, không chứng minh authorization theo owner. |
| H06 | WAF 403 **không chứng minh** resource server đã kiểm tra BOLA; ghi edge denial/not covered. |
| H07 | `200 HTML` là SPA fallback; operation JSON chưa reached. |
| H08 | `202` mới là accepted; cần job/status/output/role/side-effect tests có kiểm soát. |
| H09 | 403 nhưng DB đã đổi trái quyền → **unauthorized side effect**; cần fix transaction/policy. |
| H10 | Verified một path/request; thiếu parameter/role/state coverage khác. |

Với nhiều alert trên cùng response, không nên nhân đôi số lỗ hổng bằng số lần xuất hiện; hãy nhóm theo **root cause, endpoint, instance và phạm vi tác động**, nhưng giữ từng rule/transaction khi có nguyên nhân độc lập. Khi lưu ticket, ẩn token/cookie, dữ liệu người dùng thật và bất kỳ secret/PII nào; chỉ giữ fixture ID test, loại principal, status, schema, trace ID, policy và kết luận.

## 24. Bài thực hành nâng cao: tự lập hồ sơ triage từ ba nguồn

Đầu vào giả định được cung cấp trong lab:

1. Một alert ZAP cảnh báo thiếu thuộc tính cookie phiên trên `/auth/callback`.
2. Một chuỗi request/response gồm login redirect, `Set-Cookie`, API call `401` sau 20 phút.
3. Một truy vấn SAST ở Spring chỉ ra code lấy object theo `findById(id)` mà chưa rõ policy middleware.
4. Gateway log cho biết một request được WAF chặn; service log không thấy handler chạy.
5. Fixture Customer A/B, mỗi người có một tài nguyên do mình sở hữu.

Học viên cần tạo một bản ghi cho mỗi tình huống gồm:

- Operation và scan/build ID.
- Request method/path/body vector và response status/media type.
- Auth state của từng request, thời gian session và principal test.
- Edge/gateway/service source response với request/trace ID.
- Điều detector **khẳng định** và evidence **thực sự cho thấy**.
- Positive/negative controls để xác minh.
- Classification: VERIFIED, FP, NEEDS_REVIEW, NOT_COVERED hoặc SCAN_ERROR.
- Lý do rõ ràng, owner khắc phục và regression test.
- Thông tin nào bị mask/redacted trước khi chia sẻ.

**Tiêu chí đạt:** không biến response login thành bằng chứng API đã test; không đóng FP khi WAF chặn; không giả định token hợp lệ chỉ vì scanner có cấu hình authentication; và không gộp thiếu cookie flag với thiếu authorization.

## 25. Những ngộ nhận thường gặp

**“Alert High nghĩa là chắc chắn khai thác được.”** Sai. Risk/confidence là tín hiệu theo rule, cần xác minh điều kiện, đường request và tác động thực.

**“Có HTTP 200 nghĩa là đã vào API.”** Sai. Có thể HTML login, SPA fallback, cache hoặc mock.

**“Có HTTP 403 nghĩa là backend đã bảo vệ dữ liệu.”** Sai. WAF/gateway có thể chặn trước handler.

**“401 nghĩa là phân quyền theo object đã đạt.”** Sai. Khi chưa xác thực, chưa thử được quyền object.

**“Mọi 404 đều là tài nguyên không tồn tại.”** Sai. Một số API cố tình trả 404 để che việc user không có quyền; cần positive control.

**“ZAP đã đăng nhập lúc đầu thì mọi message sau đều authenticated.”** Sai. Token/cookie có thể hết hạn, bị đổi hoặc scanner mất context.

**“Evidence chứa marker là XSS đã thực thi.”** Sai. Cần xét context, escaping và hành vi browser ở phép thử được phép.

**“Scanner thấy thiếu HttpOnly trên cookie bất kỳ là lỗi session nghiêm trọng.”** Sai. Phải phân biệt cookie phiên và cookie không nhạy cảm.

**“Response 202 chứng minh tác vụ an toàn.”** Sai. Worker/job và quyền trên output là một phần flow khác.

**“Không tái hiện được vì WAF nên finding SAST là FP.”** Sai. Đó có thể là khoảng trống DAST trên backend.

**“Không có alerts nghĩa là không có lỗ hổng.”** Sai. Phải kèm coverage theo auth, role, method, route, input và rule.

**“Triage chỉ cần status và ảnh chụp ZAP.”** Sai. Cần HTTP request/response đã redacted, môi trường/build, principal, expected/observed, log và assertion phù hợp.

**“Đưa raw token vào ticket giúp dễ tái hiện.”** Không nên. Dùng test harness và marker/fixture, không phát tán credential còn hiệu lực.

**“Một response bị từ chối thì không thể có side effect.”** Sai. Mutation có thể xảy ra trước khi ném lỗi hoặc trước khi rollback được áp đúng.

## 26. Checklist đọc một cảnh báo DAST

| Giai đoạn | Câu hỏi kiểm tra |
|---|---|
| **Scope** | Target có thuộc staging/scope được phép, không chuyển sang production/IdP khác? |
| **Build** | Phiên bản ZAP/rule, application commit, gateway config có ghi nhận? |
| **Alert** | Tên, risk, confidence, description, evidence và instance nào? |
| **Request** | Method, path template, query/body/header/cookie vector nào? |
| **Principal** | User/role/tenant nào, token/cookie thuộc ai, còn hạn không? |
| **Redirect** | Có chuyển hướng tới login/IdP hoặc host khác không? |
| **Response** | Status, Content-Type, body, Set-Cookie, Location và cache policy? |
| **Source** | WAF/gateway/backend/CDN/cache nào trả response? |
| **Route** | Service handler đã thực sự reached, hay chỉ edge observed? |
| **Fixture** | Object/tenant/workflow state có chính xác và có positive control? |
| **Policy** | Hành vi nào được cho phép/bị cấm theo hợp đồng bảo mật? |
| **Reproduction** | Có tái hiện với marker và dữ liệu giả trong phạm vi được phép? |
| **Side effects** | Với POST/PATCH/DELETE/202, đã readback DB/job/event đúng cách? |
| **SAST correlation** | Code/annotation/query/validation có giải thích hành vi hoặc khoảng trống DAST? |
| **Classification** | Verified issue, hardening, FP, expected, needs review, not covered hay scan error? |
| **Coverage** | Method, role, object, state và rule nào chưa được thử? |
| **Evidence safety** | Token, cookie, password, PII và body nhạy cảm đã được ẩn? |
| **Owner** | Ai sửa code/config/test, ai phê duyệt exception và đánh giá tác động? |
| **Regression** | Có positive + negative assertions cho lỗi đã xác minh? |

## 27. Tổng kết

**Đọc báo cáo DAST là đọc bằng chứng HTTP trong trạng thái xác thực cụ thể**, không phải chỉ đọc tên cảnh báo hay số lượng alerts. Với mỗi finding, phải biết request nào được gửi, response nào được quan sát, scanner có đúng phiên và quyền không, redirect đến đâu, WAF/gateway hay backend tạo response, và điều gì đã thật sự được kiểm tra. **401/403, 200 HTML, 202 Accepted, 404 và 5xx đều cần diễn giải theo contract, auth state và nguồn response.**

Trong thực hành, hãy tách **alert — message — testcase — coverage**; dùng positive/negative controls với tài khoản và fixture staging; đối chiếu HTTP History, service trace, log gateway và source review. Chỉ xác nhận lỗ hổng khi có **hành vi trái chính sách đã được chứng minh**; chỉ đóng false positive khi detector sai có bằng chứng; giữ nguyên nhãn **NOT_COVERED/SCAN_ERROR** khi scanner không đến đúng code path hoặc hết phiên. Không tự bỏ qua WAF, mở rộng scope hay dùng credential production để “hoàn thành” một phép kiểm tra.

Trong module **DEVSECOPS_SAST_DAST**, **OWASP ZAP** hỗ trợ nhìn thấy hành vi runtime, còn **Semgrep/CodeQL** giúp xác minh đường mã nguồn, chính sách và khả năng sửa lỗi. Khi các finding gắn được với **request/response đã khử nhạy cảm, build, principal, expected/observed và regression tests trong CI/CD**, báo cáo DAST trở thành tài liệu có thể kiểm chứng và dùng để ra quyết định, thay vì một danh sách severity không có ngữ cảnh.
