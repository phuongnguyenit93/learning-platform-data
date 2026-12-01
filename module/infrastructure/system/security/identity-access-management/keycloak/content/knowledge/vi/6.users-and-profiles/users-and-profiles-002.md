# Username, email, subject và mã định danh bất biến

Một người dùng có thể đổi tên đăng nhập, đổi email hoặc sử dụng thêm một nhà cung cấp danh tính. Nếu ứng dụng lấy email làm khóa sở hữu dữ liệu, những thay đổi bình thường đó có thể khiến người dùng mất hồ sơ, nhận nhầm dữ liệu của người khác hoặc được gộp tài khoản ngoài ý muốn.

Bài học thuộc chương **Người dùng và hồ sơ**, phân biệt dữ liệu dùng để nhập và hiển thị với định danh dùng để liên kết lâu dài. Ví dụ tập trung vào Keycloak và OIDC nhưng các nguyên tắc quản lý danh tính áp dụng cho ứng dụng ở mọi nền tảng.

## 1. Kết quả cần đạt

Sau bài học, người học có thể:

- Phân biệt username, email, user ID nội bộ và claim `sub`.
- Dùng cặp `(issuer, subject)` trong đúng ngữ cảnh OIDC để liên kết tài khoản ứng dụng.
- Giải thích vì sao email đã xác minh vẫn không phải định danh bất biến.
- Phân biệt ổn định trong vòng đời tài khoản với việc xóa rồi tạo lại hoặc di chuyển hệ thống.
- Thiết kế quan hệ giữa user của ứng dụng và nhiều danh tính bên ngoài.
- Nhận diện tác động của pairwise subject, broker và nhiều realm.
- Kiểm chứng rằng đổi hồ sơ không làm đổi chủ sở hữu dữ liệu nghiệp vụ.

## 2. Một người, nhiều loại giá trị

Giả sử Lan có hồ sơ:

```text
Username: lan.nguyen
Email: lan.nguyen@example.test
Tên hiển thị: Nguyễn Lan
Keycloak user ID: user-id-minh-hoa-01
OIDC issuer: https://sso.example.com/realms/acme
OIDC subject: subject-minh-hoa-01
```

Các giá trị không được viết giống nhau trong ví dụ để nhấn mạnh chúng có vai trò riêng. Trên một cấu hình cụ thể, user ID và `sub` có thể trùng nhau, nhưng ứng dụng không nên biến sự trùng hợp hoặc cấu hình mặc định thành giả định cho mọi token và mọi provider.

| Giá trị | Dùng để làm gì? | Có nên làm khóa liên kết lâu dài cho mọi trường hợp? |
|---|---|---|
| Username | Nhập khi đăng nhập, tìm kiếm hoặc hiển thị theo chính sách | Không mặc định |
| Email | Liên lạc, phục hồi hoặc đăng nhập khi được cho phép | Không |
| Tên hiển thị | Trình bày giao diện | Không |
| User ID Keycloak | Nhận diện tài nguyên user trong ngữ cảnh quản trị | Có giá trị trong phạm vi tài khoản và hệ thống quản lý nó |
| OIDC `sub` | Định danh chủ thể do issuer công bố cho client | Phải gắn với issuer và hợp đồng subject |
| ID user của ứng dụng | Khóa dữ liệu nghiệp vụ do ứng dụng sở hữu | Thường dùng để giữ quan hệ dữ liệu nội bộ ổn định |

Đặt câu hỏi “giá trị này bất biến trong phạm vi nào?” trước khi gọi nó là ID bất biến.

## 3. Username là tên tài khoản theo chính sách realm

Username thường được dùng trong nhập liệu, tìm kiếm và hiển thị. Những điều được phép thay đổi phụ thuộc cấu hình realm, user profile, nguồn user và phương thức quản trị.

