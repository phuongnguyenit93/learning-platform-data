# Chuyển tenant và đổi tài khoản có kiểm soát

Ứng dụng SaaS hoặc hệ thống doanh nghiệp thường phục vụ nhiều tổ chức (tenant). Một người dùng có thể là thành viên của nhiều tenant, có vai trò khác nhau ở từng tenant và dùng cùng một tài khoản để truy cập các tài nguyên riêng biệt. Khi người dùng chuyển tenant hoặc đổi sang tài khoản khác, ứng dụng phải thay đổi đúng ngữ cảnh bảo mật và giữ ranh giới dữ liệu giữa các tổ chức.

Hai thao tác này không giống nhau:

- **Chuyển tenant** giữ nguyên danh tính đã xác thực nhưng thay đổi tổ chức/ngữ cảnh mà người dùng đang thao tác. Server phải xác minh người dùng còn là thành viên tenant đích và có quyền cần thiết.
- **Đổi tài khoản** thay đổi principal (danh tính đang đăng nhập). Ứng dụng phải kết thúc hoặc cô lập phiên cục bộ hiện tại và thực hiện một giao dịch xác thực mới cho tài khoản khác.

Chỉ thay tenant ID trên URL, header hoặc giao diện không phải là chuyển tenant an toàn. Tương tự, chỉ xóa tên người dùng trên giao diện không phải là đổi tài khoản. Mọi thay đổi phải được kiểm tra ở phía server, cập nhật session/token context và loại bỏ dữ liệu cache thuộc ngữ cảnh cũ.

Trong module SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC, bài học này hướng dẫn cách thiết kế chuyển tenant và đổi tài khoản có kiểm soát, từ xác thực OIDC, kiểm tra membership, ràng buộc tenant vào authorization context đến quản lý session, token, cache và kiểm thử cách ly. Nội dung áp dụng cho web, mobile, API và service-to-service; không phụ thuộc Java, Spring hoặc Spring Security.

## Phân biệt tenant switch và account switch

| Thuộc tính | Chuyển tenant | Đổi tài khoản |
|---|---|---|
| Principal | Giữ nguyên subject đã xác thực | Thay subject/principal |
| Issuer | Thường giữ nguyên; có thể khác nếu tenant dùng OP riêng | Có thể giữ nguyên hoặc thay đổi |
| Tenant context | Thay tenant đang hoạt động | Được xác định lại từ membership của tài khoản mới |
| Membership | Phải kiểm tra membership và trạng thái tenant đích | Phải tải membership của tài khoản mới sau khi xác thực |
| Session ứng dụng | Tạo context mới hoặc session mới gắn tenant đích | Kết thúc/cô lập session cũ và tạo session mới |
| Token | Có thể cần token mới gắn audience/tenant context mới | Token phải thuộc principal mới |
| Dữ liệu cũ | Xóa cache/state thuộc tenant trước | Xóa cache/state thuộc tài khoản và tenant trước |
| Mục tiêu | Làm việc trong tổ chức khác | Sử dụng danh tính khác |

Ví dụ: An đăng nhập bằng một tài khoản công ty và là thành viên của Tenant A và Tenant B. Chuyển từ A sang B vẫn là An; quyền của An được đánh giá theo membership tại B. Nếu An đăng xuất rồi đăng nhập tài khoản cá nhân của mình, principal đã thay đổi và ứng dụng phải thiết lập phiên mới.

Một người dùng có thể có cùng email ở hai tài khoản hoặc hai issuer. Không dùng email để quyết định rằng hai phiên là cùng một principal. Định danh OIDC cần được xác định bằng issuer đã xác minh và subject tương ứng.

## Mô hình danh tính và membership

Trong hệ thống nhiều tenant, danh tính người dùng và tư cách thành viên tổ chức nên là hai quan hệ riêng:

~~~text
Identity:
  issuer = https://identity.example.test/
  subject = sub-opaque-123

Membership:
  identity = (issuer, subject)
  tenant = tenant-a
  status = active
  roles = [billing-reader]

Membership:
  identity = (issuer, subject)
  tenant = tenant-b
  status = active
  roles = [project-editor]
~~~

