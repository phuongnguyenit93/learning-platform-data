# Thu hồi session khi xảy ra sự cố credential

Khi mật khẩu hoặc thông tin xác thực của người dùng bị lộ, đội ngũ vận hành cần chấm dứt những phiên đăng nhập mà kẻ tấn công có thể đang sử dụng. Việc này được gọi là thu hồi session. Nếu chỉ yêu cầu người dùng đổi mật khẩu mà các session cũ vẫn còn hiệu lực, người đang nắm cookie phiên hoặc refresh token bị đánh cắp có thể tiếp tục truy cập.

Thu hồi session là một phần của quy trình ứng phó sự cố credential. Nó cần phối hợp với việc xác minh phạm vi lộ lọt, đặt lại mật khẩu khi cần, bảo vệ phương thức khôi phục tài khoản, kiểm tra MFA và ghi nhận hoạt động đáng ngờ. Password hashing bảo vệ mật khẩu đã lưu trước nguy cơ đoán ngoại tuyến; session revocation xử lý quyền truy cập đã được cấp sau khi xác thực. Hai lớp này giải quyết hai giai đoạn khác nhau của vòng đời thông tin xác thực.

## 1. Hiểu đúng những gì cần thu hồi

Một tài khoản có thể có nhiều loại thông tin cho phép tiếp tục truy cập. Thu hồi một cookie trong trình duyệt không nhất thiết thu hồi token khác trên thiết bị khác hoặc token đã được sao chép ra ngoài.

| Thành phần | Vai trò | Cách thu hồi thường dùng |
|---|---|---|
| Session cookie và session server-side | Đại diện cho phiên đăng nhập của trình duyệt | Xóa hoặc đánh dấu session ID hết hiệu lực trong kho session; gửi cookie hết hạn cho trình duyệt hiện tại |
| Opaque access token | Token ngẫu nhiên được máy chủ tra cứu | Đánh dấu token bị thu hồi hoặc xóa bản ghi token |
| JWT access token | Token tự chứa thông tin xác thực, thường được xác minh bằng chữ ký | Dùng danh sách thu hồi, phiên bản token/tài khoản hoặc kiểm tra trạng thái tập trung; nếu không có kiểm tra này, token thường còn hiệu lực đến `exp` |
| Refresh token | Dùng để cấp access token mới | Thu hồi refresh token và toàn bộ token family liên quan khi có dấu hiệu bị đánh cắp |
| Remember-me token | Duy trì đăng nhập lâu dài trên thiết bị | Thu hồi token và bản ghi thiết bị tương ứng |
| API key hoặc personal access token | Cấp quyền truy cập cho ứng dụng hoặc tích hợp | Thu hồi đúng key bị ảnh hưởng; xem xét toàn bộ key nếu phạm vi lộ lọt không rõ |
| Recovery code hoặc yếu tố khôi phục | Cho phép khôi phục hoặc vượt qua một bước xác minh | Vô hiệu hóa mã đã dùng hoặc nghi bị lộ; tạo lại bộ mã và yêu cầu xác minh chủ tài khoản |

Session, access token và refresh token có vòng đời khác nhau. Một hệ thống có thể thu hồi session cookie nhưng vẫn để refresh token hoạt động; khi đó thiết bị cũ có thể nhận access token mới. Vì vậy, trước khi thao tác, cần lập danh sách tất cả cơ chế cấp và duy trì quyền truy cập của ứng dụng.

## 2. Phân biệt sự cố mật khẩu và sự cố session

Không phải mọi sự cố credential đều có cùng nguyên nhân. Cách xử lý cần dựa trên bằng chứng và phạm vi ảnh hưởng:

- **Mật khẩu bị lộ hoặc hash bị đánh cắp:** kẻ tấn công có thể thử mật khẩu trực tuyến hoặc đoán hash ngoại tuyến. Đánh giá mức độ yếu của mật khẩu và cấu hình KDF, yêu cầu đặt lại mật khẩu khi cần, thu hồi session và refresh token, đồng thời kiểm tra các tài khoản có thể dùng lại mật khẩu.
- **Cookie session hoặc access token bị đánh cắp:** kẻ tấn công có thể đã có quyền truy cập mà không cần biết mật khẩu. Thu hồi token/session bị ảnh hưởng ngay, điều tra cách token bị lộ và cân nhắc buộc xác thực lại. Đổi mật khẩu đơn thuần không đảm bảo token đã bị đánh cắp mất hiệu lực.
- **Refresh token bị đánh cắp:** kẻ tấn công có thể tiếp tục lấy access token mới. Thu hồi refresh token và các token con trong cùng family, kiểm tra việc xoay vòng token và phát hiện tái sử dụng token cũ.
- **Tài khoản bị chiếm quyền:** xác minh cả mật khẩu, email/số điện thoại khôi phục, MFA, thiết bị tin cậy, API key và quyền quản trị. Kẻ tấn công có thể đã thay đổi các phương thức khôi phục để giữ quyền truy cập sau khi mật khẩu được đổi.
- **Chỉ có nhiều lần đăng nhập sai:** đây là tín hiệu cần điều tra, chưa tự nó chứng minh tài khoản đã bị chiếm quyền. Áp dụng rate limit và xác minh bổ sung theo chính sách, tránh khóa tài khoản hợp lệ hàng loạt mà không có đánh giá.

