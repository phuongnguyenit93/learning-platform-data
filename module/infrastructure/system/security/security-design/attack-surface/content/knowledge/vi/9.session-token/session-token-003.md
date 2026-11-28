# Session fixation point

Session fixation point là vị trí trong ứng dụng hoặc hạ tầng nơi một session identifier có thể được giữ nguyên, chấp nhận hoặc gắn với danh tính đã xác thực mà không được thay mới đúng cách. Nếu một tác nhân biết hoặc kiểm soát được session ID trước khi người dùng đăng nhập, rồi ứng dụng tiếp tục dùng chính ID đó sau khi xác thực, tác nhân có thể có cơ hội sử dụng cùng phiên đã được nâng quyền.

Trong quản lý session và token attack surface, cần rà soát toàn bộ vòng đời session: tạo phiên trước đăng nhập, đăng nhập, xác thực nhiều yếu tố, chuyển đổi quyền, SSO callback, khôi phục tài khoản, logout và thu hồi. Điểm fixation không chỉ nằm ở trang login. Nó có thể xuất hiện tại middleware, reverse proxy, cookie domain, URL rewriting, session store, callback handler hoặc một API giữ nguyên session ID sau khi trạng thái danh tính thay đổi.

Mục tiêu là bảo đảm session ID được tạo bởi hệ thống bằng nguồn ngẫu nhiên an toàn, không bị người dùng hoặc thành phần không tin cậy lựa chọn, được thay mới khi có thay đổi về mức xác thực hoặc quyền, và phiên cũ không còn được chấp nhận sau khi chuyển trạng thái. Inventory cần ghi nhận nơi session được tạo, truyền, lưu, xoay vòng, thu hồi và các thành phần có thể ảnh hưởng đến những hành vi đó.

## 1. Session fixation là gì?

Session fixation là một dạng lỗi quản lý phiên trong đó ứng dụng chấp nhận tiếp tục sử dụng một session identifier đã tồn tại trước khi người dùng xác thực hoặc trước khi quyền của phiên được nâng lên. Nếu kẻ tấn công biết hoặc khiến nạn nhân sử dụng ID đó, việc nạn nhân đăng nhập có thể gắn danh tính đã xác thực vào phiên mà kẻ tấn công đã biết.

Session ID thường là chuỗi opaque do server tạo để tham chiếu đến trạng thái phiên được lưu ở server hoặc session store. Trình duyệt gửi ID trong cookie hoặc một cơ chế truyền khác; server tra cứu phiên và xác định trạng thái, principal, quyền và thời hạn tương ứng.

Luồng rủi ro ở mức khái niệm:

```mermaid
flowchart TD
    A[Session ID tồn tại trước xác thực] --> B[ID bị lộ hoặc bị áp đặt vào trình duyệt]
    B --> C[Người dùng đăng nhập]
    C --> D[Ứng dụng giữ nguyên ID cũ]
    D --> E[Phiên cũ được gắn với danh tính đã xác thực]
    E --> F[Nguy cơ người khác dùng lại cùng phiên]
```

Điểm quyết định là ứng dụng có thay session ID sau khi xác thực hoặc thay đổi mức quyền hay không. Nếu ID được thay mới đúng cách và phiên cũ bị vô hiệu hóa, việc biết ID trước đăng nhập không đủ để tiếp tục dùng phiên đã xác thực.

### Phân biệt fixation với session hijacking

- **Session fixation:** tác nhân tìm cách khiến người dùng tiếp tục dùng một session ID mà tác nhân đã biết hoặc kiểm soát từ trước; lỗi trọng tâm thường là không xoay ID khi trạng thái phiên thay đổi.
- **Session hijacking:** tác nhân lấy được session ID hoặc credential của một phiên đã tồn tại, sau đó sử dụng nó để mạo danh người dùng.
- **Session prediction:** tác nhân suy đoán được session ID do entropy thấp hoặc cách tạo ID có thể dự đoán.
- **Session replay:** một token hoặc session credential đã thu thập được bị phát lại trong thời gian còn hiệu lực.

Các tình huống có thể kết hợp với nhau, nhưng biện pháp khắc phục cần xác định đúng nguyên nhân. Xoay vòng session ID giúp chống fixation và giảm một số tác động của lộ ID trước đó; nó không tự giải quyết mọi hình thức đánh cắp cookie, malware trên thiết bị hoặc token theft.

## 2. Session fixation point trong vòng đời phiên

Điểm fixation có thể xuất hiện ở bất kỳ nơi nào session identifier được tạo, tiếp nhận hoặc duy trì qua ranh giới xác thực và quyền.

