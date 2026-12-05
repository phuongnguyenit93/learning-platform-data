# Điều kiện phát hành token trong OAuth 2.0: trọng tâm opaque access token

Trong OAuth 2.0, **token issuance** là quá trình **Authorization Server (AS)** xem xét một yêu cầu hợp lệ, kiểm tra client, authorization grant và chính sách cấp quyền rồi quyết định **có phát hành access token hay không, phát hành cho tài nguyên nào, với quyền gì và trong bao lâu**. Phát hành token không đơn giản là sinh một chuỗi ngẫu nhiên: đây là điểm kiểm soát bảo mật trước khi một ứng dụng được phép gọi Resource Server.

Với **opaque access token**, chuỗi token không tự công khai thông tin về người dùng, scope hoặc hạn dùng. Authorization Server thường lưu trạng thái/metadata liên quan và cung cấp **token introspection** (RFC 7662) để Resource Server biết token còn hoạt động không. Vì vậy, **điều kiện phát hành** cần được thiết kế cùng **điều kiện xác minh**, thu hồi, cache và khả năng chịu lỗi. Token được cấp sai audience hoặc scope không thể trở nên an toàn chỉ nhờ có endpoint introspection.

Bài học giải thích rõ các điều kiện phải xét trước khi Authorization Server cấp opaque access token, những khác biệt giữa các loại authorization grant, cách phát hành và lưu trạng thái, cùng những lỗi cần từ chối ngay từ thời điểm cấp.

## 1. “Được phát hành” có nghĩa là gì?

Hãy xét ứng dụng `Orders Portal` muốn gọi `Orders API` thay mặt một nhân viên. Yêu cầu cấp token hợp lệ cần trả lời được ít nhất các câu hỏi:

1. **Ai gửi yêu cầu?** Client nào, đã được đăng ký và xác thực/nhận diện phù hợp chưa?
2. **Căn cứ cấp quyền là gì?** Authorization code, refresh token, client credentials hay một grant được hỗ trợ khác?
3. **Chủ thể nào được đại diện?** Người dùng, tài khoản dịch vụ hoặc một chủ thể khác theo đúng ngữ nghĩa của grant?
4. **Quyền nào thực sự được cho phép?** Scope nào nằm trong quyền của grant và chính sách hiện tại?
5. **Token dành cho ai?** Audience/resource nào được phép nhận token, chẳng hạn riêng `orders-api`?
6. **Token có hiệu lực trong bao lâu và dưới ràng buộc nào?** TTL, phiên, tổ chức, tenant, client và sender constraint nếu có?
7. **Có điều kiện từ chối không?** Grant bị thu hồi, tài khoản bị khóa, client bị vô hiệu, nguy cơ cao hoặc dữ liệu không thể xác minh?

Khi các điều kiện cần thiết đạt, AS mới phát hành token với metadata và trạng thái được lưu nhất quán. Resource Server vẫn phải kiểm tra lại token và quyền truy cập ở mỗi request; **phát hành thành công không phải quyền truy cập vĩnh viễn hay quyền truy cập mọi API**.

### 1.1. Phân biệt xác thực, cấp quyền và xác minh

| Hoạt động | Thành phần chủ yếu | Câu hỏi cần giải quyết |
|---|---|---|
| Xác thực người dùng | Identity Provider hoặc chức năng xác thực của AS | Người dùng là ai, đã chứng minh danh tính như thế nào? |
| Xác thực/nhận diện client | Authorization Server | Client nào đang gọi, có chứng minh danh tính được theo loại client không? |
| Cấp authorization grant | Authorization Server | Client được yêu cầu tài nguyên nào theo sự đồng ý và chính sách? |
| **Phát hành access token** | **Authorization Server** | Grant và client còn hợp lệ không; token nên có quyền, audience và TTL nào? |
| Xác minh opaque access token | Resource Server với introspection của AS | Token có `active=true`, đúng audience, scope và thời hạn không? |
| Ủy quyền trên dữ liệu nghiệp vụ | Resource Server | Chủ thể có quyền đọc đơn hàng hoặc sửa giao dịch cụ thể này không? |

Trong OpenID Connect (OIDC), **ID token** thường phục vụ việc client biết kết quả đăng nhập; không dùng ID token thay access token để gọi API. **Refresh token** phục vụ việc xin access token mới qua token endpoint, không phải access token có thời hạn dài.

## 2. Bộ điều kiện phát hành: kiểm tra theo từng lớp

Thứ tự dưới đây là **mô hình kiểm soát thiết kế**, không phải thuật toán duy nhất do RFC bắt buộc. Mục tiêu là tránh tình trạng một yêu cầu được chấp thuận dù thiếu thông tin hoặc vi phạm một ràng buộc quan trọng.

### Điều kiện 1. Yêu cầu đúng giao thức và đúng endpoint

