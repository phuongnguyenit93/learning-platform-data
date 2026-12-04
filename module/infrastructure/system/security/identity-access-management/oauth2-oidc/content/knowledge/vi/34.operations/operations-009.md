# Ứng phó lộ token, secret hoặc khóa ký

## Mục tiêu bài học

Sau bài học, người học có thể phân loại sự cố lộ credential trong hệ thống OAuth 2.0/OpenID Connect (OIDC); xác định phạm vi ảnh hưởng của access token, refresh token, ID token, session cookie, client secret, DPoP key và private signing key; ưu tiên cô lập và thu hồi đúng loại credential; phối hợp thay khóa, làm mới JWKS và vô hiệu hóa phiên; bảo toàn bằng chứng; đồng thời khôi phục dịch vụ có kiểm soát và rút kinh nghiệm sau sự cố.

Bài học thuộc module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**. Module giúp phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token và ID token, xác minh token, quản lý phiên, consent, refresh và thu hồi, phòng vệ trước tấn công, áp dụng cho ứng dụng web, mobile và dịch vụ. Nội dung bài học là vận hành và ứng phó sự cố OAuth2/OIDC ở mức giao thức, không phụ thuộc Java, Spring hoặc Spring Security.

## Vì sao phải phân loại credential trước khi ứng phó?

“Lộ token” không phải một tình huống duy nhất. Access token bị lộ có thể cho phép gọi một API trong phạm vi audience, scope và thời hạn của token. Refresh token bị lộ có thể cho phép lấy access token mới và kéo dài khả năng truy cập. Client secret bị lộ có thể cho phép kẻ tấn công mạo danh confidential client tại token endpoint. Private signing key của issuer bị lộ có thể làm suy giảm niềm tin vào mọi JWT được ký bằng khóa đó.

Phản ứng không đúng có thể khiến sự cố kéo dài hoặc làm gián đoạn hệ thống không cần thiết. Ví dụ, chỉ xóa access token khỏi log không thu hồi refresh token đã bị sao chép; xóa public key khỏi một JWKS replica không bảo đảm mọi verifier ngừng tin khóa; đổi client secret không tự động vô hiệu hóa các access token đã phát hành.

Ngay khi phát hiện, cần trả lời bốn câu hỏi:

1. **Loại credential nào bị lộ?** Token người dùng, token workload, client credential, session cookie hay khóa ký?
2. **Ai có thể sử dụng nó?** Một user, một client, một tenant, một API hay toàn bộ issuer?
3. **Credential còn hiệu lực ở đâu và đến khi nào?** Token TTL, refresh grant, session store, cache JWKS và replica nào đang tin khóa?
4. **Hành động nào chặn được việc sử dụng tiếp?** Revoke token/grant, vô hiệu hóa phiên, rotate secret/key, chặn `kid`, thu hồi quyền hoặc cô lập workload?

Không chờ có đủ mọi câu trả lời mới bắt đầu containment. Thực hiện biện pháp giảm rủi ro ít phá hủy nhất có thể ngay lập tức, đồng thời tiếp tục điều tra và mở rộng phạm vi khi có bằng chứng.

## Phân loại dữ liệu bị lộ

