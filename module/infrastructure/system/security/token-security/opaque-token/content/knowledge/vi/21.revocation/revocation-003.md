# Thu hồi bởi người dùng trong OAuth 2.0: từ ngắt kết nối ứng dụng đến vô hiệu hóa opaque token

**Thu hồi bởi người dùng** (*user-initiated revocation*) là việc **resource owner** chủ động rút quyền đã cấp cho một ứng dụng, một phiên đăng nhập hoặc một thiết bị. Ví dụ, người dùng mở trang **Ứng dụng đã kết nối**, chọn ứng dụng `sales-portal` và nhấn **Ngắt kết nối**. Từ thời điểm đó, hệ thống phải ngăn ứng dụng tiếp tục sử dụng quyền đã bị rút, theo **phạm vi thu hồi** và **độ trễ thực thi** được thiết kế.

Với **opaque access token**, giá trị bearer token không chứa thông tin hiệu lực để Resource Server (RS) tự đọc và tin cậy. Authorization Server (AS) lưu trạng thái, scope, audience, thời hạn và thông tin grant; RS xác minh qua **OAuth 2.0 Token Introspection (RFC 7662)** hoặc một cơ chế tin cậy tương đương. Khi người dùng thu hồi quyền, AS phải thay đổi **trạng thái hiệu lực** chứ không cần thay đổi chuỗi token raw. Kết quả introspection sau đó thường trở thành `{"active": false}` đối với token không còn được phép sử dụng.

Chủ đề thuộc chương **Revocation** của module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. Mục tiêu là thiết kế chức năng người dùng rút quyền **đúng phạm vi, có xác thực, có tính nhất quán, có audit**, và không bị vô hiệu hóa bởi refresh token, token exchange, introspection cache hoặc replica trễ.

> **Nguyên tắc cốt lõi:** **Người dùng rút quyền** là **quyết định nghiệp vụ và quyền sở hữu**, còn **RFC 7009 Token Revocation** định nghĩa **giao thức để OAuth client yêu cầu AS thu hồi một token**. Hai luồng có thể phối hợp nhưng **không phải cùng một endpoint** và không được lẫn quyền của người dùng với quyền của client.

## 1. Người dùng đang thu hồi cái gì?

Trong một sản phẩm, nút “Thu hồi” có thể mang nhiều nghĩa. Phải xác định rõ **đối tượng, phạm vi ảnh hưởng và kết quả** trước khi triển khai:

| Hành động trong giao diện | Đối tượng cần vô hiệu hóa | Kết quả mà người dùng mong đợi |
| --- | --- | --- |
| **Đăng xuất thiết bị này** | Session/refresh-token family trên một thiết bị, cùng access token liên quan theo policy | Thiết bị hiện tại không tiếp tục dùng phiên đó |
| **Đăng xuất tất cả thiết bị** | Tất cả phiên/token family thuộc tài khoản trong phạm vi định nghĩa | Không còn phiên đăng nhập cũ hoạt động |
| **Ngắt kết nối ứng dụng X** | Authorization grant/consent giữa user và OAuth client X, các token phát sinh từ grant | X không còn quyền tiếp tục truy cập dữ liệu đã rút |
| **Rút một quyền nhạy cảm** | Scope/quyền được đồng ý, và token có quyền đó | Ứng dụng không tiếp tục thực hiện thao tác đã rút |
| **Thu hồi một access token cụ thể** | Chỉ token T1 hoặc thêm các token liên quan theo chính sách | T1 không còn được AS công nhận |
| **Khóa tài khoản vì nghi bị xâm nhập** | User policy, phiên, refresh, access token và luồng cấp token mới theo phạm vi | Chặn truy cập cho đến khi xử lý an ninh |

Không nên đặt một nút **“Ngắt kết nối”** rồi chỉ xóa cookie của trình duyệt. Cookie của client và OAuth grant ở AS là những đối tượng khác nhau. Nếu refresh token còn hiệu lực, ứng dụng có thể xin access token mới ngay sau khi user tưởng đã rút quyền.

**Phạm vi thu hồi cần hiện rõ trong UX**: một thiết bị, một OAuth client, một authorization grant, một nhóm scope hay tất cả phiên. Với chức năng nhạy cảm, hiển thị **tên ứng dụng, những quyền đang có, thiết bị/phiên liên quan và hậu quả**; không dựa vào lựa chọn mơ hồ như “xóa token” mà người dùng khó hiểu.

## 2. Phân biệt user revocation, RFC 7009, logout và hết hạn

| Khái niệm | Ai khởi động? | Hành vi chính | Không đồng nghĩa với |
| --- | --- | --- | --- |
| **User-initiated consent/grant revocation** | Người dùng đã được xác thực qua giao diện hoặc luồng chính sách được ủy quyền | AS rút quyền grant, xử lý các token liên quan | Chỉ xóa token trong trình duyệt |
| **Token Revocation (RFC 7009)** | **OAuth client** gửi token đến revocation endpoint đã bảo vệ | AS vô hiệu hóa token theo chính sách và có thể ảnh hưởng grant/token liên quan | Endpoint tiêu chuẩn để user liệt kê và xóa mọi grant |
| **Logout** | Người dùng/client | Kết thúc session ở client hoặc IdP tùy giao thức | Tự động thu hồi tất cả OAuth access/refresh token |
| **Expiration** | Điều kiện thời gian do AS áp dụng | Token hết hiệu lực khi hết TTL | Chủ động rút quyền ngay khi user yêu cầu |
| **Suspension** | Chính sách nội bộ của AS/RS | Tạm khóa việc chấp nhận token | Thu hồi vĩnh viễn không thể resume |
| **Token invalidation do AS** | AS/hệ thống bảo mật | Chủ động vô hiệu token khi có rủi ro | Bằng chứng user đã tự nhấn nút thu hồi |

**RFC 7009** quy định AS **MUST hỗ trợ thu hồi refresh token** và **SHOULD hỗ trợ thu hồi access token**. Nó không áp đặt một giao diện người dùng chung, không yêu cầu nút “Ngắt kết nối” phải gọi HTTP trực tiếp với raw token từ trình duyệt, và không mặc nhiên quyết định **phạm vi cascade** của mọi hệ thống.

