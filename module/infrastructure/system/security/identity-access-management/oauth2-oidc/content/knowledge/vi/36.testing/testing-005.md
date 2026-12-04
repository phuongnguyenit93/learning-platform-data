# JWKS luân chuyển, khóa không biết và cache cũ

Resource Server (RS) và OpenID Connect Relying Party (RP) thường xác minh chữ ký JWT bằng public key được Authorization Server (AS)/OpenID Provider (OP) công bố qua JSON Web Key Set (JWKS). Để tránh gọi JWKS endpoint ở mỗi request, các thành phần này cache key set. Khi AS xoay khóa, RS phải nhận khóa mới đủ sớm để xác minh token mới, đồng thời giữ khóa cũ đủ lâu để xác minh token còn hiệu lực đã ký trước đó.

Ba tình huống cần kiểm thử riêng là **key rotation**, **unknown kid** và **stale JWKS cache**. Rotation là thay đổi khóa có kế hoạch; unknown kid là dấu hiệu token đang tham chiếu một key chưa có trong cache; stale cache là bản JWKS đã cũ hoặc không thể revalidate. Một hệ thống tốt cần xử lý được cả ba tình huống mà không chấp nhận chữ ký không xác minh được, không từ chối hàng loạt token hợp lệ và không để token giả gây request storm lên AS.

## 1. JWKS và vai trò của kid

JWKS là một JSON Web Key Set chứa các public JWK mà issuer công bố. JWT header có thể chứa kid (Key ID) để verifier chọn khóa tương ứng trong JWKS. kid là nhãn định danh khóa trong phạm vi key set của issuer; nó không phải bằng chứng xác thực và không nhất thiết duy nhất giữa các issuer.

Ví dụ JWT header:

~~~json
{
  "alg": "RS256",
  "kid": "signing-2026-03",
  "typ": "at+jwt"
}
~~~

Ví dụ JWKS rút gọn:

~~~json
{
  "keys": [
    {
      "kty": "RSA",
      "use": "sig",
      "alg": "RS256",
      "kid": "signing-2026-03",
      "n": "<public-modulus>",
      "e": "AQAB"
    }
  ]
}
~~~

Khi xác minh, RS/RP phải:

1. Xác định issuer từ trust configuration đã được thiết lập.
2. Lấy JWKS gắn với đúng issuer đó.
3. Chọn key phù hợp theo kid và các thuộc tính key type, use, alg.
4. Xác minh chữ ký bằng thuật toán nằm trong allowlist.
5. Kiểm tra issuer, audience, thời hạn và token profile.

Không lấy khóa từ jku hoặc x5u tùy ý trong JWT header. Không thử mọi key của mọi issuer cho đến khi một chữ ký khớp. Không bỏ qua chữ ký chỉ vì kid chưa có trong cache.

## 2. Vòng đời key rotation

AS cần thay signing key định kỳ hoặc khi có sự cố. Một rotation có kế hoạch thường dùng giai đoạn overlap để RS có thời gian nhận public key mới và vẫn xác minh token được ký bằng key cũ.

Trình tự điển hình:

~~~text
T0: JWKS công bố K_old
       |
T1: JWKS công bố K_old + K_new
       |
T2: AS bắt đầu ký token bằng K_new
       |
T3: Token ký bằng K_old hết hạn theo policy
       |
T4: JWKS gỡ K_old, chỉ còn K_new
~~~

Các nguyên tắc:

- Công bố public key mới trước khi phát hành token ký bằng private key mới.
- Giữ key cũ trong JWKS trong khoảng đủ để token cũ còn hiệu lực được xác minh.
- Tính đến access token lifetime, ID token lifetime, clock skew và thời gian cache/revalidation.
- Chuyển signing key theo kế hoạch có thể quan sát và rollback.
- Gỡ key cũ sau khi không còn token hợp lệ cần xác minh bằng key đó.
- Có quy trình khẩn cấp riêng khi private key bị compromise; không áp dụng overlap thông thường một cách máy móc.

Thời gian overlap không nên được chọn tùy ý. Nó phải bao phủ khoảng thời gian token được ký bằng key cũ còn được chấp nhận, cộng với sai lệch đồng hồ và điều kiện phân phối JWKS. Với token có lifetime dài hoặc client offline, cần đánh giá riêng.

## 3. Kiểm thử rotation theo từng giai đoạn

