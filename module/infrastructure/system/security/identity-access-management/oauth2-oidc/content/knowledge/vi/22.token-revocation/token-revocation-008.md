# Xử lý khi token bị lộ

Trong module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**, ta phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect (OIDC) dùng cho xác thực, rồi áp dụng authorization code, PKCE, scope, access token và ID token cho ứng dụng web, mobile và dịch vụ. Bài này tập trung vào cách ứng phó khi token bị lộ: xác định thông tin nào đã bị ảnh hưởng, chặn khả năng sử dụng token, thu hồi các thông tin xác thực liên quan, kiểm tra phạm vi truy cập và khôi phục hoạt động an toàn.

Các nguyên tắc dưới đây áp dụng cho mọi ngôn ngữ và nền tảng. Cách gọi API thu hồi hoặc quản lý phiên cụ thể phụ thuộc authorization server, identity provider và thư viện mà hệ thống sử dụng.

## Vì sao token bị lộ cần được xử lý như sự cố bảo mật?

Access token dạng bearer cho phép bên đang nắm giữ token sử dụng quyền được cấp, miễn là token còn hiệu lực và các điều kiện xác minh được đáp ứng. Kẻ tấn công không nhất thiết phải biết mật khẩu của người dùng. Nếu token có scope rộng, thời hạn dài hoặc audience bao phủ nhiều dịch vụ, tác động có thể lan ra ngoài ứng dụng nơi token bị lộ.

Token có thể bị lộ qua nhiều đường: ghi vào log hoặc hệ thống theo dõi lỗi, đưa vào URL, lưu trong vùng lưu trữ phía trình duyệt có thể bị mã độc đọc, gửi nhầm qua ticket hoặc tin nhắn, lộ trong ảnh chụp màn hình, bị lấy từ thiết bị thất lạc, hoặc bị truy cập bởi tiến trình và tiện ích không đáng tin. Refresh token thường có giá trị cao vì có thể dùng để xin access token mới. Cookie phiên bị lộ cũng có thể cho phép chiếm phiên dù không có token OAuth trực tiếp.

Không phải mọi loại token đều có cùng tác động:

| Thông tin bị lộ | Rủi ro chính | Hành động cần xem xét |
|---|---|---|
| Access token | Truy cập API trong phạm vi audience, scope và thời hạn của token. | Thu hồi token nếu có thể; vô hiệu hóa tại resource server hoặc chờ hết hạn theo chính sách rủi ro; rà soát hoạt động API. |
| Refresh token | Xin access token mới và có thể duy trì quyền truy cập lâu dài. | Thu hồi refresh token hoặc cả nhóm token liên quan; kết thúc grant/phiên theo chính sách; yêu cầu xác thực lại. |
| ID token | Lộ thông tin xác thực hoặc claim; có thể bị dùng sai nếu ứng dụng xử lý ID token như bằng chứng đăng nhập có thể phát lại. | Đánh giá phiên OIDC của client, kết thúc phiên ứng dụng và thu hồi các access/refresh token liên quan. Không dùng ID token làm access token. |
| Cookie phiên ứng dụng | Chiếm phiên đã đăng nhập mà không cần lặp lại quy trình xác thực. | Vô hiệu hóa phiên phía máy chủ, cookie và thông tin làm mới liên quan; yêu cầu đăng nhập lại. |
| Client secret hoặc thông tin xác thực của ứng dụng | Kẻ tấn công có thể hoạt động dưới danh tính client hoặc xin token theo quyền client. | Vô hiệu hóa và thay thông tin xác thực, kiểm tra grant và token được phát hành cho client. |
| Khóa riêng dùng ký token | Có thể tạo token giả mạo mang chữ ký được resource server tin cậy. | Xử lý như sự cố khóa ký: loại khóa bị xâm phạm khỏi vùng tin cậy, luân chuyển khóa và đánh giá token đã ký bằng khóa đó. |

Một token có thể không còn được dùng ở một API nhưng vẫn được chấp nhận ở API khác nếu các dịch vụ có chính sách xác minh, cache hoặc cơ chế thu hồi khác nhau. Vì vậy cần xác định toàn bộ nơi tin cậy token trước khi kết thúc sự cố.

## Quy trình ứng phó khi phát hiện token bị lộ

