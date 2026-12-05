# Quản lý certificate

## 1. Tổng quan: certificate liên quan gì đến opaque access token?

Trong OAuth 2.0, **opaque access token** là một chuỗi mà Resource Server (RS) không tự đọc được claims theo format công khai như JWT. RS thường gửi token tới **Authorization Server (AS)** qua introspection (RFC 7662) để xác minh `active`, scope, audience, expiration và các metadata cần thiết. Đường truyền giữa client, RS và AS phải được bảo vệ, trong khi các triển khai có mức bảo mật cao có thể dùng **mutual TLS (mTLS)** và **certificate-bound access token** (RFC 8705).

Vì thế, quản lý certificate là công việc **vận hành vòng đời PKI**: cấp phát, lưu trữ private key, xác minh trust, phân phối, gia hạn, xoay khóa, thu hồi, giám sát và khôi phục sự cố. Một certificate hết hạn có thể làm toàn bộ introspection thất bại, dù token vẫn active trong AS. Một certificate mTLS bị thay mà không đổi token gắn certificate có thể khiến requests bị từ chối dù token còn hạn.

### 1.1. Bối cảnh bài học

Bài **Quản lý certificate** thuộc chương **Operations** của module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`. Mục tiêu module là hiểu opaque access token OAuth 2.0, phân biệt với JWT, xác thực qua introspection, scope/audience/expiry/revocation/caching và fault tolerance. Bài này tập trung vào **vòng đời certificate và key** phục vụ những luồng đó, không nhầm PKI với token lifecycle.

### 1.2. Một tình huống production

~~~text
Users -> [TLS] -> API Gateway -> Orders Resource Server
                                  |
                                  | [TLS or mTLS]
                                  v
                          Authorization Server
                         /oauth2/introspect
                         /oauth2/revoke

Partners -> [mTLS] -> Payments Resource Server
                     (cert-bound opaque token)
~~~

Giả sử AS server TLS certificate hết hạn lúc 02:00. Orders RS không thiết lập TLS tới AS, dẫn tới `introspection unavailable`. Với cache miss, RS phải **fail closed**, không được coi token active chỉ vì lỗi certificate. Nếu Payments cấp token gắn client certificate C1, đổi sang C2 mà vẫn dùng token C1 thì RS phải từ chối vì thumbprint không khớp.

### 1.3. Kết quả học tập

Sau bài, người học có thể:

1. Phân biệt server TLS certificate, client mTLS certificate, CA trust anchor và token confirmation metadata.
2. Cấu hình xác minh chuỗi chứng chỉ/hostname đúng và bảo vệ private key bằng truststore/keystore phù hợp.
3. Giải thích mTLS client authentication với AS so với mTLS proof-of-possession khi gọi RS.
4. Kiểm `cnf["x5t#S256"]` của opaque token qua introspection theo RFC 8705.
5. Lập inventory, expiry alerts, key/certificate rotation, CA rollover và rollback không tạo fail-open.
6. Vận hành ingress/proxy/service mesh mà không tin header certificate do client tự gửi.
7. Đo sự cố TLS/mTLS để phân biệt lỗi certificate với token inactive, scope thiếu hoặc AS outage.
8. Viết tests/runbook và checklist certificate operations cho production.

## 2. Bốn loại vật liệu tin cậy cần quản lý riêng

| Thành phần | Bên sở hữu private key | Bên phải xác minh | Mục đích |
| --- | --- | --- | --- |
| **AS HTTPS server certificate** | AS/reverse proxy được ủy quyền | RS OAuth client, admin console, other clients | Xác thực endpoint AS, bảo vệ introspection/revocation traffic |
| **RS HTTPS server certificate** | RS/gateway/ingress | API client, browser/workloads | Bảo vệ client→RS Bearer token, API response |
| **mTLS client certificate** | OAuth client hoặc RS workload | AS tại introspection/token endpoint, hoặc RS tại protected resource | Xác thực client và/hoặc chứng minh sở hữu key |
| **CA root/intermediate trust material** | CA operator giữ signing key, clients giữ public cert | TLS verifiers | Xây chain-of-trust; không phải per-service private key |

Ngoài ra, một triển khai có thể dùng JWT signing keys, DPoP keys, event-signing keys, encryption keys. Chúng **không tự nhiên là X.509 TLS certificate**, không nên quản lý như cùng một vật liệu.

### 2.1. Certificate khác private key

Một certificate X.509 chứa public key, subject/SAN, issuer, validity, serial number, extensions và chữ ký CA. **Private key** tương ứng chứng minh sở hữu key. Public certificate thường có thể chia sẻ theo chính sách; private key phải được bảo vệ, không để trong Git, log, container image hoặc chat/ticket.

~~~text
AS certificate (public) -- presented to RS during TLS handshake
AS private key         -- used by AS TLS endpoint; never sent to RS
CA trust anchor        -- installed/approved at RS to validate server chain

RS mTLS client certificate -- presented to AS when AS requests client auth
RS mTLS private key         -- signs TLS handshake proof, remains with RS
~~~

### 2.2. Truststore khác keystore

- **Keystore**: thường chứa private key + certificate chain cho identity mà workload **sở hữu**; ví dụ PKCS#12 hoặc JKS theo runtime.
- **Truststore**: thường chứa public CA certificates/anchors hoặc explicitly trusted certificates dùng để **xác minh peer**.
- **PKCS#12**: container chuẩn được Java hỗ trợ; có thể chứa cả keys và certificates nhưng vai trò keystore/truststore vẫn khác nhau.
- **Secret manager/HSM/KMS**: hệ thống quản lý, bảo vệ hoặc thực hiện crypto bằng keys; khả năng TLS key integration phụ thuộc provider.
- **Trust-on-first-use (TOFU)** và `trustAll` không thay CA validation đúng cho OAuth token traffic.

Một certificate mTLS đang hợp lệ **không tự chứng minh token OAuth có scope/audience hợp lệ**.

### 2.3. Mapping trust boundary

~~~mermaid
flowchart LR
    C[OAuth client] -->|Bearer token via HTTPS| G[Trusted API Gateway]
    G -->|Protected downstream channel| R[Resource Server]
    R -->|TLS with AS hostname validation| A[Authorization Server]
    A --> D[(Authoritative Token Store)]
    C -->|Optional mTLS certificate| G
    A -->|RFC 7662 metadata| R
    R --> P[Authorization policy]
~~~

Mỗi mũi tên cần chủ thể xác minh danh tính peer, policy trust và cách ứng xử khi không thể xác minh. Không coi nội bộ network là đáng tin một cách mặc định.

### 2.4. Bảng “thứ gì thất bại thì điều gì hỏng?”

| Sự cố | Kết quả trực tiếp | Không có nghĩa |
| --- | --- | --- |
| AS HTTPS certificate expired | RS không nên tin TLS session với AS | User token đã revoked |
| RS HTTPS cert expired | OAuth client không kết nối RS an toàn | AS token store đã down |
| RS mTLS client cert rejected by AS | AS caller authentication thất bại | User access token inactive |
| Client certificate mismatch with bound token | RS từ chối proof-of-possession | Access token hết hạn |
| CA root missing in truststore | Peer chain không được xác minh | Certificate chắc chắn bị tấn công |
| TLS hostname mismatch | TLS peer identity sai contract | Có thể tắt hostname verification |
| Opaque token `active:false` | Token không active cho caller/context | TLS certificate đã hết hạn |
| Token active nhưng thiếu scope | Authorization deny | mTLS handshake sai |

## 3. HTTPS cho introspection và revocation: không chỉ “có TLS”

### 3.1. Luồng introspection

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <resource-server-test-credential>
Content-Type: application/x-www-form-urlencoded

token=synthetic-opaque-access-token
~~~

Client của AS (thường chính RS) cần bảo vệ **raw opaque Bearer token trong request body** và RS caller credentials trong `Authorization`. Dùng TLS có xác thực peer đúng; không gửi tới endpoint do client header/user input quyết định.

### 3.2. Xác minh server certificate

TLS client cần kiểm ít nhất:

1. Certificate chain nối tới trusted root/approved intermediate theo policy.
2. Certificate đang trong validity interval với clock đúng.
3. Peer hostname khớp SAN DNS/IP của URL thực gọi.
4. Signature/key algorithms và EKU phù hợp chính sách TLS stack.
5. Peer certificate không vi phạm các constraints/policy của trust configuration.
6. Certificate revocation status được xử lý theo PKI policy/threat model, không giả định thư viện tự làm đầy đủ.
7. Redirect/failover không đưa token/Basic credentials tới untrusted origin.

**Hostname verification khác CA chain validation.** Một certificate được CA tin cậy ký nhưng SAN là `evil.example.com` không hợp lệ cho `auth.example.com`.

### 3.3. Vì sao không được dùng trust-all?

Sai:

~~~java
// Anti-pattern: do not use in production or security integration tests.
TrustManager[] trustAll = { /* accepts every peer certificate */ };
HostnameVerifier alwaysTrue = (hostname, session) -> true;
~~~

Điều này cho phép MITM giả AS, lấy token/RS caller secret hoặc trả `{"active":true}` cho token bất kỳ. Khi TLS certificate production lỗi, giải pháp đúng là khôi phục certificate/chain/CA và rollout truststore an toàn, **không hạ cấp xác minh**.

### 3.4. TLS policy

Chọn TLS versions/cipher suites phù hợp hiện trạng nền tảng và tiêu chuẩn tổ chức (thường TLS 1.2/1.3 với modern cryptography). Tránh protocol/cipher đã deprecated, compression/insecure renegotiation và weak signature/key profiles. Sử dụng client library có bảo trì, không tự viết TLS implementation.

### 3.5. Redirect và egress

Introspection HTTP client không nên follow redirect tới third-party site kèm header Basic/form token. Cấu hình fixed trusted AS endpoint(s), hostname verification, egress allowlisting và không truyền raw token trong query string. Một proxy trả login HTML 200 cũng **không** được coi là introspection `active:true`.

### 3.6. Mốc lỗi cần audit

Khi TLS handshake lỗi, log cấu trúc:

~~~json
{
  "event": "oauth.introspection.transport_failure",
  "resource_server": "orders-api",
  "as_id": "commerce-as",
  "failure_class": "TLS_HOSTNAME_MISMATCH",
  "server_identity": "auth.example.com",
  "request_id": "req-test-100",
  "result": "VERIFICATION_UNAVAILABLE"
}
~~~

Đây là event ví dụ; không log raw token, Basic secret, keystore password, full PEM private key hoặc stack trace mang request body. **VERIFICATION_UNAVAILABLE không bằng REVOKED.**

## 4. OAuth 2.0 mTLS client authentication khác Bearer token

### 4.1. mTLS là gì?

Trong mutual TLS, không chỉ client kiểm server certificate; server còn yêu cầu và xác minh **client certificate** qua TLS handshake. Client chứng minh sở hữu private key tương ứng bằng cơ chế TLS. Đối với OAuth 2.0, RFC 8705 tiêu chuẩn hóa mTLS client authentication và certificate-bound access tokens.

Có hai ngữ cảnh quan trọng:
 
- **RS hoặc OAuth client → AS**: gọi token/introspection/revocation endpoint bằng một registered OAuth client credential; client cert có thể dùng làm client authentication method theo cấu hình AS.
- **OAuth client → RS**: trình client cert tại TLS endpoint được RS tin cậy, có thể chứng minh ownership gắn với access token `cnf.x5t#S256`.

Một workload có thể dùng **certificate khác nhau** cho hai đường này. Không mặc định certificate RS dùng để introspect AS chính là certificate của user/client trình RS.

### 4.2. Hai phương thức mTLS OAuth trong RFC 8705

- `tls_client_auth`: AS xác minh certificate chain và đối chiếu registered subject DN/SAN constraints với OAuth client metadata. Metadata có thể gồm `tls_client_auth_subject_dn` hoặc SAN DNS/URI/IP/email profile.
- `self_signed_tls_client_auth`: certificate self-signed/public key được đăng ký theo cơ chế phù hợp; **không** có nghĩa tắt TLS server validation toàn cục hoặc chấp nhận mọi self-signed peer.

Cách đăng ký, key identifier, certificate presentation và trust anchors phụ thuộc AS/profile. Không chỉ xem header `X-Client-Cert` mà cho qua client authentication.

### 4.3. AS metadata và mTLS endpoint alias

RFC 8705 cho phép metadata `mtls_endpoint_aliases` để định nghĩa endpoints dùng mTLS riêng. Client phải dùng đúng AS endpoint đã đăng ký, đúng hostname và trust; không tự thay hostname/port rồi bỏ qua TLS validation.

~~~json
{
  "issuer": "https://auth.example.com",
  "mtls_endpoint_aliases": {
    "token_endpoint": "https://mtls.auth.example.com/oauth2/token",
    "revocation_endpoint": "https://mtls.auth.example.com/oauth2/revoke",
    "introspection_endpoint": "https://mtls.auth.example.com/oauth2/introspect"
  }
}
~~~

Đây là metadata minh họa, không tự giả định mọi AS publish ba aliases trên.

### 4.4. Client authentication ≠ authorization

AS TLS handshake thành công và xác định `client_id=orders-rs` mới là **client authentication**. AS vẫn phải xác minh client đó **có quyền introspect token/audience cụ thể không**. Một RS gọi introspection với cert hợp lệ cho Payments có thể bị từ chối nếu token chỉ dành Orders.

### 4.5. Scope, audience và time vẫn bắt buộc

Một cert đúng cũng không sửa được `active:false`, expired token, wrong `aud` hoặc missing `scope`. Certificate authentication chỉ giải một phần threat model, không thay chính sách OAuth token.

### 4.6. Không chia private key giữa các workloads

Nếu Orders, Payments và Reports cùng private key/certificate client để “dễ cấu hình”, compromise một pod có thể cho phép impersonate mọi workload. Dùng per-client/per-service identity, registration, CA policy và key rotation tương ứng; mTLS không tạo isolation nếu mọi người dùng chung một identity.

## 5. Certificate-bound opaque access token theo RFC 8705

### 5.1. Tại sao cần sender-constrained token?

Một opaque access token dùng kiểu **Bearer thuần** có thể bị kẻ tấn công sử dụng khi chuỗi token bị lộ, nếu token còn hợp lệ và không có thêm ràng buộc. Với **certificate-bound token**, AS gắn token với certificate của bên được phép sử dụng. RS chỉ chấp nhận request khi token hợp lệ **và** TLS client đã chứng minh sở hữu private key của đúng certificate đó.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client with cert C1
    participant AS as Authorization Server
    participant RS as Resource Server
    C->>AS: Request token under authorized AS policy
    AS-->>C: Opaque token T1 bound to certificate C1
    C->>RS: HTTPS/mTLS request with T1 and cert C1
    RS->>AS: Introspect T1 with RS caller credentials
    AS-->>RS: active=true, cnf.x5t#S256=thumbprint(C1)
    RS->>RS: Verify TLS peer cert thumbprint and token metadata
    RS-->>C: Authorized response if all checks pass
~~~

**Hai việc tách biệt:** AS có thể cấp token theo một grant và cấu hình binding; RS xác minh token qua introspection đồng thời ràng buộc certificate trình ở *protected resource request*. Việc token được certificate-bound không đồng nghĩa AS bắt buộc dùng chính certificate ấy để xác thực OAuth client ở mọi endpoint; hãy theo exact AS registration/profile.

### 5.2. Confirmation metadata trong introspection

Một response RFC 7662 có thể mang extension `cnf` theo RFC 8705:

~~~json
{
  "active": true,
  "client_id": "partner-app",
  "sub": "partner-service",
  "iss": "https://auth.example.com",
  "aud": ["https://api.example.com/payments"],
  "scope": "payments.read",
  "exp": 1893456000,
  "cnf": {
    "x5t#S256": "vH3ExampleSyntheticCertThumbprint"
  }
}
~~~

Giá trị `x5t#S256` trong ví dụ là **placeholder**, không phải thumbprint hợp lệ để so sánh cryptographic. Trong thực tế đây là Base64URL (không padding) của SHA-256 hash trên **DER encoding của toàn bộ X.509 leaf certificate**, không phải hash riêng public key/SPKI, CA chain, subject string hay serial number.

### 5.3. RS phải xác minh những gì?

Tối thiểu:

1. Request tới protected resource đi qua TLS endpoint đã xác minh **client certificate thực tế**, theo trust contract.
2. RS có evidence peer thực sự sở hữu private key của certificate (TLS handshake), không chỉ header do attacker đưa vào.
3. RS introspect opaque T1 qua AS tin cậy, nhận `active:true`.
4. AS response có required `cnf["x5t#S256"]` và kiểu dữ liệu hợp lệ theo profile.
5. RS tính SHA-256/DER leaf certificate của **caller tới resource endpoint**, so exact với expected thumbprint.
6. RS kiểm issuer, audience, scope, expiration/not-before và authorization rules.
7. Khi mọi điều kiện đạt mới tạo/cho dùng principal; token state cache không làm bỏ qua certificate check cho mỗi request.

**Cực kỳ quan trọng:** certificate RS dùng để kết nối **tới AS introspection endpoint** là certificate của RS caller; không phải certificate cần đem so với `cnf.x5t#S256` của token do user/partner trình cho RS.

### 5.4. Công thức

Đặt `C` là leaf X.509 certificate trình trong mTLS protected resource request:

\[
\operatorname{thumbprint}(C)=
\operatorname{BASE64URL\_NO\_PAD}\big(
\operatorname{SHA256}(\operatorname{DER}(C))
\big).
\]

RS chỉ accept khi:

\[
\text{validToken}(T)\land
\text{validCertificate}(C)\land
\bigl[\operatorname{thumbprint}(C)=\operatorname{cnf}_{T}(\text{x5t\#S256})\bigr]
\land\text{policyAllows}(T,\text{request}).
\]

Không coi thumbprint equality là đầy đủ nếu TLS certificate validation/ownership chưa xảy ra.

### 5.5. Java helper tính x5t#S256

~~~java
import java.security.MessageDigest;
import java.security.cert.X509Certificate;
import java.util.Base64;

public final class CertificateThumbprints {
    private CertificateThumbprints() {}

    public static String sha256DerBase64Url(X509Certificate peer)
            throws Exception {
        byte[] der = peer.getEncoded(); // Full leaf cert DER, not SPKI.
        byte[] digest = MessageDigest.getInstance("SHA-256").digest(der);
        return Base64.getUrlEncoder()
            .withoutPadding()
            .encodeToString(digest);
    }
}
~~~

Đây là helper tính public certificate fingerprint, **không tự xác minh TLS peer, chain, hostname, EKU hay token**. Thực tế cần kết nối helper với authenticated TLS client certificate do trusted ingress/container đưa vào và fail closed khi evidence thiếu.

### 5.6. Sai lầm phổ biến

| Sai | Vì sao nguy hiểm | Đúng hơn |
| --- | --- | --- |
| Chỉ kiểm `active:true` | Bỏ sender constraint | Verify `cnf.x5t#S256` mỗi request |
| So thumbprint của AS HTTPS cert | Sai peer identity | So leaf cert của OAuth client tới RS |
| So public key/SPKI fingerprint | Không phải RFC 8705 certificate thumbprint | SHA-256 toàn bộ DER cert |
| Chỉ so certificate serial | Không globally unique, sai binding | SHA-256 DER cert |
| Lấy certificate từ header công khai | Client có thể spoof | Trusted TLS container/gateway-authenticated metadata |
| Có `cnf` nhưng parser không nhận | Dễ downgrade thành Bearer | Reject unsupported binding profile |
| Certificate khớp nhưng token expired | Bỏ time policy | Enforce `exp` và all token rules |
| Cache `active:true` và bỏ mTLS ở request sau | Cho phép dùng token stolen | Enforce proof trên mọi request |

### 5.7. Rotate certificate làm token binding thay đổi

**Thay leaf certificate C1 bằng C2 thường thay `x5t#S256`**, kể cả khi C2 sử dụng cùng public/private key nhưng được cấp lại (DER bytes khác). Các tokens bound với C1 **không tự chuyển** sang C2. Cần cấp token mới bound với C2 và thay đổi phía client/RS theo rollout có kiểm soát.

Không tự sửa response `cnf` từ AS hoặc cho phép thumbprint C1/C2 “tùy ý” ở RS. Token chỉ được binding theo confirmation metadata do AS phát và policy được phê duyệt.

## 6. TLS termination ở gateway/service mesh: ai thực sự thấy client certificate?

### 6.1. Direct mTLS tại RS

~~~text
Partner --TLS with client cert C1--> Payments RS TLS listener
                                  |
                                  -> peer certificate C1 from verified TLS
                                  -> introspection T1 gives cnf(C1)
                                  -> compare C1 thumbprint and authorize
~~~

Trong mô hình này, RS/TLS runtime trực tiếp truy cập verified peer certificate; trust chain/identity và token proof có thể được kiểm tại RS.

### 6.2. TLS terminate tại gateway

~~~text
Partner --mTLS cert C1--> API Gateway --mTLS cert G1--> Payments RS
                              |
                              -> verified C1 at gateway
                              -> secure assertion of C1 identity/thumbprint
                                  to Payments RS
~~~

**Payments RS có thể chỉ thấy gateway cert G1**, không thấy original partner cert C1. Nếu RS lấy G1 so với `cnf(C1)` sẽ reject hợp lệ; nguy hiểm hơn, nếu chỉ tin `X-Client-Cert` header do partner tự gửi, attacker có thể impersonate binding.

### 6.3. Yêu cầu với certificate forwarding

Nếu thiết kế chọn gateway thực thi proof rồi truyền assertion tới RS, cần:

- Gateway **tự xác minh** TLS client chain/ownership và AS token binding ở policy enforcement point có thẩm quyền; hoặc truyền certificate evidence an toàn để RS verify.
- Strip/overwrite các incoming headers mang certificate/thumbprint từ client bên ngoài.
- Chỉ cho authenticated gateway gọi RS; dùng mTLS/internal network policy và authorization riêng.
- Truyền certificate/thumbprint qua cơ chế được xác thực, có bảo vệ integrity/audience/freshness, chống replay/spoof.
- Binding của assertion với request/token/method/path theo architecture, nếu không có thể mix-up giữa requests.
- RS không coi missing proof assertion là “không cần mTLS”; fail closed ở routes cần certificate binding.
- Có integration test với request header giả và gateway bypass path.

Một plain HTTP header trong internal LAN **không tự là trust evidence**. Một service mesh sidecar certificate là workload identity của proxy, không đồng nghĩa original end-user/partner certificate.

### 6.4. Mô hình nên chọn?

| Mô hình | Ưu điểm | Rủi ro/chi phí |
| --- | --- | --- |
| RS trực tiếp mTLS | Ranh giới chứng chỉ rõ | RS quản lý listener/cert/trust, load balancer phức tạp |
| Gateway enforce toàn bộ token+cert | Centralized checks | Gateway phải làm enforcement đúng; RS tin delegated auth context |
| Gateway verify cert, RS verify token binding | Tách responsibility | Secure authenticated context propagation, no spoof |
| Service mesh mTLS chỉ giữa pods | Workload isolation | **Không** chứng minh caller ngoài mesh giữ certificate C1 |

Quyền “ai xác minh cái gì” phải được ghi rõ trong security architecture, tests và operations ownership.

### 6.5. Redirect/SNI và hostname

Với AS HTTPS/mTLS, SNI/URL hostname, truststore và registered endpoint alias phải nhất quán. Chuyển từ `auth.example.com` sang `mtls.auth.example.com` đòi xác minh SAN đúng của certificate **mới**, không tắt hostname verification khi dùng endpoint alias.

## 7. PKI, certificate chain, keystore và truststore

### 7.1. Certificate chain

Một TLS peer có thể gửi:

~~~text
Leaf certificate: auth.example.com
  -> Intermediate CA: Org Issuing CA 2026
  -> Root CA: Org Root CA
~~~

Verifier phải có trusted root/anchor theo policy, kiểm chain constraints và hostname. Server thường gửi leaf+intermediates, không nhất thiết gửi root. **Có root ở truststore mà thiếu intermediate trên đường TLS** có thể vẫn làm validation fail tùy client/path building.

### 7.2. Các thuộc tính X.509 cần kiểm

| Thuộc tính | Ý nghĩa vận hành |
| --- | --- |
| `Subject Alternative Name (SAN)` | DNS/IP/URI identity; HTTPS hostname match |
| `Not Before / Not After` | Thời gian hợp lệ, cần clock đúng |
| `Issuer` | CA/intermediate phát hành |
| `Serial Number` | Identifier trong CA domain, hỗ trợ CRL |
| `Subject DN` | Identity metadata; không chỉ dựa CN |
| `Key Usage / Extended Key Usage` | serverAuth/clientAuth theo profile |
| `Basic Constraints` | CA vs end-entity certificate |
| `Certificate Policies` | Ràng buộc CA/enterprise trust policies |
| `Signature Algorithm` | Đúng crypto baseline |
| `SPKI / Public key algorithm` | RSA/ECDSA/... theo TLS stack/client compatibility |
| `Authority/Subject Key Identifier` | Hỗ trợ chain building |
| `CRL Distribution Points / AIA` | Phương tiện thu thập status/chain theo PKI |

**Kiểm RFC 5280/TLS verifier theo thư viện chuẩn**, không tự xác minh chain bằng so chuỗi Subject/Issuer.

### 7.3. PKCS#12 trên Java

Ví dụ key alias inventory bằng keytool (chỉ ở môi trường đã phân quyền):

~~~bash
keytool -list -v \
  -keystore /secure/certs/rs-client.p12 \
  -storetype PKCS12
~~~

Không để passwords trên command line hoặc console history; chú ý keytool có thể prompt password. Certificate chain/public details có thể xuất ra logs nhưng vẫn cần data classification. **Không xuất private key ra text** để gửi qua ticket/Slack.

### 7.4. Kiểm public certificate bằng OpenSSL

~~~bash
openssl x509 -in as-server-cert.pem -noout -text
openssl x509 -in as-server-cert.pem -noout -dates
openssl x509 -in as-server-cert.pem -noout -fingerprint -sha256
~~~

OpenSSL fingerprint hiển thị dạng hex có dấu hai chấm; `cnf.x5t#S256` cần Base64URL của hash trên DER certificate, **không copy nguyên chuỗi hex hiển thị**.

Một kiểm tra endpoint:

~~~bash
openssl s_client -connect auth.example.com:443 \
  -servername auth.example.com \
  -showcerts -verify_return_error
~~~

Chạy với đúng trusted CA options và network/port đã phê duyệt. Output có chain và verify status **không thay toàn bộ client app behavior**; cần end-to-end Spring HTTP client test với truststore/SNI thực tế. Không paste secrets hoặc real token vào lệnh.

### 7.5. Private key storage

- PKCS#12/JKS file chỉ khi filesystem permissions/volume encryption/secret rotation thích hợp.
- KMS/HSM/Vault/PKCS#11 nếu risk/throughput/vendor integration hỗ trợ.
- Không embed private key trong container image, Git, Helm values plaintext hoặc application.yml.
- Tách key của AS server, RS caller, partner client và event signing.
- Audit key access/usage nếu platform cho phép.
- Không dùng dev self-signed certificate làm trust-all production baseline.

### 7.6. Java truststore configuration là một phần của TLS client

Một JVM có thể dùng default truststore, custom application truststore hoặc trust manager của một HTTP client riêng. Tạo `truststore.p12` **không đồng nghĩa** Spring RestClient/WebClient đang sử dụng nó. Cần xác định TLS stack thực sự gọi AS introspection (JDK HttpClient, Apache HttpClient, Reactor Netty, ingress proxy...) và kiểm runtime trust context bằng integration test.

## 8. Certificate inventory: prerequisite của vận hành

### 8.1. Đừng bắt đầu từ ngày hết hạn

Một inventory cần cho biết:

- **Owner**: đội chịu trách nhiệm cấp phát/rotation/incident.
- **Role**: AS HTTPS, RS HTTPS, AS caller mTLS, client→RS binding, CA root/intermediate.
- **Identity**: SAN/registered OAuth client ID, issuer, tenant/environment.
- **Location**: load balancer, ingress, gateway, Kubernetes secret, Java keystore, HSM.
- **Private key custodian**: key rotation/access control location, không ghi key value.
- **Trust dependencies**: ai dùng certificate/CA này để kết nối.
- **Validity**: notBefore/notAfter, expected renewal lead time.
- **Binding**: có tokens gắn leaf `x5t#S256` không; max lifetime.
- **Rotation**: automation/manual steps, reload mechanism, rollback plan.
- **SLO**: alert, service-level availability, change owner.
- **Audit**: approved CSR/certificate issuance, deploy, validation evidence.

### 8.2. Sanitized inventory record minh họa

~~~yaml
certificate_id: cert-orders-rs-caller-prod
environment: production
purpose: oauth2-introspection-mtls-client
owner_team: identity-platform
service: orders-api
oauth_client_registration: orders-rs
issuer_id: commerce-as
certificate_subject_san: spiffe://company.example/orders/production
key_reference: vault-path-id-not-a-secret
store_type: PKCS12-or-PKCS11
trust_profile: commerce-as-client-auth
not_before: "2030-03-01T00:00:00Z"
not_after: "2030-06-01T00:00:00Z"
renewal_lead_days: 30
reload_capability: tested-restart-required
bound_access_tokens: false
rotation_runbook: approved-runbook-id
last_rotation_change: change-12345
~~~

Mọi giá trị là giả lập. Không commit production key path/password nếu đó là thông tin nhạy cảm cần hạn chế; inventory nội bộ cũng phải có RBAC và retention. SAN ở ví dụ được chọn minh họa, phải khớp AS registration/trust policy thật.

### 8.3. Mapping phụ thuộc ngược

Một cert AS server đổi có thể ảnh hưởng:
 
~~~text
Commerce AS TLS certificate
 -> Orders RS introspection HTTP client trust
 -> Payments RS token/introspection/revocation client
 -> Partner service token endpoint client
 -> AS monitoring/checks and gateway routing
~~~

Một cert client mTLS đổi có thể ảnh hưởng AS registration; một cert leaf bound với access tokens đổi có thể ảnh hưởng **toàn bộ tokens gắn C1**. Inventory phải biểu thị dependencies trước khi rollout.

### 8.4. Quản lý theo lớp môi trường

- Dev/test: CA/test certs riêng, không share production private keys.
- Staging: gần production policy để test rotation/expiry/failure, dữ liệu synthetic.
- Production: issuance/rotation có approvals, canary/observability/rollback.
- Disaster recovery: trust roots/keystores/secret stores và revocation state được sao lưu/khôi phục có kiểm soát.

Không dùng “staging accepts any certificate” làm template cho production.

### 8.5. Sơ đồ vòng đời

~~~mermaid
flowchart TD
    I[Inventory and risk profile] --> K[Generate/protect private key]
    K --> C[CSR and issuer policy]
    C --> A[Issue X.509 certificate]
    A --> V[Validate SAN chain EKU and registration]
    V --> D[Deploy key and trust changes]
    D --> O[Monitor expiry failures and usage]
    O --> R{Rotate needed?}
    R -->|Renewal / policy| N[Stage new cert/key and overlap]
    R -->|Compromise| X[Contain, revoke and rotate]
    N --> T[Test TLS, mTLS and bound tokens]
    T --> P[Cut over and retire old safely]
    P --> O
    X --> T
~~~

Certificate “đang còn hạn” **không đảm bảo** private key không bị lộ, CA không mất trust, SAN đúng hoặc AS registration vẫn chấp nhận.

## 9. Cấp phát và onboarding certificate có kiểm soát

### 9.1. Xác định identity trước khi tạo CSR

Trước khi cấp phát certificate cần trả lời:

1. Certificate phục vụ **server TLS** hay **client mTLS**?
2. Identity là DNS SAN, URI SAN, IP SAN hay subject DN theo registration/policy nào?
3. Public CA, internal PKI hay self-signed profile có kiểm soát sẽ xác thực identity?
4. Ai tạo/giữ private key? Key exportable hay HSM-managed?
5. Algorithm, key size/curve, signature, EKU/KeyUsage và validity đáp ứng crypto baseline nào?
6. Có tokens gắn `x5t#S256` của leaf certificate không?
7. RS/AS clients nào cần trust issuer root/intermediate?
8. Issuance, renewal, revocation được phê duyệt và audit ở đâu?

Không dùng CN tùy ý làm DNS rồi giả định hostname verifier sẽ chấp nhận. Hiện đại cần SAN hợp lệ.

### 9.2. Issuance workflow

~~~text
Identity and OAuth registration approved
 -> Custodian generates/protects private key
 -> CSR contains public key and approved identity fields
 -> CA validates authorization/policy and issues certificate
 -> Verify SAN, chain, EKU, validity and algorithm
 -> Associate certificate with OAuth client registration if needed
 -> Install key/chain via secret platform
 -> Update trust anchors and peers as required
 -> Run TLS/mTLS/OAuth integration checks
 -> Record issuance and deployment evidence
~~~

CSR không cho workload quyền tự xin SAN của service khác. CA issuer/controller phải enforce allowed identities, ngăn một app tự yêu cầu cert cho `auth.example.com` hoặc `payments-rs` trái phép.

### 9.3. mTLS registration đồng bộ

Ví dụ:
 
~~~text
OAuth client_id      = orders-rs
Client auth method   = tls_client_auth
Allowed URI SAN      = spiffe://corp.example/orders/prod
Allowed issuing CA   = Org Workload CA
Caller authorization = introspect Orders tokens only
~~~

Certificate từ đúng CA nhưng SAN là Payments không trở thành Orders chỉ vì TLS handshake thành công. AS phải xác minh registered identity và caller authorization.

### 9.4. Enrollment khác token authorization

Cấp certificate đúng cho OAuth client chỉ bảo đảm một phương thức client authentication; AS vẫn phải kiểm client có quyền introspect/token/revoke theo resource/scope/policy. RS vẫn kiểm OAuth access token và business ACL.

### 9.5. Validation sau triển khai

- TLS handshake đúng hostname/SNI và trust chain.
- AS nhận dạng đúng OAuth client ID với mTLS caller cert.
- Certificate invalid/unregistered bị từ chối.
- Introspection response `active:true/false` phân loại đúng.
- AS HTTP 401 do cert caller không bị báo user token revoked.
- Certificate-bound token hợp lệ với C1 được RS chấp nhận; dùng C2 khác bị reject.
- Logs/metrics không chứa PEM private key, raw token hoặc credentials.

### 9.6. Audit cấp phát

~~~json
{
  "event_type": "CERTIFICATE_ISSUED",
  "certificate_ref": "certref:orders-prod-2030-07",
  "purpose": "OAUTH_MTLS_CLIENT_AUTH",
  "service": "orders-api",
  "issuer_policy": "workload-ca-v4",
  "key_custodian": "managed-secret-platform",
  "change_id": "CHG-1007",
  "result": "VALIDATED"
}
~~~

Event là minh họa, không chứa private key/password. Certificate identity/serial public vẫn có thể là metadata cần hạn chế quyền nếu lộ topology.

## 10. Giám sát hạn certificate và chủ động gia hạn

### 10.1. Phải đo đủ chain và đủ endpoint

Theo dõi:

- AS HTTPS server leaf ở public/internal endpoints.
- RS/gateway HTTPS server leaf.
- RS/OAuth client certificate dùng tới AS token/introspection/revoke.
- End-user/partner mTLS client cert dùng tại RS.
- Internal CA root/intermediate validity.
- Truststore version của từng RS, AS, gateway và sidecar.
- OAuth client registration SAN/DN constraints.
- Tokens còn active bị bound với leaf C1 gần hết hạn.

Chỉ đo certificate của load balancer public mà bỏ qua internal AS cert khiến outage đến âm thầm.

### 10.2. Lịch cảnh báo mẫu

Các mốc là **ví dụ để lập runbook**, không phải quy tắc bắt buộc:

| Thời gian còn lại | Tác vụ |
| --- | --- |
| 60 ngày | Inventory, contact owner, validate dependencies |
| 30 ngày | Issue new cert/approve change |
| 14 ngày | Canary trust/registration/rollback rehearsal |
| 7 ngày | Escalate nếu chưa deployed |
| 3 ngày | High-priority on-call |
| 1 ngày | Critical alert/prevention |
| Expired | Security incident; fail closed, restore trusted cert |

Với certificates ngắn hạn (vài giờ/ngày), thresholds phải dựa trên lifetime/automation cadence; không áp lịch 60 ngày một cách máy móc.

### 10.3. Secret đã update nhưng TLS listener vẫn cũ

Một Kubernetes Secret chứa C2 **không chứng minh** JVM/ingress dùng C2. Đo separately:

~~~text
cert_inventory_not_after
cert_secret_version_deployed
tls_handshake_served_leaf_fingerprint
tls_handshake_served_not_after
tls_client_identity_selected
trust_bundle_generation_applied
last_successful_oauth_introspection
~~~

Nếu runtime cần restart/recreate SSLContext, Secret rotation đơn lẻ chưa đủ.

### 10.4. Metrics đề xuất

~~~text
tls_certificate_seconds_until_expiry{service,role,region}
tls_certificate_rotation_success_total{service,role}
tls_handshake_failures_total{service,reason,peer_class}
tls_peer_identity_rejections_total{service,reason}
oauth_mtls_client_auth_failures_total{as,caller_class}
oauth_cert_bound_token_rejections_total{rs,reason}
tls_trust_bundle_generation{service,region}
~~~

Đây là metrics **do triển khai instrument**, không phải mặc định Spring có hết. Labels nên low-cardinality, không chứa raw token/PEM, subject PII hoặc fingerprint per request.

### 10.5. Hai lớp health probes

- **TLS-only:** xác minh certificate đang served, hostname/SNI, chain, expiry, trust.
- **OAuth integration:** synthetic, low-privilege client/token thử fresh introspection AS và RS semantics.

TLS probe xanh chưa chứng minh OAuth client registration còn đúng; OAuth probe cache HIT có thể che AS TLS outage. Test fresh backchannel khi mục tiêu là chứng minh AS còn hoạt động.

### 10.6. Clock và escalations

Certificate validity phụ thuộc thời gian. Nếu pod clock lệch, certificate có thể bị “not yet valid” hoặc “expired” sai. Sửa time synchronization, không mở rộng acceptance để chấp nhận expired cert. Inventory phải có owner, on-call và fallback contacts. AS server cert outage có thể tác động nhiều RS; mTLS cert của Orders có thể chỉ ảnh hưởng một caller.

## 11. Rotate AS/RS HTTPS server certificate và CA trust

### 11.1. Planned leaf renewal khi CA không đổi

Kịch bản AS `auth.example.com` leaf C1 sắp hết hạn, CA vẫn trusted:

~~~text
T-30d: Generate separate key K2 and issue C2 with approved SAN.
T-14d: Validate chain, EKU, validity and SNI in staging/canary.
T-7d : Update AS listener/ingress secret via controlled rollout.
T-6d : Check all regions serving C2 and RS introspection succeeds.
T-2d : Verify C1 no longer in use, retire under approved procedure.
T0   : C1 expires; no trusted client still needs C1.
~~~

Browser test thành công không chứng minh các JVM RS khác/truststores tin chain C2. Phải kiểm từ từng region/runtime và certificate thực đang được phục vụ.

### 11.2. Intermediate CA mới

Server thường gửi leaf và intermediates cần thiết; root thường nằm ở client truststore. Nếu C2 issuer là intermediate mới, chain có thể fail dù root CA còn trusted nếu server thiếu chain. Kiểm exact served chain, không sửa bằng trust-all.

### 11.3. Root/CA rollover: trust-first

~~~text
Stage A: Distribute CA_new to authorized RS/client truststores.
Stage B: Verify CA_old+CA_new anchors loaded in all regions.
Stage C: Deploy server C2 issued by CA_new to AS endpoints.
Stage D: Canary fresh introspection/token calls from each RS runtime.
Stage E: Remove CA_old only when no dependencies remain.
~~~

Deploy C2 trước khi RS trust CA_new gây outage; xóa CA_old quá sớm làm các clients còn dùng C1 fail. **Trust overlap có end date và limited scope**. Nếu CA_old bị compromise, không tiếp tục trust CA_old chỉ để giữ availability.

### 11.4. Public CA và internal PKI

- Public AS certificate có public trust chain; vẫn phải giám sát JVM truststores/chain/hostname.
- Internal PKI cần phân phối roots/intermediates/trust policy đến services và disaster recovery.
- Leaf certificate pinning có thể làm C2 renewal fail dù CA trusted. Nếu pinning là yêu cầu bảo mật, backup pins và rollover phải chuẩn bị trước, không tắt hostname verification để qua lỗi.

### 11.5. Rollback HTTPS cert chỉ khi C1 đáng tin

Có thể rollback khi C1 chưa expired, revoked, compromised; clients vẫn trust C1 và change được phê duyệt. Nếu private key C1 đã lộ hoặc CA bị compromise, **không rollback C1**. Khôi phục bằng certificate/key mới và contain incident.

### 11.6. Renewal không tự revoke token

AS đổi HTTPS cert không nhất thiết đổi token state. Nếu RS không kết nối TLS tới AS do rotation lỗi, trạng thái token là **verification unavailable**, không mặc định `active:false` và không được fail-open.

## 12. Rotate mTLS client certificate dùng với AS

### 12.1. Các phụ thuộc cần đồng bộ

Nếu `orders-rs` dùng C1 để authenticate khi gọi AS introspection:

~~~text
Orders workload K1/C1
  -> AS mTLS client authentication registration
  -> AS endpoint trust and caller authorization policy
  -> Spring HTTP client SSLContext and connection pool
  -> Orders pods, regions and secret reload
~~~

Phải phối hợp PKI, AS client registration, service owners và SRE.

### 12.2. Planned overlap C1→C2

1. Generate key K2 và issue C2 theo registered client identity constraints.
2. Verify AS chấp nhận C2; nếu hỗ trợ, cho dual-cert overlap có kiểm soát.
3. Canary Orders instance dùng C2 thiết lập **fresh mTLS handshake** tới AS.
4. Verify AS xác thực đúng OAuth caller và cho introspect đúng resource.
5. Rollout C2 theo region/pod, reload SSLContext/connection pool đúng runtime.
6. Monitor client certificate actually selected, TLS handshake và AS caller auth.
7. Khi tất cả pods dùng C2, remove C1 trong approved retirement window.
8. Revoke/retire C1 key theo PKI policy, ghi audit và owner approval.

**Không phải mọi AS hỗ trợ hai certificates đồng thời cho một client registration.** Khi không hỗ trợ, cần blue-green client registrations, song song identities hoặc approved downtime. Không mặc định rotation zero-downtime.

### 12.3. TLS pool có thể vẫn dùng C1

Kubernetes Secret/PKCS#12 file đổi không buộc active TLS sessions đổi certificate. Cần:
 
- Verify HTTP client hot-reload khả năng.
- Graceful close/recreate connections khi cutover.
- Không kill request đang mutate payment mà không có idempotency.
- Theo dõi C1 usage từ AS TLS/caller audit.
- Test canary sau rotation, không chỉ Kubernetes rollout ready.

### 12.4. AS 401 do caller certificate không phải token của user revoked

Nếu AS từ chối cert của Orders, khi cache miss RS phải fail closed. Phân loại `AS_MTLS_CLIENT_AUTH_FAILED` hoặc `TLS_HANDSHAKE_FAILURE`, alert đúng cert owner, không biến lỗi thành user `invalid_token` hay refresh/login storm.

### 12.5. Emergency private-key compromise

Nếu K1 bị lộ, planned overlap dài là nguy hiểm:

~~~text
Contain access to compromised K1.
Block/revoke C1 client registration or trust per policy.
Deploy K2/C2 through approved emergency recovery.
Fail closed dependent operations until mTLS trust restored.
Investigate caller impersonation and impacted grants.
Revoke related tokens/refresh credentials when threat model requires.
~~~

Không bật Basic auth fallback mặc định hoặc trust-all để phục hồi mTLS incident. Không rollback về key K1 đã lộ.

## 13. Rotate certificate gắn với access token: chuyển cả certificate và token

### 13.1. Cặp C1/T1 đang hoạt động

~~~text
T1 is bound to x5t#S256 = thumbprint(C1).
Client presents C1 via mTLS to Payments RS.
Payments introspects T1 and checks cnf(C1).
~~~

Nếu client đổi sang C2 nhưng vẫn gửi T1, `cnf(T1)` vẫn là C1. RS phải từ chối, dù T1 `active:true`. C2 sử dụng cùng private/public key với C1 nhưng được CA cấp lại vẫn có thể có DER bytes khác, vì thế x5t#S256 khác.

### 13.2. Planned dual-pair migration

~~~text
1. AS registration and issuance policy supports certificate C2.
2. Client provisions K2/C2; temporarily retains trusted C1/T1.
3. Client obtains NEW opaque access token T2 bound to C2.
4. AS introspection of T2 has cnf.x5t#S256 = thumbprint(C2).
5. Client tests the pair (C2,T2) at Payments RS.
6. Canary traffic switches paired credential/token C1/T1 -> C2/T2.
7. Verify all RS enforce sender binding with correct AS metadata.
8. Revoke T1 and retire C1 according to approved overlap policy.
~~~

Cần chuyển **đúng cặp token–certificate**. Không cho phép C2 được dùng thay C1 đối với T1 bằng cách sửa local `cnf` từ RS hoặc bỏ proof check.

### 13.3. Theo dõi bốn mốc hiệu lực

- `t_exp_T1`: token T1 expire.
- `t_exp_C1`: certificate C1 expire.
- `t_cutover`: mọi clients đã chuyển sang C2/T2.
- `t_revoke_T1`: AS quyết định T1 inactive và RS đã nhận thông tin qua cache/invalidation.

Planned overlap chỉ phù hợp khi K1 chưa compromise, cert/token còn hạn và policy chấp nhận. Không gia hạn T1 bằng stale positive cache quá `exp`.

### 13.4. Compromise thì phải xử lý cả token

Nếu K1 bị lộ và attacker cũng lấy T1, sender-binding không còn là rào chắn. Security plan:
 
1. Contain compromised K1 identity.
2. Vô hiệu C1 tại trust/registration theo policy.
3. Revoke T1 và các token/grants bị ảnh hưởng, nếu risk assessment yêu cầu.
4. Invalidate RS positive caches, đo propagation và coverage.
5. Issue C2/T2 trong trusted recovery flow.
6. Monitor abuse/caller cert mismatch events mà không log token/key.
7. Không dùng principal stale để fail-open khi AS unavailable.

### 13.5. Phương án migration và giới hạn

| Phương án | Khi phù hợp | Trade-off |
| --- | --- | --- |
| C1/T1 và C2/T2 overlap | Planned rotation không có compromise | Temporary duplicate trusted credentials |
| Blue-green client registration | AS không cho multiple certificates | Nhiều IDs, scope/audience migration |
| Immediate C2/T2 cutover | Compromise/high risk | Availability impact, cần containment |
| Short token TTL, proactive reissue | Automated certificate churn | AS issuance load tăng |
| Accept C2 for T1 ngoài AS contract | **Không phù hợp** | Phá sender-binding |

### 13.6. Phân biệt HTTPS cert, bound token, JWT và DPoP

- **AS HTTPS server certificate rollover**: bảo vệ transport; không tự thay token state/claims.
- **mTLS-bound opaque token rollover**: leaf cert mới cần access token đúng `cnf.x5t#S256`.
- **DPoP key rollover**: token `cnf.jkt` dùng JWK thumbprint, không phải certificate DER hash.
- **JWT signing key/JWKS rollover**: `kid`/signature verification, khác opaque remote introspection.

Không lấy runbook JWKS rồi cho rằng đã xử lý OAuth mTLS certificate rotation.

## 14. Certificate revocation (PKI) khác OAuth token revocation

### 14.1. Hai cơ chế trả lời hai câu hỏi khác nhau

- **PKI certificate revocation**: CA hoặc trust policy cho biết một X.509 certificate không còn đáng tin (ví dụ private key compromised, identity decommissioned). Các kênh gồm CRL, OCSP, truststore updates hoặc policy-specific deny lists.
- **OAuth token revocation**: AS thay token/grant state theo RFC 7009; RS gọi RFC 7662 introspection có thể thấy `active:false`, hoặc dùng signal/cache invalidation đáng tin.

Một certificate bị revoke **không tự chứng minh opaque token trong AS đã `active:false`**. Ngược lại AS revoke token **không nhất thiết revoke X.509 certificate** dùng chung cho nhiều token/workloads.

### 14.2. Bảng phân biệt

| Câu hỏi | PKI/trust layer | OAuth token layer |
| --- | --- | --- |
| Ai là nguồn chân lý? | CA, enrollment/registration và verifier trust policy | AS authoritative token/grant state |
| Đối tượng | X.509 certificate/key identity | Access/refresh token, grant |
| Định danh | Serial+issuer, cert fingerprint, SAN | TokenRef/grantRef, issuer, client/sub |
| Trạng thái | Validity, trust chain, revoked/denied | active/inactive, scope/aud/exp |
| API/kiểm tra | TLS validation, CRL/OCSP/trust policy | RFC 7009 revoke, RFC 7662 introspection |
| Cache/propagation | OCSP/CRL TTL, truststore rollout | AS replica state, positive introspection cache |
| Sự cố | Peer identity không đáng tin | Token không được dùng/access |
| Bắt buộc làm gì sau compromise? | Invalidate cert identity/key | Revoke affected tokens khi policy yêu cầu |

### 14.3. CRL và OCSP không phải luôn được kiểm mặc định

TLS client có thể kiểm certificate validity/chain mà **không** truy vấn OCSP/CRL online trong mọi môi trường, do thư viện, truststore và policy. Cần xác định:

- Verifier hỗ trợ và có bật revocation checking không?
- CRL Distribution Points/AIA reachable từ workload không?
- OCSP responder availability, caching, `nextUpdate`/stapling profile ra sao?
- Phản ứng khi responder timeout là fail-open hay fail-closed theo risk?
- Nếu root CA hoặc intermediate compromise, distribution/trust removal được quản lý thế nào?
- Monitoring có chứng minh cert revoked được từ chối tại **TLS enforcement point** không?

Không giả định “CA đánh dấu revoked” là mọi RS/Gateway lập tức biết.

### 14.4. Certificate compromise response

Khi private key C1 bị lộ:

~~~text
1. Contain access to C1 private key.
2. Revoke/deny cert identity via PKI/AS registration/trust policy.
3. Activate clean K2/C2 identity with verified enrollment.
4. Identify token grants bound to C1.
5. Revoke affected OAuth tokens/grants where policy requires.
6. Invalidate RS token decision caches and verify propagation.
7. Audit caller and sender-binding misuse, including stale requests.
8. Restore services only with valid trust/authorization evidence.
~~~

**Nếu chỉ revoke certificate mà token T1 vẫn active trong AS**, một hệ thống RS bị cấu hình sai, không enforce binding hoặc vẫn tin stale identity có thể cho T1 sử dụng. Defense in depth yêu cầu cả PKI và OAuth controls khi compromise ảnh hưởng cả hai.

### 14.5. Các trường hợp không nên revoke mọi token

AS server HTTPS leaf cert được thay bình thường không có nghĩa toàn bộ access tokens cần revoked. mTLS caller certificate cho Orders để introspect AS cũng không tự đồng nghĩa tokens của các end users ở Orders bị revoke. Chỉ revoke tokens/grants khi risk/security policy thực sự liên quan tới credential compromise hoặc grant state.

### 14.6. Certificate expiry vs token `exp`

- `notAfter(C1)` giới hạn thời gian certificate nên được tin theo PKI policy.
- `exp(T1)` giới hạn token validity và introspection cache lifetime theo OAuth.
- Với certificate-bound token, request phải thỏa cả certificate validity/binding **và** token metadata, không dùng “token còn hạn” để bỏ certificate check.
- Time skew có thể ảnh hưởng cả hai, phải sửa time sync thay vì kéo dài acceptance cho cert/token expired.

## 15. Tự động hóa certificate lifecycle: từ issuance tới live reload

### 15.1. Quy trình automation cần gồm nhiều bước

~~~text
Inventory and owner
  -> policy-approved identity enrollment
  -> private key generation in trusted environment
  -> certificate issuance and chain validation
  -> secret/versioned artifact storage
  -> test trust bundle + OAuth registration
  -> staged deployment and live reload
  -> fresh TLS/mTLS handshake probes
  -> integration introspection and bound-token probes
  -> monitoring + rollback decision
  -> retire previous identity/key under policy
~~~

Automation chỉ gọi CA cấp cert nhưng không cập nhật OAuth registration hoặc không reload Java SSLContext **chưa phải rotation hoàn chỉnh**.

### 15.2. Kubernetes cert-manager ví dụ

~~~yaml
apiVersion: cert-manager.io/v1
kind: Certificate
metadata:
  name: commerce-as-tls
  namespace: identity
spec:
  secretName: commerce-as-tls-secret
  issuerRef:
    name: org-internal-issuer
    kind: ClusterIssuer
  dnsNames:
    - auth.internal.example
  privateKey:
    rotationPolicy: Always
~~~

Đây là manifest minh họa; không chạy nếu chưa xác minh issuer controller, CA policies, permissions, cert-manager version và secret location. Profile này thể hiện **server TLS cert**; mTLS client cert cần certificate usages/SAN registration khác. Không copy secret chứa private key sang namespace khác để reuse.

### 15.3. Hạn chế với Kubernetes Secrets

Kubernetes Secret thường là object chứa base64-encoded data, **base64 không là encryption**. Cần RBAC least privilege, encryption-at-rest, secret manager integration và access auditing. Mount key file chỉ cho workload hợp lệ, không để debug/sidecar mặc định đọc được.

### 15.4. cert-manager, Vault, SPIFFE/SPIRE, ACME

Các công cụ có vai trò khác nhau:

| Công cụ/kiểu | Phù hợp | Điều vẫn phải kiểm |
| --- | --- | --- |
| ACME/public CA automation | Public HTTPS leaf lifecycle | Hostname/SAN/chain/production rollout |
| Internal CA/Vault PKI | Internal workload cert issuance | Enrollment identity, policies/rotation |
| cert-manager | Kubernetes certificate resources/secrets | Pod reload, AS OAuth client registration |
| SPIFFE/SPIRE | Short-lived workload X.509-SVID identity | Service auth rules, audience and token binding |
| Service mesh certificate rotation | Pod-to-pod workload mTLS | Original client→RS certificate identity |
| HSM/KMS/PKCS#11 | Key custody/signing operations | Runtime TLS client provider support |
 
Không tự suy SPIFFE workload cert luôn là cert của OAuth end-client. Mesh mTLS tạo **workload identity giữa workloads**, không tự đảm bảo OAuth `cnf` binding của incoming user request.

### 15.5. Reload TLS và connection pools

Một rotation đúng phải chứng minh:
 
- Certificate/chain được deploy.
- Process tạo SSLContext mới hoặc TLS listener reload (nếu hỗ trợ).
- HTTP client connection pools tạo handshake bằng C2.
- Previous C1 usage giảm về 0 theo inventory.
- Trust CA bundle được nạp vào JVM/sidecar.
- AS client registration nhận đúng caller.
- Fresh token request/introspection và protected-resource bound-token test thành công.

**File changed ≠ runtime reloaded ≠ OAuth integration healthy.**

### 15.6. Short-lived certificates và automation failure

Nếu cert lifetime chỉ vài giờ, tự động renewal thường xuyên giảm thời gian key sử dụng nhưng làm **availability phụ thuộc renewal controller**. Cần giám sát controller/CA uptime, failed renewals, clock skew, quota, API limits, secret reload và fallback trước cert expiry.

### 15.7. Tự động rollback có giới hạn

Auto rollback vì health check fail chỉ an toàn với C1 vẫn đáng tin. Nếu C1 compromised/revoked, rollback không được phép. Health gate nên phân biệt:
 
- AS TLS outage do deployment bug.
- AS mTLS caller registration mismatch.
- Bound-token mismatch sau client rotation.
- CA compromise/PKI trust incident.
 
Mỗi loại có rollback/recovery khác nhau. “Rollback hết về ngày hôm qua” không luôn an toàn khi credential bị lộ.

### 15.8. Certificate issuance/quota storms

Một rolling restart của 10.000 pods cùng xin cert có thể quá tải CA. Sử dụng jitter, bounded retries, per-identity issuance limits, readiness gating và phased rollout. Không tạo `trustAll` để bypass issuance outage; có thể tạm dừng protected operations/fail closed cho cert còn thiếu.

## 16. Spring Boot và Java: cấu hình TLS/mTLS đúng HTTP client

### 16.1. Config opaque Resource Server không tự cấu hình mTLS

Một Spring Boot Servlet Resource Server có thể cấu hình:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://mtls.auth.example.com/oauth2/introspect
          client-id: orders-rs
          client-secret: ${ORDERS_RS_INTROSPECTION_SECRET}
~~~

Đây là **mẫu bearer/Basic introspection config**: dùng `client-id/client-secret` không có nghĩa HTTP client đã trình mTLS certificate. Với AS yêu cầu `tls_client_auth`, cần HTTP client/protocol integration riêng được hỗ trợ theo Spring Security version; không mặc định dùng Basic secret nếu AS không đăng ký Basic.

### 16.2. SSL bundles có tác dụng gì?

Ví dụ Spring Boot SSL bundle (properties support/version cần kiểm trong dự án):

~~~yaml
spring:
  ssl:
    bundle:
      jks:
        as-mtls:
          key:
            alias: orders-client
          keystore:
            location: file:/var/run/secrets/orders-client.p12
            password: ${ORDERS_KEYSTORE_PASSWORD}
            type: PKCS12
          truststore:
            location: file:/var/run/secrets/orders-as-trust.p12
            password: ${ORDERS_TRUSTSTORE_PASSWORD}
            type: PKCS12
~~~

Đây là **định nghĩa bundle**, không là bằng chứng auto-config opaque introspection đã chọn bundle `as-mtls`. Cần kết nối bundle với **HTTP client thực tế mà OpaqueTokenIntrospector dùng** và verify TLS handshake. Passwords phải đến từ environment/secret manager; không commit YAML chứa secrets thật.

### 16.3. Java SSLContext từ PKCS#12 identity và truststore

Ví dụ tạo SSLContext độc lập (Java 17+):

~~~java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.SecureRandom;
import javax.net.ssl.KeyManagerFactory;
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;

public final class ClientTlsContextFactory {

    public static SSLContext fromPkcs12(
            Path identityPath,
            char[] identityStorePassword,
            char[] privateKeyPassword,
            Path trustPath,
            char[] trustStorePassword) throws Exception {

        KeyStore identity = KeyStore.getInstance("PKCS12");
        try (InputStream input = Files.newInputStream(identityPath)) {
            identity.load(input, identityStorePassword);
        }
        KeyManagerFactory kmf = KeyManagerFactory.getInstance(
            KeyManagerFactory.getDefaultAlgorithm());
        kmf.init(identity, privateKeyPassword);

        KeyStore trust = KeyStore.getInstance("PKCS12");
        try (InputStream input = Files.newInputStream(trustPath)) {
            trust.load(input, trustStorePassword);
        }
        TrustManagerFactory tmf = TrustManagerFactory.getInstance(
            TrustManagerFactory.getDefaultAlgorithm());
        tmf.init(trust);

        SSLContext context = SSLContext.getInstance("TLS");
        context.init(kmf.getKeyManagers(),
                     tmf.getTrustManagers(),
                     new SecureRandom());
        return context;
    }
}
~~~

**Giới hạn:** Đoạn này tạo `SSLContext` chứ chưa tạo HTTP client Spring. Cần cấu hình TLS client sử dụng context và **hostname verification/SNI vẫn bật**. Truststore chỉ nên chứa approved anchors. Input passwords do secret system cung cấp; caller nên xóa `char[]` nhạy cảm sau khi dùng được nếu lifecycle cho phép. HSM/PKCS#11 khác API/provider. Đừng đưa PKCS#12/password lên repo.

### 16.4. Gắn context vào HTTP client

Một JDK HttpClient minh họa:

~~~java
HttpClient client = HttpClient.newBuilder()
    .sslContext(mtlsSslContext)
    .connectTimeout(Duration.ofSeconds(2))
    .followRedirects(HttpClient.Redirect.NEVER)
    .build();
~~~

Cần liên kết client này với Spring `RestOperations`/`RestClient`/`WebClient` mà **real remote introspector** sử dụng, đúng phiên bản Spring. Nếu chỉ tạo `HttpClient` bean nhưng introspector tiếp tục dùng RestTemplate mặc định, mTLS **không được áp dụng**.

Phần HTTP request còn phải theo RFC 7662: `POST application/x-www-form-urlencoded`, `token` parameter, AS caller authentication method đã đăng ký, JSON parsing đúng `active`. Không tự gửi OAuth credentials qua URL/query string.

### 16.5. Đặt timeouts và retry budget

Một client phải có:
 
- Connect timeout, TLS handshake/response deadline.
- Bounded overall introspection budget.
- Không retry certificate mismatch/untrusted CA/expired cert bằng cách bỏ validation.
- AS 429/5xx retry có giới hạn và jitter khi policy cho phép.
- Certificate expiration alert **trước** outage.
- Circuit breaker OPEN không tạo principal mới từ cache miss.
 
Các con số timeouts cần đo AS p95/p99/network RTT theo SLO; không copy một số magic thành global rule.

### 16.6. Client certificate selection

Một PKCS#12 keystore có thể chứa nhiều aliases. Không giả định HTTP client chọn đúng `orders-client` nếu KeyManager configuration không ràng alias. Kiểm AS logs/handshake presented leaf fingerprint trong canary, đặc biệt khi K1/C1 và K2/C2 đang overlap.

### 16.7. Spring OpaqueTokenIntrospector không mặc nhiên có HTTP request context

Interface thường là:

~~~java
OAuth2AuthenticatedPrincipal introspect(String token);
~~~

Nó chỉ nhận raw token, **không tự nhận client certificate của incoming protected-resource TLS request**. Do đó kiểm `cnf.x5t#S256` với request certificate phải nằm ở **request-aware security component** hoặc trusted gateway enforcer có quyền truy cập verified peer TLS identity. Không sửa interface thành `introspect(String token, String xClientCertHeader)` rồi tin client header.

### 16.8. Helper kiểm confirmation thumbprint

Giả sử một component đã nhận verified TLS peer leaf certificate từ servlet container:

~~~java
import java.security.MessageDigest;
import java.security.cert.X509Certificate;
import java.util.Base64;
import java.util.Map;

public final class CertificateBindingPolicy {
    private CertificateBindingPolicy() {}

    public static boolean matches(
            X509Certificate verifiedPeerLeaf,
            Map<String, Object> introspectionCnf)
            throws Exception {

        if (verifiedPeerLeaf == null || introspectionCnf == null) {
            return false;
        }
        Object expectedValue = introspectionCnf.get("x5t#S256");
        if (!(expectedValue instanceof String expectedBase64Url)) {
            return false;
        }

        byte[] expected;
        try {
            expected = Base64.getUrlDecoder().decode(expectedBase64Url);
        } catch (IllegalArgumentException malformed) {
            return false;
        }
        if (expected.length != 32) {
            return false; // SHA-256 digest must be 32 bytes.
        }
        byte[] actual = MessageDigest.getInstance("SHA-256")
            .digest(verifiedPeerLeaf.getEncoded());

        return MessageDigest.isEqual(expected, actual);
    }
}
~~~

**Điều kiện tiên quyết:** `verifiedPeerLeaf` thực sự là leaf certificate đã được peer TLS validation/ownership xác nhận trong incoming client→RS request. Hàm không kiểm chain/EKU/hostname/registered client, cũng không introspect token; các checks đó phải được enforce ở trusted TLS/OAuth boundaries. `MessageDigest.isEqual` hỗ trợ so sánh bytes mà không dùng `String.equals` cho secret-sensitive decision. Kết quả `false` phải deny sender-bound token.

### 16.9. Lấy certificate qua Servlet container

Một số Jakarta Servlet containers cung cấp TLS peer certificate chain đã verified qua request attribute như `jakarta.servlet.request.X509Certificate`. Cần kiểm container/version/config, trust manager và whether direct TLS, chứ không tự dùng attribute khi request đi qua untrusted proxy. Nếu gateway terminate TLS, sẽ cần trusted delegated certificate assertion hoặc enforce tại gateway như phần 6.

### 16.10. Test class cần chứng minh cả chiều đúng và sai

~~~text
Valid T1 bound to C1 + actual mTLS C1 -> allowed if scope/ACL pass.
T1 bound C1 + mTLS C2 -> denied.
T1 bound C1 + no peer certificate -> denied.
T1 active + missing cnf when bound profile requires -> denied.
T1 inactive + valid C1 -> denied.
T1 expired + valid C1 -> denied.
T1 wrong audience + valid C1 -> denied.
T1 cache HIT + missing mTLS proof -> denied.
AS caller mTLS C_rs rejected -> verification unavailable.
~~~

Đừng test chỉ bằng `@WithMockUser` hoặc mock principal được gán sẵn rồi khẳng định đã kiểm mTLS handshake; cần HTTPS/mTLS integration test ở actual gateway/container/HTTP client boundary.

## 17. Bảo vệ private key, certificate material và trust policy

### 17.1. Threat model của certificate operations

- Private key mTLS bị sao chép từ Kubernetes Secret, mount, container image hoặc log.
- Một OAuth client dùng cert không thuộc registration identity.
- CA cấp SAN trái phép do lỗi enrollment policy.
- AS certificate giả được tin do RS cấu hình trust-all.
- Gateway forward `X-Client-Cert` do client giả mạo.
- Rotate certificate khiến token bound với C1 nhưng client trình C2.
- Truststore drift khiến Region A tin CA_new, Region B vẫn dùng CA_old.
- On-call tắt hostname verification để “khôi phục” introspection.
- Debug command export private key vào ticket/CI logs.
- Expiry alert chỉ đo file mà runtime vẫn served cert cũ.

### 17.2. Private key custody

1. Tạo key trong môi trường tin cậy; non-exportable/HSM nếu risk yêu cầu.
2. Least-privilege workload access, không dùng account/key chung giữa services.
3. Không đưa vào Git, artifacts, container image, chat, email, CI output.
4. Secret store encryption, access audit, rotation, restricted mounts.
5. Backup/recovery chỉ khi policy cho phép và được bảo vệ tương đương.
6. Secure decommission/zeroization khả thi khi không còn dùng.
7. Không mặc định cho mọi sidecar/dev operator đọc secret volumes.
8. Tách key theo AS/RS/service/env/region/issuer risk profile.

### 17.3. Certificates có public key nhưng metadata vẫn nhạy cảm

Public X.509 certificate không phải private key, nhưng SAN/subject/serial/topology có thể lộ thông tin nội bộ. Hạn chế truy vấn inventory và xuất forensic; không dùng full subject DN/fingerprint per request làm metric label.

### 17.4. Certificate Transparency và internal PKI

Certificate Transparency cho public TLS certificate có thể giúp phát hiện issuance bất thường theo CA/browser ecosystem. Internal PKI/workload certs không nhất thiết thuộc phạm vi đó; phải dựa vào enrollment/CA audit riêng.

### 17.5. RBAC theo vai trò

| Role | Quyền hợp lý | Không nên có |
| --- | --- | --- |
| PKI issuer operator | Issue/revoke approved identities | Raw OAuth tokens |
| Workload runtime | Use scoped private key | Export key workload khác |
| AS client registration admin | Configure client subject/SAN auth policy | Wildcard introspection grants |
| SRE | Monitoring, rollout, sanitized audit | Read private key mặc định |
| Security incident responder | Restricted key/cert/operation references | Disable TLS validation |
| Developer | Synthetic certs/test CA | Production PKCS#12 secrets |
| Auditor | Approved read-only issuance evidence | Actual private key material |

### 17.6. Key compromise event mẫu

~~~json
{
  "event_type": "CERTIFICATE_PRIVATE_KEY_SUSPECTED_COMPROMISED",
  "certificate_ref": "certref:orders-rs-caller",
  "affected_service": "orders-api",
  "incident_ref": "INC-123",
  "containment_state": "OLD_REGISTRATION_DISABLED",
  "new_generation": "K2-C2",
  "related_oauth_action": "ASSESS_BOUND_TOKENS_AND_GRANTS",
  "evidence_ref": "restricted-audit-record"
}
~~~

Event là data minh họa. Một log “revoked” không chứng minh TLS/RS đã ngừng chấp nhận cert cũ; cần kiểm actual enforcement.

## 18. Phân loại lỗi TLS/mTLS và OAuth

### 18.1. Ba trạng thái token verification

~~~text
VERIFIED_ACTIVE           = trustworthy active token evidence.
VERIFIED_INACTIVE         = AS returned active=false for caller/context.
VERIFICATION_UNAVAILABLE  = RS cannot obtain reliable token decision.
~~~

TLS trust, hostname hoặc caller-cert lỗi khi introspect AS đưa token vào trạng thái **verification unavailable**, không phải revoked. Incoming client certificate mismatch với bound token là **sender proof failure**, không tự biến AS token thành inactive.

### 18.2. Ma trận lỗi

| Triệu chứng | Gốc có thể | Security outcome | Hướng xử lý |
| --- | --- | --- | --- |
| Java PKIX path building failed | CA/intermediate missing | Fail introspection | Fix chain/truststore |
| TLS leaf certificate expired | `notAfter` reached | Fail handshake | Trusted cert renewal |
| TLS cert not yet valid | clock skew/issuance | Fail handshake | Fix clock/cert |
| TLS hostname mismatch | SAN does not match AS URL | Fail handshake | Correct URI/cert/SNI |
| mTLS client cert rejected | AS registration/EKU/trust | Fail caller authentication | Check subject/SAN/CA |
| AS HTTP 401 invalid_client | RS caller secret/cert wrong | Token status unknown | Repair client identity |
| AS HTTP 403 caller forbidden | Insufficient introspection authority | No trusted token result | Repair AS caller grants |
| AS HTTP 429/5xx/timeout | Rate/availability fault | Status unknown | Bounded retry/fail closed |
| AS HTTP 200 active=false | Negative token decision | Reject token | Do not infer exact revoke reason |
| AS HTTP 200 active=true wrong aud | Wrong resource target | Reject token for RS | Fix token issuance |
| Valid token missing write scope | Insufficient authority | 403 according to API contract | Correct grant |
| `cnf.x5t#S256` mismatch | Client cert C2 vs bound C1 | Reject request | Recover matched cert/token pair |
| No client cert on bound-token request | Proof missing | Reject | Enforce mTLS |
| `X-Client-Cert` spoof | Untrusted header | Reject | Fix gateway enforcement |
| TLS OK but AS returns HTML 200 | Wrong endpoint/proxy | Protocol error | Fix AS route |
| Token active but tenant ACL fails | Business authorization | Deny | Fix ACL, not certificate |

### 18.3. AS upstream HTTP status không chuyển mù ra user API

HTTP 401 do RS mTLS caller sai **không có nghĩa** user access token invalid. API có thể trả dependency unavailable 503 theo contract và custom Spring Security error mapping. Framework có thể map exceptions khác nhau; test actual filter chain, entrypoint và failure handler.

### 18.4. Không downgrade khi certificate lỗi

Sai:

~~~java
if (tlsException) {
    return previousUserPrincipal; // fail-open: unsafe
}
~~~

Sai khác: `trustAll`, hostname verifier always true, fallback mTLS→Basic ngoài registration, bỏ `cnf`, dùng cached principal quá `exp`. Đúng là phục hồi cert/CA/registration đáng tin và fail closed khi không có verified token decision còn hard TTL theo policy.

### 18.5. mTLS đúng không biến token sai thành hợp lệ

Certificate hợp lệ không bù cho token expired, inactive, sai audience hoặc thiếu scope. Token active không bù cho TLS client cert bị revoke/mismatch. Test cả hai chiều.

## 19. Observability và audit cho certificate lifecycle

### 19.1. Dashboard certificate operations

Nên thể hiện:

- Inventory count theo role/environment/owner/region.
- Served/presented certificate generation tại AS, RS, gateway, mTLS callers.
- Minimum `seconds_until_expiry` của critical certs.
- Issuance/renewal failures, pending changes và key custody alerts.
- TLS handshake failures theo normalized error class.
- AS mTLS caller-auth rejection rate theo service registration.
- Certificate-bound token mismatch/missing proof theo RS.
- Trust bundle version drift và applied generations giữa pods.
- Introspection active/inactive/unavailable phân biệt TLS errors.
- Positive cache hard TTL, AS availability và token revocation SLO.
- Fresh TLS + OAuth synthetic probe health.

### 19.2. Audit event taxonomy

| Event | Nguồn | Ý nghĩa |
| --- | --- | --- |
| `CERTIFICATE_ENROLLED` | PKI | CSR/identity approved |
| `CERTIFICATE_ISSUED` | CA | Cert phát theo policy |
| `CERTIFICATE_DEPLOYED` | Secret platform | New artifact stored |
| `CERTIFICATE_RUNTIME_LOADED` | Service/gateway | Process loaded new generation |
| `CA_TRUST_ANCHOR_ADDED` | Trust deployment | New CA trust applied |
| `OAUTH_MTLS_REGISTRATION_UPDATED` | AS registry | Approved SAN/client policy changed |
| `MTLS_HANDSHAKE_REJECTED` | AS/RS TLS boundary | Peer certificate failure |
| `CERT_BOUND_TOKEN_MISMATCH` | RS | cnf and peer cert mismatch |
| `CERT_ROTATION_CANARY_PASSED` | Test/SRE | Verified new path succeeded |
| `CERT_ROTATION_ROLLED_BACK` | Operator | Approved safe rollback |
| `CERTIFICATE_REVOKED` | PKI | PKI certificate status change |
| `OAUTH_TOKEN_REVOKED` | AS | Separate token state change |
| `EXPIRED_CERTIFICATE_IN_USE` | Monitor | Production still presents expired cert |

Một `CERTIFICATE_DEPLOYED` không chứng minh SSLContext loaded; `CERTIFICATE_REVOKED` không chứng minh OAuth token inactive; `CERT_BOUND_TOKEN_MISMATCH` không tự kết luận attacker đã trộm token.

### 19.3. Audit envelope

~~~json
{
  "event_type": "CERTIFICATE_RUNTIME_LOADED",
  "event_id": "evt-cert-104",
  "service": "orders-api",
  "environment": "production",
  "region": "region-a",
  "certificate_ref": "certref:orders-rs-C2",
  "generation": "C2",
  "purpose": "OAUTH_MTLS_AS_CALLER",
  "trust_bundle_generation": "ca-bundle-v7",
  "change_id": "CHG-106",
  "observed_at": "2030-04-01T10:10:00Z",
  "result": "LOADED"
}
~~~

Các IDs/times synthetic. Không ghi private key, keystore password, raw Bearer token hoặc complete introspection response. CertificateRef/subject có thể nhạy cảm về topology, cần RBAC.

### 19.4. Ví dụ correlation để chẩn đoán

~~~text
07:00 AS deploys C2 issued by CA_new.
07:03 Orders Region A introspection healthy.
07:04 Orders Region B introspection TLS PKIX failure.
07:05 Region B trust bundle still ca-bundle-v6.
07:06 Alert: CA_TRUST_DRIFT and INTROSPECTION_UNAVAILABLE.
~~~

Đừng gộp lỗi này thành “token revoked”; cần metrics per region, trust bundle version và AS caller registration.

### 19.5. Log/trace redaction

Không log:

~~~text
Authorization: Bearer <raw token>
Authorization: Basic <RS credentials>
PKCS12 password / private key
DPoP proof payload
Full introspection response with PII
~~~

Public certificate fingerprint/SAN không là private key nhưng có thể là restricted topology data. Không dùng per-request fingerprint/serial hoặc full subject DN làm Prometheus metric labels; cardinality tăng mạnh và làm lộ identity.

### 19.6. Chứng minh cert thực đang served/presented

Probe actual endpoint DNS/SNI, region/backend, actual HTTP client truststore. Với mTLS caller cert, AS-side handshake/caller audit hoặc controlled integration probe phải xác nhận certificate C2 được trình. Chỉ xem Secret file path hoặc pod readiness chưa đủ.

### 19.7. SLO vừa availability vừa security

Ví dụ điều kiện do tổ chức tự đặt:
 
- Không critical certificate nào hết hạn khi đang served.
- Cert renew/rotate hoàn tất trước expiry và lead time đáp ứng rollout.
- Eligible RS trust CA_new trước AS switch chain.
- Token binding check không bị silent downgrade.
- No untrusted certificate accepted, AS outage fail closed.
- Key compromise containment/token revocation có sự xác minh theo incident severity.
- Recovery time tính tới **OAuth integration verified**, không chỉ certificate file deployed.

### 19.8. Audit-of-audit

Thay đổi CA trust, AS registration, key rotation nên có verified actor, approval, change/ticket ID, affected services, pre/post validation và rollback decision. Audit store phải tamper-evident/access-controlled theo policy; không thành nơi giữ credentials để debug.

## 20. Multi-tenant, multi-RS và multi-region considerations

### 20.1. Một AS cho nhiều Resource Servers

~~~text
Commerce AS:
  orders-rs caller C_orders -> introspect Orders tokens
  payments-rs caller C_pay  -> introspect Payments tokens
  reports-rs caller C_rep   -> introspect Reports tokens
~~~

Dùng OAuth client registration và mTLS identity riêng khi có thể. Nếu C_orders bị lộ, attacker không được dùng nó để introspect Payments tokens nếu AS caller authorization tách đúng resource/audience.

### 20.2. Shared CA không tạo shared permission

Internal CA có thể cấp cert cho Orders và Payments. Chain tới cùng CA không làm Orders identity trở thành Payments. AS phải verify subject/SAN/client registration và caller privileges, không chọn “CA trusted => global introspection”.

### 20.3. Multi-tenant routing

SaaS RS có nhiều trusted AS issuers có thể cần per-issuer HTTPS endpoint, CA trust bundle, mTLS caller registration và expected audience. Không chọn AS endpoint/cert alias dựa trên opaque string prefix hoặc untrusted `X-Tenant-ID` header. Dùng trusted routing/issuer policy.

### 20.4. Drift ví dụ

~~~text
AS Region A serves C2 issued by CA_new.
AS Region B still serves C1 issued by CA_old.
Orders Region A trusts CA_old and CA_new.
Orders Region B trusts only CA_old.
~~~

Kết quả requests intermittent fail tùy routing; thường bị chẩn đoán nhầm “AS chập chờn”. Probe từ từng region và so served cert/trust generation.

### 20.5. Disaster recovery trust bootstrap

Backup cũ có thể chứa C1 expired/revoked hoặc thiếu CA_new. Recovery readiness phải reconcile secret versions, AS registrations, new trust anchors, token revocation state, RS caches. Không tự dùng trust-all để pod lên healthy.

### 20.6. Service mesh khác original caller

mTLS giữa gateway và Payments pod chứng minh identity `gateway-workload`, không phải partner cert C1 mà `cnf.x5t#S256` ràng. RS/gateway phải có explicit trusted enforcement contract, không thay C1 bằng mesh sidecar cert G1.

### 20.7. Audit privacy cross-tenant

SAN, tokenRef và AS OAuth client registration có thể chứa tenant identity. Tenant B không được đọc inventory/forensic sessions của A. Metrics aggregate theo service/region/risk, forensic restricted theo case/tenant authorization.

### 20.8. Đánh giá đủ 6 lớp khi compromise

1. PKI CA/certificate trust/deny state.
2. AS token/grant revocation state.
3. AS read-replica/caller-specific introspection freshness.
4. RS cached positive TTL/invalidation/replay protection.
5. Incoming mTLS verified peer certificate and cnf comparison.
6. Business in-flight request/transaction timing.

Một metric xanh ở PKI layer không chứng minh token/grant, cache và business enforcement an toàn.

## 21. Case study: quản lý certificate ở Commerce AS, Orders và Payments

### 21.1. Bối cảnh giả lập

~~~text
Commerce Authorization Server:
  issuer: https://auth.example.com
  introspection endpoint: https://mtls.auth.example.com/oauth2/introspect
  server certificate: AS-C1 issued by CA_old
  client auth method for Orders: tls_client_auth
  token store: opaque access tokens, revocation state

Orders Resource Server:
  client ID for AS introspection: orders-rs
  caller certificate: ORD-C1, SAN=orders-rs
  expected aud: https://api.example.com/orders
  TLS trust bundle: CA_old + CA_new during rollover

Payments Resource Server:
  expected aud: https://api.example.com/payments
  accepts partner mTLS requests at controlled TLS edge
  validates certificate-bound tokens via cnf.x5t#S256
  partner certificate: PARTNER-C1, planned PARTNER-C2
~~~

Tất cả service names, certificates, times và tokens trong case study là **giả lập**.

### A. AS leaf HTTPS certificate hết hạn

AS-C1 hết hạn, Orders kết nối introspection và bị TLS validation reject. Token user có thể vẫn active trong AS, nhưng RS chưa xác minh được; cache miss **fail closed**, alert `TLS_PEER_CERT_EXPIRED`. Không tự báo user token revoked hoặc accept vô điều kiện.

### B. AS renew C2 nhưng Region B thiếu CA mới

Region A đã trust CA_new, Region B vẫn chỉ có CA_old. AS Region B deploy C2 trước trust rollout, dẫn tới lỗi TLS chỉ ở một số requests. Fix bằng trust-first migration và verify live CA bundle generation, không dùng `trustAll`.

### C. RS Orders mTLS caller certificate hết hạn

AS HTTPS server certificate vẫn tốt; nhưng ORD-C1 dùng để authenticate Orders tại AS đã hết hạn. Orders token introspection gặp TLS handshake hoặc AS caller authentication failure, không đồng nghĩa user tokens invalid. SRE rotate ORD-C2, kiểm AS registration rồi canary fresh introspection.

### D. ORD-C2 có SAN khác registration

CA phát cert ký hợp lệ nhưng SAN là `orders-staging` thay vì `orders-prod`. AS `tls_client_auth` phải từ chối dù chain trusted. Registration chỉ được sửa theo approved identity, không rộng SAN wildcard để giải quyết nhanh.

### E. AS mTLS endpoint alias chọn sai hostname

Orders thay `https://mtls.auth.example.com` bằng `https://auth.example.com` nhưng AS profile yêu cầu mTLS alias. Có thể không được yêu cầu client certificate hoặc SAN/SNI mismatch. Fix theo AS metadata, không disable hostname check.

### F. Partner gửi bound token T1 cùng certificate PARTNER-C1

AS introspection T1 trả `active:true`, `aud=Payments`, `scope=payments.read` và `cnf.x5t#S256=thumbprint(PARTNER-C1)`. Payments edge xác minh C1, RS kiểm binding/time/scope/ACL rồi có thể allow. Test cả token và certificate.

### G. Partner rotate sang C2 nhưng vẫn dùng T1

PARTNER-C2 hợp lệ về PKI, nhưng T1 vẫn bound C1; Payments từ chối certificate mismatch dù T1 `active:true`. Client cần lấy token T2 bound C2, không đề nghị RS cho T1 qua bằng cách bỏ `cnf` check.

### H. C2 giữ cùng private key mà fingerprint vẫn khác

CA cấp lại certificate mới với validity/serial mới nhưng public key không đổi. DER certificate thay nên `x5t#S256` cũng thay. Nếu client tưởng key giống nhau là đủ, request sai binding. Test DER thumbprint của leaf, không SPKI hash.

### I. Positive cache HIT nhưng request không trình mTLS certificate

Payments đã cache T1 `active:true`. Request mới dùng T1 nhưng không trình C1; token vẫn phải bị từ chối. Cache verified token state không thay sender proof per request.

### J. Gateway nhận `X-Client-Cert` do attacker tự gửi

Attacker gửi forged header chứa PEM của PARTNER-C1 nhưng không có private key. Gateway phải strip/overwrite header và chỉ trust verified TLS peer. RS/gateway không được cho qua dựa trên certificate text không được authenticated.

### K. Mesh sidecar certificate bị nhầm là partner cert

Payments JVM chỉ thấy mTLS certificate G1 của gateway sidecar. Nếu RS so G1 với `cnf(C1)`, yêu cầu thật bị reject; nếu RS bỏ check, stolen T1 có thể được dùng. Thiết kế delegated trusted proof rõ, có test bypass.

### L. CA revoked PARTNER-C1 nhưng AS vẫn `active:true` cho T1

PKI revocation và OAuth token revocation độc lập. Nếu RS enforcement đúng, revoked cert phải bị từ chối tại TLS/trust boundary. Để giảm rủi ro, AS có thể cần revoke T1 theo policy và invalidate RS cache. Không coi một CRL update là proof token state inactive.

### M. AS revoke T1 nhưng certificate PARTNER-C1 vẫn valid

Partner có TLS mTLS identity hợp lệ nhưng token T1 `active:false`. Payments không cấp authentication; certificate đúng không “hồi sinh” revoked token. Có thể cấp token mới chỉ nếu OAuth grant/authorization cho phép.

### N. OCSP responder unavailable

Certificate chain và validity có thể đúng nhưng OCSP responder timeout. Hành vi phải theo explicit PKI revocation-checking policy; không mặc định framework đang enforce online OCSP. Với high-risk partner, tổ chức có thể chọn fail closed hoặc dùng CRL/stapling/restricted trust mechanism đã được xét rủi ro.

### O. AS HTTP 401 `invalid_client` sau rotation

Orders gửi ORD-C2 nhưng AS đăng ký chỉ cho ORD-C1. Cần update AS client registration/trust theo change, không bảo user refresh token vì lỗi credential là RS caller. Audit caller-identity mismatch, không log private key.

### P. AS HTTP 403 caller forbidden

ORD-C2 được xác thực nhưng AS cấm introspect Payments token. Đây là authorization của caller RS→AS, không phải user lacking scope tại Orders API. Giữ resource isolation và alert incorrect audience/client registration.

### Q. TLS timeout do AS proxy quá tải

RS không biết token active/inactive nếu chưa có verified cache còn hạn. Fail closed cho cache miss, bounded retry cho temporary network faults; không parse opaque token text để tự tạo principal.

### R. TLS chứng chỉ đã được gia hạn nhưng HTTP client vẫn dùng pool cũ

Kubernetes Secret có C2; active SSLContext/connection pool vẫn dùng ORD-C1. AS audit cho thấy C1 usage còn; cần graceful connection recreation/hot reload, canary kiểm presented identity và cutoff C1 sau khi không còn connections cần thiết.

### S. Certificate từ staging được đưa vào production

PKCS#12 chứa test CA/cert cho `orders-staging`, production AS từ chối. Không import staging CA global vào production truststore để sửa lỗi; sửa secret distribution và release gates theo environment.

### T. Private key ORD-C1 lộ trong build artifact

Đây là incident credential compromise. Rotate/disable ORD-C1 ở AS, issue K2/C2 qua trusted flow, audit các introspection/revocation calls bất thường, điều tra access vào artifact và cân nhắc tokens/grants ảnh hưởng. Không kéo dài planned overlap C1/C2.

### U. Client có token T2 bound C2 nhưng gateway route tới RS cũ

RS old version chưa enforce `cnf`, có thể nhận stolen bound token như Bearer thuần. Rollout phải yêu cầu enforce binding **trước** khi cấp live tokens mới, test mọi API paths và no-downgrade khi rollback.

### V. Certificate renewal storm

10.000 pods đồng thời xin cert từ internal CA sau deploy, gây rate limit. Bounded jitter/retry, staggered renewals, CA capacity/cert-manager health và readiness gating cần được triển khai; không dùng “accept any certificate” để giảm tải.

### W. External partner dùng cert khác cùng trusted CA

PARTNER-C3 từ cùng CA nhưng SAN khác. TLS chain valid không tự tạo quyền của PARTNER-C1; AS/RS policy phải đối chiếu identity hoặc x5t exactly. Không chỉ verify issuer CA rồi allow mọi partner token.

### X. Disaster recovery restore truststore cũ

Recovery region khởi động với CA_old-only và PKCS#12 ORD-C1 expired. Phải reconcile PKI/AS registrations/secret generation, không đưa pod vào readiness nếu chưa có healthy fresh introspection, và không restore revoked token cache.

### Y. Audit logs chứa raw opaque token

Khi debug TLS handshake, engineer bật HTTP body logger làm lộ `token=...` của introspection. Phải redact logs, điều tra truy cập, revoke compromised tokens theo policy, và disable debug tracing nhạy cảm. Không tiếp tục ghi token để tiện forensic.

### Z. Đóng incident khi có bằng chứng end-to-end

Sự cố chỉ được đóng sau khi certificate/key/trust đúng ở mọi affected regions, AS client registration khớp, introspection hoạt động, bound token C2/T2 được validate, old compromised identity đã bị chặn, positive cache/RS token revocation đã xử lý và logs không lộ secrets. Một “cert-manager Certificate Ready=True” **không đủ** làm bằng chứng khôi phục.

### 21.2. Tổng kết những kết luận không được nhầm

| Quan sát | Kết luận phù hợp |
| --- | --- |
| AS HTTPS server certificate expired | AS TLS verification unavailable |
| AS caller mTLS certificate rejected | RS client authentication error |
| Incoming partner cert mismatches `cnf` | Sender-binding failed |
| Certificate from same CA | Chain potentially trusted, not automatic identity |
| AS returns `active:false` | Token invalid/inactive in AS caller context |
| AS returns `active:true` | Token state positive; still check scope/aud/time/cert proof |
| cert-manager Secret updated | New cert artifact exists, not necessarily runtime loaded |
| New certificate C2 reuses old key | DER cert/thumbprint may differ, old token not rebound |
| CA revoked cert C1 | PKI status change, not automatic OAuth token revocation |
| OAuth revoked token T1 | AS token state change, not automatic PKI cert revocation |
| Gateway forwarded certificate header | Only trusted if actual verified edge and protected channel |
| Cache HIT active token | Still requires per-request sender proof and hard TTL |

## 22. Ma trận kiểm thử certificate operations và opaque token

Mỗi test cần đối chiếu **TLS peer/trust decision**, **AS OAuth client authentication**, **introspection token state**, **RS sender-binding/authorization** và **không có business side effects trái phép**. Các trường hợp được chia vào unit, HTTPS integration, AS staging, broker/PKI sandbox và chaos/security tiers — không phải mọi ca đều phải chạy mỗi pull request.

| ID | Nhóm | Input / fault | Kỳ vọng |
| --- | --- | --- | --- |
| C001 | Inventory | AS cert thiếu owner | Inventory/CI gate fail |
| C002 | Inventory | RS mTLS cert không có expiry | Gate fail, tạo owner |
| C003 | Inventory | Certificate role mơ hồ | Không gộp AS server và RS client |
| C004 | Inventory | Key path xuất hiện trong public docs | Sanitized inventory |
| C005 | Inventory | One shared private key for 3 RS callers | Design review flags blast radius |
| C006 | Inventory | Certificate C1 expired but still served | Alert critical |
| C007 | Inventory | Secret contains C2 but runtime serves C1 | Detect generation mismatch |
| C008 | Inventory | Unexpected client cert alias selected | Detect via AS handshake |
| C009 | Inventory | Region B trust version old | Drift alert |
| C010 | Inventory | Missing AS client registration owner | Cannot approve unsafe rotation |
| C011 | Inventory | Backup contains revoked C1 | Restore blocked or reconciled |
| C012 | Inventory | CA intermediate expires earlier than leaf | Alert chain dependency |
| C013 | TLS server | AS chain valid, SAN correct | Fresh HTTPS introspection succeeds |
| C014 | TLS server | AS certificate expired | TLS reject, no principal on cache miss |
| C015 | TLS server | AS certificate not yet valid | TLS reject, check clock/issuance |
| C016 | TLS server | Missing intermediate | Chain verification fails, alert |
| C017 | TLS server | CA not trusted | TLS reject, no trust-all fallback |
| C018 | TLS server | SAN belongs another hostname | Hostname validation rejects |
| C019 | TLS server | Correct CA, wrong SAN | Reject |
| C020 | TLS server | Redirect to unknown AS origin | No raw token/Basic forwarding |
| C021 | TLS server | Proxy responds 200 HTML login | Schema error, no active principal |
| C022 | TLS server | Endpoint SNI mismatch | Reject, fix routing |
| C023 | TLS server | Unsupported weak TLS settings | Reject by crypto baseline |
| C024 | TLS server | Legitimate C2 renewal same CA | Success across RS regions |
| C025 | TLS server | C2 signed by CA_new before RS trusts it | Canary catches outage |
| C026 | TLS server | CA_old removed before old endpoints retire | Regression catches trust failure |
| C027 | TLS server | New C2 served by only half backends | Drift/partial rollout detected |
| C028 | TLS server | Leaf pinning blocks valid renewal | Planned pin rollover required |
| C029 | AS mTLS | Registered ORD-C1 accepted | Correct OAuth caller identity |
| C030 | AS mTLS | Client certificate absent | AS rejects caller requiring mTLS |
| C031 | AS mTLS | Certificate belongs Payments | Orders registration rejects |
| C032 | AS mTLS | Wrong SAN but same CA | Reject identity |
| C033 | AS mTLS | Certificate expired | Reject client authentication |
| C034 | AS mTLS | Client cert signature invalid | Reject |
| C035 | AS mTLS | Client certificate chain untrusted | Reject |
| C036 | AS mTLS | Registered self-signed auth mode | Accept only registered identity |
| C037 | AS mTLS | Unregistered self-signed cert | Reject, never trust-all |
| C038 | AS mTLS | AS registration dual cert C1/C2 planned | Both only during approved overlap |
| C039 | AS mTLS | AS supports only one cert | Blue-green/migration tested |
| C040 | AS mTLS | C2 loaded but SSLContext keeps C1 | Detect/refresh pool |
| C041 | AS mTLS | Client cert identity wrong alias | AS rejects, observability identifies |
| C042 | AS mTLS | AS introspection 401 invalid_client | RS fail closed, not user revoked |
| C043 | AS mTLS | AS introspection 403 caller denied | RS fail closed, not missing user scope |
| C044 | AS mTLS | Orders caller introspects Payments token | AS caller visibility policy |
| C045 | AS mTLS | Caller cert compromised and disabled | Old identity cannot introspect |
| C046 | Binding | AS issues T1 bound to C1 | Introspection contains exact cnf thumbprint |
| C047 | Binding | T1 with verified incoming C1 | Accept if token/policy valid |
| C048 | Binding | T1 with verified incoming C2 | Reject x5t mismatch |
| C049 | Binding | T1 with no incoming client cert | Reject |
| C050 | Binding | T1 with untrusted client certificate | Reject at TLS/proof boundary |
| C051 | Binding | T1 with cert from same CA but other SAN | Reject wrong bound certificate |
| C052 | Binding | C2 renewed same key, different DER | Reject old T1, new T2 needed |
| C053 | Binding | Thumbprint computed on SPKI not cert | Test detects wrong algorithm |
| C054 | Binding | Hex digest instead of Base64URL | Reject wrong representation |
| C055 | Binding | cnf string malformed/base64 invalid | Reject |
| C056 | Binding | cnf missing for required bound profile | Reject, no Bearer downgrade |
| C057 | Binding | cnf.x5t#S256 empty | Reject |
| C058 | Binding | cnf.x5t#S256 wrong type | Reject |
| C059 | Binding | cnf.x5t#S256 decodes !=32 bytes | Reject |
| C060 | Binding | active=false + correct C1 | Token still rejected |
| C061 | Binding | expired T1 + correct C1 | Token rejected |
| C062 | Binding | wrong audience + correct C1 | Token rejected |
| C063 | Binding | insufficient scope + correct C1 | Protected action denied |
| C064 | Binding | cache HIT active, missing C1 proof | Reject |
| C065 | Binding | mTLS accepted but tenant ACL fails | Deny business access |
| C066 | Rotation | AS server leaf C1→C2 same CA | Validate all RS endpoints |
| C067 | Rotation | CA_old + CA_new overlap | Verify trust before cutover |
| C068 | Rotation | CA_old removed prematurely | Detect outage |
| C069 | Rotation | AS mTLS C1→C2 canary | Fresh handshake uses C2 |
| C070 | Rotation | Active TLS sessions stay on C1 | Pool recreation and audit |
| C071 | Rotation | Partner C2 but token T1 bound C1 | Deny |
| C072 | Rotation | Partner C2 with new token T2 bound C2 | Accept |
| C073 | Rotation | C1/T1 and C2/T2 planned overlap | Correct pair routing |
| C074 | Rotation | Legacy RS doesn't enforce cnf | Release gate fails |
| C075 | Rotation | C1 compromised, rollback proposed | Rollback blocked |
| C076 | Rotation | Certificate Secret rotated only | Check runtime selected cert |
| C077 | Rotation | Issuer alias changes SAN/SNI | Revalidate endpoint hostname |
| C078 | Rotation | Cert expire while pod offline | Reconcile before readiness |
| C079 | AS errors | AS HTTP 200 active=false | Inactive token decision |
| C080 | AS errors | AS HTTP 200 active=true | Token still needs policy and cert check |
| C081 | AS errors | AS HTTP 200 active="true" | Malformed response, no principal |
| C082 | AS errors | AS HTTP 401 caller credential failure | Verification unavailable |
| C083 | AS errors | AS HTTP 403 caller policy | Verification unavailable |
| C084 | AS errors | AS HTTP 429 | Bounded retry/backoff |
| C085 | AS errors | AS HTTP 500/503/504 | Fail closed cache miss |
| C086 | AS errors | DNS/connect timeout | Fail closed |
| C087 | AS errors | TLS hostname error | No automatic retry without fix |
| C088 | AS errors | AS outage but valid positive cache | Only approved bounded TTL |
| C089 | Cache | Positive T1 TTL exceeds exp | Test fails |
| C090 | Cache | Positive T1 used in other RS audience | Reject context |
| C091 | Cache | AS revoke T1, RS cache stale | Measured SLO/invalidation |
| C092 | Cache | Certificate C1 revoked but T1 cache positive | Sender proof still checked |
| C093 | Cache | DPoP-bound token proof missing | Deny even with cached active |
| C094 | Cache | Old active loader after revoked event | No stale resurrection |
| C095 | Cache | Cache miss after AS TLS outage | Fail closed |
| C096 | Cache | Error AS 401 negative cached as revoked | Test fails |
| C097 | Observability | Expiry alert sent but owner missing | Escalation policy fails |
| C098 | Observability | Secret C2 vs runtime C1 | Generation drift alert |
| C099 | Observability | CA trust version differs by region | Detect before outage |
| C100 | Observability | mTLS cert mismatch counter | Correct reason class |
| C101 | Observability | AS caller 401 mislabeled token revoke | Test fails |
| C102 | Observability | Raw token in TLS debug log | Redaction test fails |
| C103 | Observability | PKCS#12 password in exception | Redaction test fails |
| C104 | Observability | Per-token fingerprint as metric label | Privacy/cardinality test fails |
| C105 | Gateway | Attacker supplies X-Client-Cert | Header stripped, spoof denied |
| C106 | Gateway | Ingress bypass direct-to-RS | No unchecked bound-token path |
| C107 | Gateway | Gateway verified C1, mesh presents G1 | Trusted delegated proof only |
| C108 | Gateway | Signed delegated assertion replayed | Reject stale/mismatched context |
| C109 | Gateway | Gateway loses peer cert during failover | Bound route fails closed |
| C110 | Multi-RS | Orders cert used as Payments AS caller | Deny |
| C111 | Multi-RS | One issuer has same sub as another | Identity namespace separate |
| C112 | Multi-RS | Staging CA mounted in production | Reject configuration |
| C113 | Multi-RS | AS Region A serves C2/B C1 | Probe detects drift |
| C114 | Multi-RS | RS Region B missing CA_new | Canary blocks AS rollout |
| C115 | Multi-RS | DR restores revoked keystore C1 | Readiness denied/reconciled |
| C116 | Crypto | Compromised C1 key reported | PKI and OAuth incident workflows triggered |
| C117 | Crypto | CRL/OCSP status unavailable | Explicit PKI policy used |
| C118 | Crypto | Self-signed cert unregistered | Reject, no trust-all |
| C119 | Side effect | TLS/cnf proof fails before payment charge | No DB/payment/event mutation |
| C120 | Control | Healthy C2/T2 succeeds after rotation | Positive control rules out blanket deny |

### 22.1. Positive controls và negative controls song hành

~~~text
AS TLS healthy + valid RS caller + active T1 + matching C1
  => authorized API can succeed.

AS TLS expired or caller identity invalid
  => no verified principal for cache miss.

AS active token T1 + mismatching incoming C2
  => request denied by sender-binding policy.

AS healthy + active token + missing scope
  => request denied by authorization, not certificate error.
~~~

Một suite chỉ kiểm `403` nhưng mọi POST bị CSRF chặn có thể báo PASS giả cho scope/cnf tests. Một suite chỉ kiểm `SSLHandshakeException` mà không có valid handshake path cũng có thể vô dụng. **Luôn có success baseline thực sự.**

### 22.2. Các tiers kiểm thử

| Tier | Nên kiểm |
| --- | --- |
| Unit | DER SHA-256/Base64URL thumbprint, parser schema, invalid cases |
| Java TLS integration | Truststore, hostname, client cert selection, expiry |
| Spring HTTP integration | Actual introspector HTTP client mTLS + Bearer filter |
| Gateway integration | Verified peer cert vs forged forwarded header |
| AS staging | OAuth mTLS registration, caller authorization, cnf metadata |
| PKI sandbox | CA trust rollover, CRL/OCSP policy, compromised cert |
| Multi-region staging | Trust/secret drift, live reload, ingress routing |
| Chaos/performance | CA outage, 429, cert rotation storm, pool reuse |
| Security regression | No fail-open, no plaintext secret leakage, no cross-tenant access |

### 22.3. Kiểm business side effects

Với Payments refund/Orders create/Reports export, mọi request bị từ chối do certificate/proof/token invalid phải xác minh:
 
~~~text
no payment charge/refund committed
no order created
no queue event/export job emitted
no signed URL issued
no tenant data leaked
no credential in logs/traces
~~~

Khi test deadline/timeout, để ý request in-flight đã vượt authentication gate và policy revalidation-before-commit cho hành động nhạy cảm. HTTP response lỗi **không tự chứng minh** side effect chưa xảy ra.

### 22.4. Mock AS không thay TLS integration

Một `@MockBean OpaqueTokenIntrospector` có thể kiểm Spring authorization nhanh nhưng bỏ qua HTTP TLS handshake. Tương tự WireMock dùng HTTP localhost có thể kiểm RFC 7662 form/AS errors nhưng **không kiểm certificate trust/mTLS**. Muốn chứng minh rotation, dùng HTTPS test server với test CA, actual SSLContext và AS registration test realm; không dùng production tokens/keys.

### 22.5. Release gates chống downgrade

Một change bỏ certificate binding validator, chấp nhận header `X-Client-Cert` untrusted, đổi TLS trust manager thành trust-all hoặc bỏ audience check **phải làm tests fail**. Nếu tests vẫn xanh, chúng chưa bảo vệ security invariant.

## 23. Incident runbook: TLS, mTLS, CA và certificate-bound token

### 23.1. Điều kiện kích hoạt

- Introspection TLS handshake errors tăng ở nhiều RS.
- Certificate critical path expired/not-yet-valid, SAN mismatch.
- AS từ chối mTLS OAuth client caller mới rotate.
- Bound-token mismatch tăng sau partner certificate rotation.
- CA/root truststore drift giữa regions/pods.
- Private key, PKCS#12 password bị lộ trong logs/artifacts.
- Gateway cho phép certificate header spoof hoặc bypass enforcer.
- PKI revoked certificate nhưng vẫn được chấp nhận tại TLS edge.
- Certificate renewal controller thất bại khi gần expiry.
- Disaster recovery khôi phục identity đã revoked.
- Phát hiện unsafe trust-all/hostname bypass.

### 23.2. Triage theo thứ tự

~~~text
1. Classify path: client->RS, RS->AS, AS caller auth, or token binding?
2. Identify service, endpoint, hostname/SNI, region, gateway and caller.
3. Capture sanitized error class, never raw token/private key.
4. Compare inventory vs actual served/presented cert generations.
5. Check SAN, chain, issuer, CA trust, validity and time sync.
6. Verify AS OAuth client registration and mTLS endpoint alias.
7. If bound token: compare trusted peer leaf digest vs AS cnf.
8. Check RFC7662 response active/scope/aud/exp separately.
9. Inspect cache hard TTL, revocation/invalidation and AS replicas.
10. Determine blast radius: all RS, one caller, region or tenant.
11. Contain high-risk operations, keep verification fail closed.
12. Repair certificate/CA/registration with approved change.
13. Canary TLS + OAuth integration and negative proofs.
14. Roll out gradually, verify no trust-all fallback.
15. Monitor handshake, caller auth, token binding and cache freshness.
16. Document incident, key/token remediation and preventive tests.
~~~

### 23.3. Chọn owner

| Symptom | First owner | Điều tra |
| --- | --- | --- |
| AS server certificate expired | AS ingress/identity | Served chain, renewal controller |
| Only Orders caller 401 | Orders + AS client registry | Client cert selected, registration |
| Region B PKIX only | Platform + RS owner | Trust bundle generation |
| Payments token binding mismatch | Gateway/client/AS | C1 vs cnf, paired rotation |
| Public RS TLS expired | API gateway operations | SAN/SNI, backend listeners |
| Shared CA compromised | Security/PKI incident | Scope trust, clean CA |
| OCSP/CRL unavailable | PKI/network/security policy | Actual revocation behavior |
| Certificate Ready but OAuth fails | Runtime owner | SSLContext/pool reload |
| Raw key exposed | Incident response | Containment and rotation |
| AS 5xx while TLS healthy | AS availability | Token DB/service, not certificate |
| Token inactive while TLS healthy | OAuth grant owner | Revocation/expiry/audience |

### 23.4. Không trộn error types

~~~text
javax.net.ssl.SSLHandshakeException
caused by certificate_unknown or PKIX path errors
~~~

Exception class không đủ chứng minh token revoked. Cần biết peer role, handshake, AS HTTP response và token policy. HTTP 401 của AS có thể là RS caller certificate sai, không phải user token invalid.

### 23.5. Containment phù hợp

- Tạm dừng refunds/privileged exports nếu sender binding chưa enforce.
- Fail closed cache miss khi AS unreachable.
- Dùng positive cache còn hard TTL **chỉ khi** approved outage policy cho phép, vẫn verify sender proof mỗi request.
- Remove compromised client cert registration/trust identity.
- Revoke affected token/grant family và invalidate positive caches.
- Roll forward đến clean K2/C2, canary từng region.
- Cô lập AS replica/region có stale trust hoặc token state.
- Drain old connections sau planned rotation đúng idempotency.

### 23.6. Hành động không được làm

- `trustAllCertificates=true`, hostname verifier always true.
- Chấp nhận mọi self-signed cert chưa đăng ký.
- Cho Bearer token qua khi thiếu mTLS proof.
- Bỏ `cnf.x5t#S256` validation vì client vừa đổi C2.
- Trả `active:true` khi introspection TLS lỗi.
- Rollback compromised/private key đã revoked/expired.
- In raw token, RS secret, PKCS#12 password vào incident ticket.
- Dùng OAuth client credential của RS khác ngoài AS policy.
- Import toàn bộ staging CA vào prod truststore.
- Bỏ scope/audience/tenant ACL chỉ vì TLS handshake thành công.

### 23.7. Rollback decision tree

~~~text
Was old C1 key compromised, expired or revoked?
  YES -> rollback forbidden; forward-fix to clean identity.
  NO  -> Are dependent clients still trusting C1?
            YES -> temporary approved rollback may be possible.
            NO  -> repair trust bundles or controlled recovery.
~~~

Sau rollback phải verify fresh TLS and mTLS OAuth calls, C1 usage và remaining lifetime. Không claim restored chỉ vì Kubernetes Deployment ready.

### 23.8. Emergency CA compromise

1. Security/PKI xác định root/intermediate affected và certificates liên quan.
2. Chặn issuance của compromised CA, điều tra identity spoofing risk.
3. Chuẩn bị clean CA_new và trusted enrollment policies.
4. Nếu CA_old phải loại ngay, chấp nhận intentional fail-closed outage có kiểm soát.
5. Issue new leaf/client certs, update AS OAuth registration, RS trust/gateway.
6. Issue bound tokens T2/C2 và revoke affected token/grants.
7. Test actual mTLS handshake + introspection + cnf across RS regions.
8. Audit compromised key access, token theft, revoked state/propagation.

Nếu compromised root vẫn ở truststore, chỉ revoke một leaf không ngăn attacker dùng leaf khác do root bị lạm dụng.

### 23.9. Recovery evidence

- Live AS/RS served/presented cert generation đúng mỗi region.
- Trust bundle actually loaded vào runtime.
- Fresh TLS and mTLS handshake success, không rely C1 session cũ.
- AS OAuth client registration nhận đúng K2/C2 identity.
- Fresh synthetic active/inactive introspection semantics.
- Bound token T2/C2 positive, T1/C2 negative.
- Không có unauthorized DB/payment/queue mutation khi proof fail.
- TLS/mTLS failure rate baseline, no unsafe fallback.
- Compromised cert/token revoke evidence, cache invalidation đạt policy.
- Logs/traces không lộ private key, token, RS caller secret.

### 23.10. API client communication

Với TLS/AS dependency outage, client nên nhận external contract safe như “dịch vụ xác thực tạm thời không khả dụng”; không tiết lộ CA, PKCS#12, key compromise detail hoặc raw claims. Với token-bound mismatch sau rotation, integration owner cần lấy **new token bound to new cert**, không retry vô hạn cặp T1/C2.

### 23.11. Postmortem questions

- Sự cố ở AS HTTPS server, AS mTLS caller hay client→RS binding?
- Trust-first CA rollout/canary có đầy đủ?
- Certificate Secret update có SSLContext/pool reload?
- Trust bundle drift ở regions/pods nào?
- Có accepted forged certificate header hoặc gateway bypass?
- Private key lộ qua CI/log/ticket/sidecar nào?
- AS registration đã check SAN/subject và caller privileges?
- T1 bound C1 đã được thay đúng bởi T2/C2?
- Có silent Bearer fallback, cached principal stale quá exp?
- Có protected business action sau authn/sender-proof failure?
- Test nào còn thiếu và owner sửa trong release nào?

## 24. Checklist production cho quản lý certificate

### 24.1. Inventory, cấp phát và private key

1. **Ownership:** Mọi certificate trên critical path có owner/on-call?
2. **Purpose:** AS HTTPS, RS HTTPS, client mTLS, CA được phân loại riêng?
3. **Identity:** SAN/subject/DN đúng AS OAuth registration?
4. **Issuer policy:** CA không cho phép self-issue identity trái quyền?
5. **Environment:** Dev/staging/prod trusts/keys tách biệt?
6. **Private key:** Không xuất hiện Git/container/log/ticket/CI?
7. **Key custody:** Secret manager/HSM/PKCS#12 access audited?
8. **Crypto baseline:** Algorithm/key size/signature theo chính sách?
9. **EKU/KU:** serverAuth/clientAuth phù hợp certificate role?
10. **Validity:** Leaf/CA chain NotBefore/NotAfter được kiểm?
11. **Dependencies:** Inventory map AS/RS/partners/regions/tokens bound?
12. **AS registration:** tls_client_auth SAN/subject constraints và permissions đúng?
13. **Approval:** CSR/cert issuance/change có signed-off ticket?
14. **Audit:** Key issuance/rotation/decommission events có records tin cậy?

### 24.2. TLS, SNI, hostname và truststore

15. **Transport:** AS introspection/revoke/token dùng HTTPS với peer validation?
16. **Hostname:** SAN matches actual URI/SNI hostname?
17. **Chain:** Leaf+intermediates đầy đủ và root đúng trust anchor?
18. **No trust-all:** Không có TrustManager accept-any-cert?
19. **No hostname bypass:** Không có HostnameVerifier always-true?
20. **Redirect:** Không forward raw tokens/credentials tới untrusted origin?
21. **Endpoint aliases:** AS mTLS aliases/config đúng registered endpoints?
22. **Trust bundle:** CA_new được loaded trước AS chuyển server chain?
23. **Java stack:** Introspector thực sự dùng configured SSLContext?
24. **Protocols:** Weak TLS/ciphers bị disable theo baseline?
25. **PKI revocation:** CRL/OCSP/trust deny strategy được kiểm?
26. **Clock:** Time synchronization không làm false not-yet-valid/expired?
27. **Live probe:** Check served cert tại từng region/backend?
28. **CA rollover:** Không bỏ sót intermediates/clients old JDK?
29. **Trust isolation:** Không import staging roots vào production?
30. **Certificate pinning:** Nếu dùng, pin rollover được thiết kế trước?

### 24.3. OAuth mTLS caller authentication

31. **Client identities:** Orders/Payments/Reports không reuse private key vô lý?
32. **Registration:** AS kiểm registered SAN/DN/client ID?
33. **Self-signed method:** Chỉ accept enrolled cert theo contract?
34. **Caller privileges:** AS introspection authorization theo audience?
35. **Client alias:** Java KeyManager chọn đúng cert?
36. **Hot reload:** New SSLContext/connection pools thực sự dùng C2?
37. **No cert:** AS rejects caller khi mTLS required?
38. **Wrong cert:** Untrusted/wrong SAN cert bị AS reject?
39. **AS 401:** Không map sai thành user token revoked?
40. **AS 403:** Không nhầm thiếu user scope?
41. **AS outage:** Fail closed cache misses, bounded timeout/retries?
42. **No downgrade:** Không fallback Basic trừ khi AS registration cho phép?

### 24.4. Certificate-bound opaque token

43. **RFC 8705:** AS introspection có `cnf.x5t#S256` khi token bound?
44. **DER:** SHA-256 của toàn bộ X.509 leaf DER, không SPKI?
45. **Encoding:** Base64URL-no-padding và 32-byte decoded digest?
46. **Correct peer:** So certificate client→RS, không phải RS→AS?
47. **Verified TLS:** Certificate từ authenticated TLS boundary?
48. **No header trust:** Strip incoming X-Client-Cert untrusted?
49. **No missing proof:** Bound token thiếu client cert bị reject?
50. **Cache HIT:** mTLS proof kiểm mỗi request?
51. **No cnf downgrade:** Missing/malformed cnf của bound profile bị reject?
52. **Issuer:** Token issuer đúng resource/trust context?
53. **Audience:** Expected `aud` exact match?
54. **Scope:** OAuth authority và business action check?
55. **Time:** `exp/nbf` validity check đúng?
56. **Tenant ACL:** Cert match không thay owner/tenant authorization?
57. **Pair migration:** C1/T1→C2/T2 coordinated?
58. **Reissued cert:** Same public key nhưng new leaf có fingerprint khác?
59. **Compromise:** PKI cert block và OAuth revoke phối hợp?
60. **No stale token:** Cache positive không kéo quá token `exp`?

### 24.5. Rotation, automation và DR

61. **Expiry alerts:** Renewal lead phù hợp cert lifetime?
62. **CA trust-first:** CA_new đến clients trước server C2 rollout?
63. **Canary:** Fresh AS HTTPS/introspection + mTLS test đúng stack?
64. **Multi-region:** Rollout/test tất cả eligible regions?
65. **Runtime proof:** Served/presented C2, không chỉ Secret changed?
66. **Rollout approval:** Owner/change ticket và monitoring?
67. **Safe rollback:** Không quay về expired/revoked/compromised C1?
68. **Retirement:** Old cert/CA/trust/registration removed đúng window?
69. **Bound token:** New token T2 issued/used with C2?
70. **CA outage:** Renewal controller retries bounded và staggered?
71. **DR:** Restore trust bundle/secret/AS registration and token state?
72. **Clock:** Không chấp nhận expired certificate bằng tolerance quá lớn?
73. **PKCS#12:** Keystore/truststore versions và passwords không bị lộ?
74. **Cert-manager:** Secret rotation làm actual pods reload hoặc restart?

### 24.6. Observability, testing và incident

75. **Metrics:** Expiry, TLS errors và issuer/caller reasons phân biệt?
76. **Caller auth:** AS 401/403 theo RS client/region observable?
77. **Bound mismatch:** Separate sender-proof deny và token inactive?
78. **Redaction:** Raw token/private key/password không vào logs/traces?
79. **Metric labels:** Không có per-token/cert PII hay high cardinality?
80. **Audit:** Issuance, rotation, PKI revoke, OAuth revoke tách event types?
81. **Tests:** Positive T1/C1 và negative T1/C2 được kiểm?
82. **Tests:** Forged forwarded client-cert header bị reject?
83. **Tests:** AS caller cert expired/untrusted dẫn tới fail closed?
84. **Tests:** CA root rollout drift theo region bị phát hiện?
85. **Tests:** Token cache HIT vẫn yêu cầu sender proof và hard TTL?
86. **Tests:** Protected business side effects không chạy khi authn fail?
87. **AS staging:** Client registration/AS cnf metadata được contract test?
88. **Incident:** Leak/CA compromise/renewal failure có runbook?
89. **Escalation:** Critical cert expiry alert tới đúng owner?
90. **Regression gate:** Bỏ hostname/cnf check làm integration tests fail?
91. **Secure export:** Forensic certificate query/log access audited?
92. **Recovery:** Fresh TLS + OAuth checks trước khi close incident?

### 24.7. Maturity levels

| Mức | Evidence |
| --- | --- |
| Chưa đủ | Certificate file tồn tại nhưng không inventory hoặc expiry monitoring |
| Cơ bản | HTTPS chain/hostname/private key và renewed leaf đúng |
| Khá | mTLS caller registration, canary rotation và owner/runbook |
| Tốt | Paired bound-token rotation, trust-first CA rollover, no-downgrade tests |
| Vận hành được | Multi-region drift, automated lifecycle, incident response và security gates |

Bảng là maturity guidance học tập, không phải PKI compliance certification.

## 25. Lab: xoay certificate và kiểm chứng opaque token binding

### 25.1. Mục tiêu lab

Dựng **môi trường test độc lập** gồm:

- Test CA_OLD và CA_NEW, cert AS-C1/AS-C2 cho HTTPS introspection.
- OAuth client `orders-rs` có ORD-C1/ORD-C2 dùng xác thực mTLS tới AS test realm.
- Partner có PARTNER-C1/PARTNER-C2 dùng tại Payments protected resource.
- AS mock/test realm phản hồi RFC 7662 opaque token metadata, gồm `cnf.x5t#S256`.
- Payments RS (hoặc trusted gateway) thật sự kiểm verified TLS peer certificate và token binding.
- TLS truststores/keystores có versions rõ, không dùng trust-all.
- Synthetic test tokens T1 bound PARTNER-C1, T2 bound PARTNER-C2.

**Không sử dụng production certificates, private keys, OAuth tokens hoặc endpoint.** Lab chỉ kiểm các invariants; bản này không thực thi test hay triển khai ứng dụng.

### 25.2. Fixture giả lập

~~~text
AS HTTPS old cert:     AS-C1, SAN=auth.test.local, issued by CA_OLD
AS HTTPS new cert:     AS-C2, SAN=auth.test.local, issued by CA_NEW
Orders AS caller old:  ORD-C1, SAN=orders-rs, correct AS client registration
Orders AS caller new:  ORD-C2, SAN=orders-rs, registered before cutover
Partner old cert:      PARTNER-C1
Partner new cert:      PARTNER-C2
T1 opaque token:       active=true, aud=Payments, cnf(PARTNER-C1)
T2 opaque token:       active=true, aud=Payments, cnf(PARTNER-C2)
T_invalid:             active=false
Trust bundle A:        CA_OLD only
Trust bundle B:        CA_OLD and CA_NEW
Trust bundle C:        CA_NEW only
~~~

Để so thumbprint, test code phải tính hash SHA-256 trên **DER bytes** của actual PARTNER-C1/C2, không gõ một chuỗi synthetic ngẫu nhiên vào `cnf` rồi kỳ vọng cryptographic match.

### 25.3. Các bước tích hợp test cơ bản

~~~text
1. Load AS-C1 under CA_OLD, configure Orders trust bundle A.
2. Prove Orders fresh HTTPS introspection with valid RS caller ORD-C1.
3. Prove T1 + PARTNER-C1 request to Payments succeeds if scope/ACL pass.
4. Prove T1 + PARTNER-C2 fails x5t certificate binding.
5. Prove T_invalid + PARTNER-C1 fails token authentication.
6. Prove T1 + PARTNER-C1 but wrong audience fails token policy.
7. Stage CA_NEW into Orders trust bundle B and verify runtime reload.
8. Rotate AS leaf AS-C1 to AS-C2, keep hostname SAN correct.
9. Verify Orders can still fresh-introspect, now against AS-C2.
10. Stage ORD-C2 at AS client registration, canary fresh mTLS handshake.
11. Recreate Orders TLS connection pool, verify ORD-C2 actually presented.
12. Issue T2 bound PARTNER-C2, then test T2+C2 succeeds.
13. Switch partner traffic to T2+C2; old T1+C1 only in approved window.
14. Revoke T1 and retire PARTNER-C1; verify deny across RS paths.
15. Remove CA_OLD only after no AS/RS dependencies remain.
16. Verify metrics/audit show served and presented cert generations.
~~~

Một step `new Kubernetes Secret created` không đồng nghĩa step `Orders presented ORD-C2 during TLS handshake`. Lab phải quan sát endpoints thực tế.

### 25.4. Negative tests bắt buộc

| Test | Expected |
| --- | --- |
| AS-C2 được phục vụ trước khi Orders trust CA_NEW | TLS rejects AS, no fail-open |
| ORD-C2 sai SAN dù CA trusted | AS rejects client auth |
| PARTNER-C2 certificate + token T1 bound C1 | Payments denies |
| Client không trình cert nhưng dùng bound T1 | Payments denies |
| Client tự gửi `X-Client-Cert: PARTNER-C1` không có mTLS | Gateway/RS denies |
| PARTNER-C1 bị PKI revoked nhưng token T1 active | TLS/trust rejects, OAuth policy assessed |
| T1 revoked ở AS nhưng C1 trusted | Token-level deny |
| T2 active nhưng thiếu payments.write | 403, no payment side effect |
| AS HTTP 401 caller auth failure | Verification unavailable, not revoked user token |
| AS network/TLS outage + cache miss | Fail closed |
| C1 compromised and rollback requested | Rollback forbidden |
| AS-C2 valid nhưng hostname sai | TLS hostname check rejects |
| Only region A trusts CA_NEW | Drift detected, rollout gate fails |
| Client cert selected from wrong PKCS#12 alias | Handshake/AS registration rejects |
| Cache active T1 hit without incoming client proof | Reject |

### 25.5. Kiểm tra kết quả theo ba góc nhìn

**AS TLS/caller side:**
 
~~~text
actual server leaf = AS-C2
accepted OAuth caller = orders-rs using ORD-C2
token introspection T2 = active true, cnf(PARTNER-C2)
token introspection T1 after revoke = active false
~~~

**Payments inbound/resource side:**
 
~~~text
trusted incoming TLS peer leaf = PARTNER-C2
raw token = T2 (never logged)
token binding thumbprint = SHA256 DER PARTNER-C2
expected audience = Payments
required scope and tenant ACL = satisfied
~~~

**Operations side:**
 
~~~text
certificate inventory generation = C2
renewal/rotation change approved and auditable
runtime trust CA_NEW applied in all eligible regions
AS client registration and live handshake agree
no old C1 usage after approved deadline
no raw token/key material in logs or CI
~~~

### 25.6. Đánh giá lab

| Tiêu chí | Pass khi |
| --- | --- |
| Certificate identity | SAN/chain/validity/registration kiểm được |
| Client authentication | ORD-C1 và ORD-C2 dùng AS mTLS đúng profile |
| Token binding | T1/C1 và T2/C2 accept; T1/C2 deny |
| Token policy | active, aud, scope, exp và business ACL enforced |
| Trust-first rollover | CA_NEW được phân phối trước AS-C2 |
| Runtime reload | Served/presented C2 quan sát được, không chỉ file update |
| Fail-closed | Unknown AS state/cert proof không tạo principal |
| Security regression | Bỏ hostname/cnf check khiến negative tests fail |
| Privacy | Tokens/private keys/passwords không vào telemetry |
| Recovery | Owner/runbook/rollback guard và evidence đầy đủ |

### 25.7. Câu hỏi tự đánh giá

- AS HTTPS certificate và cert dùng OAuth `tls_client_auth` có cùng trust boundary không?
- RS nên so `cnf.x5t#S256` với cert nào khi gọi protected resource?
- Tại sao cùng private key mà cert reissued vẫn đòi token mới?
- Nếu TLS terminate tại gateway, một forwarded client-cert header có đủ không?
- Khi AS TLS certificate expired, token đã chắc chắn revoked chưa?
- CRL/OCSP revoked cert có tự làm `active:false` ở AS không?
- Nếu AS client cert C2 đã nằm trong Secret, điều gì chứng minh TLS pool đã dùng nó?
- Root CA_new nên được rollout trước hay sau server C2?
- Khi C1 bị compromise, có được rollback C1 để phục hồi không?
- Tại sao RS positive cache vẫn phải kiểm sender certificate mỗi request?

## 26. Kết luận: certificate là một phần của OAuth trust boundary

Trong hệ thống opaque access token, certificate giữ hai vai trò vận hành lớn: **bảo vệ đường truyền và danh tính TLS/mTLS**, đồng thời có thể **ràng buộc token với client certificate**. Vì thế, certificate lifecycle phải được thiết kế cùng token introspection, scope/audience/expiration, revocation và resilience — nhưng không được đánh đồng chúng.

Những điểm cốt lõi:

1. **Phân biệt đúng identity:** AS HTTPS server cert, RS HTTPS server cert, OAuth mTLS caller cert và certificate bound vào token đều có owner/trust boundary riêng.
2. **Không bỏ TLS peer validation:** Chain, hostname/SAN, validity, crypto baseline và registered client identity phải được enforce; tuyệt đối không dùng trust-all để chữa outage.
3. **Hiểu đúng RFC 8705:** `cnf.x5t#S256` là SHA-256 của DER leaf client cert ở protected resource request, Base64URL không padding; RS phải check against authenticated peer.
4. **Introspection không tự kiểm mTLS của incoming caller:** `OpaqueTokenIntrospector.introspect(String)` không cung cấp request TLS context; cần request-aware RS/gateway enforcement.
5. **Server cert renewal khác token-bound rotation:** AS HTTPS C1→C2 thường không đòi cấp lại opaque tokens; partner C1→C2 cần issue T2 bound C2 nếu T1 bound C1.
6. **CA rollover cần trust-first:** Phân phối CA_new và verify loaded trust bundles trước server/AS endpoint cutover.
7. **Private key compromise cần xử lý cả PKI và OAuth khi liên quan:** Certificate revocation và RFC 7009 token revocation là hai state/propagation khác nhau.
8. **Secret updated không phải runtime loaded:** Giám sát actual presented cert, SSLContext, connection pools, ingress/SNI, regions và canary OAuth backchannel.
9. **Resilience không phải fail-open:** AS TLS outage/RS mTLS auth error làm trạng thái token unknown; với cache miss không có verified evidence phải từ chối.
10. **Security assurance cần negative tests:** C1/T1 positive, C2/T1 negative, missing cert, spoofed header, wrong audience, expired token, trust drift, no side effects.
11. **Operations cần owner và chứng cứ:** Inventory, expiry alerts, renewal automation, approval, audit, runbook, CA compromise recovery và protected secret storage.
12. **Quản lý vòng đời theo đúng cặp credential/token:** Không rollback compromised identity và không bỏ `cnf` để chữa mismatch sau rotation.

Một luồng quyết định an toàn:

~~~text
API request with opaque token T and client certificate C
  -> Verify TLS peer/certificate and trusted gateway boundary
  -> Introspect T through trusted AS TLS or approved bounded cache
  -> Require active=true + issuer/audience/exp/scope policy
  -> If T is certificate-bound, verify cnf.x5t#S256 == hash(DER(C))
  -> Enforce tenant/object/business authorization
  -> Allow only when all checks pass
  -> Else deny/fail closed and emit sanitized observable error
~~~

**Câu hỏi cốt lõi:** *Certificate nào đang được thực sự trình tại điểm thực thi, ai đã xác minh nó, opaque token đã được AS ràng buộc với identity nào, và quy trình rotation có giữ nguyên mọi bảo đảm ấy không?*

## Tiêu chuẩn và tài liệu tham khảo

- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS client registration, endpoint aliases và `cnf.x5t#S256` binding.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, token metadata, caller authentication và caching.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): AS token revocation protocol, khác PKI certificate revocation.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): OAuth roles, grants, token/client authentication.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): bearer token risks và HTTP error semantics.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): sender-constrained tokens, token leakage risks.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): JWK-bound tokens, phân biệt với certificate-bound mTLS.
- [RFC 5280 — Internet X.509 Public Key Infrastructure Certificate and CRL Profile](https://www.rfc-editor.org/rfc/rfc5280): certificate validation, extensions, CRL.
- [RFC 8446 — The Transport Layer Security (TLS) Protocol Version 1.3](https://www.rfc-editor.org/rfc/rfc8446): TLS 1.3 protocol and authentication.
- [RFC 9325 — Recommendations for Secure Use of TLS and DTLS](https://www.rfc-editor.org/rfc/rfc9325): current TLS operational security recommendations.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): introspection and custom introspector.
- [Spring Security — OpaqueTokenIntrospector API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html): interface contract.
- [Spring Boot — SSL](https://docs.spring.io/spring-boot/reference/features/ssl.html): SSL bundles, certificate material and configuration.
- [Spring Framework — HTTP Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): client request factories and TLS integration.
- [cert-manager — Certificate Resource](https://cert-manager.io/docs/usage/certificate/): Kubernetes certificate lifecycle management.
- [SPIFFE — Overview](https://spiffe.io/docs/latest/spiffe-about/overview/): workload identities and certificate-based authentication.
- [OpenJDK — X509Certificate API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/security/cert/X509Certificate.html): DER encoding and certificate access.
- [OWASP Transport Layer Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transport_Layer_Security_Cheat_Sheet.html): TLS deployment and validation practices.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): key/secret custody and access.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): sensitive-data exclusion and event logging.