Ví dụ trên minh họa một identity có membership khác nhau theo tenant. Role của Tenant A không tự động có hiệu lực ở Tenant B. Server phải lấy quyền theo membership và policy của tenant đang hoạt động.

Khóa liên kết identity nên dùng cặp issuer và subject đã được xác minh. Subject chỉ có ý nghĩa trong phạm vi issuer; không giả định một giá trị sub duy nhất trên toàn bộ các OP. Nếu OP cấp pairwise subject, cùng một người có thể có sub khác nhau ở các client hoặc sector.

Membership cần có trạng thái và vòng đời rõ ràng:

- **active:** người dùng hiện được phép tham gia tenant theo policy.
- **suspended:** quyền truy cập tạm dừng; request phải bị từ chối theo chính sách.
- **revoked/removed:** membership đã bị thu hồi hoặc xóa.
- **pending/invited:** chưa được phép truy cập cho đến khi hoàn tất quy trình chấp nhận và xác minh.

Không suy ra membership chỉ từ việc người dùng biết tenant ID hoặc có thể chọn tenant đó trong giao diện.

## Luồng chuyển tenant an toàn

Một luồng phổ biến bắt đầu từ principal đã đăng nhập và lấy danh sách tenant mà server xác nhận người dùng có thể truy cập.

1. Người dùng mở bộ chọn tenant.
2. Backend trả danh sách tenant khả dụng dựa trên membership hiện tại; danh sách không phải bằng chứng authorization cuối cùng.
3. Người dùng chọn tenant đích.
4. Client gửi yêu cầu chuyển tenant đến backend bằng session hiện tại.
5. Backend xác minh session, subject, membership, trạng thái tenant và policy tại thời điểm chuyển.
6. Backend tạo tenant context mới; có thể tạo session ID mới hoặc xoay session ID để ngăn session fixation/context confusion.
7. Backend làm mất hiệu lực state/cache thuộc tenant trước và trả kết quả chuyển đổi.
8. Các request tiếp theo được kiểm tra theo tenant context mới ở mọi endpoint.

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant App as Ứng dụng
    participant API as Backend
    participant DB as Identity/Membership store
    U->>App: Chọn Tenant B
    App->>API: POST /session/tenant
    API->>API: Xác minh session và subject
    API->>DB: Kiểm tra membership tại Tenant B
    DB-->>API: Membership active và quyền hiện tại
    API->>API: Tạo tenant context mới, xoay session ID
    API-->>App: Tenant context B đã được chấp nhận
    App->>API: Request nghiệp vụ trong Tenant B
    API->>API: Kiểm tra tenant context và policy
    API-->>App: Response thuộc Tenant B
~~~

Backend cần kiểm tra membership mỗi lần chuyển tenant. Nếu membership bị thu hồi giữa lúc danh sách được tải và lúc người dùng chọn, request chuyển phải bị từ chối. Danh sách tenant ở giao diện có thể cũ; quyết định cuối cùng luôn thuộc server.

## Không tin tenant ID do client tự chọn

Client có thể gửi tenant ID trong URL, path, header hoặc body để chỉ ra tài nguyên/ngữ cảnh mong muốn. Giá trị đó chỉ là **selector** để server xác định yêu cầu; nó không chứng minh người dùng có quyền truy cập tenant.

Ví dụ request:

~~~http
POST /api/session/tenant
Content-Type: application/json
Cookie: app_session=<opaque-session>

{
  "tenant_id": "tenant-b"
}
~~~

Backend phải xác minh:

- Session hiện tại còn hợp lệ và chưa bị thu hồi.
- Principal trong session được xác định từ kết quả xác thực đáng tin cậy.
- Principal có membership active tại tenant-b.
- Tenant đang hoạt động và không bị khóa theo policy.
- Vai trò/permission tại tenant-b cho phép sử dụng ứng dụng hoặc tính năng cần thiết.
- Việc chuyển tenant không vi phạm policy như giới hạn vùng, hợp đồng hoặc yêu cầu step-up.

Không được chỉ kiểm tra rằng tenant ID tồn tại. Không chấp nhận tenant context từ header như X-Tenant-ID nếu header đó chưa được backend xác minh và ràng buộc với session. Nếu gateway thêm header nội bộ, gateway phải xóa giá trị cùng tên do caller gửi và chỉ chuyển giá trị đã xác minh qua kênh tin cậy.

