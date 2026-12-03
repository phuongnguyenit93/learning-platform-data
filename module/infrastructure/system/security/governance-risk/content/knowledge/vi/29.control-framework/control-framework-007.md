# Manual và automated control

## Mục tiêu học tập

Sau bài học này, người học có thể:

- Phân biệt kiểm soát thủ công, kiểm soát tự động và kiểm soát thủ công phụ thuộc CNTT.
- Giải thích cách lựa chọn loại kiểm soát theo mục tiêu, rủi ro, tần suất và mức độ chuẩn hóa của hoạt động.
- Thiết kế kiểm soát có mục tiêu, chủ sở hữu, tần suất, tiêu chí thực hiện và bằng chứng rõ ràng.
- Nhận diện rủi ro vận hành của từng loại kiểm soát và các điều kiện cần để kiểm soát hoạt động hiệu quả.
- Xây dựng cách kiểm tra thiết kế và hiệu lực vận hành của kiểm soát.
- Kết hợp kiểm soát thủ công và tự động thành một cơ chế bảo vệ có thể giám sát, kiểm toán.

## 1. Kiểm soát là gì?

Trong quản trị rủi ro an toàn thông tin, **kiểm soát (control)** là biện pháp được thiết kế và vận hành để duy trì hoặc thay đổi rủi ro. Kiểm soát có thể ngăn sự kiện xảy ra, phát hiện sự kiện hoặc sai lệch, hạn chế hậu quả và hỗ trợ khôi phục. Một kiểm soát tốt phải gắn với mục tiêu cụ thể, có người hoặc hệ thống chịu trách nhiệm, được thực hiện theo cách nhất quán và tạo ra bằng chứng đủ để xác minh.

Ví dụ, tổ chức có thể yêu cầu phê duyệt trước khi cấp quyền truy cập vào dữ liệu khách hàng. Yêu cầu phê duyệt là mục tiêu kiểm soát; người quản lý xác nhận nhu cầu là hoạt động kiểm soát; biểu mẫu hoặc bản ghi phê duyệt là bằng chứng. Nếu hệ thống tự động chặn yêu cầu chưa có phê duyệt hợp lệ, bước chặn đó là một phần kiểm soát tự động.

Kiểm soát không đồng nghĩa với một chính sách hoặc một công cụ. Chính sách quy định yêu cầu và định hướng; quy trình mô tả cách thực hiện; công cụ hỗ trợ thực hiện hoặc giám sát; còn kiểm soát là cơ chế cụ thể giúp đạt mục tiêu và giảm rủi ro. Việc mua một hệ thống quản lý truy cập chưa chứng minh rằng quyền đã được cấp đúng, được rà soát hoặc được thu hồi kịp thời.

Trong khung kiểm soát, tổ chức thường phân biệt kiểm soát thủ công (manual control) và kiểm soát tự động (automated control). Hai loại này có thể được kết hợp trong cùng một quy trình. Việc lựa chọn phụ thuộc vào bản chất quyết định, số lượng giao dịch, mức độ lặp lại, chất lượng dữ liệu, mức độ rủi ro và khả năng duy trì hệ thống.

## 2. Manual control là gì?

**Kiểm soát thủ công (manual control)** là kiểm soát mà con người trực tiếp thực hiện một hoặc nhiều bước quan trọng để ngăn ngừa, phát hiện hoặc xử lý sai lệch. Người thực hiện thường cần xem xét thông tin, áp dụng tiêu chí, đưa ra nhận định hoặc phê duyệt trước khi hoạt động tiếp tục.

Ví dụ:

- Quản lý xem xét và phê duyệt yêu cầu cấp quyền đặc biệt.
- Nhân viên an toàn thông tin kiểm tra báo cáo truy cập bất thường và xác định trường hợp cần điều tra.
- Chủ sở hữu dữ liệu rà soát danh sách người dùng có quyền truy cập mỗi quý.
- Nhóm vận hành đối chiếu kết quả sao lưu với báo cáo hệ thống và ký xác nhận.
- Bộ phận pháp chế xem xét điều khoản bảo mật trong hợp đồng nhà cung cấp trước khi ký.

Kiểm soát thủ công phù hợp khi hoạt động cần phán đoán theo bối cảnh, tiêu chí khó mô tả đầy đủ bằng quy tắc máy, số lượng trường hợp không quá lớn hoặc cần cân nhắc yếu tố nghiệp vụ. Tuy nhiên, kiểm soát thủ công có thể chịu ảnh hưởng bởi sai sót, thiếu nhất quán, khối lượng công việc, xung đột lợi ích, thay đổi nhân sự và việc lưu bằng chứng không đầy đủ.

Một kiểm soát không trở thành tự động chỉ vì người thực hiện dùng máy tính hoặc điền biểu mẫu điện tử. Nếu người quản lý đọc thông tin rồi tự quyết định phê duyệt, hoạt động ra quyết định vẫn là thủ công. Công cụ điện tử có thể hỗ trợ ghi nhận, nhắc hạn hoặc lưu bằng chứng mà không tự thực hiện quyết định kiểm soát.

## 3. Automated control là gì?

