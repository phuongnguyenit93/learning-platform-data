# Chiếm JWKS, discovery hoặc cấu hình issuer

## Mục tiêu bài học

Sau bài học, người học có thể mô tả chuỗi tin cậy giữa issuer, OpenID Provider (OP), Discovery metadata, JWKS và bộ xác minh token; nhận diện các cách kẻ tấn công có thể chiếm hoặc thay đổi những thành phần này; đánh giá tác động đến xác minh ID token và access token; thiết kế kiểm soát cấu hình issuer, tải metadata/JWKS, chọn khóa và cache; đồng thời xây dựng quy trình ứng phó khi nghi ngờ issuer hoặc signing key bị xâm phạm.

Bài học thuộc module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**. Module giúp phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect (OIDC) dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token và ID token, xác minh token, quản lý phiên, consent, refresh và thu hồi, phòng vệ trước tấn công, áp dụng cho ứng dụng web, mobile và dịch vụ. Nội dung áp dụng ở mức giao thức và kiến trúc bảo mật chung; bỏ qua nội dung chỉ riêng Java, Spring hoặc Spring Security.

## Chuỗi tin cậy khi xác minh token

Khi nhận JWT, resource server hoặc OIDC client không thể chỉ đọc payload rồi tin các claim. Nó phải xác minh chữ ký bằng khóa phù hợp, sau đó kiểm tra issuer, audience, thời hạn, loại token và các điều kiện của profile đang sử dụng.

Trong OIDC, chuỗi tin cậy thường đi theo hướng:

1. Ứng dụng được cấu hình một issuer cụ thể mà tổ chức tin cậy.
2. Ứng dụng lấy Discovery metadata của issuer qua HTTPS.
3. Metadata công bố các endpoint, trong đó có `jwks_uri` để lấy bộ khóa công khai.
4. Ứng dụng tải JWKS từ `jwks_uri` đã được chấp nhận và dùng khóa phù hợp để xác minh JWT.
5. Ứng dụng kiểm tra claim `iss` trong token khớp chính xác issuer đã cấu hình, đồng thời kiểm tra `aud`, `exp`, `nbf`, `iat` khi phù hợp và các claim bắt buộc khác.

```mermaid
flowchart TD
    A[Issuer được cấu hình và tin cậy] --> B[Discovery metadata qua HTTPS]
    B --> C[Kiểm tra issuer và endpoint metadata]
    C --> D[jwks_uri được chấp nhận]
    D --> E[Tải JWKS và quản lý cache]
    E --> F[Chọn public key phù hợp]
    F --> G[Xác minh chữ ký JWT]
    G --> H[Kiểm tra iss, aud, exp và profile]
    H --> I[Chấp nhận token]
```

Mỗi mắt xích đều có thể trở thành điểm tấn công. Nếu cấu hình issuer bị thay đổi, Discovery bị giả mạo, `jwks_uri` bị chuyển hướng đến nguồn khóa do kẻ tấn công kiểm soát hoặc kho khóa công khai bị thay thế, bộ xác minh có thể chấp nhận chữ ký do kẻ tấn công tạo. Khi đó, kẻ tấn công có thể giả mạo danh tính hoặc quyền trong phạm vi resource server tin vào issuer/key bị xâm phạm.

JWKS thường chứa public key, không phải private signing key. Việc đọc được JWKS công khai không phải là sự cố bí mật. Rủi ro nghiêm trọng nằm ở việc thay đổi JWKS, điều khiển nguồn tải JWKS, chiếm private signing key hoặc khiến verifier tin một khóa không thuộc issuer dự kiến.

## Các tài sản và ranh giới tin cậy cần bảo vệ