### 1. Xác nhận và khoanh vùng sự cố

Ghi nhận thời điểm phát hiện, nguồn phát hiện, ứng dụng hoặc thiết bị liên quan, người dùng hay client, issuer, audience, scope, thời điểm phát hành và hết hạn nếu có. Nếu token có `jti` hoặc `kid`, ghi nhận các định danh đó. Không sao chép token nguyên vẹn vào ticket, chat, log hoặc báo cáo. Khi cần đối chiếu, dùng mã sự kiện hoặc dấu vân tay một chiều được thiết kế cho mục đích điều tra; hạn chế người có quyền truy cập dữ liệu sự cố.

Xác định token thuộc môi trường nào, ai phát hành, thành phần nào chấp nhận token và token còn khả năng sử dụng hay không. Tìm các bản sao trong log, hệ thống phân tích, kho lưu trữ, lịch sử trình duyệt, pipeline hoặc công cụ hỗ trợ. Việc xóa bản sao khỏi nơi lộ là cần thiết nhưng không thay thế việc thu hồi: bên khác có thể đã sao chép token trước đó.

Phân loại mức độ dựa trên quyền mà token mang, thời hạn còn lại, audience, loại dữ liệu có thể truy cập, khả năng phát hành token mới và dấu hiệu token đã bị sử dụng trái phép. Nếu chưa xác định được phạm vi, xử lý theo giả định token có thể đã bị sao chép và ưu tiên chặn quyền truy cập.

### 2. Chặn nguồn rò rỉ và bảo vệ tài khoản liên quan

Khắc phục nguyên nhân khiến token bị lộ: xóa token khỏi log hoặc kho chia sẻ theo quy trình xử lý dữ liệu nhạy cảm, sửa cấu hình logging, gỡ bản build hoặc artifact chứa bí mật, bảo vệ thiết bị bị mất, đóng phiên của thiết bị đáng ngờ hoặc cô lập máy bị xâm nhập. Nếu token xuất phát từ một ứng dụng hoặc tiến trình bị kiểm soát, chỉ thu hồi token mà không xử lý nguồn xâm nhập sẽ khiến token mới tiếp tục bị lấy cắp.

Nếu tài khoản người dùng có dấu hiệu bị chiếm quyền, áp dụng quy trình bảo vệ tài khoản tương ứng: kết thúc các phiên đáng ngờ, kiểm tra phương thức xác thực, thu hồi grant không còn tin cậy và yêu cầu xác thực lại. Đổi mật khẩu có thể cần thiết khi mật khẩu cũng bị lộ, nhưng đổi mật khẩu không tự động làm mọi access token, refresh token hoặc phiên ứng dụng mất hiệu lực.

### 3. Thu hồi token tại authorization server

OAuth 2.0 Token Revocation (RFC 7009) định nghĩa endpoint để client yêu cầu authorization server thu hồi token. Client gửi yêu cầu qua HTTPS, xác thực theo cách máy chủ yêu cầu và chỉ rõ token cần thu hồi; một số triển khai hỗ trợ thêm gợi ý loại token qua `token_type_hint`. Không gửi token qua URL hoặc query string.

Ví dụ minh họa ở mức giao thức:

```http
POST /oauth/revoke HTTP/1.1
Host: auth.example.test
Authorization: Basic <client-credentials>
Content-Type: application/x-www-form-urlencoded

token=<url-encoded-token>&token_type_hint=refresh_token
```

Đây là ví dụ cấu trúc, không phải endpoint hay cách xác thực dùng chung cho mọi nhà cung cấp. Hãy lấy địa chỉ endpoint và phương thức xác thực client từ metadata hoặc cấu hình đáng tin cậy của authorization server. Token phải được truyền trong phần thân yêu cầu qua TLS; bảo vệ log ở cả client lẫn máy chủ để không ghi lại giá trị này.

Theo RFC 7009, phản hồi thành công không cho client biết token có tồn tại hay đã được thu hồi trước đó hay không. Vì vậy không diễn giải phản hồi thành công như bằng chứng rằng token chắc chắn đã được sử dụng, hoặc rằng mọi resource server đã lập tức ngừng chấp nhận token. Hành vi thu hồi token liên quan, grant và phiên có thể phụ thuộc chính sách của authorization server.

