# Sử dụng công cụ HTTP cùng log đã che dữ liệu nhạy cảm

## 1. Mục tiêu và nguyên tắc làm việc

Khi chẩn đoán Keycloak, công cụ HTTP giúp quan sát request, response, TLS, redirect và thời gian phản hồi. Log giúp liên kết các quan sát đó với xử lý trong Keycloak, proxy, ứng dụng và API.

Hai nguồn bằng chứng này chỉ hữu ích khi được thu thập có chủ đích. Một request đến token endpoint có thể chứa refresh token hoặc client secret; một response SAML có thể chứa nhiều thuộc tính cá nhân; một HAR có thể chứa cookie cho phép sử dụng lại phiên.

Mục tiêu không phải ghi lại mọi byte. Mục tiêu là giữ đủ dữ kiện để kiểm tra một giả thuyết cụ thể, đồng thời kiểm soát dữ liệu được lưu và chia sẻ.

Sau bài học, người học có thể:

- Chọn công cụ phù hợp với lớp lỗi cần kiểm tra.
- Dựng một request tối thiểu để tái hiện vấn đề.
- Phân biệt lỗi mạng/TLS, HTTP, giao thức và chính sách IAM.
- Thiết kế log theo danh sách trường được phép.
- Kiểm chứng việc che dữ liệu trên toàn đường thu thập log.
- Tạo một gói bằng chứng có thể bàn giao mà không chứa credential thật.

Nội dung dùng HTTP và các khái niệm IAM chung, không phụ thuộc ngôn ngữ lập trình hoặc framework.

## 2. Chọn công cụ theo câu hỏi

| Công cụ | Phù hợp để quan sát | Điểm cần lưu ý |
|---|---|---|
| Công cụ HTTP dòng lệnh | DNS, TLS, status, header và request có kiểm soát | Lệnh, output, history và process arguments có thể chứa bí mật |
| HTTP client có giao diện | Request lặp lại, môi trường thử nghiệm, xem response | Kiểm tra cơ chế lưu, đồng bộ cloud và chia sẻ collection |
| Công cụ mạng trình duyệt | Cookie, redirect, CORS và ngữ cảnh iframe | HAR, ảnh chụp và thao tác copy request có thể chứa token/cookie |
| Log ứng dụng | Giai đoạn xử lý, lỗi giao dịch và quyết định nội bộ | Cần lược đồ rõ ràng và không ghi raw request/response |
| Log Keycloak và sự kiện | Xác thực, cấp token, lỗi quản trị hoặc nghiệp vụ danh tính | Khả năng và trường dữ liệu phụ thuộc phiên bản/cấu hình |
| Log proxy hoặc ingress | Tuyến request, status, thời gian và upstream | URL query, header và body có thể bị ghi ngoài ý muốn |
| APM hoặc distributed tracing | Liên kết nhiều thành phần, độ trễ và lỗi phụ thuộc | Cơ chế tự thu thập có thể giữ header/body ngoài log ứng dụng |

Không dùng một request dòng lệnh thành công để kết luận luồng trình duyệt đã đúng. Công cụ dòng lệnh không tái hiện đầy đủ chính sách SameSite, cookie bên thứ ba, iframe hay cơ chế CORS của trình duyệt.

Ngược lại, một thông báo lỗi giao diện không đủ để kết luận Keycloak ngừng hoạt động. Cần tìm request đầu tiên có kết quả khác mong đợi.

## 3. Bắt đầu từ giả thuyết và request tối thiểu

Trước khi bật verbose log, viết một câu hỏi có thể kiểm tra được:

- Discovery có công bố issuer nội bộ không?
- Token endpoint có trả lỗi xác thực client không?
- Callback có nhận cookie giao dịch không?
- Một request refresh có bị gửi hai lần không?
- Lỗi xuất hiện ở proxy hay ở Keycloak?

Sau đó xác định bằng chứng tối thiểu cho câu hỏi. Ví dụ, để kiểm tra issuer, không cần token người dùng hoặc log body của token endpoint.

Một hồ sơ tái hiện ngắn gồm:

```text
Môi trường: test, artifact đã xác định
Luồng: OIDC discovery
Kỳ vọng: issuer công khai của realm
Thực tế: issuer chứa hostname nội bộ
Request: GET discovery URL
Bằng chứng: status, bốn trường metadata và mã tương quan nếu có
```

