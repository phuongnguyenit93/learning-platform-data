# Kiểm tra khả năng truy cập, tài khoản, quyền và dữ liệu

Một đợt kiểm thử chỉ nên bắt đầu khi người thực thi và test runner có thể truy cập đúng hệ thống, sử dụng đúng tài khoản, được cấp đúng quyền và làm việc với bộ dữ liệu đã chuẩn bị. Thiếu một trong các điều kiện này có thể khiến test thất bại trước khi chạm đến chức năng cần kiểm tra, tạo ra kết quả BLOCKED hoặc làm sai lệch kết luận về chất lượng sản phẩm.

Kiểm tra đầu vào là hoạt động xác nhận các điều kiện tiên quyết trước và trong khi thực thi. Hoạt động này cần có tiêu chí rõ ràng, bằng chứng có thể truy vết và người chịu trách nhiệm xử lý khi điều kiện không đạt. Phạm vi kiểm tra bao gồm đường truy cập đến môi trường, trạng thái tài khoản, xác thực, phân quyền, dữ liệu kiểm thử và khả năng cô lập dữ liệu giữa các lần chạy.

## 1. Mục tiêu và phạm vi kiểm tra đầu vào

Mục tiêu là xác nhận rằng một test case có thể được thực thi trong điều kiện dự kiến và kết quả của nó phản ánh hành vi của hệ thống. Việc chuẩn bị cần xem xét cả người kiểm thử và danh tính mà công cụ tự động sử dụng. Một người có thể đăng nhập được bằng tài khoản cá nhân trong khi runner dùng service account lại thiếu quyền; ngược lại, runner có quyền nhưng người nhận kết quả không thể truy cập bằng chứng.

Bốn nhóm điều kiện chính:

1. **Khả năng truy cập:** máy trạm, runner hoặc container có thể phân giải tên miền, kết nối mạng và truy cập đúng endpoint của môi trường.
2. **Tài khoản và xác thực:** tài khoản tồn tại, đang hoạt động, đúng môi trường, đáp ứng phương thức xác thực và chưa hết hạn hoặc bị khóa.
3. **Quyền:** tài khoản được cấp đúng vai trò, phạm vi tài nguyên và thao tác cần thiết; đồng thời bị từ chối ở những thao tác không được phép.
4. **Dữ liệu:** dữ liệu có đủ, đúng phiên bản, đúng trạng thái, nhất quán, an toàn và có thể tái tạo hoặc làm sạch theo kế hoạch.

Các điều kiện này liên kết với nhau. Ví dụ, một yêu cầu API có thể đến được máy chủ nhưng trả về 401 vì token không hợp lệ; token hợp lệ có thể nhận 403 vì thiếu quyền; tài khoản đủ quyền vẫn có thể nhận kết quả sai vì bản ghi kiểm thử chưa được nạp. Do đó, cần xác định rõ lớp nào đang thất bại trước khi phân loại nguyên nhân.

Phạm vi kiểm tra phải phù hợp với loại kiểm thử. Kiểm thử giao diện cần xác nhận trình duyệt, phiên đăng nhập, cookie và quyền truy cập của người dùng. Kiểm thử API cần xác nhận token, client, scope, endpoint và dữ liệu. Kiểm thử tích hợp cần xác nhận cả danh tính của dịch vụ gọi lẫn dịch vụ nhận. Kiểm thử cơ sở dữ liệu cần xác nhận kết nối, schema, quyền đọc/ghi và cơ chế hoàn nguyên dữ liệu.

## 2. Lập ma trận điều kiện tiên quyết

Trước khi chạy, lập ma trận cho từng nhóm test hoặc từng test case quan trọng. Ma trận làm rõ điều kiện cần có, cách kiểm tra, bằng chứng và người phụ trách.

| Nhóm | Điều kiện cần xác nhận | Bằng chứng phù hợp |
|---|---|---|
| Môi trường | Đúng URL, môi trường, DNS, mạng, TLS và endpoint phụ thuộc | Kết quả health check, thông tin endpoint, log kết nối |
| Danh tính | Đúng tài khoản người dùng hoặc service account | Account ID đã che thông tin nhạy cảm, trạng thái tài khoản |
| Xác thực | Đăng nhập hoặc cấp token thành công theo cơ chế dự kiến | Kết quả xác thực đã loại bỏ token và secret |
| Phân quyền | Vai trò và scope đáp ứng thao tác cần kiểm tra | Ma trận role-permission, kết quả kiểm tra dương tính và âm tính |
| Dữ liệu | Dataset, fixture, schema và trạng thái bản ghi đúng | Dataset version, số lượng bản ghi, truy vấn kiểm tra đã kiểm soát |
| Cô lập | Dữ liệu của test này không xung đột test khác | Namespace, tenant, run ID hoặc mã dữ liệu riêng |
| Khôi phục | Có thể reset, rollback hoặc dọn dữ liệu theo kế hoạch | Kết quả seed, snapshot, transaction hoặc cleanup log |

Ma trận nên chỉ rõ điều kiện bắt buộc và điều kiện tùy chọn. Ví dụ, một test case chỉ đọc có thể không cần quyền ghi vào cơ sở dữ liệu; một test case kiểm tra luồng cấp quyền cần tài khoản quản trị kiểm thử được phê duyệt. Không nên cấp rộng quyền chỉ để mọi test case chạy thuận tiện.

