# Rollback rotation trong hệ thống opaque token: khôi phục triển khai mà không hồi sinh credential

**Rollback rotation** là quá trình xử lý một đợt **luân chuyển (rotation)** không thành công, ví dụ refresh-token rotation bị lỗi khi ghi trạng thái, phiên bản phần mềm mới không đọc được fingerprint HMAC cũ, hoặc client chưa cập nhật kịp credential của Authorization Server (AS). “Rollback” nghe như **đưa mọi thứ về trạng thái trước đó**, nhưng đối với **token bảo mật**, cách làm này có thể dẫn tới **tái sử dụng refresh token đã tiêu thụ, chấp nhận token đã bị thu hồi hoặc mở lại credential bị lộ**.

Đối với module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, cần hiểu cách **opaque access token** được AS lưu metadata trạng thái, scope, audience và thời hạn; cách **Resource Server (RS)** dùng introspection để xác minh hiệu lực; và cách khôi phục dịch vụ sau rotation mà không làm sai quyết định xác thực. Rotation có thể áp dụng cho **refresh token**, **khóa HMAC để tra opaque token**, **client secret**, **khóa dùng để ký JWT** hoặc **hạ tầng routing/phiên bản triển khai**. **Mỗi đối tượng có quy tắc rollback khác nhau.**

> **Nguyên tắc an ninh:** **rollback phần mềm hoặc cấu hình không đồng nghĩa rollback lịch sử sử dụng và thu hồi token**. Khi một refresh token đã được tiêu thụ, một access token đã revoked hoặc credential đã bị xác nhận lộ, không khôi phục nó thành “hợp lệ” chỉ để hệ thống hoạt động trở lại.

## 1. Rotation và rollback thực chất thay đổi những gì?

Ba khái niệm cần phân biệt:

- **Rotate**: thay credential hoặc vật liệu khóa bằng thế hệ mới, ví dụ `R1 → R2`; có thể chuyển trạng thái cũ thành `consumed` hoặc `retired`.
- **Rollback deployment/configuration**: quay về một phiên bản code, routing rule, feature flag hoặc cấu hình *đã biết là an toàn và còn tương thích*.
- **Rollback security state**: cố làm token đã consumed/revoked hoặc secret đã retired có hiệu lực trở lại. Đây thường **không phải** hành động được phép, đặc biệt khi có nghi ngờ rò rỉ.

| Đối tượng rotation | Trạng thái sau rotation | Có thể rollback điều gì? | Điều không được tự động khôi phục |
| --- | --- | --- | --- |
| **Refresh token** | R1 đã tiêu thụ, R2 mới hoạt động | Hủy giao dịch **trước commit**; sửa luồng cấp token; khôi phục bằng grant mới nếu cần | **R1 đã consumed**, hoặc family đã revoked vì reuse |
| **Opaque access token** | Có thể phát T2 mới và thu hồi T1 theo policy | Khôi phục code xác minh/định tuyến | **T1 đã revoked/expired** |
| **HMAC lookup/routing key** | K2 dùng cho token mới, K1 phục vụ token cũ trong giai đoạn chuyển tiếp | Quay lại key version được phép dùng nếu **K1 còn an toàn**, giữ dual-read/version mapping | Re-enable một khóa **đã bị lộ/thu hồi** |
| **Client secret** | Secret S2 hoạt động, S1 chuẩn bị nghỉ | Chuyển về credential cũ **chỉ khi S1 còn được chấp nhận và không bị lộ**, theo thay đổi có kiểm soát | Secret đã vô hiệu vì bị xâm nhập |
| **JWT signing key** | Ký JWT mới bằng K2, verifier chấp nhận bộ khóa theo policy | Tạm quay lại ký bằng K1 còn an toàn nếu được phê duyệt; giữ xác minh JWT cũ còn hợp lệ | Chấp nhận chữ ký từ khóa đã bị compromise, hoặc bỏ kiểm `iss/aud/exp` |
| **Shard map/DB migration** | Bucket được chuyển từ shard A sang B | Quay routing về A sau khi reconcile trạng thái và revoke event | Khôi phục snapshot cũ làm token revoked sống lại |

**Opaque token không bắt buộc phải được rotate trên mỗi API request.** Thường refresh token được thay khi dùng tại token endpoint, còn access token có TTL ngắn và được cấp lại theo grant/refresh. **Không coi access-token issuance, refresh-token rotation và key rotation là một thao tác duy nhất.**

## 2. Vì sao rollback rotation nguy hiểm?

Giả sử client đang giữ refresh token **R1**. AS xử lý refresh:

```text
Trước refresh:
  refresh family F: R1 = active

Sau refresh thành công:
  refresh family F: R1 = consumed, R2 = active
  access token mới: T2

Rollback sai:
  R1 = active, R2 = active  // CẤM: hai credential có thể sử dụng đồng thời
```

Nếu kẻ tấn công đã đánh cắp R1, việc **làm R1 active lại** tạo cơ hội replay. Nếu AS đang thực hiện **refresh-token rotation để phát hiện token bị tái sử dụng**, rollback trạng thái cũ cũng phá hủy bằng chứng reuse.

Các tình huống thường bị nhầm với nhu cầu rollback:

1. **Client không nhận response** vì mất mạng sau khi AS đã commit R2.
2. **Hai request refresh đồng thời** với cùng R1; một thành công, một bị từ chối.
3. **AS vừa triển khai logic mới** nhưng phiên bản cũ không hiểu trạng thái `consumed` hoặc field phiên bản.
4. **Token lookup HMAC vừa đổi** làm AS không tìm thấy opaque token còn hạn.
5. **Sự kiện thu hồi bị ghi ở shard mới** nhưng rollback routing làm hệ thống đọc snapshot cũ.
6. **Client secret S2 chưa được rollout hết** nhưng S1 đã bị vô hiệu.

Cùng thấy lỗi `401/invalid_grant` hoặc `active: false`, nhưng **nguyên nhân và cách khắc phục khác nhau**. Không được dùng một nút “Rollback all tokens” cho mọi trường hợp.

