# Resource owner trong mô hình OAuth 2.0

Khi một ứng dụng muốn đọc ảnh, lịch làm việc hoặc tài liệu được bảo vệ của người dùng, ứng dụng đó cần một cơ chế để được **cấp quyền truy cập có giới hạn** mà không phải nhận mật khẩu của người dùng. Trong OAuth 2.0, **resource owner** là chủ thể có thẩm quyền cho phép truy cập tài nguyên được bảo vệ. Hiểu đúng vai trò này là nền tảng để thiết kế luồng cấp quyền, quản lý phạm vi truy cập và xác minh access token, đặc biệt khi hệ thống dùng **opaque access token**.

## 1. Resource owner là ai?

Theo mô hình vai trò của OAuth 2.0 (RFC 6749), *resource owner* là một thực thể có khả năng cấp quyền truy cập vào tài nguyên được bảo vệ. Nếu thực thể đó là con người, tài liệu OAuth gọi họ là *end-user* (người dùng cuối).

Ví dụ:

- Một người dùng cho phép ứng dụng chỉnh sửa ảnh đọc các ảnh mà họ được quyền quản lý.
- Một nhân viên cho phép ứng dụng lịch họp xem lịch làm việc của mình, trong giới hạn chính sách tổ chức.
- Một quản trị viên được tổ chức ủy quyền cấp quyền cho một ứng dụng truy cập một số dữ liệu công việc.

Chữ **owner** nhấn mạnh **thẩm quyền cho phép truy cập**, không nhất thiết là quyền sở hữu pháp lý đối với dữ liệu hay quyền quản trị máy chủ lưu dữ liệu. Người dùng có thể chỉ được quyền quản lý một phần tài nguyên; quyền họ có thể cấp cho ứng dụng cũng bị giới hạn tương ứng. Trong hệ thống doanh nghiệp, chính sách của tổ chức có thể giới hạn hoặc thay thế việc chấp thuận trực tiếp của từng người dùng.

### Phân biệt bốn vai trò

| Vai trò OAuth 2.0 | Chức năng chính | Ví dụ trong hệ thống ảnh |
| --- | --- | --- |
| **Resource owner** | Có thẩm quyền cho phép truy cập tài nguyên | Người dùng có thư viện ảnh |
| **Client** | Ứng dụng xin và sử dụng quyền truy cập | Ứng dụng chỉnh sửa ảnh |
| **Authorization server (AS)** | Xác thực khi cần, đánh giá chính sách và phát hành token | `auth.example` |
| **Resource server (RS)** | Lưu trữ/cung cấp API được bảo vệ và kiểm tra quyền của yêu cầu | `api.photos.example` |

Đây là **vai trò logic**. Một sản phẩm có thể đảm nhiệm nhiều vai trò, nhưng trách nhiệm vẫn cần được phân biệt. Đặc biệt, **resource owner không phải là resource server**: người dùng quyết định hoặc có thẩm quyền về việc cấp quyền; API là nơi thực thi kiểm soát truy cập.

## 2. Resource owner tham gia quá trình cấp quyền như thế nào?

Xét ứng dụng chỉnh sửa ảnh bên thứ ba cần đọc một bộ sưu tập ảnh:

1. **Client đề nghị một quyền cụ thể**, chẳng hạn `photos.read`, và chỉ định API dự kiến sử dụng nếu authorization server hỗ trợ ràng buộc audience.
2. **Resource owner được chuyển đến authorization server** qua trình duyệt hoặc giao diện ủy quyền được hỗ trợ. Authorization server xác thực người dùng nếu cần và kiểm tra các chính sách liên quan.
3. **Resource owner chấp thuận hoặc từ chối** yêu cầu nếu luồng này yêu cầu sự đồng ý tương tác. Authorization server có thể áp dụng quyền đã được cấp trước đó hoặc chính sách quản trị, nên không phải lần nào cũng hiện màn hình đồng ý.
4. Khi yêu cầu hợp lệ, **authorization server cấp một authorization code ngắn hạn** cho client trong luồng Authorization Code.
5. **Client đổi code lấy access token** bằng cách chứng minh quyền sử dụng code; client công khai dùng PKCE để ràng buộc giao dịch. Authorization server quyết định token được phát hành với quyền, thời hạn và đối tượng sử dụng nào.
6. **Client gửi access token đến resource server**. Resource server kiểm tra token và quyết định yêu cầu đối với tài nguyên cụ thể có được phép hay không.

