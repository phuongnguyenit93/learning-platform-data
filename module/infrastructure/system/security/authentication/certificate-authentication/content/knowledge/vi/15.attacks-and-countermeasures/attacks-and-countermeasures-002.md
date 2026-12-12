# Cấp sai chứng chỉ và xâm phạm CA

## Mục tiêu

Hạ tầng khóa công khai (Public Key Infrastructure, PKI) tạo niềm tin bằng cách liên kết khóa công khai với danh tính hoặc mục đích sử dụng thông qua chứng chỉ số. CA (Certification Authority) ký chứng chỉ sau khi một quy trình đăng ký xác minh rằng bên yêu cầu có quyền nhận định danh được ghi trong chứng chỉ. Bên xác thực kiểm tra chữ ký, đường dẫn chứng chỉ và chính sách để quyết định có tin chứng chỉ hay không.

Niềm tin này có thể bị phá vỡ theo hai cách liên quan nhưng khác nhau. **Cấp sai chứng chỉ (certificate misissuance)** xảy ra khi CA phát hành chứng chỉ không đúng đối tượng, tên, mục đích hoặc chính sách. **Xâm phạm CA (CA compromise)** xảy ra khi hệ thống, tài khoản, quy trình hoặc khóa của CA bị kiểm soát trái phép, khiến kẻ tấn công có thể yêu cầu hoặc tạo chữ ký chứng chỉ ngoài quyền hạn.

Cấp sai chứng chỉ có thể xảy ra mà khóa ký CA vẫn được bảo vệ. Ngược lại, khi khóa riêng của CA bị lộ hoặc quyền ký bị chiếm dụng, phạm vi chứng chỉ có thể bị ảnh hưởng rộng hơn nhiều. Hiểu sự khác biệt giúp tổ chức xác định mức độ sự cố, chọn cách thu hồi phù hợp và khôi phục niềm tin đúng phạm vi.

Bài học thuộc phạm vi SECURITY_AUTHENTICATION_CERTIFICATE_AUTHENTICATION: hiểu xác thực bằng chứng chỉ số và các yếu tố liên quan. Nội dung trình bày nguyên tắc PKI và bảo mật chung, không phụ thuộc vào ngôn ngữ lập trình hoặc nền tảng triển khai. Sau bài học, bạn có thể:

- Phân biệt cấp sai chứng chỉ, lạm dụng quyền đăng ký và xâm phạm khóa CA.
- Giải thích cách một chứng chỉ sai có thể vượt qua kiểm tra chữ ký nhưng vẫn không đáng tin.
- Xác định các điểm yếu trong quy trình đăng ký, xác minh định danh, phê duyệt và phát hành.
- Đánh giá phạm vi ảnh hưởng theo CA gốc, CA trung gian, profile và trust domain.
- Thiết kế kiểm soát bảo vệ khóa CA, tài khoản quản trị và quy trình ký.
- Phát hiện chứng chỉ bất thường bằng kiểm toán, giám sát phát hành và dữ liệu công khai phù hợp.
- Lập kế hoạch ứng phó, thu hồi, distrust, thay khóa và tái thiết lập chuỗi tin cậy.
- Kiểm thử khả năng phát hiện và xử lý sự cố PKI trước khi sự cố xảy ra.

## 1. Mô hình tin cậy của CA

CA là thực thể phát hành và ký chứng chỉ. Trong PKI phân cấp, CA gốc (root CA) thường là trust anchor được cài đặt hoặc cấu hình trong hệ thống xác thực. CA trung gian (intermediate CA) được CA cấp trên ký và có thể phát hành chứng chỉ cho chủ thể hoặc cho CA cấp dưới khác nếu được phép.

Một chuỗi chứng chỉ có thể được biểu diễn khái quát:

~~~text
Trust Anchor (Root CA)
        |
        v
Intermediate CA
        |
        v
End-entity certificate
        |
        v
Service, device, user or workload
~~~

Bên xác thực không chỉ kiểm tra chữ ký của chứng chỉ đầu cuối. Nó xây dựng và xác minh đường dẫn tới trust anchor được chấp nhận, kiểm tra các ràng buộc của CA trung gian, thời hạn, mục đích, định danh và trạng thái thu hồi theo chính sách.

### Vai trò của từng thành phần

- **Root CA:** tạo trust anchor cho một phạm vi PKI. Khóa gốc thường được bảo vệ nghiêm ngặt và chỉ dùng trong các hoạt động quản trị hoặc ký CA cấp dưới đã được phê duyệt.
- **Intermediate CA:** giới hạn hoạt động phát hành theo phạm vi, profile và chính sách được CA cấp trên cho phép.
- **Registration Authority (RA):** xác minh danh tính, quyền sở hữu tên hoặc quyền yêu cầu chứng chỉ trước khi CA phát hành.
- **Hệ thống phát hành:** nhận yêu cầu đã được phê duyệt, áp dụng profile và yêu cầu CA ký.
- **Relying party:** bên nhận chứng chỉ và quyết định có tin nó trong một ngữ cảnh cụ thể hay không.
- **Trust store:** tập hợp trust anchor hoặc chính sách tin cậy mà relying party sử dụng.

Không phải PKI nào cũng có đủ các thành phần tách biệt. Một tổ chức nhỏ có thể kết hợp vai trò RA và CA trong cùng một hệ thống. Tuy vậy, trách nhiệm xác minh, phê duyệt và ký vẫn cần được xác định rõ.

### Chữ ký hợp lệ không chứng minh mọi nội dung đều đúng

Chữ ký số trên chứng chỉ chứng minh chứng chỉ được ký bằng khóa riêng tương ứng với khóa công khai của issuer và nội dung không bị sửa đổi sau khi ký. Nó không chứng minh CA đã xác minh đúng quyền sở hữu tên, đã chọn đúng SAN, đã áp dụng đúng EKU hoặc đã tuân thủ chính sách.

Một chứng chỉ có thể có chữ ký toán học hoàn toàn hợp lệ nhưng vẫn được cấp sai. Đây là lý do cần kiểm tra cả nguồn tin cậy, đường dẫn, profile và danh tính.

## 2. Cấp sai chứng chỉ là gì?

Cấp sai chứng chỉ xảy ra khi CA phát hành một chứng chỉ mà nội dung hoặc quy trình cấp không đáp ứng chính sách. Sai sót có thể nằm ở định danh, quyền yêu cầu, mục đích, thời hạn, thuật toán, chuỗi CA hoặc các extension.

Ví dụ:

- Chứng chỉ chứa DNS SAN mà bên yêu cầu không kiểm soát.
- Chứng chỉ máy khách được cấp cho sai thiết bị hoặc sai tenant.
- Chứng chỉ có EKU hoặc Key Usage rộng hơn profile cho phép.
- Chứng chỉ được cấp cho một tài khoản đã bị vô hiệu hóa.
- Chứng chỉ được phát hành mà không hoàn tất bước xác minh danh tính bắt buộc.
- Chứng chỉ có thời hạn dài hơn chính sách hoặc dùng thuật toán không còn được phép.
- Chứng chỉ đầu cuối bị cấp nhầm quyền CA.
- Một CA trung gian được phát hành với Name Constraints, path length hoặc chính sách không đúng dự kiến.

