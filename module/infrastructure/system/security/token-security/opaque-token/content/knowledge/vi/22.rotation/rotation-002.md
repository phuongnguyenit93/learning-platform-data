# Refresh token rotation trong OAuth 2.0 và hệ thống opaque access token

> **Chương:** Rotation  
> **Bài học:** Refresh token rotation  
> **Phạm vi:** OAuth 2.0, opaque access token, refresh token, Authorization Server (AS), OAuth client/BFF và Resource Server (RS).  
> **Mục tiêu:** Hiểu cơ chế thay refresh token sau mỗi lần sử dụng, cách phát hiện token cũ bị dùng lại, quản lý refresh token family và grant, đồng thời triển khai atomic rotation, lưu trữ an toàn, xử lý cạnh tranh và lỗi mạng mà không mở rộng quyền truy cập.

## 1. Refresh token rotation là gì?

**Refresh token rotation** là cơ chế mà khi client dùng một refresh token hợp lệ để xin access token mới, Authorization Server **cấp một refresh token mới và làm mất hiệu lực refresh token vừa sử dụng**. Những lần refresh tiếp theo phải dùng **giá trị mới nhất**.

Giả sử client đăng nhập lần đầu được:

```text
Access token A1:  hiệu lực tới 10:15.
Refresh token R1: dùng để yêu cầu token mới khi A1 sắp hết hạn.
```

Lúc 10:14, client gửi R1 đến AS:

```text
Client -- R1 --> AS
AS xác minh R1 và trạng thái grant.
AS đánh dấu R1 đã được sử dụng.
AS cấp access token A2 và refresh token R2.

Sau đó:
  R1: không được sử dụng lại
  R2: refresh token hiện hành
  A2: access token client sẽ trình tới RS
```

Lần refresh tiếp theo, client gửi **R2** để nhận **R3**, không gửi lại R1.

Một chuỗi rotation:

```text
R1 (used) -> R2 (used) -> R3 (current) -> R4 (future)
                    |
                    +-- Chỉ R3 đang được quyền refresh
                        nếu grant/family vẫn hợp lệ.
```

**Rotation không phải gia hạn giá trị refresh token cũ.** Nó là **thay credential**, nên client phải thay bản lưu của mình. Hệ thống có thể dùng opaque access token; định dạng access token và việc rotation của refresh token là **hai lựa chọn khác nhau**.

## 2. Vì sao phải rotate thay vì dùng mãi một refresh token?

Refresh token thường tồn tại lâu hơn access token và có thể cho phép xin nhiều access token. Nếu một refresh token cố định bị đánh cắp, attacker có thể thử dùng credential đó nhiều lần trong thời gian dài mà không cần biết mật khẩu người dùng.

Xét hai phương án:

| Thuộc tính | Refresh token cố định | Refresh token rotation |
| --- | --- | --- |
| Giá trị dùng cho lần refresh sau | Có thể giữ R1 | Phải thay R1 bằng R2, rồi R3 |
| Khi credential bị sao chép | Hai bên có thể tiếp tục sử dụng cùng secret | Bên dùng **giá trị cũ** có thể bị phát hiện |
| Khả năng phát hiện replay | Cần cơ chế bổ sung | Có thể phát hiện **reuse** của token đã tiêu thụ |
| Yêu cầu lưu trạng thái AS | Cần trạng thái grant/token | Cần cả lineage/version và consumed/revoked state |
| Độ phức tạp nhiều replica | Tương đối thấp hơn | Cần tránh đồng thời dùng cùng token |
| Lỗi mất response sau refresh | Có thể thử lại token cũ tùy policy | Rất nhạy: token cũ có thể đã bị vô hiệu |

Lợi ích bảo mật nổi bật là **reuse detection**. Khi AS thấy một refresh token đã được sử dụng hợp lệ trước đó xuất hiện thêm lần nữa, đây có thể là dấu hiệu một bản sao refresh token bị lộ.

Tuy nhiên, **AS thường không thể phân biệt chắc chắn** request thứ hai đến từ attacker hay từ client hợp lệ bị race/retry. Vì vậy cần đồng thời thiết kế ứng dụng gửi request refresh đúng cách và chính sách AS ứng phó an toàn.

## 3. Phân biệt access token, refresh token và grant

| Thành phần | Được gửi đến đâu? | Vai trò | Có bị rotation tác động trực tiếp không? |
| --- | --- | --- | --- |
| **Access token** | Resource Server | Xin truy cập API với audience/scope đã cấp | Được **cấp mới** khi refresh, nhưng token access cũ không mặc nhiên bị revoke |
| **Refresh token** | Authorization Server token endpoint | Xin access token mới mà không cần đi lại toàn bộ luồng ủy quyền | **Có**: giá trị cũ bị thay bằng giá trị mới |
| **Authorization grant** | AS giữ/đánh giá quyền | Cơ sở quyền mà token phát sinh từ đó | Có thể bị thu hồi khi reuse/rủi ro theo chính sách |
| **Client authentication credential** | AS tại token endpoint | Xác thực confidential OAuth client | **Không** tự thay đổi chỉ vì refresh rotation |
| **AS login session** | AS / IdP | Phiên đăng nhập với nhà cung cấp danh tính | Không đồng nhất với refresh family |
| **BFF application session** | Backend/browser | Ánh xạ phiên app tới token lưu phía server | Cần đồng bộ nếu refresh thất bại hoặc family bị revoke |

**Refresh token không được trình tới Resource Server như Bearer access token.** RS nhận opaque access token và có thể introspect theo RFC 7662; việc rotation diễn ra giữa **client và Authorization Server**, không phải thao tác của RS.

Một OAuth client có thể giữ access token A1 cho tới khi hết hạn hoặc theo policy. Refresh token rotation **không mặc nhiên** vô hiệu access token A1. Khi phát hiện compromise, AS có thể chọn thu hồi access token liên quan nếu hỗ trợ trạng thái đó, nhưng phải định nghĩa rõ.

## 4. Vai trò của từng thành phần trong rotation

```mermaid
flowchart LR
    U[Resource Owner / User] -->|Đăng nhập và cấp quyền| C[OAuth Client / BFF]
    C -->|Authorization code exchange| AS[Authorization Server]
    AS -->|A1 + R1| C
    C -->|Bearer A1| RS[Resource Server]
    C -->|R1 tại token endpoint| AS
    AS -->|Atomic consume R1, create R2| DB[(Refresh Family Store)]
    AS -->|A2 + R2| C
    RS -->|Introspect opaque A2| AS
```

**Client** phải bảo vệ refresh token hiện hành, chỉ cho phép một request refresh có ý nghĩa tại một thời điểm cho cùng session/family, và lưu token mới an toàn.

**AS** phải xác thực/phân quyền client, kiểm grant, xác minh refresh token đúng loại và chưa được sử dụng, thực hiện rotation **nguyên tử**, rồi phát hiện reuse theo chính sách.

**Token state store** phải giữ đủ thông tin lineage/consumed/version để không quên token cũ đã bị dùng, kể cả khi nhiều AS instance xử lý đồng thời.

**RS** chỉ kiểm access token mới/cũ theo trạng thái, thời gian, issuer, audience, scope và quyền nghiệp vụ. RS không được coi access token hợp lệ chỉ vì client vừa refresh thành công.

## 5. Những chuẩn OAuth liên quan

### RFC 6749 — Refreshing an Access Token

