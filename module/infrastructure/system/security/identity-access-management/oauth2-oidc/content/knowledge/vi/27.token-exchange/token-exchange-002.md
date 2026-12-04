# Subject token, actor token và requested token type

Trong kiến trúc có nhiều API hoặc dịch vụ, một dịch vụ thường cần gọi dịch vụ khác thay mặt người dùng. Access token mà client ban đầu nhận được có thể dành cho API thứ nhất, trong khi API thứ hai cần một token có audience và quyền riêng. Token Exchange cho phép client gửi token hiện có đến authorization server để yêu cầu một token mới phù hợp với ngữ cảnh tiếp theo.

RFC 8693 định nghĩa giao thức OAuth 2.0 Token Exchange. Ba khái niệm cần phân biệt là `subject_token`, `actor_token` và `requested_token_type`: subject token cho biết token đang đại diện cho chủ thể nào; actor token cho biết bên nào đang hành động thay mặt chủ thể đó; requested token type yêu cầu authorization server phát hành token thuộc loại nào. Các trường này có ý nghĩa khác nhau và phải được authorization server kiểm tra theo chính sách tin cậy.

## 1. Token Exchange dùng trong trường hợp nào?

Giả sử một ứng dụng đặt hàng nhận access token của người dùng để gọi Order API. Khi Order API cần gọi Shipping API, nó không nên chuyển nguyên token dành cho Order API sang Shipping API nếu token đó không có audience phù hợp. Order API có thể dùng Token Exchange để yêu cầu authorization server phát hành token mới dành cho Shipping API, mang theo danh tính người dùng và ngữ cảnh dịch vụ đang gọi.

Luồng tổng quát:

```text
Client          Order API          Authorization Server       Shipping API
  |                 |                         |                       |
  |-- user token -->|                         |                       |
  |                 |-- token exchange ------>|                       |
  |                 |   subject_token         |                       |
  |                 |   actor_token           |                       |
  |                 |   requested_token_type  |                       |
  |                 |<-- token mới -----------|                       |
  |                 |-------------------------------- access token --->|
  |                 |                         |                       |
```

Token mới có thể bị giới hạn vào một resource server, một tập scope nhỏ hơn hoặc một loại token khác. Authorization server quyết định có phát hành hay không dựa trên danh tính client yêu cầu, tính hợp lệ của các token đầu vào, quan hệ ủy quyền và chính sách cho resource đích.

Token Exchange không tự động tạo thêm quyền. Một token mới chỉ được phát hành khi authorization server có đủ căn cứ cho phép client thực hiện hành động đó. Nếu subject token chỉ cho phép đọc đơn hàng, token trao đổi không được tự ý cấp quyền hủy đơn hoặc truy cập dữ liệu thanh toán.

## 2. Subject token: chủ thể mà token đại diện

`subject_token` là token mô tả chủ thể mà yêu cầu trao đổi đang được thực hiện thay mặt. Chủ thể có thể là người dùng, workload hoặc một principal khác tùy hệ thống. Token này thường là access token đã được cấp trước đó, nhưng RFC 8693 cho phép các loại token đầu vào khác khi authorization server hỗ trợ.

`subject_token_type` cho biết kiểu của token được gửi trong `subject_token`. Đây là tham số bắt buộc. Giá trị thường dùng là URI định danh kiểu token, ví dụ:

```text
urn:ietf:params:oauth:token-type:access_token
```

Một số kiểu token được định danh trong hệ sinh thái OAuth gồm:

| Token type URI | Ý nghĩa |
|---|---|
| `urn:ietf:params:oauth:token-type:access_token` | OAuth access token |
| `urn:ietf:params:oauth:token-type:refresh_token` | OAuth refresh token |
| `urn:ietf:params:oauth:token-type:id_token` | OpenID Connect ID Token |
| `urn:ietf:params:oauth:token-type:jwt` | JWT được dùng làm token đầu vào |
| `urn:ietf:params:oauth:token-type:saml1` | SAML 1.1 assertion |
| `urn:ietf:params:oauth:token-type:saml2` | SAML 2.0 assertion |

