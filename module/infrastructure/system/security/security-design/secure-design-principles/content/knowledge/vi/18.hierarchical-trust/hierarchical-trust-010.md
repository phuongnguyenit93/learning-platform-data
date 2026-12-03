# Kiểm chứng trust relationship

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Mô tả **hierarchical trust** (quan hệ tin cậy theo cấp) bằng những thành phần cụ thể: **trust anchor**, bên phát hành, bên xác nhận, chủ thể, nguồn bằng chứng và tài nguyên được bảo vệ.
2. Phân biệt **tin một danh tính**, **tin một tuyên bố (claim)**, **ủy quyền hành động** và **tin vào khả năng chuyển tiếp quyền**; tránh suy luận rằng tin A đồng nghĩa tin tất cả đối tượng A tin.
3. Kiểm chứng một trust relationship dựa trên **đích nhận, mục đích, issuer, audience, subject, scope, tài nguyên, thời gian, đường ủy nhiệm và trạng thái thu hồi**.
4. Phân tích các ví dụ điển hình: **TLS/PKI**, **OIDC/JWT**, **mTLS workload identity**, **CI/CD federation**, quyền giữa các service và ranh giới tenant.
5. Nhận diện sai lệch như tin issuer quá rộng, nhầm ID token với access token, chấp nhận claim chưa xác minh, lạm dụng token trung gian, cấp quyền theo quan hệ bắc cầu hoặc để chính một thành phần sửa policy kiểm soát nó.
6. Xây dựng **trust graph, threat model, ma trận kiểm thử, checklist và Architecture Decision Record (ADR)** để kiểm chứng ranh giới tin cậy trước triển khai.

## 1. Tình huống: chữ ký hợp lệ nhưng quyền vẫn sai

Một tổ chức vận hành nền tảng quản lý tài liệu nhiều tenant. Hệ thống dùng một Identity Provider (IdP) để cấp token, API Gateway để xác thực, và ba service:

- **Document API** cho người dùng đọc và sửa tài liệu.
- **Export Worker** xử lý yêu cầu xuất dữ liệu từ hàng đợi.
- **Admin API** quản lý quyền, tenant và cấu hình.

Kỹ sư triển khai một hàm kiểm tra chữ ký JWT bằng public key của IdP. Bất cứ token nào vượt qua phép kiểm tra này đều được các service chấp nhận. Kết quả:

- **ID token** dành cho client đăng nhập có thể được dùng như **access token** để gọi Data API.
- Token có `aud` dành cho Document API được Admin API chấp nhận.
- Export Worker có token chứng minh danh tính workload nhưng API suy ra worker được xem **mọi tài liệu**.
- Một token do issuer của môi trường staging cấp được production chấp nhận vì hai môi trường dùng chung key hoặc danh sách issuer không được ràng buộc.

Trong cả bốn trường hợp, một chữ ký có thể **hợp lệ theo khóa được dùng**, nhưng trust relationship **không đúng phạm vi**.

> **Câu hỏi quan trọng:** Hệ thống đang tin **ai nói**, tin họ **được phép khẳng định điều gì**, tin tuyên bố đó **cho đối tượng nhận nào**, và có thật sự cho phép **hành động trên tài nguyên hiện tại** không?

**Kiểm chứng trust relationship** không chỉ là “đã xác thực TLS” hoặc “verify JWT thành công”. Nó là chứng minh rằng một mối quan hệ tin cậy cụ thể tồn tại, còn hiệu lực và **không bị sử dụng ngoài mục đích đã được cho phép**.

## 2. Trust relationship là một quan hệ có điều kiện

Giả sử hệ thống A nhận thông tin từ B. Mô tả “A tin B” quá mơ hồ; cần nói:

> **A tin B, dựa trên bằng chứng E, để khẳng định thuộc tính X về chủ thể S, cho hành động hoặc mục đích P, trong phạm vi R và thời gian T, theo policy V.**

Một quan hệ có thể hợp lệ cho `authentication` nhưng không hợp lệ cho `authorization`. Một CA có thể chứng nhận public key gắn với tên workload; điều này **không tự cho workload quyền đọc database**.

### 2.1. Các vai trò trong quan hệ tin cậy

| Thành phần | Câu hỏi cần giải đáp | Ví dụ |
| --- | --- | --- |
| **Trust anchor** | Cơ sở ban đầu mà bên nhận cấu hình hoặc chấp nhận tin là gì? | Root CA đã duyệt, issuer metadata/khóa của IdP, policy định danh workload |
| **Issuer / attester** | Ai phát hành hoặc xác nhận bằng chứng? | IdP, CA trung gian, hệ thống cấp grant theo job |
| **Subject** | Tuyên bố mô tả danh tính nào? | `user-17`, `report-worker-prod` |
| **Verifier / relying party** | Ai kiểm tra bằng chứng và đưa ra quyết định? | Document API, Admin API, Data API |
| **Audience / destination** | Bằng chứng được tạo để dùng ở đâu? | `document-api`, `admin-api`, một resource server |
| **Action / scope** | Bên nhận cho phép hành động nào? | `document:read`, `job:write-output` |
| **Resource / tenant** | Quyền áp dụng cho đối tượng và tổ chức nào? | `tenant-A/document-91` |
| **Time / status** | Bằng chứng còn hiệu lực và chưa bị thu hồi không? | `exp`, trạng thái phiên, grant hoặc chứng thư |
| **Delegation** | Ai được chuyển tiếp hoặc đại diện quyền, với giới hạn nào? | Service A được cấp grant để gọi Service B cho một job |
| **Audit / policy owner** | Ai được sửa quan hệ và ai xác minh sử dụng thực tế? | Identity team, data owner, security policy service |

Một danh tính hoặc chứng thư có thể hợp lệ **mà vẫn không đủ** cho tài nguyên cụ thể. Cần kiểm tra đầy đủ những điều kiện mà hợp đồng bảo mật của hệ thống yêu cầu.

### 2.2. Tin tưởng phải gắn với một mục đích

| Câu nói mơ hồ | Mô tả có thể kiểm chứng |
| --- | --- |
| “Tin mọi token của IdP” | Document API chỉ chấp nhận token đúng issuer, audience, loại token và thời hạn, rồi kiểm tra quyền document |
| “Tin Certificate Authority” | TLS verifier chỉ tin chain và hostname/SAN theo tập root đã cấu hình, EKU phù hợp, thời hạn và chính sách chứng thư |
| “Tin mạng nội bộ” | Data API xác thực workload, token/grant dành cho Data API và kiểm tra quyền trên tài nguyên |
| “Tin admin” | Admin được xác thực, được cấp quyền riêng cho thao tác này và không được tự sửa quy trình audit/phê duyệt |
| “Tin queue” | Producer được cấp quyền publish; consumer vẫn xác minh job, quyền, tenant, trạng thái và idempotency |
| “Tin CI” | Cloud chỉ tin token OIDC từ issuer đã duyệt khi subject/ref/environment khớp policy deploy production |

**Điểm mấu chốt:** Trust được ràng buộc theo **tuyên bố, mục đích và phạm vi**, không mặc định áp dụng cho mọi hành động của một principal.

## 3. Trust graph và quan hệ tin cậy theo cấp

Một hệ thống nhiều tầng có thể dựa vào root/anchor, các bên phát hành và service xác minh. Hãy ghi lại **ai được phép xác nhận điều gì** và mối liên kết nào thực sự cần.

```mermaid
flowchart TD
    ROOT["Trust Anchor<br/>root CA / issuer policy"]
    IDP["Identity Provider<br/>issuer đã duyệt"]
    CA["Workload Intermediate CA<br/>phạm vi cụ thể"]
    USER["User identity<br/>subject đã xác thực"]
    WORK["Worker identity<br/>SAN / workload ID"]
    GW["Gateway / Verifier"]
    DATA["Data API<br/>AuthZ theo resource"]
    JOB["Job Grant Service<br/>grant theo job"]
    DB[("Documents DB<br/>role và scope")]

    ROOT -->|"Policy chấp nhận issuer"| IDP
    ROOT -->|"PKI chain có ràng buộc"| CA
    IDP -->|"Token đúng mục đích"| USER
    CA -->|"Cert cho workload"| WORK
    USER -->|"Bằng chứng để xác thực"| GW
    GW -->|"Identity context đã xác minh"| DATA
    WORK -->|"mTLS xác thực workload"| JOB
    JOB -->|"Grant theo job và action"| DATA
    DATA -->|"Scoped query"| DB
```

Đây là **sơ đồ logic** kết hợp hai hệ chứng thực khác nhau (OIDC và PKI). Cạnh từ `ROOT` tới IdP biểu diễn **policy chấp nhận issuer**, không hàm ý một root CA tự ký JWT cho IdP. Trong triển khai thật, mỗi cạnh có **loại bằng chứng và cơ chế xác minh riêng**.

### 3.1. Trust không bắc cầu vô điều kiện

Từ:

1. A tin B có quyền xác nhận danh tính user.
2. B tin C thực hiện một số tác vụ nội bộ.

**Không được suy ra:** A cho C quyền quản trị tài khoản hoặc phát token cho mọi user.

Để cho phép chuyển tiếp quyền, cần có **cơ chế delegation cụ thể**: ai được ủy nhiệm, được khẳng định thuộc tính gì, được chuyển tiếp tới đâu, trong bao lâu và bên nhận kiểm tra bằng chứng nào.

Ví dụ PKI có thể cho phép một intermediate CA cấp chứng thư trong giới hạn path length/name constraints/usage tương ứng. Đó là **sự ủy quyền được xác định bởi policy và extension**, không phải “mọi certificate holder được ký tiếp certificate”.

Tương tự, trong service-to-service, Workload A có quyền gọi Data API **không tự cho A quyền phát grant** cho Workload B. Nếu A được cấp token exchange, quyền exchange phải có điều kiện và scope không vượt khỏi quyền được ủy nhiệm.

### 3.2. Không nhầm vị trí trong hierarchy với mức đặc quyền

