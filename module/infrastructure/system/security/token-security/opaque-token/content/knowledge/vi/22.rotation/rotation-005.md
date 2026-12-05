# Rotation token store: luân chuyển kho trạng thái opaque token an toàn

Trong chương **Rotation** của module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, bài học này trình bày **Rotation token store**: việc thay đổi có kiểm soát **hệ thống lưu trữ, khóa tra cứu, cấu hình truy cập hoặc thế hệ dữ liệu** phục vụ phát hành và xác minh opaque access token, trong khi vẫn bảo toàn chính xác hiệu lực của các token đã cấp.

Module đặt trọng tâm vào **opaque access token của OAuth 2.0**: Authorization Server (AS) phát hành chuỗi token khó đoán, quản lý metadata/state; Resource Server (RS) hỏi trạng thái bằng **RFC 7662 Token Introspection** và kiểm tra **issuer, audience, scope, thời hạn, thu hồi và quyền trên tài nguyên**. Khi token store được xoay vòng hoặc di chuyển, những đảm bảo đó không được biến mất chỉ vì hạ tầng storage đã đổi.

Một chuyển đổi sai có thể gây ra hai sự cố trái ngược:

- **Từ chối nhầm token còn hiệu lực:** bản ghi không được sao chép, keyring bị bỏ quá sớm hoặc introspection đọc sai kho.
- **Chấp nhận nhầm token đã thu hồi:** trạng thái revoked chưa đồng bộ, cache cũ còn active hoặc snapshot cũ ghi đè quyết định mới.

**Mục tiêu học tập:**

1. Phân biệt **rotation token store**, **rotation khóa tra cứu token**, **refresh token rotation** và **rotation credential của AS**.
2. Xác định các bất biến an toàn phải giữ trong quá trình migration/cutover.
3. Thiết kế lưu trữ opaque token không ghi raw bearer token vào database, backup, log.
4. Hiểu vì sao đổi HMAC lookup key cần **dual lookup/keyring** hoặc một cơ chế phát hành lại phù hợp.
5. Lập kế hoạch chuyển kho bằng snapshot, change data capture (CDC), consistency barrier, cutover và rollback có điều kiện.
6. Bảo đảm revocation, expiry, grant state và introspection vẫn nhất quán qua phiên bản lưu trữ.
7. Thiết kế kiểm thử và giám sát cho lỗi replica lag, mất event, failover, key retirement và AS outage.

## 1. “Rotation token store” nghĩa là gì?

**Token store** là nơi AS lưu hoặc truy cập dữ liệu có thẩm quyền cần thiết để quyết định một access token/refresh token có còn hiệu lực hay không. Đó có thể là database quan hệ, key–value store, datastore phân tán hoặc tổ hợp nhiều lớp với grant store và policy store.

**Rotation token store** có thể bao gồm:

- Chuyển từ **cụm database A sang cụm B**.
- Đổi thế hệ schema, partition, shard hoặc miền lưu trữ token.
- Chuyển primary/writer sang cụm hoặc vùng khác.
- Đổi **HMAC secret dùng để tạo khóa tra cứu** từ raw opaque token.
- Đổi **encryption key** bảo vệ dữ liệu token store khi lưu trữ.
- Loại bỏ bản sao/khóa cũ sau khi dữ liệu và token liên quan hết hiệu lực.
- Thay đổi cách định tuyến introspection tới kho trạng thái có thẩm quyền.

Một hệ thống có thể thực hiện **một hoặc nhiều** hoạt động này. Cần xác định cụ thể cái gì được rotate trước khi viết kế hoạch.

### 1.1. Bảng phân biệt các loại rotation

| Hoạt động | Đối tượng đổi | Token client đang giữ có đổi? | Điều cần bảo toàn |
| --- | --- | --- | --- |
| **Token store migration/rotation** | Database, cluster, shard, version dữ liệu | Thường **không bắt buộc** | Các token cũ còn hạn và revoked state |
| **Lookup-key rotation** | Khóa HMAC/hash tra cứu opaque token | Không nhất thiết | Khả năng tìm token được cấp dưới key cũ |
| **Encryption-key rotation** | Khóa mã hóa dữ liệu lưu trữ | Thường không | Khả năng giải mã/truy xuất data trong thời gian chuyển đổi |
| **Refresh-token rotation** | Giá trị refresh token được cấp cho client khi refresh | **Có**, theo flow AS | Phát hiện reuse, bảo vệ token family/grant |
| **Access-token replacement** | Phát hành một access token mới | **Có** | Scope/audience và hiệu lực của từng token |
| **Client credential rotation** | Client secret, mTLS cert, private key assertion | Access token cũ **không tự đổi** | Client authentication, cấp token và policy revoke |
| **JWT signing-key rotation** | Khóa ký access token dạng JWT | JWT cũ thường không đổi | JWKS và xác minh chữ ký; không đồng nghĩa xoay opaque token store |

**Trọng tâm bài này là token store và các khóa/phiên bản liên quan**, không phải hướng dẫn thay refresh token mỗi lần refresh. Tuy nhiên, refresh token vẫn có thể được lưu trong cùng kho, nên rotation phải tôn trọng vòng đời của nó.

## 2. Vì sao hệ thống cần rotate token store?

Những lý do phổ biến:

1. **Bảo mật:** khóa tra cứu/mã hóa có nguy cơ lộ, cần xoay vòng credential truy cập storage hoặc cô lập miền dữ liệu.
2. **Tuổi đời hạ tầng:** nâng cấp phiên bản database, thay cơ chế backup/HA, di chuyển sang managed service.
3. **Khả năng mở rộng:** tách shard hoặc partition khi số lượng token và truy vấn introspection tăng.
4. **Độ sẵn sàng:** đổi primary/vùng hoạt động để cải thiện failover, RTO/RPO.
5. **Tuân thủ:** thay nơi lưu dữ liệu, chuẩn mã hóa, thời hạn retention và cơ chế quản trị truy cập.
6. **Kiến trúc:** tách token state khỏi grant/consent/policy store hoặc chuyển sang mô hình event-driven.

Nhưng lý do vận hành không thay đổi ngữ nghĩa OAuth: **một token chỉ được chấp nhận khi AS có đủ bằng chứng rằng nó còn active**. Không thể coi “không tìm thấy ở store mới” là lý do để bỏ qua xác minh.

### Một ví dụ ngắn

AS đang lưu 2 triệu opaque access token với TTL tối đa 15 phút ở PostgreSQL A; muốn chuyển sang PostgreSQL B.

- Nếu chỉ đổi chuỗi kết nối sang B trống, tất cả token đã cấp ở A có thể bị introspection trả `active:false`.
- Nếu giữ đọc A vô hạn để tránh lỗi, các bản ghi revoked/hết hạn có thể bị đọc sai hoặc kéo dài phụ thuộc vận hành.
- Nếu sao chép snapshot rồi chuyển sang B mà **không đồng bộ thao tác revoke/phát hành diễn ra sau snapshot**, B có thể chấp nhận một token lẽ ra đã inactive.

Vì vậy cần **một kế hoạch trạng thái**, không chỉ một thay đổi configuration.

## 3. Kiến trúc nguồn sự thật trước và sau rotation

```mermaid
flowchart TD
    C["OAuth Client"] -->|"Bearer opaque token"| RS["Resource Server"]
    RS -->|"Introspection qua TLS"| AS["Authorization Server"]
    AS --> ROUTER["Token state access layer"]
    ROUTER --> OLD[("Store A - thế hệ cũ")]
    ROUTER --> NEW[("Store B - thế hệ mới")]
    AS --> GRANT[("Grant / client / policy store")]
    AS --> CACHE[("AS state cache có TTL")]
    RS --> RC[("RS introspection cache")]
    OLD -.-> CDC["Snapshot / CDC / outbox"]
    CDC -.-> NEW
```

**Điểm then chốt:** trong mỗi giai đoạn phải biết **store nào là nguồn đọc/ghi có thẩm quyền**, các bản sao nào chỉ dành cho kiểm tra và điều kiện nào cho phép chuyển vai trò. Hai kho cùng tồn tại không có nghĩa hai kho đều được phép kết luận `active:true` độc lập.

### 3.1. Quyết định kiểm tra token phụ thuộc dữ liệu nào?

Một mô hình khái niệm:

```text
token_is_active(now, token, caller_context) =
    token_was_issued_by_trusted_AS
    AND token_record_or_equivalent_authoritative_state_exists
    AND now >= not_before_if_any
    AND now < expires_at_if_applicable
    AND token_not_revoked
    AND relevant_grant_client_subject_policy_allows
    AND introspection_caller_is_authorized_for_token
```

