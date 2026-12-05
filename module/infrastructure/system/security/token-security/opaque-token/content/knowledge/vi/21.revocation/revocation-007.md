# Thu hồi khi phát hiện rủi ro: phản ứng sự cố với opaque token trong OAuth 2.0

Trong OAuth 2.0, **access token** đại diện cho một quyền truy cập được Authorization Server (AS) cấp cho client. Với **opaque access token**, token thường là chuỗi bí mật ngẫu nhiên; Resource Server (RS) không thể tự giải mã để biết token còn hiệu lực, đã bị thu hồi hay có quyền gì. RS thường gọi **token introspection** theo RFC 7662 để xác minh `active`, scope, audience, thời hạn và metadata được AS công bố.

Một token **chưa hết hạn** vẫn có thể phải bị vô hiệu ngay khi xuất hiện rủi ro: bearer token lọt vào log, refresh token bị dùng lại sau rotation, client secret bị lộ, thiết bị mất quyền kiểm soát hoặc tài khoản bị chiếm đoạt. Đó là mục tiêu của **thu hồi khi phát hiện rủi ro** (*risk-triggered revocation*): không chờ `exp` tự đến, mà kích hoạt biện pháp hạn chế hoặc chấm dứt khả năng sử dụng credential theo một **chính sách rủi ro có thể giải thích, kiểm chứng và khôi phục**.

Điểm mấu chốt là **không có một quy tắc OAuth 2.0 bắt buộc mọi tín hiệu đáng ngờ đều làm mọi token của người dùng bị thu hồi**. RFC 7009 mô tả cách yêu cầu thu hồi token; RFC 7662 mô tả cách RS hỏi trạng thái token. **Phát hiện rủi ro, ngưỡng kích hoạt, phạm vi thu hồi, độ trễ thực thi, quản lý false positive và quy trình phục hồi** là trách nhiệm thiết kế của hệ thống.

Bài học thuộc chương **Revocation**, tập trung vào cách đưa tín hiệu rủi ro thành một hành động thu hồi **an toàn và đúng phạm vi**, đặc biệt trong kiến trúc opaque token có token store, introspection, cache, refresh token rotation, nhiều instance AS và nhiều Resource Server.

## 1. Thu hồi theo rủi ro khác gì với token hết hạn?

Token hết hạn theo thời gian; thu hồi là **quyết định chấm dứt hiệu lực trước thời hạn** hoặc làm token không còn được chấp nhận theo chính sách.

| Sự kiện | Điều kiện xảy ra | Tác động mong muốn |
|---|---|---|
| **Expiration** | `now >= exp` | Không chấp nhận token đã quá hạn |
| **Manual revocation** | Người dùng/admin chủ động thu hồi quyền | Token hoặc grant liên quan bị vô hiệu theo policy |
| **Risk-triggered revocation** | Hệ thống hoặc đội bảo mật xác nhận tín hiệu có mức rủi ro vượt ngưỡng | Thu hồi đúng đối tượng và phạm vi, có audit và kiểm chứng |
| **Refresh token rotation** | RT hợp lệ được tiêu thụ để đổi RT/AT mới | RT cũ không được sử dụng lại; reuse có thể là tín hiệu tấn công |
| **Client disabled** | Đăng ký OAuth client bị vô hiệu | Chặn cấp token mới; token cũ xử lý theo policy AS |
| **User/session disabled** | Tài khoản hoặc phiên bị khóa | Token liên quan chỉ bị vô hiệu nếu AS có cơ chế liên kết trạng thái tương ứng |

**Không suy ra token bị thu hồi từ tuổi token.** Ví dụ token còn `exp` 15 phút nhưng đã bị xác định lộ credential cần bị chặn sớm. Ngược lại, một token vừa phát hành có thể vẫn là token hợp lệ dù client làm một request bất thường đơn lẻ; trước khi thu hồi diện rộng cần đánh giá mức tin cậy của tín hiệu.

### 1.1. Ba lớp phải cùng vận hành

1. **Phát hiện:** xác định rủi ro liên quan token, client, grant, phiên hoặc tài khoản.
2. **Thực thi:** chuyển token/grant/family/client sang trạng thái làm credential không còn được chấp nhận.
3. **Xác minh hiệu lực:** kiểm tra AS đã ghi trạng thái mới và RS thực sự từ chối request sau khi cache/replica được cập nhật.

Một sự kiện SIEM tên `token_compromised` **không đồng nghĩa** token đã bị chặn tại API. Một thao tác `DELETE` ở token store **không đồng nghĩa** mọi gateway đã xóa cache `active:true`.

## 2. Mô hình đe dọa của opaque access token

Opaque token có thể có **entropy cao** và không lộ claims trong chuỗi; điều đó bảo vệ trước việc *đoán* token và giảm khả năng đọc metadata trực tiếp. Nhưng khi token là **bearer token**, bất kỳ ai nắm được chuỗi còn hợp lệ có thể trình bày nó tại RS phù hợp, nếu không có sender constraint khác.

Một số đường lộ credential:

- HTTP `Authorization: Bearer ...` bị ghi nguyên vào access log, APM, reverse proxy hoặc bản HAR.
- XSS, extension hoặc malware đánh cắp token ở browser hoặc thiết bị.
- Client secret/private key lộ qua kho mã, CI/CD hoặc cấu hình bị public.
- Refresh token bị đánh cắp, sau đó kẻ tấn công dùng để xin access token mới.
- Một dịch vụ downstream nhận token không đúng audience hoặc tài nguyên không đáng tin thu thập Bearer header.
- Snapshot/database/telemetry bị đọc trái phép; raw token được lưu như Redis key hoặc record value.

**Token chưa hết hạn** có thể vẫn bị AS trả `active:false` khi trạng thái thu hồi được thực thi. Đó là lợi thế quan trọng của opaque token có introspection trong chiến lược giảm cửa sổ lạm dụng, nhưng **kết quả phụ thuộc tính nhất quán và cache**, không tự động tức thời.

### 2.1. Token bị sao chép khác với token có thể bị đoán

Nếu một opaque token được sinh từ 32 byte CSPRNG, entropy lý thuyết của phần bí mật là 256 bit. Nhưng người đã đọc được chuỗi token **không cần đoán**. Biện pháp ứng phó phù hợp là:

1. Chặn sử dụng token bị lộ và credential liên quan theo phạm vi sự cố.
2. Điều tra đường lộ, xóa hoặc hạn chế nguồn tiếp tục phát tán.
3. Đánh giá cần thu hồi RT family, grant, session hay client credential không.
4. Cấp lại credential bằng luồng hợp lệ sau khi đã khắc phục nguyên nhân.

Không cố “tăng entropy” của token đã lộ; phải **vô hiệu hóa chính credential đó**.

## 3. Những tín hiệu nào nên kích hoạt đánh giá rủi ro?

Một hệ thống có thể thu thập tín hiệu từ token endpoint, introspection, API gateway, client telemetry, IdP và sự kiện quản trị. **Không phải tín hiệu nào cũng đủ tin cậy để tự động thu hồi**.

| Tín hiệu | Mức bằng chứng tương đối | Giải thích và phản ứng có thể phù hợp |
|---|---|---|
| **Refresh token đã tiêu thụ bị gửi lại** | Mạnh hơn nếu AS có single-use rotation đúng | Có thể là RT bị sao chép; kiểm tra concurrent-refresh race và chính sách revoke family |
| **Bearer token xác nhận đã lộ ra nguồn công khai** | Mạnh nếu fingerprint/token match đáng tin | Thu hồi token, truy nguồn rò và xem xét RT/grant |
| **Private key/client secret bị lộ, có bằng chứng sử dụng trái phép** | Mạnh | Disable/rotate credential, chặn issuance, thu hồi các token/grant có khả năng bị ảnh hưởng |
| **DPoP proof `jti` bị replay** | Mạnh về replay proof, nhưng cần kiểm tra clock/cache | Từ chối proof, điều tra token/khóa liên quan, cân nhắc revoke |
| **mTLS proof/cert mismatch** | Dấu hiệu request không hợp lệ, chưa đủ chứng minh compromise | Từ chối request; tăng mức đánh giá nếu có mẫu hình tấn công |
| **Nhiều token bị thử đoán tại introspection/API** | Có thể là scan/DoS | Rate limit, theo dõi nguồn; không tự khóa hàng loạt user vô tội |
| **Thay đổi IP/quốc gia/thiết bị đột ngột** | Yếu nếu đứng riêng | Dùng làm tín hiệu bổ sung; tránh suy luận chắc chắn từ VPN, roaming, NAT |
| **Tăng đột biến API call vượt profile thường ngày** | Trung bình, phụ thuộc ngữ cảnh | Giới hạn tốc độ và đánh giá thêm scope, object, caller |
| **User báo mất thiết bị hoặc phát hiện session không phải của mình** | Có bối cảnh tin cậy từ quy trình xác thực hỗ trợ | Thu hồi session/RT và AT liên quan theo yêu cầu đã xác minh |
| **Admin xác nhận offboarding/incident** | Mạnh nếu lệnh được xác thực/phân quyền | Áp dụng runbook thu hồi theo đối tượng và audit |

