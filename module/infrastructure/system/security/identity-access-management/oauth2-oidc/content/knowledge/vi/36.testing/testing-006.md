# Access token và refresh token hết hạn hoặc bị thu hồi

## 1. Mục tiêu và phạm vi

Bài học thuộc module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**. Module giúp người học phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect (OIDC) dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token, ID token, xác minh token, quản lý phiên, consent, refresh, thu hồi và phòng vệ trước tấn công trong ứng dụng web, mobile và dịch vụ.

Bài này tập trung vào kiểm thử vòng đời access token và refresh token khi token hết hạn hoặc bị thu hồi. Mục tiêu là xác minh toàn bộ chuỗi hành vi: authorization server phát hành token, client lưu và sử dụng token, resource server kiểm tra token, authorization server xử lý refresh/revocation, còn cache và các service phân tán cập nhật trạng thái đúng thời điểm.

Một access token hết hạn cần bị resource server từ chối theo chính sách thời gian. Một refresh token hết hạn hoặc bị thu hồi cần bị token endpoint từ chối, không được cấp access token mới. Tuy nhiên, việc thu hồi refresh token không tự động bảo đảm mọi access token đã phát hành đều mất hiệu lực tức thời. Kết quả còn phụ thuộc token format, revocation behavior, introspection, cache và cách resource server xác minh.

Sau bài học, người học có thể:

- Phân biệt expiry và revocation đối với access token và refresh token.
- Thiết kế test cho thời điểm trước, đúng tại và sau hạn token.
- Kiểm thử JWT access token được xác minh offline và opaque token được introspect.
- Xác minh resource server trả lỗi phù hợp khi token không hợp lệ hoặc hết hạn.
- Kiểm thử refresh token hết hạn, bị revoke, bị reuse hoặc không còn gắn với client/grant.
- Kiểm thử token revocation theo RFC 7009 và introspection theo RFC 7662.
- Kiểm tra rotation, concurrent refresh, cache stale và race với logout.
- Thiết kế test deterministic bằng clock có thể kiểm soát.
- Xây dựng test matrix, negative tests, security tests và end-to-end tests.
- Tránh để token thật xuất hiện trong log, report, fixture hoặc pipeline output.

Phạm vi là giao thức và kiến trúc bảo mật tổng quát cho web app, SPA, BFF, native mobile, API gateway và service-to-service. Không sử dụng hướng dẫn riêng cho Java, Spring hoặc Spring Security.

## 2. Phân biệt expiry và revocation

Expiry là trạng thái token tự hết hiệu lực khi tới thời điểm kết thúc đã được xác định. Revocation là hành động chủ động làm token hoặc grant không còn được chấp nhận trước thời điểm hết hạn, theo khả năng và policy của authorization server.

| Khía cạnh | Expiry | Revocation |
|---|---|---|
| Nguyên nhân | Đồng hồ tới thời hạn token | Người dùng, client, quản trị viên hoặc policy thu hồi |
| Thời điểm | Được xác định khi phát hành hoặc theo policy | Có thể xảy ra bất kỳ lúc nào trước expiry |
| JWT offline | Resource server có thể tự phát hiện qua claim thời gian | Cần trạng thái revoke hoặc cơ chế bổ sung nếu muốn dừng sớm |
| Opaque token | Authorization server/introspection xác định inactive khi hết hạn | Authorization server cập nhật trạng thái token |
| Refresh token | Không thể refresh sau expiry | Không thể refresh sau khi revoke được áp dụng |
| Kiểm thử | Điều khiển clock và kiểm tra boundary | Kích hoạt revoke rồi xác minh các thành phần nhìn thấy trạng thái mới |

Hai trường hợp cần được kiểm thử riêng. Không dùng test expiry để kết luận revoke hoạt động; không dùng test revoke để kết luận clock và expiry validation chính xác.

### 2.1. Access token hết hạn

Access token thường có thời hạn ngắn. Resource server cần từ chối token khi token không còn hợp lệ. Với JWT, claim exp biểu thị thời điểm hết hạn dưới dạng NumericDate. Resource server cần áp dụng clock skew có giới hạn nếu policy cho phép, nhưng không được chấp nhận token vô thời hạn.

### 2.2. Access token bị thu hồi

Một JWT access token có thể vẫn có chữ ký hợp lệ và exp ở tương lai sau khi authorization server nhận yêu cầu revoke. Nếu resource server chỉ xác minh chữ ký và claim thời gian, nó có thể không biết token đã bị revoke.

Để hỗ trợ revoke trước exp, kiến trúc có thể dùng introspection, denylist, token/grant version, event propagation hoặc một cơ chế trạng thái trực tuyến khác.

### 2.3. Refresh token hết hạn hoặc bị thu hồi

Refresh token là credential gửi tới token endpoint, không gửi tới resource server. Nếu refresh token hết hạn hoặc bị revoke, token endpoint phải từ chối grant và không cấp access token mới từ credential đó.

Với refresh-token rotation, token cũ có thể bị vô hiệu hóa ngay sau khi đổi thành công. Dùng lại token cũ có thể được xem là reuse và dẫn tới thu hồi cả token family theo policy.

## 3. Sơ đồ vòng đời token

    Authorization Server
        |
        | access token + refresh token
        v
    Client / BFF / Mobile
        |
        | access token
        v
    Resource Server
        |
        | validate signature / introspection / policy
        v
    Protected Resource

    Client / BFF / Mobile
        |
        | refresh token
        v
    Token Endpoint
        |
        | validate grant, expiry, revoke, rotation
        v
    New access token (+ rotated refresh token)

    Client / Administrator / User
        |
        | revoke request
        v
    Revocation Endpoint
        |
        | update token/grant state
        v
    Authorization Server / Resource Server state

