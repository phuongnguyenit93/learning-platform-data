# Public client và confidential client trong từng luồng

Phân loại public hay confidential nói về khả năng client bảo vệ thông tin xác thực của chính nó. Lựa chọn luồng lại nói về cách client nhận quyền và token trong một ngữ cảnh cụ thể. Hai quyết định liên quan nhưng không thay thế cho nhau.

Một public client có thể dùng Authorization Code với PKCE để người dùng đăng nhập. Một confidential client có thể dùng cùng luồng cho người dùng hoặc dùng client credentials cho danh tính máy. Không thể chỉ nhìn một nút client authentication rồi kết luận hệ thống đã chọn đúng luồng hay đã cấp đúng quyền.

Bài học thuộc chương **Luồng OIDC**, phân biệt yêu cầu của từng luồng trong Keycloak, bao gồm các luồng OAuth được dùng trong cùng nền tảng. Nội dung áp dụng cho web, SPA, native app và dịch vụ ở nhiều nền tảng, không phụ thuộc ngôn ngữ hay framework bảo mật.

## 1. Tách ba trục trước khi chọn cấu hình

### 1.1. Chủ thể đang được xác thực là ai?

- **Người dùng:** một con người đăng nhập bằng mật khẩu, passkey, MFA hoặc IdP theo cấu hình.
- **Client:** một ứng dụng/workload chứng minh nó giữ thông tin xác thực phù hợp.

Xác thực client không chứng minh một người dùng đã đăng nhập. Xác thực người dùng cũng không tự chứng minh một chương trình có thể giữ bí mật của client.

### 1.2. Client giữ bí mật ở đâu?

| Thành phần thực hiện giao thức | Phân loại thường phù hợp |
|---|---|
| SPA trong trình duyệt | Public |
| Mobile/desktop phân phối tới người dùng, trực tiếp làm OAuth | Public theo mô hình không dựa vào shared secret nhúng sẵn |
| Backend web/BFF giữ thông tin xác thực tại máy chủ | Confidential nếu ranh giới vận hành thật sự bảo vệ được |
| Worker máy chủ có secret/private key được cấp phát riêng | Confidential |

Một sản phẩm có thể có nhiều client. Không cần dùng cùng đăng ký cho SPA, mobile và worker chỉ vì chúng cùng thương hiệu.

### 1.3. Luồng nào phù hợp công việc?

Người dùng tương tác trên trình duyệt, thiết bị nhập liệu hạn chế và tác vụ không có người dùng là các ngữ cảnh khác nhau. Chọn luồng từ ngữ cảnh đó, sau đó cấu hình phương thức xác thực client tương ứng.

## 2. Ma trận tổng quan theo luồng

| Luồng | Public client | Confidential client | Điểm cần nhớ |
|---|---|---|---|
| Authorization Code | Phù hợp với PKCE S256 và callback đúng | Phù hợp với xác thực client, thường kết hợp PKCE | PKCE và client authentication bổ sung cho nhau |
| Refresh token grant | Có thể dùng khi được cấp và cho phép | Dùng với xác thực client theo cấu hình | Không biến refresh thành lần đăng nhập bằng mật khẩu |
| Client credentials | Không phù hợp với danh tính máy đã xác thực | Phù hợp nếu bật và cấp quyền đúng | Không có người dùng cuối trong giao dịch này |
| Device Authorization | Có thể phù hợp cho thiết bị không giữ shared secret | Có thể dùng nếu thiết bị/client thực sự giữ được credential và triển khai hỗ trợ | Cần bật khả năng device flow và xử lý polling đúng |
| Direct Access Grants/password grant | Có thể được cấu hình trong hệ thống tương thích cũ | Có thể được cấu hình cùng xác thực client | Không chọn như cách thay thế code flow cho ứng dụng mới |
| Implicit/hybrid cũ | Không nên chọn chỉ để tránh bước đổi code | Có secret không bảo vệ được mọi dữ liệu đi qua front channel | Ưu tiên code flow với PKCE theo kiến trúc phù hợp |

