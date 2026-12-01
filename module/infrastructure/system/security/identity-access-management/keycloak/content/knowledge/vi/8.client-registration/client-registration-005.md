# Redirect URI chính xác và nguy cơ wildcard rộng

Redirect URI là địa chỉ mà Keycloak được phép đưa trình duyệt trở lại sau một bước trong luồng OIDC. Nó là một phần của ranh giới tin cậy: kết quả giao thức chỉ được gửi đến endpoint đã được chấp nhận cho đúng client.

Một wildcard rộng có thể làm ranh giới đó mở từ một callback do ứng dụng kiểm soát sang nhiều trang, nhiều môi trường hoặc một nơi có thể bị người khác điều khiển. Cấu hình đăng nhập vẫn có thể chạy bình thường, trong khi điều kiện bảo vệ việc chuyển giao authorization code đã yếu đi đáng kể.

## 1. Mục tiêu bài học

Sau bài học, bạn có thể:

- Giải thích vai trò của redirect URI trong Authorization Code Flow.
- Thiết kế danh sách callback cụ thể cho từng client và môi trường.
- Phân biệt redirect URI với Web Origins, Root URL, URL sau đăng xuất và URL nghiệp vụ sau đăng nhập.
- Nhận diện rủi ro từ wildcard, open redirect, nội dung không tin cậy và cấu hình proxy.
- Kiểm tra những URI được chấp nhận và những URI phải bị từ chối.
- Xử lý việc thu hẹp cấu hình mà không để lại quyền tin cậy cho môi trường cũ.

Bài học tập trung vào client OIDC của Keycloak và luồng Authorization Code. Không phụ thuộc ngôn ngữ hay framework của ứng dụng. Với SAML, ACS và các endpoint SAML cũng cần được giới hạn, nhưng có cơ chế kiểm tra riêng và không thay thế trực tiếp cho cấu hình redirect URI OIDC.

## 2. Redirect URI tham gia vào luồng ở đâu?

Ví dụ ứng dụng có client ID `employee-portal` và callback:

```text
https://portal.example.internal/oidc/callback
```

Luồng khái quát:

```text
1. Người dùng mở ứng dụng.
2. Ứng dụng tạo một giao dịch đăng nhập và dữ liệu bảo vệ tương ứng.
3. Trình duyệt tới authorization endpoint của Keycloak với:
   client_id=employee-portal
   redirect_uri=https://portal.example.internal/oidc/callback
   response_type=code
   cùng state, PKCE và các tham số cần thiết.
4. Keycloak kiểm tra redirect_uri với đăng ký của client.
5. Keycloak xác thực người dùng theo chính sách.
6. Keycloak đưa trình duyệt về callback đã được chấp nhận, kèm code.
7. Ứng dụng kiểm tra liên kết giao dịch và đổi code lấy token.
8. Ứng dụng tạo trạng thái đăng nhập theo thiết kế.
```

Client ID không phải bí mật. Một bên khác có thể biết client ID và tự tạo yêu cầu authorization. Vì vậy, Keycloak không thể dựa vào việc yêu cầu chứa đúng client ID để tin mọi redirect URI đi kèm.

Nếu redirect URI không hợp lệ, máy chủ không nên chuyển lỗi đến chính địa chỉ chưa được tin cậy đó. Trong kiểm thử, cần quan sát việc từ chối tại máy chủ hoặc trang lỗi phù hợp, thay vì mong một callback không được đăng ký vẫn nhận kết quả.

## 3. Chính xác nghĩa là kiểm soát toàn bộ callback

Một callback có nhiều thành phần:

```text
https://portal.example.internal:443/oidc/callback
|       |                       |   |
scheme  host                    port path
```

Query cũng có thể là một phần của URI được đăng ký khi giao thức và triển khai cho phép. Không được dùng fragment làm một phần của redirect URI OAuth.