Khi refresh token bị lộ, thu hồi nó thường là ưu tiên cao vì nó có thể tạo access token mới. Nếu hệ thống hỗ trợ refresh token rotation, cần thu hồi cả nhóm/family liên quan khi phát hiện việc sử dụng lại refresh token cũ theo chính sách phát hiện replay. Xác minh cách nhà cung cấp xử lý các access token đã phát hành từ refresh token đó; đừng giả định mọi token con tự động bị vô hiệu hóa.

### 4. Vô hiệu hóa access token ở resource server

Khả năng thu hồi tức thời phụ thuộc loại access token và cách resource server xác minh:

- **Opaque/reference token:** resource server thường hỏi authorization server qua introspection để biết token còn `active` hay không. Khi authorization server đánh dấu token không còn hoạt động, các lần introspection tiếp theo có thể từ chối token. Cache kết quả introspection vẫn có thể tạo một khoảng trễ.
- **JWT tự xác minh:** resource server thường kiểm tra chữ ký và claim cục bộ bằng khóa công khai. Nếu JWT còn chữ ký hợp lệ và chưa hết hạn, nó có thể tiếp tục được chấp nhận dù authorization server đã ghi nhận yêu cầu thu hồi. Cần có cơ chế kiểm tra bổ sung nếu yêu cầu vô hiệu hóa trước `exp`.

Các cách triển khai kiểm tra bổ sung gồm:

| Cơ chế | Cách hoạt động | Điểm cần cân nhắc |
|---|---|---|
| Denylist theo token | Resource server kiểm tra `jti` đã bị thu hồi hay chưa. | Chỉ dùng khi issuer bảo đảm `jti` duy nhất trong phạm vi phù hợp; khóa tra cứu nên gắn với issuer và giữ đến khi token hết hạn. Claim `jti` không mặc định có mặt trong mọi JWT. |
| Introspection hoặc tra cứu trạng thái tập trung | API hỏi authorization server hoặc dịch vụ trạng thái trước khi chấp nhận token. | Tăng khả năng thu hồi tập trung nhưng tạo độ trễ, tải và phụ thuộc vào dịch vụ trạng thái; cần chính sách cache và lỗi rõ ràng. |
| Sự kiện thu hồi phân phối | Authorization server phát sự kiện để API gateway và resource server cập nhật trạng thái chặn. | Cần xác nhận sự kiện được xác thực, phân phối tin cậy, xử lý lặp và không bị bỏ sót. |
| Thời hạn access token ngắn | Giới hạn thời gian token bị lộ có thể được sử dụng. | Giảm cửa sổ rủi ro nhưng không thu hồi ngay token đã phát hành. |

Nếu dùng denylist, lưu định danh như cặp `(iss, jti)` thay vì token thô. Đặt thời gian sống của bản ghi đến ít nhất thời điểm token hết hạn cộng sai lệch đồng hồ cho phép. Nếu token không có định danh ổn định, cần chọn cơ chế khác; không tự tạo một parser hoặc quy tắc nhận dạng token riêng.

Với hệ thống yêu cầu phản ứng nhanh, hãy xác định rõ độ trễ tối đa từ lúc thu hồi đến lúc mọi resource server từ chối token. Bao gồm cả cache tại API gateway, service mesh, thư viện xác minh và các tiến trình xử lý nền. Khi dịch vụ kiểm tra trạng thái không khả dụng, chính sách fail-open hay fail-closed phải được quyết định theo mức độ nhạy cảm của tài nguyên; quyền truy cập dữ liệu nhạy cảm thường cần ưu tiên từ chối khi không thể xác minh trạng thái.

### 5. Kết thúc phiên ứng dụng và phiên OIDC

Thu hồi OAuth token và đăng xuất khỏi ứng dụng là hai thao tác liên quan nhưng không đồng nhất. Ứng dụng có thể duy trì cookie phiên riêng sau khi access token bị thu hồi; ngược lại, đăng xuất khỏi giao diện có thể chỉ xóa cookie cục bộ mà refresh token phía máy chủ vẫn còn hiệu lực.