### Cấp sai có thể xảy ra mà CA không bị xâm phạm

Một nhân viên có thể chọn nhầm hồ sơ thiết bị. Một quy trình tự động có thể ánh xạ sai tên. Một RA có thể phê duyệt yêu cầu mà không kiểm tra đủ bằng chứng. Một lỗi cấu hình có thể khiến profile cho phép SAN tùy ý.

Trong những trường hợp đó, khóa ký CA có thể vẫn nằm trong HSM và không bị sao chép. Vấn đề nằm ở quyền quyết định phát hành, dữ liệu đầu vào hoặc chính sách thực thi.

### Cấp sai không chỉ là lỗi nhập liệu

Một chứng chỉ cấp nhầm có thể tạo ra khả năng giả mạo danh tính trong mắt relying party. Nếu chứng chỉ chứa tên máy chủ không thuộc quyền kiểm soát của bên yêu cầu, client có thể chấp nhận endpoint giả khi kết nối tới tên đó. Nếu chứng chỉ client được ánh xạ vào một principal có quyền cao, một thiết bị hoặc workload không được phép có thể nhận quyền truy cập.

Mức độ nghiêm trọng phụ thuộc vào nơi chứng chỉ được tin cậy, mục đích sử dụng, khả năng phát hiện và thời gian chứng chỉ còn được chấp nhận.

## 3. Xâm phạm CA là gì?

CA compromise là tình trạng một phần quan trọng của CA bị kiểm soát trái phép hoặc không còn bảo đảm tính toàn vẹn. Phạm vi có thể bao gồm:

- Khóa riêng ký chứng chỉ bị sao chép hoặc sử dụng trái phép.
- Tài khoản hoặc vai trò có quyền yêu cầu CA ký bị chiếm đoạt.
- Hệ thống RA bị xâm nhập và có thể phê duyệt yêu cầu giả.
- Máy chủ phát hành bị sửa để bỏ qua profile hoặc bước kiểm tra.
- Hệ thống quản trị thay đổi trust anchor, CA hoặc chính sách.
- Quy trình ký bị lạm dụng thông qua quyền hợp lệ nhưng vượt phạm vi phê duyệt.
- HSM hoặc môi trường quản lý khóa bị xâm phạm.

### Phân biệt lộ khóa và lạm dụng quyền ký

Khóa CA có thể không rời khỏi HSM nhưng kẻ tấn công vẫn có thể gửi yêu cầu ký thông qua một tài khoản hoặc dịch vụ đã bị chiếm quyền. Trong tình huống này, thao tác mật mã diễn ra trong HSM, nhưng quyết định ký là trái phép.

Ngược lại, nếu khóa riêng bị xuất hoặc sao chép, kẻ tấn công có thể ký ngoài hệ thống CA chính thức, tùy theo loại khóa và cơ chế bảo vệ. Điều này làm giảm khả năng kiểm soát tập trung và có thể khiến các log phát hành bình thường không ghi nhận được chứng chỉ giả.

Vì vậy, “khóa không xuất được” là một kiểm soát quan trọng nhưng không đủ. Cần bảo vệ cả quyền gọi thao tác ký, quy trình phê duyệt, phần mềm điều khiển và các hệ thống quản trị liên quan.

### Root CA và intermediate CA có phạm vi ảnh hưởng khác nhau

Nếu một intermediate CA bị xâm phạm, phạm vi thường tập trung vào các chứng chỉ và nhánh mà CA đó có quyền phát hành, cùng các relying party tin nhánh đó. Nếu root CA bị xâm phạm, trust anchor nền tảng có thể không còn đáng tin và nhiều nhánh phụ thuộc có thể bị ảnh hưởng.

Không nên suy luận rằng mọi sự cố intermediate đều cần thay toàn bộ root. Cũng không nên đánh giá thấp sự cố intermediate chỉ vì root key vẫn an toàn. Phải kiểm kê các trust store, chuỗi chứng chỉ, profile và bên phụ thuộc thực tế.

## 4. Các nguyên nhân phổ biến dẫn đến cấp sai

### Xác minh quyền sở hữu tên không đầy đủ

Đối với chứng chỉ máy chủ công khai, CA cần xác minh bên yêu cầu có quyền kiểm soát tên theo quy tắc áp dụng. Nếu xác minh DNS hoặc HTTP không đúng, dùng dữ liệu cũ, hoặc chấp nhận bằng chứng không còn hiệu lực, chứng chỉ có thể được cấp cho bên không có quyền.

Rủi ro tăng khi:

- DNS zone hoặc tài khoản quản trị tên bị chiếm quyền.
- Tài nguyên xác minh tạm thời bị bỏ quên.
- Tên miền đổi chủ nhưng hồ sơ xác minh không được cập nhật.
- Quy trình xác minh không ràng buộc đúng tên, tài khoản và giao dịch cấp.
- Một bên trung gian có quyền tạo bằng chứng xác minh nhưng không được kiểm soát.

### Ánh xạ định danh sai

Trong PKI nội bộ, hệ thống có thể lấy tên từ inventory, directory, registry hoặc hệ thống quản lý thiết bị. Nếu dữ liệu không đồng bộ, chứng chỉ có thể chứa SAN của chủ thể khác.

Ví dụ, một mã thiết bị đã được tái sử dụng nhưng bản ghi cũ chưa bị nghỉ hưu. Hệ thống tự động cấp chứng chỉ cho thiết bị mới bằng danh tính của thiết bị cũ. Chữ ký CA vẫn hợp lệ, nhưng ánh xạ danh tính không đúng.

### Phê duyệt không đủ độc lập

Nếu cùng một tài khoản có thể tạo yêu cầu, thay đổi SAN, phê duyệt và kích hoạt phát hành, một lỗi hoặc tài khoản bị chiếm quyền có thể vượt qua toàn bộ quy trình.

Các thay đổi có rủi ro cao như cấp chứng chỉ CA, thay trust anchor hoặc phát hành chứng chỉ có quyền đặc biệt cần phê duyệt độc lập và bằng chứng kiểm toán.

### Profile quá rộng hoặc cấu hình sai

Profile xác định nội dung chứng chỉ được phép. Nếu profile cho phép SAN tùy ý, EKU rộng, thời hạn dài hoặc Basic Constraints không phù hợp, một yêu cầu hợp lệ về mặt cấu trúc có thể tạo ra chứng chỉ vượt quyền.

Các lỗi cấu hình thường gặp:

- Cho phép Basic Constraints CA=TRUE trong profile chứng chỉ đầu cuối.
- Cho phép Key Usage keyCertSign hoặc cRLSign ngoài nhu cầu.
- Cho phép nhiều EKU không cần thiết.
- Không giới hạn SAN theo namespace.
- Không giới hạn path length của CA trung gian khi cần.
- Thiếu hoặc xử lý sai Name Constraints.
- Không kiểm tra thuật toán, kích thước khóa và thời hạn.
- Dùng cùng một profile cho server, client, CA và thiết bị.

### Tự động hóa thiếu ràng buộc

Hệ thống cấp phát tự động có thể tăng tốc quy trình nhưng cũng nhân rộng lỗi. Nếu một API hoặc tác vụ tự động tin toàn bộ trường SAN do client gửi, lỗi trong một thành phần có thể cấp hàng loạt chứng chỉ sai.

Cần ràng buộc yêu cầu với danh tính đã xác minh, quyền của caller, profile được phép và trạng thái giao dịch. Mọi thay đổi profile phải được review và kiểm thử trước khi áp dụng rộng.

## 5. Các đường dẫn dẫn đến xâm phạm CA

### Chiếm quyền tài khoản quản trị

Tài khoản có quyền quản trị CA, thay đổi profile, tạo RA hoặc phê duyệt yêu cầu là mục tiêu có giá trị cao. Nếu một tài khoản bị chiếm, kẻ tấn công có thể sử dụng quyền hợp lệ để thay đổi cấu hình hoặc yêu cầu cấp chứng chỉ trái phép.

Biện pháp giảm thiểu gồm xác thực mạnh, quyền tối thiểu, phân tách vai trò, phê duyệt nhiều người và giám sát hành động nhạy cảm.

### Xâm nhập hệ thống RA hoặc hệ thống phát hành

Nếu hệ thống RA có thể xác nhận danh tính và gửi yêu cầu ký, việc xâm nhập RA có thể tạo ra chứng chỉ sai ngay cả khi CA key được bảo vệ. Nếu hệ thống phát hành bị sửa, nó có thể thay đổi nội dung yêu cầu, bỏ qua kiểm tra hoặc chuyển chứng chỉ sang sai người nhận.

Cần bảo vệ đường truyền và xác thực giữa RA, CA, HSM và registry; kiểm soát thay đổi phần mềm; và kiểm tra độc lập dữ liệu trước khi ký.

### Lạm dụng quyền của dịch vụ tự động

Một dịch vụ đăng ký có thể có quyền yêu cầu chứng chỉ cho nhiều thiết bị hoặc tên. Nếu credential của dịch vụ bị lộ hoặc quyền quá rộng, kẻ tấn công có thể yêu cầu chứng chỉ cho chủ thể ngoài phạm vi.

Nên cấp quyền theo tenant, namespace, profile và loại thiết bị. Tác vụ chỉ cần gia hạn chứng chỉ của một nhóm thiết bị không nên có quyền phát hành chứng chỉ CA hoặc chứng chỉ cho toàn tổ chức.

### Xâm phạm môi trường lưu trữ khóa

Khóa CA có thể được bảo vệ trong HSM hoặc môi trường mật mã chuyên dụng. Rủi ro vẫn tồn tại nếu cấu hình HSM, quyền sử dụng, backup, quy trình khôi phục hoặc thiết bị quản trị bị kiểm soát trái phép.

Cần bảo vệ toàn bộ vòng đời khóa: tạo, kích hoạt, sử dụng, sao lưu, phục hồi, luân chuyển và hủy. Việc bảo vệ chỉ tập trung vào thao tác tạo khóa là chưa đủ.

### Sai lệch trong quy trình quản trị

Một CA có thể bị suy yếu bởi quy trình thủ công thiếu kiểm soát: phê duyệt qua kênh không được lưu vết, chia sẻ tài khoản, bỏ qua bước xác minh trong tình huống khẩn cấp hoặc thay đổi trust store mà không đánh giá tác động.

Quy trình khẩn cấp cần được thiết kế trước, có giới hạn, có người chịu trách nhiệm và có hậu kiểm.

## 6. Tác động của chứng chỉ sai hoặc CA bị xâm phạm

Tác động phụ thuộc vào loại chứng chỉ, trust domain, mục đích và relying party.

| Loại sự cố | Tác động có thể xảy ra | Phạm vi thường cần đánh giá |
|---|---|---|
| Chứng chỉ máy chủ sai tên | Endpoint giả có thể được chấp nhận cho một tên cụ thể | Tên, domain, dịch vụ và client tin CA |
| Chứng chỉ client sai danh tính | Thiết bị hoặc workload không đúng có thể nhận principal của chủ thể khác | Tenant, API, gateway và dịch vụ nội bộ |
| Chứng chỉ có EKU quá rộng | Chứng chỉ có thể được dùng ngoài mục đích dự kiến nếu relying party chấp nhận | Các dịch vụ kiểm tra mục đích không đầy đủ |
| Chứng chỉ đầu cuối có quyền CA | Chủ thể có thể phát hành chứng chỉ cấp dưới nếu chuỗi và chính sách chấp nhận | Nhánh PKI và trust store phụ thuộc |
| Intermediate CA bị xâm phạm | Có thể phát hành chứng chỉ giả trong phạm vi quyền CA đó | Các chứng chỉ do intermediate phát hành và bên tin cậy |
| Root CA bị xâm phạm | Nền tảng trust anchor có thể mất độ tin cậy | Tất cả nhánh và relying party phụ thuộc root |
| Tài khoản RA bị chiếm | Yêu cầu hợp lệ về hình thức nhưng sai chủ thể có thể được phê duyệt | Các profile, namespace và tài khoản được RA quản lý |

### Rủi ro giả mạo danh tính

Một chứng chỉ sai có thể khiến bên xác thực tin rằng kết nối đến từ máy chủ, người dùng, thiết bị hoặc workload khác. Điều này có thể hỗ trợ các hành vi như giả mạo endpoint, truy cập API hoặc ký dữ liệu dưới danh tính không đúng.

### Rủi ro lan truyền qua chuỗi tin cậy

Một CA trung gian có thể phát hành nhiều chứng chỉ. Nếu nó bị xâm phạm, chỉ thu hồi một chứng chỉ đầu cuối đã phát hiện có thể không đủ. Cần đánh giá toàn bộ chứng chỉ được phát hành trong khoảng thời gian và profile có nguy cơ.

### Rủi ro vận hành và sẵn sàng

Thu hồi CA hoặc thay trust anchor có thể khiến nhiều dịch vụ ngừng kết nối nếu không có kế hoạch chuyển đổi. Ngược lại, trì hoãn chặn chứng chỉ sai có thể kéo dài khả năng giả mạo.

Ứng phó cần cân bằng tính toàn vẹn và tính sẵn sàng, nhưng không được giả định chứng chỉ bị nghi xâm phạm vẫn an toàn chỉ để tránh gián đoạn.

