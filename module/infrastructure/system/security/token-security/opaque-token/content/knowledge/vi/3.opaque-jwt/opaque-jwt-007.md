# Khi nào chọn opaque access token thay vì JWT?

Trong hệ thống OAuth 2.0, **opaque access token** thường phù hợp khi đội ngũ muốn **Authorization Server (AS) giữ vai trò nguồn quyết định trạng thái token**, còn **Resource Server (RS)** kiểm tra hiệu lực qua một giao diện tin cậy, điển hình là **token introspection**. Lựa chọn này hữu ích nếu hệ thống có nhu cầu thu hồi token trước khi hết hạn, muốn hạn chế metadata được bộc lộ trực tiếp trong chuỗi token, và có thể vận hành hạ tầng xác minh trực tuyến với độ trễ, khả năng chịu lỗi đã được tính toán.

**JWT access token** thường thuận lợi hơn khi nhiều RS cần xác minh token cục bộ, với độ trễ thấp và ít phụ thuộc vào AS trong mỗi yêu cầu. Tuy nhiên, kiểm tra chữ ký và thời hạn không tự phản ánh một lệnh thu hồi vừa xảy ra ở AS.

Bài thuộc chương **Opaque và JWT** của module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`. Mục tiêu là **ra quyết định kiến trúc có căn cứ**: khi nào chọn opaque, khi nào JWT phù hợp hơn, và nếu chọn opaque thì phải thiết kế `scope`, `audience`, thời hạn, thu hồi, cache và chịu lỗi ra sao.

> **Nguyên tắc cốt lõi:** Chọn opaque vì *mô hình xác minh và kiểm soát trạng thái* phù hợp với yêu cầu hệ thống; không chọn chỉ vì token trông ngắn, khó đọc hoặc vì cho rằng opaque tự động an toàn hơn JWT.

## 1. Trước tiên, xác định đang so sánh điều gì

**Opaque token** là access token mà RS **không tự khai thác được metadata có thể tin cậy từ chính chuỗi token**. AS có thể lưu bản ghi về chủ thể, client, scope, audience, thời hạn và trạng thái thu hồi. RS kiểm tra các thông tin này qua AS hoặc một cơ chế xác minh đáng tin cậy đã được thỏa thuận. Opaque token có thể là chuỗi ngẫu nhiên khó đoán hoặc có cấu trúc nội bộ mà RS không diễn giải.

**JWT (JSON Web Token)** là một định dạng token có cấu trúc. Khi JWT được sử dụng làm access token và cho phép xác minh cục bộ, RS đọc claim và **xác minh chữ ký cùng các điều kiện** như issuer, audience, thời hạn, thuật toán được phép, khóa phù hợp và token profile. **Giải mã payload** không tương đương với xác minh.

Hai khái niệm không phải hai hình thức loại trừ tuyệt đối: một access token dạng JWT **cũng có thể được introspect**, và có hệ thống sử dụng nhiều dạng token cho các RS khác nhau. Trong bài này, so sánh thực dụng là:

- **Phương án A — Opaque + introspection:** RS thường hỏi AS về trạng thái và metadata của token, có thể cache kết quả theo chính sách.
- **Phương án B — JWT + xác minh cục bộ:** RS thường xác minh chữ ký và claim bằng khóa/chính sách đã cấu hình mà không cần hỏi AS mỗi lần. Nếu muốn biết thu hồi sớm, phải bổ sung cơ chế trạng thái.

### Ví dụ cùng một quyền truy cập

Client gọi API:

```http
GET /orders/ord-42 HTTP/1.1
Host: api.example.com
Authorization: Bearer opq_p8Fs62Gk5mTn...
```

Nếu đây là opaque token, Orders API không được suy ra `sub`, `scope` hay `exp` chỉ từ chuỗi `opq_p8Fs62Gk5mTn...`. Nó phải xác minh qua AS hoặc cơ chế được tin cậy.

Nếu access token là JWT, RS có thể đọc các claim nhưng **chỉ được tin và sử dụng sau khi kiểm tra chữ ký, thuật toán, khóa, issuer, audience, thời hạn và các ràng buộc áp dụng**.

Trong cả hai trường hợp, RS còn phải quyết định người hoặc ứng dụng đó có được xem **đơn hàng `ord-42` cụ thể** hay không. Định dạng token không thay thế phân quyền nghiệp vụ.

## 2. Sáu câu hỏi quyết định việc chọn opaque

Trước khi quyết định, nhóm thiết kế nên trả lời sáu câu hỏi:

| Câu hỏi thiết kế | Tín hiệu nghiêng về opaque | Tín hiệu nghiêng về JWT xác minh cục bộ |
|---|---|---|
| **1. Cần vô hiệu hóa sớm đến mức nào?** | Thu hồi token trước `exp` là yêu cầu thường xuyên, cần thay đổi trạng thái tại nguồn và RS kiểm tra lại trong giới hạn định trước | Có thể chấp nhận access token ngắn hạn tiếp tục hợp lệ tới `exp`, hoặc đã có cơ chế thu hồi riêng |
| **2. Có cho phép xác minh trực tuyến không?** | RS có kết nối đáng tin cậy tới AS/introspection; độ trễ và tính sẵn sàng chấp nhận được | RS cần tiếp tục xác minh khi tách mạng, ở edge/offline hoặc khi AS không truy cập được |
| **3. Mức độ nhạy cảm của metadata?** | Muốn giảm việc tiết lộ claim trong token cho bên đang cầm token, chỉ công bố metadata cho RS được phép | Claim được thiết kế tối thiểu và có thể đọc bởi bên cầm token, hoặc có cơ chế bảo vệ khác |
| **4. Lưu lượng và số RS ra sao?** | Đủ khả năng cấp tài nguyên vận hành cho introspection/cache; muốn tập trung logic trạng thái | Lưu lượng rất lớn và cần kiểm tra cục bộ trên nhiều RS với chi phí thấp |
| **5. Độ phức tạp muốn đặt ở đâu?** | Sẵn sàng vận hành AS, kho trạng thái, introspection, cache và chính sách lỗi | Sẵn sàng quản lý khóa, xoay khóa, chữ ký, claim và hồ sơ token tại từng RS |
| **6. Quyền truy cập có thay đổi thường xuyên?** | Muốn AS phản ánh kịp thời *trạng thái token* hay metadata được cập nhật theo hợp đồng kiểm tra | Quyền trong token khá ổn định tới khi hết hạn; thay đổi khẩn cấp có cơ chế khác |

Không câu hỏi nào tự mình quyết định toàn bộ kiến trúc. Đặc biệt, yêu cầu “thu hồi ngay” cần được lượng hóa: **thu hồi tại AS** và **RS ngừng chấp nhận token** có thể xảy ra ở các thời điểm khác nhau nếu có cache.

## 3. Trường hợp nên ưu tiên opaque

### 3.1. Thu hồi trước hạn là một phần quan trọng của sản phẩm

Một hệ thống quản trị có thể cần vô hiệu hóa access token khi:

- Nhân viên nghỉ việc hoặc tài khoản bị khóa.
- Người dùng chủ động chấm dứt một phiên đăng nhập.
- Bộ phận bảo mật phát hiện token bị lộ.
- Client OAuth bị vô hiệu hóa.
- Quyền hoặc trạng thái phiên được cập nhật tại AS và hệ thống yêu cầu phản ánh thay đổi theo hợp đồng kiểm tra.

Với opaque token, AS có thể lưu trạng thái `revoked` hoặc loại bỏ liên kết token. Lần introspection tiếp theo có thể trả:

```json
{
  "active": false
}
```

RS phải từ chối token khi nhận `active: false`. **Độ nhanh của thu hồi** phụ thuộc vào việc RS có introspect ngay hay vẫn sử dụng kết quả `active: true` còn trong cache.

**Ví dụ:** Chính sách nêu “token bị thu hồi phải hết khả năng dùng tại API trong khoảng tối đa 15 giây”. Opaque + introspection có thể đáp ứng **nếu** AS cập nhật trạng thái kịp thời, cache dương có TTL không vượt giới hạn đã tính, RS không tự dùng stale vượt hạn, và độ trễ đồng bộ đã được xem xét. Chỉ việc chọn opaque **không tự bảo đảm** mốc 15 giây.

JWT cục bộ cũng có thể đáp ứng yêu cầu thu hồi sớm nếu thiết kế thêm danh sách thu hồi, kiểm tra trạng thái, khóa phiên hoặc cơ chế tương đương. Khi đó lợi thế “không cần truy vấn trạng thái” của JWT giảm đi; việc so sánh nên xét **giải pháp hoàn chỉnh**.

### 3.2. Không muốn phát tán metadata trong access token

Payload của JWT **chỉ được ký** thường có thể được giải mã và đọc bởi bên sở hữu token. Nếu nhúng quá nhiều dữ liệu như email, nhóm nội bộ, quyền nhạy cảm, thông tin tổ chức, các giá trị đó có thể xuất hiện ở client, proxy, môi trường debug hoặc log khi token bị lộ.

Opaque token giúp RS lấy thông tin cần thiết từ AS qua một kênh có xác thực, ví dụ:

```json
{
  "active": true,
  "sub": "user-123",
  "client_id": "portal-web",
  "scope": "orders:read",
  "aud": "https://api.example.com/orders",
  "exp": 1924992000
}
```

Trong mô hình này, **client cầm token không tự đọc được metadata tin cậy từ token**, còn AS kiểm soát metadata được trả cho RS. Đây là lợi ích giảm lộ dữ liệu, **không đồng nghĩa mã hóa toàn bộ hệ thống**: AS vẫn cần bảo vệ kho dữ liệu, introspection response, quyền truy vấn và log; bearer token bị đánh cắp vẫn có thể bị sử dụng nếu chưa bị vô hiệu hóa.

Nếu cần token mang claim nhưng vẫn bảo vệ tính bí mật trước bên trung gian, có thể xem xét token được mã hóa theo mô hình phù hợp. Đây là một thiết kế khác, với chi phí quản lý khóa và triển khai riêng.

### 3.3. Muốn một nguồn quản lý trạng thái token tập trung

Trong hệ thống có nhiều ứng dụng và API, nhóm nền tảng có thể muốn AS làm trung tâm quản lý:

- Token đã phát hành cho client nào.
- Token thuộc phiên/đối tượng nào.
- Token được phép đến resource server nào.
- Token đã hết hạn, bị thu hồi hay bị vô hiệu vì chính sách nào.

Resource Server nhận metadata qua introspection và triển khai **cùng hợp đồng xác minh**, hạn chế logic xác định trạng thái token bị phân tán ở nhiều API. Điều này hữu ích khi tổ chức có đội quản lý danh tính tập trung và có thể vận hành AS ổn định.

Tuy vậy, **trạng thái token** và **phân quyền nghiệp vụ** là hai việc khác nhau. Ngay cả khi AS trả `active: true` và `orders:read`, Orders API vẫn kiểm tra quyền xem đơn hàng theo dữ liệu tại Orders API. Opaque không làm cơ sở dữ liệu quyền nghiệp vụ tự động đồng bộ.

### 3.4. Muốn hạn chế lượng thông tin nằm trong access token và giữ quyền diễn giải ở AS

Một token dạng tham chiếu cho phép thay đổi schema metadata nội bộ, quy trình thu hồi và cơ chế lưu trữ mà client không cần biết. Điều này có ích khi ứng dụng client phân tán nhiều phiên bản hoặc không đáng tin cậy để xử lý claim nội bộ.

Tuy nhiên, **hợp đồng introspection giữa AS và RS vẫn phải ổn định**. Nếu `aud`, `scope` hay `sub` đổi ý nghĩa tùy phiên bản mà không phối hợp, RS có thể ra quyết định sai dù token vẫn là opaque.

## 4. Trường hợp opaque có thể không phải lựa chọn phù hợp

### 4.1. Resource Server phải xác minh khi không kết nối được AS

Ví dụ một API chạy ở thiết bị biên, hệ thống nội bộ phân vùng mạng, hoặc dịch vụ cần xác minh access token trong thời gian dài mà **không có kênh trực tuyến tới AS**.

Opaque token dựa trên introspection sẽ gặp bài toán: khi cache hết hạn hoặc token chưa từng được kiểm tra, RS không có bằng chứng mới để chấp nhận token. Mở rộng TTL hay cho dùng cache cũ tăng khả năng chấp nhận token đã bị thu hồi.

JWT xác minh cục bộ có thể phù hợp hơn nếu RS đã có khóa xác minh tin cậy và chính sách kiểm tra issuer, audience, thời hạn; đồng thời hệ thống **chấp nhận độ trễ thu hồi** tương ứng. JWT không loại bỏ hoàn toàn phụ thuộc hạ tầng: việc phân phối/đổi khóa và đồng bộ chính sách vẫn cần vận hành.

### 4.2. Yêu cầu độ trễ rất thấp và lưu lượng kiểm tra cực lớn

Introspection thường có round trip mạng, tiêu tốn kết nối, CPU, khả năng xử lý và dung lượng kho trạng thái AS. Ở hàng loạt yêu cầu API, nếu không cache hay tối ưu, độ trễ xác minh có thể trở thành nút thắt.

JWT cho phép RS xác minh cục bộ, thường giảm phụ thuộc mạng trong đường xử lý request. Cần lưu ý xác minh chữ ký vẫn có chi phí CPU và quản lý khóa; “JWT luôn nhanh hơn” không phải kết luận đúng cho mọi hệ thống. Có cache và kết nối gần, opaque có thể đáp ứng yêu cầu thực tế.

### 4.3. AS chưa đủ khả năng vận hành hoặc introspection chưa bảo đảm

Chọn opaque khi AS thiếu endpoint introspection ổn định, không có xác thực RS, giới hạn tải hoặc monitoring tốt có thể khiến mọi API phụ thuộc vào một điểm lỗi.

Các phương án gồm cải thiện hạ tầng AS, xây dựng cache và kế hoạch chịu lỗi, hoặc chọn JWT cục bộ nếu phù hợp yêu cầu. Việc xác minh token không nên phụ thuộc vào một endpoint không được bảo vệ, thiếu SLA hoặc không có khả năng mở rộng.

### 4.4. Cần sử dụng token qua nhiều vùng mạng độc lập

Hệ thống nhiều khu vực địa lý hoặc nhiều cụm độc lập có thể khó bảo đảm kết nối và tính nhất quán của kho token. Opaque vẫn sử dụng được nếu introspection phân tán và đồng bộ thu hồi được thiết kế nghiêm ngặt, nhưng chi phí vận hành tăng. Khi các cụm cần xác minh cục bộ không phụ thuộc mạng, JWT có thể có lợi thế rõ hơn.

## 5. So sánh hệ quả bảo mật và vận hành

| Tiêu chí | Opaque + introspection | JWT access token + xác minh cục bộ |
|---|---|---|
| **Mô hình tin cậy** | RS tin AS/introspection đã xác thực để biết trạng thái và metadata | RS tin chữ ký, khóa, issuer, audience và claim đã xác minh |
| **Thông tin đọc được từ chuỗi** | Không tự mô tả cho RS; nội dung có thể được tra ở AS | Payload của JWT ký thường đọc được; chữ ký không mã hóa |
| **Thu hồi sớm** | AS có thể trả `active: false` ở lần kiểm tra mới | Xác minh chữ ký đơn thuần không phát hiện thu hồi; cần cơ chế bổ sung |
| **Độ mới của trạng thái** | Bị giới hạn bởi thời điểm introspection/cache và đồng bộ AS | Thường theo claim trong token tới `exp`, trừ khi kiểm tra trạng thái ngoài |
| **Độ trễ xác minh** | Có thể cần round trip mạng; cache giảm chi phí | Chủ yếu chi phí xác minh cục bộ, không nhất thiết gọi AS |
| **Khi AS lỗi** | Cache miss thường không xác minh được; cần fail-closed và chính sách lỗi | Có thể xác minh token sẵn có khi khóa/chính sách cục bộ còn phù hợp |
| **Vận hành** | AS, introspection, kho trạng thái, cache, timeout, rate limit | Phát hành đúng profile, ký, phân phối/xoay khóa, kiểm tra claim |
| **Dung lượng token** | Token dạng tham chiếu thường ngắn, nhưng không phải cam kết của opaque | JWT có nhiều claim/chữ ký có thể dài hơn; tùy profile |
| **Phân quyền theo bản ghi** | RS vẫn kiểm tra | RS vẫn kiểm tra |
| **Phòng chống đánh cắp bearer token** | Không tự có; cần TLS, bảo vệ lưu trữ hoặc sender constraint | Không tự có; cần biện pháp tương tự |

**Không có đáp án tuyệt đối.** Nếu hệ thống dùng JWT nhưng gọi introspection mỗi request để xác minh thu hồi, chi phí trực tuyến có thể gần tương tự opaque. Nếu hệ thống dùng opaque và cache trạng thái trong nhiều giờ, mức độ “thu hồi nhanh” thực tế có thể kém hơn kỳ vọng.

## 6. Luồng xác minh khi đã chọn opaque

Giả sử Orders API nhận opaque access token được cấp cho audience `https://api.example.com/orders`.

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant R as Orders API (Resource Server)
    participant K as Introspection Cache
    participant A as Authorization Server
    C->>R: GET /orders/ord-42 + Bearer opaque token
    R->>K: Tìm metadata hợp lệ theo token + ngữ cảnh
    alt Cache hit còn hạn
        K-->>R: Metadata đã xác minh
    else Cache miss/hết hạn
        R->>A: POST /introspect (xác thực RS)
        A-->>R: active + metadata được phép
        R->>K: Cache theo chính sách nếu phù hợp
    end
    R->>R: Kiểm tra active, issuer, aud, scope, exp
    R->>R: Kiểm tra quyền trên ord-42
    R-->>C: Cho phép hoặc từ chối