Khi xử lý sự cố, cần kết thúc phiên phía máy chủ, vô hiệu hóa cookie hoặc session identifier, thu hồi refresh token và grant theo chính sách, đồng thời yêu cầu đăng nhập lại trên thiết bị đáng ngờ. Nếu dùng OIDC, kiểm tra cơ chế logout mà identity provider và relying party hỗ trợ, bao gồm việc thông báo kết thúc phiên liên quan khi phù hợp. Logout không tự thay thế việc thu hồi access token.

ID token là assertion về kết quả xác thực dành cho OIDC client. Nó không phải access token và không được gửi đến resource server để gọi API. Khi ID token bị lộ, đánh giá khả năng phát lại trong quy trình đăng nhập của client, kiểm tra cách client quản lý nonce và phiên, kết thúc phiên ứng dụng nếu cần, rồi xử lý access token và refresh token liên quan bằng cơ chế thu hồi tương ứng. Không giả định có một endpoint thu hồi ID token tương đương endpoint thu hồi access token.

### 6. Thay thông tin xác thực hoặc xử lý sự cố khóa ký

Nếu client secret, private key của client hoặc thông tin xác thực máy chủ bị lộ, vô hiệu hóa thông tin cũ và cấp thông tin mới theo quy trình quản lý bí mật. Kiểm tra client đã xin những token nào, grant nào còn hiệu lực và quyền nào cần thu hồi. Triển khai thay đổi an toàn để không tạo khoảng thời gian mà cả thông tin cũ lẫn mới đều có quyền vượt mức cần thiết.

Nếu **khóa riêng ký JWT** bị xâm phạm, sự cố nghiêm trọng hơn việc lộ một access token: kẻ tấn công có thể tạo token giả mang chữ ký từ khóa đó. Cần ngừng tin khóa bị xâm phạm, phát hành khóa mới, cập nhật JWKS và cấu hình xác minh, đồng thời xử lý cache khóa ở tất cả resource server. Việc chỉ xóa khóa khỏi JWKS chưa đủ nếu dịch vụ vẫn giữ khóa công khai cũ trong cache hoặc có cấu hình dự phòng tiếp tục tin khóa đó.

Luân chuyển khóa ký có thể làm mất hiệu lực trên diện rộng các token hợp lệ được ký bằng khóa cũ, vì vậy phải phối hợp với issuer và các dịch vụ nhận token. Trong tình huống khóa riêng bị xâm phạm, ưu tiên loại bỏ khóa khỏi vùng tin cậy dù điều đó buộc người dùng hoặc client phải xác thực lại. Không dùng luân chuyển khóa ký như biện pháp mặc định để thu hồi riêng một access token bị lộ; hãy dùng cơ chế thu hồi ở cấp token, grant hoặc phiên khi khóa ký vẫn an toàn.

## Ví dụ: refresh token bị lộ từ một thiết bị

Giả sử nhóm vận hành phát hiện refresh token của một người dùng xuất hiện trong log chẩn đoán. Nhóm cần xử lý theo thứ tự sau:

1. Hạn chế quyền truy cập vào log, dừng luồng ghi token mới và xác định môi trường, issuer, client, người dùng cùng thời điểm lộ. Không sao chép giá trị token vào báo cáo.
2. Xác định thiết bị hoặc phiên đã tạo log. Nếu thiết bị có dấu hiệu bị kiểm soát, cô lập hoặc thu hồi quyền của thiết bị trước khi cấp thông tin xác thực mới.
3. Dùng client hợp lệ gọi endpoint revocation để thu hồi refresh token. Nếu nhà cung cấp hỗ trợ thu hồi token family hoặc grant, áp dụng theo chính sách sự cố.
4. Kết thúc phiên ứng dụng liên quan và yêu cầu người dùng xác thực lại trên thiết bị đáng tin cậy. Kiểm tra các access token đã phát hành từ refresh token đó và xác định cơ chế khiến API từ chối chúng.
5. Rà soát log truy cập để tìm việc refresh hoặc gọi API bất thường trong khoảng thời gian token có thể đã bị lộ. Đối chiếu `sub`, `client_id`, audience, scope, `jti` nếu có, thời điểm và địa chỉ nguồn theo chính sách riêng tư.
6. Sửa cấu hình để log không ghi token, xóa hoặc hạn chế các bản sao theo quy trình lưu trữ, rồi kiểm thử rằng token cũ không thể tạo phiên hoặc quyền truy cập mới.

