# Ứng dụng di động và callback được bảo vệ

## 1. Vì sao đăng nhập di động cần thiết kế riêng?

Một ứng dụng di động được cài trên thiết bị do người dùng kiểm soát. Gói cài đặt có thể bị phân tích; những giá trị nhúng trong ứng dụng có thể bị trích xuất. Vì vậy, ứng dụng native thông thường là **public client** trong OAuth/OIDC: nó không thể giữ một client secret dùng chung như một backend đáng tin cậy.

Mô hình phù hợp cho đăng nhập người dùng với Keycloak là Authorization Code flow kết hợp PKCE, sử dụng trình duyệt hoặc phiên xác thực do hệ điều hành cung cấp. Sau khi xác thực, trình duyệt chuyển hướng về một callback mà ứng dụng có quyền xử lý.

Ba ranh giới cần được bảo vệ:

1. Giao dịch đăng nhập phải gắn với đúng ứng dụng và yêu cầu đã khởi tạo.
2. Callback phải được đưa tới đúng nơi, không bị nhận nhầm hoặc giả mạo.
3. Token sau đăng nhập phải được lưu và sử dụng theo vòng đời an toàn trên thiết bị.

Ví dụ xuyên suốt:

```text
Issuer: https://sso.example.com/realms/company
Client ID: training-mobile
Callback ưu tiên: https://links.example.com/oidc/callback
```

Callback HTTPS trong ví dụ phải được cấu hình liên kết ứng dụng ở hệ điều hành; chỉ đăng ký URL trong Keycloak chưa đủ để hệ điều hành mở đúng ứng dụng.

## 2. Kiến trúc đăng nhập bằng trình duyệt hệ thống

```mermaid
sequenceDiagram
    participant App as Ứng dụng di động
    participant OS as Trình duyệt hoặc phiên xác thực hệ điều hành
    participant KC as Keycloak
    participant API as API nghiệp vụ

    App->>App: Tạo state, nonce và PKCE verifier
    App->>OS: Mở authorization request
    OS->>KC: Đăng nhập hoặc dùng SSO hiện có
    KC-->>OS: Redirect callback với code và state
    OS-->>App: Chuyển callback đã liên kết
    App->>App: Kiểm tra giao dịch và callback
    App->>KC: Đổi code bằng code_verifier
    KC-->>App: Token response
    App->>App: Xác minh kết quả OIDC và lưu token cần thiết
    App->>API: Access token cho API
```

Ưu tiên thư viện OIDC native và cơ chế xác thực của nền tảng. Không dựng một màn hình nhập mật khẩu rồi gửi trực tiếp mật khẩu người dùng tới token endpoint chỉ để tránh chuyển sang trình duyệt.

Trình duyệt ngoài hoặc phiên xác thực hệ điều hành giúp tách thông tin đăng nhập khỏi ứng dụng, hỗ trợ các bước xác thực nhiều yếu tố và có thể tái sử dụng SSO theo hành vi nền tảng.

Một WebView do ứng dụng nhúng và kiểm soát không có cùng ranh giới tin cậy. Ứng dụng có thể quan sát nội dung hoặc tương tác với trang đăng nhập, và luồng xác thực phức tạp có thể hoạt động không nhất quán. Không chọn embedded WebView làm mặc định cho luồng OIDC native.

Phiên SSO trong trình duyệt và trạng thái đăng nhập trong ứng dụng là hai trạng thái khác nhau. Xóa token của ứng dụng chưa chắc xóa phiên SSO tại Keycloak.

## 3. Cấu hình public client trong Keycloak

Tạo client OIDC dành riêng cho ứng dụng native và môi trường triển khai. Các lựa chọn quan trọng:

| Nội dung | Định hướng |
| --- | --- |
| Loại client | Public client; không dựa vào secret nhúng trong ứng dụng |
| Authorization Code flow | Bật luồng tiêu chuẩn dùng cho đăng nhập |
| PKCE | Sử dụng `S256`, yêu cầu tương ứng trong cấu hình hỗ trợ |
| Redirect URI | Đăng ký callback cụ thể của ứng dụng |
| Post logout redirect URI | Đăng ký callback logout nếu sử dụng |
| Các grant không dùng | Tắt theo nhu cầu thực tế |
| Scope và claim | Chỉ yêu cầu thông tin và quyền cần thiết |