Một thành phần ở “tầng cao” trên sơ đồ tổ chức chưa chắc được phép đọc dữ liệu của mọi tầng thấp. Gateway ở đầu request path có thể có trách nhiệm xác thực, nhưng policy của một tài liệu thuộc tenant vẫn phải do service/data owner thực thi.

Hierarchical trust là cách **tổ chức nguồn bảo đảm và chuỗi ủy nhiệm**, không phải mô hình “cấp trên được làm tất cả”.

## 4. Kiểm chứng một cạnh trust: những câu hỏi bắt buộc

Cho một cạnh `Issuer → Verifier`, hãy kiểm tra:

1. **Nguồn trust anchor:** public key/issuer/CA hoặc trust configuration được lấy từ đâu? Ai có quyền sửa?
2. **Ràng buộc danh tính:** bằng chứng chứa danh tính nào, có khớp peer/subject thật không?
3. **Tính xác thực và toàn vẹn:** chữ ký, MAC hoặc kênh được xác minh bằng cơ chế chuẩn chưa?
4. **Issuer đúng:** issuer có thuộc tập được duyệt **cho chính use case này** không?
5. **Audience đúng:** bằng chứng có được tạo cho service/API đang nhận không?
6. **Mục đích đúng:** đây là ID token, access token, client certificate hay job grant; nó có được dùng đúng loại không?
7. **Phạm vi và tài nguyên:** action/scope, tenant, resource, environment và policy có khớp yêu cầu hiện tại không?
8. **Thời gian và trạng thái:** not-before, expiry, clock skew, revoke/session/job state được xử lý ra sao?
9. **Chuỗi ủy nhiệm:** có hop trung gian nào chuyển quyền không? Mỗi hop có được phê duyệt và không vượt phạm vi không?
10. **Điểm thực thi:** nơi sử dụng dữ liệu có thật sự kiểm tra, hay chỉ có một helper trong code không được gọi?
11. **Đường bypass:** credential trực tiếp, cache, queue, admin API hay object store có đi vòng được không?
12. **Audit và drift:** có biết khi nào policy/issuer/role thay đổi và có thể chứng minh trạng thái production hiện tại không?

### 4.1. Ma trận bằng chứng

| Bằng chứng | Điều giúp kiểm chứng | Không thay thế được |
| --- | --- | --- |
| Chuỗi TLS certificate hợp lệ | Danh tính endpoint/peer theo quy tắc PKI/TLS và trust store | Quyền user đọc một document |
| mTLS client identity | Workload đã chứng minh quyền sở hữu private key ứng với danh tính được chấp nhận | Quyền được ủy nhiệm từ end user |
| OIDC ID token được xác minh | Danh tính của user đối với client/audience theo OIDC | Access token cho resource server |
| Access token có audience/scope đúng | Được trình cho resource server đúng theo policy của hệ thống | ACL/resource permission nếu token không mang quyền đó |
| Queue ACL | Producer/consumer có quyền kỹ thuật trên queue/topic | Job có hợp lệ, còn hiệu lực hay thuộc tenant này |
| CI OIDC subject match | Workflow identity đáp ứng điều kiện phát hành cloud role | Artifact thực sự được review và an toàn |
| Chữ ký webhook | Message phù hợp cơ chế xác minh của provider | Event không replay, giá trị nghiệp vụ đúng |
| Policy test | Logic policy xử lý các trường hợp kiểm thử | IAM/DB/Network thực tế đang áp dụng như mong đợi |

Một trust relationship chỉ được chứng minh **trong giới hạn của bằng chứng**. Không suy luận quyền bổ sung từ một phép kiểm tra thành công.

## 5. Kiểm chứng TLS/PKI: chain hợp lệ phải đúng đích và mục đích

PKI minh họa rõ hierarchical trust: root CA được tin cậy có thể ủy quyền cho intermediate CA, sau đó intermediate ký chứng thư của server hoặc workload theo chính sách.

```mermaid
flowchart TB
    ROOT["Root CA<br/>được cấu hình trust"]
    INT["Intermediate CA<br/>CA:TRUE, path constraints"]
    LEAF["Server Certificate<br/>SAN, EKU, validity"]
    CLIENT["TLS Client / Verifier<br/>hostname + policy"]

    ROOT -->|"Xác minh chữ ký/constraints"| INT
    INT -->|"Xác minh chữ ký/constraints"| LEAF
    LEAF -->|"Peer trình chứng thư và chứng minh private key"| CLIENT
```

Trong thiết kế kiểm chứng chứng thư, cần xét:

- **Trust anchor:** root CA hoặc chính sách tin cậy thực sự được cấu hình cho client.
- **Certificate path:** chuỗi có thể xây dựng tới anchor được tin; chữ ký, chứng thư trung gian và quy tắc liên quan hợp lệ.
- **Basic Constraints và path length:** chỉ CA được phép ký tiếp chứng thư trong giới hạn tương ứng.
- **Key Usage / Extended Key Usage (EKU):** chứng thư phù hợp mục đích server/client authentication theo chính sách TLS.
- **Identity binding:** hostname của server phải khớp **Subject Alternative Name (SAN)** đúng theo quy tắc xác minh tên; không chỉ kiểm tra chữ ký.
- **Validity:** chứng thư chưa quá hạn, chưa ở trước thời điểm có hiệu lực và phù hợp chính sách thời gian.
- **Thu hồi:** đánh giá CRL/OCSP hoặc cơ chế vận hành tương đương theo rủi ro và nền tảng; hiểu hành vi khi không kiểm tra được trạng thái thu hồi.
- **Thuật toán và khóa:** verifier dùng thư viện TLS/PKI đáng tin, giới hạn thuật toán/độ dài khóa theo chính sách.

**Không tự viết path-building, signature verification hoặc hostname matching.** Dùng TLS/PKI stack được duy trì và cấu hình rõ mục tiêu xác thực.

### 5.1. Chữ ký đúng, tên sai vẫn phải từ chối

Giả sử chứng thư cho `api.tenant-a.example.invalid` do một CA đáng tin cấp, nhưng client đang kết nối `admin.example.invalid`. Nếu tên/SAN không khớp, kết nối **không nên được chấp nhận** chỉ vì chứng thư có chuỗi chữ ký hợp lệ.

Tương tự, một chứng thư client dùng cho workload A không được mặc nhiên đại diện workload B hoặc cho phép ghi database. PKI giải quyết **chứng thực danh tính theo policy**, không tự thực thi quyền nghiệp vụ.

### 5.2. Một CA đáng tin có thể quá rộng

Nếu tất cả workload ở staging và production tin cùng một CA mà không có policy phân biệt SAN/workload namespace/identity, một chứng thư phát hành cho staging có thể bị service production nhầm nhận.

Giảm rủi ro bằng cách ràng buộc **workload identity, trust domain, môi trường, audience và quyền API**, và cân nhắc phân vùng issuer/CA hoặc policy giới hạn theo threat model. Việc dùng một root duy nhất không mặc nhiên sai; điều nguy hiểm là **mọi chứng thư dưới root được coi có cùng quyền**.

### 5.3. Pinning và sự thay đổi khóa

Certificate/public-key pinning có thể phù hợp cho một số ứng dụng hoặc threat model, nhưng gây rủi ro **mất kết nối khi xoay khóa/chứng thư** nếu thiếu phương án backup/update. Không nên pin bừa bãi toàn bộ leaf certificate rồi quên rotation. Quyết định pin cần gắn với vận hành, thu hồi, rủi ro root CA và khả năng cập nhật client.

## 6. Kiểm chứng OIDC/JWT: xác minh đúng issuer, audience và token type

Một JWT có cấu trúc ba phần không đồng nghĩa token đáng tin. Parse hoặc decode payload **không kiểm tra chữ ký**.

Đối với một token dùng để gọi API, service cần xác định **định dạng và giao thức mà nó chấp nhận**: JWT access token theo hợp đồng issuer/resource server, opaque access token qua introspection, hay cơ chế khác. Không suy luận mọi JWT đều là access token.

### 6.1. Bộ kiểm tra cho access token

- Issuer (`iss`) phải **khớp chính xác issuer đã được cấu hình cho service/môi trường**.
- Audience (`aud`) phải chứa đúng resource server được yêu cầu; không chỉ kiểm tra token ký bởi “IdP quen thuộc”.
- Token phải được xác minh bằng thuật toán/khóa được **policy chấp nhận**, không chấp nhận `alg` do header điều khiển như một lựa chọn chính sách.
- `exp` và `nbf` (nếu áp dụng), sai lệch đồng hồ và các yêu cầu giao thức phải được xử lý.
- `sub` hoặc danh tính workload có ý nghĩa phù hợp với loại token, không được rỗng hoặc bị diễn giải sai.
- Scope/permission/grant theo hợp đồng phải cho phép hành động; service kiểm tra **resource và tenant** ở điểm sử dụng.
- `typ`/token-use/authorized-party hoặc các ràng buộc chống nhầm token khác phải được dùng nếu profile/giao thức yêu cầu.
- Thu hồi và phiên đăng nhập, token binding hoặc chính sách người dùng bị khóa phải được đánh giá theo threat model.
- Với token có `cnf`/proof-of-possession, service phải thật sự kiểm tra bằng chứng ràng buộc; không coi claim tự thân là đủ.

**Chữ ký thành công chỉ là một bước.** JWT được ký đúng nhưng dành cho client khác, environment khác hoặc hành động khác vẫn phải bị từ chối.

### 6.2. ID token và access token không đổi chỗ cho nhau

| Loại token | Mục đích chính | Sai lầm phổ biến |
| --- | --- | --- |
| **OIDC ID token** | Cho client nhận bằng chứng về phiên xác thực user và thông tin theo OIDC | Resource API nhận ID token làm bằng chứng quyền truy cập dữ liệu |
| **OAuth access token** | Cho resource server xử lý quyền truy cập theo scope/policy | Client coi access token là hồ sơ user hoặc dùng ở mọi API |
| **Refresh token** | Xin access token mới theo điều kiện IdP | Đưa refresh token sang resource server hoặc log |
| **Job grant / delegated token** | Cho phép hành động hẹp trong job và audience cụ thể | Dùng để nâng quyền thành service admin |

