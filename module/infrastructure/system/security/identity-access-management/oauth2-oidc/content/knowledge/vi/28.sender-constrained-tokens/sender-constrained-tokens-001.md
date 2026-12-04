# Bearer token và nguy cơ người giữ token sử dụng lại

Trong OAuth 2.0, access token cho phép client truy cập resource server theo phạm vi quyền mà authorization server đã cấp. Một loại phổ biến là **bearer token**: bên nào nắm giữ token đều có thể trình token để sử dụng, không cần chứng minh mình là client đã nhận token ban đầu. Vì vậy, nếu bearer token bị sao chép từ thiết bị, log, URL, proxy hoặc bộ nhớ, kẻ tấn công có thể phát lại token trong thời gian token còn hiệu lực.

Bearer token giúp triển khai đơn giản và tương thích rộng, nhưng bản thân token không ràng buộc việc sử dụng với một thiết bị, ứng dụng hoặc khóa cụ thể. TLS bảo vệ token khi truyền trên kết nối, nhưng không ngăn được việc token bị lấy từ endpoint đã giải mã dữ liệu, từ log hoặc từ nơi lưu trữ. Cần kết hợp bảo vệ đường truyền, lưu trữ, phạm vi quyền, thời hạn và khả năng thu hồi; với hệ thống có rủi ro cao, có thể dùng sender-constrained token như mTLS-bound access token hoặc DPoP-bound access token.

Trong module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`, hiểu đúng rủi ro bearer token là nền tảng để thiết kế bảo vệ access token cho ứng dụng web, mobile và dịch vụ. Nội dung áp dụng ở mức OAuth/OIDC tổng quát, không phụ thuộc Java, Spring hoặc Spring Security.

## 1. Bearer token là gì?

Bearer token là credential mà quyền sử dụng dựa trên việc nắm giữ token. Khi client gửi token đến resource server theo cách được giao thức quy định, resource server kiểm tra token và quyết định request có được phép hay không. Resource server không nhất thiết biết ai đang cầm token ở thời điểm gửi request; nó tin rằng token hợp lệ và được trình đúng cách.

Ví dụ một API request:

```http
GET /api/profile HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
```

Nếu token hợp lệ, chưa hết hạn, dành cho API này và có đủ quyền, API có thể trả dữ liệu. Nếu kẻ tấn công sao chép được chính token đó, họ có thể gửi một request tương tự từ thiết bị hoặc tiến trình khác. Resource server có thể không phân biệt được request của client thật và request phát lại chỉ dựa trên bearer token.

Đặc tính này thường được tóm tắt là: **ai có token thì có thể dùng token**. Đây là đặc tính của bearer credential, không phải lỗi trong cách mã hóa JWT hay một lỗi riêng của nhà cung cấp.

## 2. Bearer token được sử dụng như thế nào?

OAuth 2.0 Bearer Token Usage (RFC 6750) quy định cách gửi bearer access token đến protected resource. Cách phổ biến là dùng HTTP Authorization header với scheme `Bearer`.

```http
Authorization: Bearer <access-token>
```

Resource server cần xác minh token theo loại token và profile đã thống nhất. Với JWT access token, việc xác minh thường gồm chữ ký, issuer, audience, thời hạn và quyền. Với opaque token, resource server có thể dùng introspection hoặc cơ chế trạng thái được AS hỗ trợ.

Token không tự động cho phép mọi hành động. Sau khi xác minh token, API vẫn phải kiểm tra:

- Audience có chứa resource server hiện tại không?
- Scope hoặc quyền có đủ cho endpoint/action không?
- Subject có được truy cập object cụ thể và tenant tương ứng không?
- Token có bị thu hồi hoặc bị ràng buộc với một khóa/chứng thư khác không?

Bearer token chỉ là một cách trình credential. Nó không thay thế authorization logic ở resource server.

## 3. Vì sao người giữ token có thể phát lại request?

Bearer token không mang bằng chứng mật mã gắn với từng request. Nếu attacker có được chuỗi token, họ có thể tạo request mới và gắn token vào header. Token có thể được sử dụng lại cho nhiều request trong phạm vi quyền và thời hạn còn hiệu lực.

```mermaid
sequenceDiagram
    participant C as Client hợp lệ
    participant API as Resource server
    participant A as Attacker
    C->>API: Request + Bearer token T
    API-->>C: Response được phép
    Note over C: Token T bị lộ từ log hoặc thiết bị
    A->>API: Request giả mạo + cùng token T
    API->>API: Xác minh T như bearer credential
    API-->>A: Có thể trả dữ liệu nếu T vẫn hợp lệ
