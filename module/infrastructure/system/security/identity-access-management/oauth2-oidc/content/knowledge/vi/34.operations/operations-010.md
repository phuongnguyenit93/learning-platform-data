# Diễn tập provider gián đoạn và chuyển đổi cấu hình

OAuth 2.0 và OpenID Connect (OIDC) phụ thuộc vào một hoặc nhiều dịch vụ định danh: OpenID Provider (OP), Authorization Server (AS), token endpoint, JWKS, introspection, UserInfo, revocation và logout endpoint. Khi provider gặp sự cố, các chức năng không nhất thiết hỏng cùng lúc. Người dùng mới có thể không đăng nhập được trong khi API vẫn xác minh được JWT đã phát hành; refresh token có thể thất bại trong khi access token hiện tại vẫn còn hạn; opaque token có thể không dùng được nếu Resource Server (RS) cần introspection trực tuyến.

Vì vậy, vận hành OAuth/OIDC cần một kế hoạch riêng cho từng loại sự cố, từng endpoint và từng loại token. Diễn tập phải chứng minh hệ thống tiếp tục hoạt động trong giới hạn đã định, giữ nguyên các kiểm tra bảo mật và khôi phục được cấu hình đáng tin cậy. Khi chuyển sang provider hoặc issuer khác, cần xử lý cả danh tính, client registration, khóa ký, audience, session, consent và token lifecycle.

Bài học thuộc phạm vi vận hành OAuth 2.0/OIDC tổng quát cho web, SPA, native app, API và workload; không phụ thuộc Java, Spring hoặc Spring Security.

## 1. Phân biệt provider outage và provider migration

Hai tình huống thường bị gọi chung là “chuyển provider”, nhưng có bản chất khác nhau:

- **Provider outage/failover vùng:** một vùng hoặc endpoint của cùng một issuer tạm thời không khả dụng. Hệ thống có thể chuyển sang vùng dự phòng đã được cấu hình sẵn nếu vùng đó phục vụ cùng trust domain, cùng issuer semantics và khóa/cấu hình tương thích.
- **Provider migration:** chuyển từ issuer/nhà cung cấp danh tính này sang issuer khác. Đây là thay đổi trust relationship và thường cả client registration, key set, subject identifier, session, consent và token issuance. Không nên coi đây là failover trong suốt.

| Tình huống | Có thể chuyển tự động? | Điều kiện chính |
| --- | --- | --- |
| Một instance token endpoint lỗi nhưng vùng khác cùng issuer hoạt động | Có thể, nếu endpoint vùng dự phòng được cấu hình và provider bảo đảm semantics tương thích | Cùng issuer/trust domain, TLS, client config, state và dữ liệu grant nhất quán. |
| JWKS endpoint tạm lỗi nhưng RS đã có khóa cần thiết trong cache | Có thể tiếp tục xác minh token hiện tại theo policy | Khóa đã được tin cậy, token còn hạn và các kiểm tra khác vẫn thực hiện được. |
| Opaque token introspection endpoint lỗi | Chỉ có thể tiếp tục trong giới hạn cache/policy đã định | Không được tự động coi token là active khi không thể xác minh trạng thái. |
| Chuyển từ issuer A sang issuer B | Không nên tự động đổi issuer như một retry | Cần migration có kế hoạch, mapping danh tính, client registration và trust configuration riêng. |
| Provider chính bị compromise | Không chỉ là outage | Cần incident response, ngừng tin cậy có kiểm soát, đánh giá token/keys và thông báo theo quy trình. |

Issuer là định danh của authority phát hành token. Không được thay issuer trong cấu hình chỉ để request “chạy tiếp”. RS phải biết chính xác issuer nào được tin cậy, khóa nào thuộc issuer đó và token được phát hành cho audience nào.

## 2. Lập bản đồ dependency của OAuth/OIDC

Trước khi diễn tập, liệt kê endpoint và chức năng phụ thuộc. Một ứng dụng có thể dùng một số endpoint trực tiếp và một số endpoint gián tiếp qua SDK, gateway hoặc backend.

| Thành phần | Vai trò | Khi không khả dụng |
| --- | --- | --- |
| Discovery/metadata | Công bố issuer, endpoint và capability | Client mới khởi tạo có thể không lấy được cấu hình; cache metadata hợp lệ có thể giúp tiếp tục trong thời gian cho phép. |
| Authorization endpoint | Xác thực người dùng và xử lý authorization request | Đăng nhập mới, re-authentication và step-up có thể thất bại. |
| Token endpoint | Đổi code, refresh token hoặc thực hiện grant | Không thể đổi code/refresh; token đã có vẫn có thể dùng nếu còn hợp lệ và RS xác minh được. |
| JWKS endpoint | Cung cấp public key để xác minh JWT | Token ký bằng khóa đã cache có thể tiếp tục xác minh; token dùng khóa mới chưa biết không thể được xác minh an toàn. |
| Introspection endpoint | Trả trạng thái token opaque hoặc token cần kiểm tra online | RS phụ thuộc introspection không thể xác nhận active state nếu không có cache hợp lệ. |
| UserInfo endpoint | Cung cấp claims user theo access token | Tính năng cần profile mới có thể thất bại; không được thay bằng dữ liệu chưa xác minh. |
| Revocation endpoint | Yêu cầu thu hồi token | Client chưa thể xác nhận yêu cầu revoke; cần xử lý trạng thái và retry có kiểm soát. |
| End-session/logout endpoint | Kết thúc OP session theo OIDC/provider profile | Local RP logout vẫn có thể thực hiện; SSO logout phía OP có thể bị trì hoãn. |
| Federation/identity source | Kết nối upstream IdP hoặc directory | Một nhóm người dùng hoặc phương thức xác thực cụ thể có thể bị ảnh hưởng. |

