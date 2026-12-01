# Luồng đăng nhập qua redirect và callback

## 1. Vì sao ứng dụng phải chuyển hướng người dùng?

Khi dùng Keycloak làm nền tảng danh tính tập trung, ứng dụng giao việc xác thực cho một hệ thống chuyên trách. Ứng dụng cần biết người dùng là ai và có được phép tiếp tục hay không; Keycloak chịu trách nhiệm thực hiện quy trình đăng nhập, MFA, liên kết nhà cung cấp danh tính và quản lý phiên SSO.

Với luồng đăng nhập trên trình duyệt, ứng dụng thường không tự thu mật khẩu rồi gửi sang Keycloak. Thay vào đó, ứng dụng chuyển trình duyệt đến Keycloak. Sau khi hoàn thành xác thực hoặc khi có kết quả lỗi, Keycloak trả trình duyệt về một địa chỉ của ứng dụng gọi là **redirect URI** hoặc **callback URL**.

Điểm dễ hiểu sai là xem callback như một thông báo trực tiếp từ máy chủ Keycloak. Trong luồng redirect thông thường, **trình duyệt là bên gửi yêu cầu đến callback** sau khi nhận lệnh chuyển hướng. Vì vậy, mọi tham số trên callback phải được kiểm tra như dữ liệu đầu vào chưa đáng tin. Việc URL callback có `code` không chứng minh người dùng đã được xác thực hợp lệ.

Bài học sử dụng OpenID Connect, gọi tắt là OIDC, với Authorization Code Flow kết hợp PKCE làm luồng chính. Các nguyên tắc áp dụng cho ứng dụng web, ứng dụng có backend phục vụ giao diện, SPA và hệ thống nhiều tenant, không phụ thuộc ngôn ngữ hay framework.

## 2. Các thành phần và ranh giới tin cậy

Giả sử một nền tảng học tập có các địa chỉ sau:

| Thành phần | Ví dụ | Trách nhiệm |
|---|---|---|
| Ứng dụng | `https://learn.example.vn` | Phục vụ nội dung và quyết định quyền truy cập |
| Callback | `https://learn.example.vn/auth/callback` | Tiếp nhận kết quả đăng nhập và hoàn thành giao dịch |
| Keycloak realm | `https://sso.example.vn/realms/learning` | Phát hành danh tính cho các client thuộc realm |
| OIDC client | `learning-web` | Đại diện cho ứng dụng trong cấu hình Keycloak |
| Trình duyệt | Thiết bị của người học | Đi qua các trang, mang cookie và thực hiện redirect |

Đường dẫn realm ở trên là ví dụ cho một cách công bố Keycloak thông dụng; hệ thống thực tế có thể dùng đường dẫn gốc khác. Ứng dụng phải dùng issuer đã được cấu hình và metadata OIDC tương ứng, thay vì tự suy đoán địa chỉ từ tham số do trình duyệt cung cấp.

Một realm có thể chứa nhiều client. Mỗi client có cấu hình riêng về redirect URI, phương thức xác thực client, phạm vi truy cập và luồng cho phép. `client_id` là định danh công khai của client, không phải mật khẩu.

Luồng có hai loại trao đổi:

- **Front-channel:** đi qua trình duyệt, chẳng hạn yêu cầu đến authorization endpoint và redirect về callback. URL có thể xuất hiện trong lịch sử, log proxy hoặc công cụ theo dõi.
- **Back-channel:** ứng dụng hoặc thành phần xử lý OIDC trao đổi trực tiếp với token endpoint. Với ứng dụng web có backend, đây là kết nối từ backend đến Keycloak.

Trong SPA, đoạn mã chạy trong trình duyệt có thể tự gọi token endpoint. Đây vẫn là trao đổi token trực tiếp, nhưng không có một backend riêng để giữ bí mật. Không được suy luận rằng mọi trao đổi với token endpoint đều diễn ra trên máy chủ ứng dụng.

## 3. Toàn bộ vòng đi và về

```mermaid
sequenceDiagram
    autonumber
    actor U as Người học
    participant B as Trình duyệt
    participant A as Ứng dụng / backend
    participant K as Keycloak
    U->>B: Mở bài học cần đăng nhập
    B->>A: GET /courses/42
    A->>A: Tạo giao dịch state, nonce, PKCE
    A-->>B: Redirect đến authorization endpoint
    B->>K: Yêu cầu đăng nhập OIDC
    K->>K: Kiểm tra phiên SSO và thực hiện xác thực cần thiết
    K-->>B: Redirect callback?code=...&state=...
    B->>A: GET /auth/callback?code=...&state=...
    A->>A: Đối chiếu giao dịch và state
    A->>K: Đổi code, gửi code_verifier
    K-->>A: ID token, access token và có thể refresh token
    A->>A: Kiểm tra token và thiết lập phiên ứng dụng
    A-->>B: Set-Cookie phiên; redirect đến trang đích
    B->>A: GET /courses/42 kèm cookie phiên ứng dụng
    A-->>B: Trả nội dung được phép truy cập
```

