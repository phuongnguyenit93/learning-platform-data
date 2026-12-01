# Direct Access Grants và các rủi ro khi ứng dụng nhận mật khẩu

Direct Access Grants trong Keycloak cho phép một client sử dụng credential người dùng trực tiếp để yêu cầu token theo luồng tương ứng. Cách làm này có thể xuất hiện trong tích hợp cũ, nhưng mở rộng nơi tiếp xúc với mật khẩu từ nhà cung cấp danh tính sang chính ứng dụng và hạ tầng của ứng dụng.

Với thiết kế mới, nên chọn một luồng phù hợp để người dùng xác thực tại Keycloak hoặc nhà cung cấp danh tính được liên kết, thay vì để mọi ứng dụng tự thu thập mật khẩu. Nếu còn phụ thuộc cũ, cần hiểu rủi ro, giới hạn phạm vi và có kế hoạch thay thế cụ thể.

## 1. Mục tiêu bài học

Sau bài học, bạn có thể:

- Giải thích luồng Direct Access Grants và phân biệt với Authorization Code hoặc client credentials.
- Xác định những thành phần có thể tiếp xúc với mật khẩu khi ứng dụng thu thập credential.
- Hiểu giới hạn của luồng đối với xác thực tương tác, MFA, required actions và đăng nhập qua IdP ngoài.
- Đánh giá đúng tác dụng của client authentication, TLS và refresh token.
- Chọn phương án thay thế theo loại ứng dụng.
- Thiết kế kiểm soát tạm thời và chuyển đổi tích hợp cũ mà không làm sai danh tính hoặc quyền.

Nội dung áp dụng cho Keycloak như nền tảng quản lý danh tính chung, không phụ thuộc ngôn ngữ hay framework ứng dụng. Tên mục và khả năng tùy biến cần được kiểm tra theo phiên bản triển khai.

## 2. Luồng này hoạt động như thế nào?

Một client nhận username và password rồi gửi tới token endpoint. Trong cách tích hợp OAuth thường gặp, yêu cầu sử dụng `grant_type=password`.

```text
Người dùng
  -> nhập credential vào ứng dụng
  -> ứng dụng gửi credential tới token endpoint của Keycloak
  -> Keycloak kiểm tra theo Direct Grant flow được áp dụng
  -> phát token nếu các điều kiện đều được đáp ứng
  -> ứng dụng sử dụng token theo hợp đồng API
```

Yêu cầu minh họa:

```http
POST /realms/company/protocol/openid-connect/token
Content-Type: application/x-www-form-urlencoded
Authorization: <xac-thuc-client-neu-duoc-yeu-cau>

grant_type=password&client_id=legacy-app&username=<username-da-ma-hoa-form>&password=<password-da-ma-hoa-form>
```

Đây là thông điệp giải thích giao thức, không phải hướng dẫn đặt mật khẩu thật vào mã nguồn hoặc log. Confidential client phải xác thực theo cơ chế đã đăng ký; public client có mô hình khác và không được bảo vệ bằng một secret nhúng giả định.

Phản hồi có thể có access token và những token khác theo scope cùng chính sách. Việc nhận token thành công không tự cấp mọi quyền và không thay thế kiểm tra audience, role hoặc tài nguyên tại API.

## 3. Khác biệt căn bản với Authorization Code

### Authorization Code với PKCE theo thiết kế phù hợp

```text
Ứng dụng -> trình duyệt tới Keycloak
Người dùng xác thực tại Keycloak hoặc IdP liên kết
Keycloak -> callback trả code
Client -> đổi code và xác minh kết quả
```

Ứng dụng xử lý kết quả giao thức mà không cần nhận password của người dùng.

### Direct Access Grants

```text
Người dùng -> ứng dụng nhận password
Ứng dụng -> gửi password tới Keycloak
```

Ứng dụng trở thành một nơi có thể quan sát, xử lý sai hoặc làm lộ credential. Việc chuyển password qua HTTPS chỉ bảo vệ đường truyền, không làm ứng dụng mất khả năng đọc password mà nó đang nhận.