Ưu tiên tài khoản, client và dữ liệu thử nghiệm với quyền tối thiểu. Không dùng credential quản trị sản xuất cho một phép kiểm tra endpoint công khai.

## 4. Dùng HTTP client để phân loại lớp lỗi

Có thể phân tích theo thứ tự:

```mermaid
flowchart TD
    N[DNS và kết nối mạng] --> T[TLS và danh tính endpoint]
    T --> H[HTTP status, header và định tuyến]
    H --> P[Thông điệp giao thức OIDC, OAuth hoặc SAML]
    P --> I[Phiên, client, quyền và chính sách IAM]
    I --> A[Hành vi ứng dụng và tài nguyên]
```

Một lỗi DNS chưa đến giai đoạn kiểm tra client secret. Một chứng chỉ TLS không đúng hostname chưa chứng minh tài khoản bị khóa. HTTP 200 cũng không chứng minh một assertion hoặc token được ứng dụng chấp nhận.

### 4.1. Request công khai an toàn để thu hẹp vấn đề

Ví dụ đọc một phần metadata OIDC bằng `curl` và `jq`:

```bash
curl --fail --silent --show-error \
  --connect-timeout 5 \
  --max-time 15 \
  'https://sso.example.com/realms/partners/.well-known/openid-configuration' \
  | jq '{issuer, authorization_endpoint, token_endpoint, jwks_uri}'
```

Thay URL bằng môi trường được phép kiểm tra. Các thời hạn trong ví dụ chỉ minh họa giới hạn chờ của công cụ, không phải cấu hình chuẩn cho mọi hệ thống.

Request này giúp quan sát URL công bố mà không gửi credential. Nếu thất bại, giữ lại loại lỗi và status phù hợp; không tự thêm tùy chọn bỏ kiểm tra chứng chỉ để biến kết quả thành thành công.

### 4.2. Đo thời gian mà không lưu body

Với endpoint công khai phù hợp, có thể quan sát kết quả và độ trễ:

```bash
curl --silent --show-error \
  --output /dev/null \
  --write-out 'status=%{http_code} connect=%{time_connect} tls=%{time_appconnect} total=%{time_total}\n' \
  'https://sso.example.com/realms/partners/.well-known/openid-configuration'
```

`/dev/null` là ví dụ trên hệ Unix; trên nền tảng khác sử dụng đích bỏ output tương ứng. Thời gian đo là quan sát từ vị trí chạy lệnh, không tự phân tách toàn bộ độ trễ xử lý trong server.

Không dùng HEAD đến token endpoint rồi kết luận POST của một grant sẽ thành công. Phương thức và thông điệp cần khớp câu hỏi đang kiểm tra.

## 5. Tái hiện request có credential

Một request làm mới token về mặt cấu trúc có thể là:

```http
POST /realms/partners/protocol/openid-connect/token HTTP/1.1
Host: sso.example.com
Content-Type: application/x-www-form-urlencoded
Authorization: <phương thức xác thực client nếu được yêu cầu>

grant_type=refresh_token&refresh_token=<SECRET>&client_id=<TEST_CLIENT>
```

Đây là mẫu minh họa, không chứa giá trị thực. Khi tái hiện:

- Dùng đúng endpoint, grant và phương thức client authentication.
- Mã hóa form đúng; không nối chuỗi credential vào URL.
- Cấp bí mật qua cơ chế cục bộ được bảo vệ của công cụ.
- Kiểm tra nơi công cụ lưu môi trường, lịch sử và response.
- Không xuất collection kèm giá trị bí mật để bàn giao.

Dùng biến môi trường không tự bảo đảm an toàn. Khi shell thay biến vào đối số lệnh, giá trị có thể xuất hiện trong process arguments hoặc output chẩn đoán. Cần hiểu cách công cụ nhận bí mật, quyền truy cập máy và các kênh ghi lại lệnh.

Không tự động đi theo mọi redirect đối với request chứa credential. Trước hết kiểm tra nguyên nhân endpoint trả 3xx và hành vi chuyển tiếp phương thức/body/header của công cụ. Token endpoint được cấu hình sai đường dẫn cần được sửa đúng nguồn, thay vì gửi bí mật qua một chuỗi redirect chưa hiểu rõ.

Authorization code và một số refresh token có ràng buộc sử dụng hoặc xoay. Gửi lại một request đã dùng có thể thất bại đúng theo chính sách. Tạo giao dịch thử nghiệm mới khi cần, thay vì replay vô hạn một message cũ.

