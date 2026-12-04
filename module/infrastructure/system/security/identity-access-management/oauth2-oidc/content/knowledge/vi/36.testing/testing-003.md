# Code đã dùng, hết hạn hoặc đổi bằng verifier sai

Authorization code trong OAuth 2.0 là credential ngắn hạn, được cấp cho một authorization transaction và chỉ được đổi một lần tại token endpoint. Với public client như SPA hoặc mobile app, Proof Key for Code Exchange (PKCE) ràng buộc code với client đã khởi tạo giao dịch: client gửi `code_challenge` ở authorization request rồi gửi `code_verifier` tương ứng khi đổi code. Resource server không nhận authorization code; code chỉ được gửi đến token endpoint của đúng Authorization Server (AS).

Kiểm thử cần chứng minh ba thuộc tính cốt lõi: code hợp lệ được đổi đúng một lần; code hết hạn hoặc đã bị tiêu thụ bị từ chối; và verifier sai không thể đổi code thành token. Ngoài happy path, phải kiểm tra callback lặp, hai request đồng thời, redirect URI/client mismatch, retry sau timeout và việc AS xử lý trạng thái code nguyên tử trong môi trường nhiều node.

Trong module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**, bài này xây dựng chiến lược kiểm thử cho Authorization Code Flow, PKCE, access token và ID token. Module áp dụng cho web, mobile và dịch vụ; các ví dụ bên dưới là giao thức và pseudocode độc lập nền tảng, không phụ thuộc Java, Spring hay Spring Security.

## 1. Mô hình vòng đời authorization code

Một authorization code được AS tạo sau khi xử lý authorization request và, nếu cần, xác thực người dùng/consent. Code được gắn với client, redirect URI, authorization grant và PKCE challenge đã nhận. Client đổi code ở token endpoint bằng một POST qua back-channel.

```mermaid
sequenceDiagram
    participant C as OAuth/OIDC Client
    participant AS as Authorization Server
    participant API as Resource Server
    C->>C: Sinh state, nonce và code_verifier
    C->>C: Tính code_challenge bằng S256
    C->>AS: /authorize với client_id, redirect_uri, challenge
    AS->>AS: Xác thực request và lưu transaction
    AS-->>C: Redirect về callback với code + state
    C->>C: Kiểm tra state và transaction
    C->>AS: /token với code + redirect_uri + code_verifier
    AS->>AS: Kiểm tra code, client, redirect, expiry và PKCE
    AS->>AS: Tiêu thụ code đúng một lần
    AS-->>C: Access token và ID token nếu có OIDC
    C->>API: API request với access token đúng audience
    API-->>C: Response sau khi xác minh token và quyền
```

Authorization code phải có entropy đủ cao, thời hạn ngắn và không thể đoán. RFC 6749 yêu cầu code hết hạn nhanh; tài liệu khuyến nghị thời hạn không vượt quá 10 phút. Thời hạn thực tế do AS đặt và cần được kiểm thử theo cấu hình của môi trường.

Code thường gắn với:

- `client_id` đã khởi tạo authorization request.
- `redirect_uri` đã dùng trong authorization request và phải khớp khi token request yêu cầu.
- PKCE `code_challenge` nếu client đã gửi challenge.
- Grant, user/session, scope và resource đã được AS chấp thuận.
- Thời điểm phát hành và thời điểm hết hạn.
- Trạng thái chưa sử dụng/đã tiêu thụ.

Client phải coi code như secret dùng một lần. Không lưu code lâu dài, không ghi code vào log và không gửi code đến API/resource server.

## 2. Các trạng thái cần kiểm thử

Tùy implementation, AS có thể lưu code bằng record, opaque handle hoặc cấu trúc nội bộ khác. Về mặt hành vi, cần kiểm tra ít nhất các trạng thái:

| Trạng thái logic | Ý nghĩa | Kết quả khi đổi code |
|---|---|---|
| `ISSUED` | Code vừa được cấp, chưa hết hạn, chưa sử dụng | Có thể đổi nếu mọi binding hợp lệ |
| `CONSUMED` | Code đã được đổi thành công | Từ chối lần đổi tiếp theo |
| `EXPIRED` | Đã quá thời hạn AS chấp nhận | Từ chối |
| `REVOKED` | Grant/code bị thu hồi theo policy | Từ chối |
| `INVALID_BINDING` | Client, redirect URI hoặc PKCE không khớp | Từ chối |
| `UNKNOWN` | Code không tồn tại, sai issuer/environment hoặc không còn tra cứu được | Từ chối |

