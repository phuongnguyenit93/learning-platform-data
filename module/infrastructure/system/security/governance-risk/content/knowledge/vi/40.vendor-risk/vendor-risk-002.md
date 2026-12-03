# Vendor security questionnaire

## Mục tiêu bài học

Sau bài học, người học có thể:

- Giải thích mục đích và giới hạn của vendor security questionnaire (bảng câu hỏi an toàn thông tin dành cho nhà cung cấp).
- Xác định phạm vi, mức độ quan trọng và loại câu hỏi phù hợp với dịch vụ, dữ liệu và quyền truy cập của nhà cung cấp.
- Thiết kế câu hỏi rõ ràng, có thể trả lời và yêu cầu bằng chứng tương ứng.
- Đánh giá câu trả lời, kiểm tra tính nhất quán và xác minh bằng chứng thay vì chỉ dựa vào tự khai báo.
- Phân loại phát hiện, đánh giá rủi ro và xác định hành động xử lý hoặc điều kiện hợp tác.
- Quản lý bảng câu hỏi trong suốt vòng đời nhà cung cấp và cập nhật khi dịch vụ hoặc bối cảnh thay đổi.

## 1. Vendor security questionnaire là gì?

**Vendor security questionnaire là bộ câu hỏi có cấu trúc được tổ chức gửi cho nhà cung cấp để thu thập thông tin về cách họ quản lý an toàn thông tin, bảo vệ dữ liệu, vận hành dịch vụ và xử lý rủi ro liên quan đến dịch vụ cung cấp.** Bảng câu hỏi giúp tổ chức hiểu các kiểm soát mà nhà cung cấp tuyên bố đang áp dụng, xác định nội dung cần làm rõ và quyết định mức độ thẩm định tiếp theo.

Trong quản trị rủi ro bên thứ ba (third-party risk management), nhà cung cấp có thể lưu trữ dữ liệu, xử lý giao dịch, vận hành hạ tầng, hỗ trợ người dùng, phát triển phần mềm hoặc có quyền truy cập vào môi trường của tổ chức. Sự cố tại nhà cung cấp có thể ảnh hưởng đến tính bảo mật, tính toàn vẹn, tính sẵn sàng, nghĩa vụ hợp đồng và khả năng duy trì hoạt động của tổ chức.

Bảng câu hỏi là một phương tiện thu thập thông tin trong quá trình thẩm định. Nó giúp chuẩn hóa câu hỏi giữa các nhà cung cấp, ghi nhận câu trả lời và chỉ ra chủ đề cần kiểm tra thêm. Tuy nhiên, câu trả lời do nhà cung cấp tự khai báo không tự nó chứng minh rằng kiểm soát đã được triển khai hoặc vận hành hiệu quả. Tổ chức cần xem xét bằng chứng, phạm vi áp dụng, thời điểm và độ tin cậy của thông tin.

Ví dụ, nhà cung cấp trả lời “Có” cho câu hỏi “Dữ liệu khách hàng có được mã hóa không?”. Câu trả lời này chưa cho biết dữ liệu nào được mã hóa, khi truyền hay khi lưu, thuật toán và quản lý khóa ra sao, hệ thống nào nằm ngoài phạm vi, cũng như biện pháp có được kiểm tra hay không. Một câu trả lời có giá trị cần được làm rõ bằng mô tả và bằng chứng phù hợp.

## 2. Mục đích và giới hạn của bảng câu hỏi

### Mục đích

Bảng câu hỏi có thể hỗ trợ các mục tiêu sau:

- **Sàng lọc ban đầu:** hiểu sơ bộ năng lực và cách quản lý an toàn thông tin của nhà cung cấp trước khi lựa chọn.
- **Thẩm định trước hợp đồng:** xác định rủi ro và điều kiện cần xử lý trước khi ký hoặc cho phép kết nối.
- **Đánh giá theo dịch vụ:** làm rõ các kiểm soát liên quan đến dữ liệu, hạ tầng, tích hợp và quyền truy cập cụ thể.
- **Xác định khoảng trống:** tìm kiểm soát chưa có, chưa đầy đủ, chưa được kiểm chứng hoặc không phù hợp với yêu cầu.
- **Hỗ trợ quyết định:** cung cấp đầu vào cho quyết định chấp thuận, yêu cầu khắc phục, giới hạn phạm vi, bổ sung điều khoản hoặc không tiếp tục hợp tác.
- **Theo dõi định kỳ:** cập nhật thông tin khi dịch vụ, hệ thống, nhà thầu phụ hoặc bối cảnh đe dọa thay đổi.
- **Tạo hồ sơ:** lưu câu hỏi, câu trả lời, bằng chứng, nhận định, quyết định và hành động để có thể truy vết.

### Giới hạn

Bảng câu hỏi không thay thế hoàn toàn cho đánh giá kỹ thuật, kiểm toán, kiểm thử, xem xét hợp đồng hoặc xác minh tại chỗ. Một bảng câu hỏi dài không bảo đảm chất lượng thẩm định; nhiều câu hỏi không liên quan có thể tạo gánh nặng nhưng không làm rõ rủi ro trọng yếu.

Một số giới hạn cần nhận biết:

- Câu trả lời có thể chưa đầy đủ, lỗi thời, hiểu khác câu hỏi hoặc phản ánh chính sách trên giấy thay vì hoạt động thực tế.
- Nhà cung cấp có thể dùng một chứng nhận hoặc báo cáo chung cho nhiều dịch vụ, trong khi dịch vụ của tổ chức chỉ được bao phủ một phần.
- Bằng chứng có thể bị giới hạn bởi bảo mật, hợp đồng hoặc quyền của nhà cung cấp đối với khách hàng khác.
- Câu trả lời có thể không phản ánh nhà thầu phụ hoặc thành phần dịch vụ bên ngoài.
- Bảng câu hỏi tại một thời điểm không tự động phản ánh thay đổi sau đó.
- Điểm số tổng hợp có thể che khuất một phát hiện nghiêm trọng nếu tiêu chí và quy tắc chuyển cấp không được thiết kế tốt.

Do đó, cần kết hợp bảng câu hỏi với phân loại nhà cung cấp, đánh giá rủi ro theo dịch vụ, kiểm tra bằng chứng, điều khoản hợp đồng và giám sát trong suốt thời gian hợp tác.

## 3. Bắt đầu từ dịch vụ và mức độ rủi ro

Không nên gửi cùng một bộ câu hỏi cho mọi nhà cung cấp. Trước tiên cần hiểu dịch vụ được cung cấp và cách dịch vụ đó liên quan đến mục tiêu của tổ chức.

