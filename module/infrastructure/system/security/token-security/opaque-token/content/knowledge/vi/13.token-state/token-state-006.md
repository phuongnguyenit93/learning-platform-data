# Trạng thái client disabled và hiệu lực opaque token trong OAuth 2.0

Trong OAuth 2.0, **client** là ứng dụng hoặc dịch vụ đã được đăng ký với **Authorization Server (AS)** để yêu cầu quyền truy cập tài nguyên. Một client có thể được quản trị viên **disable** (vô hiệu hóa), chẳng hạn khi ứng dụng bị ngừng khai thác, credential bị lộ, phát hiện hành vi bất thường hoặc khách hàng chấm dứt hợp đồng. Nhưng điều này đặt ra câu hỏi quan trọng: **các opaque access token đã phát hành cho client đó có tiếp tục dùng được hay không?**

Câu trả lời phụ thuộc vào **chính sách vòng đời token của Authorization Server**. OAuth 2.0 không chuẩn hóa một trường đăng ký có tên `client_disabled`, cũng không mặc định rằng chuyển client sang trạng thái disabled sẽ thu hồi tức thời mọi token cũ. Một hệ thống an toàn cần định nghĩa rõ cách trạng thái client ảnh hưởng đến **phát hành access token mới, refresh token, authorization grant, token introspection, thu hồi và cache**.

Bài viết tập trung vào trạng thái **client disabled** như một thành phần của **token state** trong hệ thống sử dụng **opaque access token**: phân biệt các loại trạng thái, lựa chọn chính sách, cách Resource Server nhận biết token không còn hiệu lực qua RFC 7662, xử lý nhất quán ở hệ thống phân tán và cách kiểm thử quy trình vô hiệu hóa/re-enable.

## 1. Client disabled là gì?

Giả sử ứng dụng `sales-portal` được cấp `client_id=sales-portal`, sử dụng Authorization Code + PKCE để nhận opaque access token cho `Orders API`. Khi client còn hoạt động, AS cho phép các luồng ủy quyền phù hợp với cấu hình và grant. Khi client bị disable, **AS đánh dấu đăng ký client không còn được phép thực hiện một số hoặc toàn bộ thao tác OAuth**.

Một mô hình trạng thái đăng ký client nội bộ có thể là:

| Trạng thái nội bộ | Ý nghĩa vận hành | Hành động thường gặp |
|---|---|---|
| `ENABLED` | Client được phép dùng các grant và endpoint đã đăng ký | Xét request theo chính sách thông thường |
| `DISABLED` | Client bị vô hiệu hóa bởi quản trị, sự cố hoặc policy | Chặn yêu cầu cấp quyền/token mới; xử lý token đã cấp theo chính sách |
| `SUSPENDED` | Client bị tạm ngưng để điều tra, nếu hệ thống phân biệt | Có thể chặn phát hành và hạn chế truy cập ngay |
| `DELETED` / `DECOMMISSIONED` | Đăng ký client đã bị loại bỏ hoặc ngừng vĩnh viễn | Thu hồi grant/token, hủy credential và lưu audit phù hợp |

**Đây là các trạng thái minh họa của một sản phẩm, không phải enum được RFC 6749 bắt buộc.** AS có thể chỉ có cờ `enabled=false`, khóa tài khoản dịch vụ hoặc các trạng thái nội bộ khác. Việc đặt tên không quan trọng bằng **hợp đồng hiệu lực có thể kiểm chứng**.

### 1.1. Disabled client khác những trạng thái nào?

| Trạng thái | Đối tượng bị ảnh hưởng | Có tự đồng nghĩa mọi access token không hợp lệ? |
|---|---|---|
| **Client disabled** | Đăng ký client, quyền sử dụng grant và token endpoint | **Không tự động theo tiêu chuẩn**; do policy AS quyết định |
| **User disabled** | Tài khoản người dùng ở IdP/AS | Không tự động, nếu không có đồng bộ trạng thái và chính sách token |
| **Authorization grant revoked** | Sự chấp thuận/ủy quyền giữa client và chủ thể | Chặn các thao tác phụ thuộc grant; AT cũ cần chính sách thu hồi riêng |
| **Refresh token revoked** | Credential xin access token mới | Không còn refresh bằng RT đó; AT đã cấp có thể còn hiệu lực |
| **Access token revoked** | Một access token cụ thể | AS có thể báo `active:false`; cache dương của API còn có thể trễ |
| **Access token expired** | Token vượt `exp` | Không được chấp nhận, bất kể trạng thái client |
| **Resource Server disabled** | API/Resource Server hoặc quyền introspect | Có thể làm lỗi xác minh/đường gọi API, không chứng minh token user đã bị thu hồi |

Phân biệt này tránh nhầm **chính sách đối với client** với **trạng thái credential**. Một client có thể bị disable trong khi access token đã cấp vẫn còn thời hạn; nếu AS không áp dụng thêm logic vô hiệu, các API vẫn có thể chấp nhận token cũ.

## 2. Vì sao phải disable client?

Một số lý do thường gặp:

1. **Credential client bị lộ:** client secret, private key hoặc hệ thống CI/CD chứa credential bị xâm nhập.
2. **Ứng dụng bị xâm nhập:** kẻ tấn công điều khiển backend hoặc build phát hành, có thể sử dụng access/refresh token đã có.
3. **Offboarding:** một đối tác, tenant hoặc ứng dụng không còn được phép kết nối.
4. **Thay đổi chính sách:** ứng dụng không đáp ứng yêu cầu PKCE, MFA, redirect URI, sender constraint hoặc tiêu chí rủi ro.
5. **Ngừng sử dụng:** client không còn được duy trì, cần loại bỏ khỏi hệ thống.
6. **Điều tra tạm thời:** đội bảo mật cần chặn phát hành mới trong khi xác định phạm vi sự cố.