Một số hệ thống có access token mang claim identity và profile riêng. Dù vậy, resource server phải áp dụng **quy tắc xác minh của đúng loại token**; không suy diễn từ việc trường `sub` có tồn tại.

### 6.3. JSON mẫu: một token có chữ ký nhưng sai audience

```json
{
  "iss": "https://id.example.invalid/realms/production",
  "sub": "user-17",
  "aud": "document-api",
  "scope": "document:read",
  "exp": 1796277600
}
```

Payload này chỉ nhằm minh họa các claim; không phải JWT có chữ ký để sử dụng. **Admin API** không được chấp nhận token trên chỉ vì có cùng `iss` và chữ ký được verify: `aud` dành cho `document-api` và `scope` không cấp quyền quản trị.

Ngay cả Document API cũng phải kiểm tra user có quyền **đọc chính document đang được yêu cầu** hay không, vì scope `document:read` có thể chỉ mô tả khả năng chung.

### 6.4. Metadata, JWKS và key rotation

Một verifier có thể lấy issuer metadata và **JSON Web Key Set (JWKS)** qua kênh được cấu hình; phải tránh:

- Tin URL JWKS hoặc issuer do chính token/HTTP request chỉ định mà không có policy.
- Chấp nhận `kid` như đường dẫn filesystem hoặc URL tùy ý.
- Dùng key sai issuer, sai mục đích hoặc sai thuật toán.
- Chấp nhận token trong lúc không thể xác minh chữ ký chỉ để tránh outage.
- Cache key vô hạn hoặc không có quy trình rotation/thay key.

JWKS có thể thay đổi khi issuer xoay khóa. Verifier cần chính sách caching và refetch hợp lý, đồng thời **không fail-open** nếu key chưa được biết. Việc key mới xuất hiện không tự nghĩa mọi token ký bằng key đó đều có quyền dùng ở mọi resource server.

### 6.5. Không dùng thư viện JWT như một công cụ tự phát minh protocol

Đối với OIDC, OAuth hoặc JWT access tokens, ưu tiên **SDK, middleware và profile chuẩn được issuer/resource server hỗ trợ**. Một đoạn code so sánh `iss` và `aud` thủ công chỉ là một phần của verifier; còn nhiều yêu cầu về cryptography, algorithm confusion, token type, key management và trạng thái phiên.

## 7. Workload identity và mTLS: tin đúng service, không tự tin user cuối

Trong microservices, mTLS có thể giúp một service xác thực peer dựa trên chứng thư khách và kênh TLS. Ví dụ Data API nhận kết nối từ `export-worker-prod`; khi chứng thư và danh tính workload khớp policy, Data API có thể biết **workload nào đang gọi**.

Nhưng điều đó **không trả lời**:

- Ai đã yêu cầu export?
- Worker đang chạy job nào, thuộc tenant nào?
- Worker chỉ được đọc một document hay mọi document?
- Quyền được cấp ở lúc tạo job có còn hợp lệ khi worker chạy không?
- Worker có thể yêu cầu quyền cho workload khác hoặc tự cấp thêm grant không?

### 7.1. Danh tính workload cần ràng buộc theo đích

Một chính sách ví dụ:

| Caller identity | Destination | Hành động được xét | Điều kiện bổ sung |
| --- | --- | --- | --- |
| `document-api-prod` | Job Service | `job:create` | Actor đã xác thực, action/resource được duyệt |
| `export-worker-prod` | Data API | `document:read-for-export` | Grant đúng job, document, tenant và TTL |
| `notification-prod` | Notification Data API | `notification-details:read` | Job được phép, DTO theo purpose |
| `analytics-prod` | Aggregate API | `metrics:read` | Dataset/tenant và quyền analytics |
| `export-worker-staging` | Production Data API | Không cấp | Môi trường khác, dù CA có thể liên quan |

Khi triển khai, Data API phải kiểm tra danh tính **từ kênh được xác thực** (ví dụ client certificate được TLS proxy xác minh và truyền bằng cơ chế nội bộ an toàn), không tin trực tiếp chuỗi `X-Workload-Id` do client tự gửi.

### 7.2. Chứng thư mTLS không tự cấp quyền quản trị

Một chứng thư có SAN đúng cho `export-worker-prod` có thể được dùng để **xác thực** worker. Service nhận phải ánh xạ identity sang **quyền cụ thể** và kiểm tra grant. Nếu middleware chỉ thực hiện “peer có certificate do CA chung ký”, mọi workload có certificate hợp lệ dưới CA đó có thể bị coi ngang hàng.

Đây là trường hợp **trust anchor quá rộng**: tin CA cho việc xác nhận workload hợp lệ, rồi vô tình suy ra mọi workload đều có quyền như nhau.

### 7.3. Danh tính của user được ủy nhiệm qua nhiều tầng

Nếu `User → Gateway → Document API → Export Worker → Data API`, không nên đưa access token của user qua mọi service rồi cho worker dùng vô thời hạn. Tùy kiến trúc, có thể:

1. Gateway xác thực user và chuyển ngữ cảnh **được bảo vệ chống giả mạo** tới Document API.
2. Document API kiểm tra quyền tạo export và ghi lại **job record** có actor, tenant, document, action và policy version.
3. Job Service phát grant hẹp cho `export-worker-prod`, có audience là Data API, tài nguyên và hạn dùng.
4. Worker dùng workload identity của chính nó **kèm grant**, thay vì tự nhận mình là user.
5. Data API kiểm tra **cả identity của worker và grant của job**, rồi giới hạn dữ liệu ở query/storage.
6. Audit ghi **actor khởi tạo, workload thực thi, job/grant và kết quả**, không gộp tất cả thành “admin”.

Khi cần delegation theo chuẩn OAuth, dùng cơ chế được IdP hỗ trợ (ví dụ token exchange trong profile thích hợp). Không tự đặt một claim `actingAsUserId` trong JSON rồi coi là bằng chứng ủy quyền.

## 8. Ủy nhiệm có giới hạn: quyền không được tự mở rộng theo chuỗi

Một trust relationship có thể có các hop:

```text
User ──[quyền tạo job]──> Document API
Document API ──[quyền enqueue job đã duyệt]──> Job Service
Job Service ──[grant đọc doc-91]──> Export Worker
Export Worker ──[workload identity + grant]──> Data API
Data API ──[scoped data access]──> Database
```

**Mỗi hop phải có hợp đồng**: actor nào có thể chuyển thông tin nào, bên nhận cần chứng minh điều gì và phạm vi được phép có tăng lên hay không.

### 8.1. Không biến delegation thành quyền tự do cấp lại

Giả sử `document-api` được quyền tạo một job export cho `doc-91`. Điều đó không có nghĩa nó được phép phát một token `tenant:admin` hoặc chuyển token sang `billing-api`. Bên nhận phải kiểm tra:

- Principal nào được phép **yêu cầu grant**?
- Có bằng chứng user hoặc job đã được phê duyệt không?
- Grant mới có scope/action/resource **không vượt** quyền nguồn không?
- Grant có ràng buộc đúng **subject và audience** không?
- Có hạn dùng, trạng thái job và cơ chế thu hồi không?
- Có giới hạn **delegation depth** hoặc cấm ủy nhiệm tiếp không?

Nếu một workflow dùng một dịch vụ trung gian để cấp token, dịch vụ đó là **điểm có thẩm quyền nhạy cảm**. Nó cần identity riêng, policy chống tự nâng quyền và audit độc lập.

### 8.2. Một ví dụ giả định về grant

```json
{
  "grantId": "grant-951",
  "issuer": "trusted-job-grant-service",
  "subject": "export-worker-prod",
  "audience": "document-data-api-prod",
  "tenantId": "tenant-A",
  "documentId": "doc-91",
  "actions": ["document:read-for-export"],
  "jobId": "job-4002",
  "expiresAt": "2026-12-03T04:20:00Z",
  "delegationAllowed": false
}
```

Đây chỉ là **mô hình dữ liệu minh họa**, không phải token đã được ký, mã hóa hay một định dạng grant tiêu chuẩn. Trong triển khai, verifier phải dùng giao thức/thư viện thích hợp để xác thực issuer, audience, subject, action, resource, thời gian và revocation/job state. Không lấy các trường từ một JSON không được xác minh rồi coi là grant.

### 8.3. Service owner vẫn phải kiểm tra dữ liệu

Ngay cả grant có `tenantId=tenant-A` và `documentId=doc-91`, Data API cần xác minh tài nguyên thực sự thuộc tenant A, action đúng phương thức, trạng thái tài liệu cho phép export và workload được phép dùng grant đó.

Ví dụ scoped query:

```sql
SELECT document_id, tenant_id, title, content
FROM documents
WHERE tenant_id = :grant_verified_tenant_id
  AND document_id = :grant_verified_document_id
  AND status = 'published'
LIMIT 1;
```

Nếu quyền còn phụ thuộc ACL, loại tài liệu hoặc tình trạng khóa, Data API phải áp dụng policy tương ứng. Một grant không nên được coi như quyền bỏ qua mọi bất biến nghiệp vụ.

## 9. CI/CD và cloud federation: tin workflow nào, trên nhánh nào?

Trong hệ thống CI/CD, một cloud provider có thể chấp nhận OIDC token do nền tảng CI phát hành và đổi lấy credential cloud có hạn. Điều này loại nhu cầu lưu **cloud access key dài hạn** trong nhiều workflow, nhưng chỉ an toàn nếu trust policy **ràng buộc danh tính workflow rất cụ thể**.

### 9.1. Sai lầm “tin mọi workflow thuộc tổ chức”

Một trust policy giả định có điều kiện quá rộng:

```text
issuer = ci.example.invalid
subject starts with "organization/my-company/"
→ được nhận role production-deployer
```

Nếu một repo thử nghiệm hoặc pull request chưa được bảo vệ cũng thỏa điều kiện, actor có thể chạy code CI để xin quyền deploy production. Token do issuer hợp lệ cấp, nhưng **trust relationship không giới hạn đúng workflow và ngữ cảnh**.

