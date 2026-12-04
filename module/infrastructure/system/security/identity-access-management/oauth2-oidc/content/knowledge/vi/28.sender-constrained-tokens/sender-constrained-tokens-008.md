# Quản lý khóa client và mất khóa

## Bối cảnh và mục tiêu

Bài học thuộc module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`, trong chương **Ràng buộc người gửi**. Module giúp người học phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token và ID token, xác minh token, quản lý phiên, consent, refresh, thu hồi và phòng vệ trước tấn công trên ứng dụng web, mobile và dịch vụ.

Đây là kiến thức bảo mật ở mức giao thức, áp dụng cho nhiều nền tảng. Nội dung không phụ thuộc Java, Spring hay Spring Security.

Sender-constrained access token được ràng buộc với một khóa hoặc chứng thư mà client phải chứng minh đang sở hữu khi sử dụng token. Cách này giảm nguy cơ một attacker chỉ đánh cắp được chuỗi access token rồi dùng nó từ một thiết bị khác. Hai cơ chế OAuth thường gặp là DPoP và mutual TLS (mTLS).

Khả năng bảo vệ phụ thuộc trực tiếp vào việc quản lý private key hoặc private key của chứng thư. Nếu khóa bị xuất, sao chép, mất, hỏng, bị malware sử dụng hoặc bị thu hồi mà hệ thống không cập nhật token binding, sender constraint có thể mất tác dụng hoặc làm client hợp lệ không thể truy cập API.

Quản lý khóa vì vậy là một vòng đời gồm tạo khóa, lưu trữ, sử dụng, rotation, thu hồi, hủy và phục hồi dịch vụ. Khi mất khóa, nguyên tắc an toàn là đăng ký một khóa mới qua quy trình xác thực lại và cấp token mới phù hợp; không giả định có thể khôi phục quyền sử dụng token cũ bằng cách thay một khóa khác vào.

Sau bài học, người học có thể:

- Phân biệt khóa DPoP với private key của chứng thư mTLS và hiểu token binding tương ứng.
- Thiết kế tạo, lưu trữ và sử dụng khóa client theo nguyên tắc tối thiểu quyền.
- Quản lý rotation khóa/chứng thư mà không làm nhầm token cũ với token mới.
- Phân biệt mất khóa, hỏng khóa và nghi ngờ khóa bị xâm phạm.
- Thu hồi token, grant, chứng thư hoặc client binding khi cần.
- Thiết kế re-enrollment và khôi phục truy cập sau khi thiết bị mất khóa.
- Quản lý nhiều thiết bị/installation độc lập và kiểm thử quy trình sự cố.

## Sender-constrained token dựa vào điều gì?

Bearer access token có thể được sử dụng bởi bất kỳ bên nào nắm giữ token. Sender-constrained token bổ sung một bằng chứng chứng minh client đang giữ khóa hoặc chứng thư được liên kết với token.

| Cơ chế | Khóa/chứng thư được dùng | Token binding thường gặp | Bằng chứng khi gọi API |
|---|---|---|---|
| DPoP (RFC 9449) | Cặp khóa bất đối xứng do client quản lý | `cnf.jkt`: thumbprint của public JWK | DPoP proof JWT được ký cho từng HTTP request bằng private key tương ứng. |
| mTLS certificate-bound token (RFC 8705) | Private key của client certificate | `cnf.x5t#S256`: thumbprint chứng thư X.509 | TLS handshake chứng minh client nắm private key của chứng thư. |

Với DPoP, public key được thể hiện trong header `jwk` của proof; resource server tính thumbprint và so sánh với binding trong access token. Với mTLS, server so sánh thumbprint của client certificate trong TLS connection với binding trong token.

Token binding không biến access token thành bí mật mã hóa. Token vẫn cần được bảo vệ như bearer credential; sender constraint bổ sung điều kiện sử dụng chứ không loại bỏ nhu cầu TLS, token lifetime ngắn, revocation và authorization policy.

## Phân biệt khóa DPoP và khóa mTLS

### Khóa DPoP