Một mục điều kiện tiên quyết nên có ít nhất các trường:

- Mã điều kiện và mô tả.
- Test suite hoặc test case chịu ảnh hưởng.
- Môi trường và danh tính sử dụng.
- Giá trị kỳ vọng hoặc tiêu chí đạt.
- Cách xác minh và vị trí lưu bằng chứng.
- Chủ sở hữu cung cấp điều kiện.
- Thời điểm kiểm tra và thời hạn hiệu lực.
- Trạng thái: READY, NOT READY, BLOCKED hoặc EXPIRED.

Điều kiện có thể hết hiệu lực. Một token vừa kiểm tra thành công có thể hết hạn trước khi chạy suite dài; một tài khoản có thể bị khóa sau nhiều lần đăng nhập sai; dữ liệu có thể bị job khác thay đổi. Vì vậy, ghi thời điểm xác minh và thực hiện lại các kiểm tra có tính thời hạn ngay trước lần chạy.

## 3. Kiểm tra khả năng truy cập môi trường

### 3.1. Xác nhận đúng môi trường và endpoint

Đối chiếu URL hoặc hostname với cấu hình của test run. Phân biệt rõ development, test, staging và production; tránh dùng nhầm endpoint hoặc dữ liệu giữa các môi trường. Nếu hệ thống có nhiều vùng, cluster hoặc tenant, cần ghi rõ vùng và định danh tương ứng.

Kiểm tra lần lượt:

1. Máy chạy test có thể phân giải hostname bằng DNS.
2. Đường mạng, VPN, proxy, firewall hoặc allowlist cho phép kết nối.
3. Cổng và giao thức đúng với cấu hình.
4. Chứng chỉ TLS còn hiệu lực và hostname khớp.
5. Endpoint health hoặc readiness phản hồi theo hợp đồng.
6. Các dịch vụ phụ thuộc cần cho test case cũng sẵn sàng.

Health check thành công chỉ chứng minh một endpoint hoặc thành phần đáp ứng phép kiểm tra đó. Nó không chứng minh toàn bộ nghiệp vụ, cơ sở dữ liệu, hàng đợi hoặc dịch vụ phụ thuộc đều hoạt động. Cần phân biệt liveness (tiến trình còn hoạt động) với readiness (thành phần sẵn sàng nhận công việc).

Ví dụ, có thể kiểm tra endpoint health của môi trường bằng một yêu cầu HTTP không mang thông tin xác thực nếu endpoint được thiết kế công khai:

~~~bash
curl -i https://test.example.invalid/health
~~~

Tên miền trong ví dụ là địa chỉ minh họa. Trong dự án thực tế, lấy URL từ cấu hình môi trường đã được phê duyệt. Không đưa token hoặc mật khẩu vào dòng lệnh, lịch sử shell hay log pipeline.

### 3.2. Phân biệt lỗi kết nối và lỗi ứng dụng

| Dấu hiệu | Khả năng cần kiểm tra |
|---|---|
| DNS không phân giải | Hostname, DNS resolver, VPN hoặc cấu hình mạng |
| Connection refused | Dịch vụ chưa lắng nghe, sai cổng hoặc tiến trình chưa sẵn sàng |
| Timeout | Firewall, route mạng, quá tải, dịch vụ phụ thuộc hoặc timeout cấu hình |
| Lỗi chứng chỉ TLS | Chứng chỉ hết hạn, CA không tin cậy, hostname không khớp hoặc proxy TLS |
| HTTP 401 | Thiếu hoặc sai thông tin xác thực, token hết hạn hoặc audience không phù hợp |
| HTTP 403 | Danh tính đã được nhận diện nhưng không có quyền thực hiện thao tác |
| HTTP 404 | Sai đường dẫn, tài nguyên không tồn tại hoặc hệ thống cố ý che giấu tài nguyên không được phép truy cập |
| HTTP 429 | Vượt giới hạn tốc độ hoặc hạn mức |
| HTTP 5xx | Lỗi máy chủ hoặc dịch vụ phụ thuộc; cần đối chiếu correlation ID và log |

Không kết luận lỗi sản phẩm chỉ từ một mã HTTP. Cần kiểm tra hợp đồng API, log phía máy chủ, danh tính gọi, thời điểm và điều kiện môi trường. Một phản hồi 404 có thể là kết quả bảo mật được thiết kế có chủ đích; một phản hồi 500 có thể xuất phát từ dữ liệu seed không hợp lệ.

### 3.3. Kiểm tra các phụ thuộc

Với hệ thống phân tán, lập danh sách các phụ thuộc thực sự cần cho test suite: identity provider, API gateway, cơ sở dữ liệu, cache, message broker, object storage hoặc dịch vụ ngoài. Kiểm tra theo mức độ cần thiết, không biến preflight thành một đợt kiểm thử toàn bộ hệ thống.

Với mỗi phụ thuộc, ghi endpoint hoặc định danh dịch vụ, cách kiểm tra readiness, timeout dự kiến và chủ sở hữu. Nếu phụ thuộc không sẵn sàng, đánh dấu test bị ảnh hưởng là BLOCKED và cung cấp bằng chứng; không gán FAIL cho chức năng chưa được thực thi.

## 4. Kiểm tra tài khoản và xác thực

### 4.1. Xác định đúng danh tính

Tài khoản dùng trong kiểm thử có thể là:

- Tài khoản cá nhân của tester để kiểm tra trải nghiệm và quyền người dùng.
- Tài khoản kiểm thử chuyên biệt đại diện cho một vai trò nghiệp vụ.
- Service account dùng bởi CI runner hoặc tiến trình tự động.
- Client identity dùng trong giao tiếp service-to-service.
- Tài khoản quản trị kiểm thử có phạm vi giới hạn để chuẩn bị dữ liệu hoặc cấu hình.

Mỗi tài khoản cần có mục đích, chủ sở hữu, môi trường được phép sử dụng và thời hạn. Không dùng chung một tài khoản quản trị cho toàn bộ suite nếu điều đó làm mất khả năng truy vết hoặc khiến các test case ghi đè trạng thái của nhau.

Kiểm tra tối thiểu:

- Tài khoản hoặc client ID tồn tại trong đúng identity provider.
- Trạng thái là active và không bị khóa, đình chỉ hoặc vô hiệu hóa.
- Tài khoản chưa hết hạn; mật khẩu, chứng chỉ hoặc credential còn hiệu lực.
- Tài khoản được liên kết với đúng tenant, nhóm hoặc tổ chức.
- Các điều kiện MFA, đăng nhập tương tác hoặc chính sách thiết bị phù hợp với cách chạy.
- Service account có thể được runner sử dụng trong đúng môi trường.
- Hạn mức, license hoặc quota cần thiết vẫn còn.

Không ghi mật khẩu, private key, access token, refresh token, cookie phiên hoặc secret vào file cấu hình được commit. Lưu credential trong secret manager hoặc cơ chế bảo mật của CI; chỉ tham chiếu tên secret và phiên bản. Log cần che hoặc loại bỏ giá trị nhạy cảm.

### 4.2. Kiểm tra luồng xác thực

Xác thực (authentication) trả lời câu hỏi “đây là danh tính nào?”. Tùy hệ thống, luồng có thể dùng mật khẩu, MFA, session cookie, OAuth/OIDC, client certificate hoặc service token.

Đối với mỗi luồng, xác nhận:

1. Cơ chế xác thực được cấu hình đúng cho môi trường.
2. Danh tính được cấp token hoặc phiên đăng nhập thành công.
3. Token có issuer, audience, thời hạn và scope phù hợp.
4. Hệ thống xử lý đúng token hết hạn, bị thu hồi hoặc sai chữ ký.
5. Phiên đăng nhập được kết thúc hoặc thu hồi theo yêu cầu.
6. Log và bằng chứng không để lộ credential.

Một token hợp lệ về chữ ký nhưng có audience không đúng vẫn có thể bị từ chối. Một session đã tạo thành công không đồng nghĩa người dùng được phép truy cập mọi tài nguyên.

Nếu kiểm thử MFA, xác định trước cách cung cấp yếu tố thứ hai trong môi trường tự động được phê duyệt. Không vô hiệu hóa chính sách bảo mật chỉ để test chạy thuận tiện. Nếu bước MFA cần thao tác của con người, ghi rõ điều kiện đó và phân loại các test phụ thuộc là BLOCKED khi chưa có người thực hiện.

### 4.3. Trạng thái và vòng đời tài khoản

Tài khoản kiểm thử cần phản ánh các trạng thái nghiệp vụ mà sản phẩm hỗ trợ, chẳng hạn active, pending verification, locked, disabled, expired hoặc password reset required. Các trạng thái này có thể là đối tượng của test case; vì vậy phải phân biệt tài khoản precondition bị lỗi ngoài ý muốn với trạng thái mà test chủ đích cần xác minh.

Ví dụ:

| Mục đích test | Trạng thái tài khoản đầu vào | Kết quả cần kiểm tra |
|---|---|---|
| Đăng nhập bình thường | Active | Đăng nhập thành công theo chính sách |
| Tài khoản chưa xác minh | Pending verification | Hệ thống yêu cầu xác minh hoặc giới hạn chức năng đúng quy định |
| Tài khoản bị khóa | Locked | Không cho đăng nhập và trả thông báo phù hợp |
| Tài khoản hết hạn | Expired | Từ chối hoặc yêu cầu gia hạn theo chính sách |
| Tài khoản bị vô hiệu hóa | Disabled | Không cho tạo phiên mới |
| Phiên hết hạn | Đã đăng nhập, session hết hạn | Yêu cầu xác thực lại và không chấp nhận thao tác cũ |

Tạo dữ liệu cho các trạng thái này theo fixture hoặc API quản trị kiểm thử được kiểm soát. Không thay đổi trạng thái tài khoản của người dùng thật để phục vụ test.

## 5. Kiểm tra quyền và phạm vi truy cập

### 5.1. Phân biệt xác thực và phân quyền

Phân quyền (authorization) trả lời câu hỏi “danh tính này được phép làm gì trên tài nguyên nào?”. Người dùng đã xác thực vẫn có thể bị từ chối nếu thiếu quyền.

Cần xác định ba yếu tố:

- **Principal:** người dùng, service account hoặc client đang gọi.
- **Action:** thao tác như read, create, update, delete, approve hoặc export.
- **Resource và scope:** tài nguyên, tenant, project, bản ghi hoặc phạm vi dữ liệu mà thao tác áp dụng.