**Độ tin cậy của tín hiệu không đồng nhất với mức độ nghiêm trọng.** Một bằng chứng còn yếu nhưng liên quan scope `payments:create` có thể được ưu tiên điều tra, áp dụng rate limiting hoặc yêu cầu step-up, thay vì khóa tất cả client trên toàn nền tảng.

### 3.1. Không dùng một yếu tố để kết án credential

Một người dùng có thể chuyển mạng Wi-Fi sang 4G, thay IP qua proxy doanh nghiệp hoặc thay quốc gia do VPN. Nếu chỉ dựa vào IP thay đổi để revoke tất cả RT family, kẻ tấn công còn có thể cố tình tạo request giả nhằm gây **denial-of-service** cho người dùng thật.

Chính sách nên kết hợp:

- **Tính xác thực của nguồn sự kiện**: event có chữ ký/ACL, trusted emitter, correlation ID.
- **Bằng chứng trực tiếp**: RT reuse, leak đã xác thực, hành vi replay khóa.
- **Bối cảnh sử dụng**: audience, scope, client type, tenant và giá trị thao tác.
- **Mức độ ảnh hưởng**: một token, một session hay toàn bộ client.
- **Độ nhạy của hành động**: ưu tiên thu hồi ngay khi bằng chứng mạnh, dùng step-up/review khi còn bất định.

## 4. Quy trình từ tín hiệu rủi ro đến thu hồi

```mermaid
flowchart TD
    S[Nhận tín hiệu rủi ro] --> V{Nguồn đáng tin và bằng chứng hợp lệ?}
    V -->|Không| L[Ghi nhận / rate limit / giám sát, không khóa diện rộng]
    V -->|Có| C[Liên kết token, client, grant, session và tenant]
    C --> P{Mức độ nghiêm trọng và độ tin cậy}
    P -->|Chưa chắc chắn| Q[Kiểm tra bổ sung, step-up hoặc hạn chế tạm có kiểm soát]
    P -->|Bằng chứng mạnh| A[Chọn phạm vi thu hồi nhỏ nhất đủ chặn rủi ro]
    A --> W[Ghi trạng thái thu hồi nguyên tử hoặc policy epoch]
    W --> N[Invalidate cache / phát tín hiệu cập nhật có kiểm soát]
    N --> T[Kiểm chứng introspection và Resource Server từ chối]
    T --> D{Đạt SLO và phạm vi mong muốn?}
    D -->|Không| E[Escalate: đường kiểm tra mạnh hơn / khắc phục propagation]
    D -->|Có| R[Audit, xử lý nguyên nhân gốc và recovery]
```

Quy trình này là **mô hình thiết kế vận hành**, không phải luồng bắt buộc của một RFC. Mục tiêu là tách rõ **phát hiện**, **ra quyết định**, **ghi nhận thu hồi** và **xác minh chặn thật**.

### 4.1. Các câu hỏi phải trả lời trước khi ra lệnh

1. Tín hiệu có liên kết với **token nào** hay chỉ với IP, client hoặc người dùng?
2. Token thuộc **access token**, **refresh token** hay credential loại khác?
3. Có dấu hiệu bị sao chép **chỉ một token** hay toàn bộ session/grant/client?
4. Token được cấp cho **audience và scope nào**? Có quyền nhạy cảm?
5. Có **refresh-token rotation** và bằng chứng reuse không? Có khả năng lỗi concurrency của client hợp lệ không?
6. Cần chặn trong **bao nhiêu giây**? Cache introspection hiện có TTL là bao nhiêu?
7. Ai được phép xác nhận hành động diện rộng, và quy trình khôi phục là gì?

## 5. Chọn phạm vi thu hồi theo blast radius

Thu hồi càng rộng càng giảm nguy cơ credential liên quan vẫn được sử dụng, nhưng càng tăng tác động tới người dùng và availability. Chọn **phạm vi nhỏ nhất đủ để vô hiệu đường tấn công đã xác nhận**, rồi mở rộng khi có bằng chứng.

| Phạm vi hành động | Khi nào cân nhắc | Kết quả và điều cần nhớ |
|---|---|---|
| **Một access token** | Chỉ xác nhận AT cụ thể bị lộ, RT/grant chưa có dấu hiệu ảnh hưởng | AS làm AT inactive; các AT khác có thể vẫn hợp lệ |
| **Một refresh token** | RT riêng bị mất hiệu lực hoặc user yêu cầu ngừng gia hạn | Chặn refresh từ RT đó; **AT cũ không mặc nhiên inactive** nếu policy không liên kết |
| **Cả RT family** | RT rotation reuse/replay, khả năng kẻ tấn công giữ nhánh RT | Chặn các RT trong family; cân nhắc AT đã được tạo từ family |
| **Một authorization grant** | Consent/grant bị lạm dụng, nhiều AT/RT thuộc một grant | Ngăn issuance qua grant; introspection phải xét grant-state nếu muốn vô hiệu AT liên quan |
| **Một client credential / OAuth client** | Client secret/private key hoặc ứng dụng bị chiếm quyền | Disable/rotate client credential; chặn token issuance và xử lý AT cũ theo policy |
| **Một session/thiết bị** | Thiết bị thất lạc, session bị chiếm | Vô hiệu session và RT/AT gắn session nếu có mapping đáng tin |
| **Toàn bộ account** | Bằng chứng takeover rộng, nhiều session/client bị ảnh hưởng | Có thể revoke nhiều grant/session, nhưng cần biện pháp khôi phục và hạn chế khóa nhầm |
| **Một tenant/tổ chức** | Sự cố cấp tổ chức được xác nhận | Hành động khẩn cấp có tác động lớn, cần phân quyền/phê duyệt và kiểm thử |

**Không có quan hệ cascade tự động duy nhất** giữa AT, RT, grant và client trong tất cả hệ OAuth 2.0. Đặc tả có quy định những hành vi khuyến nghị, nhưng hệ thống cần công bố **revocation policy** riêng cho từng loại sự kiện.

### 5.1. Một token lộ và một client bị xâm nhập không giống nhau

Nếu token AT1 bị vô tình xuất hiện trong một dòng log ngắn nhưng client và RT chưa có dấu hiệu lộ, việc revoke AT1 kèm xử lý log có thể là bước phù hợp.

Nếu hệ thống CI/CD chứa **client secret** bị lộ, kẻ tấn công có thể tiếp tục **xin AT mới** bằng credential đó. Thu hồi chỉ AT1 sẽ không đủ. Cần chặn/rotate credential ở AS và xác định các grant/token có khả năng đã được tạo bằng credential bị lộ.

## 6. RFC 7009: yêu cầu thu hồi token

RFC 7009 định nghĩa **OAuth 2.0 Token Revocation**: client gửi token mà nó muốn thu hồi đến **revocation endpoint** của AS.

```http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.test
Authorization: Basic <confidential-client-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<refresh-token-to-revoke>&token_type_hint=refresh_token
```

Các ý chính:

- `token` là credential cần thu hồi; form body dùng `application/x-www-form-urlencoded`.
- `token_type_hint` là **gợi ý** để AS tra cứu, không phải chứng cứ mật mã rằng token thuộc loại được khai báo.
- AS phải xác thực client theo phương thức thích hợp với **loại client** và các điều kiện của endpoint; kiểm tra token thuộc client/quyền mà caller được phép thu hồi.
- Revocation endpoint **khác** introspection endpoint: một bên **thay đổi trạng thái**, một bên **trả trạng thái**.
- Giao tiếp qua TLS, không gửi token/secret trong URL hoặc log.

