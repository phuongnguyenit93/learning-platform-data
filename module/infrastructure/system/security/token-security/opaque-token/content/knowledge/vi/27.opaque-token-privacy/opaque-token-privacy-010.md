# Đánh giá privacy cho opaque access token trong OAuth 2.0

## 1. Tại sao phải đánh giá quyền riêng tư nếu token đã là opaque?

Giả sử một ứng dụng thương mại điện tử dùng **opaque access token** để truy cập `orders-api`. Access token là một chuỗi ngẫu nhiên, không chứa email hoặc tên người dùng. Đội phát triển có thể kết luận: “Token không có thông tin cá nhân, nên không có vấn đề privacy”.

Kết luận ấy thiếu nhiều phần quan trọng. Authorization Server (AS) vẫn có khả năng **ánh xạ token sang người dùng, Client, grant, scope và audience**. Resource Server (RS) có thể nhận `sub`, `client_id` hoặc các metadata khác qua **token introspection RFC 7662**. Gateway, log, APM, SIEM và cache còn có thể lưu **token fingerprint, IP, thời điểm, API được gọi và tài nguyên đã truy cập**. Khi kết hợp lại, những dấu vết đó có thể nhận dạng hoặc theo dõi một người.

**Đánh giá privacy** là hoạt động có cấu trúc để trả lời: *Ai xử lý dữ liệu nào, vì mục đích gì, dữ liệu đi qua đâu, được liên kết ra sao, tồn tại bao lâu, có những nguy cơ nào đối với cá nhân và các kiểm soát có thực sự hiệu quả không?*

Trong module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, chương **Privacy**, bài **“Đánh giá privacy”** tập trung áp dụng phương pháp này vào vòng đời **opaque access token của OAuth 2.0**: từ phát hành, lưu trạng thái, introspection, cấp quyền tại RS, caching, logging, expiration và revocation đến xử lý sự cố. Bài cũng phân biệt với JWT và xem xét khả năng chịu lỗi để không đánh đổi an ninh token lấy việc giảm dữ liệu một cách sai lệch.

> **Nguyên tắc xuất phát:** Opaque token giảm khả năng đọc trực tiếp metadata từ **giá trị token** nếu token được thiết kế đúng. Nó không bảo đảm hệ thống không xử lý dữ liệu nhận dạng, không ngăn correlation và không thay thế việc đánh giá privacy end-to-end.

## 2. Kết quả cần có sau một privacy assessment

Một buổi thảo luận “chúng ta không log token” chưa đủ. Kết quả đánh giá nên tạo ra các **đầu ra có thể kiểm chứng**:

| Đầu ra | Câu hỏi phải trả lời |
| --- | --- |
| **Phạm vi và mục đích xử lý** | Quy trình OAuth và các hệ thống nào được đánh giá? |
| **Data inventory** | Những loại dữ liệu, định danh và credential nào tồn tại, ở đâu? |
| **Data-flow map** | Dữ liệu truyền qua AS, Client, RS, gateway, kho và bên thứ ba như thế nào? |
| **Bảng vai trò/quyền truy cập** | Ai nhìn thấy raw token, `sub`, scope, logs, khóa và mapping? |
| **Privacy threat model** | Ai có thể nhận dạng, liên kết, suy luận hoặc sử dụng dữ liệu trái mục đích? |
| **Risk register** | Những nguy cơ nào, khả năng và hậu quả ra sao, ai chịu trách nhiệm? |
| **Control plan** | Data minimization, pseudonym, access control, TTL, retention, logging redaction... |
| **Test evidence** | Test/quan sát nào chứng minh kiểm soát đã hoạt động? |
| **Residual-risk decision** | Sau kiểm soát còn rủi ro nào, ai phê duyệt hoặc yêu cầu sửa? |
| **Review trigger** | Khi nào phải đánh giá lại sau khi đổi token format, issuer, Client hoặc luật áp dụng? |

Đánh giá hữu ích khi **có người phụ trách, có bằng chứng và ảnh hưởng được quyết định kỹ thuật**, chứ không chỉ điền đủ ô của một biểu mẫu.

## 3. Privacy assessment, PIA và DPIA: không nên đánh đồng

Trong thực tế có thể gặp các tên:

- **Privacy assessment:** Đánh giá ảnh hưởng đến quyền riêng tư theo cách tổng quát, có thể là review nội bộ về thiết kế.
- **PIA — Privacy Impact Assessment:** Quy trình đánh giá tác động tới quyền riêng tư, có phương pháp và đầu ra rõ.
- **DPIA — Data Protection Impact Assessment:** Một loại đánh giá tác động bảo vệ dữ liệu theo quy định pháp luật áp dụng trong những trường hợp nhất định.
- **Threat modeling:** Phân tích đe dọa và cách giảm thiểu; có thể chuyên về bảo mật hoặc quyền riêng tư.

Những thuật ngữ này **có giao nhau nhưng không hoàn toàn thay thế nhau**. Không có quy tắc kỹ thuật chung rằng *mọi ứng dụng OAuth đều buộc phải làm DPIA theo cùng một mẫu*. Nghĩa vụ pháp lý phụ thuộc **khu vực, vai trò tổ chức, loại dữ liệu, quy mô và cách xử lý thực tế**; cần xác minh với nhóm phụ trách privacy/pháp lý khi áp dụng.

Bài này dùng **privacy assessment theo nghĩa thực hành kỹ thuật**: xem xét hệ thống, lập rủi ro và kiểm chứng các biện pháp. Phương pháp có thể trở thành một phần đầu vào cho PIA/DPIA chính thức nếu tổ chức yêu cầu.

## 4. Đặt phạm vi: đánh giá một API hay toàn bộ hệ sinh thái OAuth?

Ví dụ hệ thống:

```text
Mobile Client -> Authorization Server -> token/grant store
Mobile Client -> API Gateway -> orders-api
orders-api -> Authorization Server /introspect
orders-api -> order database
AS / Gateway / RS -> logs, APM, SIEM, security analytics
```

Một đánh giá chỉ xem **response JSON của token endpoint** có thể bỏ qua rủi ro lớn nhất: **AS trả user identifier qua introspection cho mọi RS**, hoặc **APM ghi đầy đủ Bearer header**.

Vì vậy phải xác định **cả các luồng liên quan trực tiếp và các bản sao phụ**:

1. OAuth Client và thiết bị/browser, kể cả BFF nếu có.
2. AS, IdP nếu tách biệt, token/grant/session store.
3. RS, gateway, service mesh, reverse proxy và introspection cache.
4. Kho ứng dụng nghiệp vụ liên kết `sub` với đơn hàng hoặc khách hàng.
5. Logging, tracing, APM, SIEM, data warehouse, backups và support tooling.
6. Đối tác/processor bên ngoài được phép nhận metadata hoặc sự kiện.
7. Các **issuer, tenant, environment, region** có thể làm phạm vi dữ liệu thay đổi.

**Không tự mở rộng phạm vi thành mọi hệ thống của công ty**, nhưng cũng không dừng trước một nơi thực sự đang **nhận hoặc lưu dữ liệu được tạo từ token**.

## 5. Xác định vai trò và chủ thể dữ liệu trong hệ thống

Đánh giá cần phân biệt **vai trò giao thức** với **vai trò trách nhiệm bảo vệ dữ liệu**:

| Vai trò giao thức | Công việc | Câu hỏi privacy |
| --- | --- | --- |
| **Resource Owner / người dùng** | Ủy quyền truy cập tài nguyên khi luồng áp dụng | Người dùng có được thông báo rõ phạm vi dữ liệu bị xử lý không? |
| **OAuth Client** | Xin và trình token, có thể giữ session | Client có thấy hoặc giữ PII không cần thiết? |
| **Authorization Server (AS)** | Cấp và quản lý token/grant, introspection | Ai được đọc token mapping, metadata, logs và audit? |
| **Resource Server (RS)** | Xác minh token, quyết định quyền truy cập API | RS cần `sub` hay email, và giữ chúng bao lâu? |
| **Identity Provider (IdP)** nếu tách biệt | Xác thực người dùng | Dữ liệu danh tính nào được truyền sang AS và vì sao? |
| **Operations/security analytics** | Quan sát, điều tra, ứng cứu | Có cần ID ổn định toàn hệ thống hay chỉ fingerprint có thời hạn? |
| **Đơn vị xử lý/bên thứ ba** | Hosting, monitoring, SIEM, support | Họ có nhận credential hoặc PII quá mức cần thiết không? |

**Controller/processor** hoặc các vai trò tương đương là phân loại **theo luật và quan hệ xử lý dữ liệu**, không tự động tương ứng 1–1 với “AS” hoặc “RS”. Ví dụ AS và RS có thể cùng tổ chức, hoặc thuộc hai tổ chức khác nhau; phải đánh giá sự thật triển khai và hợp đồng cụ thể.

Một `client_credentials` access token có thể đại diện **service principal**, không nhất thiết có người dùng cuối. Dù vậy, log liên kết token tới nhân viên vận hành, thiết bị hoặc request có thể vẫn chứa dữ liệu cá nhân.

## 6. Vẽ data-flow và đánh dấu ranh giới tin cậy