| Giai đoạn | Hành vi session cần xem xét | Câu hỏi bảo mật |
|---|---|---|
| Truy cập lần đầu | Tạo anonymous/pre-auth session | ID do server tạo hay có thể nhận từ client? |
| Đăng nhập | Gắn principal vào session | Session ID có được xoay trước khi phiên được xác thực không? |
| MFA/step-up | Nâng assurance level | Có tạo phiên hoặc credential mới phù hợp với mức xác thực mới không? |
| SSO callback | Liên kết danh tính từ IdP | Callback có dùng state/nonce đúng cách và rotate session không? |
| Chuyển quyền | User thành admin hoặc đổi tenant | Phiên có được rotate hoặc tái đánh giá context và quyền không? |
| Password reset/recovery | Thay đổi thông tin xác thực | Session cũ và session khác có bị thu hồi theo policy không? |
| Logout | Kết thúc phiên | Session store có vô hiệu hóa phiên ở server không? |
| Hết hạn/thu hồi | Kết thúc phiên theo thời gian hoặc rủi ro | Cookie cũ có còn được server chấp nhận không? |

Không phải mọi ứng dụng cần tạo session mới ở mọi request. Điều quan trọng là xác định các ranh giới thay đổi danh tính, assurance hoặc privilege và bảo đảm session identifier không tiếp tục mang trạng thái cũ qua ranh giới đó.

## 3. Nguồn gốc và đặc tính của session ID

Session ID cần được tạo bởi server hoặc thành phần quản lý danh tính đáng tin cậy bằng bộ sinh số ngẫu nhiên mật mã an toàn. Client có thể lưu và gửi lại ID do server cấp, nhưng không nên được quyền chọn tùy ý một ID để server chấp nhận làm phiên hợp lệ.

Các thuộc tính cần có:

- Đủ entropy để không thể đoán thực tế bằng cách thử một số lượng hữu hạn ID.
- Không chứa username, email, role, tenant, timestamp hoặc thông tin có thể suy ra trạng thái phiên.
- Không tuần tự hoặc dự đoán được theo counter, timestamp hay mẫu có thể quan sát.
- Không được tái sử dụng theo cách khiến ID cũ trỏ đến một phiên mới.
- Có thời hạn và trạng thái server-side rõ ràng.
- Được ràng buộc với đúng ứng dụng, domain và session store.
- Được thay mới khi xác thực hoặc quyền thay đổi theo policy.

Session ID là bearer credential: ai có giá trị hợp lệ có thể được server xem là đang sở hữu phiên, tùy cơ chế bảo vệ bổ sung. Vì vậy, không đưa ID vào log, URL, analytics, referrer hoặc nội dung hỗ trợ. Khi cần truy vết, dùng session reference nội bộ không thể dùng để xác thực.

## 4. Các điểm fixation thường gặp

Một cuộc rà soát nên xem xét nhiều lớp thay vì chỉ tìm một đoạn code login.

| Điểm | Cách lỗi có thể xuất hiện | Nội dung cần xác minh |
|---|---|---|
| Login handler | Giữ session ID trước login khi gắn principal | Có rotate ID trước khi đánh dấu authenticated không? |
| Session middleware | Tự động nhận ID từ nhiều nguồn hoặc khởi tạo sai thứ tự | Nguồn session ID có được giới hạn và ưu tiên rõ không? |
| Cookie parser | Chấp nhận cookie trùng tên hoặc domain/path không mong muốn | Server xử lý cookie ambiguity ra sao? |
| URL rewriting | Session ID được truyền trong URL hoặc query string | Có tắt URL-based session tracking không? |
| Subdomain/domain cookie | Cookie được chia sẻ rộng giữa subdomain | Phạm vi Domain/Path có cần thiết không? |
| Reverse proxy/CDN | Header hoặc cookie bị thêm, viết lại hoặc cache | Backend có tin đúng proxy và giữ policy không? |
| SSO callback | Session pre-auth được giữ sau callback | Có kiểm tra state/nonce và rotate session không? |
| MFA completion | Nâng assurance nhưng session ID không thay đổi | Session có được rotate theo policy không? |
| Role/tenant switch | Session cũ được dùng sau khi quyền thay đổi | Có rotate hoặc tái đánh giá context không? |
| Session store | ID cũ vẫn ánh xạ đến trạng thái authenticated | Phiên cũ có bị invalidate nguyên tử không? |
| Cache/replication | Node khác vẫn chấp nhận session cũ sau rotate | Thu hồi có nhất quán giữa các node không? |
| Logout/recovery | Cookie bị xóa ở client nhưng server session vẫn hoạt động | Server-side invalidation có được thực hiện không? |

## 5. Cookie và các kênh truyền session ID

Cookie là cách phổ biến để trình duyệt gửi session ID tự động. Cấu hình cookie ảnh hưởng đến phạm vi cookie, khả năng truy cập từ script và việc cookie được gửi qua kết nối bảo mật.

| Thuộc tính | Vai trò | Điểm cần rà soát |
|---|---|---|
| `Secure` | Chỉ gửi cookie qua kết nối bảo mật theo quy tắc trình duyệt | Có bị thiếu trên production hoặc sau TLS termination không? |
| `HttpOnly` | Ngăn JavaScript thông thường đọc cookie | Có áp dụng cho cookie session không? Không chống mọi XSS/CSRF |
| `SameSite` | Hạn chế gửi cookie trong một số ngữ cảnh cross-site | Có phù hợp với login/SSO và luồng nghiệp vụ không? |
| `Domain` | Xác định host/domain nhận cookie | Có cần chia sẻ giữa subdomain hay có thể dùng host-only cookie? |
| `Path` | Giới hạn path mà trình duyệt gửi cookie | Có cookie trùng tên ở path khác không? |
| `Max-Age`/`Expires` | Điều khiển thời hạn cookie ở client | Có đồng bộ với server-side expiry và remember-me policy không? |

