# Refresh token rotation và token family

**Refresh token rotation** là cơ chế thay refresh token cũ bằng refresh token mới mỗi khi client đổi token để lấy access token mới. Sau khi rotation thành công, refresh token cũ không còn được phép sử dụng. **Token family** là nhóm refresh token được phát sinh nối tiếp từ cùng một lần cấp quyền hoặc cùng một phiên ủy quyền. Authorization Server (AS) theo dõi quan hệ này để phát hiện refresh token cũ bị dùng lại và có thể thu hồi cả nhóm token liên quan.

Rotation giúp giảm tác động khi refresh token bị đánh cắp: kẻ tấn công không thể dùng mãi một refresh token cũ sau khi client đã đổi nó. Nếu AS phát hiện một refresh token đã bị tiêu thụ được gửi lại, đây có thể là dấu hiệu token bị sao chép và phát lại. AS có thể thu hồi token family đang hoạt động, buộc client lấy grant mới hoặc yêu cầu người dùng xác thực lại.

Trong module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**, refresh token duy trì quyền truy cập sau khi access token ngắn hạn hết hạn. Rotation và token family là một phần của quản lý vòng đời token, phiên, consent và thu hồi trong OAuth 2.0/OIDC. Nội dung áp dụng cho web, mobile và dịch vụ nói chung; không phụ thuộc Java, Spring hay Spring Security.

## 1. Vì sao cần refresh token rotation?

Access token thường có thời hạn ngắn để giới hạn thời gian token bị lộ có thể được sử dụng. Khi access token hết hạn, client có thể cần tiếp tục truy cập mà không bắt người dùng đăng nhập lại. Refresh token cho phép client yêu cầu AS cấp access token mới theo grant đã được cấp trước đó.

Refresh token thường có giá trị cao hơn access token vì nó có thể được dùng nhiều lần để xin access token mới. Nếu một refresh token dài hạn bị sao chép, kẻ tấn công có thể duy trì quyền truy cập sau khi access token hiện tại hết hạn. Rotation giảm rủi ro bằng cách biến mỗi refresh token thành một credential chỉ được sử dụng một lần trong chuỗi.

| Cơ chế | Cách hoạt động | Tác động bảo mật |
|---|---|---|
| Refresh token cố định | Client tiếp tục dùng cùng một refresh token cho nhiều lần refresh đến khi hết hạn/thu hồi | Nếu bị sao chép, cả bản sao có thể tiếp tục dùng trong thời gian dài |
| Refresh token rotation | Mỗi lần refresh hợp lệ phát hành refresh token mới và vô hiệu hóa token cũ | Token cũ bị dùng lại có thể bị phát hiện |
| Sender-constrained refresh token | Token gắn với khóa/chứng thư của client, ví dụ DPoP hoặc mTLS theo profile hỗ trợ | Kẻ đánh cắp riêng token khó sử dụng nếu không có khóa ràng buộc |

Rotation và sender constraint có thể bổ trợ nhau. Rotation phát hiện việc dùng lại token đã tiêu thụ; sender constraint giảm khả năng sử dụng token bị đánh cắp riêng lẻ. Không cơ chế nào bảo vệ được hoàn toàn nếu kẻ tấn công chiếm quyền điều khiển cả runtime, kho token và khóa của client.

## 2. Refresh token rotation diễn ra như thế nào?

Giả sử client có refresh token `RT-1` và access token sắp hết hạn. Client gửi `RT-1` đến token endpoint. Nếu token còn hợp lệ, AS thực hiện một giao dịch nguyên tử: đánh dấu `RT-1` đã sử dụng, phát hành access token mới và refresh token kế tiếp `RT-2`. Client lưu `RT-2`, sau đó không dùng lại `RT-1`.

```mermaid
sequenceDiagram
    participant C as OAuth Client
    participant AS as Authorization Server
    C->>AS: Token request với RT-1
    AS->>AS: Xác minh RT-1, grant, client và policy
    AS->>AS: Đánh dấu RT-1 đã tiêu thụ
    AS->>AS: Phát hành RT-2 và access token mới
    AS-->>C: access_token mới + refresh_token RT-2
    C->>C: Lưu RT-2 an toàn, loại RT-1 khỏi trạng thái hiện hành
    Note over C,AS: RT-1 không còn là refresh credential hợp lệ
```

