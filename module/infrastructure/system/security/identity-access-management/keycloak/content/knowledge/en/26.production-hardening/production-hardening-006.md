# Redirect URI, Web Origins và địa chỉ client được giới hạn

Một client Keycloak là một quan hệ tin cậy: hệ thống danh tính biết ứng dụng nào đang yêu cầu đăng nhập, kết quả được phép gửi tới đâu và trình duyệt ở origin nào được phép thực hiện những tương tác liên quan. Cấu hình quá rộng ở các địa chỉ này có thể chuyển kết quả đăng nhập tới nơi ngoài ý muốn hoặc làm mở rộng bề mặt tương tác từ trình duyệt.

Bài học thuộc chương **Bảo vệ sản xuất**, tập trung vào cấu hình OIDC client với allowlist cụ thể, phân biệt redirect URI với Web Origins và các trường địa chỉ khác. Các nguyên tắc áp dụng cho ứng dụng web phía máy chủ, ứng dụng chạy trong trình duyệt, ứng dụng di động và dịch vụ tích hợp Keycloak, không phụ thuộc framework.

## 1. Mỗi trường địa chỉ bảo vệ một quan hệ khác nhau

Không thể dùng một URL duy nhất để suy ra rằng mọi nhóm địa chỉ khác đã an toàn.

| Trường/khái niệm | Mục đích chính | Không thay thế cho |
|---|---|---|
| Valid Redirect URIs | Giới hạn nơi được nhận kết quả authorization của OIDC client | Audience của API, kiểm tra state hoặc chống open redirect trong ứng dụng |
| Web Origins | Giới hạn origin trình duyệt được phép tương tác qua CORS theo endpoint/cấu hình hỗ trợ | Redirect URI, xác thực client hoặc quyền truy cập API nghiệp vụ |
| Root URL | Cơ sở để giải quyết một số địa chỉ tương đối trong cấu hình client | Danh sách callback được phép độc lập |
| Home URL, có thể có tên khác ở giao diện cũ | Địa chỉ trang chủ/điểm quay về liên quan tới client | Toàn bộ chính sách redirect của client |
| Admin URL của client | Địa chỉ quản trị/phản hồi cho một số tích hợp hỗ trợ | Hostname Admin Console hoặc địa chỉ Admin REST API của Keycloak |
| Valid Post Logout Redirect URIs | Giới hạn đích quay về sau logout theo tính năng/giao thức tương ứng | Callback đăng nhập hoặc backchannel logout endpoint |
| Frontchannel/Backchannel Logout URL | Địa chỉ nhận thông báo logout theo cơ chế được bật | Đích đưa trình duyệt về sau khi logout |

Tên trường và tùy chọn có thể khác theo phiên bản. Cần hiểu mục đích rồi đối chiếu cấu hình thực tế, thay vì điền cùng một wildcard vào tất cả các ô để xử lý lỗi tích hợp.

## 2. Redirect URI nằm ở đâu trong đăng nhập OIDC?

Trong authorization code flow, ứng dụng chuyển người dùng tới authorization endpoint và gửi `redirect_uri`. Sau khi xác thực và các kiểm tra liên quan, Keycloak trả trình duyệt về URI được chấp nhận, thường mang authorization code.

```mermaid
sequenceDiagram
    participant B as Trình duyệt
    participant APP as Ứng dụng
    participant KC as Keycloak
    B->>APP: Bắt đầu đăng nhập
    APP-->>B: Chuyển tới authorization endpoint, kèm redirect_uri
    B->>KC: Authorization request
    Note over KC: Kiểm tra client và redirect_uri được phép
    KC-->>B: Chuyển về callback hợp lệ kèm code
    B->>APP: Gọi callback
    APP->>KC: Đổi code lấy token theo flow
    Note over APP,KC: Kiểm tra redirect_uri và các ràng buộc của flow
```

Allowlist redirect URI trả lời câu hỏi: **kết quả authorization của client này được phép đưa tới địa chỉ nào?** Nó không cấp quyền truy cập một API và không chứng minh địa chỉ đó không có lỗ hổng.