Đây là state model khái niệm. Không yêu cầu AS phải dùng đúng các tên trạng thái này. Bài kiểm thử quan sát response và audit evidence thay vì phụ thuộc schema nội bộ của nhà cung cấp.

## 3. Test fixture: tạo giao dịch độc lập cho mỗi ca

Mỗi ca kiểm thử nên có authorization transaction riêng. Vì code là one-time credential, dùng chung một code giữa nhiều test có thể làm kết quả phụ thuộc thứ tự chạy.

Một fixture tối thiểu cần:

- Test issuer/AS và token endpoint đã cấu hình cho môi trường test.
- Client registration dành riêng cho test, với loại client và phương thức xác thực phù hợp.
- Redirect URI chính xác đã đăng ký.
- `state` ngẫu nhiên cho từng transaction.
- PKCE verifier mới, challenge `S256` được tính từ verifier đó.
- `nonce` mới nếu test OIDC.
- Đồng hồ có thể điều khiển trong test AS hoặc cách cấu hình lifetime ngắn có kiểm soát.
- Khả năng đọc correlation ID/audit event đã redacted để xác nhận lý do từ chối.

Không dùng tài khoản thật, token production, client secret production hoặc dữ liệu cá nhân thật. Test nên tạo người dùng giả lập và dữ liệu cô lập, rồi thu hồi/xóa fixture sau khi hoàn tất.

### Sinh PKCE verifier và challenge

Theo RFC 7636, `code_verifier` là chuỗi ngẫu nhiên dài 43–128 ký tự từ tập unreserved. Với phương thức `S256`:

```text
code_challenge = BASE64URL_NO_PADDING(
    SHA256(ASCII(code_verifier))
)
```

Không dùng mật khẩu, timestamp, user ID hoặc chuỗi cố định làm verifier. Mỗi transaction cần verifier mới. Không log verifier hoặc đưa verifier vào URL.

Ví dụ dữ liệu test giả:

```text
transaction_id = tx-test-001
client_id      = native-test-client
redirect_uri   = https://client.test.example/callback
state          = random-state-for-this-test
nonce          = random-nonce-for-this-test
verifier       = (generated securely; never logged)
challenge      = BASE64URL(SHA256(ASCII(verifier)))
method         = S256
```

Các giá trị trên chỉ minh họa cấu trúc. Verifier thật phải được sinh bằng bộ sinh số ngẫu nhiên mật mã trong test harness.

## 4. Kiểm thử happy path: code hợp lệ đổi thành công

Happy path xác nhận toàn bộ binding hợp lệ trước khi kiểm tra các trường hợp lỗi.

Các bước:

1. Tạo transaction mới với client, redirect URI, state và PKCE verifier.
2. Gửi authorization request với `code_challenge` và `code_challenge_method=S256`.
3. Hoàn tất xác thực/consent trong test IdP hoặc dùng cơ chế test authorization được AS hỗ trợ.
4. Nhận callback có code và state.
5. Client xác minh state khớp transaction đang chờ.
6. Gửi token request với đúng code, client context, redirect URI và verifier gốc.
7. Xác minh AS trả token response thành công.
8. Nếu OIDC được yêu cầu, xác minh ID token theo OIDC Core: chữ ký, issuer, audience, thời hạn và nonce.
9. Gọi API test bằng access token đúng audience để xác nhận token được dùng đúng mục đích.
10. Gửi lại cùng code và xác nhận lần hai bị từ chối.

Kết quả mong đợi:

- Lần đổi đầu thành công và chỉ phát hành token một lần.
- Authorization code chuyển sang trạng thái đã tiêu thụ.
- Callback transaction được đánh dấu hoàn tất ở client.
- Token response không chứa dữ liệu ngoài scope/resource được cấp.
- Lần đổi code thứ hai không phát hành token mới.

## 5. Kiểm thử code đã dùng (authorization code replay)

Đây là test bắt buộc để chứng minh code one-time. Dùng một code vừa đổi thành công, gửi lại cùng code đến token endpoint với cùng client và verifier.

Ví dụ request rút gọn:

```http
POST /oauth2/token HTTP/1.1
Host: as.test.example
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&
client_id=native-test-client&
code=REDACTED_ALREADY_USED_CODE&
redirect_uri=https%3A%2F%2Fclient.test.example%2Fcallback&
code_verifier=REDACTED_VERIFIER
```