Tên các trường trong giao diện có thể thay đổi theo phiên bản. Public client ID là định danh công khai, không phải bí mật xác thực của ứng dụng.

Không giải quyết yêu cầu “phải có secret” bằng cách giấu secret trong tài nguyên, mã hóa nó bằng một khóa cũng nằm trong ứng dụng hoặc chia thành nhiều chuỗi. Những cách đó không biến ứng dụng native thành confidential client.

Nếu kiến trúc có một backend giữ secret, phải xác định lại vai trò và luồng ủy quyền của backend. Không phát secret đó xuống thiết bị để thiết bị thay mặt backend.

Tách client và callback của môi trường phát triển, kiểm thử và sản xuất. Tránh để bản debug có thể nhận callback của bản sản xuất do dùng chung scheme hoặc cấu hình liên kết quá rộng.

## 4. Chọn loại callback

### HTTPS callback có liên kết ứng dụng

Trên các nền tảng hỗ trợ, có thể dùng Android App Links hoặc iOS Universal Links để hệ điều hành kiểm chứng mối liên hệ giữa một miền HTTPS và ứng dụng.

Ví dụ:

```text
https://links.example.com/oidc/callback
```

Cần cấu hình đồng thời:

- Miền HTTPS được tổ chức kiểm soát.
- Tệp liên kết ứng dụng theo yêu cầu nền tảng.
- Khai báo miền và đường dẫn ở ứng dụng.
- Định danh ứng dụng và thông tin ký tương ứng.
- Redirect URI khớp trong Keycloak và cấu hình SDK.

Ví dụ về các thành phần cần xác minh là `assetlinks.json` và fingerprint chứng thư ký ứng dụng trên Android, hoặc tệp liên kết `apple-app-site-association` cùng cấu hình associated domains trên iOS. Cấu trúc và quy tắc phân phối phải theo đúng tài liệu nền tảng và công cụ phát hành đang dùng.

Khi đổi khóa ký, bản phát hành hoặc miền liên kết, kiểm tra lại association thật trên thiết bị. Một cấu hình hoạt động với bản debug chưa chứng minh bản cài từ kênh phát hành sẽ nhận callback.

### Custom URI scheme

Nếu kiến trúc và nền tảng sử dụng custom scheme, có thể có callback dạng:

```text
com.example.training://oauth/callback
```

Scheme nên đặc trưng cho ứng dụng và do SDK cùng cấu hình hệ điều hành xử lý nhất quán. Tuy nhiên, custom scheme không có cùng bằng chứng sở hữu miền như liên kết HTTPS đã được hệ điều hành xác minh. Một ứng dụng khác có thể cố đăng ký cùng scheme.

PKCE giúp bảo vệ việc đổi code nếu code bị nhận nhầm, nhưng không thay thế mọi lợi ích của việc đưa callback tới đúng ứng dụng. Cần kết hợp đúng redirect URI, state, PKCE và lựa chọn cơ chế liên kết phù hợp.

Không dùng một URL callback tùy ý do caller gửi tới. Không coi wildcard rộng là giải pháp cho mọi bản build.

### Khi ứng dụng chưa được cài hoặc link không được nhận

Callback HTTPS có thể mở trang web thay vì ứng dụng nếu association không đúng hoặc nền tảng không chọn ứng dụng. Trang dự phòng không được chuyển code hoặc token tới một đích tùy ý, ghi chúng vào analytics hoặc tải nhiều tài nguyên bên thứ ba trước khi xử lý.

Không thiết kế một cầu nối JavaScript công khai nhận mọi token từ query string rồi chuyển cho bất kỳ ứng dụng nào yêu cầu. Luồng dự phòng phải giữ nguyên ràng buộc giao dịch và giới hạn đích nhận.

Loopback redirect thường gắn với các trường hợp native khác như ứng dụng desktop. Không tự chọn làm mặc định cho di động nếu SDK và nền tảng chưa có thiết kế phù hợp.

## 5. Tạo yêu cầu Authorization Code + PKCE

Mỗi lần bắt đầu đăng nhập, ứng dụng tạo:

| Giá trị | Mục đích |
| --- | --- |
| `state` | Liên kết callback với giao dịch đã khởi tạo |
| `nonce` | Ràng buộc ID token với giao dịch OIDC |
| `code_verifier` | Bí mật ngắn hạn dùng để đổi code trong giao dịch PKCE |
| `code_challenge` | Giá trị tính từ verifier theo `S256` |

Một authorization request minh họa, trình bày theo nhiều dòng để dễ đọc:

```http
GET /realms/company/protocol/openid-connect/auth?
    response_type=code&
    client_id=training-mobile&
    redirect_uri=https%3A%2F%2Flinks.example.com%2Foidc%2Fcallback&
    scope=openid%20profile&
    state=<random-state>&
    nonce=<random-nonce>&
    code_challenge=<S256-challenge>&
    code_challenge_method=S256
```

Request thực tế phải được SDK mã hóa URL đúng quy tắc. Verifier không được đưa vào authorization request; chỉ challenge được gửi ở bước này.

Không tái sử dụng một verifier hoặc một state cố định cho mọi lần đăng nhập. Không dùng dữ liệu dễ đoán như timestamp đơn thuần.

Giao dịch tạm cần ghi nhận issuer, client ID, redirect URI, state, nonce, verifier và thời hạn. Nếu hỗ trợ nhiều tenant hoặc nhiều issuer, các giá trị này phải được gắn với đúng giao dịch, tránh trộn kết quả giữa hai realm.

Đích màn hình muốn mở sau đăng nhập là dữ liệu điều hướng nội bộ của ứng dụng. Nó khác với redirect URI OIDC và không được phép thay redirect URI bằng một URL không được kiểm soát.

## 6. Kiểm tra callback trước khi đổi code

Callback thường chứa authorization code và state, hoặc thông tin lỗi nếu người dùng hủy hay xác thực thất bại.

Ứng dụng cần xử lý qua đúng thành phần đã đăng ký với thư viện OIDC và kiểm tra:

1. Scheme, host và path thuộc callback được cấu hình.
2. Callback tương ứng một giao dịch đang chờ và còn thời hạn.
3. `state` khớp giao dịch theo cơ chế của thư viện.
4. Giao dịch chưa được tiêu thụ hoặc hoàn tất.
5. Issuer và ngữ cảnh giao thức không bị trộn với giao dịch khác.
6. Callback lỗi được xử lý như lỗi, không tạo trạng thái đăng nhập thành công.

Không tin một callback chỉ vì hệ điều hành đã mở ứng dụng. Thành phần nhận deep link có thể nhận dữ liệu do ứng dụng khác hoặc người dùng gửi tới; kiểm tra ở cấp giao dịch vẫn bắt buộc.

Không tự bỏ kiểm tra state khi ứng dụng vừa được mở lại. Nếu không tìm được giao dịch hợp lệ, kết thúc luồng có kiểm soát và cho phép khởi tạo đăng nhập mới.

Chú ý callback lặp lại, nhiều cửa sổ xác thực và thao tác back trong trình duyệt. Một callback không được tạo nhiều phiên hoặc đổi code nhiều lần vì nhiều handler cùng nhận sự kiện.

Khi có nhiều luồng đăng nhập đồng thời, lưu trạng thái theo từng giao dịch. Không để một biến toàn cục duy nhất khiến giao dịch mới ghi đè verifier của giao dịch cũ.

## 7. Vòng đời tiến trình và giao dịch đăng nhập tạm

Hệ điều hành có thể đưa ứng dụng xuống nền hoặc kết thúc tiến trình khi người dùng đang xác thực trong trình duyệt. Thiết kế phải xác định hành vi khi callback quay về.

| Tình huống | Hành vi cần thiết |
| --- | --- |
| Tiến trình còn sống | Tìm giao dịch đang chờ và tiếp tục qua SDK |
| Tiến trình được khởi tạo lại, giao dịch được lưu hợp lệ | Khôi phục đúng giao dịch còn hạn và tiếp tục có kiểm tra |
| Không còn giao dịch hoặc verifier | Không đổi code bằng cách bỏ PKCE; bắt đầu lại có kiểm soát |
| Người dùng hủy đăng nhập | Xóa trạng thái tạm theo chính sách, không tạo phiên |
| Giao dịch hết hạn | Không chấp nhận callback muộn như một đăng nhập mới |