| Loại | Khả năng bị lạm dụng | Phạm vi cần đánh giá |
|---|---|---|
| Authorization code | Có thể bị đổi lấy token nếu còn hiệu lực và attacker đáp ứng các ràng buộc cần thiết. | Client, redirect URI, PKCE verifier, thời hạn code và trạng thái đã sử dụng. |
| Access token | Gọi resource server trong phạm vi token còn được chấp nhận. | Issuer, audience, scope, subject/actor, tenant, expiry, token binding và API đã truy cập. |
| Refresh token | Lấy access token mới hoặc tiếp tục grant theo policy. | Token family, rotation, reuse detection, client, subject, consent và thiết bị. |
| ID token | Là dữ liệu xác thực chứa claim; có thể bị dùng sai nếu client chấp nhận replay hoặc xác minh sai ngữ cảnh. | Issuer, audience, nonce, expiry, phiên RP và nơi token bị lộ. |
| Session cookie | Có thể cho phép chiếm phiên RP mà không cần đăng nhập lại. | Session store, cookie scope, thiết bị, user và thời điểm phát hiện. |
| Client secret | Có thể cho phép attacker xác thực như confidential client. | Client ID, grant được phép, resource, tenant, secret version và token đã cấp. |
| Private signing key của OP | Có thể ký JWT giả mạo như issuer hợp lệ. | `kid`, issuer, thuật toán, token types, verifier, JWKS cache và thời gian key bị lộ. |
| DPoP private key | Có thể cho phép tạo proof chứng minh sở hữu khóa gắn với token. | Key thumbprint, token `cnf`, client/device và token còn hiệu lực. |
| mTLS client private key/certificate | Có thể cho phép mạo danh client hoặc workload trong kết nối được ràng buộc certificate. | Certificate identity, client registration, certificate chain, endpoint và token binding. |
| Recovery code/MFA secret | Có thể vượt qua hoặc làm suy yếu bước xác thực bổ sung. | Tài khoản, yếu tố xác thực, recovery state và các phiên đã tạo sau đó. |

Phân loại theo credential thực tế, không chỉ theo tên file hoặc nơi phát hiện. Một bản dump có thể chứa nhiều loại bí mật cùng lúc.

## Nguyên tắc ứng phó

### Bảo vệ người dùng và hệ thống trước

Ưu tiên chặn truy cập trái phép, giới hạn quyền của attacker và bảo vệ dữ liệu đang bị đe dọa. Nếu một workload bị xâm nhập, cô lập workload hoặc giảm quyền của nó có thể quan trọng hơn việc chỉ rotate secret.

### Thu hồi đúng phạm vi

Thu hồi credential bị lộ và các credential dẫn xuất có thể đã được cấp. Nếu refresh token bị lộ, cần xem xét cả access token mới đã phát hành từ token family đó. Nếu signing key bị lộ, phải đánh giá toàn bộ JWT ký bằng key trong cửa sổ phơi nhiễm.

### Không làm mất bằng chứng

Không xóa log, pipeline artifact, image, object hoặc bản ghi audit chỉ để “dọn bí mật”. Hạn chế truy cập và bảo toàn bản sao phục vụ điều tra theo quy trình; đồng thời ngăn bí mật tiếp tục được sử dụng.

### Không đưa bí mật vào kênh xử lý sự cố

Ticket, chat, email, ảnh chụp màn hình và báo cáo nên dùng fingerprint, token ID, `kid`, client ID, issuer, timestamp và reference. Không dán access token, refresh token, client secret hoặc private key nguyên vẹn vào ticket.

### Phân biệt containment với recovery

Containment chặn attacker tiếp tục sử dụng credential. Recovery khôi phục dịch vụ và cấp credential mới đáng tin cậy. Không kết thúc sự cố chỉ vì đã rotate secret; phải xác minh credential cũ thực sự không còn được chấp nhận.

## Quy trình ứng phó tổng quát

```mermaid
flowchart TD
    A[Phát hiện credential bị lộ] --> B[Phân loại credential và nguồn lộ]
    B --> C[Đánh giá phạm vi, issuer, client, user và API]
    C --> D[Containment: cô lập, revoke, disable hoặc block]
    D --> E[Bảo toàn log và bằng chứng]
    E --> F[Rotate credential/key và cập nhật verifier]
    F --> G[Kiểm tra token/phiên cũ không còn được chấp nhận]
    G --> H[Khôi phục dịch vụ và giám sát tăng cường]
    H --> I[Thông báo, hậu kiểm và khắc phục nguyên nhân]
```

Các bước có thể diễn ra song song bởi những nhóm khác nhau. Ví dụ nhóm IAM revoke refresh token trong khi nhóm nền tảng cô lập workload và nhóm vận hành bảo toàn log. Cần có incident commander hoặc người điều phối để tránh các thay đổi mâu thuẫn.

## Giai đoạn 1: phát hiện và phân loại