Kết quả mong đợi:

- AS từ chối grant đã được tiêu thụ, thường bằng `invalid_grant`.
- Không có access token hoặc refresh token mới được phát hành.
- Không tạo grant/session mới từ code cũ.
- Audit event có thể xác định code đã dùng/replay theo policy nhưng không ghi code thô.
- Response không tiết lộ quá nhiều chi tiết giúp dò trạng thái code của người dùng khác.

Không kiểm thử bằng cách gửi code production hoặc code của người dùng thật. Dùng code riêng cho ca replay và xác nhận code đã được đổi thành công trước đó.

### Kiểm thử xử lý nguyên tử

Một AS chạy nhiều instance phải bảo đảm hai request đồng thời dùng cùng code không thể cùng thành công. Thực hiện test đồng thời:

1. Tạo một code hợp lệ.
2. Tạo hai token request giống nhau, cùng code và verifier.
3. Gửi gần như đồng thời đến cùng token endpoint hoặc hai instance khác nhau.
4. Thu thập status/response của cả hai request bằng correlation ID.

Kết quả mong đợi: tối đa một request thành công; request còn lại bị từ chối. Nếu cả hai đều thành công, trạng thái consumed không được cập nhật nguyên tử hoặc có race giữa các node. Nếu cả hai đều thất bại, kiểm tra harness và AS logs để loại trừ lỗi fixture trước khi kết luận.

## 6. Kiểm thử code hết hạn

AS quản lý thời hạn authorization code. Đồng hồ local của browser/client không quyết định code còn hợp lệ hay không. Test cần kiểm tra hành vi tại thời điểm ngay trước và sau deadline do AS áp dụng.

### Cách tạo ca hết hạn

- Dùng test AS cho phép cấu hình code lifetime ngắn.
- Ưu tiên clock abstraction/fake clock trong test tích hợp AS để tiến thời gian có kiểm soát.
- Nếu chỉ có black-box test, chờ qua lifetime được công bố trong môi trường test; tránh thời gian chờ dài và flaky.
- Không sửa timestamp trong code hoặc token đã ký để giả lập hết hạn.

### Ma trận thời điểm

| Thời điểm đổi | Kết quả mong đợi |
|---|---|
| Trước deadline, trong clock skew policy | Code có thể được đổi nếu binding hợp lệ |
| Sau deadline | AS từ chối code hết hạn |
| Callback được mở lại sau khi code đã hết hạn | Client không tạo session; AS từ chối token request |
| Code hết hạn ở một node nhưng request đến node khác | Các node có cùng kết quả theo clock/state nhất quán |
| Code đã hết hạn nhưng cache còn record active | AS vẫn phải áp dụng expiry khi đổi code |

Clock skew cần được kiểm tra theo cấu hình AS. Không tự áp dụng tolerance rộng cho authorization code nếu AS không quy định. Nếu AS dùng expiry theo database/server time, test phải kiểm tra cùng semantics trên mọi instance.

## 7. Kiểm thử PKCE verifier sai

Test này xác nhận code không thể được đổi chỉ bằng việc biết authorization code. Dùng một transaction có verifier gốc `V1`, nhưng gửi verifier khác `V2` ở token request.

Điều kiện:

- Authorization request đã gửi challenge tính từ `V1` bằng `S256`.
- Token request gửi cùng authorization code và đúng client/redirect context.
- Token request dùng `V2`, không phải verifier gốc.
- `V2` có định dạng hợp lệ để test đúng lỗi mismatch, không phải lỗi cú pháp.

Kết quả mong đợi:

- AS từ chối token request, thường bằng `invalid_grant`.
- Không phát hành access token, refresh token hoặc ID token.
- Không tạo session ở client dựa trên response lỗi.
- Không có token response một phần hoặc credential rò rỉ trong body/log.
- Sự kiện từ chối được ghi nhận ở mức an toàn, không lưu verifier thô.

Không giả định mọi AS có cùng chính sách về trạng thái code sau một lần verifier sai. Một số implementation có thể giữ code chưa tiêu thụ để người dùng hợp lệ thử lại; implementation khác có thể vô hiệu hóa code sau một lần kiểm tra thất bại nhằm giảm cơ hội brute force. Test cần xác minh behavior theo hợp đồng AS, nhưng điều bắt buộc là verifier sai không được cấp token.

### Các biến thể verifier cần kiểm thử