Đây không phải công thức bắt buộc của RFC; một AS có thể có mô hình trạng thái khác. Tuy nhiên, **rotation không được bỏ đi một điều kiện vốn đang bắt buộc**.

### 3.2. Hai quyết định phải luôn tách biệt

- **AS xác minh token active/inactive** dựa trên trạng thái có thẩm quyền.
- **RS cấp quyền cho request** dựa trên kết quả xác minh cộng issuer, audience, scope, sender constraint và quyền object/tenant.

Một token có thể active trong store mới nhưng vẫn bị RS từ chối vì sai audience; điều đó là đúng, không phải lỗi migration.

## 4. Các bất biến bắt buộc trong quá trình rotation

Dưới đây là các **bất biến an toàn** cần trở thành tiêu chí chấp nhận:

| Bất biến | Ý nghĩa |
| --- | --- |
| **Không phát hành token “vô hình”** | Token được trả thành công phải xác minh được theo consistency contract |
| **Không hồi sinh token revoked** | Revoked state không bị snapshot, replica hoặc rollback ghi đè |
| **Không kéo dài expiry** | `expires_at` của token cũ không bị tăng tùy tiện |
| **Giữ issuer/client/grant** | Không chuyển token của issuer hoặc client khác thành hợp lệ |
| **Giữ audience/scope** | Migration không nới rộng những quyền AS đã cấp |
| **Giữ token binding** | Metadata mTLS/DPoP vẫn được RS xác minh |
| **Thao tác revoke có hiệu lực** | Sau khi revoke commit, các read path hội tụ theo giới hạn đã cam kết |
| **Không chấp nhận khi không biết** | Storage/keyring/AS lỗi không biến thành `active:true` |
| **Không lộ credential** | Raw token, lookup secret và client credentials không vào log/CDC/debug |
| **Có rollback có điều kiện** | Không quay về store cũ khi nó đã mất dữ liệu mới hoặc trạng thái revoke |

**Không cố tối ưu availability bằng cách bỏ các bất biến trên.** Nếu không thể bảo đảm migration trực tuyến, một khoảng bảo trì có kiểm soát có thể an toàn hơn dual-write thiếu tính nhất quán.

## 5. Token store nên lưu gì?

Một opaque access token thường là chuỗi ngẫu nhiên do AS phát hành. RS không được suy claims từ chuỗi đó; nó dùng introspection.

Một schema minh họa:

```sql
CREATE TABLE oauth_token_state (
    issuer_id          TEXT NOT NULL,
    lookup_key_version TEXT NOT NULL,
    token_lookup_id    BYTEA NOT NULL,
    token_kind         TEXT NOT NULL,
    client_id          TEXT NOT NULL,
    subject_id         TEXT,
    grant_id           TEXT,
    scope              TEXT[] NOT NULL,
    audience           TEXT[] NOT NULL,
    issued_at          TIMESTAMPTZ NOT NULL,
    not_before         TIMESTAMPTZ,
    expires_at         TIMESTAMPTZ NOT NULL,
    revoked_at         TIMESTAMPTZ,
    state_version      BIGINT NOT NULL DEFAULT 1,
    PRIMARY KEY (issuer_id, lookup_key_version, token_lookup_id)
);

CREATE INDEX oauth_token_state_by_grant
    ON oauth_token_state (issuer_id, grant_id);

CREATE INDEX oauth_token_state_by_expiry
    ON oauth_token_state (expires_at);
```

Đây là **schema đào tạo**, không phải schema chuẩn của RFC 6749. Tùy storage, AS có thể lưu scope dạng chuỗi chuẩn OAuth, các bảng liên kết hoặc cấu trúc khác.

Các trường cần chú ý:

- `issuer_id` ràng buộc token với đúng miền phát hành.
- `lookup_key_version` cho biết key nào tạo định danh tra cứu, **không phải phiên bản của token JWT**.
- `token_lookup_id` giúp tra cứu mà không lưu raw bearer token.
- `token_kind` phân biệt `access_token`, `refresh_token` cho vòng đời/grant.
- `expires_at` giới hạn hiệu lực độc lập với cleanup.
- `revoked_at` và `state_version` hỗ trợ chuyển trạng thái đơn điệu và đồng bộ.
- `scope`, `audience`, client/grant/subject là dữ liệu chính sách không được mất khi di chuyển.

Nếu hệ thống cấp **sender-constrained access token**, metadata ràng buộc (ví dụ `cnf.x5t#S256` của mTLS hoặc khóa DPoP) cũng phải được lưu và di chuyển theo hợp đồng, dù schema ví dụ không mở rộng cột riêng.

### Dữ liệu phụ cũng có thể ảnh hưởng trạng thái

Grant store, consent store, client registry và policy engine có thể nằm ngoài token store. Nếu AS quyết định `active` dựa vào các nguồn này, rotation phải bảo đảm **đường đọc tới chúng vẫn đủ nhất quán**. Sao chép đúng token table nhưng bỏ liên kết grant vẫn có thể dẫn tới cấp quyền sai.

## 6. Bảo vệ chuỗi opaque và khóa tra cứu

Một cách làm là sinh token có entropy đủ cao từ CSPRNG và lưu **HMAC lookup ID**:

```text
raw_token = BASE64URL_NO_PADDING(CSPRNG(32 bytes))

lookup_id = HMAC_SHA256(
    secret_lookup_key_version_v1,
    issuer_namespace || raw_token
)
```

Cách này giúp tránh lưu trực tiếp raw bearer token như khóa database. HMAC và namespace là **lựa chọn thiết kế**, không phải yêu cầu của OAuth.

### Vì sao cần HMAC key version?

Khi muốn đổi từ secret `K1` sang `K2`:

```text
HMAC(K1, raw_token) != HMAC(K2, raw_token)
```

Một token được lưu dưới `HMAC(K1, T)` sẽ không thể tìm bằng `HMAC(K2, T)`. Nếu AS chỉ biết key mới, **token cũ chưa hết hạn có thể bị coi không tồn tại**.

Điểm rất quan trọng: nếu kho chỉ lưu `HMAC(K1, T)` mà **không giữ raw token T**, bạn **không thể tính chính xác `HMAC(K2, T)` chỉ từ digest cũ**. Không thể “rehash offline” một HMAC không đảo ngược mà không có raw input hoặc một thiết kế token/reference khác có thông tin cần thiết.

Điều này quyết định lựa chọn migration:

1. **Dual lookup:** giữ `K1` ở chế độ read trong thời gian token cũ còn hiệu lực, dùng `K2` cho token mới.
2. **Graceful expiry/reissue:** dừng cấp theo key cũ, chờ token cũ hết hạn hoặc chủ động revoke/reissue theo policy, rồi loại `K1`.
3. **Một thiết kế khác có token reference/version có thể định tuyến:** nếu AS từ đầu đã xây dựng cơ chế định danh có bảo vệ, cần xác minh nó không làm lộ credential hoặc tạo đường giả mạo.

**Không dùng `HMAC(K2, HMAC(K1, T))` như thay thế cho `HMAC(K2, T)`.** Hai giá trị khác nhau và không giải quyết bài toán tìm token cũ nếu không thay đổi toàn bộ giao thức lookup.

## 7. Quy trình xoay HMAC lookup key an toàn

Giả sử AS hiện dùng khóa `K1` để tra opaque token, muốn chuyển sang `K2` mà không vô hiệu mọi token đang dùng.

### 7.1. Giai đoạn chuẩn bị

- Kiểm kê TTL tối đa của **access token và refresh token**, vì chúng có thể cùng được lưu trong store.
- Kiểm tra keyring hiện đang được sử dụng ở **mọi AS instance/vùng**.
- Tạo khóa `K2` bằng KMS/HSM/secret manager; bảo vệ quyền truy cập và audit.
- Kiểm tra cách version lookup ID được lưu và truy xuất.
- Xác định kế hoạch rollback, điều kiện vô hiệu token cũ và thời điểm hủy `K1`.
- Thử nghiệm trên dữ liệu **không chứa raw production token**.

### 7.2. Các trạng thái keyring

| Giai đoạn | Key cấp token mới | Key tra cứu được phép | Kết quả |
| --- | --- | --- | --- |
| Ban đầu | `K1` | `K1` | Token cũ hoạt động bình thường |
| Triển khai tương thích | `K1` | `K1`, `K2` | Mọi instance đọc được cả hai version |
| Cutover cấp phát | `K2` | `K1`, `K2` | Token mới dùng K2; token cũ còn dùng K1 |
| Hết thời hạn token K1 | `K2` | `K2`; K1 chờ retirement theo policy | Không còn token hợp lệ phải tra bằng K1 |
| Retirement hoàn tất | `K2` | `K2` | K1 được gỡ khỏi active keyring và xử lý trong KMS |

