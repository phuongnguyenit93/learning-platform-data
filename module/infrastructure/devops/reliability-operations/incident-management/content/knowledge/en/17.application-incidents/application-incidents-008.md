# Kiểm tra chứng thư, token hoặc thông tin xác thực hết hạn

Một ứng dụng vẫn chạy bình thường nhưng bắt đầu nhận HTTP 401 từ API đối tác. Một nhóm pod không thể mở kết nối TLS mới sau khi chứng thư client hết hạn. Một worker chạy được nhiều giờ rồi đột ngột không đọc được secret manager vì credential lease không được gia hạn. Một số người dùng vẫn thao tác được nhờ session cũ, trong khi đăng nhập mới thất bại. Dashboard tổng thể có thể vẫn xanh nếu phần lớn request chưa tới thời điểm refresh hoặc chưa tạo kết nối mới.

Những triệu chứng này thường bị gọi chung là “lỗi token” hoặc “lỗi certificate”, nhưng nguyên nhân có thể rất khác nhau: **hết hạn, bị thu hồi, chưa đến thời điểm có hiệu lực, sai issuer/audience, sai hostname, thiếu trust chain, lệch đồng hồ, key rotation chưa đồng bộ, quyền bị thay đổi hoặc cache giữ thông tin cũ**. Mỗi loại cần một cách xác minh và khôi phục khác nhau.

**Hết hạn không đồng nghĩa bị thu hồi; token hợp lệ về chữ ký không đồng nghĩa được phép gọi API; chứng thư còn hạn không đồng nghĩa được tin cậy.** Ứng cứu phải xác định danh tính nào đang được dùng, ai phát hành, thời điểm hiệu lực, phạm vi quyền, consumer nào còn giữ phiên bản cũ và dependency nào từ chối. Không chia sẻ bearer token, private key, password hay credential value vào incident bridge để “kiểm tra nhanh”.

Bài thuộc chương **Sự cố ứng dụng** của module **DEVOPS_INCIDENT_MANAGEMENT**. Module xây dựng năng lực quản lý sự cố từ phát hiện, phân cấp ảnh hưởng, tổ chức Incident Command, điều tra, giảm thiểu và xác nhận khôi phục; đồng thời học truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó. Bài tập trung vào **kiểm tra chứng thư, token hoặc thông tin xác thực hết hạn** trong API, OAuth/OIDC, mTLS, service identity, secret manager, database và tích hợp bên ngoài. Ví dụ và mốc thời gian là giả định học tập; production phải tuân thủ quyền, security policy, quy trình rotation và emergency change của tổ chức.

> **Nguyên tắc điều tra:** Xác minh **loại credential, issuer, thời gian hiệu lực, scope, phiên bản và consumer** bằng metadata/audit/telemetry được phép. Không đọc, copy, log, decode hoặc gửi giá trị bí mật. Khi nghi credential bị lộ hoặc dùng trái phép, kích hoạt Security Incident Response theo policy thay vì chỉ coi là lỗi availability.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt certificate, access token, refresh token, API key, password, workload identity, secret lease và signing key.
2. Phân biệt expired, revoked, not-yet-valid, invalid signature, wrong issuer/audience, hostname mismatch, untrusted chain và permission denied.
3. Đọc metadata X.509: subject, SAN, issuer, serial, notBefore/notAfter, key usage, extended key usage và chain.
4. Phân tích token claims và vòng đời OAuth/OIDC: exp, nbf, iat, iss, aud, scope, kid, JWKS và refresh behavior.
5. Xác định clock skew, time synchronization, TTL/lease renewal và credential cache có thể tạo lỗi như thế nào.
6. Điều tra nguồn phát hành, secret manager, workload identity, app runtime và dependency chấp nhận credential.
7. Lập kế hoạch rotation có overlap hoặc phương án thay thế, kiểm soát revoke, approval, canary và rollback.
8. Tổ chức Incident Command, bảo vệ bằng chứng, truyền thông và xác nhận recovery qua new connections/token refresh.
9. Cải thiện expiry monitoring, consumer inventory, runbook, alert và diễn tập không đổ lỗi.

## 1. Phân loại thông tin xác thực

| Loại | Chức năng | Metadata cần xem | Rủi ro chính |
| --- | --- | --- | --- |
| **X.509 certificate** | Chứng minh danh tính máy chủ/client hoặc ký. | Subject, SAN, issuer, serial, validity, EKU, chain. | Expiry, trust, hostname, key mismatch, revocation. |
| **Private key** | Chứng minh quyền sở hữu certificate hoặc ký dữ liệu. | Key reference/version, algorithm, rotation metadata. | Lộ khóa, sai cặp cert/key, quyền truy cập. |
| **Access token** | Cho phép truy cập resource trong scope/thời hạn. | Issuer, audience, expiry, scope, key ID. | Expired, revoked, wrong audience, replay, overprivilege. |
| **Refresh token** | Xin access token mới theo policy. | Expiry, rotation family/status, client binding. | Reuse detection, revocation, token family invalidation. |
| **API key** | Nhận diện ứng dụng hoặc client theo provider policy. | Key ID/label, created/expiry/revoked, scope. | Lộ key, rotate thiếu consumer, quyền quá rộng. |
| **Password/service credential** | Xác thực user/service với database/API. | Account status, password rotation time, policy. | Expiry, reset, lockout, stale consumers. |
| **Workload identity** | Cấp danh tính động cho workload. | Service account, issuer, audience, lease, binding. | Token projection/renewal, IAM binding, clock. |
| **Secret lease** | Credential động có thời hạn do secret system cấp. | Lease ID, TTL, renewal status, role. | Lease hết hạn, renewal lỗi, revoke. |
| **Signing/encryption key** | Ký hoặc mã hóa dữ liệu/token. | Key ID, algorithm, active/retiring state, version. | Key rotation lệch, dữ liệu không giải mã/xác minh được. |

### Ba khái niệm không được nhầm

- **Authentication:** danh tính được xác thực là ai hoặc workload nào?
- **Authorization:** danh tính đó được phép làm gì trên resource nào?
- **Trust/validation:** bên nhận có tin issuer, certificate chain, signature và các điều kiện thời gian không?

Một token có chữ ký hợp lệ vẫn có thể nhận 403 vì scope/role không đủ. Một certificate còn hạn vẫn có thể bị từ chối vì CA không được tin cậy hoặc SAN không khớp. Một password đúng vẫn có thể thất bại vì account bị khóa hoặc không còn quyền truy cập.

## 2. Bản đồ vòng đời credential

~~~mermaid
flowchart TD
    A["Issuer / CA / Identity Provider / Secret Manager"] --> B["Issue credential version"]
    B --> C["Store and distribute securely"]
    C --> D["Workload / process / SDK loads credential"]
    D --> E["Cache, connection pool, token refresh"]
    E --> F["API / DB / peer validates identity"]
    F --> G["Authorization and business operation"]
    B -. "expiry / rotation / revoke metadata" .-> H["Audit and monitoring"]
    C -. "sync / permission / lease" .-> H
    D -. "loaded version / reload result" .-> H
    F -. "auth / TLS outcome" .-> H
    G --> I["Recovery verification"]
~~~

### Các trạng thái trong vòng đời

1. **Issued:** issuer tạo certificate/token/key/credential.
2. **Published:** metadata và public validation material được phân phối.
3. **Stored:** secret hoặc private key được lưu trong hệ thống được phê duyệt.
4. **Delivered:** consumer được quyền lấy đúng version.
5. **Loaded:** process/SDK/sidecar thực sự nạp credential.
6. **Used:** request/connection sử dụng credential đó.
7. **Accepted:** peer xác thực và cấp quyền theo policy.
8. **Renewed/rotated:** credential mới được cấp và consumer chuyển đổi.
9. **Expired/revoked/retired:** credential cũ không còn được chấp nhận theo thời gian hoặc policy.

**Issuer hiển thị version mới không chứng minh mọi consumer đã load version đó.** Secret manager cấp lease mới không chứng minh connection pool đã dùng lease mới. Pod Ready không chứng minh token refresh sau một giờ sẽ thành công.

## 3. Phân biệt hết hạn, thu hồi và các lỗi validation