| Tiêu chí | Authorization Code phù hợp | Direct Access Grants |
|---|---|---|
| Ứng dụng nhận mật khẩu người dùng | Không cần | Có trong mô hình này |
| Xác thực tương tác tập trung | Có qua giao diện và luồng của IdP | Không phải luồng chuyển hướng trình duyệt tương đương |
| Thay đổi trải nghiệm xác thực | Có thể tập trung nhiều hơn ở IdP | Client có thể phải đổi để xử lý thêm credential hoặc điều kiện |
| Callback và liên kết trình duyệt | Có cơ chế giao dịch tương ứng | Không có cùng cấu trúc callback |
| Phạm vi cần bảo vệ credential người dùng | Tập trung ở hệ thống xác thực và kênh phù hợp | Mở rộng tới ứng dụng cùng hạ tầng của nó |

Không dùng việc “ít bước HTTP hơn” làm tiêu chí quyết định nếu phải đổi lấy việc phát tán mật khẩu tới nhiều ứng dụng.

## 4. Mật khẩu đi qua những nơi nào?

Khi ứng dụng có biểu mẫu mật khẩu, dữ liệu có thể đi qua:

```text
Trình duyệt hoặc client người dùng
  -> mã giao diện và dependency
  -> reverse proxy, WAF hoặc gateway
  -> backend ứng dụng
  -> APM, tracing hoặc log nếu cấu hình sai
  -> thư viện HTTP
  -> token endpoint
```

Không phải mọi thành phần chắc chắn lưu mật khẩu, nhưng mỗi nơi tiếp xúc thêm đều cần được cấu hình và kiểm soát.

### Những cách lộ thường gặp

- Ghi toàn bộ request body để chẩn đoán lỗi.
- Lưu credential trong cấu hình, biến môi trường dùng chung hoặc script.
- Gửi mật khẩu qua query string, khiến nó xuất hiện trong URL và log.
- Công cụ theo dõi lỗi thu thập biểu mẫu hoặc biến cục bộ.
- Dependency giao diện hoặc backend bị xâm phạm.
- Ứng dụng chuyển tiếp password tới nhầm endpoint do cấu hình nguồn không tin cậy.
- Cơ chế retry hoặc hàng đợi lưu request chứa credential.

Không lưu password để tự đăng nhập lại sau này. Nếu một hệ thống cần hoạt động lâu dài, cần một mô hình phiên, refresh hoặc danh tính dịch vụ được thiết kế đúng, không phải kho mật khẩu nhân viên.

## 5. TLS và client secret giải quyết phần nào?

### TLS

TLS bảo vệ đường truyền theo các điểm kết nối được tin cậy. Cần kiểm tra certificate và hostname; không tắt xác minh TLS để kết nối token endpoint.

Tuy nhiên, sau khi TLS kết thúc tại một thành phần, dữ liệu vẫn có thể được thành phần đó đọc. TLS không ngăn chính ứng dụng hoặc log của ứng dụng làm lộ password.

### Client authentication

Client authentication cho phép client chứng minh danh tính của nó tại endpoint theo cơ chế đã cấu hình. Điều này khác với chứng minh danh tính người dùng.

Một confidential client bị xâm phạm có thể có cả credential client và password người dùng đi qua. Client secret không làm password mà ứng dụng thu thập trở nên vô hình.

Một public client không thể giữ an toàn một secret dùng chung được phân phối trong mã. Không nhúng secret rồi cho rằng Direct Access Grants đã trở thành một luồng phù hợp cho mọi ứng dụng di động hoặc trình duyệt.

### Hạn chế của biện pháp che dữ liệu

Masking log và bảo vệ bộ nhớ là những kiểm soát cần thiết khi còn xử lý credential, nhưng không thay đổi việc ứng dụng phải nhận password. Mục tiêu dài hạn nên là loại bỏ nhu cầu đó khỏi những tích hợp có phương án phù hợp.

## 6. Tập trung danh tính nhưng phân tán biểu mẫu mật khẩu

Một lợi ích của Keycloak là ứng dụng có thể chuyển việc xác thực người dùng về một nơi được quản lý tập trung. Direct Access Grants làm giảm lợi ích này ở giao diện tiếp nhận credential.

Nếu nhiều ứng dụng đều yêu cầu người dùng nhập cùng mật khẩu tổ chức:

- Người dùng khó phân biệt màn hình hợp lệ với màn hình giả.
- Tổ chức phải bảo vệ nhiều nơi thu thập mật khẩu.
- Một ứng dụng kém an toàn có thể ảnh hưởng credential dùng ở ứng dụng khác.
- Việc thay đổi phương thức xác thực có thể kéo theo nhiều thay đổi client.

Một trang thu mật khẩu có thể dùng logo và tên miền nội bộ nhưng vẫn là một điểm có rủi ro độc lập. Không xem giao diện giống trang đăng nhập Keycloak là bằng chứng an toàn.

## 7. MFA: không nói quá đơn giản rằng hỗ trợ hoặc không hỗ trợ

Direct Grant flow có thể được cấu hình để kiểm tra những credential bổ sung được triển khai hỗ trợ. Một số cấu hình có thể nhận OTP theo cơ chế tương ứng.

Vì vậy, câu “Direct Access Grants tuyệt đối không thể có bất kỳ MFA nào” là quá rộng. Nhưng việc nhận thêm một mã OTP không có nghĩa luồng hỗ trợ đầy đủ mọi phương thức xác thực tương tác.

Các phương thức và trải nghiệm như passkey, WebAuthn, chuyển hướng tới IdP, đăng ký credential hoặc những bước tương tác tùy biến cần được đánh giá theo khả năng thực tế. Không giả định một request password có thể thay thế toàn bộ Browser flow.

### Browser flow và Direct Grant flow cần được kiểm tra riêng

Nếu Browser flow yêu cầu MFA nhưng Direct Grant flow được cấu hình yếu hơn, một client được bật Direct Access Grants có thể mở đường xác thực không đáp ứng cùng chính sách mong muốn.

Khi đánh giá, hãy xác định:

```text
Nhóm người dùng nào cần mức xác thực nào?
Mỗi đường đang bật thực hiện điều kiện đó ra sao?
Có đường nào chỉ yêu cầu mật khẩu trong khi chính sách cần mạnh hơn không?
```

Không tắt hoặc bỏ bước MFA chỉ để một tích hợp cũ nhận token được. Hãy chọn luồng đáp ứng được chính sách hoặc xử lý chuyển đổi tích hợp đó.

## 8. Required actions và tài khoản chưa hoàn tất

Người dùng có thể cần xác minh email, đổi mật khẩu tạm, cập nhật hồ sơ hoặc đăng ký phương thức xác thực.

Direct Access Grants không cung cấp trải nghiệm trình duyệt tương đương để dẫn người dùng qua mọi required action. Một tài khoản chưa hoàn tất có thể bị từ chối, thay vì nhận token và tiếp tục quy trình ngay trong lời gọi password.

### Cách xử lý đúng

- Cho người dùng hoàn tất bước bắt buộc qua luồng được hỗ trợ.
- Dùng Authorization Code hoặc một cơ chế phù hợp để Keycloak thực hiện trải nghiệm tương tác.
- Giữ nguyên ý nghĩa của trạng thái xác minh và các điều kiện tiếp nhận.

### Cách xử lý tạo rủi ro

- Đặt `emailVerified=true` hàng loạt để tránh lỗi.
- Bỏ required actions trên mọi người dùng của client cũ.
- Đổi mật khẩu tạm thành vĩnh viễn nhưng không kiểm tra quy trình bàn giao.
- Gỡ MFA hoặc validation chỉ vì token endpoint trả lỗi.

Một lỗi giao thức có thể là biểu hiện của chính sách đang hoạt động đúng. Không xem mọi lỗi là lý do để giảm bảo vệ tài khoản.

## 9. Broker và user federation không có cùng hành vi

Một người đăng nhập qua nhà cung cấp danh tính bên ngoài có thể không có password cục bộ tại Keycloak. Direct Access Grants không tự chuyển request chứa password thành một chuỗi chuyển hướng tương tác tới IdP đó.

Nếu tổ chức chuyển dần sang SSO đối tác, passkey hoặc những phương thức không dùng password cục bộ, tích hợp password grant có thể trở thành rào cản.

User federation với thư mục có khả năng kiểm tra password lại là một mô hình khác. Một nguồn được cấu hình phù hợp có thể tham gia kiểm tra credential theo khả năng provider.

Không suy rằng:

```text
Đăng nhập trình duyệt được -> password grant chắc chắn được
```

hoặc:

```text
Có user trong Keycloak -> luôn có password để ứng dụng nhận
```