```mermaid
sequenceDiagram
    autonumber
    actor RO as Resource owner
    participant C as Client
    participant B as Trình duyệt
    participant AS as Authorization Server
    participant RS as Resource Server
    C->>B: Điều hướng yêu cầu ủy quyền
    B->>AS: client_id, scope, state, PKCE challenge
    AS->>RO: Xác thực / xin chấp thuận nếu cần
    RO-->>AS: Chấp thuận hoặc từ chối
    alt Được phép
        AS-->>B: Chuyển hướng kèm authorization code
        B-->>C: Callback chứa code và state
        C->>AS: Đổi code + code_verifier
        AS-->>C: Opaque access token
        C->>RS: Yêu cầu API + Bearer token
        RS->>AS: Introspection của token
        AS-->>RS: active, scope, sub, aud, exp (nếu có)
        RS-->>C: Dữ liệu nếu đủ quyền
    else Bị từ chối
        AS-->>B: Phản hồi lỗi access_denied
    end
```

Trong luồng này, **resource owner cấp hoặc là căn cứ xác định quyền**, nhưng **không tự phát hành access token và không trực tiếp kiểm tra từng lời gọi API**. Hai việc đó thuộc authorization server và resource server. Quyết định cuối cùng luôn chịu sự ràng buộc của chính sách hệ thống.

### Cấp quyền, xác thực và đăng nhập là ba khái niệm khác nhau

- **Authentication (xác thực):** xác định người dùng đang tương tác với authorization server là ai. Việc xác thực có thể dùng mật khẩu, passkey, MFA hoặc phiên đăng nhập sẵn có.
- **Authorization (phân quyền):** quyết định client được làm gì trên tài nguyên nào, theo chính sách của hệ thống và thẩm quyền của resource owner.
- **Consent (chấp thuận):** hành động người dùng đồng ý với một yêu cầu cụ thể, khi cần. Chấp thuận là một yếu tố của quyết định phân quyền, **không tự động đủ để bỏ qua các chính sách khác**.

OAuth 2.0 tập trung vào **ủy quyền truy cập**. Access token không mặc nhiên là bằng chứng đăng nhập của người dùng dành cho client. Nếu client cần xác thực danh tính người dùng theo chuẩn, thường sử dụng **OpenID Connect (OIDC)** với ID token và các kiểm tra tương ứng.

## 3. Ví dụ: resource owner cấp quyền đọc ảnh

Giả sử:

- Người dùng `user-42` là resource owner đối với ảnh `photo-001` trong hệ thống.
- Client `photo-editor` muốn **đọc** ảnh đó, không cần sửa hoặc xóa.
- Authorization server là `https://auth.example`.
- Resource server phục vụ API `https://api.photos.example`.

Client gửi người dùng đến một authorization endpoint, dùng Authorization Code và PKCE:

```http
GET /authorize?response_type=code&client_id=photo-editor&redirect_uri=https%3A%2F%2Feditor.example%2Fcallback&scope=photos.read&state=RANDOM_STATE&code_challenge=PKCE_CHALLENGE&code_challenge_method=S256 HTTP/1.1
Host: auth.example
```

Ở đây, `state` giúp client gắn phản hồi với giao dịch ban đầu và chống tấn công giả mạo yêu cầu; `code_challenge` là giá trị dẫn xuất từ `code_verifier` theo PKCE. Các giá trị trên chỉ minh họa, trong thực tế chúng phải được tạo và kiểm tra đúng chuẩn.

Sau khi người dùng chấp thuận và các chính sách đều cho phép, authorization server chuyển về `redirect_uri` cùng `code` và `state`. Client kiểm tra `state`, rồi gửi `code` cùng `code_verifier` tới token endpoint. Một phản hồi ví dụ:

```json
{
  "access_token": "Kp7rP4v8xQ...opaque...",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "photos.read"
}
```

Chuỗi access token này là **opaque**: client và resource server không được tự suy diễn `user-42`, `photos.read` hay thời hạn từ các ký tự bên trong nó. Giá trị token phải được giữ bí mật vì token loại **Bearer** có thể bị sử dụng bởi bất kỳ bên nào nắm được nó, trong phạm vi token còn hiệu lực và được API chấp nhận.

Client gọi API:

```http
GET /v1/photos/photo-001 HTTP/1.1
Host: api.photos.example
Authorization: Bearer Kp7rP4v8xQ...opaque...
```