Bảng mô tả mô hình giao thức và cách sử dụng, không khẳng định mọi tổ hợp đều được bật sẵn hoặc được mọi phiên bản Keycloak cho phép. Client policy, luồng xác thực và các tính năng đang dùng có thể giới hạn thêm.

## 3. Authorization Code: cả hai loại client đều dùng được

### 3.1. Public client

SPA hoặc native app trực tiếp làm OAuth có thể dùng:

```text
response_type=code
PKCE: S256
Client authentication: không dựa vào shared secret nhúng sẵn
```

Authorization request mang `client_id`, callback, state, nonce theo OIDC và code challenge. Sau khi nhận code, public client gửi code cùng verifier gốc đến token endpoint.

```text
Token request:
- grant_type=authorization_code
- client_id
- code
- redirect_uri của giao dịch
- code_verifier
```

Không có shared secret của frontend trong mô hình này. Keycloak vẫn kiểm tra code, client, callback, PKCE và các điều kiện còn lại.

### 3.2. Confidential client

Backend nhận code và đổi token tại máy chủ:

```text
Token request:
- grant_type=authorization_code
- code
- redirect_uri của giao dịch
- code_verifier khi dùng PKCE
- xác thực client theo phương thức đã cấu hình
```

Thông tin xác thực có thể là secret hoặc cơ chế dựa trên chữ ký phù hợp. Nó không được gửi xuống trình duyệt chỉ để trình duyệt tự hoàn tất bước này.

### 3.3. PKCE khác client secret

PKCE dùng verifier riêng cho từng giao dịch để ràng buộc việc sử dụng code. Secret/private key xác thực danh tính client theo cơ chế đăng ký.

```text
Client authentication:
Ai đang gọi token endpoint với danh tính client?

PKCE:
Bên đổi code có biết verifier của giao dịch đã tạo code không?
```

Có secret không phải lý do mặc định bỏ PKCE. Có PKCE không phải lý do bỏ xác thực của confidential client.

### 3.4. Ví dụ hai kiến trúc giao diện web

| Kiến trúc | Ai đổi code? | Loại client |
|---|---|---|
| SPA trực tiếp làm OIDC | JavaScript trong trình duyệt | Public |
| Frontend dùng BFF | Backend BFF | Confidential nếu giữ được credential |

Dùng cùng thư viện giao diện không có nghĩa cùng loại client. Nơi gọi token endpoint và ranh giới giữ thông tin xác thực mới là yếu tố quyết định.

## 4. Refresh token grant: loại client vẫn có ý nghĩa

Refresh token được dùng để yêu cầu token mới theo phiên và chính sách đã cấp. Đây không phải cơ hội để đổi một public client thành confidential hoặc bỏ qua sự ràng buộc với client ban đầu.

### 4.1. Public client

Hình dạng yêu cầu có thể là:

```http
POST /realms/learning/protocol/openid-connect/token HTTP/1.1
Host: sso.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&client_id=learning-mobile&refresh_token=<refresh-token>
```

Yêu cầu không có một shared secret được nhúng trong mọi bản cài. Refresh token vẫn là dữ liệu nhạy cảm và phải được bảo vệ phù hợp với môi trường thiết bị.

### 4.2. Confidential client

Với phương thức `client_secret_basic` đã được cấu hình:

```http
POST /realms/learning/protocol/openid-connect/token HTTP/1.1
Host: sso.example.com
Authorization: Basic <encoded-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=<refresh-token>
```

Nếu client dùng phương thức khác, thực hiện đúng phương thức đó. Không sao chép secret vào body hoặc URL tùy ý để thử cho đến khi hết lỗi.

### 4.3. Không dùng lại PKCE như một mật khẩu refresh

Trong luồng PKCE thông thường, verifier phục vụ bước đổi authorization code. Nó không trở thành một secret dài hạn cần đính vào mọi lần refresh.

Refresh token có những kiểm soát riêng như ràng buộc client, phiên, thời hạn và chính sách rotation/reuse nếu được cấu hình. Khi phát refresh token mới, client phải cập nhật và phối hợp các yêu cầu đồng thời theo thư viện/chính sách thực tế.

### 4.4. Thu hồi và offline access là vấn đề riêng

