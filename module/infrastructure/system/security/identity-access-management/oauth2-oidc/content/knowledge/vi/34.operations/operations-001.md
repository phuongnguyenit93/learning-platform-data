# Quản lý client, secret và khóa ký

Trong module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**, ta phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect (OIDC) dùng cho xác thực, rồi tìm hiểu authorization code, PKCE, scope, access token, ID token, xác minh token, quản lý phiên, consent, refresh và thu hồi trong ứng dụng web, mobile và dịch vụ. Bài này tập trung vào vận hành các thành phần tin cậy lâu dài của hệ thống: client registration, credential dùng để xác thực client và khóa ký token của authorization server.

Các nguyên tắc áp dụng cho mọi ngôn ngữ, framework và nhà cung cấp. Client secret và private signing key đều là bí mật nhưng có mục đích, phạm vi ảnh hưởng và quy trình xoay vòng khác nhau. Cần quản lý chúng như hai loại tài sản riêng.

## Phân biệt client registration, client credential và signing key

OAuth/OIDC có nhiều loại định danh và khóa. Nhầm lẫn giữa chúng dễ dẫn đến cấu hình sai hoặc sự cố diện rộng.

| Thành phần | Vai trò | Có phải bí mật không? |
|---|---|---|
| `client_id` | Định danh client registration tại authorization server. | Thông thường không; có thể xuất hiện trong request và log đã kiểm soát. |
| Redirect URI | Callback đã đăng ký để nhận authorization response. | Không, nhưng phải quản lý như cấu hình bảo mật. |
| Client secret | Credential để confidential client xác thực tại token endpoint. | Có. Phải bảo vệ như mật khẩu dịch vụ. |
| Private key của client | Dùng ký assertion như `private_key_jwt` hoặc tham gia xác thực mTLS tùy thiết kế. | Có. Không phân phối cho bên không được phép. |
| Public key/certificate của client | Giúp authorization server xác minh client hoặc thiết lập mTLS. | Thường không, nhưng phải bảo đảm tính toàn vẹn và liên kết đúng client. |
| Private signing key của issuer | Ký JWT do authorization server phát hành. | Có. Nếu bị lộ, kẻ tấn công có thể tạo token giả được các bên tin khóa đó chấp nhận. |
| Public signing key trong JWKS | Cho resource server và OIDC client xác minh chữ ký. | Không; công bố qua JWKS theo chính sách của issuer. |

Client credential chứng minh client đang gọi token endpoint hoặc endpoint quản trị. Signing key của issuer chứng minh token được phát hành bởi issuer. Một client secret bị lộ không tự động cho phép ký token giả; một signing key bị lộ có thể ảnh hưởng mọi resource server đang tin khóa đó.

## Xác định loại client trước khi cấp credential

Client được phân loại theo khả năng giữ bí mật credential:

- **Public client:** chạy trong môi trường người dùng có thể xem hoặc trích xuất mã, chẳng hạn SPA và native app. Không nhúng client secret vào JavaScript bundle, mobile package hoặc file cấu hình phân phối đến thiết bị. Với luồng tương tác, dùng Authorization Code với PKCE `S256`.
- **Confidential client:** chạy trong backend hoặc workload có thể bảo vệ credential. Có thể xác thực bằng client secret, private key hoặc chứng thư theo khả năng của authorization server.

Không gọi một ứng dụng là confidential chỉ vì nó có một chuỗi mang tên `client_secret`. Nếu người dùng có thể lấy chuỗi đó từ ứng dụng, nó không còn là bí mật. Với SPA cần tránh đưa token vào browser, có thể cân nhắc Backend for Frontend (BFF), trong đó backend thực hiện OAuth flow và giữ token.

## Quản lý client registration

Client registration là bản ghi chính sách tại authorization server. Nó thường xác định client ID, loại client, redirect URI, grant type, response type, phương thức xác thực token endpoint, scope hoặc resource được phép và thông tin quản trị.

### Lập danh mục client

Mỗi registration cần có chủ sở hữu kỹ thuật và mục đích nghiệp vụ. Danh mục vận hành nên ghi nhận tối thiểu:

| Thuộc tính | Nội dung cần quản lý |
|---|---|
| Client ID và tên hiển thị | Định danh chính xác và mô tả ứng dụng sử dụng client. |
| Owner | Nhóm chịu trách nhiệm, kênh liên hệ và người phê duyệt thay đổi. |
| Môi trường | Development, staging hoặc production; không dùng lẫn credential giữa các môi trường. |
| Loại client | Public hoặc confidential, cùng lý do phân loại. |
| Grant/response type | Chỉ các luồng thực sự cần, ví dụ authorization code hoặc client credentials. |
| Redirect URI | Danh sách callback cụ thể, đã được xác minh và không có open redirect. |
| Client authentication method | `none`, client secret, `private_key_jwt`, mTLS hoặc phương thức được hỗ trợ. |
| Scope/resource | Quyền và API đích tối thiểu mà client cần. |
| Credential reference/version | Tham chiếu đến secret manager hoặc key store; không ghi secret thô. |
| Trạng thái và ngày rà soát | Active, suspended, disabled; ngày hết hạn hoặc lần kiểm tra gần nhất. |

Không dùng một registration production cho nhiều ứng dụng không liên quan chỉ để giảm số lượng client. Khi một ứng dụng bị xâm nhập hoặc ngừng hoạt động, cần có khả năng thu hồi riêng mà không làm gián đoạn thành phần khác.

### Đăng ký và thay đổi có kiểm soát

Quy trình tạo hoặc thay đổi client nên gồm:

1. Xác định owner, mục đích, loại client và resource cần truy cập.
2. Chọn grant type, scope, audience/resource và phương thức xác thực tối thiểu.
3. Đăng ký redirect URI chính xác; không dùng wildcard rộng hoặc open redirect.
4. Cấu hình PKCE cho public client và các biện pháp xác thực client phù hợp cho confidential client.
5. Tạo credential qua quy trình bảo mật nếu client cần credential.
6. Kiểm thử authorization, token exchange, audience, scope và logout trên môi trường không production.
7. Ghi audit người yêu cầu, người phê duyệt, thời điểm và thay đổi metadata.
8. Chỉ kích hoạt sau khi owner xác nhận tích hợp hoạt động và có kế hoạch rotation/offboarding.

Các thay đổi nhạy cảm như redirect URI, issuer, grant type, scope, token endpoint authentication method và public key của client cần được phê duyệt. Không cho phép ứng dụng tự mở rộng quyền bằng cách gửi thêm scope hoặc redirect URI ngoài registration.

## Tạo và bảo vệ client credential

### Chọn phương thức xác thực client

Phương thức phù hợp phụ thuộc loại client, authorization server và năng lực vận hành:

| Phương thức | Cách hoạt động | Lưu ý vận hành |
|---|---|---|
| `none` | Public client không dùng client secret tại token endpoint. | Kết hợp PKCE cho Authorization Code; không nhúng secret giả. |
| `client_secret_basic` | Client gửi secret qua HTTP Basic trong request TLS. | Không ghi header vào log; secret phải có entropy và rotation. |
| `client_secret_post` | Client gửi secret trong body token request. | Chỉ dùng khi được hỗ trợ và cần thiết; tránh log body. |
| `private_key_jwt` | Client ký client assertion bằng private key; server xác minh bằng public key đã đăng ký. | Bảo vệ private key, kiểm tra thời hạn assertion, audience, `jti` và chống replay theo cấu hình. |
| Mutual TLS | Client chứng minh possession của private key qua TLS certificate. | Theo dõi certificate chain, expiry, revocation và binding giữa certificate với client. |

Với confidential client, ưu tiên phương thức có khả năng quản lý khóa tốt và được authorization server hỗ trợ. Không chuyển sang một phương thức chỉ vì nó mới hơn nếu hệ thống chưa thể vận hành khóa, chứng thư và thu hồi đúng cách.

### Sinh và lưu secret

Client secret phải được sinh bằng bộ sinh số ngẫu nhiên mật mã, có entropy phù hợp với thuật toán xác thực và chính sách của nhà cung cấp. Không tự tạo secret từ tên ứng dụng, tenant ID, timestamp hoặc chuỗi dễ đoán.