## 3. Vòng đời refresh token rotation: các trạng thái không thể đảo ngược tùy tiện

Với refresh token dạng opaque, AS có thể quản lý **token family** và mỗi lần refresh sẽ phát một thế hệ mới:

```mermaid
stateDiagram-v2
    [*] --> R1_Active: Grant hợp lệ, cấp R1
    R1_Active --> R1_Consumed: Refresh hợp lệ, commit R2
    R1_Consumed --> R2_Active: R2 là token hiện hành
    R2_Active --> R2_Consumed: Refresh hợp lệ, commit R3
    R1_Consumed --> Family_Revoked: R1 bị replay, policy phát hiện reuse
    R2_Active --> Family_Revoked: User revoke / phát hiện rủi ro
    R2_Consumed --> R3_Active: R3 là token hiện hành
    R3_Active --> Family_Revoked: Thu hồi grant/family
    Family_Revoked --> [*]
```

Sơ đồ chỉ thể hiện một **mô hình triển khai**. Việc replay một refresh token đã consumed có thể dẫn tới thu hồi **active refresh token** trong family theo chính sách phát hiện reuse. Trong nhiều hệ thống, AS **không thể biết** request dùng R1 lần hai là client hợp lệ retry hay kẻ tấn công replay; vì vậy phải ưu tiên an toàn và dùng quy trình khôi phục phiên/ủy quyền đã được thiết kế.

**Invariant cốt lõi:**

- Trong một refresh-token family có rotation single-use, chỉ thế hệ **hiện hành được chấp nhận** theo policy; không chấp nhận R1 và R2 song song vì rollback.
- Thế hệ cũ **consumed** không tự động trở lại active khi hệ thống lỗi hoặc rollback binary.
- Token family bị **revoked** không được hồi sinh chỉ bằng thay flag; cấp grant/refresh token mới sau xác thực/ủy quyền khi phù hợp.
- Scope mới không được vượt quyền đã được grant; audience và binding không bị mở rộng sau sự cố.
- Token đã hết hạn vẫn hết hạn; rollback **không dịch chuyển `exp`** hoặc xóa lịch sử thu hồi.

### Phân biệt lỗi làm việc và trạng thái an ninh

| Hiện tượng | Phân loại đúng | Hành động |
| --- | --- | --- |
| Giao dịch refresh thất bại **trước commit** | Chưa có rotation thành công | Rollback DB transaction, R1 vẫn ở trạng thái trước đó nếu không có sự kiện khác |
| Giao dịch **đã commit**, response mất | R1 đã consumed, R2 đã cấp nhưng client có thể chưa nhận | **Không activate R1**; xử lý recovery/đăng nhập lại theo thiết kế |
| R1 bị replay sau R2 | Có dấu hiệu reuse | Áp dụng reuse-detection policy; thường thu hồi family và yêu cầu authorization mới |
| AS không thể truy cập store | Chưa xác minh được refresh state | Lỗi phụ thuộc; không tự coi refresh token hợp lệ hoặc không hợp lệ |
| User đã revoke grant | Quyền nền đã bị rút | Chặn refresh/token exchange và introspection token liên quan; không “rollback” grant |

## 4. Trước commit và sau commit là hai ranh giới hoàn toàn khác

**Rollback trước commit** có thể là hành vi đúng trong một transaction ACID: không có token mới được AS phát hành bền vững, do đó client có thể retry theo chính sách.

**Rollback sau commit** không còn là hoàn tác transaction đơn giản. Một token R2 đã có thể xuất hiện ngoài hệ thống (client nhận response), token T2 có thể đã được dùng ở API, hoặc revoke event có thể đã được ghi. Phục hồi từ snapshot cũ mà không reconcile sẽ làm sai lịch sử.

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth client
    participant AS as Authorization Server
    participant DB as Refresh family store
    participant RS as Resource Server
    C->>AS: POST /token, grant_type=refresh_token, R1
    AS->>DB: Transaction: kiểm R1 active, tạo R2, mark R1 consumed
    DB-->>AS: COMMIT
    AS--xC: Response chứa R2/T2 bị mất mạng
    Note over C: Client có thể chỉ giữ R1
    C->>AS: Retry dùng lại R1
    AS->>DB: R1 đã consumed
    DB-->>AS: Reuse / duplicate refresh detected
    AS-->>C: Từ chối theo chính sách; không kích hoạt R1
    Note over AS,RS: Nếu nghi compromise, revoke family và access token liên quan
```

Điểm tinh tế: **HTTP timeout không cho biết giao dịch đã commit hay chưa**. Vì vậy client không thể kết luận “AS không nhận được request” rồi an toàn sử dụng R1 lại mà không có giao thức retry/recovery được AS hỗ trợ. Ngược lại, AS không nên phản hồi `invalid_grant` rồi âm thầm hồi sinh R1 để “sửa lỗi”.

## 5. Thiết kế transaction refresh-token rotation an toàn

Một mô hình dữ liệu nội bộ (không phải schema OAuth bắt buộc):

```text
refresh_token_records
  token_ref (khóa tra cứu HMAC, không phải raw token)
  family_id, grant_id, client_id, generation
  status = active | consumed | revoked
  created_at, expires_at, consumed_at, revoked_at
  version, sender_binding_ref

refresh_families
  family_id, grant_id, current_generation
  status = active | revoked
  version, last_rotation_at, reuse_detected_at

access_token_records
  token_ref, grant_id, family_id, aud, scope
  expires_at, revoked_at, state_version
```

Ví dụ transaction SQL **mô tả điều kiện**, không phải mã production sẵn dùng:

```sql
BEGIN;

-- Khóa family để refresh và revoke có thứ tự nhất quán.
SELECT family_id, status, current_generation, version
FROM refresh_families
WHERE family_id = :trusted_family_id
FOR UPDATE;

-- Kiểm tra family active, grant/client/binding/expiry
-- và R1 có status='active' với generation=current_generation.

