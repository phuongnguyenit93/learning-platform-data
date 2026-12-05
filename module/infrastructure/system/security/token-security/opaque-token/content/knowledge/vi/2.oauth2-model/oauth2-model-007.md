# Refresh token trong mô hình OAuth 2.0

Trong OAuth 2.0, **refresh token** là thông tin xác thực do **Authorization Server** cấp cho client để yêu cầu **access token mới** khi access token hiện tại hết hạn hoặc không còn phù hợp. Nhờ đó, ứng dụng có thể duy trì quyền truy cập đã được người dùng cho phép mà không bắt người dùng đăng nhập hay thực hiện lại luồng cấp quyền sau mỗi vài phút.

Trong hệ thống sử dụng **opaque access token**, refresh token có vai trò đặc biệt rõ: client gửi access token đến **Resource Server (API)**, còn Resource Server có thể gọi **token introspection** để xác minh hiệu lực access token. Khi cần làm mới, **client chỉ gửi refresh token đến token endpoint của Authorization Server**. Resource Server không cần và không nên nhận refresh token.

Refresh token là một credential nhạy cảm, thường sống lâu hơn access token và có thể đổi lấy nhiều access token mới. Vì vậy, lợi ích về trải nghiệm người dùng luôn đi kèm yêu cầu quản lý thời hạn, giới hạn scope/audience, thu hồi, lưu trữ an toàn, chống sử dụng lại và xử lý sự cố chặt chẽ.

## 1. Refresh token giải quyết vấn đề gì?

Nếu access token có thời hạn rất dài, một token bị lộ có thể được sử dụng trong thời gian dài. Nếu access token có thời hạn rất ngắn nhưng không có cơ chế làm mới, người dùng phải đăng nhập lại thường xuyên. OAuth 2.0 giải quyết mâu thuẫn này bằng cách tách hai credential với hai mục đích:

| Thuộc tính | Access token | Refresh token |
|---|---|---|
| Công dụng | Chứng minh quyền gọi Resource Server | Yêu cầu Authorization Server cấp access token mới |
| Nơi gửi đến | API/resource endpoint | Token endpoint của Authorization Server |
| Bên xác minh | Resource Server, trực tiếp hoặc qua introspection | Authorization Server |
| Thời hạn thường gặp | Ngắn, ví dụ 5–15 phút tùy chính sách | Có thể dài hơn, kèm hạn tuyệt đối hoặc thời gian không hoạt động |
| Phạm vi sử dụng | Theo audience và scope của access token | Gắn với client, phiên/grant, phạm vi quyền đã cấp và chính sách AS |
| Khi lộ | Có thể bị dùng để gọi API cho đến khi hết hạn hoặc bị thu hồi | Có thể bị dùng để xin tiếp access token mới, nên tác động tiềm tàng lớn hơn |
| Định dạng | Có thể là opaque token hoặc JWT | Thường là chuỗi opaque; OAuth 2.0 không bắt buộc định dạng cụ thể |

**Ví dụ:** ứng dụng quản lý đơn hàng nhận access token có hạn 10 phút và refresh token được quản lý theo phiên đăng nhập. Sau 10 phút, client có thể gửi refresh token đến Authorization Server để xin access token mới mà không hiện màn hình đăng nhập, miễn refresh token vẫn hợp lệ và chính sách cho phép. Các con số thời hạn chỉ là ví dụ, **không phải giá trị cố định của OAuth 2.0**.

Refresh token không phải mật khẩu của người dùng, cũng không phải quyền truy cập vô hạn. Authorization Server có thể từ chối làm mới khi phiên bị chấm dứt, người dùng đã thu hồi đồng ý, client không còn được phép hoặc refresh token đã hết hạn/bị thu hồi.

## 2. Refresh token nằm ở đâu trong luồng OAuth 2.0?

Refresh token thường xuất hiện sau một luồng cấp quyền như **Authorization Code + PKCE**, nếu Authorization Server quyết định cấp refresh token cho client. Không phải mọi luồng OAuth 2.0 đều cấp refresh token; chẳng hạn, với **client credentials grant**, thông thường client có thể tự xác thực để xin access token mới nên không cần refresh token.

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant C as Client
    participant A as Authorization Server
    participant R as Resource Server (API)
    U->>C: Đăng nhập và đồng ý cấp quyền
    C->>A: Authorization Code + PKCE (các bước cấp quyền)
    A-->>C: access_token AT1, refresh_token RT1 (nếu được cấp)
    C->>R: API request + Bearer AT1
    R->>A: Introspection AT1 (nếu AT1 là opaque và API cần tra cứu)
    A-->>R: active, scope, aud, exp...
    R-->>C: Dữ liệu được phép truy cập
    Note over C: AT1 hết hạn hoặc sắp hết hạn
    C->>A: POST /token, grant_type=refresh_token, RT1
    A->>A: Xác minh RT1, client, grant, chính sách
    A-->>C: access_token AT2 và có thể refresh_token RT2
    C->>R: API request + Bearer AT2
    R->>A: Introspection AT2 nếu cần
    A-->>R: Trạng thái và quyền của AT2
    R-->>C: Kết quả API