Với session cookie chỉ dùng trên một host, ưu tiên host-only cookie và tránh đặt `Domain` rộng nếu không cần chia sẻ. Prefix `__Host-` có thể tăng ràng buộc ở trình duyệt hỗ trợ: cookie phải có `Secure`, `Path=/` và không có `Domain`. Cần xác minh khả năng tương thích trước khi triển khai.

Không dùng URL query, path segment, fragment hoặc tham số form làm kênh truyền session ID. URL có thể bị lưu trong browser history, proxy log, analytics, screenshot hoặc header `Referer`. Nếu framework có tính năng URL rewriting hoặc cookieless session, cần đánh giá và tắt khi không có yêu cầu đặc biệt đã được phê duyệt.

## 6. Xoay vòng session ID khi đăng nhập

Biện pháp cốt lõi chống session fixation là thay session identifier khi người dùng chuyển từ anonymous/pre-auth sang authenticated. Server nên tạo ID mới bằng nguồn ngẫu nhiên an toàn, chuyển trạng thái cần thiết một cách có kiểm soát và vô hiệu hóa ID cũ.

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as Application
    participant S as Session Store
    B->>A: Request với anonymous session
    A->>S: Tạo pre-auth session
    S-->>A: ID trước xác thực
    A-->>B: Set-Cookie pre-auth ID
    B->>A: Gửi thông tin đăng nhập
    A->>A: Xác minh credentials và policy
    A->>S: Tạo session ID mới, chuyển trạng thái cần thiết
    A->>S: Invalidate ID cũ
    S-->>A: ID authenticated mới
    A-->>B: Set-Cookie ID mới