Authorization code vẫn là dữ liệu nhạy cảm dù có thời hạn ngắn và các ràng buộc khi đổi token. Không dựa vào PKCE hoặc client secret để biện minh cho việc cho phép chuyển code tới đích không được kiểm soát.

## 3. Ưu tiên callback đầy đủ và cụ thể

Với ứng dụng production:

```text
https://learn.example.com/oidc/callback
```

là một địa chỉ dễ đánh giá hơn một cấu hình cho phép mọi đường dẫn hoặc nhiều hostname ngoài nhu cầu thực tế.

Một client có thể cần nhiều callback, nhưng mỗi mục cần có lý do và chủ sở hữu. Ví dụ:

```text
https://learn.example.com/oidc/callback
https://learn.example.com/mobile-web/oidc/callback
```

Nếu hai ứng dụng có ranh giới tin cậy, chủ sở hữu hoặc tập quyền khác nhau, cần cân nhắc client riêng thay vì tiếp tục thêm callback vào một client dùng chung.

### Những khác biệt cần giữ nguyên

Các URI sau có ý nghĩa khác nhau:

```text
https://learn.example.com/oidc/callback
http://learn.example.com/oidc/callback
https://learn.example.com:8443/oidc/callback
https://learn.example.com/oidc/callback-v2
https://preview.learn.example.com/oidc/callback
```

Scheme, hostname, port và path đều cần được đánh giá. Không tự coi hostname gần giống hoặc cùng domain gốc là cùng một nơi nhận kết quả.

Với web production, ưu tiên HTTPS. Ngoại lệ cho ứng dụng native hoặc môi trường phát triển cần được thiết kế riêng theo giao thức và khả năng được hỗ trợ, không trở thành lý do giữ HTTP và localhost trong client production.

### Không dựa vào chuỗi tiền tố hostname

Những địa chỉ như:

```text
https://learn.example.com.evil.invalid/oidc/callback
https://learn.example.com@evil.invalid/oidc/callback
```

không có cùng hostname với `learn.example.com`. Việc tìm chuỗi `learn.example.com` trong URL hoặc dùng so khớp tiền tố tùy ý không phải kiểm tra URI an toàn.

Hãy dùng cơ chế allowlist của Keycloak theo phiên bản hỗ trợ, kiểm thử hành vi thực tế và tránh tự thay nó bằng một đoạn kiểm tra chuỗi tại ứng dụng hoặc proxy.

## 4. Wildcard mở rộng phạm vi tin cậy như thế nào?

Một số phiên bản/cấu hình hỗ trợ những dạng mẫu nhất định; những dạng khác có thể bị từ chối. Không suy rằng mọi chuỗi chứa `*` đều hợp lệ hoặc có cùng ý nghĩa giữa các phiên bản.

Điều cần đánh giá là phạm vi địa chỉ mà mẫu thực sự cho phép. Một ý đồ cấu hình tương đương “mọi đường dẫn của ứng dụng” sẽ tin cả những route hiện tại lẫn route được thêm sau này. Một ý đồ tương đương “mọi subdomain” có thể mở rộng tới môi trường preview, hệ thống do đội khác quản lý hoặc subdomain không còn được kiểm soát đúng.

| Phạm vi cấu hình | Rủi ro cần đánh giá |
|---|---|
| Một callback đầy đủ | Tập đích nhỏ, dễ kiểm thử và kiểm kê |
| Nhiều callback cụ thể | Cần chủ sở hữu và vòng đời cho từng mục |
| Mọi path dưới một ứng dụng | Có thể bao gồm route redirect, nội dung do người dùng tạo hoặc chức năng tương lai |
| Nhiều subdomain | Có thể bao gồm host khác ranh giới tin cậy hoặc có rủi ro chiếm subdomain |
| Mọi URI hoặc mọi origin | Làm mất giới hạn có ý nghĩa của quan hệ client |

Nếu buộc phải dùng mẫu, phải biết chính xác mẫu được triển khai ra sao, ghi nhận lý do, kiểm thử cả trường hợp được phép và bị cấm, đồng thời có kế hoạch giảm phạm vi. Không chọn wildcard chỉ vì chưa biết callback thực tế của ứng dụng.