**Kiểm soát tự động (automated control)** là kiểm soát được thực thi bởi hệ thống công nghệ theo quy tắc, cấu hình hoặc logic đã được thiết lập. Khi điều kiện được đáp ứng hoặc vi phạm, hệ thống tự động cho phép, từ chối, cảnh báo, ghi nhật ký hoặc thực hiện hành động đã định nghĩa mà không cần con người quyết định từng trường hợp.

Ví dụ:

- Hệ thống từ chối đăng nhập khi người dùng không vượt qua xác thực đa yếu tố.
- Cơ chế kiểm soát truy cập chỉ cho phép người dùng thuộc nhóm được phê duyệt xem một tập dữ liệu.
- Nền tảng quản lý cấu hình phát hiện máy chủ có thiết lập không phù hợp và tạo cảnh báo.
- Hệ thống quản lý thay đổi không cho triển khai nếu thiếu các bước phê duyệt bắt buộc.
- Công cụ giám sát tự động phát hiện nhiều lần đăng nhập thất bại và kích hoạt cảnh báo.
- Hệ thống sao lưu tự động chạy theo lịch và ghi nhận kết quả thành công hoặc thất bại.

Kiểm soát tự động hữu ích với hoạt động có quy tắc rõ ràng, khối lượng lớn, tần suất cao và cần áp dụng nhất quán. Nó có thể giảm sai sót do thao tác lặp lại và tạo nhật ký có cấu trúc. Tuy nhiên, kiểm soát tự động vẫn có thể thất bại do cấu hình sai, lỗi phần mềm, dữ liệu đầu vào không chính xác, quyền quản trị bị lạm dụng, thay đổi hệ thống không được kiểm soát hoặc cơ chế giám sát không hoạt động.

Tự động hóa không bảo đảm kiểm soát hiệu quả. Một quy tắc sai được áp dụng tự động có thể tạo ra sai lệch trên hàng nghìn giao dịch. Vì vậy, tổ chức cần kiểm soát việc thiết kế, thay đổi, kiểm thử, triển khai và giám sát các quy tắc tự động.

## 4. Kiểm soát thủ công phụ thuộc CNTT và kiểm soát kết hợp

Trong thực tế, nhiều kiểm soát nằm giữa hai nhóm trên.

### 4.1. Kiểm soát thủ công phụ thuộc CNTT (IT-dependent manual control)

Đây là kiểm soát do con người thực hiện nhưng dựa vào thông tin hoặc báo cáo được tạo ra từ hệ thống CNTT. Ví dụ, quản lý tải báo cáo quyền truy cập từ công cụ IAM, xem xét các quyền bất thường rồi ký xác nhận. Quyết định rà soát là thủ công, nhưng độ tin cậy của kiểm soát phụ thuộc vào tính đầy đủ, chính xác và kịp thời của báo cáo.

Để kiểm soát này hiệu quả, cần xác minh:

- Báo cáo lấy dữ liệu từ đúng hệ thống và đúng phạm vi.
- Dữ liệu không bị thiếu, sửa hoặc lọc sai mà không được nhận biết.
- Thời điểm trích xuất phù hợp với kỳ rà soát.
- Người rà soát hiểu tiêu chí và có đủ thông tin để phát hiện sai lệch.
- Kết quả xem xét, ngoại lệ và hành động được lưu lại.

Nếu báo cáo không đầy đủ, người quản lý có thể ký xác nhận mà vẫn bỏ sót quyền truy cập không hợp lệ. Do đó, ngoài việc kiểm tra người rà soát, cần xem xét các kiểm soát CNTT chung và kiểm soát ứng dụng tạo ra báo cáo.

### 4.2. Kiểm soát kết hợp (hybrid control)

Kiểm soát kết hợp sử dụng cả bước tự động và bước thủ công. Ví dụ, hệ thống phát hiện yêu cầu cấp quyền đặc biệt, kiểm tra các trường bắt buộc và chuyển yêu cầu đến quản lý phê duyệt. Sau khi được phê duyệt, hệ thống tự cấp quyền trong phạm vi cho phép và ghi nhật ký. Người quản lý thực hiện quyết định; hệ thống thực hiện kiểm tra và thao tác theo quy tắc.

Một quy trình kết hợp cần chỉ rõ:

- Bước nào do hệ thống thực hiện và quy tắc nào được áp dụng.
- Bước nào cần con người xem xét hoặc phê duyệt.
- Điều kiện chuyển từ bước tự động sang bước thủ công.
- Cách xử lý khi hệ thống không khả dụng hoặc dữ liệu không hợp lệ.
- Ai giám sát toàn bộ quy trình và xử lý ngoại lệ.

Không nên gọi toàn bộ quy trình là tự động nếu một bước phê duyệt quan trọng vẫn phụ thuộc vào quyết định của con người. Việc phân loại chính xác giúp tổ chức xác định đúng bằng chứng và cách kiểm tra.

## 5. So sánh manual control và automated control

