# Cookie session, token và tiêu chí lựa chọn theo kiểu ứng dụng

> **Trọng tâm bài học:** Chọn cơ chế duy trì danh tính theo loại client, ranh giới tin cậy và yêu cầu hết hạn, thu hồi của ứng dụng Python. **Nguyên tắc cốt lõi:** Cookie là cách vận chuyển, session là cách quản lý phiên, còn token là giá trị trình bày thông tin xác thực; sau khi xác thực vẫn phải kiểm tra quyền đối với từng tài nguyên.

## Mục tiêu học tập

- Phân biệt nơi lưu trạng thái phiên với cách gửi cookie hoặc header bearer qua từng yêu cầu.
- So sánh session máy chủ, cookie có chữ ký và access token theo yêu cầu client, thu hồi và vận hành nhiều worker.
- Thiết kế vòng đời đăng nhập, hết hạn, làm mới và đăng xuất với giới hạn hiệu lực được công bố rõ ràng.
- Áp dụng thuộc tính cookie và cơ chế CSRF của framework cho website cùng origin.
- Kiểm chứng danh tính, hạn phiên và đăng xuất bằng fixture Django cục bộ, không gọi dịch vụ thật.

Trong ứng dụng Python, đăng nhập không kết thúc ở việc kiểm tra mật khẩu. Những yêu cầu sau đó phải được gắn với đúng chủ thể, trong một khoảng thời gian có kiểm soát, và vẫn phải được kiểm tra quyền. Bài học này tập trung vào cách chọn cơ chế duy trì danh tính cho website, API, ứng dụng di động và công cụ dòng lệnh, cùng các hệ quả khi triển khai bằng WSGI hoặc ASGI.

## 1. Không đặt cookie, session và token trên cùng một trục

Ba khái niệm thường xuất hiện cùng nhau nhưng trả lời ba câu hỏi khác nhau:

| Khái niệm | Câu hỏi chính | Ví dụ |
| --- | --- | --- |
| Cookie | Trình duyệt lưu và tự gửi một giá trị như thế nào? | Cookie chứa mã tham chiếu phiên |
| Session, hay phiên | Máy chủ duy trì ngữ cảnh của một lần đăng nhập như thế nào? | Bản ghi liên kết mã phiên với người dùng và hạn dùng |
| Token | Bên gọi trình bày bằng chứng hoặc quyền truy cập nào? | Access token do dịch vụ danh tính cấp |

Mã phiên cũng là một loại giá trị mang thông tin xác thực. Access token có thể là một chuỗi ngẫu nhiên hoặc có cấu trúc, và cũng có thể được đặt trong cookie. Vì vậy, câu hỏi “cookie hay JWT?” chưa đủ chính xác. Cần tách ít nhất ba quyết định:

1. **Trạng thái nằm ở đâu?** Trong kho phiên phía máy chủ, trong dữ liệu đã ký ở phía khách, hoặc kết hợp cả hai.
2. **Giá trị được gửi thế nào?** Tự động qua cookie của trình duyệt hay được ứng dụng chủ động gắn vào `Authorization`.
3. **Bên nhận xác nhận và thu hồi ra sao?** Tra cứu kho trạng thái, xác minh token theo hợp đồng, kiểm tra trạng thái thu hồi, hoặc phối hợp các cách này.

WSGI và ASGI là giao diện chạy ứng dụng, không phải cơ chế xác thực. Chuyển từ WSGI sang ASGI không tự biến session thành token, cũng không tự giải quyết hết hạn hay phân quyền.

## 2. Ba mô hình cần hiểu trước khi lựa chọn

### 2.1. Session lưu phía máy chủ

Mô hình điển hình cho website cùng origin:

```mermaid
sequenceDiagram
    participant B as Trình duyệt
    participant A as Ứng dụng Python
    participant F as Xác thực framework
    participant S as Kho phiên dùng chung
    participant P as Chính sách tài nguyên
    B->>A: Gửi thông tin đăng nhập qua HTTPS
    A->>F: Xác thực chủ thể
    F-->>A: Chủ thể hợp lệ
    A->>S: Tạo hoặc đổi phiên có hạn dùng
    S-->>A: Mã tham chiếu phiên
    A-->>B: Đặt cookie được bảo vệ
    B->>A: Yêu cầu sau kèm cookie
    A->>S: Tra cứu phiên và kiểm tra hạn
    S-->>A: Chủ thể và ngữ cảnh còn hiệu lực
    A->>P: Kiểm tra hành động và tài nguyên
    P-->>A: Quyết định cho phép hoặc từ chối
    A-->>B: Kết quả theo quyết định quyền
```

Cookie chỉ cần chứa mã tham chiếu khó đoán. Dữ liệu phiên tối thiểu có thể gồm định danh người dùng, thời điểm xác thực và các mốc hết hạn. Không cần chép hồ sơ người dùng, mật khẩu hoặc toàn bộ quyền vào cookie.

Mô hình này thuận lợi khi cần kết thúc một phiên hoặc tất cả phiên của người dùng theo chính sách. Đổi lại, ứng dụng phụ thuộc vào độ sẵn sàng, độ trễ và tính nhất quán của kho phiên. Khi chạy nhiều worker, các worker cần truy cập được cùng trạng thái phiên.

Đừng nhầm “cookie phiên của trình duyệt”, tức cookie không có hạn lưu bền rõ ràng, với “phiên đăng nhập lưu ở máy chủ”. Chúng là hai khía cạnh riêng; hạn hợp lệ vẫn phải được thực thi ở phía máy chủ.

### 2.2. Dữ liệu phiên nằm trong cookie có chữ ký

Một số framework cung cấp backend lưu dữ liệu phiên trong cookie đã ký. Cách này giảm nhu cầu tra cứu kho phiên cho từng yêu cầu, nhưng có các đánh đổi:

- Chữ ký bảo vệ tính toàn vẹn, không đồng nghĩa dữ liệu được mã hóa.
- Dữ liệu phải nhỏ và phù hợp để phía khách có thể đọc được.
- Việc thu hồi riêng một phiên trước hạn không có sẵn chỉ nhờ chữ ký; cần cơ chế bổ sung nếu nghiệp vụ yêu cầu.
- Thay khóa ký ảnh hưởng tới tập phiên phụ thuộc khóa, nên không thay thế cho quản lý từng thiết bị.

