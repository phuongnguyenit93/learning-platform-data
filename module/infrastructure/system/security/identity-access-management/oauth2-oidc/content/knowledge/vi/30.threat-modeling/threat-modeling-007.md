# Audience confusion và token substitution

Trong OAuth 2.0 và OpenID Connect (OIDC), một token có chữ ký hợp lệ chưa chắc được phép dùng cho mọi ứng dụng hoặc API trong cùng hệ thống. Token được phát hành cho một bên nhận, một mục đích và một phạm vi quyền cụ thể. Nếu Resource Server (RS) chỉ kiểm tra chữ ký và thời hạn mà bỏ qua audience, issuer hoặc loại token, kẻ tấn công có thể lấy một token hợp lệ ở ngữ cảnh này rồi dùng nó trong ngữ cảnh khác. Đây là nhóm rủi ro thường được gọi là audience confusion và token substitution.

Ví dụ, ID token được cấp cho ứng dụng web để xác nhận người dùng đăng nhập. Nếu Orders API chấp nhận ID token đó như access token chỉ vì nó có chữ ký từ cùng OpenID Provider, API đã nhầm loại token và bên nhận. Tương tự, access token dành cho Profile API không được tự động chấp nhận tại Billing API. Mỗi bên nhận phải xác minh token theo đúng giao thức, loại token, issuer, audience và policy của chính mình.

## 1. Phân biệt audience confusion và token substitution

Hai khái niệm liên quan nhưng mô tả hai góc nhìn:

- **Audience confusion:** hệ thống không xác định đúng token được phát hành cho bên nhận nào, hoặc chấp nhận token có audience không phù hợp.
- **Token substitution:** một token hợp lệ ở ngữ cảnh A bị thay thế vào ngữ cảnh B, nơi token đó không được phát hành để sử dụng.

Token substitution thường thành công khi có audience confusion hoặc khi server không phân biệt các loại token. Chữ ký số chỉ cho biết token được ký bởi một issuer có khóa tương ứng; nó không chứng minh token thuộc đúng API, client, tenant hay mục đích đang xử lý request.

| Thuộc tính | Câu hỏi cần trả lời |
|---|---|
| Issuer (iss) | Token được phát hành bởi hệ thống danh tính nào? |
| Audience (aud) | Token được phát hành cho bên nhận nào? |
| Subject (sub) | Token đại diện cho người dùng hoặc chủ thể nào? |
| Client ID | Ứng dụng nào đã yêu cầu hoặc nhận token? |
| Token type/profile | Đây là access token, ID token hay một loại JWT khác? |
| Scope/authorization details | Token cho phép những thao tác nào? |
| Tenant/resource context | Token áp dụng trong tổ chức hoặc tài nguyên nào? |

Không trường nào thay thế được các trường còn lại. Đặc biệt, client_id không phải audience; sub không phải client; chữ ký hợp lệ không thay thế kiểm tra quyền.

## 2. Threat model: tài sản, actor và ranh giới tin cậy

Một threat model tốt bắt đầu bằng việc xác định tài sản cần bảo vệ và các thành phần có quyền đưa ra quyết định. Trong OAuth/OIDC, các tài sản thường gồm:

- Access token, ID token, refresh token và authorization code.
- Khóa ký của Authorization Server (AS)/OpenID Provider (OP).
- Phiên đăng nhập của RP và phiên API của RS.
- Dữ liệu người dùng, tenant, hồ sơ, đơn hàng và giao dịch.
- Quan hệ delegation giữa người dùng, client và workload.
- Quyền gọi API, scope và policy theo resource.

Các actor có thể gồm người dùng hợp lệ, ứng dụng native/web, client confidential, API Gateway, microservice, OP/AS, RS và kẻ tấn công đã lấy được một token hợp lệ. Kẻ tấn công có thể kiểm soát client không đáng tin, gửi request trực tiếp đến API, lấy token từ log hoặc trình duyệt, hoặc khai thác một dịch vụ nội bộ xác minh token không đầy đủ.

