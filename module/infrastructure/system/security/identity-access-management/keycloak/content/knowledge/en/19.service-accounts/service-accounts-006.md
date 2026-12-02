# Xác thực client bằng secret hoặc khóa theo cấu hình

Một service account chỉ nên được dùng bởi workload đã được cho phép. Trước khi cấp access token, Keycloak cần xác định client đang gọi và kiểm tra bằng chứng mà client trình ra. Bằng chứng đó có thể là shared secret, một JWT được ký bằng private key hoặc một cơ chế khác được cấu hình và hỗ trợ.

Việc chọn phương thức không chỉ là thay một trường trong HTTP request. Keycloak, thư viện OAuth của workload, nơi giữ bí mật và quy trình luân chuyển phải cùng hiểu một hợp đồng xác thực.

Bài học giải thích các lựa chọn dùng secret hoặc khóa, cách đọc request tại token endpoint và những kiểm tra cần có khi vận hành service account. Nội dung áp dụng cho dịch vụ và tác vụ tự động nói chung, không phụ thuộc ngôn ngữ hay framework.

## 1. Tách xác thực client khỏi cấp quyền và cấp token

Trong một request client credentials, có ba câu hỏi khác nhau:

1. **Client là ai?** Được nhận diện bằng client ID và cấu hình đăng ký.
2. **Client chứng minh danh tính như thế nào?** Bằng secret, chữ ký, chứng chỉ hoặc phương thức đã được cấu hình.
3. **Client được làm gì?** Phụ thuộc grant được phép, service account, role, scope, audience và chính sách liên quan.

Có thể mô tả luồng như sau:

```mermaid
sequenceDiagram
    participant W as Workload
    participant K as Keycloak token endpoint
    participant A as API đích
    W->>K: client_credentials và bằng chứng xác thực client
    K->>K: Kiểm tra danh tính, phương thức và credential
    K->>K: Kiểm tra grant và quyền service account
    K-->>W: Access token nếu hợp lệ
    W->>A: Access token
    A->>A: Xác minh token và thực thi quyền
```

Secret đúng không tự cấp role quản trị. Chữ ký client assertion đúng cũng không làm một grant đang bị cấm trở thành hợp lệ.

Ngược lại, gán role cho service account không thay thế việc xác thực client ở token endpoint. Cần cấu hình cả danh tính workload lẫn quyền của nó.

## 2. Những phương thức cần phân biệt

| Phương thức | Bằng chứng phía client | Dữ liệu Keycloak cần để xác minh | Đặc điểm chính |
|---|---|---|---|
| `client_secret_basic` | Client ID và secret trong HTTP Basic | Shared secret của client | Phổ biến, cần bảo vệ cùng một bí mật ở hai phía |
| `client_secret_post` | Client ID và secret trong form body | Shared secret của client | Cần sản phẩm cho phép; body vẫn có thể bị log |
| `private_key_jwt` | JWT ký bằng private key của client | Public key hoặc JWKS tin cậy của client | Private key không được gửi trong request |
| `client_secret_jwt` | JWT ký bằng shared secret | Shared secret và chính sách thuật toán | Vẫn là mô hình đối xứng, khác private key JWT |
| Xác thực bằng chứng chỉ client khi được hỗ trợ | Bằng chứng sở hữu khóa trong kết nối hoặc cơ chế được cấu hình | Trust và quy tắc nhận diện chứng chỉ | Phụ thuộc thiết kế TLS, proxy và hỗ trợ thực tế |

Bảng mô tả các mô hình cần nhận biết, không thay thế danh sách khả năng của một phiên bản Keycloak cụ thể. Tên hiển thị authenticator trong giao diện có thể khác tên phương thức OAuth.

Trước khi triển khai, cần đối chiếu:

- Phương thức được Keycloak và chính sách client cho phép.
- Thuật toán được hỗ trợ và chấp nhận.
- Khả năng của thư viện hoặc sản phẩm gọi token endpoint.
- Cách client được đăng ký và cách Keycloak lấy khóa xác minh.

Thông tin discovery của máy chủ có thể giúp xác định khả năng chung, nhưng không chứng minh mọi client riêng lẻ được phép dùng mọi phương thức được công bố.

## 3. Dùng secret với HTTP Basic