### Open redirect tại callback vẫn nguy hiểm

Giả sử Keycloak chỉ cho callback đúng của ứng dụng, nhưng ứng dụng nhận một tham số `next` rồi chuyển trình duyệt tới bất kỳ URL nào mà không kiểm tra. Ranh giới phía Keycloak không tự sửa lỗi này.

Ứng dụng cần:

- Xử lý code/token tại callback đúng cách.
- Kiểm tra state, nonce và PKCE theo flow/thư viện được sử dụng.
- Giới hạn đích quay về nội bộ theo quy tắc rõ ràng.
- Không chuyển code, token hoặc dữ liệu nhạy cảm sang một URL tiếp theo ngoài ý muốn.

Tương tự, không để một endpoint trung gian hợp lệ chuyển tiếp toàn bộ query string sang domain khác.

## 5. Web Origins là cấu hình CORS, không phải callback allowlist

Một origin của trình duyệt gồm scheme, hostname và port. Path không thuộc origin.

Ví dụ:

```text
https://learn.example.com
```

là origin, còn:

```text
https://learn.example.com/oidc/callback
```

là một URI đầy đủ và không phải cách biểu diễn origin để giải quyết cùng mục đích.

Các origin sau khác nhau:

```text
https://learn.example.com
http://learn.example.com
https://learn.example.com:8443
https://admin.learn.example.com
```

### CORS thực hiện điều gì?

Trình duyệt áp dụng CORS cho những request cross-origin thuộc phạm vi của cơ chế này. Server trả header tương ứng để trình duyệt quyết định JavaScript có được đọc response hay không và có thực hiện request sau preflight trong những trường hợp liên quan hay không.

CORS không phải một lớp xác thực người gọi tổng quát:

- Một chương trình ngoài trình duyệt không bị ràng buộc bởi chính sách CORS của trình duyệt.
- CORS không tự cấp role, scope hoặc audience.
- Một request không được JavaScript đọc response vẫn có thể có ý nghĩa bảo mật tùy kiểu request và endpoint.
- CORS không thay thế các biện pháp CSRF của flow/ứng dụng.

Vì vậy, Web Origins rộng không được xem là “không sao vì token vẫn cần secret”, và Web Origins hẹp không đủ để bảo vệ một API không kiểm tra quyền.

### Khi nào cần Web Origins?

Nếu ứng dụng chạy JavaScript trong trình duyệt và gọi những endpoint Keycloak có hỗ trợ CORS, origin ứng dụng có thể cần được cấu hình. Với một backend thực hiện token request từ máy chủ, Web Origins không phải cách để cấp quyền gọi token endpoint cho backend.

Đừng thêm origin chỉ vì một lệnh HTTP từ server thất bại. Hãy kiểm tra lỗi thực tế: xác thực client, grant, redirect URI, TLS, mạng hay CORS của trình duyệt.

### Giá trị đặc biệt và nguồn suy ra origin

Một số cấu hình Keycloak hỗ trợ giá trị đặc biệt để suy Web Origins từ các redirect URI, thường được biểu diễn bằng `+`. Cần kiểm tra hành vi của phiên bản đang dùng.

Nếu dùng cơ chế suy ra, mọi thay đổi redirect URI có thể kéo theo thay đổi phạm vi CORS. Đừng xem nó là một origin cụ thể hoặc một cơ chế tự bảo đảm phạm vi hẹp.

Giá trị wildcard cho Web Origins cần được tránh trong production khi không có lý do được đánh giá rõ. Cách nó tương tác với credential, header và endpoint còn phụ thuộc trình duyệt và cấu hình; không suy rằng chỉ một ký tự `*` có hành vi an toàn giống nhau trong mọi trường hợp.

## 6. Root URL, Home URL và Admin URL cần được kiểm kê

### Root URL

Root URL có thể được dùng làm cơ sở cho một số địa chỉ tương đối. Nếu nó thay đổi giữa môi trường, các URI được giải quyết từ cấu hình tương đối cũng có thể thay đổi.

