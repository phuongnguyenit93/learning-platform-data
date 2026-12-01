# Vòng đời tài khoản từ đăng ký đến ngừng sử dụng

Một tài khoản trong Keycloak không kết thúc công việc quản trị ở thời điểm người dùng đăng nhập thành công lần đầu. Trong suốt thời gian tồn tại, tài khoản có thể được xác minh, nhận quyền, thay đổi thông tin, khôi phục thông tin xác thực, tạm khóa, chuyển đơn vị, ngừng sử dụng và cuối cùng được xóa theo chính sách lưu giữ dữ liệu.

Quản lý vòng đời tài khoản là phối hợp các chuyển đổi này sao cho quyền truy cập luôn phản ánh trạng thái thực tế của người dùng. Keycloak là điểm quản lý danh tính và xác thực tập trung, nhưng ứng dụng, nhà cung cấp danh tính bên ngoài và các hệ thống nghiệp vụ vẫn phải thực hiện phần việc tương ứng.

## 1. Mục tiêu và phạm vi

Sau bài học, bạn có thể:

- Thiết kế các giai đoạn của một tài khoản và điều kiện chuyển giai đoạn.
- Chọn cách tạo tài khoản phù hợp: tự đăng ký, quản trị viên tạo, nhập từ hệ thống khác hoặc đăng nhập qua nhà cung cấp danh tính.
- Kết hợp xác minh email, hồ sơ, thông tin xác thực, MFA, role và group để kích hoạt tài khoản có kiểm soát.
- Phân biệt vô hiệu hóa tài khoản, kết thúc phiên, thu hồi quyền và xóa dữ liệu.
- Xây dựng quy trình khôi phục, ngừng sử dụng và kiểm tra bằng chứng có thể tự động hóa.

Các ví dụ sử dụng Keycloak làm nền tảng quản lý danh tính cho nhiều loại ứng dụng, không phụ thuộc ngôn ngữ hay framework. Hệ thống minh họa gồm một realm `workforce`, một ứng dụng quản lý công việc và một hệ thống nhân sự cung cấp trạng thái làm việc của nhân viên.

## 2. Vòng đời nghiệp vụ và trạng thái kỹ thuật là hai lớp khác nhau

Một mô hình nghiệp vụ có thể gồm các giai đoạn sau:

| Giai đoạn nghiệp vụ | Ý nghĩa | Biểu hiện kỹ thuật có thể dùng trong Keycloak |
|---|---|---|
| Chờ tiếp nhận | Có yêu cầu mở tài khoản, chưa được phê duyệt | Chưa tạo người dùng hoặc đã tạo với `enabled=false` |
| Chờ hoàn tất | Đã được tiếp nhận nhưng còn thiếu bước bắt buộc | Required actions, hồ sơ chưa đủ, email chưa xác minh |
| Đang hoạt động | Đủ điều kiện đăng nhập và nhận quyền | `enabled=true`, hoàn tất chính sách xác thực, có quyền thích hợp |
| Tạm ngừng | Không được truy cập trong một khoảng thời gian | `enabled=false`, xử lý phiên và quyền liên quan |
| Ngừng sử dụng | Quan hệ sử dụng dịch vụ đã kết thúc | Vô hiệu hóa, thu hồi quyền, kết thúc phiên, lập lịch lưu giữ |
| Đã xóa | Đã thực hiện bước xóa theo chính sách | Bản ghi Keycloak bị xóa; dữ liệu ngoài Keycloak xử lý riêng |

Đây là mô hình do tổ chức thiết kế, không phải một tập trạng thái tích hợp sẵn của Keycloak. Keycloak cung cấp các thuộc tính, thông tin xác thực, required actions, role, group, phiên và sự kiện để hiện thực hóa mô hình đó.

`enabled=true` chỉ cho biết tài khoản không bị vô hiệu hóa bằng cờ này. Nó không chứng minh rằng email đã được xác minh, hồ sơ đã hoàn chỉnh, MFA đã đăng ký hoặc người dùng được phép thực hiện mọi nghiệp vụ.

Tương tự, `emailVerified=true` chỉ biểu thị trạng thái xác minh địa chỉ email theo cơ chế đang áp dụng. Nó không tự tạo ra bằng chứng về hợp đồng lao động, tuổi, thẩm quyền đại diện hay quyền truy cập một tenant.

### Các thuộc tính cần quản lý độc lập

| Thành phần | Câu hỏi cần trả lời |
|---|---|
| Định danh tài khoản | Đây là tài khoản nào trong realm nào? |
| Hồ sơ | Những thuộc tính nào đã được cung cấp, kiểm tra và được phép thay đổi? |
| Thông tin xác thực | Người dùng chứng minh danh tính bằng mật khẩu, OTP, passkey hay nhà cung cấp bên ngoài? |
| Quyền | Người dùng được làm gì ở ứng dụng và tenant nào? |
| Phiên | Người dùng hoặc thiết bị nào đang duy trì phiên truy cập? |
| Trạng thái nghiệp vụ | Quan hệ sử dụng dịch vụ còn hiệu lực không? |
| Dữ liệu lưu giữ | Dữ liệu nào phải xóa, giữ lại hoặc hạn chế xử lý sau khi tài khoản ngừng hoạt động? |

