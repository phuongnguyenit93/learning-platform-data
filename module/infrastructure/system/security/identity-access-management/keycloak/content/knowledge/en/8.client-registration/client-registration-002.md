# Public client, confidential client và khả năng giữ bí mật

Khi đăng ký một client với Keycloak, quyết định đầu tiên không nên là ứng dụng viết bằng công nghệ gì, mà là **thành phần nào thực hiện giao thức và thành phần đó có thể giữ thông tin xác thực khỏi người dùng cuối hay không**.

Một ứng dụng chạy hoàn toàn trong trình duyệt hoặc được phân phối tới thiết bị người dùng thường không thể giữ một client secret dùng chung. Một backend được tổ chức kiểm soát có thể giữ secret hoặc private key trong môi trường máy chủ và dùng chúng để xác thực với Keycloak. Sự khác biệt này là cơ sở để phân loại public client và confidential client.

Bài học thuộc chương **Đăng ký client**, áp dụng cho Keycloak như nền tảng danh tính tập trung. Nội dung tập trung vào OAuth 2.0 và OpenID Connect, không phụ thuộc ngôn ngữ lập trình hay framework bảo mật của ứng dụng.

## 1. Client là thành phần tham gia giao thức

Trong OAuth và OIDC, client là thành phần yêu cầu hoặc sử dụng quá trình cấp token theo cấu hình đã đăng ký. Client có thể là:

- Ứng dụng web chạy trong trình duyệt.
- Ứng dụng di động hoặc desktop.
- Backend của ứng dụng web.
- Backend phục vụ riêng cho frontend, thường gọi là BFF.
- Dịch vụ chạy nền gọi API bằng danh tính máy.

Một sản phẩm có thể chứa nhiều thành phần với khả năng bảo vệ thông tin xác thực khác nhau. Không nhất thiết dùng một đăng ký client duy nhất cho toàn bộ sản phẩm.

Ví dụ:

```text
Nền tảng học trực tuyến
├── SPA trong trình duyệt
├── Ứng dụng di động
├── Backend quản lý phiên
└── Tác vụ đồng bộ dữ liệu ban đêm
```

SPA và ứng dụng di động thường là public client khi chúng trực tiếp thực hiện luồng OAuth. Backend và tác vụ nền có thể là confidential client nếu được vận hành trong môi trường giữ được thông tin xác thực.

## 2. Public và confidential có nghĩa gì?

| Tiêu chí | Public client | Confidential client |
|---|---|---|
| Giữ thông tin xác thực dùng chung khỏi người dùng cuối | Không thể dựa vào khả năng này | Có thể trong kiến trúc và môi trường vận hành phù hợp |
| Xác thực client bằng secret hoặc private key với Keycloak | Không dựa vào một bí mật dùng chung được nhúng trong bản phân phối | Có cơ chế xác thực client được cấu hình |
| Ví dụ thường gặp | SPA, ứng dụng mobile hoặc desktop trực tiếp làm OAuth | Backend web, BFF, dịch vụ máy–máy |
| Luồng tương tác thường dùng | Authorization Code với PKCE | Authorization Code, thường kết hợp PKCE, hoặc client credentials nếu đúng mục đích |
| Có thể nhận token? | Có | Có |
| Có nghĩa được truy cập ẩn danh? | Không | Không |

Từ `public` nói về giới hạn bảo vệ thông tin xác thực của client. Nó không có nghĩa người dùng không cần đăng nhập, token không được kiểm tra hoặc API phải mở công khai.

Từ `confidential` cũng không nói rằng token đã được mã hóa hay ứng dụng tự có mọi quyền. Nó chỉ là cơ sở cho việc dùng cơ chế xác thực client phù hợp với khả năng bảo vệ thông tin xác thực.

## 3. Client ID là định danh, không phải bí mật

`client_id` giúp Keycloak xác định đăng ký client và cấu hình cần áp dụng. Giá trị này thường xuất hiện trong yêu cầu điều hướng của trình duyệt, nên không được dùng làm bằng chứng duy nhất rằng người gọi là client đáng tin cậy.

