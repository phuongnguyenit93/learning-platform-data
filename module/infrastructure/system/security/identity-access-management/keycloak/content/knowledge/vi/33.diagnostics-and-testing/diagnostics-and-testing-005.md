# Vòng lặp đăng nhập do cookie, hostname hoặc chính sách trình duyệt

## 1. Nhận diện đúng một vòng lặp đăng nhập

Một vòng lặp đăng nhập xảy ra khi trình duyệt liên tục đi qua những bước như:

```text
Ứng dụng → Keycloak → callback ứng dụng → ứng dụng → Keycloak → ...
```

Người dùng có thể vừa nhập mật khẩu và MFA thành công nhưng vẫn bị đưa trở lại trang đăng nhập. Trong một trường hợp khác, người dùng không nhìn thấy màn hình đăng nhập mà chỉ thấy trang tải lại hoặc nhiều cửa sổ chuyển hướng liên tiếp.

Vòng lặp là triệu chứng. Các nguyên nhân khác nhau có thể tạo ra hình thức giống nhau:

- Cookie không được lưu hoặc không được gửi ở bước cần thiết.
- URL công khai, callback và hostname bị trộn giữa nhiều địa chỉ.
- Trình duyệt chặn hoạt động trong iframe hoặc ngữ cảnh bên thứ ba.
- Ứng dụng không tìm thấy giao dịch đăng nhập hoặc phiên vừa tạo.
- Token bị từ chối, sau đó ứng dụng tự khởi động lại đăng nhập vô hạn.

Bài học tập trung vào cookie, hostname và chính sách trình duyệt, đồng thời chỉ ra các nhánh cần tách khỏi chúng. Mục tiêu là tìm bước đầu tiên mà trạng thái mong đợi bị mất, sau đó sửa đúng cấu hình hoặc hành vi ứng dụng.

Các ví dụ dùng OIDC Authorization Code Flow để mô tả đường đi phổ biến. Những nguyên tắc về cookie, hostname và ngữ cảnh trình duyệt cũng hữu ích khi Keycloak phục vụ các ứng dụng hoặc nhà cung cấp danh tính khác.

## 2. Ba loại trạng thái không được nhầm lẫn

Một lần đăng nhập thường liên quan đến nhiều trạng thái độc lập:

| Trạng thái | Do bên nào quản lý? | Mục đích |
|---|---|---|
| Phiên đăng nhập ở Keycloak | Keycloak và cookie thuộc phạm vi của Keycloak | Nhận biết phiên SSO và trạng thái xác thực liên quan |
| Giao dịch đăng nhập của ứng dụng | Ứng dụng hoặc thư viện OIDC của ứng dụng | Liên kết callback với yêu cầu đã khởi tạo, bảo vệ bằng `state`, `nonce`, PKCE theo luồng |
| Phiên đăng nhập cục bộ của ứng dụng | Ứng dụng, cookie và kho phiên tương ứng | Nhận biết người dùng sau khi xử lý callback thành công |

Ứng dụng có thể lưu một số trạng thái trong bộ nhớ, cookie hoặc storage tùy kiến trúc. Không giả định mọi ứng dụng đều dùng cùng một cách.

Một phiên SSO của Keycloak vẫn có thể hoàn toàn hợp lệ trong khi ứng dụng mất cookie phiên của chính nó. Khi đó, mỗi lần quay lại Keycloak có thể lập tức đăng nhập thành công rồi quay về ứng dụng; vòng lặp diễn ra rất nhanh.

Ngược lại, ứng dụng có thể còn phiên cục bộ nhưng một kiểm tra SSO ẩn không nhìn thấy cookie của Keycloak. Nếu ứng dụng xử lý kết quả này bằng cách liên tục khởi động lại đăng nhập, người dùng vẫn gặp vòng lặp.

Không kết luận “cookie Keycloak bị lỗi” chỉ từ việc URL Keycloak xuất hiện nhiều lần.

## 3. Luồng chuẩn và điểm cần giữ trạng thái