Public hay confidential không tự quyết định có được offline access hay không. Khả năng đó cần được cấp và cấu hình rõ, cùng quản trị phiên ngoại tuyến.

Thay client secret cũng không tự viết lại access token đã phát. Hành vi với refresh token sau rotation cần được kiểm thử theo luồng và phiên bản, không suy đoán từ việc API vẫn chấp nhận token cũ.

## 5. Client credentials: danh tính máy cần xác thực client

### 5.1. Không có lần đăng nhập người dùng

Một worker đồng bộ dữ liệu xin token bằng danh tính của chính dịch vụ. Keycloak sử dụng cấu hình client/service account và quyền tương ứng.

```text
catalog-sync → token endpoint → access token cho course-api
```

Không có người dùng nhập mật khẩu hoặc chấp thuận trong giao dịch này. Token máy không chứng minh một học viên hoặc quản trị viên cụ thể vừa phê duyệt hành động.

### 5.2. Cấu hình tham khảo

```text
Client authentication: bật
Service account/client credentials: bật
Standard flow: tắt nếu chỉ dùng danh tính máy
Các luồng không cần thiết: tắt
Role service account: tối thiểu cho nhiệm vụ
Role scope mapping và audience: đúng API đích
```

Với `client_secret_basic`:

```http
POST /realms/learning/protocol/openid-connect/token HTTP/1.1
Host: sso.example.com
Authorization: Basic <encoded-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials
```

Base64 trong Basic không phải mã hóa bí mật; kết nối phải được bảo vệ theo kiến trúc, thường bằng HTTPS ở điểm truy cập phù hợp.

### 5.3. Không tạo public client rồi phát secret chung cho mọi thiết bị

Nếu một ứng dụng được phân phối công khai dùng cùng secret để xin token máy, giá trị có thể bị trích xuất. Một người giữ secret có thể thử sử dụng quyền của client trong phạm vi được cấp.

Nếu thiết bị cần danh tính riêng, cần thiết kế cấp phát, bảo vệ và thu hồi credential theo thiết bị hoặc một kiến trúc phù hợp khác. Đặt cùng secret vào mọi bản cài không tạo ra danh tính thiết bị có thể tin cậy.

### 5.4. Xác thực được không đồng nghĩa có quyền

Service account cần role phù hợp và token phải được giới hạn đúng scope/audience. Không cấp quyền quản trị realm chỉ để một tác vụ nghiệp vụ gọi API được.

## 6. Device Authorization Flow: tách thiết bị khỏi nơi nhập thông tin

Device flow phù hợp trong những tình huống như thiết bị có bàn phím hạn chế. Thiết bị lấy mã, người dùng mở trang xác minh trên một thiết bị khác và hoàn tất tương tác.

```mermaid
sequenceDiagram
    participant D as Thiết bị/client
    participant K as Keycloak
    participant U as Người dùng trên trình duyệt khác
    D->>K: Yêu cầu device authorization
    K-->>D: Device code, user code và thông tin xác minh
    D-->>U: Hiển thị địa chỉ và mã người dùng
    U->>K: Mở trang xác minh và đăng nhập/chấp thuận
    D->>K: Poll token endpoint theo interval
    K-->>D: Trạng thái chờ hoặc kết quả cấp token
```

### 6.1. Public hay confidential phụ thuộc khả năng thiết bị

Một ứng dụng TV phân phối rộng thường không giữ được shared secret chung. Một thiết bị được cấp phát và bảo vệ credential riêng có thể thuộc mô hình khác nếu triển khai hỗ trợ.

Cần xác thực client ở những bước mà giao thức, loại client và Keycloak yêu cầu. Không mặc định device flow luôn bỏ qua client authentication, cũng không mặc định mọi thiết bị đều phải dùng secret chung.

### 6.2. Các mã có trách nhiệm khác nhau

- `user_code` dùng trong trải nghiệm người dùng xác minh giao dịch.
- `device_code` được client dùng trong quá trình chờ và xin token; cần bảo vệ.
- Thời hạn và `interval` điều khiển vòng đời, nhịp polling theo phản hồi.