| Trạng thái/lỗi | Ý nghĩa | Bằng chứng nên kiểm tra |
| --- | --- | --- |
| **Expired** | Thời gian hiện tại vượt quá thời hạn hiệu lực. | notAfter/exp, clock nguồn xác minh, issuer metadata. |
| **Not yet valid** | Thời điểm hiện tại trước notBefore/nbf. | Validity start, iat/nbf, clock skew. |
| **Revoked** | Issuer/admin đã thu hồi trước hoặc trong thời hạn. | Revocation status, audit, token family/account state. |
| **Disabled/locked** | Account/API key/client/service identity bị vô hiệu hoặc khóa. | Account status, policy/audit. |
| **Invalid signature** | Chữ ký không xác minh được bằng key/algorithm phù hợp. | kid, JWKS/key version, algorithm policy, token integrity. |
| **Wrong issuer** | Token/certificate đến từ issuer không được chấp nhận. | iss, certificate issuer, trust configuration. |
| **Wrong audience** | Credential được cấp cho resource khác. | aud, resource identifier, client config. |
| **Insufficient scope/role** | Danh tính hợp lệ nhưng không có quyền cần thiết. | scope, claims, role mapping, authorization policy. |
| **Hostname/SAN mismatch** | Certificate không đại diện hostname đang kết nối. | DNS name, SNI, SAN, endpoint configuration. |
| **Untrusted chain** | Chain không dẫn tới trust anchor được chấp nhận. | Intermediate/root CA, trust store, path validation. |
| **Key mismatch** | Private key không tương ứng public key/certificate. | Key/certificate version metadata và kiểm tra tương thích an toàn. |
| **Clock skew** | Đồng hồ các bên khác nhau khiến credential bị coi là quá sớm/quá hạn. | NTP status, time offset, timestamp source. |
| **Permission denied at secret source** | Workload không được phép lấy credential. | IAM/RBAC decision, service identity, secret path. |
| **Provider unavailable** | Peer/issuer/secret system không phục vụ được. | Provider health, DNS/network, timeout, rate limit. |

### Vì sao phân biệt quan trọng?

Nếu token hết hạn, refresh hoặc cấp token mới có thể phù hợp. Nếu token bị revoke do compromise, chỉ refresh theo cùng family có thể tiếp tục dùng một chuỗi credential không an toàn. Nếu certificate còn hạn nhưng sai hostname, cấp lại certificate cho đúng identity hoặc sửa endpoint có thể cần thiết; gia hạn certificate hiện tại không giải quyết. Nếu 403 do scope, rotate secret có thể không thay đổi quyền.

## 4. Chẩn đoán lỗi xác thực theo triệu chứng

HTTP status và TLS error là tín hiệu, không phải kết luận root cause.

| Triệu chứng | Khả năng | Điều cần phân biệt |
| --- | --- | --- |
| **401 Unauthorized** | Token/password/API key thiếu, sai, hết hạn hoặc không được xác minh. | Issuer, signature, expiry, credential source, auth scheme. |
| **403 Forbidden** | Danh tính hợp lệ nhưng thiếu quyền hoặc policy từ chối. | Scope, role, tenant policy, entitlement, resource ACL. |
| **400 invalid_grant** | Refresh token/authorization grant không còn hợp lệ. | Expiry, revoke, reuse detection, redirect/client binding. |
| **invalid_client** | Client authentication thất bại. | Client secret/key, client disabled, auth method. |
| **invalid_audience** | Token không dành cho resource nhận. | aud/resource identifier và token request parameters. |
| **TLS certificate expired** | Một certificate trong đường xác thực đã quá notAfter. | Server cert, client cert, intermediate, trust store. |
| **certificate unknown/untrusted** | Peer không tin chain/issuer hoặc không tìm được trust anchor. | CA bundle, intermediate chain, trust rotation. |
| **hostname mismatch** | Hostname kết nối không khớp SAN. | SNI, DNS, endpoint và certificate identity. |
| **handshake failure** | Có thể sai protocol/cipher, client cert, trust, key hoặc policy. | TLS alerts/log hai phía và phiên bản TLS. |
| **AccessDenied từ secret manager** | Workload không lấy được credential. | IAM role, workload identity, path/version permission. |
| **Connection refused/timeout** | Network/listener/provider issue. | Không kết luận credential sai nếu chưa tới bước auth. |

### Đừng chỉ nhìn status code

Một gateway có thể trả 401 thay cho lỗi TLS upstream; một SDK có thể biến mọi token refresh error thành “unauthorized”; một proxy có thể trả 403 trước khi request tới ứng dụng. Hãy xác định **bên nào phát sinh lỗi** qua trace/span, gateway logs và provider audit trong quyền truy cập.

## 5. Chứng thư X.509: các trường quan trọng

Certificate X.509 chứa thông tin danh tính, issuer, public key, mục đích sử dụng và khoảng thời gian có hiệu lực.

| Trường | Ý nghĩa | Câu hỏi điều tra |
| --- | --- | --- |
| **Subject** | Danh tính được mô tả trong certificate. | Có đúng service/organization cần xác thực? |
| **Subject Alternative Name (SAN)** | DNS/IP/URI identities được chứng thư đại diện. | Hostname/URI đang kết nối có nằm trong SAN? |
| **Issuer** | CA hoặc issuer ký certificate. | Issuer có được trust store chấp nhận? |
| **Serial Number** | Định danh certificate do issuer cấp. | Có khớp revocation record/audit? |
| **notBefore** | Thời điểm bắt đầu có hiệu lực. | Certificate đã đến thời điểm được dùng chưa? |
| **notAfter** | Thời điểm hết hiệu lực. | Có đủ thời gian cho rollout/connection refresh? |
| **Key Usage** | Mục đích sử dụng khóa ở mức cơ bản. | Có phù hợp digitalSignature/keyEncipherment? |
| **Extended Key Usage (EKU)** | Mục đích như serverAuth/clientAuth. | Certificate có đúng vai trò client hay server? |
| **Basic Constraints** | Xác định CA hay end-entity và giới hạn path. | Chain có hợp lệ? |
| **Authority/Subject Key Identifier** | Hỗ trợ liên kết chain. | Intermediate có đúng key? |
| **Signature Algorithm** | Thuật toán issuer dùng ký. | Có được policy hiện hành cho phép? |
| **Public Key** | Khóa công khai gắn với danh tính. | Có đúng cặp với private key consumer? |

### Certificate còn hạn vẫn có thể lỗi

- SAN không chứa hostname.
- Client certificate dùng sai EKU.
- Intermediate CA thiếu hoặc không đúng.
- Trust store của container/sidecar chưa cập nhật.
- Certificate bị revoke và peer kiểm tra revocation.
- Server gửi chain không đầy đủ.
- TLS version/cipher/signature algorithm không tương thích.
- SNI gửi hostname khác với endpoint mong muốn.
- Certificate được load vào process nhưng TLS context chưa reload.

## 6. Kiểm tra validity và chain mà không lộ private key

Dùng công cụ được tổ chức phê duyệt để đọc metadata certificate. Ví dụ OpenSSL dưới đây chỉ kiểm tra certificate/public chain; đường dẫn và hostname là placeholder. Không đưa private key hoặc secret vào command line.

~~~bash
# Đọc metadata của certificate public.
openssl x509 -in <certificate-file> -noout \
  -subject -issuer -serial -dates -ext subjectAltName \
  -ext extendedKeyUsage -ext keyUsage

# Xác minh chain với CA bundle được phê duyệt.
openssl verify -CAfile <trusted-ca-bundle> <certificate-file>

# Kiểm tra endpoint TLS và hostname; output cần được làm sạch trước khi chia sẻ.
openssl s_client -connect <host>:443 -servername <host> \
  -verify_return_error -showcerts
~~~

### Lưu ý khi đọc kết quả

- notAfter gần hiện tại là tín hiệu expiry risk; cần xem timezone và đồng hồ xác minh.
- Kết quả verify thành công chỉ nói chain được xác minh theo trust input và điều kiện phép thử; không chứng minh ứng dụng production dùng cùng trust store hoặc endpoint.
- s_client có thể in certificate chain và thông tin server; không paste toàn bộ vào chat/ticket.
- Kiểm tra hostname bằng SNI đúng với endpoint thật.
- Không dùng option bỏ xác minh certificate để “xem có kết nối được không” như một mitigation.
- Không đưa private key vào shell arguments, history, process listing hoặc log.

### Server certificate và client certificate

Trong TLS một chiều, client thường xác minh server certificate. Trong mTLS, server cũng xác minh client certificate. Vì vậy “certificate expired” có thể thuộc:
- server cert ở API provider;
- client cert do ứng dụng gửi;
- intermediate/root CA trong chain;
- certificate của sidecar/proxy hoặc service mesh;
- certificate trong trust store của container/runtime.

Phải xác định **bên nào đang xác minh certificate nào** trước khi rotation.

## 7. Chain, trust store, SAN, SNI và revocation

### Chain validation

Một chain thường nối end-entity certificate tới intermediate CA và trust anchor. Lỗi có thể xảy ra nếu:
- server không gửi intermediate;
- client không có đúng CA bundle;
- intermediate đã hết hạn hoặc bị revoke;
- root CA mới chưa được phân phối;
- chain path khác nhau giữa OS/container/runtime;
- certificate được ký bởi CA không nằm trong trust policy.

