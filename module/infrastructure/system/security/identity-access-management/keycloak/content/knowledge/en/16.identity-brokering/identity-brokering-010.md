# Đăng xuất liên kết cùng giới hạn của từng giao thức

Người dùng bấm Đăng xuất trong một ứng dụng, quay lại trang đăng nhập rồi được đưa thẳng vào tài khoản mà không nhập mật khẩu. Điều này chưa đủ để kết luận thao tác đăng xuất hỏng. Phiên của ứng dụng có thể đã kết thúc, nhưng phiên Keycloak hoặc phiên ở nhà cung cấp danh tính bên ngoài vẫn còn và tạo một lần đăng nhập mới.

Trong identity brokering, đăng xuất là quá trình phối hợp nhiều miền quản lý phiên. Keycloak vừa là nhà cung cấp danh tính cho ứng dụng, vừa là bên sử dụng danh tính từ upstream IdP. Mỗi chặng có giao thức, khả năng và trạng thái riêng.

Bài này trình bày cách xác định phạm vi đăng xuất, phân biệt cơ chế OIDC/SAML, cấu hình hai phía của broker và kiểm thử kết quả thực tế. Kiến thức áp dụng chung cho ứng dụng web, di động, API và hệ thống nhiều tenant, độc lập với ngôn ngữ lập trình hoặc framework.

## 1. Có bao nhiêu thứ cần kết thúc?

Một lần đăng nhập qua broker có thể tạo ra các trạng thái sau:

| Trạng thái | Ai quản lý? | Kết thúc bằng cách nào? |
|---|---|---|
| Phiên ứng dụng | Ứng dụng hoặc backend của nó | Vô hiệu hóa session và xóa dữ liệu phía client phù hợp |
| Phiên SSO Keycloak | Keycloak | Logout hoặc thao tác quản trị phiên được hỗ trợ |
| Phiên upstream IdP | Nhà cung cấp danh tính ngoài | Cơ chế logout mà IdP đó hỗ trợ |
| Access token đã phát hành | Token nằm ở client; API kiểm tra | Hết hạn hoặc cơ chế kiểm tra/thu hồi có hiệu lực tại API |
| Refresh token thông thường | Client và phiên tương ứng tại Keycloak | Xử lý theo trạng thái phiên và chính sách token |
| Offline session/token nếu có | Client và Keycloak theo chính sách offline | Cơ chế quản trị/thu hồi offline được xác định riêng |
| Token upstream được lưu nếu có | Keycloak hoặc thành phần được phép lưu | Thu hồi/xóa theo chính sách và khả năng phía upstream |

Một cookie chỉ là phương tiện tham chiếu hoặc mang dữ liệu phiên. Xóa cookie ứng dụng không tự xóa phiên của IdP trên một tên miền khác. Ngược lại, vô hiệu hóa phiên phía máy chủ có thể làm cookie còn trong trình duyệt trở nên vô dụng dù cookie chưa bị xóa vật lý.

**Đăng xuất liên kết**, hay federated logout, là nỗ lực truyền việc kết thúc phiên qua các bên tham gia đã được cấu hình. Nó không tự bảo đảm mọi thiết bị, mọi token và mọi hệ thống ngoài đều mất quyền ngay tức thì.

## 2. Viết yêu cầu phạm vi trước khi cấu hình

Cần quyết định nút Đăng xuất của sản phẩm có nghĩa gì:

- Chỉ thoát ứng dụng hiện tại.
- Thoát phiên SSO Keycloak đang dùng và các client liên quan được hỗ trợ.
- Cố gắng thoát cả upstream IdP để hạn chế đăng nhập lại tự động.
- Thu hồi nhiều phiên hoặc toàn bộ phiên người dùng theo một thao tác quản trị riêng.
- Thu hồi thêm quyền offline hoặc các ủy quyền dài hạn khi chính sách yêu cầu.

Những yêu cầu này không tương đương. Một nhân viên thoát cổng học tập có thể không muốn thoát toàn bộ hệ thống danh tính doanh nghiệp đang dùng cho email và công việc khác. Ngược lại, trên máy dùng chung, chỉ xóa phiên ứng dụng có thể không đáp ứng kỳ vọng riêng tư.