Các thao tác tiêu thụ token cũ và tạo token mới cần được xử lý như một giao dịch nhất quán. Nếu hai request đồng thời cùng dùng `RT-1`, AS phải có cơ chế bảo đảm chỉ một request thắng theo chính sách rotation; request còn lại có thể bị coi là reuse. Client cũng phải ngăn việc refresh đồng thời bằng cùng một token.

### Rotation thay refresh token, không nhất thiết thay access token theo cùng cách

Sau khi refresh thành công, AS thường cấp access token mới cùng refresh token mới. Tuy nhiên, khái niệm rotation ở đây tập trung vào việc thay thế refresh token cũ. Access token có vòng đời, audience, scope và cơ chế thu hồi riêng. Không suy luận rằng mọi access token đã phát hành trước đó lập tức mất hiệu lực khi refresh token được xoay.

## 3. Token family là gì?

Token family là tập các refresh token có quan hệ kế thừa từ một grant/phiên ban đầu. Khi `RT-1` được đổi thành `RT-2`, rồi `RT-2` đổi thành `RT-3`, cả ba thuộc cùng một family:

```text
Grant / authorization session
          |
        RT-1  (consumed)
          |
        RT-2  (consumed)
          |
        RT-3  (active)
```

Trong ví dụ, `RT-3` là refresh token hiện hành. `RT-1` và `RT-2` được giữ lại dưới dạng trạng thái lịch sử/tombstone đủ để phát hiện reuse trong khoảng thời gian cần thiết. AS không nên lưu refresh token thô chỉ để theo dõi lịch sử; có thể lưu hash/token identifier cùng metadata và trạng thái.

Token family thường gắn với một số thuộc tính:

- Chủ thể hoặc grant đã được cấp quyền.
- Client ID và phương thức xác thực client.
- Issuer, tenant hoặc authorization server.
- Resource/audience và tập scope được phép.
- Phiên hoặc lần cấp quyền gốc.
- Thời điểm tạo, thời hạn tuyệt đối, thời hạn không hoạt động và trạng thái thu hồi.
- Refresh token hiện hành và các token predecessor đã tiêu thụ.
- Sender constraint, nếu token được ràng buộc với khóa hoặc chứng thư.

Định nghĩa family cụ thể tùy AS. Điều quan trọng là family có ranh giới rõ: khi phát hiện reuse, AS phải biết chính xác những refresh token nào cần vô hiệu hóa và tránh thu hồi nhầm grant của client hoặc người dùng khác.

## 4. Reuse detection: phát hiện refresh token cũ bị dùng lại

Một refresh token đã được sử dụng thành công trong rotation phải bị vô hiệu hóa. Nếu AS nhận lại token đó sau khi nó đã bị tiêu thụ, AS không thể luôn biết request đến từ client hợp lệ đang retry hay từ kẻ tấn công đang dùng bản sao. Đây là tín hiệu **refresh token reuse**.

Ví dụ:

1. Client hợp lệ đổi `RT-1` thành `RT-2`.
2. Một kẻ tấn công đã sao chép `RT-1` trước đó.
3. Kẻ tấn công gửi `RT-1` đến token endpoint sau khi rotation đã diễn ra.
4. AS nhận ra `RT-1` ở trạng thái đã tiêu thụ.
5. AS coi đây là dấu hiệu compromise và thu hồi refresh token hiện hành trong cùng family, ví dụ `RT-2` hoặc token kế tiếp nếu chuỗi đã tiến xa hơn.
6. Client hợp lệ phải thực hiện lại authorization flow để lấy grant mới.