Đối với sản phẩm có trang **Quản lý ứng dụng được cấp quyền**, có thể dùng một **API quản trị grant nội bộ** để xử lý quyết định của user. API này cần xác thực chính user, kiểm tra quyền sở hữu grant, bảo vệ CSRF và thực hiện thay đổi trạng thái bền vững. Sau đó AS áp dụng các ràng buộc đến những access/refresh token thuộc grant tương ứng.

## 3. Các thực thể phải phân biệt trước khi thiết kế thu hồi

Một OAuth flow có thể tạo ra nhiều đối tượng cùng tồn tại:

| Thực thể | ID minh họa | Vai trò |
| --- | --- | --- |
| **Resource owner** | `user-123` | Chủ thể đã cấp hoặc có quyền rút authorization |
| **OAuth client** | `sales-portal` | Ứng dụng được cấp quyền |
| **Authorization grant/consent** | `grant-907` | Quan hệ ủy quyền giữa user, client và phạm vi đã chấp thuận |
| **Login/session** | `session-42` | Phiên của người dùng tại client/AS, không luôn trùng grant |
| **Refresh-token family** | `family-18` | Chuỗi refresh token được thay thế/rotation theo grant hoặc session |
| **Opaque access token** | `T1`, `T2` | Bearer credential dùng tại RS, được ràng buộc scope/audience/exp |
| **Resource Server** | `orders-api` | API thực thi xác minh token và quyền dữ liệu |

Ví dụ cùng một grant `grant-907` có thể có **T1** sắp hết hạn, **T2** vừa được cấp nhờ refresh và **R2** là refresh token hiện tại. Nếu người dùng chỉ thu hồi **T1**, **R2 vẫn có thể được dùng để xin T3** nếu chính sách không thu hồi grant/family. Nếu mục tiêu là “ngắt kết nối ứng dụng”, điều đó thường **chưa đủ**.

Ngược lại, nếu user chỉ muốn **đăng xuất thiết bị A** nhưng hai thiết bị A/B dùng grant/phiên tách biệt, không nên tự động xóa cả B nếu giao diện không nói rõ.

## 4. Luồng người dùng ngắt kết nối ứng dụng

Giả sử người dùng đã cho `sales-portal` quyền `orders.read` tại `orders-api`. Một luồng có kiểm soát:

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant UI as Trang quản lý quyền
    participant BE as Backend quản trị
    participant AS as Authorization Server
    participant DB as Grant/Token Store
    participant RS as Resource Server
    U->>UI: Chọn sales-portal → Ngắt kết nối
    UI->>BE: POST /me/authorizations/grant-907/revoke
    BE->>BE: Xác thực user, CSRF, kiểm tra ownership, policy
    BE->>AS: Yêu cầu quản trị thu hồi grant-907 qua kênh tin cậy
    AS->>DB: Transaction: revoke grant + chặn refresh + ghi outbox
    DB-->>AS: Commit thành công, state_version tăng
    AS-->>BE: Revocation committed + audit/correlation ID
    BE-->>UI: Xác nhận quyền đã bị rút tại AS
    Note over AS,RS: Invalidation/TTL cache ảnh hưởng độ trễ thực thi
    U->>UI: Xem trạng thái đã ngắt kết nối
    RS->>AS: Introspect token cũ sau khi cache hết hạn
    AS-->>RS: active=false
    RS-->>RS: Từ chối truy cập token cũ
```

**Đây là luồng quản trị do sản phẩm thiết kế**, **không phải định dạng request tiêu chuẩn của RFC 7009**. End-user UI không cần cầm raw access token hoặc refresh token của tất cả ứng dụng đã kết nối. Backend gửi **grant ID đã được xác minh quyền sở hữu** tới dịch vụ quản trị đáng tin cậy.

Nếu dịch vụ quản trị là một thành phần trong AS, không cần một network call riêng. Dù kiến trúc nào, **đừng công bố “đã thu hồi thành công” khi giao dịch trạng thái chưa commit**. Nếu AS ghi trạng thái đã commit nhưng event invalidation còn đang chuyển tiếp, UI có thể nói “Đã rút quyền tại hệ thống cấp quyền; hiệu lực trên những request đang xử lý có thể chậm theo chính sách cache”, thay vì hứa **mọi API dừng ngay lập tức** khi chưa có bằng chứng.

## 5. Trước khi thu hồi: xác thực và xác minh quyền của người dùng

API thu hồi mang đặc quyền bảo mật: một attacker không được phép khiến người khác bị đăng xuất hoặc mất quyền bằng cách đoán `grant_id`.

Các lớp kiểm soát cần có:

1. **Xác thực user** bằng session/credential tin cậy; không tin `user_id` trong JSON body.
2. **Authorization theo ownership**: `grant.subject_id` phải thuộc user đã xác thực (hoặc quyền delegated/admin được xét riêng).
3. **Bảo vệ CSRF** đối với endpoint dùng cookie/session trình duyệt; dùng POST có state-changing semantics, anti-CSRF token hoặc cơ chế chống CSRF phù hợp; cookie có `SameSite` chỉ là một lớp bổ sung.
4. **Không thay đổi trạng thái qua GET**: link preview, crawler hoặc prefetch không được khiến user vô tình thu hồi.
5. **Step-up authentication** cho thao tác rủi ro cao, ví dụ “đăng xuất tất cả thiết bị”, thay đổi quyền bảo mật quan trọng, theo threat model.
6. **Chống IDOR/BOLA**: client không được xem/sửa grant của chủ thể khác chỉ bằng cách đổi ID trong URL.
7. **Rate limit và audit** khi có request bất thường, bao gồm nhiều lần sai grant ID hoặc lặp thao tác hàng loạt.
8. **Không lộ raw bearer token** qua trang web, URL, HTML, analytics hoặc response của API quản trị.

Một lỗi nghiêm trọng là:

```http
POST /me/authorizations/grant-OTHER/revoke HTTP/1.1
Host: auth.example.test
Cookie: session=<session-cua-user-A>
Content-Type: application/json