```

RS không được mặc định chấp nhận mọi token có `active: true`. Những kiểm tra cần thiết:

1. **Nguồn xác minh:** introspection gọi tới đúng AS đã cấu hình, qua TLS, RS được xác thực; tách issuer/tenant khi có nhiều miền tin cậy.
2. **Trạng thái:** chỉ chấp nhận `active` đúng kiểu boolean `true`; `active: false` thì từ chối.
3. **Audience:** token phải dành cho chính API; một token thuộc Billing API không được gọi Orders API.
4. **Scope:** endpoint `GET /orders/{id}` cần `orders:read`; phải tách các scope và so khớp chính xác.
5. **Ràng buộc thời gian:** nếu metadata có `exp`/`nbf` theo hợp đồng, xử lý đúng đơn vị thời gian và sai lệch đồng hồ; cache không vượt hạn đã biết.
6. **Quyền nghiệp vụ:** user hoặc client đã được xác định có thực sự được xem `ord-42` không?

### Ví dụ introspection

```http
POST /introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <credentials-cua-resource-server>
Content-Type: application/x-www-form-urlencoded

token=opq_p8Fs62Gk5mTn...&token_type_hint=access_token
```

```json
{
  "active": true,
  "client_id": "storefront-web",
  "sub": "user-123",
  "scope": "orders:read",
  "aud": "https://api.example.com/orders",
  "iss": "https://auth.example.com",
  "exp": 1924992000
}
```

Đây là dữ liệu minh họa. Theo **RFC 7662**, `active` là trường cốt lõi; những metadata khác là tùy chọn và được AS công bố theo chính sách. Trong triển khai thực tế, **hợp đồng AS–RS phải yêu cầu đủ trường để RS áp dụng chính sách**. Nếu không có bằng chứng về audience hoặc scope cần thiết, RS không được suy đoán để cho phép.

Một endpoint introspection có thể dùng phương thức xác thực RS khác HTTP Basic, chẳng hạn mTLS, tùy cấu hình. Không lưu token/credential thực vào tài liệu, log hoặc URL; bảo vệ cả introspection request và response.

## 7. Thiết kế thu hồi và cache: điểm quyết định quan trọng nhất

Giả sử opaque token có `exp` lúc 10:30. AS bị yêu cầu thu hồi token lúc **10:02:05**; trước đó RS đã introspect và cache `active: true` lúc **10:02:00** với TTL **60 giây**.

```text
10:02:00   RS introspect token -> active: true
           RS cache đến 10:03:00