Keycloak có các thiết lập liên quan như đăng nhập bằng email, dùng email làm username hoặc cho phép sửa username. Các thiết lập này ảnh hưởng hành vi hồ sơ và đăng nhập; không được hiểu là mọi realm có cùng quy tắc. [Cấu hình người dùng và hồ sơ Keycloak](https://www.keycloak.org/docs/latest/server_admin/).

### 3.1. Cho phép đăng nhập bằng email không biến email thành ID bất biến

Một màn hình có thể ghi “Username or email”. Điều đó mô tả những giá trị được chấp nhận để tìm tài khoản khi đăng nhập, không mô tả khóa mà ứng dụng nên dùng để lưu tiến độ học.

Tương tự, bật “Email as username” làm hai trường gắn với nhau theo quy tắc của realm. Nó không khiến địa chỉ email tồn tại mãi hoặc không bao giờ được chuyển cho người khác.

### 3.2. Khả năng sửa không chỉ là một công tắc giao diện

Một user từ nguồn liên kết có thể chịu chính sách chỉ đọc hoặc đồng bộ từ nguồn ngoài. Cần xác định hệ thống nào có thẩm quyền với username và thay đổi có bị ghi đè ở lần đồng bộ sau không.

Việc người dùng không thấy nút sửa username cũng không chứng minh giá trị không bao giờ đổi: quản trị viên, nguồn liên kết hoặc quá trình di chuyển có thể tác động theo quyền và cấu hình.

Nếu nghiệp vụ yêu cầu một mã không đổi, hãy quy định mã và vòng đời của nó rõ ràng thay vì dựa vào việc hiện tại giao diện đang khóa trường username.

## 4. Email là thông tin liên lạc có vòng đời

Một địa chỉ email có thể:

- Được người dùng thay đổi sau khi chuyển việc hoặc đổi nhu cầu liên lạc.
- Bị tổ chức thu hồi và cấp lại cho nhân viên khác.
- Được nhiều người dùng chung theo mô hình hộp thư chức năng.
- Xuất hiện ở nhiều realm hoặc nhiều nhà cung cấp.
- Được cập nhật ở nguồn danh tính bên ngoài rồi đồng bộ về.

Ngay cả khi một realm đang bắt email duy nhất, đó là ràng buộc tại phạm vi và thời điểm của realm, không phải bảo đảm toàn cầu rằng chuỗi đó luôn thuộc một con người.

### 4.1. `email_verified` chứng minh điều gì?

Một email đã được xác minh có thể cho biết quy trình xác nhận quyền truy cập địa chỉ đã được đáp ứng theo chính sách của nguồn phát hành. Nó không chứng minh:

```text
Địa chỉ này sẽ không bao giờ đổi.
Địa chỉ này không bao giờ được tái sử dụng.
Mọi tài khoản ở mọi provider có cùng email là cùng một người.
Người đó có quyền truy cập một tenant bất kỳ.
```

Nguồn phát hành và chính sách tin email vẫn quan trọng. Không dùng một giá trị `email_verified=true` để bỏ qua toàn bộ quy trình liên kết tài khoản có rủi ro.

### 4.2. Đổi email là thay đổi hồ sơ nhạy cảm

Email có thể liên quan đến khôi phục tài khoản và nhận hành động bảo mật. Việc đổi email cần quy trình phù hợp, chẳng hạn xác thực lại và xác minh địa chỉ mới theo chính sách.

Keycloak có hành trình cập nhật email với các yêu cầu cấu hình tương ứng; cách thực hiện phụ thuộc phiên bản và chính sách realm. [Cập nhật email trong Keycloak](https://www.keycloak.org/docs/latest/server_admin/).

Dù quy trình đổi email có mạnh đến đâu, ứng dụng vẫn nên giữ nguyên quan hệ dữ liệu của tài khoản nếu danh tính ổn định đã xác minh không đổi.

## 5. OIDC subject và issuer

Trong OIDC, `sub` là Subject Identifier. Đặc tả yêu cầu nó duy nhất cục bộ và không được gán lại trong phạm vi issuer theo hợp đồng chủ thể được công bố. Cặp `iss` và `sub` là cơ sở ổn định mà client dựa vào để nhận diện người dùng; các claim như email hoặc preferred username không có cùng bảo đảm. [OIDC Core: độ ổn định và tính duy nhất của claim](https://openid.net/specs/openid-connect-core-1_0.html#ClaimStability).

### 5.1. Vì sao cần cả issuer?

Hai realm có thể trả cùng chuỗi subject minh họa:

```text
(https://sso.example.com/realms/acme, subject-123)
(https://sso.example.com/realms/partners, subject-123)
```

Đây là hai khóa danh tính khác nhau. Nếu ứng dụng chỉ lưu `subject-123`, nó có thể gộp nhầm người từ hai phạm vi.

Hai hostname khác nhau cũng không tự được coi là cùng issuer chỉ vì trỏ về cùng máy chủ. Thay issuer là một thay đổi hợp đồng cần xử lý trong kế hoạch di chuyển.

### 5.2. Claim chỉ được tin sau khi xác minh giao thức

Không đọc JSON từ một JWT bất kỳ rồi dùng `iss` và `sub` để đăng nhập. Trước khi tạo principal, phải kiểm tra phản hồi hoặc token theo đúng mục đích: nguồn được tin, chữ ký, audience, thời gian và các ràng buộc của luồng tương ứng.

Cặp định danh có ý nghĩa khi được lấy từ kết quả xác thực hợp lệ, không phải vì một request tự khai hai chuỗi đó.

Ví dụ khái niệm:

```text
principal = xác_minh_kết_quả_OIDC(phản_hồi, cấu_hình_client_tin_cậy)
identity_key = (principal.issuer, principal.subject)
app_user = tra_liên_kết(identity_key)
```

Không thay `principal` đã xác minh bằng các header do client tự gửi như `X-User-Email` hoặc `X-User-Id`, trừ khi hệ thống có hợp đồng xác thực riêng giữa các thành phần và thực thi đầy đủ hợp đồng đó.

### 5.3. Xử lý như chuỗi không có cấu trúc để ứng dụng suy diễn

Đừng giả định `sub` luôn là UUID hoặc luôn chứa mã nhân viên. Không tách chuỗi theo dấu `-` để suy ra tenant, loại user hay quyền.

Không tự chuyển `sub` thành chữ thường hoặc cắt ngắn để vừa một cột dữ liệu đã thiết kế sai. Chuỗi subject và issuer cần được so sánh theo quy tắc giao thức, không theo thói quen tìm kiếm tên người dùng.

Nếu đang tích hợp một provider khác hoặc thay mapper, hình thức subject có thể khác. Chọn kiểu dữ liệu lưu đủ phạm vi được hỗ trợ thay vì ép mọi ID ngoài vào một cột UUID.

## 6. User ID trong Keycloak không đồng nghĩa mọi claim `sub`

Admin Console và Admin REST API dùng ID nội bộ để chỉ đúng tài nguyên user. Ví dụ đường quản trị có `{user-id}`; tham số đó không phải username và cũng không mặc định là một subject tùy biến mà client đang nhìn thấy.

Trong nhiều cấu hình thông thường, token có thể sử dụng định danh gắn với user Keycloak. Nhưng hợp đồng thật còn phụ thuộc loại token, client scope và protocol mapper. Vì vậy:

- Ứng dụng tiêu thụ OIDC nên theo hợp đồng OIDC đã cấu hình.
- Công cụ quản trị user nên dùng ID từ tài nguyên quản trị được xác nhận.
- Không lấy một `sub` bất kỳ để gọi API quản trị user rồi coi nó luôn là user ID nội bộ.
- Nếu cần ánh xạ phục vụ vận hành, thiết kế một quan hệ có nguồn và quyền truy cập rõ.

### 6.1. Pairwise subject

OIDC có mô hình pairwise subject nhằm hạn chế khả năng liên kết người dùng tùy tiện giữa các client hoặc nhóm client theo sector. Vì vậy, cùng một user có thể được các client nhìn thấy bằng những subject khác nhau theo cấu hình.

Keycloak cung cấp mapper pairwise subject có cấu hình sector và salt liên quan. Thay đổi các tham số tham gia tính subject có thể làm thay đổi định danh mà client nhận, nên cần được quản lý như thay đổi tích hợp. [Mapper pairwise subject của Keycloak](https://www.keycloak.org/admin-api/protocol-mappers).

Ví dụ khái niệm:

```text
Cùng user Keycloak
    → client A / sector A: sub-A
    → client B / sector B: sub-B
```

Không suy ra đây là hai con người khác nhau; cũng không gộp chúng chỉ bằng cách dò email ở hai client. Việc chia sẻ danh tính giữa các ứng dụng cần hợp đồng có chủ đích.

### 6.2. ID token, access token và service account

ID token mô tả chủ thể trong quan hệ xác thực OIDC với client. Access token được dùng với resource server và có ngữ cảnh quyền riêng. Cấu hình mapper có thể tác động những claim được công bố ở từng loại token.

Một access token còn có thể phục vụ service account thay vì người dùng tương tác. Vì vậy, không mặc định mọi `sub` ở API là một học viên có hồ sơ con người.

Resource server phải biết hợp đồng token mình chấp nhận và phân biệt loại chủ thể khi nghiệp vụ cần. Không dùng riêng việc có claim `sub` để cấp quyền làm thao tác của con người.

## 7. Thế nào là “mã định danh bất biến” trong ứng dụng?

Một mã ổn định hữu ích cần có quy tắc vòng đời:

1. Được cấp cho đúng chủ thể trong phạm vi xác định.
2. Không đổi khi sửa thuộc tính hồ sơ thông thường.
3. Không cấp lại cho một chủ thể khác sau khi tài khoản cũ kết thúc.
4. Có cách xử lý rõ khi chuyển hệ thống, hợp nhất hoặc tách tài khoản.
5. Không mang ý nghĩa quyền mà ứng dụng tự suy diễn từ hình thức chuỗi.

Bất biến là hợp đồng và quy trình quản trị, không chỉ là chọn kiểu dữ liệu UUID.

### 7.1. Mã nhân viên hoặc mã khách hàng

Một mã nghiệp vụ có thể rất hữu ích, nhưng cần biết nguồn có thẩm quyền, phạm vi duy nhất và quy tắc tái sử dụng. Ví dụ, “employeeNumber” duy nhất trong một công ty không nhất thiết duy nhất trên mọi công ty thuộc nền tảng đa tenant.

Không cho người dùng tự sửa thuộc tính quyết định quyền sở hữu dữ liệu. Một custom attribute mang tên `immutableId` không tự trở thành bất biến nếu nó vẫn được phép ghi tùy ý.

### 7.2. Tách ID ứng dụng khỏi định danh bên ngoài

Ứng dụng có thể dùng ID nội bộ của mình để sở hữu dữ liệu nghiệp vụ, rồi lưu liên kết từ danh tính được xác minh bên ngoài đến ID đó.

```mermaid
flowchart LR
    A[Issuer A + Subject A] --> U[App user ID]
    B[Issuer B + Subject B đã được liên kết hợp lệ] --> U
    U --> C[Tiến độ khóa học]
    U --> D[Bài nộp]
    U --> E[Membership và quyền nghiệp vụ]
```

Nhờ đó, đổi email không bắt buộc phải thay mọi khóa ngoại. Việc thêm một phương thức đăng nhập có thể bổ sung quan hệ danh tính, nhưng vẫn phải đi qua quy trình liên kết có kiểm chứng.

## 8. Mô hình lưu trữ minh họa

Ví dụ PostgreSQL, giản lược để thể hiện quan hệ:

```sql
CREATE TABLE app_user (
    app_user_id uuid PRIMARY KEY,
    display_name text,
    contact_email text
);

CREATE TABLE external_identity (
    issuer text COLLATE "C" NOT NULL,
    subject text COLLATE "C" NOT NULL,
    app_user_id uuid NOT NULL REFERENCES app_user(app_user_id),
    PRIMARY KEY (issuer, subject)
);
```

Ý nghĩa:

- `app_user_id` do ứng dụng sở hữu, là khóa cho dữ liệu nghiệp vụ.
- Một cặp issuer/subject chỉ được liên kết đến một app user trong mô hình này.
- Một app user có thể có nhiều cặp danh tính nếu quy trình cho phép.
- Email nằm ở dữ liệu liên lạc, không là khóa tự động gộp tài khoản.
- So sánh định danh phải giữ đúng tính phân biệt của chuỗi; ví dụ dùng collation cụ thể để tránh so sánh không phân biệt hoa/thường ngoài ý muốn.

Đây chưa phải schema đầy đủ của một sản phẩm. Các trường trạng thái liên kết, thời điểm, nguồn xác minh, lịch sử và chính sách xóa cần được thiết kế theo yêu cầu thực tế.

### 8.1. Chống tạo trùng trong lần đăng nhập đồng thời

Hai request đầu tiên của cùng danh tính có thể đến gần nhau. Một phép tra cứu “chưa có” rồi tạo không được bảo vệ có thể sinh hai hồ sơ ứng dụng.

Ràng buộc duy nhất trên khóa danh tính cùng transaction hoặc xử lý xung đột phù hợp giúp giữ quan hệ nhất quán. Sau xung đột, đọc lại liên kết đã có theo quy trình; không tạo một hồ sơ dự phòng dựa trên email.

### 8.2. Không dùng DB schema để thay thế xác thực

Ràng buộc `(issuer, subject)` không chứng minh request được xác thực. Mã ứng dụng phải chỉ ghi hoặc dùng liên kết sau khi xác minh được principal và thỏa chính sách tạo/liên kết tài khoản.

Tương tự, biết `app_user_id` không đủ được đọc dữ liệu của tài khoản đó. ID là định danh, không phải credential hoặc quyền truy cập.

## 9. Theo dõi một thay đổi email và username

Trước thay đổi, tập claim minh họa của một user:

```json
{
  "iss": "https://sso.example.com/realms/acme",
  "sub": "subject-minh-hoa-01",
  "preferred_username": "lan.nguyen",
  "email": "lan.nguyen@example.test"
}
```

Sau khi sửa hồ sơ bằng quy trình được phép, token mới có thể thể hiện:

```json
{
  "iss": "https://sso.example.com/realms/acme",
  "sub": "subject-minh-hoa-01",
  "preferred_username": "lan.tran",
  "email": "lan.tran@example.test"
}
```

Đây là dữ liệu minh họa, không phải token đầy đủ hay bằng chứng đã xác minh.

Trong thiết kế mong đợi của ví dụ, ứng dụng tìm cùng `(iss, sub)` nên vẫn dùng cùng `app_user_id`. Tên và email hiển thị có thể cập nhật theo nguồn được chọn, còn tiến độ học vẫn thuộc tài khoản trước đó.

### 9.1. Token cũ không tự đổi nội dung

Token đã phát hành trước khi sửa có thể vẫn chứa username hoặc email cũ trong thời gian hiệu lực. Ứng dụng cần quy tắc độ mới dữ liệu hồ sơ, không kỳ vọng mọi JWT đã phát hành được chỉnh lại.

Nếu dùng token hoặc cache để hiển thị hồ sơ, hãy thiết kế lúc cập nhật dữ liệu và xử lý độ trễ. Đừng dùng sự khác nhau tạm thời của email trong token cũ/mới để tạo hai tài khoản ứng dụng.

### 9.2. Không kiểm thử bằng cách xóa rồi tạo lại

Sửa hồ sơ của cùng user khác với xóa user rồi tạo user mới cùng username/email. Tài khoản mới thường có định danh mới; việc đó không chứng minh cập nhật hồ sơ làm đổi ID.

Khi khôi phục hoặc tạo lại, phải xem đây là một sự kiện vòng đời riêng và xử lý liên kết dữ liệu có thẩm quyền.

## 10. Broker và liên kết tài khoản

Khi Keycloak làm identity broker, có ít nhất hai lớp định danh:

```text
Issuer/subject ở IdP ngoài
          ↓ quan hệ broker được xác minh
User trong realm Keycloak
          ↓ issuer/subject Keycloak công bố cho client
Tài khoản ứng dụng
```

Ứng dụng tích hợp Keycloak thường tin danh tính Keycloak đã được xác minh, không nhận trực tiếp mọi claim từ IdP ngoài làm nguồn có thẩm quyền độc lập.

Nếu người dùng đổi email ở IdP ngoài, liên kết broker nên được xử lý theo định danh ngoài và quy tắc provider đã thiết kế. Không tự coi email mới là một tài khoản ứng dụng hoàn toàn mới khi liên kết danh tính vẫn hợp lệ.

### 10.1. Không tự liên kết theo email trùng

Ví dụ tài khoản trong ứng dụng có email của Lan. Một provider khác trả cùng email nhưng cho phép người đăng ký khai tùy ý. Tự động gộp theo email có thể đưa danh tính không đúng vào tài khoản hiện có.

Liên kết phải chứng minh quyền kiểm soát tài khoản liên quan theo quy trình tin cậy. Keycloak cảnh báo rủi ro tự liên kết tài khoản trong môi trường người dùng có thể đăng ký username/email tùy ý. [Luồng liên kết danh tính Keycloak](https://www.keycloak.org/docs/latest/server_admin/).

### 10.2. Hai tài khoản thật của cùng một người

Ngay cả khi cùng một người kiểm soát hai tài khoản, hợp nhất dữ liệu nghiệp vụ vẫn là quyết định riêng. Cần xem membership, hóa đơn, quyền, tiến độ và lịch sử tương ứng.

Đừng tự merge chỉ vì người dùng nói “đây đều là email của tôi”. Quy trình liên kết xác thực và quy trình hợp nhất dữ liệu cần có phạm vi và bằng chứng phù hợp.

## 11. Nhiều realm, tenant và tư cách thành viên

Cặp issuer/subject nhận diện một danh tính OIDC trong ngữ cảnh được công bố. Nó không tự chứng minh người đó được vào tenant nào hoặc được thực hiện tác vụ gì.

Một user có thể có membership ở nhiều tổ chức; mỗi membership có trạng thái và quyền riêng. Email domain có thể hỗ trợ định tuyến hoặc chính sách onboarding, nhưng không nên là nguồn duy nhất để quyết định quyền đọc dữ liệu tenant.

Mô hình phân tích:

```text
Danh tính đã xác minh → App user
App user + tenant    → Membership hợp lệ
Membership + tác vụ + tài nguyên → Quyết định quyền
```

Không nhập vai trò vào chuỗi subject rồi tự phân tích để cấp quyền. Claim và membership được dùng trong phân quyền cần được kiểm tra theo chính sách, phạm vi và nguồn có thẩm quyền.

Nếu hai realm biểu diễn cùng một nhân viên theo hai hợp đồng khác nhau, ứng dụng không được tự bỏ issuer để nối họ lại. Muốn hợp nhất cần một quy trình ánh xạ được quản lý.

## 12. Di chuyển và thay đổi hợp đồng định danh

Những thay đổi cần kế hoạch:

| Thay đổi | Rủi ro với liên kết |
|---|---|
| Đổi hostname hoặc realm name làm đổi issuer | Cặp danh tính mà ứng dụng dùng thay đổi |
| Xóa và tạo lại user | Subject/user ID có thể là giá trị mới |
| Đổi pairwise mapper, salt hoặc sector | Client có thể nhận subject khác |
| Chuyển provider/nguồn user | Định danh nguồn và quan hệ có thể đổi |
| Import/export hoặc khôi phục | Phải kiểm chứng dữ liệu định danh thực sự được giữ |
| Merge/tách tài khoản | Quyền sở hữu dữ liệu cần quyết định rõ |

Một quy trình chuyển đổi nên có:

1. Danh sách khóa cũ và khóa mới đã được xác minh bằng nguồn có thẩm quyền.
2. Quy tắc mỗi danh tính được ánh xạ đến app user nào.
3. Kiểm tra xung đột, tái sử dụng hoặc ánh xạ nhiều người vào một tài khoản.
4. Thời điểm áp dụng, quyền thực hiện và dấu vết thay đổi.
5. Kiểm chứng với các tài khoản đại diện và dữ liệu nghiệp vụ.
6. Phương án sửa sai mà không gộp hoặc mất dữ liệu âm thầm.

Không chạy một cập nhật toàn bộ khóa ngoại theo email chỉ để làm việc chuyển đổi nhanh hơn. Nếu không có ánh xạ đáng tin, cần hoàn thiện quy trình xác minh thay vì đoán.

### 12.1. Xóa realm rồi tạo lại cùng URL

Một issuer URL có hình thức giống cũ không bảo đảm trạng thái danh tính cũ đã được phục hồi. Phải xem ID, khóa, dữ liệu user và chính sách phát hành thực tế.

Ứng dụng cần kiểm chứng chủ thể và hợp đồng mới, không coi URL quen thuộc là bằng chứng mọi liên kết trong DB vẫn đúng.

### 12.2. Giữ định danh không có nghĩa giữ mọi quyền

Ngay cả khi cặp danh tính được giữ qua di chuyển, role/group, membership hoặc chính sách có thể thay đổi. Kiểm thử nhận diện tài khoản và kiểm thử phân quyền là hai phần cần làm riêng.

## 13. Bài thực hành: chứng minh hồ sơ đổi, chủ sở hữu dữ liệu không đổi

Dùng realm và user tổng hợp. Cần client thử nghiệm có luồng OIDC đúng để nhận principal đã được xác minh; không cần chia sẻ token thật trong báo cáo.

### Bước 1: Ghi dữ liệu ban đầu

Ghi:

```text
Realm và issuer:
User ID quan sát qua quản trị:
Subject client nhận:
Username:
Email:
App user ID liên kết:
Một tài nguyên nghiệp vụ thử thuộc app user đó:
```

Không giả định user ID và subject bằng nhau; đối chiếu theo cấu hình thực tế.

### Bước 2: Thay đổi hồ sơ theo chính sách

Nếu realm cho phép, đổi username hoặc email của **cùng user** qua hành trình phù hợp. Với nguồn user chỉ đọc, ghi nhận giới hạn và dùng một user cục bộ lab được chuẩn bị cho phép thử.

Nếu đổi email cần xác minh, hoàn tất bằng sandbox hoặc hộp thư lab được kiểm soát. Không đánh dấu thủ công mọi thứ chỉ để bỏ qua bước kiểm chứng.

### Bước 3: Nhận kết quả mới

Thực hiện vòng xác thực hoặc cơ chế nhận dữ liệu mới phù hợp. Đối chiếu:

- Issuer và subject còn theo hợp đồng ổn định dự kiến không.
- Username/email trong dữ liệu mới đã cập nhật chưa.
- App user ID có còn là tài khoản ban đầu không.
- Tài nguyên nghiệp vụ thử có còn đúng chủ sở hữu không.

Nếu subject đổi, điều tra mapper, client, nguồn user và thao tác vòng đời đã thực hiện. Không tự sửa khóa liên kết theo email để che kết quả ngoài dự kiến.

### Bước 4: Kiểm thử phân tách

Trong phạm vi lab:

- So sánh cùng email xuất hiện ở hai issuer được chuẩn bị riêng; không tự gộp tài khoản.
- Xóa/tạo lại một user thử riêng, quan sát đây là vòng đời tài khoản mới.
- Nếu đã có client pairwise thử nghiệm, so sánh subject của các client theo hợp đồng đã chọn.
- Kiểm tra rằng biết ID của người khác không đủ truy cập dữ liệu của họ.

Không bật pairwise hoặc đổi mapper trên client đang dùng chỉ để làm một phép thử quan sát.

## 14. Dấu hiệu thiết kế cần sửa

| Dấu hiệu | Hệ quả có thể xảy ra | Hướng xử lý |
|---|---|---|
| Bảng tiến độ dùng email làm khóa user | Đổi email làm mất hoặc chuyển nhầm dữ liệu | Dùng app user ID và liên kết danh tính rõ |
| Bỏ issuer vì mọi user “đều từ Keycloak” | Gộp nhầm nhiều realm/provider | Giữ phạm vi issuer |
| Ép mọi subject thành UUID | Không nhận được subject hợp lệ có hình thức khác | Lưu chuỗi đúng hợp đồng |
| Chuyển subject thành lowercase | Làm thay đổi định danh | Giữ phép so sánh đúng giao thức |
| Merge ngay khi email trùng | Liên kết nhầm hoặc chiếm tài khoản | Quy trình chứng minh quyền kiểm soát |
| Tin payload JWT chưa xác minh | Người gọi tự khai danh tính | Xác minh trước khi tạo principal |
| Dùng user ID như quyền truy cập | Lộ dữ liệu qua biết/đoán ID | Kiểm tra quyền theo tài nguyên |
| Tạo lại tài khoản để sửa hồ sơ | Subject mới và đứt liên kết | Cập nhật đúng đối tượng hoặc di chuyển có kế hoạch |
| Cho sửa mã liên kết tùy ý | Chuyển quyền sở hữu dữ liệu | Giới hạn ghi và quản lý vòng đời |

## 15. Liên hệ với SAML và các nguồn không phải OIDC

Trong SAML, ứng dụng có thể nhận `NameID` với những định dạng và phạm vi khác nhau, ví dụ persistent, transient hoặc định dạng dựa trên email. Không áp nguyên giả định về OIDC `sub` cho mọi `NameID`.

Cần xác định provider/entity phát hành, định dạng, phạm vi bên nhận và cam kết ổn định trong hợp đồng SAML. Một NameID transient không phù hợp để mặc định giữ liên kết lâu dài như một định danh persistent đã được thống nhất.

Nguyên tắc chung vẫn là: biết nguồn có thẩm quyền, phạm vi duy nhất và vòng đời. Giá trị nhìn giống email hay UUID không tự quyết định ý nghĩa bảo mật.

## 16. Câu hỏi tự kiểm tra

1. Một trường bị khóa trên giao diện có đủ để được gọi là định danh bất biến không?
2. Bật đăng nhập bằng email thay đổi cách tìm tài khoản hay tự bảo đảm email tồn tại mãi?
3. `email_verified=true` còn thiếu những bảo đảm nào để tự động gộp tài khoản?
4. Vì sao khóa OIDC phải chứa issuer cùng subject?
5. Khi nào user ID trong Admin REST và subject mà client nhận có thể không là cùng chuỗi?
6. Pairwise subject ảnh hưởng cách nối dữ liệu giữa hai client như thế nào?
7. Vì sao schema cần tách app user ID với liên kết danh tính ngoài?
8. Sau đổi email, những claim trong token cũ có tự cập nhật không?
9. Khi di chuyển realm hoặc đổi mapper, phải kiểm chứng điều gì trước khi giữ liên kết dữ liệu cũ?
10. Vì sao nhận diện được user và cho user thực hiện một tác vụ là hai quyết định khác nhau?

Dữ liệu hồ sơ giúp con người sử dụng tài khoản; định danh ổn định giúp hệ thống giữ đúng quan hệ sở hữu. Thiết kế rõ hai vai trò này cho phép thay đổi username, email và phương thức đăng nhập mà vẫn kiểm soát được dữ liệu, liên kết tài khoản và quyền truy cập.