Resource server thực hiện introspection đến authorization server qua kênh được bảo vệ, sử dụng phương thức xác thực được authorization server chấp nhận. Một yêu cầu minh họa theo RFC 7662:

```http
POST /introspect HTTP/1.1
Host: auth.example
Authorization: Basic BASE64_RS_CREDENTIALS
Content-Type: application/x-www-form-urlencoded

token=Kp7rP4v8xQ...opaque...
```

Phản hồi minh họa:

```json
{
  "active": true,
  "token_type": "Bearer",
  "client_id": "photo-editor",
  "sub": "user-42",
  "scope": "photos.read",
  "aud": "https://api.photos.example",
  "exp": 1893456000
}
```

Các trường ngoài `active` phụ thuộc vào cấu hình authorization server và hợp đồng giữa các hệ thống; chúng không được đảm bảo luôn có trong mọi phản hồi introspection. `exp` là thời điểm hết hạn tính bằng giây Unix, không phải số giây còn lại. Ví dụ trên mô tả một phản hồi hợp lệ về mặt cấu trúc, không phải token thật.

Resource server cần kiểm tra:

1. Kết quả đến từ **authorization server tin cậy** qua kết nối và phương thức xác thực hợp lệ; `active` phải là `true`.
2. Token được cấp **đúng cho API này** (ví dụ `aud` khớp `https://api.photos.example`) theo hợp đồng kiểm tra audience của hệ thống. Không được coi một token dành cho API khác là hợp lệ chỉ vì nó đang `active`.
3. Scope chứa quyền cần dùng, chẳng hạn `photos.read` đối với thao tác đọc.
4. Chủ thể được đại diện bởi `sub` và các thông tin ủy quyền khác **được phép đọc chính ảnh `photo-001`** theo chính sách phân quyền ở mức tài nguyên.
5. Token chưa hết hạn, chưa bị thu hồi và các ràng buộc bổ sung của API đều thỏa mãn. Authorization server có thể đã phản ánh hết hạn hoặc thu hồi qua `active`, nhưng resource server vẫn phải áp dụng các ràng buộc mà nó có trách nhiệm kiểm soát.

Điểm quan trọng: **`active: true` không đồng nghĩa “cho phép mọi yêu cầu”**. Một token còn hiệu lực, có `photos.read` nhưng được cấp cho người dùng khác hoặc API khác vẫn phải bị từ chối ở tài nguyên tương ứng. Nếu response không có metadata cần thiết để kiểm tra, API phải có cơ chế xác minh tương đương theo hợp đồng đã thiết kế; không được mặc định cho phép.

## 4. Scope, audience và quyền thực tế của resource owner

Ba khái niệm thường bị nhầm lẫn:

| Khái niệm | Câu hỏi mà nó trả lời | Minh họa |
| --- | --- | --- |
| **Quyền của resource owner** | Chủ thể này được phép quản lý tài nguyên nào? | `user-42` có quyền xem `photo-001` nhưng không xem ảnh riêng tư của `user-99` |
| **Scope của access token** | Client được ủy quyền thực hiện loại hành động nào? | `photos.read` cho đọc, không cho xóa |
| **Audience của access token** | Token được dự định sử dụng tại dịch vụ nào? | `https://api.photos.example` |

Có thể hình dung quyết định cấp phép là giao của các điều kiện:

```text
Cho phép đọc ảnh =
    token còn hiệu lực
    AND token dành cho API ảnh
    AND token có scope photos.read
    AND chủ thể có quyền đối với ảnh cụ thể
    AND chính sách bổ sung đều thỏa mãn
```

Scope là **giới hạn quyền ủy nhiệm**, không phải giấy phép truy cập tất cả bản ghi trong hệ thống. Người dùng không thể cấp cho ứng dụng nhiều quyền hơn thẩm quyền mà họ có. Ngược lại, người dùng có thể có quyền sửa ảnh nhưng chỉ đồng ý cấp `photos.read`; client vẫn không được sửa.

Khi nhiều người dùng hoặc tổ chức cùng tồn tại (*multi-tenant*), resource server còn phải đối chiếu tenant, quan hệ sở hữu, chia sẻ, vai trò quản trị và quyền ở từng đối tượng. Tránh suy luận rằng mọi yêu cầu mang cùng một `sub` hoặc cùng scope đều có quyền trên mọi tài nguyên thuộc một tenant.

## 5. Resource owner, subject và client có luôn là một?

**Không.** Ba khái niệm trả lời ba câu hỏi khác nhau:

- **Resource owner:** ai có thẩm quyền cho phép truy cập?
- **Subject (`sub`):** token mô tả danh tính/chủ thể nào, theo ngữ nghĩa mà authorization server quy định?
- **Client (`client_id`):** ứng dụng nào đã nhận quyền và đang sử dụng token?

Trong luồng người dùng cấp quyền cho ứng dụng bên thứ ba, `sub` thường đại diện cho người dùng đó. Nhưng không thể mặc định `sub` luôn là người sở hữu pháp lý của mọi bản ghi, hoặc `client_id` là resource owner. Trường hợp quản trị viên cấp quyền theo chính sách tổ chức, token đại diện dịch vụ hoặc quan hệ ủy quyền nhiều cấp cần định nghĩa rõ **ai thực hiện hành động, thay mặt ai, và truy cập đối tượng nào**.

Ở luồng **Client Credentials**, client thường truy cập tài nguyên thuộc quyền kiểm soát của chính mình hoặc theo thỏa thuận có sẵn với authorization server; không có bước xin chấp thuận tương tác từ một người dùng trong mỗi lần cấp token. Vì thế không nên cố gắng gán một “người dùng đã bấm đồng ý” cho mọi access token OAuth 2.0.

## 6. Thu hồi quyền: resource owner có thể làm gì?

Khi người dùng ngừng tin tưởng ứng dụng `photo-editor`, họ có thể rút quyền trong trang quản lý ứng dụng đã kết nối, nếu hệ thống cung cấp tính năng này. Từ góc nhìn thiết kế, cần phân biệt:

| Hành động | Ý nghĩa | Tác động cần được hệ thống xử lý |
| --- | --- | --- |
| Từ chối yêu cầu cấp quyền | Không tạo ủy quyền mới cho yêu cầu đó | Client nhận phản hồi lỗi thích hợp, ví dụ `access_denied` |
| Thu hồi quyền ủy nhiệm đã cấp | Client không còn được tiếp tục truy cập theo quyền đó | Authorization server hủy hiệu lực token/grant liên quan theo chính sách; từ chối cấp token mới nếu không còn quyền |
| Access token hết hạn | Token hiện tại không còn hợp lệ sau `exp` | Resource server từ chối token hết hạn, client cần quy trình lấy token mới khi được phép |
| Thu hồi/đổi quyền trên ảnh | Người dùng không còn được đọc một ảnh cụ thể | Resource server phải kiểm tra quyền tài nguyên hiện tại, kể cả khi token chưa hết hạn |

**Không thể suy ra rằng xóa ứng dụng ở thiết bị sẽ tự thu hồi mọi token**. Việc thu hồi cần được thực hiện ở hệ thống ủy quyền, chẳng hạn thông qua giao diện quản lý quyền hoặc cơ chế token revocation nếu được hỗ trợ (RFC 7009). Nếu authorization server đánh dấu token không còn hoạt động, introspection thường trả:

```json
{
  "active": false
}
```

Authorization server có thể không cung cấp thêm chi tiết cho token không hợp lệ nhằm tránh tiết lộ thông tin. Resource server phải từ chối truy cập trong trường hợp này.

### Caching introspection làm phát sinh độ trễ thu hồi

Gọi introspection cho từng request giúp kiểm tra trạng thái mới nhưng làm tăng độ trễ và tạo phụ thuộc vào authorization server. Caching kết quả `active: true` giảm tải nhưng khiến token đã thu hồi có thể **tiếp tục được chấp nhận đến khi bản cache hết hiệu lực**.

Một thiết kế thực tế cần:

- Ràng buộc TTL cache theo **thời gian hết hạn token** và ngưỡng tối đa nội bộ: `TTL <= min(exp - now, maxCacheTTL)` khi có `exp`, đồng thời xử lý thời gian lệch đồng hồ. Nếu thiếu `exp`, phải dùng quy tắc rõ ràng, không cache vô hạn.
- Xem xét TTL ngắn hơn hoặc cơ chế làm mất hiệu lực cache khi yêu cầu thu hồi gần như tức thời; với tác vụ nhạy cảm có thể introspect trực tiếp.
- Nếu introspection lỗi hoặc timeout, **không tự suy đoán token hợp lệ**. Chỉ sử dụng kết quả cache còn hạn khi chính sách cho phép; khi không có bằng chứng hợp lệ thì từ chối truy cập (fail closed) đối với API cần bảo vệ.
- Thiết kế timeout, connection pool, giới hạn retry và giám sát để sự cố authorization server không tạo bão request hoặc gây nghẽn toàn bộ API.

