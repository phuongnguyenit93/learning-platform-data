# Token không tự mô tả

Trong OAuth 2.0, **opaque access token** là access token mà bên nhận, đặc biệt là **Resource Server** (API), không thể tự suy ra thông tin có thể tin cậy về chủ thể, quyền truy cập hay thời hạn hiệu lực bằng cách đọc chuỗi token. Tính chất này thường được gọi là **không tự mô tả** (*non-self-describing*). Để quyết định có chấp nhận yêu cầu hay không, Resource Server cần một cơ chế xác minh đáng tin cậy, phổ biến là **token introspection** với Authorization Server.

Đây là đặc điểm trọng tâm của module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`: hiểu opaque access token, phân biệt với JWT, rồi thiết kế cách xác minh, kiểm soát `scope`, `audience`, thời hạn, thu hồi, bộ nhớ đệm và xử lý lỗi sao cho không cấp quyền ngoài dự kiến.

## 1. “Không tự mô tả” nghĩa là gì?

Giả sử client gửi yêu cầu:

```http
GET /orders/ord-42 HTTP/1.1
Host: api.example.com
Authorization: Bearer opq_H7nTq4R8v2Kx...
```

Đối với Resource Server, `opq_H7nTq4R8v2Kx...` chỉ là một **giá trị đại diện cho quyền truy cập**. Chuỗi đó không cho API biết một cách đáng tin cậy:

- **Ai** là chủ thể được cấp quyền (`sub`), hoặc token được cấp cho ứng dụng nào (`client_id`)?
- **Được làm gì** (`scope`), trên **tài nguyên nào** (`audience`)?
- Token **còn hiệu lực** hay đã hết hạn, bị thu hồi hoặc chưa đến thời điểm được phép sử dụng?
- Token có được **Authorization Server đáng tin cậy** phát hành không?

Một opaque token có thể được tạo dưới dạng chuỗi ngẫu nhiên có entropy cao, là khóa tra cứu một bản ghi phía Authorization Server, hoặc có một cấu trúc nội bộ chỉ bên phát hành hiểu được. Vì vậy, **opaque mô tả cách Resource Server sử dụng token**, không bắt buộc token phải có định dạng chuỗi ngẫu nhiên cụ thể. Dù token trông có vẻ chứa dữ liệu, API vẫn không được lấy dữ liệu tự giải mã làm căn cứ cấp quyền nếu giao ước hệ thống xác định đó là opaque token.

Ngược lại, **JWT (JSON Web Token)** là một định dạng token có cấu trúc. Với một *JWT access token* được cấu hình để kiểm tra cục bộ, Resource Server có thể đọc các claim và xác minh chữ ký, nhà phát hành, đối tượng nhận, thời hạn theo chính sách của mình. Chỉ **giải mã payload** JWT mà chưa xác minh chữ ký và các điều kiện sử dụng thì cũng chưa chứng minh được token hợp lệ.

> **Phân biệt quan trọng:** “Không tự mô tả” không có nghĩa “không có metadata”. Metadata có thể tồn tại ở Authorization Server; chỉ là chuỗi access token **không tự cung cấp cho Resource Server bằng chứng tin cậy** về metadata ấy.

## 2. Ba vai trò và nguồn thông tin đáng tin cậy

Trong ví dụ dịch vụ đơn hàng:

| Thành phần | Vai trò | Thông tin và trách nhiệm |
|---|---|---|
| **OAuth Client** | Ứng dụng web/mobile hoặc backend gọi API | Nhận access token qua một luồng OAuth phù hợp rồi gửi token trong `Authorization: Bearer ...`. Client không tự tuyên bố token còn hiệu lực. |
| **Authorization Server (AS)** | Bên phát hành và quản lý token | Liên kết token với chủ thể, client, scope, audience, thời điểm hết hạn, trạng thái thu hồi; cung cấp cách kiểm tra theo chính sách. |
| **Resource Server (RS)** | API đơn hàng | Kiểm tra token bằng một nguồn tin cậy, sau đó áp dụng **quy tắc phân quyền của chính API** cho hành động và tài nguyên cụ thể. |

Ví dụ, bản ghi liên kết với một opaque token tại Authorization Server có thể mang những thuộc tính tương tự:

| Thuộc tính | Giá trị minh họa | Ý nghĩa |
|---|---|---|
| `sub` | `user-123` | Người dùng/chủ thể liên quan |
| `client_id` | `storefront-web` | Ứng dụng đã được cấp token |
| `scope` | `orders:read orders:write` | Quyền ở mức phạm vi đã được cấp |
| `aud` | `https://api.example.com/orders` | API đích được phép nhận token |
| `exp` | Mốc thời gian hết hạn | Giới hạn thời gian sử dụng |
| trạng thái thu hồi | Chưa bị thu hồi | Một yếu tố quyết định hiệu lực hiện tại |

