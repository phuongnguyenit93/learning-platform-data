# Đăng xuất ứng dụng khác với đăng xuất tại Keycloak

Một người dùng bấm **Đăng xuất** ở cổng học tập, mở lại trang và lập tức thấy mình đã đăng nhập. Hiện tượng này không nhất thiết cho thấy nút đăng xuất bị hỏng. Ứng dụng có thể đã kết thúc phiên của chính nó, trong khi phiên đăng nhập một lần tại Keycloak vẫn tồn tại. Khi ứng dụng gửi yêu cầu đăng nhập mới, Keycloak nhận ra phiên đó và cấp kết quả xác thực mà không hỏi lại mật khẩu.

Muốn thiết kế đăng xuất đúng, cần trả lời hai câu riêng biệt: **trạng thái nào cần bị hủy** và **thành phần nào đang giữ trạng thái đó**. Trong một hệ thống danh tính tập trung, không có một cookie hay một thao tác xóa token nào tự đại diện cho toàn bộ quá trình đăng xuất.

Bài học này thuộc chương Đăng xuất của Keycloak, tập trung vào ranh giới giữa ứng dụng và nền tảng quản lý danh tính. Các ví dụ dùng khái niệm giao thức và phiên, áp dụng cho ứng dụng web, SPA, ứng dụng di động và dịch vụ ở nhiều ngôn ngữ lập trình.

## 1. Một lần đăng nhập tạo ra nhiều lớp trạng thái

Giả sử một tổ chức có hai ứng dụng dùng cùng realm `academy`:

- `learning-portal`: người học xem khóa học.
- `exam-console`: người học làm bài thi.
- Keycloak là nhà cung cấp danh tính chung cho cả hai client.

Sau khi người học đăng nhập, hệ thống có thể đồng thời chứa các trạng thái sau:

| Lớp trạng thái | Nơi quản lý | Vai trò | Ai có trách nhiệm kết thúc? |
|---|---|---|---|
| Phiên ứng dụng | Backend ứng dụng hoặc kho phiên của ứng dụng | Gắn yêu cầu từ trình duyệt với người dùng đã xác thực | Chính ứng dụng |
| Cookie của ứng dụng | Trình duyệt, theo domain và path của ứng dụng | Mang định danh phiên ứng dụng | Ứng dụng gửi cookie hết hạn với thuộc tính phù hợp |
| Phiên SSO tại Keycloak | Keycloak | Cho phép người dùng truy cập các client mà không xác thực lại theo chính sách | Keycloak |
| Cookie đăng nhập của Keycloak | Trình duyệt, trên origin của Keycloak | Giúp Keycloak nhận diện phiên trình duyệt | Keycloak thông qua phản hồi của nó |
| Phiên client gắn với phiên SSO | Keycloak | Theo dõi sự tham gia của từng client vào phiên | Keycloak, theo thao tác và phạm vi logout |
| Access token và refresh token | Ứng dụng, trình duyệt hoặc thiết bị tùy kiến trúc | Gọi API và xin token mới | Client quản lý bản sao; máy chủ quyết định hiệu lực |
| Phiên tại IdP bên ngoài | Nhà cung cấp danh tính được Keycloak liên kết | Cho phép xác thực qua một nhà cung cấp khác | Nhà cung cấp đó, nếu có luồng đăng xuất được tích hợp |

Trong kiến trúc backend-for-frontend, trình duyệt thường chỉ giữ cookie phiên ứng dụng; backend giữ token. SPA có thể giữ token trong bộ nhớ. Ứng dụng di động có thể giữ thông tin xác thực trong vùng lưu trữ bảo mật của thiết bị. Dù cách lưu khác nhau, các lớp vẫn có vòng đời riêng.

Ứng dụng không thể tùy ý xóa cookie trên origin của Keycloak bằng JavaScript. Ngược lại, Keycloak không thể tự sửa kho phiên riêng của một ứng dụng nếu ứng dụng không cung cấp cơ chế nhận và xử lý thông báo đăng xuất.

```mermaid
flowchart LR
    Browser[Trình duyệt]
    AppA[Ứng dụng A\nPhiên riêng A]
    AppB[Ứng dụng B\nPhiên riêng B]
    KC[Keycloak\nPhiên SSO và phiên client]
    API[API\nKiểm tra access token]
    IdP[IdP bên ngoài\nPhiên riêng]
    Browser --> AppA
    Browser --> AppB
    AppA --> KC
    AppB --> KC
    AppA --> API
    KC --> IdP
```