### Xác định dịch vụ và luồng dữ liệu

Làm rõ:

- Nhà cung cấp thực hiện chức năng gì và dịch vụ hỗ trợ quy trình nào?
- Dịch vụ có xử lý, lưu trữ, truyền hoặc truy cập dữ liệu của tổ chức/khách hàng không?
- Loại dữ liệu nào được xử lý: dữ liệu công khai, nội bộ, bí mật, dữ liệu cá nhân, dữ liệu tài chính hay dữ liệu nhạy cảm khác?
- Dữ liệu được lưu ở đâu, truyền qua đâu và ai có thể truy cập?
- Nhà cung cấp có quyền truy cập môi trường sản xuất, tài khoản đặc quyền hoặc hệ thống nội bộ không?
- Dịch vụ có phụ thuộc vào nhà thầu phụ, nền tảng đám mây hoặc dịch vụ bên ngoài nào?
- Nếu dịch vụ gián đoạn, tổ chức có thể tiếp tục hoạt động bằng cách nào và trong bao lâu?
- Việc thay thế nhà cung cấp hoặc chuyển dữ liệu đi có khó khăn không?

Luồng dữ liệu nên được mô tả đủ để xác định điểm tiếp xúc và phạm vi đánh giá. Ví dụ, nhà cung cấp gửi email thông báo có thể nhận địa chỉ email và nội dung thông báo; nhà cung cấp xử lý thanh toán có thể tiếp xúc với dữ liệu giao dịch và tích hợp trực tiếp với hệ thống trọng yếu. Hai dịch vụ này cần mức độ thẩm định khác nhau.

### Phân loại mức độ quan trọng

Tổ chức có thể phân loại nhà cung cấp hoặc dịch vụ theo mức độ rủi ro, chẳng hạn thấp, trung bình, cao và trọng yếu. Tiêu chí có thể gồm:

- Mức nhạy cảm và khối lượng dữ liệu được xử lý.
- Quyền truy cập vào hệ thống, mạng hoặc tài khoản của tổ chức.
- Mức độ quan trọng của dịch vụ đối với hoạt động kinh doanh.
- Khả năng ảnh hưởng đến khách hàng, nhân viên hoặc đối tác.
- Nghĩa vụ pháp lý, quy định và hợp đồng liên quan.
- Mức phụ thuộc vào nhà cung cấp và khả năng thay thế.
- Số lượng, mức độ phụ thuộc và vị trí của nhà thầu phụ.
- Khả năng phục hồi, thời gian gián đoạn có thể chấp nhận và mức độ tập trung rủi ro.

Ví dụ phân loại:

| Mức | Đặc điểm dịch vụ tham khảo | Cách thẩm định |
|---|---|---|
| Thấp | Không xử lý dữ liệu nhạy cảm, không truy cập hệ thống nội bộ, ảnh hưởng hoạt động hạn chế. | Bộ câu hỏi rút gọn, xác nhận điều khoản cơ bản và rà soát theo chu kỳ phù hợp. |
| Trung bình | Xử lý dữ liệu nội bộ hoặc dữ liệu cá nhân ở phạm vi giới hạn; ảnh hưởng vận hành có thể kiểm soát. | Bộ câu hỏi theo chủ đề, yêu cầu bằng chứng cho kiểm soát chính và rà soát định kỳ. |
| Cao | Xử lý dữ liệu nhạy cảm, tích hợp hệ thống quan trọng hoặc có quyền truy cập đáng kể. | Đánh giá chuyên sâu, kiểm tra báo cáo độc lập, làm rõ nhà thầu phụ và điều kiện hợp đồng. |
| Trọng yếu | Dịch vụ thiết yếu, dữ liệu có tác động lớn, phụ thuộc cao hoặc khó thay thế. | Thẩm định tăng cường, đánh giá liên tục, kế hoạch liên tục/thoát dịch vụ và cơ chế chuyển cấp rõ ràng. |

Đây là mô hình minh họa. Tổ chức cần định nghĩa tiêu chí và ngưỡng dựa trên hoạt động, khẩu vị rủi ro và nghĩa vụ thực tế. Mức phân loại nên gắn với dịch vụ cụ thể; cùng một nhà cung cấp có thể cung cấp một dịch vụ rủi ro thấp và một dịch vụ rủi ro cao.

## 4. Xác định phạm vi và cấu trúc bảng câu hỏi

Sau khi phân loại dịch vụ, hãy xác định câu hỏi nào cần thiết để đánh giá rủi ro. Có thể tổ chức bảng câu hỏi theo các miền kiểm soát.

| Miền kiểm soát | Nội dung cần tìm hiểu |
|---|---|
| Quản trị an toàn thông tin | Chính sách, trách nhiệm, quản lý rủi ro, giám sát lãnh đạo và cơ chế ngoại lệ. |
| Quản lý tài sản và dữ liệu | Kiểm kê, phân loại, chủ sở hữu, lưu trữ, chia sẻ, xóa và hoàn trả dữ liệu. |
| Quản lý truy cập | Xác thực, phân quyền tối thiểu, tài khoản đặc quyền, rà soát và thu hồi quyền. |
| Mã hóa và quản lý khóa | Bảo vệ dữ liệu khi truyền/lưu, quản lý khóa, vòng đời và quyền truy cập khóa. |
| Bảo mật hạ tầng và ứng dụng | Cấu hình, vá lỗi, phát triển an toàn, kiểm thử, phân đoạn và quản lý thay đổi. |
| Giám sát và phát hiện | Nhật ký, cảnh báo, theo dõi bất thường, thời gian lưu và quy trình xử lý. |
| Ứng phó sự cố | Tiếp nhận, phân loại, điều tra, thông báo, phối hợp và bài học sau sự cố. |
| Sao lưu và phục hồi | Tần suất, bảo vệ bản sao, kiểm thử khôi phục, RTO/RPO và phương án dự phòng. |
| Nhân sự và nhận thức | Kiểm tra trước tuyển dụng khi phù hợp, đào tạo, thay đổi vai trò và chấm dứt hợp đồng. |
| Bảo mật vật lý | Kiểm soát ra vào, giám sát khu vực và bảo vệ thiết bị. |
| Nhà thầu phụ và chuỗi cung ứng | Danh sách, thẩm định, nghĩa vụ chuyển tiếp, giám sát và thay đổi nhà thầu phụ. |
| Quyền riêng tư và tuân thủ | Vai trò xử lý dữ liệu, mục đích, lưu giữ, yêu cầu của chủ thể dữ liệu và nghĩa vụ liên quan. |
| Quản lý thay đổi dịch vụ | Thông báo thay đổi kiến trúc, địa điểm, quyền truy cập, nhân sự hoặc điều kiện dịch vụ. |
| Thoát dịch vụ và tính di chuyển | Hoàn trả/xóa dữ liệu, hỗ trợ chuyển đổi, định dạng xuất dữ liệu và chấm dứt quyền truy cập. |

