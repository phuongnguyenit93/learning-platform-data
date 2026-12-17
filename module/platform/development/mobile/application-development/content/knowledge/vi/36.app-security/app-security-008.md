# Thiết lập kết nối an toàn và đánh giá certificate pinning theo nhu cầu

## 1. Bảo mật đường truyền không bắt đầu bằng certificate pinning

Một ứng dụng di động đăng nhập, tải dữ liệu người dùng và đồng bộ bản nháp qua API cần bảo đảm thông tin không bị đọc hoặc sửa trái phép trên mạng. **HTTPS/TLS với xác minh chứng chỉ và tên máy chủ đúng** là lớp bảo vệ mặc định; **certificate pinning** là một ràng buộc bổ sung, chỉ thích hợp khi mô hình đe dọa và năng lực vận hành thực sự cần.

Nếu nhóm bật pinning chỉ để “an toàn hơn” mà chưa chuẩn bị khóa dự phòng, một lần thay chứng chỉ/khóa, chuyển CDN hoặc thay nhà cung cấp CA có thể khiến **mọi bản ứng dụng cũ không còn truy cập server được**. Ngược lại, bỏ xác minh certificate để “sửa lỗi mạng” sẽ phá lớp tin cậy cốt lõi, tạo điều kiện cho kẻ ở giữa đọc token và chỉnh nội dung.

Bài thuộc chương **Bảo mật ứng dụng** trong học phần **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng native Android/iOS, quản lý vòng đời, quyền truy cập, lưu trữ offline/tác vụ nền và quyết định giải pháp đa nền tảng. **SPECIAL_NOTE rỗng** nên không bổ sung giả định học thuật từ bên ngoài; các fixture trong bài là dữ liệu tổng hợp phục vụ riêng bài này.

Chúng ta sử dụng ứng dụng **FieldNotes giả định**, có API đồng bộ ghi chú và upload ảnh, để học cách thiết lập cấu hình an toàn, chọn có/không pin và chuẩn bị xoay khóa. **Mọi tên miền kết thúc bằng .example và mọi hash viết hoa trong bài đều là placeholder**, không phải chứng chỉ hay khóa đang hoạt động.

### 1.1. Năng lực người học sau bài này

1. Mô tả được chuỗi **DNS → TLS handshake → chứng chỉ máy chủ → hostname/trust evaluation → HTTP request** và phân biệt mã hóa với xác minh danh tính.
2. Triển khai policy **HTTPS, cleartext disabled, Android Network Security Config, iOS App Transport Security (ATS)** cho đúng domain.
3. Giải thích **leaf certificate, CA/intermediate, trust store, SubjectPublicKeyInfo (SPKI), public-key pin và certificate DER pin**.
4. Đánh giá **khi nào pinning giảm rủi ro** và khi nào nó gây outage lớn hơn lợi ích.
5. Viết cấu hình **Android pin-set với primary/backup** và **iOS NSPinnedDomains** có nguyên tắc trust + domain scope.
6. Chỉ ra rủi ro **manual TrustManager, URLSessionDelegate bỏ qua trust, debug CA, WebView, redirect, CDN và SDK ngoài**.
7. Thiết kế **rotation/recovery plan**, kiểm trường hợp old/new keys và đo ảnh hưởng tới client không cập nhật.
8. Chạy ma trận kiểm chứng **cert hợp lệ/sai hostname/hết hạn/CA giả/MITM/pin mismatch/network offline** bằng môi trường được phép.
9. Phân biệt **TLS failure, pin mismatch, unauthorized, timeout, offline**, thiết kế UX không lộ dữ liệu và không retry vô hạn.
10. Hoàn thành thực hành có phép tính, tình huống độc lập, đáp án và checklist phát hành.

## 2. HTTPS/TLS bảo vệ điều gì, và không bảo vệ điều gì?

~~~mermaid
sequenceDiagram
    participant App as Mobile App
    participant DNS as DNS / resolver
    participant Net as Mạng trung gian
    participant API as api.fieldnotes.example
    App->>DNS: Resolve API hostname
    DNS-->>App: IP address
    App->>Net: TLS ClientHello to hostname
    Net->>API: Forward encrypted handshake
    API-->>App: Certificate chain + TLS key agreement
    Note over App: Validate chain, hostname, time, policies
    Note over App: Optional extra SPKI pin check
    App->>API: Encrypted HTTPS request
    API-->>App: Encrypted HTTP response
~~~

TLS bảo vệ **tính bí mật và toàn vẹn của dữ liệu trên đường truyền** và giúp client xác thực server theo hệ thống CA/trust anchors. **TLS không tự chứng minh server nghiệp vụ đã phân quyền đúng, token không bị lộ trong log, ứng dụng không bị sửa trên thiết bị, hoặc backend không bị xâm nhập.**

### 2.1. Các lớp tin cậy

| Lớp | Mục tiêu | Khi hỏng |
|---|---|---|
| HTTPS-only | Không gửi API data qua HTTP cleartext | Token/nội dung có thể bị nghe lén/sửa. |
| Chứng chỉ X.509 hợp lệ | Chứng minh danh tính qua chain tới trusted CA | App không biết đang kết nối ai. |
| Hostname verification | Certificate hợp lệ cho **đúng tên miền đang gọi** | Chứng chỉ của host khác có thể bị lợi dụng. |
| TLS version/cipher policy | Tránh cấu hình mã hóa lỗi thời hoặc không đạt yêu cầu | Giảm mức bảo vệ dù URL là https. |
| Optional pinning | Thu hẹp bộ khóa/cert chấp nhận cho host | Nếu chọn sai pin có thể chặn server thật. |
| Auth + authorization | Quy định user nào xem/sửa dữ liệu gì | TLS vẫn chuyển được yêu cầu truy cập trái phép. |
| Secure session/storage | Bảo vệ token, khóa và bản nháp trên thiết bị | Mất token ở local logs/cache dù TLS đúng. |

### 2.2. Bốn thông điệp cần nhớ

- **HTTPS không đồng nghĩa mọi cert đều được phép.** Hệ thống phải đánh giá chữ ký, chuỗi tin cậy, thời hạn, tên host và chính sách bảo mật.
- **Chứng chỉ tự ký không được tin cậy mặc định** chỉ vì do đội backend tự cấp. Nếu có private PKI, phải thiết kế trust-anchor policy được phê duyệt.
- **Pinning bổ sung chứ không thay xác minh CA/hostname.** Đúng pin nhưng certificate expired hoặc tên host sai vẫn phải từ chối.
- **Ứng dụng bị chiếm quyền trên máy đã root/jailbreak hoặc bị sửa binary** có thể bị can thiệp vào logic TLS/pinning. Pinning không phải biện pháp chống sửa ứng dụng tuyệt đối.

### 2.3. HTTP status không phải lỗi TLS

HTTP **401/403/429/500** chỉ xuất hiện khi kết nối đủ điều kiện nhận phản hồi HTTP từ một server; TLS handshake/validation failure có thể xảy ra **trước khi có HTTP response**. Đừng coi TLS failure là HTTP 401 rồi tự refresh token, hoặc coi HTTP 500 là pinning mismatch.

## 3. Chứng chỉ, khóa công khai, CA và SPKI

Một server thường gửi **leaf certificate** và các chứng chỉ trung gian để client xây dựng chuỗi tới **trust anchor**. Các thành phần thường gặp:

| Thuật ngữ | Ý nghĩa | Liên quan pinning |
|---|---|---|
| **Leaf/server certificate** | Gắn danh tính DNS với public key; thời hạn, SAN, Key Usage | Có thể pin leaf SPKI hoặc cert DER. |
| **Intermediate CA** | CA cấp certificate cho leaf | Pin rộng hơn leaf key, phụ thuộc CA có thể thay. |
| **Root/trust anchor** | Khóa CA nền tảng tin cậy theo chính sách | Pin root quá rộng thường giảm giá trị giới hạn danh tính. |
| **Public key** | Khóa công khai dùng trong chứng thực/chữ ký | Không phải bí mật; pin là hash của dữ liệu khóa. |
| **Private key** | Bí mật của server/CA, phải được bảo vệ | Không bao giờ nhúng khóa riêng server vào app. |
| **SPKI** | Cấu trúc ASN.1 DER chứa public-key algorithm và key bits của cert | Android/iOS built-in pinning dùng SHA-256 trên DER-encoded SPKI. |
| **Certificate DER** | Toàn bộ certificate mã hóa nhị phân | Khác SPKI; thay cert với cùng key có thể đổi DER. |

### 3.1. Ba hash hoàn toàn khác nhau

~~~text
Hash của toàn bộ cert DER
    = SHA256(der_encoded_X509_certificate)

Hash SPKI của cert
    = Base64(SHA256(der_encoded_subjectPublicKeyInfo))

Hash của raw public key bytes
    = SHA256(raw_key_representation)

=> Ba kết quả thường KHÁC NHAU.
~~~

**Không dùng SHA-256 của tệp PEM text hoặc của raw key export rồi paste vào trường SPKI pin.** Định dạng Android **pin digest="SHA-256"** và iOS **SPKI-SHA256-BASE64** yêu cầu đúng **DER SPKI**, không phải base64 của một fingerprint hex hoặc của toàn cert.

### 3.2. Pin leaf SPKI hay intermediate SPKI?

**Leaf SPKI** thường hạn chế chặt nhất vào khóa chủ sở hữu dịch vụ, nhưng xoay public key cần dự phòng. **Intermediate CA SPKI** có thể bền hơn qua đổi leaf keys nhưng chấp nhận **mọi leaf hợp lệ dưới CA đó** nếu nó khớp chính sách, nên phạm vi tin cậy rộng hơn. Chọn theo **threat model, nhà cung cấp cert, kiểm soát server và khả năng xoay CA**.

### 3.3. Cert expiration và key rotation là hai việc khác nhau

Gia hạn/reissue **certificate dùng lại public key** có thể không đổi SPKI pin, nhưng có rủi ro nếu private key cũ bị lộ. Xoay **private/public key pair** sẽ làm SPKI digest đổi. **Không duy trì khóa đã nghi bị lộ chỉ để giữ pin cho client cũ**; cần quy trình thu hồi/khôi phục được phê duyệt.

## 4. Mô hình đe dọa: pinning bảo vệ phần nào?

Khi app dùng platform trust store, một CA mà thiết bị tin tưởng có thể ký certificate cho domain; pinning thu hẹp danh tính server về một tập khóa được app phê duyệt. Điều này có thể giảm rủi ro **CA issue sai, CA bị xâm phạm, một số MITM dùng CA được tin cậy**, nhưng không bảo vệ mọi tình huống.

| Tác nhân / tình huống | HTTPS + trust chuẩn | Pinning tăng ích lợi? | Điều vẫn cần |
|---|---|---|---|
| Wi-Fi công cộng sửa traffic | Thường ngăn bởi TLS/hostname | Có thêm defense-in-depth | Không chấp nhận bad cert. |
| DNS đưa app tới IP giả | TLS vẫn từ chối certificate không đúng | Có thể tăng rào cản CA giả | Hostname verify/SNI đúng. |
| Kẻ có cert hợp lệ do CA cấp nhầm | Platform trust có thể chấp nhận | **Có** nếu key không nằm trong pins | CT/incident handling/server hardening. |
| MDM/proxy doanh nghiệp chèn CA tin cậy | TLS có thể tin CA do admin cấu hình | Có thể chặn proxy | Policy enterprise/accessibility, vận hành. |
| Backend bị compromise | TLS vẫn vào server thật | **Không** nếu server có key hợp lệ | Backend authorization, audit, secrets. |
| Ứng dụng bị patch/re-sign | Trust code có thể bị thay | Không đủ chống tampering | Integrity signals + backend controls. |
| Token lộ từ logging/clipboard | TLS không giúp | **Không** | Secure storage, redaction, session controls. |
| Phishing domain giống tên | Hostname check tên domain khác đúng cert của nó | Pin chỉ áp cho domain được cấu hình | Endpoint allowlist/deeplink review. |
| Server key bị lộ | Attacker có thể trình cert/key tương ứng | **Không** nếu đúng pinned key | Rotation/revocation/emergency plan. |

### 4.1. Một câu hỏi quan trọng trước khi bật

**Dữ liệu/transaction nào cần bảo vệ khỏi CA trust-chain compromise và nhóm có điều khiển trọn vòng đời khóa máy chủ không?** Nếu ứng dụng là ghi chú cá nhân với HTTPS, auth/owner checks, local encryption và backend hardening đã tốt, pinning chỉ có ý nghĩa khi **rủi ro bổ sung được lượng hóa** và **recovery plan thực sự tồn tại**. Tránh đẩy ra một thay đổi có thể làm mọi phiên bản cũ mất kết nối chỉ để “đạt checklist”.

### 4.2. Không đồng nhất pinning với mTLS

**mTLS** xác thực cả client lẫn server bằng certificates, thích hợp một số môi trường doanh nghiệp; private client key cần được bảo vệ trên thiết bị. **Server certificate/public-key pinning** là client hạn chế danh tính server nó chấp nhận. Hai cơ chế có mục tiêu khác nhau và có thể kết hợp, nhưng một client cert cố định nhúng trong app có thể bị trích xuất.

## 5. Fixture FieldNotes: endpoint, dữ liệu và quyết định

| Endpoint giả định | Dữ liệu | Ai kiểm soát | Mức độ nhạy cảm |
|---|---|---|---|
| **api.fieldnotes.example** | Đăng nhập/session, danh sách và đồng bộ ghi chú | Team FieldNotes/CA được lựa chọn | **Cao** |
| **uploads.fieldnotes.example** | Tệp đính kèm đã được user cho phép | Storage provider/CDN | **Cao** |
| **assets.fieldnotes.example** | Icon và ảnh công khai không cá nhân hóa | CDN bên thứ ba | **Thấp** |
| **telemetry.fieldnotes.example** | Metrics đã giảm dữ liệu nhận dạng | Provider telemetry | **Trung bình** |
| **login.idp.example** | OAuth/OIDC redirects | Nhà cung cấp danh tính độc lập | **Cao nhưng team không xoay được khóa** |

**Toàn bộ domain .example là giả định, không định tuyến đến server thật.** Mỗi domain có **TLS/ownership/CA key rotation** riêng; không gộp nhiều service vào một tập pin chỉ vì cùng nằm trong ứng dụng.

### 5.1. Chính sách mặc định đề xuất cho fixture

1. **Bắt buộc HTTPS/trust và hostname verification** với tất cả lưu lượng có dữ liệu người dùng.
2. **Không cho phép cleartext** trong Android release và không mở global ATS exception trên iOS.
3. **Chưa pin** CDN public assets, telemetry và IdP độc lập nếu chưa có hợp đồng rotation/ownership.
4. **Đánh giá có điều kiện** pinning cho **api.fieldnotes.example** vì team có thể quản lý key/backup/old-client support.
5. Với uploads CDN, ưu tiên HTTPS và **signed upload URL hạn ngắn, quyền chặt, host allowlist**; nếu muốn pin phải có khả năng phối hợp key/CA rotation với provider.
6. Mọi lỗi TLS/pinning phải **fail closed** cho dữ liệu nhạy cảm, nhưng app offline-first vẫn có thể cho **tác vụ local an toàn** nếu auth/local owner policy cho phép.

### 5.2. Tiêu chí đánh giá

**Security benefit** (giảm tập CA có thể đánh lừa client), **availability risk** (khóa sai khiến mất service), **operational maturity** (backup key, old-client support, rollout, monitor), **vendor control** và **user impact**. Không chọn pinning chỉ vì API gửi dữ liệu nhạy cảm; HTTPS, trust validation, session/auth là nền tảng bắt buộc ngay cả khi không pin.

## 6. Biên giới truyền dữ liệu an toàn trên ứng dụng di động

Một ứng dụng có thể dùng **URLSession/OkHttp, SDK analytics, ảnh CDN, WebView, WebSocket, gRPC, raw sockets hoặc native library**. Nếu chỉ đặt pin ở một HTTP client mà SDK khác đi qua network stack riêng, policy có thể **không bao phủ** những endpoint nghĩ là được bảo vệ.

~~~mermaid
flowchart TD
    APP["FieldNotes mobile"] --> API["API client: notes/session"]
    APP --> UP["Upload client"]
    APP --> WEB["WebView / OAuth SDK"]
    APP --> SDK["Third-party telemetry SDK"]
    API --> TLS["Platform TLS + hostname validation"]
    UP --> TLS
    WEB --> OWN["Independent WebView/SDK security policy"]
    SDK --> OWN
    TLS --> PIN{"Pin domain API?"}
    PIN -- "Risk review approved" --> YES["Additional SPKI pins + backup/rotation"]
    PIN -- "Not justified" --> NO["Default validated TLS"]
    YES --> HOST["api.fieldnotes.example"]
    NO --> HOST
~~~

### 6.1. Kiểm cả request sau redirect

HTTP redirect có thể đưa API client tới một hostname khác. Kiểm **redirect allowlist, credential forwarding, TLS của destination và pin scope**. Không forward Authorization token sang domain lạ chỉ vì server phản hồi Location; một URL đã được mã hóa HTTPS không bảo đảm việc chuyển tiếp token đúng audience.

### 6.2. Đừng cố pin mọi host ngoài kiểm soát

IdP/OAuth endpoints thường có **chính sách key/CA riêng**. Nếu app pin SPKI của IdP không có backup/contract, một lần IdP đổi cert có thể cản đăng nhập toàn bộ người dùng. Pinning cần **một quyết định riêng cho từng hostname/client**, không phải checkbox toàn cục.