## 7. Kiểm soát phòng ngừa trong quy trình phát hành

### Xác minh quyền yêu cầu độc lập

Mỗi yêu cầu cần được liên kết với danh tính caller và bằng chứng quyền yêu cầu tên hoặc Device ID. Dữ liệu trong CSR chỉ là dữ liệu đề nghị; nó không phải bằng chứng quyền sở hữu.

Đối với DNS name, cần áp dụng quy trình xác minh quyền kiểm soát tên theo chính sách CA. Đối với thiết bị và workload, cần đối chiếu inventory, tenant, namespace và trạng thái đăng ký. Đối với người dùng, cần xác minh danh tính và quyền nhận chứng chỉ theo profile.

### Áp dụng profile hẹp

Mỗi loại chứng chỉ nên có profile riêng với:

- SAN được phép và namespace được phép.
- Key Usage và EKU tối thiểu cần thiết.
- Basic Constraints phù hợp với loại chứng chỉ.
- Thuật toán và tham số khóa được chấp nhận.
- Thời hạn tối đa.
- Certificate Policies nếu được sử dụng.
- Ràng buộc CA và path length phù hợp.
- Quy tắc xử lý extension không nhận diện hoặc không được phép.

Profile nên từ chối trường không mong đợi thay vì âm thầm giữ lại các extension do bên yêu cầu cung cấp.

### Phân tách nhiệm vụ

Các hoạt động sau nên được phân chia theo vai trò và rủi ro:

- Tạo hoặc sửa profile.
- Xác minh danh tính và quyền yêu cầu.
- Phê duyệt phát hành.
- Thực hiện thao tác ký.
- Quản trị trust store.
- Kiểm toán và giám sát.

Với chứng chỉ CA hoặc thay đổi trust anchor, cần cơ chế phê duyệt nhiều người (dual control hoặc multi-person approval) và ghi nhận bằng chứng độc lập.

### Kiểm soát thay đổi

Mọi thay đổi CA, profile, trust store, quyền quản trị và chính sách phát hành cần được review, phê duyệt, kiểm thử và ghi lại. Cần có khả năng xác định ai thay đổi, thay đổi gì, vào thời điểm nào và dựa trên phê duyệt nào.

Không dùng tài khoản chung cho thao tác nhạy cảm. Mỗi hành động cần gắn với danh tính người hoặc dịch vụ cụ thể.

## 8. Bảo vệ khóa CA

Khóa ký CA có ảnh hưởng lớn vì nó có thể tạo ra chứng chỉ được relying party tin cậy. Mức bảo vệ cần cao hơn khóa của một chứng chỉ đầu cuối thông thường.

### Tạo và lưu khóa

- Tạo khóa trong môi trường được kiểm soát và có hồ sơ kiểm toán.
- Ưu tiên phần cứng mật mã chuyên dụng khi mức rủi ro yêu cầu.
- Giới hạn khả năng xuất khóa và kiểm soát thao tác sử dụng.
- Bảo vệ bản sao lưu bằng quy trình riêng và phân tách quyền.
- Không đặt khóa CA trong kho mã, log, thư mục chia sẻ hoặc gói triển khai.
- Không dùng cùng khóa cho nhiều CA hoặc nhiều vai trò không liên quan.
- Có quy trình hủy khóa và vật liệu sao lưu khi kết thúc vòng đời.

### Quyền sử dụng khóa

Khóa được giữ trong HSM không đồng nghĩa mọi yêu cầu ký đều hợp lệ. Cần kiểm soát:

- Danh tính nào được yêu cầu ký.
- Profile nào được dùng.
- Nội dung chứng chỉ có được kiểm tra trước khi ký không.
- Có phê duyệt độc lập cho yêu cầu nhạy cảm không.
- HSM có log thao tác và cảnh báo bất thường không.
- Credential quản trị HSM có được bảo vệ riêng không.

Một dịch vụ ký nên nhận yêu cầu đã được xác minh và chỉ có quyền thực hiện những thao tác cần thiết. Nó không nên tự quyết định cấp danh tính dựa trên dữ liệu do client gửi.

### Root CA offline và intermediate CA hoạt động

Đối với PKI có yêu cầu bảo đảm cao, root CA có thể được giữ offline hoặc chỉ được kích hoạt trong các nghi thức quản trị có kiểm soát. Intermediate CA xử lý phát hành thường xuyên trong phạm vi đã được root cho phép.

Mô hình này giảm thời gian root key tiếp xúc với hệ thống vận hành hàng ngày. Tuy nhiên, intermediate vẫn là tài sản quan trọng và cần được bảo vệ, giám sát, giới hạn phạm vi và có kế hoạch thu hồi.

### Sao lưu và khôi phục

Sao lưu khóa CA phải được mã hóa, phân quyền, kiểm kê và kiểm thử khôi phục. Một bản sao lưu không được bảo vệ có thể trở thành đường lấy khóa. Ngược lại, nếu không thể khôi phục khóa cần thiết sau sự cố, tổ chức có thể mất khả năng quản lý chuỗi chứng chỉ.

Cần kiểm tra rằng chỉ những người được ủy quyền mới có thể khôi phục khóa, quy trình có nhiều người tham gia và mọi lần khôi phục đều được ghi nhận.

## 9. Phát hiện cấp sai và hoạt động CA bất thường

Không thể chỉ dựa vào việc CA báo phát hành thành công. Tổ chức cần kiểm tra chứng chỉ đã cấp có phù hợp với yêu cầu, profile và chủ thể được phê duyệt hay không.

### Kiểm toán hồ sơ phát hành

Mỗi chứng chỉ phát hành nên có thể liên kết với:

- Yêu cầu hoặc giao dịch đăng ký.
- Danh tính caller và người phê duyệt.
- RA hoặc dịch vụ đã xác minh.
- Profile được sử dụng.
- Subject, SAN, Key Usage, EKU và thời hạn.
- Issuer, serial number và fingerprint.
- Thời điểm phát hành và trạng thái hiện tại.

Có thể so sánh chứng chỉ được phát hành với nội dung đã được phê duyệt. Sai khác ngoài dự kiến cần tạo cảnh báo và có quy trình điều tra.

### Giám sát chứng chỉ công khai

Certificate Transparency (CT) cung cấp các log công khai về chứng chỉ TLS công khai thuộc phạm vi được áp dụng. Chủ sở hữu tên miền có thể giám sát log để phát hiện chứng chỉ được phát hành cho tên của mình mà không mong đợi.

CT giúp phát hiện và tạo khả năng kiểm toán, nhưng không thay thế xác minh của CA hoặc thu hồi. Không phải mọi chứng chỉ nội bộ, thiết bị hay mọi loại PKI đều xuất hiện trong CT log.

Các kiểm soát bổ sung có thể gồm:

- Cấu hình CAA để giới hạn CA được phép phát hành cho tên miền khi hệ sinh thái hỗ trợ.
- Theo dõi chứng chỉ mới theo domain và SAN.
- Kiểm tra chứng chỉ không mong đợi trong inventory.
- Đối chiếu serial và fingerprint với hồ sơ phát hành.
- Theo dõi thay đổi CA, profile và trust store.
- Cảnh báo yêu cầu phát hành bất thường theo số lượng, tenant, người dùng hoặc thời gian.

### Dấu hiệu cần điều tra

- Chứng chỉ được cấp cho tên hoặc Device ID ngoài namespace.
- Số lượng phát hành tăng đột biến.
- Chứng chỉ có EKU, SAN hoặc thời hạn khác profile.
- Intermediate CA phát hành loại chứng chỉ ngoài nhiệm vụ.
- Có yêu cầu ký không gắn với giao dịch đăng ký.
- Tài khoản quản trị thực hiện thay đổi ngoài lịch hoặc ngoài phê duyệt.
- HSM có hoạt động ký không tương ứng hồ sơ CA.
- Chứng chỉ xuất hiện trong CT log mà chủ sở hữu tên không yêu cầu.

Một dấu hiệu riêng lẻ chưa đủ kết luận CA đã bị xâm phạm. Cần liên kết log, yêu cầu, chứng chỉ và quyền quản trị để xác định nguyên nhân.

## 10. Phân loại và đánh giá phạm vi sự cố

Khi phát hiện chứng chỉ bất thường, trước tiên cần xác định đó là cấp sai, lạm dụng quyền RA, xâm phạm hệ thống phát hành hay xâm phạm khóa CA. Phân loại sai có thể dẫn đến phản ứng quá hẹp hoặc quá rộng.

### Các câu hỏi điều tra

1. Chứng chỉ có chữ ký của issuer nào?
2. Issuer là CA gốc, CA trung gian hay dịch vụ phát hành nội bộ?
3. Chứng chỉ có được tạo trong hệ thống phát hành chính thức không?
4. Yêu cầu đăng ký, bằng chứng xác minh và phê duyệt có tồn tại không?
5. Nội dung chứng chỉ có khớp profile và yêu cầu đã duyệt không?
6. Có dấu hiệu tài khoản hoặc dịch vụ RA bị chiếm quyền không?
7. Có dấu hiệu khóa CA được sử dụng ngoài quy trình hoặc bị sao chép không?
8. Các chứng chỉ khác được phát hành trong cùng khoảng thời gian có cùng dấu hiệu không?
9. Những trust store và relying party nào chấp nhận CA hoặc intermediate liên quan?
10. Có chứng chỉ cấp dưới nào được phát hành từ intermediate bị ảnh hưởng không?

### Xác định phạm vi theo đường dẫn tin cậy

Lập danh sách:

- Trust anchor bị ảnh hưởng hoặc cần xem xét.
- Intermediate CA và chứng chỉ cấp dưới của nó.
- Chứng chỉ đầu cuối được phát hành trong khoảng thời gian liên quan.
- Profile và namespace được CA quản lý.
- Hệ thống, ứng dụng, thiết bị và tenant tin cậy chuỗi đó.
- Bên thứ ba có bản sao hoặc trust store riêng.

Không nên chỉ tìm các chứng chỉ có cùng tên CA hiển thị. Cần dùng issuer, serial, fingerprint, AKI/SKI và dữ liệu đường dẫn phù hợp để nhận diện chính xác.

### Bảo toàn bằng chứng

Giữ bản ghi yêu cầu, phê duyệt, log CA, log HSM, thay đổi cấu hình, CT entry và dữ liệu trạng thái. Hạn chế quyền truy cập và ghi nhận người thu thập. Không đưa khóa riêng hoặc bí mật vào ticket, log điều tra hoặc kênh trao đổi thông thường.

## 11. Ứng phó khi phát hiện cấp sai chứng chỉ

Nếu CA vẫn được kiểm soát và chỉ một hoặc một số chứng chỉ được cấp sai, phản ứng có thể tập trung vào chứng chỉ và quy trình phát hành liên quan.

### Bước 1: Xác nhận và phân loại

- Xác minh chứng chỉ và issuer.
- Đối chiếu nội dung với yêu cầu, profile và hồ sơ chủ thể.
- Xác định chứng chỉ có đang được sử dụng hay không.
- Đánh giá danh tính hoặc mục đích nào bị cấp sai.
- Xác định lỗi ở RA, dữ liệu nguồn, profile, phê duyệt hay thao tác thủ công.

### Bước 2: Ngăn phát hành sai tiếp diễn

- Tạm dừng profile hoặc luồng đăng ký có lỗi nếu cần.
- Thu hồi credential hoặc quyền RA bị lạm dụng.
- Sửa cấu hình hoặc dữ liệu registry sau khi có phê duyệt.
- Tăng kiểm tra thủ công cho các yêu cầu cùng loại.
- Xác định các chứng chỉ khác có thể chịu cùng lỗi.

### Bước 3: Thu hồi và thay chứng chỉ

- Thu hồi chứng chỉ sai theo chính sách.
- Cập nhật CRL hoặc trạng thái OCSP.
- Thông báo cho relying party hoặc chủ thể bị ảnh hưởng.
- Cấp chứng chỉ thay thế sau khi xác minh lại quyền yêu cầu.
- Xác nhận dịch vụ đã chuyển sang chứng chỉ đúng.
- Kiểm tra cache và bản sao chứng chỉ cũ.

Nếu khóa riêng của CA vẫn an toàn và chỉ một chứng chỉ đầu cuối bị cấp sai, không nhất thiết phải thay toàn bộ CA. Tuy nhiên, cần đánh giá liệu lỗi có thể lặp lại trên cùng profile hoặc cùng RA hay không.

### Bước 4: Sửa nguyên nhân gốc

- Bổ sung xác minh độc lập cho định danh.
- Thu hẹp profile và quyền phát hành.
- Thêm kiểm tra tự động đối chiếu với registry.
- Tách vai trò phê duyệt và ký.
- Kiểm thử các trường hợp biên.
- Rà soát chứng chỉ đã cấp trước đó có cùng điều kiện.

## 12. Ứng phó khi CA hoặc khóa CA bị xâm phạm

Khi có bằng chứng đáng tin cậy về việc khóa CA hoặc quyền ký bị chiếm dụng, phạm vi ứng phó cần rộng hơn một chứng chỉ đầu cuối.

### Bước 1: Kiểm soát quyền ký

- Ngăn các yêu cầu ký mới từ tài khoản hoặc dịch vụ nghi bị xâm phạm.
- Cô lập hệ thống phát hành hoặc RA có nguy cơ.
- Vô hiệu hóa quyền quản trị bị lạm dụng.
- Thực hiện quy trình khóa hoặc dừng CA theo kế hoạch khẩn cấp.
- Bảo toàn log và bằng chứng trước khi thay đổi hệ thống nếu việc đó không làm tăng rủi ro.

