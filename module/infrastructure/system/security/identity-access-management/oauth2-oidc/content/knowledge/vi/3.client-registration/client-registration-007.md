# Quyền quản trị cấu hình client và vòng đời đăng ký

Đăng ký client là bước một ứng dụng được nhận diện và cấu hình trong Authorization Server hoặc nền tảng danh tính. Bản đăng ký xác định ứng dụng nào được phép khởi tạo luồng OAuth/OIDC, được dùng loại grant nào, được chuyển hướng về đâu, xác thực với token endpoint bằng cách nào và có thể yêu cầu những quyền nào. Vì cấu hình này tạo ra ranh giới tin cậy giữa ứng dụng với hệ thống cấp quyền, quyền tạo, sửa, đọc và xóa client registration cần được quản trị chặt chẽ trong toàn bộ vòng đời của ứng dụng.

Bài học thuộc module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`. Module giúp phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token và ID token, xác minh token, quản lý phiên, consent, refresh và thu hồi, phòng vệ trước tấn công, áp dụng cho ứng dụng web, mobile và dịch vụ. Nội dung bài trình bày ở mức giao thức và kiến trúc bảo mật chung, không phụ thuộc Java, Spring hay một framework cụ thể.

## 1. Client registration là gì và vì sao cần quản trị?

**Client registration** là bản ghi cấu hình mà Authorization Server dùng để nhận diện một ứng dụng OAuth/OIDC. Mỗi client thường có một `client_id`. Tùy loại client và chính sách, bản ghi có thể bao gồm:

- Tên ứng dụng, chủ sở hữu, nhóm vận hành và thông tin liên hệ.
- Các `redirect_uri` được phép nhận phản hồi sau khi người dùng hoàn tất cấp quyền.
- Loại grant và response type được phép sử dụng.
- Phương thức xác thực client tại token endpoint, nếu client cần xác thực.
- Khóa công khai hoặc địa chỉ `jwks_uri` dùng để xác minh chữ ký hoặc xác thực client.
- Các scope hoặc quyền mà client được phép yêu cầu theo chính sách của Authorization Server.
- Cấu hình OIDC liên quan, chẳng hạn loại ứng dụng, URI đăng xuất hoặc thông tin chính sách khi nhà cung cấp hỗ trợ.

Một client registration không phải tài khoản người dùng và cũng không phải access token. Nó là cấu hình tin cậy được Authorization Server tham chiếu khi xử lý yêu cầu. Nếu redirect URI bị sửa thành địa chỉ của kẻ tấn công, authorization code có thể bị chuyển đến sai nơi. Nếu một client bị bật grant hoặc scope không cần thiết, ứng dụng có thể nhận quyền vượt quá mục đích ban đầu. Nếu client secret hoặc khóa riêng bị lộ, bên khác có thể mạo danh confidential client.

Vì vậy, quyền quản trị client registration là quyền có tác động đến bảo mật toàn hệ thống. Người có quyền sửa cấu hình có thể thay đổi cách token được cấp và nơi thông tin xác thực được gửi đến. Quyền này cần được giới hạn theo ứng dụng, môi trường và trách nhiệm công việc.

## 2. Phân biệt quản trị client với sử dụng client

Có hai nhóm hoạt động khác nhau:

| Hoạt động | Ai hoặc thành phần nào thực hiện? | Ví dụ |
|---|---|---|
| Quản trị registration | Chủ sở hữu ứng dụng, quản trị viên nền tảng hoặc hệ thống đăng ký được ủy quyền | Tạo client, sửa redirect URI, xoay client secret, khóa hoặc xóa đăng ký. |
| Sử dụng client trong runtime | Ứng dụng đã được đăng ký | Chuyển người dùng đến authorization endpoint, đổi authorization code, xin access token và gọi API. |
| Quản trị người dùng và consent | Người dùng hoặc bộ phận quản trị danh tính theo chính sách | Người dùng chấp thuận quyền; quản trị viên xử lý tài khoản hoặc chính sách consent. |
| Bảo vệ tài nguyên | Resource Server và chủ sở hữu API | Xác minh access token, kiểm tra scope và quyền trên tài nguyên. |

Một người dùng cuối thường không cần quyền sửa client registration để đăng nhập hoặc chấp thuận scope. Ứng dụng cũng không nên tự có quyền thay đổi cấu hình đăng ký chỉ vì nó đang sử dụng `client_id`. Quản trị registration phải đi qua kênh quản trị riêng, được xác thực và phân quyền độc lập với luồng OAuth runtime.

`client_id` thường không phải bí mật và có thể xuất hiện trong yêu cầu authorization. Tuy nhiên, biết `client_id` không đồng nghĩa có quyền quản trị client. API quản trị phải yêu cầu danh tính và quyền quản trị riêng, đồng thời kiểm tra người gọi có được phép quản lý đúng client đó hay không.

## 3. Phân quyền quản trị và tách nhiệm vụ

Không nên cấp một vai trò toàn quyền cho tất cả người phát triển hoặc vận hành. Một mô hình quản trị có thể phân chia trách nhiệm như sau. Đây là mô hình tham khảo; tên vai trò cụ thể tùy tổ chức và nền tảng.

| Vai trò | Quyền phù hợp | Giới hạn nên áp dụng |
|---|---|---|
| Chủ sở hữu ứng dụng (application owner) | Đề xuất tạo client, quản lý thông tin mô tả, xác nhận mục đích và người phụ trách | Chỉ quản lý client thuộc ứng dụng hoặc nhóm của mình. |
| Quản trị viên client | Tạo và cập nhật metadata, redirect URI, grant, scope được phép và credential | Chỉ thao tác trong tenant, dự án hoặc môi trường được giao; thao tác nhạy cảm cần phê duyệt nếu chính sách yêu cầu. |
| Người phê duyệt bảo mật | Xem xét redirect URI, loại grant, scope, phương thức xác thực client và rủi ro | Có thể phê duyệt hoặc từ chối thay đổi; không nhất thiết cần quyền đọc bí mật. |
| Quản trị viên nền tảng | Quản lý chính sách đăng ký, giới hạn tenant, quy tắc xác thực và khả năng thu hồi | Quyền rộng phải được bảo vệ bằng xác thực mạnh, giám sát và quy trình khẩn cấp. |
| Kiểm toán viên | Đọc lịch sử thay đổi, người thực hiện, thời điểm và kết quả | Chỉ đọc; không được sửa metadata hoặc credential. |
| Ứng dụng tự đăng ký (nếu được cho phép) | Tạo hoặc quản lý client trong phạm vi được cấp | Bị giới hạn bởi chính sách tự đăng ký, quota, loại client và tập metadata cho phép. |

Áp dụng các nguyên tắc sau:

1. **Đặc quyền tối thiểu:** chỉ cấp quyền quản trị cần cho công việc, giới hạn theo client hoặc nhóm client.
2. **Tách nhiệm vụ:** người yêu cầu thay đổi nhạy cảm và người phê duyệt có thể là hai chủ thể khác nhau.
3. **Xác thực mạnh:** tài khoản quản trị cần MFA hoặc phương thức xác thực mạnh tương đương; phiên quản trị cần thời hạn và kiểm soát phù hợp.
4. **Quyền theo môi trường:** cấu hình phát triển, thử nghiệm và sản xuất cần tách biệt; quyền trên môi trường thử nghiệm không tự động mở rộng sang sản xuất.
5. **Kiểm toán được:** mọi thay đổi quan trọng phải gắn với danh tính người hoặc workload thực hiện, thời điểm, giá trị trước/sau và lý do thay đổi.
6. **Thu hồi nhanh:** có thể khóa quyền quản trị hoặc vô hiệu hóa client khi phát hiện tài khoản quản trị hay credential bị xâm phạm.

Việc một người là chủ sở hữu ứng dụng không tự động có nghĩa người đó được đọc client secret, tải khóa riêng hoặc cấp quyền không giới hạn. Metadata mô tả ứng dụng và credential dùng để chứng minh danh tính client là hai loại dữ liệu có mức nhạy cảm khác nhau.

## 4. Metadata quan trọng trong client registration

Authorization Server có thể hỗ trợ các trường metadata theo RFC 7591 và các đặc tả mở rộng. Tên trường và tập giá trị hợp lệ cần tuân theo giao thức cùng chính sách của nhà cung cấp.

| Metadata | Vai trò quản trị | Lưu ý bảo mật |
|---|---|---|
| `client_id` | Định danh client trong Authorization Server | Thường được công khai; không dùng làm bằng chứng xác thực. |
| `client_name` | Tên hiển thị để quản trị viên và người dùng nhận diện ứng dụng | Dùng tên rõ ràng, tránh mạo danh thương hiệu hoặc ứng dụng khác. |
| `redirect_uris` | Danh sách URI nhận phản hồi authorization | So khớp chặt với URI đã đăng ký; không cho phép mẫu quá rộng hoặc wildcard tùy tiện. |
| `grant_types` | Các loại grant client được phép sử dụng | Chỉ bật loại cần thiết cho kiến trúc và luồng thực tế. |
| `response_types` | Kiểu phản hồi authorization được hỗ trợ | Ứng dụng người dùng hiện đại thường dùng `code`; tránh bật kiểu cũ không cần thiết. |
| `token_endpoint_auth_method` | Phương thức client xác thực tại token endpoint | Chọn theo public/confidential client và khả năng bảo vệ credential. |
| `jwks_uri` hoặc khóa công khai | Cung cấp khóa công khai để xác minh chữ ký hoặc xác thực client | Bảo vệ quyền thay đổi nguồn khóa; theo dõi xoay vòng và khóa cũ bị thu hồi. |
| `scope` hoặc chính sách scope được phép | Giới hạn tập quyền client có thể yêu cầu | Authorization Server vẫn phải áp dụng chính sách cấp quyền và consent. |
| `application_type` | Phân loại ứng dụng, ví dụ web hoặc native trong profile hỗ trợ | Cấu hình phải phản ánh đúng môi trường triển khai. |
| `contacts`, `client_uri` | Thông tin liên hệ và trang ứng dụng | Dùng để vận hành, thông báo sự cố và xác định chủ sở hữu; kiểm tra quyền sở hữu thông tin. |

Ví dụ metadata minh họa cho một confidential web client dùng Authorization Code:

```json
{
  "client_name": "Work Planner Web",
  "application_type": "web",
  "redirect_uris": [
    "https://planner.example.test/oauth/callback"
  ],
  "grant_types": ["authorization_code", "refresh_token"],
  "response_types": ["code"],
  "token_endpoint_auth_method": "private_key_jwt",
  "scope": "openid profile calendar.events.read"
}
```

Đây là ví dụ về metadata đăng ký, không phải cấu hình có thể sao chép nguyên trạng cho mọi nhà cung cấp. Nhà cung cấp có thể yêu cầu trường khác, giới hạn scope hoặc không hỗ trợ một phương thức xác thực cụ thể. `private_key_jwt` yêu cầu client bảo vệ khóa riêng và Authorization Server phải tin cậy khóa công khai tương ứng. Không đưa private key hoặc client secret vào metadata công khai.

### Redirect URI là cấu hình nhạy cảm

Authorization Server chuyển trình duyệt về `redirect_uri` sau khi người dùng hoàn tất yêu cầu. Authorization code có thể xuất hiện trong phản hồi chuyển hướng, vì vậy nếu kẻ tấn công kiểm soát một URI được phép, họ có thể tìm cách đánh cắp code hoặc đưa phản hồi đến một endpoint không mong muốn.

Quy tắc quản trị nên gồm:

- Đăng ký URI đầy đủ, chính xác và chỉ thuộc quyền kiểm soát của ứng dụng.
- So khớp theo quy tắc nghiêm ngặt của Authorization Server; không dùng wildcard trên hostname hoặc đường dẫn nếu không có profile an toàn được quy định.
- Không dùng URL chuyển tiếp mở (open redirector) làm callback.
- Dùng HTTPS cho redirect URI web trong môi trường thực tế; ngoại lệ loopback cho ứng dụng native phải tuân theo quy tắc của profile native app.
- Khi đổi domain hoặc đường dẫn callback, xác minh chủ sở hữu domain và loại bỏ URI cũ sau khi ứng dụng đã chuyển đổi.
- Không tái sử dụng redirect URI của môi trường phát triển cho client sản xuất.

PKCE bảo vệ việc đổi authorization code, nhưng không làm cho redirect URI sai trở nên an toàn. Quản trị redirect URI và kiểm tra `state` vẫn cần thiết.

### Grant, response type và scope phải khớp mục đích

Không bật tất cả grant để “dự phòng”. Ứng dụng có người dùng tương tác thường dùng Authorization Code + PKCE. Dịch vụ máy-với-máy có thể dùng Client Credentials khi quyền thuộc về chính client/workload. Device Authorization phù hợp với thiết bị có khả năng nhập liệu hạn chế nếu Authorization Server hỗ trợ. Các grant cũ hoặc không còn phù hợp với thực hành bảo mật cần bị vô hiệu hóa theo RFC 9700 và chính sách hiện hành.

Scope nên bị giới hạn theo nhu cầu nghiệp vụ. Việc client được phép yêu cầu `calendar.events.read` không có nghĩa mỗi lần yêu cầu server phải cấp scope đó; Authorization Server vẫn xét consent, quyền của người dùng và chính sách. Không nên cấp scope quản trị rộng cho ứng dụng chỉ cần đọc dữ liệu.

## 5. Public client, confidential client và quản lý credential

Phân loại client quyết định cách quản trị thông tin xác thực:

| Loại client | Ví dụ | Credential và cách bảo vệ |
|---|---|---|
| Public client | Ứng dụng mobile, ứng dụng chạy hoàn toàn trong trình duyệt | Không có client secret cố định đáng tin cậy; dùng PKCE cho Authorization Code, bảo vệ token trong môi trường ứng dụng và giới hạn quyền. |
| Confidential client | Backend web, dịch vụ máy chủ có kho bí mật an toàn | Có thể dùng client secret, private key JWT hoặc mutual TLS theo hỗ trợ; bảo vệ khóa/secret bằng secret manager hoặc HSM phù hợp. |

`client_id` thường được gửi trong authorization request và không phải credential. Các credential nhạy cảm gồm client secret, private key, chứng thư, khóa ký và token quản trị registration. Không ghi chúng vào mã nguồn, kho Git, tài liệu công khai, ticket hoặc log. Cần giới hạn người và workload có thể đọc credential, mã hóa khi lưu và truyền, đồng thời theo dõi truy cập.

### Cấp phát và luân chuyển client secret

Nếu dùng client secret, cần tạo giá trị đủ ngẫu nhiên, chỉ hiển thị hoặc bàn giao qua kênh an toàn theo khả năng của nền tảng. Lưu secret trong kho bí mật được kiểm soát truy cập, không nhúng vào ứng dụng public và không tái sử dụng giữa nhiều client.

Một quy trình luân chuyển secret có thể gồm:

1. Xác định chủ sở hữu, client, môi trường và dịch vụ đang dùng secret.
2. Tạo secret mới qua kênh quản trị được bảo vệ; lưu secret mới trong secret manager.
3. Cập nhật dịch vụ sử dụng secret mới và xác minh xác thực client thành công.
4. Trong khoảng chuyển tiếp, chỉ duy trì credential cũ nếu Authorization Server hỗ trợ nhiều credential đồng thời và thời gian chuyển tiếp được giới hạn.
5. Thu hồi secret cũ, kiểm tra log lỗi và xác nhận không còn workload nào sử dụng nó.
6. Ghi nhận thời điểm, người thực hiện, phiên bản credential và kết quả kiểm tra, không ghi giá trị secret.

Nếu nhà cung cấp không hỗ trợ hai secret đồng thời, phải lập kế hoạch chuyển đổi phù hợp để tránh gián đoạn; không kéo dài vô thời hạn việc giữ secret cũ. Khi nghi ngờ lộ secret, thu hồi ngay theo quy trình ứng phó sự cố và xem xét token đã được phát hành bởi client đó.

### Xoay vòng khóa và chứng thư

Với `private_key_jwt` hoặc mutual TLS, client dùng khóa riêng/chứng thư để chứng minh danh tính. Authorization Server cần có khóa công khai hoặc thông tin chứng thư tin cậy để xác minh. Khi xoay khóa, hệ thống thường cần giai đoạn chồng lấp: công bố khóa mới, xác nhận server đã nhận và tin cậy khóa mới, chuyển client sang ký bằng khóa mới, sau đó gỡ khóa cũ khi không còn cần thiết.

Phải kiểm soát quyền cập nhật `jwks_uri` hoặc tập khóa đăng ký. Nếu kẻ tấn công thay được nguồn khóa công khai, họ có thể đưa khóa do mình kiểm soát vào và mạo danh client. Nguồn khóa cần được bảo vệ bằng HTTPS, kiểm soát quyền sở hữu và giám sát thay đổi. Không xóa khóa cũ trước khi các token hoặc giao dịch hợp lệ cần nó đã hết thời hạn, trừ khi xử lý sự cố buộc phải thu hồi ngay.

## 6. Đăng ký tĩnh và đăng ký client động

Có hai cách tổ chức đăng ký thường gặp.

### Đăng ký tĩnh (static registration)

Quản trị viên hoặc quy trình nội bộ tạo client registration trước khi ứng dụng chạy. Thông tin như redirect URI, grant, scope, loại client và phương thức xác thực được nhập qua giao diện quản trị hoặc API nội bộ. Cách này phù hợp với số lượng ứng dụng có kiểm soát, môi trường doanh nghiệp hoặc hệ thống cần phê duyệt trước khi cấp quyền.

Ưu điểm là có thể kiểm tra chủ sở hữu, mục đích, domain, loại grant và scope trước khi kích hoạt. Nhược điểm là quy trình có thể chậm nếu tổ chức có nhiều ứng dụng hoặc cần tự động hóa nhiều môi trường. Có thể tự động hóa đăng ký tĩnh bằng pipeline có kiểm soát, miễn là pipeline được cấp quyền giới hạn và mọi thay đổi được kiểm toán.

### Đăng ký client động (Dynamic Client Registration)

RFC 7591 định nghĩa giao thức cho phép client gửi metadata đến registration endpoint để yêu cầu tạo một client registration. Authorization Server kiểm tra metadata theo chính sách rồi trả về thông tin đăng ký, thường bao gồm `client_id` và các trường được cấp. Cách này hữu ích khi có nhiều client được tạo tự động hoặc cần tích hợp theo chuẩn liên tổ chức.

Đăng ký động không có nghĩa bất kỳ ai cũng được phép tạo client không giới hạn. Registration endpoint công khai có thể bị lạm dụng để tạo client giả mạo, chiếm quota, đăng ký redirect URI độc hại hoặc làm tăng chi phí vận hành. Authorization Server cần quyết định ai được đăng ký, metadata nào được chấp nhận, có cần xác thực người đăng ký hay software statement hay không, giới hạn tốc độ và số lượng đăng ký, cũng như quy trình rà soát và thu hồi.

Một quy trình động có kiểm soát có thể như sau:

1. Client hoặc hệ thống triển khai xác thực với registration endpoint theo chính sách.
2. Client gửi metadata cần thiết, bao gồm tên, redirect URI, grant, response type và phương thức xác thực dự kiến.
3. Authorization Server kiểm tra định dạng, loại client, quyền của bên đăng ký và các quy tắc tin cậy.
4. Nếu hợp lệ, server tạo registration, cấp `client_id` và trả metadata đã được chấp nhận; credential chỉ được cấp theo loại client và chính sách.
5. Chủ sở hữu lưu kết quả đăng ký trong kho cấu hình được kiểm soát, sau đó triển khai ứng dụng và kiểm tra luồng thực tế.
6. Khi cần thay đổi hoặc xóa, chủ sở hữu dùng kênh quản lý registration được cấp quyền và ghi lại lịch sử.

**Software statement** là một tuyên bố có chữ ký về phần mềm hoặc metadata của client, được một bên tin cậy phát hành. Authorization Server có thể dùng nó để xác minh nguồn gốc hoặc chính sách của client trong hệ sinh thái có quản lý. Chỉ chấp nhận software statement từ issuer đã tin cậy và kiểm tra chữ ký, thời hạn, audience cùng nội dung theo profile tương ứng; không xem một JSON tự khai báo là bằng chứng tin cậy.

## 7. Quyền quản lý registration động và registration access token

RFC 7592 mô tả giao thức quản lý registration động. Khi Authorization Server hỗ trợ, kết quả đăng ký có thể cung cấp một `registration_client_uri` và `registration_access_token` để client hoặc bên được ủy quyền đọc, cập nhật hoặc xóa bản đăng ký thông qua registration management endpoint.

`registration_access_token` là credential quản trị registration. Nó có thể cho phép thay đổi metadata của client nên phải được bảo vệ như bí mật có quyền cao. Không nhầm nó với:

- `client_id`: mã định danh client, thường công khai.
- Client secret hoặc private key: credential để confidential client xác thực tại token endpoint.
- Access token tài nguyên: token dùng để gọi Resource Server.
- ID token: token OIDC client xác minh để nhận thông tin xác thực người dùng.

Nếu registration access token bị lộ, kẻ tấn công có thể thử đọc hoặc thay đổi cấu hình, chẳng hạn thêm redirect URI, thay khóa hoặc xóa client. Hệ thống quản lý cần giới hạn token theo đúng registration, bảo vệ khi lưu/truyền, không ghi vào log và thu hồi khi không còn cần thiết. Nếu nghi ngờ bị lộ, cần thu hồi token quản trị, kiểm tra lịch sử thay đổi registration, khôi phục metadata tin cậy và đánh giá credential hoặc token runtime có thể bị ảnh hưởng.

Không phải mọi Authorization Server đều hỗ trợ RFC 7592 hoặc cung cấp cùng một mô hình quản lý. Nếu nền tảng dùng API quản trị riêng, cần áp dụng nguyên tắc tương đương: xác thực người quản trị, phân quyền theo client, bảo vệ credential quản lý, ghi audit log và hỗ trợ thu hồi.

## 8. Vòng đời đăng ký client

OAuth không bắt buộc tổ chức phải dùng một bộ trạng thái nội bộ cố định cho vòng đời registration. Một quy trình vận hành có thể mô hình hóa các giai đoạn dưới đây để bảo đảm có người chịu trách nhiệm và có điểm kiểm soát.

```mermaid
flowchart TD
    A[Đề xuất client] --> B[Thẩm định chủ sở hữu và mục đích]
    B --> C{Cấu hình đạt yêu cầu?}
    C -- Không --> D[Từ chối hoặc yêu cầu sửa]
    D --> A
    C -- Có --> E[Tạo registration và credential]
    E --> F[Kiểm thử redirect, grant, scope và token]
    F --> G{Kiểm thử đạt?}
    G -- Không --> H[Khóa hoặc sửa cấu hình]
    H --> F
    G -- Có --> I[Kích hoạt và giám sát]
    I --> J[Đánh giá định kỳ hoặc thay đổi]
    J --> K{Còn nhu cầu sử dụng?}
    K -- Có --> I
    K -- Không --> L[Thu hồi credential và ngừng registration]
    L --> M[Lưu hồ sơ kiểm toán]
