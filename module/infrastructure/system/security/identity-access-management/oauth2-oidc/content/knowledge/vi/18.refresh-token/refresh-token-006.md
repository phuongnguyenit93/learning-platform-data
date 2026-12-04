# Refresh token gắn với client hoặc khóa người gửi

Refresh token là credential được client gửi đến token endpoint để xin access token mới khi access token hiện tại hết hạn hoặc sắp hết hạn. Vì refresh token thường có vòng đời dài và có thể tạo ra nhiều access token, việc bảo vệ nó quan trọng hơn việc chỉ bảo vệ một access token ngắn hạn.

OAuth 2.0 ràng buộc refresh token với client mà authorization server đã cấp token đó. Khi nhận yêu cầu refresh, server phải xác định token thuộc client nào và grant nào, đồng thời kiểm tra client theo phương thức phù hợp. Tuy nhiên, việc gắn token với client registration chưa chắc chứng minh tiến trình đang gửi request chính là ứng dụng hợp lệ: public client không có client secret bí mật, và client ID có thể được biết công khai.

Để giảm nguy cơ refresh token bị đánh cắp rồi dùng lại, authorization server có thể ràng buộc token với một khóa mà client phải chứng minh đang sở hữu. Cách này gọi là **sender-constrained refresh token**. Hai cơ chế thường gặp là DPoP và mutual TLS (mTLS). Khi token bị sao chép nhưng kẻ tấn công không có khóa riêng hoặc chứng thư tương ứng, việc sử dụng token sẽ thất bại.

Trong module SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC, bài học này làm rõ ba lớp: refresh token được cấp cho client nào, client chứng minh quyền sử dụng token ra sao, và authorization server phát hiện phát lại như thế nào. Các khái niệm áp dụng cho web backend, SPA, mobile và service; không phụ thuộc Java hoặc Spring Security.

## Ràng buộc refresh token với client

Khi phát hành refresh token, authorization server lưu mối liên hệ giữa token và client registration đã khởi tạo grant. Mối liên hệ này thường bao gồm client ID, grant/authorization đã được người dùng hoặc chính sách chấp thuận, scope, resource/audience và trạng thái token. Cấu trúc lưu trữ cụ thể là nội bộ của authorization server.

Khi client gửi refresh request:

- Confidential client phải xác thực bằng phương thức đã đăng ký, chẳng hạn client_secret_basic, private_key_jwt hoặc mTLS.
- Public client không thể dựa vào một shared client secret nhúng trong ứng dụng. Request phải xác định client ID theo quy tắc của authorization server; client ID chỉ là định danh, không phải bằng chứng xác thực.
- Authorization server kiểm tra refresh token có được cấp cho client đó hay không, còn hiệu lực hay không, và có thuộc grant phù hợp hay không.
- Server không được cho phép một client dùng refresh token được cấp cho client registration khác.

Ví dụ: ứng dụng mobile A và ứng dụng desktop B đều là public client. Nếu refresh token được cấp cho A, việc B gửi token đó cùng client_id của B phải bị từ chối. Việc B biết client_id của A cũng không tự chứng minh B là A.

Ràng buộc theo client ngăn token được chuyển tùy tiện giữa các client registration. Nhưng nếu kẻ tấn công đánh cắp token và giả mạo request dưới cùng client ID của một public client, client ID đơn thuần không ngăn được việc sử dụng. Vì vậy, với public client, cần thêm cơ chế như refresh token rotation hoặc sender constraint theo OAuth 2.0 Security Best Current Practice.

## Client binding khác sender constraint như thế nào?

Hai cơ chế giải quyết hai câu hỏi khác nhau:

| Cơ chế | Câu hỏi được trả lời | Cách kiểm soát |
|---|---|---|
| Client binding | Refresh token được cấp cho client registration nào? | Authorization server lưu token thuộc client ID/grant nào và kiểm tra client khi refresh |
| Sender constraint | Bên đang gửi refresh request có giữ khóa/chứng thư đã ràng buộc với token không? | Client tạo proof bằng khóa riêng hoặc trình chứng thư phù hợp; server xác minh proof |
| Refresh token rotation | Token cũ đã được sử dụng chưa và có bị phát lại không? | Mỗi lần refresh cấp token thay thế, token cũ bị vô hiệu hóa; việc dùng lại có thể kích hoạt thu hồi cả token family |