Ranh giới tin cậy cần được đánh dấu rõ:

1. Browser hoặc ứng dụng client gửi credential đến hệ thống.
2. OP/AS xác thực người dùng và phát hành token.
3. Gateway nhận token và có thể chuyển request đến dịch vụ khác.
4. Mỗi RS quyết định có chấp nhận token và cho phép thao tác hay không.
5. Các dịch vụ downstream có thể nhận token mới hoặc identity context từ dịch vụ trước.

Một API không được mặc nhiên tin mọi request đi qua mạng nội bộ hoặc gateway. Nếu gateway có thể bị cấu hình sai hoặc bị xâm nhập, mỗi RS vẫn cần xác minh token và quyền của chính mình.

## 3. Các tình huống token substitution phổ biến

### 3.1 Dùng ID token thay cho access token

OIDC ID token được phát hành cho OIDC client để client xác minh kết quả xác thực. Audience của ID token thường là client_id. Access token được phát hành để gọi protected resource; audience của nó phải xác định RS hoặc resource tương ứng.

Nếu một API nhận ID token làm bearer credential, API có thể chấp nhận một token có chữ ký hợp lệ nhưng được phát hành cho ứng dụng web/mobile, không phải cho API. Điều này làm sai ranh giới giữa xác thực người dùng và ủy quyền truy cập API.

Ví dụ:

~~~text
ID token:
  iss = https://login.example.net
  aud = customer-portal
  sub = user-42

Orders API mong đợi:
  aud = orders-api
  token type = access token
~~~

Orders API phải từ chối ID token vì audience không dành cho API và token type không đúng. Không được chỉ decode payload rồi lấy sub để coi request đã được xác thực.

### 3.2 Dùng access token của API A tại API B

Một access token dành cho Profile API có thể được ký bởi cùng AS và chưa hết hạn. Nếu Billing API chỉ kiểm tra chữ ký, exp và scope dạng chuỗi mà không kiểm tra aud, token của Profile API có thể bị dùng tại Billing API.

~~~text
Token:
  iss = https://login.example.net
  aud = profile-api
  scope = profile.read

Request:
  GET https://billing.example.net/invoices

Kết quả đúng:
  Billing API từ chối vì audience không khớp.
~~~

Việc hai API cùng tin một issuer không có nghĩa token của API này dùng được tại API kia. Mỗi RS phải xác định audience dự kiến của mình.

### 3.3 Dùng token từ issuer hoặc tenant khác

Một hệ thống đa tenant có thể dùng chung hạ tầng ký hoặc cùng một nền tảng identity. Nếu API không kiểm tra issuer chính xác hoặc không ràng buộc tenant, token của tenant A có thể bị dùng để truy cập dữ liệu tenant B.

Không suy ra issuer từ email, domain do client gửi hoặc claim chưa được xác minh. Hãy dùng issuer đã cấu hình và tin cậy; nếu tenant được biểu diễn bằng claim riêng, kiểm tra claim đó theo policy sau khi chữ ký và issuer đã được xác minh.

### 3.4 Dùng token từ flow hoặc loại JWT khác

Một hệ thống có thể dùng JWT cho ID token, access token, logout token, DPoP proof, client assertion hoặc token nội bộ. Nếu tất cả thành phần dùng cùng khóa và xác minh theo cùng quy tắc lỏng lẻo, một JWT được tạo cho mục đích này có thể bị đưa vào endpoint dành cho mục đích khác.

Đây là cross-JWT confusion. Hãy dùng token typing rõ ràng, profile xác minh riêng và các quy tắc validation không thể thay thế lẫn nhau.

## 4. Audience có ý nghĩa gì trong JWT và OAuth?

Claim aud xác định một hoặc nhiều bên nhận mà token được phát hành cho. Với access token dành cho API, RS phải kiểm tra audience có bao gồm định danh resource server của nó theo profile và policy đã cấu hình hay không.