Tenant ID trong URL có thể giúp định tuyến hoặc chọn đối tượng, nhưng mọi thao tác đọc/ghi vẫn cần kiểm tra membership và quyền trên resource cụ thể. Đây là cách ngăn IDOR và truy cập chéo tenant.

## Ràng buộc tenant context vào session

Session ứng dụng cần biểu diễn rõ principal và tenant đang hoạt động. Một session record có thể chứa tham chiếu:

~~~json
{
  "session_id": "opaque-session-reference",
  "issuer": "https://identity.example.test/",
  "subject": "sub-opaque-123",
  "active_tenant_id": "tenant-b",
  "membership_version": 42,
  "created_at": "2026-12-04T10:00:00Z"
}
~~~

Đây là dữ liệu minh họa. Không nhất thiết phải lưu toàn bộ claim trong session; chỉ lưu tham chiếu và trạng thái cần thiết. Backend cần bảo vệ session store và không để client tự sửa active_tenant_id hoặc membership_version.

Khi chuyển tenant:

- Xác minh membership mới từ nguồn có thẩm quyền.
- Cập nhật tenant context theo một thao tác nguyên tử.
- Xoay session ID hoặc tạo session context mới theo mô hình session.
- Xóa cache, state và dữ liệu tạm thuộc tenant cũ.
- Kiểm tra request đang chạy dở để không ghi kết quả tenant cũ vào context mới.
- Ghi audit event với principal, tenant cũ, tenant mới, thời điểm và kết quả; không ghi token.

Nếu ứng dụng dùng session cookie, cookie nên chứa opaque session identifier và có thuộc tính Secure, HttpOnly, SameSite phù hợp. Không nhúng toàn bộ tenant membership hoặc access token vào cookie tự quản lý nếu không có nhu cầu và thiết kế bảo vệ tương ứng.

## Ràng buộc tenant vào access token

Trong một số kiến trúc, access token có thể chứa claim tenant hoặc được phát hành riêng theo tenant/resource. Claim như tenant_id thường là claim riêng của profile/provider, không phải một bảo đảm chung rằng mọi OAuth/OIDC token đều có tenant context.

Nếu token chứa tenant context, resource server phải xác minh:

1. Chữ ký hoặc trạng thái token theo đúng token profile.
2. Issuer và audience dành cho chính API.
3. Thời hạn, loại token và các claim bắt buộc.
4. Tenant claim được phát hành bởi issuer đáng tin cậy và có cấu trúc hợp lệ.
5. Subject có membership/quyền tại tenant đó theo policy hiện tại.
6. Tenant của tài nguyên được truy cập khớp với tenant context đã xác minh.

Không tin tenant_id do client thêm vào request để ghi đè claim trong token. Nếu token được cấp cho Tenant A, không được dùng token đó để yêu cầu Tenant B chỉ bằng cách đổi header hoặc path.

### Token riêng theo tenant hoặc token đa tenant

Hai cách triển khai thường gặp:

| Mô hình | Đặc điểm | Điều cần kiểm soát |
|---|---|---|
| Token gắn với một tenant | Token có audience/resource hoặc tenant context cụ thể | Khi chuyển tenant có thể cần authorization/token exchange mới; không tái sử dụng token cũ |
| Token cho nhiều tenant | Token đại diện cho client/subject có thể truy cập nhiều tenant | Resource server phải xác minh membership và policy cho từng request; phạm vi token không được hiểu là quyền toàn cục |

Token gắn một tenant thường dễ kiểm soát phạm vi hơn. Token đa tenant có thể thuận tiện nhưng tăng rủi ro nếu resource server dựa vào một claim rộng hoặc không kiểm tra tenant của từng đối tượng.

Không tự thêm tenant ID vào token ở client. Chỉ authorization server hoặc thành phần phát hành token được tin cậy mới có thể tạo claim có ý nghĩa bảo mật.

## Khi chuyển tenant cần token mới hay không?

Điều này phụ thuộc cách token được thiết kế:

- Nếu access token chỉ cấp cho API chung và authorization được quyết định theo membership server-side ở mỗi request, có thể giữ token hiện tại trong khi cập nhật tenant context của session, nếu policy cho phép.
- Nếu token gắn tenant cụ thể trong audience, scope hoặc claim, chuyển tenant thường cần token mới có context đúng.
- Nếu authorization server hỗ trợ Token Exchange, backend có thể đổi token hiện tại lấy token dành cho resource/tenant mới, nhưng chỉ khi policy cho phép và quyền mới không vượt quyền gốc.
- Nếu provider dùng tenant-specific issuer hoặc grant, có thể cần một authorization flow mới theo cấu hình của provider.

Không dùng refresh token gắn với Tenant A để tự xin token có quyền Tenant B nếu authorization server không cấp quyền đó. Refresh token thường kế thừa grant và giới hạn đã được cấp; nó không phải cơ chế tùy ý thay tenant hoặc mở rộng scope.

Nếu cần đổi token, thực hiện ở backend hoặc client theo loại ứng dụng và bảo vệ credential phù hợp. Token cũ cần được xử lý theo chính sách; không xóa token trước khi xác định cách hoàn tất giao dịch chuyển đổi và thu hồi.

## Đổi tài khoản có kiểm soát

Đổi tài khoản nghĩa là thay principal. Ví dụ người dùng đang đăng nhập bằng tài khoản công ty nhưng muốn chuyển sang tài khoản cá nhân. Cần tạo một giao dịch xác thực mới, xác minh kết quả OIDC và thay toàn bộ session/token context của tài khoản cũ.

Một quy trình có thể gồm:

1. Người dùng chọn “Đổi tài khoản”.
2. Ứng dụng chặn request nghiệp vụ mới và đánh dấu session hiện tại đang kết thúc.
3. Hủy session cục bộ hoặc tạo vùng session riêng để tránh trộn dữ liệu hai tài khoản.
4. Xóa token cache và dữ liệu tạm gắn với principal cũ; revoke token nếu người dùng chọn ngắt quyền và provider hỗ trợ.
5. Khởi tạo Authorization Code Flow mới với state, nonce và PKCE mới.
6. Nếu cần yêu cầu OP hiển thị lựa chọn tài khoản, dùng prompt=select_account theo OIDC và khả năng OP hỗ trợ.
7. Xác minh issuer, chữ ký, audience, nonce, thời hạn và các claim cần thiết của ID token mới.
8. Tạo principal/session mới và tải membership từ nguồn có thẩm quyền.
9. Không mang tenant context, role, token hoặc cache của tài khoản cũ sang tài khoản mới.

~~~mermaid
flowchart TD
    A[Người dùng chọn đổi tài khoản] --> B[Chặn request mới]
    B --> C[Kết thúc hoặc cô lập session cũ]
    C --> D[Xóa token cache và state cũ]
    D --> E[Authorization Code Flow mới]
    E --> F[Xác minh ID token và issuer]
    F --> G[Tải membership của principal mới]
    G --> H[Tạo session và tenant context mới]
    H --> I[Cho phép request theo principal mới]
~~~

### Vai trò của prompt trong OIDC

OIDC định nghĩa các giá trị prompt như:

- **select_account:** yêu cầu OP cho người dùng chọn tài khoản.
- **login:** yêu cầu OP thực hiện đăng nhập lại.
- **consent:** yêu cầu OP hiển thị bước consent theo quy tắc.
- **none:** yêu cầu xử lý không tương tác; nếu cần tương tác thì OP trả lỗi phù hợp.

prompt=select_account giúp yêu cầu lựa chọn tài khoản nhưng không phải mọi OP đều có cùng trải nghiệm hoặc cùng tập tài khoản hiển thị. Nó không thay thế việc xác minh ID token và không bảo đảm tài khoản được chọn có membership trong tenant mong muốn.

prompt=login yêu cầu xác thực lại nhưng không nhất thiết làm người dùng chọn một tài khoản khác. Nếu sản phẩm cần đổi tài khoản, phải có lựa chọn account rõ ràng và kiểm tra principal mới.

Không được dùng prompt=none như cách ép chuyển tài khoản. Nếu OP đang có phiên SSO và trả kết quả cho cùng subject, client phải xử lý theo giao dịch và policy; không tự diễn giải thành tài khoản khác.