## 6. Verbose, trace và “copy as curl” cần được xem như dữ liệu nhạy cảm

Các chế độ verbose hoặc trace có thể ghi header, URL và đôi khi cả body ở dạng thô. Một file trace chỉ chứa “thông tin mạng” vẫn có thể chứa credential.

Thao tác “copy as curl” từ trình duyệt thường sao chép cookie, authorization header và tham số giao dịch. Trước khi lưu hoặc gửi lệnh, loại bỏ giá trị thực và thay bằng placeholder rõ ràng.

Không che token bằng cách giữ vài ký tự đầu/cuối rồi cho rằng đã an toàn. Mảnh token, session identifier, OTP hoặc thông tin đối chiếu vẫn có thể nhạy cảm. Nếu mục tiêu chỉ là phân biệt hai lần thử, dùng mã lần thử riêng thay vì một phần của credential.

Ảnh chụp cũng cần kiểm tra các vùng phụ: URL trên thanh địa chỉ, query string, tab preview, header mở rộng và tooltip có thể lộ dữ liệu dù body đã được che.

## 7. Những dữ liệu nào cần được loại khỏi log thông thường?

| Nhóm | Ví dụ |
|---|---|
| Thông tin xác thực | Mật khẩu, OTP, recovery code, client secret, private key |
| Token | Access token, refresh token, ID token, device code và token trao đổi |
| Header/cookie | `Authorization`, `Proxy-Authorization`, `Cookie`, `Set-Cookie`, API key |
| Tham số giao thức | Authorization code, PKCE verifier, assertion và message SAML |
| Dữ liệu giao dịch cần hạn chế | State, nonce, RelayState và các định danh liên kết có thể bị lạm dụng hoặc đối chiếu |
| Dữ liệu cá nhân | Email, số điện thoại, địa chỉ, thuộc tính người dùng không cần thiết cho chẩn đoán |
| Payload nghiệp vụ | Nội dung tài liệu hoặc dữ liệu tenant không liên quan đến lỗi |

Danh sách này không đầy đủ cho mọi tích hợp. Một hệ thống có thể đặt bí mật trong trường tùy biến, nested JSON, URL, multipart form hoặc exception message.

Base64, URL encoding hoặc một tên trường khác không làm dữ liệu hết nhạy cảm. Regex chỉ nhận diện chuỗi giống JWT sẽ bỏ sót token opaque, cookie, mật khẩu và assertion SAML.

## 8. Ưu tiên danh sách cho phép

Thay vì log toàn bộ request rồi cố xóa các trường nguy hiểm, xây dựng bản ghi từ những trường được cho phép cho từng loại sự kiện.

Ví dụ với một lần refresh thất bại:

```json
{
  "schema_version": 1,
  "timestamp": "2026-11-30T08:30:00Z",
  "event": "oidc.refresh.completed",
  "request_ref": "req-84d2",
  "realm_ref": "realm-test-01",
  "client_ref": "client-test-07",
  "route": "/realms/{realm}/protocol/openid-connect/token",
  "method": "POST",
  "status": 400,
  "outcome": "rejected",
  "error_code": "invalid_grant",
  "duration_ms": 47,
  "refresh_generation": 12,
  "instance": "app-a"
}
```

Bản ghi không chứa refresh token nhưng vẫn giúp biết request thuộc loại nào, đến instance nào và có dùng thế hệ token cũ không.

Các tham chiếu realm/client/phiên cần được thiết kế theo nhu cầu và chính sách dữ liệu. Tên realm hoặc client có thể tự tiết lộ tên tổ chức; không mặc định mọi identifier đều an toàn để chia sẻ công khai.

### 8.1. Error description không mặc nhiên an toàn

Một thông báo exception hoặc `error_description` từ phía khác có thể chứa đầu vào, URL, tên người dùng hoặc dữ liệu bí mật. Không copy nguyên chuỗi vào log chỉ vì nó có nhãn “error”.

Ưu tiên mã lỗi hoặc nhóm lỗi đã được ánh xạ, với thông tin bổ sung đã qua kiểm soát. Nếu cần lưu chi tiết hơn trong một phiên chẩn đoán, giới hạn phạm vi, quyền truy cập, thời gian lưu và quy trình làm sạch.

### 8.2. Chuẩn hóa route thay vì lưu URL thô