### 9.2. Điều kiện cần kiểm chứng

| Thuộc tính | Câu hỏi |
| --- | --- |
| **Issuer** | Có đúng nền tảng CI đã được phê duyệt, với URL/metadata đáng tin? |
| **Audience** | Token có hướng tới cloud federation endpoint/role này không? |
| **Subject** | Repo, workflow, branch/tag hoặc environment có khớp yêu cầu không? |
| **Mã có thể chạy** | Ai được sửa workflow, action, build script và dependency có mã thực thi? |
| **Event trigger** | Pull request từ fork có được quyền xin role production không? |
| **Environment gate** | Có yêu cầu review/phê duyệt trước deploy production? |
| **Trust policy owner** | Ai có thể sửa điều kiện federation và tự mở quyền cho mình? |
| **Role scope** | Role chỉ deploy artifact đã duyệt hay còn có thể sửa IAM, audit, DB? |
| **Audit** | Có lưu run ID, source commit, workflow và role session đáng tin không? |

### 9.3. Mẫu policy khái niệm

```yaml
# MẪU THIẾT KẾ, không phải định dạng IAM của một cloud cụ thể.
trustRelationship:
  relyingParty: production-deploy-role
  acceptedIssuer: https://ci.example.invalid/oidc
  requiredAudience: cloud-workload-federation
  subjectRules:
    repository: organization/approved-service
    environment: production
    workflow: release-approved
    protectedReference: main
  allowedActions:
    - deploy-reviewed-artifact
  forbiddenActions:
    - change-iam-trust-policy
    - delete-audit-logs
    - read-production-user-data
  requireIndependentApproval: true
```

Policy minh họa **ý định bảo mật**; trường `workflow`, `environment` và `protectedReference` chỉ có giá trị nếu issuer thực sự phát các claim tương ứng với ngữ nghĩa đã được xác minh, và cloud trust policy thực sự kiểm soát được chúng. Không tự giả định mọi nền tảng CI có cùng claim hay cùng cơ chế bảo vệ branch.

### 9.4. Tính đúng của chuỗi phụ thuộc build

Ngay cả OIDC subject trùng workflow, nếu dependency install script có thể chạy trong job được cấp quyền deploy, nó có thể lạm dụng credential. Cần tách **build** khỏi **deploy** hoặc bảo vệ thời điểm cấp credential, dùng artifact có provenance phù hợp và hạn chế quyền sửa workflow/approval.

Trust policy của cloud **không tự chứng minh artifact đã được review**. Đây là một mối quan hệ tin cậy khác phải được kiểm chứng.

## 10. Boundary giữa tenant: tin nhà phát hành không có nghĩa tin dữ liệu chéo tenant

Một IdP có thể xác thực user thuộc nhiều tổ chức. Nhưng trong SaaS nhiều tenant, user hợp lệ không được tự chọn `tenantId` trong URL/body để đọc tài liệu của tenant khác.

### 10.1. Những quan hệ khác nhau

- **Identity:** user `u-17` đã được IdP xác thực.
- **Membership:** user có quan hệ hợp lệ với tenant A hay B?
- **Role:** user có role nào trong đúng tenant/tài nguyên?
- **Action:** role/ACL có cho phép đọc, sửa, export, chia sẻ?
- **Resource:** tài liệu `doc-91` thuộc tenant nào, bị khóa hoặc được chia sẻ không?
- **Time:** membership/role hoặc share grant có bị thu hồi không?

Một claim `tenant_id` trong token có thể hỗ trợ scope nếu được issuer phát hành theo contract đúng, nhưng service vẫn cần xem policy của nghiệp vụ, dữ liệu nguồn và biến động quyền. Không lấy `X-Tenant-Id` do client tự gửi như bằng chứng membership.

### 10.2. Khi có chia sẻ chéo tenant hợp lệ

Không nên giải quyết việc chia sẻ hợp lệ bằng cách **bỏ toàn bộ bộ lọc tenant** cho tất cả truy vấn. Hãy định nghĩa share grant rõ ràng gồm owner, người nhận, resource, action, expiry và policy thu hồi; kiểm tra theo đúng đường chia sẻ.

Ví dụ: user tenant B được mời đọc một tài liệu duy nhất thuộc tenant A. Grant đó không cho user B đọc mọi tài liệu tenant A, sửa ACL hoặc dùng tài liệu A để truy xuất dữ liệu thanh toán.

### 10.3. Cross-tenant trust không được “nở” theo tổ chức

Một tổ chức tin một đối tác được xem báo cáo `R1` không có nghĩa tổ chức đó tin mọi user/ứng dụng của đối tác cho mọi báo cáo. Phải ràng buộc danh tính, tenant, tài nguyên, hành động và thời hạn ở **điểm phân phối dữ liệu**.

## 11. Trust relationship verification như một quy trình có thứ tự

Một quy trình hiệu quả nên bắt đầu từ **bên nhận**: service nào đang được yêu cầu làm gì và nó cần chấp nhận bằng chứng theo policy nào?

### 11.1. Mười bước cho một quyết định

1. **Định nghĩa hành động:** ví dụ `read-for-export` trên `tenant-A/doc-91`, không chỉ “đã đăng nhập”.
2. **Xác định trust policy:** issuer, CA, audience, token type, protocol và identity hợp lệ cho endpoint này.
3. **Xác thực bằng chứng:** dùng thư viện/protocol thích hợp, bao gồm chữ ký/khóa hoặc kênh, không chỉ parse payload.
4. **Ràng buộc principal:** lấy user/workload từ bằng chứng đã xác minh, không từ body/header không đáng tin.
5. **Kiểm tra issuer/authority:** issuer có được phép xác nhận **loại claim này** cho **môi trường/tenant/use case này** không?
6. **Kiểm tra audience/purpose:** token/certificate/grant có dành cho service và hành động đang gọi không?
7. **Kiểm tra thời gian/trạng thái:** expiry, not-before, session, grant, job, revocation và chính sách replay.
8. **Kiểm tra resource:** tenant, ACL, owner, action và trạng thái của tài nguyên tại điểm thực thi.
9. **Thực hiện thao tác có scope:** query có điều kiện, transaction/optimistic locking khi cần; không để đường bypass.
10. **Audit và đối chiếu:** ghi actor, workload, quyết định, resource, kết quả và policy version từ nguồn đáng tin.

**Nếu một điều kiện bắt buộc không đạt hoặc không thể xác minh, không cấp quyền mới trên dữ liệu nhạy cảm.** Cần phân biệt lỗi yêu cầu không hợp lệ và lỗi dependency để trả phản hồi phù hợp, nhưng không chuyển thành “allow”.

### 11.2. Mẫu ràng buộc theo đích (khái niệm)

```json
{
  "relyingParty": "document-data-api-prod",
  "acceptedEvidence": {
    "workloadIssuer": "approved-workload-identity-domain",
    "jobGrantIssuer": "trusted-job-grant-service",
    "expectedGrantAudience": "document-data-api-prod"
  },
  "allowedCaller": "export-worker-prod",
  "requiredAction": "document:read-for-export",
  "resource": {
    "tenantId": "tenant-A",
    "documentId": "doc-91"
  },
  "requireActiveJob": true,
  "denyIfUnverifiable": true
}
```

Đây **không phải file policy sản phẩm**; nó chỉ giúp review những điều kiện thường bị bỏ sót. Các giá trị cần được bảo vệ như cấu hình và trạng thái được phát hành từ **nguồn đáng tin**, không chấp nhận một object policy do client gửi kèm request.

### 11.3. Ví dụ TypeScript ở Data API

Đoạn sau giả định việc xác minh chữ ký, token profile, issuer, audience và workload identity được xử lý bởi **middleware/thư viện đáng tin** trước khi tạo các giá trị `Verified...`. Không dùng đoạn này thay thế một OIDC/TLS verifier chuẩn.

```ts
type VerifiedWorkload = {
  workloadId: string;
  trustDomain: string;
};

type VerifiedExportGrant = {
  grantId: string;
  issuer: string;
  audience: string;
  subject: string;
  tenantId: string;
  documentId: string;
  actions: ReadonlyArray<string>;
  expiresAtMs: number;
};

async function readDocumentForExport(
  caller: VerifiedWorkload,
  rawGrant: string,
  requestedDocumentId: string
): Promise<ExportDocumentView> {
  if (
    caller.trustDomain !== "approved-prod-domain" ||
    caller.workloadId !== "export-worker-prod"
  ) {
    throw new ForbiddenError();
  }

  // Verifier chuẩn được cấu hình sẵn expected issuer, audience,
  // token type, crypto profile và thời gian.
  const grant: VerifiedExportGrant = await trustedGrantVerifier.verify(
    rawGrant,
    { audience: "document-data-api-prod" }
  );

  if (
    grant.issuer !== "trusted-job-grant-service" ||
    grant.audience !== "document-data-api-prod" ||
    grant.subject !== caller.workloadId ||
    grant.documentId !== requestedDocumentId ||
    !grant.tenantId ||
    !grant.actions.includes("document:read-for-export") ||
    !Number.isSafeInteger(grant.expiresAtMs) ||
    Date.now() >= grant.expiresAtMs
  ) {
    throw new ForbiddenError();
  }

  // Revocation/ủy quyền của job được kiểm tra ở nguồn riêng.
  const active = await jobPolicy.isActiveAuthorizedGrant(grant.grantId);
  if (!active) {
    throw new ForbiddenError();
  }

  // Query thực sự ràng buộc cả tenant, document và chính sách dữ liệu.
  const document = await scopedRepository.readExportable({
    tenantId: grant.tenantId,
    documentId: grant.documentId
  });
  if (!document) {
    throw new NotFoundError();
  }

  return exportMapper.toApprovedView(document);
}
```

**Những giới hạn phải nhớ:**