Tách các câu hỏi này giúp tránh thiết kế một trường `status` duy nhất nhưng mọi hệ thống diễn giải theo một cách khác nhau.

## 3. Thiết kế các quy tắc bất biến trước khi mở đăng ký

Một quy trình tốt cần các điều kiện luôn đúng, kể cả khi một bước đồng bộ bị chậm hoặc phải chạy lại.

Ví dụ cho realm nhân viên:

1. Tài khoản chỉ nhận role nghiệp vụ sau khi hệ thống nhân sự xác nhận người dùng đang có quan hệ làm việc hợp lệ.
2. Người chưa hoàn tất xác minh bắt buộc không được cấp đường truy cập bỏ qua bước xác minh đó.
3. Mỗi thay đổi role đặc quyền phải có nguồn yêu cầu và người hoặc dịch vụ thực hiện được ghi nhận.
4. Khi ngừng sử dụng, trạng thái chặn đăng nhập phải được áp dụng trước các bước dọn dẹp có thể kéo dài.
5. Một tác vụ ngừng sử dụng chạy lại không được vô tình mở lại tài khoản hay cấp lại quyền.
6. Không dùng email làm khóa bất biến để nối dữ liệu nghiệp vụ.

Ứng dụng nên lưu tham chiếu định danh ổn định, chẳng hạn cặp issuer và subject nhận được từ OIDC theo cấu hình đã thỏa thuận. Subject cần được diễn giải trong phạm vi issuer; nếu triển khai subject theo cặp hoặc mapper tùy biến, cần kiểm tra quy tắc liên kết thực tế. Với tác vụ quản trị, dùng đúng user ID của realm thay vì suy ra ID từ username hoặc email.

Username và email có thể thay đổi. Tài khoản xóa rồi tạo lại có thể có cùng email nhưng mang định danh mới. Việc tự động nối lại với dữ liệu và quyền cũ chỉ vì email giống nhau có thể cấp quyền cho sai người.

## 4. Giai đoạn tiếp nhận và tạo tài khoản

### 4.1. Tự đăng ký

Tự đăng ký phù hợp với dịch vụ mà người dùng được phép tự tạo danh tính. Trước khi bật khả năng này, cần xác định:

- Realm nào nhận đăng ký và người dùng có được lựa chọn tenant hay không.
- Thuộc tính nào là bắt buộc, ai được sửa và dữ liệu nào cần xác minh riêng.
- Quy tắc mật khẩu và phương thức xác thực cần thiết.
- Cách hạn chế đăng ký tự động, spam và lạm dụng tài nguyên.
- Quyền mặc định của tài khoản mới.

Luồng đăng ký nên bắt đầu với quyền tối thiểu. Các role hoặc group mặc định có thể được gán trong quá trình tạo người dùng; vì vậy phải kiểm tra cấu hình mặc định của realm trước khi mở đăng ký công khai.

Không cho người dùng tự nhập thuộc tính như `isAdmin=true`, `tenantOwner=true` hoặc `departmentApproved=true` rồi dùng trực tiếp các giá trị đó để cấp quyền. Thuộc tính do người dùng khai báo và thuộc tính do hệ thống có thẩm quyền xác nhận cần có quyền ghi khác nhau.

### 4.2. Quản trị viên hoặc dịch vụ tiếp nhận tạo tài khoản

Trong hệ thống doanh nghiệp, quản trị viên hoặc dịch vụ provisioning có thể tạo tài khoản sau khi có hồ sơ nhân sự. Quy trình có thể gồm:

1. Nhận yêu cầu có mã nhân sự và trạng thái được phê duyệt.
2. Kiểm tra tài khoản đã tồn tại bằng mã liên kết đã quản lý, tránh tạo bản sao.
3. Tạo tài khoản trong đúng realm, ban đầu chưa có quyền nghiệp vụ nhạy cảm.
4. Gửi lời mời hoặc yêu cầu thiết lập thông tin xác thực qua cơ chế phù hợp.
5. Hoàn tất xác minh và chỉ cấp quyền khi các điều kiện tiếp nhận đều đạt.

Không gửi mật khẩu cố định, dùng chung cho nhiều người qua email. Nếu phải dùng mật khẩu tạm, đặt yêu cầu đổi mật khẩu và bảo vệ kênh chuyển giao. Một cách khác là sử dụng email thực hiện hành động bắt buộc với thời hạn hiệu lực phù hợp, sau khi đã kiểm tra cấu hình email và luồng liên quan.

### 4.3. Tạo khi đăng nhập qua nhà cung cấp danh tính

Khi cấu hình identity brokering, lần đăng nhập đầu tiên từ một nhà cung cấp danh tính có thể dẫn đến việc tạo hoặc liên kết tài khoản trong Keycloak, tùy luồng được cấu hình.

Điều cần quyết định không chỉ là “có cho đăng nhập hay không”, mà còn là:

- Tin cậy những thuộc tính nào từ nhà cung cấp bên ngoài.
- Có chấp nhận khẳng định email đã xác minh từ nguồn đó không.
- Ai được phép liên kết với tài khoản đã tồn tại.
- Quyền mặc định nào được cấp sau lần đăng nhập đầu tiên.
- Nếu người dùng bị khóa hoặc xóa ở phía nguồn, bao lâu hệ thống nội bộ phải phản ánh thay đổi.

Không tự động liên kết tài khoản chỉ dựa vào email trùng nhau nếu chưa có cơ chế xác minh quyền sở hữu tài khoản và mức độ tin cậy của nguồn. Sai sót ở bước này có thể biến quy trình tiếp nhận thành đường chiếm đoạt tài khoản.

### 4.4. Người dùng từ user federation

Với một nguồn như thư mục doanh nghiệp, cần phân biệt người dùng được liên kết hoặc nhập vào Keycloak với bản ghi gốc trong thư mục. Khả năng đọc, ghi, đồng bộ và xóa phụ thuộc provider cùng chế độ cấu hình.

Không giả định rằng xóa bản ghi trong Keycloak sẽ luôn xóa người dùng ở thư mục, hoặc rằng thay đổi ở thư mục sẽ lập tức kết thúc mọi phiên đã phát hành. Quy trình phải chỉ rõ hệ thống nào là nguồn có thẩm quyền cho từng loại dữ liệu.

## 5. Giai đoạn hoàn tất tiếp nhận và kích hoạt

### 5.1. Required actions là các bước cần hoàn tất

Required actions có thể yêu cầu người dùng thực hiện các bước như xác minh email, đổi mật khẩu, cập nhật hồ sơ hoặc cấu hình OTP, tùy các khả năng được bật và cấu hình của phiên bản triển khai.

Ví dụ một nhân viên mới cần:

- Xác nhận quyền kiểm soát địa chỉ email công việc.
- Thiết lập mật khẩu cá nhân hoặc hoàn thành phương thức đăng nhập được tổ chức quy định.
- Bổ sung các trường hồ sơ còn thiếu.
- Đăng ký MFA nếu thuộc nhóm có yêu cầu đó.

Required action không thay thế phê duyệt nghiệp vụ. Hoàn thành xác minh email không có nghĩa là người dùng tự động trở thành nhân viên, người quản trị hay thành viên của tenant đã khai báo.

Cũng không được giả định một required action sẽ áp dụng giống nhau cho mọi luồng xác thực. Nếu hệ thống sử dụng nhiều luồng, chẳng hạn trình duyệt, broker, API hoặc các grant được bật riêng, cần kiểm tra rằng không có luồng nào bỏ qua điều kiện tiếp nhận đã đặt ra.

### 5.2. Hoàn thiện hồ sơ theo quyền ghi

Cấu hình User Profile nên thể hiện tối thiểu:

| Loại thuộc tính | Ví dụ | Nguồn ghi nên được kiểm soát |
|---|---|---|
| Thông tin người dùng tự duy trì | Tên hiển thị, ngôn ngữ giao diện | Người dùng, trong giới hạn validation |
| Thông tin liên hệ cần xác minh | Email | Người dùng thay đổi theo quy trình xác minh |
| Thông tin tổ chức | Mã nhân viên, đơn vị, trạng thái làm việc | Dịch vụ nhân sự hoặc quản trị được ủy quyền |
| Thuộc tính ảnh hưởng quyền | Tenant được phê duyệt, phạm vi quản trị | Hệ thống cấp quyền có thẩm quyền |

Validation kiểm tra định dạng và điều kiện dữ liệu; nó không tự xác minh tính đúng đắn ngoài đời thực. Một mã nhân viên đúng biểu thức chính quy vẫn có thể không thuộc về người đang đăng nhập.

Khi người dùng thay đổi email, cần xác định tác động đến trạng thái xác minh, thông báo, khôi phục tài khoản và các ứng dụng đang dùng email làm dữ liệu liên hệ. Không để thay đổi email trở thành thao tác chuyển quyền sở hữu dữ liệu nghiệp vụ một cách ngầm định.

### 5.3. Cấp quyền sau khi đủ điều kiện

Có thể dùng group để quản lý tập người dùng theo đơn vị hoặc vai trò tổ chức, rồi gắn role cho group để giảm thao tác lặp lại. Với từng ứng dụng, client role giúp mô tả quyền trong phạm vi ứng dụng; realm role phù hợp cho khái niệm được quản lý ở phạm vi realm.

Tuy nhiên, việc chọn realm role hay client role không tự giải quyết bài toán phân quyền. Cần xác định:

- Ai được gán và thu hồi role.
- Group nào tạo ra role kế thừa.
- Composite role nào kéo theo các role khác.
- Những quyền nào chỉ có hiệu lực trong một tenant.
- Ứng dụng kiểm tra tenant của tài nguyên như thế nào.

Không dùng sự hiện diện của tài khoản trong realm để suy ra quyền đọc mọi dữ liệu của realm. Trong hệ thống đa tenant, token thể hiện quyền là một phần của đầu vào; ứng dụng vẫn phải kiểm tra quan hệ giữa người dùng, tenant và tài nguyên được truy cập.

