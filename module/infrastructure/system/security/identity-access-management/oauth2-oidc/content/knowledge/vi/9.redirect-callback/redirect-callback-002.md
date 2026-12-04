# Open redirect và nguy cơ làm lộ code hoặc token

Trong OAuth 2.0 và OpenID Connect (OIDC), authorization server chuyển trình duyệt về `redirect_uri` của client sau khi người dùng xác thực hoặc chấp thuận quyền. Phản hồi có thể mang authorization code, `state` hoặc thông tin lỗi. Nếu một URL chuyển hướng không được kiểm soát, kẻ tấn công có thể lợi dụng nó để đưa trình duyệt đến website do mình kiểm soát, từ đó tìm cách lấy code, token hoặc lừa người dùng tiếp tục một luồng đăng nhập giả.

**Open redirect** là lỗi xảy ra khi ứng dụng chuyển hướng người dùng đến một đích do dữ liệu không tin cậy quyết định mà không xác thực đích đó. Trong hệ thống OAuth/OIDC, lỗi có thể nằm ở authorization server khi kiểm tra `redirect_uri`, ở callback của client khi xử lý tham số `return_to`/`next`, hoặc ở một trang trung gian trong cùng luồng. Các vị trí này cần được bảo vệ riêng.

## Open redirect trong luồng OAuth/OIDC

Một luồng Authorization Code thường diễn ra như sau:

1. Client chuyển người dùng đến authorization endpoint cùng `client_id`, `redirect_uri`, scope, `state` và PKCE challenge.
2. Authorization server xác thực client, kiểm tra redirect URI, xác thực người dùng và xử lý consent theo chính sách.
3. Nếu thành công, authorization server chuyển trình duyệt về redirect URI đã được chấp thuận với authorization code và state.
4. Client xác minh phản hồi, sau đó đổi code tại token endpoint bằng PKCE verifier và xác thực client nếu cần.

`redirect_uri` là điểm trả kết quả của giao dịch. Nếu authorization server cho phép URI tùy ý hoặc so khớp lỏng lẻo, kẻ tấn công có thể đăng ký một URL trỏ đến website của mình và yêu cầu authorization server gửi code đến đó. Một kiểu lỗi khác là authorization server chuyển hướng đến một trang hợp lệ thuộc domain của client nhưng trang đó lại có open redirect, cho phép kẻ tấn công dùng domain đáng tin làm bước trung gian.

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant C as Client
    participant AS as Authorization server
    participant R as Open redirect endpoint
    participant A as Website của kẻ tấn công
    U->>C: Bắt đầu đăng nhập
    C-->>U: Authorization request với redirect_uri
    U->>AS: Yêu cầu ủy quyền
    AS->>AS: Kiểm tra redirect_uri
    AS-->>U: Redirect về callback hợp lệ với code
    U->>R: Callback hoặc URL trung gian có tham số chuyển tiếp
    R-->>U: Redirect đến URL không tin cậy
    U->>A: Trình duyệt mở website ngoài
    Note over A: Code có thể bị lộ nếu bị chuyển tiếp hoặc ghi nhận