| Tài sản | Vì sao quan trọng | Hậu quả nếu bị chiếm hoặc thay đổi |
|---|---|---|
| Cấu hình issuer | Xác định OP nào được phép phát hành token cho ứng dụng. | Verifier có thể tin nhầm một issuer do kẻ tấn công kiểm soát. |
| Discovery metadata | Công bố issuer, endpoint và `jwks_uri`. | Client có thể tải khóa hoặc gửi request đến endpoint giả. |
| JWKS endpoint và nội dung JWKS | Cung cấp public key để xác minh chữ ký. | Khóa giả có thể được dùng để xác minh token giả. |
| Private signing key của OP | Dùng để ký ID token hoặc access token dạng JWT. | Kẻ tấn công có thể ký token giả mạo có vẻ hợp lệ. |
| DNS, TLS và chứng thư tên miền | Bảo vệ việc client kết nối đúng host. | Traffic có thể bị chuyển hướng hoặc bị giả mạo nếu trust chain bị phá. |
| DNS/CDN/object storage/reverse proxy | Có thể phục vụ metadata và JWKS. | Nội dung công bố có thể bị thay đổi hoặc phục vụ không nhất quán. |
| Pipeline triển khai và secret/config store | Đưa issuer, endpoint và key configuration vào môi trường chạy. | Cấu hình độc hại có thể được phát hành hợp lệ qua pipeline bị chiếm. |
| JWKS cache và key rotation state | Quyết định verifier đang tin những khóa nào. | Khóa cũ/giả có thể tiếp tục được tin hoặc khóa hợp lệ bị loại quá sớm. |

Ranh giới tin cậy không chỉ nằm ở OP. Tên miền, tài khoản DNS, nhà cung cấp cloud, CDN, kho lưu trữ, CI/CD, secret manager và quyền quản trị cấu hình đều có thể ảnh hưởng đến việc verifier tin ai.

## Các kịch bản chiếm Discovery và JWKS

### Chiếm tài khoản hoặc hạ tầng phát hành metadata

Kẻ tấn công chiếm tài khoản quản trị DNS, cloud storage, CDN, web server hoặc pipeline triển khai đang phục vụ `/.well-known/openid-configuration` hay JWKS. Chúng thay metadata để trỏ `jwks_uri` sang host khác hoặc thay nội dung JWKS bằng public key do chúng kiểm soát.

Nếu verifier tự động chấp nhận metadata mới mà không ràng buộc issuer và nguồn endpoint, token được ký bằng private key của kẻ tấn công có thể vượt qua bước xác minh chữ ký.

### Chiếm issuer domain hoặc DNS

Nếu tên miền issuer bị chiếm, DNS bị thay đổi hoặc TLS termination bị kiểm soát, client có thể tải metadata/JWKS từ hạ tầng giả. Việc HTTPS vẫn có chứng thư hợp lệ cho host bị chiếm không làm cho issuer giả trở thành issuer hợp lệ; gốc tin cậy phải là issuer đã được cấu hình và xác minh ngoài băng.

### Thay đổi cấu hình issuer trong ứng dụng

Kẻ tấn công có thể sửa biến môi trường, file cấu hình, database tenant, remote configuration hoặc tham số khởi động để đổi issuer. Nếu ứng dụng cho phép người dùng gửi URL issuer tùy ý rồi tự Discovery, nó có thể bị dụ tin một OP do kẻ tấn công vận hành.

### SSRF qua Discovery hoặc `jwks_uri`

Nếu backend lấy issuer hoặc `jwks_uri` trực tiếp từ input không tin cậy, attacker có thể khiến server gửi request đến địa chỉ nội bộ, metadata service của cloud hoặc host ngoài dự kiến. Đây là nguy cơ Server-Side Request Forgery (SSRF), kể cả khi mục đích ban đầu chỉ là tải public key.

### Lạm dụng JWT header để điều khiển nguồn khóa

JWT header có thể chứa các trường như `kid`; một số hệ sinh thái còn có `jku` hoặc `x5u`. `kid` chỉ là gợi ý chọn key trong JWKS đã tin cậy, không phải URL tải khóa. Nếu verifier lấy `jku`/`x5u` từ token rồi tải về mà không có chính sách cho phép rõ ràng, attacker có thể điều khiển nguồn public key hoặc tạo SSRF.