```mermaid
sequenceDiagram
    participant B as Trình duyệt
    participant A as Ứng dụng
    participant K as Keycloak
    B->>A: Mở trang cần đăng nhập
    A-->>B: Tạo giao dịch và chuyển tới authorization endpoint
    B->>K: Yêu cầu đăng nhập
    K-->>B: Xác thực, tạo hoặc dùng phiên SSO
    K-->>B: Chuyển về callback với authorization code
    B->>A: Gọi callback theo ngữ cảnh trình duyệt
    A->>A: Kiểm tra giao dịch, state và điều kiện liên quan
    A->>K: Đổi code lấy token theo luồng được cấu hình
    K-->>A: Token hoặc lỗi
    A-->>B: Tạo phiên ứng dụng và chuyển tới trang đích
    B->>A: Gửi cookie phiên ứng dụng
    A-->>B: Nội dung đã đăng nhập
```

Điểm cần kiểm tra không chỉ là Keycloak chấp nhận mật khẩu. Cần xác định:

1. Ứng dụng có giữ được giao dịch ban đầu đến lúc callback không?
2. Callback có đến đúng host, scheme, path và instance có thể đọc trạng thái không?
3. Ứng dụng có đổi code và xác thực token thành công không?
4. Cookie phiên ứng dụng có được trình duyệt chấp nhận không?
5. Request đến trang đích có gửi lại cookie đó không?
6. Server có giải được cookie hoặc tìm được phiên tương ứng không?

Trong ứng dụng chạy chủ yếu trong trình duyệt, một số bước do client thực hiện. Vẫn giữ cách phân tích theo trạng thái và ranh giới tin cậy; chỉ thay thành phần chịu trách nhiệm.

## 4. Thu thập dấu vết có giới hạn

Dùng công cụ mạng và lưu trữ của trình duyệt, bật chế độ giữ lịch sử request qua các lần chuyển trang. Tái hiện đúng một lần lỗi bằng tài khoản thử nghiệm, rồi dừng vòng lặp để dễ phân tích.

Ghi lại:

- Trình duyệt, phiên bản, chế độ thường hay riêng tư và các thiết lập quyền riêng tư liên quan.
- URL ứng dụng bắt đầu, URL Keycloak và URL callback.
- Chuỗi request, status và header `Location` của các redirect.
- Response nào đặt cookie, thuộc host/path nào và có thuộc tính gì.
- Trình duyệt có thông báo cookie bị chặn hoặc loại bỏ không.
- Request nào đáng lẽ phải gửi cookie nhưng không có.
- Lỗi đầu tiên trong console và log ứng dụng/Keycloak ở cùng khoảng thời gian.
- Tình trạng chỉ xảy ra ở một người dùng, một tenant, một trình duyệt hay mọi người dùng.

Cookie, authorization code, token và thông tin xác thực là dữ liệu nhạy cảm. HAR hoặc ảnh chụp màn hình có thể chứa chúng trong header, URL và nội dung response. Chỉ chia sẻ bản đã làm sạch bằng cơ chế phù hợp, với thời gian lưu giới hạn.

Không bật log toàn bộ token hoặc cookie chỉ để tìm một lỗi trạng thái. Thường chỉ cần tên cookie, thuộc tính, mã lỗi, mã giao dịch đã được thiết kế cho quan sát và thời điểm tương ứng.

### 4.1. Tìm chu kỳ ngắn nhất

Thay vì đọc hàng trăm request, tìm chu kỳ lặp ngắn nhất:

```text
GET /protected
302 tới Keycloak
302 về /callback
302 tới /protected
302 tới Keycloak
```

Đặt câu hỏi: vì sao request `/protected` thứ hai vẫn bị coi là chưa đăng nhập?

Nếu chu kỳ chủ yếu nằm bên trong Keycloak hoặc giữa Keycloak và một nhà cung cấp danh tính, hướng điều tra sẽ khác. Khi đó cần theo dấu giao dịch xác thực, cookie của các bên và cấu hình broker, thay vì chỉ kiểm tra phiên ứng dụng.

## 5. Cookie được gửi theo những điều kiện nào?