Cần xác định nguồn quản lý credential và phương thức xác thực thực tế của từng nhóm người dùng.

## 10. Token và phiên không giống cookie SSO trình duyệt

Direct Access Grants có thể tạo token và ngữ cảnh phiên tương ứng theo cơ chế Keycloak. Không nên kết luận luồng này hoàn toàn không có phiên chỉ vì không mở trình duyệt.

Tuy nhiên, token nhận được không tự tạo cookie SSO Keycloak trong một trình duyệt khác hoặc tự tạo phiên ứng dụng web đã được bảo vệ đầy đủ.

Cần phân biệt:

```text
Phiên hoặc trạng thái liên quan đến token tại Keycloak
Phiên do ứng dụng tự quản lý
Cookie SSO trên trình duyệt
Access token mà API đang chấp nhận
```

Một ứng dụng chuyển token sang cookie hoặc local storage còn phải giải quyết CSRF, XSS, vòng đời phiên và nơi lưu token theo kiến trúc. Password grant không làm những vấn đề đó biến mất.

### Refresh token không xóa rủi ro ban đầu

Nếu được cấp refresh token, ứng dụng có thể làm mới theo chính sách mà không nhận lại password ở mỗi lần. Nhưng password đã đi qua ứng dụng trong lần đầu và có thể đã bị lộ hoặc lưu sai.

Refresh token cũng là credential nhạy cảm cần bảo vệ. Không coi việc có refresh là lý do tiếp tục thu thập và lưu password người dùng lâu dài.

## 11. Tự động hóa bằng tài khoản nhân viên là một dấu hiệu cần xem lại

Một script đồng bộ thường được viết nhanh bằng cách gửi username/password của một nhân viên tới token endpoint. Cách đó gắn công việc máy với vòng đời và quyền của người đó.

Các vấn đề có thể gồm:

- Script dừng khi mật khẩu đổi hoặc tài khoản ngừng sử dụng.
- Phải tạo ngoại lệ MFA cho tài khoản để script chạy.
- Quyền script tăng theo những role người đó nhận sau này.
- Khó phân biệt thao tác của người dùng với tác vụ tự động.
- Password nằm trong nơi mà nhiều người vận hành có thể đọc.

Nếu công việc thực sự hoạt động bằng danh tính dịch vụ, xem xét client credentials và service account có quyền tối thiểu. Credential dịch vụ vẫn cần được bảo vệ và luân chuyển, nhưng có chủ sở hữu cùng vòng đời độc lập với một nhân viên.

Nếu công việc cần hành động thay mặt người dùng, phải thiết kế cơ chế ủy quyền được hỗ trợ. Không thay mọi nhu cầu ủy quyền bằng một password dùng chung.

## 12. Chọn phương án thay thế theo ngữ cảnh

| Ngữ cảnh | Hướng xem xét |
|---|---|
| Web có backend | Authorization Code, xác thực client phù hợp và PKCE theo chính sách |
| SPA thuần trình duyệt | Authorization Code với PKCE, public client và quản lý token phù hợp |
| Native application | Authorization Code với PKCE và callback theo nền tảng |
| CLI có thể sử dụng trình duyệt | Code flow phù hợp cho native hoặc phương án thư viện hỗ trợ |
| Thiết bị/CLI hạn chế tương tác | Device Authorization Grant nếu phù hợp và triển khai hỗ trợ |
| Tác vụ nền bằng danh tính máy | Client credentials, service account và quyền hẹp |
| Hành động thay mặt người dùng | Cơ chế ủy quyền hoặc trao đổi token được thiết kế rõ ràng theo khả năng hệ thống |

Không có một luồng thay thế duy nhất cho mọi client. Điều quyết định là chủ thể, nơi giữ credential, trải nghiệm xác thực và phạm vi API cần gọi.

### Giữ tập trung trải nghiệm xác thực

Nếu muốn giao diện đồng nhất thương hiệu, hãy đánh giá khả năng tùy chỉnh trải nghiệm tại nơi xác thực thay vì phân phối biểu mẫu nhận mật khẩu tới nhiều ứng dụng.

Nếu muốn đăng nhập ít bước, tận dụng phiên SSO theo chính sách. Không đánh đổi ràng buộc giao thức và mức xác thực chỉ để tránh một lần điều hướng.