```

Hai ranh giới cần ghi nhớ:

1. **Refresh token chỉ làm việc với Authorization Server.** Không đặt refresh token vào header `Authorization: Bearer ...` khi gọi API nghiệp vụ.
2. **Làm mới token và introspection là hai thao tác khác nhau.** Refresh token grant cấp access token mới; introspection cho Resource Server biết một token đang được kiểm tra có hợp lệ và mang metadata gì.

Resource Server không cần biết client đã dùng refresh token nào để có access token mới. Nó chỉ cần xác minh access token đang được sử dụng, bao gồm `active`, `aud`, `scope` và các điều kiện ủy quyền của request.

## 3. Gọi token endpoint bằng refresh token grant

OAuth 2.0 định nghĩa refresh token grant bằng `grant_type=refresh_token`. Client gửi request `POST` đến token endpoint qua **HTTPS**; các tham số nằm trong body `application/x-www-form-urlencoded`.

Ví dụ với **confidential client** có thể xác thực bằng HTTP Basic (credential trong ví dụ chỉ là placeholder):

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <base64-client-id-and-secret>
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=<RT1>
```

Ví dụ phản hồi thành công, khi Authorization Server áp dụng **refresh token rotation**:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opaque-access-token-AT2",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read orders:write",
  "refresh_token": "opaque-refresh-token-RT2"
}
```

Ý nghĩa các trường:

- `access_token`: token mới để client gửi tới API; trong ví dụ này là opaque token.
- `token_type`: cách trình bày token, thường là `Bearer`.
- `expires_in`: thời hạn sử dụng **access token** tính bằng giây kể từ lúc cấp.
- `scope`: phạm vi quyền access token mới; có thể khác phạm vi ban đầu nếu yêu cầu và chính sách hợp lệ.
- `refresh_token`: token làm mới mới, **có thể có hoặc không** tùy chính sách của Authorization Server. Khi có rotation, client phải thay token cũ bằng token mới một cách an toàn.

**Không suy ra hạn của refresh token từ `expires_in`.** RFC 6749 không quy định một trường thời hạn refresh token phổ quát trong phản hồi như `expires_in` của access token. Một số nền tảng cung cấp metadata riêng, ví dụ hạn tuyệt đối hoặc thời gian không hoạt động; cần đọc đúng hợp đồng của nhà cung cấp.

**Public client** (ví dụ ứng dụng di động hoặc ứng dụng chạy trong trình duyệt) không có khả năng giữ `client_secret` bí mật như backend. Nó sử dụng phương pháp nhận diện và xác thực được Authorization Server hỗ trợ, đồng thời cần cơ chế bảo vệ refresh token phù hợp; không chèn một `client_secret` cố định vào mã client và gọi đó là confidential client. PKCE bảo vệ luồng authorization code, nhưng **không thay thế** biện pháp bảo vệ refresh token sau khi token đã được cấp.

Client có thể yêu cầu `scope` hẹp hơn trong một số trường hợp; Authorization Server không được dùng refresh grant để tự động nâng quyền vượt quá phạm vi được phép ban đầu. Tương tự, việc xin access token cho resource/audience khác phải tuân theo phạm vi grant và chính sách của Authorization Server, không phải chỉ thay giá trị `aud` theo ý client.

## 4. Vòng đời refresh token

Một refresh token thường trải qua các trạng thái dưới đây:

| Trạng thái | Diễn giải | Hành vi Authorization Server |
|---|---|---|
| Được cấp (`active`) | Token mới, thuộc một client/grant và còn trong thời hạn | Có thể cho làm mới khi các điều kiện khác đạt |
| Đã dùng và được thay (`consumed`/`rotated`) | Token cũ đã đổi lấy token mới trong cơ chế rotation | Không chấp nhận dùng lại; ghi nhận quan hệ trong token family |
| Hết hạn (`expired`) | Vượt hạn tuyệt đối hoặc hạn không hoạt động | Từ chối refresh grant |
| Bị thu hồi (`revoked`) | Người dùng, client hoặc quản trị viên đã kết thúc quyền/phiên | Từ chối refresh grant |
| Bị nghi ngờ lộ (`compromised`) | Phát hiện replay hoặc dấu hiệu đánh cắp | Từ chối và có thể vô hiệu hóa cả token family/phiên |

Authorization Server có thể áp dụng **hai giới hạn thời gian độc lập**:

- **Thời hạn tuyệt đối:** ví dụ phiên refresh chỉ được duy trì tối đa 7 ngày kể từ lần cấp ban đầu. Rotation không tự động khiến phiên được gia hạn vô hạn nếu chính sách đặt hạn tuyệt đối.
- **Thời gian không hoạt động:** ví dụ refresh token/grant hết hiệu lực nếu không được sử dụng hợp lệ trong 24 giờ. Hoạt động hợp lệ có thể làm mới mốc inactivity theo chính sách.

Cần phân biệt **đăng nhập lại** với **refresh**: khi refresh token hết hạn hoặc bị vô hiệu hóa, client phải thực hiện lại cơ chế cấp quyền được hỗ trợ; không thể mặc định rằng việc sở hữu access token cũ cho phép tạo refresh token mới.

## 5. Refresh token rotation và phát hiện replay

**Rotation** là cơ chế cấp một refresh token mới sau mỗi lượt làm mới hợp lệ và vô hiệu hóa refresh token vừa sử dụng. Thay vì giữ `RT1` dùng nhiều lần, hệ thống hình thành chuỗi token của cùng một authorization grant (thường gọi là **token family**):

```text
RT1 --refresh hop le--> AT2 + RT2
RT1: consumed