## Trường hợp mỗi tenant dùng một Identity Provider

Một số hệ thống cho phép từng tenant kết nối OP/IdP riêng. Khi đó tenant selection có thể dẫn đến lựa chọn issuer khác nhau. Đây là trường hợp cần kiểm soát chặt để tránh issuer mix-up hoặc đăng nhập nhầm tổ chức.

Các nguyên tắc:

- Duy trì danh sách issuer được phép cho từng tenant từ cấu hình quản trị đáng tin cậy.
- Không lấy issuer URL tùy ý từ query parameter rồi tự động discovery và tin cậy.
- Gắn authorization transaction với issuer, client, redirect URI, state, nonce và PKCE đã chọn.
- Xác minh issuer trong ID token khớp chính xác với issuer đã chọn cho giao dịch.
- Lấy JWKS và metadata từ nguồn tin cậy theo issuer đã đăng ký; không dùng khóa của issuer khác.
- Nếu authorization response hỗ trợ issuer identification theo RFC 9207, kiểm tra issuer response khớp với giao dịch đã khởi tạo.
- Dùng subject trong phạm vi issuer; không ghép tài khoản giữa các issuer chỉ vì email giống nhau.
- Kiểm tra membership của subject đối với tenant sau khi xác thực thành công.

Nếu người dùng đổi tenant và tenant mới dùng IdP khác, ứng dụng phải khởi tạo authorization transaction mới theo issuer đã cấu hình cho tenant đó. Không tái sử dụng callback hoặc state của giao dịch cũ.

## Quản lý token và refresh khi chuyển tenant hoặc tài khoản

Token cache cần gắn với đúng principal, issuer, client, audience/resource và tenant context nếu token bị ràng buộc theo tenant. Không dùng một cache key chung chỉ dựa trên client ID hoặc username.

Một cache key có thể dựa trên các thành phần:

~~~text
issuer | subject | client_id | audience | tenant_context | grant_id
~~~

Đây là gợi ý thiết kế, không phải format bắt buộc. Cache cần bảo vệ dữ liệu và có TTL phù hợp.

Khi chuyển tenant:

- Xác định token hiện tại có gắn tenant cụ thể không.
- Nếu cần token mới, lấy token theo grant/policy hợp lệ.
- Không dùng refresh token cũ để mở rộng quyền ngoài grant.
- Xóa cache token hoặc dữ liệu không còn phù hợp với tenant mới.
- Không cho request đang chạy dùng token hoặc tenant context đã cũ sau khi chuyển.

Khi đổi tài khoản:

- Tách hoàn toàn token cache của principal cũ và mới.
- Không cho refresh token của tài khoản cũ cấp token trong session tài khoản mới.
- Hủy tác vụ nền hoặc job gắn với principal cũ theo chính sách.
- Thu hồi grant/token cũ nếu mục tiêu là disconnect hoặc sự cố credential.
- Không ghi token vào audit để chứng minh đã đổi tài khoản.

## Cách ly dữ liệu và cache giữa tenant

Lỗi đa tenant thường xảy ra không phải ở bước đăng nhập mà ở cache, truy vấn dữ liệu, file tạm và tác vụ nền. Mọi lớp cần giữ tenant context đã được xác minh:

| Thành phần | Rủi ro | Kiểm soát |
|---|---|---|
| Database | Query quên điều kiện tenant | Ràng buộc tenant trong policy/query; có thể dùng row-level security khi phù hợp |
| Cache | Dùng chung key giữa Tenant A và B | Thêm tenant và subject/resource vào cache key |
| Object storage | URL/file tham chiếu không kiểm tra tenant | Kiểm tra ownership và quyền trước khi cấp URL hoặc tải file |
| Search index | Bộ lọc tenant bị thiếu | Áp dụng filter tenant ở server, không tin filter do client gửi |
| Message queue | Event thiếu tenant context hoặc bị sửa | Gắn tenant ID đã xác minh vào event metadata và kiểm tra ở consumer |
| Background job | Job dùng context của request trước | Truyền tenant context tường minh và xác minh lại khi thực thi |
| Session/UI state | Dữ liệu tenant cũ còn hiển thị sau switch | Reset state, query cache và subscription theo tenant |
| CDN/report/export | File xuất hoặc báo cáo bị chia sẻ nhầm | Gắn owner/tenant, thời hạn và kiểm tra quyền khi truy cập |