**Trong một ứng cứu an ninh, AS có thể có luồng thu hồi nội bộ do quản trị viên hoặc risk engine kích hoạt**, không nhất thiết đi qua một OAuth client gửi RFC 7009 request. Nhưng luồng nội bộ cũng phải có **xác thực, phân quyền, audit, chống race và chính sách trạng thái** tương đương hoặc mạnh hơn.

### 6.1. Phản hồi của revocation endpoint

Theo RFC 7009, AS trả **HTTP 200** khi xử lý yêu cầu thu hồi hợp lệ, **kể cả khi token không tồn tại/đã vô hiệu**, nhằm không tiết lộ trạng thái token cho bên gọi:

```http
HTTP/1.1 200 OK
Cache-Control: no-store
```

**HTTP 200 của revocation endpoint không phải bằng chứng rằng mọi Resource Server đã xóa cache** hoặc rằng toàn bộ AT khác thuộc cùng grant đã bị chặn. Nó chỉ phản ánh xử lý yêu cầu theo hợp đồng endpoint.

AS có thể trả các lỗi giao thức như `unsupported_token_type` trong tình huống được chuẩn quy định, hoặc lỗi xác thực client khi caller không được chấp nhận. **Không dùng HTTP 200 từ revocation như một giấy xác nhận độ trễ thu hồi toàn hệ thống bằng 0**.

### 6.2. Quan hệ giữa revocation của RT và AT

RFC 7009 nêu các hành vi có thể lan truyền theo grant:

- Khi thu hồi **refresh token**, nếu AS hỗ trợ thu hồi access token, AS **nên** cũng làm mất hiệu lực các access token dựa trên cùng authorization grant.
- Khi thu hồi **access token**, AS **có thể** thu hồi refresh token liên quan, nhưng đó không phải kết quả bắt buộc trong mọi triển khai.

Vì vậy cần **thực sự xác nhận policy của AS**. Không giả định rằng “đã revoke RT thì mọi AT cũ chắc chắn đã inactive” hoặc “revoke AT đương nhiên logout mọi phiên”.

### 6.3. Không để revocation endpoint trở thành công cụ DoS

Nếu attacker có thể gửi yêu cầu revoke token của người khác mà không chứng minh quyền, họ có thể gây đăng xuất hàng loạt. Cần:

1. Xác thực/phân quyền caller theo client ownership và grant.
2. Giới hạn rate/quota, kiểm tra CSRF/caller origin theo mô hình client phù hợp.
3. Không lộ token existence qua thông báo lỗi chi tiết.
4. Ghi audit bằng token fingerprint/correlation ID, **không log raw token**.
5. Với đường thu hồi quản trị/risk engine, dùng quyền hạn tối thiểu và cơ chế phê duyệt cho diện rộng.

## 7. RFC 7662: xác minh token sau khi thu hồi

Opaque access token thường được RS kiểm tra bằng introspection:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <orders-api-introspection-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<opaque-access-token>&token_type_hint=access_token
```

Ở đây, **credential Basic của Resource Server** khác **token đang được kiểm tra** trong form body. AS phải xác thực và giới hạn quyền caller introspection.

Trước khi thu hồi, một response có thể là:

```json
{
  "active": true,
  "token_type": "Bearer",
  "client_id": "orders-portal",
  "sub": "employee-123",
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1796461800
}
```

Sau khi AS thực thi revocation có hiệu lực, introspection mới có thể trả:

```json
{
  "active": false
}
```

**`active:false` không cần nêu lý do thu hồi**. Theo RFC 7662, AS có thể dùng kết quả này khi token không hoạt động, không tồn tại hoặc caller không được phép biết metadata. RS chỉ cần **từ chối token**, không nên yêu cầu AS gửi lý do như `compromised`, `logout` hay `client_disabled`.

### 7.1. Introspection không tự quyết định toàn bộ authorization

Nếu AS trả `active:true`, RS vẫn phải:

- Xác minh **audience** đúng Resource Server.
- Kiểm tra **scope** cần cho endpoint.
- Kiểm tra hạn `exp`/thời gian và token type.
- Xác minh DPoP proof/mTLS binding nếu áp dụng.
- Kiểm tra **quyền nghiệp vụ trên đối tượng/tenant cụ thể**.

**Thu hồi là một trong các điều kiện hiệu lực; không phải toàn bộ mô hình phân quyền.** Sau khi thu hồi, không dùng scope/audience cũ từ log hoặc cache hết hạn để cho phép request.

## 8. Thiết kế trạng thái thu hồi trong token store

Với opaque token, AS có thể lưu metadata theo **fingerprint/HMAC lookup key** thay vì lưu raw bearer token làm key:

```text
lookup_key = "at:v4:" + hex(
    HMAC_SHA256(server_key, "access-token:" || opaque_token)
)
```

Token record minh họa:

```json
{
  "kind": "access_token",
  "client_id": "orders-portal",
  "grant_id": "grant-123",
  "session_id": "session-456",
  "audiences": ["orders-api"],
  "scopes": ["orders:read"],
  "status": "REVOKED",
  "issued_at": 1796461200,
  "expires_at": 1796461800,
  "revoked_at": "2026-12-05T09:05:00Z",
  "revocation_reason_code": "confirmed_token_exposure",
  "security_epoch": 7
}
```

Đây là **schema thiết kế nội bộ**, không phải định dạng bắt buộc của OAuth. Trường `revocation_reason_code` phục vụ audit với quyền xem hạn chế, **không bắt buộc** công bố cho Resource Server hoặc client.

### 8.1. Xóa record hay đánh dấu `REVOKED`?

| Cách làm | Ưu điểm | Hạn chế |
|---|---|---|
| **Xóa token key** | Tra cứu không còn record, đơn giản với AT ngắn hạn | Khó phân biệt token chưa từng tồn tại và token bị revoke; cần audit/tombstone riêng |
| **Đổi status sang REVOKED** | Giữ thông tin phân tích, cho phép đối chiếu sự kiện | Phải giữ TTL/retention đúng, tránh ghi đè về ACTIVE |
| **Revocation tombstone** | Ghi fingerprint và thời điểm vô hiệu để ngăn khôi phục cũ | Chi phí lưu trữ, cần retention và propagation |
| **Grant/client epoch** | Vô hiệu nhanh tập token lớn mà không duyệt từng key | Cần metadata version và kiểm tra nguồn epoch nhất quán tại introspection |

**Không coi “xóa key thành công” là đủ nếu hệ thống có replica, backup hoặc cache với dữ liệu cũ.** Phải kiểm tra khả năng **hồi sinh token đã thu hồi** sau restore/failover.

### 8.2. State machine đơn giản

```mermaid
stateDiagram-v2
    [*] --> ACTIVE: Phát hành token hợp lệ
    ACTIVE --> REVOKED: Security event / admin / client revoke
    ACTIVE --> EXPIRED: Hết thời hạn
    REVOKED --> [*]: Sau retention/cleanup
    EXPIRED --> [*]: Sau cleanup
```

Trong mô hình bảo mật thông thường, **REVOKED là trạng thái không thể đảo ngược đối với cùng credential**. Khi phục hồi quyền, phát hành token mới qua grant hợp lệ; không đổi token cũ từ `REVOKED` sang `ACTIVE` chỉ vì client/user được mở khóa.

## 9. Thu hồi RT family khi phát hiện refresh token reuse

Một tín hiệu quan trọng là **refresh token đã được dùng sau rotation nhưng lại xuất hiện lần nữa**. Với mô hình single-use:

```text
RT1 ACTIVE
  -> client refresh hợp lệ
  -> RT1 CONSUMED, RT2 ACTIVE

RT1 xuất hiện lại:
  -> reuse/replay signal
  -> đánh giá nguy cơ client race và credential compromise
  -> revoke family theo chính sách