Ví dụ:

```text
client_id=learning-spa
```

Người khác biết giá trị đó không đồng nghĩa họ biết client secret hay có quyền của một người dùng. Tuy nhiên, Keycloak vẫn phải kiểm tra redirect URI, luồng được phép, PKCE và các điều kiện giao thức tương ứng.

Ngược lại, `client_secret` hoặc private key dùng để xác thực client là dữ liệu cần được bảo vệ. Gửi cả `client_id` và một chuỗi mang tên `secret` từ JavaScript không làm ứng dụng trở thành confidential nếu mọi người đều có thể đọc được chuỗi đó.

## 4. Vì sao SPA và ứng dụng phân phối không giữ được secret dùng chung?

### 4.1. Mã chạy trong trình duyệt nằm trong phạm vi người dùng quan sát

Nếu một secret xuất hiện trong bundle JavaScript, mã nguồn trang, file cấu hình tải về hoặc request do trình duyệt gửi, người dùng có thể lấy được nó.

Các cách sau không tạo ra khả năng giữ bí mật:

- Minify hoặc làm rối mã JavaScript.
- Đổi tên biến chứa secret.
- Mã hóa secret nhưng đặt luôn khóa giải mã trong ứng dụng.
- Đưa secret vào biến môi trường của quá trình build frontend rồi đóng gói vào bundle.
- Chỉ ẩn giá trị khỏi giao diện người dùng.

Biến môi trường ở thời điểm build không đồng nghĩa biến đó chỉ tồn tại trên máy chủ. Nếu kết quả được đưa vào mã gửi xuống trình duyệt, giá trị đã trở thành dữ liệu của bản phân phối.

### 4.2. Bản cài mobile và desktop cũng được phân phối ra ngoài

Một secret cố định được nhúng vào mọi bản cài có thể bị trích xuất bằng phân tích ứng dụng, bộ nhớ hoặc hành vi chạy. Kho lưu trữ an toàn trên thiết bị hữu ích để bảo vệ dữ liệu riêng của một bản cài, nhưng không biến một secret chung đã phân phối cho mọi người thành bí mật chỉ nhà phát triển biết.

Một số kiến trúc nâng cao có thể dùng khóa riêng theo từng thiết bị hoặc cơ chế xác thực khác. Chúng cần thiết kế, cấp phát và quản lý khóa riêng; không phải lý do để nhúng cùng một client secret vào mọi bản cài rồi coi đó là confidential client.

### 4.3. Backend là một ranh giới khác

Nếu trình duyệt chỉ nói chuyện với một backend, còn backend giữ thông tin xác thực và thực hiện trao đổi token với Keycloak, backend có thể là confidential client. Secret phải ở backend; không được trả về trình duyệt qua một endpoint cấu hình.

Việc sản phẩm có backend chưa đủ để gọi mọi thành phần là confidential. Cần xác định chính xác ai nhận authorization code, ai gọi token endpoint và thông tin xác thực đi qua đâu.

## 5. Cấu hình tương ứng trong Keycloak

Đối với client OIDC, giao diện Keycloak hiện nay thường dùng lựa chọn **Client authentication**:

- Tắt: phù hợp với public client không xác thực bằng thông tin bí mật của client.
- Bật: client cần phương thức xác thực phù hợp, thường được dùng cho confidential client.

Ở các phiên bản hoặc tài liệu cũ, cách trình bày có thể dùng lựa chọn access type như `public` hoặc `confidential`. Cần đọc theo ý nghĩa khả năng xác thực của client, không chỉ theo vị trí một nút trong giao diện.

### 5.1. Không nhầm các công tắc khác nhau