Thiết kế nên chọn một URI chuẩn, ổn định và dùng nhất quán ở cả ứng dụng lẫn Keycloak. Không trông chờ hệ thống tự coi những biểu diễn gần giống nhau là tương đương.

| Thành phần | Ví dụ khác biệt cần kiểm tra |
|---|---|
| Scheme | `https` và `http` |
| Host | `portal.example.internal` và `portal-test.example.internal` |
| Port | Cổng chuẩn và một cổng khác |
| Path | `/oidc/callback` và `/callback` |
| Dấu gạch cuối | `/oidc/callback` và `/oidc/callback/` |
| Chữ hoa ở path | `/oidc/callback` và `/OIDC/callback` |
| Query được cấu hình | Có hoặc không có một tham số cố định |
| Dạng mã hóa | Ký tự được mã hóa một lần, hai lần hoặc chuẩn hóa khác nhau |

Không phải mọi khác biệt trong bảng đều được mọi phiên bản và thư viện xử lý giống nhau. Chính sách nên yêu cầu một biểu diễn chuẩn; kiểm thử xác nhận hành vi thực tế thay vì dựa vào giả định về chuẩn hóa URL.

Trong Authorization Code Flow, redirect URI dùng ở bước đổi code phải nhất quán với URI gắn với yêu cầu ban đầu theo điều kiện giao thức. Callback được chấp nhận ở bước authorization chưa đủ để bỏ qua kiểm tra ở bước token.

## 4. Cấu hình callback cụ thể trong Keycloak

Một danh sách đơn giản cho client sản xuất:

```json
{
  "clientId": "employee-portal",
  "redirectUris": [
    "https://portal.example.internal/oidc/callback"
  ]
}
```

Đây là trích đoạn cấu hình minh họa, không phải toàn bộ representation để tạo client. Không dùng trực tiếp để ghi đè các trường cấu hình khác.

Nếu ứng dụng thực sự có hai callback độc lập, liệt kê cả hai:

```json
{
  "redirectUris": [
    "https://portal.example.internal/oidc/callback",
    "https://portal.example.internal/admin/oidc/callback"
  ]
}
```

Trước khi thêm callback thứ hai, cần xác nhận vì sao nó cần tồn tại, ai kiểm soát endpoint và có cùng mức tin cậy với client hay không.

Tên và vị trí trường Valid Redirect URIs trong Admin Console có thể thay đổi theo phiên bản, nhưng mục tiêu không đổi: danh sách này phải mô tả các endpoint nhận kết quả giao thức đã được chấp nhận.

### Không thêm mọi đường dẫn chỉ để tránh lỗi

Nếu ứng dụng báo mismatch do tự sinh callback `/signin-oidc` trong khi Keycloak đăng ký `/oidc/callback`, hãy đối chiếu cấu hình để thống nhất endpoint.

Thêm `/*` có thể làm lỗi biến mất, nhưng cũng cho phép những endpoint không thuộc hợp đồng callback. Nó che khuất nguyên nhân thay vì xác nhận ứng dụng đang sử dụng địa chỉ đúng.

## 5. Wildcard làm rộng ranh giới tin cậy như thế nào?

Một mẫu thường gặp là:

```text
https://portal.example.internal/*
```

Trong những cấu hình Keycloak hỗ trợ mẫu wildcard đường dẫn tương ứng, mẫu này có thể chấp nhận nhiều đường dẫn dưới origin đó, thay vì một callback duy nhất.

Các đích được đưa vào phạm vi tin cậy có thể gồm:

```text
/oidc/callback
/help
/uploads/untrusted.html
/redirect
/old-app/callback
```

Không phải mọi đường dẫn trong số này đều được thiết kế để nhận kết quả đăng nhập.

Một mẫu rộng hơn như `*` còn làm mất ranh giới callback ở mức lớn hơn và không phù hợp làm cấu hình sản xuất thông thường.

### Không giả định mọi cú pháp wildcard đều được hỗ trợ

