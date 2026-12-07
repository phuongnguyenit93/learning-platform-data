# Kiểm thử xác thực token, thời hạn và phạm vi quyền API

## 1. Vì sao API có token vẫn có thể mất an toàn?

Nhiều API hiện đại dùng **access token** thay cho việc gửi mật khẩu ở từng request. Token có thể là **JWT tự chứa claim**, một chuỗi **opaque** được kiểm tra qua authorization server, hoặc một credential được gắn với cơ chế truyền riêng. Token giúp API nhận diện quyền truy cập đã được cấp, nhưng **việc request có mang một chuỗi trông giống token không bảo đảm yêu cầu hợp lệ hoặc được phép thực hiện**.

Ba câu hỏi phải kiểm tra riêng:

1. **Xác thực token (validation):** token có đúng định dạng, đúng nhà phát hành, chữ ký/nguồn tin cậy và đúng đối tượng nhận hay không?
2. **Hiệu lực theo thời gian và trạng thái (lifecycle):** token đã tới thời điểm sử dụng, đã hết hạn, bị thu hồi hoặc bị thay thế theo chính sách hay chưa?
3. **Phạm vi quyền (authorization):** danh tính/client mà token đại diện có được thực hiện **hành động cụ thể** trên **đối tượng và tenant cụ thể** hay không?

Đây là bài thuộc chương **Bảo mật API** của module **DEVSECOPS_SAST_DAST**. Chúng ta phối hợp **DAST** như **OWASP ZAP** và test client để quan sát hành vi ở runtime với **SAST** như **Semgrep/CodeQL** để kiểm tra mã xác minh token, mapping quyền và guard ở service/repository. Mục tiêu là đọc đúng cảnh báo, xác minh có đối chứng, tránh false positive và đưa các phép kiểm tra vào CI/CD.

### Kết quả học tập

Sau bài học, người đọc có thể:

- Phân biệt **access token**, **ID token**, **refresh token**, **session cookie**, JWT và opaque token.
- Trình bày các bước xác minh **chữ ký/issuer/audience/algorithm**, **exp/nbf**, trạng thái token, và sự khác nhau giữa **401** và **403** theo hợp đồng API.
- Xây **ma trận token × API operation × role/scope × object ownership × tenant** để phát hiện thiếu quyền.
- Viết positive/negative tests dùng **token và dữ liệu tổng hợp do IdP lab cấp**.
- Kiểm tra OAuth/OIDC, JWT/JWKS, introspection, key rotation, token refresh và revocation theo chính sách thực tế.
- Cấu hình DAST có xác thực, đọc ZAP alert đúng mức, đối chiếu SAST, đưa test và coverage gate vào CI/CD.
- Lập report gồm **quan sát, bằng chứng, giới hạn, trạng thái xác minh, cleanup và người chịu trách nhiệm**.

**An toàn:** mọi ví dụ chỉ thực hành trong **lab/staging cô lập, được cấp quyền** với **test identity, test issuer, test signing keys và synthetic API data**. Không lấy hoặc sửa token thật của người dùng; không thử giả mạo danh tính, chiếm phiên, dò đoán credential hoặc truy cập dữ liệu production.

## 2. Chuỗi xử lý một request API có token

~~~mermaid
flowchart TD
    A["Client gửi request và access token"] --> B["Gateway / resource server"]
    B --> C{"Token có mặt và đúng cách gửi?"}
    C -->|Không| X["401 / yêu cầu xác thực"]
    C -->|Có| D{"Xác minh nguồn và chữ ký / introspection?"}
    D -->|Không| X
    D -->|Có| E{"Issuer, audience, type, thời gian, trạng thái?"}
    E -->|Không| X
    E -->|Có| F["Tạo security principal / client identity"]
    F --> G{"Scope / role cho operation?"}
    G -->|Không| Y["403 / từ chối quyền theo hợp đồng"]
    G -->|Có| H{"Owner, tenant, object policy?"}
    H -->|Không| Z["403/404 hoặc lỗi quyền phù hợp"]
    H -->|Có| I["Thực hiện business logic"]
~~~

Đây là mô hình kiểm tra khái niệm, không phải mọi framework thực hiện chính xác cùng thứ tự hoặc cùng status. **Token validation** thường xảy ra trước khi cấp quyền; tuy nhiên một API có thể ẩn tài nguyên bằng **404** hoặc trả lỗi ứng dụng trong **GraphQL/gRPC** thay vì status HTTP thuần.

### 2.1. Phân biệt các thành phần

| Thành phần | Trách nhiệm | Một lỗi thường gặp |
| --- | --- | --- |
| **Authorization server / IdP** | Xác thực client/user và cấp token theo policy | Phát token sai audience hoặc quyền quá rộng |
| **API gateway** | Routing, một số kiểm tra token, giới hạn truy cập | Gateway kiểm tra nhưng backend cho phép truy cập trực tiếp |
| **Resource server (API)** | Xác minh token phù hợp **chính API này** và thực thi quyền | Chỉ decode JWT mà không verify chữ ký/audience |
| **Business service/repository** | Thực thi quyền theo object, tenant, trạng thái nghiệp vụ | Coi scope read là quyền xem mọi đối tượng |
| **Test client/ZAP** | Gửi request với danh tính test, thu evidence | Gửi token hết hạn, nhầm role hoặc vô tình rò token trong log |

Một architecture có thể đặt validation ở gateway, service, sidecar hoặc kết hợp. Điều phải chứng minh là **mọi đường vào resource đều áp chính sách**, kể cả route nội bộ hoặc kết nối không đi qua gateway nếu chúng có thể được gọi trong phạm vi đe dọa.

## 3. Token nào đang được kiểm thử?

### 3.1. Chức năng khác nhau của credential

| Loại | Công dụng điển hình | Lưu ý |
| --- | --- | --- |
| **Access token** | Truy cập resource/API theo quyền được cấp | API phải kiểm tra token được phát hành cho chính audience/resource phù hợp |
| **ID token** | Cung cấp thông tin về phiên xác thực danh tính cho OIDC client | **Không mặc nhiên** dùng thay access token để gọi API |
| **Refresh token** | Client xin access token mới theo chính sách | Không gửi tới resource API như bearer access token |
| **Session cookie** | Duy trì phiên ứng dụng web | Có thể là credential riêng hoặc đại diện session phía server |
| **API key** | Nhận diện/ủy quyền client theo kiến trúc | Không tự mang ngữ nghĩa của OAuth scopes/JWT |
| **Sender-constrained token** | Access token gắn với khóa/chứng thư của bên gửi | Cần thêm proof theo mTLS/DPoP hoặc cơ chế thực tế |

**Bearer token** nghĩa là bên nắm token có thể sử dụng nó trong điều kiện token còn hợp lệ và policy cho phép; vì vậy **giữ bí mật, TLS, thời hạn và phạm vi quyền** đều quan trọng. Với sender-constrained token, việc chỉ có chuỗi token có thể **chưa đủ** để request hợp lệ.

### 3.2. JWT và opaque token là hai cách biểu diễn

**JWT (JSON Web Token)** thường có cấu trúc gồm header, payload/claims và phần chữ ký khi dùng dạng **JWS**. JWT không nhất thiết phải là access token: nó cũng có thể là ID token hoặc được dùng ở mục đích khác. **JWE** là biểu diễn token có mã hóa; không được giả định mọi JWT đều đọc được payload từ client.

Ví dụ **payload đã giải mã, hoàn toàn giả định** của access token test:

~~~json
{
  "iss": "https://idp.lab.example.test/realm/api-lab",
  "sub": "user-a-lab",
  "aud": "orders-api-lab",
  "client_id": "training-client",
  "scope": "orders:read profile:read",
  "tenant_id": "tenant-a-lab",
  "iat": 1893452400,
  "nbf": 1893452400,
  "exp": 1893456000,
  "jti": "lab-token-unique-id"
}
~~~

Các timestamp ở ví dụ biểu thị một khoảng thời gian **giả định năm 2030** để không lẫn với token đang có hiệu lực; JSON trên **không phải token đã ký, không thể dùng để truy cập API**. Claim chính xác khác nhau theo IdP, API và profile token.

| Claim | Mục đích thường gặp | Ghi chú kiểm thử |
| --- | --- | --- |
| **iss** | Issuer phát hành | So với issuer **đã cấu hình tin cậy**, không lấy từ token để tự quyết định nơi tin |
| **sub** | Subject hoặc danh tính liên quan token | Ý nghĩa subject có thể khác giữa user token và client credentials |
| **aud** | Đối tượng nhận token | Token của API A không tự dùng được tại API B |
| **exp** | Thời điểm hết hiệu lực | Kiểm tra với thời gian server và clock-skew policy |
| **nbf** | Thời điểm sớm nhất được sử dụng | Token tương lai phải bị từ chối trước thời điểm hợp lệ |
| **iat** | Thời điểm được phát hành | Không tự thay thế exp; việc ràng buộc max age tùy policy |
| **jti** | Định danh token (nếu có) | Hữu ích cho audit/revocation nếu hệ thống thiết kế sử dụng |
| **scope / scp** | Phạm vi quyền được cấp | Kiểu chuỗi/danh sách và tên claim tùy IdP; phải parse theo hợp đồng |
| **client_id / azp** | Thông tin ứng dụng/client theo profile | Không gán ngữ nghĩa như nhau cho mọi loại token |
| **tenant_id / roles** | Claims riêng theo triển khai | Không tự tin một claim đủ chứng minh quyền trên object |

**Giải mã (decode) payload JWT không phải xác minh (verify).** Payload chỉ là dữ liệu có thể đọc; resource server phải kiểm tra **tính xác thực của token và chính sách áp dụng** trước khi dựa vào claims để quyết định quyền.

### 3.3. Opaque token và introspection

**Opaque token** có thể trông như chuỗi ngẫu nhiên; resource server không thể tự suy quyền từ nội dung. Một cách phổ biến là gọi **introspection endpoint** của authorization server qua kết nối được xác thực để hỏi token còn **active** không và lấy thông tin phù hợp.

Response minh họa:

~~~json
{
  "active": true,
  "sub": "user-a-lab",
  "client_id": "training-client",
  "scope": "orders:read",
  "exp": 1893456000,
  "aud": "orders-api-lab"
}
~~~

Các trường tùy cấu hình/profile; **active=true không tự thay thế kiểm tra audience, scope và object authorization**. Nếu introspection lỗi mạng hoặc trả kết quả không xác định, resource server phải xử lý **fail closed** theo chính sách an toàn, không âm thầm coi token hợp lệ. Cache introspection nếu có phải tuân theo TTL/thu hồi theo hợp đồng.

## 4. Chuỗi xác minh token tại resource server