```mermaid
flowchart TD
    A[Nhận refresh request] --> B[Tìm token và family]
    B --> C{Token có hợp lệ và đang active?}
    C -- Có --> D[Tiêu thụ token cũ và phát hành token kế tiếp]
    D --> E[Trả access token + refresh token mới]
    C -- Không --> F{Token từng được tiêu thụ?}
    F -- Có --> G[Đánh dấu reuse nghi ngờ]
    G --> H[Thu hồi token family theo policy]
    H --> I[Ghi audit và yêu cầu authorization mới]
    F -- Không --> J[Từ chối token; kiểm tra expired/revoked/unknown]
```

### Vì sao thường thu hồi cả family?

Nếu một predecessor đã bị đánh cắp và phát lại, AS không biết bên nào đang nắm bản sao hợp lệ hoặc kẻ tấn công. Token mới nhất có thể đang nằm ở client thật hoặc kẻ tấn công, nên tiếp tục tin token active trong family có thể cho phép một bên duy trì quyền. Thu hồi family là phản ứng thận trọng để chặn chuỗi refresh.

Hệ quả là người dùng/client hợp lệ có thể phải xác thực lại. Đây là đánh đổi bảo mật và trải nghiệm cần được giải thích trong thiết kế. Không nên chỉ từ chối predecessor rồi vẫn giữ family active mà không có phân tích rủi ro, vì token mới có thể đã bị kẻ tấn công lấy được.

## 5. State model cho từng refresh token

AS cần phân biệt rõ trạng thái của một refresh token. Một mô hình khái niệm:

| Trạng thái | Ý nghĩa | Có thể refresh? |
|---|---|---|
| `active` | Token hiện hành, chưa bị dùng hoặc thu hồi, còn hạn | Có, nếu grant/client/policy vẫn hợp lệ |
| `consumed` | Token đã được dùng để phát hành token kế tiếp | Không; dùng lại có thể kích hoạt reuse detection |
| `revoked` | Token bị thu hồi theo thao tác quản trị, logout, consent revoke hoặc reuse | Không |
| `expired` | Token hết hạn theo thời hạn được áp dụng | Không |
| `unknown` | Token không tìm thấy hoặc không thuộc issuer/client/family | Không |

Đây là trạng thái nội bộ minh họa, không phải các giá trị OAuth error chuẩn. Client thường chỉ nhận phản hồi token endpoint như `invalid_grant`; không nên phụ thuộc vào thông tin chi tiết nội bộ mà AS không công bố.

Family cũng có trạng thái tổng thể, ví dụ `active`, `revoked`, `expired` hoặc `compromised`. Khi family bị thu hồi, mọi refresh token trong family phải không thể tiếp tục cấp token mới. AS có thể giữ metadata lịch sử phục vụ audit và reuse detection trong thời hạn phù hợp.

## 6. Lưu trữ và dữ liệu quản lý token family

AS cần lưu trạng thái đủ để thực hiện rotation nguyên tử, phát hiện reuse và thu hồi. Một cấu trúc dữ liệu khái niệm có thể như sau:

| Thuộc tính | Mục đích |
|---|---|
| `token_id` | Định danh nội bộ của refresh token |
| `token_hash` | Hash token để tra cứu mà không lưu giá trị thô |
| `family_id` | Liên kết token với family |
| `parent_token_id` | Token predecessor đã sinh ra token hiện tại |
| `status` | `active`, `consumed`, `revoked` hoặc trạng thái tương đương |
| `issued_at` | Thời điểm phát hành |
| `consumed_at` | Thời điểm token được dùng để refresh |
| `expires_at` | Hạn tuyệt đối của token |
| `client_id` | Client được cấp token |
| `subject_id` | Chủ thể/giao dịch gốc nếu có người dùng |
| `scope` / `resource` | Quyền và API mà grant cho phép |
| `sender_constraint` | Thumbprint khóa/chứng thư nếu có ràng buộc |
| `revoked_at` / `revocation_reason` | Thời điểm và lý do thu hồi |

Không phải AS nào cũng cần lưu mọi trường hoặc dùng đúng tên trên. Đây là mô hình để làm rõ thông tin cần thiết. Giá trị refresh token thô phải được coi là secret; nếu lưu phía server, nên dùng cơ chế hash an toàn hoặc kho bảo vệ tương đương để giảm rủi ro khi database bị đọc trái phép.

