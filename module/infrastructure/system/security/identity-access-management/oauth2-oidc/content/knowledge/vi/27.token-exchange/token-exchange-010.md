# Phân biệt trao đổi token với đăng nhập, account linking và cấp phiên

OAuth 2.0 Token Exchange, được chuẩn hóa trong RFC 8693, cho phép một client gửi token hiện có đến authorization server (AS) để nhận một token khác phù hợp với resource, audience hoặc ngữ cảnh sử dụng tiếp theo. Cơ chế này thường dùng khi một dịch vụ cần gọi dịch vụ phía sau thay mặt người dùng, hoặc khi token ban đầu không dành cho API đích. Token Exchange thay đổi hình thức hoặc phạm vi token theo chính sách của AS; nó không tự xác thực người dùng tương tác, không liên kết hai tài khoản và không tự tạo phiên đăng nhập cho ứng dụng.

Ba khái niệm dễ bị nhầm là đăng nhập (authentication), liên kết tài khoản (account linking) và cấp phiên ứng dụng (session issuance). Đăng nhập xác minh người dùng; account linking gắn một danh tính bên ngoài với tài khoản nội bộ sau khi chứng minh quyền kiểm soát; cấp phiên tạo trạng thái đăng nhập cục bộ cho ứng dụng. Token Exchange xử lý việc chuyển đổi token trong một ranh giới tin cậy đã được AS cho phép. Một hệ thống có thể dùng các cơ chế này cùng nhau, nhưng không được coi chúng là một thao tác duy nhất.

## 1. Bốn hoạt động có mục đích khác nhau

| Hoạt động | Câu hỏi chính | Đầu vào điển hình | Kết quả | Có tự xác thực người dùng tương tác không? |
|---|---|---|---|---|
| Token Exchange | Token hiện có có thể được đổi thành token phù hợp cho resource/ngữ cảnh khác không? | Subject token, có thể có actor token, resource/audience và scope được yêu cầu. | Token mới do AS phát hành theo policy. | Không. AS đánh giá token đầu vào và quyền trao đổi; không mặc nhiên thực hiện đăng nhập tương tác. |
| Login/authentication | Ai đang đăng nhập và đã chứng minh danh tính theo mức nào? | Authorization Code Flow, OIDC Authentication Request, credential hoặc phương thức xác thực khác. | Kết quả xác thực; với OIDC thường có ID token. | Có, tùy luồng và trạng thái SSO của OP. |
| Account linking | Danh tính bên ngoài nào thuộc về tài khoản nội bộ nào? | Danh tính đã xác thực, bằng chứng kiểm soát cả hai tài khoản và quyết định liên kết. | Bản ghi liên kết giữa tài khoản nội bộ với `(iss, sub)` bên ngoài. | Thường cần xác thực/ủy quyền rõ ràng cho cả hai phía. |
| Session issuance | Ứng dụng có tạo phiên đăng nhập cục bộ cho người dùng không? | Kết quả xác thực đã kiểm tra, danh tính nội bộ và policy phiên. | Cookie/session ID hoặc trạng thái phiên phía server. | Không nhất thiết xác thực lại; nhưng phải dựa trên kết quả xác thực hợp lệ và policy phiên. |

Token Exchange có thể xảy ra trong khi người dùng đã đăng nhập và có phiên ứng dụng đang hoạt động. Việc đổi token thành công không có nghĩa người dùng vừa đăng nhập lại, vừa đồng ý liên kết tài khoản hoặc vừa được cấp một phiên mới.

## 2. Token Exchange giải quyết vấn đề gì?

Giả sử người dùng đăng nhập vào ứng dụng và nhận access token có audience `orders-api`. API đơn hàng cần gọi `shipping-api` để tạo vận đơn. Nếu `shipping-api` không chấp nhận token dành cho `orders-api`, API đơn hàng không nên chuyển tiếp nguyên token ban đầu rồi mong dịch vụ phía sau tự diễn giải.

Thay vào đó, API đơn hàng có thể yêu cầu AS đổi token đầu vào thành token dành cho `shipping-api`, với scope tối thiểu như `shipment.create`. AS xác minh token đầu vào, client đang yêu cầu, actor nếu có, resource/audience và policy delegation. Nếu được phép, AS phát hành token mới để gọi đúng API đích.

Token mới có thể:

- Có audience/resource khác với token đầu vào.
- Có scope hẹp hơn, phù hợp đúng thao tác dịch vụ phía sau.
- Giữ chủ thể người dùng ban đầu và thể hiện dịch vụ đang hành động thay mặt họ.
- Có thời hạn ngắn hơn hoặc các ràng buộc khác theo policy của AS.
- Dùng định dạng hoặc loại token được hệ thống đích hỗ trợ.