Quyền có thể đến từ role, group, permission trực tiếp, policy, scope hoặc quan hệ sở hữu tài nguyên. Cần ghi rõ cơ chế thực tế của hệ thống và không suy luận rằng hai vai trò có tên gần giống nhau thì có cùng quyền.

### 5.2. Lập ma trận role-permission

Một ma trận đơn giản giúp xác nhận tài khoản được chuẩn bị đúng:

| Vai trò kiểm thử | Xem dữ liệu | Tạo dữ liệu | Sửa dữ liệu | Xóa dữ liệu | Phê duyệt |
|---|---:|---:|---:|---:|---:|
| Viewer | Có | Không | Không | Không | Không |
| Operator | Có | Có | Có trong phạm vi | Không | Không |
| Approver | Có | Theo quy trình | Theo quy trình | Không | Có |
| Administrator kiểm thử | Theo phạm vi được cấp | Có | Có | Có trong môi trường test | Theo chính sách |

Bảng chỉ là ví dụ minh họa. Ma trận thực tế phải lấy từ yêu cầu và chính sách quyền của sản phẩm. Ghi rõ quyền theo tenant, project hoặc tài nguyên khi có phân vùng dữ liệu.

### 5.3. Kiểm tra dương tính và âm tính

Mỗi quyền quan trọng cần được kiểm tra theo cả hai hướng:

- **Dương tính:** danh tính có quyền thực hiện thao tác hợp lệ trên tài nguyên thuộc phạm vi được cấp.
- **Âm tính:** danh tính không có quyền bị từ chối khi thực hiện thao tác ngoài phạm vi.

Ví dụ, một Operator có thể xem và cập nhật đơn hàng thuộc tenant của mình nhưng không được đọc hoặc cập nhật đơn hàng của tenant khác. Test chỉ xác nhận thao tác hợp lệ là chưa đủ; cần kiểm tra ranh giới tenant để phát hiện lỗi truy cập chéo.

Các nhóm test quyền thường bao gồm:

1. Quyền theo vai trò: mỗi role chỉ thực hiện các action được quy định.
2. Quyền theo tài nguyên: người dùng chỉ truy cập tài nguyên được cấp hoặc sở hữu.
3. Cô lập tenant: không đọc, sửa hoặc xóa dữ liệu của tenant khác.
4. Phân quyền theo trạng thái: thao tác bị giới hạn khi tài nguyên ở trạng thái không phù hợp.
5. Thay đổi quyền: quyền mới có hiệu lực đúng thời điểm; quyền đã thu hồi không tiếp tục được sử dụng ngoài thời hạn phiên hoặc cache được thiết kế.
6. Quyền của service identity: dịch vụ chỉ gọi được API và tài nguyên cần thiết.

Không chỉ kiểm tra giao diện có ẩn nút hay không. Quyền phải được thực thi ở phía máy chủ hoặc lớp kiểm soát tương ứng. Gọi trực tiếp API trong test âm tính giúp xác nhận việc ẩn thành phần giao diện không phải là lớp bảo vệ duy nhất.

### 5.4. Nguyên tắc cấp quyền tối thiểu

Tài khoản và runner chỉ nên có quyền tối thiểu cần thiết cho nhiệm vụ. Tách tài khoản đọc dữ liệu, chạy test, seed dữ liệu và quản trị khi ranh giới trách nhiệm yêu cầu. Quyền ghi hoặc xóa chỉ cấp cho suite cần thao tác đó và giới hạn vào namespace hoặc tenant kiểm thử.

Khi một test cần quyền cao, ghi rõ lý do, phạm vi, người phê duyệt, thời hạn và cách thu hồi. Tránh khắc phục lỗi 403 bằng cách cấp quyền Administrator cho mọi tài khoản; việc đó có thể làm test pass nhưng che mất lỗi cấu hình quyền và khiến các test bảo mật mất ý nghĩa.

## 6. Chuẩn bị và xác minh dữ liệu kiểm thử

### 6.1. Xác định nguồn và phiên bản dữ liệu

Dữ liệu kiểm thử có thể đến từ fixture được quản lý trong repository, script seed, snapshot đã làm sạch, data factory hoặc API chuẩn bị dữ liệu. Mỗi bộ dữ liệu cần có mã phiên bản hoặc định danh để biết chính xác test run đã sử dụng dữ liệu nào.

Ghi lại:

- Dataset ID hoặc fixture version.
- Nguồn tạo dữ liệu và thời điểm nạp.
- Schema hoặc phiên bản migration tương ứng.
- Số lượng bản ghi theo nhóm cần kiểm tra.
- Mã định danh của các bản ghi trọng yếu.
- Quan hệ khóa ngoại và trạng thái nghiệp vụ.
- Quy tắc reset, cleanup hoặc lưu giữ.
- Người hoặc pipeline sở hữu dữ liệu.

Không dựa vào tên hiển thị dễ trùng như “Test User” để tìm bản ghi. Dùng mã định danh ổn định, có namespace hoặc tiền tố theo run để tránh test thao tác nhầm dữ liệu.

### 6.2. Kiểm tra chất lượng và trạng thái dữ liệu

Trước khi chạy, xác nhận dữ liệu đáp ứng các điều kiện:

- Có đủ bản ghi cho mọi nhánh kiểm thử.
- Kiểu dữ liệu, định dạng, quan hệ và ràng buộc hợp lệ.
- Trạng thái bản ghi khớp với tiền điều kiện của test case.
- Dữ liệu tham chiếu như danh mục, tỷ giá, cấu hình hoặc bảng mã đã sẵn sàng.
- Thời gian, múi giờ, ngày hết hạn và dữ liệu theo lịch phù hợp với thời điểm chạy.
- Không có bản ghi trùng hoặc dữ liệu cũ làm thay đổi kết quả.
- Dữ liệu được phân tách theo tenant, suite hoặc run nếu chạy song song.

Một truy vấn kiểm tra số lượng hoặc trạng thái có thể giúp xác nhận seed đã hoàn tất. Tuy nhiên, cần dùng truy vấn chỉ đọc hoặc công cụ quản trị được phê duyệt; không sửa dữ liệu trực tiếp bằng thao tác ngoài quy trình vì có thể làm mất khả năng tái lập.

### 6.3. Bảo vệ dữ liệu thật và dữ liệu nhạy cảm

Ưu tiên dữ liệu tổng hợp (synthetic data) cho kiểm thử. Nếu cần dùng dữ liệu có nguồn gốc từ môi trường thật, phải có cơ sở sử dụng, quyền truy cập và biện pháp giảm thiểu phù hợp. Che hoặc giả danh hóa các trường nhận diện, loại bỏ thông tin không cần thiết và giới hạn quyền truy cập vào dataset.

Không sao chép dữ liệu production sang môi trường test một cách tùy tiện. Không đưa thông tin cá nhân, thông tin thanh toán, credential hoặc bí mật vào fixture, log, ảnh chụp màn hình hay artifact công khai. Bản dữ liệu đã che vẫn cần được đánh giá khả năng tái nhận diện và tuân theo chính sách lưu trữ của tổ chức.

### 6.4. Tính cô lập và khả năng tái lập

Khi test chạy song song, mỗi worker nên dùng dữ liệu riêng hoặc cơ chế khóa phù hợp. Nếu nhiều test cùng sửa một bản ghi, kết quả có thể phụ thuộc vào thứ tự chạy. Các cách cô lập thường dùng:

- Namespace hoặc tenant riêng cho mỗi run.
- Tiền tố ID chứa Run ID hoặc worker ID.
- Fixture độc lập theo test case.
- Transaction rollback cho kiểm thử có thể chạy trong transaction.
- Snapshot hoặc database schema riêng cho suite.
- Cơ chế khóa khi tài nguyên không thể phân chia.

Dữ liệu cần được tạo từ trạng thái ban đầu xác định. Nếu test chỉ pass khi chạy sau một test khác, suite có phụ thuộc thứ tự và cần được điều tra. Kiểm tra tính độc lập bằng cách chạy test riêng lẻ và theo thứ tự khác nhau trong môi trường an toàn.

### 6.5. Reset và cleanup

Làm rõ dữ liệu nào được tạo, cập nhật và xóa sau test. Cleanup cần an toàn khi chạy lại nhiều lần (idempotent) và giới hạn trong namespace của lần chạy. Nếu test thất bại giữa chừng, vẫn phải có cơ chế dọn dữ liệu tạm hoặc ghi nhận phần cần xử lý thủ công.

Với thao tác có tác động lớn, dùng dữ liệu giả lập và môi trường riêng. Không chạy lệnh xóa diện rộng hoặc reset cơ sở dữ liệu dùng chung khi chưa xác nhận phạm vi, snapshot và quy trình khôi phục. Kết quả cleanup cần được ghi vào log để người vận hành biết dữ liệu đã được xử lý đến đâu.

## 7. Kiểm tra đầu vào theo loại kiểm thử

| Loại kiểm thử | Truy cập và tài khoản | Quyền | Dữ liệu |
|---|---|---|---|
| UI/E2E | Trình duyệt, URL, session, MFA nếu áp dụng | Role của người dùng và quyền theo màn hình, tài nguyên | Tài khoản, fixture, trạng thái giao diện và dữ liệu liên quan |
| API | DNS, gateway, endpoint, token hoặc client certificate | Scope, action, tenant và quyền của client | Request payload, ID tài nguyên, dữ liệu tham chiếu |
| Integration | Kết nối giữa các dịch vụ và credential của từng bên | Quyền gọi API, queue, storage hoặc database | Message, correlation ID, dữ liệu đồng bộ |
| Database | Host, port, TLS, schema và kết nối | Quyền SELECT/INSERT/UPDATE/DELETE theo nhu cầu | Schema version, fixture, khóa ngoại và trạng thái transaction |
| Performance | Runner, network path, endpoint và danh tính tải | Hạn mức, quota và quyền thực hiện luồng | Dataset đủ đại diện, có thể tái tạo và không gây ảnh hưởng dữ liệu thật |
| Security/authorization | Môi trường test cô lập và danh tính theo kịch bản | Ma trận quyền dương tính, âm tính và ranh giới tenant | Tài khoản nhiều vai trò, tài nguyên thuộc và ngoài phạm vi |

Đối với kiểm thử hiệu năng, cần xác nhận tài khoản và quota đủ cho tải dự kiến, đồng thời có giới hạn để tránh ảnh hưởng hệ thống dùng chung. Với kiểm thử bảo mật, chỉ sử dụng môi trường và tài khoản được phê duyệt; các test âm tính phải có dữ liệu và tài nguyên giả lập.

## 8. Quy trình preflight trước khi thực thi

### Bước 1: Xác nhận phạm vi và danh tính