Lưu secret trong secret manager hoặc kho bí mật tương đương. Chỉ lưu tham chiếu và metadata trong cấu hình ứng dụng. Hạn chế quyền đọc theo workload identity, client registration và môi trường. Quản trị viên không cần xem secret thô sau khi đã cấp; giao diện quản trị có thể chỉ cho xem một lần lúc tạo hoặc rotation.

Không đặt credential trong:

- Source code, repository, frontend bundle, mobile package hoặc image container.
- File cấu hình được commit, artifact build hoặc biến môi trường được in ra log.
- URL, query string, redirect URI, analytics, crash report hoặc ticket hỗ trợ.
- Bản ghi cấu hình tenant dưới dạng plaintext.

Nếu credential bị đưa nhầm vào repository hoặc log, coi như đã lộ. Xóa khỏi vị trí đó không làm bản sao lịch sử biến mất; cần thu hồi/rotation và rà soát phạm vi truy cập.

### Quyền truy cập và sử dụng credential

Ứng dụng chỉ nên lấy credential khi cần gọi authorization server. Cấp quyền đọc theo nguyên tắc tối thiểu; tách quyền đọc secret khỏi quyền quản trị registration nếu có thể. Với nhiều tenant, namespace secret theo tenant và client, đồng thời kiểm tra tenant context phía server trước khi lấy secret.

Không cache secret vô thời hạn trong tiến trình. Nếu cần cache để giảm độ trễ, đặt thời hạn, xử lý invalidation sau rotation và tránh chia sẻ biến mutable giữa các request hoặc tenant. Không ghi giá trị secret khi debug; log chỉ nên ghi client ID, version reference, kết quả xác thực và correlation ID.

## Xoay vòng client secret và khóa của client

Rotation cần được lên lịch trước khi credential hết hạn và có quy trình khẩn cấp khi credential bị lộ. Quy trình thông thường:

1. Owner xác nhận client còn hoạt động và xác định workload đang dùng credential.
2. Tạo secret/key mới và lưu trong secret manager với version riêng.
3. Cập nhật authorization server để chấp nhận credential mới; nếu hỗ trợ overlap, đặt thời hạn ngắn và ghi rõ thời điểm kết thúc.
4. Chuyển workload sang version mới theo từng đợt, xác minh token endpoint trả kết quả đúng.
5. Theo dõi lỗi xác thực client, xác nhận không còn request dùng credential cũ.
6. Thu hồi credential cũ, xóa quyền truy cập và cập nhật inventory/audit.

Không phải authorization server nào cũng hỗ trợ hai client secret cùng lúc. Nếu không có overlap, cần kế hoạch chuyển đổi phù hợp với khả năng hệ thống, tránh tự giả định rằng cả hai credential đều hợp lệ.

Với `private_key_jwt`, có thể đăng ký public key mới trước, chuyển client ký bằng private key mới rồi gỡ public key cũ sau khi xác nhận không còn assertion được ký bằng khóa cũ. Với mTLS, cập nhật trust/certificate theo cơ chế rollover của server và theo dõi hạn chứng thư.

Rotation client credential chỉ thay đổi cách client xác thực ở các request tương lai. Nó không tự động vô hiệu hóa access token đã phát hành, refresh token, grant hoặc phiên người dùng. Nếu credential bị lộ, phải đánh giá riêng token và hoạt động được tạo trong khoảng thời gian bị ảnh hưởng.

## Quản lý khóa ký token của issuer

Authorization server có thể ký JWT access token và ID token bằng khóa bất đối xứng. Private signing key được giữ tại issuer; public key tương ứng được công bố qua JWKS để các client/resource server xác minh chữ ký.

### Bảo vệ private signing key

- Giữ private key trong KMS, HSM hoặc hệ thống quản lý khóa có kiểm soát truy cập và audit.
- Giới hạn workload có quyền yêu cầu ký; ứng dụng nghiệp vụ thông thường không cần đọc private key.
- Ưu tiên thao tác ký thông qua API của KMS/HSM để private key không phải xuất ra tiến trình nếu nền tảng hỗ trợ.
- Tách khóa theo issuer, môi trường và mục đích sử dụng; không dùng cùng một khóa production cho staging hoặc nhiều issuer không liên quan.
- Sao lưu hoặc phục hồi khóa theo chính sách bảo mật và khả năng của KMS/HSM; kiểm soát chặt thao tác export/restore.
- Theo dõi hoạt động ký bất thường, thay đổi quyền và các lần truy cập quản trị khóa.