Một response có `Set-Cookie` không bảo đảm cookie đã được lưu. Cookie được lưu cũng không bảo đảm nó sẽ được gửi trên mọi request.

| Thuộc tính hoặc điều kiện | Vai trò khi chẩn đoán |
|---|---|
| Host và `Domain` | Xác định host nào có thể nhận cookie theo quy tắc cookie |
| `Path` | Giới hạn đường dẫn mà trình duyệt gửi cookie |
| `Secure` | Cookie chỉ được gửi qua kết nối an toàn theo quy tắc trình duyệt |
| `HttpOnly` | Hạn chế JavaScript đọc cookie; không ngăn trình duyệt gửi cookie hợp lệ |
| `SameSite` | Kiểm soát việc gửi cookie theo quan hệ site và ngữ cảnh request |
| `Max-Age` hoặc `Expires` | Ảnh hưởng thời gian tồn tại |
| Chính sách trình duyệt | Có thể chặn, phân vùng hoặc giới hạn lưu trữ theo ngữ cảnh |
| Cookie trùng tên | Có thể làm server nhận nhiều giá trị với path/domain khác nhau |

Cookie chỉ có host, không có thuộc tính `Domain`, thường có phạm vi host đã tạo ra nó. Cookie của `login.example.com` không tự trở thành cookie của `portal.example.com`.

Đây là hành vi bình thường. Keycloak và ứng dụng thường giữ cookie riêng ở host riêng; không cần chia sẻ cookie phiên Keycloak với ứng dụng để OIDC hoạt động.

`Path` hỗ trợ lựa chọn request được gửi cookie, nhưng không nên được coi là ranh giới bảo mật đầy đủ giữa các ứng dụng không tin cậy trên cùng origin.

## 6. Same-site và same-origin là hai khái niệm khác nhau

**Origin** được xác định bởi scheme, host và cổng. **Site** trong các chính sách cookie hiện đại dựa trên scheme và miền đăng ký theo quy tắc của trình duyệt, không chỉ bằng phép so sánh tên host.

Ví dụ đơn giản với miền `example.com`:

| Cặp URL | Quan hệ thường gặp |
|---|---|
| `https://portal.example.com` và `https://login.example.com` | Khác origin, có thể cùng site |
| `https://portal.example.com` và `https://login.identity.example` | Khác origin và khác site |
| `http://portal.example.com` và `https://portal.example.com` | Khác origin; khác scheme có thể khiến ngữ cảnh bị xem là khác site |
| Hai cổng khác nhau trên cùng scheme và host | Khác origin; cổng không phải tiêu chí phân tách site theo cùng cách |

Quy tắc miền công cộng và môi trường triển khai cụ thể có thể làm một cách suy luận theo hậu tố chuỗi bị sai. Khi chẩn đoán, dựa vào ngữ cảnh và thông báo thực tế của trình duyệt.

### 6.1. `SameSite=Lax`

Cookie Lax thường có thể được gửi trong điều hướng cấp cao phù hợp, chẳng hạn điều hướng GET từ site khác. Nó không được gửi trong mọi request nhúng hoặc mọi POST từ site khác.

Một callback OIDC dùng query response trên điều hướng GET có đặc điểm khác callback dùng `form_post` trên POST. Nếu cookie giữ giao dịch đăng nhập của ứng dụng không được gửi ở callback POST khác site, ứng dụng có thể báo mất `state` hoặc không tìm thấy giao dịch.

Không dựa vào ngoại lệ hoặc hành vi tạm thời của một trình duyệt để bảo đảm quy trình xác thực.

### 6.2. `SameSite=Strict`

Strict giới hạn nhiều hơn khi request đến từ site khác. Một ứng dụng có thể không nhận được cookie cần thiết ngay trong lần quay về từ nhà cung cấp danh tính.

Việc Strict có phù hợp không phải được đánh giá theo đúng loại cookie và luồng. Áp dụng Strict cho mọi cookie không tự động làm một luồng OIDC an toàn và hoạt động đúng.

### 6.3. `SameSite=None; Secure`