{"user_id": "user-B", "revoke": true}
```

Nếu backend chỉ tin `user_id` trong body, user A có thể thu hồi grant của B. Cách đúng là lấy user từ **session đã xác thực**, tra grant và kiểm tra quyền theo DB/policy trước khi thực hiện thao tác.

## 6. Mô hình dữ liệu để thu hồi đúng phạm vi

Một AS có thể duy trì ba tập dữ liệu logic: **grant**, **refresh family** và **access token records**.

```text
oauth_grants
  grant_id, subject_id, client_id, approved_scopes, audiences,
  status, created_at, revoked_at, state_version

refresh_families
  family_id, grant_id, session_id, status, last_rotation, revoked_at

opaque_access_tokens
  token_lookup_key, grant_id, family_id, client_id, subject_id,
  aud, scopes, issued_at, expires_at, revoked_at, state_version
```

Không cần lưu raw token ở dạng plaintext chỉ để tìm token theo grant: AS có thể dùng lookup fingerprint/HMAC và index theo `grant_id`/`family_id`. Những quan hệ và index này được quản lý **phía AS**. RS không được biết vị trí lưu token vật lý.

**Một mô hình trạng thái hiệu lực:**

```text
effective_active(token) =
    token_record_found
    AND now < token.expires_at
    AND token.revoked_at IS NULL
    AND grant.status == "active"
    AND family/session policy still allows use
    AND client/subject/resource policies still allow use
```

Đây là biểu thức khái niệm, không phải tất cả điều kiện của RFC 7662. Nếu token đã được cấp nhưng `grant.status=revoked`, AS phải xác định token **không còn active** theo chính sách; chỉ kiểm tra `token.revoked_at IS NULL` mà bỏ qua grant sẽ khiến chức năng “Ngắt kết nối” không hiệu quả.

Một grant **có thể** được thiết kế chỉ cho một scope/resource, hoặc chứa nhiều scope và audience. Nếu user chỉ rút `orders.write` nhưng vẫn cho `orders.read`, AS phải xác định cách **thay thế grant hoặc phát hành token phạm vi hẹp mới**; không để các access token cũ tiếp tục có `orders.write` mà không có kiểm soát online nhất quán.

## 7. Thiết kế thu hồi grant theo giao dịch và idempotency

Giả sử API nội bộ nhận `grant_id`. Một cách quản lý an toàn là **khóa bản ghi grant khi cập nhật**, và cho tất cả luồng **refresh/issuance** kiểm tra cùng nguồn trạng thái.

```sql
-- Mã minh họa, không chạy nguyên văn ngoài giao dịch đã bảo vệ.
BEGIN;

-- grant_id phải được tìm theo subject của user ĐÃ XÁC THỰC.
SELECT grant_id, status, state_version
FROM oauth_grants
WHERE grant_id = :grant_id
  AND subject_id = :authenticated_subject_id
FOR UPDATE;

-- Nếu không tìm thấy: từ chối hoặc phản hồi không tiết lộ ownership
-- theo policy. Nếu đã revoked: thao tác có thể idempotent.
UPDATE oauth_grants
SET status = 'revoked',
    revoked_at = COALESCE(revoked_at, CURRENT_TIMESTAMP),
    state_version = state_version + 1
WHERE grant_id = :grant_id
  AND subject_id = :authenticated_subject_id
  AND status = 'active';

-- Trong cùng transaction: cập nhật các trạng thái family phù hợp
-- hoặc bảo đảm mọi refresh đều kiểm grant hiện tại trước khi phát token.
UPDATE refresh_families
SET status = 'revoked',
    revoked_at = COALESCE(revoked_at, CURRENT_TIMESTAMP)
WHERE grant_id = :grant_id
  AND status = 'active';

-- Chỉ chạy INSERT khi UPDATE oauth_grants thực sự đổi active -> revoked.
-- Đảm bảo event_id idempotent theo request; không phát lại cho retry đã revoked.
-- Ghi outbox/audit event bền vững trong cùng transaction;
-- worker khác chuyển thông báo invalidation sau commit.
INSERT INTO auth_outbox (event_id, grant_id, event_type, created_at)
VALUES (:event_id, :grant_id, 'authorization.grant_revoked', CURRENT_TIMESTAMP);

COMMIT;
```

**Đây là SQL giả lập một giao dịch**, chưa phải endpoint production. AS cần kiểm tra **rows affected**, phân biệt grant không thuộc user/không tồn tại, tạo `event_id` ổn định qua retry, không ghi event sai sau khi đã revoked và có phương án rollback/recovery. Nếu token store và refresh family nằm trên nhiều shard, transaction ở trên **không thể tự bảo đảm atomicity xuyên database**; cần state machine có recovery, grant gate có consistency phù hợp hoặc cơ chế giao dịch phân tán được đánh giá.

**Idempotent** không có nghĩa bỏ qua authorization. Lặp lại một request hợp lệ cho cùng grant đã revoked nên không khôi phục grant, không tạo thêm token và không gây cascade bất định. Nhưng request từ user khác vẫn phải bị từ chối, kể cả grant đã revoked.

### Chống race condition với refresh

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant AS as Authorization Server
    participant DB as Grant/Refresh Store
    participant C as OAuth client
    U->>AS: Thu hồi grant G
    C->>AS: Refresh R1 gần cùng thời điểm
    AS->>DB: Lock/CAS G trước khi quyết định refresh
    alt Revoke commit trước
        DB-->>AS: G.status=revoked
        AS-->>C: Từ chối refresh; không cấp T2
    else Refresh commit trước
        AS-->>C: Có thể T2 vừa được cấp
        AS->>DB: Revoke G ngay sau đó
        Note over DB: G revoked làm T2 inactive khi kiểm tra đủ mới
    end
    AS-->>U: Xác nhận sau commit
```

Nếu refresh và revoke chạy đồng thời trên những node khác nhau, **không được** chỉ dựa vào một bản cache `grant.status=active` không có version. Thiết kế phải đảm bảo thứ tự rõ ràng, không có token mới được coi hợp lệ **sau khi** grant đã bị thu hồi theo điểm commit có thẩm quyền.