Authorization server chỉ cần hỗ trợ những kiểu token mà nó có thể xác minh và có chính sách chấp nhận. Việc client khai báo `subject_token_type` không chứng minh token thật sự thuộc kiểu đó hoặc đáng tin. Authorization server phải xác minh token theo đúng issuer, chữ ký hoặc cơ chế tra cứu, thời hạn, audience và các quy tắc của loại token.

Subject token trả lời câu hỏi “ai là chủ thể được đại diện?”. Nó không nhất thiết trả lời “dịch vụ nào đang gửi yêu cầu?”. Hai danh tính này cần được phân biệt khi một dịch vụ trung gian gọi API tiếp theo thay mặt người dùng.

## 3. Actor token: bên đang hành động

`actor_token` xác định actor, tức client, dịch vụ hoặc principal đang hành động thay mặt subject. Trường này là tùy chọn trong yêu cầu Token Exchange. Nếu có `actor_token`, client phải gửi kèm `actor_token_type` để mô tả kiểu token đó.

Ví dụ, một người dùng là subject và Order API là actor khi Order API gọi Shipping API để tạo nhãn giao hàng theo yêu cầu của người dùng. Subject token mang danh tính người dùng; actor token mang danh tính dịch vụ Order API.

| Khái niệm | Câu hỏi | Ví dụ |
|---|---|---|
| Subject | Hành động được thực hiện thay mặt ai? | Người dùng `user-123` |
| Actor | Thành phần nào đang thực hiện hành động? | Dịch vụ `order-api` |
| Client gọi Token Exchange | Ai đang yêu cầu authorization server trao đổi token? | Workload `order-api` đã xác thực với authorization server |

Trong một số kiến trúc, client thực hiện yêu cầu Token Exchange cũng là actor. Tuy nhiên, không nên giả định hai danh tính này luôn đồng nhất. Authorization server cần xác định actor từ thông tin xác thực client và/hoặc actor token theo chính sách, rồi kiểm tra actor có được phép hành động thay mặt subject hay không.

Actor token cũng phải được xác minh. Không tin một tên dịch vụ, `sub`, role hoặc claim do client tự khai báo trong request. Nếu actor token là JWT, xác minh chữ ký, issuer, audience, thời hạn và các claim định danh. Nếu là token opaque, tra cứu qua cơ chế tin cậy mà authorization server hỗ trợ.

### Impersonation và delegation

Hai mô hình thường được nhắc đến khi trao đổi token:

- **Impersonation:** dịch vụ được phép hành động với danh tính của subject trong một phạm vi được kiểm soát. Hệ thống đích có thể nhìn thấy chủ thể được đại diện mà không nhất thiết nhận đầy đủ danh tính actor trong ngữ cảnh quyền.
- **Delegation:** actor thực hiện hành động thay mặt subject và danh tính actor được giữ lại để hệ thống đích có thể phân biệt ai đang hành động cho ai.

Trong mô hình delegation, việc giữ actor identity giúp audit và áp dụng chính sách riêng cho dịch vụ trung gian. RFC 8693 cung cấp cách biểu diễn actor trong token JWT thông qua claim `act`. Một token có thể chứa subject trong `sub` và actor trong `act`, ví dụ:

```json
{
  "iss": "https://identity.example.com/",
  "sub": "user-123",
  "aud": "https://shipping.example.com/",
  "act": {
    "sub": "order-api"
  },
  "scope": "shipment:create"
}
```

Ví dụ này cho thấy người dùng vẫn là subject, còn `order-api` là actor. Khi có nhiều bước delegation, claim `act` có thể lồng nhau để biểu diễn chuỗi actor theo quy tắc RFC 8693. Resource server cần hiểu cấu trúc này và ghi audit theo cả subject lẫn actor.

Claim `may_act` có thể được dùng trong một subject token để biểu thị một actor được phép hành động thay mặt subject theo chính sách. Đây không phải quyền tự cấp: authorization server vẫn phải xác minh thông tin và áp dụng quy tắc ủy quyền. Nếu hệ thống không dùng các claim này, cần có cơ chế chính sách tương đương để kiểm tra quan hệ subject-actor.

