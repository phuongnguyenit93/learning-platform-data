# Điều kiện cấp và mục đích refresh token

## Bối cảnh và mục tiêu

Bài học thuộc module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`, trong chương **Refresh token**. Module giúp người học phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token và ID token, xác minh token, quản lý phiên, consent, refresh, thu hồi và phòng vệ trước tấn công trên ứng dụng web, mobile và dịch vụ.

Đây là kiến thức bảo mật ở mức giao thức, áp dụng cho nhiều nền tảng. Nội dung không phụ thuộc Java, Spring hay Spring Security.

Access token thường có thời hạn ngắn và được gửi đến resource server để truy cập API. Khi access token hết hạn, ứng dụng có thể cần lấy token mới mà không yêu cầu người dùng thực hiện lại toàn bộ quy trình đăng nhập. OAuth 2.0 cung cấp **refresh token** cho mục đích này: một credential được Authorization Server cấp cho client để yêu cầu access token mới theo authorization grant đã được cấp.

Refresh token là tùy chọn. Authorization Server quyết định có cấp hay không dựa trên loại grant, client, scope, consent, chính sách rủi ro và khả năng bảo vệ credential. Việc client yêu cầu quyền truy cập hoặc gửi scope `offline_access` không tự động bảo đảm sẽ nhận được refresh token.

Sau bài học, người học có thể:

- Giải thích mục đích của refresh token và phân biệt nó với access token, ID Token.
- Xác định các điều kiện và chính sách ảnh hưởng đến việc Authorization Server cấp refresh token.
- Giải thích `offline_access` trong OpenID Connect và yêu cầu consent liên quan.
- Phân biệt refresh token cho quyền truy cập thay mặt người dùng với token cấp cho workload.
- Hiểu refresh token gắn với client và authorization grant, không mở rộng quyền đã được cấp.
- Nhận diện các trường hợp không nên hoặc không cần cấp refresh token.

## Refresh token dùng để làm gì?

Refresh token cho phép client yêu cầu một access token mới khi access token hiện tại hết hạn hoặc không còn phù hợp để tiếp tục truy cập resource. Client gửi refresh token đến Token Endpoint của Authorization Server; không gửi refresh token đến API/resource server.

```mermaid
sequenceDiagram
    participant App as Client / RP
    participant AS as Authorization Server
    participant API as Resource Server
    App->>AS: Authorization grant ban đầu
    AS-->>App: Access token + (có thể) refresh token
    App->>API: Request với access token
    API-->>App: API response hoặc token expired
    App->>AS: grant_type=refresh_token + refresh token
    Note over App,AS: Confidential client xác thực client nếu được yêu cầu
    AS->>AS: Kiểm tra refresh token, client, grant và policy
    AS-->>App: Access token mới + (có thể) refresh token mới
    App->>API: Request tiếp theo với access token mới