Khi cơ sở dữ liệu chứa password hash bị lộ, không được giả định rằng mọi mật khẩu đều đã bị giải mã. Tuy vậy, cần đánh giá thuật toán, tham số, salt, pepper và độ phổ biến của mật khẩu yếu để xác định mức độ khẩn cấp. Việc thu hồi session không thay thế quy trình xử lý lộ dữ liệu hash.

## 3. Chuẩn bị cơ chế thu hồi trước sự cố

Thu hồi session chỉ đáng tin cậy khi ứng dụng có thể nhận biết một phiên đã hết hiệu lực ở mọi instance. Cần thiết kế cơ chế này trước khi có sự cố.

### Session lưu phía máy chủ

Với session server-side, cookie thường mang một session ID ngẫu nhiên, khó đoán. Máy chủ tra cứu session ID trong kho dữ liệu để lấy trạng thái đăng nhập. Khi thu hồi, hệ thống xóa bản ghi hoặc đặt trạng thái `revoked`, đồng thời bảo đảm mọi instance đều nhìn thấy thay đổi.

Một số nguyên tắc thiết kế:

- Sinh session ID bằng bộ sinh số ngẫu nhiên mật mã và đủ entropy.
- Lưu session ID trong cookie có thuộc tính `Secure`, `HttpOnly` và `SameSite` phù hợp; giới hạn `Path` và `Domain` ở mức cần thiết.
- Có thời gian hết hạn tuyệt đối và thời gian hết hạn do không hoạt động.
- Xoay session ID sau đăng nhập, nâng quyền hoặc thay đổi trạng thái xác thực để giảm nguy cơ session fixation.
- Có chỉ mục hoặc cơ chế truy vấn để thu hồi toàn bộ session của một tài khoản mà không cần biết từng cookie đang nằm trên thiết bị nào.
- Nếu lưu token ở dạng có thể tra cứu, cân nhắc chỉ lưu digest của token trong kho dữ liệu; không ghi giá trị bearer token thô vào log.

Xóa cookie ở trình duyệt hiện tại chỉ làm trình duyệt đó ngừng gửi cookie. Nếu bản ghi session phía máy chủ vẫn còn hiệu lực, cookie đã sao chép ở thiết bị khác vẫn có thể sử dụng được. Do đó, thao tác thu hồi phải vô hiệu hóa trạng thái phía máy chủ; việc gửi `Set-Cookie` hết hạn chỉ là bước dọn dữ liệu ở client.

### JWT và token tự chứa

JWT access token thường được xác minh bằng chữ ký và trường thời hạn `exp`. Nếu mọi request chỉ kiểm tra chữ ký và thời hạn, máy chủ không có thông tin mới để biết token vừa bị thu hồi. Token đó có thể tiếp tục dùng đến khi hết hạn.

Các cách triển khai phổ biến:

- **Access token thời hạn ngắn:** giảm khoảng thời gian token bị đánh cắp còn sử dụng được. Cần cân bằng giữa mức độ rủi ro, trải nghiệm người dùng và tải cấp token.
- **Denylist theo `jti`:** lưu mã định danh token bị thu hồi đến khi token hết hạn. Mỗi request cần tra cứu trạng thái hoặc dùng cache có đồng bộ; không đưa token nguyên vẹn vào denylist.
- **Token version hoặc session version:** lưu một phiên bản hiện hành cho tài khoản. Token mang phiên bản được cấp; khi thu hồi tất cả phiên, tăng phiên bản. Middleware so sánh phiên bản token với giá trị hiện hành.
- **Kiểm tra trạng thái tập trung:** API gateway hoặc dịch vụ xác thực tra cứu trạng thái token/session. Cách này cho hiệu lực thu hồi nhanh nhưng bổ sung dependency và độ trễ cho request.