Các hệ thống có thể dùng quy tắc wildcard khác nhau. Đừng suy từ một sản phẩm khác rằng Keycloak chắc chắn chấp nhận wildcard giữa hostname, ký tự đại diện ở mọi vị trí hoặc một biểu thức chính quy tùy ý.

Khi rà soát cấu hình, cần biết cú pháp thực tế của phiên bản triển khai và kiểm tra URL mẫu. Việc một mẫu không hoạt động như mong đợi không phải lý do để thay bằng wildcard rộng hơn.

### Đường dẫn tin cậy không đồng nghĩa origin luôn đồng nhất về mức tin cậy

Một origin có thể chứa cả callback ứng dụng chính và nội dung tải lên, ứng dụng cũ hoặc route do nhóm khác vận hành. Dù cùng hostname, chúng không nhất thiết có cùng khả năng bảo vệ dữ liệu giao thức.

Đăng ký callback cụ thể giúp giảm những endpoint được nhận authorization code. Nó không thay thế việc bảo vệ origin khỏi XSS, cấu hình web server sai hoặc nội dung không tin cậy chạy cùng origin.

## 6. Kịch bản rủi ro: trang do bên khác kiểm soát dưới đường dẫn rộng

Giả sử client đăng ký:

```text
https://portal.example.internal/*
```

Cùng origin có tính năng lưu trang HTML mà một bên không đáng tin cậy có thể kiểm soát tại:

```text
https://portal.example.internal/uploads/untrusted.html
```

Một yêu cầu authorization dùng URI đó có thể vượt qua bộ lọc wildcard nếu mẫu cho phép đường dẫn tương ứng. Khi kết quả được đưa về trang này, mã chạy trong trang có thể đọc dữ liệu URL mà callback đáng lẽ phải xử lý.

```text
Wildcard chấp nhận trang không phải callback
    -> trình duyệt nhận kết quả tại trang không tin cậy
    -> dữ liệu giao thức có thể bị quan sát hoặc chuyển tiếp
    -> các lớp bảo vệ khác quyết định mức độ khai thác tiếp theo
```

Không nên khẳng định chỉ cần lấy được code là luôn đổi được token. Khả năng khai thác còn phụ thuộc PKCE, xác thực client, liên kết giao dịch và các điều kiện khác.

Nhưng việc dữ liệu giao thức đi đến một endpoint không được thiết kế để nhận nó đã là sai ranh giới tin cậy. Những lớp bảo vệ bổ sung không phải lý do để giữ cấu hình callback rộng.

## 7. Open redirect trong ứng dụng cũng cần được kiểm soát

Open redirect là tình trạng một endpoint cho chuyển hướng đến một địa chỉ do người gọi lựa chọn mà không kiểm tra đủ chặt.

Ví dụ endpoint:

```text
https://portal.example.internal/redirect?to=https://outside.example
```

Nếu wildcard cho phép dùng endpoint này làm redirect URI, kết quả giao thức có thể đi vào một route không phải callback. Rủi ro rò rỉ tiếp theo phụ thuộc cách endpoint giữ, nối hoặc chuyển tiếp dữ liệu, cùng các hành vi của ứng dụng và trình duyệt.

Không nên giả định mọi open redirect tự động làm lộ code. Một redirect có thể bỏ tham số hoặc không chuyển dữ liệu nhạy cảm ra ngoài. Tuy nhiên, route chuyển hướng tùy ý vẫn không nên là một đích nhận kết quả đăng nhập, và các chuỗi chuyển tiếp cần được kiểm tra thực tế.

### Open redirect sau callback chính xác

Ngay cả khi Keycloak chỉ cho callback chính xác, ứng dụng vẫn có thể có lỗi:

```text
/oidc/callback
  -> xử lý giao dịch không đầy đủ
  -> chuyển đến returnTo do người gọi kiểm soát
  -> mang theo code, token hoặc dữ liệu không nên chuyển tiếp
```