### JWKS cache poisoning hoặc key confusion

Verifier có thể chọn sai key do `kid` trùng, key set có nhiều khóa mơ hồ, cache bị đầu độc hoặc thuật toán không được giới hạn. Nếu verifier chỉ tìm `kid` rồi thử mọi key/algorithm, có thể xuất hiện lỗi key confusion hoặc algorithm confusion.

### Chiếm private signing key

Private key có thể bị lấy từ HSM/KMS, file system, backup, container image, pipeline hoặc tài khoản vận hành. Kẻ tấn công có thể ký JWT giả mà không cần thay đổi JWKS. Khi verifier vẫn tin public key tương ứng, token giả sẽ vượt qua xác minh chữ ký.

## Tác động đến OAuth 2.0 và OIDC

Khi chuỗi issuer/Discovery/JWKS bị xâm phạm, tác động phụ thuộc loại token và các API tin vào nó:

- **Giả mạo xác thực:** ID token giả có thể khiến OIDC client tạo phiên cho chủ thể không có thật hoặc gán sai danh tính.
- **Giả mạo quyền API:** access token JWT giả có thể chứa scope, role, tenant hoặc audience do attacker lựa chọn.
- **Chiếm tài khoản:** attacker có thể mạo danh người dùng hoặc dịch vụ để truy cập dữ liệu và chức năng.
- **Vượt ranh giới tenant:** token giả có thể khai báo tenant/subject khác nếu API chỉ dựa vào claim mà không kiểm tra policy.
- **Gián đoạn dịch vụ:** JWKS endpoint bị chặn hoặc metadata lỗi có thể làm xác minh token thất bại trên diện rộng.
- **Rò rỉ dữ liệu:** token giả được chấp nhận có thể mở đường truy cập API và dữ liệu nhạy cảm.
- **Mất khả năng thu hồi tức thì:** token giả đã được phát hành hoặc được cache có thể tiếp tục được chấp nhận cho đến khi verifier nhận biết sự cố hoặc token hết hạn.

Chỉ thay JWKS không bảo đảm mọi verifier lập tức ngừng tin khóa bị xâm phạm. Một số verifier cache key, một số dùng cấu hình tĩnh, và một số không tải lại JWKS thường xuyên. Phải có kế hoạch điều phối key rotation, cache invalidation và phản ứng tại từng resource server/client.

## Kiểm soát cấu hình issuer

Issuer là trust anchor của cấu hình xác minh. Ứng dụng nên:

- Cấu hình issuer bằng danh sách/giá trị tin cậy do quản trị hệ thống kiểm soát.
- Không cho request, header, query parameter, token claim hoặc người dùng cuối thay đổi issuer đang được tin.
- Với multi-tenant, ánh xạ tenant sang issuer bằng registry đã được kiểm soát; không Discovery tùy ý từ URL tenant gửi lên.
- So sánh claim `iss` với issuer đã cấu hình theo phép so sánh chính xác, không chỉ so khớp hostname hoặc prefix.
- Tách issuer và cấu hình theo môi trường development, staging, production.
- Bảo vệ config store, pipeline, quyền triển khai và audit thay đổi.
- Khi thay issuer, yêu cầu quy trình phê duyệt và triển khai có kiểm soát; không tự động tin issuer mới chỉ vì một redirect hoặc metadata response chỉ định nó.

Ví dụ cấu hình tin cậy:

```yaml
trusted_issuers:
  - issuer: https://identity.example.com/tenant-a
    client_id: employee-portal
    allowed_jwks_hosts:
      - identity.example.com
```

Đây là cấu trúc minh họa. Một số OP hợp lệ có thể đặt `jwks_uri` trên host chuyên dụng khác với issuer host. Nếu cần host khác, hãy thêm chính xác host đó vào trust policy sau khi xác minh với tài liệu và quản trị viên OP; không áp đặt quy tắc cùng host một cách mù quáng.

