# Chọn thời hạn phù hợp cho opaque access token

> **Chương:** Expiration  
> **Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
> **Mục tiêu:** Biết cách **chọn thời gian sống (lifetime/TTL) của opaque access token** theo mức rủi ro, loại Client, OAuth grant, scope, audience, khả năng bảo vệ token, yêu cầu thu hồi và năng lực hệ thống. Thiết kế chính sách có thể giải thích, đo lường, kiểm thử và điều chỉnh mà không nhầm lẫn **thời hạn access token** với **refresh token, session, TTL bản ghi lưu trữ** hoặc **TTL của introspection cache**.

## 1. Câu hỏi thực sự: token cần sống bao lâu?

Trong OAuth 2.0, Authorization Server (AS) phát hành access token để OAuth Client gọi Resource Server (RS) được phép. Với **opaque access token**, chuỗi token thường không tự biểu diễn scope, audience hay thời hạn; AS quản lý các thuộc tính này trong kho trạng thái và RS xác minh qua **token introspection**.

Giả sử hệ thống có ba loại thao tác:

- **Xem danh sách đơn hàng:** đọc dữ liệu theo quyền của người dùng.
- **Tạo lệnh thanh toán:** có tác động tài chính và yêu cầu kiểm soát chặt hơn.
- **Đồng bộ báo cáo giữa hai dịch vụ:** tác vụ nền chạy thường xuyên, cần tính sẵn sàng.

Có nên cấp access token thời hạn 24 giờ cho cả ba trường hợp? **Không nên chỉ vì triển khai đơn giản.** Nhưng có nhất thiết phải đặt mọi token ở 30 giây? **Cũng không.**

**Chọn thời hạn phù hợp là bài toán cân bằng giữa:**

1. **Mức tổn thất** nếu token bị đánh cắp và sử dụng.
2. **Khoảng thời gian kẻ tấn công còn có thể sử dụng token**.
3. **Tốc độ phát hiện và thu hồi** token có vấn đề.
4. **Mức phụ thuộc vào AS, introspection, cache và mạng**.
5. **Khả năng xin token mới một cách hợp lệ, an toàn** của Client.
6. **Chi phí vận hành và trải nghiệm** khi token hết hạn.

Không có một con số TTL phù hợp mọi hệ thống. Cách tốt là xác lập **mục tiêu bảo mật và giới hạn vận hành**, thử các cấu hình trong môi trường phù hợp, đo lường rồi chọn thời hạn có cơ sở.

### 1.1. Một sơ đồ trực giác

~~~mermaid
flowchart TD
    A["Xác định API, Client, grant và quyền"] --> B["Đánh giá thiệt hại khi token bị lộ"]
    B --> C["Đánh giá cơ chế bảo vệ và tốc độ thu hồi"]
    C --> D["Chọn TTL ứng viên"]
    D --> E["Đo tải token endpoint và tác động Client"]
    E --> F{"Đạt mục tiêu bảo mật và SLO?"}
    F -->|"Chưa"| G["Điều chỉnh TTL hoặc bổ sung kiểm soát"]
    G --> D
    F -->|"Đạt"| H["Ban hành policy, triển khai và giám sát"]
~~~

**Nguyên tắc:** đặt TTL là **một phần của mô hình cấp quyền**, không phải hằng số tùy ý trong mã nguồn.

## 2. Nắm đúng thuật ngữ trước khi chọn TTL

| Thuật ngữ | Định nghĩa | Ai quản lý? | Ví dụ |
|---|---|---|---|
| **Access token lifetime** | Khoảng thời gian token được dự kiến sử dụng kể từ khi cấp, trước khi hết hạn | AS | 900 giây |
| **issued_at** | Mốc token được phát hành | AS | 09:00:00 UTC |
| **expires_at** | Mốc tuyệt đối token hết hạn trong kho trạng thái | AS | 09:15:00 UTC |
| **expires_in** | Số giây lifetime mà Client được thông báo tại token endpoint | AS công bố, Client sử dụng | 900 |
| **exp** | Timestamp Unix epoch seconds trong introspection response khi AS cung cấp | AS công bố, RS kiểm tra | 1893489300 |
| **Refresh token lifetime** | Tuổi thọ riêng của credential dùng để xin access token mới | AS | Theo grant/Client policy |
| **User session lifetime** | Thời hạn phiên đăng nhập của người dùng | AS/ứng dụng | Không nhất thiết bằng access token TTL |
| **Authorization grant lifetime** | Thời hạn quyền ủy quyền hoặc grant còn được dùng | AS | Tùy grant và policy |
| **Token record TTL** | Thời gian giữ bản ghi token trong Redis/SQL/NoSQL | Token store | expires_at cộng retention nếu cần |
| **Introspection cache TTL** | Thời gian RS dùng lại kết quả introspection đã xác minh | RS | 5 hoặc 20 giây theo policy |
| **Revocation propagation delay** | Độ trễ từ lúc vô hiệu hóa token đến lúc các nơi kiểm tra ngừng chấp nhận | AS/RS/hạ tầng | Phụ thuộc cache và consistency |

**Không đánh đồng** một giá trị **ACCESS_TOKEN_TTL_SECONDS** với mọi TTL trong bảng.

### 2.1. Ví dụ về ba mốc thời gian

~~~text
AS cấp access token lúc:        2030-01-01 09:00:00 UTC
Token lifetime:                900 giây
expires_at:                    2030-01-01 09:15:00 UTC
Token endpoint response:       expires_in = 900
Introspection response:        exp = 1893489300  (nếu AS công bố)

RS introspection cache TTL:    tối đa 20 giây theo policy
Kho lưu giữ token record:      có thể đến 09:20:00 để cleanup
~~~

Ở **09:15:00**, access token đã hết hạn theo kiểm tra thời gian chặt. Việc bản ghi còn nằm trong database tới **09:20:00** không gia hạn access token. Việc cache được cấu hình 20 giây cũng **không cho phép giữ active=true sau exp**.

### 2.2. TTL không thay thế trạng thái active

Một access token còn 12 phút trước hạn vẫn có thể không dùng được nếu:

- Token đã bị **revoked**.
- Grant hoặc Client đã bị vô hiệu hóa theo policy.
- Token được cấp cho **audience khác**.
- Token thiếu **scope** yêu cầu.
- Token có **sender constraint** nhưng người gọi không chứng minh đúng khóa/chứng thư.
- Chủ thể không có quyền trên bản ghi hoặc tenant đang yêu cầu.

**TTL chỉ giới hạn thời gian; nó không tự cấp quyền.**

## 3. OAuth 2.0 có bắt buộc access token sống 5, 15 hay 60 phút không?

**Không.** OAuth 2.0 không quy định một thời hạn cố định áp dụng cho mọi access token.

Theo [RFC 6749, mục 5.1](https://www.rfc-editor.org/rfc/rfc6749#section-5.1), phản hồi token endpoint có thể gồm:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "r4P9xQ2mT6vC8nK5wY1s",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders:read"
}
~~~

Trong đó:

- **expires_in** là thời gian sống thông báo bằng **giây**, tính theo thời điểm response được tạo.
- AS có thể cấp access token ngắn hoặc dài tùy chính sách, grant, Client và resource.
- Client không thể tự tuyên bố một TTL lớn hơn để làm token được phép lâu hơn.
- **expires_in không bảo đảm token sẽ active đến hết khoảng thời gian**: AS có thể thu hồi sớm.

Ví dụ **300 giây (5 phút)** hoặc **900 giây (15 phút)** trong tài liệu này là **giả định thiết kế để minh họa**, không phải thời hạn tiêu chuẩn bắt buộc.

### 3.1. Introspection công bố expiration thế nào?

Theo [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662), một phản hồi introspection có thể là:

~~~json
{
  "active": true,
  "client_id": "order-web",
  "sub": "user-42",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "exp": 1893489300
}
~~~

**active** là trường bắt buộc. **exp** là trường tùy chọn, dùng **Unix epoch seconds** khi có. Nếu AS không công bố exp, RS phải có hợp đồng xác minh và caching riêng; không suy rằng token không hết hạn.

### 3.2. Opaque không làm TTL khác hoàn toàn JWT

Mục tiêu bảo mật giống nhau: **không chấp nhận token sau thời hạn đã cấp**.

Điểm khác:

| Thuộc tính | Opaque reference access token | JWT access token |
|---|---|---|
| Metadata expiration được giữ ở đâu? | Trạng thái AS và có thể qua introspection | Claim exp trong JWT đã ký theo profile |
| RS kiểm tra hạn bằng cách nào? | AS introspection và/hoặc exp đã xác minh | Xác minh JWT, chữ ký và exp, cộng kiểm tra khác |
| AS có thể vô hiệu hóa token sớm không? | Có, bằng trạng thái AS; RS nhận biết theo introspection/cache | Cần cơ chế thu hồi/tra trạng thái nếu muốn chặn trước exp |
| TTL có số cố định theo định dạng không? | Không | Không |
| Nếu Bearer token bị lộ thì có nguy cơ replay không? | Có | Có |

**Opaque + introspection có lợi thế về khả năng kiểm soát trạng thái tập trung**, nhưng không tự bảo đảm thu hồi được phản ánh tức thì khi RS cache metadata.

