# Xoay JWKS và giữ thời gian chồng lấp phù hợp

## Mục tiêu bài học

Sau bài học, người học có thể giải thích vòng đời xoay khóa ký trong OAuth 2.0/OpenID Connect (OIDC); phân biệt private signing key với public key được công bố trong JWKS; lập kế hoạch công bố khóa mới trước khi bắt đầu ký; tính thời gian chồng lấp dựa trên cache, thời hạn token và độ lệch đồng hồ; điều phối verifier ở nhiều dịch vụ/vùng; loại khóa cũ an toàn; và phân biệt rotation định kỳ với xử lý khẩn cấp khi khóa bị lộ.

Bài học thuộc module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**. Module giúp phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect dùng cho xác thực, rồi tìm hiểu authorization code, PKCE, scope, access token và ID token. Người học tiếp tục xác minh token, quản lý phiên, consent, refresh và thu hồi, phòng vệ trước tấn công, áp dụng cho ứng dụng web, mobile và dịch vụ. Nội dung bài học là vận hành khóa và xác minh token ở mức giao thức, không phụ thuộc Java, Spring hoặc Spring Security.

## JWKS và khóa ký có vai trò gì?

OpenID Provider (OP) hoặc authorization server có thể ký ID token và access token dạng JWT bằng private signing key. Client và resource server xác minh chữ ký bằng public key tương ứng. Các public key này thường được công bố qua JSON Web Key Set (JWKS) tại `jwks_uri` được lấy từ metadata của issuer đáng tin cậy.

JWKS là một JSON object chứa mảng `keys`. Mỗi JWK mô tả một public key và metadata cần thiết để verifier chọn khóa phù hợp, ví dụ `kid`, `kty`, `use`, `key_ops` và các tham số thuật toán.

Ví dụ JWKS rút gọn:

```json
{
  "keys": [
    {
      "kty": "EC",
      "crv": "P-256",
      "kid": "signing-2026-01",
      "use": "sig",
      "alg": "ES256",
      "x": "PUBLIC_KEY_X",
      "y": "PUBLIC_KEY_Y"
    }
  ]
}
```

Các giá trị là placeholder minh họa. JWKS chỉ công bố public key. Private key phải được giữ trong HSM, KMS hoặc vùng lưu trữ có kiểm soát tương đương; không đưa private key, seed hoặc secret ký vào JWKS, repository, container image hay log.

Khi ký JWT, issuer thường đặt `kid` trong JWT header để verifier chọn public key phù hợp trong JWKS. `kid` là định danh chọn khóa, không phải bí mật và không phải bằng chứng rằng token đáng tin. Verifier vẫn phải xác minh chữ ký, issuer, audience, thời hạn và token profile.

## Vì sao phải xoay khóa?

Khóa ký cần được thay theo chu kỳ hoặc khi có thay đổi về rủi ro và hạ tầng. Một kế hoạch rotation tốt giúp giảm thời gian sử dụng một khóa, đáp ứng yêu cầu quản trị mật mã và hạn chế tác động khi cần thay khóa.

Các lý do phổ biến:

- Đến hạn rotation theo chính sách mật mã hoặc yêu cầu quản trị.
- Thay đổi thuật toán, kích thước khóa hoặc tiêu chuẩn bảo mật.
- Thay đổi HSM/KMS, vùng lưu trữ hoặc quy trình vận hành khóa.
- Thay đổi issuer, tenant hoặc ranh giới tin cậy.
- Nghi ngờ private key bị lộ hoặc có truy cập trái phép.

Rotation định kỳ là hoạt động có kế hoạch. Nếu private key bị compromise, đó là incident cần containment khẩn cấp. Không áp dụng thời gian overlap dài của rotation bình thường cho một khóa đã bị lộ, vì verifier tiếp tục tin khóa đó có thể chấp nhận JWT giả mạo.

## Các thành phần phải phối hợp

| Thành phần | Trách nhiệm trong rotation |
|---|---|
| Key management/HSM/KMS | Tạo, bảo vệ, kích hoạt, vô hiệu hóa và audit private key. |
| Authorization server/OP | Chọn key ký JWT và công bố public key tương ứng. |
| Discovery metadata | Công bố `jwks_uri` và issuer để verifier tìm đúng bộ khóa. |
| JWKS endpoint/CDN | Phân phối public key nhất quán, có cache policy phù hợp. |
| OIDC clients | Tải JWKS và xác minh ID token theo issuer/client đã tin cậy. |
| Resource servers/API gateways | Tải JWKS và xác minh access token theo audience/profile của API. |
| Cache/replica/region | Giữ bộ khóa cập nhật, tránh khác biệt kéo dài giữa các vùng. |
| Vận hành/monitoring | Theo dõi `kid`, lỗi chữ ký, tải JWKS và thời điểm chuyển khóa. |

Rotation chỉ hoàn tất khi issuer đã ký bằng khóa mới và các verifier phụ thuộc đã có khả năng xác minh khóa mới; khóa cũ chỉ được loại khi không còn token hợp lệ cần xác minh bằng khóa đó và cache/replica đã được xử lý theo kế hoạch.

## Nguyên tắc quan trọng: công bố trước, ký sau

Đối với rotation định kỳ, quy trình an toàn thường gồm:

1. Tạo key pair mới trong HSM/KMS.
2. Công bố public key mới trong JWKS, trong khi issuer vẫn tiếp tục ký bằng key cũ.
3. Chờ metadata/JWKS được phân phối và verifier có đủ thời gian tải public key mới.
4. Chuyển issuer sang ký token mới bằng private key mới và `kid` mới.
5. Tiếp tục giữ public key cũ trong JWKS để xác minh các token đã ký trước thời điểm chuyển.
6. Chờ hết thời hạn của token cuối cùng ký bằng key cũ, cộng biên độ clock skew và khoảng đệm vận hành phù hợp.
7. Xác nhận không còn verifier cần key cũ, sau đó loại public key cũ khỏi JWKS và hoàn tất dọn dẹp key theo chính sách.

```mermaid
sequenceDiagram
    participant K as HSM/KMS
    participant OP as Issuer / OP
    participant J as JWKS endpoint
    participant V as Clients / Resource Servers
    K->>K: Tạo key pair mới
    OP->>J: Công bố public key mới (kid mới)
    J-->>V: JWKS chứa key cũ và key mới
    V->>V: Tải và cache key mới
    OP->>OP: Chuyển signer sang private key mới
    OP-->>V: Phát token với kid mới
    V->>V: Xác minh token bằng public key mới
    OP->>J: Sau overlap, loại public key cũ
    J-->>V: JWKS không còn key cũ
    V->>V: Refresh cache theo policy
    K->>K: Vô hiệu hóa/lưu trữ key cũ theo policy
```