```

Sơ đồ mô tả một đường tấn công khái quát. Việc kẻ tấn công có lấy được code hay không còn phụ thuộc vị trí open redirect, cách URL được xây dựng, chính sách trình duyệt và các lớp bảo vệ khác. Không phải mọi open redirect đều tự động làm lộ token, nhưng trong luồng xác thực chúng có thể trở thành mắt xích giúp rò rỉ credential hoặc hỗ trợ phishing.

## Các dạng lỗi thường gặp

### Authorization server chấp nhận redirect URI quá rộng

Ví dụ cấu hình nguy hiểm:

```text
https://app.example.com/*
https://*.example.com/callback
https://app.example.com/callback?next=*
```

Wildcard rộng có thể cho phép callback trên subdomain hoặc đường dẫn không được kiểm soát. Nếu một subdomain bị chiếm quyền, một ứng dụng thử nghiệm cũ hoặc một endpoint chuyển hướng tồn tại trên cùng domain, kẻ tấn công có thể tận dụng nó để nhận phản hồi OAuth.

Authorization server cần yêu cầu client đăng ký redirect URI cụ thể và so khớp chính xác theo quy tắc của OAuth. Với web client, không nên chỉ so khớp hostname hoặc tiền tố đường dẫn. Cần kiểm tra scheme, host, port, path và các thành phần được phép theo chính sách đăng ký. Tránh cho phép client tự gửi một URI mới chưa đăng ký tại thời điểm authorization request.

### Callback của client chuyển tiếp đến URL tùy ý

Một ứng dụng có thể nhận callback đúng nhưng sau đó chuyển người dùng đến địa chỉ được truyền trong tham số `next`, `return`, `continue` hoặc `redirect`:

```text
https://app.example.com/oauth/callback?code=...&state=...&next=https://evil.example
```

Nếu callback xử lý `next` mà không kiểm tra, ứng dụng có thể đưa trình duyệt đến website ngoài. Nếu code hoặc các tham số callback vẫn còn trong URL chuyển tiếp, chúng có thể bị gửi đến đích ngoài hoặc xuất hiện trong log, lịch sử và dữ liệu phân tích.

Không dùng URL do người dùng cung cấp làm đích redirect trực tiếp. Nếu cần đưa người dùng về trang ban đầu, client nên lưu một định danh trang hoặc đường dẫn nội bộ đã được kiểm tra trước khi chuyển đến authorization server. Sau callback, chỉ chuyển đến đường dẫn tương đối thuộc ứng dụng hoặc một đích nằm trong allowlist cố định. Không dựa vào kiểm tra chuỗi đơn giản như “URL có chứa `example.com`” vì các URL như `example.com.evil.test` hoặc `evil.test/?next=example.com` có thể vượt qua kiểm tra yếu.

### Endpoint trung gian làm rò rỉ code hoặc token

Một callback hoặc trang đích có thể tải ảnh, script, analytics, widget hoặc nội dung từ domain bên ngoài trước khi xóa tham số nhạy cảm khỏi URL. Tùy trình duyệt và chính sách, URL hiện tại có thể được gửi trong header `Referer`, ghi vào access log, proxy log, lịch sử hoặc hệ thống theo dõi lỗi. Nếu URL chứa `code`, `access_token` hoặc `id_token`, những thành phần này có thể nhận được dữ liệu nhạy cảm.

Callback nên là endpoint tối giản: xử lý phản hồi OAuth/OIDC, xác minh state, hoàn tất đổi code ở back-channel, rồi loại bỏ tham số nhạy cảm khỏi thanh địa chỉ bằng cách điều hướng đến một URL sạch. Tránh tải tài nguyên bên thứ ba hoặc gửi telemetry chứa URL callback trước khi làm sạch. Có thể dùng `Referrer-Policy: no-referrer` và chính sách cache phù hợp như `Cache-Control: no-store` cho phản hồi callback có dữ liệu nhạy cảm.

## Code và token có thể bị lộ ở đâu?

| Nơi rò rỉ | Cách xảy ra | Hậu quả có thể có |
|---|---|---|
| Redirect URI không được kiểm soát | Authorization server gửi code đến URI do kẻ tấn công chỉ định | Kẻ tấn công có thể thử đổi code nếu không có ràng buộc PKCE phù hợp |
| Open redirect trên domain client | Callback hợp lệ chuyển tiếp đến website ngoài | Có thể tạo đường dẫn rò rỉ code hoặc tăng độ tin cậy cho phishing |
| URL callback và lịch sử trình duyệt | Code/state nằm trong query string và không được làm sạch | Dữ liệu có thể lưu trong lịch sử, ảnh chụp, đồng bộ trình duyệt hoặc công cụ hỗ trợ |
| Referrer và tài nguyên bên thứ ba | Trang callback tải nội dung ngoài trước khi xóa URL | URL hiện tại có thể bị gửi hoặc ghi nhận ở hệ thống ngoài |
| Log, analytics và crash report | Ghi nguyên URL hoặc request query | Code/token có thể tồn tại lâu hơn thời hạn dự kiến và lan truyền qua nhiều hệ thống |
| Trang lỗi hoặc debug | Hiển thị lại toàn bộ query/callback URL | Người dùng hoặc hệ thống hỗ trợ có thể nhìn thấy credential |

Authorization code thường ngắn hạn và chỉ sử dụng một lần, nhưng vẫn là credential nhạy cảm. PKCE khiến kẻ chỉ lấy được code khó đổi code nếu không có verifier. PKCE không làm cho việc rò rỉ code trở nên vô hại: code có thể được dùng trong tấn công chèn code, làm nhiễu phiên hoặc gây lỗi luồng xác thực. Access token và refresh token có giá trị cao hơn vì có thể trực tiếp cấp quyền truy cập hoặc lấy token mới; tuyệt đối không đưa chúng vào URL chuyển hướng.

## Kiểm soát redirect URI tại authorization server

Authorization server nên áp dụng các nguyên tắc sau:

- Yêu cầu đăng ký trước redirect URI cho từng client và chỉ chấp nhận URI đã đăng ký.
- So khớp chính xác redirect URI theo yêu cầu giao thức; không cho phép wildcard rộng hoặc so khớp bằng tiền tố.
- Không chấp nhận redirect URI do request tùy ý cung cấp nếu URI đó chưa được đăng ký cho client.
- Không tự động chuyển hướng khi redirect URI không hợp lệ. Trả lỗi tại authorization server hoặc trang lỗi an toàn, không gửi code đến URI chưa xác minh.
- Với web client, chỉ cho phép HTTPS trong môi trường thực tế; giới hạn host, port và path cụ thể.
- Với native app, dùng redirect URI theo hướng dẫn cho ứng dụng native, ưu tiên claimed HTTPS redirect (Universal Links/App Links) khi nền tảng hỗ trợ; custom scheme cần được đăng ký và bảo vệ phù hợp.
- Không cho phép callback trỏ đến domain thử nghiệm, subdomain không còn quản lý hoặc hệ thống chuyển tiếp không được kiểm soát.

Việc xác thực redirect URI phải gắn với `client_id`. Một URI được đăng ký cho client A không tự động hợp lệ với client B. Client cũng cần gửi đúng `redirect_uri` khi đổi authorization code nếu giao thức và cấu hình yêu cầu ràng buộc đó.

## Kiểm soát callback tại client

Callback cần được xử lý như một điểm nhận credential nhạy cảm:

1. Chỉ nhận callback trên URI/route đã đăng ký và thuộc đúng client.
2. Kiểm tra `state` khớp giao dịch đang chờ, chưa hết hạn và chưa được xử lý. Không xử lý callback lặp lại hoặc callback không có giao dịch tương ứng.
3. Đọc authorization code như dữ liệu nhạy cảm; không ghi code hoặc toàn bộ callback URL vào log.
4. Đổi code tại token endpoint qua HTTPS với PKCE verifier tương ứng; confidential client xác thực theo phương thức đã đăng ký.
5. Nếu là OIDC, xác minh ID token đầy đủ, bao gồm chữ ký, issuer, audience, thời hạn và nonce nếu đã gửi.
6. Sau khi xử lý, xóa query/fragment chứa phản hồi khỏi URL và chuyển đến trang nội bộ đã được kiểm tra.
7. Không chuyển tiếp nguyên callback URL, code, token hoặc state sang trang khác.

Nếu callback nhận lỗi từ authorization server, client chỉ nên hiển thị thông báo đã được làm sạch. Không phản chiếu nội dung `error_description` hoặc tham số không tin cậy vào HTML mà không escape phù hợp. Không hiển thị stack trace hoặc thông tin cấu hình OAuth cho người dùng cuối.

## Cách xử lý đường dẫn sau đăng nhập an toàn

Nhiều ứng dụng muốn đưa người dùng về trang họ đang truy cập trước khi đăng nhập. Cách an toàn là lưu trạng thái điều hướng nội bộ riêng biệt với URL redirect OAuth:

- Trước khi chuyển hướng, client kiểm tra trang đích là đường dẫn tương đối trong ứng dụng, ví dụ `/orders/123`.
- Client lưu đường dẫn đó trong session hoặc giao dịch OAuth đã được bảo vệ, gắn với state ngẫu nhiên.
- Callback chỉ dùng state để tìm lại giao dịch đã khởi tạo và lấy đường dẫn nội bộ đã lưu.
- Client xác thực đường dẫn một lần nữa trước khi điều hướng; nếu không hợp lệ, chuyển đến trang mặc định.

Không mã hóa URL tùy ý vào `state` rồi giải mã và chuyển hướng trực tiếp. State dùng để liên kết giao dịch và chống giả mạo callback; nó không tự biến dữ liệu URL thành đáng tin cậy. Nếu cần mang thông tin điều hướng trong state, dữ liệu phải được bảo vệ tính toàn vẹn, ràng buộc với giao dịch và vẫn được kiểm tra theo allowlist.

## Ví dụ tấn công và cách phòng vệ

Giả sử ứng dụng `work.example.com` có callback `/oauth/callback` và một endpoint `/redirect?url=...` dùng để điều hướng sau khi đăng nhập. Nếu callback đọc `next` từ query rồi chuyển đến endpoint redirect, kẻ tấn công có thể tạo liên kết đăng nhập trông hợp lệ nhưng cuối cùng đưa người dùng đến domain giả mạo. Nếu callback URL hoặc code được chuyển tiếp nguyên vẹn, code có thể xuất hiện ở hệ thống ngoài.

Phòng vệ theo chuỗi:

1. Authorization server chỉ chấp nhận `https://work.example.com/oauth/callback` đã đăng ký chính xác.
2. Client gửi state ngẫu nhiên và PKCE S256 trong authorization request.
3. Callback kiểm tra state và đổi code với verifier tại token endpoint.
4. Ứng dụng không đọc `next` làm URL tùy ý; nó lấy route nội bộ đã lưu cùng giao dịch.
5. Callback xóa tham số code/state khỏi URL, không tải script bên thứ ba và không ghi URL vào log.
6. Ứng dụng chỉ điều hướng đến route nội bộ hợp lệ; mọi đích ngoài allowlist đều bị từ chối.