## 4. Requested token type: loại token đầu ra mong muốn

`requested_token_type` cho biết client muốn authorization server phát hành token thuộc loại nào. Đây là tham số tùy chọn. Nếu client bỏ qua, giá trị mặc định theo RFC 8693 là:

```text
urn:ietf:params:oauth:token-type:access_token
```

Ví dụ client muốn một OAuth access token cho API đích:

```text
requested_token_type=urn:ietf:params:oauth:token-type:access_token
```

Requested token type mô tả loại token đầu ra, khác với `subject_token_type` và `actor_token_type` mô tả loại token đầu vào. Không được hoán đổi các tham số này:

| Tham số | Áp dụng cho | Vai trò |
|---|---|---|
| `subject_token_type` | `subject_token` | Khai báo kiểu token chủ thể được gửi vào |
| `actor_token_type` | `actor_token` | Khai báo kiểu token actor được gửi vào, bắt buộc khi có actor token |
| `requested_token_type` | Token đầu ra | Yêu cầu loại token authorization server nên phát hành |
| `issued_token_type` | Phản hồi | Cho biết loại token thực tế đã được phát hành |

Authorization server có thể không hỗ trợ loại token được yêu cầu hoặc không cho phép client nhận loại đó. Khi đó, nó có thể trả lỗi phù hợp theo giao thức và chính sách. Client không được tự giả định token đầu ra có loại như mong muốn nếu phản hồi cho biết loại khác.

## 5. Request Token Exchange theo RFC 8693

Token Exchange dùng OAuth token endpoint hoặc endpoint được cấu hình cho giao thức này. Request sử dụng HTTP POST với nội dung `application/x-www-form-urlencoded`. Client phải xác thực theo phương thức mà authorization server yêu cầu.

Các tham số quan trọng:

| Tham số | Bắt buộc? | Ý nghĩa |
|---|---|---|
| `grant_type` | Có | Phải là `urn:ietf:params:oauth:grant-type:token-exchange` |
| `subject_token` | Có | Token đại diện cho subject |
| `subject_token_type` | Có | Kiểu của subject token |
| `actor_token` | Không | Token đại diện cho actor |
| `actor_token_type` | Khi có `actor_token` | Kiểu của actor token |
| `requested_token_type` | Không | Loại token đầu ra mong muốn; mặc định access token |
| `audience` | Không | Định danh resource server hoặc audience đích |
| `resource` | Không | URI định danh tài nguyên đích theo cơ chế resource indicators |
| `scope` | Không | Scope được yêu cầu cho token đầu ra |

Ví dụ request minh họa cho Order API yêu cầu token dành cho Shipping API:

```http
POST /oauth2/token HTTP/1.1
Host: identity.example.com
Authorization: Basic <order-api-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=urn%3Aietf%3Aparams%3Aoauth%3Agrant-type%3Atoken-exchange&
subject_token=USER_ACCESS_TOKEN&
subject_token_type=urn%3Aietf%3Aparams%3Aoauth%3Atoken-type%3Aaccess_token&
actor_token=ORDER_API_ACTOR_TOKEN&
actor_token_type=urn%3Aietf%3Aparams%3Aoauth%3Atoken-type%3Aaccess_token&
requested_token_type=urn%3Aietf%3Aparams%3Aoauth%3Atoken-type%3Aaccess_token&
audience=https%3A%2F%2Fshipping.example.com&
scope=shipment%3Acreate
```

Ví dụ này dùng access token làm cả subject token và actor token để minh họa hai vai trò khác nhau. Trong hệ thống thực tế, actor token có thể là token riêng dành cho workload. Client phải xác thực với authorization server bằng credential riêng; không dùng `subject_token` làm bằng chứng xác thực client trừ khi một profile và chính sách cụ thể cho phép điều đó.

`audience` và `resource` giúp giới hạn token đầu ra cho API hoặc tài nguyên dự kiến. `scope` yêu cầu tập quyền cho token mới. Authorization server có thể thu hẹp quyền theo quyền đã được cấp, quyền của subject, actor, client, resource đích và chính sách nội bộ. Nó không nên phát hành token rộng hơn chỉ vì client yêu cầu.

