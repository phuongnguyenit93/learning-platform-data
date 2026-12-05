# Threat model: Token replay trong hệ thống opaque access token

**Chương:** Threat model  
**Bài:** Token replay  
**Mô-đun:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

**Token replay** là một kịch bản đe dọa trong đó kẻ tấn công **lấy được một credential hoặc bằng chứng đã được chấp nhận** rồi gửi lại để hệ thống thực hiện một hành động không được chủ sở hữu cho phép. Với **opaque access token** của OAuth 2.0, chuỗi token thường không thể giải mã để đọc quyền; Resource Server (RS) hỏi Authorization Server (AS) qua **introspection (RFC 7662)** để biết token còn `active`, scope, audience và thời hạn hay không. Tuy nhiên, **kết quả `active: true` không chứng minh ai đang sở hữu chuỗi bearer token hoặc ai thực sự gửi HTTP request**.

Bài học này xây dựng **threat model có thể dùng để ra quyết định thiết kế**, thay vì chỉ liệt kê kỹ thuật chống replay. Ta xác định tài sản cần bảo vệ, kẻ tấn công có thể làm gì, ranh giới tin cậy, các đường tấn công khả thi, độ nghiêm trọng tương đối, biện pháp phòng vệ và test chứng minh hiệu lực. Các rủi ro được xét trong bối cảnh **opaque token so với JWT, API Gateway, introspection, scope, audience, thời hạn, thu hồi, caching và khả năng chịu lỗi**.

**Phạm vi trọng tâm:** access token bị sao chép/phát lại tại RS hoặc gateway. Các trường hợp dùng lại **authorization code, refresh token, DPoP proof và JWT client assertion** được xem như đường tấn công liên quan, nhưng mỗi loại credential có quy tắc sử dụng riêng. **Không phải mọi lần sử dụng lại access token đều độc hại**: bearer access token bình thường được phép dùng cho nhiều request trong thời hạn của nó.

## 1. Mục tiêu của threat model và các bất biến bảo mật

Một threat model tốt không chỉ hỏi “token có được ký hoặc lưu an toàn không?”. Nó phải trả lời **ai có thể gây hại, qua đường nào, hậu quả gì, lớp phòng vệ nào chặn ở đâu và ta kiểm chứng thế nào**.

### Mục tiêu bảo mật

1. **Bí mật credential:** kẻ không có quyền không lấy được bearer token, refresh token, private key, JWT proof hoặc credential introspection.
2. **Giới hạn người sử dụng:** nếu API yêu cầu sender-constrained token, **chỉ bên chứng minh được khóa/chứng chỉ đã ràng buộc** mới sử dụng được access token.
3. **Giới hạn tài nguyên và quyền:** token chỉ dùng được ở **audience**, scope, tenant và quyền nghiệp vụ được cấp, kể cả khi chuỗi token đã bị lộ.
4. **Hiệu lực thời gian:** token hết hạn, bị thu hồi hoặc chưa có hiệu lực phải bị từ chối theo chính sách.
5. **Không downgrade:** DPoP-bound hoặc mTLS-bound access token không được chấp nhận như bearer token thuần chỉ vì proof bị thiếu hoặc gateway gặp lỗi.
6. **Chống phát lại bằng chứng dùng một lần:** authorization code, DPoP proof và những credential khác có yêu cầu single-use phải có cơ chế chống sử dụng lại nhất quán.
7. **Duy trì an toàn khi sự cố:** timeout, cache stale, replica lag hoặc replay store hỏng **không tạo đường cấp quyền khi thiếu bằng chứng**.
8. **Giới hạn tác động nghiệp vụ:** một request POST được retry hợp lệ cũng không được tự tạo thanh toán/đơn hàng trùng ngoài ý muốn.

### Bất biến kiểm chứng

```text
IF access_token is expired OR revoked OR inactive:
    RS must not authorize a new protected operation

IF route requires sender-bound token:
    valid_token AND matching_current_sender_proof are both required

IF token audience does not include target RS:
    deny, even when token is active and has similar scopes

IF validation dependency is unavailable and no authorized valid cache exists:
    fail closed, do not infer active

IF a one-time proof has been consumed:
    its replay must be rejected within the full acceptance window
```

Các bất biến này là **chính sách mục tiêu của kiến trúc minh họa**; cần làm rõ nơi nào có quyền kiểm, ranh giới cache và thời điểm quyết định cấp quyền. **Thu hồi không tự hoàn tác tác vụ đã được cho phép trước đó**, và một SLA thu hồi 5 giây không tự tồn tại nếu gateway đang cache `active: true` 60 giây.

## 2. Bối cảnh hệ thống được đưa vào mô hình

Ta xét một nền tảng đặt API Gateway trước hai dịch vụ, một Client web/mobile và một AS phát **opaque access token**:

```mermaid
flowchart LR
    U["Người dùng"] --> C["OAuth Client / BFF / Mobile"]
    C -->|"1. Xin token"| AS["Authorization Server"]
    AS -->|"2. Opaque token A"| C
    C -->|"3. Authorization: Bearer / DPoP"| G["API Gateway"]
    G -->|"4. Route /orders"| O["orders-api"]
    G -->|"4. Route /payments"| P["payments-api"]
    G <-->|"5. Token introspection"| AS
    AS <-->|"6. Lookup / revoke / exp"| TS["Token Store"]
    G <-->|"7. Cache active / binding"| CA["Introspection cache"]
    G -.->|"Log / trace (phải redact)"| LOG["Observability"]
    O --> D1["Order data"]
    P --> D2["Payment data"]
```

**Các định danh minh họa:**

| Thành phần | Định danh/vai trò |
|---|---|
| **AS** | `https://auth.example.test`, nguồn có thẩm quyền phát hành/thu hồi token. |
| **OAuth Client** | `orders-web` hoặc `orders-mobile`, nhận token qua grant được phép. |
| **Gateway** | `https://api.example.test`, kiểm token thay API đích theo hợp đồng. |
| **RS đơn hàng** | Audience `api://orders`, scope mẫu `orders:read` / `orders:write`. |
| **RS thanh toán** | Audience `api://payments`, scope mẫu `payments:read` / `payments:refund`. |
| **Token Store** | Kho metadata opaque token: client, subject, audience, scope, hạn, revocation, sender binding. |
| **Replay store (nếu DPoP)** | Dấu đã sử dụng của `jti` proof trong cửa sổ thời gian có hiệu lực. |

**Giả định kiến trúc của ví dụ:** gateway có trách nhiệm xác minh token theo audience **của RS đích**; backend không được phép bị gọi tắt từ mạng công cộng; kết nối gateway–backend có danh tính dịch vụ được xác thực. Nếu hệ thống thật dùng proxy thuần hoặc backend tự introspect, **điểm đặt control/test phải thay đổi**, không được sao chép sơ đồ máy móc.

### Phạm vi và ngoài phạm vi

| Trong phạm vi | Ngoài phạm vi trực tiếp, nhưng có thể liên quan |
|---|---|
| Token bị sao chép từ Client, proxy, log, cache, RS. | Tấn công mật mã phá SHA-256/RSA/ECDSA từ đầu khi thuật toán/khóa được chọn đúng. |
| Replay access token đúng audience và sai audience. | Mọi kiểu SQL injection/XSS không trực tiếp tạo đường lộ token; vẫn xét chúng như nguồn lộ credential. |
| Replay DPoP proof, mTLS sender binding và key compromise. | Bảo đảm attestation phần cứng tuyệt đối hoặc thiết bị không thể bị malware. |
| Introspection, TTL cache, thu hồi, replica và failover. | Mọi quy trình bảo mật vật lý của trung tâm dữ liệu. |
| Grant/refresh replay và request nghiệp vụ duplicate ở điểm giao. | Chính sách nghiệp vụ riêng của mọi endpoint không được mô tả trong bài. |