Token Exchange không phải công cụ để vượt qua audience validation, tự tăng quyền hoặc biến một token không đáng tin thành token hợp lệ. AS chỉ được phát hành token mới khi token đầu vào và yêu cầu trao đổi thỏa mãn chính sách đã cấu hình.

## 3. Subject token, actor token và token được yêu cầu

RFC 8693 phân biệt các thành phần chính:

| Thành phần | Ý nghĩa | Câu hỏi cần trả lời |
|---|---|---|
| `subject_token` | Token đại diện cho chủ thể mà yêu cầu trao đổi hướng tới, thường là người dùng hoặc workload. | Token đang nói về ai? |
| `subject_token_type` | URI định danh loại token của `subject_token`. | Token đầu vào thuộc định dạng/loại nào? |
| `actor_token` | Token đại diện cho actor đang thực hiện hành động thay mặt subject, nếu có. | Ai đang hành động thay mặt subject? |
| `actor_token_type` | URI định danh loại token của actor token; bắt buộc khi có `actor_token`. | Token actor thuộc loại nào? |
| `requested_token_type` | Loại token mà client muốn AS phát hành. | Client cần token đầu ra loại nào? |
| `resource` / `audience` | Resource hoặc audience mà token đầu ra hướng đến, nếu AS hỗ trợ. | Token mới được dùng ở đâu? |
| `scope` | Phạm vi quyền client yêu cầu cho token đầu ra. | Token mới cần quyền nào? |

Các token type được biểu diễn bằng URI theo registry của OAuth Token Exchange. Ví dụ, access token thường dùng `urn:ietf:params:oauth:token-type:access_token`; JWT có thể dùng `urn:ietf:params:oauth:token-type:jwt`; ID token có token type riêng. AS quyết định loại đầu vào nào được chấp nhận và loại đầu ra nào có thể phát hành.

`subject_token` và `actor_token` không phải hai tên gọi cho cùng một token. Subject là chủ thể mà quyền truy cập đang được thực hiện thay mặt; actor là thành phần thực hiện hành động. Một yêu cầu có thể không cần actor token nếu policy không yêu cầu thể hiện actor riêng, nhưng nếu gửi `actor_token` thì phải khai báo `actor_token_type` tương ứng.

## 4. Token Exchange request và response

Client gửi yêu cầu đến token endpoint bằng grant type được định nghĩa trong RFC 8693:

```http
POST /token HTTP/1.1
Host: id.example.com
Content-Type: application/x-www-form-urlencoded
Authorization: Basic CLIENT_CREDENTIALS

grant_type=urn:ietf:params:oauth:grant-type:token-exchange&
subject_token=SUBJECT_ACCESS_TOKEN&
subject_token_type=urn:ietf:params:oauth:token-type:access_token&
actor_token=SERVICE_A_TOKEN&
actor_token_type=urn:ietf:params:oauth:token-type:access_token&
requested_token_type=urn:ietf:params:oauth:token-type:access_token&
resource=https%3A%2F%2Fshipping.example.com%2F&
scope=shipment.create
```

Đây là ví dụ minh họa. Client confidential phải xác thực theo phương thức đã đăng ký. Việc gửi `actor_token` không thay thế client authentication: client authentication xác định ứng dụng gọi token endpoint; actor token cung cấp thông tin về actor trong ngữ cảnh ủy quyền. Public client không được nhúng secret dùng chung vào ứng dụng để giả làm confidential client.

AS kiểm tra token đầu vào, loại token, issuer, audience, thời hạn, trạng thái, client, quyền trao đổi, actor và resource/scope được yêu cầu. Nếu chấp thuận, AS trả token mới theo token response của RFC 8693, trong đó `issued_token_type` cho biết loại token được phát hành.

Ví dụ response:

```json
{
  "access_token": "EXCHANGED_ACCESS_TOKEN",
  "issued_token_type": "urn:ietf:params:oauth:token-type:access_token",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "shipment.create"
}
```

Client phải dùng token mới theo loại token, audience và scope thực tế được cấp. Không giả định token đầu ra luôn là JWT, luôn có cùng subject hoặc được phép gửi đến mọi API. Nếu AS không trả scope hoặc có quy tắc riêng, client cần diễn giải theo hợp đồng và đặc tả áp dụng; resource server vẫn xác minh token độc lập.

## 5. Subject, actor và delegation so với impersonation

Token Exchange có thể hỗ trợ hai ngữ cảnh thường gặp:

- **Delegation:** dịch vụ thực hiện một hành động thay mặt người dùng nhưng vẫn giữ được thông tin phân biệt người dùng (subject) và dịch vụ (actor). Policy có thể giới hạn actor chỉ được thực hiện một số hành động cho subject.
- **Impersonation:** token đầu ra thể hiện chủ thể như thể yêu cầu đến từ subject, trong khi thông tin actor có thể không được thể hiện đầy đủ trong token đầu ra. Cơ chế này có rủi ro cao hơn vì downstream có thể khó phân biệt người dùng trực tiếp với dịch vụ đang giả lập quyền của người dùng.

Ví dụ: người dùng `user-42` yêu cầu API đơn hàng tạo vận đơn. `orders-api` là actor; người dùng vẫn là subject. AS có thể phát hành token cho `shipping-api` mang subject `user-42` và claim actor cho `orders-api`, theo profile và policy đã thống nhất.

Một số JWT profile có claim `act` để thể hiện actor và claim `may_act` để biểu diễn actor được phép hành động thay mặt subject theo quy ước của AS. Các claim này chỉ có ý nghĩa khi issuer, định dạng và policy được thống nhất; RS không được tự suy diễn quyền từ việc một claim có tên `act` hoặc `may_act` xuất hiện.

Để tránh nhầm lẫn:

| Thuộc tính | Subject | Actor |
|---|---|---|
| Vai trò | Người dùng/workload mà quyền đang được thực hiện thay mặt. | Dịch vụ/client thực hiện hành động. |
| Ví dụ | `user-42` | `orders-api` |
| Policy quan tâm | Subject có quyền trên tài nguyên và hành động không? | Actor có được phép hành động thay mặt subject và trong phạm vi nào? |
| Audit | Ai là chủ thể hưởng/đại diện quyền? | Thành phần nào thực sự gọi dịch vụ? |

Không dùng Token Exchange để che giấu actor hoặc làm mất dấu vết audit. Với hành động nhạy cảm, downstream cần biết cả subject lẫn actor và kiểm tra quan hệ delegation theo policy.

## 6. Token Exchange không phải đăng nhập OIDC

OIDC Authentication Flow trả lời câu hỏi người dùng là ai và có được xác thực theo yêu cầu không. Trong Authorization Code Flow, client chuyển người dùng đến OP, người dùng xác thực hoặc dùng SSO session, OP trả authorization code và client đổi code lấy token. ID token là kết quả xác thực dành cho OIDC client; client phải xác minh chữ ký, issuer, audience, thời hạn và các claim như `nonce`/`auth_time` khi áp dụng.

Token Exchange bắt đầu từ token đã có. Client gửi subject token đến AS để xin một token mới theo policy. Nó không tự mở màn hình đăng nhập, không yêu cầu người dùng nhập credential và không tạo bằng chứng rằng người dùng vừa thực hiện xác thực tương tác.

Ví dụ khác biệt:

| Tình huống | Cơ chế phù hợp |
|---|---|
| Người dùng mở ứng dụng lần đầu và cần đăng nhập. | OIDC Authorization Code Flow với PKCE; có thể có SSO nếu OP session còn hiệu lực. |
| API A cần gọi API B bằng quyền giới hạn của người dùng đã đăng nhập. | Token Exchange nếu AS hỗ trợ và policy cho phép delegation. |
| Người dùng cần xác thực lại trước khi đổi email hoặc phê duyệt giao dịch. | OIDC reauthentication/step-up theo policy, ví dụ `max_age`, `auth_time`, `acr` hoặc `amr`; không chỉ refresh/exchange token. |
| API cần token dành riêng cho audience của downstream service. | Token Exchange hoặc cơ chế cấp token phù hợp do AS hỗ trợ. |

Một token đầu vào hợp lệ không chứng minh người dùng vừa xác thực gần đây. Nếu nghiệp vụ yêu cầu mức xác thực cao hoặc xác thực gần thời điểm thao tác, AS/RP phải kiểm tra ngữ cảnh xác thực theo OIDC và policy riêng.

## 7. Token Exchange không phải account linking

Account linking là quá trình liên kết một danh tính từ OP/IdP bên ngoài với tài khoản nội bộ. Ví dụ, người dùng đã có tài khoản tại ứng dụng và muốn liên kết thêm danh tính đăng nhập từ một nhà cung cấp khác.

Quy trình liên kết tài khoản cần:

1. Người dùng đã đăng nhập và chứng minh quyền kiểm soát tài khoản nội bộ hiện tại.
2. Ứng dụng khởi tạo một authorization flow riêng với OP bên ngoài.
3. Ứng dụng xác minh kết quả OIDC của OP bên ngoài, gồm issuer, audience, chữ ký, thời hạn và các claim bắt buộc.
4. Ứng dụng lấy định danh bên ngoài bằng cặp `(iss, sub)` đã xác minh.
5. Người dùng xác nhận rõ việc liên kết và ứng dụng kiểm tra danh tính đó chưa bị gắn với tài khoản khác theo policy.
6. Ứng dụng ghi bản ghi liên kết có audit và hỗ trợ gỡ liên kết theo quy trình an toàn.

Token Exchange không tự chứng minh hai danh tính thuộc cùng một người và không tạo bản ghi liên kết tài khoản. Một AS có thể đổi token từ issuer này sang token cho resource khác, nhưng điều đó không có nghĩa ứng dụng được phép hợp nhất tài khoản nội bộ dựa trên token mới.

Không liên kết tài khoản chỉ vì hai token có cùng email hoặc username. Email có thể thay đổi, chưa xác minh, được tái sử dụng hoặc có ngữ nghĩa khác giữa các issuer. Dùng cặp `(iss, sub)` làm khóa danh tính bên ngoài và yêu cầu người dùng chứng minh quyền kiểm soát cả tài khoản hiện tại lẫn danh tính mới. Với thao tác liên kết có rủi ro cao, yêu cầu xác thực lại và thông báo cho người dùng.

## 8. Token Exchange không tự cấp application session

Phiên ứng dụng là trạng thái đăng nhập do RP/backend quản lý, thường dựa trên cookie session hoặc session ID. Nó có vòng đời riêng như idle timeout, absolute timeout, logout và tái xác thực.

Token Exchange trả token cho client hoặc dịch vụ theo policy AS. Nó không tự tạo cookie phiên trình duyệt, không xoay session ID và không cập nhật thời điểm hoạt động của người dùng. Nếu một backend nhận token exchange response, backend có thể lưu token để gọi API đích; điều đó không đồng nghĩa tạo phiên đăng nhập mới cho giao diện người dùng.

Nếu ứng dụng cần tạo phiên, phải dựa trên quy trình xác thực và policy session riêng. Ví dụ, sau khi OIDC client xác minh ID token hợp lệ và ánh xạ subject sang tài khoản nội bộ, ứng dụng có thể tạo local session. Không nên tạo phiên chỉ vì một token exchange request thành công, đặc biệt nếu subject token là token dịch vụ hoặc token không đại diện cho người dùng tương tác.

Tương tự, refresh token grant và Token Exchange đều có thể cấp token mới nhưng không chứng minh người dùng đang hoạt động. Không dùng refresh/exchange nền để đặt lại idle timeout hoặc kéo dài application session ngoài chính sách.

## 9. Các kịch bản sử dụng và ranh giới tin cậy

### API gọi API thay mặt người dùng

```mermaid
sequenceDiagram
    participant U as User
    participant C as Web/Mobile Client
    participant AS as Authorization Server
    participant A as Orders API
    participant B as Shipping API
    U->>C: Đăng nhập OIDC
    C->>AS: Authorization Code + PKCE
    AS-->>C: ID token và access token cho Orders API
    C->>A: Request với access token audience=orders-api
    A->>AS: Token Exchange (subject token, actor context, audience=shipping-api)
    AS->>AS: Kiểm tra grant, actor, scope và resource policy
    AS-->>A: Token mới audience=shipping-api, scope=shipment.create
    A->>B: Gọi API bằng token mới
    B->>B: Xác minh token và policy
    B-->>A: Kết quả tạo vận đơn
    A-->>C: Kết quả nghiệp vụ
```

Trong sơ đồ, OIDC login diễn ra trước; Token Exchange chỉ xảy ra khi Orders API cần token dành cho Shipping API. Shipping API vẫn phải xác minh token mới, audience, scope, thời hạn và actor/subject theo hợp đồng.

### Chuyển token giữa các miền tin cậy

Token Exchange có thể được dùng để chuyển token từ một issuer hoặc định dạng được AS tin cậy sang token nội bộ. AS cần xác minh issuer đầu vào, loại token, audience, chủ thể và policy federation. Không chấp nhận token từ issuer tùy ý hoặc token được gửi qua kênh không tin cậy chỉ vì có thể parse được.

### Workload và dịch vụ nền

Một workload có thể dùng Token Exchange để lấy token cho downstream resource mà không cần mang token người dùng nếu nghiệp vụ không hành động thay mặt người dùng. Nếu tác vụ là máy-máy, client credentials hoặc workload identity có thể phù hợp hơn. Không gắn một subject người dùng giả vào token dịch vụ chỉ để vượt qua kiểm tra API.

