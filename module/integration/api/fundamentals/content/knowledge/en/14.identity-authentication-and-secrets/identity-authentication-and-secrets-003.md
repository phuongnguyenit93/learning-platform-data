# Phân biệt API key, mật khẩu, access token và chứng thư

## 1. Bốn loại thông tin, bốn vai trò khác nhau trong hợp đồng API

Một dịch vụ thương mại điện tử cần đồng bộ đơn hàng với đối tác vận chuyển. Đối tác hỏi: “Chúng tôi phải gửi **API key**, **mật khẩu**, **access token** hay **chứng thư số** khi gọi API?”. Câu trả lời không thể chỉ là “dùng cái nào bảo mật nhất”, bởi mỗi loại phục vụ một mục tiêu, có chủ thể được xác nhận, cách sử dụng và vòng đời khác nhau.

Ví dụ:

- **API key** thường là một chuỗi bí mật do nhà cung cấp cấp cho **ứng dụng hoặc tài khoản tích hợp** để nhận diện/xác thực phía gọi, áp dụng quota và chính sách truy cập.
- **Mật khẩu (password)** thường là bí mật mà **người dùng** biết để chứng minh quyền kiểm soát tài khoản ở bước đăng nhập; không nên biến nó thành thông tin mà mọi request tích hợp đều phải mang theo.
- **Access token** là credential dùng để truy cập tài nguyên, thường có **phạm vi quyền, đối tượng sử dụng và thời hạn**; nó có thể đại diện cho người dùng hoặc cho chính ứng dụng, tùy luồng cấp token.
- **Chứng thư số (certificate)** là dữ liệu công khai ràng buộc **khóa công khai với một danh tính/tên** theo một mô hình tin cậy; trong TLS, bên tham gia chứng minh mình sở hữu **khóa riêng** tương ứng. Chứng thư **không phải** chính khóa riêng và thường **không phải** một bearer secret.

Mục tiêu của chương **Danh tính, xác thực và thông tin bí mật** là hiểu khi nào mỗi cơ chế thích hợp, phần nào được bảo vệ, bên cung cấp API phải kiểm tra điều gì và điều gì vẫn chưa được bảo đảm. Đây là kiến thức nền để thiết kế API như **hợp đồng giao tiếp giữa các hệ thống**, đồng thời cân nhắc bảo mật, độ tin cậy, hiệu năng và khả năng thay đổi.

### 1.1. Đừng trộn bốn câu hỏi bảo mật

| Câu hỏi | Tên thường dùng | Ví dụ |
| --- | --- | --- |
| **Ai hoặc hệ thống nào đang gọi?** | Danh tính (*identity*) | Ứng dụng giao vận `carrier-app-17`, người dùng `USR-42` |
| **Bên gọi chứng minh danh tính bằng gì?** | Xác thực (*authentication*) | API key, đăng nhập bằng mật khẩu, chữ ký/khóa riêng trong mTLS |
| **Bên gọi được làm gì với tài nguyên nào?** | Phân quyền (*authorization*) | Chỉ đọc kiện do đối tác được phân công, không được hủy đơn khác |
| **Dữ liệu có được bảo vệ khi truyền không?** | Bảo mật kênh truyền (*transport security*) | TLS xác thực máy chủ và mã hóa lưu lượng HTTP trên chặng TLS |

Một credential hợp lệ **không tự cấp mọi quyền**. Một request có access token đúng chữ ký vẫn có thể bị từ chối vì token không dành cho API này, đã hết hạn, thiếu quyền hoặc truy cập tài nguyên của tenant khác. Một kết nối HTTPS đã xác minh chứng thư máy chủ cũng không chứng minh người gọi có quyền xem đơn hàng.

## 2. Bảng so sánh nhanh

| Tiêu chí | API key | Mật khẩu | Access token | Chứng thư X.509 và khóa riêng |
| --- | --- | --- | --- | --- |
| Chủ thể thường liên quan | Ứng dụng/đối tác/dự án tích hợp | Người dùng hoặc tài khoản đăng nhập | Người dùng và/hoặc client ứng dụng được cấp quyền | Máy chủ, client ứng dụng hoặc workload |
| Vật mang điển hình | Chuỗi khó đoán, do dịch vụ cấp | Bí mật do người dùng tạo/quản lý | Chuỗi token do hệ thống cấp quyền phát hành | Certificate mang khóa công khai; phía chứng minh giữ private key |
| Cách dùng phổ biến | Header riêng hoặc sơ đồ xác thực được công bố | Bước đăng nhập qua kênh bảo mật | `Authorization: Bearer ...` hoặc cơ chế token khác | TLS server authentication; mTLS client authentication |
| Có được gửi trong từng API request? | Có thể, theo hợp đồng | Thường **không nên** gửi lặp làm credential API nghiệp vụ | Thường có đối với API được bảo vệ bằng token | Certificate được trao đổi trong TLS handshake, không phải một JSON field thông thường |
| Hạn dùng | Tùy nhà cung cấp; có thể dài nếu không quản lý tốt | Đến khi đổi/thu hồi hoặc tài khoản bị khóa | Thường tương đối ngắn; tùy hệ thống cấp token | Theo hiệu lực certificate, cộng kiểm tra tin cậy/thu hồi theo chính sách |
| Phạm vi quyền | Có thể được gắn quyền, nhưng không mặc định | Xác thực tài khoản; quyền được đánh giá riêng | Thường có scope/audience hoặc quyền kèm theo | Xác thực peer; quyền API cần ánh xạ/kiểm tra riêng |
| Nguy cơ khi bị lộ | Người khác dùng key để gọi API | Chiếm tài khoản, dùng lại mật khẩu ở nơi khác | Bị sử dụng như bearer credential trong thời gian còn hiệu lực | Certificate công khai không phải bí mật; lộ **private key** mới là sự cố nghiêm trọng |
| Thu hồi/luân chuyển | Vô hiệu hóa key, thay key theo chính sách | Đặt lại mật khẩu, khóa phiên/đăng nhập | Hết hạn, thu hồi, đổi quyền, token rotation theo thiết kế | Cấp lại certificate/khóa, ngừng tin cậy khóa cũ, cơ chế thu hồi chứng thư |

**Không có thứ hạng “luôn tốt nhất” cho mọi trường hợp.** Một API key được giới hạn quyền và quản lý nghiêm có thể phù hợp với dịch vụ đơn giản; access token phù hợp khi cần cấp quyền theo thời hạn hoặc ủy quyền; mTLS hữu ích khi cần xác thực workload ở lớp kết nối. Một hệ thống có thể kết hợp nhiều cơ chế, nhưng phải xác định **mỗi cơ chế bảo vệ ranh giới nào**.