**Mức độ phản ứng không giống nhau.** Tạm dừng một ứng dụng do bảo trì có thể yêu cầu chính sách khác với sự cố lộ credential. Với tình huống bị xâm nhập, chỉ chặn token endpoint nhưng để toàn bộ bearer access token đã cấp hoạt động đến hết hạn có thể không đạt yêu cầu ứng cứu sự cố.

## 3. Phân biệt ba thời điểm kiểm soát

Để thiết kế trạng thái `client disabled` chính xác, hãy phân tách:

**A. Trước khi phát hành authorization grant hoặc authorization code.** AS có nên cho client khởi tạo `/authorize` hay không?

**B. Khi client gọi token endpoint.** AS có nên cấp access token mới từ authorization code, refresh token, client credentials hoặc grant mở rộng hay không?

**C. Khi Resource Server nhận access token đã phát hành.** Introspection có coi token là `active` hay không? Resource Server có cache dữ liệu cũ không?

```mermaid
flowchart TD
    O[Quản trị viên disable client] --> C[Client registry: DISABLED]
    C --> A[Authorization endpoint]
    C --> T[Token endpoint]
    C --> I[Introspection / token state]
    A -->|Chặn authorization request mới| X[Không cấp authorization code mới]
    T -->|Chặn token mới theo policy| Y[Không cấp AT hoặc RT mới]
    I --> P{Policy đối với AT đã phát hành?}
    P -->|Thu hồi / client-state gating| N[Introspection active=false]
    P -->|Chỉ chặn issuance mới| V[AT cũ có thể còn active đến khi exp/revoke]
    N --> R[Resource Server kiểm tra và từ chối]
    V --> R2[Resource Server có thể tiếp tục chấp nhận]
```

Quy tắc trung tâm: **vô hiệu hóa client và vô hiệu hóa access token không phải một thao tác đồng nghĩa nếu hệ thống chưa liên kết chúng một cách tường minh**.

## 4. Chính sách nào áp dụng cho token đã cấp?

Có ít nhất ba cách thiết kế; không nên trộn chúng mà không nêu rõ hậu quả.

### 4.1. Chỉ chặn cấp token mới

Khi `client.status=DISABLED`:

- AS từ chối yêu cầu authorization và token issuance mới.
- Refresh token không thể tiếp tục đổi thành access token khi AS kiểm tra đúng trạng thái client.
- **Opaque access token cũ vẫn có thể `active:true`** tới `exp` hoặc sự kiện thu hồi riêng.

**Ưu điểm:** ít thay đổi đối với những access token đang được sử dụng, thuận tiện cho ngừng dịch vụ có kế hoạch.

**Rủi ro:** token cũ trong tay client hoặc kẻ tấn công có thể tiếp tục gọi API. Với bearer token có TTL dài, cửa sổ rủi ro có thể không chấp nhận được.

### 4.2. Client-state gating tại introspection

Khi introspection kiểm tra token, AS xét thêm trạng thái client sở hữu token:

```text
active =
    token.exists
    AND token.status == ACTIVE
    AND now < token.expires_at
    AND token.grant_is_valid
    AND client.status == ENABLED
    AND other_policy_checks_pass
```

Nếu client bị disable, AS có thể trả `{"active":false}` ngay khi trạng thái đó được quan sát. **Không cần sửa mọi bản ghi access token** nếu chính sách dựa trên trạng thái client tại thời điểm introspection.

Tuy nhiên, mô hình này có một hệ quả nguy hiểm: **nếu re-enable client mà không thu hồi token đã cấp, các token chưa hết hạn có thể trở lại `active:true`**. Vì vậy cần một quy tắc về việc hồi sinh token, chẳng hạn epoch/version phát hành hoặc revocation watermark.

### 4.3. Thu hồi không thể đảo ngược các token/grant đã cấp

Với sự cố bảo mật hoặc offboarding, AS có thể:

- Chuyển client thành `DISABLED`.
- Thu hồi toàn bộ refresh token và authorization grant có liên quan.
- Thu hồi các access token đang hoạt động, hoặc dùng một **mốc invalidation** để khiến token phát hành trước sự kiện bị loại.
- Ghi sự kiện kiểm toán; chỉ cho phép tạo token mới sau khi client được kích hoạt lại và trải qua quy trình cấp quyền/đăng ký thích hợp.

Đây là cách phù hợp khi **re-enable không được phép làm token cũ sống lại**. Việc thu hồi phải được triển khai nhất quán qua nhiều instance và được Resource Server phản ánh qua introspection/cache.

### So sánh nhanh

| Chính sách | Chặn access token mới | Access token cũ | Rủi ro khi re-enable |
|---|---|---|---|
| Chỉ chặn issuance | Có | Có thể còn active đến hạn hoặc revoke riêng | Token cũ chưa hề inactive |
| Gating động theo `client.status` | Có | Inactive khi AS thấy client disabled | Có thể **hoạt động lại** nếu chưa có tombstone/version |
| Disable + revoke/grant invalidation | Có | Bị vô hiệu theo trạng thái thu hồi | Token cũ không nên hoạt động lại |

**Không có một chính sách bắt buộc chung cho mọi trường hợp theo RFC 6749/7662.** Người thiết kế phải lựa chọn theo rủi ro, yêu cầu khôi phục và mục tiêu độ trễ thu hồi.

## 5. Hiệu ứng trên các OAuth endpoint