Không nhất thiết phải đưa mọi miền vào mọi bảng câu hỏi. Hãy chọn miền liên quan đến dịch vụ và mức độ rủi ro. Nếu dịch vụ không xử lý dữ liệu cá nhân, câu hỏi chi tiết về quy trình yêu cầu của chủ thể dữ liệu có thể không cần thiết, nhưng kết luận không áp dụng cần được ghi nhận.

## 5. Thiết kế câu hỏi tốt

Một câu hỏi tốt giúp nhà cung cấp hiểu rõ nội dung cần trả lời và giúp tổ chức xác định bằng chứng cần xem xét. Câu hỏi nên cụ thể, trung lập, có phạm vi và tránh gộp nhiều vấn đề độc lập vào một câu.

### Viết câu hỏi rõ và có thể xác minh

Tránh câu hỏi quá rộng như “Nhà cung cấp có an toàn không?” hoặc “Có áp dụng các biện pháp tốt nhất không?”. Có thể chuyển thành câu hỏi có thể kiểm tra:

**Câu hỏi rộng:** “Nhà cung cấp có quản lý truy cập tốt không?”

**Câu hỏi cụ thể hơn:** “Nhà cung cấp có yêu cầu phê duyệt trước khi cấp quyền truy cập vào môi trường sản xuất của dịch vụ này không? Vui lòng mô tả người phê duyệt, cách giới hạn quyền và bằng chứng rà soát quyền gần nhất.”

### Hỏi theo phạm vi dịch vụ

Một nhà cung cấp có thể có nhiều sản phẩm, trung tâm dữ liệu và đơn vị vận hành. Câu hỏi cần chỉ rõ dịch vụ, môi trường, loại dữ liệu và phạm vi cần trả lời. Nếu yêu cầu chứng nhận hoặc báo cáo độc lập, cần xác nhận báo cáo bao phủ đúng pháp nhân, dịch vụ, địa điểm và thời gian.

### Tách câu hỏi nhiều ý

Không nên gộp “MFA, mã hóa, sao lưu và giám sát có được áp dụng không?” vào một câu trả lời Có/Không. Nhà cung cấp có thể đáp ứng một phần nhưng không thể thể hiện rõ khoảng trống. Hãy tách thành các câu riêng và cho phép mô tả phạm vi, ngoại lệ.

### Yêu cầu câu trả lời có cấu trúc

Mỗi câu hỏi có thể có các trường:

- Câu trả lời: Có, Không, Một phần, Không áp dụng hoặc Chưa xác định.
- Mô tả: cách kiểm soát được thực hiện và phạm vi bao phủ.
- Bằng chứng: tài liệu hoặc báo cáo tham chiếu.
- Ngoại lệ: hệ thống, địa điểm, nhóm người dùng hoặc điều kiện chưa được bao phủ.
- Chủ sở hữu: đầu mối có thể xác nhận thông tin.
- Ngày cập nhật: thời điểm thông tin được xác nhận.

Không áp đặt câu trả lời Có/Không cho những câu hỏi cần giải thích. “Không áp dụng” phải có lý do gắn với phạm vi dịch vụ; “Chưa xác định” thể hiện thiếu thông tin và cần theo dõi.

## 6. Ví dụ câu hỏi theo từng miền kiểm soát

Các câu hỏi sau là ví dụ để thiết kế bảng hỏi; cần điều chỉnh theo dịch vụ, mức rủi ro và yêu cầu hợp đồng.

### Quản trị và trách nhiệm

- Nhà cung cấp có chính sách an toàn thông tin được cấp quản lý phê duyệt và rà soát định kỳ không?
- Ai chịu trách nhiệm về an toàn thông tin của dịch vụ được cung cấp?
- Rủi ro an toàn thông tin được nhận diện, đánh giá, theo dõi và chuyển cấp như thế nào?
- Ngoại lệ kiểm soát được phê duyệt, ghi nhận thời hạn và rà soát ra sao?

### Dữ liệu và quyền riêng tư

- Những loại dữ liệu nào của tổ chức/khách hàng được thu thập, xử lý, lưu trữ hoặc truyền bởi dịch vụ?
- Dữ liệu được lưu ở quốc gia/khu vực nào và những bên nào có thể truy cập?
- Nhà cung cấp phân loại, giới hạn truy cập, lưu giữ và xóa dữ liệu theo tiêu chí nào?
- Khi kết thúc dịch vụ, dữ liệu được hoàn trả hoặc xóa như thế nào và có bằng chứng xác nhận không?

### Quản lý truy cập

- Quyền truy cập của nhân viên và nhà thầu được phê duyệt theo vai trò nào?
- MFA có được áp dụng cho truy cập từ xa và tài khoản đặc quyền trong phạm vi dịch vụ không?
- Quyền được rà soát với tần suất nào và ai xác nhận?
- Tài khoản được khóa hoặc thu hồi trong bao lâu sau khi người dùng nghỉ việc hoặc thay đổi vai trò?
- Phiên truy cập đặc quyền có được ghi nhật ký và giám sát không?

### Bảo mật kỹ thuật

- Nhà cung cấp quản lý cấu hình chuẩn và phát hiện cấu hình sai như thế nào?
- Lỗ hổng được đánh giá, ưu tiên và khắc phục theo tiêu chí hoặc thời hạn nào?
- Thay đổi sản xuất có được kiểm thử, phê duyệt và ghi lại không?
- Dữ liệu được mã hóa khi truyền và khi lưu trong những thành phần nào? Ai quản lý khóa?
- Ứng dụng có được kiểm thử bảo mật trước khi phát hành và sau thay đổi trọng yếu không?

### Giám sát và ứng phó sự cố

- Những sự kiện nào được ghi nhật ký, lưu trong bao lâu và ai có quyền truy cập?
- Cảnh báo quan trọng được tiếp nhận và xử lý theo quy trình nào?
- Nhà cung cấp thông báo cho khách hàng khi có sự cố ảnh hưởng đến dịch vụ hoặc dữ liệu trong điều kiện và thời hạn nào?
- Có quy trình phối hợp điều tra, bảo toàn bằng chứng và cập nhật trạng thái sự cố không?
- Sự cố và tình huống suýt xảy ra có được phân tích nguyên nhân và theo dõi hành động khắc phục không?

### Liên tục hoạt động và phục hồi