## 6. Giai đoạn hoạt động: thay đổi hồ sơ, quyền và phương thức đăng nhập

Tài khoản hoạt động cần được quản trị liên tục. Những thay đổi phổ biến gồm chuyển đơn vị, nhận nhiệm vụ tạm thời, đổi địa chỉ email, thêm thiết bị MFA hoặc liên kết nhà cung cấp danh tính mới.

### Chuyển đơn vị hoặc đổi nhiệm vụ

Ví dụ một nhân viên chuyển từ nhóm kế toán sang nhóm hỗ trợ:

1. Nhận sự kiện thay đổi từ nguồn có thẩm quyền.
2. Tính toán lại quyền cần có theo trạng thái mới.
3. Thu hồi quyền kế toán không còn phù hợp, bao gồm quyền trực tiếp và quyền kế thừa.
4. Gán quyền hỗ trợ đã được phê duyệt.
5. Xử lý phiên hoặc yêu cầu đăng nhập lại theo mức độ nhạy cảm của thay đổi.
6. Kiểm tra ứng dụng đã áp dụng trạng thái quyền mới.

Không chỉ “thêm group mới” rồi giữ nguyên toàn bộ group cũ. Quyền có thể tích lũy qua nhiều lần chuyển vị trí và trở thành quyền thừa khó phát hiện.

### Thay đổi thông tin xác thực

Cho phép người dùng quản lý mật khẩu, OTP, passkey hoặc các credential khác qua giao diện phù hợp, đồng thời bảo vệ các thao tác nhạy cảm bằng chính sách xác thực đủ mạnh.

Xóa một credential là thao tác đối với một cách chứng minh danh tính. Nó không có nghĩa tài khoản đã bị khóa, bởi người dùng có thể còn credential khác hoặc đăng nhập qua nhà cung cấp bên ngoài.

Tương tự, bỏ liên kết một nhà cung cấp danh tính không bảo đảm người dùng mất quyền truy cập nếu họ còn mật khẩu hoặc liên kết khác. Mỗi quy trình phải xem xét toàn bộ các cách đăng nhập hiện có.

### Rà soát định kỳ

Một đợt rà soát hữu ích nên kiểm tra:

- Tài khoản còn thuộc về người dùng hoặc quy trình đang có nhu cầu hợp lệ không.
- Các quyền đặc quyền đã được phê duyệt lại chưa.
- Quyền trực tiếp có còn cần thiết khi đã có group hay không.
- Có tài khoản không hoạt động trong thời gian dài cần xác minh lại không.
- Người dùng có credential hoặc liên kết danh tính không còn được phép không.

Không xóa tài khoản chỉ vì một trường “lần đăng nhập cuối” thiếu dữ liệu. Hệ thống có thể chưa thu thập đủ sự kiện, người dùng có thể sử dụng một luồng khác hoặc nguồn thống kê có thời gian lưu ngắn hơn thời gian cần đánh giá.

## 7. Khôi phục tài khoản khi quên mật khẩu hoặc mất MFA

Khôi phục tài khoản là một luồng xác thực có mức độ nhạy cảm cao: nếu thực hiện quá dễ, kẻ tấn công có thể bỏ qua toàn bộ bảo vệ của lần đăng nhập thông thường.

### Quên mật khẩu

Luồng tự khôi phục thường cần cấu hình email hoạt động, liên kết có hạn sử dụng và thông điệp không làm lộ không cần thiết việc một địa chỉ email có tài khoản hay không.

Cần kiểm tra cả trường hợp người dùng chỉ đăng nhập qua nhà cung cấp bên ngoài. Tài khoản như vậy có thể không có mật khẩu cục bộ; hướng dẫn khôi phục phải đưa họ về nguồn quản lý thông tin xác thực thực tế, trừ khi chính sách cho phép tạo thêm cách đăng nhập tại Keycloak.

Đặt lại mật khẩu không đồng nghĩa với việc mọi access token đã phát hành lập tức ngừng có hiệu lực tại mọi ứng dụng. Nếu có dấu hiệu lộ thông tin xác thực, cần phối hợp kết thúc phiên và các biện pháp thu hồi truy cập thích hợp.

### Mất thiết bị MFA

Một quy trình hỗ trợ có thể gồm:

1. Tiếp nhận yêu cầu qua kênh được tổ chức chấp nhận.
2. Xác minh danh tính bằng bằng chứng đủ mạnh so với mức đặc quyền của tài khoản.
3. Ghi nhận người xử lý, lý do và phương thức xác minh, tránh lưu bí mật không cần thiết.
4. Xóa hoặc vô hiệu hóa credential bị mất theo chính sách.
5. Yêu cầu đăng ký lại phương thức MFA trong lần tiếp theo.
6. Xử lý phiên đang hoạt động nếu có nguy cơ thiết bị hoặc tài khoản đã bị xâm phạm.
7. Thông báo thay đổi qua kênh độc lập nếu tổ chức có cơ chế này.