```

Khi triển khai:

1. Xác minh thông tin đăng nhập và các điều kiện bổ sung.
2. Tạo session ID mới sau khi xác thực thành công.
3. Chỉ chuyển những dữ liệu pre-auth cần thiết, chẳng hạn giỏ hàng hoặc locale, sau khi kiểm tra nguồn và tính hợp lệ.
4. Gắn principal và quyền vào session mới.
5. Vô hiệu hóa session ID cũ ở server.
6. Gửi cookie mới với thuộc tính bảo mật phù hợp.
7. Đảm bảo các node và session store đều nhận biết trạng thái cũ đã bị thu hồi.

Không sao chép toàn bộ session pre-auth sang authenticated session một cách mù quáng. Dữ liệu trong session cũ có thể do client hoặc thành phần chưa xác thực tác động. Chỉ chuyển những trường cần thiết và kiểm tra lại theo ngữ cảnh.

## 7. Xoay vòng khi MFA và privilege thay đổi

Đăng nhập không phải ranh giới duy nhất. Một session có thể được nâng từ mức xác thực thấp lên cao sau MFA, được cấp quyền quản trị hoặc chuyển sang một tenant khác. Nếu session ID và context cũ tiếp tục được dùng mà không có biện pháp phù hợp, trạng thái phiên có thể không phản ánh đúng mức bảo đảm hiện tại.

Các sự kiện cần xem xét rotate hoặc tái tạo session:

- Hoàn tất MFA hoặc step-up authentication.
- Đăng nhập lại sau khi session hết hạn hoặc có dấu hiệu rủi ro.
- Chuyển từ user thường sang admin hoặc thực hiện elevated action.
- Chuyển tenant hoặc thay đổi security context.
- Liên kết danh tính SSO hoặc hoàn tất account linking.
- Khôi phục tài khoản hoặc thay đổi thông tin xác thực quan trọng.
- Thay đổi quyền khiến session cần được cấp lại theo policy.

Không nhất thiết mọi thay đổi hồ sơ thông thường đều cần rotate ID. Hãy xác định sự kiện làm thay đổi mức xác thực, privilege hoặc trust context; dùng policy thống nhất và kiểm tra tác động đến các tab, API client và kết nối đang mở.

## 8. SSO, OAuth/OIDC và callback

Luồng SSO thường bắt đầu từ một session của ứng dụng rồi chuyển trình duyệt đến Identity Provider (IdP), sau đó quay về callback. Đây là một điểm cần kiểm tra vì ứng dụng phải liên kết phản hồi từ IdP với đúng yêu cầu đăng nhập đã khởi tạo.

Các kiểm soát cần xem xét:

- Dùng `state` có entropy phù hợp, ràng buộc với transaction và kiểm tra khi callback.
- Dùng `nonce` theo yêu cầu OIDC và xác minh giá trị trong ID token.
- Xác minh issuer, audience, signature, expiry và redirect URI theo cấu hình tin cậy.
- Không chấp nhận callback hoặc response không gắn với transaction đang chờ.
- Không dùng session ID pre-auth như session authenticated sau callback; rotate khi hoàn tất xác thực.
- Xử lý nhiều callback đồng thời và callback bị phát lại theo cách nhất quán.
- Không ghi authorization code, token hoặc session ID vào log.
- Kiểm tra `SameSite` cookie policy tương thích với redirect mà vẫn duy trì bảo vệ cần thiết.

Với OAuth authorization code flow, `state` giúp ràng buộc response với yêu cầu ban đầu và chống CSRF trong luồng phù hợp; PKCE bảo vệ authorization code khỏi một số dạng interception. Các cơ chế này không thay thế việc xoay session ID sau khi ứng dụng xác minh danh tính.

## 9. Subdomain, cookie domain và reverse proxy

Một ứng dụng có thể gồm nhiều subdomain như `app.example.test`, `admin.example.test` và `api.example.test`. Nếu cookie session được đặt với `Domain` quá rộng, nhiều subdomain có thể nhận cookie. Một subdomain yếu hoặc được bên thứ ba quản lý có thể làm tăng nguy cơ ảnh hưởng đến cookie dùng chung.

Rà soát:

- Cookie session có cần chia sẻ giữa subdomain hay có thể dùng host-only cookie?
- Có subdomain không còn owner, CNAME đến dịch vụ bên ngoài hoặc môi trường preview không?
- Ứng dụng có chấp nhận nhiều cookie cùng tên từ path/domain khác nhau không?
- Proxy có ghi đè `Set-Cookie`, `Domain`, `Path` hoặc thuộc tính bảo mật không?
- Backend có tin `X-Forwarded-*` hoặc header identity từ nguồn không được xác minh không?
- TLS kết thúc ở đâu và hop từ proxy đến backend có được bảo vệ không?
- Cache/CDN có thể cache response chứa `Set-Cookie` hoặc nội dung cá nhân không?

Backend chỉ nên tin header do proxy đáng tin cậy đặt và cần loại bỏ header tương tự do client gửi. Cấu hình proxy sai có thể làm ứng dụng hiểu nhầm scheme hoặc host, dẫn đến cookie thiếu `Secure`, redirect không đúng hoặc phạm vi cookie rộng hơn dự kiến.

## 10. Thiết kế inventory cho session fixation point

Inventory cần mô tả các vị trí tạo, nhận, thay đổi và thu hồi session identifier. Không lưu session ID thực tế hoặc giá trị cookie trong danh mục.

| Nhóm trường | Trường gợi ý | Mục đích |
|---|---|---|
| Định danh | Session flow ID, application ID, endpoint ID | Liên kết với ứng dụng và luồng xác thực |
| Session source | Server-generated, identity provider, framework | Xác định nguồn tạo ID |
| Transport | Cookie name, host scope, path, URL/session parameter | Xác định cách session được truyền |
| Cookie policy | Secure, HttpOnly, SameSite, Domain, Path, expiry | Đánh giá cấu hình trình duyệt |
| Lifecycle point | Pre-auth, login, MFA, role change, SSO, recovery, logout | Xác định ranh giới cần rotate/revoke |
| Rotation | Trigger, new ID generation, old ID invalidation | Xác minh cơ chế chống fixation |
| Session store | Store type, replication, invalidation semantics | Đánh giá tính nhất quán |
| Proxy/cache | CDN, reverse proxy, load balancer, cache policy | Xác định thành phần trung gian |
| Expiry | Idle timeout, absolute timeout, remember-me policy | Quản lý thời hạn |
| Ownership | IAM owner, application owner, platform owner | Giao trách nhiệm |
| Monitoring | Login, rotate, reuse, revoke, anomaly events | Theo dõi hành vi bất thường |
| Evidence | Source, observed_at, review date, test reference | Truy vết và đánh giá độ mới |

Ví dụ bản ghi:

```yaml
session_flow_id: workforce-web-session
application: workforce-portal
session_source: server_generated
transport:
  type: cookie
  name: __Host-workforce-session
  secure: true
  http_only: true
  same_site: Lax
  domain: host_only
  path: /
lifecycle:
  rotate_on_login: true
  rotate_on_mfa_completion: true
  rotate_on_privilege_change: true
  invalidate_previous_id: true
expiry:
  idle_timeout_minutes: 20
  absolute_timeout_hours: 8
  remember_me: disabled
proxy:
  trusted_proxy_only: true
  cache_authenticated_response: disabled
monitoring:
  log_rotation_event: true
  alert_on_reuse_after_rotation: true