## 4. Khung đánh giá rủi ro để lựa chọn thời hạn

Trước khi chọn số giây, hãy mô tả **mối đe dọa và hậu quả**.

### 4.1. Năm câu hỏi về rủi ro

1. **Token bị lấy cắp thì làm được gì?** Chỉ đọc thông tin công khai, xem dữ liệu cá nhân hay chuyển tiền?
2. **Token dùng được ở đâu?** Một Resource Server, nhiều audience hay nhiều tenant?
3. **Ai giữ token?** Server có secret manager, ứng dụng mobile, browser JavaScript, hệ thống batch hay thiết bị IoT?
4. **Kẻ có token có thể replay ngay không?** Bearer thông thường hay mTLS/DPoP-bound token có proof?
5. **Khi phát hiện lộ token, hệ thống chặn nhanh đến đâu?** AS cập nhật revocation, replica đồng bộ và RS bỏ cache trong bao lâu?

Thời hạn ngắn chỉ trực tiếp giải quyết **giới hạn thời gian một token còn hiệu lực**. Nó không tự giảm scope, ngăn lộ dữ liệu đã xảy ra hay sửa được phân quyền sai.

### 4.2. Ma trận rủi ro gợi ý

| Loại API / quyền | Tác động khi bị lạm dụng | Gợi ý hướng TTL | Kiểm soát bổ sung |
|---|---|---|---|
| Đọc thông tin có độ nhạy thấp | Thấp đến trung bình | Có thể cân nhắc TTL vừa phải | Scope tối thiểu, audience, TLS |
| Đọc dữ liệu cá nhân / tenant | Trung bình đến cao | Cân nhắc TTL ngắn hơn và revocation nhanh | Kiểm tra ownership/tenant, monitoring |
| Ghi/sửa dữ liệu nghiệp vụ | Cao | Giới hạn TTL theo nghiệp vụ | Phân quyền đối tượng, audit, chống replay |
| Thao tác tài chính/quyền quản trị | Rất cao | TTL ngắn, xác minh trạng thái tươi khi cần | Sender constraint, step-up, transaction authorization |
| Service-to-service chỉ đọc | Phụ thuộc dữ liệu và kiểm soát máy chủ | TTL hợp lý để cân bằng tải | Client auth mạnh, workload identity |
| Batch/queue chạy dài | Phụ thuộc công việc | Không tăng TTL vô hạn chỉ để job chạy hết | Token riêng theo tác vụ, kiểm tra lại quyền |
| API nhiều audience | Tăng blast radius | Ưu tiên chia token theo resource; cân nhắc TTL ngắn hơn nếu thật sự cần multi-audience | Resource indicators, phân quyền theo từng API |

**Không có quy tắc “API ghi = 5 phút, API đọc = 60 phút”.** Cùng hành động ghi nhưng dữ liệu, threat model và mức chấp nhận rủi ro có thể khác xa nhau.

### 4.3. Hậu quả và xác suất là hai chiều khác nhau

Hai ứng dụng cùng xử lý dữ liệu nhạy cảm nhưng có thể khác nhau về khả năng lộ token:

- **Ứng dụng A:** Backend confidential Client, secret manager, mTLS và log redaction.
- **Ứng dụng B:** Public Client chạy JavaScript, nhiều third-party scripts, token sống lâu trong browser storage.

Thời hạn có thể được quyết định khác nhau do **khả năng bị lộ và khả năng kẻ tấn công sử dụng token** khác nhau.

Nhưng **không** kết luận “confidential Client luôn an toàn, được dùng token sống nhiều ngày”. Server cũng có nguy cơ SSRF, log leak, dependency compromise và credential theft.

## 5. Mô hình hóa cửa sổ rủi ro của access token

Với Bearer token không bị thu hồi và không có ràng buộc người gửi, kẻ tấn công nắm được token hợp lệ có thể thử sử dụng tới khi token hết hạn.

Giả sử:

~~~text
issued_at = 09:00
expires_at = 09:15
Token bị lộ lúc 09:02
Attacker có thể thử dùng từ 09:02 đến trước 09:15
Cửa sổ còn lại gần 13 phút, nếu không có revocation hoặc cơ chế chặn khác
~~~

Nếu token bị lộ lúc 09:14:59, thời gian còn lại ngắn hơn. Tuy nhiên, **không được dựa vào giả định attacker chỉ đánh cắp token gần cuối hạn** để chọn TTL quá dài.

### 5.1. Ước lượng worst-case và average-case

Nếu token có lifetime là **L** và bị đánh cắp ngay khi được cấp, **cửa sổ sử dụng tối đa do expiration giới hạn** gần bằng L, khi chưa xét revoke hoặc sender binding.

Trong một mô hình giả định thời điểm bị lộ phân bố **đều** trong vòng đời token, thời gian còn lại trung bình xấp xỉ:

\[
E[\text{remaining lifetime}] = \frac{L}{2}
\]

Ví dụ:

| Lifetime | Worst-case nếu lộ ngay sau cấp | Trung bình theo giả định lộ đều |
|---|---:|---:|
| 5 phút | Gần 5 phút | 2,5 phút |
| 15 phút | Gần 15 phút | 7,5 phút |
| 30 phút | Gần 30 phút | 15 phút |
| 60 phút | Gần 60 phút | 30 phút |

**Đây là mô hình minh họa, không phải xác suất rủi ro thực tế.** Kẻ tấn công có thể chủ động đánh cắp token mới, lấy nhiều token liên tục hoặc chiếm Client để liên tục xin token. TTL ngắn không ngăn một Client hoàn toàn bị xâm nhập.

### 5.2. Revocation thay đổi cửa sổ thế nào?

Một mô hình khái niệm:

~~~text
T_expiry  = thời gian còn lại tới exp
T_detect  = thời gian phát hiện sự cố
T_revoke  = thời gian cập nhật trạng thái tại AS
T_spread  = độ trễ các replica/RS nhận hiệu lực
T_cache   = thời gian kết quả active=true có thể còn cũ

Risk window (ước lượng):
  tối đa bị giới hạn bởi T_expiry
  hoặc bởi quá trình phát hiện + thu hồi + độ trễ còn lại,
  tùy cơ chế nào làm token không thể dùng trước.
~~~

**Không cộng máy móc mọi độ trễ** nếu các bước chạy đồng thời; phải đo trong kiến trúc thực. Ví dụ, cache TTL và replica lag có thể chồng lên nhau. Quan trọng là có **SLO phát hiện thu hồi** đủ rõ để kiểm thử.

### 5.3. Chọn TTL theo mục tiêu, không theo khẩu hiệu

Ví dụ tổ chức đặt mục tiêu:

> Một token có thể thực hiện hành động thanh toán phải có khoảng hiệu lực ngắn, không được mở rộng sang API khác, và khi bị thu hồi phải bị các Resource Server liên quan từ chối trong ngân sách trễ đã công bố.

Từ mục tiêu này, nhóm thiết kế có thể:

- Chọn access token TTL ứng viên, ví dụ 5 phút.
- Giới hạn audience ở payments-api và scope cụ thể.
- Không cache introspection quá dài, hoặc yêu cầu kiểm tra mới trước thao tác nhạy cảm.
- Dùng sender constraint và xác nhận giao dịch khi cần.
- Kiểm thử revocation trong môi trường nhiều RS/region.

**TTL là một thông số trong thiết kế nhiều lớp**, không phải bằng chứng đạt mục tiêu khi đứng riêng.

## 6. TTL và loại OAuth Client

### 6.1. Confidential Client trên backend

Một backend service có thể giữ Client secret/private key trong môi trường được bảo vệ và xin token mới mà không cần người dùng thao tác lại.

**Hướng thiết kế:**

- TTL không cần quá dài chỉ để tránh đăng nhập lại.
- Có thể dùng client_credentials hoặc grant phù hợp để xin access token mới.
- Kết hợp workload identity, Client authentication mạnh và giới hạn audience/scope.
- Có **single-flight** khi nhiều request cùng phát hiện token sắp hết hạn.
- Giám sát tải token endpoint và lỗi AS thay vì kéo dài TTL vô hạn.

### 6.2. Public Client trong browser

Ứng dụng browser chạy mã JavaScript thường có nguy cơ token bị đọc bởi XSS hoặc dependency không an toàn, tùy kiến trúc lưu token.

**Hướng thiết kế:**

- Dùng Authorization Code + PKCE theo profile và BCP hiện hành.
- Tránh đặt access token trong URL hoặc log; bảo vệ runtime chống XSS.
- Không nhúng client_secret dùng chung để giả vờ Client confidential.
- Dùng access token TTL ngắn/vừa phải theo rủi ro; xử lý xin mới đúng luồng.
- Nếu có refresh token, áp cơ chế bảo vệ/rotation hoặc ràng buộc người gửi theo chính sách phù hợp.

**Không tự giải quyết XSS bằng cách đặt TTL = 30 giây.** Mã độc còn chạy được trong browser có thể lấy token mới liên tục.

### 6.3. Native/mobile Client

Mobile app có thể được cấp access token thời gian tương đối ngắn, nhưng còn phải xem:

- App chạy nền/không có mạng trong một khoảng thời gian.
- Cách bảo vệ credential và hệ điều hành.
- Khả năng xin token mới bằng refresh token hoặc grant phù hợp.
- Quy tắc khi thiết bị bị đánh cắp, bị root/jailbreak hoặc bị mất.
- Sender constraint nếu được hệ thống hỗ trợ.