- TypeScript type không tạo danh tính thật; chỉ middleware/verifier có thẩm quyền mới được tạo giá trị đã xác minh.
- `jobPolicy` lỗi không được mặc định `true`. Cần xác định hành vi outage và kết quả audit.
- Trạng thái tài liệu hoặc quyền có thể thay đổi giữa kiểm tra và đọc; repository cần bảo vệ invariant ở thời điểm sử dụng theo threat model.
- Nếu cùng process có DB credential toàn quyền, kẻ tấn công RCE có thể gọi DB trực tiếp; nên có data boundary độc lập khi rủi ro yêu cầu.
- Trả dữ liệu đã lọc trường là cần thiết nhưng phải bảo đảm **mỗi đường đọc khác**, như cache, export, search hay object storage, cũng tuân thủ policy.

## 12. “Ai có quyền tin ai?” — mô hình trust policies rõ chủ sở hữu

Thực tế, những quan hệ tin cậy rất dễ bị mở rộng khi thêm service hoặc môi trường. Hãy tổ chức chính sách thành các lớp trách nhiệm:

| Quyết định | Chủ sở hữu phù hợp | Cơ chế kiểm chứng |
| --- | --- | --- |
| Root CA/issuer nào được tin? | Identity/security/platform team | Trust store/metadata, policy review, rotation |
| Workload identity nào được cấp? | Platform/IAM có quyền theo quy trình | Attestation/federation, binding vào workload |
| User nào có role trong tenant? | Tenant/admin nghiệp vụ và hệ thống identity phù hợp | Membership/role store, audit, revocation |
| Ai được đọc document? | Document/data owner | Resource policy/ACL, scoped query |
| Job nào còn hiệu lực? | Job Service và owner của use case | Job state, grant, TTL, idempotency |
| Ai được deploy và sửa trust policy? | CI/platform/security với phân tách trách nhiệm | IAM, branch/environment gate, audit |
| Ai được xem/xóa audit? | Security/operations độc lập với app runtime | Quyền ghi/đọc/xóa riêng, retention |

Một IdP phát token hợp lệ **không nên** đồng thời tự quyết định tất cả quy tắc nghiệp vụ trên mọi tài liệu, trừ khi hợp đồng và hệ thống phân quyền được thiết kế rõ cho việc đó. Trust anchor chỉ được trao **quyền xác nhận những thuộc tính cần thiết**, không phải quyền vô hạn.

### 12.1. Trust policy cũng là tài sản cần bảo vệ

Nếu một workload có thể tự thêm issuer, mở allowed audience, thay role mapping hoặc gắn service account đặc quyền, nó có thể **sửa ranh giới tin cậy** thay vì phải vượt ranh giới đó.

Do đó:

- Quyền **sử dụng** một service cần tách khỏi quyền **sửa policy** của service.
- CI/CD build và deploy không nên tự sửa IAM trust relationship của chính nó.
- Thay đổi root/issuer/CA/JWKS endpoint, role bindings và policy phải được review/audit phù hợp.
- Cần cảnh báo thay đổi bất thường, kiểm chứng trạng thái **thực** sau deploy và có cách thu hồi/quay lại cấu hình an toàn.

### 12.2. Trust store chung không mặc nhiên là thiết kế sai

Dùng IdP hoặc root CA chung giúp chuẩn hóa và quản trị. Nhưng phải **giới hạn các quyền nảy sinh từ bằng chứng chung**. Trong nhiều trường hợp, có thể dùng chung issuer nhưng tách bằng audience, client/workload identity, tenant/resource scope, environment và IAM policy. Nếu một issuer bị chiếm có thể phát token vượt mọi ranh giới, cần đánh giá thêm phân vùng trust domain hoặc cơ chế bảo vệ độc lập.

## 13. Rotation, revocation và sự thay đổi của chuỗi tin cậy

Trust relationship có vòng đời; nó không phải một cấu hình “đặt một lần dùng mãi”.

### 13.1. Các biến cố thường gặp

| Biến cố | Nguy cơ | Phản ứng cần thiết |
| --- | --- | --- |
| Root/intermediate CA hết hạn | Các bên không còn xây được certificate path hợp lệ | Kế hoạch thay anchor/cert chain, kiểm thử tương thích |
| Private key của issuer bị lộ | Đối thủ có thể phát hành bằng chứng giả trong phạm vi khóa đó | Thu hồi/loại bỏ trust phù hợp, thay khóa, kiểm tra sự cố |
| JWKS xuất hiện key mới | Verifier không biết key sẽ từ chối token hợp lệ | Cache/refetch theo policy, xác minh metadata/issuer đúng |
| Một key bị loại khỏi JWKS | Token cũ có thể không xác minh được hoặc cần bị thu hồi | Chính sách vòng đời key/token, tránh chấp nhận key ngoài nguồn đã duyệt |
| User bị khóa hoặc rời tổ chức | Token còn hạn có thể tiếp tục được chấp nhận nếu không có cơ chế thu hồi nhanh | Revocation/session policy, TTL phù hợp, quyền tại điểm sử dụng |
| Worker bị thu hồi quyền | Grant/job đang chạy có thể còn hiệu lực | Chặn cấp grant mới, xử lý grant hiện tại theo độ trễ thu hồi |
| CI repo/branch đổi owner | Subject/trust condition có thể trỏ tới đối tượng khác | Revalidation của identity binding và trust policy |
| Service đổi trust domain | Peer identity hoặc federation audience thay đổi | Migration có kiểm soát và negative tests cho domain cũ |
| Tenant membership thay đổi | Role/ACL lưu cache không còn đúng | Invalidation hoặc kiểm tra quyền hiện tại ở data boundary |
| Staging/production bị gộp config | Token môi trường ít tin cậy được chấp nhận ở production | Issuer/audience/env isolation và phát hiện drift |

### 13.2. Rotation khác revocation

- **Rotation:** giới thiệu khóa hoặc credential mới, cập nhật consumer và loại dần bản cũ theo kế hoạch.
- **Revocation:** làm bằng chứng/credential không còn được chấp nhận ở điểm thực thi quyền.
- **Trust removal:** gỡ issuer, root, CA hoặc quan hệ delegation khỏi danh sách được tin; thường có phạm vi ảnh hưởng rộng.

Thay secret trong vault **không làm vô hiệu bản sao đã bị lấy trộm** nếu resource server vẫn chấp nhận credential cũ. Tương tự, xóa user khỏi UI quản trị không bảo đảm mọi access token còn hạn bị từ chối nếu policy không có cơ chế thu hồi.

### 13.3. Chính sách thu hồi có đánh đổi

Một access token tự chứa có TTL ngắn có thể hạn chế cửa sổ lạm dụng nhưng khó thu hồi tức thì nếu resource server chỉ verify chữ ký/expiry. Introspection hoặc kiểm tra trạng thái phiên/grant cho phép cập nhật nhanh hơn nhưng tạo dependency và yêu cầu fail-secure khi service chính sách lỗi.

Với chứng thư TLS, khả năng và hành vi thu hồi qua CRL/OCSP khác nhau theo nền tảng và cấu hình. Không nên ghi “đã có revocation” nếu client thực tế **không kiểm tra trạng thái đó** hoặc fail-open khi không liên lạc được.

**Chọn chính sách theo mức rủi ro và yêu cầu thời gian thu hồi**, ghi rõ độ trễ chấp nhận được và kiểm thử hành vi thật.

### 13.4. Không giải quyết sự cố bằng cách mở trust

Khi một issuer/CA bị lỗi hoặc JWKS không tải được, những hành vi sau là nguy hiểm:

- Tắt signature verification để giữ API hoạt động.
- Chấp nhận mọi issuer, mọi audience hoặc algorithm bất kỳ.
- Chuyển sang trust store của staging mà không đánh giá.
- Bỏ kiểm tra client certificate trong mTLS.
- Dùng một master/admin credential được hardcode cho mọi request.

Thay vào đó, xác định chính sách cache có thời hạn và nguồn tin cậy, cơ chế dự phòng đã được phê duyệt hoặc từ chối các hành động nhạy cảm khi không thể xác minh.

## 14. Những quan hệ tin cậy thường bị mở rộng ngoài ý muốn

| Thiết kế sai | Quan hệ trust bị mở rộng | Thay đổi cần thiết |
| --- | --- | --- |
| API chỉ kiểm chữ ký JWT | Bất kỳ token cùng key có thể được dùng ở API | Kiểm token type, issuer, audience, expiry, scope và resource |
| Admin API chấp nhận token của Document API | Token audience thấp hơn được dùng ở đích quyền cao | Audience/resource server separation |
| Production tin CA và mọi SAN của staging | Workload ít tin cậy được coi như production | Workload identity/trust domain/env policy |
| Data API tin mọi service có mTLS | Service có certificate được đọc dữ liệu không thuộc nhiệm vụ | Identity-to-action/resource mapping và grant |
| Gateway gửi `X-User-Id` không được bảo vệ | Client có thể giả danh user khác | Header stripping, kênh đáng tin, delegation verification |
| Worker tin `userId`/`tenantId` từ queue | Producer được quyền publish được nâng thành quyền đọc dữ liệu | Verify job/grant ở nơi nhận; scope tại Data API |
| Cloud role tin mọi repo trong org | Repo test hoặc workflow chưa review có thể deploy production | Match repo/workflow/environment/ref và scope role |
| Một user thuộc tenant A được xem mọi tenant | Membership bị suy ra thành quyền toàn hệ thống | Resource/tenant policy ở mỗi use case |
| Service có quyền sửa policy của chính nó | Workload có thể tự cấp quyền mới | Separation of duties, protected control plane |
| Shared signing key cho mọi token | Lộ khóa có thể làm giả nhiều loại token/mục đích | Tách issuer/key/purpose khi phù hợp, token-type validation |
| Cache `ALLOW` vô hạn | Quyền bị thu hồi vẫn được dùng | TTL, policy version, invalidation/re-evaluation |
| Thêm issuer vào trust store để sửa lỗi tạm | Một tập token rộng mới được tin lâu dài | Ràng buộc purpose, owner, thời hạn ngoại lệ và audit |

### 14.1. “Tín nhiệm do kế thừa” trong module và hạ tầng