```

Refresh token thường có vòng đời dài hơn access token, nhưng không mặc định là vô thời hạn. Authorization Server có thể đặt thời hạn tuyệt đối, thời hạn không hoạt động, giới hạn số lần sử dụng, rotation, ràng buộc sender hoặc thu hồi theo grant.

### Phân biệt các loại token

| Token | Mục đích | Nơi gửi thông thường |
|---|---|---|
| Access token | Trình bày quyền truy cập API/resource | Resource server trong `Authorization: Bearer ...` hoặc cơ chế sender-constrained tương ứng |
| Refresh token | Yêu cầu Authorization Server cấp access token mới theo grant đã có | Chỉ Token Endpoint của Authorization Server |
| ID Token | Mang kết quả xác thực End-User cho RP trong OIDC | RP/client dùng để xác minh đăng nhập; không gửi đến API thay access token |

Refresh token không phải access token có thời hạn dài. Nó là credential có quyền yêu cầu cấp access token mới; nếu bị đánh cắp, kẻ tấn công có thể tiếp tục lấy token cho đến khi grant hoặc refresh token bị hết hạn/thu hồi hoặc các biện pháp bảo vệ chặn lại.

## Điều kiện chung để Authorization Server cấp refresh token

OAuth 2.0 không yêu cầu Authorization Server phải phát hành refresh token cho mọi client hoặc mọi grant. Authorization Server **có thể** cấp refresh token khi cấp access token và phải áp dụng chính sách phù hợp với client/grant.

Các điều kiện thường được xem xét:

1. **Grant type hỗ trợ refresh**: luồng cấp quyền và chính sách của Authorization Server cho phép sử dụng refresh token. Không phải mọi grant đều phù hợp.
2. **Client được nhận token**: refresh token được cấp cho một client cụ thể và phải được ràng buộc với client đó. Authorization Server cần xác định client bằng client authentication hoặc nhận diện public client theo registration.
3. **Có authorization grant hợp lệ**: người dùng hoặc chủ thể có thẩm quyền đã cấp quyền ban đầu; grant chưa bị thu hồi hoặc hết hiệu lực.
4. **Scope/resource được phép**: quyền yêu cầu nằm trong phạm vi được phê duyệt; token mới không được tự mở rộng quyền vượt grant ban đầu.
5. **Consent và điều kiện xử lý dữ liệu**: nếu yêu cầu quyền truy cập khi người dùng không hiện diện, OP cần bảo đảm consent hoặc căn cứ xử lý phù hợp theo chính sách và quy định áp dụng.
6. **Chính sách rủi ro**: client có thể lưu credential an toàn, có cơ chế rotation hoặc sender-constraining khi cần, và đáp ứng yêu cầu vận hành của OP.

Đây là các nhóm điều kiện chính sách, không phải danh sách trường giao thức bắt buộc giống nhau ở mọi Authorization Server. Quy tắc chính xác phụ thuộc OAuth/OIDC profile và cấu hình provider.

### Refresh token không được bảo đảm chỉ vì client yêu cầu

Client có thể cần quyền truy cập dài hạn, nhưng Authorization Server vẫn có thể từ chối cấp refresh token hoặc chỉ cấp token có thời hạn/giới hạn chặt hơn. Ví dụ:

- Client không được phê duyệt quyền truy cập offline.
- User consent chưa đáp ứng yêu cầu của OP.
- Client là public client nhưng chưa có cơ chế bảo vệ refresh token phù hợp.
- Grant type hoặc policy của OP không cho phép refresh token.
- Tài nguyên chỉ cần một lần truy cập ngắn hạn.
- Tài khoản, client hoặc grant đang bị hạn chế do rủi ro.

Ứng dụng phải xử lý trường hợp token response không có `refresh_token`. Không giả định field này luôn tồn tại và không tự tạo credential thay thế.

## Authorization Code Flow và refresh token

Authorization Code Flow là luồng phổ biến để cấp access token cho ứng dụng người dùng. Sau khi OP xác thực End-User và xử lý consent, client nhận authorization code và đổi code tại Token Endpoint. Authorization Server có thể trả access token, ID Token trong OIDC và refresh token nếu chính sách cho phép.

Ví dụ token response:

```json
{
  "access_token": "eyJhbGciOi...",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "openid profile email",
  "id_token": "eyJhbGciOi...",
  "refresh_token": "rt_opaque_value..."
}
```

Đây là response minh họa. Refresh token có thể là chuỗi opaque hoặc định dạng khác do Authorization Server quản lý. Client không được tự giải mã hoặc dựa vào cấu trúc nội bộ của refresh token trừ khi profile triển khai quy định rõ.

Với public client như SPA hoặc ứng dụng mobile, Authorization Code Flow nên dùng PKCE. PKCE bảo vệ authorization code; nó không tự bảo vệ refresh token sau khi token đã được cấp. Refresh token cần cơ chế bảo vệ riêng như rotation hoặc sender-constraining theo thực hành bảo mật hiện đại.

## `offline_access` trong OpenID Connect

Trong OIDC, scope `offline_access` biểu thị yêu cầu được truy cập tài nguyên khi End-User không hiện diện tại client. Nó thường được dùng khi ứng dụng cần tiếp tục thực hiện tác vụ sau khi người dùng đóng ứng dụng hoặc rời phiên tương tác, ví dụ đồng bộ dữ liệu đã được cho phép.

Ví dụ authorization request:

```text
response_type=code
scope=openid profile offline_access
client_id=calendar-client
```

`offline_access` là scope được OIDC định nghĩa, không phải scope OAuth chung bắt buộc mọi provider phải hiểu. OP có thể áp dụng chính sách riêng về việc hỗ trợ scope này và cấp refresh token.

### Yêu cầu consent cho offline access

Khi RP yêu cầu `offline_access`, OP phải bảo đảm consent cho offline access đã được cấp hoặc có căn cứ khác được phép xử lý theo chính sách áp dụng. Theo OIDC Core, khi sử dụng tham số `prompt`, yêu cầu cần bao gồm `consent` trừ khi các điều kiện xử lý khác áp dụng. Điều này giúp người dùng hiểu ứng dụng muốn tiếp tục truy cập khi họ không hiện diện.

Consent nên nêu rõ:

- Ứng dụng nào sẽ giữ quyền truy cập.
- Dữ liệu hoặc resource nào có thể được truy cập.
- Mục đích sử dụng và các thao tác dự kiến.
- Việc truy cập có thể tiếp tục khi người dùng không mở ứng dụng.
- Cách xem, giới hạn hoặc thu hồi quyền đã cấp.

Consent không có nghĩa người dùng đồng ý vô thời hạn. OP/RP có thể giới hạn thời gian, yêu cầu consent lại hoặc thu hồi grant theo chính sách. `offline_access` cũng không buộc OP phải cấp refresh token trong mọi trường hợp.

### Vì sao cần Authorization Code Flow?

OIDC Core yêu cầu authorization request có `offline_access` phải sử dụng `response_type=code` để hỗ trợ việc cấp refresh token theo mô hình back-channel. Không nên yêu cầu offline access thông qua các flow trả token trực tiếp qua front-channel như Implicit Flow.

Với ứng dụng mới, dùng Authorization Code Flow với PKCE; confidential client còn thực hiện client authentication tại Token Endpoint theo registration. PKCE và client authentication giải quyết các rủi ro khác nhau.

## Phân biệt refresh token cho người dùng và machine-to-machine

Refresh token thường hữu ích trong luồng delegated access khi ứng dụng được người dùng cho phép tiếp tục truy cập trong thời gian họ không hiện diện. Với machine-to-machine, client thường có thể xác thực lại bằng workload identity hoặc client credential để yêu cầu access token mới.

| Tình huống | Cách lấy token mới thường phù hợp |
|---|---|
| Ứng dụng thay mặt người dùng, cần tiếp tục đồng bộ khi người dùng vắng mặt | Refresh token theo grant/consent offline, với rotation hoặc sender-constraining phù hợp |
| Service-to-service dùng Client Credentials Grant | Xác thực client/workload lại và yêu cầu access token mới; OAuth 2.0 nêu rằng refresh token không nên được cấp trong Client Credentials Grant |
| Tác vụ chỉ cần một lần gọi API | Access token ngắn hạn có thể đã đủ; không cần lưu refresh token |
| Người dùng đã thu hồi quyền hoặc grant hết hạn | Không tiếp tục refresh; yêu cầu cấp quyền lại theo chính sách |

Không lưu refresh token của một nhân viên để dùng làm credential cho service nền. Nếu dịch vụ cần truy cập bằng danh tính riêng, hãy dùng workload identity/client credentials. Nếu dịch vụ thay mặt người dùng, phải duy trì ngữ cảnh delegated authorization rõ ràng.

## Giới hạn quyền khi refresh

Refresh token gắn với client và authorization grant ban đầu. Khi client gửi refresh request, Authorization Server có thể phát access token mới nhưng không được cấp quyền vượt quá phạm vi grant đã được cấp.

Ví dụ refresh request:

```http
POST /token HTTP/1.1
Host: identity.example
Authorization: Basic <client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=rt_opaque_value
```

Client có thể gửi `scope` tùy chọn để yêu cầu phạm vi hẹp hơn nếu Authorization Server hỗ trợ. Nếu scope được gửi, nó không được vượt quá scope đã cấp trong grant ban đầu. Nếu bỏ qua scope, Authorization Server áp dụng quy tắc của OAuth và policy để duy trì phạm vi đã được cấp.

Refresh token không phải cách xin thêm quyền mới. Muốn có scope mới, client cần thực hiện authorization flow phù hợp để người dùng/resource owner hoặc chính sách hệ thống cấp quyền bổ sung.

## Client binding và xác thực tại Token Endpoint

Refresh token phải được ràng buộc với client mà nó được cấp. Confidential client thường phải xác thực tại Token Endpoint khi sử dụng refresh token theo phương thức đã đăng ký. Authorization Server kiểm tra refresh token có thuộc client đó và grant còn hiệu lực không.

Public client không thể giữ client secret tĩnh. Vì vậy, refresh token dành cho public client cần được bảo vệ bằng biện pháp giảm rủi ro như:

- **Refresh token rotation**: mỗi lần refresh thành công, Authorization Server phát refresh token mới và vô hiệu hóa token cũ.
- **Sender-constrained refresh token**: ràng buộc token với một khóa hoặc cơ chế chứng minh quyền sở hữu của client, ví dụ DPoP hoặc mTLS khi profile hỗ trợ.

RFC 9700 yêu cầu Authorization Server phát hiện replay đối với refresh token của public client bằng rotation hoặc sender-constraining. Chỉ kiểm tra `client_id` là chưa đủ để chứng minh public client hợp lệ.

## Vòng đời và chính sách thời hạn

Authorization Server có thể áp dụng nhiều giới hạn:

- **Absolute expiration**: thời điểm refresh token hết hạn bất kể có được sử dụng hay không.
- **Idle/inactivity expiration**: hết hạn sau một khoảng thời gian không được sử dụng.
- **Rotation**: token cũ bị vô hiệu hóa sau khi token mới được cấp.
- **Grant expiration/revocation**: toàn bộ quyền đã cấp hết hạn hoặc bị thu hồi, khiến refresh token không còn sử dụng được.
- **Risk-based revocation**: thu hồi khi phát hiện credential bị lộ, hành vi bất thường hoặc tài khoản bị khóa.

Refresh token có thể tồn tại lâu hơn access token để giảm số lần người dùng phải đăng nhập, nhưng cần giới hạn rõ ràng. Token dài hạn làm tăng tác động khi bị đánh cắp; cần cân bằng trải nghiệm, rủi ro và yêu cầu nghiệp vụ.

## Xử lý khi không được cấp refresh token

Nếu Authorization Server chỉ trả access token:

1. Client sử dụng access token đến khi hết hạn hoặc không còn hợp lệ.
2. Khi cần token mới, client xác định liệu grant có thể được thực hiện lại mà không cần tương tác hay không.
3. Nếu có phiên OP hợp lệ và policy cho phép, client có thể khởi tạo authorization request mới; kết quả vẫn phụ thuộc consent, freshness và policy.
4. Nếu cần người dùng hiện diện hoặc consent mới, client chuyển sang tương tác đăng nhập/cấp quyền.
5. Không dùng mật khẩu người dùng lưu cục bộ, không tự tạo refresh token và không cố kéo dài access token đã hết hạn.

Đối với service-to-service, client thường xác thực workload lại bằng credential/federation để lấy access token mới. Đây là cách duy trì quyền của chính workload, không phải offline delegated access của người dùng.

## Lỗi thường gặp và cách phòng vệ

| Lỗi | Hậu quả | Cách phòng vệ |
|---|---|---|
| Giả định mọi token response đều có refresh token | Ứng dụng lỗi khi OP không cấp token | Xử lý field tùy chọn; xác định luồng tương tác lại khi không có refresh token. |
| Xem refresh token như access token | Gửi credential dài hạn đến API và làm lộ quyền refresh | Chỉ gửi refresh token đến Token Endpoint qua TLS. |
| Coi `offline_access` là bảo đảm cấp token | Ứng dụng giả định có quyền truy cập offline dù OP từ chối | Hiểu đây là yêu cầu scope; OP vẫn áp dụng consent và policy. |
| Không giải thích offline access trong consent | Người dùng không biết ứng dụng tiếp tục truy cập khi họ vắng mặt | Nêu rõ resource, mục đích, thời gian và cách thu hồi. |
| Cấp refresh token cho public client không có bảo vệ | Token bị đánh cắp có thể bị phát lại | Dùng rotation hoặc sender-constraining; bảo vệ storage. |
| Dùng refresh token cho Client Credentials Grant | Tạo credential dài hạn không cần thiết cho workload | Xác thực workload lại để lấy access token; không cấp refresh token trong grant này. |
| Cho refresh mở rộng scope | Client có thể lấy quyền ngoài grant ban đầu | Giới hạn scope mới trong phạm vi đã cấp; scope bổ sung cần authorization mới. |
| Không thay token cũ sau rotation | Token cũ có thể bị reuse hoặc client tự khóa phiên | Lưu token mới nguyên tử và ngừng dùng token cũ ngay sau response thành công. |
| Lưu refresh token trong nơi browser script đọc được | XSS có thể lấy credential dài hạn | Ưu tiên BFF/server-side storage; mobile dùng secure storage của hệ điều hành. |

## Ví dụ tổng hợp

Một ứng dụng lịch cho phép người dùng đồng bộ sự kiện mỗi giờ, kể cả khi người dùng đã đóng ứng dụng. Ứng dụng cần quyền đọc lịch trong phạm vi được người dùng đồng ý.

1. RP khởi tạo OIDC Authorization Code Flow với PKCE, scope `openid calendar.read offline_access`.
2. OP xác thực người dùng và hiển thị consent, nêu rõ ứng dụng có thể tiếp tục đọc lịch khi người dùng không mở ứng dụng.
3. Nếu consent và policy được đáp ứng, OP có thể cấp authorization code; client đổi code tại Token Endpoint và nhận access token cùng refresh token.
4. Ứng dụng lưu refresh token trong vùng lưu trữ phù hợp với loại client; không ghi token vào log hoặc gửi đến Calendar API.
5. Khi access token hết hạn, ứng dụng gửi refresh token đến Token Endpoint. Với public client, OP áp dụng rotation hoặc sender-constraining theo policy.
6. Nếu OP trả refresh token mới, client lưu token mới và ngừng sử dụng token cũ. Nếu phát hiện token cũ bị reuse, OP có thể thu hồi cả token family/grant theo chính sách.
7. Khi người dùng thu hồi consent, OP/RP vô hiệu hóa grant/refresh token theo khả năng; ứng dụng ngừng đồng bộ và xóa credential lưu cục bộ.

Nếu OP không cấp refresh token, ứng dụng không thể giả định vẫn được đồng bộ nền. Nó cần thông báo rằng người dùng có thể phải cấp quyền hoặc đăng nhập lại khi phiên hiện tại kết thúc.

## Nguyên tắc ghi nhớ

- Refresh token là credential để yêu cầu access token mới tại Authorization Server; không dùng nó để gọi resource server.
- Authorization Server có thể cấp refresh token theo grant, client, consent và policy; token không được bảo đảm chỉ vì client yêu cầu.
- `offline_access` trong OIDC yêu cầu quyền truy cập khi End-User không hiện diện; OP phải bảo đảm consent hoặc căn cứ xử lý phù hợp và vẫn có thể từ chối cấp token.
- OIDC yêu cầu authorization request có `offline_access` dùng `response_type=code`; Authorization Code Flow với PKCE là lựa chọn phù hợp cho ứng dụng mới.
- Refresh token gắn với client và grant; refresh không được mở rộng scope vượt quyền đã cấp.
- Confidential client xác thực tại Token Endpoint theo registration; public client cần rotation hoặc sender-constraining để giảm replay.
- Client Credentials Grant thường lấy token mới bằng cách xác thực workload lại; không nên cấp refresh token cho grant này.
- Nếu không có refresh token, xử lý tương tác/cấp quyền lại theo policy; không lưu mật khẩu người dùng hoặc tự tạo credential thay thế.