```mermaid
flowchart LR
    U[Người dùng] --> C[OAuth Client]
    C -->|Authorization / token request| A[Authorization Server]
    A -->|Opaque token| C
    A -->|Digest và metadata| D[(Token / grant store)]
    C -->|Authorization header| G[Gateway]
    G -->|Request| R[Resource Server]
    R -->|Introspection đã xác thực| A
    A -->|Metadata tối thiểu| R
    R -->|Object authorization| B[(Business data)]
    G -. Event đã redact .-> L[(Logs / APM)]
    R -. Event đã redact .-> L
    A -. Event đã redact .-> L
    L --> S[Security analytics]
```

Trong sơ đồ, cần đánh dấu **nơi dữ liệu có thể thay đổi người kiểm soát hoặc mức tin cậy**:

- **Client → AS/RS:** Credential có thể ở thiết bị không tin cậy và đi qua proxy.
- **RS → AS:** Introspection caller được xác thực; response phải giới hạn đúng bên nhận.
- **AS → token store:** Internal subject mapping thường nhạy cảm hơn giá trị opaque token.
- **AS/RS → logs/SIEM:** Dữ liệu rời đường giao dịch chính, có thể được lưu lâu và có nhiều người đọc.
- **RS → business DB:** Subject reference có thể được join với dữ liệu nhận dạng trực tiếp.
- **Hệ thống nội bộ → vendor bên ngoài:** Cần xem hợp đồng, nơi lưu và thời hạn, không suy đoán dữ liệu không rời tổ chức.

Một **trust boundary** không tự bảo đảm an toàn; cần chứng minh bằng TLS, IAM, policy, logging và kiến trúc triển khai thực tế.

## 7. Phân loại dữ liệu: direct identifier, pseudonym, metadata và credential

| Dữ liệu | Nguồn | Có thể dùng để nhận dạng hoặc liên kết? | Cách xử lý |
| --- | --- | --- | --- |
| Email, họ tên, số điện thoại | Hồ sơ người dùng | **Trực tiếp**, thường dễ nhận diện | Không nhúng token nếu không cần, bảo vệ riêng |
| `sub`/user ID | AS/IdP | **Gián tiếp**, thường ánh xạ được tới người cụ thể | Namespace theo issuer, giảm chia sẻ, retention |
| Pairwise/resource-specific pseudonym | AS identity mapping | Liên kết trong phạm vi, vẫn là pseudonymous | Giới hạn mapping và quyền join |
| `client_id` | AS Client registry | Có thể tiết lộ app/doanh nghiệp hoặc liên kết hoạt động | Chỉ trả cho bên cần biết |
| `aud` và `scope` | AS policy/token state | Tiết lộ các API/quyền nhạy cảm | Cấp tối thiểu, chỉ tiết lộ theo RS |
| `exp`/`iat` | AS token lifecycle | Có thể tiết lộ thời điểm hoạt động | Chỉ giữ khi cần validation/điều tra |
| Raw access/refresh token | Client và AS | **Credential dùng được**, liên kết được qua lookup | Không log, giới hạn quyền đọc, rotate/revoke |
| Token HMAC fingerprint | AS/RS telemetry | Có thể liên kết các request theo token | Khóa/retention riêng, giới hạn phạm vi |
| IP/ASN/route/timestamp | Gateway/RS/log | Có thể kết hợp nhận diện hoặc theo dõi | Data minimization, aggregation, retention |
| `cnf.jkt` / certificate thumbprint | Sender-constrained profile | Có thể liên kết với khóa/workload/thiết bị | Chỉ giữ theo nhu cầu xác minh |

**Pseudonymous không đồng nghĩa anonymous.** Nếu AS có bảng mapping hoặc một hệ thống khác có khả năng join, định danh vẫn liên quan tới chủ thể có thể được nhận diện.

Ngược lại, không phải mọi `client_id` hoặc issuer URL luôn là dữ liệu cá nhân. Cần đánh giá **ngữ cảnh**: nó có gắn một cá nhân cụ thể hoặc cho phép link tới cá nhân đó không?

## 8. Phân biệt privacy risk với security risk của bearer token

Hai câu hỏi liên quan nhưng khác nhau:

- **Security:** Nếu token bị lộ, attacker có sử dụng được để truy cập API hay không?
- **Privacy:** Những dữ liệu và hành vi của cá nhân có thể bị **tiết lộ, liên kết, suy luận, giám sát hoặc xử lý sai mục đích** tới mức nào?

Ví dụ **HMAC lookup digest** giúp một bản sao database không dễ cung cấp raw bearer token nếu token đủ entropy và khóa HMAC được bảo vệ. Nhưng database đó vẫn có thể chứa `sub`, Client, scope, audience và timestamp để **dựng quan hệ người dùng**. Vì thế:

```text
Digest at rest: giảm rủi ro raw token bị lấy từ DB.
Metadata minimization: giảm dữ liệu danh tính bị lộ từ DB.
IAM / encryption / retention: giảm truy cập và thời gian phơi bày.
Authorization: chặn dùng token để đọc record không có quyền.
```

Một privacy assessment phải xem **cả khả năng credential bị lạm dụng** lẫn **khả năng dữ liệu bị khai thác khi credential chưa bị lộ**.

## 9. Phân tích rủi ro privacy với LINDDUN

**LINDDUN** là một khung gợi ý phân tích mối đe dọa quyền riêng tư. Có thể dùng các nhóm sau để rà soát hệ OAuth:

| Nhóm | Câu hỏi áp dụng cho opaque token |
| --- | --- |
| **Linkability** | Có thể nối hoạt động của cùng người giữa hai RS qua `sub`/token fingerprint/IP không? |
| **Identifiability** | Một bên có thể dùng metadata để xác định tên/email của chủ token không? |
| **Non-repudiation** | Log chi tiết có tạo hồ sơ bằng chứng hoạt động cá nhân vượt nhu cầu và retention hợp lý không? |
| **Detectability** | Bên không có quyền có nhận ra một người đang sử dụng dịch vụ hay có token active không? |
| **Disclosure of information** | Introspection/log/cache có tiết lộ PII hoặc grant metadata cho caller không được phép không? |
| **Unawareness** | Người dùng/các bên liên quan có biết dữ liệu nào đang được thu, theo dõi hoặc chia sẻ không? |
| **Non-compliance** | Cách xử lý có trái chính sách, hợp đồng hoặc quy định áp dụng không? |

Đây là **lăng kính phân tích**, không phải bằng chứng rằng tổ chức tuân thủ pháp luật hay đã đạt chứng nhận LINDDUN. Mỗi threat cần được nối tới **data flow, actor, điều kiện xảy ra, hậu quả và biện pháp cụ thể**.

## 10. Privacy threat scenarios theo đường đi của token

```mermaid
flowchart TD
    A[Opaque access token và metadata]
    A --> B[AS token/subject mapping]
    A --> C[Introspection response]
    A --> D[Gateway / APM / logs]
    A --> E[RS cache]
    B --> F[Re-identification từ user store]
    C --> G[Metadata disclosure tới sai RS]
    D --> H[Credential leak hoặc behavior tracking]
    E --> I[Long-lived subject cache và cross-tenant link]
    F --> J[Privacy harm]
    G --> J
    H --> J
    I --> J
```

Ví dụ cụ thể:

1. **Introspection enumeration:** Một Client không được phép biết token có tồn tại được gọi `/introspect` và nhận email của chủ token.
2. **Cross-resource correlation:** `orders-api` và `billing-api` nhận cùng `sub=user-123`; bên có logs từ cả hai có thể dựng hồ sơ hành vi.
3. **Logging credential:** Gateway lưu nguyên `Authorization` header; kẻ tấn công đọc log có thể dùng bearer token.
4. **Excessive metadata:** AS trả email/phone/address trong introspection cho mọi RS dù route chỉ cần scope.
5. **Cross-tenant cache reuse:** Cache metadata không tách issuer/tenant, dẫn tới tiết lộ định danh hoặc cấp quyền nhầm.
6. **Unauthorized joining:** Analytics dùng `token_ref`/`sub` để liên kết dữ liệu bảo mật với marketing ngoài mục đích đã được phê duyệt.
7. **Over-retention:** Token hết hạn nhưng cả introspection JSON và user IP vẫn được lưu trong backups/logs nhiều năm không có lý do rõ.
8. **Re-identification:** Pseudonym bị join với email qua một bảng mapping mà quá nhiều nhân viên có quyền đọc.

Một số trường hợp cũng là **lỗi bảo mật**; đánh giá privacy ghi lại **hậu quả với cá nhân** thay vì chỉ ghi mức nguy hiểm của máy chủ.

## 11. Xác định data flow nào thực sự cần danh tính

Đối với một route `GET /orders/42`, RS có thể cần **subject reference** để so quyền trên bản ghi. Nhưng nó **không cần mặc định biết tên, email, số điện thoại hay ngày sinh**.

| Trường hợp dùng | Trường có thể cần | Trường không nên đưa mặc định |
| --- | --- | --- |
| Kiểm token có hiệu lực | `active`, issuer/audience/time metadata theo contract | Email, tên đầy đủ, hồ sơ cá nhân |
| Kiểm route đọc đơn hàng | `scope=orders.read` và principal reference nếu cần | Số điện thoại, ngày sinh |
| Kiểm tenant/ownership | Tenant/principal reference có thẩm quyền | Email thô dùng làm khóa join |
| Service-to-service `client_credentials` | Client/service identity, scope, audience | Subject người dùng cuối không liên quan |
| Cấp trải nghiệm hiển thị tên người dùng | Claims hồ sơ qua kênh được phân quyền thích hợp | Nhồi profile vào mọi access token |
| Điều tra token misuse | Request ID, issuer, token HMAC fingerprint, reason code | Raw bearer token, toàn bộ subject profile |