## 13. Nếu còn tích hợp cũ, kiểm soát theo phạm vi cụ thể

Một hệ thống có thể cần thời gian chuyển đổi. Trong giai đoạn đó, quyền dùng Direct Access Grants phải có chủ sở hữu và giới hạn rõ ràng.

Những việc cần xác định:

1. Client nào đang dùng và ứng dụng nào sở hữu.
2. Nhóm tài khoản nào được phép tham gia theo chính sách có thể thực thi.
3. Phương thức xác thực thực tế của Direct Grant flow.
4. Scope, role và audience tối thiểu của token.
5. Nơi credential đi qua và dữ liệu nào bị log.
6. Cách giới hạn tốc độ và phát hiện lạm dụng.
7. Thời hạn, kế hoạch chuyển đổi và điều kiện tắt.

Không coi việc client nằm trong mạng nội bộ là đủ. Mạng nội bộ vẫn có dependency, máy trạm, pipeline và thành phần có thể bị xâm phạm.

### Chỉ bật trên client cần thiết

Direct Access Grants là khả năng của client tương ứng. Không bật toàn bộ client trong realm chỉ vì một tích hợp cũ cần nó.

Nếu dùng template hoặc provisioning, kiểm tra template không mặc định mở capability này cho ứng dụng mới. Giá trị thực tế của client phải được đối chiếu, không suy từ tên hoặc lịch sử tạo.

## 14. Giảm nguy cơ thu thập và thử password

Khi vẫn có đường nhận credential trực tiếp, cần kiểm tra:

- HTTPS và xác minh certificate ở mọi chặng cần thiết.
- Không đưa credential vào URL.
- Tắt hoặc che dữ liệu credential trong log, tracing, APM và báo lỗi.
- Không lưu password trong cache, hàng đợi hoặc bộ nhớ lâu hơn cần thiết theo nền tảng.
- Giới hạn và phát hiện thử đăng nhập theo cơ chế phù hợp.
- Cấu hình proxy không làm sai nguồn hoặc làm mọi người bị gộp vào một nguồn một cách ngoài dự kiến.
- Thông báo lỗi không tiết lộ quá mức trạng thái tài khoản.

### Rate limit không thay thế chính sách luồng

Giới hạn tốc độ giảm một số lạm dụng, không làm việc phân phối password tới nhiều ứng dụng trở nên vô hại.

Cũng cần xem rủi ro khóa tài khoản do kẻ khác thử sai. Cơ chế chống brute force phải cân bằng bảo vệ với khả dụng và có quy trình xử lý, không bị tắt hàng loạt để script tránh lỗi.

Không ghi request chứa password để điều tra lỗi giới hạn; thu thập mã tương quan và kết quả đã được giảm dữ liệu.

## 15. Kiểm tra quyền và phạm vi token

Nhận password đúng chỉ giải quyết một phần xác thực. API vẫn cần token đúng ngữ cảnh.

```text
Issuer tin cậy
AND token hợp lệ và còn điều kiện sử dụng
AND audience đúng API
AND có role/scope/permission cần thiết
AND chủ thể được phép với tenant và tài nguyên
```

Direct Access Grants không tự cho phép quản trị và không nên được dùng để cấp quyền ngoài quy trình. Scope được yêu cầu cũng không tự gán role.

Nếu một tích hợp báo token thiếu role, kiểm tra nguồn quyền, Full Scope Allowed, role scope mappings và mapper. Không sửa bằng cách mở thêm grant hoặc cấp role quản trị rộng.

Nếu người dùng vừa bị thu hồi quyền, token cũ có thể còn claim trước đó tùy cách API xác minh và thời hạn. Điều này cần được xử lý theo kiến trúc thu hồi, không riêng gì password grant.

## 16. Lộ trình chuyển đổi một tích hợp cũ

### Bước 1: kiểm kê sử dụng thực tế

Xác định client, ứng dụng, loại chủ thể, luồng token, scope và API đích. Dùng dữ liệu vận hành không chứa password hoặc token đầy đủ.

Tìm cả script, công cụ hỗ trợ, batch và bộ kiểm thử có thể đang dùng password grant ngoài giao diện chính.

### Bước 2: chọn luồng theo từng nhu cầu