Nguồn phát hiện có thể là secret scanner, cảnh báo từ Git repository, log có token, thông báo từ nhà cung cấp, phát hiện hành vi API bất thường, endpoint bị xâm nhập hoặc báo cáo của người dùng.

Ghi nhận tối thiểu:

- Thời điểm phát hiện và khoảng thời gian có thể bị phơi nhiễm.
- Loại credential, issuer, client ID, tenant, `kid` hoặc key fingerprint nếu có.
- Nguồn lộ: repository, CI/CD, log, crash report, browser storage, máy cá nhân, backup hay workload.
- Ai có quyền truy cập nguồn lộ và liệu nguồn đó còn công khai hay không.
- Credential có còn hiệu lực; nếu không rõ, coi là có thể bị lạm dụng cho đến khi xác minh.
- Các hệ thống, user, API và dữ liệu có thể bị ảnh hưởng.
- Những hành động containment đã thực hiện và người chịu trách nhiệm.

Không truy cập hoặc thử sử dụng token bị lộ bằng tài khoản thật để “xem nó còn chạy không” nếu việc đó có thể tạo thêm truy cập trái phép hoặc phá hủy bằng chứng. Dùng trạng thái từ authorization server, audit log và kiểm thử trong phạm vi được phê duyệt.

## Giai đoạn 2: containment theo loại credential

### Access token bị lộ

Hành động:

1. Xác định issuer, subject/client, audience, scope, expiry và token binding nếu có từ dữ liệu đã được lưu an toàn.
2. Xác định API đã nhận token và tìm request bất thường trong audit log.
3. Nếu authorization server hỗ trợ revocation cho token đó, gửi yêu cầu thu hồi theo đúng endpoint và client authentication.
4. Nếu access token là JWT tự chứa, xác định resource server có kiểm tra revocation/introspection, denylist hoặc sự kiện thu hồi hay chỉ xác minh chữ ký và thời hạn.
5. Khi cần, chặn token/`jti`/session/grant tại gateway hoặc resource server theo cơ chế đã thiết kế; giới hạn denylist theo issuer và token profile.
6. Thu hồi refresh token liên quan nếu attacker có thể lấy token mới.
7. Nếu scope rộng hoặc có truy cập dữ liệu nhạy cảm, đánh giá việc vô hiệu hóa phiên và cấp lại token cho user/client bị ảnh hưởng.

Revocation endpoint có thể không khiến mọi resource server lập tức từ chối JWT đã phát hành. Token tự chứa có thể tiếp tục được chấp nhận đến `exp` nếu API không kiểm tra trạng thái thu hồi hoặc không có cơ chế block bổ sung. Phải xác minh hành vi thực tế của từng API.

### Refresh token bị lộ

Hành động:

1. Xác định subject, client, tenant, token family và thiết bị/session liên quan.
2. Revoke refresh token hoặc grant theo khả năng của authorization server.
3. Nếu dùng rotation, kiểm tra reuse detection và các lần đổi token sau thời điểm lộ.
4. Xem xét thu hồi cả token family nếu không thể xác định token nào còn an toàn.
5. Đánh giá access token được cấp gần đây và thu hồi/chặn theo khả năng của hệ thống.
6. Buộc người dùng hoặc workload thực hiện authorization flow mới khi cần.
7. Nếu token lộ từ thiết bị, đánh giá thiết bị/session đó và xóa credential cục bộ qua cơ chế quản lý thiết bị phù hợp.

Không chỉ xóa refresh token khỏi database của ứng dụng mà bỏ qua trạng thái tại authorization server. Nếu server vẫn chấp nhận token, attacker có thể tiếp tục refresh.

### Session cookie hoặc session ID bị lộ

Hành động:

1. Vô hiệu hóa session record phía server; xóa hoặc đánh dấu revoked session ID tương ứng.
2. Nếu session được sao chép qua nhiều replica, bảo đảm trạng thái invalidation được truyền đến toàn bộ session store.
3. Xóa cookie ở client khi có kênh tương tác phù hợp, nhưng không coi thao tác xóa cookie là containment duy nhất.
4. Xác định phiên được tạo từ tài khoản nào, quyền nào và có hành động bất thường không.
5. Nếu có dấu hiệu chiếm tài khoản, thu hồi refresh token/grant và yêu cầu xác thực lại theo policy.
6. Nếu signing key của cookie hoặc session encryption key bị lộ, đánh giá phạm vi phiên/token được bảo vệ bởi key đó và rotate theo kế hoạch riêng.