owner: identity-platform
lifecycle_status: active
```

Các giá trị chỉ minh họa và cần điều chỉnh theo chính sách thực tế. Inventory chỉ lưu tên cookie và thuộc tính; không lưu giá trị cookie, session ID, token hoặc secret.

## 11. Quản lý session store và tính nhất quán

Một ứng dụng phân tán có thể dùng Redis, database hoặc session service riêng. Khi rotate ID, hệ thống phải bảo đảm ID mới được tạo và ID cũ bị vô hiệu hóa một cách nhất quán.

Các vấn đề cần rà soát:

- Session cũ có bị xóa hoặc đánh dấu revoked ở server không?
- Có khoảng thời gian mà cả ID cũ và mới đều được chấp nhận không?
- Các node ứng dụng có chia sẻ cùng trạng thái revoke không?
- Cache hoặc replica có thể trả về trạng thái session cũ sau khi rotate không?
- Retry hoặc request đồng thời có thể tạo nhiều session authenticated không?
- Session store có TTL và cơ chế dọn phiên hết hạn đúng không?
- Failover có khôi phục trạng thái session đã bị revoke không?
- Key dùng để ký hoặc mã hóa session được quản lý và xoay vòng thế nào?

Nếu kiến trúc yêu cầu chuyển dữ liệu giữa session cũ và mới, cần thực hiện transaction hoặc cơ chế đảm bảo thứ tự phù hợp. Không để trạng thái authenticated được ghi trước khi rotation và invalidation hoàn tất. Nếu một bước thất bại, hệ thống cần fail closed hoặc đưa người dùng về trạng thái xác thực an toàn thay vì tiếp tục dùng ID cũ.

## 12. Framework và cấu hình ứng dụng

Framework thường cung cấp chức năng session regeneration, cookie policy và middleware. Cần kiểm tra hành vi mặc định của phiên bản đang dùng, bởi tên API và thời điểm rotation khác nhau giữa framework.

Rà soát:

- Session ID có được regenerate sau khi login thành công không?
- Middleware tạo session chạy trước hay sau authentication middleware?
- Login handler có gọi đúng chức năng rotate và invalidate không?
- SSO callback và MFA completion có dùng cùng cơ chế không?
- Cookie policy được cấu hình tập trung hay có route ghi đè?
- Có chế độ URL-based/cookieless session được bật không?
- Test suite có xác minh ID thay đổi và ID cũ không còn hợp lệ không?
- Framework hoặc thư viện session có phiên bản được hỗ trợ và bản vá phù hợp không?

Không nên chỉ dựa vào một dòng cấu hình hoặc tài liệu framework. Hãy xác minh hành vi thực tế ở runtime bằng tài khoản thử nghiệm và session store phù hợp. Một ứng dụng có thể gọi hàm regenerate nhưng vẫn vô hiệu hóa không đúng phiên cũ nếu adapter hoặc store không hỗ trợ hành vi như mong đợi.

## 13. Token và session không phải lúc nào cũng giống nhau

Ứng dụng có thể dùng cookie session, access token, refresh token hoặc nhiều loại credential cùng lúc. Cần phân biệt session identifier với token để không áp dụng sai biện pháp.

| Loại | Vai trò | Điểm cần xem xét |
|---|---|---|
| Server-side session ID | Tham chiếu đến trạng thái phiên trên server | Rotate ID, invalidate phiên cũ, cookie scope và expiry |
| Access token | Bằng chứng cấp quyền truy cập API trong thời hạn/scope nhất định | Audience, issuer, scope, expiry, validation và revocation strategy |
| Refresh token | Dùng để cấp access token mới | Rotation, reuse detection, binding và revoke family |
| ID token (OIDC) | Chứa thông tin xác thực người dùng cho client | Signature, issuer, audience, nonce và thời hạn |
| CSRF token | Bằng chứng gắn với request trong mô hình chống CSRF | Không dùng thay session ID hoặc access token |
| Enrollment/recovery token | Token tạm thời cho một luồng cụ thể | Scope hẹp, one-time, TTL và binding |

Một ứng dụng dùng JWT access token có thể không lưu session ID server-side cho từng request, nhưng vẫn có thể có session cookie ở tầng browser, refresh token hoặc trạng thái đăng nhập trong IdP. Inventory cần theo dõi toàn bộ credential có thể duy trì danh tính và quyền.

Session rotation không tự thu hồi access token đã phát hành nếu token vẫn hợp lệ độc lập. Khi có sự kiện nhạy cảm như đổi mật khẩu hoặc phát hiện compromise, cần áp dụng policy riêng cho refresh token, access token, IdP session và các phiên ứng dụng liên quan.

## 14. Logout, timeout và thu hồi

Logout chỉ xóa cookie trên trình duyệt là chưa đủ nếu session ở server vẫn còn hiệu lực. Một quy trình an toàn cần vô hiệu hóa phiên ở server và xóa cookie bằng thuộc tính tương ứng.

Các hành vi cần xác minh:

- Logout local session có invalidate session store không?
- Logout toàn bộ thiết bị có thu hồi tất cả session liên quan không?
- SSO single logout có được hỗ trợ và cấu hình đúng không?
- Password reset hoặc account disable có revoke session theo policy không?
- Session hết idle timeout hoặc absolute timeout có bị từ chối ở server không?
- Cookie cũ sau logout có thể được dùng lại không?
- Phiên trên các node khác có bị thu hồi trong thời gian yêu cầu không?
- Remember-me token có vòng đời và cơ chế revoke riêng không?

Idle timeout giới hạn thời gian không hoạt động; absolute timeout giới hạn tổng tuổi phiên. Cả hai cần được thực thi ở server. Gia hạn cookie ở client không được kéo dài phiên vượt quá policy server-side.

## 15. Các đường tấn công liên quan đến session fixation

Session fixation thường kết hợp với một điểm yếu khác cho phép tác nhân tác động đến session ID hoặc trạng thái browser.

```mermaid
flowchart TD
    A[Attacker biết hoặc tác động đến pre-auth session ID] --> B[ID được giữ trong browser của nạn nhân]
    B --> C[Nạn nhân xác thực thành công]
    C --> D[Ứng dụng không rotate ID]
    D --> E[Session store gắn principal vào ID cũ]
    E --> F[Attacker có thể thử dùng lại phiên]