Đọc kế hoạch test để xác định test case, môi trường, role, service account, dataset và phụ thuộc. Kiểm tra người chạy và runner đang dùng đúng danh tính. Ghi Run ID để mọi kiểm tra và bằng chứng có thể liên kết.

### Bước 2: Kiểm tra kết nối

Xác nhận hostname, endpoint, giao thức, TLS, health/readiness và các phụ thuộc cần thiết. Nếu thất bại, lưu thông tin lỗi kết nối, thời điểm và môi trường để nhóm hạ tầng điều tra.

### Bước 3: Kiểm tra tài khoản và xác thực

Xác nhận tài khoản active, chưa hết hạn, đúng tenant, có credential hợp lệ và runner truy xuất secret qua cơ chế được phê duyệt. Kiểm tra token hoặc session bằng một thao tác tối thiểu phù hợp, không ghi credential vào bằng chứng.

### Bước 4: Kiểm tra quyền

Đối chiếu role-permission với test case. Thực hiện các kiểm tra dương tính và âm tính cần thiết. Xác nhận quyền của service account và quyền truy cập vào tài nguyên, không chỉ quyền của tester.

### Bước 5: Kiểm tra dữ liệu

Xác nhận dataset version, schema, số lượng, trạng thái, tính nhất quán, phân vùng và khả năng reset. Kiểm tra không có xung đột với run khác và dữ liệu nhạy cảm được xử lý đúng quy định.

### Bước 6: Ghi kết quả preflight

Mỗi điều kiện ghi READY, NOT READY, BLOCKED hoặc EXPIRED, kèm bằng chứng, thời điểm và chủ sở hữu. Chỉ khởi chạy test phụ thuộc khi các điều kiện bắt buộc đã đạt. Nếu một điều kiện không đạt, xác định rõ tập test bị ảnh hưởng thay vì đánh dấu toàn bộ suite thất bại.

### Bước 7: Xác minh lại điều kiện có thời hạn

Ngay trước khi chạy, kiểm tra lại token, session, tài khoản, trạng thái dịch vụ và dữ liệu dễ thay đổi. Với suite dài, có thể cần theo dõi thời hạn credential hoặc tính sẵn sàng của phụ thuộc trong quá trình thực thi.

## 9. Phân loại và xử lý khi điều kiện đầu vào không đạt

Không phải mọi lỗi xuất hiện trong preflight đều là lỗi của sản phẩm. Dùng phân loại nhất quán để chuyển đúng nhóm xử lý:

| Tình huống | Phân loại gợi ý | Hành động tiếp theo |
|---|---|---|
| Runner không truy cập được endpoint | BLOCKED - môi trường/mạng | Kiểm tra DNS, VPN, firewall, route và trạng thái dịch vụ |
| Tài khoản bị khóa ngoài dự kiến | BLOCKED - tài khoản | Xác minh chính sách khóa, chủ sở hữu và quy trình mở khóa |
| Token hết hạn hoặc sai audience | BLOCKED - xác thực/cấu hình | Cấp lại credential qua secret manager và xác minh cấu hình |
| Role thiếu quyền theo kế hoạch | BLOCKED - phân quyền/cấu hình | Đối chiếu ma trận quyền, yêu cầu cấp quyền tối thiểu |
| Test âm tính bị cho phép truy cập trái phép | FAIL - hành vi bảo mật | Lưu bằng chứng, mở defect và đánh giá phạm vi ảnh hưởng |
| Dataset thiếu bản ghi bắt buộc | BLOCKED - dữ liệu | Nạp lại fixture hoặc sửa bước chuẩn bị dữ liệu |
| Dữ liệu sai trạng thái do lỗi ứng dụng | Có thể là FAIL | Xác minh nguồn tạo trạng thái, tái hiện và liên kết defect |
| Dataset bị test khác ghi đè | BLOCKED hoặc FLAKY - cô lập | Điều tra chia sẻ dữ liệu, thứ tự chạy và cơ chế khóa |
| Dịch vụ phụ thuộc chưa readiness | BLOCKED - phụ thuộc | Chờ hoặc chuyển chủ sở hữu dịch vụ xử lý |

Điểm quan trọng là phân biệt lỗi điều kiện tiên quyết với hành vi đang được kiểm thử. Nếu mục tiêu của test case là xác minh hệ thống từ chối tài khoản bị khóa, phản hồi từ chối đúng chính sách là PASS. Nếu tài khoản bị khóa ngoài ý muốn khiến một test đăng nhập bình thường không thể chạy, đó là BLOCKED.

Khi điều kiện không đạt:

1. Dừng hoặc bỏ qua có kiểm soát các test phụ thuộc vào điều kiện đó.
2. Lưu Run ID, test case bị ảnh hưởng, thời điểm, thông báo và bằng chứng đã che dữ liệu nhạy cảm.
3. Phân loại nguyên nhân sơ bộ và chuyển đến đúng chủ sở hữu.
4. Ghi rõ phạm vi không được kiểm chứng và tác động đến tiêu chí thoát.
5. Chỉ chạy lại sau khi điều kiện được khôi phục và preflight được xác minh lại.

Không sửa kết quả lịch sử từ BLOCKED thành PASS sau khi môi trường được khôi phục. Lần chạy mới cần có Run ID mới để giữ được lịch sử và điều kiện thực tế của từng lần thực thi.

## 10. Tự động hóa kiểm tra đầu vào trong CI/CD