**Threat model phải được cập nhật** nếu thay Client type, topology, token format, AS/RS, mạng nội bộ hay cách lưu khóa; đừng coi nó là tài liệu bất biến sau lần triển khai đầu.

## 3. Tài sản, hậu quả và giá trị cần bảo vệ

| Tài sản | Giá trị đối với attacker | Hậu quả nếu bị lạm dụng |
|---|---|---|
| **Opaque bearer access token** | Có thể dùng tại RS đúng audience khi active nếu không có sender binding. | Đọc/sửa dữ liệu trong phạm vi scope, tenant và quyền của token. |
| **Refresh token** | Có thể dùng xin access token mới nếu chưa hết hạn/thu hồi và không được bảo vệ đủ. | Kéo dài quyền truy cập sau vòng đời một access token. |
| **Private key DPoP/mTLS** | Tạo proof/kết nối chứng minh người trình token sở hữu khóa. | Vượt sender-binding khi attacker có token tương ứng hoặc chiếm quyền sử dụng signer. |
| **JWT DPoP proof chưa dùng** | Nếu có token và proof đầy đủ, có thể thử phát lại/chạy đua lần sử dụng đầu. | Thực hiện request trái phép trong cửa sổ ngắn khi RS không chặn. |
| **Authorization code / client assertion** | Có thể thử đổi token hoặc xác thực Client khi chưa tiêu thụ/hết hạn. | Cấp token trái phép nếu thiếu PKCE, client binding, hạn và chống replay. |
| **Kết quả introspection và cache** | Bằng chứng trạng thái `active`/scope/audience và metadata binding. | RS dùng trạng thái stale hoặc bị giả mạo để cho phép token không còn hợp lệ. |
| **Credential RS gọi introspection** | Cho phép truy vấn thông tin token, tùy quyền được AS cấp. | Tiết lộ metadata token hoặc làm sai ranh giới tenant nếu AS phân quyền kém. |
| **Dữ liệu/side effect nghiệp vụ** | Đọc hồ sơ, xem đơn hàng, hoàn tiền, chuyển khoản. | Thiệt hại bảo mật, tài chính và tuân thủ. |

**Phân loại hậu quả theo route** thay vì coi mọi token bị lộ có rủi ro ngang nhau. Replay token chỉ có `orders:read` khác với replay token có `payments:refund`; nhưng token đọc vẫn có thể gây hại lớn nếu dữ liệu chứa thông tin nhạy cảm.

## 4. Tác nhân tấn công và năng lực giả định

Đối với mỗi threat scenario, ghi rõ attacker **đã có thứ gì**; không được kết luận một control hiệu quả bằng cách âm thầm giả định attacker thiếu khả năng mà họ thực tế có.

| Tác nhân | Năng lực giả định | Điều chưa mặc định |
|---|---|---|
| **Người đọc log trái phép** | Đọc bản sao header `Authorization` trong APM/proxy log. | Không có private key của Client nếu chỉ lộ raw token. |
| **Mã độc trên Client** | Đọc bộ nhớ/lưu trữ hoặc yêu cầu app/keystore ký khi có quyền. | Không phải lúc nào cũng xuất được khóa hardware-backed. |
| **Thành phần proxy/upstream bị chiếm quyền** | Nhìn thấy token, rewrite route/header, có thể chuyển token sang nơi khác. | Không mặc định kiểm soát AS hoặc toàn bộ backend. |
| **Attacker Internet chỉ biết token** | Gửi request mới với token đã lấy, đổi method/path và thử các API có thể truy cập. | Không tự biết scope/audience từ chuỗi opaque. |
| **Attacker có cả token và proof DPoP** | Sao chép nguyên request/proof trong cửa sổ freshness. | Không mặc định có khả năng ký **proof mới** nếu không có private key. |
| **Attacker có token và private key/chứng chỉ** | Tạo proof mới hoặc mTLS kết nối hợp lệ. | Không mặc định có quyền trên mọi tài nguyên; token vẫn bị giới hạn audience/scope/exp. |
| **Bên nội bộ cấu hình sai/vi phạm quyền** | Mở log secret, thay routing, tắt validate để khôi phục dịch vụ. | Không coi mọi nhân viên có quyền admin; cần xét cụ thể RBAC/change control. |

### Ba cấp độ năng lực quyết định hiệu quả sender binding

```text
Level 1: Attacker có access token A nhưng KHÔNG có private key K.
  -> DPoP/mTLS-bound token có thể ngăn dùng A từ bên khác nếu RS kiểm đúng.

Level 2: Attacker có A + proof P đã ký, nhưng KHÔNG có K.
  -> Freshness + jti/nonce + replay cache giảm reuse;
     vẫn tồn tại khả năng đua sử dụng P lần đầu.

Level 3: Attacker có A + quyền ký bằng K (hoặc chiếm thiết bị).
  -> Có thể tạo proof mới; sender binding riêng không đủ.
     Cần revoke, khoá phiên/khóa, ứng cứu thiết bị, kiểm nghiệp vụ.
```

Không nói “DPoP làm replay bất khả thi” nếu attacker có thể **dùng signer trên thiết bị**. Cũng không nói “mTLS hoàn toàn vô dụng” chỉ vì malware có thể tồn tại: cần đánh giá **khả năng attacker thật sự có được private key/quyền ký** và tác động của từng lớp.

## 5. Ranh giới tin cậy: nơi nào giả định thay đổi?

Một threat model replay thường bị sai khi bỏ qua **chuyển giao credential và ngữ cảnh** giữa nhiều thành phần. Hãy đánh dấu mỗi trust boundary:

```mermaid
flowchart TB
    subgraph E["Boundary A: thiết bị / trình duyệt"]
      C["OAuth Client"]
      K["Keystore / private key"]
      C --> K
    end
    subgraph N["Boundary B: public network + edge"]
      G["API Gateway / TLS terminator"]
    end
    subgraph S["Boundary C: mạng dịch vụ"]
      RS["orders-api"]
      CS["Introspection cache"]
      G --> RS
      G --> CS
    end
    subgraph I["Boundary D: AS / dữ liệu nhạy cảm"]
      AS["Authorization Server"]
      DB["Token Store + revocation"]
      AS --> DB
    end
    C -->|"Bearer hoặc DPoP token + proof"| G
    G <-->|"Introspection; RS credential"| AS
```

### Các ranh giới bắt buộc mô tả

1. **Client → Gateway:** TLS, DNS/origin/redirect đáng tin; token có thể đi qua browser, mobile network hoặc proxy người dùng.
2. **Gateway → RS:** backend có bị gọi trực tiếp không? Có chuyển raw bearer token hay ngữ cảnh đã xác minh? Ai được đặt `X-Verified-Subject`/`X-Scopes`?
3. **RS/Gateway → AS:** introspection endpoint nào, credential của RS nào, AS có phân quyền xem metadata theo tenant/audience không?
4. **AS → Token Store:** nguồn nào đủ mới để xác định revoke/exp? Đọc replica có thể stale bao lâu?
5. **RS → Cache/replay store:** cache có TTL, `no-store`, scope/issuer/tenant isolation? Replay `jti` có nguyên tử giữa node?
6. **Observability/backup:** log có bị xuất sang nhà cung cấp thứ ba hay kênh đọc rộng hơn không? Có redact raw `Authorization`, refresh token và proof?

**Kết quả xác thực ở một boundary không tự trở thành bằng chứng hợp lệ ở boundary khác.** Ví dụ gateway đã xác minh DPoP nhưng backend tin header `X-DPoP-Verified: true` từ Internet là một đường bypass.

