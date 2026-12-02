# Back-channel logout và xác minh thông báo

Keycloak kết thúc một phiên SSO chưa có nghĩa mọi ứng dụng đã hủy phiên riêng của mình. Một ứng dụng có thể tiếp tục nhận cookie cũ và phục vụ người dùng từ kho phiên nội bộ, ngay cả khi Keycloak không còn cho phép tiếp tục phiên đăng nhập trung tâm.

**Back-channel logout** giải quyết việc truyền tín hiệu kết thúc phiên từ Keycloak đến ứng dụng qua kết nối trực tiếp giữa các máy chủ. Điểm quyết định của tích hợp này không nằm ở việc tạo thêm một URL. Ứng dụng phải chứng minh thông báo là hợp lệ, xác định đúng phiên cần hủy và làm cho mọi instance ngừng chấp nhận phiên đó.

Bài học tập trung vào OIDC Back-Channel Logout trong hệ sinh thái Keycloak, áp dụng cho backend, cổng ứng dụng và các kiến trúc web ở nhiều ngôn ngữ. Với SAML, thông báo và quy tắc xác minh thuộc giao thức SAML; không áp dụng nguyên dạng bộ kiểm tra JWT trong bài này.

## 1. Ai gửi thông báo, ai hủy phiên?

Trong luồng OIDC này:

- Keycloak là OpenID Provider, thường viết tắt là OP.
- Ứng dụng là Relying Party, thường viết tắt là RP.
- Keycloak gửi thông báo đến endpoint back-channel đã đăng ký cho client.
- Ứng dụng xác minh thông báo rồi kết thúc các phiên cục bộ tương ứng.