URL đầy đủ có thể chứa code, state, email hoặc thông tin tài nguyên trong query/path. Log route template và các trường được chọn giúp giữ ngữ cảnh mà không lưu mọi giá trị.

Ví dụ:

```text
route=/realms/{realm}/protocol/openid-connect/auth
```

hữu ích hơn việc lưu toàn bộ URL authorization kèm các tham số giao dịch. Nếu cần một tham số cụ thể, định nghĩa riêng lý do và quy tắc xử lý của nó.

## 9. Che dữ liệu phải diễn ra trước khi lưu vào từng kênh

Một bộ lọc ở hệ thống xem log không xóa dữ liệu đã được proxy, collector hoặc kho lưu trữ thô ghi lại.

```mermaid
flowchart LR
    R[Request và xử lý IAM] --> S[Tạo sự kiện với trường được phép]
    S --> L[Log có cấu trúc]
    L --> C[Collector và vận chuyển]
    C --> V[Kho tìm kiếm và lưu trữ]
    V --> E[Export hoặc ticket]
    R --> P[Proxy, WAF và APM cần chính sách riêng]
```

Cần kiểm soát mọi nguồn thu thập:

- Log ứng dụng và middleware HTTP.
- Log server Keycloak.
- User events và admin events.
- Reverse proxy, ingress, WAF hoặc gateway.
- APM, tracing, error tracking và crash report.
- Console, CI output và HTTP client history.
- File debug tạm, HAR và gói hỗ trợ.

Một thay đổi ở logger ứng dụng không tự thay đổi chính sách body capture của APM. Tương tự, việc che authorization header ở proxy không ngăn ứng dụng log refresh token nằm trong form body.

Đối với sự kiện quản trị, việc lưu representation có thể tăng lượng dữ liệu cấu hình hoặc dữ liệu người dùng được ghi lại. Xác nhận nội dung thực tế và cấu hình phù hợp trên đúng phiên bản; không giả định mọi trường credential đều được mọi lớp tự động che.

## 10. Kỹ thuật che dữ liệu và các giới hạn

### 10.1. Xử lý theo cấu trúc

Nếu bắt buộc cần tạo bản sao đã che của một payload, xử lý theo Content-Type và lược đồ được hỗ trợ:

- JSON: xử lý cả object lồng nhau và array.
- Form URL encoded: giải mã đúng tên trường và giá trị, kể cả trường lặp.
- Header: tên không phân biệt hoa/thường; xử lý các dạng tương ứng.
- Query: chỉ giữ các tham số đã được cho phép.
- SAML/XML: ưu tiên không log toàn bộ message; trích các metadata chẩn đoán được cho phép bằng parser an toàn.

Nếu không phân tích được payload hoặc gặp loại dữ liệu không được hỗ trợ, bỏ body và ghi trạng thái như `body_omitted`, thay vì ghi raw để “không mất bằng chứng”.

### 10.2. Không dựa vào blacklist duy nhất

Một blacklist `password`, `token`, `secret` có thể bỏ sót tên tùy biến, khác biệt chữ hoa/thường hoặc dữ liệu đặt trong exception. Nó có thể là lớp bổ sung, nhưng không thay thế danh sách cho phép và hiểu biết về endpoint.

Endpoint cấp token, đăng nhập, trao đổi assertion và quản trị credential thường không cần raw body trong log vận hành.

### 10.3. Chống log injection và giới hạn kích thước

Đầu vào có thể chứa ký tự xuống dòng hoặc dữ liệu rất lớn. Dùng serializer có cấu trúc, giới hạn độ dài và tránh nối chuỗi thô để một giá trị không tạo thành bản ghi giả hoặc làm tràn hệ thống log.

Việc cắt ngắn không phải che bí mật. Một giá trị chứa token vẫn cần được loại bỏ, không chỉ giảm từ hàng nghìn ký tự xuống vài trăm ký tự.

### 10.4. Liên kết sự kiện không cần dấu vết token

Dùng request reference, transaction reference nội bộ hoặc số thế hệ trạng thái để đối chiếu. Không mặc định băm token là an toàn: dấu vết ổn định vẫn có thể giúp liên kết hoạt động, còn bí mật có entropy thấp có thể bị đoán nếu chỉ băm thông thường.

Nếu có nhu cầu đặc biệt về dấu vết liên kết, phải thiết kế riêng cơ chế, quyền truy cập, vòng đời và rủi ro dữ liệu. Phần lớn chẩn đoán HTTP không cần giữ dấu vết được dẫn xuất từ credential.