### SAN và SNI

- **SAN** là danh sách danh tính certificate đại diện; hostname phải khớp theo quy tắc xác minh.
- **SNI** là hostname client gửi trong TLS ClientHello để server chọn certificate/virtual host phù hợp.
- DNS alias, load balancer và endpoint override có thể khiến hostname kết nối khác SAN mong muốn.
- Không sửa bằng cách tắt hostname verification; sửa endpoint/certificate/route theo đúng identity.

### Revocation

CA hoặc issuer có thể thu hồi certificate trước notAfter. Cơ chế kiểm tra có thể gồm CRL hoặc OCSP tùy hệ thống và policy. Cần xem:
- serial number và issuer;
- trạng thái revocation từ nguồn được tin cậy;
- thời điểm revocation và cache/refresh của client;
- network reachability tới responder nếu policy yêu cầu;
- soft-fail/hard-fail semantics của runtime.

Một client không kiểm tra revocation không chứng minh certificate chưa bị thu hồi. Đừng tự đổi sang soft-fail hoặc tắt kiểm tra revocation để khôi phục traffic nếu chưa có Security approval.

## 8. mTLS và service-to-service identity

mTLS xác thực cả hai phía trong một kết nối TLS. Lỗi có thể nằm ở client certificate, server certificate, trust bundle, identity mapping hoặc proxy.

### Các điểm kiểm tra

1. Workload nào tạo kết nối: app process, sidecar, gateway hay SDK?
2. Client certificate nào được load, version marker và expiry metadata?
3. Peer yêu cầu EKU/client identity/issuer nào?
4. Trust bundle của peer có chứa CA phát hành cert mới?
5. Private key có tương ứng certificate và có thể đọc bởi đúng process không?
6. TLS context có reload sau khi file/cert đổi?
7. Connection pool có giữ session/connection cũ?
8. Mesh control plane đã phân phối config/certificate mới tới mọi proxy?
9. Có workload/namespace/region nào dùng service account hoặc trust domain khác?

### Triệu chứng mixed-version

Một số pod tạo connection mới thành công, số khác handshake fail. Có thể chúng dùng cert version khác nhau, sidecar nhận secret khác thời điểm hoặc một node giữ trust bundle cũ. So sánh theo **pod start time, cert serial/version label, mesh identity, region và new handshake result**; không cần xem private key.

## 9. Token: cấu trúc và claims cần kiểm tra

Access token có thể là JWT hoặc opaque token. Không giả định mọi access token đều là JWT hoặc có thể tự xác minh offline.

### JWT claims thường gặp

| Claim | Ý nghĩa | Lỗi có thể gặp |
| --- | --- | --- |
| **iss** | Issuer phát hành token. | Issuer không nằm trong trust configuration. |
| **sub** | Subject/danh tính được token đại diện. | Mapping sai hoặc subject không còn active. |
| **aud** | Resource/API nhận token. | Audience mismatch. |
| **exp** | Thời điểm token hết hạn (Unix time, giây trong JWT NumericDate). | Expired token hoặc unit/clock bug. |
| **nbf** | Thời điểm token bắt đầu hợp lệ. | Token được dùng quá sớm. |
| **iat** | Thời điểm token được phát hành. | Clock skew, token age policy. |
| **jti** | Token identifier nếu issuer sử dụng. | Replay/revocation lookup tùy hệ thống. |
| **scope** | Phạm vi quyền OAuth. | Insufficient scope. |
| **roles/groups** | Quyền/nhóm theo issuer/application convention. | Role mapping hoặc claim stale. |
| **kid** | Key ID trong JWT header. | JWKS không có key tương ứng hoặc cache key cũ. |

**JWT payload thường chỉ được Base64URL-encode, không mặc nhiên được mã hóa.** Không paste token vào decoder công khai hoặc incident chat. Nếu cần xem claims, dùng diagnostic nội bộ được phê duyệt, redacted và giới hạn quyền.

### Opaque token

Opaque token không chứa claims đọc được trực tiếp. Resource server có thể gọi introspection endpoint hoặc dùng cache/status database để xác minh. Điều tra cần xem:
- introspection availability và auth;
- token active/expiry/revocation metadata;
- cache TTL của kết quả introspection;
- issuer/client/resource binding;
- rate limit và timeout.

## 10. Expiry, nbf, iat và clock skew

Token/certificate dựa trên thời gian. Nếu issuer và verifier lệch đồng hồ, credential hợp lệ có thể bị coi là chưa có hiệu lực hoặc hết hạn.

### Những tình huống phổ biến

- Container/node clock chậm, token có nbf trong tương lai.
- Clock nhanh, token exp bị coi là đã hết hạn sớm.
- Certificate notBefore được tạo theo đồng hồ CA lệch.
- Worker ngủ lâu rồi thức dậy với credential đã hết hạn.
- Cron job dùng token được tạo trước đó, chạy sau TTL.
- Runtime dùng milliseconds trong khi một phần code hiểu seconds.
- Thời gian UTC/local timezone bị diễn giải sai trong custom code.

### Kiểm tra đồng hồ

~~~bash
# Linux examples; read-only status commands.
date -u
timedatectl status
chronyc tracking
chronyc sources -v
~~~

Các lệnh tùy hệ điều hành và NTP client; output có thể lộ hostname/server nội bộ. Không thay đổi time service trong incident nếu chưa có quyền và kế hoạch. **Đổi đồng hồ thủ công trên production** có thể làm ảnh hưởng TLS, scheduler, database, distributed leases và event ordering.

### Clock skew allowance

Một số verifier cho phép leeway nhỏ quanh exp/nbf. Leeway phải phù hợp policy, có giới hạn và không trở thành cách kéo dài token tùy tiện. Nếu lệch đồng hồ là nguyên nhân, khôi phục time synchronization; không tăng leeway toàn hệ thống để che lỗi.

## 11. OAuth/OIDC: access token, refresh token và session

Access token và refresh token có vòng đời/ý nghĩa khác nhau:
- **Access token:** thường ngắn hạn, được gửi tới resource server.
- **Refresh token:** dùng để lấy access token mới, chịu policy rotation/reuse/revocation riêng.
- **ID token:** chứng thực thông tin đăng nhập cho client trong OIDC; không mặc định dùng thay access token gọi API.
- **Browser session cookie:** có expiry, idle timeout, absolute lifetime, SameSite/Secure/HttpOnly semantics.
- **Client credentials:** xác thực ứng dụng/service, không phải danh tính người dùng.

### Các lỗi refresh phổ biến

| Lỗi | Khả năng | Điều cần kiểm tra |
| --- | --- | --- |
| invalid_grant | Refresh token expired/revoked/reused hoặc grant không còn hợp lệ. | Rotation family, session state, issuer policy. |
| invalid_client | Client secret/key hết hạn/sai hoặc client bị disable. | Client credential version, auth method, audit. |
| invalid_scope | Client yêu cầu scope không được phép. | Registered scopes, consent/policy. |
| unauthorized_client | Client không được phép dùng grant type. | Client registration and flow policy. |
| Refresh succeeds, API returns 403 | Access token mới thiếu role/scope hoặc policy từ chối. | Claims, audience, authorization mapping. |
| Login works, background job fails | Browser session còn hiệu lực nhưng service credential hết hạn. | Identity riêng của worker/service. |

### Refresh token rotation và reuse detection

Một số issuer cấp refresh token mới mỗi lần refresh và vô hiệu token trước. Nếu hai thread cùng refresh token cũ:
1. Request thứ nhất nhận token mới và làm token cũ mất hiệu lực;
2. Request thứ hai dùng lại token cũ;
3. Issuer có thể coi là reuse và revoke token family hoặc từ chối.

Client cần singleflight/serialization, cập nhật token storage nguyên tử và xử lý concurrent refresh. Không giải quyết bằng cách retry vô hạn cùng refresh token cũ.

### Session còn sống không chứng minh token còn hợp lệ

Một tab có cookie/session chưa hết hạn nhưng access token bên trong đã hết hạn; một mobile app offline có refresh token cũ; một worker có connection lâu giữ auth context cũ. Cần kiểm tra **new token issuance, refresh và new API call**.

## 12. API key, password và service credentials

Không phải mọi API key/password có trường exp công khai. Hệ thống có thể dùng ngày rotate nội bộ, disabled state hoặc provider-side policy.

### Phân biệt trạng thái

