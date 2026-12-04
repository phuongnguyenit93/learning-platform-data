# Authorization server và resource server

> Trong module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`, người học tìm hiểu cách OAuth 2.0 cấp quyền truy cập tài nguyên và cách OpenID Connect bổ sung lớp xác thực danh tính. Hiểu đúng ranh giới giữa **authorization server** và **resource server** giúp thiết kế luồng đăng nhập, cấp token và bảo vệ API nhất quán cho ứng dụng web, mobile lẫn dịch vụ backend. Các khái niệm trong bài có tính nền tảng, áp dụng độc lập với ngôn ngữ lập trình hoặc framework.

## 1. Bốn vai trò trong OAuth 2.0

OAuth 2.0 là framework ủy quyền. Nó cho phép một ứng dụng (client) nhận quyền truy cập giới hạn vào tài nguyên được bảo vệ thay mặt chủ sở hữu tài nguyên, sau khi có sự cho phép phù hợp. Mô hình cốt lõi có bốn vai trò:

| Vai trò | Trách nhiệm | Ví dụ |
| --- | --- | --- |
| **Resource owner** (chủ sở hữu tài nguyên) | Có quyền cho phép truy cập tài nguyên. | Người dùng sở hữu hồ sơ hoặc đơn hàng; đôi khi là một tổ chức. |
| **Client** (ứng dụng khách) | Yêu cầu quyền truy cập và dùng token để gọi API. | Ứng dụng web, ứng dụng mobile hoặc dịch vụ gọi API thay mặt một hệ thống khác. |
| **Authorization server (AS)** | Xác lập việc cấp quyền và phát hành token cho client. | Dịch vụ quản lý cấp quyền, consent và token. |
| **Resource server (RS)** | Lưu trữ hoặc cung cấp tài nguyên được bảo vệ, kiểm tra token trước khi trả dữ liệu. | API đơn hàng, API hồ sơ hoặc dịch vụ lưu trữ tệp. |

Hai vai trò cần tập trung trong bài là AS và RS. AS quản lý việc cấp quyền và phát hành bằng chứng quyền truy cập. RS bảo vệ tài nguyên và quyết định có chấp nhận yêu cầu cụ thể hay không dựa trên token cùng chính sách của tài nguyên.

AS và RS là **vai trò logic**, không bắt buộc là hai máy chủ hay hai sản phẩm riêng biệt. Một hệ thống nhỏ có thể triển khai cả hai trong cùng một ứng dụng. Trong kiến trúc lớn, chúng thường được tách thành các dịch vụ độc lập để quản lý vòng đời token, mở rộng và giới hạn phạm vi ảnh hưởng khi có sự cố.

## 2. Authorization server: nơi xác lập và cấp quyền

Authorization server chịu trách nhiệm xác minh yêu cầu cấp quyền và phát hành token cho client. Các nhiệm vụ thường gặp gồm:

- **Nhận diện client:** quản lý thông tin đăng ký, loại client và các redirect URI được phép. Client bí mật có thể xác thực với AS bằng thông tin xác thực phù hợp; client công khai như ứng dụng mobile hoặc ứng dụng chạy trong trình duyệt không thể giữ một bí mật lâu dài một cách đáng tin cậy.
- **Xử lý yêu cầu ủy quyền:** kiểm tra client, redirect URI, loại grant, scope được yêu cầu và các điều kiện của chính sách.
- **Xác thực resource owner khi cần:** AS có thể yêu cầu người dùng đăng nhập để xác định ai đang cấp quyền. OAuth 2.0 không chuẩn hóa giao diện đăng nhập hay một giao thức xác thực danh tính người dùng hoàn chỉnh; cách xác thực phụ thuộc vào hệ thống triển khai.
- **Thu thập consent và áp dụng chính sách:** xác định người dùng hoặc tổ chức có cho phép client yêu cầu các quyền đó hay không. Một số quyền có thể được cấp theo chính sách quản trị thay vì hiển thị màn hình consent ở mỗi lần.
- **Phát hành và quản lý token:** tạo authorization code, access token và, khi được hỗ trợ, refresh token. AS cũng có thể cung cấp endpoint refresh, revocation, introspection và metadata công khai.
- **Quản lý khóa và cấu hình tin cậy:** công bố khóa xác minh khi dùng token dạng JWT, duy trì issuer ổn định và cho phép các bên tìm endpoint theo cơ chế discovery phù hợp.

AS quyết định token nào được phát hành, cho client nào, với phạm vi quyền và đối tượng nhận nào. Tuy nhiên, việc phát hành token không có nghĩa mọi yêu cầu API về sau đều được chấp nhận. RS vẫn phải kiểm tra token và áp dụng chính sách trên tài nguyên mà nó quản lý.

### Scope thể hiện quyền được yêu cầu

`scope` là tập quyền mà client yêu cầu hoặc được cấp, thường biểu diễn dưới dạng các chuỗi như `orders.read` hay `profile.write`. AS kiểm tra scope theo đăng ký client, consent và chính sách. Scope trong token thể hiện phạm vi quyền mà token đại diện; nó không tự động thay thế các quy tắc phân quyền chi tiết của từng API.

Ví dụ, `orders.read` có thể cho phép đọc đơn hàng nói chung. RS vẫn cần kiểm tra người gọi có được xem **đơn hàng cụ thể** hay không, đơn hàng có thuộc đúng người dùng hoặc tenant hay không và trạng thái nghiệp vụ có cho phép thao tác hay không.

## 3. Resource server: nơi bảo vệ tài nguyên

Resource server là API hoặc dịch vụ cung cấp dữ liệu và thao tác cần được bảo vệ. Khi client gọi API, RS nhận access token, xác minh token và quyết định có cho phép yêu cầu hay không. Trách nhiệm chính gồm:

1. **Chỉ chấp nhận token từ nguồn tin cậy:** xác định issuer được phép, loại token được chấp nhận và audience dành cho API.
2. **Xác minh token:** kiểm tra chữ ký hoặc trạng thái token, thời hạn và các điều kiện bắt buộc khác. Việc chỉ giải mã phần payload của JWT không chứng minh token hợp lệ.
3. **Đọc quyền được cấp:** kiểm tra scope hoặc claim tương ứng với thao tác API.
4. **Áp dụng phân quyền theo tài nguyên:** kiểm tra chủ sở hữu, tenant, vai trò, quan hệ giữa người gọi và đối tượng, cùng các quy tắc nghiệp vụ.
5. **Bảo vệ dữ liệu và ghi nhận sự kiện:** chỉ trả phần dữ liệu được phép, tránh ghi token vào log và tạo log kiểm toán đủ để điều tra truy cập bất thường.

Client thường gửi access token trong HTTP header:

```http
GET /v1/orders/ord-2048 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
```

Với bearer token, bên giữ token có thể sử dụng token. Vì vậy, RS phải yêu cầu kết nối TLS, token cần được bảo vệ khi lưu trữ và truyền tải, và client không nên đặt token trong URL vì URL có thể xuất hiện trong lịch sử trình duyệt, log máy chủ hoặc header referrer.

### RS xác minh access token như thế nào?

Có hai cách triển khai phổ biến, tùy định dạng token và yêu cầu vận hành:

- **JWT access token:** RS xác minh chữ ký bằng khóa công khai đáng tin cậy do issuer công bố, sau đó kiểm tra các claim như `iss` (issuer), `aud` (audience), `exp` (thời điểm hết hạn) và `nbf` (thời điểm bắt đầu có hiệu lực, nếu có). RS tiếp tục kiểm tra scope hoặc claim quyền theo hợp đồng token của issuer. RS phải giới hạn thuật toán chữ ký được phép, xử lý luân chuyển khóa an toàn và không tin claim trước khi xác minh chữ ký.
- **Opaque access token:** token không chứa các claim mà RS có thể tự xác minh. RS có thể gọi endpoint introspection của AS qua kênh được bảo vệ để hỏi token còn hiệu lực hay không và nhận các thông tin cần thiết như client, subject, audience hoặc scope. Cách này tạo thêm phụ thuộc vào AS và cần cân nhắc độ trễ, khả năng sẵn sàng cũng như cache.

Không phải access token nào cũng là JWT. RS cần tuân theo hợp đồng token của issuer thay vì giả định một định dạng duy nhất.

### Phân biệt xác thực token và phân quyền yêu cầu

Xác minh token trả lời câu hỏi: **token có hợp lệ và được phát hành cho API này không?** Phân quyền trả lời câu hỏi: **chủ thể mang token có được thực hiện hành động này trên tài nguyên này không?** Đây là hai bước liên quan nhưng khác nhau.

- Trả `401 Unauthorized` khi thiếu token, token sai chữ ký, hết hạn, không dành cho API hoặc không đáp ứng điều kiện xác thực.
- Trả `403 Forbidden` khi token hợp lệ nhưng thiếu scope hoặc chủ thể không có quyền trên tài nguyên cụ thể.

Tên trạng thái HTTP có thể gây nhầm lẫn: `401` biểu thị yêu cầu chưa được xác thực hợp lệ, còn `403` biểu thị danh tính hoặc thông tin xác thực đã được chấp nhận nhưng quyền truy cập bị từ chối.

## 4. Ranh giới giữa AS và RS trong một luồng Authorization Code + PKCE

Luồng Authorization Code thường được dùng cho ứng dụng web và mobile. PKCE bổ sung bước ràng buộc authorization code với client đã khởi tạo yêu cầu, giúp giảm nguy cơ kẻ tấn công chặn được code rồi đổi code lấy token. Luồng tổng quát:

```mermaid
sequenceDiagram
    autonumber
    actor U as Resource owner
    participant C as Client
    participant AS as Authorization server
    participant RS as Resource server
    C->>AS: Yêu cầu authorize (scope, state, code_challenge)
    AS->>U: Xác thực và xin consent khi cần
    U-->>AS: Hoàn tất xác thực / cấp quyền
    AS-->>C: Trả authorization code qua redirect URI
    C->>AS: Đổi code + code_verifier tại token endpoint
    AS-->>C: Access token (và token khác nếu có)
    C->>RS: Gọi API với access token
    RS->>RS: Xác minh token và kiểm tra quyền trên tài nguyên
    RS-->>C: Trả dữ liệu hoặc từ chối yêu cầu