Một test rotation không chỉ kiểm tra JWKS có chứa key mới. Cần chứng minh verifier chấp nhận đúng token ở từng giai đoạn và từ chối token không hợp lệ.

| Giai đoạn | Trạng thái JWKS | Token được kiểm thử | Kết quả mong đợi |
|---|---|---|---|
| Trước rotation | Chỉ K_old | Token ký bằng K_old | Chấp nhận nếu các claim khác hợp lệ. |
| Publish key mới | K_old và K_new | Token cũ và token thử nghiệm ký K_new | Cả hai được xác minh sau khi cache cập nhật. |
| Chuyển signer | K_old và K_new | Token mới ký bằng K_new | Chấp nhận. |
| Overlap | K_old và K_new | Token cũ còn hạn, token mới | Cả hai chấp nhận theo policy. |
| Gỡ key cũ | Chỉ K_new | Token mới | Chấp nhận. |
| Sau khi gỡ key cũ | Chỉ K_new | Token K_old đã hết hạn | Từ chối vì hết hạn hoặc key không còn được tin cậy. |
| Sau khi gỡ key cũ | Chỉ K_new | Token K_old vẫn còn hạn ngoài kế hoạch | Phát hiện lỗi rotation/overlap; không tự thêm lại key không được issuer công bố. |

Test phải kiểm tra cả cache hit lẫn cache miss, vì một node có thể đã refresh JWKS trong khi node khác vẫn dùng bản cũ. Cần kiểm tra nhiều RS instance và nhiều vùng triển khai nếu hệ thống phân tán.

## 4. Unknown kid: xử lý token tham chiếu khóa chưa biết

Khi JWT có kid không xuất hiện trong JWKS cache, có ít nhất hai khả năng:

- AS vừa publish key mới và token hợp lệ đã được ký bằng key đó.
- Token giả dùng kid ngẫu nhiên để ép RS tải JWKS lặp đi lặp lại hoặc khai thác logic chọn key yếu.

Quy trình an toàn:

1. Xác định issuer thuộc allowlist và lấy JWKS URI từ metadata tin cậy.
2. Tra kid trong JWKS cache của đúng issuer.
3. Nếu không có, yêu cầu refresh JWKS có giới hạn.
4. Chỉ một request refresh cho mỗi issuer/cache generation được chạy đồng thời (single-flight).
5. Sau refresh, tìm lại kid và kiểm tra thuộc tính key.
6. Nếu vẫn không có key hoặc chữ ký không hợp lệ, từ chối token.
7. Ghi metric unknown-kid và refresh result mà không ghi raw token.

Unknown kid không phải lý do để bỏ qua xác minh chữ ký. Không chấp nhận token chỉ vì issuer đáng tin hoặc token có claim hợp lý.

## 5. Chống unknown-kid request storm

Attacker có thể gửi nhiều JWT giả, mỗi token dùng một kid ngẫu nhiên. Nếu mỗi request kích hoạt một lần tải JWKS, RS có thể bị DoS cục bộ hoặc làm AS quá tải.

Các kiểm soát nên có:

- Single-flight refresh theo issuer và JWKS URI.
- Cooldown giữa các lần refresh do unknown kid.
- Rate limit số lần refresh theo issuer.
- Negative cache ngắn cho kid không tồn tại trong một JWKS generation.
- Giới hạn kích thước JWT header và số lượng key trong JWKS.
- Timeout, retry có backoff và jitter.
- Không để client quyết định URL JWKS.
- Tách metric unknown kid theo issuer đã chuẩn hóa, không theo raw kid có cardinality không giới hạn.

Negative cache phải ngắn và có gắn generation/version của JWKS. Nếu AS publish key mới ngay sau khi verifier ghi nhận kid không tồn tại, verifier vẫn phải có đường refresh lại khi hết cooldown hoặc khi có tín hiệu rotation. Negative cache dài vô hạn có thể khiến key hợp lệ bị từ chối dai dẳng.

## 6. Stale JWKS cache là gì?

JWKS cache stale khi bản key set lưu trong RS đã vượt thời gian fresh hoặc không còn phản ánh key set mà issuer hiện công bố. Stale có thể xuất hiện do:

- Cache TTL quá dài hoặc bỏ qua Cache-Control.
- Revalidation thất bại vì DNS, TLS, network hoặc AS outage.
- Một số node không refresh trong khi node khác đã refresh.
- Cache bị lỗi khi xử lý ETag/304.
- JWKS response mới không hợp lệ nên cache giữ bản cũ.
- Cache key không namespace theo issuer hoặc environment.

Stale cache không đồng nghĩa key cũ luôn không hợp lệ. Trong rotation có overlap, key cũ vẫn có thể được issuer công bố và cần dùng để xác minh token còn hạn. Điều cần phân biệt là cache có còn trong thời gian sử dụng được policy cho phép và key có còn được issuer tin cậy công bố hay không.

## 7. HTTP cache và revalidation

JWKS endpoint có thể trả Cache-Control, Expires, ETag và Last-Modified. Verifier nên tôn trọng HTTP caching semantics và áp dụng giới hạn TTL của chính sách vận hành.

Ví dụ request revalidation:

~~~http
GET /.well-known/jwks.json HTTP/1.1
Host: identity.example.net
If-None-Match: "jwks-v42"
~~~

Nếu key set chưa thay đổi:

~~~http
HTTP/1.1 304 Not Modified
ETag: "jwks-v42"
Cache-Control: public, max-age=300
~~~

Response 304 không có body mới. Verifier giữ JWKS đã cache và cập nhật freshness theo response hợp lệ. Không thay cache bằng key set rỗng chỉ vì 304 không chứa JSON.

Nếu nhận 200:

1. Giới hạn response size và thời gian tải.
2. Parse JSON và kiểm tra cấu trúc JWKS.
3. Kiểm tra từng JWK có trường cần thiết và không chứa private key material.
4. Xác nhận key type/use/alg nằm trong policy.
5. Chỉ sau khi validation đạt mới thay cache theo thao tác atomic.

Không ghi đè cache tốt bằng HTML lỗi, JSON sai cấu trúc hoặc response từ host không được tin cậy.

## 8. Stale-if-error và quyết định fail closed

Khi JWKS endpoint tạm thời không truy cập được, hệ thống có thể cân nhắc dùng cache cũ trong một khoảng stale giới hạn. Quyết định phụ thuộc token và key:

| Trường hợp | Xử lý an toàn |
|---|---|
| Token dùng key đã có trong cache còn trong stale window, không có compromise signal | Có thể tiếp tục xác minh bằng cache theo outage policy đã phê duyệt. |
| Token dùng kid mới, cache không có key và endpoint không truy cập được | Không xác minh được chữ ký; từ chối token. |
| Issuer/key bị đánh dấu compromised hoặc suspended | Không dùng stale allowance; chặn theo incident policy. |
| Cache vượt stale maximum | Fail closed, không tiếp tục tin key vô thời hạn. |
| Response JWKS mới lỗi nhưng cache cũ vẫn còn trong policy | Giữ cache tốt; ghi lỗi refresh và trạng thái stale. |

Fail closed có thể làm giảm availability khi AS outage, nhưng không xác minh được chữ ký thì không có cơ sở chấp nhận token mới. Không dùng fail open để chấp nhận JWT có kid chưa biết.

## 9. Cache isolation giữa issuer và môi trường

Trong hệ thống nhiều issuer, kid có thể trùng nhau. Ví dụ issuer A và issuer B đều công bố kid là key-1 nhưng public key khác nhau. Vì vậy cache không được chỉ dùng kid làm khóa tra cứu.

Cache key nên bao gồm:

~~~text
(
  environment,
  trusted_issuer,
  verified_jwks_uri,
  configuration_version
)
~~~

JWKS cache phải được phân vùng theo issuer và môi trường. Không dùng key set của staging để xác minh production token; không dùng key set của issuer A cho token issuer B. Khi tenant bị offboard, chỉ vô hiệu hóa cache/trust entry liên quan theo policy; tránh xóa cache issuer chung đang được tenant khác sử dụng.

## 10. Key selection và validation

Khi có JWKS mới, verifier không nên chọn key chỉ dựa trên kid rồi bỏ qua metadata còn lại. Hãy kiểm tra:

- kty phù hợp với thuật toán ký được phép.
- use nếu có phải phù hợp với signature verification.
- key_ops nếu có phải cho phép verify.
- alg nếu được khai báo phải phù hợp allowlist.
- kid phải xác định key trong key set đúng issuer.
- JWK không chứa private parameters.
- Chữ ký JWT thực sự xác minh thành công.