### 6.3. Cleartext có thể lọt qua stack không dùng default APIs

Android NSC và iOS ATS tác động tới **network stacks hỗ trợ chính sách đó**; một native socket/library custom có thể cần TLS/validation riêng. Trong security review, kiểm **HTTP library, native modules, SDKs, WebView và embedded browsers** ở phạm vi thực, không chỉ một manifest/plist.

## 7. Điều kiện tối thiểu trước khi viết pin

| Kiểm soát | Trạng thái yêu cầu | Lý do |
|---|---|---|
| DNS host rõ ràng và HTTPS-only | Bắt buộc | Không gửi token/notes qua cleartext. |
| TLS version và cipher hiện đại | Theo platform/server policy | Tránh downgrade/thuật toán lỗi thời. |
| Valid trust chain, hostname/SAN, certificate time | Bắt buộc | Chặn server giả, cert expired/wrong-host. |
| Redirect allowlist và token audience | Bắt buộc | Không lộ Authorization khi host đổi. |
| Pin scope theo domain/stack | Nếu chọn pin | Tránh pin nhầm CDN/IdP, missing stacks. |
| Hai keys hoạt động được trong rotation plan | Nếu chọn pin | Không brick toàn bộ client khi xoay cert. |
| Fail-closed + lỗi dễ chẩn đoán | Bắt buộc | Không tự bypass trust khi gặp mạng lỗi. |
| Test trên release variant/device | Bắt buộc | Debug overrides không phản ánh production. |
| Emergency response/rollback với client cũ | Nếu chọn pin | App update không phải tức thời. |

**Khi chưa đáp ứng các dòng bắt buộc, không thêm pinning để đánh lạc hướng lỗi nền tảng.** Sửa HTTPS/trust/hostname, endpoint và secure storage trước.

## 8. Android: nền tảng HTTPS và Network Security Configuration

Android hỗ trợ **Network Security Configuration (NSC)** từ Android 7.0 (API 24), cho phép khai báo **cleartext policy, trust anchors, domain-scoped rules, pin-set và debug-overrides**. Với phần lớn Android network APIs tuân thủ platform trust configuration, đây là cách dễ review hơn một custom TrustManager.

### 8.1. Manifest liên kết cấu hình

~~~xml
<!-- AndroidManifest.xml - minh họa phần tử application -->
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <uses-permission android:name="android.permission.INTERNET"/>
    <application
        android:usesCleartextTraffic="false"
        android:networkSecurityConfig="@xml/network_security_config"
        android:label="FieldNotes">
        <!-- Activities/services của ứng dụng -->
    </application>
</manifest>
~~~

**Lưu ý:** đây là **manifest rút gọn**, không phải manifest hoàn chỉnh để build app. Cần chọn đúng policy ở tất cả build variants/flavors và lưu ý **android:usesCleartextTraffic** được hỗ trợ từ API 23, còn **NSC** dùng từ API 24. Trên các phiên bản hỗ trợ NSC, khi cấu hình này hiện diện, cơ chế ưu tiên NSC có thể quyết định cleartext policy; **không tin chỉ một attribute nếu cấu hình khác cho phép HTTP**.

### 8.2. NSC cơ sở không có pin

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<network-security-config>
    <base-config cleartextTrafficPermitted="false">
        <trust-anchors>
            <certificates src="system"/>
        </trust-anchors>
    </base-config>
</network-security-config>
~~~

Đây là policy mẫu cho app chỉ dùng CA hệ thống. Trong sản phẩm thực, cần xem **enterprise MDM, user-added CAs, private PKI, Android version, SDK network stack** và khả năng tương thích. **Không tự thêm src="user"** chỉ để giải quyết proxy test; điều đó mở rộng tin cậy của release build tới CA do người dùng thêm và có thể thay đổi threat model.

### 8.3. API level và target SDK ảnh hưởng mặc định

Với các target Android mới, cleartext và **user-installed CA** có default restrictions khác ứng dụng target rất cũ. Một app sử dụng NSC nên **khai báo rõ điều cần thiết** và kiểm trên device/API versions nằm trong phạm vi hỗ trợ, không suy behavior từ một máy Android Studio. Android documentation còn thay đổi với công nghệ mới như ECH/CT, nhưng không lấy một tính năng ở API mới làm yêu cầu mặc định cho OS cũ.

### 8.4. Điều không nên làm

**Không** viết custom TrustManager mà mọi certificate đều được accept, **không** override HostnameVerifier trả true cho mọi host, **không** biến cleartextTrafficPermitted="true" thành global workaround cho server lỗi. Các kỹ thuật này có thể biến mạng công cộng thành kênh lấy token.

## 9. Android: pin-set khai báo với primary và backup SPKI

Khi team quyết định **pin cho api.fieldnotes.example**, có thể khai báo một domain-config riêng. Android NSC yêu cầu **Base64(SHA-256(DER SPKI))** của public keys trong chain. Các pin trong **pin-set** được hiểu theo logic **OR**: chuỗi đã hợp lệ về TLS phải chứa **ít nhất một** pinned public key.

### 9.1. Mẫu NSC có pin (cần thay placeholders trước khi build)

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<network-security-config>
    <base-config cleartextTrafficPermitted="false">
        <trust-anchors>
            <certificates src="system"/>
        </trust-anchors>
    </base-config>

    <domain-config cleartextTrafficPermitted="false">
        <domain includeSubdomains="false">api.fieldnotes.example</domain>
        <pin-set expiration="2028-06-30">
            <!-- SHA-256 DER SPKI Base64 của public key đang dùng -->
            <pin digest="SHA-256">REPLACE_WITH_REAL_PRIMARY_SPKI_HASH</pin>
            <!-- Public key dự phòng do team thực sự kiểm soát -->
            <pin digest="SHA-256">REPLACE_WITH_REAL_BACKUP_SPKI_HASH</pin>
        </pin-set>
    </domain-config>
</network-security-config>
~~~

**Đây là bản minh họa, CHƯA HỢP LỆ để phát hành**: các chuỗi REPLACE_... không phải Base64 digest hợp lệ, tên miền là ví dụ. Bản release bắt buộc có **pins được kiểm chứng từ public keys do team sở hữu và cấu hình server đã được kiểm**, expiry/rotation policy được duyệt và kiểm thử trên build phát hành. Không copy-paste mẫu rồi giả định mạng sẽ tự hoạt động.

### 9.2. Expiration không phải backup key

**expiration="2028-06-30"** trong ví dụ là một **ngày policy giả định**, không phải hạn cert. Khi pin-set đã hết hạn theo hệ thống, Android **không còn thực hiện pinning cho pin-set đó**; TLS trust/hostname vẫn cần được kiểm. Đây là **availability escape hatch** có đánh đổi: app cũ có thể kết nối sau kỳ pin nhưng **lớp bảo vệ CA-misissuance bổ sung bị loại bỏ**. Không được báo rằng pinning vẫn bảo vệ vĩnh viễn.

### 9.3. includeSubdomains có thể tạo phạm vi ngoài ý định

**includeSubdomains="false"** chỉ nhắm hostname đã khai báo, không tự pin **uploads.fieldnotes.example, telemetry.fieldnotes.example** hay domain con của api. Nếu bật true cho **fieldnotes.example**, có thể vô tình pin cả CDN/IdP con mà mình không kiểm soát. Cần inventory đầy đủ trước khi broaden policy.

### 9.4. Khóa dự phòng phải tồn tại dưới dạng public key thật

Một chuỗi ngẫu nhiên 32-byte Base64 **không phải backup khả dụng** nếu không có **private key tương ứng được bảo vệ và kế hoạch cấp chứng chỉ TLS hợp lệ**. Team phải giữ backup key trong key-management system, chuẩn bị khả năng đưa cert của key đó lên server khi rotation; **không bao giờ đặt private backup key trong APK**.

## 10. Tạo và kiểm SPKI hash từ certificate đã được xác thực

Có thể dùng **OpenSSL** với một **tệp certificate PEM do đội PKI cung cấp qua kênh đáng tin cậy**. Đây là lệnh minh họa dành cho môi trường của chủ server; bài không thực thi trên bất kỳ host nào.

~~~bash
# server-leaf.pem: chứng chỉ public do đội PKI đã xác thực.
# Lấy DER SubjectPublicKeyInfo, SHA-256 rồi Base64:
openssl x509 -in server-leaf.pem -pubkey -noout |
  openssl pkey -pubin -pubout -outform DER |
  openssl dgst -sha256 -binary |
  openssl base64 -A
~~~

**Điều cần kiểm:** dữ liệu tạo hash là **DER SPKI**, không phải toàn certificate DER, PEM text hoặc raw key bytes. Lệnh trong shell sử dụng pipeline; cần **kiểm exit status của từng bước** trong script production, xác minh OpenSSL version/algorithm, lưu output với certificate identity và test sample đối chiếu.

### 10.1. Không lấy pin qua mạng chưa tin cậy một cách mù quáng

Nếu dùng **openssl s_client** lấy certificate từ chính mạng đang bị kẻ tấn công chặn, bạn có thể vô tình **pin public key của kẻ MITM**. Lấy certificate/key từ **PKI internal inventory/managed deployment** và đối chiếu SAN/chain/fingerprint qua kênh tin cậy trước khi phát hành. Phân biệt **public key data** với **private key**; không xuất private key từ server để “lấy hash”.

### 10.2. Kiểm thêm backup certificate

Thực hiện phép tính tương tự với certificate/public key dự phòng, lưu trong manifest bảo mật nội bộ **hash, key ID, owner, ngày tạo, nơi lưu private key, trạng thái deploy, ngày rotate dự kiến**. Đảm bảo test server có thể trình một **chain TLS hợp lệ** chứa backup SPKI; một pin “backup” chưa từng được thử nghiệm không đáng tin.

### 10.3. Khác biệt certificate DER pin với SPKI

~~~text
Cert-A1: key A, issuer CA-X, expiry 2027-01
Cert-A2: key A, issuer CA-Y, expiry 2027-04

SHA256(cert DER A1) != SHA256(cert DER A2) [thường]
SPKI-SHA256(A1) == SPKI-SHA256(A2) [nếu cùng key A]
~~~

Vì vậy SPKI pin thường chịu được **certificate reissue với cùng key**, còn pin toàn cert chặt và dễ gây outage khi renew. **Không nên giữ key yếu/bị lộ chỉ để ổn định SPKI.**

## 11. Android OkHttp CertificatePinner: chọn một chủ sở hữu policy

Nếu app dùng OkHttp cho networking và cần pin tại **HTTP client layer**, thư viện có **CertificatePinner**. OkHttp pin **SHA-256 của SPKI public key** sau khi thực hiện TLS/hostname verification; nó **không biến một server có cert sai thành hợp lệ**. Theo mô tả thư viện, nếu host không có rule, CertificatePinner không kiểm pins cho host đó.

~~~kotlin
import okhttp3.CertificatePinner
import okhttp3.OkHttpClient

fun buildFieldNotesApiClient(
    primaryPin: String,
    backupPin: String
): OkHttpClient {
    // Inputs có dạng "sha256/<base64-of-SHA256-DER-SPKI>".
    // Chỉ truyền pins đã được đội PKI xác thực.
    val pinner = CertificatePinner.Builder()
        .add("api.fieldnotes.example", primaryPin, backupPin)
        .build()

    return OkHttpClient.Builder()
        .certificatePinner(pinner)
        .followRedirects(false)
        .build()
}
~~~

**Mẫu code cần dependency OkHttp/version thích hợp**, các pin thực và target host production. **followRedirects(false)** chỉ là policy minh họa cho API nhạy cảm; production có thể cần flow redirect được kiểm soát nếu host đổi. Chạy cùng lúc **NSC pin và OkHttp CertificatePinner** cho cùng host có thể gây **hai chủ sở hữu khác nhau và khó xoay khóa**; hãy lập quyết định sử dụng **platform NSC hoặc client-level pinning** (và bảo đảm coverage) thay vì tự chồng chính sách không có kế hoạch.

### 11.1. Không dùng CertificatePinner làm TrustManager

CertificatePinner không thay thế **X.509 trust chain/hostname check**; để mặc định OkHttp/TLS handle chúng. **Không dùng TrustAll/NoopHostnameVerifier** rồi hy vọng pinning tự bảo vệ mọi thứ: đó là cấu hình nguy hiểm và dễ bị sai behavior, nhất là ở endpoint không pin.

### 11.2. OkHttp rule theo host

Pin cho **api.fieldnotes.example** không tự pin **uploads.fieldnotes.example**. Nếu request dùng một **custom URL/redirect** thì cần host allowlist và rule tương ứng. SDK network stack khác không dùng OkHttpClient này cũng không chịu CertificatePinner của nó.

### 11.3. Khi native code dùng OpenSSL/BoringSSL riêng

Android **Network Security Configuration** không nhất thiết áp lên **native code tùy biến** với trust manager riêng. Phải kiểm SDK/native transport thực sự dùng hệ thống nào, certificate validation được bật không, và cách test các endpoints đó. **Đừng đánh dấu toàn bộ app pinned chỉ vì một XML tồn tại**.

## 12. Android debug-overrides: hỗ trợ kiểm thử mà không lộ ra release

Debug HTTPS interception có thể cần một **CA test riêng** trên emulator. NSC có **debug-overrides**, chỉ áp khi **android:debuggable=true**; trust anchors thêm trong debug-overrides có thể khiến **pin verification bị bỏ qua cho chains đi qua debug CA**. Đây là hành vi được tài liệu Android mô tả, không phải “pinning tự nhiên luôn chống được MITM khi debug”.

~~~xml
<?xml version="1.0" encoding="utf-8"?>
<network-security-config>
    <base-config cleartextTrafficPermitted="false">
        <trust-anchors>
            <certificates src="system"/>
        </trust-anchors>
    </base-config>
    <debug-overrides>
        <trust-anchors>
            <!-- Chỉ trong biến thể debug/internal test -->
            <certificates src="@raw/test_debug_ca"/>
        </trust-anchors>
    </debug-overrides>
</network-security-config>
~~~

**Mẫu cần file test_debug_ca có thật mới build được**, không có trong tài liệu này. Tên cấu hình chỉ minh họa; **không ship debug CA, debug-overrides trust rộng hoặc debuggable=true trong release**. Test security bắt buộc chạy **release-like non-debuggable variant** để xác minh invalid cert/pin thật sự bị chặn, vì các chứng cứ từ debug proxy có thể cho kết quả ngược.

### 12.1. overridePins và debug behavior

Khi anchor nằm trong **debug-overrides**, Android có thể bỏ qua pinning nếu cert chain được ký bởi debug CA; ngoài ra **certificates overridePins** là lựa chọn có thể làm bỏ qua pins ở trust anchors. Review XML inheritance/flags kỹ. Không cấu hình **overridePins=true** trong production chỉ để thiết bị doanh nghiệp kết nối được, trừ khi đã được đánh giá như một thay đổi security policy có chủ đích.

### 12.2. Negative test không được nhầm debug với release

Nếu kiểm MITM trên debug build có CA test được tin, kết nối **có thể thành công** là dự kiến của debug config, **không phải bằng chứng release pinning thất bại**. Tạo **một test release-like** trên thiết bị lab có proxy CA hoặc server controlled chain mismatch, kiểm expected failure và giữ build ID/policy artifact.

## 13. iOS: App Transport Security là nền tảng

**ATS** áp yêu cầu bảo vệ mạng cho **URL Loading System (URLSession)**. Các ứng dụng dùng SDK hiện đại thường có ATS **mặc định bật**; ATS yêu cầu TLS và server certificate phù hợp. **Không thêm NSAllowsArbitraryLoads=true toàn cục** để sửa lỗi API server chưa đáp ứng: nó giảm bảo vệ và có thể yêu cầu giải trình trong App Store review.

### 13.1. URLSession mặc định không cần custom trust delegate

~~~swift
import Foundation

struct NotesAPI {
    let session: URLSession = .shared

    func fetchList() async throws -> Data {
        let url = URL(
            string: "https://api.fieldnotes.example/v1/notes"
        )!
        let (data, response) = try await session.data(from: url)
        guard let http = response as? HTTPURLResponse,
              (200...299).contains(http.statusCode)
        else {
            throw URLError(.badServerResponse)
        }
        return data
    }
}
~~~

**Đây là client tối giản để minh họa HTTPS**, không có session bearer token, retry, typed error hoặc chính sách redirect/upload. **URLSession tự thực hiện server trust validation** trong đường đi mặc định; với ATS và trust store đúng, đa số ứng dụng **không cần tự viết SecTrustEvaluateWithError** nếu không có yêu cầu enterprise/pinning riêng.

### 13.2. ATS exception chỉ theo nhu cầu tối thiểu

Nếu server đặc biệt cần ngoại lệ, lựa chọn tốt nhất là **sửa TLS server**. Nếu không thể và business requirement đã được phê duyệt, dùng **domain-specific exception giới hạn**, có threat/risk record, ngày hết hạn workaround và đánh giá App Store. Không dùng ngoại lệ toàn cục cho một máy staging có cert self-signed.

### 13.3. ATS không áp cho mọi native networking stack

Apple ghi rõ ATS của URL Loading System không bao trùm mọi **low-level network interfaces** như custom Network/CFNetwork stack. Với SDK riêng hoặc transport thấp tầng, team phải đảm bảo TLS/hostname/trust evaluation theo API tương ứng. **Một ATS plist không đảm bảo mọi kết nối của app đều an toàn** nếu mạng còn đi qua đường khác.