AS cần kiểm tra yêu cầu tới đúng endpoint, đúng HTTP method và định dạng cần thiết. Với token endpoint OAuth 2.0, request thường là `POST` có body `application/x-www-form-urlencoded` và `grant_type` được hỗ trợ. Phân tích tham số chặt chẽ, chống tham số lặp gây nhập nhằng, giới hạn kích thước request và không chấp nhận giá trị không hợp lệ.

Không cấp access token chỉ vì một request chứa `client_id` hoặc một chuỗi giống authorization code. Cần có **authorization grant hợp lệ** theo cơ chế mà server đã cấu hình.

### Điều kiện 2. Client được đăng ký và được phép dùng grant

AS xác định `client_id` và cấu hình client:

- Client có tồn tại, đang hoạt động và được phép dùng `grant_type` được yêu cầu không?
- Client là **confidential** hay **public**? Với confidential client, phương thức xác thực có đúng cấu hình (ví dụ `client_secret_basic`, private_key_jwt hoặc mTLS) không?
- Client có bị chặn, bị thu hồi thông tin xác thực hoặc vượt chính sách giới hạn truy cập token endpoint không?
- Với client công khai, có nhận diện đúng client gắn với authorization code/refresh token hay không? **`client_id` tự thân không phải bí mật**, nên không thay thế bằng chứng sở hữu token hay điều kiện an toàn của grant.

Không chấp nhận một client tự chuyển sang grant bị cấm chỉ vì hệ thống token endpoint có triển khai kỹ thuật tương ứng.

### Điều kiện 3. Authorization grant thực sự hợp lệ

Grant là căn cứ để AS cấp token, không phải dữ liệu chỉ do client tự tuyên bố. AS phải kiểm tra **đúng điều kiện của từng grant**:

- **Authorization Code:** code chưa hết hạn/chưa dùng, thuộc đúng client và redirect URI, PKCE hợp lệ; grant, phiên và consent vẫn được phép theo chính sách.
- **Refresh Token:** refresh token thuộc client, còn hiệu lực, chưa bị thu hồi/tiêu thụ, đủ điều kiện theo chính sách rotation hoặc sender constraint, và grant liên quan còn hợp lệ.
- **Client Credentials:** confidential client xác thực đúng, được phép hành động bằng danh tính của chính nó và yêu cầu đúng các scope/resource đã được cấp cho client. Không tự gán một người dùng chỉ vì client có tên tương tự tài khoản.
- **Grant mở rộng:** như token exchange hoặc JWT bearer assertion chỉ hoạt động nếu AS hỗ trợ và kiểm tra toàn bộ ràng buộc của giao thức được chọn. Không coi một assertion có chữ ký hợp lệ là đủ nếu issuer, audience, subject hoặc quyền trao đổi không phù hợp.

Trong thiết kế mới, **không dùng Resource Owner Password Credentials grant (password grant)**; OAuth 2.0 Security Best Current Practice (RFC 9700) yêu cầu không sử dụng grant này vì buộc client xử lý mật khẩu người dùng và làm suy yếu các kiểm soát xác thực hiện đại.

### Điều kiện 4. Quyền cấp còn hiệu lực

Ngay cả khi grant có định dạng hợp lệ, AS có thể phải từ chối khi **client bị vô hiệu, consent bị thu hồi, grant bị kết thúc, tài khoản hoặc tổ chức bị khóa** hay quy tắc rủi ro không cho phép. Chính sách cần xác định rõ trạng thái tài khoản/phiên nào có ảnh hưởng đến token issuance.

Ví dụ một authorization code được cấp trước khi quản trị viên khóa tài khoản. Nếu chính sách yêu cầu khóa tài khoản phải chặn cấp token mới, token endpoint phải kiểm tra trạng thái hiện tại; không chỉ dựa vào dữ liệu đã lưu lúc cấp code.

### Điều kiện 5. Scope và audience không vượt quyền

- **Scope** mô tả quyền được cấp như `orders:read`, `orders:write`.
- **Audience/resource** xác định Resource Server nào được sử dụng access token, như `orders-api`.
- **Chính sách nghiệp vụ/tenant** xác định các hạn chế sâu hơn, ví dụ client chỉ được truy cập dữ liệu trong tenant đã cấp quyền.

Yêu cầu phát hành phải được giới hạn bởi **giao của quyền grant, cấu hình client, chính sách người dùng và chính sách resource**. Một scope được client gửi lên không tự trở thành quyền được chấp thuận. Nếu API yêu cầu audience và AS không thể xác định đúng resource, cần từ chối hoặc yêu cầu thông tin hợp lệ thay vì phát hành token dùng cho “mọi API”.

RFC 8707 định nghĩa tham số `resource` để client chỉ rõ Resource Server mục tiêu; cú pháp, khả năng hỗ trợ và quy tắc từ chối như `invalid_target` phụ thuộc trường hợp triển khai. AS nên phát hành token với một hoặc một tập audience giới hạn đúng yêu cầu thực tế.