Tách đăng nhập người dùng khỏi tác vụ nền. Một ứng dụng có thể cần nhiều client để giữ ranh giới credential và quyền rõ ràng.

### Bước 3: chuẩn bị callback và chính sách

Với code flow, cấu hình redirect URI chính xác, PKCE, liên kết giao dịch và xác thực client phù hợp. Với device flow, triển khai xác nhận cùng polling. Với service account, cấp quyền máy riêng.

Không chỉ đổi `grant_type` trong một request rồi coi là hoàn tất chuyển đổi.

### Bước 4: xác minh danh tính và quyền không bị nối sai

Kiểm tra cách ứng dụng liên kết tài khoản qua issuer và subject theo cấu hình thực tế, gồm các khả năng subject hoặc mapper khác nhau giữa client.

Không tạo tài khoản mới và nối dữ liệu cũ chỉ vì email trùng nhau. Không chuyển quyền của người dùng sang service account mà không đánh giá lại phạm vi nghiệp vụ.

### Bước 5: kiểm tra nhóm người dùng đại diện

Thử người có MFA, required actions, đăng nhập broker, nguồn federation và nhiều tenant. Đảm bảo luồng mới đáp ứng chính sách thay vì chỉ chạy cho một tài khoản password đơn giản.

### Bước 6: tắt đường cũ và kiểm tra bị chặn

Sau khi ứng dụng không còn phụ thuộc, tắt Direct Access Grants trên đúng client hoặc ngừng client cũ theo kế hoạch. Gửi một yêu cầu password grant thử nghiệm để xác nhận không còn được phát token ngoài hợp đồng.

### Bước 7: xử lý dữ liệu và credential còn lại

Xóa password đã lưu không hợp lệ khỏi cấu hình, kho bí mật không còn cần, script và quy trình vận hành theo chính sách. Nếu có bằng chứng credential từng bị lộ, xử lý luân chuyển hoặc khôi phục tương ứng.

## 17. Tắt grant không đồng nghĩa mọi token cũ đã mất hiệu lực

Công tắc Direct Access Grants giới hạn một đường cấp token. Những token, refresh token hoặc phiên được tạo trước đó cần được đánh giá riêng.

Cần xác nhận:

- Access token cũ còn được API chấp nhận đến khi nào.
- Refresh có hành vi gì sau thay đổi theo cấu hình và trạng thái phiên.
- Có offline access được cấp hay không.
- Phiên ứng dụng có còn cho truy cập không.
- Credential client cũ cần được thu hồi hay luân chuyển thế nào.

Không mặc định tắt grant sẽ ngay lập tức kết thúc mọi dạng truy cập. Nếu có yêu cầu thu hồi nhanh, phối hợp phiên, token và nơi thực thi quyền theo kế hoạch.

Ngược lại, không cần xóa toàn bộ người dùng chỉ để ngừng một capability trên một client. Tác động nên đúng phạm vi tích hợp và credential liên quan.

## 18. Ma trận kiểm tra

| Trường hợp | Điều cần xác minh |
|---|---|
| Client không được bật Direct Access Grants | Không nhận token theo password grant |
| Confidential client sai credential | Không xác thực được danh tính client |
| Người dùng sai password | Bị từ chối và được ghi nhận an toàn |
| Người dùng bị vô hiệu hóa | Không được xác thực mới qua đường này |
| Người có MFA bắt buộc | Mọi đường đang cho phép phải đáp ứng chính sách tương ứng |
| Người có required actions | Không bỏ điều kiện chỉ để cấp token |
| Người chỉ đăng nhập broker | Không giả định có password cục bộ |
| Nguồn federation | Kiểm tra khả năng xác thực và chính sách provider thực tế |
| Token đúng nhưng thiếu role/audience | API vẫn từ chối theo hợp đồng |
| Cố thử password hàng loạt | Giới hạn và phát hiện hoạt động đúng, không log password |
| Luồng thay thế | Người dùng hợp lệ hoàn tất chính sách, kể cả MFA và bước tiếp nhận |
| Sau khi tắt grant | Không phát hành mới qua đường cũ; kiểm tra truy cập đã tồn tại riêng |

Dùng tài khoản và dữ liệu thử nghiệm. Không đưa password thật của người dùng sản xuất vào công cụ kiểm tra hoặc script chia sẻ.