### Vì sao cần giữ dấu vết token đã tiêu thụ?

Nếu AS xóa hẳn `RT-1` ngay sau khi rotation, khi token cũ bị gửi lại AS chỉ thấy token không tồn tại và có thể không phân biệt được reuse với một token giả ngẫu nhiên. Giữ token identifier/hash cùng trạng thái `consumed` trong thời gian cần thiết cho phép AS nhận diện predecessor đã bị dùng. Thời gian lưu lịch sử phải cân bằng giữa phát hiện reuse, dung lượng và chính sách lưu dữ liệu.

## 7. Tính nguyên tử và xử lý refresh đồng thời

Một vấn đề phổ biến là nhiều request trong cùng client cùng phát hiện access token sắp hết hạn và cùng gửi refresh request bằng một refresh token. Nếu request A đổi `RT-1` thành `RT-2` trước, request B đến sau có thể bị coi là reuse. AS có thể thu hồi family dù không có kẻ tấn công.

Client cần bảo đảm **single-flight refresh**: tại một thời điểm chỉ một thao tác refresh được phép dùng refresh token hiện hành. Các request khác chờ kết quả và dùng access token mới sau khi refresh hoàn tất.

```mermaid
sequenceDiagram
    participant R1 as API Request A
    participant R2 as API Request B
    participant C as Token Manager
    participant AS as Authorization Server
    R1->>C: Access token sắp hết hạn
    R2->>C: Access token sắp hết hạn
    C->>C: Khóa refresh / single-flight
    C->>AS: Refresh bằng RT-1
    AS-->>C: AT-2 + RT-2
    C->>C: Lưu RT-2 nguyên tử, giải phóng khóa
    C-->>R1: Dùng AT-2
    C-->>R2: Dùng AT-2
```

Với nhiều process hoặc nhiều tab dùng chung refresh token, khóa trong bộ nhớ của một process là chưa đủ. Cần cơ chế điều phối phù hợp: một token broker/BFF trung tâm, distributed lock, giao dịch database hoặc cách chia phiên để mỗi client instance có token riêng. Khóa phải có timeout và xử lý process chết; không để deadlock làm người dùng không thể refresh.

### Tính nguyên tử tại AS

AS phải xử lý việc kiểm tra token, chuyển trạng thái `active` sang `consumed`, tạo successor và cập nhật family trong một giao dịch nhất quán. Nếu hai request cạnh tranh, chỉ một request được phép thành công theo chính sách nghiêm ngặt. Nếu cập nhật trạng thái token cũ thành công nhưng tạo token mới thất bại, AS phải có cách rollback hoặc phục hồi để không làm mất grant một cách khó giải thích.

## 8. Mất response sau khi AS đã rotation

Một tình huống khó xảy ra khi AS đã tiêu thụ `RT-1` và tạo `RT-2`, nhưng response bị mất trên đường truyền. Client chỉ còn `RT-1`; khi retry, AS có thể phát hiện reuse vì token đã bị tiêu thụ. Nếu AS thu hồi family, client hợp lệ sẽ phải xác thực lại.

Client không thể tự suy ra `RT-2` từ `RT-1`. Việc gửi lại refresh token cũ không phải cách khôi phục an toàn. Thiết kế cần cân nhắc:

- Dùng timeout và retry có chủ đích, tránh retry tự động vô hạn.
- Ghi nhận trạng thái refresh đang diễn ra để tránh request trùng.
- Nếu AS hỗ trợ một grace period hoặc cơ chế idempotency theo profile riêng, hiểu rõ điều kiện và giới hạn của nó.
- Nếu không có cơ chế khôi phục được tiêu chuẩn hóa, xử lý `invalid_grant` bằng cách xóa credential cũ và bắt đầu authorization flow mới khi cần.
- Thông báo người dùng rằng phiên cần được xác thực lại; không lặp lại refresh bằng token đã biết là cũ.

### Grace period là một đánh đổi