## 6. Phân loại STRIDE cho token replay

STRIDE giúp đặt câu hỏi có hệ thống. Replay thường trực tiếp tạo **Spoofing**, nhưng có thể kích hoạt nhiều nhóm khác:

| STRIDE | Biểu hiện liên quan đến replay | Câu hỏi threat model |
|---|---|---|
| **S — Spoofing** | Attacker trình access token bị đánh cắp và được RS xem như Client/chủ thể hợp lệ. | RS có bằng chứng người gửi hay chỉ có bearer credential? |
| **T — Tampering** | Proxy/header rewrite khiến token hoặc proof được chấp nhận ở sai endpoint/URI. | Route canonical, `htu`/`htm`, trusted forwarding được bảo vệ ra sao? |
| **R — Repudiation** | Không thể phân biệt một retry hợp lệ với token bị phát lại vì log thiếu correlation hoặc log chỉ chứa Client ID. | Có audit không chứa secret, đủ chứng minh sequence và policy decision? |
| **I — Information disclosure** | Token bị lộ qua log, traces, URL, browser storage; replay dùng để đọc dữ liệu. | Secret có xuất sang nơi phụ trợ hay tài khoản đọc log không? |
| **D — Denial of service** | Attacker phát nhiều request token/introspection hoặc replay proof để làm cạn cache/store. | Rate limiting, request size, concurrency/circuit breaker có hoạt động? |
| **E — Elevation of privilege** | Token dành cho API A được dùng ở API B hoặc backend tin header quyền tự khai. | Có exact audience, scope và đối tượng nghiệp vụ ở điểm đích không? |

**Không gắn nhãn STRIDE thay cho phân tích đường tấn công.** Một số trường hợp ở bảng là **nguyên nhân hỗ trợ** hoặc **hậu quả** của replay, không phải chính bản thân việc sao chép credential.

## 7. Attack tree: cách nào attacker đạt mục tiêu replay?

Mục tiêu: **gọi trái phép `GET /orders/42` hoặc `POST /payments/refund` bằng quyền của token hợp lệ**.

```mermaid
flowchart TD
    G["Mục tiêu: thực hiện API action trái phép"]
    G --> A["A. Lấy Bearer token đang active"]
    G --> B["B. Vượt sender binding"]
    G --> C["C. Tận dụng lỗi xác minh/ủy quyền"]
    A --> A1["Log / trace / URL leak"]
    A --> A2["XSS / malware / storage leak"]
    A --> A3["Proxy / backend forwarding"]
    B --> B1["Lấy private key / khả năng ký"]
    B --> B2["Phát lại proof đã có"]
    B --> B3["Bypass proof tại gateway/RS"]
    C --> C1["Chỉ kiểm active, không kiểm aud"]
    C --> C2["Cache active sau revoke/exp"]
    C --> C3["Tin header quyền do Client tự khai"]
```

Lưu ý logic: các nhánh trên là **các tuyến/điều kiện tấn công liên quan**, không phải chứng minh một nhánh đơn lẻ luôn đủ để đạt mục tiêu. Ví dụ, **lấy private key thôi chưa đủ** nếu không có token phù hợp; **lấy token thôi chưa đủ** nếu RS bắt buộc DPoP/mTLS. Thực tế cần kết hợp các tiền điều kiện:

```text
Bearer replay succeeds when:
    stolen_active_token
    AND RS_accepts_bearer_at_target
    AND audience/scope/business_policy_allow_action
    AND no effective risk response has invalidated access

DPoP-bound token misuse may succeed when:
    stolen_active_token
    AND (signing_key_control OR usable_unconsumed_proof_race
         OR validation_bypass)
    AND target/method/binding/freshness checks are satisfied_or_bypassed
    AND business_policy_allows_action
```

Đây là **phân tích điều kiện**, không phải thuật toán khai thác. Nó giúp nhóm kỹ thuật xác định nên đầu tư vào **giảm lộ token**, **sender binding**, **bảo vệ gateway** hay **giảm quyền nghiệp vụ**.

## 8. Các abuse case ưu tiên

### T1 — Bearer token rò qua log rồi được dùng lại

**Tiền điều kiện:** gateway hoặc APM ghi nguyên `Authorization: Bearer ...`; người không được phép có quyền đọc log; token còn active và có quyền tới API đích.

**Luồng:** attacker lấy token, gửi request mới; RS introspect thấy `active:true`. Nếu RS chỉ kiểm bearer, audience/scope và quyền vẫn phù hợp, request có thể được chấp nhận.

**Hậu quả:** truy cập trái phép trong thời hạn token còn dùng được; có thể không dễ phát hiện vì `client_id`/`sub` trong introspection không thay đổi.

**Controls:** không log raw token; least-privilege log access, audit exfiltration, TTL hợp lý, audience hẹp, token revocation, sender-constraining khi cần.

**Validation:** tiêm **token giả dùng riêng cho test** qua đường HTTP và kiểm toàn bộ pipeline log/trace không chứa chuỗi đó; dùng token giả đã bị lộ để test ngăn replay ở RS có DPoP/mTLS.

### T2 — Token dùng sai audience tại API cùng gateway

**Tiền điều kiện:** Client có token cho `api://orders`; gateway chỉ kiểm `active:true` rồi forward mọi route hoặc scope dùng tên chung `read`.

**Luồng:** một token hợp lệ cho đơn hàng được thử ở thanh toán. Nếu route không đối chiếu audience, API B có thể bị **cross-resource token substitution**.

**Controls:** AS phát token audience hẹp (resource indicators RFC 8707 khi áp dụng); RS/gateway kiểm **exact audience của route đích**; scope theo thao tác và quyền nghiệp vụ; không cho token `aud=A` đi sang B chỉ vì cùng hostname.

**Validation:** với token active `aud=["api://orders"]`, thử `GET /orders` và `GET /payments`; request thứ hai phải bị từ chối **do audience sai**, không chỉ vì thiếu scope.

### T3 — Cached `active:true` làm kéo dài cửa sổ replay sau thu hồi

**Tiền điều kiện:** attacker có token; AS đã revoke token; RS/gateway vẫn giữ positive introspection cache hoặc đọc replica cũ.

**Luồng:** kẻ tấn công dùng lại token trong thời gian RS chưa thấy `active:false`. Token Store đúng nhưng quyết định truy cập còn stale.

**Controls:** TTL có giới hạn bởi `exp`, chỉ thị AS và **SLA thu hồi**; cache invalidation đáng tin, consistency read phù hợp, theo dõi replica lag; không stale-while-error vô hạn.

**Validation:** revoke token đang active, đo thời gian từ **commit của AS** đến khi mọi RS ngừng chấp nhận; test cache hit, cache expiry và event invalidation trễ/lost.

### T4 — Token ràng buộc DPoP được dùng dưới Bearer scheme

**Tiền điều kiện:** AS đã cấp DPoP-bound token, nhưng một backend chấp nhận raw token mà không kiểm proof hoặc gateway cho phép downgrade khi thiếu `DPoP` header.

**Luồng:** attacker chỉ có token gửi `Authorization: Bearer <token>`; RS bỏ binding và cho qua.

**Controls:** AS trả token/binding metadata có thẩm quyền; RS kiểm `cnf.jkt` và bắt buộc **`Authorization: DPoP` + proof** đúng request; deny khi thiếu binding ở route bắt buộc.

**Validation:** token DPoP-bound được dùng thành công với proof mới đúng khóa; cùng token không có proof hoặc dùng Bearer scheme phải bị từ chối.

### T5 — DPoP proof bị phát lại qua nhiều node hoặc trong first-use race