Nếu không có kid hoặc có nhiều key cùng phù hợp, xử lý theo token profile và policy đã định nghĩa. Không đoán khóa tùy tiện. Token phải bị từ chối nếu verifier không thể xác định duy nhất một key hợp lệ theo quy tắc đã cấu hình.

## 11. Kiểm thử đồng thời và nhiều instance

Trong production, nhiều request có thể đồng thời gặp unknown kid. Nếu mỗi request tự refresh, một lần rotation có thể tạo hàng trăm request JWKS. Cần test:

1. Khởi chạy nhiều request đồng thời với token dùng K_new trong khi cache chỉ có K_old.
2. Xác nhận chỉ một refresh JWKS cho cache key đó đang diễn ra.
3. Các request còn lại chờ kết quả hoặc nhận trạng thái retry có giới hạn.
4. Khi refresh hoàn tất, token hợp lệ dùng K_new được xác minh.
5. Token dùng kid giả vẫn bị từ chối.
6. Một issuer lỗi không khóa refresh của issuer khác.
7. Nhiều RS instance cuối cùng hội tụ về cùng JWKS generation.

Nếu cache phân tán, kiểm tra lock/lease và tính nhất quán. Nếu cache cục bộ từng node, cần chấp nhận thời gian hội tụ có giới hạn và theo dõi node còn stale. Không giả định một instance refresh thành công đồng nghĩa mọi instance đã cập nhật.

## 12. Kiểm thử outage, timeout và lỗi response

Tạo các tình huống giả lập có kiểm soát:

| Sự cố JWKS endpoint | Kết quả mong đợi |
|---|---|
| Timeout khi cache vẫn fresh | Request tiếp tục dùng cache hợp lệ. |
| Timeout khi cache stale nhưng trong stale window | Dùng cache chỉ khi outage policy cho phép và không có compromise signal. |
| Timeout khi cache miss | Không thể xác minh key; từ chối token. |
| HTTP 500 | Không ghi đè cache tốt; retry có backoff. |
| DNS failure/TLS failure | Không chuyển sang host khác không được tin cậy; giữ cache theo policy. |
| HTTP 200 nhưng body không phải JSON JWKS | Từ chối response và giữ cache tốt. |
| JWKS rỗng hoặc thiếu key cần thiết | Không xóa cache tốt một cách mù quáng; phát cảnh báo. |
| HTTP 304 | Giữ representation cũ và cập nhật freshness hợp lệ. |
| Response quá lớn hoặc quá nhiều key | Từ chối theo giới hạn tài nguyên. |
| Issuer bị suspend/compromise | Bỏ stale allowance và áp dụng chặn khẩn cấp. |

Test cần xác minh cả hành vi API lẫn metric/log. Một lỗi fetch không nên bị che thành một lần xác minh chữ ký thất bại chung chung; cần phân biệt upstream outage với token không hợp lệ.

## 13. Kiểm thử key compromise và emergency rotation

Key compromise khác rotation bình thường. Nếu private signing key bị lộ, attacker có thể tạo token giả với chữ ký hợp lệ. Khi nhận thông báo compromise, cần kiểm tra:

- AS đã ngừng ký bằng key đó chưa?
- Public key đã bị gỡ khỏi JWKS chưa?
- RS có refresh khẩn cấp hoặc nhận invalidation event không?
- Cache stale có bị vô hiệu hóa cho issuer/key đó không?
- Token đã phát hành bằng key bị lộ có bị revoke/deny theo khả năng hệ thống không?
- Có cảnh báo cho unknown kid và chữ ký mới bất thường không?
- Token lifetime và session/grant policy có cần xử lý khẩn cấp không?

Test mô phỏng:

1. Cache đang chứa K_compromised.
2. Incident signal đánh dấu key/issuer bị compromise.
3. JWKS mới không còn K_compromised và có K_replacement.
4. Verifier nhận invalidation hoặc refresh khẩn cấp.
5. Token mới ký bằng K_replacement được chấp nhận sau khi xác minh.
6. Token ký bằng K_compromised bị từ chối theo emergency policy, kể cả cache trước đó còn stale.

Không dùng stale-if-error để duy trì niềm tin vào key đã bị xác nhận compromise. Emergency deny phải có ưu tiên cao hơn availability cache.

## 14. Kiểm thử metadata và JWKS URI trust