Một request khái niệm:

```http
POST /realms/workforce/protocol/openid-connect/token HTTP/1.1
Host: sso.example.org
Authorization: Basic <encoded-client-id-and-secret>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials
```

Client ID nhận diện đăng ký client. Secret là bí mật của client đó, không phải mật khẩu của một quản trị viên hoặc người dùng cuối.

### 3.1. Base64 không phải mã hóa bảo mật

HTTP Basic dùng biểu diễn Base64 cho dữ liệu credential. Người quan sát được header có thể khôi phục nội dung; không có tính bí mật mật mã chỉ vì chuỗi trông khó đọc.

Do đó:

- Dùng HTTPS và xác minh máy chủ.
- Không ghi Authorization header vào log.
- Không đưa credential vào URL.
- Không dán header thật vào ticket hoặc ví dụ chia sẻ.

### 3.2. Không tự ghép credential khi có ký tự đặc biệt

OAuth quy định cách biểu diễn client ID và secret cho phương thức này, bao gồm xử lý form encoding phù hợp trước khi tạo giá trị Basic. Những ký tự đặc biệt có thể khiến cách ghép thủ công không tương thích.

Nên dùng thư viện OAuth hoặc HTTP client có hỗ trợ phương thức cần dùng và kiểm thử với secret thực sự được nền tảng cấp. Không tự bỏ ký tự hoặc thay secret bằng một giá trị yếu hơn chỉ để tránh lỗi encoding.

### 3.3. Giới hạn của shared secret

Keycloak cần có thông tin cần thiết để kiểm tra cùng bí mật mà workload sử dụng. Nếu secret bị lộ, bên có nó có thể giả danh client trong phạm vi phương thức và chính sách đang cho phép.

Secret riêng cho từng workload và môi trường giúp thu hồi độc lập. Dùng chung một secret cho nhiều tác vụ khiến khó biết ai đã gọi và buộc nhiều thành phần đổi cùng lúc khi có sự cố.

## 4. Dùng secret trong form body

Khi cấu hình và chính sách cho phép `client_secret_post`, request có dạng khái niệm:

```http
POST /realms/workforce/protocol/openid-connect/token HTTP/1.1
Host: sso.example.org
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&client_id=stock-report-job-prod&client_secret=<form-encoded-secret>
```

Secret vẫn phải được bảo vệ bằng HTTPS và được form encode đúng cách. Đặt trong body không làm credential biến mất khỏi công cụ tracing, reverse proxy hoặc log ứng dụng nếu những thành phần đó ghi body.

Không đổi từ Basic sang POST chỉ vì một sản phẩm không chấp nhận request hiện tại mà chưa xác định phương thức đã đăng ký. Cần sửa đúng hợp đồng hai phía.

Một request cũng không nên đồng thời trình nhiều phương thức xác thực client, chẳng hạn vừa Authorization Basic vừa client assertion, để hy vọng máy chủ tự chọn cách phù hợp. Dùng một phương thức đã được thống nhất cho request đó.

## 5. private_key_jwt: chứng minh sở hữu private key

Với `private_key_jwt`, client tạo một JWT ngắn hạn và ký bằng private key. Keycloak xác minh chữ ký bằng public key đã được tin cho client.

```text
Workload giữ private key
       │
       ├── ký client assertion
       │
       ▼
Keycloak giữ hoặc lấy public key tin cậy
       │
       └── xác minh client assertion trước khi cấp token
```

Private key không được gửi đến token endpoint. Bên quản trị thường cấu hình public key, chứng chỉ công khai hoặc một JWKS URL tin cậy theo khả năng của phiên bản và authenticator.

Điều này giúp tách khóa dùng để ký khỏi dữ liệu xác minh được chia sẻ. Tuy nhiên, bảo mật vẫn phụ thuộc việc private key không bị sao chép hoặc dùng trái phép.

### 5.1. Client assertion không phải access token

Client assertion là bằng chứng mà workload gửi **cho Keycloak** để xác thực chính client.

Access token là kết quả **Keycloak cấp** để workload gọi API.

Hai JWT có thể trông giống nhau về hình thức nhưng khác issuer, audience, khóa ký và mục đích. Không gửi client assertion đến API thay access token, cũng không lấy access token cũ làm bằng chứng private key JWT cho token endpoint.

