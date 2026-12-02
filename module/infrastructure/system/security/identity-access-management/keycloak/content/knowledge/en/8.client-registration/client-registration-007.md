# Root URL, Home URL và đường dẫn ứng dụng

Một client có thể có nhiều địa chỉ với nhiệm vụ khác nhau: địa chỉ gốc của ứng dụng, trang được mở khi người dùng chọn ứng dụng, callback nhận kết quả đăng nhập và nơi quay về sau logout. Trong Keycloak, **Root URL** và **Home URL** giúp mô tả địa chỉ của client, nhưng không thay thế danh sách redirect URI được phép hay cấu hình origin.

Bài học thuộc chương **Đăng ký client**, tập trung vào cách đặt địa chỉ ứng dụng rõ ràng, xử lý đường dẫn con và kiểm tra hành vi sau reverse proxy. Nội dung áp dụng cho hệ thống danh tính tập trung và nhiều nền tảng ứng dụng, không phụ thuộc ngôn ngữ hay framework bảo mật.

## 1. Một ứng dụng có nhiều URL khác nhau

Giả sử nền tảng học được phục vụ tại:

```text
https://learn.example.com/training/
```

Các địa chỉ liên quan có thể là:

| Mục đích | Ví dụ |
|---|---|
| Trang chính của ứng dụng | `https://learn.example.com/training/` |
| Callback OIDC | `https://learn.example.com/training/auth/callback` |
| Trang sau logout | `https://learn.example.com/training/signed-out` |
| Một trang nghiệp vụ | `https://learn.example.com/training/courses/417` |
| Origin của frontend | `https://learn.example.com` |
| Issuer của realm Keycloak | `https://sso.example.com/realms/learning` |

Các URL có thể cùng liên quan đến một lần đăng nhập nhưng không hoán đổi cho nhau. Đặt tất cả các trường thành cùng một địa chỉ vì muốn cấu hình nhanh thường dẫn tới lỗi callback, CORS hoặc điều hướng.

## 2. Root URL dùng để làm gì?

Root URL là địa chỉ cơ sở mà Keycloak sử dụng khi xử lý những URL tương đối của client trong các trường có hỗ trợ cách khai báo đó.

Ví dụ minh họa đơn giản:

```text
Root URL: https://learn.example.com
Home URL tương đối: /training/
Địa chỉ đích mong muốn: https://learn.example.com/training/
```

Khi dùng URL tương đối, cần xác nhận cách phiên bản Keycloak và trường cấu hình cụ thể giải quyết giá trị đó. Không mặc định mọi ô có chữ `URL` đều hỗ trợ cùng một cơ chế.

### 2.1. Root URL không phải URL của Keycloak

Trong ví dụ trên:

```text
Root URL của client: https://learn.example.com
Keycloak:           https://sso.example.com
```

Root URL mô tả phía ứng dụng. Nó không đổi issuer của realm, không đổi token endpoint và không khiến Keycloak được phục vụ dưới domain ứng dụng.

### 2.2. Root URL không tự cho phép mọi redirect bên dưới

Đặt Root URL là `https://learn.example.com` không đồng nghĩa mọi đường dẫn thuộc domain đó đều được phép nhận authorization response.

Callback đăng nhập vẫn phải phù hợp với **Valid redirect URIs** và các quy tắc kiểm tra đang áp dụng. Root URL là cơ sở phân giải địa chỉ, không phải một allowlist toàn bộ domain.

### 2.3. Có thể tránh phụ thuộc vào phân giải tương đối

Nếu các URL liên quan đều được khai báo tuyệt đối, cấu hình dễ kiểm tra trực tiếp hơn:

```text
Home URL: https://learn.example.com/training/
Valid redirect URI: https://learn.example.com/training/auth/callback
```

Trong trường hợp đó, không nhất thiết phải dựa vào Root URL để suy ra từng đích. Đây là lựa chọn hữu ích khi nhiều đội cùng vận hành hoặc cần đối chiếu cấu hình giữa môi trường.

Root URL vẫn có thể được dùng như một quy ước chung, nhưng nên tránh để một thay đổi ở cơ sở phân giải âm thầm đổi hàng loạt địa chỉ tương đối.

## 3. Home URL dùng để làm gì?