Sơ đồ minh họa ứng dụng web có backend. Trong mô hình này, trình duyệt đi qua Keycloak nhưng token có thể được giữ hoàn toàn ở backend. Trình duyệt chỉ cần cookie phiên của ứng dụng.

Các bước không nhất thiết đều xuất hiện dưới dạng màn hình. Nếu Keycloak đã có phiên SSO phù hợp, người dùng có thể quay lại ứng dụng mà không nhập lại mật khẩu. Ngược lại, Keycloak có thể yêu cầu MFA, cập nhật thông tin bắt buộc hoặc đăng nhập qua một nhà cung cấp danh tính khác trước khi trả kết quả.

## 4. Bước khởi tạo: tạo một giao dịch đăng nhập

Khi chưa có phiên ứng dụng hợp lệ, ứng dụng tạo một giao dịch ngắn hạn trước khi redirect. Giao dịch phải gắn với trình duyệt đang bắt đầu đăng nhập và có thời hạn đủ ngắn để giảm nguy cơ phát lại.

Một bản ghi khái niệm có thể có cấu trúc:

```text
LoginTransaction {
  state: giá trị ngẫu nhiên khó đoán,
  nonce: giá trị ngẫu nhiên độc lập,
  code_verifier: bí mật ngắn hạn dùng cho PKCE,
  redirect_uri: https://learn.example.vn/auth/callback,
  expected_issuer: https://sso.example.vn/realms/learning,
  expected_client_id: learning-web,
  return_path: /courses/42,
  created_at: thời điểm tạo,
  expires_at: thời điểm hết hạn,
  consumed: false
}
```

Ở backend, bản ghi thường nằm trong kho phiên hoặc kho giao dịch phía máy chủ. Trình duyệt giữ một cookie tương quan hoặc định danh phiên để backend tìm lại đúng giao dịch. Nếu dùng một cookie chứa dữ liệu giao dịch, phải bảo vệ tính toàn vẹn và tính bí mật phù hợp với nội dung; không đưa `code_verifier` vào dữ liệu mà bên ngoài đọc được.

### Ba giá trị khác nhau: state, nonce và PKCE

| Giá trị | Liên kết điều gì? | Kiểm tra ở đâu? |
|---|---|---|
| `state` | Yêu cầu khởi tạo với callback và ngữ cảnh trình duyệt | Ứng dụng đối chiếu khi nhận callback |
| `nonce` | Yêu cầu OIDC với ID token được phát hành | Ứng dụng so sánh claim `nonce` trong ID token khi đã gửi nonce |
| PKCE | Yêu cầu xin code với bên được phép đổi code | Keycloak kiểm tra `code_verifier` tại token endpoint |

`state` giúp chống giả mạo giao dịch đăng nhập, bao gồm login CSRF, nhưng chỉ có tác dụng khi được kiểm tra cùng ngữ cảnh đã khởi tạo. Nhận một chuỗi `state` bất kỳ rồi tin rằng nó an toàn là không đủ.

`nonce` không thay cho `state`. PKCE cũng không loại bỏ nhu cầu quản lý giao dịch callback. Các cơ chế này giải quyết những liên kết khác nhau; ứng dụng nên dùng thư viện OIDC đáng tin cậy để thực hiện thay vì tự ghép một phần giao thức.

Với PKCE dùng phương thức `S256`:

```text
code_challenge = BASE64URL(SHA256(ASCII(code_verifier)))
```

`code_verifier` được tạo ngẫu nhiên theo yêu cầu của PKCE, giữ ở bên xử lý giao dịch và chỉ gửi khi đổi code. Authorization request mang `code_challenge`, không mang `code_verifier`. Khi dùng Base64URL cho PKCE, không thêm phần đệm `=`.

### Giữ trang đích ở đâu?

Trang đích sau đăng nhập nên được lưu trong giao dịch dưới dạng đường dẫn nội bộ đã kiểm tra, chẳng hạn `/courses/42`. Không dùng một tham số như `returnUrl=https://unknown.example` rồi redirect vô điều kiện sau khi đăng nhập. Điều đó biến ứng dụng thành điểm open redirect và có thể hỗ trợ lừa đảo.