Một số provider triển khai khoảng thời gian ngắn mà predecessor có thể được retry để giảm lỗi do response bị mất hoặc refresh đồng thời. Đây là hành vi triển khai riêng, không phải bảo đảm chung cho mọi OAuth server. Grace period kéo dài thời gian token cũ còn được chấp nhận và có thể làm giảm khả năng phát hiện replay. Nếu dùng, cần giới hạn rất ngắn, gắn với client/sender constraint, kiểm soát số lần retry và có audit. Client không được tự giả định AS hỗ trợ grace period.

## 9. Phản ứng khi phát hiện reuse

Khi AS phát hiện refresh token ở trạng thái `consumed` được dùng lại, nó cần áp dụng quy trình phản ứng đã định nghĩa. Một quy trình có thể gồm:

1. Xác định token, family, client, subject và resource liên quan.
2. Đánh dấu family là nghi ngờ compromise hoặc revoked theo policy.
3. Thu hồi refresh token active và các successor trong family.
4. Ngăn family phát hành access token mới.
5. Ghi audit event với thời điểm, client, token identifier đã băm và lý do `reuse_detected`.
6. Thông báo cho client qua lỗi giao thức phù hợp, thường không tiết lộ dữ liệu nội bộ nhạy cảm.
7. Yêu cầu client xóa refresh token cũ và bắt đầu authorization flow mới nếu người dùng cần tiếp tục.
8. Nếu rủi ro cao, đánh giá access token đã được phát hành từ family, phiên ứng dụng và hoạt động API trong khoảng thời gian liên quan.

Không ghi refresh token thô vào audit log. Nếu cần liên kết sự kiện, dùng token ID hoặc hash đã bảo vệ. Thông tin về reuse có thể giúp phát hiện compromise nhưng cũng không chứng minh chắc chắn kẻ tấn công đã truy cập tài nguyên; cần điều tra thêm.

## 10. Rotation và thu hồi access token

Thu hồi token family chặn refresh token tiếp tục xin access token mới. Nhưng access token đã phát hành có thể vẫn còn hiệu lực cho đến khi hết hạn nếu resource server chỉ xác minh JWT cục bộ.

| Cơ chế access token | Ảnh hưởng khi family bị thu hồi |
|---|---|
| JWT tự chứa, kiểm tra chữ ký và `exp` cục bộ | Có thể vẫn được chấp nhận đến khi hết hạn, trừ khi API có denylist/version check hoặc cơ chế trạng thái khác |
| Opaque token với introspection | Resource server có thể thấy token không còn active sau khi AS cập nhật trạng thái, tùy cache |
| Token sender-constrained | Token vẫn cần được kiểm tra trạng thái/audience/scope; sender constraint giảm nguy cơ token bị đánh cắp riêng lẻ |

Nếu cần hiệu lực thu hồi nhanh, hệ thống có thể dùng access token lifetime ngắn, introspection, denylist hoặc kiểm tra grant/session version theo mức rủi ro. Cache introspection làm tăng độ trễ nhận biết thu hồi; cần chọn TTL phù hợp. Không tuyên bố “thu hồi refresh token đã vô hiệu hóa ngay tất cả access token” nếu API chưa có cơ chế bảo đảm điều đó.

## 11. Thời hạn và giới hạn token family

Token family nên có giới hạn vòng đời rõ ràng. AS có thể áp dụng:

- **Absolute lifetime:** thời điểm tối đa family hết hiệu lực, kể cả khi refresh liên tục.
- **Idle timeout:** family hết hiệu lực nếu không được sử dụng trong khoảng thời gian quy định.
- **Refresh token expiry:** thời hạn riêng của từng refresh token.
- **Maximum rotation count:** giới hạn số lần successor được tạo nếu policy cần.
- **Grant/consent lifetime:** thời hạn của quyền gốc, có thể ngắn hơn family.
- **Session termination:** family bị thu hồi khi người dùng logout, quản trị viên vô hiệu hóa tài khoản hoặc grant bị thu hồi theo policy.

Không nên cho refresh token tồn tại vô thời hạn chỉ vì client thường xuyên refresh. Rotation không thay thế absolute lifetime hoặc idle timeout. Khi grant gốc hết hạn hoặc consent bị thu hồi, family cần ngừng phát hành token mới.