UPDATE refresh_token_records
SET status = 'consumed',
    consumed_at = CURRENT_TIMESTAMP,
    version = version + 1
WHERE token_ref = :r1_lookup_ref
  AND family_id = :trusted_family_id
  AND status = 'active'
  AND expires_at > CURRENT_TIMESTAMP;

-- Chỉ khi rows_affected = 1 và mọi policy đạt:
INSERT INTO refresh_token_records (
    token_ref, family_id, grant_id, client_id,
    generation, status, created_at, expires_at, version
)
VALUES (
    :r2_lookup_ref, :trusted_family_id, :grant_id,
    :authenticated_client_id, :next_generation,
    'active', CURRENT_TIMESTAMP, :r2_expires_at, 1
);

UPDATE refresh_families
SET current_generation = :next_generation,
    version = version + 1,
    last_rotation_at = CURRENT_TIMESTAMP
WHERE family_id = :trusted_family_id
  AND status = 'active'
  AND current_generation = :previous_generation;

-- Ghi issuance/audit/outbox và metadata T2 một cách nhất quán
-- trước khi cho phép trả raw R2/T2.
COMMIT;
```

**Bắt buộc có trong triển khai thực tế:** kiểm tra kết quả từng lệnh và **rollback transaction nếu bất kỳ điều kiện nào không đạt**; foreign key/unique constraint cho family/generation; xác thực client; grant còn hiệu lực; scope/audience không mở rộng; refresh token binding/rotation rules; chống reuse và giao dịch cấp access token. AS phải sinh credential mới bằng **CSPRNG** và chỉ trả token raw **sau khi commit thành công**.

Ví dụ SQL chưa thể bảo đảm atomicity nếu refresh family, access token và outbox nằm ở **nhiều database/shard**. Khi đó cần kiến trúc nhất quán có recovery/idempotency được kiểm chứng; không gọi “transaction” nếu các bước thật ra commit riêng rẽ mà không có cơ chế bù an toàn.

## 6. Rollback deployment không được rollback dữ liệu refresh-token state

Tình huống: phiên bản AS v2 thêm trường `consumed_at` và bộ phát hiện reuse. Sau rollout, client cũ gặp lỗi. Nhóm vận hành muốn quay lại AS v1.

**Cách sai:** restore backup DB trước rollout, xóa field `consumed_at` hoặc sửa tất cả record `consumed` thành `active`. Khi đó R1 bị dùng trước rollout có thể hợp lệ trở lại; người nắm R1 có thể xin thêm token, thậm chí vượt qua dấu vết revoke.

**Cách đúng:** thiết kế migration **backward-compatible** từ đầu:

1. **Expand schema** trước khi đưa code mới: field/table mới không làm code cũ đọc sai.
2. **Dual-read hoặc adapter tương thích** cho trạng thái thế hệ cũ và mới khi thật sự cần, nhưng luôn giữ invariant consumed/revoked.
3. Triển khai logic mới với **feature flag**, có trạng thái an toàn khi tắt, không thay ngầm ý nghĩa các cột.
4. Nếu v2 lỗi, **rollback binary/feature flag** về phiên bản **vẫn hiểu được trạng thái đã commit**.
5. Chỉ **contract/remove** field cũ sau khi token generation cũ hết hạn hoặc migration đã chứng minh đầy đủ.
6. Kiểm thử rollback trên **data đã trải qua rotation**, không chỉ một database trống.

### Ví dụ bảng quyết định khi quay lại binary

| Record sau v2 | Code v1 phải làm gì? | Không được làm gì |
| --- | --- | --- |
| R1 = consumed | Từ chối R1; nếu v1 không hiểu thì không phục vụ refresh trên family đó | Diễn giải trạng thái không biết thành active |
| R2 = active | Tiếp tục xử lý nếu v1 xác minh được đầy đủ policy/binding | Chấp nhận R1 song song R2 |
| Family = revoked | Từ chối refresh, bất kể version | Bỏ qua cột mới và cấp R3 |
| Token/record thiếu metadata v1 yêu cầu | Không cấp token hoặc route sang phiên bản phù hợp | Bỏ qua validation |
| Grant bị user thu hồi | Không cho refresh hoặc token exchange | Phục hồi quyền vì deploy rollback |

Nếu phiên bản cũ **không thể vận hành an toàn** trên dữ liệu mới, lựa chọn đúng là **giữ endpoint refresh tạm thời không sẵn sàng hoặc chuyển tới phiên bản tương thích**, không hạ mức bảo vệ.

## 7. Idempotency, duplicate refresh và request bị mất response

Nên phân biệt **retry mạng** với **token reuse** mà không đưa ra giả định nguy hiểm. Trong rotation single-use, cùng R1 xuất hiện lần hai có thể đến từ:

- Client gửi request trùng do timeout, race hoặc hàng đợi.
- Thiết bị có hai worker dùng chung một refresh token.
- Kẻ tấn công giữ bản sao R1 và phát lại sau khi client đã rotate.

Khi AS chỉ nhìn thấy R1, nó thường **không thể biết chắc nguyên nhân**. Vì thế một cơ chế “grace period” cho phép R1 tiếp tục đổi ra nhiều R2 là **rủi ro đáng kể**, có thể làm suy yếu khả năng phát hiện replay.

Một số hệ thống cân nhắc **idempotency key** và một **response recovery channel** trong thời gian rất ngắn. Nếu dùng, phải ràng buộc bằng **client identity, family, binding, request ID, chính sách chống replay**, giới hạn thời gian, log/audit và **không tạo nhiều active successor**. Việc lưu lại raw R2 để phát lại phải được đánh giá rất kỹ vì **refresh token là credential nhạy cảm**; không được lưu trong log/queue/cache không bảo vệ. Đây là **thiết kế riêng**, không phải cơ chế tự động do OAuth quy định.

**Hành vi an toàn mặc định khi không có cơ chế recovery được đánh giá:** không re-enable R1; yêu cầu client thực hiện **authorization mới** hoặc quy trình khôi phục phiên được AS hỗ trợ. Đó có thể là trải nghiệm kém tiện lợi hơn nhưng giữ ranh giới an ninh.

### Client nên làm gì?

- Chỉ để **một refresh request** chạy tại một thời điểm cho cùng family, qua mutex/single-flight khi các thành phần có thể chia sẻ state.
- Lưu token mới **an toàn và nguyên tử** trên client trong khả năng nền tảng, tránh ghi đè R2 bằng R1 do response cũ đến muộn.
- Không retry vô hạn `invalid_grant`; phân biệt lỗi authorization với timeout/503 và các trạng thái chưa xác định.
- Không bao giờ đưa R1/R2 vào URL, analytics, crash report hoặc metric label.
- Khi client không chắc AS đã commit rotation, tuân thủ cơ chế recovery chính thức; **không giả định token cũ còn hiệu lực**.

## 8. Rollback rotation của khóa HMAC cho opaque token store

Ở hệ thống opaque token, AS có thể lưu **lookup fingerprint** thay vì raw bearer token:

```text
lookup_key(K1, T) = HMAC-SHA256(K1, issuer || separator || T)
lookup_key(K2, T) = HMAC-SHA256(K2, issuer || separator || T)
```

Nếu **đổi K1 → K2**, cùng raw token T tạo fingerprint **khác**. Một AS v2 chỉ thử K2 có thể không tra được token T còn hạn đã cấp khi K1 đang hoạt động. Nếu AS trả `active: false` cho mọi token kiểu cũ, user bị đăng xuất hàng loạt dù token chưa hết hạn. Nếu để sửa sự cố mà bỏ luôn kiểm tra token, AS sẽ **fail-open**.

Giải pháp là **key versioning và giai đoạn chuyển tiếp được thiết kế trước**, ví dụ:

| Thời kỳ | Key cho token mới | Key được phép dùng để tra token còn hạn | Quy tắc |
| --- | --- | --- | --- |
| **Trước rotation** | K1 | K1 | T1 được lưu với K1/version 1 |
| **Giai đoạn chuyển tiếp** | K2 | K2 và K1 **chỉ cho token cũ còn hợp lệ** | Version/routing xác định rõ; vẫn kiểm exp/revoked/aud/scope |
| **Sau khi token K1 hết hạn** | K2 | K2 | Loại K1 sau retention/kiểm tra, không kéo dài vô hạn |
| **Rollback vì lỗi triển khai** | Có thể tạm dùng K1 nếu K1 **chưa bị compromise** | Chấp nhận cả record K1/K2 phù hợp theo policy | Không xóa token đã cấp bằng K2; không mở lại token revoked |
| **K1 bị compromise** | K2 hoặc K3 an toàn | **Không** quay lại tin K1 | Revoke/reissue theo incident response |

### Hai lỗi rotation cần kiểm thử

1. **Lookup key version:** token cũ T1 vẫn tìm được record đúng, nhưng không nhầm `not found` do sai key với `revoked`.
2. **Routing key version:** nếu bucket/shard được tính từ HMAC, đổi routing key sẽ thay vị trí token; rollback key có thể route sang shard cũ **chưa có update revocation**. Cần versioned shard map, replication/reconciliation và tombstone để tránh hồi sinh token.

Không dùng client-provided `kid`, `issuer` hoặc `tenant` như bằng chứng token đáng tin cậy. Prefix version trong opaque token, nếu AS tự phát hành, chỉ là **routing hint**; vẫn phải tra và xác minh bearer secret, audience, scope, thời hạn và trạng thái.

## 9. Rollback rotation của client secret và credential vận hành

Một confidential OAuth client có thể được đổi secret từ **S1 → S2**:

```text
T0: AS chấp nhận S1
T1: AS tạm chấp nhận S1 và S2 trong cửa sổ luân chuyển có kiểm soát
T2: Client đã dùng S2
T3: AS ngừng chấp nhận S1
```

Nếu client rollout thất bại **tại T1 hoặc T2**, có thể quay client về S1 **chỉ khi S1 còn được phép dùng và không bị lộ**. Nếu S1 đã nghỉ tại T3, “rollback code” không tự làm S1 hợp lệ. Đừng thiết lập secret cũ thành active vì sự cố production mà không đánh giá **lý do retirement**.

| Nguyên nhân rotation | Có thể phục hồi S1? | Xử lý |
| --- | --- | --- |
| Rotation định kỳ, S1 chưa bị lộ và cửa sổ chồng lấp còn hiệu lực | **Có thể**, có thời hạn/quyền phê duyệt | Rollback cấu hình client, hoàn tất migration và tắt S1 sau đó |
| S2 bị cấu hình sai hostname/secret manager | Khôi phục **client config** hoặc sửa phân phối S2 | Không gửi secret vào log hoặc URL |
| S1 bị nghi đánh cắp | **Không** | Vô hiệu S1, cấp credential mới, điều tra token đã phát hành |
| S1 đã bị AS thu hồi vì chính sách | **Không tự động** | Dùng credential mới hoặc chặn token endpoint đến khi sửa |
| Introspection caller credential bị lỗi | Phục hồi credential tin cậy khi còn an toàn | Không tắt xác thực của introspection endpoint |

Tương tự, rotation của **secret dùng để xác thực RS với introspection endpoint** là độc lập với access token. Đừng vì credential RS sai mà trả `active: true` từ AS hoặc bỏ xác thực caller để duy trì hoạt động.

### Khóa ký JWT khác khóa HMAC của opaque token

JWT access token có chữ ký và `kid`/JWKS theo profile áp dụng; rollback khóa ký phải xét bộ khóa **xác minh JWT còn hạn** và tác động của key compromise. **Opaque token không đòi hỏi JWT signing key** để RS kiểm metadata qua introspection. Không áp dụng quy trình “đổi JWKS và đọc `kid` từ JWT” làm cách tra opaque token store.

## 10. Rollback sau lỗi shard migration hoặc restore database

Khi token store dùng sharding, rollback routing có thể là điểm gây **hồi sinh token** nghiêm trọng:

```mermaid
sequenceDiagram
    autonumber
    participant AS as Authorization Server
    participant A as Shard A (old)
    participant B as Shard B (new)
    participant RS as Resource Server
    AS->>A: T1 đang active ở A
    AS->>B: Backfill T1 sang B
    AS->>B: Revoke T1, state_version=9
    Note over A: A có bản sao T1 state_version=8 (active)
    AS->>A: Rollback routing về A nếu không reconcile
    A-->>AS: T1 active (STALE)
    AS-->>RS: Nguy cơ trả active=true