**Data minimization không được làm mất authorization.** Nếu RS cần `aud`, `scope` và một subject reference đáng tin để bảo vệ route, không thể “giữ riêng tư” bằng cách bỏ tất cả rồi cho phép request dựa vào `active:true`.

Khi một API có quy trình nghiệp vụ cần thông tin trực tiếp, hãy xác định **mục đích và kênh lấy dữ liệu riêng**, thay vì làm introspection thành API hồ sơ người dùng.

## 12. Opaque token, JWT JWS và JWE trong privacy assessment

| Tiêu chí | Opaque access token ngẫu nhiên | JWT JWS access token | JWT/JWE được mã hóa đúng profile |
| --- | --- | --- | --- |
| Giá trị token có chứa claim dễ đọc? | Thường không, nếu chỉ là reference | **Có**: payload được Base64URL encode, không bảo mật bằng chữ ký | Nội dung được bảo mật với khóa mã hóa phù hợp |
| Khi token nằm trong log | Không đọc metadata trực tiếp từ chuỗi, nhưng **vẫn lộ credential** | Có thể lộ **credential + claims** như `sub`/email/scope | Vẫn lộ credential, metadata còn tùy cấu trúc/profile |
| RS lấy metadata từ đâu? | AS introspection hoặc kênh tin cậy khác | Claims từ JWT **đã verify** | Giải mã + verify theo profile |
| Thu hồi sớm | AS có thể trả `active:false`, chịu cache/lag | Cần revocation state bổ sung nếu muốn chặn trước `exp` | Tùy kiến trúc validation/revocation |
| Kiểm soát disclosure | AS có thể hạn chế introspection theo RS caller | Claim có trong JWS thường lộ cho bên giữ token | Encryption có thể hạn chế ai đọc claims |
| Privacy tự động được giải quyết? | **Không** | **Không** | **Không** |

**Base64URL không phải mã hóa.** Chữ ký JWT JWS cung cấp tính toàn vẹn và xác thực issuer **nếu RS verify đúng**, chứ không ẩn `email` trong payload.

**Opaque cũng không phải ẩn danh**: AS và RS vẫn có thể liên kết token với cá nhân. Nếu opaque token bị tạo theo dạng `userId:timestamp:random`, nó còn có thể lộ ID ngay trong chuỗi.

Đánh giá phải xét **format + metadata disclosure + lưu trữ/retention + quyền truy cập + đối tượng nhận dữ liệu**, không chỉ chọn “opaque tốt hơn JWT”.

## 13. RFC 7662: metadata introspection là trọng tâm cần đánh giá

Theo **RFC 7662**, một phản hồi introspection thành công phải có **`active`**. Các trường như `scope`, `client_id`, `sub`, `username`, `aud`, `iss`, `exp`, `iat` và `nbf` là **metadata tùy chọn theo chuẩn**, dù hợp đồng AS–RS cụ thể có thể quy định phải có một số trường.

Ví dụ response **có thể quá rộng** cho API chỉ cần đọc đơn hàng:

```json
{
  "active": true,
  "sub": "user-global-123",
  "username": "user@example.test",
  "email": "user@example.test",
  "phone_number": "+00-0000-0000",
  "scope": "orders.read billing.read",
  "client_id": "shop-mobile",
  "aud": ["https://orders-api.example.test"],
  "iss": "https://auth.example.test",
  "exp": 1893456000
}
```

**`email` và `phone_number` là ví dụ extension application-specific**, không phải claim introspection bắt buộc. Nếu RS không cần chúng, AS không nên trả chỉ để tiện debug hoặc để giảm số lần gọi hồ sơ.

Một response thu hẹp:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["https://orders-api.example.test"],
  "scope": "orders.read",
  "sub": "orders-sub-b93",
  "exp": 1893456000
}
```

`orders-sub-b93` là subject reference theo resource **minh họa**, không phải format bắt buộc của OAuth. Nếu RS yêu cầu `cnf` để kiểm DPoP/mTLS binding, **AS vẫn phải cung cấp binding metadata cần thiết**; không được vì privacy mà làm mất an toàn trình token.

## 14. Xác thực caller và hạn chế tiết lộ khi introspection

Introspection không phải endpoint công khai để ai biết chuỗi token cũng lấy được identity metadata. Một contract nên yêu cầu:

1. RS hoặc introspection caller **được xác thực và phân quyền** theo client/workload identity.
2. AS xác định issuer/trust domain và token type từ dữ liệu **có thẩm quyền**.
3. AS kiểm token state, expiry, grant, revocation và **audience phù hợp với caller**.
4. AS chỉ trả **fields mà caller được phép biết**.
5. Với token không được công bố trạng thái cho caller, AS có thể dùng response `{"active":false}` theo chính sách để không tiết lộ metadata.
6. Endpoint có **rate limit, logs đã redact và giám sát** chống enumeration.
7. RS phải kiểm issuer/audience/scope, không mặc định `active:true` nghĩa request đã được cấp quyền.

```http
POST /introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <authorized-resource-server-credential>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=otk_example&token_type_hint=access_token
```

**HTTP 200 với `{"active":false}` nghĩa token không được coi là active**, không phải yêu cầu được phép. Nếu introspection trả timeout/`5xx`, **không được giả lập `active:true`**; fail closed hoặc lỗi dịch vụ theo contract.

### Tránh “scope laundering” khi giảm metadata

Chỉ tiết lộ `scope` phù hợp contract không có nghĩa **tạo ra một scope không thực sự được grant**. AS phải giữ sự thật về quyền đã cấp và RS phải kiểm **đúng scope route yêu cầu**, kể cả khi AS hạn chế các metadata dư thừa.

Tương tự, không sửa `aud` theo caller thành giá trị khiến token ban đầu không dành cho RS lại **có vẻ được cấp** cho RS đó. Data minimization không được phá tính toàn vẹn của authorization.

## 15. Subject identifier và rủi ro cross-resource correlation

Xét hai Resource Server:

```text
orders-api:
  sub = user-global-123

billing-api:
  sub = user-global-123

security logs:
  sub, route, method, timestamp, IP, client_id
```

Người đọc log của cả hai RS có thể liên kết **mua hàng** và **thanh toán** theo một `sub` ổn định. Khi kết hợp với bảng `user-global-123 → email`, họ có thể nhận dạng trực tiếp.

Một giải pháp có thể cân nhắc là **resource-specific pseudonym**:

```text
AS internal subject = internal-user-8ef
orders-api sub       = orders-sub-b93
billing-api sub      = billing-sub-f27

Protected mapping at AS:
  internal-user-8ef -> orders-sub-b93
  internal-user-8ef -> billing-sub-f27
```

Điều này giảm **liên kết dễ dàng qua một ID dùng chung**, nhưng không bảo đảm **unlinkability tuyệt đối**: IP, timestamp, Client, hành vi và dữ liệu nghiệp vụ vẫn có thể được join.

**OAuth 2.0 không mặc định cung cấp pairwise subject cho mọi RS.** OpenID Connect có khái niệm **pairwise subject identifier** theo ngữ cảnh relying party/sector; nếu học theo nguyên tắc đó trong OAuth, cần thiết kế mapping, tính ổn định, authorization và giới hạn chia sẻ rõ ràng.

## 16. Namespace của định danh: issuer, tenant và Client

`sub=user-123` của issuer A và `sub=user-123` của issuer B **không chứng minh cùng một người**. Cũng không thể tự suy `client_id` là user ID.

Ví dụ nguy cơ:

| Thiết kế | Hậu quả có thể xảy ra |
| --- | --- |
| Lưu mọi identity bằng `sub` trần | Cross-issuer/cross-tenant identity mix-up |
| Dùng email làm khóa join cho mọi RS | Re-identification dễ dàng, email thay đổi gây lỗi |
| Dùng global tenant ID trực tiếp trong token prefix | Tiết lộ tổ chức hoặc quan hệ dịch vụ |
| Cache introspection chỉ theo `sub` | Kết quả của token này bị tái dùng cho token/issuer khác |
| Dùng `client_id` như user identity | Liên kết sai nhiều user dùng chung ứng dụng |
| Dùng device ID chung xuyên nhiều mục đích | Cross-context tracking không cần thiết |

Một privacy review cần xác định **namespace hợp lệ** của mọi identifier: issuer, resource/sector, tenant, user vs service principal và thời gian hiệu lực. Nếu có re-mapping, phải kiểm tra **quyền trên dữ liệu và khả năng thu hồi** không bị mất.

## 17. Token generation và lưu trữ: bảo vệ cả credential lẫn metadata

Một opaque reference token có thể được tạo bằng CSPRNG:

```javascript
import { randomBytes, createHmac } from "node:crypto";

function createOpaqueAccessToken(lookupKey) {
  const rawToken = randomBytes(32).toString("base64url");
  const digest = createHmac("sha256", lookupKey)
    .update("oauth:opaque-access:v1:", "utf8")
    .update(rawToken, "ascii")
    .digest("hex");

  return { rawToken, digest };
}