| Thiết lập hoặc khả năng | Ý nghĩa chính |
|---|---|
| Client authentication | Client có xác thực với Keycloak bằng phương thức cấu hình hay không |
| Standard flow | Cho phép luồng Authorization Code tương ứng |
| Service account hoặc khả năng client credentials | Cho phép client dùng danh tính máy theo cấu hình |
| Direct access grants | Liên quan đến luồng gửi thông tin đăng nhập người dùng trực tiếp, không biến client thành confidential |
| Authorization Services | Khả năng quản lý resource, scope và policy cho resource server khi được cấu hình |

Bật `Authorization` không có nghĩa đã bật xác thực client. Bật client authentication cũng không tự cấp quyền quản trị realm.

### 5.2. Confidential không bắt buộc chỉ dùng shared secret

Tùy cấu hình và khả năng được hỗ trợ, client có thể xác thực bằng secret hoặc cơ chế dựa trên chữ ký, chẳng hạn JWT được ký bằng private key. Cần chọn phương thức theo yêu cầu vận hành và quản lý khóa.

Không phải confidential client nào cũng nên lấy một chuỗi secret rồi sao chép vào nhiều dịch vụ. Một hệ thống có nhiều workload nên cân nhắc danh tính riêng, phạm vi riêng và cách xoay vòng phù hợp.

## 6. Authorization Code với PKCE cho public client

### 6.1. Mục đích của PKCE

Public client không có secret dùng chung đáng tin cậy để xác thực ở token endpoint. PKCE ràng buộc authorization code với một giá trị ngẫu nhiên do client tạo riêng cho lần yêu cầu đó.

Quá trình khái quát:

1. Client tạo `code_verifier` có entropy cao.
2. Client tính `code_challenge` từ verifier bằng phương thức `S256`.
3. Client gửi challenge trong yêu cầu cấp authorization code.
4. Sau khi nhận code, client gửi code cùng verifier đến token endpoint.
5. Keycloak kiểm tra verifier khớp challenge trước khi cấp token.

```text
code_challenge = BASE64URL(SHA256(code_verifier))
```

Cách mã hóa, tập ký tự và độ dài phải tuân theo thư viện/giao thức được sử dụng. Không dùng một verifier cố định cho mọi người dùng hoặc mọi phiên.

### 6.2. Ví dụ yêu cầu điều hướng

Các giá trị dưới đây là placeholder minh họa, không phải một yêu cầu có thể chạy nguyên trạng:

```http
GET /realms/learning/protocol/openid-connect/auth?response_type=code&client_id=learning-spa&redirect_uri=https%3A%2F%2Flearn.example.com%2Fcallback&scope=openid%20profile&state=<random-state>&nonce=<random-nonce>&code_challenge=<challenge>&code_challenge_method=S256 HTTP/1.1
Host: sso.example.com
```

Client phải quản lý và kiểm tra các giá trị tương quan theo thư viện và luồng OIDC. PKCE, `state` và `nonce` có trách nhiệm khác nhau; không bỏ kiểm tra của thư viện chỉ vì đã bật PKCE.

### 6.3. Đổi code lấy token

```http
POST /realms/learning/protocol/openid-connect/token HTTP/1.1
Host: sso.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&client_id=learning-spa&code=<authorization-code>&redirect_uri=https%3A%2F%2Flearn.example.com%2Fcallback&code_verifier=<original-verifier>
```

Không có client secret trong yêu cầu của public client này. Keycloak vẫn kiểm tra code, client, redirect URI, PKCE và các điều kiện khác của luồng.

### 6.4. PKCE không thay thế mọi cơ chế bảo vệ

PKCE bảo vệ mối ràng buộc của code với yêu cầu gốc. Nó không tự xử lý:

- Mã độc hoặc XSS chạy trong chính ứng dụng.
- Token đã bị lộ sau khi cấp.
- Redirect URI quá rộng.
- API không xác minh audience hoặc role.
- Phiên ứng dụng được thiết kế không an toàn.

Public client cần PKCE cùng cấu hình redirect chặt chẽ, thư viện OIDC phù hợp và cách quản lý token tương xứng với môi trường chạy.

## 7. Confidential client trong ứng dụng web có backend

