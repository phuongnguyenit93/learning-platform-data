# DPoP và token ràng buộc bên gửi theo hồ sơ hỗ trợ

Một bearer access token thường có thể được sử dụng bởi bên đang nắm giữ nó, trong phạm vi quyền và thời hạn của token. Nếu token bị ghi vào log hoặc bị lấy từ một thành phần trung gian, kẻ tấn công có thể thử dùng lại token mà không cần biết mật khẩu người dùng.

**DPoP — Demonstrating Proof of Possession** bổ sung ràng buộc giữa token và một khóa do client kiểm soát. Khi gửi token, client còn phải tạo bằng chứng được ký bằng khóa riêng tương ứng. Mục tiêu là làm cho việc chỉ lấy được token chưa đủ để sử dụng token ở tài nguyên được bảo vệ.

Để có hiệu quả, DPoP phải được hỗ trợ và kiểm tra trên cả đường phát hành lẫn đường sử dụng token. Một công tắc trong Keycloak không tự thêm kiểm tra DPoP vào mọi API của tổ chức.

## 1. Sender-constrained token là gì?

**Token ràng buộc bên gửi** là token có điều kiện sử dụng gắn với một bằng chứng bổ sung mà bên trình token phải cung cấp. DPoP thực hiện ràng buộc ở lớp ứng dụng bằng một cặp khóa bất đối xứng và proof cho yêu cầu HTTP.

So sánh về mặt thiết kế:

| Mô hình | Bên gọi trình gì? | Nếu chỉ token bị lấy |
|---|---|---|
| Bearer token | Token | Có thể bị sử dụng lại nếu các điều kiện khác vẫn hợp lệ |
| DPoP-bound token | Token và proof ký bằng khóa tương ứng | Không đủ để tạo proof hợp lệ nếu không dùng được khóa riêng |
| Token ràng buộc chứng chỉ theo một hồ sơ mTLS | Token và ngữ cảnh chứng chỉ client được xác minh | Cần đáp ứng ràng buộc chứng chỉ theo hồ sơ |

Các mô hình này có yêu cầu triển khai khác nhau. Không dùng cụm từ “token đã được ký” để thay cho “token đã được ràng buộc bên gửi”: chữ ký của issuer trên token và proof của client là hai lớp riêng.

### 1.1. Hai cặp khóa có vai trò khác nhau

```text
Khóa ký của issuer:
  Keycloak ký token → API xác minh token đến từ issuer tin cậy.

Khóa DPoP của client:
  Client ký proof → bên nhận xác minh client trình token dùng được khóa đã ràng buộc.
```

Không chuyển khóa riêng của client cho Keycloak hoặc API. Dữ liệu công khai đủ để kiểm tra chữ ký proof và so sánh với ràng buộc trong token.

## 2. Xác định đúng phiên bản và hồ sơ được hỗ trợ

DPoP là một khả năng có phạm vi hỗ trợ cụ thể theo phiên bản Keycloak, client, thư viện và resource server. Trước triển khai, cần lập ma trận:

| Thành phần | Điều phải xác nhận |
|---|---|
| Keycloak | Trạng thái hỗ trợ, cấu hình bắt buộc/tùy chọn, loại client và luồng |
| Client | Tạo/giữ khóa, ký proof, xử lý nonce, refresh và mất khóa |
| API hoặc gateway | Kiểm tra access token, proof, ràng buộc khóa và chống replay |
| Proxy | Giữ header cần thiết, diễn giải URL công khai đúng và không ghi dữ liệu nhạy cảm |
| Hệ thống vận hành | Đồng bộ thời gian, trạng thái chống replay, giám sát và khôi phục |
| Hồ sơ giao thức | Những yêu cầu bổ sung được tổ chức thực sự áp dụng |