## 3. API key: nhận diện và kiểm soát ứng dụng tích hợp

### 3.1. API key thực chất là gì?

API key thường là giá trị do nhà cung cấp API sinh ra và gắn với một bản ghi đăng ký ứng dụng/đối tác. Giá trị này nên đủ khó đoán và được xử lý như một **secret** nếu ai sở hữu cũng có thể dùng nó để xác thực. Bên cung cấp có thể dùng key để:

- Nhận diện **ứng dụng gọi** và chủ sở hữu key.
- Áp dụng quota, rate limit và chính sách chặn/cho phép theo ứng dụng.
- Gắn quyền đọc/ghi hoặc phạm vi endpoint đã được cấp.
- Theo dõi việc sử dụng ở cấp consumer.

API key **không tự biểu thị danh tính người dùng đang thao tác**. Ví dụ hai nhân viên cùng sử dụng một ứng dụng quản lý đơn có thể gọi bằng cùng key của ứng dụng; từ key đó, phía nhận không tự biết nhân viên nào đang tạo yêu cầu. Nếu cần audit hoặc phân quyền theo người dùng, phải có cơ chế danh tính người dùng thích hợp.

### 3.2. Request minh họa dùng API key

```http
GET /v1/carriers/CAR-17/shipments HTTP/1.1
Host: logistics.example.test
Accept: application/json
X-API-Key: <api-key-cua-doi-tac>
```

`X-API-Key` là **tên header do API ví dụ quy định**, không phải header HTTP bắt buộc cho mọi API key. Có dịch vụ dùng `Authorization` với một authentication scheme riêng; client phải thực hiện đúng hợp đồng của nhà cung cấp.

Quy trình khái niệm:

```mermaid
sequenceDiagram
    participant A as Ứng dụng đối tác
    participant G as API Gateway
    participant S as Dịch vụ nghiệp vụ
    A->>G: GET /shipments + API key
    G->>G: Kiểm tra key, trạng thái và quota
    G->>S: Chuyển danh tính ứng dụng đã xác minh
    S->>S: Kiểm tra quyền trên từng shipment
    S-->>G: Danh sách được phép trả
    G-->>A: 200 + dữ liệu
```

Sơ đồ giả định gateway thực sự xác minh key và **truyền danh tính qua kênh được bảo vệ**. Không được để client bên ngoài tự gửi một header như `X-Verified-Client-Id` rồi tin đó là danh tính đã xác thực; gateway phải xóa/ghi đè những header nhạy cảm và backend chỉ tin những nguồn đã xác minh.

### 3.3. Giới hạn của API key

Một key có thể:

- Bị chia sẻ giữa nhiều worker, khiến không xác định được **ai** thực hiện một thao tác.
- Có tuổi thọ dài và khó thu hồi nếu nằm trong nhiều bản deploy.
- Bị lộ qua code, log, CI, ứng dụng mobile hoặc browser nếu lưu sai chỗ.
- Không có sẵn khái niệm **ủy quyền người dùng**, trừ khi hệ thống xây thêm một lớp quyền riêng.

Do đó, **không đặt API key bí mật của server trong JavaScript frontend, mobile app có thể trích xuất, URL, query string hoặc tài liệu công khai** rồi giả định nó sẽ được giữ kín. Với ứng dụng browser, cần thiết kế cơ chế xác thực người dùng và backend trung gian phù hợp, hoặc một cơ chế token được dành riêng cho client công khai.

API key không mặc nhiên kém an toàn hơn mọi token. Nếu được bảo vệ tốt, khóa riêng từng ứng dụng, quyền tối thiểu, hạn dùng, rotation và giám sát, nó có thể là lựa chọn thực tế. Vấn đề là **mức cam kết và vòng đời quản lý**, không phải chỉ tên gọi.

### 3.4. API key không phải lúc nào cũng là authentication đầy đủ

Một nhà cung cấp có thể dùng API key **chỉ để nhận diện project/quota**, rồi yêu cầu thêm access token hoặc chữ ký request để xác thực thực sự. Trong trường hợp khác, bản thân key là credential chính. Client không được đoán chỉ từ từ “key”; hợp đồng cần ghi **key được dùng để xác thực, định danh quota hay cả hai**.

## 4. Mật khẩu: chứng minh quyền kiểm soát tài khoản ở bước đăng nhập

### 4.1. Mật khẩu phục vụ việc gì?

Một mật khẩu thường là **bí mật dùng để đăng nhập** vào tài khoản. Người dùng cung cấp mật khẩu tại bước xác thực, server kiểm tra rồi có thể tạo **phiên đăng nhập** hoặc cấp token cho các request sau. Mật khẩu không phải một mã định danh; nhiều người có thể vô tình dùng cùng một chuỗi mật khẩu, và một người có thể đổi mật khẩu mà không đổi danh tính tài khoản.

Ví dụ tương tác khái niệm:

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant C as Ứng dụng đăng nhập
    participant I as Identity Provider
    participant R as Resource API
    U->>C: Nhập thông tin đăng nhập
    C->>I: Xác thực qua kênh bảo vệ
    I->>I: Kiểm tra credential + chính sách
    I-->>C: Phiên hoặc token phù hợp
    C->>R: Gọi API với credential dành cho API
    R-->>C: Kết quả theo quyền