### 5.2. Những claim quan trọng

Ví dụ header và payload đã được thay dữ liệu:

```json
{
  "alg": "RS256",
  "kid": "report-job-key-2026-11",
  "typ": "JWT"
}
```

```json
{
  "iss": "stock-report-job-prod",
  "sub": "stock-report-job-prod",
  "aud": "https://sso.example.org/realms/workforce/protocol/openid-connect/token",
  "iat": 1796011200,
  "exp": 1796011260,
  "jti": "unique-random-assertion-reference"
}
```

Ví dụ minh họa một assertion có khoảng thời gian ngắn; không phải JWT có thể dùng vì chưa có chữ ký và các giá trị không gắn với một lần gọi thật.

| Claim hoặc header | Điều cần xác nhận |
|---|---|
| `iss` | Nhận diện client phát hành assertion theo quy tắc phương thức |
| `sub` | Nhận diện client đang được xác thực |
| `aud` | Nhận diện authorization server hoặc token endpoint theo giá trị Keycloak yêu cầu |
| `exp` | Giới hạn thời gian assertion có thể được dùng |
| `iat`, nếu dùng hoặc được yêu cầu | Thời điểm tạo để kiểm tra độ mới theo chính sách |
| `jti` | Mã duy nhất phục vụ chống phát lại theo cơ chế máy chủ |
| `alg` | Thuật toán được cấu hình và cho phép |
| `kid` | Gợi ý chọn đúng khóa trong tập khóa đã tin cậy |

Không lấy audience của API đích làm audience cho client assertion chỉ vì access token sau đó sẽ được dùng ở API đó. Phải sử dụng giá trị mà token endpoint thực tế yêu cầu, bao gồm hostname và đường dẫn công khai phù hợp.

### 5.3. Request sử dụng assertion

```http
POST /realms/workforce/protocol/openid-connect/token HTTP/1.1
Host: sso.example.org
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&client_id=stock-report-job-prod&client_assertion_type=urn%3Aietf%3Aparams%3Aoauth%3Aclient-assertion-type%3Ajwt-bearer&client_assertion=<form-encoded-signed-jwt>
```

Giá trị `client_assertion_type` xác định loại bằng chứng. Client assertion phải được ký và form encode bằng thư viện phù hợp.

Không gửi private key, mật khẩu mở khóa private key hoặc nội dung secret store vào body. Keycloak chỉ cần bằng chứng và public key xác minh theo cấu hình.

## 6. Kiểm soát khóa và thuật toán của private_key_jwt

### 6.1. Public key phải thuộc đúng client

Một chữ ký hợp lệ bằng một khóa bất kỳ không đủ để xác thực `stock-report-job-prod`. Khóa đó phải được cấu hình tin cho client đang gọi.

`kid` chỉ giúp chọn khóa trong tập khóa được tin, không tự tạo nền tảng tin cậy. Tương tự, không cho phép JWT tùy ý chỉ ra một `jku` hoặc nguồn khóa ngoài rồi để máy chủ tự tin nguồn đó.

Nếu dùng JWKS URL:

- URL phải được quản trị và xác thực theo chính sách.
- Dùng HTTPS và xác minh máy chủ.
- Kiểm soát quyền thay cấu hình URL.
- Hiểu cache, refresh, timeout và hành vi khi không tải được khóa.
- Không để lỗi tải khóa dẫn đến bỏ kiểm tra chữ ký.

### 6.2. Thuật toán phải được chốt hai phía

Phương thức bất đối xứng cần dùng thuật toán phù hợp loại khóa và chính sách của Keycloak. Không tự thay `alg` hoặc chấp nhận `none` để vượt qua lỗi tương thích.

Cũng không diễn giải một JWT dùng shared secret như private key JWT chỉ vì nó có trường `alg`. Phương thức và loại khóa phải khớp cấu hình authenticator.

### 6.3. Chống replay cần được thực thi

Client nên tạo assertion mới với `jti` duy nhất và thời hạn ngắn cho các lần gọi theo thiết kế. Nhưng `jti` có mặt không tự chống phát lại nếu bên nhận không kiểm tra nó.

