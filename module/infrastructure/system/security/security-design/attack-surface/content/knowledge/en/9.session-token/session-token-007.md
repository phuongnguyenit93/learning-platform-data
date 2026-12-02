# Refresh token

Refresh token là credential được cấp trong một phiên cấp quyền để client có thể yêu cầu access token mới khi access token hiện tại hết hạn hoặc không còn dùng được. Nhờ đó, người dùng không phải đăng nhập lại sau mỗi lần access token hết hạn. Refresh token thường có thời hạn dài hơn và quyền sử dụng đặc biệt hơn access token, vì vậy việc bảo vệ, xoay vòng và thu hồi nó là một phần quan trọng của session và token attack surface.

Trong OAuth 2.0, client gửi refresh token tới authorization server tại token endpoint để xin access token mới. Refresh token không được gửi tới resource server để gọi API. Nếu refresh token bị đánh cắp, kẻ tấn công có thể tiếp tục lấy access token mới trong phạm vi grant còn hiệu lực, kể cả khi access token trước đó đã hết hạn.

Một thiết kế an toàn cần kiểm soát vòng đời từ lúc phát hành đến khi hết hạn hoặc bị thu hồi: xác định client và người dùng được gắn với token, giới hạn scope và resource, lưu trữ an toàn, xoay vòng khi sử dụng, phát hiện replay, xử lý đồng thời, thu hồi khi có rủi ro và ghi audit mà không làm lộ giá trị token.

## 1. Phân biệt access token và refresh token

Hai loại token phục vụ hai mục đích khác nhau:

| Đặc điểm | Access token | Refresh token |
|---|---|---|
| Mục đích | Truy cập resource server hoặc API | Xin access token mới từ authorization server |
| Nơi sử dụng | Gửi trong request tới API theo cơ chế được cấp | Chỉ gửi tới token endpoint của authorization server |
| Thời hạn | Thường ngắn | Thường dài hơn access token |
| Phạm vi | Audience, scope và quyền truy cập API cụ thể | Gắn với grant, client, subject và quyền được cấp |
| Mức độ nhạy cảm | Credential cần bảo vệ | Credential có giá trị cao vì có thể tạo access token mới |
| Thu hồi | Có thể khó thu hồi ngay nếu là JWT tự chứa | Có thể thu hồi grant, token hoặc cả token family ở authorization server |

Access token thường được gửi trong header Authorization, chẳng hạn Bearer. Refresh token không nên xuất hiện trong URL, query string hoặc request tới API nghiệp vụ. Client chỉ sử dụng nó tại token endpoint qua TLS.

Không nên coi refresh token là một access token có thời hạn dài. Hai token cần có quy tắc sử dụng, lưu trữ và kiểm tra riêng. Resource server nên từ chối refresh token nếu client vô tình gửi nó để truy cập API.

## 2. Vòng đời của refresh token

Một vòng đời điển hình gồm các giai đoạn:

1. **Phát hành:** authorization server cấp refresh token sau khi hoàn tất luồng cấp quyền phù hợp.
2. **Lưu trữ:** client bảo vệ token theo loại nền tảng và mô hình ứng dụng.
3. **Sử dụng:** khi access token hết hạn hoặc cần làm mới, client gửi refresh token tới token endpoint.
4. **Xác minh:** authorization server kiểm tra token, client, grant, subject, thời hạn, trạng thái và ràng buộc bảo mật.
5. **Xoay vòng:** server cấp refresh token mới và vô hiệu hóa token cũ nếu áp dụng rotation.
6. **Tiếp tục phiên:** client lưu token mới một cách an toàn và dùng access token mới để gọi API.
7. **Thu hồi hoặc hết hạn:** token bị vô hiệu hóa khi logout, thay đổi bảo mật, phát hiện compromise hoặc hết thời hạn.

Token family là tập các refresh token nối tiếp nhau trong cùng một grant hoặc phiên. Khi rotation diễn ra, token mới kế thừa ngữ cảnh của token trước nhưng có định danh riêng. Theo dõi family giúp server nhận biết token cũ bị sử dụng lại sau khi đã bị thay thế.

Không nên để refresh token tồn tại vô thời hạn. Cần có thời hạn tuyệt đối và, khi phù hợp, thời hạn không hoạt động. Rotation không thay thế expiration; một token được sử dụng thường xuyên vẫn cần hết hạn theo chính sách.

## 3. Luồng refresh token trong OAuth 2.0