Có thể dùng `state` như một khóa tra cứu giao dịch. Nếu cần đưa ngữ cảnh vào chính `state`, phải bảo vệ chống sửa đổi, quản lý hạn dùng và ràng buộc với trình duyệt; ký dữ liệu không tự động cung cấp tính bí mật hoặc ngăn phát lại.

## 5. Bước redirect đến authorization endpoint

Ứng dụng lấy authorization endpoint từ metadata OIDC của issuer tin cậy. Một yêu cầu minh họa, đã xuống dòng để dễ đọc:

```http
GET /realms/learning/protocol/openid-connect/auth
    ?client_id=learning-web
    &response_type=code
    &scope=openid%20profile
    &redirect_uri=https%3A%2F%2Flearn.example.vn%2Fauth%2Fcallback
    &state=RANDOM_STATE
    &nonce=RANDOM_NONCE
    &code_challenge=PKCE_CHALLENGE
    &code_challenge_method=S256
Host: sso.example.vn
```

Trong HTTP thực tế, request target nằm trên một dòng và các giá trị được URL-encode đúng cách.

Các tham số có ý nghĩa trực tiếp với thiết kế luồng:

- `response_type=code` yêu cầu authorization code.
- `scope` chứa `openid` để yêu cầu đăng nhập theo OIDC. Các scope bổ sung phải phục vụ nhu cầu dữ liệu cụ thể.
- `redirect_uri` cho biết nơi nhận kết quả, đồng thời phải phù hợp với cấu hình redirect URI được phép của client.
- `state`, `nonce` và các tham số PKCE được tạo cho từng giao dịch.
- `client_id` giúp Keycloak chọn đúng client và áp dụng chính sách tương ứng.

Không đưa client secret vào authorization URL. Trình duyệt không phải nơi giữ client secret, kể cả khi ứng dụng chỉ phục vụ người dùng nội bộ.

### Redirect URI và Web Origins là hai cấu hình khác nhau

Redirect URI được phép quyết định Keycloak có được trả kết quả về một địa chỉ hay không. Cấu hình Web Origins/CORS quyết định nguồn trình duyệt nào có thể đọc một số phản hồi của Keycloak khi gọi bằng JavaScript. Thêm một origin vào CORS không tự hợp lệ hóa callback; thêm callback không tự giải quyết CORS cho SPA.

Trong môi trường vận hành, ưu tiên danh sách callback cụ thể. Tránh wildcard rộng và không trộn callback phát triển với callback vận hành khi không có lý do rõ ràng. Phải xét đủ scheme, hostname, port, path và các quy tắc đối sánh được hệ thống hỗ trợ; đừng dựa vào giả định rằng mọi biến thể URL đều tương đương.

`https://learn.example.vn/auth/callback` và `http://learn.example.vn/auth/callback` không phải cùng một đích bảo mật. Tương tự, hostname nội bộ của container không thể thay cho hostname công khai mà trình duyệt sử dụng.

## 6. Keycloak xử lý đăng nhập và phiên SSO

Khi nhận authorization request hợp lệ, Keycloak xác định realm, client và authentication flow cần thực hiện. Các khả năng thường gặp gồm:

1. Chưa có phiên SSO: hiển thị trang đăng nhập hoặc chuyển đến nhà cung cấp danh tính đã chọn.
2. Có phiên SSO đáp ứng yêu cầu: tiếp tục mà không cần nhập lại thông tin xác thực.
3. Có phiên nhưng cần mức xác thực bổ sung: thực hiện MFA hoặc các bước cần thiết theo cấu hình.
4. Tài khoản có required action: yêu cầu hoàn thành thao tác trước khi kết thúc đăng nhập.
5. Người dùng hủy hoặc không đáp ứng chính sách: trả lỗi theo giao thức khi có thể trả về callback an toàn.

Yêu cầu đăng nhập im lặng với `prompt=none` không có nghĩa luôn thành công. Nếu không có phiên phù hợp hoặc cần tương tác, ứng dụng phải xử lý lỗi tương ứng. Các biện pháp chống theo dõi của trình duyệt và hạn chế cookie trong iframe cũng ảnh hưởng các cách kiểm tra SSO nền; không nên thiết kế luồng cốt lõi dựa hoàn toàn vào cookie bên thứ ba.

Nếu client cần người dùng xác thực lại, các tham số như `prompt` hoặc `max_age` phải được dùng theo chính sách và khả năng của thư viện. Việc giao diện không hiện màn hình mật khẩu không phải bằng chứng rằng Keycloak bỏ qua xác thực; có thể người dùng đang tái sử dụng phiên SSO hợp lệ.

### Khi Keycloak liên kết một nhà cung cấp danh tính khác

Luồng có thể mở rộng thành:

```text
Ứng dụng → Keycloak → Nhà cung cấp danh tính → Keycloak → Ứng dụng
```