**Thứ tự triển khai rất quan trọng:** phải bảo đảm mọi AS instance **đọc được K2 trước khi bất kỳ instance nào bắt đầu phát hành token lưu dưới K2**. Nếu không, token mới có thể inactive tùy instance phục vụ introspection.

### 7.3. Trường hợp refresh token sống lâu

Nếu refresh token còn hiệu lực nhiều tháng, không thể chỉ chờ 15 phút rồi hủy `K1` dựa trên TTL của access token.

Có thể chọn:

- Giữ `K1` ở trạng thái read-only tới khi mọi refresh token liên quan hết hạn/được thay mới.
- Dùng **refresh token rotation** có kiểm soát để dần thay credential cũ trong flow được hỗ trợ.
- Chủ động thu hồi family/grant/token cũ với kế hoạch thông báo và reauthorization phù hợp khi bắt buộc loại khóa nhanh.
- Tách kho/lookup key lifecycle access token và refresh token nếu thiết kế cho phép.

**Không có cách chung vừa tiêu hủy ngay khóa tra cứu cũ, vừa giữ mọi token chỉ tra được bằng khóa đó tiếp tục hoạt động, nếu không có dữ liệu/đường xác minh thay thế.**

## 8. Keyring lookup bằng TypeScript: ví dụ minh họa

Đây là mã minh họa cách AS tạo **nhiều lookup candidate từ cùng raw token** khi cần tìm bản ghi được cấp dưới nhiều phiên bản HMAC.

```typescript
import { createHmac } from "node:crypto";

type LookupKey = {
  version: string;
  secret: Buffer; // Lấy từ KMS/secret manager, không hardcode
};

type LookupCandidate = {
  issuerId: string;
  version: string;
  lookupIdHex: string;
};

function lookupCandidates(
  rawToken: string,
  issuerId: string,
  readKeys: readonly LookupKey[]
): LookupCandidate[] {
  if (rawToken.length === 0 || rawToken.length > 4096) {
    throw new Error("Invalid token size");
  }

  if (readKeys.length === 0 || readKeys.length > 3) {
    throw new Error("Invalid configured keyring");
  }

  return readKeys.map(({ version, secret }) => {
    if (secret.length < 32) {
      throw new Error("Lookup key configuration invalid");
    }

    const digest = createHmac("sha256", secret)
      .update("oauth-opaque-lookup-v1:", "utf8")
      .update(issuerId, "utf8")
      .update(":", "utf8")
      .update(rawToken, "utf8")
      .digest("hex");

    return {
      issuerId,
      version,
      lookupIdHex: digest
    };
  });
}
```

Ở bước tra cứu:

```text
candidates = lookupCandidates(raw_token, trusted_issuer, active_read_keys)
matches = tokenStore.lookupByCandidates(candidates)

if tokenStore unavailable:
    return VERIFICATION_UNAVAILABLE  # Không trả active=true

if matches contain conflicting records/state:
    alert security inconsistency
    return VERIFICATION_UNAVAILABLE  # Không đoán bản đúng

if no match:
    return VERIFIED_INACTIVE

record = the single trusted matching record
return evaluate_expiry_revocation_grant_and_policy(record)
```

**Lưu ý quan trọng:**

- `trusted_issuer` lấy từ **cấu hình AS**, không do bearer token tự khai.
- Chỉ dùng **key versions còn được phép đọc**. Không fallback sang khóa đã bị retirement hoặc bị compromise.
- Trong thực tế cần bảo vệ input size, khóa, execution time, query plan và chống abuse token rác.
- Kết quả HMAC không phải bằng chứng token active; phải kiểm tra **expiry, revocation và grant state**.
- Không log `rawToken`, `secret`, danh sách candidate hay toàn bộ request object.
- Nếu một khóa bị lộ nghiêm trọng, việc tiếp tục giữ nó để đọc token cũ có thể trái yêu cầu incident response; khi đó **revoke/reissue** có thể là lựa chọn an toàn hơn.

Đây là **ví dụ định hướng**, không phải implementation đầy đủ của AS. Không sử dụng mã này để thay thế thư viện OAuth/TLS đã được kiểm chứng.

## 9. Rotation encryption key khác với lookup key

Token store có thể dùng hai nhóm khóa:

1. **Lookup HMAC key:** tính ID để tìm bản ghi từ raw opaque token.
2. **Encryption key:** mã hóa dữ liệu lưu trong store, backup hoặc một số trường nhạy cảm.

Nếu thay **encryption key**, hệ thống có thể dùng **envelope encryption**: data encryption key (DEK) bảo vệ dữ liệu, key encryption key (KEK) trong KMS bảo vệ DEK.

Một chiến lược rotation có thể:

- Tạo KEK mới, **rewrap** DEK theo policy.
- Hoặc re-encrypt dữ liệu bằng DEK mới nếu threat model yêu cầu.
- Ghi nhận key version/metadata, thử giải mã bằng các phiên bản vẫn được phép.
- Kiểm tra backup và restore, rồi gỡ khả năng dùng khóa cũ khi đã không còn dependency.

**Không đánh đồng rewrap DEK với thay HMAC lookup key.** Rewrap có thể thực hiện mà không cần biết raw bearer token trong khi HMAC lookup rotation có vấn đề không thể rehash chỉ từ digest cũ.

Nếu khóa cũ bị compromise, cần đánh giá xem chỉ rewrap có đủ hay cần **thay DEK và re-encrypt dữ liệu**, revoke credential và điều tra. Quyết định phải dựa trên phạm vi lộ thực tế.

## 10. Chuyển từ store A sang store B: kế hoạch theo giai đoạn

Một phương án migration phổ biến là **snapshot + đồng bộ thay đổi (CDC/outbox) + chuyển quyền ghi có fencing**, thay vì cho hai database cùng tự quyết định.

### P0 — Inventory và tiêu chí hoàn thành

Định nghĩa:

- Bao nhiêu token active, expired, revoked, refresh token và grant metadata cần di chuyển?
- TTL tối đa và retention/tombstone có bắt buộc giữ qua migration?
- Những issuer, RS, vùng triển khai nào đọc/ghi store?
- Những field nào bắt buộc để xác minh `active`, `aud`, `scope`, `exp`, `cnf`?
- Giới hạn read-after-write, revoke propagation, downtime, RTO/RPO mong muốn?
- Khi thất bại, có chấp nhận **gián đoạn tạm thời** thay vì nguy cơ mở quyền không?

Đặt tiêu chí theo tính đúng đắn, không chỉ “đã copy đủ số row”.

### P1 — Chuẩn bị store B

- Tạo schema/index tương thích; kiểm tra dữ liệu UTF-8, timestamp, nullability và token kind.
- Thiết lập encryption, access control, network segmentation, backup/restore.
- Kiểm tra khóa lookup/encryption còn truy cập được và mapping version chính xác.
- Bật metrics, audit, tracing **không chứa raw token**.
- Chặn truy vấn ghi từ những instance chưa được ủy quyền.

### P2 — Backfill dữ liệu

```mermaid
flowchart LR
    A[("Store A - writer hiện tại")] --> SNAP["Snapshot nhất quán"]
    SNAP --> B[("Store B - chưa authoritative")]
    A --> CDC["CDC / outbox theo thứ tự"]
    CDC --> B
    B --> VERIFY["So sánh dữ liệu + version + trạng thái"]
```

Một snapshot được lấy tại thời điểm nhất quán. Các thay đổi xảy ra **sau snapshot** phải được đồng bộ đến B trước khi chuyển quyền ghi/đọc.

Phải sao chép **revoked_at/tombstones** và metadata grant/policy cần thiết, không chỉ token active. Bỏ các bản ghi revoked có thể làm một cơ chế fallback/restore nhầm rằng token chưa bị thu hồi.

### P3 — Shadow-read để phát hiện sai lệch

AS tiếp tục **ra quyết định từ A**, nhưng có thể truy vấn B trong một **đường kiểm tra không cấp quyền** rồi so sánh:

- Có cùng token record và phiên bản hay không?
- `expires_at`, `revoked_at`, `audience` và `scope` có giữ nguyên?
- Có mismatch cho token vừa cấp/thu hồi?
- B có đang nhận event đúng thứ tự?
- Kiểm tra các object/tenant policy liên quan không bị mất metadata.

**Shadow-read không được âm thầm dùng kết quả `active:true` của B để cho phép API** trước khi B trở thành authoritative. Kết quả bóng chỉ để giám sát/migration QA.

### P4 — Cutover có fencing

Một cách an toàn hơn dual-write tùy tiện:

1. Tạm chặn hoặc điều phối các writer cũ thông qua **fencing/leader epoch**.
2. Chờ mọi ghi đã commit ở A được áp dụng tới B theo checkpoint đã xác minh.
3. Xác nhận trạng thái phát hành và revoke quan trọng đều hiện diện tại B.
4. Chuyển **writer authority** sang B bằng cơ chế atomically controlled configuration/consensus.
5. Chuyển đường introspection đọc B với consistency đủ mạnh.
6. Chỉ mở lại phát hành/revoke sau khi **mọi AS instance nhận epoch mới** hoặc các instance cũ bị chặn.

Thời gian gián đoạn ngắn có kiểm soát có thể chấp nhận được nếu đảm bảo không có hai writer cùng active gây **split brain**.

### P5 — Theo dõi và loại store A

- Đo tỉ lệ token mới inactive bất thường.
- Đo revocation propagation và độ trễ introspection theo issuer/vùng.
- Đối chiếu cache invalidation, grant state và expiry.
- Giữ A ở chế độ **read-only/hạn chế** cho mục đích rollback theo policy, không dùng nó làm authoritative fallback active.
- Chỉ xóa A khi dữ liệu, retention, backup và kế hoạch phục hồi đã được xác nhận.

Không lấy một bản sao đã cũ từ A làm nguồn kết luận `active:true` sau khi B đã nhận thêm revocation/new issuance.

## 11. Vì sao dual-write ngây thơ dễ gây nguy hiểm?

Một ví dụ sai:

```text
AS nhận revoke T
  -> ghi Store A: revoked=true        (thành công)
  -> ghi Store B: revoked=true        (timeout)
AS vẫn trả 200 OK

Sau cutover:
  Store B chưa có revoked=true
  -> introspection có thể trả active=true   (SAI)
```

Tương tự khi phát hành:

```text
AS cấp token N
  -> ghi B thành công
  -> ghi A thất bại
AS trả N cho client

Một số AS instance cũ vẫn đọc A:
  -> token N bị kết luận inactive
```

**Dual-write không có tính nguyên tử xuyên hai storage** rất dễ tạo trạng thái không thống nhất. Nếu kiến trúc phải dùng dual-write để không downtime, cần:

- Chỉ rõ **đâu là nguồn commit có thẩm quyền**.
- Có transactional outbox/idempotent CDC hoặc cơ chế phối hợp giao dịch phù hợp.
- Version monotonic và cơ chế chống event cũ ghi đè state mới.
- Retry/reconciliation có bảo đảm, không được bỏ qua lỗi ghi quan trọng.
- Cutover chỉ khi checkpoint và consistency đạt điều kiện.
- Fencing writer cũ, xử lý partition và split brain.

**Không lấy khả năng “ghi thành công vào ít nhất một kho” làm điều kiện duy nhất để trả revocation success** nếu kho đang phục vụ introspection có thể còn active.

## 12. Revocation phải được bảo toàn qua rotation

AS có thể nhận **RFC 7009 revocation request**:

```http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.test
Authorization: Basic <CLIENT_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=<FORM_ENCODED_TOKEN>&token_type_hint=access_token
```

AS xác thực caller, kiểm tra quyền thu hồi, cập nhật trạng thái có thẩm quyền. Một revocation đã commit phải được áp dụng theo hợp đồng ở store mới và mọi đường introspection.

### 12.1. Chuyển trạng thái revoked đơn điệu

Ví dụ SQL:

```sql
UPDATE oauth_token_state
SET revoked_at = COALESCE(revoked_at, CURRENT_TIMESTAMP),
    state_version = state_version +
      CASE WHEN revoked_at IS NULL THEN 1 ELSE 0 END
WHERE issuer_id = :issuer_id
  AND lookup_key_version = :key_version
  AND token_lookup_id = :lookup_id
RETURNING revoked_at, state_version;
```

Đây là ví dụ cập nhật trạng thái **không đưa `revoked_at` trở lại NULL**. Hệ thống thực tế còn phải kiểm tra client/grant authorization, transaction semantics, loại token và cascade policy trước khi chạy.

**Không biến token không tìm thấy hoặc request timeout thành “đã revoke chắc chắn”** nếu AS chưa có kết quả xử lý theo hợp đồng.

### 12.2. Snapshot cũ không được ghi đè revoke mới

Giả sử:

```text
Snapshot từ A: token T active, state_version=6
Thời điểm sau: T bị revoke, state_version=7
CDC đưa version 7 đến B
Một batch snapshot đến muộn muốn ghi lại version 6

Yêu cầu: B phải giữ version 7 revoked.
```

Thao tác upsert ở B cần kiểm tra **version/sequence có thẩm quyền** và từ chối cập nhật cũ. Ngoài ra, các quy tắc delete/tombstone phải được xác định cho replica và recovery.

Một schema có `state_version` nhưng **không thực hiện so sánh/ordering đúng** vẫn có thể ghi đè trạng thái mới bằng state cũ.

### 12.3. Grant và refresh token cascade

Nếu store chứa refresh token cùng access token, revocation có thể ảnh hưởng nhiều bản ghi theo policy AS. **RFC 7009** mô tả các quy tắc SHOULD/MAY về thu hồi các token liên quan.

Rotation phải giữ:

- Quan hệ `grant_id`, client, subject và token family.
- Trạng thái refresh token đã dùng/revoked (nếu AS có refresh-token rotation).
- Quy tắc reuse detection và grant revocation.
- Các epoch/policy thay đổi quyền của client, người dùng và resource.

Nếu mất quan hệ token–grant, AS có thể **không thu hồi đúng nhóm token** hoặc nhầm token thuộc grant khác.

## 13. Introspection khi có hai store: lựa chọn nguồn đọc

Resource Server thường gọi introspection theo **RFC 7662**:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <RESOURCE_SERVER_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=<FORM_ENCODED_OPAQUE_ACCESS_TOKEN>&token_type_hint=access_token
```

AS phải đánh giá token theo **nguồn có thẩm quyền ở thời điểm nhận request**.

Ví dụ response khi token còn hợp lệ:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "client_id": "inventory-worker-prod",
  "scope": "reports:read",
  "aud": ["reports-api"],
  "exp": 1893456900
}
```

Sau khi token expired hoặc revoked:

```json
{
  "active": false
}
```

**`active` là trường bắt buộc trong RFC 7662; `exp`, `aud`, `iss` và các metadata khác tùy hợp đồng.**

### 13.1. Tránh “fallback active” qua store cũ

Thiết kế nguy hiểm:

```text
B là nguồn state mới:
    T bị revoke ở B

Introspection query B:
    lỗi mạng / timeout

AS tự fallback sang A:
    A còn record T active

AS trả active=true     # Hạ thấp bảo mật
```

Nếu B đang authoritative, lỗi B **không cho phép dùng A cũ làm nguồn kết luận active**, trừ khi A là một replica đồng bộ có chứng minh consistency phù hợp với hợp đồng, chứ không phải bản copy tùy ý.

### 13.2. Dual lookup HMAC khác dual authoritative store

**Dual lookup K1/K2** có thể là một chiến lược **tìm bản ghi trong cùng kho có thẩm quyền** trong giai đoạn xoay HMAC key.

Còn **dual authoritative store A/B** là bài toán **nhất quán trạng thái phân tán**. Không thể dùng từ “dual-read” rồi mặc định rằng kết quả active nào cũng được chấp nhận.

Khi triển khai đồng thời xoay key và migrate store, nên tách các đợt thay đổi nếu có thể, nhằm giảm tổ hợp trạng thái và dễ rollback.

## 14. Consistency: token vừa cấp, token bị revoke và trạng thái cũ

### 14.1. Read-after-write cho token mới

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant AS as Authorization Server
    participant A as Old Store A
    participant B as New Store B
    participant RS as Resource Server

    C->>AS: Xin token N
    AS->>A: Commit record N
    A-->>AS: Success
    AS-->>C: Opaque token N
    A-->>B: Replication (có độ trễ)
    C->>RS: Gửi N tới API
    RS->>AS: Introspect N
    AS->>B: Đọc từ B quá sớm
    B-->>AS: Chưa thấy N
    AS-->>RS: active=false (sai với state đã commit)
```

**Đừng chuyển introspection sang B trước khi B đạt consistency contract**. Nếu AS trả token mới dựa trên A, RS phải có đường xác minh đủ nhất quán với quyết định cấp token đó.

### 14.2. Revocation propagation

```text
Commit revoke tại authoritative store
    -> CDC/replica propagation
    -> AS state cache
    -> RS introspection cache
    -> API request enforcement
