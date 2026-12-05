# Client compromise: mô hình đe dọa khi OAuth client bị xâm nhập

Trong OAuth 2.0, **client compromise** là tình huống một bên không được phép **chiếm quyền kiểm soát hoặc tác động đủ mạnh lên OAuth client**, chẳng hạn ứng dụng trình duyệt bị chèn JavaScript độc hại, thiết bị di động có mã độc, máy chủ backend bị lộ credential hoặc workload bị kẻ tấn công điều khiển. Khi đó, vấn đề không chỉ là **access token bị đánh cắp**: attacker còn có thể sử dụng phiên hiện hành, gửi yêu cầu dưới danh nghĩa client, lấy refresh token, yêu cầu ký DPoP proof hoặc phát sinh các giao dịch hợp lệ về mặt giao thức nhưng trái ý muốn của người dùng.

Với module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, ta quan tâm tới **opaque access token** do Authorization Server (AS) phát hành, **Resource Server (RS)** xác minh qua **token introspection** và các giới hạn về **scope, audience, expiry, revocation, caching**. Client compromise là một bài toán **threat modeling**: xác định tài sản cần bảo vệ, ranh giới tin cậy, khả năng của attacker, đường tấn công, tác động và những biện pháp bảo vệ **có thể hoặc không thể** còn hiệu lực sau khi client bị xâm nhập.

> **Kết luận quan trọng:** **Không có định dạng token nào tự khắc phục được một client đã bị attacker điều khiển hoàn toàn.** Opaque token giúp RS phải lấy trạng thái từ AS, nhưng không ngăn kẻ xấu dùng bearer secret đã lấy được. DPoP/mTLS hạn chế việc **token bị sao chép riêng lẻ**, nhưng nếu attacker có thể điều khiển client để ký proof hoặc sử dụng private key, yêu cầu vẫn có thể hợp lệ ở tầng mật mã. Cần **phòng ngừa, hạn chế tác động, phát hiện, thu hồi và khôi phục** đồng thời.

## 1. Xác định phạm vi và tài sản của threat model

Một threat model cần nêu **hệ thống nào đang được bảo vệ** trước khi chọn giải pháp.

| Tài sản | Chủ sở hữu/vị trí | Vì sao có giá trị với attacker |
| --- | --- | --- |
| **Opaque access token** | Client giữ raw token; AS giữ trạng thái/metadata | Có thể gọi API nếu là Bearer, còn hạn và được RS chấp nhận |
| **Refresh token và token family** | Client được phép giữ; AS quản lý trạng thái và lịch sử sử dụng | Có thể xin nhiều access token mới nếu thiếu chống replay |
| **Client authentication credential** | Confidential client, secret manager/PKI | Có thể giả danh client tại token endpoint trong phạm vi grant/policy |
| **DPoP/mTLS private key** | Keystore, HSM hoặc workload key store | Có thể tạo proof/handshake để dùng sender-constrained token |
| **Session cookie** | Trình duyệt/BFF và session store | Có thể chiếm phiên hoặc ép hành động nếu ranh giới web yếu |
| **Authorization grant/consent** | AS | Quyền nền quyết định client có thể xin token nào |
| **Dữ liệu và thao tác nghiệp vụ** | RS, database ứng dụng | Đọc dữ liệu nhạy cảm, thay đổi đơn hàng, giao dịch sai |
| **Introspection và audit events** | AS, RS, logging pipeline | Dò trạng thái token, che giấu hành vi hoặc làm nhiễu điều tra |

**Tài sản quan trọng nhất không phải luôn là chuỗi token**, mà là **quyền truy cập tài nguyên** và **khả năng tiếp tục cấp credential**. Nếu client bị kiểm soát đủ lâu để tạo giao dịch hợp lệ, thu hồi token sau đó **không tự đảo ngược một giao dịch đã commit**.

### Giả định của bài

- AS là nguồn quyết định issuance/active state, token store và authorization grant.
- RS xác thực access token opaque bằng introspection (RFC 7662) hoặc cache đáng tin còn thời hạn.
- Access token có **audience và scope hữu hạn**, thời hạn rõ, có đường thu hồi.
- Client có thể là **public** (SPA/mobile) hoặc **confidential** (backend/BFF).
- Attacker **không mặc nhiên kiểm soát AS, RS hay toàn bộ hạ tầng**. Nếu attacker đã chiếm AS/token store hoặc private signing key của AS, đó là threat model khác với phạm vi rộng hơn.

## 2. Ranh giới tin cậy trong luồng OAuth 2.0

```mermaid
flowchart LR
    subgraph Z1["Thiết bị / trình duyệt / workload client"]
        APP["OAuth client"]
        TOK["Access/refresh token và key"]
        APP --- TOK
    end
    subgraph Z2["Authorization Server trust boundary"]
        AS["Token endpoint + grant policy"]
        STORE["Opaque token store + revocation"]
        AS --- STORE
    end
    subgraph Z3["Resource Server trust boundary"]
        RS["Protected API"]
        DATA["Business data + authorization"]
        RS --- DATA
    end
    subgraph Z4["Observability boundary"]
        LOG["Log / trace / audit"]
    end
    APP -->|"Grant, client auth, PKCE, DPoP/mTLS"| AS
    AS -->|"Opaque access token"| APP
    APP -->|"Authorization: Bearer hoặc DPoP"| RS
    RS -->|"Introspection có xác thực"| AS
    APP -.->|"Dữ liệu có thể bị log"| LOG
    RS -.->|"Request/decision logs"| LOG
    AS -.->|"Issuance/revocation events"| LOG
```

**Ranh giới cần kiểm chứng:**

1. **Client → AS:** client có được xác thực đúng loại (public/confidential), grant, PKCE, redirect URI, scope/audience và token binding không?
2. **Client → RS:** liệu attacker có thể xuất trình token bị lộ hoặc điều khiển client tạo request hợp lệ không?
3. **RS → AS:** introspection caller có được xác thực, quyền công bố metadata có giới hạn và kết quả có được bảo vệ không?
4. **AS → token store:** dữ liệu token/grant đã commit và thu hồi có nhất quán giữa node, shard, replica không?
5. **Các thành phần → observability:** log/trace/analytics có đang thu thập raw token, refresh token, client secret hoặc DPoP proof không?

**Sai lầm cơ bản:** coi client là một thành phần tin cậy vĩnh viễn vì nó là ứng dụng “do công ty phát triển”. Mã client nằm trên thiết bị người dùng có thể bị quan sát hoặc chỉnh sửa; backend có thể bị xâm nhập qua supply chain, môi trường runtime hoặc lộ secret. **RS luôn phải áp dụng policy server-side**.

## 3. Định nghĩa cụ thể “attacker kiểm soát client”

Không nên dùng một nhãn chung **compromised** để suy luận quá khả năng của attacker:

| Mức kiểm soát | Ví dụ | Attacker có thể | Giới hạn còn lại |
| --- | --- | --- | --- |
| **Chỉ có bản sao access token** | URL/log/clipboard bị lộ | Replay Bearer token khi còn hiệu lực | Không tự có refresh token/private key |
| **Có refresh token** | Browser storage hoặc app data bị trích xuất | Xin access token mới nếu AS chấp nhận refresh | Rotation, sender constraint, grant revocation có thể chặn |
| **Chạy JavaScript cùng origin** | XSS, dependency frontend bị chèn mã | Đọc JS-accessible token, gửi request, điều khiển UI và có thể dùng WebCrypto key | HttpOnly cookie/BFF có thể giảm **token exfiltration**, nhưng không chặn mọi hành động trong phiên |
| **Điều khiển process mobile** | Malware/hooking trên thiết bị | Đọc memory, gọi API, yêu cầu keystore ký | Hardware key có thể không xuất được, nhưng process vẫn có thể sử dụng |
| **Điều khiển backend workload** | Container/host hoặc CI secret bị lộ | Đọc env/secret, gọi token endpoint, sử dụng mTLS key | Quản lý quyền workload, KMS/HSM, network segmentation giảm phạm vi |
| **Có private key của sender-constrained token** | Key file hoặc secret backup bị lộ | Tạo DPoP proof/mTLS handshake để dùng token | Vẫn cần token active, scope/audience và quyền dữ liệu |
| **Toàn quyền trên thiết bị và tài khoản** | Session, key và user context đều bị chiếm | Gần như thao tác thay người dùng trong phạm vi account | Server-side authorization, risk scoring và transaction-level controls vẫn quan trọng |