Điểm cốt lõi là verifier phải có public key mới trước khi nhận token được ký bằng key mới. Nếu issuer chuyển signer trước khi JWKS được phân phối, verifier có thể gặp unknown `kid` và từ chối token hợp lệ.

## Thời gian chồng lấp gồm những gì?

“Overlap” là khoảng thời gian JWKS công bố đồng thời public key cũ và public key mới. Nó giúp các verifier chuyển đổi mà không mất khả năng xác minh token đang lưu hành.

Không có một con số overlap đúng cho mọi hệ thống. Cần tính từ các yếu tố:

- Thời gian cache JWKS tối đa mà verifier được phép giữ.
- Độ trễ phân phối qua CDN, reverse proxy, DNS và nhiều region.
- Chu kỳ refresh JWKS của client/resource server.
- Hành vi khi gặp `kid` chưa biết: có refresh ngay hay chờ cache hết hạn.
- Thời hạn tối đa của ID token và access token được ký bằng key cũ.
- Clock skew được chấp nhận khi kiểm tra `exp`, `nbf` và `iat`.
- Token có thể được xác minh offline ở dịch vụ không thường xuyên kết nối hay không.
- Các partner/integration có cache hoặc pin key riêng hay không.

### Hai khoảng thời gian cần tính riêng

**Prepublication window**: từ lúc công bố public key mới đến lúc bắt đầu ký bằng key mới. Khoảng này cần đủ để JWKS mới đến được các verifier, tính cả cache cũ, độ trễ phân phối và chu kỳ refresh.

**Retirement window**: từ lần cuối issuer ký bằng key cũ đến lúc loại public key cũ. Khoảng này phải bao phủ thời hạn còn lại của token cuối cùng ký bằng key cũ, clock skew và biên độ để các verifier xử lý/refresh theo policy.

Một cách lập kế hoạch bảo thủ:

```text
prepublication_window >= max(JWKS_cache_TTL, verifier_refresh_interval)
                         + distribution_delay
                         + operational_margin

retirement_after_last_old_signature >= max_old_token_lifetime
                                       + accepted_clock_skew
                                       + verifier/cache_margin
```

Đây là công thức lập kế hoạch, không phải công thức chuẩn hóa bắt buộc. Phải dùng giá trị thực tế của hệ thống, kể cả cache stale-if-error, offline verifier và partner bên ngoài. Nếu không biết cache tối đa hoặc thời hạn token, chưa đủ dữ liệu để đặt lịch retirement an toàn.

## Ví dụ tính overlap

Giả sử một issuer có các đặc điểm minh họa:

- JWKS cache TTL tối đa: 20 phút.
- Verifier chạy refresh định kỳ: 15 phút.
- CDN/replication propagation: tối đa 5 phút.
- Biên độ vận hành bổ sung: 10 phút.
- Access token TTL tối đa: 30 phút.
- ID token TTL tối đa: 10 phút.
- Clock skew chấp nhận: 2 phút.

Prepublication window nên lớn hơn tổng khoảng cache/refresh chi phối, propagation và margin theo policy. Với các giả định này, nhóm vận hành có thể chọn một cửa sổ ít nhất 35 phút trước khi bắt đầu ký bằng key mới, sau đó kiểm tra thực tế tất cả verifier đã tải key.

Retirement window được tính từ lần cuối ký bằng key cũ. Token dài nhất trong ví dụ là access token 30 phút; cộng clock skew 2 phút và margin/cache convergence theo thiết kế. Nhóm có thể chọn ít nhất 42 phút hoặc dài hơn nếu có verifier/partner chậm hơn. Các con số chỉ minh họa cách tính, không phải mặc định áp dụng cho mọi hệ thống.

Nếu một client cache JWKS trong nhiều giờ, một resource server offline trong nhiều ngày hoặc token có TTL dài hơn, cần tăng cửa sổ tương ứng hoặc thay đổi cơ chế phân phối/refresh trước khi rotation.

## Lập kế hoạch rotation theo trạng thái

| Giai đoạn | Trạng thái JWKS | Khóa issuer dùng để ký | Điều kiện chuyển bước |
|---|---|---|---|
| Chuẩn bị | Chỉ có key cũ | Key cũ | Key mới đã được tạo và kiểm tra trong KMS/HSM. |
| Prepublish | Có key cũ + key mới | Key cũ | Public key mới đã phân phối; verifier đã tải và nhận diện `kid` mới. |
| Cutover | Có key cũ + key mới | Key mới | Token mới xác minh thành công trên các verifier đại diện. |
| Overlap | Có key cũ + key mới | Key mới | Không còn phát hành token mới bằng key cũ; token cũ vẫn có thể còn hạn. |
| Retire | Chỉ còn key mới | Key mới | Token cũ hết hạn theo policy; partner/cache đã sẵn sàng. |
| Cleanup | Chỉ key mới; key cũ được vô hiệu hóa/lưu trữ theo policy | Key mới | Audit, inventory và tài liệu vận hành được cập nhật. |

Không chuyển sang cutover chỉ vì JWKS endpoint trả về key mới. Cần kiểm tra các verifier thực tế đã nhận key, không chỉ kiểm tra nguồn gốc.

## Quản lý `kid` và thuộc tính JWK

Mỗi key nên có `kid` mới, duy nhất trong phạm vi issuer/JWKS đang sử dụng. Không tái sử dụng `kid` của key cũ cho key mới, vì cache và verifier có thể nhầm lẫn hoặc tiếp tục gắn `kid` với public key cũ.

Khi công bố JWK, kiểm tra:

- `kid` được tạo theo quy ước dễ quản lý và không chứa thông tin bí mật.
- `kty` và tham số public key tương ứng với thuật toán được phép.
- `use` phù hợp mục đích ký, thường là `sig`.
- `key_ops` nếu có cho phép `verify`.
- `alg` nếu công bố phải phù hợp với key và allowlist verifier.
- Không có private parameters như `d`, `p`, `q`, `dp`, `dq`, `qi` trong JWKS public.
- Key không bị dùng nhầm giữa ký (`sig`) và mã hóa (`enc`).

Verifier phải dùng `kid` để chọn key trong JWKS của issuer đã tin cậy, không dùng `kid` để tạo URL hoặc tải khóa từ nguồn tùy ý. Cache key cần namespace theo issuer và `kid`, không chỉ theo `kid`.

## Điều phối verifier và cache

Verifier có thể là web backend, API gateway, resource server, mobile backend, partner hoặc dịch vụ batch. Chúng có cách cache khác nhau. Trước rotation, lập inventory các verifier và ghi rõ:

| Thuộc tính | Câu hỏi vận hành |
|---|---|
| JWKS source | Verifier lấy JWKS từ URI nào? Có đúng issuer không? |
| Cache TTL | Cache tối đa bao lâu? Có stale-if-error không? |
| Refresh trigger | Refresh theo lịch, khi hết hạn hay khi gặp unknown `kid`? |
| Network path | CDN, proxy, firewall hoặc DNS có thể làm chậm phân phối không? |
| Deployment | Có replica/region/blue-green version nào chưa cập nhật không? |
| Partner | Có bên thứ ba pin public key hoặc cache ngoài tầm kiểm soát không? |
| Fallback | Khi JWKS không truy cập được, verifier fail closed hay dùng cache cũ? |

Khi verifier gặp `kid` chưa biết, có thể thực hiện một lần refresh JWKS có kiểm soát rồi thử xác minh lại. Cần rate limit hoặc single-flight để nhiều request cùng unknown `kid` không gây bão tải JWKS. Nếu sau refresh vẫn không tìm thấy key phù hợp, từ chối token.

Không tắt xác minh chữ ký khi JWKS endpoint lỗi. Với hệ thống cần high availability, có thể tiếp tục dùng cache đã tin cậy trong giới hạn được phê duyệt, nhưng phải có TTL/maximum stale rõ ràng và không áp dụng cho key đã bị compromise.

## Theo dõi cutover

Trong prepublication và cutover, theo dõi:

- JWKS response ở từng region/CDN edge có chứa key mới không.
- Tỷ lệ verifier đã tải JWKS phiên bản mới.
- Số lượng token được ký bằng `kid` mới.
- Số lượng unknown `kid` và invalid signature theo issuer/resource server.
- Tỷ lệ xác minh thành công cho token mới và token cũ.
- Endpoint JWKS latency, error rate, cache hit/miss và refresh rate.
- Các partner có xác nhận nhận key mới không.
- Issuer có còn phát hành token bằng key cũ sau thời điểm cutover không.

Đừng chỉ quan sát tỷ lệ lỗi tổng thể. Một region hoặc một API ít traffic có thể vẫn dùng key set cũ mà không làm thay đổi số liệu toàn hệ thống đáng kể.

## Kịch bản rollback trong rotation định kỳ

Nếu key mới có lỗi vận hành nhưng chưa có dấu hiệu compromise, có thể cân nhắc quay lại ký bằng key cũ trong thời gian key cũ vẫn an toàn và public key cũ còn được công bố. Trước khi rollback:

1. Xác định nguyên nhân: cấu hình signer, thuật toán, JWK metadata, HSM/KMS permission hay verifier compatibility.
2. Xác nhận key cũ chưa bị lộ và vẫn được phép dùng theo policy.
3. Giữ cả public key cũ và mới trong JWKS để xác minh token đã phát hành bằng cả hai key.
4. Chuyển signer về key cũ theo quy trình được phê duyệt.
5. Theo dõi token issuance và verifier error; sửa lỗi key mới trước lần cutover tiếp theo.

Không rollback về private key cũ nếu có bất kỳ dấu hiệu compromise nào. Trong sự cố lộ khóa, tiếp tục dùng key cũ có thể duy trì khả năng giả mạo token của attacker.

## Rotation khẩn cấp khi nghi ngờ key bị lộ

Khi private signing key bị compromise, mục tiêu là ngăn issuer và verifier tiếp tục tin key đó. Đây không phải quy trình overlap bình thường.

Các hành động thường cần phối hợp:

1. Dừng sử dụng key bị ảnh hưởng để ký token mới.
2. Vô hiệu hóa quyền ký hoặc key trong HSM/KMS; bảo toàn audit về việc truy cập key.
3. Tạo key pair mới trong vùng bảo vệ.
4. Công bố public key mới và xác minh phân phối.
5. Loại key bị compromise khỏi JWKS hoặc đánh dấu block theo cơ chế emergency policy; không giữ key chỉ vì token cũ chưa hết hạn.
6. Yêu cầu mọi verifier refresh cache và từ chối token ký bằng key identity bị compromise.
7. Đánh giá token giả có thể đã được phát hành và các session/API action phát sinh.
8. Thu hồi session/grant, yêu cầu reauthentication hoặc thực hiện các biện pháp phục hồi theo phạm vi.
9. Khôi phục quyền kiểm soát Discovery, DNS, CDN, pipeline và hệ thống ký trước khi tiếp tục tin issuer.

Nếu verifier còn cache public key cũ, việc xóa key khỏi JWKS không tự động làm verifier ngừng chấp nhận token. Cần cơ chế invalidation/refresh khẩn cấp, block theo issuer + `kid`/fingerprint hoặc biện pháp tương đương đã được thiết kế và kiểm thử trước.

## Phân biệt rotation bình thường và emergency rotation

| Tiêu chí | Rotation định kỳ | Emergency rotation do compromise |
|---|---|---|
| Mục tiêu | Thay khóa có kiểm soát, duy trì liên tục dịch vụ. | Ngăn attacker tiếp tục ký hoặc dùng token giả. |
| Công bố key mới | Trước khi bắt đầu ký bằng key mới. | Nhanh nhất có thể nhưng vẫn xác minh nguồn và phân phối an toàn. |
| Giữ key cũ | Giữ đủ lâu để xác minh token cũ còn hạn. | Loại/block key bị lộ theo kế hoạch khẩn cấp. |
| Cache verifier | Theo TTL và refresh schedule. | Invalidate/refresh khẩn cấp và xác nhận từng verifier. |
| Token cũ | Hợp lệ đến hết hạn theo policy. | Đánh giá lại độ tin cậy; chữ ký hợp lệ không còn đủ nếu key bị lộ. |
| Điều phối | Change management và rollout. | Incident commander, security, OP, API owners và partner. |

Không dùng lịch overlap dài để xử lý key compromise. Ngược lại, không loại key cũ quá sớm trong rotation bình thường nếu các token hợp lệ còn cần xác minh.

## Ví dụ vận hành: xoay khóa theo lịch

Một OP phát hành ID token và access token JWT. Khóa hiện tại có `kid=signing-2026-a`; nhóm vận hành chuẩn bị `kid=signing-2026-b`.

1. Security team phê duyệt change và tạo key mới trong HSM/KMS.
2. Nhóm OP kiểm tra public JWK, thuật toán, `use`, `key_ops` và `kid`.
3. Public key mới được thêm vào JWKS; signer vẫn dùng key `signing-2026-a`.
4. Nhóm vận hành kiểm tra JWKS từ các region và xác nhận các verifier đại diện đã tải key `signing-2026-b`.
5. OP chuyển signer sang key mới; token mới mang `kid=signing-2026-b`.
6. Nhóm API theo dõi xác minh token mới, unknown `kid`, invalid signature và cache refresh.
7. Sau khi token cuối cùng ký bằng key cũ hết hạn cộng clock skew/margin, nhóm xác nhận partner và verifier không còn cần key cũ.
8. Public key cũ được loại khỏi JWKS; cache được cập nhật theo policy.
9. Private key cũ được vô hiệu hóa hoặc lưu trữ theo chính sách retention/audit, không còn được dùng để ký.
10. Change record ghi thời điểm publish, cutover, last old signature, retirement và người phê duyệt.