[RFC 6749, Section 6](https://www.rfc-editor.org/rfc/rfc6749.html#section-6) mô tả việc client trình refresh token ở token endpoint để xin access token mới. AS xác minh client khi bắt buộc, kiểm refresh token được cấp cho client đó, sau đó có thể cấp một **refresh token mới**. Nếu AS cấp refresh token mới, client phải **bỏ refresh token cũ và thay bằng giá trị mới**.

### RFC 9700 — OAuth 2.0 Security Best Current Practice

[RFC 9700](https://www.rfc-editor.org/rfc/rfc9700.html) cập nhật thực hành bảo mật OAuth hiện đại. Với **public clients được cấp refresh token**, AS phải dùng biện pháp phát hiện replay như **sender-constrained refresh token** hoặc **refresh token rotation**. Các cơ chế này có thể kết hợp khi threat model yêu cầu.

Rotation là một cơ chế phát hiện refresh token bị dùng lại: AS lưu thông tin quan hệ giữa những token được cấp và vô hiệu token trước khi cấp token tiếp theo; khi thấy token cũ được trình lại, AS có thể phát hiện nguy cơ và **thu hồi refresh token hiện hành** của family.

### RFC 7009 — Token Revocation

[RFC 7009](https://www.rfc-editor.org/rfc/rfc7009.html) mô tả cách client yêu cầu thu hồi token. **Rotation** thường là một phần bình thường của refresh flow; **revocation** là chủ động vô hiệu hóa credential/grant theo chính sách. Khi phát hiện refresh token reuse, AS có thể áp dụng revocation với family/grant liên quan.

### RFC 7662 — Token Introspection

[RFC 7662](https://www.rfc-editor.org/rfc/rfc7662.html) giúp RS kiểm opaque **access token** qua `active` và metadata. Đây không phải giao thức quay vòng refresh token. Token endpoint refresh và introspection endpoint là hai giao tiếp khác nhau.

**Điểm cần nhớ:** RFC 6749 cho phép cấp refresh token mới; RFC 9700 đặt ra yêu cầu phòng replay thích hợp trong những trường hợp nêu trên. Không thể chỉ nhìn một ví dụ cũ của RFC 6749 rồi mặc định refresh token cố định là lựa chọn an toàn cho mọi public client ngày nay.

## 6. Khi nào client có refresh token?

Không phải mọi OAuth grant và client đều nhận refresh token.

| Loại client hoặc luồng | Có thể có refresh token? | Lưu ý |
| --- | --- | --- |
| Authorization code flow với confidential backend/BFF | Có thể, theo AS/policy | Token lưu phía server và được bảo vệ |
| Native app với authorization code + PKCE | Có thể, khi AS cho phép | Không được coi app là nơi giữ client secret tĩnh đáng tin |
| SPA public client | Có thể theo policy AS | Cần đặc biệt chú ý bảo vệ token khỏi mã độc/XSS; rotation hoặc sender constraint theo BCP |
| Client credentials grant | Thông thường **không nên** cấp refresh token | RFC 6749 nói refresh token **SHOULD NOT** được đưa vào client credentials response |
| Implicit flow cũ | Không nên là thiết kế mới cho bài toán này | Xem thực hành bảo mật hiện đại, ưu tiên code + PKCE |
| Token exchange theo RFC 8693 | Phụ thuộc response/permission cụ thể | Không suy rằng mọi exchanged token đi kèm refresh token |

**Rotation chỉ áp dụng khi có refresh token được AS cấp.** Nếu một backend `client_credentials` không có refresh token, nó có thể xin access token mới bằng client authentication phù hợp; đó là **cấp token mới**, không phải refresh token rotation.

Với public client, không đưa một static client secret vào browser/mobile rồi coi đó là client authentication mạnh. PKCE bảo vệ authorization code flow nhưng không thay thế biện pháp phòng replay refresh token.

## 7. Refresh token family là gì?

Một **refresh token family** là khái niệm triển khai biểu diễn dòng các refresh token phát sinh từ cùng một ngữ cảnh ủy quyền/session, nhằm theo dõi token hiện hành và những token đã tiêu thụ.

Ví dụ:

```text
Family F-42:
  Grant G-91
  Client storefront-bff
  Subject customer-42
  Device laptop

R1 (generation 1) --consumed--> R2 (generation 2)
                                  |
                                  +--consumed--> R3 (generation 3, CURRENT)
```

Một mô hình lưu trữ có thể gồm:

| Thuộc tính | Ví dụ | Vai trò |
| --- | --- | --- |
| `family_id` | `F-42` | Nhóm các refresh token liên quan |
| `grant_id` | `G-91` | Authorization grant được phép |
| `client_id` | `storefront-bff` | Client có quyền dùng family |
| `subject_id` | `customer-42` hoặc null | Chủ thể nếu có |
| `current_token_id` | `R3-internal` | Thành viên mới nhất |
| `generation` | 3 | Phiên bản tuyến tính |
| `family_revoked_at` | null | Thu hồi toàn family nếu có |
| `absolute_expires_at` | timestamp | Hạn tối đa của family theo policy |
| `idle_expires_at` | timestamp hoặc nullable | Hạn không hoạt động nếu được áp dụng |
| `version` | 3 | Optimistic locking / concurrency |
| `last_rotated_at` | timestamp | Quan sát vận hành |

Mỗi refresh token record còn có `lookup_key`, `issued_at`, `consumed_at`, `revoked_at`, `parent_token_id`, `expires_at` nếu policy yêu cầu.

**Family là mô hình quản trị**, không phải một trường bắt buộc trong phản hồi OAuth chuẩn. Client thông thường chỉ cần giữ **refresh_token mới nhất**; không cần biết family ID hay generation nội bộ.

## 8. State machine của refresh token

```mermaid
stateDiagram-v2
    [*] --> Issued: Cấp refresh token
    Issued --> Current: Được chọn là token hiện hành
    Current --> Consumed: Refresh thành công và được thay
    Current --> Revoked: Logout, compromise, family revoked
    Current --> Expired: Tới hạn hoặc quá idle window
    Consumed --> ReuseDetected: Bị trình lại
    Consumed --> Purged: Hết retention
    ReuseDetected --> FamilyRevoked: Chính sách xử lý replay
    Revoked --> Purged: Hết retention
    Expired --> Purged: Hết retention
    FamilyRevoked --> Purged: Theo retention
    Purged --> [*]
```

Sơ đồ là **mô hình logic**, không yêu cầu AS phải lưu đúng enum như hình.

Một số **bất biến thiết kế** quan trọng:

1. Tại một thời điểm, một family được thiết kế dạng tuyến tính chỉ có **một refresh token hiện hành**.
2. Refresh token **đã tiêu thụ** không được quay lại trạng thái current.
3. Một lần refresh thành công **không tự nâng scope/audience** vượt grant đã phê duyệt.
4. Nếu grant/client/family bị revoked, refresh tiếp theo không được cấp token mới.
5. Không hồi sinh refresh token cũ từ cache hoặc backup.
6. Không thể dựa vào một replica đọc trạng thái cũ để chấp nhận token đã dùng.

Một refresh token family đã bị thu hồi vì reuse thường nên yêu cầu **authorization mới** theo policy, thay vì tự tạo R4 từ R1/R2 cũ.

## 9. Luồng refresh token rotation từ đầu đến cuối

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client / BFF
    participant AS as Authorization Server
    participant S as Token/Family Store
    participant RS as Resource Server

    C->>AS: Authorization code exchange hợp lệ
    AS->>S: Lưu grant, access A1, refresh R1
    AS-->>C: A1 + R1
    C->>RS: Bearer A1
    Note over C: A1 sắp hết hạn
    C->>AS: POST /token, grant_type=refresh_token, R1
    AS->>S: Kiểm R1 CURRENT, grant/client active
    AS->>S: Atomic consume R1 + issue R2 (+ A2)
    S-->>AS: Commit thành công
    AS-->>C: access_token=A2, refresh_token=R2
    C->>C: Thay R1 bằng R2, lưu an toàn
    C->>RS: Bearer A2
    RS->>AS: Introspect A2 nếu opaque
    AS-->>RS: active và metadata hợp lệ theo policy
```

Bước quan trọng ở AS là **atomic consume-and-replace**. Nếu hai request cùng dùng R1, chỉ một đường hợp lệ được quyền trở thành kết quả rotation tiếp theo; đường còn lại phải được xử lý như **replay/concurrency event** theo policy.

Client phải cập nhật **cả access token và refresh token** một cách nhất quán. Nếu client lưu A2 nhưng quên R2, nó có thể tiếp tục gọi API trong thời hạn A2, rồi không thể refresh tiếp khi A2 hết hạn.

**Không gửi refresh token tới RS.** RS chỉ cần nhận access token và xác minh audience/scope/quyền của request; refresh token luôn đi đến token endpoint của AS.

## 10. Ví dụ HTTP: dùng R1 để nhận A2 và R2

Ví dụ cho confidential client đã đăng ký `client_secret_basic`:

```http
POST /oauth/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <client-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=refresh_token&refresh_token=<R1-secret>
```

AS xác thực client và kiểm refresh token được cấp cho client đó, family/grant chưa revoked, thời hạn còn đúng và R1 chưa consumed.

Response thành công minh họa:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<A2-opaque>",
  "token_type": "Bearer",
  "expires_in": 900,
  "refresh_token": "<R2-opaque>",
  "scope": "orders:read"
}
```

Trong rotation, **client phải thay R1 bằng R2**. Các giá trị trong dấu ngoặc nhọn/góc nhọn chỉ là placeholder, không phải token thật.

Các điểm cần phân biệt:

- `expires_in` mô tả tuổi thọ **access token** được cấp, không mặc nhiên là thời hạn refresh token/family.
- OAuth response chuẩn không bắt buộc công bố `family_id`, `generation`, `consumed_at` hay `idle_expires_at`.
- Token endpoint có thể dùng cơ chế xác thực client khác (mTLS, `private_key_jwt`) theo đăng ký, không bắt buộc HTTP Basic.
- AS không được cấp scope lớn hơn phạm vi đã được phê duyệt chỉ vì client refresh; nếu client đề nghị scope mới, phải tuân thủ quy tắc hạn scope.
- Nếu request lặp lại R1 sau khi thành công, nó **không phải một refresh hợp lệ mới**.

## 11. Dữ liệu AS cần lưu để phát hiện reuse

Nếu AS **xóa ngay R1 sau khi cấp R2**, một lần R1 xuất hiện lại có thể chỉ giống “token không tồn tại”. AS mất khả năng phân biệt token chưa từng biết với token **đã tiêu thụ trong family hợp lệ**.

Để phát hiện reuse, AS thường giữ thông tin về token cũ trong một cửa sổ đủ dài:

```text
refresh_token_lookup:
  HMAC(K, R1) -> record { family=F42, consumed_at=10:14, generation=1 }
  HMAC(K, R2) -> record { family=F42, consumed_at=null, generation=2 }

refresh_family:
  id=F42, current_token_id=R2, revoked_at=null, version=2
```

Có thể dùng bảng token lineage, token hash+status hoặc một cơ chế lưu state tương đương. Quan trọng là AS có thể xác định **đã từng cấp/tiêu thụ token nào**, không phải cần giữ raw refresh token.

Một số nguyên tắc:

- Refresh token được sinh từ **CSPRNG đủ entropy**; không dùng ID tăng tuần tự.
- Với opaque token, AS có thể lưu **HMAC/digest lookup** thay vì raw bearer credential.
- Giữ consumed marker ít nhất theo **detection horizon** phù hợp với lifetime/retention family; không tùy tiện purge ngay.
- Ràng buộc lookup theo client/grant/tenant và dùng khóa lookup có key version.
- Bảo vệ family metadata vì nó có thể tiết lộ phiên, thiết bị và lịch sử bảo mật.
- Khi family bị revoked, mọi đường cấp access/refresh token từ family phải kiểm trạng thái mới.

Không dựa vào `token_type_hint` hay chuỗi prefix để xác định loại credential mà không có kiểm chứng storage/policy.

## 12. Ví dụ schema PostgreSQL cho rotation family

Một mô hình quan hệ để học:

```sql
CREATE TABLE refresh_families (
  family_id            UUID PRIMARY KEY,
  grant_id             UUID NOT NULL,
  client_id            TEXT NOT NULL,
  subject_id           TEXT NULL,
  current_token_id     UUID NULL,
  generation           BIGINT NOT NULL DEFAULT 0,
  version              BIGINT NOT NULL DEFAULT 0,
  revoked_at           TIMESTAMPTZ NULL,
  absolute_expires_at  TIMESTAMPTZ NOT NULL,
  idle_expires_at      TIMESTAMPTZ NULL,
  last_rotated_at      TIMESTAMPTZ NULL
);

CREATE TABLE refresh_tokens (
  token_id             UUID PRIMARY KEY,
  family_id            UUID NOT NULL
                       REFERENCES refresh_families(family_id),
  parent_token_id      UUID NULL,
  lookup_key           BYTEA NOT NULL UNIQUE,
  lookup_key_version   SMALLINT NOT NULL,
  generation           BIGINT NOT NULL,
  issued_at            TIMESTAMPTZ NOT NULL,
  expires_at           TIMESTAMPTZ NOT NULL,
  consumed_at          TIMESTAMPTZ NULL,
  revoked_at           TIMESTAMPTZ NULL,
  UNIQUE (family_id, generation)
);

CREATE INDEX refresh_tokens_family_idx
  ON refresh_tokens(family_id);
```

Đây là **schema minh họa**, chưa bao gồm mọi khóa ngoại, tenant scoping, constraint với `current_token_id`, client configuration, sender binding, audit, partitioning, migration và retention.

`family.current_token_id` là con trỏ nội bộ tới thành viên hiện hành. Cần bảo đảm cập nhật token row và family row **trong cùng transaction** hoặc cơ chế tuyến tính hóa tương đương. Nếu thêm token R2 xong nhưng chưa đánh dấu R1 đã dùng hoặc chưa cập nhật family, hai token có thể cùng được xem hiện hành.

**Không dùng chỉ mục duy nhất dựa trên user ID** để cho rằng mỗi người chỉ có một refresh token. Một người dùng có thể có nhiều client, grant, thiết bị và phiên được cấp quyền riêng.

## 13. Cách cập nhật rotation nguyên tử

Một chiến lược PostgreSQL thường dùng **row-level lock theo family** và cập nhật token trong cùng transaction.

Pseudocode transaction:

```sql
BEGIN;

-- 1. Tìm family của refresh token qua HMAC lookup bên ngoài transaction
--    chỉ để xác định candidate family_id; dữ liệu quyết định phải đọc lại
--    dưới transaction/lock có tính nhất quán.
SELECT family_id
FROM refresh_tokens
WHERE lookup_key = :presented_lookup_key;

-- 2. Serial hóa tất cả refresh trên family.
SELECT family_id, current_token_id, version, revoked_at,
       absolute_expires_at, idle_expires_at
FROM refresh_families
WHERE family_id = :family_id
FOR UPDATE;

-- 3. Đọc lại refresh record và grant/client policy đáng tin.
SELECT token_id, generation, consumed_at, revoked_at, expires_at
FROM refresh_tokens
WHERE lookup_key = :presented_lookup_key;

-- 4. Nếu token CURRENT và hợp lệ:
UPDATE refresh_tokens
SET consumed_at = :now
WHERE token_id = :current_token_id
  AND consumed_at IS NULL
  AND revoked_at IS NULL;

INSERT INTO refresh_tokens (
  token_id, family_id, parent_token_id, lookup_key,
  lookup_key_version, generation, issued_at, expires_at
) VALUES (
  :new_token_id, :family_id, :current_token_id, :new_lookup_key,
  :key_version, :next_generation, :now, :new_refresh_exp
);

UPDATE refresh_families
SET current_token_id = :new_token_id,
    generation = :next_generation,
    version = version + 1,
    last_rotated_at = :now
WHERE family_id = :family_id;

-- 5. Ghi opaque access-token state/outbox nếu mô hình yêu cầu.
COMMIT;
```

**Đây không phải SQL tự chạy độc lập.** Những bước kiểm client/grant, trạng thái token/family, `expires_at`, `current_token_id`, kết quả `UPDATE` đúng một row, unique constraint và quyết định reuse phải được thực hiện trong code ứng dụng và transaction. Không được chạy phần `INSERT`/`UPDATE` sau khi bất kỳ kiểm tra bắt buộc nào thất bại.

### Phép kiểm cốt lõi trong transaction

```text
presented_token exists
AND presented_token.family == locked_family.id
AND family.revoked_at IS NULL
AND grant/client policy valid
AND now < min(token.expires_at, family.absolute_expires_at)
AND (idle deadline absent OR now < idle deadline)
AND presented_token.consumed_at IS NULL
AND presented_token.revoked_at IS NULL
AND presented_token.id == family.current_token_id
```

Các mốc thời gian/idle là **policy của triển khai**, không phải danh sách trường bắt buộc của RFC 6749. Nếu AS có sender constraint, cần xác minh proof đúng token/client theo phương thức đó trước khi phát token mới.

### Vấn đề atomic access token

Nếu access token là **opaque reference token**, việc cấp A2 có thể cần ghi trạng thái access token **cùng transaction hoặc cùng cơ chế commit an toàn** với R2. Không trả A2/R2 cho client trước khi AS có cơ sở lưu và tra cứu chúng đáng tin.

## 14. Pseudocode AS: rotate refresh token và phát hiện reuse

Ví dụ sau chỉ mô tả logic, không phải thư viện OAuth hoàn chỉnh:

```javascript
async function rotateRefreshToken(req, deps) {
  const caller = await deps.authenticateOrIdentifyClient(req);
  const presented = req.refreshToken;

  if (typeof presented !== "string" || presented.length === 0) {
    throw deps.oauthError("invalid_request");
  }

  const lookup = deps.hmacLookupRefresh(presented);
  const candidate = await deps.findRefreshCandidate(lookup);

  // Không tiết lộ token không tồn tại hay thuộc client khác.
  if (!candidate) throw deps.oauthError("invalid_grant");

  return deps.transaction(async tx => {
    // Serial hóa thao tác trong một family trên writer authoritative.
    const family = await tx.lockRefreshFamily(candidate.familyId);
    const token = await tx.getRefreshTokenForUpdate(lookup);
    const grant = await tx.getGrantAndClientPolicy(family.grantId);

    if (!token || token.familyId !== family.id) {
      throw deps.oauthError("invalid_grant");
    }

    if (!deps.clientMayUseFamily(caller, family, grant)) {
      throw deps.oauthError("invalid_grant");
    }

    // Đọc trạng thái mới sau khi khóa: candidate có thể đã stale.
    if (token.consumedAt != null || token.id !== family.currentTokenId) {
      // Ghi revocation/compromise event và commit trước khi trả lỗi.
      // Cần cơ chế chuyển trạng thái không bị rollback do exception.
      await tx.markFamilyCompromised(family.id, "refresh_reuse");
      return { outcome: "reuse_detected" };
    }

    const now = deps.nowSeconds();

    if (
      family.revokedAt != null ||
      token.revokedAt != null ||
      now >= token.expiresAt ||
      now >= family.absoluteExpiresAt ||
      (family.idleExpiresAt != null && now >= family.idleExpiresAt) ||
      !grant.usable
    ) {
      return { outcome: "invalid_grant" };
    }

    await deps.verifySenderConstraintIfRequired(req, token, family);

    const nextRefresh = deps.createRandomRefreshToken();
    const nextRefreshId = deps.createInternalRefreshTokenId();
    const nextAccess = deps.createRandomOpaqueAccessToken();

    await tx.markRefreshConsumed(token.id, now);
    await tx.insertRefreshToken({
      tokenId: nextRefreshId,
      familyId: family.id,
      parentTokenId: token.id,
      generation: family.generation + 1,
      lookupKey: deps.hmacLookupRefresh(nextRefresh),
      expiresAt: deps.calculateNewRefreshExpiry(family, now)
    });
    await tx.updateFamilyCurrentToken(
      family.id, nextRefreshId, family.generation + 1, now
    );
    await tx.insertAccessTokenMetadata(nextAccess, grant, caller, now);
    await tx.enqueueRotationAuditEvent(family.id);

    return {
      outcome: "rotated",
      accessToken: nextAccess,
      refreshToken: nextRefresh,
      expiresIn: deps.accessTokenTtlSeconds
    };
  });
}
```

**Quan trọng:** `current_token_id` trong family chỉ lưu **ID nội bộ `nextRefreshId`**, không lưu raw refresh token. `nextRefresh` chỉ tồn tại trong đường cấp token đã được bảo vệ để AS tạo HMAC lookup và trả secret cho client sau khi transaction commit. Các API ở đây đều mang tính minh họa.

### Làm sao xử lý outcome?

Sau khi transaction **commit**:

```javascript
async function refreshEndpoint(req, deps) {
  const result = await rotateRefreshToken(req, deps);

  if (result.outcome === "reuse_detected") {
    throw deps.oauthError("invalid_grant");
  }
  if (result.outcome === "invalid_grant") {
    throw deps.oauthError("invalid_grant");
  }

  return {
    access_token: result.accessToken,
    token_type: "Bearer",
    expires_in: result.expiresIn,
    refresh_token: result.refreshToken
  };
}
```

Đoạn pseudocode cần được triển khai bằng một transaction API **commit các thay đổi trạng thái trước khi ném lỗi OAuth**. Nếu một callback transaction tự động rollback khi ném exception, việc ném `invalid_grant` **ngay sau** `markFamilyCompromised` sẽ vô tình xóa dấu mốc compromise. Vì vậy ví dụ trả một outcome, để controller chuyển thành HTTP error **sau khi commit**.

Mã chưa bao gồm credential parser, auth method, CSRF của session BFF, chống replay proof DPoP/mTLS, grant consent, rate limit, audit privacy, keyring rotation hay concurrency theo multi-region. Các thành phần đó phải được kiểm tra khi triển khai thật.

## 15. Reuse detection hoạt động như thế nào?

Một attacker có bản sao R1 và client thật cũng giữ R1. Kẻ nào dùng R1 trước có thể nhận R2. Bên còn lại sau đó dùng R1 sẽ trình một token **đã consumed**.

```mermaid
sequenceDiagram
    autonumber
    participant Legit as Client hợp lệ
    participant Att as Attacker có bản sao R1
    participant AS as Authorization Server
    participant S as Family Store

    Att->>AS: Refresh với R1 bị đánh cắp
    AS->>S: R1 current -> consume + cấp R2
    AS-->>Att: A2 + R2
    Legit->>AS: Refresh bằng R1 cũ
    AS->>S: R1 consumed; reuse detected
    S-->>AS: Family F bị đánh dấu compromised/revoked
    AS-->>Legit: invalid_grant
    Note over Att,Legit: R2 không được tiếp tục refresh theo policy
```

Đổi thứ tự cũng có thể xảy ra: client hợp lệ refresh trước, attacker dùng R1 sau; AS phát hiện reuse khi attacker gửi request.

**AS không thể biết chắc ai là attacker chỉ từ việc nhìn R1 bị tái sử dụng.** Vì thế một phản ứng điển hình là **revoke refresh token hiện hành** hoặc cả family, yêu cầu client thực hiện authorization mới. Điều này giới hạn thời gian kẻ tấn công có thể tiếp tục lấy access token.

Các điều cần lưu ý:

- Những access token đã cấp trước khi family bị revoke **có thể vẫn active** tới hết hạn hoặc cho tới khi policy thu hồi chúng; muốn chặn nhanh hơn cần nối tới grant/introspection.
- Reuse detection không ngăn **lần dùng đầu tiên của attacker** nếu attacker sở hữu R1 và không có sender constraint.
- Nếu attacker liên tục đánh cắp **giá trị refresh token mới nhất** từ cùng process bị chiếm quyền, rotation đơn thuần không thay thế biện pháp bảo vệ runtime.
- AS cần giữ lịch sử token đã consumed để nhận ra reuse, không chỉ lưu một con trỏ R hiện hành.
- Không tiết lộ qua response công khai liệu token thuộc family nào hoặc có bao nhiêu thiết bị.

## 16. Reuse khác request hợp lệ bị trùng như thế nào?

Đây là tình huống gây đau đầu nhất khi triển khai:

```text
Client có R1.
Request A dùng R1 -> AS cấp R2 và consume R1.
Request B gần như đồng thời cũng dùng R1.
AS nhận B sau A -> R1 đã consumed -> reuse detected.
```

Request B có thể do:

- Hai tab cùng cần refresh.
- Hai HTTP requests trong cùng tab cùng gặp access token hết hạn.
- Hai replica BFF xử lý request cùng session.
- Retry tự động của client HTTP sau timeout.
- Worker job và user request cùng dùng chung refresh token.
- Attacker có bản sao token.

**AS không thể mặc định “request thứ hai chắc chắn vô hại”**, vì điều đó có thể làm attacker né reuse detection. Mặt khác, client cần thiết kế để **không gửi nhiều request refresh cùng token**.

Một bảng phân loại:

| Nguồn lần dùng thứ hai | Là attacker chắc chắn? | Chính sách gợi ý |
| --- | --- | --- |
| Hai BFF replicas gửi R1 đồng thời | Không | Client sửa concurrency; AS giữ cơ chế phát hiện |
| Trình duyệt retry R1 do mất response | Không | Thiết kế lại retry, tránh phát lại mù |
| R1 được gửi từ ngữ cảnh không phù hợp sender binding | Có bằng chứng constraint sai | Từ chối, ghi sự kiện và xử lý theo policy |
| Token đã consumed được trình lại sau thời gian dài | Tín hiệu mạnh về replay/lỗi client | Revoke family/token hiện hành theo policy |
| R1 cũ được gửi vì dữ liệu session restore rollback | Có thể là lỗi DR | Không mở lại R1; xử lý session/re-authorize |

**Phản ứng family revocation có thể gây gián đoạn phiên hợp lệ**, nhưng đây là đánh đổi an toàn đã biết trong cơ chế phát hiện replay.

## 17. Client single-flight: một refresh tại một thời điểm

Trong một client JavaScript chạy trong cùng process, có thể gom các request cần refresh vào **một Promise**:

```javascript
class TokenRefreshCoordinator {
  constructor(refreshTransport, tokenStore) {
    this.refreshTransport = refreshTransport;
    this.tokenStore = tokenStore;
    this.inFlight = null;
  }

  async getFreshAccessToken() {
    const current = await this.tokenStore.read();
    if (current && !current.accessTokenNeedsRefresh()) {
      return current.accessToken;
    }

    if (!this.inFlight) {
      this.inFlight = this.rotateAndPersist();
    }

    try {
      return await this.inFlight;
    } finally {
      this.inFlight = null;
    }
  }

  async rotateAndPersist() {
    const current = await this.tokenStore.read();

    const result = await this.refreshTransport.exchange({
      grant_type: "refresh_token",
      refresh_token: current.refreshToken
    });

    // Cần ghi A2/R2 nhất quán; không lưu A2 rồi quên R2.
    await this.tokenStore.replaceAtomically(current.version, {
      accessToken: result.access_token,
      refreshToken: result.refresh_token,
      accessExpiresAt: result.accessExpiresAt
    });

    return result.access_token;
  }
}
```

**Giới hạn rất quan trọng:** `inFlight` chỉ bảo vệ **một instance JavaScript**. Hai pod/replica khác nhau vẫn có thể gửi R1 cùng lúc. Ngoài ra, ví dụ giả định client thực sự nhận refresh token mới; nếu AS không trả refresh token mới thì đây không phải flow rotation như mô tả.

Với nhiều replica, cần **distributed lock/lease hoặc single-flight theo session/family** trước khi gửi request đến AS. Lock phải gắn phiên bản token hiện hành; sau khi lấy lock, tiến trình phải **đọc lại** bản token mới nhất.

## 18. Race condition trong BFF có nhiều replica

Ví dụ hai BFF instances cùng xử lý một phiên:

```mermaid
sequenceDiagram
    autonumber
    participant A as BFF Replica A
    participant B as BFF Replica B
    participant DB as Encrypted Session Store
    participant AS as Authorization Server

    A->>DB: Đọc R1 và session version=3
    B->>DB: Đọc R1 và session version=3
    A->>DB: Acquire lock session
    DB-->>A: Lock granted
    B->>DB: Acquire lock session
    Note over B: Chờ, không gọi AS với R1
    A->>AS: Refresh R1
    AS-->>A: A2 + R2
    A->>DB: Atomic replace R1->R2; version=4
    A->>DB: Release lock
    DB-->>B: Lock granted
    B->>DB: Đọc lại session version=4, R2
    B->>B: Sử dụng A2 hoặc quyết định refresh tiếp nếu cần
```

Một triển khai an toàn thường cần:

1. **Lock trước khi gọi AS**, không chỉ sau khi nhận response.
2. Dùng **fencing token/lease version** để một instance đã mất lease không thể ghi đè token mới.
3. Sau khi vào critical section, đọc lại state hiện hành.
4. Nếu access token đã được replica khác refresh, dùng token mới thay vì lại refresh.
5. Ghi access+refresh token+version **atomic**.
6. Dọn lock trong mọi nhánh nhưng tránh giải phóng lock của owner khác.
7. Theo dõi thời gian giữ lock, crash giữa refresh và commit, timeout và trạng thái chưa rõ.
8. Nếu storage bị rollback hoặc consistency chưa đủ, **không** dùng R1 cũ để “chữa” bằng cách refresh lại liên tục.

### Vì sao CAS sau response chưa đủ?

Giả sử A và B đều gửi R1 tới AS rồi mới làm `compare-and-swap` khi ghi DB. Dù chỉ A lưu R2 thành công, AS đã nhận B dùng lại R1, có thể coi đây là replay và revoke family. **CAS phải đi cùng đồng bộ trước request**, không thể thay thế nó.

## 19. Lỗi mất response sau khi AS đã rotate

Tình huống:

```text
10:00:00  BFF gửi refresh R1.
10:00:01  AS commit: R1 consumed, R2 current.
10:00:02  Response A2/R2 bị mất do mạng timeout.
10:00:03  BFF chỉ còn R1.
```

BFF **không biết chắc** AS đã commit hay chưa. Nếu gửi lại R1 mù quáng, AS có thể phát hiện reuse và revoke family, khiến người dùng mất phiên.

Các lựa chọn thiết kế:

- **Bảo thủ, đơn giản:** coi kết quả refresh không xác định, vô hiệu session/đưa người dùng về authorization flow khi không còn token refresh hợp lệ.
- **Có cơ chế idempotent refresh được AS hỗ trợ:** chỉ dùng khi giao thức mở rộng có bằng chứng gắn với cùng caller, chống replay, lifetime ngắn và quy tắc rõ. Không tự tạo cơ chế cho phép R1 tiếp tục refresh nhiều lần.
- **Sender-constrained refresh token** khi phù hợp: giảm rủi ro trình token từ attacker, nhưng không tự giải quyết hoàn toàn việc mất response.
- **BFF được thiết kế có queue/lease và recovery policy:** kiểm trạng thái session có token mới được một replica khác lưu hay chưa trước khi kết luận.

**Không bật tùy tiện “grace period cho phép R1 dùng lại 30 giây”**. Một khoảng chấp nhận token cũ có thể làm yếu cơ chế replay detection; chỉ cân nhắc khi AS có một thiết kế bảo mật đã đánh giá đầy đủ về caller binding, replay, identity và idempotency. Ngay cả khi có exception hữu hạn, cần biết nó có phù hợp yêu cầu RFC 9700 của hệ thống hay không.

### Client HTTP retry

Nhiều SDK tự retry request idempotent khi timeout. Nhưng `POST /token` với refresh token rotation **không thể giả định idempotent**. HTTP retry policy phải biết loại request và trạng thái commit bất định.

Nếu client nhận `invalid_grant` sau khi gửi R1, không lặp request vô hạn. Cần phân loại có thể đã reuse, family revoked, expired hoặc policy khác mà không dò trạng thái qua message chi tiết.

## 20. Lưu token an toàn ở client/backend

Refresh token là **credential có độ nhạy cao**. Trong opaque-token system, cả access token và refresh token có thể là chuỗi ngẫu nhiên; không phải vì “opaque” mà an toàn khi lưu plaintext.

| Nơi lưu | Cách tiếp cận | Rủi ro phải xử lý |
| --- | --- | --- |
| **Confidential backend** | Memory cache hoặc encrypted token store | Lộ memory, log, DB, backup; refresh concurrency |
| **BFF** | Encrypted refresh token gắn session ID | Session fixation, CSRF, cookie lộ, tenant mix-up |
| **Native app** | Secure storage/OS keystore theo nền tảng | Thiết bị bị chiếm quyền, backup hệ điều hành |
| **SPA browser** | Hạn chế refresh token nếu không cần; dùng luồng/phòng vệ phù hợp | XSS và mã độc cùng origin có thể lấy token |
| **Authorization Server** | Hash/HMAC lookup, family metadata và consumed marker | DB exposure, key rotation, consistency |
| **Resource Server** | Không lưu refresh token của client | Không chấp nhận refresh token làm access token |

Với backend cần gửi lại R2, **chỉ lưu hash R2 không đủ**: nó phải có thể khôi phục raw token để trình AS. Nếu lưu bền, nên dùng **authenticated encryption** với khóa bảo vệ qua KMS/secret manager, tenant/session binding, version và audit. AS chỉ cần xác minh token thì có thể lưu HMAC/digest one-way.

Không log `refresh_token` trong body `POST /token`, log HTTP, trace, APM, crash dump hoặc analytics. Refresh token trong `localStorage` của browser dễ bị ảnh hưởng nếu script cùng origin bị xâm nhập; một BFF có thể giảm việc đưa token trực tiếp cho browser nhưng BFF vẫn phải bảo vệ session cookie, CSRF và quyền backend.

## 21. Access token mới và cũ sau rotation

Lần refresh R1 -> R2 thường cấp A2. Nhưng **A1 không tự bị thu hồi** vì AS đã rotate refresh token.

```text
A1: exp=10:15, aud=Orders, scope=orders:read
R1: consumed tại 10:14
A2: exp=10:29, aud=Orders, scope=orders:read
R2: current

10:14:30:
  A1 có thể còn active cho tới 10:15 (nếu không bị revoke).
  A2 có thể active nếu grant/policy đã phê duyệt.
  R1 không được dùng để refresh nữa.
```

Nếu AS phát hiện R1 bị reuse lúc 10:16, policy có thể:

- Revoke R2 hoặc toàn refresh family.
- Revoke authorization grant nếu rủi ro đủ cao.
- Revoke các access token đã cấp từ grant nếu hệ thống hỗ trợ kiểm trạng thái.
- Bắt người dùng thực hiện reauthentication/reauthorization.
- Phát cảnh báo và kiểm sự kiện bất thường theo session.

**Phải ghi rõ ảnh hưởng đến access token cũ**. Nếu RS dùng opaque token qua introspection, AS có thể khiến A1/A2 `active:false` khi grant bị revoked; nhưng RS có cache `active:true` có thể chưa thấy thay đổi ngay.

Không dùng “R1 đã consumed” làm lý do tự động trả `active:false` cho mọi access token nếu đó không phải policy. Cũng không cho phép cấp A3 từ family đã revoked chỉ vì R2 còn trong database.

## 22. Giữ nguyên hoặc thu hẹp scope và audience khi refresh

Refresh flow **không phải cơ hội nâng quyền**. AS phải ràng buộc refresh token với client/grant và scope/resource đã được phê duyệt.

Ví dụ:

```text
Grant G:
  client_id = storefront-bff
  scope     = orders:read
  audience  = Orders API

Refresh R1:
  thuộc G, chỉ xin token phù hợp G.

Không được:
  dùng R1 để xin payments:write cho Payments API
  nếu không có grant/approval mới.
```

Nếu client đề nghị scope hẹp hơn trong refresh request, AS có thể cấp token hạn chế hơn theo quy tắc của RFC 6749; không được tăng scope vượt phạm vi được cấp ban đầu. Audience/resource cũng cần được kiểm theo ràng buộc grant và chính sách AS.

Với RS, dù A2 là opaque token active qua introspection, nó vẫn phải kiểm:

- Issuer AS đáng tin cậy.
- Audience đúng RS hiện tại.
- Scope phù hợp hành động.
- `exp`, `nbf` và các điều kiện thời gian.
- Sender binding khi có.
- Quyền owner/tenant/ACL đối với tài nguyên cụ thể.

Rotation không thay thế các kiểm tra đó.

## 23. Sender-constrained refresh token so với rotation

Đối với public client, RFC 9700 yêu cầu phòng replay bằng cách **ràng buộc token với bên trình** hoặc **rotation** (và có thể kết hợp).

**Sender-constrained refresh token** khiến việc sở hữu chuỗi R1 đơn thuần chưa đủ để dùng nó: client còn phải chứng minh sở hữu khóa/chứng chỉ phù hợp. Các cơ chế liên quan:

- **mTLS:** ràng buộc với chứng chỉ khi mô hình client/network phù hợp.
- **DPoP (RFC 9449):** proof-of-possession dùng khóa bất đối xứng ở ứng dụng, kiểm method/URI/thời gian/`jti` theo giao thức.
- Những cơ chế tương đương được AS hỗ trợ và đáp ứng yêu cầu bảo mật.

| Cơ chế | Giảm được rủi ro nào? | Còn giới hạn gì? |
| --- | --- | --- |
| Rotation | Phát hiện khi token đã consumed được trình lại | Lần sử dụng đầu bởi attacker có thể thành công; dễ gặp race |
| Sender constraint | Ngăn attacker chỉ có token string dùng được nếu thiếu proof | Nếu attacker chiếm luôn khóa/runtime thì ràng buộc cũng có thể bị lạm dụng |
| Rotation + sender constraint | Phòng vệ theo hai lớp | Thêm complexity về proof, key lifecycle và state |
| Short token lifetime | Giảm thời gian dùng credential | Không ngăn attacker trong cửa sổ còn hiệu lực |
| Revocation của family/grant | Dừng refresh và có thể chặn access token theo policy | Phụ thuộc propagation/RS cache |

**Không đồng nhất PKCE với DPoP hoặc client authentication.** PKCE bảo vệ authorization code exchange; nó không tự ràng buộc mọi lần sử dụng refresh token sau này với cùng thiết bị.

Nếu dùng sender-constrained token, AS phải bảo đảm rotation/reuse logic không bỏ qua kiểm proof; một refresh token có sender binding hợp lệ ở client khác thường không thể được sử dụng chỉ nhờ copy chuỗi.

## 24. Giới hạn thời hạn của refresh token/family

Refresh token không nên trở thành quyền truy cập **vĩnh viễn** chỉ vì mỗi lần rotation cấp token mới.

Một thiết kế có thể dùng:

| Thời hạn | Ý nghĩa | Ví dụ minh họa |
| --- | --- | --- |
| **Absolute lifetime** | Hạn cuối của family/grant, bất kể đã refresh bao nhiêu lần | 30 ngày từ lúc authorization |
| **Idle timeout** | Family hết hiệu lực nếu không dùng trong khoảng xác định | 7 ngày không refresh |
| **Per-token lifetime** | Hạn của một thành viên refresh token | Theo policy AS |
| **Access token lifetime** | Hạn A1, A2 mà RS chấp nhận | 15 phút |
| **Session lifetime** | Hạn phiên app/AS, có thể khác grant | Theo chính sách sản phẩm |

Đây là những **lựa chọn minh họa**, không phải giá trị bắt buộc của OAuth. Với một family có absolute lifetime, rotation **không được tự reset** mốc cuối thành “30 ngày kể từ mỗi lần refresh” nếu chính sách đặt hạn tuyệt đối từ ban đầu.

Ví dụ:

```text
Grant approved:          2030-01-01 10:00 UTC
Family absolute expiry:  2030-01-31 10:00 UTC
Last refresh:            2030-01-30 09:00 UTC

AS cấp R_next ngày 30/01:
  R_next không được vượt absolute expiry ngày 31/01
  nếu policy của family là absolute lifetime 30 ngày.
```

Một idle window thường được cập nhật sau một lần refresh thành công theo policy. Không tính “activity” từ request lặp token đã consumed hoặc cố gắng replay.

**Thời gian có thể vẫn ràng buộc bởi consent/grant/session và client policy.** Khi các yếu tố đó bị hủy, refresh token không nên tự kéo dài quyền chỉ vì chưa chạm absolute expiry.

## 25. Revocation, logout và family invalidation

Rotation thường là hoạt động bình thường. Khi người dùng logout hoặc có sự cố, có thể cần **revocation** riêng.

| Sự kiện | Hành động AS có thể cần |
| --- | --- |
| User logout từ một thiết bị | Revoke refresh family/session của thiết bị theo chính sách |
| User logout mọi thiết bị | Revoke nhiều family/grant liên quan tới subject |
| Refresh token R1 bị reuse | Revoke active refresh token/family, yêu cầu authorization mới |
| Client credential bị lộ | Rotate client credential, đánh giá token/grant đã cấp |
| Grant/consent bị thu hồi | Không cho family liên quan tiếp tục refresh |
| Tài khoản bị khóa | Kiểm policy và vô hiệu những grant/token liên quan |
| R2 hết absolute lifetime | Không cấp R3, client cần authorization phù hợp |
| BFF xóa cookie session | Kết thúc phiên BFF; có thể cần gọi revocation ở AS riêng |

**Xóa refresh token ở local storage không tự thu hồi token tại AS.** Nếu attacker đã có bản sao, AS vẫn có thể coi nó hợp lệ cho tới khi policy revoke/expire hoặc reuse detection.

Theo RFC 7009, khi thu hồi refresh token, AS hỗ trợ access-token revocation **nên** vô hiệu các access token phát sinh từ cùng authorization grant theo điều kiện quy định. Những token bị ảnh hưởng và độ trễ RS nhìn thấy phải được định nghĩa trong chính sách, nhất là khi AS/RS có cache.

## 26. Môi trường phân tán: multi-region, cache và tính nhất quán

Một hệ thống AS có nhiều replica/region dễ gặp tình huống:

```text
AS Region A đọc R1 CURRENT.
AS Region B đồng thời cũng đọc R1 CURRENT.
Hai region đều cố cấp R2 và R2'.
```

Nếu đường quyết định dựa trên **replica đọc cũ** rồi ghi mà không có atomic serialization, cùng R1 có thể bị dùng hai lần. Giải pháp có thể gồm:

1. **Single authoritative writer** cho mỗi family hoặc transaction serializable/lock được hỗ trợ.
2. **Compare-and-swap có version**; chỉ một transaction hợp lệ được commit.
3. Đọc **trạng thái mới** sau lock, không dựa vào cache client/family trước đó.
4. Unique constraints trên lookup key và generation/family.
5. Replication đủ mới cho các quyết định refresh và revocation.
6. Tránh split-brain: hai region không được đồng thời cấp token từ cùng family như hai nguồn độc lập.
7. Cơ chế fencing khi chuyển leader/primary sau sự cố.
8. Giám sát stale reads, transaction conflicts và token family replay.

**Không cache “R1 valid” rồi cho refresh mà không kiểm trạng thái commit mới nhất.** Khác với RS cache introspection access token theo TTL, token endpoint refresh cần ngữ nghĩa **consume-once** với nhất quán mạnh trong phạm vi family.

Nếu database outage và AS không xác minh được family, **không cấp R2 dựa trên dữ liệu cache không đủ tin cậy**. Đó là lỗi hạ tầng; fail closed chứ không “để token tiếp tục dùng” bằng cách bỏ rotation.

## 27. Backup/restore: không được hồi sinh refresh token cũ

Đây là một rủi ro đặc biệt của rotation:

```text
10:00  Snapshot DB: R1 CURRENT.
10:05  Client refresh R1 -> R2; AS ghi R1 CONSUMED, R2 CURRENT.
10:10  DB bị sự cố; hệ thống restore snapshot 10:00.
10:11  Nếu không replay transaction 10:05:
       R1 có thể bị xem CURRENT trở lại.
```

Hậu quả có thể là:

- Attacker đang có R1 có thể xin access token mới.
- Hệ thống mất khả năng phát hiện replay của R1.
- R2 client thật đang giữ không tra cứu được; client phải đăng nhập lại.
- Grant/revocation cũng có thể bị lùi về trạng thái trước sự cố.

Biện pháp:

- **WAL/PITR** hoặc transaction log đủ bền để phục hồi sự kiện consume/issue mới.
- **Refresh family/revocation journal** có thứ tự và durability phù hợp.
- **Restore gate** kiểm watermark và phiên bản family trước khi mở token endpoint.
- **Family/authorization epoch** được bảo vệ khỏi rollback.
- Khi không thể chứng minh lịch sử rotation, **revoke/invalidate cohort liên quan** và yêu cầu authorization mới theo policy.
- Fence primary cũ và clear stale caches trước cutover.

Không reset thời hạn refresh token khi restore và không dựa vào snapshot cũ để xác nhận R1 còn hợp lệ. Phục hồi đúng về mặt SQL **không đủ** nếu nó làm mất lịch sử consumed/revoked có ý nghĩa bảo mật.

## 28. Lỗi OAuth tại token endpoint

Một số trường hợp:

| Tình huống | Bản chất | Cách xử lý |
| --- | --- | --- |
| Refresh token đúng, current, grant/client hợp lệ | Có thể rotate | Trả access + refresh mới sau commit |
| Refresh token đã consumed | Reuse/race nghi ngờ | Theo policy revoke current/family, thường trả `invalid_grant` |
| Refresh token expired | Không được cấp tiếp | `invalid_grant`, có thể cần login |
| Refresh token thuộc client khác | Vi phạm ràng buộc client | Không cấp token; lỗi phù hợp, không tiết lộ ownership |
| Confidential client authentication sai | Client chưa được xác thực | `invalid_client` theo cơ chế OAuth |
| Grant/family revoked | Không được dùng token cũ | `invalid_grant` |
| Sender proof DPoP/mTLS sai | Không có bằng chứng chủ thể trình hợp lệ | Không cấp token; lỗi theo method/policy |
| AS token store timeout | Chưa biết family có hợp lệ | Không cấp token; lỗi hạ tầng có retry kiểm soát |
| AS đã commit nhưng response mất | Client không biết R2 | Không retry R1 mù; recovery policy |
| Response có R2 nhưng BFF lưu thất bại | State client cũ, AS state mới | Không tự phát lại R1; giải quyết session an toàn |
| Thay scope/audience vượt grant | Không được phép nâng quyền | Từ chối hoặc giới hạn theo OAuth policy |

**`invalid_grant` không phải tín hiệu đảm bảo “attacker đã dùng lại token”.** Nó có thể do expired, revoked, sai client, sai grant hoặc nhiều lý do khác. AS có thể ghi audit nội bộ để phân loại; public error response không nên giúp attacker suy chi tiết family.

**HTTP 200 với token response** chỉ được trả khi request refresh hợp lệ và state đã commit theo contract. Không trả “thành công tạm” khi transaction còn chờ trong background.

## 29. Observability: phát hiện replay mà không log secret

Audit nội bộ có thể ghi:

```json
{
  "event": "refresh_token_reuse_detected",
  "oauth_client_ref": "storefront-bff",
  "family_ref": "internal-family-f42",
  "grant_ref": "internal-grant-g91",
  "presented_generation": 1,
  "active_generation_at_detection": 2,
  "reason_code": "consumed_refresh_token_reuse",
  "family_state_version": 8,
  "occurred_at": "2030-01-01T10:16:00Z",
  "correlation_id": "req-6f18"
}
```

`family_ref` và `grant_ref` là **định danh nội bộ**, không phải raw token. Không ghi `refresh_token`, `access_token`, client secret, private key hoặc header `Authorization`.

Các chỉ số quan trọng:

- Tỷ lệ refresh thành công/thất bại theo client/grant type.
- Reuse detected theo family/client (tránh nhãn có cardinality cao).
- Số family bị revoke vì reuse.
- Số lỗi race do nhiều replicas/tabs.
- Token endpoint latency, transaction contention, lock wait time.
- Lỗi `invalid_grant` sau timeout hoặc deploy phiên bản mới của BFF.
- Lỗi ghi access/refresh token atomically ở AS và BFF.
- Session mất khả năng refresh do response lost.
- Grant/client revocation, cleanup, absolute/idle expiry.
- Sai lệch trạng thái giữa các vùng, replication lag, restore rollback.

Không công khai chi tiết “token R1 đã consumed lúc nào, active R2 của user là gì” cho caller không được phép. Dữ liệu này giúp attacker theo dõi phiên hoặc dò credential.

### Phân biệt reuse thật và lỗi ứng dụng

Một đợt tăng đột biến reuse detection ngay sau deploy BFF có thể do **regression ở logic lock/retry**. Tuy nhiên không được vì thế **tắt cơ chế phát hiện reuse** khi chưa có giải pháp an toàn thay thế. Cần điều tra, sửa client concurrency và đánh giá rủi ro security riêng.

## 30. Tình huống hoàn chỉnh: BFF nhiều replica gọi Orders API

Giả sử:

```text
Issuer:              https://auth.example.com
Client:              storefront-bff (confidential)
Resource:            Orders API
Audience:            https://api.example.com/orders
Scope:               orders:read
Access token TTL:    15 phút
Refresh token:       Opaque, rotating
Browser session:     Cookie riêng, không chứa raw refresh token
Refresh family:      F-42 cho một phiên laptop
```

### Giai đoạn A — Đăng nhập

AS hoàn tất authorization code flow hợp lệ và cấp A1/R1. BFF mã hóa refresh token trong token store theo session, dùng client authentication và bảo vệ cookie browser.

### Giai đoạn B — Request sát expiry

Hai request tới `GET /my/orders` được route tới BFF replica A và B. Cả hai thấy A1 sắp hết hạn. A lấy distributed lock trước, refresh R1 → A2/R2. B **chờ** và sau đó đọc phiên bản mới để dùng A2, không gửi R1 thêm lần nữa.

### Giai đoạn C — Access token tới RS

BFF trình A2 đến Orders API. Orders RS introspect A2 qua credential của RS nếu A2 là opaque token; kiểm `active`, issuer, audience Orders, scope `orders:read`, expiry và chủ đơn/tenant. Refresh token R2 **không bao giờ được gửi tới Orders API**.

### Giai đoạn D — Phát hiện token bị sao chép

Một request gửi R1 sau rotation từ một nơi không mong đợi. AS xác minh R1 consumed, đánh dấu family F-42 compromised theo policy và không cho R2 tiếp tục refresh. BFF được thông báo yêu cầu login lại bằng đường kiểm soát; không cố dùng R1/R2 để tạo R3.

### Giai đoạn E — Xử lý access token hiện hành

Nếu policy revoke cả grant/access token, AS làm A2 inactive; Orders RS dừng chấp nhận khi introspection/cache nhận trạng thái mới. Nếu policy chỉ revoke refresh family, A2 có thể còn dùng được tới expiry. Cả hai lựa chọn cần mô tả cho product và security.

| Yêu cầu/tình huống | Kết quả mong đợi |
| --- | --- |
| BFF refresh R1 lần đầu | A2/R2 được cấp, R1 consumed |
| Replica B đã chờ lock | Dùng state A2/R2 mới, không gửi R1 |
| R1 được gửi lại | AS phát hiện consumed token, xử lý family |
| R2 được gửi sau khi family revoked | AS không cấp token mới |
| Browser tự gửi R2 tới Orders API | Bị từ chối; refresh token không phải access token |
| Orders nhận A2 đúng audience, scope | Có thể cho phép sau kiểm owner/tenant |
| Orders nhận A2 sai audience hoặc đã bị revoke | Từ chối |
| AS outage, BFF không thể xác minh refresh | Không phát hành token mới từ dữ kiện cũ |
| BFF mất ciphertext R2 sau response | Không replay R1 mù; phiên phải được xử lý an toàn |

## 31. Ma trận kiểm thử rotation

| Ca kiểm thử | Kết quả mong đợi |
| --- | --- |
| Refresh token R1 còn current và hợp lệ | AS cấp R2, đánh dấu R1 consumed atomically |
| Refresh R2 lần tiếp | AS cấp R3, đánh dấu R2 consumed |
| R1 được trình lại sau khi đã consumed | Reuse detection, xử lý active family theo policy |
| Token chưa từng tồn tại | Không cấp token, không rò token existence |
| Refresh token expired | `invalid_grant` hoặc response phù hợp |
| Refresh family revoked | Không cấp access/refresh token |
| Grant revoked nhưng token record còn active | Không cấp token |
| Client khác cố dùng R1 | Không cấp, không tiết lộ owner |
| Confidential client secret sai | `invalid_client` hoặc lỗi auth tương ứng |
| Sender-constrained proof sai | Không cấp token |
| Yêu cầu scope lớn hơn grant | Không tăng quyền |
| Yêu cầu resource sai audience | Không cấp token sai đích |
| Hai AS instances cùng nhận R1 | Chỉ một rotation hợp lệ thành công |
| Hai BFF replicas cùng cần refresh | Chỉ một request với R1 được gửi |
| Client CAS sau response nhưng không lock trước | Test lộ race; cần sửa trước production |
| BFF mất response sau AS commit | Không retry R1 mù; xử lý phiên an toàn |
| BFF không ghi được ciphertext R2 | Không tự tạo refresh từ R1 đã consumed |
| AS transaction insert R2 lỗi | Không consume R1 một phần hoặc trả R2 |
| AS ghi R2 thành công nhưng chưa ghi access A2 | Không phản hồi token chưa tồn tại đáng tin |
| Một token R1 bị reuse khi family có R3 current | Revoke/compromise family theo policy |
| AS chỉ giữ current token, xóa toàn bộ consumed | Test xác nhận không đủ replay detection |
| Refresh vào đúng absolute expiry | Không cấp token tiếp |
| Idle timeout vượt hạn | Không cấp token tiếp |
| Refresh bình thường trước idle deadline | Cập nhật idle policy đúng nếu được cho phép |
| Access token A1 còn hạn sau refresh | Theo policy, không tự kết luận A1 revoked |
| Grant family bị revoke và RS cache A2 active | Đo độ trễ tới khi RS thấy inactive |
| Backup trước R1→R2 được restore | Không hồi sinh R1; restore gate hoặc invalidate |
| HMAC key cũ bị rotate | Lookup còn hỗ trợ cohort hoặc revoke có chủ đích |
| Logs/metrics của refresh request | Không lộ raw refresh/access token |
| Public client dùng refresh token mà không có replay defense | Bị chặn theo security policy |
| AS multi-region split-brain | Không có hai current tokens cùng family |
| Retry request refresh do HTTP library | Không phát lại R1 ngoài giao thức cho phép |
| Device logout | Family đúng thiết bị bị thu hồi, thiết bị khác theo policy |
| Refresh xảy ra cùng lúc admin revoke grant | Không cấp token usable sau điểm revoke đã cam kết |

Kiểm thử cần dùng **đồng hồ giả lập**, hai hoặc nhiều transaction đồng thời, test restart/timeout, và xác minh các trạng thái thực trong storage. Test “refresh thành công một lần” không chứng minh race/replay protection.

## 32. Checklist triển khai production

### OAuth client và trải nghiệm người dùng

- [ ] Phân biệt access token, refresh token, grant và client authentication credential.
- [ ] Chỉ yêu cầu refresh token khi có nhu cầu thực sự; không mặc định cấp cho mọi grant.
- [ ] Lưu refresh token tại nơi được bảo vệ, không log hoặc đưa vào URL.
- [ ] Thay R1 bằng R2 ngay khi nhận response, lưu access+refresh atomically.
- [ ] Không gửi refresh token tới Resource Server.
- [ ] Single-flight cho một process; distributed coordination cho nhiều replica.
- [ ] Có xử lý rõ lỗi timeout sau commit, mất response, ciphertext write failure.
- [ ] Không retry refresh token đã consumed một cách mù quáng.
- [ ] Logout và phiên hết hạn có chính sách revoke family/grant phù hợp.

### Authorization Server và token store

- [ ] Sinh refresh token đủ entropy bằng CSPRNG.
- [ ] Gắn refresh token với client, grant, scope và resource theo policy.
- [ ] Lưu token lookup một chiều và lineage/consumed marker đủ để phát hiện reuse.
- [ ] Chỉ một current refresh token cho family tuyến tính theo thiết kế.
- [ ] Rotation cập nhật consumed, new token, family version và access metadata nguyên tử.
- [ ] Reuse detection thu hồi active refresh credential/family theo chính sách.
- [ ] Lỗi transaction không phát token chưa commit hoặc làm R1 consumed một phần.
- [ ] Dùng writer/lock/CAS đủ mạnh khi có nhiều AS replicas.
- [ ] Bảo vệ consumed state qua backup, PITR, revocation journal và restore gate.
- [ ] Không tự kéo dài absolute lifetime sau mỗi rotation nếu policy có hạn tuyệt đối.
- [ ] Giới hạn idle lifetime và scope/resource theo threat model.
- [ ] Public clients được bảo vệ chống replay bằng rotation hoặc sender constraint theo RFC 9700.

### Resource Server và vận hành

- [ ] RS kiểm opaque access token qua AS đáng tin hoặc cache còn hạn.
- [ ] Kiểm `active`, issuer, audience, scope, expiry, sender binding và ACL.
- [ ] Định nghĩa access token nào bị revoke khi family/grant bị vô hiệu.
- [ ] Giới hạn cache TTL theo expiry và yêu cầu truyền revocation.
- [ ] Phân biệt `invalid_grant` của refresh với `invalid_token` của RS.
- [ ] Audit reuse/compromise bằng ID nội bộ, không bằng raw bearer token.
- [ ] Theo dõi lock contention, lost response, retry và family revocation.
- [ ] Có runbook reauthorization khi family compromised và khi DR làm mất state.

## 33. Câu hỏi tự kiểm tra

**1. Refresh token rotation là gì?**

Là việc AS phát refresh token mới sau một lần refresh hợp lệ và làm refresh token vừa dùng không thể tiếp tục sử dụng.

**2. Vì sao có refresh token rotation nếu access token đã có `exp`?**

Vì refresh token có thể cho phép xin nhiều access token mới trong thời gian dài. Rotation giúp phát hiện bản sao refresh token bị dùng lại.

**3. Client được A2/R2 sau khi dùng R1. Lần tiếp theo gửi R1 hay R2?**

Gửi **R2**. R1 phải được loại khỏi storage của client và đã consumed tại AS.

**4. Rotation R1→R2 có tự thu hồi A1 không?**

Không mặc nhiên. Access token cũ có thể vẫn active tới `exp` hoặc tới khi bị AS thu hồi theo policy.

**5. Vì sao AS phải giữ lịch sử token đã consumed?**

Để nhận ra một refresh token cũ được trình lại và xử lý replay, thay vì chỉ xem như token lạ không tồn tại.

**6. AS thấy R1 consumed được gửi lại. Có biết chắc attacker là ai không?**

Không. Request thứ hai có thể là attacker, client retry hoặc race giữa replicas. Cần xử lý bảo thủ và sửa logic client concurrency.

**7. Vì sao CAS sau khi nhận response refresh chưa đủ?**

Vì hai replica có thể **đều đã gửi R1 tới AS** trước CAS. Cần phối hợp trước khi gọi AS.

**8. Nếu AS đã cấp R2 nhưng response bị mất, client có nên gửi lại R1 tự động không?**

Không. R1 có thể đã consumed. Cần recovery policy an toàn hoặc cơ chế idempotent được AS hỗ trợ và đánh giá bảo mật.

**9. Refresh token của public client phải được bảo vệ chống replay như thế nào?**

Theo RFC 9700, dùng **sender-constrained refresh token hoặc refresh token rotation**, có thể kết hợp các lớp khác theo threat model.

**10. `client_credentials` có luôn nhận refresh token không?**

Không. RFC 6749 nói thông thường **không nên cấp** refresh token trong response của grant này.

**11. Nếu family bị revoked, R2 đang current có được dùng để xin R3 không?**

Không. AS phải kiểm family/grant state khi refresh.

**12. R1 đã consumed lúc 10:05 nhưng restore snapshot 10:00 làm R1 current lại. Rủi ro gì?**

Hệ thống có thể chấp nhận lại R1, tạo replay risk. Cần phục hồi lịch sử rotation hoặc vô hiệu cohort chịu ảnh hưởng.

**13. Có thể dùng refresh token trực tiếp ở Orders API thay access token không?**

Không. Refresh token dành cho token endpoint của AS; RS chỉ nhận access token đúng loại/audience.

**14. Rotation có ngăn được attacker nếu họ kiểm soát luôn process BFF đang giữ R2 không?**

Không bảo đảm. Attacker có thể lấy token mới hoặc lạm dụng runtime; cần bảo vệ process, khóa, credential và giám sát.

**15. `invalid_grant` có luôn nghĩa là token bị đánh cắp không?**

Không. Có thể do expired, revoked, token thuộc client khác, race hoặc không còn hợp lệ theo grant policy.

**16. Vì sao không thể tự động kéo dài refresh family mãi mỗi lần rotation?**

Nếu hệ thống quy định absolute lifetime, rotation không được bỏ qua hạn tối đa; quyền được cấp phải có giới hạn thời gian và phụ thuộc grant/policy.

## 34. Tài liệu tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework, Section 6](https://www.rfc-editor.org/rfc/rfc6749.html#section-6): refresh access token, client authentication, thay thế refresh token cũ khi được cấp token mới.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html): bảo vệ refresh token cho public clients, rotation, sender constraint và phát hiện replay.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): thu hồi refresh/access token và tác động tới grant.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): xác minh opaque access token, `active` và metadata tại RS.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): bảo vệ bearer access token và phản hồi lỗi.
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636.html): bảo vệ authorization code, phân biệt với refresh token sender binding.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705.html): xác thực client mTLS và binding.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449.html): sender-constrained tokens và proof-of-possession.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707.html): giới hạn resource/audience của access token.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693.html): cấp token cho ngữ cảnh downstream, không phải refresh rotation.
- [OWASP OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html): thực hành bảo mật client/grant/token, quyền tối thiểu và những lỗi OAuth.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): lưu trữ và quản lý credential, backup và rotation.

> **Ghi nhớ:** **Refresh token rotation là cơ chế “dùng R1 một lần để nhận R2, rồi chỉ dùng R2”**, tạo khả năng phát hiện việc một refresh token cũ bị dùng lại. Thiết kế an toàn đòi hỏi **family lineage, consumed marker, transaction nguyên tử, caller/grant binding, concurrency control trước HTTP refresh, xử lý timeout không phát lại mù và revocation khi phát hiện reuse**. Rotation chỉ tác động trực tiếp lên refresh credential; access token opaque mà RS nhận vẫn phải được kiểm qua issuer, audience, scope, thời hạn, introspection, sender binding và quyền nghiệp vụ. Tính đúng đắn của rotation phụ thuộc **AS state đủ mới, dữ liệu không rollback và client luôn lưu phiên bản refresh token hiện hành**.