Không chỉ dựa vào tenant ID do client gửi trong câu truy vấn. Backend phải lấy tenant context từ session/token đã xác minh và kiểm tra tài nguyên thuộc tenant đó. Với các hệ thống có nhiều worker, context phải được truyền tường minh qua message/job thay vì dựa vào biến toàn cục hoặc trạng thái thread còn sót.

## Xử lý membership bị thu hồi trong phiên

Membership có thể thay đổi khi người dùng đang đăng nhập. Ví dụ quản trị viên xóa người dùng khỏi Tenant A hoặc tenant bị đình chỉ. Session và access token đã phát hành có thể chứa thông tin cũ.

Tùy mức nhạy cảm, hệ thống có thể:

- Kiểm tra membership/policy tại mỗi request nhạy cảm.
- Dùng membership version hoặc tenant policy version để phát hiện trạng thái cũ.
- Dùng introspection hoặc trạng thái grant/session khi cần thu hồi nhanh.
- Phát sự kiện cập nhật để vô hiệu hóa cache/session ở các node.
- Dùng access token TTL ngắn để giới hạn thời gian tồn tại của claim cũ.
- Chặn request ngay khi tenant bị đình chỉ hoặc membership bị thu hồi theo policy.

JWT tự chứa không tự biết membership vừa bị thay đổi. Nếu resource server chỉ kiểm tra chữ ký và exp, token cũ có thể tiếp tục được chấp nhận cho đến khi hết hạn. Với dữ liệu hoặc giao dịch nhạy cảm, cần cơ chế kiểm tra trạng thái hiện tại ở phía server.

## Bảo vệ thao tác chuyển tenant và đổi tài khoản

Endpoint chuyển tenant và đổi tài khoản làm thay đổi security context, vì vậy phải được bảo vệ:

- Dùng POST hoặc phương thức thay đổi trạng thái phù hợp; không chuyển tenant bằng GET có thể bị kích hoạt từ trang ngoài.
- Bảo vệ CSRF nếu session dựa trên cookie.
- Kiểm tra Origin/Referer theo policy và dùng CSRF token khi cần.
- Ràng buộc thao tác với session hiện tại và chống replay request nếu quy trình yêu cầu.
- Xoay session ID khi thay đổi security context.
- Không cho phép open redirect sau callback hoặc logout.
- Không đưa access token, refresh token hoặc ID token vào URL.
- Audit tenant switch/account switch với kết quả và lý do; không ghi credential.
- Hiển thị rõ tenant/tài khoản đang hoạt động để người dùng nhận biết ngữ cảnh.

Với mobile, thao tác đổi tài khoản cần xóa token và state thuộc tài khoản trước khỏi vùng ứng dụng, đồng thời xử lý phiên SSO của system browser theo UX và policy. Xóa token trong app không nhất thiết kết thúc phiên SSO dùng chung của browser.

## Ví dụ: nền tảng quản lý dự án

Một người dùng có tài khoản tại một OP và là thành viên của hai tenant:

- Tenant Alpha: role project-viewer.
- Tenant Beta: role project-editor.

Khi người dùng đăng nhập, ứng dụng xác minh ID token và dùng issuer+sub để tìm membership. Người dùng chọn Tenant Beta. Backend kiểm tra membership active, tạo tenant context Beta và xoay session ID. Request đọc/ghi sau đó phải được kiểm tra theo quyền project-editor tại Beta.

Nếu người dùng thay đổi URL thành Tenant Alpha, server không được tiếp tục dùng quyền project-editor của Beta. Backend xác định tenant context hiện tại và yêu cầu chuyển tenant hợp lệ; sau khi chuyển, quyền được tải theo membership Alpha. Nếu membership Alpha bị thu hồi, request chuyển phải bị từ chối.

Khi người dùng chọn đổi sang tài khoản khác, ứng dụng kết thúc session hiện tại, xóa token cache và khởi tạo OIDC flow mới. Sau khi xác minh principal mới, backend tải membership mới. Không có role, cache, refresh token hoặc tenant context của tài khoản cũ được dùng trong session mới.