```

Sơ đồ chỉ mô tả **phân tách đăng nhập và gọi API**, không yêu cầu mọi ứng dụng dùng chính luồng trên. Với OAuth/OIDC, nên dùng các luồng được khuyến nghị cho loại client, ví dụ **Authorization Code với PKCE** cho ứng dụng công khai khi phù hợp, thay vì thiết kế API buộc bên thứ ba thu thập mật khẩu người dùng.

### 4.2. Không biến mật khẩu người dùng thành “API key dùng vĩnh viễn”

Ví dụ có rủi ro:

```http
GET /v1/orders/ORD-5831 HTTP/1.1
Host: orders.example.test
X-Username: user@example.test
X-Password: <mat-khau-nguoi-dung>
```

Nếu gửi mật khẩu trên mọi request, nhiều thành phần hơn phải xử lý bí mật có giá trị cao. Khi mật khẩu đổi hoặc có thêm MFA, luồng tích hợp có thể hỏng. Hình thức header ở ví dụ không phải sơ đồ chuẩn; vấn đề chính là **thiết kế yêu cầu client bên thứ ba giữ mật khẩu gốc**.

HTTP Basic authentication về mặt giao thức có thể mang cặp username/password trong `Authorization`; nội dung Basic chỉ được mã hóa Base64, **không phải mã hóa bảo mật**. Nếu dùng, phải bảo vệ bằng TLS và đánh giá nguy cơ, nhưng đối với tích hợp hiện đại cần ủy quyền/quyền hẹp thường ưu tiên cơ chế token hoặc workload credential thích hợp.

### 4.3. Server lưu và kiểm tra mật khẩu thế nào?

Server **không nên lưu mật khẩu ở dạng văn bản rõ** hoặc trong log. Thông thường, hệ thống xác thực lưu giá trị xác minh mật khẩu qua một hàm dẫn xuất khóa/hàm băm mật khẩu **có salt độc lập** và chi phí tính toán được cấu hình phù hợp, ví dụ **Argon2id**, hoặc các phương án chuyên dụng được chấp nhận tùy môi trường. Không dùng một phép hash nhanh đơn giản như SHA-256 không có cơ chế password hashing thích hợp để thay thế.

Mật khẩu cũng cần các biện pháp hỗ trợ:

- MFA/phương thức xác thực mạnh khi yêu cầu rủi ro cao.
- Giới hạn thử đăng nhập và phát hiện tấn công dò mật khẩu.
- Chính sách khôi phục/đặt lại an toàn và quản lý phiên.
- Không để mật khẩu xuất hiện trong query string, log, analytics, crash report.
- Không tự gửi mật khẩu người dùng sang nhiều dịch vụ downstream chỉ để “xác thực hộ”.

**Mã băm mật khẩu không phải access token.** Nó là dữ liệu kiểm chứng dành cho hệ thống xác thực; không đưa nó ra cho client để dùng thay mật khẩu.

## 5. Access token: credential truy cập tài nguyên theo quyền được cấp

### 5.1. Token có thể đại diện cho ai?

Access token là credential được **authorization server** hoặc thành phần cấp quyền tương ứng phát hành cho client truy cập một API. Tùy luồng:

- **Có người dùng:** người dùng đăng nhập/ủy quyền; token thể hiện quyền mà ứng dụng được cấp để truy cập tài nguyên thay mặt họ.
- **Không có người dùng tương tác:** ứng dụng server–server có thể dùng luồng **OAuth 2.0 Client Credentials** để xin token cho chính ứng dụng, với quyền đã được cấu hình.

Trong cả hai trường hợp, **API tài nguyên** phải xác nhận token là hợp lệ **đối với chính API đó** và đánh giá quyền cụ thể. Token không tự cho phép gọi mọi hệ thống có chung nhà cấp token.

### 5.2. Request dùng bearer access token

```http
GET /v1/orders/ORD-5831 HTTP/1.1
Host: orders.example.test
Authorization: Bearer <access-token>
Accept: application/json
```

Với **bearer token**, người nào có token hợp lệ thường có thể sử dụng nó trong phạm vi hiệu lực của token mà không cần chứng minh thêm quyền sở hữu một khóa riêng. Vì vậy, bearer token **là bí mật** và cần được bảo vệ trên đường truyền, nơi lưu và log.

Không đưa token vào query string như `?access_token=...`; URL dễ bị ghi vào log, lịch sử duyệt và các hệ thống trung gian. Không chuyển bearer token của API A tới API B chỉ vì hai API có hostname gần giống nhau. **Audience và phạm vi dự định sử dụng** phải được kiểm tra.

### 5.3. Token được kiểm tra như thế nào?

Tùy định dạng và cách triển khai, API có thể:

1. Xác thực token qua **introspection/tra cứu trạng thái** với hệ thống cấp token; hoặc
2. Xác minh **chữ ký và claims** của token tự mô tả, ví dụ JWT, bằng thư viện và bộ khóa/thuật toán được tin cậy, theo hợp đồng bảo mật.

Một JWT minh họa khi đã giải mã phần payload có thể chứa:

```json
{
  "iss": "https://identity.example.test",
  "sub": "USR-42",
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1795777200
}
```

Đây chỉ là **ví dụ về claims**, không phải một token JWT đầy đủ và không phải mẫu bắt buộc cho mọi access token. `exp` trong JWT là **NumericDate**, số giây tính từ mốc Unix; giá trị cụ thể được dùng để minh họa cấu trúc. Không dùng những giá trị mẫu làm credential thật.

API cần áp dụng ít nhất những kiểm tra phù hợp với dạng token:

| Kiểm tra | Vì sao cần |
| --- | --- |
| Chữ ký hoặc trạng thái tại hệ thống cấp | Không chấp nhận token giả/tự sửa |
| `iss` (issuer) hoặc nguồn cấp tin cậy | Không chấp nhận token từ bên phát hành không được phép |
| `aud` (audience) | Token cấp cho API khác không mặc định dùng được ở API hiện tại |
| `exp` và các ràng buộc thời gian | Token hết hạn không được tiếp tục dùng theo chính sách |
| Scope/quyền được cấp | `orders:read` không đồng nghĩa `orders:cancel` |
| Danh tính chủ thể/client và chính sách tenant | Không dùng quyền của tenant này để đọc tenant khác |
| Trạng thái thu hồi hoặc phiên bị vô hiệu | Cần cơ chế theo mô hình token; ký đúng chưa chắc còn được phép sử dụng |

**JWT không mặc nhiên được mã hóa.** Payload của JWT ký thông thường có thể được giải mã để đọc; chữ ký cung cấp khả năng xác minh tính toàn vẹn và nguồn phát hành, **không che nội dung khỏi người sở hữu token**. Không đưa bí mật hoặc dữ liệu cá nhân không cần thiết vào payload.

**Access token cũng không bắt buộc là JWT.** Một chuỗi token *opaque* có thể được API xác nhận qua introspection. Không viết client dựa vào việc tách token theo dấu chấm, đọc payload hoặc đoán thuật toán.

### 5.4. Scope không thay thế phân quyền trên từng đối tượng

Giả sử token có `scope = orders:read` nhưng ứng dụng chỉ được đọc đơn của `ACC-091`. Request:

```http
GET /v1/orders/ORD-OTHER-TENANT HTTP/1.1
Host: orders.example.test
Authorization: Bearer <access-token>
```

API vẫn phải từ chối nếu đơn thuộc account khác. Quyền có thể được xác định từ **scope, vai trò, quan hệ chủ thể–tài nguyên và chính sách nghiệp vụ**. Token hợp lệ chỉ là một điều kiện, không phải bằng chứng tất cả đơn hàng đều được phép đọc.

### 5.5. Access token, refresh token và ID token khác nhau

| Loại token | Vai trò chính | Có nên dùng để gọi resource API? |
| --- | --- | --- |
| **Access token** | Cấp khả năng truy cập API trong phạm vi được phép | Có, nếu token được cấp cho đúng API và đáp ứng chính sách |
| **Refresh token** | Xin access token mới theo chính sách của nhà cấp | **Không** gửi cho resource API như access token |
| **ID token** của OpenID Connect | Truyền thông tin về sự kiện xác thực và chủ thể tới client OIDC | **Không** dùng thay access token cho API chỉ vì token có chữ ký |

Refresh token thường cần bảo vệ **nghiêm ngặt**, có thể có rotation hoặc ràng buộc client tùy hệ thống. Không phải mọi luồng OAuth đều cấp refresh token; đặc biệt **Client Credentials** thường không cần refresh token vì client có thể xin access token mới theo cơ chế của nó.

### 5.6. Bearer token và token bị ràng buộc người sở hữu

Bearer token có nguy cơ bị dùng lại nếu bị lấy cắp. Những mô hình như **mTLS-bound access token** hoặc **DPoP** có thể ràng buộc quyền sử dụng token với một khóa/chứng minh sở hữu khi hệ thống hỗ trợ đúng chuẩn, giảm khả năng dùng token riêng lẻ ở nơi khác.

Đây là **cơ chế bổ sung có điều kiện**, không tự hình thành chỉ vì API dùng HTTPS hoặc vì token là JWT. Cần kiểm tra toàn bộ chuỗi cấp token, gửi request và xác minh chứng minh sở hữu.

## 6. Chứng thư: dữ liệu công khai, khóa riêng và mô hình tin cậy

### 6.1. Một chứng thư số chứa gì?

Chứng thư X.509 thường chứa **khóa công khai**, danh tính/tên được liên kết với khóa, thông tin tổ chức cấp (*issuer*), số sê-ri, thời hạn hiệu lực và chữ ký của bên cấp. Nó giúp bên kiểm tra xác minh rằng **một khóa công khai được ràng buộc với danh tính theo chính sách tin cậy nhất định**.

Chứng thư **không chứa khóa riêng** tương ứng. Người/thiết bị sở hữu khóa riêng có thể chứng minh điều đó trong một giao thức như TLS thông qua thao tác mật mã. Đưa certificate công khai cho đối tác kiểm tra thường là bình thường; **đưa private key cho đối tác hoặc chép private key vào repository** là rủi ro rất lớn.

| Thành phần | Bí mật? | Vai trò |
| --- | --- | --- |
| **Certificate** | Thông thường **không** | Công bố khóa công khai, tên/danh tính và chuỗi tin cậy |
| **Public key** | Không | Kiểm tra chữ ký hoặc thao tác mật mã theo giao thức |
| **Private key** | **Có** | Chứng minh sở hữu, ký hoặc tham gia giao thức |
| **CA trust store** | Chứa dữ liệu tin cậy công khai | Quy định issuer/CA nào được chấp nhận |
| **CA private key** | **Có, cực kỳ nhạy cảm** | Ký cấp chứng thư; khác với private key của từng server/client |

### 6.2. HTTPS và chứng thư máy chủ

Khi client gọi `https://api.example.test`, trong TLS handshake, client thường:

1. Nhận chứng thư/chứng thư chuỗi do máy chủ trình bày.
2. Kiểm tra đường tin cậy tới nguồn tin cậy được cấu hình, thời hạn và các ràng buộc quan trọng.
3. Kiểm tra tên máy chủ dự định kết nối có phù hợp định danh trong certificate, thường trong **Subject Alternative Name (SAN)**.
4. Xác minh quá trình TLS chứng minh bên kia có thể sử dụng khóa riêng tương ứng và đàm phán khóa phiên.
5. Sau handshake thành công, gửi HTTP qua **kênh TLS được bảo vệ**.

```mermaid
sequenceDiagram
    participant C as API Consumer
    participant S as HTTPS Server
    C->>S: Bắt đầu TLS handshake
    S-->>C: Certificate + dữ liệu handshake
    C->>C: Kiểm tra chain, hostname, hiệu lực/chính sách
    C->>S: Trao đổi mật mã, xác nhận handshake
    S-->>C: Hoàn tất TLS handshake
    C->>S: HTTP request qua TLS
    S-->>C: HTTP response qua TLS
```

**HTTPS không tự xác thực ứng dụng gọi API.** Ở kết nối TLS thông thường, server trình bày certificate để client xác thực **máy chủ**; server vẫn có thể không biết consumer là ứng dụng nào nếu HTTP request thiếu credential. TLS bảo vệ dữ liệu **trên từng chặng TLS**; nếu gateway giải mã rồi gọi backend bằng một kết nối khác, cần xem cả chặng sau.

**Không tắt kiểm tra certificate hoặc hostname để “cho chạy được” ở production.** Bỏ qua kiểm tra làm suy yếu khả năng biết mình đang trao đổi với máy chủ đúng. Với hệ thống dùng CA nội bộ, phải cấu hình trust store/cơ chế tin cậy thích hợp, không mặc định vô hiệu hóa xác minh TLS.

### 6.3. Mutual TLS: hai phía chứng minh danh tính ở lớp kết nối

Với **mTLS (mutual TLS)**, ngoài việc client xác minh certificate của server, server cũng yêu cầu certificate của client và xác minh chứng minh sở hữu private key phía client. Điều này hữu ích cho **workload-to-workload** hoặc đối tác B2B có quản lý certificate.

```mermaid
sequenceDiagram
    participant A as Ứng dụng đối tác
    participant G as mTLS Gateway
    participant B as Backend API
    A->>G: TLS handshake; kiểm tra certificate máy chủ
    G->>A: Yêu cầu certificate client
    A->>G: Certificate client + chứng minh khóa riêng
    G->>G: Kiểm tra chain/chính sách, ánh xạ danh tính client
    G->>B: Request + danh tính client đã xác minh qua kênh tin cậy
    B->>B: Kiểm tra quyền trên tài nguyên
    B-->>G: Response
    G-->>A: Response qua TLS
```

Một certificate client **được tin cậy về danh tính không mặc định được quyền đọc mọi tài nguyên**. Phải ánh xạ certificate hoặc workload identity vào **principal**, policy và quyền cụ thể. Có thể vẫn yêu cầu access token nếu cần biểu diễn ủy quyền người dùng hoặc scope.

### 6.4. Ranh giới TLS termination tại gateway

Nếu gateway làm TLS termination:

```text
Ứng dụng --mTLS--> Gateway --TLS riêng--> Backend
                         |
                         +-- danh tính client đã xác minh
```

Backend không tự nhìn thấy toàn bộ handshake đầu tiên. Nếu cần dùng danh tính đã xác minh từ gateway, phải có **trust boundary rõ**:

- Chỉ cho phép backend nhận request từ gateway/kênh được tin cậy.
- Gateway phải loại bỏ/ghi đè header danh tính do client tự gửi.
- Truyền identity/authorization context qua cơ chế có bảo vệ tính toàn vẹn.
- Backend phải tiếp tục kiểm tra **quyền tài nguyên**, không tin certificate hợp lệ là đủ.
- Nếu gateway và backend nằm ở miền tin cậy khác nhau, cần kiểm soát mã hóa và xác thực **chặng sau**.

Không dùng một header `X-Client-Cert` do Internet client tự gán làm bằng chứng mTLS nếu hạ tầng không có cơ chế xác minh và chuyển tiếp đáng tin cậy.

### 6.5. Hạn sử dụng và thu hồi certificate

Certificate có `notBefore`/`notAfter`, nhưng **chưa hết hạn không tự bảo đảm vẫn được tin cậy**. Tùy chính sách có thể cần kiểm tra thu hồi bằng CRL/OCSP hoặc cơ chế quản lý tin cậy khác. Các môi trường có lựa chọn *fail-open/fail-closed* khi kiểm tra thu hồi không khả dụng; phải xác định theo mức rủi ro, không hứa rằng “có OCSP là lúc nào cũng thu hồi tức thời”.

Vận hành certificate cần kế hoạch **cấp phát, phân phối private key, gia hạn trước hạn, thay khóa, ngừng tin cậy khóa cũ và ứng phó lộ khóa**. Với mTLS, hai hệ thống còn phải thống nhất CA được tin, danh tính trong certificate và thời gian chuyển đổi khi thay certificate.

## 7. So sánh luồng xác thực trong kiến trúc tích hợp

### 7.1. Kết nối server–server dùng API key

```text
Partner Server
  -- HTTPS + API key -->
API Gateway [xác thực key, quota]
  --> Business API [kiểm tra quyền trên đơn và kiện]
```

**Phù hợp khi:** số consumer được quản lý rõ, yêu cầu đơn giản, nhà cung cấp chủ động cấp/revoke key và phân quyền theo key. Cần bảo vệ key, có kế hoạch rotation, không dùng một key chung cho mọi đối tác.

### 7.2. Người dùng đăng nhập và ứng dụng gọi API bằng access token

```text
Người dùng -- đăng nhập --> Hệ thống xác thực/ủy quyền
Ứng dụng <-- access token --
Ứng dụng -- HTTPS + Bearer access token --> Resource API
Resource API: kiểm tra token, scope, tenant và quyền tài nguyên
```

**Phù hợp khi:** người dùng hoặc ứng dụng cần quyền khác nhau, cần giới hạn thời gian, audience hoặc các chính sách ủy quyền. Với một client công khai như SPA/mobile, cần luồng OAuth được thiết kế cho client công khai, bảo vệ token/phiên phù hợp, không nhúng client secret không thể giữ bí mật.

### 7.3. Hai workload xác thực nhau bằng mTLS

```text
Partner Workload [private key + client cert]
     == mTLS ==
Gateway [kiểm tra cert client, ánh xạ workload]
     -- TLS và context tin cậy -->
Resource API [phân quyền nghiệp vụ]
```

**Phù hợp khi:** có hệ thống quản lý vòng đời certificate, yêu cầu xác thực hai đầu kết nối mạnh, kiểm soát mạng và cấu hình trust tốt. mTLS có thể dùng **cùng access token** khi cần ủy quyền theo scope, user hoặc ràng buộc token vào certificate.

### 7.4. Một request có thể cần nhiều chứng cứ

Ví dụ API tài chính yêu cầu:

- HTTPS/mTLS xác thực máy khách ở lớp kết nối.
- Access token có `aud = payments-api` và `scope = payments:create` để thể hiện quyền được cấp.
- Quyền nghiệp vụ trên `accountId` và kiểm tra số tiền/hạn mức khi thực hiện.
- `Idempotency-Key` để chống lặp tác dụng phụ khi thử lại request.

**`Idempotency-Key` không phải credential xác thực.** Nó liên kết các lần thử với **cùng một ý định**, không chứng minh danh tính. Tương tự, `X-Request-Id` dùng truy vết, không cấp quyền.

## 8. Các ranh giới tin cậy cần thiết trong mỗi request

Xem request tạo kiện giao:

```http
POST /v1/shipments HTTP/1.1
Host: logistics.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: create-SHP-9027

{
  "orderId": "ORD-5831",
  "carrierId": "CAR-17",
  "recipient": {"name": "Nguyễn An"},
  "packages": [{"weightGrams": 800}]
}
```

Dù token hợp lệ, server cần phân biệt các bước:

| Bước | Câu hỏi | Nếu thất bại |
| --- | --- | --- |
| Xác thực kênh | Đã thiết lập kết nối TLS tới peer phù hợp chưa? | Lỗi handshake/kết nối, có thể **không** có HTTP response |
| Nhận credential | Có token/key/certificate theo hợp đồng không? | `401` hoặc lỗi xác thực phù hợp |
| Xác minh credential | Token/key còn hợp lệ, issuer/audience đúng, certificate được tin cậy? | Từ chối credential |
| Quyền thao tác | Principal có quyền `shipments:create` không? | Thường `403` khi đã xác thực nhưng không đủ quyền |
| Quyền đối tượng | Caller có quyền tạo kiện cho đơn `ORD-5831` và carrier `CAR-17` không? | `403` hoặc `404` che giấu theo chính sách |
| Hợp lệ dữ liệu | `packages` đúng schema, đủ điều kiện nghiệp vụ không? | `400`/`422` hoặc `409` tùy nguyên nhân |
| Tránh lặp tác dụng phụ | Request retry có trùng ý định đã ghi không? | Trả lại/đối chiếu kết quả theo hợp đồng idempotency |

**Không chọn cơ chế credential thay cho việc kiểm tra object-level authorization** (BOLA/IDOR). Một token có scope đúng hoặc certificate có subject đáng tin vẫn không chứng minh `orderId` trong body thuộc quyền của người gọi.

## 9. Vòng đời của bí mật: từ phát hành tới thu hồi

### 9.1. Những thứ nào thật sự phải giữ bí mật?