Home URL là địa chỉ mặc định để Keycloak liên kết hoặc đưa người dùng trở lại ứng dụng trong những ngữ cảnh có sử dụng địa chỉ trang chính của client.

Ví dụ:

```text
https://learn.example.com/training/
```

Địa chỉ này thường là trang vào ứng dụng, không phải endpoint chuyên xử lý authorization code. Việc giao diện hoặc luồng cụ thể có sử dụng Home URL hay không còn tùy chức năng và cấu hình.

### 3.1. Home URL không phải callback đăng nhập mặc định cho mọi luồng

Trong OIDC, ứng dụng gửi `redirect_uri` cho giao dịch đăng nhập và Keycloak kiểm tra nó với cấu hình được phép. Không nên trông chờ Home URL sửa một callback thiếu hoặc sai.

Ví dụ đúng về phân vai:

```text
Home URL:
https://learn.example.com/training/

Callback OIDC:
https://learn.example.com/training/auth/callback
```

Nếu ứng dụng thật sự xử lý callback tại trang gốc, hai địa chỉ có thể trùng. Đó phải là chủ đích của ứng dụng, không phải một yêu cầu của Keycloak.

### 3.2. Home URL không tự tạo route trong ứng dụng

Khai báo `/training/` không làm reverse proxy hoặc ứng dụng tự phục vụ đường dẫn này. Máy chủ ứng dụng vẫn phải có routing, cấu hình asset và cơ chế điều hướng phù hợp.

Tương tự, đặt Home URL thành một trang quản trị không bảo vệ trang đó. Ứng dụng phải xác thực phiên và kiểm tra quyền của người truy cập.

### 3.3. Tên trường trong Admin API

Trong biểu diễn client thường dùng của Admin REST API:

- `rootUrl` tương ứng Root URL.
- `baseUrl` tương ứng Home URL.

Tên `baseUrl` có thể gây nhầm với khái niệm đường dẫn cơ sở của một thư viện frontend. Cần đọc theo ý nghĩa của field trong Keycloak, không suy ra rằng nó tự cấu hình router hoặc public path của ứng dụng.

## 4. Phân biệt với các trường liên quan

| Trường hoặc khái niệm | Trách nhiệm chính | Không thay thế cho |
|---|---|---|
| Root URL | Cơ sở giải quyết URL tương đối tại nơi hỗ trợ | Allowlist redirect, issuer, cấu hình routing |
| Home URL | Địa chỉ trang chính để liên kết hoặc điều hướng trong ngữ cảnh phù hợp | Callback OIDC của mọi giao dịch |
| Valid redirect URIs | Giới hạn nơi được nhận kết quả điều hướng đăng nhập | CORS hoặc quyền truy cập nghiệp vụ |
| Valid post logout redirect URIs | Giới hạn nơi quay lại sau logout theo luồng dùng chức năng này | Mọi callback đăng nhập |
| Web origins | Cấu hình origin phục vụ CORS theo chức năng tương ứng | Xác thực client hoặc allowlist mọi URL |
| Admin URL | Địa chỉ dùng cho chức năng quản lý/tích hợp khi được hỗ trợ và cấu hình | Trang chủ thông thường của người dùng |
| Issuer/hostname của Keycloak | Định danh và địa chỉ của máy chủ danh tính | Root URL của client |

Đối với logout, một cấu hình URL không tự tạo ra khả năng kết thúc mọi phiên. Back-channel logout, front-channel logout, phiên ứng dụng và token cũ có cơ chế riêng cần được thiết kế nếu sử dụng.

## 5. Cách khai báo rõ ràng cho ứng dụng ở đường dẫn con

Ứng dụng được phục vụ dưới `/training/` có thể dùng một trong hai cách sau.

### 5.1. Khai báo URL tuyệt đối

```text
Root URL: https://learn.example.com
Home URL: https://learn.example.com/training/
Valid redirect URIs:
  https://learn.example.com/training/auth/callback
Valid post logout redirect URIs:
  https://learn.example.com/training/signed-out
Web origins:
  https://learn.example.com
```

Cách này giữ từng địa chỉ có thể đọc và đối chiếu riêng. Chuyển môi trường cần cập nhật đầy đủ các trường liên quan.