Mô hình cần ghi rõ **thời gian kiểm soát**, khả năng **đọc**, **ghi**, **gửi request**, **đọc secret**, **ký bằng key không xuất được** và **tạo phiên mới**. Từ đó mới có thể đánh giá một biện pháp như DPoP thực sự giảm được kịch bản nào.

## 4. Attack tree: các mục tiêu khi client compromise

```mermaid
flowchart TD
    ROOT["Mục tiêu: lạm dụng quyền OAuth của client"]
    ROOT --> EX["Đánh cắp credential"]
    ROOT --> USE["Dùng client đang bị điều khiển"]
    ROOT --> PERSIST["Duy trì quyền truy cập"]
    ROOT --> HIDE["Che giấu hành vi"]
    EX --> AT["Lộ access token từ log/storage/memory"]
    EX --> RT["Lộ refresh token"]
    EX --> CK["Lộ client secret hoặc PoP private key"]
    USE --> UI["Script độc hại gửi API request"]
    USE --> SIGN["Điều khiển client ký DPoP proof"]
    USE --> OP["Thực hiện thao tác nghiệp vụ sai mục đích"]
    PERSIST --> REFR["Refresh/rotation/re-authorization"]
    PERSIST --> SESS["Giữ session, thiết bị hoặc workload"]
    HIDE --> NOISE["Làm nhiễu log/telemetry"]
    HIDE --> LOW["Tận dụng scope/audience đã cấp"]
```

Đây là **cây mục tiêu phòng thủ**, không phải chuỗi bước tấn công bắt buộc. Một attacker có thể đi theo nhiều nhánh; **chặn một nhánh không có nghĩa client đã an toàn**. Ví dụ, giữ token trong BFF có thể giảm nhánh “đánh cắp access token từ JavaScript”, nhưng script độc hại trong browser vẫn có thể gọi BFF thay user nếu session đang hợp lệ.

### Tài sản và biện pháp theo từng nhánh

| Nhánh | Kiểm soát chính | Điều còn phải tính |
| --- | --- | --- |
| Lộ access token | Token ngoài URL/log, TTL ngắn, scope/audience hẹp, PoP | Nếu client cũng có key, PoP không còn đủ |
| Lộ refresh token | Refresh rotation hoặc sender constraint, reuse detection, grant revoke | Race/replay và độ trễ revoke |
| Lộ client secret | Secret manager, phân quyền workload, rotation, client scope hạn chế | Secret không thay thế user consent/grant |
| Mã độc dùng ứng dụng hợp lệ | CSP/XSS controls, session controls, anti-fraud, server-side authorization | Request có thể hợp lệ ở tầng OAuth |
| Duy trì phiên | Device/session inventory, revoke family/grant, reauth | Logout ở UI không mặc nhiên vô hiệu mọi token |
| Lộ log/trace | Redaction, retention, access control | Token từng lộ vẫn cần thu hồi, không chỉ xóa log |

## 5. Hai trường hợp phải phân biệt: token theft và on-client misuse

### 5.1. Token theft: attacker đem credential sang môi trường khác

Attacker có **T1** (opaque Bearer token) nhưng không kiểm soát client nữa. Nếu T1 active, dành cho `orders-api` và có `orders.read`, attacker có thể gửi Bearer token tới API. Giải pháp giảm thiểu:

- Tránh credential xuất hiện trong **URI query**, log và analytics; dùng header `Authorization` qua HTTPS.
- **Scope tối thiểu**, audience theo RS, TTL ngắn phù hợp rủi ro.
- **Sender-constrained access token** (DPoP/mTLS) nếu có thể bảo vệ khóa riêng khỏi attacker.
- Revoke nhanh qua AS, RS kiểm trạng thái qua introspection/cache đúng TTL.

### 5.2. On-client misuse: attacker gửi request từ chính client đã bị điều khiển

Attacker điều khiển JavaScript hoặc một process có quyền dùng khóa không xuất được. Nó có thể **tự gọi API bằng session đã đăng nhập**, yêu cầu ký proof DPoP mới, hoặc khiến BFF thực hiện hành động. Khi đó:

- **DPoP/mTLS có thể xác minh đúng**, vì chính client đang sở hữu khóa đã bị dùng sai.
- Token có thể vẫn `active: true`, audience và scope hoàn toàn phù hợp.
- Chỉ có các biện pháp **bảo vệ client/runtime, phát hiện bất thường, xác minh giao dịch, policy dữ liệu, giới hạn tốc độ, step-up authentication**, và thu hồi/khóa khi phát hiện mới giảm rủi ro.

**Đừng hứa “bật DPoP là XSS không thể gọi API”**. DPoP giảm khả năng replay **token riêng lẻ**, không bảo đảm ý chí người dùng khi client bị thực thi mã độc.

## 6. Opaque token so với JWT khi client bị xâm nhập

| Khía cạnh | Opaque access token | JWT access token |
| --- | --- | --- |
| Client có đọc trực tiếp scope/audience từ token không? | Thường không | Có thể đọc claim trong JWT, nhưng claim chỉ đáng tin sau xác minh |
| RS xác minh hiệu lực bằng gì? | AS introspection/nguồn xác minh được bảo vệ | Chữ ký, issuer, audience, exp và profile; có thể thêm state/revocation mechanism |
| Token bị sao chép có thể bị replay không? | **Có** nếu là Bearer và còn hiệu lực | **Có** nếu là Bearer và còn hiệu lực |
| Thu hồi sớm | AS có thể đổi trạng thái và introspection trả `active:false` | Token tự xác minh không tự phản ánh revoke; cần cơ chế trạng thái/phát hành phù hợp |
| Client compromise có biến mất nhờ định dạng? | **Không** | **Không** |
| Có dùng DPoP/mTLS binding được không? | Có, metadata do AS cung cấp qua kênh tin cậy | Có, RS đối chiếu binding claim/metadata sau xác minh token |

Opaque token **không phải token đã mã hóa để chống đánh cắp**; tính opaque chỉ nói client/RS không tự diễn giải nội dung và **quyền token nằm ở phía AS**. Độ ngẫu nhiên cao chống đoán token, **không chống sao chép token đã lộ**.

**Điểm có lợi cho xử lý sự cố:** với opaque token, AS có thể từ chối thông qua introspection sau khi revoke grant/token, nhưng **cache ở RS và replication lag vẫn tạo độ trễ**. Không khẳng định thu hồi luôn có hiệu lực tuyệt đối ngay lập tức.

## 7. Khi refresh token bị lộ: rủi ro kéo dài hơn access token

