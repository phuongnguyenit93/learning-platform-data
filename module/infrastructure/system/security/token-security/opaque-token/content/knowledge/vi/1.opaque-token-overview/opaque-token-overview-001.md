# Opaque token là gì?

## Mục tiêu bài học

Sau bài học này, bạn có thể:

- Giải thích opaque access token trong OAuth 2.0 và phân biệt dữ liệu mà Client, Authorization Server và Resource Server được phép hiểu.
- Mô tả cách Resource Server xác minh token bằng OAuth 2.0 Token Introspection.
- Phân biệt xác minh hiệu lực token với kiểm tra quyền truy cập theo scope, audience và dữ liệu nghiệp vụ.
- Nhận biết tác động của thu hồi token, bộ nhớ đệm, độ trễ và sự cố của Authorization Server.

## 1. Khái niệm cốt lõi

**Opaque access token** là access token được xem như một chuỗi **không mang cấu trúc có thể diễn giải bởi bên nhận**. Client và Resource Server không cần, cũng không nên, tự giải mã chuỗi để suy ra chủ thể, quyền hạn hoặc ngày hết hạn. Hệ thống phát hành token (thường là **Authorization Server**, viết tắt AS) nắm thông tin về token và cung cấp cơ chế để Resource Server xác minh.

Ví dụ minh họa (không phải token thật):

~~~text
opq_x7F2nQ9pL4zR8cT6vK1m
~~~

Nhìn vào chuỗi trên, Resource Server không thể kết luận ai sở hữu token, token còn hiệu lực hay được truy cập API nào. Nó cần một nguồn tin cậy, thường là **introspection endpoint** của AS, để nhận thông tin xác minh.

Từ *opaque* nói về **cách các bên khác xử lý token**, không bắt buộc token phải có định dạng ngẫu nhiên cụ thể. Trong thực tế, AS thường dùng giá trị ngẫu nhiên khó đoán làm khóa tra cứu một bản ghi token hoặc phiên cấp quyền ở phía máy chủ; cũng có hệ thống dùng giá trị nội bộ có cấu trúc nhưng vẫn yêu cầu Resource Server coi token là không thể diễn giải. Opaque **không đồng nghĩa** với mã hóa và không bảo đảm bí mật nếu token bị lộ.

### Bốn vai trò thường gặp trong OAuth 2.0

| Vai trò | Trách nhiệm trong ví dụ ứng dụng bán hàng |
|---|---|
| Resource Owner | Người dùng cho phép ứng dụng truy cập tài nguyên thuộc quyền của họ. |
| Client | Ứng dụng web/mobile gọi API bằng access token đã được cấp. |
| Authorization Server (AS) | Xác thực và cấp access token; quản lý hiệu lực, quyền đã cấp, thu hồi và cung cấp introspection nếu được triển khai. |
| Resource Server (RS) | API đơn hàng nhận access token, kiểm tra token và áp dụng chính sách truy cập của chính API. |

Trong mô hình này, **access token** dùng để gọi tài nguyên được bảo vệ. Nó khác **refresh token** (dùng với AS để xin access token mới) và **ID token** của OpenID Connect (truyền thông tin xác thực cho Client). Không nên hoán đổi mục đích giữa ba loại token.

## 2. Opaque token hoạt động như thế nào?

Một luồng phổ biến là Client nhận access token theo một grant phù hợp của OAuth 2.0, rồi gửi token cho API. Resource Server gọi introspection qua kết nối được bảo vệ để AS xác nhận hiệu lực và cung cấp metadata của token.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant AS as Authorization Server
    participant RS as Resource Server (API)
    C->>AS: Yêu cầu cấp quyền / lấy access token
    AS-->>C: Opaque access token
    C->>RS: GET /orders/123 + Bearer token
    RS->>AS: POST /introspect (token, xác thực RS)
    AS-->>RS: active, scope, aud, sub, exp...
    RS->>RS: Kiểm tra hiệu lực và chính sách truy cập
    RS-->>C: Dữ liệu đơn hàng hoặc lỗi phù hợp
~~~