### 2.1. Tạo dependency matrix theo luồng

Với mỗi loại client, ghi rõ:

- Luồng grant/response đang dùng.
- Endpoint nào được gọi trong login, callback, refresh, logout và API request.
- Token loại gì: JWT hay opaque; Bearer hay sender-constrained.
- RS xác minh offline hay introspection.
- JWKS/metadata được cache ở đâu và trong bao lâu.
- Client có backend/BFF hay giữ token trong browser/native runtime.
- Có bao nhiêu issuer, vùng, tenant và client registration.
- Những chức năng nào có thể tiếp tục khi provider mất kết nối.

Không giả định tất cả ứng dụng dùng chung một kiểu token hoặc một chính sách cache. BFF có thể giữ refresh token ở backend; SPA có thể phải xin token mới; API dùng opaque token có thể phụ thuộc introspection ở mỗi request.

## 3. Phân loại mức độ sự cố

Một provider outage nên được phân loại theo phạm vi và tác động thay vì chỉ dựa vào HTTP status:

| Mức | Ví dụ | Tác động thường gặp |
| --- | --- | --- |
| Degraded | Latency tăng, một số request timeout, một vùng chậm | Login/refresh chậm, retry tăng, có thể phát sinh refresh race. |
| Partial outage | Một endpoint hoặc một vùng lỗi | Có thể login được nhưng refresh/introspection hoặc logout thất bại. |
| Regional outage | Vùng provider không hoạt động | Client cần dùng vùng dự phòng cùng trust domain nếu có. |
| Global outage | Issuer hoặc control plane không khả dụng | Login, token issuance, metadata/key rotation và quản trị có thể bị gián đoạn. |
| Security incident | Khóa ký, client credential hoặc provider control plane bị compromise | Có thể phải ngừng chấp nhận token/issuer, revoke credential và chuyển sang recovery plan. |

### 3.1. Phân biệt outage và lỗi cấu hình

Lỗi TLS certificate, DNS, clock skew, sai issuer, sai audience hoặc JWKS URI có thể trông giống provider outage. Trước khi chuyển vùng hoặc đổi provider, xác minh:

- DNS resolution và route đến endpoint đã cấu hình.
- TLS handshake, certificate chain, hostname và thời hạn chứng thư.
- HTTP status, latency, timeout và response body đã được redaction.
- Metadata issuer có khớp issuer đã cấu hình không.
- JWKS có chứa kid/key cần thiết không.
- Clock của client, AS và RS có đồng bộ không.
- Client ID, secret/certificate và endpoint config có bị thay đổi không.

Không chuyển sang một issuer khác chỉ vì endpoint hiện tại trả lỗi. Nếu nguyên nhân là cấu hình hoặc trust mismatch, failover mù quáng có thể mở ra authorization server mix-up hoặc chấp nhận token từ authority không mong muốn.

## 4. Hành vi khi từng endpoint bị gián đoạn

### 4.1. Authorization endpoint

Khi authorization endpoint không khả dụng:

- Người dùng mới có thể không bắt đầu hoặc hoàn tất login.
- Re-authentication và step-up MFA có thể thất bại.
- Session RP hiện tại có thể tiếp tục theo thời hạn và policy cục bộ.
- Không được tạo một login giả hoặc bỏ qua yêu cầu MFA chỉ để duy trì trải nghiệm.
- Hiển thị lỗi có thể thử lại và correlation ID; không hiển thị chi tiết nội bộ của provider.

Nếu RP đã có session hợp lệ, ứng dụng có thể cho phép hoạt động trong giới hạn session và policy. Các thao tác yêu cầu re-authentication, consent mới hoặc step-up phải bị trì hoãn/từ chối nếu không thể xác minh điều kiện.

### 4.2. Token endpoint

Khi token endpoint lỗi:

- Authorization code chưa đổi được thành token; không gửi code đến endpoint dự phòng khác nếu endpoint đó không thuộc cùng issuer/configuration được tin cậy.
- Refresh token chưa thể đổi thành access token mới.
- Access token hiện có vẫn có thể được dùng đến khi hết hạn nếu RS xác minh được token và policy cho phép.
- Không tăng retry vô hạn hoặc retry dồn dập; dùng timeout, exponential backoff, jitter và circuit breaker.
- Không gửi refresh token hoặc authorization code đến provider khác chỉ vì endpoint chính lỗi.

Authorization code thường chỉ dùng một lần. Nếu request đổi code bị timeout sau khi AS đã xử lý nhưng client chưa nhận response, không thể giả định code vẫn chưa dùng. Client cần xử lý trạng thái không chắc chắn theo protocol/provider: kiểm tra response/error, tránh replay mù quáng và có thể khởi tạo authorization transaction mới.

### 4.3. JWKS endpoint

RS thường cache public keys đã lấy từ JWKS. Nếu JWKS endpoint tạm lỗi:

- RS có thể tiếp tục xác minh token bằng khóa đã cache và còn được tin cậy.
- Token dùng kid mới mà RS chưa biết phải bị từ chối nếu không thể lấy khóa tin cậy.
- Không tắt kiểm tra chữ ký hoặc chấp nhận token không rõ khóa.
- Không lấy jku/x5u tùy ý từ JWT để tải khóa từ URL do token cung cấp.
- Khi endpoint phục hồi, refresh JWKS theo policy, giới hạn request và theo dõi key rotation.

Cache quá ngắn có thể làm outage JWKS gây gián đoạn rộng. Cache quá dài có thể giữ khóa đã bị thu hồi lâu hơn mong muốn. Cần TTL, refresh strategy, overlap key và emergency key removal được thiết kế trước.

### 4.4. Introspection endpoint

Với opaque access token hoặc token cần kiểm tra trạng thái online, RS có thể phụ thuộc introspection. Nếu endpoint lỗi:

- Chỉ dùng cached active=true trong TTL đã được risk owner chấp thuận.
- Khi cache hết hạn và không thể xác minh trạng thái, áp dụng fail-closed hoặc policy degradation đã định.
- Không tự coi timeout là active=true.
- Không log raw token khi retry hoặc ghi sự cố.
- Theo dõi tỷ lệ cache hit, timeout, stale response và thời gian outage.

Nếu hệ thống dùng JWT offline, introspection outage có thể không ảnh hưởng bước xác minh chữ ký; nhưng nếu policy yêu cầu kiểm tra revocation/membership online, phần kiểm tra đó vẫn bị ảnh hưởng.

### 4.5. UserInfo endpoint

Nếu UserInfo tạm lỗi, ứng dụng có thể tiếp tục dùng claims đã xác minh và còn hiệu lực trong session/token theo policy. Không lấy dữ liệu profile từ cache không rõ nguồn hoặc dùng email do client gửi để thay thế subject identity.

UserInfo response cần được liên kết với đúng subject/access token và issuer. Nếu ứng dụng cần thông tin mới để quyết định quyền, phải xử lý theo chính sách stale data, không coi outage là bằng chứng quyền vẫn còn.

### 4.6. Revocation và logout endpoint

Khi revocation endpoint lỗi:

- RP vẫn phải kết thúc local session và xóa cookie/session state.
- Ghi nhận rằng revoke chưa được xác nhận; không báo người dùng rằng mọi token đã bị thu hồi.
- Nếu thiết kế hỗ trợ retry, giữ công việc trong hàng đợi an toàn, mã hóa và giới hạn thời gian lưu; không ghi raw token vào log.
- Khi provider phục hồi, retry theo policy và xác minh kết quả.
- RS cần tiếp tục áp dụng token expiry, introspection, denylist hoặc status event theo thiết kế.

Khi OP logout endpoint lỗi, RP vẫn có thể logout cục bộ. OP SSO session có thể tiếp tục tồn tại cho đến khi hết hạn hoặc logout được gửi lại. Giao diện nên diễn đạt rõ trạng thái cục bộ và trạng thái OP nếu sản phẩm cần thông báo.

## 5. JWT offline và opaque token có khả năng chịu outage khác nhau

| Mô hình access token | Phụ thuộc provider khi xử lý mỗi API request? | Khả năng khi provider outage |
| --- | --- | --- |
| JWT xác minh offline với JWKS đã cache | Thường không, nếu không có kiểm tra status online khác | Có thể tiếp tục đến khi token hết hạn, miễn issuer/audience/signature/time checks vẫn thực hiện được. |
| JWT nhưng yêu cầu introspection/denylist online | Có, cho bước status check | Có thể bị giới hạn bởi cache TTL và fail-open/closed policy. |
| Opaque token với introspection mỗi request | Có | Không thể xác nhận active nếu introspection không khả dụng và không có cache/policy thay thế. |
| Sender-constrained token | Phụ thuộc cơ chế xác minh proof/certificate và các dependency liên quan | DPoP/mTLS proof vẫn có thể xác minh cục bộ, nhưng issuer/audience/status và key trust vẫn phải được kiểm tra. |

JWT offline có khả năng chịu outage tốt hơn ở data plane, nhưng revocation có thể chậm hơn. Opaque/introspection hỗ trợ trạng thái tập trung hơn nhưng tăng phụ thuộc runtime vào AS. Không có lựa chọn nào miễn phí; cần chọn dựa trên yêu cầu availability, revocation latency và mức độ nhạy cảm của tài nguyên.

### 5.1. Không chấp nhận token hết hạn để “giữ dịch vụ”

Không kéo dài exp, bỏ kiểm tra nbf, tắt audience validation hoặc chấp nhận chữ ký không xác minh được trong outage. Nếu có grace period cho clock skew, phải cấu hình nhỏ, có giới hạn và nhất quán với token profile; không biến grace period thành gia hạn token tùy ý.

### 5.2. Cache JWKS và key rotation

Một quy trình rotation an toàn thường công bố khóa mới trước khi phát token dùng khóa đó, duy trì overlap phù hợp, sau đó ngừng ký bằng khóa cũ và loại bỏ khóa cũ theo policy. RS cần refresh JWKS có kiểm soát khi gặp kid chưa biết.

Trong outage, không thể xác minh khóa mới chưa từng được tin cậy. Nếu cần chuyển sang vùng dự phòng, vùng đó phải phục vụ key set được quản lý trong cùng trust domain hoặc có trust config đã được phê duyệt từ trước.

## 6. Client behavior: retry, timeout và circuit breaker