Khi đó có ít nhất hai callback với trách nhiệm khác nhau:

- Callback của nhà cung cấp danh tính trả về Keycloak để Keycloak hoàn tất bước identity brokering.
- Callback của client trả về ứng dụng để ứng dụng hoàn tất giao dịch OIDC với Keycloak.

Ứng dụng vẫn kiểm tra issuer là Keycloak realm mà nó đã tin cậy. Không lấy authorization code của nhà cung cấp phía trên để đổi trực tiếp tại Keycloak, và không cấu hình callback của ứng dụng vào chỗ callback dành cho identity broker.

## 7. Callback: điểm bắt đầu xác minh kết quả

Sau khi xác thực thành công, Keycloak hướng trình duyệt đến callback, ví dụ:

```http
HTTP/1.1 302 Found
Location: https://learn.example.vn/auth/callback?code=ONE_TIME_CODE&state=RANDOM_STATE
```

Sau đó trình duyệt thực hiện yêu cầu đến ứng dụng. Authorization code là một thông tin nhạy cảm, dùng ngắn hạn và một lần. Nó không phải access token và không được đưa vào `Authorization: Bearer` để gọi API.

Một callback tốt thực hiện các kiểm tra theo thứ tự rõ ràng:

1. Đọc và chuẩn hóa đầu vào theo giao thức; từ chối cấu trúc mơ hồ, thiếu thông tin bắt buộc hoặc kết quả không phù hợp.
2. Tìm giao dịch đăng nhập dựa trên cơ chế tương quan đã thiết kế.
3. Kiểm tra giao dịch chưa hết hạn, chưa được dùng và thuộc ngữ cảnh trình duyệt đang xử lý.
4. Đối chiếu `state` với giá trị đã lưu bằng cơ chế so sánh thích hợp của thư viện.
5. Xử lý kết quả lỗi nếu có. Chỉ tiếp tục trao đổi token khi callback biểu diễn kết quả thành công hợp lệ.
6. Dùng issuer, client, redirect URI và PKCE verifier từ giao dịch đã lưu để đổi code.
7. Xác minh token trước khi thiết lập phiên đăng nhập của ứng dụng.

Callback lỗi cũng cần được tương quan với một yêu cầu đã khởi tạo; không vì có `error` mà bỏ qua toàn bộ kiểm tra trạng thái. Với yêu cầu không có giao dịch hợp lệ, ứng dụng hiển thị kết quả an toàn và cho phép bắt đầu lại đăng nhập, thay vì tự chấp nhận danh tính hoặc tạo vòng redirect vô hạn.

Không nhận `issuer`, `token_endpoint`, `client_id` hoặc `redirect_uri` tùy ý từ query của callback rồi dùng trực tiếp. Trong hệ thống hỗ trợ nhiều realm hay nhiều nhà cung cấp, lựa chọn tin cậy đã được lưu khi khởi tạo phải quyết định nơi đổi code và nơi xác minh token. Nếu phản hồi có tham số issuer được hỗ trợ, thư viện cũng cần kiểm tra nó với issuer dự kiến.

### Ngăn phát lại và xử lý callback đồng thời

Một giao dịch phải có cơ chế tiêu thụ một lần hoặc chuyển trạng thái nguyên tử để hai yêu cầu callback không đồng thời dùng cùng bản ghi. Nếu người dùng bấm tải lại callback hoặc mở cùng URL ở tab khác, ứng dụng không được coi đó là một lần đăng nhập mới.

Không nên tự động đổi lại cùng một code khi gặp timeout chưa rõ kết quả. Token endpoint có thể đã tiêu thụ code dù ứng dụng chưa nhận được phản hồi. Nếu không thể khôi phục giao dịch theo cơ chế đã thiết kế, đưa người dùng đến trang bắt đầu lại là hành vi an toàn và dễ hiểu hơn việc lặp trao đổi code không giới hạn.

## 8. Đổi code và xác minh token

Với client có backend, backend gửi yêu cầu HTTPS trực tiếp đến token endpoint:

```http
POST /realms/learning/protocol/openid-connect/token HTTP/1.1
Host: sso.example.vn
Content-Type: application/x-www-form-urlencoded

 grant_type=authorization_code
 &client_id=learning-web
 &code=ONE_TIME_CODE
 &redirect_uri=https%3A%2F%2Flearn.example.vn%2Fauth%2Fcallback
 &code_verifier=ORIGINAL_PKCE_VERIFIER
```