Khi access token hết hạn, client có thể gửi yêu cầu tới token endpoint bằng grant type refresh_token.

Ví dụ request minh họa:

~~~http
POST /oauth/token HTTP/1.1
Host: identity.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&
refresh_token=REDACTED_REFRESH_TOKEN&
client_id=orders-web
~~~

Với confidential client, authorization server còn yêu cầu cơ chế xác thực client phù hợp, chẳng hạn client authentication bằng phương thức đã đăng ký. Public client không có khả năng giữ secret tĩnh an toàn như backend; server cần áp dụng các biện pháp phù hợp với loại client, bao gồm refresh token rotation hoặc sender-constrained token theo yêu cầu bảo mật hiện hành.

Response thành công có thể có dạng:

~~~json
{
  "access_token": "REDACTED_ACCESS_TOKEN",
  "token_type": "Bearer",
  "expires_in": 900,
  "refresh_token": "REDACTED_NEW_REFRESH_TOKEN",
  "scope": "orders:read"
}
~~~

Nếu server áp dụng rotation, response thường chứa refresh token mới. Client phải thay thế token cũ bằng token mới một cách an toàn. Không được tiếp tục dùng token cũ sau khi đã nhận token mới.

Các trường và hành vi cụ thể phụ thuộc vào authorization server, OAuth profile và chính sách triển khai. Ví dụ trên dùng giá trị giả; không đặt token thật trong tài liệu, log hoặc ticket.

## 4. Rủi ro khi refresh token bị đánh cắp

Refresh token có giá trị cao vì có thể tạo access token mới. Kẻ tấn công có thể tìm cách lấy token qua nhiều điểm:

- **XSS:** mã JavaScript độc hại đọc token từ nơi lưu trữ mà script truy cập được.
- **Malware hoặc thiết bị bị xâm nhập:** đọc dữ liệu ứng dụng, bộ nhớ hoặc kho lưu trữ cục bộ.
- **Log và telemetry:** token vô tình xuất hiện trong request log, debug log, analytics hoặc crash report.
- **Backup và đồng bộ:** bản sao không được bảo vệ chứa token cũ.
- **Proxy hoặc công cụ phát triển:** token bị ghi lại khi kiểm tra request.
- **Phishing hoặc trang giả mạo:** người dùng bị dụ nhập thông tin hoặc cấp quyền cho client độc hại.
- **Thiết bị dùng chung:** token còn lưu sau khi người dùng đăng xuất hoặc chuyển giao thiết bị.
- **Credential của client:** secret hoặc khóa xác thực client bị lộ, làm suy yếu kiểm soát tại token endpoint.

Nếu refresh token là bearer token, bất kỳ bên nào sở hữu token có thể thử sử dụng nó, trừ khi server áp dụng thêm ràng buộc sender hoặc các kiểm soát khác. Vì vậy, bảo vệ token ở client và khả năng phát hiện sử dụng lại là hai lớp rất quan trọng.

## 5. Refresh token rotation

Rotation là cơ chế thay refresh token sau mỗi lần sử dụng thành công. Khi client gửi token hiện tại, authorization server phát hành token kế tiếp và đánh dấu token cũ là đã sử dụng hoặc bị vô hiệu hóa.

Quy trình:

1. Client gửi refresh token hiện tại.
2. Server xác minh token và trạng thái grant.
3. Server tạo access token mới và refresh token kế tiếp.
4. Server ghi nhận token cũ đã được sử dụng, liên kết nó với token mới trong cùng family.
5. Server trả token mới cho client.
6. Client lưu token mới và loại bỏ token cũ khỏi nơi lưu trữ.

Rotation giảm thời gian hữu dụng của token bị đánh cắp. Nếu kẻ tấn công sử dụng một token cũ sau khi token đó đã được thay thế, server có thể nhận biết dấu hiệu replay.

Refresh token thường nên là chuỗi opaque có entropy cao, được tạo bằng bộ sinh số ngẫu nhiên mật mã. Authorization server có thể lưu hash của token cùng metadata như token family, client, subject, scope, resource, thời điểm phát hành, thời điểm hết hạn và trạng thái. Khi nhận token, server băm giá trị được gửi để tra cứu và so sánh, nhờ đó việc lộ cơ sở dữ liệu token không trực tiếp làm lộ các giá trị có thể sử dụng. Với token có entropy cao, hash mật mã phù hợp có thể được dùng; không cần xử lý nó như mật khẩu do người dùng tự chọn.