Trong quá trình kiểm thử, mỗi request cần được gắn correlation ID và thời điểm rõ ràng. Không đưa giá trị token thật vào sơ đồ, log hoặc test report.

## 4. Các thành phần cần có trong môi trường kiểm thử

Một test environment có thể gồm:

- Authorization server có test tenant/client và token endpoint.
- Revocation endpoint nếu được hỗ trợ.
- Introspection endpoint nếu resource server dùng opaque token hoặc cần trạng thái trực tuyến.
- Resource server/API được bảo vệ.
- Client test mô phỏng web, BFF, SPA hoặc mobile theo use case.
- Token store/cache có thể quan sát và làm sạch.
- Clock abstraction hoặc test clock để điều khiển thời gian.
- Event bus hoặc cơ chế propagation nếu kiến trúc có nhiều instance.
- Log/trace đã redaction.

Ưu tiên issuer, client, key và dữ liệu thử nghiệm riêng. Không dùng tài khoản production hoặc token thật trong test tự động.

### 4.1. Dữ liệu fixture

Fixture có thể mô tả token theo metadata mà test harness sử dụng:

    token_fixture:
      issuer: https://as.test.example
      client_id: test-client
      subject: user-test-17
      audience: orders-api
      scopes:
        - orders.read
      issued_at: 2030-04-01T10:00:00Z
      expires_at: 2030-04-01T10:05:00Z
      token_status: active

Đây là dữ liệu mô tả cho test, không phải định dạng token chuẩn. Nếu test cần JWT ký thật, hãy tạo token bằng test key và cấu hình thuật toán được cho phép. Không dùng chuỗi giả làm bằng chứng chữ ký hợp lệ.

## 5. Kiểm thử thời gian và expiry boundary

Các lỗi thời gian thường xuất hiện tại ranh giới exp, do clock skew, đơn vị giây/millisecond, làm tròn thời gian hoặc clock khác nhau giữa các instance.

### 5.1. Ba điểm thời gian tối thiểu

Với token có exp = T, kiểm thử ít nhất:

| Thời điểm | Mục đích | Kết quả mong đợi |
|---|---|---|
| T - epsilon | Trước expiry | Token vẫn có thể hợp lệ nếu các kiểm tra khác đạt |
| T | Đúng boundary | Áp dụng semantics exp và clock skew theo policy đã định |
| T + epsilon | Sau expiry | Token bị từ chối |

Theo semantics JWT, token không được chấp nhận khi thời điểm hiện tại bằng hoặc vượt exp, có thể có allowance clock skew nhỏ nếu validator được cấu hình. Test phải ghi rõ allowance đó để không tạo kỳ vọng mơ hồ.

### 5.2. Kiểm tra clock skew

Nếu validator cho phép clock skew, kiểm thử:

- Token vừa hết hạn nhưng nằm trong allowance có hành vi đúng policy không?
- Token vượt allowance bị từ chối không?
- Các instance dùng cùng cấu hình skew không?
- Thay đổi clock của một instance có làm kết quả khác các instance còn lại không?
- Log và metric có giúp nhận diện clock drift không?

Clock skew chỉ là dung sai nhỏ cho sai lệch đồng hồ, không phải cách kéo dài token lifetime tùy tiện.

### 5.3. Kiểm tra đơn vị thời gian

NumericDate trong JWT được biểu diễn theo giây kể từ Unix epoch. Một lỗi thường gặp là so sánh giây với millisecond hoặc chuyển đổi hai lần.

Test nên dùng thời điểm cố định và kiểm tra:

- exp được diễn giải đúng đơn vị.
- iat và nbf được xử lý đúng.
- Giá trị lớn bất thường hoặc kiểu dữ liệu sai bị từ chối.
- Không làm tròn theo phút khiến token được chấp nhận lâu hơn đáng kể.

### 5.4. Dùng clock giả lập

Không nên chờ thật 5 hoặc 30 phút trong unit/integration test. Dùng clock abstraction trong thành phần kiểm tra thời gian hoặc test harness có khả năng điều khiển thời gian.

Một test deterministic:

    set_test_clock("2030-04-01T10:04:59Z")
    assert_resource_request(token) == ACCEPTED

    set_test_clock("2030-04-01T10:05:00Z")
    assert_resource_request(token) == REJECTED

Ví dụ cần điều chỉnh theo clock skew thực tế của hệ thống. Nếu validator có allowance, hãy đặt thời điểm kiểm thử tương ứng với boundary đã công bố.

## 6. Kiểm thử JWT access token

JWT access token thường được resource server xác minh tại chỗ. Test expiry không được chỉ sửa claim exp trong payload rồi bỏ qua chữ ký. Khi thay đổi payload, chữ ký cũ không còn hợp lệ; test cần tạo token có chữ ký hợp lệ bằng test key hoặc mô phỏng riêng từng failure mode.

### 6.1. Test hợp lệ cơ bản

Tạo JWT test có:

- Issuer đúng.
- Audience đúng resource server.
- Chữ ký hợp lệ bằng key được tin cậy.
- Thuật toán được cho phép.
- exp ở tương lai.
- Scope đủ cho thao tác.
- Claims bắt buộc theo token profile.

Request phải được chấp nhận nếu authorization nghiệp vụ cũng đạt.