## 11. Correlation giữa proxy, Keycloak và ứng dụng

Một request reference giúp tìm cùng giao dịch ở nhiều thành phần mà không mang credential vào log. Cần biết thành phần nào tạo và cách chuyển tiếp nó.

Không tin hoàn toàn giá trị request ID do client ngoài gửi. Gateway có thể tạo ID mới hoặc xác thực/giới hạn định dạng trước khi chuyển tiếp. Log có cấu trúc cần xử lý giá trị đầu vào như dữ liệu, không như một đoạn văn bản điều khiển.

Không phải mọi thành phần đều hỗ trợ cùng header hoặc tự ghi cùng correlation ID. Khi cần, kết hợp các dữ kiện tối thiểu như timestamp, route, client reference, instance và mã lỗi; xác nhận khả năng cụ thể của bản triển khai.

Đồng hồ của các nút cần được đồng bộ để đối chiếu thời gian có ý nghĩa. Đo duration bằng cơ chế phù hợp trong từng tiến trình; không suy ra độ trễ chính xác bằng cách trừ hai timestamp từ các máy đang lệch đồng hồ.

## 12. Quy trình chẩn đoán thực tế

Giả sử ứng dụng báo refresh thất bại không thường xuyên.

1. **Chốt phạm vi:** Chọn tài khoản/client thử nghiệm và một khoảng thời gian tái hiện.
2. **Quan sát request:** Xác nhận endpoint, method, Content-Type và HTTP status; không log token.
3. **Đọc lỗi theo giao thức:** Phân biệt `invalid_grant`, `invalid_client`, timeout và lỗi proxy.
4. **Liên kết sự kiện:** Tìm request reference và các bản ghi cùng ngữ cảnh.
5. **Kiểm tra cạnh tranh:** Quan sát số thế hệ refresh và số lần started/success/rejected.
6. **Xác định nguyên nhân:** Ví dụ hai instance cùng sử dụng thế hệ cũ.
7. **Sửa đúng chỗ:** Điều phối làm mới và cập nhật trạng thái, không tăng mọi timeout.
8. **Kiểm chứng:** Tái hiện song song trong phạm vi kiểm thử và xác nhận không có bí mật lọt vào log.
9. **Thu gọn chẩn đoán:** Gỡ cấu hình thu thập bổ sung và xử lý file tạm theo chính sách.

Quy trình này có thể tìm lỗi cạnh tranh mà không cần biết giá trị refresh token. Nếu một bản ghi chỉ hữu ích khi chứa token thật, xem lại thiết kế quan sát trước khi mở rộng ghi log.

## 13. Kiểm thử việc che dữ liệu

Cần kiểm thử cả chính sách trường được phép và các kênh có thể ghi dữ liệu ngoài ý muốn.

Dùng các sentinel giả, dễ tìm, không có giá trị xác thực thật:

```text
TEST_ONLY_PASSWORD_SENTINEL
TEST_ONLY_REFRESH_SENTINEL
TEST_ONLY_COOKIE_SENTINEL
```

Đặt chúng vào những vị trí được kiểm thử trong môi trường kiểm soát: header, query, form, JSON lồng nhau, message lỗi và các kiểu payload hệ thống thực sự tiếp nhận.

Sau đó kiểm tra:

| Ca kiểm thử | Kết quả cần có |
|---|---|
| Request thành công có trường nhạy cảm | Sentinel không xuất hiện ở các sink log được kiểm tra |
| Request bị từ chối | Exception/error path vẫn không ghi raw payload |
| Header khác kiểu chữ | Vẫn được loại bỏ theo quy tắc header |
| Form/JSON có trường lặp hoặc lồng nhau | Không lộ giá trị ở nhánh khác |
| Payload lỗi hoặc Content-Type không hỗ trợ | Body bị bỏ, không fallback sang raw |
| Verbose/APM capture được cấu hình | Không tạo kênh thu thập vượt chính sách |
| Export log hoặc gói hỗ trợ | Không bổ sung lại bí mật từ nguồn thô |
| Chuỗi xuống dòng/kích thước lớn | Log vẫn có cấu trúc và giới hạn phù hợp |

Tìm cả các biểu diễn được công cụ có thể ghi như URL encoded hoặc Base64 khi chúng thuộc đường xử lý thực tế. Không chỉ tìm một chuỗi JWT mẫu rồi kết luận mọi bí mật đã được che.