**Tiền điều kiện:** attacker có **cả token và proof đã ký** trong cửa sổ hiệu lực, nhưng không nhất thiết có private key.

**Luồng A:** RS node 1 đã dùng proof `jti=J1`, nhưng node 2 không chia sẻ replay state; gửi lại proof qua node 2.  
**Luồng B:** attacker lấy proof **trước khi Client gửi xong** và chạy đua dùng nó lần đầu.

**Controls:** `jti` unique, `iat` freshness/nonce khi áp dụng, replay store nguyên tử đa node, TLS và bảo vệ Client; nhận thức **replay store không biết bên nào là chính chủ ở lần sử dụng đầu**.

**Validation:** gửi cùng proof lần lượt và đồng thời trên hai node; assert chỉ một lần được accept theo policy; mô phỏng first-use race để ghi nhận **rủi ro còn lại**, không tuyên bố DPoP là giải pháp tuyệt đối.

### T6 — Thiết bị hoặc dịch vụ ký bị chiếm quyền

**Tiền điều kiện:** attacker không chỉ đọc token mà còn **dùng được private key** DPoP/mTLS hoặc API ký của keystore/KMS.

**Luồng:** attacker tạo proof mới hợp lệ cho các request trái phép, hoàn toàn khác việc phát lại một proof cũ.

**Controls:** key isolation, quyền ký tối thiểu, thiết bị/app security, xác nhận người dùng với thao tác nhạy cảm khi khả thi, giám sát bất thường, token/credential revocation và quy trình phục hồi device enrollment.

**Validation:** test khi giả lập signer bị lạm dụng, hệ thống có thể phát hiện/thu hồi, token cũ không được chấp nhận sau revoke và không có quyền nghiệp vụ vượt scope/audience.

### T7 — Header danh tính từ Internet giả làm kết quả xác minh gateway

**Tiền điều kiện:** backend cho phép direct call hoặc gateway không xóa `X-Verified-Subject`, `X-Scopes`, `X-DPoP-Verified` do Client tự gửi.

**Luồng:** attacker yêu cầu backend tin các header tự khai để bỏ token/proof verification; đây là **bypass trust boundary** có thể khiến token replay thành công ngay cả khi gateway đúng.

**Controls:** bảo vệ backend khỏi direct traffic, strip/overwrite header ở edge, mTLS/service identity gateway→backend, ngữ cảnh nội bộ có integrity/expiry và kiểm quyền backend.

**Validation:** Client chèn header `X-Verified-Subject: admin` và gửi request thiếu/sai token; backend không được cấp quyền.

### T8 — Authorization code/refresh token bị dùng lại

**Tiền điều kiện:** code hoặc refresh token bị lấy trước/sau một lần đổi token; AS thiếu single-use/rotation/reuse detection hoặc transaction có race.

**Luồng:** attacker thử đổi lại authorization code hoặc refresh token để lấy credential mới. Đây là dạng replay **ở token endpoint**, khác bearer replay tại RS.

**Controls:** Authorization Code + PKCE, ràng buộc redirect/Client, tiêu thụ code nguyên tử; refresh token rotation hoặc sender-constraining theo profile/chính sách, phát hiện reuse và xử lý token family.

**Validation:** đổi cùng code hai lần, refresh cùng token đã rotation ở hai request đồng thời; AS không cấp thêm token trái chính sách và báo lỗi đúng ranh giới.

### T9 — Request nghiệp vụ ghi bị thực hiện hai lần

**Tiền điều kiện:** Client hợp lệ gửi lại POST sau timeout hoặc attacker phát lại request được chấp nhận. Bearer token có thể được sử dụng nhiều lần; thậm chí DPoP Client có thể tạo proof mới cho retry.

**Luồng:** cùng lệnh tạo thanh toán/hoàn tiền chạy hai lần do thiếu idempotency.

**Controls:** idempotency key theo Client/tenant/payload, transaction, unique business constraints, quyền nghiệp vụ và quy tắc retry rõ.

**Validation:** cùng `Idempotency-Key` + cùng payload gửi hai lần → **một** tác động nghiệp vụ; key trùng nhưng payload khác → conflict theo contract. Không dùng `jti` DPoP làm idempotency key của giao dịch.

## 9. Đánh giá rủi ro: cách chấm và risk register

Không nên đưa ra “điểm CVSS” hoặc độ nghiêm trọng tuyệt đối chỉ vì tên mối đe dọa là token replay. **Xác suất và tác động phụ thuộc cấu hình thật**, khả năng token bị lộ, route đích, thời hạn, binding, cache và kiểm quyền nghiệp vụ.

Một rubric minh họa cho thảo luận:

- **Khả năng xảy ra (L)**: 1 = khó/ít đường tiếp cận; 2 = có điều kiện khả thi; 3 = nguồn lộ hoặc bypass phổ biến trong hệ thống cụ thể.
- **Tác động (I)**: 1 = dữ liệu ít nhạy cảm/ít side effect; 2 = dữ liệu hoặc quyền quan trọng; 3 = dữ liệu rất nhạy cảm, thanh toán, quyền quản trị hay ảnh hưởng lớn.
- **Điểm ưu tiên**: `L × I` từ 1 đến 9, chỉ là **ma trận quản lý rủi ro nội bộ minh họa**. Không coi công thức này là chuẩn bắt buộc hoặc thay đánh giá định lượng chuyên sâu.

| ID | Threat scenario | L | I | Điểm minh họa | Control ưu tiên |
|---|---|---:|---:|---:|---|
| **T1** | Token rò trong APM/proxy log, attacker replay. | 3 | 2 | **6** | Redact và kiểm quyền log; sender binding nếu cần. |
| **T2** | Token API A bị dùng tại API B. | 2 | 3 | **6** | Exact `aud` theo route, scope và backend authorization. |
| **T3** | Token đã revoke nhưng cache còn active. | 2 | 3 | **6** | TTL/invalidation theo SLA, consistency. |
| **T4** | DPoP-bound token được chấp nhận dạng Bearer. | 2 | 3 | **6** | Enforce token type và proof binding tại RS. |
| **T5** | DPoP proof replay cross-node/first-use. | 2 | 2 | **4** | Atomic replay state, nonce/freshness, TLS. |
| **T6** | Attacker chiếm signer/thiết bị. | 2 | 3 | **6** | Key isolation, device response, thu hồi. |
| **T7** | Header giả bypass gateway. | 2 | 3 | **6** | Strip header, mTLS nội bộ, chặn direct call. |
| **T8** | Authorization code/refresh replay. | 2 | 3 | **6** | PKCE, single-use, rotation/reuse detection. |
| **T9** | POST trùng tạo side effect tài chính. | 3 | 3 | **9** | Business idempotency và giao dịch nguyên tử. |

**Các con số không phải kết quả đo của hệ thống thực.** Khi điền risk register production, cần bằng chứng: route nhạy cảm, mức lộ token trong log, telemetry, tốc độ refresh/revoke, control hiện có, ownership và khả năng khai thác trong môi trường.

### Mẫu risk register có thể điền

```yaml
# Ví dụ template, không phải file cấu hình bắt buộc.
threat_id: T3
asset: opaque_access_token_and_protected_orders_data
attack_prerequisites:
  - attacker_has_stolen_active_token
  - RS_positive_cache_may_outlive_revocation_commit
trust_boundary: resource_server_to_AS_introspection
likelihood: medium
impact: high
controls:
  - enforce_bounded_cache_ttl
  - AS_cache_control_contract
  - revocation_invalidation_or_bounded_propagation
  - RS_audience_scope_business_authorization
verification:
  - revoke_then_measure_RS_convergence
  - test_stale_cache_and_AS_outage
residual_risk: bounded_revocation_delay
owner: team_responsible_for_RS_and_AS
decision: requires_measured_SLA_before_release
```