Client binding là nền tảng của kiểm tra refresh token. Sender constraint thêm bằng chứng sở hữu khóa. Rotation giảm khả năng một bản sao token tiếp tục dùng được sau khi token gốc đã được đổi. Các biện pháp này có thể được kết hợp theo khả năng của authorization server.

## Refresh request gắn với client

Một refresh request cơ bản dùng grant_type=refresh_token:

~~~http
POST /token HTTP/1.1
Host: identity.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <client-authentication>

grant_type=refresh_token&
refresh_token=<current-refresh-token>
~~~

Đây là ví dụ cho confidential client sử dụng client authentication qua HTTP Basic. Với public client, request không gửi client secret; nó phải nhận diện client theo quy tắc áp dụng và dùng thêm biện pháp bảo vệ refresh token phù hợp. Client không được gửi refresh token qua URL, query string hoặc đến resource server.

Authorization server cần kiểm tra tối thiểu:

1. Refresh token có tồn tại, chưa hết hạn và chưa bị thu hồi.
2. Token được cấp cho client đang yêu cầu refresh.
3. Client authentication hợp lệ nếu client là confidential client.
4. Grant vẫn còn hiệu lực và chưa bị người dùng, quản trị viên hoặc chính sách thu hồi.
5. Scope và resource được yêu cầu nằm trong phạm vi grant được cấp; refresh request không tự mở rộng quyền.
6. Các điều kiện bổ sung như rotation, sender constraint, tenant, trạng thái tài khoản và rủi ro đều đạt.

Nếu kiểm tra thất bại, token endpoint thường trả lỗi như invalid_grant hoặc invalid_client tùy nguyên nhân và chính sách. Client không nên thử lại vô hạn hoặc tự đổi client ID/credential để vượt qua lỗi.

## Sender-constrained refresh token

Với bearer refresh token thông thường, bên nào có token có thể thử sử dụng token đó tại token endpoint, miễn là vượt qua các kiểm tra client/grant áp dụng. Sender constraint gắn refresh token với một khóa hoặc chứng thư. Mỗi lần sử dụng, client phải chứng minh đang sở hữu vật liệu mật tương ứng.

Mô hình khái quát:

1. Client tạo hoặc được cấp một cặp khóa, giữ private key trong vùng bảo vệ phù hợp.
2. Trong quá trình cấp token, authorization server ghi nhận khóa công khai hoặc thumbprint/chứng thư gắn với refresh token.
3. Khi refresh, client gửi token cùng proof hoặc thực hiện TLS client authentication theo cơ chế đã thỏa thuận.
4. Authorization server xác minh proof/chứng thư và kiểm tra nó khớp với ràng buộc đã lưu.
5. Nếu token bị sao chép nhưng không có khóa/chứng thư tương ứng, server từ chối request.

Sender constraint làm giảm giá trị của token bị đánh cắp riêng lẻ. Nó không bảo vệ được khi cả tiến trình client và khóa riêng đều bị kiểm soát, khi khóa bị xuất ra và đánh cắp, hoặc khi kẻ tấn công có thể điều khiển ứng dụng hợp lệ để yêu cầu proof thay mình.

## Ràng buộc bằng DPoP

DPoP (Demonstrating Proof of Possession) là cơ chế ở tầng ứng dụng dùng chữ ký số để chứng minh client đang giữ private key tương ứng với public key đã đăng ký trong proof. DPoP có thể được dùng để ràng buộc access token và refresh token với khóa của client nếu authorization server hỗ trợ.

Khi dùng DPoP:

- Client tạo một cặp khóa; private key được giữ trong vùng lưu trữ an toàn nhất mà nền tảng hỗ trợ.
- Client gửi DPoP proof trong HTTP header DPoP khi gọi token endpoint.
- Proof là JWT được ký bằng private key và chứa các dữ liệu như HTTP method (htm), URL đích (htu), thời điểm tạo (iat), mã định danh duy nhất (jti) và public key trong header.
- Authorization server xác minh chữ ký, thời điểm, method, URL, nonce nếu được yêu cầu và khả năng chống phát lại.
- Khi refresh token đã được ràng buộc với khóa, server kiểm tra proof có dùng đúng khóa đó hay không trước khi phát hành token mới.

Ví dụ header ở mức khái quát:

~~~http
POST /token HTTP/1.1
Host: identity.example.test
Content-Type: application/x-www-form-urlencoded
DPoP: <signed-dpop-proof-jwt>

grant_type=refresh_token&
refresh_token=<dpop-bound-refresh-token>
~~~