```

**Rollback đúng** phải đối chiếu `state_version`, replay revoke event/outbox, hoặc dùng nguồn trạng thái authoritative theo thiết kế. Trước khi mở lại introspection, shard cũ phải có trạng thái **ít nhất đủ mới** để từ chối token đã revoked trong thời gian migration.

### Runbook rollback shard

1. Đánh dấu bucket/shard ở trạng thái chuyển tiếp an toàn, ngăn route đọc từ nguồn stale.
2. Xác định **watermark/version** của revoke và issuance trên shard mới.
3. Chép/replay các mutation cần thiết (đặc biệt **revoked**, **consumed**, user grant revoked) sang shard sẽ nhận traffic.
4. Kiểm tra không có **old active** ghi đè **new revoked** bằng quy tắc monotonic version/state.
5. Chuyển routing map theo version được phê duyệt, thử introspection trên token đã revoked/hết hạn và token mới cấp.
6. Theo dõi p95/p99, route miss, cache và lỗi AS; rollback tiếp hoặc giữ fail-closed nếu chưa xác nhận dữ liệu đúng.

Restore snapshot trước thời điểm revoke **không phải một rollback an toàn** nếu chưa replay/reconcile các thay đổi. Backup phục hồi được dữ liệu không đủ; phải phục hồi được **lịch sử quyết định bảo mật**.

## 11. Introspection khi rollback: phân biệt active, invalid và unavailable

Opaque token cần được AS xác minh qua RFC 7662:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-resource-server-gia>
Content-Type: application/x-www-form-urlencoded

token=opq_demo_T2&token_type_hint=access_token
```