### 5.2. Dùng Root URL và URL tương đối tại nơi hỗ trợ

Ví dụ với Root URL chỉ chứa origin:

```text
Root URL: https://learn.example.com
Home URL: /training/
Valid redirect URI tương đối: /training/auth/callback
```

Cần xác nhận các giá trị được Keycloak phân giải thành đúng URL công khai trên phiên bản đang chạy. Với Web origins, khai báo origin theo định dạng của trường này; không tự sao chép đường dẫn tương đối của callback sang origin.

Cách khai báo tương đối có thể giảm lặp hostname, nhưng làm việc thay đổi Root URL có phạm vi tác động rộng hơn. Khi review, phải xem cả giá trị gốc lẫn các trường phụ thuộc.

### 5.3. Root URL có đường dẫn cần được kiểm tra kỹ

Nếu đặt:

```text
Root URL: https://learn.example.com/training/
```

không nên đoán cách mọi trường tương đối kết hợp với phần `/training/`. Quy tắc xử lý giá trị trong Keycloak và cách trình duyệt giải quyết liên kết HTML là hai việc cần phân biệt.

Một lựa chọn dễ quản trị là dùng Root URL ở mức origin và viết rõ đường dẫn con trong các URL, hoặc dùng URL tuyệt đối. Nếu tổ chức chọn Root URL có path, hãy ghi lại URL kết quả thực tế và có kiểm tra hồi quy khi thay đổi cấu hình.

## 6. Dấu gạch chéo cuối và cách trình duyệt giải quyết đường dẫn

Ngoài cấu hình Keycloak, trình duyệt còn giải quyết URL tương đối trong chính ứng dụng. Dấu `/` cuối có thể tạo khác biệt đáng kể.

Bảng dưới đây mô tả **hành vi giải quyết URL của trình duyệt**, không phải quy tắc thay thế cho mọi trường cấu hình Keycloak:

| URL cơ sở trong trình duyệt | Tham chiếu tương đối | Đích |
|---|---|---|
| `https://learn.example.com/training/` | `assets/app.js` | `https://learn.example.com/training/assets/app.js` |
| `https://learn.example.com/training` | `assets/app.js` | `https://learn.example.com/assets/app.js` |
| `https://learn.example.com/training/` | `/assets/app.js` | `https://learn.example.com/assets/app.js` |
| `https://learn.example.com/training/` | `auth/callback` | `https://learn.example.com/training/auth/callback` |

Một ứng dụng có thể mở đúng trang Home nhưng mất CSS hoặc JavaScript vì public path của asset sai. Sửa Root URL trong Keycloak không tự sửa URL asset do ứng dụng tạo ra.

Cần thống nhất giữa:

- Điểm gắn ứng dụng tại reverse proxy.
- Base path của router.
- Public path của asset.
- Callback OIDC được thư viện tạo.
- Home URL dùng để mở ứng dụng.

## 7. SPA và deep link sau đăng nhập

### 7.1. Dùng callback ổn định

Giả sử người dùng mở:

```text
https://learn.example.com/training/courses/417
```

Ứng dụng không nhất thiết phải dùng chính URL đó làm callback OIDC. Một thiết kế thường dễ kiểm soát hơn là dùng callback ổn định:

```text
https://learn.example.com/training/auth/callback
```

Sau khi hoàn tất xác thực, ứng dụng điều hướng tới trang nghiệp vụ đã ghi nhận trong ngữ cảnh giao dịch.

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant A as Ứng dụng
    participant K as Keycloak
    U->>A: Mở khóa học 417
    A->>A: Ghi nhận đích nội bộ cần quay lại
    A-->>U: Điều hướng xác thực
    U->>K: Đăng nhập
    K-->>U: Chuyển tới callback đã đăng ký
    U->>A: Callback với kết quả đăng nhập
    A->>A: Kiểm tra giao dịch và hoàn tất phiên
    A-->>U: Mở khóa học 417 nếu được phép
