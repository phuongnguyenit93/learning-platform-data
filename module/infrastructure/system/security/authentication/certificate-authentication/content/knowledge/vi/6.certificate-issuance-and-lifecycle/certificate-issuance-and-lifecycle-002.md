# Thiết lập tin cậy ban đầu khi đăng ký chứng chỉ

Đăng ký chứng chỉ (certificate enrollment) là quá trình một chủ thể yêu cầu cấp chứng chỉ, chứng minh danh tính hoặc quyền đại diện, nhận chứng chỉ từ tổ chức phát hành và đưa chứng chỉ vào sử dụng. Quá trình này có một bài toán nền tảng: trước khi nhận được chứng chỉ đầu tiên, bên yêu cầu cần biết mình đang trao đổi với đúng CA hoặc dịch vụ đăng ký; đồng thời CA cần biết yêu cầu đến từ đúng chủ thể và khóa công khai trong yêu cầu thuộc quyền kiểm soát của chủ thể đó.

Bài toán này được gọi là thiết lập tin cậy ban đầu (initial trust establishment hoặc trust bootstrap). Nếu hai bên chỉ trao đổi chứng chỉ và thông tin xác minh qua cùng một kênh chưa được xác thực, kẻ tấn công có thể thay thế cả hai phía. Vì vậy, quy trình phải có một cơ sở tin cậy ban đầu được thiết lập độc lập, chẳng hạn trust anchor được cài sẵn, fingerprint được xác minh qua kênh riêng, quy trình cấp phát thiết bị có kiểm soát hoặc một danh tính quản trị đã được xác thực.

Bài học trình bày cách thiết lập tin cậy ban đầu khi đăng ký chứng chỉ, từ xác định CA, xác thực bên yêu cầu, chứng minh quyền sở hữu khóa đến kiểm tra chứng chỉ được cấp. Nội dung thuộc phạm vi bảo mật và PKI tổng quát, không phụ thuộc ngôn ngữ lập trình hay nền tảng triển khai.

## 1. Đăng ký chứng chỉ và thiết lập tin cậy ban đầu

Đăng ký chứng chỉ là quy trình đưa một yêu cầu chứng chỉ từ chủ thể đến CA hoặc một dịch vụ đăng ký được ủy quyền. Chủ thể có thể là người dùng, máy chủ, thiết bị, dịch vụ hoặc workload. CA có trách nhiệm phát hành chứng chỉ theo chính sách; một Registration Authority (RA) có thể thực hiện một phần công việc xác minh danh tính và phê duyệt yêu cầu thay mặt CA.

Thiết lập tin cậy ban đầu là bước tạo ra cơ sở để các bên tin đúng đối tượng trước khi trao đổi thông tin nhạy cảm hoặc chấp nhận chứng chỉ mới. Nó trả lời những câu hỏi như:

- Bên yêu cầu có đang kết nối tới đúng dịch vụ đăng ký hoặc CA không?
- CA có đang nhận yêu cầu từ đúng người, thiết bị hoặc tổ chức được khai báo không?
- Khóa công khai trong yêu cầu có liên kết với khóa riêng mà chủ thể kiểm soát không?
- Yêu cầu có được phép cấp chứng chỉ cho danh tính và mục đích đã nêu không?
- Chứng chỉ nhận về có thực sự được phát hành cho yêu cầu vừa gửi không?

Hai chiều tin cậy cần được xem xét riêng:

| Chiều tin cậy | Bên cần xác minh | Mục tiêu |
|---|---|---|
| Chủ thể tin dịch vụ đăng ký | CA, RA hoặc dịch vụ enrollment | Tránh gửi khóa công khai, thông tin định danh hoặc yêu cầu tới kẻ giả mạo |
| Dịch vụ đăng ký tin chủ thể | Người dùng, thiết bị hoặc dịch vụ yêu cầu | Ngăn cấp chứng chỉ cho danh tính không được xác thực hoặc không được phép |

Một quy trình chỉ xác thực máy chủ đăng ký mà không xác thực người yêu cầu có thể cấp chứng chỉ sai chủ thể. Ngược lại, CA xác thực người yêu cầu nhưng chủ thể không xác minh được CA có thể gửi yêu cầu tới kẻ tấn công và nhận về chứng chỉ giả. Cả hai chiều đều cần được thiết kế.

## 2. Các vai trò trong quy trình enrollment

Tùy mô hình PKI, một hoặc nhiều vai trò có thể do cùng một tổ chức hoặc dịch vụ đảm nhiệm.

| Vai trò | Trách nhiệm |
|---|---|
| Chủ thể yêu cầu (requester/subject) | Khởi tạo yêu cầu, cung cấp thông tin định danh và khóa công khai, chứng minh quyền kiểm soát khóa |
| Registration Authority (RA) | Xác minh danh tính, kiểm tra điều kiện và phê duyệt yêu cầu theo thẩm quyền |
| Certificate Authority (CA) | Phát hành, ký và quản lý chứng chỉ theo chính sách |
| Dịch vụ enrollment | Tiếp nhận yêu cầu, điều phối xác thực, phê duyệt và trả kết quả |
| Người quản trị hoặc người phê duyệt | Xác nhận yêu cầu cần phê duyệt thủ công hoặc ngoại lệ |
| Bên sử dụng chứng chỉ (relying party) | Kiểm tra chứng chỉ và áp dụng chính sách khi xác thực chủ thể |