Client retry sai cách có thể biến outage ngắn thành sự cố lớn hơn. Khi nhiều client cùng retry nhanh, token endpoint và provider có thể bị quá tải khi phục hồi.

### 6.1. Timeout và retry

- Đặt connect timeout và request timeout theo endpoint.
- Dùng exponential backoff với jitter để phân tán retry.
- Tôn trọng Retry-After nếu provider trả về.
- Giới hạn số lần retry và tổng thời gian retry.
- Chỉ retry các request mà semantics cho phép.
- Không retry liên tục với invalid_client, invalid_grant, invalid_request hoặc lỗi cấu hình không thể tự phục hồi.

### 6.2. Authorization code exchange không được retry mù quáng

Authorization code là credential dùng một lần. Nếu client gửi token request và mất kết nối trước khi nhận response, AS có thể đã tiêu thụ code và phát token. Gửi lại cùng code có thể trả invalid_grant hoặc kích hoạt phát hiện replay.

Client cần:

1. Ghi nhận transaction ID và trạng thái request.
2. Phân biệt lỗi xảy ra trước khi gửi request với timeout sau khi gửi.
3. Không ghi code/verifier vào log.
4. Không chuyển code sang issuer khác.
5. Nếu kết quả không thể xác định, kết thúc transaction cũ và yêu cầu người dùng bắt đầu authorization flow mới theo UX phù hợp.

### 6.3. Refresh token rotation và concurrent refresh

Nhiều tab hoặc nhiều worker có thể cùng refresh một token. Với refresh token rotation, request thứ hai dùng token cũ có thể bị coi là reuse và dẫn đến revoke token family.

Client/BFF nên:

- Serialize refresh cho cùng session/token family.
- Dùng single-flight/lock có phạm vi phù hợp.
- Cập nhật refresh token mới một cách atomic.
- Không để request đồng thời tiếp tục dùng refresh token cũ sau khi rotation thành công.
- Xử lý timeout không rõ kết quả theo semantics provider; không lặp refresh token cũ vô hạn.
- Khi gặp reuse detection hoặc invalid_grant, xử lý re-authentication và incident signal theo policy.

### 6.4. Circuit breaker

Circuit breaker có thể ngừng gọi một endpoint đang lỗi liên tục, trả lỗi có kiểm soát và thử lại sau thời gian nghỉ. Cần tách breaker theo endpoint/provider để lỗi UserInfo không nhất thiết làm ngừng token endpoint.

Không dùng circuit breaker để tự động chuyển sang issuer bất kỳ. Breaker chỉ điều khiển retry đến endpoint đã được cấu hình tin cậy; failover cần một danh sách endpoint/vùng đã phê duyệt và cùng trust semantics.

## 7. Failover vùng của cùng một issuer

Failover vùng có thể phù hợp nếu provider cung cấp nhiều endpoint phục vụ cùng issuer và đảm bảo metadata, signing keys, client registrations, grants, sessions và dữ liệu nhất quán theo hợp đồng dịch vụ.

### 7.1. Điều kiện trước khi bật failover

- Endpoint dự phòng đã được xác minh TLS và DNS.
- Issuer vẫn đúng giá trị đã cấu hình.
- Metadata/endpoint mapping đã được kiểm tra.
- JWKS và key rotation được đồng bộ theo cam kết provider.
- Client registration, redirect URI, grant và authentication method tồn tại ở vùng dự phòng.
- Token endpoint có thể truy cập trạng thái code/refresh token phù hợp.
- Introspection, revocation và logout có semantics tương thích.
- Rate limit, quota và capacity của vùng dự phòng đủ tải.
- Có cách quay lại vùng chính và theo dõi trạng thái đồng bộ.

### 7.2. Không suy ra cùng issuer chỉ từ hostname tương tự

Hai hostname khác nhau có thể cùng phục vụ một issuer; hai hostname gần giống cũng có thể phục vụ hai issuer khác nhau. So khớp issuer theo metadata và cấu hình trust đã phê duyệt, không suy luận từ domain hoặc tên thương hiệu.

### 7.3. Chuyển vùng theo trạng thái

Một quy trình có kiểm soát:

1. Xác định endpoint/vùng chính thực sự lỗi qua health check độc lập.
2. Xác nhận endpoint dự phòng thuộc cùng issuer/trust domain.
3. Kiểm tra TLS, metadata, JWKS và client config.
4. Chuyển một tỷ lệ nhỏ traffic hoặc một nhóm client nếu kiến trúc hỗ trợ.
5. Theo dõi login, token exchange, refresh, introspection và error rate.
6. Mở rộng traffic khi các chỉ số ổn định.
7. Ghi nhận vùng đang phục vụ và điều kiện failback.

Không chuyển traffic qua một endpoint dự phòng chưa được thử nghiệm chỉ vì nó phản hồi HTTP 200.

## 8. Chuyển đổi sang issuer/provider mới

Migration sang issuer mới là thay đổi trust. Token của issuer B không tự động được chấp nhận chỉ vì user tương ứng đã tồn tại ở issuer A. Client và RS phải biết issuer nào được tin cậy, token nào dành cho API nào và cách ánh xạ subject.

### 8.1. Inventory trước migration

Thu thập:

- Danh sách client_id và loại client.
- Redirect URI, post-logout redirect URI và grant/response type.
- Client authentication method, secret/certificate và vòng đời credential.
- Issuer, metadata, authorization/token/JWKS/UserInfo/introspection/revocation/logout endpoints.
- Signing algorithms, key IDs và key rotation policy.
- Scope, resource/audience, consent và custom claims.
- Mapping subject/user, tenant, group, role và pairwise subject identifiers.
- Session cookie, refresh token, token family và thời hạn token.
- Tích hợp upstream federation, MFA, passkey, account recovery và risk policy.
- Các RS/gateway đang tin issuer hiện tại.

### 8.2. Định danh user: không chỉ dựa vào email

Trong OIDC, định danh subject ổn định trong phạm vi issuer thường là cặp (iss, sub). sub có thể pairwise theo client và không nhất thiết giống nhau giữa hai provider. Email có thể đổi, tái sử dụng hoặc chưa được xác minh; không nên tự động gộp hai tài khoản chỉ vì email trùng.

Mapping A sang B cần quy trình xác minh quyền sở hữu danh tính:

- Người dùng đăng nhập/reauthenticate qua issuer cũ và issuer mới theo flow được kiểm soát.
- Liên kết tài khoản được xác nhận bởi bằng chứng phù hợp, không chỉ email do client gửi.
- Xử lý trường hợp một email có nhiều account hoặc tenant.
- Lưu mapping issuer/subject cũ và mới có audit, thời điểm và nguồn xác minh.
- Có quy trình xử lý account collision, unlink và recovery.

Không thay iss trong token cũ hoặc coi token issuer A là token issuer B. RS phải xác minh từng issuer theo cấu hình riêng.

### 8.3. Client registration và redirect URI

Provider mới thường yêu cầu đăng ký client mới hoặc cấu hình riêng. Kiểm tra:

- Client ID mới và loại public/confidential.
- Redirect URI và post-logout redirect URI chính xác.
- PKCE method, response type/mode và grant được bật.
- Client authentication method và secret/certificate.
- Scope/resource/audience được phép.
- CORS/token endpoint behavior nếu SPA gọi trực tiếp.
- Consent, logout và session policy.

Không copy client secret cũ sang provider mới nếu không có lý do và quy trình quản lý secret phù hợp. Không thêm wildcard redirect URI để migration “dễ chạy”.

### 8.4. Signing keys và JWKS

RS cần trust JWKS URI của issuer B thông qua metadata/config đã phê duyệt. Không thêm khóa B vào tập khóa của A theo cách làm mất issuer boundary. Kiểm tra thuật toán, key use, key ID, certificate chain nếu có và quy trình rotation.

Nếu giai đoạn chuyển tiếp chấp nhận token từ cả hai issuer, cấu hình phải:

- Allowlist rõ issuer A và B.
- Ánh xạ JWKS riêng cho từng issuer.
- Kiểm tra audience/resource riêng theo từng token.
- Ánh xạ subject/tenant có namespace rõ ràng.
- Có thời hạn kết thúc dual trust.
- Theo dõi token nào được phát hành và chấp nhận từ issuer nào.

Không chấp nhận token từ issuer tùy ý dựa trên iss tự khai báo trong JWT. iss phải được so khớp với allowlist và cấu hình khóa đã tin cậy.

## 9. Chiến lược migration theo giai đoạn

Một migration an toàn thường có các giai đoạn:

| Giai đoạn | Hoạt động | Điều kiện chuyển bước |
| --- | --- | --- |
| 1. Discover | Inventory client, user, tenant, RS, claims, scopes và integrations | Có owner và dependency map đầy đủ. |
| 2. Design | Chốt identity mapping, issuer trust, client registration, key, claims và rollback | Threat model và migration plan được phê duyệt. |
| 3. Prepare | Tạo client ở provider mới, cấu hình metadata/JWKS, test redirect và policy | Smoke test và security tests pass. |
| 4. Pilot | Chuyển nhóm user/client/tenant nhỏ | Login, API, refresh, logout và audit ổn định. |
| 5. Dual operation | Cho phép hai issuer theo allowlist và mapping có kiểm soát | Metrics đạt ngưỡng, không có cross-issuer confusion. |
| 6. Migrate | Chuyển dần user/client và session theo kế hoạch | Tỷ lệ dùng issuer mới đạt mục tiêu. |
| 7. Drain | Ngừng phát hành mới ở issuer cũ, chờ/revoke token cũ theo policy | Không còn dependency cần issuer cũ. |
| 8. Decommission | Xóa trust/client/keys cũ theo lịch và lưu audit cần thiết | Xác nhận không còn traffic hợp lệ và có rollback/retention sign-off. |

### 9.1. Dual issuer không có nghĩa dual trust vô hạn

Trong thời gian chuyển tiếp, RS có thể cần chấp nhận token từ hai issuer. Đây phải là cấu hình tạm thời, có issuer allowlist, audience mapping, key source và deadline. Không dùng logic “nếu issuer không biết thì thử provider khác”.

### 9.2. Token/session đang hoạt động

Token cũ có thể tiếp tục được chấp nhận đến khi hết hạn nếu RS vẫn tin issuer A. Quyết định giữ hay kết thúc session cũ cần cân bằng trải nghiệm và rủi ro:

- Cho token cũ hết hạn tự nhiên nếu rủi ro thấp và thời hạn ngắn.
- Revoke grant/refresh token cũ nếu provider còn hỗ trợ và cần ngừng cấp token mới.
- Dùng status check/denylist nếu cần chặn access token trước exp.
- Yêu cầu user đăng nhập lại khi chuyển session hoặc khi identity mapping cần xác nhận.
- Không kéo dài token cũ chỉ để tránh người dùng đăng nhập lại.

