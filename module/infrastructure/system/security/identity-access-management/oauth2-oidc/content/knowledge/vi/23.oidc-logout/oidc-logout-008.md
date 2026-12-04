# Logout nhiều ứng dụng và rủi ro không đồng bộ

Trong hệ thống Single Sign-On (SSO), người dùng có thể đăng nhập một lần tại OpenID Provider (OP) rồi truy cập nhiều ứng dụng, gọi là Relying Party (RP). Mỗi RP thường tạo phiên cục bộ riêng để phục vụ request. Khi người dùng đăng xuất, việc kết thúc phiên ở một RP không tự động xóa phiên tại các RP còn lại. Nếu trạng thái logout không được truyền và xử lý nhất quán, người dùng có thể đã logout khỏi portal nhưng vẫn mở được ứng dụng báo cáo, hoặc một phiên cũ tiếp tục truy cập API sau khi người dùng nghĩ rằng họ đã đăng xuất khỏi mọi nơi.

OIDC cung cấp các cơ chế để OP thông báo logout tới RP, nổi bật là **Front-Channel Logout** và **Back-Channel Logout**. Hai cơ chế có cách truyền thông báo, độ tin cậy và giới hạn khác nhau. Hệ thống cần kết hợp chúng với quản lý phiên cục bộ, token revocation, xử lý sự kiện lặp và khả năng phục hồi khi một ứng dụng tạm thời không hoạt động.

Trong module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`, bài học này tập trung vào logout giữa nhiều ứng dụng và rủi ro không đồng bộ trong hệ thống web, mobile và dịch vụ. Các khái niệm áp dụng ở mức giao thức và kiến trúc tổng quát; không phụ thuộc Java, Spring hoặc Spring Security.

## 1. Vì sao logout một ứng dụng chưa đủ?

Giả sử một công ty có ba RP cùng dùng một OP:

- `portal`: cổng nhân viên.
- `expenses`: ứng dụng quản lý chi phí.
- `reports`: ứng dụng báo cáo.

Người dùng đăng nhập qua OP. OP duy trì phiên SSO; mỗi RP nhận kết quả xác thực và tạo session riêng. Trạng thái có thể hình dung như sau:

| Thành phần | Trạng thái phiên |
| --- | --- |
| OP | SSO session `sid-81` còn hoạt động. |
| Portal | Local session `portal-session-A` đang hoạt động. |
| Expenses | Local session `expenses-session-B` đang hoạt động. |
| Reports | Local session `reports-session-C` đang hoạt động. |

Khi người dùng logout tại portal, portal có thể xóa `portal-session-A` và điều hướng đến OP để kết thúc SSO session. Nếu OP không thông báo hoặc `expenses` và `reports` không xử lý thông báo logout, hai local session kia có thể tiếp tục tồn tại.

Hậu quả phụ thuộc kiến trúc:

- Người dùng vẫn mở được ứng dụng khác bằng cookie/session cũ.
- Một tab hoặc thiết bị khác vẫn hiển thị dữ liệu đã tải.
- API tiếp tục chấp nhận access token còn hiệu lực.
- Background job vẫn chạy bằng credential đã lưu.
- Người dùng nghĩ đã logout toàn bộ nhưng một ứng dụng vẫn có thể được truy cập.

Vì vậy, logout nhiều ứng dụng là bài toán phối hợp nhiều vòng đời độc lập: phiên OP, phiên cục bộ của từng RP, access token, refresh token, cache và tác vụ nền.

## 2. Phân biệt các phạm vi logout

| Cơ chế | Phạm vi | Ý nghĩa |
| --- | --- | --- |
| Local logout | Một RP | RP hủy session và cookie do chính nó quản lý. |
| RP-Initiated Logout | RP yêu cầu OP kết thúc phiên SSO | RP điều hướng user-agent đến `end_session_endpoint` theo OIDC RP-Initiated Logout. |
| Front-Channel Logout | OP thông báo tới RP qua trình duyệt | OP điều hướng hoặc tải logout URI của RP trong user-agent. |
| Back-Channel Logout | OP gửi thông báo trực tiếp tới RP | OP gửi Logout Token tới back-channel logout URI đã đăng ký. |
| Token revocation | Token hoặc grant theo hỗ trợ của AS | AS vô hiệu hóa token; resource server cần cơ chế nhận biết trạng thái. |

Các cơ chế có thể được kết hợp. Ví dụ, người dùng chọn logout tại portal; portal hủy phiên local, khởi tạo RP-Initiated Logout; OP kết thúc SSO session và gửi Back-Channel Logout tới các RP đã đăng ký. Portal vẫn cần tự xử lý local logout vì không nên phụ thuộc vào việc OP gửi thông báo quay lại chính nó.

Logout notification không đồng nghĩa với token revocation. Nếu API chấp nhận JWT access token bằng cách xác minh chữ ký cục bộ, token có thể còn được chấp nhận đến `exp` dù phiên RP đã bị xóa. Cần có chính sách riêng cho token lifetime, introspection, denylist hoặc cơ chế vô hiệu hóa khác nếu yêu cầu chấm dứt quyền truy cập sớm.

## 3. Front-Channel Logout hoạt động như thế nào?

Front-Channel Logout sử dụng user-agent để OP thông báo logout tới RP. RP đăng ký `frontchannel_logout_uri` trong cấu hình client. Khi OP kết thúc một phiên, OP có thể tải URI này trong iframe hoặc điều hướng theo cơ chế front-channel mà OP hỗ trợ.

Luồng khái quát:

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant OP as OpenID Provider
    participant B as Trình duyệt
    participant RP1 as Portal RP
    participant RP2 as Expenses RP
    U->>OP: Khởi tạo logout SSO
    OP->>OP: Kết thúc phiên OP
    OP-->>B: Trang logout chứa các front-channel logout request
    B->>RP1: Tải frontchannel_logout_uri
    B->>RP2: Tải frontchannel_logout_uri
    RP1->>RP1: Xác định và hủy local session phù hợp
    RP2->>RP2: Xác định và hủy local session phù hợp
    RP1-->>B: Hoàn tất phản hồi front-channel
    RP2-->>B: Hoàn tất phản hồi front-channel
```