Trong một PKI nhỏ, CA có thể trực tiếp xác minh và cấp chứng chỉ. Trong tổ chức lớn, RA có thể thực hiện kiểm tra danh tính, hệ thống quản lý thiết bị có thể xác nhận trạng thái thiết bị, còn CA chỉ phát hành khi nhận được yêu cầu đã được phê duyệt.

Việc phân tách vai trò giúp giới hạn quyền. Người xác minh danh tính không nhất thiết được phép truy cập khóa riêng CA; người vận hành CA không nhất thiết có quyền tự phê duyệt mọi yêu cầu. Quyền hạn cần được xác định bằng chính sách và được ghi lại.

## 3. Vấn đề vòng tròn khi thiết lập tin cậy lần đầu

Một tình huống thường gặp là chủ thể cần chứng chỉ để xác thực CA, nhưng lại phải kết nối tới CA để xin chứng chỉ đầu tiên. Nếu chứng chỉ CA chỉ được tải từ chính kết nối chưa xác thực đó, quy trình có thể rơi vào vòng tròn:

1. Chủ thể cần tin chứng chỉ CA để xác thực dịch vụ enrollment.
2. Chủ thể chưa có chứng chỉ hoặc trust anchor của CA.
3. Chủ thể tải chứng chỉ CA từ dịch vụ enrollment chưa xác thực.
4. Kẻ tấn công có thể thay chứng chỉ CA bằng khóa của họ.
5. Chủ thể dùng khóa giả để xác minh các chứng chỉ tiếp theo và tin nhầm danh tính.

Việc chứng chỉ CA tự ký có chữ ký hợp lệ không giải quyết được vòng tròn này. Kẻ tấn công cũng có thể tạo một CA tự ký của riêng họ. Điều cần thiết là một cách xác minh độc lập khóa công khai hoặc danh tính của CA trước khi tin cậy nó.

Nguyên tắc quan trọng:

`Không thể dùng một kênh chưa được xác thực để tự chứng minh rằng chính kênh đó đáng tin cậy.`

Quy trình bootstrap phải đưa vào một cơ sở tin cậy có trước hoặc một phương thức xác minh ngoài băng (out-of-band) được kiểm soát.

## 4. Các cách thiết lập trust anchor ban đầu

Có nhiều cách để cung cấp thông tin tin cậy đầu tiên. Việc lựa chọn phụ thuộc vào quy mô, mức độ kiểm soát thiết bị, rủi ro và khả năng vận hành.

### 4.1. Cài sẵn trust anchor

Thiết bị hoặc hệ thống được cấp phát với chứng chỉ gốc hoặc khóa công khai của CA đã được tổ chức phê duyệt. Trust anchor có thể được cài trong quá trình sản xuất, chuẩn bị thiết bị, cài đặt hệ thống hoặc cấp phát nội bộ.

Cách này phù hợp khi tổ chức kiểm soát được chuỗi cung ứng hoặc quy trình provision thiết bị. Cần bảo vệ quy trình tạo ảnh hệ thống, kho cấu hình và quyền thay đổi trust store. Một trust anchor cài sẵn nhưng có thể bị thay thế bởi người không có thẩm quyền sẽ không tạo ra cơ sở tin cậy vững chắc.

### 4.2. Xác minh fingerprint qua kênh độc lập

Chủ thể lấy chứng chỉ CA từ dịch vụ enrollment, sau đó so sánh fingerprint của chứng chỉ hoặc khóa công khai với giá trị nhận được qua một kênh độc lập đã xác thực.

Ví dụ, quản trị viên có thể cung cấp fingerprint thông qua hệ thống quản trị có chữ ký, quy trình bàn giao trực tiếp hoặc một kênh liên lạc đã xác minh danh tính. Hai bên phải thống nhất fingerprint được tính trên toàn bộ chứng chỉ hay trên Subject Public Key Info (SPKI), cũng như thuật toán băm được sử dụng.

Nếu chứng chỉ và fingerprint đều được tải từ cùng một nguồn không đáng tin cậy, kẻ tấn công có thể thay cả hai. Phép so sánh khi đó không xác minh được nguồn gốc.

### 4.3. Cấp phát qua một hệ thống quản trị đã tin cậy

Một tổ chức có thể dùng hệ thống quản lý thiết bị hoặc danh tính đã được xác thực để phân phối trust anchor. Ví dụ, thiết bị đã được đăng ký trong quy trình cấp phát có kiểm soát sẽ nhận cấu hình CA thông qua kênh quản trị được bảo vệ.

Niềm tin khi đó dựa trên hệ thống quản trị và quy trình định danh thiết bị. Cần bảo đảm danh tính quản trị, quyền phân phối, tính toàn vẹn của cấu hình và khả năng kiểm toán.

### 4.4. Xác thực qua một trust anchor có sẵn

Một chủ thể có thể đã có chứng chỉ hoặc thông tin tin cậy của một CA cấp cao hơn. Dịch vụ enrollment mới có thể được xác thực qua chuỗi chứng thực kết thúc tại trust anchor đã có.