### 6.2. Test token hết hạn

Tạo JWT có chữ ký hợp lệ nhưng exp đã qua. Gọi API được bảo vệ và xác minh:

- Resource server từ chối request.
- Không trả dữ liệu bảo vệ.
- Không tự động coi token là hợp lệ vì chữ ký đúng.
- Phản hồi tuân thủ Bearer token error semantics.
- Log ghi lý do ở mức an toàn, không ghi token.

### 6.3. Test các lỗi token khác để tránh nhầm với expiry

| Biến thể | Mục tiêu |
|---|---|
| Chữ ký sai | Xác minh signature validation |
| Issuer sai | Xác minh trust issuer |
| Audience sai | Ngăn token của API khác được dùng |
| nbf ở tương lai | Kiểm tra token chưa có hiệu lực |
| exp sai kiểu hoặc thiếu theo profile | Kiểm tra parser/profile |
| Thuật toán không được cho phép | Ngăn algorithm confusion |
| Key ID không tồn tại | Kiểm tra JWKS refresh và failure behavior |
| Scope thiếu | Phân biệt authentication failure với authorization failure |
| Token bị revoke nhưng exp còn tương lai | Kiểm tra revoke-state mechanism, không chỉ expiry |

Không gộp mọi lỗi thành một test “token invalid”. Mỗi test cần xác định nguyên nhân và phản hồi mong đợi riêng.

## 7. Kiểm thử phản hồi từ Resource Server

Với Bearer access token, token hết hạn hoặc không hợp lệ thường được biểu diễn như authentication failure. Theo Bearer Token Usage, resource server có thể trả HTTP 401 và WWW-Authenticate với error="invalid_token".

Nếu token hợp lệ nhưng không đủ quyền, trường hợp đó thường là authorization failure, có thể trả HTTP 403 với error="insufficient_scope" khi phù hợp.

| Trường hợp | Phản hồi thường mong đợi |
|---|---|
| Không có credential | 401 hoặc challenge theo API contract |
| Access token hết hạn | 401, invalid_token |
| Access token bị revoke và được phát hiện | 401, invalid_token |
| Chữ ký/issuer/audience sai | 401, invalid_token |
| Token hợp lệ nhưng scope không đủ | 403, insufficient_scope khi phù hợp |
| Token hợp lệ nhưng user không sở hữu object | 403 hoặc 404 theo chính sách chống dò tìm |

Không trả 403 cho mọi token hết hạn nếu API contract yêu cầu client phân biệt authentication với authorization. Không tiết lộ chi tiết nội bộ như key name, token status database hoặc lý do policy nhạy cảm trong response.

## 8. Kiểm thử opaque access token và introspection

Opaque access token không chứa claims có thể xác minh offline. Resource server thường gọi introspection endpoint hoặc dùng adapter/cache được cấu hình với authorization server.

### 8.1. Token active

Với token hợp lệ, introspection response có active=true và metadata phù hợp. Resource server vẫn cần kiểm tra audience, scope, client, subject, expiry và policy theo profile.

### 8.2. Token hết hạn

Khi token hết hạn, introspection cần phản ánh trạng thái inactive hoặc resource server phải từ chối theo expiry metadata. Kiểm tra cả trường hợp response được cache trước expiry và được dùng sau expiry.

Cache không được làm token hết hạn tiếp tục active vượt quá giới hạn policy.

### 8.3. Token bị revoke

Sau khi revoke, introspection cần phản ánh trạng thái không còn active theo semantics và propagation của authorization server. Nếu resource server cache active=true, test phải đo thời gian cho tới khi cache bị invalidate hoặc TTL hết hạn.

### 8.4. Introspection endpoint lỗi

Kiểm thử authorization server timeout, 5xx, network partition và response sai định dạng. Policy fail-open/fail-closed phải được xác định theo độ nhạy của API. Với dữ liệu nhạy cảm, không nên tự động coi token là active chỉ vì không gọi được introspection.

Không để client public truy cập introspection endpoint bằng credential của resource server. Token trong introspection request phải được bảo vệ và không xuất hiện trong log.

## 9. Kiểm thử Token Revocation theo RFC 7009

RFC 7009 định nghĩa cách client gửi token tới revocation endpoint để yêu cầu authorization server thu hồi. Client cần dùng endpoint và client authentication theo metadata/registration đã tin cậy.

Request minh họa:

    POST /oauth2/revoke HTTP/1.1
    Host: as.test.example
    Content-Type: application/x-www-form-urlencoded

    token=TEST_REFRESH_TOKEN
    &token_type_hint=refresh_token

Không đưa token thật vào tài liệu, test output hoặc command history.

### 9.1. Test revoke refresh token

1. Lấy refresh token test còn hiệu lực.
2. Xác nhận token có thể refresh trước khi revoke.
3. Gửi revocation request với client authentication đúng.
4. Kiểm tra response theo RFC 7009.
5. Thử refresh bằng token cũ.
6. Xác nhận token endpoint từ chối và không phát access token mới.
7. Nếu có rotation/family, kiểm tra trạng thái các token liên quan theo policy.

### 9.2. Test revoke access token

Nếu authorization server hỗ trợ revoke access token:

1. Phát access token test có thời hạn còn dài.
2. Xác nhận resource server chấp nhận token.
3. Gửi revoke request cho access token.
4. Xác minh introspection hoặc revoke-state mechanism.
5. Gọi lại resource API bằng token cũ.
6. Đo thời gian từ revoke tới lúc API từ chối.