RT2 --refresh hop le--> AT3 + RT3
RT2: consumed

RT1 hoac RT2 bi dung lai --> replay bi nghi ngo
                             --> tu choi + xu ly token family
```

Rotation **giảm thời gian sử dụng lại một refresh token đã cũ** và giúp nhận diện tình huống hai bên cùng cầm một token. Giả sử kẻ tấn công đã sao chép `RT1`, còn client hợp lệ vừa đổi `RT1` lấy `RT2`. Khi kẻ tấn công thử dùng `RT1` lần nữa, Authorization Server nhận thấy token đã được tiêu thụ. Ngược lại, nếu kẻ tấn công dùng `RT1` trước, yêu cầu hợp lệ của client sau đó cũng có thể là lượt replay bị phát hiện. Server thường không thể chắc chắn bên nào là người hợp lệ chỉ từ việc token bị dùng lại.

Khi phát hiện replay, chính sách an toàn thường là **thu hồi refresh token đang hoạt động trong cùng family hoặc vô hiệu hóa phiên liên quan**, ghi nhận sự kiện và yêu cầu cấp quyền lại. Không thể chỉ xóa bản ghi `RT1` sau rotation nếu hệ thống còn cần nhận diện việc `RT1` bị dùng lại; nên lưu tối thiểu trạng thái/quan hệ của token cũ trong thời gian phù hợp.

RFC 9700 (OAuth 2.0 Security Best Current Practice) yêu cầu các Authorization Server sử dụng **refresh token rotation hoặc sender-constrained refresh token** để phát hiện việc sử dụng lại refresh token ở **public client**. Sender-constrained token ràng buộc việc sử dụng token với bằng chứng sở hữu khóa, chẳng hạn cơ chế DPoP được triển khai đúng cách; lựa chọn cụ thể tùy loại client và mô hình đe dọa. Rotation và sender constraint có thể được kết hợp nhưng giải quyết rủi ro theo các cách khác nhau.

### 5.1. Tránh race condition khi refresh đồng thời

Nếu nhiều request cùng thấy access token hết hạn, chúng có thể đồng loạt dùng `RT1`:

```text
Request A: refresh(RT1) -> thành công, nhận RT2
Request B: refresh(RT1) -> dùng lại RT1 đã consumed
```

Nếu Authorization Server xử lý replay nghiêm ngặt, request B có thể khiến cả phiên bị thu hồi dù không có tấn công. Để phòng tránh:

1. **Client dùng single-flight refresh:** ở cùng một phiên, chỉ một tác vụ gọi refresh; các request còn lại chờ kết quả và tái sử dụng access token mới.
2. **Ghi refresh token mới theo cách nguyên tử:** khi nhận `RT2`, cập nhật kho lưu trữ an toàn mà không để các luồng khác tiếp tục đọc `RT1`.
3. **Server chuyển trạng thái RT1 và phát hành RT2 trong giao dịch nguyên tử:** không cho hai yêu cầu song song cùng tiêu thụ `RT1` thành công.
4. Nếu cần chính sách chấp nhận request trùng lặp trong một cửa sổ rất ngắn, phải thiết kế riêng với kiểm soát rủi ro replay; không mặc định cho phép sử dụng lại token cũ tùy ý.

Đặc biệt trong hệ thống nhiều instance, cơ chế khóa phân tán hoặc giao dịch dữ liệu cần giữ được tính nhất quán của trạng thái refresh token.

## 6. Scope, audience và quyền khi làm mới

Một refresh token gắn với **authorization grant** đã cấp cho một client và các tài nguyên được đồng ý truy cập. Refresh không phải cách để vượt qua quy trình cấp quyền mới.

Giả sử người dùng đồng ý cho `web-client` quyền `orders:read` đối với `Orders API`. Authorization Server cấp `RT1` cho grant này.

| Yêu cầu làm mới | Hành vi phù hợp |
|---|---|
| Xin access token mới với `orders:read` cho `Orders API` | Có thể chấp nhận nếu grant và RT vẫn hợp lệ |
| Xin `orders:read orders:write` khi grant ban đầu chỉ có `orders:read` | Từ chối hoặc chỉ cấp phạm vi đã được cho phép; không tự nâng quyền |
| Xin audience `Payments API` khi grant chỉ áp dụng cho `Orders API` | Không cấp quyền mới ngoài các resource đã được đồng ý/cấu hình |
| Tài khoản bị khóa hoặc grant bị thu hồi | Từ chối refresh, ngay cả khi RT chưa đến hạn theo đồng hồ |

Với **opaque access token**, Authorization Server có thể lưu scope/audience và cung cấp chúng qua introspection. Resource Server phải kiểm tra audience đúng API, scope đúng thao tác và **quyền nghiệp vụ trên tài nguyên cụ thể**. `active: true` không có nghĩa người gọi có mọi quyền; `scope` cũng không đồng nghĩa với quyền sở hữu từng đơn hàng.

Nếu chính sách quyền thay đổi trong thời gian refresh token còn hiệu lực, Authorization Server cần có quy tắc rõ ràng: từ chối refresh, giảm scope hoặc yêu cầu cấp quyền lại tùy mức độ thay đổi. Không nên sao chép mù quáng claims cũ sang access token mới khi grant đã bị sửa hay thu hồi.

## 7. Thu hồi refresh token và ảnh hưởng tới access token

Refresh token có thể bị thu hồi khi người dùng đăng xuất, quản trị viên khóa phiên, ứng dụng bị gỡ quyền, phát hiện token bị lộ hoặc theo yêu cầu bảo mật. RFC 7009 định nghĩa **token revocation endpoint** cho phép client yêu cầu thu hồi token.

Ví dụ minh họa (client xác thực khi được yêu cầu):

```http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.test
Authorization: Basic <base64-client-id-and-secret>
Content-Type: application/x-www-form-urlencoded