Không dùng lại cơ chế code verifier của Authorization Code như thể nó là tham số bắt buộc tiêu chuẩn của mọi device flow. Mỗi luồng có bộ tham số và ràng buộc riêng.

### 6.3. Cấu hình và kiểm thử

Bật khả năng device authorization khi phiên bản và chính sách cho phép. Kiểm tra xác thực client, trạng thái chờ, hết hạn, từ chối và xử lý yêu cầu giảm nhịp polling.

Người dùng cần hiểu đang cấp phép cho thiết bị/client nào. Có mã đúng không phải lý do bỏ qua kiểm tra tên bên nhận hoặc hướng dẫn an toàn của sản phẩm.

## 7. Direct Access Grants/password grant: nhận diện để chuyển đổi

Trong mô hình này, client trực tiếp nhận thông tin đăng nhập người dùng và gửi tới token endpoint theo luồng được cấu hình. Keycloak có thể cung cấp khả năng Direct Access Grants cho các nhu cầu tương thích.

### 7.1. Loại client không sửa được giới hạn của luồng

Một confidential client có thể xác thực bằng credential của nó và đồng thời gửi thông tin đăng nhập người dùng. Hai danh tính vẫn khác nhau.

Một public client được bật luồng tương ứng không tự trở thành đáng tin chỉ vì biết Client ID. Nhúng client secret vào ứng dụng cũng không giải quyết việc client đang tiếp xúc trực tiếp với mật khẩu người dùng.

### 7.2. Vì sao không chọn làm mặc định cho ứng dụng mới?

Việc ứng dụng tự thu thập mật khẩu làm tăng phạm vi xử lý credential và khó đáp ứng các trải nghiệm xác thực qua trình duyệt như broker login, passkey, consent hoặc các bước tương tác khác. Luồng direct grant không thể được coi là thay thế tổng quát cho browser flow.

Không tắt MFA hoặc required action chỉ để một request password grant hoạt động. Với web, SPA và mobile mới, nên thiết kế code flow với PKCE hoặc luồng phù hợp thay vì đưa mật khẩu qua ứng dụng.

Nếu hệ thống cũ đang dùng, cần kiểm kê consumer và chuyển đổi theo kế hoạch, sau đó tắt khả năng không còn được sử dụng.

## 8. Implicit và hybrid: secret không bảo vệ mọi đường đi

Luồng implicit cũ phát kết quả token qua front channel theo kiểu response đã chọn. Một confidential client có secret vẫn không tự bảo vệ được mọi thông tin đi qua trình duyệt nếu giao thức không dùng secret tại bước đó.

Hybrid có thể kết hợp code và token theo response type. Cần hiểu chính xác phần nào đi qua trình duyệt và phần nào được đổi ở back channel; không kết luận chỉ cần đặt client thành confidential là toàn bộ luồng an toàn hơn.

Đối với các ứng dụng được thiết kế mới trong phạm vi bài học, ưu tiên Authorization Code với PKCE và callback được kiểm soát. Không bật implicit chỉ vì SPA không có secret: code flow với PKCE đã giải quyết mô hình public client theo cách phù hợp hơn.

## 9. Các luồng nâng cao cần kiểm tra hỗ trợ riêng

### 9.1. CIBA

CIBA tách quá trình khởi tạo xác thực khỏi thiết bị người dùng dùng để xác nhận. Mô hình này có yêu cầu xác thực client và ràng buộc giao dịch riêng, không phải một public client tự gửi vài tham số rồi có cùng mức tin cậy.

Chỉ triển khai khi phiên bản, tính năng, chính sách và phía client hỗ trợ. Không sao chép cấu hình code flow rồi coi như đã có CIBA.

### 9.2. Token exchange

Token exchange liên quan việc yêu cầu một token khác từ bằng chứng/token đầu vào theo chính sách. Trong Keycloak, các loại exchange và mức hỗ trợ có thể khác theo phiên bản và tính năng.

Cần xác định rõ:

- Client nào được phép yêu cầu exchange.
- Client phải xác thực bằng cách nào.
- Token đầu vào và đầu ra đại diện cho ai.
- Audience, scope và quyền có được giới hạn đúng không.