## 12. Lưu trữ refresh token ở client

Rotation giúp phát hiện reuse nhưng không thay thế việc bảo vệ refresh token tại client.

### Web application có backend/BFF

Backend thường giữ refresh token trong kho server-side được bảo vệ và chỉ trình duyệt giữ cookie phiên của ứng dụng. Cookie nên có `Secure`, `HttpOnly`, `SameSite` phù hợp; backend cần bảo vệ CSRF theo kiến trúc và xoay session ID sau đăng nhập. Không gửi refresh token đến JavaScript hoặc lưu trong local storage nếu có thể tránh.

### SPA chạy trong browser

Browser là môi trường khó giữ secret vì JavaScript có thể bị đọc khi XSS xảy ra. Nếu SPA giữ refresh token, cần đánh giá chặt chẽ chính sách provider, rotation, sender constraint nếu có, thời hạn ngắn, CSP, giảm script bên thứ ba và cơ chế bảo vệ khỏi XSS. Một BFF có thể giảm lượng token nhạy cảm xuất hiện trong browser.

### Ứng dụng mobile/native

Lưu refresh token trong kho bảo mật do hệ điều hành cung cấp, có kiểm soát backup, thiết bị root/jailbreak và khóa thiết bị. Dùng Authorization Code + PKCE cho đăng nhập người dùng. Không nhúng client secret vào binary; public client cần rotation hoặc sender-constrained refresh token theo khả năng AS và khuyến nghị hiện hành.

### Dịch vụ backend

Nếu dịch vụ dùng refresh token thay mặt người dùng, lưu trong secret store/vault và giới hạn quyền đọc. Với M2M thuần túy, Client Credentials thường xin access token mới bằng client authentication; refresh token thường không cần và AS không nên cấp theo grant này.

## 13. Rotation trong hệ thống nhiều tab hoặc nhiều thiết bị

Một người dùng có thể mở nhiều tab hoặc nhiều thiết bị. Không nên mặc định tất cả cùng chia sẻ một refresh token nếu mỗi client instance có thể refresh độc lập. Một số cách thiết kế:

- Mỗi phiên/thiết bị có token family riêng, giúp thu hồi từng thiết bị.
- BFF trung tâm điều phối refresh và cung cấp session cookie cho nhiều tab.
- Browser tab phối hợp qua cơ chế leader/lock an toàn để chỉ một tab refresh tại một thời điểm; không phát tán refresh token qua broadcast channel nếu không cần.
- AS ràng buộc family với client/installation/device context theo profile và policy đã công bố.
- Trang quản lý phiên hiển thị các phiên/thiết bị và cho phép thu hồi riêng hoặc tất cả.

Nếu nhiều thiết bị dùng chung một family, reuse detection có thể thu hồi mọi thiết bị khi một thiết bị dùng token cũ. Đây có thể là chủ đích bảo mật, nhưng trải nghiệm và phạm vi thu hồi cần được cân nhắc. Tách family theo phiên giúp khoanh vùng sự cố tốt hơn.

## 14. Logout, consent revocation và token family

Khi người dùng logout khỏi ứng dụng, client thường xóa phiên cục bộ và gửi yêu cầu thu hồi refresh token nếu có. Khi người dùng thu hồi consent, AS phải ngăn grant đó tiếp tục cấp token theo chính sách. Khi quản trị viên vô hiệu hóa tài khoản hoặc client, AS có thể thu hồi các family liên quan.

Các thao tác này có phạm vi khác nhau:

| Sự kiện | Hành động với token family |
|---|---|
| Logout một phiên/thiết bị | Thu hồi family gắn với phiên đó nếu chính sách logout yêu cầu |
| Logout mọi thiết bị | Thu hồi mọi family của subject trong phạm vi client/issuer được chọn |
| Consent bị thu hồi | Thu hồi family dựa trên grant/consent bị thu hồi |
| Client bị compromise/disable | Thu hồi family của client hoặc ngăn client xin token mới theo phạm vi sự cố |
| Reuse detection | Thu hồi family liên quan vì token predecessor đã bị dùng lại |
| Password/MFA reset | Chính sách có thể yêu cầu thu hồi một số hoặc tất cả family tùy mức rủi ro |