```

Home URL vẫn có thể là trang chính của ứng dụng. Nó không cần thay đổi theo từng khóa học hoặc từng người dùng.

### 7.2. Bảo vệ địa chỉ quay lại trong ứng dụng

Một tham số như `returnTo` hoặc `next` không nên cho phép chuyển tới URL tùy ý chỉ vì callback Keycloak đã được kiểm tra.

Ví dụ rủi ro:

```text
https://learn.example.com/training/auth/callback?next=https://untrusted.example
```

Ứng dụng cần quản lý đích quay lại bằng trạng thái giao dịch và chính sách cho phép phù hợp, chẳng hạn các đường dẫn nội bộ đã được kiểm tra. Không dùng `state` như một URL tùy ý rồi bỏ qua việc kiểm tra tương quan và tính hợp lệ của giao dịch.

Keycloak kiểm tra redirect của mình không bảo vệ được một open redirect do ứng dụng tạo ra sau callback.

### 7.3. Hash route không thay thế callback giao thức

Một SPA có thể dùng fragment để điều hướng nội bộ, nhưng không nên coi một URL tùy ý có `#` là callback OIDC hợp lệ cho mọi thư viện và cấu hình. Cần dùng endpoint callback theo cách thư viện hỗ trợ và để router xử lý trang nghiệp vụ sau khi luồng xác thực hoàn tất.

## 8. Reverse proxy và địa chỉ công khai

### 8.1. Người dùng nhìn thấy URL nào?

Giả sử triển khai:

```text
Người dùng:
https://learn.example.com/training/

Reverse proxy → máy chủ ứng dụng:
http://learning-web:8080/
```

Root URL, Home URL và callback dành cho trình duyệt phải dựa trên địa chỉ công khai phù hợp. Địa chỉ nội bộ chỉ có ý nghĩa trong mạng dịch vụ và không nên xuất hiện ngoài ý muốn trong authorization response hoặc liên kết cho người dùng.

### 8.2. Proxy có thể bỏ prefix hoặc đổi scheme

Nếu proxy loại bỏ `/training/` trước khi chuyển tiếp, backend hoặc thư viện xác thực vẫn cần biết địa chỉ công khai để tạo callback đúng.

Lỗi thường gặp:

```text
Callback đã đăng ký:
https://learn.example.com/training/auth/callback

Callback ứng dụng tạo:
http://learning-web:8080/auth/callback
```

Cần sửa cấu hình public URL và mức tin cậy proxy tại ứng dụng. Không mở allowlist để chấp nhận mọi hostname hoặc mọi scheme chỉ để che sai lệch này.

### 8.3. Host và forwarded header là dữ liệu cần ranh giới tin cậy

Ứng dụng hoặc proxy không nên tạo URL điều hướng từ một giá trị `Host` hay forwarded header tùy ý mà kẻ gọi có thể kiểm soát. Cần cấu hình các proxy được tin cậy và hostname công khai theo topology thực tế.

Tương tự, cấu hình hostname của Keycloak phải phản ánh địa chỉ danh tính mà client tin cậy. Thay Root URL của ứng dụng không sửa được issuer sai của Keycloak.

## 9. Root URL, Home URL và HTTPS

Trong môi trường production, dùng URL công khai với HTTPS theo kiến trúc. Một chuỗi URL cấu hình đúng đường dẫn vẫn không đủ nếu quá trình truyền authorization response hoặc phiên ứng dụng đi qua một kênh không phù hợp.

Cần kiểm tra:

- Chứng thư và hostname mà trình duyệt thật sử dụng.
- Không bị chuyển vòng giữa HTTP và HTTPS.
- Callback không bị proxy tự đổi thành địa chỉ nội bộ.
- Cookie phiên được gửi theo đúng scheme và chính sách ứng dụng.
- Các liên kết Home không trỏ sang domain hết quyền kiểm soát.

Domain và đường dẫn có vòng đời vận hành. Khi ứng dụng đổi chủ sở hữu hoặc ngừng phục vụ, phải rà lại client thay vì giữ Home URL tới một đích không còn được quản lý.

## 10. Nhiều môi trường và nhiều tenant

### 10.1. Tách môi trường

Ví dụ:

| Môi trường | Client ID | Home URL |
|---|---|---|
| Development | `learning-web-dev` | URL phát triển được kiểm soát |
| Staging | `learning-web-staging` | `https://learn-staging.example.com/training/` |
| Production | `learning-web-prod` | `https://learn.example.com/training/` |