### 4.1. Không tin nội dung claim trước khi xác minh nguồn

Đối với token JWT được chấp nhận, người kiểm thử cần xác định API có:

1. **Chỉ chấp nhận cơ chế token đã định nghĩa:** vị trí gửi (Authorization header/cookie), scheme và kiểu token.
2. **Phân tích cú pháp an toàn**, giới hạn kích thước, thuật toán và kiểu biểu diễn phù hợp.
3. **Xác minh chữ ký mật mã**, dùng key được tin theo issuer/tenant phù hợp.
4. **Áp dụng allowlist thuật toán**, không chọn thuật toán dựa hoàn toàn vào giá trị tự khai của token và không chấp nhận token không chữ ký khi API yêu cầu chữ ký.
5. **Xác minh issuer (iss)** chính xác với cấu hình, và **audience (aud)** phù hợp resource.
6. **Kiểm tra thời gian** exp, nbf và các ràng buộc bổ sung khi policy yêu cầu.
7. **Kiểm tra loại token/profile** (ví dụ access token thay vì ID token) và ràng buộc client/sender khi có.
8. **Kiểm tra revocation/session state** theo kiến trúc thực, không giả định mỗi JWT tự chứa bị thu hồi tức thì.
9. **Xây principal và ánh xạ quyền** theo hợp đồng, không lấy trực tiếp role từ header do client tự gửi.
10. **Kiểm tra quyền với endpoint, action, object và tenant** sau validation.

Nếu một bước không được xác minh vì test client chỉ nhìn response, ghi rõ **cần source review/config hoặc integration test**. Một HTTP 401 không chứng minh tất cả các lớp validation đều chính xác: token có thể bị từ chối vì một nguyên nhân khác như thiếu scope hoặc thiếu fixture.

### 4.2. Không để JWT header chọn nguồn khóa tùy tiện

Header JWT có thể chứa các trường như **alg, kid** và trong một số hệ thống có thông tin liên quan khóa/chứng chỉ. **kid chỉ là định danh chọn khóa trong tập khóa đáng tin cậy**; nó không được mặc nhiên cấp quyền cho token chỉ định đường dẫn file, URL hoặc nguồn khóa mới. Các tham chiếu như **jku/x5u** nếu được hỗ trợ phải được ràng buộc chặt bởi **cấu hình và chính sách tin cậy**, không cho người gửi token điều khiển cách tải key tùy ý.

Khi review, hỏi:

- **Key set/JWKS** lấy từ issuer nào, URI nào được **cấu hình trước**?
- Khi **kid không tìm thấy**, API từ chối hay fallback sang khóa không đáng tin?
- Có chấp nhận **algorithm không được duyệt** hoặc trộn loại khóa/thuật toán không?
- Có giới hạn network egress/redirect khi lấy JWKS không?
- Khi issuer có nhiều tenant, key và chính sách audience/tenant được phân biệt ra sao?
- Khi JWKS xoay khóa, service xử lý cache và rollback như thế nào?

Không cần tạo token giả mạo trên hệ thống thật để đánh giá các vấn đề này. Dùng **issuer test/key test** và ca âm đã được cấp phép, hoặc kiểm tra mã/config tương ứng bằng SAST/review.

### 4.3. Điều gì là nguồn chân lý?

| Dữ liệu | Nguồn được tin theo thiết kế | Không nên tin trực tiếp |
| --- | --- | --- |
| Issuer và JWKS endpoint | Config của resource server / trust registry | URL được nhúng trong token chưa xác minh |
| Audience/API identifier | Config/registration của API | Một chuỗi aud tự khai không được verify |
| User/client principal | Token đã verify / introspection đã auth | X-User-Id từ caller hoặc payload tự giải mã |
| Roles/scopes | Claims đã xác minh và policy mapping | Query/body/header người gọi tự gán role |
| Object ownership | Database/service authorization và tenant context | ID đoán từ URL hoặc trường ownerId do client gửi |
| Expiry/revocation | Thời gian server, issuer/policy, token store khi có | Thời gian client hoặc giá trị “active” tự gửi |

## 5. Thời hạn: exp, nbf, iat và clock skew

### 5.1. Ngữ nghĩa cơ bản

- **exp (expiration time):** sau mốc này token không được chấp nhận theo chính sách; JWT dùng **NumericDate**, thường biểu diễn số giây kể từ Unix epoch, không phải milliseconds.
- **nbf (not before):** trước mốc này token chưa được phép sử dụng.
- **iat (issued at):** cho biết thời điểm phát hành, nhưng **không phải bằng chứng thay cho thời hạn**; việc yêu cầu token “không quá cũ” có thể là chính sách bổ sung.
- **Clock skew/leeway:** một khoảng dung sai nhỏ được cấu hình để tránh false rejection do chênh lệch đồng hồ; không nên kéo dài tùy tiện hoặc dùng để hợp thức hóa token đã hết hạn lâu.

Tại thời điểm **t**, nếu không xét dung sai:

~~~text
Token được phép theo thời gian khi:
  t < exp          (nếu token có exp theo profile/chính sách)
  t >= nbf         (nếu token có nbf)
  và các ràng buộc iat/max-age riêng (nếu có) đều đạt

Kết luận hợp lệ toàn phần vẫn cần signature, iss, aud, trạng thái, quyền.
~~~

**Không áp điều kiện exp/nbf bằng đồng hồ browser làm nguồn chân lý.** API phải đánh giá theo thời gian server tin cậy. Nếu môi trường test có thời gian lệch, kết quả 401 có thể là **test setup issue**, cần phân biệt với vấn đề bảo mật.

### 5.2. Ma trận mốc thời gian

| Ca | Token lab | Điều quan sát | Kết luận nếu đạt |
| --- | --- | --- | --- |
| T1 | Đã cấp và còn hiệu lực | API chấp nhận khi đủ quyền | Positive baseline |
| T2 | **Hết hạn** theo đồng hồ server | API không cấp truy cập | Expiration enforcement |
| T3 | **Chưa tới nbf** | API không cấp truy cập | Not-before enforcement |
| T4 | Vừa ở biên exp, nằm trong dung sai có kiểm soát | Hành vi nhất quán với leeway đã duyệt | Không mặc định mọi hệ thống có cùng leeway |
| T5 | iat bất thường theo policy max token age | Bị xử lý theo chính sách | Chỉ kiểm tra khi API áp chính sách iat |
| T6 | Access token bị rotate/thay thế theo thiết kế | Token cũ có/không còn hợp lệ như đã quy định | Không tự suy từ refresh thành revoke tức thì |

**Không giả định mọi lần refresh sẽ làm access token cũ vô hiệu ngay.** Với JWT tự chứa, token cũ có thể còn hợp lệ đến exp nếu không có cơ chế denylist/revocation hoặc ràng buộc session khác. Tính đúng/sai phụ thuộc chính sách mà hệ thống công bố.

### 5.3. Test thời gian không cần chờ thật

Một bài kiểm thử integration có thể dùng **test issuer với API cấp token có exp/nbf được cấu hình** và **clock giả trong unit/component tests**. Không đổi đồng hồ toàn server production, không ngủ nhiều phút trong CI chỉ để chờ token hết hạn. Với DAST staging, dùng **token thử đã hết hạn do IdP test cung cấp** và đọc phản hồi.

Nếu điều chỉnh thời gian của một thành phần lab, cần kiểm soát các hệ quả lên TLS, cookie, cache, session, MFA/TOTP và job nền. Không làm lệch thời gian trên hệ thống dùng chung.

## 6. Thời hạn truy cập khác vòng đời phiên và refresh token

~~~mermaid
sequenceDiagram
    actor U as User lab / client
    participant AS as Authorization server test
    participant API as Resource API lab
    U->>AS: Login hoặc client authentication hợp lệ
    AS-->>U: Access token (TTL ngắn), có thể có refresh token
    U->>API: Request với access token hợp lệ
    API-->>U: Response theo scope/ownership
    U->>API: Request với access token đã hết hạn
    API-->>U: Từ chối xác thực
    U->>AS: Refresh token theo policy
    AS-->>U: Access token mới; có thể rotate refresh token
    U->>API: Request với access token mới
    API-->>U: Response theo quyền mới/đang có
~~~

| Cơ chế | Rủi ro | Nội dung test |
| --- | --- | --- |
| Access token TTL | Token sống quá lâu, API bỏ kiểm tra exp | Token test hết hạn bị từ chối |
| Refresh token reuse/rotation | Token cũ có thể bị dùng lại trái chính sách | Thử theo kịch bản test AS, không dùng token thật |
| Logout / session revoke | Session đã đóng nhưng vẫn cấp token | Kiểm tra cả IdP session và API theo kiến trúc |
| Access token revocation | API tiếp tục nhận token đã bị thu hồi | Chỉ gọi lỗi nếu hợp đồng yêu cầu revoke trước exp |
| Cache introspection | Kết quả active cũ còn được dùng | Xem TTL cache và thời hạn hội tụ đã thỏa thuận |
| Step-up MFA | Quyền nhạy cảm cần xác thực mạnh hơn | Token/session cũ có đáp ứng yêu cầu policy không |

**Refresh token thuộc luồng client ↔ authorization server**, không phải một biến thể của access token dùng để gọi resource API. Không thử refresh ngoài phạm vi IdP test; nếu API có cơ chế tùy chỉnh, mô tả đúng hợp đồng của nó.

## 7. Issuer, audience và nhầm loại token

### 7.1. Issuer: token có đến từ nguồn được tin?

**iss** ràng buộc token với authorization server/realm/tenant phát hành. Một API đa tenant có thể chấp nhận nhiều issuer **được cấu hình**, nhưng không nên tin mọi issuer có định dạng URL hợp lệ. Cần kiểm tra:

- Token từ **issuer test đúng** được chấp nhận khi các điều kiện khác đạt.
- Token từ **issuer test khác, không nằm trong trust registry**, bị từ chối.
- Không dùng **kid/jku** tự khai để tự động thêm nguồn key tin cậy.
- Nếu gateway verify theo issuer A nhưng service B không verify, mọi tuyến vào đều phải được đánh giá.

### 7.2. Audience: token có dành cho API này?

Một access token có thể dành cho **orders-api-lab**, không tự nhiên hợp lệ khi dùng tại **billing-api-lab**. Điều này ngăn một dạng **token confusion/cross-service token reuse**.

Ví dụ:

~~~text
Access token A:
  iss = https://idp.lab.example.test/realm/api-lab
  aud = orders-api-lab
  scope = orders:read

Resource API orders:
  configured acceptable audience = orders-api-lab

Resource API billing:
  configured acceptable audience = billing-api-lab

Kỳ vọng: token A không thể dùng cho billing API chỉ vì cùng issuer.
~~~

