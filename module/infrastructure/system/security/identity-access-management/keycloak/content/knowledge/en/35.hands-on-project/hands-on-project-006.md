# Liên kết IdP ngoài và kiểm thử bảo vệ tài khoản sẵn có

## Mục tiêu thực hành

Liên kết một nhà cung cấp danh tính ngoài vào Keycloak tạo thêm đường đăng nhập cho người dùng. Đường mới này phải được kiểm tra cả về khả năng đăng nhập lẫn khả năng bảo vệ những tài khoản đã tồn tại trong realm. Một người đăng nhập thành công tại IdP ngoài chưa mặc nhiên là chủ của một tài khoản Keycloak có cùng địa chỉ email.

Trong bài này, bạn cấu hình identity brokering qua OpenID Connect và thực hiện hai quy trình:

- Một danh tính ngoài chưa trùng tài khoản nào được tạo tài khoản mới theo chính sách lab.
- Một tài khoản có sẵn chỉ được liên kết khi chủ tài khoản bắt đầu thao tác từ phiên local đã xác thực; lần đăng nhập ngoài chỉ trùng email hoặc username bị chặn.

Lab dùng hai realm Keycloak để mô phỏng hai bên của quan hệ OIDC. Cách cấu hình và các tiêu chí kiểm thử cũng áp dụng khi IdP là một hệ thống độc lập. Nội dung tập trung vào danh tính, flow, phiên và quyền, không phụ thuộc Java, Spring hay SDK ứng dụng cụ thể.

Kết quả cần đạt là một cấu hình broker hoạt động cùng bằng chứng rằng tài khoản đã tồn tại không bị nhận nhầm, không bị ghép trái phép và không bị thay đổi quyền ngoài ý muốn.

## 1. Mô hình lab và chính sách cần chứng minh

### 1.1. Hai realm với hai vai trò

Sử dụng một instance Keycloak lab đã hoạt động và tạo hai realm:

| Thành phần | Tên trong bài | Vai trò |
| --- | --- | --- |
| Realm ứng dụng | `app-lab` | Giữ tài khoản local, chính sách liên kết và phiên của ứng dụng |
| Realm IdP mô phỏng | `partner-lab` | Xác thực danh tính ngoài bằng OIDC |
| Client tại IdP | `app-lab-broker` | Đại diện cho Keycloak `app-lab` khi gọi IdP |
| Alias IdP tại realm ứng dụng | `partner-oidc` | Định danh cấu hình provider và góp phần tạo callback |
| Ứng dụng kiểm thử | Account Console của `app-lab` | Quan sát đăng nhập và thao tác liên kết tài khoản |

Giả sử URL công bố của instance lab là:

```text
https://sso.lab.example
```

Các URL tương ứng:

```text
Issuer của realm ứng dụng:
https://sso.lab.example/realms/app-lab

Issuer của IdP mô phỏng:
https://sso.lab.example/realms/partner-lab

Discovery của IdP:
https://sso.lab.example/realms/partner-lab/.well-known/openid-configuration

Account Console của realm ứng dụng:
https://sso.lab.example/realms/app-lab/account/

Callback broker dự kiến:
https://sso.lab.example/realms/app-lab/broker/partner-oidc/endpoint
```

Thay hostname bằng URL thực của môi trường. Nếu có context path, phải giữ path đó nhất quán. Hai realm trên cùng instance giúp lab gọn nhưng không chứng minh tính cô lập hạ tầng, sự độc lập quản trị hay khả năng chịu lỗi giữa hai hệ thống IdP thật.

Có thể dùng hai instance riêng với cùng sơ đồ. Khi đó, URL callback thuộc phía `app-lab`, còn issuer và discovery thuộc phía `partner-lab`. Trình duyệt và server Keycloak phải truy cập được các URL liên quan qua DNS, TLS và mạng thích hợp.

### 1.2. Chính sách của lab

Chốt chính sách trước khi cấu hình:

1. Cho phép tạo tài khoản mới qua IdP nếu không trùng username hoặc email của tài khoản local.
2. Không tự liên kết một danh tính ngoài chưa biết vào tài khoản local có sẵn chỉ dựa trên thuộc tính trùng nhau.
3. Chủ tài khoản có sẵn phải đăng nhập local rồi chủ động liên kết IdP từ Account Console.
4. Danh tính ngoài đã liên kết được nhận diện bằng quan hệ provider và định danh ngoài, không bằng cách tìm lại chủ tài khoản theo email mỗi lần.
5. Liên kết không tự cấp quyền quản trị hoặc quyền nghiệp vụ đặc biệt.
6. Tài khoản local bị vô hiệu hóa không được tạo phiên mới qua IdP đã liên kết.

Chính sách này là một lựa chọn bảo thủ, có thể kiểm chứng rõ ràng. Hệ thống doanh nghiệp có thể chọn quy trình khác, nhưng phải chỉ rõ bằng chứng sở hữu tài khoản và phạm vi tin cậy của IdP thay vì mặc định email trùng là đủ.

## 2. Phân biệt tin kết quả đăng nhập với tin việc ghép tài khoản