Không coi việc biết ngày sinh, tên phòng ban hoặc một địa chỉ email là bằng chứng đủ mạnh cho tài khoản quản trị. Những dữ liệu đó có thể đã công khai hoặc bị lộ từ nguồn khác.

## 8. Tạm ngừng tài khoản và khóa do tấn công đăng nhập

Cần phân biệt hai tình huống:

| Tình huống | Mục đích | Cách xử lý chính |
|---|---|---|
| Khóa do bảo vệ chống thử mật khẩu | Hạn chế lạm dụng luồng đăng nhập | Điều tra nguyên nhân, xem cơ chế bảo vệ và điều kiện mở lại |
| Tạm ngừng do quản trị | Dừng quyền sử dụng theo quyết định nghiệp vụ hoặc sự cố | Vô hiệu hóa tài khoản, xử lý phiên và phối hợp với ứng dụng |

Cơ chế chống thử mật khẩu không thay thế quy trình ngừng sử dụng. Thay đổi cờ `enabled` cũng không tự thay thế điều tra đăng nhập bất thường, xử lý credential bị lộ hay giải quyết nguồn tấn công.

Với tài khoản tạm ngừng, nên ghi nhận lý do và điều kiện mở lại trong hệ thống quản trị có quyền truy cập phù hợp. Không nên đưa các lý do nhạy cảm vào claim mà mọi ứng dụng đều nhận được.

Mở lại tài khoản là một bước phê duyệt riêng. Trước khi đổi về `enabled=true`, cần xác nhận quyền cũ còn phù hợp, credential còn an toàn và không có quy trình ngừng sử dụng khác đang diễn ra.

## 9. Ngừng sử dụng: chặn đăng nhập mới và xử lý truy cập hiện hữu

Ngừng sử dụng thường phát sinh khi nhân viên nghỉ việc, khách hàng chấm dứt dịch vụ, thành viên rời tenant hoặc tài khoản bị xác nhận xâm phạm.

Một trình tự thực tế là:

1. Xác nhận đúng tài khoản, realm, tenant và thời điểm cần ngừng truy cập.
2. Đánh dấu tác vụ ngừng sử dụng trong hệ thống điều phối để tránh sự kiện cũ mở lại tài khoản.
3. Vô hiệu hóa tài khoản để chặn đăng nhập mới bằng tài khoản đó.
4. Kết thúc các phiên Keycloak và xử lý đường truy cập còn hiệu lực.
5. Thu hồi role, group membership hoặc quyền ứng dụng theo phạm vi ngừng sử dụng.
6. Phối hợp khóa ở nguồn danh tính bên ngoài khi đó là nguồn có thẩm quyền.
7. Chuyển quyền sở hữu dữ liệu nghiệp vụ và xử lý bí mật ngoài Keycloak.
8. Kiểm tra kết quả tại những ứng dụng quan trọng, rồi lưu bằng chứng hoàn tất.

### 9.1. Các thao tác không đồng nghĩa với nhau

| Thao tác | Tác động chính | Không nên giả định |
|---|---|---|
| Đặt `enabled=false` | Vô hiệu hóa tài khoản trong Keycloak | Mọi ứng dụng đã ngừng chấp nhận token được phát hành trước đó |
| Kết thúc phiên Keycloak | Dừng phiên và khả năng tiếp tục dùng phiên theo cơ chế tương ứng | Mọi phiên ứng dụng tự quản đều đã kết thúc |
| Thu hồi role hoặc rời group | Thay đổi quyền được cấp | Token cũ đã tự cập nhật nội dung role |
| Xóa credential | Bỏ một phương thức xác thực | Tài khoản không còn cách đăng nhập khác |
| Xóa người dùng | Xóa bản ghi tài khoản trong Keycloak theo cơ chế của nguồn đang dùng | Dữ liệu nghiệp vụ, bản sao lưu và tài khoản ở nguồn ngoài đều đã bị xóa |

Access token có thể được một API kiểm tra cục bộ bằng chữ ký và thời hạn. Nếu API không kiểm tra trạng thái thu hồi hoặc phiên ở thời điểm sử dụng, token chưa hết hạn vẫn có thể được chấp nhận sau khi tài khoản đã bị vô hiệu hóa.

Do đó, thời gian hoàn tất ngừng sử dụng phải được thiết kế từ đầu: thời hạn access token, cách xác minh token, chính sách refresh, xử lý phiên ứng dụng và khả năng logout tại các client đều ảnh hưởng đến độ trễ thu hồi thực tế.

Với OIDC hoặc SAML, cấu hình đăng xuất và khả năng tiếp nhận thông báo của từng ứng dụng cần được thử nghiệm. Một cấu hình logout tồn tại trong Keycloak không chứng minh mọi ứng dụng đã thực thi đúng.

### 9.2. Phiên offline và bí mật ngoài hệ thống

Nếu triển khai cho phép offline access, cần kiểm kê và xử lý offline session hoặc offline token theo cơ chế quản trị của phiên bản và cấu hình đang dùng. Không suy ra rằng mọi dạng phiên dài hạn đã hết hiệu lực chỉ từ việc người dùng đóng trình duyệt.