### Điều kiện 6. Thời hạn và ràng buộc bảo mật

AS cần chọn **access token lifetime** phù hợp với loại client, mức nhạy cảm API, khả năng thu hồi và chiến lược cache. Ví dụ 5–15 phút có thể phù hợp một hệ thống, nhưng **OAuth 2.0 không bắt buộc giá trị TTL chung**.

Nếu policy yêu cầu sender-constrained access token như **mTLS-bound** hoặc **DPoP-bound token**, AS phải xác định khóa/chứng thư được liên kết, ghi metadata ràng buộc và bảo đảm Resource Server biết cách xác minh bằng chứng sở hữu. Việc chỉ thêm trường `cnf` nhưng Resource Server bỏ qua kiểm tra proof không tạo ra sender constraint có hiệu lực.

### Điều kiện 7. Phát hành và lưu trạng thái thành công

AS chỉ trả token khi đã tạo được **giá trị khó đoán**, thiết lập trạng thái/metadata đúng, lưu dữ liệu cần thiết và commit những cập nhật quan trọng. Không trả token “thành công” khi kho token chưa thể bảo đảm token tra cứu được, hoặc khi việc tiêu thụ authorization code/refresh token chưa nhất quán.

Đây là điều kiện đặc biệt quan trọng với opaque token: Resource Server sẽ dựa vào introspection để biết trạng thái, audience, scope và hạn dùng. Token đã trả cho client nhưng chưa được lưu/replicate đúng có thể bị API từ chối bất thường.

## 3. Ma trận điều kiện theo loại OAuth 2.0 grant

| Loại grant | Căn cứ cấp token | Kiểm tra bắt buộc nổi bật | Chủ thể của access token |
|---|---|---|---|
| Authorization Code + PKCE | Code sinh sau authorization request hợp lệ | Client/redirect URI/PKCE, code một lần, grant, scope/resource | Thường là người dùng được ủy quyền |
| Refresh Token | RT của grant trước | Client binding, trạng thái RT/grant, expiry, rotation/sender constraint, quyền còn lại | Theo ngữ nghĩa grant, thường tiếp tục quyền được ủy quyền |
| Client Credentials | Client tự xác thực | Chỉ confidential client phù hợp, grant được phép, quyền dịch vụ | Client/danh tính dịch vụ, không mặc nhiên là người dùng |
| Token Exchange (RFC 8693) | Token hiện có và quyền trao đổi của bên gọi | Subject token, client, actor/delegation, target resource, quyền không vượt policy | Theo ngữ nghĩa delegation/impersonation được AS chấp thuận |
| JWT Bearer Assertion (RFC 7523) nếu hỗ trợ | Assertion có chữ ký từ bên tin cậy | Issuer, audience token endpoint, signature, `exp`, replay, subject | Theo cấu hình trust và grant |

**Lưu ý:** không phải mọi Authorization Server đều hỗ trợ đủ các grant. Một grant không được hỗ trợ phải bị từ chối; sự hiện diện của tham số đúng tên không làm grant trở nên hợp lệ.

## 4. Sơ đồ quyết định phát hành

Luồng sau minh họa một token endpoint có thể thực thi các điều kiện:

```mermaid
flowchart TD
    A[Nhận POST token request] --> B{Cú pháp và grant_type hợp lệ?}
    B -->|Không| X[Từ chối theo lỗi OAuth phù hợp]
    B -->|Có| C{Client đã được nhận diện / xác thực phù hợp?}
    C -->|Không| X
    C -->|Có| D{Client được phép dùng grant này?}
    D -->|Không| X
    D -->|Có| E{Grant hợp lệ, chưa dùng, chưa bị thu hồi?}
    E -->|Không| X
    E -->|Có| F{Scope, audience và chính sách cho phép?}
    F -->|Không| X
    F -->|Có| G{Thời hạn và ràng buộc token xác định được?}
    G -->|Không| X
    G -->|Có| H[Tạo opaque token ngẫu nhiên và metadata]
    H --> I{Lưu / commit trạng thái thành công?}
    I -->|Không| Y[Lỗi dịch vụ; không phát hành token]
    I -->|Có| J[Trả access_token, token_type, expires_in, scope nếu có]
```

Phân biệt **lỗi yêu cầu/grant không hợp lệ** với **lỗi cơ sở dữ liệu hoặc AS không sẵn sàng**. Không gộp mọi trường hợp thành `invalid_grant` vì client sẽ coi phiên đã hết hạn và buộc người dùng đăng nhập lại dù thực chất là sự cố tạm thời.

## 5. Ví dụ: phát hành opaque token bằng Authorization Code + PKCE