Các giá trị này là **ví dụ minh họa**, không phải nội dung có thể nhìn thấy trong chuỗi opaque token. Để xác minh, RS có thể gọi endpoint introspection thuộc AS tin cậy, ví dụ theo **RFC 7662 — OAuth 2.0 Token Introspection**. Những triển khai khác có thể dùng bộ lưu trữ phiên dùng chung hoặc một cơ chế xác minh nội bộ, nhưng vẫn cần xác định rõ bên nào được quyền trả lời “token này có hiệu lực”.

## 3. Luồng xác minh qua introspection

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant AS as Authorization Server
    participant RS as Resource Server (Orders API)
    C->>AS: Xin quyền qua luồng OAuth phù hợp
    AS-->>C: opaque access token
    C->>RS: GET /orders/ord-42 + Bearer token
    RS->>AS: POST /introspect (token, xác thực RS)
    AS-->>RS: active, scope, aud, exp, sub... (nếu được phép)
    RS->>RS: Kiểm tra hiệu lực và chính sách truy cập
    alt Đủ điều kiện
        RS-->>C: 200 OK + dữ liệu được phép
    else Không đủ điều kiện
        RS-->>C: 401/403 theo nguyên nhân
    end
```

Luồng trên là trường hợp **chưa có kết quả xác minh còn hợp lệ trong cache**. Khi cache được sử dụng, RS có thể bỏ qua lời gọi introspection cho một số yêu cầu, nhưng phải chấp nhận giới hạn về độ trễ phát hiện thu hồi token.

Điểm cần quan sát là AS trả lại metadata qua một **kênh backend đã được bảo vệ**; client chỉ mang token, không tự cung cấp `scope`, `sub`, `aud` để API tin theo. RS không cấp quyền chỉ vì nhận được HTTP 200 từ endpoint introspection: RS phải xét **nội dung** và quyền đối với endpoint hiện tại.

### Ví dụ yêu cầu introspection

```http
POST /introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <thong-tin-xac-thuc-cua-resource-server>
Content-Type: application/x-www-form-urlencoded