Vô hiệu hóa session phía server là bước cốt lõi. Cookie đã bị sao chép vẫn có thể được gửi lại nếu session store còn coi session đó hợp lệ.

### Client secret bị lộ

Hành động:

1. Xác định client ID, secret version, môi trường, grant và resource mà client được phép truy cập.
2. Tạo credential mới bằng secret manager hoặc quy trình quản lý credential đã phê duyệt.
3. Cập nhật workload/client sử dụng credential mới và xác minh hoạt động.
4. Vô hiệu hóa secret cũ tại authorization server; nếu provider hỗ trợ overlap, chỉ giữ trong khoảng chuyển đổi được kiểm soát.
5. Kiểm tra audit token endpoint, client authentication và API access trong cửa sổ lộ secret.
6. Revoke grant/token liên quan nếu policy hoặc bằng chứng cho thấy attacker đã sử dụng client credential.
7. Xóa secret khỏi repository, build artifact và log theo quy trình làm sạch có bảo toàn bằng chứng; rotate mọi bản sao cùng nguồn.

Đổi client secret không tự động vô hiệu hóa access token đã phát hành. Cần đánh giá token/grant hiện có riêng.

### Private signing key của issuer bị lộ

Đây là sự cố có phạm vi lớn vì kẻ tấn công có thể tạo JWT giả mang issuer và claim tùy ý trong giới hạn verifier chấp nhận.

Hành động khẩn cấp:

1. Xác định issuer, `kid`, thuật toán, key fingerprint, thời điểm lộ và mọi môi trường dùng key.
2. Cô lập nguồn ký hoặc vô hiệu hóa key trong HSM/KMS; điều tra quyền truy cập, audit và bản sao key.
3. Tạo key pair mới trong HSM/KMS hoặc vùng bảo vệ tương đương; không tái sử dụng private key đã lộ.
4. Công bố public key mới qua JWKS đã xác minh và điều phối verifier cập nhật.
5. Ngừng ký bằng key cũ và loại key bị compromise khỏi tập key được tin theo kế hoạch khẩn cấp.
6. Gửi thông báo cho mọi resource server, OIDC client, gateway và bên tích hợp phụ thuộc issuer.
7. Làm mới JWKS cache, chặn `kid` bị compromise hoặc áp dụng emergency deny policy tại verifier.
8. Đánh giá mọi JWT được ký trong cửa sổ lộ khóa, không chỉ token có dấu hiệu đã bị dùng.
9. Thu hồi session/grant và yêu cầu xác thực lại nếu token giả có thể đã tạo phiên hoặc cấp quyền.
10. Khôi phục quyền kiểm soát DNS, Discovery, JWKS, pipeline và key management trước khi tin lại issuer.

Xóa key cũ khỏi JWKS là cần thiết nhưng có thể chưa đủ: verifier có thể cache public key cũ, pin key tĩnh hoặc không refresh ngay. Cần xác nhận từng nhóm verifier đã ngừng tin key bị lộ. Với JWT đã được ký bằng key compromise, chữ ký toán học vẫn hợp lệ; verifier cần chính sách từ chối theo key identity hoặc trạng thái sự cố.

### DPoP hoặc mTLS private key bị lộ

Nếu DPoP private key bị lộ, attacker có thể tạo proof bằng khóa đó cho token được ràng buộc với public key tương ứng. Cần:

- Xác định key thumbprint và các token có `cnf.jkt` tương ứng.
- Revoke token/grant hoặc session liên quan theo khả năng của provider.
- Tạo key pair mới trong vùng lưu trữ an toàn.
- Yêu cầu authorization/token flow mới để token được ràng buộc với key mới; không tự sửa claim `cnf`.
- Xác định thiết bị/workload bị ảnh hưởng và xóa key cũ khỏi nơi lưu trữ.

