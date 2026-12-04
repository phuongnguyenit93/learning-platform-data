# TTL tuyệt đối, thời hạn không hoạt động và chính sách provider

Refresh token cho phép client xin access token mới mà không yêu cầu người dùng thực hiện lại toàn bộ luồng đăng nhập. Vì refresh token có thể duy trì quyền truy cập lâu hơn access token, Authorization Server thường áp dụng chính sách vòng đời riêng. Hai giới hạn quan trọng là **TTL tuyệt đối** (absolute lifetime) và **thời hạn không hoạt động** (inactivity lifetime/idle timeout). TTL tuyệt đối giới hạn tổng tuổi thọ của grant hoặc refresh-token family; inactivity lifetime giới hạn khoảng thời gian refresh token không được sử dụng. Một provider có thể áp dụng cả hai, cộng thêm rotation, giới hạn số lần sử dụng, sender constraint và điều kiện thu hồi.

OAuth 2.0 không quy định một thời hạn refresh token thống nhất cho mọi provider. RFC 6749 cho phép Authorization Server cấp refresh token và yêu cầu client bảo vệ, ràng buộc token với client; thời hạn, idle policy, rotation và nhiều điều kiện vận hành phụ thuộc chính sách Authorization Server. Vì vậy, client không được tự suy ra refresh token còn hiệu lực chỉ từ `expires_in` của access token hoặc từ việc token vẫn đang được lưu.

Bài học thuộc module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`. Module tập trung phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect dùng cho xác thực, tìm hiểu authorization code, PKCE, scope, access token và ID token, xác minh token, quản lý phiên, consent, refresh và thu hồi, phòng vệ trước tấn công, áp dụng cho ứng dụng web, mobile và dịch vụ. Nội dung áp dụng ở mức giao thức và kiến trúc bảo mật chung, không phụ thuộc Java, Spring hay framework cụ thể.

## 1. Refresh token và vòng đời access token

Access token thường có thời hạn ngắn và được gửi đến Resource Server để truy cập API. Khi access token hết hạn, client có thể dùng refresh token tại token endpoint để xin access token mới, nếu grant còn hiệu lực và Authorization Server vẫn cho phép.

```mermaid
sequenceDiagram
    participant C as Client
    participant AS as Authorization Server
    participant API as Resource Server
    C->>AS: Authorization Code + PKCE
    AS-->>C: Access token + Refresh token
    C->>API: API request với access token
    API-->>C: Thành công hoặc token hết hạn
    C->>AS: Refresh token grant
    AS->>AS: Kiểm tra TTL, idle, rotation, client và grant
    AS-->>C: Access token mới (+ refresh token mới nếu rotation)
    C->>API: API request với access token mới