`Basic` chỉ minh họa vị trí xác thực RS; credential này **không dùng được**. AS phải bảo vệ endpoint bằng TLS, xác thực và phân quyền caller. `token_type_hint` chỉ là gợi ý.

Khi T2 đang hoạt động, AS có thể trả:

```json
{
  "active": true,
  "client_id": "sales-portal",
  "sub": "user-123",
  "scope": "orders.read",
  "aud": "orders-api",
  "exp": 1999999999
}
```

Với token đã revoked, expired hoặc không được công nhận theo policy:

```json
{"active": false}
```

Theo RFC 7662, `active` là field cốt lõi; `scope`, `aud` và `exp` tùy chọn theo hợp đồng AS–RS. **HTTP 200 từ introspection không đủ** để cho phép request. RS còn phải kiểm tra **audience, scope theo route/method và quyền đối tượng/tenant**.

**Khi rollback dẫn đến lookup lỗi hoặc AS không liên hệ được shard**, đây là **unavailable/unknown verification**, không phải kết quả xác minh `active: false` đáng tin cậy. AS phải trả lỗi phụ thuộc; RS **không cấp quyền** nếu không có metadata/cache còn hiệu lực theo policy.

| Quan sát | Ý nghĩa | Hành vi RS thường gặp |
| --- | --- | --- |
| AS trả `active: false` đáng tin | Token không được công nhận | `401 invalid_token` |
| AS trả `active: true` và `aud` đúng, scope đủ | Token qua bước hiệu lực | Tiếp tục kiểm tra quyền nghiệp vụ |
| AS trả `active: true` nhưng `aud` sai | Token không dành cho RS này | Thường `401 invalid_token` |
| Scope thiếu dù audience đúng | Token không đủ quyền | `403 insufficient_scope` |
| AS lỗi routing/DB/timeout, không cache hợp lệ | Chưa xác minh được | Không cấp quyền; có thể `503 Service Unavailable` |
| RS còn cache hợp lệ trong TTL đã phê duyệt | Có trạng thái xác minh trước đó | Dùng đúng TTL, không kéo dài ngầm; vẫn kiểm aud/scope/quyền |

## 12. Cache, thu hồi và độ trễ khi rollback

AS hoàn tất rollback không có nghĩa mọi RS đã cập nhật ngay. Có các tầng cache cần quản lý:

- **Cache nội bộ AS:** lookup fingerprint, grant state, revocation denylist hoặc routing map.
- **RS introspection cache:** phản hồi `active: true` hoặc `active: false` từng được AS trả.
- **JWKS/config cache** nếu cùng hệ thống cũng phát JWT (không thay thế kiểm opaque token).
- **Client local token storage:** client có thể đang giữ R1 cũ, R2 mới, T1 hoặc T2; rollback server không tự đồng bộ client.

Ví dụ timeline:

| Mốc | Sự kiện | Rủi ro |
| --- | --- | --- |
| 10:00:00 | AS cấp T1 và RS cache `active: true` đến 10:00:15 | Kết quả có TTL hợp lệ |
| 10:00:04 | AS revoke T1 trong đợt rotation/fix | RS có thể chưa nhận invalidation |
| 10:00:06 | Đội vận hành rollback v2 → v1 | v1 có thể đọc cache/shard cũ |
| 10:00:09 | RS nhận T1 | Nếu còn cache cũ, có thể chấp nhận theo policy; cần SLO rõ |
| 10:00:15 | Cache hết TTL hoặc được invalidate | RS phải có xác minh mới; T1 đã revoked không được active |

TTL **15 giây chỉ để minh họa**, không phải khuyến nghị chung. **SLO thu hồi thực tế** phải tính từ lúc revoke commit đến thời điểm RS cuối cùng có thể chấp nhận token, gồm replication lag, AS cache, RS cache, event delivery và thời gian failover.

