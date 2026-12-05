# Chính sách phát hành opaque access token tại Authorization Server

> **Chương:** Authorization Server  
> **Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
> **Mục tiêu:** Hiểu cách **Authorization Server (AS)** quyết định **khi nào được cấp opaque access token, cấp cho ai, dùng ở đâu, làm được gì và có hiệu lực bao lâu**. Từ chính sách phát hành, người học biết thiết kế thông tin để **Resource Server (RS)** xác minh qua introspection, kiểm soát scope/audience, thời hạn, thu hồi, caching và xử lý sự cố một cách nhất quán.

## 1. Chính sách phát hành là gì?

Trong OAuth 2.0, **Authorization Server** là thành phần phát hành access token sau khi xác minh rằng một yêu cầu ủy quyền hoặc cấp token đáp ứng các điều kiện được phép. **Resource Server** là nơi dùng kết quả phát hành đó để quyết định có cho phép request truy cập tài nguyên hay không.

**Chính sách phát hành token (token issuance policy)** là tập hợp quy tắc mà AS sử dụng để trả lời những câu hỏi:

1. **Ai đang xin token?** OAuth Client nào, có được xác thực khi bắt buộc không, có được phép dùng grant này không?
2. **Token đại diện cho ai hoặc điều gì?** Người dùng đã cấp quyền, ứng dụng Client tự hoạt động, hay một chủ thể được ủy quyền khác?
3. **Token được dùng ở đâu?** Resource Server hoặc audience nào được phép nhận token?
4. **Token được làm gì?** Các scope nào thực sự được cấp, có khớp chính sách và quyền của chủ thể không?
5. **Token có hiệu lực bao lâu?** Thời hạn phụ thuộc mức rủi ro, loại Client, grant và loại tài nguyên.
6. **Token được bảo vệ như thế nào?** Độ khó đoán, cách lưu và truyền, token có bị ràng buộc với người gửi không?
7. **Khi nào token mất hiệu lực sớm?** Thu hồi, kết thúc phiên, thay đổi chính sách hoặc chặn Client dẫn đến trạng thái nào?
8. **RS kiểm tra bằng gì?** Metadata và trạng thái nào AS có thể cung cấp qua introspection hoặc nguồn tin cậy tương đương?

Đối với **opaque access token**, chuỗi token chỉ là giá trị mà RS không được tự giải nghĩa. Vì vậy, chính sách cấp token ở AS và cách AS trả lời introspection phải thống nhất: **token được cấp với phạm vi nào thì RS chỉ được xác minh và chấp nhận trong phạm vi ấy**.

**Ví dụ:** Ứng dụng **order-web** được phép gọi **orders-api** để đọc đơn hàng. AS không nên cấp token có scope **payments:execute** hoặc audience **payments-api** chỉ vì Client gửi thêm hai giá trị ấy trong request. Chính sách phát hành phải giới hạn quyền cấp dựa trên bằng chứng đã được xác minh.

## 2. Phân biệt phát hành token với chấp nhận token

Có hai ranh giới cần bảo vệ:

| Bước | Thành phần chịu trách nhiệm chính | Quyết định |
|---|---|---|
| **Phát hành** | Authorization Server | Client/grant có hợp lệ không, audience và scope nào được cấp, thời hạn nào, ràng buộc bảo mật nào? |
| **Sử dụng** | Resource Server | Token có còn hoạt động, có dành cho RS này, đủ scope và có quyền trên tài nguyên đang yêu cầu không? |

AS không thể biết trước mọi đơn hàng mà người dùng sẽ truy cập trong tương lai. Ngược lại, RS không được tự tăng quyền từ metadata token. **Scope và audience hạn chế phạm vi ủy quyền**, còn quyền nghiệp vụ trên từng tài nguyên thường được RS kiểm tra ở thời điểm request.

Ví dụ:

~~~text
AS cấp:
  client_id = order-web
  audience  = orders-api
  scope     = orders:read
  subject   = user-42
  expires   = sau 15 phút

RS nhận GET /orders/ord_123:
  - Xác minh token qua introspection/cache tin cậy
  - Kiểm tra audience = orders-api
  - Kiểm tra scope chứa orders:read
  - Kiểm tra user-42 có quyền đọc ord_123
~~~

Ngay cả khi token được AS cấp đúng quy trình, **Resource API vẫn có thể phải từ chối** nếu đơn hàng không thuộc phạm vi của user-42. Việc cấp token không thay thế phân quyền đối tượng ở RS.

## 3. Dữ liệu đầu vào của quyết định phát hành

AS nên xây dựng chính sách từ các nguồn thông tin được tin cậy thay vì chỉ tin giá trị Client tự khai.

| Dữ liệu | Nguồn xác minh | Công dụng |
|---|---|---|
| **client_id** và trạng thái Client | Client registry của AS | Xác định Client có đăng ký, đang hoạt động và được phép dùng grant không |
| **Phương thức xác thực Client** | Cấu hình AS và bằng chứng xác thực | Bảo đảm Client phải xác thực theo loại và policy đã đăng ký |
| **grant_type** | Yêu cầu token, đối chiếu cấu hình Client | Xác định luồng được phép và chủ thể liên quan |
| **Authorization grant/code/refresh token** | Trạng thái AS và kiểm tra ràng buộc | Chứng minh quyền cấp token hoặc gia hạn |
| **Chủ thể (subject)** | Phiên xác thực, authorization grant hoặc identity đã xác minh | Xác định ai/điều gì được đại diện trong token |
| **Consent/ủy quyền** | Trạng thái cho phép được AS quản lý | Xác định những quyền thực sự đã được phê duyệt khi cần |
| **Requested scope** | Tham số do Client đề nghị | Là đầu vào để giới hạn, không phải quyền mặc định được cấp |
| **Requested resource/audience** | Tham số do Client đề nghị, registry RS và policy | Chọn API đích được phép sử dụng token |
| **Rủi ro và policy** | Cấu hình và dữ liệu bảo mật tin cậy | Chọn TTL, điều kiện bổ sung, scope/audience tối đa |
| **Token binding** | Bằng chứng mTLS/DPoP khi sử dụng | Ràng buộc access token với khóa hoặc chứng thư của người gửi |

Một request hợp cú pháp chưa đủ để được chấp nhận. Ví dụ, Client đề nghị **orders:write** nhưng chỉ được phép **orders:read**: AS có thể từ chối hoặc chỉ cấp tập scope nhỏ hơn theo chính sách và giao thức. Nếu phạm vi được cấp khác phạm vi đã đề nghị, phản hồi cần phản ánh chính xác phạm vi thực được cấp.

## 4. Chính sách theo loại OAuth Client và grant