None cho phép cookie tham gia các ngữ cảnh khác site theo cơ chế cookie, nhưng các trình duyệt phổ biến yêu cầu kết hợp với Secure. Chính sách chặn cookie bên thứ ba vẫn có thể ngăn cookie hoạt động trong iframe.

Không đổi toàn bộ cookie thành None để “chữa nhanh”. Cần xác định cookie nào cần đi qua ngữ cảnh nào, duy trì bảo vệ CSRF và tuân theo cách cấu hình được phần mềm hỗ trợ.

## 7. Phân biệt chuyển hướng cấp cao với iframe ẩn

Một ứng dụng có thể kiểm tra phiên SSO bằng iframe hoặc một cơ chế chạy ngầm. Trong ngữ cảnh khác site, cookie của Keycloak có thể bị trình duyệt xem là cookie bên thứ ba.

Kết quả thường gặp:

```text
Đăng nhập bằng cửa sổ chính: thành công
Kiểm tra phiên trong iframe: không nhìn thấy phiên
Ứng dụng coi kết quả đó là phải đăng nhập lại
Ứng dụng lặp lại cùng kiểm tra sau khi quay về
```

Đây không nhất thiết là mất phiên Keycloak. Cookie có thể tồn tại và hoạt động trong điều hướng cấp cao, nhưng không được gửi trong iframe.

Khi thử nghiệm:

1. Tách luồng đăng nhập tương tác cấp cao khỏi kiểm tra SSO ẩn.
2. Quan sát cookie có bị chặn trong iframe không.
3. Kiểm tra cách ứng dụng xử lý kết quả “không xác định” hoặc “không có phiên” từ cơ chế ngầm.
4. Kiểm tra hành vi fallback được thư viện OIDC hoặc adapter đang dùng hỗ trợ.
5. Bảo đảm fallback không tự gọi lại chính thao tác thất bại vô hạn.

Nếu không thể dựa vào cookie bên thứ ba, thiết kế trải nghiệm đăng nhập bằng cơ chế cấp cao được hỗ trợ hoặc một kiến trúc phù hợp hơn. Không yêu cầu mọi người dùng tắt bảo vệ trình duyệt làm điều kiện vận hành lâu dài.

Cookie được phân vùng cũng không tự khôi phục mô hình SSO xuyên site cũ. Tính tương thích phụ thuộc trình duyệt, ngữ cảnh phân vùng và khả năng của phần mềm; không tự thêm thuộc tính cookie qua proxy rồi coi vấn đề đã được giải quyết.

## 8. Hostname không nhất quán làm mất trạng thái như thế nào?

Giả sử ứng dụng bắt đầu ở:

```text
https://portal.example.com
```

nhưng callback quay về:

```text
https://portal-internal.example.net/callback
```

Nếu cookie giao dịch chỉ thuộc `portal.example.com`, callback không có cookie cần thiết. Ứng dụng có thể không xác minh được giao dịch và lại khởi động đăng nhập.

Một trường hợp khác:

```text
Keycloak ban đầu: https://sso.example.com
Một redirect sau đó: http://keycloak:8080
```

Hostname hoặc scheme thay đổi khiến cookie, origin, URL quay về và chính sách bảo mật không còn khớp. Thậm chí trình duyệt không truy cập được host nội bộ.

Cần đối chiếu nhất quán:

- URL công khai của Keycloak.
- URL công khai của ứng dụng.
- Redirect URI thực tế được gửi và callback được tiếp nhận.
- Hostname, scheme, port và path trong từng `Location`.
- Cấu hình proxy headers mà cả Keycloak và ứng dụng sử dụng.
- Context path công khai so với rewrite của proxy.

Keycloak và ứng dụng đều có thể nằm sau proxy. Sửa hostname Keycloak không tự sửa việc ứng dụng tạo callback bằng scheme hoặc host nội bộ.

### 8.1. Hostname chuẩn và các alias

Một hệ thống có thể có nhiều alias DNS nhưng cookie host-only và cấu hình OIDC vẫn gắn với URL cụ thể. Chọn URL chuẩn cho từng bên và định tuyến nhất quán theo thiết kế.