**Negative cache cũng đáng chú ý:** nếu rollback gây lỗi lookup và AS vô tình cache `active: false` cho token vốn active, client có thể bị từ chối lâu sau khi đã sửa lỗi. Đừng lưu kết quả “không tìm thấy do lỗi shard” như một **negative token state**.

## 13. Quy trình rollback rotation có kiểm soát

Một runbook thực tế nên có **điều kiện khởi động, các bước dừng, tiêu chí phục hồi và bằng chứng audit**:

### Bước 1 — Phân loại sự cố

Xác định **đối tượng** đang rotate: refresh family, access token lifecycle, client secret, lookup/routing HMAC, shard map hay signing key. Phân biệt:

- **Availability regression:** deploy mới lỗi nhưng khóa cũ vẫn an toàn.
- **Security incident:** credential cũ bị lộ, reuse detection kích hoạt hoặc grant bị user revoke.
- **Data integrity issue:** token record/replica/version không nhất quán.

Nếu đây là **security incident**, không chọn “mở lại credential cũ” làm phương án khôi phục.

### Bước 2 — Khoanh vùng thay đổi

Xác định issuer, client, token family, key version, region, shard, thời điểm cutover và cohort bị ảnh hưởng. Không xuất raw token/refresh token hoặc client secret vào ticket/chat/log. Dùng **correlation ID, event ID, fingerprint/ID nội bộ được bảo vệ**.

### Bước 3 — Dừng thay đổi mới nếu cần

Tạm dừng **cutover/reshard/rotation job** hoặc chuyển traffic đến **phiên bản tương thích**, nhưng không tắt các bước bắt buộc như **xác thực client, kiểm grant, reuse detection, revocation, audience và scope**.

Nếu không còn phiên bản tương thích an toàn, có thể tạm **từ chối refresh/introspection khi thiếu bằng chứng** thay vì phục vụ sai.

### Bước 4 — Chọn đích rollback đã kiểm chứng

Đích rollback phải đáp ứng:

- Đọc được record từ cả key/schema version đang còn hiệu lực.
- Hiểu trạng thái consumed/revoked/expired và các token đã phát trong thời gian rollout.
- Có phương án xử lý outbox/revocation/replica trước khi mở traffic.
- Không dùng khóa/secret đã bị compromise.
- Có khả năng quay trở lại rollout sau khi sửa.

### Bước 5 — Thực hiện chuyển đổi với kiểm soát version

Cập nhật **feature flag/config/code** theo thứ tự nhất quán, có canary và so sánh số liệu. Nếu đổi shard map, đảm bảo event/revoke state được reconcile. Không sửa hàng loạt `revoked_at=NULL` hoặc `consumed_at=NULL` để “sửa login”.

### Bước 6 — Kiểm thử trước khi mở rộng

Tối thiểu:

1. R1 consumed vẫn **không** refresh được.
2. R2 active (nếu hợp lệ) vẫn được xử lý đúng, hoặc được phục hồi theo phương án đã phê duyệt.
3. Grant/family revoked vẫn bị từ chối.
4. Opaque access token T2 còn hạn được introspect đúng `aud`/`scope`.
5. Token đã revoked/expired vẫn `active: false`.
6. AS timeout/shard lỗi không trở thành `active: true`.
7. Log/trace không chứa raw secret và metric có phân loại lỗi.

### Bước 7 — Xác nhận SLO và kết thúc

Theo dõi refresh success rate, `invalid_grant`, phát hiện reuse, `active:false`, `5xx`, cache hit/miss, replication lag, p95/p99, độ trễ revoke, số client phải authorization lại. Kết thúc rollback bằng **biên bản quyết định**, version triển khai, phạm vi ảnh hưởng và kế hoạch rotation lần sau.

## 14. Rollback sau khi phát hiện lộ refresh token hoặc key: không có “undo” an toàn

Giả sử R1 đã bị đánh cắp. AS phát hiện **reuse** sau khi client đã nhận R2. Khi đó:

1. Xác định family/grant liên quan theo nguồn trạng thái tin cậy.
2. Áp dụng chính sách **revoke active refresh token/family**, và xử lý các access token liên quan theo threat model.
3. Chặn tiếp tục refresh/token exchange dựa trên grant/family bị thu hồi.
4. Yêu cầu xác thực/ủy quyền lại khi phù hợp; có thể step-up hoặc reset session.
5. Kiểm tra cache introspection, replication và những RS có audience liên quan.
6. Điều tra audit/telemetry **không có raw bearer credential**.

**Không rollback bằng cách phục hồi R1 hoặc R2**. Về kỹ thuật, một trong hai token có thể “chạy được” sau khi bật lại, nhưng **không có căn cứ rằng bên nắm giữ là client thật**.

Tương tự, nếu khóa HMAC/secret cũ **bị compromise**, việc rollback về khóa đó để chữa outage có thể tiếp tục cho kẻ tấn công truy cập hoặc giả mạo. Phương án phải là **rotation/incident response mới** với vật liệu an toàn và kế hoạch revoke/reissue tương ứng.

## 15. API và lỗi cần phân biệt khi rollback

| Bối cảnh | Nguyên nhân | Phản hồi có thể dùng | Cách hiểu |
| --- | --- | --- | --- |
| AS token endpoint | Refresh token consumed/expired/revoked | `invalid_grant` | Không tự động retry R1 |
| AS token endpoint | Client secret chưa đồng bộ hoặc sai | `invalid_client` | Lỗi xác thực client, không phải quyền RS |
| AS token endpoint | Grant/client không được dùng flow | `unauthorized_client` | Không workaround bằng cách tắt validation |
| AS token endpoint | Phụ thuộc DB/shard lỗi | `5xx` phù hợp | Chưa xác định trạng thái commit nếu response mất; recovery theo thiết kế |
| RS protected API | Token bị AS từ chối sau introspection | `401 invalid_token` | Token không còn được công nhận |
| RS protected API | Token active nhưng sai audience | Thường `401 invalid_token` | Token không dành cho RS |
| RS protected API | Token active, audience đúng, thiếu scope | `403 insufficient_scope` | Lỗi phân quyền thao tác |
| RS protected API | AS introspection unavailable, không có cache hợp lệ | Có thể `503` | Không xác minh được; không fail-open |