Nếu cần lưu verifier hoặc trạng thái giao dịch qua lần khởi động lại, dùng cơ chế được bảo vệ phù hợp với nền tảng và thời hạn ngắn. Không lưu chúng vô hạn trong một cấu hình công khai hoặc log.

Dọn giao dịch sau khi hoàn tất hoặc bị hủy, đồng thời bảo đảm một callback đang xử lý không bị luồng khác lấy mất ngữ cảnh. Ưu tiên cách xử lý của thư viện native đã hỗ trợ vòng đời nền tảng.

## 8. Đổi code và xác minh kết quả OIDC

Yêu cầu đổi code của public client có thể có dạng:

```http
POST /realms/company/protocol/openid-connect/token HTTP/1.1
Host: sso.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&client_id=training-mobile&code=<code>&redirect_uri=<same-redirect-uri>&code_verifier=<original-verifier>
```

Các giá trị thực tế phải được form-encode đúng quy tắc. Không thêm một secret nhúng trong ứng dụng để giả lập confidential client.

`redirect_uri` phải nhất quán với giao dịch ban đầu và cấu hình server. Những khác biệt như đường dẫn, dấu gạch chéo hoặc cách xây dựng URI có thể làm luồng thất bại; không sửa bằng cách mở toàn bộ redirect URI.

Sau khi nhận token response, thư viện xác minh ID token theo OIDC: chữ ký từ issuer tin cậy, issuer, audience, thời gian, nonce và các quy tắc liên quan của luồng.

Chỉ giải mã JWT không đủ. Không lấy issuer hoặc URL khóa từ dữ liệu tùy ý trong callback rồi tin ngay. Metadata và khóa phải xuất phát từ cấu hình tin cậy.

Danh tính ổn định nên dựa trên cặp `(iss, sub)` đã xác minh. Email hoặc tên hiển thị không phải khóa an toàn để tự liên kết tài khoản giữa nhiều realm.

ID token dùng cho kết quả đăng nhập. Khi gọi API, dùng access token có audience và quyền phù hợp với API. Không gửi ID token như một token truy cập chỉ vì nó chứa thông tin người dùng.

## 9. Lưu token trên thiết bị

Ứng dụng nên giữ dữ liệu tối thiểu cần thiết:

- Access token trong bộ nhớ khi có thể, với vòng đời phù hợp.
- Refresh token chỉ khi cần duy trì đăng nhập theo thiết kế.
- Dữ liệu định danh hoặc cấu hình phiên cần thiết, không sao chép toàn bộ token vào nhiều kho lưu trữ.

Trên nền tảng hỗ trợ, dùng kho dữ liệu bảo mật và khóa do hệ điều hành bảo vệ. Ví dụ, Keychain có thể lưu dữ liệu nhạy cảm theo thuộc tính truy cập phù hợp; Android Keystore thường bảo vệ khóa mật mã để ứng dụng mã hóa dữ liệu token trong kho lưu trữ tương ứng.

Không diễn giải “dùng Keystore” thành việc mọi chuỗi token tự động được bảo vệ dù vẫn nằm nguyên văn trong một file khác.

Cần rà soát cả:

| Nơi có thể rò rỉ | Điều cần tránh |
| --- | --- |
| Kho cấu hình thông thường | Lưu refresh token nguyên văn |
| Log mạng và debug | In header Authorization hoặc token response |
| Analytics và crash report | Gửi callback URL, code, verifier hoặc token |
| Clipboard | Sao chép token để chuyển giữa màn hình |
| Backup và đồng bộ dữ liệu | Đưa dữ liệu token vào phạm vi sao lưu không phù hợp |
| URL điều hướng | Gắn access token hoặc refresh token vào query string |

Chọn thuộc tính truy cập, sao lưu và khả năng dùng khi thiết bị khóa theo chính sách ứng dụng. Không mở rộng khả năng truy cập nền chỉ để tránh xử lý trạng thái phiên rõ ràng.

Kho bảo mật giảm một số rủi ro lưu trữ; nó không biến thiết bị bị kiểm soát hoàn toàn thành môi trường đáng tin cậy. API vẫn phải xác thực token và thực thi quyền ở phía server.