**Access token** thường có TTL ngắn. **Refresh token** có thể giúp client xin access token mới tại token endpoint; nếu bị lấy, attacker có thể cố duy trì quyền truy cập ngay cả sau khi một access token hết hạn.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client hợp lệ
    participant AS as Authorization Server
    participant RS as Resource Server
    participant X as Attacker có bản sao refresh R1
    C->>AS: Xin access T1, refresh R1 theo grant
    AS-->>C: T1 + R1
    X->>AS: Thử refresh R1
    AS->>AS: Client auth / binding / rotation / grant state
    alt R1 không đủ bằng chứng hoặc đã consumed
        AS-->>X: Từ chối refresh theo policy
    else R1 vẫn hợp lệ và không bị ràng buộc đủ
        AS-->>X: Có nguy cơ cấp token mới
    end
    C->>RS: Gọi API bằng T1
    RS->>AS: Introspect khi cần
```

Theo **RFC 9700 (OAuth 2.0 Security Best Current Practice)**, refresh token cấp cho **public clients** phải được bảo vệ bằng **sender-constraining hoặc refresh-token rotation** để phát hiện/phòng replay. Các bất biến quan trọng:

1. Với rotation single-use, khi **R1 → R2 đã commit**, R1 **không được tự active lại** chỉ để sửa lỗi retry hoặc rollback.
2. Nếu R1 đã consumed bị dùng lại, AS áp dụng **reuse-detection policy**, có thể thu hồi cả token family. AS thường không thể chắc request sau là retry hợp lệ hay attacker.
3. Nếu client bị kiểm soát và attacker có **khả năng dùng key hoặc thực hiện refresh trong process**, sender constraint không tự cứu được.
4. Revoke **authorization grant/family** có thể cần thiết; chỉ revoke access token T1 mà để R2 còn hiệu lực có thể cho phép cấp T2.
5. Thu hồi client secret hoặc đăng xuất UI **không mặc nhiên** thu hồi mọi access/refresh token từng cấp; phải có policy rõ.

### Race giữa client và attacker

Nếu cả hai cùng gửi R1, AS cần giao dịch/compare-and-swap để **không cấp hai refresh successor hoạt động**. Không dùng `GET status` rồi `UPDATE` không khóa, vì race có thể làm cả hai request vượt qua kiểm tra. Với multi-region/shard, consistency của token family là yêu cầu an ninh, không chỉ tối ưu dữ liệu.

## 8. Client authentication credential bị lộ không giống access token bị lộ

Ở **confidential client**, AS có thể dùng `client_secret_basic`, `private_key_jwt` hoặc mTLS để xác thực client tại token endpoint. Nếu attacker lấy credential này:

- Attacker có thể **chứng minh danh tính client**, nhưng **không tự có mọi authorization grant** hoặc quyền truy cập dữ liệu của mọi user.
- Nếu client được dùng **Client Credentials grant**, attacker có thể xin token trong **scope/audience đã cho phép** nếu policy khác không chặn.
- Nếu chỉ đánh cắp client secret của một web app dùng Authorization Code, attacker còn cần những dữ liệu/grant hợp lệ khác theo flow; client secret **không tự biến thành access token của mọi user**.
- Nếu attacker lấy cả secret **và refresh token**, rủi ro lớn hơn vì có thể xin token mới trong ngữ cảnh grant.

**Không đặt client secret trong SPA JavaScript hoặc app mobile phát hành công khai** và gọi đó là confidential client. Public client không thể giữ shared secret khỏi người dùng hoặc attacker đọc gói ứng dụng. Authorization Code + **PKCE** (RFC 7636) là một lớp bảo vệ quan trọng, nhưng **PKCE không bảo vệ access token đang nằm trong một client đã bị kiểm soát**.

| Credential bị lộ | Quyết định ứng phó thường cần |
| --- | --- |
| Access token T1 | Revoke T1 và đánh giá access trên audience/scope của T1 |
| Refresh token R1 | Revoke family/grant theo policy; điều tra replay; có thể cần reauthorization |
| Client secret S1 | Rotate/vô hiệu S1; kiểm grant/token đã cấp trong khoảng nghi lộ |
| DPoP private key K1 | Revoke token bind K1, cấp key mới và token mới; xử lý thiết bị bị kiểm soát |
| mTLS certificate/private key | Vô hiệu credential/cert theo PKI, xử lý token bound và workload trust |
| Session cookie | Chấm dứt session liên quan, rà soát CSRF/XSS và dữ liệu đã được thao tác |

**Không đồng nhất các phạm vi thu hồi.** Thu hồi mọi token của mọi client có thể gây gián đoạn không cần thiết; thu hồi chỉ một T1 khi R1 vẫn lộ có thể **không đủ**. Phạm vi phải xuất phát từ bằng chứng về tài sản đã lộ và yêu cầu an toàn.

## 9. PoP không miễn nhiễm khi client đã compromise

**DPoP (RFC 9449)** ràng buộc access token với public key qua `cnf.jkt`. Client chứng minh possession bằng **DPoP proof JWT** ký bởi private key, có các trường như `htm`, `htu`, `iat`, `jti` và `ath` khi dùng token tại RS. RS phải đối chiếu proof với metadata từ AS và chống replay proof.

**mTLS certificate-bound token (RFC 8705)** gắn token với **thumbprint chứng chỉ client** trong `cnf["x5t#S256"]`; RS hoặc trusted ingress phải xác minh TLS client certificate trên kết nối hiện tại.

| Tình huống | DPoP/mTLS có giúp không? | Lý do |
| --- | --- | --- |
| Lộ **chỉ** T1 qua log | Thường **có** | Attacker thiếu private key/proof hợp lệ |
| Lộ T1 và DPoP private key | **Không đủ** | Attacker ký proof mới được |
| XSS trong SPA, key WebCrypto **không xuất được** | **Giảm khả năng exfil key**, nhưng không chặn hoàn toàn | Script trong origin có thể gọi chức năng ký và gửi API |
| Malware điều khiển process backend có TLS key | **Không đủ** | Workload có thể thực hiện request mTLS hợp lệ |
| Attacker có một **proof DPoP cũ** | Có thể chống reuse nếu replay defense đúng | `jti`, `iat`, nonce và hash token phải được kiểm |
| RS bỏ qua `cnf` và chỉ kiểm `active:true` | **Không** | Sender constraint bị vô hiệu |
| Token active, PoP hợp lệ nhưng scope không đủ | PoP **không giải quyết** | RS vẫn phải từ chối thao tác |

**Đừng giả định phần cứng bảo vệ khóa đồng nghĩa “mọi request đều do user chấp thuận”.** Hardware-backed key có thể giảm **khả năng trích xuất private key**, nhưng nếu phần mềm bị chiếm quyền và vẫn có quyền **yêu cầu ký**, attacker có thể lợi dụng thiết bị như một **signing oracle**. Các ứng dụng nhạy cảm cần thêm user presence/transaction confirmation khi khả thi và kiểm tra server-side.

## 10. Client compromise trong trình duyệt: XSS, dependency và session

Đối với **SPA**, những nguồn rủi ro thường gặp:

- **XSS và DOM injection** cho phép mã độc chạy cùng origin, truy cập tài nguyên mà script được quyền.
- **Dependency/package hoặc script bên thứ ba** bị xâm nhập; quảng cáo, analytics hoặc widget có quyền quá rộng.
- **Browser extension và thiết bị bị kiểm soát**, ngoài phạm vi mà CSP riêng lẻ bảo vệ hoàn toàn.
- **Token trong localStorage/sessionStorage/JS memory** có thể bị mã chạy cùng origin đọc hoặc lợi dụng; khác nhau ở persistence nhưng **không tự miễn nhiễm XSS**.
- **Token trong URL** có thể lan qua browser history, referrer, access log và analytics; RFC 9700 yêu cầu client **không dùng URI query** để truyền OAuth access token.

### 10.1. Đặt token ở đâu khi có trình duyệt?

| Mô hình | Lợi ích | Hạn chế khi browser bị compromise |
| --- | --- | --- |
| **SPA giữ token trong JavaScript memory** | Ít persistence hơn lưu lâu trong Web Storage | XSS có thể đọc/sử dụng token khi script có quyền |
| **SPA lưu token trong Web Storage** | Dễ tái dùng giữa reload | XSS có thể đọc token nếu cùng origin; persistence tăng cửa sổ bị lấy |
| **BFF giữ access/refresh token server-side** | Browser không trực tiếp nhận raw OAuth token | XSS có thể gọi BFF dưới session user; session theft và CSRF vẫn là rủi ro |
| **HttpOnly/Secure/SameSite session cookie tới BFF** | Giảm việc JS đọc cookie trực tiếp | Cookie vẫn có thể được browser tự gửi; cần CSRF defense, authorization và XSS mitigation |
| **DPoP key không xuất được trong browser** | Giảm exfiltration private key qua API chuẩn | Mã chạy cùng origin vẫn có thể yêu cầu ký proof trong phiên |

**BFF (Backend for Frontend)** là một cách giảm **OAuth token exposure trên browser** nhưng không phải “tường an toàn tuyệt đối”. BFF cần bảo vệ server-side token vault/session, cookie flags, CSRF token hoặc cơ chế chống CSRF tương đương, origin control, đăng xuất, authorization nghiệp vụ và chống request giả mạo.

### 10.2. Phòng thủ nhiều lớp cho SPA/BFF

1. **Giảm khả năng XSS:** output encoding, input sanitization theo ngữ cảnh, tránh HTML injection, CSP nghiêm ngặt, Trusted Types khi phù hợp.
2. **Kiểm soát script bên thứ ba:** giảm dependency, khóa/kiểm phiên bản, đánh giá supply chain, SRI khi phù hợp.
3. **Không đưa token vào URL hoặc telemetry**, không bật HTTP debug dump chứa Authorization header.
4. **Giữ OAuth client type đúng:** public client dùng Authorization Code + PKCE; không nhúng client secret.
5. **Giới hạn grant/scope/audience**, nhất là token đọc dữ liệu nhạy cảm hoặc thực hiện mutation.
6. **Bảo vệ BFF session** với cookie flags, anti-CSRF, session rotation, logout và policy theo route.
7. **Kiểm soát hành động nhạy cảm** bằng step-up/user confirmation hoặc transaction authorization server-side.

## 11. Native/mobile client: app package không phải bí mật

Ứng dụng mobile phân phối tới người dùng là **public client** trừ khi có kiến trúc xác thực confidential được chứng minh riêng. Attacker có thể:

- Phân tích app package và lấy các chuỗi **hard-code**.
- Quan sát app runtime trên thiết bị bị root/jailbreak hoặc có công cụ instrumentation.
- Lấy dữ liệu từ backup không được bảo vệ.
- Kiểm soát IPC/deep link, WebView hoặc redirect handling khi app triển khai sai.
- Gọi dịch vụ keystore để ký proof nếu chiếm quyền thực thi process thích hợp.

**Các lớp giảm thiểu:**

| Mục tiêu | Cách thực hiện | Giới hạn |
| --- | --- | --- |
| Không lộ refresh token lâu dài | OS-protected credential storage/keystore, backup exclusion khi cần | Thiết bị bị compromise vẫn có thể đọc/sử dụng ở một số mức quyền |
| Không nhúng client secret | Dùng public client + PKCE | PKCE không bảo vệ refresh token sau khi cấp |
| Hạn chế token replay ngoài thiết bị | DPoP/mTLS nếu phù hợp, key bảo vệ trong keystore | Malware có thể yêu cầu key ký nếu điều khiển app |
| Đảm bảo OAuth callback đúng app | Redirect URI chính xác, claimed HTTPS/app links, state và PKCE | Cần kiểm tra platform/version, không tin deep link tùy ý |
| Giảm quyền | Scope/audience hẹp, TTL và refresh policy | Không thay server-side authorization |
| Khôi phục sau mất thiết bị | Revoke session/refresh family, device inventory | Độ trễ cache/revocation vẫn phải tính |

**Device attestation, app integrity hay jailbreak/root detection chỉ là tín hiệu rủi ro và lớp phòng thủ bổ sung**, không phải bằng chứng tuyệt đối thiết bị đang sạch. Phải xác minh attestation **server-side**, bảo vệ nonce/challenge, có chính sách cho thiết bị không hỗ trợ và không bỏ qua việc kiểm quyền API.

## 12. Confidential backend/BFF client: xâm nhập workload và secrets

Một backend có `client_secret_basic`, mTLS hoặc `private_key_jwt` thường được coi là **confidential client** vì hạ tầng có thể quản lý credential. Tuy nhiên, nếu workload bị xâm nhập:

- Attacker có thể đọc **environment variables, secret mounts hoặc cấu hình runtime** nếu quyền process cho phép.
- Attacker có thể **gọi secret manager/KMS/HSM** bằng workload identity hợp lệ, dù khóa riêng không được export.
- Attacker có thể dùng **refresh token hoặc client credentials grant** để xin token mới đúng scope/audience.
- Attacker có thể điều khiển **outbound API calls** và thay input nghiệp vụ, không cần xuất token ra ngoài.
- Attacker có thể tác động telemetry, log và hành vi retry để che dấu vết hoặc tạo load bất thường.

Các lớp phòng thủ nên được thiết kế **trước** sự cố:

1. **Workload identity riêng** cho từng dịch vụ/môi trường, không chia chung client secret toàn tổ chức.
2. **Least privilege** ở secret manager, KMS, container, CI/CD, IAM và mạng, tránh để một runtime đọc credential của dịch vụ khác.
3. **Grant/scope/audience giới hạn**: client `inventory-worker` không thể xin token mọi tenant/API chỉ vì xác thực thành công.
4. **Short-lived workload credentials**, rotation có kiểm soát, credential binding khi hỗ trợ, chính sách truy cập service-to-service.
5. **Egress restrictions, audit và anomaly detection** cho token endpoint, introspection và API nhạy cảm.
6. **Immutable deployment, dependency scanning, supply-chain controls**, runtime isolation, giảm quyền host/root.
7. **Không nhầm mTLS giữa service và mTLS token binding**: RS phải đối chiếu `cnf` với chứng chỉ thực tế.

Một service có thể được cấp token `orders.read` cho chính ứng dụng (Client Credentials) mà **không đại diện cho user**. Nếu attacker lấy credential đó, hệ thống cần giới hạn **client permissions** và data access riêng; không dựa vào user session vốn không tồn tại trong grant này.

## 13. Nguy cơ lây lan qua microservice và token forwarding

Sau khi client bị kiểm soát, attacker có thể lợi dụng **chuỗi dịch vụ** nếu backend chuyển tiếp nguyên access token tới API khác:

```text
Compromised client --> orders-api: Bearer T-orders (aud=orders-api)
orders-api          --> billing-api: Bearer T-orders  # Sai audience
```

**Token audience hẹp** làm giảm khả năng sử dụng lại credential ở `billing-api`. Tuy nhiên, nếu cả hai RS chỉ kiểm `active:true` và bỏ qua audience, lỗi cấu hình sẽ biến token của A thành credential trên B.

Nếu `orders-api` cần gọi `billing-api`, nên dùng **token dành đúng audience B**, service credential phù hợp hoặc **Token Exchange (RFC 8693)** có chính sách delegation/actor được AS cho phép. Không mặc định “service A tin cậy nên token client gửi tới A được chuyển tiếp cho B”.

Ngay cả khi token được bind DPoP, service muốn chuyển token qua boundary cần thiết kế **ai sở hữu khóa ký proof, ai đang đại diện cho user/client và AS có cấp quyền cho delegation không**. **Không cho service A tự thay claim `aud` hoặc scope** bằng dữ liệu header rồi coi đó là token mới.

## 14. AS và RS phải giả định client có thể gửi dữ liệu giả

Một client compromise có thể tự do kiểm soát phần lớn HTTP request mà nó gửi. Vì vậy các dữ liệu sau **không có thẩm quyền xác thực** chỉ vì xuất hiện trong request:

- `X-User-ID`, `X-Tenant-ID`, `X-Role` hoặc `scope` do client tự khai.
- `X-Audience` và `resource` ở request API, nếu dùng để thay thế audience AS đã cấp.
- `X-Forwarded-Client-Cert` hoặc certificate text do client tự gửi nhằm mạo danh mTLS.
- `Host` hoặc `X-Forwarded-Host` dùng làm expected audience/DPoP `htu` mà không qua trusted proxy config.
- `client_id` do request tự khai khi không được AS/RS xác minh.
- `device_id`, IP, User-Agent hoặc attestation claim chưa được xác thực.

RS phải:

1. Lấy bearer token từ **một nguồn được phép**, thường `Authorization: Bearer` trên HTTPS, không chấp nhận query `access_token` theo RFC 9700.
2. Với opaque token, dùng **introspection có xác thực và được phân quyền** hoặc cache đã xác minh còn TTL.
3. Xác nhận `active: true`, expected audience **từ cấu hình RS**, scope đã cấp và trạng thái hạn/revoke theo hợp đồng.
4. Nếu token là sender-constrained, bắt buộc proof DPoP/mTLS **tại request hiện tại**.
5. Thực hiện **object-level authorization** theo subject/client/tenant và operation server-side.
6. Không tin rằng client đã kiểm tra quyền ở frontend.

**Điểm giới hạn:** khi attacker điều khiển client và có token/proof thực sự hợp lệ, RS có thể không phân biệt đó là hành vi xấu chỉ từ OAuth. Cần kiểm soát **nghiệp vụ** ngoài token validation.

## 15. Introspection giúp gì và không giúp gì sau client compromise?

Với opaque token, RS thường gọi:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-cua-resource-server>
Content-Type: application/x-www-form-urlencoded

token=opq_demo_TOrders&token_type_hint=access_token
```