| Tiêu chí | Manual control | Automated control |
|---|---|---|
| Cách thực hiện | Con người xem xét, quyết định hoặc thao tác | Hệ thống thực thi quy tắc hoặc logic đã cấu hình |
| Tính linh hoạt | Có thể xử lý ngoại lệ và bối cảnh phức tạp | Tốt với tình huống có điều kiện rõ ràng; ngoại lệ cần được thiết kế riêng |
| Tính nhất quán | Phụ thuộc năng lực, hướng dẫn và sự cẩn trọng của người thực hiện | Có thể nhất quán nếu quy tắc, dữ liệu và hệ thống đúng |
| Khả năng mở rộng | Tăng khối lượng thường cần thêm nhân sự hoặc thời gian | Có thể xử lý khối lượng lớn với chi phí biên thấp hơn sau khi triển khai |
| Tốc độ | Phụ thuộc lịch làm việc và thời gian xem xét | Có thể thực hiện gần thời gian thực hoặc theo lịch |
| Rủi ro chính | Sai sót, bỏ sót, chậm trễ, thiếu bằng chứng hoặc xung đột lợi ích | Cấu hình sai, lỗi hệ thống, dữ liệu sai, thay đổi không kiểm soát hoặc lỗi lan rộng |
| Bằng chứng | Biên bản, chữ ký, checklist, email hoặc hồ sơ rà soát | Nhật ký hệ thống, cấu hình, kết quả chạy, cảnh báo và dấu vết thay đổi |
| Chi phí | Chi phí nhân lực và duy trì quy trình | Chi phí thiết kế, tích hợp, cấp phép, vận hành và bảo trì |
| Phán đoán nghiệp vụ | Có thể xử lý nhận định định tính và ngoại lệ phức tạp | Chỉ xử lý tốt những điều kiện đã được mô hình hóa |
| Phụ thuộc | Phụ thuộc người thực hiện và quy trình | Phụ thuộc hệ thống, cấu hình, dữ liệu, quyền quản trị và kiểm soát CNTT chung |

Không có loại nào luôn tốt hơn. Một kiểm soát thủ công có tiêu chí rõ ràng, người có năng lực và bằng chứng đầy đủ có thể hiệu quả hơn một quy tắc tự động cấu hình sai. Một kiểm soát tự động được kiểm thử và giám sát tốt có thể đáng tin cậy hơn việc rà soát thủ công hàng nghìn giao dịch mỗi ngày.

## 6. Phân loại theo mục đích kiểm soát

Manual và automated mô tả cách kiểm soát được thực hiện. Một chiều phân loại khác mô tả mục đích của kiểm soát. Hai chiều này có thể kết hợp với nhau.

| Mục đích | Ý nghĩa | Ví dụ thủ công | Ví dụ tự động |
|---|---|---|---|
| Phòng ngừa (preventive) | Ngăn sự kiện hoặc hành động không phù hợp xảy ra | Quản lý phê duyệt trước khi cấp quyền | Hệ thống từ chối yêu cầu không đáp ứng chính sách truy cập |
| Phát hiện (detective) | Nhận biết sự kiện hoặc sai lệch đã xảy ra | Nhân viên rà soát báo cáo nhật ký | Hệ thống cảnh báo đăng nhập bất thường |
| Khắc phục (corrective) | Đưa trạng thái về mức phù hợp sau sai lệch | Quản trị viên xử lý theo phiếu sự cố đã được duyệt | Hệ thống tự khóa tài khoản khi đạt điều kiện rủi ro đã cấu hình |
| Chỉ đạo (directive) | Hướng dẫn hành vi và cách thực hiện mong muốn | Đào tạo, hướng dẫn và xác nhận của quản lý | Cổng quy trình hiển thị hướng dẫn và bắt buộc xác nhận bước cần thiết |
| Bù đắp (compensating) | Giảm rủi ro khi kiểm soát chính không thể áp dụng đầy đủ | Rà soát bổ sung bởi người có thẩm quyền | Giám sát tăng cường và giới hạn truy cập tự động |

Một kiểm soát có thể phục vụ nhiều mục tiêu nhưng cần xác định mục tiêu chính để thiết kế và kiểm tra. Ví dụ, cảnh báo tự động là kiểm soát phát hiện; nếu cảnh báo được chuyển đến người xử lý và có quy trình khắc phục, toàn bộ chuỗi có thể bao gồm cả phát hiện và khắc phục.

## 7. Cách lựa chọn loại kiểm soát

Lựa chọn manual, automated hay hybrid cần dựa trên rủi ro và bối cảnh vận hành. Không nên tự động hóa chỉ vì công nghệ có thể làm được hoặc duy trì thủ công chỉ vì quy trình đã tồn tại lâu.

### 7.1. Mức độ chuẩn hóa của quyết định

Nếu điều kiện có thể mô tả rõ bằng quy tắc và dữ liệu đáng tin cậy, kiểm soát tự động thường phù hợp. Ví dụ, từ chối đăng nhập khi tài khoản bị khóa hoặc khi thiếu yếu tố xác thực bắt buộc.

Nếu quyết định cần xem xét mục đích nghiệp vụ, bối cảnh, mức độ nhạy cảm hoặc ngoại lệ, bước thủ công có thể cần thiết. Ví dụ, đánh giá xem một nhà cung cấp có đủ cơ sở để truy cập dữ liệu nhạy cảm hay không.

### 7.2. Tần suất và khối lượng