10:02:05   AS đánh dấu token bị thu hồi
10:02:15   Request mới tới RS -> cache vẫn còn hạn -> có thể được chấp nhận
10:03:00   Cache hết hạn
10:03:01   RS introspect lại -> active: false -> từ chối
```

Trong ví dụ, **khoảng trễ phát hiện thu hồi gần 55 giây**. TTL càng dài, cửa sổ rủi ro càng rộng, trừ khi có cơ chế xóa cache chủ động. Cũng cần tính độ trễ cập nhật trạng thái từ AS tới các nút introspection; không nên hứa giới hạn cứng nếu chưa có cơ chế vận hành để đáp ứng.

### Các điều kiện kiểm soát cache

- **Giới hạn TTL dương:** một cách tính khi `exp` được trả và đáng tin cậy là `TTL = max(0, min(TTL_chính_sách, exp - now))`. Không giữ kết quả `active: true` qua thời điểm hết hạn token đã biết.
- **Khóa cache đúng ngữ cảnh:** kết quả có thể phụ thuộc AS, issuer, tenant, RS/client được quyền introspect và chính sách riêng. Không tái sử dụng metadata của một token ở sai audience hay tenant.
- **Bảo vệ bí mật:** cache key và bản ghi cache là dữ liệu nhạy cảm; không đưa raw bearer token vào log. Có thể dùng HMAC/fingerprint bảo mật để lập khóa cache phù hợp.
- **Không biến lỗi thành trạng thái:** timeout, HTTP `5xx`, lỗi TLS hoặc lỗi xác thực RS với AS **không** đồng nghĩa `active: false`. Phân biệt để ghi nhận và xử lý vận hành đúng.
- **Không tự mở TTL khi lỗi:** khi kết quả cache đã quá hạn, cho phép dùng stale là **chính sách rủi ro riêng**, phải được giới hạn và kiểm soát; không phát sinh mặc định chỉ để tăng uptime.
- **Kiểm tra quyền tại RS:** cache introspection chỉ cache metadata/token state theo hợp đồng, không tự cấp quyền đối với mọi bản ghi nghiệp vụ.

### Khi yêu cầu thu hồi mạnh hơn TTL thông thường

Có thể cân nhắc các kỹ thuật phù hợp quy mô:

| Yêu cầu | Hướng triển khai | Điều cần xác minh |
|---|---|---|
| Thu hồi trong vài giây | TTL rất ngắn hoặc introspection trên mỗi yêu cầu nhạy cảm | AS chịu tải, độ trễ, SLA |
| Hệ thống tải lớn nhưng vẫn cần thu hồi nhanh | Cache ngắn + sự kiện vô hiệu hóa cache từ AS | Độ trễ, mất sự kiện, đồng bộ nhiều vùng |
| Thu hồi gần tức thời trên diện rộng | Thiết kế kiểm tra trạng thái chủ động kết hợp invalidation phân tán | Tính nhất quán, đường truyền và giới hạn có thể chứng minh |
| Không thể kết nối AS trong thời gian dài | Đánh giá lại phương án JWT ngắn hạn và chấp nhận rủi ro thu hồi | Mức trễ thu hồi được nghiệp vụ cho phép |

**Lưu ý:** Thu hồi **refresh token** theo cơ chế riêng không nhất thiết tự động vô hiệu hóa mọi access token đã phát hành; phải xem chính sách AS và quan hệ giữa các token. Không thể suy luận hành vi thu hồi access token chỉ từ một thao tác “logout” trong giao diện.

## 8. Khả năng chịu lỗi: chọn opaque đồng nghĩa phải thiết kế khi AS không sẵn sàng

Vì introspection là một phụ thuộc trực tuyến, khi AS bị lỗi hoặc đường truyền gián đoạn, RS cần xác định hành vi có chủ đích:

```mermaid
flowchart TD
    A["Yêu cầu API với opaque token"] --> B{"Cache kết quả còn hiệu lực?"}
    B -- Có --> C["Dùng metadata còn hạn; kiểm tra đầy đủ quyền"]
    B -- Không --> D["Gọi AS introspection với timeout"]
    D --> E{"Có kết quả hợp lệ?"}
    E -- "active: true" --> F["Kiểm tra audience, scope, quyền nghiệp vụ"]
    E -- "active: false" --> G["Từ chối token"]
    E -- "AS lỗi/timeout" --> H["Fail closed; trả lỗi dịch vụ phù hợp"]
