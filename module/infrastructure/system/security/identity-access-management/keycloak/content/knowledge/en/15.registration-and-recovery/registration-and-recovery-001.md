# Cho phép tự đăng ký và điều kiện kiểm soát

Tự đăng ký cho phép một người tạo tài khoản mà không cần quản trị viên nhập từng user. Trong một nền tảng học tập mở, đây có thể là đường tiếp nhận chính. Trong một hệ thống nội bộ hoặc nhiều tenant, nó cũng có thể trở thành đường tạo tài khoản ngoài ý định nếu không gắn với kiểm soát dữ liệu, xác minh và quyền ban đầu.

Bật User Registration trong Keycloak chỉ trả lời câu hỏi có cho tự tạo tài khoản qua đường đăng ký của realm hay không. Nó chưa trả lời người đó thuộc tổ chức nào, được vào tenant nào hoặc có quyền sử dụng tài nguyên nào. Bài này xây dựng cách mở đăng ký có thể kiểm chứng ở cấp nền tảng danh tính, không phụ thuộc ngôn ngữ hay framework của ứng dụng.

## 1. Chọn mô hình tiếp nhận trước khi bật công tắc

| Mô hình | Đối tượng phù hợp | Điều kiện cần làm rõ |
|---|---|---|
| Tự đăng ký công khai | Người dùng ngoài tổ chức được phép tham gia | Quyền ban đầu, chống lạm dụng và xác minh liên hệ |
| Đăng ký theo lời mời | Người đã được một bên có thẩm quyền mời | Phạm vi, thời hạn, ràng buộc người nhận và quyền được cấp |
| Tài khoản được cấp trước | Nhân sự hoặc đối tượng đã có trong nguồn quản lý | Quy trình cấp, đồng bộ và liên kết danh tính |
| Đăng nhập qua IdP | Người dùng được xác thực tại nhà cung cấp liên kết | Điều kiện tạo user lần đầu và quyền sau khi tạo |
| Đăng ký rồi chờ xét duyệt | Đối tượng cần kiểm tra nghiệp vụ | Trạng thái chờ và chặn tài nguyên trước khi được duyệt |

Có thể kết hợp nhiều mô hình, nhưng phải kiểm kê từng đường. Không gọi hệ thống là “chỉ theo lời mời” nếu vẫn còn một đường tự đăng ký công khai có thể cấp cùng quyền.

Nếu cần xét duyệt nghiệp vụ, việc bật self-registration không tự tạo quy trình approval hoàn chỉnh. Cần xác định hệ thống giữ trạng thái chờ, người được duyệt và nơi kiểm tra trạng thái trước khi cấp quyền sử dụng.

## 2. Bật tự đăng ký ở đúng realm