DPoP dùng cặp khóa ký proof. Client tạo private key và giữ nó trong môi trường của mình; public key được đưa vào DPoP proof. Khi Authorization Server cấp DPoP-bound access token, token có thể chứa claim confirmation `cnf.jkt` tương ứng với JWK thumbprint.

Private key DPoP không phải client secret dùng chung. Nó nên thuộc một installation hoặc một security principal cụ thể. Mỗi thiết bị/installation nên có khóa riêng để việc mất hoặc thu hồi một thiết bị không ảnh hưởng toàn bộ người dùng.

### Khóa mTLS

mTLS dùng chứng thư X.509 được cấp bởi CA hoặc PKI tin cậy. Client giữ private key tương ứng với certificate; khi mở TLS connection, client chứng minh sở hữu khóa. Authorization Server có thể phát hành access token gắn với thumbprint của certificate, thường qua `cnf.x5t#S256`.

Chứng thư có vòng đời riêng: tạo key pair, tạo CSR, CA cấp certificate, triển khai certificate, gia hạn, thu hồi và hết hạn. Thay certificate có thể làm thay đổi thumbprint, kể cả khi tổ chức giữ lại cùng public key trong certificate mới. Vì vậy, token đã bind với certificate cũ không tự động bind sang certificate mới.

### Client authentication và token binding là hai mục đích khác nhau

mTLS có thể được dùng để xác thực client tại Token Endpoint, để ràng buộc access token với certificate, hoặc cho cả hai mục đích. Cấu hình client authentication bằng certificate không tự động chứng minh rằng access token đã được sender-constrain; token binding phải được Authorization Server phát hành và Resource Server kiểm tra theo RFC 8705.

Tương tự, DPoP proof chứng minh sở hữu khóa cho request nhưng không thay thế mọi cơ chế xác thực client tại Token Endpoint. Hãy xác định rõ khóa nào dùng để xác thực client, khóa nào dùng để ràng buộc token và profile nào áp dụng.

## Vòng đời quản lý khóa client

Một vòng đời khóa an toàn cần có owner, trạng thái và sự kiện audit ở mỗi giai đoạn:

```mermaid
stateDiagram-v2
    [*] --> Planned
    Planned --> Generated
    Generated --> Active
    Active --> RotationPending
    RotationPending --> ActiveNewKey
    Active --> SuspectedCompromise
    Active --> LostOrUnavailable
    SuspectedCompromise --> Revoked
    LostOrUnavailable --> Revoked
    ActiveNewKey --> RetiredOldKey
    Revoked --> ReEnrolled
    RetiredOldKey --> Destroyed
    ReEnrolled --> Active
    Destroyed --> [*]
```

Các giai đoạn chính:

1. **Inventory và ownership**: biết khóa thuộc client, user, device, workload hoặc certificate identity nào.
2. **Generation**: tạo khóa bằng cryptographic random generator và thuật toán được profile cho phép.
3. **Registration/binding**: đăng ký public key/certificate hoặc để Authorization Server nhận diện theo flow; liên kết token với đúng khóa.
4. **Secure storage**: giữ private key trong vùng bảo vệ phù hợp, giới hạn khả năng export và sử dụng.
5. **Use**: chỉ ký proof hoặc thực hiện TLS handshake trong đúng client context.
6. **Rotation**: cấp khóa/chứng thư mới, chuyển token/traffic sang binding mới theo kế hoạch.
7. **Revocation**: chặn khóa, certificate, token hoặc grant khi bị mất/compromise.
8. **Retirement/destruction**: xóa khóa cũ theo quy trình và lưu audit metadata cần thiết.

Không lưu private key, seed hoặc secret vào file cấu hình, source control, log, telemetry hay ticket hỗ trợ. Public key/thumbprint có thể được lưu để nhận diện, nhưng không được nhầm public key với private key.

## Tạo khóa và đăng ký client

### DPoP key generation

Client tạo cặp khóa bất đối xứng bằng thư viện mật mã đáng tin cậy và thuật toán được Authorization Server/Resource Server hỗ trợ. DPoP proof phải dùng thuật toán chữ ký được cho phép; không dùng `alg: none` hoặc tự thiết kế thuật toán.