token=<refresh-token>&token_type_hint=refresh_token
```

Authorization Server có thể trả `200 OK` cho yêu cầu thu hồi được xử lý, kể cả khi token không còn hợp lệ hoặc không tồn tại; client không thể dựa vào phản hồi này để thăm dò trạng thái token bất kỳ. Việc thu hồi các token liên quan phụ thuộc chính sách và khả năng hỗ trợ của Authorization Server.

**Phân biệt hai kết quả quan trọng:**

- **Thu hồi refresh token** ngăn việc dùng nó để tạo access token mới.
- **Access token đã phát hành trước đó** không nhất thiết bị vô hiệu ngay chỉ vì refresh token bị thu hồi. Access token có thể tiếp tục được chấp nhận cho đến khi hết hạn, trừ khi Authorization Server đồng thời thu hồi access token/grant và Resource Server nhận biết trạng thái mới.

Đối với opaque access token, Resource Server có thể nhận biết access token bị thu hồi qua introspection, nhưng **cache kết quả `active: true`** có thể gây độ trễ trước khi hiệu lực thu hồi được áp dụng ở API. Để hỗ trợ đăng xuất hoặc chặn phiên gần tức thời, cần xác định chính sách thu hồi **cả refresh token, access token và cache introspection** thay vì chỉ vô hiệu hóa RT.

Việc thay đổi mật khẩu cũng không mặc nhiên chấm dứt mọi phiên OAuth: Authorization Server phải được cấu hình chính sách thu hồi phù hợp nếu đây là yêu cầu sản phẩm.

## 8. Lưu trữ refresh token an toàn theo loại client

Refresh token có quyền đổi lấy access token mới, vì vậy không được coi như dữ liệu phiên thông thường có thể xuất hiện trong log hoặc hệ thống phân tích.

| Môi trường client | Biện pháp lưu trữ phù hợp | Nguy cơ cần kiểm soát |
|---|---|---|
| Backend/confidential client | Lưu trong kho bí mật hoặc dữ liệu được mã hóa, giới hạn quyền đọc; quản lý client credential riêng | Lộ database, log, sao lưu hoặc quyền truy cập nội bộ |
| Web dùng Backend for Frontend (BFF) | Giữ refresh token ở backend; trình duyệt chỉ giữ session cookie `HttpOnly`, `Secure`, thiết lập `SameSite` phù hợp | CSRF, XSS chiếm quyền phiên, session fixation; cần chống CSRF khi thích hợp |
| Ứng dụng di động/native | Dùng vùng lưu trữ bảo mật của hệ điều hành (ví dụ Keychain/Keystore), gắn token với tài khoản và phiên | Thiết bị bị chiếm quyền, backup thiếu bảo vệ, lộ token trong crash log |
| SPA chạy hoàn toàn trong trình duyệt | Chỉ sử dụng refresh token nếu Authorization Server cho phép, áp dụng rotation/sender constraint và chiến lược lưu trữ giảm rủi ro | XSS có thể đọc hoặc sử dụng credential trong ngữ cảnh trình duyệt; `localStorage` không phải nơi an toàn mặc định |

Trong mọi môi trường:

- Không đưa refresh token lên URL, query string, telemetry, analytics hoặc log ứng dụng; luôn truyền tới token endpoint qua TLS.
- Hạn chế quyền truy cập vào token; xóa token khỏi bộ nhớ/kho lưu trữ khi đăng xuất hoặc khi server báo `invalid_grant`.
- Không cài `client_secret` của confidential client vào mã nguồn ứng dụng di động/SPA vì người dùng có thể trích xuất.
- Chỉ cấp refresh token khi thực sự cần duy trì phiên, kết hợp giới hạn thời gian và khả năng vô hiệu hóa.
- Nếu lưu refresh token ở **Authorization Server** để tra cứu, có thể lưu dạng băm mật mã của chuỗi ngẫu nhiên có entropy cao thay cho token thô; cân nhắc HMAC với khóa phía server và chỉ ghi log định danh không nhạy cảm.

**Lưu ý về cookie:** `HttpOnly` hạn chế JavaScript đọc cookie nhưng không loại bỏ hoàn toàn rủi ro khi trình duyệt bị XSS; cookie dựa vào cơ chế tự đính kèm của trình duyệt nên vẫn cần thiết kế chống CSRF và kiểm tra nguồn request theo ngữ cảnh.

## 9. Thiết kế Authorization Server: kiểm tra và cập nhật nguyên tử

Một triển khai refresh token an toàn thường cần giữ thông tin như `token_hash`, `client_id`, `grant_id`, `family_id`, `subject`, `scope`, `resources/audience`, `issued_at`, `expires_at`, `idle_expires_at`, `status` và quan hệ thay thế token. Mô hình cụ thể phụ thuộc kho dữ liệu; các trường là gợi ý thiết kế, không phải trường bắt buộc của một chuẩn OAuth.

Quy trình minh họa dưới đây dùng rotation. Đặc tả giả mã này chỉ nêu thứ tự xử lý, chưa phải mã sản phẩm:

```text
refresh(client, presented_refresh_token):
    authenticate_or_identify_client(client)
    token_hash = secure_hash(presented_refresh_token)

    BEGIN TRANSACTION
        rt = lookup_and_lock(token_hash)

        if rt is missing:
            ROLLBACK
            return invalid_grant

        if rt.status == CONSUMED:
            revoke_active_tokens_in_family(rt.family_id)
            COMMIT
            audit_suspected_replay(rt.family_id)
            return invalid_grant

        if rt.status != ACTIVE or expired(rt) or grant_revoked(rt.grant_id):
            ROLLBACK
            return invalid_grant

        if rt.client_id != client.id or client_not_allowed(client):
            ROLLBACK
            return invalid_grant

        effective_permissions = reevaluate_authorized_scope_and_resources(rt)
        if no_allowed_permissions(effective_permissions):
            ROLLBACK
            return invalid_grant

        new_rt = cryptographically_random_secret()
        mark_consumed(rt)
        save_active_refresh_token(hash(new_rt), rt.family_id, ...)
        new_at = issue_short_lived_access_token(effective_permissions)
    COMMIT

    return { access_token: new_at, refresh_token: new_rt, ... }