Với thuật toán đối xứng như HMAC, mọi bên có secret đều có khả năng tạo chữ ký hợp lệ. Mô hình này làm tăng phạm vi tin cậy khi nhiều resource server cùng giữ secret. Với chữ ký bất đối xứng, resource server chỉ cần public key để xác minh, còn quyền ký có thể giới hạn ở issuer. Lựa chọn thuật toán phải theo tiêu chuẩn, thư viện và chính sách của hệ thống; không tự thiết kế thuật toán hoặc định dạng chữ ký.

### Quản lý metadata JWK/JWKS

JWKS là tập hợp các JWK công khai mà issuer cung cấp cho bên xác minh. Một JWK có thể có các trường như:

| Trường | Ý nghĩa vận hành |
|---|---|
| `kid` | Định danh khóa để chọn key tương ứng với header token. Nên duy nhất trong phạm vi JWKS/issuer theo chính sách. |
| `kty` | Loại khóa, ví dụ RSA hoặc EC. |
| `use` | Mục đích, thường là `sig` cho khóa xác minh chữ ký. |
| `alg` | Thuật toán liên quan nếu được công bố; verifier vẫn phải có allowlist riêng. |
| `key_ops` | Các thao tác được phép cho khóa nếu metadata sử dụng trường này. |
| `n`, `e` hoặc `crv`, `x`, `y` | Thành phần public key tùy loại khóa. |

JWKS công khai không được chứa private key hoặc secret HMAC. `kid` là dữ liệu chọn khóa, không phải bằng chứng tin cậy và không được dùng làm đường dẫn file hoặc URL. Resource server phải lấy JWKS từ issuer/metadata đáng tin cậy đã cấu hình; không tải khóa từ URL tùy ý trong header token như `jku` hoặc `x5u`.

## Rotation khóa ký có kế hoạch

Rotation định kỳ giúp giảm thời gian sử dụng một khóa và kiểm tra khả năng vận hành của quy trình. Một đợt rotation thông thường cần phối hợp issuer, JWKS cache và mọi resource server xác minh token.

```mermaid
flowchart TD
    A[Khóa cũ đang ký token] --> B[Tạo khóa mới trong KMS/HSM]
    B --> C[Công bố public key mới trong JWKS]
    C --> D[Chờ các verifier nhận JWKS mới]
    D --> E[Issuer chuyển sang ký bằng khóa mới]
    E --> F[Giữ public key cũ trong JWKS trong giai đoạn chuyển tiếp]
    F --> G[Token ký bằng khóa cũ hết hạn và cache được cập nhật]
    G --> H[Gỡ public key cũ khỏi JWKS]
```

Quy trình cần xác định:

1. Tạo khóa mới và xác nhận public key/JWK đúng cặp với private key trong KMS/HSM.
2. Gán `kid` mới, kiểm tra metadata `kty`, `use`, `alg` và key operations.
3. Công bố public key mới trong JWKS trước khi bắt đầu phát token ký bằng khóa đó.
4. Chờ hoặc xác minh các verifier có thể tải JWKS mới; tính đến cache TTL và thời gian cập nhật.
5. Chuyển issuer sang ký bằng khóa mới; theo dõi lỗi xác minh và unknown `kid`.
6. Giữ public key cũ đủ lâu để xác minh các token cũ còn hiệu lực, cộng khoảng sai lệch đồng hồ và thời gian cache theo chính sách.
7. Khi không còn token hợp lệ cần khóa cũ, gỡ public key cũ khỏi JWKS và thu hồi quyền ký của private key cũ.
8. Lưu metadata rotation, thời điểm, người phê duyệt và kết quả kiểm tra; không lưu private key trong báo cáo.

Không gỡ public key cũ ngay khi issuer bắt đầu ký bằng khóa mới, nếu vẫn còn token hợp lệ được ký bằng khóa cũ. Ngược lại, không giữ khóa cũ vô thời hạn vì điều đó làm tăng thời gian một khóa có thể được tin cậy.