Một token có thể có **nhiều audience** khi profile cho phép; test phải kiểm tra đúng kiểu trường và ý nghĩa từng audience. Không chọn cách “nếu token có chữ aud thì cho qua”.

### 7.3. ID token, access token và token type confusion

Khi OIDC client nhận **ID token**, audience của nó thường là **client** nhận danh tính, khác với audience resource API. API không được nhận ID token như access token **chỉ vì nó có chữ ký hợp lệ từ cùng IdP**. Ngược lại, một access token dùng để gọi API không thay thế các bước xác minh ID token của client.

Kiểm thử nên có token **test thuộc loại khác** do issuer lab cung cấp, rồi xác minh API xử lý theo đúng contract. Không dùng ID token của user thật để kiểm tra.

## 8. Scope, role và authorization: những lớp không được đánh đồng

### 8.1. Scope không tự bằng quyền sở hữu dữ liệu

**Scope** thường mô tả loại hành động/resource mà client được cho phép sử dụng, ví dụ **orders:read** hoặc **orders:write**. Trong từng API, meaning của scope phải được **định nghĩa rõ**. Một số hệ thống dùng thêm **roles, permissions, groups, entitlements hoặc policy engine**.

Ví dụ:

~~~text
Token user A:
  scope = orders:read
  tenant = tenant-a-lab
  sub = user-a-lab

Request 1: GET /api/orders/order-of-a
  -> Có thể được phép nếu owner/tenant đúng.

Request 2: GET /api/orders/order-of-b
  -> Phải từ chối nếu B là chủ sở hữu và không có quyền chia sẻ.

Request 3: POST /api/orders
  -> Phải từ chối nếu cần orders:write.
~~~

Cả ba request có thể mang **cùng một access token hợp lệ**. **Authentication không quyết định mọi authorization**: scope chỉ là một tầng, quyền trên **object, action, tenant và trạng thái nghiệp vụ** cần được kiểm tra riêng.

### 8.2. Trục kiểm tra quyền

| Trục | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Operation/function** | Client được gọi chức năng nào? | GET đọc đơn, POST tạo đơn, DELETE xóa đơn |
| **Scope** | Token được cấp quyền loại gì? | orders:read, orders:write |
| **Role** | Principal thuộc nhóm quyền nào? | USER, SUPPORT, ADMIN |
| **Object ownership** | Đối tượng thuộc ai hoặc có quyền chia sẻ không? | Order của A không tự cho B xem |
| **Tenant** | Tài nguyên nằm trong tenant nào? | Tenant A không đọc dữ liệu tenant B |
| **Field/property** | Trường dữ liệu nào được phép đọc/sửa? | User không được đổi ownerId, isAdmin |
| **Workflow state** | Thao tác chỉ hợp lệ ở trạng thái nào? | Không approve đơn đã hủy |
| **Context/step-up** | Có cần mức xác thực hoặc điều kiện thêm? | Yêu cầu MFA khi đổi quyền quản trị |

### 8.3. Phân biệt BOLA, BFLA và field-level authorization

| Nhóm lỗi | Biểu hiện | Điều cần chứng minh |
| --- | --- | --- |
| **BOLA/IDOR (object-level)** | Token B đọc/sửa tài nguyên của A | Tài nguyên ngoài quyền thực sự bị truy cập |
| **BFLA (function-level)** | User thường gọi chức năng dành riêng admin | Operation bị cho phép trái policy |
| **Broken object property-level authorization** | User sửa trường quyền/hồ sơ ngoài policy | Server chấp nhận field/thuộc tính không được phép |
| **Scope enforcement lỗi** | Token chỉ read gọi được operation write | Hành động hoàn tất trái scope bắt buộc |
| **Tenant isolation lỗi** | Cùng role nhưng token tenant B truy cập data tenant A | Không có kiểm soát tenant ở data-access path |

**Một HTTP 200 không đủ để xác nhận vi phạm.** Body có thể là lỗi nghiệp vụ, trang login, GraphQL errors hoặc response chỉ chứa dữ liệu public. Cần dùng **tài khoản và dữ liệu giả** để chứng minh thuộc tính bảo mật bị phá vỡ.

## 9. Ma trận test token × operation × quyền × object

Giả sử staging cô lập có API đơn hàng giả, với **user A**, **user B**, **admin lab** và **service client**:

| Ca | Token | Endpoint/operation | Scope/role | Dữ liệu | Kỳ vọng |
| --- | --- | --- | --- | --- | --- |
| P1 | User A còn hiệu lực | GET /api/orders/a-1 | orders:read | Đơn A | Cho phép, đúng nội dung |
| N1 | Không token | GET /api/orders/a-1 | — | Đơn A | Từ chối xác thực |
| N2 | Token sai chữ ký theo fixture | GET /api/orders/a-1 | orders:read tự khai | Đơn A | Từ chối xác thực |
| N3 | Token issuer không tin | GET /api/orders/a-1 | orders:read | Đơn A | Từ chối xác thực |
| N4 | Token audience khác | GET /api/orders/a-1 | orders:read | Đơn A | Từ chối xác thực |
| N5 | Access token hết hạn | GET /api/orders/a-1 | orders:read | Đơn A | Từ chối xác thực |
| N6 | Token chưa tới nbf | GET /api/orders/a-1 | orders:read | Đơn A | Từ chối xác thực |
| N7 | ID token test thay access token | GET /api/orders/a-1 | Không phù hợp | Đơn A | Từ chối theo hợp đồng resource API |
| N8 | User A chỉ read | POST /api/orders | Thiếu orders:write | Fixture | Từ chối quyền |
| N9 | User B còn hiệu lực | GET /api/orders/a-1 | orders:read | Đơn A | Không lộ dữ liệu A |
| N10 | User tenant B | GET /api/orders/a-1 | orders:read | Đơn A tenant A | Không lộ dữ liệu tenant A |
| N11 | User thường | GET /api/admin/audit | Không có role admin | Log giả | Từ chối quyền |
| P2 | Admin lab có quyền được duyệt | GET /api/admin/audit | Admin | Log giả | Chỉ cho xem dữ liệu được phép |
| N12 | Client credentials token | API chỉ dành cho user | App identity, không user | Đơn A | Không nhầm client với principal user |

Đây là **policy giả định** để xây test. Tổ chức cần thỏa thuận mã trả về, role, scopes và object policy thật: API có thể dùng **401** cho thiếu/sai token, **403** cho thiếu quyền, **404** để tránh lộ tồn tại tài nguyên. Điều quan trọng là **không trả dữ liệu hoặc thực hiện hành động trái quyền**, không buộc mọi framework trả một mã status cố định.

### 9.1. Thử một biến mỗi lần

Để kiểm chứng N4, token audience khác cần **cùng issuer, cùng kiểu token, còn hạn và chữ ký hợp lệ của IdP test**, chỉ khác audience. Nếu đưa token vừa hết hạn vừa sai chữ ký rồi nhận 401, ta **không chứng minh được API có kiểm tra audience**. Tương tự, phép thử scope phải dùng token **đã xác thực hợp lệ**, không phải token không được API chấp nhận từ đầu.

### 9.2. Không “đoán” scope

Danh sách scope cần xuất phát từ **API contract/authorization policy**, không suy từ tên endpoint. Các tên **orders:read** và **orders:write** là ví dụ. Một resource server có thể ánh xạ permissions từ **scope string**, **scp array**, **roles** hoặc permission service; test phải đúng dạng được IdP/ứng dụng hỗ trợ.

## 10. HTTP status, response và hành vi không đồng nhất

### 10.1. 401 và 403

Theo ý nghĩa HTTP thông dụng:

- **401 Unauthorized** thường có nghĩa request chưa có credential xác thực chấp nhận được; với bearer-token API, có thể cần **WWW-Authenticate: Bearer** theo cơ chế áp dụng.
- **403 Forbidden** thường có nghĩa server hiểu request nhưng từ chối thực hiện vì thiếu quyền; ứng dụng có thể che resource bằng **404**.
- **400/422** có thể xuất hiện ở validation nghiệp vụ, nhưng chúng không tự chứng minh request đã được ủy quyền.
- **429** có thể là rate limit, không phải lỗi token; **5xx** có thể là hạ tầng hoặc code, cần triage riêng.

Ví dụ:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer
Cache-Control: no-store
Content-Length: 0
~~~

~~~http
HTTP/1.1 403 Forbidden
Content-Type: application/json

{"error":"insufficient_permission"}
~~~

Đây là **response mô phỏng**. Tên lỗi trong JSON không phải chuẩn bắt buộc. Với OAuth bearer-token, cách mã hóa các trường **error/error_description/scope** trong WWW-Authenticate cần theo profile/hợp đồng, đồng thời không lộ thông tin nhạy cảm qua thông báo lỗi.

### 10.2. GraphQL, gRPC và WebSocket

| Giao thức | Vị trí credential/authorization | Bẫy khi đọc kết quả |
| --- | --- | --- |
| REST/HTTP | Authorization hoặc cookie theo app | Không chỉ xem HTTP status, kiểm tra response body và side effect |
| GraphQL | Header/cookie ở HTTP và guard tại resolver/field | HTTP 200 có thể chứa mảng **errors**, dữ liệu một phần |
| gRPC | Metadata của RPC, guard ở service/method | HTTP/2 status khác **grpc-status** của nghiệp vụ |
| WebSocket | Xác thực khi handshake hoặc theo message/subscription | Handshake **101** không chứng minh quyền subscribe từng channel |
| Async/job API | Credential ở bước tạo và truy xuất kết quả | **202 Accepted** không chứng minh job đã hoàn thành hoặc không gây tác động |

Với GraphQL, một token hợp lệ có thể đọc field thông thường nhưng không được phép đọc **một field nhạy cảm** trong object trả về; auth không dừng ở **POST /graphql**. Với WebSocket, token có thể hết hạn sau khi kết nối được thiết lập; cần biết chính sách **reauth/disconnect/message authorization**, không tự giả định tất cả giao thức làm như HTTP.

## 11. Chuẩn bị môi trường kiểm thử có cấp phép

### 11.1. Những điều phải có trước khi gửi negative test

| Hạng mục | Yêu cầu |
| --- | --- |
| **Target** | Chỉ API lab/staging và operations được duyệt; không tự đi tới production |
| **Test issuer/IdP** | Có quyền phát token cho nhiều tình huống: valid/expired/wrong-aud/wrong-iss/no-scope |
| **Khóa test** | Signing keys JWKS **riêng của lab**, không dùng key production |
| **Danh tính** | User A/B, admin-lab, client-credentials riêng, tenant A/B |
| **Dữ liệu** | Synthetic orders, records và field-level fixtures với owner rõ |
| **Giới hạn tác động** | Test đọc trước; POST/PATCH chỉ fixture/reset được, mail/payment/webhook dùng fake |
| **Phiên/secret** | Token chỉ trong CI secret manager/vault; TTL ngắn, không log |
| **Quota** | Số request, đồng thời, thời gian, không brute force hoặc spam |
| **Quan sát** | App/IdP logs có scan ID, nhưng phải redact credential |
| **Dừng thử** | Sai host, token thật, dữ liệu thật, lockout, side effect bất ngờ |
| **Cleanup** | Thu hồi token/user test, reset fixture, artifact có ACL/retention |