Giả sử người dùng đăng nhập vào `Orders Portal`. Client được đăng ký với AS và có quyền yêu cầu `orders:read` cho `Orders API`. AS cấp authorization code sau khi người dùng hoàn tất xác thực/consent theo chính sách.

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant C as Orders Portal (Client)
    participant A as Authorization Server
    participant S as Token/Grant Store
    participant R as Orders API
    C->>A: /authorize + client_id, scope, resource, PKCE, state
    A->>U: Xác thực người dùng và consent nếu cần
    U-->>A: Hoàn tất
    A-->>C: Authorization code + state
    C->>A: POST /token, code + code_verifier
    A->>A: Kiểm tra client, code một lần, PKCE, grant, quyền
    A->>S: Tạo opaque token AT1 + metadata và commit
    S-->>A: Thành công
    A-->>C: AT1, token_type=Bearer, expires_in=600
    C->>R: GET /orders + Bearer AT1
    R->>A: POST /introspect (xác thực Orders API)
    A-->>R: active=true, aud, scope, exp, sub...
    R->>R: Kiểm tra audience, scope, quyền dữ liệu
    R-->>C: Phản hồi API theo quyền
```

Trong request đổi code sau đây, giá trị trong dấu `<...>` chỉ là placeholder:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&client_id=orders-web&code=<single-use-authorization-code>&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&code_verifier=<original-pkce-verifier>
```

Đây là ví dụ **public client** dùng PKCE. Nếu client là **confidential**, nó còn phải xác thực với AS qua phương thức đã đăng ký; không được chỉ dựa vào `client_id`.

AS có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "AT-opaque-unpredictable-value",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read"
}
```

**Vì sao request được chấp nhận?** Code được phát hành đúng client, PKCE khớp, grant chưa bị thu hồi, scope `orders:read` được phép, audience đúng Orders API, và AS đã tạo/lưu trạng thái token thành công.

**Vì sao không có `refresh_token`?** Phát hành refresh token là quyết định riêng; không phải mọi client hoặc grant đều đủ điều kiện. Nếu AS cấp refresh token, client cần đáp ứng chính sách bảo vệ token và chống replay tương ứng.

### 5.1. Dữ liệu phát hành có thể được lưu như thế nào?

Một bản ghi nội bộ **minh họa** (không phải cấu trúc JSON được OAuth 2.0 bắt buộc):

```json
{
  "token_fingerprint": "<server-side-HMAC-or-hash>",
  "token_type": "access_token",
  "issuer": "https://auth.example.test",
  "client_id": "orders-web",
  "subject_id": "user-123",
  "grant_id": "grant-456",
  "audience": ["https://api.example.test/orders"],
  "scope": ["orders:read"],
  "issued_at": 1796400000,
  "expires_at": 1796400600,
  "status": "ACTIVE"
}
```

AS cần sinh token opaque bằng **CSPRNG có entropy cao**, chẳng hạn 256 bit ngẫu nhiên như một lựa chọn thiết kế; không xây token từ user ID, timestamp hoặc số tăng dần. Nếu token có entropy đủ lớn, lưu HMAC/băm phù hợp để tra cứu có thể giảm tác động khi dữ liệu server bị lộ. Token thô vẫn là **bearer credential** cần bảo vệ ở client và trên đường truyền.

### 5.2. Vì sao cần kiểm tra audience ngay khi cấp?

Nếu AS cấp một token `orders:read` nhưng không ràng buộc audience, một API khác có thể vô tình chấp nhận token đó khi cũng thấy scope `read`. Đây là rủi ro **cross-resource token reuse**. Phát hành token đúng `audience` tạo điều kiện để Resource Server ngăn token được sử dụng ở API ngoài mục đích.

Ví dụ AS cấp token cho `Orders API`, rồi client thử dùng nó tại `Payments API`. Dù token còn hạn và đúng chữ ký/đang `active`, **Payments API phải từ chối** vì audience không khớp, bất kể client đăng nhập hợp lệ.

## 6. Ví dụ: phát hành token bằng Client Credentials

Một dịch vụ xử lý batch `warehouse-sync` cần đọc thông tin tồn kho, không có người dùng tương tác. AS có thể dùng **client credentials grant** để cấp access token cho danh tính dịch vụ.

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <warehouse-sync-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=inventory%3Aread&resource=https%3A%2F%2Fapi.example.test%2Finventory
```

Authorization Server chỉ phát hành khi:

1. Client là confidential client có credential hợp lệ và đang được phép hoạt động.
2. `client_credentials` nằm trong danh sách grant được cấp cho client.
3. Scope `inventory:read` và resource `Inventory API` được phép theo cấu hình của client.
4. Không có chính sách chặn, credential không bị thu hồi và các điều kiện ràng buộc được đáp ứng.
5. AS lưu trạng thái opaque access token thành công; token được cấp với thời hạn phù hợp.

Một kết quả minh họa:

```json
{
  "access_token": "AT-opaque-service-credential",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "inventory:read"
}
```

