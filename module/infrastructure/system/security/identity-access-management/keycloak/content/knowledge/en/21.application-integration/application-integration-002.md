# Ứng dụng web phía máy chủ và phiên nội bộ

## 1. Hai phiên khác nhau trong cùng một lần đăng nhập

Một ứng dụng web phía máy chủ thường dựng HTML hoặc cung cấp một backend cùng nguồn cho trình duyệt. Khi tích hợp Keycloak bằng OpenID Connect, ứng dụng có thể để máy chủ thực hiện trao đổi token và dùng một cookie phiên riêng cho các request từ trình duyệt.

Trong mô hình này tồn tại hai phiên độc lập:

| Phiên | Do ai quản lý? | Mục đích |
| --- | --- | --- |
| Phiên SSO tại Keycloak | Keycloak | Cho phép người dùng đăng nhập tập trung và tái sử dụng trạng thái SSO khi chuyển ứng dụng |
| Phiên nội bộ của ứng dụng | Backend và kho phiên của ứng dụng | Nhận diện người dùng trong các request tới ứng dụng, giữ trạng thái và áp dụng thời hạn riêng |

Một phiên SSO còn tồn tại không có nghĩa phiên ứng dụng phải tồn tại mãi. Ngược lại, xóa phiên tại Keycloak không tự làm mọi cookie và bản ghi phiên của ứng dụng biến mất ngay lập tức nếu chưa có cơ chế đồng bộ phù hợp.

Ví dụ xuyên suốt:

```text
Keycloak: https://sso.example.com/realms/company
Ứng dụng: https://portal.example.com
Callback: https://portal.example.com/oidc/callback
```

Bài học dùng OIDC Authorization Code flow cho ứng dụng có backend đáng tin cậy. Các nguyên tắc về cookie, kho phiên và thời hạn cũng quan trọng trong những mô hình tích hợp khác, nhưng từng giao thức có yêu cầu riêng.

## 2. Kiến trúc: trình duyệt giữ cookie, máy chủ giữ token

```mermaid
flowchart LR
    B[Trình duyệt] -->|Cookie phiên opaque| WEB[Web backend]
    WEB --> S[Kho phiên dùng chung]
    B <-->|Chuyển hướng đăng nhập| KC[Keycloak]
    WEB <-->|Trao đổi code và refresh token qua HTTPS| KC
    WEB -->|Access token đúng đích nhận| API[API phía sau]
```

Cookie phiên chứa một định danh ngẫu nhiên, không cần chứa access token, refresh token hoặc toàn bộ hồ sơ người dùng. Backend dùng định danh đó để tra phiên trong kho lưu trữ.

Những thành phần cần tách rõ:

- **Trình duyệt:** thực hiện điều hướng và gửi cookie phiên tới ứng dụng.
- **Web backend:** là OIDC client có khả năng giữ thông tin xác thực; xác minh kết quả đăng nhập và quản lý phiên ứng dụng.
- **Keycloak:** xác thực người dùng, quản lý SSO và phát token theo cấu hình.
- **API phía sau:** nhận access token phù hợp và tự kiểm tra quyền truy cập dữ liệu của nó.

Không đưa client secret vào HTML, JavaScript hoặc cấu hình được tải xuống trình duyệt. Phiên nội bộ cũng không tự trở thành token có thể gửi tới mọi API. Cookie phiên của portal chỉ có ý nghĩa với thành phần quản lý phiên đó.

## 3. Cấu hình client dành cho backend

Trong realm phù hợp, tạo client OIDC đại diện ứng dụng web. Những lựa chọn cần kiểm tra gồm:

| Nội dung | Định hướng |
| --- | --- |
| Client authentication | Bật để backend xác thực theo phương thức đã chọn |
| Authorization Code flow | Bật luồng tiêu chuẩn dùng cho đăng nhập |
| PKCE | Sử dụng `S256` và cấu hình yêu cầu phù hợp |
| Redirect URI | Đăng ký chính xác callback tin cậy |
| Post logout redirect URI | Đăng ký đích quay về sau logout nếu sử dụng |
| Các grant không dùng | Tắt khi không phục vụ nhu cầu thực tế |
| Client scopes và mapper | Chỉ đưa thông tin và role cần thiết vào token |

Tên trường trong giao diện có thể thay đổi theo phiên bản. Điều cốt lõi là ứng dụng backend có thể xác thực client, chỉ chấp nhận callback hợp lệ và không mở thêm luồng xác thực ngoài thiết kế.

Một client confidential vẫn nên sử dụng PKCE. Xác thực client chứng minh danh tính backend ở token endpoint; PKCE ràng buộc việc đổi code với yêu cầu đăng nhập đã khởi tạo. Hai cơ chế có vai trò khác nhau.

Tránh redirect URI dạng rộng nếu không cần thiết. Một callback được kiểm soát kém có thể khiến kết quả đăng nhập bị chuyển tới nơi không mong muốn.

Web Origins liên quan tới CORS không thay thế Valid Redirect URIs. Nếu trình duyệt không trực tiếp gọi các endpoint cần CORS tại Keycloak, không mở wildcard chỉ để “đỡ lỗi”.

## 4. Khám phá endpoint từ issuer tin cậy

Backend nên được cấu hình một issuer tin cậy, ví dụ:

```text
https://sso.example.com/realms/company
```

Tài liệu khám phá OIDC của realm có dạng:

```http
GET /realms/company/.well-known/openid-configuration HTTP/1.1
Host: sso.example.com
```

Từ metadata, thư viện OIDC có thể lấy authorization endpoint, token endpoint, JWKS URI và các endpoint được hỗ trợ khác.

Không chọn issuer hoặc URL khóa từ một tham số tùy ý của người dùng. Nếu hỗ trợ nhiều realm hoặc tenant, backend phải có cơ chế ánh xạ tới tập issuer được chấp nhận, đồng thời giữ tách biệt ngữ cảnh của từng giao dịch đăng nhập.

Dùng thư viện OIDC phù hợp với nền tảng để xử lý giao thức. Không tự viết kiểm tra token chỉ bằng cách giải mã JWT và đọc `sub` hoặc `email`.

## 5. Luồng đăng nhập từ đầu đến cuối

```mermaid
sequenceDiagram
    participant B as Trình duyệt
    participant W as Web backend
    participant K as Keycloak
    participant S as Kho phiên

    B->>W: Mở trang yêu cầu đăng nhập
    W->>S: Lưu giao dịch tạm: state, nonce, PKCE, đích quay về
    W-->>B: Redirect tới authorization endpoint
    B->>K: Yêu cầu Authorization Code + PKCE
    K->>K: Xác thực hoặc tái sử dụng SSO
    K-->>B: Redirect callback với code và state
    B->>W: Gọi callback
    W->>S: Đối chiếu và tiêu thụ giao dịch tạm
    W->>K: Đổi code bằng xác thực client và code_verifier
    K-->>W: Token response
    W->>W: Xác minh kết quả OIDC
    W->>S: Tạo phiên nội bộ mới
    W-->>B: Set-Cookie và redirect tới trang hợp lệ
```

### Khởi tạo giao dịch

Backend tạo `state`, `nonce` và PKCE verifier bằng nguồn ngẫu nhiên mật mã phù hợp. `code_challenge` được tính từ verifier theo `S256`.

Giao dịch tạm có thời hạn ngắn và được gắn với đúng trình duyệt hoặc cơ chế ràng buộc phiên ban đầu. Nó cũng lưu đích quay về đã được kiểm tra.

- `state` giúp liên kết callback với yêu cầu đã khởi tạo và bảo vệ luồng chuyển hướng theo thiết kế thư viện.
- `nonce` ràng buộc ID token với giao dịch đăng nhập.
- PKCE ràng buộc việc đổi authorization code với verifier của giao dịch.