Caching là quyết định cân bằng hiệu năng và độ mới của trạng thái thu hồi. Resource owner có quyền rút ủy quyền nhưng **thời điểm resource server ngừng chấp nhận token phụ thuộc vào cơ chế phân phối và kiểm tra trạng thái**.

## 7. Các lỗi thiết kế thường gặp

| Lỗi | Vì sao nguy hiểm | Cách xử lý |
| --- | --- | --- |
| Client yêu cầu mật khẩu của resource owner | Làm lộ thông tin đăng nhập và phá vỡ ranh giới ủy quyền | Dùng Authorization Code + PKCE; tránh Resource Owner Password Credentials grant (ROPC), vốn bị cấm sử dụng theo OAuth 2.0 Security BCP (RFC 9700) |
| Hiểu “đã bấm đồng ý” là được truy cập mọi dữ liệu | Consent không vượt qua chính sách tổ chức hoặc ACL | Kiểm tra quyền tại từng tài nguyên |
| Chỉ kiểm tra `active` | Token hợp lệ có thể dành cho API khác hoặc thiếu scope | Kiểm tra audience, scope, chủ thể và các điều kiện cụ thể |
| Coi opaque token như JWT hoặc suy diễn từ chuỗi token | Chuỗi opaque không có định dạng claim công khai đáng tin | Dùng introspection hoặc cơ chế tra cứu/kiểm tra do AS cung cấp |
| Dùng token của người này cho yêu cầu của người khác | Dẫn đến truy cập chéo người dùng hoặc tenant | Ràng buộc token với ngữ cảnh và chính sách tài nguyên |
| Cache kết quả introspection quá lâu | Thu hồi quyền có hiệu lực trễ | TTL giới hạn và cơ chế invalidation phù hợp |
| Ghi token Bearer vào log hoặc URL | Bên đọc được token có thể giả mạo yêu cầu | Truyền bằng header `Authorization` qua HTTPS; che token trong log |
| Cấp scope quá rộng ngay từ đầu | Hậu quả lớn nếu token rò rỉ hoặc client bị xâm nhập | Yêu cầu quyền tối thiểu, hiển thị mục đích rõ ràng, chỉ cấp scope cần thiết |

Sử dụng PKCE, đối chiếu `state`, kiểm tra chính xác redirect URI và dùng HTTPS giúp bảo vệ luồng cấp quyền. Các biện pháp này **không thay thế** việc resource server kiểm tra quyền truy cập tài nguyên.

## 8. Những điểm cần giữ nhất quán khi thiết kế hệ thống

Trong hệ thống dùng opaque access token, nên định nghĩa rõ **hợp đồng giữa authorization server và resource server**: endpoint và cách xác thực introspection, các trường bắt buộc (ví dụ `sub`, `scope`, `aud`, `exp`), cách xác định chủ thể, cách kiểm tra quyền trên tài nguyên, chính sách cache và hành vi khi introspection không khả dụng.

Đồng thời, giao diện cấp quyền cần thể hiện dễ hiểu **ứng dụng nào xin quyền gì, truy cập loại tài nguyên nào, quyền có thể được rút ở đâu**. Chính sách cấp quyền của tổ chức và quyền của resource owner phải thống nhất với những gì access token thực sự cho phép.

Từ đó có thể phân chia trách nhiệm rõ ràng: **resource owner là căn cứ về thẩm quyền**, authorization server xác lập và phát hành quyền ủy nhiệm, còn resource server **xác minh token và thực thi quyền trên từng yêu cầu**. Đây là mối liên hệ cốt lõi giữa vai trò resource owner trong OAuth 2.0 và việc sử dụng opaque token kèm introspection.

### Tài liệu chuẩn liên quan

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** định nghĩa bốn vai trò và các luồng cấp quyền.
- **RFC 7636 — Proof Key for Code Exchange by OAuth Public Clients:** cơ chế PKCE bảo vệ quá trình đổi authorization code.
- **RFC 7662 — OAuth 2.0 Token Introspection:** giao diện kiểm tra trạng thái và metadata của token.
- **RFC 7009 — OAuth 2.0 Token Revocation:** cơ chế yêu cầu thu hồi token.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** các hướng dẫn bảo mật hiện hành, bao gồm không dùng ROPC.