Nếu mTLS client private key hoặc certificate bị lộ, revoke/disable certificate theo PKI/client registration, thay certificate, cập nhật trust store và đánh giá token/client authentication đã thực hiện bằng certificate cũ. Nếu access token cũng bị sender-constrain với certificate, xác minh resource server đã ngừng chấp nhận certificate bị thu hồi.

## Giai đoạn 3: bảo toàn bằng chứng và xác định phạm vi

Sau containment ban đầu, bảo toàn bằng chứng để xác định attacker đã truy cập gì. Nguồn dữ liệu có thể gồm:

- Authorization server audit: token issuance, refresh, revocation, client authentication và consent changes.
- Resource server/gateway: API request, audience, scope, subject/client reference, status code và thời điểm.
- OIDC client: login callback, session creation, logout và token validation result.
- Secret/key management: thao tác đọc, export, ký, rotate, disable hoặc policy change.
- CI/CD và repository: commit, build, artifact, deployment, secret scan và actor.
- DNS, TLS, CDN, reverse proxy và cloud audit: thay đổi routing, certificate, origin và quyền truy cập.
- Endpoint/identity telemetry: thiết bị, workload identity, tài khoản và hành động quản trị.

Tập trung vào metadata và reference. Nếu cần lưu bản sao credential bị lộ để phục vụ điều tra, chỉ dùng kho bằng chứng được mã hóa, kiểm soát truy cập nghiêm ngặt, thời hạn rõ ràng và không nhân bản sang ticket/chat thông thường.

Đánh giá phạm vi theo các chiều:

| Chiều | Câu hỏi |
|---|---|
| Thời gian | Credential có thể bị lộ từ khi nào và được rotate/revoke lúc nào? |
| Danh tính | Subject, client, workload, tenant hoặc issuer nào liên quan? |
| Quyền | Scope, role, grant, resource và audience nào có thể bị sử dụng? |
| Tài nguyên | API, hồ sơ, tenant, dữ liệu hoặc thao tác quản trị nào đã bị truy cập? |
| Đường lộ | Credential có trong repo, log, artifact, thiết bị, backup hay hệ thống bên thứ ba? |
| Lan truyền | Credential này có thể dùng để lấy token/secret/key khác không? |
| Persistence | Attacker có tạo client, redirect URI, key, session, consent hoặc account phụ không? |

Không kết luận “không có truy cập trái phép” chỉ vì không tìm thấy log. Nếu audit không đầy đủ, ghi rõ khoảng mù và giả định thận trọng.

## Giai đoạn 4: rotate và khôi phục theo từng loại

| Loại bị lộ | Containment chính | Khôi phục |
|---|---|---|
| Authorization code | Hủy giao dịch/để code hết hiệu lực; bảo vệ callback và verifier. | Bắt đầu authorization flow mới với `state` và PKCE mới. |
| Access token | Revoke hoặc block tại resource server/gateway; kiểm tra API usage. | Cấp token mới qua flow hợp lệ sau khi xác nhận quyền. |
| Refresh token | Revoke token/family/grant và xử lý reuse. | Yêu cầu authorization/reauthentication theo policy. |
| Session cookie | Invalidate server-side session và cookie liên quan. | Tạo session mới sau khi xác thực cần thiết. |
| Client secret | Disable secret cũ sau chuyển đổi có kiểm soát. | Cập nhật secret mới trong secret manager/workload. |
| OP signing key | Dừng ký, loại key bị compromise, refresh verifier và đánh giá token đã ký. | Dùng key mới, cập nhật JWKS và xác nhận mọi verifier đã tin đúng key set. |
| DPoP private key | Revoke token bound với key cũ và xóa key khỏi thiết bị/workload. | Tạo key mới và phát hành token bound mới. |
| mTLS private key/certificate | Revoke certificate và disable client credential cũ. | Cấp certificate mới, cập nhật client và trust store. |

Không khôi phục dịch vụ bằng cách tạm nới issuer, audience, scope hoặc bỏ xác minh chữ ký. Nếu hệ thống chưa thể xác minh an toàn, giới hạn hoặc tạm dừng chức năng bị ảnh hưởng.