Không dùng một giá trị cố định cho tất cả người dùng. Không dùng cùng một `state` vô thời hạn.

### Nhận callback

Backend xác nhận callback thuộc giao dịch còn hợp lệ, đúng issuer và chưa được xử lý theo cơ chế của thư viện. Cần xử lý cả callback thành công lẫn callback mang lỗi; một tham số lỗi không phải lý do bỏ kiểm tra liên kết giao dịch.

Sau đó backend đổi code trực tiếp với Keycloak qua HTTPS. Client secret hoặc khóa xác thực chỉ được dùng ở phía máy chủ. Callback URL phải nhất quán với yêu cầu ban đầu và cấu hình đã đăng ký.

Authorization code không phải phiên ứng dụng. Không dùng code làm cookie đăng nhập hoặc lưu để tái sử dụng lâu dài.

### Xác minh token và tạo phiên

Thư viện xác minh ID token theo yêu cầu OIDC, gồm chữ ký, issuer, audience, thời gian và nonce, cùng các quy tắc bổ sung áp dụng cho luồng đang dùng.

Chỉ sau khi xác minh thành công, backend mới tạo principal và phiên đăng nhập nội bộ. Nếu cần gọi UserInfo, phải kiểm tra sự nhất quán của subject với kết quả OIDC theo giao thức.

Nếu đổi code thất bại hoặc kết quả không xác minh được, không tạo phiên đăng nhập. Trường hợp lỗi mạng khiến kết quả không rõ cần được xử lý có kiểm soát; không thử lại vô hạn một code đã có thể được tiêu thụ.

## 6. Ánh xạ danh tính và chống session fixation

Định danh người dùng ứng dụng nên dựa trên cặp issuer và subject đã xác minh:

```text
external_identity = (iss, sub)
```

Email và username có thể thay đổi, không phải lúc nào cũng duy nhất giữa các realm và không nên tự trở thành khóa liên kết tài khoản đáng tin cậy.

Nếu ứng dụng đã có tài khoản nội bộ, việc liên kết cần chính sách rõ ràng. Không tự gộp hai tài khoản chỉ vì token trả cùng một email mà chưa có quy trình xác minh phù hợp.

Sau đăng nhập thành công, tạo hoặc thay định danh phiên nội bộ theo cơ chế an toàn của framework. Không tiếp tục sử dụng nguyên một session ID do trạng thái trước đăng nhập có thể đã bị biết hoặc cố định từ trước.

Nguyên tắc này còn quan trọng khi đổi tài khoản hoặc tăng mức xác thực. Tránh mang nhầm dữ liệu nhạy cảm của người dùng trước sang phiên của người dùng mới.

Nếu cho phép mở nhiều tab đăng nhập, thiết kế kho giao dịch tạm để một tab không ghi đè `state`, `nonce` hoặc PKCE verifier của tab khác. Mỗi giao dịch cần có định danh, thời hạn và trạng thái tiêu thụ riêng theo khả năng của thư viện.

## 7. Cookie phiên và dữ liệu lưu ở máy chủ

Ví dụ cookie:

```http
Set-Cookie: __Host-portal_session=<opaque-random-id>; Path=/; Secure; HttpOnly; SameSite=Lax
```

Ý nghĩa:

| Thuộc tính | Mục đích |
| --- | --- |
| Giá trị opaque ngẫu nhiên | Không đưa dữ liệu người dùng hoặc token vào cookie phiên |
| `Secure` | Chỉ gửi qua kết nối HTTPS theo quy tắc của trình duyệt |
| `HttpOnly` | Hạn chế JavaScript đọc trực tiếp cookie |
| `SameSite` | Giảm một số trường hợp gửi cookie xuyên site theo chế độ đã chọn |
| `Path=/` | Phạm vi đường dẫn của cookie |
| Tiền tố `__Host-` | Áp dụng ràng buộc cookie host khi được trình duyệt hỗ trợ; không dùng `Domain` và cần các thuộc tính tương ứng |