## Những lỗi vận hành thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Ký bằng key mới trước khi công bố public key | Verifier chưa có key và từ chối token hợp lệ. | Prepublish, chờ cache/propagation và xác nhận verifier trước cutover. |
| Loại key cũ ngay sau cutover | Token cũ còn hạn không thể xác minh. | Giữ key cũ đến hết TTL token cũ cộng skew/margin. |
| Chọn overlap theo cảm tính | Có verifier chậm hoặc cache dài bị bỏ sót. | Tính theo cache TTL, refresh interval, propagation, token lifetime và clock skew. |
| Dùng lại `kid` | Cache hoặc verifier có thể ánh xạ nhầm key. | Tạo `kid` mới và duy nhất trong issuer/JWKS. |
| Công bố private key trong JWKS | Lộ khả năng ký token. | Chỉ công bố public parameters; kiểm tra không có private JWK fields. |
| Không kiểm tra mọi region/replica | Một phần hệ thống dùng key set cũ. | Kiểm tra theo region, verifier và partner. |
| Refresh JWKS vô hạn khi gặp unknown `kid` | Có thể bị DoS bằng token giả có `kid` ngẫu nhiên. | Rate limit, single-flight và refresh có giới hạn. |
| Giữ cache cũ vô thời hạn khi endpoint lỗi | Key đã retire hoặc compromise vẫn được tin. | Có maximum stale và emergency invalidation. |
| Xem emergency rotation như planned rotation | Attacker tiếp tục dùng key bị lộ trong overlap. | Dừng ký, block key, invalidate cache và điều tra token giả. |
| Xóa key cũ nhưng không thông báo partner | Partner có thể từ chối token hoặc vẫn cache key cũ. | Lập inventory partner và điều phối thay đổi/incident. |

## Checklist trước, trong và sau rotation

**Trước rotation:**

- Có owner, change record, issuer/tenant và phạm vi client/API rõ ràng không?
- Key mới có được tạo trong HSM/KMS và private key không rời vùng bảo vệ không?
- `kid`, `kty`, `alg`, `use`, `key_ops` và public parameters đã được kiểm tra chưa?
- Đã biết cache TTL, refresh interval, token TTL, clock skew và partner behavior chưa?
- Prepublication window có đủ để mọi verifier tải key mới không?

**Trong rotation:**

- Public key mới đã xuất hiện nhất quán trên JWKS endpoint/CDN/region chưa?
- Verifier đại diện đã xác minh được token test ký bằng key mới chưa?
- Issuer đã chuyển signer đúng thời điểm và token mang `kid` mới chưa?
- Có theo dõi unknown `kid`, invalid signature, JWKS error và token issuance không?
- Public key cũ vẫn được giữ trong giai đoạn token cũ còn hạn không?

**Khi retire:**

- Đã xác định thời điểm cuối cùng ký bằng key cũ chưa?
- Token TTL dài nhất, clock skew và verifier/cache margin đã hết chưa?
- Partner, region, offline verifier và replica đã sẵn sàng chưa?
- Public key cũ đã được loại khỏi JWKS và cache cập nhật chưa?
- Private key cũ đã được disable/archive theo policy và không còn được dùng để ký chưa?
- Audit/change record và inventory đã được cập nhật chưa?

## Tự kiểm tra

1. JWKS công bố loại khóa nào và vì sao không được chứa private signing key?
2. Vì sao cần công bố public key mới trước khi issuer bắt đầu ký token bằng key đó?
3. Prepublication window và retirement window khác nhau như thế nào?
4. Những yếu tố nào quyết định thời gian overlap an toàn?
5. Vì sao phải tính thời hạn token cuối cùng ký bằng key cũ thay vì chỉ tính từ lúc bắt đầu cutover?
6. `kid` cần được quản lý như thế nào để tránh nhầm lẫn trong cache?
7. Vì sao unknown `kid` refresh cần rate limit và single-flight?
8. Khi nào có thể rollback về key cũ trong rotation định kỳ?
9. Vì sao emergency rotation không được giữ key bị compromise chỉ để xác minh token cũ?
10. Làm thế nào xác nhận mọi verifier đã ngừng tin key cũ?

Xoay JWKS an toàn cần phối hợp thời điểm công bố public key, chuyển signer, thời hạn token và cache của mọi verifier. Hãy công bố key mới trước khi ký, giữ key cũ trong khoảng đủ để xác minh token còn hạn, rồi retire sau khi đã xác nhận các verifier và partner cập nhật. Khi key bị compromise, chuyển sang quy trình incident khẩn cấp: dừng ký, block key, làm mới cache và đánh giá token đã phát hành thay vì áp dụng overlap của rotation định kỳ.
+# Xoay JWKS và giữ thời gian chồng lấp phù hợp

Trong module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**, authorization server (AS) ký ID token và JWT access token bằng private signing key; OpenID Provider (OP) và resource server (RS) dùng public key tương ứng để xác minh chữ ký. JWKS endpoint công bố tập public key dưới dạng JSON Web Key Set. Khi xoay khóa, AS cần công bố public key mới trước khi bắt đầu ký bằng private key mới, đồng thời tiếp tục công bố public key cũ đủ lâu để các token đã phát hành còn được xác minh.

**Key overlap** là khoảng thời gian JWKS chứa đồng thời public key cũ và public key mới. Overlap giúp hệ thống chuyển đổi mà không làm gián đoạn xác minh token. Có hai mốc cần lập kế hoạch riêng: thời gian để public key mới lan tới cache của RS trước khi cutover; và thời gian giữ public key cũ sau lần ký cuối cùng bằng khóa cũ, ít nhất đến khi mọi JWT liên quan hết hạn cộng clock skew và biên an toàn.

Xoay khóa định kỳ là hoạt động vận hành bình thường. Xoay khóa khẩn cấp khi private key bị lộ là quy trình ứng phó sự cố khác: cần vô hiệu hóa khóa, loại bỏ public key bị compromise, làm mới cache ở RS và xử lý token/session bị ảnh hưởng. Chỉ xóa một JWK khỏi endpoint không bảo đảm mọi RS ngừng tin khóa ngay lập tức vì chúng có thể đang giữ bản cache cũ.

## 1. Vai trò của signing key và JWKS