Một component có thể có public API được bảo vệ đúng nhưng còn đường DB admin trực tiếp. Khi một caller bị chiếm hoặc nhận quyền runtime rộng, nó **không cần vượt qua** API trust policy để lấy dữ liệu.

Kiểm chứng trust relationship phải xét **mọi đường có thể sử dụng năng lực đó**, không chỉ một route. Điều này nối hierarchical trust với **least common mechanism, complete mediation, compartmentalization và defense in depth**.

### 14.2. Dữ liệu đã đến đúng nguồn vẫn cần kiểm chứng ở ngữ cảnh mới

Một user profile được IdP xác thực có thể chứa tên hiển thị do user tự đặt. Khi đưa vào HTML, tên đó vẫn cần output encoding để chống XSS. Khi dùng profile để quyết định quyền admin, những trường do user tự quản lý không được xem như claim quyền.

**Tin nguồn cho một loại thông tin không đồng nghĩa tin mọi trường và mọi mục đích.** Mối quan hệ tin cậy cần xác định **claim nào** được nguồn đó bảo đảm.

## 15. Threat model cho một chuỗi trust bị chiếm

Hãy xem nền tảng giả định có IdP, workload CA, Job Service và Data API. Kẻ tấn công có thể chiếm một service ít đặc quyền hoặc đánh cắp credential của một worker.

### 15.1. Các mục tiêu của đối thủ

- Phát hành hoặc sử dụng token dưới danh tính người khác.
- Dùng token của API ít đặc quyền để truy cập Admin API.
- Mở rộng job grant từ một document thành toàn bộ tenant.
- Dùng workload identity staging để kết nối production.
- Đọc dữ liệu tenant khác bằng ID hoặc shared DB credential.
- Thay trust policy/CI workflow để phát credential production.
- Dùng khóa trung gian bị lộ để chứng thực workload giả.
- Xóa dấu vết thay đổi và tiếp tục sử dụng credential cũ sau revocation.

### 15.2. Xác định blast radius

| Tài sản bị chiếm | Điều kẻ tấn công có thể thử | Lớp bảo vệ cần độc lập |
| --- | --- | --- |
| Token của user | Gọi API ngoài audience/action hoặc vượt tenant | Verifier và per-resource AuthZ |
| Worker RCE | Dùng mọi credential có trong process, gọi Data API hoặc DB | Workload identity hẹp, grant theo job, data access boundary |
| CI workflow | Đổi artifact, xin cloud role hoặc sửa IAM | Bảo vệ source/workflow, federation conditions, quyền deploy hạn chế |
| Intermediate CA | Phát chứng thư giả trong phạm vi mà hệ thống tin | CA constraints, trust domain mapping, issuer revocation/rekey |
| Job Grant Service | Cấp grant giả hoặc quyền rộng | Tách quyền cấp, audit độc lập, policy constraints, monitoring |
| IdP issuer | Phát bằng chứng danh tính giả trong trust domain | Hạn chế quyền resource ở service, phân vùng trust khi cần, ứng cứu issuer compromise |
| Shared database account | Truy vấn ngoài interface ứng dụng | Role/tenant isolation, RLS được kiểm chứng, Data API hoặc phân vùng |
| Control plane/IAM admin | Thay policy để mở trust | Phân tách trách nhiệm, phê duyệt và audit ngoài phạm vi người sửa |

Đừng giả định “mã độc phải giả certificate chain” nếu worker đã có **credential hợp lệ đọc mọi dữ liệu**. Threat model phải xem những năng lực sẵn có khi một component bị chiếm.

### 15.3. Điểm tập trung rủi ro

Một hệ thống có thể có nhiều service riêng nhưng chỉ một issuer ký token, một CA cấp mọi chứng thư, một KMS key giải mã mọi tenant và một CI role sửa IAM. Đây là các **common-mode dependencies**.

Không nhất thiết phải nhân đôi mọi hệ thống. Cần đánh giá rủi ro bị chiếm, giới hạn quyền của thành phần trung tâm, khả năng tách miền tin cậy, kiểm soát thay đổi, phục hồi và phát hiện sự cố.

## 16. Test đúng quan hệ, không chỉ test “đăng nhập thành công”

### 16.1. Ma trận kiểm thử âm tính

| Mục tiêu | Trường hợp cần thử trong môi trường được phép | Kết quả mong đợi |
| --- | --- | --- |
| **Issuer** | Token ký hợp lệ nhưng issuer staging gửi production | Bị từ chối |
| **Audience** | Token của Document API gửi Admin API | Bị từ chối |
| **Token type** | OIDC ID token dùng để gọi resource API | Bị từ chối theo token policy |
| **Algorithm** | JWT header yêu cầu thuật toán không được policy cho phép | Bị từ chối, không tự đổi thuật toán |
| **Unknown key** | `kid` không tồn tại trong tập key issuer hợp lệ | Không fail-open; chỉ refetch theo policy |
| **Time** | Token hết hạn hoặc chưa đến `nbf` | Bị từ chối theo quy tắc thời gian |
| **Subject** | Token user A được dùng như workload B | Bị từ chối |
| **Workload mTLS** | Chứng thư workload A cố gọi action chỉ dành cho B | Bị từ chối ở policy |
| **Certificate identity** | Chứng thư đúng CA nhưng SAN không khớp peer được phép | TLS/identity verifier từ chối |
| **Certificate purpose** | Chứng thư sai EKU/usage theo policy | Bị từ chối |
| **Delegation** | Grant cho doc-91 được dùng với doc-92 | Bị từ chối tại Data API |
| **Tenant** | User tenant A đọc tài liệu tenant B không có grant | Bị từ chối, không lộ nội dung |
| **Revocation** | User/job bị thu hồi trước khi thực hiện thao tác | Không cấp quyền mới ngoài chính sách |
| **Replay** | Cùng job/event chạy lại nhiều lần | Không nhân đôi hiệu ứng trái mong muốn |
| **CI federation** | Workflow từ repo/branch/environment chưa duyệt xin production role | Cloud trust policy từ chối |
| **Header spoofing** | Client tự gửi `X-User-Id: admin` | Backend không coi đó là danh tính đã xác minh |
| **Direct DB** | Worker dùng identity thật thử query tenant khác | DB/Data API từ chối theo kiến trúc |
| **Policy outage** | Issuer metadata/Job Policy Service không khả dụng | Không cấp mới quyền nhạy cảm khi thiếu kiểm chứng |
| **Audit** | Workload cố sửa/xóa lịch sử cấp quyền của chính nó | Audit store/IAM từ chối |
| **Trust drift** | Manifest/tài khoản deploy cố thêm issuer hoặc role không duyệt | Policy gate/alert phát hiện và từ chối nếu bắt buộc |

**Đừng dùng một token giả lập có `sub=admin` rồi chỉ kiểm tra parser.** Bài test security thực sự cần qua verifier, policy và resource endpoint bằng những bằng chứng **hợp lệ hoặc cố ý sai** ở đúng boundary.

### 16.2. Kiểm thử dương tính

Để tránh một policy “chặn tất cả” trông như an toàn, cần chứng minh:

1. User thuộc tenant A và có quyền đọc doc-91 với access token đúng issuer/audience gọi Document API thành công.
2. Export Worker có identity production và grant hợp lệ cho job đọc đúng doc-91, Data API trả **DTO được duyệt**.
3. CI workflow đã phê duyệt trên ref/environment được bảo vệ có thể nhận role deploy hẹp và deploy artifact hợp lệ.
4. Rotation key/certificate theo kế hoạch không làm gián đoạn service ngoài cửa sổ đã thiết kế.
5. Thu hồi quyền user A không làm user B hoặc workload không liên quan mất quyền hợp lệ.

### 16.3. Test đường thực thi, không chỉ helper

Một unit test xác minh hàm `isAuthorized()` trả false chưa chứng minh endpoint mới **đã gọi** hàm đó. Cần:

- **Verifier test:** token/cert đối với issuer, audience, type, expiry, key rotation.
- **Policy test:** action/resource/tenant/delegation và sự thay đổi role.
- **Integration test:** Data API, DB role/RLS, Job Service, KMS/IAM với danh tính thực.
- **End-to-end test:** user → gateway → service → job → worker → storage.
- **Drift test:** actual IAM/mesh/CA/trust policy sau deploy khớp trạng thái được phê duyệt.

### 16.4. Mutation test để xác nhận test bắt đúng lỗi

Trong môi trường thử nghiệm được phép, tạm:

1. Bỏ kiểm tra `audience` của verifier.
2. Bỏ ràng buộc `documentId` của grant.
3. Nới CI federation từ một workflow sang cả organization.
4. Cho `export-worker-staging` vào danh sách production workload.

Ở mỗi bước, bộ kiểm thử phải phát hiện vi phạm. Nếu vẫn xanh, có thể bộ test chỉ kiểm tra happy path hoặc kiểm tra helper không gắn với đường thực.

Không thực hiện thử khai thác trái phép trên production hoặc hệ thống ngoài phạm vi ủy quyền.

## 17. Khi trust verifier hoặc issuer bị lỗi: fail securely

| Sự cố | Thiết kế an toàn | Sai lầm thường gặp |
| --- | --- | --- |
| Không lấy được JWKS | Chỉ dùng key cache còn đáng tin theo policy, hoặc từ chối token chưa xác minh | Bỏ signature verification |
| Issuer URL thay đổi | Xác minh cấu hình và nguồn metadata đã duyệt | Nhận issuer từ token rồi tải key URL bất kỳ |
| Chứng thư hết hạn | Từ chối peer không hợp lệ và rotation có kế hoạch | Tắt kiểm tra chứng thư |
| OCSP/CRL unavailable | Áp dụng chính sách thu hồi được duyệt theo mức rủi ro | Mặc định nói đã xác minh “not revoked” khi chưa kiểm |
| Job Policy Service timeout | Không cấp quyền đọc mới không thể chứng minh | Dùng `tenantId` từ queue làm quyền |
| Clock skew | Cho mức lệch nhỏ, có kiểm soát theo giao thức | Kéo dài hiệu lực token vô hạn |
| Grant không có audience | Từ chối nếu profile yêu cầu audience | Để mọi API chấp nhận cùng grant |
| Mismatch tenant | Không trả dữ liệu; audit từ chối theo chính sách | Bỏ lọc tenant để query không rỗng |
| CI OIDC bị lỗi | Không cấp deploy role từ nguồn chưa được chứng minh | Dùng lại cloud admin key chung hardcode |
| User bị thu hồi | Áp dụng session/grant/resource policy | Tin token còn hạn như quyền bất biến |
| Không ghi được audit bắt buộc | Từ chối thao tác đặc biệt hoặc dùng kênh bền vững đã duyệt | Chấp nhận hành động nhạy cảm mà không có bằng chứng |