```

RFC 9700 yêu cầu đối với **public client** áp dụng **sender-constrained refresh token hoặc refresh token rotation** để chống phát lại, theo các điều kiện của đặc tả. Trong rotation, nếu RT bị dùng lại, AS thường không thể phân biệt ai là client hợp lệ và ai là attacker chỉ dựa vào token cũ; nó có thể thu hồi **RT đang hoạt động của family**, buộc cấp quyền lại.

### 9.1. Race condition không nhất thiết chứng minh attacker

Hai tab browser hoặc hai BFF instance có thể vô tình dùng RT1 đồng thời:

```text
Process A: refresh(RT1)  -> thành công, nhận RT2
Process B: refresh(RT1)  -> RT1 đã CONSUMED, reuse detected
```

Không bỏ qua replay detection vì nghĩ đó “chắc do race”, nhưng cần:

- Xác minh RT family/generation và correlation/request ID.
- Có **single-flight** ở client theo session/grant và coordination đa instance.
- Có **atomic compare-and-swap/rotation** ở AS.
- Phân biệt sự cố client concurrency với mẫu tấn công có bằng chứng bổ sung.
- Có chính sách user experience để người dùng hợp lệ tái cấp quyền an toàn sau khi family bị vô hiệu.

### 9.2. Atomic rotation và thu hồi family

```text
refresh_with_rotation(rt):
    BEGIN_ATOMIC_OPERATION
        family = load_family(rt.family_id)
        if family.status != ACTIVE:
            DENY
        if rt.status == CONSUMED:
            family.status = REVOKED
            family.revoked_reason = REUSE_DETECTED
            invalidate_current_family_refresh_credential()
            COMMIT
            DENY_AND_RAISE_SECURITY_EVENT
        if rt != family.current_refresh or rt.status != ACTIVE:
            DENY
        verify_client_grant_scope_and_sender_binding()
        rt.status = CONSUMED
        issue_new_rt_and_at_with_allowed_permissions()
        family.generation += 1
    COMMIT
    return NEW_CREDENTIALS
```

Giả mã bỏ qua nhiều chi tiết triển khai như storage transaction, PKCE, client authentication, resource indicator, khóa HMAC và response delivery. Nếu AT được cấp trong cùng quy trình, cần quyết định **khi family bị revoke, AT đã cấp từ family có bị vô hiệu theo grant-state gating hay không**.

**Không xóa toàn bộ metadata RT1 ngay lập tức nếu hệ thống cần phát hiện reuse**. Một tombstone/fingerprint có retention phù hợp giúp nhận diện RT đã consumed.

## 10. DPoP và mTLS: giảm replay nhưng không loại nhu cầu thu hồi

Bearer token thuần có nguy cơ bị dùng lại ngay nếu chuỗi bị sao chép. **Sender-constrained access token** có thể giảm nguy cơ đó:

### 10.1. DPoP

Với RFC 9449, access token được ràng buộc với khóa công khai và request có DPoP proof. RS cần xác minh chữ ký proof, phương thức HTTP, URI, `iat`, `jti`, `ath` và nonce khi được yêu cầu; đối chiếu khóa proof với ràng buộc token.

Rủi ro điển hình:

- **Chỉ token bị lộ, khóa không lộ:** attacker không chứng minh được sở hữu khóa; vẫn cần điều tra và có thể revoke token.
- **Cả token và khóa bị lộ:** sender constraint mất giá trị chống replay; cần revoke token/grant liên quan và thay khóa.
- **Proof bị replay:** RS phải từ chối proof trùng/không hợp lệ theo chính sách; điều tra nếu có mẫu tấn công.

Không coi mọi `jti` trùng là bằng chứng chắc chắn tài khoản bị chiếm quyền nếu hệ thống có retry/proxy lỗi; nhưng không được bỏ kiểm tra chống replay.

### 10.2. mTLS-bound token

Với RFC 8705, access token có thể được ràng buộc với chứng thư client. RS phải kiểm tra chứng thư thực tế khớp metadata xác nhận binding.

Nếu private key/chứng thư của client bị lộ, cần xác định phạm vi credential ảnh hưởng, rotate/thu hồi certificate theo chính sách và revoke các token có thể bị lạm dụng. **`token_type=Bearer` không đồng nghĩa token không có ràng buộc mTLS** trong mọi profile.

### 10.3. Không downgrade token theo sự cố

Khi phát hiện lỗi proof hoặc proof không sẵn có, **không chuyển DPoP sang Bearer** để “giữ hệ thống hoạt động”. Một token đòi proof vẫn phải có proof hợp lệ trong request hiện tại.

## 11. Thu hồi diện rộng bằng grant/client/security epoch

Nếu có hàng triệu access token, xóa từng record có thể chậm hoặc tốn tài nguyên. AS có thể dùng **security epoch** hoặc **revocation watermark** để vô hiệu một tập token tại introspection.

Ví dụ:

```text
client.security_epoch = 7
AT1.issued_epoch       = 7
AT2.issued_epoch       = 7

Security event:
  atomically set client.status = DISABLED
  atomically increment client.security_epoch -> 8

Introspection:
  active = token.status == ACTIVE
           AND now < token.expires_at
           AND client.status == ENABLED
           AND token.issued_epoch == client.security_epoch
           AND grant_and_other_policies_valid
```

Lúc client bị disable, AT1/AT2 có thể thành `active:false` dù record token vẫn có `status=ACTIVE`. Sau khi re-enable, token cũ có epoch 7 **không trở lại active** vì client epoch đã là 8.

**Epoch là mô hình triển khai, không phải trường RFC 7662 bắt buộc.** Nếu AS sử dụng grant epoch, client epoch hoặc session version, phải xác định nguồn nào có thẩm quyền và bảo đảm kiểm tra nhất quán. Không dùng mỗi timestamp giây `iat < disabled_at` làm ranh giới tuyệt đối khi issuance/disable có thể xảy ra trong cùng một giây.

### 11.1. Điều kiện nguy hiểm khi đọc replica cũ

Nếu instance AS đọc `client.security_epoch=7` từ replica chậm sau khi primary đã tăng lên 8, nó có thể tiếp tục trả `active:true`. Với yêu cầu thu hồi khẩn cấp, cần:

- Read consistency phù hợp cho token/grant/client state.
- Invalidation cache trạng thái tại AS instance.
- Một nguồn version bền vững, không tự rollback khi failover.
- Đo độ trễ đọc trạng thái sau revoke ở các region.

**Không thể cam kết thu hồi tức thời toàn cầu chỉ vì đã cập nhật một hàng database.**

## 12. Quy trình thu hồi phải nguyên tử ở điểm quyết định

Một dịch vụ risk engine có thể đề xuất thu hồi, nhưng **điểm quyết định cuối** phải nằm ở một cơ chế có quyền quản lý token/grant state đáng tin, tránh race condition.

```text
revoke_due_to_risk(event):
    verify_event_authenticity_and_deduplicate(event.id)
    target = resolve_scoped_credential_or_grant(event)
    policy = evaluate_risk_and_required_authorization(event, target)

    if policy.requires_manual_review:
        queue_for_review_with_temporary_controls()
        return PENDING_REVIEW

    BEGIN_TRANSACTION_OR_CONSISTENT_STATE_CHANGE
        ensure_target_is_correct_and_policy_version_current()
        set_status_or_increment_security_epoch(target)
        persist_revocation_event_and_reason_code()
        commit_with_durability_required_by_policy()
    COMMIT

    publish_cache_invalidation_with_revision(target)
    verify_as_and_rs_denial_within_slo(target)
    return REVOCATION_ACCEPTED_FOR_PROPAGATION
```

**Không trả “đã thu hồi trên mọi API”** chỉ vì transaction chính đã commit. Thực thi ở AS và xác minh tại RS là hai cột mốc khác nhau.

### 12.1. Lệnh thu hồi lặp phải an toàn

Một event có thể được xử lý nhiều lần do queue retry:

```text
event_id = "security-incident-123/revoke-session-456"
```

Xử lý phải **idempotent**: cùng một lệnh revoke lặp lại không tạo token mới, không hạ security epoch, không vô tình re-enable client. Có thể dùng `event_id`, revision và bảng audit để tránh side effects lặp không mong muốn.

Không dùng một “undo” tự động để sửa lỗi false positive bằng cách chuyển token đã revoke về `ACTIVE`. Recovery an toàn thường là **cấp token mới qua grant hợp lệ**.

### 12.2. Thu hồi trong lúc phát hành token

```text
09:05:00.000 AS instance A bắt đầu refresh RT1
09:05:00.010 Admin disable client / revoke grant
09:05:00.020 AS instance A chuẩn bị ghi AT2/RT2
```

Nếu AS chỉ kiểm tra grant ở đầu request, token mới có thể được cấp sau khi thu hồi đã commit. Cần điểm kiểm tra trạng thái **gần lúc commit** qua transaction/version/CAS hoặc cơ chế tương đương.

Với store nhiều hệ (Redis + SQL + event bus), một thao tác nguyên tử trên Redis **không tự tạo transaction xuyên toàn bộ hạ tầng**. Cần xác định nguồn trạng thái chuẩn và cơ chế bù/khôi phục có thể kiểm chứng.

## 13. Cache introspection: vì sao thu hồi có thể chậm đến RS?

RS có thể cache response `active:true` để tránh gọi AS mỗi request. Khi token bị revoke ở AS, **cache dương đã lưu không tự biến mất** nếu không có invalidation.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client/Attacker
    participant R as Resource Server
    participant K as Introspection Cache
    participant A as Authorization Server
    participant E as Risk Engine
    C->>R: AT1
    R->>A: Introspect AT1
    A-->>R: active=true, exp, aud, scope
    R->>K: Cache positive TTL=20 giây
    E->>A: Xác nhận leak, revoke AT1
    A->>A: Commit REVOKED
    C->>R: Dùng lại AT1
    R->>K: Cache lookup
    K-->>R: active=true còn TTL
    Note over R: Có thể còn chấp nhận nếu policy cho phép
    R->>A: Introspect sau TTL hoặc cache invalidation
    A-->>R: active=false
    R-->>C: 401 invalid_token khi phù hợp
```