## Kiểm soát Discovery metadata và `jwks_uri`

Khi lấy metadata:

1. Chỉ bắt đầu từ issuer đã được tin cậy.
2. Xây dựng Discovery URL theo quy tắc OIDC Discovery; không lấy URL tùy ý từ JWT hoặc request.
3. Kết nối HTTPS, xác minh hostname, certificate chain và thời hạn chứng thư.
4. Kiểm tra trường `issuer` trong metadata khớp chính xác issuer đã cấu hình.
5. Kiểm tra endpoint theo policy: scheme, host, port và đường dẫn được phép.
6. Hạn chế redirect; không theo redirect đến host không được phép.
7. Giới hạn DNS/IP outbound và chặn truy cập mạng nội bộ/metadata service để giảm SSRF.
8. Giới hạn timeout, kích thước response, số redirect và tần suất tải metadata/JWKS.
9. Kiểm tra JSON/schema cần thiết và xử lý lỗi theo hướng fail closed.

Không yêu cầu mọi endpoint phải cùng hostname với issuer nếu profile/provider hợp lệ quy định khác. Thay vào đó, dùng allowlist endpoint/host được xác minh và quản lý rõ ràng. Điều quan trọng là endpoint không được quyết định bởi dữ liệu không tin cậy và phải nằm trong trust policy của issuer.

Metadata Discovery thường được bảo vệ bằng HTTPS và kiểm tra issuer; không nên giả định metadata JSON luôn có chữ ký số độc lập. Nếu tổ chức dùng signed metadata hoặc trust framework bổ sung, phải xác minh theo profile đó, nhưng vẫn giữ kiểm tra issuer và nguồn tải.

## Không để JWT quyết định nơi tải khóa

Verifier nên lấy JWKS URI từ Discovery metadata của issuer tin cậy hoặc từ cấu hình tĩnh được quản trị. JWT header/payload là dữ liệu chưa đáng tin cho đến khi chữ ký và các claim được xác minh.

Các nguyên tắc:

- Dùng `kid` như selector trong JWKS đã tin cậy; không coi nó là URL hay tên file tùy ý.
- Không tải `jku` hoặc `x5u` từ token trừ khi profile được thiết kế rõ, nguồn được allowlist và có kiểm soát SSRF chặt chẽ.
- Không dùng `iss` trong token chưa xác minh để tự động Discovery issuer mới.
- Không cho token quyết định thuật toán bằng `alg` mà không có allowlist do ứng dụng cấu hình.
- Không tự động thử mọi key/algorithm khi không tìm thấy key phù hợp.
- Không chấp nhận `alg=none` cho token cần xác minh chữ ký.

Token header chỉ có thể giúp chọn một khóa trong tập khóa đã được xác định bởi trust configuration. Sau khi chọn key, verifier vẫn phải xác minh chữ ký và các claim bảo mật.

## Chọn khóa trong JWKS an toàn

JWKS có thể chứa nhiều public key để hỗ trợ nhiều thuật toán, nhiều client hoặc quá trình rotation. Verifier cần chọn khóa phù hợp với token và profile:

- Tìm key theo `kid` nếu token có `kid`; `kid` phải được xử lý như giá trị không tin cậy.
- Kiểm tra `kty`, `crv` hoặc tham số key tương ứng với thuật toán được cho phép.
- Kiểm tra `use` nếu có, thường phải phù hợp với mục đích ký (`sig`).
- Kiểm tra `key_ops` nếu có, phải cho phép verify.
- Kiểm tra thuật toán ký trong allowlist của ứng dụng và tương thích với key.
- Nếu có nhiều key phù hợp hoặc `kid` mơ hồ, từ chối thay vì chọn ngẫu nhiên.
- Không dùng public key mã hóa (`enc`) để xác minh chữ ký (`sig`).