Các đường nối biểu thị quan hệ tích hợp, không có nghĩa việc kết thúc trạng thái ở một nút tự động xóa mọi trạng thái ở các nút còn lại.

## 2. Đăng xuất ứng dụng: kết thúc quyền sử dụng phiên cục bộ

**Đăng xuất cục bộ** là thao tác ứng dụng ngừng công nhận phiên hiện tại của người dùng tại ứng dụng đó. Một triển khai có phiên phía máy chủ thường thực hiện các việc sau:

1. Vô hiệu hóa bản ghi phiên tại kho phiên, để cookie cũ không còn dùng được.
2. Gửi phản hồi xóa cookie phiên với đúng tên, domain và path đã dùng khi tạo cookie.
3. Loại bỏ token và thông tin người dùng được ứng dụng lưu cho phiên đó.
4. Dừng tác vụ tự làm mới token, kết nối hoặc tác vụ nền có gắn phiên người dùng.
5. Đưa giao diện về trạng thái chưa đăng nhập và không hiển thị dữ liệu riêng tư còn lưu trong trạng thái giao diện.

Với SPA không có phiên phía máy chủ, việc xóa trạng thái xác thực trong client vẫn cần đi cùng chính sách xử lý token ở tầng API. Việc ẩn nút chức năng hoặc chuyển về trang chủ chỉ là thay đổi giao diện.

Đăng xuất cục bộ **không mặc nhiên chấm dứt phiên SSO tại Keycloak**. Nếu chưa có thao tác bổ sung, các tình huống sau có thể xảy ra:

- Ứng dụng B vẫn hoạt động bằng phiên riêng B.
- Truy cập lại vùng được bảo vệ của ứng dụng A dẫn đến yêu cầu đăng nhập mới.
- Keycloak dùng phiên SSO còn hiệu lực để xác thực yêu cầu đó.
- A tạo phiên ứng dụng mới; người dùng không phải nhập mật khẩu hoặc thực hiện MFA lại nếu chính sách không yêu cầu.

Đây là hành vi phù hợp khi sản phẩm cung cấp lựa chọn “Đăng xuất khỏi ứng dụng này”. Nó gây nhầm lẫn nếu giao diện lại cam kết “Đăng xuất khỏi mọi ứng dụng”.

Một điểm cần phân biệt: xóa bản sao refresh token ở client không phải là thu hồi refresh token tại máy chủ. Nếu một bản sao khác đã bị lấy cắp, việc xóa bộ nhớ của ứng dụng không tác động đến bản sao ấy. Muốn thu hồi thông tin xác thực, phải dùng cơ chế phù hợp tại máy chủ và xác định rõ phạm vi tác động.

## 3. Đăng xuất tại Keycloak: kết thúc phiên danh tính trung tâm

**Đăng xuất phiên SSO tại Keycloak** làm Keycloak kết thúc phiên được nhắm tới. Trong luồng trình duyệt thông thường, đó là phiên SSO của người dùng trong realm đang dùng trên trình duyệt ấy. Các ứng dụng đã tham gia phiên có thể được thông báo để kết thúc phiên cục bộ.

Cần giữ ba ranh giới sau:

- **Một phiên không đồng nghĩa mọi thiết bị.** Phiên trên máy tính phòng học và phiên trên điện thoại có thể là hai phiên khác nhau.
- **Một realm không đồng nghĩa mọi realm.** Cùng một người có tài khoản hoặc quan hệ liên kết ở nhiều realm không làm chúng trở thành một phiên duy nhất.
- **Kết thúc SSO không đồng nghĩa mọi ứng dụng đã xử lý xong.** Ứng dụng cần có tích hợp logout phù hợp; lỗi truyền thông hoặc xử lý có thể làm phiên cục bộ tồn tại lâu hơn.

Quản trị viên có thể thực hiện thao tác quản lý phiên với phạm vi khác luồng logout thông thường của người dùng. Vì vậy, khi mô tả một hành động “đăng xuất tất cả”, phải nói rõ đó là tất cả client trong phiên hiện tại, tất cả phiên của một tài khoản trong realm, hay một phạm vi khác đã được hỗ trợ và kiểm thử.