Ví dụ:

| Token | Audience dự kiến | Bên nhận |
|---|---|---|
| Access token cho gateway | gateway-api | API Gateway |
| Access token cho profile | profile-api | Profile API |
| Access token cho orders | orders-api | Orders API |
| ID token cho ứng dụng | customer-portal | OIDC client customer-portal |

Audience phải được so khớp theo định danh chính xác đã cấu hình. Không dùng so khớp chuỗi con, wildcard rộng hoặc kiểm tra kiểu “aud có chứa chữ api”. Nếu JWT biểu diễn aud bằng mảng, RS cần áp dụng chính sách rõ ràng cho tập audience được phép; không chấp nhận một audience lạ chỉ vì mảng cũng chứa giá trị của mình.

Thiết kế an toàn thường phát hành access token cho một resource cụ thể. Nếu một token có nhiều audience, mỗi bên nhận phải có lý do và policy rõ ràng để chấp nhận token đó. Nhiều audience làm tăng phạm vi tác động nếu token bị lộ.

### Audience không phải client_id

client_id nhận diện ứng dụng đã yêu cầu token. aud xác định bên nhận token. Một client có thể yêu cầu access token cho nhiều API khác nhau; cùng client_id nhưng token cho các API phải có audience khác nhau.

Ví dụ:

~~~text
client_id = mobile-banking

Token A:
  client_id = mobile-banking
  aud = accounts-api

Token B:
  client_id = mobile-banking
  aud = payments-api
~~~

Payments API không được chấp nhận Token A chỉ vì client_id là mobile-banking. Nó phải kiểm tra audience payments-api cùng scope và policy thanh toán.

## 5. Phân biệt ID token và access token

ID token và access token có thể đều là JWT, cùng do một OP/AS ký và cùng chứa subject. Tuy nhiên, mục đích và bên nhận khác nhau.

| Tiêu chí | ID token | Access token |
|---|---|---|
| Giao thức/mục đích | OIDC: thông tin xác thực về lần đăng nhập. | OAuth 2.0: credential truy cập protected resource. |
| Bên tiêu thụ chính | OIDC client/Relying Party. | Resource Server. |
| Audience | OIDC client_id. | Resource server hoặc audience được resource chấp nhận. |
| Claim thường gặp | iss, sub, aud, exp, iat, nonce khi có, azp khi áp dụng. | iss, sub tùy ngữ cảnh, aud, exp, scope hoặc authorization claims, client_id tùy profile. |
| Dùng gọi API? | Không. | Có, nếu token hợp lệ cho API đó. |
| Xác minh | Theo OIDC Core tại client. | Theo access-token profile và policy của RS. |

Một ID token hợp lệ chỉ xác nhận các điều kiện OIDC của client đã đạt. Nó không tự cấp quyền đọc hồ sơ, thanh toán hoặc truy cập dữ liệu API. Ngược lại, access token có thể không chứa đầy đủ thông tin đăng nhập người dùng; RS chỉ dùng claim và quyền theo profile access token.

### Xác minh ID token tại OIDC client

OIDC client cần xác minh ID token theo OIDC Core, bao gồm:

- Chữ ký và thuật toán theo cấu hình OP tin cậy.
- iss khớp issuer đã cấu hình.
- aud chứa client_id của RP.
- exp còn hiệu lực và các điều kiện thời gian liên quan.
- nonce khớp giá trị client đã gửi trong authorization request nếu nonce được dùng.
- azp được kiểm tra khi áp dụng, đặc biệt khi ID token có nhiều audience.
- Các claim như auth_time được kiểm tra nếu client đã yêu cầu max_age hoặc có policy tương ứng.

ID token được xác minh ở client theo OIDC không trở thành access token cho API. RS cần quy trình xác minh access token riêng.

### Xác minh access token tại Resource Server