Ở bước introspection, Resource Server thường xác thực với AS bằng thông tin định danh và phương thức được cấu hình cho nó, chẳng hạn client authentication hoặc cơ chế bảo vệ endpoint tương đương. **Introspection là giao tiếp giữa các thành phần tin cậy**; không cung cấp tùy tiện cho Client công khai và không tiết lộ token/metadata cho bên không có quyền.

Theo [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662), introspection thường dùng HTTP POST với dữ liệu biểu mẫu. Ví dụ mang tính minh họa:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <thong-tin-xac-thuc-rs>
Content-Type: application/x-www-form-urlencoded

token=opq_x7F2nQ9pL4zR8cT6vK1m&token_type_hint=access_token
~~~

Giá trị của tham số token trong yêu cầu thực tế cần được mã hóa đúng chuẩn form URL encoding. Tham số **token_type_hint** là gợi ý tùy chọn để AS tra cứu; không thay thế việc xác minh token. Mọi kết nối trao đổi access token và thông tin introspection phải dùng TLS.

Nếu AS xác định token đang hoạt động trong ngữ cảnh truy vấn, một phản hồi **có thể** là:

~~~json
{
  "active": true,
  "client_id": "shopping-web",
  "sub": "user-42",
  "scope": "orders:read profile:read",
  "aud": ["orders-api"],
  "iss": "https://auth.example.test",
  "iat": 1893452400,
  "exp": 1893456000,
  "token_type": "Bearer"
}
~~~

Đây là phản hồi minh họa, **không phải tập trường bắt buộc** của mọi AS. Theo RFC 7662, trường cốt lõi là **active**; các trường còn lại có thể xuất hiện hoặc vắng mặt tùy token, AS và chính sách tiết lộ thông tin cho Resource Server. Các mốc **iat** và **exp** là số giây Unix timestamp.

Nếu token không hoạt động, không tồn tại, đã hết hiệu lực hoặc AS không cho phép bên hỏi biết thông tin về token, phản hồi thường chỉ là:

~~~json
{
  "active": false
}
~~~

Không suy luận nguyên nhân chính xác từ **active: false**; việc giấu chi tiết giúp tránh lộ thông tin về các token.

## 3. Resource Server thực sự cần kiểm tra điều gì?

Một phản hồi **active: true** chỉ nói rằng AS xem token là đang hoạt động trong ngữ cảnh introspection. Nó **chưa tự động cấp quyền** thực hiện bất kỳ thao tác nào. Resource Server phải thực thi chính sách của endpoint và của dữ liệu nghiệp vụ.

| Thông tin | Ý nghĩa | Cách RS sử dụng |
|---|---|---|
| active | Trạng thái hiệu lực do AS báo. | Chỉ xử lý tiếp khi giá trị là true. |
| scope | Các quyền đã được cấp, thường là chuỗi phân tách bởi dấu cách. | Kiểm tra quyền tối thiểu mà endpoint yêu cầu, ví dụ orders:read. |
| aud | Các đối tượng nhận token được chỉ định. | Xác minh token thực sự được cấp cho API này, ví dụ orders-api. |
| exp / nbf | Thời điểm hết hạn / thời điểm chưa được phép sử dụng, nếu AS cung cấp. | Không chấp nhận token ngoài khoảng hiệu lực; không dùng cache quá thời hạn. |
| iss | Hệ thống phát hành, nếu được cung cấp. | Chỉ tin AS đã cấu hình; kiểm tra issuer khi chính sách hoặc kiến trúc yêu cầu. |
| sub / client_id | Chủ thể và ứng dụng được cấp quyền, tùy loại token. | Ánh xạ danh tính phù hợp, sau đó áp dụng phân quyền nghiệp vụ. |

**Scope và audience trả lời hai câu hỏi khác nhau:**

- **Scope:** token được làm gì? Ví dụ orders:read cho phép yêu cầu đọc đơn hàng nếu các điều kiện khác cũng đạt.
- **Audience:** token được dùng ở đâu? Token dành cho payment-api không nên được chấp nhận tại orders-api, dù chuỗi scope giống nhau.

Nếu AS không trả về trường cần thiết cho chính sách bảo mật, Resource Server phải dùng một ràng buộc đáng tin cậy đã được thiết kế từ trước, hoặc từ chối yêu cầu. **Không tự coi scope/audience vắng mặt là hợp lệ.** Việc kiểm tra issuer cũng phải dựa trên cấu hình tin cậy, thay vì chấp nhận tùy ý giá trị do bên ngoài cung cấp.