Quy tắc thiết kế:

- Tạo khóa riêng cho từng installation/device hoặc security principal phù hợp.
- Dùng nguồn ngẫu nhiên mật mã của nền tảng.
- Ưu tiên khóa không thể export nếu platform hỗ trợ và trải nghiệm phục hồi đã được thiết kế.
- Không gửi private key đến Authorization Server; chỉ public JWK/thumbprint cần thiết xuất hiện trong proof/binding.
- Ghi nhận key identifier, creation time, algorithm, owner và trạng thái; không ghi private material.
- Nếu cần đăng ký public key trước, xác minh người dùng/client và chống đăng ký khóa vào account khác.

Trong DPoP, public JWK được đưa vào proof JWT. Authorization Server có thể bind access token với thumbprint của public key; Resource Server xác minh proof và so sánh `cnf.jkt`. Client không được tự sửa claim `cnf` trong token.

### mTLS certificate enrollment

Với mTLS, client tạo private key và CSR trong môi trường được bảo vệ. CA/PKI kiểm tra danh tính, policy và quyền cấp chứng thư trước khi ký certificate.

Certificate profile nên xác định:

- Subject/SAN hoặc URI identity gắn với client/workload.
- Key usage và extended key usage phù hợp cho client authentication.
- Thuật toán, độ dài khóa và thời hạn certificate theo policy.
- CA chain/trust anchor và cách phân phối certificate.
- Quy trình gia hạn, thu hồi và kiểm tra trạng thái certificate.

Không dùng một certificate/private key chung cho nhiều tổ chức hoặc nhiều workload nếu không có lý do và kiểm soát rủi ro được phê duyệt. Chia nhỏ identity giúp thu hồi đúng phạm vi và điều tra rõ nguồn request.

## Lưu trữ và bảo vệ private key

Mức bảo vệ phù hợp phụ thuộc loại client:

| Môi trường | Cách bảo vệ nên cân nhắc | Rủi ro cần xử lý |
|---|---|---|
| Browser/SPA | Tránh để private key hoặc token dài hạn trong storage đọc được bởi mọi script; đánh giá BFF và browser key APIs theo threat model | XSS có thể gọi API ký hoặc lấy token dù key không export được. |
| Mobile/native | OS keystore/keychain, hardware-backed key khi có; khóa theo app/device và access control | Root/jailbreak, malware, backup/restore, reinstall và mất thiết bị. |
| Desktop/CLI | OS credential store, TPM hoặc hardware token khi phù hợp; phân quyền file/process | Malware cùng user, file permission sai, profile copy và máy dùng chung. |
| Server workload | HSM/KMS, secret manager hoặc workload identity; quyền ký giới hạn theo service | Credential leakage trong CI/CD, image, environment, debug endpoint hoặc runtime compromise. |
| mTLS gateway/service mesh | Certificate/key store được quản lý tập trung, tự động rotation và policy cấp phát | TLS termination, header spoofing và certificate propagation không an toàn. |

### Không export không có nghĩa là không thể bị lạm dụng

Một private key không export được vẫn có thể bị attacker sử dụng nếu họ chiếm quyền gọi thao tác ký trên thiết bị hoặc tiến trình giữ khóa. Ví dụ, XSS có thể không đọc private key nhưng có thể gọi chức năng ứng dụng để tạo request hợp lệ nếu không có kiểm soát bổ sung.

Vì vậy cần kết hợp:

- Xác thực và phân quyền trước thao tác ký nhạy cảm.
- User presence/biometric confirmation khi phù hợp với mức rủi ro.
- Giới hạn key usage và API có thể gọi.
- Bảo vệ runtime, chống XSS/malware và cập nhật nền tảng.
- Giám sát hành vi sử dụng khóa bất thường.
- Thu hồi token/binding khi thiết bị hoặc workload bị xâm phạm.