Đây là request **RS → AS**; AS phải xác thực caller và không công bố metadata token cho bên không được phép.

AS có thể trả:

```json
{
  "active": true,
  "client_id": "inventory-worker",
  "aud": "orders-api",
  "scope": "orders.read",
  "exp": 1999999999
}
```

Nếu T-orders đã bị revoke:

```json
{"active": false}
```

Theo **RFC 7662**, `active` là thuộc tính cốt lõi; `aud`, `scope`, `exp`, `cnf` và các metadata khác phụ thuộc AS/profile/hợp đồng. **HTTP 200 của introspection không chứng minh token hợp lệ**. RS phải có đủ bằng chứng để thực thi policy đã công bố, nếu thiếu thì từ chối.

**Introspection không phát hiện “attacker đang cầm token” chỉ từ trạng thái token**. Khi token active, đúng audience, scope và không có sender constraint, AS có thể coi token hợp lệ bất kể bên trình đã lấy bằng cách nào. Muốn phát hiện client compromise cần **risk signals, giám sát sử dụng, binding, session/grant policy và khả năng revoke** ngoài phản hồi `active`.

## 16. Caching, revocation và độ trễ sau khi phát hiện xâm nhập

Thu hồi token ở AS không đồng nghĩa mọi request lập tức bị từ chối tại RS, vì có thể tồn tại:

- Cache introspection `active: true` tại gateway/RS.
- Cache token/grant state bên trong AS.
- Replication lag của token store và revocation denylist.
- Một RS ở region khác không nhận được invalidation event.
- Các request đã bắt đầu hoặc nghiệp vụ đã commit trước lúc revoke.

```mermaid
sequenceDiagram
    autonumber
    participant X as Attacker dùng T1
    participant RS as orders-api
    participant AS as Authorization Server
    participant SOC as Security operator
    X->>RS: Bearer T1 trước khi bị phát hiện
    RS->>AS: Introspect T1
    AS-->>RS: active=true
    Note over RS: Cache metadata có TTL
    SOC->>AS: Revoke T1 / refresh family / grant theo phạm vi
    AS->>AS: Commit trạng thái revoked
    X->>RS: Thử dùng lại T1
    Note over RS: Có thể còn cache active trước revoke
    RS-->>X: Quyết định theo TTL/policy còn hạn
    Note over RS: Cache hết hạn hoặc invalidation thành công
    X->>RS: Thử lại T1
    RS->>AS: Introspect lại
    AS-->>RS: active=false
    RS-->>X: 401 invalid_token
```

**Độ trễ thu hồi** cần được định nghĩa bằng một **SLO rõ ràng**: từ lúc AS commit revoke đến khi những RS thuộc phạm vi **không còn chấp nhận credential đó**. TTL cache 5–20 giây trong ví dụ thiết kế **không phải chuẩn chung**; hệ thống tài chính hoặc dữ liệu nhạy cảm có thể yêu cầu cơ chế online/invalidations ngắn hơn.

**Không biến timeout thành `active:true`**. Nếu AS unavailable và không có cache hợp lệ còn TTL, RS **không cấp quyền**; có thể trả lỗi phụ thuộc như `503`. Một lỗi shard/replica cũng **không được diễn giải thành token chưa bị thu hồi**.

### Khi client đang bị kiểm soát và còn refresh token

Thu hồi **T1** nhưng để **refresh family F** còn hoạt động có thể dẫn đến T2 được phát sau khi T1 bị revoke. Khi đã biết attacker có thể dùng refresh token, cần xét **revoke family/grant** và chặn issuance từ grant đó. Nếu attacker còn kiểm soát phiên hoặc có thể đăng nhập lại, phải xử lý **nguyên nhân client compromise**, không chỉ phát credential mới vào chính môi trường đã bị kiểm soát.

## 17. Biện pháp phòng thủ nhiều lớp theo giai đoạn

| Giai đoạn | Kiểm soát phòng ngừa | Giá trị khi client bị chiếm |
| --- | --- | --- |
| **Trước cấp token** | Public/confidential client đúng loại; PKCE; redirect exact-match; client auth | Hạn chế code/token substitution và lộ shared secret |
| **Khi cấp token** | Grant policy, scope/audience hẹp, TTL, refresh policy, PoP | Giảm quyền và thời gian token bị lạm dụng |
| **Khi lưu ở client** | BFF/token vault, keystore/secret manager, non-exportable key | Giảm khả năng lấy raw token/secret, không ngăn mọi on-client misuse |
| **Khi gọi RS** | HTTPS, audience/scope, introspection, PoP, object authorization | Từ chối credential không phù hợp và hành động vượt quyền |
| **Khi phát hiện bất thường** | Audit, device/session signals, anomaly detection, risk-based checks | Rút ngắn thời gian phát hiện |
| **Khi ứng phó** | Token/grant/family revoke, key rotation, session termination, deployment repair | Ngừng duy trì quyền và loại bỏ điểm xâm nhập |
| **Sau sự cố** | Review blast radius, log scrubbing, incident report, regression tests | Giảm tái diễn và xác nhận biện pháp có hiệu quả |

**Không có một biện pháp đơn độc thay thế toàn bộ bảng.** Chuyển token khỏi localStorage giúp giảm một nguy cơ nhưng không sửa XSS; DPoP giúp chống replay token riêng lẻ nhưng không sửa malware; introspection giúp thu hồi nhưng không thay kiểm authorization nghiệp vụ.