Front-channel có lợi thế là dùng chính trình duyệt đang tham gia SSO và có thể hoạt động với RP không có endpoint server-to-server công khai. Tuy nhiên, việc gửi thông báo phụ thuộc trình duyệt và chính sách cookie.

### Giới hạn của Front-Channel Logout

- Trình duyệt có thể chặn third-party cookie hoặc hạn chế iframe cross-site.
- Người dùng có thể đóng tab hoặc mất kết nối trước khi tất cả RP nhận được thông báo.
- Extension, privacy setting hoặc chính sách trình duyệt có thể ngăn tải logout URI.
- RP có thể không tìm được local session nếu cookie không được gửi trong ngữ cảnh iframe.
- Một RP bị chậm có thể làm trải nghiệm logout kéo dài nếu OP chờ các request front-channel.
- Việc tải URI trong browser không phải bằng chứng rằng RP đã xóa session thành công.

Do đó, front-channel logout hữu ích như một kênh thông báo nhưng không nên là cơ chế duy nhất nếu hệ thống cần bảo đảm thu hồi phiên ở phía server.

## 4. Back-Channel Logout hoạt động như thế nào?

Back-Channel Logout sử dụng giao tiếp server-to-server. OP gửi một Logout Token tới `backchannel_logout_uri` đã đăng ký của RP. RP xác minh token rồi tìm và vô hiệu hóa session tương ứng.

Luồng khái quát:

```mermaid
sequenceDiagram
    participant OP as OpenID Provider
    participant RP1 as Portal RP
    participant RP2 as Expenses RP
    participant RP3 as Reports RP
    OP->>OP: Kết thúc phiên SSO
    par Gửi logout event
        OP->>RP1: POST Logout Token
        RP1->>RP1: Xác minh token và hủy session
    and
        OP->>RP2: POST Logout Token
        RP2->>RP2: Xác minh token và hủy session
    and
        OP->>RP3: POST Logout Token
        RP3->>RP3: Xác minh token và hủy session
    end
    RP1-->>OP: HTTP response
    RP2-->>OP: HTTP response
    RP3-->>OP: HTTP response
```

Back-channel không phụ thuộc trình duyệt của người dùng còn mở hay cookie third-party có được gửi hay không. Nó phù hợp với RP có backend và cần xử lý logout ở server. Tuy vậy, đây vẫn là một thông điệp qua mạng: endpoint có thể timeout, RP có thể ngừng hoạt động, request có thể được gửi lại và trạng thái có thể cập nhật trễ.

Back-channel không tự làm cho mọi ứng dụng logout đồng thời tức thì. OP và RP cần có retry, timeout, idempotency, giám sát và quy trình phục hồi.

## 5. Logout Token và các kiểm tra bắt buộc

Trong OIDC Back-Channel Logout, OP gửi Logout Token dưới dạng JWT trong HTTP POST tới endpoint đã đăng ký. RP phải xác minh Logout Token theo đặc tả Back-Channel Logout, không xử lý nó như một JWT bất kỳ.

Logout Token có các claim quan trọng:

| Claim | Ý nghĩa và cách kiểm tra |
| --- | --- |
| `iss` | Issuer phải khớp chính xác OP tin cậy đã cấu hình. |
| `aud` | Phải chứa `client_id` của RP nhận thông báo. |
| `iat` | Thời điểm phát hành; dùng để kiểm tra token không quá cũ theo policy. |
| `jti` | Định danh duy nhất của Logout Token; hỗ trợ phát hiện và chống xử lý replay. |
| `events` | Phải chứa event type `http://schemas.openid.net/event/backchannel-logout`. |
| `sid` | Định danh phiên OP liên quan nếu có. |
| `sub` | Subject người dùng liên quan nếu có. |

Logout Token phải có `sub` hoặc `sid` ít nhất một trường. Theo đặc tả, Logout Token không được chứa claim `nonce`. RP phải xác minh chữ ký bằng khóa tin cậy của OP, kiểm tra issuer, audience, event claim và các yêu cầu thời gian/định danh trước khi thực hiện logout.

Các kiểm tra nên gồm:

1. Chỉ nhận POST tại back-channel logout URI đã đăng ký.
2. Giải mã JWT theo thư viện đã được kiểm chứng và allowlist thuật toán phù hợp.
3. Xác minh chữ ký bằng JWKS của đúng issuer đã tin cậy; xử lý `kid` không tìm thấy theo quy trình refresh JWKS an toàn.
4. Kiểm tra `iss` khớp chính xác issuer đã cấu hình.
5. Kiểm tra `aud` chứa client ID của RP.
6. Kiểm tra `iat` hợp lý theo clock skew và giới hạn tuổi Logout Token của hệ thống.
7. Kiểm tra `jti` chưa được xử lý trước đó trong phạm vi issuer/client phù hợp.
8. Kiểm tra `events` chứa đúng back-channel logout event URI.
9. Từ chối Logout Token có `nonce`.
10. Yêu cầu có `sid` hoặc `sub`, sau đó xác định phạm vi session cần hủy theo mapping của RP.

Không chấp nhận một request chỉ vì payload có `sub` hoặc `sid`. Kẻ tấn công có thể tự tạo JSON giả nếu RP không xác minh chữ ký và issuer.

## 6. Dùng `sid` và `sub` để tìm đúng phiên

RP cần liên kết phiên local với danh tính và phiên OP khi người dùng đăng nhập. Khi xử lý logout event, RP dùng `sid` và/hoặc `sub` để tìm đúng session.