Phần body ở trên được trình bày nhiều dòng để dễ đọc; body form thực tế phải được mã hóa đúng. Với client có khả năng giữ bí mật, yêu cầu còn phải sử dụng phương thức xác thực client đã cấu hình, chẳng hạn HTTP Basic cho client secret hoặc một phương thức xác thực phù hợp khác. Không hiểu ví dụ rút gọn là cho phép bỏ xác thực của confidential client.

Một public client như SPA không có bí mật có thể giữ an toàn trong mã nguồn phân phối tới trình duyệt. Nó dùng cấu hình public client phù hợp và PKCE; nhúng client secret vào JavaScript không biến nó thành confidential client. Với confidential client, PKCE bổ sung ràng buộc cho giao dịch và không thay thế phương thức xác thực client.

Keycloak kiểm tra các ràng buộc như code còn hiệu lực, chưa dùng, thuộc đúng client, redirect URI phù hợp và PKCE verifier khớp. Một code lấy từ client hoặc giao dịch khác phải bị từ chối.

### Phân biệt các loại token

| Kết quả | Vai trò | Không nên dùng để làm gì |
|---|---|---|
| ID token | Cung cấp kết quả xác thực OIDC cho client | Thay access token khi gọi API |
| Access token | Truy cập tài nguyên theo audience và quyền được cấp | Làm bằng chứng đăng nhập chỉ bằng cách giải mã payload |
| Refresh token, nếu được cấp | Xin token mới theo chính sách phiên | Đưa vào URL hoặc lưu trong log |

Nhận một chuỗi có hình dạng JWT chưa đủ. Đối với ID token, thư viện OIDC cần kiểm tra ít nhất chữ ký với khóa tin cậy, thuật toán được phép, issuer, audience/client, hạn dùng và các yêu cầu liên quan. Khi có nhiều audience hoặc có claim `azp`, cần áp dụng quy tắc OIDC tương ứng. Nếu đã gửi nonce, claim nonce phải khớp. Nếu yêu cầu độ mới của xác thực bằng `max_age`, kết quả cũng phải được kiểm tra phù hợp, bao gồm thông tin thời điểm xác thực khi giao thức yêu cầu.

Ứng dụng nên lấy metadata và bộ khóa công khai từ issuer đã cấu hình. Không tin một URL khóa do token tự đưa vào để lựa chọn tùy ý nơi tải khóa. Bộ nhớ đệm khóa phải hỗ trợ việc thay khóa; kiểm tra token không có nghĩa là dùng cố định mãi một khóa đã chép tay.

Với access token, API nhận token phải tự kiểm tra điều kiện chấp nhận của tài nguyên đó, bao gồm audience và các quyền cần thiết. Việc ứng dụng web vừa đăng nhập thành công không tự chứng minh rằng mọi API đều phải chấp nhận token của nó.

## 9. Tạo phiên ứng dụng và dọn sạch URL

Chỉ sau khi hoàn thành kiểm tra, backend mới tạo hoặc nâng cấp phiên ứng dụng. Nếu tái sử dụng cơ chế phiên trước đăng nhập, cần đổi định danh phiên ở ranh giới xác thực để giảm nguy cơ session fixation.

Một phản hồi minh họa:

```http
HTTP/1.1 303 See Other
Set-Cookie: app_session=OPAQUE_SESSION_ID; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
Location: /courses/42
```

`app_session` nên là một định danh khó đoán. Trong mô hình backend quản lý phiên, cookie không cần chứa access token hay refresh token. Backend lưu thông tin cần thiết ở kho phù hợp và dùng token khi gọi tài nguyên thay mặt người dùng.

Redirect ngay sang một URL sạch giúp giảm thời gian code và state nằm trên thanh địa chỉ, tránh việc tải lại callback vô tình phát lại code. Callback không nên tải script phân tích, ảnh quảng cáo hoặc tài nguyên bên thứ ba trước khi xử lý xong. Chính sách referrer phù hợp và việc che dữ liệu ở log giúp giảm rò rỉ tham số đăng nhập; `Cache-Control: no-store` không tự xóa mọi bản ghi URL ở proxy hoặc lịch sử đã phát sinh.

### Có hai miền phiên khác nhau

| Phiên | Nơi quản lý | Ý nghĩa |
|---|---|---|
| Phiên SSO của Keycloak | Keycloak và cookie tại miền Keycloak | Cho phép nhận diện người dùng khi quay lại Keycloak |
| Phiên ứng dụng | Ứng dụng và cookie tại miền ứng dụng | Cho phép truy cập ứng dụng sau khi callback hoàn tất |

Keycloak không đặt cookie phiên nội bộ thay cho ứng dụng ở một miền không thuộc quyền của nó. Ứng dụng cũng không cần đọc cookie SSO của Keycloak để biết người dùng đã đăng nhập; nó hoàn tất giao thức OIDC rồi tạo phiên riêng.