Giao dịch diễn ra liên tục hoặc có số lượng lớn thường phù hợp với kiểm soát tự động để kiểm tra nhất quán. Hoạt động ít xảy ra nhưng có tác động cao có thể phù hợp với phê duyệt thủ công của người có thẩm quyền, kết hợp kiểm tra tự động các điều kiện bắt buộc.

### 7.3. Mức độ rủi ro và tốc độ phản ứng

Rủi ro cần phản ứng gần thời gian thực, như chặn đăng nhập đáng ngờ hoặc ngăn tải dữ liệu vượt giới hạn, thường cần kiểm soát tự động. Các quyết định chiến lược hoặc chấp nhận rủi ro thường cần người có thẩm quyền xem xét, dù hệ thống có thể cung cấp dữ liệu hỗ trợ.

### 7.4. Chất lượng dữ liệu và độ tin cậy của hệ thống

Kiểm soát tự động phụ thuộc vào dữ liệu đầu vào, cấu hình, thời gian hệ thống và tính sẵn sàng của nền tảng. Nếu dữ liệu chưa chuẩn hóa hoặc thường xuyên sai, tự động hóa có thể khuếch đại sai lệch. Trước khi tự động hóa, cần xác định nguồn dữ liệu, quy tắc xác thực, cơ chế xử lý dữ liệu thiếu và giám sát chất lượng.

### 7.5. Chi phí vòng đời và khả năng duy trì

So sánh tổng chi phí thiết kế, tích hợp, kiểm thử, cấp phép, vận hành, giám sát, cập nhật và khôi phục. Một quy tắc tự động có chi phí đầu tư ban đầu cao nhưng có thể phù hợp với quy trình lặp lại, khối lượng lớn. Một bước thủ công đơn giản có thể phù hợp hơn khi số trường hợp ít và quyết định thay đổi nhiều theo bối cảnh.

### 7.6. Năng lực và phân tách nhiệm vụ

Kiểm soát thủ công cần người thực hiện có kỹ năng, thời gian, quyền hạn phù hợp và không có xung đột lợi ích. Kiểm soát tự động cần người thiết kế, quản trị, kiểm thử và giám sát có năng lực. Với cả hai loại, cần phân tách người yêu cầu, người phê duyệt, người triển khai và người kiểm tra khi mức rủi ro yêu cầu.

## 8. Thiết kế một kiểm soát có thể kiểm chứng

Một kiểm soát nên được mô tả đủ cụ thể để người khác có thể hiểu, thực hiện và kiểm tra. Có thể dùng cấu trúc sau:

**Khi [điều kiện/sự kiện], [vai trò hoặc hệ thống] thực hiện [hoạt động] theo [tiêu chí/tần suất], lưu [bằng chứng] và xử lý [ngoại lệ] trong [thời hạn].**

Ví dụ kiểm soát thủ công:

“Hằng quý, chủ sở hữu dữ liệu rà soát danh sách người dùng có quyền truy cập kho dữ liệu khách hàng, đối chiếu với vai trò công việc và xác nhận quyền cần giữ hoặc thu hồi. Các quyền không có căn cứ được chuyển cho quản lý đơn vị xử lý trong năm ngày làm việc. Kết quả rà soát, ngoại lệ và bằng chứng thu hồi được lưu trong hồ sơ quản lý truy cập.”

Ví dụ kiểm soát tự động:

“Khi người dùng đăng nhập vào hệ thống quản lý hồ sơ từ một thiết bị chưa được tin cậy, hệ thống yêu cầu xác thực đa yếu tố. Nếu xác thực không thành công, hệ thống từ chối phiên đăng nhập và ghi nhật ký sự kiện để phục vụ giám sát.”

Một mô tả kiểm soát tốt nên có các thuộc tính:

| Thuộc tính | Nội dung cần xác định |
|---|---|
| Mục tiêu kiểm soát | Rủi ro hoặc hậu quả nào cần ngăn ngừa, phát hiện hay hạn chế? |
| Phạm vi | Tài sản, hệ thống, dữ liệu, đơn vị và giao dịch nào được bao phủ? |
| Chủ sở hữu kiểm soát | Ai chịu trách nhiệm thiết kế, duy trì và báo cáo hiệu lực? |
| Người thực hiện/hệ thống thực thi | Ai hoặc thành phần nào trực tiếp thực hiện hoạt động? |
| Tần suất hoặc sự kiện kích hoạt | Kiểm soát chạy liên tục, theo lịch hay khi có yêu cầu? |
| Tiêu chí thực hiện | Điều kiện nào được xem là đạt, không đạt hoặc cần ngoại lệ? |
| Bằng chứng | Hồ sơ nào chứng minh kiểm soát đã thực hiện và kết quả ra sao? |
| Ngoại lệ | Sai lệch được ghi nhận, phê duyệt và xử lý thế nào? |
| Thời hạn | Khi nào cần hoàn tất, báo cáo hoặc khắc phục? |
| Cách kiểm tra | Ai xác minh thiết kế và hiệu lực vận hành, theo phương pháp nào? |