- Dịch vụ có phân tích tác động kinh doanh và kế hoạch liên tục hoạt động không?
- RTO (thời gian khôi phục mục tiêu) và RPO (điểm khôi phục mục tiêu) được xác định như thế nào?
- Bản sao lưu có được bảo vệ khỏi sửa/xóa trái phép và kiểm thử khôi phục định kỳ không?
- Kết quả diễn tập gần nhất có đáp ứng mục tiêu đã công bố không? Nếu không, hành động nào đang mở?

### Nhà thầu phụ và chuỗi cung ứng

- Những nhà thầu phụ nào tham gia cung cấp hoặc hỗ trợ dịch vụ?
- Nhà cung cấp thẩm định an toàn thông tin của nhà thầu phụ trước khi sử dụng như thế nào?
- Các yêu cầu bảo mật có được chuyển tiếp vào hợp đồng với nhà thầu phụ không?
- Khách hàng được thông báo hoặc có quyền phản đối thay đổi nhà thầu phụ theo cơ chế nào?
- Nhà cung cấp giám sát sự cố và rủi ro phát sinh từ nhà thầu phụ ra sao?

## 7. Yêu cầu và đánh giá bằng chứng

Bằng chứng giúp xác minh câu trả lời có đúng với dịch vụ và thời gian đánh giá hay không. Cần yêu cầu đúng loại bằng chứng cho từng câu hỏi, tránh đòi hỏi tài liệu quá rộng hoặc không liên quan.

| Loại bằng chứng | Có thể hỗ trợ xác minh | Giới hạn cần xem xét |
|---|---|---|
| Chính sách/quy trình | Mục tiêu, trách nhiệm và yêu cầu được thiết kế. | Không chứng minh quy trình đã được thực hiện. |
| Sơ đồ kiến trúc/luồng dữ liệu | Thành phần, kết nối, vị trí lưu trữ và phạm vi dịch vụ. | Có thể lỗi thời hoặc không thể hiện cấu hình thực tế. |
| Báo cáo kiểm toán/chứng nhận độc lập | Một số kiểm soát được đánh giá theo tiêu chí và phạm vi xác định. | Cần xem kỳ báo cáo, phạm vi, ngoại lệ, ý kiến và dịch vụ được bao phủ. |
| Báo cáo kiểm thử bảo mật | Kết quả kiểm thử trong phạm vi và thời điểm cụ thể. | Không chứng minh không còn lỗ hổng; cần xem phạm vi, phương pháp và hành động khắc phục. |
| Cấu hình và ảnh chụp hệ thống | Trạng thái cấu hình tại thời điểm thu thập. | Có thể không chứng minh hoạt động liên tục hoặc toàn bộ môi trường. |
| Nhật ký và báo cáo vận hành | Hoạt động thực tế, thời điểm và xử lý sự kiện. | Cần kiểm tra tính toàn vẹn, phạm vi, kỳ dữ liệu và nguồn tạo. |
| Biên bản diễn tập/khôi phục | Khả năng thực hiện quy trình trong tình huống thử nghiệm. | Kết quả có thể không đại diện cho mọi tình huống hoặc tải thực tế. |
| Hợp đồng và phụ lục | Nghĩa vụ, trách nhiệm, quyền kiểm tra, thông báo và xử lý dữ liệu. | Điều khoản trên giấy cần được đối chiếu với thực tế vận hành. |

### Kiểm tra tính phù hợp của bằng chứng

Khi nhận bằng chứng, hãy kiểm tra:

1. **Đúng đối tượng:** tài liệu có liên quan đến pháp nhân và dịch vụ đang đánh giá không?
2. **Đúng phạm vi:** hệ thống, địa điểm, dữ liệu và nhà thầu phụ có được bao phủ không?
3. **Đúng thời gian:** tài liệu có còn hiệu lực và bao phủ kỳ cần xem xét không?
4. **Đủ nội dung:** có ngoại lệ, giới hạn, điều kiện hoặc phát hiện chưa khắc phục không?
5. **Có nguồn gốc:** ai tạo, ai xác nhận và tài liệu được phát hành khi nào?
6. **Có thể kiểm chứng:** tổ chức có thể đối chiếu với nguồn, báo cáo hoặc bằng chứng khác không?

Ví dụ, một chứng nhận hệ thống quản lý có thể xác nhận phạm vi được chứng nhận theo tiêu chuẩn cụ thể, nhưng không tự chứng minh rằng mọi dịch vụ của nhà cung cấp đều nằm trong phạm vi. Cần đọc tuyên bố phạm vi, địa điểm, ngoại lệ và ngày hiệu lực.

### Bảo vệ thông tin khi trao đổi bằng chứng

Nhà cung cấp có thể không thể chia sẻ sơ đồ mạng chi tiết, mã nguồn hoặc báo cáo chứa thông tin khách hàng khác. Tổ chức nên thống nhất kênh bảo mật và mức bằng chứng thay thế phù hợp, chẳng hạn bản tóm tắt đã được kiểm toán độc lập, bản trích xuất đã che thông tin hoặc phiên xem có giám sát.

Không yêu cầu nhà cung cấp gửi mật khẩu, khóa bí mật, token truy cập hoặc dữ liệu khách hàng không liên quan. Mọi bằng chứng cần được lưu và chia sẻ theo quy định bảo vệ thông tin của hai bên.

## 8. Đánh giá câu trả lời và xác minh tính nhất quán

Không nên chấm điểm ngay khi nhận bảng trả lời. Trước hết cần kiểm tra tính đầy đủ và hợp lý.

### Phát hiện câu trả lời thiếu hoặc mâu thuẫn

Các dấu hiệu cần làm rõ:

- Trả lời “Có” nhưng không mô tả phạm vi hoặc không cung cấp bằng chứng.
- Câu trả lời nói “tất cả hệ thống” nhưng báo cáo chỉ bao phủ một địa điểm hoặc một sản phẩm.
- Chính sách quy định rà soát hằng quý nhưng hồ sơ vận hành chỉ có một lần trong năm.
- Báo cáo độc lập nêu ngoại lệ nhưng bảng câu hỏi trả lời “Không có phát hiện”.
- Nhà cung cấp khai không dùng nhà thầu phụ nhưng kiến trúc cho thấy dịch vụ phụ thuộc một nền tảng bên ngoài.
- Thông tin về vị trí dữ liệu hoặc thời gian thông báo sự cố khác với điều khoản hợp đồng.

Khi có mâu thuẫn, không tự chọn câu trả lời thuận lợi hơn. Ghi nhận câu hỏi cần làm rõ, yêu cầu nhà cung cấp xác nhận phiên bản đúng và cập nhật bằng chứng.