- `sid` xác định phiên đăng nhập tại OP. Nếu RP lưu `sid` cùng local session, một logout event theo `sid` có thể nhắm đúng phiên tương ứng.
- `sub` xác định subject tại issuer. Nếu event chỉ có `sub`, phạm vi logout có thể rộng hơn và cần theo semantics của OP/spec cùng chính sách session của RP.
- Cặp `(iss, sub)` cần được dùng để tránh nhầm cùng một `sub` giữa các issuer khác nhau.
- Không dùng email hoặc username làm khóa duy nhất để tìm phiên; các thuộc tính này có thể thay đổi hoặc trùng lặp.

Một bản ghi liên kết session có thể chứa:

```text
rp_session_id: portal-session-A
issuer:        https://identity.example.com
subject:       user-184
sid:           sid-81
client_id:     portal-client
created_at:    2026-12-04T09:30:00Z
status:        active
```

Đây là metadata phiên, không phải token. Không cần lưu nguyên Logout Token trong session record. Nếu cần lưu dấu vết sự kiện, chỉ giữ định danh và metadata tối thiểu theo chính sách audit.

### Tránh hủy nhầm phiên mới

Một người dùng có thể logout rồi đăng nhập lại rất nhanh. Nếu một Logout Token cũ đến trễ và RP chỉ xóa mọi session theo `sub`, nó có thể vô tình hủy cả phiên mới vừa được tạo. Khi có `sid`, ưu tiên nhắm đúng phiên đó. Nếu chỉ có `sub`, RP cần áp dụng semantics logout đã thống nhất với OP và kiểm tra thời điểm/quan hệ phiên để tránh xóa vượt phạm vi.

Không tái sử dụng `sid` cho phiên mới. Khi tạo session mới, tạo local session ID mới và ghi mapping riêng. Logout event cũ phải không thể làm sống lại hoặc xóa nhầm trạng thái của session khác.

## 7. Rủi ro không đồng bộ giữa các ứng dụng

Logout phân tán có thể không xảy ra cùng thời điểm. Một số nguyên nhân phổ biến:

| Nguyên nhân | Biểu hiện | Rủi ro |
| --- | --- | --- |
| RP offline hoặc endpoint lỗi | Một ứng dụng không nhận được event. | Phiên cục bộ còn hoạt động. |
| Network timeout | OP không biết RP đã xử lý hay chưa. | Event có thể được retry; RP phải idempotent. |
| Front-channel bị chặn | Browser không tải được iframe/logout URI. | Một số RP không nhận thông báo. |
| Event đến trễ | RP nhận logout sau khi user đã đăng nhập lại. | Có thể hủy nhầm session mới nếu correlation kém. |
| Cache hoặc session replica chậm cập nhật | Một node đã logout, node khác vẫn giữ trạng thái cũ. | Request tiếp tục được chấp nhận trên node chưa đồng bộ. |
| Access token còn hiệu lực | Session RP đã xóa nhưng API vẫn chấp nhận token. | Quyền API tồn tại sau logout. |
| Background job đang chạy | Worker đã lấy credential trước khi logout. | Tác vụ tiếp tục xử lý sau khi người dùng logout. |

Vì vậy, giao diện báo “đã đăng xuất khỏi tất cả ứng dụng” chỉ nên xuất hiện khi hệ thống có bằng chứng phù hợp với cam kết đó. Nếu logout propagation là eventual consistency, cần định nghĩa và truyền đạt giới hạn thời gian đồng bộ thay vì hứa tức thì.

## 8. Xử lý event lặp: idempotency và replay protection

OP có thể gửi lại Logout Token nếu không nhận được phản hồi đúng hạn hoặc không biết RP đã xử lý thành công hay chưa. RP phải xử lý cùng một event nhiều lần mà không gây lỗi.

Thiết kế idempotent:

- Xác minh Logout Token trước khi thay đổi session.
- Lưu `jti` đã xử lý theo issuer/client trong kho có thời hạn phù hợp.
- Nếu `jti` đã được xử lý, trả response thành công theo semantics endpoint mà không lặp side effect nguy hiểm.
- Hủy session là thao tác idempotent: hủy session đã không còn tồn tại vẫn được coi là đã đạt trạng thái mong muốn.
- Cập nhật trạng thái event và session trong transaction hoặc bằng cơ chế nhất quán tương đương.
- Giới hạn thời gian lưu replay record theo cửa sổ nhận event và policy của OP.

Không dùng `jti` chưa xác minh làm khóa tin cậy trước khi xác minh chữ ký. Có thể parse claim để chuẩn bị, nhưng chỉ ghi nhận event là hợp lệ sau khi toàn bộ kiểm tra đạt.

## 9. Retry, timeout và phục hồi khi RP không sẵn sàng

Back-channel endpoint cần phản hồi nhanh và không phụ thuộc vào các tác vụ cleanup kéo dài. Một cách thiết kế là xác minh token, ghi logout event vào hàng đợi bền vững, cập nhật trạng thái session cần vô hiệu hóa và trả HTTP response khi việc tiếp nhận đã được ghi nhận an toàn.

Các nguyên tắc vận hành:

1. Đặt timeout rõ ràng cho kết nối và xử lý.
2. Giới hạn kích thước request và số request theo OP/client.
3. Xác minh token trước khi enqueue sự kiện.
4. Dùng hàng đợi bền vững hoặc transaction để tránh mất event giữa lúc ghi nhận và xử lý.
5. Retry với backoff và jitter ở phía gửi theo hợp đồng OP; tránh retry vô hạn.
6. Hỗ trợ event lặp và xử lý out-of-order.
7. Theo dõi số event nhận, xác minh thất bại, queue depth, thời gian xử lý và session còn tồn tại.
8. Có cơ chế replay/reconciliation nội bộ sau sự cố nếu OP hoặc nền tảng cung cấp khả năng tra cứu trạng thái.

Không trả thành công trước khi event được ghi nhận bền vững nếu hệ thống dựa vào response để OP quyết định retry. Ngược lại, không giữ HTTP request mở để xóa cache, gửi email hoặc gọi nhiều dịch vụ phụ trợ. Tách việc vô hiệu hóa quyền truy cập khỏi công việc hậu xử lý không cần thiết.

## 10. Đồng bộ session trên nhiều node của cùng một RP

Ngay cả một RP cũng có thể chạy trên nhiều node hoặc region. Nếu mỗi node giữ session trong bộ nhớ riêng, logout event xử lý ở node A có thể không làm node B ngừng chấp nhận cookie/session cũ.

Các cách tiếp cận:

- Dùng session store dùng chung hoặc session registry phân tán.
- Dùng session version/revocation marker để các node kiểm tra trạng thái mới.
- Phát invalidation event tới cache/session replica và có TTL giới hạn cho stale entry.
- Khi logout, vô hiệu hóa session ID phía server trước khi xóa cookie ở browser.
- Thiết kế failover sao cho node mới không khôi phục một session đã bị đánh dấu revoked từ snapshot cũ.
- Kiểm thử nhiều region, replica lag, partition và restart.

Sticky session chỉ định tuyến một trình duyệt về cùng node; nó không tự bảo đảm logout trên mọi thiết bị, node hoặc API. Nếu hệ thống dùng cache, cần có chính sách nhất quán và giới hạn thời gian một node có thể dùng trạng thái cũ.

## 11. Logout propagation và access token

Logout event thường nhắm vào phiên đăng nhập của RP. Access token đã phát hành có thể có vòng đời độc lập. Nếu API nhận JWT và chỉ kiểm tra chữ ký, `iss`, `aud`, `exp` và scope, token vẫn có thể hợp lệ sau khi RP xóa session.

Các lựa chọn kiểm soát:

| Cách làm | Tác động | Đánh đổi |
| --- | --- | --- |
| Access token TTL ngắn | Giảm thời gian token còn dùng được sau logout. | Client phải lấy token mới thường xuyên hơn. |
| Opaque token + introspection | API hỏi AS về trạng thái token. | Tăng network call và phụ thuộc AS; cache có thể tạo độ trễ. |
| JWT + denylist/session version | API kiểm tra trạng thái thu hồi bổ sung. | Cần đồng bộ trạng thái và quản lý dữ liệu thu hồi. |
| Refresh token revocation | Ngăn cấp access token mới từ refresh token bị thu hồi. | Không nhất thiết vô hiệu hóa access token đã phát hành. |
| Sender-constrained token | Giảm khả năng token bị đánh cắp được dùng từ nơi khác. | Không thay thế logout/session invalidation. |

Chọn biện pháp theo mức rủi ro và mục tiêu thời gian thu hồi. Ví dụ, hệ thống quản trị hoặc dữ liệu nhạy cảm có thể cần introspection hoặc session version để vô hiệu hóa sớm; API ít rủi ro có thể chấp nhận token TTL ngắn với cửa sổ còn hiệu lực đã đánh giá.

## 12. Logout nhiều thiết bị và nhiều phiên của cùng người dùng

Một subject có thể có nhiều phiên: laptop cá nhân, điện thoại, máy tính dùng chung và nhiều trình duyệt. Logout một `sid` không nhất thiết có nghĩa logout tất cả phiên của subject. Ngược lại, logout theo `sub` có thể có phạm vi rộng hơn một phiên cụ thể.

Ứng dụng cần phân biệt các hành động:

- **Đăng xuất thiết bị hiện tại:** hủy session local và SSO session liên quan nếu chính sách yêu cầu.
- **Đăng xuất một phiên cụ thể:** dùng session identifier tương ứng để nhắm đúng phiên.
- **Đăng xuất tất cả thiết bị:** yêu cầu OP hoặc hệ thống quản lý phiên thu hồi mọi phiên theo khả năng hỗ trợ; RP phải xử lý các thông báo liên quan.
- **Thu hồi quyền ứng dụng:** quản lý grant/token, không chỉ xóa session cookie.

Giao diện quản lý thiết bị nên hiển thị thời điểm hoạt động, thiết bị/phiên và phạm vi thao tác một cách chính xác. Không hứa “đăng xuất mọi thiết bị” nếu chỉ xóa phiên local hiện tại.

## 13. Tách logout khỏi tác vụ nền và cache dữ liệu

Sau logout, một tác vụ nền có thể vẫn chạy vì nó đã được enqueue trước đó hoặc đang giữ access token. Hệ thống cần định nghĩa thao tác nào phải dừng:

- Tác vụ truy cập API thay mặt người dùng có thể cần hủy hoặc kiểm tra lại session/token trước khi thực thi.
- Tác vụ đã hoàn tất hoặc đã được phê duyệt có thể phải tiếp tục theo nghiệp vụ; logout không nhất thiết rollback giao dịch đã cam kết.
- Cache dữ liệu nhạy cảm phía client cần được xóa hoặc khóa khi local session kết thúc.
- Download/export URL đã ký có thể còn hiệu lực đến expiry; cần TTL ngắn hoặc cơ chế thu hồi riêng.
- Worker service-level không gắn với người dùng cần được quản lý bằng workload identity và policy riêng, không dựa vào session người dùng.

Không coi logout là thao tác xóa mọi dữ liệu đã tải hoặc mọi tác vụ đang chạy. Cần phân biệt quyền truy cập mới, tác vụ đã khởi tạo và dữ liệu đã lưu theo chính sách lưu trữ.

## 14. Bảo vệ endpoint Back-Channel Logout

Back-channel endpoint là một API nhận Logout Token từ OP. Nó cần được bảo vệ như một endpoint bảo mật công khai có xác minh token:

- Chỉ nhận request từ issuer/OP đã cấu hình và xác minh chữ ký Logout Token.
- Dùng HTTPS, xác minh TLS và giới hạn phương thức/content type theo đặc tả.
- Kiểm tra kích thước body, rate limit và chống DoS.
- Không tin header `X-Forwarded-*` hoặc định danh nguồn nếu proxy không được cấu hình tin cậy.
- Không log token, cookie, Authorization header hoặc toàn bộ body.
- Từ chối token sai issuer, audience, event, `iat`, `jti`, thiếu `sub`/`sid` hoặc có `nonce`.
- Xử lý replay và event trùng một cách idempotent.
- Phản hồi lỗi phù hợp để OP có thể retry theo giao thức; không tiết lộ chi tiết nội bộ.

IP allowlist có thể là lớp bổ sung nếu OP công bố dải địa chỉ ổn định, nhưng không thay thế chữ ký Logout Token. Một request đến từ IP được phép vẫn phải có token hợp lệ.

## 15. Thiết kế trải nghiệm và thông báo trạng thái

Trong hệ thống nhiều RP, logout có thể hoàn tất theo từng bước. Giao diện nên phân biệt:

- Đã đăng xuất khỏi ứng dụng hiện tại.
- Đã yêu cầu OP kết thúc phiên SSO.
- Các ứng dụng liên quan đã nhận và xử lý logout event (nếu hệ thống có thể xác nhận).
- Một số ứng dụng đang ngoại tuyến hoặc chưa xác nhận trạng thái.
- Token API có thể còn hiệu lực trong một khoảng thời gian theo chính sách.

Không hiển thị trạng thái “Tất cả ứng dụng đã đăng xuất” chỉ dựa vào việc OP trả redirect về RP. Nếu hệ thống không theo dõi xác nhận từ RP khác, chỉ nên thông báo rằng yêu cầu logout SSO đã được gửi hoặc phiên tại ứng dụng hiện tại đã kết thúc.

Với người dùng cuối, thông báo nên ngắn gọn và đưa ra hành động phù hợp, ví dụ yêu cầu đóng các cửa sổ đang mở hoặc liên hệ quản trị viên nếu ứng dụng khác vẫn hiển thị phiên cũ. Không tiết lộ chi tiết nội bộ của issuer, session ID hoặc Logout Token.

## 16. Ví dụ: logout toàn bộ ứng dụng doanh nghiệp

Một nhân viên đang đăng nhập portal, expenses và reports qua cùng OP. Tổ chức yêu cầu khi người dùng chọn “Đăng xuất khỏi tất cả ứng dụng”, mọi phiên server-side liên quan phải bị vô hiệu hóa.

1. Portal xác minh request logout có chủ đích và chống CSRF.
2. Portal hủy session local của chính nó, xóa cookie và tạo RP-Initiated Logout request.
3. OP kết thúc SSO session và tạo Logout Token riêng cho từng RP đã đăng ký back-channel logout.
4. OP gửi Logout Token tới portal, expenses và reports.
5. Mỗi RP xác minh chữ ký, issuer, audience, `iat`, `jti`, event claim và `sid`/`sub`.
6. Mỗi RP ghi nhận `jti` để chống replay, tìm session tương ứng và vô hiệu hóa trong session store dùng chung.
7. Nếu một RP tạm thời offline, OP hoặc hệ thống tích hợp retry theo chính sách. RP xử lý event lặp mà không gây side effect mới.
8. API dùng introspection/session version hoặc access token TTL ngắn để hạn chế token còn hoạt động sau logout.
9. Hệ thống giám sát theo dõi RP chưa xác nhận, thời gian propagation và lỗi xử lý.
10. Portal chỉ thông báo mức độ hoàn tất phù hợp với bằng chứng hiện có.

Nếu OP chỉ hỗ trợ front-channel logout, hệ thống có thể dùng cơ chế đó nhưng phải đánh giá hạn chế browser/iframe/cookie và không tuyên bố bảo đảm tuyệt đối. Với yêu cầu nghiêm ngặt, cần cơ chế server-to-server hoặc session management bổ sung.

## 17. Kiểm thử logout phân tán