RS cần xác minh token theo profile mà AS phát hành và RS hỗ trợ. Với JWT access token theo RFC 9068, profile quy định cách nhận diện và xác minh JWT access token, gồm các yêu cầu về issuer, audience, thời gian, chữ ký và claim liên quan. Một số hệ thống dùng opaque access token; khi đó RS có thể dùng introspection theo RFC 7662.

Không giả định mọi access token đều là JWT. Không tự suy ra loại token chỉ từ việc chuỗi có ba phần phân cách bằng dấu chấm.

## 6. Token type và cross-JWT confusion

JWT là định dạng chứa claim và chữ ký, không tự nói rõ mọi ngữ nghĩa nghiệp vụ. Nếu cùng một thư viện xác minh JWT được dùng cho nhiều loại token nhưng mỗi endpoint không có profile riêng, token đúng chữ ký nhưng sai mục đích có thể được chấp nhận.

Ví dụ các loại JWT:

- OIDC ID token.
- OAuth JWT access token.
- OIDC Logout Token.
- DPoP proof.
- JWT client assertion.
- Token trao đổi hoặc token nội bộ theo profile riêng.

Các biện pháp giảm nhầm lẫn:

1. Dùng typ rõ ràng theo profile khi chuẩn quy định, ví dụ access token theo RFC 9068 dùng media type typ phù hợp như at+jwt.
2. Mỗi endpoint chỉ chấp nhận loại token được thiết kế cho endpoint đó.
3. Áp dụng validation rules riêng cho ID token, access token, logout token và DPoP proof.
4. Dùng audience khác nhau giữa các loại token và bên nhận.
5. Khi phù hợp, tách issuer, khóa ký hoặc key set cho các loại token có mức tin cậy khác nhau.
6. Không cho phép thuật toán ký hoặc key type ngoài allowlist.

RFC 8725 về JWT Best Current Practices khuyến nghị dùng explicit typing và các validation rule đủ phân biệt để ngăn một JWT bị sử dụng trong ngữ cảnh khác. Chỉ kiểm tra chữ ký chung cho mọi loại JWT là chưa đủ.

## 7. Issuer và khóa ký: xác minh đúng nguồn

RS không nên tin issuer chỉ vì claim iss xuất hiện trong JWT. Trước khi tin claim, RS phải xác minh chữ ký bằng khóa lấy từ cấu hình issuer đáng tin cậy.

Quy trình an toàn:

1. Cấu hình trước issuer được phép cho API.
2. Liên kết issuer với metadata/JWKS endpoint đã được tin cậy qua cấu hình hoặc discovery an toàn.
3. Khi nhận JWT, chỉ dùng thông tin chưa xác minh để chọn trong tập issuer/khóa đã cấu hình; không gọi URL tùy ý do token cung cấp.
4. Chọn khóa phù hợp theo kid và key metadata; xác minh chữ ký bằng thuật toán được allowlist.
5. Sau khi chữ ký hợp lệ, so sánh iss chính xác với issuer dự kiến.
6. Kiểm tra audience và token profile.

Không dùng jku hoặc x5u tùy ý từ JWT header để tải khóa từ Internet. Không chấp nhận mọi issuer của một nền tảng chỉ vì chúng dùng chung định dạng khóa. Nếu API phục vụ nhiều issuer, mỗi issuer cần policy, audience và tenant mapping rõ ràng.

## 8. Kiểm tra audience tại từng Resource Server

Mỗi RS phải biết định danh audience của chính nó. Việc gateway đã xác minh token không làm các downstream API được miễn kiểm tra, trừ khi kiến trúc có một cơ chế delegation nội bộ được xác thực và có threat model rõ ràng.

Quy trình kiểm tra:

1. Xác định loại credential endpoint chấp nhận.
2. Xác minh access token bằng issuer và khóa tin cậy.
3. Kiểm tra iss đúng issuer được cấu hình.
4. Kiểm tra aud chứa định danh RS theo policy.
5. Kiểm tra exp, nbf và thời gian.
6. Kiểm tra token type/profile.
7. Kiểm tra scope hoặc authorization claims cho endpoint.
8. Kiểm tra tenant, subject, actor và quyền trên resource cụ thể.
9. Kiểm tra sender constraint như cnf nếu token yêu cầu DPoP hoặc mTLS.

Nếu API không thể xác định token thuộc audience của nó, phải từ chối. Không dùng việc request đến từ mạng nội bộ, IP gateway hoặc header X-User tự khai báo làm bằng chứng thay thế.

## 9. Resource Indicators và Token Exchange giúp giới hạn audience

OAuth 2.0 Resource Indicators theo RFC 8707 cho phép client chỉ rõ protected resource mà nó muốn truy cập. AS có thể dùng resource URI để xác định audience hoặc policy cho token. Giá trị resource phải thuộc tập resource mà AS tin cậy; không phản chiếu tùy ý URI do client gửi vào token.

Token Exchange theo RFC 8693 cho phép một service đổi token hiện có lấy token mới cho resource/audience khác theo policy của AS. Đây là cách phù hợp hơn việc chuyển nguyên token có audience của gateway đến mọi microservice.

Ví dụ:

~~~text
User token:
  aud = gateway-api
  scope = orders.read payments.read

Gateway cần gọi Orders API:
  token exchange request:
    subject_token = user token
    audience = orders-api
    resource = https://api.example.net/orders
    scope = orders.read

Token mới:
  aud = orders-api
  scope = orders.read
~~~

AS phải kiểm tra subject token, client/actor, resource, audience và scope được yêu cầu trước khi phát hành token mới. Token exchange không phải thao tác client tự sửa claim aud.

## 10. Gateway và microservice: tránh confused deputy

API Gateway thường có quyền gọi nhiều dịch vụ. Nếu gateway nhận một token dành cho chính gateway rồi chuyển nguyên token đó đến Orders API, Orders API phải từ chối nếu audience không phù hợp. Nếu Orders API bỏ qua audience vì request đến từ mạng nội bộ, gateway có thể trở thành confused deputy.

Các nguyên tắc:

- Token gửi đến mỗi RS phải có audience dành cho RS đó.
- Gateway không tự tạo hoặc sửa claim identity/scope.
- Nếu cần gọi downstream thay mặt user, dùng token exchange/delegation theo policy.
- Giữ subject và actor riêng để downstream biết người dùng nào được đại diện và service nào thực hiện request.
- Xóa các identity header do client bên ngoài gửi trước khi gateway thiết lập header nội bộ đã xác thực.
- Bảo vệ kênh service-to-service và xác thực workload.
- Downstream service tự kiểm tra token, audience và quyền trên resource.

Không tin X-User, X-Role, X-Tenant hoặc X-Client-ID do caller gửi trực tiếp. Nếu gateway chuyển identity context qua header nội bộ, chỉ chấp nhận header đó từ gateway đã xác thực trên một trust boundary được bảo vệ và phải ngăn caller bên ngoài giả mạo header.

## 11. Tenant confusion và audience trong hệ thống đa tenant

Audience xác định resource nhận token, nhưng không phải lúc nào cũng đủ để giới hạn dữ liệu theo tenant. Một API multi-tenant có thể dùng cùng audience cho nhiều tenant. RS phải xác minh tenant context riêng và ràng buộc nó với subject, client, resource và policy.

Ví dụ:

~~~text
Token:
  iss = https://identity.example.net
  aud = documents-api
  sub = user-42
  tenant_id = tenant-a
~~~

Nếu request yêu cầu dữ liệu của tenant-b, Documents API phải từ chối trừ khi token/authorization policy cho phép subject truy cập tenant đó. Không lấy tenant ID từ query/header rồi tin ngay; phải so khớp với claim đã xác minh và membership hiện tại.