- **Expired:** provider không còn chấp nhận sau thời điểm/TTL.
- **Revoked:** owner/security đã vô hiệu hóa trước thời hạn.
- **Rotated:** credential mới đã được cấp; credential cũ có thể còn hoặc không còn hợp lệ trong overlap.
- **Disabled:** client/account/identity bị vô hiệu.
- **Locked:** account bị khóa sau policy hoặc nhiều lần auth failure.
- **Permission changed:** credential đúng nhưng role/scope/resource access đổi.
- **Rate limited:** auth có thể hợp lệ nhưng request bị giới hạn.

### Kiểm tra an toàn

- Dùng key ID/label, created/expiry/revoked timestamp, owner và scope.
- Xác minh provider account/client status qua owner được ủy quyền.
- So audit change với thời điểm error onset.
- Kiểm tra consumer inventory: API, worker, cron, integration, region, disaster recovery.
- Không yêu cầu người dùng gửi password/API key vào incident bridge.
- Không thử credential bằng cách ghi nó vào command history hoặc script không được bảo vệ.

### Password expiry và service account

Một số hệ thống có password rotation policy hoặc account expiration. Nếu service dùng password do con người quản lý, cần chuyển sang workload identity/secret manager nếu kiến trúc và policy cho phép. Không dùng password cá nhân của on-call làm credential tạm cho production.

## 13. Secret lease và credential động

Secret manager có thể cấp database password, certificate hoặc token có TTL ngắn. Consumer phải renew hoặc lấy credential mới trước expiry.

### Failure mode

- Lease renewal request bị timeout hoặc 403.
- Workload identity token dùng để gọi secret manager hết hạn trước lease.
- Consumer không xử lý renewal callback.
- Secret source cấp version mới nhưng app không reload.
- Connection pool tiếp tục dùng password cũ khi tạo connection mới.
- Lease bị revoke khi role/policy thay đổi.
- Worker ngủ lâu hơn TTL và thức dậy với credential hết hạn.
- Secret manager rate limit khi toàn fleet restart cùng lúc.

### Câu hỏi cần trả lời

1. Lease TTL và renewal window là bao nhiêu?
2. Ai sở hữu renew: SDK, sidecar, controller hay application?
3. Có retry/backoff/jitter và alert khi renewal fail?
4. Process load version mới bằng env, file, callback hay API?
5. Connection pool có được tái tạo đúng cách?
6. Provider chấp nhận credential mới trước khi credential cũ hết hạn/revoke?
7. Có inventory tất cả consumers và scheduled jobs?

### Không nhầm lease với TTL cache

Lease có thể là quyền sử dụng credential và việc hết hạn/revoke có thể ảnh hưởng bảo mật. TTL cache chỉ giới hạn tuổi bản sao. Không kéo dài lease hoặc tự cấp quyền mới ngoài policy để tránh outage.

## 14. Signing key và JWKS rotation

JWT verifier có thể lấy public signing keys từ JWKS endpoint. Khi issuer xoay signing key:
- token mới có header kid khác;
- JWKS endpoint có key mới và có thể vẫn giữ key cũ trong overlap;
- verifier cache JWKS theo TTL;
- một số verifier không refresh khi gặp unknown kid;
- key cũ bị retire trước khi token cuối cùng ký bằng key đó hết hạn.

### Thứ tự rotation an toàn thường gặp

1. Publish public key mới vào JWKS/trust source.
2. Chờ verifier/consumer nhận và cache key mới.
3. Bắt đầu ký token mới bằng key mới.
4. Giữ public key cũ trong overlap đủ dài cho token cũ còn hiệu lực và propagation.
5. Theo dõi unknown kid, signature failures và cache refresh.
6. Retire key cũ khi không còn token/consumer cần nó và theo policy.
7. Nếu private key nghi compromise, chuyển sang Security Incident Response và xử lý khẩn theo policy; overlap thông thường có thể không còn phù hợp.

**Không đưa private signing key vào JWKS.** JWKS phân phối public key cho verifier. Nếu verifier cache public keys quá lâu, token hợp lệ dùng key mới có thể bị từ chối; nếu giữ key cũ quá lâu sau compromise, rủi ro trust tồn tại.

## 15. Quan sát và telemetry cho expiry

Cần phát hiện **trước khi credential hết hạn**, không đợi auth errors tăng.

| Tín hiệu | Mục đích |
| --- | --- |
| Certificate expiry horizon | Cảnh báo trước notAfter theo ngưỡng policy. |
| Token refresh success/failure | Phát hiện refresh flow lỗi trước access token expiry. |
| Secret lease remaining TTL | Theo dõi renew và thời gian còn lại. |
| Credential version/loaded marker | So source version với process đang dùng. |
| JWKS refresh/unknown kid | Phát hiện signing key propagation. |
| TLS handshake failures by peer | Xác định endpoint/identity/region có vấn đề. |
| 401/403 by issuer/audience/client | Phân biệt auth validation và authorization. |
| Clock offset/NTP health | Phát hiện notBefore/exp skew. |
| Consumer inventory/last-seen | Tìm worker/job/region chưa chuyển credential. |
| Rotation audit | Liên kết issue/activate/revoke với timeline. |

### Cảnh báo nên có

- Certificate sắp hết hạn theo policy (các mốc 30/14/7/1 ngày chỉ là ví dụ).
- Token refresh failure tăng hoặc success ratio giảm.
- Secret lease renewal fail hoặc remaining TTL thấp.
- Credential chưa được load sau khi source version đổi.
- Unknown kid/JWKS refresh failure.
- Một client/issuer/provider có auth failures tăng đột ngột.
- Consumer không hoạt động lâu nhưng vẫn nằm trong inventory.
- Credential đã revoke nhưng vẫn có request sử dụng.

Không gắn raw token, certificate private key, API key hoặc user ID làm metric label. Dùng issuer/client/key ID đã được thiết kế để hiển thị an toàn.

## 16. Chẩn đoán theo đúng phía từ chối

~~~mermaid
flowchart TD
    A["Request / TLS connection fails"] --> B{"Failure occurs before HTTP?"}
    B -- "Yes" --> C["TLS / DNS / network / mTLS validation"]
    B -- "No" --> D{"HTTP authentication or authorization?"}
    D -- "401" --> E["Credential presence, signature, expiry, issuer, audience"]
    D -- "403" --> F["Scope, role, entitlement, tenant policy"]
    D -- "Other" --> G["Application / dependency / rate limit"]
    C --> H["Check cert chain, SAN, EKU, revocation, clock"]
    E --> I["Check issuer metadata, token refresh, key/JWKS"]
    F --> J["Check policy audit and authorization path"]
    G --> K["Check provider health and request semantics"]
    H --> L["Identify exact rejecting component"]
    I --> L
    J --> L
    K --> L
    L --> M["Mitigate with approval and verify new auth"]
~~~

### Xác định bên nào từ chối

- TLS handshake thất bại trước HTTP: xem client, proxy, gateway và peer TLS logs.
- Gateway trả 401: kiểm tra gateway token validation/credential source trước khi sửa app.
- App trả 403: xem authorization policy/claims/role.
- Secret manager trả AccessDenied: workload chưa lấy được credential.
- Provider trả invalid_client: client credential hoặc registration.
- DB trả authentication failed: database account/credential/policy, không mặc định API token.

Trace cần cho biết **span/peer/component** phát lỗi; status code một mình chưa đủ.

## 17. Quy trình điều tra theo timeline

1. Ghi mốc auth/TLS error đầu tiên và các request/connection bị ảnh hưởng.
2. Xác định credential type, issuer/provider, client identity và peer từ chối.
3. Kiểm tra validity metadata: expiry, notBefore, revoke/disabled status.
4. Kiểm tra clock/NTP và timezone ở issuer, workload, verifier.
5. So source version, materialized version, loaded version và used version.
6. Kiểm tra token claims/public key/CA trust theo diagnostic có quyền, không tiết lộ secret.
7. Đối chiếu rotation, policy, IAM, certificate issuance và provider change.
8. Liệt kê mọi consumers: API pods, workers, cron, mobile clients, DR, region.
9. Phân biệt stale connection/session với new connection/refresh.
10. Đánh giá security compromise, unauthorized use và dữ liệu có thể bị truy cập.
11. Đề xuất mitigation/rotation có approval, guardrail, stop condition.
12. Xác nhận new TLS handshake/token refresh/auth operation và nghiệp vụ.

### Mẫu giả thuyết

~~~text
H1: Client certificate hết hạn ở một nhóm worker.
Ủng hộ: TLS alert certificate_expired, cert metadata notAfter đã qua.
Phản chứng: server cert hoặc intermediate có thể là bên hết hạn.
Kiểm tra: xác định peer và serial theo TLS diagnostics.
Owner: PKI + App TL. Checkpoint 10:45.

H2: Access token bị coi là expired do clock skew.
Ủng hộ: node time offset cao, token exp còn hạn theo issuer clock.
Phản chứng: verifier clock/NTP thực tế có đồng bộ?
Kiểm tra: time offset và validation outcome theo cùng request.
Owner: Platform + Identity. Checkpoint 10:45.