Không mở rộng `Domain` của cookie ra miền cha chỉ để che việc người dùng qua lại giữa nhiều hostname. Việc đó có thể làm phạm vi nhận cookie rộng hơn và không giải quyết các lỗi issuer, callback hoặc origin đi kèm.

## 9. Lỗi Secure và nhận biết HTTPS sau proxy

Trong mô hình TLS kết thúc ở proxy, backend có thể chỉ nhìn thấy kết nối HTTP. Nếu ứng dụng không biết người dùng bên ngoài đang dùng HTTPS, nó có thể:

- Sinh redirect HTTP thay vì HTTPS.
- Tạo cookie với thuộc tính không phù hợp.
- Từ chối một yêu cầu vì origin hoặc URL không khớp.
- Chuyển qua lại giữa hai URL có scheme khác nhau.

Proxy cần cung cấp thông tin chuyển tiếp đúng và backend chỉ nên tin các proxy được cho phép. Tên tùy chọn cấu hình phụ thuộc phiên bản và phần mềm; xác nhận trên đúng bản triển khai.

Không sửa bằng cách bỏ Secure trên cookie xác thực. Cookie xác thực qua HTTP làm suy yếu bảo vệ phiên và cũng không bảo đảm tương thích với quy tắc SameSite.

Cần kiểm tra cả response bên ngoài mà trình duyệt nhận được. Một proxy có thể đang viết lại `Set-Cookie`, `Location`, Domain hoặc Path ngoài dự kiến. So sánh hành vi ở các lớp có kiểm soát để xác định nơi giá trị bị thay đổi.

Nếu chính sách trình duyệt thông báo cookie bị từ chối vì yêu cầu Secure hoặc vì URL không an toàn, đó là một bằng chứng trực tiếp cần xử lý; không nên tiếp tục tăng thời hạn phiên để tìm cách khắc phục.

## 10. Path, cookie cũ và cấu hình được di chuyển

Sau khi chuyển ứng dụng hoặc Keycloak từ root sang một prefix như `/auth`, cookie cũ có thể có Path khác với request mới. Ngược lại, một cookie mới bị đặt Path quá hẹp có thể không đến được callback hoặc tài nguyên cần phiên.

Cookie cùng tên nhưng khác Domain hoặc Path có thể cùng tồn tại. Khi trình duyệt gửi nhiều giá trị cùng tên, cách server phân tích có thể làm hành vi khó hiểu, đặc biệt sau một cuộc chuyển đổi hostname/path.

Quy trình kiểm tra:

1. Liệt kê cookie liên quan theo tên, host/domain và path, không sao chép giá trị bí mật.
2. Xác định response nào đang tạo hoặc xóa từng cookie.
3. Đối chiếu với host/path của callback và trang đích.
4. Kiểm tra proxy có viết lại thuộc tính cookie không.
5. Khi thử xóa cookie, chỉ xóa phạm vi cần thiết và ghi nhận kết quả.

Nếu xóa cookie giúp đăng nhập một lần nhưng lỗi quay lại, nguyên nhân có thể vẫn đang tạo cookie sai hoặc trùng. Xóa cookie là phép thử để thu hẹp giả thuyết, không thay thế việc sửa cấu hình.

Các tên cookie và vai trò chi tiết có thể thay đổi giữa phiên bản Keycloak hoặc thư viện ứng dụng. Không tự sửa cookie bằng JavaScript hoặc proxy chỉ dựa trên một bài hướng dẫn cho bản khác.

## 11. Phân loại vòng lặp theo dấu vết mạng

| Chu kỳ quan sát | Bước cần điều tra trước |
|---|---|
| Keycloak yêu cầu nhập lại thông tin liên tục trước khi callback | Cookie/giao dịch Keycloak, hostname, proxy hoặc luồng xác thực |
| Callback báo thiếu hoặc sai state rồi quay về đăng nhập | Trạng thái giao dịch của ứng dụng, cookie callback, ngữ cảnh SameSite |
| Callback thành công, trang đích lại coi là chưa đăng nhập | Cookie phiên ứng dụng, kho phiên, khóa bảo vệ cookie, cụm ứng dụng |
| Chỉ lỗi khi kiểm tra SSO trong iframe | Chính sách cookie bên thứ ba, iframe và hành vi fallback |
| Ứng dụng đã nhận token nhưng API trả lỗi rồi chuyển login | Xác thực token, audience, issuer, thời hạn hoặc phân quyền |
| URL đổi qua lại giữa HTTP/HTTPS hoặc hai host | URL công khai, proxy headers và chuẩn hóa hostname |
| Chỉ lỗi không đều sau khi chuyển nút | Cấu hình cụm, chia sẻ trạng thái, khóa và định tuyến |