Django phân biệt rõ session lưu ở cơ sở dữ liệu và backend cookie có chữ ký. Cần đọc đúng backend đang cấu hình, không suy ra nơi lưu dữ liệu từ việc thấy trình duyệt có cookie. [Tài liệu session của Django](https://docs.djangoproject.com/en/5.2/topics/http/sessions/).

### 2.3. Access token: opaque hoặc có cấu trúc

**Opaque token** là giá trị không có ý nghĩa nghiệp vụ để bên gọi tự giải mã. API xác nhận nó bằng kho trạng thái hoặc dịch vụ xác nhận token. Đây không phải một lựa chọn “kém hiện đại”; nó phù hợp khi muốn kiểm soát tập trung trạng thái và thu hồi.

**JWT** là định dạng chứa các claim. JWT có chữ ký có thể được kiểm tra cục bộ khi API có khóa và cấu hình tin cậy phù hợp. Dữ liệu chỉ được mã hóa biểu diễn không vì thế trở thành bí mật. Không đưa thông tin nhạy cảm vào JWT có chữ ký chỉ vì chuỗi trông khó đọc.

Với JWT, dùng thư viện được duy trì và cấu hình cố định bên xác minh: thuật toán được chấp nhận, bên phát hành, bên nhận, hạn dùng và loại token. Không coi thao tác giải mã payload là xác thực. API vẫn phải kiểm tra quyền đối với tài nguyên cụ thể. [JWT Best Current Practices, RFC 8725](https://www.rfc-editor.org/rfc/rfc8725.html).

Bearer token cho phép bên nắm giữ trình bày token để được xem xét truy cập trong phạm vi được cấp. Nó phải được bảo vệ như thông tin xác thực, dù token là opaque hay JWT. Không đặt token trong URL, thông báo lỗi, bản ghi log hoặc dữ liệu phân tích.

## 3. Thiết kế vòng đời trước khi viết hàm đăng nhập

Một thiết kế chỉ có “cấp token” mà thiếu “hết hạn thế nào” và “đăng xuất có tác dụng gì” là chưa hoàn chỉnh.

### 3.1. Các mốc thời gian khác nhau

| Mốc hoặc thao tác | Ý nghĩa | Câu hỏi cần chốt |
| --- | --- | --- |
| Hết hạn do không hoạt động | Phiên kết thúc nếu không có hoạt động hợp lệ trong một khoảng | Hoạt động nào được tính, có cập nhật ở mọi yêu cầu không? |
| Hết hạn tuyệt đối | Giới hạn tính từ lúc tạo hoặc xác thực lại | Người dùng có phải đăng nhập lại dù đang dùng liên tục không? |
| Hết hạn access token | Token không còn được API chấp nhận sau hạn dùng | Client xử lý hết hạn và yêu cầu lại như thế nào? |
| Xác thực lại | Yêu cầu bằng chứng mới trước thao tác nhạy cảm | Có cần cho đổi mật khẩu, thay quyền hay cấu hình thanh toán không? |
| Thu hồi | Kết thúc hiệu lực theo sự kiện, không chờ hết hạn | Tác dụng ngay hay sau một độ trễ đã công bố? |

Ví dụ minh họa chính sách: website nội bộ cho phép không hoạt động tối đa 30 phút và phiên tồn tại tối đa 8 giờ. Đây là hai điều kiện đồng thời, không phải cứ có yêu cầu mới thì kéo dài mãi. Các con số chỉ là dữ kiện thiết kế mẫu, không phải chuẩn áp dụng cho mọi ứng dụng.

Với phiên lưu phía máy chủ, có thể lưu `created_at`, `last_seen_at` và trạng thái thu hồi. Nếu hạn không hoạt động là 30 phút, hạn tuyệt đối là 8 giờ, thời điểm kết thúc hiệu lực là mốc sớm hơn trong hai hạn. Cần quy định khoảng cập nhật `last_seen_at` để cân bằng số lần ghi và độ chính xác; đồng hồ máy chủ phải thống nhất.

### 3.2. Trình tự vòng đời

1. **Xác thực thành công:** dùng API đăng nhập của framework để gắn chủ thể vào phiên và đổi định danh phiên phù hợp. Không dùng mã người dùng làm mã phiên.
2. **Mỗi yêu cầu:** xác nhận phiên hoặc token còn hiệu lực, xác định chủ thể, rồi kiểm tra quyền hành động và phạm vi tài nguyên.
3. **Thay đổi quyền hoặc trạng thái tài khoản:** quyết định yêu cầu tiếp theo cần đọc trạng thái mới ngay hay chấp nhận một cửa sổ trễ. Quyền đã chép vào token không tự cập nhật.
4. **Làm mới:** chỉ kéo dài khi đúng chính sách. Làm mới không phải cách bỏ qua hạn tuyệt đối hoặc yêu cầu xác thực lại.
5. **Đăng xuất:** kết thúc trạng thái xác thực liên quan và dọn bản sao phía khách. Với session máy chủ, cần vô hiệu hóa bản ghi phiên, không chỉ ẩn giao diện.
6. **Dọn dữ liệu:** xóa bản ghi hết hạn theo lịch, nhưng không dựa vào lịch dọn để quyết định một phiên còn hợp lệ hay không.

Trong OAuth, access token dùng để gọi tài nguyên; refresh token dùng để xin access token mới ở máy chủ cấp quyền, không gửi refresh token tới API nghiệp vụ. Nếu cấp refresh token cho public client, phải dùng ràng buộc với bên gửi hoặc cơ chế luân chuyển theo chính sách của máy chủ cấp quyền. Hãy để thư viện và nhà cung cấp danh tính thực hiện giao thức này thay vì tự phát minh. [OAuth 2.0 Security BCP, RFC 9700](https://www.rfc-editor.org/rfc/rfc9700.html).

JWT được kiểm tra cục bộ thường vẫn hợp lệ tới hạn nếu API không tham khảo trạng thái thu hồi bổ sung. Xóa token ở client chỉ dọn bản sao tại client đó. Vì vậy, cần phân biệt đăng xuất khỏi ứng dụng, thu hồi refresh token, thu hồi từng thiết bị và kết thúc phiên SSO tại nhà cung cấp danh tính. Không hứa “đăng xuất mọi nơi ngay lập tức” nếu kiến trúc chưa thực hiện được.

## 4. Bảo vệ đúng theo cách trình bày thông tin xác thực

### 4.1. Cookie cần thuộc tính và phạm vi phù hợp

| Thuộc tính | Vai trò | Giới hạn cần nhớ |
| --- | --- | --- |
| `Secure` | Chỉ gửi cookie qua kết nối HTTPS theo quy tắc trình duyệt | Không tự bật HTTPS cho hệ thống |
| `HttpOnly` | Không cho JavaScript đọc cookie qua API cookie thông thường | Không thay thế việc phòng chống mã script không tin cậy |
| `SameSite` | Giới hạn một số ngữ cảnh gửi cookie giữa các site | Không phải toàn bộ cơ chế chống CSRF |
| `Domain`, `Path` | Giới hạn phạm vi gửi cookie | Nên chọn hẹp theo nhu cầu ứng dụng |
| `Max-Age`, `Expires` | Điều khiển thời gian lưu cookie phía khách | Không thay cho kiểm tra hạn ở máy chủ |

Các thuộc tính này kiểm soát những khía cạnh khác nhau; không có một cờ duy nhất giải quyết tất cả. [Hướng dẫn cookie của MDN](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Cookies).

Ứng dụng dùng cookie xác thực cần giữ cơ chế CSRF của framework cho các thao tác thay đổi trạng thái, kể cả đăng nhập và đăng xuất. Không thực hiện thay đổi dữ liệu bằng `GET`; biểu mẫu và yêu cầu JavaScript phải gửi bằng chứng CSRF theo cơ chế framework quy định. [Cơ chế CSRF của Django](https://docs.djangoproject.com/en/5.2/ref/csrf/).

Không tắt `HttpOnly` của cookie đăng nhập để frontend “đọc trạng thái”. Frontend có thể nhận thông tin người dùng cần hiển thị từ phản hồi được phép, thay vì đọc bí mật phiên. Mã hóa đầu ra, kiểm soát nội dung script và xử lý dữ liệu đầu vào vẫn cần thiết dù cookie không đọc được từ JavaScript. [Tổng quan bảo vệ ứng dụng Django](https://docs.djangoproject.com/en/5.2/topics/security/).

### 4.2. Header bearer và lưu trữ phía khách

Ứng dụng chủ động gắn access token vào header có cách vận hành khác với cookie tự gửi, nhưng không vì thế miễn nhiễm mọi rủi ro. Cần TLS, giới hạn phạm vi và thời hạn, bảo vệ nơi lưu, đồng thời che thông tin xác thực khỏi log và hệ thống theo dõi lỗi.

Trong trình duyệt, không mặc định lưu token dài hạn vào `localStorage`. Nếu chỉ giữ trong bộ nhớ, token mất khi tải lại trang và cần một thiết kế phiên hoặc cấp lại rõ ràng. Nếu giữ trong cookie, lại phải áp dụng các quy tắc bảo vệ cookie. Không có chỗ lưu nào thay cho thiết kế vòng đời.

**CORS không xác thực người dùng và không cấp quyền nghiệp vụ.** Origin là bộ gồm scheme, host và port; site phục vụ quy tắc `SameSite` là khái niệm khác. Hai frontend/backend khác origin chưa chắc khác site. Khi buộc phải giao tiếp khác origin bằng cookie, cần cấu hình origin được phép, chế độ gửi credentials và CSRF một cách nhất quán; khi khác site, còn phụ thuộc chính sách cookie của trình duyệt. Không giải quyết khó khăn triển khai bằng cách mở rộng mọi origin hoặc mọi miền cookie.

## 5. Chọn theo kiểu ứng dụng và ranh giới tin cậy

Bảng sau là điểm khởi đầu để lập luận, không phải quy tắc “một framework tương ứng một kiểu token”.

| Kiểu ứng dụng | Điểm khởi đầu hợp lý | Lý do chính | Nghĩa vụ vận hành |
| --- | --- | --- | --- |
| Website Python render HTML, cùng origin | Session máy chủ và cookie được bảo vệ | Tích hợp đăng nhập, CSRF, thu hồi và quyền thuận tiện | Kho phiên dùng chung, hết hạn, dọn dữ liệu |
| SPA có backend do cùng đội kiểm soát | Cân nhắc BFF và session trình duyệt | Giữ token gọi API ở phía máy chủ | BFF kiểm tra quyền, bảo vệ cookie và CSRF |
| SPA buộc gọi trực tiếp API đã có OAuth | Access token theo thư viện OAuth phù hợp | Khớp hợp đồng với API và nhà cung cấp danh tính | Quản lý lưu trữ, làm mới, logout và CORS |
| Ứng dụng di động | Access token, luồng đăng nhập hệ thống phù hợp | Không phụ thuộc cookie của website | Dùng kho bảo mật của hệ điều hành, thu hồi theo thiết bị |
| CLI có người dùng tương tác | Luồng đăng nhập được dịch vụ hỗ trợ, chẳng hạn device authorization | Không bắt công cụ giữ mật khẩu tài khoản | Kho thông tin xác thực của hệ điều hành, hạn dùng và thu hồi |
| Dịch vụ hoặc tác vụ nền chạy tự động | Danh tính máy/workload, token có scope hẹp | Không mượn phiên đăng nhập cá nhân | Cấp quyền tối thiểu, luân chuyển và kiểm toán |
| API cho đối tác | Hợp đồng xác thực độc lập, thường qua máy chủ cấp quyền | Có audience, scope và chính sách đối tác rõ ràng | Quản lý bên gọi, giới hạn sử dụng và thu hồi |

**BFF (Backend for Frontend)** là backend phục vụ một frontend cụ thể. Trong một thiết kế BFF, trình duyệt giữ cookie phiên; BFF giữ access token và refresh token nếu có, rồi gọi API thay cho frontend. Như vậy, “session hay token” có thể có đáp án là dùng cả hai tại hai ranh giới khác nhau. BFF vẫn phải bảo vệ phiên trình duyệt, chống CSRF và kiểm tra các yêu cầu chuyển tiếp. Các thành phần OAuth phía máy chủ vẫn phải tuân theo chính sách bảo vệ token và làm mới của [OAuth 2.0 Security BCP, RFC 9700](https://www.rfc-editor.org/rfc/rfc9700.html).

Đối với đăng nhập qua nhà cung cấp danh tính, phân biệt **OIDC** phục vụ xác thực danh tính với **OAuth** phục vụ ủy quyền truy cập. Không thay access token của API bằng ID token. Dùng thư viện hỗ trợ luồng của nhà cung cấp, thường là Authorization Code kèm PKCE đối với client tương tác phù hợp; không tự xây chuỗi trao đổi giao thức bằng các đoạn mã rời rạc.

### Bộ câu hỏi để ra quyết định

- Chỉ có trình duyệt hay còn mobile, CLI và đối tác? Các bên gọi có cùng ranh giới tin cậy không?
- Có yêu cầu ngắt truy cập ngay khi khóa tài khoản hoặc đổi quyền không? Độ trễ chấp nhận được là bao nhiêu?
- Có cần xem và kết thúc từng phiên thiết bị không?
- Ai vận hành kho phiên, khóa ký, nhà cung cấp danh tính và lịch dọn dữ liệu?
- Một lần tra cứu trạng thái có thực sự là nút thắt đã đo được chưa?
- Khi kho phiên hoặc nhà cung cấp danh tính tạm ngừng, hệ thống phản hồi thế nào?

Ví dụ, công cụ quản trị nội bộ cần khóa tài khoản có tác dụng ngay và do một đội vận hành có thể chọn session máy chủ dù ứng dụng có nhiều worker. Ngược lại, nhiều API độc lập cần xác minh cục bộ và chấp nhận cửa sổ hết hạn có thể phù hợp với access token có cấu trúc. Đây là suy luận từ yêu cầu vận hành, không phải kết luận rằng JWT luôn nhanh hơn hay session không mở rộng được.

## 6. Sản phẩm mẫu: phiên Django và kiểm thử vòng đời cục bộ

**Bối cảnh và đầu vào:** Một website Django render HTML, cùng origin, có bốn worker và kho phiên cơ sở dữ liệu dùng chung. Môi trường triển khai có HTTPS; dự án học tập dùng user mặc định, backend xác thực mặc định và database kiểm thử riêng. Ca mẫu cần chứng minh đăng nhập đúng chủ thể, giới hạn phiên mẫu 15 phút và kết thúc phiên hiện tại. Hạn cookie mặc định trong cấu hình triển khai là 30 phút; ca kiểm thử chủ động đặt hạn riêng 15 phút để minh họa chính sách theo phiên.

**Luồng đầu-cuối:** Cấu hình backend phiên → tạo tài khoản fixture → xác thực bằng API framework → đăng nhập → lưu và đọc lại danh tính/hạn phiên → đăng xuất → kiểm tra bản ghi phiên đã bị xóa. Sản phẩm bàn giao gồm cấu hình tham khảo và một file test hoàn chỉnh dưới đây; tất cả yêu cầu trong test là đối tượng trong tiến trình, không phải yêu cầu tới endpoint thật.

### 6.1. Cấu hình tham khảo cho website Django cùng origin

Đoạn cấu hình sau dành cho môi trường triển khai có HTTPS. Đây là phần bổ sung vào dự án Django đã có, không phải toàn bộ `settings.py`:

```python
# settings/production.py
SESSION_ENGINE = "django.contrib.sessions.backends.db"
SESSION_COOKIE_SECURE = True
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_DOMAIN = None
SESSION_COOKIE_PATH = "/"
SESSION_COOKIE_AGE = 30 * 60

CSRF_COOKIE_SECURE = True
CSRF_COOKIE_SAMESITE = "Lax"
```

`Domain = None` giữ cookie ở phạm vi host thay vì chủ động chia sẻ cho mọi tên miền con. `Lax` là lựa chọn khởi đầu cho ví dụ cùng origin, không phải yêu cầu cho mọi tích hợp. Hạn 30 phút ở đây không tự triển khai đồng thời hạn không hoạt động và hạn tuyệt đối. [Tham chiếu cấu hình session và CSRF của Django](https://docs.djangoproject.com/en/5.2/ref/settings/).

Dự án cần các ứng dụng `auth`, `contenttypes`, `sessions`, các bảng dữ liệu tương ứng và middleware chuẩn. Giữ `SessionMiddleware` trước `AuthenticationMiddleware`, cùng `CsrfViewMiddleware` theo cấu hình chuẩn của dự án. Thao tác đăng nhập/đăng xuất dùng API hoặc view có sẵn; không tự ghi định danh người dùng vào cookie để thay thế chúng. [Hệ thống xác thực của Django](https://docs.djangoproject.com/en/5.2/topics/auth/default/).

### 6.2. Kiểm thử chỉ trong tiến trình, không mở máy chủ

Ví dụ giả định dự án học tập dùng user mặc định của Django, database thử nghiệm cục bộ và backend xác thực mặc định. Nếu dự án dùng user tùy biến, cần điều chỉnh fixture theo các trường bắt buộc của model đó.

`RequestFactory` chỉ tạo đối tượng yêu cầu trong bộ nhớ và không tự chạy middleware; bởi vậy test gắn session một cách tường minh. Không có kết nối HTTP, dịch vụ danh tính thật hoặc endpoint sản xuất trong ví dụ. [RequestFactory của Django](https://docs.djangoproject.com/en/5.2/topics/testing/advanced/#django.test.RequestFactory).

```python
# tests/test_session_lifecycle.py
import secrets

from django.contrib.auth import authenticate, get_user, get_user_model
from django.contrib.auth import login, logout
from django.contrib.sessions.backends.db import SessionStore
from django.test import RequestFactory, TestCase, override_settings


@override_settings(
    SESSION_ENGINE="django.contrib.sessions.backends.db",
    AUTHENTICATION_BACKENDS=[
        "django.contrib.auth.backends.ModelBackend",
    ],
)
class SessionLifecycleTests(TestCase):
    def setUp(self):
        self.factory = RequestFactory()
        self.fixture_password = secrets.token_urlsafe(32)
        self.fixture_user = get_user_model().objects.create_user(
            username="local-session-fixture",
            password=self.fixture_password,
        )

    def authenticated_request(self):
        # Đường dẫn chỉ là nhãn của đối tượng yêu cầu cục bộ.
        request = self.factory.post("/__local_session_fixture__/")
        request.session = SessionStore()
        user = authenticate(
            request,
            username=self.fixture_user.username,
            password=self.fixture_password,
        )
        self.assertIsNotNone(user)
        login(request, user)
        request.session.set_expiry(15 * 60)
        request.session.save()
        return request

    def test_successful_login_stores_authenticated_identity(self):
        request = self.authenticated_request()
        self.assertTrue(get_user(request).is_authenticated)
        self.assertEqual(get_user(request).pk, self.fixture_user.pk)
        self.assertTrue(
            SessionStore().exists(request.session.session_key)
        )

    def test_session_has_a_bounded_lifetime(self):
        request = self.authenticated_request()
        remaining = request.session.get_expiry_age()
        self.assertGreater(remaining, 0)
        self.assertLessEqual(remaining, 15 * 60)

    def test_logout_removes_current_server_session(self):
        request = self.authenticated_request()
        current_key = request.session.session_key
        logout(request)
        self.assertIsNone(request.session.session_key)
        self.assertFalse(SessionStore().exists(current_key))
        self.assertFalse(get_user(request).is_authenticated)

    def test_repeated_logout_keeps_request_anonymous(self):
        request = self.authenticated_request()
        logout(request)
        logout(request)
        self.assertIsNone(request.session.session_key)
        self.assertFalse(get_user(request).is_authenticated)
```

Mật khẩu chỉ là dữ liệu fixture sinh trong test, không in ra và không dùng ở hệ thống thật. `secrets` dành cho dữ liệu ngẫu nhiên cần tính bảo mật; không thay bằng `random`. [Thư viện `secrets` của Python](https://docs.python.org/3/library/secrets.html).

Các kiểm tra trên xác nhận bốn hợp đồng nhỏ: framework đã gắn đúng danh tính sau xác thực hợp lệ; phiên có hạn đã cấu hình; đăng xuất xóa phiên máy chủ hiện tại; và đăng xuất lặp lại vẫn giữ trạng thái ẩn danh. Chúng không kiểm tra trình duyệt, cookie trên đường truyền, CSRF hoặc cấu hình reverse proxy. Trong bộ kiểm thử dự án, bổ sung kiểm tra tích hợp cục bộ cho những phần đó, với dữ liệu giả và không gọi dịch vụ thật. Không xem bộ test vòng đời này là chứng nhận bảo mật toàn hệ thống.

### 6.3. Phân tích thiết kế và tiêu chí nghiệm thu

1. **Dùng `authenticate`, `login`, `logout` thay vì tự tạo cơ chế phiên:** framework xử lý liên kết danh tính và quản lý định danh phiên. Test kiểm tra hợp đồng công khai, không phụ thuộc vào cấu trúc bí mật bên trong cookie.
2. **Chọn backend cơ sở dữ liệu thay vì bộ nhớ từng worker:** các worker triển khai đọc cùng một trạng thái; việc xóa phiên hiện tại có ý nghĩa ở cấp kho dùng chung. `TestCase` dùng database thử nghiệm riêng, không chứng minh hiệu năng hoặc tính sẵn sàng của kho sản xuất.
3. **Đặt hạn phiên tường minh trong fixture:** kiểm tra `0 < remaining <= 900` chứng minh cấu hình có giới hạn mà không cần chờ thực tế 15 phút. Đây là kiểm tra hạn đã đặt, chưa chứng minh đầy đủ chính sách không hoạt động 30 phút cộng hạn tuyệt đối 8 giờ ở phần lý thuyết.
4. **Tách danh tính khỏi quyền:** `is_authenticated` và đúng khóa người dùng chỉ là đầu vào cho quyết định quyền. Khi tích hợp vào ứng dụng, view hoặc service còn phải đối chiếu hành động, bản ghi và tenant hiện hành.

**Nhánh biên:** Một thao tác đăng xuất có thể được xử lý lần nữa khi đối tượng yêu cầu đã ẩn danh. Test thứ tư yêu cầu không có phiên mới và danh tính vẫn ẩn danh; ứng dụng không cần tạo lại phiên xác thực chỉ để hiển thị màn hình đã đăng xuất.

| Đầu ra cần đạt khi chạy bằng test runner của dự án học tập | Bằng chứng trong file test |
| --- | --- |
| Đúng tài khoản fixture và có bản ghi phiên sau đăng nhập | `test_successful_login_stores_authenticated_identity` |
| Hạn còn lại dương và không vượt 900 giây | `test_session_has_a_bounded_lifetime` |
| Bản ghi phiên hiện tại không còn sau đăng xuất | `test_logout_removes_current_server_session` |
| Đăng xuất lặp lại không tạo phiên xác thực | `test_repeated_logout_keeps_request_anonymous` |

Bảng là tiêu chí đầu ra mong đợi, không phải báo cáo đã chạy test. Khi dùng fixture này, giữ nguyên middleware bảo vệ của dự án; không tắt cơ chế framework để đạt kết quả mong muốn.

## 7. Hệ quả đối với triển khai, API và tác vụ nền

### Chạy nhiều tiến trình hoặc nhiều máy

Không đặt trạng thái phiên đăng nhập sản xuất trong một biến `dict` toàn cục của ứng dụng. Các worker WSGI/ASGI có bộ nhớ riêng; khởi động lại làm mất bộ nhớ đó. Kho phiên dùng chung cần có hạn, kiểm soát truy cập, dung lượng và kế hoạch dọn dữ liệu. Sticky session có thể ảnh hưởng định tuyến, nhưng không thay cho một thiết kế lưu trạng thái và khôi phục rõ ràng.

Với API xác minh JWT cục bộ, cần phân phối và luân chuyển khóa tin cậy có kiểm soát, đồng bộ đồng hồ, đo lỗi xác minh và quy định thời gian cache khóa. “Không tra cứu phiên trên mỗi yêu cầu” không có nghĩa hệ thống không còn trạng thái vận hành.

### Không trộn danh tính với quyền

Phiên hoặc token hợp lệ mới giúp xác định chủ thể và ngữ cảnh đã được chứng minh. Trước khi đọc hay ghi một bản ghi, API còn phải kiểm tra chủ thể được phép làm gì trên bản ghi đó, trong tenant nào. Scope rộng như “đọc báo cáo” không tự cho quyền đọc mọi báo cáo của mọi tổ chức.

Trả lời lỗi cần nhất quán: API thường dùng `401` khi thiếu hoặc không chấp nhận thông tin xác thực, và `403` khi đã xác thực nhưng không đủ quyền; website HTML có thể chuyển tới trang đăng nhập theo hợp đồng riêng. Không trả token, cookie hoặc chi tiết bí mật trong nội dung lỗi.

### Tác vụ nền có vòng đời khác yêu cầu HTTP

Khi xếp một công việc vào hàng đợi, không nhét cookie hoặc refresh token của trình duyệt vào payload. Ghi chủ thể khởi tạo, định danh công việc và dữ kiện nghiệp vụ tối thiểu. Worker chạy bằng danh tính dịch vụ có phạm vi phù hợp; quyền đối với thao tác phải được kiểm tra theo chính sách tại lúc nhận và/hoặc lúc thực thi đã xác định rõ.

Nếu công việc cần gọi dịch vụ khác thay mặt người dùng, thiết kế ủy quyền phải hỗ trợ đúng nhu cầu đó và bảo vệ token trong thành phần chuyên trách phía máy chủ. Không giả định phiên web còn sống suốt thời gian chờ hàng đợi.

### Đưa cấu hình xác thực vào quy trình phát hành

Trước khi phát hành, đối chiếu cấu hình môi trường: HTTPS và proxy tin cậy, kho phiên hoặc khóa xác minh, giá trị cookie, danh sách origin, chính sách hết hạn và cơ chế thu hồi. Không đóng gói khóa bí mật trong mã nguồn hoặc artifact. Quan sát số lượng đăng nhập, hết hạn và lỗi kho phiên bằng mã sự kiện đã lược bỏ bí mật; không ghi toàn bộ header yêu cầu để tiện chẩn đoán.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Chọn “JWT thay cookie” mà chưa mô tả client và nơi lưu trạng thái | Trộn định dạng giá trị với cách vận chuyển; nhóm không thống nhất việc hết hạn và đăng xuất | Tách quyết định thành ba cột: nơi lưu trạng thái, cách gửi, cách xác nhận/thu hồi. Ví dụ website cùng origin bắt đầu với cookie tham chiếu phiên máy chủ |
| Đưa dữ liệu bí mật vào cookie có chữ ký hoặc JWT có chữ ký | Nhầm toàn vẹn với bảo mật nội dung; phía giữ giá trị có thể đọc payload | Chỉ giữ dữ liệu tối thiểu phù hợp với phía khách; cất bí mật ở thành phần máy chủ chuyên trách, không tự thêm cơ chế mật mã |
| Xóa cookie ở client rồi thông báo đã thu hồi tất cả phiên | Chỉ dọn một bản sao, không kết thúc trạng thái máy chủ hoặc hiệu lực token khác | Với session máy chủ, dùng logout của framework và cơ chế quản lý tập phiên theo người dùng khi cần; với token, thực hiện chính sách thu hồi của nhà cung cấp và công bố độ trễ |
| Chỉ đặt `Max-Age` hoặc chỉ đợi lịch dọn bản ghi | Thời gian lưu cookie và dọn dữ liệu không quyết định hiệu lực của yêu cầu hiện tại | Kiểm tra hạn tại bên xác nhận; tách hạn không hoạt động và hạn tuyệt đối, kiểm thử mốc đúng hạn bằng dữ kiện thời gian cục bộ |
| Đặt `SameSite` rồi bỏ CSRF, hoặc coi CORS là kiểm tra quyền | Các cơ chế có mục đích khác nhau; thao tác thay đổi trạng thái thiếu bảo vệ hoặc quyền tài nguyên không được kiểm tra | Giữ middleware CSRF, gửi bằng chứng theo framework, dùng phương thức phù hợp và kiểm tra quyền/tenant tại view hoặc service |
| Dùng `dict` trong worker làm kho phiên sản xuất | Bộ nhớ tách giữa tiến trình và mất khi khởi động lại; cùng người dùng có trạng thái không nhất quán | Chọn backend phiên dùng chung có TTL, kiểm soát truy cập và dọn dữ liệu; kiểm chứng cấu hình tất cả worker trỏ cùng kho |
| Ghi toàn bộ header hoặc đính kèm phiên web vào payload công việc | Log và hàng đợi giữ thông tin xác thực không cần thiết; vòng đời công việc bị gắn sai vào trình duyệt | Lược bỏ cookie/header xác thực khỏi log; payload chỉ chứa dữ kiện nghiệp vụ và chủ thể khởi tạo, worker dùng danh tính dịch vụ có quyền tối thiểu |

## Bài thực hành

### Bài 1. Tách trạng thái và cách vận chuyển

Đầu vào là ba mô tả độc lập, không có giá trị thông tin xác thực thật:

- A: Website gửi cookie chứa mã tham chiếu; backend tra cứu bản ghi phiên trong cơ sở dữ liệu ở mỗi yêu cầu.
- B: Website dùng backend session lưu dữ liệu trong cookie có chữ ký của framework; không có kho thu hồi từng phiên bổ sung.
- C: Mobile chủ động gắn access token opaque do nhà cung cấp danh tính cấp vào header `Authorization`; API dùng dịch vụ xác nhận token.

**Đầu ra:** Lập bảng ba hàng với các cột cách vận chuyển, nơi xác nhận/trạng thái, khả năng kết thúc riêng phiên trước hạn và bước kiểm tra quyền còn phải làm. Không chọn cơ chế chỉ dựa vào tên “cookie” hoặc “token”.

### Bài 2. Tính hạn có hiệu lực

Một chính sách minh họa quy định hạn không hoạt động 30 phút, hạn tuyệt đối 8 giờ, và phiên không còn hiệu lực khi `now >= deadline`. Mọi mốc dùng cùng múi giờ, cùng ngày; bỏ qua độ trễ cập nhật để tính tay:

- Phiên A: tạo lúc 08:00, hoạt động hợp lệ gần nhất lúc 15:45; đánh giá lúc 15:59 và 16:00.
- Phiên B: tạo lúc 10:00, hoạt động hợp lệ gần nhất lúc 11:00; đánh giá lúc 11:31.

**Đầu ra:** Tính hai hạn thành phần, hạn kết thúc sớm nhất và quyết định hiệu lực ở từng thời điểm. Giải thích vì sao yêu cầu mới không được tự kéo dài quá hạn tuyệt đối.

### Bài 3. Kiểm thử khôi phục phiên qua yêu cầu cục bộ kế tiếp

Đầu vào là lớp `SessionLifecycleTests` ở sản phẩm mẫu, trong đó `authenticated_request()` đã tạo và lưu một phiên đăng nhập hợp lệ. Cần thêm một test mới, không trùng bốn test đã có: tạo đối tượng yêu cầu thứ hai bằng `RequestFactory`, nạp phiên đã lưu bằng backend `SessionStore`, rồi đọc danh tính qua `get_user`.

**Đầu ra:** Viết một phương thức test hoàn chỉnh chứng minh đối tượng yêu cầu mới nhận đúng tài khoản fixture từ phiên đã lưu. Không mở máy chủ, không tự tạo giá trị mã phiên, không in dữ liệu phiên; dùng định danh do framework vừa cấp trong cùng test. Nêu giới hạn: test này chưa kiểm tra cookie trình duyệt hoặc middleware HTTP.

### Bài 4. Thiết kế ba thành phần độc lập

Một đội phát triển có ba thành phần độc lập:

- Website Django render HTML cho nhân viên, chạy bốn worker. Khi khóa tài khoản, yêu cầu mới phải ngừng truy cập ngay theo chính sách của hệ thống.
- Ứng dụng di động cần gọi API qua một nhà cung cấp danh tính đã có. Người dùng cần xem và kết thúc đăng nhập theo thiết bị.
- Worker xử lý báo cáo từ hàng đợi. Công việc có thể bắt đầu sau khi phiên web của người gửi đã hết hạn.

**Đầu ra:** Với từng thành phần, ghi loại chủ thể, cách trình bày thông tin xác thực, nơi lưu trạng thái, điều kiện hết hạn/thu hồi, cách kiểm tra quyền và một kiểm thử vòng đời cục bộ. Nêu cách xử lý khi kho phiên hoặc dịch vụ xác nhận tạm ngừng. Không tạo token thật hoặc gọi nhà cung cấp danh tính.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Có thể đối chiếu như sau:

| Ca | Vận chuyển | Xác nhận và trạng thái | Kết thúc trước hạn | Kiểm tra quyền tiếp theo |
| --- | --- | --- | --- | --- |
| A | Cookie tự gửi theo phạm vi trình duyệt | Tra cứu bản ghi phiên máy chủ | Vô hiệu hóa bản ghi phiên, bảo đảm các worker đọc cùng kho | Kiểm tra hành động, tài nguyên và tenant với chủ thể hiện tại |
| B | Cookie tự gửi theo phạm vi trình duyệt | Framework xác nhận chữ ký/hạn; dữ liệu phiên nằm phía khách | Không có thu hồi riêng phiên tức thời chỉ nhờ chữ ký; cần cơ chế bổ sung nếu đó là yêu cầu | Vẫn kiểm tra quyền tài nguyên, không coi dữ liệu cookie là quyền luôn cập nhật |
| C | Client gắn header bearer | Dịch vụ xác nhận token và trạng thái phía cấp/xác nhận | Theo chính sách nhà cung cấp và cache của API; phải chốt thời gian có tác dụng | Kiểm tra scope phù hợp cùng quyền bản ghi/tenant |

Cookie không xác định nơi lưu trạng thái; access token opaque vẫn có thể cần trạng thái tập trung. Do đó các cột phải được quyết định riêng.

**Bài 2.** A có hạn không hoạt động là 16:15, hạn tuyệt đối 16:00, nên deadline là 16:00. Phiên còn hiệu lực lúc 15:59 và hết hiệu lực đúng 16:00. B có hạn không hoạt động 11:30, hạn tuyệt đối 18:00, nên deadline là 11:30 và đã hết hiệu lực lúc 11:31. Mỗi yêu cầu phải xét cả hai điều kiện; cập nhật hoạt động chỉ dịch hạn không hoạt động, không đổi mốc tạo phiên dùng cho hạn tuyệt đối.

**Bài 3.** Thêm phương thức sau vào lớp test đã cho:

```python
    def test_persisted_session_restores_identity(self):
        first = self.authenticated_request()
        next_request = self.factory.get("/__local_session_fixture__/")
        next_request.session = SessionStore(
            session_key=first.session.session_key,
        )
        restored_user = get_user(next_request)
        self.assertTrue(restored_user.is_authenticated)
        self.assertEqual(restored_user.pk, self.fixture_user.pk)
```

Đối tượng `SessionStore` mới buộc việc lấy dữ liệu dựa trên phiên đã lưu thay vì dùng nguyên đối tượng yêu cầu ban đầu. Đây là kiểm thử vòng đời trong tiến trình bằng mã phiên hợp lệ vừa được cấp; nó không chứng minh các thuộc tính cookie, CSRF hoặc thứ tự middleware trên đường HTTP.

**Bài 4.** Ba thiết kế có thể là:

- **Website:** Session máy chủ qua cookie là điểm khởi đầu hợp lý; kho phiên dùng chung cho bốn worker. Muốn khóa tài khoản tác dụng ngay phải thực thi trạng thái tài khoản và quyền hiện tại ở các yêu cầu mới, không chỉ xóa cookie ở một trình duyệt. Kiểm thử đăng nhập và kết thúc phiên bằng fixture cục bộ, cùng quyết định quyền sau khi fixture tài khoản chuyển sang trạng thái ngừng hoạt động.
- **Mobile:** Theo hợp đồng access token và cơ chế phiên thiết bị của nhà cung cấp. Lưu thông tin dài hạn trong kho bảo mật hệ điều hành; chỉ hứa thời gian thu hồi mà API thực sự bảo đảm. Kiểm thử trạng thái hết hạn và kết thúc phiên bằng đồng hồ/nhà cung cấp giả trong tiến trình, không cần giá trị token thật.
- **Worker:** Dùng danh tính dịch vụ với quyền cần thiết cho công việc; giữ thông tin người khởi tạo để kiểm toán và kiểm tra quyền theo chính sách tại lúc nhận hoặc thực thi đã công bố. Hết hạn phiên trình duyệt không mặc nhiên hủy hoặc cho phép công việc. Kiểm thử quyết định thực thi bằng dữ liệu công việc và chính sách giả, không mang bí mật phiên vào hàng đợi.

Nếu phụ thuộc xác nhận không sẵn sàng, không coi đó là xác thực thành công. Website/API trả lỗi tạm thời phù hợp mà không lộ bí mật; worker hoãn hoặc thử lại theo chính sách công việc, có giới hạn. Không biến sự cố kho phiên thành kết luận rằng mọi người dùng đã cung cấp thông tin sai. Thiết kế này giữ nguyên yêu cầu kiểm tra quyền thay vì cho qua khi mất phụ thuộc.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cookie có chữ ký không phải nơi mặc định để lưu dữ liệu bí mật?
2. Giải mã payload JWT khác xác minh JWT như thế nào, và xác minh thành công đã đủ để đọc mọi tài nguyên chưa?
3. Vì sao cấu hình CORS đúng vẫn không thay được CSRF và phân quyền tài nguyên?
4. Xóa access token ở một client có đồng nghĩa token đó hết hiệu lực tại mọi API không? Điều gì cần ghi trong hợp đồng đăng xuất?
5. Khi kho phiên tạm ngừng, vì sao nên phân biệt lỗi phụ thuộc với thông tin xác thực không hợp lệ?
6. Chuyển ứng dụng từ WSGI sang ASGI có tự giải quyết việc chia sẻ phiên giữa worker không? Vì sao?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. **Chữ ký bảo vệ toàn vẹn, không mặc nhiên che nội dung.** Dữ liệu phía khách có thể đọc được, nên chỉ đưa thông tin tối thiểu phù hợp để công khai cho bên giữ cookie; bí mật cần ở thành phần được bảo vệ phía máy chủ.
2. **Giải mã chỉ đọc biểu diễn dữ liệu; xác minh áp dụng hợp đồng tin cậy.** Thư viện phải kiểm tra chữ ký, thuật toán cấu hình, issuer, audience, hạn và loại token theo nhu cầu. Sau đó API vẫn phải đối chiếu quyền với hành động và tài nguyên cụ thể.
3. **Chúng kiểm soát các vấn đề khác nhau.** CORS điều khiển quyền chia sẻ phản hồi qua trình duyệt giữa origin; CSRF bảo vệ thao tác thay đổi trạng thái dùng thông tin xác thực tự gửi; phân quyền xác định chủ thể được phép làm gì. Không có cơ chế nào tự thay hai cơ chế còn lại.
4. **Không.** Xóa ở client chỉ loại bỏ bản sao tại đó. Hợp đồng phải nêu rõ kết thúc phiên ứng dụng nào, có thu hồi refresh token hoặc phiên thiết bị/SSO không và bao lâu API ngừng chấp nhận access token đã cấp.
5. **Đó là hai nguyên nhân cần xử lý khác nhau.** Cả hai đều không được cấp quyền khi chưa xác nhận được, nhưng lỗi phụ thuộc có thể cần phản hồi tạm thời/thử lại và cảnh báo vận hành, thay vì buộc người dùng đổi mật khẩu hoặc đăng nhập lại vô ích.
6. **Không.** WSGI/ASGI là giao diện thực thi ứng dụng; các tiến trình vẫn có bộ nhớ riêng. Backend phiên và cấu hình kho dùng chung quyết định việc chia sẻ trạng thái, cùng các quy tắc hết hạn và nhất quán đi kèm.

</details>

## Checklist trước khi xuất bản

- [ ] Mỗi loại client có mô tả riêng về cách vận chuyển, nơi lưu trạng thái và bên xác nhận thông tin xác thực.
- [ ] Backend session thực tế đã được đối chiếu với cấu hình, không suy đoán từ việc trình duyệt có cookie.
- [ ] Các worker dùng chung kho phiên theo thiết kế; có chính sách TTL và dọn bản ghi, không dùng bộ nhớ toàn cục làm kho sản xuất.
- [ ] Hạn không hoạt động, hạn tuyệt đối và điều kiện đúng mốc hết hạn được ghi rõ và kiểm tra ở phía máy chủ.
- [ ] Đăng xuất hiện tại, theo thiết bị và toàn bộ tài khoản có phạm vi/độ trễ công bố riêng, đúng khả năng thu hồi thực tế.
- [ ] Cookie triển khai có `Secure`, `HttpOnly`, `SameSite` và phạm vi host/path phù hợp; HTTPS được cấu hình ở môi trường thật.
- [ ] Thao tác thay đổi trạng thái giữ cơ chế CSRF chuẩn; CORS không được dùng thay kiểm tra danh tính hoặc quyền.
- [ ] API xác nhận token bằng thư viện/cấu hình tin cậy; quyền hành động, bản ghi và tenant được kiểm tra riêng.
- [ ] Log, URL, payload hàng đợi và thông báo lỗi không chứa cookie hoặc token; bí mật không được đóng gói vào artifact.
- [ ] Fixture cục bộ kiểm tra đăng nhập, hạn phiên, đăng xuất và trường hợp đăng xuất lặp lại; phạm vi chưa được test được ghi rõ.
- [ ] Lỗi kho phiên/dịch vụ xác nhận có đường xử lý tạm thời rõ ràng, không cấp quyền khi chưa xác nhận được.
- [ ] Tác vụ nền dùng danh tính dịch vụ phù hợp và chính sách kiểm tra quyền đã định, không phụ thuộc ngầm vào thời gian sống phiên web.

## Tổng kết

Điểm quan trọng nhất không phải chọn công nghệ có tên quen thuộc. Hãy chọn cơ chế đáp ứng đúng loại client, ranh giới tin cậy, yêu cầu thu hồi và khả năng vận hành; sau đó kiểm chứng toàn bộ vòng đời bằng các hợp đồng nhỏ, rõ ràng.

## Tài liệu tham khảo

1. [Django — How to use sessions](https://docs.djangoproject.com/en/5.2/topics/http/sessions/): Tra cứu backend cơ sở dữ liệu, cookie có chữ ký, hạn dùng và API lưu/xóa phiên.
2. [Django — Using the authentication system](https://docs.djangoproject.com/en/5.2/topics/auth/default/): Tra cứu API `authenticate`, `login`, `logout` và cách framework gắn người dùng vào yêu cầu.
3. [Django — Cross Site Request Forgery protection](https://docs.djangoproject.com/en/5.2/ref/csrf/): Tra cứu middleware, token CSRF và cách áp dụng cho yêu cầu thay đổi trạng thái.
4. [MDN — Using HTTP cookies](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Cookies): Tra cứu phạm vi cookie, các thuộc tính `Secure`, `HttpOnly`, `SameSite` và thời gian lưu phía trình duyệt.
5. [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725.html): Tra cứu các yêu cầu xác minh JWT, ràng buộc thuật toán và ngữ cảnh sử dụng token.
6. [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html): Tra cứu lựa chọn luồng OAuth, bảo vệ token và chính sách refresh token khi tích hợp client khác nhau.