### Nguyên tắc blast-radius reduction

- Token **audience riêng theo RS**, không phát token chung cho mọi API khi không cần.
- Scope **tối thiểu theo operation**; tên scope không thay quyền theo tenant/record.
- **Token TTL ngắn** khi phù hợp, nhưng cân bằng với tải token endpoint và availability.
- **Client identity/credential riêng** cho mỗi workload và môi trường.
- Grant/refresh family có khả năng **revoke chính xác theo user, client, device hoặc session**.
- Có đường **force reauthentication và step-up** cho giao dịch nhạy cảm.
- Bảo vệ **log/trace/analytics** như một ranh giới dữ liệu, không coi chúng an toàn chỉ vì nằm “trong công ty”.

## 18. Phát hiện client compromise: tín hiệu và cách tránh kết luận vội

Những tín hiệu sau là **dấu hiệu rủi ro**, không phải kết luận chắc chắn:

| Tín hiệu | Điều có thể gợi ý | Lưu ý false positive/giới hạn |
| --- | --- | --- |
| Refresh token đã consumed bị dùng lại | Replay hoặc client gửi request trùng | Mất response/race legitimate cũng có thể gây reuse |
| Cùng bearer token dùng từ nguồn lạ | Token bị sao chép | NAT, roaming, proxy và thay IP gây nhiễu |
| DPoP `jti` reuse hoặc `ath` mismatch | Replay proof hoặc bug client | Clock/retry/distributed cache có thể gây lỗi |
| Token `aud` cho API A gửi tới B | Token forwarding sai hoặc client misuse | Lỗi cấu hình SDK có thể không phải tấn công |
| Scope/route nhạy cảm tăng đột ngột | Mã độc đang gọi API | Có thể là thay đổi nghiệp vụ hợp lệ |
| Client Credentials token issuance bùng nổ | Credential client bị lạm dụng hoặc retry storm | Phụ thuộc AS lỗi có thể làm tăng retry |
| Một user có nhiều session/thiết bị lạ | Account/session compromise | User có thể đổi thiết bị/chuyển mạng |
| Dữ liệu xuất qua API với tốc độ cao | Exfiltration hoặc job hợp lệ | Cần đối chiếu actor, workload, lịch hoạt động |
| Client secret cũ vẫn được dùng sau rotation | Client chưa cập nhật hoặc có credential cũ bị dùng trái phép | Cần mốc cutover chính xác |

Nên kết hợp **nhiều tín hiệu**: issuer, client ID được xác thực, grant/session/family ID nội bộ, audience/scope, route, thời gian, loại lỗi và correlation ID. **Không dùng một địa chỉ IP hoặc User-Agent làm bằng chứng duy nhất**.

### Mẫu audit event an toàn

```json
{
  "event_type": "oauth.suspicious_client_activity",
  "timestamp": "2026-12-05T09:35:00Z",
  "client_id": "inventory-worker",
  "signal": "refresh_token_reuse_detected",
  "grant_ref": "grant-ref-demo-38",
  "family_ref": "family-ref-demo-12",
  "source_category": "unexpected_workload",
  "correlation_id": "req-demo-511",
  "triage_state": "under_review"
}
```

Không ghi `access_token`, `refresh_token`, `client_secret`, Authorization header, DPoP JWT, private key hoặc lookup HMAC như **raw value** trong audit. Các định danh nội bộ phải được phân quyền và có retention phù hợp. Metric labels cần cardinality thấp; **không gắn token fingerprint hoặc user ID** làm nhãn metric.

## 19. Runbook ứng phó khi nghi ngờ client compromise

Một kế hoạch ứng phó phải đủ rõ để vận hành khi chưa biết attacker có **chỉ token** hay **toàn quyền client**:

### Bước 1 — Xác định độ tin cậy và phạm vi

Xác định loại client (SPA/mobile/BFF/backend), issuer, client ID, user/grant/session, thiết bị/workload, token family, scope/audience, thời điểm nghi lộ, các API đã gọi. Dùng **correlation ID và định danh đã bảo vệ**, không sao chép bearer secret vào ticket hoặc chat.

### Bước 2 — Khoanh vùng điểm xâm nhập

- Với SPA: ngừng phát script/dependency độc hại, điều tra XSS và các origin bị ảnh hưởng.
- Với mobile: đánh giá app/package/runtime, device session, key store và phiên bị chiếm.
- Với backend: cô lập workload, thu hồi identity/secret, kiểm soát egress và triển khai image sạch.
- Với BFF: kiểm session cookie, backend token vault, CSRF và request đã phát sinh.

Nếu còn để attacker điều khiển client, chỉ **phát token mới** có thể cấp lại quyền cho đúng môi trường đang bị xâm nhập.

### Bước 3 — Thu hồi đúng credential và grant

1. Revoke **access token** nghi lộ qua cơ chế AS tương ứng.
2. Nếu refresh token/token family bị ảnh hưởng, **revoke family/grant** và chặn refresh/token exchange.
3. Nếu client secret/mTLS/DPoP key bị lộ, **rotate/vô hiệu credential**, cấp key/cert mới chỉ sau khi khôi phục client.
4. Nếu account/session bị chiếm, chấm dứt session và yêu cầu xác thực lại theo policy.
5. Không **hồi sinh** refresh token đã consumed hoặc token đã revoked khi rollback deployment.

**RFC 7009** định nghĩa revocation endpoint để **OAuth client** yêu cầu AS thu hồi token. **User-initiated grant revocation** qua trang quản lý ứng dụng là một luồng quản trị khác do sản phẩm thiết kế, phải xác thực user và kiểm ownership. Không coi logout tại frontend là tự động revoke mọi OAuth token.

### Bước 4 — Xác nhận thực thi revocation tại RS

Kiểm tra introspection `active:false` cho token test/định danh thích hợp, cache invalidation, RS cache TTL, replication lag và các route gateway/backend. **Không dùng token production bị lộ để “thử lại” trong kênh không được kiểm soát**; sử dụng quy trình điều tra cho phép.

### Bước 5 — Xem xét dữ liệu đã bị dùng

Rà soát hoạt động trên từng RS: đọc dữ liệu, export, thay đổi quyền, tạo token mới, giao dịch đã commit. Revoke credential không đảo ngược nghiệp vụ; cần **compensating action**, khách hàng/thông báo và quy trình pháp lý/vận hành theo bối cảnh.

### Bước 6 — Khôi phục có kiểm soát

Chỉ cấp token/secret/key mới khi đã xác định **client sạch hoặc môi trường thay thế đáng tin**. Đo tỷ lệ từ chối/refresh lỗi, lưu audit quyết định và cập nhật runbook, test, quyền của client. Không bật lại credential cũ bị compromise để giảm outage.

## 20. Tình huống xuyên suốt: SPA bị chèn JavaScript độc hại

Giả sử `sales-portal` là một **SPA public client**, dùng Authorization Code + PKCE, được cấp opaque access token T1 với `aud=orders-api`, `scope=orders.read`, TTL 15 phút và refresh token R1 theo chính sách AS.

