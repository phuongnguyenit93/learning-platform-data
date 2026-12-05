# Token rotation là gì trong OAuth 2.0 và hệ thống opaque token?

> **Chương:** Rotation  
> **Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
> **Mục tiêu:** Hiểu **token rotation** là việc thay thế credential theo vòng đời có kiểm soát; phân biệt **refresh token rotation**, việc phát hành **access token mới**, thu hồi token, expiration và rotation của khóa/Client secret. Có khả năng thiết kế luồng refresh an toàn với **opaque token**, token family, phát hiện dùng lại, transaction nguyên tử, đa thiết bị, concurrency, introspection, caching và xử lý sự cố.

## 1. Token rotation là gì?

**Token rotation** là cơ chế **thay thế một token bằng token mới** theo một sự kiện hoặc chính sách được định nghĩa trước. Trong OAuth 2.0, ngữ cảnh quan trọng nhất thường là **refresh token rotation**: khi Client dùng refresh token hợp lệ để xin access token mới, Authorization Server (AS) có thể cấp **refresh token kế tiếp** và **vô hiệu hóa refresh token vừa được sử dụng**.

Ví dụ minh họa:

~~~text
Ban đầu:
  Access token:  AT-1  (hạn dùng 15 phút)
  Refresh token: RT-1  (đang hợp lệ)

Client refresh thành công bằng RT-1:
  Nhận access token mới:  AT-2
  Nhận refresh token mới: RT-2

AS cập nhật:
  RT-1 -> used / invalidated
  RT-2 -> active

Lần refresh kế tiếp:
  Client phải dùng RT-2, không dùng RT-1.
~~~

Cơ chế này **giảm khả năng kẻ tấn công tiếp tục dùng một refresh token đã bị đánh cắp mà không bị phát hiện**. Khi một refresh token cũ xuất hiện lại sau khi đã được dùng, AS có thể nhận ra dấu hiệu **replay/reuse** và áp chính sách vô hiệu hóa token family.

Điểm cần ghi nhớ:

- **Rotation không phải mã hóa token** và không tự biến token thành proof-of-possession.
- **Rotation không đồng nghĩa expiration**: token có thể bị vô hiệu hóa **trước hạn** khi đã được thay.
- **Rotation không tự đồng nghĩa thu hồi mọi access token cũ**: cần phân biệt chính sách vòng đời của access token và refresh token.
- **Không phải mọi request API đều phải rotate token**. Refresh token thường quay vòng khi được sử dụng ở token endpoint; API request tới Resource Server dùng access token để truy cập tài nguyên.
- **Không phải mọi OAuth flow đều có refresh token**. Trong client_credentials, Client thường có thể xin access token mới bằng Client authentication phù hợp mà không cần refresh token.

### 1.1. Vì sao chủ đề rotation quan trọng với opaque token?

Trong module này, opaque access token thường là chuỗi khó đoán mà Resource Server (RS) không tự giải mã. AS nắm giữ trạng thái **active, client, scope, audience, expiration, revocation** trong kho đáng tin cậy và RS kiểm tra qua **introspection**.

Tương tự, refresh token có thể là **opaque reference credential** được AS liên kết với một grant/token family. Chính vì AS có trạng thái trung tâm, hệ thống có thể:

1. Biết refresh token nào là **phiên bản hiện hành**.
2. Đánh dấu token cũ **đã sử dụng**.
3. Phát hiện token cũ **bị trình lại**.
4. Vô hiệu hóa một token family khi nghi có replay.
5. Ghi lại sự kiện mà không lưu raw token vào log.
6. Trả trạng thái phù hợp cho Client và RS theo hợp đồng OAuth.

**Quan trọng:** không dùng việc token có định dạng opaque làm lý do bỏ qua chống replay. Một chuỗi ngẫu nhiên rất khó đoán **vẫn có thể bị đánh cắp rồi sử dụng lại**.

## 2. Phân biệt các thuật ngữ dễ nhầm

| Thuật ngữ | Ý nghĩa | Thường áp dụng ở đâu? |
|---|---|---|
| **Refresh token rotation** | Mỗi lần refresh hợp lệ, phát refresh token kế tiếp và vô hiệu hóa refresh token vừa dùng | AS token endpoint |
| **Access token renewal** | Cấp access token mới khi token cũ gần hết hạn/hết hạn | AS và OAuth Client |
| **Access token replacement** | Thay access token cũ bằng token mới theo policy; có thể đi kèm revoke token cũ | AS và RS |
| **Token revocation** | Chủ động làm credential không còn hiệu lực trước expiration | AS revocation endpoint/trạng thái |
| **Token expiration** | Token tự hết hiệu lực tại mốc thời gian | AS/RS |
| **Token family** | Chuỗi/thế hệ refresh token thuộc cùng một grant hoặc quan hệ rotation | Kho trạng thái AS |
| **Token reuse / replay** | Trình lại credential đã được dùng, tiêu thụ hoặc vô hiệu hóa | AS / hệ thống phòng vệ |
| **Grant termination** | Hủy hoặc làm mất hiệu lực quyền ủy quyền | AS; có thể ảnh hưởng nhiều token |
| **Client secret rotation** | Thay credential xác thực OAuth Client | Client registry/AS |
| **Signing key rotation** | Thay khóa ký/xác minh JWT hoặc assertion | AS/RS/Client tùy profile |
| **Introspection cache rotation/invalidation** | Làm mới hoặc vô hiệu hóa metadata cache của RS | Resource Server |

**“Rotation” luôn cần nêu rõ đối tượng đang quay vòng.** Việc đổi khóa JWT không đồng nghĩa refresh token rotation; việc một access token tự hết hạn không chứng minh refresh token đã được thay thế.

### 2.1. Phát hành token mới có tự làm token cũ vô hiệu không?

**Không thể kết luận chung.**

Ví dụ khi Client dùng refresh token hợp lệ:

~~~text
Trước refresh:
  Access token A: active, exp=09:15
  Refresh token R1: active

Sau refresh lúc 09:10:
  Access token B: active, exp=09:25
  Refresh token R2: active
  Refresh token R1: invalidated

Access token A:
  Có thể tiếp tục active đến 09:15
  HOẶC bị AS thu hồi theo chính sách riêng.
~~~

Refresh token R1 bị vô hiệu hóa do rotation **không tự buộc** access token A phải mất hiệu lực. Nếu sản phẩm cần “chỉ một access token hiện hành”, đó là **chính sách access token/session riêng** và có thể ảnh hưởng request đang chạy, cache introspection và tính sẵn sàng.

### 2.2. Rotation và thời hạn là hai lớp khác nhau

Một refresh token có thể còn trước expiration nhưng đã được sử dụng thành công; khi đó nó **không còn là phiên bản hiện hành**.

~~~text
R1 issued_at  = 09:00
R1 expires_at = 17:00

09:10: Client dùng R1 để đổi lấy R2.
09:10: R1 chuyển sang USED/INVALID.

09:11: Bên khác trình lại R1.
       Dù chưa tới 17:00, R1 KHÔNG được đổi token lần nữa.
~~~

Điều kiện **now < exp** là cần nhưng **không đủ** cho refresh token rotation.

## 3. Các thành phần tham gia và trách nhiệm

~~~mermaid
flowchart LR
    C["OAuth Client"] -->|"HTTPS POST refresh_token grant"| A["Authorization Server"]
    A -->|"Đọc và cập nhật token family"| S[("Token State Store")]
    A -->|"AT mới và RT kế tiếp"| C
    C -->|"HTTPS + access token"| R["Resource Server"]
    R -->|"Introspection có caller authentication"| A
    A -->|"active, exp, scope, aud"| R
~~~

| Thành phần | Nhiệm vụ |
|---|---|
| **OAuth Client** | Giữ refresh token an toàn, gọi refresh đúng lúc, thay token lưu trữ atomically, tránh refresh đồng thời |
| **Authorization Server** | Xác thực Client/grant, kiểm tra refresh token, rotate nguyên tử, kiểm soát family và reuse detection |
| **Token store** | Lưu current generation, trạng thái consumed/revoked, hạn, scope, audience, version và dữ liệu chống replay |
| **Resource Server** | Chỉ nhận access token đúng audience/scope; introspect, tôn trọng exp và revocation |
| **Introspection cache** | Giảm tải AS nhưng không kéo dài hiệu lực token và không bỏ qua trạng thái mới theo SLO |
| **Security/operations** | Giám sát reuse, điều tra credential theft, điều chỉnh retention, xử lý sự cố |

Refresh token **không nên được gửi tới Resource API**. Resource Server dùng access token để ra quyết định quyền. Việc Client phải rotate refresh token thuộc tương tác **Client–AS**, không được hiểu rằng RS nhận refresh token rồi tự phát access token mới.

## 4. Luồng refresh token rotation cơ bản

Giả sử một confidential Client đã nhận access token AT-1 và refresh token RT-1 sau một OAuth grant hợp lệ.

### 4.1. Trình tự thành công

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant A as Authorization Server
    participant S as Token Family Store
    participant R as Resource Server

    Note over C,S: R1 là refresh token hiện hành
    C->>A: POST /token: grant_type=refresh_token, refresh_token=R1
    A->>A: Xác thực Client theo đăng ký, kiểm tra grant
    A->>S: Tra R1 và khóa/kiểm tra phiên bản family
    S-->>A: R1 ACTIVE, chưa hết hạn, đúng Client
    A->>A: Kiểm tra scope/audience/policy và sinh AT-2, R2
    A->>S: Transaction: R1 USED, R2 ACTIVE, current=R2
    S-->>A: Commit thành công
    A-->>C: access_token=AT-2, refresh_token=R2, expires_in
    C->>C: Lưu R2 an toàn, ngừng sử dụng R1
    C->>R: Authorization Bearer AT-2
    R->>A: Introspection AT-2
    A-->>R: active, exp, aud, scope
    R->>R: Kiểm tra token và quyền tài nguyên
~~~

Đây là mô hình minh họa. Chi tiết triển khai có thể khác về grant, Client authentication, sender-constraining, transaction và cách trình phản hồi. **Điểm bất biến là R1 không được tiếp tục cấp thêm token sau lần tiêu thụ hợp lệ**, trừ khi hệ thống dùng một profile kiểm soát ngoại lệ có bảo vệ chống replay tương đương.

### 4.2. Ví dụ HTTP tại token endpoint