Nếu API xác minh JWT hoàn toàn offline và không có revoke state, test cần ghi nhận token có thể còn được chấp nhận tới exp. Đây là giới hạn kiến trúc, không phải lỗi của chữ ký JWT.

### 9.3. Test token không tồn tại hoặc đã revoke

RFC 7009 được thiết kế để response không tiết lộ token có hợp lệ hay đã được revoke trước đó. Test không nên yêu cầu endpoint trả thông tin chi tiết giúp dò token. Hãy xác minh status/response đúng đặc tả và trạng thái cuối cùng không cho phép sử dụng token.

### 9.4. Test client authentication

Kiểm tra:

- Client hợp lệ với phương thức xác thực đã đăng ký.
- Client không hợp lệ hoặc secret/key sai.
- Client public không gửi client secret giả.
- Token thuộc client/grant khác bị xử lý theo policy.
- Revocation endpoint không bị biến thành endpoint dò credential.

## 10. Kiểm thử refresh token hết hạn

Refresh token hết hạn cần bị từ chối tại token endpoint. Response thường là OAuth error invalid_grant đối với grant không còn hợp lệ.

Test:

1. Phát refresh token test với thời hạn ngắn hoặc test clock.
2. Xác nhận refresh thành công trước expiry.
3. Đẩy test clock qua expiry.
4. Gửi refresh request với token cũ.
5. Xác minh token endpoint trả invalid_grant theo contract.
6. Xác minh không có access token mới được phát hành.
7. Xác minh client không tiếp tục retry vô hạn.
8. Xác minh client chuyển sang re-authentication hoặc trạng thái yêu cầu đăng nhập lại.

Không dùng thời hạn access token để suy ra thời hạn refresh token. Hai loại token có thể có lifetime và policy khác nhau.

## 11. Kiểm thử refresh token bị thu hồi

Refresh token có thể bị revoke bởi người dùng, client, quản trị viên, authorization server hoặc policy bảo mật.

Test cần xác minh:

- Token endpoint từ chối refresh token đã revoke.
- Không phát access token mới.
- Không phát refresh token thay thế.
- Client xóa hoặc đánh dấu credential cũ không còn sử dụng.
- Token cache không trả token mới từ một refresh operation cũ.
- Background job dừng sử dụng grant đã revoke.
- Audit ghi nhận sự kiện mà không chứa token.

Nếu refresh token gắn với grant hoặc token family, xác minh phạm vi revoke đúng với policy: chỉ một token, cả family, hoặc toàn bộ grant.

## 12. Refresh-token rotation và reuse detection

Với rotation, refresh token cũ được thay bằng token mới sau khi refresh thành công. Client phải lưu token mới và ngừng sử dụng token cũ.

### 12.1. Test rotation thành công

1. Tạo grant và nhận refresh token R1.
2. Gửi refresh request bằng R1.
3. Xác minh response cấp access token mới và refresh token R2 nếu rotation được bật.
4. Xác minh R1 không còn được chấp nhận theo policy.
5. Xác minh client lưu R2 một cách nguyên tử.
6. Gửi refresh tiếp bằng R2 và xác minh thành công khi token còn hiệu lực.

### 12.2. Test reuse token cũ

Sau khi R1 đã được đổi thành R2, gửi lại R1. Nếu authorization server hỗ trợ reuse detection, kiểm tra response và hành vi revoke token family theo policy.

Không mặc định mọi server đều phải có cùng hành vi family revocation; test phải căn cứ vào cấu hình và đặc tả mà hệ thống cam kết.

### 12.3. Test response bị mất

Một trường hợp khó:

1. Client gửi R1.
2. Server xử lý thành công, cấp R2.
3. Mạng bị ngắt trước khi client nhận response.
4. Client không biết R1 đã bị dùng hay chưa.
5. Client retry R1.

Thiết kế phải xác định cách phục hồi: reuse detection có thể revoke family, yêu cầu đăng nhập lại hoặc dùng grace/retry semantics được server hỗ trợ. Không tự ý retry vô hạn và không tự tạo token thay thế.

### 12.4. Atomic storage

Nếu client nhận R2 nhưng chỉ ghi được access token mà không ghi refresh token mới, trạng thái token set không nhất quán. Cập nhật credential set cần atomic hoặc có cơ chế version/transaction để không quay lại dùng R1.

## 13. Concurrent refresh và race condition

Nhiều tab, nhiều thread hoặc nhiều service instance có thể cùng refresh bằng một refresh token. Với rotation, điều này dễ tạo reuse giả hoặc làm mất token mới.

Test concurrency:

- Gửi hai refresh request gần như đồng thời bằng cùng token.
- Xác định server chỉ cho phép một request thành công hay có grace policy.
- Kiểm tra token family sau request thứ hai.
- Kiểm tra client chỉ ghi một token set mới nhất.
- Kiểm tra lỗi không làm client tự retry mãi.
- Kiểm tra logout trong lúc refresh đang chạy.

Một client có thể dùng single-flight/lock theo token family để chỉ có một refresh request đang hoạt động. Lock cần hoạt động trên phạm vi các instance nếu credential được dùng chung; lock trong một process không đủ khi nhiều instance cùng xử lý.

### 13.1. Refresh/logout race

Kịch bản:

1. Client bắt đầu refresh.
2. Người dùng logout.
3. Server invalidate session và revoke token family.
4. Refresh response đến muộn.
5. Client có nguy cơ lưu token mới và tiếp tục hoạt động.