```

Refresh token thường được gửi chỉ đến Authorization Server, không gửi đến API. Nó là credential có giá trị cao: người có refresh token có thể xin access token mới trong phạm vi grant cho đến khi token hết hạn, bị thu hồi hoặc không còn thỏa chính sách. Client phải lưu refresh token an toàn, không ghi vào log, URL, analytics hoặc gửi cho Resource Server.

## 2. TTL tuyệt đối (absolute lifetime)

TTL tuyệt đối là giới hạn tuổi thọ tối đa được tính từ một mốc bắt đầu do provider xác định, thường là lúc cấp grant hoặc refresh-token family. Khi chạm giới hạn này, refresh token không còn được chấp nhận, kể cả khi client vừa sử dụng nó gần đây.

Ví dụ minh họa: provider đặt absolute lifetime là 30 ngày tính từ khi người dùng consent và grant được tạo. Người dùng refresh token mỗi ngày, nhưng khi đến ngày thứ 30, client vẫn phải thực hiện lại authorization flow theo chính sách. Việc refresh thành công không kéo dài mốc hết hạn tuyệt đối.

Đặc điểm:

- Giới hạn tổng thời gian một grant/refresh-token family có thể tồn tại.
- Thường không được gia hạn chỉ bằng việc sử dụng token.
- Có thể áp dụng theo grant, session, token family hoặc theo chính sách riêng của provider.
- Có thể buộc người dùng xác thực/consent lại định kỳ, giảm thời gian credential bị đánh cắp có thể duy trì truy cập.
- Có thể khác nhau theo client, loại người dùng, mức rủi ro, thiết bị hoặc loại dữ liệu.

Không nên nhầm absolute lifetime của refresh token với `exp` của access token. Access token có thể hết hạn sau vài phút trong khi refresh token vẫn được phép sử dụng trong nhiều ngày; ngược lại, refresh token có thể hết hạn tuyệt đối ngay cả khi access token vừa được cấp còn hiệu lực.

## 3. Inactivity lifetime (idle timeout)

Inactivity lifetime là khoảng thời gian tối đa refresh token hoặc grant có thể không được sử dụng. Nếu client không refresh trong khoảng idle window, provider có thể từ chối refresh token. Khi refresh thành công, mốc hoạt động gần nhất có thể được cập nhật, làm cho idle window trượt về phía trước. Vì vậy, chính sách này đôi khi được gọi là sliding expiration.

Ví dụ: provider đặt inactivity lifetime là 7 ngày kể từ lần sử dụng refresh token gần nhất. Nếu client refresh thành công vào ngày thứ 6, idle window có thể được tính lại từ lần sử dụng mới. Nếu client không sử dụng refresh token trong 7 ngày, lần refresh tiếp theo có thể thất bại và người dùng phải đăng nhập lại.

Đặc điểm:

- Giới hạn thời gian token/grant được phép không hoạt động.
- Có thể được gia hạn khi refresh token được sử dụng hợp lệ.
- Giúp dọn các grant cũ không còn được client sử dụng.
- Phù hợp để giảm thời gian tồn tại của quyền cấp cho thiết bị hoặc ứng dụng đã ngừng hoạt động.
- Không nhất thiết tương đương với idle timeout của phiên trình duyệt hoặc phiên OP.

Một ứng dụng không nên gửi refresh request định kỳ chỉ để giữ grant sống nếu không có nhu cầu truy cập thực tế. Cách làm đó làm mất ý nghĩa của inactivity timeout, tăng lưu lượng và có thể kéo dài quyền truy cập ngoài mong muốn của người dùng.

## 4. Kết hợp absolute lifetime và inactivity lifetime

Provider có thể áp dụng đồng thời cả hai giới hạn. Khi đó, refresh token còn được chấp nhận khi chưa vượt absolute lifetime, chưa vượt inactivity lifetime và vẫn thỏa các điều kiện khác như grant còn hiệu lực, client hợp lệ, consent còn tồn tại và token chưa bị thu hồi.

Ví dụ:

- Absolute lifetime: 30 ngày từ khi grant được tạo.
- Inactivity lifetime: 7 ngày từ lần refresh thành công gần nhất.
- Rotation: mỗi lần refresh thành công phát hành refresh token mới và vô hiệu hóa token cũ.

| Thời điểm | Hoạt động | Idle window | Absolute deadline | Kết quả |
|---|---|---|---|---|
| Ngày 0 | Grant được tạo | Bắt đầu 7 ngày | Ngày 30 | Refresh token mới được cấp. |
| Ngày 5 | Refresh thành công | Tính lại từ ngày 5 | Vẫn ngày 30 | Token mới được cấp nếu rotation bật. |
| Ngày 11 | Không có refresh từ ngày 5 | Đã vượt 7 ngày | Chưa đến ngày 30 | Provider có thể từ chối vì idle expiry. |
| Ngày 12 | Người dùng đăng nhập lại, grant mới | Bắt đầu lại theo grant mới | Deadline mới | Có token mới theo chính sách mới. |

Trong ví dụ khác, client refresh đều đặn mỗi vài ngày. Idle window luôn được làm mới, nhưng absolute deadline vẫn là ngày 30. Sau ngày 30, refresh token không còn hợp lệ dù hoạt động vừa xảy ra.

Điều kiện khái quát:

```text
refresh_allowed =
    grant_is_active
    AND client_is_valid
    AND token_not_revoked
    AND now < absolute_deadline
    AND now < last_activity + inactivity_window
    AND provider_policy_allows_refresh