`SameSite=Lax` là ví dụ phù hợp với nhiều callback điều hướng GET, không phải lựa chọn đúng cho mọi luồng. Nếu dùng response mode hoặc kiến trúc có POST xuyên site, phải kiểm tra cách cookie giao dịch được gửi. Không sửa bằng cách nới cookie tùy tiện mà bỏ mất ràng buộc callback.

`HttpOnly` không ngăn mọi tác hại của XSS: mã độc chạy trong cùng nguồn vẫn có thể gửi request trong phiên của người dùng. Cần tiếp tục xử lý đầu ra, kiểm soát nội dung và bảo vệ ứng dụng.

Một bản ghi phiên ở máy chủ có thể gồm:

```text
Định danh tra cứu phiên
Principal nội bộ
Issuer và subject đã xác minh
sid của phiên OIDC nếu được cung cấp và sử dụng
Thời điểm tạo, hoạt động gần nhất, hạn tuyệt đối
Trạng thái thu hồi hoặc phiên bản phiên
Dữ liệu chống CSRF
Token cần thiết được bảo vệ phía server
```

Chỉ giữ token thật sự cần. Ví dụ, nếu không cần gọi API phía sau sau đăng nhập, ứng dụng không nhất thiết phải lưu access token lâu hơn nhu cầu của luồng.

Nếu lưu refresh token, bảo vệ dữ liệu lưu trữ và giới hạn thành phần được đọc. Mã hóa dữ liệu lưu có ích đối với một số nguy cơ như rò rỉ bản sao lưu, nhưng không thay thế việc bảo vệ tiến trình có khả năng giải mã.

Không ghi token, session ID, client secret hoặc code vào log. Cookie phiên bị lộ có thể cho phép chiếm phiên dù attacker không có mật khẩu Keycloak.

## 8. Phiên nội bộ có vòng đời riêng

Ứng dụng nên xác định ít nhất:

- **Idle timeout:** thời gian không hoạt động tối đa.
- **Absolute timeout:** thời gian tối đa kể từ lúc tạo phiên, dù vẫn có hoạt động.
- **Điều kiện xác thực lại:** thao tác hoặc mức rủi ro nào yêu cầu đăng nhập mới hay tăng mức xác thực.
- **Điều kiện thu hồi:** logout, nghi ngờ chiếm phiên hoặc thay đổi bảo mật nào làm phiên hết hiệu lực.

Thời hạn này khác access token lifespan và các giới hạn SSO session tại Keycloak. Cần thiết kế chúng cùng nhau để tránh kỳ vọng sai.

Ví dụ:

```text
Access token: sống ngắn để gọi API
Phiên portal: idle và absolute timeout riêng
Phiên SSO: do Keycloak quản lý theo chính sách realm
```

Không để mỗi lần refresh token tự động xóa mọi hạn tuyệt đối của phiên ứng dụng. Nếu không, một phiên có thể kéo dài vượt thời gian mà chính sách nội bộ dự kiến.

Remember Me tại Keycloak không tự xác định thời hạn cookie portal. Offline token cũng không tự là lý do giữ phiên người dùng tương tác vô thời hạn; chỉ yêu cầu những khả năng đó khi có nhu cầu và thiết kế vòng đời tương ứng.

Khi phiên portal hết hạn nhưng SSO còn hợp lệ, một lượt chuyển hướng qua Keycloak có thể đăng nhập lại mà không yêu cầu nhập mật khẩu. Nếu thao tác cần chứng minh xác thực mới hoặc mức xác thực cao hơn, phải dùng cơ chế giao thức và cấu hình phù hợp, rồi kiểm tra kết quả thực tế.