Không tự động gắn `sub=user-123` hoặc vai trò của người dùng vào token này. Chủ thể token theo **ngữ nghĩa client credentials** là client/danh tính dịch vụ; việc ánh xạ thành `sub` hay metadata khác phụ thuộc profile của AS. Theo OAuth 2.0, phản hồi client credentials grant thông thường **không bao gồm refresh token**; client có thể tự xác thực để xin access token mới.

## 7. Ví dụ: cấp access token mới từ refresh token

Client nhận refresh token hợp lệ từ một grant trước đó. Khi access token sắp hết hạn, client gọi token endpoint:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=<RT1>&scope=orders%3Aread
```

AS cần xác minh RT thuộc đúng client, grant còn hiệu lực, không vượt scope/resource ban đầu, không hết hạn hoặc bị thu hồi. Nếu áp dụng **rotation**, AS còn cần đảm bảo RT chưa bị tiêu thụ. Nếu áp dụng **sender constraint**, AS xác minh proof sở hữu khóa/chứng thư phù hợp.

Nếu hợp lệ, AS có thể cấp access token mới và một RT mới:

```json
{
  "access_token": "AT2-opaque-unpredictable-value",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read",
  "refresh_token": "RT2-opaque-unpredictable-value"
}
```

**Không được phát hành access token mới** khi RT bị thu hồi, đã hết hạn hoặc grant bị chấm dứt. Mọi access token mới phải tiếp tục tuân thủ audience, scope, hạn dùng và chính sách tại thời điểm cấp. Việc có RT hợp lệ không cho phép đổi sang audience hoặc scope ngoài quyền đã được chấp thuận.

RFC 9700 yêu cầu **public client** sử dụng refresh token rotation hoặc sender-constrained refresh token để phát hiện replay. Với rotation, AS phải chuyển RT cũ sang trạng thái đã tiêu thụ và lưu RT mới **một cách nguyên tử** nhằm tránh hai request đồng thời đều thành công từ cùng RT cũ.

## 8. Điều kiện về TTL, thu hồi và thời điểm quyền có hiệu lực

**Phát hành tại thời điểm T** không đảm bảo token sẽ còn hợp lệ tại T+1. AS có thể thu hồi token, người dùng có thể bị khóa, grant có thể hết hạn hoặc token đạt giới hạn thời gian.

### 8.1. Chọn thời hạn có kiểm soát

Ví dụ chính sách nội bộ cho `Orders API`:

| Ngữ cảnh | TTL minh họa | Lý do cân nhắc |
|---|---:|---|
| Opaque access token đọc đơn hàng thông thường | 10 phút | Giới hạn tuổi token nhưng không gây refresh quá dày |
| Opaque access token cho thao tác rủi ro cao | 2 phút | Thu hẹp cửa sổ sử dụng token đã lộ |
| Token dịch vụ cho batch ngắn | 5 phút | Hạn chế credential khi job kết thúc |
| Refresh token của phiên người dùng | Theo hạn tuyệt đối/idle của phiên, ví dụ 7 ngày/24 giờ | Duy trì trải nghiệm nhưng phải có rotation/thu hồi |

Các giá trị trên **không phải TTL chuẩn bắt buộc**. Hạn càng ngắn càng tăng số lượt gọi token endpoint và đòi hỏi quản lý lỗi/refresh đồng thời tốt hơn. Hạn càng dài càng kéo dài rủi ro khi credential bị lộ.

### 8.2. Thu hồi token sau khi phát hành

OAuth 2.0 Token Revocation (RFC 7009) hỗ trợ client yêu cầu thu hồi token. Authorization Server cũng có thể vô hiệu token do chính sách nội bộ, sự kiện an ninh hoặc thay đổi trạng thái grant.

Với opaque access token, Resource Server có thể introspect và nhận `active:false` khi token bị thu hồi. Tuy nhiên, nếu Resource Server **cache** kết quả `active:true` trong 30 giây, token vừa thu hồi vẫn có thể được chấp nhận trong phần TTL còn lại. Điều kiện phát hành cần đi kèm **mục tiêu thu hồi có thể đo được**, không thể chỉ dựa vào việc AS hỗ trợ revoke.

### 8.3. Ranh giới kiểm tra của Resource Server

Ví dụ yêu cầu introspection từ Orders API:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
```

Phản hồi minh họa:

```json
{
  "active": true,
  "client_id": "orders-web",
  "sub": "user-123",
  "aud": "https://api.example.test/orders",
  "scope": "orders:read",
  "exp": 1796400600
}
```

AS có trách nhiệm bảo vệ introspection endpoint, xác thực/phân quyền bên gọi và chỉ trả metadata phù hợp. API có trách nhiệm kiểm tra `active`, audience, scope, hạn dùng và quyền trên đơn hàng cụ thể. Một token vừa phát hành thành công vẫn **không đủ** để API trả `200 OK` nếu người dùng thiếu quyền trên đơn hàng được yêu cầu.