```

Đây là mô hình khái niệm. Mốc tính, cách cập nhật last activity và việc áp dụng theo token hay token family do provider xác định.

## 5. Sliding expiration không có nghĩa token sống vô hạn

Một nhầm lẫn thường gặp là cho rằng mỗi lần refresh thành công sẽ đẩy mọi thời hạn về phía trước. Điều đó chỉ đúng với inactivity window nếu provider thiết kế như vậy. Absolute lifetime vẫn có thể giữ nguyên.

| Chính sách | Có thể được gia hạn khi refresh? | Giới hạn còn lại |
|---|---|---|
| Absolute lifetime | Thông thường không | Mốc hết hạn cố định từ thời điểm gốc. |
| Inactivity lifetime | Có thể, nếu provider cập nhật last activity | Không được để khoảng không hoạt động vượt idle window. |
| Access token lifetime | Mỗi lần cấp token mới có `exp` mới | Access token cũ vẫn hết hạn theo `exp` của chính nó. |
| Session lifetime tại OP | Theo chính sách phiên OP | Không tự động đồng nhất với refresh-token lifetime. |
| Session lifetime tại RP | Theo ứng dụng RP | Không tự động được gia hạn hoặc kết thúc cùng refresh token. |

Nếu provider chỉ công bố một giá trị refresh-token lifetime mà không nói rõ là absolute hay inactivity, client và quản trị viên cần tra tài liệu hoặc cấu hình cụ thể. Không tự diễn giải một con số thành cả hai loại giới hạn.

## 6. Chính sách provider có thể khác nhau

OAuth 2.0 không định nghĩa một trường giao thức phổ quát để client đọc đầy đủ absolute lifetime và inactivity lifetime của mọi refresh token. RFC 6749 quy định token endpoint trả `expires_in` cho access token nếu được cấp; trường này không mặc nhiên mô tả thời hạn refresh token. Refresh token có thể opaque, nên client không được tự giải mã chuỗi token để đoán ngày hết hạn.

Provider có thể cung cấp chính sách thông qua:

- Cấu hình tại client registration hoặc application settings.
- Chính sách tenant, tổ chức, user session hoặc risk policy.
- Metadata hoặc tài liệu API riêng của provider.
- Phản hồi token endpoint có extension field riêng, nếu provider công bố.
- Portal quản trị và audit log.
- Token introspection hoặc API quản trị riêng, nếu có hỗ trợ; introspection không đảm bảo trả mọi mốc lifetime.

Các khác biệt thường gặp:

| Khía cạnh | Biến thể provider có thể hỗ trợ |
|---|---|
| Absolute lifetime | Theo grant, refresh token, token family, client, tenant hoặc nhóm người dùng. |
| Inactivity lifetime | Đếm từ lần refresh thành công, lần dùng token hoặc hoạt động được định nghĩa khác. |
| Rotation | Luôn bật, tùy chọn, hoặc chỉ bắt buộc cho public client. |
| Reuse detection | Thu hồi token cũ, cả token family hoặc chỉ ghi nhận sự kiện tùy chính sách. |
| Concurrent refresh | Cho phép grace period ngắn, từ chối refresh đồng thời hoặc áp dụng quy tắc riêng. |
| Revocation | Thu hồi token đơn lẻ, grant, family hoặc tất cả phiên của người dùng. |
| User/session events | Thu hồi khi mật khẩu đổi, tài khoản bị khóa, consent bị rút hoặc risk signal xuất hiện. |

Client cần lưu cấu hình provider theo môi trường và kiểm thử hành vi thực tế. Không dựa vào mặc định của một nhà cung cấp khi tích hợp với nhà cung cấp khác.

## 7. Refresh token rotation và token family

Với rotation, mỗi lần refresh thành công, Authorization Server phát hành refresh token mới và vô hiệu hóa token vừa sử dụng. Client phải thay token cũ bằng token mới một cách nguyên tử để không tiếp tục gửi token đã bị vô hiệu hóa.

Token family là nhóm token kế tiếp nhau được tạo ra từ cùng một grant hoặc phiên cấp quyền. Provider có thể theo dõi quan hệ này để phát hiện việc sử dụng lại một refresh token đã bị thay thế.

Ví dụ:

```text
RT-1 --refresh--> RT-2 --refresh--> RT-3
  |                  |
  +-- revoked        +-- revoked