### 7.1. Code được đổi tại máy chủ

Trong mô hình backend web, trình duyệt được chuyển tới Keycloak để xác thực, sau đó code quay về callback của backend. Backend dùng thông tin xác thực của mình để đổi code lấy token.

```mermaid
sequenceDiagram
    participant B as Trình duyệt
    participant W as Backend web
    participant K as Keycloak
    B->>W: Bắt đầu đăng nhập
    W-->>B: Điều hướng tới Keycloak
    B->>K: Yêu cầu xác thực
    K-->>B: Chuyển về callback với code
    B->>W: Gửi code tới callback
    W->>K: Code, PKCE verifier và xác thực client
    K-->>W: Token
    W-->>B: Phiên ứng dụng theo thiết kế
```

Thông tin xác thực client và token có thể được giữ ở backend. Trình duyệt có thể chỉ giữ cookie phiên ứng dụng theo kiến trúc đã chọn.

### 7.2. Ví dụ dùng client secret

Với phương thức `client_secret_basic` đã được cấu hình, hình dạng yêu cầu có thể là:

```http
POST /realms/learning/protocol/openid-connect/token HTTP/1.1
Host: sso.example.com
Authorization: Basic <encoded-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=<authorization-code>&redirect_uri=https%3A%2F%2Fapp.example.com%2Foidc%2Fcallback&code_verifier=<original-verifier>
```

Thư viện OAuth/OIDC cần tạo thông tin xác thực đúng định dạng của phương thức đã chọn. Base64 trong HTTP Basic không phải mã hóa bảo mật; HTTPS vẫn là yêu cầu nền tảng.

Nếu client dùng phương thức khác, chẳng hạn JWT được ký bằng private key, yêu cầu sẽ có cách xác thực tương ứng. Không thêm secret vào request một cách tùy ý khi client đã được cấu hình dùng phương thức khác.

### 7.3. Confidential client vẫn có lợi từ PKCE

Client authentication và PKCE giải quyết những phần khác nhau:

- Client authentication chứng minh bên gọi token endpoint nắm thông tin xác thực phù hợp của client.
- PKCE gắn code với giao dịch ủy quyền mà client đã khởi tạo.

Vì vậy, có secret không phải lý do mặc định để bỏ PKCE. Cần cấu hình thư viện và Keycloak để áp dụng phương thức phù hợp, thường là `S256` cho luồng code.

## 8. SPA trực tiếp và mô hình BFF

Hai kiến trúc đều có thể phục vụ giao diện chạy trong trình duyệt, nhưng OAuth client nằm ở vị trí khác nhau.

| Tiêu chí | SPA trực tiếp thực hiện OAuth | Frontend dùng BFF |
|---|---|---|
| Thành phần là OAuth client | Mã chạy trong trình duyệt | Backend BFF |
| Phân loại thường dùng | Public | Confidential nếu backend giữ được thông tin xác thực |
| Nơi đổi code | Trình duyệt | BFF |
| Nơi giữ client secret/private key | Không có shared secret đáng tin cậy ở frontend | Backend |
| Token truy cập có thể ở trình duyệt? | Có, theo kiến trúc | Có thể được giữ hoàn toàn ở BFF |
| Bảo vệ bổ sung cần chú ý | XSS, vòng đời token, redirect, CORS | Cookie phiên, CSRF, XSS, vòng đời phiên và quyền của BFF |

BFF không tự làm hệ thống an toàn chỉ bằng việc chuyển secret ra khỏi frontend. Backend vẫn cần xác minh phiên, giới hạn thao tác được proxy, bảo vệ CSRF khi dùng cookie và ngăn lộ token qua log hoặc response.

Nếu frontend vẫn trực tiếp gọi token endpoint với secret lấy từ BFF, secret đã bị đưa trở lại môi trường public và ranh giới thiết kế không còn đúng.

## 9. Ứng dụng native: chọn public theo mô hình phân phối