Ví dụ về ý tưởng:

```text
Root URL:       https://learn.example.com
Callback path:  /oidc/callback
Effective URI:  https://learn.example.com/oidc/callback
```

Phải xác minh cách phiên bản đang chạy xử lý từng trường tương đối. Không chỉ xem giá trị gốc trong giao diện rồi bỏ qua URI thực tế sau khi được giải quyết.

Với những callback quan trọng, URL đầy đủ có thể giúp reviewer dễ nhìn thấy tập đích tin cậy. Nếu tổ chức dùng địa chỉ tương đối hoặc cơ chế cấu hình theo môi trường, cần có bước kiểm chứng kết quả cuối.

### Home URL

Địa chỉ trang chủ client nên trỏ tới trang mà tổ chức kiểm soát và thực sự sử dụng. Một Home URL đúng không chứng minh Valid Redirect URIs hoặc logout URI đúng.

Khi ứng dụng ngừng hoạt động hoặc đổi domain, cần cập nhật/xóa địa chỉ này cùng những trường liên quan, tránh giữ liên kết tới domain hết hạn hoặc đã chuyển chủ.

### Admin URL của client

Trường này liên quan tới một số cơ chế tích hợp/quản trị phản hồi cho client hỗ trợ. Nó không phải nơi đặt URL Admin Console của Keycloak.

Chỉ cấu hình khi tích hợp thực sự cần và đã hiểu giao thức liên quan. Vì có thể liên quan tới request phía máy chủ, phải đánh giá đích mạng, HTTPS và quyền kiểm soát domain, không điền tùy ý địa chỉ do người không được tin cậy cung cấp.

Một địa chỉ ít được dùng vẫn có thể trở thành đường gửi request ra ngoài sau khi tính năng hoặc thư viện tích hợp được bật. Không để các giá trị cũ không có chủ sở hữu.

## 7. Logout có tập địa chỉ riêng

Callback đăng nhập và đích sau logout phục vụ các thời điểm khác nhau. Tùy phiên bản/giao thức, Keycloak có cơ chế cấu hình Valid Post Logout Redirect URIs và các tùy chọn liên quan.

Ví dụ tập đích hẹp:

```text
https://learn.example.com/signed-out
```

Không mặc định phải cho phép mọi URL từng dùng để đăng nhập hoặc mọi đường dẫn trên ứng dụng làm đích logout.

Phân biệt:

| Địa chỉ | Ai gọi/đi tới? | Mục đích |
|---|---|---|
| Post logout redirect URI | Trình duyệt sau flow logout | Quay về trang đã được phép |
| Frontchannel logout URL | Trình duyệt theo cơ chế frontchannel logout | Thông báo hoặc xử lý đăng xuất tại client |
| Backchannel logout URL | Server theo cơ chế backchannel logout | Nhận thông báo logout theo giao thức |

Backchannel logout endpoint cần kiểm tra thông báo đúng giao thức, chữ ký và các claim liên quan. Chỉ có một URL hẹp không thay thế việc xác thực nội dung thông báo.

Không dùng một open redirect làm trang `signed-out`. Dù không còn authorization code, nó vẫn có thể gây nhầm lẫn, phishing hoặc làm sai kỳ vọng về nơi người dùng được đưa tới.

## 8. Tách môi trường và ranh giới ứng dụng

Một client production không nên chứa một danh sách tích lũy mọi domain từng dùng trong phát triển:

```text
localhost
máy cá nhân của lập trình viên
preview theo từng nhánh
staging
production
```

Mỗi mục mở rộng tập nơi có thể nhận kết quả cho cùng client. Những môi trường ít được bảo vệ hơn có thể trở thành đường tấn công vào quan hệ tin cậy của production.

Ưu tiên client/môi trường được phân tách theo kiến trúc và yêu cầu của tổ chức. Việc tách client cũng cần đi cùng issuer, quyền, scope và dữ liệu phù hợp; chỉ đổi tên client mà vẫn dùng mọi credential và domain chung chưa tạo được phân tách đầy đủ.

### Preview deployment