Thông tin xác thực và callback cũng cần tách theo môi trường. Không thêm localhost vào production theo thói quen nếu không có nhu cầu cụ thể được xác nhận.

Khi dùng tự động hóa, tham số hóa hostname và path có kiểm soát, đồng thời kiểm tra cấu hình kết quả. Không coi chuỗi chứa placeholder chưa được thay là URL đã sẵn sàng sử dụng.

### 10.2. Nhiều tenant dùng chung client

Một Home URL tĩnh không tự chọn trang riêng của từng tenant theo danh tính. Nếu sản phẩm cần điều hướng theo tenant, có thể dùng một trang vào chung rồi để ứng dụng quyết định từ quan hệ tenant đã xác thực.

Nếu nhiều domain cùng dùng một client, phải quản lý callback cụ thể và quyền sở hữu domain. Không nhận domain do người dùng nhập rồi đưa thẳng vào redirect URI.

Tách client theo tenant hoặc theo domain có thể phù hợp khi quyền sở hữu và chính sách khác nhau. Nếu dùng chung, cần chứng minh ranh giới tenant ở ứng dụng; Root URL không tự tạo ranh giới dữ liệu.

## 11. Ví dụ cấu hình qua Admin API

Đoạn sau chỉ minh họa các field địa chỉ trong biểu diễn client, không phải toàn bộ yêu cầu tạo một client hoàn chỉnh:

```json
{
  "clientId": "learning-web-prod",
  "rootUrl": "https://learn.example.com",
  "baseUrl": "https://learn.example.com/training/",
  "redirectUris": [
    "https://learn.example.com/training/auth/callback"
  ],
  "webOrigins": [
    "https://learn.example.com"
  ]
}
```

Các thiết lập xác thực client, luồng, PKCE, post-logout redirect, scope và mapper phải được cấu hình riêng theo kiến trúc.

Khi cập nhật client có sẵn, đọc lại cấu hình và dùng cơ chế cập nhật được hỗ trợ. Không giả định gửi một representation rút gọn luôn có ngữ nghĩa patch chỉ những trường xuất hiện; cần hiểu hành vi endpoint và công cụ đang dùng để tránh làm mất cấu hình khác.

Sau cập nhật, kiểm tra lại giá trị đã lưu và hành vi điều hướng. Không chỉ so sánh chuỗi trong file cấu hình nguồn, vì URL thực tế còn được ứng dụng và proxy sử dụng.

## 12. Thay đổi domain hoặc đường dẫn ứng dụng

Ví dụ chuyển từ:

```text
https://learn.example.com/training/
```

sang:

```text
https://academy.example.com/
```

Đây là thay đổi nhiều điểm, không chỉ một ô Root URL.

Quy trình tham khảo:

1. Xác nhận quyền kiểm soát domain, HTTPS và routing tại đích mới.
2. Cập nhật cấu hình public URL của ứng dụng và callback do thư viện tạo.
3. Cập nhật Home URL, redirect URI, post-logout redirect và origin cần thiết.
4. Kiểm tra các URL tương đối đang phụ thuộc Root URL.
5. Nếu cần giai đoạn chuyển tiếp, giới hạn rõ địa chỉ cũ và thời gian duy trì.
6. Kiểm thử đăng nhập mới, phiên hiện có, logout và deep link.
7. Loại bỏ các địa chỉ cũ sau khi hết nhu cầu.

Chỉ đổi Root URL có thể để Home URL tuyệt đối vẫn trỏ về domain cũ, hoặc làm một callback tương đối chuyển đích trong khi ứng dụng chưa sẵn sàng. Cần kiểm kê trường nào tuyệt đối, trường nào tương đối và trường nào nằm ở hệ thống khác.

Không giữ một wildcard rộng làm giải pháp chuyển tiếp không thời hạn. Mọi callback được cho phép cần tiếp tục thuộc phạm vi tổ chức kiểm soát.

## 13. Chẩn đoán lỗi thường gặp