Hợp đồng sản phẩm nên mô tả kết quả có thể kiểm chứng. Chẳng hạn: “Kết thúc phiên ứng dụng và phiên Keycloak hiện tại; yêu cầu đăng xuất IdP doanh nghiệp nếu nhà cung cấp hỗ trợ.” Tránh thông báo “Đã thoát khỏi tất cả hệ thống” nếu chưa có bằng chứng và khả năng bảo đảm phạm vi đó.

## 3. Keycloak có hai hướng phối hợp logout

```mermaid
flowchart LR
    A[Ứng dụng A] <-->|Quan hệ phía client| K[Keycloak broker]
    B[Ứng dụng B] <-->|Quan hệ phía client| K
    K <-->|Quan hệ phía provider| I[Upstream IdP]
```

Trong OIDC, Keycloak là OP đối với ứng dụng, nhưng là RP đối với upstream. Trong SAML, Keycloak là IdP đối với client SAML, nhưng là SP khi kết nối lên IdP SAML ngoài.

Một sự kiện đăng xuất có thể xuất phát từ ứng dụng, Keycloak, upstream hoặc quản trị viên. Đường truyền và phạm vi phụ thuộc nơi khởi tạo, thông tin phiên còn có và cơ chế đã đăng ký ở từng chặng.

| Nguồn khởi tạo | Điều cần kiểm chứng |
|---|---|
| Người dùng bấm logout ở ứng dụng A | Phiên A, phiên Keycloak, ứng dụng B và upstream thay đổi thế nào? |
| Người dùng logout tại Keycloak | Các client gắn với phiên có nhận và xử lý thông báo không? |
| Người dùng logout tại upstream | Upstream có gửi thông báo để Keycloak biết không? |
| Quản trị viên kết thúc phiên Keycloak | Có thể truyền logout tới các client khi không có trình duyệt của nạn nhân không? |
| Ứng dụng chỉ xóa phiên cục bộ | Khi đăng nhập lại, SSO ở lớp khác có tạo phiên mới ngay không? |

Không giả định hỗ trợ một chiều sẽ tự tạo hỗ trợ chiều ngược lại. Keycloak gọi được logout lên upstream không chứng minh upstream biết gọi về Keycloak khi người dùng logout từ cổng của nó.

## 4. OIDC RP-Initiated Logout: bên sử dụng yêu cầu OP đăng xuất

Ứng dụng OIDC có thể đưa trình duyệt tới logout endpoint của Keycloak. Endpoint nên được lấy từ metadata `end_session_endpoint` hoặc cấu hình được xác minh, thay vì suy từ một URL không tin cậy.

Các tham số thường gặp:

| Tham số | Mục đích |
|---|---|
| `id_token_hint` | Gợi ý về phiên/người dùng bằng ID token do OP tương ứng đã phát hành cho RP |
| `client_id` | Xác định client trong những trường hợp được hỗ trợ |
| `post_logout_redirect_uri` | Đích quay về đã được đăng ký và chấp nhận |
| `state` | Tương quan request logout với lượt quay về |