Không nên áp dụng một quy tắc phát hành duy nhất cho mọi Client. Bối cảnh bảo mật thay đổi theo khả năng bảo vệ bí mật của Client và cách grant được lấy.

### 4.1. Authorization Code với PKCE

Một ứng dụng web/mobile dùng **authorization code** thường cần AS xác thực người dùng, xử lý ủy quyền và sau đó cấp token dựa trên authorization code hợp lệ.

Các kiểm tra điển hình:

- **Client hợp lệ:** client_id tồn tại, đang hoạt động, được đăng ký sử dụng authorization code.
- **Redirect URI:** request và quá trình đổi code tuân thủ ràng buộc redirect URI đã đăng ký và được xác minh.
- **PKCE:** AS kiểm tra **code_verifier** tương ứng **code_challenge** của authorization request; áp chính sách bảo vệ chống đánh cắp code theo khuyến nghị bảo mật hiện hành.
- **Authorization code:** chưa hết hạn, chưa dùng, gắn đúng Client và các thông tin ràng buộc cần thiết.
- **Chủ thể và consent:** trạng thái xác thực và quyền được cấp hợp lệ; nếu cần consent, quyền phải được người dùng hoặc tổ chức cho phép.
- **Audience và scope:** không mở rộng ra ngoài phạm vi đã ủy quyền.
- **Thời hạn:** phù hợp Client, tài nguyên và mức nhạy cảm.

**Authorization code** là chứng từ đổi token; nó không phải access token để gọi Resource API. Khi cấp access token từ code, AS không được dùng scope hoặc audience tùy ý ở lần đổi code nếu chúng vượt quyền đã được chấp thuận.

### 4.2. Client Credentials

Trong **client_credentials**, Client dùng danh tính của chính mình để xin access token, thường phục vụ giao tiếp máy với máy.

~~~text
service-reporting → AS → opaque access token → orders-api
~~~

Ở đây, token đại diện cho **quyền của Client/service**, không nhất thiết có một người dùng đăng nhập. AS cần:

- Chỉ cho phép Client đã đăng ký sử dụng client_credentials, với xác thực Client phù hợp.
- Giới hạn scope theo **quyền của service**, ví dụ **orders:read:aggregate**, không lấy vai trò của người dùng không tồn tại.
- Giới hạn audience, tenant hoặc tập dữ liệu mà service được phép xử lý.
- Đặt TTL phù hợp; không mặc nhiên cấp refresh token. Client thường có thể xin token mới bằng thông tin xác thực của mình khi cần.

Đặc biệt, **không giả định mọi opaque access token đều có sub là user ID**. Metadata có thể chứa client_id như danh tính phù hợp; cách thể hiện subject phụ thuộc AS và hợp đồng với RS.

### 4.3. Refresh Token Grant

Khi Client dùng **refresh token** hợp lệ để xin access token mới, AS phải xác minh:

1. Refresh token thuộc Client phù hợp, còn hiệu lực và được phép sử dụng.
2. Những ràng buộc với grant ban đầu (scope, resource/audience, subject và điều kiện áp dụng) vẫn được duy trì.
3. Trạng thái Client, ủy quyền, người dùng hoặc chính sách hiện tại không cấm cấp lại.
4. Scope được cấp mới **không vượt quyền ban đầu**, đồng thời tuân thủ ràng buộc của grant và chính sách hiện tại.
5. Nếu có refresh token rotation hoặc token ràng buộc người gửi, cơ chế tương ứng được thực thi.

**Access token mới là token mới**, với giá trị, thời hạn và trạng thái độc lập. AS không “sửa số giây sống” của access token cũ tại Client.

### 4.4. Grant mở rộng và token exchange

Một số AS còn hỗ trợ device authorization grant, token exchange hoặc các grant mở rộng khác. **Chỉ nên bật grant đã được thiết kế và cho phép rõ ràng** cho từng Client.