## 10. Refresh token và request đồng thời

Ứng dụng có thể phát sinh nhiều request khi mở lại từ nền. Nếu tất cả cùng nhận thấy access token gần hết hạn rồi refresh đồng thời, một hệ thống dùng refresh token rotation có thể gặp xung đột hoặc dùng lại token cũ.

Mẫu điều phối:

```text
Nếu access token còn dùng được:
    tiếp tục request
Nếu đang có một lần refresh cho phiên này:
    đợi cùng kết quả đó
Nếu chưa có:
    thực hiện một lần refresh có kiểm soát
    lưu kết quả mới nhất một cách nhất quán
    tiếp tục hoặc yêu cầu đăng nhập lại theo kết quả
```

Nếu server trả refresh token mới, cập nhật trạng thái nguyên tử để request khác không ghi đè bằng bản cũ. Cần tính cả worker nền hoặc thành phần khác có thể sử dụng cùng phiên.

Phân biệt lỗi mạng tạm thời với refresh bị từ chối. Không thử lại vô hạn, và không coi lỗi xác thực là lý do tiếp tục dùng token đã không còn hợp lệ.

Khi phản hồi mạng bị mất sau một lần refresh, trạng thái rotation có thể không rõ. Thiết kế khôi phục phải phù hợp với cấu hình server; không mặc định token cũ luôn có thể thử lại mãi.

Không xin `offline_access` chỉ để tránh xử lý đăng nhập lại. Quyền duy trì truy cập dài hạn có vòng đời và rủi ro riêng, cần nhu cầu cụ thể và khả năng thu hồi tương ứng.

## 11. Logout, đổi tài khoản và SSO trên thiết bị

Logout cục bộ cần xóa trạng thái đăng nhập của ứng dụng, token và dữ liệu nhạy cảm gắn với phiên theo chính sách. Hủy hoặc điều phối các request đang chạy để chúng không tiếp tục dùng token từ phiên vừa kết thúc.

Nếu muốn kết thúc SSO tại Keycloak, dùng cơ chế logout OIDC được hỗ trợ và cấu hình đúng callback logout. Logout cục bộ không bảo đảm trình duyệt đã mất cookie SSO.

Điều đó giải thích tình huống:

```text
Người dùng logout khỏi ứng dụng
Ứng dụng xóa token
Người dùng đăng nhập lại
Trình duyệt còn SSO nên Keycloak có thể đăng nhập nhanh cùng tài khoản
```

Nếu sản phẩm cần đổi tài khoản hoặc yêu cầu xác thực mới, sử dụng tham số và khả năng được server, SDK hỗ trợ, rồi kiểm tra kết quả xác thực phù hợp. Không cố xóa toàn bộ cookie trình duyệt của thiết bị như một thay thế cho thiết kế giao thức.

Callback logout cũng cần được ràng buộc với giao dịch phù hợp. Không để một deep link giả mạo kích hoạt đăng nhập thành công hoặc chuyển hướng tùy ý. Đăng ký post logout redirect URI và giữ tách biệt ngữ cảnh đăng nhập với ngữ cảnh logout.

Nếu dùng endpoint thu hồi token theo khả năng triển khai, vẫn phải hiểu token nào bị ảnh hưởng và thời điểm có hiệu lực. Không mặc định xóa refresh token trên thiết bị hoặc luân chuyển một cấu hình sẽ lập tức vô hiệu hóa mọi access token đã cấp tại các API tự xác minh JWT.

## 12. API vẫn là nơi quyết định quyền với dữ liệu

Ứng dụng có thể ẩn màn hình dựa trên role hoặc capability, nhưng caller có thể gửi request ngoài giao diện. API cần kiểm tra access token, audience, scope hoặc permission theo resource và những ranh giới như tenant.

Một token hợp lệ cho API hồ sơ không tự được dùng cho API thanh toán. Một người dùng đăng nhập vào realm đúng chưa chắc được sửa dữ liệu của người khác.

Không đưa một URL API tùy ý từ deep link vào hàm có sẵn token rồi tự động gửi token tới đó. Backend đích nhận và issuer cần thuộc cấu hình tin cậy.