Cách này cho phép chuyển tiếp từ miền tin cậy cũ sang miền tin cậy mới, nhưng việc chuyển đổi cần được phê duyệt và giới hạn. Không nên tự động tin một CA mới chỉ vì nó được giới thiệu bởi một dịch vụ mà chưa xác minh.

### 4.5. Ghép nối thiết bị có xác nhận

Một thiết bị mới có thể được ghép nối với hệ thống quản trị thông qua mã dùng một lần, kênh vật lý có kiểm soát, thông tin kích hoạt hoặc quy trình xác nhận từ người có thẩm quyền. Mã ghép nối cần có thời hạn ngắn, phạm vi sử dụng giới hạn và cơ chế chống dùng lại.

Mã ghép nối chỉ tạo niềm tin khi cách phân phối và xác nhận mã được bảo vệ. Một mã công khai in trên thiết bị và có thể bị sao chép không nhất thiết chứng minh người đang đăng ký là chủ sở hữu hợp lệ.

## 5. Xác thực dịch vụ đăng ký trước khi gửi yêu cầu

Trước khi gửi thông tin enrollment, chủ thể cần xác minh dịch vụ mà mình đang liên hệ. Tùy giao thức, việc này có thể dựa trên chứng chỉ máy chủ, trust anchor nội bộ, pinning hoặc một cơ chế xác thực kênh tương đương.

Quy trình tổng quát:

1. Xác định đúng địa chỉ hoặc định danh dịch vụ enrollment từ cấu hình đáng tin cậy.
2. Thiết lập kênh giao tiếp được bảo vệ.
3. Xác minh chứng chỉ máy chủ hoặc thông tin xác thực của dịch vụ.
4. Kiểm tra chuỗi chứng thực, thời hạn, danh tính và mục đích sử dụng.
5. Xác minh rằng dịch vụ được phép tiếp nhận loại yêu cầu đang thực hiện.
6. Chỉ gửi dữ liệu enrollment sau khi xác thực dịch vụ thành công.

Nếu dùng chứng chỉ máy chủ, cần so khớp tên hoặc định danh dịch vụ theo quy tắc của giao thức. Chứng chỉ có chữ ký hợp lệ nhưng sai tên dịch vụ vẫn không xác thực được đúng endpoint. Nếu sử dụng CA riêng, trust anchor tương ứng phải được phân phối và cấu hình trước.

Không nên tắt kiểm tra chứng chỉ để vượt qua lỗi enrollment. Nếu chứng chỉ dịch vụ không hợp lệ, cần xác định nguyên nhân như sai tên, hết hạn, chuỗi CA thiếu, trust anchor chưa được cài hoặc trạng thái thu hồi không xác định, rồi xử lý theo chính sách.

## 6. Xác minh danh tính của bên yêu cầu

CA hoặc RA cần biết ai đang yêu cầu chứng chỉ và chủ thể có quyền yêu cầu danh tính đó hay không. Việc xác minh phụ thuộc loại chủ thể và mức độ nhạy cảm của chứng chỉ.

Một số bằng chứng có thể được sử dụng:

- Tài khoản tổ chức đã được xác thực và có quyền đăng ký.
- Danh tính người dùng đã được xác minh theo chính sách định danh.
- Bản ghi thiết bị được tạo trong quy trình cấp phát có kiểm soát.
- Quyền kiểm soát tên miền hoặc tài nguyên cần được chứng nhận.
- Thông tin định danh do một hệ thống quản trị đáng tin cậy cung cấp.
- Phê duyệt của người có thẩm quyền hoặc quy trình hai người kiểm soát.
- Bằng chứng sở hữu thiết bị hoặc thuộc tính bảo mật được xác nhận qua một cơ chế tin cậy.

Cần phân biệt **xác thực** và **ủy quyền**:

- Xác thực trả lời: bên yêu cầu là ai hoặc đang kiểm soát danh tính nào?
- Ủy quyền trả lời: bên đó có được phép yêu cầu chứng chỉ cho danh tính, mục đích và phạm vi này không?

Một người dùng đăng nhập hợp lệ không có nghĩa họ được quyền yêu cầu chứng chỉ cho mọi tên máy chủ hoặc vai trò quản trị. CA phải kiểm tra quyền theo hồ sơ cấp phát.

### Xác minh danh tính theo loại chủ thể

| Chủ thể | Ví dụ bằng chứng | Điều cần tránh |
|---|---|---|
| Cá nhân | Danh tính đã xác minh, tài khoản được phê duyệt, quy trình xác nhận của tổ chức | Chỉ dựa vào địa chỉ email tự khai |
| Máy chủ hoặc dịch vụ | Quyền kiểm soát tên miền, bản ghi tài sản, cấu hình được quản trị | Chỉ dựa vào tên máy chủ do requester gửi |
| Thiết bị | Bản ghi cấp phát, định danh phần cứng, xác nhận từ hệ thống quản lý | Chấp nhận mọi thiết bị biết được endpoint enrollment |
| Workload | Danh tính workload do hệ thống điều phối hoặc nền tảng tin cậy xác nhận | Cho phép workload tự khai namespace hoặc service identity |
| Tổ chức | Hồ sơ pháp lý hoặc quy trình xác minh được quy định | Chỉ dựa vào tên tổ chức trong yêu cầu |