```

Độ trễ thu hồi thực tế phụ thuộc toàn bộ đường trên. **Không chỉ đo thời gian từ AS nhận `POST /revoke` tới lúc trả `200`**.

### 14.3. Giới hạn độ trễ bằng điều kiện kiến trúc

Có thể chọn:

- Read primary/quorum cho các trạng thái revocation nhạy cảm.
- Cache introspection TTL ngắn và giới hạn bởi `exp`.
- Invalidation event có outbox/retry/version.
- Shadow reads và canary trước cutover.
- Fencing/leader epoch chống hai writers.
- Token lifetime ngắn để giảm cửa sổ token bị lộ.
- Chấp nhận outage tạm thời hơn là dùng stale state khi chưa thể xác minh.

Mỗi lựa chọn có chi phí latency và availability. Cần nêu **giới hạn có thể đo được** thay vì nói “đồng bộ gần như ngay” mà không có SLO.

## 15. Cache introspection trong quá trình rotation

RS có thể cache kết quả AS trả `active:true`. Khi token store đổi nguồn hoặc revoked state thay đổi, cache có thể chưa biết quyết định mới.

### TTL theo expiry

Nếu introspection có `exp`:

```text
seconds_left = exp - trusted_now - safety_margin
ttl = max(0, min(configured_introspection_ttl, seconds_left))
```

Nếu `exp` thiếu, cần TTL theo hợp đồng AS–RS; **không suy token không bao giờ hết hạn**.

### Cache key theo issuer, RS và policy

```text
cache_key =
    trusted_issuer_id + ":" +
    resource_server_id + ":" +
    validation_policy_version + ":" +
    hex(HMAC_SHA256(cache_secret, raw_access_token))
```

- Không để raw token xuất hiện trong Redis key, log hay APM.
- Không dùng quyết định audience Orders cho Billing.
- Không dùng issuer A để xác minh token do issuer B phát hành.
- Khi policy, trust config, keyring hoặc mapping thay đổi, có kế hoạch invalidate cache.

**Không cần buộc token store generation xuất hiện trong mọi cache key**, nhưng cần cơ chế invalidate/namespace để loại kết quả cũ khi thay đổi nguồn xác minh có ý nghĩa bảo mật.

### Cache active không tự động mất tác dụng khi revoke

Nếu AS revoke T lúc 10:01:05 nhưng RS cache `active:true` từ 10:01:00 với TTL 20 giây, RS có thể tiếp tục chấp nhận T trong cửa sổ còn lại theo policy. Cutover store không được kéo dài TTL đó; không bật “stale-if-error” vô hạn để cứu availability.

### Negative caching

Introspection `active:false` có thể được cache rất ngắn để giảm tải token rác. Nhưng token mới phát hành có thể tạm false inactive nếu AS dùng replica chưa đồng bộ. **Không cache lỗi storage/HTTP 5xx thành negative evidence đáng tin**; phải phân biệt “không hoạt động” với “không xác minh được”.

## 16. Rollback và failover: khi nào không được quay lại store cũ?

Rollback sau khi B đã bắt đầu nhận **token issuance hoặc revocation mới** là tình huống khó nhất.

### 16.1. Trước cutover

Nếu A vẫn authoritative, B chỉ nhận snapshot/CDC và shadow reads, có thể tắt migration và tiếp tục dùng A khi gặp lỗi. Chưa có nguồn phát hành/thu hồi mới chỉ tồn tại ở B.

### 16.2. Sau cutover

Nếu B đã nhận thêm token N hoặc revoke T mà A chưa thấy:

- Quay lại A có thể làm N bị từ chối dù còn active.
- Nguy hiểm hơn, A có thể chấp nhận T dù B đã revoke.
- Những grant/policy state mới có thể cũng bị mất.
- RS cache có thể đang gắn với generation B.

**Không rollback bằng cách đổi một environment variable nếu A không có toàn bộ state mới**.

Các hướng xử lý an toàn:

1. Tạm dừng issuance/revocation nếu cần để giữ tính nhất quán, chấp nhận ảnh hưởng availability có kiểm soát.
2. Đồng bộ ngược các sự kiện đã commit ở B sang A, xác minh checkpoint và revoked state.
3. Chỉ thực hiện controlled failback khi A đã đủ điều kiện làm nguồn có thẩm quyền.
4. Nếu không khôi phục được, **không cấp quyền bằng dữ liệu không chắc chắn**; xử lý recovery, có thể buộc reauthorization/reissue token theo kế hoạch.
5. Có leader epoch/fencing để ngăn writer cũ tự ghi sau rollback.

**Rollback là một giao thức dữ liệu**, không chỉ là một thao tác triển khai.

## 17. Lập kế hoạch timeout, outage và fail closed

Khi token store mới bị lỗi, AS có thể không biết một token còn active hay đã revoke. Hệ thống cần phân biệt ba kết quả:

| Kết quả | Ý nghĩa | RS nên làm |
| --- | --- | --- |
| **Verified active** | AS có đủ bằng chứng `active:true` theo authoritative state | Kiểm tra audience/scope/quyền tài nguyên |
| **Verified inactive** | AS xác minh token không hợp lệ, expired hoặc revoked | Từ chối token |
| **Unavailable/indeterminate** | Store/AS timeout, checkpoint sai, keyring thiếu hoặc response lỗi | Không cấp quyền dựa trên suy đoán |

Trong trường hợp introspection lỗi và RS không có cache còn hợp lệ:

```text
GET /v1/reports
Authorization: Bearer <OPAQUE_TOKEN>

RS -> AS introspection: timeout
RS -> Client: HTTP 503 (theo API contract)
# Không có bước “tạm chấp nhận token vì AS đang migration”.
```

### Khả năng chịu lỗi hợp lý

- AS introspection HA qua các instance cùng cấu hình và cùng thế hệ state có thẩm quyền.
- Timeout hữu hạn, retry/backoff có giới hạn và circuit breaker.
- Cache introspection **còn hạn và đúng scope/audience/issuer/policy** có thể được dùng theo rủi ro đã chấp nhận.
- Không dùng cache expired hoặc token quá `exp`.
- Monitoring sớm khi token store có replica lag, lost CDC, keyring mismatch hoặc failover bất thường.
- Runbook giảm tải thay vì fallback sang kho cũ không đáng tin cậy.

**Fail closed không đồng nghĩa phải trả `401 invalid_token` cho mọi lỗi hạ tầng.** Khi không thể xác minh, `503` có thể phù hợp hơn để client và vận hành phân biệt lỗi tạm thời với token thật sự inactive.

## 18. Opaque access token, refresh token và sự khác biệt thời hạn

Một hệ thống thường lưu **access token** và **refresh token** khác vòng đời trong cùng hoặc khác kho.

| Thuộc tính | Opaque access token | Refresh token |
| --- | --- | --- |
| Đích sử dụng | RS/API | AS token endpoint |
| Thời hạn thường gặp | Tương đối ngắn theo policy | Có thể dài hơn; phụ thuộc grant và client |
| Xác minh | RS qua introspection hoặc phương thức AS cho phép | AS kiểm tra ở refresh flow |
| Revocation | Có thể trực tiếp theo RFC 7009 | Có thể revoke/rotate, ảnh hưởng grant |
| Khi rotate lookup HMAC key | Giữ khả năng tra token cũ đến expiry/revoke | Cần tính tới token có thể sống rất lâu |
| Khi migrate store | Giữ audience/scope/exp/revoke/subject | Giữ token family, grant/reuse detection và refresh-policy |
| Raw token có nên log? | Không | Không |

**Refresh-token rotation** là một biện pháp riêng: AS có thể phát hành refresh token mới mỗi lần refresh và vô hiệu token cũ, đôi khi kèm reuse detection. **Token store rotation** không tự động thực hiện điều đó.

Ví dụ, muốn xóa K1 sau 20 phút chỉ vì access token tối đa 15 phút là sai nếu refresh token dùng chung K1 và vẫn còn hiệu lực 30 ngày. Phải tính **thời hạn dài nhất của tất cả credential liên quan** hoặc có kế hoạch thu hồi/phát hành lại được phép.

## 19. Chuỗi kiểm tra quyền tại RS không được thay đổi

Một token có mặt trong store mới không có nghĩa RS được phép bỏ qua các kiểm tra còn lại.

```mermaid
flowchart TD
    A["Client trình bày opaque access token"] --> B["RS parse một bearer credential"]
    B --> C["Introspect AS tin cậy hoặc dùng cache còn hạn"]
    C --> D{"Có bằng chứng xác minh hợp lệ?"}
    D -->|Không| E["Không cấp quyền / lỗi tạm thời"]
    D -->|Có| F{"active=true?"}
    F -->|Không| G["401 invalid_token"]
    F -->|Có| H{"Issuer + audience phù hợp?"}
    H -->|Không| G
    H -->|Có| I{"Scope đủ cho endpoint?"}
    I -->|Không| J["403 insufficient_scope"]
    I -->|Có| K{"Sender proof nếu yêu cầu?"}
    K -->|Không| G
    K -->|Có| L{"Quyền trên object / tenant?"}
    L -->|Không| J
    L -->|Có| M["Xử lý request nghiệp vụ"]