**Một threat model chưa hoàn thành nếu chỉ có bảng mối đe dọa mà không chỉ ra owner, test và điều kiện chấp nhận rủi ro.**

## 10. Kiểm tra biện pháp bảo vệ ở OAuth Client

Client là nơi thường trực tiếp nhận access token, refresh token và có thể giữ khóa chứng minh người gửi.

### Bearer token

- Không đưa token vào URL/query string; ưu tiên `Authorization: Bearer` qua HTTPS theo **RFC 6750**.
- Không ghi token vào log, trace, analytics, crash dump, clipboard hay hệ thống hỗ trợ người dùng.
- Giữ token trong phạm vi process/storage tối thiểu cần thiết; với web app cân nhắc **Backend for Frontend (BFF)** để giảm token xuất hiện trong JavaScript.
- Giảm nguy cơ XSS, open redirect, session fixation và token forwarding sang origin khác.
- Không “kéo dài” quyền bằng cách retry token đã hết hạn; xử lý refresh qua AS theo chính sách.

### Sender-constrained token

- DPoP: tạo proof mới theo request, bảo vệ private key (OS keystore/hardware khi phù hợp), không log DPoP header hay raw proof.
- mTLS: bảo vệ private key chứng chỉ, giới hạn quyền dùng chứng chỉ, quản lý certificate rotation và TLS termination.
- Không dùng chung private key tĩnh giữa mọi installation nếu policy đòi ràng buộc từng thiết bị/Client.
- Nếu thiết bị/key mất, dùng **recovery/enrollment được xác thực**, xin token mới đúng binding và thu hồi token cũ theo chính sách.
- Không tự động fallback sang bearer token khi proof/keystore/KMS không sẵn sàng.

### Điểm giới hạn cần ghi nhận trong threat model

Một private key “non-exportable” **không đồng nghĩa** malware không thể yêu cầu thiết bị ký. Nếu attacker điều khiển ứng dụng, proof mới có thể vẫn hợp lệ. Key possession cũng **không tự chứng minh người dùng đang thao tác là chủ tài khoản**; user authentication và quyền nghiệp vụ cần được đánh giá độc lập.

## 11. Kiểm tra biện pháp bảo vệ ở Authorization Server

AS là nơi cấp quyền và lưu trạng thái có thẩm quyền:

1. **Sinh opaque token bằng CSPRNG** với entropy cao; tránh token có thể đoán từ timestamp/client ID.
2. **Xác thực Client/grant** theo phương thức đã đăng ký; Authorization Code + PKCE và redirect/client binding đúng.
3. **Cấp scope/audience tối thiểu** và thời hạn hợp lý; resource indicator RFC 8707 khi profile hỗ trợ.
4. **Nếu sender-constrained:** lưu binding `cnf.jkt` (DPoP) hoặc `cnf["x5t#S256"]` (mTLS) theo profile/contract; không cấp DPoP-bound token rồi để RS thiếu cách xác minh.
5. **Refresh token rotation/sender-constraining** và reuse detection phù hợp loại Client và chính sách RFC 9700; dùng state transition nguyên tử.
6. **Revocation RFC 7009:** xác thực/phân quyền caller, cập nhật token/grant state nhất quán và tránh tiết lộ token có tồn tại qua response.
7. **Introspection RFC 7662:** xác thực/phân quyền RS; không rò metadata xuyên issuer/tenant, trả `active` theo trạng thái và quyền truy vấn.
8. **Quản lý khóa** phục vụ mTLS/DPoP và khóa lookup HMAC của Token Store nếu dùng; có quy trình rotation/incident response.

### Tại sao token introspection không phải bằng chứng chống replay?

Ví dụ phản hồi sau:

```json
{
  "active": true,
  "client_id": "orders-web",
  "scope": "orders:read",
  "aud": ["api://orders"],
  "exp": 2000000600
}
```

**Không chứng minh** request của RS đến từ Client thật. Các metadata mô tả **token và grant**; còn ai đang trình token là chuyện của bearer/sender-binding layer. Để bảo vệ replay, RS phải kiểm proof/chứng chỉ ràng buộc **cùng token**, khi policy áp dụng.

### Lưu trạng thái token tránh lộ credential

Nếu AS cần tra cứu opaque token, có thể dùng hash/HMAC một chiều làm lookup tag; không lưu raw bearer token trong cột index khi không cần. Nhưng **lưu tag an toàn không ngăn token bị lộ từ Client hoặc proxy**, và HMAC không thay entropy đủ cao của chuỗi token.

## 12. Kiểm tra biện pháp bảo vệ tại Resource Server và Gateway

Đây là điểm quyết định **token replay có biến thành quyền truy cập hay không**.

### Trình tự kiểm tra đề xuất

```text
function authorize_request(request):
    route = match_trusted_route(request)
    if route missing_or_no_security_policy:
        deny_by_default

    (scheme, token) = parse_single_authorization_header(request)
    if token missing_or_malformed:
        401

    info = introspect_from_configured_AS_or_permitted_valid_cache(token)
    if introspection_network_or_schema_error:
        fail_closed_with_dependency_error
    if info.active is not boolean_true:
        401

    if issuer_or_tenant_not_trusted_for_route(info):
        401
    if not exact_audience_contains(info.aud, route.expected_audience):
        401
    if not valid_exp_nbf_and_local_contract(info):
        401
    if not required_scopes_present(info.scope, route):
        403

    if route.requires_DPoP:
        require scheme == DPoP
        require info.cnf.jkt trusted_and_present
        verify_signed_proof_and_thumbprint_binding()
        verify_htm_htu_ath_iat_nonce_as_applicable()
        atomic_consume_current_proof_jti()
    elif route.requires_mTLS_binding:
        require authenticated_TLS_client_certificate
        verify_cert_thumbprint_matches_info.cnf()
    elif route.permits_bearer:
        require scheme == Bearer
    else:
        deny_by_default

    if not object_level_permission_allows(info.subject, route.resource):
        403
    process_authorized_operation()
```

**Mã giả này minh họa điều kiện**, không thể thay middleware OAuth/JOSE production. RS cần kiểm kiểu claim, mã lỗi, thuật toán, trusted AS/tenant, HTTP grammar, ràng buộc người gửi và chính sách cache rõ ràng. **Không lựa chọn chế độ kiểm bằng một `token_type` do Client tự khai**.

### Những kiểm tra quan trọng với opaque token

| Kiểm tra | Vì sao nó giảm replay? | Giới hạn |
|---|---|---|
| **`active` chính xác** | Token bị thu hồi/hết hạn không được công nhận. | `active:true` không chứng minh người gửi. |
| **Audience exact-match** | Token API A không chạy được tại API B. | Replay vẫn khả thi tại API A nếu token bearer bị lộ. |
| **Scope và object authorization** | Giảm tác động khi token bị lộ. | Không ngăn attacker dùng quyền còn được cấp. |
| **Sender binding mTLS/DPoP** | Token bị sao chép **một mình** không đủ. | Không giải quyết key compromise hay first-use proof race. |
| **Cache TTL/invalidation** | Giảm cửa sổ token đã revoke còn được chấp nhận. | Không thể vừa cache dài vừa hứa thu hồi tức thời. |
| **Rate limit/anomaly detection** | Hạn chế thử hàng loạt, hỗ trợ phát hiện. | Không thay kiểm token/proof và không xác định attacker từ IP đơn lẻ. |

### Header và bypass

