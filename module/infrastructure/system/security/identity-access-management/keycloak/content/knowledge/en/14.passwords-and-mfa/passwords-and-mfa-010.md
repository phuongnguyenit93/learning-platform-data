# Chính sách cho tài khoản quản trị và tài khoản nhạy cảm

Chiếm một tài khoản học viên có thể làm lộ dữ liệu của người đó. Chiếm một tài khoản có quyền sửa authentication flow, liên kết IdP, đặt lại credential hoặc gán role có thể ảnh hưởng nhiều tài khoản và ứng dụng cùng lúc. Vì vậy, chính sách cho tài khoản quản trị phải dựa trên quyền tác động thực tế, không chỉ tên tài khoản hay chức danh.

Trong Keycloak, cần phối hợp xác thực, quyền quản trị, session, đường truy cập và quy trình khôi phục. Một yêu cầu MFA ở màn hình login chưa đủ nếu tài khoản vẫn có quyền quá rộng, đường recovery yếu hoặc một client tự động giữ secret quản trị không được kiểm soát.

Bài này xây dựng chính sách ở cấp nền tảng danh tính cho cả tài khoản quản trị Keycloak và những tài khoản ứng dụng có tác động nhạy cảm. Nội dung không phụ thuộc ngôn ngữ hay framework ứng dụng.

## 1. Phân loại theo hậu quả khi bị chiếm

| Nhóm | Ví dụ | Hậu quả cần xem xét |
|---|---|---|
| Quản trị toàn máy chủ | Quản lý nhiều realm | Thay đổi biên tin cậy trên nhiều hệ thống |
| Quản trị realm | Điều chỉnh client, user, role và policy trong realm | Chiếm hoặc thay đổi quyền của các đối tượng thuộc realm |
| Quản trị được ủy quyền | Hỗ trợ user hoặc một nhóm client được giao | Tác động trong phạm vi tài nguyên và hành động được phép |
| Tài khoản ứng dụng nhạy cảm | Phê duyệt, xuất dữ liệu diện rộng, quản lý tenant | Tác động nghiệp vụ và dữ liệu trong ứng dụng |
| Tài khoản dịch vụ quản trị | Pipeline gọi Admin REST API | Thay đổi tự động với quyền được cấp |
| Tài khoản khẩn cấp | Khôi phục khi đường quản trị thông thường không dùng được | Quyền đặc biệt trong điều kiện sự cố |

Một tài khoản không mang nhãn “admin” vẫn có thể rất nhạy cảm nếu được phép reset MFA cho người khác, quản lý client secret hoặc gán role đặc quyền.

Phải xem cả quyền hiệu lực từ role tổng hợp, nhóm, service account và các cơ chế ủy quyền khác. Chỉ kiểm tra danh sách role gán trực tiếp có thể bỏ sót đường cấp quyền quan trọng.

## 2. Tách danh tính quản trị khỏi công việc thường ngày

Đối với người quản trị, nên có danh tính riêng cho tác vụ đặc quyền và tránh dùng nó làm tài khoản thông thường để đọc nội dung, thử ứng dụng hoặc tham gia hoạt động không liên quan.

Mục tiêu là giảm phạm vi sử dụng credential/phiên đặc quyền và giúp kiểm toán rõ ai thực hiện thao tác nào. Tài khoản cá nhân có thể gắn với một người chịu trách nhiệm; tài khoản dùng chung khiến việc quy trách nhiệm và thu hồi khi một thành viên rời nhóm khó hơn.

Một bản kiểm kê cần có:

```text
Chủ sở hữu và người phê duyệt quyền
Loại tài khoản: người, dịch vụ hoặc khẩn cấp
Realm và phạm vi tài nguyên
Quyền hiệu lực cần thiết
Phương thức xác thực và recovery
Thời hạn hoặc chu kỳ rà soát
Các client/đường truy cập được sử dụng
```

Không gắn quyền quản trị vào default role hoặc nhóm đông người chỉ để thuận tiện. Nếu quyền được gán qua nhóm, quản trị membership của nhóm đó cũng trở thành một hành động đặc quyền cần bảo vệ.

Tài khoản dịch vụ phải có chủ sở hữu con người hoặc đội chịu trách nhiệm. “Không phải user thật” không có nghĩa có thể để quyền tồn tại vô thời hạn mà không rà soát.

## 3. Quyền tối thiểu trước, xác thực mạnh đi cùng