Đặc biệt, API trả 403 do thiếu quyền không nên bị ứng dụng diễn giải thành “cần đăng nhập lại” vô hạn. Đăng nhập lại không tạo thêm quyền mà chính sách không cấp.

Tương tự, một token bị từ chối vì issuer sai cần sửa hợp đồng tin cậy và URL phát hành; thay đổi cookie không giải quyết được nguyên nhân đó.

## 12. Trạng thái ứng dụng bị mất dù cookie được gửi

Nếu request đã có cookie phù hợp mà server vẫn không nhận ra người dùng, hãy rời nhánh “trình duyệt không gửi cookie” và kiểm tra phía server.

Ví dụ:

- Ứng dụng dùng kho phiên trong bộ nhớ một nút nhưng callback hoặc trang đích sang nút khác.
- Các nút có khóa bảo vệ cookie khác nhau nên không giải được dữ liệu của nhau.
- Kho phiên dùng chung không sẵn sàng hoặc bản ghi hết hạn quá sớm.
- Cấu hình cookie/session khác nhau giữa các bản triển khai.
- Giao dịch OIDC bị tiêu thụ, hết hạn hoặc ghi đè khi người dùng mở nhiều tab.

Sticky session có thể ảnh hưởng đường định tuyến, nhưng không thay thế thiết kế chia sẻ trạng thái hoặc khóa theo yêu cầu kiến trúc. Cũng không nên thêm sticky session một cách ngẫu nhiên để che sự không đồng nhất chưa hiểu rõ.

Đối với Keycloak nhiều nút, kiểm tra trạng thái cụm, cấu hình tương đồng và các cơ chế được bản triển khai yêu cầu. Không mặc định mọi lỗi khi chuyển nút đều do thiếu cookie.

Đồng hồ lệch cũng có thể gây lỗi thời hạn giao dịch hoặc token. Khi cookie đã được gửi đúng và lỗi nói về thời gian, đối chiếu đồng hồ và chính sách thời hạn thay vì tiếp tục sửa Domain.

## 13. Ba tình huống thực tế

### 13.1. Callback POST không có cookie giao dịch

**Dấu hiệu:** Keycloak xác thực thành công; callback ứng dụng nhận POST từ site khác; log báo không tìm thấy giao dịch hoặc không xác minh được state. Sau đó ứng dụng tự bắt đầu đăng nhập lại.

**Bằng chứng cần tìm:** Cookie giao dịch tồn tại trước khi rời ứng dụng nhưng không được gửi ở callback; công cụ trình duyệt cho biết lý do liên quan SameSite hoặc ngữ cảnh request.

**Hướng xử lý:** Cấu hình cookie giao dịch và response mode theo cách thư viện hỗ trợ, bảo đảm tương thích với luồng và vẫn giữ kiểm tra state, nonce, PKCE theo yêu cầu. Không tắt kiểm tra state để tiếp nhận callback thiếu liên kết.

### 13.2. Phiên ứng dụng được tạo trên hostname khác

**Dấu hiệu:** Callback chạy trên `app.example.com`, nhưng redirect cuối quay sang `www.app.example.com`. Cookie phiên chỉ thuộc host đầu tiên. Trang đích lại yêu cầu đăng nhập.

**Bằng chứng cần tìm:** `Set-Cookie` ở callback, cookie host-only và `Location` chuyển sang host khác; request trang đích không có cookie phiên.