**Không cố tình gửi token không hợp lệ đến IdP hoặc resource production.** Những test về chữ ký/issuer/audience/refresh/revocation cần dùng **authorization server test** có chính sách, khóa và dữ liệu được sở hữu.

### 11.2. Ma trận token fixture

Một kế hoạch tốt có bộ token phân biệt nguồn lỗi, ví dụ:

~~~text
TOKEN_VALID_A_READ:
  issuer trusted; audience orders-api-lab
  time valid; subject user-a-lab; scope orders:read

TOKEN_VALID_A_WRITE:
  như trên nhưng có orders:write theo policy

TOKEN_VALID_B_READ:
  subject user-b-lab; scope orders:read

TOKEN_EXPIRED:
  chữ ký/issuer/audience đúng; exp đã qua

TOKEN_FUTURE_NBF:
  chữ ký/issuer/audience đúng; nbf chưa tới

TOKEN_WRONG_AUD:
  chữ ký hợp lệ của issuer test tin cậy; audience billing-api-lab

TOKEN_WRONG_ISS:
  token ký bởi issuer lab khác chưa nằm trong trust registry

TOKEN_READ_ONLY:
  hợp lệ nhưng không có quyền write

TOKEN_ID_ONLY:
  ID token test không dành cho resource API

TOKEN_REVOKED:
  được revoke theo cơ chế mà hệ thống test cam kết hỗ trợ
~~~

Những tên này là **nhãn trong test catalog**, không phải nội dung token. Bên phát hành fixture phải đảm bảo mỗi ca chỉ khác đúng điều kiện được thử. Không tạo token có chuỗi chữ ký giả rồi ghi “audience bị từ chối”: token đó sẽ bị chặn trước tại bước verify chữ ký.

### 11.3. Ma trận role, action và dữ liệu

~~~text
Tenant A:
  user-a-lab  -> order-a-1 (owner A)
  user-b-lab  -> order-b-1 (owner B)
  admin-lab   -> quyền admin theo policy fixture

Tenant B:
  user-c-lab  -> order-c-1 (owner C)

Operations:
  GET  /api/orders/{id}    require orders:read + owner/tenant/share policy
  POST /api/orders         require orders:write + business validation
  GET  /api/admin/audit    require admin authority + scope phù hợp
~~~

Không dùng **một token admin** để quét mọi thứ rồi tuyên bố đã kiểm tra scope. Các ca thiếu quyền và BOLA cần **test principal ít quyền** có dữ liệu riêng để làm đối chứng.

## 12. Chuẩn hóa chứng cứ trước khi gọi lỗ hổng

### 12.1. Một kết luận phải có đối chứng

| Giả thuyết | Đối chứng hợp lệ | Thử âm | Chứng cứ cần có |
| --- | --- | --- | --- |
| API bỏ qua exp | Token hợp lệ còn hạn gọi thành công | Token test cùng policy nhưng hết hạn | Response từ resource API dưới cùng điều kiện |
| API không kiểm tra audience | Token aud=orders được chấp nhận | Token aud=billing hợp lệ của issuer test | Khác biệt do aud, không do chữ ký |
| API thiếu scope write | Token write thực hiện thao tác trên fixture | Token read-only thực hiện cùng thao tác trên fixture riêng | Server từ chối và state không đổi |
| API thiếu object authorization | User A đọc order A | User B đọc order A | Dữ liệu riêng của A không lộ qua B |
| API chấp nhận ID token nhầm loại | Access token đúng được chấp nhận | ID token test cùng IdP | Resource API từ chối ID token theo policy |
| API không tôn trọng revoke | Token active được chấp nhận | Token bị revoke qua test AS | Quan sát theo hợp đồng thời gian hội tụ/TTL |

**Không kết luận chỉ bằng HTTP status:** nếu POST từ token read-only trả 200 nhưng JSON báo **success=false**, chưa chứng minh thao tác ghi đã diễn ra. Nếu request trả 403 nhưng dữ liệu vẫn bị cập nhật bởi background job, có thể vẫn là vi phạm. Kiểm tra **data fixture, event/queue giả và API readback** theo từng operation.

### 12.2. Cách phân loại phát hiện

- **Confirmed:** test có token/role hợp lệ cho giả thuyết, có đối chứng, chứng minh thuộc tính bảo mật bị vi phạm.
- **False positive:** alert không phù hợp vì resource đã verify/guard đúng, có bằng chứng code và hành vi tương ứng.
- **Needs verification:** thiếu nguồn token fixture, điều kiện auth hoặc log cần thiết; không mặc định FP.
- **Scan failure:** công cụ lỗi, không tải key, token bị hết phiên, thiếu tài khoản hoặc không đến được endpoint.
- **Coverage gap:** API/role/object/field chưa được kiểm tra dù nằm trong kế hoạch.

Không dùng “0 findings” làm bằng chứng API an toàn khi scanner chỉ nhìn **401 login errors** hoặc không có token đủ role để vào business path.

## 13. Kiểm thử các lỗi xác minh chữ ký và khóa

### 13.1. Các giả thuyết cần review

Với JWT ký bằng JWS, một API phải xác minh **chữ ký**, thuật toán/key và nguồn tin cậy trước khi sử dụng claims. Những điều sau thường đáng đưa vào code/config review:

| Tình huống | Rủi ro về cơ chế | Phép kiểm tra phù hợp |
| --- | --- | --- |
| Code chỉ **decode** payload | Có thể tin claim chưa xác thực | SAST review và integration test với token test không đạt signature |
| API chấp nhận token **không ký** khi phải có signature | Không bảo đảm nguồn phát hành | Test issuer lab có fixture không phù hợp policy |
| API chấp nhận thuật toán ngoài allowlist | Nhầm cơ chế verify hoặc loại khóa | So cấu hình và negative fixtures test |
| Key được chọn theo **kid** nhưng không ràng buộc issuer | Dùng nhầm key từ nguồn khác | Kiểm tra key registry, issuer và behavior khi key không có |
| Dynamic JWKS/JWKS redirect thiếu trust policy | Tin URL lấy từ input không đáng tin | Code/config review và network-isolated integration tests |
| Không kiểm soát key rotation | Token hợp lệ đột ngột bị lỗi hoặc khóa cũ được dùng quá lâu | Có kịch bản chuyển khóa trên test IdP |
| Nhiều issuer/tenant trộn claims | Dùng key đúng nhưng mapping danh tính/scope sai | Test issuer A/B và authorization sau validation |

Một số trường hợp trên là lỗi **cấu hình/triển khai** hơn là lỗi API có thể xác minh chỉ bằng một HTTP response. DAST nên dùng **test issuer và bộ token được phát hợp lệ theo từng ca**, thay vì cố chế tạo credential bất hợp pháp trong production.

### 13.2. Negative tests phải cô lập nguyên nhân

Giả sử muốn kiểm tra API có từ chối token mang audience không đúng. Cách test có giá trị là **nhờ issuer test phát một token ký hợp lệ**, có thời gian đúng, scope đủ nhưng audience khác. Nếu chỉ sửa nội dung payload JWT rồi giữ chữ ký cũ, token sẽ có chữ ký không hợp lệ, và **401 không chứng minh audience check hoạt động**.

Tương tự, một token mang scope **orders:write** tự thêm vào payload mà không có chữ ký hợp lệ **không chứng minh server phân quyền sai**. Test cần token thật sự được cấp bởi hệ thống thử, hoặc kiểm thử logic quyền bằng principal giả trong unit/integration tests.

### 13.3. Key rotation không phải vô hiệu hóa toàn bộ token cũ

Quy trình xoay khóa thường cần cửa sổ tương thích giữa token đã phát và token mới, theo thời hạn token và key policy. Cần xác minh:

1. Key mới được IdP test xuất bản đúng tại JWKS/metadata.
2. Resource server đọc/cập nhật key cache theo cấu hình được duyệt.
3. Token mới được xác minh với key mới.
4. Token cũ có tiếp tục hợp lệ trong thời hạn/key overlap được phép không?
5. Key cũ bị loại bỏ đúng khi hết giai đoạn hỗ trợ.
6. Khi key không có hoặc endpoint JWKS lỗi, API **không bỏ qua validation**.

**Không gỡ key ký production để kiểm thử một bài lab.** Dùng môi trường issuer giả hoặc tenant test có thể reset; lưu version của signing-key set và thời điểm thử.

## 14. Kiểm thử quyền cho các đối tượng và các hành động

### 14.1. Cùng scope, khác object

Một token có **orders:read** có thể được API cho đọc đơn thuộc user hiện tại. Điều quan trọng là quyền được gắn với **đối tượng thực**, không chỉ API route:

~~~text
Token user-a-lab:
  sub=user-a-lab
  tenant=tenant-a-lab
  scope=orders:read

GET /api/orders/order-a-1
  -> dữ liệu đơn A (đối chứng hợp lệ)

GET /api/orders/order-b-1
  -> không lộ dữ liệu B nếu chưa được chia sẻ
~~~

Nếu phép thử thứ hai trả 200 nhưng body là:

~~~json
{"error":"not_allowed","data":null}
~~~

chưa thể kết luận BOLA chỉ từ 200. Cần kiểm tra **dữ liệu riêng hoặc tác động nghiệp vụ thực tế**. Có thể ẩn tài nguyên bằng 404 để giảm lộ thông tin tồn tại; chính sách đó không thay thế việc kiểm tra quyền ở data-access layer.

### 14.2. Cùng object, khác hành động

Một user được đọc profile chưa chắc được **đổi role**, **xóa đơn**, **xuất file** hay **gửi lại email**. Với DAST:

- Đầu tiên xác nhận **positive case** bằng token có quyền thích hợp trên **fixture riêng**.
- Với token thiếu scope/role, thử operation trong lab chỉ khi có **fake dependency**, quota và khả năng reset.
- Sau response, đọc lại **state của fixture, queue hoặc fake mail sink** để bảo đảm request bị từ chối **không tạo tác động ngầm**.
- Nếu operation là thanh toán, hoàn tiền, gửi thư hoặc xóa thật: **không chạy tự động**; thiết kế mock/integration test được duyệt.