Mức độ xác minh phải tương xứng với rủi ro và loại chứng chỉ. Chứng chỉ cho thiết bị có quyền truy cập dữ liệu nhạy cảm cần quy trình mạnh hơn một chứng chỉ dùng trong môi trường thử nghiệm cô lập.

## 7. Certificate Signing Request và bằng chứng sở hữu khóa

Sau khi tạo cặp khóa, chủ thể thường gửi Certificate Signing Request (CSR) chứa khóa công khai và các thông tin yêu cầu. CSR có thể được ký bằng khóa riêng tương ứng để chứng minh quyền kiểm soát khóa (proof of possession, PoP).

Quy trình khái quát:

`Tạo cặp khóa → Tạo CSR → Ký CSR bằng khóa riêng → Gửi CSR → CA/RA kiểm tra → Cấp chứng chỉ`

PoP giúp CA xác nhận requester có thể thực hiện thao tác ký bằng khóa riêng tương ứng với khóa công khai trong CSR. Nó không chứng minh requester là người hoặc tổ chức được ghi trong Subject, cũng không chứng minh họ có quyền đối với tên DNS hoặc tài nguyên được yêu cầu.

Ví dụ, một người có thể tự tạo khóa, đưa tên `payroll.example.invalid` vào yêu cầu và ký CSR hợp lệ. Chữ ký CSR chứng minh quyền kiểm soát khóa, nhưng không chứng minh người đó kiểm soát tên miền hoặc được tổ chức cho phép vận hành dịch vụ payroll.

Do đó, CA cần kiểm tra cả hai loại bằng chứng:

| Bằng chứng | Xác nhận điều gì? |
|---|---|
| Proof of possession | Requester kiểm soát khóa riêng tương ứng với khóa công khai trong yêu cầu |
| Identity/authorization proof | Requester được xác minh là chủ thể hoặc được ủy quyền yêu cầu danh tính đó |

### Ai nên tạo khóa riêng?

Trong nhiều trường hợp, chủ thể tạo khóa riêng tại nơi khóa sẽ được sử dụng và chỉ gửi khóa công khai trong CSR. Cách này giảm nhu cầu truyền khóa riêng qua mạng hoặc lưu tại bên cấp chứng chỉ.

Một số quy trình có thể cho phép CA hoặc hệ thống quản lý khóa tạo khóa thay mặt chủ thể. Nếu dùng mô hình này, cần có kiểm soát bảo mật riêng về việc tạo, phân phối, lưu trữ và bàn giao khóa riêng. Không được gửi khóa riêng trong CSR hoặc qua kênh enrollment thông thường.

Khóa riêng cần được bảo vệ phù hợp với giá trị của chứng chỉ. Có thể dùng kho khóa được kiểm soát, phần cứng bảo mật hoặc cơ chế quản lý khóa chuyên dụng. Quyền truy cập, sao lưu, phục hồi và luân chuyển phải được xác định.

## 8. Kiểm tra nội dung yêu cầu và hồ sơ cấp phát

Thông tin trong CSR hoặc yêu cầu enrollment phần lớn do requester cung cấp. CA không được mặc định rằng các trường đó đã được xác minh chỉ vì CSR có chữ ký hợp lệ.

Trước khi cấp, cần kiểm tra:

- Subject và các tên SAN có phù hợp với danh tính đã xác minh không?
- Requester có quyền yêu cầu từng định danh đó không?
- Khóa công khai có thuật toán, tham số và kích thước được chấp nhận không?
- Mục đích sử dụng có phù hợp với loại chủ thể và chính sách không?
- Key Usage, Extended Key Usage, Basic Constraints và các extension có được thiết lập theo hồ sơ không?
- Thời hạn chứng chỉ có nằm trong giới hạn chính sách không?
- Có yêu cầu phê duyệt thủ công hoặc kiểm soát hai người không?
- Có yêu cầu kiểm tra trùng lặp, thay thế hoặc thu hồi chứng chỉ cũ không?

CA thường dùng certificate profile để quy định trường nào được phép, trường nào do CA tự thiết lập và giá trị nào requester không được tự chọn. Hồ sơ này giúp tránh việc requester tự khai đặc quyền, chẳng hạn yêu cầu `CA:TRUE` hoặc thêm EKU vượt quá quyền được cấp.

### Không tin các trường tự khai

Một CSR có thể chứa tên tổ chức, tên máy chủ hoặc thuộc tính khác. Những giá trị đó là dữ liệu đầu vào, không phải bằng chứng. RA/CA cần so sánh với nguồn định danh và quyền đã được xác minh.

Nếu requester yêu cầu chứng chỉ cho nhiều SAN, từng định danh cần được kiểm tra theo chính sách. Việc chứng minh quyền kiểm soát một tên không tự động cấp quyền cho tất cả tên còn lại.

## 9. Chống phát lại và liên kết yêu cầu với phiên đăng ký