### 5.1. Authorization endpoint

Khi client disabled gửi authorization request:

```http
GET /authorize?response_type=code&client_id=sales-portal&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&scope=orders%3Aread&state=<random-state>&code_challenge=<challenge>&code_challenge_method=S256 HTTP/1.1
Host: auth.example.test
```

AS nên từ chối cấp **authorization code mới** cho client không được phép dùng authorization flow. Phương thức hiển thị lỗi/redirect phải tuân thủ kiểm tra redirect URI và quy tắc an toàn của authorization endpoint; không redirect tự do đến một URI không được tin cậy chỉ để báo “client disabled”.

### 5.2. Token endpoint với Authorization Code + PKCE

Client có authorization code được cấp **trước lúc disable** vẫn không được phép đổi code nếu chính sách quy định trạng thái client tại thời điểm token issuance phải là enabled.

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&client_id=sales-portal&code=<authorization-code>&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&code_verifier=<pkce-verifier>
```

AS kiểm tra client, code, client binding, PKCE, redirect URI, grant và trạng thái hiện tại. Một code hợp lệ về mặt mật mã **không tự vượt qua** chính sách client disabled.

### 5.3. Token endpoint với refresh token

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=<opaque-refresh-token>
```

Ngay cả khi refresh token chưa hết hạn, AS phải kiểm tra client được phép sử dụng grant/credential và các ràng buộc RT. Nếu client disabled, policy có thể:

- Từ chối refresh ngay.
- Thu hồi RT family hoặc grant nếu sự kiện là ứng cứu xâm nhập.
- Không cấp scope hoặc audience mới bằng cách sử dụng RT cũ của client disabled.

**Refresh token chỉ dùng tại token endpoint, không gửi đến Resource Server.** Nếu AS dùng rotation, việc disable và thao tác tiêu thụ RT phải nhất quán để không tạo thêm token hợp lệ trong thời điểm chuyển trạng thái.

### 5.4. Client Credentials grant

Với client `warehouse-sync` gọi API bằng danh tính dịch vụ:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <warehouse-sync-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=inventory%3Aread
```

AS chỉ được cấp token nếu client đủ điều kiện, được xác thực và có quyền với scope/resource yêu cầu. Khi `warehouse-sync` bị disable, AS phải chặn token issuance theo policy. **Client Credentials grant thông thường không cần refresh token**, vì confidential client có thể tự xác thực để xin access token mới khi được phép.

### 5.5. Mã lỗi OAuth tại token endpoint

Không có mã lỗi OAuth riêng bắt buộc tên `client_disabled`. Các phản hồi phải dựa trên **lỗi giao thức thực tế** và chính sách AS:

| Tình huống | Cách phản hồi có thể phù hợp | Không được suy ra |
|---|---|---|
| Confidential client không thể được xác thực vì credential đã bị vô hiệu | `invalid_client` theo quy tắc OAuth | “Opaque token của mọi user đã inactive” |
| Client được nhận diện nhưng không được phép dùng grant | `unauthorized_client` trong ngữ cảnh phù hợp | “Authorization code có cú pháp sai” |
| Authorization code/refresh token đã bị thu hồi, hết hạn, sai client | `invalid_grant` khi thích hợp | “Hệ thống đang outage” |
| Token endpoint hoặc token store lỗi | Lỗi dịch vụ (ví dụ `5xx`) | “Client chắc chắn bị disable” |

**Không áp một mã lỗi duy nhất cho mọi triển khai.** Các AS khác nhau có thể biểu diễn chính sách disabled qua những phản hồi phù hợp khác nhau; client cần xử lý từ chối an toàn, không retry vô hạn hoặc chuyển sang grant yếu hơn.

## 6. Trạng thái client disabled trong token introspection

Đây là điểm liên kết trực tiếp với **opaque access token**. Resource Server thường gửi token đến introspection endpoint và nhận:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <orders-api-introspection-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
```