Tránh mô tả chung như “CNTT bảo đảm hệ thống an toàn” hoặc “quản lý kiểm tra định kỳ”. Những câu này không cho biết hoạt động, phạm vi, tần suất, tiêu chí hay bằng chứng.

## 9. Kiểm soát CNTT chung và kiểm soát ứng dụng

Kiểm soát tự động thường phụ thuộc vào các cơ chế nền tảng. Vì vậy, khi đánh giá một kiểm soát ứng dụng, cần xem xét cả môi trường CNTT hỗ trợ.

### 9.1. Kiểm soát CNTT chung (IT general controls)

Kiểm soát CNTT chung hỗ trợ hoạt động tin cậy của hệ thống và ứng dụng. Các nhóm thường gặp gồm:

- Quản lý truy cập logic và quyền đặc quyền.
- Quản lý thay đổi chương trình, cấu hình và hạ tầng.
- Phát triển, kiểm thử và triển khai phần mềm.
- Vận hành hệ thống, sao lưu, giám sát và xử lý sự cố.
- Quản lý tài khoản dịch vụ, bí mật và khóa.
- Quản lý nhà cung cấp và dịch vụ CNTT thuê ngoài.

Nếu người dùng không có thẩm quyền có thể thay đổi quy tắc tự động, kiểm soát ứng dụng có thể mất hiệu lực. Nếu thay đổi chương trình không được kiểm thử và phê duyệt, logic kiểm soát có thể bị sửa sai hoặc bỏ qua. Do đó, hiệu lực của automated control thường phụ thuộc vào IT general controls.

### 9.2. Kiểm soát ứng dụng (application controls)

Kiểm soát ứng dụng được tích hợp vào ứng dụng hoặc quy trình xử lý dữ liệu để bảo đảm giao dịch hợp lệ, đầy đủ, chính xác và được ủy quyền. Ví dụ:

- Kiểm tra trường bắt buộc và định dạng dữ liệu.
- Từ chối giao dịch vượt hạn mức.
- Kiểm tra mã khách hàng hoặc mã tài khoản có tồn tại.
- Ngăn một giao dịch được gửi lặp theo quy tắc đã xác định.
- Ghi nhận người tạo, người phê duyệt và thời điểm thay đổi.
- Chặn xử lý khi thiếu bước phê duyệt bắt buộc.

Một kiểm soát ứng dụng có thể tự động hoặc có bước thủ công. Cần xác định dữ liệu đầu vào, quy tắc xử lý, kết quả đầu ra và khả năng sửa đổi cấu hình.

## 10. Bằng chứng và kiểm tra hiệu lực kiểm soát

Không thể kết luận kiểm soát hiệu quả chỉ dựa trên mô tả thiết kế hoặc xác nhận của người thực hiện. Cần có bằng chứng phù hợp và kiểm tra cả thiết kế lẫn vận hành.

### 10.1. Bằng chứng của kiểm soát thủ công

Ví dụ:

- Yêu cầu và phê duyệt có người, thời điểm và phạm vi rõ ràng.
- Checklist đã hoàn tất cùng các ngoại lệ được giải thích.
- Biên bản rà soát quyền và danh sách hành động thu hồi.
- Hồ sơ đối chiếu, chữ ký hoặc xác nhận điện tử có thể truy xuất.
- Bằng chứng xử lý ngoại lệ và xác nhận hoàn tất.

Bằng chứng cần cho thấy ai thực hiện, thực hiện khi nào, xem xét nội dung gì, áp dụng tiêu chí nào và kết quả ra sao. Một dấu tích trên checklist mà không có dữ liệu được rà soát có thể không đủ để chứng minh hoạt động đã diễn ra có chất lượng.

### 10.2. Bằng chứng của kiểm soát tự động

Ví dụ:

- Cấu hình và phiên bản quy tắc đang hoạt động.
- Kết quả kiểm thử các trường hợp cho phép, từ chối và ngoại lệ.
- Nhật ký thực thi, cảnh báo và kết quả xử lý.
- Hồ sơ phê duyệt và kiểm soát thay đổi cấu hình.
- Bằng chứng giám sát tình trạng hệ thống và cơ chế dự phòng.
- Danh sách người có quyền thay đổi quy tắc và kết quả rà soát quyền.

Ảnh chụp cấu hình tại một thời điểm có thể chứng minh trạng thái được quan sát nhưng chưa chứng minh kiểm soát hoạt động liên tục trong cả kỳ. Cần kết hợp nhật ký, lịch sử thay đổi, kết quả kiểm thử và bằng chứng giám sát.

### 10.3. Kiểm tra thiết kế và hiệu lực vận hành

**Kiểm tra thiết kế** xác định kiểm soát có đủ khả năng xử lý rủi ro khi được thực hiện đúng hay không. Cần xem xét mục tiêu, phạm vi, người thực hiện, tiêu chí, tần suất và cách xử lý ngoại lệ.

**Kiểm tra hiệu lực vận hành** xác định kiểm soát có thực sự được thực hiện đúng, đủ và nhất quán trong khoảng thời gian đánh giá hay không. Có thể dùng phỏng vấn, quan sát, kiểm tra tài liệu, kiểm thử lại, phân tích nhật ký hoặc chọn mẫu giao dịch tùy loại kiểm soát.