token=opq_H7nTq4R8v2Kx...&token_type_hint=access_token
```

Trong ví dụ, RS xác thực với AS bằng một phương thức được hai bên cấu hình; HTTP Basic chỉ là **một lựa chọn minh họa**. Triển khai thực tế cũng có thể dùng mTLS hoặc phương thức xác thực client phù hợp khác. Truyền token qua TLS, không gửi credentials hay token thật vào tài liệu hoặc log. `token_type_hint` giúp AS tìm nhanh loại token nhưng chỉ là **gợi ý**, không chứng minh token thuộc loại đó.

Khi token đang hoạt động và RS được phép xem các trường liên quan, AS có thể trả:

```json
{
  "active": true,
  "client_id": "storefront-web",
  "sub": "user-123",
  "scope": "orders:read orders:write",
  "aud": "https://api.example.com/orders",
  "iss": "https://auth.example.com",
  "token_type": "Bearer",
  "exp": 1924992000
}
```

Đây là dữ liệu **minh họa**, trong đó `exp` là timestamp Unix (giây). Theo RFC 7662, `active` là trường cốt lõi; nhiều trường còn lại là **tùy chọn**, tùy loại token và chính sách công bố dữ liệu của AS. Không được giả định mọi hệ thống introspection đều trả đủ các trường ví dụ này.

Với token không còn hoạt động hoặc không được phép công bố thông tin, phản hồi thường có dạng:

```json
{
  "active": false
}
```

Một kết quả `active: false` có thể bắt nguồn từ token không tồn tại, đã hết hạn, bị thu hồi hoặc không được nhận diện trong ngữ cảnh kiểm tra. RS không nên suy đoán lý do chi tiết từ phản hồi tối giản này. Quan trọng hơn, **timeout, HTTP 5xx hoặc lỗi xác thực RS với AS không tương đương `active: false`**: đó là lỗi xác minh mà hệ thống phải xử lý rõ ràng theo chính sách chịu lỗi.

## 4. `active: true` là điều kiện cần, chưa đủ để cấp quyền

Trong hệ thống API, xác minh hiệu lực của token và **ủy quyền cho một hành động cụ thể** là hai bước riêng.

Giả sử yêu cầu là `GET /orders/ord-42`:

1. **Hiệu lực:** introspection trả `active: true`; nếu có `exp`, `nbf` và các thời điểm liên quan thì RS kiểm tra thêm theo hợp đồng với AS và chính sách của API.
2. **Nguồn phát hành và ngữ cảnh tin cậy:** metadata đến từ đúng AS đã cấu hình; nếu có nhiều tenant/issuer, không để token của tenant này được xác minh nhầm qua tenant khác.
3. **Audience:** token phải dành cho Orders API. Token được phát hành riêng cho Billing API không được dùng tại Orders API dù còn `active`.
4. **Scope:** endpoint đọc đơn hàng yêu cầu `orders:read`; endpoint sửa đơn hàng cần quyền phù hợp như `orders:write`.
5. **Phân quyền theo tài nguyên:** ngay cả khi có `orders:read`, API vẫn cần kiểm tra `user-123` có quyền xem `ord-42` hay không (chủ đơn hàng, vai trò nhân viên, quan hệ tổ chức...).

Ví dụ:

| Kết quả xác minh | Yêu cầu | Quyết định |
|---|---|---|
| `active: true`, đúng `aud`, có `orders:read`, được phép xem `ord-42` | `GET /orders/ord-42` | Cho phép |
| `active: true`, đúng `aud`, chỉ có `orders:read` | `DELETE /orders/ord-42` | Từ chối vì thiếu quyền phù hợp |
| `active: true`, `aud` chỉ dành cho Billing API | `GET /orders/ord-42` | Từ chối do sai audience |
| `active: true`, đúng scope, nhưng `ord-42` thuộc người khác | `GET /orders/ord-42` | Từ chối theo chính sách tài nguyên |
| `active: false` | Bất kỳ API được bảo vệ nào | Từ chối token |

Trong giao thức Bearer, token không hợp lệ thường dẫn đến **401 Unauthorized** với `WWW-Authenticate: Bearer` và mã lỗi thích hợp; token hợp lệ nhưng thiếu scope có thể dẫn đến **403 Forbidden** với `insufficient_scope` (RFC 6750). Mã trạng thái cụ thể cần nhất quán với chính sách API, nhưng không được biến thiếu scope hoặc sai audience thành quyền truy cập mặc định.

> **Giới hạn tin cậy:** `scope` mô tả loại thao tác được ủy quyền, còn `aud` chỉ rõ nơi token có thể được sử dụng. Không trường nào thay thế cho kiểm tra quyền trên từng bản ghi nghiệp vụ.

## 5. Vì sao opaque token khác JWT access token?

| Khía cạnh | Opaque access token (xác minh bằng introspection) | JWT access token (xác minh cục bộ) |
|---|---|---|
| Dữ liệu có thể đọc tại RS | Không tự suy ra claim đáng tin cậy từ chuỗi token | Có thể đọc claim sau khi phân tích cấu trúc JWT; cần **xác minh chữ ký và claim** trước khi tin |
| Nguồn quyết định hiệu lực | AS hoặc dịch vụ kiểm tra token có thẩm quyền | Chữ ký hợp lệ, claim và chính sách xác minh tại RS; có thể kết hợp tra cứu trạng thái |
| Yêu cầu kết nối lúc kiểm tra | Thường phải kết nối AS khi cache miss | Có thể kiểm tra offline nếu đã có khóa/chính sách cần thiết |
| Thu hồi trước khi hết hạn | AS có thể trả `active: false` ở lần introspection tiếp theo; cache tạo độ trễ | Kiểm tra chữ ký đơn thuần không biết token đã bị thu hồi; cần thêm cơ chế nếu muốn thu hồi sớm |
| Chi phí vận hành | Lưu lượng introspection, xác thực RS, độ trễ và khả năng sẵn sàng của AS | Quản lý khóa, kiểm tra claim, xoay khóa; tránh chấp nhận thuật toán hoặc issuer sai |
| Mức lộ thông tin cho bên cầm token | Thường ít dữ liệu đọc được trực tiếp từ token | Payload của JWT ký thông thường có thể được đọc bởi bên cầm token; không mặc định được mã hóa |

Không nên dùng số đoạn ngăn bởi dấu chấm hay khả năng Base64-decode để tự suy ra token “chắc chắn hợp lệ”. **JWT cũng có thể được introspect**, và một hệ thống có thể phối hợp các kiểu access token theo từng đối tượng nhận. Tiêu chí lựa chọn là **hợp đồng xác minh và mô hình tin cậy** giữa AS và RS, không phải chỉ vẻ ngoài của chuỗi token.

## 6. Thời hạn, thu hồi và caching: đánh đổi về độ mới

**Thời hạn** là điều kiện hiệu lực theo thời gian. **Thu hồi** (*revocation*) là quyết định chấm dứt hiệu lực sớm, chẳng hạn người dùng đăng xuất khỏi một phiên, quản trị viên vô hiệu hóa quyền, hoặc nghi ngờ token bị lộ. Với opaque token, AS có thể phản ánh thay đổi trong kết quả introspection, nhưng RS chỉ nhìn thấy trạng thái mới **khi thực sự kiểm tra lại**.

Ví dụ một token còn hạn 10 phút, bị thu hồi lúc 10:03:

| Cách xác minh | Khi RS biết token đã bị thu hồi |
|---|---|
| Introspection mỗi yêu cầu | Ngay ở lần gọi AS kế tiếp, miễn AS đã cập nhật trạng thái và kết nối hoạt động |
| Cache kết quả `active: true` trong 30 giây | Có thể chậm tối đa khoảng 30 giây sau lần xác minh gần nhất, nếu không có cơ chế chủ động xóa cache |
| Cache 5 phút | Cửa sổ chấp nhận token đã thu hồi có thể kéo dài gần 5 phút |

Vì vậy, **cache tăng hiệu năng và giảm phụ thuộc AS**, đổi lại có một **cửa sổ chấp nhận trạng thái cũ**. Đây là quyết định bảo mật và sản phẩm cần được đưa ra có chủ đích.

Một chiến lược cơ bản:

```text
cache_key = hash_an_toan(issuer/tenant + token + ngu_canh_kiem_tra)