Ví dụ: Token của **user-42** có audience **orders-api** và scope **orders:read** vẫn **không đương nhiên** được đọc đơn hàng của **user-99**. Sau khi xác minh token, API còn phải kiểm tra quyền sở hữu đơn hàng hoặc chính sách truy cập theo đối tượng.

### Mã giả xử lý một request

~~~text
authorizeRequest(request, requiredScope="orders:read", expectedAudience="orders-api"):
    token = extractBearerToken(request)
    if token is missing:
        return 401 Unauthorized

    try:
        metadata = introspectWithTrustedAuthorizationServer(token)
    catch timeout_or_service_failure:
        return 503 Service Unavailable   # không tự cho qua

    if metadata.active is not true:
        return 401 Unauthorized

    if metadata.exp exists and now >= metadata.exp:
        return 401 Unauthorized

    if requiredScope not in parseScopes(metadata.scope):
        return 403 Forbidden

    if expectedAudience not in trustedAudienceBinding(metadata):
        return 401 Unauthorized

    identity = resolvePrincipal(metadata)
    if not allowedToReadRequestedOrder(identity, request.orderId):
        return 403 Forbidden

    return continueRequest()
~~~

Mã giả này cho thấy **ba tầng quyết định**: token hợp lệ → token có quyền truy cập API → chủ thể được phép truy cập tài nguyên cụ thể. Nó bỏ qua chi tiết của framework như xử lý lỗi chuẩn Bearer, truyền ngữ cảnh bảo mật và kiểm tra nhiều scope; các phần đó cần được triển khai đúng trong hệ thống thật.