Biện pháp:

- Gắn token set với session generation/version.
- Đánh dấu session terminal trước khi xử lý response đến muộn.
- Bỏ response refresh nếu session generation đã đổi.
- Nếu token mới đã được cấp, revoke theo policy.
- Không để refresh tự tạo lại RP session.

## 14. Kiểm thử client behavior khi access token hết hạn

Client thường cần xin access token mới bằng refresh token hoặc khởi động authorization flow lại. Cách xử lý phải tránh vòng lặp và không làm request nghiệp vụ được thực hiện hai lần.

Kiểm thử:

- API trả 401 invalid_token vì access token hết hạn.
- Client chỉ thực hiện một refresh operation cho token set.
- Nếu refresh thành công, client retry request an toàn đúng một lần.
- Nếu refresh thất bại vì invalid_grant, client xóa token set và yêu cầu đăng nhập lại.
- Nếu API trả 403 insufficient_scope, client không refresh vô hạn vì refresh không tự cấp thêm quyền.
- Nếu API timeout hoặc trả 5xx, client không diễn giải nhầm là token hết hạn.
- Nếu request là thao tác không idempotent, retry phải có idempotency key hoặc cơ chế bảo vệ phù hợp.

Không refresh chỉ vì bất kỳ lỗi HTTP nào. Phân biệt authentication failure, authorization failure, network failure và server failure.

## 15. Kiểm thử 401 và 403

Một bộ test tốt cần xác nhận client phân biệt:

| Phản hồi | Ý nghĩa | Hành vi client |
|---|---|---|
| 401 invalid_token | Token thiếu, hết hạn, revoke hoặc không hợp lệ | Có thể refresh nếu grant còn hiệu lực |
| 403 insufficient_scope | Token hợp lệ nhưng quyền không đủ | Hiển thị thiếu quyền hoặc khởi tạo authorization request bổ sung theo UX |
| 403 policy denial | User không có quyền nghiệp vụ | Không tự refresh |
| 429 | Rate limit | Backoff theo Retry-After |
| 5xx | Lỗi server | Retry có giới hạn theo policy, không xóa token ngay |
| Network timeout | Không biết server đã xử lý request hay chưa | Retry an toàn theo idempotency semantics |

Response body có thể khác nhau theo API, nhưng client phải có cách phân loại ổn định và không lộ chi tiết bảo mật.

## 16. Kiểm thử cache và phân tán

Token expiry/revocation có thể được kiểm tra ở nhiều tầng:

- Token cache trong client/BFF.
- Session cache tại ứng dụng.
- Introspection cache ở resource server.
- JWKS/public-key cache.
- API gateway authorization cache.
- Entitlement hoặc policy cache.
- Event consumer và distributed state store.

### 16.1. Introspection cache

Nếu cache active=true trong 60 giây, token bị revoke ngay sau lần introspection có thể còn được chấp nhận tới khi cache hết hạn nếu không có invalidation event.

Test cần đo:

1. Thời điểm introspection trả active=true.
2. Thời điểm authorization server revoke token.
3. Thời điểm resource server nhận invalidation event hoặc cache hết TTL.
4. Request đầu tiên bị từ chối.

Độ trễ revoke thực tế cần nằm trong SLO/security requirement đã xác định.

### 16.2. Multi-instance

Gọi API qua nhiều instance sau khi revoke. Xác minh mọi instance có kết quả nhất quán trong giới hạn propagation đã cam kết.

Kiểm tra:

- Có instance nào dùng cache cũ lâu hơn TTL không?
- Event có bị mất hoặc nằm trong dead-letter queue không?
- Instance mới khởi động có tải trạng thái revoke đúng không?
- Clock drift giữa instance có làm expiry khác nhau không?
- Load balancer có khiến request đi tới instance chưa cập nhật không?

### 16.3. JWKS rotation không phải token revocation

Xoay signing key và revoke một access token là hai hoạt động khác nhau. Loại bỏ một key có thể ảnh hưởng nhiều token ký bằng key đó; nó không phải cách thu hồi chính xác từng token nếu có phương án revoke theo token/grant.

Test JWKS cần tách khỏi test token revocation để không kết luận sai nguyên nhân khi token bị từ chối vì key không còn được tin cậy.

## 17. Kiểm thử revocation propagation

Khi authorization server phát sự kiện revoke, gateway và resource server có thể nhận sự kiện qua message bus hoặc cơ chế nội bộ.

Test propagation:

1. Phát token test và xác minh token được chấp nhận.
2. Revoke token hoặc grant.
3. Xác minh event được tạo với issuer, token/grant reference và event ID.
4. Xác minh event không chứa token nguyên vẹn.
5. Xác minh các consumer nhận và xử lý event.
6. Xác minh cache/denylist/session state được cập nhật.
7. Gọi API qua từng instance và xác minh token bị từ chối.
8. Đo thời gian propagation.

Event consumer cần idempotent. Event trùng hoặc đến sai thứ tự không được làm token đã revoke trở lại active.

Nếu dùng transactional outbox, test trường hợp database commit thành công nhưng publisher tạm thời lỗi, sau đó retry và xác minh event cuối cùng được giao.

## 18. Kiểm thử RFC 7662 introspection

Với resource server sử dụng introspection, test các response:

- active=true với token hợp lệ.
- active=false với token hết hạn.
- active=false với token bị revoke.
- active=false với token không tồn tại.
- Response thiếu claim cần thiết hoặc có audience không khớp.
- Introspection endpoint timeout hoặc trả lỗi.
- Cache trả kết quả cũ sau revoke.