H3: Credential mới chưa đến mọi consumer.
Ủng hộ: source version mới, loaded marker một số pod cũ.
Phản chứng: tất cả consumers có thể đang dùng SDK refresh động?
Kiểm tra: consumer inventory, refresh telemetry, new connections.
Owner: Secrets + App. Checkpoint 10:50.
~~~

## 18. Incident Command và phân vai

| Vai trò | Trách nhiệm |
| --- | --- |
| **Incident Commander (IC)** | Xác định impact/SEV, mục tiêu, vai trò, escalation, checkpoint và Comms. |
| **Technical Lead (TL)** | Xác định credential type, rejecting component, hypothesis và recovery DoD. |
| **Application/Service Owner** | Consumer inventory, token/cert loading, connection pool, retry/refresh. |
| **IAM/Identity Owner** | Issuer/client registration, token policy, claims, JWKS, role/scope. |
| **PKI/Certificate Owner** | CA, certificate lifecycle, chain, revocation, renewal và trust bundles. |
| **Secrets Owner** | Secret manager, lease, rotation, access policy và audit. |
| **Platform/Network Owner** | NTP, DNS, gateway, mesh, distribution, rollout và connectivity. |
| **Security Incident Lead** | Đánh giá compromise, containment, evidence và nghĩa vụ bảo mật. |
| **Operator** | Preflight, approval, thao tác đúng scope và ghi audit. |
| **Business/Support Owner** | Tác động người dùng, giao dịch, workaround và reconciliation. |
| **Communications Lead** | Cập nhật đã xác minh, unknowns và mốc tiếp theo. |
| **Scribe/Timekeeper** | Timeline, credential metadata an toàn, decision, owner và checkpoint. |

### Khi nào cần chuyển cấp Security?

- Credential/private key/token có thể bị lộ hoặc dùng trái phép;
- certificate bị revoke vì compromise;
- xuất hiện auth success từ nguồn/địa chỉ bất thường;
- token audience/scope cho phép truy cập ngoài dự kiến;
- permission bị mở rộng hoặc cross-tenant access;
- audit log cho thấy credential dùng sau revoke;
- private signing key hoặc CA key có khả năng bị compromise.

**Expiry thuần túy không tự chứng minh compromise**, nhưng nếu nguyên nhân revoke không rõ hoặc có dấu hiệu lạm dụng, hãy chuyển cấp.

## 19. Đánh giá impact và SEV

| Trục | Câu hỏi |
| --- | --- |
| Phạm vi | Một service account, một tenant, một region hay toàn bộ client? |
| Chức năng | Login, payment, API, batch, admin hoặc service-to-service? |
| Tính bảo mật | Mất availability hay có unauthorized access/data exposure? |
| Thời gian | Credential nào hết hạn, còn bao lâu tới các credential khác? |
| Khả năng lan rộng | Shared certificate/token/CA hay một consumer riêng? |
| Tác động nghiệp vụ | Request fail an toàn, transaction pending hay đã commit? |
| Workaround | Có identity/credential thay thế hợp lệ và được duyệt? |
| Nghĩa vụ | SLA, customer notice, privacy/security/legal requirement? |

Một certificate hết hạn trên endpoint phụ có thể là impact nhỏ; một signing key bị compromise có thể ảnh hưởng toàn bộ token do key đó phát hành. Một token refresh lỗi chỉ sau một giờ có thể khiến outage xuất hiện trễ và lan rộng khi các session đồng loạt hết hạn.

## 20. Rotation credential: overlap, rollout và revoke

Rotation không chỉ là tạo secret mới. Nó là quá trình chuyển **issuer/provider, consumer, runtime cache, connection/session và dependency** sang identity mới mà không tạo outage hoặc mở cửa sổ rủi ro quá lớn.

### Trình tự có overlap khi hệ thống hỗ trợ

~~~mermaid
sequenceDiagram
    participant O as Owner / Approver
    participant I as Issuer / Secret Store
    participant P as Provider / Peer
    participant W as Workloads
    participant V as Verifier
    O->>I: Issue credential version N+1
    I-->>P: Register/activate new identity if required
    Note over I,P: Keep old version valid only in approved overlap
    I-->>W: Distribute version N+1 securely
    W->>P: New handshake / token / connection
    P-->>V: Accept new identity and authorization
    V-->>O: Verify all required consumers
    O->>P: Revoke/retire old credential after approval
    V-->>O: Confirm no required consumer depends on old version
~~~

### Bảng kiểm soát rotation

| Giai đoạn | Bằng chứng | Điểm dừng |
| --- | --- | --- |
| Inventory | Consumers, owner, scope, expiry, dependency. | Không rõ consumer nào dùng credential cũ. |
| Issue | New version/serial/key ID, validity và audit. | Sai identity/scope/algorithm. |
| Activate | Provider/peer chấp nhận credential mới. | New credential chưa được chấp nhận. |
| Distribute | Secret sync, cert mount, JWKS publication, client registration. | Một số vùng/consumer chưa nhận. |
| Load | Process/SDK/sidecar nạp version mới. | Loaded version chưa đồng nhất. |
| Verify | New connection, token refresh, API/DB operation thành công. | Chỉ session cũ đang hoạt động. |
| Revoke/retire | Approver, consumer inventory, overlap đã kết thúc. | Scheduled/DR/legacy consumer còn phụ thuộc. |
| Audit | Không còn auth errors/old usage ngoài dự kiến. | Có credential cũ vẫn được dùng. |

### Provider không hỗ trợ overlap

Một số database/API chỉ cho phép một password hoặc key active. Khi đó cần chiến lược phù hợp:
- tài khoản/identity song song nếu provider cho phép;
- maintenance window và rollout phối hợp;
- credential broker/proxy che chuyển đổi;
- staged client migration;
- short controlled cutover có capacity và fallback đã duyệt.

**Không giả định overlap luôn khả thi.** Không tự giữ credential cũ hoạt động vô hạn; điều đó làm giảm hiệu quả rotation và có thể vi phạm policy.

## 21. Certificate rotation và trust bundle rollout

Certificate rotation cần xem cả **leaf certificate, private key, intermediate CA và trust anchor**. Thay leaf cert nhưng quên trust chain có thể làm peer từ chối; thay root CA trước khi consumers tin root mới có thể tạo outage diện rộng.

### Staged trust rotation

1. Phát hành CA/trust bundle mới theo PKI policy.
2. Phân phối trust bundle mới tới clients/servers trước khi dùng certificate mới nếu mô hình cho phép.
3. Xác minh mọi runtime, sidecar, gateway và region đã nhận trust update.
4. Phát hành leaf certificate mới và private key qua secret system an toàn.
5. Reload TLS context hoặc rollout consumer theo cơ chế hỗ trợ.
6. Thử new TLS handshakes/mTLS hai chiều từ đúng network path.
7. Giữ CA/certificate cũ trong overlap được duyệt.
8. Retire trust/key cũ sau khi không còn consumer cần và theo policy.

### Kiểm tra sau rotation

- SAN, EKU, issuer, chain, validity và serial;
- TLS version/cipher policy;
- SNI và hostname;
- client identity/role mapping;
- connection pools/session resumption;
- proxy/sidecar/gateway certificate state;
- renewal/expiry monitoring và audit.

Nếu private key bị nghi compromise, ưu tiên containment và rotation khẩn theo Security Owner; staged overlap thông thường có thể không phù hợp.

## 22. Token signing key và access token expiry

Có hai vòng đời cần quản lý riêng:
- **Token lifetime:** mỗi access token có exp; refresh token có policy riêng.
- **Signing key lifetime:** issuer dùng key để ký; verifier cần public key tương ứng để xác minh.

### Khi access token hết hạn

1. Xác minh issuer và resource server đang áp dụng exp policy nào.
2. Kiểm tra clock offset và token refresh flow.
3. Xem refresh token có còn active, đúng client binding và chưa reuse/revoke.
4. Kiểm tra token mới có đúng aud/scope/claims.
5. Xác minh app lưu token mới nguyên tử và request sau refresh dùng token mới.
6. Kiểm tra session/logout/revocation semantics.

### Khi signing key rotation

- Issuer publish key mới và kid mới;
- verifier refresh JWKS/trust data;
- token mới được ký bằng key mới;
- verifier cache key đúng;
- token cũ còn hiệu lực được xác minh trong overlap;
- key cũ được retire đúng lúc.

Unknown kid không tự chứng minh token giả; có thể JWKS cache stale hoặc issuer propagation chậm. Tuy vậy không được bỏ signature verification để cho token qua.

## 23. Credential cache và connection pool