### Ràng buộc resource và scope

AS cần giới hạn resource/audience và scope đầu ra. Token mới nên chỉ có quyền cần cho dịch vụ đích. Nếu client yêu cầu scope ngoài grant hoặc actor không được phép đại diện subject, AS phải từ chối. Không dùng Token Exchange như một cơ chế nâng quyền hoặc biến token cho API A thành token quản trị cho API B.

## 10. Bảo mật, lỗi và checklist triển khai

Token Exchange mở thêm một đường phát hành token, vì vậy cần kiểm soát chặt:

- **Xác minh token đầu vào:** kiểm tra chữ ký hoặc introspection, issuer, audience, thời hạn, trạng thái và token type theo hợp đồng.
- **Xác thực client:** xác định đúng client gọi token endpoint; không nhầm client authentication với actor token.
- **Giới hạn subject/actor:** xác định actor có được phép hành động thay mặt subject hay không; không tin actor do request body tự khai.
- **Audience/resource:** phát hành token chỉ cho API đích; không phát token có audience rộng hơn nhu cầu.
- **Scope:** chỉ cấp quyền được grant và policy cho phép; ưu tiên scope tối thiểu.
- **Delegation chain:** giới hạn độ sâu, nguồn gốc và thời hạn của chuỗi actor/delegation; không để một dịch vụ chuyển tiếp quyền vô hạn.
- **Token lifetime:** token trao đổi nên có thời hạn phù hợp với tác vụ; tránh token downstream dài hạn.
- **Replay và rò rỉ:** bảo vệ subject/actor token, không ghi token vào log, URL, trace hoặc telemetry.
- **Audit:** ghi nhận client, subject, actor, resource, scope, kết quả và correlation ID; không lưu nguyên token.
- **Revocation:** xác định cách token đầu ra bị vô hiệu khi grant, subject, actor hoặc phiên liên quan bị thu hồi.

Một số lỗi có thể gặp gồm `invalid_request` khi thiếu tham số bắt buộc hoặc request sai định dạng; `invalid_client` khi client authentication thất bại; `invalid_grant` khi subject/actor token không hợp lệ hoặc không được phép sử dụng; `invalid_scope` khi scope yêu cầu không được phép; và lỗi resource/policy tùy AS. Client cần phân biệt lỗi cấu hình, token hết hạn, policy từ chối và lỗi tạm thời; không retry vô hạn hoặc tự giảm kiểm tra để làm request thành công.

Checklist trước khi triển khai:

1. Xác định rõ use case là đổi token cho downstream resource, không phải login, account linking hay session issuance.
2. AS hỗ trợ RFC 8693 hoặc profile Token Exchange tương ứng; client và resource server hiểu đúng token type.
3. `subject_token` và `subject_token_type` được xác định từ nguồn tin cậy; token đầu vào được xác minh đầy đủ.
4. Nếu có `actor_token`, `actor_token_type` được gửi đúng và actor được policy cho phép.
5. Client authentication tại token endpoint được thực hiện độc lập với actor assertion.
6. `resource`/`audience` và scope đầu ra giới hạn đúng API đích và thao tác cần thiết.
7. Subject, actor, delegation hoặc impersonation được phân biệt rõ; downstream biết danh tính nào là người dùng và danh tính nào là dịch vụ.
8. Không dùng token exchange thành công làm bằng chứng người dùng vừa đăng nhập hoặc vừa tái xác thực.
9. Account linking yêu cầu xác minh riêng cả hai danh tính, dùng `(iss, sub)` và consent rõ ràng; không tự hợp nhất theo email.
10. Application session có vòng đời riêng; token exchange/refresh nền không reset idle timeout.
11. Token đầu ra có lifetime, revocation và sender constraint phù hợp; không ghi token vào log.
12. Có audit và kiểm thử token sai issuer/audience/type, actor không được phép, scope vượt quyền, delegation chain và replay.

Token Exchange là cơ chế chuyển đổi token theo policy của authorization server để một client hoặc dịch vụ nhận token phù hợp với resource tiếp theo. Đăng nhập xác minh người dùng; account linking liên kết danh tính sau khi chứng minh quyền kiểm soát; session issuance tạo trạng thái đăng nhập cục bộ. Khi giữ ranh giới rõ giữa bốn hoạt động này, hệ thống có thể ủy quyền giữa các dịch vụ mà không vô tình biến việc đổi token thành đăng nhập, hợp nhất tài khoản hoặc cấp phiên ngoài ý muốn.