Không suy ra rằng `kid` là duy nhất trên toàn hệ thống; nó chỉ có ý nghĩa trong phạm vi issuer/JWKS. Cache key nên được định danh bằng issuer cộng `kid`, không phải `kid` đơn lẻ.

## Cache JWKS và xử lý key rotation

JWKS thường được cache để giảm tải và tăng khả năng phục vụ. Tuy nhiên, cache quá lâu có thể giữ khóa đã bị thu hồi; cache quá ngắn có thể làm tăng tải hoặc gây gián đoạn khi OP tạm thời không sẵn sàng.

Thiết kế cache nên:

- Tôn trọng HTTP cache headers của JWKS endpoint theo chính sách hợp lý.
- Gắn cache với issuer và JWKS URI đã tin cậy.
- Dùng thời gian cache có giới hạn; không giữ khóa vô thời hạn.
- Khi gặp `kid` chưa biết, có thể thực hiện một lần refresh JWKS có kiểm soát rồi thử lại xác minh; giới hạn tần suất để tránh attacker gây tải bằng vô số `kid` giả.
- Nếu sau refresh vẫn không có key phù hợp, từ chối token.
- Khi refresh JWKS thất bại, không tải khóa từ nguồn thay thế không tin cậy và không bỏ qua xác minh chữ ký.
- Có cơ chế invalidation khẩn cấp khi issuer thông báo key compromise.

Quy trình rotation bình thường thường công bố public key mới trước khi bắt đầu ký bằng private key tương ứng, cho verifier thời gian tải key. Trong giai đoạn chuyển tiếp, JWKS có thể chứa cả key cũ và mới. Sau khi token ký bằng key cũ hết hạn và không còn cần xác minh, OP có thể loại key cũ theo chính sách.

Nếu private key bị xâm phạm, không xử lý như rotation định kỳ. Cần thu hồi key bị ảnh hưởng, phát hành key mới, loại key cũ khỏi JWKS theo kế hoạch khẩn cấp, làm mới cache verifier và đánh giá token đã phát hành bằng key bị lộ.

## Phân biệt rotation bình thường và key compromise

| Tình huống | Rotation bình thường | Key compromise |
|---|---|---|
| Nguyên nhân | Lịch thay khóa hoặc vận hành định kỳ. | Private key bị đánh cắp, truy cập trái phép hoặc không còn kiểm soát được. |
| Công bố key mới | Thường công bố trước khi dùng để ký. | Cần thay khóa khẩn cấp và điều phối verifier. |
| Key cũ | Có thể giữ tạm để xác minh token cũ còn hạn. | Cần ngừng tin theo đánh giá rủi ro; giữ key có thể cho phép token giả tiếp tục hợp lệ. |
| Token đã ký bằng key cũ | Có thể tiếp tục hợp lệ đến hết hạn theo policy. | Cần đánh giá token giả đã phát hành và có thể yêu cầu reauthentication/revocation. |
| Cache | Theo cache policy bình thường. | Cần invalidation/refresh khẩn cấp ở mọi verifier. |
| Truyền thông | Change notice theo quy trình vận hành. | Incident response, cảnh báo bảo mật và phối hợp các bên phụ thuộc. |

Không xóa key cũ quá sớm trong rotation bình thường nếu còn token hợp lệ cần xác minh; cũng không giữ key bị compromise chỉ vì token cũ chưa hết hạn. Quyết định phải dựa trên mức độ lộ khóa, loại token, TTL, khả năng thu hồi và phạm vi hệ thống tin cậy.

## Kiểm soát SSRF và egress

Nếu hệ thống nhận issuer/metadata URL từ tenant hoặc cấu hình động, cần ngăn backend tải URL nguy hiểm:

- Chỉ cho phép issuer thuộc registry đã phê duyệt.
- Chặn loopback, link-local, private IP, địa chỉ metadata cloud và các dải mạng nội bộ khi không có ngoại lệ được phê duyệt.
- Kiểm tra DNS resolution và địa chỉ đích sau mỗi lần resolve; phòng DNS rebinding.
- Không theo redirect ra ngoài allowlist.
- Chỉ cho phép scheme HTTPS trong môi trường production.
- Giới hạn port, timeout, response size và số lần redirect.
- Dùng egress proxy/firewall để giới hạn host mà service có thể truy cập.
- Không cho phép `jwks_uri` từ token header hoặc request user tự điều khiển.

Kiểm tra chuỗi URL bằng regex đơn giản không đủ. Cần canonicalize URI, xác minh host/port/scheme và kiểm tra IP đích ở tầng network. Nếu hỗ trợ nhiều issuer động, việc thêm issuer phải đi qua quy trình xác minh và phê duyệt, không phải chỉ nhập một URL.

## Phân tách ID token và access token

Một issuer có thể ký cả ID token và access token JWT, nhưng hai loại token có mục đích và profile khác nhau. Verifier cần biết token đang xử lý là loại nào và áp dụng đúng quy tắc:

- OIDC client xác minh ID token theo OIDC Core, bao gồm issuer, audience, thời hạn, nonce khi có và các điều kiện khác.
- Resource server xác minh access token theo profile access token đã thống nhất, bao gồm audience/resource và scope/permission.
- Không dùng ID token để gọi API thay access token.
- Không chấp nhận token chỉ vì chữ ký hợp lệ; cần kiểm tra loại token, `typ`/profile và claim bắt buộc để tránh token substitution.
- Dùng cấu hình/validator tách biệt khi cần để tránh một loại JWT bị chấp nhận nhầm ở endpoint của loại token khác.

Nếu Discovery/JWKS bị chiếm, cả ID token và access token có thể bị ảnh hưởng nếu cùng tin vào key đó. Tuy nhiên, kiểm tra audience và token profile đúng vẫn giảm nguy cơ token hợp lệ cho một mục đích bị dùng nhầm ở mục đích khác.

## Phát hiện dấu hiệu bất thường

Các dấu hiệu nên theo dõi:

- `issuer` hoặc `jwks_uri` thay đổi ngoài lịch triển khai.
- DNS record, TLS certificate, CDN origin hoặc object storage policy thay đổi bất thường.
- JWKS xuất hiện `kid` mới không có change record hoặc key type/algorithm lạ.
- Nhiều token đột ngột dùng key ID mới hoặc chữ ký chỉ hợp lệ sau khi JWKS thay đổi.
- Tỷ lệ lỗi `invalid_signature`, unknown `kid`, issuer/audience mismatch tăng đột biến.
- Verifier tải JWKS đến host/IP không nằm trong allowlist.
- Pipeline/config store có thay đổi issuer hoặc key source bởi tài khoản không dự kiến.
- Một client/tenant nhận token có issuer khác cấu hình.

Log nên ghi issuer reference, `kid`, endpoint identity, kết quả xác minh và correlation ID. Không ghi raw access token, ID token, private key hoặc DPoP proof. Giới hạn quyền xem log và lưu audit thay đổi cấu hình theo chính sách.

## Ứng phó khi nghi ngờ issuer, Discovery hoặc JWKS bị chiếm

Khi phát hiện hoặc nghi ngờ nguồn tin cậy bị xâm phạm, ưu tiên ngăn verifier tiếp tục chấp nhận token giả:

1. Kích hoạt quy trình incident response và xác định issuer, tenant, client, JWKS URI cùng verifier bị ảnh hưởng.
2. Đóng băng thay đổi cấu hình không cần thiết; bảo vệ tài khoản DNS, cloud, CDN, CI/CD và config store liên quan.
3. Xác minh nguồn gốc thay đổi metadata/JWKS, thời điểm bắt đầu và key ID bị ảnh hưởng.
4. Phối hợp OP/nhà cung cấp để vô hiệu hóa private key bị lộ và phát hành key mới.
5. Cập nhật JWKS/metadata từ nguồn đã được khôi phục; làm mới hoặc xóa cache ở verifier theo kế hoạch khẩn cấp.
6. Từ chối token được ký bằng key bị compromise theo chính sách, kể cả khi chữ ký toán học vẫn hợp lệ.
7. Đánh giá token giả có thể đã được chấp nhận; thu hồi grant/session liên quan và yêu cầu người dùng xác thực lại khi cần.
8. Kiểm tra audit log của API, OP, DNS, cloud và pipeline để xác định hành động trái phép.
9. Xoay credential khác có thể bị lộ; rà soát secret manager, backup, container image và quyền truy cập key management.
10. Thông báo cho các nhóm phụ thuộc issuer và theo dõi đến khi mọi verifier dùng cấu hình/key set đã khôi phục.

Nếu issuer domain hoặc OP control plane bị chiếm hoàn toàn, chỉ thay public key có thể chưa đủ. Attacker có thể tiếp tục sửa metadata/JWKS hoặc phát hành key mới. Phải khôi phục quyền kiểm soát issuer và hạ tầng trước khi tin lại nguồn metadata.

## Ví dụ: JWKS bị thay qua CDN

Một tổ chức phục vụ Discovery metadata và JWKS qua CDN. Kẻ tấn công chiếm tài khoản quản trị CDN và thay nội dung JWKS, thêm public key do chúng kiểm soát với một `kid` mới. Chúng ký ID token giả bằng private key tương ứng, đặt `iss` và `aud` giống cấu hình ứng dụng.

Verifier tải JWKS mới, tìm thấy `kid` và xác minh chữ ký thành công. Nếu verifier kiểm tra issuer/audience nhưng không có cơ chế phát hiện thay đổi nguồn khóa bất thường, token giả có thể được chấp nhận và một phiên người dùng giả được tạo.

Biện pháp phòng vệ và phản ứng:

- Giới hạn quyền CDN và yêu cầu phê duyệt thay đổi origin/cache policy.
- Theo dõi hash/phiên bản JWKS và audit thay đổi key set.
- Dùng issuer cố định, HTTPS, endpoint allowlist và không nhận key URL từ JWT.
- Khi phát hiện, thu hồi quyền CDN bị chiếm, khôi phục nội dung JWKS từ nguồn kiểm soát, thay signing key, invalidation cache và đánh giá các phiên/token được xác minh trong cửa sổ sự cố.
- Không coi token giả là an toàn chỉ vì chữ ký đã pass trước khi sự cố được phát hiện.

## Những lỗi thiết kế thường gặp

| Lỗi | Rủi ro | Cách xử lý |
|---|---|---|
| Cho người dùng gửi issuer URL tùy ý | SSRF và tin nhầm OP độc hại. | Dùng issuer registry đã phê duyệt. |
| Tin `iss` từ JWT chưa xác minh để tự Discovery | Token có thể điều khiển nguồn tin cậy. | Chọn issuer từ cấu hình tin cậy trước khi xác minh token. |
| Lấy `jwks_uri` tùy ý từ JWT header | SSRF hoặc dùng khóa do attacker kiểm soát. | Lấy JWKS URI từ metadata/config đã tin cậy. |
| Chỉ kiểm tra chữ ký mà bỏ qua `iss`/`aud` | Token từ issuer/resource khác có thể được chấp nhận. | Kiểm tra chính xác issuer, audience và profile. |
| Dùng `kid` làm khóa cache toàn cục | Trùng `kid` giữa issuer có thể gây chọn nhầm key. | Namespace cache bằng issuer và `kid`. |
| Cho phép mọi `alg` trong token | Algorithm confusion hoặc thuật toán yếu. | Cấu hình allowlist thuật toán và ràng buộc với key type. |
| Cache JWKS vô thời hạn | Key bị thu hồi vẫn được tin. | Cache có TTL, refresh có kiểm soát và invalidation khẩn cấp. |
| Tải lại JWKS vô hạn khi gặp `kid` lạ | DoS qua unknown-kid flood. | Rate limit refresh và giới hạn retry. |
| Tin HTTPS là đủ dù domain/config đã bị chiếm | TLS hợp lệ không chứng minh issuer là issuer đã được phê duyệt. | Kết hợp HTTPS với issuer trust configuration và kiểm soát hạ tầng. |
| Coi key compromise như rotation định kỳ | Token giả có thể tiếp tục được chấp nhận. | Incident response, thu hồi key và invalidation cache khẩn cấp. |
| Dùng chung validator cho ID token và access token không phân biệt profile | Token substitution giữa các endpoint. | Tách validation policy theo loại token và mục đích. |