## Kiểm tra credential cũ đã thực sự mất hiệu lực

Sau khi revoke hoặc rotate, cần kiểm tra từ phía verifier/resource server chứ không chỉ dựa vào giao diện quản trị:

- Refresh token cũ không còn đổi được token mới.
- Access token bị thu hồi không còn được chấp nhận theo cơ chế revocation/block đã thiết kế; nếu JWT tự chứa còn hiệu lực, ghi nhận chính xác nơi nào vẫn có thể chấp nhận nó.
- Session ID/cookie cũ không còn mở được phiên RP.
- Client secret cũ không còn xác thực được tại token endpoint.
- Key bị compromise không còn được dùng để ký và verifier không còn tin key đó sau khi cache được làm mới.
- DPoP/mTLS key cũ không còn đáp ứng sender constraint của token mới.
- Không còn replica, region, offline verifier hoặc integration partner nào dùng cấu hình cũ mà chưa được thông báo.

Kiểm tra phải thực hiện bằng test account/credential thử nghiệm hoặc trạng thái audit, không phát lại bí mật thật trong môi trường không kiểm soát. Kết quả cần có timestamp, verifier/endpoint đã kiểm tra và bằng chứng pass/fail.

## Xử lý token tự chứa và cache verifier

JWT access token thường được xác minh offline bằng public key. Vì vậy, revocation ở authorization server có thể không được resource server nhận biết ngay. Các phương án vận hành có thể gồm:

- Access token TTL ngắn để giới hạn cửa sổ sử dụng.
- Introspection hoặc kiểm tra trạng thái tập trung khi kiến trúc yêu cầu.
- Denylist theo `jti` hoặc token/session reference cho trường hợp khẩn cấp, với TTL và namespace rõ ràng.
- Block key theo issuer + `kid` khi signing key bị compromise.
- Gateway policy để từ chối token/issuer/key bị ảnh hưởng.
- Cơ chế push sự kiện thu hồi hoặc invalidation cache đến verifier.

Không dùng `kid` đơn lẻ làm khóa block toàn cục; `kid` chỉ có ý nghĩa trong phạm vi issuer/JWKS. Không xóa toàn bộ JWKS cache mà không có kế hoạch lấy key hợp lệ mới, vì có thể gây gián đoạn xác minh trên diện rộng.

## Thông báo và phối hợp các bên

Sự cố OAuth/OIDC thường liên quan nhiều nhóm: Identity Provider, nhóm API, platform/DevOps, security operations, privacy/legal, hỗ trợ khách hàng và đối tác tích hợp.

Thông báo cần nêu:

- Issuer/client/tenant/resource bị ảnh hưởng.
- Loại credential và thời gian phơi nhiễm ước tính.
- Hành động đã thực hiện: revoke, disable, rotate, block, invalidate.
- Các verifier/partner cần cập nhật hoặc refresh cache.
- Tác động đến người dùng: đăng xuất, đăng nhập lại, MFA hoặc consent lại.
- Cách kiểm tra credential mới và thời điểm dự kiến hoàn tất.
- Kênh liên hệ và người điều phối sự cố.

Không gửi token, secret hoặc private key trong thông báo. Với dữ liệu cá nhân bị truy cập hoặc rò rỉ, phối hợp bộ phận privacy/legal để đánh giá nghĩa vụ thông báo theo chính sách và quy định áp dụng; không tự kết luận nghĩa vụ pháp lý khi chưa đủ dữ kiện.

## Giám sát tăng cường sau khôi phục

Trong giai đoạn sau incident, theo dõi:

- Refresh token reuse, refresh bất thường hoặc token issuance tăng đột biến.
- Client authentication thất bại hoặc sử dụng secret/certificate cũ.
- Request API từ IP, thiết bị, tenant hoặc workload bất thường.
- Token có `iss`, `aud`, `kid`, scope hoặc actor context không mong đợi.
- Unknown `kid`, invalid signature và JWKS fetch bất thường.
- Login/session creation sau khi đã thu hồi phiên.
- Thay đổi client registration, redirect URI, consent, grant hoặc signing key ngoài kế hoạch.
- Thử truy cập bằng credential cũ sau thời điểm revoke/rotate.