Resource server phải xác minh metadata và policy cần thiết, không chỉ kiểm tra active=true rồi bỏ qua audience hoặc scope.

Không giả định mọi introspection response đều có cùng tập claim. Cấu trúc phụ thuộc token và authorization server; test nên tập trung vào các claim được profile và contract yêu cầu.

## 19. Kiểm thử logout liên quan đến token

Logout có thể gồm nhiều thao tác:

- Kết thúc RP session.
- Xóa token phía client.
- Revoke refresh token/token family.
- Revoke access token nếu hỗ trợ.
- Yêu cầu OP logout nếu cần kết thúc SSO.
- Thông báo cho API/gateway để cập nhật trạng thái.

Test cần phân biệt:

| Kịch bản | Kỳ vọng |
|---|---|
| Chỉ local logout | RP session cũ bị từ chối; OP session có thể còn |
| Logout + refresh revoke | Không thể lấy access token mới bằng refresh token cũ |
| Logout + access revoke có hỗ trợ | Resource server từ chối token theo thời gian propagation |
| Logout nhưng JWT không có revoke check | Token cũ có thể còn hợp lệ tới exp; hành vi phải được công bố |
| OP logout | SSO session tại OP kết thúc theo policy; token API vẫn cần xử lý riêng |
| Logout một thiết bị | Token/session của thiết bị đó bị thu hồi; thiết bị khác tùy policy |
| Logout mọi thiết bị | Mọi session/token family thuộc phạm vi phải được xử lý |

Không dùng test “đã chuyển về trang login” làm tiêu chí duy nhất cho logout.

## 20. Negative tests và security tests

Các test âm cần bao phủ:

- Access token hết hạn nhưng chữ ký hợp lệ.
- Access token bị revoke nhưng exp còn ở tương lai.
- Refresh token hết hạn.
- Refresh token bị revoke.
- Refresh token cũ bị reuse sau rotation.
- Token thuộc client khác.
- Token thuộc issuer khác.
- Audience không khớp.
- Scope không đủ.
- Token bị sửa payload hoặc chữ ký.
- Token có nbf ở tương lai.
- Token endpoint nhận grant không hợp lệ.
- Client authentication sai ở token/revocation endpoint.
- Revoke request tới issuer sai.
- Introspection response stale hoặc không xác thực được.
- Event revoke giả mạo hoặc không đúng issuer.
- Request refresh đến sau khi session đã logout.

Test phải xác minh token bị từ chối mà không làm lộ token hoặc thông tin xác thực trong response/log.

## 21. Kiểm thử an toàn khi lỗi hạ tầng

Token validation và revocation phụ thuộc nhiều thành phần. Cần kiểm tra hành vi khi một thành phần lỗi:

| Lỗi | Câu hỏi kiểm thử |
|---|---|
| Authorization server không khả dụng | API dùng JWT offline còn hoạt động tới exp hay fail theo policy? |
| Introspection timeout | Resource server fail closed hay có cache fallback giới hạn? |
| Event bus ngừng hoạt động | Outbox/retry có bảo đảm propagation sau khi phục hồi? |
| Session store lỗi | Ứng dụng có vô tình chấp nhận session không xác minh? |
| Clock drift | Token hết hạn có bị chấp nhận quá lâu ở một instance? |
| JWKS endpoint lỗi | Cache key hiện có được dùng trong giới hạn an toàn không? |
| Credential store lỗi | Client có dùng token cũ hoặc token không xác định trạng thái không? |
| Network timeout khi refresh | Client có tránh retry refresh token cũ vô hạn không? |

Fail-open/fail-closed cần dựa trên mức nhạy cảm của resource và threat model. Không có một lựa chọn duy nhất phù hợp cho mọi API.

## 22. Deterministic tests và tránh flakiness

Test token thường dễ flaky nếu phụ thuộc thời gian thật hoặc thứ tự event phân tán.

Thực hành:

- Dùng test clock có thể điều khiển.
- Dùng key và issuer test cố định trong fixture.
- Tách test expiry khỏi test signature, issuer và audience.
- Đặt clock skew rõ ràng.
- Không dùng sleep dài để chờ token hết hạn.
- Dùng barrier/latch trong concurrency test thay vì đoán timing.
- Đặt timeout có giới hạn cho event propagation.
- Làm sạch token family và cache sau mỗi test.
- Tạo namespace riêng để test song song không dùng chung grant.
- Ghi correlation ID và event ID để truy vết.

Một test deterministic nên có cùng kết quả khi chạy lại trên máy local và CI, miễn là cùng cấu hình clock, issuer, key và policy.

## 23. Test matrix tổng hợp