Với issuer theo tenant, cần kiểm tra chính xác issuer. Với issuer chung và tenant claim, cần kiểm tra tenant claim theo schema và policy của hệ thống. Không dùng email domain để tự suy ra tenant khi chưa xác minh.

## 12. Các claim dễ bị hiểu nhầm

| Claim | Ý nghĩa thường gặp | Không nên dùng thay cho |
|---|---|---|
| iss | Issuer đã phát hành token. | Audience hoặc tenant authorization. |
| aud | Bên nhận token. | Client ID hoặc scope. |
| sub | Subject được token đại diện. | Client/actor thực hiện request. |
| client_id | OAuth client liên quan đến token theo profile. | Audience của RS. |
| azp | Authorized party trong ngữ cảnh OIDC, đặc biệt khi có nhiều audience. | Thay thế kiểm tra aud. |
| scope | Quyền được cấp theo mô hình scope của API. | Quyền trên mọi object hoặc tenant. |
| nonce | Ràng buộc request xác thực OIDC với ID token. | DPoP nonce hoặc token audience. |
| jti | Định danh token/proof theo profile. | Bằng chứng token còn active nếu không có state check. |

Claim có thể khác nhau giữa các profile và issuer. RS phải tuân theo profile đã thống nhất, không tự gán ngữ nghĩa chỉ từ tên claim.

## 13. Ví dụ validation policy tách biệt

Một hệ thống có OIDC client và hai API nên có policy khác nhau:

| Thành phần | Loại token chấp nhận | Issuer | Audience | Kiểm tra bổ sung |
|---|---|---|---|---|
| Customer Portal | ID token | OP đã cấu hình | customer-portal | nonce, azp khi áp dụng, exp, sub |
| Orders API | Access token | AS đã cấu hình | orders-api | orders.read/update, tenant, quyền đơn hàng |
| Billing API | Access token | AS đã cấu hình | billing-api | billing.read/pay, tenant, policy thanh toán |

Không dùng một hàm “verify JWT” duy nhất với vài tham số mặc định cho mọi endpoint rồi bỏ qua token type. Có thể dùng chung thư viện mật mã, nhưng policy xác minh phải được tách theo loại token và bên nhận.

## 14. Kịch bản tấn công minh họa

### Kịch bản A: ID token được gửi đến API

1. Alice đăng nhập Customer Portal.
2. Portal nhận ID token có aud là customer-portal.
3. Alice hoặc attacker gửi ID token đến Orders API.
4. Orders API chỉ xác minh chữ ký và exp.
5. API chấp nhận token như access token.

**Nguyên nhân:** API không kiểm tra audience và token type.  
**Phòng tránh:** Orders API chỉ chấp nhận access token dành cho orders-api và xác minh theo access-token profile.

### Kịch bản B: Access token của API khác

1. Client có access token dành cho profile-api.
2. Client gửi token đến billing-api.
3. Billing API tin issuer và chữ ký chung.
4. Billing API không kiểm tra aud.
5. Token của Profile API được dùng để gọi Billing API.

**Nguyên nhân:** Các RS dùng chung trust key nhưng thiếu audience isolation.  
**Phòng tránh:** Mỗi RS kiểm tra audience riêng; AS phát hành token theo resource và scope tối thiểu.

### Kịch bản C: Gateway chuyển tiếp token rộng quyền

1. Gateway nhận token dành cho gateway-api.
2. Gateway chuyển token nguyên trạng tới nhiều microservice.
3. Microservice chấp nhận token vì cùng issuer.
4. Token bị lộ ở một service có thể bị dùng tại các service khác.

**Nguyên nhân:** Gateway và downstream không có ranh giới audience rõ ràng.  
**Phòng tránh:** Token exchange để cấp token mới cho từng resource; downstream tự xác minh.

### Kịch bản D: Tenant bị nhầm