Chỉ tăng `token_version` có hiệu quả nếu mọi đường xác thực đều kiểm tra phiên bản mới nhất hoặc một cache có giới hạn trễ rõ ràng. Nếu một dịch vụ vẫn chấp nhận JWT chỉ dựa trên chữ ký, token cũ vẫn có thể đi qua dịch vụ đó.

### Refresh token rotation

Refresh token nên được xoay vòng mỗi khi sử dụng. Máy chủ lưu trạng thái token family, đánh dấu token cũ đã dùng và cấp token mới. Nếu một token cũ bị dùng lại sau khi đã xoay vòng, đây có thể là dấu hiệu token bị sao chép. Khi phát hiện reuse, thu hồi family tương ứng và yêu cầu người dùng xác thực lại.

Kho refresh token cần hỗ trợ thu hồi theo tài khoản, thiết bị và family. Việc thu hồi phải đồng bộ với các dịch vụ cấp token để kẻ tấn công không thể dùng refresh token cũ tạo access token mới sau khi sự cố được xử lý.

## 4. Quy trình thu hồi khi phát hiện sự cố

Quy trình dưới đây áp dụng cho sự cố đã có cơ sở tin cậy rằng thông tin xác thực hoặc session có thể bị lộ. Các bước cụ thể cần được điều chỉnh theo hệ thống và mức độ ảnh hưởng.

1. **Xác nhận tín hiệu và phạm vi:** xác định tài khoản, loại token, thời điểm bắt đầu, nguồn phát hiện và các hệ thống liên quan. Bảo toàn log cần thiết theo quy trình điều tra, nhưng không sao chép token bí mật vào ticket hoặc kênh trao đổi.
2. **Ngăn truy cập tiếp diễn:** thu hồi session, access token có thể thu hồi, refresh token family và remember-me token bị ảnh hưởng. Nếu phạm vi không thể xác định, áp dụng thu hồi toàn bộ session của tài khoản.
3. **Bảo vệ khả năng khôi phục:** xác minh chủ tài khoản qua kênh đáng tin cậy. Nếu mật khẩu bị lộ hoặc có nguy cơ bị đoán, yêu cầu đặt lại mật khẩu; vô hiệu hóa recovery code nghi bị lộ và rà soát MFA, email/số điện thoại khôi phục.
4. **Kiểm tra quyền truy cập bổ sung:** xem xét API key, personal access token, thiết bị tin cậy, quyền ứng dụng bên thứ ba và thay đổi thông tin tài khoản. Thu hồi các quyền cấp thêm có liên quan.
5. **Xác nhận hiệu lực thu hồi:** thử truy cập bằng session cũ và refresh token cũ trong môi trường kiểm soát. Kiểm tra trên nhiều instance, gateway và vùng triển khai để bảo đảm không còn đường xác thực chấp nhận token.
6. **Theo dõi tái sử dụng:** tìm các request tiếp tục dùng token đã thu hồi, lần đăng nhập mới từ nguồn bất thường và nỗ lực khôi phục quyền truy cập. Gắn sự kiện với mã sự cố để điều tra.
7. **Khôi phục an toàn:** hướng dẫn người dùng đăng nhập lại qua quy trình xác minh phù hợp, tạo session mới và theo dõi tài khoản trong khoảng thời gian tăng cường.
8. **Đóng sự cố và cải tiến:** ghi lại nguyên nhân, phạm vi, thời gian từ phát hiện đến thu hồi, số session/token đã vô hiệu hóa và các điểm cần cải thiện.

Thứ tự có thể cần thay đổi khi tài khoản quản trị hoặc hệ thống cấp token bị chiếm quyền. Ví dụ, nếu khóa ký JWT bị lộ, thu hồi từng session theo tài khoản có thể không đủ; cần phối hợp xoay vòng khóa ký, vô hiệu hóa khóa cũ ở mọi verifier và đánh giá tác động tới toàn bộ token đã ký bằng khóa đó. Đây là thao tác phạm vi rộng, cần kế hoạch chuyển khóa và kiểm tra dịch vụ phụ thuộc.

## 5. Thực hiện thu hồi theo tài khoản

Với session server-side, một thao tác thu hồi tất cả session của tài khoản có thể được mô tả như sau:

```text
function revokeAllSessions(accountId, incidentId):
    begin transaction
        increment account.sessionVersion
        mark all active sessions for accountId as revoked
        revoke all active refresh-token families for accountId
        record security event(accountId, incidentId, "sessions_revoked")
    commit transaction

    publish account-session-revoked event(accountId, sessionVersion)
    invalidate related caches on every application instance
```