Biometric/OS unlock thường chỉ mở quyền sử dụng khóa cục bộ; không nên tự suy diễn rằng mỗi request đã có user verification mạnh nếu giao thức và platform không cung cấp bằng chứng tương ứng.

## Rotation khóa DPoP

DPoP-bound access token gắn với thumbprint của public key cụ thể. Nếu client tạo key pair mới, thumbprint thay đổi; token cũ vẫn bind với key cũ.

Một quy trình rotation thông thường:

1. Tạo DPoP key pair mới trong secure storage.
2. Xác thực lại client/user theo policy và yêu cầu token mới được bind với public key mới.
3. Xác minh token mới chứa `cnf.jkt` khớp public key mới.
4. Chuyển request mới sang token mới và proof được ký bằng private key mới.
5. Theo dõi lỗi/traffic còn dùng token cũ trong thời gian overlap được phê duyệt.
6. Thu hồi token/grant cũ hoặc chờ token hết hạn theo policy; xóa khóa cũ khi không còn nhu cầu.
7. Ghi audit rotation, key identifiers và kết quả xác minh.

Không thay private key tại chỗ rồi tiếp tục gửi token cũ. Resource Server sẽ thấy thumbprint proof không khớp `cnf.jkt` và phải từ chối.

Nếu Authorization Server hỗ trợ token exchange hoặc quy trình cấp lại token cho key mới, hãy dùng đúng profile/policy. Không giả định refresh token có thể đổi sender binding tự động; cần kiểm tra cơ chế provider hỗ trợ và việc refresh token có được bind với cùng key hay không.

## Gia hạn và rotation chứng thư mTLS

Certificate có thời hạn. Trước khi hết hạn, hệ thống cần cấp certificate mới, phân phối và chuyển kết nối sang certificate mới.

Khi certificate mới có thumbprint khác, access token đã bind với certificate cũ không tự động hợp lệ với certificate mới. Kế hoạch rotation cần xác định:

- Cấp token mới bind với certificate mới vào thời điểm nào.
- Có cho phép overlap hai certificate trong khoảng chuyển đổi hay không.
- Resource Server tin cả hai certificate binding trong khoảng nào.
- Khi nào thu hồi certificate cũ và token liên quan.
- Cách xử lý connection pool/TLS session còn sử dụng certificate cũ.

Nếu giữ cùng private key nhưng CA cấp certificate mới, thumbprint certificate vẫn có thể đổi. Nếu đổi cả key pair, cần triển khai public key mới và xác minh chuỗi CA. Không kéo dài certificate hết hạn hoặc tắt kiểm tra certificate status để tránh gián đoạn.

### Thu hồi certificate

Khi certificate bị mất private key hoặc nghi ngờ bị lộ, CA/PKI cần đánh dấu certificate revoked theo quy trình. Các thành phần xác minh có thể dùng CRL, OCSP hoặc cơ chế trạng thái certificate được triển khai.

Chỉ thu hồi certificate có thể chưa đủ để chặn access token đã cấp nếu Resource Server không kiểm tra certificate binding ở mỗi kết nối hoặc token được dùng trong một kiến trúc TLS termination không chuyển tiếp danh tính đúng cách. Cần xem xét đồng thời:

- Thu hồi certificate tại CA/PKI.
- Chặn certificate thumbprint ở gateway/Resource Server nếu cần phản ứng nhanh.
- Thu hồi access token/refresh token/grant liên quan theo khả năng Authorization Server.
- Xóa hoặc invalidation cache certificate/token binding.
- Cấp certificate mới sau khi xác minh lại workload/client.

## Mất khóa: phân biệt mất khả dụng và xâm phạm

Không phải mọi sự cố khóa đều giống nhau. Cách xử lý phụ thuộc việc khóa chỉ không truy cập được hay attacker có thể sử dụng nó.