Gateway cần **xóa hoặc thay** header danh tính do Client tự gửi, chẳng hạn `X-User-Id`, `X-Scopes`, `X-DPoP-Verified` và `X-Client-Cert`. Backend chỉ tin ngữ cảnh từ **kết nối dịch vụ xác thực** hoặc thông điệp nội bộ có integrity/expiry phù hợp. Nếu backend có đường gọi trực tiếp, phải tự kiểm token/proof hoặc từ chối traffic không tin.

## 13. Threat model cho DPoP proof: tài sản và giới hạn

**DPoP (RFC 9449)** gắn access token với **public key thumbprint**; Client ký **proof JWT theo request**. Với opaque token, AS có thể trả binding qua introspection, ví dụ:

```json
{
  "active": true,
  "token_type": "DPoP",
  "aud": ["api://orders"],
  "scope": "orders:read",
  "cnf": {
    "jkt": "BASE64URL_JWK_THUMBPRINT_DEMO"
  }
}
```

DPoP proof cho một resource request có thể chứa:

```json
{
  "jti": "proof-unique-demo-001",
  "htm": "GET",
  "htu": "https://api.example.test/orders/42",
  "iat": 2000000000,
  "ath": "BASE64URL_SHA256_ACCESS_TOKEN_DEMO"
}
```

Đây là **giá trị minh họa**, không phải token/proof ký hợp lệ. Khi dùng DPoP-bound token, Client thường trình:

```http
GET /orders/42 HTTP/1.1
Host: api.example.test
Authorization: DPoP opa_DEMO_DPOP_BOUND_TOKEN
DPoP: SIGNED_HEADER.SIGNED_PAYLOAD.SIGNATURE
```

### Threats riêng của DPoP

| Mối đe dọa | Lớp kiểm bắt buộc |
|---|---|
| Attacker tạo proof bằng khóa khác. | RS so **JWK thumbprint** proof với `cnf.jkt` từ token metadata đã xác minh. |
| Attacker dùng proof với token khác. | `ath` phải khớp **chuỗi access token** của request hiện tại. |
| Attacker dùng proof ở method/path khác. | `htm` và `htu` phải khớp method/URI theo RFC 9449. |
| Attacker replay proof nguyên gói. | `jti` anti-replay, cửa sổ `iat`/nonce, atomic replay store. |
| Attacker gửi proof từ xa trước Client. | **First-use race** vẫn có thể xảy ra nếu attacker có token+proof trước khi RS thấy; bảo vệ kênh và Client. |
| Attacker có private key hoặc signer bị chiếm. | DPoP không ngăn tạo proof mới; cần ứng cứu khóa/thiết bị, revocation và quyền nghiệp vụ. |
| Gateway rewrite host/path. | Xác định **public URI đáng tin** cho `htu`, không dùng header `X-Forwarded-*` chưa được làm sạch. |

### Anti-replay store và tính nhất quán

```text
replay_key = protected_digest(
    trusted_RS_or_issuer_namespace,
    DPoP_key_thumbprint,
    jti
)

atomically_insert_if_absent(replay_key, ttl_covering_proof_window)
  -> success: proof chưa có trong cửa sổ, tiếp tục
  -> duplicate: từ chối proof đã sử dụng
  -> storage_error: không cấp quyền nếu route yêu cầu replay check
```

**Không dùng check-then-insert rời nhau.** Khi có hai RS node, dùng store chung/partitioning và consistency đủ để không chấp nhận hai proof trùng trong cùng cửa sổ. TTL phải **bao trùm thời gian proof còn có thể được chấp nhận**; nếu xóa `jti` quá sớm, proof cũ có thể được replay.

### DPoP không ký toàn bộ body hoặc query

Theo quy tắc DPoP, `htu` ràng buộc URI không bao gồm phần query/fragment. Proof cũng **không mặc nhiên ký nội dung JSON body**. DPoP chủ yếu là **proof of possession và request binding ở các trường đã chuẩn hóa**, không phải chữ ký end-to-end cho toàn bộ lệnh thanh toán. Khi nghiệp vụ nhạy cảm, cần authorization theo payload, transaction và idempotency; không coi DPoP tự bảo đảm mọi field không bị thay.

## 14. Threat model cho mTLS và khóa thiết bị

**RFC 8705** mô tả **certificate-bound access tokens**. AS ràng buộc access token với chứng chỉ Client; RS phải kiểm người trình token thực sự có **chứng chỉ đã được xác thực qua mTLS** khớp thumbprint:

```json
{
  "active": true,
  "aud": ["api://orders"],
  "cnf": {
    "x5t#S256": "CERT_SHA256_THUMBPRINT_DEMO"
  }
}
```

### Các câu hỏi trong threat review

1. mTLS được thiết lập ở **AS**, **RS**, **gateway** hay nhiều điểm? **Client certificate authentication tại AS** không tự động biến access token thành certificate-bound.
2. Ai chọn/kiểm chứng chỉ Client, chain và private key? Có reverse proxy terminate TLS không?
3. Backend xác minh thumbprint **từ TLS layer đã chứng thực** hay chỉ từ header `X-Client-Cert`?
4. Khi đổi chứng chỉ, token cũ có bị reject vì thumbprint thay đổi không? Chính sách rotation/overlap thế nào?
5. Nếu key/thiết bị mất hoặc bị chiếm, có thể revoke những token và grant liên quan trong thời gian nào?

### Không đánh đồng proof of possession với device attestation

Một chữ ký DPoP/mTLS chứng minh **bên gửi có thể dùng private key**. Nó **không tự chứng minh** private key đang ở Secure Enclave/TPM, thiết bị nguyên vẹn, người đang cầm máy là chủ tài khoản hoặc request được người dùng chấp thuận. Nếu threat model đòi các khẳng định đó, cần **enrollment, attestation, user authentication/presence và policy riêng**, đồng thời chấp nhận giới hạn phần cứng và khả năng malware sử dụng signer tại chỗ.

## 15. Độ trễ thu hồi và cache: threat model theo thời gian

Với opaque token, AS có thể revoke token trước `exp`. Nhưng RS/gateway thường không hỏi AS trên **mỗi** request nếu có cache introspection.

```text
T0:        AS cấp token A (exp=T0+600)
T0+30:     Gateway introspect A -> active=true; cache 30 giây
T0+35:     Attacker lấy bản sao A
T0+40:     AS commit revoke A
T0+41..60: Gateway có thể còn cache positive theo policy
T0+60+:    Cache hết TTL / invalidation đã đến -> introspect lại
            -> active=false -> từ chối A
```

**Cửa sổ rủi ro** không nhất thiết kết thúc tại thời điểm AS nhận revoke. Với positive cache còn hạn, RS có thể chưa thấy thay đổi; việc này phải được nêu rõ trong risk register và SLA.

### Nguyên tắc TTL

```text
remaining_token_lifetime = max(0, exp - now)
effective_cache_ttl = min(
    local_max_ttl,
    AS_permitted_ttl,
    remaining_token_lifetime,
    revocation_freshness_budget
)

if AS_response_has_no_store:
    do_not_cache()
```

`AS_permitted_ttl` và `revocation_freshness_budget` là giới hạn **theo cấu hình/hợp đồng**, không phải trường tự động của RFC 7662. Nếu introspection không có `exp` và AS cho phép cache, dùng TTL hữu hạn theo chính sách; không coi token tồn tại vĩnh viễn.

### Tính nhất quán của AS và RS