DPoP proof không phải refresh token và cũng không thay thế refresh token. Proof chứng minh quyền sở hữu khóa cho request hiện tại; refresh token xác định grant mà client muốn tiếp tục sử dụng. Authorization server phải có hỗ trợ DPoP và phải ghi nhận ràng buộc khóa khi cấp refresh token. Chỉ thêm một header DPoP vào request không tự biến một bearer refresh token cũ thành token sender-constrained.

DPoP proof cần được tạo mới cho mỗi request. Không tái sử dụng một proof JWT cho nhiều request; jti và iat giúp server phát hiện proof bị phát lại. Authorization server có thể dùng nonce để tăng khả năng chống replay. Khi refresh token bị ràng buộc với khóa, client phải giữ đúng private key qua các lần refresh; mất khóa có thể khiến token không thể sử dụng tiếp.

## Ràng buộc bằng mutual TLS

mTLS sử dụng chứng thư client trong quá trình bắt tay TLS. Client chứng minh quyền sở hữu private key tương ứng với chứng thư mà authorization server tin cậy hoặc đã đăng ký. Authorization server có thể ràng buộc refresh token với chứng thư đó và chỉ chấp nhận refresh request khi client trình đúng chứng thư.

Các điểm cần phân biệt:

- Client authentication bằng mTLS xác thực confidential client tại token endpoint.
- Certificate-bound token ràng buộc token với chứng thư, để resource server cũng có thể kiểm tra client đang trình đúng chứng thư khi sử dụng access token.
- Ràng buộc refresh token với chứng thư yêu cầu authorization server duy trì và kiểm tra liên kết đó trong refresh flow.

Ba khái niệm có thể được dùng cùng nhau nhưng không đồng nghĩa. Một hệ thống có mTLS ở kết nối không tự động có sender-constrained refresh token nếu server không ghi nhận và kiểm tra binding tương ứng.

mTLS phù hợp với môi trường server-to-server hoặc workload có khả năng quản lý chứng thư. Vòng đời chứng thư phải có cấp phát, gia hạn, xoay vòng, thu hồi và xử lý sự cố. Nếu chứng thư hết hạn hoặc bị thu hồi, client cần cập nhật credential theo quy trình trước khi refresh tiếp.

## DPoP và mTLS: chọn theo khả năng vận hành

| Tiêu chí | DPoP | mTLS |
|---|---|---|
| Vật liệu chứng minh | Private key ký DPoP proof ở tầng HTTP | Private key tương ứng client certificate trong TLS |
| Phạm vi ràng buộc | Có thể áp dụng ở token endpoint và resource request | Gắn với kết nối TLS và certificate-bound token theo cấu hình |
| Hạ tầng | Không yêu cầu client certificate, nhưng cần quản lý khóa và proof | Cần PKI, cấp phát và vận hành chứng thư, hỗ trợ mTLS ở các điểm kết nối |
| Phù hợp | Native app, client hoặc môi trường cần proof ở tầng ứng dụng nếu OP hỗ trợ | Backend, gateway và workload có hạ tầng chứng thư được quản trị |
| Rủi ro vận hành | Phải bảo vệ private key, chống replay proof, xử lý nonce và clock | Phải bảo vệ private key/chứng thư, xoay vòng và đồng bộ cấu hình TLS |

Không có lựa chọn nào tự động phù hợp cho mọi client. Cần kiểm tra authorization server và resource server hỗ trợ profile nào, loại khóa có thể bảo vệ trên nền tảng nào, cũng như cách vận hành khi khóa/chứng thư bị mất hoặc bị thu hồi.

## Sender constraint và refresh token rotation

Sender constraint và rotation bổ sung cho nhau:

- Sender constraint làm cho token bị đánh cắp riêng lẻ khó sử dụng nếu kẻ tấn công không có khóa/chứng thư.
- Rotation khiến mỗi refresh token chỉ được dùng một lần theo mô hình token family; token cũ bị vô hiệu hóa sau khi đổi.
- Replay detection phát hiện token cũ bị sử dụng lại và có thể thu hồi cả token family để chặn kẻ tấn công tiếp tục dùng bản sao.

Một triển khai có thể yêu cầu sender constraint, rotation hoặc kết hợp cả hai tùy loại client và khả năng của OP. Với public client, OAuth 2.0 Security BCP khuyến nghị authorization server dùng sender-constrained refresh token hoặc refresh token rotation để phát hiện/giảm rủi ro replay. Không nên coi client ID công khai là biện pháp bảo vệ duy nhất.

Ví dụ rotation:

1. Client gửi refresh token R1 cùng proof khóa K đến token endpoint.
2. Server xác minh client, grant, binding K và trạng thái R1.
3. Server vô hiệu hóa R1 và cấp R2, gắn R2 với cùng client/grant và khóa K theo chính sách.
4. Client lưu R2 an toàn và xóa R1 khỏi trạng thái hoạt động.
5. Nếu R1 xuất hiện lần nữa, server nhận biết token cũ bị phát lại và có thể thu hồi token family.

Rotation không thay thế sender constraint; sender constraint cũng không tự thay thế replay detection. Việc kết hợp phải được hỗ trợ và triển khai nhất quán ở authorization server và client.

## Ràng buộc không mở rộng scope hoặc resource

Refresh token cho phép xin access token mới trong phạm vi grant ban đầu. Binding với client hoặc khóa người gửi không làm tăng quyền. Khi refresh:

- Client chỉ yêu cầu scope đã được cấp hoặc một tập con được authorization server cho phép.
- Resource/audience phải phù hợp với grant và chính sách của OP.
- Không dùng một refresh token để lấy access token cho API hoặc tenant không thuộc grant.
- Không chuyển token sang client registration khác hoặc dùng chung cho nhiều workload.
- Nếu cần quyền mới, client phải đi qua authorization flow và consent phù hợp; không sửa cache hoặc request để tự mở rộng scope.

Authorization server nên lưu grant và kiểm tra scope/resource khi refresh, thay vì tin vào dữ liệu do client gửi. Resource server vẫn phải xác minh access token và thực thi quyền trên tài nguyên; sender constraint không thay thế authorization.

## Lưu trữ khóa và token theo nền tảng

Refresh token và private key đều là credential. Sender constraint chỉ có ý nghĩa khi khóa riêng được bảo vệ tốt:

| Nền tảng | Lưu refresh token | Bảo vệ khóa người gửi |
|---|---|---|
| Web backend | Kho credential phía server, mã hóa khi lưu và giới hạn quyền truy cập | Secret manager, HSM hoặc key service; không gửi khóa riêng đến trình duyệt |
| SPA | Tránh lưu refresh token dài hạn trong môi trường JavaScript nếu có thể; cân nhắc BFF | Nếu DPoP được dùng, khóa phải được quản lý trong môi trường trình duyệt theo khả năng thực tế; XSS vẫn có thể điều khiển ứng dụng hợp lệ |
| Mobile | Keychain/Keystore hoặc vùng lưu trữ bảo mật của hệ điều hành | Ưu tiên khóa không xuất được nếu nền tảng và OP hỗ trợ DPoP; mTLS cần quản lý chứng thư phù hợp |
| Service/workload | Secret manager hoặc kho credential được kiểm soát; tách theo workload và môi trường | HSM, workload key service hoặc PKI/mTLS; giới hạn quyền dùng khóa theo workload |

Không ghi refresh token, DPoP proof chứa thông tin giao dịch, private key hoặc nội dung chứng thư nhạy cảm vào log. Tránh truyền token qua URL, shell history, crash report hoặc analytics. Cache và backup phải có thời hạn, quyền truy cập và quy trình xóa rõ ràng.

## Xử lý mất khóa, đổi khóa và thu hồi

Nếu client mất private key hoặc chứng thư đã ràng buộc với refresh token, client có thể không còn chứng minh được quyền sử dụng token. Không nên bỏ qua sender constraint hoặc gửi token không kèm proof để tiếp tục hoạt động.

Quy trình khôi phục nên bao gồm:

1. Dừng refresh bằng credential không còn phù hợp.
2. Xác định khóa/chứng thư bị mất, hết hạn, bị thu hồi hay nghi bị lộ.
3. Nếu nghi bị xâm phạm, thu hồi refresh token/grant liên quan và điều tra các lần sử dụng.
4. Yêu cầu người dùng hoặc quản trị viên thực hiện authorization flow mới theo chính sách.
5. Đăng ký hoặc tạo khóa mới và thiết lập sender binding mới khi OP hỗ trợ.
6. Xóa credential cũ khỏi cache và kho lưu trữ; thu hồi chứng thư/khóa cũ theo quy trình.

Khi xoay khóa có kế hoạch, cần phối hợp giữa client và authorization server để tránh khoảng thời gian token không thể refresh. Một số hệ thống cho phép chuyển đổi binding hoặc cấp token mới trong một giao dịch; hệ thống khác yêu cầu authorization flow mới. Hành vi phụ thuộc nhà cung cấp và profile được hỗ trợ.