Ứng dụng nên hoàn tất xác minh giao dịch, xử lý code theo luồng rồi điều hướng nội bộ bằng chính sách an toàn. Không chuyển toàn bộ query của callback sang URL tiếp theo.

## 8. PKCE, state và client secret không thay thế redirect URI

Các cơ chế bảo vệ giải quyết những câu hỏi khác nhau:

| Cơ chế | Câu hỏi chính |
|---|---|
| Redirect URI đã đăng ký | Keycloak được phép đưa kết quả đến endpoint nào? |
| PKCE | Bên đổi code có dữ liệu chứng minh đã khởi tạo giao dịch phù hợp không? |
| `state` | Ứng dụng có liên kết phản hồi với giao dịch trình duyệt đã khởi tạo không? |
| Xác thực confidential client | Bên gọi token endpoint có chứng minh danh tính client theo cơ chế đã cấu hình không? |
| `nonce`, khi áp dụng | Kết quả ID token có được ràng buộc với ngữ cảnh xác thực mong đợi không? |
| Kiểm tra issuer/audience | Kết quả có đến từ nguồn tin cậy và dành cho bên nhận đúng không? |

Cần dùng các cơ chế theo loại ứng dụng và luồng. Không bỏ một cơ chế chỉ vì đã có cơ chế khác.

Một confidential client có secret ở backend vẫn cần callback cụ thể. Một public client dùng PKCE vẫn cần callback cụ thể. Không đưa secret vào trình duyệt để bù cho cấu hình redirect rộng.

### Callback không chỉ kiểm tra có tham số code

Endpoint callback cần dùng thư viện giao thức tin cậy để xử lý lỗi, liên kết giao dịch, đổi code và xác minh kết quả theo thiết kế.

Nếu chỉ thấy `code` rồi coi người dùng đã đăng nhập, ứng dụng đã bỏ qua các điều kiện mà redirect URI không có nhiệm vụ giải quyết.

## 9. Tách callback và địa chỉ nghiệp vụ sau đăng nhập

Ứng dụng thường muốn đưa người dùng trở lại trang họ đang xem, chẳng hạn:

```text
/orders/123
/reports/monthly
/settings/profile
```

Không cần dùng từng URL nghiệp vụ làm redirect URI. Một cách thiết kế rõ ràng là:

```text
Redirect URI cố định:
  https://portal.example.internal/oidc/callback

Đích nội bộ sau đăng nhập:
  /orders/123
```

Ứng dụng lưu đích nội bộ trong giao dịch đăng nhập ở phía phù hợp, liên kết bằng dữ liệu ngẫu nhiên và xác minh khi quay lại. Không dùng `state` như một nơi chứa URL tùy ý rồi chuyển hướng mà không kiểm tra tính toàn vẹn, liên kết và chính sách đích.

### Giới hạn returnTo

Một chính sách có thể chỉ chấp nhận route nội bộ đã được chuẩn hóa và được ứng dụng biết đến. Cần kiểm tra các trường hợp dễ bị diễn giải khác nhau:

```text
/orders/123
//outside.example/path
https://outside.example/path
/redirect?to=https://outside.example
chuỗi được mã hóa hoặc chuẩn hóa thành một trong các dạng trên
```

Không kiểm tra chỉ bằng cách tìm chuỗi tên miền hoặc một tiền tố dễ nhầm. Sử dụng bộ phân tích URL phù hợp và quy tắc cho phép rõ ràng.

Ngay cả đích nội bộ cũng cần được kiểm tra quyền sau đăng nhập. Biết URL `/admin` không đồng nghĩa được phép mở chức năng quản trị.

## 10. Phân biệt những trường URL trong đăng ký client