Với chữ ký bất đối xứng, AS giữ private key để ký token; các thành phần xác minh chỉ cần public key. Cách này tránh phải phân phối private signing secret đến mọi API.

- **Private signing key:** được giữ trong HSM, KMS hoặc vùng bảo vệ khóa có kiểm soát; chỉ signer được phép sử dụng.
- **Public key:** được công bố trong JWKS để OIDC client hoặc RS xác minh token theo trust configuration.
- **JWKS URI:** endpoint được khai báo trong metadata/discovery đã xác minh của issuer.
- **kid:** key identifier trong JOSE header, giúp verifier chọn JWK tương ứng trong tập khóa đã tin cậy.
- **Issuer:** định danh nguồn phát hành token; mỗi issuer có tập khóa và cache riêng.

JWKS chỉ công bố public material. Không bao giờ đưa private key, secret hoặc dữ liệu nhạy cảm có thể tái tạo private key vào JWKS. Không tải khóa từ URL jku hoặc x5u do token tự khai báo; verifier phải lấy JWKS URI từ issuer đã được cấu hình và xác minh.

## 2. Trạng thái vòng đời của một khóa

Quy trình vận hành nên có trạng thái rõ ràng cho từng key:

| Trạng thái | Ý nghĩa | Hành động |
|---|---|---|
| Generated | Cặp khóa vừa được tạo trong vùng bảo vệ | Chưa dùng ký token |
| Published / Prepublished | Public JWK đã xuất hiện trong JWKS | Chờ RS nhận và cache khóa |
| Active for signing | Private key được chọn để ký token mới | Theo dõi signer và lỗi xác minh |
| Retired for signing | Ngừng tạo token mới bằng private key | Public JWK cũ vẫn được công bố |
| Removed from JWKS | Public JWK không còn được công bố | Chỉ thực hiện sau thời gian giữ khóa |
| Destroyed / Archived | Private key bị hủy hoặc lưu trữ theo policy | Không được dùng lại để ký |

Không nên dùng một cờ “active” duy nhất mà không phân biệt active-for-signing với published-for-verification. Trong giai đoạn overlap, khóa mới có thể đã được công bố nhưng chưa dùng ký; khóa cũ có thể đã ngừng ký nhưng vẫn cần được công bố để xác minh token cũ.

## 3. Quy trình xoay khóa có kế hoạch

Một lần xoay khóa định kỳ thường gồm các bước:

1. Tạo cặp khóa mới trong HSM/KMS hoặc hệ thống quản lý khóa.
2. Gán kid mới, duy nhất trong phạm vi issuer; không tái sử dụng kid cũ.
3. Thêm public JWK mới vào JWKS nhưng tiếp tục ký bằng khóa cũ.
4. Chờ các RS nhận được JWKS mới hoặc chủ động làm mới cache.
5. Kiểm tra nhiều vùng triển khai đã nhìn thấy kid mới.
6. Chuyển signer sang private key mới.
7. Tiếp tục giữ public JWK cũ trong JWKS để xác minh token cũ.
8. Theo dõi lỗi signature, unknown kid, token validation và JWKS fetch.
9. Sau khi mọi token ký bằng khóa cũ hết hạn cộng clock skew và biên an toàn, gỡ public JWK cũ khỏi JWKS.
10. Vô hiệu hóa hoặc hủy private key cũ theo chính sách lưu trữ và kiểm toán.

Không đảo thứ tự publish và cutover. Nếu AS bắt đầu ký bằng khóa mới trước khi RS có public key tương ứng, token mới có thể bị từ chối hàng loạt.

## 4. Sơ đồ thời gian overlap

~~~mermaid
sequenceDiagram
    participant AS as Authorization Server
    participant JWKS as JWKS endpoint/CDN
    participant RS as Resource Servers
    Note over AS: Tạo key mới K2
    AS->>JWKS: Publish public K2, vẫn giữ public K1
    JWKS-->>RS: K1 + K2
    Note over RS: Cache cập nhật và nhận biết K2
    AS->>AS: Chuyển signer K1 sang K2
    AS->>RS: Phát hành token mới với kid=K2
    RS->>JWKS: Dùng K2 để xác minh token mới
    Note over AS,JWKS: K1 ngừng ký nhưng public K1 tiếp tục được công bố
    Note over AS: Chờ token cuối cùng ký bằng K1 hết hạn + skew
    AS->>JWKS: Gỡ public K1 sau thời gian overlap
~~~

Có thể biểu diễn hai mốc chính:

- t_publish: thời điểm public key mới được công bố.
- t_switch: thời điểm AS bắt đầu ký token mới bằng private key mới.
- t_last_old: thời điểm cuối cùng token được ký bằng private key cũ; thường ngay trước t_switch.
- t_remove_old: thời điểm public key cũ được gỡ khỏi JWKS.

Cần bảo đảm t_switch đủ muộn để các verifier có cơ hội nhận khóa mới; t_remove_old đủ muộn để các token cũ hợp lệ vẫn xác minh được.

## 5. Tính thời gian chờ trước khi chuyển signer

Sau khi publish public key mới, RS có thể chưa tải JWKS ngay vì đang giữ cache còn hiệu lực. AS cần biết hành vi cache thực tế của các verifier và CDN.

Một cách ước lượng:

~~~text
T_publish_to_switch >=
    max(JWKS cache freshness của các verifier)
  + phân phối/cập nhật đa vùng
  + biên an toàn
~~~

Đây không phải hằng số của giao thức. Nếu RS hỗ trợ refresh chủ động và hệ thống có thể xác nhận mọi vùng đã nhận key mới, thời gian chờ có thể được rút ngắn có kiểm soát. Nếu không biết cache TTL hoặc có verifier bên ngoài không thể điều khiển, cần dùng khoảng chờ bảo thủ và kiểm thử trước.

Không chỉ kiểm tra JWKS endpoint trả về K2. Cần xác nhận các RS thực tế có thể lấy và sử dụng khóa mới, gồm cache trong process, gateway, CDN và môi trường nhiều region.

## 6. Tính thời gian giữ public key cũ

Sau cutover, AS ngừng ký token mới bằng K1 nhưng token được phát hành trước đó có thể vẫn còn hạn. Public K1 phải tiếp tục nằm trong JWKS cho đến khi các token này hết hạn.

Công thức lập kế hoạch đơn giản:

~~~text
t_remove_old >=
    t_last_old
  + max_lifetime_of_all_JWT_signed_by_old_key
  + allowed_clock_skew
  + safety_margin
~~~

Hoặc dùng claim exp lớn nhất của các token đã ký bằng K1:

~~~text
t_remove_old >= latest_exp_for_K1 + allowed_clock_skew + safety_margin
~~~