## Khác biệt theo nền tảng

| Nền tảng | Điểm cần chú ý |
|---|---|
| Web có backend | Callback nằm trên server; giữ code ở server, đổi code qua back-channel; bảo vệ session cookie, log, reverse proxy và header Referrer-Policy |
| SPA | Callback chạy trong trình duyệt; dùng Authorization Code + PKCE, kiểm tra state, hạn chế script bên thứ ba và không để token trong URL hoặc analytics |
| Mobile | Dùng trình duyệt hệ thống và redirect URI được đăng ký; ưu tiên Universal Links/App Links hoặc claimed HTTPS redirect; không dựa vào custom scheme không được bảo vệ |
| Service-to-service | Luồng Client Credentials thường không có redirect callback của người dùng; không thêm redirect endpoint không cần thiết. Nếu có luồng tương tác quản trị, áp dụng các kiểm soát redirect như web client |

## Checklist bảo vệ redirect và callback

- [ ] Redirect URI được đăng ký cụ thể cho từng client và so khớp chính xác.
- [ ] Không có open redirect dựa trên tham số URL do người dùng kiểm soát.
- [ ] Callback xác minh state và xử lý mỗi giao dịch một lần.
- [ ] Authorization Code Flow dùng PKCE S256; code được đổi ở token endpoint qua HTTPS.
- [ ] Không đặt access token hoặc refresh token trong URL; không chuyển tiếp code/token sang domain khác.
- [ ] Callback không tải nội dung bên thứ ba trước khi làm sạch URL.
- [ ] Log, analytics, crash report và trang lỗi không lưu hoặc phản chiếu code/token.
- [ ] Dùng Referrer-Policy và Cache-Control phù hợp cho callback.
- [ ] Đường dẫn sau đăng nhập chỉ đến route nội bộ hoặc allowlist đã kiểm tra.
- [ ] Native app dùng redirect URI và liên kết ứng dụng phù hợp với nền tảng.

## Tự kiểm tra

1. Open redirect ở callback của client khác gì với authorization server chấp nhận `redirect_uri` tùy ý?
2. Vì sao một redirect URI thuộc domain đáng tin vẫn có thể nguy hiểm nếu đường dẫn đó có open redirect?
3. Authorization code có thể bị lộ qua những thành phần nào ngoài thanh địa chỉ trình duyệt?
4. PKCE giảm tác động của code bị đánh cắp như thế nào, và PKCE không bảo vệ điều gì?
5. Làm thế nào để đưa người dùng về trang trước đăng nhập mà không chấp nhận URL ngoài tùy ý?

Người học nắm vững bài này khi có thể nhận diện các vị trí tạo open redirect trong luồng OAuth/OIDC, giải thích cách code hoặc token có thể rò rỉ, và thiết kế redirect URI cùng callback theo nguyên tắc allowlist, state, PKCE và xử lý URL an toàn.