## 9. Gọi API và refresh token phía máy chủ

Khi backend cần gọi một API phía sau, nó sử dụng access token dành cho API đó theo audience và scope đã thống nhất. Không dùng ID token hoặc cookie phiên portal để thay access token.

Trình duyệt tiếp tục gọi portal bằng cookie nội bộ. Backend quyết định lời gọi nào được phép và không trở thành một proxy tùy ý cho caller chọn URL rồi tự gắn token vào.

Một quy trình refresh khái quát:

```text
Nếu token hiện tại còn dùng được:
    sử dụng theo hợp đồng của API
Nếu cần token mới:
    điều phối một lần refresh cho phiên
    gọi token endpoint với refresh token hiện tại và xác thực client
    xác minh và lưu nguyên tử kết quả cần thiết
Nếu refresh bị từ chối:
    đánh dấu phiên không còn đủ khả năng tiếp tục
    yêu cầu đăng nhập lại theo chính sách
```

Khi refresh token rotation hoặc giới hạn tái sử dụng được áp dụng, nhiều request đồng thời cùng refresh một token có thể gây lỗi. Cần khóa hoặc cơ chế điều phối phù hợp theo phiên, đặc biệt khi chạy nhiều node.

Nếu phản hồi có refresh token mới, cập nhật nó cùng trạng thái liên quan một cách nhất quán. Không để một request ghi đè token mới bằng bản cũ vừa đọc trước đó.

Chỉ retry theo chính sách phù hợp với loại lỗi. Refresh bị từ chối xác thực không nên dẫn tới vòng lặp gọi token endpoint liên tục. Giao diện cần nhận biết khi phiên thực sự phải đăng nhập lại.

## 10. Chống CSRF và kiểm soát điều hướng

Với cookie phiên, trình duyệt tự gửi cookie theo các quy tắc áp dụng. Do đó, những request thay đổi trạng thái cần bảo vệ CSRF phù hợp, chẳng hạn cơ chế token và kiểm tra nguồn theo khả năng của framework.

`state` của OIDC bảo vệ giao dịch đăng nhập theo thiết kế giao thức; nó không tự trở thành CSRF token cho mọi form trong ứng dụng.

Các nguyên tắc cần giữ:

- Không dùng GET cho thao tác thay đổi dữ liệu hoặc logout có tác dụng phụ nếu hợp đồng yêu cầu hành động được bảo vệ.
- Không xem `SameSite` là lớp bảo vệ duy nhất cho mọi trường hợp CSRF.
- Kiểm tra quyền và trạng thái nghiệp vụ cho request, kể cả khi CSRF token hợp lệ.
- Áp dụng kiểm soát với cả form HTML và các request nền dùng cookie.

Đích quay về sau đăng nhập phải được kiểm tra. Một tham số `returnTo=https://attacker.example/` không được tự trở thành đích redirect chỉ vì nó được gửi cùng request đăng nhập.

Có thể lưu một đường dẫn nội bộ đã được chấp nhận trong giao dịch tạm. Không dựa vào việc “cùng bắt đầu bằng một chuỗi ký tự” để kiểm tra hostname; dùng cơ chế phân tích và allowlist phù hợp.

Khi chạy sau reverse proxy, cấu hình hostname và scheme bên ngoài nhất quán. Chỉ tin header chuyển tiếp từ proxy được phép; dữ liệu `Host` hoặc `Forwarded` do caller tự khai không được làm ứng dụng tạo callback hoặc redirect tới nơi tùy ý.

## 11. Chạy nhiều node: kho phiên và điều phối

Khi ứng dụng có nhiều instance, request callback, request trang và request refresh có thể tới những node khác nhau.