### Phân loại câu trả lời

Một cách phân loại tham khảo:

| Trạng thái | Ý nghĩa | Hành động tiếp theo |
|---|---|---|
| Đáp ứng | Có kiểm soát phù hợp, phạm vi rõ và bằng chứng đủ tin cậy. | Ghi nhận và tiếp tục đánh giá các miền khác. |
| Đáp ứng một phần | Có kiểm soát nhưng còn giới hạn hoặc ngoại lệ. | Làm rõ phạm vi, tác động và kế hoạch khắc phục. |
| Không đáp ứng | Không có kiểm soát hoặc kiểm soát không xử lý yêu cầu trọng yếu. | Đánh giá rủi ro, chuyển cấp và xác định điều kiện hợp tác. |
| Chưa có bằng chứng | Nhà cung cấp khẳng định có nhưng chưa chứng minh được. | Yêu cầu bằng chứng phù hợp hoặc đánh giá tăng cường. |
| Không áp dụng | Câu hỏi không liên quan đến dịch vụ theo phạm vi đã xác minh. | Ghi lý do và người xác nhận. |
| Chưa xác định | Câu trả lời chưa rõ, mâu thuẫn hoặc đang chờ xác minh. | Theo dõi câu hỏi mở và thời hạn phản hồi. |

“Chưa có bằng chứng” không đồng nghĩa chắc chắn kiểm soát không tồn tại, nhưng tổ chức cũng không nên ghi nhận kiểm soát là hiệu quả khi chưa xác minh. Cần phản ánh đúng mức độ không chắc chắn trong kết quả đánh giá.

## 9. Chấm điểm và xếp hạng rủi ro nhà cung cấp

Một số tổ chức dùng thang điểm để so sánh kết quả và ưu tiên thẩm định. Hệ thống điểm phải được định nghĩa trước, áp dụng nhất quán và không che khuất phát hiện trọng yếu.

### Chấm theo câu hỏi hoặc miền kiểm soát

Ví dụ thang điểm đáp ứng:

| Điểm | Mức đáp ứng | Diễn giải tham khảo |
|---:|---|---|
| 0 | Không đáp ứng | Không có kiểm soát phù hợp hoặc có bằng chứng kiểm soát thất bại nghiêm trọng. |
| 1 | Đáp ứng hạn chế | Có biện pháp nhưng thiếu phạm vi, triển khai hoặc bằng chứng đáng kể. |
| 2 | Đáp ứng một phần | Kiểm soát cơ bản tồn tại nhưng còn khoảng trống cần khắc phục. |
| 3 | Đáp ứng tốt | Kiểm soát phù hợp, được triển khai và có bằng chứng vận hành; còn hạn chế nhỏ. |
| 4 | Đáp ứng đầy đủ | Phạm vi phù hợp, kiểm soát vận hành ổn định, được giám sát và kiểm chứng định kỳ. |

Điểm cao biểu thị mức đáp ứng tốt hơn theo thang này. Tổ chức cần xác định cách xử lý câu trả lời chưa có bằng chứng và không áp dụng; không tự động coi “Không áp dụng” là điểm tối đa.

### Trọng số theo mức độ quan trọng

Không phải mọi câu hỏi có ý nghĩa như nhau. MFA cho tài khoản đặc quyền, thông báo sự cố, bảo vệ dữ liệu nhạy cảm hoặc khả năng phục hồi của dịch vụ trọng yếu có thể có trọng số cao hơn một chủ đề ít ảnh hưởng. Trọng số phải dựa trên mục tiêu và mức rủi ro, không được điều chỉnh sau khi thấy kết quả để làm điểm tổng thể thuận lợi hơn.

Một cách tính tham khảo là lấy điểm từng câu hỏi nhân với trọng số, sau đó tổng hợp theo miền. Cần xác định trước cách chuẩn hóa điểm, cách xử lý câu hỏi không áp dụng, thiếu bằng chứng và ngoại lệ. Công thức điểm không phải xác suất sự cố và không thay thế đánh giá chuyên môn.

### Quy tắc chuyển cấp

Một số phát hiện cần chuyển cấp bất kể điểm trung bình, chẳng hạn:

- Nhà cung cấp có quyền truy cập đặc quyền nhưng không có xác thực phù hợp hoặc không thể truy vết.
- Dữ liệu nhạy cảm được xử lý ngoài phạm vi đã phê duyệt hoặc không rõ vị trí lưu trữ.
- Không có cơ chế thông báo sự cố phù hợp với nghĩa vụ và thời hạn áp dụng.
- Có phát hiện nghiêm trọng chưa khắc phục trong báo cáo độc lập hoặc kiểm thử.
- Không có khả năng khôi phục dịch vụ trọng yếu hoặc không thể chứng minh bản sao lưu sử dụng được.
- Nhà cung cấp từ chối cung cấp thông tin thiết yếu hoặc đưa ra câu trả lời mâu thuẫn chưa được giải quyết.

Kết quả cuối cùng nên kết hợp điểm, phát hiện trọng yếu, mức độ tin cậy, phạm vi và bối cảnh dịch vụ. Một nhà cung cấp có điểm trung bình tốt vẫn có thể không phù hợp nếu tồn tại một khoảng trống nghiêm trọng đối với dữ liệu hoặc dịch vụ trọng yếu.

## 10. Từ kết quả questionnaire đến quyết định

Kết quả bảng câu hỏi là đầu vào cho quyết định quản trị rủi ro, không phải quyết định tự động. Tùy mức rủi ro và thẩm quyền, tổ chức có thể:

- Chấp thuận nhà cung cấp trong phạm vi và điều kiện đã xác định.
- Yêu cầu kế hoạch khắc phục trước khi ký hợp đồng hoặc trước khi kết nối hệ thống.
- Chấp thuận có điều kiện, giới hạn dữ liệu/quyền truy cập và đặt thời hạn khắc phục.
- Yêu cầu bằng chứng bổ sung, đánh giá kỹ thuật hoặc báo cáo độc lập.
- Đàm phán điều khoản hợp đồng về bảo mật, thông báo sự cố, quyền kiểm tra, nhà thầu phụ, hoàn trả/xóa dữ liệu và chấm dứt dịch vụ.
- Không lựa chọn hoặc dừng dịch vụ nếu rủi ro không thể giảm về mức chấp nhận hoặc có nghĩa vụ không thể đáp ứng.