| Tình huống | Dấu hiệu | Cách xử lý ban đầu |
|---|---|---|
| Mất thiết bị | Thiết bị không còn dưới quyền kiểm soát của chủ sở hữu | Đánh dấu device/key binding bị mất, thu hồi session/token liên quan và yêu cầu re-enrollment trên thiết bị mới. |
| Hỏng phần cứng hoặc reset keystore | Khóa không còn tồn tại hoặc OS không thể sử dụng | Xem khóa là unavailable; xác thực lại và tạo khóa mới. |
| Reinstall/restore không mang theo khóa | App cài lại nhưng key store không khôi phục key cũ | Không giả định key cũ có thể tái tạo; re-enroll và cấp token mới. |
| Quên PIN/biometric lockout | Người dùng không mở được key store | Dùng recovery của OS/platform; nếu key bị xóa hoặc reset, thực hiện re-enrollment. |
| Private key bị sao chép/lộ | Có dấu hiệu export, malware, credential leak hoặc hoạt động bất thường | Coi là compromise; revoke binding/certificate, token/grant và rotate khóa ngay. |
| Quyền ký bị lạm dụng | Key không export nhưng attacker gọi được API ký | Cô lập thiết bị/process, revoke token, điều tra runtime và khôi phục sau khi làm sạch. |

### Mất khóa DPoP

Nếu private key DPoP bị mất vĩnh viễn, client không thể tạo proof hợp lệ cho token bind với key đó. Client không thể chỉ tạo key mới rồi tiếp tục sử dụng access token cũ.

Quy trình khôi phục:

1. Xác minh người dùng hoặc workload qua một phương thức recovery độc lập với khóa đã mất.
2. Đánh dấu device/key binding cũ là lost hoặc revoked.
3. Thu hồi access token, refresh token hoặc grant liên quan nếu hệ thống có thể xác định; nếu không, áp dụng trạng thái deny/revocation theo client/device/principal.
4. Tạo DPoP key pair mới trên thiết bị/installation hiện tại.
5. Thực hiện authorization/re-enrollment để Authorization Server cấp token mới bind với key mới.
6. Xác minh `cnf.jkt` và thử request đến Resource Server.
7. Xóa hoặc vô hiệu hóa dữ liệu/key metadata cũ; audit lý do và thời điểm.

Nếu private key cũ có khả năng bị attacker giữ, không chờ token hết hạn trước khi chặn. Cần thu hồi/deny binding càng sớm càng tốt và kiểm tra hoạt động đã xảy ra trong thời gian nghi ngờ.

### Mất private key mTLS

Nếu private key của certificate bị mất nhưng không có dấu hiệu lộ, workload không thể hoàn tất mTLS handshake với certificate đó. Cấp key pair và certificate mới, cập nhật client registration/trust chain và cấp access token mới bind với certificate mới.

Nếu key bị lộ, thu hồi certificate ngay theo quy trình CA/PKI, chặn thumbprint tại các Resource Server/gateway và thu hồi token liên quan. Không chỉ cấp certificate mới mà vẫn để certificate cũ được chấp nhận.

## Re-enrollment và recovery an toàn

Recovery là quy trình thiết lập một credential/binding mới sau khi credential cũ mất hoặc bị thu hồi. Recovery không phải thao tác “khôi phục” private key bằng cách tin một yêu cầu đến từ thiết bị mới.

Một quy trình an toàn nên có:

1. **Identity proofing**: xác minh người dùng/workload bằng phương thức độc lập và đủ mạnh.
2. **Risk assessment**: kiểm tra thiết bị mới, vị trí, thời điểm, thay đổi thông tin recovery và tín hiệu gian lận.
3. **Old binding revocation**: vô hiệu hóa key/certificate binding cũ, session và token liên quan.
4. **New key generation**: tạo khóa mới tại thiết bị/workload mới; private key không đi qua kênh hỗ trợ.
5. **Registration**: gắn public key/certificate mới với đúng principal/client sau khi xác minh.
6. **Token issuance**: cấp token mới có sender binding mới, audience/scope tối thiểu và thời hạn phù hợp.
7. **Notification and audit**: thông báo thay đổi credential, ghi nhận ai/thiết bị nào/thời điểm nào và cung cấp đường báo cáo gian lận.

Không cho phép nhân viên hỗ trợ yêu cầu người dùng gửi private key, seed, certificate bundle chứa private key hoặc DPoP proof để “kiểm tra”. Không gửi khóa qua email/chat/ticket.