Việc cập nhật token cần được thực hiện nguyên tử ở phía server. Nếu hai request dùng cùng một refresh token tới gần như đồng thời, server không được vô tình tạo ra hai nhánh token hợp lệ. Client cũng cần phối hợp để chỉ có một luồng refresh đang chạy cho cùng một phiên.

Không nên tự động chấp nhận token cũ vô thời hạn để xử lý lỗi đồng bộ. Nếu cần một khoảng dung sai rất ngắn cho tình huống request bị retry hoặc response bị mất, phải giới hạn theo thiết kế rõ ràng, ghi audit và không làm mất khả năng phát hiện replay.

## 6. Phát hiện reuse và xử lý token replay

Reuse detection là khả năng nhận biết refresh token đã bị thay thế nhưng vẫn được gửi lại. Đây có thể là dấu hiệu client dùng token cũ do lỗi đồng bộ, hoặc kẻ tấn công đang sử dụng bản sao đã đánh cắp.

Với rotation có theo dõi token family, server có thể phát hiện:

- Token đã được đánh dấu consumed nhưng lại được sử dụng.
- Token cũ xuất hiện sau khi token mới đã được phát hành.
- Một family được sử dụng từ các ngữ cảnh bất thường.
- Một token được gửi bởi client hoặc sender khác với ràng buộc ban đầu.

Khi phát hiện reuse đáng ngờ, một biện pháp phổ biến là thu hồi toàn bộ token family hoặc grant liên quan, yêu cầu xác thực lại và phát cảnh báo. Cần đánh giá tác động vì reuse cũng có thể xuất phát từ race condition trong ứng dụng.

Ứng dụng nên tránh nhiều tab hoặc nhiều worker cùng refresh một token. Có thể dùng cơ chế single-flight, lock hoặc phối hợp trạng thái phiên giữa các tab. Khi refresh thất bại vì token đã bị thay thế, client nên dừng retry tự động và chuyển sang quy trình phục hồi phiên phù hợp.

Không nên chỉ thu hồi token cũ rồi tiếp tục cấp token mới cho cùng family mà không xem xét nguồn reuse. Làm như vậy có thể giữ quyền truy cập cho kẻ tấn công đang sở hữu bản sao token.

## 7. Sender-constrained refresh token

Sender-constrained token gắn khả năng sử dụng token với một khóa hoặc danh tính của client. Kẻ tấn công lấy được chuỗi token nhưng không có khóa tương ứng sẽ khó sử dụng token từ một thiết bị hoặc môi trường khác.

Hai cơ chế thường gặp:

- **Mutual TLS (mTLS):** token được ràng buộc với certificate của client. Khi sử dụng, client chứng minh sở hữu private key tương ứng.
- **Demonstrating Proof of Possession (DPoP):** client gửi proof được ký bằng khóa riêng và token có thể được ràng buộc với khóa công khai tương ứng.

Các cơ chế này giảm rủi ro replay của bearer token, nhưng không thay thế bảo vệ thiết bị và khóa. Nếu kẻ tấn công chiếm được cả token lẫn khả năng sử dụng khóa, sender constraint có thể không đủ ngăn lạm dụng.

Khi triển khai, cần xác định cách quản lý khóa, xoay vòng khóa, thu hồi certificate, kiểm tra proof, thời gian hợp lệ và cách xử lý thiết bị mất. Không tự tạo cơ chế proof riêng nếu có chuẩn và thư viện đã được duy trì.

## 8. Lưu trữ refresh token theo loại client

Nơi lưu trữ phụ thuộc vào kiến trúc ứng dụng. Mục tiêu là giảm khả năng token bị đọc bởi mã không đáng tin cậy, người dùng khác hoặc phần mềm độc hại.

| Loại client | Cách lưu trữ nên cân nhắc | Điểm cần tránh |
|---|---|---|
| Ứng dụng web có backend (BFF) | Giữ refresh token phía server; trình duyệt chỉ giữ session cookie an toàn | Đưa refresh token xuống JavaScript nếu không cần |
| Single-page application (SPA) | Ưu tiên kiến trúc BFF; nếu lưu token ở client, giảm thời gian tồn tại và hạn chế khả năng truy cập | Lưu refresh token dài hạn trong localStorage |
| Ứng dụng di động | Secure storage của hệ điều hành, Keychain hoặc Keystore phù hợp | Plaintext trong file, log, backup không bảo vệ |
| Desktop application | Kho credential của hệ điều hành hoặc cơ chế bảo vệ tương đương | File cấu hình hoặc registry không mã hóa |
| Confidential backend | Secret manager hoặc kho credential được kiểm soát, phân quyền tối thiểu | Hardcode trong source, image, biến build hoặc log |
| Workload/service account | Credential ngắn hạn hoặc cơ chế workload identity khi khả thi | Dùng refresh token của người dùng cho workload |