| Dữ liệu | Cần bảo vệ như secret? | Ghi chú |
| --- | --- | --- |
| API key dạng bearer secret | **Có** | Ai sở hữu thường có thể dùng để gọi API |
| Mật khẩu hoặc recovery secret | **Có** | Không đưa vào log, không lưu plaintext |
| Bearer access token | **Có** | Hạn ngắn không loại bỏ nguy cơ bị lấy cắp |
| Refresh token | **Có, nghiêm ngặt** | Có thể cho phép tiếp tục xin token mới |
| TLS certificate công khai | Thông thường **không** | Có thể chia sẻ để kiểm tra; không cần giấu public key |
| TLS private key / mTLS client private key | **Có** | Không xuất vào log hoặc repository; dùng kho khóa bảo vệ |
| Khóa ký token của authorization server | **Có, cực kỳ nhạy cảm** nếu là private/symmetric key | Lộ khóa có thể ảnh hưởng nhiều token, không chỉ một request |
| Public key/JWKS để kiểm chữ ký | Thông thường **không** | Việc công bố khóa công khai có thể là một phần cơ chế xác minh |

Vì vậy, câu “hãy giấu certificate bằng mọi giá” dễ làm phân tán trọng tâm. **Cần bảo vệ private key và đường tin cậy**, chứ không nhầm certificate với mật khẩu.

### 9.2. Cấp riêng, dùng quyền tối thiểu, có hạn và dễ thay thế

Một quy trình quản lý secret vững nên gồm:

1. **Cấp riêng từng ứng dụng/đối tác/môi trường** nếu có thể; tránh dùng một credential chung cho production, staging và tất cả consumer.
2. **Giới hạn quyền** theo API, hành động và dữ liệu cần thiết; không mặc định cấp quyền quản trị.
3. **Lưu trong secret manager hoặc kho khóa thích hợp**, chỉ cho runtime cần thiết truy cập; không nhúng vào source code, file cấu hình được commit, hình ảnh container hay log.
4. **Truyền qua kênh bảo vệ** và header theo hợp đồng; không gửi bí mật qua URL/query hoặc email/chat công khai.
5. **Đặt thời hạn/rotation** và cách cấp token/certificate mới trước khi cái cũ hết hiệu lực.
6. **Giám sát sử dụng**: bất thường về nguồn gọi, scope, tốc độ, địa điểm hoặc thay đổi hành vi; log đủ để điều tra nhưng không log nguyên secret.
7. **Thu hồi nhanh khi sự cố** và có cách kiểm chứng credential cũ không còn được chấp nhận.
8. **Xóa khỏi nơi không cần thiết** (máy phát triển, cache, hệ thống CI cũ), song song xử lý retention theo nghĩa vụ vận hành.

### 9.3. Rotation không nên làm ngắt tích hợp

Với API key, một cơ chế thực tế là **cho hai key hoạt động tạm thời**:

```mermaid
flowchart LR
    A["Cấp key mới"] --> B["Phân phối vào secret manager"]
    B --> C["Chuyển dần worker sang key mới"]
    C --> D["Xác nhận lưu lượng key mới hoạt động"]
    D --> E["Thu hồi key cũ"]
    E --> F["Kiểm tra key cũ bị từ chối"]
```

Thời gian chồng lấp phải được giới hạn; nếu key cũ **đã bị lộ**, có thể cần thu hồi ngay chứ không chờ chuyển dần. Với certificate, thay khóa và gia hạn cần quản lý trust chain và cấu hình hai bên. Với token, client có thể xin token mới trước khi token cũ hết hạn; một refresh token bị lộ cần cơ chế phát hiện và thu hồi thích hợp.

**Không đưa credential thật vào nội dung bài học, mã ví dụ, kiểm thử hay commit.** Những ví dụ ở đây dùng placeholder như `<access-token>`; chúng không phải key có thể sử dụng.

### 9.4. Lưu API key phía server và password hash có khác nhau

Với API key được tạo ngẫu nhiên đủ entropy, nhà cung cấp có thể lưu **bản băm/giá trị xác minh** phía server để tránh lưu key gốc, có thể kết hợp mã định danh key công khai giúp tra cứu bản ghi. Cơ chế phụ thuộc cách lookup và chính sách triển khai. Vì API key thường được sinh ngẫu nhiên, mục tiêu xử lý khác mật khẩu do con người đặt; không áp dụng máy móc một cách lưu cho cả hai.

Đối với mật khẩu con người, cần password hashing có salt và chi phí phù hợp; đối với private key TLS, không thể thay private key bằng một hash rồi vẫn thực hiện được TLS handshake — private key cần được **sử dụng an toàn** trong HSM, KMS hoặc kho khóa thích hợp.

## 10. HTTP errors: phân biệt thiếu credential, sai quyền và lỗi khác

Khi API được bảo vệ bằng một authentication scheme, response cần phù hợp với lớp thất bại:

| Hiện tượng | Mã/ứng xử thường gặp | Điều cần hiểu |
| --- | --- | --- |
| Thiếu hoặc không hợp lệ credential HTTP | `401 Unauthorized`, với `WWW-Authenticate` phù hợp | Client cần có hoặc sửa cách xác thực |
| Token hết hạn | Thường `401` với thông tin challenge phù hợp | Xin token mới theo luồng cấp quyền; không lặp vô hạn token cũ |
| Credential hợp lệ nhưng thiếu quyền endpoint | `403 Forbidden` | Không tự giải quyết bằng retry y nguyên |
| Không có quyền thấy một đối tượng | `403` hoặc `404 Not Found` theo chính sách che giấu | Không suy từ `404` rằng đối tượng chưa từng tồn tại |
| TLS client certificate không được chấp nhận | Có thể thất bại ở TLS handshake **trước HTTP** | Không mặc định sẽ có `401` và JSON body |
| Body sai schema | `400` hoặc `422` theo hợp đồng | Không phải “token hết hạn” |
| Xung đột trạng thái tài nguyên | `409 Conflict` hoặc mã phù hợp | Cần xử lý điều kiện nghiệp vụ |
| Vượt quota theo key/token | `429 Too Many Requests` | Điều tiết gọi và cân nhắc `Retry-After` |
| API phụ thuộc tạm không khả dụng | `503 Service Unavailable` hoặc lỗi hạ tầng phù hợp | Không nhầm với xác thực; retry cần xét an toàn thao tác |

### 10.1. Ví dụ Bearer challenge

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Content-Type: application/json