| Hiện tượng | Điểm cần kiểm tra |
|---|---|
| Chọn ứng dụng nhưng mở nhầm trang | Home URL, URL tương đối và Root URL của đúng client |
| Đăng nhập báo redirect URI không hợp lệ | `redirect_uri` thực tế và allowlist, không chỉ Home URL |
| Đăng nhập xong tới trang 404 | Callback có tồn tại, prefix proxy và routing ứng dụng |
| Trang chính mở được nhưng mất asset | Dấu `/` cuối, public path, base path của frontend |
| Trình duyệt báo CORS | Origin thực tế và Web origins; callback path không phải origin |
| Sau logout tới sai domain | Post-logout redirect và request logout, không mặc định Home URL điều khiển mọi trường hợp |
| URL nội bộ xuất hiện trên trình duyệt | Public URL của ứng dụng, proxy và cấu hình header tin cậy |
| Đổi Root URL nhưng vẫn tới domain cũ | Home/callback có thể đang là URL tuyệt đối, hoặc ứng dụng/cache còn cấu hình cũ |
| Chỉ lỗi khi đi qua một node | Cấu hình ứng dụng/proxy có thể không đồng nhất giữa instance |
| Có thể quay lại domain tùy ý | Kiểm tra open redirect tại ứng dụng và chính sách callback |

Mã lỗi giao thức và log là đầu vào điều tra, không phải lý do tự động mở rộng URL được phép. Khi thu thập request, tránh lưu authorization code, token hoặc thông tin phiên nhạy cảm vào nơi không được bảo vệ.

## 14. Quy trình xác minh thực tế

### 14.1. Kiểm tra địa chỉ trang chính

Mở Home URL như người dùng thật. Xác nhận HTTPS, đường dẫn, asset và router. Nếu chức năng trong Keycloak có dùng liên kết tới ứng dụng, mở từ chức năng đó để kiểm tra kết quả phân giải.

### 14.2. Kiểm tra đăng nhập

Bắt đầu từ ứng dụng và quan sát `redirect_uri` được gửi. Đối chiếu với callback đã đăng ký và xác nhận endpoint nhận callback hoàn tất giao dịch đúng.

Thử một redirect URI ngoài danh sách trong môi trường thử nghiệm để xác nhận bị từ chối. Không chỉ kiểm tra trường hợp hợp lệ.

### 14.3. Kiểm tra deep link

Mở trực tiếp một trang nghiệp vụ khi chưa có phiên. Sau đăng nhập, ứng dụng phải quay lại đích nội bộ hợp lệ hoặc một trang fallback được xác định. Không được chuyển tới domain tùy ý do tham số nhập vào.

### 14.4. Kiểm tra logout

Quan sát điểm quay lại sau logout theo luồng đã cấu hình. Kiểm tra riêng trạng thái phiên ứng dụng và khả năng sử dụng token cũ theo thiết kế; URL quay về đúng không chứng minh mọi phiên đã kết thúc.

### 14.5. Kiểm tra qua đường truy cập production

Đi qua reverse proxy và load balancer thực tế, không chỉ truy cập máy chủ ứng dụng trực tiếp. Nếu có nhiều instance, xác nhận chúng tạo cùng URL công khai và dùng cùng cấu hình cần thiết.

## 15. Bài thực hành

Tạo một client thử nghiệm cho ứng dụng được phục vụ dưới `/training/` và thực hiện:

1. Khai báo Home URL và callback bằng URL tuyệt đối.
2. Xác minh trang chính, đăng nhập và deep link.
3. Chuyển Home URL sang dạng tương đối với Root URL ở mức origin, rồi quan sát đích thực tế.
4. Thay đổi một giá trị đường dẫn trong môi trường thử nghiệm để phân biệt lỗi Home, callback và routing.
5. Kiểm tra ứng dụng với và không có dấu `/` cuối ở điểm vào.
6. Thử post-logout redirect hợp lệ và đích không được phép.
7. Đối chiếu cấu hình ứng dụng, Keycloak và reverse proxy trong một bảng duy nhất.

Kết quả cần đạt là giải thích được URL nào do Keycloak dùng, URL nào do ứng dụng tạo và URL nào do proxy chuyển đổi. Root URL và Home URL chỉ hoạt động rõ ràng khi được đặt trong toàn bộ chuỗi điều hướng đó, với callback và origin có trách nhiệm riêng và mọi đích công khai đều nằm trong phạm vi được kiểm soát.