Ngoài ra, một người dùng có thể sở hữu API key do ứng dụng phát hành, khóa SSH, token của công cụ khác hoặc credential tại nhà cung cấp bên ngoài. Các bí mật này cần được quản lý ở hệ thống tương ứng; xóa người dùng trong Keycloak không tự thu hồi chúng.

## 10. Ví dụ thao tác ngừng sử dụng qua Admin REST API

Ví dụ dưới đây minh họa hai thao tác quản trị riêng biệt với một tài khoản trong realm `workforce`: vô hiệu hóa tài khoản và yêu cầu kết thúc phiên của tài khoản đó.

Giả sử:

- `KC_URL` là URL gốc của Keycloak đang triển khai, đã bao gồm context path nếu có.
- `ADMIN_TOKEN` là token quản trị ngắn hạn được cấp bằng cơ chế phù hợp.
- `USER_ID` đã được đối chiếu bằng dữ liệu định danh có thẩm quyền.
- Dịch vụ gọi API được cấp đúng quyền quản lý cần thiết, trong phạm vi realm này.

```bash
export KC_URL="https://sso.example.internal"
export REALM="workforce"
export USER_ID="<id-da-duoc-xac-minh>"

# 1. Vô hiệu hóa tài khoản.
curl --fail-with-body --silent --show-error \
  --request PUT \
  --header "Authorization: Bearer ${ADMIN_TOKEN}" \
  --header "Content-Type: application/json" \
  --data '{"enabled":false}' \
  "${KC_URL}/admin/realms/${REALM}/users/${USER_ID}"

# 2. Kết thúc phiên của người dùng trong Keycloak.
curl --fail-with-body --silent --show-error \
  --request POST \
  --header "Authorization: Bearer ${ADMIN_TOKEN}" \
  "${KC_URL}/admin/realms/${REALM}/users/${USER_ID}/logout"
```

Đây là cú pháp shell minh họa; tên placeholder phải được thay bằng giá trị thực tế. Không ghi token quản trị vào repository, nhật ký dòng lệnh được chia sẻ hoặc phiếu hỗ trợ.

Một tác vụ tự động cần kiểm tra kết quả của từng lệnh, thay vì cứ chạy bước tiếp theo khi bước trước đã thất bại. Sau thao tác cập nhật, có thể đọc lại representation của người dùng để kiểm tra `enabled=false`, rồi kiểm tra phiên và kết quả truy cập ở ứng dụng theo kế hoạch vận hành.

HTTP thành công ở hai lời gọi trên mới chứng minh những thao tác quản trị đó đã được tiếp nhận thành công. Nó chưa chứng minh mọi access token cũ, offline access hay phiên ứng dụng đã mất hiệu lực. Những đường truy cập này cần có bước kiểm tra riêng.

Không dùng tài khoản quản trị toàn hệ thống cho một dịch vụ chỉ cần tiếp nhận và ngừng sử dụng người dùng trong một phạm vi hẹp. Quyền của dịch vụ vòng đời tài khoản cũng cần được rà soát, luân chuyển credential và theo dõi như các tài khoản đặc quyền khác.

## 11. Xóa tài khoản và xử lý dữ liệu sau ngừng sử dụng

Xóa thường là bước sau ngừng sử dụng, không phải thao tác thay thế toàn bộ quy trình ngừng sử dụng.

Trước khi xóa, cần xác định:

- Tài khoản có đang sở hữu dự án, tài liệu, tác vụ hoặc tài nguyên cần chuyển giao không.
- Có nghĩa vụ lưu giữ hoặc yêu cầu hạn chế xử lý nào đang áp dụng không.
- Dữ liệu nào nằm trong Keycloak và dữ liệu nào nằm ở ứng dụng, kho sự kiện, hệ thống hỗ trợ hoặc bản sao lưu.
- Có cần giữ một tham chiếu tối thiểu để đối soát hoạt động trước đây không, và ai được truy cập tham chiếu đó.
- Nguồn federation hoặc identity provider có thể tạo lại tài khoản trong lần đăng nhập hoặc đồng bộ kế tiếp không.

Chính sách lưu giữ phải được xác định theo bối cảnh tổ chức và nghĩa vụ thực tế. Không đặt một thời hạn xóa chung cho mọi loại dữ liệu chỉ vì cùng liên quan đến một người dùng.

Việc xóa người dùng có thể làm ứng dụng không còn truy vấn được tên hiển thị hoặc email của chủ thể cũ. Ứng dụng cần thiết kế trước cách hiển thị bản ghi lịch sử, thay vì để giao dịch nghiệp vụ phụ thuộc hoàn toàn vào việc tài khoản Keycloak còn tồn tại.

Một tài khoản mới có cùng email không được tự động thừa hưởng mọi quyền và dữ liệu của tài khoản đã xóa. Nếu có nhu cầu khôi phục quan hệ nghiệp vụ, cần một quy trình liên kết rõ ràng và có kiểm tra quyền sở hữu.

## 12. Tự động hóa vòng đời và xử lý lỗi một phần

Một quy trình thực tế thường tác động đến nhiều hệ thống, nên không thể coi toàn bộ quá trình là một giao dịch cơ sở dữ liệu duy nhất.