### Recovery code và khóa dự phòng

Recovery code có thể giúp khôi phục quyền truy cập tài khoản, nhưng không nên chứa hoặc tái tạo private key sender-constrained. Khi dùng recovery code để xác minh người dùng, hệ thống vẫn nên tạo khóa mới và cấp token mới.

Nếu tổ chức cần nhiều thiết bị, mỗi thiết bị nên có binding riêng. Không copy một private key dùng chung sang mọi thiết bị để đơn giản hóa recovery; việc đó làm tăng blast radius và khiến thu hồi một thiết bị khó khăn.

## Quản lý nhiều thiết bị và nhiều khóa

Một người dùng có thể đăng nhập từ điện thoại, laptop và tablet. Mỗi installation nên có key identifier riêng và trạng thái riêng:

| Thuộc tính | Ví dụ |
|---|---|
| Principal | `(issuer, subject)` đã xác minh |
| Device/installation ID | `device-72a1` |
| Key ID | `dpop-key-2026-04` hoặc certificate thumbprint |
| Binding type | DPoP hoặc mTLS |
| Created/last used | Thời điểm tạo và lần sử dụng gần nhất |
| Status | Active, rotation-pending, lost, suspected, revoked |
| Token/grant reference | Các grant/token được cấp với binding đó nếu có thể liên kết |

Trang quản lý thiết bị có thể cho phép người dùng xem và thu hồi một thiết bị. Thao tác thu hồi phải thực hiện server-side, cập nhật token/grant state và truyền đến các Resource Server theo SLA. Xóa một dòng thiết bị khỏi giao diện mà không vô hiệu hóa binding phía server không phải là thu hồi.

Không dùng một khóa duy nhất cho mọi thiết bị của một user. Nếu một thiết bị bị mất, tổ chức cần có khả năng thu hồi riêng binding đó mà không làm gián đoạn toàn bộ thiết bị còn lại, trừ khi có dấu hiệu account compromise diện rộng.

## Token lifecycle khi key thay đổi

Access token sender-constrained gắn với khóa cụ thể. Khi khóa thay đổi, cần xem token nào còn phụ thuộc khóa cũ:

- Access token đang dùng: chỉ hoạt động khi client chứng minh đúng binding cũ.
- Refresh token: có thể được ràng buộc với client/key theo policy; không giả định có thể dùng key mới nếu chưa có cơ chế rebind được định nghĩa.
- Token exchange: có thể là một lựa chọn để cấp token cho resource/audience khác, nhưng không tự giải quyết recovery nếu subject/client không còn credential hợp lệ.
- Session RP: có thể còn tồn tại độc lập với DPoP key, nhưng cần đánh giá lại mức assurance và thiết bị sau sự cố.

Khi khóa bị compromise, nên thu hồi tất cả credential có thể bị ảnh hưởng thay vì chỉ token đang được quan sát. Phạm vi gồm refresh token family, authorization grant, client assertion key, mTLS certificate và session tùy quan hệ thực tế.

### Overlap khi rotation và khi compromise

Rotation định kỳ có thể cần một khoảng overlap ngắn để chuyển traffic. Compromise là sự cố khẩn cấp: không kéo dài overlap chỉ để tránh gián đoạn. Hãy phân biệt:

| Trường hợp | Overlap | Hành động |
|---|---|---|
| Rotation có kế hoạch | Có thể cho phép ngắn hạn, có ngày kết thúc | Cấp token mới, chuyển traffic, theo dõi, thu hồi key/token cũ. |
| Khóa mất nhưng chưa có dấu hiệu lộ | Có thể cần đánh giá phạm vi; binding cũ thường không sử dụng được | Đánh dấu lost, re-enroll, cấp token mới; thu hồi theo policy. |
| Khóa nghi bị compromise | Không duy trì overlap không cần thiết | Cô lập, revoke ngay, rotate/re-enroll và điều tra. |

## Ứng phó sự cố khóa bị lộ

Khi nghi ngờ private key bị xâm phạm:

1. Xác định key ID, certificate thumbprint, client, principal, thiết bị/workload và resource server bị ảnh hưởng.
2. Cô lập thiết bị/process hoặc workload để ngăn tiếp tục sử dụng khóa.
3. Thu hồi certificate tại CA/PKI nếu là mTLS; chặn key binding ở Authorization Server/Resource Server nếu là DPoP.
4. Thu hồi access token, refresh token family, grant hoặc session liên quan theo khả năng.
5. Invalidate cache và phát sự kiện thu hồi đến mọi gateway/replica/resource server.
6. Kiểm tra log issuance, token exchange, introspection, DPoP proof, TLS certificate identity và API request.
7. Xác định request trái phép và side effect nghiệp vụ; phối hợp chủ tài nguyên để khắc phục.
8. Tạo key/certificate mới sau khi xác minh thiết bị/workload sạch và principal được recovery an toàn.
9. Theo dõi hoạt động sau khôi phục và kiểm thử lại sender binding.

Không chỉ xóa public key khỏi một client registry rồi cho rằng token đã mất hiệu lực. Resource Server có thể vẫn chấp nhận token nếu binding/revocation state không được cập nhật.

## Kiểm thử vòng đời khóa

Kiểm thử nên bao phủ cả tình huống bình thường và lỗi:

- Tạo DPoP key mới, xin token và xác minh `cnf.jkt` khớp thumbprint.
- Gửi request bằng proof ký từ khóa khác; Resource Server phải từ chối.
- Tạo key mới nhưng tiếp tục dùng token cũ; server phải từ chối do binding không khớp.
- Rotate DPoP key, cấp token mới và xác minh token cũ được xử lý theo policy.
- Certificate mTLS mới có thumbprint khác; token cũ không được tự động chấp nhận với certificate mới.
- Certificate hết hạn hoặc revoked; kết nối/token bị từ chối theo trạng thái được kiểm tra.
- Mất thiết bị, reinstall hoặc reset keystore; recovery tạo key mới và thu hồi binding cũ.
- Giả lập private key compromise; kiểm tra revoke, cache invalidation và propagation đến mọi replica.
- Thử truy cập API bằng token bị sao chép nhưng không có private key/certificate tương ứng.
- Kiểm tra multi-device: thu hồi một thiết bị không ảnh hưởng thiết bị khác nếu policy không yêu cầu revoke toàn account.
- Replay DPoP proof và xác minh `jti`/nonce/replay cache hoạt động.
- Kiểm tra log, crash report, backup và telemetry không chứa private key hoặc token nguyên văn.

Đo thời gian từ lúc báo mất/compromise đến khi mọi Resource Server từ chối token gắn với binding cũ. Đây là chỉ số vận hành quan trọng, không chỉ là kết quả của một unit test.

## Lỗi thường gặp và cách phòng vệ

| Lỗi | Hậu quả | Cách phòng vệ |
|---|---|---|
| Dùng chung private key trên nhiều thiết bị | Mất một thiết bị có thể ảnh hưởng mọi thiết bị; khó thu hồi riêng | Mỗi device/installation có key binding riêng. |
| Lưu private key trong source/config/log | Khóa bị sao chép và sử dụng ngoài client | Secure storage, secret manager/HSM và redaction. |
| Nghĩ non-exportable key không thể bị lạm dụng | Malware/XSS vẫn có thể gọi thao tác ký | Bảo vệ runtime, kiểm soát thao tác ký, user presence và giám sát. |
| Thay DPoP key nhưng tiếp tục dùng access token cũ | Thumbprint proof không khớp `cnf.jkt` | Cấp token mới bind với key mới; xử lý token cũ theo policy. |
| Cấp certificate mới nhưng không xử lý token cũ | Token cũ có thể còn được dùng sai cách hoặc bị gián đoạn | Kế hoạch overlap, cấp token mới và thu hồi binding cũ. |
| Chỉ thu hồi certificate nhưng bỏ qua token/cache | Resource Server có thể vẫn chấp nhận token theo trạng thái cũ | Revoke certificate, token/grant, binding và invalidate cache. |
| Recovery bằng cách gửi private key qua support | Credential có thể bị lộ thêm | Re-enrollment với key mới; support không bao giờ nhận private key. |
| Xóa device khỏi UI nhưng không revoke server-side | Token cũ vẫn hoạt động | Cập nhật binding/grant state và xác nhận propagation. |
| Cho overlap lâu khi key compromise | Attacker tiếp tục sử dụng khóa cũ | Revoke khẩn cấp; overlap chỉ dành cho rotation có kế hoạch. |
| Dùng certificate cho client auth rồi mặc định token đã sender-constrained | RS không kiểm tra token/certificate binding | Phân biệt client authentication và certificate-bound access token. |