Một giới hạn TTL dương hữu ích:

```text
positive_cache_ttl =
    min(policy_ttl, max(0, token_exp - current_time))
```

Nếu token còn 4 giây đến `exp`, cache không được giữ kết quả dương 20 giây. Nếu AS không cung cấp `exp`, RS cần TTL chặt theo hợp đồng hoặc từ chối khi policy bắt buộc có hạn tuyệt đối.

### 13.1. Cơ chế giảm độ trễ thu hồi

| Cơ chế | Ưu điểm | Hạn chế |
|---|---|---|
| **TTL introspection ngắn** | Dễ hiểu, giảm thời gian giữ dữ liệu dương cũ | Tăng QPS/latency AS |
| **Push invalidation** | Có thể phản ứng sớm với revoke | Phải xác thực event, chống mất/thứ tự sai, hỗ trợ replay/recovery |
| **RS kiểm tra lại với request nhạy cảm** | Giảm cửa sổ lạm dụng ở thao tác quan trọng | Tăng phụ thuộc AS, latency |
| **Central gateway kiểm tra token** | Chính sách có thể được tập trung | Có nguy cơ bypass hoặc cache nhiều lớp |
| **Epoch/version check ở đường xác minh** | Hữu ích cho revoke tập token | Cần nguồn trạng thái nhất quán |
| **Access token TTL ngắn** | Giới hạn thời gian token sống tự nhiên | Không thay thế thu hồi khẩn cấp; tăng nhu cầu refresh |

**SLO thu hồi** phải xét thời gian từ lúc nhận một yêu cầu thu hồi đáng tin đến lúc các request dùng credential cũ bị từ chối, gồm **AS store → replication → introspection → RS/gateway cache → request đang xử lý**.

### 13.2. Không tái sử dụng cache sai ngữ cảnh

Cache key không chỉ dựa trên chuỗi token nếu AS trả metadata phụ thuộc caller. Nên ràng buộc với **issuer/AS đáng tin, Resource Server/audience và policy version**, tránh chia sẻ kết quả introspection của Orders API cho Payments API.

Tránh raw bearer token trong cache key, metric label hay log. Dùng HMAC/fingerprint có quản lý khóa và quyền truy cập phù hợp.

## 14. Khi AS hoặc token store gặp sự cố

Một điểm khác biệt quan trọng:

- **AS trả `active:false` sau xác minh:** token không được chấp nhận.
- **AS không thể xác minh vì timeout/`5xx`/store outage:** không có kết quả mới.

| Tình huống | Phân loại | Xử lý RS an toàn |
|---|---|---|
| HTTP 200 introspection, `active:false` | Token inactive | Từ chối, thường HTTP 401 |
| HTTP 200, `active:true`, aud/scope không đủ | Quyền không đủ | 401 hoặc 403 theo điều kiện cụ thể |
| HTTP 401 từ introspection | Credential của **RS** với AS có thể sai | Lỗi tích hợp, không kết luận token user bị revoke |
| HTTP 429/5xx hoặc timeout | Không có dữ liệu xác minh mới | Cache dương còn hạn nếu policy cho phép; nếu không **fail closed** |
| KV key missing và AS xác minh thành công | Không có bản ghi token | Có thể `active:false` |
| KV timeout | Không biết token có bản ghi hợp lệ không | Lỗi dịch vụ, không giả định `active:false` |
| Cache RS đã hết TTL | Kết quả cũ không còn được phép dùng | Không gia hạn chỉ vì AS outage |

Khi không có cache đáng tin còn hạn, RS nên trả lỗi dịch vụ phù hợp, ví dụ `503 Service Unavailable`, thay vì tự chấp nhận token hoặc giả `invalid_token`. **Fail closed không có nghĩa mọi trường hợp đều phải trả 401**.

### 14.1. Thu hồi khi hệ thống trạng thái không khả dụng

Nếu một lệnh revoke tới AS thất bại vì store outage, **không được báo thành công chắc chắn**. Có thể kích hoạt những biện pháp tạm thời đã được thiết kế sẵn:

- Chặn ở gateway bằng denylist/epoch có độ tin cậy đủ mạnh.
- Tạm disable client/token issuance theo nguồn điều khiển khác nếu phù hợp.
- Giảm hoặc vô hiệu khả năng dùng cache dương trong đường rủi ro cao.
- Lưu lệnh thu hồi vào hàng đợi bền vững có trạng thái `PENDING`, idempotent retry và theo dõi.
- Escalate incident khi không thể xác nhận hiệu lực chặn trong SLO.

**Hàng đợi thu hồi chưa xử lý không phải là token đã bị thu hồi.** Dashboard phải phân biệt `REQUESTED`, `COMMITTED`, `PROPAGATING` và `VERIFIED` hoặc các trạng thái tương đương.

## 15. Chọn lỗi HTTP cho Resource Server và ứng dụng

Khi một bearer access token đã bị thu hồi, RS có thể phản hồi theo RFC 6750:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
```

Nếu token được AS xác nhận active, đúng audience nhưng thiếu quyền scope:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:write"
```

Khi AS không khả dụng và RS không còn cache hợp lệ:

```http
HTTP/1.1 503 Service Unavailable
Cache-Control: no-store
```

**Không tiết lộ chi tiết điều tra** trong response, ví dụ `"device x bị nghi chiếm quyền"`, người phụ trách hay nguồn SIEM. Dùng correlation ID để hỗ trợ điều tra trong audit có hạn quyền.

### 15.1. Client phản ứng thế nào khi AT bị revoke?

- Với `401 invalid_token`, client có thể thử lấy AT mới **một lần** nếu còn grant/RT hợp lệ và policy cho phép; không retry vô hạn.
- Nếu grant/RT family cũng đã revoke, token endpoint có thể trả `invalid_grant`; chuyển sang re-authorization hoặc hỗ trợ khôi phục tài khoản.
- `403 insufficient_scope` không phải tín hiệu “cứ refresh cùng RT sẽ có quyền cao hơn”.
- `503` do outage không nên làm client xóa toàn bộ phiên hợp lệ hay yêu cầu nhập mật khẩu lặp.
- Với request nghiệp vụ có side effects, retry phải tuân thủ **idempotency**; không gửi lại lệnh thanh toán mù quáng.

## 16. Tình huống thực tế 1: bearer access token bị lộ trong log

Nền tảng có `Orders Portal`, `Orders API`, AS và opaque access token AT1:

```text
AT1: opaque bearer credential
aud: orders-api
scope: orders:read
exp: 09:30:00 UTC
AS introspection cache policy tại RS: tối đa 15 giây
```

Đội vận hành phát hiện AT1 đã bị ghi nguyên vào một log không được bảo vệ đúng lúc **09:20:00 UTC**.

| Mốc UTC | Hành động | Trạng thái mong đợi |
|---|---|---|
| 09:20:00 | Xác nhận log thật, liên kết token theo fingerprint đáng tin | Tạo security event có phạm vi AT1 |
| 09:20:03 | AS ghi AT1 `REVOKED` hoặc tombstone tương đương | Introspection mới `active:false` |
| 09:20:04 | Phát invalidation tới Orders API/gateway nếu có | Giảm cửa sổ cache dương |
| 09:20:05 | Kiểm tra introspection trực tiếp từ caller được phép | Nhận `active:false` |
| 09:20:07 | Thử request qua tất cả đường Orders API có liên quan | Nhận 401, không được dùng AT1 |
| 09:20:15 | Cache TTL cũ hết hạn trong giả định không invalidation | Hết cửa sổ cache dương đã được thiết kế |
| Sau incident | Redact log, kiểm tra quyền đọc log, đánh giá RT/grant có bị ảnh hưởng | Xử lý nguyên nhân gốc, không chỉ revoke một lần |