```

Các yêu cầu kỹ thuật đi kèm:

1. **Tính nguyên tử:** kiểm tra `ACTIVE` và đổi thành `CONSUMED` phải xảy ra trong transaction/compare-and-swap để tránh cấp nhiều refresh token mới từ cùng RT cũ.
2. **Khóa theo client/grant:** token đã phát hành cho client A không được chấp nhận từ client B, kể cả khi bên B có chuỗi token.
3. **Kiểm tra thời hạn ở server:** client không được quyết định token còn hiệu lực chỉ dựa vào đồng hồ của mình.
4. **Token đủ khó đoán:** sinh bằng CSPRNG; không tạo token từ ID tuần tự hoặc dữ liệu có thể dự đoán.
5. **Phát hiện replay:** duy trì thông tin token đã tiêu thụ đủ lâu để phát hiện và xử lý tái sử dụng; giới hạn dữ liệu nhạy cảm được lưu.
6. **Không cấp vượt quyền:** access token mới phải tuân theo consent, scope, resources/audience và các ràng buộc hiện tại.

Nếu hệ thống áp dụng **sender-constrained refresh token** thay rotation hoặc kết hợp cả hai, Authorization Server còn cần xác minh bằng chứng khóa/thiết bị tương ứng theo giao thức được hỗ trợ. Việc chỉ kiểm tra `client_id` của public client **không đủ** để chứng minh bên gửi thật sự sở hữu token.

## 10. Client nên xử lý làm mới như thế nào?

Client cần hiểu thời điểm refresh, kết quả thành công và các nhóm lỗi. Tránh thiết kế vòng lặp refresh không giới hạn khiến Authorization Server chịu tải lớn hoặc che dấu phiên đã bị thu hồi.

Một quy trình thực tế:

1. Lưu access token và metadata thời hạn theo cơ chế an toàn phù hợp; tính thời điểm dự kiến hết hạn từ `expires_in` với một khoảng đệm cho độ trễ mạng và lệch đồng hồ.
2. Trước khi gọi API, nếu access token gần hết hạn và có refresh token hợp lệ theo thông tin client đang giữ, thực hiện **một** refresh cho phiên (single-flight).
3. Khi refresh thành công, cập nhật access token; nếu phản hồi có refresh token mới, thay thế token cũ bằng cách ghi an toàn và nguyên tử.
4. Nếu API trả `401` do access token không còn hợp lệ, có thể refresh rồi thử lại request **tối đa một lần** khi ngữ nghĩa request cho phép; tránh gửi lại thao tác có tác dụng phụ nếu không kiểm soát được tính idempotent.
5. Nếu token endpoint trả `invalid_grant` vì refresh token hết hạn, bị thu hồi hoặc không còn hợp lệ, xóa trạng thái xác thực liên quan và yêu cầu người dùng cấp quyền/đăng nhập lại theo luồng thích hợp.
6. Nếu token endpoint bị timeout hoặc `5xx`, áp dụng retry giới hạn với backoff và jitter; tránh nhiều luồng cùng refresh. Nếu không biết request refresh trước đó đã thành công chưa, cần đặc biệt thận trọng vì RT cũ có thể đã bị tiêu thụ.

| Tín hiệu | Diễn giải thường gặp | Phản ứng đề xuất |
|---|---|---|
| Token endpoint trả `200` | Refresh thành công | Lưu access token mới và RT mới nếu được trả về |
| `400` với `invalid_grant` | RT hết hạn, bị thu hồi, đã dùng hoặc không hợp lệ | Dừng retry bằng cùng token; khởi động lại luồng cấp quyền |
| `invalid_client` | Client không được xác thực đúng hoặc credential sai | Sửa cấu hình/xác thực client, không coi là người dùng cần refresh lại |
| `429`, `5xx`, timeout | Giới hạn lưu lượng hoặc dịch vụ tạm lỗi | Retry có kiểm soát; không chuyển lỗi này thành `invalid_grant` |
| Resource Server trả `401 invalid_token` | Access token bị thiếu/hết hạn/không hợp lệ | Có thể refresh một lần nếu grant còn hợp lệ |
| Resource Server trả `403 insufficient_scope` | Token được nhận diện nhưng không đủ quyền | Không lặp refresh để cố tự nâng scope; thực hiện cấp quyền mới nếu cần |

Ở góc nhìn API, nếu opaque access token bị từ chối qua introspection, Resource Server phải trả lỗi phù hợp thay vì tự gọi refresh token grant thay client. Resource Server không có refresh token và không nên được cấp quyền dùng nó.

## 11. Caching, thu hồi và khả năng chịu lỗi

Trong kiến trúc opaque access token, có **hai đường xử lý** cần quản lý riêng:

- **Đường refresh:** client → token endpoint → kiểm tra refresh token/grant → cấp access token mới. Không cache phản hồi refresh token theo cách cho nhiều bên tái sử dụng; bảo vệ kết quả bằng các header như `Cache-Control: no-store`.
- **Đường introspection:** Resource Server → introspection endpoint → kiểm tra access token hiện đang được gửi tới API. Resource Server có thể cache kết quả dương ngắn hạn để giảm độ trễ, nhưng TTL ảnh hưởng đến khả năng phản ánh thu hồi access token.

**Ví dụ:** người dùng đăng xuất lúc 14:00. Authorization Server thu hồi refresh token và các access token của phiên. Nếu API cache introspection `active: true` trong 20 giây, nó vẫn có thể tạm chấp nhận access token cũ trong cửa sổ cache, trừ khi có cơ chế vô hiệu hóa cache chủ động. Vì vậy, cam kết “đăng xuất xong API từ chối ngay” cần bao gồm cả chính sách introspection và cache của Resource Server.

Khi Authorization Server không khả dụng:

- Client có thể tiếp tục dùng **access token còn hiệu lực** nếu API vẫn xác minh được theo chính sách; không được coi refresh token là access token dự phòng.
- Nếu không refresh được và access token hết hạn, client nên báo phiên tạm gián đoạn hoặc yêu cầu thao tác lại sau, không tự kéo dài thời hạn token.
- Resource Server dùng kết quả introspection cache chỉ trong TTL hợp lệ. Khi không thể xác minh token và không có bằng chứng hợp lệ còn hạn, áp dụng **fail closed**; một lỗi dịch vụ có thể được thể hiện bằng `503` theo hợp đồng API.
- Token endpoint nên có timeout, rate limit, backoff, giám sát và cơ chế mở rộng; đừng trả `invalid_grant` cho lỗi kết nối vì điều đó khiến client xóa phiên hợp lệ không cần thiết.

Một kiến trúc tốt theo dõi tối thiểu **refresh success/error rate**, số sự kiện replay, độ trễ token endpoint, số phiên bị thu hồi, tỷ lệ cache hit introspection, độ trễ cập nhật thu hồi và tải Authorization Server. Không ghi token đầy đủ trong metrics hay log.

## 12. Tình huống thực tế: phiên đăng nhập của ứng dụng bán hàng

Giả sử ứng dụng web gọi `Orders API`. Sau khi người dùng cấp quyền, Authorization Server phát hành:

```text
Access token AT1: opaque, scope=orders:read, audience=orders-api,
                  expires_in=600 giây