## Ví dụ tổng hợp

Một ứng dụng mobile sử dụng DPoP-bound access token để gọi API tài khoản. Mỗi installation có một DPoP key pair riêng được lưu trong secure hardware-backed keystore khi thiết bị hỗ trợ.

1. Người dùng đăng nhập qua OIDC Authorization Code + PKCE.
2. Ứng dụng tạo DPoP key pair và gửi proof phù hợp trong quá trình lấy token.
3. Authorization Server cấp access token có `cnf.jkt` khớp public key của installation.
4. Mỗi API request có DPoP proof mới; Resource Server xác minh chữ ký, `htm`, `htu`, `iat`, `jti`, `ath` và key thumbprint.
5. Người dùng làm mất điện thoại. Họ đăng nhập vào trang quản lý thiết bị bằng recovery flow độc lập và báo mất installation cũ.
6. Backend đánh dấu device/key binding cũ là lost, thu hồi session/token/grant liên quan theo policy và phát sự kiện đến các Resource Server.
7. Người dùng đăng nhập trên điện thoại mới. Ứng dụng tạo key pair mới, thực hiện re-enrollment và nhận token mới có `cnf.jkt` mới.
8. Request bằng token cũ và proof từ key mới bị từ chối. Thiết bị cũ cũng không còn được chấp nhận sau khi revocation propagation hoàn tất.
9. Audit ghi nhận thời điểm báo mất, key binding cũ, key binding mới, token/grant bị thu hồi và thời gian propagation.

Nếu có dấu hiệu malware đã sử dụng khóa cũ trước khi báo mất, sự cố được nâng mức thành key compromise: cần điều tra request, side effect và thu hồi rộng hơn theo phạm vi ảnh hưởng.

## Nguyên tắc ghi nhớ

- Sender-constrained token gắn access token với khóa/chứng thư; token vẫn cần được bảo vệ như credential.
- DPoP dùng `cnf.jkt` để bind token với public JWK; mTLS thường dùng `cnf.x5t#S256` để bind token với client certificate.
- Client authentication bằng mTLS và certificate-bound access token là hai mục đích khác nhau; phải xác minh token binding tại Resource Server.
- Private key cần được tạo, lưu, dùng, rotate, revoke và hủy theo vòng đời có owner/audit; không ghi hoặc gửi private material qua log/support.
- Mỗi device/installation nên có binding riêng để thu hồi đúng phạm vi và giảm blast radius.
- Khi DPoP key thay đổi, token cũ vẫn bind với thumbprint cũ; phải cấp token mới cho key mới theo policy.
- Khi certificate mTLS thay đổi, thumbprint có thể đổi; token cũ không tự động bind sang certificate mới.
- Mất khóa cần re-enrollment; nghi compromise cần cô lập và revoke khẩn cấp, không kéo dài overlap.
- Recovery code xác minh quyền khôi phục tài khoản chứ không khôi phục private key; tạo key mới và cấp token mới.
- Thu hồi phải cập nhật certificate/key binding, token/grant, cache và mọi Resource Server; xóa thiết bị khỏi UI chưa đủ.
- Kiểm thử cả mất khóa, key rotation, certificate renewal, multi-device, replay proof và thời gian propagation sau revoke.

## Tài liệu tham khảo

- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449.html)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705.html)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html)
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517.html)
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519.html)