| Mốc giả định | Diễn biến | Ý nghĩa bảo mật |
| --- | --- | --- |
| **10:00** | User đăng nhập và chấp thuận `orders.read` | AS cấp token đúng grant/audience/scope |
| **10:01** | Một dependency frontend bị chèn script | Code độc hại chạy trong ngữ cảnh SPA |
| **10:02** | Script đọc T1 từ JS-accessible storage hoặc gọi API bằng session | Có thể token theft **hoặc** on-client misuse |
| **10:03** | Script gửi `GET /orders` với T1 | RS có thể thấy token hợp lệ nếu chưa revoke và đúng quyền |
| **10:04** | Nếu R1 cũng lộ, attacker thử refresh | Rotation/sender constraint/reuse detection quyết định khả năng duy trì |
| **10:05** | Hệ thống phát hiện request/refresh bất thường | Cần đánh giá nhiều tín hiệu, không chỉ IP |
| **10:06** | Đội ứng phó chặn script độc hại, thu hồi token/family/grant liên quan | Không chỉ xóa localStorage rồi coi đã xử lý |
| **10:07** | RS vẫn có thể còn introspection cache active trước revoke | Độ trễ cần nằm trong SLO, cache phải hết hạn/invalidate |
| **10:08 trở đi** | User đăng nhập lại trên client đã được sửa | AS cấp grant/token mới nếu chính sách cho phép |

### Nếu chuyển SPA sang BFF thì sao?

Raw OAuth token có thể được giữ server-side và **không trực tiếp lộ cho script**. Đây là **giảm một nhánh tấn công**, nhưng script độc hại vẫn có thể **gửi request tới BFF trong phiên người dùng**. Cần sửa XSS, bảo vệ BFF session, giới hạn quyền, CSRF defenses và kiểm soát giao dịch nhạy cảm.

### Nếu dùng DPoP thì sao?

Nếu script chỉ sao chép T1 sang máy khác **mà không có khóa K1**, DPoP có thể chặn token replay ngoài client. Nhưng nếu script vẫn chạy cùng origin và được phép dùng WebCrypto key K1 để ký proof mới, nó có thể gửi yêu cầu **thỏa PoP**. Do đó **không khẳng định DPoP thay thế XSS prevention**.

## 21. Mã giả phòng thủ tại RS: không tin client tự khai

Mã Python dưới đây là **pseudocode** minh họa quyết định authorization của RS. Các hàm xác minh HTTP, introspection và PoP phải được triển khai bằng thư viện và hạ tầng bảo mật phù hợp; **không dùng đoạn này như middleware production**.

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class Decision:
    allowed: bool
    reason: str


def authorize_opaque_api_request(request, *, expected_audience):
    # Bearer hoặc DPoP token được lấy từ một nguồn header đã cho phép.
    credential = parse_single_supported_access_token(request)
    if credential is None:
        return Decision(False, "missing_or_malformed_token")

    # Adapter gọi AS được xác thực; có thể dùng cache còn TTL
    # theo issuer, audience/caller và policy revocation.
    metadata = verified_introspection(credential.raw_token)
    if not isinstance(metadata, dict):
        return Decision(False, "verification_unavailable")
    if metadata.get("active") is not True:
        return Decision(False, "invalid_token")

    # expected_audience phải đến từ cấu hình RS, không từ Host/header client.
    if not exact_audience_match(metadata.get("aud"), expected_audience):
        return Decision(False, "wrong_audience")

    # Token sender-constrained phải có cnf/proof hợp lệ trên REQUEST HIỆN TẠI.
    if not sender_binding_policy_satisfied(request, credential, metadata):
        return Decision(False, "invalid_sender_proof")

    if not required_scope_and_object_policy_allow(request, metadata):
        return Decision(False, "insufficient_permission")

    return Decision(True, "allowed")
```

Để triển khai đầy đủ cần thêm kiểm **issuer, `exp`/time policy, grant/client/subject, sender key, token type, multiple Authorization headers, TLS, DPoP `ath/htm/htu/jti/iat`, mTLS cert, nonce, cache integrity và lỗi phụ thuộc**. Chức năng `sender_binding_policy_satisfied` không được tự cho phép nếu `cnf` thiếu khi endpoint yêu cầu PoP. Client compromise vẫn có thể khiến request **đúng toàn bộ điều kiện OAuth**, nên RS còn cần rate limit, transaction policy và anomaly controls.

## 22. Phân loại lỗi HTTP và trạng thái khi ứng phó

| Tình huống | Phân loại | Phản hồi RS/AS thường gặp |
| --- | --- | --- |
| Không có Bearer credential | Thiếu xác thực API | `401` Bearer challenge |
| Opaque token đã revoked/expired | `active:false` từ AS | `401 invalid_token` |
| Token active nhưng sai audience | Không dành cho RS | Thường `401 invalid_token` |
| Token active nhưng thiếu scope | Thiếu quyền thao tác | `403 insufficient_scope` |
| Token đúng scope nhưng user/client không có quyền trên record | Object-level authorization | `403` hoặc `404` theo policy |
| Sender-constrained token không có proof hợp lệ | Không chứng minh PoP | Từ chối theo scheme/DPoP/mTLS policy |
| AS introspection không sẵn sàng, không cache còn hạn | Chưa xác minh được token | Không cấp quyền, có thể `503` |
| Client refresh bằng R1 consumed/revoked | Grant/token không hợp lệ | Thường `invalid_grant` tại token endpoint |
| Client authentication credential bị vô hiệu | Không xác thực được client | `invalid_client` tại token endpoint |
| User đã thu hồi grant, client vẫn xin token | Grant không còn được phép | AS từ chối theo policy, không cấp lại token cũ |

Ví dụ RS từ chối access token bị thu hồi:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

Ví dụ token hợp lệ nhưng thiếu quyền:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.write"
```

**Không trả chi tiết “token đến từ thiết bị bị hack” hay “user X vừa bị thu hồi” cho caller công khai**. Các chi tiết xử lý sự cố thuộc audit bị phân quyền. Không log raw token hoặc access-token hash như metric label.

## 23. Ma trận kiểm thử threat model client compromise

| Kiểm thử | Kết quả kỳ vọng |
| --- | --- |
| Token opaque Bearer T1 bị sao chép khi chưa revoke | Threat model nhận diện **khả năng replay** nếu scope/audience/quyền cho phép |
| Token T1 bị revoke và AS trả `active:false` | RS từ chối |
| RS cache `active:true` trước revoke | Độ trễ thu hồi bị giới hạn theo TTL/invalidation SLO |
| AS introspection timeout, cache hết hạn | RS không fail-open |
| Access token bị lộ nhưng private DPoP key không bị lộ | Attacker không thể chỉ dùng T1 để vượt proof |
| XSS điều khiển app có thể dùng private DPoP key không xuất được | Threat model không giả định PoP chặn mọi request |
| Token DPoP được gửi như Bearer không proof | RS từ chối, không downgrade |
| DPoP proof ký bằng khóa khác `cnf.jkt` | RS từ chối |
| Proof cũ có `jti` đã dùng | RS từ chối replay |
| mTLS token gửi mà không có TLS client cert đã xác minh | RS từ chối |
| Client tự giả header `X-Client-Cert` | Trusted gateway loại bỏ/ghi đè, backend không tin |
| SPA có hard-coded `client_secret` | Kiểm thử phát hiện thiết kế public/confidential sai |
| Authorization Code flow thiếu PKCE khi policy yêu cầu | AS từ chối flow/token exchange |
| Redirect URI bị thay đổi ngoài danh sách đăng ký | AS từ chối; không gửi code/token tới redirect sai |
| Client được cấp `orders.read` thử `orders.write` | RS từ chối thiếu scope |
| Token `aud=orders-api` gọi `billing-api` | RS từ chối sai audience |
| Token scope/audience đúng nhưng record tenant khác | RS từ chối object-level authorization |
| Client gửi `X-Role: admin` | RS không coi đó là quyền được xác thực |
| Refresh R1 bị sử dụng hai lần đồng thời | AS kiểm race, xử lý reuse; không tạo hai successor active |
| R1 bị lộ, chỉ revoke T1 | Test chứng minh cần xử lý family/grant theo threat model |
| Attacker có secret của Client Credentials client | AS chỉ có thể cấp scope/audience cho phép; alert khi bất thường |
| Backend workload bị điều khiển nhưng secret không xuất được | Threat model xét khả năng gọi KMS/HSM ký, không chỉ exfil |
| BFF token không lộ cho JS nhưng XSS còn hoạt động | Request qua session vẫn cần authorization/step-up và XSS mitigation |
| Client gửi token qua `?access_token=...` | Policy cấm query token; log và gateway không lộ credential |
| Dependency frontend bị compromise rồi được sửa | Session/grant/token đã ảnh hưởng phải được xử lý, không chỉ redeploy |
| User revoke grant, client vẫn còn refresh | AS chặn issuance từ grant revoked |
| Giao dịch đã commit trước revoke | Quy trình phản ứng nghiệp vụ/compensation tách khỏi token revocation |
| AS replica stale sau revoke | Không chấp nhận token vượt SLO; có cơ chế consistency |
| Restore snapshot chứa token active trước revoke | Replay/reconcile revoke trước khi mở introspection |
| Audit/log/trace/metric | Không chứa access/refresh token, private key, client secret hoặc Authorization header |
| Key compromise và rotate K1 → K2 | Token K1 bị ảnh hưởng xử lý theo policy, không rebind tùy tiện |
| Hai request POST với proof DPoP mới nhưng cùng tác động | Server kiểm business idempotency riêng |