| Nguồn dữ liệu | Rủi ro replay | Câu hỏi cần kiểm thử |
|---|---|---|
| **AS primary Token Store** | Revocation chưa commit hoặc transaction lỗi. | HTTP 200 của revoke có phản ánh ghi có thẩm quyền đúng hợp đồng? |
| **AS read replica** | Replica lag đọc được trạng thái active cũ. | Introspection sau commit có độ mới đáp ứng SLA không? |
| **RS introspection cache** | Positive cache còn dùng sau revoke. | TTL/invalidation tối đa và `no-store` có được tôn trọng không? |
| **Gateway/edge cache** | Một tầng cache ngoài RS giữ metadata hoặc nội dung không đúng identity. | Có cache riêng nào bị bỏ sót khi đánh giá propagation delay? |
| **Replay `jti` store** | Proof được chấp nhận ở node khác hoặc sau TTL quá ngắn. | Atomicity, retention và failover consistency? |

**Fail closed không có nghĩa trả 401 cho mọi lỗi**. Khi AS timeout hoặc replay store hỏng, RS không được cấp quyền nếu không có bằng chứng hợp lệ; HTTP **503** có thể phản ánh lỗi phụ thuộc chính xác hơn so với `invalid_token`.

## 16. Threat model cho nghiệp vụ: replay tạo side effect

Một attacker không nhất thiết cần quyền cao để gây hại nếu API có chức năng thực hiện lại một thao tác. Ví dụ:

```http
POST /payments/refund HTTP/1.1
Host: api.example.test
Authorization: Bearer opa_DEMO_PAYMENT_TOKEN
Idempotency-Key: refund-request-demo-001
Content-Type: application/json

{
  "payment_id": "payment-42",
  "amount": 10000
}
```

Ngay cả Client hợp lệ có thể retry request sau timeout; nếu nghiệp vụ **thực thi lại** khi nhận request giống nhau, có thể hoàn tiền hai lần. **DPoP chỉ chống dùng lại proof**, nhưng Client có thể tạo **proof mới hợp lệ** để retry cùng thao tác. Do đó:

- **OAuth token validation:** ai được trình credential, token active/scope/audience/binding?
- **Business authorization:** chủ thể có được phép hoàn tiền cho `payment-42` và số tiền đó không?
- **Idempotency/transaction:** một thao tác logic có được thực thi **tối đa một lần theo hợp đồng** hay không?

Một `Idempotency-Key` chỉ có tác dụng khi backend ràng buộc nó với **identity/tenant, operation, payload fingerprint** và trạng thái giao dịch, đồng thời lưu/kiểm **nguyên tử**. Không dùng `jti` DPoP làm khóa idempotency nghiệp vụ vì mỗi lần retry hợp lệ phải tạo proof mới.

### Threat scenario mới cần thêm vào risk register

Nếu payload đã được cho phép bởi token và Client nhưng **thời điểm thay đổi** không được kiểm, một hành động cũ có thể được thực hiện khi trạng thái đối tượng đã thay đổi. Các thao tác nhạy cảm cần **business precondition** như version/ETag, hạn giao dịch, trạng thái đơn hàng và kiểm quyền tại thời điểm commit, không chỉ dựa vào `active:true` từ cache.

## 17. Kế hoạch kiểm thử red-team/QA theo từng đường tấn công

Không cần gây sự cố ở production để chứng minh threat model. Tạo **token giả hợp lệ trong test environment**, fake clock, fault injection và môi trường nhiều node khi cần.

### Ma trận threat → test → acceptance

| Threat ID | Mô phỏng kiểm thử | Điều kiện đạt |
|---|---|---|
| **T1** | Gửi token giả qua gateway và khảo sát log/APM/test traces. | Không có raw `Authorization`/opaque token ở nơi không được phép. |
| **T1/T4** | Lấy token DPoP-bound rồi gửi không proof. | RS/gateway từ chối, không downgrade Bearer. |
| **T2** | Token `aud=api://orders` gọi `api://payments`. | Từ chối sai audience dù `active:true`. |
| **T3** | Revoke token đang active, cache vẫn có entry cũ. | Thời gian hội tụ nằm trong SLA; không cache vượt `exp`/`no-store`. |
| **T4** | Thử proof chữ ký hợp lệ nhưng khóa khác `cnf.jkt`. | Từ chối mismatch binding. |
| **T5** | Replay một proof `jti=J1` trên hai RS node. | Không có hai lần chấp nhận cùng proof trong cửa sổ; replay store nguyên tử. |
| **T5** | Chạy đua attacker/Client dùng proof chưa thấy lần đầu. | Có đánh giá rủi ro còn lại, TLS và guardrails; không tuyên bố “không thể”. |
| **T6** | Giả lập signer bị lạm dụng trong môi trường test. | Có giám sát, revoke/recovery và giới hạn quyền/nghiệp vụ. |
| **T7** | Gửi `X-Verified-Subject: admin` từ Internet. | Header bị xóa/bỏ qua; backend không cấp quyền. |
| **T8** | Redeem cùng authorization code hai lần. | Code single-use; lần sau bị từ chối phù hợp grant. |
| **T8** | Reuse refresh token đã rotation, hai request song song. | Không cấp token trái chính sách; xử lý family/reuse detection. |
| **T9** | Retry POST cùng idempotency key/payload. | Chỉ một side effect theo hợp đồng; conflict khi payload khác. |
| **Sự cố AS** | Introspection 5xx/timeout, không có cache còn hạn. | RS không cấp quyền; trả lỗi phụ thuộc phù hợp. |
| **Sai metadata** | `active="true"` dạng chuỗi hoặc thiếu `cnf` khi bắt buộc. | Không cấp quyền do không có bằng chứng đúng schema. |
| **Proxy** | Rewrite host/path và forged `X-Forwarded-Host`. | DPoP `htu` được kiểm theo public URI tin cậy, không bypass. |
| **mTLS** | Trình bound token với chứng chỉ không khớp. | Không cấp quyền dù token active và scope đúng. |

### Dùng fake clock để kiểm time window

```text
proof_iat = T0
proof_acceptance_window = W

At T0:      first use P may pass if all conditions valid
At T0 + 1:  replay P must be rejected
At T0 + W:  result follows documented freshness boundary
After W:    P is rejected as stale

replay_store_retention >= the entire period P can be accepted
```

**Không dùng `sleep` để suy ra chính xác ranh giới** khi có thể tiêm đồng hồ vào AS/RS/replay store. Với nhiều node, test bằng concurrency barrier thay vì gửi tuần tự rồi tin kết quả sẽ đại diện cho race.

### Unit test của kiểm audience và replay key

```typescript
type Introspection = {
  active: boolean;
  aud: string[];
};

function acceptsAudience(
  info: Introspection,
  expected: string
): boolean {
  return info.active === true && info.aud.includes(expected);
}

// Mã minh họa: production cần validate JSON schema trước hàm này.
const orders = {
  active: true,
  aud: ["api://orders"]
};

if (!acceptsAudience(orders, "api://orders")) {
  throw new Error("Unexpected denial");
}
if (acceptsAudience(orders, "api://payments")) {
  throw new Error("Audience substitution vulnerability");
}
```

Đoạn test chỉ minh họa **so khớp audience theo danh sách đã parse**, không kiểm được sender binding hoặc mạng. Cần integration/end-to-end tests với AS và RS/gateway thật trong môi trường kiểm thử; tránh tuyên bố unit test đã đóng toàn bộ threat T2/T4/T5.

## 18. Phát hiện replay và ứng cứu sự cố

**Không thể xác định chắc chắn attacker chỉ từ IP địa lý hoặc việc cùng một bearer token xuất hiện nhiều lần.** Mobile users, NAT, proxy và retry hợp lệ cũng tạo nhiều request có cùng token; với bearer token, điều đó là hành vi bình thường.

### Tín hiệu nên quan sát