1. User của tenant-a nhận token hợp lệ.
2. Request thay tenant ID trong path hoặc header thành tenant-b.
3. API xác minh chữ ký nhưng không so khớp tenant và membership.
4. User đọc được dữ liệu tenant-b.

**Nguyên nhân:** Audience đúng nhưng authorization theo tenant thiếu.  
**Phòng tránh:** Kiểm tra tenant, subject, membership và quyền trên resource sau khi xác minh token.

## 15. Quy trình xác minh access token tham khảo

Với JWT access token, RS có thể áp dụng thứ tự kiểm tra sau:

1. Endpoint xác định rõ chỉ nhận access token theo profile đã cấu hình.
2. Lấy issuer từ cấu hình tin cậy; không tải JWKS từ URL tùy ý trong token.
3. Chọn khóa theo kid trong JWKS tin cậy và thuật toán nằm trong allowlist.
4. Xác minh chữ ký trước khi tin claim.
5. So sánh iss chính xác với issuer dự kiến.
6. Kiểm tra aud theo định danh resource server; từ chối audience sai hoặc không được policy cho phép.
7. Kiểm tra typ/token profile, ví dụ at+jwt nếu triển khai theo RFC 9068.
8. Kiểm tra exp, nbf và các điều kiện thời gian với clock skew giới hạn.
9. Kiểm tra scope/authorization claims cho endpoint.
10. Kiểm tra subject, client_id, actor và tenant theo policy.
11. Kiểm tra cnf hoặc sender constraint nếu token được ràng buộc với DPoP/mTLS.
12. Kiểm tra trạng thái token qua introspection hoặc cơ chế khác nếu kiến trúc yêu cầu thu hồi tức thời.
13. Kiểm tra quyền trên object cụ thể trước khi trả dữ liệu hoặc thực hiện thay đổi.

Opaque token cần được xác minh qua introspection hoặc cơ chế tin cậy tương ứng. Không cố decode opaque token để suy ra claim. Dù JWT hay opaque, quyết định cuối cùng vẫn phải dựa trên issuer, resource, quyền và policy.

## 16. Những điều không được làm

- Không chấp nhận ID token như access token.
- Không chấp nhận access token chỉ vì chữ ký hợp lệ.
- Không bỏ qua audience hoặc dùng wildcard audience rộng.
- Không dùng client_id thay cho aud.
- Không chấp nhận token từ issuer không được cấu hình.
- Không tải khóa ký từ URL tùy ý trong JWT header.
- Không dùng một profile xác minh chung cho ID token, access token, logout token và DPoP proof.
- Không coi scope là quyền truy cập mọi object hoặc mọi tenant.
- Không chuyển token có audience của gateway đến mọi downstream API.
- Không tin identity header do caller bên ngoài gửi.
- Không để gateway tự sửa subject, actor, audience hoặc scope.
- Không cho phép token exchange đến resource/audience ngoài allowlist.

## 17. Kiểm thử âm và tình huống cần bao phủ

Kiểm thử phải chứng minh token đúng ngữ cảnh được chấp nhận và token hợp lệ nhưng sai ngữ cảnh bị từ chối.

| Trường hợp | Kết quả mong đợi |
|---|---|
| Access token đúng issuer, audience, scope và thời hạn | Chấp nhận nếu quyền trên resource cũng hợp lệ. |
| ID token gửi đến API | Từ chối. |
| Access token của API A gửi đến API B | Từ chối do audience không phù hợp. |
| Token từ issuer khác | Từ chối. |
| Token hết hạn hoặc chưa có hiệu lực | Từ chối. |
| Token có chữ ký sai hoặc thuật toán ngoài allowlist | Từ chối. |
| Token đúng audience nhưng thiếu scope | Từ chối thao tác tương ứng. |
| Token đúng audience/scope nhưng sai tenant | Từ chối. |
| Token có nhiều audience ngoài policy | Từ chối hoặc xử lý theo policy multi-audience đã định nghĩa; không chấp nhận mặc định. |
| JWT đúng chữ ký nhưng sai typ/profile | Từ chối. |
| Opaque token không active qua introspection | Từ chối. |
| Token DPoP-bound nhưng proof thiếu hoặc sai key binding | Từ chối, không fallback Bearer. |
| Gateway gửi token dành cho gateway đến downstream API | Downstream từ chối. |
| Token exchange yêu cầu resource ngoài allowlist | AS từ chối. |
| Caller gửi X-User/X-Tenant giả | Gateway/RS bỏ qua hoặc loại bỏ header không tin cậy. |