```

**RS không nên tự truy cập token store để “cứu” một AS introspection bị lỗi** nếu kiến trúc không có hợp đồng tin cậy/phân quyền tương đương. Token store là thành phần AS quản lý; expose nó trực tiếp có thể làm tăng mặt tấn công và tạo nhiều đường xác minh không nhất quán.

### HTTP status điển hình

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="reports-api", error="invalid_token"
```

Dùng khi token thật sự không hợp lệ/hết hạn/đã thu hồi theo xác minh tin cậy.

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="reports-api", error="insufficient_scope", scope="reports:write"
```

Dùng khi token hợp lệ nhưng thiếu scope. Với backend state outage không có bằng chứng mới, HTTP `503` theo hợp đồng có thể phù hợp hơn; không trộn lỗi hạ tầng với xác thực thất bại.

## 20. Ví dụ migration PostgreSQL A → B với Orders API

**Bối cảnh:**

- AS: `https://auth.example.test`.
- OAuth client: `commerce-worker` dùng Client Credentials.
- RS: Orders API, audience `orders-api`, scope `orders:read`.
- Opaque access token TTL tối đa 900 giây.
- Token store A đang phục vụ issuance, revocation, introspection.
- Tổ chức muốn chuyển sang token store B để nâng cấp HA/backup.
- RS cache introspection tối đa 10 giây, bị chặn bởi `exp`.

### 20.1. Timeline kế hoạch

| Mốc | Hành động | Điều kiện an toàn |
| --- | --- | --- |
| T0 | Snapshot A sang B | Snapshot nhất quán, giữ token/grant/revoke metadata |
| T1 | B nhận CDC từ A | Thứ tự sự kiện, checkpoint và version được kiểm tra |
| T2 | Shadow-read B | AS vẫn lấy quyết định từ A, chỉ so sai lệch |
| T3 | Token N được cấp ở A | B phải nhận N trước cutover |
| T4 | Token T bị revoke ở A | B phải nhận tombstone/version mới |
| T5 | B đạt consistency barrier | Không còn sự kiện phát hành/thu hồi đã commit chưa áp dụng |
| T6 | Fencing A, writer/reader cutover B | Không tồn tại hai authoritative writers |
| T7 | AS dùng B cho issuance và introspection | Token mới/đang active xác minh đúng |
| T8 | Theo dõi canary và revoke lag | Không có false active do stale state |
| T9 | Decommission A theo policy | Sau khi backup, retention, rollback được xử lý |

### 20.2. Tình huống phải chặn

Tại T4, token T đã revoke, nhưng B vẫn giữ snapshot `revoked_at=NULL`.

Nếu T6 cutover trước khi CDC hoàn tất, AS đọc B có thể trả `active:true` cho T. Đây là lỗi **nghiêm trọng hơn downtime** vì có thể mở lại quyền của credential đã thu hồi.

### 20.3. Một quy tắc checkpoint

```text
cutover_allowed =
    old_writer_is_fenced
    AND new_store_has_applied_all_committed_events_through_barrier
    AND revoked_tombstones_are_consistent
    AND new_store_schema_and_lookup_keyring_are_ready
    AND new_read_path_passes_issuance_and_revocation_probes
    AND all_active_AS_instances_use_the_new_epoch
```

Đây là **pseudocode tiêu chí**, không phải công thức chuẩn. Một hệ thống thực tế cần định nghĩa thế nào là committed event và kiểm chứng barrier theo storage/CDC engine cụ thể.

### 20.4. Smoke test sau cutover

- Token còn hạn trước cutover vẫn được introspect active nếu chưa revoke.
- Token đã revoke trước cutover trả `active:false`.
- Token vừa cấp sau cutover được introspect ngay theo hợp đồng.
- Token hết hạn không còn active dù row còn.
- Token sai audience bị Orders API từ chối.
- Token thiếu scope bị từ chối.
- Token của client/grant bị khóa được xử lý đúng policy.
- AS outage/keyring không sẵn sàng không tạo kết quả `active:true`.
- Không có raw token/secret trong CDC, logs hoặc dashboards.

## 21. Bảo vệ token store trong suốt vòng đời migration

Migration đôi khi yêu cầu quyền đọc/ghi rộng hơn vận hành thường ngày. Đây là bề mặt rủi ro cần kiểm soát.

### 21.1. Least privilege cho service account

- Tài khoản CDC chỉ có quyền cần thiết để đọc change log/source và ghi destination.
- Token issuer và introspection có quyền được phân tách khi kiến trúc cho phép.
- Không cấp quyền admin database cho mọi AS instance.
- Tránh lưu credential nguồn/đích trong CI logs, manifest công khai hoặc lệnh shell in full connection string.
- Rotate credential storage sau migration theo kế hoạch đã phê duyệt.

### 21.2. Encryption và bản sao dữ liệu

- Bảo vệ dữ liệu trong chuyển giao bằng kênh mã hóa/xác thực phù hợp.
- Encryption at rest, key management và backup retention được kiểm tra trên store B.
- Snapshot, CDC stream, object storage staging và temporary files đều thuộc trust boundary.
- Dữ liệu audit/user/client/grant có thể nhạy cảm ngay cả khi không chứa raw token.
- Không xuất raw bearer token ra CSV để “kiểm tra bằng tay”.

### 21.3. Cleanup và retention

Dọn bản ghi expired sau rotation là công việc vận hành. **Expiry phải được đánh giá đúng trước khi cleanup**, không phải chờ xóa row mới inactive.

Khi loại store A hoặc HMAC key cũ, phải kiểm tra:

1. Không còn token hợp lệ nào chỉ có thể xác minh qua store/key đó.
2. Không còn revocation tombstone/event cần thiết cho recovery.
3. Đã kiểm thử restore từ backup với key và schema tương ứng.
4. Mọi AS/RS instance không còn dependency cũ.
5. Retention/legal hold được xử lý theo chính sách.
6. Secret cũ đã được retire và quyền truy cập bị thu hồi đúng quy trình.

## 22. Thử nghiệm rotation khi có sự cố

Một lần dry-run cần bơm lỗi vào **những khoảng chuyển tiếp nhạy cảm**, không chỉ copy thành công.

### 22.1. Ma trận kiểm thử

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| Token active ở A trước snapshot | Vẫn active ở B nếu còn hạn và chưa revoke |
| Token expired nhưng row còn ở A | Introspection B trả inactive |
| Token revoked trước snapshot | Không hồi sinh ở B |
| Token bị revoke **sau** snapshot | CDC/tombstone được áp dụng trước cutover |
| Event version cũ tới sau version mới | Không ghi đè revoked state |
| Token mới được cấp sát cutover | Được introspect theo read-after-write contract |
| Một AS instance chưa nhận epoch mới | Bị fence hoặc ngừng ghi/đọc không đúng |
| Hai writers A/B cùng active do partition | Chống split brain; không tiếp tục tùy tiện |
| CDC mất event revocation | Cutover bị chặn hoặc reconciliation fail |
| CDC chậm, shadow-read mismatch | Không cutover trước consistency barrier |
| Rollback trước cutover | A vẫn authoritative, không mất state |
| Rollback sau B đã có ghi mới | Không được failback nếu A chưa đồng bộ ngược |
| Key K2 mới phát hành, AS instance chỉ có K1 | Deployment phải ngăn tình huống này |
| Token cũ HMAC K1 sau khi K2 active | Dual lookup K1/K2 xác minh đúng |
| Key K1 bị retire khi token còn hợp lệ | Bị test phát hiện; có kế hoạch revoke/expiry |
| K1 bị compromise | Không giữ K1 để đọc theo mode bình thường nếu trái incident policy |
| Cố rehash `HMAC(K1,T)` bằng K2 | Không coi là tương đương `HMAC(K2,T)` |
| Refresh token TTL dài hơn access token | K1 retirement xét cả refresh token |
| Token sai issuer/audience | Không được chấp nhận sau migration |
| Token đúng audience nhưng scope thiếu | RS từ chối |
| Token đúng scope nhưng sai tenant/object | RS từ chối |
| Token mTLS/DPoP-bound mất `cnf` trong migration | Fail test; không hạ cấp thành bearer |
| Introspection store B timeout | Không fallback active từ A stale |
| RS cache `active:true` sau revoke | Nằm trong TTL/invalidation đã thiết kế |
| RS cache TTL vượt `exp` | Bị test phát hiện và từ chối |
| Negative cache khi token vừa cấp | Không kéo dài read-after-write false inactive |
| Cấp token khi commit B thất bại | Không trả token không xác minh được |
| Revoke token khi ghi trạng thái thất bại | Không xác nhận revocation thành công |
| Snapshot hoặc CDC chứa raw bearer token | Vi phạm security policy |
| Backup của B không thể restore với KMS key | Không decommission A |
| Canary còn ít token sample nhưng dữ liệu lớn | Test phải có coverage cho trạng thái/grant/partition |
| Đổi primary sau failover | Không mất revoked tombstone hoặc làm token sống lại |