## 9. Giả mã kiểm tra phát hành tại Authorization Server

Đoạn sau minh họa các lớp kiểm tra. Đây là **pseudocode khái niệm**, không phải implementation production; mỗi grant cần thêm các bước giao thức, lưu trữ và xử lý lỗi riêng.

```text
issue_access_token(request):
    validate_token_endpoint_request_format(request)

    client = authenticate_or_identify_client(request)
    if client is invalid:
        return invalid_client_or_invalid_request_as_applicable

    if not client.active or not client.allows(request.grant_type):
        return unauthorized_client

    grant = validate_grant_for_client(request, client)
    if not grant.valid:
        return invalid_grant_or_specific_grant_error

    if grant.revoked or policy_denies_current_context(grant, client):
        return invalid_grant_or_authorization_denial

    requested = parse_scope_and_resource(request)
    effective = intersect_authorized_permissions(
        grant.permissions,
        client.allowed_permissions,
        resource_policy(requested.resource),
        current_subject_policy(grant.subject)
    )
    if not target_and_scopes_allowed(requested, effective):
        return invalid_scope_or_invalid_target

    restrictions = decide_ttl_and_sender_constraints(
        client, grant, requested.resource, current_risk_context
    )
    if restrictions cannot be enforced:
        return authorization_denial

    BEGIN TRANSACTION
        atomically_consume_grant_material_if_required(grant)
        secret = cryptographically_secure_random_token()
        persist_token_state_and_metadata(
            hash(secret), client, grant, effective, restrictions
        )
    COMMIT

    return no_store_token_response(
        access_token=secret,
        token_type="Bearer",
        expires_in=restrictions.access_token_ttl,
        scope=effective.scope
    )
```

**Các bất biến quan trọng:**

- AS không cấp token vượt scope/resource được cho phép.
- Token chỉ có hiệu lực trong thời hạn và ràng buộc đã định.
- Một authorization code chỉ được tiêu thụ một lần; việc dùng lại refresh token đã rotation phải được nhận diện theo chính sách.
- Nếu giao dịch phát hành chưa thành công, AS không trả một token mà Resource Server không thể xác minh.
- Metadata của token liên kết đúng issuer, client, chủ thể/grant và trạng thái để việc thu hồi/introspection có ý nghĩa.

Với triển khai phân tán, cần giao dịch, compare-and-swap hoặc cơ chế tương đương để nhiều instance AS không xử lý cùng một authorization code/refresh token thành nhiều lượt phát hành trái phép.

## 10. Các trường hợp phải từ chối phát hành

| Yêu cầu/sự cố | Vì sao từ chối? | Lỗi OAuth hoặc xử lý phù hợp |
|---|---|---|
| Thiếu `grant_type` hoặc body sai cấu trúc | Yêu cầu không hợp lệ | `invalid_request` |
| `grant_type` không được server hỗ trợ | Server không triển khai loại grant | `unsupported_grant_type` |
| Client không được phép dùng grant này | Vi phạm cấu hình client | `unauthorized_client` |
| Confidential client đưa credential sai | Không xác thực được client | `invalid_client` |
| Authorization code hết hạn, sai client hoặc đã dùng | Grant không hợp lệ | `invalid_grant` |
| `code_verifier` không khớp challenge của code | Không đạt kiểm tra PKCE | Từ chối trao đổi code theo lỗi tương ứng, thường `invalid_grant` |
| Refresh token hết hạn/bị thu hồi/đã tiêu thụ | Không còn căn cứ phát hành | `invalid_grant`; xử lý replay nếu cần |
| Scope ngoài quyền grant | Không được tự nâng quyền | `invalid_scope` hoặc từ chối theo hợp đồng |
| Resource/audience không được hỗ trợ hoặc không được phép | Token sẽ hướng tới đích sai | Có thể `invalid_target` theo RFC 8707 |
| Tài khoản hoặc grant bị khóa theo chính sách | Không còn quyền phát hành | Từ chối theo grant/chính sách, không tạo token |
| Kho token không truy cập được | Không thể kiểm tra hoặc commit an toàn | Lỗi dịch vụ tạm thời; **không** tự phát hành token |

Một số lỗi OAuth có mã HTTP/phần body cụ thể tùy endpoint và giao thức. Không cố gán một mã duy nhất cho mọi loại từ chối. **Lỗi AS/DB không đồng nghĩa authorization grant sai**: trả `invalid_grant` cho timeout có thể khiến client xóa phiên hợp lệ và đột ngột bắt người dùng đăng nhập lại.

## 11. Phát hành an toàn trong hệ thống phân tán

Điều kiện phát hành không dừng ở logic `if` trong một instance AS. Token được phát hành chính xác khi các thành phần lưu trạng thái và giám sát có thể duy trì các thuộc tính bảo mật đã cam kết.

### 11.1. Tính nhất quán và commit

Một Authorization Server có nhiều instance cần bảo đảm:

- Mọi instance cùng nhìn thấy authorization code đã tiêu thụ, refresh token đã rotation hoặc grant bị thu hồi.
- Việc kiểm tra `ACTIVE` rồi đánh dấu `CONSUMED` diễn ra nguyên tử, tránh cấp hai access token/RT mới từ một RT cũ do race condition.
- Bản ghi token và metadata được commit trước khi trả response thành công.
- Đọc introspection không trả trạng thái cũ vượt giới hạn nhất quán mà chính sách chấp nhận.

Các cách triển khai có thể gồm transaction database, atomic compare-and-swap, khóa phân tán được quản lý đúng hoặc một lớp token store hỗ trợ thao tác nguyên tử. Cần lựa chọn theo hệ thống thực tế, không ngầm tin rằng mọi cache đều nhất quán.

### 11.2. Bảo vệ token endpoint

Token endpoint cần TLS, xác thực client phù hợp, kiểm soát rate, chống brute force, giới hạn request, quan sát lỗi, và **không log credential thô**. Response chứa bearer access token cần được đánh dấu không lưu cache ngoài ý muốn, ví dụ `Cache-Control: no-store` và `Pragma: no-cache`.

Nếu dùng **DPoP/mTLS-bound token**, token endpoint phải xác minh proof hoặc certificate theo cơ chế hỗ trợ và Resource Server phải kiểm tra sender constraint tương ứng; một số client sẽ không thể dùng cơ chế này nếu không giữ khóa an toàn.

### 11.3. Khả năng chịu lỗi

Khi kho token không khả dụng hoặc AS không xác minh được grant, hệ thống nên **fail closed** tại điểm phát hành: không cấp token chưa được xác minh. Client có thể retry giới hạn với backoff/jitter theo chính sách nhưng phải lưu ý authorization code dùng một lần hoặc RT đã rotation có thể đã được tiêu thụ trước khi kết nối bị ngắt.

Ở phía Resource Server, nếu introspection thất bại, chỉ dùng kết quả cache dương **còn hạn** nếu chính sách cho phép; không tự biến timeout thành `active:true`, không tự kéo dài TTL. Nếu không thể xác minh, cần từ chối an toàn và trả lỗi dịch vụ phù hợp, ví dụ `503 Service Unavailable` theo hợp đồng.

## 12. Tình huống thực tế: quyền đọc đơn hàng và quyền thanh toán

Một nền tảng bán hàng có `Orders API` và `Payments API`, cùng một Authorization Server cấp **opaque access token**. Client `operations-web` có consent `orders:read`, chưa có quyền `payments:create`.

| Bước | Yêu cầu/điều kiện | Quyết định của AS/API |
|---|---|---|
| 1 | Người dùng đăng nhập, client xin `orders:read` cho `orders-api` | AS cấp code khi client, xác thực và consent hợp lệ |
| 2 | Client đổi code đúng PKCE, code chưa dùng | AS cấp opaque AT1 với `aud=orders-api`, `scope=orders:read` |
| 3 | Client dùng AT1 gọi `GET /orders` | Orders API introspect, kiểm tra audience, scope và quyền đơn hàng; cho phép khi đủ quyền |
| 4 | Client dùng AT1 gọi `POST /payments` | Payments API từ chối do audience/scope không hợp lệ |
| 5 | Client yêu cầu token mới cho `payments-api` với `payments:create` nhưng chưa có grant | AS từ chối hoặc yêu cầu quy trình cấp quyền mới phù hợp |
| 6 | Quản trị viên thu hồi grant `orders:read` | AS ngăn phát hành token mới từ grant; vô hiệu AT liên quan theo chính sách |
| 7 | Orders API còn cache introspection dương 15 giây | Có thể tiếp tục chấp nhận token cũ trong phần TTL còn lại |
| 8 | Token store gặp lỗi khi cấp token | AS không phát hành token; trả lỗi tạm thời thay vì bỏ qua kiểm tra |

Tình huống này làm rõ hai thời điểm kiểm soát: **AS kiểm soát phạm vi quyền ngay khi phát hành**, còn **Resource Server kiểm soát hiệu lực và quyền thực tế lúc truy cập**. Hai thời điểm cần đồng bộ chính sách nhưng không thể thay thế nhau.

## 13. Checklist thiết kế điều kiện phát hành opaque token

Trước khi triển khai hoặc kiểm thử Authorization Server, hãy xác minh:

1. **Client:** mọi client có `client_id` riêng, trạng thái rõ ràng, phương thức xác thực hợp lệ và danh sách grant được phép.
2. **Grant:** code một lần, đúng redirect URI và PKCE; refresh token được kiểm tra trạng thái/ràng buộc; client credentials grant chỉ dành cho client phù hợp.
3. **Consent và trạng thái:** grant, tài khoản, tenant và quyền theo chính sách phải được kiểm tra trước khi cấp token mới.
4. **Scope:** access token không được mang quyền vượt grant, cấu hình client và resource policy.
5. **Audience:** token phải được phát hành cho Resource Server cụ thể; API đích kiểm tra audience.
6. **Thời hạn:** TTL access token phù hợp với rủi ro; không nhầm hạn của access token và refresh token.
7. **Randomness và bí mật:** dùng CSPRNG, bảo vệ token bearer, hạn chế lưu token thô và không ghi vào log/URL.
8. **Lưu trạng thái:** phát hành và commit dữ liệu token/grant nhất quán trước khi trả success.
9. **Thu hồi:** có chính sách revoke, chặn phát hành sau khi grant bị thu hồi và xử lý ảnh hưởng đến access token đã cấp.
10. **Introspection:** Resource Server xác minh `active`, `aud`, `scope`, thời hạn và quyền nghiệp vụ; endpoint introspection được bảo vệ.
11. **Caching:** giới hạn TTL cache trạng thái dương theo yêu cầu thu hồi, không chấp nhận dữ liệu đã quá hạn.
12. **Khả năng chịu lỗi:** phân biệt lỗi OAuth với timeout/5xx; fail closed khi không thể xác minh/commit; có giám sát latency, issuance failure và revocation lag.
13. **Replay:** nếu cấp refresh token cho public client, có rotation hoặc sender constraint; vận hành phát hiện token đã dùng lại.
14. **Kiểm toán:** ghi sự kiện cấp token gắn với client, grant, policy decision, issuer/resource và metadata an toàn, tránh lộ access/refresh token.

## 14. Những hiểu lầm cần tránh

**“Client đăng nhập thành công thì AS phải cấp token cho mọi API.”** Sai. Xác thực danh tính chỉ là một điều kiện; AS phải xét grant, consent, scope, audience và chính sách của tài nguyên.

**“Có authorization code là đổi được token bao nhiêu lần cũng được.”** Sai. Authorization code có hạn ngắn, gắn với client/redirect URI và được sử dụng một lần; PKCE giúp bảo vệ quá trình đổi code.

**“Client gửi `scope=admin` thì token mới tự có quyền admin.”** Sai. AS chỉ được cấp quyền nằm trong grant và chính sách thực tế.

**“Token opaque là chuỗi ngẫu nhiên nên không cần metadata.”** Sai. AS cần trạng thái, client/grant, scope, audience, hạn dùng để introspection và thu hồi có ý nghĩa.

**“Một token `active:true` có thể dùng cho mọi Resource Server.”** Sai. Audience giới hạn đích token; mỗi API phải kiểm tra quyền của chính mình và chính sách dữ liệu.

**“Refresh token luôn được phát hành cùng access token.”** Sai. Phát hành RT là tùy chọn và yêu cầu chính sách bảo vệ credential riêng.

**“Hết hạn token được quyết định bởi đồng hồ của client.”** Sai. Authorization Server/Resource Server xác minh thời hạn dựa trên dữ liệu tin cậy; client chỉ dự đoán thời điểm cần làm mới.

**“Chỉ cần AS đã revoke token thì mọi API lập tức chặn.”** Sai. Introspection cache và dữ liệu phân tán có thể tạo khoảng trễ; thiết kế phải đo và giới hạn trễ thu hồi.

**“Lỗi database thì có thể cấp token tạm cho hệ thống hoạt động.”** Sai. Không có bằng chứng grant/trạng thái hợp lệ hoặc không commit được bản ghi thì không được phát hành token.

## 15. Kết luận

**Điều kiện phát hành** là điểm quyết định chính sách của Authorization Server: token chỉ được cấp khi **client hợp lệ, authorization grant đúng, quyền và audience được cho phép, hạn dùng/ràng buộc được xác định và trạng thái được lưu nhất quán**. Với opaque access token, việc phát hành còn thiết lập dữ liệu để Resource Server có thể xác minh hiệu lực qua introspection và để hệ thống thu hồi token khi cần.

Thiết kế an toàn đòi hỏi kết nối **điểm phát hành** với **điểm sử dụng**: scope và audience được giới hạn từ đầu, Resource Server kiểm tra quyền theo từng request, thời hạn/caching phù hợp với yêu cầu thu hồi, và AS từ chối phát hành khi không thể xác minh hoặc commit. Nhờ vậy, token phát hành đúng mục đích và vẫn có thể được kiểm soát trong suốt vòng đời.

**Tài liệu chuẩn tham khảo:** RFC 6749 (OAuth 2.0 Authorization Framework), RFC 6750 (Bearer Token Usage), RFC 7009 (Token Revocation), RFC 7523 (JWT Authorization Grants), RFC 7636 (PKCE), RFC 7662 (Token Introspection), RFC 8693 (Token Exchange), RFC 8707 (Resource Indicators), RFC 9449 (DPoP) và RFC 9700 (OAuth 2.0 Security Best Current Practice).