## 8. RFC 7009: client thực hiện token revocation qua HTTPS

Đây là luồng **khác** với API user tự quản lý grant. Khi OAuth client **có token mà nó được cấp**, client có thể gọi revocation endpoint của AS:

```http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-hop-le-cua-oauth-client>
Content-Type: application/x-www-form-urlencoded

token=opq_demo_R1&token_type_hint=refresh_token
```

Các giá trị chỉ là ví dụ. **Request body** là `application/x-www-form-urlencoded`; `token` là tham số bắt buộc, `token_type_hint` là tùy chọn với các gợi ý như `access_token` hoặc `refresh_token`. Phương thức xác thực client có thể là `client_secret_basic` hoặc cơ chế phù hợp khác với loại client và chính sách AS.

**Quy tắc quan trọng từ RFC 7009:**

1. Client phải kết nối **HTTPS** tới revocation endpoint đáng tin cậy.
2. AS kiểm tra credential của confidential client và xác minh token thuộc client đang yêu cầu; **không cho client A thu hồi tùy tiện token của B**.
3. `token_type_hint` chỉ giúp tìm token nhanh hơn; gợi ý sai **không tự chứng minh token không tồn tại**.
4. Khi token đã được thu hồi thành công **hoặc** token không hợp lệ/không còn tồn tại, AS trả **HTTP 200** theo đặc tả; client không phân biệt tồn tại/không tồn tại bằng phản hồi này.
5. Nếu token **refresh** bị thu hồi và AS hỗ trợ access token revocation, AS **SHOULD** cũng vô hiệu các access token dựa trên cùng grant. Khi thu hồi **access token**, AS **MAY** thu hồi refresh token liên quan tùy policy.
6. Nếu AS trả **503**, client phải giả định token **có thể vẫn còn hiệu lực** và retry sau một khoảng hợp lý; `Retry-After` có thể được cung cấp.

Phản hồi thành công điển hình:

```http
HTTP/1.1 200 OK
Cache-Control: no-store
```

**Không suy luận** `200 OK` từ revocation endpoint nghĩa là mọi RS đã xóa cache và từ chối token ngay tại cùng mili-giây. RFC 7009 ghi nhận **propagation delay** giữa AS và các thành phần khác. Client không được tiếp tục dùng token sau khi đã nhận phản hồi thu hồi thành công.

### 8.1. Tại sao user không nên gọi trực tiếp RFC 7009 để “ngắt kết nối” ứng dụng khác?

Trang quản lý quyền của AS thường **không có** raw refresh token của mọi ứng dụng theo cách phù hợp để chuyển cho browser. User cũng không phải **OAuth client đang sở hữu token** đó. Nếu cố ép user UI gửi `client_secret` của các bên thứ ba hoặc toàn bộ token raw để gọi `/revoke`, thiết kế có thể làm lộ credential và phá ranh giới tin cậy.

Giải pháp: UI xác thực resource owner → backend xác minh ownership → **AS thu hồi grant/consent bằng chức năng quản trị có kiểm soát** → introspection và token endpoint áp dụng trạng thái mới.

## 9. Phạm vi cascade: access token, refresh token và grant

Một quyết định thu hồi cần định nghĩa rõ các token bị ảnh hưởng:

| User muốn | Nếu chỉ thu hồi T1 | Thiết kế nên xét |
| --- | --- | --- |
| **Không cho phiên A dùng nữa** | R1 có thể xin T2 | Chặn refresh family của A và access token của family theo policy |
| **Ngắt ứng dụng X hoàn toàn** | X có thể có R1/R2 và nhiều access token | Thu hồi grant/consent của X, chặn refresh/cấp lại và vô hiệu token theo grant |
| **Rút scope `orders.write`** | T1 có thể vẫn chứa scope cũ | Thu hồi token có quyền cũ hoặc dùng policy thời gian thực; phát token hẹp theo grant mới |
| **Ngắt tất cả ứng dụng** | Mỗi ứng dụng có grant riêng | Xác định tất cả grant thuộc user và xử lý từng grant an toàn, có audit |
| **Khóa tài khoản do rủi ro** | Client khác có thể còn token | Áp dụng user policy tại AS, chặn grant/refresh/issuance theo phạm vi và kiểm quyền RS |

**Không có quy tắc OAuth chung rằng thu hồi một access token phải luôn thu hồi tất cả refresh token hoặc mọi client của user.** RFC 7009 cho phép chính sách cascade khác nhau; thiết kế UX phải khớp với thực tế.

### Thu hồi grant là một cách bảo vệ mạnh

Nếu mọi lần **introspection** và **refresh** đều tham chiếu trạng thái grant đáng tin cậy, việc chuyển `grant.status=revoked` có thể vô hiệu hóa cả tập token mà không phải cập nhật hàng triệu access-token record ngay lập tức. Đây là **quyết định kiến trúc**, không phải field chuẩn RFC 7009.

Nhưng phải bảo đảm:

- AS không trả `active: true` từ cache nội bộ khi grant đã revoked.
- Refresh/token exchange không phát token mới từ grant bị thu hồi.
- RS nhận thay đổi qua introspection/cache invalidation trong SLO thu hồi.
- Các issuer, region, replica và token family có cùng cách xác định grant hiệu lực.

Nếu có token được cấp bởi **grant khác hợp lệ** cho cùng user/client, không tự động vô hiệu token đó trừ khi UX/policy tuyên bố phạm vi rộng hơn.

## 10. Introspection sau khi người dùng thu hồi

Một RS nhận yêu cầu với opaque token T1 và hỏi AS qua **RFC 7662**:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-rs-da-dang-ky>
Content-Type: application/x-www-form-urlencoded