Người sở hữu dịch vụ cần tham gia vì họ hiểu mức phụ thuộc và tác động kinh doanh. An toàn thông tin đánh giá kiểm soát và rủi ro kỹ thuật; pháp chế/tuân thủ xem xét nghĩa vụ; quản lý nhà cung cấp kiểm tra điều kiện thương mại và hợp đồng; cấp có thẩm quyền quyết định theo ma trận nội bộ.

Không nên coi một điều khoản bồi thường hoặc bảo hiểm là biện pháp loại bỏ rủi ro an toàn thông tin. Những điều khoản này có thể phân bổ một phần trách nhiệm hoặc tổn thất tài chính, nhưng không ngăn dữ liệu bị lộ hay dịch vụ bị gián đoạn.

## 11. Theo dõi hành động khắc phục

Mỗi khoảng trống cần được ghi thành một hành động có thể theo dõi. Hồ sơ nên có:

| Trường | Nội dung |
|---|---|
| Mã phát hiện | Mã liên kết với câu hỏi và miền kiểm soát. |
| Mô tả khoảng trống | Điều gì chưa đáp ứng, phạm vi và bằng chứng. |
| Mức rủi ro | Tác động đến dữ liệu, dịch vụ, nghĩa vụ và hoạt động. |
| Hành động cần thực hiện | Việc cụ thể để giảm khoảng trống hoặc giảm rủi ro. |
| Người phụ trách | Đầu mối nhà cung cấp và người theo dõi phía tổ chức. |
| Thời hạn | Ngày hoàn thành và các mốc trung gian. |
| Bằng chứng hoàn thành | Tài liệu, cấu hình, nhật ký, kết quả kiểm thử hoặc xác nhận độc lập. |
| Trạng thái | Mới, đang thực hiện, chờ xác minh, hoàn tất hoặc quá hạn. |
| Quyết định | Chấp nhận, chấp nhận có điều kiện, chuyển cấp hoặc từ chối. |

Không đóng phát hiện chỉ vì nhà cung cấp gửi kế hoạch hoặc tuyên bố đã khắc phục. Cần kiểm tra bằng chứng phù hợp với hành động. Ví dụ, nếu nhà cung cấp cam kết bật MFA, cần xác minh phạm vi tài khoản và báo cáo cấu hình thay vì chỉ nhận email xác nhận.

Nếu chấp thuận có điều kiện, phải ghi rõ biện pháp tạm thời, giới hạn dịch vụ, người phê duyệt, thời hạn và điều kiện chuyển cấp khi nhà cung cấp không hoàn thành. Không để một hành động quá hạn kéo dài mà không đánh giá lại rủi ro.

## 12. Quản lý bảng câu hỏi trong vòng đời nhà cung cấp

Thẩm định không kết thúc khi hợp đồng được ký. Rủi ro có thể thay đổi khi nhà cung cấp cập nhật dịch vụ, thay đổi nhà thầu phụ, di chuyển dữ liệu, gặp sự cố hoặc thay đổi quyền truy cập.

```mermaid
flowchart TD
    A[Đề xuất sử dụng nhà cung cấp] --> B[Phân loại dịch vụ và rủi ro]
    B --> C[Chọn bảng câu hỏi và bằng chứng]
    C --> D[Nhà cung cấp trả lời]
    D --> E[Kiểm tra và xác minh]
    E --> F[Đánh giá rủi ro và khoảng trống]
    F --> G[Quyết định và điều kiện hợp tác]
    G --> H[Theo dõi hành động và dịch vụ]
    H --> I[Rà soát định kỳ hoặc khi có thay đổi]
    I --> C
    H --> J[Chấm dứt dịch vụ và xác minh thoát]
```

### Trước khi lựa chọn hoặc ký hợp đồng

Xác định dịch vụ, dữ liệu, quyền truy cập, nhà thầu phụ, vị trí xử lý và mức quan trọng. Gửi bảng câu hỏi phù hợp, yêu cầu bằng chứng, đánh giá khoảng trống và xác định điều kiện cần hoàn tất trước khi bắt đầu.

### Khi triển khai dịch vụ

Xác nhận kiến trúc và luồng dữ liệu thực tế có khớp với thông tin đã khai báo. Kiểm tra tài khoản, quyền truy cập, tích hợp, cấu hình bảo mật, đầu mối sự cố và cơ chế giám sát đã được thiết lập.

### Trong thời gian hợp tác

Rà soát định kỳ theo mức rủi ro và theo sự kiện. Có thể yêu cầu cập nhật bảng câu hỏi, báo cáo kiểm soát, thông tin sự cố hoặc bằng chứng mới. Các sự kiện kích hoạt gồm thay đổi dịch vụ, nhà thầu phụ, địa điểm xử lý, quyền truy cập, cấu trúc sở hữu, sự cố lớn hoặc phát hiện kiểm toán.

### Khi chấm dứt dịch vụ

Xác minh dữ liệu được hoàn trả hoặc xóa theo thỏa thuận, tài khoản và kết nối bị thu hồi, tài sản được bàn giao và nghĩa vụ còn hiệu lực được duy trì. Bảng câu hỏi và hồ sơ thẩm định cần được lưu theo quy định lưu trữ của tổ chức.

## 13. Quản lý nhà thầu phụ và rủi ro chuỗi cung ứng

Nhà cung cấp có thể dựa vào nhiều bên khác để cung cấp dịch vụ. Một nhà cung cấp đám mây có thể sử dụng dịch vụ định danh, giám sát, lưu trữ hoặc hỗ trợ từ các bên khác. Nếu chỉ đánh giá pháp nhân ký hợp đồng trực tiếp mà bỏ qua các phụ thuộc quan trọng, tổ chức có thể không nhìn thấy đầy đủ rủi ro.

Cần làm rõ:

- Danh sách nhà thầu phụ và chức năng họ đảm nhiệm.
- Loại dữ liệu hoặc quyền truy cập mà từng bên có.
- Địa điểm xử lý và lưu trữ liên quan.
- Cách nhà cung cấp trực tiếp thẩm định và giám sát nhà thầu phụ.
- Nghĩa vụ bảo mật, thông báo sự cố và hợp tác điều tra có được chuyển tiếp không.
- Cơ chế thông báo khi thay đổi hoặc bổ sung nhà thầu phụ.
- Phương án thay thế nếu một nhà thầu phụ ngừng cung cấp dịch vụ.

Không phải mọi nhà thầu phụ đều có mức rủi ro như nhau. Cần ưu tiên các bên xử lý dữ liệu nhạy cảm, có quyền truy cập đặc quyền hoặc cung cấp thành phần thiết yếu. Nếu nhà cung cấp không thể tiết lộ thông tin chi tiết vì lý do bảo mật, tổ chức có thể yêu cầu bằng chứng hoặc xác nhận độc lập phù hợp để hiểu phạm vi và kiểm soát.