Ví dụ lỗi refresh token đã dùng:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store

{"error": "invalid_grant"}
```

Ví dụ RS sau khi token bị revoke:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

**Đừng lộ** trạng thái token family, hệ thống shard, key version bí mật, raw access/refresh token hoặc lý do chi tiết reuse detection cho caller công khai. Nếu cần hỗ trợ người dùng, dùng correlation ID và thông báo trải nghiệm đã được phê duyệt.

## 16. Audit và chỉ số để biết rollback có thực sự an toàn

Một event rollback rotation nội bộ có thể là:

```json
{
  "event_id": "evt_rotation_rb_019",
  "event_type": "security.rotation_rollback",
  "timestamp": "2026-12-05T09:42:00Z",
  "component": "oauth-authorization-server",
  "rotation_type": "lookup_hmac_key",
  "from_version": "v2",
  "to_version": "v1-compatible",
  "reason_code": "lookup_regression",
  "security_review": "approved",
  "revoked_state_preserved": true,
  "correlation_id": "change_demo_117",
  "outcome": "completed"
}
```

Các giá trị là ví dụ. **Không chứa key material, client secret, raw access token, refresh token hay lookup HMAC**. Quyền xem audit phải được giới hạn; event cần liên kết change request và approver thực tế, không lấy chuỗi `security_review=approved` do client tự khai làm bằng chứng.

Các metric có ích:

- `refresh_rotation_attempts_total`: thành công, consumed, reuse_detected, invalid_grant, dependency_error.
- `rotation_rollback_events_total`: theo loại đối tượng và môi trường (không dùng token/key raw làm label).
- `active_refresh_tokens_per_family`: phát hiện bất biến bị vi phạm khi có nhiều thế hệ active.
- `opaque_lookup_miss_total` và `lookup_key_version_usage`: nhận biết token còn hạn bị “mất” khi đổi HMAC.
- `introspection_latency_seconds`, `active_false_total`, `unavailable_total`: phân biệt invalid token và AS outage.
- `revocation_propagation_delay_seconds`: từ commit revoke đến thời điểm RS cuối cùng chấp nhận token.
- `shard_map_version_mismatch_total`, replica lag và outbox lag khi rollback routing.
- Tỷ lệ client bị yêu cầu re-authorization sau sự cố, để đánh giá tác động UX.

Không ghi raw `Authorization` header, token, refresh secret, HMAC digest của từng credential hoặc subject ID vào **metric label**. Nếu cần đối chiếu một token trong điều tra, dùng định danh bảo vệ trong audit với retention và quyền đọc riêng.

## 17. Ma trận kiểm thử rollback rotation

| Tình huống | Kỳ vọng bảo mật |
| --- | --- |
| Refresh R1 thất bại **trước commit** | Không tạo R2 active; DB rollback atomic, không làm R1 consumed giả |
| Refresh R1 commit R2 rồi response mất | R1 vẫn consumed; recovery/authorization lại theo policy |
| Hai request refresh đồng thời trên R1 | Không có hai active successor; xử lý request trùng an toàn |
| Client retry R1 sau khi R2 được phát | Detect reuse/duplicate theo policy; không kích hoạt R1 |
| Token family revoked do reuse | Rollback binary không làm family active |
| User đã revoke grant trước rollback | Không phát token mới từ grant cũ |
| Access token T1 đã revoked, rollback DB shard | T1 vẫn inactive; không bị snapshot cũ hồi sinh |
| Access token expired, rollback code hoặc đồng hồ | Hạn token vẫn có hiệu lực theo thời gian tin cậy |
| Đổi lookup HMAC K1 → K2 | Token cũ còn hạn vẫn tra được theo version cho phép |
| Rollback lookup về K1 còn an toàn | Vẫn tìm được record K2 cần thiết; không mất revocation event |
| K1 bị compromise | Không cho phép rollback về K1 |
| Client secret S1 hết cửa sổ rotation và bị vô hiệu | Rollback client về S1 không được bypass xác thực |
| Client secret S1 vẫn còn an toàn trong cửa sổ chồng lấp | Có thể rollback config qua phê duyệt và deadline rõ |
| JWT signing key K1 bị compromise | Không bật lại xác minh chữ ký K1 để chữa outage |
| Shard A chứa trạng thái active cũ, B có revoke mới | Không route traffic về A trước reconcile/replay |
| RS cache `active:true` trước rollback/revoke | Không chấp nhận vượt TTL/invalidation SLO đã phê duyệt |
| AS introspection timeout sau rollback | RS không fail-open |
| RS nhận token active với audience API khác | Từ chối dù rotation đã được phục hồi |
| RS nhận token đủ audience nhưng thiếu scope | `403 insufficient_scope`; không lẫn với rollback lỗi |
| Ghi audit/outbox khi rollback | Có actor/approver, version, timestamp, outcome; không có raw secret |
| Khôi phục từ backup trước revoke | Reconcile/replay event trước khi phục vụ token |
| Old/new service versions chạy đồng thời | Không parse unknown state thành active; feature flag có đường an toàn |
| Rollback không thành công | Dừng mở rộng, giữ kiểm tra bảo mật và thực thi phương án fail-closed |

**Nên chạy kiểm thử theo luồng tích hợp** qua AS, token store, shard map, cache, RS, gateway và client thử nghiệm. Không dùng credential production để mô phỏng replay, và không để việc chaos test gây gián đoạn ngoài phạm vi môi trường được phép.

## 18. Tình huống xuyên suốt: rollback bản triển khai gây lỗi refresh

Giả sử AS của hệ thống `sales-portal` cấp opaque access token cho `orders-api`, scope `orders.read`, TTL 15 phút; refresh-token rotation đang bật.

| Mốc giả định | Sự kiện | Hành động đúng |
| --- | --- | --- |
| **09:00** | Client giữ R1 và T1 | R1 active, T1 có aud/scope/expiry riêng |
| **09:05** | AS triển khai v2, thêm rotation state version | Canaries kiểm tra schema và old/new version |
| **09:06** | Client refresh R1; AS commit R2/T2 | R1=consumed; R2=current; không làm lại R1 |
| **09:06:01** | Response R2 bị mất mạng | Client có thể chưa biết R2; cần recovery theo thiết kế |
| **09:07** | Error rate tăng, đội vận hành rollback v2 | Quay code/config tương thích; không restore trạng thái trước 09:06 |
| **09:08** | Version cũ gặp R1 consumed | Từ chối R1, không hợp thức hóa bằng flag active |
| **09:09** | Client cần tiếp tục truy cập | Nếu thiếu recovery an toàn, yêu cầu authorization/đăng nhập lại và cấp family mới |
| **09:10** | Một token T0 khác đã bị user revoke | Vẫn `active:false` qua introspection sau cache đủ mới |
| **09:15** | Kiểm tra SLO và kết thúc rollback | Audit, metric, ticket và kế hoạch sửa v2 |

Giải pháp nghe “nhanh” là sửa trạng thái R1 thành active, nhưng làm vậy có thể cho phép **bản sao R1 đã bị đánh cắp** hoạt động trở lại. Một lượt đăng nhập lại có thể ít thuận tiện hơn, nhưng **đúng mô hình bảo mật** khi không có giao thức recovery được phê duyệt.

## 19. Checklist triển khai trước khi bật rotation

- Định nghĩa rõ **đối tượng rotation**: refresh token, access token lifecycle, lookup/routing HMAC, client secret, signing key hay shard map.
- Tài liệu hóa **invariant**: token consumed/revoked/expired không được tự active lại chỉ vì rollback code.
- Đảm bảo **giao dịch phát hành/consume** có kiểm tra CAS/lock, uniqueness và commit trước trả raw credential.
- Tính toán tình huống **response mất sau commit**; client có single-flight và cơ chế recovery/re-authorization an toàn.
- Có kế hoạch **schema expand/contract**, backward compatibility và canary trên dữ liệu đã rotate thực tế.
- Các key có **version**, cửa sổ tương thích có giới hạn và quy trình retire sau khi token cũ hết hạn.
- Không rollback sang **khóa/secret đã compromise**; có incident plan cấp credential mới và thu hồi cũ.
- Shard map/restore rollback không bỏ sót revoke/consume event, có watermark, state version và outbox replay.
- Hợp đồng AS–RS phân biệt `active:false` với **dependency unavailable**, không fail-open.
- RS luôn kiểm tra **audience, scope, expiry, token binding nếu có và quyền tài nguyên**, bất kể deploy version nào.
- Caching introspection có TTL và SLO thu hồi; không để cache stale kéo dài sau rollback.
- HTTP lỗi `invalid_grant`, `invalid_client`, `invalid_token`, `insufficient_scope` và `503` được phân loại chính xác.
- Có runbook phê duyệt, phạm vi tác động, dừng/rollback/roll-forward, audit và metric không lộ raw token/secret.
- Có integration/negative tests với refresh race, response lost, reuse detection, key rotation, shard migration và backup restore.

### Câu hỏi tự kiểm tra

1. Khác biệt căn bản giữa **rollback một transaction chưa commit** và **rollback rotation đã commit** là gì?
2. Vì sao không nên cho refresh token R1 đã consumed trở lại active để giải quyết lỗi response mất?
3. Khi AS không biết request dùng lại R1 là retry hợp lệ hay replay của attacker, hệ thống nên ưu tiên invariant nào?
4. Vì sao rollback binary v2 → v1 có thể nguy hiểm nếu v1 không hiểu trạng thái `consumed`?
5. Nếu lookup HMAC K1 → K2 làm token cũ không tìm được, phương án khắc phục nào tốt hơn việc bỏ introspection?
6. Khi nào có thể cân nhắc quay client từ S2 về S1, và khi nào tuyệt đối không nên?
7. Tại sao rollback shard map về snapshot cũ có thể hồi sinh một token đã revoked?
8. `active:false` và AS timeout khác nhau thế nào, và RS nên trả mã lỗi gì?
9. Vì sao rollback rotation thành công ở AS chưa chắc đã có hiệu lực ngay ở RS đang cache `active:true`?
10. Khi người dùng đã thu hồi grant, rollback deployment có thể làm grant đó hoạt động trở lại không?

**Ghi nhớ:** **rollback rotation** an toàn là **khôi phục khả năng vận hành trong khi vẫn giữ lịch sử và quyết định bảo mật**. Có thể rollback code, cấu hình hoặc key routing khi chúng còn an toàn và còn tương thích; nhưng **không hồi sinh refresh token đã consumed, access token đã revoked, grant đã bị thu hồi hoặc secret bị compromise**. Trong kiến trúc opaque token, AS phải giữ trạng thái nhất quán và RS chỉ cấp quyền khi token được introspect/cached tin cậy, đúng audience, scope, thời hạn và quyền đối tượng. Nếu không có cách phục hồi an toàn, **fail-closed và yêu cầu cấp credential mới** tốt hơn rollback làm giảm an ninh.

**Tài liệu chuẩn tham khảo:**

- RFC 6749 — *The OAuth 2.0 Authorization Framework* (token endpoint, refresh token, client authentication): https://www.rfc-editor.org/rfc/rfc6749.html
- RFC 6750 — *OAuth 2.0 Bearer Token Usage* (RS errors, bearer credential): https://www.rfc-editor.org/rfc/rfc6750.html
- RFC 7009 — *OAuth 2.0 Token Revocation*: https://www.rfc-editor.org/rfc/rfc7009.html
- RFC 7662 — *OAuth 2.0 Token Introspection*: https://www.rfc-editor.org/rfc/rfc7662.html
- RFC 8707 — *Resource Indicators for OAuth 2.0*: https://www.rfc-editor.org/rfc/rfc8707.html
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security* (refresh token rotation, replay): https://www.rfc-editor.org/rfc/rfc9700.html