max_lifetime_of_all_JWT_signed_by_old_key phải xét mọi loại JWT do khóa ký phát hành, chẳng hạn ID token, JWT access token, logout token hoặc assertion nội bộ nếu cùng dùng key set. Không chỉ lấy access-token TTL nếu issuer còn phát hành loại JWT có thời hạn dài hơn.

Ví dụ minh họa: token JWT dài nhất có thời hạn 15 phút; verifier cho phép clock skew 2 phút; đội vận hành chọn thêm 1 phút biên an toàn. Public key cũ cần được giữ ít nhất khoảng 18 phút sau lần ký cuối cùng bằng khóa cũ. Đây chỉ là ví dụ; hệ thống phải dùng TTL và skew thực tế của mình.

## 7. Hai khoảng chồng lấp giải quyết hai vấn đề khác nhau

| Khoảng thời gian | Mục đích | Nếu quá ngắn |
|---|---|---|
| Publish mới trước cutover | Cho RS nhận public key mới | RS chưa biết K2, từ chối token mới |
| Giữ public key cũ sau cutover | Xác minh token đã ký bằng K1 còn hạn | RS từ chối token cũ trước khi hết hạn |

Không thể dùng một con số overlap cố định cho mọi hệ thống. Cache freshness, số region, thời hạn JWT, clock skew, số issuer và khả năng refresh JWKS đều ảnh hưởng đến kế hoạch.

Thời gian overlap cũng không có nghĩa hai private key phải tiếp tục ký song song. Thông thường chỉ một key được chọn làm signer hiện tại; public key cũ và mới cùng được công bố để xác minh trong giai đoạn chuyển đổi.

## 8. Thiết kế JWK và kid

Public JWK cần chứa các tham số đúng với loại khóa và profile đã chọn. Ví dụ minh họa cho RSA signing key:

~~~json
{
  "kty": "RSA",
  "use": "sig",
  "alg": "RS256",
  "kid": "as-signing-2026-12-b",
  "n": "PUBLIC_MODULUS_BASE64URL",
  "e": "AQAB"
}
~~~

Các lưu ý:

- kid cần ổn định và duy nhất trong key set của issuer; không tái sử dụng identifier đã gắn với key khác.
- kty và tham số khóa phải đúng loại.
- use nếu có phải phù hợp với signing.
- alg phải thuộc allow-list mà issuer và verifier thống nhất.
- Không phát hành JWK có private parameters như d, p, q hoặc k.
- Không để nhiều key có cùng kid khiến lựa chọn khóa mơ hồ.
- Verifier phải kiểm tra thuật toán theo cấu hình tin cậy, không chỉ làm theo alg trong token header.

Không đổi kid trên token đang được ký bằng private key cũ rồi kỳ vọng verifier tự tìm ra khóa mới. kid trong protected header phải xác định đúng public key tương ứng với chữ ký.

## 9. JWKS cache và HTTP cache headers

RS thường cache JWKS để giảm độ trễ và tải cho issuer. AS cần công bố cache policy có thể vận hành được, ví dụ:

~~~http
HTTP/1.1 200 OK
Content-Type: application/jwk-set+json
Cache-Control: public, max-age=300
ETag: "jwks-version-42"
~~~

Verifier có thể dùng If-None-Match để nhận 304 Not Modified khi key set chưa thay đổi. Cache TTL cần cân bằng giữa hiệu năng và tốc độ nhận biết thay đổi khóa.

AS cần:

- Đặt Cache-Control phù hợp với rotation objective.
- Dùng ETag hoặc cơ chế versioning nếu hạ tầng hỗ trợ.
- Phân phối cùng một key set nhất quán giữa các region.
- Theo dõi CDN cache invalidation và propagation delay.
- Không cache response lỗi như một JWKS hợp lệ.
- Không trả key set rỗng tạm thời trong lúc deploy một region.

RS cần:

- Cache theo issuer/JWKS URI đã tin cậy.
- Hỗ trợ refresh theo TTL và khi gặp kid chưa biết.
- Giữ cache cũ có kiểm soát khi endpoint tạm lỗi, theo policy an toàn.
- Không tải JWKS cho mọi request.
- Giới hạn tần suất refresh để tránh bị ép fetch liên tục.

## 10. Xử lý unknown kid mà không tạo DoS

Khi token có kid chưa có trong cache, verifier có thể thử refresh JWKS một lần rồi tra lại. Tuy nhiên, attacker có thể gửi nhiều token giả với kid ngẫu nhiên để buộc RS gọi JWKS liên tục.

Biện pháp:

- Dùng single-flight: nhiều request cùng lúc chỉ tạo một lần fetch cho issuer.
- Cooldown hoặc rate limit refresh theo issuer.
- Có negative cache ngắn cho kid không tồn tại sau khi đã refresh thành công.
- Giới hạn timeout, response size và redirect khi fetch JWKS.
- Không tạo fetch theo URL do token cung cấp.
- Ghi metric unknown-kid và refresh failure để phát hiện bất thường.

Nếu refresh thất bại do network, không chấp nhận token có kid không xác định. Với token đã xác minh bằng key trong cache hiện tại, hành vi khi JWKS endpoint lỗi phải theo policy đã định nghĩa; không được tự động tin token chưa xác minh để duy trì availability.

## 11. Chuyển signer an toàn

Sau khi xác nhận RS đã nhận public key mới, AS chuyển signer sang private key mới. Việc cutover cần nguyên tử hoặc được điều phối để không có instance ký bằng key chưa công bố.

Với triển khai nhiều instance/region:

- Tạo key và publish qua một nguồn cấu hình trung tâm.
- Đợi xác nhận JWKS propagation hoặc hết cache freshness window.
- Phân phối signing-key version tới signer.
- Chuyển tất cả instance sang cùng kid mới.
- Theo dõi token được phát hành ở từng region.
- Phát hiện instance còn ký bằng key cũ ngoài kế hoạch.
- Có quy trình rollback nếu signer mới lỗi, nhưng không xóa public key cũ khi rollback còn khả năng cần token cũ.

Không để hai region tự xoay khóa độc lập mà không có registry/coordination. Nếu mỗi region phát hành token bằng key khác nhau, JWKS cần công bố đầy đủ các public key đang được sử dụng và mọi verifier phải xử lý được.

## 12. Rollback trong rotation có kế hoạch

Nếu key mới được publish nhưng chưa cutover, có thể hủy kế hoạch và gỡ public key mới nếu chắc chắn chưa có token nào được ký bằng key đó.

Nếu đã cutover và có token K2 được phát hành, rollback signer về K1 cần thận trọng:

- K1 private key còn khả dụng và chưa bị compromise.
- Public K1 vẫn được công bố.
- Token K2 đã phát hành vẫn có public K2 trong JWKS đến khi hết hạn.
- Có quyết định rõ về việc signer tiếp tục K1 hay chuyển sang một key mới K3.
- Không tái sử dụng kid hoặc thay nội dung key dưới cùng kid.

Trong nhiều trường hợp, nếu K2 gặp lỗi vận hành nhưng không bị compromise, có thể chuyển signer trở lại K1 tạm thời và tiếp tục giữ cả K1/K2 public. Tuy nhiên, cần kiểm tra policy, audit và token đã phát hành trước khi làm.

## 13. Xoay khóa khẩn cấp khi private key bị compromise

Nếu nghi ngờ private signing key bị lộ, không áp dụng lịch overlap thông thường một cách máy móc. Attacker có thể tạo token giả với chữ ký hợp lệ theo public key đang được RS tin.

Quy trình khẩn cấp cần được chuẩn bị trước:

1. Kích hoạt incident response và xác định issuer, kid, thời điểm và phạm vi compromise.
2. Vô hiệu hóa quyền ký của private key bị ảnh hưởng trong HSM/KMS.
3. Tạo key thay thế trong vùng bảo vệ.
4. Publish public key mới và chuyển signer theo quy trình khẩn cấp.
5. Gỡ public JWK bị compromise khỏi JWKS.
6. Chủ động purge/refresh JWKS cache ở gateway và RS; không chờ TTL tự hết nếu rủi ro cao.
7. Thu hồi session, grant, refresh token family và credential liên quan theo phạm vi.
8. Dùng introspection, denylist hoặc cơ chế kiểm tra trạng thái nếu cần chặn token trước exp.
9. Điều tra token/API activity, xác định dữ liệu bị truy cập và bảo toàn audit.
10. Thông báo các bên tích hợp và xác nhận mọi verifier đã nhận key set mới.

Xóa public JWK khỏi JWKS không tự động xóa public key đã được RS cache. Nếu không có cache invalidation hoặc refresh khẩn cấp, một RS có thể tiếp tục chấp nhận token giả cho đến khi cache hết hạn. Cần kiểm thử khả năng purge/refresh trước khi sự cố xảy ra.

## 14. Phân biệt rotation định kỳ và compromise response

| Khía cạnh | Rotation định kỳ | Key compromise |
|---|---|---|
| Mục tiêu | Thay khóa có kiểm soát, không gián đoạn | Ngăn tiếp tục tin khóa bị lộ |
| Public key mới | Publish trước khi cutover | Publish khẩn cấp theo incident plan |
| Public key cũ | Giữ đến khi token cũ hết hạn + skew | Gỡ/deny ngay theo quyết định ứng phó |
| JWKS cache | Cập nhật theo TTL/propagation plan | Purge hoặc force refresh |
| Token cũ | Tiếp tục xác minh đến hết hạn | Có thể phải từ chối ngay dù chưa hết hạn |
| Session/grant | Thường không cần revoke hàng loạt | Đánh giá và revoke theo phạm vi compromise |
| Truyền thông | Thông báo lịch bảo trì nếu cần | Incident notification và phối hợp khẩn cấp |

Trong compromise, tính liên tục của token cũ có thể phải nhường cho yêu cầu bảo vệ hệ thống. Việc gỡ key có thể làm một số token hợp lệ ngừng hoạt động; đây là tác động cần được ghi nhận và truyền thông trong incident response.

## 15. Các loại JWT phải được tính vào thời gian overlap

Không chỉ access token có thể được ký bằng khóa của issuer. Tùy kiến trúc, cùng key set có thể ký:

- ID token cho OIDC client.
- JWT access token cho resource server.
- Logout token theo OIDC Back-Channel Logout.
- JWT assertion hoặc token nội bộ theo profile được triển khai.
- JWT dùng trong các tích hợp liên quan.

Khi tính latest_exp_for_old_key, phải xét mọi loại token thực sự được ký bởi key đó. Nếu các loại token có TTL khác nhau, dùng giá trị lớn nhất hoặc tính theo từng profile và giữ key đến khi loại cuối cùng hết hạn.

Refresh token thường là opaque credential và không nhất thiết được ký bằng JWKS key. Tuy nhiên, nếu hệ thống dùng JWT refresh token thì phải đưa nó vào inventory và thời hạn overlap.

## 16. Multi-issuer, multi-tenant và phân vùng JWKS

Hệ thống đa tenant có thể dùng một issuer chung hoặc issuer riêng cho từng tenant. Mỗi issuer cần có trust configuration, JWKS URI, key cache và rotation state riêng.

Không dùng kid một mình làm khóa toàn cục. Cùng một kid có thể xuất hiện ở hai issuer khác nhau; verifier phải chọn key theo issuer đã xác minh/cấu hình và JWKS tương ứng.

Với nhiều issuer:

- Lưu issuer identifier chính xác.
- Ánh xạ issuer sang JWKS URI tin cậy.
- Cache theo issuer, không gộp key set không liên quan.
- Theo dõi rotation state cho từng issuer.
- Không cho tenant tự trỏ JWKS URI đến host tùy ý.
- Khi tenant ngừng tin cậy issuer, xử lý session/token theo policy của tenant.
- Đảm bảo issuer migration không làm nhầm key hoặc kid giữa các tenant.

Nếu một issuer bị compromise, tránh ảnh hưởng chéo sang issuer khác bằng cách cô lập cache, signing key, policy và quyền vận hành.

## 17. Quan sát và cảnh báo trong quá trình rotation

Các metric và log vận hành nên gồm:

| Tín hiệu | Mục đích |
|---|---|
| JWKS fetch success/failure | Phát hiện endpoint hoặc mạng lỗi |
| JWKS propagation by region | Xác nhận key mới đã lan tới các vùng |
| Unknown kid rate | Phát hiện token bất thường hoặc cache chưa cập nhật |
| Signature validation failure | Phát hiện mismatch key, thuật toán hoặc token giả |
| Active signing kid per instance | Phát hiện signer chưa cutover |
| Old-key token count | Ước lượng token cũ còn cần xác minh |
| Cache age / ETag | Theo dõi freshness |
| Rotation phase and timestamps | Đối chiếu runbook và SLA |
| Revocation/denylist status | Theo dõi xử lý token sau compromise |

Không ghi token thô, private key hoặc secret vào log. Có thể ghi kid, issuer alias, request ID, event time và reason code. Tránh đưa subject identifier hoặc claim cá nhân vào telemetry nếu không cần.

Cảnh báo khi một region không nhận key mới trước cutover, signer vẫn dùng key cũ quá thời hạn, unknown-kid tăng bất thường hoặc RS liên tục lỗi fetch JWKS.

## 18. Kiểm thử rotation trước production