## 14. Chỉ số theo dõi chất lượng thẩm định nhà cung cấp

Chỉ số giúp tổ chức theo dõi tiến độ và chất lượng của quy trình questionnaire. Một số chỉ số tham khảo:

| Chỉ số | Ý nghĩa | Lưu ý |
|---|---|---|
| Tỷ lệ nhà cung cấp được phân loại trước khi sử dụng | Mức độ hoàn thành bước xác định mức rủi ro. | Cần xác định mẫu số là nhà cung cấp mới hay toàn bộ danh mục. |
| Tỷ lệ questionnaire hoàn thành đúng hạn | Khả năng thu thập thông tin theo lịch. | Hoàn thành không đồng nghĩa câu trả lời có chất lượng. |
| Tỷ lệ câu trả lời trọng yếu có bằng chứng | Mức độ xác minh các kiểm soát quan trọng. | Chỉ tính bằng chứng phù hợp và còn hiệu lực. |
| Số phát hiện rủi ro cao còn mở | Khoảng trống đáng kể chưa được giải quyết. | Phân tích theo dịch vụ và thời gian quá hạn. |
| Tỷ lệ hành động khắc phục quá hạn | Khả năng nhà cung cấp và tổ chức hoàn tất cam kết. | Theo dõi chủ sở hữu và cơ chế chuyển cấp. |
| Thời gian trung bình thẩm định | Thời gian từ khi bắt đầu đến khi có quyết định. | Không tối ưu tốc độ bằng cách bỏ qua kiểm tra trọng yếu. |
| Tỷ lệ nhà cung cấp được rà soát đúng chu kỳ | Mức độ duy trì giám sát sau khi ký hợp đồng. | Chu kỳ nên dựa trên mức rủi ro và sự kiện kích hoạt. |
| Tỷ lệ thay đổi nhà thầu phụ được đánh giá | Mức độ kiểm soát thay đổi trong chuỗi cung ứng. | Cần đối chiếu với thông báo và danh sách nhà thầu phụ. |

Mỗi chỉ số cần có định nghĩa, nguồn dữ liệu, tần suất, người sở hữu và ngưỡng cảnh báo. Không nên dùng số lượng questionnaire đã gửi làm thước đo duy nhất cho hiệu quả quản trị rủi ro nhà cung cấp.

## 15. Ví dụ tổng hợp: đánh giá nhà cung cấp dịch vụ đám mây

Một doanh nghiệp muốn thuê nhà cung cấp đám mây để lưu trữ dữ liệu khách hàng và vận hành ứng dụng đặt hàng. Dịch vụ có kết nối với hệ thống định danh của doanh nghiệp, xử lý dữ liệu cá nhân và phụ thuộc vào một số nhà thầu phụ.

### Xác định phạm vi

Nhóm thẩm định ghi nhận:

- Dữ liệu: thông tin liên hệ, lịch sử đặt hàng và thông tin giao dịch.
- Quyền truy cập: nhân viên nhà cung cấp có thể hỗ trợ vận hành; tài khoản quản trị có quyền cấu hình môi trường.
- Tính sẵn sàng: gián đoạn kéo dài có thể làm ngừng tiếp nhận đơn hàng.
- Phụ thuộc: dịch vụ lưu trữ, sao lưu, giám sát và hỗ trợ kỹ thuật.
- Mức quan trọng: cao hoặc trọng yếu theo tiêu chí nội bộ, cần xác định bằng phân tích tác động và khả năng thay thế.

### Chọn câu hỏi và bằng chứng

| Chủ đề | Câu hỏi | Bằng chứng yêu cầu |
|---|---|---|
| Truy cập đặc quyền | Tài khoản quản trị được cấp, bảo vệ và rà soát thế nào? | Báo cáo MFA, danh sách tài khoản, hồ sơ rà soát và nhật ký phiên. |
| Mã hóa | Dữ liệu được mã hóa khi truyền và khi lưu ở thành phần nào? | Kiến trúc mã hóa, mô tả quản lý khóa và phạm vi dịch vụ. |
| Sự cố | Nhà cung cấp thông báo và phối hợp điều tra ra sao? | Quy trình, điều khoản hợp đồng, diễn tập hoặc hồ sơ sự cố đã che thông tin. |
| Phục hồi | Dịch vụ đạt RTO/RPO nào và được kiểm thử ra sao? | Báo cáo diễn tập, kết quả khôi phục và báo cáo tính sẵn sàng. |
| Nhà thầu phụ | Những bên nào xử lý dữ liệu hoặc cung cấp thành phần thiết yếu? | Danh sách, chức năng, địa điểm và cơ chế thẩm định nhà thầu phụ. |

### Đánh giá câu trả lời

Nhà cung cấp cung cấp báo cáo kiểm soát độc lập nhưng báo cáo chỉ bao phủ nền tảng lưu trữ, không bao gồm dịch vụ hỗ trợ quản trị. Bảng câu hỏi trả lời MFA được áp dụng cho “tất cả tài khoản”, nhưng phụ lục nêu tài khoản khẩn cấp được miễn trừ. Nhà cung cấp cũng chưa cung cấp kết quả diễn tập khôi phục cho ứng dụng đặt hàng.

Nhóm đánh giá không nên kết luận toàn bộ dịch vụ đã đáp ứng. Cần yêu cầu làm rõ phạm vi báo cáo, danh sách tài khoản ngoại lệ, biện pháp bù trừ cho tài khoản khẩn cấp và bằng chứng phục hồi của dịch vụ cụ thể. Nếu khoảng trống liên quan đến quyền quản trị hoặc khả năng phục hồi có thể ảnh hưởng nghiêm trọng, cần chuyển cấp theo tiêu chí nội bộ.

### Quyết định và theo dõi

Tổ chức có thể yêu cầu nhà cung cấp hoàn tất kiểm soát MFA cho tài khoản thuộc phạm vi, cung cấp bằng chứng kiểm thử phục hồi và làm rõ nhà thầu phụ trước khi đưa dữ liệu thật vào dịch vụ. Nếu chấp thuận có điều kiện, quyết định cần ghi rõ giới hạn dữ liệu, quyền truy cập, người phê duyệt, thời hạn và điều kiện dừng hoặc chuyển cấp nếu không hoàn thành.

Sau khi dịch vụ hoạt động, tổ chức cần theo dõi sự cố, thay đổi nhà thầu phụ, báo cáo kiểm soát và các hành động còn mở. Kết quả questionnaire ban đầu là đường cơ sở; nó cần được cập nhật khi dịch vụ hoặc bối cảnh thay đổi.