// rawToken: chỉ trả cho Client qua endpoint bảo vệ bằng TLS.
// digest: lưu trong AS token store để tra lookup.
// Không ghi rawToken vào database logs, APM, SIEM hoặc URL.
```

**32 byte ngẫu nhiên** là ví dụ entropy mạnh khi CSPRNG hoạt động đúng; số byte, encoding và lifecycle phải đáp ứng policy hệ thống. Token không nên mã hóa email, subject, tenant hay scope trong một prefix dễ giải mã.

| Thao tác | Rủi ro privacy | Kiểm soát |
| --- | --- | --- |
| Lưu raw token trong DB | DB exposure có thể thành token theft | Lưu digest/HMAC khi kiến trúc cho phép |
| Lưu `sub`/scope/audience ở AS | Metadata có thể nhận dạng hoặc liên kết | IAM, retention, schema minimization |
| Sao chép token state vào backup | PII/credential tồn tại trong bản sao | Encrypt, access control, vòng đời backup |
| Dùng HMAC lookup key chung SIEM | Có thể liên kết hoặc ảnh hưởng phân quyền domain | Tách khóa mục đích và môi trường |
| Rotate HMAC key | Digest cũ không thể tự tính lại từ digest cũ | Key-version strategy, reissue/revoke theo policy |

**HMAC một chiều bảo vệ khả năng lấy raw credential từ bản sao DB** trong một số threat model; nó không tự mã hóa `sub`, `client_id`, `scope` hay timestamp trong các cột khác.

## 18. Token fingerprint trong audit: giảm rò token, nhưng còn linkability

Một SIEM muốn tương quan nhiều request dùng **cùng token** có thể dùng **HMAC fingerprint** riêng cho telemetry:

```text
token_ref = HMAC(
  telemetry_key,
  "token-audit:v1" || issuer_id || rs_id || token_type || raw_token
)
```

Lợi ích: không cần lưu raw bearer token để đối chiếu sự kiện. Rủi ro: một fingerprint ổn định có thể trở thành **tracking identifier**. Nếu nhiều RS dùng cùng fingerprint xuyên mọi dịch vụ, SIEM có thể tạo bản đồ hành vi chi tiết.

Các quyết định đánh giá phải ghi rõ:

1. Có cần correlation **trong một RS** hay **giữa nhiều RS**?
2. Ai được quyền tính, đọc hoặc join token fingerprint?
3. Tách domain theo **issuer/tenant/RS** có giảm khả năng theo dõi không?
4. Retention của fingerprint có dài hơn thời gian cần điều tra không?
5. Có ai dùng fingerprint làm **metric label cardinality cao** hoặc trả cho Client không?
6. Có giữ khóa HMAC độc lập với khóa tra token state và quản lý version không?

**Không nên hứa “anonymized” chỉ vì đã dùng HMAC.** Nếu vẫn join được các sự kiện hoặc có mapping bổ sung, đó thường là dạng **pseudonymization**, không phải loại bỏ hoàn toàn khả năng nhận dạng.

## 19. Log, APM, gateway và URL: những phép thử phải làm thật

Một lỗi thường gặp là code ứng dụng không log token, nhưng reverse proxy lại ghi **toàn bộ request headers**. Bài đánh giá phải **kiểm tra cấu hình thực tế ở từng hop**.

| Nguồn | Rủi ro | Phép thử |
| --- | --- | --- |
| Gateway access log | Raw `Authorization` header trong log | Gửi token giả vào môi trường test, kiểm log |
| APM tracing | Auto-capture token/cookie/DPoP proof | Inspect sample traces sau instrument |
| Mobile crash report | Ghi request/session object chứa token | Crash có kiểm soát và kiểm payload đã redact |
| Browser analytics | Đẩy `sub` hoặc token fingerprint sang vendor | Kiểm network event schema và field allowlist |
| Support ticket | Sao chép `curl` với bearer thật | Kiểm runbook, dùng request ID/token giả |
| URL/query | Token xuất hiện trong history/proxy/Referer | Lint route, test logs và redirect |
| SIEM export | Full introspection response chứa email/scope | Kiểm pipeline redaction và quyền export |
| Database debug | Log row token/subject mapping | Kiểm SQL logging theo môi trường |

**Không gửi bearer token trong URL** chỉ vì opaque token trông “vô nghĩa”. Truyền token qua `Authorization` header bằng TLS giúp giảm một số đường rò, nhưng **header cũng phải được redact** ở proxy/APM.

### Event tối thiểu thay vì log toàn bộ request

```json
{
  "event_id": "evt-req-18a",
  "occurred_at": "2030-04-03T09:00:00Z",
  "issuer_ref": "primary-auth",
  "rs_ref": "orders-api",
  "client_ref": "shop-mobile",
  "route_template": "/orders/{id}",
  "decision": "allowed",
  "reason_code": "ACTIVE_AND_OBJECT_ALLOWED",
  "token_ref": "scoped-hmac-fingerprint",
  "correlation_id": "req-98d"
}
```

Đây là schema **ứng dụng minh họa**, không phải trường bắt buộc của RFC 7662. Không dùng raw URL chứa email/ID nhạy cảm khi đã có **route template**.

## 20. Token introspection cache: cân bằng latency, revocation và privacy

RS có thể cache kết quả introspection dương để giảm số lần gọi AS. Privacy assessment cần xem:

- Metadata nào được cache? Có chứa `sub`, email, tenant, scope, `cnf` không?
- Ai đọc được cache? Có key là **raw token** dễ lộ trong dump/log không?
- Cache key có tách **issuer, RS/caller, tenant, trust context** khi ảnh hưởng kết quả không?
- TTL có giới hạn theo **`exp`, revocation staleness, clock safety margin và retention** không?
- Cache đã hết TTL có được tiếp tục dùng khi AS timeout không?
- Invalidation khi revoke hoặc đình chỉ issuer có xóa metadata nhạy cảm không?

Ví dụ policy TTL bảo thủ:

```text
positive_cache_ttl = min(
    configured_max_ttl,
    remaining_token_lifetime_if_known,
    allowed_revocation_staleness,
    privacy_cache_retention_limit,
    other_security_limits
)

if positive_cache_ttl <= 0:
    do_not_cache_positive_response()
```

Theo RFC 7662, `exp` là optional; nếu hợp đồng RS bắt buộc thì thiếu phải từ chối, còn nếu không thì dùng TTL bảo thủ được phê duyệt hoặc không cache. **Không tự chọn TTL dài vì AS đang chậm**.

**Fail closed:** khi không thể xác minh token vì cache hết hạn và AS lỗi, RS không được cho phép theo stale `active:true`. Có thể trả lỗi dịch vụ (`503` khi phù hợp) thay vì gọi mọi outage là token invalid.

**Privacy không biện minh cho việc xóa `cnf` bắt buộc** khỏi cached metadata khiến RS bỏ kiểm DPoP/mTLS. Cache có thể lưu binding metadata tin cậy; **sender proof của request hiện tại vẫn phải được xác minh mỗi request**.

## 21. Retention: dữ liệu nằm ở đâu sau khi token hết hạn?

`exp` chỉ là **hết thời hạn sử dụng token**, không tự xóa:

- Token/grant record tại AS.
- Logs chứa token fingerprint và request history.
- Introspection caches.
- Replicas, database snapshots và backups.
- SIEM, APM, support tickets hoặc data warehouse.

Ví dụ **bảng retention cần điền bằng chính sách thực tế**:

| Loại dữ liệu | Mục đích | Chủ sở hữu | Nguyên tắc thời hạn |
| --- | --- | --- | --- |
| Raw access token tại Client | Gọi RS trong thời gian còn hiệu lực | Client team | Không giữ sau khi hết nhu cầu/hết hạn theo policy |
| Token HMAC digest/metadata tại AS | Validation, revocation, audit | Identity team | Theo token lifecycle và retention đã phê duyệt |
| ROTATED refresh tombstone | Phát hiện reuse/replay | Identity/security | Đủ cho replay threat model; không giữ vô hạn |
| Positive introspection cache | Hiệu năng RS | API team | TTL ngắn, giới hạn exp/revocation và privacy |
| Token fingerprint audit | Điều tra lạm dụng | Security team | Chỉ thời gian cần cho mục đích được xác định |
| Gateway/APM event | Vận hành, chẩn đoán | Platform team | Trường tối thiểu, retention theo rủi ro |
| Backups | Phục hồi hệ thống | Infrastructure team | Retention, access, encryption và deletion procedures |
| Subject mapping per RS | Authorization và quản lý tài khoản | Identity/business team | Theo vòng đời quyền, account lifecycle và yêu cầu áp dụng |

**Không có con số 7, 30 hay 90 ngày phù hợp cho mọi tổ chức** chỉ dựa vào OAuth. Cần ghi lý do, chủ sở hữu, lịch xóa, các bản sao ngoại lệ và cách xác minh việc thực thi.

## 22. Privacy và revocation: vô hiệu hóa không phải xóa dữ liệu

**Revocation** nhằm ngăn token hoặc grant tiếp tục được sử dụng. **Privacy deletion** nhằm xử lý vòng đời dữ liệu theo mục đích/quy định phù hợp. Hai việc liên quan nhưng **không đồng nhất**:

```text
Token T1 bị revoke:
  AS trả active=false khi trạng thái mới đã được thấy.
  RS phải chặn T1 theo cache/invalidation policy.