```

Trong luồng này, mỗi bên có một ranh giới rõ ràng:

- **Client** khởi tạo yêu cầu, giữ `code_verifier`, nhận token và gửi access token khi gọi API. Client không tự quyết định token có quyền gì.
- **AS** xác minh yêu cầu authorize, xử lý đăng nhập/consent theo chính sách, phát hành authorization code và chỉ đổi code thành token khi các điều kiện hợp lệ được đáp ứng. AS kiểm tra `code_verifier` tương ứng với `code_challenge` đã nhận trước đó.
- **RS** nhận access token và tự bảo vệ API. RS không cần biết giao diện đăng nhập hay quy trình consent của client; nó cần biết issuer nào được tin cậy, token dành cho API nào và quyền nào được phép.

`state` giúp client liên kết phản hồi authorize với yêu cầu đã khởi tạo và phòng vệ trước một số dạng CSRF. Trong OpenID Connect, `nonce` được dùng để liên kết ID Token với yêu cầu xác thực và giảm nguy cơ phát lại. Hai giá trị có mục đích khác nhau; chúng không thay thế PKCE.

RS có thể xác minh JWT access token tại chỗ hoặc hỏi AS qua introspection nếu dùng opaque token. Việc introspection là trao đổi giữa RS và AS; client không cần nhận hay xử lý phản hồi introspection.

## 5. OAuth 2.0 và OpenID Connect: access token khác ID token

OAuth 2.0 tập trung vào ủy quyền truy cập tài nguyên. OpenID Connect (OIDC) xây dựng trên OAuth 2.0 để chuẩn hóa thêm cách client xác thực người dùng và nhận thông tin danh tính. Một OpenID Provider (OP) triển khai OIDC đồng thời đảm nhiệm vai trò authorization server trong các luồng này.

| Đặc điểm | Access token | ID token |
| --- | --- | --- |
| Mục đích | Cho phép client gọi resource server trong phạm vi được cấp. | Cung cấp thông tin xác thực người dùng cho client theo OIDC. |
| Bên sử dụng chính | Resource server. | Client / relying party. |
| Audience | API hoặc resource server được chỉ định. | Client có `client_id` tương ứng. |
| Nội dung thường gặp | Scope và thông tin cần thiết để RS quyết định quyền; định dạng có thể là JWT hoặc opaque. | Các claim danh tính như `iss`, `sub`, `aud`, `exp` và các claim khác theo yêu cầu OIDC. ID Token thường là JWT. |
| Cách dùng | Gửi kèm yêu cầu đến API, thường qua `Authorization: Bearer`. | Client xác minh và dùng để thiết lập phiên đăng nhập theo quy tắc OIDC. |

Trong yêu cầu OIDC, client đưa scope `openid` vào yêu cầu authorize. Sau khi luồng hoàn tất, token response có thể chứa ID Token cùng access token. Client xác minh ID Token theo quy tắc OIDC, bao gồm chữ ký, issuer, audience, thời hạn và `nonce` khi đã gửi nonce. Sau đó client có thể tạo phiên ứng dụng theo chính sách của mình.

**Không gửi ID Token đến API thay cho access token.** ID Token được phát hành cho client để chứng minh kết quả xác thực; audience của nó là client. RS phải yêu cầu access token dành cho chính resource server đó. Ngược lại, client cũng không nên xem access token là bằng chứng đăng nhập người dùng trừ khi có một giao thức và hợp đồng riêng quy định rõ cách diễn giải.

## 6. Ví dụ: ứng dụng xem đơn hàng

Giả sử người dùng đăng nhập vào ứng dụng mua sắm trên điện thoại. Ứng dụng là client, dịch vụ danh tính là AS/OP và API đơn hàng là RS.

1. Ứng dụng chuyển người dùng đến AS với scope `openid orders.read` và sử dụng Authorization Code + PKCE.
2. AS xác thực người dùng, xử lý consent và trả authorization code. Ứng dụng đổi code kèm `code_verifier` để nhận access token và ID Token.
3. Ứng dụng xác minh ID Token để hoàn tất đăng nhập, sau đó gửi access token đến API đơn hàng.
4. API đơn hàng xác minh access token được phát hành bởi issuer tin cậy, có audience dành cho API và chưa hết hạn. API kiểm tra scope `orders.read`.
5. Trước khi trả đơn hàng `ord-2048`, API còn kiểm tra đơn hàng có thuộc người dùng hoặc tenant được phép truy cập hay không.

Nếu access token hợp lệ nhưng không có `orders.read`, API từ chối vì thiếu quyền. Nếu scope hợp lệ nhưng đơn hàng thuộc người khác, API vẫn từ chối theo chính sách tài nguyên. Việc AS đã cấp scope không buộc RS bỏ qua kiểm tra quyền sở hữu dữ liệu.

## 7. Những lỗi ranh giới thường gặp

- **RS chấp nhận token từ bất kỳ issuer nào:** kẻ tấn công có thể đưa token hợp lệ nhưng do một hệ thống khác phát hành. Cấu hình trước issuer được tin cậy và kiểm tra `iss`.
- **RS bỏ qua audience:** token dành cho API khác có thể bị dùng nhầm tại API hiện tại. Luôn kiểm tra `aud` đúng với resource server.
- **Dùng ID Token để gọi API:** ID Token có audience và mục đích khác access token. API cần xác minh access token theo hợp đồng của mình.
- **Chỉ giải mã JWT rồi tin claim:** payload có thể đọc được nhưng chưa được chứng minh là do issuer tin cậy phát hành. Phải xác minh chữ ký và các claim bắt buộc.
- **Chỉ kiểm tra scope:** scope thường mô tả quyền ở mức chức năng. RS vẫn cần kiểm tra quyền trên từng bản ghi, tenant và thao tác nghiệp vụ.
- **Cấp scope quá rộng hoặc token sống quá lâu:** nếu token bị lộ, thiệt hại có thể lớn hơn. Cấp quyền tối thiểu, đặt thời hạn phù hợp và bảo vệ refresh token.
- **Cho rằng thu hồi token có hiệu lực tức thì ở mọi nơi:** RS xác minh JWT hoàn toàn tại chỗ có thể tiếp tục chấp nhận token đến khi token hết hạn nếu không có cơ chế kiểm tra thu hồi bổ sung. Có thể giảm khoảng thời gian rủi ro bằng access token thời hạn ngắn, introspection hoặc cơ chế thu hồi phù hợp.
- **Bỏ qua PKCE hoặc kiểm tra redirect URI lỏng lẻo:** authorization code có thể bị đánh cắp hoặc chuyển hướng sai nơi. Dùng PKCE cho client công khai và áp dụng kiểm tra redirect URI nghiêm ngặt.

## 8. Cách kiểm tra thiết kế

Khi rà soát một kiến trúc OAuth 2.0/OIDC, hãy lần lượt trả lời:

1. Thành phần nào đóng vai trò AS/OP, thành phần nào là RS và client nào đang yêu cầu quyền?
2. AS phát hành token cho client nào, với scope nào và audience nào?
3. RS xác minh issuer, audience, chữ ký hoặc trạng thái token và thời hạn bằng cách nào?
4. RS kiểm tra quyền trên từng tài nguyên và từng thao tác ở đâu?
5. Client phân biệt access token với ID Token ra sao, và token được bảo vệ thế nào khi lưu trữ, truyền tải, refresh hoặc thu hồi?
6. Khi AS không sẵn sàng hoặc khóa ký được luân chuyển, RS xử lý xác minh token và lỗi truy cập như thế nào?

Ranh giới vận hành tốt giúp mỗi thành phần có trách nhiệm rõ ràng: AS cấp và quản lý bằng chứng ủy quyền; client sử dụng token theo mục đích; RS xác minh bằng chứng đó rồi thực thi chính sách trên tài nguyên của mình. Khi bổ sung OIDC, client có thêm cơ chế chuẩn hóa để xác thực người dùng, còn access token vẫn là thông tin dùng để truy cập API.