## 14. iOS: NSPinnedDomains của ATS, không nhất thiết viết URLSessionDelegate

Apple có **NSPinnedDomains** trong **NSAppTransportSecurity**. Mỗi domain có thể khai báo danh sách **NSPinnedLeafIdentities** hoặc **NSPinnedCAIdentities** với các giá trị **SPKI-SHA256-BASE64**; đây là cách pin **declarative** cho các kết nối nằm trong phạm vi ATS/URL Loading System.

### 14.1. Info.plist với leaf pins chủ động và dự phòng

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN"
 "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>NSAppTransportSecurity</key>
    <dict>
        <key>NSPinnedDomains</key>
        <dict>
            <key>api.fieldnotes.example</key>
            <dict>
                <key>NSIncludesSubdomains</key>
                <false/>
                <key>NSPinnedLeafIdentities</key>
                <array>
                    <dict>
                        <key>SPKI-SHA256-BASE64</key>
                        <string>REPLACE_WITH_REAL_PRIMARY_SPKI_HASH</string>
                    </dict>
                    <dict>
                        <key>SPKI-SHA256-BASE64</key>
                        <string>REPLACE_WITH_REAL_BACKUP_SPKI_HASH</string>
                    </dict>
                </array>
            </dict>
        </dict>
    </dict>
</dict>
</plist>
~~~