neu co cache entry va chua het TTL:
    dung ket qua introspection da cache
nguoc lai:
    goi introspection qua kenh da xac thuc
    neu AS loi/mat ket noi: xu ly loi xac minh, khong tu cho phep
    neu active == false: tu choi token
    neu active == true: cache trong gioi han TTL duoc phep

sau do luon kiem tra aud, scope va quyen nghiep vu cho request hien tai
```

Các điểm cần chốt khi triển khai:

- **Giới hạn TTL:** có thể lấy `TTL = min(TTL_chính_sách, thời_gian_còn_lại_đến_exp)` nếu `exp` khả dụng và đáng tin cậy; không giữ entry hoạt động qua hạn token. Nếu AS không trả `exp`, cần một chính sách TTL ngắn rõ ràng hoặc không cache.
- **Tách ngữ cảnh:** cache phải phân biệt AS/issuer, tenant và ngữ cảnh introspection nếu những yếu tố này ảnh hưởng kết quả. Token được chấp nhận ở một API không tự nhiên được chấp nhận tại API khác.
- **Không lộ bí mật:** không đưa raw bearer token vào log, metric label hoặc thông báo lỗi. Nếu cần khóa tra cứu cache, dùng hàm băm có bảo vệ phù hợp và bảo vệ bộ nhớ cache như dữ liệu nhạy cảm.
- **Cache kết quả âm:** `active: false` có thể được cache rất ngắn nếu có lý do tải/hiệu năng, nhưng không cache nhầm lỗi mạng, HTTP 5xx hay kết quả lỗi xác thực thành token bị thu hồi.
- **Sự kiện thu hồi:** với hệ thống cần thu hồi gần tức thời, cân nhắc xóa cache theo sự kiện, giảm TTL hoặc kiểm tra lại ở hành động nhạy cảm. Không mô tả cache 30 giây là “thu hồi tức thời”.

### Khi Authorization Server không khả dụng

Nếu introspection bị timeout hoặc AS trả lỗi, RS **không có đủ bằng chứng mới** để khẳng định token hợp lệ. Với hệ thống yêu cầu an toàn cao, cách mặc định là **fail closed**: không cấp quyền khi chưa xác minh được; tùy thiết kế có thể trả lỗi dịch vụ tạm thời và áp dụng retry có giới hạn, timeout, circuit breaker để tránh làm nghẽn hệ thống.

Nếu một API chủ động sử dụng **kết quả cache còn hạn**, API đang dựa trên quyết định đã xác minh trước đó, với cửa sổ stale được xác định. Cho phép **stale sau khi hết TTL** là một chính sách rủi ro bổ sung, chỉ nên áp dụng khi được thiết kế và chấp thuận rõ, có giới hạn, và không dùng cho thao tác nhạy cảm. Bất kể lựa chọn nào, **AS lỗi không phải bằng chứng token hợp lệ**.

## 7. Bảo vệ token và endpoint introspection

Opaque token giúp tránh việc API hoặc người cầm token đọc trực tiếp metadata từ chuỗi token, nhưng **không tự chống đánh cắp hoặc phát lại**. Với bearer token, ai nắm được chuỗi token thường có thể thử sử dụng nó cho tới khi token hết hiệu lực, trừ khi hệ thống bổ sung cơ chế ràng buộc người sở hữu phù hợp.

Các biện pháp cần đi cùng thiết kế opaque access token:

1. **Phát hành token khó đoán:** token dạng handle cần entropy đủ lớn, sinh bằng bộ tạo số ngẫu nhiên an toàn; không dùng số tăng dần hoặc thông tin người dùng làm token có thể đoán.
2. **Bảo vệ đường truyền và nơi lưu:** luôn dùng TLS; hạn chế lưu bearer token ở các nơi dễ lộ; không xuất token vào URL/query string hoặc log hệ thống.
3. **Bảo vệ introspection endpoint:** chỉ các RS/client được ủy quyền mới được truy vấn; xác thực bên gọi, cấp quyền xem metadata theo nhu cầu và giới hạn tốc độ để tránh dò token hoặc làm quá tải AS.
4. **Ràng buộc đúng nguồn phát hành và tài nguyên:** RS tin cậy AS đã cấu hình, kiểm tra audience và không nhận token của môi trường/tenant khác chỉ vì AS trả `active: true` ở ngữ cảnh không phù hợp.
5. **Giám sát không lộ dữ liệu:** đo độ trễ introspection, tỷ lệ cache hit, lỗi xác minh và số lần từ chối; dùng mã lỗi/định danh correlation thay vì ghi nguyên token.

Hệ thống có yêu cầu chống phát lại mạnh hơn có thể xem xét **sender-constrained access token** (ví dụ mTLS-bound hoặc DPoP khi các thành phần hỗ trợ). Đây là một trục bảo mật khác với việc token có tự mô tả hay không.

## 8. Ví dụ tình huống: cùng một token, hai API khác nhau

Một ứng dụng bán hàng nhận opaque access token được cấp cho `https://api.example.com/orders` với `orders:read`. Ứng dụng gọi:

```http
GET /orders/ord-42
Authorization: Bearer opq_H7nTq4R8v2Kx...
```

Orders API introspect token, nhận `active: true`, audience phù hợp, có `orders:read`, rồi kiểm tra `ord-42` thuộc người dùng được phép xem. Yêu cầu có thể thành công.

Sau đó ứng dụng vô tình dùng chính token này để gọi:

```http
GET /billing/invoices
Authorization: Bearer opq_H7nTq4R8v2Kx...
```

Dù Billing API có thể nhận được `active: true` từ AS, API vẫn phải **từ chối** khi token không dành cho Billing API; `active` không tạo quyền sử dụng token ở mọi dịch vụ. Nếu token bị thu hồi, lượt kiểm tra tiếp theo ở Orders API phải nhìn thấy `active: false`, trừ khoảng trễ đã được thiết kế do cache.

Tình huống này thể hiện ba tầng quyết định: **AS xác nhận trạng thái token → RS kiểm tra audience/scope → nghiệp vụ kiểm tra quyền trên dữ liệu cụ thể**. Thiếu một trong ba tầng có thể dẫn tới cấp quyền vượt phạm vi.

## 9. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Opaque token không chứa thông tin gì.” | Token không tự cung cấp metadata **đáng tin cậy cho RS**; AS vẫn có thể quản lý metadata gắn với token. |
| “Chỉ cần token có chuỗi đúng định dạng là hợp lệ.” | Định dạng không xác nhận được trạng thái, nguồn phát hành, audience hay quyền truy cập. |
| “`active: true` là được gọi mọi endpoint.” | Còn phải kiểm tra audience, scope và chính sách tài nguyên. |
| “Token bị thu hồi thì cache tự nhận ra ngay.” | Cache có thể giữ kết quả hoạt động cũ cho đến khi hết TTL hoặc được chủ động vô hiệu hóa. |
| “Introspection trả lỗi nên cứ cho qua để giữ uptime.” | Lỗi xác minh là trạng thái không chắc chắn; không được tự chuyển thành cấp quyền. |
| “JWT luôn an toàn hơn vì kiểm tra offline.” | Mỗi cách có đánh đổi khác nhau; JWT cần xác minh chữ ký/claim và cơ chế riêng nếu cần thu hồi sớm. |