- Verifier ngẫu nhiên khác nhưng đúng cú pháp và độ dài.
- Verifier bị cắt còn thiếu ký tự.
- Verifier có ký tự ngoài tập unreserved.
- Verifier bị percent-encode hoặc form-decode sai.
- Verifier được lấy từ transaction khác.
- Verifier bị ghi đè bởi lần đăng nhập song song.
- Verifier bị mất sau app restart hoặc browser callback.
- Client gửi sai `code_challenge_method` hoặc AS không thực thi `S256` theo policy.

Các ca sai cú pháp có thể được trả về dưới `invalid_request` thay vì `invalid_grant`. Phân biệt test format validation với test cryptographic mismatch.

## 8. Kiểm thử PKCE challenge và verifier cùng transaction

Một lỗi phổ biến ở client là lưu verifier theo một biến toàn cục, khiến hai giao dịch đăng nhập chồng lấn lấy nhầm verifier của nhau.

Kịch bản:

1. Bắt đầu transaction A với verifier `VA`, state `SA`, challenge `CA`.
2. Trước khi A callback, bắt đầu transaction B với verifier `VB`, state `SB`, challenge `CB`.
3. Hoàn tất callback A và đổi code A bằng `VA`.
4. Hoàn tất callback B và đổi code B bằng `VB`.
5. Hoán đổi verifier hoặc state giữa hai transaction để kiểm tra negative path.

Kết quả mong đợi:

- A chỉ dùng `VA`, B chỉ dùng `VB`.
- State của callback A không thể chọn verifier của B.
- Verifier sai transaction không đổi được code.
- Callback lặp hoặc transaction đã hoàn tất không được xử lý lại.

Client nên lưu transaction theo state/transaction ID với expiry và thao tác consume một lần, không dùng một slot `current_verifier` cho tất cả tab hoặc process.

## 9. Kiểm thử redirect URI và client binding

Authorization code phải được đổi trong đúng client context. Các test cần chứng minh code không thể được client khác hoặc redirect URI khác sử dụng.

| Biến thể | Thay đổi trong token request | Kết quả mong đợi |
|---|---|---|
| Client ID khác | Dùng client ID không phải client đã xin code | Từ chối |
| Client authentication khác | Dùng credential của client khác | Từ chối |
| Redirect URI khác host | Thay callback host | Từ chối |
| Redirect URI khác path | Thay callback path | Từ chối |
| Redirect URI khác scheme | `https` thành `http` hoặc đổi custom scheme | Từ chối |
| Redirect URI sai encoding | Encode/decode không đúng giá trị ban đầu | Từ chối |
| Issuer/environment khác | Gửi code staging đến production token endpoint | Từ chối |
| Code thuộc tenant/realm khác | Dùng code ở issuer/realm khác | Từ chối |

Không sửa redirect URI ở AS để mọi giá trị đều được chấp nhận nhằm làm test pass. Hãy kiểm tra chính xác registration và semantics so khớp của provider.

## 10. Kiểm thử state, nonce và callback replay

State và nonce bảo vệ các phần khác nhau của OIDC flow:

- `state` liên kết authorization response với transaction client đã khởi tạo, giúp phòng CSRF/login mix-up.
- `nonce` liên kết ID token với authentication request OIDC và giúp phát hiện ID token bị phát lại/gắn nhầm.
- PKCE verifier ràng buộc authorization code với client khởi tạo giao dịch.

Test cần bao gồm:

| Kịch bản | Kết quả mong đợi |
|---|---|
| Callback có state đúng | Client tiếp tục kiểm tra và đổi code |
| State bị sửa | Client từ chối callback trước token request |
| State thiếu khi flow yêu cầu | Client từ chối |
| State thuộc transaction khác | Client từ chối |
| Callback lặp sau khi hoàn tất | Không đổi code lần hai |
| ID token nonce đúng | Client tiếp tục xác minh các claim khác |
| ID token nonce sai/thiếu | Client từ chối ID token |
| Callback lỗi từ AS | Client xử lý error, không gửi token request với code rỗng |

Không dùng `state` làm verifier hoặc dùng nonce thay state. Test nên kiểm tra client từ chối callback sai trước khi token endpoint được gọi, đồng thời kiểm tra AS vẫn bảo vệ code độc lập.

## 11. Kiểm thử timeout và retry ở token endpoint

Một request đổi code có thể được AS xử lý thành công nhưng response bị mất do network timeout. Client không biết code đã được tiêu thụ hay chưa.