{
  "error": {
    "code": "INVALID_ACCESS_TOKEN",
    "message": "Credential truy cập không hợp lệ"
  }
}
```

`WWW-Authenticate` là cơ chế HTTP để thông báo authentication challenge; với bearer token có quy ước tham số riêng. Một phản hồi `401` theo HTTP cần có challenge thích hợp với tài nguyên được yêu cầu. **Không tiết lộ token nguyên văn, private key, password hoặc chi tiết nhạy cảm** trong response để “giúp debug”.

Nếu token có xác thực hợp lệ nhưng thiếu scope, một resource server theo Bearer scheme có thể trả `403` với thông tin `insufficient_scope` phù hợp, thay vì giả đó là lỗi JSON schema. Hợp đồng nên giữ sự nhất quán giữa status, header và body.

### 10.2. Refresh và retry không được tạo vòng lặp đăng nhập

Khi `401` do access token hết hạn, client có thể dùng cơ chế **xin token mới được hỗ trợ** rồi thử lại request nếu hợp đồng cho phép. Nhưng cần giới hạn số vòng refresh/retry, tránh nhiều worker đồng loạt xin token mới và tránh vòng lặp vô hạn khi token mới vẫn bị từ chối.

Với request ghi như `POST /payments`, nếu response bị mất hoặc gateway trả `5xx`, việc tự gửi lại với token mới có thể **tạo tác dụng phụ trùng**; phải xét idempotency và đối chiếu trạng thái. **Cách xác thực và an toàn khi retry là hai vấn đề khác nhau.**

## 11. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác hơn |
| --- | --- |
| “API key, mật khẩu và access token đều là chuỗi nên thay nhau được.” | Hình dạng chuỗi không nói lên **issuer, phạm vi sử dụng, vòng đời và quyền**. |
| “Có API key là biết người dùng nào nhấn nút.” | Key thường xác định ứng dụng; danh tính/audit người dùng cần cơ chế riêng. |
| “API key không thể giới hạn quyền.” | Nhiều nhà cung cấp gắn quyền cho key; chỉ không được **mặc định** key có quyền hoặc scope chuẩn. |
| “Mật khẩu là credential tốt nhất để gửi mỗi request.” | Gửi mật khẩu gốc rộng rãi làm tăng bề mặt lộ bí mật và cản trở ủy quyền hẹp. |
| “JWT luôn được mã hóa.” | JWT có chữ ký thường chỉ được **mã hóa trình bày Base64URL** ở phần payload; nội dung có thể đọc được. |
| “Mọi access token đều là JWT.” | Token có thể **opaque**; resource API xác minh theo cơ chế được công bố. |
| “Có `scope: orders:read` là đọc được đơn của bất kỳ tenant nào.” | Còn phải kiểm tra **quyền trên từng đối tượng**. |
| “Refresh token và ID token dùng thay access token.” | Chúng có mục đích khác; không gửi cho resource API tùy tiện. |
| “Certificate là secret nên phải giấu cả public certificate.” | Certificate thường công khai; **private key** mới là bí mật then chốt. |
| “HTTPS xác thực luôn cả client.” | TLS thường xác thực **server**; mTLS hoặc credential khác mới xác thực client theo thiết kế. |
| “mTLS thay thế hoàn toàn phân quyền nghiệp vụ.” | mTLS chứng minh danh tính peer, không cấp quyền trên mọi đơn/kiện. |
| “Token hợp lệ nghĩa là API nào cũng chấp nhận.” | Phải kiểm tra audience, issuer, scope và policy của API đích. |
| “Để chạy được thì tắt kiểm tra certificate ở môi trường thật.” | Bỏ kiểm tra hostname/chain tạo nguy cơ kết nối sai peer và lộ bí mật. |
| “Mã `401` luôn là sai mật khẩu.” | Có thể thiếu/không hợp lệ access token hoặc một authentication scheme khác. |
| “Có idempotency key thì đã xác thực client.” | Idempotency key chống xử lý trùng ý định; **không chứng minh danh tính**. |

## 12. Ma trận kiểm thử hợp đồng danh tính và credential

| Mã test | Điều kiện | Kỳ vọng |
| --- | --- | --- |
| K01 | API key còn hoạt động và đúng ứng dụng | Gateway/identity layer xác định đúng principal ứng dụng |
| K02 | API key bị thu hồi | Request bị từ chối theo hợp đồng; không thực thi nghiệp vụ |
| K03 | API key của Partner A dùng vào tài nguyên Partner B | Bị từ chối ở cấp object/tenant, dù key đúng |
| K04 | Gửi API key trong query thay vì header được yêu cầu | Không mặc nhiên chấp nhận; không làm lộ key trong redirect/log |
| K05 | Key được luân chuyển, key mới đang hoạt động | Worker chuyển sang key mới thành công, key cũ bị thu hồi đúng hạn |
| P01 | Mật khẩu sai khi đăng nhập | Không tạo phiên xác thực, không lộ thông tin credential |
| P02 | Quá nhiều lần nhập mật khẩu sai | Hệ thống áp dụng bảo vệ dò đoán theo chính sách |
| T01 | Access token hợp lệ với đúng `aud` và scope | Có thể tiếp tục đến bước kiểm tra quyền tài nguyên |
| T02 | Access token hết hạn | `401` hoặc challenge phù hợp; không nhận token cũ |
| T03 | Token có chữ ký hợp lệ nhưng `aud` sai | Bị từ chối, không chấp nhận token của API khác |
| T04 | Token thiếu scope cần thiết | `403`/`insufficient_scope` theo cơ chế và hợp đồng |
| T05 | Token có `orders:read` nhưng đơn thuộc tenant khác | Từ chối theo quyền đối tượng |
| T06 | Client gửi ID token thay cho access token | Không chấp nhận như access token chỉ vì chữ ký hợp lệ |
| T07 | Refresh token bị dùng làm Bearer resource request | Từ chối theo thiết kế, không dùng refresh token sai nơi |
| T08 | Token JWT có payload bị sửa nhưng chữ ký không còn hợp lệ | Bị từ chối |
| C01 | Certificate server hợp lệ và tên host khớp | TLS handshake thành công theo policy |
| C02 | Certificate server không khớp hostname | TLS client từ chối, không bỏ xác minh |
| C03 | Certificate hết hạn hoặc CA không được tin | TLS handshake bị từ chối theo chính sách |
| C04 | mTLS client có certificate nhưng không chứng minh khóa riêng | Không được xác thực thành công |
| C05 | mTLS certificate xác thực được nhưng không có quyền API | Request bị từ chối ở tầng phân quyền |
| C06 | Backend nhận header identity tự gán từ Internet client | Không tin header giả mạo; gateway phải xác minh/ghi đè |
| S01 | Secret xuất hiện trong application log | Kiểm thử phát hiện/redaction, không phát tán secret |
| S02 | Retry lệnh ghi sau mất response | Không tạo tác dụng phụ trùng nếu hợp đồng idempotency yêu cầu |
| S03 | Thiếu credential khi API yêu cầu auth | Có phản hồi/challenge phù hợp, không xử lý dữ liệu riêng |

**Chuẩn bị test đúng ranh giới:** tình huống lỗi TLS handshake có thể **không tạo HTTP response**. Đừng viết contract test cứng “mTLS sai phải trả HTTP `401`” nếu kết nối bị đóng ngay trong handshake. Tương tự, test `403` cần một principal **đã xác thực hợp lệ** nhưng thiếu quyền, không chỉ token bị sửa.

## 13. Bài tập tình huống: chọn cơ chế cho ba kịch bản

### 13.1. Kịch bản A: đối tác vận chuyển đồng bộ kiện hàng

Một đối tác có hai máy chủ riêng, mỗi máy chủ chạy worker đồng bộ. Họ cần đọc danh sách kiện được phân công, không cần danh tính người dùng cuối. Nhà cung cấp muốn có quota theo đối tác và khả năng thu hồi nhanh khi key lộ.

**Câu hỏi:**

1. API key do nhà cung cấp cấp có thể phù hợp không? Cần gắn key với ứng dụng/đối tác và scope ra sao?
2. Hai worker có thể dùng cùng key không; có lợi ích gì khi cấp key riêng theo workload?
3. Nếu key bị lộ, cách luân chuyển và thu hồi thế nào mà không giữ key cũ vĩnh viễn?
4. Nếu đối tác gửi `carrierId` của một đơn vị khác trong query, API có được tin giá trị đó là quyền không?

Gợi ý: API key có thể đủ cho xác thực ứng dụng ở phạm vi đơn giản, kết hợp HTTPS và **object-level authorization**. Cấp riêng key theo workload giúp truy vết/thu hồi hẹp hơn nếu chi phí quản lý cho phép; không dùng key để suy danh tính người dùng.

### 13.2. Kịch bản B: người dùng đăng nhập ứng dụng đa nền tảng

Ứng dụng web và mobile cho phép người dùng xem đơn của chính họ. Đội tích hợp cân nhắc gửi mật khẩu ở mỗi request, hoặc dùng access token có thời hạn và scope.

**Câu hỏi:**

1. Vì sao không nên để mọi microservice nhận mật khẩu gốc?
2. Access token dùng để đại diện quyền truy cập API; tại sao cần kiểm tra audience, scope và quyền từng đơn?
3. Refresh token có được gửi vào `Authorization: Bearer` của Orders API để “tiết kiệm bước” không?
4. Dùng JWT có tự mã hóa thông tin người dùng trong token không?
5. Nếu access token hết hạn giữa một yêu cầu ghi, client cần phân biệt xác thực với retry/idempotency thế nào?

Gợi ý: hệ thống xác thực chịu trách nhiệm kiểm tra mật khẩu, cấp phiên/token theo luồng phù hợp; API tài nguyên chỉ nhận credential dành cho nó, **không nhận password hoặc refresh token một cách tùy tiện**.

### 13.3. Kịch bản C: kết nối B2B yêu cầu mTLS và OAuth

Một đối tác tài chính có private key được quản lý trong HSM, certificate client do CA được tin cậy cấp, và access token cho `payments:create`. Gateway xác minh mTLS; backend xử lý thanh toán.

**Câu hỏi:**

1. Certificate và private key khác nhau ở đâu? Có gửi private key sang gateway không?
2. Chứng minh peer bằng mTLS đã đủ để biết client được chuyển tiền từ tài khoản nào chưa?
3. Vì sao backend không nên tin header `X-Client-Cert` từ nguồn Internet?
4. Nếu gateway trả `503` sau khi backend có thể đã ghi giao dịch, token và mTLS có tự chống thanh toán trùng không?
5. Khi certificate gần hết hạn, cần chuẩn bị những gì ở cả hai bên?

Gợi ý: mTLS chứng minh danh tính workload tại lớp kết nối; token và policy thể hiện quyền API; business checks bảo vệ tài khoản/giá trị giao dịch; **idempotency** xử lý ý định trùng. Không có một credential duy nhất thay thế toàn bộ các lớp bảo vệ.

## 14. Checklist thiết kế và bàn giao hợp đồng xác thực

**Bên cung cấp API:**

1. Công bố **authentication scheme cụ thể**: header, token type, mTLS requirement, cách lấy credential và môi trường được hỗ trợ.
2. Xác định **principal** là ứng dụng, người dùng, workload hay một kết hợp được ủy quyền.
3. Công bố **scope/quyền**, audience, ranh giới tenant và kiểm tra trên từng tài nguyên.
4. Có cơ chế **cấp phát, hạn dùng, rotation, thu hồi và ứng phó rò rỉ** cho API key, token và certificate.
5. Không lưu mật khẩu rõ, không ghi bearer token hoặc private key vào log.
6. Với TLS/mTLS, xác minh certificate, danh tính, trust chain và giới hạn tin cậy khi qua gateway.
7. Trả mã lỗi/challenge phù hợp; không trộn lỗi xác thực với lỗi schema, rate limit hoặc lỗi nghiệp vụ.
8. Kiểm thử quyền truy cập chéo tenant, token sai audience, key bị thu hồi, certificate hết hạn và hành vi gateway.

**Bên tiêu thụ API:**

1. Chọn cơ chế dành cho **loại client thực tế**; không đặt secret server trong frontend công khai.
2. Lưu credential trong kho bí mật thích hợp, giới hạn nhân sự/runtime được truy cập.
3. Gửi credential **đúng kênh/đúng nơi**, không qua query hoặc log.
4. Không vô hiệu hóa xác minh TLS và không chia sẻ private key cho dịch vụ khác.
5. Xin/luân chuyển token hoặc key trước khi hết hạn, có giới hạn retry khi `401`.
6. Giữ nguyên nghĩa **idempotency và phân quyền** khi retry request ghi.
7. Có kế hoạch phát hiện lộ key/token, thu hồi, cấp lại và xác minh phục hồi.

## 15. Tổng kết

**API key** thường nhận diện và có thể xác thực ứng dụng tích hợp; **mật khẩu** phục vụ chứng minh quyền kiểm soát tài khoản ở bước đăng nhập; **access token** cho phép truy cập tài nguyên trong một phạm vi và thời gian được cấp; **certificate X.509** công bố khóa công khai và danh tính được ràng buộc theo mô hình tin cậy, còn **private key** tương ứng dùng để chứng minh sở hữu trong TLS/mTLS.

Các cơ chế này **không hoán đổi cho nhau chỉ vì đều liên quan đến “bảo mật”**. Một hợp đồng API đáng tin cậy phải nói rõ **ai đang gọi, họ chứng minh danh tính bằng gì, họ được làm gì, kênh truyền được bảo vệ ra sao và credential sẽ được gia hạn/thu hồi thế nào**. Kết hợp đúng authentication, authorization, TLS, quản lý bí mật và kiểm thử hành vi giúp hệ thống tích hợp an toàn mà không gắn chặt consumer vào cấu trúc nội bộ của nhà cung cấp.