```

Các điểm hỗ trợ đường tấn công có thể gồm:

- Ứng dụng chấp nhận session ID do client cung cấp ngoài cookie được quản lý.
- URL rewriting hoặc query parameter mang session ID.
- Cookie domain rộng kết hợp với subdomain yếu hoặc không còn owner.
- Ứng dụng không rotate sau login, MFA hoặc privilege elevation.
- Proxy hoặc framework làm mất thuộc tính cookie hoặc ghi đè cookie.
- Session store không invalidate ID cũ hoặc replica vẫn chấp nhận trạng thái cũ.
- Token hoặc session ID xuất hiện trong log, analytics, browser history hoặc referrer.

Đây là mô hình phân tích, không khẳng định mọi ứng dụng có các điểm yếu này. Khi đánh giá môi trường thực, cần xác minh từng điều kiện và bằng chứng trước khi kết luận.

## 16. Kiểm thử session fixation có phạm vi

Kiểm thử cần dùng ứng dụng, môi trường và tài khoản được phê duyệt. Mục tiêu là xác minh session ID có được thay mới ở các ranh giới thích hợp và phiên cũ không còn được chấp nhận.

Kế hoạch nên ghi:

- Ứng dụng, host, environment và login/SSO flow trong phạm vi.
- Tài khoản thử nghiệm, role và trạng thái MFA.
- Trình duyệt hoặc API client được sử dụng.
- Các sự kiện cần kiểm tra: anonymous-to-authenticated, MFA, role change, logout và recovery.
- Cách quan sát cookie/session reference mà không lưu giá trị bí mật vào báo cáo.
- Điều kiện dừng và cách khôi phục tài khoản thử nghiệm.
- Người liên hệ và ticket phê duyệt.

Các bước kiểm tra an toàn:

1. Tạo một phiên thử nghiệm trước xác thực và ghi nhận session reference đã được làm mờ hoặc hash trong bằng chứng.
2. Đăng nhập bằng tài khoản thử nghiệm theo luồng bình thường.
3. Xác minh browser nhận session ID mới sau khi xác thực.
4. Kiểm tra session cũ không còn được server chấp nhận bằng test harness được kiểm soát, không phát lại credential của người dùng thật.
5. Lặp lại cho MFA completion hoặc privilege change nếu policy yêu cầu rotate.
6. Logout và xác minh session đã bị vô hiệu hóa ở server.
7. Kiểm tra cookie flags, Domain/Path, URL leakage và proxy behavior.
8. Đối chiếu log/audit để bảo đảm không ghi session ID nguyên vẹn.
9. Ghi kết quả, giới hạn và bằng chứng; xác minh lại sau khắc phục.

Không thử cố tình đặt session của người khác vào browser, không sử dụng session của người dùng thật và không thực hiện trên production nếu chưa có phê duyệt cụ thể. Khi cần xác minh hành vi fixation, dùng test account, browser profile và session store riêng trong môi trường kiểm thử.

## 17. Giám sát và phát hiện bất thường

Hệ thống nên ghi nhận sự kiện vòng đời session để phát hiện trạng thái không nhất quán và hành vi bất thường.

Sự kiện nên theo dõi:

- Session created, rotated, authenticated, elevated, revoked và expired.
- Login thành công/thất bại và step-up/MFA completion.
- Session ID cũ được dùng lại sau khi rotate hoặc revoke.
- Một session reference xuất hiện đồng thời từ các ngữ cảnh bất thường.
- Cookie policy hoặc session configuration thay đổi.
- Logout, password reset, account disable và global revoke.
- SSO callback thất bại, state/nonce mismatch hoặc callback replay.
- Session store replication lag hoặc lỗi invalidation.

Log nên dùng session reference nội bộ đã hash hoặc định danh không thể dùng để xác thực, cùng account ID, application, event type, timestamp, result và correlation ID. Không ghi raw cookie, session ID, access token, refresh token hoặc authorization code.

Các cảnh báo cần xem xét:

- Session ID không thay đổi qua ranh giới login hoặc MFA dù policy yêu cầu rotate.
- Session cũ vẫn được chấp nhận sau rotation.
- Session identifier xuất hiện trong URL hoặc query string.
- Cookie session thiếu `Secure` trên ứng dụng production hoặc phạm vi Domain thay đổi bất thường.
- Một tài khoản có session đồng thời từ ngữ cảnh không phù hợp với chính sách.
- Nhiều lỗi state/nonce hoặc callback bất thường.
- Revoke event không lan truyền đến các node trong thời hạn mong muốn.

Một tín hiệu đơn lẻ không nhất thiết là tấn công. Kết hợp với login risk, thiết bị, thay đổi quyền và sự kiện helpdesk để đánh giá.

## 18. Quản lý vòng đời và thay đổi cấu hình

Session fixation point có thể xuất hiện khi thay framework, thêm subdomain, chuyển reverse proxy, thay session store hoặc triển khai SSO mới. Những thay đổi này cần được xem là thay đổi bảo mật đối với session.

| Thay đổi | Rà soát cần thực hiện |
|---|---|
| Thêm login provider/SSO | State/nonce, callback binding, session rotation và logout |
| Thay framework hoặc middleware | Session generation, regeneration, cookie policy và store adapter |
| Thay domain/subdomain | Cookie Domain/Path, host-only scope và prefix |
| Thay CDN/reverse proxy | TLS termination, forwarded headers, Set-Cookie và cache behavior |
| Chuyển session store | ID generation, TTL, invalidation, replication và failover |
| Thêm MFA/step-up | Rotate khi assurance level thay đổi và revoke session cũ |
| Thêm remember-me | Persistent token rotation, expiry và revoke |
| Thay đổi role/tenant | Context binding, session rotation và authorization refresh |
| Offboarding/account recovery | Global session revoke và kiểm tra token liên quan |

Đưa session policy vào code review và cấu hình quản lý bằng mã khi có thể. Mỗi thay đổi cần owner, môi trường, lý do, kiểm thử và bằng chứng sau triển khai. Khi tắt session mechanism cũ, xác minh các node và client không còn sử dụng trước khi xóa cấu hình.

## 19. Ưu tiên rủi ro và chỉ số quản lý

Ưu tiên dựa trên khả năng kiểm soát session ID, giá trị tài khoản, mức quyền và phạm vi hệ thống mà phiên có thể truy cập.

| Yếu tố | Câu hỏi đánh giá |
|---|---|
| Rotation | Session ID có đổi sau login, MFA và privilege change theo policy không? |
| Old ID invalidation | Phiên cũ có bị server từ chối trên mọi node không? |
| ID generation | ID có entropy đủ và không dự đoán được không? |
| Transport | ID có chỉ truyền qua cookie bảo mật, không nằm trong URL không? |
| Cookie scope | Domain, Path, Secure, HttpOnly và SameSite có phù hợp không? |
| Identity flow | SSO, recovery và account linking có ràng buộc transaction đúng không? |
| Session store | Invalidation và replication có nhất quán không? |
| Account impact | Phiên có quyền quản trị hoặc truy cập dữ liệu nhạy cảm không? |
| Monitoring | Có phát hiện reuse, rotation failure và session anomaly không? |

Các trường hợp thường cần ưu tiên cao:

- Session ID không đổi sau khi đăng nhập hoặc hoàn tất MFA.
- Session ID cũ tiếp tục được chấp nhận sau rotation.
- Session ID được nhận từ URL hoặc nguồn client-controlled ngoài policy.
- Cookie session được chia sẻ trên domain rộng không cần thiết.
- Logout chỉ xóa cookie nhưng không invalidate server-side session.
- Tài khoản đặc quyền có session dài hạn và không có re-auth/rotation phù hợp.
- Session store phân tán có thể phục hồi hoặc tiếp tục chấp nhận ID đã revoke.

Chỉ số có thể theo dõi:

| Chỉ số | Ý nghĩa |
|---|---|
| Tỷ lệ ứng dụng rotate session sau login | Đo mức bao phủ kiểm soát fixation |
| Tỷ lệ luồng MFA/privilege change được rà soát | Đo độ bao phủ các ranh giới nâng quyền |
| Số session ID cũ được chấp nhận sau rotation | Phát hiện lỗi invalidation |
| Số ứng dụng truyền session ID qua URL | Theo dõi kênh truyền không an toàn |
| Tỷ lệ session cookie đáp ứng baseline | Đo chất lượng cookie policy |
| Thời gian revoke lan truyền đến mọi node | Đo tính nhất quán thu hồi |
| Số phát hiện session anomaly chưa xử lý | Theo dõi tồn đọng rủi ro |
| Tỷ lệ luồng login/SSO có test rotation gần nhất | Đo độ mới của bằng chứng |

Mỗi chỉ số cần định nghĩa phạm vi, mẫu số, nguồn và chu kỳ. Không chỉ đo việc gọi hàm regenerate; cần kiểm tra ID mới thực sự được phát hành và ID cũ không còn hợp lệ.

## 20. Ví dụ thực hành: session không đổi sau đăng nhập

Một ứng dụng nội bộ tạo anonymous session để lưu lựa chọn ngôn ngữ và trạng thái onboarding. Khi người dùng đăng nhập, ứng dụng gắn principal vào session hiện tại để giữ các thông tin đó. Rà soát cho thấy session ID không được thay mới và session store cập nhật cùng bản ghi từ anonymous sang authenticated.

Nhóm kiểm tra bằng tài khoản thử nghiệm và xác nhận:

| Quan sát | Rủi ro | Hướng xử lý |
|---|---|---|
| Anonymous session ID được giữ sau login | ID tồn tại trước xác thực trở thành ID authenticated | Tạo session ID mới sau xác thực |
| Toàn bộ pre-auth state được sao chép | Dữ liệu chưa tin cậy có thể ảnh hưởng phiên mới | Chỉ chuyển trường cần thiết và xác minh lại |
| Session cũ chưa bị invalidate | Có thể còn được chấp nhận bởi node khác | Thu hồi server-side và kiểm tra replication |
| Cookie thiếu `SameSite` policy rõ ràng | Browser có thể gửi cookie trong ngữ cảnh ngoài dự kiến | Đặt policy phù hợp với luồng ứng dụng |
| Không có audit rotation event | Khó xác minh hành vi và điều tra | Ghi event với session reference đã hash |

Nhóm triển khai rotation sau login, chuyển dữ liệu pre-auth được allowlist, invalidate ID cũ và cập nhật cookie. Kiểm thử xác nhận ID mới được phát hành, ID cũ bị từ chối trên các node, logout thu hồi phiên và log không chứa raw session ID. Inventory được cập nhật với login flow, middleware, session store, cookie policy và owner.

## 21. Sai lầm thường gặp

- **Chỉ tạo session ID ngẫu nhiên:** bỏ qua việc session cũ vẫn được giữ nguyên qua login.
- **Chỉ rotate cookie ở client:** session cũ vẫn hợp lệ trong session store.
- **Giữ nguyên toàn bộ pre-auth session data:** đưa dữ liệu chưa tin cậy vào phiên đã xác thực.
- **Chỉ rotate ở login form:** bỏ qua SSO callback, MFA, privilege elevation và recovery.
- **Truyền session ID qua URL:** làm tăng nguy cơ lộ qua history, log và referrer.
- **Cookie Domain quá rộng:** mở rộng phạm vi nhận session đến các subdomain không cần thiết.
- **Tin proxy header từ mọi nguồn:** cho phép client ảnh hưởng đến cách backend hiểu host hoặc scheme.
- **Logout chỉ xóa cookie:** session server-side vẫn có thể được dùng lại.
- **Không kiểm tra session store phân tán:** node khác tiếp tục chấp nhận ID cũ.
- **Ghi raw session ID vào log:** biến log thành nguồn credential.
- **Coi JWT access token và session ID là một:** bỏ sót refresh token, IdP session và cơ chế revoke riêng.
- **Chỉ kiểm thử hàm regenerate:** không xác minh ID cũ thực sự bị vô hiệu hóa.

## 22. Checklist quản lý session fixation point

- [ ] Đã lập bản đồ các điểm tạo, nhận, xoay vòng và thu hồi session ID.
- [ ] Session ID do server tạo bằng nguồn ngẫu nhiên mật mã an toàn.
- [ ] Không chấp nhận session ID tùy ý từ URL hoặc nguồn client-controlled ngoài policy.
- [ ] Session ID được rotate sau khi xác thực thành công.
- [ ] Các ranh giới MFA, step-up, SSO và privilege change được rà soát theo policy.
- [ ] Session ID cũ bị invalidate ở server và mọi node liên quan.
- [ ] Chỉ chuyển pre-auth data cần thiết sang session mới và xác minh lại.
- [ ] Cookie session có Secure, HttpOnly, SameSite, Domain và Path phù hợp.
- [ ] Đã rà soát cookie scope giữa subdomain và cookie trùng tên.
- [ ] URL rewriting/cookieless session bị tắt nếu không có nhu cầu được duyệt.
- [ ] SSO callback dùng state/nonce và binding đúng transaction.
- [ ] Session store có TTL, revoke và replication nhất quán.
- [ ] Logout, password reset, account disable và recovery thu hồi phiên theo policy.
- [ ] Access token, refresh token và IdP session được quản lý riêng với session ID.
- [ ] Log chỉ dùng session reference không thể xác thực, không ghi raw credential.
- [ ] Kiểm thử dùng account và môi trường thử nghiệm, xác minh cả ID mới lẫn ID cũ.
- [ ] Thay đổi framework, proxy, domain và session store được rà soát bảo mật.

Session fixation point là nơi trạng thái phiên có thể đi qua ranh giới xác thực hoặc quyền mà session identifier không được thay mới và thu hồi đúng cách. Khi inventory bao phủ toàn bộ vòng đời, cookie transport, SSO, middleware, proxy và session store; đồng thời kiểm thử cả ID mới lẫn ID cũ, tổ chức có thể giảm nguy cơ một phiên đã được nâng quyền vẫn mang định danh mà tác nhân khác biết từ trước.