| ID | Token | Tình trạng | Điểm kiểm tra | Kết quả mong đợi |
|---|---|---|---|---|
| AT-01 | Access JWT | Active | API request | Chấp nhận nếu claims và policy hợp lệ |
| AT-02 | Access JWT | Expired | API request | 401 invalid_token |
| AT-03 | Access JWT | Revoked, exp tương lai | API request | Từ chối theo revoke mechanism; ghi nhận propagation |
| AT-04 | Access JWT | Wrong audience | API request | Từ chối |
| AT-05 | Access JWT | Insufficient scope | API request | 403 insufficient_scope khi phù hợp |
| AT-06 | Opaque access | Expired | Introspection/API | Inactive hoặc từ chối |
| AT-07 | Opaque access | Revoked | Introspection/API | Inactive sau propagation/cache policy |
| RT-01 | Refresh token | Active | Token endpoint | Cấp token mới nếu grant còn hiệu lực |
| RT-02 | Refresh token | Expired | Token endpoint | invalid_grant; không cấp token |
| RT-03 | Refresh token | Revoked | Token endpoint | invalid_grant; không cấp token |
| RT-04 | Refresh token | Reused after rotation | Token endpoint | Từ chối; family handling theo policy |
| RT-05 | Refresh token | Wrong client | Token endpoint | Từ chối |
| RT-06 | Refresh token | Concurrent use | Token endpoint/client | Không làm mất token set hoặc tạo retry loop |
| RV-01 | Refresh token | Revoke request | Revocation endpoint | Xử lý theo RFC 7009; refresh sau đó bị từ chối |
| RV-02 | Access token | Revoke request | Revocation/introspection/API | Kết quả theo hỗ trợ và policy |
| RV-03 | Any | Revoke duplicate | Revocation endpoint | Idempotent/response theo đặc tả |
| IN-01 | Opaque token | Introspection timeout | Resource server | Fail behavior đúng policy |
| CA-01 | Access token | Cache stale | Gateway/API | Revoke có hiệu lực trong SLO |
| EV-01 | Any | Revoke event duplicated | Consumer | Idempotent |
| EV-02 | Any | Event delayed | Multi-instance | Propagation đo được và bounded |
| RC-01 | Token set | Refresh/logout race | Client/BFF | Response muộn không khôi phục session |
| CL-01 | Token set | Logout | Client storage | Token bị xóa/đánh dấu không dùng |

Test matrix cần được điều chỉnh theo loại token, authorization server và contract API thực tế. Không phải mọi server hỗ trợ revoke access token, introspection hoặc refresh rotation theo cùng cách.

## 24. Kiểm tra log, metric và audit

Log/metric cần giúp xác định token bị từ chối vì expiry, revoke, issuer/audience, scope hay lỗi hạ tầng, nhưng không được tiết lộ credential.

Nên ghi:

- Correlation ID và trace ID.
- Issuer/client ID/resource server.
- Token type và token status category.
- Thời điểm exp hoặc khoảng thời gian tới expiry nếu cần.
- Kết quả introspection ở dạng boolean/trạng thái.
- Revoke event ID, grant/token family reference đã bảo vệ.
- Cache age và propagation latency.
- Error category như invalid_token, invalid_grant, insufficient_scope.

Không ghi:

- Access token hoặc refresh token nguyên vẹn.
- Authorization code hoặc PKCE verifier.
- Client secret, private key hoặc session cookie.
- Toàn bộ introspection request có chứa token.
- Payload nhạy cảm không cần cho chẩn đoán.

Metric hữu ích:

- Số access token bị từ chối theo nguyên nhân.
- Số refresh request thành công/thất bại.
- Số invalid_grant theo client.
- Số refresh-token reuse detection.
- Thời gian từ revoke tới resource server từ chối.
- Cache invalidation lag.
- Số refresh response bị bỏ vì session generation đã kết thúc.

Không dùng token value làm metric label hoặc high-cardinality dimension.

## 25. Những lỗi kiểm thử thường gặp

| Lỗi | Vì sao sai | Cách cải thiện |
|---|---|---|
| Chỉ kiểm tra token có exp trong quá khứ | Không kiểm tra resource server thực sự từ chối | Gọi API bằng token test đã ký |
| Sửa exp trong JWT nhưng giữ chữ ký cũ | Test thực chất kiểm tra chữ ký sai | Ký lại bằng test key hoặc tách test |
| Chờ thật tới khi token hết hạn | Test chậm và flaky | Dùng controllable clock |
| Revoke refresh token rồi kết luận access token mất hiệu lực ngay | Hai loại token có semantics khác nhau | Kiểm thử access token riêng |
| Chỉ kiểm tra revocation endpoint trả 200 | Không chứng minh token không còn dùng được | Thử refresh/introspect/call API sau revoke |
| Chỉ kiểm tra một instance | Bỏ sót cache và propagation lỗi | Chạy qua mọi instance/gateway |
| Không test refresh concurrency | Bỏ sót reuse giả và token loss | Test song song và atomic update |
| Client retry mọi lỗi 401/403/5xx | Có thể gây loop hoặc quyền vượt ngoài dự kiến | Phân loại lỗi và giới hạn retry |
| Log token để debug | Tạo credential leak | Dùng reference/correlation ID |
| Test dùng chung token giữa các case | Thứ tự chạy ảnh hưởng kết quả | Tạo token/grant riêng cho từng test |
| Không test response đến muộn | Logout có thể bị refresh khôi phục | Dùng session generation/version |
| Giả định mọi OP có cùng revoke behavior | Khác biệt implementation/policy | Kiểm tra contract và metadata thực tế |

## 26. Quy trình chạy kiểm thử từ đầu đến cuối

1. Tạo test subject, client, resource và grant riêng.
2. Cấp access token và refresh token có lifetime/policy đã biết.
3. Xác minh token active trước khi bắt đầu test.
4. Chạy test expiry bằng clock điều khiển.
5. Tạo grant mới để test revoke độc lập.
6. Revoke refresh token hoặc access token theo từng test case.
7. Xác minh token endpoint, introspection và resource API.
8. Chạy test rotation/reuse/concurrency.
9. Chạy test multi-instance/cache propagation.
10. Chạy test logout/refresh race.
11. Kiểm tra log/metric đã redaction.
12. Thu hồi và xóa fixture/test credentials sau khi hoàn tất.