Người dùng có thể còn phiên SSO nhưng phiên ứng dụng đã hết hạn. Khi ứng dụng bắt đầu đăng nhập lại, Keycloak có thể trả kết quả rất nhanh. Ngược lại, nếu phiên SSO kết thúc, ứng dụng phải áp dụng chính sách phiên, làm mới token và đăng xuất đã thiết kế; không giả định rằng việc xóa một cookie lập tức xóa mọi phiên liên quan.

Đăng nhập cũng không đồng nghĩa với được phép đọc mọi dữ liệu. Ứng dụng và API vẫn phải kiểm tra role, group, scope hoặc các thuộc tính cần thiết theo mô hình phân quyền. Người dùng đăng nhập thành công nhưng thiếu quyền nên nhận kết quả từ chối phù hợp, tránh bị đưa trở lại vòng đăng nhập.

## 10. Cookie, SameSite và những lỗi khó thấy

Callback chỉ được xác minh khi ứng dụng còn tìm được giao dịch ban đầu. Một nguyên nhân phổ biến của lỗi mất state là cookie tương quan không được gửi theo yêu cầu callback.

Với callback là điều hướng cấp cao nhất bằng GET từ một site khác, `SameSite=Lax` thường phù hợp với cookie tương quan. `SameSite=Strict` có thể làm cookie không được gửi trên lần quay về từ Keycloak nếu hai bên thuộc các site khác nhau. Khái niệm site của trình duyệt không giống hoàn toàn với origin; hai hostname khác nhau chưa đủ để kết luận mọi trường hợp đều là cross-site.

Nếu chọn response mode dùng POST hoặc có một luồng thực hiện trong iframe, điều kiện gửi cookie khác với điều hướng GET. Cookie cần được đánh giá cho đúng kiến trúc; khi phải dùng `SameSite=None`, trình duyệt hiện đại yêu cầu `Secure`. Các hạn chế cookie bên thứ ba vẫn có thể ảnh hưởng luồng dù thuộc tính cookie đã đúng.

Ngoài SameSite, cần kiểm tra domain, path, HTTPS, hạn dùng và việc cookie có bị ghi đè giữa các ứng dụng hay không. Ví dụ, cookie tương quan có `Path=/login` sẽ không được gửi đến `/auth/callback`.

Không sửa lỗi cookie bằng cách bỏ kiểm tra state hoặc cho phép callback không có giao dịch. Cần sửa cơ chế lưu và gửi dữ liệu tương quan.

### Hai tab đăng nhập

Nếu chỉ lưu một biến `current_state` cho toàn bộ phiên, tab thứ hai có thể ghi đè giao dịch của tab thứ nhất. Khi tab thứ nhất quay về, state không còn khớp dù người dùng thao tác hợp lệ.

Thiết kế phù hợp hơn là giữ nhiều giao dịch ngắn hạn, mỗi giao dịch có định danh riêng, hạn dùng riêng và trạng thái tiêu thụ riêng. Cần giới hạn số lượng và thời gian tồn tại để tránh tích lũy không kiểm soát.

## 11. Khác biệt giữa backend web, SPA và ứng dụng native

| Kiến trúc | Ai xử lý callback và đổi code? | Điểm thiết kế chính |
|---|---|---|
| Web có backend hoặc BFF | Backend nhận callback và gọi token endpoint | Giữ token phía máy chủ, bảo vệ cookie và kho phiên |
| SPA xử lý OIDC trực tiếp | Mã OIDC trong trình duyệt | Public client, PKCE, CORS đúng và giảm rủi ro XSS |
| Ứng dụng native | Ứng dụng nhận callback theo cơ chế nền tảng | Trình duyệt hệ thống, PKCE và redirect URI phù hợp nền tảng |

BFF là một backend phục vụ giao diện và giữ token thay cho trình duyệt. Cách này giảm việc token xuất hiện trong mã JavaScript, nhưng vẫn cần chống CSRF cho các thao tác dựa trên cookie và bảo vệ phiên ứng dụng.

Với SPA trực tiếp, mã xác minh PKCE và trạng thái tạm thời cần tồn tại qua lần điều hướng để hoàn tất callback. Lựa chọn bộ nhớ lưu cần cân bằng giữa khả năng khôi phục luồng và rủi ro mã độc trong origin. Dữ liệu trong `localStorage` hoặc `sessionStorage` đều có thể bị đọc bởi JavaScript chạy trong cùng origin; `sessionStorage` không phải vùng giữ bí mật chống XSS. Không lưu token dài hạn chỉ vì thuận tiện cho việc tải lại trang.