Có thể đặt preflight thành các job hoặc stage trước khi chạy suite. Mỗi bước nên có đầu ra máy đọc được và log đủ để điều tra.

Một pipeline mẫu:

~~~text
Prepare run context
        |
        v
Validate environment and endpoints
        |
        v
Validate runner identity and secrets
        |
        v
Validate account and authentication
        |
        v
Validate role and resource permissions
        |
        v
Provision and verify test data
        |
        v
Run selected test suites
        |
        v
Collect evidence and publish results
~~~

Tùy kiến trúc, các bước xác thực có thể dùng endpoint kiểm tra chuyên biệt, token thử có scope tối thiểu hoặc thao tác đọc an toàn. Không nên thực hiện thao tác ghi/xóa chỉ để kiểm tra kết nối nếu có thể xác minh bằng phương pháp ít tác động hơn.

Thiết kế job preflight cần lưu ý:

- **Fail fast:** dừng sớm khi điều kiện bắt buộc không đạt để tránh tạo hàng loạt lỗi giả.
- **Scope rõ ràng:** chỉ chặn các suite phụ thuộc vào điều kiện lỗi; suite độc lập vẫn có thể chạy nếu chính sách cho phép.
- **Secret handling:** lấy secret từ kho bảo mật, giới hạn quyền đọc, che log và không lưu vào artifact.
- **Timeout và retry:** có giới hạn, phân biệt lỗi tạm thời với lỗi cấu hình; không retry vô hạn.
- **Readiness:** kiểm tra trạng thái sẵn sàng của dịch vụ thay vì chỉ kiểm tra tiến trình đang chạy.
- **Data lifecycle:** seed theo run, xác minh sau seed và cleanup theo namespace.
- **Auditability:** ghi Run ID, dataset version, account alias, role và kết quả preflight.
- **Least privilege:** quyền của job preflight chỉ đủ để kiểm tra các điều kiện được giao.

Không đưa mật khẩu hoặc token trực tiếp vào tham số command line vì có thể xuất hiện trong process list hoặc log. Ưu tiên secret injection qua cơ chế của runner và thư viện credential phù hợp. Các biến môi trường cũng cần được bảo vệ khỏi việc dump toàn bộ môi trường vào log.

## 11. Ví dụ: chuẩn bị một bộ test quản lý đơn hàng

Giả sử suite kiểm tra việc xem, cập nhật và phê duyệt đơn hàng trong môi trường test. Có ba vai trò: Viewer, Operator và Approver. Dataset có hai tenant để kiểm tra ranh giới truy cập.

Các điều kiện chuẩn bị:

| Hạng mục | Giá trị dự kiến |
|---|---|
| Môi trường | Staging test được chỉ định trong kế hoạch |
| Run ID | RUN-ORDER-042 |
| Danh tính | Ba tài khoản kiểm thử riêng theo vai trò |
| Phạm vi | Tenant-A và Tenant-B |
| Dữ liệu | Một đơn hàng nháp, một đơn chờ duyệt và một đơn đã hoàn tất trong mỗi tenant |
| Quyền Viewer | Được xem đơn trong tenant được cấp |
| Quyền Operator | Được xem và cập nhật đơn trong tenant được cấp |
| Quyền Approver | Được xem và phê duyệt đơn theo workflow |
| Bằng chứng | Kết quả preflight, role matrix, dataset version và log đã che thông tin nhạy cảm |

Các kiểm tra cần thực hiện:

1. Viewer đăng nhập thành công và xem được đơn thuộc Tenant-A.
2. Viewer không thể cập nhật hoặc phê duyệt đơn.
3. Operator cập nhật được đơn nháp thuộc Tenant-A.
4. Operator không thể truy cập đơn thuộc Tenant-B.
5. Approver phê duyệt được đơn đang chờ duyệt theo workflow.
6. Approver không thể phê duyệt đơn đã hoàn tất nếu quy tắc nghiệp vụ không cho phép.
7. Service account của runner truy cập được API và kho artifact cần thiết trong phạm vi tối thiểu.

Giả sử bước kiểm tra phát hiện Viewer có thể đọc đơn của Tenant-B qua API trực tiếp. Đây là hành vi không đạt của kiểm thử phân quyền, cần ghi FAIL, lưu request/response đã loại bỏ thông tin nhạy cảm, correlation ID và mở defect. Không cấp thêm quyền hoặc đổi tài khoản để làm test pass. Các test case khác vẫn có thể tiếp tục nếu độc lập và chính sách bảo mật cho phép.

Nếu thay vào đó, toàn bộ runner không kết nối được API do VPN chưa sẵn sàng, các test phụ thuộc được đánh dấu BLOCKED. Báo cáo cần chỉ rõ số test bị ảnh hưởng và điều kiện môi trường chưa đạt. Sau khi VPN được khôi phục, chạy lại bằng Run ID mới.

## 12. Mẫu checklist preflight

Có thể dùng checklist dưới đây cho mỗi lần chạy. Ghi trạng thái và bằng chứng cụ thể, không chỉ đánh dấu hoàn thành.

~~~markdown
# Preflight kiểm thử

## Thông tin lần chạy
- Run ID:
- Test suite / phiên bản:
- Build / commit:
- Môi trường / endpoint:
- Runner:
- Thời gian kiểm tra:

## Khả năng truy cập
- [ ] Đúng môi trường và endpoint
- [ ] DNS và kết nối mạng hoạt động
- [ ] TLS và chứng chỉ hợp lệ
- [ ] Health/readiness đạt
- [ ] Dịch vụ phụ thuộc cần thiết sẵn sàng

## Tài khoản và xác thực
- [ ] Đúng user/service account
- [ ] Tài khoản active và chưa hết hạn
- [ ] Credential được lấy từ secret manager
- [ ] Token/session đúng issuer, audience và thời hạn
- [ ] MFA hoặc điều kiện đăng nhập tương tác đã được xử lý

## Quyền
- [ ] Role và scope khớp test plan
- [ ] Quyền của runner đã được xác minh
- [ ] Kiểm tra dương tính cho thao tác được phép
- [ ] Kiểm tra âm tính cho thao tác bị cấm
- [ ] Ranh giới tenant/resource được kiểm tra

## Dữ liệu
- [ ] Đúng dataset/fixture version
- [ ] Schema và migration tương thích
- [ ] Số lượng, quan hệ và trạng thái bản ghi đạt
- [ ] Dữ liệu đã được cô lập theo run/worker
- [ ] Dữ liệu nhạy cảm được xử lý phù hợp
- [ ] Reset/cleanup và phương án khôi phục đã sẵn sàng

## Kết quả
- Trạng thái tổng thể: READY / NOT READY / BLOCKED
- Điều kiện chưa đạt:
- Test case hoặc suite bị ảnh hưởng:
- Evidence ID / liên kết:
- Chủ sở hữu xử lý:
- Thời điểm xác minh lại:
~~~

Với pipeline tự động, lưu checklist dưới dạng kết quả có cấu trúc để dashboard có thể hiển thị từng điều kiện, thời điểm và lý do thất bại. Nếu điều kiện thay đổi giữa lúc preflight và lúc thực thi, ghi nhận lần xác minh mới.

## 13. Tiêu chí hoàn tất kiểm tra đầu vào

Preflight được xem là đạt khi:

- Đã xác nhận đúng môi trường và endpoint cho phạm vi kiểm thử.
- Runner và các danh tính liên quan có thể truy cập các dịch vụ cần thiết.
- Tài khoản active, credential hợp lệ và phương thức xác thực phù hợp.
- Vai trò và quyền đúng với kế hoạch; các ranh giới truy cập quan trọng đã được xác minh.
- Dataset đúng phiên bản, đủ dữ liệu, đúng trạng thái và có thể tái lập.
- Dữ liệu được cô lập, bảo vệ và có phương án cleanup hoặc khôi phục.
- Các điều kiện có thời hạn được kiểm tra đủ gần thời điểm chạy.
- Bằng chứng preflight có thể truy vết theo Run ID và không làm lộ thông tin nhạy cảm.
- Các điều kiện chưa đạt đã được phân loại, gán chủ sở hữu và xác định phạm vi test bị ảnh hưởng.

Nếu một điều kiện bắt buộc chưa đạt, trạng thái tổng thể phải phản ánh NOT READY hoặc BLOCKED. Người phụ trách cần biết chính xác test nào chưa thể chạy và điều kiện nào phải được khôi phục. Không dùng kết quả preflight của một suite để mặc nhiên xác nhận mọi suite khác đã sẵn sàng.

## 14. Duy trì điều kiện đầu vào trong suốt vòng đời test suite

Điều kiện đầu vào cần được quản lý như một phần của test suite và CI/CD, vì tài khoản, quyền, endpoint và dữ liệu đều có thể thay đổi theo thời gian.

- Rà soát định kỳ tài khoản kiểm thử, chủ sở hữu, thời hạn và quyền đã cấp.
- Thu hồi tài khoản, token hoặc quyền không còn sử dụng.
- Cập nhật role matrix khi yêu cầu nghiệp vụ hoặc chính sách bảo mật thay đổi.
- Phiên bản hóa fixture, script seed và cấu hình môi trường.
- Theo dõi tỷ lệ BLOCKED do môi trường, xác thực, quyền hoặc dữ liệu để tìm nguyên nhân lặp lại.
- Kiểm tra khả năng chạy song song và reset dữ liệu sau các thay đổi về runner hoặc kiến trúc.
- Cập nhật checklist và preflight job khi thêm dịch vụ phụ thuộc hoặc loại test mới.
- Giữ lịch sử bằng chứng để so sánh khi một điều kiện từng ổn định bắt đầu thất bại.

Khi test suite được bảo trì, cần xác định điều kiện nào là yêu cầu của sản phẩm và điều kiện nào là yêu cầu của hạ tầng kiểm thử. Ví dụ, quyền của Viewer là yêu cầu sản phẩm được xác minh bằng test; credential của runner là điều kiện vận hành để test chạy. Phân biệt hai loại này giúp defect được chuyển đúng nhóm và tránh biến lỗi chuẩn bị thành kết luận sai về sản phẩm.

Một quy trình kiểm tra đầu vào tốt tạo được chuỗi truy vết: **test plan → môi trường và danh tính → xác thực → quyền → dữ liệu → trạng thái preflight → lần thực thi → bằng chứng và quyết định**. Khi chuỗi này được tự động hóa có kiểm soát và duy trì theo phiên bản, kết quả kiểm thử sẽ đáng tin cậy, có thể tái lập và dễ điều tra khi điều kiện thay đổi.