Nếu chỉ xóa dòng log mà không thu hồi refresh token, người đã sao chép token vẫn có thể sử dụng nó. Nếu chỉ thu hồi refresh token nhưng giữ nguyên thiết bị đang bị xâm nhập, token mới có thể tiếp tục bị lấy cắp sau lần đăng nhập tiếp theo.

## Theo dõi và xác nhận sự cố đã được khống chế

Sau khi áp dụng biện pháp thu hồi, xác minh từ góc nhìn của từng thành phần nhận token. Thử dùng token cũ trong một môi trường kiểm thử được kiểm soát và xác nhận API từ chối đúng cách. Kiểm tra cả access token, refresh token, phiên ứng dụng và các dịch vụ phụ thuộc; đừng dùng token thật trong lệnh thử nghiệm hoặc công cụ chia sẻ.

Theo dõi các dấu hiệu như refresh token bị sử dụng lại, đăng nhập từ thiết bị hoặc vị trí bất thường, yêu cầu API vượt khỏi hành vi thông thường, lỗi xác minh tăng đột biến và truy cập tiếp tục sau thời điểm thu hồi. Ghi lại thời điểm từng resource server nhận thông tin thu hồi để đo độ trễ thực tế. Nếu có dịch vụ không nhận được cập nhật, xử lý như một phần còn mở của sự cố.

Chỉ kết thúc sự cố khi nguồn rò rỉ đã được kiểm soát, thông tin xác thực bị ảnh hưởng đã được thu hồi hoặc thay thế, các dịch vụ nhận token đã áp dụng trạng thái mới, phiên liên quan đã được xử lý và hoạt động đáng ngờ đã được đánh giá. Lưu bằng chứng điều tra theo chính sách bảo mật và lưu giữ dữ liệu; không giữ token thô như bằng chứng.

## Phòng ngừa để giảm khả năng token bị lộ

- Giữ access token trong bộ nhớ khi phù hợp; tránh lưu token dài hạn ở vùng JavaScript có thể đọc nếu kiến trúc hỗ trợ lựa chọn an toàn hơn. Với ứng dụng native, dùng kho lưu trữ an toàn của hệ điều hành.
- Với cookie phiên, dùng `Secure`, `HttpOnly` và `SameSite` phù hợp; bảo vệ các thao tác thay đổi trạng thái khỏi CSRF. Các thuộc tính cookie không tự bảo vệ access token lưu ở nơi khác.
- Không đưa token vào URL, query string, analytics, crash report, telemetry hoặc log. Che dữ liệu nhạy cảm ở cả phía client, gateway và server.
- Dùng authorization code với PKCE cho ứng dụng phù hợp; giới hạn scope, audience và thời hạn token theo nhu cầu. Không cấp refresh token nếu ứng dụng không cần quyền truy cập kéo dài.
- Bật refresh token rotation và phát hiện reuse nếu authorization server hỗ trợ; bảo vệ refresh token tốt hơn access token do khả năng tạo token mới.
- Cân nhắc access token ràng buộc người gửi như mTLS hoặc DPoP khi hệ sinh thái hỗ trợ. Cơ chế này giảm khả năng kẻ khác dùng token bị sao chép độc lập, nhưng không thay thế xử lý thu hồi khi thiết bị hoặc khóa ràng buộc bị xâm phạm.
- Xây dựng và diễn tập quy trình thu hồi: biết endpoint, quyền gọi, chủ sở hữu, độ trễ cache, cách kết thúc phiên và cách xử lý khi authorization server không sẵn sàng.
- Cấp quyền tối thiểu cho client và người dùng; tách audience giữa các API để token lộ ở một nơi không mặc nhiên có quyền trên mọi dịch vụ.

Việc xử lý token bị lộ hiệu quả đòi hỏi phối hợp giữa authorization server, OIDC client, API gateway, resource server và hệ thống quản lý phiên. Hãy xác định rõ token nào bị ảnh hưởng, thu hồi đúng cấp, xác nhận mọi nơi nhận token đã từ chối thông tin cũ và loại bỏ nguyên nhân rò rỉ trước khi cấp lại quyền truy cập.