Nhưng:
  AS audit có thể còn token_ref và grant reference.
  Backup có thể còn metadata trong thời hạn phục hồi.
  SIEM có thể còn event theo retention hợp lệ.
```

Nếu người dùng muốn xóa hồ sơ, hệ thống cần xem cả **business data, mapping, logs, SIEM và backups**. Tuy nhiên, việc xóa một số **security tombstone** quá sớm có thể làm suy yếu chống replay hoặc điều tra sự cố. Mục tiêu là **giữ trạng thái an ninh tối thiểu trong thời gian có cơ sở**, không dùng chữ “security” để giữ mọi dữ liệu vô thời hạn.

Một kế hoạch tốt phân biệt:

- **Ngừng truy cập:** revoke token/grant/session.
- **Ngừng xử lý ngoài mục đích:** ngắt data pipelines, không join tùy tiện.
- **Giảm hoặc xóa identifiers:** pseudonymize/anonymize/delete khi thích hợp và khả thi.
- **Quản trị backup:** có lifecycle, kiểm soát restore và xóa lại những dữ liệu đã đến hạn khi khôi phục.
- **Bằng chứng kiểm toán:** log tối thiểu, có kiểm soát và thời hạn đã được đánh giá.

## 23. Sender-constrained token có làm bài toán privacy biến mất không?

**DPoP (RFC 9449)** gắn token với public key, thường qua `cnf.jkt`; Client phải gửi proof được ký đúng. **mTLS certificate-bound token (RFC 8705)** gắn token với thumbprint chứng chỉ Client, thường qua `cnf["x5t#S256"]`.

Chúng giúp giảm nguy cơ **một bản sao token bị đánh cắp** được sử dụng khi attacker không có khóa/chứng chỉ. Nhưng privacy assessment vẫn cần hỏi:

- `cnf.jkt` hoặc cert thumbprint có thể dùng để **liên kết hoạt động qua nhiều token/RS** không?
- Public key có được reuse xuyên nhiều Client/đơn vị không?
- Log có lưu **nguyên DPoP proof JWT** chứa `jti`, `htm`, `htu`, `iat` không?
- Cơ chế replay cache `jti` giữ dữ liệu trong bao lâu, ai truy cập được?
- Có lộ định danh của mTLS cert subject hoặc metadata PKI không?
- RS có còn nhận `sub`/scope/audience và log hành vi giống token Bearer không?

**Sender-constraining là lớp chống sử dụng trái phép credential**, không phải kỹ thuật ẩn danh chủ thể. Nếu AS và RS vẫn chia sẻ global `sub` hoặc SIEM giữ toàn bộ HTTP history, quyền riêng tư không tự được cải thiện bởi việc bật DPoP.

Đừng giảm token validation để ẩn metadata: RS phải kiểm đầy đủ **`active`, issuer, audience, scope, expiry, sender binding và object authorization**.

## 24. Xây risk register: chấm rủi ro có thể thẩm định

Một risk register đơn giản có thể dùng hai thang **1–5**:

- **Likelihood (L):** Khả năng tình huống xảy ra trong kiến trúc/threat model hiện tại.
- **Impact (I):** Mức ảnh hưởng tới cá nhân khi xảy ra (mức độ nhận dạng, độ nhạy cảm, số người, thời gian, khả năng khôi phục...).
- **Risk score = L × I**, từ 1 tới 25, **chỉ là phương pháp nội bộ minh họa**.

```text
Ví dụ ngưỡng nội bộ:
  1–4    Low
  5–9    Medium
  10–15  High
  16–25  Critical

Không phải thang/tiêu chuẩn bắt buộc của OAuth hoặc luật.
```

| Risk ID | Nguy cơ privacy | L | I | Score | Control chủ chốt |
| --- | --- | ---: | ---: | ---: | --- |
| P-01 | Gateway log raw Bearer token | 4 | 5 | 20 | Redact header, kiểm APM/log, access control |
| P-02 | Introspection trả email cho mọi RS | 4 | 4 | 16 | RS-specific disclosure policy |
| P-03 | Global `sub` làm cross-service tracking | 4 | 3 | 12 | Pseudonym theo resource/sector khi phù hợp |
| P-04 | Cache lẫn issuer/tenant | 2 | 5 | 10 | Cache key/validation test và IAM |
| P-05 | Fingerprint SIEM giữ vô hạn | 4 | 3 | 12 | Scope HMAC, retention, RBAC, purpose limits |
| P-06 | AS DB exposure lộ subject mapping | 3 | 4 | 12 | Metadata minimization, IAM, backup security |
| P-07 | Bỏ `aud`/`scope` để giảm dữ liệu | 2 | 5 | 10 | Contract validation giữ trường bắt buộc |
| P-08 | Vendor APM nhận full introspection response | 3 | 4 | 12 | Field allowlist và review data sharing |

Điểm số trên là **giả định cho bài học**, không phản ánh một hệ thống thật. Người đánh giá phải giải thích **tại sao** cho mức L/I đó, dựa vào kiến trúc và bằng chứng.

### Rủi ro còn lại (residual risk)

Sau khi triển khai control, đánh giá lại **likelihood và impact**. Ví dụ P-01 giảm khả năng từ 4 xuống 1 khi cấu hình redact được kiểm chứng ở mọi hop, nhưng tác động của raw token bị lộ **không tự giảm thành 0**. Ghi **ngày, owner, bằng chứng test, rủi ro còn lại và quyết định phê duyệt**.

Không dùng phép nhân L×I để thay thế toàn bộ phân tích. Một rủi ro thấp xác suất nhưng hậu quả cực lớn vẫn có thể cần xử lý ưu tiên theo risk appetite và chính sách.

## 25. Ưu tiên xử lý theo mục tiêu: giảm exposure, linkability và misuse

Biện pháp cần được gắn với rủi ro cụ thể:

| Mục tiêu | Biện pháp | Cái không được làm |
| --- | --- | --- |
| Giảm **exposure từ token string** | CSPRNG opaque reference, không nhúng PII | Tạo token bằng user ID + timestamp |
| Giảm **credential theft** | TLS, redaction, Client storage, DPoP/mTLS khi phù hợp | Log raw token để “dễ debug” |
| Giảm **metadata disclosure** | Introspection caller authz, field allowlist, resource policy | Trả full user profile cho mọi RS |
| Giảm **cross-resource linkability** | Subject pseudonym theo RS/sector, tách telemetry | Dùng global email làm khóa xuyên mọi service |
| Giảm **over-retention** | TTL/cache retention, cleanup, backups policy | Coi token `exp` là lịch xóa mọi bản sao |
| Giảm **lỗi phân quyền** | Issuer/audience/scope/object checks | Bỏ kiểm `aud` vì “không muốn lộ” |
| Giảm **rủi ro vận hành** | Fail closed, monitoring, audit tối thiểu | Cho qua `active:true` giả khi AS lỗi |
| Giảm **thất thoát từ bên thứ ba** | Vendor review, contract, data field restriction | Gửi raw headers/introspection JSON vào APM |

Đừng chọn control chỉ vì nó dễ triển khai. Ví dụ **pseudonym theo RS** giảm correlation, nhưng nếu mapping không ổn định hoặc trộn tenant, nó có thể làm **object-level authorization sai**. Control tốt phải được đánh giá cả **privacy lẫn security regression**.

## 26. Thiết kế hợp đồng introspection tối thiểu và có version

Một hợp đồng nội bộ **minh họa** giữa AS và `orders-api`:

```yaml
# Cấu hình ứng dụng minh họa, không phải schema OAuth tiêu chuẩn.
introspection_contract:
  version: 3
  caller: orders-api
  issuer: https://auth.example.test
  resource: https://orders-api.example.test
  required_response_fields:
    - active
    - iss
    - aud
    - scope
    - exp
    - sub
  subject_namespace: orders-specific-pseudonym
  allowed_optional_fields:
    - client_id
    - cnf
  forbidden_profile_fields:
    - email
    - phone_number
    - birthdate
    - postal_address
  positive_cache_max_seconds: 5
  allow_stale_on_introspection_failure: false