Nếu khóa riêng có khả năng đã bị sao chép, chỉ tắt máy chủ CA không đảm bảo kẻ tấn công không thể tiếp tục ký ở nơi khác.

### Bước 2: Xác định CA và chứng chỉ bị ảnh hưởng

- Xác định khóa CA nào có thể đã bị sử dụng trái phép.
- Xác định CA trung gian, chứng chỉ CA cấp dưới và chứng chỉ đầu cuối liên quan.
- Xác định thời điểm sớm nhất có thể xảy ra xâm phạm.
- Kiểm kê chứng chỉ được phát hành trong khoảng thời gian đó.
- Xác định các relying party và trust store chấp nhận chuỗi bị ảnh hưởng.

Nếu chỉ RA bị xâm phạm nhưng khóa CA không bị lộ, vẫn cần xử lý các chứng chỉ đã được RA yêu cầu trái phép. Nếu CA key bị lộ, cần đánh giá mọi chứng chỉ có thể được tạo bằng khóa đó, kể cả chứng chỉ không xuất hiện trong log phát hành chính thức.

### Bước 3: Thu hồi intermediate hoặc loại bỏ trust anchor

Với intermediate CA bị xâm phạm, tổ chức có thể cần thu hồi chứng chỉ intermediate tại CA cấp trên và loại bỏ nó khỏi các cấu hình tin cậy hoặc danh sách CA được phép. Relying party cần nhận được trạng thái mới và không tiếp tục xây dựng đường dẫn qua intermediate đó.

Với root CA bị xâm phạm, vấn đề nghiêm trọng hơn vì root thường là trust anchor được cấu hình trực tiếp. Trust anchor thường không được xử lý như một chứng chỉ đầu cuối thông thường trong mọi cơ chế thu hồi. Tổ chức có thể phải phân phối cấu hình trust mới để loại bỏ root cũ và cài trust anchor mới.

Không nên cho rằng chỉ phát hành CRL là đủ để loại bỏ một root CA khỏi mọi trust store. Cần biết relying party quản lý trust anchor như thế nào.

### Bước 4: Tạo khóa và CA thay thế

- Tạo khóa CA mới trong môi trường được kiểm soát.
- Xác minh quy trình tạo, lưu và backup khóa.
- Thiết lập CA mới hoặc intermediate mới theo kiến trúc được phê duyệt.
- Phát hành lại chứng chỉ cần thiết sau khi xác minh lại danh tính và quyền.
- Cập nhật chuỗi tin cậy tại relying party.
- Xác nhận các dịch vụ đã ngừng chấp nhận CA hoặc chứng chỉ cũ.

Không nên dùng lại khóa bị nghi xâm phạm cho CA mới. Việc tạo chứng chỉ CA mới bằng cùng khóa cũ không khôi phục được tính bí mật hoặc độ tin cậy của khóa.

### Bước 5: Chuyển đổi và xác minh

- Kiểm tra trust store ở máy chủ, client, thiết bị và gateway.
- Kiểm tra chuỗi chứng chỉ mới và mục đích sử dụng.
- Kiểm tra CRL/OCSP và trạng thái của chứng chỉ cũ.
- Xác minh các ứng dụng từ chối chuỗi cũ.
- Theo dõi lỗi kết nối trong giai đoạn chuyển đổi.
- Duy trì danh sách hệ thống chưa cập nhật và xử lý theo mức rủi ro.

### Bước 6: Đánh giá sau sự cố

Xác định nguyên nhân gốc, thời gian phơi bày, chứng chỉ giả đã được sử dụng ở đâu, dữ liệu hoặc tài nguyên nào có thể bị truy cập và các kiểm soát nào thất bại. Lưu hồ sơ quyết định, thông báo, thu hồi và kết quả khôi phục.

## 13. Thu hồi, distrust và giới hạn của các cơ chế trạng thái

Thu hồi chứng chỉ và loại bỏ trust anchor là các thao tác khác nhau.

- **Thu hồi chứng chỉ đầu cuối:** CA đánh dấu một chứng chỉ cụ thể không còn đáng tin, thường qua CRL hoặc OCSP.
- **Thu hồi intermediate:** CA cấp trên đánh dấu chứng chỉ CA trung gian không còn đáng tin; relying party cần kiểm tra trạng thái và đường dẫn.
- **Distrust trust anchor:** relying party loại CA gốc khỏi tập tin cậy hoặc áp dụng chính sách không chấp nhận nó.
- **Chặn theo ứng dụng:** dịch vụ có thể từ chối một serial, fingerprint, issuer hoặc principal theo chính sách riêng.

### CRL và OCSP không bảo đảm mọi bên cập nhật ngay

Một số hệ thống cache CRL hoặc OCSP response. Một số thiết bị ngoại tuyến không thể lấy trạng thái mới. Một số ứng dụng có chính sách soft-fail khi không truy vấn được responder.

Do đó, khi ứng phó cần xác định:

- Relying party có kiểm tra thu hồi không?
- Kiểm tra theo CRL, OCSP hay trạng thái nội bộ?
- Thời gian cache và độ mới tối đa là bao lâu?
- Hệ thống xử lý thế nào khi responder không khả dụng?
- Có cách phân phối danh sách chặn khẩn cấp không?
- Trust anchor có được cập nhật qua cấu hình riêng không?

Không nên coi “đã đăng CRL mới” là bằng chứng rằng mọi hệ thống đã ngừng chấp nhận chứng chỉ bị ảnh hưởng.

### Chính sách fail-open và fail-closed

Nếu không thể lấy trạng thái thu hồi, fail-open có thể giữ dịch vụ hoạt động nhưng chấp nhận rủi ro chứng chỉ đã bị thu hồi vẫn được sử dụng. Fail-closed giảm rủi ro tin nhầm nhưng có thể làm gián đoạn thiết bị ngoại tuyến hoặc dịch vụ phụ thuộc.

Chính sách cần dựa trên mức độ nhạy cảm, khả năng kết nối và hậu quả của từng hành động. Các thao tác có quyền cao thường cần kiểm tra trạng thái nghiêm ngặt hơn.

## 14. Certificate Transparency và các biện pháp phát hiện bổ sung

CT log giúp công khai hóa việc phát hành chứng chỉ TLS công khai thuộc phạm vi áp dụng. Một tổ chức có thể giám sát các tên miền của mình để phát hiện chứng chỉ không mong đợi.

CT không phải hệ thống phát hiện đầy đủ cho mọi PKI:

- Chứng chỉ nội bộ thường không được ghi vào CT log công khai.
- Chứng chỉ thiết bị, client hoặc CA có thể nằm ngoài phạm vi CT.
- CT cho biết chứng chỉ đã được ghi nhận, không tự chứng minh nội dung đúng.
- Một chứng chỉ được ghi vào log vẫn có thể được cấp sai.
- Phát hiện sau phát hành không thay thế kiểm soát quyền cấp và thu hồi.