Cần xác nhận chính sách thời gian, clock skew và chống replay của phiên bản thực tế, kể cả hành vi trong cụm. Retry một request bằng assertion cũ có thể bị từ chối nếu assertion đã được tiêu thụ; thư viện phải xử lý theo hợp đồng đã thống nhất.

Không tạo một client assertion dùng hàng giờ hoặc dùng chung cho mọi instance chỉ để giảm thao tác ký. Khóa được giữ an toàn và assertion ngắn hạn giải quyết những phần khác nhau của rủi ro.

## 7. client_secret_jwt vẫn là xác thực bằng bí mật chung

Một số triển khai hỗ trợ JWT được ký bằng shared secret, thường được gọi là `client_secret_jwt`.

Phương thức này khác gửi secret trực tiếp trong form, nhưng hai bên vẫn dựa vào cùng một bí mật đối xứng. Nó không có đặc tính phân tách private key và public key của `private_key_jwt`.

Khi sử dụng, cần kiểm tra:

- Secret đủ mạnh cho thuật toán và được tạo theo cơ chế phù hợp.
- Thuật toán HMAC được hai phía cho phép.
- Claim, audience và thời hạn đúng quy tắc phương thức.
- Chống replay và luân chuyển được hỗ trợ.
- Không dùng nhầm public key hoặc chứng chỉ làm HMAC secret.

Không chọn phương thức chỉ vì tên có chữ “JWT” và suy ra nó mặc nhiên an toàn hơn mọi lựa chọn khác. Cần đánh giá mô hình giữ bí mật và khả năng vận hành.

## 8. Chứng chỉ client và mTLS: một lựa chọn cần phân biệt

Khi phiên bản, hạ tầng và chính sách hỗ trợ, client có thể được xác thực bằng chứng chỉ theo cơ chế tương ứng. Thiết kế cần chỉ rõ nơi kết thúc TLS và cách Keycloak nhận diện client từ chứng chỉ.

Nếu TLS kết thúc tại proxy, không được tin một header chứng chỉ do mọi request bên ngoài tự gửi. Cần có chuỗi tin cậy và cơ chế truyền thông tin chỉ từ proxy được phép theo hướng dẫn nền tảng.

Cũng cần phân biệt:

- Dùng chứng chỉ để **xác thực client tại token endpoint**.
- Ràng buộc access token với chứng chỉ hoặc khóa để **API yêu cầu bằng chứng sở hữu khi sử dụng token**.

Hai khả năng không tự động giống nhau. Tương tự, dùng `private_key_jwt` không mặc nhiên làm access token trở thành token bị ràng buộc với private key đó. Nếu access token vẫn là bearer token, bên có token có thể sử dụng nó trong các giới hạn áp dụng.

## 9. Ba hướng tin cậy dùng các bộ khóa khác nhau

Một hệ thống thường có nhiều khóa cùng tồn tại:

| Hướng | Ai giữ khóa bí mật? | Ai dùng dữ liệu công khai để xác minh? |
|---|---|---|
| Workload xác thực bằng private_key_jwt | Workload | Keycloak |
| Keycloak ký access token | Keycloak | API hoặc bên nhận token |
| Kết nối HTTPS đến Keycloak | Máy chủ hoặc điểm kết thúc TLS phù hợp | Client HTTP theo cấu hình trust TLS |

Không lấy JWKS của realm dùng xác minh access token rồi xem đó là tập public key của mọi client workload. Không đưa private key ký token của Keycloak cho workload để nó “tự ký request”.

Một khóa có thể được hệ thống cho phép dùng nhiều mục đích, nhưng dùng khóa riêng theo vai trò thường giúp giảm phạm vi ảnh hưởng và làm luân chuyển rõ ràng hơn.

## 10. Quy trình cấu hình trong Keycloak

### Bước 1: Chọn danh tính và môi trường

Tạo hoặc chọn client riêng cho workload và môi trường phù hợp. Ghi rõ chủ sở hữu, mục đích, API đích và yêu cầu quyền.

Không dùng credential production cho máy phát triển hoặc tác vụ thử.

### Bước 2: Bật khả năng cần thiết

Xác nhận client được cấu hình xác thực và được phép dùng service account cùng grant dự kiến. Tên và vị trí tùy chọn có thể khác theo phiên bản.