## 6. Response và ý nghĩa `issued_token_type`

Khi trao đổi thành công, authorization server trả token mới. Phản hồi có các trường quan trọng:

| Trường | Ý nghĩa |
|---|---|
| `access_token` | Giá trị token mới được phát hành; tên trường vẫn là `access_token` theo giao thức, kể cả khi loại token được phát hành không phải access token thông thường |
| `issued_token_type` | URI cho biết loại token thực tế đã được phát hành |
| `token_type` | Cách sử dụng token theo OAuth, thường là `Bearer` |
| `expires_in` | Thời gian sống còn lại của token, tính bằng giây nếu được trả về |
| `scope` | Scope thực tế được cấp nếu khác hoặc được trả về theo chính sách |
| `refresh_token` | Có thể xuất hiện nếu authorization server cho phép và chính sách yêu cầu |

Ví dụ response:

```json
{
  "access_token": "eyJhbGciOiJSUzI1NiIsImtpZCI6ImRvd25zdHJlYW0ifQ...",
  "issued_token_type": "urn:ietf:params:oauth:token-type:access_token",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "shipment:create"
}
```

`issued_token_type` là URI mô tả định dạng/loại token được phát hành; `token_type` là kiểu sử dụng trong HTTP authorization, chẳng hạn Bearer. Hai trường này không cùng ý nghĩa. Client cần kiểm tra `issued_token_type` để biết token mới có đúng loại mà luồng tiếp theo chấp nhận hay không.

Nếu authorization server phát hành token thuộc loại khác với yêu cầu, client phải xử lý theo hợp đồng đã thống nhất. Không giải mã token rồi đoán loại chỉ từ cấu trúc JWT. Một JWT có thể là access token, ID Token hoặc một assertion khác; định dạng JWT không xác định mục đích sử dụng.

## 7. Ví dụ: gọi API tiếp theo thay mặt người dùng

Một người dùng yêu cầu tạo đơn giao hàng. Web client gửi access token dành cho Order API. Order API xác minh token và kiểm tra quyền `orders:create`. Khi cần tạo shipment, Order API gọi Token Exchange với:

- `subject_token`: access token của người dùng, để giữ ngữ cảnh subject.
- `actor_token`: token định danh Order API, để chứng minh dịch vụ đang thực hiện hành động.
- `subject_token_type` và `actor_token_type`: URI mô tả kiểu của từng token đầu vào.
- `audience` hoặc `resource`: Shipping API làm đích.
- `scope`: chỉ yêu cầu `shipment:create`.
- `requested_token_type`: yêu cầu access token cho API đích.

Authorization server xác minh client Order API, subject token, actor token và chính sách cho phép Order API tạo shipment thay mặt người dùng. Nếu thành công, nó phát hành token có subject là người dùng, audience là Shipping API và quyền phù hợp. Shipping API xác minh token và có thể audit cả người dùng lẫn dịch vụ trung gian.

Nếu actor không được phép thực hiện thao tác đó, authorization server từ chối exchange. Nếu người dùng không có quyền tạo shipment, việc Order API được xác thực thành công cũng không đủ để cấp quyền. Nếu token gốc chỉ dành cho Order API, token mới cần audience phù hợp với Shipping API theo chính sách phát hành.

## 8. Token Exchange với nhiều dịch vụ và chuỗi actor

Trong hệ thống nhiều tầng, yêu cầu có thể đi qua Gateway, Order API và Fulfillment API trước khi đến Shipping API. Mỗi lần trao đổi token có thể tạo một ngữ cảnh actor mới hoặc giữ lại chuỗi delegation theo chính sách.

Ví dụ chuỗi actor trong một token JWT có thể được biểu diễn bằng claim `act` lồng nhau:

```json
{
  "sub": "user-123",
  "act": {
    "sub": "order-api",
    "act": {
      "sub": "api-gateway"
    }
  },
  "aud": "https://shipping.example.com/"
}
```