Các mốc trên là **ví dụ về tiến trình và kỳ vọng**, không phải bảo đảm mặc định của OAuth hoặc Redis. Nếu RS có cache nhiều lớp với TTL dài hơn 15 giây, việc xác minh phải kiểm tra cả các lớp đó.

### 16.1. Có cần thu hồi refresh token không?

Nếu **chỉ AT1** lộ trong log nhưng client backend và RT được bảo vệ, có thể bắt đầu bằng revoke AT1. Nếu log cũng chứa refresh request, client secret, bearer token nhiều phiên hoặc đã có dấu hiệu account compromise, cần mở rộng sang **RT family/grant/client** theo risk policy.

**Không đánh đồng “một token lộ” với “mọi credential thuộc user đều lộ”** mà không đánh giá. Nhưng cũng không thu hồi quá hẹp khi kẻ tấn công có khả năng tiếp tục cấp token mới.

## 17. Tình huống thực tế 2: phát hiện refresh token reuse

Client `mobile-orders-app` dùng RT rotation. AS đã chấp nhận RT7 và cấp RT8. Sau đó RT7 bị gửi lại qua một request không khớp chính sách.

```mermaid
sequenceDiagram
    autonumber
    participant C as Mobile Client
    participant A as Authorization Server
    participant S as Refresh Family Store
    participant X as Reuse Attempt
    C->>A: Refresh RT7 hợp lệ
    A->>S: Atomic mark RT7 CONSUMED, RT8 ACTIVE
    S-->>A: Commit OK
    A-->>C: AT8 + RT8
    X->>A: Gửi lại RT7
    A->>S: Kiểm tra RT7 = CONSUMED
    S-->>A: Reuse detected
    A->>S: Revoke RT family theo policy
    A-->>X: invalid_grant hoặc lỗi phù hợp
    A->>A: Security event và audit
    Note over A: Cân nhắc AT còn active thuộc grant/family
```

**Phản ứng có thể phù hợp:** vô hiệu RT family, điều tra session/thiết bị, cân nhắc revoke AT từ family và yêu cầu re-authorization. Cần xử lý false positive do multi-tab/multi-instance concurrency nhưng **không bỏ qua bằng chứng RT cũ đã consumed**.

### 17.1. Hạn chế tác động không cần thiết

Nếu chỉ một session trên một thiết bị dùng RT family riêng, không tự revoke **mọi session trên mọi thiết bị** khi không có bằng chứng account takeover rộng hơn. Nếu đã có tín hiệu chiếm đoạt tài khoản, mở rộng phạm vi theo policy và có audit.

## 18. Tình huống thực tế 3: lộ client credential của đối tác

Đối tác `partner-sync` sử dụng `client_credentials` để xin access token gọi `Inventory API`. Đội bảo mật phát hiện private key/client secret bị lộ và có dấu hiệu token issuance từ hạ tầng lạ.

Chỉ thu hồi AT hiện tại là **chưa đủ**, vì attacker có thể tiếp tục gọi token endpoint và xin AT mới nếu client credential vẫn hợp lệ.

Một runbook phù hợp:

1. Xác nhận client registration và thời gian credential bị lộ.
2. **Disable hoặc vô hiệu client credential** để chặn issuance mới.
3. Thu hồi AT còn active từ client nếu sự cố yêu cầu khóa ngay; dùng epoch/grant-state gating nếu số lượng lớn.
4. Xoay credential/khóa, kiểm tra cấu hình mTLS/private_key_jwt và quyền client.
5. Kiểm tra API/gateway ở các region còn chấp nhận token cũ không.
6. Phân tích truy cập dữ liệu/scope/audience trong cửa sổ nghi ngờ.
7. Re-enable theo phê duyệt; **không làm token cũ hồi sinh**.

Với mô hình chỉ `client.status=DISABLED` lúc introspection, **re-enable có thể khiến token cũ còn hạn active lại**. Cần tombstone hoặc **security epoch không đảo ngược** nếu chính sách yêu cầu token trước incident vô hiệu vĩnh viễn.

## 19. Phân quyền và kiểm toán các lệnh thu hồi

Một lệnh revoke diện rộng có thể gây ảnh hưởng lớn. Chính bản thân chức năng thu hồi cần được bảo vệ:

| Đối tượng | Khả năng nên được cấp | Giới hạn |
|---|---|---|
| OAuth client hợp lệ | Revoke token/grant mà nó được phép quản lý theo RFC 7009 | Không revoke token của client khác |
| Resource owner/ứng dụng người dùng | Đăng xuất thiết bị, ngắt kết nối ứng dụng qua luồng đã xác thực | Không thao tác lên session người khác |
| Risk engine | Kích hoạt hành động theo policy/event xác thực | Threshold, phạm vi tối đa, idempotency và audit |
| SOC/on-call | Thu hồi khẩn cấp sau xác minh | Có escalation/two-person rule cho diện rộng khi cần |
| Platform administrator | Quản lý policy/credential với quyền phù hợp | Không dùng quyền toàn cục cho mọi sự kiện nhỏ |
| Resource Server | Thông thường **kiểm tra** trạng thái, không tự ý quản lý mọi token | Credential introspection chỉ cho quyền cần thiết |

### 19.1. Audit cần ghi gì?

- `event_id`, `incident_id` và nguồn sự kiện.
- Loại tín hiệu, mức độ tin cậy và quyết định policy.
- Phạm vi: token fingerprint, RT family ID, grant ID, client ID, session/tenant đã xác minh.
- Actor hoặc service được phép ra lệnh; phê duyệt nếu có.
- Trạng thái trước/sau và version/revision dùng ở điểm commit.
- Thời gian request, commit, invalidation và thời gian **RS lần đầu từ chối**.
- Kết quả xác minh từng tuyến API/region, blocker hoặc cơ chế khắc phục.
- Nguyên nhân gốc và hành động phục hồi.

**Không ghi raw access token/refresh token, client secret, private key, DPoP proof hoặc Authorization header.** Dùng fingerprint/HMAC cho correlation, tách quyền truy cập audit và đặt retention phù hợp với yêu cầu pháp lý/nội bộ.

### 19.2. Chống lạm dụng hệ thống phát hiện

Risk engine có thể trở thành điểm gây DoS nếu nguồn event bị giả mạo. Cần:

1. Xác minh nguồn, chữ ký/kênh xác thực và schema sự kiện.
2. Chống trùng `event_id`, kiểm soát thứ tự/revision.
3. Chặn event từ nguồn chỉ có độ tin cậy thấp gây revoke toàn tenant.
4. Giới hạn tần suất/volume revocation theo policy, nhưng không trì hoãn incident nghiêm trọng đã được xác nhận nếu có đường khẩn cấp.
5. Giám sát tỷ lệ false positive và khả năng appeal/recovery.

## 20. Khả năng chịu lỗi của pipeline phát hiện và thu hồi

Trong hệ thống phân tán có event queue, store và cache, một lệnh thu hồi có thể đi qua nhiều bước:

```text
Detector -> Risk decision -> Revocation service
         -> Token/grant store commit
         -> Invalidation event
         -> AS instances / Gateway / Resource Server
         -> Verification and audit
```

Các trạng thái nên được theo dõi tách biệt:

| Trạng thái ví dụ | Ý nghĩa | Được phép tuyên bố? |
|---|---|---|
| `DETECTED` | Có tín hiệu rủi ro mới | **Chưa** thu hồi |
| `DECISION_APPROVED` | Policy hoặc người có quyền phê duyệt | **Chưa** chắc store đã ghi |
| `REVOCATION_COMMITTED` | Nguồn trạng thái có thẩm quyền đã lưu revoke | AS có thể trả inactive khi đọc đúng trạng thái |
| `INVALIDATION_DISPATCHED` | Sự kiện xóa cache đã gửi | **Chưa** chắc mọi consumer đã nhận |
| `ENFORCEMENT_VERIFIED` | Đã kiểm chứng các đường RS thuộc phạm vi trong SLO | Có bằng chứng chặn theo phạm vi đã test |
| `FAILED_OR_DEGRADED` | Một bước không hoàn thành hoặc SLO bị vi phạm | Phải báo sự cố, không tô trạng thái thành success |