Khi AS có chính sách làm token của client disabled không còn hoạt động, phản hồi có thể là:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": false
}
```

**Theo RFC 7662, `active:false` là kết quả xác minh token không hoạt động hoặc không được công bố là hoạt động.** Nó không bắt buộc nói rõ vì sao: token có thể hết hạn, bị thu hồi, không tồn tại, hoặc AS áp dụng chính sách client disabled. Resource Server không nên cần biết lý do nội bộ để từ chối credential.

### 6.1. Nếu AS chỉ chặn cấp mới

Khi AS **không** ràng buộc trạng thái access token cũ với client disabled, nó vẫn có thể trả:

```json
{
  "active": true,
  "client_id": "sales-portal",
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1796400600
}
```

Điều này **không mâu thuẫn với cấu trúc RFC 7662** nếu đó là chính sách token-state của AS; nhưng nó có thể không đáp ứng yêu cầu bảo mật của hệ thống. Cần quyết định chính sách từ trước, đặc biệt cho sự cố client bị xâm nhập.

### 6.2. Resource Server cần kiểm tra thêm những gì?

Sau khi nhận `active:true`, Orders API cần:

1. Tin đúng Authorization Server/introspection endpoint và kiểm tra cấu trúc response.
2. `active` phải đúng kiểu boolean `true`.
3. Token dành cho `orders-api` theo `aud` hoặc cơ chế audience đáng tin được thiết kế.
4. Scope chứa `orders:read` cho endpoint đọc.
5. Token còn trong thời hạn phù hợp với `exp` và policy.
6. Chủ thể/tenant có quyền truy cập **đơn hàng cụ thể**.
7. Nếu token là DPoP/mTLS-bound, xác minh sender proof/certificate khi yêu cầu.

Nếu policy của tổ chức yêu cầu API tự biết trạng thái client, có thể cung cấp thông tin này qua cơ chế tin cậy riêng. Nhưng **không nên để mọi API tự gọi database client registry** hoặc phỏng đoán từ `client_id`; AS cần có một hợp đồng trạng thái nhất quán, và bản thân API vẫn giữ các kiểm tra quyền nghiệp vụ.

### 6.3. Đừng nhầm lỗi introspection với client disabled

| Phản hồi AS khi introspection | Ý nghĩa | Resource Server xử lý |
|---|---|---|
| HTTP `200`, `{"active":false}` | Token không hoạt động/không được công bố là hoạt động | Từ chối token, thường `401` |
| HTTP `200`, `{"active":true,...}` | Token còn hoạt động theo AS | Xét tiếp audience/scope/quyền |
| HTTP `401` từ introspection | Resource Server gọi AS không được xác thực đúng | **Lỗi tích hợp**, không kết luận token user bị thu hồi |
| HTTP `429`, `5xx` hoặc timeout | Không có kết quả kiểm tra mới đáng tin | Cache dương còn hạn nếu policy cho phép; nếu không fail closed |
| HTTP `200` nhưng response sai schema | AS/integration trả dữ liệu không đúng contract | Không chấp nhận token; ghi lỗi hợp đồng |

Một hệ thống có **client đăng ký riêng cho Resource Server gọi introspection**. Nếu **credential introspection của Resource Server** bị disable, API có thể nhận HTTP 401 ở introspection endpoint ngay cả khi access token người dùng thuộc client khác vẫn hợp lệ. Hai client này **không được đánh đồng**.

## 7. Cửa sổ thời gian: disable không nhất thiết có hiệu lực tức thì

Ngay cả khi AS có chính sách `client_disabled → active:false`, trạng thái có thể đến Resource Server **không đồng thời** vì cache và kiến trúc phân tán.

```mermaid
sequenceDiagram
    autonumber
    participant O as Quản trị viên
    participant A as Authorization Server
    participant R as Orders API
    participant K as Cache introspection
    R->>A: Introspect AT1
    A-->>R: active=true
    R->>K: Cache positive trong 20 giây
    O->>A: Disable client sales-portal
    A->>A: Đổi trạng thái và vô hiệu token theo policy
    R->>K: Request tiếp theo dùng AT1
    K-->>R: active=true còn TTL
    Note over R: Có thể cho qua trước khi cache hết hạn
    R->>A: Introspect sau TTL / invalidation
    A-->>R: active=false
    R-->>R: Từ chối credential
```

### 7.1. Những nguồn gây trễ

- **Cache introspection dương:** API đã lưu `active:true` cho token trước lúc disable.
- **Replication của client registry:** một instance AS vẫn đọc được trạng thái cũ.
- **Token store / grant store:** thao tác revoke hoặc thay đổi epoch chưa đồng bộ qua các node.
- **Các lớp trung gian:** API Gateway hoặc sidecar có bộ nhớ cache riêng.
- **Request đang xử lý:** một request được xác minh trước khi disable có thể đang thực thi nghiệp vụ.

Mục tiêu “client bị disable thì mọi request bị chặn trong 5 giây” phải được thiết kế như một **SLO có thể đo**, bao gồm toàn bộ các nguồn trễ trên, không chỉ thời gian cập nhật một hàng database.

### 7.2. TTL cache và giới hạn hết hạn token

Một giới hạn cache dương thường được thiết kế như:

```text
ttl_cache = min(policy_ttl, max(0, token_exp - now))
```

Khi không có `exp`, API cần TTL chặt theo hợp đồng hoặc từ chối nếu `exp` là điều kiện bắt buộc. Nếu hệ thống yêu cầu phản ứng nhanh với client disabled, có thể:

- Giảm TTL cache introspection dương.
- Phát sự kiện **invalidation** đến gateway và các Resource Server đáng tin.
- Kiểm tra lại trạng thái ở thao tác có rủi ro cao.
- Hạn chế access token lifetime và thiết kế rõ giới hạn thu hồi.

**Không** tự gia hạn cache khi AS mất kết nối chỉ để bảo toàn availability. Token không còn được xác minh và cache hết hạn phải dẫn đến **fail closed** theo policy.

## 8. Thiết kế state machine cho client và token

Một mô hình an toàn nên phân biệt **client state**, **grant state**, **access token state** và **refresh token state**:

```mermaid
stateDiagram-v2
    [*] --> ENABLED: Đăng ký client thành công
    ENABLED --> DISABLED: Admin / security disable
    DISABLED --> ENABLED: Re-enable có kiểm soát
    DISABLED --> DECOMMISSIONED: Offboarding vĩnh viễn
    ENABLED --> DECOMMISSIONED: Ngừng sử dụng
    DECOMMISSIONED --> [*]