Thông báo có thể xuất phát từ việc người dùng đăng xuất SSO hoặc thao tác kết thúc phiên qua công cụ quản trị. Keycloak mô tả back-channel là trao đổi trực tiếp với client, không cần trình duyệt của người dùng để chuyển thông báo. [Hướng dẫn quản trị Keycloak](https://www.keycloak.org/docs/latest/server_admin/).

```mermaid
sequenceDiagram
    actor Admin as Người dùng hoặc quản trị viên
    participant KC as Keycloak
    participant RP as Endpoint back-channel của ứng dụng
    participant Store as Kho phiên dùng chung
    participant Browser as Trình duyệt có cookie cũ
    Admin->>KC: Kết thúc phiên SSO
    KC->>RP: POST logout_token
    RP->>RP: Xác minh giao thức và nguồn phát hành
    RP->>Store: Vô hiệu hóa đúng phiên cục bộ
    Store-->>RP: Đã ghi nhận trạng thái
    RP-->>KC: HTTP 200
    Browser->>RP: Yêu cầu mới kèm cookie cũ
    RP->>Store: Kiểm tra phiên
    Store-->>RP: Phiên không còn hiệu lực
    RP-->>Browser: Xử lý như chưa đăng nhập
```

Ở lượt POST từ Keycloak, ứng dụng thường không nhận được cookie đăng nhập của trình duyệt người dùng. Do đó, endpoint không thể chỉ gọi thao tác “xóa phiên hiện tại” dựa trên cookie của request. Nó cần ánh xạ từ định danh trong thông báo sang phiên đang lưu tại ứng dụng.

## 2. Phân biệt ba URL dễ nhầm

| URL | Nơi tiếp nhận | Mục đích |
|---|---|---|
| Logout endpoint của Keycloak | Keycloak | Nhận yêu cầu kết thúc phiên tại nhà cung cấp danh tính |
| Backchannel logout URL của client | Ứng dụng | Nhận thông báo Keycloak yêu cầu ứng dụng hủy phiên |
| Post-logout redirect URI | Thường là một trang công khai của ứng dụng | Đích trình duyệt quay về sau luồng logout |

Ví dụ trong hệ thống học tập:

```text
Keycloak issuer:
https://sso.example.test/realms/academy

Client:
learning-portal

Endpoint nhận back-channel của ứng dụng:
https://learn.example.test/oidc/backchannel-logout

Trang công khai sau logout:
https://learn.example.test/signed-out
```

Không cấu hình trang HTML `/signed-out` làm endpoint back-channel nếu trang đó chỉ hiển thị giao diện. Không trỏ Backchannel logout URL của client về logout endpoint của chính Keycloak. Hai địa chỉ phục vụ hai chiều giao tiếp khác nhau.

Ứng dụng chỉ gồm mã chạy trong trình duyệt không tự có máy chủ tiếp nhận POST từ Keycloak. Nếu kiến trúc cần back-channel, phải có thành phần phía máy chủ đủ khả năng quản lý hoặc vô hiệu hóa trạng thái xác thực liên quan. Việc thêm một route trong router giao diện không tạo ra năng lực đó.

## 3. Hợp đồng giao thức tối thiểu

OP gửi HTTP POST với kiểu `application/x-www-form-urlencoded`; body có tham số `logout_token`. Logout Token là JWT có chữ ký. Bộ xác minh cần áp dụng các điều kiện sau:

| Thành phần | Điều kiện |
|---|---|
| Chữ ký, `alg` | Hợp lệ theo cấu hình tin cậy; từ chối `none` |
| `iss`, `aud` | Đúng issuer và client nhận |
| `iat`, `exp` | Hợp lệ theo chính sách thời gian |
| `jti` | Có định danh thông báo |
| `events` | Có khóa `http://schemas.openid.net/event/backchannel-logout` với giá trị object |
| `sub`, `sid` | Có ít nhất một |
| `nonce` | Không được xuất hiện |

Bản Back-Channel Logout 1.0 **incorporating errata set 1** yêu cầu `exp`. Không coi nó là trường tùy chọn khi triển khai theo bản này. `typ: logout+jwt` được khuyến nghị; yêu cầu bắt buộc trường này cần phù hợp profile triển khai. Thông báo sai bị từ chối với HTTP 400; hủy phiên thành công trả HTTP 200. Phiên đã logout cũng được coi là thành công. [Đặc tả Back-Channel Logout](https://openid.net/specs/openid-connect-backchannel-1_0.html).

Đây là hợp đồng OIDC, không phải lệnh HTTP dựa vào một `userId` tùy ý. Endpoint dạng `POST /logout?userId=alice` mà không có cơ chế xác thực thông báo tương đương sẽ cho phép người gửi yêu cầu làm gián đoạn phiên của người khác.

### Ví dụ thông báo minh họa

HTTP request dưới đây dùng dữ liệu giả, phần JWT đã được rút gọn nên không thể gửi trực tiếp để kiểm thử chữ ký:

```http
POST /oidc/backchannel-logout HTTP/1.1
Host: learn.example.test
Content-Type: application/x-www-form-urlencoded

logout_token=eyJhbGciOiJSUzI1NiIsImtpZCI6ImtleS0yIn0.eyJpc3MiOiIuLi4ifQ.signature
```

Một payload giả lập cho phòng lab có thể là:

```json
{
  "iss": "https://sso.example.test/realms/academy",
  "aud": "learning-portal",
  "iat": 2000000000,
  "exp": 2000000120,
  "jti": "logout-notice-8c2f",
  "sub": "user-4d7e",
  "sid": "sso-session-91ab",
  "events": {
    "http://schemas.openid.net/event/backchannel-logout": {}
  }
}
```

Các mốc thời gian là số minh họa; bài kiểm thử phải tạo mốc thời gian tương ứng với đồng hồ của môi trường thử nghiệm. JSON đọc được không phải là bằng chứng xác thực. Một người bất kỳ cũng có thể dựng payload giống hệt; chữ ký và các điều kiện còn lại mới quyết định có được xử lý hay không.

Không lấy `jti` làm định danh phiên. Nó định danh thông báo; `sid` định danh phiên tại nhà cung cấp danh tính. Nhầm hai trường này thường khiến endpoint xác minh thành công nhưng không tìm thấy phiên nào cần hủy.

## 4. Xây ranh giới tin cậy trước khi đọc claims

Một endpoint tiếp nhận dữ liệu từ mạng cần bắt đầu bằng cấu hình được ứng dụng tin cậy từ trước. Với ví dụ trên, cấu hình có thể xác định:

```text
issuer = https://sso.example.test/realms/academy
client_id = learning-portal
allowed_signing_algorithms = tập thuật toán đã thống nhất cho client
jwks_source = metadata discovery của issuer đã tin cậy
```

Không đọc `iss` trong một token chưa xác minh rồi tự động tin mọi issuer được nêu. Ở hệ thống nhiều realm, giá trị đó chỉ được dùng để chọn một cấu hình trong tập issuer đã cho phép, sau đó phải được xác minh theo cấu hình ấy.

### Chữ ký đúng vẫn chưa đủ

Một JWT có thể được ký hợp lệ nhưng dùng cho client khác hoặc cho mục đích khác. Ví dụ, Keycloak phát ID token cho client `exam-console`; việc chữ ký đến từ cùng realm không cho phép dùng token đó để hủy phiên của `learning-portal`.

Cần tách bộ xác minh Logout Token khỏi bộ xử lý access token dùng gọi API. Quy tắc chấp nhận của chúng khác nhau. Một access token hợp lệ không mặc nhiên là một yêu cầu logout hợp lệ.

Các nguyên tắc JWT liên quan gồm giới hạn thuật toán cho phép, ràng buộc khóa với issuer, kiểm tra audience và tránh lấy URL khóa tùy ý từ header chưa tin cậy. Đặc biệt, không tự truy cập `jku` hoặc `x5u` do người gửi cung cấp để tìm khóa xác minh. [RFC 8725 về JWT Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725.html).

### Xử lý khóa xoay vòng

Bộ xác minh cần hoạt động khi Keycloak thay khóa ký:

1. Dùng cache khóa gắn với issuer đã tin cậy.
2. Khi không tìm được khóa phù hợp, cho phép làm mới từ nguồn đã cấu hình với giới hạn hợp lý.
3. Xác minh lại bằng khóa và thuật toán phù hợp.
4. Nếu vẫn không xác minh được, từ chối; không chuyển sang chế độ bỏ qua chữ ký.

Không tải lại JWKS vô hạn cho mọi `kid` ngẫu nhiên. Kẻ gửi nhiều token sai có thể biến logic làm mới khóa thành luồng yêu cầu ra ngoài lớn. Cache, giới hạn tần suất làm mới và kiểm soát timeout là quyết định vận hành của ứng dụng.

Nếu đã thương lượng token có mã hóa, cần dùng thư viện hỗ trợ đúng profile mã hóa và xác minh nội dung bên trong. Giải mã thành công không thay thế cho việc xác minh thông điệp theo giao thức.

### Thời gian và đồng hồ

Giới hạn độ lệch đồng hồ phải đủ nhỏ để có ý nghĩa và đủ phù hợp môi trường thực tế. Không chấp nhận `iat` ở rất xa trong tương lai chỉ vì `exp` còn lớn hơn. Không kéo dài cửa sổ chấp nhận đến hàng giờ chỉ để tránh xử lý lỗi đồng bộ thời gian.

Với các instance ứng dụng khác nhau, dùng một chính sách thời gian thống nhất. Nếu instance A chấp nhận nhưng instance B từ chối cùng một thông báo do đồng hồ lệch lớn, kết quả logout sẽ phụ thuộc cách load balancer chọn đích.

## 5. Ánh xạ đúng phiên bằng `sid` và `sub`

Xác minh token trả lời câu hỏi “có tin thông báo này không”. Bước kế tiếp phải trả lời “thông báo nhắm trạng thái nào”.

Khi đăng nhập thành công, ứng dụng nên lưu quan hệ giữa phiên cục bộ và danh tính đã được xác minh. Ví dụ mô hình dữ liệu do ứng dụng thiết kế:

| local_session_id | issuer | client_id | subject | oidc_sid | status |
|---|---|---|---|---|---|
| app-101 | issuer-academy | learning-portal | user-4d7e | sso-session-91ab | ACTIVE |
| app-102 | issuer-academy | learning-portal | user-4d7e | sso-session-91ab | ACTIVE |
| app-201 | issuer-academy | learning-portal | user-4d7e | sso-session-22cc | ACTIVE |
| app-301 | issuer-other | learning-portal | user-4d7e | sso-session-91ab | ACTIVE |

Các giá trị issuer trong bảng được rút gọn để dễ đọc. Trong hệ thống thật, dùng định danh issuer đầy đủ đã xác minh.

### Khi thông báo có `sid`

Với issuer `issuer-academy`, client `learning-portal` và `sid=sso-session-91ab`, ứng dụng cần tìm các phiên cục bộ liên quan đến phiên danh tính đó. Trong ví dụ, `app-101` và `app-102` đều có thể phải bị hủy.

`app-201` là phiên danh tính khác. `app-301` thuộc issuer khác. Không mở rộng phạm vi chỉ vì subject hoặc chuỗi sid trông giống nhau.

Nếu có cả `sub` và `sid`, ứng dụng nên kiểm tra chúng nhất quán với dữ liệu liên kết. Không diễn giải một cặp mâu thuẫn thành “hủy mọi phiên có một trong hai giá trị” vì cách đó mở rộng tác động không cần thiết.

### Khi chỉ có `sub`

Thông báo không có sid có thể yêu cầu kết thúc các phiên của subject tại RP theo issuer liên quan. Ứng dụng phải biết hỗ trợ phạm vi này hay yêu cầu profile luôn cung cấp sid. Không tùy tiện chọn một phiên đầu tiên từ danh sách rồi coi việc xử lý hoàn tất.

Không dùng email hoặc username thay thế subject. Những thuộc tính ấy có thể đổi, có thể không duy nhất hoặc có quy tắc chuẩn hóa khác nhau giữa tenant. Định danh lưu khi đăng nhập cần đến từ kết quả OIDC đã được xác minh.

### Khi không còn phiên khớp

Một thông báo hợp lệ có thể đến sau khi người dùng đã logout cục bộ hoặc sau khi phiên hết hạn. Việc không còn phiên cần hủy không phải lý do tạo lại phiên, tìm người dùng gần giống hay tự mở rộng truy vấn.

Ứng dụng nên ghi nhận kết quả “đã không còn phiên phù hợp” và xử lý an toàn. Điều này cũng giúp phân biệt một lượt logout lặp hợp lệ với lỗi ánh xạ do hệ thống chưa từng lưu sid.

## 6. Thiết kế endpoint theo các giai đoạn riêng

Ví dụ giả mã sau mô tả cấu trúc ứng dụng, không thay thế thư viện OIDC/JWT đã được kiểm chứng:

```text
receiveBackchannelLogout(request):
    yêu cầu POST và giới hạn kích thước body
    đọc đúng một logout_token từ dữ liệu form
    nếu dữ liệu hình thức không hợp lệ:
        trả lỗi giao thức

    chọn cấu hình issuer/client trong tập đã tin cậy
    claims = bộ_xác_minh_logout_token.verify(token, cấu_hình)
    nếu xác minh thất bại:
        ghi mã nguyên nhân đã được làm sạch
        trả lỗi giao thức

    key = (issuer, client_id, jti)

    trong một giao dịch dữ liệu:
        nếu key đã được xử lý hoàn tất:
            trả kết quả idempotent theo chính sách endpoint

        xác định tập phiên từ claims đã xác minh
        vô hiệu hóa các phiên trong đúng phạm vi
        lưu kết quả xử lý key
        ghi sự kiện nội bộ nếu cần đồng bộ thành phần khác

    trả HTTP 200 với Cache-Control: no-store
```

Một thiết kế cần giải quyết rõ các chi tiết bị giản lược trong giả mã:

- Cách thư viện kiểm tra kiểu dữ liệu và các claims bắt buộc.
- Cách chọn profile của từng issuer mà không tin dữ liệu chưa xác minh.
- Cách giữ bản ghi chống xử lý lặp trong khoảng thời gian thích hợp.
- Cách phiên bị vô hiệu hóa được mọi instance nhìn thấy.
- Cách phản hồi thất bại đúng hợp đồng đã tích hợp.

Endpoint không cần chuyển người gửi sang trang đăng nhập khi thiếu cookie trình duyệt. Redirect 302 đến màn hình login thường có nghĩa route đã bị đặt nhầm sau lớp bảo vệ chỉ dành cho người dùng tương tác. Phải cho request server-to-server tới được bộ xác minh thông báo, đồng thời giữ đầy đủ kiểm tra chữ ký và phạm vi.

Không yêu cầu token CSRF dành cho form trình duyệt trên chính endpoint OIDC này như bằng chứng chính. Request không dùng phiên trình duyệt để xác thực. Việc miễn kiểm tra CSRF ở route chuyên biệt phải được giới hạn đúng route và đi cùng bộ xác minh thông báo; nó không cho phép miễn kiểm tra trên các API người dùng khác.

## 7. Chống phát lại và tính idempotent

Keycloak có thể đã gửi thông báo nhưng không nhận được phản hồi do kết nối bị ngắt. Ngoài ra, một thông báo đã bị lộ có thể bị gửi lại. Ứng dụng cần tính đến cả hai tình huống thay vì giả định mỗi thông báo chỉ xuất hiện đúng một lần.

**Idempotent** ở đây nghĩa là xử lý lại cùng một yêu cầu hợp lệ không tạo tác động mới ngoài kết quả đã hoàn tất. Ví dụ, phiên đã bị hủy vẫn ở trạng thái bị hủy; thông báo cũ không được hủy một phiên mới chỉ vì người dùng đã đăng nhập lại.

Có thể quản lý một khóa xử lý gồm:

```text
(issuer, client_id, jti)
```

Không dùng `jti` trần trong toàn hệ thống nhiều tenant. Khóa này cần gắn với nguồn phát hành và client đang nhận.

### Tránh lỗi “đã nhận” nhưng chưa xử lý

Trình tự sau có lỗi:

```text
đánh dấu jti là đã xong
process bị dừng
chưa kịp hủy phiên
lượt gửi lại bị bỏ qua vì jti đã được đánh dấu
```

Một lựa chọn là giao dịch nguyên tử cho cả việc hủy phiên và ghi kết quả xử lý. Nếu dùng hệ thống lưu trữ hoặc thành phần khác nhau, cần mô hình trạng thái có thể phục hồi hoặc một hàng đợi bền vững với cam kết xử lý rõ ràng.

Không trả thành công chỉ vì đã ghi token vào hàng đợi tạm trong bộ nhớ. Nếu process chết ngay sau phản hồi, phiên có thể vẫn hoạt động mà bên gửi đã coi thông báo hoàn tất.

### Tránh hủy nhầm phiên đăng nhập mới

Giả sử thông báo cho sid cũ đến trễ sau khi người dùng đã tạo sid mới. Ứng dụng tra theo sid cũ phải giữ nguyên phiên mới. Nếu triển khai luôn tra theo subject rồi hủy toàn bộ, nó biến một thông báo nhắm một phiên thành thao tác rộng hơn.

Với profile cho phép thông báo chỉ có subject, cần xác định và kiểm thử chính sách cho việc xử lý trễ, thứ tự sự kiện và lần đăng nhập mới. Không suy luận mọi thông báo đều có cùng độ rộng.

Bản ghi chống xử lý lại cần tồn tại ít nhất trong cửa sổ mà thông báo còn có thể được chấp nhận theo chính sách thời gian. Đây cũng là lý do một kho “đã xử lý” chỉ sống trong bộ nhớ của một instance thường chưa đủ cho môi trường nhiều instance.

## 8. Cấu hình client Keycloak và đường mạng

Trong cấu hình logout của client OIDC, các trường quan trọng gồm:

- **Backchannel logout URL**: endpoint ứng dụng tiếp nhận thông báo.
- **Backchannel logout session required**: điều khiển việc có sid trong thông báo.
- **Front channel logout**: lựa chọn cơ chế truyền qua trình duyệt hoặc cơ chế back-channel tương ứng.

Với cấu hình được hướng dẫn trong tài liệu Keycloak, Backchannel logout URL được áp dụng khi Front channel logout tắt. Cần khai báo URL back-channel tường minh và kiểm tra bằng phiên bản Keycloak đang chạy, thay vì dựa vào một URL quản trị kế thừa. [Cấu hình logout của client Keycloak](https://www.keycloak.org/docs/latest/server_admin/).

Nhóm triển khai cần kiểm tra đường kết nối từ chính môi trường Keycloak:

| Thành phần | Câu hỏi cần trả lời |
|---|---|
| DNS | Các node Keycloak có phân giải được hostname ứng dụng không? |
| TLS | Chuỗi chứng chỉ và hostname có được tin cậy không? |
| Firewall | Luồng từ Keycloak đến endpoint có được cho phép không? |
| Reverse proxy | Có chuyển tiếp POST và form body nguyên vẹn không? |
| Middleware | Có biến request thành trang HTML đăng nhập hoặc yêu cầu tương tác không? |
| Load balancer | Mọi instance nhận request có cùng cấu hình xác minh và quyền truy cập kho phiên không? |
| Timeout | Thời hạn đủ để xử lý hợp lý và có thể quan sát lỗi không? |

Việc dùng máy cá nhân mở endpoint thành công chỉ chứng minh đường kết nối từ máy cá nhân. Trong Kubernetes hoặc mạng nội bộ, DNS và chính sách egress của Keycloak có thể hoàn toàn khác.

Nếu endpoint nằm sau cổng bảo vệ yêu cầu tương tác trình duyệt, cần một đường tích hợp máy chủ phù hợp. Thêm một trang xác nhận trước endpoint sẽ làm đứt giao thức. Các biện pháp mạng bổ sung như giới hạn nguồn hoặc mTLS có thể hữu ích theo thiết kế, nhưng không thay thế xác minh Logout Token.

## 9. Hủy phiên trong hệ thống nhiều instance

Một lỗi phổ biến là instance nhận thông báo chỉ xóa session trong bộ nhớ riêng. Người dùng gửi yêu cầu tiếp theo đến instance khác và tiếp tục dùng được phiên.

Có ba lớp cần thống nhất:

1. **Nguồn sự thật về phiên**: bản ghi phiên đang hoạt động nằm ở đâu?
2. **Cache của các instance**: sau khi bản ghi đổi, cache mất hiệu lực khi nào?
3. **Điểm quyết định truy cập**: mỗi request có kiểm tra trạng thái phiên cần thiết không?

Ví dụ, ứng dụng lưu phiên trong kho dùng chung nhưng mỗi instance cache bản ghi phiên trong năm phút. Hủy bản ghi trung tâm chưa bảo đảm instance khác từ chối trong vài giây. Cần đồng bộ vô hiệu cache, giảm khoảng cache theo yêu cầu hoặc thiết kế kiểm tra phiên phù hợp.

Với cookie tự chứa đã ký và không có tra cứu trạng thái phía máy chủ, endpoint không thể “xóa cookie” khỏi tất cả trình duyệt qua một request server-to-server. Muốn vô hiệu hóa trước thời hạn, ứng dụng cần bổ sung trạng thái có thể kiểm tra, chẳng hạn phiên bản phiên hoặc danh sách phiên bị vô hiệu. Phải đánh giá chi phí vận hành và giới hạn thời gian của lựa chọn này.

Tương tự, back-channel logout không tự thu lại mọi access token đã phát hành. API chỉ kiểm tra JWT cục bộ có thể tiếp tục chấp nhận token đến khi hết hạn nếu không có cơ chế nhận biết trạng thái khác. Tiêu chí “hủy phiên ứng dụng ngay” và “API từ chối mọi token cũ ngay” là hai yêu cầu cần thiết kế riêng.

Nếu ứng dụng có refresh job phía máy chủ, hủy phiên còn phải ngăn job đó tiếp tục dùng thông tin xác thực được liên kết. Một request đang chạy đồng thời có thể đã đọc refresh token trước lúc logout; cần xử lý cạnh tranh để nó không ghi lại phiên đã bị hủy thành ACTIVE.

## 10. Quan sát được kết quả mà không lộ token

Thông tin vận hành có ích gồm:

| Trường quan sát | Ý nghĩa |
|---|---|
| Thời điểm nhận và thời gian xử lý | Phát hiện độ trễ hoặc timeout |
| Client và issuer đã được xác minh | Xác định đúng cấu hình tích hợp |
| Mã kết quả xác minh | Phân biệt chữ ký sai, audience sai, quá hạn và sai cấu trúc |
| Định danh thông báo đã băm hoặc làm mờ | Liên kết các lần nhận mà không ghi toàn bộ JWT |
| Số phiên cục bộ bị hủy | Phát hiện lỗi ánh xạ hoặc phạm vi bất thường |
| Kết quả giao dịch kho phiên | Biết việc hủy phiên thực sự đã được lưu |
| Instance nhận | Phát hiện cấu hình không đồng nhất trong cụm |

Không ghi `logout_token` nguyên vẹn trong access log, log body, trace hoặc công cụ theo dõi lỗi. Dù không dùng để đăng nhập, token vẫn chứa định danh và có thể bị phát lại trong cửa sổ chấp nhận.

Với request không hợp lệ, không cần trả lại payload hay chi tiết nội bộ như câu lệnh truy vấn phiên. Gửi lỗi giao thức gọn và giữ mã nguyên nhân có kiểm soát cho đội vận hành. Tránh gắn nhãn metric với mọi jti hoặc sid vì tập giá trị quá lớn có thể gây vấn đề cho hệ thống đo lường.

Các chỉ báo đáng theo dõi là tỷ lệ thông báo bị từ chối, tỷ lệ không tìm thấy phiên khớp, độ trễ hủy phiên và lỗi truy cập kho phiên. Số lần endpoint trả 200 đơn lẻ chưa chứng minh yêu cầu bảo mật đã được đáp ứng.

## 11. Ma trận kiểm thử xác minh và phạm vi

Bài kiểm thử nên có cả trường hợp Keycloak thật gửi thông báo và trường hợp thư viện kiểm thử tạo token với khóa của môi trường lab. Không đưa khóa riêng hoặc token sản xuất vào bộ test.

| Ca kiểm thử | Kết quả mong đợi |
|---|---|
| Token hợp lệ, có sid khớp | Hủy đúng các phiên cục bộ liên quan |
| Token có chữ ký bị sửa | Từ chối, không thay trạng thái phiên |
| Token đúng chữ ký nhưng issuer ngoài tập tin cậy | Từ chối |
| Audience của client khác | Từ chối |
| `alg=none` | Từ chối |
| Không có sự kiện logout đúng loại | Từ chối, không xử lý như lệnh logout |
| Có `nonce`, kể cả trường mang giá trị null | Từ chối theo quy tắc sự hiện diện |
| Thiếu cả sid và sub | Từ chối |
| Token quá hạn hoặc thiếu exp theo profile hiện hành | Từ chối |
| iat ở ngoài chính sách thời gian cho phép | Từ chối |
| Cùng sid nhưng issuer khác | Không hủy phiên của issuer còn lại |
| Cùng subject, có nhiều sid, thông báo nhắm một sid | Giữ nguyên các phiên ngoài phạm vi |
| Có cả sub và sid nhưng dữ liệu liên kết mâu thuẫn | Không hủy rộng theo phép OR |
| Phiên đã hết trước khi thông báo đến | Xử lý an toàn như không còn phiên cần hủy |
| Cùng thông báo đến hai instance đồng thời | Không phát sinh tác dụng ngoài phạm vi, kết quả nhất quán |
| Khóa ký mới sau xoay vòng | Bộ xác minh làm mới khóa có kiểm soát và xác minh đúng |
| Không tìm được khóa tin cậy | Không bỏ qua chữ ký |
| Kho phiên lỗi giữa quá trình xử lý | Không đánh dấu hoàn tất sai và có thể phục hồi |

Ngoài các kiểm tra token, cần kiểm thử hành vi sau logout:

1. Đăng nhập cùng người dùng trên hai hồ sơ trình duyệt để tạo hai phiên danh tính.
2. Trong một hồ sơ, tạo thêm nhiều phiên cục bộ nếu kiến trúc cho phép.
3. Kết thúc một phiên được chọn tại Keycloak.
4. Quan sát thông báo đến endpoint và các bản ghi phiên thay đổi.
5. Gửi yêu cầu qua từng instance ứng dụng bằng cookie cũ.
6. Xác minh phiên ngoài phạm vi vẫn hoạt động như thiết kế.
7. Đăng nhập mới rồi kiểm tra thông báo cũ không làm hủy nhầm phiên mới.

Đây là kiểm thử kết quả đầu cuối. Nó phát hiện các lỗi mà một bài test chỉ kiểm tra hàm xác minh chữ ký không thể thấy, chẳng hạn cache phiên còn hiệu lực hoặc sid chưa từng được lưu.

## 12. Chẩn đoán theo điểm đứt của luồng

| Hiện tượng | Điểm cần kiểm tra trước |
|---|---|
| Không có request tới ứng dụng | Client có tham gia phiên, có URL back-channel đúng và đúng cơ chế logout không? |
| Keycloak báo timeout | DNS, TLS, firewall, proxy và thời gian xử lý endpoint |
| Ứng dụng trả 302 hoặc HTML login | Route đang bị lớp bảo vệ phiên trình duyệt chặn |
| Mọi token đều sai issuer | Cấu hình issuer có khớp hostname và realm được phát hành không? |
| Chỉ lỗi sau xoay khóa | Cache JWKS, chọn kid và nguồn khóa tin cậy |
| Xác minh PASS nhưng không hủy phiên | Có lưu sid/sub và ánh xạ đúng issuer/client không? |
| Chỉ một số request còn truy cập được | Cache hoặc kho phiên của các instance chưa đồng bộ |
| Phiên khác thiết bị cũng bị hủy ngoài ý muốn | Truy vấn đã mở rộng từ sid sang mọi subject hay không? |
| API còn chấp nhận access token | API đang quyết định theo JWT cục bộ hay theo trạng thái phiên? |

Back-channel logout hoàn tất nhiệm vụ khi một thông báo đã được xác minh dẫn đến việc ứng dụng ngừng chấp nhận đúng tập phiên trong thời hạn đã cam kết. Cấu hình URL, xác minh token, ánh xạ phiên và đồng bộ trạng thái là bốn phần phải cùng hoạt động; thiếu một phần sẽ tạo ra một endpoint có vẻ nhận logout nhưng chưa thực hiện được logout.