| Metric / event | Giá trị phân tích |
|---|---|
| `jti` DPoP duplicate theo khóa/RS đã được bảo vệ. | Replay proof hoặc Client retry proof không đúng cách. |
| DPoP `ath`, `htm`, `htu` mismatch. | Token substitution, path rewrite sai hoặc replay sai target. |
| mTLS thumbprint mismatch. | Sender binding failure, cấu hình chứng chỉ hoặc token bị đánh cắp. |
| 401 `invalid_token` và introspection `active:false`. | Token hết hạn, thu hồi, không tồn tại hoặc chính sách không công nhận. |
| Nhiều token/Client từ nguồn bất thường theo risk model. | Gợi ý token leak/credential misuse, **không phải kết luận tự động**. |
| Revocation commit → RS denial latency. | Đo SLA thu hồi và cache/replica stale. |
| Replay store insert conflict hoặc outage. | Bất thường proof và nguy cơ thiếu bảo đảm anti-replay. |
| Các sự kiện thay đổi route/headers/proxy settings. | Phát hiện bypass do cấu hình/chuyển boundary. |

**Không ghi nguyên token, DPoP proof, refresh token, `Authorization`, private key hoặc credential introspection** vào log để “chứng minh replay”. Dùng correlation ID, token reference nội bộ có phân quyền và sự kiện kiểm chứng đã redact.

### Playbook ứng cứu ngắn

1. **Phân loại** đang bị lộ raw bearer token, DPoP proof, refresh token hay private key/khả năng ký.
2. **Khoanh vùng** issuer, Client, subject, tenant, audience và các RS có thể chấp nhận credential.
3. **Thu hồi/rotate** theo chính sách: access token, refresh family, grant hoặc khóa; tránh thu hồi nhầm Client khác.
4. **Vô hiệu hóa cache** nếu có sự kiện invalidation đáng tin; đo thời gian hội tụ của từng RS.
5. **Sửa nguồn lộ** (log, APM, XSS, proxy, storage, signer permissions), không chỉ tăng TTL/revoke cho có.
6. **Đối chiếu side effects** đã xảy ra trước revoke; nếu có thanh toán/đơn hàng cần cơ chế nghiệp vụ khắc phục.
7. **Cập nhật threat model**: tiền điều kiện nào đã trở thành thực tế, biện pháp nào thất bại, test regression nào phải thêm.

### Quy tắc giao tiếp khi xảy ra sự cố

Không nên nói “token đã được thu hồi nên không có dữ liệu nào bị truy cập” nếu chưa rà soát **thời điểm token bị lộ, lần dùng đầu, cache, log và các RS**. Thu hồi chỉ cắt quyền ở tương lai theo độ trễ hệ thống; không đảo ngược dữ liệu đã đọc hoặc side effect đã hoàn tất.

## 19. Thiết kế review: quyết định control theo mức rủi ro

Một nhóm kiến trúc có thể dùng bảng sau để chọn control phù hợp, không cần áp dụng giải pháp nặng nhất cho mọi hệ thống:

| Điều kiện hệ thống | Control tối thiểu cần xét | Quyết định cần ghi |
|---|---|---|
| API chỉ đọc, dữ liệu nhạy cảm thấp, Client confidential. | TLS, không log token, audience/scope, TTL, introspection và revoke. | Có chấp nhận bearer access token không? |
| API đọc dữ liệu cá nhân quan trọng qua public Client. | Threat model XSS/device theft, BFF khi phù hợp, token TTL ngắn, DPoP nếu AS/RS hỗ trợ. | Rủi ro khi token lộ nhưng key không lộ là bao nhiêu? |
| API hoàn tiền/thao tác tài chính. | Sender-constrained token khi khả thi, quyền nghiệp vụ chi tiết, idempotency, audit và revocation SLA. | Có cần bảo vệ cả token replay và duplicate transaction không? |
| Hệ thống nhiều gateway/region. | Replay store phân tán/nonce policy, cache propagation, consistency và fail-closed. | Cross-node `jti` uniqueness và độ trễ revoke được bảo đảm ra sao? |
| Backend có đường gọi trực tiếp. | RS tự xác minh hoặc chặn direct traffic, internal service authentication. | Gateway có bị bypass không? |
| Khóa thiết bị có thể bị malware sử dụng. | Device security, key isolation, user presence khi phù hợp, recovery và token/session revoke. | Có cần attestation hoặc kiểm soát thiết bị nâng cao không? |

**Tiêu chí chấp nhận rủi ro phải có người chịu trách nhiệm**, bằng chứng kiểm thử và thời điểm review lại. Không hợp lý khi gán “Đã xử lý T5” chỉ vì một môi trường test một node chặn trùng `jti` nhưng production chạy ba region.

### Template một quyết định kiến trúc

```text
Threat ID:          T3 - token active cache after revocation
Business impact:    unauthorized API access after grant revoked
Affected boundary:  AS -> RS/gateway introspection cache
Chosen design:      positive cache <= policy budget, invalidation enabled
Residual risk:      bounded propagation delay during network partition
Validation:         test revoke with cache warm, multi-region, AS outage
Owner:              AS and API platform owners
Acceptance:         evidence that measured delay meets approved SLA
Review trigger:     new cache layer, higher token TTL, new API scope/region
```

## 20. Checklist cuối cùng và điều cần nhớ

Khi hoàn thiện threat model **Token replay**, kiểm tra:

1. **Đã mô tả mục tiêu attacker và tài sản bị ảnh hưởng**, không chỉ nói “token bị đánh cắp”.
2. **Đã định nghĩa threat actor và năng lực**: chỉ token, token + proof, hay token + private key/signer.
3. **Đã vẽ đường dữ liệu và trust boundaries** giữa Client, gateway, RS, AS, store, replay cache và observability.
4. **Đã phân biệt bearer token dùng nhiều lần hợp lệ với replay trái phép**; không biến access token thông thường thành single-use token ngoài chính sách.
5. **Đã kiểm nguồn lộ credential**: log/APM, URL, TLS termination, browser/mobile storage, backend forwarding.
6. **Đã kiểm audience/scope theo RS đích**, không chỉ `active:true` hoặc một Client ID.
7. **Đã xác minh sender binding ở RS** khi AS phát DPoP/mTLS-bound token; không downgrade sang Bearer.
8. **Đã xét DPoP first-use race, `jti` replay và key compromise**, không hứa bảo vệ tuyệt đối.
9. **Đã phân tích revocation/cache/replica theo thời gian**, biết rõ độ trễ cho phép và fail-closed policy.
10. **Đã kiểm code/refresh replay và business idempotency** như các đường tấn công riêng, với transaction/rotation.
11. **Đã gắn mỗi threat với owner, control và test**, có risk register, bằng chứng acceptance và residual risk.
12. **Đã có kế hoạch giám sát/ứng cứu** không ghi raw token hoặc khóa nhạy cảm, và có trigger cập nhật threat model.

**Ghi nhớ cốt lõi:** Threat model Token replay không kết thúc ở câu “opaque token được AS introspect và trả `active:true`”. **Introspection kiểm trạng thái token**, còn **sender binding chứng minh khả năng dùng khóa**, **audience/scope giới hạn mục đích**, **cache/revocation quyết định độ mới**, **quyền nghiệp vụ quyết định thao tác**. Kẻ tấn công có thể thắng khi một trong các lớp này bị bỏ qua hoặc đặt sai ranh giới tin cậy. Một threat model hữu ích phải chuyển các giả định thành **kịch bản có điều kiện, control cụ thể, test đo được và rủi ro còn lại được chấp nhận có trách nhiệm**.

### Tài liệu tiêu chuẩn

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7523 — JWT Profile for OAuth 2.0 Client Authentication and Authorization Grants](https://www.rfc-editor.org/rfc/rfc7523)
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