RFC 7009 định nghĩa token revocation endpoint. AS cần xác định refresh token nào được thu hồi và tác động tới grant/family theo triển khai. Client phải xóa token cục bộ sau khi thu hồi hoặc khi nhận lỗi không thể phục hồi. Logout tại OP, logout cục bộ và thu hồi token là các cơ chế khác nhau; cần phối hợp theo kiến trúc.

## 15. Phản hồi lỗi và hành vi của client

Khi refresh token đã bị dùng, hết hạn hoặc thu hồi, token endpoint thường trả `invalid_grant`. Client không nên cố phân biệt reuse với mọi nguyên nhân khác nếu AS không công bố mã lỗi riêng.

Hành vi an toàn thường là:

1. Dừng retry với refresh token hiện tại.
2. Xóa refresh token đã thất bại khỏi kho client nếu nó không còn dùng được.
3. Hủy hoặc đánh dấu phiên cần xác thực lại theo chính sách.
4. Nếu có người dùng tương tác, chuyển sang authorization flow mới; tạo state, nonce và PKCE mới.
5. Nếu dịch vụ nền không có người dùng, ghi nhận lỗi vận hành và thực hiện quy trình cấp quyền lại được quản trị.
6. Không ghi refresh token hoặc token response đầy đủ vào log.

Không tự động tạo một vòng lặp đăng nhập lại vô hạn. Nếu AS từ chối refresh vì client bị disable, scope bị thu hồi hoặc policy thay đổi, việc bắt đầu authorization flow mới cũng có thể thất bại. Client nên trình bày lỗi phù hợp và yêu cầu can thiệp khi cần.

## 16. Ví dụ timeline: rotation bình thường và reuse

### Trường hợp bình thường

| Thời điểm | Sự kiện | Trạng thái token |
|---|---|---|
| T0 | AS cấp `RT-1` | `RT-1=active` |
| T1 | Client refresh bằng `RT-1` | `RT-1=consumed`, `RT-2=active` |
| T2 | Client refresh bằng `RT-2` | `RT-2=consumed`, `RT-3=active` |
| T3 | Client dùng `RT-3` | `RT-3=active` cho đến lần refresh/thu hồi/hết hạn |

### Trường hợp nghi ngờ bị đánh cắp

| Thời điểm | Sự kiện | Hành động AS |
|---|---|---|
| T0 | AS cấp `RT-1` | Tạo family F1 |
| T1 | Client thật đổi `RT-1` thành `RT-2` | Đánh dấu `RT-1=consumed` |
| T2 | Bản sao `RT-1` được gửi lại | Phát hiện reuse |
| T3 | AS xử lý sự cố | Thu hồi family F1, bao gồm `RT-2` đang active |
| T4 | Client thật refresh bằng `RT-2` | Bị từ chối; cần authorization mới |

Đây là hành vi phát hiện compromise theo chính sách rotation nghiêm ngặt. Nếu AS có grace period, hành vi ở T2 có thể khác; client không nên giả định một chính sách cụ thể nếu chưa được provider công bố.