Với ứng dụng native, ưu tiên trình duyệt hệ thống và redirect được hệ điều hành hỗ trợ thay vì tự thu mật khẩu trong một màn hình web nhúng tùy ý. Redirect qua custom scheme, liên kết được xác minh hoặc loopback có mô hình đe dọa và quy tắc riêng; cần dùng thư viện OIDC phù hợp nền tảng.

## 12. Callback trong hệ thống nhiều node và nhiều tenant

### Ứng dụng có nhiều node

Giả sử yêu cầu bắt đầu đăng nhập đến node A nhưng callback được cân bằng tải đến node B. Nếu `state`, nonce và PKCE verifier chỉ nằm trong RAM của A, B sẽ báo mất giao dịch.

Các lựa chọn kiến trúc gồm kho giao dịch dùng chung hoặc cơ chế lưu trạng thái được bảo vệ phù hợp. Sticky session có thể giữ hai yêu cầu về cùng node trong điều kiện thông thường, nhưng không giải quyết đầy đủ tình huống node chết, triển khai thay phiên bản hoặc mất bộ nhớ. Thiết kế phải nói rõ hành vi khi giao dịch không còn khả dụng.

Cũng cần tách hai vấn đề: callback của ứng dụng cần tìm giao dịch của ứng dụng; cụm Keycloak cần duy trì trạng thái xác thực của chính Keycloak. Sửa kho phiên ứng dụng không tự sửa mọi lỗi trạng thái ở phía Keycloak và ngược lại.

### Ứng dụng phục vụ nhiều tenant

Tenant có thể dùng các client khác nhau trong một realm hoặc các realm khác nhau. Dù chọn cách nào, giao dịch đăng nhập phải ghi lại tenant dự kiến, issuer, client và callback tương ứng.

Không dùng `tenant=...` trên callback như nguồn sự thật duy nhất. Một người có thể sửa tham số đó. Backend cần lấy thông tin đã được ràng buộc khi khởi tạo và kiểm tra danh tính nhận về có phù hợp tenant đang yêu cầu hay không.

Định danh người dùng nên tính đến issuer cùng `sub`, chẳng hạn cặp `(issuer, subject)`. Không giả định cùng một email ở hai realm luôn là cùng một tài khoản nội bộ.

### Reverse proxy và địa chỉ công khai

Proxy có thể kết thúc TLS rồi chuyển HTTP vào mạng nội bộ. Nếu ứng dụng dựng callback dựa trên scheme hoặc host nội bộ, nó có thể gửi sai `redirect_uri`, gây lỗi đối sánh hoặc đưa trình duyệt đến địa chỉ không truy cập được.

Ứng dụng và Keycloak cần hiểu đúng URL công khai. Các header chuyển tiếp chỉ được tin khi đến từ proxy đã được xác định; không dựng URL bảo mật từ `Host` hay forwarded header tùy ý do bên ngoài gửi. Dùng callback đã cấu hình cố định thường dễ kiểm soát hơn việc tự suy ra từ mọi yêu cầu.

## 13. Liên hệ với SAML: cùng có bước quay về nhưng khác thông điệp

Keycloak cũng hỗ trợ đăng nhập SAML. Khi ứng dụng là SAML Service Provider, nơi nhận phản hồi thường được gọi là Assertion Consumer Service, viết tắt là ACS.

```text
Service Provider → Keycloak: yêu cầu xác thực SAML
Keycloak → Trình duyệt → ACS của Service Provider: phản hồi SAML
Service Provider: kiểm tra phản hồi và thiết lập phiên ứng dụng
```

Trong một luồng SAML phổ biến, trình duyệt chuyển `SAMLResponse` bằng HTTP POST đến ACS. Ứng dụng phải xác minh thông điệp/assertion theo cấu hình tin cậy, bao gồm chữ ký theo profile được sử dụng, issuer, audience, destination/recipient, thời hạn và chống phát lại. Với luồng do SP khởi tạo, cần đối chiếu phản hồi với yêu cầu tương ứng qua `InResponseTo` theo quy tắc SAML. Luồng do IdP khởi tạo có điều kiện và rủi ro riêng; không coi thiếu tương quan là mặc định an toàn cho mọi cấu hình.

`RelayState` mang ngữ cảnh quay về nhưng không phải bằng chứng xác thực và không được biến thành open redirect. Callback POST cũng khiến việc lựa chọn cookie tương quan và SameSite cần được đánh giá khác với callback GET thường gặp của OIDC.

Không trộn hai giao thức: SAMLResponse không phải authorization code; ACS không gọi OIDC token endpoint để đổi nó thành token. Điểm chung nằm ở việc trình duyệt vận chuyển kết quả và ứng dụng phải xác minh trước khi tạo phiên.

## 14. Chẩn đoán luồng bằng triệu chứng