Ví dụ, Keycloak đã vô hiệu hóa người dùng nhưng ứng dụng chưa thu hồi API key vì dịch vụ đó đang lỗi. Kết quả đúng cần thể hiện “đã chặn một phần, còn bước chưa hoàn tất”, đồng thời tiếp tục thử lại bước còn thiếu.

### Mẫu bản ghi điều phối

```json
{
  "requestId": "offboarding-2026-0417",
  "realm": "workforce",
  "userId": "<id-da-duoc-xac-minh>",
  "reasonCode": "EMPLOYMENT_ENDED",
  "requestedAt": "2026-11-30T08:00:00Z",
  "steps": {
    "accountDisabled": "DONE",
    "keycloakSessionsEnded": "DONE",
    "applicationAccessRevoked": "RETRY_PENDING",
    "ownershipTransferred": "PENDING"
  }
}
```

Đây là dữ liệu của hệ thống điều phối minh họa, không phải một representation chuẩn của Keycloak. Không đưa nội dung như lý do nghỉ việc chi tiết hoặc bằng chứng cá nhân vào bản ghi khi chỉ cần một mã lý do đủ dùng.

### Những nguyên tắc nên áp dụng

- **Chạy lại an toàn:** một yêu cầu có cùng mã không được tạo nhiều tài khoản hoặc khôi phục quyền đã thu hồi.
- **Đối chiếu trạng thái:** sau khi gửi lệnh, đọc lại hoặc xác minh kết quả thực tế; không chỉ tin trạng thái hàng đợi.
- **Ưu tiên chặn truy cập:** nếu bước chuyển dữ liệu thất bại, không mở lại tài khoản chỉ để đưa quy trình về trạng thái ban đầu.
- **Kiểm soát thứ tự:** một sự kiện “nhân viên đang hoạt động” cũ không được ghi đè sự kiện ngừng sử dụng mới hơn.
- **Có đường xử lý thủ công:** lỗi kéo dài phải tạo việc cần xử lý cho đúng người, kèm phạm vi đã hoàn tất.
- **Đối soát định kỳ:** tìm tài khoản còn hoạt động nhưng nguồn nghiệp vụ đã ngừng, hoặc ngược lại.

Trong cụm Keycloak có tính sẵn sàng cao, yêu cầu quản trị cũng có thể gặp timeout dù một phần thao tác đã hoàn tất. Dịch vụ điều phối cần đối chiếu kết quả trước khi quyết định gửi lại, đặc biệt ở bước tạo tài khoản hoặc thay đổi liên kết danh tính.

## 13. Quan sát và lưu bằng chứng

Keycloak có các loại sự kiện người dùng và sự kiện quản trị phục vụ theo dõi theo cấu hình được bật. Cần thiết lập cơ chế thu thập, lưu giữ và xuất sự kiện phù hợp với nhu cầu vận hành, thay vì mặc định rằng mọi hoạt động đã luôn được ghi đầy đủ.

Những hoạt động đáng theo dõi gồm:

- Tạo người dùng, xác minh email và hoàn tất bước tiếp nhận.
- Đăng nhập thất bại bất thường và khôi phục thông tin xác thực.
- Thay đổi credential hoặc liên kết nhà cung cấp danh tính.
- Gán và thu hồi role, thay đổi group.
- Vô hiệu hóa, mở lại và xóa tài khoản.
- Thay đổi cấu hình ảnh hưởng luồng đăng ký, xác thực hoặc khôi phục.

Không bật ghi toàn bộ nội dung nhạy cảm chỉ để dễ điều tra. Token, mật khẩu, mã OTP, liên kết hành động và dữ liệu hồ sơ không cần thiết không nên xuất hiện trong log. Khi lưu chi tiết representation trong sự kiện quản trị, phải đánh giá dữ liệu nào có thể được ghi lại và quyền truy cập kho log.

Bằng chứng hoàn tất một lần ngừng sử dụng nên trả lời được: ai yêu cầu, yêu cầu cho đúng người nào, thời điểm hiệu lực, hệ thống nào đã chặn truy cập, còn bước nào thất bại và ai chịu trách nhiệm xử lý.

## 14. Kịch bản thực hành toàn vòng đời

Sử dụng realm thử nghiệm và một ứng dụng có kiểm tra quyền rõ ràng. Tạo hai người dùng: `employee-a` có quyền thông thường và `employee-b` có một role đặc quyền.