Kẻ tấn công có thể ghi lại một yêu cầu enrollment hợp lệ rồi gửi lại sau đó để gây cấp phát lặp, thay đổi trạng thái hoặc khai thác một phiên đăng ký cũ. Quy trình cần ràng buộc yêu cầu với phiên, thời điểm hoặc thử thách cụ thể.

Các biện pháp thường dùng:

- Nonce hoặc challenge có giá trị ngẫu nhiên, thời hạn ngắn và chỉ được sử dụng một lần.
- Mã giao dịch hoặc định danh yêu cầu duy nhất.
- Thời gian hết hạn và kiểm tra độ mới của thông điệp.
- Chữ ký hoặc MAC ràng buộc dữ liệu với challenge và ngữ cảnh đăng ký.
- Trạng thái phía máy chủ để phát hiện yêu cầu đã được xử lý.
- Cơ chế idempotency được thiết kế rõ ràng cho thao tác gửi lại an toàn.

Một challenge dùng để chứng minh quyền sở hữu khóa phải được liên kết với khóa công khai hoặc phiên đăng ký đang kiểm tra. Nếu challenge có thể bị dùng lại, kẻ tấn công có thể phát lại bằng chứng cũ.

Chống phát lại không thay thế xác thực danh tính. Một yêu cầu mới và có chữ ký hợp lệ vẫn có thể đến từ requester không được phép. CA cần kiểm tra cả tính mới, PoP, danh tính và quyền.

## 10. Phê duyệt và phát hành chứng chỉ

Sau khi xác thực dịch vụ, xác minh requester, kiểm tra CSR và chính sách, yêu cầu có thể được chuyển đến bước phê duyệt. Mức phê duyệt tùy loại chứng chỉ và rủi ro.

Một số yêu cầu có thể được tự động cấp nếu danh tính được xác minh qua một hệ thống đáng tin cậy và profile cho phép. Các yêu cầu nhạy cảm có thể cần người phê duyệt, kiểm soát hai người hoặc xác nhận bổ sung.

Trước khi phát hành, CA cần bảo đảm:

1. Yêu cầu đã được xác thực và ủy quyền.
2. Proof of possession hợp lệ.
3. Khóa công khai đáp ứng chính sách.
4. Các thuộc tính chứng chỉ được tạo theo profile đã phê duyệt.
5. Thời hạn, số sê-ri, thuật toán ký và các extension được thiết lập đúng.
6. Quyết định cấp phát được ghi lại với thông tin kiểm toán cần thiết.

CA ký phần nội dung chứng chỉ theo thuật toán được chấp nhận. Khóa riêng CA cần được bảo vệ riêng, vì việc lộ khóa CA có thể ảnh hưởng tới nhiều chứng chỉ và nhiều chủ thể.

## 11. Xác minh chứng chỉ sau khi nhận

Việc nhận được một tệp chứng chỉ không có nghĩa quá trình enrollment đã hoàn tất. Chủ thể cần xác minh chứng chỉ được trả về có đúng với yêu cầu và có thể sử dụng theo chính sách hay không.

Các kiểm tra nên gồm:

- **Khớp khóa công khai:** khóa công khai trong chứng chỉ phải tương ứng với khóa mà requester dự định sử dụng.
- **Khớp danh tính:** Subject và SAN phải phản ánh danh tính đã được phê duyệt.
- **Khớp mục đích:** Key Usage và EKU phải phù hợp với mục đích đăng ký.
- **Chuỗi chứng thực:** chữ ký CA và các chứng chỉ trung gian phải dẫn đến trust anchor đã được chấp nhận.
- **Thời hạn:** notBefore và notAfter phải phù hợp với thời điểm và chính sách.
- **Trạng thái:** chứng chỉ không bị thu hồi hoặc bị đánh dấu không hợp lệ theo chính sách.
- **Thuộc tính bảo mật:** thuật toán, kích thước khóa, profile và các extension critical phải được chấp nhận.

Nếu chứng chỉ trả về chứa khóa công khai khác với khóa trong yêu cầu, chủ thể không được cài đặt nó như chứng chỉ cho khóa ban đầu. Cần xác định lỗi hoặc yêu cầu cấp phát lại theo quy trình đã xác thực.

Chủ thể cũng nên xác minh rằng chứng chỉ được phát hành bởi CA mong đợi. Một chứng chỉ tự ký hoặc chứng chỉ từ CA không nằm trong miền tin cậy không thể được chấp nhận chỉ vì nó được trả về trong phản hồi enrollment.

## 12. Các giao thức enrollment và giới hạn của chúng

Có nhiều giao thức hỗ trợ đăng ký chứng chỉ, ví dụ ACME, EST và SCEP. Chúng cung cấp cơ chế trao đổi yêu cầu, challenge, xác thực hoặc phân phối chứng chỉ trong các môi trường khác nhau.

| Giao thức | Mục đích thường gặp | Điểm cần lưu ý về trust bootstrap |
|---|---|---|
| ACME | Tự động hóa cấp và gia hạn chứng chỉ, thường dùng cho xác thực kiểm soát tên miền | Challenge chứng minh quyền kiểm soát định danh theo loại challenge; endpoint ACME và tài khoản vẫn cần được xác thực theo thiết kế |
| EST | Enrollment qua kênh được bảo vệ, thường gắn với xác thực máy khách và CA | Cần bootstrap chứng chỉ CA và thông tin xác thực client theo profile |
| SCEP | Enrollment và quản lý chứng chỉ trong một số môi trường thiết bị | Cần xác minh chứng chỉ CA và bảo vệ thông tin challenge/đăng ký theo chính sách |

