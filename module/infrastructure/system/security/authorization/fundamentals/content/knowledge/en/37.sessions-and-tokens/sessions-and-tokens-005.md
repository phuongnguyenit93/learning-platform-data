# Token expiry: Thời hạn token và hiệu lực phân quyền

## 1. Vì sao token cần thời hạn?

Token là thông tin xác thực mà client gửi đến server để chứng minh hoặc tra cứu một phiên, danh tính hay quyền truy cập. Trong ứng dụng web và API, **access token** thường được cấp sau khi đăng nhập; một số hệ thống sử dụng **refresh token** để lấy access token mới mà không yêu cầu đăng nhập mỗi lần.

Nếu token có thể sử dụng vô thời hạn, người đánh cắp token có thể tiếp tục truy cập lâu dài. Ngay cả khi không bị lộ, một token mang role cũ có thể khiến API cấp quyền sai sau khi người dùng bị thu hồi quyền hoặc rời khỏi tenant.

**Token expiry** là cơ chế đặt giới hạn thời gian token được chấp nhận. Tuy nhiên, token chưa hết hạn chỉ chứng minh rằng credential còn hợp lệ theo quy tắc xác thực. Nó **không đồng nghĩa** người dùng vẫn được phép thực hiện mọi hành động được mô tả trong token.

Ví dụ:

~~~text
09:00  An đăng nhập với role REPORT_ADMIN ở tenant Acme.
       Access token hết hạn lúc 09:15.
09:05  Quản trị viên thu hồi role REPORT_ADMIN của An.
09:06  An gọi POST /reports/13/export với token còn hạn.
09:15  Token hết hạn dù An vẫn có thể duy trì một phiên đăng nhập khác.
~~~

Nếu API chỉ kiểm tra chữ ký và thời hạn token rồi tin role đã được nhúng lúc 09:00, thao tác lúc 09:06 có thể vẫn được phép. Với chính sách đòi thu hồi quyền tức thời, đây là lỗi phân quyền.