Kiểm thử nên bao gồm cả trường hợp bình thường và lỗi:

- Publish K2 trong khi K1 vẫn ký; RS nhận được cả hai key.
- Cutover sang K2; token mới xác minh thành công ở mọi region.
- Token K1 còn hạn vẫn xác minh được trong overlap.
- Token K1 hết hạn bị từ chối dù public K1 vẫn còn trong JWKS.
- Sau khi gỡ K1, không còn token hợp lệ nào phụ thuộc K1.
- RS có cache cũ trước khi publish K2; xác nhận propagation/refresh đúng.
- JWKS endpoint trả 304, timeout, 5xx hoặc response không hợp lệ.
- Unknown kid đồng thời từ nhiều request chỉ gây một lần refresh.
- Attacker gửi nhiều kid ngẫu nhiên không tạo fetch storm.
- Một region bị chậm cập nhật hoặc mất kết nối.
- Rollback sau khi K2 đã phát hành token.
- Emergency compromise và cache purge hoạt động theo SLA.

Test phải chạy với verifier/library thực tế, gateway, CDN và môi trường đa vùng. Unit test cho JWK parser không đủ để chứng minh quy trình rotation end-to-end.

## 19. Runbook rotation định kỳ

Một runbook có thể dùng các checkpoint sau:

| Giai đoạn | Việc cần làm | Điều kiện chuyển bước |
|---|---|---|
| Prepare | Tạo key, kiểm tra HSM/KMS, gán kid | Key pair và metadata hợp lệ |
| Publish | Thêm public JWK mới vào JWKS | Endpoint trả key mới đúng |
| Propagate | Chờ cache hoặc refresh verifier | Các RS/region xác nhận đã nhận key |
| Cutover | Chuyển signer sang key mới | Token mới xác minh thành công |
| Observe | Theo dõi lỗi và token cũ | Không có lỗi bất thường, signer thống nhất |
| Retain | Giữ public key cũ đến latest exp + skew + margin | Không còn token cũ còn hạn |
| Retire | Gỡ public key cũ, vô hiệu hóa private key | Không còn verifier phụ thuộc key cũ |
| Close | Lưu audit, cập nhật inventory và lịch tiếp theo | Runbook hoàn tất, owner xác nhận |

Runbook cần có owner cho AS, JWKS/CDN, RS, KMS/HSM và từng integration. Mỗi bước phải có thời điểm, bằng chứng và người chịu trách nhiệm.

## 20. Các lỗi vận hành thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Ký bằng key mới trước khi publish | RS từ chối token mới | Publish và propagate trước cutover |
| Gỡ key cũ ngay sau cutover | Token cũ còn hạn bị từ chối | Giữ đến latest exp + skew + margin |
| Chỉ tính access-token TTL | ID/logout JWT dài hơn bị lỗi | Inventory mọi JWT được ký |
| Không biết JWKS cache TTL | Một số RS không nhận key mới | Đo cache và đặt propagation window |
| Dùng kid trùng hoặc tái sử dụng | Chọn sai JWK hoặc cache nhầm | Kid duy nhất, không tái sử dụng |
| Gộp JWKS của nhiều issuer | Cross-issuer key confusion | Cache và trust theo issuer |
| Refresh mỗi unknown kid | JWKS fetch DoS | Single-flight, cooldown, negative cache |
| Chỉ xóa key khỏi JWKS khi compromise | RS cache vẫn tin key cũ | Force refresh/purge và revoke token/session |
| Nhiều region cutover không đồng bộ | Token validation lỗi không ổn định | Coordination và readiness check |
| Không có rollback/incident plan | Thời gian gián đoạn kéo dài | Diễn tập runbook trước production |

## 21. Checklist xoay JWKS và overlap

- [ ] Private signing key được quản lý trong HSM/KMS hoặc vùng bảo vệ phù hợp.
- [ ] Có inventory key, owner, issuer, algorithm, kid, ngày tạo và trạng thái.
- [ ] Public JWK mới được publish trước khi signer sử dụng.
- [ ] kid mới duy nhất và không tái sử dụng.
- [ ] JWK chỉ chứa public parameters; không lộ private material.
- [ ] RS, gateway, CDN và mọi region nhận key mới trước cutover.
- [ ] Cache-Control, ETag, refresh TTL và unknown-kid behavior đã được kiểm thử.
- [ ] Signer cutover có coordination; không instance nào ký bằng key chưa công bố.
- [ ] Public key cũ được giữ đến latest exp của mọi JWT cũ + clock skew + safety margin.
- [ ] TTL của ID token, access token, logout token và JWT khác đã được tính.
- [ ] Không coi overlap là yêu cầu ký song song bằng hai private key.
- [ ] Unknown kid được refresh có kiểm soát, có single-flight và rate limit.
- [ ] Có kiểm thử token cũ/mới, cache stale, đa vùng và rollback.
- [ ] Có quy trình emergency compromise, key disable, JWKS purge, revoke và audit.
- [ ] Sau khi retire, private key cũ không còn được dùng ký; public key cũ chỉ được gỡ khi an toàn.
- [ ] Rotation evidence và kết quả được lưu trong audit/change record.

## 22. Những điểm cần ghi nhớ

- JWKS công bố public key để verifier xác minh; private signing key phải ở vùng bảo vệ.
- Publish public key mới trước, chờ propagation, rồi mới chuyển signer.
- Giữ public key cũ sau cutover đến khi JWT cuối cùng ký bằng key cũ hết hạn cộng clock skew và biên an toàn.
- Thời gian publish-to-switch và thời gian giữ old key là hai khoảng khác nhau.
- Tính overlap theo mọi loại JWT thực tế được ký, không chỉ access token.
- Cache TTL, ETag, CDN và multi-region propagation ảnh hưởng trực tiếp đến rotation.
- kid phải duy nhất; verifier chọn key theo issuer/JWKS tin cậy và thuật toán allow-list.
- Unknown kid cần refresh có kiểm soát để tránh fetch storm.
- Gỡ JWK khỏi endpoint không xóa cache cũ ở mọi RS.
- Compromise cần quy trình khẩn cấp: disable private key, remove public key, purge cache, revoke session/grant và điều tra token usage.
- Xoay khóa định kỳ và ứng phó key compromise là hai runbook khác nhau.

Xoay JWKS an toàn là một quy trình có thứ tự và có bằng chứng: công bố khóa xác minh mới, xác nhận các verifier đã nhận, chuyển signer, giữ khóa cũ trong suốt thời gian token cũ còn hợp lệ rồi mới gỡ. Khi có compromise, phải chủ động loại bỏ niềm tin vào khóa bị lộ ở cả endpoint lẫn cache của verifier; chỉ thay file JWKS là chưa đủ.