Tên giao thức không tự giải quyết mọi vấn đề tin cậy. Cấu hình yếu, xác minh endpoint không đầy đủ, challenge có thể phát lại hoặc quyền enrollment quá rộng vẫn có thể làm quy trình mất an toàn.

Khi chọn giao thức, cần đánh giá mô hình danh tính, cách xác thực hai chiều, phương pháp chứng minh quyền kiểm soát khóa, cơ chế chống phát lại, cách phân phối trust anchor và khả năng thu hồi. Giao thức cần được triển khai đúng profile và phiên bản được tổ chức chấp nhận.

## 13. Thiết lập tin cậy ban đầu cho thiết bị mới

Thiết bị mới là tình huống bootstrap phổ biến vì nó có thể chưa có chứng chỉ tổ chức hoặc chưa có trust anchor của PKI nội bộ.

Một quy trình cấp phát có kiểm soát có thể gồm:

1. Tổ chức tạo bản ghi thiết bị và gắn thiết bị với một định danh quản lý.
2. Thiết bị nhận một thông tin kích hoạt hoặc danh tính ban đầu qua chuỗi cung ứng hoặc quy trình bàn giao được bảo vệ.
3. Thiết bị xác thực hệ thống enrollment bằng trust anchor đã cài sẵn hoặc bằng thông tin được xác minh độc lập.
4. Hệ thống enrollment xác minh thiết bị dựa trên bản ghi cấp phát và bằng chứng được chấp nhận.
5. Thiết bị tạo khóa riêng tại nơi lưu trữ được bảo vệ và tạo CSR.
6. RA kiểm tra danh tính, trạng thái thiết bị, profile và quyền đăng ký.
7. CA phát hành chứng chỉ và trả về qua kênh đã xác thực.
8. Thiết bị xác minh chứng chỉ, cài đặt và kiểm tra khả năng sử dụng.
9. Hệ thống ghi nhận serial number, chủ thể, khóa, thời hạn và trạng thái cấp phát.

Nếu dùng attestation hoặc bằng chứng phần cứng, cần xác định rõ nguồn gốc trust anchor xác minh attestation, thuộc tính nào được bảo đảm và cách xử lý khi bằng chứng không đầy đủ. Một giá trị định danh phần cứng tự khai không tương đương với attestation đã được xác thực.

## 14. Quản lý thông tin kích hoạt và bí mật enrollment

Một số quy trình enrollment dùng mã kích hoạt, mật khẩu một lần, shared secret hoặc token để liên kết requester với bản ghi đã được phê duyệt. Những thông tin này có thể trở thành chìa khóa để kẻ tấn công đăng ký chứng chỉ nếu bị lộ.

Cần áp dụng các nguyên tắc:

- Tạo thông tin kích hoạt với độ khó đoán phù hợp và thời hạn giới hạn.
- Gắn thông tin kích hoạt với một chủ thể, thiết bị, profile và mục đích cụ thể.
- Giới hạn số lần thử và phát hiện hành vi đoán mã.
- Không tái sử dụng mã sau khi hoàn tất hoặc hết hạn.
- Truyền thông tin qua kênh bảo vệ và tránh ghi vào log ở dạng rõ.
- Thu hồi hoặc vô hiệu hóa ngay khi nghi ngờ bị lộ.
- Không dùng cùng một bí mật enrollment cho nhiều thiết bị hoặc nhiều chủ thể nếu chính sách không cho phép.
- Ghi lại việc phát hành, sử dụng và hủy token để phục vụ kiểm toán.

Token hợp lệ chỉ chứng minh requester sở hữu token. Nó không tự chứng minh danh tính con người hoặc quyền đối với mọi thuộc tính trong CSR. Token cần được ràng buộc với hồ sơ đã xác minh.

## 15. Lỗi thường gặp trong trust bootstrap

| Lỗi | Rủi ro | Cách xử lý |
|---|---|---|
| Tải chứng chỉ CA qua kênh chưa xác thực rồi tin ngay | Kẻ tấn công có thể thay CA | Xác minh trust anchor qua nguồn độc lập |
| Chỉ xác thực máy chủ enrollment | Kẻ tấn công có thể gửi yêu cầu dưới danh tính giả | Xác thực và ủy quyền requester |
| Chỉ kiểm tra chữ ký CSR | Chứng minh kiểm soát khóa nhưng không chứng minh danh tính | Thực hiện identity proofing riêng |
| Tin mọi trường Subject/SAN trong CSR | Cấp chứng chỉ cho định danh không được phép | Đối chiếu với nguồn định danh và profile |
| Cho phép requester tự chọn EKU hoặc CA:TRUE | Cấp quyền vượt mức | CA thiết lập extension theo profile |
| Dùng token kích hoạt lâu dài hoặc dùng chung | Token bị lộ có thể bị tái sử dụng | Giới hạn thời gian, phạm vi và số lần dùng |
| Không chống phát lại | Yêu cầu hoặc challenge cũ có thể bị gửi lại | Dùng nonce, transaction ID và trạng thái một lần |
| Tắt xác minh chứng chỉ để enrollment thành công | Mở đường cho endpoint giả mạo | Sửa cấu hình trust bootstrap và xử lý lỗi đúng quy trình |
| Không kiểm tra chứng chỉ trả về | Có thể cài nhầm khóa, danh tính hoặc CA | Đối chiếu chứng chỉ với CSR và chính sách |
| Không ghi lại quyết định cấp phát | Khó điều tra và thu hồi khi có sự cố | Lưu audit trail có bảo vệ toàn vẹn |