token=opq_demo_T1&token_type_hint=access_token
```

AS phải xác thực và phân quyền **introspection caller**, tra token từ kho tin cậy, kiểm tra `expires_at`, `revoked_at` và **trạng thái grant/user/client** thích hợp. Với T1 thuộc grant đã bị user thu hồi:

```json
{
  "active": false
}
```

Theo RFC 7662, phản hồi `active: false` là lựa chọn thích hợp cho token không còn hoạt động, không tồn tại hoặc token mà RS không được phép biết thông tin. **Không trả thêm lý do “user vừa thu hồi” hay nội dung nhạy cảm không cần thiết** cho caller.

Khi token còn hoạt động, một AS có thể trả:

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

`scope`, `aud`, `exp`... là metadata **tùy chọn theo RFC 7662**, nhưng RS phải có đủ bằng chứng theo hợp đồng để kiểm audience, scope và quyền tài nguyên. `active: true` **không phải** quyền truy cập mọi API và mọi record.

### Lỗi hạ tầng không phải token bị thu hồi

Nếu AS timeout hoặc DB grant không truy cập được, RS **không nhận được quyết định xác minh đáng tin**. Đừng phản hồi `active: false` giả thay vì báo lỗi dependency; càng không bao giờ suy ra `active: true` để duy trì availability. Khi không có cache xác minh **còn hạn và được phê duyệt**, RS không cho truy cập, có thể phản hồi `503 Service Unavailable`.

## 11. Cache introspection và độ trễ thu hồi

Sự khác biệt lớn nhất giữa **trạng thái ở AS** và **trạng thái RS đang sử dụng** là **cache**:

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant AS as Authorization Server
    participant RS as Resource Server
    participant C as OAuth client
    C->>RS: Bearer T1
    RS->>AS: Introspect T1
    AS-->>RS: active=true, aud, scope, exp
    Note over RS: Cache active=true theo TTL đã phê duyệt
    U->>AS: Thu hồi grant G của ứng dụng C
    AS->>AS: G.status=revoked, commit
    C->>RS: Bearer T1 lần nữa
    Note over RS: Có thể còn cache active cũ
    RS-->>C: Quyết định theo cache còn TTL và quyền dữ liệu
    Note over RS: Cache hết TTL hoặc được invalidate
    C->>RS: Bearer T1
    RS->>AS: Introspect lại
    AS-->>RS: active=false
    RS-->>C: 401 invalid_token
```

Ví dụ với TTL **10 giây chỉ để minh họa**:

| Mốc | AS | RS có thể quan sát |
| --- | --- | --- |
| 10:00:00 | Grant còn active | RS introspect T1, cache `active: true` đến 10:00:10 |
| 10:00:04 | User thu hồi grant; AS commit | RS có thể chưa nhận invalidation |
| 10:00:07 | AS đã coi T1 inactive | RS có thể còn cache cũ theo policy |
| 10:00:10 trở đi | Grant vẫn revoked | RS hết TTL hoặc nhận invalidation, cần từ chối T1 |

**Không hứa thu hồi tức thời chỉ vì API quản trị trả thành công.** Hãy có **SLO thu hồi** cụ thể, ví dụ “token không còn được chấp nhận quá giới hạn X sau khi revoke commit”; X phải được xác định từ yêu cầu nghiệp vụ và threat model, **không mặc định lấy 10 giây**.

Độ trễ nhận biết có thể gồm:

- RS introspection cache dương (`active: true`).
- Cache trạng thái **grant** tại AS.
- Replication lag giữa primary/replica của token/grant store.
- Event invalidation trễ, mất, hoặc service không nhận được.
- Đồng hồ lệch và nhiều region.

Một cơ chế **push invalidation** hoặc **grant revocation epoch/version** có thể giảm trễ. Nhưng nếu event mất, RS cần fallback theo TTL/kiểm tra trực tuyến; không dựa vào event một lần mà không có replay/reconciliation.

### Khi user thu hồi ứng dụng nhiều thiết bị

Mọi RS cùng audience của các token bị ảnh hưởng phải áp dụng cùng SLO. Nếu RS A đã từ chối T1 nhưng RS B vẫn dùng cache cũ quá thời hạn cam kết, đó là lỗi thực thi revocation trên toàn hệ thống, không phải user đã “thu hồi một nửa” theo hợp đồng UX.

## 12. Trạng thái grant và token trong hệ thống nhiều node/shard

Giả sử access-token store phân vùng theo HMAC fingerprint còn grant store phân vùng theo `grant_id`. Khi user thu hồi G, token T1 có thể ở shard A và T2 ở shard B.

**Cách đánh giá hiệu lực:** AS route token tới bản ghi token, lấy `grant_id`, rồi **kiểm tra trạng thái grant mới nhất đủ tin cậy** trước khi trả `active: true`. Đây là một cách tránh cập nhật đồng thời từng token record nhưng sẽ tạo thêm lookup/latency.

Nếu hệ thống denormalize `grant_status` vào token store để giảm lượt đọc, phải có cơ chế:

1. Phát sự kiện `grant.revoked` có **version** sau khi commit.
2. Không để trạng thái bản sao cũ ghi đè sự kiện revoke mới hơn.
3. Có watermark/replay và xử lý idempotent khi message đến trùng/out of order.
4. Kiểm tra hiệu lực trên nguồn authoritative khi replica/outbox không đáp ứng SLO.
5. Không cho refresh/token exchange chạy từ grant mà node đó chỉ nhìn thấy `active` cũ.

**Độ sẵn sàng không được đổi lấy fail-open**: nếu AS mất liên hệ với shard quản lý grant, không được trả `active: true` chỉ dựa trên token record từng hoạt động. Nếu cần áp dụng ngoại lệ cache còn TTL theo policy, phải giới hạn rõ ràng và đo chặt độ trễ.

## 13. User thu hồi quyền nhưng client vẫn còn refresh token?

Đây là phép thử bắt buộc: **user nhấn “Ngắt kết nối”, client thử refresh ngay sau đó**.

Nếu AS chỉ thu hồi **access token T1**:

```text
User revokes T1
  → T1 inactive
  → refresh token R1 vẫn active
  → client refresh R1
  → AS có thể phát hành T2
  → client tiếp tục truy cập bằng T2
```

Nếu ý định của user là **rút authorization grant**, thiết kế đúng phải chặn:

- **Refresh** từ R1/R2 và mọi token family thuộc phạm vi grant.
- **Token exchange** dựa trên token nguồn/ủy quyền đã bị thu hồi, nếu AS hỗ trợ RFC 8693.
- **Phát hành lại bằng grant/consent cũ** mà không có quyết định ủy quyền mới.
- **Introspection** của các access token cũ thuộc grant.

Khi user sau này **kết nối lại ứng dụng**, AS phải thực hiện **một authorization grant mới hoặc quy trình cấp quyền mới theo chính sách**, không “resume” các bearer token đã revoked. Đừng tạo đường phục hồi access token cũ sau khi user đổi ý.

## 14. User interface và thông báo trạng thái chính xác

Một UX an toàn cần vừa **dễ hiểu** vừa **không hứa sai**:

| Thời điểm | Có thể hiển thị | Không nên hiển thị |
| --- | --- | --- |
| Trước khi user xác nhận | “Ngắt kết nối sales-portal; ứng dụng sẽ cần được cấp quyền lại để truy cập dữ liệu.” | “Đăng xuất tất cả thiết bị” nếu chỉ thu hồi một grant |
| Khi đang gửi request | Trạng thái chưa xác định; khóa nút gửi trùng và cung cấp correlation ID | “Đã thu hồi” trước khi nhận bằng chứng commit |
| Sau commit tại AS | “Đã rút quyền truy cập của sales-portal.” Có thể kèm lưu ý độ trễ hiệu lực theo chính sách | “Mọi request đã dừng tức thì” khi chưa xác minh RS/cache |
| Khi AS trả lỗi/unavailable | “Chưa xác nhận thu hồi; vui lòng thử lại hoặc kiểm tra trạng thái.” | “Đã thu hồi thành công” chỉ vì frontend xóa dữ liệu |
| Khi user muốn kết nối lại | Bắt đầu flow cấp quyền mới theo chính sách | Tự kích hoạt lại token/refresh token cũ |

**Không bắt người dùng cung cấp raw access token, refresh token hoặc client secret** để thực hiện hành động trong trang quản lý quyền. User nên chỉ nhìn thấy tên ứng dụng, biểu tượng đã xác minh, scope dễ hiểu, thời gian cấp quyền và thiết bị liên quan ở mức dữ liệu cần thiết.

Một ứng dụng OAuth có thể cần **xử lý các yêu cầu đang thực hiện** ở thời điểm revoke. Nếu thao tác chuyển tiền hoặc ghi dữ liệu nhạy cảm đang giữa chừng, phải có **kiểm soát nghiệp vụ/giao dịch** phù hợp; việc revoke token không tự “rollback” mọi thao tác đã commit.

## 15. HTTP status: revocation endpoint khác RS API

| Vị trí | Tình huống | Phản hồi/ý nghĩa |
| --- | --- | --- |
| **RFC 7009 revocation endpoint** | Client hợp lệ thu hồi token hoặc gửi token không còn hợp lệ | **HTTP 200**, tránh làm lộ khác biệt |
| **RFC 7009 revocation endpoint** | Client authentication thất bại hoặc request bị từ chối | Lỗi OAuth thích hợp, không phải 200 thành công |
| **RFC 7009 revocation endpoint** | Token thuộc loại AS không hỗ trợ thu hồi | Có thể báo `unsupported_token_type` |
| **RFC 7009 revocation endpoint** | AS không sẵn sàng | **HTTP 503**; client giả định token vẫn còn tồn tại và retry hợp lý |
| **API quản trị user** | User chưa xác thực | `401` theo cơ chế xác thực UI/API |
| **API quản trị user** | User không sở hữu grant | `403` hoặc `404` theo chính sách chống enumeration |
| **API quản trị user** | Grant của user đã revoked | Phản hồi idempotent phù hợp; không tái kích hoạt |
| **RS protected resource** | AS introspection trả `active: false` | Thường `401 invalid_token` |
| **RS protected resource** | Token active nhưng thiếu scope | `403 insufficient_scope` |
| **RS protected resource** | AS introspection timeout và không có cache hợp lệ | Không cấp quyền; có thể `503` |

Ví dụ RS từ chối T1 sau user thu hồi:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

Không công bố `revocation_reason=user_disconnected_sales_portal` hoặc trạng thái tài khoản chi tiết trong lỗi công khai. Các lý do nội bộ được ghi trong audit có kiểm soát, không nằm trong body lỗi cung cấp cho mọi caller.

## 16. Audit: chứng minh ai thu hồi gì, lúc nào

Một hành động thu hồi bởi người dùng cần **bằng chứng có cấu trúc**, không ghi nguyên token:

```json
{
  "schema_version": 1,
  "event_id": "evt_demo_021",
  "event_type": "authorization.grant_revoked",
  "timestamp": "2026-12-05T09:30:00Z",
  "actor_type": "resource_owner",
  "actor_ref": "user-ref-123",
  "client_id": "sales-portal",
  "grant_ref": "grant-ref-907",
  "scope_of_revocation": "entire_grant",
  "reason_code": "user_disconnected_app",
  "state_version": 9,
  "correlation_id": "req_demo_022",
  "outcome": "committed"
}
```

Không có `access_token`, `refresh_token`, `Authorization` header hoặc client secret trong event trên. Những ID như `actor_ref`/`grant_ref` cần là định danh nội bộ/giả danh, được phân quyền truy cập và lưu theo retention policy.

Đội vận hành nên đo:

- `user_grant_revocations_total` theo loại hành động và client category đã kiểm soát.
- `grant_revocation_commit_duration_seconds`, tỉ lệ lỗi và retry.
- Số lần **refresh bị từ chối sau revoke**, phát hiện client còn retry liên tục.
- `introspection_active_false_total` và **RS acceptance after revoke** theo phạm vi sự kiện điều tra có kiểm soát.
- Độ trễ **revoke commit → lần cuối token cũ được RS chấp nhận** so với SLO.
- Outbox/invalidation delivery lag, retry, dead-letter queue, replica lag và cache TTL vi phạm.