## 10. Cấu hình phải được quản lý như một trust artifact

Issuer, endpoint, JWKS URI, client ID, redirect URI, thuật toán và audience là cấu hình bảo mật. Thay đổi chúng có thể thay đổi authority mà hệ thống tin cậy.

### 10.1. Nguyên tắc quản lý cấu hình

- Lưu cấu hình theo môi trường và issuer; không lấy từ query/header do client kiểm soát.
- Quản lý bằng version control hoặc hệ thống cấu hình có audit và quyền truy cập.
- Tách secret/private key khỏi cấu hình thông thường; dùng secret manager/HSM/KMS theo khả năng.
- Review thay đổi issuer, JWKS, endpoint, audience, redirect URI và signing algorithm.
- Có người phê duyệt cho thay đổi trust boundary quan trọng.
- Ghi version cấu hình đang chạy vào telemetry để liên hệ sự cố.
- Có rollback artifact đã được kiểm thử, không chỉnh tay khẩn cấp thiếu audit.

### 10.2. Không tự động tin discovery từ issuer mới

OIDC Discovery giúp client tìm endpoint và capability, nhưng client phải bắt đầu từ issuer đã được cấu hình/tin cậy. Không nhận một URL issuer tùy ý từ người dùng rồi tự fetch metadata và tin mọi endpoint trả về.

Kiểm tra metadata issuer khớp chính xác giá trị mong đợi. Kiểm soát SSRF khi backend fetch discovery/JWKS: chỉ truy cập endpoint được phép, chặn địa chỉ nội bộ không mong muốn và không theo redirect tùy tiện.

### 10.3. Thay đổi signing algorithm

Không tự động chấp nhận mọi thuật toán mà token header yêu cầu. RS/Client cần allowlist thuật toán theo profile và issuer. Migration algorithm cần kiểm thử tương thích, key use và policy; không hạ xuống thuật toán yếu chỉ để provider cũ tiếp tục hoạt động.

## 11. Runbook khi provider outage

Runbook cần có owner, contact/escalation, dashboard, dependency map và hành động được phê duyệt. Một quy trình mẫu:

### Bước 1: Phát hiện và xác định phạm vi

- Kiểm tra health check độc lập cho authorization, token, JWKS, introspection, UserInfo, revocation và logout.
- Phân biệt provider outage, lỗi DNS/TLS, cấu hình sai, credential hết hạn và lỗi mạng nội bộ.
- Xác định vùng, issuer, client, tenant và chức năng bị ảnh hưởng.
- Ghi thời điểm bắt đầu, correlation ID và error category; redaction mọi credential.

### Bước 2: Ổn định hệ thống

- Bật circuit breaker cho endpoint lỗi theo policy.
- Giới hạn retry, áp dụng backoff/jitter và tôn trọng Retry-After.
- Ngăn refresh storm bằng single-flight/serialization.
- Giữ nguyên token validation và authorization policy.
- Thông báo trạng thái đăng nhập/API theo phạm vi ảnh hưởng.

### Bước 3: Chọn chế độ tiếp tục hoạt động

- JWT offline: tiếp tục chỉ khi khóa đã tin cậy, token còn hạn và policy cho phép.
- Opaque/introspection: dùng cache trong TTL được duyệt; sau đó fail-closed nếu không xác minh được trạng thái.
- Login/step-up: tạm từ chối hoặc trì hoãn nếu AS không xác thực được.
- Logout cục bộ: vẫn kết thúc RP session và xóa cookie.
- Revocation: ghi nhận trạng thái chưa xác nhận và retry an toàn khi provider phục hồi.

### Bước 4: Failover vùng nếu đủ điều kiện

- Xác nhận vùng dự phòng cùng issuer/trust domain.
- Kiểm tra metadata, TLS, JWKS, client registration, token/refresh state và quota.
- Chuyển traffic theo canary hoặc tỷ lệ được định trước.
- Theo dõi success rate, latency, invalid_grant, invalid_token, issuer mismatch và key lookup.
- Dừng chuyển nếu xuất hiện lỗi trust/identity mapping.

### Bước 5: Khôi phục và đối soát

- Kiểm tra endpoint chính đã phục hồi ổn định.
- Không chuyển traffic về ngay khi có một health check thành công; chờ thời gian ổn định theo runbook.
- Xử lý refresh/session bị lỗi và giao dịch dang dở.
- Gửi lại revocation/logout operation còn pending theo policy.
- Đối soát user mapping, token issuance, audit và event bị trễ.
- Ghi nhận root cause, timeline, tác động và hành động cải tiến.

## 12. Runbook khi migration provider

Migration có kế hoạch cần checklist riêng:

1. Xác nhận mục tiêu, owner, deadline, rollback criteria và phạm vi user/client.
2. Đóng băng thay đổi client registration/claims không liên quan trong giai đoạn cutover.
3. Tạo issuer trust config mới và xác minh metadata/JWKS.
4. Đăng ký client, redirect URI, post-logout redirect URI và client authentication.
5. Kiểm thử Authorization Code + PKCE, OIDC nonce, issuer validation, token audience và logout.
6. Kiểm thử mapping (iss, sub), tenant, group, role và account collision.
7. Pilot user/client/tenant nhỏ; theo dõi login, refresh, API authorization và support tickets.
8. Mở rộng migration theo nhóm; giữ dual issuer chỉ trong thời hạn được duyệt.
9. Ngừng phát hành token mới từ issuer cũ; xử lý session/token cũ theo policy.
10. Gỡ trust/client/keys cũ khi không còn dependency; lưu audit và bằng chứng hoàn tất.