**Không nhúng một Client secret dùng chung vào app mobile rồi coi đó là biện pháp đủ để cho phép TTL dài.**

### 6.4. Machine-to-machine

Một Client dùng **client_credentials** có thể xin token mỗi khi cần. Với lượng máy/instance rất lớn, TTL quá ngắn gây tải cấp token tăng đột biến.

Thiết kế nên dựa trên:

- Rate tổng của tất cả instance.
- Khả năng cache token **an toàn trong từng Client boundary**.
- Quy tắc xin lại token có jitter.
- Retry/backoff khi token endpoint lỗi.
- Giới hạn audience/scope và thời hạn theo loại workload.

Không chia sẻ một Bearer access token cho nhiều service không cùng ranh giới tin cậy chỉ để giảm số lần xin token.

### 6.5. User session không phải access token

Một user session có thể sống nhiều giờ, trong khi mỗi access token chỉ có thời hạn vài phút. Client có thể xin access token mới khi còn grant/refresh token hợp lệ.

**Không kéo dài access token bằng thời hạn phiên UI** chỉ vì muốn người dùng không phải đăng nhập lại. Trải nghiệm đăng nhập và hạn của credential truy cập Resource API là hai lớp khác nhau.

## 7. TTL và OAuth grant

| Grant / kịch bản | Nguồn quyền | Yếu tố chọn TTL quan trọng |
|---|---|---|
| **Authorization Code + PKCE** | Ủy quyền người dùng và Client | Mức nhạy cảm API, session/grant, Client type, refresh policy |
| **Client Credentials** | Quyền của Client/service | Mức rủi ro workload, tần suất xin token, AS capacity |
| **Refresh Token** | Grant đã cấp và refresh credential | Không mở rộng quyền; lifetime mới theo policy hiện hành |
| **Token Exchange** | Quyền được AS cho phép chuyển ngữ cảnh | Audience đích, actor/subject, cấp quyền giới hạn và chain lifetime |
| **Các grant mở rộng** | Theo profile AS | Không áp TTL một cách mù quáng; kiểm tra ràng buộc cụ thể |

### 7.1. Access token mới không được tự động kế thừa TTL cũ

Khi refresh, AS có thể cấp **access token mới** với TTL theo chính sách hiện hành, có thể khác TTL của token trước.

Ví dụ:

~~~text
09:00: Access token A được cấp với TTL=15 phút.
09:10: Policy giảm TTL xuống 5 phút.
09:12: Client refresh thành công, nhận access token B TTL=5 phút.
09:15: A hết hạn theo mốc cũ, nếu chưa bị revoke sớm.
09:17: B hết hạn theo mốc mới.
~~~

Bản thân việc cấp B **không đương nhiên hồi sinh hoặc kéo dài A**. AS cũng có thể có chính sách thu hồi A khi phát hành B, nhưng điều đó phải được thiết kế rõ.

### 7.2. Grant và refresh token có hạn riêng

Ví dụ:

~~~text
User authorization/grant:  còn hiệu lực theo policy
Refresh token:              lifetime/rotation riêng
Access token:               5-15 phút theo policy minh họa
RS introspection cache:     vài giây/giới hạn rủi ro
~~~

Nếu refresh token bị revoke hoặc grant không còn quyền, Client không thể cứ xin access token mới chỉ vì Client authentication vẫn thành công.

Đừng dùng access-token TTL như thời hạn retention của refresh token family hoặc thời hạn của authorization code.

### 7.3. Không dùng refresh token như access token

Một refresh token có thể còn hạn dài hơn access token, nhưng **không được dùng tại Resource API**. RS cần bảo đảm credential thực sự là access token được phép dùng tại API, không chỉ dựa trên **active=true** hoặc **token_type_hint=access_token**.

## 8. Scope, audience và TTL phải được quyết định cùng nhau

Chọn TTL mà bỏ qua quyền được cấp là thiếu ngữ cảnh.

### 8.1. Scope càng rộng, hậu quả có thể càng lớn

Ví dụ:

~~~text
Token A: aud=orders-api, scope=orders:read, TTL=15 phút
Token B: aud=orders-api, scope=orders:write, TTL=5 phút
Token C: aud=payments-api, scope=payments:execute, TTL=2 phút
~~~

Đây là **ví dụ profile**, không phải chính sách áp dụng chung. Việc chọn 2 phút cho payments:execute có thể gây tải AS, lỗi clock skew hoặc tác động đến giao dịch dài; cần đánh giá hệ thống trước khi áp dụng.

**Mục tiêu là thời hạn phù hợp mức rủi ro từng quyền**, không phải “càng nhiều scope thì lấy TTL cố định thấp nhất” trong mọi trường hợp.

### 8.2. Audience giới hạn nơi token dùng được

Một access token cho **orders-api** không nên được **payments-api** nhận chỉ vì cùng AS và exp chưa hết.

Có thể chọn:

- **Một token cho một Resource Server:** dễ giới hạn quyền và theo dõi TTL.
- **Multi-audience token:** có thể hữu ích trong trường hợp được kiểm soát, nhưng mở rộng nơi token bị lộ có thể được sử dụng.

**Không dùng TTL ngắn để hợp thức hóa audience quá rộng** nếu có thể tránh cấp token đa audience.

### 8.3. Tenant và resource authorization

Một token có aud=orders-api và scope=orders:read vẫn phải bị từ chối nếu user không có quyền trên đơn hàng hoặc tenant được yêu cầu.

TTL ngắn **không ngăn IDOR/BOLA**; RS phải kiểm tra quyền đối tượng, tenancy và chính sách thao tác độc lập.

### 8.4. Hạn chế TTL tối đa theo resource

Một AS có thể có policy:

~~~text
client_max_ttl       = 900 seconds
resource_max_ttl     = 600 seconds
scope_risk_max_ttl   = 300 seconds
grant_remaining      = 3600 seconds

selected_ttl = min(900, 600, 300, 3600)
             = 300 seconds
~~~

Đây là **mô hình chính sách**, không phải thuật toán tiêu chuẩn bắt buộc. Các giá trị phải được lấy từ cấu hình tin cậy và chính sách AS, không từ trường **expires_in** do Client tự gửi.

## 9. Bearer, DPoP và mTLS ảnh hưởng đến lựa chọn TTL ra sao?

### 9.1. Bearer token

Với Bearer token thông thường, người sở hữu chuỗi token có thể thử dùng nó trong thời hạn còn hiệu lực. TTL ngắn có tác dụng giới hạn cửa sổ sử dụng **nếu attacker chỉ có token đã lộ**.

Cần TLS và tránh token leak qua query, log, trace, URL redirect, client-side storage.

### 9.2. DPoP-bound token