**Đây là trích đoạn minh họa chứ không phải Info.plist production đầy đủ.** Các hash REPLACE_... không hợp lệ, tên miền .example không có server. Hãy giữ các keys khác của plist thật, tạo public-key hash từ nguồn đáng tin cậy và kiểm trên device/supported iOS version. Apple cung cấp [NSPinnedDomains](https://developer.apple.com/documentation/bundleresources/information-property-list/nsapptransportsecurity/nspinneddomains), [NSPinnedLeafIdentities](https://developer.apple.com/documentation/bundleresources/information-property-list/nspinnedleafidentities) và [NSPinnedCAIdentities](https://developer.apple.com/documentation/bundleresources/information-property-list/nspinnedcaidentities).

### 14.2. Danh sách leaf và CA không có cùng ý nghĩa

| Cấu hình | Quy tắc phù hợp | Tradeoff |
|---|---|---|
| Chỉ **NSPinnedLeafIdentities** | Leaf server SPKI phải khớp một giá trị trong leaf list | Kiểm soát chặt host, rotation leaf key cần backup. |
| Chỉ **NSPinnedCAIdentities** | CA/intermediate SPKI trong chain phải khớp một giá trị CA list | Ít nhạy với leaf rotation, nhưng phạm vi CA rộng hơn. |
| Cả **leaf + CA** | **Phải khớp trong cả hai loại**, không phải OR giữa hai danh sách | Chặt hơn, tăng nguy cơ outage khi CA đổi. |
| Không khai báo NSPinnedDomains | ATS trust và hostname/TLS policies vẫn hoạt động | Không có lớp identity pin bổ sung. |

Trong **mỗi mảng**, có thể đặt **nhiều giá trị thay thế** để hỗ trợ xoay khóa. Nhưng nếu thêm **CA list và leaf list đồng thời**, đừng kỳ vọng một key khớp một trong hai là đủ. Apple mô tả đây là **hai yêu cầu bắt buộc cùng lúc** nếu cả hai được cấu hình.

### 14.3. Pin không biến self-signed cert thành trust anchor

Ngay cả khi một SPKI có trong pin list, ATS **vẫn đánh giá suitability của certificate/CA** theo platform policy. Một certificate không được tin cậy hoặc sai hostname không tự hợp lệ chỉ vì hash nằm trong plist. Muốn làm việc với private PKI phải có **trust policy được phê duyệt**; đừng thử bypass bằng pin.

### 14.4. Không thêm NSAllowsArbitraryLoads để “hỗ trợ pin”

Pinning là **tăng** yêu cầu đối với TLS, không phải lý do tắt ATS. Cấu hình đúng thường **không cần NSAllowsArbitraryLoads**. Apple cảnh báo ngoại lệ ATS có thể phải giải trình với App Store và tốt nhất nên sửa server. Đặt global exception có thể làm một số host khác dùng HTTP mà dev không nhận ra.

## 15. iOS: khi nào mới cần custom server-trust handler?

**URLSession** mặc định đã xử lý server trust; **ATS NSPinnedDomains** thường đơn giản hơn việc tự viết URLSessionDelegate để extract SPKI. Custom handler chỉ đáng cân nhắc khi có yêu cầu thật sự vượt phạm vi ATS, ví dụ một cấu hình enterprise/private PKI được review và kiểm theo Security framework.

### 15.1. Mẫu delegate giữ default handling (không tự bypass)

~~~swift
import Foundation

final class DefaultTrustDelegate: NSObject, URLSessionDelegate {
    func urlSession(
        _ session: URLSession,
        didReceive challenge: URLAuthenticationChallenge,
        completionHandler: @escaping (
            URLSession.AuthChallengeDisposition,
            URLCredential?
        ) -> Void
    ) {
        // Không tạo credential cho một trust chưa xác minh.
        // Để hệ thống/ATS thực hiện server trust evaluation.
        completionHandler(.performDefaultHandling, nil)
    }
}
~~~

**Đây không phải pinning implementation**, chỉ là minh họa cho việc **không tự nhận quyền bỏ qua trust**. Một app chỉ dùng trust mặc định thậm chí **không cần delegate này**.

### 15.2. Nếu thiết kế custom verifier, các bước bắt buộc

1. Xác nhận URL/challenge thuộc **hostname được phép** và xác định loại authentication challenge.
2. Xây **SSL trust policy với hostname thật** (chẳng hạn SecPolicyCreateSSL), tránh xác minh một tên host được hardcode sai request.
3. Dùng SecTrustEvaluateWithError và kiểm **kết quả thực** trên đúng SecTrust.
4. Chỉ sau trust hợp lệ, đọc **cert chain/public keys** và tính **DER-encoded SPKI SHA-256** đúng chuẩn; không lấy SHA-256 của raw bytes do SecKeyCopyExternalRepresentation rồi cho rằng đó là SPKI.
5. So với pin list đúng host, có backup key; bất kỳ lỗi trust/pin nào đều **cancel authentication challenge**.
6. Xem versioning/iOS behavior, redirects, background URLSession và các network stacks khác. Ưu tiên **framework declarative** nếu có.

**Không bao giờ trả .useCredential với URLCredential(trust:) cho một trust không hợp lệ để sửa lỗi CA.** Không cắt nhánh hostname check, không tự chấp nhận expired certificate. Dùng một thư viện audited nếu custom logic quá phức tạp, đồng thời kiểm thư viện có nhận đúng cập nhật security/OS.

### 15.3. Vì sao ví dụ hash public key trên Internet hay sai?

Nhiều ví dụ Swift trích SecKeyCopyExternalRepresentation rồi SHA-256 trực tiếp; bytes xuất ra có thể là **raw RSA/EC key representation**, không chứa đầy đủ **ASN.1 SPKI header/algorithm parameters**, nên **không khớp NSPinnedDomains hoặc Android pin-set**. Nếu không thể chứng minh serialization đúng, **không ship custom SPKI verifier**.

### 15.4. Delegate không chắc bao phủ background/SDK requests

Một SDK có URLSession riêng, web content, native networking hoặc background session khác có thể không dùng delegate của app. Security inventory cần liệt kê **network library/endpoint/ownership**, xem config ATS áp dụng vào framework nào và thử request thật theo từng đường. Một lần success/fail trên main API client không đại diện tất cả kết nối.

## 16. Chọn mức pinning theo rủi ro và vòng đời server

| Lựa chọn | Khả năng hạn chế CA-misissuance | Nhu cầu vận hành | Khi cân nhắc |
|---|---|---|---|
| **Không pin, TLS chuẩn** | Dựa trust store/CA, hostname và ATS/NSC | Thấp hơn, server rotate linh hoạt | Mặc định cho phần lớn endpoints. |
| **Pin leaf SPKI** | Chặt theo public key server | Cao: backup, app updates, key rotation | API nhạy cảm tự kiểm soát server/PKI. |
| **Pin intermediate/CA SPKI** | Hạn chế vào CA được chọn, nhưng rộng hơn leaf | Trung bình/cao, phụ thuộc CA provider | Nhà cung cấp CA ổn định, kiểm chain/contract. |
| **Pin leaf cert DER (custom)** | Rất chặt tới certificate cụ thể | Rất cao: renew/reissue dễ gián đoạn | Hiếm, có yêu cầu đặc thù và cập nhật nhanh. |
| **Private CA anchors** | Chấp nhận một tập CA riêng, không giống SPKI pin | Quản trị CA lifecycle, enroll/MDM | Thiết bị tổ chức/private PKI. |

### 16.1. Pinning không phải nghĩa vụ cho mọi dữ liệu nhạy cảm

Dữ liệu nhạy cảm luôn cần **HTTPS, auth, hạn token, authorization trên server, local storage controls**; pinning bổ sung khi **một CA được tin cậy cấp cert sai cho domain** là rủi ro đáng kể. Nếu team không vận hành được backup/rotation, khả năng người dùng bị khóa truy cập do cert thay đổi có thể **lớn hơn** rủi ro được giảm.

### 16.2. Ghi quyết định có thể audit

~~~yaml
decisionId: SEC-PIN-API-01
isExample: true
hostname: api.fieldnotes.example
dataClass: PRIVATE_NOTES_AND_SESSION
baseline: HTTPS_WITH_PLATFORM_TRUST
candidate: LEAF_SPKI_PINNING
threat: MISISSUED_TRUSTED_CA_CERTIFICATE
operationalReadiness:
  serverKeyControl: REQUIRED
  backupKeyReady: REQUIRED
  oldClientSupport: REQUIRED
  rotationGameDay: REQUIRED
decision: CONDITIONAL_NOT_RELEASED
owner: SECURITY_AND_BACKEND_TEAMS
~~~

Đây là **record giả định**, không phải quyết định đã phê duyệt hoặc file trong project. Một quyết định thật cần **assumptions, severity/likelihood, hỗ trợ client cũ, người phê duyệt, mốc xem xét lại và kết quả game day**.

## 17. Logic chính xác của pin validation

Điều kiện được chấp nhận không chỉ là **pinMatch**:

\[
\mathrm{Accept}=\mathrm{TLSValid}
\land\mathrm{HostnameValid}
\land\mathrm{ChainTrusted}
\land\mathrm{PolicyOK}
\land\big(\neg\mathrm{PinRequired}\lor\mathrm{PinMatch}\big).
\]

Ở đây **PinRequired** đúng nếu policy pinning còn hiệu lực và áp cho hostname/protocol/client đang dùng. Các biến **TLSValid/ChainTrusted/PolicyOK** là mô hình để giải thích; platform APIs có thể gộp việc xác minh vào một trust evaluation. Không dùng công thức này để tự xây TLS library.

### 17.1. Bảng chân trị rút gọn

| Chain/hostname/TLS policy | Pin required | Pin match | Outcome |
|---|---|---|---|
| Valid | Không | Không áp dụng | **Accept theo TLS mặc định** |
| Valid | Có | Có | **Accept** |
| Valid | Có | Không | **Reject: PIN_MISMATCH** |
| Invalid CA | Có | Có | **Reject: UNTRUSTED_CHAIN** |
| Wrong hostname | Có | Có | **Reject: HOSTNAME_MISMATCH** |
| Expired certificate | Có | Có | **Reject: EXPIRED_CERT** |
| Valid | Có, nhưng pin policy expired theo Android NSC | N/A | **Theo TLS mặc định**, không còn lớp pin |

**Thứ tự lỗi có thể khác nhau giữa TLS stacks**; biểu đồ là kết quả mong đợi của security policy, không hứa một exception code giống nhau trên mọi Android/iOS version.

### 17.2. Fail closed nghĩa là gì?

Với API nhạy cảm, **mismatch/invalid trust phải ngăn gửi dữ liệu**, không tự retry với một HTTP client thứ hai bỏ pin, không tự thêm hostname mới vào allowlist, không tắt ATS/NSC hoặc trả credential tin cậy cho mọi cert.

### 17.3. Offline-first không đồng nghĩa fail open

Khi kết nối TLS thất bại, app **không đồng bộ dữ liệu qua endpoint đó**. Nhưng người dùng có thể tiếp tục xem/sửa **dữ liệu local đã phân quyền** hoặc lưu draft trên thiết bị, nếu session/local security policy cho phép; hiển thị **“Không thể kết nối an toàn; bản nháp đã lưu cục bộ/chờ đồng bộ”** sau khi commit thực. **Không hiển thị “Đã đồng bộ”** khi request chưa tới server.

## 18. Certificate rotation: mô phỏng ba khóa độc lập

Giả định team quản lý ba **keypairs** công khai/riêng tư trên server:

- **A** — server key hiện tại, certificate hợp lệ cho api.fieldnotes.example.
- **B** — backup key đã được tạo và kiểm chứng, có thể cấp TLS cert hợp lệ khi cần.
- **C** — planned future key cho bản cập nhật tiếp theo, cũng có cert hợp lệ theo PKI.

Tất cả là **nhãn tượng trưng**; không phải hash hoặc certificate. App chỉ lưu **hash public SPKI** của những key cần tin, **không lưu private keys**.

### 18.1. Các phiên bản client

| Client build | Pinset bắt buộc | Kịch bản dùng |
|---|---|---|
| **v1 cũ** | **{A}** | Legacy client thiếu backup — rủi ro. |
| **v2 đã chuẩn bị** | **{A, B}** | Có thể dùng server A hoặc B. |
| **v3 tương lai** | **{B, C}** | Phục vụ giai đoạn chuyển B→C. |

**Đây là mô hình leaf SPKI pin một trong các public keys.** Không phải Android/iOS thực tế đã phát hành các phiên bản này.

### 18.2. Timeline xoay server

| Thời điểm giả định | Server leaf key | v1 {A} | v2 {A,B} | v3 {B,C} |
|---|---|---|---|---|
| **2026-12-15** | **A** | Accept | Accept | **Reject** |
| **2027-01-15** | **B** | **Reject** | Accept | Accept |
| **2027-03-01** | **C** | **Reject** | **Reject** | Accept |

Điều kiện **TLS chain/hostname/time đều hợp lệ**. Các kết quả chỉ kiểm **pin match**; nếu cert server B hết hạn hay sai tên, tất cả phải reject bất kể hash.

### 18.3. Bản cũ v1 sẽ ra sao?

Vì v1 chỉ tin A, server đổi sang B làm v1 mất kết nối. **Không có remote config có thể tin cậy để vá pinset** nếu chính kết nối phục vụ remote config đang thất bại, trừ khi kiến trúc đã có **một kênh cập nhật đáng tin cậy khác được bảo vệ**. App-store update thường là con đường sửa; người dùng có thể chưa cập nhật. Vì vậy pinset **phải bao gồm backup B trước khi server dùng B**.

### 18.4. v2 và v3 cần overlap B

Chuyển **A→B→C** chỉ duy trì kết nối cho cả v2 và v3 trong giai đoạn **B**. Nếu chuyển server thẳng sang **C** khi nhiều v2 vẫn hoạt động, v2 mất API. **Không coi “đã phát hành v3” đồng nghĩa “mọi client đã cập nhật”**.

## 19. Phân tích rủi ro client cũ và tỷ lệ rollout

Tại một thời điểm giả định, app đang dùng có tỷ lệ:

| Phiên bản | Pinset | Tỷ lệ thiết bị còn hoạt động |
|---|---|---:|
| v1 | {A} | **5%** |
| v2 | {A,B} | **70%** |
| v3 | {B,C} | **25%** |
| Tổng | | **100%** |

Nếu server chỉ dùng **B** và tất cả certificate khác đều hợp lệ, **95%** client trong cohort có thể qua pin, **5% v1 bị chặn**. Nếu chuyển server chỉ dùng **C**, chỉ **25% v3** qua pin và **75% v1+v2** bị chặn.

\[
\mathrm{AcceptRate}_{B}=70\%+25\%=95\%.
\]

\[
\mathrm{AcceptRate}_{C}=25\%,\quad
\mathrm{BlockedRate}_{C}=5\%+70\%=75\%.
\]

**Đây là tỷ lệ tương thích lý thuyết trên một cohort**, chưa tính network, TLS cert validity, user activity, app stores, retries hay thiết bị offline. Nó không phải số liệu production. Không kết luận chuyển B hay C “an toàn” chỉ dựa tỷ lệ: rủi ro dữ liệu, chính sách hỗ trợ client cũ và phản ứng khi private key compromise còn quan trọng.

### 19.1. Trường hợp A bị lộ private key

Nếu A bị compromise, chuyển khẩn sang B có thể **cắt 5% v1** theo fixture. Đó là đánh đổi cần incident commander/security owner quyết định; **không giữ khóa bị lộ mãi chỉ để v1 kết nối được**. Phương án khác gồm thông báo cập nhật bắt buộc và khả năng dùng offline data an toàn trong khi app chưa cập nhật.

### 19.2. Tính toán và thực tế dùng app lâu dài

Một người dùng có thể **tắt auto-update hoặc giữ điện thoại offline nhiều tháng**; pin expiry và app lifecycle khó kiểm soát tuyệt đối. Số **client version share** nên lấy từ telemetry tổng hợp có đủ độ tin cậy và phân đoạn, không lấy tỷ lệ download mới làm tỷ lệ tất cả thiết bị còn hoạt động.

### 19.3. “Bật pin cho mọi endpoint” sẽ làm bài toán lớn hơn

Nếu chỉ 5% bị chặn ở API chính đã nghiêm trọng, pin thêm CDN upload và IdP có thể khiến nhiều đường găng thất bại cùng lúc. Hãy đánh giá **mỗi host, provider contract và đường recovery độc lập**, tránh một tập pin dùng chung cho toàn bộ hệ thống.

## 20. Pin expiry, CA rotation và chứng chỉ số có hạn

**Pin expiry** trong Android NSC là một ngoại lệ availability; **certificate expiration** do X.509/TLS validator quyết định; **trust-store CA changes** phụ thuộc OS/vendor/MDM; **App Store release cadence** phụ thuộc người dùng. Không nhầm bốn loại thời điểm.

### 20.1. Bảng tác động

| Sự kiện | Kết quả với pinset chưa hết hạn | Hướng xử lý |
|---|---|---|
| Renew cert **cùng public key A** | SPKI A vẫn match nếu chain/host/time hợp lệ | Kiểm regression nhưng không cần đổi pin chỉ vì cert DER đổi. |
| Renew cert **sang key B** | Chỉ client có B pin mới match | Phải pre-release backup. |
| CA trung gian chuyển sang CA-Y, leaf A giữ nguyên | Leaf SPKI pin có thể vẫn match; trust chain vẫn phải valid | Kiểm trust store và CA chain. |
| App pin intermediate CA-X, đổi sang CA-Y | Có thể mismatch dù leaf A giữ nguyên | Cần backup CA pin và multi-CA plan. |
| Android pinset expiration đến hạn | Không còn pinning; TLS chuẩn vẫn thực thi | Document security downgrade và app support policy. |
| Server certificate expired | Platform TLS reject ngay cả khi SPKI match | Renew/reissue hợp lệ, không bypass validation. |

### 20.2. Ngày expiration không bảo đảm cập nhật app

Đặt expiry ngắn làm các bản client cũ mất lớp pin sau ngày đó; đặt quá dài có thể gây outage nếu key/cert rotation và không update. **Expiry chỉ là một phần risk tradeoff**, không thay backup key, staged rollout, app update lifecycle và server PKI automation.

### 20.3. Certificate revocation/CT không thay pinning

**Certificate revocation**, **Certificate Transparency (CT)** và **pinning** giải quyết những khía cạnh khác nhau của PKI; hành vi thực tế phụ thuộc OS/browser/TLS stack và chính sách doanh nghiệp. Không xây cơ chế “nếu revocation check không truy cập được thì chấp nhận bất kỳ cert” để làm app nhanh hơn. Nếu compliance yêu cầu CT/revocation, xác định cụ thể platform API và test riêng.

## 21. Runbook xoay khóa trước khi certificate hết hạn

Mục tiêu là **không tạo một thời điểm server chỉ trình khóa mà client đang hoạt động chưa pin**. Chỉ người có quyền PKI/production mới triển khai; mọi hoạt động cần change approval.

~~~mermaid
flowchart TD
    A["Lập kế hoạch rotation A → B"] --> B["Tạo B key trong KMS/HSM; cert chain hợp lệ"]
    B --> C["Tính SPKI B từ nguồn PKI tin cậy"]
    C --> D["App v2 pin {A,B}, release theo giai đoạn"]
    D --> E["Đo tỷ lệ client cũ, kiểm pin A/B bằng lab"]
    E --> F{"Client không tương thích còn vượt budget?"}
    F -- "Có" --> G["Giữ A, hỗ trợ cập nhật, đánh giá risk"]
    G --> E
    F -- "Không, approved" --> H["Chuyển server sang B trong cửa sổ kiểm soát"]
    H --> I["Monitor TLS handshake/pinning errors, sync success"]
    I --> J["Chuẩn bị next app pin {B,C}; chỉ bỏ B khi an toàn"]
~~~

### 21.1. Những điều phải có trước khi đổi server

- Public key/cert B được kiểm trong **môi trường staging có chain/hostname hợp lệ**.
- Ứng dụng Android/iOS release-like đang phát hành chứa **B** trong pinset.
- Bảng versions cũ còn hoạt động, số thiết bị và **tỷ lệ theo phiên bản/OS**, không chỉ installs mới.
- Đã chạy **valid A, valid B, invalid C, wrong host, expired cert, forged CA, offline** tests.
- Có **change owner, rollback strategy, incident contact, user communication** và thời gian theo dõi.

### 21.2. “Rollback server về A” không luôn an toàn

Nếu **A đã bị lộ private key**, rollback về A để khôi phục client cũ có thể kéo dài nguy cơ giả mạo server. Ưu tiên quyết định của security incident commander, triển khai fix có kiểm soát hoặc từ chối endpoint có rủi ro trong khi hỗ trợ cập nhật.

### 21.3. Tránh cập nhật pin bằng một kênh không tin cậy

Không tải pinset JSON qua HTTP rồi dùng nó để bỏ qua chính TLS verification. Nếu thiết kế pin/config update từ xa, phải có **chữ ký độc lập, khóa verify nhúng an toàn, chống rollback, version monotonic và kênh phân phối đáng tin**, do nhóm an ninh phê duyệt. Trong nhiều ứng dụng, **app update có review** đơn giản hơn và ít rủi ro hơn.

## 22. Mất kết nối khi pinning mismatch: phản ứng của app

Ví dụ FieldNotes đang offline-first, người dùng có NOTE-101 đã lưu local. Khi request sync không vượt qua TLS, app **không được âm thầm kết nối lại qua HTTP** hoặc **bỏ pin tạm thời**.

| Trạng thái | UI phù hợp | Tác vụ không được làm |
|---|---|---|
| Không có mạng | “Chưa có kết nối; bản nháp chờ đồng bộ” | Gắn nhãn đã sync hoặc xóa outbox. |
| DNS thất bại | “Không thể kết nối máy chủ” | Tự đổi sang host không tin cậy. |
| Cert invalid/sai host/hết hạn | “Không thể thiết lập kết nối an toàn” | Cho user nhấn “bỏ qua chứng chỉ”. |
| Pin mismatch trên host có pin | “Không thể xác minh danh tính máy chủ” hoặc thông báo chung an toàn | Tắt pin, thêm CA mới, retry bằng HTTP. |
| HTTP 401 khi TLS đã thành công | Thực hiện auth/session recovery hợp lệ | Nhầm với chứng chỉ sai. |
| HTTP 503 khi TLS đã thành công | Retry theo policy/backoff | Coi là pin mismatch. |
| Local DB không thể mở | Hiển thị lỗi local riêng | Gọi lỗi TLS, hoặc nói lưu thành công. |

### 22.1. UX không nên lộ implementation chi tiết cho mọi người

Trong log nội bộ được giảm dữ liệu nhạy cảm, giữ **reason bucket** như TLS_TRUST, PIN_MISMATCH, DNS, TIMEOUT. Trong UI, giải thích **không kết nối an toàn**, khuyến khích kiểm cập nhật ứng dụng/liên hệ hỗ trợ; **đừng hướng dẫn user cài CA lạ hoặc bỏ bảo vệ**.

### 22.2. Retry với pin mismatch

Một **pin mismatch xác định** không phải lỗi mạng ngẫu nhiên; retry liên tục cùng endpoint/key không giúp và gây pin/battery/network drain. Nếu có server rotation hợp lệ thì app update/ops recovery là đường đúng. Backoff chỉ áp cho lỗi có khả năng tạm thời (timeout/503) theo policy; không chuyển qua endpoint không pin để thử may.

### 22.3. Mất quyền truy cập dữ liệu không đồng nghĩa dữ liệu bằng 0

Nếu chưa xác thực được server, **đừng làm rỗng danh sách ghi chú để UI hiển thị 0 notes**. Local cache đã phân quyền còn có thể xem offline; remote count hiện **unknown/unavailable**, không phải **0**. Khi đồng bộ khôi phục, đối soát outbox/idempotency/owner state theo repository contract.

## 23. Proxy doanh nghiệp, VPN, firewall và các đường kiểm soát hợp lệ

Một số tổ chức quản lý thiết bị dùng **TLS inspection proxy** với CA được cài hợp lệ qua MDM. HTTPS theo trust store có thể chấp nhận cert do proxy tạo cho hostname; **pinning leaf SPKI thường reject** vì public key proxy khác server, dù administrator cho phép.

### 23.1. Hai mục tiêu có thể xung đột

**Security chống MITM CA tin cậy** và **enterprise visibility/inspection** cần được cân nhắc. Không thể đồng thời yêu cầu pin leaf key server **và** cho mọi proxy thay certificate mà không có cơ chế được phê duyệt; việc thêm exception/bypass cho proxy sẽ giảm giá trị của pinning.

### 23.2. Cách quyết định

1. Xác định app dùng cho **consumer devices hay managed enterprise**.
2. Hỏi chính sách tổ chức **TLS inspection cho domain nào**, có yêu cầu audit hay data-loss prevention không.
3. Đánh giá khả năng **bypass inspection cho endpoint nhạy cảm** theo quản trị hợp pháp hoặc dùng policy mạng/identity khác.
4. Nếu không có mô hình vận hành hỗ trợ pinning, ưu tiên **TLS chuẩn và bảo vệ backend/auth**, ghi risk acceptance thay vì triển khai pin dễ gây outage.
5. Với các thiết bị quản lý đặc biệt, quyết định **theo build/tenant/policy** phải có review, không dựa vào header hoặc remote config chưa xác thực để tắt bảo vệ.

### 23.3. Captive portal và thay đổi mạng

Wi-Fi captive portal có thể redirect/chặn traffic trước khi hoàn tất sign-in; app nhận **DNS/HTTP/TLS failure** tùy luồng. Không “tạm cho phép HTTP API” để vượt portal. Hướng dẫn user kết nối mạng hợp lệ, giữ state local, rồi retry an toàn khi network path trở lại.

## 24. Kiểm thử TLS/pinning theo threat model, không chỉ gọi API thành công

Một request **200 OK** khi dùng cert đúng chỉ chứng minh happy path. Kiểm bảo mật cần **negative controls**: sai hostname, cert hết hạn, CA không tin, valid cert nhưng SPKI khác, host redirect ngoài allowlist và pin expiry; kết quả phải đúng với policy trên **release-like binary**.

### 24.1. Ma trận kiểm thử nền tảng

| ID | Điều kiện (lab do team kiểm soát) | TLS chuẩn | API host đã pin | Kết quả kỳ vọng |
|---|---|---|---|---|
| **T01** | Cert hợp lệ, đúng hostname, SPKI A | Accept | Accept nếu A trong pins | API hoạt động. |
| **T02** | Cert hợp lệ, đúng hostname, SPKI B | Accept | Accept nếu B dự phòng | Rotation không làm outage. |
| **T03** | Cert hợp lệ, đúng hostname, SPKI C ngoài pins | Accept theo trust mặc định | **Reject** nếu pin required | Chứng minh pinning bổ sung có hiệu lực. |
| **T04** | Certificate wrong SAN/hostname | **Reject** | **Reject** | Pin không bypass hostname. |
| **T05** | Certificate expired/not yet valid | **Reject** | **Reject** | Pin không bypass thời hạn. |
| **T06** | Chain tới CA không được tin | **Reject** | **Reject** | Pin không biến CA lạ thành trust anchor. |
| **T07** | HTTP cleartext API | **Reject theo app policy** | Không áp dụng TLS pin | Không gửi token/notes. |
| **T08** | Server chain CA hợp lệ nhưng pin khác | Accept theo trust mặc định | Reject | Tách kết quả no-pin/pin. |
| **T09** | Timeout/network unreachable | Không có TLS session thành công | Không kết luận pin match | Offline/pending sync; không retry vô hạn. |
| **T10** | HTTP 401 sau TLS hợp lệ | TLS accept | Pin accept | Auth/session error, không TLS error. |
| **T11** | HTTP 503 sau TLS hợp lệ | TLS accept | Pin accept | Server/retry policy. |
| **T12** | Redirect tới host không có trong allowlist | Không tự forward secrets | Không auto bypass pin | Reject/controlled redirect. |
| **T13** | Proxy inspection CA được cài trên managed device | Tùy trust policy | Có thể reject leaf pin | Enterprise compatibility decision. |
| **T14** | Android debug CA trong debug-overrides | Có thể accept debug test CA | Pin có thể được bỏ qua cho chain debug CA | Không thay release test. |
| **T15** | Android pinset đã hết hạn | TLS mặc định còn hoạt động | Pin không còn enforced | Kiểm security downgrade. |
| **T16** | Upload CDN host độc lập không pin | TLS hợp lệ | Không áp cho API pin | Không tự claim CDN pinned. |

**Các mã T01–T16 là ca thiết kế**, chưa phải testcase đã được chạy. T03/T08 cần test server với **cert được CA của lab tin cậy và đúng hostname nhưng key C không được pin**, hoặc sử dụng một test trust store/CA được kiểm soát; **không được tấn công/giả mạo dịch vụ của bên thứ ba**.

### 24.2. Kiểm hai variants Android

- **Debug/internal:** có thể cho CA test vào debug-overrides để quan sát HTTPS traffic trong lab; ghi rõ pin bypass theo policy.
- **Release-like non-debuggable:** dùng trust store/server chain hợp lệ cho test; kiểm T03 **reject** khi SPKI không thuộc pins. Đây mới là negative proof pinning production-like.

### 24.3. Kiểm iOS ATS và pinning đúng host

Chạy trên simulator/physical device theo hỗ trợ SDK, dùng **NSPinnedDomains** ở test bundle/plist variant phù hợp; test **primary, backup, wrong hostname, invalid CA, valid cert wrong pin**. Nếu custom delegate được yêu cầu, phải có tests kiểm **không trả useCredential khi trust failed** và host policy không bị bỏ qua.

## 25. Test environment: kiểm certificate hợp lệ mà không can thiệp sản phẩm thật

Để kiểm pin mismatch cần dựng **lab domain/server, CA và device tin cậy theo policy**, không chuyển traffic người khác sang máy chủ test. Test certificate/public key có thể lấy từ CA nội bộ lab, gắn domain được phép và tạo ba keypairs A/B/C độc lập.

### 25.1. Mức tối thiểu của một lab hợp lệ

1. **Tách biệt endpoint/test accounts** khỏi production, không dùng token khách.
2. Dùng **hostname mà team kiểm soát**; certificate được lab/device tin cậy và có SAN đúng host.
3. Chuẩn bị **certs cho A/B/C** trong cùng test trust policy, không dùng cert expired khi muốn thử riêng pin mismatch.
4. Bật **HTTP access logging đã redact** phía test server, ghi TLS handshake failures riêng.
5. Xây test variants: **no-pin, pinned A+B, pinned B+C, debug CA, release-like**.
6. Xác minh **không gửi payload** khi TLS handshake bị reject; dùng server-side request count thay vì chỉ nhìn UI.

### 25.2. Giữ các biến độc lập

Nếu test T03 muốn chứng minh pin mismatch, đừng dùng cert **self-signed không được trust**: kết nối sẽ bị reject **trước** do untrusted chain, không chứng minh pin guard. Muốn thử T04 wrong hostname, đảm bảo cert vẫn còn hạn và chain hợp lệ để xác nhận chính xác nguyên nhân.

### 25.3. Thực tế certificate chain và intermediate khác nhau

Một server có thể trình chain khác khi chạy qua load balancer/CDN hoặc qua SNI. Phải kiểm **tất cả hosts, endpoints, IPv4/IPv6, regions và certificate variants** mà client có thể gặp. Nếu pin intermediate, chain có thể thay khi CA cross-sign; chứng chỉ gốc xuất hiện khác nhau theo OS/trust store, nên kiểm theo phạm vi triển khai.

## 26. Kiểm TLS server độc lập trước khi đổ lỗi cho app

Với **host do team sở hữu** và sự cho phép, có thể dùng OpenSSL để kiểm handshake, SNI và hostname validation trong môi trường thử nghiệm.

~~~bash
# Chỉ dùng với server/test domain mà bạn được phép kiểm.
# api.fieldnotes.example là placeholder, không có endpoint thật.
openssl s_client \
  -connect api.fieldnotes.example:443 \
  -servername api.fieldnotes.example \
  -verify_hostname api.fieldnotes.example \
  -verify_return_error
~~~

**Lệnh chỉ minh họa, không được chạy trong STEP 4**. -servername đưa SNI; -verify_hostname kiểm expected DNS name theo OpenSSL; -verify_return_error giúp dừng khi verify fail. Để dựa vào exit code trong CI cần **kiểm thêm output verification result và version/CA bundle**; không kết luận trust hợp lệ chỉ từ việc TCP port 443 mở.

### 26.1. Những gì kiểm bằng s_client

Chain certificates server trình, hostname, expiry, TLS protocol/cipher negotiated và trust theo CA store của máy chạy lệnh. **Điều này không chứng minh** iOS ATS hay Android NSC/pinning sẽ chấp nhận, vì platform trust stores và policies khác nhau. Cần on-device test.

### 26.2. Cách phân biệt server lỗi với client pin sai

Nếu **cả client no-pin và pinned** đều fail trên same certificate, nghi **TLS trust/hostname/server**. Nếu **no-pin accept** còn **pinned reject** trên same hostname/chain, nghi **pin mismatch hoặc pin scope/config**. Nếu **chỉ một Android flavor fail**, xem NSC variant/debug-overrides/OkHttp owner. Nếu **chỉ iOS fail**, xem ATS, NSPinnedDomains, deployment target, CDNs và app transport behavior.

### 26.3. Không đưa private keys vào CI logs

Server TLS private key phải ở secret manager/HSM hoặc secret volume bảo vệ; code examples chỉ dùng **public certificate PEM**. Logs nên ghi key ID/cert SHA256 fingerprint công khai trong lab theo policy, **không in private key PEM hay token vào artifacts**.

## 27. Network client tập trung policy và phân loại lỗi

Không nên có một API client dùng HTTPS nghiêm ngặt còn client đồng bộ ngầm lại fallback HTTP. Một **NetworkPolicy** tập trung có thể định nghĩa host allowlist, HTTPS-only, pin scope, redirect policy, timeouts và error classification.

~~~mermaid
flowchart LR
    UI["Editor UI / sync"] --> REP["Repository + outbox"]
    REP --> NET["Controlled API client"]
    NET --> CHECK["HTTPS-only + allowed host"]
    CHECK --> TLS["OS TLS trust + hostname"]
    TLS --> PIN{"Pin required for this host?"}
    PIN -- "No" --> SEND["Encrypted request"]
    PIN -- "Yes, match" --> SEND
    PIN -- "Yes, reject" --> FAIL["TRANSPORT_SECURITY_FAILURE"]
    SEND --> RESP["HTTP response validation"]
    RESP --> STATE["Update owner-scoped state"]
    FAIL --> LOCAL["Preserve local draft + pending sync"]
~~~

### 27.1. Không cố dùng cùng một exception type ở Android và iOS

Android có thể báo **SSLHandshakeException/SSLPeerUnverifiedException** hoặc ngoại lệ thư viện cụ thể; iOS có **URLError** trong miền certificate/trust. Một security failure từ TLS stack không bảo đảm expose được lý do chính xác là pin mismatch với mọi SDK. App có thể dùng **bucket TRANSPORT_SECURITY_FAILURE** nếu nguồn không đủ chắc, với diagnostic logs đủ để triage nhưng không lộ dữ liệu.

### 27.2. Không tự refresh token khi TLS thất bại

Nếu chưa thiết lập server identity an toàn, **không gửi refresh token** đến một host khác để cố chữa lỗi. Refresh chỉ theo **auth flow** khi kết nối TLS hợp lệ và backend phản hồi chính xác; mọi token rotation phải gắn đúng user/session generation.

### 27.3. Retry và idempotency

**TLS handshake reject** thường nghĩa payload HTTP chưa được gửi; **connection reset sau request** có thể khiến server đã commit nhưng client chưa nhận ACK. Với sync dữ liệu, dùng **operationId/idempotency keys** và trạng thái local outbox để tránh gửi trùng khi reconnect. Không suy mọi network failure đều giống nhau.

## 28. Android test skeleton: xác nhận không bật global cleartext

Một instrumentation test có thể kiểm **NetworkSecurityPolicy** cho host trên Android hỗ trợ API:

~~~kotlin
import android.security.NetworkSecurityPolicy
import org.junit.Assert.assertFalse
import org.junit.Test

class ReleaseNetworkSecurityPolicyTest {
    @Test
    fun sensitiveApiDoesNotAllowCleartext() {
        val policy = NetworkSecurityPolicy.getInstance()
        assertFalse(
            policy.isCleartextTrafficPermitted(
                "api.fieldnotes.example"
            )
        )
    }
}
~~~

**Cần chạy như Android instrumentation test dưới app/package + variant có manifest/NSC thật**; đây không phải local JVM unit thuần túy nếu code dùng Android framework. Test này chứng minh **policy report** của một host, **không tự chứng minh mọi SDK/socket đều tuân thủ** hoặc pinning chạy. Cần thêm **network negative integration test** cho T03–T07.

### 28.1. Test policy và test luồng dữ liệu là hai tầng

- **Static/config test:** release manifest tham chiếu NSC, cleartext false, pin domains đúng.
- **Network integration:** dùng server cert chain A/B/C để xác nhận handshake/pin.
- **UI/functional:** khi pin mismatch, bản nháp không mất, không báo đã sync và không có popup hướng dẫn tắt bảo mật.
- **Backend:** sau restore, outbox retry/idempotency không tạo bản ghi trùng.

### 28.2. Không sửa test để cho phép HTTP

Khi một API cũ chỉ hỗ trợ HTTP, nên nâng server hoặc có quyết định exception cụ thể, không đổi test từ assertFalse sang assertTrue mà không có security review. Những khác biệt giữa debug và release cần được report, không dùng debug behavior làm chuẩn.

## 29. iOS test skeleton: HTTPS URL và Trust/Fallback behavior

XCTest có thể kiểm **cấu hình endpoint**, còn ATS/pin thực phải đo với **URLSession trên app/test bundle** và test server được kiểm soát.

~~~swift
import Foundation
import XCTest

struct EndpointPolicy {
    let baseURL: URL

    func validate() throws {
        guard baseURL.scheme?.lowercased() == "https",
              baseURL.host == "api.fieldnotes.example",
              baseURL.user == nil,
              baseURL.password == nil
        else {
            throw URLError(.unsupportedURL)
        }
    }
}

final class EndpointPolicyTests: XCTestCase {
    func testApiMustUseHttpsAndExpectedHost() throws {
        let good = try XCTUnwrap(
            URL(string: "https://api.fieldnotes.example/v1")
        )
        XCTAssertNoThrow(
            try EndpointPolicy(baseURL: good).validate()
        )

        let bad = try XCTUnwrap(
            URL(string: "http://api.fieldnotes.example/v1")
        )
        XCTAssertThrowsError(
            try EndpointPolicy(baseURL: bad).validate()
        )
    }
}
~~~

**Test thuần Swift này chỉ kiểm app-level URL policy**, không chứng minh ATS pinning runtime; nếu dùng NSPinnedDomains, test bằng **server hợp lệ SPKI A/B và hợp lệ nhưng SPKI C** trên iOS simulator/physical device. Test hệ thống **không cài CA lạ vào thiết bị cá nhân của người dùng**, chỉ dùng lab/test MDM theo quyền.

### 29.1. Vì sao unit policy không đủ?

Code có thể validate URL đúng nhưng SDK network khác vẫn gọi HTTP, hoặc plist pin không khớp binary thực. Cần kiểm **network traffic inventory**, ATS release plist, server handshakes và action-level behavior.

### 29.2. Không lưu một exception list không giới hạn

Nếu backend chuyển domain, thêm host vào allowlist chỉ sau khi review ownership/PKI/redirect/token audience. Tự chấp nhận mọi hostname có substring fieldnotes dễ mở rộng quyền ngoài mong muốn; DNS suffix matching phải dùng quy tắc domain chuẩn, không chỉ contains(string).

## 30. Bằng chứng kiểm thử bảo mật và giới hạn lưu trữ

| Artifact | Chứng minh | Rủi ro dữ liệu |
|---|---|---|
| Release manifest/NSC | Cleartext, trust anchors, pin policy theo build | Lộ chi tiết policy; không phải secret nhưng vẫn cần review. |
| Info.plist ATS NSPinnedDomains | iOS host/pin rules cho binary | Có thể không phản ánh SDK custom khác. |
| Test server TLS chain info | Chain/hostname/expiry/SPKI key identity | Không chứa private key; giữ nội bộ theo policy. |
| Network integration result | Accepted/rejected certificate conditions | Cần xác minh đúng variant, OS/trust store. |
| UI screenshot | User thấy lỗi an toàn, draft còn | Có thể lộ note content/PII. |
| Local DB assertion | Draft commit/pending sync và owner isolation | Không dump raw account data. |
| Run/trace logs | Phân biệt cert trust, pin, DNS, HTTP | Có thể lộ URL/path/query/tokens nếu log quá mức. |

### 30.1. Evidence manifest ví dụ

~~~yaml
isExample: true
evidenceId: EVD-T03-ANDROID-PIN
runId: RUN-T03-AND-RC01
testCaseId: T03
build: AND-2.4.0-RC01
networkVariant: RELEASE_LIKE_NO_DEBUG_CA
host: api.fieldnotes.example
tlsCondition: VALID_CHAIN_VALID_HOST_UNPINNED_KEY_C
expected: REJECT
actual: NOT_EXECUTED
result: NOT_RUN
artifacts:
  traceUri: TO_BE_UPLOADED
  sha256: TO_BE_COMPUTED_FROM_FINAL_BYTES
privacyClass: SYNTHETIC_TEST_DATA
~~~

**Placeholder không phải evidence.** Khi có run thật, ghi device/OS, timestamp, tester/CI identity, certificate key IDs, actual error classification, test-server request count, artifact storage URI và checksum kiểm được. Không công bố **PASS** khi mới có manifest template.

### 30.2. Bằng chứng được gắn với đúng binary

Một bản Android debug chấp nhận CA test không thể được dùng để kết luận production pinning đúng; một app iOS cũ chưa cập nhật NSPinnedDomains không thể thay cho release mới. Lưu **build hash/signature, trust policy variant, OS/version và lab chain** của mọi run.

### 30.3. Khi export artifact thất bại

Nếu EVD ID tồn tại nhưng file không upload hoặc checksum không khớp, trạng thái là **EVIDENCE_MISSING/INTEGRITY_ERROR**, không tự gắn pass. Khi screenshot chứa email/note riêng tư, quarantine và redact theo policy trước khi chia sẻ; hash **đúng bytes sau redaction**, không hash ảnh khác.

## 31. Bảng quyết định pinning theo độ trưởng thành vận hành

| Điều kiện team | Khuyến nghị | Lý do |
|---|---|---|
| HTTPS/hostname validation còn lỗi | **Chưa pin; sửa nền tảng trước** | Pin không cứu TLS trust sai. |
| Nhiều hosts/CDN/IdP ngoài kiểm soát | **Không pin hoặc pin đúng host kiểm soát** | Rotation khó phối hợp, outage lớn. |
| API nhạy cảm, team quản lý server keys, backup và forced-update policy | **Cân nhắc leaf SPKI pin** | Có khả năng giảm CA trust-chain attack. |
| Enterprise TLS inspection bắt buộc | **Threat-review trước**, có thể không pin | Pin leaf có thể phá workflow enterprise hợp lệ. |
| Không có backup key chưa từng diễn tập | **Chưa phát hành pin** | Nguy cơ khóa mọi app cũ. |
| Long-tail clients không thể cập nhật | **Rất thận trọng; có thể không pin** | Khó xoay khóa an toàn. |
| Có CA pin rộng nhưng không kiểm soát CA issuance | **Đánh giá lại phạm vi** | Lợi ích so với TLS chuẩn có thể thấp. |
| Đã có đủ threat model, test rotation, monitor và rollback owner | **Pin domain cụ thể, triển khai từng giai đoạn** | Rủi ro được kiểm soát và kiểm chứng. |

### 31.1. Một quyết định “không pin” có thể hoàn toàn đúng

Không pin không đồng nghĩa “không bảo mật”. **HTTPS, ATS/NSC, trust chain, hostname verification, backend authorization, secure storage, token lifetime và monitoring** là các lớp bảo vệ thực. Khi chi phí rotation khiến ứng dụng có thể bị khóa rộng, một quyết định **không pin có đánh giá rủi ro** là lựa chọn kỹ thuật có trách nhiệm.

### 31.2. Một quyết định “pin có điều kiện” phải có tiêu chí ra mắt

Ví dụ: **security approval**, chuẩn bị **hai SPKI thật**, chứng minh test server A/B, chạy **release-like negative T03/T04/T06**, có **old-client usage dashboard**, runbook và kiểm traffic của tất cả stacks. Không đạt một tiêu chí trọng yếu thì **defer pinning**, không âm thầm tắt TLS verification để bù.

## 32. Ma trận 52 tình huống nghiệm thu đường truyền

**E01–E52 là acceptance cases để thiết kế test, không phải các lần chạy đã PASS.** Mỗi dòng độc lập trừ khi nó tự nêu một chuỗi sự kiện. Không cộng số ca acceptance vào số run trong CI nếu chưa có test implementation, build, lab setup và evidence.

| Mã | Input / tình huống | Expected / oracle |
|---|---|---|
| **E01** | Android API host dùng HTTPS, CA hợp lệ | Kết nối an toàn, hostname check PASS. |
| **E02** | Android API host dùng HTTP | Reject theo app release cleartext policy. |
| **E03** | Android NSC base-config có system trust | Không mặc định tin mọi CA user-added. |
| **E04** | Android debug CA được thêm bằng debug-overrides | Debug có thể bypass pin cho chain dùng debug anchor; không suy release. |
| **E05** | Release app android:debuggable=false | Debug trust override không được áp dụng. |
| **E06** | Android NSC primary SPKI A, server A | Valid TLS và pin match → Accept. |
| **E07** | Android NSC backup SPKI B, server B | Valid TLS và pin match → Accept. |
| **E08** | Android NSC {A,B}, server C hợp lệ | Valid TLS nhưng pin mismatch → Reject. |
| **E09** | Android pin-set hết hạn | Pinning ngừng, default TLS vẫn kiểm. |
| **E10** | Android cert đúng pin nhưng expired | Reject vì TLS validity, không override pin. |
| **E11** | Android cert đúng pin nhưng SAN sai | Reject vì hostname. |
| **E12** | Android cert sai CA nhưng public key trùng pin | Reject vì chain không tin. |
| **E13** | OkHttp CertificatePinner chỉ cấu hình API host | Uploads host không tự có pin. |
| **E14** | OkHttp cùng với NSC pin khác nhau trên cùng API | Phát hiện policy owner conflict, không ship mù quáng. |
| **E15** | Native Android socket tự kiểm TLS | Xác minh CA/hostname/pinning riêng, không suy NSC bảo vệ. |
| **E16** | Android Window DNS bị đổi sang server giả | TLS hostname/pinning reject nếu thiếu cert/key tin. |
| **E17** | iOS URLSession HTTPS mặc định | ATS/server trust/hostname do hệ thống xử lý. |
| **E18** | iOS NSAllowsArbitraryLoads=true toàn cục | Security review FAIL nếu không có ngoại lệ được duyệt. |
| **E19** | iOS NSPinnedLeafIdentities {A,B}, server A | Valid TLS và A match → Accept. |
| **E20** | iOS NSPinnedLeafIdentities {A,B}, server B | Valid TLS và B match → Accept. |
| **E21** | iOS NSPinnedLeafIdentities {A,B}, server C | Valid TLS nhưng mismatch → Reject. |
| **E22** | iOS pin cả leaf A và CA-X | Phải khớp **cả hai loại**, không phải OR. |
| **E23** | iOS leaf A match nhưng CA pin không match | Reject nếu cấu hình cả leaf và CA. |
| **E24** | iOS cert hash DER đổi nhưng SPKI key giữ nguyên | SPKI pin vẫn match nếu TLS valid. |
| **E25** | iOS tự lấy SHA256 raw SecKey bytes làm SPKI | Test chống sai serialization, không chấp nhận hash sai. |
| **E26** | URLSessionDelegate cấp credential cho trust invalid | Security test phải FAIL, cấm bypass trust. |
| **E27** | ATS áp trên URLSession nhưng SDK dùng low-level socket | Audit network stack riêng. |
| **E28** | iOS app redirect từ API sang domain lạ | Không forward token khi không có allowlist. |
| **E29** | Server certificate có SPKI A nhưng chain expired | Reject trên cả hai nền tảng. |
| **E30** | Server leaf key A bị lộ | Incident key rotation B, không cố giữ A vì availability. |
| **E31** | Server B, client v1 pin {A} | Client v1 bị chặn. |
| **E32** | Server B, client v2 pin {A,B} | Client v2 kết nối. |
| **E33** | Server B, client v3 pin {B,C} | Client v3 kết nối. |
| **E34** | Server C, client v2 pin {A,B} | Client v2 bị chặn. |
| **E35** | Cohort v1=5%, v2=70%, v3=25%, server B | Compatible **95%** theo pin-only model. |
| **E36** | Cohort v1=5%, v2=70%, v3=25%, server C | Compatible **25%**, blocked **75%**. |
| **E37** | Backup SPKI B là random bytes, không có server keypair | Không xem là backup hợp lệ. |
| **E38** | Team paste SHA256 của full PEM text vào SPKI pin | Serialization review FAIL. |
| **E39** | Team lấy public key từ MITM session không kiểm nguồn | Không phê duyệt pin; cần PKI provenance. |
| **E40** | Android pin expiration cho phép connection sau hạn | Báo lớp pin không còn enforced, không ghi pin PASS. |
| **E41** | Wi-Fi mất kết nối khi sync | Local draft được giữ/pending, không nói đã sync. |
| **E42** | TLS reject khi có local notes đã phân quyền | User vẫn có thể thao tác local theo policy. |
| **E43** | HTTP 401 sau TLS success | Phân loại AUTH_FAILURE riêng. |
| **E44** | HTTP 503 sau TLS success | Phân loại SERVER_FAILURE; retry/backoff riêng. |
| **E45** | TLS trust fail, app tự fallback HTTP | Security test FAIL, chặn gửi token. |
| **E46** | API retry sau HTTP ACK mất | Dùng idempotency key, tránh duplicate sync. |
| **E47** | Enterprise TLS inspection dưới MDM | Review policy, test proxy compatibility, không tự bypass pin. |
| **E48** | Pin primary A còn, backup B chưa từng test handshake | Release gate BLOCKED cho pin rollout. |
| **E49** | Screenshot lỗi sync chứa note/email thật | Quarantine/redact theo privacy policy. |
| **E50** | EVD artifact path không truy cập được | EVIDENCE_MISSING, không Verified. |
| **E51** | RC-04 pin test PASS sau RC-03 FAIL | New run/build/evidence, giữ history FAIL. |
| **E52** | Android pin test PASS, iOS chưa chạy | iOS vẫn NOT_VERIFIED; không suy cross-platform. |

### 32.1. Nhóm test có tính phân biệt nguyên nhân

**E08/E21** phải dùng **TLS certificate hợp lệ nhưng key C không thuộc pinset** để cô lập pinning, còn **E10/E11/E12** kiểm TLS validity/hostname/chain. Nếu dùng self-signed untrusted cert cho E08 thì bạn chỉ chứng minh trust chain reject, không chứng minh pinning.

### 32.2. Nhóm liên quan vận hành nhiều tháng

**E30–E40** kiểm version skew, backup và expiry; chúng không thể được chứng minh chỉ bằng một HTTP 200 trong một buổi deploy. Cần **lab rotation game day**, server key state, old-client install base, rollout forecast và recovery owner.

### 32.3. Security acceptance không kết thúc ở handshake

**E41–E46** yêu cầu app **giữ local source of truth, phân biệt sync state, không lộ token, idempotent retry**. Đúng pinning nhưng xóa draft khi mạng lỗi vẫn là lỗi ứng dụng; cần test UI, repository và backend bổ sung.

## 33. Hai mươi kịch bản Gherkin cho security regressions

~~~gherkin
Feature: Kết nối an toàn và certificate pinning có điều kiện

  Scenario: Android chặn HTTP cleartext ở bản release
    Given app Android release dùng NSC cleartextTrafficPermitted false
    When người dùng đồng bộ notes qua địa chỉ HTTP
    Then client không được gửi token hoặc body qua cleartext
    And lỗi được phân loại là connection-policy failure

  Scenario: Android chấp nhận cert primary đúng
    Given API host có chain hợp lệ và leaf SPKI A
    And release NSC pinset chứa A và B
    When app mở kết nối HTTPS
    Then TLS trust và pin đều đạt
    And request có thể được gửi theo authorization policy

  Scenario: Android chấp nhận backup sau rotation
    Given API đã dùng leaf key B với certificate hợp lệ
    And app có backup pin B
    When request được gửi tới đúng hostname
    Then kết nối được chấp nhận
    And không cần tắt pinning

  Scenario: Android từ chối key ngoài pinset
    Given API có cert hợp lệ nhưng leaf SPKI C
    And pinset chỉ chứa A và B
    When app tạo TLS session
    Then kết nối phải bị từ chối vì pin mismatch
    And HTTP body không được gửi

  Scenario: Android debug CA không là bằng chứng release
    Given bản debug có test CA trong debug-overrides
    When test proxy certificate được chấp nhận ở debug
    Then kết quả không chứng minh release pinning đang fail
    And phải có test release-like non-debuggable riêng

  Scenario: Android pin đã hết hạn không còn bảo vệ bổ sung
    Given Android NSC pin-set expiration đã qua
    And server có TLS certificate hợp lệ
    When app thiết lập HTTPS session
    Then default TLS validation vẫn áp dụng
    And report không được ghi pinning vẫn enforced

  Scenario: iOS mặc định dùng ATS URLSession
    Given app iOS không có ATS exception
    When URLSession gọi HTTPS tới API
    Then platform kiểm server trust và hostname
    And không cần custom trust-all delegate

  Scenario: iOS chấp nhận backup leaf pin
    Given NSPinnedLeafIdentities của API chứa A và B
    And server chuyển từ leaf A sang leaf B hợp lệ
    When URLSession gọi endpoint tương ứng
    Then kết nối có thể được chấp nhận
    And host và chain vẫn phải hợp lệ

  Scenario: iOS yêu cầu cả leaf và CA khi khai báo cả hai
    Given NSPinnedLeafIdentities chỉ chứa A
    And NSPinnedCAIdentities chỉ chứa CA-X
    When chain có leaf A nhưng CA-Y khác CA-X
    Then ATS pin policy phải reject
    And không dùng OR giữa hai categories

  Scenario: Pin đúng không cứu certificate sai hostname
    Given certificate SPKI A có trong pinset
    But SAN không có hostname đang gọi
    When app tạo TLS session
    Then hostname validation phải fail
    And app không bypass chỉ vì pin match

  Scenario: Pin đúng không cứu CA untrusted
    Given certificate có SPKI A trong pinset
    But chain tới CA không được client tin
    When app tạo TLS session
    Then trust evaluation fail
    And không có HTTP request được gửi

  Scenario: Không dùng fingerprint của toàn cert thay SPKI
    Given một certificate leaf A và SPKI A đã được xác minh
    When team tính SHA256 của toàn PEM text
    Then kết quả không được dùng làm SPKI-SHA256-BASE64
    And phải tính trên ASN.1 DER SubjectPublicKeyInfo

  Scenario: Old client không có backup bị chặn
    Given server đã đổi sang B và TLS hợp lệ
    And client v1 chỉ pin A
    When v1 kết nối tới API
    Then pin mismatch
    And cần flow cập nhật hoặc offline-safe theo policy

  Scenario: Cohort B chấp nhận 95 phần trăm theo fixture
    Given v1 chiếm 5 phần trăm và pin A
    And v2 chiếm 70 phần trăm và pin A,B
    And v3 chiếm 25 phần trăm và pin B,C
    When server leaf key là B
    Then tỷ lệ client tương thích pin theo mô hình là 95 phần trăm
    And 5 phần trăm v1 bị chặn

  Scenario: Chuyển server C quá sớm chặn 75 phần trăm
    Given cohort v1,v2,v3 như fixture
    When server chỉ dùng leaf key C
    Then chỉ v3 có C pin
    And 75 phần trăm client theo mô hình bị chặn

  Scenario: Không đồng bộ qua HTTP để chữa lỗi pin
    Given kết nối pinned API bị reject
    And NOTE-101 đã commit local và đang chờ sync
    When sync worker retry
    Then worker không dùng HTTP hay unpinned client thay thế
    And NOTE-101 vẫn ở pending-sync local

  Scenario: Lỗi TLS khác HTTP 401
    Given request chưa qua TLS handshake vì cert invalid
    When UI hiển thị lỗi
    Then không yêu cầu refresh token dựa trên HTTP 401 giả
    And diagnostics bucket là transport security failure

  Scenario: Redirect không được làm rò bearer token
    Given API trả redirect sang hostname không có allowlist
    When client xử lý Location header
    Then không gửi Authorization tới host mới
    And request phải bị chặn hoặc qua policy được review

  Scenario: Evidence phải đúng release binary
    Given debug proxy CA có thể làm pin bypass
    When reviewer xét T03 release security gate
    Then chỉ chấp nhận bằng chứng từ release-like đúng policy
    And checksum và artifact URI phải được kiểm

  Scenario: Kết quả RC mới không xóa lịch sử RC cũ
    Given T03 của RC-03 đã FAIL
    When T03 được sửa và chạy lại trên RC-04
    Then tạo new run và evidence
    And kết quả FAIL của RC-03 vẫn được giữ
~~~

### 33.1. Không gọi Gherkin là penetration test đã chạy

20 kịch bản mới ở dạng thiết kế. Để thực thi, cần **controlled lab certificates A/B/C, app variants, run IDs, device/OS, test-server request counters và actual error evidence**. Không lấy câu Then như một kết quả đo; trước khi chạy, trạng thái là **DESIGNED/NOT_RUN**.

### 33.2. Các kịch bản cần phân lớp

Kịch bản **pin mismatch và hostname** cần **network integration/device**, kịch bản **local draft không mất** cần **repository/UI**, và kịch bản **rotation cohort** có thể có **pure policy calculation tests**. Một unit test đúng công thức 95% không chứng minh certificate swap đã thành công trên production server.

## 34. Thực hành FieldNotes P1–P9: thiết kế an toàn trước, pin có điều kiện

### 34.1. Quy tắc làm bài

Các bài **P1–P9 độc lập**, ngoại trừ những thao tác có thứ tự trong chính mỗi bài. Dùng **domain .example và nhãn key A/B/C** làm giả định, không kết nối vào hệ thống thật. Nếu chưa có thiết bị/server lab, trình bày **test plan và expected outcome** chứ không tự báo run PASS. **Đọc đề trước, sau đó mới xem đáp án mục 35.**

### 34.2. P1 — Phân biệt TLS với pinning

**Đầu vào:** Năm endpoints FieldNotes ở mục 5: API notes/session, uploads, assets, telemetry và IdP. Một kỹ sư đề xuất **bật một pin cho mọi host** vì tất cả request đều dùng HTTPS.

**Yêu cầu:**

1. Chỉ ra **hai điều kiện bắt buộc** của TLS trust mà pin không thay thế.
2. Đề xuất endpoint có thể **xem xét** pin và ba endpoint **chưa nên pin** nếu chưa có hợp đồng key rotation.
3. Giải thích vì sao **mTLS, server pinning và HTTPS** không phải ba tên cho cùng một tính năng.
4. Phân tích hậu quả khi server IdP đổi CA nhưng app đã hardcode key IdP ngoài kiểm soát.
5. Viết một câu **risk acceptance** hợp lệ khi team quyết định không pin CDN.

### 34.3. P2 — Android NSC: tìm sai sót

**Đầu vào:** Một Android release đã có:

~~~xml
<network-security-config>
    <base-config cleartextTrafficPermitted="true">
        <trust-anchors>
            <certificates src="system"/>
            <certificates src="user"/>
        </trust-anchors>
    </base-config>
    <domain-config>
        <domain includeSubdomains="true">fieldnotes.example</domain>
        <pin-set>
            <pin digest="SHA-256">PRIMARY_ONLY_HASH_PLACEHOLDER</pin>
        </pin-set>
    </domain-config>
</network-security-config>
~~~

**Yêu cầu:**

1. Chỉ ra ít nhất **bốn điểm cần review/sửa**.
2. Viết outline NSC policy an toàn hơn cho **chỉ api.fieldnotes.example**, không tự pin CDN/IdP.
3. Giải thích vai trò **primary/backup SPKI**, expiry và debug-overrides.
4. Nếu instrumentation test chỉ assert cleartext false, nó có chứng minh pin mismatch được chặn không?
5. Phân biệt **Android release-like** với bản debug chấp nhận CA test.

### 34.4. P3 — iOS NSPinnedDomains và logic leaf/CA

**Ba nhánh độc lập, cùng TLS chain hợp lệ và đúng hostname**:

- **A:** NSPinnedLeafIdentities={A,B}, server leaf key B.
- **B:** NSPinnedLeafIdentities={A}, NSPinnedCAIdentities={CA-X}; server leaf A, intermediate CA-Y.
- **C:** Không có NSPinnedDomains, server leaf C và chain được iOS tin cậy.

**Yêu cầu:** xác định expected accept/reject cho từng nhánh; nêu vì sao B không thể dùng OR giữa leaf/CA, và vì sao C **không phải fail bảo mật tự động** nếu threat model cho phép TLS chuẩn. Nếu server C có cert sai hostname thì kết luận C thay đổi như thế nào?

### 34.5. P4 — Chọn hash đúng để pin

**Tình huống:** Team có **server-leaf.pem** (public certificate) và đã xác nhận nguồn PKI. Một người chạy SHA-256 trên **toàn bộ file PEM**, người khác dùng OpenSSL trích **DER-encoded SPKI** rồi tính **Base64 SHA-256**, người thứ ba lấy **SecKeyCopyExternalRepresentation** raw bytes và SHA-256. Họ nói ba chuỗi phải giống nhau.

**Yêu cầu:**

1. Chỉ đúng dữ liệu mà Android **pin digest=SHA-256** và iOS **SPKI-SHA256-BASE64** đòi hỏi.
2. Mô tả pipeline OpenSSL phù hợp với certificate public.
3. Có cần chép **server private key** vào ứng dụng để tính pin không?
4. Khi CA renew certificate với **cùng key A**, DER cert fingerprint thay thì SPKI có đổi không?
5. Nếu key pair A bị lộ, có nên tái dùng A vì pin cũ vẫn hoạt động?

### 34.6. P5 — Tính tương thích khi xoay khóa

**Fixture độc lập:** v1 {A}=5%, v2 {A,B}=70%, v3 {B,C}=25%. Server tại D0 dùng A, D1 chuyển B, D2 chuyển C. Giả định mỗi server certificate đều hợp lệ theo TLS; bỏ qua các lỗi khác.

**Yêu cầu:**

1. Lập bảng **accept/reject** v1/v2/v3 tại D0, D1, D2.
2. Tính **accept rate, blocked rate** tại server B và C.
3. Nếu team đặt **allowed blocked clients ≤1%** cho planned rotation, có thể lên B/C ngay với cohort hiện tại không?
4. Nêu tác dụng của **pin overlap B** khi chuyển v2→v3.
5. Nếu private key A đã compromise, vì sao security incident có thể phải chọn B dù vẫn ảnh hưởng v1?

### 34.7. P6 — Offline, HTTP 401 và pin mismatch

**Ba nhánh độc lập:**

- **A:** Người dùng đã commit NOTE-101 vào local DB, sync gặp valid TLS but SPKI mismatch.
- **B:** API TLS và pin đều hợp lệ nhưng trả HTTP 401.
- **C:** API TLS và pin đều hợp lệ nhưng trả HTTP 503 sau khi client đã gửi request.

**Yêu cầu:** phân loại mỗi lỗi; UI/status của local draft; khi nào được retry; trường hợp nào không được refresh token; tại sao **không bao giờ fallback HTTP**; và làm sao tránh duplicate khi ACK bị mất.

### 34.8. P7 — Thiết kế negative tests có tính phân biệt

**Tình huống:** Team muốn chứng minh pinning trên **api.fieldnotes.example** bằng cách kết nối tới một test server self-signed không được Android/iOS trust, server có key C. Test kết nối thất bại, team kết luận “pinning đã hoạt động”.

**Yêu cầu:**

1. Chỉ ra lỗi logic của kết luận.
2. Mô tả **môi trường test hợp pháp** để chứng minh riêng PIN_MISMATCH.
3. Nêu **ba negative cases khác** để kiểm default TLS/hostname.
4. Tại sao Android debug-overrides có thể khiến MITM test ở debug không tương đương release?
5. Viết bộ evidence tối thiểu cho một run T03 thực sự.

### 34.9. P8 — Enterprise proxy và quyết định theo rủi ro

**Tình huống:** FieldNotes có cả user cá nhân và khách hàng doanh nghiệp. Một khách hàng dùng managed device/MDM và proxy TLS inspection, CA được cài theo chính sách. Đội bảo mật muốn pin leaf SPKI của API cho toàn bộ khách hàng.

**Yêu cầu:** phân tích lợi ích/chi phí, lý do managed proxy có thể thất bại, ba phương án được review để vẫn bảo vệ dữ liệu, tác dụng hạn chế của pinning khi app bị patch, và điều kiện để quyết định **không pin cho tenant enterprise** có thể được chấp nhận.

### 34.10. P9 — Release gate giả định cho pinning

**Policy PIN-GATE-V1** do team đặt trước:

| Mã | Điều kiện |
|---|---|
| **G1** | Không có TLS/hostname/ATS/NSC bypass trong release. |
| **G2** | T01–T08 đủ PASS Android và iOS trên release-like test builds. |
| **G3** | Khóa B dự phòng đã có server certificate hợp lệ và game day PASS. |
| **G4** | Planned rotation dự kiến ảnh hưởng **không quá 1%** clients có hoạt động. |
| **G5** | Đã kiểm domain inventory, redirects và vendor/MDM compatibility. |
| **G6** | Bằng chứng đúng build, URI/checksum hợp lệ, security owner phê duyệt. |

**Nhánh RC-01:** cohort v1=5%, v2=70%, v3=25%; T01/T02 mới có mô tả test chứ chưa chạy, backup chưa diễn tập, G6 chưa có artifacts thật. Team đề xuất đổi server ngay sang B.

**Nhánh giả định RC-02 độc lập:** cohort v1=0,8%, v2=71,2%, v3=28%, server planned B; T01–T08 đã chạy đủ trên cả hai platform bằng release-like binaries và đều PASS; B có TLS cert/trust hợp lệ, game day/redirect/MDM review PASS; evidence thật đúng build/checksum và security owner phê duyệt. Không có key compromise, chưa chuyển sang C.

**Yêu cầu:**

1. RC-01 có đáp ứng G1–G6 để rollout B chưa?
2. Tính tỷ lệ tương thích B của RC-02 và so với 1% gate.
3. Có thể đề xuất GO pin rollout B cho RC-02 không, còn approval nào cần?
4. Nếu team đổi ngưỡng từ1%→5% sau khi nhìn thấy RC-01, có được tự sửa policy không?
5. Nếu RC-02 được cho GO, lịch sử RC-01 có được đổi thành PASS không?

### 34.11. Hồ sơ bài làm cần có

Bảng **HTTPS vs pin**, NSC và ATS policy drafts, **SPKI derivation explanation**, bảng rotation/compatibility, lỗi mạng/UX local state, kế hoạch controlled lab, vendor/enterprise threat review và gate report. Dùng tên miền/keys tổng hợp, không thực thi trên production; nếu chưa có test device/server, ghi **NOT_RUN** trung thực.

## 35. Đáp án tự đối chiếu P1–P9

### 35.1. P1 — Nền tảng trust trước pin

**TLS bắt buộc xác minh chain/certificate validity và hostname**, ngoài việc chọn giao thức/cipher đạt yêu cầu. Nếu server có cert của đúng domain nhưng được CA không tin cậy ký, phải reject; cert hợp lệ cho tên miền khác cũng phải reject.

**api.fieldnotes.example** là ứng viên pinning vì team giả định kiểm soát key/PKI; **assets.fieldnotes.example, telemetry.fieldnotes.example và login.idp.example** chưa nên pin nếu team không kiểm vendor rotation. **uploads** chứa dữ liệu nhạy cảm nhưng có thể qua CDN/storage provider, cần phối hợp và risk review trước khi pin; **HTTPS, signed upload URL, hạn token và phân quyền** vẫn bắt buộc.

**HTTPS** mã hóa + xác thực server theo PKI; **server pinning** thu hẹp tập public keys/certs chấp nhận; **mTLS** yêu cầu thêm danh tính client bằng chứng chỉ. Nếu pin IdP ngoài kiểm soát, một lần thay CA/key có thể làm login của mọi app cũ thất bại. Risk acceptance hợp lệ: “CDN assets dùng TLS validation của nền tảng, không pin vì nhà cung cấp kiểm soát key rotation, tập trung giám sát CA/HTTPS và review theo chu kỳ.”

### 35.2. P2 — Sửa Android NSC

Các điểm sai/nguy cơ:

1. **base cleartext=true** mở HTTP ở phạm vi rộng.
2. **src=user** mở trust tới user-added CAs ngoài yêu cầu sản phẩm nếu dùng ở release.
3. **includeSubdomains=true trên fieldnotes.example** pin quá rộng, có thể phủ uploads/assets/telemetry.
4. **Một primary pin duy nhất** thiếu khóa backup, xoay khóa sẽ outage.
5. **Placeholder không hợp lệ** và thiếu nguồn key/hash bảo đảm.
6. **Không có expiry policy** không sai cú pháp, nhưng tăng rủi ro client không cập nhật; cần quyết định rõ.
7. Không thấy **release/debug separation** và test matrix.

Một policy tốt hơn dùng **base-config cleartextTrafficPermitted=false**, trust-anchor system phù hợp threat model, một **domain-config riêng cho api.fieldnotes.example**, **includeSubdomains=false**, **pinset A+B có digest Base64 DER SPKI thật** và expiration nếu risk review lựa chọn. Dùng debug-overrides **chỉ trong test**; bản release-like phải chứng minh **valid TLS key C bị reject**. Instrumentation assert cleartext false **không chứng minh pinning**, vì nó chỉ kiểm một thuộc tính policy.

### 35.3. P3 — iOS NSPinnedDomains

| Nhánh | Kết quả | Vì sao |
|---|---|---|
| **A** | **Accept** | TLS valid và leaf B thuộc mảng A/B. |
| **B** | **Reject** | Leaf A match, **CA-Y không có trong CA-X list**; cả hai điều kiện bắt buộc. |
| **C** | **Accept theo TLS mặc định** | Không pin, nhưng trust chain/hostname valid; đây có thể là quyết định hợp lệ. |

Nếu C dùng cert **wrong hostname**, **Reject** do hostname validation dù không có pin. Không gán “không có pin = thất bại” nếu threat model đã cho phép TLS chuẩn, cũng không cho rằng pin đúng bỏ qua CA/hostname check.

### 35.4. P4 — Hash đúng chuẩn SPKI

Cần **Base64(SHA256(ASN.1 DER SubjectPublicKeyInfo))** từ public certificate/key đúng host. Pipeline minh họa:

~~~bash
openssl x509 -in server-leaf.pem -pubkey -noout |
  openssl pkey -pubin -pubout -outform DER |
  openssl dgst -sha256 -binary |
  openssl base64 -A
~~~

SHA256 **toàn file PEM** và SHA256 **raw SecKey export** không bảo đảm bằng SPKI hash. **Không** đưa server private key vào APK/IPA để tính pin; chỉ cần public certificate đã kiểm qua PKI. Renew cert **cùng public key A** thì hash SPKI **giữ nguyên**, dù fingerprint DER cert thường đổi. Nếu private key A đã compromise, **phải rotate** chứ không tiếp tục dùng vì thuận tiện với pins cũ.

### 35.5. P5 — Tính rollout key A/B/C

| Server | v1 {A} | v2 {A,B} | v3 {B,C} | Accept tổng | Blocked tổng |
|---|---|---|---|---:|---:|
| **A** | Accept | Accept | Reject | **75%** | **25%** |
| **B** | Reject | Accept | Accept | **95%** | **5%** |
| **C** | Reject | Reject | Accept | **25%** | **75%** |

Với gate **blocked ≤1%**, cả B (**5%**) và C (**75%**) **chưa đáp ứng planned rotation**. **Overlap B** giúp cả v2 và v3 kết nối trong giai đoạn server B, để app v3 có thời gian phủ người dùng trước lúc chuyển C. Nếu A bị lộ private key, security owner có thể chấp nhận tạm **5% disruption** để dừng dùng A, cùng incident communications/forced update; đó là một quyết định khẩn cấp riêng, không được âm thầm đổi gate.

### 35.6. P6 — Phân loại lỗi và UX

| Nhánh | Kết quả | App nên xử lý |
|---|---|---|
| **A** | **PIN_MISMATCH / TRANSPORT_SECURITY_FAILURE** | Không sync; giữ NOTE-101 local/pending, chặn HTTP fallback; không refresh token. |
| **B** | **HTTP 401 / auth failure** | TLS/pin đã hợp lệ; session flow/refresh có điều kiện, giữ owner isolation. |
| **C** | **HTTP 503 / server unavailable** | Retry/backoff có kiểm soát, giữ outbox pending; dùng idempotency key. |

Nếu response/ACK mất sau request, server có thể đã commit; retry cùng **operationId** giúp tránh tạo bản ghi trùng. **Không dùng HTTP** trong bất kỳ nhánh nào để chữa lỗi; local draft được gắn **Saved locally**, không “Synced” khi chưa có ACK và state xác nhận.

### 35.7. P7 — Tại sao self-signed thất bại chưa chứng minh pin

Một cert self-signed **không được client tin** sẽ bị reject do **untrusted chain** ngay cả khi app **không pin**, nên test không chứng minh additional pin check. Để cô lập pinning:

1. Tạo test CA/chain hợp lệ trên **lab-controlled test devices** cho **đúng hostname**.
2. Server trình certificate/key **C**, CA/hostname/time đều hợp lệ.
3. Chạy client **no-pin** cùng host → phải accept ở TLS layer.
4. Chạy client **pinset {A,B}** → phải reject trước gửi HTTP data.
5. Giữ logs/error bucket, server received-request count=0, app build/policy và certificate key identity.

Ba negative TLS cases khác: **wrong hostname**, **expired cert**, **untrusted CA**; tùy test setup có thể bổ sung **HTTP cleartext**. Android debug-overrides có thể bypass pins cho chain từ debug CA; cần **non-debuggable release-like** để chứng minh pin enforcement. Evidence tối thiểu: RUN/T03, app build/OS/device, trust store profile, cert chain/hostname/key ID, expected/actual, network trace/request count và artifact URI/hash được xác minh.

### 35.8. P8 — Enterprise TLS interception

Pin leaf giúp chống một số CA-trusted MITM nhưng cũng chặn **managed inspection proxy** vì key proxy khác server. Các phương án để review gồm: **giữ TLS chuẩn không pin cho tenant enterprise với governance**, **loại trừ inspection cho endpoint nhạy cảm qua managed network policy được duyệt**, hoặc **điều chỉnh app/tenant distribution policy có security review và test**. Không chấp nhận bypass từ header do mạng gửi khi chưa xác thực; không mở app-wide TrustAll. Pinning không chống mọi dạng **app binary patch/re-sign hoặc runtime hooking**. Quyết định không pin enterprise có thể chấp nhận nếu threat model, MDM policy, CA controls, server auth và owner approval đầy đủ.

### 35.9. P9 — PIN-GATE-V1 và hai release candidates

**RC-01:** Không đủ điều kiện để chuyển sang B theo planned rollout. Chưa có run T01–T08 (G2 **NOT_VERIFIED**), backup chưa game day (G3 **FAIL/BLOCKED**), v1=5% bị chặn **vượt 1%** (G4 **FAIL**), evidence/approval thiếu (G6 **NOT_VERIFIED**). G1/G5 có thể chưa xác minh; không suy PASS vì đề không nói đã thực thi. **NO-GO**.

**RC-02:** Server **B**, cohort v1=0,8%, v2=71,2%, v3=28%. Accept theo pin =

\[
\mathrm{AcceptRate}_{B}=71{,}2\%+28\%=99{,}2\%.
\]

\[
\mathrm{BlockedRate}_{B}=0{,}8\%\le1\%.
\]

Theo **giả định RC-02** đã có đủ **G1–G6 và security approval**, có thể **đề xuất GO** cho planned rotation **sang B**, còn người có thẩm quyền release/operations phải xác nhận change window, monitoring, rollback/incident plan và trạng thái server ngay trước rollout. **Không thể tự suy GO cho chuyển sang C.** Đổi gate 1%→5% sau khi nhìn RC-01 cần **documented policy revision, risk acceptance và approval**, không được chỉnh lén. RC-02 PASS **không xóa FAIL/NOT_VERIFIED của RC-01**.

### 35.10. Rubric đánh giá gợi ý

| Trọng số | Tiêu chí | Dấu hiệu đạt |
|---:|---|---|
| **20%** | HTTPS/trust/hostname và phân biệt pinning | Không coi pin thay TLS hoặc pin mọi host. |
| **20%** | Android NSC, iOS ATS | Đúng domain, primary/backup và trust/default policies. |
| **15%** | DER SPKI và rotation | Không nhầm cert DER/raw key, bảng A/B/C chính xác. |
| **15%** | Network negative tests | Có valid-chain wrong-pin case và release-like evidence. |
| **10%** | Offline/authorization | Fail closed mà vẫn giữ local draft theo policy. |
| **10%** | Enterprise/availability risk | Phân tích MDM, old-client compatibility và ownership. |
| **10%** | Release gate/evidence | 95/5, 25/75, 99,2/0,8 và history đúng. |

Rubric mang tính học tập, **không phải kết quả chấm thực hoặc chứng nhận bảo mật**.

## 36. Quyết định phát hành: pinning là một change quản trị rủi ro

Một tính năng security có thể **làm sản phẩm kém an toàn về tổng thể** nếu gây outage lớn, khiến người dùng cài bản lạ từ website hoặc khiến đội vận hành bật TrustAll để khắc phục. Vì thế release gate phải bao gồm **security correctness, availability, old-client lifecycle và khả năng hồi phục**.

### 36.1. Bảng kiểm định theo mức bắt buộc

| Gate | Bằng chứng chấp nhận | Nếu chưa đạt |
|---|---|---|
| **Transport baseline** | HTTPS-only, ATS/NSC, proper trust/hostname, no bypass | **NO-GO** cho release có rò dữ liệu. |
| **Pin correctness** | DER SPKI chính xác, đúng domain, có backup pin/key | Defer pinning. |
| **Rotation** | Server A/B cert hợp lệ, game day và old-client cohort | Giữ server key hiện tại nếu chưa có security incident. |
| **Functional resilience** | Offline-safe local draft, auth/owner isolation, no HTTP fallback | Không phát hành bất kể pin match. |
| **Cross-platform/SDK coverage** | Android+iOS release-like và inventory network stacks | Scope chưa verified, không claim all pinned. |
| **Evidence/approval** | Actual runs, artifacts, owner, checksum, valid dates | NOT_VERIFIED, chưa được chấp thuận. |

### 36.2. Planned rotation khác incident response

Trong planned rotation, team có thể **trì hoãn** cho đến khi client adoption đạt ngưỡng; khi private key bị xâm phạm, team có thể **bắt buộc ngừng dùng key ngay** dù còn client cũ. Mọi quyết định như vậy thuộc **security incident/change management** với rủi ro được ghi rõ, không tự thay policy trong mã app để kéo pass rate lên.

### 36.3. Khi nào nên hủy kế hoạch pinning

Nếu team không sở hữu server PKI, không thể kiểm backup, không thể buộc cập nhật các client cũ hoặc bắt buộc hỗ trợ TLS inspection hợp lệ, **không triển khai pinning** có thể là lựa chọn tốt hơn, với HTTPS trust đúng, auth/backend security và monitoring được duy trì. Ghi rõ quyết định và thời điểm xem xét lại theo threat model.

### 36.4. Không lấy số lượng tests làm chứng nhận

**T01–T16, E01–E52 và 20 Gherkin** chỉ là test designs trong bài. Khi chưa có **build, test environment, actual outcomes**, ta chưa chứng minh production kết nối an toàn. Chỉ báo cáo **PASS** cho một run thật được thực hiện và có evidence đủ.

## 37. Runbook khi certificate pinning gây outage

Giả định monitoring cho thấy số yêu cầu thành công giảm sau khi load balancer đổi certificate. Incident cần phân biệt **host certificate hết hạn, chain lỗi, DNS/TLS config, pin mismatch và HTTP server errors** trước khi can thiệp.

~~~mermaid
flowchart TD
    START["Connection failures tăng đột ngột"] --> ID["Xác minh build, domain, region, client cohort"]
    ID --> TLS{"TLS chain/hostname hợp lệ?"}
    TLS -- "Không" --> FIXTLS["Sửa certificate/chain/SAN server"]
    TLS -- "Có" --> PIN{"Valid TLS but pin mismatch?"}
    PIN -- "Không rõ" --> TRACE["Controlled lab + anonymized metrics"]
    PIN -- "Có" --> KEYS["So deployed key với pins các client versions"]
    KEYS --> SEC{"Key hiện tại compromise?"}
    SEC -- "Có" --> IR["Incident commander quyết định rotate + forced update"]
    SEC -- "Không" --> PLAN["Cân nhắc server key đã pin hoặc app rollout"]
    FIXTLS --> VERIFY["On-device verify + monitor"]
    IR --> VERIFY
    PLAN --> VERIFY
    TRACE --> TLS
~~~

### 37.1. Những việc làm ngay

1. **Pause rollout** nếu đang đổi cert/key, giữ lại server/application build IDs.
2. Kiểm **DNS/SNI/hostname, leaf SAN/expiry, intermediate chain, SPKI hash key hiện tại** từ nguồn đáng tin cậy.
3. So với **bảng pinset của từng app version** đang có user, bao gồm expiry behavior Android.
4. Kiểm **server-side request success, TLS handshake failures, mobile error buckets và app version mix**.
5. Đưa ra phương án **server cert/key phù hợp pinset được phê duyệt**, hoặc phân phối app update theo kênh chính thức, theo risk review.
6. Kiểm **offline drafts và pending sync** không mất/không gửi sang host khác.
7. Sau khi khắc phục, chạy lại **release-like negative TLS/pin tests**, đo recovery và lưu incident evidence.

### 37.2. Những việc tuyệt đối không làm

Không ship **trust-all patch**, không bật toàn cục HTTP/ATS exceptions, không khuyên người dùng cài CA lạ để vào app, không gửi refresh token vào endpoint fallback khác, không nhúng server private key vào client để “xác minh pin”.

### 37.3. Khôi phục phiên bản cũ cần người chịu trách nhiệm

Nếu server đổi B để né khóa A bị lộ, việc quay về A có thể vi phạm security posture; phải có phê duyệt của incident owner. Trường hợp pinning quá chặt, app store update có thể không đến ngay mọi user, nên cần **thông báo rõ ràng và khả năng dùng dữ liệu local an toàn** trong thời gian tạm gián đoạn.

### 37.4. Sau sự cố: đo lại và cập nhật runbook

Lưu **actual root cause, thời gian phát hiện/khôi phục, tập client bị ảnh hưởng, các test đã thiếu, thay đổi key ownership và thành công của communication plan**. Không đóng incident chỉ khi server health check 200 OK; phải kiểm **mobile versions thật đã xác minh server** và local outbox phục hồi.

## 38. Phân tích một số lỗi triển khai thực tế thường gặp

### 38.1. “Certificate được chấp nhận khi debug, production lại lỗi”

Khả năng cao là **Android debug-overrides CA test hoặc debug variant**, khác release pinning/trust policy. Kiểm app signing/buildType/debuggable flag/merged manifest và resource XML của đúng variant; chạy lab server **valid chain, correct host, wrong SPKI** trên non-debuggable. Không tự kết luận app pin sai chỉ vì proxy debug hoạt động.

### 38.2. “Cùng cert, một số iOS devices lỗi”

Kiểm **OS versions, trust store/MDM configuration, leaf vs CA pins, CA cross-sign, date/time, app plist variant và host sau redirect**. Một CDN có thể trình cert chain khác theo region; log key IDs/chain provenance trong lab, không thu token/user note.

### 38.3. “Renew cert xong mọi app cũ mất kết nối”

Nếu renew **đổi keypair**, SPKI khác; old apps chỉ pin A sẽ reject B. Nếu renew **giữ key A**, SPKI pin thường vẫn match nhưng trust chain/hostname/time vẫn phải valid. Kiểm chính xác public key identity của cert trước và sau, đừng suy chỉ từ tên CA.

### 38.4. “TLS proxy không đọc được traffic nên team tắt pin”

Proxy hợp lệ dùng trong công cụ QA có thể tạo **certificate khác leaf server**. Cần **test-only configuration** với CA và quyền riêng, không chuyển sang release; nếu enterprise policy buộc inspection, quyết định qua security review. Một proxy fail là dấu hiệu pin hoạt động theo policy chứ chưa phải bug.

### 38.5. “App cứ retry mãi khi pin sai”

Một SSL/TLS security error có thể tạo vòng reconnect vô hạn, hao pin và spam server. Dừng retry cho **hard security errors**, log theo bucket giảm dữ liệu và chờ **app update/server remediation**. Không đổi lỗi thành HTTP status để vòng token-refresh chạy không ngừng.

### 38.6. “Sau khi mạng phục hồi, ghi chú bị đồng bộ hai lần”

Nguyên nhân có thể là client đã gửi request trước khi ACK mất, outbox không có **operationId/idempotency**, hoặc account generation thay đổi. Pinning không giải quyết logic backend. Kiểm **unique operation ID, persisted outbox state, server idempotency và owner isolation** trước khi cho retry từ local.

## 39. Những sai lầm phổ biến và phương án an toàn

| Sai lầm | Tác động | Cách sửa |
|---|---|---|
| Gọi HTTPS là pinning | Thiếu mô hình trust | Phân biệt PKI baseline và pin bổ sung. |
| Bật pin cho mọi API không review | CDN/IdP rotation outage | Domain-by-domain threat model. |
| Không xác minh hostname | Có thể tin cert cho host khác | Dùng platform TLS validation đúng. |
| TrustManager chấp nhận mọi cert | MITM đọc/sửa dữ liệu | Bỏ custom TrustAll, dùng default trust. |
| HostnameVerifier luôn true | Chấp nhận wrong-host certificate | Kiểm SAN theo hostname. |
| iOS URLSessionDelegate trả useCredential cho trust invalid | Bypass OS validation | Default handling hoặc audited trust + pin. |
| Thêm NSAllowsArbitraryLoads global | Cho phép HTTP/giảm ATS | Sửa server hoặc exception hẹp được duyệt. |
| Android cleartextTrafficPermitted=true | Rò token/data qua HTTP | Policy false release. |
| Thêm user CAs trong release vô thức | Mở rộng trust anchors | Chỉ add khi threat/MDM policy cho phép. |
| Ship test debug CA trong release | Trust config nguy hiểm | Variant separation và binary audit. |
| Gọi debug proxy PASS là chứng minh release pin FAIL | Sai bối cảnh | Test release-like non-debuggable. |
| Pin cert PEM SHA256 thay SPKI | Mismatch và outage | Hash ASN.1 DER SPKI. |
| Hash raw SecKey bytes như SPKI | Sai định dạng | Dùng NSPinnedDomains hoặc serialization audited. |
| Chỉ có một primary pin | Khó rotate | Backup key thực và game day. |
| Backup pin là random hash không có keypair | Không có server cert tương ứng | PKI inventory + backup cert. |
| Copy public key từ MITM network capture | Pin nhầm attacker | Verify nguồn PKI độc lập. |
| Nhúng server private key vào app | Lộ khóa quan trọng | Server key ở HSM/KMS. |
| Pin intermediate quá rộng không review | Giảm giới hạn danh tính | Đánh giá CA issuance/scope. |
| Pin leaf nhưng provider tự rotate | Outage | Phối hợp vendor hoặc không pin. |
| Android pin-set expiration được coi là bảo vệ vĩnh viễn | Security downgrade không được ghi nhận | Monitor pin expiry/release lifecycle. |
| iOS khai báo cả CA/leaf nhưng tưởng OR | Kết nối bị chặn | Hiểu AND giữa categories. |
| includeSubdomains=true cho parent domain lớn | Pin nhầm CDN/IdP | Scope exact hostname khi phù hợp. |
| Bỏ qua SDK dùng network stack riêng | Chính sách không phủ hết traffic | Network inventory + integration tests. |
| Tự forward Authorization qua redirect | Token bị gửi sai audience | Host allowlist và redirect policy. |
| Dùng self-signed untrusted cert để chứng minh pin mismatch | Chỉ chứng minh chain reject | Valid chain wrong SPKI test. |
| Không kiểm T03 negative | Pin config có thể inert | Release-like pinned vs unpinned comparison. |
| Dùng HTTP fallback khi TLS fail | Rò dữ liệu | Fail closed và offline-safe local action. |
| Gọi TLS fail là HTTP 401 | Refresh token vô ích/lộ token | Separate error taxonomy. |
| Báo 0 notes khi API không reachable | Người dùng nghĩ dữ liệu mất | Unknown/offline vs empty state. |
| Báo “Đã đồng bộ” trước server ACK | False success | Persisted outbox + server reconciliation. |
| Retry security errors vô hạn | Hao pin, spam, không giải quyết | Stop hard failures, incident path. |
| Chuyển server C khi v2 vẫn phổ biến | 75% modeled blocked | Overlap B + adoption plan. |
| Xóa failure RC-01 sau RC-02 PASS | Mất audit | Immutable run history. |
| Đổi ngưỡng gate sau khi có kết quả | Báo cáo đẹp giả | Documented policy revision/approval. |
| Screenshot chứa token/note thật | Privacy/security incident | Synthetic test data + redact. |
| Hash artifact trước redaction | Integrity không khớp | Hash final stored bytes. |
| Evidence ID không có file thật | Không truy nguyên | Check URI/retrievability/checksum. |

### 39.1. Một tính năng pinning tốt cần được bảo trì liên tục

Rà soát định kỳ **certificate expirations, CA changes, key owner/backup, app version adoption, device OS support, enterprise proxies, CDN contracts, incident drills và test coverage**. Không xem pinning như một lần thêm XML rồi quên.

### 39.2. Chú ý security debt của ngoại lệ mạng

Mỗi HTTP/ATS/private CA exception cần có **owner, domain, lý do, hạn rà soát và test security**. Một exception dành cho staging có thể lọt sang release nếu merged manifest/plist không được kiểm; dùng policy tests trên **artifact cuối**, không chỉ source file.

## 40. Checklist thiết lập kết nối an toàn và quyết định pinning

### 40.1. Nền tảng giao thức và danh tính máy chủ

- [ ] Mọi API có token/dữ liệu người dùng đều dùng **HTTPS**, không downgrade sang HTTP.
- [ ] Có **hostname/SAN verification**, trust chain, thời hạn cert và TLS policy của OS.
- [ ] Android release **không có TrustAll/NoopHostnameVerifier** hoặc global cleartext exception.
- [ ] iOS release **không có custom URLSessionDelegate bypass trust** hoặc global ATS exception thiếu phê duyệt.
- [ ] Kiểm đúng host khi redirect; **không forward Authorization** sang endpoint ngoài allowlist.
- [ ] Network inventory bao phủ **API, uploads, CDN, WebView, IdP, SDKs và native network stacks**.
- [ ] Không nhúng server private keys hoặc credentials vào client.
- [ ] Có test phân biệt TLS failure, HTTP auth failure và backend unavailable.

### 40.2. Nếu quyết định không pin

- [ ] Có **threat model** lý giải vì sao platform TLS/trust là đủ ở scope hiện tại.
- [ ] Đã xem xét rủi ro CA-misissuance và khả năng giám sát server/CT theo nhu cầu.
- [ ] Đã cân nhắc vendor key rotation, enterprise proxy/MDM và long-tail client support.
- [ ] Đặt thời điểm review lại quyết định theo risk/incident hoặc thay đổi ownership.
- [ ] Vẫn có **HTTPS, auth/authorization, secure storage và monitoring**; “không pin” không làm mất bảo vệ cốt lõi.

### 40.3. Nếu quyết định pin

- [ ] Hostname pin **đúng phạm vi**, không vô tình bao subdomains/CDNs/IdP.
- [ ] Hash là **Base64 SHA-256 của DER SPKI**, từ **nguồn PKI tin cậy**.
- [ ] Có ít nhất một **backup public key thật** với private key quản trị an toàn.
- [ ] Đã kiểm **certificate/key A và B** thực sự dùng được với TLS trust/hostname.
- [ ] Rotation A→B và B→C có **overlap**, client adoption model và recovery plan.
- [ ] Android **NSC hoặc OkHttp policy ownership** rõ, tránh hai lớp mâu thuẫn.
- [ ] Android debug CA chỉ ở debug, không áp release; pin expiry có risk record.
- [ ] iOS **NSPinnedLeafIdentities/NSPinnedCAIdentities** được hiểu đúng và ATS không bị hạ bảo vệ.
- [ ] Custom trust logic nếu có đã security review, xử lý mọi failure **fail closed**.
- [ ] Tất cả Android/iOS stacks và OS/device cohorts trong scope được test.
- [ ] Có plan update app cũ/offline-safe UX khi pin mismatch hoặc key compromise.

### 40.4. Trước khi phê duyệt release

- [ ] **T01–T08 và các negative controls** đã thực sự chạy trên release-like binaries đúng policy.
- [ ] Có **valid TLS/hostname nhưng wrong SPKI** để chứng minh pin mismatch, không chỉ untrusted cert failure.
- [ ] Kiểm **certificate renewed cùng key, changed key, CA change, expired cert, wrong hostname**.
- [ ] Kiểm **redirect, proxy enterprise nếu có, uploads/CDN/IdP independently**.
- [ ] Server TLS key/cert inventory có owner, expiry, KMS/HSM storage, alerts và incident contact.
- [ ] Policy version, build ID, OS/trust store/test-server cert versions ghi trong kết quả.
- [ ] Không xóa local notes/outbox khi network hard-fail; no false “synced” UI.
- [ ] Test **retry/idempotency** sau mạng phục hồi và account isolation.
- [ ] Artifact URI thật, checksum file cuối và privacy redaction đã được xác minh.
- [ ] Release gate được định trước; waiver/exception có người phê duyệt và hạn rà soát.
- [ ] Historical FAIL/BLOCKED/NOT_RUN không bị thay bằng PASS mới của build khác.

### 40.5. Giám sát sau phát hành

- [ ] Theo dõi **TLS handshake failures, pin-like error buckets, API success, client version mix** và certificate expiry.
- [ ] Có alert khi **regional/CDN certificate chain thay đổi** hoặc khi client cũ bị ảnh hưởng.
- [ ] Team có diễn tập đổi sang backup key, rollback/forced-update **theo security policy**.
- [ ] Kiểm tác động enterprise VPN/MDM, accessibility và offline usability.
- [ ] Trong incident, chỉ cho phép giải pháp **giữ server identity an toàn**, không TrustAll/HTTP fallback.

## 41. Tài liệu chính thức và câu hỏi tự kiểm

### 41.1. Android Developers và HTTP client

- [Android — Network security configuration](https://developer.android.com/privacy-and-security/security-config): cú pháp base/domain-config, pin-set SHA-256 SPKI, backup key, expiration, trust anchors, debug-overrides và overridePins.
- [Android — Security checklist](https://developer.android.com/privacy-and-security/security-tips): bảo vệ kết nối, API secrets và lập chính sách secure networking.
- [Android — Manifest usesCleartextTraffic](https://developer.android.com/guide/topics/manifest/application-element#usesCleartextTraffic): phạm vi manifest policy và tương tác với NSC.
- [Android — NetworkSecurityPolicy](https://developer.android.com/reference/android/security/NetworkSecurityPolicy): kiểm cleartext policy theo host trong Android instrumentation tests.
- [OkHttp — HTTPS](https://square.github.io/okhttp/features/https/): TLS handshake, certificate verification và certificate pinning khi dùng OkHttp.
- [OkHttp — CertificatePinner](https://square.github.io/okhttp/5.x/okhttp/okhttp3/-certificate-pinner/): public-key pin rules và kiểm host trong client.

### 41.2. Apple App Transport Security và pinning

- [Apple — Preventing Insecure Network Connections](https://developer.apple.com/documentation/security/preventing-insecure-network-connections): ATS, server trust/hostname, TLS requirements, exceptions và review requirements.
- [Apple — NSAppTransportSecurity](https://developer.apple.com/documentation/bundleresources/information-property-list/nsapptransportsecurity): các key global/domain của ATS.
- [Apple — NSPinnedDomains](https://developer.apple.com/documentation/bundleresources/information-property-list/nsapptransportsecurity/nspinneddomains): domain-scoped pinning, leaf/CA semantics và rule khi dùng cả hai.
- [Apple — NSPinnedLeafIdentities](https://developer.apple.com/documentation/bundleresources/information-property-list/nspinnedleafidentities): SPKI-SHA256-BASE64 leaf key pins.
- [Apple — NSPinnedCAIdentities](https://developer.apple.com/documentation/bundleresources/information-property-list/nspinnedcaidentities): CA/intermediate SPKI pin requirements.
- [Apple — Identity Pinning: How to configure server certificates](https://developer.apple.com/news/?id=g9ejcf8y): ví dụ Info.plist pinning được Apple giải thích.
- [Apple — Handling an Authentication Challenge](https://developer.apple.com/documentation/foundation/handling-an-authentication-challenge): URLSessionDelegate và thận trọng khi xử lý server-trust challenge.
- [Apple — URLSession](https://developer.apple.com/documentation/foundation/urlsession): HTTP networking mặc định với platform trust.

### 41.3. Standards/thực hành kiểm thử và công cụ

- [OWASP MASVS — Network Communication](https://mas.owasp.org/MASVS/): yêu cầu bảo vệ dữ liệu truyền giữa app và server.
- [OWASP MASTG — Certificate Pinning](https://mas.owasp.org/MASTG/knowledge/android/MASVS-NETWORK/MASTG-KNOW-0015/): kiến thức, test và giới hạn của pinning.
- [OpenSSL — x509](https://docs.openssl.org/master/man1/openssl-x509/): đọc public certificates/public keys.
- [OpenSSL — pkey](https://docs.openssl.org/master/man1/openssl-pkey/): public key processing và DER encoding.
- [OpenSSL — s_client](https://docs.openssl.org/master/man1/openssl-s_client/): công cụ kiểm handshake/chain trên host mình được phép quản trị.

### 41.4. Câu hỏi tự kiểm

| Câu hỏi | Đáp án ngắn |
|---|---|
| **1.** Pin match có cho phép bỏ hostname verification? | **Không**. |
| **2.** SPKI pin có phải SHA256 của toàn PEM text? | **Không**, là DER SubjectPublicKeyInfo. |
| **3.** Android pin-set cần backup vì sao? | Tránh outage khi server đổi key/cert. |
| **4.** Android debug-overrides có thể làm gì với pins? | Bỏ kiểm pins cho chain từ debug trust anchor. |
| **5.** Pinset Android hết hạn thì TLS ra sao? | TLS trust vẫn hoạt động, pinning không còn enforced. |
| **6.** iOS có sẵn declarative ATS pinning không? | **Có**, NSPinnedDomains. |
| **7.** Nếu iOS cấu hình cả leaf và CA list, điều kiện là OR hay AND? | **AND giữa hai loại**. |
| **8.** Có nên pin IdP bên thứ ba không kiểm soát key? | Cần review/rotation contract; thường tránh mặc định. |
| **9.** Chứng chỉ đổi DER nhưng cùng public key thì SPKI? | **Giữ nguyên**. |
| **10.** Wrong hostname nhưng đúng pin có được accept? | **Không**. |
| **11.** Pin mismatch có nên fallback HTTP? | **Không bao giờ**. |
| **12.** Server B cho v1/v2/v3 fixture compatible bao nhiêu? | **95%**. |
| **13.** Server C cho fixture compatible bao nhiêu? | **25%**, blocked 75%. |
| **14.** Một test self-signed untrusted fail chứng minh pinning? | **Không**, có thể fail do CA. |
| **15.** RC-02 blocked 0,8% dưới gate 1% nghĩa là đủ để release? | Chỉ **một** gate đạt; cần tất cả và approval. |

### 41.5. Khi không có test lab

Có thể soạn **threat model, NSC/ATS draft, key inventory mock, rotation table, test cases và runbook**. Nhưng không có physical/test devices, CA lab, certificate chain hợp lệ và đúng build thì **không thể gọi kết quả PASS**. Đừng tạo file chứng nhận/test log giả hoặc khuyên thử nghiệm MITM vào hệ thống không thuộc phạm vi cho phép.

## 42. Kết luận

**Thiết lập kết nối an toàn bắt đầu với HTTPS/TLS, trust chain và hostname verification; certificate pinning chỉ là lớp giới hạn danh tính server bổ sung.** Android có **Network Security Configuration** và tùy chọn **OkHttp CertificatePinner**; iOS có **App Transport Security và NSPinnedDomains**. Các cơ chế nền tảng ưu tiên hơn custom validation tự viết vì dễ kiểm, dễ duy trì và tránh lỗi bỏ qua CA/hostname.

Pinning chỉ hợp lý khi team hiểu **threat model, kiểm soát public/private key lifecycle, có backup SPKI, luyện rotation trên lab, giám sát client chưa cập nhật, xử lý proxy/IdP/CDN và fail closed mà vẫn giữ dữ liệu local an toàn**. Trong fixture FieldNotes, chuyển sang B cho **95%** client tương thích, còn chuyển quá sớm sang C chỉ còn **25%** — chứng minh rằng rotation và khả năng cập nhật app là vấn đề bảo mật quan trọng không kém dòng cấu hình pin.

Để hoàn tất một quyết định có thể tin cậy, hãy giữ nguyên thứ tự: **inventory kết nối → HTTPS/ATS/NSC đúng → mô hình đe dọa → pinning decision có chủ sở hữu → SPKI primary/backup đã xác thực → negative TLS/pin tests trên release-like binary → rotation/incident game day → monitoring và bằng chứng kiểm được**. Nếu không có đủ năng lực vận hành pin an toàn, lựa chọn **không pin nhưng duy trì TLS mặc định mạnh cùng auth/authorization/secure storage** có thể là quyết định đúng. Không đánh đổi sự tin cậy đường truyền lấy một kết nối “thành công” bằng cách vô hiệu hóa xác minh chứng chỉ.