```

### Đề xuất và thẩm định

Người yêu cầu cần nêu tên ứng dụng, mục đích, chủ sở hữu nghiệp vụ, đội vận hành, môi trường, API cần truy cập, loại người dùng, grant dự kiến và dữ liệu sẽ xử lý. Người thẩm định kiểm tra ứng dụng có thực sự cần OAuth/OIDC, loại client phù hợp, redirect URI có thuộc quyền kiểm soát, scope có tối thiểu và có cần quyền app-only hay delegated.

Nếu client yêu cầu quyền nhạy cảm, scope quản trị, truy cập dữ liệu nhiều tenant hoặc quyền app-only rộng, cần phê duyệt theo chính sách riêng. Việc chấp thuận một client registration không đồng nghĩa mọi yêu cầu consent sau này đều tự động được chấp thuận.

### Tạo và cấu hình

Khi tạo registration, cấp `client_id`, cấu hình redirect URI, grant, response type, scope được phép, phương thức xác thực client và khóa/credential theo loại ứng dụng. Ghi nhận chủ sở hữu cùng ngày tạo và ngày rà soát tiếp theo. Với public client, cấu hình PKCE cho Authorization Code và không cấp client secret giả tạo.

### Kiểm thử trước khi kích hoạt

Kiểm tra ít nhất các trường hợp:

- Redirect URI đã đăng ký được chấp nhận; URI không đăng ký, wildcard không hợp lệ và domain ngoài phạm vi bị từ chối.
- Grant và response type được bật hoạt động đúng; grant bị cấm bị từ chối.
- PKCE được yêu cầu cho luồng phù hợp; code không thể đổi nếu thiếu hoặc sai `code_verifier`.
- Client xác thực đúng phương thức đã đăng ký; secret, khóa hoặc chứng thư sai bị từ chối.
- Scope ngoài danh sách cho phép không được cấp; Resource Server kiểm tra audience và quyền trên tài nguyên.
- Consent, refresh, thu hồi và logout hoạt động theo chính sách của hệ thống.
- Log không chứa secret, private key, access token, refresh token hoặc registration access token.

### Vận hành và rà soát định kỳ

Trong thời gian hoạt động, theo dõi các lần xác thực client thất bại, thay đổi redirect URI, yêu cầu scope bất thường, lỗi chữ ký, credential sắp hết hạn, thay đổi chủ sở hữu và hoạt động quản trị. Rà soát định kỳ để xác nhận client còn được sử dụng, chủ sở hữu còn hợp lệ, scope còn cần thiết, redirect URI còn thuộc quyền kiểm soát và credential còn trong vòng đời cho phép.

Khi ứng dụng đổi domain, nhà cung cấp, kiến trúc hoặc loại client, hãy đánh giá lại registration. Ví dụ, một ứng dụng chuyển từ public client sang backend confidential không nên chỉ đổi nhãn loại client; cần thiết kế lại nơi lưu credential, phương thức xác thực, luồng redirect và quyền truy cập.

### Tạm ngưng, thu hồi và xóa

Khi phát hiện rủi ro, có thể tạm ngưng client hoặc thu hồi credential để chặn yêu cầu mới. Khi ứng dụng không còn nhu cầu, cần ngừng triển khai, thu hồi secret/khóa và registration access token, xóa hoặc vô hiệu hóa registration theo chính sách, đồng thời xử lý refresh token và quyền đã cấp.

Xóa client registration không nhất thiết tự động vô hiệu hóa mọi access token đã phát hành. Cách token bị ảnh hưởng phụ thuộc định dạng, thời hạn, cơ chế introspection/revocation và cách Resource Server kiểm tra trạng thái. Vì vậy, decommission cần bao gồm cả việc thu hồi token hoặc grant còn hiệu lực theo khả năng của nền tảng, vô hiệu hóa refresh token, kiểm tra phiên ứng dụng và cập nhật chính sách ở API.

Hồ sơ kiểm toán nên giữ thông tin cần thiết để truy nguyên sau khi xóa: client ID, chủ sở hữu, mục đích, thời điểm tạo/ngừng, người phê duyệt, các lần thay đổi quan trọng và lý do decommission. Không giữ lại giá trị credential đã thu hồi trong hồ sơ thông thường.

## 9. Quản lý thay đổi và kiểm toán

Mọi thay đổi có thể ảnh hưởng nơi nhận authorization code, quyền client hoặc khả năng xác thực client đều cần được xem là thay đổi bảo mật. Một bản ghi thay đổi hữu ích gồm:

| Trường kiểm toán | Nội dung cần lưu |
|---|---|
| Đối tượng | `client_id`, tenant hoặc môi trường, loại thao tác. |
| Người thực hiện | Danh tính quản trị viên hoặc workload, vai trò và nguồn yêu cầu. |
| Thời điểm | Thời điểm bắt đầu, hoàn tất và kết quả. |
| Nội dung thay đổi | Metadata trước/sau hoặc bản diff đã loại bỏ dữ liệu bí mật. |
| Lý do | Ticket, yêu cầu thay đổi hoặc sự cố liên quan. |
| Phê duyệt | Người phê duyệt và bằng chứng phê duyệt khi chính sách yêu cầu. |
| Kết quả xác minh | Kiểm thử callback, grant, scope, xác thực client và token sau thay đổi. |

Không ghi giá trị secret hoặc token vào audit log. Nếu cần chứng minh credential nào được triển khai, có thể ghi ID phiên bản trong secret manager hoặc fingerprint khóa công khai. Log cần được bảo vệ chống sửa/xóa trái phép và chỉ cấp quyền đọc cho người có nhiệm vụ.

Để giảm sai sót, nên quản lý metadata không bí mật dưới dạng cấu hình có phiên bản. Thay đổi cần review, kiểm tra và triển khai theo môi trường. Credential được lưu trong hệ thống quản lý bí mật riêng, liên kết bằng tham chiếu hoặc phiên bản thay vì ghi trực tiếp vào tệp cấu hình. Không để pipeline CI/CD có quyền quản trị mọi client nếu chỉ cần cập nhật một nhóm registration.

## 10. Xử lý sự cố liên quan đến client registration

Khi có dấu hiệu client hoặc registration bị xâm phạm, cần xác định phạm vi ảnh hưởng trước khi khôi phục:

1. Xác định `client_id`, môi trường, chủ sở hữu, loại client và API liên quan.
2. Kiểm tra audit log để tìm thay đổi bất thường ở redirect URI, grant, scope, phương thức xác thực, `jwks_uri` hoặc credential.
3. Nếu credential quản trị registration bị lộ, thu hồi registration access token hoặc quyền quản trị liên quan và kiểm tra các thay đổi được thực hiện bằng credential đó.
4. Nếu client secret, private key hoặc chứng thư bị lộ, vô hiệu hóa hoặc xoay vòng credential; đánh giá token và phiên có thể đã được cấp trong thời gian bị xâm phạm.
5. Tạm ngưng client hoặc giới hạn scope/audience nếu cần chặn yêu cầu mới trong khi điều tra.
6. Thu hồi refresh token, grant hoặc access token theo cơ chế nền tảng hỗ trợ; yêu cầu Resource Server kiểm tra trạng thái hoặc chờ token ngắn hạn hết hạn khi không có cơ chế thu hồi tức thời.
7. Khôi phục metadata từ phiên bản tin cậy, xác minh redirect URI và khóa công khai, rồi kiểm thử lại trước khi kích hoạt.
8. Ghi nhận nguyên nhân, tác động, thời gian, biện pháp khắc phục và hành động ngăn tái diễn.

Nếu redirect URI bị thay trái phép, cần xem xét authorization code hoặc token có thể đã bị chuyển hướng đến đâu. Nếu khóa công khai hoặc `jwks_uri` bị thay, cần kiểm tra các lần xác thực client và chữ ký phát sinh trong khoảng thời gian đó. Nếu một quản trị viên bị chiếm quyền, cần rà soát toàn bộ client nằm trong phạm vi quyền của tài khoản, không chỉ client đầu tiên được phát hiện.

## 11. Những sai lầm thường gặp

- **Cho rằng `client_id` là bí mật.** `client_id` chỉ định danh client. Quyền quản trị phải được bảo vệ bằng kênh và credential quản trị riêng.
- **Cho phép mọi người tự đăng ký client.** Đăng ký động cần chính sách xác thực, quota, kiểm tra metadata và giám sát; endpoint tạo client công khai có thể bị lạm dụng.
- **Dùng wildcard redirect URI để tiện triển khai.** Cấu hình quá rộng làm tăng nguy cơ đưa authorization code đến endpoint ngoài ý muốn.
- **Cấp mọi grant và scope cho client.** Mỗi client chỉ nên có luồng và quyền cần thiết cho mục đích đã thẩm định.
- **Nhúng client secret vào ứng dụng mobile hoặc frontend.** Public client không thể giữ bí mật cố định; hãy dùng PKCE và cơ chế phù hợp với nền tảng.
- **Coi registration access token như access token gọi API.** Token quản trị registration có thể sửa cấu hình client; cần bảo vệ như credential quản trị.
- **Không có chủ sở hữu hoặc ngày rà soát.** Client mồ côi có thể tiếp tục giữ quyền và credential không còn người chịu trách nhiệm.
- **Xóa registration rồi cho rằng mọi token đã mất hiệu lực.** Access token đã phát hành có vòng đời riêng; phải xử lý grant, refresh token và cơ chế kiểm tra trạng thái.
- **Ghi secret vào log để dễ điều tra.** Log phải ghi sự kiện và phiên bản credential, không ghi giá trị bí mật.
- **Dùng chung một client registration cho mọi ứng dụng và môi trường.** Việc tách client theo mục đích và môi trường giúp giới hạn phạm vi khi credential hoặc cấu hình bị xâm phạm.

## 12. Ghi nhớ

Client registration là cấu hình tin cậy để Authorization Server nhận diện ứng dụng và quyết định luồng, redirect URI, phương thức xác thực cùng quyền được phép yêu cầu. Quyền quản trị registration cần tách khỏi quyền sử dụng client, quản trị người dùng và consent. Hãy phân quyền theo vai trò và phạm vi, dùng nguyên tắc đặc quyền tối thiểu, phê duyệt thay đổi nhạy cảm và ghi audit log không chứa bí mật. Đăng ký có thể được thực hiện tĩnh hoặc động, nhưng đăng ký động vẫn phải có kiểm soát. Public client không giữ được client secret cố định; confidential client phải bảo vệ secret, khóa và chứng thư. Vòng đời cần bao gồm đề xuất, thẩm định, tạo, kiểm thử, kích hoạt, rà soát, thay đổi, tạm ngưng và decommission. Khi thu hồi hoặc xóa client, cần xử lý cả credential, grant, refresh token và access token theo khả năng của nền tảng.

## Tài liệu chuẩn tham khảo

- RFC 6749 — *The OAuth 2.0 Authorization Framework*.
- RFC 7591 — *OAuth 2.0 Dynamic Client Registration Protocol*.
- RFC 7592 — *OAuth 2.0 Dynamic Client Registration Management Protocol*.
- RFC 8252 — *OAuth 2.0 for Native Apps*, tham khảo các quy tắc redirect cho ứng dụng native.
- RFC 8705 — *OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens*.
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*.
- OpenID Connect Dynamic Client Registration 1.0 — metadata và đăng ký client trong hệ sinh thái OIDC.