### So sánh theo kết quả mong đợi

| Tiêu chí | Chỉ đăng xuất ứng dụng A | Đăng xuất phiên SSO tại Keycloak |
|---|---|---|
| Phiên riêng A | A phải chủ động hủy | A vẫn phải chủ động hủy hoặc xử lý thông báo |
| Phiên SSO liên quan | Có thể còn hiệu lực | Bị kết thúc theo phạm vi thao tác |
| Phiên riêng B | Thường giữ nguyên | Cần thông báo logout hoặc cơ chế phát hiện để kết thúc |
| Lần đăng nhập mới qua cùng phiên SSO | Có thể hoàn tất ngay | Không còn dùng được phiên SSO đã bị kết thúc |
| Access token đã phát hành | Không tự biến mất khỏi các nơi giữ bản sao | Không bảo đảm API kiểm tra JWT cục bộ lập tức từ chối |
| Phiên trên thiết bị khác | Không bị tác động bởi logout cục bộ A | Không được suy ra là đã bị kết thúc |
| Phiên IdP bên ngoài | Thường giữ nguyên | Phụ thuộc khả năng và cấu hình truyền logout đến IdP |

Bảng này mô tả ranh giới trách nhiệm. Để xác định kết quả của một hệ thống cụ thể, phải xem cả cấu hình Keycloak và cách từng client quản lý phiên.

## 4. Hai luồng điển hình

### 4.1. Luồng đăng xuất cục bộ rồi đăng nhập lại

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant A as Ứng dụng A
    participant K as Keycloak
    U->>A: Đăng xuất khỏi A
    A->>A: Hủy phiên A và xóa trạng thái xác thực
    A-->>U: Trang đã đăng xuất
    Note over K: Phiên SSO vẫn tồn tại
    U->>A: Mở lại chức năng cần đăng nhập
    A-->>U: Chuyển sang yêu cầu đăng nhập
    U->>K: Yêu cầu xác thực với cookie SSO
    K-->>U: Kết quả xác thực theo phiên SSO
    U->>A: Quay về callback đăng nhập
    A->>A: Tạo phiên A mới
```

Người dùng nhìn thấy mình “đăng nhập lại ngay” vì A đã tạo một phiên mới sau logout. Có thể phân biệt hai khả năng bằng log hoặc định danh phiên: phiên cũ vẫn được chấp nhận là lỗi hủy phiên; phiên mới được tạo qua SSO có thể là hành vi thiết kế.

### 4.2. Ứng dụng yêu cầu Keycloak đăng xuất

Với OIDC, ứng dụng đóng vai trò relying party, viết tắt là RP. RP-Initiated Logout là luồng RP đưa trình duyệt tới logout endpoint của nhà cung cấp danh tính. Endpoint có thể được lấy từ trường `end_session_endpoint` trong tài liệu discovery. Các tham số thường gặp gồm `id_token_hint`, `post_logout_redirect_uri` đã đăng ký và `state` để liên kết lượt quay về với yêu cầu khởi tạo. [Đặc tả RP-Initiated Logout](https://openid.net/specs/openid-connect-rpinitiated-1_0.html).

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant A as Ứng dụng A
    participant K as Keycloak
    participant B as Ứng dụng B
    U->>A: Yêu cầu đăng xuất SSO
    A->>A: Chuẩn bị thông tin logout, hủy phiên A
    A-->>U: Chuyển trình duyệt tới end_session_endpoint
    U->>K: Yêu cầu logout
    K->>K: Xác định và kết thúc phiên SSO
    K->>B: Thông báo logout nếu đã cấu hình
    B->>B: Vô hiệu hóa phiên B phù hợp
    K-->>U: Trang xác nhận hoặc chuyển về URL đã đăng ký
    U->>A: Trang công khai sau logout
```

Sơ đồ thể hiện kết quả mong muốn khi thành phần B hỗ trợ và xử lý thành công thông báo. Không nên dùng việc A đã nhận callback làm bằng chứng rằng tất cả ứng dụng đều hoàn tất hủy phiên.

## 5. Ví dụ triển khai OIDC không phụ thuộc framework