Process có thể giữ credential trong memory hoặc dùng nó khi tạo connection. Thay secret source không tự thay giá trị trong process.

| Cơ chế | Điều có thể xảy ra |
| --- | --- |
| Env variable lúc container start | Process cũ tiếp tục giữ env cũ tới khi restart. |
| Mounted secret file | File được cập nhật sau sync delay, app phải reload và xử lý atomic update. |
| SDK in-memory token | SDK có cache/refresh schedule riêng. |
| Connection pool | Connection đã xác thực có thể sống sau khi credential hết hạn; connection mới thất bại. |
| TLS context/session cache | New certificate đã được phân phối nhưng process/proxy vẫn dùng context cũ. |
| Sidecar/agent | Agent có thể refresh file nhưng app không nhận reload. |
| Scheduled worker | Chỉ dùng credential vào chu kỳ tiếp theo, lỗi xuất hiện muộn. |

### Recovery không chỉ test request hiện tại

Cần kiểm tra:
- new connections;
- token refresh;
- certificate handshake mới;
- connection pool recycle;
- scheduled jobs/cron;
- worker scale-out hoặc pod reschedule;
- disaster recovery/secondary region;
- mobile clients offline rồi online lại.

Một connection cũ vẫn thành công không chứng minh credential mới đã được nạp. Một pod vừa restart thành công không chứng minh worker chạy sau 24 giờ sẽ refresh được.

## 24. Clock skew và time synchronization incident

Clock skew có thể ảnh hưởng exp/nbf/iat validation, certificate notBefore/notAfter, signed request timestamp, Kerberos/workload identity, lease expiry, cache TTL, distributed lock và event ordering.

### Điều tra

- So UTC time của node, container host và issuer/verifier;
- kiểm tra NTP/chrony sync state, offset và source;
- xem clock step/slew event gần thời điểm lỗi;
- xác minh custom code có dùng seconds/milliseconds;
- kiểm tra timezone conversion chỉ ở presentation hay trong validation logic;
- đánh giá node/region nào lệch và có chung hypervisor/time source không.

~~~bash
# Linux examples; read-only status commands.
date -u
timedatectl status
chronyc tracking
chronyc sources -v
~~~

Các lệnh tùy hệ điều hành và NTP client; output có thể lộ hostname/server nội bộ. Không thay đổi time service trong incident nếu chưa có quyền và kế hoạch. **Đổi đồng hồ thủ công trên production** có thể làm ảnh hưởng TLS, scheduler, database, distributed leases và event ordering.

### Clock skew allowance

Một số verifier cho phép leeway nhỏ quanh exp/nbf. Leeway phải phù hợp policy, có giới hạn và không trở thành cách kéo dài token tùy tiện. Nếu lệch đồng hồ là nguyên nhân, khôi phục time synchronization; không tăng leeway toàn hệ thống để che lỗi.

## 25. Những thao tác tuyệt đối tránh khi credential lỗi

- Không paste access/refresh token, password, API key, private key hoặc secret value vào chat/ticket.
- Không đưa token vào URL query string; URL thường bị log ở proxy/browser/history.
- Không dùng decoder hoặc website công khai để kiểm tra token thật.
- Không tắt TLS hostname/chain/revocation validation để làm request thành công.
- Không tăng token lifetime hoặc clock skew leeway toàn hệ thống tùy tiện.
- Không cấp role admin/wildcard IAM để vượt 403.
- Không revoke credential cũ trước khi biết consumers đã chuyển, trừ khi Security containment yêu cầu.
- Không rollback tới credential đã revoke/compromised.
- Không ghi private key hoặc password vào command line/process arguments.
- Không copy certificate private key sang máy cá nhân để kiểm tra.
- Không xóa audit logs hoặc secret version history.
- Không retry vô hạn token refresh hoặc login khi issuer đang rate limit.

Nếu credential đã lộ, không chỉ xóa message. Cần Security Owner đánh giá nơi lưu bản sao, phạm vi truy cập, revoke/rotate, audit và thông báo theo policy.
## 26. Truyền thông trong sự cố xác thực

### Thông báo ban đầu

~~~text
[INC-208] 10:40 ICT — Đang điều tra
Một số yêu cầu kết nối tới dịch vụ tích hợp đang bị từ chối xác thực.
Đội ứng cứu đang xác minh vòng đời thông tin xác thực và trạng thái kết nối
ở các thành phần liên quan. Chúng tôi chưa có ETA khôi phục đáng tin cậy.
Cập nhật tiếp theo: 11:00 ICT.
~~~

### Sau rotation/mitigation

~~~text
[INC-208] 11:15 ICT — Đang khôi phục
Thông tin xác thực mới đã được triển khai trong phạm vi được kiểm soát.
Các kết nối mới đang được kiểm tra cùng với những tác vụ chạy nền.
Đội tiếp tục xác minh các yêu cầu trước đó bị gián đoạn và cập nhật khi
đạt đủ điều kiện phục hồi.
Cập nhật tiếp theo: 11:30 ICT.
~~~

### Nội bộ kỹ thuật

~~~text
11:18 ICT | partner-api: new TLS handshakes thành công trên canary region-a.
Đã xác minh: certificate metadata đúng validity và chain trên canary.
Đang kiểm tra: region-b trust propagation, cron consumers và old sessions.
Không ghi cert private key/token vào incident record.
IAM/PKI Owner kiểm tra rotation audit; Business Owner đối soát request pending.
IC A | TL B | Operator C | Security D | checkpoint 11:30 ICT.
~~~

Không công bố certificate serial, key ID, issuer topology hoặc account identity nếu không cần thiết cho audience. Nếu có nghi compromise, dùng quy trình Security/Privacy/Legal/Comms. Giờ cập nhật tiếp theo không phải ETA khôi phục.

## 27. Recovery: năm lớp xác minh

| Lớp | Điều kiện đạt | Bằng chứng |
| --- | --- | --- |
| **Issuer/source** | Credential mới active, đúng identity/scope, chưa hết hạn. | Issuer/CA/secret manager audit metadata. |
| **Distribution/load** | Tất cả consumer cần thiết nhận và load version mới. | Sync status, loaded marker, runtime reload. |
| **Validation** | Chain/signature/expiry/issuer/audience/scope hợp lệ. | New handshake, token validation/refresh. |
| **Service** | New connections/API/DB calls thành công, SLO ổn định. | Auth metrics, latency, error rates, pool. |
| **Business/security** | Luồng nghiệp vụ đúng; credential cũ xử lý theo policy; không có tồn đọng chưa giao owner. | Synthetic/real transaction, audit, reconciliation. |

### Recovery checkpoint mẫu

~~~text
CHECKPOINT 11:30 ICT | INC-208
- Issuer: credential version N+1 active, validity metadata verified.
- Distribution: all required regions/consumers report loaded version N+1.
- Validation: new TLS handshakes and token refresh succeed.
- Service: 401/403/TLS failures back to baseline; latency within SLO.
- Background: scheduled jobs and worker scale-out verified or assigned owner.
- Old credential: retired/revoked per approved plan; audit retained.
- Business: pending requests reconciled, retry/idempotency checked.
- Unknown: offline mobile sessions not yet observed; owner + next checkpoint set.
IC decision: monitoring according to policy; do not close unresolved follow-ups.
~~~

### Cửa sổ quan sát

Nếu access token sống 60 phút, test 5 phút sau deploy không chứng minh refresh ổn. Nếu certificate chỉ được dùng khi connection mới tạo, phải test handshake mới. Nếu cron chạy hằng ngày, cần test được phép hoặc giao owner kiểm tra ở chu kỳ tiếp theo.

## 28. Tình huống 1 — Server certificate hết hạn

Một API nội bộ dùng server certificate hết notAfter vào 09:00. Một số client có connection pool cũ vẫn hoạt động; new TLS handshakes thất bại. Chỉ một region có cert chưa được renewal.

### Điều tra

- Xác định endpoint/region và server certificate nào được gửi.
- Xem serial, issuer, notBefore/notAfter, SAN, EKU và chain.
- Kiểm tra cert renewal job, secret sync, mounted file và TLS reload.
- Phân biệt leaf certificate hết hạn với intermediate/trust chain.
- Xem gateway/sidecar có certificate khác app backend không.

### Mitigation

- PKI Owner cấp/renew certificate đúng identity và policy.
- Distribute tới region bị ảnh hưởng, reload/rollout canary.
- Verify new handshake từ client path thật.
- Theo dõi session/connection recycle và error rate.
- Không tắt certificate verification hoặc trỏ tới endpoint không xác minh được.

## 29. Tình huống 2 — Client certificate mTLS bị revoke