Client authentication bật không tự chứng minh client credentials và quyền service account đã được thiết lập đúng.

### Bước 3: Chọn authenticator và dữ liệu xác minh

Với secret, dùng credential do quy trình được hỗ trợ tạo và lưu an toàn.

Với private key JWT, đăng ký public key hoặc nguồn JWKS theo khả năng hỗ trợ, chốt thuật toán và kiểm tra nguồn khóa. Private key ở phía workload hoặc dịch vụ ký được phép, không được nhập nhầm vào trường public key.

### Bước 4: Cấu hình thư viện bên gọi

Chọn đúng phương thức xác thực token endpoint. Kiểm tra URL công khai, client ID, encoding và các claim cần thiết.

Không cấu hình fallback âm thầm từ phương thức khóa sang secret ngoài chủ đích. Lỗi của một phương thức cần được quan sát và xử lý, không được che bằng credential khác không được quản trị rõ.

### Bước 5: Gán quyền tối thiểu

Xác thực thành công chỉ mở đường đến bước cấp quyền. Kiểm tra role của service account, role scope, mapper và audience để token không rộng hơn nhiệm vụ.

### Bước 6: Thử thành công và thất bại

Cấp token mới, gọi API đích và kiểm tra request thiếu hoặc sai bằng chứng bị từ chối. Không dừng ở việc HTTP token endpoint trả thành công.

## 11. Luân chuyển secret và khóa

### 11.1. Với shared secret

Lập danh sách mọi nơi đang dùng credential trước khi thay. Secret dùng chung hoặc được sao chép thủ công thường làm sót một instance.

Quy trình gồm:

1. Chuẩn bị cách phân phối secret mới qua hệ thống quản lý bí mật.
2. Xác định Keycloak có hỗ trợ giai đoạn chồng lấn theo phiên bản và chính sách đang dùng hay không.
3. Nếu không có chồng lấn, lên kế hoạch cửa sổ chuyển đổi và khả năng gián đoạn.
4. Cập nhật workload, buộc một lần lấy token mới và quan sát mọi instance.
5. Thu hồi khả năng dùng secret cũ và kiểm tra nó bị từ chối.
6. Dọn bản sao cũ theo chính sách dữ liệu và ghi nhận mà không lưu giá trị secret.

Không mặc định một client luôn có thể chấp nhận đồng thời hai secret. Hành vi luân chuyển phụ thuộc tính năng và cấu hình thực tế.

### 11.2. Với private_key_jwt

Một kế hoạch rollover thường cần:

- Tạo key pair mới trong nơi giữ khóa được phép.
- Công bố public key mới trước khi workload bắt đầu ký bằng nó nếu cơ chế hỗ trợ.
- Dùng `kid` rõ ràng và không mơ hồ.
- Xác nhận Keycloak đã có khóa mới qua cấu hình hoặc cache JWKS thực tế.
- Chuyển workload sang khóa mới và thử một assertion mới.
- Giữ hoặc thu hồi khóa cũ theo cửa sổ được duyệt rồi xác nhận trạng thái cuối.

Thời gian chồng lấn cần xét assertion đang còn hiệu lực, clock skew và cơ chế cache. Không giữ public key cũ được tin vô hạn vì quên kết thúc rollover.

Nếu private key bị lộ, kế hoạch phải ưu tiên thu hồi khả năng giả danh và cập nhật trust. Không duy trì giai đoạn chồng lấn với khóa bị lộ chỉ vì đó là quy trình rollover thông thường.

### 11.3. Credential mới không sửa token đã cấp

Thay secret hoặc khóa xác thực client không tự thay chữ ký và nội dung những access token Keycloak đã cấp. Các API xác minh token cục bộ có thể tiếp tục chấp nhận token cũ đến khi hết hiệu lực theo chính sách.

Quy trình sự cố cần xét riêng việc ngăn cấp token mới và việc xử lý token, phiên hoặc cache đã tồn tại.

## 12. Chẩn đoán lỗi theo đúng lớp