JWKS URI phải đến từ metadata của issuer đã xác minh hoặc cấu hình quản trị đáng tin cậy. Test cần bảo đảm:

- Issuer trong metadata khớp chính xác issuer dự kiến.
- JWKS URI dùng HTTPS theo policy.
- Redirect đến host khác bị kiểm tra theo allowlist.
- Không tải JWKS từ jku/x5u của JWT chưa xác minh.
- Không cho phép tenant/client gửi URL JWKS tùy ý để verifier fetch.
- DNS, redirect và proxy behavior không cho phép SSRF tới mạng nội bộ.
- Metadata thay đổi JWKS URI cần được kiểm tra và audit.

Nếu metadata refresh thất bại, không tự động tin một JWKS URI mới được gửi qua một kênh không xác minh. Cache metadata và cache JWKS có quan hệ nhưng phải có validation độc lập.

## 15. Ma trận kiểm thử tổng hợp

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| ROT-01 | Token K_old trước rotation, key còn trong JWKS | Chấp nhận nếu token và claim hợp lệ. |
| ROT-02 | JWKS đã publish K_new, cache refresh thành công | Token K_new được xác minh. |
| ROT-03 | Token K_old trong overlap và còn hạn | Chấp nhận theo policy. |
| ROT-04 | K_old đã bị gỡ sau khi token hết hạn | Token K_old bị từ chối. |
| ROT-05 | K_old bị compromise và có emergency invalidation | Không tiếp tục dùng stale K_old. |
| KID-01 | Unknown kid xuất hiện lần đầu, refresh tìm thấy key | Xác minh chữ ký rồi chấp nhận nếu các kiểm tra khác đạt. |
| KID-02 | Unknown kid vẫn không có sau refresh | Từ chối token. |
| KID-03 | Nhiều request đồng thời cùng unknown kid | Chỉ một refresh đang chạy cho cache key đó. |
| KID-04 | Nhiều token với kid ngẫu nhiên | Rate limit/cooldown ngăn request storm. |
| KID-05 | Negative cache chứa kid cũ, issuer publish key mới | Có thể refresh lại sau giới hạn; key mới không bị từ chối vô hạn. |
| CACHE-01 | JWKS cache fresh | Không cần fetch mỗi request. |
| CACHE-02 | ETag không đổi và server trả 304 | Giữ key set hiện tại, cập nhật freshness. |
| CACHE-03 | JWKS 200 hợp lệ có key mới | Validate rồi atomic replace cache. |
| CACHE-04 | JWKS response sai JSON/HTML | Giữ cache tốt, ghi lỗi và cảnh báo. |
| CACHE-05 | Cache stale trong stale window, upstream outage | Hành vi đúng outage policy. |
| CACHE-06 | Cache vượt stale maximum | Fail closed. |
| ISS-01 | Hai issuer dùng cùng kid nhưng key khác nhau | Mỗi issuer chỉ dùng JWKS của mình. |
| ISS-02 | Staging và production dùng kid giống nhau | Không chia sẻ cache giữa môi trường. |
| ISS-03 | JWT header đưa jku đến host lạ | Không fetch URL đó. |
| LOAD-01 | Nhiều node refresh cùng lúc | Có single-flight/lock và hội tụ trong giới hạn. |

Mỗi test nên kiểm tra cả status/decision, số lần gọi JWKS, cache generation, log code và metric. Không chỉ xác nhận request thành công hoặc thất bại.

## 16. Test harness và dữ liệu kiểm thử

Một bộ kiểm thử ổn định nên có JWKS test server hoặc mock issuer cho phép điều khiển key set và HTTP response. Không dùng khóa production hoặc token production thật.

Fixture có thể gồm:

- K_old và K_new với key pair thử nghiệm riêng.
- JWT hợp lệ ký bằng K_old/K_new.
- JWT có kid không tồn tại.
- JWT có chữ ký sai nhưng kid tồn tại.
- JWT có alg không nằm trong allowlist.
- JWKS response với ETag, 304, 200, 500, timeout và malformed body.
- Hai issuer test có cùng kid nhưng public key khác nhau.
- Fake clock để kiểm thử token expiry và stale window.
- Nhiều RS instance hoặc cache worker để kiểm tra đồng thời.

Test không được in private key hoặc raw token vào log. Dùng key fixture không nhạy cảm và chỉ lưu ở môi trường test.

## 17. Quan sát và cảnh báo