## 10. Bài tự kiểm tra

**Tình huống:** Một Resource Server nhận opaque token, introspection trả `active: true`, `scope: "reports:read"`, `aud: "https://api.example.com/reports"`; endpoint được gọi là `POST /reports/export`, yêu cầu `reports:export`. Token được cache 60 giây và bị AS thu hồi sau 5 giây.

- **Có cho phép `POST /reports/export` không?** Không. Token thiếu scope `reports:export`; `active: true` không thay thế kiểm tra quyền.
- **Nếu API chỉ kiểm tra `active`, lỗi ở đâu?** Ở bước ủy quyền theo endpoint; RS đang bỏ qua phạm vi quyền được AS cấp.
- **Nếu token bị thu hồi, RS có thể tiếp tục coi token hoạt động bao lâu?** Đến khi cache entry được làm mới, tối đa xấp xỉ 60 giây từ thời điểm cache được tạo trong tình huống giả định, trừ khi có cơ chế xóa cache sớm hoặc hạn token ngắn hơn.
- **Nếu AS mất kết nối sau khi cache hết hạn thì sao?** RS không có kết quả xác minh mới; mặc định không cấp quyền và xử lý như lỗi xác minh theo chính sách chịu lỗi của API.

## Ghi nhớ

Opaque access token **không tự mô tả đối với Resource Server**. Bên nhận không thể quyết định quyền truy cập chỉ bằng việc đọc chuỗi token. Introspection cung cấp trạng thái và metadata từ một nguồn tin cậy, nhưng **xác minh hiệu lực** và **phân quyền theo yêu cầu** vẫn phải được kết hợp. Việc chọn TTL cache, xử lý thu hồi và hành vi khi AS lỗi quyết định trực tiếp độ trễ, độ sẵn sàng và giới hạn bảo mật của hệ thống.

**Tài liệu nền tảng để tra cứu:** [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662), [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750), [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068).