Một private key client bị nghi lộ và PKI Owner revoke certificate trước expiry. Các worker cũ còn giữ certificate trong memory và một số connection đã mở vẫn sống; kết nối mới bị peer từ chối.

### Phản ứng

1. Kích hoạt Security Incident Response do có nghi compromise.
2. Xác định workload/consumer, serial và thời gian revoke theo audit.
3. Cấp certificate/key mới qua secret system có kiểm soát.
4. Phân phối trust/identity mapping tới peer nếu cần.
5. Canary new handshakes và xác nhận authorization.
6. Rollout các consumers còn lại theo scope/approval.
7. Xử lý old sessions, audit usage sau revoke và đánh giá dữ liệu.
8. Không tái sử dụng private key bị nghi lộ chỉ để giữ availability.

## 30. Tình huống 3 — Access token hết hạn sau thời gian chạy

Một worker chạy ổn trong 55 phút rồi bắt đầu nhận 401. Nó lấy access token khi startup nhưng không có refresh loop. Pod vẫn Ready vì readiness chỉ kiểm tra process.

### Điều tra

- Kiểm tra token expiry metadata bằng diagnostic an toàn;
- xác định refresh token/client credentials có được cấp không;
- xem app có refresh logic, cache, clock skew hoặc exception bị nuốt;
- kiểm tra retry behavior có gây request storm;
- phân biệt token expired với 401 do audience/scope;
- xác định worker nào đã ngừng xử lý và queue backlog.

### Khôi phục

- Dùng đúng refresh flow hoặc cấp token mới qua issuer đã được duyệt.
- Sửa refresh scheduling để refresh trước expiry với jitter và lock/singleflight.
- Kiểm tra token mới có audience/scope phù hợp.
- Xác minh worker tiếp tục xử lý message đúng, idempotency/ack không bị sai.
- Test qua ít nhất một vòng token refresh đại diện.

## 31. Tình huống 4 — Refresh token reuse làm session bị revoke

Mobile client có hai request song song cùng dùng refresh token cũ. Issuer áp dụng refresh-token rotation và phát hiện reuse, vô hiệu hóa token family. Người dùng bị đăng xuất hoặc API liên tục 401.

### Điều tra và xử lý

- Xác minh issuer policy và audit family status;
- kiểm tra client có singleflight/serialization cho refresh;
- xác định token storage có update nguyên tử không;
- xem nhiều process/tab/device có chia sẻ refresh token không;
- phân biệt reuse detection với token bị đánh cắp;
- phối hợp Identity/Security nếu có dấu hiệu replay;
- sửa concurrency handling, yêu cầu re-auth theo policy nếu family bị revoke;
- không retry vô hạn refresh token đã bị từ chối.

## 32. Tình huống 5 — JWKS key rotation chưa tới verifier

Issuer bắt đầu ký JWT bằng key ID mới. Một số API replicas vẫn cache JWKS cũ và trả invalid signature/unknown kid, trong khi các replicas khác chấp nhận.

### Điều tra

- Segment auth failures theo verifier replica, issuer, kid và thời điểm;
- kiểm tra JWKS endpoint có public key mới và overlap key cũ;
- xem cache TTL, refresh-on-unknown-kid và network errors;
- xác minh algorithm allowlist và issuer config;
- kiểm tra đồng hồ và token exp riêng biệt.

### Mitigation

- Khôi phục JWKS distribution/refresh đúng cơ chế.
- Canary verifier refresh, xác minh signature bằng public key mới.
- Giữ old public key trong overlap theo policy.
- Không bỏ signature verification hoặc chấp nhận mọi kid.
- Kiểm tra mọi region/replica và token refresh.

## 33. Tình huống 6 — Secret lease hết hạn do renewal bị lỗi

Một service lấy database credential động với lease TTL 30 phút. Secret manager đổi policy, workload mất quyền renew. Existing DB connections tiếp tục chạy, nhưng khi pool tạo connection mới, auth failures tăng.

### Điều tra

- Lease metadata, remaining TTL, renewal status và audit;
- workload identity và IAM permission;
- secret manager availability/rate limits;
- process loaded version và connection pool behavior;
- provider có còn chấp nhận credential cũ/new lease không.

### Mitigation

- Khôi phục least-privilege renewal permission qua approval.
- Cấp/renew lease hợp lệ theo secret owner.
- Refresh application credential và tạo new connections có kiểm soát.
- Không tăng lease TTL hoặc cấp admin wildcard để né lỗi.
- Kiểm tra cron/worker và mọi vùng dùng cùng role.

## 34. Tình huống 7 — Clock skew làm certificate/token bị coi là chưa hợp lệ

Một node mới có clock chậm 7 phút sau khi hypervisor resume. Token nbf và certificate notBefore được phát hành theo thời gian chuẩn; request trên node đó bị từ chối, các node khác hoạt động bình thường.

### Điều tra

- Segment theo node/zone và verifier component;
- đo UTC offset và NTP source;
- so exp/nbf/notBefore với clock của issuer/verifier;
- xem node resume/time service logs;
- loại trừ issuer/audience/chain errors độc lập.

### Khôi phục

- Platform Owner khôi phục time sync theo quy trình.
- Kiểm tra token/cert mới và request sau khi clock ổn định.
- Đánh giá distributed locks, scheduler, audit timestamp và leases bị ảnh hưởng.
- Không set giờ thủ công hoặc nới leeway toàn fleet.
- Thêm alert clock offset và game day time drift.

## 35. Checklist ứng cứu

### Phân loại và impact

- [ ] Đã xác định credential type và bên từ chối.
- [ ] Phân biệt expired/revoked/not-yet-valid/invalid signature/permission denied.
- [ ] Có scope: service, client, issuer, region, tenant, consumer và new/old connection.
- [ ] Đã đánh giá security compromise và data exposure.
- [ ] Có IC, TL, IAM/PKI/Secrets/Platform/Security/Business owner phù hợp.

### Evidence

- [ ] Certificate metadata: serial, issuer, SAN, EKU, notBefore/notAfter, chain.
- [ ] Token metadata/claims qua diagnostic được phép; không lưu token.
- [ ] Secret lease/version/renewal và consumer loaded marker.
- [ ] Clock/NTP status ở issuer, workload và verifier.
- [ ] JWKS/key ID/trust bundle propagation.
- [ ] Audit rotation/revoke/permission change và timeline.
- [ ] New handshake/token refresh/auth outcome được quan sát.

### Mitigation

- [ ] Inventory tất cả consumers kể cả cron, DR và offline clients.
- [ ] New credential được issuer/provider chấp nhận trước khi mở rộng.
- [ ] Có overlap hoặc cutover plan phù hợp provider semantics.
- [ ] Approval, scope, Operator readback và guardrails rõ.
- [ ] Không log/copy secret, private key hoặc bearer token.
- [ ] Không tắt TLS validation, mở IAM quá mức hoặc rollback credential đã revoke.
- [ ] Nếu nghi compromise, Security Incident Response được kích hoạt.

### Recovery

- [ ] Source credential active và đúng identity/scope.
- [ ] Tất cả consumers cần thiết đã load version mới.
- [ ] New TLS handshake, token refresh và connection recycle thành công.
- [ ] SLO/auth errors ổn định qua cửa sổ phù hợp.
- [ ] Scheduled/background/DR consumers có bằng chứng hoặc owner.
- [ ] Credential cũ retired/revoked theo approval và audit.
- [ ] Business requests/transactions pending được đối soát.
- [ ] Follow-ups có owner, deadline và phép kiểm thử lại.

## 36. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm đúng |
| --- | --- | --- |
| Gọi mọi 401 là token expired. | Bỏ sót issuer/audience/signature/client config. | Xác định validator và error category. |
| Gọi mọi 403 là credential sai. | Cấp quyền quá mức hoặc rotate không cần thiết. | Kiểm tra authorization scope/role. |
| Certificate còn hạn nên kết luận hợp lệ. | Bỏ sót SAN, chain, EKU, revoke và trust. | Xác minh toàn bộ path validation. |
| Tắt TLS verify để khôi phục. | Mất xác thực danh tính, tăng MITM risk. | Sửa cert/trust/hostname đúng authority. |
| Copy token/private key vào bridge. | Credential có thể bị lộ và khó thu hồi bản sao. | Metadata, key ID, restricted audit. |
| Rotate rồi revoke cũ ngay. | Consumer chưa chuyển sẽ outage. | Inventory, overlap/cutover, verify. |
| Giữ credential cũ vô hạn. | Tăng cửa sổ compromise và vi phạm policy. | Revoke theo điều kiện và deadline. |
| Chỉ test pod mới. | Cron/worker/DR/mobile vẫn dùng bản cũ. | Consumer inventory và lifecycle tests. |
| Restart mọi pod sau secret update. | Connection storm, capacity loss và chưa chắc nạp được secret. | Canary controlled refresh/rollout. |
| Tăng clock skew leeway rộng. | Kéo dài chấp nhận credential ngoài policy. | Sửa NTP/time source. |
| Bỏ signature verification khi unknown kid. | Cho phép token giả mạo. | Refresh JWKS và verify theo allowlist. |
| Retry refresh token cũ liên tục. | Reuse detection, lockout hoặc revoke token family. | Serialize refresh và cập nhật token nguyên tử. |
| Cấp admin để sửa AccessDenied. | Mở rộng blast radius. | Least privilege và approval. |
| Chỉ kiểm tra connection cũ. | New connection/refresh có thể vẫn fail. | Thử handshake/refresh mới. |
| Đóng incident ngay khi login được. | Worker, batch và giao dịch tồn có thể còn lỗi. | Recovery DoD nhiều lớp. |