Theo dõi các metric sau theo issuer đã chuẩn hóa:

| Metric | Ý nghĩa |
|---|---|
| JWKS cache hit/miss | Tỷ lệ request dùng cache và cần fetch. |
| JWKS age / stale duration | Tuổi cache và thời gian sử dụng stale. |
| Refresh success/failure | Tình trạng kết nối và validation response. |
| Unknown kid count | Số token tham chiếu key chưa biết. |
| Refresh triggered by unknown kid | Có thể phát hiện rotation hoặc kid flood. |
| Refresh concurrency/suppressed count | Hiệu quả single-flight và cooldown. |
| Key count / key generation | Theo dõi thay đổi JWKS. |
| Signature validation failure | Phát hiện token giả, key mismatch hoặc cache sai. |
| Rotation propagation time | Thời gian các node nhận key mới. |

Cảnh báo khi:

- Refresh JWKS thất bại kéo dài.
- Cache vượt stale maximum.
- Unknown kid tăng đột biến.
- Số lần fetch JWKS tăng bất thường.
- Một node còn dùng key generation cũ sau khi các node khác đã cập nhật.
- Issuer publish key set rỗng hoặc thay đổi ngoài lịch.
- Có tín hiệu compromise nhưng verifier vẫn dùng key cũ.

Không đưa raw JWT, access token hoặc kid tùy ý vào metric label. Dùng issuer ID nội bộ và nhóm lỗi để tránh rò rỉ và cardinality cao.

## 18. Runbook xử lý sự cố

### Unknown kid tăng đột biến

1. Xác định issuer nào có unknown kid tăng.
2. Kiểm tra rotation event hoặc thay đổi JWKS đã được thông báo.
3. Xem refresh có thành công và key mới có xuất hiện trong JWKS không.
4. Kiểm tra request rate, IP/source pattern và số lượng kid khác nhau.
5. Bật cooldown/rate limit nếu có dấu hiệu flood.
6. Không bypass signature validation.
7. Nếu key mới hợp lệ, xác nhận tất cả RS instance đã nhận JWKS generation mới.

### JWKS endpoint không khả dụng

1. Kiểm tra DNS, TLS, egress và trạng thái issuer.
2. Ghi nhận cache age và lần refresh thành công cuối.
3. Xác định token dùng key đã cache hay kid mới.
4. Áp dụng stale policy; không xác minh được key mới thì từ chối token.
5. Kiểm tra compromise/suspension signal trước khi cho dùng stale key.
6. Khi endpoint phục hồi, refresh một lần có kiểm soát và xác minh key set.
7. Đo thời gian phục hồi và số request bị ảnh hưởng.

### Rotation gây 401 hàng loạt

1. Xác định token đang được ký bằng kid nào.
2. So sánh JWKS tại issuer với cache của các RS.
3. Kiểm tra key mới đã được publish trước khi signer chuyển chưa.
4. Kiểm tra ETag/304 và TTL có làm cache không cập nhật không.
5. Kiểm tra key cũ có bị gỡ trước overlap window không.
6. Khôi phục JWKS/rotation theo quy trình được issuer quản trị; không tự tạo key trust ngoài băng.
7. Kiểm thử lại token cũ và token mới trước khi đóng incident.

### Phát hiện private key compromise

1. Kích hoạt incident process và đánh dấu issuer/key compromised.
2. Ngừng ký bằng private key bị lộ.
3. Gỡ public key khỏi JWKS và phát tín hiệu invalidation khẩn cấp.
4. Bỏ stale allowance cho key đó.
5. Xoay sang key mới và publish theo quy trình khẩn cấp.
6. Đánh giá token/grant/session đã phát hành bằng key bị lộ.
7. Theo dõi các request có token ký bằng key cũ và lưu audit evidence an toàn.