```

**Năm giây chỉ là ví dụ**, không phải yêu cầu RFC. TTL thực phải dựa trên nhu cầu thu hồi và độ trễ được chấp nhận.

Contract cần mô tả:

1. **Issuer và RS identity** được xác thực ra sao.
2. **Token type** và format/client bindings được nhận.
3. Những trường **bắt buộc để RS quyết định quyền**.
4. Subject namespace và cách mapping phục vụ object authorization.
5. Những trường **không được tiết lộ**, lý do và ngoại lệ được phê duyệt.
6. Xử lý `active:false`, thiếu field, lỗi AS và timeout.
7. Cache TTL, revocation/invalidation, clock skew và trust policy.
8. Version rollout, contract test, người phê duyệt thay đổi.

Một field như `cnf` **không thể bị loại vô điều kiện** nếu RS cần xác minh DPoP/mTLS sender binding. Mục tiêu là **tối thiểu nhưng đầy đủ**, không phải JSON càng ngắn càng tốt.

## 27. Ví dụ code AS: chỉ công bố metadata đúng Resource Server

Mã giả Node.js mô tả **AS introspection policy**, không phải endpoint RFC 7662 production hoàn chỉnh:

```javascript
async function introspectWithPrivacyPolicy(rawToken, caller, deps) {
  // Caller authentication/authorization là điều kiện đầu tiên.
  const rs = await deps.authorizeIntrospectionCaller(caller);
  if (!rs) {
    throw new Error("unauthorized_introspection_caller");
  }

  // Opaque token được lookup bằng digest/HMAC, không parse PII từ chuỗi.
  const token = await deps.lookupTokenByDigest(rawToken);
  if (!token || !(await deps.isEffectivelyActive(token))) {
    return { active: false };
  }

  // Không cho RS biết metadata token không dành cho mình.
  if (!deps.tokenPermittedForResource(token, rs)) {
    return { active: false };
  }

  const response = {
    active: true,
    iss: token.issuer,
    aud: deps.audienceForAuthorizedCaller(token, rs),
    scope: deps.grantedScopeForCaller(token, rs),
    exp: token.expUnixSeconds
  };

  if (rs.needsSubjectForObjectAuthorization) {
    response.sub = await deps.pseudonymForResource({
      issuer: token.issuer,
      tenant: token.tenant,
      subjectInternalId: token.subjectInternalId,
      resourceId: rs.resourceId
    });
  }

  // Sender-constrained token cần metadata cnf đúng contract.
  if (deps.requiresBindingMetadata(token, rs)) {
    response.cnf = deps.allowedSenderBindingMetadata(token, rs);
  }

  // Không tự thêm email, username, address, phone, full user profile.
  return response;
}
```

Điểm phải kiểm chứng khi hiện thực:

- `isEffectivelyActive` kiểm expiration, revocation, grant/Client policy và nguồn state có thẩm quyền.
- `tokenPermittedForResource` bảo vệ audience và quyền caller, không lấy RS ID từ header Client tự khai.
- `audienceForAuthorizedCaller`/`grantedScopeForCaller` không **bịa** quyền hoặc audience.
- Pseudonym ổn định đúng phạm vi, không trộn issuer/tenant hoặc gán lại cho user khác.
- Nếu token không phải user-bound, không tự sinh một user `sub` giả cho `client_credentials`.
- Không làm thiếu `cnf` để RS fallback từ DPoP/mTLS sang bearer.
- Lỗi state store hoặc timeout không tự biến thành `{"active":true}`.

**Mã trên là mẫu suy nghĩ thiết kế, không thể dùng trực tiếp để công bố endpoint public**: production còn cần client authentication, request validation, rate limiting, metadata contract, audit, schema validation và xử lý lỗi theo chuẩn.

## 28. Ví dụ code RS: kiểm quyền mà không sao chép full profile

RS không cần giữ email trong memory session hoặc database chỉ để xác minh một request đọc đơn hàng:

```javascript
async function authorizeOrderRead(request, deps) {
  const token = deps.extractBearerToken(request);
  if (!token) return { allowed: false, reason: "missing_token" };

  // Trả metadata từ AS đáng tin hoặc cache còn hạn theo contract.
  const meta = await deps.getTrustedIntrospection(token);

  if (!meta || meta.active !== true ||
      meta.iss !== deps.expectedIssuer ||
      !deps.audienceContains(meta.aud, deps.expectedAudience) ||
      !deps.hasExactScope(meta.scope, "orders.read") ||
      !deps.isWithinLifetime(meta)) {
    return { allowed: false, reason: "token_not_authorized" };
  }

  if (typeof meta.sub !== "string" || meta.sub.length === 0) {
    return { allowed: false, reason: "subject_required" };
  }

  // Object-level authorization giữ vai trò chủ đạo.
  const allowed = await deps.canReadOrder({
    issuer: meta.iss,
    subjectRef: meta.sub,
    orderId: request.params.orderId
  });

  // Không log raw token, full metadata hoặc email.
  deps.auditDecisionMinimal({
    requestId: request.id,
    operation: "orders.read",
    allowed
  });

  return { allowed, reason: allowed ? "allowed" : "object_forbidden" };
}
```

Mẫu này **chưa thay thế DPoP/mTLS verification, HTTP error mapping, token type validation hoặc tenant checks**; chúng phải do tầng middleware được thẩm định thực hiện. Khi AS timeout, production cần phân biệt lỗi dịch vụ với token inactive, dù cả hai đều **không được cấp quyền** khi không còn bằng chứng hợp lệ.

Một privacy review cần xem **các helper có log raw input hoặc cache full JSON hay không**, không chỉ kiểm nội dung hàm gọi.

## 29. Kiểm thử disclosure theo caller và token audience

Contract test quan trọng hơn chỉ kiểm “JSON không có email”:

| Request introspection | Kết quả cần chứng minh |
| --- | --- |
| `orders-api` hỏi token `aud=orders-api` hợp lệ | Trả metadata đủ cho orders, không có hồ sơ dư |
| `billing-api` hỏi token chỉ `aud=orders-api` | Không tiết lộ subject/email hoặc cấp quyền nhầm |
| Caller không được phép | Bị từ chối trước khi lộ metadata token |
| Token ngẫu nhiên không tồn tại | Không bị biến thành oracle phân biệt user tồn tại |
| Token đã revoke/expired | `active:false` theo chính sách, không trả PII không cần |
| Token có sender-binding bắt buộc | RS nhận `cnf` cần thiết, không fallback |
| Token `client_credentials` | Không gắn user profile không liên quan |
| Token user-bound ở tenant khác | Không trộn pseudonym/mapping/permission |
| Token có scope không được cấp | AS không được nâng scope trong response |
| Response thiếu `exp` khi RS contract bắt buộc | RS từ chối, không cache dương không kiểm soát |
| AS outage, cache hết TTL | RS fail closed, không dùng `sub` do Client khai |

**Đánh giá privacy không nên bỏ qua kiểm thử phân quyền API**: một response “ít dữ liệu” mà khiến RS đọc được đơn hàng của người khác là thất bại nghiêm trọng.

## 30. Kiểm thử log, cache và bản sao dữ liệu end-to-end

Chỉ test code unit có thể không phát hiện APM hoặc gateway đang ghi credential. Nên có **bộ kiểm thử chạm tới các đường dữ liệu thật** trong môi trường được phép:

1. Phát access token **giả/test**, gọi RS qua gateway giống production.
2. Kiểm **gateway log, RS log, AS log, APM span, SIEM event, error trace** không chứa raw token, refresh token, cookie hoặc thông tin hồ sơ không cần.
3. Kiểm **cache entry** chỉ chứa fields được duyệt, khóa cache không để lộ raw credential, TTL đúng.
4. Gửi token của **issuer/tenant khác**; kết quả introspection và cache không bị trộn.
5. Revoke token test; đo các RS ngừng nhận token trong **ngân sách thu hồi**, xóa/invalidate cache phù hợp.
6. Thử AS timeout và cache hết hạn; không có request nào được cho qua vì stale `active:true`.
7. Xem bản ghi **backups/snapshots** có retention và encryption theo chính sách.
8. Kiểm một user pseudonym ở hai RS không thể tự join bằng global ID nếu mục tiêu là giảm cross-service correlation.
9. Kiểm thao tác **xóa/sửa dữ liệu** trên các hệ thống được yêu cầu và quy trình restore từ backup.
10. Ghi **evidence**: test ID, ngày, môi trường, owner, kết quả, issue link, phiên bản policy.

**Không chạy thử bằng token người dùng thực trong log hoặc gửi credential production vào ticket**. Tạo credential test và kiểm tra trong môi trường có quyền.

## 31. Case study: đánh giá privacy cho nền tảng orders và billing

Một nền tảng có:

- **AS** `auth.example.test` phát opaque access token cho `shop-mobile`.
- **orders-api** và **billing-api** dùng chung issuer.
- RS gọi introspection, cache metadata tối đa 30 giây.
- APM do vendor bên ngoài quản lý; SIEM tập trung giữ event.
- AS hiện trả `sub=user-global-123`, `email=user@example.test` và `scope` cho **cả hai RS**.

### Bước 1 — Data flow và phát hiện

```mermaid
sequenceDiagram
    autonumber
    participant C as shop-mobile
    participant O as orders-api
    participant B as billing-api
    participant A as AS introspection
    participant L as SIEM / APM
    C->>O: Bearer opaque T_orders
    O->>A: Introspect T_orders
    A-->>O: active + global sub + email + scope
    O->>L: Log global sub + route
    C->>B: Bearer opaque T_billing
    B->>A: Introspect T_billing
    A-->>B: active + global sub + email + scope
    B->>L: Log global sub + route
    Note over L: Có thể liên kết mua hàng và thanh toán qua sub/email