Keycloak công bố DPoP được hỗ trợ chính thức từ 26.4, sau giai đoạn preview. Tài liệu phát hành cũng nêu khả năng bắt buộc DPoP ở client và các tùy chọn liên quan ràng buộc refresh token hoặc yêu cầu `dpop_jkt`. Phải đối chiếu đúng bản triển khai thay vì áp dụng nguyên cấu hình từ một bản khác. [Công bố hỗ trợ DPoP của Keycloak](https://www.keycloak.org/2025/10/dpop-support-26-4).

Một hồ sơ như FAPI có thể bao gồm nhiều yêu cầu ngoài DPoP. Bật DPoP không tự chứng minh toàn bộ client, API và quy trình đã đáp ứng hồ sơ đó. Cần kiểm tra danh sách yêu cầu của hồ sơ cùng phạm vi hỗ trợ sản phẩm thực tế.

## 3. Luồng cấp và sử dụng token

### 3.1. Client chuẩn bị khóa

Client tạo hoặc sử dụng cặp khóa theo chính sách, giữ khóa riêng trong phạm vi được bảo vệ và dùng khóa công khai trong proof. Cách lưu khóa phụ thuộc loại ứng dụng, thiết bị và khả năng nền tảng.

Một cặp khóa dùng cho một ứng dụng không nên được sao chép tùy tiện sang mọi instance hoặc mọi người dùng chỉ để thuận tiện. Phạm vi chia sẻ khóa quyết định phạm vi ảnh hưởng khi khóa bị dùng sai.

### 3.2. Client yêu cầu token với proof

Hình dạng minh họa của yêu cầu:

```http
POST /realms/business/protocol/openid-connect/token HTTP/1.1
Host: login.example.test
Content-Type: application/x-www-form-urlencoded
DPoP: <PROOF_FOR_THIS_TOKEN_REQUEST>

<FORM_PARAMETERS_FOR_THE_SUPPORTED_GRANT>
```

Proof phục vụ yêu cầu hiện tại, được tạo theo giao thức. Các tham số grant và phương thức xác thực client vẫn phải đáp ứng cấu hình riêng của luồng.

### 3.3. Token mang thông tin ràng buộc

Với JWT access token theo cơ chế DPoP, ràng buộc khóa được biểu diễn qua `cnf.jkt`. Đây là dấu vân tay JWK của khóa DPoP, không phải khóa riêng.

```json
{
  "iss": "https://login.example.test/realms/business",
  "aud": ["inventory-api"],
  "cnf": {
    "jkt": "<PUBLIC_KEY_THUMBPRINT>"
  }
}
```

Đây chỉ là một phần payload minh họa. Không dựa vào việc đọc được `cnf` để tin token; API vẫn phải xác minh token và nguồn phát hành. Loại token được phản hồi ở token endpoint cũng phải được client xử lý đúng hợp đồng, không suy từ một trường tùy ý trong payload.

### 3.4. Client gọi API bằng token và proof mới

```http
GET /inventory/summary HTTP/1.1
Host: api.example.test
Authorization: DPoP <BOUND_ACCESS_TOKEN>
DPoP: <NEW_PROOF_FOR_THIS_RESOURCE_REQUEST>
```

Tài liệu Keycloak mô tả scheme `DPoP` cho token được ràng buộc và proof trong header riêng. Cấu hình **Require DPoP bound tokens** quyết định việc bắt buộc ở client theo khả năng hiện hành; nếu chỉ cho phép tùy chọn, phải kiểm tra trường hợp client không gửi proof để tránh hiểu nhầm rằng mọi token đã được ràng buộc. [Hướng dẫn DPoP của Keycloak](https://www.keycloak.org/securing-apps/dpop).

## 4. Proof chứa gì và không chứa gì?

DPoP proof là JWT được client ký. Các trường chính gồm:

| Thành phần | Vai trò |
|---|---|
| `typ=dpop+jwt` | Phân biệt loại proof |
| `alg` | Thuật toán chữ ký bất đối xứng được chấp nhận |
| `jwk` | Khóa công khai để kiểm tra proof |
| `jti` | Định danh proof, phục vụ chống sử dụng lại |
| `htm` | Phương thức HTTP |
| `htu` | URI đích, không gồm query và fragment |
| `iat` | Thời điểm tạo proof |
| `ath` | Hash access token khi proof được dùng tại tài nguyên |
| `nonce` | Giá trị máy chủ yêu cầu trong ngữ cảnh có nonce |

Định nghĩa và các điều kiện xác minh thuộc [RFC 9449](https://www.rfc-editor.org/rfc/rfc9449.html).

### 4.1. Proof khác access token

Access token do issuer phát hành, thể hiện quyền theo hợp đồng. Proof do client tạo, thể hiện sự sở hữu khóa trong một yêu cầu cụ thể.

API phải xác minh cả hai rồi nối chúng bằng ràng buộc khóa và hash token phù hợp. Chấp nhận mọi proof có chữ ký tự xác minh được là chưa đủ: kẻ tấn công cũng có thể tạo một cặp khóa riêng của mình.

### 4.2. DPoP không ký toàn bộ yêu cầu nghiệp vụ

Không suy ra rằng một proof tự bảo vệ mọi byte của body, query hoặc mọi header. Chính sách toàn vẹn dữ liệu nghiệp vụ cần được đánh giá riêng theo những thành phần thật sự được ký và giao thức đang dùng.

Ví dụ, một API chuyển tiền vẫn cần xác thực dữ liệu, quyền đối với tài khoản, giới hạn giao dịch và cơ chế chống thực hiện lặp ở lớp nghiệp vụ. Có proof đúng không tự chứng minh nội dung giao dịch là điều người dùng đã chấp thuận.

### 4.3. Thumbprint phải được tính theo đúng chuẩn

Không băm tùy tiện chuỗi JSON của khóa công khai rồi coi đó là `jkt`. Cách tuần tự hóa JSON có thể khác nhau dù khóa giống nhau. Dùng thư viện triển khai đúng quy tắc JWK thumbprint và kiểm tra tương thích qua các thành phần.

Tương tự, `ath` phải được tính từ đúng access token theo quy tắc giao thức; không băm token đã giải mã, đã rút gọn hoặc thêm khoảng trắng.

## 5. Những kiểm tra tại resource server

Một API hỗ trợ DPoP cần hai nhóm kiểm tra.

### 5.1. Nhóm kiểm tra token

- Issuer thuộc tập tin cậy và token được xác minh đúng cơ chế.
- Thuật toán, nguồn khóa và thời gian hiệu lực đáp ứng chính sách.
- Audience phù hợp với API.
- Scope/role cho phép thao tác.
- Tenant, quyền sở hữu và các điều kiện tài nguyên được thỏa mãn.
- Có ràng buộc phù hợp nếu endpoint yêu cầu sender-constrained token.

### 5.2. Nhóm kiểm tra proof và liên kết

- Proof có định dạng, loại và thuật toán được chấp nhận.
- Chữ ký proof hợp lệ, không đưa khóa riêng trong dữ liệu công khai.
- Phương thức và URI tương ứng với yêu cầu hiện tại theo quy tắc chuẩn hóa phù hợp.
- Thời gian và nonce nếu được yêu cầu đáp ứng chính sách.
- Trạng thái chống replay xử lý đúng việc dùng lại proof.
- Khóa của proof khớp ràng buộc của token và proof gắn với đúng access token.

Danh sách trên là các nhóm cần triển khai và kiểm chứng, không thay thế thuật toán kiểm tra đầy đủ của chuẩn. Nên sử dụng thành phần đã hỗ trợ DPoP thay vì tự ghép vài thao tác giải mã JWT.

### 5.3. Introspection không tự làm thay phần kiểm tra proof tại API

Ngay cả khi API dùng introspection để lấy trạng thái token, vẫn phải biết thành phần nào kiểm tra proof của yêu cầu đến API và ràng buộc bên gửi. Đừng suy ra rằng “token active” đồng nghĩa người đang trình token đã chứng minh khóa.

Nếu gateway thực hiện kiểm tra thay API, phải bảo vệ đường nội bộ, ngăn truy cập vòng qua gateway và truyền ngữ cảnh bằng một hợp đồng tin cậy rõ ràng. Không chỉ thêm một header tự khai báo rằng DPoP đã đạt.

## 6. URL, reverse proxy và HTTP method

DPoP ràng buộc proof với ngữ cảnh yêu cầu nên các khác biệt URL có thể tạo lỗi:

```text
Client ký cho:
  https://api.example.test/inventory/summary

Backend tự nhìn thấy:
  http://internal-service:8080/inventory/summary
```

Nếu thành phần xác minh dùng sai URL cần so sánh, proof hợp lệ từ client có thể bị từ chối. Ngược lại, tin header chuyển tiếp từ nguồn không được kiểm soát có thể làm suy yếu việc xác minh.

Cần chốt nơi kiểm tra, cách xác định URL công khai, proxy nào được tin cậy và quy tắc chuẩn hóa. Kiểm tra đường đi thật qua TLS termination, ingress và gateway, không chỉ gọi trực tiếp dịch vụ nội bộ.

Không xử lý lỗi bằng cách bỏ kiểm tra URI hoặc phương thức. Đặc biệt, việc dùng proof của một endpoint cho endpoint khác phải bị chặn theo thiết kế.

Client phải tạo proof mới cho lần gửi phù hợp. Khi có redirect hoặc retry, thư viện cần hiểu endpoint đích và yêu cầu hiện tại; không tái sử dụng nguyên proof như một header tĩnh.

## 7. Chống replay trong hệ thống nhiều node

### 7.1. Một proof có chữ ký hợp lệ vẫn có thể bị phát lại

Chữ ký chứng minh dữ liệu được ký bởi khóa tương ứng; nó không tự chứng minh proof chưa từng được dùng. Cần kết hợp định danh proof, thời gian, nonce khi áp dụng và cơ chế phát hiện lặp phù hợp.

Trong cụm nhiều node, phải kiểm tra điều gì xảy ra khi cùng proof đến hai node khác nhau. Một cơ chế chỉ nhớ trạng thái trong bộ nhớ riêng từng node có thể không đạt mục tiêu chống replay của toàn dịch vụ nếu không có thiết kế bổ sung tương ứng.

Các quyết định vận hành gồm:

- Phạm vi khóa tra cứu trạng thái chống replay.
- Thời gian giữ trạng thái so với cửa sổ chấp nhận proof.
- Tính nhất quán giữa các node và vùng triển khai.
- Hành vi khi kho trạng thái lỗi hoặc đầy.
- Giới hạn để dữ liệu chống replay không bị dùng gây cạn tài nguyên.

Không mặc định Keycloak quản lý trạng thái chống replay cho API độc lập. Keycloak bảo vệ những yêu cầu mà nó xử lý; API hoặc gateway cần bảo vệ yêu cầu tài nguyên của chính mình.

### 7.2. Đồng hồ phải được vận hành

Nếu đồng hồ client hoặc máy chủ sai, proof có thể bị coi là quá cũ hoặc nằm trong tương lai. Dung sai quá rộng có thể mở thêm cơ hội dùng lại; dung sai quá hẹp có thể gây lỗi cho client hợp lệ.

Chọn cửa sổ theo chuẩn và chính sách, vận hành đồng bộ thời gian và theo dõi lỗi thời gian riêng. Không sửa hàng loạt lỗi bằng cách vô hiệu hóa kiểm tra thời điểm.

## 8. Nonce, retry và thao tác không được thực hiện hai lần

Máy chủ có thể yêu cầu nonce để tăng ràng buộc về độ mới của proof. Client cần đọc cơ chế challenge, tạo proof mới với nonce thích hợp và xử lý lại theo giao thức được hỗ trợ.

Không coi nonce DPoP là cùng giá trị với `nonce` của một yêu cầu OIDC hoặc `state` bảo vệ luồng trình duyệt. Chúng có mục đích và phạm vi khác nhau. Nonce từ authorization server cũng không mặc nhiên dùng thay nonce của resource server.

Chính sách chấp nhận nonce có thể khác nhau giữa các thành phần; không tự giả định mỗi nonce luôn dùng một lần hoặc sống vô thời hạn. Kiểm chứng vòng đời thực tế và giới hạn retry để tránh vòng lặp.

Với thao tác có tác động như tạo đơn hoặc chuyển tiền, retry HTTP cần phối hợp cơ chế chống thực hiện lặp ở lớp nghiệp vụ. Proof mới cho lần gửi lại không có nghĩa một yêu cầu đã được xử lý trước đó nên được thực hiện lần nữa.

## 9. Quản lý khóa theo vòng đời ứng dụng

### 9.1. Bảo vệ khóa riêng

Tùy nền tảng, có thể dùng cơ chế lưu khóa của hệ điều hành, thiết bị hoặc khả năng khóa không cho xuất. Mục tiêu là giảm khả năng lấy khóa và giới hạn nơi có thể sử dụng nó.

Tuy nhiên, khóa không cho xuất không bảo đảm mã độc trong cùng ngữ cảnh không thể yêu cầu ký. DPoP giảm một số dạng sử dụng lại token; nó không loại bỏ nhu cầu chống XSS, bảo vệ thiết bị, thư viện và quyền chạy mã.

Không đặt khóa riêng DPoP trong cùng log, tệp cấu hình chia sẻ hoặc kho artifact với token. Nếu cả token và khả năng ký cùng bị chiếm, ràng buộc không còn tạo ra lớp bảo vệ như dự kiến.

### 9.2. Mất hoặc thay khóa

Nếu client mất khóa riêng, token đã ràng buộc với khóa đó có thể không còn dùng được. Kế hoạch cần xác định khi nào đăng nhập lại, cấp token mới hoặc thực hiện quy trình khôi phục được hỗ trợ.

Không biến mất khóa thành một lý do để API chấp nhận token dưới dạng Bearer. Đó là hạ mức bảo vệ đúng lúc điều kiện chứng minh sở hữu không còn đáp ứng.

Khi luân chuyển khóa, kiểm tra token/refresh token đang gắn với khóa nào, thời gian chuyển tiếp và cách kết thúc trạng thái cũ. Không giả định có thể đổi sang một khóa mới trong bất kỳ yêu cầu refresh nào mà không theo cơ chế hỗ trợ.

### 9.3. Refresh token cần kiểm tra theo loại client và hồ sơ

Không suy ra mọi refresh token đều có cùng kiểu ràng buộc trong mọi cấu hình. Đặt câu hỏi cụ thể: loại client nào, tùy chọn nào, refresh yêu cầu proof của khóa nào và điều gì xảy ra nếu không gửi hoặc gửi sai khóa?

Có thể tồn tại cấu hình tập trung vào bảo vệ refresh token nhưng access token vẫn được sử dụng theo mô hình Bearer. Khi đó, không được mô tả API là đã có sender-constrained access token chỉ vì một phần luồng dùng DPoP.

## 10. API gọi tiếp API và token exchange

Một token ràng buộc với khóa của ứng dụng ban đầu có thể được API đầu tiên xác minh, nhưng API đó không có khóa riêng của ứng dụng để tạo proof mới cho một API khác.

Đây là ràng buộc quan trọng trong thiết kế chuỗi dịch vụ. Không chia sẻ khóa riêng của client xuống mọi backend để tiếp tục truyền token.

Nếu cần gọi tiếp, hãy chọn mô hình ủy quyền được hỗ trợ và có giới hạn: token exchange với điều kiện phù hợp, danh tính dịch vụ riêng cho tác vụ đúng bản chất hoặc một hồ sơ delegation rõ ràng. Phải phân biệt hành động thay mặt người dùng với hành động do dịch vụ tự thực hiện.

Tài liệu DPoP của Keycloak đặt điều kiện riêng cho Standard Token Exchange với subject token được ràng buộc, bao gồm quan hệ client và proof khớp khóa. Không mặc định một backend bất kỳ được đổi token DPoP nhận từ client khác. [DPoP với Standard Token Exchange](https://www.keycloak.org/securing-apps/dpop).

## 11. Những điều DPoP không thay thế

| Kiểm soát | Vì sao vẫn cần? |
|---|---|
| TLS | Bảo vệ truyền tải và ngữ cảnh máy chủ; DPoP không thay kênh bảo mật |
| PKCE và bảo vệ luồng OIDC | Bảo vệ các giai đoạn và ràng buộc riêng của authorization code flow |
| Client authentication khi được yêu cầu | Chứng minh danh tính client theo hợp đồng; proof sở hữu khóa không tự thay mọi phương thức |
| Kiểm tra issuer/audience | Xác định nguồn tin cậy và đích sử dụng token |
| Phân quyền tài nguyên | Token đúng khóa chưa cho phép mọi thao tác hoặc tenant |
| Bảo vệ trình duyệt/thiết bị | Mã độc có thể dùng khả năng ký hoặc thao tác trong phiên hợp lệ |
| Không ghi token/khóa | Giảm bề mặt lộ dữ liệu và phục vụ mô hình phòng vệ nhiều lớp |
| Chống thực hiện lặp nghiệp vụ | Một proof mới không tự chứng minh thao tác nghiệp vụ chưa diễn ra |

DPoP cũng không tự biến một client thành confidential client. Loại client và khả năng giữ bí mật vẫn phải được phân tích theo nền tảng triển khai.

## 12. Ma trận kiểm thử tối thiểu

| Ca | Tình huống | Kỳ vọng theo hồ sơ yêu cầu DPoP |
|---|---|---|
| D01 | Luồng hợp lệ với token và proof đúng | Truy cập đúng quyền thành công |
| D02 | Chỉ có bound token, thiếu proof | Từ chối |
| D03 | Proof ký bằng khóa khác | Từ chối |
| D04 | Proof hỏng chữ ký hoặc thuật toán không được phép | Từ chối |
| D05 | Method hoặc URI không phù hợp | Từ chối |
| D06 | Proof quá cũ hoặc ngoài cửa sổ cho phép | Từ chối theo chính sách |
| D07 | Phát lại cùng proof, gồm gửi đến node khác | Bị xử lý đúng cơ chế chống replay đã đặt |
| D08 | Proof gắn với access token khác | Từ chối |
| D09 | Nonce thiếu/sai/hết điều kiện chấp nhận | Challenge hoặc từ chối theo giao thức; không hạ xuống Bearer |
| D10 | Bound token được trình như Bearer | Không bỏ qua ràng buộc |
| D11 | Token/proof đúng nhưng sai audience hoặc quyền | Từ chối |
| D12 | Đúng quyền chung nhưng sai tenant/tài nguyên | Từ chối |
| D13 | Refresh bằng khóa đúng, sai và không có proof | Hành vi khớp chính xác cấu hình refresh |
| D14 | Mất khóa hoặc đổi khóa | Có đường phục hồi phù hợp, không bypass |
| D15 | Đi qua proxy, TLS termination và URL công khai | Xác minh URI đúng, không tin header giả |
| D16 | Kho chống replay hoặc đồng hồ gặp lỗi | Cảnh báo và hành vi theo chính sách đã thiết kế |
| D17 | Retry thao tác có tác động | Không thực hiện nghiệp vụ lặp ngoài chủ đích |

Các ca phải được chạy trên đúng phiên bản client, Keycloak và resource server. Một bài kiểm tra token endpoint đạt không chứng minh API đã kiểm tra DPoP.

## 13. Triển khai theo giai đoạn và quan sát an toàn

Một lộ trình có thể gồm:

1. Lập ma trận hỗ trợ và chốt hồ sơ bắt buộc.
2. Thử nghiệm trên client/API đại diện, gồm trường hợp từ chối.
3. Kiểm tra URL, nonce, replay và refresh qua topology thực tế.
4. Chuẩn bị quản lý khóa, hỗ trợ mất khóa và telemetry.
5. Chuyển một nhóm client có kiểm soát; theo dõi lỗi theo bước.
6. Bật yêu cầu bắt buộc tại những ranh giới đã sẵn sàng.
7. Loại bỏ đường chuyển tiếp cho phép hạ mức khi hết thời hạn.

Không bật tùy chọn rồi mặc định tất cả client đã chuyển đổi. Trong giai đoạn chồng lấp, phải biết endpoint hoặc client nào còn nhận Bearer và vì sao.

Telemetry nên ghi loại lỗi chuẩn hóa như proof thiếu, khóa không khớp, URI/method sai, quá hạn hoặc replay theo khả năng thành phần. Ghi phiên bản, client, realm và correlation ID độc lập phù hợp; không ghi access token, proof JWT, cookie hoặc khóa riêng.

Proof không phải credential có vòng đời giống access token, nhưng vẫn là dữ liệu giao thức nhạy cảm và có thể hỗ trợ replay trong cửa sổ chấp nhận. Tránh ghi nguyên proof chỉ để chẩn đoán.

## 14. Tiêu chí quyết định sẵn sàng

- Phiên bản và hồ sơ hỗ trợ được ghi rõ cho mọi thành phần.
- Token và proof được kiểm tra liên kết tại tài nguyên được bảo vệ.
- Không có đường chấp nhận bound token mà bỏ qua bằng chứng sở hữu.
- URI công khai, proxy và đồng hồ được kiểm chứng.
- Chống replay hoạt động trong phạm vi cụm và topology đã cam kết.
- Refresh, mất khóa, luân chuyển và đăng nhập lại có quy trình được thử.
- API vẫn kiểm tra audience, quyền và tenant.
- Log và artifact không chứa token, proof hoặc khóa riêng.
- Các giới hạn như XSS, thiết bị bị chiếm và phần chưa tự động hóa được công khai.

DPoP bổ sung một câu hỏi mà bearer token thông thường không tự trả lời: bên đang trình token có dùng được khóa đã ràng buộc với token không? Câu trả lời chỉ có giá trị khi cả client, Keycloak và resource server thực hiện đúng phần việc của mình trong một hồ sơ đã được kiểm chứng.