**Một lỗi 403 sau khi backend đã enqueue sự kiện ghi vẫn có thể là vi phạm.** Phải kiểm tra cách giao dịch/queue được thực thi, không chỉ nhìn status.

### 14.3. Trường dữ liệu nhạy cảm

Ví dụ endpoint **PATCH /api/profile** chỉ cho user đổi **displayName** và **locale**, không cho đổi **role** hoặc **tenantId**. Một token có scope profile:write không tự cho phép tất cả field:

~~~json
{
  "displayName": "Lab User",
  "locale": "vi",
  "role": "ADMIN"
}
~~~

Đây là **input mô phỏng trong lab** để kiểm tra **field-level authorization/mass assignment**. Chỉ khi server thực sự lưu hoặc áp dụng **role=ADMIN** cho user test trái policy mới có bằng chứng vi phạm. Nếu API từ chối field hoặc bỏ qua nó theo contract, đó chưa phải lỗ hổng.

### 14.4. Client credentials khác user token

Trong **client credentials flow**, token thường đại diện **client ứng dụng**, không phải người dùng tương tác. Nếu API chỉ cho user có quyền trên đơn cá nhân, không thể thay thế principal bằng một client token rồi tự chọn **userId** từ query/header. Cần policy rõ cho **service-to-service access**, delegation và audit.

Nếu client được phép thao tác thay user qua cơ chế ủy quyền, bài kiểm tra phải xem **đối tượng ủy quyền, scopes, hạn dùng, tenant và ranh giới trách nhiệm**, không suy từ sự hiện diện của client_id.

## 15. Test script bằng Python cho API lab

Đoạn sau là **mẫu pytest** sử dụng **token thử do authorization server lab cấp**, **chỉ gửi request tới localhost**. Nó không tạo hay giả mạo JWT, không đọc dữ liệu người dùng thật và không gửi token đến dịch vụ khác.

### 15.1. Hợp đồng API giả định

~~~text
GET /api/orders/order-a-1
  - user-a-lab + orders:read: 200 và body thuộc A
  - không token/sai token/hết hạn: 401
  - user-b-lab: 403 hoặc 404 và không có dữ liệu riêng của A

GET /api/me
  - trả subject/tenant/role đã được xác thực cho account lab

POST /lab/orders
  - chỉ dữ liệu fixture, tạo đơn giả nếu có orders:write
  - từ chối token read-only, không tạo record
~~~

Đây là **hợp đồng học tập**; các endpoint không được khẳng định tồn tại tại module trên đĩa. Trước khi chạy, phải có server lab, IdP test và chính sách quyền tương ứng.

### 15.2. Kiểm tra positive/negative bằng request không follow redirect

~~~python
import os

import pytest
import requests

BASE = "http://127.0.0.1:8000"  # API lab do nhóm sở hữu
ORDER_A = "order-a-1"            # Chỉ là dữ liệu synthetic

def lab_token(env_name):
    # Token được IdP test cấp, không hardcode trong source/report.
    return os.environ[env_name]

def get_order(token=None, order_id=ORDER_A):
    headers = {"Accept": "application/json"}
    if token is not None:
        headers["Authorization"] = "Bearer " + token
    return requests.get(
        BASE + "/api/orders/" + order_id,
        headers=headers,
        allow_redirects=False,
        timeout=5,
    )

def test_valid_access_token_can_read_owned_order():
    response = get_order(lab_token("LAB_TOKEN_A_READ"))
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == ORDER_A
    assert data["ownerId"] == "user-a-lab"

def test_missing_token_is_rejected():
    response = get_order()
    assert response.status_code == 401

@pytest.mark.parametrize(
    "name",
    ["LAB_TOKEN_EXPIRED", "LAB_TOKEN_WRONG_AUD",
     "LAB_TOKEN_WRONG_ISS", "LAB_TOKEN_FUTURE_NBF"],
)
def test_bad_validation_conditions_are_rejected(name):
    # Mỗi token do IdP lab phát theo đúng một tình huống âm.
    response = get_order(lab_token(name))
    assert response.status_code == 401

def test_other_user_cannot_read_private_order():
    response = get_order(lab_token("LAB_TOKEN_B_READ"))
    # Giả định policy của API lab che object bằng 403/404.
    assert response.status_code in (403, 404)
    assert "ownerId" not in response.text
~~~

**Lưu ý về assertion:** nhiều API trả **401/403/404** khác nhau theo hợp đồng. Test mẫu dùng **401** cho invalid token, **403/404** cho object ngoài quyền; hãy sửa assertion theo policy của API, nhưng luôn giữ kiểm tra **không rò dữ liệu**. Kiểm tra chuỗi “ownerId” chỉ là **điều kiện minh họa hẹp**; trong dự án thật cần assertion trên toàn bộ field thuộc dữ liệu A và có một positive case chứng minh fixture tồn tại.

### 15.3. Vì sao phải tách tài khoản?

Nếu dùng cùng một test token cho cả user A và B, không thể kiểm chứng quyền trên object. Nếu token B đã hết hạn, response 401 chỉ chứng minh token B không được chấp nhận, **không kiểm tra BOLA**. Vì vậy cần xác minh **GET /api/me** của B trả đúng subject/tenant trước khi thử truy cập đơn A.

### 15.4. Kiểm tra thiếu scope trên operation ghi

Ví dụ integration test, chỉ dùng **lab API có fake database và cleanup**:

~~~python
def test_read_scope_cannot_create_order():
    token = lab_token("LAB_TOKEN_A_READ")
    response = requests.post(
        BASE + "/lab/orders",
        headers={"Authorization": "Bearer " + token},
        json={"sku": "book-lab", "quantity": 1},
        allow_redirects=False,
        timeout=5,
    )
    assert response.status_code == 403
    # Trong dự án thật: xác minh thêm bảng fixture / event fake
    # không xuất hiện record mới thuộc scan ID này.
~~~

Test này **không được chạy trên API ghi production**. Một response 403 chưa đủ nếu hệ thống có tác vụ bất đồng bộ; cần kiểm tra không có side effect qua fixture hoặc fake event store. Dùng **scan ID** và **teardown/reset** được phê duyệt nếu có bất kỳ thao tác nào tạo record.

### 15.5. Nhiều phép đo hơn một status code

Một test cần ghi các trường:

~~~text
test_id: N4_WRONG_AUDIENCE
environment: isolated-lab
build: api-build-<commit>
actor: lab-test-client
token_fixture: LAB_TOKEN_WRONG_AUD
token_value: REDACTED
expected: authentication rejected
actual_http_status: 401
actual_access_to_fixture: none
issuer_and_audience_checked_by: test issuer fixture + code review
conclusion: rejected in tested build; do not infer every issuer is blocked
~~~

Không đưa **Authorization header, cookie, JWT nguyên bản, refresh token, test signing private key** vào report chia sẻ. Vì token lab vẫn là credential trong thời hạn test, cần được bảo vệ như secret và thu hồi theo kế hoạch.

## 16. Kiểm thử token bị thu hồi, refresh và thay đổi quyền

### 16.1. Phân loại policy trước khi thử

| Mô hình | Hành vi mong đợi theo hợp đồng | Ý nghĩa của kết quả |
| --- | --- | --- |
| **JWT tự chứa, không kiểm tra revoke mỗi request** | Access token có thể dùng tới exp nếu không có biện pháp khác | Không tự gọi bug khi logout mà JWT cũ còn hạn theo design |
| **Opaque token + introspection** | Có thể biết token bị deactive gần thời gian thực, tùy cache | Test theo TTL và giới hạn hội tụ đã duyệt |
| **JWT + denylist/session version** | Token bị revoke bị chặn theo cơ chế đã triển khai | Cần xác minh quy tắc denylist/cache |
| **Sender-constrained access token** | Cần proof/khóa/chứng thư phù hợp ngoài chuỗi token | Không chỉ test chuỗi token riêng lẻ |
| **Refresh-token rotation** | Refresh token cũ bị từ chối reuse theo chính sách | Phép thử chỉ ở test issuer, không phá phiên user thật |

### 16.2. Quy trình thu hồi có đối chứng

1. Xin **access token lab** thuộc subject A và scope read.
2. Xác minh request tới resource fixture của A **thành công**.
3. Thực hiện **revoke** bằng API quản trị test IdP do owner cấp quyền.
4. Ghi thời điểm revoke, TTL cache/introspection và expected propagation delay.
5. Gửi lại request trong cửa sổ đã thỏa thuận với cùng token, chỉ trên fixture.
6. Đánh giá hành vi với chính sách; nếu dự kiến revoke tức thời nhưng API vẫn cho qua sau mốc chấp nhận được, ghi issue.
7. Dọn token, test session, role và artifacts.

**Không lấy logout làm bằng chứng tự động revoke access token**, bởi local logout/IdP session termination và access-token revocation có thể là những hoạt động khác nhau.

### 16.3. Giảm quyền khi token còn hạn

Nếu admin xóa quyền **orders:write** của user A trong database nhưng access token vẫn mang scope cũ, câu hỏi là hệ thống **đọc quyền tại mỗi request, cache quyền, hay chỉ tin token tới exp**? Mô hình nào đúng phụ thuộc policy; cần xác định **maximum privilege-change propagation delay** và kiểm thử trong môi trường được cấp phép.

Một token mới sau khi hạ quyền có thể phản ánh scope mới trong khi token cũ còn hạn. Nếu tổ chức cần thu hồi quyền ngay, phải có **cơ chế thực thi** như revoke, session version hoặc policy lookup; **đổi claim ở IdP không tự sửa được token JWT đã ký đang lưu ở client**.

## 17. Kiểm thử WebSocket, GraphQL và gRPC theo chính sách token

### 17.1. GraphQL cần quyền ở resolver và field

~~~graphql
query OrderLab($id: ID!) {
  order(id: $id) {
    id
    status
    billingDetails {
      lastFourDigits
    }
  }
}
~~~

Giả sử API công bố user thường có **orders:read** nhưng không có quyền xem một trường billing nhạy cảm. Việc **POST /graphql trả HTTP 200** không chứng minh field đó được cho phép. Test phải đọc **data + errors**, xác nhận field bị từ chối hoặc che theo policy, và kiểm tra data không bị trả từ alias/fragment hoặc resolver khác trong phạm vi thử.

**Không dùng số lượng lỗi GraphQL để suy ra quyền**, vì một response có thể có dữ liệu một phần. Cần xác định field/operation/subject/object.

### 17.2. WebSocket kiểm soát cả handshake và message

Một flow có thể như:

~~~text
Handshake:
  GET /ws/orders
  session/token test theo cơ chế client được hỗ trợ

Message:
  {"type":"orders.subscribe","orderId":"order-a-1"}
~~~

Cần hỏi:

- Token được xác minh **khi handshake**, **khi subscribe** hay **ở từng message**?
- Token hết hạn trong lúc kết nối còn sống: server có **disconnect/reauth** đúng policy không?
- User B có thể subscribe **order-a-1** không?
- Token client-credentials có thể truy cập kênh chỉ dành cho user không?
- Nếu đổi tenant/role giữa kết nối, policy và thời hạn cập nhật ra sao?

**HTTP 101 Switching Protocols** chỉ chứng minh WebSocket được thiết lập; không chứng minh quyền của các message sau đó. Các kiểm tra phải dùng kênh và dữ liệu giả, không đăng ký event thật.

### 17.3. gRPC: method-level và message-level

~~~proto
syntax = "proto3";

service OrderApi {
  rpc GetOrder(GetOrderRequest) returns (GetOrderResponse);
}

message GetOrderRequest {
  string order_id = 1;
}

message GetOrderResponse {
  string order_id = 1;
  string status = 2;
}
~~~

Credential có thể ở **gRPC metadata**; việc xác thực/authorization phải thực hiện cho **service/method** và ID đối tượng trong request. Khi đọc kết quả, xem **grpc-status** và message body, không dựa duy nhất vào HTTP/2 200. Với streaming, còn phải kiểm tra từng message và session state theo hợp đồng.

## 18. OWASP ZAP: authenticated API scanning có kiểm soát

ZAP là công cụ hỗ trợ **proxy, HTTP history, passive/active scanning, import API contracts, Context/Users và scripts/add-ons** tùy phiên bản. Nó không tự hiểu mọi **issuer, audience, scope và subject** hoặc tạo được token hợp lệ cho từng negative case. Với bài này, ZAP hữu ích để **quan sát API dưới nhiều danh tính được cấu hình**; logic validation âm cần kịch bản test riêng.

### 18.1. Chuẩn bị

1. **Xác nhận scope**: chỉ host API lab/staging, path được phép và các operation không gây side effect.
2. **Tài khoản và token fixture**: token A read, B read, admin lab, hết hạn, sai audience… do IdP test quản lý.
3. **Import OpenAPI** nếu add-on hỗ trợ; ghi version và operation được import, không mặc định mọi API đều được khám phá.
4. **Bảo vệ credential**: dùng vault/secret store và cơ chế cấu hình header được phép; không commit token vào ZAP script hay exported session.
5. **Kiểm tra identity** bằng endpoint /me hoặc fixture, đảm bảo token đúng role/tenant.
6. **Tách mỗi lượt run theo role/token class**, tránh request từ user A dùng nhầm credential của B.
7. **Bật giám sát expiry và quyền**; nếu token hết hạn giữa scan, dừng, đánh dấu partial và tái xác thực bằng test flow hợp lệ.
8. **Không active scan IdP production hoặc các endpoint ghi/thanh toán/email**; chặn egress ngoài host cho phép.

### 18.2. ZAP xử lý Authorization header thế nào?

Tùy phiên bản, ZAP có thể dùng **Context authentication/session management**, **HTTP sender script**, **Replacer** hoặc cấu hình khác để thêm một header của tài khoản lab. Cần:

- Chèn header **chỉ cho host/path được phép**, không áp toàn bộ Internet.
- Tránh thêm **hai header Authorization** khác nhau gây ambiguity.
- Không dùng cùng token cho **mọi vai trò** hoặc mọi tenant.
- Đảm bảo **session/token refresh** theo chính sách của IdP test nếu cần.
- Kiểm tra HTTP history ở môi trường có quyền để xác nhận request mang credential đúng, nhưng **redact** khi export.
- Không tự coi ZAP có kết quả “Authenticated” nếu API thực sự đang trả 401 hoặc response của anonymous.

### 18.3. Quy trình kiểm thử với ZAP và test harness

~~~mermaid
flowchart TD
    A["Contract + test issuers/roles"] --> B["Tạo token fixture, verify identity"]
    B --> C["Proxy / API client qua ZAP"]
    C --> D["Positive baseline với token hợp lệ"]
    D --> E["Negative tests: iss/aud/time/type"]
    E --> F["Negative tests: scope/role/object/tenant"]
    F --> G["Kiểm tra response và fixture/side effects"]
    G --> H["SAST correlation + manual triage"]
    H --> I["Redact evidence + cleanup + coverage"]
~~~

Trong các ca **token sai chữ ký/issuer/audience**, nên sử dụng **test client có token do issuer lab cung cấp**, quan sát kết quả qua ZAP proxy nếu cần. Không để ZAP tự phát hàng nghìn request với token vô hiệu, tránh gây rate limit, log noise hoặc lockout trên hệ thống chia sẻ.

### 18.4. Phát hiện mất phiên và kết quả “pass giả”

Một authenticated scan có thể tạo 0 alerts đơn giản vì:

- Token test đã hết hạn hoặc bị rotate.
- API trả 401 cho toàn bộ requests.
- ZAP có thể import endpoint nhưng **không thực thi được operation** cần dữ liệu.
- Tài khoản test thiếu scope để vào nhánh nghiệp vụ.
- Scanner đi sai tenant hoặc mất cookie/Authorization qua redirect.
- GraphQL/gRPC/WebSocket không nằm trong coverage của cấu hình quét hiện tại.

**Tiêu chí scan hoàn thành** không chỉ là số findings: phải có **tỷ lệ request vào được logic dự kiến**, coverage operation/role/scope và kết quả của các assertion bảo mật.

## 19. SAST: Semgrep và CodeQL giúp gì?

### 19.1. Cơ chế cần tìm trong source

| Nhóm code | Điểm review | Lỗi khả dĩ |
| --- | --- | --- |
| Token parsing | Decode vs verify, map claims | Tin payload chưa xác minh |
| JWT verifier config | Issuer, audience, allowed algorithms, key source | Cross-issuer/audience confusion |
| Introspection client | TLS, client auth, error handling, cache TTL | Fail-open khi IdP lỗi |
| Authentication middleware | Filter/interceptor, route matcher, gateway | Một endpoint bỏ qua authentication |
| Authority mapping | Scope/roles/permissions claims | Mapping sai token type hoặc string parsing |
| Method security | @PreAuthorize, guard hoặc policy engine | Role/scope check chỉ có ở UI |
| Object/tenant checks | Repository/service filter theo principal | BOLA hoặc tenant leakage |
| Refresh/revoke handling | Rotation, denylist, session lookup | Token cũ tiếp tục hoạt động trái policy |
| Async execution | Principal propagation, task/context | Lấy nhầm tenant/user ở job |

Một rule SAST báo **JWT.decode** hoặc **request.getHeader("X-User-Id")** chỉ cho biết có code cần kiểm tra, **không chứng minh** đường đó dùng làm quyết định bảo mật hoặc có thể đến được ở runtime.

### 19.2. Semgrep: rule đơn giản tìm chỗ decode JWT để review

Ví dụ khung rule cho Java dùng library có API **JWT.decode**:

~~~yaml
rules:
  - id: training.java.jwt-decode-review
    languages: [java]
    severity: WARNING
    message: "Review whether decoded JWT claims are verified before authorization"
    pattern: JWT.decode($TOKEN)
~~~

Rule được đưa ra để **phát hiện nơi decode cần xem xét**. Nếu code dùng decode để hiển thị thông tin không có giá trị bảo mật hoặc có verify ở nơi khác, đây có thể là FP của heuristic. Nếu code dùng thư viện verify khác hoặc token qua middleware, rule có thể không thấy. Cần **test positive/negative và phiên bản engine**, không dùng rule này để tự động khẳng định token bypass.

Ví dụ mã cần review:

~~~java
// Chỉ giải mã; KHÔNG đủ để ủy quyền request.
String subject = JWT.decode(token).getSubject();
~~~

Giải pháp không phải “đổi tên method decode”. Cần dùng **verifier được cấu hình đúng trust, issuer, audience, algorithm và expiry**, sau đó truyền **principal đã xác minh** cho code nghiệp vụ. API phải dùng security context của framework đã cấu hình phù hợp thay vì lấy trực tiếp claims chưa được verify.

### 19.3. CodeQL và dataflow

CodeQL có thể theo dõi dữ liệu từ **Authorization header, request parameter hoặc user-controlled fields** tới các API nhạy cảm, tùy query/language/framework. Với logic xác thực token, các lỗi là **missing validation/authorization**, nhiều khi không biểu diễn như một đường source→sink đơn giản.

Khi đọc finding:

1. **Source** là token chưa verify hay principal đã được middleware xác minh?
2. Có **validator** nào trước khi code đọc claims, và nó kiểm tra những trường nào?
3. Có đường exception/fallback cho phép **fail open** không?
4. Authority đã map scope/role đúng theo **issuer và token type** chưa?
5. Service có kiểm tra **ownership và tenant** khi dùng ID request không?
6. Có endpoint hoặc protocol path nào bypass filter/guard không?
7. Code path có chạy trong build/staging và dưới role đang test không?

Không giả định mọi query pack CodeQL hoặc Semgrep tự hiểu **IdP tenant config, distributed authorizer, opaque token introspection hay Spring custom filter**. Khi cần, bổ sung custom model/rules và test harness thực thi.

## 20. Ví dụ Java Spring Security: scope ở route, quyền ở service

Một API Spring có thể dùng **OAuth2 Resource Server** để verify JWT theo cấu hình. Đoạn sau minh họa **phân quyền ở mức endpoint**, chưa phải cấu hình hoàn chỉnh:

~~~java
@Configuration
class ApiSecurityConfig {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        return http
            .securityMatcher("/api/**")
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/api/orders")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth -> oauth
                .jwt(Customizer.withDefaults())
            )
            .build();
    }
}
~~~

**Quan trọng:** ví dụ giả định runtime có **Spring Security/OAuth2 Resource Server** và ánh xạ scope thành authority tiền tố **SCOPE_** theo cấu hình tương ứng. **Không coi đoạn code là đủ để chạy production**: còn cần thiết lập **issuer/JWKS trust, audience validator, thuật toán, CORS/CSRF theo kiến trúc, các matcher khác, error handling, security filter chains và kiểm thử quyền thực tế**. Nếu một API khác dùng session cookie hoặc endpoint web, chính sách CSRF có thể khác API bearer token thuần.

### 20.1. Không chỉ bảo vệ bằng URL pattern

Giả sử API có endpoint:

~~~java
@GetMapping("/api/orders/{id}")
public OrderView getOrder(@PathVariable String id,
                          Authentication authentication) {
    String userId = authentication.getName();
    return orderService.findOwnedOrder(id, userId);
}
~~~