Các ý nghĩa và yêu cầu kiểm tra được quy định trong [OpenID Connect RP-Initiated Logout 1.0](https://openid.net/specs/openid-connect-rpinitiated-1_0.html).

Ví dụ minh họa, giá trị bí mật đã được thay bằng placeholder:

```text
https://sso.example.org/realms/workforce/protocol/openid-connect/logout
  ?id_token_hint=<ID_TOKEN_DO_KEYCLOAK_PHAT_HANH>
  &post_logout_redirect_uri=https%3A%2F%2Flearn.example.org%2Fsigned-out
  &state=<GIA_TRI_TUONG_QUAN>
```

Các dòng chỉ để dễ đọc; URL thực tế phải được mã hóa đúng. Không chép token thật vào tài liệu hoặc log.

### Những điểm dễ nhầm

- `id_token_hint` của ứng dụng gửi tới Keycloak phải thuộc quan hệ Keycloak–ứng dụng. Token do upstream phát hành cho client broker là một ngữ cảnh khác.
- `post_logout_redirect_uri` không được chấp nhận tùy ý. Cấu hình chính xác các đích được phép, không dùng một `return_to` bất kỳ để chuyển hướng sau logout.
- Login redirect URI và post-logout redirect URI phục vụ hai mục đích khác nhau; không giả định đăng ký một cái tự đăng ký cái còn lại.
- Tùy hint, phiên và cấu hình, Keycloak có thể hiển thị xác nhận. Không tự bỏ bước xác nhận bằng cách gọi một endpoint khác không đúng hợp đồng.

Ứng dụng cần phối hợp vô hiệu hóa phiên cục bộ với việc khởi tạo logout phía OP. Nếu xóa mọi dữ liệu trước khi chuẩn bị request, ứng dụng có thể làm mất thông tin cần cho logout; nếu chỉ chờ thông báo từ xa mà không dọn phiên cục bộ, lỗi truyền thông có thể để phiên ứng dụng còn sống. Thiết kế thứ tự và xử lý lỗi phải phù hợp với kiến trúc thực tế.

## 5. OIDC Front-Channel Logout: thông báo qua trình duyệt

OP có thể thông báo các RP đăng xuất thông qua trình duyệt, thường bằng cách tải URL logout của client trong iframe. Client cần biết ánh xạ thông tin như issuer và session ID với phiên cục bộ nào.

Ưu điểm là không cần một kênh gọi backend tương tự back-channel. Nhưng kết quả phụ thuộc trình duyệt có thực hiện đầy đủ những request cần thiết hay không.

Các giới hạn quan trọng:

- Người dùng đóng tab hoặc rời trang trước khi quá trình hoàn tất.
- CSP hoặc chính sách nhúng nội dung chặn iframe.
- Cơ chế riêng tư chặn cookie hay storage trong ngữ cảnh bên thứ ba.
- Client không nhận diện được phiên hoặc chỉ xóa giao diện mà chưa vô hiệu hóa phiên server.

Đặc tả nêu rõ hạn chế truy cập trạng thái RP khi trình duyệt chặn nội dung bên thứ ba tại [OpenID Connect Front-Channel Logout 1.0](https://openid.net/specs/openid-connect-frontchannel-1_0.html#UserAgents).

Không giải quyết bằng cách mở rộng tùy tiện CSP hoặc tắt toàn bộ bảo vệ cookie. Cần chọn cơ chế phù hợp, cấu hình chính xác và kiểm thử trên các trình duyệt mà sản phẩm hỗ trợ.

Một thao tác logout do quản trị viên thực hiện từ máy khác cũng không có sẵn trình duyệt của người dùng để tải các iframe đó. Đây là lý do cần xem xét kênh server-to-server khi ứng dụng hỗ trợ.

## 6. OIDC Back-Channel Logout: thông báo có kiểm chứng tới server

Trong cơ chế chuẩn này, OP gửi HTTP POST tới back-channel logout URI đã đăng ký của RP, chứa `logout_token`. RP kiểm tra token rồi vô hiệu hóa phiên cục bộ tương ứng, không cần dựa vào cookie trình duyệt đang được gửi trong request đó.

Ví dụ hình thức request đã lược bỏ token:

```http
POST /oidc/backchannel-logout HTTP/1.1
Host: learn.example.org
Content-Type: application/x-www-form-urlencoded

logout_token=<SIGNED_LOGOUT_TOKEN>
```

Đây là endpoint minh họa của ứng dụng, không phải URL mặc định mà mọi ứng dụng hoặc Keycloak đều dùng.

### Kiểm tra đúng loại token và đúng phiên

Việc kiểm tra bao gồm chữ ký và thuật toán được phép, issuer, audience, thời điểm cùng nội dung sự kiện logout; token phải xác định subject, session hoặc cả hai theo hợp đồng. Không chấp nhận token không ký, không coi access token hoặc ID token bất kỳ là logout token.

Sau khi token hợp lệ, RP ánh xạ theo ngữ cảnh issuer và các định danh phiên/người dùng có trong thông báo. Phiên đã bị kết thúc từ trước cần được xử lý nhất quán, tránh biến request lặp lại thành lỗi làm hỏng quy trình.

Chi tiết hợp đồng được mô tả trong [OpenID Connect Back-Channel Logout 1.0](https://openid.net/specs/openid-connect-backchannel-1_0-final.html#Validation).

Một `sid` chỉ có ý nghĩa trong ngữ cảnh nhà phát hành. Không dùng chuỗi `sid` từ upstream làm khóa trực tiếp cho mọi phiên downstream. Không dùng email để chọn phiên cần xóa nếu hợp đồng giao thức đã cung cấp định danh đáng tin cậy hơn.

### Server phải vô hiệu hóa trạng thái có hiệu lực

Trả HTTP thành công chưa chứng minh logout đúng. Handler cần tác động vào session store mà các instance ứng dụng đang dùng. Nếu chỉ xóa bộ nhớ của instance nhận request, các instance khác có thể vẫn phục vụ phiên.

Back-channel không xóa trực tiếp mọi cookie hoặc token trong từng tab trình duyệt. Nó làm phiên mà backend kiểm soát không còn hợp lệ. Với frontend giữ token tự chứa, cần đánh giá riêng cách API từ chối truy cập và thời hạn token.

Kênh này tránh một số phụ thuộc trình duyệt, nhưng vẫn có thể lỗi do DNS, TLS, firewall, timeout, handler hoặc ánh xạ phiên. Cần cơ chế giám sát và chính sách xử lý request lặp lại phù hợp, không coi đây là giao dịch phân tán bảo đảm thành công tuyệt đối.

## 7. Cấu hình client và provider trong Keycloak là hai việc khác nhau

### Phía ứng dụng downstream

Trong cấu hình client OIDC, cần đối chiếu các lựa chọn front-channel, front-channel URL hoặc back-channel URL và những tùy chọn thông tin phiên tương ứng. Ứng dụng phải thực sự triển khai cơ chế nhận được cấu hình, không chỉ điền một URL trả trang chủ.

Tài liệu Keycloak mô tả những lựa chọn này tại [Server Administration Guide: OIDC logout](https://www.keycloak.org/docs/latest/server_admin/index.html#_oidc-logout).

Một ứng dụng không hỗ trợ nhận logout có thể vẫn dựa vào phiên ngắn hoặc kết quả refresh, nhưng mức bảo đảm khác với thông báo logout được xử lý tức thời. Yêu cầu sản phẩm phải phản ánh khác biệt đó.

### Phía upstream IdP

Trong Identity Providers, các trường như Logout URL và Backchannel Logout mô tả cách Keycloak làm việc với provider ngoài. Xem [OpenID Connect identity providers](https://github.com/keycloak/keycloak/blob/main/docs/documentation/server_admin/topics/identity-broker/oidc.adoc).

Điểm cần đặc biệt chú ý: lựa chọn có tên **Backchannel Logout** ở provider không đồng nghĩa với **Backchannel logout URL** ở client, cũng không tự chứng minh cả hai chiều đã triển khai OIDC Back-Channel Logout theo cùng một hợp đồng.

| Vị trí cấu hình | Hướng cần hiểu |
|---|---|
| Logout settings của client | Keycloak thông báo ứng dụng downstream hoặc xử lý yêu cầu từ client |
| Logout settings của IdP | Keycloak yêu cầu hoặc phối hợp đăng xuất với upstream |
| Đăng ký client broker ở upstream | Upstream biết callback/endpoint nào để thông báo về Keycloak nếu hỗ trợ |

Một lời gọi logout từ backend lên upstream có thể không có cookie của trình duyệt. Nếu IdP yêu cầu browser context hoặc có hợp đồng khác, bật một công tắc sẽ không tự làm phiên upstream kết thúc. Phải kiểm chứng provider thực sự hỗ trợ request được gửi.

Đối với chiều upstream thông báo logout về Keycloak, cần cấu hình đúng endpoint nhận, client broker, issuer, khóa và thông tin phiên theo tài liệu phiên bản. Không nhầm callback đăng nhập với endpoint nhận thông báo logout.

### Không giả định thứ tự truyền thông báo

Tùy phiên bản, cấu hình và cơ chế provider, Keycloak có thể cần nhiều chặng trước khi hoàn tất. Không suy từ sơ đồ khái niệm rằng mọi client downstream chắc chắn đã nhận thông báo trước một lần chuyển hướng lên upstream.

Cần thử đóng tab giữa quá trình, upstream không trả về và client downstream không truy cập được. Những thử nghiệm đó xác định nơi nào còn trạng thái, thay vì chỉ quan sát URL cuối cùng.

## 8. SAML Single Logout và các giới hạn thực tế

SAML có Single Logout Protocol, sử dụng `LogoutRequest` và `LogoutResponse`. Thông điệp cần xác định bên gửi, người dùng và phiên liên quan, đồng thời được xác thực và bảo vệ tính toàn vẹn theo cấu hình/binding.

`NameID` và `SessionIndex` có vai trò quan trọng để nối yêu cầu logout với phiên đã xác thực. Endpoint và binding được công bố qua metadata như `SingleLogoutService`. Xem [OASIS SAML Profiles: Single Logout Profile](https://docs.oasis-open.org/security/saml/v2.0/saml-profiles-2.0-os.pdf).

Ví dụ mô tả nội dung, không phải một thông điệp đầy đủ đã ký để gửi thật:

```text
LogoutRequest:
  Issuer: entity ID của bên khởi tạo
  Principal: NameID phù hợp với lần xác thực trước đó
  SessionIndex: chỉ mục phiên mà hai bên đã thiết lập
  Destination: endpoint Single Logout phù hợp
  ID và thời điểm: dùng cho kiểm tra/tương quan theo giao thức
  Bảo vệ thông điệp: chữ ký hoặc cơ chế binding được chấp nhận
```

### Binding và chữ ký phải phù hợp

SAML SLO có thể dùng các binding khác nhau, nhưng hai bên phải hỗ trợ cùng lựa chọn cho từng chặng. Việc đăng nhập SAML bằng một binding thành công không chứng minh mọi binding logout đều đã được cấu hình.

Chữ ký đối với HTTP Redirect và HTTP POST có cách xử lý khác nhau. Không vô hiệu hóa kiểm tra chữ ký khi một bên gửi sai định dạng hoặc sử dụng chứng chỉ không còn khớp. Cần đối chiếu metadata, entity ID, endpoint và kế hoạch thay khóa.

Các trường provider SAML của Keycloak được mô tả tại [SAML identity providers](https://github.com/keycloak/keycloak/blob/main/docs/documentation/server_admin/topics/identity-broker/saml.adoc).

### Giới hạn của Single Logout

SAML có tên Single Logout nhưng vẫn phụ thuộc khả năng từng participant. Một ứng dụng không có SLO, endpoint không tới được, mất thông tin phiên hoặc phản hồi lỗi có thể làm quá trình chỉ hoàn tất một phần.

Trong đường qua trình duyệt, đóng tab hoặc không đi hết chuỗi request/response cũng có thể ảnh hưởng. Trong đường back-channel được hỗ trợ, vẫn có lỗi mạng và xử lý server.

Không kết luận rằng “dùng SAML thì logout toàn cục tốt hơn mặc định”. Cần kiểm chứng chính các binding, thông tin phiên và sản phẩm đang kết nối.

## 9. Chuỗi trộn OIDC và SAML không có một session ID chung

Ví dụ:

```text
Ứng dụng OIDC A ─┐
                ├─ Keycloak ─ IdP SAML doanh nghiệp
Ứng dụng SAML B ─┘
```

Keycloak cần duy trì tương quan giữa phiên nội bộ và các quan hệ ngoài. `sid` phía OIDC, `SessionIndex` phía SAML và session cookie ứng dụng là các định danh khác nhau, có phạm vi khác nhau.

Brokering có thể kết nối các chặng giao thức, nhưng khả năng tổng thể bị giới hạn bởi từng mắt xích. Nếu A nhận back-channel logout còn B không có handler SLO phù hợp, không thể suy B đã kết thúc chỉ vì A đã thoát.

Khi upstream SAML khởi tạo logout, cần kiểm chứng Keycloak nhận ra đúng phiên và truyền tác động tới client OIDC theo cấu hình. Khi client OIDC khởi tạo, cần kiểm chứng chặng SAML lên upstream. Hai bài thử không thay thế nhau.

## 10. Logout không đồng nghĩa access token tự mất hiệu lực ở mọi API

Một API chỉ kiểm tra chữ ký, issuer, audience và thời hạn của JWT có thể tiếp tục chấp nhận access token còn hạn sau khi phiên SSO đã bị kết thúc. Xóa phiên không làm chữ ký của token cũ biến mất.

Ví dụ chính sách minh họa:

```text
10:00:00  Access token được phát hành, hết hạn sau 5 phút.
10:01:00  Người dùng logout, phiên Keycloak bị kết thúc.
10:02:00  API chỉ xác minh JWT cục bộ vẫn có thể chấp nhận token cũ.
10:05:00  Token đạt thời hạn, API phải từ chối theo kiểm tra thời gian.
```

Nếu hệ thống yêu cầu thu hồi nhanh hơn, cần thiết kế cơ chế có hiệu lực ở nơi quyết định truy cập: kiểm tra trạng thái được hỗ trợ, xử lý sự kiện vô hiệu hóa phiên, denylist hoặc chính sách token phù hợp. Mỗi lựa chọn có chi phí, khả năng cache và độ trễ; phải kiểm chứng hành vi thực tế thay vì mặc định một nhãn “revocation” giải quyết tất cả.

Refresh token thông thường gắn với phiên đã kết thúc cần được xử lý theo chính sách Keycloak, nhưng không nhầm với offline access. Offline token có thể tiếp tục dùng sau logout thông thường và chịu chính sách offline riêng; không có nghĩa nó tồn tại vĩnh viễn. Xem [Server Administration Guide: Offline access](https://www.keycloak.org/docs/latest/server_admin/index.html#offline-access).

Nếu yêu cầu là xử lý lộ tài khoản hoặc người rời tổ chức, phạm vi có thể rộng hơn nút logout thông thường: nhiều phiên, offline grants, token upstream, quyền ứng dụng và credential cần được xem xét theo quy trình riêng.

## 11. Thiết kế hành vi khi chỉ hoàn tất một phần

Logout liên kết không nên được xem như một giao dịch có thể rollback hoàn hảo. Nếu ứng dụng A đã vô hiệu hóa phiên nhưng upstream timeout, không nên khôi phục phiên A để giả lập “mọi bên cùng thất bại”.

Có thể thiết kế như sau:

1. Kết thúc trạng thái mà ứng dụng kiểm soát theo chính sách đã chọn.
2. Khởi tạo cơ chế logout giao thức với ngữ cảnh cần thiết và đích được phép.
3. Ghi nhận kết quả từng chặng có thể quan sát.
4. Thông báo đúng phạm vi đã biết; hướng dẫn thêm nếu upstream chưa được xác nhận.
5. Dùng các chính sách phiên/token bổ sung để giới hạn hậu quả của participant không nhận thông báo.

Đây là hướng thiết kế ứng dụng, không phải mô tả thứ tự nội bộ cố định của Keycloak.

### Tránh vòng lặp và tự đăng nhập lại ngoài ý muốn

Trang `signed-out` không nên lập tức khởi động đăng nhập bắt buộc rồi đưa người dùng trở lại bằng SSO. Người dùng cần một trạng thái rõ ràng đã thoát ứng dụng và một hành động đăng nhập lại có chủ đích.

Một frontend nhận logout cũng không nên tự gọi lại global logout vô hạn mỗi khi nhận một thông báo mới. Xử lý kết thúc phiên cần có tính lặp lại an toàn và phân biệt sự kiện khởi tạo với sự kiện được truyền tới.

### Trang cũ trong lịch sử không chứng minh phiên còn sống

Nút Back có thể hiển thị bản trang đã tải trước đó. Cần phân biệt dữ liệu trình duyệt đang giữ với một request mới được server cho phép. Kiểm tra bằng một lời gọi tài nguyên được bảo vệ thực sự, đồng thời áp dụng chính sách cache phù hợp với dữ liệu nhạy cảm.

Logout không thể xóa mọi dữ liệu đã được người dùng tải xuống, chụp ảnh hoặc lưu trước đó. Phạm vi sản phẩm cần tập trung vào ngăn truy cập mới và xử lý trạng thái mà hệ thống kiểm soát.

## 12. Ma trận kiểm thử liên kết

Chuẩn bị ít nhất hai client, một upstream và những loại phiên/token có liên quan. Với mỗi bài thử, ghi trạng thái trước/sau ở từng lớp.

| Kịch bản | Bằng chứng cần thu thập |
|---|---|
| Logout từ ứng dụng A | Phiên A, Keycloak, B và upstream; request/response của các chặng |
| Logout từ Keycloak | Client nào nhận thông báo, handler nào thực sự vô hiệu hóa phiên |
| Logout từ upstream | Keycloak nhận thông báo hợp lệ và tác động downstream đúng phạm vi |
| Logout bởi quản trị viên | Đường không cần trình duyệt người dùng hoạt động như thiết kế |
| Đóng tab giữa chuỗi logout | Bên nào đã kết thúc, bên nào còn trạng thái |
| Chặn cookie bên thứ ba/iframe | Front-channel thất bại được phát hiện và có hành vi phù hợp |
| Client back-channel timeout | Keycloak và ứng dụng xử lý lỗi, request lặp lại thế nào |
| Logout token sai chữ ký/issuer/audience | Không vô hiệu hóa phiên từ dữ liệu không được chấp nhận |
| Gửi lại cùng thông báo hợp lệ | Không gây lỗi trạng thái hoặc vòng lặp |
| Cùng người dùng có nhiều phiên/thiết bị | Phân biệt phạm vi một phiên với mọi phiên theo thông báo/chính sách |
| OIDC `sid` hoặc SAML SessionIndex không khớp | Không xóa nhầm phiên không liên quan |
| SAML key rotation | Chữ ký logout vẫn được kiểm tra đúng qua giai đoạn chuyển khóa |
| Access token cũ gọi API sau logout | Xác định chính xác cửa sổ còn chấp nhận và cơ chế kiểm tra |
| Offline token sau logout thường | Hành vi đúng với chính sách offline, không suy theo refresh token thường |
| Đăng nhập lại sau logout | Phân biệt tạo phiên mới bằng SSO upstream với phiên cũ chưa bị xóa |
| Nhiều node ứng dụng/Keycloak | Kết quả nhất quán qua kho trạng thái và topology thực tế |
| Người dùng nhiều tenant | Không truyền logout nhầm qua provider hoặc miền phiên khác |

Với logout token chứa subject mà không chỉ định một phiên, phạm vi có thể khác với thông báo chỉ một `sid`. Cần thử riêng và đối chiếu hợp đồng; không mặc định mọi thông báo đều chỉ thoát một tab.

## 13. Quan sát và xử lý sự cố

Một bản ghi điều tra có thể gồm:

```text
correlation_id: federated-logout-example-001
realm: workforce
initiator: client-learning-web
upstream_alias: corporate-saml
local_application_session: invalidated
keycloak_session_observation: ended
downstream_notification: timeout-for-client-b
upstream_result: not-confirmed
```

Đây là schema đề xuất để giải thích cách quan sát, không phải tên trường hoặc event mặc định của Keycloak. Các trạng thái phải dựa trên bằng chứng; không ghi `ended` chỉ vì đã gửi request.

Không lưu ID token hint, logout token, assertion SAML hoặc toàn bộ URL chứa thông tin nhạy cảm vào log. Hạn chế và bảo vệ dữ liệu định danh phiên phục vụ tương quan.

Khi xử lý báo cáo “logout không có tác dụng”, lần lượt xác định:

- Người dùng muốn thoát ứng dụng, Keycloak, upstream hay mọi thiết bị?
- Một request mới tới tài nguyên được bảo vệ có thành công không?
- Phiên cũ còn sống hay SSO vừa tạo phiên mới?
- Thông báo logout đã được gửi, đã nhận và đã xử lý ở những chặng nào?
- API đang kiểm tra token cục bộ hay có cơ chế kiểm tra trạng thái bổ sung?
- Luồng sử dụng front-channel, back-channel, SAML binding nào và phiên bản nào?

Kết quả thiết kế đạt yêu cầu khi phạm vi đăng xuất được nói rõ, các chặng OIDC/SAML được cấu hình và kiểm thử theo từng hướng, đồng thời khoảng thời gian token/phiên còn có thể sử dụng được đo và phù hợp chính sách. Một trang báo thành công đơn lẻ không đủ chứng minh tất cả những điều đó.