| Biểu hiện | Hướng kiểm tra |
|---|---|
| `invalid_client` hoặc xác thực client thất bại | Đúng realm/client, phương thức, secret hoặc public key, trạng thái client |
| Credential đúng nhưng grant bị từ chối | Khả năng service account, grant được phép và chính sách client |
| private_key_jwt bị từ chối sau đổi khóa | `kid`, public key thực tế, JWKS cache và thuật toán |
| JWT signature đúng nhưng vẫn lỗi | `iss`, `sub`, `aud`, thời hạn, độ mới và chống replay |
| Lỗi chỉ trên một instance workload | Secret hoặc private key cũ, cấu hình chưa cập nhật, đồng hồ khác nhau |
| TLS thất bại | CA, hostname, chứng chỉ, proxy hoặc mTLS theo thiết kế |
| Lấy token được nhưng API trả lỗi | Audience, role, issuer, thời hạn hoặc chính sách tài nguyên |
| Lỗi sau retry cùng assertion | Assertion đã được dùng, hết hạn hoặc không đúng chính sách replay |

Mã lỗi cụ thể còn tùy phiên bản và chính sách phản hồi. Không dựa vào một chuỗi chung để khẳng định chắc chắn secret sai hoặc khóa sai.

Khi chẩn đoán JWT, giải mã payload chỉ giúp đọc dữ liệu. Cần xác minh chữ ký và chính sách bằng công cụ phù hợp trong môi trường được phép. Không tải assertion thật còn hiệu lực hoặc private key lên website kiểm tra công khai.

## 13. Bộ kiểm thử cần có

| Kiểm thử | Kết quả mong đợi |
|---|---|
| Đúng phương thức và credential | Được cấp token trong quyền cho phép |
| Secret sai hoặc khóa không tin cậy | Bị từ chối |
| Dùng phương thức chưa được phép cho client | Không tạo đường vòng xác thực |
| private_key_jwt có audience sai | Bị từ chối theo chính sách |
| Assertion hết hạn hoặc chưa hợp lệ ngoài dung sai | Bị từ chối |
| Assertion của client A trình như client B | Bị từ chối |
| Thuật toán không được phép | Bị từ chối |
| Dùng lại assertion theo kịch bản chống replay | Bị xử lý đúng chính sách đã xác nhận |
| Khóa hoặc secret mới sau rollover | Hoạt động trên mọi instance cần thiết |
| Credential cũ sau khi thu hồi | Không lấy được token mới |
| Token cấp được nhưng thiếu quyền ghi | API vẫn từ chối thao tác ghi |

Các kiểm thử sửa claim trong một JWT đã ký có thể chỉ làm chữ ký sai. Để kiểm tra audience hoặc thời gian độc lập, cần tạo assertion thử được ký đúng bằng khóa thử được phép và chỉ thay điều kiện đang kiểm tra.

Thực hiện trên môi trường và dữ liệu phù hợp; không dùng private key hoặc credential production trong bộ ví dụ chia sẻ.

## 14. Bài tập lựa chọn và vận hành

Một tác vụ báo cáo hiện dùng shared secret được sao chép vào ba máy chủ. Tổ chức muốn chuyển sang private_key_jwt. Một nhóm đề xuất dùng khóa ký access token của realm để ký client assertion và đặt `aud` bằng tên Warehouse API. Họ cũng cho rằng sau khi đổi khóa, mọi access token cũ sẽ tự mất hiệu lực.

Hãy đề xuất phương án với các nội dung:

1. Chỉ ra những nhầm lẫn về mục đích khóa, audience và vòng đời token.
2. Xác định ai giữ private key và ai tin public key của client.
3. Mô tả request client credentials dùng client assertion.
4. Chốt những claim, thuật toán và chính sách replay cần kiểm tra.
5. Lập kế hoạch chuyển đổi cho cả ba máy chủ, gồm JWKS hoặc cấu hình public key.
6. Nêu các kiểm thử trước khi thu hồi secret cũ.
7. Giải thích việc xác thực bằng khóa không thay thế gán role tối thiểu ở service account.

Một thiết kế đạt yêu cầu phải làm rõ danh tính, bằng chứng xác thực, nơi giữ bí mật và cơ chế thu hồi. Phương thức chỉ có giá trị khi được hai phía cấu hình nhất quán và vận hành được trong cả luồng bình thường lẫn tình huống đổi credential hoặc sự cố.