| Triệu chứng | Điểm cần kiểm tra trước |
|---|---|
| Keycloak báo redirect URI không hợp lệ | Client đã chọn, callback đăng ký, URL công khai và encoding |
| Đã nhập mật khẩu nhưng callback báo thiếu state | Cookie tương quan, kho giao dịch, path/domain, nhiều tab hoặc hết hạn |
| Token endpoint trả `invalid_grant` | Code đã dùng/hết hạn, redirect URI, PKCE verifier hoặc giao dịch không khớp |
| Token endpoint trả lỗi xác thực client | Phương thức xác thực, định danh client và bí mật/khóa tương ứng |
| Chỉ lỗi khi chạy nhiều node | Giao dịch có dùng chung, định tuyến, thời gian sống và triển khai thay node |
| Lặp giữa ứng dụng và Keycloak | Phiên ứng dụng không được lưu/gửi, callback lỗi bị đổi thành bắt đầu đăng nhập vô hạn |
| Đăng nhập được nhưng API trả 403 | Audience, quyền tài nguyên và chính sách phân quyền |
| Trả về nhầm tenant | Cách ràng buộc tenant, issuer và client trong giao dịch |

Nếu `redirect_uri` ban đầu không được Keycloak chấp nhận, Keycloak không nên chuyển hướng lỗi đến chính địa chỉ chưa được tin cậy đó. Vì thế lỗi có thể xuất hiện ngay tại Keycloak thay vì đến callback. Cần phân biệt trường hợp này với lỗi xác thực đã được trả về callback hợp lệ.

Log nên ghi mã lỗi được kiểm soát, bước thất bại, client/tenant được chọn và mã tương quan nội bộ. Không ghi toàn bộ callback URL, authorization code, token, client secret hoặc PKCE verifier. Khi dùng công cụ mạng của trình duyệt để điều tra, phải bảo vệ dữ liệu bắt được như dữ liệu nhạy cảm.

Một lượt kiểm tra thực tế có thể lần theo bốn câu hỏi:

1. Ứng dụng đã phát đi authorization request cho đúng issuer và client chưa?
2. Trình duyệt đã đến đúng callback kèm đúng cơ chế tương quan chưa?
3. Bên xử lý callback đã đổi code và xác minh kết quả thành công chưa?
4. Phiên ứng dụng đã được thiết lập và gửi ở yêu cầu trang đích chưa?

Việc xác định đúng bước đứt gãy giúp tránh thay đổi ngẫu nhiên cấu hình redirect, CORS và cookie cùng lúc.

## 15. Ví dụ xử lý callback ở mức thiết kế

Mã giả sau mô tả ranh giới trách nhiệm, không thay thế thư viện OIDC:

```text
function handleCallback(request):
    tx = transactionStore.findForBrowser(request)
    require tx exists and tx is not expired
    require callbackState(request) matches tx.state
    require transactionStore.claimOnce(tx.id)

    if request contains an OIDC error:
        recordSanitizedFailure(tx, request.error)
        return renderLoginFailureWithRestart()

    require exactly one valid authorization code

    tokens = oidcClientFor(tx.expectedIssuer).exchangeCode(
        code = request.code,
        client = tx.expectedClient,
        redirectUri = tx.redirectUri,
        codeVerifier = tx.codeVerifier
    )

    identity = validateOidcResult(
        tokens = tokens,
        expectedIssuer = tx.expectedIssuer,
        expectedClient = tx.expectedClient,
        expectedNonce = tx.nonce
    )

    require identity is acceptable for tx.tenant
    session = createAuthenticatedSessionWithNewId(identity, tokens)
    transactionStore.finishAndRemoveSensitiveData(tx.id)

    return setSessionCookieAndRedirect(session, tx.safeReturnPath)
```

`findForBrowser` không chỉ là tìm bản ghi bằng state do bên gọi tự khai; nó bao hàm ràng buộc với cơ chế tương quan đã lưu khi bắt đầu. `claimOnce` biểu diễn thao tác nguyên tử chống xử lý đồng thời. Khi trao đổi token hay xác minh thất bại, ứng dụng cần kết thúc hoặc vô hiệu hóa giao dịch theo thiết kế và cho phép bắt đầu lại, không tạo phiên một phần.

Bất biến quan trọng của toàn bộ luồng là: **chỉ tạo phiên ứng dụng sau khi đã nối được yêu cầu khởi tạo, callback, kết quả token và issuer/client dự kiến thành cùng một giao dịch hợp lệ**. Redirect giúp người dùng đi qua hệ thống danh tính; các bước xác minh sau callback mới biến kết quả đó thành một phiên ứng dụng có thể tin cậy.