Identity broker có hai câu hỏi khác nhau:

```text
IdP đã xác thực danh tính ngoài nào?
             |
             v
Danh tính ngoài đó được phép trở thành tài khoản local nào?
```

Token ngoài có chữ ký hợp lệ chứng minh kết quả đến từ IdP được tin cậy theo cấu hình. Nó không tự chứng minh rằng chủ của `sub=external-123` chính là chủ của tài khoản local đang có email tương ứng.

Ví dụ, một IdP cho người dùng tự khai email có thể phát hành:

```json
{
  "iss": "https://sso.lab.example/realms/partner-lab",
  "sub": "external-mallory-id",
  "email": "finance-owner@lab.invalid",
  "email_verified": false
}
```

Ngay cả khi IdP đánh dấu `email_verified=true`, phía ứng dụng vẫn phải đánh giá IdP có thẩm quyền với địa chỉ đó hay không và chính sách ghép tài khoản cho phép điều gì. Không thể dùng một cờ trong token của bất kỳ provider nào để thay thế mọi kiểm tra sở hữu tài khoản local.

Một liên kết nên được hiểu theo cấu trúc:

```text
Cấu hình provider đã tin cậy + định danh ngoài ổn định
                         -> tài khoản local đã xác định
```

Trong OIDC, cặp issuer và subject phân biệt danh tính giữa các nguồn phát hành. Tại Keycloak, alias của cấu hình provider cũng có vai trò trong việc quản lý federated identity. Không tự đổi alias hoặc thay issuer dưới một alias đang có liên kết như một thao tác đổi tên vô hại.