Với kiểm soát thủ công, cần xem xét mẫu đại diện, năng lực người thực hiện, dấu vết phê duyệt và việc xử lý ngoại lệ. Với kiểm soát tự động, cần kiểm tra logic, cấu hình, dữ liệu, thay đổi chương trình, quyền quản trị và nhật ký thực thi. Nếu quy tắc thay đổi trong kỳ, cần xác định phiên bản nào hoạt động ở từng khoảng thời gian.

## 11. Quản lý rủi ro của chính kiểm soát

Kiểm soát cũng có thể thất bại hoặc tạo ra rủi ro mới. Tổ chức cần xem xét các tình huống sau.

### 11.1. Rủi ro của kiểm soát thủ công

- Người thực hiện bỏ sót trường hợp do khối lượng công việc lớn.
- Tiêu chí không rõ khiến mỗi người đưa ra quyết định khác nhau.
- Người phê duyệt thiếu độc lập hoặc có xung đột lợi ích.
- Hoạt động được thực hiện nhưng không lưu bằng chứng.
- Nhắc việc hoặc rà soát bị chậm khi người phụ trách vắng mặt.
- Người thực hiện xác nhận theo thói quen mà không xem xét nội dung.

Biện pháp giảm thiểu có thể gồm chuẩn hóa hướng dẫn, đào tạo, phân tách nhiệm vụ, kiểm tra chéo, giới hạn khối lượng, thiết lập người thay thế, nhắc hạn và rà soát độc lập theo mẫu.

### 11.2. Rủi ro của kiểm soát tự động

- Quy tắc hoặc ngưỡng cấu hình sai làm cho phép giao dịch không hợp lệ hoặc chặn hoạt động hợp lệ.
- Lỗi dữ liệu đầu vào khiến hệ thống ra quyết định sai.
- Thay đổi phần mềm hoặc cấu hình làm kiểm soát mất hiệu lực.
- Tài khoản đặc quyền bị lạm dụng để vô hiệu hóa kiểm soát.
- Hệ thống không sẵn sàng khiến quy trình không thể tiếp tục.
- Cảnh báo quá nhiều làm người giám sát bỏ qua tín hiệu quan trọng.
- Một lỗi chung ảnh hưởng đồng thời nhiều ứng dụng phụ thuộc.

Biện pháp giảm thiểu gồm quản lý thay đổi, kiểm thử hồi quy, phân tách quyền phát triển và triển khai, giám sát cấu hình, kiểm soát tài khoản đặc quyền, kiểm tra dữ liệu, dự phòng và quy trình xử lý khi hệ thống không khả dụng.

### 11.3. Rủi ro khi kết hợp

Một quy trình kết hợp có thể thất bại ở điểm bàn giao. Ví dụ, hệ thống tạo cảnh báo nhưng không có người nhận; người phê duyệt hoàn tất nhưng hệ thống không thực hiện cấp quyền; hoặc hệ thống thực hiện nhưng không gửi thông báo cho chủ sở hữu. Cần kiểm tra toàn bộ luồng từ kích hoạt đến kết quả cuối cùng, bao gồm hàng đợi, thông báo, thời hạn và xử lý lỗi.

## 12. Ví dụ thực tế: kiểm soát cấp quyền truy cập dữ liệu

Một tổ chức lưu dữ liệu khách hàng trong kho dữ liệu tập trung. Rủi ro là nhân viên hoặc tài khoản dịch vụ có thể truy cập dữ liệu vượt quá nhu cầu công việc. Tổ chức cần kiểm soát việc cấp mới, thay đổi và thu hồi quyền.

**Thiết kế kết hợp:**

1. Nhân viên gửi yêu cầu cấp quyền qua cổng quản lý truy cập, nêu mục đích, dữ liệu cần dùng và thời hạn.
2. Hệ thống tự kiểm tra trường bắt buộc, xác thực người yêu cầu và chuyển yêu cầu đến đúng chủ sở hữu dữ liệu.
3. Chủ sở hữu dữ liệu xem xét mục đích và phạm vi, sau đó phê duyệt hoặc từ chối.
4. Hệ thống kiểm tra phê duyệt hợp lệ, cấp quyền theo vai trò đã định nghĩa và ghi nhật ký.
5. Khi đến hạn, hệ thống thông báo hoặc tự thu hồi quyền theo quy tắc đã được phê duyệt.
6. Hằng quý, chủ sở hữu dữ liệu rà soát báo cáo quyền và các ngoại lệ; nhóm an toàn thông tin kiểm tra mẫu và theo dõi hành động quá hạn.

**Phân loại các bước:** kiểm tra trường bắt buộc, định tuyến, cấp quyền và thu hồi theo lịch là tự động; quyết định về mục đích và phạm vi truy cập là thủ công; rà soát báo cáo do hệ thống tạo là kiểm soát thủ công phụ thuộc CNTT.

**Bằng chứng cần lưu:** yêu cầu gốc, danh tính người yêu cầu, nội dung phê duyệt, phiên bản vai trò, nhật ký cấp/thu hồi, báo cáo rà soát và kết quả xử lý ngoại lệ.