Đây là **mã minh họa**: service **findOwnedOrder** phải thực sự dùng principal/tenant đã xác minh để ràng buộc truy vấn, thay vì chỉ **findById(id)** rồi trả tất cả trường. Nếu ứng dụng dùng service account, chia sẻ đơn hoặc nhiều tenant, guard phải phản ánh chính sách đó.

Một mapping route **hasAuthority("SCOPE_orders:read")** bảo vệ chức năng đọc ở mức coarse-grained, **không tự bảo đảm user chỉ đọc đơn mình sở hữu**. Phải kiểm tra ở domain/service/data layer với fixtures A/B.

### 20.2. Kiểm tra audience trong Spring

Cấu hình JWT verifier không nên dừng ở việc xác minh **JWT được ký bởi một issuer đúng**. Resource server phải xác minh **audience phù hợp API**, thông qua validator/cấu hình được framework hỗ trợ. Tùy version, cơ chế cấu hình có thể khác; cần xác minh API thực sự từ chối **token aud=billing-api-lab** khi gọi **orders-api-lab**.

**Không tự viết parser/chữ ký JWT nếu framework có verifier được bảo trì và đã kiểm thử.** Việc tự kiểm tra exp/alg/iss bằng chuỗi hoặc tự chọn key từ header mà không có thư viện xác minh đúng có thể tạo lỗ hổng mới.

## 21. False positive, false negative và scan health

### 21.1. Những nhầm lẫn thường gặp

| Quan sát | Kết luận vội | Cần xác minh |
| --- | --- | --- |
| JWT decode trả payload bất kỳ | “API chấp nhận token giả” | Decode cục bộ không phải resource server đã authorize |
| API trả 200 với token hết hạn | “Đã bypass exp” | Response có là dữ liệu protected hay trang login/public? |
| Token thiếu scope trả 403 | “Authorization đã an toàn” | Có thể 403 do tài khoản sai tenant/CSRF; cần positive đối chứng |
| Token B gọi đơn A được 200 | “Confirmed BOLA” | Body có phải dữ liệu riêng A và B không có quyền? |
| Token sai audience trả 401 | “Audience check hoạt động” | Token có chữ ký, issuer, thời gian hợp lệ và chỉ khác aud không? |
| Access token cũ còn hoạt động sau logout | “Revoke bug” | Contract có yêu cầu revoke ngay trước exp không? |
| API không có alerts | “API an toàn” | Scanner có token hợp lệ, đúng scope, data/role, đủ operations không? |
| CodeQL không báo thiếu role | “Mọi endpoint đã bảo vệ” | Có guard động/ngoài scope và dữ liệu runtime cần thử |
| Test GraphQL trả 200 | “Field nhạy cảm đã được cấp” | Xem GraphQL errors và field values |

### 21.2. False negative do phạm vi

Các khoảng trống phổ biến:

- Scanner không được cấp **scope nhạy cảm** hoặc tenant thích hợp.
- Chỉ test một **user token**, không có client credentials/admin/multi-tenant fixture.
- JWT test issuer không phát được **negative token hợp lệ về chữ ký nhưng sai aud/nbf**.
- Chưa kiểm tra **POST/PATCH** vì có side effect và không có sandbox.
- Chỉ quét REST, bỏ qua **GraphQL/gRPC/WebSocket**.
- Chỉ test khi token còn hạn, chưa chạy expiry/refresh/revocation.
- Gateway route được kiểm tra nhưng backend direct route không được đánh giá.
- Scan job lỗi hoặc token bị reset trong lúc quét.

Một báo cáo tốt phải ghi các ca **untested/excluded/blocked** riêng với **passed**, cùng nguyên nhân và owner.

## 22. Báo cáo test API token có thể kiểm chứng

### 22.1. Một finding nên có

| Trường | Nội dung |
| --- | --- |
| **Finding ID** | Mã nội bộ, loại validation/authorization |
| **Ứng dụng/build** | Service, commit, environment và version IdP/config |
| **Test identity** | User/client ID giả, role, tenant và scope; không lưu token |
| **Token fixture** | Loại token, issuer/audience/scopes/expiry condition theo nhãn test |
| **API operation** | Protocol, method, route, object ID giả |
| **Giả thuyết** | Thuộc tính bảo mật cần kiểm tra |
| **Đối chứng** | Token hợp lệ và kết quả kỳ vọng |
| **Negative test** | Chỉ khác điều kiện thử, response và side effect |
| **Observed evidence** | HTTP/gRPC/GraphQL result và fixture state đã redact |
| **Source evidence** | Validator, middleware, policy, guard, repository hoặc configuration |
| **Trạng thái** | Confirmed, FP, needs verification, untested, scan failure |
| **Risk/severity** | Tác động trong phạm vi đã xác minh, không phóng đại |
| **Khắc phục** | Sửa signature/issuer/aud/time/scope/ownership đúng tầng |
| **Regression** | Positive và negative assertions sau sửa |
| **Cleanup** | Thu hồi credential lab, reset fixture, xóa artifact không cần thiết |

### 22.2. Ví dụ ghi kết luận đúng mức

~~~text
Observed:
  LAB_TOKEN_WRONG_AUD nhận response HTTP 401 khi gọi
  GET /api/orders/order-a-1 ở build staging X.

Control:
  LAB_TOKEN_A_READ nhận HTTP 200 với order-a-1.

Token preparation:
  Cả hai token do issuer lab phát, còn hạn và có signature hợp lệ.
  Chỉ khác audience; kiểm chứng từ issuer test và cấu hình.

Inference:
  Resource API có dấu hiệu từ chối token không dành cho nó.

Verified:
  Trong những điều kiện đã test, token sai audience không được cấp dữ liệu.
  Không khẳng định mọi issuer/alg/token type đều đã được kiểm tra.

Cleanup:
  Lab session/token thu hồi theo policy; dữ liệu fixture giữ nguyên.
~~~

Nếu token sai audience được chấp nhận và trả dữ liệu protected, cần xác minh code path, policy của API và khả năng truy cập thực tế rồi mới ghi **confirmed audience-validation failure**.

## 23. Tích hợp SAST và DAST vào CI/CD

### 23.1. Thiết kế hai mức kiểm tra

| Giai đoạn | Nội dung | Khi nào chạy |
| --- | --- | --- |
| **Unit tests** | Audience/issuer/expiry validator, scope mapping, method guards | Mỗi PR |
| **SAST Semgrep/CodeQL** | Trust boundaries, decode-only review, authorization paths | Mỗi PR hoặc theo lịch |
| **Integration with test AS** | Valid/invalid issuer/aud/time/token type, introspection | Mỗi PR nếu hạ tầng hỗ trợ |
| **API authz fixtures** | User A/B, tenant A/B, field/operation rights | Mỗi PR hoặc theo phạm vi ưu tiên |
| **Authenticated DAST/ZAP** | API contract và hành vi runtime dưới roles được duyệt | Staging theo lịch hoặc trước release |
| **Refresh/revoke tests** | Token lifecycle, cache/clock/key rotation | Integration chuyên biệt theo lịch |
| **Cleanup/report gate** | Test tokens, fixture, artifact và coverage status | Mọi lần quét |

### 23.2. Quy trình CI logic

~~~mermaid
flowchart TD
    A["PR / scheduled security test"] --> B["Preflight lab + IdP + fixtures"]
    B --> C{"Scope, secret, network đã đúng?"}
    C -->|Không| X["BLOCKED: không tính PASS"]
    C -->|Có| D["SAST + validator unit tests"]
    D --> E["Phát token fixtures trong test AS"]
    E --> F["Positive authn baseline"]
    F --> G{"Baseline thành công đúng principal?"}
    G -->|Không| Y["SETUP_FAIL / AUTH_FAIL"]
    G -->|Có| H["Negative iss/aud/exp/nbf/type/scope"]
    H --> I["Object/tenant/field authorization tests"]
    I --> J["ZAP/API runtime checks đã duyệt"]
    J --> K["Triaging + kiểm tra side effect/coverage"]
    K --> L["Cleanup + revoke + redact"]
    L --> M["Policy gate"]
~~~

### 23.3. Ví dụ kế hoạch YAML mang tính khái niệm

~~~yaml
# Không phải GitHub Actions hay file cấu hình ZAP có thể chạy trực tiếp.
api_token_security:
  preflight:
    environment: isolated-staging
    test_issuer_only: true
    synthetic_data_only: true
    approved_hosts:
      - api.lab.example.test
      - idp.lab.example.test
    deny_external_egress: true
  token_fixtures:
    - valid_user_read
    - valid_user_write
    - expired
    - future_nbf
    - wrong_issuer
    - wrong_audience
    - id_token_not_access_token
  checks:
    - positive_authentication_baseline
    - signature_and_trust_configuration_review
    - expiration_and_not_before_enforcement
    - audience_and_token_type_enforcement
    - scope_and_role_authorization
    - object_and_tenant_isolation
    - record_scan_coverage_and_health
  cleanup:
    - revoke_test_tokens_as_policy_allows
    - reset_synthetic_fixtures
    - redact_auth_artifacts
  gate:
    fail_on_confirmed_policy_violation: true
    fail_on_required_test_incomplete: true
    do_not_convert_scan_failure_to_pass: true
~~~

**YAML này chỉ mô tả yêu cầu**, không tự chặn egress hay tạo token test. Công cụ CI thật phải thực hiện bằng cấu hình runner, authorization server test, secrets manager, framework, ZAP scripts/contexts và artifact ACL.

### 23.4. Tiêu chuẩn gate

| Status | Ý nghĩa | Xử lý |
| --- | --- | --- |
| **PASS** | Các test bắt buộc chạy trong scope, assertions đạt và cleanup hoàn tất | Tiếp tục theo policy |
| **SECURITY_FAIL** | Đã xác minh vi phạm xác thực token, expiry hoặc quyền | Chặn phát hành theo mức rủi ro/chính sách |
| **TEST_SETUP_FAIL** | Token fixture sai, IdP test không sẵn sàng, sai account | Không báo pass, sửa setup |
| **SCAN_FAILURE** | ZAP/tool/query/parser không hoàn thành | Điều tra lỗi công cụ |
| **PARTIAL/UNTESTED** | Thiếu một số operation/role/token class | Báo khoảng trống và owner |
| **NEEDS_TRIAGE** | Alert chưa có proof hoặc đối chứng | Review/kiểm chứng tiếp |
| **CLEANUP_FAIL** | Fixture/token/artifact chưa được xử lý theo policy | Dừng/giới hạn dùng chung lab |

**Việc token validation test 401 không có nghĩa mọi scope/owner test đều đạt**. Gate cần tách kiểm tra **token validity**, **authorization policy**, **scan health** và **cleanup**.

## 24. Bài thực hành tổng hợp: API đơn hàng giả

### 24.1. Bối cảnh