Ứng dụng mobile hoặc desktop trực tiếp thực hiện đăng nhập thường nên dùng Authorization Code với PKCE theo cấu hình dành cho native client.

Các điểm cần xét:

- Dùng cơ chế trình duyệt hệ thống hoặc tác nhân xác thực phù hợp thay vì tự thu thập mật khẩu người dùng trong ứng dụng.
- Chọn redirect URI phù hợp với nền tảng và kiểm soát việc ứng dụng nào có thể nhận callback.
- Với cơ chế loopback hoặc URI scheme, áp dụng đúng quy tắc của nền tảng và máy chủ xác thực.
- Tạo verifier riêng cho mỗi lần đăng nhập.
- Bảo vệ token được lưu trên thiết bị theo khả năng của hệ điều hành.

Không sao chép cấu hình redirect của SPA sang native client mà không xem xét khác biệt về callback. Cũng không kết luận ứng dụng là confidential chỉ vì nó được phát hành trên một kho ứng dụng có kiểm duyệt.

Nếu ứng dụng native gọi một backend riêng và backend mới là bên thực hiện OAuth, cần mô tả rõ ranh giới đó. Backend có thể là confidential client, nhưng thông tin xác thực của backend phải tiếp tục nằm ở backend.

## 10. Machine-to-machine và client credentials

Một tác vụ nền không có người dùng tương tác có thể dùng client credentials để nhận token theo danh tính của client/service account, khi khả năng này được bật và cấp quyền phù hợp.

Client credentials yêu cầu xác thực client. Không thiết kế public client dùng một secret nhúng sẵn trong bản phân phối để giả làm dịch vụ đáng tin cậy.

Ví dụ ngữ cảnh:

```text
Client: nightly-course-sync
Môi trường chạy: worker do tổ chức vận hành
Phương thức xác thực: secret hoặc chữ ký theo cấu hình
Quyền cần dùng: đồng bộ danh mục khóa học
Người dùng cuối: không có trong giao dịch này
```

Cần giới hạn:

- Role của service account.
- Phạm vi role được đưa vào token.
- Audience của API đích.
- Các luồng cấp token thực sự cần thiết.
- Người hoặc hệ thống được quyền đọc và xoay vòng thông tin xác thực.

Token máy không chứng minh một học viên hay quản trị viên cụ thể đã phê duyệt hành động. Nếu cần hành động nhân danh người dùng, phải chọn thiết kế giao thức phù hợp thay vì gán tên người dùng vào một thuộc tính tùy ý của client credentials.

## 11. Redirect URI, origin và quyền truy cập là các lớp riêng

### 11.1. Redirect URI vẫn phải chặt với cả hai loại client

Một confidential client có secret không nên vì thế dùng redirect URI rộng tùy ý. Authorization response vẫn đi qua trình duyệt và phải quay về địa chỉ đã được kiểm soát.

Ưu tiên đăng ký callback cụ thể cho từng môi trường. Tránh cho phép wildcard rộng hoặc nhận địa chỉ callback tùy ý từ request người dùng rồi sử dụng mà không kiểm tra.

### 11.2. CORS không phải xác thực client

Web origin và CORS điều khiển hành vi truy cập từ trình duyệt theo cơ chế trình duyệt. Chúng không làm cho một SPA giữ được secret và không phải hàng rào xác thực cho mọi chương trình HTTP ngoài trình duyệt.

Một origin được phép không tự nhận mọi role. Ngược lại, cấu hình CORS sai có thể làm luồng trình duyệt thất bại dù token và quyền được cấu hình đúng.

### 11.3. Public không có nghĩa API bỏ xác minh token

API nhận token từ public client vẫn phải xác minh chữ ký, issuer, audience, thời hạn và quyền đối với tài nguyên.

Khả năng xác minh JWT bằng khóa công khai của Keycloak không đòi hỏi phải chia sẻ client secret với mọi API. Client secret dùng cho xác thực client không phải khóa ký JWT của realm và không phải mặc định là khóa để giải mã access token.