Refresh token RT1: thuộc phiên web-client, rotation được bật,
                   hạn tuyệt đối 7 ngày, idle timeout 24 giờ
```

Đây là các thông số minh họa do hệ thống tự lựa chọn, không phải giới hạn bắt buộc trong OAuth.

| Thời điểm/tình huống | Điều xảy ra | Điều hệ thống phải bảo đảm |
|---|---|---|
| 09:00 | Client dùng AT1 gọi `GET /orders` | API introspect AT1 và kiểm tra `orders:read`, `aud=orders-api` |
| 09:09 | Client gần hết hạn AT1 | Chỉ một request refresh với RT1 được gửi đến AS |
| 09:09 | AS xác minh RT1 và cấp AT2 + RT2 | RT1 chuyển `CONSUMED`, RT2 lưu an toàn thay RT1 |
| 09:10 | Hai request API cùng chạy | Cùng dùng AT2, không đồng thời refresh bằng RT1 |
| 10:00 | Quản trị viên thu hồi phiên | RT2 bị thu hồi; các access token liên quan cũng bị xử lý theo chính sách |
| 10:01 | Client thử refresh bằng RT2 | AS trả `invalid_grant`; client kết thúc phiên và yêu cầu cấp quyền lại |
| 10:01 | Client còn AT2 cũ | API chỉ từ chối ngay nếu trạng thái thu hồi đã được phản ánh, bao gồm cache introspection |

Ví dụ cho thấy refresh token hỗ trợ **duy trì phiên có kiểm soát**, còn opaque access token và introspection hỗ trợ **kiểm tra hiệu lực khi truy cập API**. Muốn thu hồi phiên đúng kỳ vọng, cả hai đường xử lý phải tuân thủ chính sách chung về trạng thái grant, giới hạn quyền và cache.

## 13. Các hiểu lầm thường gặp

**“Refresh token là access token sống lâu nên dùng để gọi API được.”** Sai. Refresh token dành cho token endpoint; API nghiệp vụ chỉ tiếp nhận loại access token mà nó hỗ trợ.

**“Có refresh token thì người dùng sẽ không bao giờ cần đăng nhập lại.”** Sai. Authorization Server có thể đặt hạn tuyệt đối, inactivity timeout, yêu cầu xác thực lại hoặc thu hồi grant.

**“Mỗi lần refresh chắc chắn nhận refresh token mới.”** Sai. Rotation là một chính sách bảo vệ phổ biến, nhưng response có thể chỉ chứa access token nếu Authorization Server không phát hành RT mới ở lượt đó. Client phải tuân theo hợp đồng nền tảng.

**“Rotation ngăn hoàn toàn việc đánh cắp refresh token.”** Sai. Rotation hỗ trợ phát hiện sử dụng lại; kẻ tấn công vẫn có thể sử dụng RT đã đánh cắp trước client. Sender constraint và các biện pháp lưu trữ/giám sát bổ sung làm giảm rủi ro.

**“Thu hồi refresh token tự động làm mọi access token cũ vô hiệu ngay.”** Sai. Điều này phụ thuộc chính sách thu hồi access token, trạng thái ở Authorization Server và thời gian cache introspection tại Resource Server.

**“Refresh token được cấp theo scope thì API không cần kiểm tra audience.”** Sai. Access token mới vẫn phải được Resource Server xác minh đúng audience, scope và quyền nghiệp vụ của request.

**“Client credentials grant luôn cần refresh token.”** Sai. Client có thể tự xác thực để xin access token mới; refresh token thông thường không cần thiết cho grant này.

## 14. Checklist thiết kế và kết luận

Khi triển khai refresh token trong hệ thống dùng opaque access token, nên kiểm tra các điểm sau:

1. **Phát hành có điều kiện:** chỉ cấp refresh token khi client cần duy trì phiên và đáp ứng yêu cầu bảo mật.
2. **Gắn với grant:** ràng buộc refresh token vào client, người dùng/phiên, scope và các resource được cấp quyền.
3. **Thời hạn rõ ràng:** đặt access token ngắn hạn; cân nhắc hạn tuyệt đối, inactivity timeout và chính sách xác thực lại cho refresh token.
4. **Chống replay:** áp dụng refresh token rotation hoặc sender-constrained refresh token phù hợp; với public client tuân thủ yêu cầu của OAuth 2.0 Security BCP.
5. **Bảo mật nơi lưu:** không log token; dùng backend storage, Keychain/Keystore hoặc BFF theo môi trường; bảo vệ token endpoint bằng TLS và xác thực client thích hợp.
6. **Đồng bộ client:** dùng single-flight, cập nhật RT mới nguyên tử và xử lý `invalid_grant` khác với timeout/`5xx`.
7. **Thu hồi theo phiên:** xác định ảnh hưởng của logout đến RT, access token, grant và cache introspection.
8. **Resource Server độc lập:** chỉ nhận access token; introspect opaque token và kiểm tra `active`, `aud`, `scope` cùng quyền tài nguyên.
9. **Giám sát:** theo dõi replay, số lần refresh thất bại, token endpoint latency và độ trễ thu hồi; tránh làm lộ credentials trong dữ liệu quan sát.

**Kết luận:** refresh token giúp kết hợp **access token ngắn hạn** với **trải nghiệm sử dụng liên tục**, nhưng bản thân nó là credential có sức ảnh hưởng cao và phải được kiểm soát nghiêm ngặt. Trong mô hình opaque token, refresh grant cấp access token mới tại Authorization Server, còn introspection giúp Resource Server xác minh access token đang được sử dụng. Hiểu rõ ranh giới này, cùng với rotation, thu hồi, scope/audience, cache và khả năng chịu lỗi, là nền tảng để thiết kế xác thực token an toàn.

**Tài liệu chuẩn tham khảo:** RFC 6749 (The OAuth 2.0 Authorization Framework, đặc biệt §1.5 và §6), RFC 6750 (Bearer Token Usage), RFC 7009 (Token Revocation), RFC 7662 (Token Introspection), RFC 8707 (Resource Indicators for OAuth 2.0), RFC 9449 (OAuth 2.0 Demonstrating Proof of Possession) và RFC 9700 (Best Current Practice for OAuth 2.0 Security).