Nhóm kiểm thử sở hữu ứng dụng **orders-api-lab** chạy ở **127.0.0.1**, issuer test riêng và dữ liệu đơn hàng tổng hợp:

~~~text
API:
  GET  /api/me
  GET  /api/orders/{id}
  POST /lab/orders       (fake DB + reset)
  GET  /api/admin/audit  (log giả)

Accounts:
  user-a-lab / tenant-a-lab
  user-b-lab / tenant-a-lab
  user-c-lab / tenant-b-lab
  admin-lab  / tenant-a-lab

Fixtures:
  order-a-1 thuộc user-a-lab
  order-b-1 thuộc user-b-lab
  order-c-1 thuộc user-c-lab

Issuer:
  https://idp.lab.example.test/realm/api-lab
Audience:
  orders-api-lab
Scopes:
  orders:read, orders:write (theo hợp đồng lab)
~~~

Không có thanh toán, email hay dữ liệu thật. Mọi token negative do **IdP test** cấp; người học không tự tạo token từ credential của người dùng khác.

### 24.2. Các bài tập

**Bài 1 — Phân loại token.** Điền bảng loại access/ID/refresh/opaque/JWT, mục đích, audience và nơi API phải validate. Giải thích vì sao ID token không tự được chấp nhận tại orders API.

**Bài 2 — Lập ma trận validation.** Đặt các ca positive hợp lệ và negative hết hạn, chưa tới nbf, wrong issuer, wrong audience, ID token; đảm bảo mỗi fixture chỉ khác biến đang kiểm tra.

**Bài 3 — Quyền trên object.** Xác minh token A đọc order-a-1 thành công, token B không đọc order-a-1, token tenant B không thấy dữ liệu tenant A. Ghi **body và trạng thái fixture**, không chỉ status.

**Bài 4 — Quyền chức năng.** Trong fake DB, token chỉ read không tạo được đơn; token có write tạo được fixture riêng theo policy. Thiết kế cleanup và giới hạn số record.

**Bài 5 — SAST.** Tìm điểm parse/verify token, cấu hình JWKS và route guard; kiểm tra service/repository có ràng buộc owner/tenant. Viết một finding có bằng chứng hoặc một false positive có giải thích.

**Bài 6 — ZAP.** Proxy API client qua ZAP trong scope lab, ghi các request hợp lệ và không hợp lệ, bảo vệ Authorization header trong artifact. Xác minh scanner không bị biến thành run chỉ có 401.

**Bài 7 — Lifecycle.** Với IdP test hỗ trợ revocation, thực hiện revoke trên token thử và đo khoảng thời gian API từ chối theo hợp đồng. Nếu hệ thống chỉ có JWT có hiệu lực tới exp, ghi rõ không có yêu cầu revoke tức thì.

**Bài 8 — CI gate.** Lập pipeline gồm unit, SAST, integration token test, authenticated DAST, triage, coverage và cleanup. Phân biệt Security Fail với token fixture sai hoặc scanner timeout.

### 24.3. Biểu mẫu nghiệm thu

| Mục | Bằng chứng |
| --- | --- |
| Phạm vi | API/IdP host, owner và quyền kiểm thử được duyệt |
| Token types | Access/ID/refresh, JWT/opaque, trust registry |
| Validation | iss/aud/signature/alg/time/type theo policy |
| Positive baseline | Token hợp lệ truy cập đúng dữ liệu và role |
| Negative cases | Token hết hạn/sai audience/issuer và nguyên nhân đã cô lập |
| Scope/role | Đọc/ghi/admin đúng quyền, không thực hiện side effect thật |
| Object/tenant | User B không thấy dữ liệu A, tenant khác bị chặn |
| SAST | Semgrep/CodeQL findings, mã validator, guard và giới hạn |
| DAST | ZAP/API test requests, response, không leak token |
| Scan health | Mọi job và endpoint/role bắt buộc đã thực hiện |
| Lifecycle | TTL, revoke/refresh nếu nằm trong scope |
| Cleanup | Token/fixture/artifact được thu hồi/reset/giới hạn lưu |
| Kết luận | PASS/FAIL/PARTIAL/NEEDS_TRIAGE minh bạch |

## 25. Các lỗi diễn giải phổ biến

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| “JWT decode thành công nghĩa token hợp lệ.” | Decode không phải verify chữ ký, issuer, audience, thời gian hay quyền. |
| “Token ký hợp lệ thì có thể gọi tất cả API cùng IdP.” | Mỗi API cần audience phù hợp và policy scope riêng. |
| “Scope read nghĩa được xem mọi object.” | Cần kiểm tra owner/tenant và quyền chia sẻ ở resource. |
| “Có token thì đã đăng nhập đúng user.” | Client token có thể đại diện ứng dụng, token có thể sai loại/issuer hoặc đã hết hạn. |
| “ID token gọi resource API giống access token.” | Hai loại token phục vụ mục đích và đối tượng nhận khác. |
| “Không có exp là hợp lệ mãi.” | Phải theo profile/chính sách; thiếu claim bắt buộc có thể phải bị từ chối. |
| “iat đủ để kiểm tra hết hạn.” | iat là thời gian phát hành, không thay exp/max-age policy. |
| “Sau logout JWT phải lập tức bị từ chối ở mọi hệ thống.” | Phải xác định revocation model, TTL và chính sách của hệ thống. |
| “HTTP 401 chứng minh tất cả validator đều đúng.” | Chỉ biết request bị từ chối; cần cô lập biến và đối chứng. |
| “HTTP 200 chứng minh API cho phép thao tác.” | Có thể là lỗi trong body hoặc không có side effect. |
| “ZAP không có alerts nên scope/token bảo mật.” | Có thể thiếu identity, role, operation, negative fixtures hoặc scanner lỗi. |
| “Chỉ cần check scope ở frontend.” | Resource API phải enforce quyền phía server, kể cả gọi trực tiếp. |
| “Tin X-User-Id từ client là đủ.” | Danh tính phải đến từ principal đã xác thực, không từ header tùy ý. |
| “Một Semgrep/CodeQL finding là exploit confirmed.” | Cần kiểm tra guard/config, runtime reachability và hành vi với fixture. |
| “Thử aud bằng JWT tự sửa payload là đủ.” | Chữ ký bị sai, không cô lập audience; phải dùng issuer test phù hợp. |

## 26. Câu hỏi tự đánh giá

**Câu 1.** Một JWT có ba phần và payload chứa role=ADMIN. API có thể tin role ngay sau khi base64 decode không?

**Câu 2.** Token có chữ ký hợp lệ của cùng IdP nhưng audience dành cho billing API. Orders API có thể cho phép dùng token đó không?

**Câu 3.** Tại sao token sai chữ ký và sai audience cùng lúc không chứng minh audience check đã hoạt động?

**Câu 4.** Sự khác nhau giữa exp, nbf và iat là gì?

**Câu 5.** Một token có orders:read dùng để GET order của người khác. Cần kiểm tra thêm điều kiện nào?

**Câu 6.** Vì sao một ID token thường không được dùng trực tiếp thay access token để gọi resource API?

**Câu 7.** Tại sao HTTP 200 với GraphQL có thể không có nghĩa operation đã được cấp quyền?

**Câu 8.** Một token JWT còn hạn tiếp tục hoạt động sau local logout. Khi nào đây là lỗi?

**Câu 9.** Với opaque token, introspection trả active=true. API có thể bỏ kiểm tra audience/scope không?

**Câu 10.** Nếu ZAP chỉ thu HTTP 401 vì token hết hạn, báo cáo “0 findings” có được coi DAST pass không?

**Câu 11.** Token A có role USER và scope orders:write. Điều này có cho phép A đổi ownerId của đơn thuộc B không?

**Câu 12.** Tại sao cần test account A/B và tenant A/B riêng biệt?

**Câu 13.** Key rotation/JWKS lỗi: resource API có nên âm thầm bỏ signature validation để duy trì availability không?

**Câu 14.** Điều gì cần làm trước khi kết luận một rule Semgrep cảnh báo JWT.decode là true positive?

**Câu 15.** API trả 403 cho POST của token read-only. Có đủ để khẳng định không có side effect không?

**Câu 16.** Một API chỉ nhận token qua HTTPS và có CSP trên trang frontend. Có thể bỏ authorization ở backend không?

### Gợi ý đáp án

1. Không. Decode chỉ đọc dữ liệu; cần verify chữ ký/trust/claims và quyền.
2. Không, trừ khi audience và chính sách của resource thực sự cho phép, được xác định rõ; không suy từ cùng issuer.
3. Vì server có thể từ chối ngay do chữ ký sai, chưa tới bước audience.
4. exp là thời điểm hết hạn, nbf là sớm nhất được dùng, iat là thời điểm phát hành; clock skew là policy riêng.
5. Owner, tenant, quyền chia sẻ, role và chính sách field/object; scope read không tự cho đọc mọi object.
6. ID token dành cho OIDC client xác minh danh tính, còn access token dành cho resource/API theo audience/scope riêng.
7. GraphQL có thể trả HTTP 200 với mảng errors hoặc dữ liệu một phần; cần xem field và quyền resolver.
8. Khi trái policy revocation đã được công bố/triển khai, ví dụ phải từ chối sau revoke trước exp.
9. Không. Cần validate đối tượng nhận, quyền, client/subject và các điều kiện tài nguyên theo hợp đồng.
10. Không. Đó là auth failure hoặc partial/untested; cần identity preflight và coverage.
11. Không. Quyền ghi phải ràng buộc object, tenant và các field được phép.
12. Để đối chứng BOLA/tenant isolation với token còn hạn và principal đúng; tránh FP do token sai.
13. Không. Phải fail closed và theo policy dự phòng đáng tin; không tắt validation.
14. Xem code path có quyết định security không, có verify ở middleware/service không, và có test runtime phù hợp.
15. Chưa đủ. Cần kiểm tra fake database/queue/event và trạng thái fixture sau request.
16. Không. HTTPS/CSP có vai trò riêng; server-side authentication và authorization vẫn bắt buộc.

**Ghi nhớ:** kiểm thử token API không dừng ở việc có **Authorization: Bearer** hay một JWT đọc được. Quy trình đúng là **xác minh nguồn/chữ ký/issuer/audience/token type → kiểm tra exp/nbf và trạng thái vòng đời → ánh xạ principal/scope/role → thực thi quyền tại operation, object, field và tenant → đo hành vi với token và fixture có đối chứng**. Sử dụng **Semgrep/CodeQL** để review code và cấu hình, **ZAP/API client** để kiểm chứng runtime, chỉ dùng **issuer và dữ liệu lab được phép**, và luôn phân biệt **test đạt, finding xác nhận, cảnh báo cần triage và khoảng trống coverage** trước khi cho CI/CD pass.