**Các tình huống cần kiểm tra:** người phê duyệt có đúng thẩm quyền không; hệ thống có thể cấp quyền khi thiếu phê duyệt không; quyền có tự hết hạn không; người quản trị có thể tự cấp quyền cho mình không; dữ liệu báo cáo có đầy đủ không; cảnh báo có được chuyển đến người xử lý không.

Ví dụ cho thấy tự động hóa các bước có quy tắc giúp tăng tính nhất quán, trong khi quyết định nghiệp vụ vẫn cần người có thẩm quyền. Hiệu lực của toàn bộ kiểm soát phụ thuộc cả quy trình, dữ liệu, cấu hình và việc giám sát.

## 13. Quy trình xây dựng và duy trì khung kiểm soát

Tổ chức có thể triển khai theo các bước sau:

### Bước 1: Xác định mục tiêu và rủi ro

Xác định mục tiêu nghiệp vụ, tài sản, kịch bản rủi ro và mức rủi ro cần xử lý. Một kiểm soát phải gắn với rủi ro hoặc yêu cầu cụ thể; tránh tạo kiểm soát chỉ để tăng số lượng trong danh mục.

### Bước 2: Xác định loại và mục đích kiểm soát

Chọn thủ công, tự động hoặc kết hợp; đồng thời xác định kiểm soát có mục đích phòng ngừa, phát hiện, khắc phục, chỉ đạo hay bù đắp. Ghi rõ vì sao lựa chọn phù hợp với mức độ rủi ro và hoạt động.

### Bước 3: Thiết kế hoạt động và tiêu chí

Mô tả điều kiện kích hoạt, phạm vi, người hoặc hệ thống thực hiện, tần suất, tiêu chí đạt, ngoại lệ và thời hạn. Nếu tự động hóa, xác định quy tắc, dữ liệu đầu vào, quyền thay đổi và cách xử lý khi hệ thống lỗi.

### Bước 4: Phân công trách nhiệm

Chỉ định chủ sở hữu kiểm soát, người thực hiện, người phê duyệt và người kiểm tra. Bảo đảm người thực hiện có năng lực, quyền hạn và nguồn lực phù hợp; phân tách nhiệm vụ khi cần.

### Bước 5: Kiểm thử trước khi đưa vào vận hành

Kiểm tra các trường hợp bình thường, sai lệch, ngoại lệ, dữ liệu thiếu và tình huống hệ thống không khả dụng. Với kiểm soát tự động, kiểm tra cả điều kiện cho phép và điều kiện từ chối. Với kiểm soát thủ công, xác nhận hướng dẫn và biểu mẫu giúp người thực hiện áp dụng tiêu chí nhất quán.

### Bước 6: Vận hành và lưu bằng chứng

Thực hiện theo lịch hoặc sự kiện kích hoạt. Ghi nhận kết quả, ngoại lệ, người xử lý và thời điểm. Bảo vệ bằng chứng theo phân loại thông tin và yêu cầu lưu giữ.

### Bước 7: Giám sát và kiểm tra hiệu lực

Theo dõi chỉ số, lỗi, ngoại lệ, thời gian xử lý và thay đổi. Kiểm tra định kỳ thiết kế và hiệu lực vận hành, đồng thời đánh giá các kiểm soát CNTT chung hỗ trợ kiểm soát tự động hoặc thủ công phụ thuộc CNTT.

### Bước 8: Cải tiến khi bối cảnh thay đổi

Rà soát khi có thay đổi về hệ thống, dữ liệu, quy trình, nhân sự, nhà cung cấp, yêu cầu pháp lý hoặc mức rủi ro. Nếu kiểm soát không còn phù hợp, điều chỉnh thiết kế, bổ sung biện pháp hoặc thay đổi cách thực hiện; lưu lịch sử và phê duyệt cần thiết.

## 14. Chỉ số theo dõi hiệu lực kiểm soát

Chỉ số giúp nhận biết kiểm soát có được thực hiện đúng và có tác dụng hay không. Nên kết hợp chỉ số hoạt động, chất lượng và kết quả.

| Chỉ số | Loại kiểm soát phù hợp | Cách diễn giải |
|---|---|---|
| Tỷ lệ rà soát quyền hoàn thành đúng hạn | Thủ công hoặc thủ công phụ thuộc CNTT | Phản ánh tiến độ; cần kiểm tra chất lượng rà soát và hành động thu hồi |
| Tỷ lệ yêu cầu bị từ chối do thiếu điều kiện | Tự động | Cho biết quy tắc đang chặn yêu cầu không hợp lệ; cần xem xét cả trường hợp chặn nhầm |
| Tỷ lệ cảnh báo được xử lý trong SLA | Tự động phát hiện kết hợp xử lý thủ công | Phản ánh khả năng chuyển cảnh báo thành hành động |
| Số ngoại lệ kiểm soát quá hạn | Cả hai loại | Cho biết sai lệch chưa được xử lý hoặc phê duyệt lại |
| Tỷ lệ thay đổi quy tắc có kiểm thử và phê duyệt | Tự động | Phản ánh kỷ luật quản lý thay đổi |
| Tỷ lệ mẫu kiểm tra đạt yêu cầu | Cả hai loại | Hỗ trợ đánh giá hiệu lực vận hành trong phạm vi mẫu |
| Số lần kiểm soát bị vô hiệu hóa hoặc bỏ qua | Chủ yếu tự động, có thể gồm thủ công | Cần phân tích lý do, người thực hiện và ảnh hưởng đến rủi ro |