Nếu cần môi trường preview, quy trình cấp phát nên tạo cấu hình phù hợp với môi trường đó và có vòng đời dọn dẹp. Không giải quyết mọi preview bằng một wildcard rộng trong client production.

Khi preview bị xóa, callback, origin, logout URL và credential liên quan phải được thu hồi theo quy trình. Domain đã biến mất khỏi DNS không làm Keycloak tự xóa mục allowlist.

### Domain nhiều tenant

Nếu mỗi tenant có hostname riêng, phải xác định ai kiểm soát từng domain, cách xác minh sở hữu và cách gỡ khi tenant ngừng sử dụng. Không cho một tenant tự đăng ký callback của tenant khác hoặc domain ngoài quyền kiểm soát.

Nếu nhiều tenant dùng chung client, cần phân tích hệ quả về role, scope, session và khả năng một đích bị xâm phạm ảnh hưởng tới các tenant còn lại. Client riêng theo tenant hoặc nhóm ranh giới tin cậy là một lựa chọn cần đánh giá, không phải một giá trị wildcard thay thế cho thiết kế.

## 9. Ứng dụng trình duyệt và native cần cách xử lý phù hợp

### 9.1. Ứng dụng chạy trong trình duyệt

Một client public không thể bảo vệ client secret chỉ bằng cách nhúng nó vào JavaScript. Cần dùng flow phù hợp, thường có PKCE theo thiết kế và khả năng hỗ trợ.

Redirect URI và Web Origins vẫn cần hẹp. PKCE không phải lý do chấp nhận một callback ngoài quyền kiểm soát hoặc origin tùy ý.

Nếu kiến trúc dùng backend xử lý OIDC rồi cung cấp session cho trình duyệt, origin của frontend và callback của backend có thể khác nhau. Không đưa cả hai vào mọi trường theo thói quen; xác định ai gọi endpoint nào.

### 9.2. Ứng dụng native

Ứng dụng native có thể dùng app link/universal link hoặc URI scheme theo nền tảng. Một số flow dùng loopback redirect với port được chọn lúc chạy theo yêu cầu giao thức và khả năng của server.

Những ngoại lệ này cần được cấu hình riêng cho đúng loại client, kèm PKCE và các ràng buộc phù hợp. Không chuyển một ngoại lệ loopback thành việc cho phép HTTP tùy ý trên Internet hoặc wildcard hostname trong client web production.

Với custom URI scheme, đánh giá khả năng nhiều ứng dụng đăng ký cùng scheme trên thiết bị. Allowlist phía Keycloak là một phần của thiết kế, còn nền tảng nhận callback và PKCE là những phần khác.

## 10. Ví dụ cấu hình mục tiêu

Một nền tảng học tập có ứng dụng web phía máy chủ tại `learn.example.com`. Backend xử lý OIDC; trình duyệt không trực tiếp gọi token endpoint Keycloak.

Bản cấu hình mục tiêu ở mức thiết kế:

| Nhóm | Giá trị/ý định |
|---|---|
| Client ID | `learning-web` |
| Client authentication | Phù hợp confidential client và phương thức đã chọn |
| Root/Home URL | `https://learn.example.com` nếu cần sử dụng |
| Valid Redirect URIs | `https://learn.example.com/oidc/callback` |
| Web Origins | Chỉ cấu hình origin thật sự cần cho tương tác CORS; không thêm chỉ vì backend gọi token endpoint |
| Post logout redirect | `https://learn.example.com/signed-out` |
| Logout notification endpoint | Chỉ bật/cấu hình khi ứng dụng triển khai đúng cơ chế tương ứng |
| Địa chỉ phát triển | Không có trong client production |

Một ứng dụng chạy trong trình duyệt ở `https://practice.example.com` cần client khác theo kiến trúc được chọn, callback riêng và Web Origins cụ thể khi tương tác CORS yêu cầu. Không tái sử dụng secret của web backend cho ứng dụng đó.

Các giá trị trên không phải một file import đầy đủ. Flow, PKCE, scope, mapper, session và quyền vẫn cần cấu hình theo nhu cầu thực tế.