**Hướng xử lý:** Thống nhất hostname chuẩn và cách ứng dụng xây dựng URL công khai. Kiểm tra lại redirect URI hợp lệ. Không tự động mở rộng phạm vi cookie mà chưa đánh giá lý do tồn tại hai host và ảnh hưởng bảo mật.

### 13.3. SSO ẩn thất bại trong trình duyệt chặn bên thứ ba

**Dấu hiệu:** Đăng nhập tương tác thành công; sau khi tải ứng dụng, một iframe kiểm tra SSO không nhận ra phiên. Ứng dụng lại điều hướng đăng nhập và chu kỳ lặp lại.

**Bằng chứng cần tìm:** Cookie Keycloak được gửi khi điều hướng cấp cao nhưng bị chặn trong iframe khác site; vòng lặp bắt đầu từ handler của kiểm tra SSO ẩn.

**Hướng xử lý:** Dùng hành vi fallback được hỗ trợ, giới hạn việc tự động thử lại và thiết kế đăng nhập phù hợp với môi trường không có cookie bên thứ ba. Không yêu cầu người dùng tắt bảo vệ trình duyệt như giải pháp mặc định.

## 14. Quy trình sửa có kiểm chứng

Thực hiện từng thay đổi theo giả thuyết đã có bằng chứng:

1. Chọn một môi trường và tài khoản thử nghiệm đại diện.
2. Ghi chuỗi redirect và bước đầu tiên mất trạng thái.
3. Xác định loại trạng thái: Keycloak, giao dịch ứng dụng hay phiên ứng dụng.
4. Kiểm tra cookie được đặt, được lưu và được gửi theo từng bước.
5. Đối chiếu host, scheme, port, path và ngữ cảnh same-site/third-party.
6. Nếu cookie được gửi đúng, kiểm tra log và trạng thái phía server.
7. Sửa nguyên nhân trong cấu hình được quản lý, rồi kiểm tra artifact/cấu hình thực sự có hiệu lực.
8. Chạy lại luồng bình thường, luồng lỗi và các trình duyệt thuộc phạm vi hỗ trợ.
9. Xác nhận vòng lặp đã dừng mà các kiểm tra bảo mật vẫn hoạt động.

Tránh cùng lúc đổi SameSite, tắt HTTPS, mở rộng redirect URI và tăng thời hạn phiên. Khi nhiều biến cùng thay đổi, khó biết nguyên nhân và khó đánh giá tác động.

Ứng dụng cũng cần xử lý thất bại hữu hạn. Sau một lỗi giao dịch hoặc token không thể phục hồi, hiển thị lỗi phù hợp và cho người dùng bắt đầu lại có chủ đích, thay vì tự gửi họ vào một chu kỳ vô hạn.

## 15. Ma trận kiểm thử sau khi sửa

| Trường hợp | Điều cần xác nhận |
|---|---|
| Đăng nhập lần đầu | Callback được liên kết đúng và phiên ứng dụng được nhận biết |
| Đã có phiên SSO | Ứng dụng hoàn tất luồng mà không lặp |
| Phiên ứng dụng hết hạn, phiên Keycloak còn | Tạo lại phiên theo thiết kế và không mắc vòng lặp |
| Phiên Keycloak hết hạn | Người dùng được xác thực lại theo chính sách |
| Trình duyệt chặn cookie bên thứ ba | Fallback hoạt động hoặc hiển thị trạng thái rõ ràng |
| Chế độ riêng tư | Hành vi phù hợp với phạm vi hỗ trợ và không tự lặp vô hạn |
| OIDC callback GET/POST được dùng trong hệ thống | Cookie và kiểm tra giao dịch đúng với từng ngữ cảnh |
| Nhiều tab hoặc quay lại trang cũ | Giao dịch cũ bị xử lý an toàn; không làm hỏng luồng mới |
| Đổi nút ứng dụng hoặc Keycloak | Phiên và giao dịch được xử lý theo kiến trúc cụm |
| Người dùng thiếu quyền API | Nhận kết quả từ chối phù hợp, không bị đưa đi login vô hạn |
| Đăng xuất rồi đăng nhập lại | Cookie và phiên được quản lý theo chính sách đã chọn |
| Hostname/path ngoài chuẩn | Định tuyến hoặc từ chối theo thiết kế, không làm mất trạng thái ngoài ý muốn |