Đặt cửa sổ giám sát theo rủi ro và TTL của credential. Đừng tắt cảnh báo sớm chỉ vì hệ thống đã hoạt động trở lại.

## Ví dụ: refresh token xuất hiện trong log

Một nhóm vận hành phát hiện log reverse proxy chứa query/body có refresh token do cấu hình debug sai. Log đã được đẩy sang hệ thống tập trung mà nhiều nhóm có thể truy cập.

Quy trình xử lý:

1. Tắt hoặc sửa cấu hình log để ngừng ghi credential mới; bảo toàn bản log liên quan trong kho bằng chứng hạn chế truy cập.
2. Xác định issuer, client, tenant, subject và khoảng thời gian log chứa token. Không sao chép token vào incident ticket.
3. Yêu cầu authorization server revoke refresh token hoặc token family liên quan; kiểm tra rotation/reuse event.
4. Đánh giá access token được cấp từ refresh token trong cửa sổ phơi nhiễm và khả năng API đã bị truy cập.
5. Buộc phiên/người dùng liên quan authorization lại nếu policy yêu cầu.
6. Giới hạn quyền truy cập log, áp dụng redaction và kiểm tra các bản sao, export, backup theo quy trình retention/evidence.
7. Tìm các log khác có cùng cấu hình, sửa pipeline và bổ sung secret scanning.
8. Xác minh refresh token cũ không còn được chấp nhận và giám sát reuse sau incident.

Chỉ xóa log khỏi một dashboard không giải quyết được bản sao ở archive, export, backup hoặc hệ thống downstream. Cần lập bản đồ nơi dữ liệu đã được sao chép và áp dụng kiểm soát truy cập/xóa phù hợp mà vẫn giữ bằng chứng cần thiết.

## Ví dụ: private signing key của OP bị lộ

Một private signing key dùng để ký JWT của issuer bị phát hiện trong build artifact có quyền tải xuống rộng. Kẻ tấn công có thể đã sao chép key trước khi artifact bị gỡ.

Quy trình xử lý:

1. Xác định `kid`, key fingerprint, thuật toán, issuer và mọi loại token được ký bằng key.
2. Cô lập build artifact và khóa quyền truy cập nguồn phát hành; bảo toàn bằng chứng.
3. Disable key trong HSM/KMS hoặc signing service và ngừng phát hành token bằng key đó.
4. Tạo key mới trong vùng bảo vệ, công bố public key mới qua JWKS tin cậy.
5. Phối hợp tất cả verifier refresh JWKS; áp dụng block cho issuer/key identity cũ và xác nhận cache/replica đã cập nhật.
6. Đánh giá token giả có thể đã được ký trong cửa sổ phơi nhiễm và những phiên/API request đã được chấp nhận.
7. Thu hồi session/grant, yêu cầu reauthentication hoặc chặn quyền theo phạm vi bị ảnh hưởng.
8. Kiểm tra pipeline, image, backup, quyền truy cập HSM/KMS và các private key khác có thể cùng bị lộ.
9. Chỉ khôi phục trust khi nguồn Discovery/JWKS, key management và toàn bộ verifier đã được kiểm soát.

Không chỉ xóa public key khỏi JWKS rồi coi sự cố đã kết thúc. Verifier có thể cache key cũ, và token giả đã được phát hành có thể đã tạo phiên hoặc hành động không thể đảo ngược.