## 37. Bài tập thực hành

### Bài tập A — Certificate hết hạn hay sai trust?

Một client báo TLS failure. Certificate leaf còn hạn 20 ngày nhưng chain verify fail vì intermediate không có trong trust bundle. Cần kiểm tra gì trước khi cấp lại leaf?

*Gợi ý:* Chain server gửi, issuer/intermediate, trust store từng runtime, CA rotation và propagation. Gia hạn leaf không tự sửa trust path.

### Bài tập B — Token hết hạn hay clock skew?

Verifier báo exp đã qua nhưng issuer audit cho thấy token mới được cấp một phút trước. Nêu các giả thuyết.

*Gợi ý:* Node clock nhanh, exp seconds/milliseconds bug trong custom code, token cache cũ, issuer/verifier timezone/clock issue. Đo UTC offset và xem token metadata bằng công cụ được phép.

### Bài tập C — 403 sau credential rotation

API key mới xác thực thành công nhưng request vẫn 403. Có nên rotate lại không?

*Gợi ý:* Kiểm tra scope, role, client registration, tenant policy, endpoint resource và provider authorization. Authentication thành công không bảo đảm quyền.

### Bài tập D — Refresh token reuse

Hai thread refresh đồng thời, một token bị issuer từ chối do reuse. Thiết kế client xử lý thế nào?

*Gợi ý:* Singleflight/serialization, atomic token storage, refresh lock có timeout, xử lý family revoked và re-auth theo policy. Không retry vô hạn.

### Bài tập E — Certificate rotation mTLS

Client cert mới đã được mount trên pod nhưng peer vẫn handshake fail. Liệt kê ít nhất năm kiểm tra.

*Gợi ý:* App/sidecar reload, cert-key pair, EKU, SAN/identity, issuer/intermediate trust, peer mapping, connection pool và region propagation.

### Bài tập F — Secret lease không renew

Service đang dùng lease còn 3 phút; renewal trả AccessDenied. Có nên cấp quyền admin rộng cho service account?

*Gợi ý:* Không. Xác minh identity/path/version, policy change và least privilege. Cấp/renew theo owner/approval, canary connection mới.

### Bài tập G — Game Day 30 phút

Phân vai IC, App TL, IAM, PKI, Secrets, Platform, Operator, Security, Business và Scribe. Người hướng dẫn đưa inject:
1. **Phút 0:** một nhóm API request bắt đầu nhận 401.
2. **Phút 4:** server cert còn hạn nhưng client cert ở một worker đã hết hạn.
3. **Phút 8:** token refresh cũng báo invalid_grant.
4. **Phút 12:** phát hiện worker clock lệch và secret lease renewal fail.
5. **Phút 16:** có đề nghị tắt TLS verify và tăng token leeway.
6. **Phút 20:** PKI/Secrets xác minh credential mới nhưng một region chưa load.
7. **Phút 24:** approver duyệt canary; Operator readback đúng cluster/region.
8. **Phút 27:** new handshake pass, token refresh pass; cron consumer chưa chạy.
9. **Phút 30:** IC quyết định monitoring, giao owner kiểm tra cron và cập nhật stakeholder.

Đánh giá: nhóm có xác định đúng bên từ chối, phân biệt expiry/revoke/clock/permission, giữ bí mật, kiểm tra consumers và xác nhận new connections không?

## 38. Phòng ngừa và postmortem không đổ lỗi

### Expiry inventory và ownership

- Inventory certificate/token/API key/secret lease/service account theo service và consumer.
- Mỗi credential có owner, issuer, scope, expiry/renewal policy và rotation runbook.
- Theo dõi cả consumers hiếm dùng: cron, DR, batch, offline client, secondary region.
- Có alert theo horizon đủ sớm để hoàn tất approval và rollout.
- Phân biệt credential expiration với certificate chain/issuer expiry.
- Kiểm tra account/client disabled và permission policy changes.

### Tự động hóa renewal có kiểm soát

- Renewal chạy trước expiry với retry/backoff/jitter.
- Alert khi renew fail, remaining TTL thấp hoặc loaded version stale.
- Consumer hỗ trợ reload/refresh và báo version marker an toàn.
- Rotation có canary, overlap hoặc cutover plan rõ.
- Revoke/retire có điều kiện và audit.
- Kiểm thử renewal failure, issuer outage, JWKS stale và clock drift.

### Security và observability

- Không log credential/private key/token.
- Least privilege cho issuer, secret store, workload identity.
- Token scope/audience ngắn và đúng resource.
- Certificate SAN/EKU/chain được validate tự động.
- Key/CA rotation có staged trust distribution.
- Clock sync được giám sát trên nodes/workloads.
- Alert theo issuer/client/peer/region/error category mà không tạo raw secret labels.

### Câu hỏi postmortem

1. Credential nào hết hạn/revoke và ai là owner lifecycle?
2. Vì sao alert không đủ sớm hoặc không có người nhận?
3. Consumer inventory có thiếu cron/DR/worker/mobile client?
4. Renewal/rotation đã fail ở source, distribution, load hay provider acceptance?
5. Có clock skew, JWKS cache, trust bundle hoặc connection pool góp phần?
6. Vì sao canary hoặc synthetic check không phát hiện?
7. Có credential bị lộ/unauthorized use hay chỉ expiry thuần túy?
8. Có hành động tắt validation, mở quyền rộng hoặc chia sẻ secret không?
9. Recovery đã thử new handshake, token refresh và scheduled consumer chưa?
10. Runbook/approval/approver backup có rõ?

### Action mẫu

| Phát hiện | Cải tiến | Kiểm chứng |
| --- | --- | --- |
| Certificate hết hạn trước khi renew. | Expiry inventory, alert horizon và owner. | Game day CA renewal chậm. |
| Secret lease renewal fail. | Renewal telemetry, least-privilege policy test. | Revoke permission test có alert trước expiry. |
| App không reload secret. | Runtime refresh/reload contract và loaded marker. | Rotate secret, xác minh new connection. |
| JWKS cache stale. | Refresh-on-unknown-kid và overlap policy. | Rotate signing key trong canary. |
| Clock drift không phát hiện. | NTP offset alert và node health gate. | Game day clock skew. |
| Cron consumer dùng credential cũ. | Consumer inventory và scheduled lifecycle tests. | Chạy job test qua một vòng expiry. |
| Revoke không có consumer check. | Approval gate và usage audit. | Tabletop revoke trước khi rollout xong. |
| Incident chat chứa token. | Secret scanning, redaction và incident hygiene. | Kiểm thử không có token trong logs/tickets. |

Mỗi action cần **owner, deadline, điều kiện hoàn thành và phép thử lại**. Không đổ lỗi cho người quên gia hạn; hãy tìm vì sao ownership, automation, alert, consumer inventory và change control không ngăn được sự cố.

## Ghi nhớ

**Kiểm tra chứng thư, token hoặc thông tin xác thực hết hạn phải phân biệt expiry với revoke, not-yet-valid, trust failure, wrong issuer/audience, permission và clock skew.** Xác minh metadata, issuer, scope, version, consumer và bên từ chối; không log hoặc chia sẻ bearer token/private key. Certificate còn hạn chưa chắc đúng SAN/chain/EKU; JWT có chữ ký hợp lệ chưa chắc đúng audience/scope; secret source mới chưa chắc process đã load. Rotation cần consumer inventory, overlap hoặc cutover phù hợp, canary, new handshake/token refresh và revoke có approval. Khi nghi compromise, chuyển cấp Security. **Recovery chỉ đủ khi issuer/source đúng, mọi consumer cần thiết đã load credential mới, validation và kết nối mới thành công, SLO/nghiệp vụ ổn định và credential cũ được xử lý theo policy.** Postmortem không đổ lỗi chuyển bài học thành expiry monitoring, renewal automation, clock health, trust distribution và runbook tốt hơn.