Các biện pháp bổ sung:

- **CAA:** giới hạn CA được phép phát hành cho domain khi loại chứng chỉ và hệ sinh thái hỗ trợ.
- **Inventory chứng chỉ:** đối chiếu chứng chỉ đang hoạt động với danh sách được phê duyệt.
- **Giám sát phát hành:** cảnh báo theo issuer, profile, SAN, tenant và số lượng.
- **Kiểm toán HSM:** đối chiếu thao tác ký với giao dịch đã phê duyệt.
- **Kiểm toán quản trị:** phát hiện thay đổi tài khoản, profile, trust store và quyền.
- **Kiểm tra chuỗi định kỳ:** phát hiện CA trung gian hoặc chứng chỉ cấp dưới ngoài dự kiến.

## 15. Thiết kế quy trình quản trị CA an toàn

Một CA đáng tin cậy cần cả kiểm soát kỹ thuật và kiểm soát tổ chức.

### Phân tách vai trò

Các vai trò có thể gồm:

- Người yêu cầu chứng chỉ.
- Người xác minh danh tính hoặc quyền sở hữu.
- Người phê duyệt yêu cầu.
- Người vận hành CA.
- Người quản trị HSM.
- Người quản trị trust store.
- Người kiểm toán độc lập.

Không nhất thiết mỗi vai trò phải do một cá nhân khác nhau trong mọi tổ chức, nhưng các quyền có thể tạo ra hoặc che giấu phát hành trái phép cần được phân tách tương xứng với rủi ro.

### Phê duyệt nhiều người cho thao tác nhạy cảm

Các thao tác như tạo CA, khôi phục khóa, thay trust anchor, phát hành intermediate hoặc thay đổi profile đặc quyền cần phê duyệt nhiều người. Quy trình cần xác định số người, vai trò, bằng chứng phê duyệt và cách lưu trữ.

### Kiểm soát tài khoản và phiên quản trị

- Dùng tài khoản cá nhân hoặc danh tính dịch vụ riêng.
- Bật xác thực mạnh cho quyền quản trị.
- Giới hạn quyền theo nhiệm vụ và thời gian.
- Theo dõi đăng nhập bất thường.
- Thu hồi quyền ngay khi nhân sự hoặc dịch vụ không còn nhiệm vụ.
- Không chia sẻ credential hoặc lưu trong tài liệu vận hành.
- Rà soát định kỳ quyền của người và dịch vụ.

### Quản lý thay đổi và kiểm toán

Mọi thay đổi phải có yêu cầu, người phê duyệt, thời điểm, lý do, cấu hình trước/sau và kết quả xác minh. Log cần được bảo vệ khỏi sửa đổi trái phép và gửi tới hệ thống giám sát độc lập với CA.

Kiểm toán không chỉ xem số lượng chứng chỉ. Nó cần kiểm tra mẫu yêu cầu, nội dung chứng chỉ, bằng chứng xác minh, quyền người phê duyệt và sự phù hợp với profile.

## 16. Kế hoạch chuẩn bị ứng phó sự cố CA

Không nên chờ đến khi CA bị xâm phạm mới quyết định ai có quyền dừng phát hành hoặc cách cập nhật trust store.

Một kế hoạch nên xác định:

- Người chỉ huy sự cố và nhóm PKI chịu trách nhiệm.
- Người có quyền dừng phát hành hoặc vô hiệu hóa quyền ký.
- Nơi lưu trữ log, hồ sơ phát hành và backup cần bảo toàn.
- Danh sách intermediate, trust anchor và relying party.
- Cơ chế phân phối CRL, OCSP và trust configuration.
- Cách thông báo cho khách hàng, đối tác và chủ thể chứng chỉ.
- Quy trình phát hành lại chứng chỉ và thay khóa.
- Thứ tự ưu tiên dịch vụ quan trọng.
- Cách xác minh các hệ thống đã loại bỏ trust cũ.
- Tiêu chí kết thúc sự cố và chấp nhận lại CA mới.

### Bản đồ phụ thuộc PKI

Tổ chức cần biết dịch vụ nào tin CA nào, CA nào phát hành chứng chỉ cho thiết bị hoặc workload nào, và trust store được quản lý bởi đơn vị nào. Không có inventory này, việc loại bỏ CA có thể bỏ sót một nhóm thiết bị hoặc gây gián đoạn ngoài dự kiến.

### Diễn tập

Diễn tập các tình huống khác nhau:

- Một chứng chỉ máy chủ bị cấp sai tên.
- Một RA phê duyệt yêu cầu trái phép.
- Một intermediate CA có hoạt động ký bất thường.
- Khóa intermediate có khả năng bị lộ.
- Root CA cần được thay thế.
- Một số thiết bị không thể nhận CRL hoặc trust update.

Mỗi diễn tập cần kiểm tra thời gian phát hiện, thời gian chặn phát hành, khả năng xác định phạm vi, phân phối trạng thái mới và kết quả xác minh ở relying party.

## 17. Những sai lầm thường gặp

**Cho rằng chữ ký CA hợp lệ đồng nghĩa chứng chỉ được cấp đúng.** Chữ ký chỉ xác nhận nội dung được ký bởi issuer; quyền yêu cầu và tính chính xác của SAN vẫn cần kiểm tra.

**Chỉ bảo vệ khóa CA mà bỏ qua RA và hệ thống phát hành.** Kẻ tấn công có thể lạm dụng quyền ký thông qua hệ thống hợp lệ mà không cần trích xuất khóa.

**Chỉ thu hồi chứng chỉ đầu tiên được phát hiện.** Một lỗi profile hoặc CA compromise có thể đã ảnh hưởng nhiều chứng chỉ khác.

**Cho rằng CRL hoặc OCSP lập tức cập nhật mọi client.** Cache, thiết bị ngoại tuyến và chính sách soft-fail có thể khiến chứng chỉ cũ tiếp tục được chấp nhận.

**Coi việc xóa intermediate khỏi máy chủ CA là đủ.** Relying party có thể có intermediate được cache hoặc trust store riêng. Cần phân phối và xác minh thay đổi ở các bên phụ thuộc.

**Dùng lại khóa bị nghi xâm phạm cho CA thay thế.** Tạo chứng chỉ mới bằng khóa cũ không khôi phục tính tin cậy.

**Không có inventory trust store.** Tổ chức có thể không biết những hệ thống nào tin CA hoặc nơi cần cập nhật.

**Không lưu bằng chứng phát hành.** Khi xảy ra sự cố, thiếu liên kết giữa CSR, phê duyệt, profile, serial và log ký khiến việc xác định phạm vi rất khó.

**Đặt quyền CA quá rộng cho dịch vụ tự động.** Một lỗi ở một dịch vụ có thể tạo chứng chỉ cho nhiều tenant hoặc vai trò ngoài phạm vi.