**At-least-once delivery** của queue có thể tạo sự kiện lặp; xử lý nên idempotent. **Out-of-order delivery** có thể khiến cache nhận event cũ sau event mới; nên có revision/version monotonic hoặc cơ chế đồng bộ trạng thái cuối.

### 20.1. Cẩn thận với cache invalidation kiểu “best effort”

Nếu invalidate event thất lạc, RS có thể chấp nhận token đến hết TTL. Vì vậy **TTL dương hữu hạn vẫn cần thiết** ngay cả khi đã có push invalidation. Nếu security SLO yêu cầu nhỏ hơn TTL fallback, cần bổ sung cơ chế đồng bộ/đường xác minh mạnh hơn, không chỉ giả định event luôn đến.

### 20.2. Snapshot restore và token hồi sinh

```text
10:00  Backup: token AT1 = ACTIVE
10:05  Security event: revoke AT1
10:10  Restore backup từ 10:00
10:11  Nếu không có revocation log/epoch bền vững, AT1 có thể ACTIVE lại
```

Điều này đặc biệt nguy hiểm trong incident. Cần **revocation tombstone, durable event log, security epoch từ nguồn độc lập hoặc một quy trình khóa toàn bộ token bị nghi ảnh hưởng khi restore**, tùy kiến trúc. Không khôi phục backup cũ rồi bật introspection mà chưa kiểm tra khả năng hồi sinh token.

## 21. Pseudocode: đánh giá rủi ro và thực thi thu hồi

Ví dụ sau chỉ là **mô hình kiến trúc**, không phải mã production và không thay thế chính sách bảo mật đã được kiểm duyệt:

```text
handle_security_signal(signal):
    if not authenticate_event_source(signal):
        reject_untrusted_signal()
        return

    if already_processed(signal.event_id):
        return previous_result

    context = correlate_signal_to_token_family_grant_client(signal)
    if context is ambiguous:
        record_for_investigation()
        apply_narrow_non_destructive_controls_if_authorized()
        return PENDING_REVIEW

    risk = assess_confidence_severity_and_blast_radius(signal, context)
    if risk.requires_manual_approval:
        return PENDING_APPROVAL

    target = choose_smallest_sufficient_revocation_scope(risk, context)

    result = commit_irreversible_revocation(
        target,
        reason_code=risk.reason_code,
        expected_revision=context.state_revision,
        event_id=signal.event_id
    )

    if not result.committed:
        raise_incident_and_retry_safely()
        return FAILED_OR_PENDING

    enqueue_authenticated_invalidation(target, result.new_revision)
    verify_denial_via_trusted_introspection_and_api_paths(target)
    return COMMITTED_WITH_VERIFICATION_STATUS
```

### 21.1. Ví dụ policy theo mức rủi ro

```yaml
# Policy minh họa; KHÔNG phải cú pháp OAuth chuẩn.
rules:
  - event: confirmed_access_token_exposure
    confidence: high
    action: revoke_specific_access_token
    verify_enforcement: true

  - event: refresh_token_reuse_after_rotation
    confidence: high
    action: revoke_refresh_family
    consider_related_access_tokens: true

  - event: unverified_ip_change
    confidence: low
    action: monitor_or_step_up
    auto_revoke_all_user_sessions: false

  - event: confirmed_client_private_key_compromise
    confidence: high
    action: disable_client_and_revoke_affected_grants
    require_recovery_approval: true
```

**Không triển khai nguyên mẫu này mà chưa thống nhất semantics với AS, SIEM và bộ phận ứng cứu.** Ví dụ cho thấy chính sách phải phân biệt **bằng chứng**, **phạm vi**, **hành động** và **mức yêu cầu kiểm chứng**.

## 22. Ma trận kiểm thử thu hồi theo rủi ro

Các test cần chạy xuyên **risk engine → AS/token store → introspection → RS/gateway**, không chỉ kiểm tra cờ `REVOKED` trong database.

| Ca kiểm thử | Tình huống | Kỳ vọng |
|---|---|---|
| AT bị lộ có bằng chứng | Fingerprint liên kết đúng AT1 | Thu hồi AT1, introspection mới `active:false` |
| Tín hiệu IP đơn lẻ | Người dùng đổi IP qua mobile/VPN | Không tự revoke toàn account theo rule thiếu bằng chứng |
| Event giả mạo | Caller không được phép gửi incident | Từ chối event, không thay token state |
| Event lặp | Cùng `event_id` tới ba lần | Thu hồi idempotent, không tăng side effects vô hạn |
| Event sai thứ tự | Event revision cũ đến sau mới | Không phục hồi trạng thái token đã revoked |
| Unknown token tại revoke endpoint | Token không tồn tại nhưng caller hợp lệ | RFC 7009 có thể trả 200, không lộ token existence |
| Client sai quyền | Client A cố revoke token client B | Từ chối theo client ownership/authorization |
| Chỉ revoke AT | RT cùng grant còn hợp lệ theo policy | Không giả định RT tự revoked; test chính sách cascade |
| Revoke RT | Có AT liên quan đã cấp | Xác minh chính sách AS có/không vô hiệu AT cũ |
| Reuse RT sau rotation | RT1 đã consumed, bị gửi lại | Phát hiện reuse, hành động family theo policy |
| Refresh concurrency | Hai tab cùng gửi RT1 | Không cấp hai RT mới; audit để phân biệt race/replay |
| Client credential compromise | Secret/key lộ và AS disable client | Không phát hành AT mới, xử lý AT cũ đúng policy |
| Re-enable client | Token trước incident còn `exp` | Không hồi sinh nếu policy irreversible revoke |
| DPoP proof replay | Trùng `jti`/`ath` sai | RS từ chối proof, điều tra/revoke theo policy |
| mTLS binding sai | Chứng thư không khớp token | RS từ chối dù token active |
| Scope/audience sai | Token active nhưng đích/quyền khác | RS vẫn từ chối |
| Introspection inactive | AS HTTP 200 `active:false` | RS trả 401 / invalid_token khi phù hợp |
| Introspection credential RS sai | AS HTTP 401 | Phân loại lỗi tích hợp, không suy user token revoked |
| AS timeout, không cache | Không có kết quả xác minh mới | RS fail closed, lỗi dịch vụ |
| AS timeout, cache còn hạn | Cache dương đang trong TTL cho phép | Dùng đúng giới hạn và kiểm tra policy, không kéo dài |
| Cache dương sau revoke | TTL 20 giây, chưa invalidation | Đo cửa sổ chấp nhận còn lại; không tuyên bố revoke tức thì |
| Invalidation thất lạc | Một RS không nhận event | TTL fallback và alert/SLO vẫn phải hoạt động |
| Multi-region replica lag | Revoke ở A, introspect ở B | Không vượt consistency/SLO đã cam kết |
| Revoke đồng thời refresh | AS phát hành AT2 ngay lúc revoke grant | Transaction/version check ngăn phát hành trái policy |
| KV write failure | Lệnh revoke không commit | Không báo completed; escalation và biện pháp tạm |
| Restore snapshot cũ | Snapshot trước incident chứa AT ACTIVE | AT đã revoked không trở lại active theo recovery design |
| Batch revoke | Hàng triệu AT thuộc một client | Epoch/grant-state gating chặn đúng tập, không quét vô hạn |
| False positive confirmed | Sự kiện ban đầu được xác định không phải tấn công | Không reactivate credential cũ đã revoke; hỗ trợ cấp mới an toàn |
| Multi-tenant incident | Tín hiệu ở tenant A | Không ảnh hưởng tenant B ngoài phạm vi được phê duyệt |
| Log redaction | Event có access token thật | Không lộ raw token/secret ở SIEM, queue, cache hay metrics |

## 23. SLO, metrics và quy trình ứng cứu

Đừng chỉ đo số lệnh `revoke` đã gọi. Cần đo **khả năng chặn thật** sau quyết định bảo mật.

### 23.1. Metrics quan trọng