## 17. Các lỗi triển khai thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Cấp refresh token mới nhưng vẫn cho token cũ dùng bình thường | Rotation không phát hiện được replay | Đánh dấu predecessor đã tiêu thụ và kiểm tra reuse |
| Không giữ trạng thái predecessor | Không phân biệt token cũ bị replay với token không tồn tại | Lưu token ID/hash và trạng thái lịch sử đủ lâu |
| Không có token family | Không biết successor nào cần thu hồi khi phát hiện reuse | Liên kết token bằng family ID/parent ID |
| Refresh đồng thời từ nhiều request | Client hợp lệ tự kích hoạt reuse detection | Single-flight, lock hoặc BFF/token broker |
| AS cập nhật token không nguyên tử | Có thể tạo hai successor hoặc mất trạng thái grant | Transaction/compare-and-swap và uniqueness constraints |
| Retry token cũ sau khi response mất | AS có thể coi là replay và thu hồi family | Thiết kế retry rõ; xử lý reauthentication nếu không có recovery contract |
| Grace period quá dài | Token bị đánh cắp có thêm thời gian sử dụng | Chỉ dùng nếu cần, giới hạn ngắn và có sender constraint/audit |
| Chỉ thu hồi predecessor khi reuse | Token successor có thể vẫn nằm trong tay kẻ tấn công | Đánh giá và thu hồi family theo chính sách |
| Cho rằng revoke refresh token làm access token JWT mất hiệu lực ngay | API có thể vẫn chấp nhận access token đến `exp` | TTL ngắn, introspection, denylist hoặc grant-state check |
| Lưu refresh token thô trong database/log | Rò rỉ dữ liệu có thể cho phép xin token mới | Hash/token vault, redaction và quyền tối thiểu |
| Chia sẻ một family cho nhiều thiết bị không kiểm soát | Một thiết bị refresh có thể ảnh hưởng phiên khác | Family riêng theo phiên/thiết bị hoặc broker trung tâm |
| Rotation nhưng không có absolute lifetime | Family có thể kéo dài vô hạn | Đặt absolute lifetime, idle timeout và grant expiry |

## 18. Danh sách kiểm tra triển khai rotation

- AS có phát hành refresh token successor sau mỗi lần refresh thành công không?
- Predecessor có bị đánh dấu consumed và không thể refresh lại không?
- Token family có ID và quan hệ predecessor/successor rõ ràng không?
- Reuse detection có phát hiện token đã tiêu thụ được gửi lại không?
- Chính sách reuse có xác định phạm vi thu hồi family và tác động đến phiên không?
- Việc consume token cũ và tạo successor có nguyên tử, chống race condition không?
- Client có single-flight refresh và điều phối giữa nhiều tab/process không?
- Client có xử lý mất response sau rotation mà không retry vô hạn token cũ không?
- Grace period (nếu có) có ngắn, có lý do và có giới hạn rõ không?
- Refresh token có được lưu an toàn và không xuất hiện trong log/telemetry không?
- Family có absolute lifetime, idle timeout và ràng buộc grant/consent không?
- Logout, consent revoke, client disable và reuse detection có thu hồi đúng family không?
- Resource server có hiểu giới hạn thu hồi access token đã phát hành không?
- Có introspection/denylist/TTL ngắn khi cần thu hồi access token nhanh không?
- Có audit event reuse với token identifier đã bảo vệ không?
- Có kiểm thử rotation bình thường, refresh đồng thời, replay, response loss, logout và thu hồi không?

## 19. Tài liệu chuẩn nên tham khảo

- **OAuth 2.0 – RFC 6749:** refresh token grant và token endpoint.
- **OAuth 2.0 Security Best Current Practice – RFC 9700:** khuyến nghị refresh token rotation hoặc sender-constrained refresh token cho public clients và phát hiện refresh token reuse.
- **OAuth 2.0 Token Revocation – RFC 7009:** thu hồi token tại authorization server.
- **OAuth 2.0 Token Introspection – RFC 7662:** kiểm tra trạng thái token tại resource server.
- **OAuth 2.0 Demonstrating Proof of Possession (DPoP) – RFC 9449:** ràng buộc token với khóa của client bằng proof.
- **OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens – RFC 8705:** xác thực client và ràng buộc access token với chứng thư.

Refresh token rotation tạo một chuỗi token kế tiếp; token family giúp AS theo dõi chuỗi đó và xác định phạm vi thu hồi. Khi predecessor đã bị tiêu thụ xuất hiện lần nữa, AS có thể phát hiện dấu hiệu token bị sao chép và thu hồi family để chặn việc cấp token mới. Để cơ chế hoạt động đúng, AS cần quản lý trạng thái nguyên tử, client phải tránh refresh đồng thời, và hệ thống phải hiểu rõ rằng access token đã phát hành có thể còn hiệu lực đến khi hết hạn nếu resource server không kiểm tra trạng thái thu hồi.