Verifier cần cache JWKS có giới hạn, làm mới khi gặp `kid` chưa biết theo chính sách chống abuse và tránh gọi JWKS liên tục theo từng request. Nhiều request cùng lúc gặp unknown `kid` nên được gộp refresh; giới hạn tần suất để tránh token với `kid` ngẫu nhiên gây bão request.

## Xử lý khi private signing key bị lộ

Lộ private signing key là sự cố nghiêm trọng hơn lộ một client secret. Kẻ tấn công có thể tạo JWT giả với chữ ký mà verifier tin khóa công khai tương ứng có thể chấp nhận. Cần xử lý như sự cố phạm vi issuer/resource server:

1. Kích hoạt quy trình incident response và xác định issuer, `kid`, thuật toán, thời điểm phát hiện cùng phạm vi workload có quyền ký.
2. Ngừng sử dụng private key bị ảnh hưởng và thu hồi quyền ký trong KMS/HSM; bảo toàn bằng chứng theo quy trình điều tra.
3. Tạo khóa mới trong môi trường tin cậy, công bố public key mới và chuyển issuer sang khóa mới theo quy trình khẩn cấp.
4. Loại public key bị xâm phạm khỏi vùng tin cậy của verifier theo kế hoạch khẩn cấp; xác định JWKS cache, cache cục bộ và cấu hình pinning có thể tiếp tục giữ khóa cũ.
5. Đánh giá token giả có thể đã được phát hành; tăng giám sát, rà soát hoạt động API và xác định resource server đã chấp nhận token nào.
6. Vô hiệu hóa token/phiên/grant bị ảnh hưởng bằng cơ chế trạng thái, denylist, introspection hoặc biện pháp tương đương; không giả định đổi khóa tự động thu hồi mọi token.
7. Thông báo cho các nhóm vận hành và chủ sở hữu API theo quy trình; xác nhận mọi verifier đã nhận chính sách khóa mới.
8. Rà soát nguyên nhân lộ khóa, quyền truy cập KMS/HSM, log quản trị và quy trình triển khai trước khi kết thúc sự cố.

Nếu gỡ khóa cũ ngay, các JWT hợp lệ được ký trước đó cũng có thể bị từ chối. Trong sự cố xâm phạm khóa, đây có thể là lựa chọn cần thiết; cần phối hợp với resource server và chuẩn bị xác thực lại hoặc cấp token mới. Không giữ khóa đã bị xâm phạm chỉ để tránh gián đoạn nếu điều đó cho phép tiếp tục chấp nhận token giả.

## Theo dõi và kiểm tra định kỳ

Vận hành cần phát hiện credential sắp hết hạn, registration không còn owner, thay đổi bất thường và lỗi xác thực tăng đột biến.

Các tín hiệu nên theo dõi:

- Client authentication failure theo client ID, issuer và phương thức xác thực.
- Secret/certificate/key sắp hết hạn hoặc đã quá hạn.
- Lần đọc secret hoặc yêu cầu ký bất thường theo workload, tenant, thời gian và vị trí.
- Thay đổi client registration, redirect URI, grant, scope, JWKS và signing key.
- Tỷ lệ unknown `kid`, lỗi tải JWKS, lỗi chữ ký và lỗi audience.
- Token được ký bằng `kid` cũ sau thời điểm dự kiến chuyển khóa.
- Client không hoạt động trong thời gian dài hoặc không còn owner.

Rà soát định kỳ cần xác nhận client còn mục đích, scope/resource còn cần, redirect URI còn sử dụng, credential có owner, khóa có trạng thái rõ và quyền truy cập secret vẫn tối thiểu. Xóa hoặc disable registration cũ theo quy trình có thông báo, kiểm tra phụ thuộc và khả năng rollback phù hợp.

Log vận hành không được chứa client secret, private key, access token, refresh token hoặc client assertion nguyên vẹn. Ghi client ID, credential version/reference, `kid`, issuer, correlation ID, kết quả và mã lỗi đã chuẩn hóa để hỗ trợ điều tra.

## Phân biệt hai kịch bản sự cố