Thu hồi refresh token ngăn việc dùng token đó để xin access token mới. Access token đã được phát hành có thể vẫn hợp lệ đến khi hết hạn, trừ khi resource server có cơ chế kiểm tra trạng thái hoặc thu hồi tức thời. Vì vậy, sự cố khóa/token cần được xử lý cả ở authorization server lẫn resource server theo mức độ rủi ro.

## Ví dụ: ứng dụng mobile dùng DPoP-bound refresh token

Một ứng dụng mobile đăng nhập người dùng bằng Authorization Code Flow với PKCE. Authorization server hỗ trợ DPoP và cho phép ràng buộc refresh token với public key của thiết bị:

1. Ứng dụng tạo cặp khóa DPoP trong vùng bảo vệ của hệ điều hành nếu có thể; private key không được xuất ra.
2. Ứng dụng gửi DPoP proof ở token request khi đổi authorization code. OP xác minh proof và áp dụng chính sách sender constraint.
3. OP cấp access token và refresh token, đồng thời lưu binding giữa refresh token và khóa công khai/thumbprint.
4. Khi access token gần hết hạn, ứng dụng gửi refresh token đến token endpoint cùng DPoP proof mới được ký bằng private key tương ứng.
5. OP kiểm tra refresh token, grant, client, proof, thời gian, method, URL và nonce nếu áp dụng.
6. Nếu mọi kiểm tra đạt, OP cấp access token mới và có thể cấp refresh token thay thế theo chính sách rotation.
7. Nếu kẻ tấn công chỉ sao chép được refresh token mà không có private key, request refresh của họ bị từ chối.
8. Nếu thiết bị bị mất hoặc khóa bị nghi xâm phạm, người dùng/quản trị viên thu hồi grant; ứng dụng xóa token và khóa cũ theo quy trình.

Ví dụ này không có nghĩa DPoP bảo vệ được thiết bị đã bị kiểm soát hoàn toàn. Nếu kẻ tấn công có thể điều khiển ứng dụng hợp lệ hoặc gọi API ký proof bằng khóa trên thiết bị, sender constraint có thể không ngăn được hành vi đó. Cần kết hợp bảo vệ thiết bị, kiểm soát phiên, giới hạn scope, phát hiện bất thường và thu hồi.

## Những lỗi cần tránh

- Cho rằng client ID là bí mật hoặc tự nó chứng minh public client đang gửi request.
- Nhầm client binding với sender constraint; hai cơ chế có mục đích khác nhau.
- Nghĩ rằng thêm DPoP header vào refresh request tự động ràng buộc một refresh token bearer đã được cấp trước đó.
- Dùng lại DPoP proof cho nhiều request hoặc bỏ qua kiểm tra iat, jti, htm, htu và nonce khi OP yêu cầu.
- Cho rằng mTLS trên kết nối đồng nghĩa refresh token đã được ràng buộc với chứng thư.
- Lưu private key hoặc refresh token trong log, source code hay kho không kiểm soát.
- Chia sẻ refresh token giữa nhiều client, tenant hoặc workload.
- Bỏ qua rotation/replay detection với public client khi chính sách bảo mật yêu cầu.
- Tự mở rộng scope/resource trong refresh request.
- Khi mất khóa, bỏ qua proof hoặc hạ cấp sang bearer refresh token.
- Cho rằng thu hồi refresh token lập tức vô hiệu hóa mọi access token đã phát hành.

## Tự kiểm tra

1. Refresh token được gắn với client registration nào và authorization server kiểm tra mối liên hệ đó ra sao?
2. Vì sao client ID không đủ bảo vệ refresh token của public client?
3. Client binding, sender constraint và refresh token rotation giải quyết các vấn đề khác nhau như thế nào?
4. DPoP proof chứng minh điều gì trong một refresh request? Những thông tin nào giúp ràng buộc proof với request cụ thể?
5. mTLS client authentication khác certificate-bound token và refresh-token certificate binding ở điểm nào?
6. Vì sao sender constraint không bảo vệ được khi cả ứng dụng hợp lệ và private key đều bị kiểm soát?
7. Khi khóa bị mất hoặc nghi bị lộ, client và authorization server cần xử lý ra sao?

Người học nắm vững bài này khi có thể giải thích refresh token binding với client, phân biệt client authentication với sender constraint, mô tả DPoP/mTLS và rotation, đồng thời thiết kế lưu trữ, đổi khóa và thu hồi phù hợp cho từng loại client.