```

State machine này **chỉ minh họa vòng đời client**. Nó không có nghĩa access token tự đổi trạng thái đồng thời.

Token/grant có thể có state riêng:

```text
Client:        ENABLED -> DISABLED -> ENABLED
Grant:         ACTIVE  -> REVOKED  (không tự phục hồi)
Refresh token: ACTIVE  -> REVOKED / CONSUMED
Access token:  ACTIVE  -> REVOKED / EXPIRED
```

### 8.1. Quy tắc re-enable: ngăn token cũ “sống lại”

Giả sử một token có `exp` còn 30 phút. AS dùng điều kiện động `client.enabled` khi introspect, nên lúc client disabled token thành inactive. Nếu quản trị viên re-enable sau 10 phút, `client.enabled=true` có thể khiến token cũ trở lại active.

Để tránh điều này trong sự cố bảo mật, AS có thể dùng:

- **Irreversible revocation:** đánh dấu grant/AT/RT cũ đã bị thu hồi; không đặt chúng lại `ACTIVE` khi re-enable.
- **Security epoch/version:** tăng `client_token_epoch` mỗi lần disable vì an ninh; token lưu `issued_epoch`. Khi introspect, yêu cầu `token.issued_epoch == client.current_epoch` (hoặc so sánh theo policy cụ thể).
- **Revocation watermark:** lưu mốc phát hành sớm nhất được chấp nhận sau một sự kiện disable, với nguồn thời gian đáng tin và xử lý ranh giới thời gian chính xác.

**Ví dụ epoch:** token AT1 phát hành ở epoch 7. Khi client bị disable, AS tăng epoch lên 8 và chặn phát hành. Lúc re-enable, AT1 vẫn có epoch 7 nên **không hoạt động lại**. Chỉ token mới được phát hành hợp lệ ở epoch 8 mới có thể được chấp nhận. Cách này cũng cần kiểm tra trạng thái client `ENABLED` tại issuance và introspection theo policy.

## 9. Thiết kế lưu trữ trạng thái phía Authorization Server

Một mô hình metadata minh họa:

| Bản ghi | Trường | Ý nghĩa |
|---|---|---|
| Client registration | `client_id` | Định danh client |
| Client registration | `status` | `ENABLED` hoặc `DISABLED` theo policy |
| Client registration | `security_epoch` | Phiên bản vô hiệu hóa token/grant cũ |
| Client registration | `disabled_at`, `disabled_reason` | Mốc và lý do phục vụ kiểm toán |
| Authorization grant | `grant_id`, `client_id`, `status` | Liên kết grant với client và trạng thái thu hồi |
| Opaque access token | `token_fingerprint`, `client_id`, `grant_id` | Tra cứu token và xác định nguồn cấp |
| Opaque access token | `aud`, `scope`, `exp`, `status` | Dữ liệu introspection/quyền |
| Opaque access token | `issued_epoch` | Phát hiện token thuộc đời client đã bị vô hiệu |
| Refresh token | `family_id`, `status`, `absolute_exp` | Quản lý refresh và replay |

Đây **không phải schema bắt buộc của RFC**, chỉ là kiến trúc có thể triển khai. Token opaque nên có entropy đủ cao và có thể lưu fingerprint/HMAC thay vì raw bearer token, nhằm giảm tác động khi token store bị lộ.

### 9.1. Ví dụ bản ghi minh họa

```json
{
  "client_id": "sales-portal",
  "status": "DISABLED",
  "security_epoch": 8,
  "disabled_reason": "suspected_credential_compromise",
  "disabled_at": "2026-12-05T03:00:00Z"
}
```

Một opaque access token đã cấp:

```json
{
  "token_fingerprint": "<server-side-hmac>",
  "client_id": "sales-portal",
  "grant_id": "grant-123",
  "issued_epoch": 7,
  "aud": "orders-api",
  "scope": "orders:read",
  "status": "ACTIVE",
  "exp": 1796440200
}
```

Trong chính sách dùng epoch, AS trả `active:false` vì **epoch 7 không khớp epoch 8** dù bản ghi AT còn `status=ACTIVE` và chưa tới `exp`. Trạng thái hiệu lực là **kết quả của nhiều điều kiện**, không phải chỉ một trường `status`.

## 10. Pseudocode: chặn cấp token và introspect token

Các đoạn sau là **giả mã kiến trúc**, không thay thế logic OAuth đầy đủ (client authentication, PKCE, transaction, error mapping, secret management).

### 10.1. Kiểm tra client trước khi cấp token

```text
issue_access_token(request):
    client = authenticate_or_identify_client(request)
    if not client.exists:
        return oauth_error_for_invalid_client

    if client.status != ENABLED:
        audit_denied_issuance(client.id, "client_disabled")
        return oauth_denial_per_endpoint_and_client_auth_policy

    grant = validate_grant_for_client(request, client)
    if not grant.valid or grant.revoked:
        return invalid_grant_or_protocol_error

    permissions = enforce_scope_and_audience(grant, client, request)
    if not permissions.allowed:
        return invalid_scope_or_target_as_applicable

    BEGIN_TRANSACTION
        lock_or_check_client_status_and_epoch_consistently(client.id)
        if client.status != ENABLED:
            ABORT_AND_DENY
        consume_one_time_grant_material_if_required(request)
        secret = secure_random_opaque_token()
        save_token(
            protected_hash(secret),
            client.id,
            client.security_epoch,
            grant.id,
            permissions,
            expiry,
            status=ACTIVE
        )
    COMMIT

    return access_token_response_with_no_store(secret)
```

**Vì sao kiểm tra hai lần?** Giữa lúc đọc client ở đầu request và lúc commit phát hành token, quản trị viên có thể disable client. AS cần **một điểm thứ tự hóa đáng tin** để không phát hành token sau disable theo hợp đồng. Trong triển khai thực, có thể dùng transaction/lock, compare-and-swap, version check hoặc cơ chế đồng bộ tương đương.

### 10.2. Kiểm tra hiệu lực khi introspect opaque access token

```text
introspect(request):
    caller = authenticate_and_authorize_introspection_caller(request)
    if not caller.allowed:
        return endpoint_authentication_or_authorization_error

    token = find_token_by_protected_fingerprint(request.token)
    if token missing:
        return {"active": false}

    client = load_client(token.client_id)
    grant = load_grant(token.grant_id)

    effective_active =
        token.status == ACTIVE
        AND now < token.exp
        AND grant is valid_for_token
        AND client.status == ENABLED
        AND token.issued_epoch == client.security_epoch
        AND other_token_policy_conditions

    if not effective_active:
        return {"active": false}

    if not caller_may_learn_metadata_for_token(caller, token):
        return {"active": false}

    return {
      "active": true,
      "client_id": token.client_id,
      "aud": token.audience,
      "scope": token.scope,
      "exp": token.exp,
      "sub": token.subject_if_applicable
    }