Chỉ số cần có định nghĩa, nguồn dữ liệu, tần suất, người chịu trách nhiệm và ngưỡng hành động. Không nên tối ưu tỷ lệ hoàn thành bằng cách đánh dấu kiểm soát đã làm khi chưa có bằng chứng hoặc bỏ qua các ngoại lệ khó xử lý.

## 15. Những sai lầm thường gặp

- **Coi công cụ là kiểm soát:** mua hoặc cài đặt phần mềm nhưng không xác định mục tiêu, phạm vi và trách nhiệm vận hành.
- **Tự động hóa quy tắc chưa rõ:** chuyển một quy trình có tiêu chí mơ hồ thành logic máy mà không chuẩn hóa quyết định.
- **Bỏ qua dữ liệu đầu vào:** tin rằng hệ thống tự động luôn đúng dù nguồn dữ liệu thiếu hoặc sai.
- **Không kiểm soát thay đổi:** để người có quyền quản trị sửa quy tắc mà không kiểm thử và phê duyệt.
- **Coi báo cáo được tạo tự động là kiểm soát tự động hoàn chỉnh:** người vẫn phải xem xét và xử lý kết quả nhưng không được phân công rõ.
- **Thiếu bằng chứng thủ công:** có người xác nhận nhưng không lưu nội dung đã rà soát, ngoại lệ và kết quả.
- **Không phân tách nhiệm vụ:** một người có thể yêu cầu, tự phê duyệt, thực hiện và tự xác nhận cùng một hoạt động nhạy cảm.
- **Không thiết kế xử lý ngoại lệ:** quy trình dừng hoặc bỏ qua kiểm soát khi gặp trường hợp không chuẩn.
- **Chỉ kiểm tra cấu hình:** không kiểm tra kiểm soát có vận hành trong toàn bộ kỳ và phạm vi hay không.
- **Bỏ qua IT general controls:** đánh giá một quy tắc ứng dụng mà không xem ai có thể thay đổi hoặc vô hiệu hóa nó.
- **Không rà soát khi bối cảnh thay đổi:** kiểm soát cũ tiếp tục chạy dù hệ thống, dữ liệu hoặc quy trình đã khác.

## 16. Bài tập tự kiểm tra

**Tình huống:** Một tổ chức yêu cầu mọi thay đổi trên hệ thống thanh toán phải được phê duyệt trước khi triển khai. Nhân viên tạo yêu cầu trên công cụ quản lý thay đổi; hệ thống tự kiểm tra các trường bắt buộc và chuyển yêu cầu đến quản lý. Quản lý xem xét tác động và phê duyệt. Sau đó, công cụ triển khai tự động thực hiện thay đổi nếu có phê duyệt hợp lệ. Nhật ký triển khai được gửi cho nhóm vận hành rà soát vào cuối ngày.

Hãy trả lời:

1. Bước nào là manual control, automated control và IT-dependent manual control?
2. Rủi ro nào phát sinh nếu người phê duyệt không hiểu tác động hoặc phê duyệt theo thói quen?
3. Cần kiểm soát thế nào đối với quy tắc xác nhận phê duyệt và quyền thay đổi công cụ triển khai?
4. Bằng chứng nào chứng minh thay đổi được phê duyệt và triển khai đúng quy trình?
5. Cần kiểm tra trường hợp hệ thống không khả dụng hoặc nhật ký không được gửi như thế nào?
6. Đề xuất hai chỉ số để theo dõi hiệu lực của quy trình kiểm soát.

Một phương án tốt cần nhận diện việc quản lý xem xét và phê duyệt là thủ công; kiểm tra trường bắt buộc, định tuyến, xác nhận phê duyệt và triển khai theo quy tắc là tự động; việc nhóm vận hành rà soát nhật ký do công cụ tạo là thủ công phụ thuộc CNTT. Cần kiểm soát quyền quản trị công cụ, kiểm thử logic phê duyệt, lưu nhật ký đầy đủ và có quy trình xử lý khi công cụ hoặc luồng bằng chứng bị gián đoạn.

## Kết luận

Manual control dựa vào con người để xem xét, quyết định hoặc thực hiện hoạt động kiểm soát; automated control dùng quy tắc và hệ thống để thực thi nhất quán; kiểm soát thủ công phụ thuộc CNTT và kiểm soát kết hợp kết nối hai cách này. Lựa chọn phù hợp cần dựa trên mục tiêu, mức rủi ro, tính chuẩn hóa, tần suất, chất lượng dữ liệu và khả năng duy trì. Dù được thực hiện theo cách nào, kiểm soát vẫn cần chủ sở hữu, tiêu chí, bằng chứng, xử lý ngoại lệ và kiểm tra hiệu lực. Khi thiết kế và giám sát đầy đủ, khung kiểm soát có thể hỗ trợ tổ chức giảm rủi ro và chứng minh trách nhiệm quản trị.