| Trường hoặc khái niệm | Mục đích | Không thay thế cho |
|---|---|---|
| Valid Redirect URIs | Đích callback được phép cho luồng tương ứng | CORS hoặc kiểm tra quyền nghiệp vụ |
| Web Origins | Origin được phép cho các yêu cầu trình duyệt liên quan | Danh sách callback |
| Root URL | Cơ sở để giải quyết một số URL tương đối theo cấu hình | Việc khai báo mọi callback được tin cậy |
| Home URL/Base URL | Điểm vào hoặc trang ứng dụng theo chức năng cấu hình | Endpoint xử lý kết quả OIDC |
| Post-logout redirect | Đích điều hướng sau đăng xuất theo cơ chế được dùng | Callback của lần đăng nhập |
| ReturnTo nội bộ | Trang nghiệp vụ sau khi ứng dụng hoàn tất đăng nhập | Redirect URI gửi Keycloak |

Ví dụ:

```text
Web origin:
https://portal.example.internal

OIDC callback:
https://portal.example.internal/oidc/callback

Trang chủ:
https://portal.example.internal/

Trang sau logout:
https://portal.example.internal/signed-out
```

CORS không ngăn một điều hướng trình duyệt thông thường đến callback. Bật CORS chính xác không làm wildcard redirect trở nên an toàn.

URL sau đăng xuất cũng cần được giới hạn theo chính sách tương ứng. Không giả định mọi URI được phép khi đăng nhập tự động là đích hợp lệ cho đăng xuất, hoặc ngược lại.

## 11. Nhiều môi trường, preview và nhiều tên miền

### Phát triển, kiểm thử và sản xuất

Thông thường nên có client hoặc ranh giới cấu hình riêng cho các môi trường có mức tin cậy khác nhau.

```text
employee-portal-dev
  -> callback môi trường phát triển

employee-portal-test
  -> callback môi trường kiểm thử

employee-portal-prod
  -> https://portal.example.internal/oidc/callback
```

Một môi trường phát triển có thể có mã chưa được kiểm tra, người truy cập rộng hơn hoặc hostname tạm. Đưa callback của nó vào client sản xuất có thể nối hai phạm vi tin cậy mà tổ chức không chủ định nối.

Không để callback cũ tồn tại mãi sau khi môi trường đã bị hủy. Tên miền hoặc tài nguyên hosting không còn được quản lý có thể đổi chủ, trong khi Keycloak vẫn tin địa chỉ cũ.

### Preview deployment

Nếu mỗi nhánh có một hostname preview, cần cơ chế đăng ký và thu hồi có kiểm soát. Có thể dùng client tạm trong môi trường phù hợp hoặc cập nhật danh sách callback cụ thể qua quy trình được xác thực.

Không thay quy trình quản lý vòng đời bằng việc cho phép một họ địa chỉ rất rộng mà không xác định ai có thể tạo ứng dụng trong họ đó.

Khi tự động cập nhật client, dịch vụ cập nhật phải được giới hạn quyền và không nhận một callback tùy ý từ người không có thẩm quyền.

### Nhiều miền hoặc vùng triển khai

Nếu cùng một ứng dụng có nhiều miền hợp lệ, liệt kê callback cụ thể cho từng miền cần thiết hoặc thiết kế một điểm callback ổn định phù hợp kiến trúc.

Một tenant yêu cầu dùng tên miền riêng cần được xác minh quyền sở hữu và quy trình vận hành. Không biến trường “tên miền tenant” do người dùng tự nhập thành redirect URI được tin cậy ngay lập tức.

## 12. Native application và loopback là trường hợp riêng

Ứng dụng native có thể sử dụng callback qua custom URI scheme, URI HTTPS do ứng dụng kiểm soát hoặc loopback theo khả năng nền tảng và thiết kế giao thức.

Một số mô hình loopback cần cổng động. Đây là ngoại lệ cần được xử lý theo hướng dẫn cho native application và khả năng của phiên bản Keycloak, không phải lý do cho phép mọi cổng, host hoặc đường dẫn ở client web sản xuất.

Cần phân biệt:

- Loopback trên thiết bị người dùng với endpoint trên một máy chủ mạng.
- Public client với ứng dụng giữ secret ở backend.
- Quyền sở hữu scheme hoặc miền callback với việc bất kỳ ứng dụng nào cũng có thể đăng ký một scheme tương tự.

Sử dụng PKCE và cơ chế trình duyệt phù hợp với nền tảng. Không nhúng secret dùng chung vào ứng dụng native để tạo cảm giác rằng callback không còn quan trọng.

Với môi trường phát triển dùng HTTP trên loopback, tách cấu hình khỏi sản xuất. Không mở rộng quy tắc HTTP cho các hostname ngoài phạm vi thử nghiệm chỉ để dùng chung một client.

## 13. Reverse proxy và URI do ứng dụng tự tạo

Nhiều lỗi redirect xảy ra vì ứng dụng nhận yêu cầu bên trong qua HTTP nhưng người dùng truy cập bên ngoài bằng HTTPS.

```text
Trình duyệt:
  https://portal.example.internal

Reverse proxy -> ứng dụng:
  http://app-container:8080
```

Nếu ứng dụng tự sinh callback từ host hoặc scheme nội bộ, nó có thể gửi:

```text
http://app-container:8080/oidc/callback
```

Thêm URL nội bộ hoặc wildcard vào Keycloak không phải cách sửa đúng khi callback công khai cần là HTTPS. Hãy cấu hình URL bên ngoài và các quy tắc tin cậy proxy của ứng dụng cho chính xác.

### Không tin mọi forwarded header

Nếu ứng dụng dựa vào `Host` hoặc các header chuyển tiếp để tạo callback, cần chỉ tin thông tin do proxy được chấp nhận cung cấp và có cơ chế xử lý header phù hợp.

Một header do người gọi tùy ý điều khiển không nên biến thành URL được dùng trong giao dịch xác thực. Có thể ưu tiên một public base URL cố định hoặc cơ chế xác định URL đã được kiểm tra của framework/thư viện đang dùng.

Keycloak cũng cần có hostname và context path công khai nhất quán. Issuer, authorization endpoint và các endpoint khác không nên vô tình trỏ tới địa chỉ nội bộ ngoài hợp đồng triển khai.

## 14. Bảo vệ endpoint callback

Đăng ký chính xác chỉ xác định nơi nhận; endpoint đó vẫn phải được bảo vệ đúng.

Các yêu cầu thực tế gồm:

- HTTPS hợp lệ và cấu hình proxy nhất quán.
- Xử lý giao dịch bằng thư viện giao thức tin cậy.
- Không ghi code, token hoặc toàn bộ callback query vào log không cần thiết.
- Không tải các script không cần thiết trước khi xử lý kết quả.
- Không chuyển tiếp query giao thức sang trang nghiệp vụ hoặc dịch vụ bên ngoài.
- Tránh đưa dữ liệu nhạy cảm vào URL tồn tại lâu trong lịch sử và công cụ phân tích.
- Dọn URL sau khi hoàn tất xử lý bằng cách phù hợp với kiến trúc.

Nếu callback đi qua hệ thống CDN, access log, công cụ theo dõi lỗi hoặc phân tích truy cập, cần xem những thành phần đó có thu thập URL chứa dữ liệu giao thức không. Không chỉ kiểm tra log của ứng dụng chính.

Response mode khác nhau có thể đổi cách dữ liệu được gửi về, nhưng không loại bỏ nhu cầu giới hạn callback và bảo vệ endpoint nhận.

## 15. Bộ trường hợp chấp nhận và từ chối

Giả sử URI chuẩn là:

```text
https://portal.example.internal/oidc/callback
```

Trong môi trường thử nghiệm, xây dựng bộ kiểm tra theo chính sách mong muốn:

| URI thử | Kỳ vọng thiết kế |
|---|---|
| URI chuẩn đã đăng ký | Được chấp nhận |
| `https://portal-test.example.internal/oidc/callback` | Từ chối nếu không được đăng ký riêng |
| `http://portal.example.internal/oidc/callback` | Từ chối ở client sản xuất chỉ dùng HTTPS |
| `https://portal.example.internal/other-path` | Từ chối |
| `https://portal.example.internal/uploads/untrusted.html` | Từ chối |
| `https://portal.example.internal/redirect?to=https://outside.example` | Từ chối như một callback không được đăng ký |
| `https://portal.example.internal.outside.example/oidc/callback` | Từ chối |
| `https://outside.example/oidc/callback` | Từ chối |
| Một port không được đăng ký | Từ chối theo chính sách của client web này |
| URI có query ngoài hợp đồng | Từ chối hoặc xử lý đúng quy tắc cụ thể đã được xác minh, không mặc định cho qua |

Thử thêm trailing slash, chữ hoa path và biến thể mã hóa để xác nhận hệ thống không chấp nhận nhiều đích hơn thiết kế. Mọi khác biệt được hệ thống chuẩn hóa phải được hiểu rõ, không để thành một ngoại lệ không ai biết.

Bộ kiểm tra không chỉ quan sát trang cuối cùng. Nó cần xác nhận Keycloak có chấp nhận redirect URI hay không và kết quả giao thức có được gửi tới đích ngoài hợp đồng hay không.

## 16. Quy trình thu hẹp một cấu hình wildcard đang hoạt động

### Bước 1: tìm callback thực sự được dùng

Đối chiếu cấu hình ứng dụng, luồng đăng nhập và dữ liệu vận hành phù hợp. Không ghi lại toàn bộ URL có code hoặc token chỉ để thống kê callback.

Phân loại endpoint theo ứng dụng, môi trường, chủ sở hữu và mức tin cậy.

### Bước 2: xác định URI chuẩn

Chọn callback ổn định cho từng luồng cần thiết. Sửa cấu hình ứng dụng nếu nó tự dùng nhiều URL chỉ vì trang nghiệp vụ thay đổi.

### Bước 3: thêm callback cụ thể và kiểm tra

Chuẩn bị danh sách rõ ràng trong môi trường thử nghiệm hoặc quy trình triển khai phù hợp. Kiểm tra các đường đăng nhập đại diện trước khi gỡ mẫu rộng.

### Bước 4: bỏ wildcard và endpoint cũ

Sau khi xác nhận callback chuẩn, gỡ đường cho phép quá rộng cùng các URL không còn được sở hữu hoặc sử dụng.

Nếu đang xử lý một rủi ro bị khai thác thực tế, ưu tiên chặn đích không tin cậy theo kế hoạch sự cố thay vì kéo dài thời gian cho phép wildcard để chờ mọi công việc phụ hoàn tất.

### Bước 5: đối soát tất cả nguồn cấu hình

Cập nhật cấu hình được quản lý tự động, template client, import và quy trình tạo môi trường. Nếu chỉ sửa thủ công Admin Console, công cụ provisioning có thể đưa wildcard trở lại.

### Bước 6: đánh giá tác động trước thời điểm sửa

Thu hẹp redirect URI ngăn những yêu cầu tiếp theo dùng đích bị loại. Nó không tự thu hồi token đã được phát hành hoặc hủy mọi phiên tồn tại trước đó.

Nếu có bằng chứng kết quả xác thực đã tới endpoint không tin cậy, cần điều tra phạm vi, xử lý phiên, token và credential phù hợp với tình huống thực tế. Không kết luận đã xử lý xong chỉ vì cấu hình hiện tại trông chặt hơn.

## 17. Quản trị danh sách callback theo vòng đời ứng dụng

Mỗi callback nên có:

| Thông tin | Mục đích |
|---|---|
| Client và realm | Xác định hợp đồng tin cậy |
| URI cụ thể | Biết endpoint nào được nhận kết quả |
| Chủ sở hữu ứng dụng | Có người chịu trách nhiệm bảo vệ endpoint |
| Môi trường | Không trộn nhầm mức tin cậy |
| Lý do cần tồn tại | Tránh callback thừa hoặc sao chép vô thức |
| Điều kiện thu hồi | Dọn khi ứng dụng hoặc môi trường kết thúc |
| Kiểm tra tương ứng | Xác nhận chấp nhận URI đúng và từ chối URI sai |

Một callback mới là một đích tin cậy mới. Review thay đổi này cần xem quyền sở hữu hostname, đường dẫn, nội dung phục vụ ở đó và khả năng route chuyển tiếp đến nơi khác.

Với tự động đăng ký client hoặc Admin REST API, chính sách vẫn phải giới hạn ai được thêm callback nào. Một dịch vụ tạo client không nên có toàn quyền sửa mọi client chỉ để phục vụ một môi trường preview.

Theo dõi thay đổi quản trị ở mức phù hợp, đồng thời tránh lưu các bí mật giao thức vào bằng chứng. Cấu hình đích không còn tồn tại phải được dọn cùng vòng đời hosting, DNS và ứng dụng.

## 18. Sai lầm thường gặp

| Sai lầm | Cách điều chỉnh |
|---|---|
| Dùng `*` để vượt qua mọi lỗi mismatch | Xác định callback chuẩn và khai báo cụ thể |
| Cho toàn bộ path vì cùng hostname | Kiểm tra nội dung, route và mức tin cậy từng endpoint |
| Coi Web Origins là danh sách callback | Cấu hình CORS và redirect theo mục đích riêng |
| Có PKCE nên callback rộng vẫn ổn | Giữ đủ các lớp bảo vệ, không thay thế lẫn nhau |
| Dùng một client cho dev và prod | Tách theo ranh giới môi trường và credential |
| Đưa URL nghiệp vụ trực tiếp vào redirect URI | Dùng callback cố định và quản lý đích nội bộ trong giao dịch |
| Tin mọi `returnTo` hoặc forwarded host | Phân tích URL và kiểm soát nguồn dữ liệu |
| Gỡ môi trường nhưng giữ callback | Thu hồi đích tin cậy cùng vòng đời hostname và hosting |
| Sửa ở giao diện nhưng không sửa template | Cập nhật nguồn cấu hình có thẩm quyền |
| Thu hẹp URI là đã thu hồi token cũ | Xử lý truy cập đã phát hành riêng nếu cần |

## 19. Câu hỏi tự đánh giá

1. Vì sao client ID đúng chưa đủ để tin redirect URI trong yêu cầu?
2. Wildcard đường dẫn có thể đưa những loại endpoint nào ngoài callback vào phạm vi tin cậy?
3. Trong tình huống code bị quan sát ở đích không tin cậy, PKCE và xác thực client ảnh hưởng thế nào đến khả năng khai thác?
4. Vì sao một callback chính xác vẫn cần kiểm tra `state` và liên kết giao dịch?
5. Redirect URI khác URL nội bộ sau đăng nhập ở điểm nào?
6. CORS có ngăn việc chuyển hướng trình duyệt tới một callback sai không?
7. Tại sao phải sửa cấu hình proxy thay vì thêm URL nội bộ vào danh sách callback sản xuất?
8. Khi loại một wildcard, làm sao xác định ứng dụng hợp lệ vẫn đăng nhập được?
9. Callback của preview deployment cần được thu hồi khi nào và ở những nguồn cấu hình nào?
10. Thu hẹp redirect URI có làm access token đã phát hành mất hiệu lực ngay không?

Một danh sách redirect URI tốt là danh sách endpoint thực sự được thiết kế để nhận và xử lý kết quả giao thức. Giữ callback cụ thể, tách các môi trường có mức tin cậy khác nhau, kiểm soát chuyển hướng bên trong ứng dụng và xác minh đầy đủ giao dịch. Nhờ đó, kết quả xác thực được trao cho đúng ứng dụng qua đúng nơi đã được chấp nhận.