```

**Fail closed** ở đây nghĩa là **không cho phép hành động được bảo vệ khi thiếu bằng chứng xác minh còn hiệu lực**. Điều đó không bắt buộc mọi lỗi AS phải trả `401`: một token sai và một AS đang lỗi là hai tình huống khác nhau. API có thể trả `503 Service Unavailable` cho lỗi phụ thuộc tạm thời, trong khi `401 Unauthorized` dành cho token thiếu/sai/hết hiệu lực và `403 Forbidden` dành cho một số trường hợp token hợp lệ nhưng thiếu quyền.

Để giảm ảnh hưởng của AS:

1. Áp dụng timeout hợp lý cho introspection, retry có giới hạn và backoff khi phù hợp; tránh retry bão làm AS quá tải.
2. Dùng connection pooling, circuit breaker, giới hạn đồng thời và rate limiting để bảo vệ cả RS lẫn AS.
3. Cân nhắc cache có TTL theo rủi ro nghiệp vụ, với chính sách cache miss rõ ràng.
4. Quan sát tỷ lệ introspection lỗi, thời gian đáp ứng, cache hit, xác suất timeout và tỷ lệ từ chối.
5. Lập kế hoạch cho xoay credential xác thực RS với AS, cập nhật endpoint và xử lý sự cố đồng bộ.

Nếu SLA của ứng dụng đòi hỏi RS hoạt động hoàn toàn độc lập khỏi AS trong thời gian dài, **phương án JWT xác minh cục bộ có thể phù hợp hơn**, miễn nhóm chấp nhận giới hạn thu hồi và xây dựng cơ chế quản lý khóa đáng tin cậy.

## 9. Quy tắc chọn opaque trong các tình huống thực tế

| Bối cảnh | Gợi ý lựa chọn | Lý do chính và điều kiện |
|---|---|---|
| API quản trị nhân sự; khóa tài khoản cần ảnh hưởng nhanh đến access token | **Nghiêng về opaque** | AS quyết định trạng thái; thiết kế TTL/thu hồi theo mốc nghiệp vụ |
| Cổng dịch vụ có nhiều client không đáng tin cậy, tránh lộ thông tin người dùng trong access token | **Nghiêng về opaque** | Chỉ RS được xác thực mới đọc metadata qua introspection; vẫn tối thiểu hóa dữ liệu |
| Dịch vụ nội bộ có đội IAM vận hành AS mạnh, số API vừa phải | **Nghiêng về opaque** | Tập trung xác minh/trạng thái; kiểm soát chất lượng introspection |
| API ở edge/mạng phân vùng, không thể gọi AS khi xác minh | **Nghiêng về JWT cục bộ** | Không cần round trip introspection; phải quản lý khóa và giới hạn thu hồi |
| Dịch vụ phân tán khắp thế giới với hàng triệu yêu cầu/giây, yêu cầu độ trễ cực thấp | **Cân nhắc JWT cục bộ** | Giảm phụ thuộc mạng; opaque vẫn khả thi nếu hạ tầng cache/introspection đáp ứng mục tiêu |
| API thanh toán có yêu cầu thu hồi rất nhanh nhưng lưu lượng cao | **Thiết kế và đo lường trước khi chọn** | Cần kết hợp độ mới trạng thái, hiệu năng, giám sát, quyền trên từng giao dịch |
| API cấp token ngắn hạn, có thể chấp nhận độ trễ thu hồi trong thời gian sống token | **JWT cục bộ có thể đủ** | Giảm chi phí xác minh trực tuyến nếu các ràng buộc khác phù hợp |

**Không dùng tên ngành để quyết định cứng.** “Ngân hàng” không luôn đồng nghĩa opaque, “microservices” không luôn đồng nghĩa JWT. Tính chất phải đo là yêu cầu thu hồi, kết nối, ngân sách độ trễ, mức công bố thông tin, khả năng vận hành và mô hình tin cậy.

## 10. Ví dụ quyết định kiến trúc từ yêu cầu thật

Một hệ thống SaaS quản lý tài liệu có:

- 15 Resource Server, gồm API tệp, lịch sử truy cập, quản trị và báo cáo.
- Người dùng có thể bị vô hiệu hóa quyền truy cập khẩn cấp.
- Các RS có kết nối nội bộ ổn định với AS ở hai vùng triển khai.
- Dữ liệu trong claim về phòng ban, nhóm và người dùng không nên nằm trực tiếp trong token ở client.
- Mục tiêu p95 cho API cần tính cả độ trễ xác minh token.

### Phương án chọn: opaque + introspection

**Lý do:** yêu cầu vô hiệu hóa khẩn cấp, giảm phân phối metadata và đã có nền tảng AS đáng tin cậy. AS phát hành opaque access token cho từng audience; RS được phép introspect theo thông tin xác thực riêng.

**Thiết kế tối thiểu:**

```text
Client
  |
  | Authorization: Bearer <opaque_access_token>
  v