Kịch bản fault injection:

1. Client gửi token request hợp lệ.
2. Test proxy chuyển request đến AS.
3. AS xử lý và phát token, nhưng proxy drop response trước khi client nhận.
4. Client gặp timeout.
5. Kiểm tra client không tự động gửi lại cùng code vô hạn.
6. Kiểm tra cách phục hồi theo provider semantics: tra correlation ID nếu có, hoặc khởi tạo authorization transaction mới khi trạng thái không thể xác nhận.

Kết quả mong đợi:

- Client không tạo phiên khi chưa nhận và xác minh token response.
- Client không giả định timeout đồng nghĩa AS chưa xử lý.
- Không có nhiều token response/grant được tạo từ cùng code.
- Nếu retry code cũ bị từ chối, client chuyển sang flow phục hồi an toàn.

Không bật retry tự động cho POST token request chứa authorization code nếu chưa có cơ chế idempotency được AS công bố. HTTP 5xx/connection reset cũng không chứng minh code còn sử dụng được.

## 12. Kiểm thử AS chạy nhiều node

AS phân tán cần chia sẻ trạng thái code hoặc dùng cơ chế đảm bảo one-time use xuyên node. Nếu mỗi node lưu code state độc lập, cùng code có thể được chấp nhận ở nhiều node.

Test topology:

```mermaid
flowchart LR
    C[Test Client] --> LB[Load Balancer]
    LB --> A[AS Node A]
    LB --> B[AS Node B]
    A --> S[(Shared grant/code state)]
    B --> S
```

Các ca cần chạy:

- Xin code qua node A, đổi code qua node B.
- Đổi code lần đầu qua node A, replay qua node B.
- Gửi hai request đồng thời, cố định một request đến mỗi node.
- Restart node giữa lúc code được phát hành và đổi.
- Làm chậm replication hoặc mô phỏng cache stale nếu kiến trúc có cache.
- Kiểm tra database transaction/atomic consume khi hai node cùng truy cập.

Kết quả mong đợi: mọi node nhìn thấy cùng trạng thái code đã tiêu thụ/hết hạn. Tối đa một token request thành công cho một code. Nếu shared store unavailable, AS áp dụng fail policy rõ ràng; không bỏ kiểm tra one-time để tăng availability.

## 13. Kiểm thử thời hạn và clock skew

Authorization code expiry do AS quyết định. Kiểm thử cần bao gồm:

- Code vừa được cấp và đổi ngay.
- Code được giữ đến sát deadline.
- Code được đổi ngay sau deadline.
- Client và AS lệch đồng hồ nhưng AS clock vẫn là nguồn quyết định.
- Các AS node có clock drift khác nhau.
- Code hết hạn nhưng record vẫn tồn tại trong storage/cache.

Không dùng `sleep` dài trong unit test nếu có thể điều khiển clock. Với end-to-end test, dùng lifetime test ngắn được cấu hình ở môi trường cô lập và chờ theo deadline có giới hạn. Không thay đổi thời gian production để chạy test.

Kiểm tra riêng các claim thời gian của ID/access token sau khi code được đổi. Lỗi `exp` của JWT ở resource server không phải cùng lỗi với authorization code hết hạn ở token endpoint, dù hệ thống có thể dùng cùng một mã lỗi nội bộ.

## 14. Kiểm thử bảo mật ở AS: code không được cấp token khi binding sai

Ngoài response status, cần xác minh không có side effect không mong muốn:

- Không phát access token.
- Không phát refresh token.
- Không phát ID token.
- Không tạo session/grant mới.
- Không ghi token vào cache hoặc response phụ.
- Không cho phép code sai binding được đổi qua endpoint khác.
- Không lộ code/verifier trong error description hoặc log.
- Không cho phép brute force verifier với rate không giới hạn.

Với sai verifier, test nên xác minh AS không phát token. Hành vi tiêu thụ code sau một lần thử sai phải theo implementation/provider contract và được ghi nhận; không tự giả định mọi AS phải giữ hay hủy code ở tình huống này.

## 15. Kiểm thử client: callback chỉ được xử lý một lần

Client cũng có trách nhiệm ngăn callback replay hoặc gửi nhiều token request. Các trạng thái transaction có thể là:

| Trạng thái client | Ý nghĩa |
|---|---|
| `PENDING` | Đã mở authorization request, chờ callback |
| `CALLBACK_RECEIVED` | Callback đã nhận và state được kiểm tra |
| `EXCHANGING` | Đang đổi code, handler khác không được đổi lại |
| `COMPLETED` | Đã nhận/xác minh token response |
| `FAILED` | Giao dịch thất bại và không thể tiếp tục dùng credential cũ |
| `EXPIRED` | Transaction quá hạn |

Chuyển từ `PENDING` sang `EXCHANGING` nên là thao tác nguyên tử. Nếu hai handler nhận cùng callback, chỉ một handler được quyền thực hiện token request. Sau khi hoàn tất hoặc lỗi không thể phục hồi, transaction được tiêu thụ/xóa theo policy.

Với mobile, kiểm thử app link/deep link được hệ điều hành gửi lại sau app restart. Với browser, kiểm thử refresh trang callback, back/forward, nhiều tab và nhiều cửa sổ. Với BFF, kiểm thử callback route được gửi hai lần qua load balancer.

## 16. Ví dụ pseudocode cho token endpoint test

Pseudocode dưới đây minh họa ý tưởng kiểm thử, không gắn với framework cụ thể:

```text
test("valid code can be redeemed once"):
    tx = create_authorization_transaction(
        client = test_client,
        redirect_uri = registered_redirect,
        pkce_method = "S256"
    )
    code = complete_authorization_and_get_code(tx)

    first = redeem(code, tx.client, tx.redirect_uri, tx.verifier)
    assert first.success
    assert first.access_token_exists

    second = redeem(code, tx.client, tx.redirect_uri, tx.verifier)
    assert second.failure
    assert second.oauth_error == "invalid_grant"
    assert second.issued_token_count == 0
```

```text
test("wrong PKCE verifier never yields tokens"):
    tx = create_authorization_transaction(pkce_method = "S256")
    code = complete_authorization_and_get_code(tx)
    wrong_verifier = generate_new_valid_verifier()

    response = redeem(
        code,
        tx.client,
        tx.redirect_uri,
        wrong_verifier
    )

    assert response.failure
    assert response.access_token_absent
    assert response.refresh_token_absent
    assert response.id_token_absent
```

```text
test("expired code is rejected"):
    tx = create_authorization_transaction()
    code = complete_authorization_and_get_code(tx)
    test_clock.advance(code_lifetime + safety_margin)

    response = redeem(code, tx.client, tx.redirect_uri, tx.verifier)
    assert response.failure
    assert response.oauth_error == "invalid_grant"
```

Trong test thật, `create_authorization_transaction`, `redeem` và `test_clock` là fixture/harness của môi trường. Không đưa verifier hoặc code vào output khi assertion thất bại; báo transaction ID và correlation ID đã redacted.

## 17. Ma trận kiểm thử tổng hợp

| ID | Tình huống | Thay đổi so với happy path | Kết quả mong đợi |
|---|---|---|---|
| AC-01 | Code hợp lệ | Không thay đổi | Token được cấp một lần |
| AC-02 | Code đã dùng | Gửi lại code sau thành công | Từ chối, không cấp token |
| AC-03 | Code hết hạn | Đổi sau expiry | Từ chối |
| AC-04 | Code không tồn tại | Dùng code ngẫu nhiên | Từ chối, không tiết lộ thông tin quá mức |
| AC-05 | Client ID sai | Dùng client khác | Từ chối |
| AC-06 | Redirect URI sai | Thay scheme/host/path | Từ chối |
| AC-07 | PKCE verifier sai | Verifier hợp lệ về cú pháp nhưng không khớp challenge | Từ chối, không cấp token |
| AC-08 | PKCE verifier thiếu | Bỏ verifier khi transaction yêu cầu PKCE | Từ chối |
| AC-09 | PKCE verifier malformed | Sai độ dài/ký tự | Từ chối theo validation policy |
| AC-10 | Transaction mismatch | Code A với verifier B | Từ chối |
| AC-11 | State mismatch | Callback state sai | Client từ chối trước token request |
| AC-12 | Nonce mismatch | ID token nonce sai | Client từ chối ID token |
| AC-13 | Callback replay | Gửi callback lần hai | Không gửi token request lần hai |
| AC-14 | Concurrent redemption | Hai request cùng code | Tối đa một request thành công |
| AC-15 | Cross-node replay | Đổi ở node A, replay ở node B | Node B từ chối |
| AC-16 | Timeout after commit | Drop token response sau AS xử lý | Client không retry mù hoặc tạo session giả |
| AC-17 | Code staging sang production | Sai issuer/environment | Từ chối |
| AC-18 | AS clock drift | Node có thời gian lệch | Kết quả theo policy thống nhất, có telemetry |
| AC-19 | Code bị revoke | Thu hồi grant trước token exchange | Từ chối |
| AC-20 | Client auth mismatch | Sai phương thức/credential confidential client | Từ chối phù hợp, không phát token |