Kiểm thử cần mô phỏng không chỉ luồng thành công mà cả sự cố mạng và trạng thái cạnh tranh:

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Người dùng logout tại một RP | Local session RP đó bị vô hiệu hóa ngay. |
| OP gửi Back-Channel Logout hợp lệ | RP hủy đúng session theo `sid`/`sub` và policy. |
| Logout Token sai chữ ký/issuer/audience | Từ chối; không thay đổi session. |
| Logout Token thiếu event hoặc có `nonce` | Từ chối theo đặc tả. |
| Logout Token thiếu cả `sid` và `sub` | Từ chối. |
| Cùng `jti` được gửi nhiều lần | Xử lý idempotent; không gây lỗi hoặc hủy session ngoài phạm vi. |
| Event đến trễ sau khi user đăng nhập lại | Không hủy nhầm session mới nếu event nhắm `sid` cũ. |
| RP offline khi OP gửi event | Có retry/giám sát; RP xử lý khi phục hồi. |
| Browser chặn iframe hoặc third-party cookie | Không coi front-channel là đã thành công; có phương án khác theo policy. |
| Một node session store bị stale | Các node không tiếp tục chấp nhận session đã revoked quá cửa sổ cho phép. |
| JWT access token còn hạn | API xử lý theo TTL/introspection/denylist/session-version đã thiết kế. |
| Nhiều thiết bị cùng subject | Logout một `sid` không vô tình xóa các phiên khác nếu policy không yêu cầu. |

Nên kiểm thử race condition giữa logout và login mới, duplicate delivery, out-of-order event, database/queue outage, cache partition, failover region và phục hồi sau backup. Ghi nhận thời gian từ khi OP kết thúc phiên đến khi mỗi RP và API thực sự từ chối truy cập.

## 18. Checklist triển khai logout nhiều ứng dụng

- [ ] Xác định rõ phạm vi local logout, SSO logout, logout propagation và token revocation.
- [ ] Đăng ký đúng front-channel/back-channel logout URI cho từng RP.
- [ ] Chọn front-channel, back-channel hoặc kết hợp theo yêu cầu độ tin cậy và môi trường.
- [ ] Với Back-Channel Logout, xác minh đầy đủ Logout Token theo đặc tả.
- [ ] Kiểm tra `iss`, `aud`, chữ ký, `iat`, `jti`, `events`, `sub`/`sid`; từ chối `nonce`.
- [ ] Lưu mapping `(issuer, sub, sid)` với local session.
- [ ] Ưu tiên hủy đúng `sid`; xử lý logout theo `sub` theo semantics và policy đã thống nhất.
- [ ] Bảo đảm event lặp được xử lý idempotent và có replay protection.
- [ ] Có timeout, retry, queue bền vững, giám sát và reconciliation khi RP offline.
- [ ] Đồng bộ invalidation qua mọi node, region, cache và session replica.
- [ ] Định nghĩa mục tiêu thời gian propagation và cách thông báo trạng thái cho người dùng.
- [ ] Có chính sách riêng cho access token, refresh token, cache dữ liệu và background job.
- [ ] Không phụ thuộc front-channel/iframe là kênh duy nhất khi cần bảo đảm server-side.
- [ ] Không log Logout Token, token API hoặc session secret.
- [ ] Kiểm thử duplicate, replay, event trễ, login mới, RP offline và token còn hạn.

Logout nhiều ứng dụng là một quy trình phân tán, không phải một lệnh xóa cookie duy nhất. Front-channel giúp OP thông báo qua trình duyệt nhưng chịu ảnh hưởng của browser và cookie policy; back-channel gửi Logout Token trực tiếp tới RP nhưng cần xác minh, retry và xử lý event lặp. Khi mỗi RP liên kết đúng `(iss, sub, sid)`, vô hiệu hóa session trên mọi node và phối hợp riêng với token lifecycle, hệ thống có thể giảm đáng kể nguy cơ phiên cũ còn hoạt động sau khi người dùng logout.