Có một subject token không tự tạo quyền đổi thành token cho mọi audience. Cũng không suy ra mọi public client đều được phép exchange chỉ vì nó từng nhận access token hợp lệ.

## 10. Ma trận cấu hình theo kiến trúc

| Kiến trúc | Client authentication | Khả năng cần bật | Những điểm phải bảo vệ |
|---|---|---|---|
| Backend web | Bật | Standard flow và PKCE theo thiết kế | Secret/key, giao dịch callback, phiên ứng dụng |
| BFF | Bật | Standard flow và PKCE | Token ở backend, cookie, CSRF và giới hạn proxy |
| SPA trực tiếp OIDC | Tắt theo mô hình public | Standard flow, PKCE S256 | State/nonce, redirect, XSS, vòng đời token |
| Mobile trực tiếp OIDC | Tắt theo mô hình public | Standard flow, PKCE S256 | Callback native, verifier và lưu token |
| Worker đồng bộ | Bật | Service account/client credentials | Quyền tối thiểu, audience, cấp phát và rotation credential |
| Thiết bị nhập liệu hạn chế | Theo khả năng thực tế | Device flow nếu hỗ trợ | Device code, polling, ngữ cảnh người dùng xác nhận |

Các lựa chọn không loại bỏ kiểm tra tại API. API vẫn phải xác minh token, audience, quyền và tài nguyên.

Không bật service account cho một client tương tác chỉ để phòng khi cần. Nếu cùng ứng dụng cần tác vụ máy riêng, một client khác có thể tạo ranh giới vận hành rõ hơn.

## 11. Điều thay đổi và điều không thay đổi khi đổi loại client

### 11.1. Từ public sang confidential

Bật client authentication khiến client cần phương thức xác thực phù hợp ở các endpoint tương ứng. Nếu mã frontend vẫn trực tiếp đổi code, ứng dụng có thể lỗi hoặc dẫn tới việc người phát triển nhúng secret vào frontend.

Chỉ chuyển khi kiến trúc đã có thành phần giữ credential và thực hiện giao thức đúng ranh giới, chẳng hạn backend/BFF.

### 11.2. Từ confidential sang public

Tắt client authentication không phải giải pháp chung cho lỗi `invalid_client`. Trước hết kiểm tra phương thức, secret/key, realm và Client ID.

Nếu thực sự chuyển kiến trúc sang public client, phải rà lại luồng được bật, PKCE, callback và các khả năng dành cho danh tính máy. Không để cùng cấu hình service account hoặc quyền rộng tồn tại ngoài nhu cầu mới.

### 11.3. Quyền không tự được thiết kế lại

Đổi loại client không tự sửa role, client scope, mapper hoặc audience. Cũng không tự làm token đã phát mất hiệu lực ở mọi API.

Mọi chuyển đổi cần kiểm tra cả token mới và trạng thái truy cập đang tồn tại theo yêu cầu hệ thống.

## 12. Chọn phương thức xác thực cho confidential client

Confidential không đồng nghĩa bắt buộc một shared secret duy nhất. Có thể dùng phương thức dựa trên secret hoặc chữ ký theo khả năng hỗ trợ và thiết kế vận hành.

Cần xác định:

- Credential được cấp cho workload nào.
- Nơi lưu và quyền đọc.
- Cách tải lại khi thay thế.
- Cách phát hiện consumer chưa cập nhật.
- Cách xử lý khi credential bị lộ.

Không đưa management token hoặc quyền quản trị realm vào client nghiệp vụ để thay một cơ chế xác thực đang lỗi. Admin API và token endpoint phục vụ các trách nhiệm khác nhau.

Public client vẫn có thể có dữ liệu nhạy cảm như refresh token hoặc khóa theo từng bản cài trong một thiết kế nâng cao. Từ public không có nghĩa không cần bảo vệ dữ liệu; nó nói rằng không được dựa vào một shared secret được nhúng trong bản phân phối như bằng chứng danh tính bí mật của client.

## 13. Kiểm tra hành vi từng luồng