Mỗi ca cần lưu: test ID, môi trường, client type, thời điểm, correlation ID, HTTP status, OAuth error đã redacted, kết quả token issuance và log assertion. Không lưu credential thật.

## 18. Test oracle: xác định kết quả đúng

Một test chỉ kiểm tra HTTP 400 có thể chưa đủ. Test oracle cần xác định cả response và side effect.

### Với ca thành công

- Response theo schema token endpoint.
- `token_type`, `expires_in`, `scope` phù hợp với policy.
- Access token có audience đúng nếu có thể xác minh trong test.
- ID token được xác minh theo OIDC nếu `openid` được yêu cầu.
- Code không thể được đổi lần nữa.

### Với ca thất bại

- Không có token mới được cấp.
- Không tạo session/grant ngoài ý muốn.
- Error code phù hợp với protocol/provider contract; không phụ thuộc error description riêng tư.
- Client không tiếp tục vào trạng thái authenticated.
- Audit/log đủ để điều tra nhưng không chứa code, verifier hoặc token thô.
- Thất bại không làm lộ sự tồn tại của code thuộc người dùng/client khác quá mức cần thiết.

Với một số negative case, provider có thể dùng error mapping khác nhau. Test cần tách yêu cầu giao thức bắt buộc (không cấp token) khỏi chi tiết implementation (mã lỗi cụ thể, code có bị tiêu thụ sau verifier sai hay không).

## 19. Kiểm thử logging và bảo vệ dữ liệu

Authorization code, PKCE verifier, access token, refresh token, ID token và session cookie đều là dữ liệu nhạy cảm. Test nên kiểm tra chúng không xuất hiện trong:

- Application log, reverse proxy log và API gateway access log.
- Analytics, telemetry labels và tracing baggage.
- Crash report, mobile diagnostic bundle hoặc browser console.
- Error page, exception message hoặc support ticket.
- URL được lưu trong browser history/referrer.
- CI test output và artifact công khai.

Nên ghi transaction ID, correlation ID, client ID, issuer/environment, grant type, timestamp và error category. Nếu cần đối chiếu một credential, dùng fingerprint một chiều được bảo vệ hoặc identifier do AS cấp; không ghi token/code thô.

## 20. Lỗi thường gặp khi viết test

| Lỗi kiểm thử | Vì sao không đáng tin | Cách cải thiện |
|---|---|---|
| Dùng cùng code cho nhiều test | Test trước có thể đã tiêu thụ code | Tạo transaction/code riêng cho mỗi test |
| Chỉ kiểm tra status 400 | Có thể AS vẫn tạo side effect hoặc response sai schema | Xác minh không phát token/grant và audit state |
| Dùng verifier sai cú pháp để test mismatch | Test có thể chỉ kiểm tra format validation | Dùng verifier hợp lệ nhưng không khớp challenge |
| Dùng sleep dài cho expiry | Test chậm và flaky | Fake clock hoặc lifetime test ngắn có kiểm soát |
| Kiểm tra expiry bằng đồng hồ client | AS mới là bên quyết định code còn hợp lệ | Điều khiển/quan sát clock AS |
| Bỏ concurrency test | Race có thể chỉ xuất hiện khi nhiều node | Gửi request đồng thời qua nhiều node |
| Bật retry HTTP mặc định | Code có thể bị đổi hai lần | Tắt retry hoặc dùng semantics idempotency được AS hỗ trợ |
| Log code/verifier khi fail | Test artifact trở thành nơi rò rỉ credential | Redact và log transaction/correlation ID |
| Giả định verifier sai luôn tiêu thụ code | Hành vi này phụ thuộc AS implementation/policy | Test và ghi rõ contract, nhưng luôn xác nhận không phát token |
| Chỉ test happy path | Không phát hiện replay, expiry hoặc PKCE bypass | Dùng ma trận positive/negative/concurrency/fault |
| Chạy test trên production | Có thể ảnh hưởng người dùng và tạo credential thật | Dùng tenant/client/user test cô lập |