## 11. Quy trình rà soát và thu hẹp cấu hình đang tồn tại

### Bước 1: Kiểm kê địa chỉ hiệu lực

Thu thập các trường liên quan của đúng client, bao gồm địa chỉ tương đối sau khi giải quyết với Root URL. Gắn mỗi mục với môi trường, chủ sở hữu và lý do cần dùng.

Không đưa client secret hoặc token vào tài liệu rà soát. Các URL có thể cũng tiết lộ topology nội bộ nên tài liệu vẫn cần quyền truy cập phù hợp.

### Bước 2: Xác định lưu lượng thực tế

Đối chiếu cấu hình ứng dụng và log ở mức đủ dùng để biết callback/origin nào còn được sử dụng. Một mục không xuất hiện trong vài giờ log chưa chắc đã không dùng, vì có ứng dụng ít hoạt động hoặc flow khôi phục hiếm gặp.

Ngược lại, “đã dùng trong quá khứ” không phải lý do giữ một domain đã hết quyền kiểm soát.

### Bước 3: Tạo tập allowlist hẹp

Ưu tiên URL đầy đủ, HTTPS cho web production và origin đúng scheme/host/port. Loại bỏ localhost, domain cũ, preview hết hạn và mục không có chủ sở hữu.

Nếu thay một wildcard bằng nhiều mục cụ thể, xác định đủ tập hợp cần thiết trước khi thay đổi để tránh gián đoạn không cần thiết.

### Bước 4: Kiểm thử đúng flow

Thử đăng nhập mới, refresh nếu có, logout, liên kết tài khoản và những đường callback đang sử dụng. Với CORS, dùng trình duyệt hoặc công cụ có thể quan sát rõ preflight/response header; một lệnh HTTP từ server không mô phỏng đầy đủ quyết định của trình duyệt.

### Bước 5: Áp dụng và theo dõi

Triển khai cấu hình theo quy trình thay đổi, theo dõi lỗi redirect URI, CORS, callback và logout. Giữ phương án khắc phục có mục tiêu, tránh rollback bằng cách mở `*` cho mọi nhóm địa chỉ.

### Bước 6: Duy trì vòng đời

Thêm kiểm tra cấu hình khi tạo client, đổi domain hoặc kết thúc ứng dụng. Quyền sửa client cũng cần được giới hạn vì người sửa allowlist có thể thay đổi nơi nhận kết quả đăng nhập.

## 12. Bộ kiểm thử được phép và bị cấm

Một bảng kiểm thử có thể bắt đầu như sau:

| Tình huống | Kết quả mong đợi |
|---|---|
| Callback production đã đăng ký chính xác | Authorization flow hợp lệ tiếp tục |
| Callback cùng hostname nhưng path ngoài tập đã chọn | Bị từ chối theo chính sách hẹp |
| Hostname có hậu tố đánh lừa | Bị từ chối |
| HTTP thay cho HTTPS của callback web production | Bị từ chối nếu không được đăng ký có chủ đích |
| Port ngoài tập đã chọn | Bị từ chối |
| Callback localhost của developer dùng client production | Bị từ chối |
| Origin trình duyệt được phép gọi endpoint hỗ trợ CORS | Nhận phản hồi CORS đúng theo cấu hình/giao thức |
| Origin ngoài tập được phép | Không được cấp khả năng đọc response cross-origin ngoài chính sách |
| Backend gọi token endpoint với client authentication đúng | Không phụ thuộc việc thêm origin backend vào Web Origins |
| Post logout redirect ngoài allowlist | Không được dùng làm đích quay về |
| Callback hợp lệ có tham số đích nội bộ | Ứng dụng chỉ cho phép đích nội bộ đã chọn, không open redirect |
| Domain preview đã thu hồi | Không còn được chấp nhận bởi cấu hình production |

Khi một trường hợp bị từ chối, xác định đúng tầng và lý do. Lỗi mạng, flow sai hoặc client authentication thất bại không tự chứng minh redirect URI đã được kiểm tra đúng.

### Kiểm tra CORS không dựa vào mã HTTP đơn thuần