## Những lỗi thường gặp

- Coi chuyển tenant và đổi tài khoản là cùng một thao tác.
- Tin tenant ID do client gửi mà không kiểm tra membership.
- Chỉ kiểm tra tenant tồn tại mà không kiểm tra trạng thái và quyền của subject.
- Dùng role của tenant cũ sau khi chuyển sang tenant mới.
- Dùng email làm định danh duy nhất giữa các issuer.
- Cho phép tenant ID trong header ghi đè tenant context đã xác minh.
- Tái sử dụng access token gắn Tenant A cho API/resource của Tenant B.
- Dùng refresh token cũ để tự mở rộng tenant hoặc scope.
- Không xoay session ID khi security context thay đổi.
- Giữ cache, query state hoặc file tạm của tenant trước sau khi switch.
- Không xác minh issuer khi mỗi tenant có IdP riêng.
- Cho rằng prompt=login luôn cho phép chọn tài khoản khác.
- Cho rằng prompt=select_account bảo đảm tài khoản có membership trong tenant.
- Không xử lý membership bị thu hồi khi session hoặc JWT vẫn còn hiệu lực.
- Chỉ kiểm thử chuyển tenant thành công mà không kiểm thử truy cập chéo tenant.

## Checklist triển khai

- [ ] Phân biệt tenant switch và account switch trong UX/API.
- [ ] Dùng issuer+sub đã xác minh để xác định principal.
- [ ] Lưu membership riêng theo principal và tenant; role không tự kế thừa giữa tenant.
- [ ] Tạo danh sách tenant từ dữ liệu server; xác minh lại khi người dùng chọn.
- [ ] Không tin tenant ID trong URL/header/body như bằng chứng authorization.
- [ ] Ràng buộc active tenant vào session hoặc token context do server kiểm soát.
- [ ] Xoay session ID và xóa cache/state khi thay đổi security context.
- [ ] Kiểm tra audience và tenant binding của access token tại resource server.
- [ ] Dùng token mới hoặc token exchange khi policy/provider yêu cầu tenant-specific token.
- [ ] Không dùng refresh token để mở rộng quyền ngoài grant.
- [ ] Với IdP riêng theo tenant, dùng issuer allowlist và ràng buộc giao dịch với issuer đã chọn.
- [ ] Dùng prompt=select_account khi cần yêu cầu OP hiển thị lựa chọn tài khoản; vẫn xác minh principal mới.
- [ ] Cách ly cache, database, object storage, search, queue và background job theo tenant.
- [ ] Có cơ chế phát hiện membership/tenant policy bị thay đổi và thu hồi trạng thái cũ.
- [ ] Bảo vệ endpoint switch khỏi CSRF, replay và open redirect.
- [ ] Audit chuyển tenant/đổi tài khoản mà không ghi token hoặc claim nhạy cảm không cần thiết.
- [ ] Kiểm thử âm tính để bảo đảm không truy cập được dữ liệu tenant khác.

## Tự kiểm tra

1. Tenant switch khác account switch ở principal và security context như thế nào?
2. Vì sao tenant ID do client gửi chỉ là selector chứ không phải bằng chứng quyền truy cập?
3. Vì sao cần tách identity khỏi membership trong mô hình nhiều tenant?
4. Khi access token gắn Tenant A, điều gì phải xảy ra nếu client gửi request đến Tenant B?
5. Khi nào chuyển tenant cần access token mới hoặc token exchange?
6. prompt=select_account và prompt=login khác nhau như thế nào?
7. Nếu mỗi tenant dùng một OP riêng, cần kiểm soát issuer và authorization transaction ra sao?
8. Vì sao phải xóa cache/query state khi chuyển tenant hoặc đổi tài khoản?
9. Làm thế nào để xử lý membership bị thu hồi trong khi JWT cũ vẫn còn hiệu lực?
10. Những lớp nào cần tenant isolation ngoài database?

Người học nắm vững bài này khi có thể thiết kế quy trình tenant switch và account switch riêng biệt, xác minh membership ở server, ràng buộc tenant vào session/token đúng cách, cô lập cache và dữ liệu, đồng thời ngăn quyền hoặc credential của ngữ cảnh cũ bị sử dụng sau khi chuyển đổi.