## Những lỗi ứng phó thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Chỉ xóa token khỏi log | Attacker vẫn có bản sao và tiếp tục sử dụng. | Revoke/block credential và điều tra token dẫn xuất. |
| Chỉ đổi client secret | Access token đã phát hành có thể vẫn hợp lệ. | Đánh giá/revoke token và grant liên quan riêng. |
| Chỉ xóa cookie ở browser | Session server-side có thể vẫn hoạt động. | Invalidate session store và đồng bộ replica. |
| Giả định JWT revoke có hiệu lực tức thì | Resource server offline có thể vẫn chấp nhận JWT. | Kiểm tra revocation propagation, TTL, denylist/introspection. |
| Xóa key khỏi JWKS nhưng không refresh verifier | Cache key cũ vẫn có thể xác minh token giả. | Điều phối cache invalidation và block key trên mọi verifier. |
| Rotate key nhưng không điều tra nguồn lộ | Attacker có thể lấy key mới hoặc chiếm lại signing service. | Khôi phục control plane, HSM/KMS, pipeline và quyền truy cập trước. |
| Retry mọi lỗi token endpoint | Có thể tạo request lặp, lockout hoặc hành vi khó kiểm soát. | Phân loại lỗi, retry có giới hạn và xử lý timeout không rõ kết quả. |
| Dán bí mật vào incident ticket | Mở rộng số người và hệ thống có thể truy cập bí mật. | Dùng fingerprint/reference và kho bằng chứng có kiểm soát. |
| Xóa bằng chứng ngay khi rotate | Mất khả năng xác định phạm vi và nguyên nhân. | Bảo toàn log/artifact theo quy trình evidence. |
| Khôi phục bằng cách bỏ xác minh token | Mở cửa cho giả mạo danh tính và quyền. | Giới hạn chức năng cho đến khi trust chain được khôi phục. |

## Checklist ứng phó sự cố

- Đã phân loại chính xác token, secret, cookie hoặc key bị lộ chưa?
- Đã xác định issuer, tenant, client, subject, audience, scope và thời gian phơi nhiễm chưa?
- Đã dừng nguồn lộ và cô lập workload/tài khoản/hạ tầng bị xâm nhập chưa?
- Đã revoke hoặc disable credential cũ tại nơi có thẩm quyền chưa?
- Đã đánh giá token/grant/session được tạo từ credential đó chưa?
- Nếu signing key bị lộ, đã rotate key và cập nhật mọi verifier/cache chưa?
- Đã bảo toàn log, audit, artifact và bằng chứng mà không phát tán bí mật thêm chưa?
- Đã kiểm tra credential cũ thực sự không còn được chấp nhận chưa?
- Đã thông báo các API, client, partner và nhóm vận hành phụ thuộc chưa?
- Đã đánh giá tác động dữ liệu và nghĩa vụ thông báo với privacy/legal chưa?
- Đã bật giám sát tăng cường sau khôi phục chưa?
- Đã xác định nguyên nhân gốc và kế hoạch ngăn tái diễn chưa?

## Tự kiểm tra

1. Vì sao cần phân biệt access token, refresh token, client secret và private signing key trước khi ứng phó?
2. Nếu access token JWT bị lộ và resource server chỉ xác minh offline, revocation có thể bị giới hạn như thế nào?
3. Khi refresh token bị lộ, vì sao phải đánh giá token family và access token đã được cấp?
4. Đổi client secret có tự động vô hiệu hóa access token cũ không? Giải thích.
5. Vì sao private signing key compromise có thể ảnh hưởng toàn bộ verifier tin issuer?
6. Tại sao xóa key khỏi JWKS chưa đủ nếu verifier còn cache public key cũ?
7. Khi DPoP private key bị lộ, cần xử lý token có `cnf.jkt` như thế nào?
8. Những bằng chứng nào cần bảo toàn khi credential bị phát hiện trong CI/CD hoặc log?
9. Vì sao không nên đưa token/secret nguyên vẹn vào incident ticket?
10. Điều kiện nào cần xác minh trước khi tuyên bố hệ thống đã khôi phục an toàn?

Ứng phó lộ token, secret hoặc khóa ký phải bắt đầu bằng phân loại credential và xác định phạm vi tin cậy bị ảnh hưởng. Thu hồi đúng token/grant/session, rotate secret hoặc key, cập nhật mọi verifier và xác minh credential cũ đã mất hiệu lực; đồng thời bảo toàn bằng chứng, phối hợp thông báo và giám sát tăng cường. Khôi phục chỉ hoàn tất khi nguyên nhân lộ đã được kiểm soát và các thành phần phụ thuộc không còn tin credential bị xâm phạm.