### 12.1. Rollback không có nghĩa chấp nhận mọi token cũ

Rollback cần đưa cấu hình về một version đã được kiểm thử. Nếu migration đã tạo user, consent hoặc grant ở provider mới, cần hiểu trạng thái dữ liệu trước khi quay lại. Không tự động chấp nhận token của issuer cũ và mới trên mọi RS chỉ để tránh outage.

Nếu issuer mới đã phát token và user đã liên kết account, rollback có thể yêu cầu re-authentication hoặc mapping ngược có kiểm soát. Quyết định phải theo identity plan, không chỉ đổi một biến môi trường.

## 13. Diễn tập provider outage

Diễn tập cần chạy trong môi trường an toàn, với người chịu trách nhiệm, phạm vi traffic và điều kiện dừng rõ ràng. Không gây outage production ngoài kế hoạch được phê duyệt.

### 13.1. Kịch bản đề xuất

| Kịch bản | Cách mô phỏng | Điều cần chứng minh |
| --- | --- | --- |
| Authorization endpoint unavailable | Chặn/giả lập timeout ở môi trường test | Login mới thất bại có kiểm soát; session hiện tại theo đúng policy. |
| Token endpoint 5xx/timeout | Fault injection tại test gateway | Backoff, circuit breaker; không retry code/refresh mù quáng. |
| JWKS unavailable với key đã cache | Chặn JWKS sau khi cache được nạp | JWT dùng key đã tin cậy được xử lý theo policy. |
| JWKS unavailable với kid mới | Dùng test key chưa cache rồi chặn JWKS | RS từ chối token không thể xác minh; không bỏ signature check. |
| Introspection timeout | Giả lập AS chậm/mất kết nối | Cache TTL và fail-closed/approved degradation đúng thiết kế. |
| Revocation endpoint unavailable | Làm endpoint lỗi rồi phục hồi | Local logout vẫn hoạt động; revoke pending được theo dõi/retry an toàn. |
| Regional outage | Chặn endpoint vùng chính | Failover chỉ đến vùng cùng issuer đã phê duyệt. |
| Refresh storm | Tạo nhiều request đồng thời trong test | Single-flight, rotation và reuse handling đúng. |
| Clock skew | Dịch clock test trong giới hạn kiểm soát | exp/nbf/iat checks và skew policy hoạt động. |
| Provider migration | Dùng issuer A/B trong staging | Issuer allowlist, subject mapping, audience và rollback không bị nhầm. |

### 13.2. Tiêu chí thành công

- Không chấp nhận token hết hạn hoặc không xác minh được chữ ký.
- Không tự động tin issuer/endpoint không được cấu hình.
- Không lộ authorization code, access token, refresh token, ID token hoặc secret trong log.
- Không có cross-issuer/cross-tenant identity confusion.
- Retry không tạo refresh storm hoặc code replay.
- Local logout vẫn kết thúc RP session.
- Trạng thái revocation pending được thể hiện trung thực.
- Failover/failback có audit, version cấu hình và người chịu trách nhiệm.
- RTO/RPO hoặc mục tiêu phục hồi được đo bằng số liệu.

## 14. SLI, SLO và quan sát vận hành

Không chỉ theo dõi uptime chung của provider. Theo dõi từng dependency và trải nghiệm người dùng:

| Chỉ số | Ý nghĩa |
| --- | --- |
| Authorization success rate | Tỷ lệ login/authorization hoàn tất thành công. |
| Token endpoint latency/error rate | Khả năng đổi code và refresh token. |
| JWKS refresh success/unknown-kid rate | Khả năng lấy và sử dụng signing key tin cậy. |
| Introspection availability/latency | Khả năng xác minh opaque token/status. |
| Refresh failure/reuse detection | Lỗi refresh và dấu hiệu token reuse. |
| Logout/revocation pending age | Thời gian operation logout/revoke chưa được xác nhận. |
| Failover activation/failback duration | Thời gian chuyển vùng và quay lại. |
| Issuer mismatch/invalid audience count | Lỗi cấu hình hoặc tín hiệu trust confusion. |
| Login/step-up completion by client/tenant | Xác định nhóm bị ảnh hưởng. |

Log cần có issuer identifier, client ID, endpoint category, config version, region, correlation ID và error class. Không ghi raw token, code, verifier, secret hoặc cookie.

### 14.1. RTO và RPO

- RTO (Recovery Time Objective): thời gian mục tiêu để khôi phục chức năng sau sự cố.
- RPO (Recovery Point Objective): mức mất dữ liệu/trạng thái có thể chấp nhận, nếu có dữ liệu grant/session/audit cần đồng bộ.

Với OAuth/OIDC, cần xác định RTO riêng cho login, token issuance, introspection và logout/revocation. RPO có thể liên quan đến grant, consent, refresh token family, user mapping và audit. Không chỉ dùng SLA uptime tổng thể của provider để suy ra khả năng phục hồi của ứng dụng.