## 16. Lỗi thường gặp khi sử dụng vendor security questionnaire

- **Gửi một bảng hỏi giống nhau cho mọi nhà cung cấp:** câu hỏi không tương xứng với dịch vụ và mức rủi ro, gây tốn công nhưng bỏ sót nội dung trọng yếu.
- **Chỉ hỏi Có/Không:** không thu thập được phạm vi, ngoại lệ, cách vận hành và bằng chứng.
- **Không xác định dịch vụ:** câu trả lời cấp doanh nghiệp không chứng minh kiểm soát của sản phẩm hoặc môi trường đang sử dụng.
- **Tin hoàn toàn vào tự khai báo:** bỏ qua xác minh báo cáo, cấu hình, nhật ký và phạm vi.
- **Chấp nhận chứng nhận không đúng phạm vi:** chứng nhận có thể không bao phủ pháp nhân, địa điểm hoặc dịch vụ cụ thể.
- **Không xem ngoại lệ:** một kiểm soát tốt ở đa số hệ thống vẫn có thể để lại khoảng trống nghiêm trọng ở tài khoản đặc quyền.
- **Chấm điểm máy móc:** điểm trung bình che khuất phát hiện nghiêm trọng hoặc thiếu bằng chứng.
- **Không đánh giá nhà thầu phụ:** bỏ sót phụ thuộc trong chuỗi cung ứng.
- **Không liên kết kết quả với hợp đồng:** phát hiện được ghi nhận nhưng không có điều kiện, quyền kiểm tra hoặc nghĩa vụ khắc phục.
- **Không theo dõi sau khi ký:** thông tin ban đầu lỗi thời nhưng tiếp tục được dùng như tình trạng hiện tại.
- **Không quản lý dữ liệu trao đổi:** tài liệu nhạy cảm được gửi qua kênh không phù hợp hoặc lưu quá phạm vi cần thiết.
- **Đóng phát hiện dựa trên lời hứa:** không kiểm tra bằng chứng hoàn thành và hiệu lực thực tế.

## 17. Bài tập áp dụng

Một công ty thương mại điện tử dự định thuê nhà cung cấp bên ngoài để vận hành dịch vụ hỗ trợ khách hàng. Nhà cung cấp cần truy cập hệ thống quản lý yêu cầu hỗ trợ, xem một phần thông tin đơn hàng và có thể tải tệp đính kèm do khách hàng gửi. Dịch vụ được vận hành tại nhiều địa điểm và có sử dụng nhà thầu phụ để cung cấp nền tảng tổng đài.

**Yêu cầu:**

1. Phân loại mức độ rủi ro của dịch vụ và giải thích các tiêu chí đã sử dụng.
2. Xác định luồng dữ liệu, quyền truy cập và các bên tham gia trong phạm vi.
3. Thiết kế ít nhất 12 câu hỏi questionnaire thuộc các miền: quản trị, dữ liệu, truy cập, giám sát, sự cố, nhà thầu phụ và chấm dứt dịch vụ.
4. Với mỗi câu hỏi, nêu loại câu trả lời và bằng chứng phù hợp.
5. Tạo ba câu trả lời giả định gồm một câu đáp ứng, một câu đáp ứng một phần và một câu chưa có bằng chứng; phân tích cách xử lý.
6. Xây dựng tiêu chí chuyển cấp cho phát hiện nghiêm trọng và cách đánh giá rủi ro còn lại.
7. Đề xuất điều kiện hợp đồng và chỉ số theo dõi sau khi dịch vụ đi vào hoạt động.

**Gợi ý phân tích:**

- Dịch vụ có quyền xem dữ liệu đơn hàng và tệp khách hàng nên cần xem xét phân loại dữ liệu, quyền truy cập, tải xuống và lưu trữ cục bộ.
- Cần xác định địa điểm vận hành, người dùng của nhà cung cấp, cơ chế MFA, thiết bị đầu cuối, ghi nhật ký và thu hồi quyền.
- Nền tảng tổng đài và nhà thầu phụ có thể xử lý dữ liệu; cần làm rõ vai trò, địa điểm, nghĩa vụ bảo mật và cơ chế thông báo thay đổi.
- Bằng chứng có thể gồm sơ đồ luồng dữ liệu, ma trận quyền, cấu hình truy cập, báo cáo giám sát, quy trình sự cố và danh sách nhà thầu phụ.
- Nếu nhà cung cấp không thể chứng minh giới hạn tải dữ liệu hoặc kiểm soát thiết bị đầu cuối, cần đánh giá tác động và xem xét hạn chế quyền hoặc yêu cầu biện pháp bổ sung.
- Điều kiện hợp đồng có thể gồm mục đích xử lý, giới hạn dữ liệu, thông báo sự cố, quyền đánh giá, nhà thầu phụ, hoàn trả/xóa dữ liệu và hỗ trợ chuyển đổi.

## Ghi nhớ

- Vendor security questionnaire là công cụ thu thập thông tin để thẩm định an toàn thông tin của nhà cung cấp; câu trả lời tự khai báo không thay thế xác minh.
- Bắt đầu từ dịch vụ, luồng dữ liệu, quyền truy cập, mức quan trọng và phụ thuộc trước khi chọn câu hỏi.
- Câu hỏi cần rõ, đúng phạm vi, tách biệt các ý và yêu cầu mô tả/bằng chứng phù hợp.
- Kiểm tra bằng chứng theo đối tượng, phạm vi, thời gian, nội dung, nguồn gốc và khả năng xác minh.
- Phân biệt đáp ứng, đáp ứng một phần, không đáp ứng, chưa có bằng chứng, không áp dụng và chưa xác định.
- Điểm số chỉ hỗ trợ ưu tiên; phát hiện trọng yếu và điều kiện chuyển cấp phải được xem xét riêng.
- Kết quả cần liên kết với quyết định, hợp đồng, hành động khắc phục, người chịu trách nhiệm và thời hạn.
- Thẩm định tiếp tục trong suốt vòng đời nhà cung cấp, bao gồm thay đổi dịch vụ, nhà thầu phụ và chấm dứt hợp tác.

Vendor security questionnaire có giá trị khi giúp tổ chức hiểu rủi ro thực tế của một dịch vụ và kiểm chứng được các cam kết của nhà cung cấp. Việc phân loại đúng, đặt câu hỏi phù hợp, xác minh bằng chứng và theo dõi hành động giúp tổ chức đưa ra quyết định hợp tác có căn cứ, đồng thời duy trì khả năng bảo vệ dữ liệu và hoạt động trong suốt vòng đời dịch vụ.