Khi thiết bị mất mạng, ứng dụng có thể cung cấp chức năng dữ liệu cục bộ theo chính sách riêng. Trạng thái offline không cho phép bỏ qua phân quyền của API khi gửi request trở lại.

## 13. Chẩn đoán lỗi callback và giao thức

| Triệu chứng | Những điểm cần kiểm tra |
| --- | --- |
| Trình duyệt không mở ứng dụng | Association, scheme, path, cấu hình nền tảng và bản ký thực tế |
| Bản debug hoạt động, bản phát hành không hoạt động | Định danh ứng dụng, chứng thư ký, tệp liên kết và cấu hình môi trường |
| Callback về nhưng state không khớp | Giao dịch bị ghi đè, process restart, callback cũ hoặc request giả mạo |
| Token endpoint báo `invalid_grant` | Code hết hạn, đã dùng, verifier sai hoặc redirect URI không nhất quán |
| Đăng nhập lặp lại liên tục | Không lưu được token, kiểm tra token thất bại, refresh lỗi hoặc logic điều hướng |
| Logout xong vẫn đăng nhập nhanh cùng tài khoản | Phiên SSO trình duyệt còn tồn tại hoặc hành vi logout chưa đúng nhu cầu |
| API từ chối dù đăng nhập thành công | Sai audience, thiếu quyền hoặc dùng nhầm loại token |

Không sửa state mismatch bằng cách bỏ kiểm tra state, cũng không sửa PKCE thất bại bằng cách đổi sang challenge dễ dãi. Tìm nguyên nhân làm mất liên kết giao dịch.

Log chẩn đoán nên dùng mã liên kết riêng và trạng thái bước xử lý. Không ghi toàn bộ callback URL, code, verifier hoặc token thật vào báo cáo lỗi.

## 14. Ma trận kiểm thử trên thiết bị thật

| Ca thử | Kết quả mong muốn |
| --- | --- |
| Đăng nhập mới với Authorization Code + PKCE | Nhận token cho đúng client, issuer và người dùng |
| Người dùng hủy hoặc bấm back | Không tạo phiên giả hoặc vòng lặp đăng nhập |
| App chuyển nền hoặc tiến trình bị kết thúc | Khôi phục giao dịch hợp lệ hoặc bắt đầu lại an toàn |
| Callback với state sai | Bị từ chối |
| Callback sai scheme, host hoặc path | Không được xử lý như kết quả đăng nhập hợp lệ |
| Callback bị phát lại | Không tạo thêm trạng thái đăng nhập trái phép |
| Code bị nhận bởi tiến trình không có verifier | Không đổi được code theo ràng buộc PKCE |
| Hai giao dịch đăng nhập gần nhau | Không trộn state, nonce hoặc verifier |
| Universal Link hoặc App Link trên bản phát hành | Mở đúng ứng dụng và đường xử lý |
| Ứng dụng chưa được cài hoặc association lỗi | Không làm lộ dữ liệu qua trang dự phòng |
| Nhiều request đồng thời cần refresh | Không làm mất refresh token mới |
| Logout rồi dùng lại dữ liệu phiên cũ | Không tiếp tục phiên cục bộ đã kết thúc |
| Đổi tài khoản | Không giữ nhầm dữ liệu hoặc token của tài khoản trước |
| Token hết hạn, sai issuer hoặc sai audience | Bị từ chối theo đúng lớp kiểm tra |
| Người dùng thiếu quyền gọi API trực tiếp | API không trả hoặc sửa dữ liệu ngoài quyền |

Thử cả cài mới, nâng cấp, cấu hình miền liên kết, các kênh phân phối và tình huống mạng không ổn định. Một đường callback hoạt động trong môi trường phát triển chưa chứng minh cấu hình phát hành đã an toàn.

Đăng nhập native an toàn cần một chuỗi liên kết đầy đủ: public client dùng trình duyệt đáng tin cậy, PKCE gắn việc đổi code với giao dịch, callback được đối chiếu chính xác, token được xác minh và bảo vệ trên thiết bị, còn API thực thi quyền với dữ liệu. Bỏ một mắt xích có thể làm suy yếu các kiểm soát còn lại dù người dùng vẫn thấy màn hình đăng nhập hoạt động bình thường.