| Sự cố | Khả năng của kẻ tấn công | Ưu tiên xử lý |
|---|---|---|
| Client secret bị lộ | Có thể xác thực như client đó và xin token theo grant/quyền client được phép. Không mặc nhiên ký được JWT của issuer. | Thu hồi/rotation secret, kiểm tra token/grant được cấp, giảm scope nếu cần, rà soát request và bảo vệ workload. |
| Client private key bị lộ | Có thể giả mạo client assertion hoặc xác thực theo phương thức khóa tương ứng. | Thu hồi public key/certificate khỏi registration, phát hành key mới, kiểm tra assertion/token và audit. |
| Issuer private signing key bị lộ | Có thể ký token giả cho issuer/khóa bị ảnh hưởng. | Dừng ký bằng khóa, rotation khẩn cấp, cập nhật JWKS/verifier, rà soát token và hoạt động đã được chấp nhận. |
| Public JWKS bị sửa hoặc bị thay nguồn | Verifier có thể nhận khóa không đáng tin nếu issuer/metadata hoặc kênh phân phối bị chiếm. | Bảo vệ domain/metadata/TLS, xác minh issuer, khôi phục JWKS tin cậy và kiểm tra cache. |

Khi client secret bị lộ, việc thay secret không tự thu hồi access token đã cấp. Khi signing key bị lộ, việc phát hành khóa mới không tự khiến mọi verifier bỏ khóa cũ ngay lập tức. Trong cả hai trường hợp, cần kiểm tra cách token được xác minh và trạng thái được phân phối đến resource server.

## Ví dụ runbook rotation định kỳ

Giả sử một confidential backend client dùng client secret và authorization server phát JWT access token bằng khóa bất đối xứng. Nhóm vận hành có thể lập lịch theo hai runbook riêng:

**Client secret:** owner xác nhận workload → tạo version mới trong secret manager → cập nhật registration → triển khai workload dùng version mới → kiểm tra token request → thu hồi version cũ → cập nhật inventory và audit.

**Signing key issuer:** tạo key mới trong KMS/HSM → kiểm tra public JWK → publish JWKS có cả key mới và key cũ → chờ verifier refresh → chuyển issuer sang `kid` mới → theo dõi lỗi xác minh → chờ token cũ hết hạn và cache cập nhật → gỡ public key cũ → thu hồi quyền ký của key cũ.

Hai runbook có thể diễn ra cùng thời kỳ nhưng không nên gộp thành một thao tác. Chúng tác động đến các bên khác nhau và cần tiêu chí hoàn tất khác nhau.

## Checklist vận hành

- [ ] Có inventory client registration, owner, môi trường, grant, redirect URI, scope và resource.
- [ ] Phân loại public/confidential client dựa trên khả năng giữ bí mật thực tế.
- [ ] Không nhúng secret trong SPA hoặc native app.
- [ ] Client credential được sinh an toàn và lưu trong secret manager/KMS/HSM.
- [ ] Quyền đọc secret và quyền ký được giới hạn theo workload identity.
- [ ] Mỗi credential có version, owner, ngày rà soát, rotation và revoke procedure.
- [ ] Client registration chỉ cho phép grant, redirect URI và scope cần thiết.
- [ ] Private signing key tách theo issuer/môi trường/mục đích và được bảo vệ trong KMS/HSM.
- [ ] JWKS chỉ công bố public key; `kid` và metadata được quản lý có kiểm soát.
- [ ] Verifier lấy JWKS từ issuer tin cậy, cache có giới hạn và xử lý unknown `kid` chống abuse.
- [ ] Rotation khóa có giai đoạn publish, chuyển ký, overlap và gỡ khóa cũ theo TTL/token lifetime.
- [ ] Có runbook khẩn cấp cho client secret, client private key và issuer signing key bị lộ.
- [ ] Theo dõi expiry, lỗi xác thực client, lỗi chữ ký, thay đổi registration và truy cập KMS/HSM.
- [ ] Log không chứa secret, private key, token hoặc assertion nguyên vẹn.
- [ ] Rà soát client không còn owner và xóa registration cũ theo quy trình.

Quản lý client, credential và signing key là công việc vận hành liên tục. Registration phải có owner và quyền tối thiểu; credential cần được lưu, xoay và thu hồi an toàn; signing key cần được bảo vệ và luân chuyển đồng bộ với JWKS cùng các verifier. Tách riêng các vòng đời này giúp giới hạn phạm vi sự cố và duy trì khả năng xác minh token ổn định.