**Fail securely** không có nghĩa mọi yêu cầu đều phải ngừng nếu issuer gặp sự cố. Một tính năng công khai không cần AuthN có thể tiếp tục. Nhưng nơi cần bằng chứng tin cậy **không được tự chế bằng chứng hoặc mở quyền mới**.

### 17.1. Cẩn trọng với cache quyết định tin cậy

Cache kết quả verify token, membership hoặc policy có thể cải thiện hiệu năng nhưng cần:

- Key gắn với issuer, audience, token profile, subject và policy version phù hợp.
- TTL không dài hơn giới hạn hiệu lực/thu hồi đã cam kết.
- Quy tắc invalidation khi role, membership hoặc issuer thay đổi.
- Không reuse kết quả `ALLOW` của tenant A cho actor hoặc tenant B.
- Cơ chế fallback được kiểm thử khi cache không sẵn sàng.

Một token đã verify không có nghĩa quyết định quyền tài nguyên **vĩnh viễn** vẫn đúng.

## 18. Quan sát và phát hiện trust drift sau triển khai

Giả sử kiến trúc đã phê duyệt:

- Admin API chỉ chấp nhận audience `admin-api-prod`.
- Export Worker chỉ sử dụng workload identity `export-worker-prod`.
- CI production role chỉ cấp cho một workflow release đã duyệt.
- Data API kiểm tra job grant và tenant mỗi lần đọc.

Sau sáu tháng, một “sửa lỗi nhanh” cho phép mọi audience chung, một ServiceAccount được gắn thêm quyền DB và staging có thể dùng production CA. Hệ thống có thể hoạt động bình thường nhưng **trust relationship đã drift**.

### 18.1. Đối chiếu ba trạng thái

| Trạng thái | Bằng chứng cần có |
| --- | --- |
| **Security baseline** | Danh sách issuer/anchor, audience, workload ID, quyền và forbidden edges |
| **Desired configuration** | IdP/client config, CA/mesh policy, IAM trust, Kubernetes RBAC, CI workflow, resource grants |
| **Actual configuration** | Những issuer/key/role đang được chấp nhận và permission có hiệu lực thực sự |

Kiểm chứng bằng cách đọc config **và thử yêu cầu có kiểm soát**: token sai audience bị từ chối, staging identity không vào được production, worker không đọc chéo tenant và CI từ nhánh không được duyệt không xin được role.

### 18.2. Dấu hiệu cảnh báo

- Issuer/CA mới xuất hiện trong trust store mà không có phê duyệt.
- Role trust policy được nới từ một repo sang wildcard.
- Access token của ứng dụng A bắt đầu được API B chấp nhận.
- Tỷ lệ token sai audience/issuer hoặc certificate identity mismatch tăng.
- Worker thử cấp grant cho tài liệu ngoài job.
- Số lần gọi Admin API hoặc KMS từ workload ít quyền tăng bất thường.
- Khóa đã được yêu cầu thu hồi vẫn thấy được resource server chấp nhận.
- Tài khoản deploy có thể thay đổi IAM hoặc audit do chính nó sử dụng.

Không ghi raw token/private key vào log để tiện debug. Telemetry nên chứa identifier, actor/workload, issuer ID, audience, action, decision và reason code ở mức được phép.

### 18.3. Audit chứng minh điều gì?

Log `iss=trusted-idp` và `signature=valid` hữu ích, nhưng chưa đủ chứng minh quyền trên tài nguyên. Audit ở nơi thực thi nên gắn:

- Actor hoặc workload identity đã xác minh.
- Token/grant issuer và loại bằng chứng phù hợp.
- Audience, action, resource/tenant, policy version và decision.
- Job/delegation ID nếu có.
- Thời điểm, request correlation và outcome thực tế.

Audit không nên chứa token nguyên bản, credential hoặc dữ liệu nhạy cảm không cần thiết. Quyền xóa/sửa bằng chứng cần tách khỏi workload được ghi nhận.

## 19. Bài thực hành: kiểm chứng chuỗi trust của nền tảng tài liệu

### 19.1. Hiện trạng

Một nền tảng SaaS có ba môi trường development, staging và production. Người dùng xác thực bằng OIDC; các service giao tiếp qua mTLS; worker nhận job từ queue và dùng grant để đọc dữ liệu.

```text
User -> Browser -> Gateway -> Document API -> Queue -> Export Worker
                                                |           |
                                                v           v
                                               IdP      Data API
                                                         |
                                                         v
                                                      Documents DB

CI -> Cloud Federation -> Production Deploy Role

Hiện trạng cấu hình:
  1. Document API và Admin API dùng cùng hàm JWT verifier.
     Hàm chỉ kiểm chữ ký bằng JWKS, không kiểm audience/token type.
  2. Trust store mTLS chung cho mọi workload production và staging.
     Data API chỉ kiểm certificate có CA hợp lệ, không kiểm workload SAN.
  3. Queue cho mọi service nội bộ quyền publish.
     Payload chứa tenantId, documentId, actorId, role, jobId.
  4. Export Worker tin toàn bộ payload rồi query DB bằng app_shared.
     app_shared có quyền SELECT mọi bảng của mọi tenant.
  5. Job Service cấp grant tùy theo tenantId/documentId từ queue,
     không xác minh quyền user hoặc trạng thái job.
  6. CI production role chấp nhận mọi OIDC subject bắt đầu bằng
     tên organization, kể cả workflow trong repo thử nghiệm.
  7. Một tài khoản deploy có thể sửa chính CI trust policy.
  8. Khi JWKS không tải được, API bỏ qua kiểm tra chữ ký trong 60 giây.
  9. Cache AuthZ giữ ALLOW trong 24 giờ, không invalidation khi revoke.
 10. Audit chỉ ghi "executor=app_shared", không có actor/job đáng tin.
```

### 19.2. Nhiệm vụ

1. **Vẽ trust graph:** nêu rõ trust anchor, issuer, verifier, subject, audience, delegation hop và data boundary.
2. **Phân biệt từng quan hệ:** ít nhất sáu trường hợp có “bằng chứng hợp lệ” nhưng **không đủ quyền**.
3. **Đề xuất policy JWT:** Document API và Admin API được phép nhận loại token/audience nào? ID token được dùng ở đâu?
4. **Ràng buộc mTLS:** cách kiểm workload identity/tenant/trust domain tại Data API; vì sao CA hợp lệ chưa đủ?
5. **Thiết kế Job Service:** xác định nguồn actor, tenant, document, job status và cách cấp grant cho worker, chống tự mở scope.
6. **Tách credential DB:** thay `app_shared` hoặc đưa data access về một điểm thực thi có scope; nêu giới hạn nếu chưa tách được ngay.
7. **Thu hẹp CI federation:** xác định điều kiện repo, workflow, environment/ref, owner và quyền production deploy role.
8. **Chọn fail-secure và revocation:** sửa hành vi JWKS outage, xử lý quyền bị thu hồi và thời gian cache.
9. **Thiết kế audit:** lưu actor, executor, issuer, audience, job, resource, decision/outcome; không ghi raw token.
10. **Viết test:** ít nhất tám negative tests, ba positive tests và một kịch bản mutation test để chứng minh bộ test phát hiện nới policy.
11. **Ghi ADR:** chấp nhận những trust anchors nào, quyền được chuyển tiếp ra sao, đánh đổi và rủi ro còn lại.

### 19.3. Hướng giải tham khảo

**Vấn đề cốt lõi:** JWT verifier không ràng buộc token vào audience/purpose; mTLS tin certificate chung mà không phân biệt workload; queue payload được dùng làm thẩm quyền; DB shared credential bypass data owner; Job Service phát grant theo dữ liệu do caller tự khai; CI trust policy quá rộng; tài khoản deploy có thể tự mở quyền; fail-open khi JWKS lỗi; cache ALLOW quá lâu; audit thiếu provenance.

**Kiến trúc đích:** Mỗi resource API xác minh token theo issuer/audience/type phù hợp và thực hiện AuthZ trên tài nguyên. Data API xác thực workload cụ thể, kiểm grant theo job/tenant/document/action/TTL/subject. Job Service dựa trên job record đã được tạo từ yêu cầu hợp lệ, không tin role/tenant trong queue; DB role hoặc Data API cưỡng chế scope. CI chỉ chấp nhận workflow/ref/environment đã duyệt và quyền deploy hẹp; sửa trust policy qua danh tính/quy trình khác. Không bỏ verify khi JWKS outage; cache có giới hạn và invalidation phù hợp.

**Kiểm thử âm tính mẫu:** ID token gọi Data API bị từ chối; token Document API gọi Admin API bị từ chối; staging workload mTLS không được Data API production cấp quyền; worker dùng grant doc-91 đọc doc-92 bị từ chối; job đã bị hủy không đọc thêm dữ liệu; producer không có ACL không tạo job; CI workflow repo thử nghiệm không xin được role production; request qua cache sau khi revoke không được tiếp tục cấp quyền ngoài thời hạn chính sách.

**Kiểm thử dương tính mẫu:** User có quyền trên doc-91 đọc được tài liệu với access token đúng audience; Export Worker production với job/grant hợp lệ tạo được bản xuất đúng doc-91; release workflow được phê duyệt triển khai artifact hợp lệ mà không cần cloud admin role.