Mỗi test cần ghi rõ setup, action, assertion và cleanup. Không tái sử dụng một token đã revoke cho test cần trạng thái active.

## 27. Checklist kiểm thử

- [ ] Có test riêng cho expiry và revocation.
- [ ] Có test trước, tại và sau exp.
- [ ] Clock skew được cấu hình và kiểm tra rõ.
- [ ] NumericDate được xử lý đúng đơn vị giây.
- [ ] JWT test được ký hợp lệ; không chỉ sửa payload.
- [ ] Resource server từ chối access token hết hạn.
- [ ] Resource server phân biệt invalid_token và insufficient_scope.
- [ ] JWT revoke trước exp được kiểm tra theo cơ chế revoke thực tế.
- [ ] Opaque token được kiểm tra qua introspection.
- [ ] Introspection cache có test stale và invalidation.
- [ ] Refresh token hết hạn bị từ chối với invalid_grant.
- [ ] Refresh token bị revoke không cấp access token mới.
- [ ] Revocation endpoint được kiểm thử theo RFC 7009.
- [ ] Client authentication tại token/revocation endpoint được kiểm thử.
- [ ] Rotation cấp token mới và client lưu nguyên tử.
- [ ] Reuse detection được kiểm thử theo policy.
- [ ] Concurrent refresh và response bị mất được kiểm thử.
- [ ] Logout/refresh race không khôi phục session.
- [ ] Multi-instance propagation có giới hạn thời gian đo được.
- [ ] API không chấp nhận token sai issuer/audience.
- [ ] Retry của client có giới hạn và chỉ áp dụng cho lỗi phù hợp.
- [ ] Log/report không chứa token hoặc secret.
- [ ] Fixture được cô lập và cleanup sau test.
- [ ] Test có thể chạy lặp lại mà không phụ thuộc thời gian thật.

## 28. Bài tập thực hành

1. Tạo access JWT có exp sau 60 giây. Thiết kế test xác minh API chấp nhận trước expiry và từ chối sau expiry mà không dùng sleep dài.
2. Một JWT access token bị revoke khi còn 4 phút trước exp. Resource server chỉ xác minh chữ ký offline. Giải thích kết quả và đề xuất kiến trúc để hỗ trợ revoke sớm.
3. Một refresh token hết hạn nhưng client tiếp tục retry. Thiết kế assertion để xác minh client dừng retry và yêu cầu đăng nhập lại.
4. Một refresh token bị revoke qua RFC 7009. Xây dựng chuỗi kiểm tra chứng minh token endpoint không cấp access token mới.
5. Server dùng refresh-token rotation. Mô tả test cho R1 thành R2, sau đó reuse R1 và kiểm tra family policy.
6. Hai instance cùng refresh một token trong cùng thời điểm. Thiết kế test concurrency và xác định trạng thái token cuối cùng.
7. Resource server cache introspection active=true trong 90 giây. Đề xuất test đo cửa sổ revoke và tiêu chí SLO.
8. Logout xảy ra trong lúc refresh response đang trên đường về. Thiết kế session generation để response cũ không ghi đè trạng thái logout.
9. API trả 403 insufficient_scope nhưng client tự refresh vô hạn. Phân tích lỗi và sửa logic phân loại response.
10. Viết test matrix cho JWT, opaque token, refresh rotation, revoke, cache và multi-instance.

## 29. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
|---|---|
| Expiry | Token hết hiệu lực khi tới thời hạn |
| Revocation | Thu hồi token/grant trước hoặc độc lập với expiry |
| Access token | Credential gọi resource server |
| Refresh token | Credential xin access token mới tại token endpoint |
| NumericDate | Kiểu thời gian JWT, thường tính theo giây Unix |
| Clock skew | Dung sai sai lệch đồng hồ giữa các thành phần |
| invalid_token | Bearer token không hợp lệ hoặc không còn được chấp nhận |
| invalid_grant | Grant/refresh token không hợp lệ, hết hạn hoặc bị thu hồi |
| insufficient_scope | Token hợp lệ nhưng không đủ quyền |
| Token Revocation | Endpoint thu hồi theo RFC 7009 |
| Token Introspection | Endpoint truy vấn trạng thái token theo RFC 7662 |
| Refresh rotation | Thay refresh token cũ bằng token mới |
| Reuse detection | Phát hiện refresh token cũ được dùng lại |
| Token family | Nhóm token liên quan qua rotation/grant |
| Cache invalidation | Loại bỏ trạng thái cache đã lỗi thời |
| Propagation latency | Độ trễ truyền trạng thái revoke tới các thành phần |
| Session generation | Phiên bản trạng thái ngăn response cũ khôi phục session |
| Deterministic test | Kiểm thử cho kết quả lặp lại với cùng đầu vào và clock |

Kiểm thử access token và refresh token cần xác minh hành vi ở đúng endpoint và đúng thành phần. Resource server quyết định có chấp nhận access token; token endpoint quyết định refresh token còn quyền xin token mới; revocation và introspection giúp đồng bộ trạng thái theo khả năng của hệ thống. Hãy kiểm thử expiry riêng với revoke, kiểm soát thời gian bằng test clock, bao phủ rotation/concurrency/cache và xác nhận bằng request thực tế. Chỉ khi token cũ không còn được chấp nhận theo policy đã công bố và client không thể tiếp tục refresh trái phép, vòng đời token mới được kiểm chứng đầy đủ.