Một response có thể trả `200` nhưng trình duyệt không cho JavaScript đọc vì thiếu header CORS thích hợp. Ngược lại, một preflight được chấp nhận không chứng minh người gọi có token hoặc quyền thực hiện hành động.

Cần quan sát `Origin`, preflight nếu có, các response header liên quan và hành vi thực tế trong trình duyệt. Không đổi server sang origin tùy ý chỉ để loại một thông báo lỗi trên console.

## 13. Khi lỗi tích hợp xuất hiện

### Keycloak báo redirect URI không hợp lệ

So sánh `redirect_uri` mà ứng dụng thật sự gửi với allowlist hiệu lực. Kiểm tra scheme, host, port, prefix, path, tham số và URL encoding theo hành vi của phiên bản/giao thức.

Một reverse proxy cấu hình sai có thể khiến ứng dụng tự dựng callback bằng hostname nội bộ hoặc HTTP. Sửa nguồn dựng URL thay vì mở rộng allowlist để tin cả địa chỉ sai.

### Trình duyệt báo CORS

Xác định request tới Keycloak hay API nghiệp vụ. Web Origins của Keycloak không tự cấu hình CORS cho API của ứng dụng.

Kiểm tra origin thật sự của trang, endpoint, phương thức và response/preflight. Nếu request phát sinh do kiến trúc sai hoặc credential bị đặt trong frontend, giải quyết thiết kế đó trước khi thêm origin.

### Đăng nhập đúng nhưng logout không quay lại

Kiểm tra post logout redirect, tham số và các điều kiện của logout flow. Không thêm đích logout vào callback đăng nhập rồi giả định mọi cơ chế dùng chung một allowlist.

### Chỉ một môi trường hoạt động

Kiểm tra client/realm/issuer, Root URL, callback được sinh ra sau proxy và các giá trị cấu hình theo môi trường. Không dùng chung một danh sách địa chỉ rộng để che việc staging và production đang lẫn cấu hình.

### Domain đã đổi nhưng vẫn có truy cập tới domain cũ

Rà soát toàn bộ trường URL, không chỉ Valid Redirect URIs: Home URL, origin, logout endpoint, cấu hình ứng dụng và cache/đường liên kết liên quan. Đồng thời kiểm tra quyền sở hữu domain cũ còn được duy trì phù hợp không.

## 14. Phạm vi SAML cần đánh giá riêng

Với client SAML, ACS, binding, recipient, audience và các endpoint logout là những khái niệm cần cấu hình theo giao thức đó. Không sao chép nguyên danh sách OIDC Redirect URIs hoặc Web Origins rồi suy rằng SAML đã được giới hạn đúng.

Nguyên tắc chung vẫn là xác định đúng bên nhận, URL cụ thể, quyền kiểm soát domain, chữ ký và các ràng buộc giao thức. Cấu hình cho phép một đích quá rộng vẫn mở rộng miền tin cậy dù tên trường khác OIDC.

## 15. Tiêu chí hoàn thành

Một client được giới hạn địa chỉ phù hợp cần có bằng chứng rằng:

- Mỗi redirect URI có mục đích rõ, thuộc quyền kiểm soát phù hợp và được kiểm thử.
- Web Origins chỉ chứa phạm vi cần cho CORS thực tế, không được dùng thay cho xác thực hoặc quyền.
- Root/Home/Admin URL và các logout URL đã được rà soát riêng.
- Production không tích lũy địa chỉ phát triển, preview hoặc domain hết quyền kiểm soát.
- Ứng dụng không biến callback hợp lệ thành open redirect.
- Các flow cần thiết vẫn hoạt động sau khi thu hẹp allowlist.
- Các URL đánh lừa, sai scheme/port/path và đích ngoài phạm vi bị xử lý đúng.
- Quyền sửa client và vòng đời thu hồi địa chỉ được quản lý.

Giới hạn địa chỉ client là giới hạn nơi mà một quan hệ tin cậy có thể dẫn tới. Một cấu hình tốt làm cho từng đích được phép trở nên cụ thể, có chủ sở hữu và có thể kiểm chứng bằng hành vi của hệ thống.