**Không cần thực hiện các cuộc tấn công thực trên production** để xác minh các nguyên tắc. Dùng môi trường thử nghiệm được phê duyệt, token giả, client test và kiểm thử có phạm vi an toàn qua AS, RS, gateway, cache và audit.

## 24. Checklist thiết kế và câu hỏi tự kiểm tra

**Checklist threat model:**

- Phân biệt **token theft**, **refresh token exposure**, **client secret/key exposure**, **session hijack** và **on-client misuse**; không gộp tất cả vào một mức rủi ro.
- Xác định **loại client**: public SPA/mobile hay confidential BFF/backend, loại grant và cách lưu credential.
- Xác định **tài sản, boundary, attacker capabilities, entry point, impact, detection và recovery** cho từng loại client.
- AS kiểm **client auth (nếu cần), PKCE, grant, scope, audience, TTL, refresh policy và token binding** khi issuance.
- Opaque token vẫn là **bearer secret khi dùng scheme Bearer**; không coi khó đọc payload là chống replay.
- RS xác minh token qua **introspection có xác thực**, kiểm `active`, audience, scope, hạn, revoke và authorization đối tượng.
- Khi dùng DPoP/mTLS, RS phải kiểm proof/certificate **mỗi request** và đối chiếu `cnf` từ nguồn AS; không downgrade khi lỗi.
- **Public client không có shared secret đáng tin cậy** được nhúng; BFF giữ token server-side khi phù hợp nhưng session và CSRF vẫn phải bảo vệ.
- Thực hiện **XSS/supply-chain protection** cho SPA, OS keystore/secure storage cho mobile, least-privilege workload/secret manager cho backend.
- Phân biệt **key không xuất được** với **key không thể bị client bị chiếm dụng sử dụng**; PoP không chứng minh ý chí user.
- **Refresh token rotation hoặc sender constraint** theo chính sách/RFC 9700, có reuse detection, atomicity và khả năng revoke family/grant.
- Token chỉ có **scope và audience cần thiết**, phân quyền dữ liệu server-side và transaction idempotency cho thao tác quan trọng.
- Có **monitoring/risk signals** nhưng không kết luận từ một IP/UA duy nhất; audit không ghi raw credential.
- Thiết lập **SLO revocation** gồm AS/RS cache, replica, invalidation và failover; không fail-open khi introspection lỗi.
- Runbook có **containment, revoke đúng phạm vi, key rotation, session termination, xác minh RS, điều tra dữ liệu và client recovery**.
- Kiểm thử **xuyên tầng** các trường hợp token lộ, client bị điều khiển, key compromise, refresh reuse, cache stale, sai audience/scope, BFF/XSS và lỗi AS.

### Câu hỏi tự kiểm tra

1. Tại sao một opaque access token còn `active:true` có thể bị attacker sử dụng sau khi client bị compromise?
2. “Chỉ token bị đánh cắp” và “attacker đang chạy mã trong client” khác nhau thế nào với DPoP?
3. Nếu browser có non-extractable WebCrypto key, tại sao XSS vẫn có thể gọi API?
4. Khi refresh token R1 bị lấy, vì sao chỉ revoke access token T1 thường chưa đủ?
5. Vì sao client secret của public SPA không có ý nghĩa như secret của confidential backend?
6. BFF giảm rủi ro nào và **không giải quyết** rủi ro nào khi browser bị XSS?
7. Client đã có token `aud=orders-api` và `scope=orders.read` có được truy cập `billing-api` không?
8. Theo RFC 7662, `active:true` có nghĩa user đã chấp thuận request nghiệp vụ hiện tại không?
9. Khi AS outage và cache RS hết TTL, vì sao không thể cho phép request dựa vào token có format hợp lệ?
10. Nếu attestation báo thiết bị hợp lệ nhưng attacker điều khiển process đang đăng nhập, cần những biện pháp bổ sung nào?
11. Tại sao revoke token không tự hoàn tác dữ liệu đã được xuất hoặc một giao dịch đã commit?
12. Nên đo hiệu lực revocation từ lúc AS ghi trạng thái hay từ lúc RS cuối cùng chấp nhận token?

**Ghi nhớ:** **client compromise** có thể là **rò rỉ credential** hoặc **attacker sử dụng chính client bị điều khiển**; hai trường hợp đòi hỏi lớp phòng thủ khác nhau. Với opaque token, AS quyết định và lưu trạng thái; RS dùng introspection, kiểm audience/scope/hạn và phân quyền đối tượng. **PoP, TTL và refresh rotation chỉ giảm một số đường lạm dụng**, không chứng minh client đang sạch hoặc hành động thật sự do user mong muốn. Một kiến trúc an toàn phải **giảm phạm vi quyền, bảo vệ client và khóa, phát hiện bất thường, thu hồi đúng grant/token family, kiểm soát cache và có quy trình phục hồi thiết bị/workload**.

**Tài liệu chuẩn tham khảo:**

- **RFC 6749** — *The OAuth 2.0 Authorization Framework*: https://www.rfc-editor.org/rfc/rfc6749.html
- **RFC 6750** — *The OAuth 2.0 Authorization Framework: Bearer Token Usage*: https://www.rfc-editor.org/rfc/rfc6750.html
- **RFC 7009** — *OAuth 2.0 Token Revocation*: https://www.rfc-editor.org/rfc/rfc7009.html
- **RFC 7636** — *Proof Key for Code Exchange (PKCE)*: https://www.rfc-editor.org/rfc/rfc7636.html
- **RFC 7662** — *OAuth 2.0 Token Introspection*: https://www.rfc-editor.org/rfc/rfc7662.html
- **RFC 8252** — *OAuth 2.0 for Native Apps*: https://www.rfc-editor.org/rfc/rfc8252.html
- **RFC 8693** — *OAuth 2.0 Token Exchange*: https://www.rfc-editor.org/rfc/rfc8693.html
- **RFC 8705** — *OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens*: https://www.rfc-editor.org/rfc/rfc8705.html
- **RFC 9449** — *OAuth 2.0 Demonstrating Proof of Possession (DPoP)*: https://www.rfc-editor.org/rfc/rfc9449.html
- **RFC 9700** — *Best Current Practice for OAuth 2.0 Security*: https://www.rfc-editor.org/rfc/rfc9700.html