Ngoài unit test, cần kiểm thử integration xuyên gateway và microservice để bảo đảm không có một đường đi nào bỏ qua validation tại RS. Kiểm tra cả cấu hình production như issuer, audience, JWKS cache và proxy header vì sai lệch cấu hình có thể làm policy đúng trên test nhưng sai khi triển khai.

## 18. Checklist thiết kế và vận hành

Trước khi phát hành OAuth/OIDC integration, xác nhận:

- Mỗi loại token có mục đích và validation profile riêng.
- OIDC client chỉ dùng ID token để xác minh đăng nhập.
- Mỗi RS có audience dự kiến được cấu hình rõ.
- AS phát hành access token theo resource phù hợp và scope tối thiểu.
- Issuer được allowlist và so khớp chính xác.
- JWKS chỉ lấy từ nguồn tin cậy gắn với issuer.
- Thuật toán và key type được giới hạn theo policy.
- Audience được kiểm tra chính xác; không dùng wildcard hoặc substring.
- client_id, azp, sub, aud và tenant được hiểu đúng ngữ nghĩa.
- Token type/profile được kiểm tra; cross-JWT confusion bị ngăn.
- Gateway không chuyển token sai audience đến downstream.
- Token exchange có allowlist resource, audience, actor và scope.
- Mọi RS xác minh token và quyền của mình.
- Identity header từ caller bị xóa hoặc ghi đè tại trust boundary.
- Authorization trên tenant và object được kiểm tra riêng.
- Có kiểm thử âm cho ID token, sai audience, sai issuer, sai tenant và sai typ.
- Log/audit không ghi access token, refresh token hoặc ID token đầy đủ.

## 19. Nguyên tắc cần ghi nhớ

1. Chữ ký hợp lệ chỉ xác minh nguồn ký và tính toàn vẹn; nó không chứng minh token dành cho API đang nhận request.
2. Audience xác định bên nhận; client_id xác định OAuth client. Hai claim không thay thế nhau.
3. ID token dành cho OIDC client; access token dành cho Resource Server.
4. Mỗi RS phải kiểm tra issuer, audience, token type/profile, thời gian và quyền.
5. Không dùng một bộ quy tắc JWT chung cho mọi loại token; cần ngăn cross-JWT confusion.
6. Resource Indicators và Token Exchange giúp cấp token đúng resource, audience và scope.
7. Gateway không được trở thành confused deputy bằng cách chuyển token rộng quyền hoặc sửa identity claims.
8. Audience đúng vẫn chưa đủ: API phải kiểm tra tenant, subject, actor và quyền trên resource cụ thể.
9. Opaque token cần introspection hoặc cơ chế trạng thái tương ứng; không giả định mọi access token là JWT.
10. Kiểm thử âm phải chứng minh token hợp lệ nhưng sai ngữ cảnh luôn bị từ chối.

Audience confusion và token substitution xảy ra khi một thành phần chấp nhận token ngoài ngữ cảnh mà issuer đã cấp. Cách phòng vệ là xác định rõ ai phát hành token, token dành cho ai, token thuộc loại nào và nó cho phép hành động gì; sau đó thực thi cùng một policy tại từng ranh giới API. Không có chữ ký hợp lệ nào thay thế được việc kiểm tra đúng audience và đúng mục đích sử dụng.