### 22.2. Given–When–Then

```gherkin
Feature: Rotation token store cho opaque access token

  Scenario: Token bị revoke trong lúc đồng bộ dữ liệu
    Given Store A là nguồn có thẩm quyền
    And token T đã active trong snapshot sang Store B
    When AS revoke T và commit trạng thái mới tại A
    And CDC chuyển event revocation tới B
    Then B giữ revoked state và version mới nhất
    And cutover chỉ được phép sau consistency barrier
    And introspection mới không trả active=true cho T sau hội tụ

  Scenario: Xoay HMAC lookup key nhưng giữ token cũ
    Given token T được lưu bằng lookup key K1
    And AS đã triển khai read keyring gồm K1 và K2
    When hệ thống bắt đầu cấp token mới bằng K2
    Then token T còn hạn vẫn được tìm bằng K1
    And token mới được tìm bằng K2
    And AS không loại K1 trước khi phụ thuộc đã hết

  Scenario: Store B timeout sau cutover
    Given B đã trở thành authoritative store
    And A có một bản sao trạng thái cũ
    When introspection không thể đọc B
    Then AS không tự trả active=true dựa trên A stale
    And RS chỉ dùng bằng chứng cache còn hạn theo policy
    And nếu không có bằng chứng thì không cấp quyền

  Scenario: Rollback sau khi B đã ghi revocation mới
    Given B đã nhận quyết định revoke T
    And A chưa nhận quyết định đó
    When operator yêu cầu rollback sang A
    Then hệ thống từ chối failback không an toàn
    And chỉ cho phép failback sau khi trạng thái hội tụ và writer được fence
```

Kịch bản minh họa; mức consistency và kỹ thuật fencing cụ thể phụ thuộc engine và triển khai.

## 23. Monitoring, audit và tiêu chí SLO

Cần theo dõi **tính đúng đắn của token state**, không chỉ CPU và latency storage.

### 23.1. Chỉ số dữ liệu

- Snapshot progress và số bản ghi theo `token_kind`/issuer/partition.
- CDC checkpoint, replication lag, dropped/duplicate/out-of-order events.
- Version mismatch giữa A/B, đặc biệt **revoked vs active**.
- Chênh lệch số token đã cấp/thu hồi/expired theo giai đoạn.
- Số lần lookup bằng K1, K2; số token còn phụ thuộc key cũ.
- Shadow-read mismatch rate và read-after-write visibility lag.
- Số lượng token mới bị false inactive trong giai đoạn canary.
- Grant family/reuse-detection state mismatch.

### 23.2. Chỉ số OAuth/RS

- Token endpoint success/failure và p95/p99 latency.
- Revocation endpoint latency, error, commit rate.
- Introspection `active:true`/`active:false` và timeout/5xx.
- RS `401 invalid_token`, `403 insufficient_scope`, `503 verification_unavailable`.
- End-to-end revocation enforcement lag qua nhiều vùng/RS.
- Cache hit/miss, TTL và invalidation delay.
- Keyring configuration mismatches theo phiên bản AS instance.
- Trạng thái issuer/audience/scope/subject bất thường.

### 23.3. Audit không làm lộ token

Một event minh họa:

```json
{
  "event": "opaque_token_store_cutover_completed",
  "request_id": "change-184",
  "from_store": "store-a",
  "to_store": "store-b",
  "cutover_epoch": 23,
  "cdc_checkpoint_verified": true,
  "revocation_consistency_verified": true
}
```

Không log:

- Raw bearer/refresh token hoặc client secret.
- HMAC lookup key, encryption key hoặc full KMS secrets.
- Toàn bộ introspection request form body.
- Connection string chứa mật khẩu.
- Raw token làm cache key/metric label.

**HMAC lookup ID cũng có thể là định danh liên kết nhạy cảm.** Chỉ đưa vào audit khi có mục đích, quyền truy cập và retention rõ.

### 23.4. SLO mẫu

```text
SLO minh họa (không phải yêu cầu OAuth):
- Introspection p99 <= 150 ms sau cutover trong cùng vùng.
- 100% event revoke trước barrier đã đến store B.
- 0 trường hợp revoked token được AS trả active do rollback/snapshot cũ.
- Trong canary, tỷ lệ false inactive của token mới <= giới hạn chấp nhận.
- End-to-end revoke enforcement lag <= ngưỡng theo rủi ro API.
```

Những mục tiêu này phải được thay bằng số đo thực tế và nghĩa kiểm thử cụ thể; không thể chỉ tuyên bố một KPI mà chưa kiểm tra tất cả đường đọc.

## 24. Runbook ngắn cho sự cố sau cutover

### Triệu chứng A — Nhiều token cũ đồng loạt bị 401

**Nghi vấn:** thiếu dữ liệu B, mất K1 khỏi keyring, issuer routing sai, negative cache hoặc replica chưa hội tụ.

**Xử lý:** kiểm tra key versions/config, shadow-read mismatch, token lifetime và read path; **không tự gán active=true** cho token không tìm thấy. Nếu cần rollback, xác minh điều kiện trước/sau cutover.

### Triệu chứng B — Token đã revoke vẫn được chấp nhận

**Nghi vấn:** snapshot ghi đè tombstone, CDC lag, AS đọc replica cũ, RS cache quá lâu, event invalidation mất.

**Xử lý:** giảm rủi ro bằng chặn route/client theo policy nếu cần; kiểm tra authoritative revoke state, checkpoint, epoch và TTL cache; không dùng nguồn cũ để cấp quyền. Đây là **sự cố bảo mật ưu tiên cao**, không chỉ lỗi latency.

### Triệu chứng C — New token vừa cấp bị inactive

**Nghi vấn:** writer B nhưng introspection vẫn đọc A, index chưa sẵn sàng, một instance AS chưa có K2 hoặc read-after-write inconsistency.

**Xử lý:** kiểm tra write/read routing theo epoch, keyring rollout và consistency. Không yêu cầu RS bỏ qua introspection.

### Triệu chứng D — Token endpoint/revoke endpoint báo 5xx

**Nghi vấn:** quyền kết nối B/KMS không hợp lệ, index lỗi, writer bị fence nhưng chưa có leader, timeout khi commit.

**Xử lý:** giữ fail closed; phân biệt trạng thái commit chưa chắc chắn, bounded retry và không xác nhận cấp/revoke thành công khi thiếu bằng chứng. Khôi phục hạ tầng rồi đối chiếu state.

## 25. So sánh rotation token store với JWT signing-key rotation

| Tiêu chí | Opaque token store rotation | JWT signing-key rotation |
| --- | --- | --- |
| Thành phần thay đổi | Kho state/lookup key/replica/path introspection | Khóa ký JWT của issuer và JWKS |
| RS thường cần gì để xác minh? | AS introspection hoặc cache còn hợp lệ | Xác minh chữ ký JWT và claims sau JWKS |
| Token cũ có thể tiếp tục dùng? | Có nếu state/key lookup cũ còn xác minh đúng | Có nếu RS vẫn có public key cũ được chấp nhận theo policy |
| Thu hồi trước hạn | Token store/grant state tại AS | Cần denylist/state/introspection bổ sung nếu RS xác minh offline |
| Lỗi migration hay gây gì? | False inactive hoặc revoked false active | Signature verification failure hoặc tin khóa sai |
| Thay key có đổi raw token không? | Đổi HMAC lookup key **không nhất thiết** đổi raw token | JWT token cũ không đổi chữ ký; token mới ký bằng key mới |
| Cache cần chú ý | RS introspection TTL và AS state cache | JWKS cache và denylist nếu có |

**Opaque token và JWT đều cần chính sách issuer, audience, scope và thời hạn.** Nhưng rotation của state store và rotation của signing key là những bài toán khác, không được dùng checklist của một bên thay toàn bộ bên kia.

## 26. Những sai lầm phổ biến