## 21. Quy trình điều tra khi test thất bại

Khi một test trả kết quả ngoài mong đợi:

1. Xác nhận fixture tạo đúng client, issuer, redirect URI và grant type.
2. Xác nhận code thuộc transaction test hiện tại và chưa bị test khác dùng.
3. Kiểm tra thứ tự authorization request, callback và token request.
4. Kiểm tra PKCE challenge method và verifier trong memory/test harness mà không in giá trị ra log.
5. Kiểm tra clock AS, expiry và môi trường node xử lý.
6. Kiểm tra proxy, gateway hoặc HTTP client có retry/redirect request không.
7. Tra correlation ID ở AS để biết code đã được tiêu thụ hay bị từ chối ở bước nào.
8. Kiểm tra side effect token/grant/session.
9. Chạy lại với fixture mới sau khi đã hiểu nguyên nhân; không tái sử dụng code cũ để “xác nhận”.
10. Ghi kết quả, phạm vi ảnh hưởng và bằng chứng đã redacted.

Nếu test chứng minh AS cấp token khi verifier sai, code đã dùng hoặc code hết hạn, đó là lỗi bảo mật cần chặn release. Nếu test chỉ thất bại do fixture sai hoặc clock không đồng bộ, sửa test harness và chạy lại bằng transaction mới.

## 22. Checklist trước khi phát hành

### Authorization Server

- Code có entropy cao, lifetime ngắn và gắn với client/redirect/grant không?
- Code chỉ được tiêu thụ một lần bằng thao tác nguyên tử không?
- Hai request đồng thời hoặc đi qua hai node có thể cùng đổi code không?
- AS có từ chối code hết hạn, đã dùng, revoked hoặc sai client không?
- PKCE `S256` có được thực thi cho public client theo policy không?
- Verifier sai có luôn bị từ chối và không phát token không?
- Redirect URI có được so khớp theo registration không?
- Error/log có tránh tiết lộ code hoặc verifier không?

### Client

- Mỗi transaction có state, nonce và verifier riêng không?
- Callback có kiểm tra state và được xử lý một lần không?
- Verifier có được lấy từ đúng transaction sau callback không?
- Token request có đúng client, issuer, redirect URI và `grant_type` không?
- Có tắt retry mù cho one-time authorization code không?
- Timeout sau token request có được xử lý mà không tạo session giả không?
- Token chỉ được lưu sau khi response và ID token (nếu có) được xác minh không?

### Test suite và vận hành

- Có test happy path, replay, expiry, wrong verifier, wrong client và redirect mismatch không?
- Có test state/nonce mismatch và callback replay không?
- Có test concurrency, multi-node và timeout after commit không?
- Có test clock drift và code expiry boundary không?
- Có xác minh side effect và token issuance, không chỉ status code không?
- Test data được cô lập và tự dọn không?
- Log/tracing/artifact đã được kiểm tra để không chứa credential không?
- Có lưu correlation ID, test ID và bằng chứng đã redacted không?

## 23. Tài liệu chuẩn nên tham khảo

- **OAuth 2.0 – RFC 6749:** Authorization Code Grant, token endpoint, authorization code lifetime và one-time use.
- **Proof Key for Code Exchange (PKCE) – RFC 7636:** `code_verifier`, `code_challenge`, `S256` và kiểm tra verifier.
- **OAuth 2.0 Security Best Current Practice – RFC 9700:** khuyến nghị bảo vệ authorization code, public client và PKCE.
- **OpenID Connect Core 1.0:** state, nonce, ID token và xác minh authentication response.
- **OAuth 2.0 for Native Apps – RFC 8252:** Authorization Code + PKCE và external user-agent cho ứng dụng native.
- **OAuth 2.0 Threat Model and Security Considerations – RFC 6819:** các mối đe dọa OAuth nền tảng; dùng cùng các best practice hiện hành.

Kiểm thử authorization code cần chứng minh code hợp lệ chỉ đổi được một lần, code hết hạn hoặc sai binding bị từ chối, và verifier sai không bao giờ tạo token. Hãy tạo transaction riêng cho từng ca, kiểm tra cả response lẫn side effect, chạy concurrency/multi-node test và mô phỏng timeout sau khi AS đã xử lý. Khi code hoặc token có trạng thái không chắc chắn, không retry mù; dùng correlation ID để điều tra và khởi tạo authorization flow mới theo policy.