Không chỉ kiểm tra một lần đăng nhập thành công. Cần xác nhận cấu hình từ chối các tổ hợp không được phép.

| Kiểm thử | Kết quả cần xác nhận |
|---|---|
| Public code flow có S256 và verifier đúng | Thành công theo cấu hình |
| Public code flow thiếu verifier khi bắt buộc | Bị từ chối |
| Confidential code flow thiếu/sai xác thực client | Không được cấp token chỉ vì có Client ID |
| Confidential code flow có PKCE nhưng sai client credential | PKCE không thay thế xác thực client |
| Refresh token dùng với client không phù hợp | Không được chấp nhận ngoài ràng buộc thiết kế |
| Public client yêu cầu client credentials | Không được dùng như danh tính máy đã xác thực |
| Service account thiếu role | Không tự nhận quyền nghiệp vụ |
| Device flow chưa hoàn tất xác nhận | Không coi trạng thái chờ là thành công |
| Device code hết hạn hoặc bị từ chối | Client dừng/xử lý theo luồng, không polling vô hạn |
| Direct grant/implicit đã tắt | Không hoạt động ngoài khả năng được cho phép |
| Access token có role nhưng sai audience | API từ chối |
| Đổi secret khi token cũ còn hạn | Hành vi truy cập khớp chính sách, không suy ra mọi JWT đã bị thu hồi |

Thực hiện các thử nghiệm lỗi trong realm/client kiểm thử. Giữ token, code, verifier, password và secret khỏi log không cần thiết.

## 14. Chẩn đoán nhầm lẫn phổ biến

**SPA báo thiếu secret.** Kiểm tra xem client đang cấu hình confidential trong khi trình duyệt trực tiếp đổi code hay không. Sửa kiến trúc hoặc loại client; không cung cấp secret qua JavaScript.

**Worker xác thực được nhưng API trả 403.** Kiểm tra role của service account, role scope mapping, mapper, audience và điều kiện tài nguyên. Xác thực client thành công chưa phải là đủ quyền.

**Refresh thất bại sau rotation.** Kiểm tra consumer đã nạp credential mới, phương thức xác thực và trạng thái refresh token/phiên. Việc một access token cũ vẫn gọi API được không chứng minh refresh đang hoạt động.

**Device flow bị lỗi liên tục.** Kiểm tra khả năng đã bật, loại client, yêu cầu xác thực, nhịp polling, thời hạn và trạng thái người dùng xác nhận.

**Tắt client authentication thì hết lỗi.** Điều này có thể chỉ bỏ đi một ràng buộc đang cấu hình sai. Phải xác nhận public thực sự là mô hình phù hợp, không coi việc hết lỗi là bằng chứng thiết kế đúng.

**Bật mọi luồng để tăng tương thích.** Mỗi luồng tạo thêm cách sử dụng danh tính. Chỉ bật khả năng có consumer và mục đích được xác định.

## 15. Bài thực hành

Trong realm thử nghiệm, tạo các client riêng:

```text
learning-spa: public, code flow với PKCE
learning-web: confidential, code flow với PKCE
catalog-sync: confidential, client credentials
```

Thực hiện:

1. Đăng nhập bằng hai client tương tác và quan sát sự khác nhau ở token request.
2. Xác nhận public client không nhận một secret để đặt vào frontend.
3. Xin token máy bằng catalog-sync và so sánh ngữ cảnh chủ thể với token người dùng.
4. Thử refresh theo đúng loại client khi luồng có cấp refresh token.
5. Kiểm tra một tổ hợp bị cấm, chẳng hạn public client xin token bằng client credentials.
6. Kiểm tra API với role đúng, role thiếu và audience sai.
7. Nếu môi trường hỗ trợ device flow, thêm client riêng và quan sát xác thực/polling theo cấu hình.

Kết quả cần đạt là xác định được mỗi luồng đang xác thực người dùng hay client, credential nào được yêu cầu và thành phần nào có thể bảo vệ credential đó. Public/confidential là một ranh giới tin cậy; lựa chọn luồng, scope và kiểm tra tại API hoàn thiện cách ranh giới ấy được sử dụng.