```

Các rủi ro được ghi:

1. **Quá mức dữ liệu:** Email có trong introspection dù RS chỉ cần authorization.
2. **Correlation:** Global `sub` cho phép join hành vi giữa orders/billing.
3. **Vendor exposure:** APM có thể nhìn full metadata nếu tự capture response.
4. **Over-retention:** SIEM giữ request–user history quá lâu so với mục đích.
5. **Revocation lag:** Cache 30 giây làm token bị thu hồi còn có thể được chấp nhận trong giới hạn.

### Bước 2 — Thiết kế giảm rủi ro

- AS phát **opaque token ngẫu nhiên**, không nhúng email/global ID.
- Dùng **audience restriction** và token riêng theo resource khi hợp đồng yêu cầu; không dùng token orders cho billing.
- AS dùng `orders-sub-...` và `billing-sub-...` để giảm **global correlation** khi phù hợp; mapping được kiểm soát.
- Introspection caller authorization chỉ trả **`active`, `iss`, `aud`, `scope`, `exp`, pseudonymous `sub`** khi RS cần.
- Bỏ `email` khỏi introspection; nếu nghiệp vụ thật sự cần email, RS lấy qua endpoint đã được phân quyền và có mục đích riêng.
- Gateway/APM **redact Bearer header, token form field, full introspection JSON**; SIEM dùng token HMAC fingerprint theo phạm vi được duyệt.
- Xác định lại **cache TTL** theo rủi ro thu hồi và retention; bật invalidation hoặc bỏ cache dương ở route rất nhạy cảm khi cần.
- Tiếp tục kiểm **issuer, audience, scope, expiration, sender-binding khi áp dụng, tenant và object-level rights**.

### Bước 3 — Đánh giá lại

| Rủi ro | Trước | Sau khi control được kiểm chứng | Điều kiện để chấp nhận |
| --- | --- | --- | --- |
| Email bị phân phối không cần thiết | Cao | Thấp hơn | Response/trace thực không chứa email |
| Global cross-service correlation | Cao | Trung bình/thấp hơn | Mapping riêng và log không có ID global |
| Raw Bearer leak qua gateway | Nghiêm trọng | Thấp hơn | Test APM/log kiểm chứng redaction |
| SIEM retention không kiểm soát | Cao | Thấp hơn | Policy, lifecycle và audit thực thi |
| RS dùng token stale sau revoke | Trung bình/cao | Theo SLO | Test nhiều instance, đo enforcement |

Các mức chỉ **minh họa**, không phải điểm đo thực tế. Việc tạo subject pseudonym không ngăn liên kết qua IP, timestamp hoặc dữ liệu nghiệp vụ; **residual risk** vẫn phải được ghi và phê duyệt.

## 32. Privacy assessment khi thêm đối tác hoặc Resource Server mới

Một thay đổi nhỏ như “cho partner-api dùng cùng AS” có thể **mở rộng người nhận dữ liệu**:

| Thay đổi | Cần đánh giá lại |
| --- | --- |
| Thêm RS mới | Introspection caller authorization, audience, metadata fields, trust contract |
| Thêm Client mới | Scope, grant, đối tượng nhận token, lưu trữ Client |
| Thêm scope nhạy cảm | Dữ liệu có thể suy ra từ quyền, consent/notice theo policy |
| Chuyển opaque sang JWT | Claim exposure, log copies, revocation và validation |
| Thêm DPoP/mTLS | Key/cert metadata, linkability và request proof logs |
| Đổi SIEM/APM vendor | Dữ liệu vendor nhận, nơi lưu, retention, subprocessor |
| Thêm tenant/issuer | Namespace, mapping, isolation, cache key, contracts |
| Mở analytics mới | Mục đích sử dụng, token fingerprint joins, quyền truy cập |
| Mở rộng retention | Cơ sở/nhu cầu giữ dữ liệu, thông báo, kiểm soát backup |
| Sự cố security | Token/metadata exposure, quyền cá nhân, incident handling |

**Không coi privacy assessment là tài liệu làm một lần rồi lưu kho.** Thay đổi luồng dữ liệu hoặc bên nhận dữ liệu có thể làm xuất hiện rủi ro mới ngay cả khi OAuth endpoint không đổi code.

## 33. Trường hợp quyền dữ liệu, xóa/sửa dữ liệu và incident response

Khi có yêu cầu liên quan dữ liệu cá nhân, tổ chức cần xác định **bản sao nằm ở đâu** và **người có quyền thực hiện thao tác**. Ví dụ dữ liệu từ OAuth có thể đi tới:

- AS user/grant/token mapping;
- RS cache và database nghiệp vụ;
- APM/SIEM/observability;
- Vendor support và backups;
- Dịch vụ ánh xạ pseudonym dành cho từng RS.

Các bước kỹ thuật gợi ý:

1. Xác định chủ thể trong **issuer/tenant namespace** đáng tin, không dùng email chưa xác minh để xóa nhầm.
2. Liệt kê dữ liệu và mục đích trong inventory; phân biệt security records với hồ sơ không cần thiết.
3. Xác định thao tác **truy cập, sửa, xóa, hạn chế xử lý hoặc retention exception** theo quy định/policy áp dụng.
4. Thực thi ở hệ thống có thẩm quyền, phát sự kiện hoặc reconciliation tới các bản sao phù hợp.
5. Kiểm **backups/restore lifecycle** để dữ liệu không vô tình hồi sinh ngoài chính sách.
6. Ghi bằng chứng hoàn tất ở mức tối thiểu, không tái sao chép toàn bộ PII vào ticket.

Nếu một raw bearer token đã bị lộ, trước tiên cần **ngăn sử dụng trái phép** bằng revoke/rotate và xử lý nguồn rò. Không chờ quy trình xóa log hoàn tất rồi mới thu hồi token. Nhưng **revocation cũng không tự xóa mọi dữ liệu đã được log**.

**Không kết luận mọi yêu cầu xóa đều bắt buộc xóa security audit ngay**; điều này có thể phụ thuộc nghĩa vụ khác. Cần quyết định trên cơ sở chính sách/quy định thực tế với nhóm privacy/pháp lý.

## 34. Privacy trong môi trường sự cố: forensic và audit có quyền hạn

Khi xảy ra sự cố token theft hoặc AS compromise, đội điều tra có thể muốn lưu tất cả request bodies và token values. Cách này dễ tạo **một đường rò mới**.

Hướng phù hợp:

- Dùng **request ID, correlation ID, token HMAC fingerprint, issuer/Client/RS reference** có bảo vệ.
- Ghi **thời điểm, policy version, scope/audience anomaly, quyết định revocation** theo nhu cầu điều tra.
- Giới hạn ai được **join token_ref ↔ subject mapping** và có audit khi truy vấn.
- Không đính kèm raw token, refresh token, client secret, DPoP private key hoặc full user profile vào ticket chung.
- Có quy trình **evidence retention và deletion** riêng cho incident records.
- Khi phải phân tích dấu hiệu định danh, chỉ chia sẻ phạm vi thông tin cần thiết với người có thẩm quyền.

**Security monitoring có giá trị và có thể cần thiết**, nhưng không mặc định cho phép giám sát bất kỳ hành vi nào trong thời hạn vô hạn. Privacy assessment phải đánh giá **tính tương xứng, mục đích và phạm vi truy cập**.

## 35. Mẫu checklist privacy review trước khi phát hành

| Câu hỏi kiểm tra | Bằng chứng cần có |
| --- | --- |
| Token value có chứa PII/ID dễ đoán không? | Test token format, issuance code, entropy review |
| Raw bearer/refresh token có xuất hiện ở log không? | Gateway/AS/RS/APM/SIEM capture test |
| AS token store có lưu raw token thô không cần thiết không? | Schema, IAM, digest/HMAC implementation review |
| Introspection caller được xác thực/cho phép chưa? | Negative tests với caller trái quyền |
| `active:false` có thể làm lộ subject/email không? | Invalid/revoked/unpermitted token tests |
| Response có field thừa như email/phone không? | Contract tests theo từng RS |
| `sub` có được namespaced theo issuer/tenant không? | Cross-issuer/tenant tests |
| Có nhu cầu thật sự dùng global `sub` ở nhiều RS không? | Threat model và resource mapping design |
| Scope/audience có tối thiểu không? | Grant/client-resource policy review |
| Cache có lưu full profile hoặc raw token không? | Cache inspection, TTL/invalidation tests |
| AS timeout có dẫn RS dùng stale `active:true` không? | Fault injection |
| DPoP/mTLS có thiếu `cnf` do giảm metadata không? | Binding tests và downgrade tests |
| Log fingerprint có thể join rộng tới mức nào? | Access review, key/RS scoping, retention |
| SIEM/APM/vendor nhận trường nào? | Data sharing inventory, event schema/trace sampling |
| Retention và backup lifecycle đã có owner chưa? | Config, cleanup jobs, evidence |
| Có quy trình truy cập/sửa/xóa dữ liệu theo scope không? | Operational runbook, test/reconciliation |
| Khi token bị revoke, RS ngừng chấp nhận trong ngân sách không? | End-to-end revocation test |
| Dữ liệu cá nhân có bị lộ vì object-level authorization sai không? | Tenant/ownership negative tests |
| Đã có risk register/residual risk owner chưa? | Risk register, approvals, issue tracker |
| Thay đổi sang JWT hoặc thêm RS có trigger review không? | Architecture change policy |

**Không tick “PASS” chỉ vì code review thấy có hàm `redact()`.** Phải quan sát **dữ liệu thực sự đi tới log vendor và cache** trong đường chạy thử được phép.

## 36. Chỉ số theo dõi chất lượng privacy control

Các metric gợi ý:

| Metric / kiểm toán | Vì sao hữu ích | Lưu ý |
| --- | --- | --- |
| `introspection_unnecessary_fields_total` | Phát hiện trả metadata ngoài contract | Không ghi full PII trong metric |
| `introspection_unauthorized_requests_total` | Quan sát caller trái quyền | Tránh biến thành enumeration oracle |
| `sensitive_header_redaction_failures_total` | Theo dõi lộ Bearer/cookie trong log | Không lưu giá trị header để đếm |
| `token_fingerprint_retention_violations_total` | Phát hiện retention vượt giới hạn | Tránh token_ref như metric label |
| `cache_entries_with_disallowed_fields_total` | Kiểm schema cache đúng field allowlist | Tránh dump full cache vào dashboard |
| `privacy_contract_test_failures_total` | Theo dõi thay đổi AS/RS schema | Gắn contract version, không gắn user ID |
| `revocation_commit_to_enforced_ms` | Bảo vệ credential sau revoke | Đo RS thực tế, không chỉ DB commit |
| `data_deletion_reconciliation_failures_total` | Phát hiện bản sao chưa được cập nhật/xóa | Không ghi email/profile trong label |
| `cross_tenant_identity_mismatch_total` | Phát hiện namespace/correlation lỗi | Phân biệt lỗi security/privacy |
| `privacy_risk_items_overdue_total` | Quản trị remediation | Owner và timeline theo hệ thống |

**Tên metric là ví dụ**, không phải chuẩn OAuth. Dashboard privacy không nên tự tạo **thêm một hệ thống theo dõi người dùng** bằng việc đưa `sub`/email/token fingerprint vào nhãn metrics cardinality cao.

Định lượng cần đi cùng **test evidence và review thủ công**: số lượng fields ít không bảo đảm trường còn lại vô hại; một `sub` ổn định có thể nhạy cảm hơn nhiều trường metadata không nhận dạng.

## 37. Những hiểu lầm thường gặp trong đánh giá privacy

1. **“Opaque token không chứa email nên không cần privacy assessment.”** Sai: AS/RS/logs vẫn có thể ánh xạ và liên kết.
2. **“Một JWT đã ký thì payload không ai đọc được.”** Sai với JWS; chữ ký không phải encryption.
3. **“HMAC fingerprint là ẩn danh tuyệt đối.”** Không: vẫn có khả năng correlation và mapping.
4. **“`sub` là định danh vô hại vì không phải tên.”** Không: có thể liên kết và re-identify.
5. **“Mọi OAuth RS cần nhận email để phân quyền.”** Không: subject reference đủ dùng trong nhiều trường hợp.
6. **“RFC 7662 bắt buộc trả toàn bộ user profile.”** Không: `active` là trường bắt buộc của response thành công, còn metadata khác tùy chọn/profile.
7. **“Privacy càng tốt khi xóa cả `aud` và `scope`.”** Không nếu RS mất điều kiện authorization bắt buộc.
8. **“Một Client có thể introspect bất kỳ token nào để xem người sở hữu.”** Không: AS cần xác thực và phân quyền caller.
9. **“`active:false` chứng minh token không hề tồn tại.”** Không: AS có thể không công bố trạng thái cho caller.
10. **“Pairwise pseudonym tự động có trong mọi OAuth AS.”** Không: cần profile/mapping riêng.
11. **“Dùng cùng `sub` giữa các issuer là an toàn vì chúng chỉ là chuỗi.”** Không: identity namespace cần issuer context.
12. **“`client_credentials` token luôn chứa user `sub`.”** Không: có thể là service principal.
13. **“Raw bearer token không phải PII thì có thể log.”** Sai: đó là credential bí mật có thể bị dùng.
14. **“Không log token ở RS nghĩa gateway/APM cũng không log.”** Không: phải kiểm từng hop.
15. **“Token hết hạn là mọi metadata/cache/log tự xóa.”** Không: expiration và retention là hai policy khác nhau.
16. **“Revoke token đồng nghĩa đáp ứng mọi yêu cầu xóa dữ liệu.”** Không: audit, backups và user mapping có vòng đời riêng.
17. **“DPoP/mTLS tự làm người dùng vô danh.”** Không: sender binding chỉ giảm khả năng sử dụng token bị sao chép đơn lẻ.
18. **“Có scope/consent là mặc định được làm mọi loại analytics.”** Không: cần đánh giá mục đích, quy định và policy.
19. **“RS có `active:true` thì được đọc mọi record.”** Không: cần tenant/object-level authorization.
20. **“Privacy assessment hoàn tất một lần là đủ mãi mãi.”** Không: thêm RS/vendor/claim/region phải đánh giá thay đổi.
21. **“Tất cả DPIA theo mọi nước đều có cùng nghĩa vụ và mẫu.”** Không: yêu cầu pháp lý phụ thuộc bối cảnh.
22. **“Đã có risk score thì không cần bằng chứng kiểm thử.”** Không: phải xác nhận control có hiệu lực.

## 38. Câu hỏi tự kiểm tra

1. Vì sao opaque token ngẫu nhiên vẫn có thể trở thành một dữ liệu liên quan cá nhân?
2. Privacy assessment khác kiểm thử bảo mật token đơn thuần ở những mục tiêu nào?
3. PIA và DPIA có thể được dùng trong ngữ cảnh nào, và vì sao không nên giả định một yêu cầu pháp lý duy nhất?
4. Hãy nêu bảy loại đầu ra cần có của một privacy assessment có thể kiểm chứng.
5. Những thành phần nào trong luồng Client–AS–RS có thể nhận và lưu metadata liên quan token?
6. Định danh trực tiếp, pseudonym, token fingerprint và raw credential khác nhau như thế nào?
7. Khung LINDDUN giúp tìm những loại nguy cơ nào khi đánh giá một hệ OAuth?
8. Nêu ít nhất ba threat scenario có thể gây correlation dù raw token không chứa PII.
9. Một RS đọc đơn hàng cần các field nào và vì sao thường không cần email?
10. JWT JWS khác opaque token về khả năng lộ claims trực tiếp ra sao?
11. `active`, `sub`, `username`, `aud` và `exp` có vị trí thế nào trong RFC 7662?
12. Vì sao AS cần phân quyền caller của introspection, không chỉ yêu cầu HTTPS?
13. Nếu muốn giới hạn metadata cho RS B, AS có được đổi audience từ A thành B khi token chỉ được cấp cho A không?
14. Resource-specific pseudonym giảm loại rủi ro nào và có giới hạn gì?
15. Tại sao `sub` đơn lẻ không phải khóa nhận dạng toàn cục trong hệ nhiều issuer?
16. HMAC token digest và HMAC telemetry fingerprint phục vụ mục đích khác nhau thế nào?
17. Một token_ref ổn định xuyên nhiều RS có thể tạo rủi ro privacy gì?
18. Vì sao cần kiểm APM/Gateway logs thật thay vì chỉ đọc code redaction trong ứng dụng?
19. Cache introspection nên có những giới hạn field/TTL/issuer/tenant nào?
20. Khi AS timeout và cache hết hạn, tại sao không được dùng metadata cũ để tiếp tục cấp quyền?
21. Revocation khác deletion/retention ở những điểm nào?
22. DPoP và mTLS giúp chống token theft nhưng không tự giải quyết những rủi ro linkability nào?
23. Thế nào là một risk register có likelihood, impact, owner, residual risk và evidence?
24. Trong hợp đồng introspection, vì sao `cnf` không nên bị bỏ nếu RS cần xác minh sender-binding?
25. Những phép thử nào chứng minh AS không tiết lộ `sub` cho một caller trái audience?
26. Hãy thiết kế test tìm raw bearer token ở gateway, APM, SIEM và support workflow.
27. Với một user muốn xóa dữ liệu, các hệ thống bản sao nào cần được xem xét?
28. Hãy mô tả quy trình đánh giá lại khi thêm một RS mới hoặc chuyển opaque sang JWT.
29. Trong case study orders/billing, những cải tiến nào giảm correlation mà vẫn giữ object authorization?
30. Privacy metric nào có thể tạo rủi ro riêng tư nếu gắn `sub` hay token fingerprint làm label?
31. Vì sao việc giảm scope/audience đôi khi giúp cả security lẫn privacy?
32. Dựa trên risk register, khi nào rủi ro còn lại cần chủ sở hữu phê duyệt hoặc yêu cầu thiết kế lại?

**Ghi nhớ:** **Đánh giá privacy cho OAuth 2.0 opaque access token là đánh giá cả vòng đời dữ liệu**, không chỉ xem chuỗi token có đọc được email hay không. Hãy lập **data inventory, data-flow và trust boundaries**, nhận diện **direct identifier, pseudonym, token fingerprint, metadata, logs và backups**; phân tích **linkability, identifiability, disclosure, retention và mục đích xử lý**. Với **RFC 7662 introspection**, AS cần **xác thực/phân quyền caller và chỉ công bố metadata đủ dùng cho RS**, nhưng không bỏ các thông tin bắt buộc để RS kiểm **`active`, issuer, audience, scope, expiration, sender-binding và quyền trên bản ghi**. Áp dụng **token ngẫu nhiên khó đoán, HMAC/token redaction, resource-specific pseudonym khi phù hợp, cache TTL, revocation, retention và kiểm thử end-to-end**, sau đó ghi **risk register, evidence, owner, residual risk** và đánh giá lại khi hệ thống thay đổi. **Opaque làm giảm khả năng lộ trực tiếp từ token string; privacy thực sự phụ thuộc cách toàn hệ thống xử lý và liên kết dữ liệu.**