**Không gắn raw token, grant ID, email hoặc subject ID vào metric label**. Metric dùng nhãn có cardinality kiểm soát; audit có định danh phục vụ điều tra nhưng phải hạn chế quyền đọc.

## 17. Các rủi ro bảo mật hay gặp khi user tự thu hồi

| Lỗi thiết kế | Hậu quả | Biện pháp |
| --- | --- | --- |
| Chỉ xóa localStorage/cookie tại client | AS vẫn cho phép token/refresh, client khác vẫn truy cập | Thu hồi grant/credential ở AS |
| Chỉ thu hồi access token T1 | Refresh token R1 có thể cấp T2 | Thu hồi grant hoặc token family theo phạm vi |
| Dùng GET `/revoke?token=...` | Token lộ qua URL/log; GET dễ bị prefetch/CSRF | POST, body được bảo vệ, không để raw token trong URL |
| User portal trực tiếp gọi RFC 7009 thay client khác | Lẫn danh tính client/user và làm lộ secret | API quản trị grant thuộc AS, kiểm tra ownership |
| Tin `grant_id` và `user_id` do body tự khai | User A có thể thu hồi quyền của user B | Derive identity từ session, kiểm tra quyền theo DB |
| Không bảo vệ CSRF | Trình duyệt user có thể bị ép thu hồi ngoài ý muốn | Anti-CSRF, POST và session/cookie policy phù hợp |
| API trả thành công trước commit | UI xác nhận sai, grant vẫn active | Commit bền vững trước success |
| Refresh và revoke không đồng bộ | Token mới cấp sau quyết định revoke | Transaction/CAS/grant lock, version/epoch |
| RS cache active không bị giới hạn | Token bị thu hồi vẫn truy cập quá SLO | TTL, invalidation và đo độ trễ |
| Replica/region lưu trạng thái cũ | Introspection có thể trả active sau revoke | Read consistency và replay revocation |
| Thu hồi nhầm toàn bộ user khi chỉ muốn một thiết bị | Gây mất quyền ngoài ý muốn | Scope revocation rõ ràng, version và UX xác nhận |
| “Kết nối lại” bằng cách hồi sinh token revoked | Bearer token từng lộ có thể được dùng trở lại | Authorization mới, token mới |
| Log raw token khi debug lỗi revoke | Credential tiếp tục lộ dù đã thao tác bảo mật | Redaction và quyền truy cập log |

**Một token đã bị thu hồi không nên được “undo” bằng cách gỡ cờ `revoked_at`**. Nếu user muốn cấp lại quyền, ứng dụng phải đi qua luồng ủy quyền mới và nhận credential mới.

## 18. Tình huống thực tế: user ngắt ứng dụng khi nhiều token đang lưu hành

Giả sử user `user-123` đã cấp grant G cho `sales-portal`:

```text
Grant G
  client=sales-portal
  subject=user-123
  scope=orders.read
  audience=orders-api
  status=active
  |
  +-- Refresh family F: R2 hiện tại
  +-- Access token T1: cấp lúc 10:00, hết hạn 10:15
  +-- Access token T2: cấp lúc 10:03, hết hạn 10:18
```

Các mốc giả định:

| Thời điểm | Sự kiện | Kỳ vọng |
| --- | --- | --- |
| **10:00** | Client được cấp T1 + refresh family F | RS chỉ chấp nhận theo audience/scope/quyền |
| **10:03** | Client refresh hợp lệ, AS cấp T2 | T2 có grant G và metadata riêng |
| **10:04** | User vào trang ứng dụng đã kết nối | UI hiển thị G và phạm vi thu hồi |
| **10:05:00** | User nhấn **Ngắt kết nối** | Backend xác thực user, CSRF và ownership |
| **10:05:01** | AS commit `G.status=revoked`, khóa family F | T1/T2 không còn hợp lệ theo policy mới, R2 không được refresh |
| **10:05:03** | Client thử refresh R2 | AS từ chối cấp token mới |
| **10:05:04** | Client gọi Orders bằng T2 | RS có thể còn cache cũ trong TTL đã phê duyệt |
| **Sau TTL/invalidation** | RS introspect T2 | AS trả `active: false`, RS trả `401 invalid_token` |
| **10:10** | User chọn kết nối lại | Bắt đầu grant mới, phát token mới nếu được chấp thuận |

Với UI, **thu hồi thành công** nghĩa trạng thái nguồn đã commit; **thực thi tại từng RS** cần được giám sát qua cache/replica/invalidation. Nếu mục tiêu nghiệp vụ yêu cầu chặn gần tức thời, cần thiết kế TTL và kênh kiểm tra trực tuyến/invalidation đáp ứng SLO, không chỉ dựa vào hiển thị nút thành công.

## 19. Bộ kiểm thử bắt buộc

| Test | Kết quả mong đợi |
| --- | --- |
| User A ngắt kết nối grant G của chính mình | Grant revoked, audit có event, UI xác nhận sau commit |
| User A cố thu hồi grant của B bằng cách đổi ID | Không thay đổi grant B; không tiết lộ ownership nhạy cảm |
| Request trình duyệt thiếu CSRF protection | Bị từ chối theo chính sách |
| Browser prefetch link GET giả như revoke | Không có state-changing GET |
| User bấm revoke hai lần | Idempotent, không hồi sinh grant hoặc ghi trùng sự kiện không mong muốn |
| User chỉ chọn thiết bị A | Token family của A bị xử lý; B không bị tác động ngoài phạm vi chính sách |
| User chọn toàn bộ client X | Mọi grant/token family trong phạm vi X được xử lý, không bỏ sót grant |
| T1 revoked, refresh R1 còn hợp lệ ngoài ý muốn | Test phát hiện khả năng lấy T2 (bug) |
| Refresh và revoke đồng thời | Không có token mới hoạt động dựa trên grant sau revoke commit |
| AS lỗi trước commit | Không báo thành công và không giả định quyền đã rút |
| AS commit rồi response mất | Retry/kiểm tra trạng thái idempotent, không phát grant mới |
| RFC 7009 revoke token hợp lệ | AS trả HTTP 200, token được vô hiệu theo policy |
| RFC 7009 revoke token không hợp lệ | AS trả HTTP 200 trong ngữ cảnh request client hợp lệ |
| RFC 7009 token của client khác | Không cho client A vô hiệu token B |
| RFC 7009 AS 503 | Client giả định token có thể còn hiệu lực, retry hợp lý |
| Introspection T1 thuộc grant đã revoked | `active: false` khi AS có trạng thái tin cậy mới |
| Introspection caller không xác thực | AS từ chối caller, không lộ trạng thái token |
| RS có cache `active: true` trước revoke | Độ trễ thu hồi giới hạn theo TTL/invalidation đã phê duyệt |
| Replica/grant cache cũ sau commit | Không chấp nhận token vượt SLO, có biện pháp nhận biết lag |
| Token audience đúng nhưng scope thiếu trước revoke | RS trả `403 insufficient_scope`; không nhầm là lỗi revoke |
| AS introspection outage, không cache hợp lệ | RS không fail-open |
| User reconnect sau revoke | Grant và token mới; token cũ vẫn revoked |
| Audit/log/trace/telemetry | Không chứa raw access token, refresh token, client secret hoặc Authorization header |