[**RFC 9449**](https://www.rfc-editor.org/rfc/rfc9449) dùng DPoP proof để chứng minh bên trình token sở hữu khóa tương ứng và liên kết proof với request/access token.

Nếu chỉ lộ opaque access token nhưng không lộ private key, attacker khó sử dụng token đúng profile. Điều này có thể ảnh hưởng đánh giá rủi ro TTL.

Tuy nhiên:

- Nếu attacker chiếm máy Client và private key, rủi ro vẫn còn.
- RS phải thực sự kiểm tra proof, **htm, htu, ath, iat/jti/nonce và key binding** theo profile.
- Không được hạ cấp token DPoP sang Bearer nếu proof sai.
- Access token vẫn có thể là **opaque**, dù DPoP proof là JWT.

**Không kết luận “có DPoP nên TTL có thể tăng không giới hạn”.**

### 9.3. mTLS-bound token

[**RFC 8705**](https://www.rfc-editor.org/rfc/rfc8705) cho phép ràng buộc access token với chứng thư Client. RS phải đối chiếu binding, chẳng hạn metadata **cnf.x5t#S256**, với chứng thư Client được xác minh.

Khi chọn TTL, cần xét:

- Quản lý vòng đời và rotation của chứng thư.
- Khả năng xác minh chứng thư ở Gateway/RS.
- Nguy cơ khóa riêng bị lộ.
- Mức nhạy cảm của scope/audience.
- Mức phụ thuộc vào AS và khả năng thu hồi.

**mTLS service-to-service** bảo vệ/nhận diện kết nối nội bộ, nhưng không tự bảo đảm access token có audience hoặc quyền phù hợp.

## 10. Khả năng thu hồi và độ tươi của introspection

Opaque token thường được RS kiểm tra qua [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662):

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.vn
Authorization: Basic <RS_INTROSPECTION_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=<OPAQUE_ACCESS_TOKEN>&token_type_hint=access_token
~~~

AS có thể trả:

~~~json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893489300
}
~~~

Nếu AS cập nhật token từ active sang revoked lúc 09:05, một **introspection mới** sau khi trạng thái được ghi và nhìn thấy nhất quán phải phản ánh token không còn hiệu lực. Nhưng RS có thể dùng cache active=true từ 09:04:55.

**Lựa chọn TTL token và lựa chọn TTL cache phải được thiết kế cùng nhau**, vì cùng ảnh hưởng tới việc một token bị thu hồi còn được chấp nhận bao lâu.

### 10.1. Mối quan hệ giữa thời hạn và cache TTL

~~~text
Access token:
  lifetime        = 15 phút
  expires_at      = 09:15:00

RS cache:
  max positive TTL= 20 giây
  last check      = 09:04:55

Revocation:
  AS revoke       = 09:05:00
  RS có thể còn active cache đến khoảng 09:05:15
  tùy policy và độ tươi trạng thái
~~~

Khi token được dùng lúc 09:14:59, RS không được cache active=true đến 09:15:19. Phải giới hạn cache theo **thời gian còn lại tới exp**, khi exp được AS công bố.

### 10.2. Công thức TTL cache tích cực

~~~text
remaining = exp - now_epoch_seconds

positive_cache_ttl = max(
    0,
    min(
        max_cache_ttl_by_policy,
        remaining - clock_safety_margin
    )
)
~~~

Đồng thời, **mỗi cache hit** phải kiểm tra lại **now < exp**, issuer/audience/scope theo policy và sender proof của request nếu có.

**Không dùng access_token_lifetime = 900 seconds làm introspection_cache_ttl = 900 seconds**. Cách đó có thể khiến RS giữ quyết định active cũ gần như toàn bộ thời hạn token, làm mất lợi thế thu hồi nhanh của opaque reference token.

### 10.3. Nếu exp không được AS công bố

**exp là tùy chọn** theo RFC 7662. Một RS có thể:

1. Yêu cầu AS luôn cung cấp exp theo hợp đồng nội bộ.
2. Introspect mỗi request và không cache active=true.
3. Dùng positive cache TTL rất ngắn khi AS bảo đảm ngữ nghĩa active và rủi ro được chấp nhận.

**Không tự bịa exp** bằng cách cộng 24 giờ hoặc TTL mặc định mà không có bảo đảm từ AS. Nếu API nhạy cảm cần biết chính xác expiration để kiểm soát TTL cache, hãy thiết kế hợp đồng AS–RS đáp ứng nhu cầu đó.

### 10.4. Tốc độ thu hồi khác tốc độ hết hạn

| Cơ chế | Có thể chặn token khi nào? | Giới hạn cần hiểu |
|---|---|---|
| **Expiration** | Tại hoặc sau exp | Không cần sự kiện revoke |
| **Revocation tại AS** | Sau khi AS cập nhật trạng thái | Replica/RS cache có thể còn cũ |
| **Introspection mỗi request** | Khi RS nhận phản hồi trạng thái mới | Tăng latency và phụ thuộc AS |
| **Positive cache ngắn** | Khi cache hết hạn hoặc bị invalidation | Có cửa sổ stale bounded |
| **Chủ động đẩy invalidation** | Khi thông điệp được nhận/xử lý | Cần bảo đảm phân phối/độ trễ |
| **Sender constraint** | Khi người gửi không chứng minh được khóa | Không giải quyết mọi kịch bản Client bị chiếm quyền |

**TTL token ngắn không tương đương với revocation nhanh**, và revocation nhanh không tự loại bỏ rủi ro khi một token có audience/scope quá rộng.

## 11. AS và RS phải xử lý lỗi thế nào khi TTL ngắn?

TTL càng ngắn, Client càng thường xuyên cần xin token mới. Nếu AS mất kết nối, tác động có thể rõ hơn.

### 11.1. Client không nên refresh vô hạn

Client có thể làm mới token trước hạn, nhưng cần phân biệt:

- **Token gần hết hạn:** xin access token mới theo grant hợp lệ.
- **Refresh token bị revoked/invalid:** không thử lại liên tục bằng cùng credential.
- **AS timeout/5xx:** retry có giới hạn/backoff/jitter theo policy.
- **Resource API trả 403 insufficient_scope:** không giải quyết bằng refresh lặp lại với cùng scope.
- **Resource API trả 401 invalid_token:** có thể lấy token mới nếu grant còn hợp lệ, nhưng retry có giới hạn và phải hiểu nguồn lỗi.

### 11.2. RS không được fail open

Nếu RS cần introspection nhưng AS timeout, TLS lỗi hoặc caller credential lỗi:

- Có **cache đã xác minh còn hạn** và đúng ngữ cảnh → có thể dùng theo policy, không vượt exp.
- Không có cache hợp lệ → **không cấp quyền**.

Ví dụ response RS khi không thể xác minh vì hạ tầng:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json
Cache-Control: no-store

{"error":"token_validation_unavailable"}
~~~

**503** là ví dụ phân loại lỗi hạ tầng, khác với **401 invalid_token** khi AS đã xác minh token không hợp lệ.

### 11.3. Cảnh giác với token lifetime quá ngắn

Một token 30 giây có thể chưa chắc giảm rủi ro tốt nếu:

- Client và AS có clock skew lớn.
- Network latency hoặc queue khiến token tới RS gần lúc hết hạn.
- Hệ thống cấp token lại với tần suất quá cao, gây rate limit.
- Client refresh đồng thời tạo race ở refresh token rotation.
- RS vẫn cache kết quả introspection không phù hợp.

**TTL quá ngắn có thể khiến thiết kế kém ổn định mà không loại bỏ lỗ hổng chính.**

## 12. Ước lượng tác động hiệu năng và tải AS

Thay đổi TTL có thể tăng số lượt cấp token ngay cả khi lưu lượng API giữ nguyên.

### 12.1. Công thức gần đúng

Giả sử có **N Client/phiên đang hoạt động**, mỗi bên xin trung bình một access token mới mỗi **T giây** và hoạt động liên tục:

\[
\text{Token issuance QPS} \approx \frac{N}{T}
\]

Đây là ước tính sơ bộ **không tính refresh sớm, jitter, cache của Client, session không liên tục, retry và burst**.

Ví dụ **10.000 Client liên tục hoạt động**:

| Access token TTL | T (giây) | Issuance QPS trung bình xấp xỉ |
|---|---:|---:|
| 60 phút | 3600 | 2,8 |
| 30 phút | 1800 | 5,6 |
| 15 phút | 900 | 11,1 |
| 5 phút | 300 | 33,3 |
| 1 phút | 60 | 166,7 |

Thay 15 phút bằng 5 phút có thể làm **số lượt phát hành trung bình tăng khoảng 3 lần** trong mô hình này. Không có nghĩa 5 phút là sai; nó cho biết cần đo token endpoint capacity và resource consumption.

### 12.2. Tải introspection khác tải cấp token

Việc Client xin access token mới và việc RS introspect access token là hai luồng riêng.

Ước tính đơn giản:

~~~text
API requests per second (R) = 10.000
Introspection cache hit rate = 95%

Approximate introspection requests/s
    = R × (1 - 0.95)
    = 500 requests/s
~~~

**Con số này chỉ là minh họa**, vì cache hit rate thay đổi theo số token hoạt động, độ phân tán token, route policy, TTL, multi-issuer và cache invalidation.

Một TTL ngắn hơn có thể tạo **nhiều token mới**, giảm khả năng cache hit khi khóa cache theo token mới, nhưng không phải lúc nào tác động cũng tuyến tính. Cần đo bằng tải thực hoặc workload mô phỏng.

### 12.3. Tác động đến database/kho token

Opaque token thường có state record. Token lifetime ảnh hưởng:

- Số token còn active đồng thời.
- Thời gian phải giữ bản ghi, nếu retention gắn với expiration.
- Dung lượng index, memory, replication và backup.
- Tần suất cleanup và khả năng phát hiện revocation/replay.
- Số lượt token lookup/introspection.

Một ước tính retention:

~~~text
Token issuance rate:            100 token/second
Token lifetime:                 900 seconds
Retention after expiration:     300 seconds

Approximate stored records:
100 × (900 + 300) = 120.000 records
~~~

Đây là phép tính steady state giả định tốc độ cấp đều, không tính burst, refresh state, replica và audit.

**Không dùng storage TTL làm access token lifetime**; xóa bản ghi có thể muộn, nhưng token phải hết hiệu lực đúng mốc.

### 12.4. Đặt mục tiêu hiệu năng

Khi đánh giá TTL ứng viên, nên đo:

- Token endpoint QPS trung bình và peak.
- Token issuance latency p50/p95/p99.
- Tỷ lệ Client refresh thành công/thất bại.
- AS CPU/database write/replication latency.
- Introspection QPS, cache hit/miss, stale hit bị chặn.
- Resource API latency và lỗi 401/503.
- Revocation propagation delay.
- Burst sau deploy, restart, network recovery hoặc clock skew.

**Chọn TTL không chỉ bằng cách nhân chia QPS**; phải đối chiếu với mục tiêu bảo mật và trải nghiệm.

## 13. Cách chọn thời hạn theo phương pháp từng bước

### Bước 1 — Phân loại token theo ranh giới bảo mật

Không đặt một TTL duy nhất cho toàn tổ chức nếu hệ thống có nhiều profile khác biệt. Có thể phân loại:

- Resource/API: orders-api, payments-api, admin-api.
- Client type: confidential backend, public browser, native app.
- Grant: authorization_code, client_credentials, refresh.
- Scope risk: read-only, write, privileged.
- Audience: một API hay nhiều API.
- Sender constraint: Bearer, mTLS-bound, DPoP-bound.
- Mức quan trọng của tài nguyên/tenant.

### Bước 2 — Đặt tiêu chí an toàn

Ví dụ:

~~~text
Security objective:
  - Token dùng cho payment authorization không tồn tại quá lâu.
  - Không phát hành token audience rộng khi không cần.
  - Token revoked phải bị RS từ chối trong ngân sách đã công bố.
  - Client và RS không truyền credential ra ngoài TLS.
  - API phải kiểm tra scope, audience và quyền trên tài nguyên.
~~~

Cần làm tiêu chí **đo được**. Câu “token nên ngắn và an toàn” chưa phải policy đủ để triển khai.

### Bước 3 — Đặt tiêu chí vận hành

Ví dụ:

~~~text
Operational objective:
  - Token endpoint chịu được tải peak khi refresh.
  - Resource API đáp ứng latency SLO.
  - Client có cơ chế xin mới trước hạn an toàn.
  - AS outage không khiến hệ thống fail open.
  - Concurrency/rotation không tạo refresh storm.
~~~

### Bước 4 — Chọn tập TTL ứng viên

Thay vì chốt một con số từ cảm giác, thử các giá trị:

~~~text
Candidate A: 300 seconds
Candidate B: 600 seconds
Candidate C: 900 seconds
~~~

Các ứng viên cần được so sánh về **risk window, issuance load, lỗi Client, introspection cache strategy và độ phức tạp vận hành**.

### Bước 5 — Kiểm thử và đo đạc

- Mô phỏng token bị lộ ngay sau khi cấp.
- Mô phỏng thu hồi token khi RS có cache active=true.
- Mô phỏng token endpoint outage và nhiều Client refresh.
- Mô phỏng clock skew và request sát exp.
- Mô phỏng API nhiều audience, nhiều tenant và token sai scope.
- Đo latency, QPS, load, error rate và revocation lag.

### Bước 6 — Ban hành policy và theo dõi

Ghi rõ **ai sở hữu chính sách**, giá trị TTL có thể thay đổi ra sao, Client nào có ngoại lệ, nơi nào lưu metadata, quá trình migrate token cũ, và cảnh báo vận hành.

**Không đổi TTL âm thầm** rồi giả định mọi Client và RS sẽ tự hiểu đúng.

## 14. Bảng gợi ý chính sách mẫu cho một hệ thống

Bảng dưới đây chỉ là **minh họa**, không phải khuyến cáo thời hạn chuẩn áp dụng nguyên trạng.

| Profile | Audience / scope | Client | TTL ứng viên | Tại sao cần kiểm chứng? |
|---|---|---|---|---|
| **orders-read** | orders-api / orders:read | Confidential web backend | 900 giây | Cân đối rủi ro dữ liệu và tần suất xin token |
| **orders-write** | orders-api / orders:write | Confidential backend | 600 giây | Quyền ghi gây thay đổi nghiệp vụ |
| **payment-initiate** | payments-api / payments:initiate | Confidential service + proof | 300 giây | Tác động tài chính, cần chặn nhanh và kiểm tra giao dịch |
| **admin-operations** | admin-api / admin:write | Client có xác thực mạnh | 180 giây | Quyền cao; cần step-up và kiểm tra thao tác |
| **reporting-read** | reports-api / reports:read | Machine-to-machine | 900 giây | Cân bằng token QPS và tải batch |
| **mobile-user-api** | user-api / profile:read | Native app | 600 giây | Cần xem refresh policy, nền/offline và thiết bị |
| **long-running-job** | batch-api / job:execute | Worker riêng | 600 giây mỗi lần cấp | Không kéo dài một token để bao toàn bộ job |

**Tất cả giá trị đều chỉ là ví dụ**. Các API nhạy cảm có thể cần nhiều biện pháp ngoài TTL, hoặc thậm chí một mô hình ủy quyền giao dịch riêng.

### 14.1. Một ngoại lệ không tự trở thành mặc định

Nếu reporting batch cần token 30 phút do đặc thù hạ tầng, ngoại lệ nên ghi:

~~~text
exception_id: reporting-batch-01
reason: batch chạy qua scheduler với chu kỳ xác thực hạn chế
allowed_client: reporting-service
allowed_audience: reports-api
allowed_scopes: reports:read
ttl: 1800 seconds
risk_owner: security-team
review_after: kỳ rà soát chính sách tiếp theo
compensating_controls: workload identity, network policy, revocation monitoring
~~~

Đây là **mẫu quản trị**, không phải định dạng chuẩn OAuth. Không để ngoại lệ 30 phút ngầm được áp cho toàn bộ Clients chỉ vì nằm trong cùng service.

## 15. Policy-as-code: biểu diễn thời hạn theo profile

Một cấu hình minh họa của AS:

~~~yaml
access_token_policy:
  default_max_ttl_seconds: 900
  minimum_supported_ttl_seconds: 120

  profiles:
    orders_read:
      audience: "orders-api"
      scopes: ["orders:read"]
      allowed_client_types: ["confidential", "native"]
      max_ttl_seconds: 900

    orders_write:
      audience: "orders-api"
      scopes: ["orders:write"]
      allowed_client_types: ["confidential"]
      max_ttl_seconds: 600

    payments_initiate:
      audience: "payments-api"
      scopes: ["payments:initiate"]
      allowed_client_types: ["confidential"]
      required_sender_constraint: "mTLS_or_DPoP"
      max_ttl_seconds: 300

    privileged_admin:
      audience: "admin-api"
      scopes: ["admin:write"]
      allowed_client_types: ["confidential"]
      max_ttl_seconds: 180

  resource_server_cache:
    default_positive_ttl_seconds: 20
    sensitive_positive_ttl_seconds: 5

  time:
    clock_safety_margin_seconds: 2
~~~

**Đây là schema minh họa**, không phải cấu hình chính thức của một Authorization Server cụ thể. Không có nghĩa mọi phần mềm hỗ trợ những khóa này.

### 15.1. Chính sách cần những nguyên tắc nào?

1. **AS là nguồn quyết định TTL**, không chấp nhận Client tự chọn thời hạn vượt policy.
2. **Tối thiểu quyền:** TTL được quyết định cùng scope và audience được cấp.
3. **Giới hạn theo Client/grant:** không mọi Client dùng một giá trị cực đại.
4. **Không nâng cấp quyền khi refresh:** access token mới không được vượt grant/scope/audience.
5. **Có chính sách cho không đủ điều kiện:** nếu required sender constraint không đáp ứng, **không phát hành token với TTL dài hơn như một fallback**.
6. **Ghi metadata chính xác:** expires_at là kết quả của TTL thực sự được chọn.
7. **Có phiên bản policy:** phục vụ audit, migration và invalidation khi cần.

### 15.2. Không dùng “scope mạnh nhất” một cách tùy tiện

Nếu request gồm nhiều scope:

~~~text
orders:read orders:write
~~~

AS phải xác định theo policy token có được cấp cả hai không; nếu có, TTL không được vượt giới hạn áp dụng cho quyền **orders:write** trong ví dụ.

Nhưng nếu các scope thuộc **hai audience khác nhau**, AS có thể cần từ chối hoặc phát hành token riêng theo resource. **Chọn TTL ngắn nhất không hợp thức hóa việc cấp sai audience.**

## 16. Mã giả Authorization Server chọn TTL

Đoạn mã sau chỉ minh họa cách kết hợp các giới hạn; không phải thư viện OAuth hoặc mã production.

~~~python
def choose_access_token_ttl(client, grant, scopes, audience, policy):
    # Điều kiện đầu tiên là xác thực Client/grant và quyền hợp lệ.
    assert client.is_authenticated_when_required
    assert grant.is_authorized
    assert audience in client.allowed_audiences
    assert scopes.issubset(client.allowed_scopes)
    assert scopes.issubset(policy.scopes_for(audience))

    # Quy tắc bảo mật có thể từ chối cấp token, không chỉ giảm TTL.
    if policy.requires_sender_constraint(audience, scopes):
        if not client.has_approved_sender_constraint:
            raise TokenIssuanceDenied("sender_constraint_required")

    bounds = [
        policy.global_max_ttl_seconds,
        policy.max_ttl_for_client_type(client.type),
        policy.max_ttl_for_grant(grant.type),
        policy.max_ttl_for_audience(audience),
        policy.max_ttl_for_scopes(audience, scopes),
    ]

    # Chỉ áp hạn grant nếu loại grant/chính sách có ràng buộc này.
    if grant.expires_at is not None and policy.bound_access_token_to_grant:
        bounds.append(max(0, grant.expires_at - policy.now_epoch_seconds))

    ttl = min(bounds)
    if ttl < policy.minimum_supported_ttl_seconds:
        # Không tự tăng TTL quá giới hạn grant/risk.
        raise TokenIssuanceDenied("no_acceptable_lifetime")

    return int(ttl)
~~~

**Quan trọng:** đây là mô hình nội bộ **chọn giá trị tối đa được phép**. Để chọn TTL thực tế thấp hơn trần, policy có thể áp một mức mặc định/candidate riêng. Nếu chọn TTL khác nhau theo ngữ cảnh rủi ro, phải bảo đảm các giá trị đến từ nguồn đã xác thực, tránh attacker tự gửi thuộc tính “low risk”.

### 16.1. Phát hành opaque reference token

~~~python
def issue_opaque_access_token(request, now_epoch_seconds):
    client, grant = validate_client_and_grant(request)
    scopes, audience = authorize_scope_and_resource(request, client, grant)

    policy = load_trusted_ttl_policy(now_epoch_seconds)
    ttl_seconds = choose_access_token_ttl(
        client, grant, scopes, audience, policy
    )

    issued_at = now_epoch_seconds
    expires_at = issued_at + ttl_seconds

    # Không dùng timestamp làm secret của token.
    access_token = secure_random_reference(entropy_bits=256)
    digest = protected_lookup_digest(access_token)

    record = {
        "token_digest": digest,
        "token_class": "access_token",
        "issuer": "https://auth.example.vn",
        "client_id": client.id,
        "subject": grant.subject_if_any,
        "audience": audience,
        "scope": scopes,
        "issued_at": issued_at,
        "expires_at": expires_at,
        "status": "active",
        "policy_version": policy.version,
    }

    # Ghi trạng thái đủ nhất quán trước khi trả token.
    persist_token_record_atomically(record)

    return oauth_token_response(
        access_token=access_token,
        token_type="Bearer",
        expires_in=ttl_seconds,
        no_store=True,
    )
~~~

**Không được tự hiểu** rằng entropy_bits=256, giá trị TTL, bộ nhớ hay policy ở đây là đầy đủ cho hệ thống thực tế. Cần hiện thực Client authentication, consent/grant, uniqueness, storage, TLS, token binding và chống replay theo profile đang áp dụng.

### 16.2. TTL theo grant: ví dụ hạn còn lại

~~~text
AS now:              09:00
Grant expires_at:    09:03
Resource max TTL:    15 phút
Client max TTL:      10 phút

Nếu policy cấm access token vượt grant:
  remaining grant lifetime = 3 phút
  selected TTL <= 3 phút

Nếu minimum supported TTL = 2 phút:
  có thể cấp TTL 3 phút khi các điều kiện khác đạt.

Nếu grant còn 30 giây:
  Không được tăng token TTL thành 2 phút để đạt minimum;
  phải áp policy từ chối hoặc xử lý luồng cấp quyền khác.
~~~

**Không phải mọi access token bắt buộc hết hạn đồng thời với grant**: điều này do AS và profile định nghĩa. Phần trên chỉ minh họa tình huống policy có ràng buộc rõ.

## 17. Resource Server phải kiểm tra exp thế nào?

Khi RS đã introspect token, một pipeline có thể thực hiện:

~~~python
def validate_opaque_token_for_orders(token, now_epoch_seconds):
    info = trusted_introspection_or_valid_cache(token, audience="orders-api")

    if info.is_infrastructure_error:
        return reject(503, "token_validation_unavailable")

    if info.get("active") is not True:
        return reject(401, "invalid_token")

    if not verified_access_token_class(info):
        return reject(401, "invalid_token")

    if "orders-api" not in normalized_audiences(info.get("aud")):
        return reject(401, "invalid_token")

    # Ví dụ policy nội bộ yêu cầu exp bắt buộc.
    exp = info.get("exp")
    if type(exp) is not int or now_epoch_seconds >= exp:
        return reject(401, "invalid_token")

    if not sender_constraint_valid_if_required(info):
        return reject(401, "invalid_token")

    scopes = set(info.get("scope", "").split())
    if "orders:read" not in scopes:
        return reject(403, "insufficient_scope")

    return authorize_requested_order(
        principal=trusted_principal(info),
        order_id=current_order_id(),
    )
~~~

### 17.1. Quy tắc tại mốc biên

\[
\text{token chưa hết hạn} \iff now < exp
\]

**Tại now = exp, token đã hết hạn.** Không viết now <= exp nếu policy không chủ đích cho phép một leeway được đánh giá.

| now so với exp | Kết quả thời gian |
|---|---|
| now = exp − 2 giây | Chưa hết hạn |
| now = exp − 1 giây | Chưa hết hạn |
| **now = exp** | **Hết hạn** |
| now = exp + 1 giây | Hết hạn |

### 17.2. Epoch seconds và milliseconds

**exp trong introspection theo RFC 7662 sử dụng số nguyên Unix epoch seconds**. Không nhầm với JavaScript Date.now() trả milliseconds.

~~~text
exp_seconds       = 1893489300
exp_milliseconds  = 1893489300000

Nhầm exp_milliseconds thành giây
  -> có thể khiến token được coi còn hạn rất lâu.
~~~

Cần kiểm tra kiểu dữ liệu; không tự chuyển chuỗi/millisecond thành seconds bằng heuristic khi schema sai. Thực hiện chống overflow và đồng bộ clock giữa AS/RS.

### 17.3. Clock skew khác safety margin

- **Clock skew:** đồng hồ AS và RS lệch nhau, có thể làm token bị từ chối sớm hoặc muộn.
- **Leeway:** chính sách dung sai một số giây nếu được chấp thuận; có thể mở rộng cửa sổ token được nhận sau exp.
- **Cache safety margin:** trừ bớt TTL cache để tránh dùng entry quá sát exp.

**Bảo thủ:** đồng bộ clock, không tự gia hạn token qua exp, và cache hết hạn sớm hơn một chút để tránh sai lệch thời gian.

## 18. Client nên xin token mới trước hạn thế nào?

Một Client có access token với **expires_in=900** không nhất thiết phải đợi tới đúng giây cuối mới xin mới.

### 18.1. Proactive refresh

Ví dụ:

~~~text
issued_at_client_estimate = 09:00
expires_in = 900 seconds
planned_expiry = 09:15

Client bắt đầu xin token mới quanh 09:13:30
để có thời gian xử lý network và AS latency.
~~~

**90 giây là minh họa**, không phải ngưỡng phù hợp cho mọi TTL. Với token chỉ sống 120 giây, refresh trước 90 giây sẽ khiến Client xin lại quá thường xuyên.

Một mô hình:

~~~text
refresh_early = min(
    configured_max_early_window,
    lifetime_seconds * early_fraction
)

next_refresh_at = client_estimated_expiry - refresh_early - jitter
~~~

Cần giới hạn và kiểm thử trường hợp lifetime rất ngắn, đồng hồ lệch, trả lỗi và network delay; không dùng công thức này máy móc để tạo hàng nghìn request cùng lúc.

### 18.2. Single-flight tránh refresh storm

Nếu 100 HTTP requests của cùng Client đồng thời thấy token sắp hết hạn, không nên để tất cả xin token mới riêng.

~~~text
100 API requests
   └─ cùng nhận ra token gần hết hạn
       └─ 1 refresh / token issuance request
           └─ chia sẻ kết quả đã xác minh cho các request đang chờ
~~~

**Single-flight/lock** hữu ích, đặc biệt khi dùng refresh token rotation vì một refresh token không nên bị sử dụng đồng thời trái policy.

### 18.3. Không trông chờ token cũ tự được gia hạn

Khi Client xin access token B, access token A vẫn có expiration riêng. A không tự kéo dài hạn chỉ vì B tồn tại.

Nếu AS chủ động thu hồi A khi cấp B, Client/RS cần sẵn sàng cho việc A inactive trước exp. Không thiết kế retry bằng cách tiếp tục dùng A sau khi được xác nhận revoked.

### 18.4. API 401 không luôn có nghĩa exp đã qua

Một access token có thể bị từ chối vì sai issuer, audience, class, scope profile hoặc bị revoke. Client không nên **refresh vô hạn** khi gặp mọi lỗi 401.

HTTP **403 insufficient_scope** cần được xử lý như thiếu quyền phù hợp, không phải lỗi “token hết giờ”.

## 19. Request dài, hàng đợi và streaming

TTL ngắn có thể gây nhầm lẫn ở những thao tác lâu.

### 19.1. Request bắt đầu trước exp, kết thúc sau exp

Ví dụ:

~~~text
09:14:50  Client gửi request upload dài với token exp=09:15:00.
09:14:51  RS xác minh token còn hạn.
09:15:30  Upload vẫn chưa hoàn tất.
~~~

Có nhiều chính sách:

- **Xác minh lúc bắt đầu request:** phù hợp cho một số request ngắn/không nhạy cảm.
- **Kiểm tra lại trước commit/hành động quan trọng:** phù hợp khi tác động lớn và request chạy lâu.
- **Ngắt kết nối hoặc tái xác thực định kỳ:** phù hợp một số streaming/WebSocket.
- **Chuyển sang job credential riêng:** phù hợp tác vụ nền lâu, không giữ nguyên token người dùng mãi.

OAuth không áp một quy tắc duy nhất cho tất cả. Nhưng **một lần kiểm tra trước exp không tự động là quyền vô thời hạn** để thực hiện mọi thao tác sau đó.

### 19.2. Job kéo dài hàng giờ

Một thiết kế không tốt:

~~~text
Batch cần chạy 6 giờ
    -> cấp một Bearer access token TTL=8 giờ
    -> mọi worker dùng cùng token
~~~

Rủi ro là một credential có thời hạn dài và phạm vi rộng, dễ bị lộ ở worker/log.

Có thể thiết kế:

1. Scheduler hoặc worker có danh tính được xác thực.
2. Mỗi tác vụ nhận access token ngắn hạn theo audience/scope cần thiết.
3. Worker xin token mới khi cần theo grant được phép.
4. Quyền trên dữ liệu được kiểm tra ở thời điểm tác vụ nhạy cảm.
5. Việc hủy job hoặc rút quyền được phản ánh qua AS/RS policy.

Không có nghĩa mọi batch cần token exchange; chọn giải pháp theo danh tính workload và cách ủy quyền.

### 19.3. API streaming/WebSocket

Cần thống nhất:

- Thời điểm xác thực token lần đầu.
- Có heartbeat/reauthentication không?
- Khi exp tới, kết nối bị đóng hay chỉ những hành động mới bị chặn?
- Khi token revoked sớm, mất bao lâu để phiên streaming ngừng quyền?
- Nếu Client thay token, cơ chế thay credential có chống replay không?

TTL là yếu tố của session protocol, nhưng không thay chính sách ứng dụng về quyền của kết nối kéo dài.

## 20. Tình huống thực tế: chọn giữa 5, 15 và 60 phút

### 20.1. Bối cảnh

Một doanh nghiệp có:

~~~text
Authorization Server: auth.example.vn
Resource API A: orders-api
Resource API B: payments-api
Client A: order-web (confidential backend)
Client B: payment-worker (confidential service)
Opaque token: random reference + AS state
RS introspection: có cache theo policy
~~~

Bên phát triển đề nghị **60 phút cho mọi access token** vì dễ triển khai và giảm lượt xin token.

### 20.2. Vấn đề

Với token Bearer có thể bị lộ:

- 60 phút mở rộng cửa sổ sử dụng token nếu attacker lấy được token sớm.
- payments-api có tác động cao hơn orders-api.
- Client không đồng nhất về khả năng bảo vệ token.
- Introspection cache quá dài có thể làm RS chưa biết token đã revoke.
- Việc chọn TTL theo khả năng chịu tải AS có thể bỏ qua chi phí bảo mật.

### 20.3. Phương án thử nghiệm

Nhóm đề nghị thử:

~~~text
orders-read:
  TTL ứng viên = 900 giây
  Audience     = orders-api
  Scope        = orders:read
  Cache policy = TTL ngắn, không vượt exp

payments-initiate:
  TTL ứng viên = 300 giây
  Audience     = payments-api
  Scope        = payments:initiate
  Cache policy = chặt hơn; có thể introspect fresh trước thao tác nhạy cảm
  Sender constraint = theo threat model, không fallback im lặng
~~~

Không phải cứ giảm TTL là đủ. Nhóm còn phải bảo vệ log, khóa Client, quy trình giao dịch và ownership/tenant.

### 20.4. Đánh giá vận hành

Họ đo:

- Token issuance QPS tăng bao nhiêu so với cấu hình 60 phút.
- Client có xin lại token đúng lịch, không tạo burst?
- AS outage ảnh hưởng bao lâu trước khi token hiện có hết hạn?
- Revocation latency tại mọi RS/region.
- Tỷ lệ sai exp do clock skew.
- Số lỗi 401 do Client dùng token hết hạn.
- Thao tác thanh toán có nhận token sai audience/scope không?

Nếu kết quả không đáp ứng SLO, không nhất thiết kéo TTL tăng ngay. Có thể cần **tối ưu token caching phía Client, scale AS, giảm retry storm hoặc phân phối introspection cache an toàn**.

### 20.5. Quyết định có thể giải thích

Một quyết định mẫu:

> orders-api dùng access token TTL 15 phút vì tải Client/AS phù hợp và rủi ro được kiểm soát bằng audience/scope/thu hồi; payments-api dùng TTL 5 phút cùng kiểm tra giao dịch và sender constraint theo policy. Hai lựa chọn được giám sát về tải AS, lỗi refresh và độ trễ revocation, có lịch rà soát và quy trình ngoại lệ.

**Các con số chỉ minh họa cách ghi quyết định dựa trên bằng chứng**, không phải kết luận áp dụng sẵn cho mọi doanh nghiệp.

## 21. Những lỗi hay gặp khi chọn TTL

| Lỗi | Vì sao nguy hiểm hoặc bất tiện? | Cách khắc phục |
|---|---|---|
| **Đặt TTL thật dài để giảm tải AS** | Cửa sổ replay lớn, giảm khả năng thu hồi nhanh | Đo tải và tối ưu issuance/cache riêng |
| **Đặt TTL cực ngắn cho mọi Client** | Refresh storm, lỗi clock skew, UX kém | Phân profile theo rủi ro/khả năng xin lại |
| **Chọn một TTL cho mọi scope/audience** | Quyền nhạy cảm và ít nhạy cảm không được phân biệt | Policy theo resource/scope/Client |
| **Dùng expires_in do Client tự khai** | Client tự tăng tuổi token | AS quyết định và lưu expiration |
| **Nhầm expires_in và exp** | Token bị coi sống hàng triệu giây hoặc hết hạn ngay | Tách relative seconds và epoch seconds |
| **Dùng now <= exp** | Chấp nhận token tại đúng mốc hết hạn | now < exp |
| **Không đồng bộ clock** | Từ chối sớm hoặc chấp nhận muộn | Clock sync, giám sát drift |
| **Đồng nhất session TTL với access token TTL** | Token quá dài vì UI session | Tách credential/access/session |
| **Đồng nhất refresh token TTL với access token TTL** | Rotation/replay policy sai | Vòng đời riêng |
| **Access token mới tự gia hạn token cũ** | Lỗi quản lý trạng thái token | Mỗi token có expiration riêng |
| **Introspection cache TTL bằng token lifetime** | Revocation bị chậm kéo dài | Positive cache TTL ngắn, bounded |
| **Thiếu exp rồi cho sống vô thời hạn** | RS không giới hạn được cache | Hợp đồng AS–RS, fail closed khi thiếu bằng chứng |
| **Dựa record TTL để xác minh active** | Record chưa xóa sau exp vẫn có thể active sai | Logical expiration, status, grant |
| **Thu hồi chỉ giảm TTL bản ghi** | Trong lúc key còn, RS vẫn có thể nhận | Đổi trạng thái logic/deny state |
| **Multi-audience để tiện gọi mọi API** | Blast radius lớn | Token riêng cho resource khi phù hợp |
| **Coi TLS/entropy đủ bảo mật** | Token lộ tại endpoint vẫn có thể replay | Scope, audience, TTL, sender constraint |
| **Cho token DPoP fallback Bearer** | Bỏ qua proof, tăng replay | Chặn downgrade |
| **Không tính load refresh của nhiều instance** | AS quá tải khi token đồng loạt hết hạn | Jitter, single-flight, capacity planning |
| **AS outage thì RS nhận token đã hết exp** | Fail open | Cache hợp lệ đúng hạn hoặc 503 |
| **Không test request sát exp** | Lỗi biên/latency ở production | Fake clock và integration test |
| **Không theo dõi policy version** | Migration/caching không rõ token nào theo policy nào | Lưu version, audit và rollout |
| **Chỉ xem TTL như hằng số trong source code** | Khó đánh giá/điều chỉnh, nhiều ngoại lệ không kiểm soát | Policy có chủ sở hữu, test và change control |

## 22. Ma trận kiểm thử lựa chọn thời hạn

| Kịch bản | Kết quả mong đợi |
|---|---|
| Client xin TTL vượt giới hạn policy | AS không cấp TTL vượt giới hạn |
| Client đúng grant nhưng scope nhạy cảm | Áp TTL và kiểm soát tương ứng scope |
| Client xin audience ngoài quyền | Từ chối, không bù bằng TTL ngắn |
| Một request chứa nhiều scope hợp lệ | TTL không vượt trần quyền được cấp |
| Token chỉ dành orders-api gọi payments-api | Từ chối dù chưa hết hạn |
| Token active, đúng audience/scope, now < exp | Tiếp tục phân quyền đối tượng |
| **now = exp** | **Từ chối** |
| now > exp | Từ chối |
| exp là string hoặc null khi policy require exp | Không tự ép kiểu/tự gia hạn |
| exp gửi milliseconds thay seconds | Phát hiện schema sai và từ chối |
| AS đã revoke trước exp | Introspection mới xác nhận inactive |
| RS cache hit sau exp | Từ chối, không dùng active cũ |
| RS positive cache TTL lớn hơn token remaining | TTL bị cắt theo exp |
| AS không công bố exp, RS require exp | Từ chối theo hợp đồng |
| AS không công bố exp, RS cho phép theo policy | Introspect fresh/cache rất ngắn, không coi vô thời hạn |
| Token được refresh thành B | B có expiration riêng, A không tự được kéo dài |
| Refresh token đã bị revoke | Không cấp access token mới dựa trên secret đúng |
| Public Client nhúng client_secret | Không coi là bảo vệ danh tính Client bí mật |
| DPoP token thiếu proof | Từ chối dù exp còn xa |
| mTLS-bound token sai chứng thư | Từ chối |
| Mạng chậm và request sát hạn | Chính sách timeout/refresh phù hợp; không tự kéo exp |
| AS outage, RS không có cache hợp lệ | Fail closed, lỗi hạ tầng |
| AS outage, cache đã xác minh còn hạn | Chỉ dùng trong giới hạn policy và exp |
| 10.000 Client refresh đồng thời | Jitter/single-flight/rate limiting không gây storm ngoài mục tiêu |
| Token issuance QPS tăng khi TTL giảm | Được đo và đánh giá trước rollout |
| Token store ghi thất bại | AS không trả token thành công chưa thể introspect |
| Policy TTL giảm sau khi A được cấp | Token mới tuân chính sách mới; A xử lý theo trạng thái/ràng buộc hiện hành |
| Policy TTL tăng sau khi A được cấp | A không tự kéo dài expiration đã lưu |
| Client clock chạy nhanh/chậm | Được kiểm thử, không làm RS chấp nhận quá exp |
| Grant gần hết hạn nhưng min TTL lớn hơn remaining | Không tự nâng TTL vượt grant nếu policy cấm |
| Request streaming qua exp | Áp quy tắc tái xác thực/commit đã tài liệu hóa |
| Token đúng audience/scope nhưng sai tenant | Từ chối theo domain policy |
| Một token bị lộ qua log | Thực hiện revoke/ứng cứu; không chỉ trông chờ TTL |
| Thay đổi TTL cho reporting batch | Có ngoại lệ có chủ, thời hạn rà soát và test |
| RS introspection caller credential hết hạn | Không nhầm với token của Client hết hạn |

### 22.1. Kiểm thử với fake clock

~~~text
issued_at = 1893488400
expires_at = 1893489300

now = 1893489299 -> chưa hết hạn
now = 1893489300 -> hết hạn
now = 1893489301 -> hết hạn
~~~

Sử dụng **fake clock** để kiểm thử mốc biên ổn định. Không dựa vào sleep trong test rồi hy vọng hệ thống chạy đúng tới giây.

### 22.2. Kiểm thử thu hồi và cache

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant R as Resource Server
    participant A as Authorization Server
    C->>R: Gọi API với opaque access token
    R->>A: Introspection
    A-->>R: active=true, exp, aud, scope
    R->>R: Cache trong TTL giới hạn
    Note over A: Token bị revoked trước exp
    C->>R: Gọi lại khi cache cũ còn tồn tại
    R->>R: Áp cache policy và expiration
    Note over R,A: Cache hết hạn hoặc nhận invalidation
    R->>A: Introspection lại
    A-->>R: active=false
    R-->>C: 401 invalid_token
~~~

**Yêu cầu kiểm thử:** đo cửa sổ chấp nhận token sau revocation theo policy; không xem một lần kiểm thử happy path là chứng minh khả năng thu hồi nhanh.

### 22.3. Kiểm thử hành vi Client khi token hết hạn

- Tính thời hạn xin lại theo expires_in, có safety window.
- Không xin lại với cùng refresh token từ nhiều thread trái rotation policy.
- Không refresh vô hạn khi AS/RS trả lỗi hạ tầng hoặc scope.
- Không gửi token qua HTTP/query hay log raw token.
- Không tự gửi expires_in tùy ý lên AS để yêu cầu TTL vượt giới hạn.

## 23. Checklist khi quyết định và triển khai TTL

- [ ] Mô tả rõ mục đích access token và Resource Server nhận token.
- [ ] Phân loại Client type, grant, audience và scope theo rủi ro.
- [ ] Có threat model về token theft/replay và mức thiệt hại.
- [ ] Không coi TTL ngắn là giải pháp thay thế audience/scope/tenant authorization.
- [ ] Chọn TTL dựa trên giới hạn policy của AS; Client không tự quyết.
- [ ] Có trần TTL theo resource, scope, Client/grant và risk profile.
- [ ] Đánh giá sender constraint DPoP/mTLS ở kịch bản cần chống replay mạnh.
- [ ] Không hạ cấp token sender-bound sang Bearer khi proof sai.
- [ ] Phân biệt access token lifetime với refresh token, grant và UI session.
- [ ] AS tính issued_at/expires_at từ nguồn thời gian tin cậy.
- [ ] expires_in phản ánh khoảng thời gian sống thực tế được cấp.
- [ ] RS dùng exp nếu có và kiểm tra now < exp.
- [ ] Có hợp đồng rõ khi introspection thiếu exp; không coi không hạn.
- [ ] AS và RS đồng bộ clock; kiểm soát leeway/safety margin.
- [ ] Positive introspection cache TTL không vượt remaining lifetime.
- [ ] Có ngân sách phát hiện revocation và giám sát độ trễ.
- [ ] Cache key phân biệt token/issuer/audience/tenant/policy.
- [ ] Record TTL/purge_after không thay logical expiration của token.
- [ ] Client có proactive refresh, giới hạn retry và single-flight phù hợp.
- [ ] Không cấp token chưa được lưu trạng thái đủ nhất quán.
- [ ] AS outage không khiến RS fail open.
- [ ] Có dữ liệu về token issuance QPS, introspection QPS, Client refresh lỗi.
- [ ] Kiểm thử mốc now=exp, clock skew, cache stale, revoke và multi-region.
- [ ] Đánh giá request dài/streaming/job theo chính sách tái xác thực.
- [ ] Mọi ngoại lệ TTL đều có chủ sở hữu, lý do, kiểm soát bù trừ và lịch rà soát.
- [ ] Thay đổi policy có kế hoạch rollout, test và rollback; token cũ không tự kéo dài hạn.
- [ ] Không log raw access token, refresh token, Client secret hoặc credentials introspection.

## 24. Câu hỏi ôn tập

1. Vì sao OAuth 2.0 không thể có một TTL access token phù hợp cho tất cả Resource API?
2. Thế nào là cửa sổ sử dụng tối đa của Bearer token bị đánh cắp khi chưa có revoke?
3. Nếu token 15 phút bị lộ ngay sau cấp, TTL giới hạn rủi ro trong bao lâu?
4. Công thức thời gian còn lại trung bình **L/2** dựa trên giả định gì và vì sao không nên xem đó là xác suất thực tế?
5. **expires_in** khác **exp** và **expires_at** ở điểm nào?
6. Access token TTL có bằng refresh token lifetime hoặc user session timeout không?
7. Vì sao cùng một Client có thể nhận TTL khác nhau cho orders:read và payments:initiate?
8. Nếu audience sai, có thể giảm TTL xuống 30 giây để cho phép token gọi API đích không?
9. Bearer token và DPoP/mTLS-bound token có khác nhau về khả năng replay không?
10. Tại sao DPoP không cho phép tăng TTL vô hạn?
11. TTL token ngắn có đảm bảo revocation được tất cả RS nhìn thấy ngay không?
12. Khi AS trả exp, RS nên giới hạn positive cache TTL bằng những thông số nào?
13. Nếu introspection response thiếu exp, RS có nên tự đặt thời hạn một ngày không?
14. Vì sao 10.000 Client dùng TTL 5 phút có thể tạo tải cấp token lớn hơn TTL 15 phút?
15. Công thức ước lượng issuance QPS = N/T không xét những yếu tố nào?
16. Client nên xử lý ra sao khi 100 request cùng phát hiện access token sắp hết hạn?
17. Nếu Client vừa nhận token B, token A có tự được gia hạn hay không?
18. Vì sao AS outage và token expired là hai tình huống khác nhau?
19. Khi một upload bắt đầu trước exp nhưng commit sau exp, API cần định nghĩa chính sách gì?
20. TTL của record ở Redis có nên được dùng làm bằng chứng duy nhất active=true không?
21. Nếu policy TTL giảm, access token đã phát hành có tự thay expires_at không?
22. Những loại metric và test nào cần có trước khi giảm TTL production từ 15 xuống 5 phút?
23. Vì sao phải có review owner cho ngoại lệ TTL dài?
24. Vì sao một token đúng hạn và scope vẫn có thể bị từ chối do tenant/ownership?
25. Tại sao bảo vệ token khỏi xuất hiện trong log thường quan trọng không kém việc giảm lifetime?

**Ghi nhớ:** **Chọn thời hạn access token phù hợp là quyết định dựa trên rủi ro và dữ liệu vận hành**, không phải lấy một con số cố định từ OAuth hay từ định dạng opaque. Một TTL hợp lý phải xét **loại Client, grant, scope, audience, tác động nếu token lộ, khả năng xin mới, sender constraint, revocation lag, introspection cache và năng lực AS/RS**. Authorization Server quản lý expiration; Resource Server kiểm tra **active, exp, audience, scope và quyền tài nguyên**. TTL của access token không phải TTL bản ghi hay cache. Khi không xác minh được trạng thái, hệ thống phải **fail closed** thay vì tự gia hạn quyền.

## Tài liệu tiêu chuẩn tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): grant, access token, refresh token, expires_in trong phản hồi token endpoint.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): bảo vệ bearer token, TLS, phạm vi sử dụng và lỗi invalid_token.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): active, exp và caching introspection.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): vô hiệu hóa token trước expiration.
- [RFC 7519 — JSON Web Token, mục 4.1.4](https://www.rfc-editor.org/rfc/rfc7519#section-4.1.4): ngữ nghĩa exp và NumericDate.
- [RFC 7636 — Proof Key for Code Exchange by OAuth Public Clients](https://www.rfc-editor.org/rfc/rfc7636): PKCE cho authorization code flow.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): xác định resource/audience khi cấp access token.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): đổi token theo resource/subject/actor và chính sách.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS và sender-constrained token.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): proof-of-possession và giới hạn replay.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): thực hành bảo mật OAuth hiện đại.