**Rủi ro còn lại:** Khi một issuer hoặc Job Grant Service bị chiếm, nhiều bằng chứng có thể bị giả mạo; cần kiểm soát khóa, quyền cấp grant, giới hạn resource ở nơi sử dụng và audit độc lập. Một worker có grant hợp lệ có thể làm lộ dữ liệu thuộc chính job đang xử lý khi bị RCE; cần cô lập runtime, quota và khả năng thu hồi.

## 20. Mẫu Architecture Decision Record

```text
ADR-079: Kiểm chứng trust relationship cho API, worker và CI federation

Bối cảnh:
- SaaS nhiều tenant có OIDC, mTLS, queue, data service và CI/CD.
- Một chữ ký/certificate hợp lệ không bảo đảm quyền trên resource.
- Mọi bên nhận phải biết issuer, subject, audience, scope, trust domain
  và đường ủy nhiệm phù hợp với use case.

Quyết định:
- Mỗi API có token verifier theo profile được hỗ trợ, expected issuer,
  audience, token type, thuật toán/khóa và thời gian hiệu lực riêng.
- Không chấp nhận OIDC ID token như access token ở resource server.
- mTLS xác thực workload, sau đó AuthZ xác định action/resource riêng.
- Không cấp quyền chỉ vì chứng thư do CA chung phát hành.
- Job Grant Service chỉ phát grant theo job record/actor đã được duyệt;
  grant ràng buộc workload subject, Data API audience, tenant, document,
  action, TTL và trạng thái thu hồi.
- Data API và storage cưỡng chế scope ở nơi sử dụng; worker không được
  truy vấn DB bằng shared admin credential.
- CI production federation yêu cầu repo/workflow/ref/environment hợp lệ,
  quyền deploy hẹp và phê duyệt phù hợp; CI không tự sửa trust policy.
- Không mở issuer, audience, CA, scope hoặc chữ ký khi verifier lỗi.
- Trust anchors, role bindings và policy thay đổi qua review/audit riêng.
- Kiểm tra actual state, key rotation, revocation và trust drift định kỳ.

Phương án không chọn:
- Tin mọi token do một issuer ký cho mọi API.
- Coi mọi chứng thư cùng CA là cùng một quyền workload.
- Để queue payload hoặc shared DB role quyết định phạm vi job.
- Cho CI role quyền sửa chính trust policy bảo vệ nó.

Đánh đổi:
- Thêm cấu hình verifier theo service, quản lý grants và policy.
- Có chi phí gọi Job/Policy Service và phức tạp khi issuer/key rotation.
- Cần xử lý outage, caching và revoke mà không fail-open.

Kiểm thử chấp nhận:
- Sai issuer, audience, token type, key, SAN, scope và tenant bị từ chối.
- Job sai document, hết hạn hoặc bị hủy không được truy cập dữ liệu.
- Staging workload/CI không nhận quyền production.
- DB/Data API từ chối truy cập ngoài scope bằng credential thực.
- JWKS hoặc grant policy outage không tạo quyền nhạy cảm mới.
- Yêu cầu và pipeline hợp lệ vẫn hoạt động.
- Audit gắn actor, executor, grant, action, resource, decision và outcome.

Rủi ro còn lại:
- Issuer/CA/Job Grant Service là điểm tập trung thẩm quyền; cần bảo vệ
  khóa, phân vùng trust phù hợp và quy trình thu hồi/ứng cứu.
- Token/grant còn hiệu lực hoặc dữ liệu đã phát ra ngoài có thể bị
  lạm dụng trong giới hạn quyền hợp lệ; cần TTL và kiểm soát egress.
```

## 21. Checklist kiểm chứng trust relationship trước triển khai

- [ ] Đã lập trust graph và phân loại rõ trust anchor, issuer/CA, verifier, subject, audience và delegation hop.
- [ ] Với mỗi trust edge, nêu được **đúng thuộc tính** mà issuer có quyền xác nhận.
- [ ] Không suy ra AuthZ trên tài nguyên từ việc AuthN hoặc chữ ký thành công.
- [ ] Đã phân biệt ID token, access token, refresh token, client certificate và job grant.
- [ ] Resource API kiểm issuer/audience/token type, thời gian và thuật toán/khóa bằng verifier đáng tin.
- [ ] Verifier không lấy issuer/JWKS/algorithm tùy ý từ token hoặc request mà thiếu policy.
- [ ] Có chính sách JWKS metadata, cache, key rotation và hành vi khi unknown key/outage.
- [ ] TLS/PKI kiểm certificate chain, hostname/SAN, validity và usage theo profile thích hợp.
- [ ] mTLS client identity được ánh xạ với workload/trust domain và hành động cụ thể, không chỉ CA chung.
- [ ] Workload staging/dev không được mặc nhiên dùng identity hoặc trust dành cho production.
- [ ] User identity, membership, role và tài nguyên được đánh giá riêng khi có nhiều tenant.
- [ ] Mọi delegation/job grant giới hạn subject, audience, action, resource, tenant và thời hạn.
- [ ] Không cho service được ủy nhiệm tự cấp lại quyền rộng hơn hoặc chuyển tiếp trái policy.
- [ ] Queue producer ACL không bị coi là bằng chứng job/tenant authorization.
- [ ] Data API/repository/DB/storage giới hạn truy cập đúng resource, không có đường shared-admin bypass thông thường.
- [ ] CI/cloud federation ràng buộc issuer, audience, repo, workflow, ref/environment và phê duyệt phù hợp.
- [ ] Build/deploy identity không được tự nới IAM trust relationship của chính nó.
- [ ] Có chính sách revocation và độ trễ thu hồi chấp nhận được cho token, certificate, job và membership.
- [ ] Cache quyết định `ALLOW` có giới hạn/invalidation; không tái dùng kết quả giữa actor/tenant/audience.
- [ ] Khi verifier, IdP, PKI, policy hoặc network dependency lỗi, không tự động mở trust.
- [ ] Root CA, issuer, trust store, signing keys và role policy có owner, quy trình thay đổi và audit.
- [ ] Có giám sát trust drift, actual permissions và quyền cấp credential thực tế sau deploy.
- [ ] Audit phân biệt actor, workload executor, delegation/job, action, resource, policy version và kết quả.
- [ ] Logs không chứa raw token, private key, secret hoặc tài liệu không cần thiết.
- [ ] Đã thử negative tests với sai issuer, audience, token type, SAN, scope, tenant, expiry và revocation.
- [ ] Đã thử CI staging/PR/workflow trái quyền và quyền control plane với danh tính thực.
- [ ] Có positive tests cho user, job và workflow hợp lệ; rotation không phá đường chính đáng ngoài kế hoạch.
- [ ] Có kế hoạch ứng phó khi issuer/CA/Job Grant Service hoặc tài khoản deploy bị chiếm.
- [ ] Đã ghi quyết định, đánh đổi, phụ thuộc chung và rủi ro còn lại trong ADR.

## 22. Câu hỏi tự đánh giá

1. Một token có chữ ký hợp lệ có tự chứng minh user được đọc mọi tài liệu không? Vì sao?
2. Trust anchor, issuer, verifier, subject và audience khác nhau ở điểm nào?
3. Vì sao A tin B xác nhận danh tính không đồng nghĩa A cho B quyền cấp admin cho C?
4. Trong TLS/PKI, vì sao chain hợp lệ nhưng SAN không khớp vẫn phải bị từ chối?
5. Chứng thư do cùng CA ký có khiến hai workload có cùng quyền không?
6. Khác biệt cốt lõi giữa ID token và access token là gì?
7. Vì sao kiểm chữ ký JWT mà không kiểm issuer/audience/token type là chưa đủ?
8. Những vấn đề gì xuất hiện nếu verifier lấy JWKS URL từ token do caller gửi?
9. mTLS xác nhận điều gì về service gọi? Nó chưa xác nhận điều gì về end user?
10. Khi Document API tạo export job, worker có nên tin `tenantId` của queue làm bằng chứng quyền không?
11. Một delegated grant nên ràng buộc những thuộc tính nào để tránh mở rộng quyền?
12. Khi service A nhận một grant dành cho Data API, có được chuyển grant đó sang Admin API không?
13. Vì sao CI federation chỉ giới hạn `issuer=trusted-ci` là không đủ?
14. Một protected production workflow nhưng dùng build dependency độc hại có rủi ro gì?
15. RLS/DB role giúp gì nếu application service bị chiếm? Những giới hạn nào còn tồn tại?
16. Rotation, revocation và loại bỏ trust anchor khác nhau thế nào?
17. Tại sao cache `ALLOW` dài hạn có thể phá chính sách thu hồi quyền?
18. Khi không tải được JWKS, vì sao tắt verify chữ ký là fail-open?
19. Phải kiểm chứng điều gì để chứng minh production không tin workload staging ngoài dự kiến?
20. Audit nên ghi những thông tin nào để phân biệt user khởi tạo và worker thực thi?
21. Làm thế nào để test chứng minh một API mới không chỉ **có hàm** kiểm tra quyền mà thực sự **thực thi** quyền?
22. Nếu issuer hoặc Job Grant Service bị chiếm, những lớp phòng vệ độc lập nào giúp giảm blast radius?

**Ghi nhớ:** **Kiểm chứng trust relationship là kiểm chứng một quyền tin cậy có phạm vi, mục đích và thời gian xác định — không chỉ kiểm tra một chữ ký hay một kết nối được mã hóa.** Một issuer, CA hoặc workload được tin cho việc xác thực không mặc nhiên được phép cấp quyền dữ liệu, quản trị hay ủy nhiệm tiếp. Hãy ràng buộc đúng issuer, subject, audience, action, tenant, resource và delegation ở từng bên nhận; bảo vệ trust anchors và policy khỏi tự mở rộng quyền; kiểm tra thu hồi, fail-secure, actual state và các đường bypass. Khi kết hợp phân quyền tại điểm sử dụng, đặc quyền tối thiểu, phân khoang, phòng vệ chiều sâu và kiểm thử âm tính, hierarchical trust trở thành một thiết kế có thể đánh giá và vận hành an toàn.