### 11.4. Confidential không đồng nghĩa có quyền nghiệp vụ

Xác thực client thành công chỉ giải quyết một điều kiện của việc cấp token hoặc gọi endpoint tương ứng. Role của người dùng/service account, scope, mapper và chính sách API vẫn quyết định quyền thực tế.

Tương tự, client authentication không phải MFA của người dùng. Hai cơ chế bảo vệ hai chủ thể khác nhau.

## 12. Quản lý secret và private key cho confidential client

Confidential client chỉ đúng với giả định thiết kế khi môi trường vận hành thực sự bảo vệ thông tin xác thực.

Các thực hành cần có:

- Lưu secret hoặc private key trong cơ chế quản lý bí mật phù hợp với hạ tầng.
- Cấp quyền đọc cho đúng workload và người vận hành cần thiết.
- Không đưa thông tin xác thực vào repository, frontend, ảnh container công khai hoặc log.
- Có quy trình xoay vòng và phối hợp cập nhật các instance.
- Tách client giữa môi trường và các workload có quyền khác nhau.
- Theo dõi lỗi xác thực và cách xử lý khi thông tin xác thực bị lộ.

Một secret dùng chung cho nhiều dịch vụ làm khó truy vết và tăng phạm vi ảnh hưởng khi lộ. Tách client theo danh tính vận hành thường giúp cấp quyền và xoay vòng chính xác hơn.

Khi dùng private key để ký client assertion, cần bảo vệ khóa riêng, quản lý khóa công khai mà Keycloak tin cậy và tạo assertion với thời hạn, audience cùng các ràng buộc chống sử dụng lại phù hợp. Khóa công khai có thể được công bố theo cơ chế đã chọn; private key phải ở phạm vi client kiểm soát.

## 13. Khi phát hiện secret bị nhúng vào frontend

Không coi việc đổi tên biến hoặc làm rối bundle là khắc phục. Cần xử lý cả thông tin đã lộ và thiết kế client.

Quy trình tham khảo:

1. Xác định client, môi trường và các luồng đang bật.
2. Đánh giá quyền có thể sử dụng bằng thông tin xác thực đã lộ, đặc biệt service account nếu client credentials được bật.
3. Xoay vòng hoặc thu hồi thông tin xác thực theo khả năng của triển khai.
4. Xóa secret khỏi bản phân phối và đường trả cấu hình.
5. Chuyển frontend trực tiếp sang public client với PKCE, hoặc chuyển việc thực hiện giao thức sang backend confidential đúng nghĩa.
6. Kiểm tra lại redirect, scope, audience và các quyền được gán.
7. Rà soát log, token và phiên cần xử lý theo tác động đã xác định.

Lộ client secret không đồng nghĩa tự động biết mật khẩu mọi người dùng hoặc có mọi token của họ. Tác động phụ thuộc luồng được bật và quyền của client. Tuy nhiên, một secret đã được phân phối công khai không thể tiếp tục được coi là bằng chứng chỉ client hợp lệ biết.

Nếu secret cũ bị đưa vào lịch sử repository hoặc artifact build, chỉ xóa khỏi phiên bản hiện tại chưa làm bí mật trở lại. Cần thay thông tin xác thực và xử lý các bản phân phối theo quy trình của hệ thống.

## 14. Chọn loại client bằng câu hỏi cụ thể

Có thể dùng chuỗi câu hỏi sau trước khi đăng ký:

```text
Ai gọi token endpoint?
├── Mã chạy trên thiết bị người dùng
│   └── Không dựa vào shared secret nhúng sẵn → public + code/PKCE phù hợp
└── Backend/workload do tổ chức vận hành
    ├── Có bảo vệ được secret/private key → cân nhắc confidential
    └── Chưa bảo vệ được → sửa ranh giới và quản lý bí mật trước
```

Sau đó xác định tiếp:

1. Có người dùng tương tác hay là danh tính máy?
2. Callback được nhận bởi frontend, native app hay backend?
3. Cần những luồng nào và có thể tắt những luồng nào?
4. Thông tin xác thực được lưu, cấp phát và xoay vòng ở đâu?
5. Token được giữ và gửi tới tài nguyên nào?
6. API xác minh và giới hạn quyền như thế nào?

Không chọn confidential chỉ vì nghe có vẻ an toàn hơn. Nếu môi trường không giữ được thông tin xác thực, cấu hình đó dựa trên một giả định sai. Public client được thiết kế đúng với PKCE và các ràng buộc phù hợp phản ánh trung thực ranh giới của ứng dụng.

## 15. Ví dụ cho một nền tảng đào tạo

| Thành phần | Đăng ký client tham khảo | Lý do |
|---|---|---|
| SPA trực tiếp làm OIDC | Public, Authorization Code + PKCE | Mã chạy trong trình duyệt không giữ shared secret |
| Ứng dụng mobile trực tiếp làm OIDC | Public, Authorization Code + PKCE | Bản cài được phân phối tới người dùng |
| Backend web quản lý phiên | Confidential, code flow và xác thực client phù hợp | Code được đổi và thông tin xác thực được giữ tại máy chủ |
| BFF cho cổng quản trị | Confidential nếu giữ được khóa/secret | Trình duyệt có thể chỉ sử dụng phiên ứng dụng |
| Worker đồng bộ danh mục | Confidential, client credentials nếu phù hợp | Danh tính máy và thông tin xác thực thuộc workload |
| API kiểm tra JWT được gửi tới | Cấu hình resource server theo kiến trúc | Việc kiểm tra token khác với việc khởi tạo đăng nhập hoặc giữ client secret |

Đăng ký API có thể tham gia mô hình role, audience hoặc Authorization Services tùy thiết kế. Không suy ra rằng mọi API phải đổi code hoặc chia sẻ secret với frontend.

Nếu cùng sản phẩm có nhiều thành phần, tách client giúp dùng redirect riêng, luồng riêng và quyền riêng. Không dùng secret của worker để làm frontend có vẻ được xác thực.

## 16. Kiểm tra trước khi đưa vào sử dụng

| Tình huống kiểm tra | Kết quả cần xác nhận |
|---|---|
| Tìm trong bundle frontend và response cấu hình | Không có client secret hoặc private key của confidential client |
| Public client đổi code với verifier đúng | Thành công theo luồng đã cấu hình |
| Public client dùng verifier sai hoặc thiếu khi bắt buộc PKCE | Bị từ chối |
| Code được đổi lại lần nữa | Không được coi như một giao dịch cấp token mới hợp lệ |
| Callback ngoài danh sách được phép | Bị từ chối theo cấu hình redirect |
| Confidential client thiếu hoặc sai thông tin xác thực | Không được cấp token chỉ vì biết client ID |
| Client dùng phương thức xác thực khác cấu hình | Bị từ chối hoặc xử lý theo chính sách đã xác nhận |
| Public client yêu cầu client credentials | Không được dùng như danh tính máy đã xác thực |
| Service account có ít role | Token không tự có quyền ngoài mapping và scope được cấp |
| API nhận token sai audience | Bị từ chối |
| Xoay vòng secret/key | Workload cập nhật được và thông tin cũ bị xử lý đúng chính sách |
| BFF dùng cookie phiên | Có kiểm soát phiên và CSRF phù hợp |

Các bài kiểm tra nên dùng tài khoản và client thử nghiệm, không đưa token hay thông tin xác thực production vào công cụ bên ngoài.

Điều cần nắm vững là phân loại theo **khả năng bảo vệ thông tin xác thực tại nơi thực hiện giao thức**. Từ đó mới chọn cấu hình Keycloak, luồng cấp token và cách bảo vệ phù hợp. Client authentication, PKCE, xác thực người dùng và kiểm tra quyền tại API bổ sung cho nhau; mỗi cơ chế phải được đặt đúng vị trí trong kiến trúc.