## Checklist bảo vệ issuer, Discovery và JWKS

- Issuer có được cấu hình từ nguồn tin cậy do quản trị kiểm soát không?
- Có cấm request/token claim tự quyết định issuer hoặc metadata URL không?
- Discovery metadata có được tải qua HTTPS và kiểm tra `issuer` khớp chính xác không?
- `jwks_uri` có được chấp nhận theo endpoint/host policy không?
- Redirect, DNS resolution, private IP và egress có được kiểm soát để giảm SSRF không?
- Verifier có tránh tải `jku`/`x5u` từ token không?
- `kid` có chỉ được dùng để chọn key trong JWKS đã tin cậy không?
- Thuật toán, key type, `use` và `key_ops` có được kiểm tra theo allowlist không?
- Có kiểm tra `iss`, `aud`, thời hạn và token profile sau xác minh chữ ký không?
- Cache JWKS có TTL, giới hạn refresh unknown-kid và cơ chế invalidation không?
- Key rotation bình thường có overlap hợp lý; key compromise có quy trình khẩn cấp riêng không?
- DNS, TLS, CDN, cloud storage, CI/CD và config store có audit và least privilege không?
- Có theo dõi thay đổi issuer, `jwks_uri`, `kid` và lỗi xác minh bất thường không?
- Có kế hoạch thu hồi token/session và phối hợp tất cả verifier khi issuer/key bị xâm phạm không?

## Tự kiểm tra

1. Chuỗi tin cậy giữa issuer, Discovery metadata, `jwks_uri` và JWKS diễn ra như thế nào?
2. Vì sao JWKS công khai không phải bí mật, nhưng thay đổi JWKS có thể là sự cố nghiêm trọng?
3. Kẻ tấn công có thể lợi dụng issuer URL hoặc `jwks_uri` do người dùng điều khiển để tạo SSRF như thế nào?
4. Vì sao không được dùng `iss` chưa xác minh hoặc `jku` trong JWT để tự quyết định nơi tải khóa?
5. `kid` có ý nghĩa trong phạm vi nào và vì sao cache key cần gắn với issuer?
6. Những kiểm tra nào cần áp dụng khi chọn public key từ JWKS?
7. Cache JWKS quá lâu và refresh quá thường xuyên đều tạo ra rủi ro gì?
8. Rotation bình thường khác xử lý private signing key bị compromise như thế nào?
9. Vì sao kiểm tra HTTPS không đủ nếu tài khoản DNS/CDN hoặc cấu hình issuer đã bị chiếm?
10. Khi nghi ngờ JWKS bị thay, những hành động nào cần phối hợp giữa OP và các verifier?

Issuer, Discovery metadata và JWKS tạo thành chuỗi tin cậy để xác minh token. Hãy bắt đầu từ issuer được phê duyệt, xác minh metadata và nguồn khóa, chọn key theo policy cố định, kiểm tra đầy đủ claim/token profile và quản lý cache có kiểm soát. Nếu bất kỳ mắt xích nào bị chiếm, cần coi đó là sự cố ảnh hưởng đến toàn bộ verifier phụ thuộc, thu hồi nguồn tin cậy bị lộ và phối hợp khôi phục trước khi tiếp tục chấp nhận token.