Nếu hệ thống có nhiều tenant hoặc nhiều nhà cung cấp danh tính, chọn thêm trường hợp đại diện cho các cấu hình khác nhau. Một phép thử trên một client cùng site không chứng minh luồng khác site hoặc broker bên ngoài cũng hoạt động.

## 16. Những cách khắc phục cần tránh

- Tắt kiểm tra state hoặc nonce để bỏ qua lỗi callback.
- Bỏ Secure hoặc dùng HTTP cho phiên xác thực vì HTTPS phía backend chưa được cấu hình đúng.
- Đặt mọi cookie thành `SameSite=None` mà không phân tích ngữ cảnh.
- Cho mọi subdomain dùng chung cookie phiên để che sự thay đổi hostname.
- Mở redirect URI bằng mẫu quá rộng để nhận mọi callback.
- Tin header chuyển tiếp từ mọi nguồn không có ranh giới proxy.
- Coi xóa cookie hoặc tắt chính sách trình duyệt là giải pháp vận hành lâu dài.
- Chuyển mọi lỗi 401/403 thành một lần đăng nhập mới.
- Dùng tên và hành vi cookie của một bản Keycloak khác mà không xác minh.

Các cách này có thể làm triệu chứng thay đổi nhưng phá hỏng cơ chế liên kết giao dịch hoặc mở rộng phạm vi tin cậy ngoài dự kiến.

## 17. Bài tập chẩn đoán

Một cổng đối tác ở `https://portal.company.example` sử dụng Keycloak ở `https://identity.provider.example`. Đăng nhập trên cửa sổ chính thành công. Ngay khi cổng tải xong, nó gọi kiểm tra SSO trong iframe, nhận kết quả không có phiên và tự chuyển tới đăng nhập. Người dùng quay về cổng rồi chu kỳ lặp lại.

Dữ liệu quan sát:

```text
1. Cookie phiên Keycloak tồn tại.
2. Cookie đó được gửi trong điều hướng cấp cao tới Keycloak.
3. Cookie không được gửi trong iframe của cổng.
4. Phiên ứng dụng được tạo thành công sau callback.
5. Vòng lặp bắt đầu từ xử lý kết quả kiểm tra SSO ẩn.
```

Hãy giải thích:

1. Vì sao không nên kết luận người dùng mất phiên Keycloak?
2. Chính sách trình duyệt nào phù hợp với các dấu hiệu trên?
3. Cookie nào cần kiểm tra trước: cookie phiên Keycloak hay cookie phiên ứng dụng?
4. Ứng dụng nên xử lý trường hợp không thể kiểm tra SSO ẩn như thế nào?
5. Kiểm thử nào chứng minh giải pháp hoạt động khi cookie bên thứ ba bị chặn?
6. Vì sao tắt kiểm tra state hoặc đổi issuer không giải quyết đúng nguyên nhân?

Một hướng giải quyết phù hợp là ngừng coi kết quả kiểm tra ẩn thất bại như tín hiệu phải đăng nhập lại vô hạn, áp dụng fallback được hỗ trợ và giữ đầy đủ kiểm tra giao dịch. Sau đó kiểm thử riêng luồng cấp cao và luồng kiểm tra phiên trong môi trường trình duyệt mục tiêu.

## 18. Nguyên tắc ghi nhớ

Một lần xác thực thành công ở Keycloak chưa bảo đảm ứng dụng giữ được giao dịch và phiên của mình. Để tìm vòng lặp, cần lần theo chuỗi redirect đến đúng bước đầu tiên mất trạng thái.

Hãy kiểm tra riêng việc cookie được đặt, được lưu và được gửi; đối chiếu hostname, scheme, path và ngữ cảnh trình duyệt. Khi cookie đã đến đúng nơi, tiếp tục kiểm tra trạng thái phía server và cách ứng dụng xử lý lỗi. Cách tiếp cận này giúp sửa nguyên nhân mà vẫn giữ các ranh giới bảo mật của luồng đăng nhập.