Request:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.vn
Authorization: Basic <CONFIDENTIAL_CLIENT_CREDENTIALS>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=refresh_token&refresh_token=RT1_PLACEHOLDER
~~~

Response thành công minh họa:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "AT2_OPAQUE_REFERENCE_EXAMPLE",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders:read",
  "refresh_token": "RT2_OPAQUE_REFERENCE_EXAMPLE"
}
~~~

**Không log raw values** của access_token hoặc refresh_token. Các giá trị trong ví dụ chỉ là placeholder.

Theo OAuth 2.0, một phản hồi refresh thành công có thể chứa refresh token mới; **nếu AS cấp refresh token mới thì Client phải bỏ token cũ và thay bằng token mới** theo [RFC 6749, mục 6](https://www.rfc-editor.org/rfc/rfc6749#section-6). Với **refresh token rotation**, việc phát hành R2 và vô hiệu hóa R1 là hành vi cốt lõi.

### 4.3. Tại sao cần cập nhật nguyên tử?

Nếu AS thực hiện từng bước rời rạc:

~~~text
1. Kiểm tra R1 active.
2. Cấp R2, trả Client.
3. Sau đó mới đánh dấu R1 used.
~~~

thì một request thứ hai có thể dùng lại R1 trong lúc bước 3 chưa hoàn tất, dẫn tới **hai nhánh token đều có thể hợp lệ**.

Luồng cần một ranh giới transaction:

~~~text
Nếu R1 vẫn là phiên bản active/hiện hành
    -> chuyển R1 thành used
    -> tạo R2 active
    -> chuyển current generation sang R2
    -> commit tất cả
Ngược lại
    -> không phát token dựa trên R1
~~~

**Chỉ trả phản hồi thành công sau khi trạng thái được commit đủ nhất quán.**

## 5. Token family là gì?

Một **token family** là cấu trúc quản lý các phiên bản refresh token nối tiếp nhau thuộc cùng một quan hệ cấp quyền hoặc chuỗi rotation.

~~~text
Grant G-42 / token family F-42

RT-1 (USED) --> RT-2 (USED) --> RT-3 (ACTIVE)
  g=1             g=2             g=3

Access token cấp qua các lượt:
  AT-1            AT-2            AT-3
~~~

AS có thể lưu:

~~~yaml
refresh_token_family:
  family_id: "F-42"
  client_id: "order-web"
  grant_id: "G-42"
  subject: "user-42"
  allowed_audiences: ["orders-api"]
  allowed_scopes: ["orders:read"]
  current_generation: 3
  current_token_lookup_key: "<HMAC_OF_RT3>"
  status: "active"
  created_at: "2030-01-01T09:00:00Z"
  absolute_expires_at: "2030-02-01T09:00:00Z"
  inactivity_expires_at: "2030-01-08T09:10:00Z"

refresh_token_records:
  - generation: 1
    state: "used"
  - generation: 2
    state: "used"
  - generation: 3
    state: "active"
~~~

Đây là **schema tham khảo**, không phải schema bắt buộc của RFC. AS có thể dùng cấu trúc ít trường hơn hoặc nhiều trường hơn nhưng phải đáp ứng các bảo đảm của rotation.

### 5.1. Tại sao không chỉ lưu refresh token hiện tại?

Nếu AS xóa sạch RT-1 ngay khi cấp RT-2 và không còn dấu vết nào, một lần trình lại RT-1 có thể chỉ xuất hiện như **token không tìm thấy**. AS không nhất thiết biết đó là **reuse của token thuộc một family đang hoạt động**.

Muốn phát hiện replay, thường cần giữ **dấu vết có kiểm soát** hoặc một dạng **version/family reference/deny state** trong khoảng thời gian phù hợp.

Ví dụ:

~~~text
lookup RT-1
   -> record tồn tại, state=used, family=F-42
   -> nhận biết đây là refresh token đã tiêu thụ
   -> xử lý theo chính sách phát hiện reuse
~~~

Không bắt buộc giữ nguyên raw token. Một khóa tra cứu **HMAC/digest** đủ an toàn có thể giúp nhận diện khi token cũ được trình lại.

### 5.2. Family có cần một token hiện hành duy nhất không?

Trong một luồng rotation tuần tự, **chỉ nên có một refresh token active hiện hành** trong cùng một family tại một thời điểm, trừ khi profile có ngoại lệ được định nghĩa rõ.

Nếu một người dùng đăng nhập trên laptop và điện thoại, có thể có **hai grants/families độc lập**, mỗi family có một refresh token hiện hành.

~~~text
User-42
  Laptop: Family F-L -> RT-L3 ACTIVE
  Phone:  Family F-P -> RT-P8 ACTIVE
~~~

**Không gộp mọi thiết bị thành một family** nếu không có nhu cầu và chính sách đặc biệt, vì rotation ở một thiết bị sẽ vô tình làm thiết bị khác mất khả năng refresh.

### 5.3. Quản lý lineage và thế hệ

Các trường thường hữu ích:

| Trường | Mục đích |
|---|---|
| **family_id / grant_id** | Nhóm token và phạm vi vô hiệu hóa |
| **generation** | Theo dõi thứ tự rotation |
| **parent_token_id** | Xác định token tiền nhiệm |
| **state** | active/used/revoked/expired |
| **issued_at / used_at** | Lịch sử vòng đời |
| **expires_at** | Hạn riêng của credential |
| **client_id / subject** | Binding Client và chủ thể |
| **scopes / audiences** | Quyền không bị mở rộng qua refresh |
| **version / etag** | Bảo vệ cập nhật đồng thời |
| **replay_detected_at** | Tín hiệu an ninh khi token cũ được dùng lại |

Dùng identifier an toàn và phân quyền truy cập dữ liệu; không ghi raw token vào event hoặc metrics.

## 6. Trạng thái vòng đời và chuyển trạng thái

Một state machine khái niệm:

~~~mermaid
stateDiagram-v2
    [*] --> Active: Refresh token phát hành
    Active --> Used: Refresh hợp lệ, cấp token kế tiếp
    Active --> Revoked: Client/AS revoke
    Active --> Expired: Hết hạn
    Used --> ReplayDetected: Token cũ được trình lại
    Used --> Purged: Hết thời gian lưu bằng chứng
    ReplayDetected --> FamilyInvalidated: Chính sách xử lý reuse
    FamilyInvalidated --> [*]
    Revoked --> [*]
    Expired --> [*]
    Purged --> [*]
~~~

**Chỉ trạng thái Active hiện hành** được phép tạo token kế tiếp. **Used, Revoked, Expired** phải không được tự quay lại Active do thao tác cập nhật sai.

### 6.1. Các bất biến cần giữ

1. **Không có hai lần tiêu thụ thành công của cùng một refresh token** để sinh hai nhánh hợp lệ độc lập.
2. **Refresh token dùng rồi không được tái sử dụng** như credential còn active.
3. **Client/grant binding không thay đổi tùy ý** giữa các thế hệ.
4. **Scope/audience không vượt quyền được ủy quyền** ban đầu và policy hiện hành.
5. **Không vượt hạn tuyệt đối của grant/family** nếu policy áp giới hạn đó.
6. **Cập nhật family/token trạng thái phải atomically**.
7. **Dùng lại token cũ tạo tín hiệu an toàn** để AS áp reuse-detection policy.
8. **Không hồi sinh family đã bị revoke** do replication, restore hoặc lost update.
9. **Không trả token mới** khi transaction rotate thất bại.

### 6.2. Vì sao sử dụng token cũ hai lần nguy hiểm?

Nếu RT-1 có thể tạo nhiều refresh token mới:

~~~text
               RT-2 -> Client thật
RT-1 --------<
               RT-2-ATTACKER -> Attacker
~~~

AS khó xác định “nhánh nào đúng” nếu cả hai đều được phát hành hợp lệ. Token rotation cần **ràng buộc lần sử dụng và đánh dấu phiên bản hiện hành**, không chỉ sinh chuỗi token ngẫu nhiên mới rồi trả cho bên gọi.

## 7. Reuse detection: phát hiện refresh token bị trình lại

**Reuse detection** là phần quan trọng nhất của refresh token rotation theo hướng chống replay.

### 7.1. Kịch bản bị đánh cắp

~~~text
09:00  Client giữ RT-1.
09:05  Attacker đánh cắp bản sao RT-1.
09:10  Client dùng RT-1, nhận RT-2; RT-1 -> used.
09:11  Attacker dùng lại RT-1.
09:11  AS phát hiện RT-1 đã được tiêu thụ.
~~~

AS có thể xác định có **ít nhất một bên** đang giữ token không hợp lệ, nhưng thường **không thể chắc chắn bên nào là Client hợp pháp** nếu các bên đều dùng bearer refresh token.

### 7.2. Hành động an toàn khi phát hiện reuse

Một chính sách thường được khuyến nghị:

~~~text
Reuse RT-1 của family F-42
  -> Reject request dùng RT-1.
  -> Đánh dấu family F-42 compromised/invalidated.
  -> Làm RT-2 (token active hiện hành) không còn dùng để refresh.
  -> Yêu cầu Client thực hiện authorization/grant phù hợp để phục hồi.
  -> Ghi sự kiện an ninh không chứa raw token.
~~~

Đối với public Client, [RFC 9700 — OAuth 2.0 Security BCP](https://www.rfc-editor.org/rfc/rfc9700) trình bày refresh token rotation như một cách phát hiện replay; khi reuse xảy ra, AS thường cần **vô hiệu hóa refresh token hiện hành của family** vì không thể biết bên nào đang sở hữu token hợp lệ.

**Không chỉ trả invalid_grant cho RT-1 rồi để RT-2 tiếp tục hoạt động một cách vô điều kiện** nếu thiết kế đòi hỏi phát hiện xâm phạm family; làm vậy có thể để attacker đang giữ phiên bản mới tiếp tục refresh.

### 7.3. Attacker dùng token trước Client thì sao?

~~~text
09:05  Attacker lấy RT-1 và dùng nó trước.
09:05  AS rotate RT-1 -> RT-2-ATTACKER.
09:06  Client thật thử RT-1.
09:06  AS thấy RT-1 đã USED.
~~~

AS phát hiện reuse nhưng **không thể kết luận Client thật là bên dùng RT-1 đầu tiên**. Do đó, cơ chế phản ứng thường phải **vô hiệu hóa cả family** để chặn cả nhánh đang active.

Đây là điểm khác với mật khẩu được nhập sai nhiều lần: **một credential cũ từng hợp lệ đã được sử dụng lần hai** là tín hiệu có thể liên quan replay, nhưng không phải lúc nào cũng chứng minh tấn công; lỗi mạng và concurrency cũng có thể gây ra.

### 7.4. Reuse detection có ngăn mọi kiểu đánh cắp không?

**Không.** Nếu attacker nắm Client và luôn lấy refresh token hiện hành trước khi Client sử dụng, hoặc chiếm cả private key/sender proof, rotation có thể không phát hiện ngay.

Rotation giúp **phát hiện hai bên sử dụng không đồng bộ cùng chuỗi token**, chứ không bảo đảm mọi trường hợp xâm nhập đều được phát hiện.

Cần kết hợp:

- Bảo vệ token tại Client và AS.
- TLS, chống log credential.
- Scope/audience tối thiểu.
- Refresh token binding với Client.
- Sender-constrained refresh token khi profile hỗ trợ.
- Thời hạn tuyệt đối, inactivity timeout và revocation.
- Quan sát bất thường, incident response.

## 8. RFC 9700 và yêu cầu với refresh token cho public Client

Trong OAuth 2.0 Security Best Current Practice ([RFC 9700](https://www.rfc-editor.org/rfc/rfc9700)), refresh token phát hành cho **public Client** phải được bảo vệ chống replay bằng một trong các cơ chế như:

1. **Sender-constrained refresh token:** token được ràng buộc mật mã với một Client key/instance và AS xác minh bằng chứng sở hữu khi sử dụng; hoặc
2. **Refresh token rotation:** token cũ bị vô hiệu hóa sau khi dùng, AS theo dõi liên kết token để phát hiện reuse.

Điều này **không có nghĩa mọi public Client chắc chắn phải được cấp refresh token**. AS có thể **không phát refresh token** nếu rủi ro hoặc chính sách không cho phép.

### 8.1. Public Client và client_secret

Với browser/mobile app, một shared secret nhúng trong ứng dụng có thể bị trích xuất. Do đó, **đưa client_secret vào SPA/mobile không làm refresh token trở thành sender-constrained**.

Nếu AS cấp refresh token cho public Client và chọn rotation, cần thiết kế Client storage, concurrency và reuse detection phù hợp.

### 8.2. Confidential Client có cần rotation không?

Confidential Client có thể dùng Client authentication và lưu secret an toàn hơn trong môi trường server. Refresh token vẫn có thể bị đánh cắp do log leak, SSRF, lỗi hạ tầng hoặc credential compromise.

**Rotation vẫn có thể là kiểm soát tốt**, nhưng không được diễn giải rằng RFC 9700 bắt buộc mọi refresh token của mọi confidential Client luôn phải rotate trong mọi tình huống. Cần áp profile và đánh giá bảo vệ chống replay thích hợp.

### 8.3. Ràng buộc refresh token với Client và quyền đã cấp

AS phải kiểm tra refresh token được cấp cho **đúng Client/grant**. Khi refresh:

- Không cấp **scope rộng hơn** quyền đã được ủy quyền.
- Không cấp token cho **resource/audience trái grant hoặc policy**.
- Không bỏ qua trạng thái **Client bị khóa** hoặc grant đã bị hủy.
- Không dùng refresh token hợp lệ của Client A để cấp access token cho Client B.

**Rotation đổi credential, không mở rộng quyền.**

## 9. OAuth token endpoint và kiểm soát refresh an toàn

Một request refresh thường là:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.vn
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <CONFIDENTIAL_CLIENT_CREDENTIALS>

grant_type=refresh_token&refresh_token=<OPAQUE_RT1>
~~~

AS cần:

1. Chỉ xử lý qua **HTTPS/TLS** với endpoint được Client xác minh.
2. Xác thực Client **nếu yêu cầu** theo đăng ký và grant.
3. Giới hạn request-body, tham số và rate; không ghi refresh token vào URL/log.
4. Tra refresh token bằng **digest/HMAC** hoặc cơ chế lookup an toàn.
5. Kiểm tra token tồn tại, loại **refresh_token**, trạng thái, hạn dùng.
6. Kiểm tra **Client/grant binding** và sender constraint nếu có.
7. Kiểm tra **scope, audience/resource** và chính sách hiện hành.
8. Rotate **atomically** và chỉ trả token khi trạng thái đã commit.
9. Áp cơ chế reuse detection nếu token đã USED và có thể nhận diện family.
10. Trả lỗi OAuth thích hợp, không lộ trạng thái hoặc raw token không cần thiết.

### 9.1. Không nhầm refresh token với authorization code

Authorization code cũng là credential ngắn hạn/single-use, nhưng **đổi code một lần** không phải refresh token rotation. Authorization code không dùng lặp để xin nhiều access token qua vòng đời phiên.

### 9.2. Không nhầm access token với refresh token

RS dùng access token để gọi API; token endpoint dùng refresh token để xin token mới. Một endpoint introspection có thể nhận **token_type_hint=refresh_token**, nhưng đây chỉ là gợi ý tra cứu, không cho phép RS dùng refresh token làm access token.

### 9.3. Không đặt token trong URL query

Sai:

~~~http
POST /oauth2/token?refresh_token=<SECRET> HTTP/1.1
Host: auth.example.vn
~~~

Query string dễ bị log bởi reverse proxy, tracing, browser history và các hệ thống trung gian. **TLS không xóa token khỏi log phía server.**

Dùng **POST form body** theo OAuth grant, với Client authentication tương ứng và redaction trên mọi hop.

## 10. Cơ chế bảo vệ dữ liệu token tại AS

### 10.1. Lưu token raw hay lưu digest?

Một thiết kế tham chiếu có thể sinh refresh token bằng CSPRNG, rồi lưu khóa tra cứu:

~~~text
raw refresh token (chỉ Client giữ)
           │
           ▼
HMAC(server_lookup_secret, raw_token)
           │
           ▼
refresh_token_lookup_key
           │
           └──> token record + family state
~~~

Lưu digest giúp giảm nguy cơ bearer credential lộ từ database dump hoặc truy vấn debug. Nhưng:

- Khóa HMAC phải được bảo vệ trong key/secret manager.
- Rotation khóa HMAC cần quy trình migration/khóa cũ cho token còn hạn.
- Chống lộ raw token ở **HTTP logs, telemetry và backup** vẫn cần thiết.
- Không dùng hash đơn giản làm excuse để cấp token entropy yếu; refresh token vẫn cần được sinh khó đoán.

### 10.2. Schema mẫu

~~~yaml
refresh_token_record:
  lookup_key: "<PROTECTED_DIGEST_RT2>"
  token_class: "refresh_token"
  family_id: "F-42"
  generation: 2
  parent_lookup_key: "<PROTECTED_DIGEST_RT1>"
  client_id: "order-web"
  grant_id: "G-42"
  state: "active"
  issued_at: "2030-01-01T09:10:00Z"
  expires_at: "2030-01-08T09:10:00Z"
  used_at: null
  version: 1

refresh_token_family:
  family_id: "F-42"
  current_generation: 2
  status: "active"
  absolute_expires_at: "2030-02-01T09:00:00Z"
  last_rotated_at: "2030-01-01T09:10:00Z"
~~~

**Không phải tiêu chuẩn dữ liệu OAuth.** AS có thể hiện thực bằng SQL, Redis, NoSQL hoặc state machine khác; cần tính nhất quán và an toàn tương đương.

### 10.3. TTL bản ghi USED/tombstone

Nếu xóa record RT-1 ngay khi dùng, AS mất khả năng nhận biết token này từng thuộc family F-42 khi nó được trình lại.

Vì vậy, hệ thống có thể giữ record **USED/tombstone** trong khoảng thời gian còn cần phát hiện reuse, ít nhất đủ để bảo vệ thời hạn rủi ro mà policy đề ra.

**Không dùng TTL access token 15 phút cho mọi refresh-token lineage.** Refresh token có vòng đời dài hơn và các yêu cầu replay/retention riêng.

## 11. Transaction nguyên tử: tránh hai nhánh active

### 11.1. Pseudocode SQL

Một thiết kế quan hệ có thể dùng transaction và khóa trên family hoặc current token record:

~~~sql
-- PSEUDOCODE: cấu trúc minh họa, không chạy trực tiếp production.
BEGIN;

SELECT family_id, current_lookup_key, current_generation, status
FROM refresh_family
WHERE family_id = :family_id
FOR UPDATE;

SELECT lookup_key, state, client_id, grant_id, expires_at
FROM refresh_token
WHERE lookup_key = :old_lookup_key
FOR UPDATE;

-- Ứng dụng kiểm tra:
-- family.status = 'active'
-- old.state = 'active'
-- old_lookup_key = family.current_lookup_key
-- now < old.expires_at
-- Client/grant/sender proof đúng
--
-- Nếu không đạt, ROLLBACK và xử lý trạng thái tương ứng.

UPDATE refresh_token
SET state = 'used', used_at = :now
WHERE lookup_key = :old_lookup_key
  AND state = 'active';

INSERT INTO refresh_token (
    lookup_key, family_id, generation, state, issued_at, expires_at
) VALUES (
    :new_lookup_key, :family_id, :next_generation, 'active',
    :now, :new_expires_at
);

UPDATE refresh_family
SET current_lookup_key = :new_lookup_key,
    current_generation = :next_generation,
    version = version + 1
WHERE family_id = :family_id
  AND status = 'active';

COMMIT;
~~~

Mã chỉ mô tả **những kiểm tra/cập nhật cần nằm trong cùng transaction**. Schema và mọi predicate/unique constraint phải được thiết kế đầy đủ trong hệ thống thực tế. Không được coi chỉ có FOR UPDATE là tự đủ nếu thao tác lookup family hoặc cập nhật các điều kiện bị thiếu.

### 11.2. Compare-and-swap trong Redis/NoSQL

Một kho key-value có thể dùng:

- Redis **Lua script** hoặc transaction an toàn, giữ trạng thái family/token và cập nhật nguyên tử trong phạm vi phù hợp.
- NoSQL **conditional write** dựa trên version/generation.
- SQL transaction với row locks và uniqueness constraints.

Logic khái niệm:

~~~text
CAS family.current_token_digest == digest(R1)
  AND family.status == active
  AND R1.state == active

THEN:
  R1.state := used
  write R2 active
  family.current_token_digest := digest(R2)
  family.generation := generation + 1

ELSE:
  reject and evaluate reuse policy
~~~

**Không** triển khai bằng hai lần GET rồi SET tách biệt khi có concurrent requests. Nếu nhiều vùng dữ liệu cùng nhận refresh, cần đảm bảo transaction/consistency phù hợp vượt qua ranh giới region.

### 11.3. Token response chỉ sau commit

Nếu AS trả R2 trước khi commit R1→used và R2→active, Client có thể:

- Nhận R2 nhưng không refresh được vì state chưa tồn tại.
- Gặp hai token active trong một khoảng.
- Mất khả năng phát hiện reuse vì state cập nhật thất bại.

**Quy tắc:** persist state nhất quán trước, trả response thành công sau. Khi trạng thái có phần không đồng bộ như event/audit, vẫn phải giữ bất biến về quyền sử dụng token.

## 12. Lost response và retry: tình huống khó nhất

Một tình huống rất phổ biến:

~~~text
1. Client gửi RT-1 để refresh.
2. AS commit rotation RT-1 -> RT-2.
3. AS gửi response chứa AT-2 và RT-2.
4. Mạng bị ngắt, Client không nhận response.
5. Client vẫn chỉ giữ RT-1.
6. Client thử lại RT-1.
7. AS thấy token đã USED.
~~~

Lần dùng RT-1 thứ hai **trông giống reuse** dù Client không bị đánh cắp token. Đây là một đánh đổi cần được thiết kế giữa **chống replay** và **khả năng phục hồi sau lỗi mạng**.

### 12.1. Không cho phép dùng lại vô điều kiện

Cách làm sai:

~~~text
Nếu RT-1 được dùng trong 60 giây gần đây,
  cho bất kỳ ai có RT-1 xin token mới.
~~~

Điều đó tạo **replay window** cho attacker đã đánh cắp RT-1. Kẻ tấn công có thể tận dụng “grace” để lấy refresh token mới, làm yếu bảo vệ rotation.

### 12.2. Hướng thiết kế

Các lựa chọn phải được cân nhắc và tài liệu hóa:

1. **Strict rotation:** mọi lần dùng lại RT-1 đều bị từ chối và có thể làm family bị vô hiệu hóa. Bảo vệ mạnh nhưng dễ yêu cầu authorization lại khi response bị mất.
2. **Idempotent retry có ràng buộc:** nếu AS có thể nhận diện an toàn **chính request ban đầu** và cùng Client instance/sender proof, có thể trả lại **kết quả đã commit** theo một hợp đồng có thời hạn rất ngắn. Không làm điều này chỉ bằng việc attacker sở hữu RT-1.
3. **Sender-constrained refresh token:** khi có proof-of-possession, nguy cơ bearer replay được giảm, nhưng vẫn phải xử lý retry và replay proof đúng profile.
4. **Recovery bằng authorization flow:** Client xin grant mới qua luồng hợp lệ khi mất token kế tiếp.

**Không có một cơ chế retry “miễn phí” cho mọi bearer refresh token.** Nếu dùng grace, cần threat model và phương pháp phân biệt request hợp lệ/replay đủ mạnh; nếu không thể phân biệt, **strict invalidation** có thể là cách bảo thủ hơn.

### 12.3. Client nên làm gì khi timeout?

Client không nên tự chạy nhiều retry song song với RT-1.

Một cách an toàn:

- Không log RT-1 hoặc thông tin response.
- Kiểm tra xem một request refresh khác đã thành công và cập nhật token store chưa.
- Nếu không có token mới, theo hợp đồng AS quyết định có retry hạn chế an toàn hay phải khởi động authorization mới.
- Khi AS trả **invalid_grant**, dừng dùng credential đó; không retry vô hạn.
- Không tự chọn lại RT-1 sau khi đã nhận/lưu RT-2.

## 13. Concurrency ở OAuth Client

### 13.1. Single-flight refresh

Nếu Client có 50 API request đồng thời cùng thấy AT-1 gần hết hạn:

~~~text
50 HTTP requests
     │
     ▼
Access token manager
     │
     ├─ A refresh operation đang chạy? Có -> chờ kết quả.
     └─ Chưa -> 1 request /token dùng RT-1
                   │
                   ▼
               RT-2 / AT-2
                   │
                   ▼
      Cập nhật token store một lần, giải phóng request
~~~

**Single-flight** giới hạn số lần Client sử dụng cùng refresh token và giảm tải token endpoint.

### 13.2. Nhiều tab trình duyệt

Hai tab thuộc cùng ứng dụng có thể cùng giữ RT-1 rồi đồng thời refresh. Kết quả:

- Một tab thành công và lưu RT-2.
- Tab còn lại gửi RT-1 đã USED.
- AS phát hiện reuse, có thể revoke family.
- Người dùng bị đăng xuất dù không có attacker.

Cần thiết kế phối hợp **cross-tab** và storage an toàn theo kiến trúc ứng dụng, ví dụ khóa/leader election trong môi trường tin cậy hoặc chuyển refresh về một backend session manager.

Nhưng **không đặt secret vào localStorage chỉ để dễ chia sẻ giữa tab** nếu mô hình đe dọa không chấp nhận. Mọi lựa chọn browser storage cần xem xét XSS và lifecycle.

### 13.3. Nhiều instance backend

Nếu cùng một refresh token được lưu trong shared database và nhiều backend instance có quyền dùng, in-memory mutex **không đủ** vì mỗi instance có lock riêng.

Cần **distributed single-flight/lock và compare-and-swap** trên token state hoặc thiết kế một Token Manager có thẩm quyền. Dù có khóa phía Client, AS vẫn phải thực hiện rotation atomic; Client-side lock không thay an toàn ở server.

### 13.4. Thiết bị độc lập

Điện thoại và laptop nên có family/grant riêng nếu ứng dụng cần đăng nhập đa thiết bị:

~~~text
Laptop: RT-L1 -> RT-L2 -> RT-L3
Mobile: RT-M1 -> RT-M2 -> RT-M3
~~~

Reuse ở Laptop có thể làm family Laptop mất hiệu lực mà không nhất thiết thu hồi family Mobile. Phạm vi response lớn hay nhỏ hơn phải do security policy quyết định dựa trên mức độ xâm phạm.

## 14. Expiration, inactivity và giới hạn tuyệt đối của family

Rotation không nên biến một refresh token thành quyền sử dụng **vô thời hạn không kiểm soát**.

### 14.1. Ba hạn cần phân biệt

| Hạn | Cách hoạt động | Nguy cơ nếu nhầm |
|---|---|---|
| **Access token exp** | AT bị từ chối sau mốc hết hạn | RS nhận token quá hạn |
| **Refresh token inactivity timeout** | RT/family mất hiệu lực nếu không được dùng trong khoảng theo policy | Session tồn tại quá lâu khi không hoạt động |
| **Refresh token absolute lifetime** | Family/grant không được tiếp tục sau mốc trần | Rotation liên tục khiến grant sống mãi |

Ví dụ:

~~~text
Family F created_at             = 2030-01-01
Family absolute_expires_at      = 2030-02-01
Inactivity limit                = 7 ngày
Access token TTL                = 15 phút

RT-1 used ngày 01 -> cấp RT-2
RT-2 used ngày 02 -> cấp RT-3
...

Dù refresh liên tục, family không được vượt 01/02
nếu policy đặt hạn tuyệt đối này.
~~~

**Các thời hạn là ví dụ.** Không có con số cố định chung của OAuth.

### 14.2. Rotation có thể cập nhật inactivity timer

Nếu chính sách dùng inactivity timeout, AS có thể cập nhật thời điểm “last used”/hạn idle khi một refresh hợp lệ diễn ra.

Tuy nhiên, không được tự động kéo dài **absolute family cap** chỉ vì Client hoạt động liên tục, nếu hệ thống đã đặt trần đó.

Một chính sách:

~~~text
next_refresh_expires_at = min(
    now + refresh_token_idle_lifetime,
    family_absolute_expires_at,
    grant_expires_at_if_applicable
)
~~~

Đây là mô hình chính sách; không phải thuật toán chuẩn áp dụng mọi grant.

### 14.3. Token record TTL khác lifetime

Một refresh token đã USED có thể cần được giữ ở dạng tombstone để phát hiện reuse, dù không còn được chấp nhận.

~~~text
RT-1 active until used at 09:10
RT-1 state=USED from 09:10
RT-1 record retained until replay-detection window ends
~~~

**Record còn nằm trong database không chứng minh RT-1 còn hiệu lực.**

## 15. Phạm vi thu hồi khi phát hiện reuse

Tình huống reuse có thể dẫn tới nhiều mức phản ứng:

| Đối tượng | Hành động có thể cần | Đánh đổi |
|---|---|---|
| Refresh token đã USED | Luôn từ chối sử dụng lại | Cốt lõi của rotation |
| Refresh token active cùng family | Vô hiệu hóa để cắt chuỗi có thể đã bị chiếm | Client cần authorization lại |
| Toàn bộ family/grant | Hủy quyền cấp token mới từ chuỗi đó | Ảnh hưởng một phiên/thiết bị |
| Access token đã cấp từ family | Có thể chủ động revoke theo threat model | RS cache cần nhận biết nhanh |
| Mọi phiên trên mọi thiết bị | Chỉ khi mức độ xâm phạm đòi hỏi | Ảnh hưởng trải nghiệm rộng |
| Client secret/key | Rotation/revoke nếu thực sự lộ | Có thể làm gián đoạn nhiều Client instance |

**Không tự mặc định** reuse của một thiết bị luôn buộc đăng xuất mọi thiết bị, nhưng cũng không bỏ qua trường hợp cần revoke access token liên quan vì attacker có thể vẫn đang sử dụng chúng.

### 15.1. Đã revoke family thì access token cũ thế nào?

Có hai hướng phổ biến theo chính sách AS:

1. **Chỉ ngăn refresh tiếp:** RT hiện hành và grant/family bị vô hiệu hóa; một số AT đã cấp có thể tiếp tục active tới exp nếu không bị liên đới.
2. **Thu hồi toàn bộ token phát hành từ grant/family:** AS làm cả AT liên quan inactive theo policy; RS biết qua introspection mới hoặc cache invalidation.

Phương án thứ hai giảm cửa sổ lạm dụng nhưng cần đánh giá tác động tới request đang xử lý, consistency và mức độ trễ của cache RS.

### 15.2. Thu hồi theo RFC 7009

[RFC 7009](https://www.rfc-editor.org/rfc/rfc7009) mô tả endpoint thu hồi token. Quy tắc lan truyền thu hồi sang các token liên quan có thể phụ thuộc vào loại token và chính sách AS.

Một sự kiện **refresh token reuse** có thể được xử lý ngay trong AS token endpoint và cập nhật trạng thái nội bộ; nó **không bắt buộc** phải xuất phát từ một request tới revocation endpoint mới được coi là thu hồi.

## 16. Access token rotation: khi nào và khác gì refresh rotation?

Trong thực tế, “rotate access token” có thể được dùng để mô tả **phát hành access token mới** theo định kỳ hoặc khi Client refresh.

Tuy nhiên, cần xác định rõ:

- **Issue new AT:** cấp token mới với expiration, scope, audience riêng.
- **Replace old AT:** cấp token mới và vô hiệu hóa token trước đó theo policy.
- **Rotate RT:** cấp refresh token mới và làm refresh token đã dùng mất hiệu lực.
- **Rotate signing keys:** thay khóa ký/kiểm tra JWT; không nhất thiết thay từng access token.

### 16.1. Với opaque access token

AS có thể lưu:

~~~yaml
opaque_access_token_A:
  status: "active"
  aud: ["orders-api"]
  scope: "orders:read"
  expires_at: "2030-01-01T09:15:00Z"

opaque_access_token_B:
  status: "active"
  aud: ["orders-api"]
  scope: "orders:read"
  expires_at: "2030-01-01T09:25:00Z"
~~~

Nếu B được cấp lúc 09:10, A **có thể vẫn active tới 09:15**. AS phải có chính sách rõ nếu muốn single-active-AT hoặc revoke token cũ ngay lúc cấp B.

Không giả định “token mới thì tất cả token cũ đều tự biến mất” trong mã Client hoặc RS.

### 16.2. Vì sao không rotate access token mỗi API request?

Nếu mỗi request API dẫn tới cấp AT mới, có thể gây:

- Tăng mạnh tải AS/token store.
- Độ phức tạp đồng bộ Client, Gateway và các request song song.
- Khó xử lý retry, streaming và cache.
- Race giữa token bị thay và request đang bay.
- Khó phân biệt hết hạn/revocation với lỗi đồng bộ.

Access token thường được thiết kế sử dụng trong một khoảng TTL phù hợp, không nhất thiết “một request một token”.

### 16.3. JWT signing key rotation là vấn đề khác

Khi AS đổi khóa ký JWT access token:

- JWT cũ có thể vẫn hợp lệ tới exp nếu RS còn tin public key cũ theo chính sách.
- Key rotation cần công bố và quản lý **kid/JWKS**, cache khóa, rollback và nguy cơ key compromise.
- Nếu bị lộ private signing key, phản ứng có thể đòi hỏi thu hồi khóa và thay token/phiên theo rủi ro.

Với **opaque reference token**, RS thường introspect trạng thái AS; thay signing key JWT không phải cơ chế chính để rotate opaque token.

## 17. Tác động lên Resource Server và introspection

RS không tham gia trực tiếp việc Client rotate refresh token. RS chỉ biết **access token** được Client trình tới API.

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.vn
Authorization: Bearer <OPAQUE_ACCESS_TOKEN>
~~~

RS có thể gọi:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.vn
Authorization: Basic <RS_CALLER_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=<OPAQUE_ACCESS_TOKEN>&token_type_hint=access_token
~~~

Một phản hồi:

~~~json
{
  "active": true,
  "client_id": "order-web",
  "sub": "user-42",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "exp": 1893489300
}
~~~

RS vẫn phải:

1. Tin đúng **issuer/introspection endpoint** và xác thực caller theo hợp đồng.
2. Kiểm tra **active=true**.
3. Bảo đảm đúng **access token class**, không phải refresh token.
4. Kiểm tra **audience** đúng API.
5. Kiểm tra **scope** phù hợp hành động.
6. Kiểm tra **now < exp** nếu exp được công bố/yêu cầu.
7. Xác minh sender proof/chứng thư nếu token ràng buộc.
8. Kiểm tra tenant, ownership và quyền tài nguyên.

**Rotation không thay thế xác thực/ủy quyền tại Resource Server.**

### 17.1. Introspection cache khi AT bị thu hồi

Nếu AS vô hiệu hóa AT-A lúc 09:10 nhưng RS cache active=true từ 09:09:58 với TTL 20 giây, RS có thể chưa biết ngay.

Cần có **revocation-lag budget**:

~~~text
AS revokes AT-A          09:10:00
RS cache active=true     có thể tồn tại trong vài giây
RS re-introspects        khi cache hết hạn/invalidation
RS rejects AT-A          theo trạng thái mới
~~~

TTL cache không được vượt exp và phải được chọn phù hợp độ nhạy cảm API.

### 17.2. RT rotation không cần RS lưu RT

RS không nên lưu raw refresh token, không nhận refresh token thay access token và không gọi token endpoint để “rotate giúp” Client khi mọi request API đến.

Việc RS thấy access token A đã hết hạn không cung cấp quyền để RS cấp token B. **Client phải dùng grant/refresh token hợp lệ** với AS.

### 17.3. Exp có thể tùy chọn trong introspection

Theo RFC 7662, **active** là bắt buộc; **exp** và **aud** là metadata tùy chọn.

Nếu AS không trả exp, RS phải có hợp đồng rõ về thời gian cache và xác minh, không suy token sống vô hạn. Với API cần kiểm tra expiration chặt, có thể yêu cầu exp hoặc bảo đảm thay thế từ AS đã được tài liệu hóa.

## 18. Cache, TTL và token family trong môi trường nhiều node

### 18.1. Cache key phải phân biệt ngữ cảnh

Một key cho introspection cache có thể gồm:

~~~text
HMAC(cache_secret, raw_access_token)
+ trusted_issuer_id
+ resource_server_audience
+ tenant_if_applicable
+ validation_policy_version
~~~

Không dùng raw bearer token trong key dễ ghi log, cũng không dùng token prefix rút gọn. Hai Resource Server có audience khác nhau không được tái sử dụng quyết định **active=true cho RS khác** nếu ngữ cảnh không tương đương.

### 18.2. Multi-region rotation

Một race nguy hiểm:

~~~text
Region A: nhận refresh RT-1, đọc ACTIVE.
Region B: cũng nhận refresh RT-1, đọc ACTIVE.
Region A: cấp RT-2A.
Region B: cấp RT-2B.
~~~

Nếu mỗi region ghi vào replica độc lập không có consistency đủ mạnh, có thể tạo **hai nhánh refresh**. Vì vậy AS cần một nguồn authority hoặc cơ chế transaction/consensus/CAS bảo đảm **một lần tiêu thụ thành công** trên toàn phạm vi cấp token.

Không giải quyết bằng “chọn request nào đến trước theo đồng hồ local” khi đồng hồ lệch và các replica cập nhật bất đồng bộ.

### 18.3. Replication và failover

Khi một family bị revoke, quá trình failover không được khôi phục một snapshot cũ khiến current refresh token hoặc token đã USED trở lại ACTIVE.

Có thể dùng:

- Record version / generation tăng đơn điệu.
- Event log hoặc deny state bền vững.
- Transaction được replicate với mức consistency phù hợp.
- Reconciliation khi restore.
- Giám sát replication/revocation lag.

**Availability và security cần cùng được kiểm thử**, không chỉ thử happy path trên một node.

### 18.4. Redis TTL không thay token-state checks

Một key refresh token có thể còn TTL dương nhưng state đã USED. Một token family còn trong Redis không có nghĩa current refresh token còn hợp lệ.

Cần kiểm tra **state, generation, client/grant binding và expiration**; TTL của bản ghi phục vụ retention/cleanup, không thay chống replay.

## 19. Client lưu và thay refresh token an toàn thế nào?

### 19.1. Thay credential như một transaction phía Client

Nếu AS trả RT-2:

~~~text
Before:
  access_token = AT-1
  refresh_token = RT-1

After successful refresh:
  access_token = AT-2
  refresh_token = RT-2
~~~

Client nên **lưu RT-2 trước khi coi refresh hoàn tất** và ngừng mọi request sử dụng RT-1. Với bộ lưu trữ có transaction/CAS, có thể thay cặp token nhất quán.

Không để một request chậm lưu lại RT-1 sau khi request nhanh đã cập nhật RT-2.

### 19.2. Ví dụ optimistic lock phía Client

~~~text
Read credential bundle:
  version = 7
  RT = RT-1

Call AS with RT-1
Receive RT-2, AT-2

CAS update only if stored version == 7:
  version = 8
  RT = RT-2
  AT = AT-2

If version already changed:
  Do NOT blindly overwrite current bundle.
  Reconcile according to single-flight and security policy.
~~~

CAS ở Client giúp tránh lost update, nhưng **không cho phép sử dụng RT-1 lại** và không thay transaction của AS.

### 19.3. Bảo vệ nơi lưu

- Với backend: dùng secret manager, encrypted store hoặc thành phần credential manager có kiểm soát truy cập.
- Với native app: sử dụng khả năng lưu credential bảo vệ của nền tảng, có threat model về thiết bị mất/bị compromise.
- Với browser: đánh giá XSS, third-party scripts, session architecture, PKCE và chính sách refresh token trong public Client.
- Không đặt refresh token trong **URL, access log, trace, console** hoặc exception message.
- Không chia sẻ refresh token giữa những Client không cùng security boundary.

**Refresh token thường có khả năng xin access token nhiều lần**, nên mất refresh token có thể nghiêm trọng hơn mất một access token ngắn hạn.

## 20. Xử lý lỗi OAuth đúng cách

### 20.1. Refresh token sai hoặc đã dùng

AS có thể trả OAuth error **invalid_grant** khi refresh token không còn hợp lệ:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{"error":"invalid_grant"}
~~~

Nguyên nhân có thể gồm expired, revoked, consumed, sai grant binding hoặc replay. Không cần tiết lộ chi tiết lineage/family cho bên chưa được phép.

Khi nhận invalid_grant, Client nên **dừng dùng refresh token đó**. Nếu không có credential hiện hành khác theo cơ chế đồng bộ an toàn, cần khởi động lại authorization flow phù hợp.

### 20.2. Client authentication thất bại

Nếu confidential Client gửi Client secret sai hoặc dùng phương thức không được phép, AS có thể trả **invalid_client** theo RFC 6749.

**Invalid_client khác invalid_grant**: một cái phản ánh xác thực Client, cái còn lại liên quan giá trị/quyền của grant/token.

### 20.3. AS timeout hoặc 5xx

Nếu /token timeout:

- Không biết chắc AS đã commit rotation hay chưa.
- Không tự chạy nhiều refresh requests song song.
- Áp retry theo chính sách an toàn đã thống nhất.
- Khi không thể phục hồi phiên bản hiện hành, xử lý re-authorization thay vì bỏ chống replay.

**Timeout không tự chứng minh RT-1 vẫn active**.

### 20.4. Resource API 401 sau rotation

Nếu Client gọi API với AT-A đã hết hạn:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
~~~

Client có thể xin token mới theo grant hợp lệ, nhưng **không refresh vô hạn**. 401 còn có thể do token sai audience, bị revoke hoặc sai token class.

Nếu RS không thể introspect do lỗi AS/hạ tầng và không có cache hợp lệ, nên **fail closed** với lỗi hạ tầng thích hợp, ví dụ 503, thay vì tự kết luận mọi token đã hết hạn.

## 21. Mã giả AS thực hiện rotation với reuse detection

Đây là pseudocode minh họa các **bất biến**, không phải code production. Các hàm transaction/locking, secure token generation, authentication và storage phải được hiện thực với thư viện tin cậy.

~~~python
def refresh_and_rotate(raw_refresh_token, caller, now_epoch_seconds):
    # 1. TLS và token endpoint đã được bảo vệ ở tầng transport.
    # 2. Client auth theo profile; public Client có quy tắc riêng.
    client = authenticate_client_when_required(caller)
    if client is None:
        return oauth_error("invalid_client")

    if not valid_bounded_token_input(raw_refresh_token):
        return oauth_error("invalid_grant")

    lookup_key = hmac_lookup_digest(raw_refresh_token)

    # Transaction phải đảm bảo một bên được rotate thành công.
    with token_store.serializable_transaction() as tx:
        record = tx.find_refresh_token(lookup_key)
        if record is None:
            return oauth_error("invalid_grant")

        family = tx.lock_family(record.family_id)

        if not record.belongs_to_client(client):
            return oauth_error("invalid_grant")

        # Bảo vệ sender constraint theo profile/Client đăng ký.
        if not sender_constraint_valid(record, caller):
            return oauth_error("invalid_grant")

        if record.state == "used":
            # Dấu hiệu reuse: áp policy toàn family.
            tx.invalidate_refresh_family(
                family.id,
                reason="refresh_token_reuse",
                observed_at=now_epoch_seconds,
            )
            tx.commit()
            emit_security_event_without_raw_token(
                family_id=family.id,
                kind="refresh_token_reuse",
            )
            return oauth_error("invalid_grant")

        if (
            record.state != "active"
            or family.status != "active"
            or family.current_lookup_key != lookup_key
            or now_epoch_seconds >= record.expires_at
            or now_epoch_seconds >= family.absolute_expires_at
        ):
            return oauth_error("invalid_grant")

        grant = tx.require_valid_grant_bound_to_client(
            family.grant_id, client
        )
        scopes, audience = authorize_refresh_scope_and_resource(
            grant, family, caller.requested_scope, caller.requested_resource
        )

        at_lifetime = choose_access_token_lifetime(
            client, grant, scopes, audience
        )
        rt_expires_at = choose_next_refresh_expiration(
            now_epoch_seconds,
            family.absolute_expires_at,
            grant,
        )
        if at_lifetime <= 0 or rt_expires_at <= now_epoch_seconds:
            return oauth_error("invalid_grant")

        next_raw_rt = csprng_opaque_token(entropy_bits=256)
        next_raw_at = csprng_opaque_token(entropy_bits=256)
        next_rt_digest = hmac_lookup_digest(next_raw_rt)
        next_at_digest = hmac_lookup_digest(next_raw_at)

        # Tx updates cùng transaction:
        tx.mark_refresh_token_used(record.id, now_epoch_seconds)
        tx.insert_refresh_token(
            digest=next_rt_digest,
            family_id=family.id,
            generation=record.generation + 1,
            client_id=client.id,
            expires_at=rt_expires_at,
            state="active",
        )
        tx.set_family_current_token(
            family.id, next_rt_digest, record.generation + 1
        )
        tx.insert_access_token(
            digest=next_at_digest,
            issuer=grant.issuer,
            client_id=client.id,
            scopes=scopes,
            audience=audience,
            expires_at=now_epoch_seconds + at_lifetime,
            status="active",
        )

        tx.commit()

    # Chỉ sau commit thành công mới trả token mới.
    return oauth_token_success(
        access_token=next_raw_at,
        refresh_token=next_raw_rt,
        token_type="Bearer",
        expires_in=at_lifetime,
        no_store=True,
    )
~~~

### 21.1. Giải thích những điều mã giả chưa làm

- Không hiện thực đầy đủ **JWT assertions, Client auth, authorization code, DPoP/mTLS, rate limit, token exchange, audit, error response**.
- **sender_constraint_valid** phải kiểm tra proof thật, không chỉ một cờ do Client tự khai.
- **Serializable transaction** là tên khái niệm; hệ thống thực phải có mức nhất quán và điều kiện cập nhật cụ thể.
- **Return trong transaction** cần được framework xử lý rollback/cleanup đúng; pseudocode giả định early return trước các cập nhật không commit, ngoại trừ reuse branch chủ động commit.
- Nếu attacker cố trình token thuộc **Client khác**, AS phải áp kiểm tra binding và tránh lộ thông tin token; phản ứng reuse tùy threat model.
- **emit_security_event** nên được thiết kế sao cho transaction đã commit không bị đảo ngược chỉ vì telemetry thất bại.
- Khi family bị invalidated do reuse, chính sách có thể cần revoke access tokens liên quan; mã minh họa chỉ xử lý refresh family.
- Client/public key, grant và scope/audience cần được xác minh bằng nguồn tin cậy, không đọc quyền tùy ý từ form request.

### 21.2. Không có bảo đảm “chỉ cần random token là đủ”

Một token 256-bit entropy khó đoán nhưng **không chống việc hai bên cùng giữ bản sao và dùng lại**. Rotation cần state machine, transaction và reuse detection; CSPRNG chỉ giải quyết rủi ro đoán giá trị credential.

## 22. Mã giả Client phối hợp refresh an toàn

~~~python
def get_access_token_for_api(token_manager, now_epoch_seconds):
    bundle = token_manager.load_verified_bundle()

    if bundle.access_token_is_usable(now_epoch_seconds):
        return bundle.access_token

    # Chỉ một refresh operation trong cùng security boundary.
    with token_manager.single_flight_refresh():
        # Đọc lại sau khi nhận khóa để tránh refresh trùng.
        current = token_manager.load_verified_bundle()
        if current.access_token_is_usable(now_epoch_seconds):
            return current.access_token

        response = oauth_client.refresh(
            refresh_token=current.refresh_token,
            tls_verification=True,
            allow_cross_host_redirects=False,
            bounded_timeout=True,
        )

        if response.is_invalid_grant:
            token_manager.invalidate_local_refresh_state()
            raise ReauthorizationRequired()

        if response.is_uncertain_network_failure:
            # Không retry mù quáng token có thể đã USED.
            raise RefreshRecoveryRequired()

        if not response.has_valid_access_and_refresh_tokens():
            raise InvalidTokenResponse()

        # Ghi atomically bằng version/CAS theo thiết kế storage.
        success = token_manager.compare_and_swap_bundle(
            expected_version=current.version,
            new_access_token=response.access_token,
            new_refresh_token=response.refresh_token,
            new_expires_in=response.expires_in,
        )
        if not success:
            raise ConcurrentCredentialUpdate()

        return response.access_token
~~~

Lưu ý:

- Token manager phải bảo vệ refresh token trước XSS/log/trace phù hợp môi trường.
- **current.access_token_is_usable** cần có safety window trước exp; không dựa vào Client tự tăng thời hạn.
- Single-flight in-memory chỉ bảo vệ một process. Multi-instance cần cơ chế phân tán hoặc một token manager tập trung.
- **CAS failure** không thể xử lý bằng cách ghi đè token mới lên state lạ; phải điều tra nhánh cập nhật và theo security policy.
- Đoạn mã không xử lý mọi profile retry/idempotency; đó là lựa chọn cần hợp đồng AS–Client rõ.

## 23. Rotation, thu hồi và khả năng chịu lỗi của hệ thống

### 23.1. Nếu AS không sẵn sàng

- Client có access token hiện hành còn hạn có thể tiếp tục sử dụng theo quyền đã cấp, nếu Resource API xác minh được.
- Nếu access token hết hạn mà Client không thể refresh, Client không được tự gia hạn credential.
- Resource Server khi introspection timeout chỉ dùng cache đã xác minh **còn hợp lệ theo policy**, không fail open.
- Khi AS hồi phục, Client phải tuân state/rotation hiện hành, không dùng RT cũ đã biết USED.

### 23.2. Nếu token store bị lỗi

**Store unavailable** không đồng nghĩa **token không tồn tại**. AS cần phân biệt lỗi tra cứu/transaction với **invalid_grant** do token thật sự không hợp lệ.

Nếu transaction rotate thất bại, không trả token mới như thể thành công. Nếu commit thành công nhưng HTTP response thất bại, phải dùng quy trình xử lý **uncertain outcome** chứ không thực hiện lại một cách mù quáng.

### 23.3. Nếu hệ thống đồng hồ bị lệch

Thời gian hết hạn access/refresh token cần tính từ nguồn thời gian tin cậy. Sai đơn vị epoch seconds/milliseconds, clock skew hoặc timezone có thể:

- Làm token bị coi hết hạn quá sớm.
- Cho phép credential vượt expiration.
- Làm record TTL/tombstone bị dọn sớm trước cửa sổ phát hiện reuse.

Cần chuẩn hóa UTC/epoch, kiểm tra schema và dùng fake clock trong test biên.

## 24. Giám sát và ứng cứu khi phát hiện token reuse

### 24.1. Metrics nên có

| Tín hiệu | Vì sao quan trọng? |
|---|---|
| Refresh requests/s | Phát hiện tải tăng hoặc refresh storm |
| Refresh success/failure rate | Đo tính ổn định của Client/AS |
| invalid_grant by category nội bộ | Phân biệt expired, consumed, revoked, binding mismatch |
| Refresh token reuse events | Phát hiện khả năng credential theft |
| Family invalidations | Đo tác động bảo vệ và false positive |
| Token generations per family | Phát hiện hành vi bất thường |
| Client single-flight contention | Đo concurrency và vấn đề điều phối |
| Uncertain token response rate | Phát hiện timeout sau commit |
| AS token-store transaction conflicts | Đánh giá race và contention |
| Multi-region replication lag | Cảnh báo replay do trạng thái cũ |
| Access token revocation propagation lag | Đo khả năng chặn AT sau incident |
| Introspection cache TTL/hit ratio | Đo độ tươi trạng thái RS |
| Credential leaks in logging checks | Ngăn raw token bị lưu |
| Refresh family absolute/idle expiry | Kiểm tra rotation không kéo dài quyền vô hạn |

**Không dùng raw token làm label hoặc log key.** Có thể dùng family ID/opaque safe identifier/HMAC identifier đã được phân quyền và giới hạn retention.

### 24.2. Incident response mẫu

1. Phát hiện RT đã USED bị trình lại.
2. Xác định family, Client, grant và trạng thái hiện hành.
3. Vô hiệu hóa family/RT hiện hành theo policy chống replay.
4. Cân nhắc revoke các access token đã cấp liên quan nếu rủi ro yêu cầu.
5. Điều tra nguyên nhân: token theft, multi-tab race, duplicate retry, lost response, shared credential sai thiết kế.
6. Đánh giá tenant/audience/scope bị ảnh hưởng; rà soát dấu hiệu truy cập API bất thường.
7. Yêu cầu authorization lại theo luồng được phép, không tái dùng RT cũ.
8. Khắc phục token storage/logging/Client synchronization và cập nhật kiểm thử.

**Không đưa raw RT hoặc AT vào ticket điều tra.** Các sự kiện cần được lưu tối thiểu với quyền truy cập phù hợp.

### 24.3. False positive vẫn có tác động

Nếu logic nghi mọi request trùng là attacker nhưng Client chưa có single-flight, family có thể bị revoke thường xuyên. Người dùng bị yêu cầu đăng nhập lại và hệ thống sinh nhiều request token hơn.

Không giải quyết đơn giản bằng cách **cho reuse tự do trong 60 giây**. Cần sửa concurrency, retry semantics và cơ chế nhận diện an toàn.

## 25. Ví dụ tổng hợp: từ một token bị lộ đến family bị khóa

### 25.1. Bối cảnh

~~~text
Authorization Server: https://auth.example.vn
OAuth Client:          order-web
Resource Server:       orders-api
Access token format:   opaque reference
Access token TTL:      900 giây (ví dụ)
Refresh token policy:  rotate mỗi lần refresh
Sender binding:        theo profile riêng
~~~

### 25.2. Luồng bình thường

~~~text
09:00  AS cấp AT-1 + RT-1 (family F-42)
09:10  Client dùng RT-1 -> AS cấp AT-2 + RT-2
09:10  RT-1 = USED, RT-2 = ACTIVE
09:20  Client dùng RT-2 -> AS cấp AT-3 + RT-3
09:20  RT-2 = USED, RT-3 = ACTIVE
~~~

### 25.3. Có dấu hiệu replay

Một kẻ tấn công giữ bản sao RT-1 và thử sử dụng lúc 09:21:

~~~text
09:21  Attacker trình RT-1.
09:21  AS thấy RT-1 USED, family=F-42.
09:21  AS từ chối request (invalid_grant).
09:21  AS đánh dấu F-42 invalidated theo reuse policy.
09:21  RT-3 không thể dùng để refresh tiếp.
09:21+ Client phải authorization lại theo policy.
~~~

**Nếu kẻ tấn công đang giữ RT-3** mà AS chỉ từ chối RT-1, attacker có thể tiếp tục sử dụng RT-3. Vì vậy, **family-level invalidation** quan trọng trong cơ chế rotation nhằm phát hiện và xử lý replay.

### 25.4. Ảnh hưởng đến access tokens

AS có thể chọn:

- Để AT-1/AT-2/AT-3 hết hạn theo expiration nếu không thu hồi liên đới.
- Hoặc chủ động revoke AT của family F-42 khi nghi compromise, tùy risk policy.

Nếu revoke AT ngay, Resource Server phải nhận biết qua introspection mới/cache invalidation và kiểm tra active. **Refresh family revoked không tự bảo đảm mọi RS đã lập tức ngừng chấp nhận AT cache trước đó.**

### 25.5. Cách kiểm thử một tình huống tương đương lỗi mạng

Lặp lại RT-1 không phải lúc nào do attacker. Một Client có thể không nhận response đầu tiên rồi gửi lại request. Cần test cả hai:

~~~text
Case A:
  Attacker steals RT-1 and reuses after rotation
  -> AS detects reuse, applies family policy.

Case B:
  AS commits RT-1 -> RT-2; response lost
  Client retries RT-1
  -> AS applies documented recovery/reuse policy,
     never silently creates unrestricted new branch.
~~~

Khi không có cơ chế xác định request retry là an toàn, **không tự bỏ kiểm tra reuse chỉ để tránh logout**.

## 26. Những lỗi triển khai token rotation thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| **Phát RT mới nhưng vẫn để RT cũ active** | Hai token cùng được dùng, mất bảo vệ replay | Vô hiệu hóa token cũ khi rotate |
| **Chỉ xóa RT cũ, không lưu lineage** | Không nhận ra token USED bị dùng lại | Family reference/used record/tombstone |
| **Hai request cùng tiêu thụ RT** | Hai nhánh refresh hợp lệ | Transaction/lock/CAS |
| **Client chạy refresh song song** | Tự kích hoạt reuse detection | Single-flight và atomic credential storage |
| **Multi-tab dùng cùng RT không phối hợp** | Family bị invalidate liên tục | Thiết kế cross-tab/session manager |
| **Mất response rồi retry mù quáng** | Reuse false positive hoặc branch không an toàn | Có recovery contract, không retry đồng thời |
| **Grace period cho mọi ai giữ RT cũ** | Tạo cửa sổ replay cho attacker | Không có ngoại lệ rộng nếu không chứng minh an toàn |
| **Chỉ trả invalid_grant cho RT cũ, bỏ qua active family** | Attacker có RT mới có thể refresh mãi | Family invalidation theo policy chống replay |
| **Coi reuse là chắc chắn attacker** | Điều tra sai, false positives | Phân biệt concurrency/lost response và tấn công |
| **Rotation không giới hạn absolute lifetime** | Refresh liên tục khiến grant sống không giới hạn | Hạn tuyệt đối/idle policy |
| **Không kiểm tra Client/grant binding** | Token dùng giữa Clients | Xác thực và binding |
| **Mở rộng scope/audience khi refresh** | Privilege escalation | Tập quyền được phép, không tự nâng |
| **Dùng RT tại Resource API** | Sai credential class, rò secret | Chỉ dùng access token ở RS |
| **Đổi RT khiến AT cũ mặc nhiên bị coi revoked** | Sai kỳ vọng Client/RS | Chính sách AT tường minh |
| **Coi AT mới làm AT cũ tự kéo exp** | Token lifecycle không nhất quán | Mỗi AT có exp riêng |
| **Xóa tombstone quá sớm** | Mất khả năng nhận reuse | Retention theo replay window |
| **Restore backup làm USED trở lại ACTIVE** | Token replay thành công | Version/generation/deny state bền vững |
| **HMAC key rotation làm lookup miss** | Client hợp lệ bị mất phiên | Quản lý key migration |
| **Log raw refresh token để debug** | Credential theft | HMAC identifier và redaction |
| **RS cache active vượt exp** | AT quá hạn vẫn được nhận | TTL bounded, recheck exp |
| **RS không kiểm tra audience/scope sau refresh** | Token được dùng sai API/quyền | Introspection và domain authorization |
| **AS outage thì cho refresh không kiểm tra state** | Fail open, cấp token giả | Không cấp token khi thiếu bằng chứng |
| **Confidential Client secret bị lộ nhưng chỉ rotate RT** | Attacker có thể xin token bằng grant khác | Incident response cho Client credential |
| **Key signing rotation bị nhầm là RT rotation** | Thiếu chống replay ở RT | Tách quy trình key và token |

## 27. Ma trận kiểm thử rotation và phát hiện reuse

| Tình huống | Kết quả mong đợi |
|---|---|
| RT-1 active, đúng Client, chưa hết hạn | Có thể refresh một lần |
| Refresh RT-1 thành công | Phát RT-2, RT-1 thành USED/INVALID |
| RT-1 được trình lại | Từ chối, kích hoạt reuse policy thích hợp |
| RT-2 sau khi RT-1 bị reuse | Bị từ chối nếu family đã invalidated |
| Attacker dùng RT-1 trước Client | Khi Client trình RT-1 sau đó, AS phát hiện reuse |
| RT-1 đã hết hạn nhưng còn record | Không refresh |
| RT-1 còn hạn nhưng state=USED | Không refresh |
| RT-1 có Client binding khác | Không cấp token |
| RT-1 sender-constrained nhưng proof sai | Không refresh |
| Client gửi scope cao hơn grant | Không nâng quyền |
| Client yêu cầu audience trái policy | Không cấp quyền audience mới |
| Hai refresh requests đồng thời cùng RT-1 | Tối đa một rotation thành công |
| AS ở hai region cùng nhận RT-1 | Không sinh hai nhánh hợp lệ |
| AS commit thành công nhưng response mất | Theo recovery/reuse policy; không mở replay window rộng |
| Client retry RT-1 không có ràng buộc retry | Không tự cấp một RT active mới không kiểm soát |
| Client single-flight 100 API requests | Chỉ một refresh request thực |
| Multi-tab cùng phiên dùng RT-1 | Phối hợp hoặc xử lý thất bại an toàn |
| Hai thiết bị có family riêng | Rotation một thiết bị không vô tình thay token thiết bị kia |
| Client lưu RT-2 rồi process crash | Sau restart dùng RT-2, không quay RT-1 |
| Client CAS ghi token thất bại | Không ghi đè bundle mới bằng token cũ |
| Family bị revoke | Không phát RT/AT mới từ family |
| Family absolute expiration đã tới | Không refresh dù generation mới nhất |
| Family inactivity deadline đã tới | Không refresh theo idle policy |
| Token store không thể transaction | AS không trả success giả |
| AS failover sau revoke | USED/revoked state không sống lại |
| Redis TTL của RT-1 vẫn dương nhưng USED | Không refresh |
| Tombstone RT-1 vẫn còn | AS nhận diện reuse đúng family |
| Tombstone bị xóa trước replay window | Test phát hiện thiếu khả năng theo dõi |
| Refresh token raw xuất hiện trong log | Redaction test phải FAIL |
| RT-2 cấp cùng AT-2 | AT-2 có scope/audience/exp được cấp đúng |
| AT-1 còn trước exp sau rotate RT | Xử lý theo policy AT, không mặc định |
| AT-1 bị revoke khi family compromise | Introspection mới trả inactive |
| RS introspection cache trước revoke còn TTL | Độ trễ theo ngân sách đã định |
| AT-2 đúng audience nhưng thiếu scope | RS từ chối thao tác |
| AT-2 expired | RS từ chối dù RT-2 vẫn active |
| RS nhận RT-2 thay access token | Từ chối credential class |
| AS introspection timeout, cache RS hết hạn | RS fail closed, lỗi hạ tầng |
| AS trả active=false | RS từ chối access token |
| Access token exp thiếu khi RS require exp | RS từ chối theo policy |
| Rotation HMAC lookup key | Không mất khả năng tra RT còn hạn theo migration |
| Response refresh chứa RT mới nhưng Client chỉ lưu AT | Kiểm thử phát hiện lỗi mất RT kế tiếp |
| Request tới token endpoint qua HTTP | Không gửi credential |
| Rate tấn công dùng lại RT cũ hàng loạt | AS rate limit, không làm rò token family |

### 27.1. Kiểm thử race bằng barrier

Một test concurrency minh họa:

~~~text
Given RT-1 is ACTIVE and current for family F-42.
Start request A and request B at the same barrier.
Both try to refresh RT-1.

Expected:
  exactly one request commits rotation RT-1 -> RT-2.
  the other does not mint an independent active branch.
  resulting family state follows documented reuse policy.
  no two current refresh tokens exist for F-42.
~~~

Test cần chạy với storage/transaction tương tự production; chỉ unit test một hàm sinh random token không phát hiện lỗi lock/replica.

### 27.2. Kiểm thử bằng fake clock

~~~text
family.absolute_expires_at = 1893489300

now = 1893489299 -> còn trước hạn, có thể tiếp tục kiểm tra quyền
now = 1893489300 -> đã tới hạn, không refresh
now = 1893489301 -> quá hạn, không refresh
~~~

Dùng fake clock để kiểm tra ranh giới timestamp, inactivity timeout, retention tombstone và token TTL. Không dùng sleep() tùy ý làm bằng chứng tính đúng thời gian.

### 27.3. Kiểm thử tích hợp end-to-end

~~~text
AS cấp grant -> RT-1 + AT-1
  -> Client lưu token an toàn
  -> Client refresh RT-1
  -> AS transaction: RT-1 used, RT-2 active, AT-2 issued
  -> Client lưu RT-2 atomically
  -> RS introspection AT-2
  -> RS kiểm tra active/exp/aud/scope
  -> Attacker hoặc request lỗi trình RT-1 lại
  -> AS phát hiện reuse và vô hiệu hóa family theo policy
  -> Client không refresh tiếp bằng RT-2
  -> RS từ chối những AT bị AS thu hồi theo policy
~~~

Một bộ test phải xác nhận **rotation ở AS** và **quyết định quyền tại RS** là hai lớp riêng nhưng cùng phản ánh trạng thái an toàn.

## 28. Checklist triển khai token rotation

- [ ] Phân biệt **refresh token rotation**, access token renewal, revocation, expiration và key rotation.
- [ ] Không tự mặc định mọi OAuth flow đều có refresh token.
- [ ] Nếu cấp refresh token cho public Client, áp cơ chế chống replay phù hợp RFC 9700.
- [ ] RT được sinh bằng CSPRNG và lưu/tra cứu với kiểm soát secret phù hợp.
- [ ] AS kiểm tra Client/grant binding và sender proof theo profile.
- [ ] Mỗi refresh hợp lệ chỉ tiêu thụ RT hiện hành **một lần**.
- [ ] Cấp RT kế tiếp và đánh dấu RT cũ USED trong **transaction atomic**.
- [ ] Không trả token mới trước khi trạng thái được commit đủ nhất quán.
- [ ] Token family có current generation và trạng thái rõ.
- [ ] Có đủ lineage/tombstone để phát hiện RT cũ bị dùng lại.
- [ ] Reuse được từ chối và xử lý **active family** theo policy bảo mật.
- [ ] AS không giả định biết bên nào là Client thật khi token bị dùng lại.
- [ ] Scope/audience của token mới không vượt grant/Client policy.
- [ ] Có inactivity timeout và/hoặc absolute lifetime nếu rủi ro yêu cầu.
- [ ] Rotation không tự kéo dài family vô hạn nếu có absolute cap.
- [ ] Access token cũ được xử lý theo chính sách riêng, không tự suy từ RT.
- [ ] Khi family compromise, xác định có revoke các AT liên quan không.
- [ ] RS luôn kiểm tra active, token class, exp, audience, scope và quyền tài nguyên.
- [ ] Positive introspection cache TTL bị giới hạn theo exp và revocation budget.
- [ ] Client **single-flight refresh**, không dùng RT cũ khi đã nhận RT mới.
- [ ] Multi-tab/multi-instance có đồng bộ credential an toàn phù hợp.
- [ ] Client lưu RT mới atomically, chống lost update và race.
- [ ] Có cơ chế xử lý timeout sau commit/lost response không mở replay window không kiểm soát.
- [ ] AS multi-region có transaction/consistency đảm bảo một current RT mỗi family.
- [ ] Backup/failover không phục hồi token USED/revoked thành ACTIVE.
- [ ] TTL tombstone đủ cho mục tiêu phát hiện replay và dữ liệu audit.
- [ ] Không log raw AT, RT, Client secret, assertion hoặc proof nhạy cảm.
- [ ] Phân biệt invalid_grant, invalid_client, AS outage và Resource API invalid_token.
- [ ] Giám sát reuse, invalidated families, refresh storm, transaction conflicts và revocation lag.
- [ ] Có test concurrency, lost response, stolen RT, multi-device, expiry, failover và RS cache.
- [ ] Khi không có trạng thái tin cậy để xác minh, hệ thống không **fail open**.

## 29. Câu hỏi tự kiểm tra

1. **Token rotation** là gì và vì sao cần nêu rõ loại token được quay vòng?
2. Refresh token rotation khác access token renewal như thế nào?
3. Vì sao refresh token R1 có exp trong tương lai vẫn bị từ chối sau khi dùng một lần?
4. Token family là gì, và current generation giúp bảo vệ điều gì?
5. Vì sao AS cần giữ lineage hoặc tombstone thay vì xóa sạch mọi refresh token đã USED?
6. Tại sao reuse detection thường không thể xác định bên dùng token nào là Client thật?
7. Vì sao có thể cần vô hiệu hóa refresh token hiện hành sau khi thấy RT cũ bị dùng lại?
8. RFC 9700 yêu cầu bảo vệ refresh token được cấp cho public Client chống replay bằng những cơ chế nào?
9. Public Client có bắt buộc phải được AS cấp refresh token không?
10. Một confidential Client có thể vẫn cần rotation vì các rủi ro gì?
11. Tại sao Client authentication thành công không cho phép mở rộng scope/audience khi refresh?
12. Vì sao hai request cùng dùng RT-1 cần transaction hoặc compare-and-swap?
13. AS trả response trước commit tạo những lỗi gì?
14. Mất response sau commit khiến Client gặp tình huống gì?
15. Vì sao một grace period cho mọi holder của RT cũ có thể nguy hiểm?
16. Single-flight giải quyết vấn đề gì ở Client?
17. In-memory mutex có đủ khi Client có nhiều backend instances không?
18. Vì sao nên tách token family giữa các thiết bị?
19. Rotation có tự làm access token cũ mất hiệu lực ngay không?
20. Access token cũ đã revoked nhưng RS cache active=true thì cần kiểm soát gì?
21. TTL của refresh family khác access token expiration và record TTL thế nào?
22. Vì sao signing key rotation của JWT không phải refresh token rotation?
23. Nếu RT bị dùng lại sau khi AS failover, hệ thống phải bảo đảm điều gì?
24. Khi RS nhận refresh token thay access token, cần xử lý ra sao?
25. Vì sao một opaque token có entropy rất cao vẫn cần rotation/reuse detection?
26. Khi Client nhận invalid_grant, có nên retry cùng refresh token vô hạn không?
27. Nếu introspection endpoint lỗi, RS có được cấp quyền dựa trên một token chưa xác minh không?
28. Những metrics nào giúp phân biệt refresh token theft với lỗi concurrency hoặc network?
29. Case nào chứng minh Client có RT hiện hành nhưng không có quyền truy cập một API cụ thể?
30. Vì sao rotation là một lớp bảo vệ bổ sung thay vì giải pháp duy nhất cho vòng đời OAuth token?

**Ghi nhớ:** **Refresh token rotation** thay **refresh token đang dùng** bằng token kế tiếp và làm token cũ không còn sử dụng được. **Token family, cập nhật nguyên tử và phát hiện reuse** là phần cốt lõi để ngăn hai bên tiếp tục dùng bản sao refresh token trong thời gian dài. Việc rotate refresh token **không tự thay thế** expiration, revocation, scope, audience hay access token validation; một access token đã phát hành có thể còn hiệu lực cho tới exp hoặc bị thu hồi theo policy riêng. Với opaque access token, **AS quản lý state** và **RS kiểm tra qua introspection**, đồng thời cache phải tôn trọng exp và ngân sách thu hồi. Bảo vệ đường truyền, lưu trữ Client, concurrency và xử lý lỗi mạng là điều kiện không thể thiếu để rotation hoạt động an toàn.

## Tài liệu chuẩn và đọc thêm

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): refresh token grant, xử lý refresh token mới, Client binding và token endpoint.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): refresh token protection, rotation và chống replay, đặc biệt với public Clients.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): thu hồi refresh/access token và các token liên quan.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): Resource Server xác minh opaque access token bằng active, scope, aud và exp.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): cách gửi và bảo vệ Bearer access token.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained token và kiểm soát replay.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): xác thực Client và token binding bằng mTLS.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): giới hạn resource/audience khi cấp token.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): cấp credential cho ngữ cảnh Resource Server khác theo grant/policy.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): claims thời gian của JWT khi so sánh access token dạng JWT.