| Dữ liệu | Điều cần bảo đảm |
| --- | --- |
| Giao dịch đăng nhập tạm | Node xử lý callback tìm được đúng state, nonce và verifier |
| Phiên nội bộ | Node nhận request tra được phiên còn hiệu lực |
| Token phía server | Các node không dùng trạng thái cũ hoặc ghi đè token mới |
| Dữ liệu thu hồi | Logout hoặc khóa phiên được áp dụng trên các node |
| Khóa bảo vệ dữ liệu | Luân chuyển và phân phối phù hợp với thiết kế |

Sticky session có thể hỗ trợ định tuyến nhưng không tự giải quyết mất dữ liệu khi node chết. Kho phiên cần đáp ứng yêu cầu về khả dụng, thời hạn, tính nhất quán và bảo vệ dữ liệu.

Không chỉ dùng khóa trong bộ nhớ của một tiến trình để chống refresh đồng thời nếu cùng phiên có thể được xử lý ở nhiều node. Chọn cơ chế điều phối hoặc cập nhật có điều kiện phù hợp với kho lưu trữ đang dùng.

Nếu kho phiên không sẵn sàng, backend không được suy ra người dùng đã đăng nhập từ một cookie không kiểm tra được. Cần trả lỗi hoặc chuyển sang hành vi được thiết kế rõ, giữ ranh giới xác thực và quyền.

## 12. Logout cục bộ và logout SSO

### Logout phiên ứng dụng

Khi người dùng logout khỏi portal, backend phải thu hồi hoặc xóa bản ghi phiên tương ứng và xóa cookie theo đúng phạm vi đã tạo.

Không chỉ xóa cookie ở trình duyệt trong khi session ID bị lộ vẫn có thể dùng để truy cập bản ghi phiên đang hoạt động.

Một lỗi kết nối tới Keycloak không nên khiến portal tiếp tục giữ nguyên phiên nội bộ dù người dùng đã yêu cầu logout. Việc kết thúc cục bộ phải được xử lý rõ ràng và an toàn.

### Logout tại Keycloak

Nếu muốn kết thúc SSO, ứng dụng dùng cơ chế logout OIDC được Keycloak hỗ trợ, thường qua end session endpoint được khám phá và cấu hình phù hợp. Các dữ liệu như `id_token_hint`, đích quay về và `state` logout cần tuân thủ hợp đồng giao thức.

Đăng ký và kiểm tra post logout redirect URI. Không chuyển người dùng tới một URL tùy ý nhận từ request.

Tham số giao thức logout có thể chứa dữ liệu nhạy cảm; cấu hình log và telemetry để không phát tán chúng. Access token và refresh token không nên được đưa tùy ý vào URL điều hướng.

Logout cục bộ và logout SSO là hai hành vi khác nhau, cần thể hiện đúng trong thiết kế sản phẩm. Việc kết thúc phiên SSO cũng chưa tự chứng minh mọi phiên nội bộ của mọi ứng dụng đã được thu hồi.

## 13. Nhận thông báo logout từ Keycloak

Nếu cần Keycloak chủ động thông báo để portal kết thúc phiên, có thể tích hợp back-channel logout theo khả năng của phiên bản và thư viện.

Backend nhận logout token tại endpoint đã cấu hình. Đây là một thông điệp giao thức riêng; không xem bất kỳ request POST hoặc access token nào là yêu cầu logout hợp lệ.

Việc xử lý cần xác minh theo đặc tả và cấu hình, gồm issuer, audience, chữ ký, thời gian, loại sự kiện, thông tin phiên hoặc subject và chống phát lại phù hợp.

Ứng dụng cần có ánh xạ để tìm phiên nội bộ từ issuer và thông tin định danh phiên OIDC như `sid` khi dùng, hoặc subject theo quy tắc của luồng. Nếu một người có nhiều phiên, phải hiểu thông báo yêu cầu kết thúc phiên nào hoặc tập phiên nào.

Sau khi thu hồi trong kho dùng chung, các node phải ngừng chấp nhận phiên tương ứng. Một endpoint logout nhận được request nhưng không tác động tới kho phiên chưa hoàn thành việc kết thúc phiên ứng dụng.