| Sai lầm | Hậu quả | Cách đúng |
| --- | --- | --- |
| Đổi connection string sang B trống | Token cũ bị false inactive | Backfill/CDC/consistency trước cutover |
| Snapshot chỉ sao chép token active | Mất revoked/grant state | Sao chép các quyết định vô hiệu hóa có thẩm quyền |
| Dual-write không kiểm tra lỗi một phía | Revoke/issuance không đồng nhất | Một authority + outbox/consensus/fencing |
| Shadow-read dùng để cấp quyền thật | Chấp nhận trạng thái thử nghiệm | Shadow chỉ để so sánh |
| Rollback sau khi B đã ghi thêm state mà A còn cũ | Token revoked hồi sinh | Reverse sync có barrier hoặc không rollback |
| Đổi HMAC K1 → K2 rồi xóa K1 ngay | Không tìm token cũ | Keyring dual lookup hoặc revoke/reissue |
| Coi HMAC digest cũ có thể rehash trực tiếp | Lookup sai hoàn toàn | Cần raw input hoặc thiết kế token/reference khác |
| Chỉ tính TTL access token khi retire key cũ | Refresh token dài hạn bị mất | Kiểm kê mọi token kind |
| Gắn raw token vào log migration | Lộ bearer credential | HMAC ID/audit metadata tối thiểu |
| Không giữ `expires_at` | Token có thể kéo dài hoặc sai hạn | Di chuyển metadata thời gian chính xác |
| Không giữ `cnf`/proof binding | Sender-bound token bị hạ cấp | Di chuyển và xác minh ràng buộc |
| Dùng A stale làm fallback khi B timeout | Revoked token có thể active | Fail closed hoặc replica có bảo đảm consistency |
| Cache RS active vô hạn khi store lỗi | Bỏ qua revoke/expiry | TTL giới hạn, không stale quá hạn |
| Coi `active=true` đủ cấp quyền | Bỏ qua audience/scope/tenant | RS kiểm tra từng lớp |
| Không đo consistency trước cutover | Sự cố chỉ phát hiện sau rollout | Probe + checkpoint + canary |
| Loại A trước khi kiểm thử backup restore B | Không có đường phục hồi | Test restore và retention policy |
| Ghép lookup key và encryption key thành một bí mật | Tăng blast radius khó rotate | Tách khóa theo purpose/key version |
| Coi rotation token store là refresh token rotation | Lẫn yêu cầu và test coverage | Phân biệt trạng thái hạ tầng với token family |
| Tự tăng thời hạn token cũ để tránh downtime | Nới rộng thời gian lộ credential | Giữ expiry, xử lý availability riêng |

## 27. Checklist trước, trong và sau rotation

### Trước migration

- [ ] Phân biệt chính xác scope: DB/store migration, HMAC key, encryption key, partition hoặc refresh token family.
- [ ] Chọn issuer/AS và các token kinds bị ảnh hưởng; kiểm kê TTL tối đa.
- [ ] Xác định authoritative store, writer epoch và các đường introspection/issuance/revocation.
- [ ] Định nghĩa trạng thái cần sao chép: expiry, revoked, scope, aud, grant, client, sender binding.
- [ ] Thiết kế CDC/outbox, version ordering, tombstone và consistency barrier.
- [ ] Thiết lập KMS/keyring và bảo vệ secret trong migration/backup.
- [ ] Lập rollback/failback contract cả trước và sau cutover.
- [ ] Chuẩn bị canary, synthetic probes, metrics và runbook.

### Trong migration

- [ ] Snapshot đúng transaction boundary; CDC bắt kịp event.
- [ ] B chưa authoritative chỉ được shadow-read, không mở quyền.
- [ ] Không làm mất revocation khi snapshot/event tới sai thứ tự.
- [ ] Mọi AS instance có keyring đọc được token của mọi version còn hợp lệ.
- [ ] Cutover dùng fencing/epoch; không có split brain.
- [ ] Ghi mới chỉ thành công sau commit đủ xác minh; revoke không trả success khi state chưa được bảo đảm.
- [ ] Introspection không dùng stale store làm fallback active.
- [ ] RS cache theo TTL/expiry và giới hạn revoke propagation.
- [ ] Không ghi raw token, keys hoặc credential vào log/trace/CDC.

### Sau migration

- [ ] Token cũ còn hạn hoạt động đúng; token expired/revoked không hoạt động.
- [ ] Token mới có read-after-write consistency.
- [ ] Không có tăng bất thường `401`/`503` hoặc revoked false active.
- [ ] Audience, scope, issuer, binding, tenant policy không đổi.
- [ ] Kiểm thử HA, retry, AS/store outage, failover và rollback.
- [ ] Backup B được restore thành công với keyring/KMS còn hợp lệ.
- [ ] Có bằng chứng không còn token/refresh token phụ thuộc key/store cũ trước retirement.
- [ ] Quyền truy cập migration service account, temporary snapshots và secret cũ được thu hồi.
- [ ] Đã ghi lại incident findings, phương án phục hồi và số đo SLO.

## 28. Câu hỏi tự kiểm tra

1. “Rotation token store” khác refresh-token rotation và JWT signing-key rotation như thế nào?
2. Vì sao chỉ đổi database connection string có thể làm token mới/cũ bị đánh giá sai?
3. Một token đã bị revoke trước cutover có được trở lại active khi snapshot cũ ghi đè không?
4. Những trường token metadata nào phải được giữ khi chuyển từ A sang B?
5. Tại sao không thể tính `HMAC(K2,T)` từ `HMAC(K1,T)` nếu không giữ raw token hoặc dữ liệu tương đương?
6. Thứ tự triển khai keyring K1/K2 phải như thế nào trước khi cấp token bằng K2?
7. Vì sao không thể retire K1 sau 15 phút khi refresh token dựa trên K1 sống 30 ngày?
8. Dual lookup HMAC khác dual authoritative token store ở điểm nào?
9. Shadow-read được phép dùng để quyết định API access không?
10. Vì sao dual-write không bảo đảm tính nguyên tử nếu hai store commit độc lập?
11. Consistency barrier và writer fencing giúp giảm những lỗi nào?
12. Nếu B đã nhận revoke T, tại sao rollback trực tiếp về A cũ lại nguy hiểm?
13. Khi introspection B timeout sau cutover, AS có được hỏi A stale rồi trả `active:true` không?
14. TTL RS cache phải liên hệ với `exp` và revocation lag thế nào?
15. Một token active với scope đúng nhưng audience sai có được RS chấp nhận?
16. Điều gì xảy ra nếu migration làm mất `cnf` của certificate-bound token?
17. Những chỉ số nào phát hiện token mới bị false inactive?
18. Làm sao kiểm chứng trạng thái revoke đã được thực thi tại tất cả RS?
19. Khi một lookup key bị compromise, vì sao kế hoạch rotation có thể phải chuyển sang revoke/reissue?
20. Cần kiểm tra những gì trước khi xóa store A và hủy khóa cũ?

## 29. Ghi nhớ

**Rotation token store là thay đổi hệ thống quản lý trạng thái opaque token mà không thay đổi sự thật về token.** Một token được cấp hợp lệ phải còn được xác minh đúng trong thời hạn được phép; một token đã hết hạn hoặc thu hồi **không được hồi sinh** bởi snapshot, replica, cache hay rollback.

Với **HMAC lookup key**, không thể tự tính digest mới từ digest cũ nếu không có raw token. Vì vậy, cần **keyring tương thích, dual lookup trong giai đoạn chuyển tiếp hoặc kế hoạch revoke/reissue**, tính đủ vòng đời access token **và refresh token**.

Với **di chuyển token store**, cần xác định một nguồn có thẩm quyền, dùng **snapshot + CDC/outbox + consistency barrier + writer fencing**, kiểm thử shadow-read trước cutover và quản lý rollback có điều kiện. Khi không thể xác minh, AS/RS phải **fail closed**, không fallback sang dữ liệu cũ có thể trả revoked token thành active.

Đối với **Resource Server**, rotation không thay thế **RFC 7662 introspection**, issuer, audience, scope, expiry, sender binding hoặc phân quyền object/tenant. TTL cache và sự lan truyền revocation phải được đo và kiểm soát trên toàn bộ hệ thống.

### Tài liệu chuẩn tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): access/refresh token, token endpoint, client, grant và scope.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): kết quả `active` và metadata phục vụ Resource Server.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): thu hồi access/refresh token và tác động lên grant liên quan.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): bearer token, lỗi `invalid_token` và `insufficient_scope`.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): giới hạn token theo resource/audience.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): certificate-bound token metadata.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained token và proof.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): cấu hình endpoint AS tin cậy.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): các khuyến nghị bảo mật OAuth hiện đại.

*Các chiến lược snapshot, CDC, outbox, keyring, HMAC lookup, fencing và SLO trong bài là lựa chọn kỹ thuật triển khai, không phải thuật toán được RFC OAuth bắt buộc cho mọi sản phẩm.*