Đây là pseudocode để minh họa thứ tự và dữ liệu cần cập nhật. Triển khai thật cần bảo đảm các thao tác ghi có tính nguyên tử hoặc có cơ chế khôi phục nhất quán. Nếu cơ sở dữ liệu và message broker không thể tham gia cùng một transaction, có thể dùng transactional outbox để bảo đảm sự kiện thu hồi được phát đi sau khi transaction đã commit.

Khi có nhiều instance, không nên chỉ xóa session trong bộ nhớ của một máy. Các instance cần dùng kho session chung hoặc nhận sự kiện vô hiệu hóa có độ tin cậy cao. Cache phải có TTL giới hạn; nếu sự kiện bị mất, cache không được tiếp tục chấp nhận session cũ vô thời hạn. Với thao tác bảo mật quan trọng, cần có cơ chế retry, quan sát lỗi đồng bộ và cách xử lý khi không thể xác nhận trạng thái thu hồi.

### Xử lý request đang chạy đồng thời

Một request có thể đã xác minh session trước khi lệnh thu hồi hoàn tất và tiếp tục xử lý sau đó. Với thao tác nhạy cảm như đổi email, đổi mật khẩu, thêm MFA hoặc chuyển tiền, ứng dụng có thể cần kiểm tra lại phiên bản session ngay trước khi ghi thay đổi. Đối với các request thông thường, xác định rõ thời điểm hiệu lực thu hồi và độ trễ đồng bộ tối đa mà hệ thống chấp nhận.

Nếu sử dụng token version, cập nhật phiên bản phải được ghi bền vững trước khi thông báo thu hồi được phát. Nếu middleware đọc phiên bản từ cache, cần làm rõ cách cache được invalidation và hành vi khi không thể truy vấn trạng thái. Một thiết kế ưu tiên an toàn có thể từ chối thao tác nhạy cảm khi không xác minh được trạng thái session; quyết định này cần cân nhắc khả năng sẵn sàng của hệ thống.

## 6. Kiểm thử hiệu lực thu hồi

Không coi việc API trả về thành công cho lệnh revoke là bằng chứng rằng tất cả token đã vô hiệu hóa. Cần kiểm thử từ góc nhìn của một client đang giữ token cũ.

| Tình huống kiểm thử | Kết quả mong đợi |
|---|---|
| Thu hồi một session cụ thể | Cookie/session đó không còn truy cập được; session khác vẫn hoạt động nếu chính sách cho phép |
| Thu hồi tất cả session của tài khoản | Mọi session server-side của tài khoản bị từ chối trên tất cả instance |
| Dùng lại access token đã thu hồi | Gateway/API từ chối token theo cơ chế revocation đã chọn |
| Dùng refresh token cũ sau khi thu hồi | Không thể cấp access token mới |
| Dùng token cũ của refresh-token family đã bị revoke | Toàn bộ family tiếp tục bị từ chối |
| Cache một instance chưa nhận sự kiện | Cache hết hiệu lực trong giới hạn đã thiết kế; không được chấp nhận session vô thời hạn |
| Request nhạy cảm đang chạy đồng thời với revoke | Kiểm tra lại trạng thái theo chính sách trước khi ghi thay đổi quan trọng |
| Người dùng đăng nhập lại sau khi revoke | Chỉ cấp session mới sau khi xác minh thông tin xác thực và bước bổ sung cần thiết |
| Cookie cũ vẫn còn trong trình duyệt | Máy chủ vẫn từ chối cookie đó dù client chưa xóa cookie |
| Token ký bằng khóa cũ sau khi xoay khóa | Bị từ chối tại mọi verifier sau thời điểm chuyển đổi đã công bố |

Nên ghi nhận thời gian từ khi yêu cầu thu hồi được chấp nhận đến khi request dùng token cũ bị từ chối trên instance cuối cùng. Đây là **độ trễ thu hồi**. Đặt mục tiêu rõ cho độ trễ này, theo dõi p95/p99 và phát cảnh báo nếu cơ chế đồng bộ trạng thái bị chậm hoặc lỗi.

## 7. Giám sát và lưu bằng chứng

Các metric vận hành có thể gồm:

| Metric | Ý nghĩa |
|---|---|
| `session_revocations_total` | Số thao tác thu hồi theo phạm vi và kết quả |
| `active_sessions` | Số session đang hoạt động, có thể phân nhóm theo ứng dụng hoặc môi trường |
| `refresh_token_revocations_total` | Số refresh token hoặc token family bị thu hồi |
| `revocation_propagation_seconds` | Thời gian để mọi instance nhận trạng thái thu hồi |
| `revoked_token_reuse_total` | Số lần token đã thu hồi tiếp tục được gửi lên |
| `session_store_errors_total` | Lỗi đọc, ghi hoặc xóa trạng thái session |
| `session_cache_invalidation_errors_total` | Lỗi đồng bộ hoặc vô hiệu hóa cache |

Metric chỉ nên dùng nhãn có tập giá trị nhỏ như `result`, `scope`, `application` hoặc `environment`. Không gắn session ID, token, email hoặc account ID vào nhãn. Log sự kiện có thể chứa account ID nội bộ nếu cần điều tra và được bảo vệ đúng mức, nhưng tuyệt đối không ghi bearer token, cookie, refresh token hoặc secret. Ghi lại ai hoặc hệ thống nào khởi tạo lệnh revoke, lý do, phạm vi, thời điểm, mã sự cố và kết quả xác nhận.

Một cảnh báo nên được phát khi lệnh thu hồi thất bại, trạng thái thu hồi không lan truyền trong thời hạn mục tiêu, kho session không khả dụng hoặc token đã thu hồi vẫn được chấp nhận. Nếu phát hiện token cũ tiếp tục được sử dụng, điều tra khả năng client còn giữ token, cache chưa đồng bộ, verifier bỏ qua kiểm tra trạng thái hoặc có đường API khác không dùng cùng middleware.

## 8. Những sai lầm thường gặp

- **Chỉ xóa cookie trên trình duyệt:** token đã sao chép ở thiết bị khác vẫn có thể hợp lệ nếu session phía máy chủ chưa bị thu hồi.
- **Chỉ đổi mật khẩu:** access token hoặc refresh token đang hoạt động có thể vẫn cấp quyền truy cập.
- **Chỉ thu hồi access token:** refresh token còn hiệu lực có thể tạo token mới.
- **Chỉ thu hồi trên một instance:** các máy khác hoặc cache khác vẫn có thể chấp nhận session cũ.
- **Dùng JWT dài hạn không có cơ chế thu hồi:** token bị đánh cắp có thể dùng đến hết hạn.
- **Tin rằng tăng token version tự động vô hiệu hóa JWT:** mọi verifier phải thực sự kiểm tra phiên bản hiện hành.
- **Không kiểm tra phương thức khôi phục:** kẻ tấn công có thể lấy lại quyền truy cập bằng email, recovery code hoặc MFA đã bị thay đổi.
- **Ghi token vào log để điều tra:** log trở thành một nguồn chứa credential mới có thể bị lộ.
- **Không kiểm thử độ trễ thu hồi:** trạng thái có thể lan truyền chậm và tạo một khoảng thời gian token cũ vẫn được chấp nhận.

## 9. Tiêu chí hoàn tất xử lý

Một sự cố thu hồi session chỉ nên được đánh dấu đã xử lý khi nhóm phụ trách có bằng chứng rằng:

- Đã xác định loại credential và phạm vi session/token bị ảnh hưởng.
- Session, access token có cơ chế thu hồi, refresh token family và token duy trì đăng nhập liên quan đã bị vô hiệu hóa.
- Trạng thái thu hồi đã lan truyền tới tất cả instance, gateway và verifier liên quan trong thời hạn mục tiêu.
- Các request dùng token cũ bị từ chối; người dùng chỉ có thể tạo session mới sau quy trình xác minh phù hợp.
- Mật khẩu, MFA, phương thức khôi phục, API key và quyền ứng dụng đã được rà soát theo phạm vi sự cố.
- Log và bằng chứng được bảo toàn mà không lưu bí mật xác thực thô.
- Người dùng và bộ phận trực nhận được hướng dẫn cần thiết; có theo dõi hoạt động bất thường sau khôi phục.
- Nguyên nhân gốc, phạm vi ảnh hưởng, thời gian thu hồi và hành động cải tiến đã được ghi lại.

Thu hồi session hiệu quả cần được thiết kế như một khả năng nền tảng của hệ thống xác thực, sau đó được diễn tập định kỳ. Khi sự cố xảy ra, đội ngũ có thể nhanh chóng cắt quyền truy cập đã cấp, xác nhận mọi thành phần đều từ chối token cũ và giúp người dùng khôi phục tài khoản một cách an toàn.