## 16. Kiểm thử quy trình enrollment

Kiểm thử cần bao phủ cả trường hợp thành công và thất bại. Mục tiêu là xác nhận hệ thống chỉ cấp chứng chỉ khi tất cả điều kiện tin cậy cần thiết được đáp ứng.

| Trường hợp kiểm thử | Kết quả mong đợi |
|---|---|
| Trust anchor đúng và endpoint hợp lệ | Chủ thể có thể xác thực dịch vụ enrollment |
| Chứng chỉ endpoint có tên không khớp | Từ chối kết nối hoặc enrollment |
| Fingerprint CA không khớp giá trị độc lập | Không cài hoặc tin CA |
| CSR có chữ ký hợp lệ nhưng danh tính không được xác minh | Không cấp chứng chỉ |
| CSR chứa khóa yếu hoặc thuật toán bị cấm | Từ chối theo profile |
| Requester không có quyền yêu cầu SAN được nêu | Không cấp định danh đó |
| Challenge đã hết hạn hoặc đã dùng | Từ chối yêu cầu |
| Token kích hoạt sai hoặc đã bị thu hồi | Từ chối và ghi nhận sự kiện |
| Chứng chỉ trả về có khóa công khai khác CSR | Không cài chứng chỉ |
| Chứng chỉ trả về sai EKU hoặc SAN | Từ chối sử dụng và xử lý theo quy trình |
| CA trung gian không dẫn đến trust anchor được chấp nhận | Không chấp nhận đường dẫn |
| Hệ thống không truy cập được dịch vụ kiểm tra thu hồi | Xử lý theo chính sách trạng thái không xác định |

Ngoài kiểm thử chức năng, cần kiểm thử quy trình vận hành: ai có thể phê duyệt, cách thay trust anchor, cách thu hồi token, cách xử lý khi RA hoặc CA ngừng hoạt động và cách khôi phục enrollment sau sự cố.

## 17. Kiểm toán và bằng chứng của quá trình cấp phát

Enrollment là một quyết định bảo mật. Hệ thống cần lưu đủ bằng chứng để trả lời ai đã yêu cầu, ai đã xác minh, yêu cầu nào được phê duyệt và chứng chỉ nào được phát hành.

Thông tin kiểm toán có thể gồm:

- Mã giao dịch hoặc định danh yêu cầu.
- Danh tính requester và phương thức xác thực.
- Danh tính dịch vụ enrollment và CA/RA xử lý.
- Fingerprint hoặc định danh trust anchor đã sử dụng.
- Kết quả xác minh danh tính và proof of possession.
- Profile cấp phát, SAN, EKU và các thuộc tính được phê duyệt.
- Người hoặc hệ thống phê duyệt.
- Serial number, fingerprint chứng chỉ và thời điểm phát hành.
- Kết quả trả chứng chỉ và xác minh sau nhận.
- Lý do từ chối, lỗi hoặc ngoại lệ được chấp thuận.

Log cần bảo vệ tính toàn vẹn và giới hạn quyền truy cập. Không ghi khóa riêng, mật khẩu, token kích hoạt hoặc bí mật enrollment ở dạng rõ. Nếu cần lưu bằng chứng nhạy cảm, phải áp dụng chính sách lưu trữ và truy cập riêng.

## 18. Checklist thiết lập tin cậy ban đầu

Trước khi vận hành enrollment, hãy kiểm tra:

- Trust anchor của CA được lấy và xác minh qua nguồn tin cậy nào?
- Chủ thể có xác thực đúng dịch vụ enrollment trước khi gửi yêu cầu không?
- Dịch vụ enrollment có xác minh danh tính và quyền của requester không?
- Có phân biệt identity proofing với proof of possession không?
- Khóa riêng được tạo và bảo vệ ở đâu?
- CSR và các trường Subject/SAN có được kiểm tra theo profile không?
- Challenge, nonce hoặc token có thời hạn, phạm vi và cơ chế chống phát lại không?
- Các yêu cầu nhạy cảm có quy trình phê duyệt phù hợp không?
- Chứng chỉ trả về có được đối chiếu với CSR, danh tính và mục đích đã duyệt không?
- Trust store và thông tin kích hoạt có được quản trị theo quyền tối thiểu không?
- Có quy trình thu hồi, luân chuyển và thay thế trust anchor không?
- Có audit trail đủ để điều tra và tái dựng quyết định cấp phát không?

## 19. Tình huống luyện tập

**Tình huống 1: Chứng chỉ CA được tải từ endpoint enrollment**