Nên sử dụng token **giả trong môi trường test** và chạy kiểm thử tích hợp qua AS, token store, RS, gateway, cache, outbox và UI; unit test của một hàm `set_revoked` chưa đủ chứng minh toàn hệ thống ngừng cấp quyền.

## 20. Checklist thiết kế thu hồi bởi người dùng

- **Xác định rõ phạm vi:** token, session, refresh family, một client/grant, một scope hay tất cả grant.
- **Đặt người dùng vào ranh giới tin cậy đúng:** UI xác thực resource owner; API kiểm ownership, CSRF, rate limit và step-up khi cần.
- **Phân biệt RFC 7009 với user-management API**; không buộc browser mang raw token/secret của các OAuth client khác.
- **AS giữ metadata grant/token** và có đường liên kết đáng tin giữa user, client, grant, access token và refresh family.
- **Commit revocation bền vững** và bảo đảm refresh/token exchange/issuance không dùng lại grant đã revoked.
- **Định nghĩa cascade và idempotency** phù hợp hành động user đã chọn; tránh chặn rộng hoặc hẹp bất ngờ.
- **Không khôi phục token revoked**; muốn kết nối lại cần authorization/token mới.
- **RS introspect opaque token an toàn**, bảo vệ endpoint introspection, kiểm `active`, audience, scope và quyền bản ghi.
- **SLO thu hồi** tính cả cache RS, replica/grant cache, invalidation và multi-region; không hứa tức thì khi chưa đáp ứng.
- **AS outage không được fail-open**; client/RS phân biệt `active: false` với lỗi phụ thuộc.
- **HTTP status và UX trung thực**: không báo thành công trước commit; RFC 7009 200 cho token revoked/invalid, 503 không bảo đảm revoke đã thành công.
- **Audit không lộ bí mật**, có actor, grant_ref, phạm vi, thời điểm commit, correlation ID và policy retention.
- **Kiểm thử race và sự cố**: refresh đồng thời, response mất sau commit, outbox chậm, replica stale, cache hit, reconnect, IDOR/CSRF.

### Câu hỏi tự kiểm tra

1. Tại sao xóa `access_token` khỏi localStorage không đủ để “ngắt kết nối ứng dụng”?
2. RFC 7009 định nghĩa bên nào gọi revocation endpoint, và user-initiated grant revocation khác ở đâu?
3. Với client đã giữ refresh token R2, điều gì xảy ra nếu hệ thống chỉ thu hồi access token T1?
4. Vì sao phải kiểm tra `grant.subject_id` dựa trên session đã xác thực thay vì tin user ID do request body cung cấp?
5. Trong race giữa refresh và revoke, AS cần invariant nào để ngăn token mới sống lại từ grant đã revoked?
6. Vì sao revocation endpoint có thể trả HTTP 200 ngay cả khi token đã không hợp lệ?
7. Nếu RFC 7009 endpoint trả 503, client có thể khẳng định token đã bị thu hồi chưa?
8. Cách đo độ trễ thu hồi hiệu quả hơn: thời gian ghi `revoked_at` hay thời điểm RS cuối cùng chấp nhận token? Vì sao?
9. Khi người dùng muốn kết nối lại một ứng dụng đã bị ngắt, hệ thống có nên phục hồi access token cũ không?
10. Token đã revoked tại AS nhưng RS còn cache `active: true` — cần những cơ chế nào để đáp ứng SLO thu hồi?

**Ghi nhớ:** **thu hồi bởi người dùng** là rút authorization có phạm vi và quyền sở hữu rõ ràng, thường gắn với **grant và refresh-token family**, không chỉ một access token đang nằm trong trình duyệt. RFC 7009 giúp OAuth **client** thu hồi token; hệ thống quản lý quyền cần thêm luồng **user → AS** được xác thực và kiểm tra quyền. Với opaque access token, AS phải làm token cũ **không còn active** khi introspection, RS vẫn kiểm tra audience/scope/quyền, và hệ thống phải xử lý **cache, replica, refresh race, idempotency và audit** để hành động người dùng thật sự có hiệu lực.

**Tài liệu chuẩn tham khảo:**

- RFC 6749 — *The OAuth 2.0 Authorization Framework*: https://www.rfc-editor.org/rfc/rfc6749.html
- RFC 6750 — *OAuth 2.0 Bearer Token Usage*: https://www.rfc-editor.org/rfc/rfc6750.html
- RFC 7009 — *OAuth 2.0 Token Revocation* (mục 2.1–2.2): https://www.rfc-editor.org/rfc/rfc7009.html
- RFC 7662 — *OAuth 2.0 Token Introspection*: https://www.rfc-editor.org/rfc/rfc7662.html
- RFC 8693 — *OAuth 2.0 Token Exchange*: https://www.rfc-editor.org/rfc/rfc8693.html
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*: https://www.rfc-editor.org/rfc/rfc9700.html