```

Kẻ tấn công không cần biết mật khẩu người dùng hoặc chạy lại authorization flow nếu token còn dùng được. Họ cũng không nhất thiết cần sửa token; chỉ cần sao chép nguyên vẹn token và gửi lại.

Một số API có thể phát hiện hành vi bất thường qua IP, thiết bị, tần suất hoặc mẫu truy cập. Tuy nhiên, các tín hiệu này là lớp phát hiện rủi ro, không phải bằng chứng mật mã rằng token chỉ được dùng bởi đúng client ban đầu.

## 4. Các đường bearer token có thể bị lộ

Token có thể bị lấy ở nhiều lớp trong hệ thống:

| Nơi rò rỉ | Ví dụ | Hệ quả |
| --- | --- | --- |
| URL query string | Đưa token vào `?access_token=...`. | Token có thể xuất hiện trong browser history, proxy log, analytics và referrer. |
| Application log | Log toàn bộ request header hoặc body. | Người có quyền đọc log có thể lấy token. |
| Reverse proxy/API gateway | Access log hoặc tracing thu thập Authorization header. | Token lan sang hệ thống quan sát và lưu trữ tập trung. |
| Browser/app storage | Lưu token trong local storage, file cấu hình hoặc database không bảo vệ. | Malware, XSS hoặc user/process khác có thể lấy token. |
| Crash dump/debugger | Memory dump hoặc debug output chứa token. | Credential bị lưu ngoài vòng đời dự kiến. |
| CI/CD và support ticket | Token được dán vào biến build, terminal hoặc ticket để xử lý lỗi. | Nhiều người và hệ thống không cần thiết có thể truy cập. |
| SSRF hoặc proxy tùy ý | Server bị dụ gửi Authorization header tới host attacker kiểm soát. | Token bị chuyển tới bên thứ ba. |
| Thiết bị bị chiếm quyền | Malware đọc bộ nhớ hoặc secure storage sau khi ứng dụng mở khóa. | Token bị sử dụng từ môi trường khác. |

Token có thể bị lộ ngay cả khi mọi kết nối đều dùng HTTPS. TLS bảo vệ dữ liệu trên đường truyền giữa hai điểm kết thúc TLS; nó không bảo vệ token khỏi chính ứng dụng, proxy, thiết bị hoặc log sau khi dữ liệu đã được giải mã.

## 5. Không gửi bearer token trong URL

RFC 6750 khuyến nghị sử dụng Authorization header. Đưa access token vào URI query parameter có nguy cơ rò rỉ qua nhiều hệ thống và không nên được dùng khi header có thể sử dụng.

Không nên:

```http
GET /api/profile?access_token=<access-token> HTTP/1.1
Host: api.example.com
```

Nên:

```http
GET /api/profile HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
```

Nếu một nền tảng legacy buộc phải dùng cơ chế khác, cần đánh giá riêng theo RFC/profile liên quan, giới hạn phạm vi và ngăn token xuất hiện trong log, lịch sử và referrer. Không tự tạo query parameter token cho API mới.

## 6. TLS là bắt buộc nhưng chưa đủ

Bearer token phải được bảo vệ trên đường truyền bằng TLS. Nếu token đi qua HTTP không mã hóa, người có khả năng nghe lén mạng có thể lấy token và phát lại. Client phải xác minh chứng thư máy chủ; không bỏ qua lỗi TLS trong môi trường production.

Tuy nhiên, TLS không giải quyết các trường hợp:

- Client ghi Authorization header vào log trước khi mã hóa.
- Proxy giải mã TLS rồi ghi request header vào access log.
- Token được lưu dạng rõ trong file hoặc browser storage.
- Malware đọc bộ nhớ ứng dụng sau khi token được giải mã.
- Server bị SSRF và tự gửi token tới host ngoài dự kiến.
- Người có quyền vận hành đọc secret hoặc debug dump.

Vì vậy, bảo vệ bearer token cần defense in depth: TLS, giảm nơi token xuất hiện, giới hạn quyền truy cập, thời hạn ngắn, scope/audience hẹp và khả năng thu hồi.

## 7. Phân biệt access token, ID Token và refresh token

Không phải mọi token trong OAuth/OIDC đều có cùng mục đích:

| Loại | Mục đích | Có dùng làm bearer credential gọi API không? |
| --- | --- | --- |
| Access token | Cấp quyền truy cập resource server. | Có, nếu token type/profile và resource server cho phép. |
| ID Token | Truyền thông tin xác thực người dùng tới OIDC client. | Không; không dùng thay access token để gọi API. |
| Refresh token | Xin access token mới từ token endpoint. | Không gửi tới resource server; chỉ dùng tại AS/token endpoint theo policy. |

Refresh token thường có giá trị cao hơn vì có thể giúp tạo access token mới. Nó cần được bảo vệ tại client, ràng buộc với client/grant và áp dụng rotation/revocation theo chính sách AS. Không gửi refresh token tới API nghiệp vụ.

## 8. Giới hạn thiệt hại nếu bearer token bị đánh cắp

Vì không thể bảo đảm mọi endpoint và thiết bị đều không có lỗ hổng, thiết kế token cần giả định token có thể bị lộ. Các biện pháp sau làm giảm thời gian và phạm vi lạm dụng:

### Access token có thời hạn ngắn

Đặt TTL phù hợp với độ nhạy cảm và khả năng làm mới. TTL ngắn giảm cửa sổ sử dụng token bị đánh cắp, nhưng làm tăng tần suất refresh và phụ thuộc AS. Không chọn TTL chỉ dựa trên tiện lợi của client; cần xét mục tiêu thu hồi và khả năng sẵn sàng.

### Scope tối thiểu

Chỉ cấp quyền cần thiết cho tác vụ. Token có `orders.read` không nên có thêm `payments.refund` nếu client không cần quyền đó. Scope hạn chế mức hành động attacker có thể thực hiện bằng token bị lộ.

### Audience hẹp

Chỉ cấp token cho resource server dự định. Orders API phải từ chối token có audience chỉ dành cho Inventory API. Không dùng một bearer token đa audience rộng chỉ để giảm số lần lấy token.

### Giới hạn subject, tenant và object

Resource server cần kiểm tra quyền trên object và tenant ở từng request. Scope `documents.read` không có nghĩa người dùng được đọc mọi tài liệu trong mọi tenant.

### Thu hồi và phát hiện bất thường

Có quy trình revocation, introspection hoặc denylist/session version nếu yêu cầu cần vô hiệu hóa sớm. Giám sát các mẫu truy cập bất thường và khả năng token được sử dụng từ nhiều vị trí không hợp lý. Không ghi token thô vào log để giám sát.

## 9. Lưu trữ token ở client

Client cần giữ token trong thời gian ngắn nhất có thể và giới hạn nơi tiến trình khác có thể đọc.

- Native app/desktop: ưu tiên OS credential vault cho refresh token; access token giữ trong bộ nhớ khi có thể.
- Mobile: dùng kho bảo mật của hệ điều hành; không hard-code secret hoặc token trong binary.
- Web app có backend: ưu tiên mô hình BFF/session cookie được bảo vệ, giữ access/refresh token phía server khi kiến trúc cho phép.
- SPA: hạn chế thời gian token tồn tại trong JavaScript runtime; giảm nguy cơ XSS, không ghi token vào log hoặc URL; cân nhắc BFF nếu threat model yêu cầu.
- CLI: không đưa token vào command-line arguments, shell history hoặc output; dùng secure storage hoặc workload identity cho automation.

Không tự mã hóa token bằng một khóa hard-code trong cùng ứng dụng rồi coi đó là bảo vệ đầy đủ. Nếu ứng dụng có thể lấy cả ciphertext lẫn khóa, attacker cũng có thể giải mã. Dùng API bảo vệ credential của hệ điều hành hoặc KMS/HSM phù hợp.

## 10. Token forwarding và confused deputy

Một dịch vụ nhận token dành cho chính nó rồi chuyển nguyên token sang dịch vụ downstream có thể làm lộ quyền. Nếu downstream không kiểm tra audience, token có thể bị dùng ngoài phạm vi dự định. Nếu dịch vụ trung gian sử dụng token của người dùng để gọi một API khác mà không có delegation policy, nó có thể trở thành confused deputy.

Ví dụ:

```text
Client -- token aud=Orders API --> Orders API
Orders API -- chuyển nguyên token --> Inventory API
```

Inventory API cần kiểm tra audience và từ chối token không dành cho mình. Nếu Orders API cần gọi Inventory thay mặt người dùng, hãy dùng token exchange/delegation được AS hỗ trợ để lấy token mới có audience Inventory và scope tối thiểu. Nếu gọi bằng quyền workload của Orders API, dùng service identity riêng.

Không gắn một Authorization header chung vào mọi outbound HTTP request. HTTP client cần xác định đích tin cậy, tránh chuyển token qua redirect sang origin khác và không gửi token tới URL do người dùng cung cấp.

## 11. Bearer token và sender-constrained token

Bearer token dựa trên việc nắm giữ token. Sender-constrained token thêm một ràng buộc mật mã: bên gọi phải chứng minh đang sở hữu khóa hoặc chứng thư gắn với token.

| Thuộc tính | Bearer token | Sender-constrained token |
| --- | --- | --- |
| Điều kiện sử dụng | Nắm giữ token là đủ. | Nắm giữ token và chứng minh quyền sở hữu khóa/chứng thư đã ràng buộc. |
| Token bị sao chép | Attacker có thể dùng token nếu còn hiệu lực và được API chấp nhận. | Token đơn lẻ thường không đủ nếu attacker không có private key tương ứng. |
| Độ phức tạp | Đơn giản, tương thích rộng. | Cần quản lý khóa, proof hoặc mTLS và hỗ trợ từ AS/resource server. |
| Ví dụ | `Authorization: Bearer ...` | mTLS-bound access token, DPoP-bound access token. |

Hai cơ chế sender-constrained thường gặp:

- **Mutual TLS (mTLS):** access token được ràng buộc với chứng thư client; resource server kiểm tra client chứng minh quyền sở hữu private key tương ứng.
- **DPoP (Demonstrating Proof of Possession):** client ký một proof JWT cho request bằng khóa riêng; resource server kiểm tra proof, request binding và token binding.

Sender constraint làm giảm giá trị của token bị đánh cắp riêng lẻ, nhưng không bảo vệ nếu attacker chiếm được cả private key, điều khiển tiến trình hợp lệ hoặc yêu cầu ứng dụng ký proof thay họ. Vẫn cần bảo vệ endpoint, khóa và session.

## 12. Ví dụ: bearer token bị lộ qua log

Một ứng dụng mobile gọi Orders API. Một proxy trung gian được cấu hình log toàn bộ request header để debug. Trong log có dòng:

```text
Authorization: Bearer eyJ...<redacted>...Qss
```

Nhân viên hoặc hệ thống có quyền đọc log sao chép token và gửi request đến Orders API. Nếu token còn hiệu lực, audience đúng và scope đủ, API có thể chấp nhận request dù thiết bị gốc không còn tham gia.

Phản ứng phù hợp:

1. Xác định token/grant bị ảnh hưởng bằng request ID, client, subject và thời điểm; không phát tán token đầy đủ trong ticket.
2. Xóa hoặc hạn chế quyền truy cập log bị lộ và xử lý các bản sao theo chính sách lưu trữ.
3. Thu hồi refresh token/grant nếu có thể; đánh giá access token đã phát hành có cần introspection/denylist hoặc chờ hết TTL.
4. Xác định vì sao proxy ghi Authorization header và cấu hình redaction ở mọi tầng.
5. Kiểm tra API audit log để tìm request bất thường trong thời gian token có thể bị lạm dụng.
6. Cấp token mới sau khi luồng đăng nhập/refresh an toàn; không tiếp tục dùng credential đã nghi ngờ bị lộ.

Ví dụ này cho thấy TLS không thể ngăn token bị lộ sau khi proxy đã giải mã request. Cần kiểm soát log và giới hạn số hệ thống có thể nhìn thấy credential.

## 13. Ví dụ: token bị đánh cắp từ URL

Một client cũ gửi:

```text
https://api.example.com/orders?access_token=<token>
```

URL có thể được ghi vào browser history, reverse proxy log hoặc telemetry. Một trang khác được tải sau đó cũng có thể nhận referrer chứa URL nếu chính sách trình duyệt và Referrer-Policy cho phép. Người có quyền đọc các hệ thống này có thể lấy token.

Khắc phục:

- Chuyển token sang Authorization header qua TLS.
- Cấu hình proxy và telemetry loại bỏ token/header nhạy cảm.
- Đặt Referrer-Policy phù hợp cho trang web.
- Thu hồi token đã bị lộ và kiểm tra access log.
- Không cho phép API mới dùng query parameter để truyền bearer token.

## 14. Những hiểu lầm thường gặp

| Hiểu lầm | Thực tế |
| --- | --- |
| JWT đã ký thì không thể bị đánh cắp. | Chữ ký bảo vệ tính toàn vẹn, không ngăn người khác sao chép token. |
| HTTPS nghĩa là token không thể bị lộ. | Token vẫn có thể xuất hiện trong log, memory, storage hoặc sau TLS termination. |
| Token khó đoán thì không cần bảo vệ. | Token entropy cao làm khó đoán nhưng không giúp nếu token bị sao chép. |
| Token có scope `read` thì có thể đọc mọi object. | API vẫn phải kiểm tra object-level authorization và tenant boundary. |
| Logout local làm access token hết hiệu lực. | Token có thể còn hiệu lực tới `exp` hoặc đến khi AS/resource server nhận biết thu hồi. |
| Dùng refresh token để gọi API là được. | Refresh token chỉ dùng tại AS/token endpoint theo policy, không gửi tới resource server. |
| Sender-constrained token không thể bị lạm dụng. | Nếu attacker chiếm được khóa hoặc điều khiển client hợp lệ, họ vẫn có thể tạo proof. |

## 15. Checklist bảo vệ bearer token

- [ ] Chỉ gửi bearer access token trong Authorization header qua TLS.
- [ ] Không đưa token vào URL, query string, fragment, shell argument hoặc log.
- [ ] Redact Authorization header và token body tại proxy, gateway, tracing, crash report và analytics.
- [ ] Giới hạn quyền đọc log, debug dump và secret store.
- [ ] Dùng access token TTL phù hợp, scope tối thiểu và audience hẹp.
- [ ] Resource server kiểm tra issuer, audience, thời hạn, scope và object-level authorization.
- [ ] Bảo vệ refresh token riêng biệt; không gửi refresh token tới API nghiệp vụ.
- [ ] Lưu token trong bộ nhớ hoặc OS secure storage phù hợp với nền tảng.
- [ ] Không chuyển tiếp bearer token tới downstream service ngoài audience.
- [ ] Có quy trình revocation/introspection/denylist khi cần vô hiệu hóa sớm.
- [ ] Có audit và phát hiện bất thường mà không ghi token thô.
- [ ] Cân nhắc mTLS hoặc DPoP khi rủi ro token theft/replay cao và hạ tầng hỗ trợ.
- [ ] Có quy trình xử lý token lộ: xác định phạm vi, thu hồi, kiểm tra log, sửa điểm rò rỉ và cấp lại credential.

Bearer token dễ triển khai vì bên nắm giữ token có thể sử dụng trực tiếp trong phạm vi token được cấp. Chính sự đơn giản này làm token trở thành mục tiêu có giá trị khi bị sao chép. Hệ thống cần giảm nơi token xuất hiện, bảo vệ khi truyền và lưu, giới hạn audience/scope/thời hạn, đồng thời bổ sung sender constraint khi cần ràng buộc việc sử dụng với khóa hoặc chứng thư của client.