| Metric | Câu hỏi |
|---|---|
| `risk_event_to_decision_latency` | Mất bao lâu từ tín hiệu đáng tin đến quyết định? |
| `decision_to_commit_latency` | Mất bao lâu để ghi trạng thái revoke? |
| `commit_to_introspection_inactive_latency` | Bao lâu đến khi AS instance kiểm tra báo inactive? |
| `revocation_to_denial_latency` | Mất bao lâu đến khi RS/gateway từ chối credential? |
| `invalidation_delivery_lag` | Cache nhận sự kiện chậm bao nhiêu? |
| `revocation_failure_rate` | Bao nhiêu lệnh fail/timeout hoặc pending? |
| `refresh_reuse_detected` | Có bao nhiêu sự kiện RT reuse? |
| `false_positive_rate` | Bao nhiêu sự kiện bị đánh giá nhầm? |
| `forced_reauthorization_rate` | Người dùng bị yêu cầu đăng nhập lại sau revoke nhiều đến mức nào? |
| `client_disable_issuance_block_rate` | AS có còn cấp token mới cho client disabled không? |
| `restore_revocation_integrity_checks` | Recovery có giữ nguyên trạng thái đã revoked không? |

Với SLO “95% token bị chặn trong 5 giây”, cần nói rõ **mốc bắt đầu**, **tập Resource Server thuộc phạm vi**, **phần trăm/đuôi p99**, và xử lý **request đã in-flight**. Một p95 tốt không loại trừ một nhóm region còn chấp nhận token lâu hơn.

### 23.2. Runbook ngắn cho incident

1. **Xác thực tín hiệu:** kiểm tra nguồn sự kiện và bằng chứng trực tiếp.
2. **Xác định phạm vi:** fingerprint/token → session/RT family → grant → client → tenant nếu cần.
3. **Ngăn phát hành mới khi cần:** disable client/credential hoặc revoke grant/RT, không chỉ xóa AT.
4. **Ghi revoke ở nguồn trạng thái tin cậy:** có transaction/version và audit.
5. **Invalidate cache/propagate revision** với sự kiện được xác thực.
6. **Kiểm chứng denial thực tế:** introspection và request qua các RS/region liên quan.
7. **Khắc phục nguồn rò:** logs, secret, client device, cấu hình hoặc hệ thống bị xâm nhập.
8. **Recovery có kiểm soát:** cấp credential mới, xoay khóa, xác thực lại nếu cần.
9. **Đánh giá sau incident:** false positive, SLO, cửa sổ lạm dụng và kiểm thử regression.

## 24. Những hiểu lầm thường gặp

**“Token chưa hết hạn nên không thể thu hồi.”** Sai. Thu hồi có thể làm token `active:false` trước `exp` theo policy AS.

**“Chỉ cần AS ghi `REVOKED` là mọi API sẽ chặn ngay.”** Sai. Introspection cache, replica và request đang xử lý tạo độ trễ; cần kiểm chứng.

**“HTTP 200 từ revocation endpoint chứng minh token đã bị chặn toàn cầu.”** Sai. Nó phản ánh xử lý endpoint; không phải kết quả test mọi RS/cache.

**“Thu hồi refresh token chắc chắn vô hiệu mọi access token đã cấp.”** Không mặc nhiên. RFC 7009 có quy tắc khuyến nghị và khả năng cascade, nhưng cần kiểm tra chính sách cụ thể.

**“Refresh token reuse luôn chứng minh attacker.”** Không tuyệt đối: client concurrency/timeout/rotation race cũng có thể gây reuse. Vẫn phải thực thi replay policy và điều tra.

**“Một IP lạ thì nên revoke mọi session của user.”** Không nhất thiết. IP thay đổi có nhiều nguyên nhân hợp lệ; đánh giá bằng chứng và hậu quả false positive.

**“DPoP/mTLS không cần revocation.”** Sai. Token và khóa/chứng thư vẫn có thể bị lộ cùng nhau hoặc không còn được phép sử dụng.

**“Disable client là tự động revoke mọi AT cũ theo OAuth chuẩn.”** Sai. Cần policy AS liên kết client state và token/grant state.

**“Re-enable client nên khôi phục tất cả token cũ.”** Không an toàn trong incident. Dùng epoch/tombstone hoặc issuance mới để không hồi sinh credential đã revoke.

**“Không tìm thấy token trong KV và KV timeout là giống nhau.”** Sai. Key missing có thể là token inactive; timeout là không có kết quả xác minh mới.

**“Fail closed nghĩa mọi lỗi phải trả 401 invalid_token.”** Sai. Outage introspection thường cần lỗi dịch vụ như `503`; không giả thông tin token.

**“Thu hồi một access token sẽ loại mọi quyền ở mọi tenant.”** Không mặc nhiên. Phạm vi action phải được xác định và kiểm tra, tránh ảnh hưởng tenant khác.

**“Lưu nguyên bearer token trong audit để tra cứu sẽ dễ hơn.”** Nguy hiểm. Audit bị lộ có thể biến thành nguồn token mới; dùng fingerprint/HMAC và giới hạn quyền truy cập.

## 25. Checklist thiết kế thu hồi theo rủi ro

1. **Định nghĩa danh mục tín hiệu** và độ tin cậy: token leak, RT reuse, client secret compromise, anomalous behavior, user report.
2. **Không tự revoke diện rộng từ tín hiệu yếu**; có bước xác thực sự kiện, correlation và review khi cần.
3. **Định nghĩa blast radius** cho AT, RT family, grant, client, session, account và tenant.
4. **Có policy cascade cụ thể** cho revoke RT → AT và AT → RT, không dựa vào giả định.
5. **Hỗ trợ RFC 7009** khi phù hợp, bảo vệ revocation endpoint và không tiết lộ token existence.
6. **AS quản lý trạng thái opaque token** qua token store/fingerprint, revoke flag, tombstone hoặc epoch.
7. **Không re-activate credential đã revoke** khi phục hồi hoặc re-enable; cấp token mới hợp lệ.
8. **Triển khai refresh rotation atomic** và replay detection theo RFC 9700/profile đã dùng.
9. **Kiểm tra sender constraint** của DPoP/mTLS; không downgrade khi proof bị lỗi.
10. **Commit revoke nhất quán** với client/grant state; xử lý race phát hành/refresh.
11. **Tách trạng thái requested/committed/verified** để không báo thành công trước khi RS chặn.
12. **RS dùng introspection tin cậy** và `active:false` để từ chối; vẫn xác minh scope/audience/exp/quyền khi active.
13. **Giới hạn introspection cache TTL**, không vượt `exp`; hỗ trợ invalidation có xác thực và versioning.
14. **Đo revocation-to-denial latency** qua gateway/RS/region và request đang chạy.
15. **Fail closed khi AS/store lỗi** và không có cache còn hạn; phân biệt outage với token inactive.
16. **Tạo audit đủ điều tra nhưng không log raw token**, secret hoặc DPoP proof.
17. **Bảo vệ quyền revoke** theo least privilege, phê duyệt đặc biệt cho sự kiện tác động rộng.
18. **Kiểm thử recovery/failover/restore**, chống token đã revoked sống lại từ snapshot cũ.
19. **Có luồng người dùng khôi phục** khi false positive/incident được xử lý, không tự hồi sinh token cũ.
20. **Kiểm thử end-to-end** cả positive/negative, RT replay, cache delay, multi-region và sự cố hạ tầng.

## 26. Kết luận

**Thu hồi khi phát hiện rủi ro** là khả năng chuyển **bằng chứng sự cố** thành **quyết định vô hiệu hóa token/grant/client đúng phạm vi và đúng thời điểm**, không chờ access token tự hết hạn. Với **opaque access token**, Authorization Server có thể ghi trạng thái thu hồi và để Resource Server xác minh qua **introspection `active:false`**, nhưng vẫn phải xử lý **cache dương, replication lag, race condition và khôi phục sau lỗi**.

Một thiết kế an toàn kết hợp **đánh giá tín hiệu đáng tin, chọn blast radius vừa đủ, RFC 7009 revocation, RFC 7662 introspection, refresh token rotation/replay detection, bảo vệ DPoP/mTLS khi có, revocation epoch/tombstone, fail-closed và audit có kiểm chứng**. Mục tiêu cuối cùng không chỉ là “đã gọi API revoke”, mà là **credential có rủi ro thực sự không còn được Resource Server chấp nhận trong SLO đã công bố**, đồng thời giảm false positive và có đường phục hồi an toàn.

**Tài liệu chuẩn tham khảo:** RFC 6749 (OAuth 2.0 Authorization Framework); RFC 6750 (Bearer Token Usage, `invalid_token` và `insufficient_scope`); **RFC 7009 (OAuth 2.0 Token Revocation)**; **RFC 7662 (OAuth 2.0 Token Introspection)**; RFC 8705 (OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens); RFC 8707 (Resource Indicators); RFC 9449 (Demonstrating Proof-of-Possession — DPoP); RFC 9700 (OAuth 2.0 Security Best Current Practice).