```

Nếu kẻ tấn công lấy được `RT-1` rồi thử dùng lại sau khi client đã đổi sang `RT-2`, provider có thể nhận diện reuse. Một số provider sẽ thu hồi cả token family vì không thể biết bên nào đang giữ token hợp lệ. Điều này bảo vệ trước replay nhưng có thể khiến client phải đăng nhập lại.

Client phải:

- Lưu refresh token mới trước khi cho các request tiếp theo sử dụng nó.
- Tránh hai luồng refresh đồng thời trên cùng token nếu provider không hỗ trợ concurrency.
- Dùng cơ chế khóa hoặc single-flight trong phạm vi session để gom các yêu cầu refresh.
- Nếu response refresh bị mất do lỗi mạng, không tự ý gửi lại token cũ vô hạn; xử lý theo grace/reuse policy của provider.
- Không ghi token cũ hoặc token mới vào log khi xử lý lỗi rotation.

## 8. Phối hợp TTL với rotation và phát hiện reuse

Absolute lifetime, inactivity lifetime và rotation giải quyết các rủi ro khác nhau:

- Absolute lifetime giới hạn tổng tuổi thọ của quyền được cấp.
- Inactivity lifetime dọn grant không còn được sử dụng.
- Rotation làm giảm giá trị của token đã sử dụng và giúp phát hiện replay.
- Reuse detection giúp nhận biết token cũ xuất hiện sau khi đã được thay thế.
- Revocation cho phép vô hiệu hóa token/grant khi người dùng hoặc quản trị viên yêu cầu, hoặc khi có sự cố.

Không cơ chế nào thay thế hoàn toàn các cơ chế còn lại. Ví dụ, rotation không ngăn token bị dùng ngay trước lần refresh hợp lệ tiếp theo; absolute lifetime không phát hiện token bị sao chép; inactivity lifetime không ngăn kẻ tấn công sử dụng token thường xuyên để duy trì hoạt động.

## 9. Khi refresh thất bại

Khi token endpoint từ chối refresh request, client cần phân biệt lỗi credential/grant với lỗi tạm thời.

| Lỗi hoặc tình huống | Ý nghĩa có thể có | Hành vi phù hợp |
|---|---|---|
| `invalid_grant` | Refresh token hết hạn, bị thu hồi, đã dùng, không khớp client/grant hoặc không còn hợp lệ | Dừng retry bằng token đó; xóa credential cục bộ theo chính sách và yêu cầu authorization mới khi cần. |
| `invalid_client` | Client authentication thất bại hoặc client registration không hợp lệ | Dừng refresh, xử lý lỗi cấu hình/credential; không lặp request vô hạn. |
| `unauthorized_client` | Client không được phép dùng grant hoặc endpoint đó | Kiểm tra registration và chính sách provider. |
| `temporarily_unavailable` hoặc lỗi mạng | Provider hoặc đường truyền tạm thời gặp sự cố | Retry có giới hạn với exponential backoff và jitter; không xóa token chỉ vì lỗi tạm thời. |
| `access_denied` hoặc policy-specific error | Chính sách người dùng/tổ chức từ chối tiếp tục | Dừng refresh và yêu cầu xử lý theo trạng thái người dùng/quản trị viên. |

Không phải mọi provider đều trả cùng error code cho absolute expiry và idle expiry. Client không nên cố phân biệt nguyên nhân chi tiết nếu provider không công bố; về mặt hành vi, refresh token không còn được chấp nhận thì phải thực hiện authorization mới theo chính sách.

## 10. Thiết kế client không phụ thuộc một provider

Một client tích hợp nhiều Authorization Server nên tách các khái niệm chuẩn khỏi phần mở rộng provider:

1. Lưu `access_token`, `refresh_token`, `expires_in`/thời điểm hết hạn access token và metadata client cần thiết.
2. Không giả định có trường `refresh_token_expires_in` hoặc `refresh_token_exp`; chỉ sử dụng nếu provider công bố rõ extension đó.
3. Ghi lại policy absolute/idle/rotation trong cấu hình vận hành đã được xác minh, không suy từ tên token.
4. Xử lý `invalid_grant` theo cùng một quy tắc an toàn ngay cả khi không biết token hết hạn do absolute TTL, idle TTL hay revoke.
5. Không tự gia hạn quyền bằng cách refresh nền liên tục nếu người dùng không sử dụng ứng dụng.
6. Có đường đi rõ ràng để người dùng đăng nhập lại khi grant hết hạn.
7. Kiểm thử token rotation, lỗi mạng giữa lúc refresh, refresh đồng thời và reuse detection với từng provider.
8. Theo dõi thay đổi chính sách provider, vì giới hạn có thể khác giữa môi trường development, staging và production.

### Không suy diễn thời hạn từ JWT

Một số access token là JWT và có claim `exp`. Refresh token thường opaque, nhưng ngay cả khi refresh token có hình thức giống JWT, client không nên coi payload tự giải mã là nguồn quyết định chính sách. Authorization Server mới là bên có thẩm quyền chấp nhận hoặc từ chối refresh token. Client không được kéo dài lifetime bằng cách sửa đồng hồ, tự tạo `exp` hoặc tin claim không được xác minh theo hợp đồng provider.

## 11. Quản lý thời hạn theo loại ứng dụng

| Loại client | Lưu refresh token | Hành vi khi idle/absolute expiry |
|---|---|---|
| Web backend/BFF | Server-side session store hoặc secret store có kiểm soát truy cập | Khi refresh thất bại do grant hết hạn, kết thúc/đánh dấu phiên cần đăng nhập lại; không để browser tự đọc refresh token. |
| SPA chạy trực tiếp trong browser | Hạn chế lưu lâu dài; cân nhắc BFF; áp dụng rotation/sender constraint theo khả năng | Khi token hết hạn, thực hiện authorization flow tương tác; không giữ token vô hạn trong local storage. |
| Mobile native | Kho lưu trữ bảo mật của hệ điều hành; bảo vệ theo mức tin cậy thiết bị | Khi idle/absolute expiry, yêu cầu đăng nhập lại; xóa token khi logout hoặc thiết bị bị unlink. |
| CLI | Kho credential của hệ điều hành hoặc secret store; tránh file cấu hình plaintext | Khi hết hạn, mở lại Device Flow hoặc luồng đăng nhập phù hợp; không yêu cầu người dùng nhập lại secret của workload. |
| Machine-to-machine | Secret manager, HSM/KMS hoặc workload identity; thường không cần refresh token với Client Credentials | Lấy access token mới bằng client authentication; áp dụng rotation/expiry của credential workload. |

Client Credentials Grant theo RFC 6749 không sử dụng refresh token trong token response. Workload thường xác thực lại với Authorization Server để lấy access token mới. Không áp dụng chính sách refresh token của user-delegated grant một cách máy móc cho machine-to-machine.

## 12. Chính sách thu hồi và sự kiện tài khoản

Refresh token có thể mất hiệu lực trước khi chạm TTL nếu grant bị thu hồi hoặc điều kiện bảo mật thay đổi. Tùy provider, các sự kiện có thể kích hoạt thu hồi gồm:

- Người dùng revoke consent hoặc disconnect ứng dụng.
- Quản trị viên thu hồi app/user grant.
- Tài khoản bị khóa, xóa hoặc bị đánh dấu rủi ro.
- Mật khẩu hoặc phương thức xác thực được thay đổi và policy yêu cầu hủy phiên.
- Thiết bị bị mất hoặc bị gỡ khỏi danh sách tin cậy.
- Client registration bị vô hiệu hóa hoặc credential client bị thu hồi.
- Refresh token reuse được phát hiện.
- Provider thay đổi risk policy hoặc yêu cầu xác thực lại.

Không phải provider nào cũng thu hồi mọi refresh token khi mật khẩu thay đổi hoặc khi người dùng logout tại một ứng dụng. Cần đọc chính sách thực tế và không giả định local logout tự động revoke grant ở OP. Khi ứng dụng cung cấp chức năng disconnect, nên gọi revocation endpoint theo RFC 7009 nếu provider hỗ trợ, sau đó xóa token cục bộ và kết thúc phiên RP.

## 13. Bảng quyết định cho quản trị viên

| Câu hỏi chính sách | Lựa chọn cần xác định | Tác động |
|---|---|---|
| Grant tồn tại tối đa bao lâu? | Absolute lifetime theo client/tenant/risk | Buộc authorization lại sau mốc cố định. |
| Grant có thể không hoạt động bao lâu? | Inactivity lifetime | Dọn grant không còn sử dụng. |
| Refresh có cấp token mới không? | Rotation bật/tắt và grace period | Ảnh hưởng xử lý concurrency và token reuse. |
| Dùng lại token cũ thì sao? | Reuse detection và phạm vi revoke | Có thể thu hồi cả token family và buộc đăng nhập lại. |
| Sự kiện nào thu hồi grant? | Logout, revoke consent, account disable, risk event, credential compromise | Xác định mức độ phản ứng và kỳ vọng người dùng. |
| Client lưu token ở đâu? | BFF, secure OS storage, secret manager | Quyết định blast radius khi thiết bị/server bị xâm nhập. |
| Khi hết hạn người dùng thấy gì? | Reauthentication, consent lại hoặc thông báo quản trị | Tránh vòng lặp refresh và lỗi UX không rõ nguyên nhân. |

Chính sách nên dựa trên loại dữ liệu, mức nhạy cảm, thời gian tác vụ, rủi ro thiết bị và khả năng hỗ trợ người dùng. TTL quá dài làm tăng thời gian credential bị đánh cắp có thể duy trì truy cập; TTL quá ngắn có thể gây đăng nhập lại thường xuyên và tạo áp lực cho help desk. Cần cân bằng bảo mật và trải nghiệm bằng dữ liệu vận hành, không chọn một con số mặc định cho mọi ứng dụng.

## 14. Ma trận kiểm thử

| Ca kiểm thử | Kết quả mong đợi |
|---|---|
| Refresh trước absolute deadline và trong idle window | Provider chấp nhận nếu grant, client và token còn hợp lệ. |
| Refresh sau absolute deadline | Bị từ chối; client khởi tạo authorization mới theo chính sách. |
| Refresh sau idle window | Bị từ chối nếu provider áp dụng inactivity expiry. |
| Refresh thường xuyên nhưng đã đến absolute deadline | Vẫn bị từ chối; sliding idle không vượt absolute TTL. |
| Refresh thành công với rotation | Client lưu refresh token mới và ngừng dùng token cũ. |
| Token cũ bị dùng lại sau rotation | Provider thực hiện reuse policy; client xử lý reauthentication nếu family bị revoke. |
| Hai request refresh đồng thời | Không làm mất refresh token mới; client đồng bộ hoặc xử lý grace policy của provider. |
| Response refresh bị mất trên đường truyền | Client không retry mù quáng token cũ; xử lý theo rotation/reuse policy. |
| `invalid_grant` | Dừng dùng refresh token; không retry vô hạn; yêu cầu authorization mới khi cần. |
| Lỗi mạng tạm thời | Retry có giới hạn với backoff/jitter; không xóa token hợp lệ chỉ vì lỗi mạng. |
| Người dùng revoke consent | Grant/token bị xử lý theo provider policy; ứng dụng xóa trạng thái cục bộ phù hợp. |
| Provider không công bố refresh expiry field | Client không tự suy ra từ access token `expires_in` hoặc giải mã opaque token. |
| Client Credentials grant | Không trông đợi refresh token; workload xác thực lại để lấy access token mới. |

## 15. Ghi nhớ

Absolute lifetime giới hạn tổng tuổi thọ của grant/refresh-token family và thường không được gia hạn bằng mỗi lần refresh. Inactivity lifetime giới hạn thời gian không sử dụng; refresh thành công có thể làm mới idle window. Khi provider áp dụng cả hai, token chỉ được chấp nhận nếu chưa vượt cả absolute deadline lẫn idle deadline và vẫn thỏa các điều kiện grant, client, consent, rotation và revocation. Rotation cấp refresh token mới, còn reuse detection có thể thu hồi token family khi token cũ bị dùng lại. OAuth 2.0 không định nghĩa thời hạn refresh token thống nhất hoặc trường expiry phổ quát cho mọi provider; `expires_in` thường mô tả access token. Client cần dùng tài liệu/cấu hình provider, không tự giải mã token để đoán TTL, không refresh nền chỉ để giữ grant sống và phải xử lý `invalid_grant` bằng cách dừng token cũ, rồi yêu cầu authorization mới khi cần. Client Credentials không cấp refresh token theo RFC 6749.

## Tài liệu chuẩn tham khảo

- RFC 6749 — *The OAuth 2.0 Authorization Framework*, mục 1.5 Refresh Token và 6 Refreshing an Access Token.
- RFC 9700 — *Best Current Practice for OAuth 2.0 Security*, bảo vệ refresh token, rotation và sender-constrained token.
- RFC 7009 — *OAuth 2.0 Token Revocation*.
- RFC 7662 — *OAuth 2.0 Token Introspection*.
- RFC 6819 — *OAuth 2.0 Threat Model and Security Considerations*.