Kiểm tra các sink đã xác định: console, file, collector, APM, kho lưu trữ và artifact CI nếu chúng tham gia. Không tuyên bố đã kiểm chứng toàn hệ thống khi chỉ kiểm tra output của một hàm redaction.

## 14. Gói bằng chứng để bàn giao

Một gói bằng chứng ngắn thường gồm:

- Môi trường, phiên bản và artifact liên quan.
- Mô tả kỳ vọng/thực tế.
- Request mẫu đã thay credential bằng placeholder.
- Method, route, status và mã lỗi cần thiết.
- Một đoạn log có cấu trúc đã được kiểm tra dữ liệu.
- Mốc thời gian, request reference và instance.
- Những thay đổi gần nhất và giả thuyết đã được xác minh.

Ví dụ response dùng để minh họa cấu trúc phải được ghi rõ đã thay dữ liệu:

```json
{
  "access_token": "[REDACTED]",
  "refresh_token": "[REDACTED]",
  "expires_in": 300,
  "token_type": "Bearer"
}
```

Không coi bản minh họa này là lý do để log response token trong vận hành. Nếu chỉ cần biết token được cấp và TTL bao nhiêu, ghi sự kiện thành công cùng các trường được phép là đủ.

Trước khi gửi gói bằng chứng, kiểm tra lại nội dung cuối cùng, gồm file đính kèm và metadata. Bản đã che ở một cửa sổ không bảo đảm file được export từ công cụ cũng đã được che.

## 15. Khi phát hiện credential đã lọt vào log

Nếu phát hiện credential thật trong log, cần xử lý giá trị đã bị ghi cùng nguồn gây rò rỉ:

1. Dừng hoặc thu hẹp cơ chế ghi dữ liệu gây lỗi.
2. Xác định loại credential, phạm vi và các nơi đã lưu/truyền.
3. Thu hồi, xoay hoặc chấm dứt phiên theo khả năng và quy trình phù hợp.
4. Hạn chế truy cập và xử lý các bản sao theo chính sách vận hành.
5. Sửa logger/capture và kiểm thử lại trước khi bật thu thập.

Xóa một dòng khỏi giao diện xem log không bảo đảm dữ liệu đã biến mất khỏi archive, index, export hoặc artifact khác. Cũng không coi việc che ở dashboard là thay thế việc xử lý credential còn có hiệu lực.

Mức xử lý phụ thuộc loại dữ liệu và phạm vi thực tế; xác định bằng chứng trước khi mở rộng hành động.

## 16. Bài tập áp dụng

Một nhóm đang dùng HTTP client để chẩn đoán lỗi token. Collection được chia sẻ qua dịch vụ đồng bộ; một request có refresh token trong form, một request khác có client authentication trong header. Ứng dụng không ghi body nhưng APM đang tự thu thập request và response.

Hãy xây dựng phương án trả lời:

1. Những nơi nào có thể đã lưu credential?
2. Request tối thiểu nào giúp phân biệt lỗi mạng, xác thực client và grant?
3. Trường log nào đủ để phát hiện hai lần refresh cùng thế hệ?
4. Vì sao che `Authorization` tại proxy chưa xử lý refresh token trong form?
5. Làm sao kiểm thử redaction cả trên đường thành công và exception?
6. Gói bằng chứng nào có thể bàn giao mà không chứa token thật?
7. Cần thay đổi gì trước khi tiếp tục đồng bộ hoặc export collection?

Một kết quả phù hợp là giảm request về dữ liệu cần thiết, đưa bí mật vào cơ chế cục bộ được bảo vệ, kiểm soát capture của APM và dùng log sự kiện có trường được phép. Sau đó tái hiện lỗi và kiểm tra các sink bằng sentinel giả trước khi mở rộng thu thập.

## 17. Nguyên tắc ghi nhớ

Công cụ HTTP giúp quan sát điều đã được gửi và nhận; log có cấu trúc giúp giải thích điều hệ thống đã làm. Hai nguồn cần liên kết bằng ngữ cảnh chẩn đoán, không bằng việc sao chép credential.

Hãy thu thập theo giả thuyết, xác thực TLS, giữ ranh giới giao thức và tạo log từ danh sách trường được phép. Việc che dữ liệu chỉ được coi là có bằng chứng khi đã kiểm tra những đường và nơi lưu trữ thực sự tham gia vào quá trình vận hành.