Một thiết bị mới kết nối tới dịch vụ enrollment và tải về chứng chỉ CA. Thiết bị tự động cài chứng chỉ đó làm trust anchor vì chữ ký tự ký hợp lệ. Cách làm này có an toàn không?

Không. Chữ ký tự ký chỉ xác minh mối liên hệ mật mã với khóa trong chứng chỉ. Thiết bị cần xác minh fingerprint hoặc khóa CA qua kênh độc lập hay một trust anchor có sẵn trước khi cài đặt.

**Tình huống 2: CSR ký hợp lệ nhưng yêu cầu tên miền của người khác**

Requester tạo cặp khóa, gửi CSR có SAN là `admin.example.invalid` và ký CSR bằng khóa riêng của mình. Có đủ điều kiện cấp chứng chỉ không?

Không. Chữ ký CSR chứng minh quyền kiểm soát khóa riêng tương ứng, không chứng minh quyền kiểm soát tên miền hoặc quyền yêu cầu danh tính đó. RA/CA phải xác minh quyền đối với SAN.

**Tình huống 3: Người dùng đã đăng nhập nhưng không được phép yêu cầu chứng chỉ quản trị**

Một nhân viên đăng nhập thành công vào cổng enrollment nhưng yêu cầu chứng chỉ có EKU và quyền sử dụng dành cho quản trị hệ thống. CA có nên cấp không?

Không, trừ khi chính sách xác định người đó được ủy quyền cho mục đích này. Xác thực tài khoản không thay thế kiểm tra quyền cấp phát và profile.

**Tình huống 4: Challenge đã được dùng trước đó**

Một requester gửi lại CSR có chữ ký hợp lệ cùng challenge đã hoàn tất trong một giao dịch trước. Hệ thống có thể xử lý như yêu cầu mới không?

Không nên. Challenge cần có tính dùng một lần hoặc được ràng buộc với transaction ID và trạng thái. Yêu cầu phát lại phải bị phát hiện và xử lý theo chính sách.

**Tình huống 5: Chứng chỉ được cấp không khớp khóa trong CSR**

CA trả về chứng chỉ có Subject đúng nhưng khóa công khai khác khóa trong CSR. Chủ thể có thể cài chứng chỉ không?

Không. Chứng chỉ không tương ứng với khóa riêng mà chủ thể dự định sử dụng. Cần dừng cài đặt, xác minh giao dịch và yêu cầu xử lý lại qua kênh enrollment đã xác thực.

**Tình huống 6: Thay trust anchor trong đợt cấp phát mới**

Tổ chức chuyển từ CA cũ sang CA mới. Một số thiết bị chưa nhận được trust anchor mới nhưng đã được yêu cầu đăng ký chứng chỉ từ CA mới. Nên xử lý thế nào?

Thiết bị cần nhận và xác minh trust anchor mới qua quy trình phân phối được phê duyệt trước khi tin dịch vụ enrollment hoặc chứng chỉ mới. Có thể duy trì giai đoạn chuyển tiếp với cả hai trust anchor theo chính sách, nhưng phải có thời hạn và kế hoạch loại bỏ CA cũ.

## 20. Quy trình ra quyết định

Một quy trình thiết lập tin cậy ban đầu khi đăng ký chứng chỉ có thể được tổ chức thành các bước sau:

1. **Chuẩn bị miền tin cậy:** xác định CA, RA, trust anchor và chính sách cấp phát.
2. **Phân phối trust anchor:** cài sẵn hoặc xác minh khóa/fingerprint qua kênh độc lập đã xác thực.
3. **Xác thực dịch vụ enrollment:** kiểm tra endpoint, danh tính và mục đích sử dụng trước khi gửi yêu cầu.
4. **Xác thực requester:** xác minh người, thiết bị hoặc dịch vụ theo nguồn định danh được chấp nhận.
5. **Ủy quyền yêu cầu:** kiểm tra quyền đối với Subject, SAN, profile và mục đích chứng chỉ.
6. **Tạo và chứng minh quyền sở hữu khóa:** bảo vệ khóa riêng và xác minh proof of possession.
7. **Kiểm tra yêu cầu:** áp dụng profile, challenge, chống phát lại và quy tắc phê duyệt.
8. **Phát hành:** CA ký chứng chỉ theo chính sách và ghi nhận quyết định.
9. **Xác minh sau nhận:** đối chiếu khóa, danh tính, mục đích, chuỗi chứng thực, thời hạn và trạng thái.
10. **Quản lý vòng đời:** theo dõi, gia hạn, thu hồi, luân chuyển trust anchor và lưu bằng chứng kiểm toán.

Thiết lập tin cậy ban đầu là nền tảng của toàn bộ vòng đời chứng chỉ. Chủ thể phải xác minh đúng dịch vụ cấp phát; CA/RA phải xác minh đúng requester và quyền của họ; CSR phải chứng minh quyền kiểm soát khóa; chứng chỉ được cấp phải được đối chiếu với yêu cầu đã phê duyệt. Khi mỗi bước có nguồn tin cậy rõ ràng và bằng chứng có thể kiểm tra, enrollment mới tạo ra một liên kết đáng tin cậy giữa danh tính, khóa công khai và mục đích sử dụng.