Theo hướng dẫn Keycloak, mở **Realm Settings → Login**, bật **User Registration** và lưu theo giao diện phiên bản đang dùng. Đường đăng nhập sẽ cung cấp liên kết Register. Xem [Allowing users to self-register](https://www.keycloak.org/docs/latest/server_admin/).

Trước khi thao tác, xác nhận:

```text
Realm mục tiêu
Loại người dùng được phép tạo
Các client sử dụng realm
Registration flow đang được bind
Quyền/nhóm mặc định
Yêu cầu email và credential
Các đường tiếp nhận danh tính khác
```

Không bật nhầm trong realm quản trị hoặc một realm nội bộ chỉ để thử giao diện. Với thử nghiệm, dùng realm và client có phạm vi rõ ràng.

Đây là cấu hình cấp realm, không tự là quyền tự đăng ký chỉ cho một client. Nếu nhiều ứng dụng dùng chung realm, user tạo từ ứng dụng A vẫn là user của realm đó. Ứng dụng B cần chính sách truy cập riêng; không được xem “đã có tài khoản trong realm” là “được dùng B”.

Ẩn nút Register bằng theme cũng không phải kiểm soát đủ. Phải kiểm tra quyết định ở server và các đường yêu cầu đăng ký mà client có thể khởi tạo.

## 3. Tắt self-registration không chặn mọi cách xuất hiện user mới

Keycloak lưu ý rằng quản trị viên vẫn có thể tạo user và identity brokering vẫn có thể tạo user mới dù self-registration tắt. Điều kiện tạo user qua IdP là một cấu hình riêng. Xem [phạm vi User Registration trong Keycloak](https://www.keycloak.org/docs/latest/server_admin/).

Lập bảng tiếp nhận:

| Đường | Câu hỏi kiểm soát |
|---|---|
| Form tự đăng ký | Ai được gửi yêu cầu, cần thỏa những điều kiện nào? |
| Admin Console/Admin API | Ai có quyền tạo và gán quyền cho user? |
| First broker login | IdP nào được phép làm phát sinh user mới? |
| Nguồn user liên kết | User nào được nhận diện và đồng bộ vào hệ thống? |
| Quy trình lời mời hoặc provisioning | Ai phát lời mời/cấp tài khoản, trong phạm vi tenant nào? |

Ví dụ, một realm đã tắt Register nhưng cho mọi người login bằng một IdP công khai và tự tạo user ở lần đầu vẫn có đường tiếp nhận tài khoản mới. Nếu mục tiêu là chỉ nhân viên đã được cấp trước, phải kiểm tra cả đường broker và liên kết với user hiện có.

Không thay đổi một công tắc rồi kết luận hệ thống đã đóng toàn bộ onboarding. Tiêu chí cần mô tả từng đường được phép và bị từ chối.

## 4. Tạo tài khoản và cấp quyền sử dụng là hai quyết định

Một mô hình cơ bản:

```mermaid
flowchart TD
    A[Yêu cầu đăng ký] --> B[Kiểm tra dữ liệu và chống lạm dụng]
    B --> C[Tạo trạng thái tài khoản theo flow]
    C --> D[Hoàn tất xác minh và credential bắt buộc]
    D --> E[Quyền cơ bản đã được kiểm soát]
    E --> F{Đã đáp ứng điều kiện nghiệp vụ?}
    F -->|Có| G[Cấp quyền tài nguyên đúng phạm vi]
    F -->|Chưa| H[Giới hạn truy cập hoặc chờ xử lý]
```

Sơ đồ thể hiện trách nhiệm, không khẳng định mọi bước là một trạng thái native riêng trong Keycloak. Hệ thống ứng dụng có thể quản lý một phần onboarding và entitlement.

Một user đã xác thực chỉ chứng minh đã hoàn thành yêu cầu xác thực tương ứng. Nó không tự chứng minh:

- Là nhân viên của một công ty.
- Là thành viên của tenant được nhập trên form.
- Được vào một khóa học trả phí.
- Có quyền quản lý user khác.
- Đã được duyệt cho một chức năng nhạy cảm.

Quyết định cấp quyền phải dựa vào nguồn có thẩm quyền và được ứng dụng/API thực thi. Việc token có chữ ký không biến một thuộc tính do user tự khai thành dữ kiện nghiệp vụ đã được xác minh.

## 5. Quyền và nhóm mặc định quyết định tác động của đăng ký mở

Khi mở đăng ký, rà soát quyền mà một user mới sẽ nhận ngay, gồm role mặc định, group, role tổng hợp và các tự động hóa onboarding.

Một baseline nghiệp vụ có thể là:

```text
User mới:
  chỉ có quyền dùng tài khoản của mình
  chỉ truy cập khu vực dành cho người mới
  chưa có quyền quản trị, xuất dữ liệu hay chọn tenant tùy ý

Quyền bổ sung:
  được cấp từ lời mời hợp lệ, phê duyệt hoặc nguồn nghiệp vụ
```

Không đặt một role nhạy cảm trong default role hoặc một default group vì mục đích thử nghiệm rồi quên gỡ trước khi mở công khai.

Nếu một workflow hoặc tích hợp tự gán role dựa vào thuộc tính như `membership=approved`, phải kiểm tra ai có thể ghi thuộc tính đó. Nếu người đăng ký tự gửi được giá trị `approved`, chính dữ liệu form có thể kích hoạt cấp quyền.

Đối với nhiều tenant, không lấy `tenantId` do browser gửi làm căn cứ duy nhất để gắn user vào tenant. Trường đó có thể là lời khai hoặc yêu cầu tham gia; quyền thành viên cần được xác nhận bởi cơ chế phù hợp.

## 6. Kiểm soát User Profile và dữ liệu nhận vào

Hồ sơ đăng ký nên chỉ thu thập những trường cần cho quá trình sử dụng và kiểm soát chúng ở server.

| Loại trường | Ví dụ | Quyền ghi nên được xem xét |
|---|---|---|
| Hồ sơ tự khai | Tên hiển thị, ngôn ngữ | User có thể sửa theo validation |
| Liên hệ | Email | Có quy trình xác minh và thay đổi phù hợp |
| Dữ liệu quản lý | Phân loại nhân sự, trạng thái phê duyệt | Nguồn có thẩm quyền, không tự khai tùy ý |
| Dữ liệu quyền | Tenant membership, role, mức miễn MFA | Không cho user tự giảm hoặc tăng quyền |
| Metadata hệ thống | Liên kết nguồn, trạng thái xác minh | Được quản lý theo semantics của hệ thống |

Keycloak User Profile cho phép quản lý schema, validation và quyền xem/sửa thuộc tính trong các ngữ cảnh như registration và Account Console. Cần kiểm tra cả managed attributes lẫn chính sách cho unmanaged attributes. Xem [Managing user attributes](https://www.keycloak.org/docs/latest/server_admin/).

Một trường bị ẩn trên form vẫn có thể được thử gửi trực tiếp trong request. Do đó:

1. Chỉ cho phép tên thuộc tính đã được thiết kế.
2. Kiểm tra quyền ghi và giá trị tại server.
3. Giới hạn độ dài, số lượng và dạng dữ liệu phù hợp.
4. Không dùng dữ liệu tự khai để cấp đặc quyền mà không xác minh.
5. Kiểm thử request thêm trường ngoài giao diện.

Không lưu tài liệu lớn hoặc dữ liệu không cần thiết vào thuộc tính user chỉ vì form có thể gửi lên. Dữ liệu hồ sơ còn có thể đi qua cache, log, token và hệ thống đồng bộ; giới hạn phạm vi từ đầu giúp vận hành dễ kiểm soát hơn.

## 7. Email verification: xác minh một liên hệ, không tự xác minh tư cách

Claim OIDC `email_verified` thể hiện OP đã thực hiện các bước xác nhận quyền kiểm soát địa chỉ email theo ngữ cảnh xác minh. Nó không tự chứng minh người dùng là nhân viên, người đại diện hợp pháp hay thành viên tenant. Xem [Standard Claims của OpenID Connect Core](https://openid.net/specs/openid-connect-core-1_0.html#StandardClaims).

Nếu chỉ cho phép domain doanh nghiệp, vẫn phải xét quyền kiểm soát email và điều kiện nghiệp vụ. Nhập một địa chỉ có hậu tố đúng chưa phải đã chứng minh quyền sở hữu. Một email đã xác minh cũng chưa chắc có quyền vào mọi tài nguyên của tổ chức.

### Chuẩn bị mail trước khi bắt buộc xác minh

Cần kiểm tra:

```text
Cấu hình SMTP và thông tin gửi
Khả năng nhận thư trên các miền người dùng mục tiêu
Hostname công khai và URL trong link
Thời hạn và hành vi dùng lại link
Gửi lại thư, sửa email nhập sai và khôi phục giao dịch
Giới hạn gửi để tránh lạm dụng
```

Nếu mail lỗi, không tự đánh dấu email verified chỉ để thông luồng. Xác định trạng thái chờ và cách người dùng tiếp tục mà không làm yếu yêu cầu.

Các URL gửi trong email phải trỏ đúng hostname tin cậy. Keycloak giải thích rủi ro nếu URL được suy ra từ header do bên không tin cậy kiểm soát. Xem [cấu hình hostname của Keycloak](https://www.keycloak.org/server/hostname).

### Thứ tự đặt credential có thể khác theo phiên bản

Tài liệu Keycloak hiện hành mô tả rằng khi self-registration đi cùng Verify email, password mặc định được thiết lập sau khi user xác minh email; có tùy chọn tương thích cũ để giữ password trên form ban đầu. Vì vậy, không dùng ảnh chụp flow từ bản cũ làm bằng chứng về thứ tự hiện tại. Xem [Clarification on verify email](https://www.keycloak.org/docs/latest/server_admin/).

Khi thiết kế, thử cả việc bỏ dở đăng ký và quay lại sau. Không để người nhập email của người khác giữ một đường credential không phù hợp với mục tiêu xác minh của hệ thống.

## 8. Username, email và tài khoản đã tồn tại

Các lựa chọn như dùng email làm username, cho phép login bằng email hoặc cho email trùng nhau phải được quyết định theo mô hình danh tính, không chỉ sự tiện lợi trên form.

Một bảng ca kiểm tra cần có:

| Trường hợp | Câu hỏi |
|---|---|
| Username đã tồn tại | Thông báo và đường chuyển sang login/recovery ra sao? |
| Email đã tồn tại | Có được tạo thêm tài khoản không và hậu quả liên kết là gì? |
| Email khác hoa/thường | Hành vi duy nhất và tìm kiếm có nhất quán không? |
| Email có alias hoặc ký tự đặc biệt | Không tự chuẩn hóa theo quy tắc của mọi provider |
| User từng đăng nhập bằng IdP | Đăng ký local có tạo trùng hoặc liên kết sai không? |
| User đổi email sau này | Danh tính và quyền có phụ thuộc một trường dễ thay đổi không? |

Không tự loại dấu chấm, xóa phần sau dấu cộng hoặc biến đổi email theo một provider cụ thể cho tất cả miền. Điều đó có thể gộp những địa chỉ mà hệ thống nguồn xem là khác nhau.

Đối với liên kết tài khoản, đừng coi chỉ trùng một email do bên chưa được tin cậy khai báo là đủ để nối với tài khoản hiện có. Cần bằng chứng quyền kiểm soát theo quy trình liên kết được hỗ trợ.

Về quyền tài nguyên, ưu tiên định danh ổn định trong phạm vi issuer/realm và mô hình user của hệ thống. Email là thông tin liên hệ có thể thay đổi; nó không nên là công tắc cho user tự nhận lại quyền của người khác.

## 9. Chống đăng ký tự động và lạm dụng tài nguyên

Một form công khai có thể bị dùng để tạo tài khoản rác, chiếm username, làm đầy database hoặc gửi email đến nhiều nạn nhân. Đường xác minh email còn có thể trở thành nguồn gửi thư lặp.

Không đồng nhất cơ chế chống thử sai login với kiểm soát toàn bộ lưu lượng registration. Cần đánh giá riêng:

| Điểm | Loại kiểm soát cần xem xét |
|---|---|
| Gửi form đăng ký | Giới hạn lưu lượng và kiểm tra bot phù hợp |
| Yêu cầu gửi lại email | Giới hạn theo đối tượng và dấu hiệu nguồn gửi |
| Dữ liệu hồ sơ | Kích thước, số lượng và giá trị đầu vào |
| Tài khoản chưa hoàn tất | Quan sát và chính sách xử lý tồn đọng |
| Nguồn IdP hoặc API | Kiểm soát ở đúng đường tiếp nhận tương ứng |

Keycloak có tích hợp reCAPTCHA trong registration flow theo các khả năng của phiên bản. Nếu dùng, cần bật execution phù hợp trong flow thực sự được bind và cấu hình key/domain đúng môi trường. Giao diện hiển thị challenge không tự chứng minh backend đã xác minh kết quả.

Với reCAPTCHA, nhà cung cấp yêu cầu kiểm tra response token ở server; token có giới hạn sử dụng và thời gian. Điều đó là lý do phải kiểm thử ca thiếu, hết hạn hoặc dùng lại response, không chỉ ca người dùng tích xanh. Xem [Verifying the user's response](https://developers.google.com/recaptcha/docs/verify).

CAPTCHA không chứng minh tư cách thành viên và không thay giới hạn lưu lượng. Đồng thời, giới hạn chỉ dựa vào IP có thể ảnh hưởng nhiều người dùng hợp lệ cùng NAT. Chọn ngưỡng và đường xử lý dựa trên lưu lượng mục tiêu, rồi thử tình huống thực tế.

## 10. Registration flow, required actions và credential ban đầu

Cần phân biệt ba lớp:

```text
Registration flow:
  các bước tiếp nhận và kiểm tra trong quy trình đăng ký

Required actions:
  các việc user phải hoàn tất theo cấu hình

Authorization tại ứng dụng:
  user được dùng tài nguyên nào sau onboarding
```

Nếu thay registration flow, sao chép hoặc quản lý phiên bản theo quy trình thay đổi của hệ thống và kiểm tra binding. Chỉnh một flow chưa được sử dụng sẽ không tác động form đang chạy.

Password policy phải được chuẩn bị trước khi cho phép đặt mật khẩu. Nếu chọn passwordless, cần một thiết kế enrollment phù hợp thay vì chỉ xóa ô password khỏi theme.

Nếu bắt buộc MFA cho một nhóm, quyết định khi nào user đăng ký và khi nào phải sử dụng yếu tố đó. Có credential và đã đáp ứng MFA trong một lần xác thực là hai trạng thái khác nhau.

### Điều khoản và xác nhận khác

Nếu cần user chấp nhận điều khoản của sản phẩm, cấu hình đúng action hoặc execution và kiểm tra flow đang chạy. Việc thêm checkbox bằng theme không tự chứng minh server đã ghi nhận hành động theo yêu cầu của hệ thống.

Không gộp sự đồng ý với một văn bản và quyền nghiệp vụ thành cùng một trạng thái. Chấp nhận điều khoản không tự cấp vai trò quản trị, quyền tenant hay quyền dữ liệu nhạy cảm.

## 11. Ví dụ thiết kế cho nền tảng học tập nhiều tenant

Giả sử nền tảng có tài liệu công khai, khóa học theo lời mời và khu vực quản trị tenant.

Một mô hình chính sách có thể là:

| Giai đoạn | Trạng thái nghiệp vụ | Quyền |
|---|---|---|
| Vừa tạo yêu cầu | Chưa hoàn tất xác minh | Chỉ tiếp tục onboarding theo flow |
| Đã xác minh liên hệ và thiết lập credential | Tài khoản cơ bản | Hồ sơ riêng và khu vực cho user mới |
| Chấp nhận lời mời hợp lệ | Thành viên tenant cụ thể | Tài nguyên mà lời mời và policy cho phép |
| Được cấp vai trò quản trị | Tài khoản nhạy cảm | Cần quyền riêng và yêu cầu xác thực tương ứng |

Đây là mô hình ứng dụng minh họa, không phải bốn trạng thái mặc định có sẵn chỉ nhờ bật User Registration.

Một form có thể cho user nhập mã lời mời. Mã phải được kiểm tra về phạm vi, đối tượng, thời hạn và khả năng dùng lại theo thiết kế. Không chỉ kiểm tra chuỗi “có dạng đúng” rồi cho user tự chọn tenant từ request.

Quản trị tenant không nên là role mặc định của user mới. Nếu user tạo tenant mới như một tính năng sản phẩm, phải xác định rõ họ chỉ quản trị tenant vừa được tạo theo quy trình, không được chọn tùy ý một tenant hiện có.

## 12. Vận hành tài khoản chưa hoàn tất và sự cố onboarding

Đăng ký có thể bị bỏ dở ở nhiều điểm: chưa nhận thư, link hết hạn, thiết bị không hỗ trợ credential hoặc browser mất giao dịch ban đầu.

Cần quan sát từng kết quả thay vì chỉ đếm user mới:

```text
Yêu cầu bắt đầu
Yêu cầu bị từ chối theo dữ liệu hoặc bot control
Tài khoản/trạng thái chờ được tạo
Xác minh hoàn tất
Credential được thiết lập
Onboarding nghiệp vụ hoàn tất
Tài khoản bị treo, bỏ dở hoặc xử lý theo chính sách
```

Không tự xóa hàng loạt user chỉ vì chưa login gần đây mà chưa phân biệt tài khoản chờ xác minh, tài khoản được cấp trước hoặc user đang bị lỗi mail. Chính sách dọn tồn đọng cần mục tiêu, thời hạn và cách phục hồi phù hợp.

Các chỉ số hữu ích gồm tỷ lệ hoàn tất, thời gian nhận email, tỷ lệ gửi lại, số tài khoản chưa xác minh và mức tăng bất thường theo nguồn. Không đưa password, token xác minh, OTP seed hoặc dữ liệu hồ sơ thừa vào log.

Nếu tạm đóng tự đăng ký khi bị lạm dụng, xác nhận các đường khác vẫn được kiểm soát và người đã đăng ký dở có lối xử lý. Tắt công tắc không tự xóa những tài khoản đã được tạo hoặc thu hồi quyền đã cấp.

## 13. Ma trận kiểm thử trước khi mở đăng ký

| Ca thử | Điều cần chứng minh |
|---|---|
| User Registration tắt | Đường tự đăng ký bị xử lý đúng tại server, không chỉ ẩn link |
| User Registration bật | Chỉ realm dự kiến mở, flow đúng được sử dụng |
| User mới hợp lệ | Hoàn tất đúng các điều kiện trước quyền mong muốn |
| Email chưa xác minh | Không được dùng tài nguyên cần email đã xác minh |
| Email không nhận được hoặc link hết hạn | Có lối tiếp tục mà không tự đánh dấu verified |
| Link dùng lại hoặc sai giao dịch | Không tạo hiệu lực ngoài thiết kế |
| Username/email trùng | Kết quả nhất quán với mô hình duy nhất và recovery |
| Gửi thêm thuộc tính nhạy cảm | Không tự gán role, tenant hoặc miễn MFA |
| Gửi dữ liệu quá dài/nhiều | Bị giới hạn phù hợp ở server |
| Default role/group | User mới không nhận quyền ngoài baseline |
| API ứng dụng sau đăng ký | Kiểm tra quyền thật, không chỉ chấp nhận mọi user cùng realm |
| Bot/CAPTCHA thiếu hoặc sai | Không vượt kiểm tra chỉ bằng cách bỏ widget |
| Tạo tài khoản qua IdP | Đúng điều kiện riêng dù công tắc self-registration khác trạng thái |
| Client khác cùng realm | Không được cấp quyền chỉ vì tài khoản vừa được tạo ở client A |
| Hai tenant có trường hồ sơ giống nhau | Không tự nhập hoặc chiếm membership tenant khác |
| Nhiều node và dịch vụ email | URL, flow và kết quả nhất quán trong topology triển khai |

Với các ca kiểm tra quyền, thử cả UI và request API trực tiếp theo phạm vi được phép kiểm thử. Việc một nút bị ẩn không chứng minh server từ chối thao tác tương ứng.

Ghi lại phiên bản Keycloak, cấu hình realm, flow, user profile, default roles/groups và dữ liệu kiểm thử. Khi nâng cấp, kiểm tra lại những hành vi như thứ tự xác minh email/đặt credential và tích hợp bot control.

## 14. Bài tập tình huống

Một nền tảng bật User Registration cho realm dùng chung. Form có trường ẩn `tenantId`, user nhận default group có quyền đọc báo cáo. Ứng dụng chỉ kiểm tra user đã login. Đội tin rằng email có domain doanh nghiệp và CAPTCHA đủ bảo đảm chỉ đúng nhân viên vào được tenant.

Hãy chỉ ra các giả định chưa đúng.

Một lời giải phù hợp là trường ẩn vẫn là dữ liệu user có thể thử gửi hoặc sửa. Default group đang cấp quyền ngay cho mọi user đi qua đường áp dụng; login chưa thay kiểm tra membership và quyền báo cáo. Domain email nhập trên form chưa chứng minh quyền kiểm soát, còn email đã xác minh cũng chưa tự chứng minh tư cách tenant. CAPTCHA chỉ là một lớp chống tự động hóa, không là cơ chế cấp quyền.

Cần thu hẹp quyền ban đầu, bảo vệ dữ liệu dùng để cấp membership và kiểm tra quyền ở ứng dụng/API. Sau đó kiểm thử request thay tenant, tài khoản chưa xác minh và tài khoản tạo qua các đường khác. Bật tự đăng ký chỉ nên là một phần của quy trình onboarding có điều kiện rõ ràng.