Resource Server (Documents API)
  |-- Kiểm tra token qua cache còn hạn
  |-- Nếu miss: gọi introspection AS qua TLS + xác thực RS
  |-- Chỉ dùng metadata từ nguồn AS tin cậy
  |-- Kiểm tra active, issuer/tenant, aud, scope, thời hạn
  |-- Kiểm tra ACL trên tài liệu cụ thể
  v
Cho phép truy cập hoặc trả lỗi phù hợp
```

Một chính sách triển khai mẫu, **chỉ là giá trị giả định để phân tích**:

| Tham số | Giá trị ví dụ | Điều cần đo/xác minh |
|---|---|---|
| Access token lifetime | 10 phút | Phù hợp trải nghiệm, rủi ro và refresh flow |
| TTL cache introspection dương | Tối đa 10 giây, không vượt `exp` | Thu hồi có được nhận diện trong giới hạn nghiệp vụ sau khi tính đồng bộ AS? |
| Timeout introspection | Ví dụ 300 ms trong mạng nội bộ | Có thực tế với p95/p99 kết nối và AS không? |
| Khi AS lỗi, cache đã hết hạn | Không cấp quyền mới; trả lỗi dịch vụ tạm thời | Tác động tới SLA và trải nghiệm người dùng |
| Giám sát | Cache hit, lỗi, latency, thời gian phát hiện thu hồi | Có thể kiểm chứng SLO và tìm nguyên nhân sự cố? |

Những con số trên **không phải chuẩn OAuth bắt buộc**. Phải kiểm chứng bằng đo tải, thử nghiệm AS mất kết nối và thử nghiệm thu hồi token.

### Đối chứng: nếu chọn JWT cục bộ

Nhóm có thể phát hành JWT 10 phút và xác minh cục bộ tại từng RS. Đổi lại, nếu khóa tài khoản tại phút thứ 2, JWT với chữ ký và `exp` hợp lệ **có thể tiếp tục được chấp nhận** cho tới hết hạn nếu RS không kiểm tra trạng thái khác. Muốn thu hồi nhanh, nhóm cần cơ chế kiểm tra khác, làm thay đổi lợi thế độ trễ và vận hành ban đầu.

Cả hai phương án vẫn phải kiểm tra audience, scope, tenant và ACL tài liệu cụ thể.

## 11. Những lỗi tư duy khi lựa chọn

| Nhận định | Vấn đề | Cách sửa |
|---|---|---|
| “Opaque an toàn hơn JWT trong mọi trường hợp.” | Bỏ qua AS lỗi, cache dài, bearer token bị đánh cắp và kiểm tra quyền nghiệp vụ | Đánh giá **toàn bộ hệ thống xác minh** |
| “Opaque cho phép thu hồi tức thời.” | RS có thể đang dùng cache `active: true` | Định lượng SLA thu hồi và thiết kế TTL/invalidation |
| “Không đọc được opaque thì không lộ gì.” | Token vẫn là bí mật cần bảo vệ; AS/introspection có metadata nhạy cảm | TLS, xác thực RS, giới hạn công bố, tránh log token |
| “JWT có chữ ký hợp lệ là được gọi mọi API.” | Chữ ký không chứng minh đúng audience, scope hay quyền trên dữ liệu | Kiểm tra claim và phân quyền theo request |
| “Một RS introspect xong thì mọi RS khác có thể tin token đó.” | Trạng thái introspection có thể phụ thuộc AS, audience và quyền của bên hỏi | Xác minh/ngữ cảnh theo từng RS, không dùng cache sai phạm vi |
| “Nếu introspection lỗi thì trả `active: false`.” | Biến lỗi hạ tầng thành kết luận sai về token | Phân biệt `active: false` với timeout, `5xx`, lỗi xác thực |
| “Opaque nên cache càng lâu càng tốt.” | Tăng cửa sổ chấp nhận token đã thu hồi | TTL theo rủi ro, `exp` và yêu cầu độ mới |
| “Scope đủ để quyết định quyền trên mọi bản ghi.” | Scope là phạm vi thao tác, không phải giấy phép truy cập mọi đối tượng | Thêm ACL/ownership/ABAC tại RS |

## 12. Bài tự kiểm tra quyết định

**Tình huống A.** Một API chạy trên thiết bị ở mạng không ổn định. Thiết bị cần xác minh access token khi mất kết nối AS tới 30 phút. Access token chỉ sống 5 phút, nghiệp vụ chấp nhận thời gian chờ thu hồi tương ứng.

**Câu hỏi:** Nghiêng về opaque hay JWT cục bộ? **Gợi ý đáp án:** JWT cục bộ phù hợp hơn nếu thiết bị có khóa xác minh và chính sách kiểm tra phù hợp; opaque introspection không thể xác minh token mới khi AS không truy cập được, trừ cơ chế đặc biệt có rủi ro riêng.

**Tình huống B.** API quản trị cần thu hồi token trong khoảng tối đa 20 giây. Đội chọn opaque, nhưng cache `active: true` trong 5 phút.

**Câu hỏi:** Thiết kế đã đáp ứng yêu cầu chưa? **Gợi ý đáp án:** Chưa. Cache 5 phút có thể giữ trạng thái cũ quá lâu. Cần giảm TTL, invalidation đáng tin cậy, hoặc xác minh lại theo chính sách và đo giới hạn thực tế.

**Tình huống C.** Client cầm opaque token cấp cho Orders API, còn Billing API introspect và nhận `active: true`.

**Câu hỏi:** Billing API có được cho phép không? **Gợi ý đáp án:** Không được cho phép chỉ dựa vào `active`. Phải kiểm tra `aud` hướng tới Billing API, scope yêu cầu và quyền nghiệp vụ. Với audience Orders API, yêu cầu bị từ chối.

**Tình huống D.** Một hệ thống dùng JWT nhưng có dịch vụ kiểm tra thu hồi trực tuyến cho mọi request.

**Câu hỏi:** Đây có còn là giải pháp “xác minh cục bộ hoàn toàn” không? **Gợi ý đáp án:** Không. Chữ ký có thể xác minh cục bộ, nhưng quyết định cuối cùng có phụ thuộc kiểm tra trạng thái trực tuyến; cần đưa chi phí, cache và chịu lỗi vào so sánh.

## 13. Checklist trước khi chốt kiến trúc opaque

- [ ] Mô tả rõ lý do chọn opaque: thu hồi, hạn chế metadata, tập trung trạng thái hoặc yêu cầu vận hành cụ thể.
- [ ] Có chính sách giới hạn **thời gian phát hiện thu hồi tại RS**, xét TTL, đồng bộ AS và độ trễ xử lý sự kiện.
- [ ] Introspection endpoint có TLS, xác thực/ủy quyền RS và bảo vệ khỏi dò token, lạm dụng lưu lượng.
- [ ] AS cung cấp đủ metadata để RS kiểm tra `active`, audience, scope, issuer/tenant và thời gian theo hợp đồng.
- [ ] RS thực thi **phân quyền nghiệp vụ trên từng tài nguyên**, ngoài xác minh token.
- [ ] Cache không vượt `exp` được biết; khóa cache tách nguồn AS/tenant/ngữ cảnh; không log raw bearer token.
- [ ] Timeout, lỗi mạng, `5xx` và lỗi credentials AS có hành vi phân biệt, mặc định không cho phép khi thiếu bằng chứng còn hạn.
- [ ] Có cơ chế giám sát và thử nghiệm tải, mất kết nối AS, thu hồi giữa chừng, sai audience và token đã hết hạn.
- [ ] Đã đối chiếu giải pháp JWT xác minh cục bộ với cùng yêu cầu để hiểu chi phí và giới hạn của hai phương án.

## Ghi nhớ

**Chọn opaque** khi cần một **nguồn trạng thái token tập trung**, muốn AS kiểm soát metadata mà RS được phép thấy, có nhu cầu **thu hồi trước hạn**, và tổ chức đủ khả năng vận hành introspection cùng cache và cơ chế chịu lỗi. **Chọn JWT xác minh cục bộ** khi cần xử lý độc lập, độ trễ mạng tối thiểu, hoặc môi trường không thể phụ thuộc AS trực tuyến, với điều kiện hệ thống chấp nhận hoặc giải quyết riêng bài toán thu hồi sớm.

Dù chọn loại nào, **`active` hay chữ ký hợp lệ không thay thế audience, scope và kiểm tra quyền đối với tài nguyên thực tế**. Quyết định đúng cần được đo trên yêu cầu nghiệp vụ, không suy ra chỉ từ tên token.

**Tham khảo:** [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749); [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750); [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662); [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009); [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068).