**Coi CT là giải pháp đầy đủ.** CT chỉ hỗ trợ giám sát một số loại chứng chỉ công khai và không thay thế kiểm soát nội bộ, xác minh hoặc thu hồi.

## 18. Checklist phòng ngừa và ứng phó

### Trước khi phát hành

- [ ] Danh tính và quyền yêu cầu được xác minh độc lập với nội dung CSR?
- [ ] SAN thuộc namespace mà bên yêu cầu được phép sử dụng?
- [ ] Profile giới hạn đúng EKU, Key Usage, Basic Constraints, thuật toán và thời hạn?
- [ ] Chứng chỉ CA và chứng chỉ đầu cuối dùng profile riêng?
- [ ] Yêu cầu có liên kết với caller, phê duyệt và giao dịch?
- [ ] Thay đổi profile và trust store được review, phê duyệt và kiểm thử?
- [ ] Các thao tác CA nhạy cảm có phân tách nhiệm vụ và phê duyệt nhiều người?

### Bảo vệ CA

- [ ] Khóa CA được tạo và lưu trong môi trường phù hợp với mức rủi ro?
- [ ] Quyền sử dụng khóa được giới hạn theo danh tính và profile?
- [ ] Khả năng xuất khóa và backup được kiểm soát?
- [ ] Root CA được bảo vệ tách biệt khỏi phát hành thường xuyên khi kiến trúc yêu cầu?
- [ ] Tài khoản quản trị, RA, HSM và hệ thống phát hành được bảo vệ độc lập?
- [ ] Log ký, thay đổi cấu hình và phê duyệt được lưu ở nơi khó bị sửa?
- [ ] Có kiểm thử quy trình khôi phục và thay khóa?

### Phát hiện

- [ ] Mỗi chứng chỉ phát hành có hồ sơ yêu cầu và phê duyệt tương ứng?
- [ ] Chứng chỉ được đối chiếu với profile và registry sau khi phát hành?
- [ ] Có giám sát CT cho domain công khai thuộc phạm vi?
- [ ] Có kiểm tra CAA khi phù hợp?
- [ ] Có cảnh báo phát hành bất thường và thao tác CA ngoài kế hoạch?
- [ ] Inventory bao phủ intermediate, trust anchor và relying party?

### Ứng phó

- [ ] Có người chịu trách nhiệm dừng phát hành và quyền ký khẩn cấp?
- [ ] Có thể xác định chứng chỉ, CA, profile và hệ thống phụ thuộc bị ảnh hưởng?
- [ ] Có quy trình thu hồi chứng chỉ đầu cuối và intermediate?
- [ ] Có quy trình distrust hoặc thay trust anchor nếu root bị ảnh hưởng?
- [ ] Có phương án phát hành lại chứng chỉ bằng khóa mới?
- [ ] Có cách xác minh CRL/OCSP và trust store đã được cập nhật?
- [ ] Có kế hoạch cho thiết bị ngoại tuyến và bên thứ ba?
- [ ] Có tiêu chí xác nhận khôi phục và kết thúc sự cố?

## 19. Bài tập phân tích

Một tổ chức phát hiện chứng chỉ máy chủ cho một tên miền quan trọng xuất hiện trong CT log. Đơn vị sở hữu tên miền không yêu cầu chứng chỉ này. CA phát hành xác nhận chữ ký chứng chỉ hợp lệ và khóa CA vẫn nằm trong HSM. Cùng thời gian đó, log RA cho thấy một yêu cầu đã được phê duyệt bằng tài khoản dịch vụ tự động.

Hãy phân tích:

1. Vì sao chữ ký chứng chỉ hợp lệ không chứng minh việc phát hành đúng?
2. Sự cố này có nhất thiết chứng minh khóa CA bị lộ không?
3. Cần kiểm tra những bằng chứng nào để xác định RA hoặc tài khoản dịch vụ bị lạm dụng?
4. Có cần thu hồi chứng chỉ không? Ai cần được thông báo?
5. Cần kiểm tra các chứng chỉ khác được phát hành qua cùng tài khoản hoặc profile không?
6. Làm thế nào xác định relying party nào đã chấp nhận chứng chỉ?
7. Khi nào cần thu hồi intermediate thay vì chỉ thu hồi chứng chỉ đầu cuối?
8. Nếu khóa CA thực sự bị sao chép, vì sao việc dừng máy chủ CA không đủ?
9. Nếu root CA bị ảnh hưởng, vì sao chỉ phát hành CRL có thể không loại bỏ trust anchor?
10. Kiểm soát nào cần bổ sung để tài khoản dịch vụ không thể tự yêu cầu và phê duyệt chứng chỉ ngoài phạm vi?

**Gợi ý tự kiểm tra:**

- Chữ ký hợp lệ chứng minh nội dung được ký bởi khóa issuer, không chứng minh quyền yêu cầu tên miền.
- Có thể là cấp sai do RA hoặc tài khoản tự động bị lạm dụng mà không có bằng chứng khóa CA bị lộ.
- Đối chiếu yêu cầu, caller, quyền, bằng chứng xác minh tên, profile, phê duyệt và log HSM.
- Thu hồi chứng chỉ sai, thông báo chủ sở hữu tên và relying party liên quan theo quy trình.
- Kiểm tra các chứng chỉ cùng profile, RA, tài khoản dịch vụ và khoảng thời gian.
- Dựa vào log xác thực, inventory dịch vụ và cấu hình trust để xác định phạm vi chấp nhận.
- Thu hồi intermediate khi CA trung gian hoặc khóa/quyền phát hành của nó bị xâm phạm; chỉ thu hồi chứng chỉ đầu cuối nếu sự cố giới hạn ở chứng chỉ đó.
- Nếu khóa CA bị sao chép, kẻ tấn công có thể ký ngoài máy chủ chính thức.
- Root thường là trust anchor cấu hình riêng; cần phân phối cấu hình loại bỏ root cũ và cài trust anchor mới.
- Tách quyền xác minh, phê duyệt và ký; giới hạn quyền dịch vụ theo namespace, tenant và profile.

Niềm tin PKI phụ thuộc cả tính an toàn của khóa CA lẫn tính đúng đắn của quyết định phát hành. Cấp sai chứng chỉ có thể xuất phát từ dữ liệu, profile hoặc quy trình RA dù khóa ký vẫn được bảo vệ; xâm phạm CA có thể cho phép tạo chứng chỉ trái phép trên phạm vi rộng hơn. Phòng ngừa cần kết hợp xác minh quyền yêu cầu, profile hẹp, phân tách nhiệm vụ, bảo vệ khóa và kiểm toán độc lập. Khi xảy ra sự cố, phải xác định đúng phạm vi CA và relying party, thu hồi hoặc loại bỏ trust phù hợp, cấp lại bằng khóa an toàn và xác minh rằng các hệ thống phụ thuộc đã ngừng chấp nhận chuỗi bị ảnh hưởng.