Ở Keycloak, logout endpoint OIDC có dạng `/realms/{realm-name}/protocol/openid-connect/logout`. Nên lấy URL từ discovery của issuer đã tin cậy để tránh giả định về context path hoặc đường dẫn reverse proxy. Với luồng redirect về ứng dụng, cấu hình `Valid Post Logout Redirect URIs` phải cho phép URL đích; Keycloak cũng xác định client từ tham số thích hợp như `id_token_hint` hoặc `client_id`. [Tài liệu endpoint Keycloak](https://www.keycloak.org/securing-apps/oidc-layers), [Hướng dẫn quản trị Keycloak](https://www.keycloak.org/docs/latest/server_admin/).

Ví dụ giả lập dữ liệu cấu hình cho môi trường thử nghiệm:

```text
Issuer: https://sso.example.test/realms/academy
Client ID: learning-portal
Trang sau logout: https://learn.example.test/signed-out
```

Mã sau chỉ minh họa cách dựng URL, không bao gồm quản lý phiên, lưu `state` hay xử lý callback:

```javascript
function buildLogoutUrl(endSessionEndpoint, idToken, logoutState) {
  const url = new URL(endSessionEndpoint);
  url.searchParams.set("client_id", "learning-portal");
  url.searchParams.set("id_token_hint", idToken);
  url.searchParams.set(
    "post_logout_redirect_uri",
    "https://learn.example.test/signed-out"
  );
  url.searchParams.set("state", logoutState);
  return url.toString();
}
```

`idToken` ở đây là ID token từng được cấp cho client, không phải access token và không phải refresh token. Không đưa client secret vào URL hay mã trình duyệt. Không ghi toàn bộ URL chứa token vào log ứng dụng, log phân tích hoặc công cụ giám sát giao diện.

Một thiết kế phía máy chủ có thể dùng trình tự sau:

```text
POST /logout
  kiểm tra yêu cầu thực sự đến từ người dùng hợp lệ, áp dụng chống CSRF
  đọc thông tin cần thiết để dựng yêu cầu logout từ phiên hiện tại
  tạo state ngẫu nhiên, ngắn hạn, dùng một lần
  lưu giao dịch logout trong cơ chế vẫn hoạt động sau khi hủy phiên đăng nhập
  dựng URL logout từ metadata và cấu hình cố định đã tin cậy
  vô hiệu hóa phiên ứng dụng trong kho phiên
  xóa cookie phiên, token và trạng thái liên quan
  chuyển trình duyệt tới Keycloak

GET /signed-out
  nếu có callback state, kiểm tra với giao dịch logout tương ứng
  tiêu thụ giao dịch, không cho phát lại
  hiển thị trang công khai đã đăng xuất
```

Cơ chế giữ giao dịch logout không nên phụ thuộc duy nhất vào bản ghi phiên vừa bị xóa. Nếu state nằm trong phiên đăng nhập đã hủy, callback không còn dữ liệu để đối chiếu. Có thể dùng kho giao dịch ngắn hạn hoặc cookie riêng có bảo vệ phù hợp; lựa chọn phụ thuộc kiến trúc ứng dụng.

Trang `/signed-out` cần truy cập được khi chưa đăng nhập. Nếu trang đó lập tức chuyển sang luồng đăng nhập, người dùng có thể thấy một vòng quay khó hiểu hoặc được IdP bên ngoài đăng nhập lại ngay. Hãy cung cấp nút đăng nhập rõ ràng để người dùng chủ động bắt đầu phiên mới.

Nếu Keycloak không truy cập được sau khi A đã hủy phiên, A vẫn cần giữ trạng thái cục bộ đã đăng xuất và thông báo chính xác rằng bước kết thúc SSO chưa được xác nhận. Không khôi phục phiên A chỉ để che lỗi logout trung tâm.

## 6. Vì sao ứng dụng B có thể vẫn hoạt động?

Ứng dụng B có thể dùng cookie riêng và một kho phiên riêng. Sau khi Keycloak kết thúc SSO, nếu B chỉ kiểm tra cookie của B, nó chưa có lý do để biết phiên đã thay đổi ở hệ thống khác.

Hai cách truyền thông báo thường gặp là:

| Cơ chế | Đường truyền | Điều kiện quan trọng |
|---|---|---|
| Front-channel logout | Qua trình duyệt người dùng | Phụ thuộc hành vi trình duyệt, iframe, chính sách cookie và CSP |
| Back-channel logout | Keycloak gọi trực tiếp endpoint của ứng dụng | Ứng dụng phải tiếp nhận, xác thực thông báo và hủy đúng phiên |

Keycloak mô tả back-channel như cơ chế trao đổi trực tiếp với client, phù hợp cả khi việc kết thúc phiên được khởi tạo từ quản trị. Front-channel phụ thuộc trình duyệt của phiên liên quan và có thể bị gián đoạn nếu người dùng đóng trang trước khi gửi hết các yêu cầu. [Hướng dẫn OIDC Logout của Keycloak](https://www.keycloak.org/docs/26.8.0/server_admin/).

Với back-channel OIDC, ứng dụng cần xác thực Logout Token trước khi hủy phiên: chữ ký, issuer, audience, thời điểm phát hành, sự kiện logout và định danh phiên hoặc người dùng. Thông báo phải có `sid` hoặc `sub`; `sid` được hiểu trong phạm vi issuer. Khi chỉ có `sub`, phạm vi xử lý khác thông báo nhắm một `sid`. Phải có cách chống xử lý lại gây tác dụng ngoài ý muốn. [Đặc tả Back-Channel Logout](https://openid.net/specs/openid-connect-backchannel-1_0-final.html).

Về thiết kế ứng dụng, cần duy trì ánh xạ từ phiên danh tính đến phiên cục bộ. Nếu A hoặc B chạy nhiều instance, thông báo đến instance thứ nhất phải làm phiên mất hiệu lực đối với cả các instance còn lại. Chỉ xóa một bản ghi trong bộ nhớ của một process không đáp ứng yêu cầu này.

Thông báo hợp lệ lặp lại nên cho kết quả an toàn khi phiên đã hết. Việc endpoint trả thành công không nên chỉ có nghĩa “đã nhận HTTP request”; hệ thống cần theo dõi được bước xác thực thông báo và bước hủy phiên thực tế.

## 7. Token sau logout: phân biệt ngừng cấp mới và ngừng chấp nhận

Access token là dữ liệu đã được phát hành. Kết thúc phiên không thể thu lại mọi bản sao của dữ liệu đó. Một API chỉ xác thực JWT bằng chữ ký, issuer, audience và hạn dùng có thể tiếp tục chấp nhận token đến khi hết hạn nếu không có thông tin thu hồi bổ sung.

Ví dụ do nhóm vận hành đặt ra:

```text
10:00:00  Keycloak phát access token, exp = 10:05:00
10:01:00  Người dùng đăng xuất SSO
10:01:10  Một bản sao access token cũ được gửi tới API
10:05:00  Access token hết hạn theo exp
```

Nếu API chỉ kiểm tra token cục bộ, logout lúc 10:01 không tự khiến kiểm tra chữ ký lúc 10:01:10 thất bại. Khi đánh giá yêu cầu “đăng xuất phải chặn ngay”, phải chỉ ra cơ chế API dùng để biết trạng thái mới: kiểm tra phiên ứng dụng, introspection với chính sách cache phù hợp, danh sách thu hồi hoặc một cơ chế điều phối khác đã được triển khai.

Thu hồi token là một thao tác riêng trong OAuth. Phạm vi tác động giữa refresh token, access token và grant phụ thuộc cơ chế của máy chủ; việc phân phối trạng thái thu hồi cũng có thể có độ trễ. [RFC 7009 về Token Revocation](https://datatracker.ietf.org/doc/html/rfc7009).

Một chính sách logout nên tách ba câu hỏi:

1. Client có ngừng sử dụng và xóa thông tin xác thực của phiên không?
2. Keycloak có từ chối việc tiếp tục phiên hoặc cấp token mới bằng thông tin xác thực liên quan không?
3. API có từ chối access token đã phát hành trong thời hạn mà nghiệp vụ yêu cầu không?

Không dùng việc refresh thất bại làm bằng chứng duy nhất rằng mọi access token đã vô hiệu. Ngược lại, thấy API còn chấp nhận JWT trong thời gian ngắn chưa đủ kết luận phiên SSO chưa bị kết thúc.

Offline token cũng cần chính sách riêng. Mục đích của quyền truy cập offline là cho phép hoạt động không phụ thuộc vào một phiên trình duyệt đang mở. Vì vậy, không xây quy trình thu hồi quyền offline trên giả định rằng logout trình duyệt thông thường sẽ thu hồi mọi thông tin xác thực offline; cần xác định và kiểm thử cơ chế thu hồi được hỗ trợ trong triển khai.

## 8. Nhà cung cấp danh tính bên ngoài và SAML

Khi Keycloak liên kết với một IdP bên ngoài, người dùng có thêm một lớp phiên. Keycloak có thể đã kết thúc phiên của mình nhưng IdP vẫn còn phiên. Yêu cầu đăng nhập mới có thể đưa người dùng sang IdP, rồi quay về Keycloak mà không cần nhập lại thông tin xác thực.

Do đó, việc người dùng đăng nhập lại nhanh có thể bắt nguồn từ:

- Phiên SSO Keycloak chưa kết thúc.
- Phiên Keycloak đã kết thúc nhưng phiên IdP bên ngoài còn tồn tại.
- Ứng dụng không hủy đúng phiên cục bộ.
- Ứng dụng tự bắt đầu một luồng đăng nhập mới sau logout.

Các nguyên nhân này cần cách xử lý khác nhau. Không nên sửa bằng cách xóa toàn bộ cookie trên trình duyệt của người dùng.

Với SAML, các lớp phiên vẫn tồn tại nhưng việc phối hợp đăng xuất dùng cơ chế SAML Single Logout, chẳng hạn trao đổi LogoutRequest và LogoutResponse theo binding được hỗ trợ. Xóa cookie ứng dụng không tự tạo ra SAML Single Logout; gọi OIDC logout endpoint cũng không thay thế cấu hình SAML của một service provider. Khi một realm tích hợp cả OIDC và SAML, cần kiểm thử phạm vi và hành vi của từng client theo giao thức mà nó sử dụng.

Đăng xuất còn khác với xóa tài khoản, gỡ role, rời group hoặc vô hiệu hóa người dùng. Các thao tác này thay đổi danh tính hoặc quyền. Logout chủ yếu thay đổi vòng đời phiên; tác động của thay đổi quyền lên token đang tồn tại lại cần chính sách riêng.

## 9. Chọn hành vi phù hợp với sản phẩm

### Ứng dụng nội bộ có nhiều công cụ

Người dùng muốn rời một công cụ nhưng tiếp tục dùng các công cụ khác. Có thể cung cấp “Đăng xuất khỏi ứng dụng này”, thực hiện logout cục bộ và giải thích rằng lần truy cập sau có thể dùng lại SSO.

### Máy dùng chung tại phòng học

Người dùng kỳ vọng người tiếp theo không truy cập được dữ liệu của mình. Nút kết thúc phiên nên thực hiện logout cục bộ và yêu cầu kết thúc phiên SSO liên quan. Nếu có IdP bên ngoài, cần xác định thêm hành vi của IdP và cách chuyển tài khoản. Tiêu chí kiểm thử phải bao gồm mở lại ứng dụng và truy cập ứng dụng B trên cùng trình duyệt.

### Thiết bị bị mất hoặc nghi ngờ lộ thông tin xác thực

Một nút logout trên tab hiện tại không đủ mô tả thao tác xử lý sự cố. Quy trình có thể cần kết thúc các phiên được xác định, thu hồi thông tin xác thực phù hợp và kiểm tra đường truy cập API. Nhóm vận hành phải dùng phạm vi quản trị thực tế, không suy từ tên nút “Đăng xuất”.

### Hệ thống đa tenant

Trước khi thao tác, xác định tenant đang ở realm nào, client nào và phiên nào. Khi ánh xạ phiên bằng `sid` hoặc `sub`, cần gắn với issuer phù hợp để không trộn ngữ cảnh danh tính. Không lấy một định danh phiên từ tenant này để tra và hủy phiên của tenant khác.

## 10. Kiểm thử bằng hành vi quan sát được

Chuẩn bị A và B cùng đăng nhập qua một realm, hai tab trình duyệt, thêm một phiên trên thiết bị hoặc hồ sơ trình duyệt khác. Ghi nhận định danh phiên ứng dụng và phiên danh tính bằng cơ chế quan sát được bảo vệ; không ghi token thô.

| Tình huống | Kết quả cần quan sát |
|---|---|
| Logout cục bộ A | Cookie hoặc định danh phiên cũ của A không truy cập được tài nguyên riêng tư |
| Mở lại A sau logout cục bộ | Nếu SSO còn, có thể tạo phiên A mới; phân biệt với việc phiên cũ vẫn hợp lệ |
| Dùng B sau logout cục bộ A | B tiếp tục hoặc kết thúc đúng chính sách sản phẩm đã công bố |
| Logout SSO từ A | Keycloak không còn sử dụng được phiên SSO vừa bị kết thúc |
| Dùng B sau logout SSO | B hủy phiên theo cơ chế tích hợp hoặc đạt giới hạn thời gian đã cam kết |
| Gửi lại access token cũ | Kết quả phù hợp với chính sách kiểm tra và thu hồi token của API |
| Thử refresh sau logout SSO | Xác định token và phiên liên quan không tiếp tục được theo phạm vi đã chọn |
| Dùng phiên ở thiết bị khác | Kết quả đúng phạm vi một phiên hay nhiều phiên đã công bố |
| Keycloak hoặc endpoint B tạm thời lỗi | A vẫn logout cục bộ; trạng thái chưa hoàn tất được quan sát rõ |
| Đóng tab giữa front-channel logout | Không mặc định mọi ứng dụng đã nhận thông báo |
| Gửi lại thông báo logout hợp lệ | Không tạo lỗi hay hủy nhầm phiên mới |
| Đăng nhập qua IdP bên ngoài | Phân biệt phiên IdP còn hiệu lực với phiên Keycloak cũ |

Ngoài giao diện, nên quan sát ba phía: sự kiện logout của Keycloak, kết quả vô hiệu hóa phiên ở ứng dụng và quyết định chấp nhận token của API. Mỗi phía trả lời một phần khác nhau của yêu cầu.

Khi thử nút Back sau logout, trang cũ có thể xuất hiện từ bộ nhớ đệm của trình duyệt. Tiêu chí bảo vệ thực tế là yêu cầu mới đến tài nguyên được bảo vệ phải bị xử lý đúng; dữ liệu nhạy cảm trên giao diện cũng cần chính sách cache và dọn trạng thái phù hợp. Chỉ kiểm tra việc URL đã đổi hoặc trang đã biến mất là chưa đủ.

## 11. Các lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Hướng sửa |
|---|---|---|
| Chỉ xóa thông tin người dùng trên giao diện | Phiên máy chủ vẫn dùng được | Vô hiệu hóa phiên tại nơi quyết định xác thực |
| Chỉ xóa cookie nhưng giữ bản ghi phiên hợp lệ | Bản sao cookie cũ có thể tiếp tục được dùng | Hủy phiên phía máy chủ và xử lý cookie đồng bộ |
| Chỉ chuyển tới Keycloak mà không xử lý phiên A | A có thể vẫn giữ trạng thái cục bộ | Thiết kế rõ trách nhiệm hủy phiên của A |
| Gọi logout bằng request nền rồi giả định cookie SSO đã xử lý | Không tương đương luồng điều hướng trình duyệt mong muốn | Dùng luồng chuẩn phù hợp loại client |
| URL sau logout chấp nhận tùy ý từ request | Có thể tạo chuyển hướng không mong muốn | Dùng URL đăng ký và cấu hình tin cậy |
| Trang sau logout tự buộc đăng nhập | Người dùng thấy đăng nhập lại ngay | Dùng trang công khai với hành động đăng nhập chủ động |
| Đồng nhất logout với thu hồi mọi JWT | API có thể còn chấp nhận token cũ | Định nghĩa cơ chế và thời hạn vô hiệu ở API |
| Ánh xạ logout chỉ bằng tên người dùng | Có thể hủy sai hoặc quá rộng | Dùng định danh giao thức và phạm vi issuer phù hợp |
| Hủy phiên chỉ trên một instance ứng dụng | Instance khác tiếp tục chấp nhận phiên | Dùng kho phiên hoặc cơ chế đồng bộ thích hợp |

Một thiết kế logout có thể đánh giá được phải viết rõ: phiên ứng dụng nào bị hủy, phiên SSO nào kết thúc, ứng dụng liên quan nhận thông báo bằng cách nào, token cũ còn được chấp nhận bao lâu và phiên ở thiết bị hoặc IdP khác chịu tác động gì. Khi các ranh giới ấy rõ ràng, nút Đăng xuất mới có ý nghĩa nhất quán đối với người dùng và đội vận hành.