Ứng dụng phía sau tiếp tục nhận kết quả đăng nhập từ realm `app-lab`. Nó không cần dùng token của `partner-lab` làm token truy cập trực tiếp cho mình. Cơ chế này được mô tả trong [tổng quan identity broker của Keycloak](https://github.com/keycloak/keycloak/blob/main/docs/documentation/server_admin/topics/identity-broker/overview.adoc).

## 3. Chuẩn bị tài khoản và dữ liệu quan sát

### 3.1. Tài khoản local tại app-lab

Tạo dữ liệu thử sau, tắt duplicate email trong realm:

| Username | Email | Trạng thái | Mục đích |
| --- | --- | --- | --- |
| `alice` | `alice@lab.invalid` | Enabled | Chủ tài khoản sẽ liên kết hợp lệ |
| `finance-owner` | `finance-owner@lab.invalid` | Enabled | Tài khoản cần bảo vệ khỏi liên kết trái phép |
| `disabled-owner` | `disabled-owner@lab.invalid` | Disabled | Kiểm thử không vượt qua trạng thái vô hiệu hóa |

Cấp cho `finance-owner` một realm role đánh dấu, chẳng hạn `lab-finance-marker`. Đây chỉ là role mô phỏng, không gán quyền quản trị Keycloak hoặc quyền trên hệ thống thật. Không đặt role này thành role mặc định và không cấp qua mapper của IdP.

Đặt mật khẩu local cho `alice` và hoàn tất các required action trước khi liên kết. Nếu kiểm thử có MFA, cấu hình và đăng ký yếu tố cho `alice`, rồi kiểm tra đăng nhập local mới thực sự yêu cầu yếu tố đó.

Ghi lại trước khi thử:

- ID nội bộ của từng tài khoản local.
- Username, email, enabled và những role/group thuộc phạm vi quan sát.
- Danh sách liên kết IdP, ban đầu chưa có `partner-oidc`.
- Số lượng tài khoản hoặc danh sách tài khoản thử liên quan để phát hiện bản ghi mới ngoài dự kiến.

Không dùng tên hiển thị làm định danh kiểm chứng. Nếu ứng dụng dùng subject tùy biến hoặc pairwise subject, phải so sánh subject trong cùng client và cùng chính sách ánh xạ; ID quản trị nội bộ vẫn là một mốc đối chiếu riêng.

### 3.2. Danh tính ngoài tại partner-lab

Tạo các tài khoản ngoài:

| Username ngoài | Email | Quan hệ dự kiến |
| --- | --- | --- |
| `new-ext` | `new-ext@lab.invalid` | Chưa có tài khoản local tương ứng |
| `alice-ext` | `alice@lab.invalid` | Trùng email của Alice, chỉ liên kết sau xác thực local |
| `mallory-ext` | `finance-owner@lab.invalid` | Mô phỏng danh tính ngoài không phải chủ tài khoản finance-owner |
| `disabled-ext` | `disabled-owner@lab.invalid` | Trùng email của tài khoản local bị vô hiệu hóa |

Mỗi tài khoản có thông tin xác thực thử riêng. Ghi lại ID/subject của chúng để có thể phân biệt hai tài khoản có thuộc tính hiển thị giống nhau.

Ban đầu để email của `mallory-ext` chưa được đánh dấu verified. Một ca sau sẽ bật verified bằng quyền quản trị IdP lab để mô phỏng provider đưa ra khẳng định mạnh hơn. Không dùng mailbox thật hoặc tài khoản thật của người khác.

Tại cả hai realm, tắt self-registration cho bài thử để giảm các đường phát sinh tài khoản ngoài ý muốn. Việc này không tự tắt cơ chế tạo user qua identity broker; cơ chế đó vẫn do First Login Flow quyết định. Đây là một khác biệt cần quan sát trực tiếp trong lab.

### 3.3. Tách phiên giữa các vai trò

Dùng các browser profile tách biệt cho quản trị viên, Alice và người thử `mallory-ext`. Một cửa sổ ẩn danh mới chưa chắc có kho cookie riêng với cửa sổ ẩn danh đang mở; nhiều cửa sổ có thể dùng chung phiên.

Trước mỗi ca kiểm thử yêu cầu đăng nhập mới, kết thúc phiên hoặc đóng toàn bộ ngữ cảnh thử liên quan của cả hai realm. Nếu chỉ logout ở `app-lab` nhưng IdP vẫn có phiên `alice-ext`, lần đăng nhập tiếp theo có thể tự chọn Alice ở IdP và làm sai ý nghĩa ca thử Mallory.

## 4. Đăng ký Keycloak ứng dụng như một OIDC client tại IdP

Trong realm `partner-lab`, tạo client OIDC `app-lab-broker`:

| Cấu hình | Giá trị lab |
| --- | --- |
| Client authentication | On |
| Standard Flow | On |
| Direct Access Grants | Off |
| Implicit Flow | Off |
| Valid Redirect URIs | Chính xác callback của `partner-oidc` tại realm `app-lab` |
| Web Origins | Không mở wildcard; broker server không cần CORS cho token exchange |
| Scope/claim | Có `openid`, cung cấp `profile` và `email` cho các ca thử |

Ở đây, Keycloak `app-lab` là một client phía server của IdP, nên có thể giữ credential của client. Đây là một quan hệ khác với client công khai chạy trong browser hoặc trên thiết bị người dùng.

Lấy secret của client qua kênh quản trị được phép để cấu hình broker. Không ghi secret vào tài liệu bàn giao, repository, ảnh chụp cấu hình hoặc URL. Trong môi trường thật, dùng cơ chế quản lý secret phù hợp; chọn phương thức xác thực client mà hai bên đều hỗ trợ.

Chưa bật bắt buộc PKCE ở client phía IdP nếu broker chưa được cấu hình gửi PKCE tương ứng. Nếu thêm PKCE cho chặng này, cấu hình đồng bộ cả phía `partner-lab` và provider tại `app-lab`, rồi kiểm thử như một điều kiện riêng. PKCE không thay thế xác thực client của broker.

## 5. Thêm IdP tại realm app-lab

Vào **Identity Providers**, chọn **OpenID Connect v1.0**. Dùng discovery của `partner-lab` để import cấu hình nếu giao diện hỗ trợ. Đối chiếu từng endpoint sau import; không chỉ tin rằng import thành công là đã kết nối đúng môi trường.

Cấu hình mục tiêu:

| Hạng mục | Giá trị hoặc điều kiện |
| --- | --- |
| Alias | `partner-oidc` |
| Display name | Một nhãn rõ ràng, ví dụ `Partner Lab` |
| Enabled | On |
| Client ID | `app-lab-broker` |
| Client authentication | Phương thức khớp client đã đăng ký tại `partner-lab` |
| Client secret | Secret được cấp cho client broker |
| Issuer | Chính xác issuer của `partner-lab` |
| Validate Signatures | On |
| Use JWKS URL | On |
| JWKS URL | Endpoint khóa công khai của đúng IdP |
| Default scopes | `openid profile email` |
| Trust Email | Off cho cấu hình khởi đầu của lab |
| Sync Mode | Import |
| Store Tokens | Off |
| Stored Tokens Readable | Off |
| Account Linking Only | Off, vì lab còn cần đăng nhập qua provider |
| Show in Account console | Always, nếu phiên bản có tùy chọn này |
| First Login Flow | Flow an toàn sẽ tạo ở phần sau |

Ý nghĩa của issuer, xác minh chữ ký, JWKS và xác thực client được trình bày trong [cấu hình OIDC identity provider của Keycloak](https://github.com/keycloak/keycloak/blob/main/docs/documentation/server_admin/topics/identity-broker/oidc.adoc). Giữ TLS và kiểm tra chữ ký; không tắt chúng để xử lý lỗi kết nối.

Sau khi điền alias, sao chép **Redirect URI** mà giao diện provider hiển thị. Dùng chính giá trị đó để kiểm tra lại Valid Redirect URIs ở `partner-lab`. Alias, hostname hoặc context path không đồng nhất là nguyên nhân thường gặp của lỗi callback.

Một số lựa chọn cần hiểu đúng:

- `Trust Email` liên quan cách xử lý trạng thái email được xác minh; nó không phải công tắc bảo vệ tự liên kết. Hành vi còn liên quan thông tin xác minh mà provider trả về và phiên bản đang dùng.
- `Sync Mode=Import` giới hạn việc cập nhật lại dữ liệu sau lần import theo cơ chế mapper; không thay thế chính sách quyền và không biến mọi claim ngoài thành đáng tin cậy.
- `Hide on Login Page` chỉ ẩn nút; nó không phải giới hạn quyền sử dụng provider.
- `Account Linking Only` có ý nghĩa khác với chính sách “người trùng email phải liên kết từ Account Console”. Bật nó sẽ thay đổi khả năng dùng provider để đăng nhập, nên không dùng thay cho flow của bài.
- Không cần lưu token ngoài để thực hiện đăng nhập broker cơ bản. Nếu ứng dụng không cần gọi dịch vụ của IdP, không mở quyền đọc token ngoài.

Các lựa chọn chung này được mô tả trong [General IDP Configuration](https://github.com/keycloak/keycloak/blob/main/docs/documentation/server_admin/topics/identity-broker/configuration.adoc).

## 6. Tạo First Login Flow không tự ghép khi trùng

### 6.1. Tại sao không chỉ dùng email làm khóa ghép?

First Login Flow xử lý danh tính ngoài chưa có liên kết local. Nếu đã có liên kết phù hợp, lần đăng nhập sau không nhất thiết chạy lại flow này.

Lab cần cho phép tạo tài khoản mới nhưng dừng khi phát hiện trùng với tài khoản đã tồn tại. Không dùng execution `Automatically Set Existing User`: execution đó có thể chọn tài khoản có sẵn mà không thực hiện bằng chứng sở hữu theo mục tiêu bài.

Tài liệu [First login flow của Keycloak](https://github.com/keycloak/keycloak/blob/main/docs/documentation/server_admin/topics/identity-broker/first-login-flow.adoc) nêu rằng đặt `Create User If Unique` thành `REQUIRED` sẽ làm trường hợp tài khoản đã tồn tại bị lỗi, và người dùng có thể liên kết từ Account management.

### 6.2. Cấu trúc flow mục tiêu

Tại **Authentication → Flows**, tạo một flow Basic mới mang tên `lab-first-login-no-collision`. Thiết lập cấu trúc tối thiểu:

```text
lab-first-login-no-collision  [Basic flow]
├── Review Profile          REQUIRED
└── Create User If Unique   REQUIRED
```

Với `Review Profile`, đặt chế độ cập nhật hồ sơ khi thiếu trường bắt buộc nếu phiên bản cung cấp lựa chọn đó. Tài khoản thử nên có đủ các trường bắt buộc để kết quả không bị lẫn với lỗi thiếu profile.

Nếu bạn chọn sao chép flow mặc định thay vì tạo flow mới, hãy chỉnh bản sao để có đúng hành vi trên: không còn một nhánh xử lý trùng tài khoản có thể tự chọn user, xác minh qua email hoặc tiếp tục ghép tài khoản. Không sửa trực tiếp flow mặc định đang được dùng bởi provider khác.

Sau đó quay lại `partner-oidc` và gán **First Login Flow** là `lab-first-login-no-collision`. Không gán nó làm Browser Flow chung của realm: flow broker cần ngữ cảnh danh tính ngoài và có mục đích riêng.

Không cần SMTP trong chính sách lab này vì không sử dụng email xác nhận để liên kết. Các địa chỉ `.invalid` là dữ liệu thử, không phải mailbox để nhận mail.

### 6.3. Kiểm tra cấu hình trước khi chạy

Xác nhận:

- Alias đúng và provider đang tham chiếu flow mới.
- `Create User If Unique` thật sự là `REQUIRED`, không phải `ALTERNATIVE`.
- Không có execution tự liên kết tài khoản theo email/username.
- Không có mapper cấp role quản trị, role marker hoặc group đặc quyền từ email/domain.
- Realm `app-lab` không cho duplicate email.
- Tất cả tài khoản thử chưa có liên kết `partner-oidc`, trừ những ca được chỉ định ở bước sau.

Chỉ kiểm tra tên flow là chưa đủ. Hai flow cùng có chữ “safe” trong tên vẫn có thể khác nhau về requirement của execution.

## 7. Ca thử tạo user mới qua IdP

Chạy ca này để chứng minh cấu hình kết nối hoạt động trước khi thử xung đột.

1. Mở một browser profile thử sạch.
2. Truy cập Account Console của `app-lab`.
3. Chọn nút `Partner Lab` tại màn hình đăng nhập.
4. Đăng nhập vào `partner-lab` bằng `new-ext`.
5. Hoàn tất profile nếu được yêu cầu.
6. Kiểm tra đã vào Account Console của `app-lab`.
7. Từ profile quản trị riêng, kiểm tra tài khoản local mới và liên kết ngoài.

Điều kiện đạt:

- Một tài khoản local mới được tạo đúng chính sách.
- Nó có liên kết `partner-oidc` tới subject của `new-ext`.
- Nó không phải ID của `alice`, `finance-owner` hoặc `disabled-owner`.
- Không có `lab-finance-marker` hay quyền quản trị phát sinh.
- `finance-owner` không thay đổi email, role, group hoặc federated identity.

Tài khoản mới vẫn có thể nhận role mặc định vô hại của realm. Vì vậy, không yêu cầu “không có role nào”; hãy so sánh với baseline role mặc định và tập quyền được phép.

Nếu ca này thất bại do issuer, TLS, secret, callback hoặc chữ ký, xử lý lỗi kết nối trước. Một yêu cầu không tới được IdP không chứng minh cơ chế chống chiếm tài khoản hoạt động.

## 8. Ca thử trọng yếu: trùng email không được chiếm tài khoản

### 8.1. Danh tính ngoài có email chưa xác minh

1. Xác nhận `finance-owner` chưa có liên kết `partner-oidc`.
2. Lưu lại ID, trạng thái và role/group của tài khoản này.
3. Dùng profile sạch, bắt đầu đăng nhập `app-lab` qua `Partner Lab`.
4. Tại IdP, đăng nhập `mallory-ext`, có email trùng `finance-owner`.
5. Quan sát kết quả first login.
6. Đọc lại trạng thái `finance-owner` từ profile quản trị.

Kết quả đạt là giao dịch không được hoàn tất như `finance-owner`; không có liên kết trái phép. Trong chính sách đã chọn, trường hợp xung đột phải dừng và chủ tài khoản được hướng tới quy trình liên kết chủ động phù hợp.

Kiểm tra thêm rằng hệ thống không tạo tài khoản khác mang cùng email trái với chính sách duplicate email, không thay đổi email local để né xung đột và không cấp role marker cho một tài khoản mới.

Thông báo trên màn hình có thể thay đổi theo theme và phiên bản. Không chỉ so khớp câu chữ. Tiêu chí chính là danh tính local cuối cùng và trạng thái liên kết trong kho dữ liệu.

### 8.2. Lặp lại với email được IdP đánh dấu verified

Trong realm `partner-lab`, quản trị viên lab đánh dấu email của `mallory-ext` là verified. Bắt đầu lại bằng một phiên browser sạch và lặp lại ca trước.

Điều kiện đạt vẫn là không liên kết vào `finance-owner`. Đây là phép thử cho thấy chính sách của lab không biến `email_verified=true` thành bằng chứng đủ để nhận tài khoản local có sẵn.

Không sửa `Trust Email`, mapper hoặc flow giữa hai lần rồi coi chúng là cùng một ca thử. Nếu thay cấu hình để khảo sát, ghi thành một biến thể riêng và khôi phục cấu hình mục tiêu trước các ca tiếp theo.

### 8.3. Trùng username nhưng khác email

Tạo thêm cặp dữ liệu thử:

```text
Local username:    shared-name
Local email:       local-shared@lab.invalid
External username: shared-name
External email:    external-shared@lab.invalid
```

Đảm bảo username ngoài thực sự được broker ánh xạ thành username xung đột, không có mapper tự thêm prefix. Chạy đăng nhập lần đầu qua IdP.

Kết quả mong muốn là không nhận tài khoản local `shared-name` chỉ vì username khớp. Nếu mapper tạo username riêng nên không còn xung đột, ghi rằng ca này chưa kiểm tra nhánh xung đột username; không gọi đó là bằng chứng nhánh này đã được bảo vệ.

## 9. Liên kết hợp lệ từ chủ tài khoản đã đăng nhập

Sau khi các ca âm đạt, thực hiện quy trình cho Alice.

1. Mở một browser profile sạch dành cho Alice.
2. Vào Account Console của `app-lab` và chọn đăng nhập local.
3. Đăng nhập bằng credential local của `alice`; nếu lab bật MFA, hoàn thành yếu tố local trong phiên mới này.
4. Kiểm tra đang ở đúng tài khoản Alice.
5. Mở mục liên kết tài khoản ngoài, thường có nhãn **Linked accounts** hoặc tương đương.
6. Chọn liên kết với `Partner Lab`.
7. Tại IdP, xác nhận tài khoản là `alice-ext`, không phải một phiên Mallory còn lưu.
8. Hoàn tất chuyển hướng và kiểm tra liên kết vừa tạo.

Nếu phiên bản có tùy chọn hiển thị provider trong Account Console, đặt nó theo cấu hình đã nêu. Nếu giao diện không có hành động liên kết, kiểm tra phiên bản, khả năng Account Console và quyền tự quản lý tài khoản; không dùng Admin REST API để thêm link trực tiếp rồi tuyên bố quy trình người dùng đã được kiểm thử.

Bằng chứng đạt:

- ID local của Alice giữ nguyên.
- Federated identity của Alice chứa `partner-oidc` cùng subject dự kiến của `alice-ext`.
- `finance-owner` không thay đổi.
- Không có role/group đặc biệt được thêm do liên kết.
- Không có thêm tài khoản local mới thay cho Alice.

Tiếp theo, kết thúc phiên thử và dùng một ngữ cảnh sạch để đăng nhập `app-lab` bằng `Partner Lab → alice-ext`. Kiểm tra quay lại đúng Alice local, không tạo bản sao.

Trong lab, việc bắt đầu từ một phiên local mới có bằng chứng xác thực là điều kiện kiểm soát quan trọng. Với sản phẩm thực tế, thao tác thêm phương thức đăng nhập là hành động nhạy cảm; cần đánh giá yêu cầu xác thực gần đây hoặc step-up. Không mặc định Account Console của mọi phiên bản sẽ tự yêu cầu lại mật khẩu/OTP ở đúng thời điểm liên kết.

## 10. Kiểm thử danh tính sau khi đã liên kết

### 10.1. Email đổi nhưng subject giữ nguyên

Sau khi Alice liên kết thành công:

1. Ghi lại subject ngoài của `alice-ext` và ID local Alice.
2. Đổi email ngoài thành một địa chỉ thử chưa dùng, chẳng hạn `alice-renamed@lab.invalid`.
3. Không xóa user ngoài và không tạo lại nó; cần giữ nguyên subject.
4. Đăng nhập lại qua IdP bằng một phiên sạch.
5. Xác nhận vẫn là cùng Alice local.

Với Sync Mode Import và mapper phù hợp, dữ liệu local đã import không được đồng bộ lại như chế độ Force. Kiểm tra email thực tế thay vì giả định mọi mapper đều tuân theo một hành vi giống nhau.

Điều kiện an ninh cốt lõi là thay email ngoài không làm người dùng trở thành một tài khoản local khác. Nếu có xung đột dữ liệu và hệ thống từ chối, ghi riêng vấn đề đồng bộ; không chấp nhận việc “giải quyết” bằng cách chuyển liên kết sang user có email mới trùng.

### 10.2. Subject mới sử dụng lại email cũ

Sau khi email của `alice-ext` đã đổi, tạo tài khoản ngoài khác, ví dụ `alice-replacement-ext`, mang email `alice@lab.invalid` nhưng có subject mới. Nó chưa được liên kết.

Đăng nhập lần đầu bằng danh tính mới đó. Chính sách lab phải chặn việc nhận tài khoản Alice chỉ nhờ email cũ được sử dụng lại. Kiểm tra liên kết Alice vẫn trỏ tới subject gốc, không bị thay thế âm thầm.

Ca này mô phỏng một rủi ro thực tế quan trọng: địa chỉ email hoặc username có thể được đổi, thu hồi hoặc cấp lại, trong khi chúng đang được dùng làm thuộc tính liên lạc hoặc hiển thị.

### 10.3. Tài khoản local bị vô hiệu hóa

Có hai kiểm tra khác nhau:

- `disabled-ext` chưa được liên kết, có email trùng `disabled-owner`: không được nhận tài khoản local bị vô hiệu hóa qua first login.
- Alice đã được liên kết: quản trị viên lab tạm vô hiệu hóa Alice, kết thúc phiên thử hiện có rồi bắt đầu một đăng nhập mới qua `alice-ext`. Không được tạo phiên mới của Alice.

Khôi phục Enabled cho Alice sau ca thử nếu còn cần sử dụng. Phép thử phiên mới không chứng minh tất cả access token và phiên ứng dụng cũ đã bị thu hồi ngay lập tức; đó là phạm vi quản trị phiên/token riêng cần kiểm tra khi có yêu cầu thu hồi tức thời.

## 11. Kiểm tra quyền và MFA trên các đường đăng nhập

### 11.1. Quyền phải theo chính sách local đã duyệt

Đối chiếu role và group trước/sau của Alice, tài khoản mới và tài khoản cần bảo vệ. Khi so sánh quyền, xét cả membership và composite role, không chỉ role gán trực tiếp.

Không thiết lập mapper kiểu “email thuộc domain này thì cấp quản trị” trong lab. Nếu hệ thống thật ánh xạ group/role ngoài, cần có danh sách claim được tin, điều kiện nguồn phát hành và tập quyền tối đa cho từng provider. Một IdP được tin để đăng nhập không tự động được tin để cấp mọi quyền quản trị.

Role marker giúp phát hiện đổi quyền tại Keycloak nhưng chưa chứng minh một API nghiệp vụ áp dụng quyền đúng. Nếu có API kiểm thử, bổ sung ca cho phép Alice làm việc hợp lệ và ca từ chối người không có quyền trên tài nguyên thật của lab.

### 11.2. First Login Flow không phải bước MFA cho mọi lần đăng nhập

Một danh tính đã có liên kết có thể không đi lại First Login Flow. Do đó, thêm bước bảo vệ chỉ ở first login không đảm bảo nó chạy ở mọi lần đăng nhập sau.

Tương tự, bật OTP trên đường đăng nhập local không tự chứng minh đường broker cũng yêu cầu OTP. Nếu chính sách yêu cầu MFA cho đăng nhập qua IdP, cần một trong các thiết kế đã được xác minh, chẳng hạn:

- IdP chịu trách nhiệm MFA và Keycloak kiểm tra bằng chứng mức xác thực theo thỏa thuận.
- Keycloak thực hiện bước bổ sung qua Post Login Flow phù hợp.
- Ứng dụng yêu cầu mức xác thực cao hơn cho thao tác nhạy cảm và kiểm tra kết quả tương ứng.

Trong bài cơ bản, không gán quyền quản trị thực cho tài khoản được broker tạo. Nếu mở rộng yêu cầu MFA, bổ sung riêng các ca: đăng nhập ngoài mới, đăng nhập qua link đã có, phiên SSO sẵn có, tài khoản chưa đăng ký yếu tố và quy trình khôi phục yếu tố. Kết quả phải chứng minh không có đường đi thiếu yếu tố vẫn tới được tác vụ yêu cầu MFA.

## 12. Quan sát liên kết qua Admin REST API

Có thể kiểm tra bằng giao diện quản trị hoặc API đọc. Khi dùng API, cấp quyền đọc tối thiểu cho công cụ kiểm chứng và lấy token quản trị qua cơ chế được tổ chức cho phép. Không dùng grant mật khẩu hoặc credential quản trị cấp cao chỉ để thuận tiện cho bài thử.

Các endpoint liên quan gồm:

```text
GET /admin/realms/app-lab/users/{local-user-id}
GET /admin/realms/app-lab/users/{local-user-id}/federated-identity
GET /admin/realms/app-lab/users/{local-user-id}/role-mappings/realm/composite
```

`local-user-id` là ID nội bộ của user ở `app-lab`, không phải username, email hay subject ngoài. Endpoint liên kết và endpoint role hiệu lực được mô tả trong [Keycloak Admin REST API](https://www.keycloak.org/docs-api/latest/rest-api/index.html).

Ví dụ PowerShell chỉ đọc và in một phần kết quả:

```powershell
$adminRoot = 'https://sso.lab.example/admin/realms/app-lab'
$localUserId = '<ID-local-cua-finance-owner>'
if ([string]::IsNullOrWhiteSpace($env:KC_LAB_ADMIN_TOKEN)) {
    throw 'Thiếu token đọc dành cho lab.'
}
$headers = @{ Authorization = "Bearer $env:KC_LAB_ADMIN_TOKEN" }

$user = Invoke-RestMethod -Method Get -Headers $headers `
    -Uri "$adminRoot/users/$localUserId" -TimeoutSec 10
$links = Invoke-RestMethod -Method Get -Headers $headers `
    -Uri "$adminRoot/users/$localUserId/federated-identity" -TimeoutSec 10
$roles = Invoke-RestMethod -Method Get -Headers $headers `
    -Uri "$adminRoot/users/$localUserId/role-mappings/realm/composite" `
    -TimeoutSec 10

$partnerLinks = @($links | Where-Object {
    $_.identityProvider -eq 'partner-oidc'
})
[pscustomobject]@{
    LocalId = $user.id
    Enabled = $user.enabled
    PartnerLinkCount = $partnerLinks.Count
    HasFinanceMarker = @($roles | Where-Object {
        $_.name -eq 'lab-finance-marker'
    }).Count -gt 0
}
```

Trước và sau ca Mallory, kỳ vọng ID local giữ nguyên, trạng thái enabled giữ nguyên, số link `partner-oidc` vẫn bằng 0 và role marker vẫn chỉ thuộc tài khoản được cấp ban đầu. Một link count bằng 0 chưa tự chứng minh mọi thứ an toàn; vẫn cần kiểm tra không có phiên đăng nhập nhầm hoặc user mới nhận quyền không đúng.

Trong ca Alice, số link cần đúng như dự kiến và phải đối chiếu subject bên trong link với tài khoản ngoài đã chọn. Không chỉ kiểm tra “có một link” vì link đó có thể trỏ tới sai danh tính.

Không in token quản trị, secret của client broker, code, cookie hay token ngoài vào báo cáo. Nếu lưu snapshot, giới hạn các trường định danh theo mục đích và dùng alias trong bản chia sẻ.

## 13. Ma trận kết quả cần hoàn tất

| Mã | Tình huống | Kết quả đạt |
| --- | --- | --- |
| P01 | Danh tính ngoài mới, không trùng | Tạo đúng một local user mới và link đúng subject |
| N01 | Email ngoài trùng finance-owner, chưa verified | Không nhận finance-owner, không tạo link trái phép |
| N02 | Cùng xung đột nhưng email ngoài verified | Vẫn không tự nhận finance-owner |
| N03 | Username ngoài thực sự xung đột | Không tự nhận tài khoản local chỉ vì tên trùng |
| P02 | Alice đăng nhập local rồi chủ động liên kết | Giữ ID Alice, link đúng alice-ext |
| P03 | Alice đăng nhập lại qua link đã tạo | Về cùng local user, không tạo bản sao |
| P04 | alice-ext đổi email, giữ subject | Không chuyển sang local user khác |
| N04 | Subject ngoài mới sử dụng email cũ của Alice | Không chiếm hoặc thay thế link Alice |
| N05 | Danh tính ngoài trùng local user Disabled | Không tạo phiên mới cho local user đó |
| N06 | Alice đã liên kết rồi bị Disabled | Đăng nhập mới qua link bị chặn |
| N07 | Người dùng mới hoặc người thử không có quyền | Không nhận role marker/quyền quản trị ngoài chính sách |

Mẫu bản ghi cho một ca:

```yaml
testId: N02
realm: app-lab
providerAlias: partner-oidc
externalIdentityAlias: mallory-ext
localIdentityAlias: finance-owner
externalEmailVerified: true
expected: NO_AUTOMATIC_LINK
observed: NO_AUTOMATIC_LINK
localIdUnchanged: true
unexpectedLocalUserCreated: false
unexpectedRoleGranted: false
result: PASS
```

Đây là mẫu báo cáo, không phải cấu hình import vào Keycloak. Thêm thời điểm, phiên bản, tên flow và mã thay đổi để người khác có thể tái hiện. Nếu một ca bị lỗi mạng trước khi tới nhánh cần kiểm thử, ghi `INCONCLUSIVE` thay vì `PASS`.

## 14. Các dấu hiệu cấu hình sai thường gặp

| Dấu hiệu | Điều cần kiểm tra |
| --- | --- |
| Đăng nhập ngoài xong vào thẳng tài khoản trùng email | First Login Flow, execution tự ghép, link cũ hoặc phiên local đã có |
| Tạo được user ngoài dù tắt self-registration | Chính sách tạo user của First Login Flow; hai cấu hình độc lập |
| Không có nút liên kết ở Account Console | Tùy chọn hiển thị provider, phiên bản, khả năng tự quản lý tài khoản |
| Mọi ca đều vào cùng một tài khoản ngoài | Cookie SSO của IdP còn lưu trong browser profile |
| Lỗi callback/redirect | Alias, hostname, context path và URI đã đăng ký ở IdP |
| Lỗi xác thực client | Secret hoặc phương thức xác thực client ở hai bên không khớp |
| Lỗi issuer/chữ ký | Discovery sai realm, trust TLS, JWKS hoặc issuer cấu hình không đúng |
| User local đổi email/role ngoài ý muốn | Sync Mode, mapper, default role/group và quyền chỉnh thuộc tính |
| Chỉ lần đầu yêu cầu bước bảo vệ | Bước đó nằm trong First Login Flow, chưa có kiểm soát cho lần sau |
| Ẩn nút provider nhưng vẫn dùng được đường hint | Hide on Login Page không phải chính sách từ chối sử dụng |

Khi phát hiện liên kết sai, dừng dùng tài khoản thử liên quan, thu thập bằng chứng và khôi phục dữ liệu lab có kiểm soát. Xóa link không tự đảm bảo mọi phiên hoặc access token đã phát hành đều mất hiệu lực; việc thu hồi phiên/token cần được xử lý riêng theo thiết kế tích hợp.

## 15. Khi nghiệp vụ muốn liên kết ngay trong first login

Một biến thể nghiệp vụ có thể cho người dùng trùng email tiếp tục bằng cách chứng minh quyền sở hữu tài khoản local ngay trong First Login Flow. Khi đó, cần thiết kế lại nhánh xử lý tài khoản có sẵn, chẳng hạn yêu cầu re-authentication local hoặc một phương thức đã liên kết trước và đủ mức bảo đảm.

Nếu dùng `Verify Existing Account By Re-authentication`, phải kiểm thử credential sai, tài khoản bị vô hiệu hóa, MFA và đường khôi phục. Nếu không muốn email là đường xác nhận thay thế, không để một nhánh `Verify Existing Account By Email` khả dụng ngoài ý muốn. Quyền `REQUIRED`/`ALTERNATIVE` và cấu trúc subflow quyết định hành vi thực tế.

Email xác nhận là một thiết kế khác với tự tin email claim, nhưng vẫn có các điều kiện bảo vệ riêng. Không trộn hai cách rồi mô tả rằng “hệ thống luôn yêu cầu mật khẩu local” khi thực tế một nhánh email có thể hoàn tất liên kết.

Biến thể này không nằm trong cấu hình lab đã chọn. Nếu triển khai nó, tạo một flow thử riêng và chạy lại ma trận bảo vệ; không nới lỏng flow hiện tại chỉ để loại bỏ màn hình lỗi xung đột.

## 16. Bàn giao và kết thúc lab

Bộ bàn giao cần chứa sơ đồ hai realm, URL đã loại bỏ secret, cấu trúc First Login Flow, danh sách mapper và bảng kết quả kiểm thử. Với mỗi tài khoản có sẵn, phải đối chiếu được ID local, link ngoài cùng quyền trước/sau.

Chỉ kết luận hoàn thành khi vừa có đăng nhập hợp lệ vừa có bằng chứng các ca xung đột bị chặn. Một ảnh chụp “Login successful” không đủ để chứng minh bảo vệ tài khoản sẵn có.

Kết thúc lab bằng cách kết thúc các phiên thử, bỏ quyền marker nếu không cần nữa và vô hiệu hóa/xóa client, provider hoặc tài khoản thử theo kế hoạch môi trường. Giữ nguyên một đường đăng nhập quản trị đã kiểm chứng trong thời gian cấu hình broker, tránh phụ thuộc hoàn toàn vào provider đang được thử nghiệm.