| Bước | Thao tác | Kết quả cần quan sát |
|---|---|---|
| 1 | Tạo `employee-a` với quyền tối thiểu và các required actions thích hợp | Người dùng chưa vượt qua điều kiện tiếp nhận |
| 2 | Hoàn thành xác minh và hồ sơ | Có thể tiếp tục đăng nhập theo chính sách đã thiết kế |
| 3 | Gán group công việc sau khi phê duyệt | Ứng dụng chỉ cho phép các thao tác đúng quyền |
| 4 | Chuyển người dùng sang group khác và bỏ quyền cũ | Kiểm tra sự khác nhau giữa token cũ và token mới |
| 5 | Tạo phiên đăng nhập trên hai trình duyệt | Có nhiều phiên cần kiểm kê |
| 6 | Vô hiệu hóa tài khoản | Đăng nhập mới bị chặn; kiểm tra riêng truy cập đang tồn tại |
| 7 | Kết thúc phiên và thực hiện cơ chế thu hồi ở ứng dụng | Xác định thời gian thực tế đến khi mọi đường truy cập được chặn |
| 8 | Mô phỏng lỗi thu hồi API key ở một ứng dụng | Quy trình giữ trạng thái chưa hoàn tất và thử lại đúng bước |
| 9 | Xác minh điều kiện lưu giữ rồi xóa tài khoản thử nghiệm | Ứng dụng vẫn xử lý được bản ghi lịch sử |
| 10 | Tạo tài khoản mới có email giống tài khoản đã xóa | Không tự động thừa hưởng quyền và dữ liệu cũ |

Với `employee-b`, thực hành thêm quy trình mất MFA và kiểm tra rằng thao tác hỗ trợ không trở thành cách bỏ qua xác minh danh tính. Nếu hệ thống sử dụng broker, federation, offline access hoặc SAML, bổ sung các nhánh tương ứng vào cùng kế hoạch kiểm tra.

Không đánh giá thành công chỉ bằng việc nút đăng nhập đã biến mất trên giao diện. Hãy kiểm tra yêu cầu thực tế đến API, phiên của ứng dụng và các token hoặc khóa độc lập đã được phát hành trước thời điểm ngừng sử dụng.

## 15. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách điều chỉnh |
|---|---|---|
| Tự đăng ký đồng nghĩa được cấp quyền nghiệp vụ | Người ngoài nhận quyền ngoài phạm vi | Tách tạo danh tính khỏi phê duyệt quyền |
| Dùng email làm ID cố định | Đổi email hoặc tái sử dụng email gây nối sai tài khoản | Dùng định danh ổn định trong phạm vi issuer và quy tắc liên kết rõ ràng |
| Cho người dùng sửa thuộc tính ảnh hưởng quyền | Có thể tự nâng quyền hoặc chuyển tenant | Hạn chế quyền ghi và kiểm tra nguồn có thẩm quyền |
| Chỉ thêm quyền khi chuyển vị trí | Quyền tích lũy theo thời gian | Tính lại tập quyền cần có và thu hồi quyền cũ |
| Chỉ đặt `enabled=false` khi nghỉ việc | Token hoặc phiên ứng dụng vẫn có thể được chấp nhận | Phối hợp chặn đăng nhập, xử lý phiên và thu hồi ở ứng dụng |
| Xóa tài khoản ngay để hoàn tất mọi việc | Mất liên kết dữ liệu, bỏ sót quyền ở hệ thống khác | Thực hiện ngừng sử dụng, chuyển giao và áp dụng chính sách lưu giữ |
| Tin rằng xóa ở Keycloak luôn xóa nguồn federation | Trạng thái lệch hoặc tài khoản được tạo lại | Xác định chiều đồng bộ và hành vi provider |
| Quy trình hỗ trợ chỉ dựa vào câu hỏi cá nhân | Kẻ tấn công có thể khôi phục tài khoản thay nạn nhân | Xác minh theo mức độ đặc quyền và ghi bằng chứng phù hợp |
| Tác vụ đồng bộ cũ có thể mở lại tài khoản | Ngừng sử dụng bị đảo ngược | Kiểm soát phiên bản hoặc thứ tự sự kiện và đối soát |

## 16. Câu hỏi tự đánh giá

1. Vì sao `enabled=true`, `emailVerified=true` và có role nghiệp vụ là ba điều kiện khác nhau?
2. Quyền mặc định của realm có thể ảnh hưởng thế nào đến một tài khoản vừa tự đăng ký?
3. Khi chuyển nhân viên sang đơn vị khác, làm sao tìm quyền còn tồn tại qua group hoặc composite role?
4. Vì sao API có thể tiếp tục chấp nhận một access token sau khi tài khoản bị vô hiệu hóa?
5. Một tài khoản chỉ đăng nhập qua nhà cung cấp bên ngoài nên khôi phục credential ở đâu?
6. Tại sao tạo lại người dùng có cùng email không phải là khôi phục cùng một định danh?
7. Nếu bước khóa Keycloak thành công nhưng bước thu hồi API key thất bại, quy trình nên lưu trạng thái và tiếp tục như thế nào?
8. Những bằng chứng nào chứng minh quá trình ngừng sử dụng đã hoàn tất ở các ứng dụng quan trọng?

Một vòng đời tài khoản được quản lý tốt luôn có điều kiện chuyển giai đoạn rõ ràng, nguồn dữ liệu có thẩm quyền và cách kiểm tra kết quả tại nơi quyền được thực thi. Keycloak cung cấp các cơ chế trung tâm để quản lý danh tính, xác thực và phiên; tính đầy đủ của vòng đời phụ thuộc vào cách những cơ chế đó được phối hợp với ứng dụng và quy trình tổ chức.