Khi trả lỗi Bearer, có thể tham khảo quy tắc của [RFC 6750](https://www.rfc-editor.org/rfc/rfc6750): token không hợp lệ thường dẫn đến **401** với thông tin **invalid_token** thích hợp, còn thiếu scope thường là **403** với **insufficient_scope**. Tránh đưa nội dung nhạy cảm của token hoặc chi tiết nội bộ vào response lỗi.

## 4. So sánh opaque access token và JWT access token

| Tiêu chí | Opaque access token | JWT access token |
|---|---|---|
| Hình thức đối với RS | Chuỗi không được diễn giải trực tiếp. | Cấu trúc thường gồm header.payload.signature; RS có thể đọc claim sau khi xác minh đúng. |
| Cách xác minh phổ biến | Hỏi AS qua introspection hoặc tra cứu tin cậy tương đương. | Xác minh chữ ký, issuer, audience, thời hạn và claim bằng khóa tin cậy; có thể kết hợp tra cứu/introspection. |
| Phụ thuộc mạng khi kiểm tra | Thường có nếu mỗi request introspect, trừ khi cache. | Có thể xác minh cục bộ mà không gọi AS trên từng request. |
| Thu hồi trước hạn | AS có thể trả active: false nhanh; hiệu lực với RS tùy cache. | JWT tự xác minh cục bộ thường còn hiệu lực đến khi hết hạn, trừ khi thêm cơ chế tra cứu/trạng thái thu hồi. |
| Tiết lộ dữ liệu trong token | Chuỗi token không tự bộc lộ claim cho bên nhận. | Payload JWT thông thường được mã hóa Base64URL, **không được mã hóa bí mật**. |
| Đánh đổi | Quản lý tập trung, đổi lại chi phí độ trễ và phụ thuộc AS. | Xác minh phân tán, đổi lại quản lý thu hồi và vòng đời khóa/phát hành phức tạp hơn. |

**JWT là một định dạng token, còn introspection là một phương thức xác minh.** Không có quy tắc nói mọi opaque token đều buộc phải introspect ở từng request, hoặc mọi JWT đều chỉ được xác minh cục bộ. Kiến trúc cụ thể quyết định cách triển khai. JWT ký số còn có thể được coi là opaque đối với một Client không có trách nhiệm đọc claim.

Chẳng hạn, ứng dụng thanh toán cần thu hồi quyền nhanh có thể chọn opaque token và introspection với cache rất ngắn. Hệ thống API phân tán ưu tiên xác minh cục bộ có thể chọn JWT sống ngắn. Cả hai lựa chọn vẫn phải kiểm tra scope, audience, danh tính và quyền truy cập dữ liệu.

## 5. Hết hạn, thu hồi và caching

### Hết hạn và thu hồi

- **Hết hạn (expiration):** sau thời điểm exp hoặc khi hết thời gian sống do AS quản lý, token không còn được chấp nhận.
- **Thu hồi (revocation):** AS có thể vô hiệu hóa token trước hạn, chẳng hạn khi người dùng đăng xuất hoặc phát hiện lộ token. OAuth 2.0 có cơ chế Token Revocation được mô tả trong [RFC 7009](https://www.rfc-editor.org/rfc/rfc7009).
- **Giảm quyền:** thay đổi quyền, phiên đăng nhập hoặc chính sách có thể làm token không còn hợp lệ hoặc metadata introspection thay đổi, tùy thiết kế của AS.

Một ưu thế của phương án introspection là RS có cơ hội thấy thay đổi trạng thái mới tại lần hỏi tiếp theo. Nhưng điều đó **không đồng nghĩa thu hồi có hiệu lực tức thì ở mọi API**, đặc biệt khi có cache hoặc bất đồng bộ trong hệ thống phát hành.

### Caching kết quả introspection

Nếu mỗi request API đều gọi AS, hệ thống phải chịu thêm độ trễ, lưu lượng mạng và tải lên endpoint introspection. Cache có thể giảm chi phí này, nhưng kéo dài khoảng thời gian một token đã bị thu hồi vẫn được RS coi là hợp lệ.

Một quy tắc nền tảng:

~~~text
TTL_cache <= min(TTL_chinh_sach, exp - now)    # khi exp được cung cấp
~~~

Ví dụ, với cache tối đa 15 giây, một token bị thu hồi ngay sau lần introspection thành công có thể tiếp tục được một RS chấp nhận tối đa gần 15 giây, tùy cách triển khai và các nút cache. Với API nhạy cảm, có thể cần TTL rất ngắn, không cache hoặc cơ chế thông báo thu hồi đáng tin cậy. Khi **exp** không được trả về, chỉ dùng TTL nhỏ do chính sách và hợp đồng với AS xác định; tuyệt đối không coi hiệu lực là vô hạn.

Thiết kế cache nên cân nhắc:

- Cache theo danh tính token một cách an toàn; nếu kết quả phụ thuộc Resource Server, quyền introspect hoặc ngữ cảnh, khóa cache phải tách biệt các ngữ cảnh đó. Không ghi token thô vào log/metric và không dùng token làm khóa cache hiển thị công khai.
- Có giới hạn TTL rõ ràng, giới hạn dung lượng và bảo vệ dữ liệu cache vì metadata có thể nhạy cảm.
- Không cache vô thời hạn kết quả active: true. Chỉ cache active: false trong khoảng ngắn nếu AS và mô hình lỗi cho phép, tránh cố định sai trạng thái khi có sự thay đổi hợp lệ.
- Định lượng cửa sổ rủi ro thu hồi theo TTL và nhu cầu nghiệp vụ; không tuyên bố thu hồi tức thời chỉ vì có introspection.

## 6. Khả năng chịu lỗi và ranh giới tin cậy

Khi AS hoặc mạng gặp sự cố, introspection có thể timeout hoặc trả 5xx. **RS phải xử lý trạng thái không xác minh được như một lỗi**, không biến sự cố thành quyền truy cập mặc định. Có thể trả 503 để thể hiện dịch vụ phụ thuộc đang không sẵn sàng, kèm chính sách retry có giới hạn và cơ chế giám sát.

Để vận hành ổn định:

1. Đặt **timeout ngắn, hữu hạn**, giới hạn số lần thử lại và dùng backoff thích hợp nhằm tránh khuếch đại sự cố.
2. Cân nhắc **connection pooling, giới hạn đồng thời, circuit breaker** và cache đã được chấp thuận cho các tuyến phù hợp. Nếu cho dùng dữ liệu cache cũ khi AS lỗi, đây là quyết định rủi ro bảo mật riêng, có thời hạn chặt chẽ và không nên mặc định áp dụng.
3. Giám sát độ trễ introspection, tỷ lệ lỗi, cache hit, kết quả active false và thay đổi đột biến; không ghi lại token hoặc thông tin xác thực trong trace/log.
4. Chỉ tin **introspection endpoint cố định đã cấu hình**, xác thực máy chủ qua TLS, bảo vệ thông tin xác thực RS và hạn chế quyền truy cập endpoint.
5. Bảo vệ bearer token ở mọi chặng: dùng TLS, không đưa token vào URL hoặc log, cất giữ phù hợp trên Client. Bất kỳ bên nào chiếm được bearer token hợp lệ đều có thể thử dùng nó cho đến khi hết hiệu lực hoặc bị chặn.

**Không tự giải mã, suy đoán hoặc cho phép fallback theo tiền tố của token.** Mọi quyết định xác minh phải dựa trên AS tin cậy và chính sách của RS.

## 7. Tình huống thực tế

Giả sử dịch vụ **orders-api** nhận:

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.test
Authorization: Bearer opq_x7F2nQ9pL4zR8cT6vK1m
~~~

AS trả về active true, sub user-42, scope orders:read và aud orders-api. Dịch vụ thực hiện lần lượt:

1. Xác nhận phản hồi đến từ AS tin cậy và token đang hoạt động.
2. Kiểm tra token dành cho orders-api và có scope orders:read.
3. Lấy thông tin đơn hàng 123 rồi kiểm tra user-42 có quyền đọc đơn đó.
4. Chỉ trả dữ liệu khi **cả ba điều kiện** đều đúng.

Nếu token đổi thành audience payments-api, dịch vụ phải từ chối dù active vẫn true. Nếu người dùng có scope nhưng đơn hàng thuộc người khác, dịch vụ vẫn phải từ chối. Nếu token đã bị thu hồi, lần introspection tiếp theo (hoặc lần đầu sau khi cache hết hạn) sẽ phản ánh trạng thái không hoạt động theo hành vi của AS.

## 8. Những nhầm lẫn thường gặp

- **“Opaque token là token đã mã hóa.”** Sai: opaque chỉ có nghĩa bên dùng token không diễn giải nội dung; không tự cung cấp tính bảo mật nếu bị đánh cắp.
- **“active true nghĩa là được gọi mọi API.”** Sai: vẫn phải kiểm tra audience, scope, chính sách API và quyền đối với tài nguyên.
- **“Introspection luôn trả đủ mọi trường.”** Sai: RFC 7662 yêu cầu active, còn các trường metadata khác là tùy chọn.
- **“Thu hồi token luôn có hiệu lực tức thời.”** Sai: cache và độ trễ đồng bộ trạng thái có thể tạo cửa sổ tiếp tục chấp nhận.
- **“JWT an toàn hơn vì mã hóa payload.”** Sai: payload JWT có chữ ký thông thường vẫn có thể đọc được; chữ ký phục vụ toàn vẹn/xác thực nguồn phát hành, không bảo mật nội dung.
- **“AS không phản hồi thì cho qua để API không gián đoạn.”** Sai: không xác minh được token thì không thể giả định token hợp lệ.

## 9. Tự kiểm tra kiến thức

1. Tại sao Resource Server không nên suy ra user ID hoặc thời hạn từ một opaque access token?
2. AS trả active true và scope orders:read, nhưng aud là payments-api. orders-api nên xử lý ra sao?
3. Nếu cache introspection trong 30 giây, thời điểm thu hồi có thể ảnh hưởng tới cửa sổ chấp nhận token như thế nào?
4. Khi endpoint introspection timeout, vì sao cho phép request đi qua là một lỗi bảo mật?
5. Scope orders:read có đủ để user-42 xem đơn hàng của user-99 không? Cần kiểm tra thêm điều gì?

**Ghi nhớ:** Với opaque access token, RS tin vào **kết quả xác minh của AS** về trạng thái token, rồi tự áp dụng **quy tắc truy cập của API**. Sự an toàn phụ thuộc cả vào ranh giới tin cậy, kiểm tra scope/audience, xử lý thu hồi, chính sách cache và cách hệ thống phản ứng khi introspection gặp lỗi.

### Tài liệu chuẩn tham khảo

- [RFC 7662 – OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 6750 – OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 – OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7519 – JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519)