Ví dụ này cho thấy Order API đang là actor hiện tại và API Gateway là actor ở bước trước. Resource server cần hiểu cách đọc actor hiện tại và chuỗi actor trước đó theo cấu trúc RFC 8693. Nếu hệ thống chỉ cần audit một actor, có thể dùng mô hình đơn giản hơn; điều quan trọng là không làm mất thông tin cần thiết để kiểm tra trách nhiệm và áp dụng chính sách.

Không nên chuyển tiếp một actor token tùy ý từ request bên ngoài. Mỗi actor phải được xác minh và được authorization server cho phép trong chuỗi delegation. Nếu actor chain quá dài hoặc chứa thành phần không được tin cậy, authorization server có thể từ chối yêu cầu theo chính sách.

## 9. Phạm vi quyền và audience của token mới

Token Exchange thường được dùng để downscope, tức phát hành token có ít quyền hơn token đầu vào. Việc downscope giúp giảm tác động nếu token của dịch vụ trung gian bị lộ.

Ví dụ, subject token có:

```text
scope = orders:read orders:update shipments:create payments:refund
aud   = order-api
```

Order API chỉ cần gọi Shipping API để tạo nhãn giao hàng. Token đầu ra nên giới hạn:

```text
scope = shipment:create
aud   = shipping-api
```

Authorization server cần kiểm tra scope mới là tập con hoặc được suy ra hợp lệ từ quyền đã được cấp cho subject, actor và client. Quy tắc cụ thể tùy mô hình ủy quyền, nhưng không được mặc định mọi scope trong token đầu vào đều có thể chuyển sang mọi API.

Audience và resource cũng cần được ràng buộc. Token dành cho Shipping API không nên được chấp nhận bởi Billing API. Resource server phải xác minh audience của chính nó và kiểm tra scope cho từng thao tác. Việc token có chữ ký hợp lệ không có nghĩa token được phép dùng ở mọi dịch vụ.

## 10. Những rủi ro bảo mật thường gặp

- **Nhầm subject với actor:** audit chỉ ghi người dùng mà bỏ qua dịch vụ thực hiện hành động, hoặc ngược lại. Hãy xác định rõ `sub` và `act` trong hợp đồng.
- **Tin token đầu vào mà không xác minh:** kẻ tấn công có thể gửi token giả hoặc token từ issuer khác. Authorization server phải xác minh issuer, chữ ký/trạng thái, thời hạn, audience và chính sách của token.
- **Tin `actor_token` do client tự chọn:** actor có thể bị giả mạo. Kiểm tra danh tính actor và quyền hành động thay mặt subject.
- **Yêu cầu token đầu ra quá rộng:** client có thể xin scope hoặc audience vượt quá nhu cầu. Authorization server cần downscope theo chính sách và từ chối resource không được phép.
- **Nhầm `requested_token_type` với `subject_token_type`:** hệ thống xử lý sai loại đầu vào hoặc sử dụng nhầm token đầu ra. Đọc và kiểm tra riêng từng tham số.
- **Dùng ID Token như access token:** ID Token dành cho OIDC client để xác nhận kết quả xác thực. Chỉ chấp nhận ID Token làm subject token khi authorization server hỗ trợ rõ ràng và có quy tắc xác minh phù hợp; không gửi ID Token đến API thay access token.
- **Làm mất actor chain:** dịch vụ trung gian ghi đè actor trước đó mà không lưu dấu vết cần thiết. Xác định chính sách chuỗi delegation và audit.
- **Ghi token vào log:** subject token, actor token và token mới đều là credential. Không ghi nguyên giá trị vào log, trace hoặc metric.
- **Dùng token cho sai resource:** token mới bị phát hành hoặc sử dụng với audience không phù hợp. Gắn audience/resource cụ thể và xác minh ở resource server.

## 11. Bảo vệ Token Exchange endpoint

Token Exchange endpoint xử lý các credential có thể đại diện cho người dùng và dịch vụ. Authorization server cần bảo vệ endpoint bằng các biện pháp sau:

- Xác thực client theo phương thức phù hợp với loại client và kiến trúc workload; ưu tiên credential có thể luân chuyển và kiểm soát vòng đời.
- Chỉ cho phép client được đăng ký sử dụng grant type Token Exchange.
- Xác minh mọi subject token và actor token theo issuer, loại token, chữ ký hoặc introspection, thời hạn và audience.
- Áp dụng chính sách rõ ràng cho quan hệ subject-actor, audience/resource, scope và loại token đầu ra.
- Giới hạn số lượng token đầu vào, kích thước request, tốc độ gọi và thời gian xử lý.
- Dùng TLS; không truyền token trong URL hoặc ghi token vào log.
- Thiết kế token đầu ra có TTL phù hợp và audience hẹp; cân nhắc sender-constrained token như mTLS hoặc DPoP khi hệ thống hỗ trợ.
- Ghi audit đủ để truy vết client, subject, actor, resource, scope được cấp và quyết định cho phép/từ chối mà không lưu credential thô.

Resource server cũng phải kiểm tra token đầu ra theo đúng profile. Nó cần xác minh issuer, audience, thời hạn, loại token và quyền. Nếu token JWT có claim `act`, API có thể dùng thông tin actor để audit hoặc áp dụng policy, nhưng chỉ sau khi token đã được xác minh.

## 12. Lỗi giao thức và cách xử lý

Authorization server có thể từ chối Token Exchange khi request sai định dạng, token đầu vào không hợp lệ, client không được phép, actor không được ủy quyền, loại token không hỗ trợ hoặc scope/resource vượt chính sách. Các lỗi OAuth cần được trả theo quy tắc giao thức; response không nên tiết lộ thông tin nhạy cảm như token có tồn tại hay không hoặc chi tiết nội bộ của chính sách.

Client nên phân biệt lỗi có thể sửa trong request, lỗi xác thực/ủy quyền và lỗi tạm thời. Không lặp vô hạn với cùng token đầu vào khi authorization server đã từ chối vì chính sách. Với lỗi mạng tạm thời, retry phải có giới hạn và tránh tạo ra nhiều token không cần thiết.

Nếu token exchange thành công nhưng dịch vụ đích từ chối request, cần kiểm tra audience, scope, loại token và actor policy. Không giải quyết lỗi bằng cách xin scope rộng hơn một cách tùy tiện.

## 13. Checklist thiết kế và tích hợp

Trước khi triển khai Token Exchange, nhóm phát triển nên xác nhận:

- [ ] `subject_token` đại diện cho đúng subject và `subject_token_type` mô tả chính xác loại token đầu vào.
- [ ] Nếu gửi `actor_token`, `actor_token_type` có mặt và actor được xác minh theo nguồn tin cậy.
- [ ] Client yêu cầu exchange được xác thực và được phép sử dụng grant type này.
- [ ] Chính sách phân biệt rõ subject, actor, client gọi exchange và resource server đích.
- [ ] `requested_token_type` được xử lý riêng với các tham số loại token đầu vào.
- [ ] Client kiểm tra `issued_token_type` trong response và không suy đoán loại token từ định dạng.
- [ ] Audience/resource và scope của token đầu ra được giới hạn theo nhu cầu và chính sách least privilege.
- [ ] Resource server xác minh issuer, audience, thời hạn, scope và actor claim nếu có.
- [ ] Chuỗi delegation được giữ đủ để audit và kiểm tra chính sách khi có nhiều dịch vụ trung gian.
- [ ] Subject token, actor token và token đầu ra không bị ghi vào log hoặc trace.
- [ ] Có TTL, cơ chế thu hồi, sender constraint và giám sát phù hợp với mức độ nhạy cảm của API.

Token Exchange giúp chuyển ngữ cảnh ủy quyền giữa các dịch vụ mà vẫn giữ được subject, actor và giới hạn quyền cho resource đích. Khi hiểu đúng các loại token đầu vào, loại token đầu ra và chính sách subject-actor, hệ thống có thể gọi dịch vụ tiếp theo thay mặt người dùng mà vẫn truy vết được trách nhiệm và giảm phạm vi tác động của credential.