```

Giả mã minh họa **chính sách vô hiệu hóa access token cũ dựa trên client-state + epoch**. Nếu sản phẩm chủ động chọn chính sách “chỉ chặn cấp mới”, điều kiện introspection sẽ khác; không được đưa giả mã trên thành kết luận rằng RFC 7662 bắt buộc mọi AS áp dụng epoch.

Lưu ý rằng **chính sách trả metadata** tùy quyền caller. Token không phù hợp với caller có thể nhận `active:false`, giúp tránh lộ thông tin token của bên khác.

## 11. Tính nhất quán khi disable trong hệ thống phân tán

Khi AS chạy nhiều instance hoặc có replica/cache của client registry, disable client phải là thao tác **quan sát được và được áp dụng theo chính sách**, không chỉ cập nhật UI quản trị.

### 11.1. Những race condition cần ngăn

| Race | Rủi ro | Cách xử lý |
|---|---|---|
| Disable xảy ra đồng thời với cấp authorization code | Code mới có thể được cấp sau thời điểm khóa | Kiểm tra trạng thái tại authorization endpoint và kiểm soát thứ tự thao tác |
| Disable xảy ra đồng thời với đổi code tại token endpoint | Access token phát hành sau disable | Transaction/version check ở lúc commit |
| Disable xảy ra đồng thời với refresh token rotation | RT family có thể sinh token mới ngoài policy | Atomic state check, grant/client version |
| Introspection đọc replica có client state cũ | Token tiếp tục được báo `active:true` | Read consistency phù hợp, propagation/invalidation |
| Re-enable trước khi việc revoke hoàn tất | Token cũ có thể được chấp nhận lại | Epoch/tombstone không thể đảo ngược, trạng thái chuyển tiếp có kiểm soát |
| Gateway và API cache kết quả introspection khác nhau | Mỗi đường request có độ trễ khóa khác nhau | TTL/invalidation đa lớp và kiểm thử đầu-cuối |

### 11.2. Thứ tự hóa việc disable

Một quy trình ứng cứu sự cố có thể:

1. Ghi sự kiện disable và tăng security epoch **một cách nguyên tử**.
2. Chặn authorization và token endpoint cho client ở trạng thái mới.
3. Đánh dấu hoặc thu hồi grant/RT/AT liên quan, nếu chính sách đòi thu hồi không thể đảo ngược.
4. Phát thông báo invalidation cho các lớp cache/gateway đáng tin nếu có.
5. Xác minh introspection từ các instance AS cho kết quả phù hợp và đo latency.
6. Audit, thu hồi client credential, điều tra lộ token, chuẩn bị quy trình recovery riêng.

Không biến “đã cập nhật trạng thái trong dashboard” thành bằng chứng rằng mọi Resource Server đã từ chối token. Phải xác minh bằng các request thực tế theo scope, audience và các tuyến truy cập quan trọng.

## 12. Client disabled và các dạng token khác

### 12.1. Opaque access token

AS có thể phản ánh trạng thái client disabled trực tiếp trong introspection, **nếu token-state policy được định nghĩa như vậy**. Resource Server có thể nhận `active:false` khi kiểm tra lại; nhưng cache dương vẫn có thể gây trễ.

### 12.2. JWT access token tự chứa

Một Resource Server chỉ xác minh **chữ ký JWT, issuer, audience và `exp`** cục bộ thường **không tự biết client vừa bị disable**. Nếu muốn thu hồi trước `exp`, hệ thống cần thêm cơ chế như:

- TTL ngắn và chấp nhận cửa sổ hết hạn đó.
- Central status check, revocation list, epoch check hoặc token introspection nếu có hỗ trợ.
- Thiết kế gateway/sidecar xác minh trạng thái có nguồn tin cậy.

Không nghĩ rằng tắt client trong AS sẽ tự khiến JWT có chữ ký trước đó bị kiểm tra thất bại tại mọi API.

### 12.3. Refresh token

Refresh token phải được gửi tới **token endpoint**, ràng buộc với client/grant và chính sách rotation/sender constraint. AS cần từ chối làm mới khi client không đủ điều kiện, có thể thu hồi RT family để ngăn re-enable sử dụng lại credential cũ.

### 12.4. ID token trong OpenID Connect

ID token phục vụ **xác thực người dùng đối với client**, không phải access token để gọi Resource Server. Disabled client không tự làm một ID token cũ “biến mất” khỏi một phiên đã tạo ở ứng dụng; quy trình logout, session invalidation và ứng cứu sự cố cần được thiết kế riêng.

## 13. Chính sách fail closed và khả năng phục hồi

Khi AS không xác minh được trạng thái client/token do sự cố database hoặc registry:

- **Tại token endpoint:** không được phát hành token mới dựa vào trạng thái client không xác thực được; trả lỗi dịch vụ phù hợp và giám sát.
- **Tại introspection endpoint:** không được tự trả `active:true` nếu thiếu dữ liệu cần thiết. Cũng không nên đánh đồng lỗi backend với token không tồn tại để trả `active:false` nếu như vậy sẽ gây hiểu sai và hành vi bất thường ở client.
- **Tại Resource Server:** nếu introspection timeout/`5xx` và không có cache dương còn hiệu lực được policy cho phép, từ chối an toàn (ví dụ trả HTTP `503` theo hợp đồng).
- **Khi đang có cache:** chỉ dùng đến hết TTL đã phê duyệt; không kéo dài cache chỉ vì AS outage.

### Các tín hiệu giám sát

| Metric/sự kiện | Giá trị vận hành |
|---|---|
| Client disabled events theo lý do, tenant và môi trường | Audit thay đổi quyền, ứng cứu sự cố |
| Token issuance attempts từ disabled client | Phát hiện client vẫn đang chạy hoặc hoạt động bất thường |
| Refresh attempts và replay events sau disable | Đánh giá rủi ro credential cũ |
| Introspection `active:false` đối với token liên quan client disabled | Xác minh policy có hiệu lực |
| Replication lag và cache hit/miss | Đo cửa sổ token còn được chấp nhận |
| Revocation-to-denial latency (p95/p99, max theo SLO) | Kiểm tra yêu cầu thu hồi trong thực tế |
| Re-enable/re-registration events | Phát hiện mở khóa ngoài quy trình |

**Không log bearer token thô, refresh token hoặc client secret** để giám sát. Sử dụng ID sự kiện hoặc fingerprint/HMAC an toàn; giới hạn quyền xem lý do disable vì có thể chứa thông tin điều tra nhạy cảm.

## 14. Tình huống thực tế: disable client của đối tác bán hàng

Một đối tác tích hợp `partner-orders-app` gọi `Orders API` bằng opaque access token, với `scope=orders:read`, `aud=orders-api`. Token đang hoạt động còn 15 phút. Sau khi phát hiện credential của đối tác bị lộ, đội bảo mật disable client và yêu cầu **không cho token cũ hoạt động lại**.

Chính sách được chọn: **chặn issuance + tăng security epoch + revoke grant/RT liên quan + introspection xét client state và epoch**.

| Thời điểm | Sự kiện | Kết quả đúng |
|---|---|---|
| 10:00:00 | AS đã cấp opaque AT1 ở epoch 4 | API có thể chấp nhận AT1 khi đủ aud/scope/quyền |
| 10:01:00 | API introspect AT1 và cache `active:true` 15 giây | Cache có hiệu lực đến tối đa 10:01:15 |
| 10:01:03 | Quản trị viên disable client, tăng epoch 5 | AS chặn cấp mới và làm AT1 inactive khi introspect lại |
| 10:01:04 | Đối tác dùng RT cũ xin AT2 | Token endpoint từ chối |
| 10:01:05 | Request tới API gặp cache `active:true` còn hạn | **Có thể còn được chấp nhận** tùy policy cache |
| 10:01:15 | Cache hết hạn, API introspect lại | AS trả `active:false`; API từ chối |
| 10:10:00 | Client được re-enable sau sửa credential | AT1 epoch 4 **không hoạt động lại** |
| 10:12:00 | Client thực hiện grant mới sau recovery hợp lệ | Chỉ token mới theo epoch 5, scope/audience đúng mới được xét |

**Kết luận từ tình huống:** disable client cần phối hợp **trạng thái client, metadata token, refresh token/grant, introspection và cache**. Nếu yêu cầu khóa truy cập trong dưới 5 giây, TTL cache 15 giây như ví dụ **không đạt**, trừ khi có invalidation/đường xác minh khác bảo đảm mục tiêu.

## 15. Kiểm thử chức năng và an toàn

Các ca test nên xuất phát từ **chính sách đã công bố**, tránh chỉ kiểm tra nút disable trên giao diện quản trị.

| Ca kiểm thử | Điều kiện | Kỳ vọng |
|---|---|---|
| Disable client trước authorization request | Client đã DISABLED | Không cấp authorization code mới |
| Disable client khi code đã được phát hành | Code còn hạn nhưng client đã disabled | Token endpoint không cấp access token mới |
| Disable client trước refresh | RT chưa hết hạn | Refresh bị từ chối theo policy |
| Disable client ở Client Credentials grant | Confidential client credential vẫn đúng | Không cấp token vì client không được phép |
| Opaque AT cũ và policy thu hồi mạnh | AT còn hạn, client disabled | Introspection mới trả `active:false` |
| AS chỉ chặn issuance mới | AT cũ còn hạn | Introspection có thể vẫn `active:true`: cần test đúng policy được chọn |
| Sai audience | Token active nhưng dành cho API khác | Resource Server từ chối |
| Thiếu scope | Token active, quyền không đủ | Resource Server từ chối, thường 403 |
| Client introspection riêng bị disable | RS không xác thực được tới AS | HTTP 401 từ introspection, không quy về trạng thái AT user |
| Cache dương trước sự kiện disable | TTL 15 giây | Đo lag; không vượt mục tiêu được chấp nhận |
| AS outage | Không có cache hợp lệ | Fail closed, không cho phép bằng suy đoán |
| Disable đồng thời refresh rotation | Hai instance AS và RT1 | Không phát hành RT/AT trái policy |
| Re-enable sau incident | Token cũ epoch thấp | Token cũ không tự hoạt động lại |
| Re-enable sau chặn issuance-only | Token chưa bị revoke | Hành vi đúng chính sách; không giả định đã thu hồi |
| Lỗi replicating client status | Một replica còn trạng thái cũ | Theo dõi và kiểm soát độ trễ trạng thái |
| Offboarding vĩnh viễn | Client decommissioned | Chặn cấp mới, vô hiệu token/grant và hủy credential theo policy |

Các kiểm thử cần chạy với **nhiều AS instance, gateway và Resource Server**, bởi kết quả của một introspection call đơn lẻ không phản ánh toàn bộ hệ thống có cache/replica.

## 16. Những hiểu lầm thường gặp

**“Disable client đồng nghĩa mọi token ngay lập tức `active:false`.”** Không luôn đúng. RFC 6749 và RFC 7662 không áp đặt một chính sách chung; AS phải chủ động định nghĩa cách token đã cấp bị vô hiệu.

**“Chỉ chặn token endpoint là đủ xử lý credential bị lộ.”** Không chắc. Access token đã phát hành có thể tiếp tục dùng đến khi hết hạn; sự cố nghiêm trọng có thể yêu cầu thu hồi hoặc client-state gating.

**“`client_id` bị disabled tức là user cũng bị disabled.”** Sai. Client là ứng dụng, user là chủ thể có thể dùng nhiều client khác nhau; hai vòng đời tách biệt.

**“Refresh token hết hạn là access token cũ lập tức không hợp lệ.”** Không mặc nhiên. Cần policy liên kết grant/token và trạng thái introspection.

**“Resource Server nhận HTTP 401 từ introspection nghĩa là token user bị thu hồi.”** Sai. Có thể **Resource Server** dùng credential introspection không hợp lệ.

**“Chỉ cần AS trả `active:false` thì mọi cache API sẽ đổi ngay.”** Sai. Cache dương có thể tiếp tục hoạt động trong TTL; cần invalidation hoặc TTL phù hợp.

**“Re-enable client chỉ ảnh hưởng đến token mới.”** Không chắc nếu AS dùng kiểm tra client status động mà không có epoch/revocation tombstone; token cũ chưa hết hạn có thể hoạt động lại.

**“JWT cũng tự biết client vừa disabled nhờ chữ ký.”** Sai. Chữ ký JWT xác minh tính toàn vẹn và nguồn phát hành, không cập nhật trạng thái client mới nhất.

**“AS mất kết nối thì có thể tạm chấp nhận token có `client_id` cũ.”** Sai. Không có bằng chứng xác minh tin cậy còn hạn phải **fail closed** theo chính sách.

## 17. Checklist triển khai chính sách client disabled

1. Định nghĩa rõ **ý nghĩa DISABLED** trong sản phẩm: chặn issuance, làm AT cũ inactive, thu hồi grant/RT hay kết hợp.
2. Xác định **lý do disable** (bảo trì, incident, offboarding) và chính sách ứng với mức độ rủi ro.
3. Kiểm tra client status tại `/authorize` và `/token`, kể cả code/RT được cấp trước sự kiện disable.
4. Bảo đảm cấp token và disable có **transaction/version check** nhất quán, ngăn race condition.
5. Nếu cần thu hồi AT cũ, triển khai **client-state gating**, revoke hoặc epoch/watermark có khả năng audit.
6. Ngăn token cũ sống lại khi re-enable nếu chính sách yêu cầu thu hồi không thể đảo ngược.
7. Gắn opaque token với client, grant, scope, audience, thời hạn và trạng thái trong token store an toàn.
8. Introspection phải trả trạng thái hiệu lực thực theo chính sách; Resource Server vẫn kiểm tra aud/scope/quyền nghiệp vụ.
9. Tách **client sở hữu access token** và **client/credential Resource Server dùng introspection**.
10. Bảo vệ endpoint/credential bằng TLS, phân quyền, rate limit và không log token thô.
11. Đặt TTL cache introspection và cơ chế invalidation theo **SLO thu hồi**; đo độ trễ đa instance.
12. Xác định cách xử lý lỗi token endpoint và introspection; không biến outage thành `active:true` hoặc `active:false` suy đoán.
13. Thu hồi RT family/grant khi ứng cứu sự cố, áp dụng rotation/sender constraint theo chính sách tương ứng.
14. Kiểm thử disable/re-enable với AT đang active, RT, authorization code, Client Credentials và API có cache.
15. Ghi audit thay đổi client state, người thực hiện, lý do, token issuance sau sự kiện và kết quả kiểm tra hiệu lực.

## 18. Kết luận

**Client disabled** là trạng thái quản trị/bảo mật của **đăng ký ứng dụng**, không phải một trạng thái tiêu chuẩn duy nhất được OAuth 2.0 tự động ánh xạ sang mọi access token. Việc chặn cấp token mới, thu hồi grant/refresh token và làm **opaque access token cũ trả `active:false`** là những quyết định chính sách riêng mà Authorization Server phải triển khai nhất quán.

Một thiết kế an toàn cần nối **client registry → token issuance → token/grant state → introspection → Resource Server cache và authorization**. Khi cần khóa quyền khẩn cấp, phải kiểm soát cả **token đã phát hành**, độ trễ cache/replication và hành vi **re-enable** để tránh credential cũ hoạt động trở lại. Resource Server tiếp tục kiểm tra audience, scope, hạn dùng và quyền nghiệp vụ ngay cả khi AS xác nhận token đang active.

**Tài liệu chuẩn tham khảo:** RFC 6749 (OAuth 2.0 Authorization Framework), RFC 6750 (Bearer Token Usage), RFC 7009 (Token Revocation), RFC 7662 (OAuth 2.0 Token Introspection), RFC 8414 (Authorization Server Metadata), RFC 8707 (Resource Indicators), RFC 9068 (JWT Profile for OAuth 2.0 Access Tokens), RFC 9449 (DPoP) và RFC 9700 (OAuth 2.0 Security Best Current Practice).