Bài thuộc chương **Session và token** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`, tập trung vào việc phối hợp kiểm tra thời hạn với mô hình **chủ thể – hành động – tài nguyên – ngữ cảnh**, RBAC, ABAC, ACL cấp đối tượng, tenant, chính sách server, kiểm toán và kiểm thử truy cập trái phép.

Mục tiêu học tập:

- Hiểu ý nghĩa `exp`, `nbf`, `iat`, đơn vị thời gian và clock skew.
- Phân biệt thời hạn access token, refresh token, session, quyền nghiệp vụ và step-up.
- Kiểm tra token đúng cách tại server, bao gồm signature, issuer, audience và mục đích.
- Thiết kế revocation, rotation, refresh và kiểm soát token cũ sau khi role/ACL đổi.
- Trả phản hồi xác thực/phân quyền phù hợp, kiểm toán và kiểm thử các trường hợp biên.

## 2. Các thời hạn trong hệ thống không giống nhau

| Đối tượng | Ý nghĩa thời hạn | Sau khi hết hạn |
| --- | --- | --- |
| Access token | Mốc kết thúc sử dụng token để gọi protected API | Resource server từ chối credential |
| Refresh token | Mốc kết thúc sử dụng để xin token truy cập mới | Authorization server từ chối refresh |
| Session | Giới hạn tồn tại của trạng thái đăng nhập | Session không còn hợp lệ dù cookie còn trên máy |
| Role/grant tạm thời | Mốc quyền nghiệp vụ hết hiệu lực | Quyết định authorization không được dựa vào quyền đó nữa |
| Step-up authentication | Thời gian tin cậy của lần xác minh tăng cường | Hành động nhạy cảm có thể yêu cầu xác minh lại |
| Signed download URL | Thời gian một URL có chữ ký được object store/CDN chấp nhận | Link không thể dùng để tải tệp |
| Authorization decision cache | Thời gian được dùng lại quyết định ALLOW/DENY | Cần đánh giá lại; cũng phải hết hiệu lực sớm khi dữ kiện quyền đổi |

**Expiration** là hết hạn theo thời gian. **Revocation** là vô hiệu hóa trước thời hạn, ví dụ sau logout hoặc phát hiện token bị lộ. **Rotation** là thay token cũ bằng token mới theo quy tắc, thường áp dụng với refresh token. **Reevaluation** là đánh giá lại quyền sau khi role, membership, ACL hoặc policy đổi.

Không được kết luận quyền vẫn còn chỉ vì token chưa hết hạn. Authentication trả lời *ai đang gửi yêu cầu*; authorization trả lời *chủ thể đó có được thao tác trên tài nguyên này trong ngữ cảnh hiện tại không*.

## 3. JWT và opaque token

Hai kiểu triển khai thường gặp:

- **JWT có chữ ký:** chứa các claims mà resource server có thể kiểm tra chữ ký và thời gian theo cấu hình tin cậy. JWT được ký thông thường không mã hóa payload; người cầm token có thể đọc claims.
- **Opaque/reference token:** một chuỗi khó đoán; resource server hỏi session store hoặc introspection endpoint để biết token còn active, subject, expiry và phạm vi thích hợp.

| Tiêu chí | JWT access token | Opaque token |
| --- | --- | --- |
| Kiểm tra expiry | Claim `exp` sau khi xác minh token | Trạng thái expiry từ nguồn có thẩm quyền |
| Xác minh offline | Có thể thực hiện nếu có khóa và cấu hình phù hợp | Thường cần tra cứu hoặc cache introspection |
| Thu hồi trước expiry | Cần revocation list, session/revision check hoặc thời hạn ngắn | Có thể cập nhật active state tập trung |
| Rủi ro | Tin claims vai trò cũ; sai issuer/audience; key rotation | Cache `active=true` stale hoặc không kiểm tra nguồn mới |
| Kiểm soát chung | Xác thực credential, kiểm tra thời gian và authorization hiện hành | Tương tự |

Không lưu mật khẩu, access token khác, nội dung tài liệu hoặc dữ liệu cá nhân không cần thiết trong JWT payload. Bất kể kiểu token nào, server phải ra quyết định theo policy của mình, không giao quyền quyết định cho JavaScript chạy trong browser.

## 4. Ý nghĩa của `exp`, `nbf` và `iat`

Trong JWT, NumericDate là số giây kể từ Unix epoch theo UTC; giá trị có thể chứa phần lẻ theo đặc tả. JavaScript `Date.now()` lại trả **mili giây**, nên phải chia 1000 khi so sánh.

| Claim | Ý nghĩa | Quy tắc kiểm tra |
| --- | --- | --- |
| `exp` – Expiration Time | Mốc không còn chấp nhận token | Token hết hạn khi `now >= exp` |
| `nbf` – Not Before | Mốc token bắt đầu được phép dùng | Không chấp nhận trước `nbf` |
| `iat` – Issued At | Thời điểm phát hành | Giúp kiểm tra tuổi token và các policy dựa trên thời gian phát hành |

Với access token của hệ thống này, có thể đặt quy định bắt buộc phải có `exp` hợp lệ, dù chuẩn JWT nói chung không bắt buộc mọi token phải chứa `exp`. Không chấp nhận token thiếu `exp` khi token profile yêu cầu nó.

~~~text
now = currentServerTimeInUnixSeconds()

valid_expiry = exp exists AND now < exp
valid_not_before = nbf absent OR now >= nbf

token_time_valid = valid_expiry AND valid_not_before
~~~

Ví dụ claims minh họa:

~~~json
{
  "iss": "https://id.example.test",
  "sub": "user-17",
  "aud": "reports-api",
  "iat": 1795856400,
  "nbf": 1795856400,
  "exp": 1795857300,
  "jti": "token-901",
  "tenant": "tenant-acme",
  "scope": "report.read report.export"
}
~~~

`iss` là issuer, `aud` là audience mà token dành cho, `sub` là subject, `jti` là ID token nếu được phát hành. Số thời gian trong ví dụ chỉ để minh họa định dạng. Claim `scope` được ký không tự bảo đảm quyền role hoặc ACL chưa bị thu hồi kể từ lúc token được phát.

**Lưu ý:** không dùng `iat` thay `exp`. Có `iat` không có nghĩa token sẽ tự hết hạn sau một khoảng mà client tự tính; nếu có giới hạn tuổi token bổ sung, đó phải là policy phía server và được kiểm tra nhất quán.

## 5. Clock skew và leeway

Đồng hồ của issuer, gateway và resource server có thể lệch nhau. Một số thư viện xác thực cho phép **leeway** (dung sai thời gian) nhỏ khi xét `exp` và `nbf`. Ví dụ dung sai 20 giây có thể khiến một token được chấp nhận ngắn hơn hoặc lâu hơn mốc tuyệt đối, tùy kiểm tra.

Lựa chọn leeway nên dựa trên chênh lệch đồng hồ đã đo và mức rủi ro:

1. Đồng bộ đồng hồ giữa các máy chủ và dịch vụ xác thực.
2. Dùng Unix time UTC do **server** lấy, không tin `clientTime` từ request.
3. Cấu hình cùng nguyên tắc ở gateway, API và worker liên quan.
4. Chọn dung sai nhỏ và kiểm thử mốc đúng `exp`, trước/sau `nbf`.
5. Không dùng leeway quá lớn như một cách “gia hạn” token khi client refresh lỗi.

Nếu ứng dụng yêu cầu chặn ngay khi role bị thu hồi, không thể dùng clock leeway của `exp` để thay thế kiểm tra revocation.

## 6. Kiểm tra token không chỉ kiểm tra thời gian

Một JWT chưa hết hạn vẫn phải bị từ chối nếu chữ ký không hợp lệ, issuer không tin cậy hoặc audience dành cho một API khác. Resource server phải kiểm tra:

- **Signature:** verify bằng thư viện đã được kiểm chứng; không chỉ `decode` payload.
- **Algorithm/key:** allowlist thuật toán và chọn khóa từ issuer/JWKS tin cậy; không cho token tự chỉ định khóa hoặc URL tùy ý.
- **Issuer (`iss`):** đúng hệ thống phát hành đã cấu hình.
- **Audience (`aud`):** đúng API nhận token; tránh dùng token của dịch vụ A gọi dịch vụ B.
- **Token purpose/type:** access token dành cho API, không chấp nhận ID token hoặc refresh token làm access token.
- **`exp`/`nbf`:** thời hạn và thời điểm bắt đầu có hiệu lực, với dung sai cho phép.
- **Session/revocation:** token hoặc phiên đã bị thu hồi chưa, theo yêu cầu của hệ thống.
- **Subject/tenant/action/resource:** xác minh phạm vi quyền thực tế trước khi cấp quyền nghiệp vụ.

~~~mermaid
flowchart TD
  A[Client gọi API với credential] --> B[Kiểm tra signature type issuer audience]
  B --> C{Credential hợp lệ?}
  C -- Không --> X[401]
  C -- Có --> D{exp và nbf hợp lệ?}
  D -- Không --> X
  D -- Có --> E[Kiểm tra session hoặc revocation nếu cần]
  E --> F{Phiên còn hợp lệ?}
  F -- Không --> X
  F -- Có --> G[Xác minh subject tenant và resource]
  G --> H[Policy đánh giá action]
  H --> I{ALLOW DENY ERROR}
  I -- ALLOW --> J[Thực thi hành động được phép]
  I -- DENY --> K[403 hoặc 404 theo policy]
  I -- ERROR --> L[Fail closed và lỗi dịch vụ]
~~~

Kiểm tra ở **Policy Enforcement Point (PEP)** phía server, không dựa vào việc client tự nhận biết expired token. Policy Decision Point (PDP) và nguồn thuộc tính quyền phải đáp ứng mức nhất quán mà hành động yêu cầu.

## 7. Token còn hạn nhưng role đã bị thu hồi

Giả sử An có access token chứa `roles:["REPORT_ADMIN"]` phát trước khi admin thu hồi role. Chữ ký vẫn đúng và `exp` vẫn trong tương lai. Nếu API dùng nguyên claim đó để cho phép export, nó có thể tạo cửa sổ cấp quyền sai.

Các cách xử lý:

| Phương án | Cơ chế | Giới hạn |
| --- | --- | --- |
| Access token sống ngắn | Role cũ mất hiệu lực khi token hết hạn | Vẫn có cửa sổ tới expiry |
| Tra membership/role có thẩm quyền | PDP lấy quyền hiện hành trong tenant | Phải xử lý lỗi/độ trễ nguồn |
| `authz_revision` hoặc epoch | So version phiên/token với version hiện tại | Version phải đủ mới; cache version cũ vẫn gây lỗi |
| Token/session revocation | Đánh dấu credential không còn active | Mọi node/API phải thực thi nhất quán |
| Token introspection | Resource server tra trạng thái token | Cache introspection có thể giữ active cũ |
| Versioned decision cache | Cache ALLOW theo user, tenant, resource, policy revision | Mất an toàn nếu bỏ dependency như ACL hoặc policy |

Không có một chiến lược phù hợp mọi action. Ví dụ, giao diện ít nhạy cảm có thể chấp nhận độ trễ quyền ngắn đã được xác định. Với thao tác cấp admin, chuyển tiền, xóa hồ sơ hoặc export dữ liệu nhạy cảm, thường cần kiểm tra quyền **đủ mới tại thời điểm commit**, không chỉ ở lúc nhận request.

Chiều ngược lại cũng quan trọng: khi được **cấp thêm role**, access token cũ không tự xuất hiện claim mới. Nếu API chỉ dựa vào claims, người dùng có thể phải lấy token mới trước khi quyền mới có hiệu lực. Cần xác định rõ cả độ trễ cấp quyền lẫn độ trễ thu hồi.

## 8. Authorization theo tenant, tài nguyên và ngữ cảnh

Token hợp lệ cho tenant Acme không cấp quyền đọc mọi tài liệu trong Acme và không cho phép truy cập tài liệu Beta. Các quyết định còn phụ thuộc RBAC, ABAC và quyền cấp đối tượng:

~~~text
allow(subject, action, document, context) =
    validAccessToken(context.token)
    AND activeMember(subject, document.tenant_id)
    AND tenantAllowedByTokenAndSession(context, document.tenant_id)
    AND roleAllows(subject, action)
    AND subject.clearance >= document.classification
    AND (
      document.owner_id == subject.id
      OR document.visibility == "TENANT"
      OR hasObjectGrant(subject, document, action)
    )
~~~

Ở ví dụ này, `tenant` do client gửi chỉ là yêu cầu chọn phạm vi; server phải xác minh membership hiện hành và tenant thực của tài nguyên. Thời hạn token không thay thế kiểm tra ACL, chủ sở hữu hoặc classification.

Với tài nguyên cần che giấu sự tồn tại, khi người dùng không có quyền biết document, API có thể trả 404 chung thay vì tiết lộ tên tenant/owner. Trường hợp đã xác thực nhưng thiếu quyền hành động có thể trả 403 theo chính sách tiết lộ.

## 9. Cache không được dùng để vượt qua expiry

Có thể cache kết quả xác thực hoặc quyết định `ALLOW/DENY` để giảm độ trễ. Nhưng cached `ALLOW` không được cho phép xử lý request bằng access token đã hết hạn.

Ví dụ:

~~~text
09:10  Token còn hạn đến 09:15; cache ALLOW TTL=30 phút.
09:16  API lấy ALLOW từ cache rồi bỏ qua kiểm tra token.
       => Lỗi: token đã hết hạn nhưng yêu cầu vẫn thành công.
~~~

PEP phải xác thực credential hợp lệ **trước khi sử dụng** kết quả authorization được cache. TTL cho một entry có thể bị chặn bởi mốc sớm nhất:

~~~text
cache_ttl <= min(
  access_token_expiry - now,
  session_expiry - now,
  authorization_freshness_deadline - now,
  max_configured_cache_ttl
)
~~~

Đây chỉ là giới hạn **thời gian**. Nếu role, ACL, membership hoặc policy đổi trước expiry, cần invalidation/revision hoặc truy vấn lại nguồn quyền đáng tin cậy. Một key cho decision cache phải biểu diễn đủ subject, action, resource, tenant, các revision quyền và context ảnh hưởng quyết định.

Đặc biệt với action nhạy cảm, khi nguồn revision/PDP không khả dụng, không được quay về dùng `ALLOW` cũ không còn đảm bảo tính đúng đắn.

## 10. Access token và refresh token có mục đích riêng

Access token dùng để gọi **resource API**. Refresh token dùng để yêu cầu **authorization server** cấp credential mới sau khi access token đã hết hạn hoặc sắp hết hạn.

~~~mermaid
sequenceDiagram
  participant C as Client
  participant AS as Authorization Server
  participant API as Resource API
  C->>AS: Đăng nhập
  AS-->>C: Access token + refresh token
  C->>API: Gửi access token
  API-->>C: Response khi xác thực và phân quyền thành công
  Note over C: Access token hết hạn
  C->>API: Gửi access token cũ
  API-->>C: 401 invalid_token
  C->>AS: Gửi refresh token còn hiệu lực
  AS->>AS: Kiểm tra session expiry revoked rotation
  AS-->>C: Token mới nếu được phép
  C->>API: Gọi lại theo policy
~~~

Không gửi refresh token tới API tài nguyên để thay access token. Refresh token không chứng minh user có quyền đọc/sửa/xóa tài nguyên. Nó chỉ có thể cho phép cấp access token mới sau khi auth server kiểm tra trạng thái.

Các khoảng thời gian cấu hình phụ thuộc rủi ro:

| Credential | Định hướng |
| --- | --- |
| Access token | Thường ngắn hạn để giảm cửa sổ lộ token |
| Refresh token | Có giới hạn sống và cơ chế thu hồi/rotation |
| Session idle timeout | Chấm dứt khi không có hoạt động hợp lệ một khoảng |
| Session absolute timeout | Kết thúc khi phiên đạt tuổi tối đa dù vẫn hoạt động |
| Step-up evidence | Hiệu lực rất giới hạn hoặc gắn cụ thể giao dịch |

Các khoảng như “vài phút” hay “vài ngày” chỉ là ví dụ định hướng, **không phải chuẩn cố định** cho mọi ứng dụng. Tổ chức phải định nghĩa chính sách riêng theo yêu cầu rủi ro và loại client.

## 11. Refresh token rotation và chống phát lại

Với **refresh token rotation**, khi dùng refresh token thành công, auth server phát token mới và vô hiệu hóa token vừa dùng:

~~~text
RT-1 ACTIVE
  -> refresh thành công
  -> RT-1 USED, RT-2 ACTIVE

RT-1 được gửi lại
  -> từ chối, đánh giá reuse/replay theo policy
~~~

Cần bảo đảm:

1. Kiểm tra expiry và trạng thái revocation của refresh token trước khi cấp token mới.
2. Liên kết refresh token với client/session và token family nếu dùng rotation.
3. Chuyển token cũ thành `USED` và tạo token mới trong thao tác **nguyên tử**.
4. Xử lý hai request refresh đồng thời: không phát hai successor active không kiểm soát.
5. Có chính sách phát hiện reuse, thu hồi family/phiên khi cần, cảnh báo và yêu cầu đăng nhập lại.
6. Không ghi raw refresh token vào log, URL, telemetry hoặc exception.

Một race hợp lệ dễ gặp: hai API request đồng thời nhận 401 và mỗi request cố refresh bằng RT-1. Client nên dùng **single-flight refresh**, để chỉ một request tiến hành refresh và các request còn lại chờ kết quả. Server vẫn cần kiểm tra atomic và phân biệt retry/race với replay theo thiết kế của mình. Không mở cửa chấp nhận vô hạn RT-1 để “giảm lỗi”.

Refresh token **cũng có expiry**; rotation không tự đảm bảo một token family có thể sống vô hạn. Tùy policy, có thể giới hạn tuổi tuyệt đối của phiên/refresh family ngay cả khi token được thay liên tục.

## 12. Session expiry: idle timeout, absolute timeout và logout

Trong mô hình session cookie, browser có thể lưu một ID nhưng trạng thái phiên ở server. Cookie còn trong browser không chứng minh session còn hiệu lực.

- **Idle timeout:** phiên hết hạn sau một thời gian không có hoạt động được hệ thống xem là hợp lệ.
- **Absolute timeout:** phiên hết hạn khi đạt tuổi tối đa, bất kể có hoạt động.
- **Revocation/logout:** trạng thái server bị vô hiệu trước mốc expiry.

Khi có cả idle và absolute timeout, session kết thúc tại mốc đến trước. Không nên tự kéo dài phiên vô hạn do polling/background request nếu chính sách không cho phép.

Đối với cookie phiên, cần cấu hình HTTPS, `Secure`, `HttpOnly`, `SameSite` phù hợp và biện pháp chống CSRF cho luồng dùng cookie. Cookie `Max-Age`/`Expires` là thông tin hạn lưu trong browser; server vẫn phải kiểm tra expiry/session state của chính mình.

Logout nên vô hiệu phiên hoặc refresh token tại nguồn có thẩm quyền. Chỉ xóa token phía browser không thu hồi access token đã bị sao chép. Một signed JWT đã phát hành có thể tiếp tục được chấp nhận đến `exp` nếu resource server không có revocation hoặc state/version check khác.

## 13. Step-up authentication có thời hạn riêng

Một phiên đăng nhập hợp lệ có thể chưa đủ cho hành động rủi ro cao như đổi người nhận tiền, phê duyệt thanh toán hoặc tắt MFA. Policy có thể yêu cầu **xác thực tăng cường** (step-up) vừa được hoàn tất.

~~~text
canApprovePayment(subject, payment, context) =
    accessTokenValid(context.token)
    AND roleAllows(subject, "payment.approve")
    AND tenantAndLimitAllow(subject, payment)
    AND context.stepUpVerified
    AND context.now - context.stepUpAt <= allowedStepUpAge
    AND approvalMatchesCurrentPaymentVersion(payment)
~~~

`stepUpAt` phải là timestamp được xác minh từ hệ thống tin cậy, không lấy từ body của client. `iat` của một access token mới không tự chứng minh người dùng vừa qua MFA: token có thể được cấp bằng refresh trong nền.

Khi cần mức bảo vệ cao, step-up hoặc transaction confirmation nên gắn với chủ thể, phiên, action và **digest của giao dịch**. Nếu người nhận hoặc số tiền thay đổi, sự xác nhận cũ không đủ. Step-up không thay thế kiểm tra authorization RBAC/ABAC/ACL.

## 14. Signed URL và link chia sẻ cũng có expiry

Một API có thể cấp signed download URL để client tải dữ liệu trực tiếp từ object storage/CDN. Signed URL là một dạng **bearer capability**: người có URL có thể sử dụng nếu đáp ứng điều kiện chữ ký và thời hạn.

~~~text
09:00  User có quyền và nhận URL tải file hết hạn 09:10.
09:02  User bị thu hồi quyền đọc.
09:03  URL vẫn có thể dùng tại object store nếu không có revocation.
~~~

Access token của user hết hạn hoặc role bị thu hồi không tự làm signed URL ngừng hoạt động. Nếu yêu cầu chặn ngay, cần thiết kế cơ chế reauthorization ở đường tải, proxy qua server, reference có khả năng revoke hoặc chấp nhận một cửa sổ rủi ro đã được quy định.

Giới hạn signed URL theo phương thức, đối tượng, scope, thời gian, điều kiện cần thiết và không ghi nguyên query string có chữ ký vào log: URL chính là một credential có thể bị phát lại.

## 15. HTTP response khi token hết hạn

Trong API dùng Bearer authentication, cách phản hồi nên phân biệt:

| Trường hợp | Mã phù hợp | Lý do |
| --- | --- | --- |
| Thiếu token hoặc token đã hết hạn | **401 Unauthorized** | Credential không hợp lệ |
| Chữ ký, issuer hoặc audience sai | **401 Unauthorized** | Không thể xác thực credential |
| Token hợp lệ nhưng thiếu permission cho action | **403 Forbidden** | Chủ thể đã xác thực nhưng bị policy từ chối |
| Subject không được biết tài nguyên tồn tại | **404 Not Found** khi policy yêu cầu | Che giấu tài nguyên |
| Introspection/PDP bắt buộc lỗi hoặc timeout | **503/5xx phù hợp** | Không thể đưa ra quyết định đáng tin cậy, phải fail closed |

Với Bearer scheme, 401 nên có challenge `WWW-Authenticate: Bearer` phù hợp; có thể cung cấp `error="invalid_token"` theo hợp đồng áp dụng.

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/authentication-required",
  "title": "Authentication required",
  "status": 401,
  "code": "AUTHENTICATION_REQUIRED",
  "detail": "Phiên xác thực không còn hợp lệ.",
  "requestId": "req-ff20"
}
~~~

Không trả 200 với `"tokenExpired": true` trong body cho một protected API đã thất bại. Không tiết lộ raw token, key ID bí mật, stack trace hoặc policy nội bộ.

Một client có refresh credential có thể thử refresh theo giới hạn rồi gọi lại request. Với request làm thay đổi dữ liệu, nếu response bị mất sau khi server xử lý, retry cần **idempotency** hoặc xác minh kết quả để tránh side effect trùng.

## 16. Thực thi kiểm tra ở server

Không tự viết thuật toán ký hoặc xác minh JWT. Hãy dùng thư viện tin cậy và cấu hình rõ token profile. Đoạn TypeScript sau là **pseudocode** giải thích thứ tự xử lý, không gắn với API của một thư viện JWT cụ thể:

~~~ts
async function readReport(
  bearerToken: string,
  reportId: string,
  requestedTenantId: string
) {
  // Verify chữ ký, alg, issuer, audience, type, exp, nbf.
  const claims = await jwtVerifier.verifyAccessToken(bearerToken, {
    issuer: "https://id.example.test",
    audience: "reports-api",
    allowedAlgorithms: ["RS256"],
    requireExpiration: true,
    clockToleranceSeconds: 20
  });

  // Dữ kiện xác thực/phân quyền hiện hành phải đến từ server.
  const auth = await authzSource.readCurrentContext({
    subjectId: claims.sub,
    tokenId: claims.jti,
    requestedTenantId
  });

  if (auth.kind === "UNAVAILABLE") {
    throw publicError(503, "AUTHORIZATION_UNAVAILABLE");
  }
  if (!auth.sessionActive) {
    throw publicError(401, "AUTHENTICATION_REQUIRED");
  }
  if (!auth.tenantMembershipActive) {
    throw publicError(403, "ACCESS_DENIED");
  }

  const report = await reports.findInTenant(
    reportId, auth.verifiedTenantId
  );
  if (!report) {
    throw publicError(404, "RESOURCE_NOT_FOUND");
  }

  const decision = await policy.authorize({
    subject: auth.subject,
    action: "report.read",
    resource: report,
    context: auth
  });

  if (decision.kind === "ERROR") {
    throw publicError(503, "AUTHORIZATION_UNAVAILABLE");
  }
  if (decision.kind !== "ALLOW") {
    throw publicError(404, "RESOURCE_NOT_FOUND");
    // Giả sử chính sách che giấu sự tồn tại của report.
  }

  return reports.toAuthorizedResponse(report, auth);
}
~~~

Đây là minh họa; `jwtVerifier.verifyAccessToken` phải thật sự xác thực chữ ký, issuer, audience, type và thời gian trước khi trả claims tin cậy. Không chỉ gọi `decode(token)` rồi so `exp`.

Nguồn `authzSource` cũng cần chính sách nhất quán khi quyền thay đổi. Với action làm biến đổi dữ liệu, phải xem xét kiểm tra lại quyền ở thời điểm commit để tránh TOCTOU (time-of-check to time-of-use). Khi membership ở tenant bị thu hồi nhưng login chung còn hợp lệ, đó thường là tình huống **authorization** (403/404), không mặc nhiên là 401.

## 17. Lỗi hệ thống: tránh dùng token hoặc quyền stale để fallback

Phân biệt:

~~~text
INVALID CREDENTIAL:
  exp hết hạn, signature sai, token revoked -> 401

DENY AUTHORIZATION:
  token hợp lệ, role/ACL/tenant không cho phép -> 403/404

ERROR/INDETERMINATE:
  không thể xác minh session, policy, revocation bắt buộc
  -> fail closed, phản hồi lỗi dịch vụ phù hợp
~~~

Nếu introspection endpoint không khả dụng, không tự nhận token `active=true` dựa trên bản cache đã quá giới hạn tin cậy. Nếu PDP timeout, không chấp nhận một `ALLOW` cũ khi hành động yêu cầu quyền hiện hành. Không cache lỗi `ERROR` như một `DENY` có TTL dài khiến hệ thống tiếp tục từ chối sau khi dịch vụ phục hồi.

Trong hệ thống có degraded mode, phạm vi action, thời gian dữ kiện được phép cũ và rủi ro phải được quy định rõ. Các hành động nhạy cảm không được tự chuyển sang fail open.

## 18. Key rotation và token expiry

Khi JWT được ký bằng khóa, hệ thống cần cơ chế **key rotation**. Đây là sự kiện khác token expiry:

- Token chưa hết hạn nhưng được ký bằng khóa đã thu hồi do lộ bí mật có thể phải bị từ chối ngay.
- Khi luân chuyển khóa bình thường, issuer có thể giữ khóa cũ trong khoảng thích hợp để verify token đã phát, theo chính sách bảo mật.
- Resource server cache JWKS phải quản lý vòng đời khóa và xác thực nguồn lấy key.
- Không tải khóa từ URL do token header cung cấp hoặc tin mọi thuật toán mà header khai báo.

Đừng “sửa lỗi expired token” bằng cách tắt verify signature hoặc bỏ `exp`. Nếu xảy ra sự cố khóa ký, cần quy trình thu hồi, phát hành lại và giám sát những phiên chịu ảnh hưởng.

## 19. Audit vòng đời token mà không lưu credential

Các sự kiện hữu ích gồm:

- `token.issued` với loại token, subject reference, client, `issued_at`, `expires_at`, session reference.
- `token.refresh_succeeded`, `token.refresh_denied` và `token.reuse_detected` với reason code nội bộ.
- `token.revoked` hoặc `session.revoked` với actor, target reference và thời điểm.
- `authz.membership_changed` với tenant, role, revision trước–sau, người thay đổi.
- `authorization.decision` với subject, action, resource, tenant, policy version, result và request ID.

**Không log** raw access token, refresh token, session cookie, OTP, private key hoặc signed URL đầy đủ. Có thể dùng ID/fingerprint được kiểm soát để tương quan event. Hạn chế người đọc audit và đặt retention phù hợp.

Ví dụ metrics:

~~~text
access_token_rejected_total{reason="expired"} 104
refresh_token_requests_total{outcome="success"} 83
refresh_token_requests_total{outcome="replay_detected"} 2
authorization_denied_total{reason_group="role_revoked"} 9
~~~

Không dùng raw user ID hoặc token ID làm metric label vì có thể tiết lộ dữ liệu và gây cardinality rất lớn.

## 20. Kiểm thử expiry và phân quyền

Để test chính xác, dùng **controlled clock** và token test được ký bằng khóa hợp lệ. Tạo fixture hai tenant Acme/Beta, An có role ADMIN ở Acme, Bình chỉ có VIEWER, một tài liệu có ACL riêng, cùng mock PIP/PDP có thể bị timeout hoặc thay quyền giữa request.

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Token có `now < nbf` | Bị từ chối trước thời điểm cho phép |
| Token có `now < exp`, chữ ký và claims đúng | Qua xác thực, vẫn phải kiểm tra quyền trên resource |
| `now == exp` | Hết hạn theo quy tắc chuẩn; nếu cấu hình leeway thì kiểm tra đúng dung sai |
| `now > exp` vượt leeway | 401, không có side effect |
| Token thiếu `exp` khi profile yêu cầu | Bị từ chối |
| `exp` sai kiểu hoặc nhầm mili giây | Bị từ chối theo validation của profile |
| Sai chữ ký, issuer, audience hoặc token type | 401 dù token chưa hết hạn |
| JWT có role admin cũ nhưng role đã bị thu hồi | Không thực thi hành động admin theo yêu cầu thu hồi |
| User thuộc Acme gửi ID tài nguyên của Beta | Không vượt tenant; không lộ metadata Beta |
| Access token hết hạn nhưng refresh còn hạn | API trả 401; refresh chỉ qua auth server |
| Refresh token đã hết hạn hoặc revoked | Không cấp token mới |
| Refresh token bị dùng lại sau rotation | Reuse bị xử lý theo policy |
| Hai refresh đồng thời | Rotation atomic, không tạo hai successor active trái quy tắc |
| Session idle hoặc absolute timeout | Session không còn hợp lệ dù cookie còn |
| Logout rồi dùng lại token cũ | Xử lý đúng cơ chế revocation đã thiết kế |
| Token hợp lệ nhưng ACL/clearance không đạt | DENY theo policy; không lộ tài nguyên |
| Cache ALLOW còn sống sau `exp` | Không được chấp nhận token hết hạn |
| PDP bắt buộc timeout | Không thực thi; lỗi an toàn, không fail open |
| Step-up bằng chứng hết hạn | Yêu cầu xác minh tăng cường lại |
| Role bị thu hồi khi transaction đang chạy | Kiểm tra quyền ở điểm commit theo chính sách |
| Signed URL còn hạn sau khi role bị thu hồi | Hành vi đúng mô hình thu hồi capability đã quy định |

Các bất biến để tự động hóa:

~~~text
assert accepted_token_implies_verified_signature_issuer_audience_type
assert accepted_token_implies_time_claims_valid_under_configured_policy
assert expired_access_token_cannot_authorize_protected_action
assert authorization_allow_requires_current_subject_action_resource_context
assert refresh_rotation_has_at_most_one_active_successor_per_use
assert cross_tenant_access_requires_verified_membership
assert denied_sensitive_action_has_no_business_side_effect
~~~

Không chỉ unit test `exp`; cần integration test API thật, cache, đồng hồ các node, concurrent refresh và quyền bị thu hồi. Test mốc thời gian phải sử dụng cùng cấu hình leeway như production.

## 21. Bài tập thực hành và checklist

**Đề bài:** Xây `GET /reports/{id}` và `POST /reports/{id}/export` cho tenant Acme/Beta. `REPORT_VIEWER` được đọc; `REPORT_ADMIN` được đọc và export. Báo cáo có thể có ACL/clearance. Access token có `exp`, `iss`, `aud` và `sub`. Session và refresh token có expiry riêng.

Yêu cầu thực hành:

1. Thiết kế middleware xác minh token ở server, gồm signature, alg, issuer, audience, token type, `exp` và `nbf`.
2. Viết hàm `authorize(subject, action, resource, context)` kiểm tra role, tenant, clearance, ACL hiện hành.
3. Dùng revision hoặc introspection để xử lý JWT mang role cũ sau khi thu hồi quyền; nêu rõ yêu cầu nhất quán.
4. Thiết kế refresh rotation nguyên tử, client single-flight và chính sách phát hiện replay.
5. Kiểm tra expiry và revocation trước khi dùng cached ALLOW; giới hạn hiệu lực signed URL, session, step-up.
6. Định nghĩa HTTP 401/403/404/503 và audit event không chứa credential.
7. Kiểm thử timestamp biên, sai issuer/audience, role bị thu hồi, cross-tenant, concurrency và lỗi PDP.

**Checklist trước khi triển khai:**

- Mọi protected endpoint có xác thực token trước khi dùng quyền cache không?
- `exp` có được yêu cầu đúng kiểu, so theo giây và theo đồng hồ server?
- Clock tolerance có được giới hạn, đo đạc và kiểm thử?
- Access token, ID token, refresh token có được tách mục đích?
- Token còn hạn nhưng role/ACL/tenant đổi có được đánh giá lại theo policy?
- Session/logout và token revocation có hiệu lực trên mọi API cần thiết?
- Refresh rotation có chống replay và xử lý hai request đồng thời?
- HTTP response và client refresh có tránh vòng lặp hoặc retry gây side effect?
- Log có đủ thời điểm phát hành/hết hạn mà không lưu token thô?
- Hành động nhạy cảm có kiểm tra lại quyền tại thời điểm commit không?

**Ghi nhớ:** `exp` giới hạn thời điểm chấp nhận token; nó không chứng minh quyền nghiệp vụ còn hiệu lực. Một yêu cầu an toàn phải **xác thực token và thời gian tại server**, rồi **phân quyền trên subject–action–resource–context** với role, membership, tenant và ACL đủ mới. Access token, refresh token, session, step-up và cache có vòng đời riêng; expiry cần phối hợp với revocation, rotation, kiểm toán và kiểm thử để tránh sử dụng quyền cũ.