Kiểm tra cả hệ thống quan sát để xác nhận request body, Authorization header và token không bị lưu ngoài ý muốn.

## 19. Quan sát và xử lý sự cố

Dữ liệu vận hành hữu ích gồm client, giai đoạn lỗi, mã tương quan, thời điểm, nguồn theo chính sách và kết quả xác thực. Không cần mật khẩu để biết một client đang dùng grant không được cho phép hoặc đang gặp nhiều lỗi.

Các dấu hiệu cần xem xét:

- Password grant xuất hiện trên client không có nhu cầu đã biết.
- Lỗi đăng nhập tăng đột biến từ một nguồn hoặc phân bố bất thường.
- Script tiếp tục dùng tài khoản nhân viên đã đổi trạng thái.
- Nhiều lỗi required actions sau một thay đổi chính sách.
- Token được cấp với scope hoặc audience ngoài hợp đồng.
- Log hoặc báo lỗi vô tình chứa credential.

Nếu phát hiện lộ password, chỉ tắt grant có thể chưa đủ vì password có thể còn dùng ở đường đăng nhập khác. Cần xử lý credential người dùng, phiên và phạm vi truy cập theo bằng chứng thực tế.

Nếu credential client bị lộ, đánh giá riêng các khả năng mà client đó đang bật. Không coi luân chuyển password người dùng là đã giải quyết credential client và ngược lại.

## 20. Sai lầm thường gặp

| Sai lầm | Cách điều chỉnh |
|---|---|
| Chỉ dùng HTTPS là ứng dụng không thể làm lộ password | Giảm nơi tiếp nhận credential và bảo vệ mọi thành phần còn liên quan |
| Có client secret thì người dùng được bảo vệ hoàn toàn | Phân biệt danh tính client và credential người dùng |
| Direct grants không thể có bất kỳ OTP nào | Đánh giá cấu hình thật, đồng thời không suy thành hỗ trợ mọi MFA |
| Browser flow có MFA nên mọi grant đều có cùng mức xác thực | Kiểm tra từng đường đang bật |
| Bỏ required actions để API đăng nhập chạy | Chọn luồng hoàn tất được chính sách |
| Tài khoản broker luôn có password Keycloak | Xác định nguồn quản lý credential thực tế |
| Script dùng tài khoản nhân viên là danh tính máy | Chọn service account hoặc ủy quyền phù hợp |
| Refresh token làm lần thu password đầu an toàn | Xử lý cả password đã đi qua và credential làm mới |
| Mở password grant cho mọi client để thử nghiệm | Chỉ bật trong phạm vi có chủ sở hữu và kế hoạch chuyển đổi |
| Tắt grant là thu hồi hết token | Kiểm tra token, phiên và credential đã tồn tại riêng |

## 21. Câu hỏi tự đánh giá

1. Khi ứng dụng nhận password, ranh giới tin cậy thay đổi thế nào so với code flow?
2. Những thành phần nào có thể vô tình lưu credential dù kết nối dùng HTTPS?
3. Client authentication giải quyết vấn đề gì khác với xác thực người dùng?
4. Vì sao không nên khẳng định Direct Access Grants tuyệt đối không có OTP, nhưng cũng không nên xem nó tương đương Browser flow?
5. Tài khoản có required actions cần được xử lý thế nào thay vì bỏ điều kiện?
6. Broker và federation có khác biệt gì khi ứng dụng cố dùng username/password trực tiếp?
7. Khi nào công việc nền nên có service account riêng?
8. Chuyển từ password grant sang code flow cần thay những phần nào ngoài tham số request?
9. Sau khi tắt Direct Access Grants, những dạng truy cập nào vẫn cần kiểm tra?
10. Nếu password đã bị ghi vào log, vì sao chỉ tắt capability chưa đủ xử lý sự cố?

Direct Access Grants làm ứng dụng trở thành nơi tiếp nhận mật khẩu và kéo thêm trách nhiệm bảo vệ credential vào từng tích hợp. Với nhu cầu mới, chọn luồng để người dùng xác thực ở nơi được quản lý tập trung hoặc chọn danh tính máy đúng mục đích. Với phụ thuộc cũ, giới hạn client và quyền, giữ nguyên chính sách xác thực và chuyển đổi có kiểm tra đến một mô hình không cần ứng dụng nhận password người dùng.