Với ứng dụng trình duyệt, JavaScript chạy cùng origin có thể truy cập localStorage và sessionStorage. XSS có thể lấy token từ những nơi này. Mô hình Backend for Frontend (BFF) thường giảm việc đưa refresh token vào môi trường trình duyệt: backend giữ token và trình duyệt dùng cookie session với thuộc tính HttpOnly, Secure, SameSite phù hợp. Cookie vẫn cần bảo vệ CSRF và quản lý session đúng cách.

Nếu kiến trúc SPA buộc phải giữ token phía client, cần đánh giá rõ rủi ro XSS, giới hạn quyền, dùng Authorization Code Flow với PKCE và áp dụng rotation hoặc sender constraint cho public client. Không nhúng client secret vào mã JavaScript vì người dùng có thể trích xuất nó.

## 9. Giới hạn scope, audience và client

Refresh token phải gắn với đúng authorization grant và client đã nhận token. Server cần xác minh:

- Client gửi token có đúng client đã được cấp grant không?
- Token thuộc đúng subject hoặc tài khoản nào?
- Grant còn hiệu lực và chưa bị thu hồi không?
- Scope yêu cầu có nằm trong quyền ban đầu không?
- Resource hoặc audience có đúng với mục đích đã cấp không?
- Client có đáp ứng cơ chế xác thực hoặc sender constraint không?

Client không được dùng refresh token để tự mở rộng quyền. Nếu request yêu cầu scope mới, server chỉ được cấp trong giới hạn cho phép của grant và chính sách; refresh không phải con đường xin quyền tùy ý. Tương tự, token không nên được dùng để lấy access token cho resource ngoài phạm vi đã được cấp nếu chưa có quy trình cấp quyền phù hợp.

Nên giới hạn access token theo audience và resource cần thiết. Một access token dành cho API đơn hàng không nên được chấp nhận tại API quản trị chỉ vì cùng một authorization server phát hành nó.

## 10. Expiration, inactivity và rotation policy

Thời hạn refresh token cần cân bằng giữa trải nghiệm người dùng và rủi ro khi credential bị mất. Có thể áp dụng hai loại thời hạn:

- **Absolute lifetime:** thời điểm hết hạn cố định tính từ khi grant hoặc phiên được tạo, không kéo dài vô hạn chỉ vì token được dùng.
- **Idle lifetime:** hết hạn nếu không có hoạt động refresh trong một khoảng thời gian quy định.

Rotation thay token sau mỗi lần sử dụng nhưng không nhất thiết đặt lại toàn bộ thời hạn tuyệt đối. Chính sách cần nêu rõ token mới kế thừa hay tính lại mốc nào.

Các yếu tố để chọn thời hạn:

- Mức nhạy cảm của dữ liệu và quyền được cấp.
- Loại client và khả năng bảo vệ thiết bị.
- Có rotation hoặc sender constraint không.
- Rủi ro thiết bị bị mất hoặc dùng chung.
- Khả năng yêu cầu người dùng xác thực lại.
- Yêu cầu nghiệp vụ và thời gian phiên cần duy trì.
- Khả năng thu hồi phiên và phát hiện compromise.

Tài khoản quản trị, tài khoản có quyền cao hoặc ứng dụng truy cập dữ liệu nhạy cảm nên có chính sách chặt hơn. Khi có thay đổi rủi ro, có thể yêu cầu step-up authentication thay vì tiếp tục refresh âm thầm.

## 11. Thu hồi refresh token và đăng xuất

Thu hồi có thể xảy ra ở nhiều cấp:

- Một refresh token cụ thể.
- Toàn bộ token family của một phiên.
- Một grant hoặc client authorization.
- Tất cả phiên của một tài khoản.
- Các token gắn với một thiết bị bị mất hoặc nghi ngờ bị xâm nhập.

Các sự kiện thường cần xem xét thu hồi:

- Người dùng chủ động logout.
- Người dùng đổi mật khẩu hoặc khôi phục tài khoản.
- MFA hoặc passkey bị reset.
- Tài khoản bị khóa, vô hiệu hóa hoặc nhân viên rời tổ chức.
- Quyền hoặc vai trò thay đổi đáng kể.
- Phát hiện refresh token reuse hoặc dấu hiệu đánh cắp.
- Client bị thu hồi quyền hoặc bị xác định không còn đáng tin cậy.
- Thiết bị bị mất hoặc bị xâm nhập.

Logout cần được định nghĩa theo phạm vi. Xóa token khỏi thiết bị chỉ xóa bản cục bộ; nó không bảo đảm token đã bị vô hiệu hóa tại authorization server. Ứng dụng nên gọi cơ chế revocation khi được hỗ trợ và xóa dữ liệu phiên cục bộ sau khi xử lý.

Thu hồi refresh token không nhất thiết làm access token đã phát hành mất hiệu lực ngay lập tức. Nếu access token là JWT tự chứa, resource server có thể tiếp tục chấp nhận tới khi token hết hạn, trừ khi có cơ chế kiểm tra trạng thái, denylist hoặc sự kiện thu hồi được áp dụng. Vì vậy, access token nên có thời hạn phù hợp và API nhạy cảm có thể cần kiểm tra trạng thái phiên hoặc token theo thiết kế.

## 12. Xử lý lỗi, retry và request đồng thời

Refresh là một thao tác có trạng thái. Lỗi mạng có thể xảy ra sau khi server đã xoay vòng token nhưng trước khi client nhận được response. Nếu client gửi lại token cũ, server có thể xem đó là reuse.

Client cần:

- Chỉ cho phép một request refresh đang chạy cho mỗi phiên hoặc token family.
- Cập nhật token mới trước khi phát các request tiếp theo cần access token.
- Phân biệt lỗi mạng tạm thời với lỗi token không hợp lệ hoặc đã bị thu hồi.
- Không retry vô hạn với cùng refresh token.
- Nếu kết quả không rõ sau rotation, thực hiện chiến lược phục hồi được thiết kế trước.
- Chuyển về đăng nhập lại khi grant đã hết hạn hoặc bị thu hồi.
- Không ghi token vào log khi debug lỗi.

Server cần cập nhật trạng thái token theo cách nguyên tử và bảo đảm không có hai refresh request đồng thời cùng tiêu thụ một token thành công. Nếu hỗ trợ grace period cho retry, phải giới hạn thời gian và ngữ cảnh, đồng thời vẫn giữ khả năng phát hiện token được sử dụng từ sender khác hoặc sau khoảng cho phép.

Các lỗi như invalid_grant cần được xử lý theo cách không tiết lộ token có tồn tại, còn hiệu lực hay thuộc tài khoản nào cho bên không được phép. Client không nên lặp lại refresh khi nhận lỗi xác định rằng grant không còn hợp lệ.

## 13. Logging, giám sát và phát hiện bất thường

Refresh token event là tín hiệu quan trọng để phát hiện chiếm đoạt phiên. Audit log nên ghi metadata đủ để điều tra:

- Client ID và định danh subject hoặc account theo chính sách.
- Token family ID hoặc định danh nội bộ không thể dùng để xác thực.
- Thời điểm, kết quả và loại grant.
- Scope và resource được cấp.
- Client authentication method hoặc sender constraint được xác minh.
- Thiết bị hoặc ngữ cảnh phiên ở mức phù hợp.
- Token rotation, reuse, revocation và expiration event.
- Lý do thu hồi và hệ thống hoặc người khởi tạo.
- Correlation ID để nối sự kiện giữa authorization server và ứng dụng.

Không ghi giá trị refresh token, access token, client secret, private key hoặc authorization code. Nếu cần liên kết token trong log, dùng ID nội bộ hoặc fingerprint được tạo bằng cơ chế an toàn, không lưu bản token có thể replay.

Các tín hiệu cần giám sát:

- Refresh token cũ được dùng lại sau rotation.
- Một token family xuất hiện từ client hoặc sender khác thường.
- Tăng đột biến số lần refresh hoặc lỗi invalid_grant.
- Refresh sau thời gian dài không hoạt động hoặc từ thiết bị mới.
- Nhiều tài khoản cùng refresh từ một nguồn bất thường.
- Refresh token được dùng sau logout, password reset hoặc account disable.
- Client yêu cầu scope hoặc resource khác với hành vi thông thường.
- Một phiên có refresh liên tục nhưng không có hoạt động người dùng hợp lý.