## 15. Các lỗi vận hành thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Coi mọi endpoint provider là một dependency duy nhất | Không xác định được chức năng nào còn hoạt động. | Lập dependency matrix và health check riêng. |
| Chuyển sang issuer khác khi endpoint lỗi | Có thể nhận token từ authority không được tin cậy. | Failover vùng cùng issuer; migration issuer là quy trình riêng. |
| Tắt signature/audience validation trong outage | Token giả hoặc token dành cho API khác có thể được chấp nhận. | Giữ nguyên validation; fail closed khi thiếu trust material. |
| Không cache JWKS có kiểm soát | JWKS outage gây gián đoạn xác minh token diện rộng. | TTL/refresh/overlap key được thiết kế và diễn tập. |
| Cache JWKS quá lâu không có emergency plan | Khóa đã bị compromise có thể tiếp tục được tin lâu. | Có quy trình key removal và cache invalidation khẩn cấp. |
| Coi introspection timeout là active | Token không xác minh được trạng thái vẫn được chấp nhận. | Cache TTL rõ ràng và fail-closed/approved degradation. |
| Retry token endpoint liên tục | Tạo retry storm và tăng tải khi provider phục hồi. | Backoff, jitter, circuit breaker và rate limit. |
| Retry authorization code exchange mù quáng | Replay code đã tiêu thụ, gây lỗi hoặc cảnh báo. | Xử lý timeout không chắc chắn và tạo transaction mới khi cần. |
| Nhiều tab refresh cùng lúc | Refresh token rotation có thể phát hiện reuse và revoke family. | Serialize/single-flight và atomic update. |
| Logout chỉ phụ thuộc OP endpoint | Người dùng vẫn còn local RP session khi OP lỗi. | Local logout độc lập; thể hiện rõ OP logout chưa hoàn tất. |
| Revoke lỗi nhưng UI báo thành công toàn diện | Người dùng hiểu nhầm token đã bị chặn. | Phân biệt local session ended và revocation pending. |
| Ghép account theo email đơn thuần | Gộp nhầm danh tính hoặc account takeover. | Mapping issuer/subject và xác minh quyền sở hữu. |
| Dual issuer vô thời hạn | Tăng bề mặt trust và khó audit. | Deadline, allowlist, metrics và decommission criteria. |
| Discovery URL do client/user cung cấp | SSRF hoặc trust một issuer tùy ý. | Pin issuer và kiểm soát fetch metadata/JWKS. |
| Thay cấu hình production thủ công không audit | Không tái lập được trạng thái và khó rollback. | Config-as-code/versioning, review và approval. |

## 16. Checklist diễn tập và chuyển đổi

**Trước diễn tập**

- [ ] Có dependency matrix cho authorization, token, JWKS, introspection, UserInfo, revocation và logout.
- [ ] Xác định owner, incident commander, escalation và communication plan.
- [ ] Chọn môi trường, phạm vi traffic và điều kiện dừng.
- [ ] Có baseline latency/error rate, RTO/RPO và SLO.
- [ ] Kiểm tra dashboard, log redaction, alert và rollback config.

**Trong outage**

- [ ] Phân loại endpoint/region/issuer bị ảnh hưởng.
- [ ] Kiểm tra DNS, TLS, metadata, JWKS và clock trước khi kết luận.
- [ ] Giữ nguyên signature, issuer, audience, expiry và authorization checks.
- [ ] Áp dụng timeout, backoff, jitter, circuit breaker và refresh single-flight.
- [ ] Chỉ failover đến vùng cùng issuer đã được phê duyệt.
- [ ] Ghi rõ local logout, OP logout và revocation có trạng thái nào.

**Khi migration provider**

- [ ] Inventory client, redirect URI, scopes, grants, keys, sessions, tenants và RS.
- [ ] Xác minh metadata, issuer, JWKS, TLS và signing algorithms mới.
- [ ] Có mapping (iss, sub) và account-linking đã xác minh.
- [ ] Không ghép user chỉ bằng email.
- [ ] Kiểm thử client registration, PKCE, nonce, audience, consent, refresh và logout.
- [ ] Dual issuer có allowlist, mapping riêng, deadline và decommission criteria.
- [ ] Có pilot, canary, rollback và support plan.

**Sau diễn tập/migration**

- [ ] Đối soát login, token issuance, refresh, introspection, logout và revocation.
- [ ] Xử lý operation pending và event bị trễ.
- [ ] Xác nhận không còn traffic issuer/grant cũ trước khi decommission.
- [ ] Lưu timeline, config version, kết quả test và action items.
- [ ] Cập nhật runbook, owner và lịch diễn tập tiếp theo.

## 17. Kết luận

Provider outage phải được xử lý theo từng endpoint và từng loại token. JWT có thể tiếp tục được xác minh offline bằng JWKS đã cache khi khóa vẫn được tin cậy và token còn hạn; opaque token phụ thuộc introspection; login mới và refresh vẫn cần các endpoint tương ứng. Khi dependency không thể xác minh token hoặc trạng thái theo policy, không được bỏ qua kiểm tra chữ ký, issuer, audience, thời hạn hay authorization.

Failover vùng chỉ phù hợp khi vùng dự phòng thuộc cùng issuer/trust domain và đã được kiểm chứng. Chuyển sang provider/issuer mới là migration danh tính và trust: cần mapping (iss, sub), client registration, redirect URI, signing keys, scopes, consent, sessions và kế hoạch dual trust có thời hạn. Hãy diễn tập outage, retry, JWKS/introspection failure, refresh concurrency và migration trong môi trường kiểm soát; đo RTO/RPO, giữ audit và xác nhận từng chức năng phục hồi trước khi kết thúc sự cố.