## 19. Các lỗi triển khai thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Chuyển signer sang K_new trước khi publish public key | RS chưa có key để xác minh token mới. | Publish trước, chờ propagation rồi mới chuyển signer. |
| Gỡ K_old ngay khi có K_new | Token cũ còn hạn bị từ chối. | Duy trì overlap theo token lifetime và clock skew. |
| Giữ K_old vô thời hạn | Tiếp tục tin key không còn được issuer công bố. | Gỡ key sau overlap; có emergency removal. |
| Unknown kid luôn kích hoạt fetch | DoS và quá tải JWKS endpoint. | Single-flight, cooldown, rate limit và negative cache ngắn. |
| Negative cache quá dài | Key mới hợp lệ bị từ chối dai dẳng. | TTL ngắn, gắn cache generation và có refresh lại. |
| Cache chỉ theo kid | Lẫn key giữa issuer hoặc môi trường. | Namespace theo issuer, JWKS URI và environment. |
| Dùng stale key không giới hạn | Tin key đã bị gỡ hoặc compromise. | Stale maximum và emergency invalidation. |
| Ghi đè cache bằng JWKS response lỗi | Không xác minh được token hợp lệ hoặc cache bị phá. | Validate response rồi atomic replace. |
| Bỏ qua ETag/304 sai cách | Refresh lặp hoặc xóa cache nhầm. | Tuân thủ HTTP caching semantics. |
| Chấp nhận JWT dù không tìm được key | Bỏ qua bằng chứng chữ ký. | Từ chối khi không xác minh được chữ ký. |
| Lấy jku/x5u từ token để tải key | SSRF và key injection. | Chỉ dùng JWKS URI từ issuer trust configuration. |
| Dùng stale cache sau compromise signal | Tiếp tục tin chữ ký có thể do attacker tạo. | Emergency deny ưu tiên hơn availability. |

## 20. Checklist hoàn tất kiểm thử

Trước khi xác nhận triển khai JWKS cache/rotation, kiểm tra:

- [ ] Issuer và JWKS URI lấy từ trust configuration/metadata đã xác minh.
- [ ] Cache key bao gồm issuer và environment.
- [ ] Key selection kiểm tra kid, kty, use, key_ops và alg theo policy.
- [ ] Không fetch jku/x5u tùy ý từ JWT.
- [ ] Rotation publish key mới trước khi signer sử dụng.
- [ ] Overlap đủ cho token cũ còn hiệu lực và clock skew.
- [ ] Key cũ được gỡ sau overlap theo policy.
- [ ] Emergency key compromise vô hiệu hóa stale allowance.
- [ ] Unknown kid refresh có single-flight, cooldown và rate limit.
- [ ] Negative cache ngắn và có thể hết hiệu lực khi JWKS generation đổi.
- [ ] HTTP Cache-Control, ETag, Last-Modified và 304 được xử lý đúng.
- [ ] JWKS response được validate trước khi atomic replace.
- [ ] Outage behavior được xác định cho cache fresh, stale, miss và unknown kid.
- [ ] Multi-instance propagation và cache consistency đã được kiểm thử.
- [ ] Có metric/alert cho cache age, refresh failure, unknown kid và rotation propagation.
- [ ] Runbook có owner và đã diễn tập.
- [ ] Test fixture không dùng private key/token production và không log credential.

## 21. Nguyên tắc cần ghi nhớ

1. kid chỉ giúp chọn key trong JWKS của issuer đã tin cậy; nó không xác minh token.
2. Rotation an toàn cần publish key mới trước khi dùng và giữ key cũ trong overlap phù hợp.
3. Unknown kid cần refresh có giới hạn; nếu vẫn không có key hoặc chữ ký sai thì từ chối token.
4. Single-flight, cooldown, rate limit và negative cache ngắn ngăn unknown-kid request storm.
5. Stale cache chỉ được dùng trong cửa sổ được policy phê duyệt và không có compromise signal.
6. Không xác minh được key mới khi cache miss và JWKS endpoint lỗi thì phải từ chối token.
7. JWKS cache phải được namespace theo issuer và môi trường; kid không duy nhất toàn cục.
8. Response JWKS mới phải được validate trước khi thay cache; lỗi upstream không được phá cache tốt.
9. Emergency key compromise cần invalidation khẩn cấp và ưu tiên hơn stale availability.
10. Kiểm thử phải bao phủ nhiều node, HTTP cache semantics, rotation, unknown kid, outage và key compromise.

JWKS cache là một phần của cơ chế tin cậy chữ ký, không chỉ là tối ưu hiệu năng. Kiểm thử tốt phải chứng minh hệ thống nhận key mới đúng lúc, tiếp tục xác minh token cũ trong overlap hợp lệ, từ chối token dùng key không biết và xử lý outage theo policy rõ ràng. Không được đánh đổi việc xác minh chữ ký để che lỗi cache hoặc duy trì availability bằng mọi giá.