Kiểm thử trường hợp thông báo bị chậm, lặp lại hoặc không đến. Thời hạn phiên và các kiểm tra bổ sung vẫn cần được thiết kế, không dựa tuyệt đối vào việc một thông báo luôn tới đúng lúc.

## 14. Quyền thay đổi trong khi phiên vẫn tồn tại

Principal hoặc role được lưu trong phiên có thể trở nên cũ sau khi quản trị viên thay đổi quyền. Token đã cấp cũng có thể mang claim tại thời điểm phát hành.

Cần xác định:

- Quyền được đọc từ token hiện tại, cache hay dữ liệu phân quyền mới?
- Khi role thay đổi, mất bao lâu để portal và API phản ánh?
- Khi tài khoản bị khóa hoặc nghi ngờ chiếm phiên, phiên ứng dụng được thu hồi bằng cách nào?
- Thao tác nhạy cảm có yêu cầu đánh giá lại hoặc xác thực mới không?

Không mặc định vô hiệu hóa tài khoản hoặc logout SSO lập tức làm mọi request bằng token tự xác minh bị từ chối. Phải kiểm thử cơ chế hiệu lực thực tế.

Portal có thể dùng role để hiển thị giao diện, nhưng API sở hữu dữ liệu vẫn phải thực thi quyền tại ranh giới của nó. Không gửi toàn bộ dữ liệu nhạy cảm xuống trình duyệt rồi chỉ che bằng giao diện dựa trên role trong phiên.

## 15. Ma trận kiểm thử tích hợp và phiên

| Ca thử | Kết quả mong đợi |
| --- | --- |
| Đăng nhập mới thành công | Principal đúng và session ID nội bộ mới được tạo |
| Callback sai hoặc thiếu state theo hợp đồng | Không tạo phiên |
| Nonce hoặc xác minh ID token thất bại | Không tạo phiên |
| Callback bị phát lại | Không tạo thêm hoặc chiếm phiên |
| Mở hai tab đăng nhập | Giao dịch được xử lý độc lập, không trộn verifier hoặc danh tính |
| ID token của issuer khác | Bị từ chối nếu ngoài cấu hình tin cậy |
| `returnTo` ngoài allowlist | Không redirect tới đích đó |
| Nhiều request đồng thời cần refresh | Không làm mất hoặc ghi đè refresh token mới |
| Một node chết giữa quá trình đăng nhập | Hành vi khớp thiết kế kho giao dịch và phiên |
| Phiên portal idle hoặc absolute timeout | Không tiếp tục dùng phiên quá giới hạn |
| Logout portal | Cookie và bản ghi phiên bị xử lý; ID cũ không còn dùng được |
| Logout Keycloak hoặc back-channel logout | Phiên nội bộ liên quan bị kết thúc theo cấu hình đã xác minh |
| Quyền hoặc trạng thái tài khoản thay đổi | Hiệu lực quan sát được khớp chính sách thời hạn đã công bố |
| Form thay đổi dữ liệu thiếu CSRF hợp lệ | Bị từ chối theo cơ chế bảo vệ |
| Kho phiên hoặc Keycloak gặp lỗi | Không tự xác nhận đăng nhập hoặc cấp quyền để bỏ qua lỗi |

Ngoài kết quả chức năng, kiểm tra cookie thật trong phản hồi, phạm vi gửi cookie, log có chứa thông tin xác thực hay không và hành vi khi chạy nhiều node.

Một mô hình phiên tốt giữ rõ ba ranh giới: Keycloak quản lý danh tính và SSO; backend quản lý phiên ứng dụng cùng token phía server; API kiểm tra quyền với dữ liệu mà nó sở hữu. Tích hợp hoàn chỉnh khi cả đăng nhập, refresh, timeout và logout đều giữ đúng những ranh giới đó.