Keycloak phân biệt server administrator có role `admin` ở master realm, realm administrator có `realm-admin` trong realm cụ thể và quản trị được ủy quyền qua fine-grained admin permissions. Hai nhóm đầu có phạm vi rộng tương ứng và không bị giới hạn như quản trị được ủy quyền bởi các permission đó. Xem [Delegating realm administration using permissions](https://www.keycloak.org/docs/latest/server_admin/).

Không cấp `admin` hoặc `realm-admin` rồi mong một permission chi tiết thu hẹp lại toàn bộ quyền đó. Khi thiết kế delegated administration, phải rà soát quan hệ giữa built-in admin roles và permission model đang sử dụng.

Một bảng phân quyền theo công việc có thể là:

| Công việc | Phạm vi nên được mô tả |
|---|---|
| Hỗ trợ đăng nhập | Những user và hành động hỗ trợ cụ thể |
| Quản lý một tích hợp | Client và các cấu hình được giao |
| Quản trị tenant | Đúng tập user/nhóm/tài nguyên của tenant |
| Xem log hoặc cấu hình | Quyền đọc phù hợp, không mặc định quyền thay đổi |
| Quản trị nền tảng | Chỉ cấp cho người thực sự cần tác động rộng |

Tên scope hoặc permission thực tế phải đối chiếu phiên bản Keycloak. Không dùng một ma trận nghiệp vụ làm bằng chứng rằng mọi endpoint đã được kiểm soát nếu chưa thử cả ca được phép và bị từ chối.

### Kiểm tra đường tự nâng quyền

Một người chỉ được quản lý một nhóm user không nên qua đó gán role quản trị cho chính mình hoặc thay đổi nhóm quản trị. Một người quản lý client có thể tiếp xúc những cấu hình nhạy cảm như secret, redirect hoặc mapper; cần đánh giá quyền đó theo tác động thật, không coi là công việc cấu hình vô hại.

Kiểm tra cả quyền đọc dữ liệu nhạy cảm, impersonation và quyền thay credential. Quyền reset authenticator có thể trở thành khả năng tiếp quản tài khoản nếu quy trình xác minh không đủ chặt.

## 4. Chính sách xác thực cho người có đặc quyền

Một chính sách tham chiếu có thể yêu cầu:

- MFA bắt buộc trên mọi đường đăng nhập tương tác thuộc phạm vi.
- Ưu tiên phương thức chống phishing khi phù hợp với môi trường.
- Credential riêng, được bảo vệ và có phương án dự phòng.
- Xác thực đủ mới cho thay đổi credential hoặc hành động đặc biệt nhạy cảm.
- Không được tự hạ yêu cầu bằng cách xóa yếu tố cuối hay dùng đường login yếu hơn.

WebAuthn/passkey có thể phù hợp, nhưng phải kiểm tra User Verification, loại credential và policy. Không suy ra mọi lần chạm khóa đều là xác thực đa yếu tố hoặc mọi passkey đều có cùng mô hình bảo vệ khóa.

Nếu yêu cầu chống phishing là bắt buộc, một đường fallback chỉ dùng mật khẩu/OTP có thể không đáp ứng cùng yêu cầu. Phải mô tả rõ fallback là ngoại lệ có kiểm soát, recovery hay một đường đăng nhập thường xuyên; không giữ nó mở rồi công bố toàn bộ truy cập là chống phishing.

### Đăng ký trước khi cấp quyền nhạy cảm

Việc gửi một yêu cầu Configure OTP hoặc mở một trang đăng ký chưa chứng minh user đã có và dùng phương thức cần thiết. Một quy trình cấp quyền nên xác minh enrollment và một lần xác thực phù hợp trước khi cho tài khoản bắt đầu làm việc đặc quyền.

Với tài khoản chưa đáp ứng yêu cầu, không để điều kiện “đã cấu hình MFA” làm tắt chính bước MFA cần bắt buộc. Đường enrollment và hành vi từ chối phải được thiết kế rõ.

## 5. Mật khẩu và credential dự phòng

Nếu tài khoản vẫn có mật khẩu, áp dụng password policy phù hợp: độ dài, chặn giá trị phổ biến/đã lộ, không tái sử dụng credential thông thường và bảo vệ verifier. Không coi thêm vài quy tắc thành phần là thay thế MFA.

Đối với credential dự phòng, xem xét tính độc lập. Hai thiết bị cùng phụ thuộc một tài khoản đồng bộ có thể tiện dụng nhưng không nhất thiết độc lập trước sự cố của provider đó. Hai khóa lưu cùng một chỗ cũng có thể cùng mất trong một sự kiện.

Một bảng quyết định cho credential nên ghi:

| Vấn đề | Quyết định cần có |
|---|---|
| Mất authenticator chính | Dùng phương thức dự phòng hay recovery nào? |
| Nghi credential bị sao chép | Vô hiệu hóa và đánh giá phiên/token ra sao? |
| Thêm một credential mới | Xác minh đủ mức và đủ mới bằng phương thức hiện có thế nào? |
| Xóa credential cuối | Ngăn bỏ MFA hoặc khóa ngoài ngoài ý định thế nào? |
| Người quản trị rời vai trò | Thu hồi quyền và xử lý credential/phiên theo phạm vi nào? |

Đăng ký, thay thế và xóa phương thức phải có kiểm toán và thông báo phù hợp. Nếu có kẻ chiếm phiên và thêm authenticator của họ, chỉ đổi mật khẩu có thể chưa xử lý hết đường truy cập đó.

## 6. Mọi đường đăng nhập phải cùng đáp ứng chính sách

Giả sử cổng quản trị có Browser flow riêng với MFA. Vẫn cần hỏi:

```text
Tài khoản có login qua IdP không?
Phiên SSO từ một client yếu hơn có được dùng lại không?
Có đường cấp token không tương tác nào gắn với người dùng không?
Reset/recovery có bỏ yêu cầu không?
Ứng dụng có xác minh ngữ cảnh cần thiết không?
```

Một flow có tên `admin-strong` không tự có bảo đảm mạnh. Cookie hoặc nhánh ALTERNATIVE có thể bỏ qua phần xác thực bổ sung nếu cấu trúc cho phép.

Nếu dùng broker, không coi việc login qua “IdP doanh nghiệp” là bằng chứng đã dùng MFA. Cần hợp đồng mức bảo đảm, kiểm tra kết quả và ánh xạ phù hợp, hoặc thực hiện bước bổ sung ở Keycloak theo thiết kế.

Với tài khoản nhạy cảm của ứng dụng, kiểm tra tới tài nguyên. Login mạnh không tự cấp quyền xuất dữ liệu mọi tenant. API vẫn phải xác minh issuer, đối tượng nhận, quyền và ngữ cảnh thích hợp theo giao thức và chính sách của nó.

```mermaid
flowchart LR
    A[Định danh đúng người] --> B[Đáp ứng yêu cầu xác thực]
    B --> C[Phiên còn hợp lệ và đủ mới]
    C --> D[Quyền đúng phạm vi]
    D --> E[Thực hiện hành động quản trị]
    E --> F[Kiểm toán và phát hiện bất thường]
```

Không bỏ một mắt xích vì mắt xích khác đã mạnh. MFA không bù cho quyền rộng ngoài nhiệm vụ; phân quyền đúng cũng không bù cho một quy trình recovery dễ bị chiếm.

## 7. Phiên quản trị và độ mới xác thực

Chính sách cần phân biệt:

| Loại giới hạn | Câu hỏi |
|---|---|
| Idle timeout | Phiên không hoạt động bao lâu thì không còn được chấp nhận? |
| Tuổi tối đa | Sau bao lâu phải tái xác thực dù vẫn đang hoạt động? |
| Độ mới cho hành động nhạy cảm | Bằng chứng hiện có còn đủ mới để thay credential hoặc cấu hình quan trọng không? |
| Tuổi token | API còn chấp nhận token đã cấp đến khi nào? |
| Offline access | Có được phép duy trì quyền sau logout tương tác không? |

NIST phân biệt timeout tổng thể với timeout không hoạt động và nhấn mạnh session không được xem là có mức bảo đảm cao hơn sự kiện xác thực tạo ra nó. Xem [Session Management](https://pages.nist.gov/800-63-4/sp800-63b/session/).

Chọn giá trị dựa trên rủi ro, kiểu công việc và khả năng gián đoạn. Không dùng một con số chung rồi giả định mọi lớp Keycloak, ứng dụng và API đều có cùng thời hạn.

Một access token mới có thể được tạo qua refresh từ phiên đã tồn tại. Vì vậy, thời điểm phát hành token không tự chứng minh quản trị viên vừa xác thực lại.

### Logout và thu hồi khi có sự cố

Khi nghi tài khoản quản trị bị chiếm, phải đánh giá cả session Keycloak, session ứng dụng, refresh/offline access và token đang được API chấp nhận. Xóa credential hoặc gỡ role không tự chứng minh mọi token cũ bị từ chối tức thì ở mọi API.

Đối với quyền nhạy cảm, cần có mục tiêu rõ về thời gian ngăn truy cập và cơ chế thực thi tương ứng. Nếu chỉ chờ access token hết hạn, phải biết và chấp nhận khoảng thời gian đó trong chính sách.

## 8. Tài khoản dịch vụ quản trị có chính sách riêng

Một pipeline gọi Admin REST API không phải người có thể chạm khóa hoặc nhập OTP mỗi lần chạy. Không giải quyết bằng cách để pipeline dùng mật khẩu của một quản trị viên con người và bỏ MFA cho tài khoản đó.

Cần dùng mô hình client/service account phù hợp, với:

- Danh tính riêng cho từng mục đích và môi trường.
- Quyền tối thiểu cho đúng loại tài nguyên/hành động.
- Phương thức xác thực client được hỗ trợ và phù hợp.
- Secret hoặc khóa được giữ trong kho bảo vệ, có chủ sở hữu và vòng đời.
- Token và thông tin truy cập không đi vào log, artifact hoặc browser người dùng.
- Quan sát hành vi và khả năng thu hồi khi job hoặc credential bị chiếm.

Không cấp quyền toàn realm chỉ để một job cập nhật một client. Nếu job cần quyền rộng trong một đợt chuyển đổi, mô tả thời hạn, phạm vi và cách gỡ quyền sau hoàn thành.

Tách job đọc báo cáo khỏi job thay đổi cấu hình danh tính nếu chúng có nhu cầu quyền khác nhau. Điều đó giúp giảm tác động khi một thành phần tự động hóa bị khai thác.

## 9. Đường quản trị và hostname không thay kiểm soát truy cập

Có thể sử dụng hostname quản trị riêng để tổ chức đường truy cập, chẳng hạn:

```text
SSO cho ứng dụng:    https://sso.example.com
Admin Console:      https://identity-admin.example.com
```

Tuy nhiên, `hostname-admin` không tự ngăn truy cập Admin REST API qua frontend URL. Keycloak yêu cầu dùng kiểm soát ở reverse proxy nếu muốn giới hạn đường này. Xem [Exposing the Administration Console on a separate hostname](https://www.keycloak.org/server/hostname).

Cần kiểm tra:

| Bề mặt | Mục tiêu kiểm soát |
|---|---|
| Admin Console | Chỉ những đường mạng và người dùng được phép tiếp cận |
| Admin REST API | Kiểm soát cả qua hostname quản trị lẫn frontend hoặc đường nội bộ |
| Endpoint xác thực realm quản trị | Phù hợp thiết kế truy cập, không vô tình để một đường công khai ngoài ý định |
| Truy cập trực tiếp node | Không vượt qua proxy và các giả định bảo vệ |
| Health/metrics | Chỉ lộ cho thành phần vận hành cần thiết |

Tài liệu reverse proxy Keycloak phân biệt cổng phục vụ UI/API với management interface cho health/metrics. Không coi cổng management là nơi duy nhất của Admin REST API, và không đưa toàn bộ management interface ra ngoài chỉ để Admin Console hoạt động. Xem [Configuring a reverse proxy](https://www.keycloak.org/server/reverseproxy).

VPN, mạng quản trị hoặc kiểm soát thiết bị có thể là lớp bổ sung. Chúng không thay MFA và quyền tối thiểu; ngược lại, MFA cũng không phải lý do bỏ giới hạn bề mặt quản trị.

## 10. Tài khoản khẩn cấp và khôi phục quyền quản trị

Tài khoản khẩn cấp phục vụ tình huống đường quản trị bình thường không dùng được. Nếu nó phụ thuộc đúng IdP, kho secret hoặc yếu tố đang gặp sự cố, kế hoạch khôi phục có thể tạo một vòng phụ thuộc.

Ví dụ cần phân tích:

```text
Muốn lấy secret khẩn cấp phải login IdP doanh nghiệp
IdP doanh nghiệp lại phụ thuộc hệ thống đang cần khôi phục
→ đường khẩn cấp không độc lập trong sự cố đó
```

Một thiết kế nên mô tả:

| Nội dung | Yêu cầu chính sách |
|---|---|
| Điều kiện kích hoạt | Những sự cố nào cho phép dùng đường khẩn cấp? |
| Người được dùng | Danh sách và trách nhiệm rõ ràng |
| Bảo vệ credential | Lưu trữ riêng, hạn chế truy cập và theo dõi việc lấy ra |
| Mức quyền và thời gian | Chỉ đủ để khôi phục theo quy trình |
| Cảnh báo | Mọi lần sử dụng tạo tín hiệu vận hành rõ |
| Sau sử dụng | Loại bỏ quyền tạm, thay credential liên quan và đánh giá sự kiện |
| Diễn tập | Kiểm tra khả năng dùng mà không gây thay đổi ngoài phạm vi |

Đường khẩn cấp không nên trở thành tài khoản dùng chung cho công việc hằng ngày. Tính sẵn sàng của recovery và khả năng kiểm soát quyền phải được đánh giá cùng nhau.

### Phân biệt bootstrap với recovery

Keycloak mô tả các tài khoản bootstrap là tạm thời, cần được xóa thủ công sau khi khôi phục truy cập quản trị an toàn. Các tùy chọn bootstrap tại startup chỉ tạo tài khoản trong lần khởi tạo khi master realm chưa tồn tại. Recovery có lệnh chuyên biệt và điều kiện vận hành riêng, gồm việc dừng các node trước khi dùng lệnh đó. Xem [Bootstrapping and recovering an admin account](https://www.keycloak.org/server/bootstrap-admin-recovery).

Vì vậy, không coi việc đặt lại biến môi trường bootstrap rồi restart là quy trình reset quản trị chung. Khi cần recovery, làm theo hướng dẫn của đúng phiên bản và xác định chính xác database/realm đang thao tác.

Không để tài khoản tạm tồn tại sau khi xử lý xong vì nghĩ nhãn “temporary” đồng nghĩa tự hết hạn hoặc tự xóa. Kế hoạch đóng sự cố phải có bước đọc lại trạng thái và xác nhận các quyền tạm đã được gỡ.

## 11. Vòng đời quyền đặc quyền

### Cấp quyền

Trước khi cấp, xác nhận người chịu trách nhiệm, nhiệm vụ, phạm vi, thời hạn và việc đáp ứng chính sách xác thực. Nếu người dùng cần MFA, enrollment và phương án dự phòng phải được xử lý trước khi sử dụng quyền nhạy cảm.

### Thay đổi nhiệm vụ

Khi chuyển nhóm hoặc vai trò, tính lại quyền hiệu lực. Không chỉ thêm role mới mà giữ mọi role cũ. Kiểm tra quyền qua nhóm, composite role, service account và quyền trực tiếp.

### Tạm nghỉ hoặc rời tổ chức

Gỡ quyền theo quy trình và xử lý session/token theo mục tiêu chặn truy cập. Đánh giá những secret hoặc khóa người đó từng có quyền đọc, không chỉ tài khoản mang tên họ.

### Rà soát định kỳ

Đối chiếu từng tài khoản với nhu cầu còn tồn tại. Đặc biệt xem tài khoản không hoạt động lâu, service account không còn job sử dụng và quyền tạm sau dự án.

Một hồ sơ quyền nên trả lời được:

```text
Ai đang có quyền?
Quyền có hiệu lực từ đâu?
Vì sao cần quyền đó?
Quyền dùng được trên đối tượng nào?
Đến khi nào cần rà soát hoặc thu hồi?
Lần cuối đã kiểm tra ca bị từ chối là khi nào?
```

## 12. Kiểm toán hành động và bảo vệ dữ liệu log

Những thay đổi cần quan sát gồm:

- Gán/gỡ role hoặc membership có quyền quản trị.
- Thêm, xóa hoặc thay credential và recovery.
- Sửa authentication flow, binding, MFA hoặc password policy.
- Thay cấu hình IdP, client, secret, mapper và các biên tin cậy liên quan.
- Tạo hoặc sử dụng tài khoản khẩn cấp và service account quản trị.
- Hành động có tác động lớn đến user, tenant hoặc dữ liệu.

Mỗi sự kiện cần gắn actor, realm, tài nguyên, thời điểm, hành động và kết quả. Không đưa password, OTP seed, recovery code, client secret hoặc token đầy đủ vào log.

Bảo vệ log khỏi việc người có quyền thay đổi hệ thống cũng dễ dàng xóa dấu vết của chính họ, theo mô hình vận hành của tổ chức. Cảnh báo cần có người nhận và cách xử lý; một dashboard không có quy trình phản ứng chưa phải kiểm soát hoàn chỉnh.

## 13. Chính sách mẫu cho ba nhóm tài khoản

Bảng sau là ví dụ tổ chức chính sách, không phải mặc định Keycloak:

| Nhóm | Xác thực | Quyền | Phiên và vòng đời |
|---|---|---|---|
| Quản trị nền tảng | Phương thức chống phishing đáp ứng policy, dự phòng được quản lý | Quyền rộng chỉ khi nhiệm vụ yêu cầu | Phiên được kiểm soát, rà soát chặt, recovery độc lập |
| Hỗ trợ tenant | MFA bắt buộc, xác minh đủ mới cho thay credential | Chỉ user/hành động trong phạm vi được giao | Kiểm thử chéo tenant, thu hồi khi đổi nhiệm vụ |
| Job đồng bộ cấu hình | Xác thực client phù hợp, secret/khóa trong kho bảo vệ | Chỉ tài nguyên và thao tác job cần | Token/vòng đời credential được quản lý, có chủ sở hữu |

Nếu một tài khoản vừa là người quản trị nền tảng vừa được dùng làm job, hãy tách trách nhiệm. Nếu một hỗ trợ viên cần một tác vụ vượt phạm vi, có quy trình cấp quyền đúng mục đích thay vì giữ thường trực mọi quyền.

Các tài khoản nghiệp vụ như người phê duyệt tài chính hoặc người xuất dữ liệu có thể không cần quyền Admin Console nhưng vẫn cần chính sách xác thực, phiên và recovery nghiêm ngặt. Đừng chỉ bảo vệ tài khoản quản trị Keycloak rồi bỏ qua những điểm tác động lớn trong ứng dụng.

## 14. Kiểm thử chính sách đặc quyền

| Ca thử | Điều cần chứng minh |
|---|---|
| Login mới của admin | Mọi yếu tố bắt buộc được đáp ứng |
| Có SSO từ client thông thường | Không vượt qua yêu cầu quản trị bằng phiên yếu hơn |
| User chưa đăng ký MFA | Không được dùng quyền nhạy cảm ngoài policy enrollment |
| Xóa yếu tố cuối | Không tự hạ tài khoản quản trị xuống xác thực yếu |
| Login qua IdP | Mức bảo đảm được xác minh hoặc bổ sung đúng thiết kế |
| Hỗ trợ viên thao tác đúng tenant | Được phép trong phạm vi giao |
| Hỗ trợ viên thao tác tenant khác hoặc tự gán quyền | Bị từ chối ở UI và API |
| Tài khoản có role rộng cùng permission chi tiết | Không nhầm permission là cơ chế thu hẹp role rộng |
| Job gọi thao tác ngoài nhiệm vụ | Bị từ chối |
| Đường frontend gọi Admin API | Đúng kiểm soát mạng và quyền, không chỉ hostname quản trị |
| Mất authenticator/IdP lỗi | Recovery hoạt động theo quy trình, có kiểm toán |
| Thu hồi quyền hoặc xử lý sự cố | Session, refresh/offline và API được chặn theo mục tiêu đã công bố |
| Kết thúc recovery | Tài khoản và quyền tạm đã bị loại bỏ |

Ghi rõ phiên bản Keycloak, cấu hình liên quan và phạm vi kiểm thử. Những tính năng permission hoặc recovery thay đổi theo phiên bản cần được kiểm tra khi nâng cấp, không chỉ khi tạo tài khoản lần đầu.

## 15. Bài tập tình huống

Một đội cấp `realm-admin` cho mọi hỗ trợ viên, rồi tạo permission chi tiết để họ chỉ quản lý user của một tenant. MFA chỉ được yêu cầu nếu user đã cấu hình OTP. Đội cũng đặt `hostname-admin` riêng và cho rằng Admin API không còn truy cập qua hostname SSO. Tài khoản bootstrap được giữ để dùng khi cần.

Hãy chỉ ra các giả định cần sửa.

Một lời giải phù hợp là role rộng không tự bị thu hẹp bởi fine-grained permission như đội đang mong đợi; phải thiết kế quyền ủy quyền đúng phạm vi. Điều kiện chỉ áp dụng MFA cho người đã cấu hình không bảo đảm MFA bắt buộc. `hostname-admin` không tự chặn Admin REST API qua frontend URL. Tài khoản bootstrap tạm cần được xử lý theo vòng đời recovery, không để thành một đường quản trị hằng ngày không được kiểm soát.

Sau khi sửa thiết kế, kiểm thử cả login có SSO, user chưa enrollment, yêu cầu API ngoài tenant và quy trình khẩn cấp. Chính sách đạt yêu cầu khi quyền, xác thực, đường truy cập và recovery cùng thể hiện đúng phạm vi đã cam kết.