Với token exchange theo [RFC 8693](https://www.rfc-editor.org/rfc/rfc8693), AS phải kiểm soát **ai được đổi token của ai**, đối tượng đích, quyền được chuyển và nguy cơ mở rộng quyền qua các chuỗi gọi dịch vụ. Không được xem token đầu vào hợp lệ là quyền đương nhiên để phát hành token cho mọi audience.

### 4.5. Bảng policy minh họa

| Client | Grant được phép | Audience tối đa | Scope tối đa | TTL access token minh họa |
|---|---|---|---|---|
| **order-web** | authorization_code, refresh_token khi được cấp | **orders-api** | orders:read, orders:write | 15 phút |
| **order-mobile** | authorization_code với PKCE, refresh_token khi được cấp | **orders-api** | orders:read, orders:write | 10 phút |
| **reporting-service** | client_credentials | **reporting-api**, **orders-api** theo policy | orders:read:aggregate | 5 phút |
| **payment-worker** | client_credentials | **payments-api** | payments:execute | 2 phút |

Các TTL trên chỉ là **ví dụ thiết kế**, không phải giá trị OAuth bắt buộc. Mức nhạy cảm, phương thức ràng buộc token, tải hệ thống và khả năng xin token mới quyết định con số thực tế.

## 5. Chính sách audience: token được phép dùng ở đâu?

**Audience** xác định Resource Server hoặc tài nguyên dự kiến nhận token. Một opaque token do AS cấp cho **orders-api** không nên được chấp nhận bởi **payments-api** nếu không có quyền và audience tương ứng.

Ví dụ Client gửi một yêu cầu cấp token theo Client Credentials, dùng tham số **resource** kiểu Resource Indicators theo [RFC 8707](https://www.rfc-editor.org/rfc/rfc8707):

~~~http
POST /oauth/token HTTP/1.1
Host: auth.example.vn
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <registered-client-credentials>

grant_type=client_credentials&scope=orders%3Aread&resource=https%3A%2F%2Fapi.example.vn%2Forders
~~~

AS cần xác định resource URI này có thuộc tập giá trị được cho phép, ánh xạ tới RS nào và Client có quyền xin token sử dụng tại RS đó hay không. Cụ thể:

- **Không tin tham số resource tùy ý:** kiểm tra bằng danh mục RS/audience đã đăng ký và policy.
- **Không cấp audience vượt yêu cầu được ủy quyền:** nếu Client chỉ được phép orders-api thì từ chối yêu cầu tới payments-api.
- **Không tự nhân audience để “tiện dùng nhiều nơi”:** token đa audience mở rộng phạm vi sử dụng và rủi ro bị lộ.
- **Nếu Client không chỉ rõ resource:** chọn audience mặc định **an toàn, đã đăng ký** hoặc yêu cầu Client chỉ rõ; không mặc nhiên cấp token dùng toàn hệ thống.
- **Ở lời gọi liên dịch vụ:** cân nhắc token audience riêng, client credentials hoặc token exchange theo thiết kế, thay vì dùng lại token sai đối tượng.

Một sơ đồ minh họa:

~~~mermaid
flowchart LR
    C["Client xin token cho orders-api"] --> A["Authorization Server"]
    A --> P{"Audience được phép?"}
    P -->|"Có"| T["Opaque token: aud = orders-api"]
    P -->|"Không"| X["Từ chối yêu cầu"]
    T --> O["orders-api: có thể xác minh"]
    T -.-> Y["payments-api: phải từ chối vì sai audience"]
~~~

Không phải phản hồi introspection nào cũng trả trường **aud**. Theo RFC 7662, đây là metadata tùy chọn. Nếu RS cần audience để bảo vệ API, AS và RS phải **thỏa thuận một cơ chế tin cậy**: ví dụ AS trả aud nhất quán hoặc chỉ đánh dấu active cho RS đã xác thực khi token dành cho RS đó. Thiếu cả aud và ràng buộc tương đương thì RS không được tự cho phép token.

## 6. Chính sách scope: token được phép làm gì?

**Scope** là cách giới hạn quyền OAuth theo loại hành động hoặc miền truy cập. AS phải cấp scope dựa trên phép giao hoặc phép giới hạn tương đương giữa:

- **Scope Client đề nghị.**
- **Scope Client được đăng ký và phép sử dụng grant.**
- **Scope chủ thể đã ủy quyền hoặc có quyền cấp**, khi phù hợp.
- **Scope RS/audience đích chấp nhận.**
- **Scope policy tổ chức và các ràng buộc rủi ro hiện hành.**

Một mô hình khái niệm:

~~~text
granted_scopes ⊆ requested_scopes
granted_scopes ⊆ client_allowed_scopes
granted_scopes ⊆ resource_allowed_scopes
granted_scopes ⊆ authorized_subject_scopes  (nếu grant dựa trên người dùng)
~~~

Với một số luồng, hệ thống có thể có scope mặc định đã thỏa thuận khi request bỏ trống scope. Những scope mặc định ấy **vẫn phải nằm trong quyền cho phép và được thông báo đúng theo giao thức**; không được dùng cơ chế mặc định để cấp quyền quá rộng.

### 6.1. Ví dụ không mở rộng quyền

Giả sử:

~~~text
Client order-web được phép tối đa:
  orders:read
  orders:write

Người dùng đã phê duyệt:
  orders:read

Client yêu cầu:
  orders:read orders:write payments:execute
~~~

AS không được cấp **orders:write** vượt ủy quyền của người dùng hoặc **payments:execute** vượt quyền Client/RS. Tùy chính sách, AS có thể từ chối toàn bộ request hoặc chỉ cấp một tập scope hợp lệ như **orders:read**. Nếu phạm vi thực được cấp khác phạm vi Client đề nghị, phản hồi phải cho Client biết phạm vi được cấp theo quy tắc OAuth tương ứng.

### 6.2. Scope không phải quyền trên mọi bản ghi

Nếu AS cấp **orders:read**, RS vẫn phải kiểm tra **user-42** hoặc service Client có được xem **order-123** hay không. AS không nên sao chép toàn bộ danh sách hàng triệu ID đơn hàng vào token. Các quyền biến động và phụ thuộc tài nguyên cụ thể nên được kiểm tra tại RS hoặc bởi dịch vụ policy được tin cậy khi xử lý request.

Với hệ thống nhiều tenant, chính sách phát hành có thể lưu **tenant được phép** trong trạng thái token. Tuy vậy, RS vẫn phải ràng buộc truy vấn dữ liệu và quyền theo tenant hiện tại, tránh chỉ tin tenant ID do Client gửi trong URL/body.

### 6.3. Cần tránh scope quá rộng và scope không liên quan

Không nên phát hành token có quyền **admin**, **all** hoặc **\*** chỉ vì hệ thống đang phát triển nhanh. Scope nên có tên rõ nghĩa, áp dụng nguyên tắc ít quyền nhất; AS không cấp scope không thuộc tập được khai báo; RS không kiểm tra scope bằng so khớp chuỗi con dễ sai.

Ví dụ **orders:read:any** không tự động bằng **orders:read** nếu hệ thống chưa định nghĩa chính sách kế thừa tường minh. AS và RS phải có cùng cách hiểu về phạm vi.

## 7. Chính sách thời hạn: token sống bao lâu?

### 7.1. Cần quản lý mốc hết hạn ở AS

Một opaque access token thường có trạng thái server-side chứa thời điểm cấp và hết hạn:

~~~json
{
  "issued_at": "2030-01-01T09:00:00Z",
  "expires_at": "2030-01-01T09:15:00Z",
  "status": "active"
}
~~~

Đây là bản ghi nội bộ minh họa, **không phải** schema OAuth bắt buộc. AS phải dùng nguồn thời gian đáng tin cậy, thống nhất cách xác định hết hạn và không cho phép Client tự kéo dài TTL.

Phản hồi token endpoint có thể có:

~~~json
{
  "access_token": "Tr8p4GqV2nY6mX0sH9k3",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders:read"
}
~~~

**expires_in = 900** nghĩa là AS thông báo token có thời hạn khoảng 900 giây khi cấp, nếu không bị vô hiệu hóa sớm. Client có thể dựa vào đó để xin token mới trước hạn; Resource Server vẫn phải tin trạng thái AS qua introspection, không dựa vào giá trị Client khai báo.

### 7.2. Đặt TTL theo mức rủi ro và khả năng vận hành

Các yếu tố tác động:

| Yếu tố | Câu hỏi thiết kế |
|---|---|
| **Độ nhạy cảm API** | Token bị lộ có thể dẫn tới hậu quả gì? |
| **Đối tượng sử dụng** | Public Client, backend confidential Client hay thiết bị khó bảo vệ? |
| **Grant và danh tính** | User-delegated hay machine-to-machine? |
| **Bảo vệ token** | Bearer thuần hay sender-constrained token? |
| **Audience/scope** | Token có quyền hẹp hay rất rộng? |
| **Thu hồi và caching** | Bao lâu RS mới biết token bị vô hiệu hóa? |
| **Khả năng cấp lại** | Client có thể lấy token mới an toàn và sẵn sàng không? |
| **SLO và mạng** | Token ngắn có làm AS bị quá tải do cấp lại quá thường xuyên không? |

**Token ngắn hạn** giảm cửa sổ lạm dụng nếu token bị chiếm đoạt, nhưng có thể tăng tần suất cấp mới. **Token dài hạn** giúp Client ít phải xin lại, nhưng kéo dài nguy cơ khi token bị lộ hoặc quyền thay đổi. Không tồn tại một TTL duy nhất phù hợp mọi hệ thống.

Ví dụ hệ thống có thể chọn token **5 phút** cho thao tác thanh toán nhạy cảm, **15 phút** cho đọc đơn hàng, với điều kiện Client và hạ tầng AS đủ khả năng xử lý. Đây là lựa chọn minh họa cần đo, không phải giá trị do chuẩn OAuth áp đặt.

### 7.3. Đồng hồ và mốc thời gian

**exp** trong phản hồi introspection, nếu có, thường là **NumericDate** theo số giây Unix epoch. Ví dụ:

~~~json
{
  "active": true,
  "aud": ["orders-api"],
  "scope": "orders:read",
  "exp": 1893456000
}
~~~

Một hệ thống kiểm tra thời hạn có thể dùng chính sách **now >= exp → token hết hạn**. Cần tính đến đồng bộ đồng hồ và biên sai số có kiểm soát; không sử dụng biên quá lớn để gia hạn token ngoài ý đồ phát hành.

Nếu introspection không trả **exp**, RS phải có chính sách tin cậy tương đương về **active** và thời gian cache. Không được suy rằng token sống mãi vì trường exp vắng mặt.

## 8. Phát hành giá trị opaque token an toàn

### 8.1. Giá trị token cần không thể dự đoán

Đối với opaque reference token, giá trị đại diện quyền truy cập phải đủ khó đoán để kẻ tấn công không thể suy từ thời gian, ID người dùng hay số thứ tự.

**Nên dùng bộ sinh số ngẫu nhiên an toàn về mật mã (CSPRNG)** và entropy phù hợp với mức rủi ro, thường cân nhắc ít nhất khoảng **128 bit** đối với reference token ngẫu nhiên; nhiều hệ thống chọn **256 bit** để có biên an toàn cao hơn. Độ khó đoán đến từ entropy thực tế, không phải vì chuỗi “trông dài”.

Ví dụ một giá trị token ngẫu nhiên 256 bit được biểu diễn bằng Base64url thường có khoảng **43 ký tự** nếu bỏ dấu padding. Tuy nhiên, không có yêu cầu rằng **mọi opaque token phải dài 43 ký tự**; định dạng và cách biểu diễn được AS quyết định.

**Không** dùng:

- Tăng dần ID như **token-1001**, **token-1002**.
- ID người dùng hoặc timestamp ghép lại.
- Chuỗi sinh bằng bộ random không phù hợp mật mã.
- Giá trị dễ suy ra từ access token trước đó.
- Token có cùng giá trị lặp lại cho nhiều bản ghi chưa được chủ ý kiểm soát.

### 8.2. Token là bearer credential, không phải mã định danh vô hại

Một opaque token có thể không có claims đọc được nhưng nếu dùng theo mô hình **Bearer**, bất kỳ ai giữ token hợp lệ có thể thử gọi API trong phạm vi của nó. Vì vậy:

- Không đưa access token vào URL hoặc ghi nguyên văn vào log.
- Truyền token qua TLS giữa Client và RS, cũng như khi RS gọi introspection tới AS.
- Tránh đưa token vào telemetry, báo cáo lỗi, trace không được bảo vệ.
- Bảo vệ đầu ra token endpoint khỏi cache không mong muốn; áp header cache phù hợp khi trả token.
- Rate limit và giám sát token endpoint, introspection, các hành vi thử token và dấu hiệu lạm dụng.

### 8.3. Nơi lưu trạng thái token

Một AS dùng reference token có thể lưu bản ghi:

~~~yaml
token_record:
  token_lookup_key: "<protected-lookup-value>"
  client_id: "order-web"
  subject: "user-42"
  issuer: "https://auth.example.vn"
  audiences: ["orders-api"]
  scopes: ["orders:read"]
  issued_at: "2030-01-01T09:00:00Z"
  expires_at: "2030-01-01T09:15:00Z"
  status: "active"
  grant_id: "<authorization-grant-reference>"
  policy_version: "orders-2027-01"
~~~

Đây là schema minh họa, không phải định dạng lưu trữ do RFC quy định. Trong triển khai thực tế, có thể **lưu khóa tra cứu băm hoặc HMAC của token** thay vì giữ nguyên bearer token trong cơ sở dữ liệu; cách lựa chọn phụ thuộc mô hình tấn công, cách tra cứu và thiết kế kho dữ liệu. Với reference token có entropy cao, mã hóa hoặc HMAC giúp giảm nguy cơ lộ giá trị bearer thực tế khi kho dữ liệu bị đọc trái phép.

Nếu dùng nhiều node AS, việc ghi nhận token, trạng thái và chỉ mục tra cứu phải đủ nhất quán để **token đã trả cho Client có thể được introspect** ngay theo hợp đồng. Cần tránh tình huống AS trả access token thành công nhưng bản ghi trạng thái chưa được lưu bền vững hoặc chưa sẵn sàng tại endpoint introspection.

## 9. Chính sách phát hành và hợp đồng introspection

**Introspection endpoint** theo [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662) giúp RS lấy thông tin cần thiết để quyết định chấp nhận token. Đối với opaque token, đây là thành phần quan trọng của kiến trúc.

Một request minh họa từ **orders-api**:

~~~http
POST /introspect HTTP/1.1
Host: auth.example.vn
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded

token=Tr8p4GqV2nY6mX0sH9k3&token_type_hint=access_token
~~~

AS có thể phản hồi:

~~~json
{
  "active": true,
  "client_id": "order-web",
  "sub": "user-42",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "iss": "https://auth.example.vn",
  "iat": 1893455100,
  "exp": 1893456000,
  "token_type": "Bearer"
}
~~~

Theo RFC 7662, **active** là trường bắt buộc trong phản hồi introspection; **scope, client_id, sub, aud, iss, iat, exp** và các trường khác đều phụ thuộc ngữ cảnh và không phải luôn hiện diện.

**Chính sách phát hành tốt phải trả lời được câu hỏi RS sẽ xác minh bằng gì.** Nếu RS cần scope và audience để bảo vệ endpoint, AS phải đảm bảo hợp đồng introspection hoặc cách ràng buộc tương đương đủ tin cậy.

### 9.1. Không trả metadata cho bất kỳ ai có URL introspection

AS phải kiểm tra **Resource Server có được phép introspect token và nhận những thông tin nào**. Introspection không nên là API công khai cho phép người lạ nhập token rồi đọc subject, quyền hoặc trạng thái.

Các kiểm soát:

1. **Xác thực RS** bằng client authentication, mTLS hoặc phương thức AS hỗ trợ.
2. **Phân quyền RS** theo audience, tenant và phạm vi metadata mà RS cần.
3. **Chỉ trả dữ liệu tối thiểu** phù hợp với quyết định kiểm soát truy cập.
4. **Giới hạn tốc độ, ghi dấu vết an toàn** và phát hiện thử token hàng loạt.
5. **Không tiết lộ lý do cụ thể khi token inactive** nếu điều đó tạo kênh dò thông tin nhạy cảm.

Ví dụ khi token không còn hợp lệ hoặc không được xác nhận là hoạt động trong ngữ cảnh truy vấn:

~~~json
{
  "active": false
}
~~~

**active = false** có thể xuất hiện vì token đã hết hạn, bị thu hồi, không hợp lệ, không được nhận biết hoặc những lý do khác. RS không nên suy nguyên nhân cụ thể nếu AS không công bố theo hợp đồng.

### 9.2. Tính nhất quán giữa phát hành và introspection

Khi AS cấp token audience **orders-api**, introspection phải giúp **orders-api** xác minh đúng phạm vi đó. Nếu **payments-api** không được phép introspect token ấy, AS có thể không công bố metadata hoặc trả trạng thái không hoạt động phù hợp với chính sách. Nếu AS trả metadata đầy đủ cho nhiều RS, mỗi RS bắt buộc tự kiểm tra audience.

**Không được coi active = true là “được dùng ở mọi API”.** Trạng thái đang hoạt động chỉ là một điều kiện; audience, scope, thời hạn và quyền nghiệp vụ vẫn phải được áp dụng.

## 10. Thu hồi và thay đổi quyền tác động thế nào đến token đã cấp?

Chính sách phát hành không kết thúc khi trả token cho Client. AS cần định nghĩa **cách token mất hiệu lực** và thông tin thay đổi đến RS.

Các sự kiện có thể cần vô hiệu hóa token trước hạn:

- Chủ sở hữu rút consent hoặc người dùng đăng xuất trong những trường hợp chính sách quy định.
- Client bị đình chỉ, secret bị lộ hoặc quyền Client bị thu hẹp.
- Quyền người dùng bị rút hoặc tài khoản bị vô hiệu hóa.
- Phiên hoặc grant gắn với token bị hủy.
- Phát hiện token bị lộ hoặc sử dụng bất thường.
- Thao tác bảo mật, ví dụ vô hiệu hóa toàn bộ access token thuộc một grant bị ảnh hưởng.

**Không nên khẳng định mọi sự kiện đăng xuất tự động thu hồi mọi access token ở mọi triển khai.** Điều đó phụ thuộc thiết kế quản lý session/grant và cơ chế revocation của AS. Chính sách phải mô tả rõ sự kiện nào làm thay đổi trạng thái token nào.

### 10.1. Thu hồi khác với hết hạn

- **Hết hạn:** AS xác định token không còn hiệu lực sau **expires_at**.
- **Thu hồi:** AS chuyển token sang không hoạt động **trước** expires_at theo quy tắc được phép.
- **Giảm scope hoặc đổi chính sách:** AS có thể thu hồi rồi yêu cầu cấp token mới, hoặc áp nguồn quyền động; không nên âm thầm cho phép quyền cũ nếu chính sách đã thay đổi.

[RFC 7009](https://www.rfc-editor.org/rfc/rfc7009) quy định token revocation endpoint theo OAuth 2.0, nhưng mỗi AS còn phải thiết kế cách invalidation được phản ánh vào introspection và cache.

### 10.2. Cache có thể làm chậm hiệu lực thu hồi

Giả sử:

~~~text
10:00:00  RS introspect token, nhận active = true.
10:00:00  RS cache kết quả 30 giây.
10:00:05  AS thu hồi token do phát hiện lộ token.
10:00:10  RS vẫn có cache active = true còn hạn.
10:00:30  Cache hết hạn; introspection tiếp theo trả active = false.
~~~

RS có thể chấp nhận token trong phần còn lại của TTL cache nếu chính sách cho phép. Vì vậy, AS và RS phải thỏa thuận **ngân sách độ trễ thu hồi**, thời gian cache tối đa và cơ chế xóa cache chủ động nếu cần.

Một nguyên tắc với kết quả **active = true** khi introspection trả exp:

~~~text
effective_cache_ttl = min(
    resource_server_policy_ttl,
    remaining_time_until_exp
)
~~~

Nên trừ biên an toàn đồng hồ phù hợp; **không cache trạng thái hợp lệ vượt thời hạn token**. Nếu không có exp, AS/RS cần thống nhất TTL và mô hình bảo đảm về thời hạn hiệu lực theo chính sách.

## 11. Chính sách token ràng buộc với người gửi

**Opaque không tự chống replay.** Một access token kiểu bearer có thể bị sử dụng bởi bất kỳ ai lấy được nó trong phạm vi còn hiệu lực. Nếu hệ thống có rủi ro cao, AS có thể phát hành **sender-constrained access token**.

Hai cơ chế tiêu biểu:

- **mTLS certificate-bound access token** theo [RFC 8705](https://www.rfc-editor.org/rfc/rfc8705): access token được ràng buộc với chứng thư Client. RS phải kiểm tra bằng chứng chứng thư tương ứng khi token được sử dụng.
- **DPoP** theo [RFC 9449](https://www.rfc-editor.org/rfc/rfc9449): token gắn với khóa công khai và request có bằng chứng sở hữu khóa theo yêu cầu giao thức. RS kiểm tra DPoP proof, method/URI, tính mới và ràng buộc token.

AS có thể công bố metadata ràng buộc, ví dụ **cnf**, qua hợp đồng introspection phù hợp. **Chỉ đặt cnf trong dữ liệu mà không bắt RS kiểm tra bằng chứng người gửi là chưa đủ để chống replay.**

Chính sách cần xác định Client nào được phép hoặc bắt buộc dùng mTLS/DPoP, RS nào có khả năng xác minh, và điều gì xảy ra khi proof không hợp lệ.

## 12. Chính sách phát hành và khả năng chịu lỗi

### 12.1. Nếu không xác minh được điều kiện cấp token

Nếu không xác thực được Client, authorization code không hợp lệ, refresh token chưa được xác minh, policy store không sẵn sàng hoặc trạng thái consent không đáng tin, AS nên **không phát hành token** cho đến khi có đủ bằng chứng. Đây là nguyên tắc **fail closed** của đường cấp token.

Không tự dùng “quyền mặc định tối đa” khi hệ thống policy gặp lỗi. Chỉ nên có fallback nếu quyền đó được **chứng minh là an toàn** và được mô tả trong chính sách; không thể biến lỗi kiểm tra thành quyết định cấp quyền.

### 12.2. Chống cấp token trùng và lỗi phân tán

Một AS phân tán cần xử lý:

- **Grant/code dùng một lần:** các node phải phối hợp để cùng một code không bị đổi thành nhiều token trái chính sách.
- **Refresh token rotation:** ghi trạng thái cũ/mới nhất quán, phát hiện tái sử dụng theo policy và tránh race condition.
- **Token record:** lưu thành công trước khi trả token, hoặc có cơ chế giao dịch bảo đảm RS kiểm tra được ngay sau phản hồi thành công.
- **Quyết định policy:** phiên bản chính sách được áp dụng nhất quán, tránh hai node có quyền khác nhau.
- **Replica và cache:** xác định mức nhất quán cần thiết để introspection không trả active = false ngay sau khi AS vừa cấp token hợp lệ.
- **Sự cố giữa chừng:** nếu Client timeout sau khi AS đã xử lý token request, Client có thể không biết kết quả; các grant dùng một lần cần cơ chế phục hồi/phản hồi có kiểm soát theo giao thức, không chấp nhận phát lại vô điều kiện.

### 12.3. Giới hạn tốc độ và giám sát

Token endpoint phải có cơ chế chống dò Client credential, thử authorization code, refresh token và phát hành ồ ạt. Có thể áp quota theo Client, tenant, IP/rủi ro và các chính sách vận hành phù hợp.

Theo dõi:

- **Số token cấp thành công/thất bại** theo grant và Client.
- **Tỷ lệ invalid_client, invalid_grant, invalid_scope** và các lỗi yêu cầu resource không được phép.
- **p95/p99 token endpoint latency**, lỗi hạ tầng và tắc nghẽn policy store.
- **Số lượng token active**, phân bố TTL/scope/audience và mức tăng bất thường.
- **Thời gian từ cấp token đến khi introspection có thể xác minh được**.
- **Thời gian từ thu hồi đến khi mọi RS từ chối**, có xét caching.
- **Sự kiện bảo mật** liên quan refresh token rotation và binding proof.

Không ghi access token, refresh token hoặc Client secret vào log. Khi cần liên kết sự kiện, có thể dùng token ID nội bộ hoặc định danh dẫn xuất an toàn cùng request ID được bảo vệ.

## 13. Ví dụ cấu hình chính sách phát hành

Một cấu hình minh họa cho hệ thống đơn hàng và thanh toán:

~~~yaml
authorization_server:
  issuer: "https://auth.example.vn"
  access_token_format: "opaque"
  opaque_token_entropy_bits: 256

  clients:
    order-web:
      type: "public"
      allowed_grants: ["authorization_code", "refresh_token"]
      pkce_required: true
      allowed_resources: ["orders-api"]
      allowed_scopes: ["orders:read", "orders:write"]
      access_token_ttl_seconds: 900

    reporting-service:
      type: "confidential"
      allowed_grants: ["client_credentials"]
      client_authentication: "private_key_jwt"
      allowed_resources: ["orders-api"]
      allowed_scopes: ["orders:read:aggregate"]
      access_token_ttl_seconds: 300

    payment-worker:
      type: "confidential"
      allowed_grants: ["client_credentials"]
      client_authentication: "mtls"
      allowed_resources: ["payments-api"]
      allowed_scopes: ["payments:execute"]
      access_token_ttl_seconds: 120

  resource_servers:
    orders-api:
      audiences: ["orders-api"]
      scopes: ["orders:read", "orders:write", "orders:read:aggregate"]
    payments-api:
      audiences: ["payments-api"]
      scopes: ["payments:execute"]

  introspection:
    require_resource_server_authentication: true
    minimize_response_metadata: true
    enforce_resource_server_authorization: true

  revocation:
    active_state_store_required: true
    rs_cache_revocation_slo_seconds: 30
~~~

**Đây không phải cấu hình chuẩn của framework**. Các giá trị về Client type, grant, authentication và scope chỉ mô tả một policy giả định, phải được kiểm tra với AS và flow thật.

Một số lưu ý:

1. **Public Client** không có khả năng giữ Client secret an toàn như backend confidential Client; nên sử dụng ràng buộc phù hợp, ví dụ PKCE ở authorization code và chính sách refresh an toàn.
2. **Confidential Client** phải được xác thực bằng phương thức được AS hỗ trợ và đã đăng ký.
3. **allowed_resources/allowed_scopes** là **giới hạn tối đa**, không phải lời hứa AS sẽ cấp tất cả quyền đó trong mọi request.
4. **rs_cache_revocation_slo_seconds** là mục tiêu vận hành, đòi hỏi phối hợp cấu hình cache RS và đo độ trễ thực tế; AS không thể tự đảm bảo bằng một dòng cấu hình.
5. **access_token_ttl_seconds** theo từng Client là ví dụ. Triển khai thực tế có thể dùng policy theo **grant + resource + scope + rủi ro + binding**, chứ không chỉ theo Client.

## 14. Quy trình quyết định phát hành bằng mã giả

Mã dưới đây minh họa các nguyên tắc kiểm tra khi phát hành opaque token; tên hàm được đặt nhằm thể hiện ý nghĩa, **không phải một thư viện OAuth có thể chạy trực tiếp**.

~~~python
def issue_opaque_access_token(token_request, security_context, now):
    # 1. Nhận diện Client từ cấu hình và phương thức bảo vệ hợp lệ.
    client = validate_registered_client(token_request, security_context)
    if client is None or not client.active:
        return oauth_error("invalid_client")

    # 2. Grant bắt buộc thuộc danh sách cho phép của Client.
    grant_type = token_request.grant_type
    if grant_type not in client.allowed_grants:
        return oauth_error("unauthorized_client")

    # 3. Xác minh grant theo loại tương ứng.
    # Ví dụ authorization code + PKCE, client_credentials, refresh token.
    grant = validate_grant_and_subject(
        grant_type, token_request, client, security_context, now
    )
    if grant is None:
        return oauth_error("invalid_grant")

    # 4. Kiểm tra resource/audience trong registry và policy Client/grant.
    requested_resource = token_request.resource
    audience = select_authorized_audience(
        requested_resource=requested_resource,
        client=client,
        grant=grant,
        policy=current_issuance_policy(),
    )
    if audience is None:
        return oauth_error("invalid_target")  # Nếu hỗ trợ RFC 8707.

    # 5. Scope thực cấp phải nằm trong các ràng buộc đã được chứng minh.
    requested_scopes = parse_scope_request(token_request.scope)
    granted_scopes = compute_granted_scopes(
        requested_scopes=requested_scopes,
        client=client,
        grant=grant,
        audience=audience,
        policy=current_issuance_policy(),
    )
    if not scope_decision_is_allowed(granted_scopes):
        return oauth_error("invalid_scope")

    # 6. Thời hạn và token binding dựa theo policy đã xác minh.
    ttl = calculate_ttl_seconds(
        client=client,
        grant=grant,
        audience=audience,
        scopes=granted_scopes,
        risk_context=security_context,
    )
    if ttl <= 0:
        return oauth_error("invalid_grant")

    binding = verified_sender_constraint_if_required(
        client, grant, security_context
    )
    if sender_constraint_required(client) and binding is None:
        return oauth_error("invalid_grant")

    # 7. Sinh opaque token khó đoán bằng CSPRNG.
    raw_token = cryptographically_secure_random_token(entropy_bits=256)
    lookup_key = protect_token_for_lookup(raw_token)

    # 8. Lưu trạng thái atomically trước khi trả token ra ngoài.
    record = {
        "lookup_key": lookup_key,
        "client_id": client.id,
        "subject": grant.subject_if_any,
        "issuer": trusted_issuer(),
        "audience": audience,
        "scopes": granted_scopes,
        "issued_at": now,
        "expires_at": now + ttl,
        "status": "active",
        "grant_reference": grant.reference,
        "sender_constraint": binding,
        "policy_version": current_policy_version(),
    }
    persist_token_record_atomically(record)

    # 9. Trả đúng metadata được cấp; không log raw_token.
    return oauth_success(
        access_token=raw_token,
        token_type="Bearer",  # Giả định token không yêu cầu loại khác.
        expires_in=ttl,
        scope=format_scopes(granted_scopes),
        cache_control="no-store",
        pragma="no-cache",
    )
~~~

**Những điểm mã giả đã giản lược:**

- Xử lý từng grant có nhiều yêu cầu giao thức khác nhau. Không tự triển khai OAuth bằng đoạn mã này.
- **invalid_target** thuộc cơ chế resource indicators khi được hỗ trợ; các lỗi OAuth khác phải tuân chuẩn và thông tin hợp đồng AS tương ứng.
- Một số grant có thể không có subject là người dùng; không giả lập user ID.
- Phát hành sender-constrained access token đòi hỏi phối hợp cụ thể với mTLS hoặc DPoP và yêu cầu xác minh tại RS; không thể hoàn tất bằng cách chỉ gắn metadata.
- Luân chuyển refresh token, quản lý consent, lưu trữ giao dịch và chống replay không được thể hiện hết trong ví dụ.
- **token_type = Bearer** minh họa cách dùng phổ biến. Việc token bị ràng buộc người gửi không làm mất nghĩa vụ kiểm tra bằng chứng tương ứng; một số profile quy định cách trình token riêng và phải được tuân thủ.

## 15. Luồng cấp và sử dụng opaque token từ đầu đến cuối

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant A as Authorization Server
    participant P as Issuance Policy
    participant S as Token State Store
    participant R as Resource Server

    C->>A: Token request + grant + scope/resource
    A->>P: Xác thực Client, grant, subject, policy
    alt Không đáp ứng chính sách
        P-->>A: Từ chối và mã lỗi OAuth
        A-->>C: OAuth error
    else Hợp lệ
        P-->>A: Audience, scope, TTL, binding
        A->>A: Sinh token ngẫu nhiên bằng CSPRNG
        A->>S: Lưu trạng thái và lookup key
        S-->>A: Đã lưu thành công
        A-->>C: access_token + token_type + expires_in
        C->>R: API request + opaque access token
        R->>A: Introspection nếu cache miss
        A->>S: Đọc trạng thái token
        S-->>A: Active/expired/revoked + metadata
        A-->>R: active và metadata tối thiểu
        R->>R: Kiểm tra audience, scope, hạn, quyền dữ liệu
        R-->>C: Cho phép hoặc từ chối
    end
~~~

Luồng này nhấn mạnh hai quyết định **riêng biệt**: AS quyết định **phát hành** với quyền giới hạn; RS quyết định **chấp nhận trong ngữ cảnh request cụ thể**.

Đường introspection có thể được cache hoặc đặt sau Gateway. Nếu cache trả metadata đã xác minh, RS vẫn phải kiểm tra thời hạn và chính sách trên từng request. Với thao tác nhạy cảm, có thể yêu cầu xác minh trạng thái mới thay vì giữ cache dài.

## 16. Tình huống thực tế: ba yêu cầu phát hành vào cùng một AS

Hệ thống gồm **order-web**, **reporting-service**, **orders-api** và **payments-api**. AS cấu hình policy như sau:

- **order-web**: authorization code + PKCE, chỉ dùng orders-api, scope tối đa orders:read/orders:write, cần quyền người dùng.
- **reporting-service**: client_credentials, chỉ orders-api, chỉ scope orders:read:aggregate.
- **payment-worker**: client_credentials, chỉ payments-api, chỉ scope payments:execute.

### Tình huống A — order-web đề nghị thêm quyền thanh toán

Client gửi scope **orders:read payments:execute**, resource hướng tới **payments-api**.

**Kết quả đúng:** AS từ chối hoặc chỉ cấp phần phù hợp với policy và ngữ cảnh được ủy quyền; trong cấu hình này, vì audience payments-api không được phép, yêu cầu phát hành token tới payments-api phải bị từ chối. Không “cấp đại” vì Client có authorization code hợp lệ.

### Tình huống B — reporting-service xin token đọc tổng hợp

Client xác thực hợp lệ với AS, xin audience orders-api, scope orders:read:aggregate.

**Kết quả đúng:** AS có thể cấp opaque access token với client_id reporting-service, scope/audience tương ứng, TTL theo policy. Không cần tự tạo user subject giả. Tại RS, API chỉ trả dữ liệu tổng hợp trong phạm vi được phép.

### Tình huống C — token bị lộ trước khi hết hạn

AS đã cấp token orders-api, sau đó hệ thống phát hiện token bị lộ và đánh dấu **revoked**.

**Kết quả đúng:** Introspection sau khi trạng thái đã được cập nhật phải phản ánh token không còn hoạt động theo policy. Tuy nhiên, một RS đang cache active true có thể chưa biết ngay. Kiến trúc cần đo và giới hạn thời gian chấp nhận sau thu hồi bằng TTL/invalidation phù hợp.

### Tình huống D — policy store gặp lỗi

Client đang xin access token mới nhưng AS không thể xác định scope hoặc audience được phép vì policy store không sẵn sàng.

**Kết quả đúng:** Không phát hành token với quyền phỏng đoán hoặc quyền mặc định rộng. AS phản hồi lỗi theo giao thức và trạng thái hạ tầng phù hợp; đội vận hành xử lý sự cố policy store. Không được nới quyền để vượt qua lỗi.

## 17. Bảng kiểm thử chính sách phát hành

| Tình huống kiểm thử | Kết quả mong đợi |
|---|---|
| Client chưa đăng ký | Từ chối, không cấp token |
| Confidential Client sai thông tin xác thực | Từ chối theo lỗi Client authentication thích hợp |
| Grant không được Client cho phép | Từ chối |
| Authorization code sai, hết hạn hoặc đã dùng | Từ chối; không cấp token mới |
| PKCE verifier không khớp | Từ chối |
| Refresh token bị thu hồi hoặc thuộc Client khác | Từ chối |
| Refresh request xin scope vượt grant ban đầu | Không cấp quyền vượt giới hạn; từ chối hoặc áp chính sách phù hợp |
| Resource/audience không tồn tại hoặc Client không được phép | Từ chối |
| Client được phép orders:read, request orders:write | Không cấp vượt quyền Client |
| User chỉ đồng ý orders:read, request thêm orders:write | Không vượt scope đã ủy quyền |
| Client Credentials không có user login | Cấp theo danh tính/quyền service khi hợp lệ, không bịa user subject |
| Cấp token với TTL 900 giây | Bản ghi hết hạn và expires_in nhất quán |
| Random token trùng lookup key (cực hiếm) | Sinh lại hoặc xử lý xung đột an toàn; không ghi đè bản ghi khác |
| Token đã trả cho Client, introspect ngay | RS xác minh được theo hợp đồng nhất quán |
| Token đã hết hạn | Introspection không công nhận token active theo policy |
| Token bị thu hồi trước hạn | Introspection mới không công nhận token active |
| RS không được phép introspect token | Không trả metadata nhạy cảm cho RS đó |
| Policy store hoặc token store lỗi | Không cấp token khi thiếu bằng chứng/không lưu bền vững được |
| Nhiều request refresh đồng thời | Không phá vỡ refresh token rotation hoặc dùng lại token ngoài policy |
| Token ràng buộc người gửi, proof/binding sai | Không cấp token theo yêu cầu ràng buộc hoặc từ chối khi sử dụng |
| Token được cấp cho orders-api dùng ở payments-api | RS từ chối theo audience |
| Token hợp lệ nhưng thiếu quyền trên bản ghi | RS từ chối theo chính sách dữ liệu |

Các kiểm thử liên quan trạng thái, bộ nhớ đệm, replica và nhiều AS node cần kiểm tra với độ trễ và mô hình tải thực tế, không chỉ unit test một hàm xác thực.

## 18. Checklist đưa chính sách phát hành vào vận hành

- [ ] Có registry Client rõ ràng: loại Client, phương thức xác thực, grant, redirect URI và trạng thái.
- [ ] Grant và quyền được xác minh từ nguồn đáng tin cậy, bao gồm PKCE và ràng buộc code/refresh token khi tương ứng.
- [ ] Tập audience/resource cho phép được quản lý; không cấp token dùng mọi API theo mặc định.
- [ ] Scope được giới hạn bởi Client, grant, resource và quyền chủ thể; không mở rộng quyền theo input của Client.
- [ ] TTL access token được chọn theo rủi ro, loại Client và khả năng cấp lại; có giới hạn rõ.
- [ ] Opaque reference token được sinh với CSPRNG, entropy đủ mạnh và có cơ chế xử lý trùng/xung đột.
- [ ] Bản ghi trạng thái token được lưu an toàn, nhất quán trước khi phản hồi cấp token thành công.
- [ ] Không log raw access token, refresh token hoặc Client secret; kênh truyền được bảo vệ bằng TLS.
- [ ] Có chính sách token binding mTLS/DPoP nếu yêu cầu, đồng bộ với xác minh tại RS.
- [ ] Introspection chỉ cho RS được xác thực và có quyền; trả metadata tối thiểu, nhất quán với policy phát hành.
- [ ] Cơ chế hết hạn, thu hồi và thay đổi quyền đã được định nghĩa; RS có TTL cache phù hợp.
- [ ] Fail closed nếu thiếu bằng chứng Client/grant/policy hoặc không thể lưu trạng thái cấp token.
- [ ] Token endpoint có rate limit, giám sát lỗi cấp token, latency, replay và luân chuyển refresh token.
- [ ] Có kiểm thử scope/audience vượt quyền, các grant khác nhau, concurrency và sự cố nhiều node.
- [ ] Mỗi Resource API kiểm tra active, audience, scope, thời hạn và quyền dữ liệu; không cấp quyền chỉ từ token có dạng hợp lệ.

## 19. Câu hỏi ôn tập

1. Vì sao một authorization code hợp lệ **không** đủ để cấp scope hoặc audience bất kỳ?
2. Khi cấp opaque access token, AS phải biết những thông tin tối thiểu nào về Client, grant, scope và RS?
3. Giải thích sự khác nhau giữa **requested scope** và **granted scope**.
4. Vì sao **client_credentials** không nên mặc nhiên có subject là người dùng?
5. Audience giúp giảm rủi ro nào khi nhiều Resource API cùng tin một AS?
6. Vì sao token có **expires_in = 900** vẫn có thể bị từ chối trước 900 giây?
7. Với opaque reference token, tại sao cần CSPRNG và vì sao chỉ dùng timestamp là không an toàn?
8. Vai trò của introspection trong việc chuyển quyết định phát hành thành quyết định xác minh tại RS là gì?
9. AS đã thu hồi token nhưng RS còn cache active true: ai cần phối hợp để giảm độ trễ phát hiện?
10. Khi policy store không sẵn sàng, tại sao AS không được cấp một token quyền rộng để duy trì hoạt động?
11. Việc dùng mTLS/DPoP khi cấp token phải đi kèm kiểm tra gì ở Resource Server?
12. Tại sao scope đã được AS cấp vẫn không thay thế kiểm tra quyền trên từng tài nguyên?

**Điểm cần nhớ:** Chính sách phát hành của **Authorization Server** quyết định **chủ thể, Client, audience, scope, thời hạn, trạng thái và cơ chế bảo vệ** của mỗi opaque access token. Chuỗi opaque tự nó không diễn đạt các quyền đó cho Resource Server; nguồn trạng thái và introspection phải cung cấp bằng chứng đáng tin cậy. Kiến trúc an toàn yêu cầu AS **chỉ cấp quyền đã được chứng minh** và RS **chỉ chấp nhận quyền phù hợp với API, thao tác và tài nguyên tại thời điểm sử dụng**.

## Tài liệu tiêu chuẩn tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): Client, Authorization Server, các grant, access token, scope và expires_in.
- [RFC 7636 — Proof Key for Code Exchange by OAuth Public Clients](https://www.rfc-editor.org/rfc/rfc7636): ràng buộc authorization code bằng PKCE.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): xác minh trạng thái token qua introspection và metadata.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): vô hiệu hóa token trước hạn.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): lựa chọn resource/audience trong yêu cầu cấp token.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): cấp token dựa trên token hiện có với ràng buộc ủy quyền tương ứng.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): xác thực Client và token ràng buộc chứng thư.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): ràng buộc token với bằng chứng sở hữu khóa.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): cách sử dụng access token kiểu Bearer tại RS.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): các khuyến nghị bảo mật OAuth 2.0 liên quan Client, grant và token.