Không nên kết luận compromise chỉ từ địa chỉ IP thay đổi, vì mạng di động, VPN hoặc proxy có thể làm IP thay đổi tự nhiên. Kết hợp nhiều tín hiệu và ngữ cảnh trước khi khóa phiên hoặc yêu cầu xác thực lại.

## 14. Ví dụ: rotation và phát hiện reuse

Giả sử một ứng dụng có refresh token R1. Khi access token hết hạn, ứng dụng gửi R1 tới authorization server. Server xác minh grant, phát hành access token mới cùng refresh token R2, rồi đánh dấu R1 đã được sử dụng.

Nếu ứng dụng lưu R2 và tiếp tục hoạt động, luồng diễn ra bình thường. Nhưng nếu một bên khác giữ bản sao R1 và thử dùng sau đó, server nhận thấy R1 đã bị thay thế. Đây là dấu hiệu có thể xảy ra replay.

Phản ứng tham khảo:

1. Ghi nhận reuse event và token family liên quan.
2. Thu hồi family hoặc grant theo chính sách.
3. Từ chối phát hành access token mới từ token cũ.
4. Thông báo hoặc yêu cầu người dùng xác thực lại.
5. Rà soát phiên, thiết bị, client và hoạt động gần thời điểm xảy ra.
6. Kiểm tra liệu có race condition do nhiều tab hoặc retry đồng thời.
7. Nếu có dấu hiệu đánh cắp, thu hồi các credential liên quan và chuyển quy trình ứng phó sự cố.
8. Lưu bằng chứng và cập nhật trạng thái phiên.

Nếu sự kiện đến từ race condition, cần sửa phối hợp refresh ở client và cách xử lý trạng thái ở server. Không nên đơn giản tắt reuse detection vì điều đó loại bỏ một tín hiệu quan trọng về token bị sao chép.

## 15. Checklist triển khai refresh token an toàn

Khi thiết kế hoặc rà soát refresh token, hãy kiểm tra:

- [ ] Refresh token chỉ được gửi tới authorization server qua TLS, không gửi tới resource server.
- [ ] Token có entropy đủ mạnh, gắn với đúng client, subject, grant và phiên.
- [ ] Có thời hạn tuyệt đối và chính sách hết hạn khi không hoạt động.
- [ ] Public client dùng rotation hoặc sender-constrained refresh token theo mô hình bảo mật phù hợp.
- [ ] Token cũ bị vô hiệu hóa sau rotation và server có theo dõi token family.
- [ ] Reuse detection có phản ứng rõ ràng, bao gồm thu hồi family hoặc grant khi phù hợp.
- [ ] Client tránh nhiều request refresh đồng thời và xử lý retry có kiểm soát.
- [ ] Token được lưu trong kho phù hợp với nền tảng; không hardcode hoặc lưu plaintext trong nơi không an toàn.
- [ ] Trình duyệt ưu tiên BFF hoặc kiến trúc giảm khả năng JavaScript truy cập refresh token.
- [ ] Cookie session có thuộc tính bảo vệ phù hợp và có kiểm soát CSRF.
- [ ] Scope và audience không thể được mở rộng tùy ý qua refresh.
- [ ] Client authentication hoặc sender constraint được xác minh ở token endpoint khi áp dụng.
- [ ] Logout, password reset, MFA reset, account disable và sự kiện compromise kích hoạt thu hồi phù hợp.
- [ ] Access token có thời hạn và cơ chế kiểm tra trạng thái tương xứng với rủi ro.
- [ ] Log không chứa token, secret, authorization code hoặc private key.
- [ ] Có cảnh báo cho reuse, refresh bất thường và token được dùng sau thu hồi.
- [ ] Có kiểm thử rotation, replay, race condition, expiration, revocation và mất kết nối.
- [ ] Tài liệu và inventory ghi rõ owner, client, grant, resource, policy và quy trình vận hành.

Refresh token giúp duy trì phiên mà không yêu cầu người dùng xác thực lại liên tục, nhưng cũng tạo ra credential có giá trị cao và thời gian tồn tại dài. Khi token được ràng buộc đúng client và grant, lưu trữ an toàn, xoay vòng có theo dõi, phát hiện reuse, giới hạn thời hạn và thu hồi đồng bộ với vòng đời tài khoản, tổ chức có thể giảm nguy cơ đánh cắp và lạm dụng phiên trong khi vẫn duy trì trải nghiệm đăng nhập phù hợp.
