# Xử lý control failure

Một tổ chức có thể đã thiết kế chính sách, quy trình và công cụ kiểm soát an toàn thông tin, nhưng các biện pháp đó vẫn có thể không hoạt động như dự kiến. Ví dụ, hệ thống giám sát ngừng thu thập nhật ký, quyền truy cập không được rà soát đúng hạn, bản sao lưu không khôi phục được hoặc quy trình phê duyệt thay đổi bị bỏ qua. Khi kiểm soát thất bại, rủi ro mà kiểm soát đó được thiết kế để giảm thiểu có thể tăng lên, trong khi tổ chức chưa chắc nhận ra ngay mức độ phơi nhiễm.

**Control failure (kiểm soát thất bại)** là tình trạng một kiểm soát không được thiết kế phù hợp, không được triển khai đầy đủ, không vận hành đúng, không phát hiện sai lệch hoặc không đạt kết quả cần thiết để xử lý rủi ro. Xử lý control failure là quá trình phát hiện, phản ứng, đánh giá ảnh hưởng, khôi phục khả năng kiểm soát, xử lý nguyên nhân và xác minh biện pháp khắc phục có hiệu lực.

Trong quản trị rủi ro an toàn thông tin, control failure cần được xử lý như một tín hiệu có thể làm thay đổi residual risk. Tổ chức phải xác định kiểm soát nào thất bại, trong khoảng thời gian nào, phạm vi nào bị ảnh hưởng, có sự kiện hay vi phạm nào đã xảy ra không, và cần làm gì để giảm phơi nhiễm trong khi khắc phục. Việc đóng một ticket hoặc sửa cấu hình chưa đủ để kết luận kiểm soát đã hoạt động ổn định trở lại.

## 1. Control failure là gì?

Kiểm soát (control) là biện pháp được thiết kế để duy trì hoặc thay đổi rủi ro theo hướng tổ chức mong muốn. Kiểm soát có thể là chính sách, quy trình, phân công trách nhiệm, cấu hình kỹ thuật, công cụ tự động, hoạt động giám sát hoặc kết hợp nhiều thành phần.

**Control failure** xảy ra khi kiểm soát không đạt mục tiêu đã xác định. Thất bại có thể là tạm thời hoặc kéo dài, ảnh hưởng một đối tượng hoặc toàn bộ phạm vi, được phát hiện trước khi có sự cố hoặc chỉ lộ ra sau khi sự kiện đã xảy ra.

Ví dụ:

- Quy tắc tường lửa được thiết kế để chặn truy cập không cần thiết nhưng thay đổi khẩn cấp đã mở cổng rộng hơn phạm vi phê duyệt.
- Quy trình thu hồi tài khoản khi nhân viên nghỉ việc tồn tại nhưng không nhận dữ liệu từ hệ thống nhân sự, khiến tài khoản cũ vẫn hoạt động.
- Hệ thống sao lưu báo cáo tác vụ thành công nhưng dữ liệu không thể khôi phục do khóa mã hóa không còn truy cập được.
- Công cụ SIEM được triển khai nhưng nguồn nhật ký quan trọng bị mất kết nối trong nhiều ngày.
- Người phê duyệt có quyền kiểm tra giao dịch của chính mình, làm kiểm soát phân tách nhiệm vụ không đạt mục tiêu.

Một sự cố có thể xảy ra dù kiểm soát được thiết kế và vận hành đúng, vì không kiểm soát nào loại bỏ hoàn toàn rủi ro. Ngược lại, kiểm soát có thể thất bại mà chưa gây ra sự cố. Vì vậy, cần phân biệt control failure, security incident và risk event; chúng có thể liên quan nhưng không phải lúc nào cũng là một sự kiện duy nhất.

## 2. Phân biệt control failure với các khái niệm liên quan

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Control failure | Kiểm soát không đạt mục tiêu thiết kế hoặc vận hành | Bản sao lưu không thể khôi phục dữ liệu |
| Control deficiency/gap | Thiếu hụt trong thiết kế, phạm vi hoặc triển khai kiểm soát | Quy trình không bao gồm tài khoản dịch vụ |
| Control exception | Sai lệch được cho phép theo quyết định có thẩm quyền và thời hạn | Tạm thời chưa áp dụng MFA với một hệ thống cũ theo ngoại lệ hợp lệ |
| Non-compliance | Không đáp ứng yêu cầu chính sách, tiêu chuẩn, quy định hoặc hợp đồng | Hệ thống không bật MFA và cũng không có ngoại lệ được phê duyệt |
| Security incident | Sự kiện đã xảy ra có thể ảnh hưởng đến an toàn thông tin | Tài khoản bị chiếm đoạt và dữ liệu bị truy cập trái phép |
| Risk event | Sự kiện gây hoặc có thể gây ảnh hưởng đến mục tiêu | Dịch vụ thanh toán ngừng hoạt động do cấu hình sai |
| Corrective action | Hành động loại bỏ nguyên nhân của một sai lệch đã phát hiện | Sửa quy trình triển khai để ngăn cấu hình sai tái diễn |

Một control failure có thể dẫn đến security incident, nhưng không phải mọi failure đều đã gây sự cố. Nếu có dấu hiệu xâm nhập, mất dữ liệu, gián đoạn hoặc vi phạm, cần kích hoạt quy trình ứng phó sự cố tương ứng song song với quy trình xử lý kiểm soát.

Control exception được phê duyệt không tự động là control failure. Tuy nhiên, nếu điều kiện của ngoại lệ không được duy trì, hết hạn mà chưa được gia hạn hoặc biện pháp bù đắp ngừng hoạt động, tổ chức phải đánh giá lại và có thể ghi nhận failure hoặc non-compliance.

## 3. Các dạng kiểm soát có thể thất bại

Kiểm soát thường được xem xét theo mục tiêu và cách vận hành. Phân loại giúp xác định nguyên nhân và phương án xử lý phù hợp.

### Thất bại trong thiết kế (design failure)

Kiểm soát được thiết kế không đủ để xử lý kịch bản hoặc không phù hợp với bối cảnh.

Ví dụ:

- Chính sách mật khẩu không bao phủ tài khoản dịch vụ và tài khoản khẩn cấp.
- Quy trình rà soát quyền chỉ kiểm tra nhân viên chính thức, bỏ qua nhà thầu.
- Cảnh báo giám sát không bao gồm nguồn nhật ký của hệ thống trọng yếu.
- Kiểm soát sao lưu không tính đến khóa mã hóa hoặc bản sao độc lập.

### Thất bại trong triển khai/phạm vi (implementation or coverage failure)

Thiết kế có thể phù hợp nhưng không được triển khai đầy đủ trên toàn bộ đối tượng cần bảo vệ.

Ví dụ: MFA được bật cho 95% tài khoản quản trị nhưng còn tài khoản đặc quyền cũ chưa được đưa vào danh mục.

### Thất bại trong vận hành (operating failure)

Kiểm soát đã được triển khai nhưng không thực hiện đúng tần suất, quy trình hoặc tiêu chí.

Ví dụ: rà soát quyền được yêu cầu hằng quý nhưng hai quý liên tiếp không có xác nhận của chủ sở hữu.

### Thất bại trong phát hiện hoặc phản ứng

Kiểm soát giám sát không phát hiện sai lệch đúng lúc hoặc không kích hoạt hành động phù hợp.

Ví dụ: cảnh báo đăng nhập bất thường được tạo nhưng không có người nhận, phân loại hoặc xử lý theo SLA.

### Thất bại trong phục hồi

Kiểm soát khôi phục không đưa hệ thống hoặc dữ liệu về trạng thái yêu cầu trong thời gian và mức độ toàn vẹn cần thiết.

Ví dụ: bản sao lưu có dữ liệu nhưng thời gian khôi phục vượt RTO, hoặc dữ liệu khôi phục không đạt RPO.

### Thất bại do phụ thuộc hoặc tương tác

Một kiểm soát riêng lẻ có thể hoạt động nhưng phụ thuộc của nó bị lỗi hoặc các kiểm soát không phối hợp như thiết kế.

Ví dụ: MFA phụ thuộc vào dịch vụ định danh dùng chung đang gián đoạn; công cụ giám sát hoạt động nhưng nguồn thời gian hệ thống sai khiến sự kiện khó đối chiếu.

## 4. Dấu hiệu và nguồn phát hiện control failure

Control failure có thể được phát hiện qua giám sát thường xuyên, kiểm tra độc lập hoặc sự kiện bất thường. Tổ chức nên kết hợp nhiều nguồn thay vì chỉ chờ kiểm toán hoặc sự cố.

| Nguồn phát hiện | Dấu hiệu thường gặp | Ví dụ bằng chứng |
|---|---|---|
| Giám sát tự động | Job lỗi, agent mất kết nối, cấu hình sai, cảnh báo không được xử lý | Log, dashboard, alert và ticket |
| Kiểm tra kiểm soát | Mẫu kiểm tra không đạt, thiếu phê duyệt hoặc thiếu bằng chứng | Test sheet, kết quả kiểm tra và biên bản |
| Kiểm toán nội bộ/độc lập | Phát hiện kiểm soát không được thiết kế hoặc vận hành hiệu quả | Audit finding và khuyến nghị |
| Sự cố và near miss | Sự kiện cho thấy biện pháp không ngăn hoặc không phát hiện kịp thời | Incident report, timeline và phân tích nguyên nhân |
| KRI/KPI | Chỉ số vượt ngưỡng hoặc xu hướng suy giảm | Báo cáo tỷ lệ rà soát quyền, thời gian xử lý cảnh báo |
| Rà soát quản lý | Owner không xác nhận, hoạt động không thực hiện hoặc ngoại lệ kéo dài | Biên bản review, danh sách overdue |
| Nhà cung cấp | Dịch vụ, chứng nhận, kiểm soát hoặc SLA không đạt cam kết | Báo cáo dịch vụ, thông báo sự cố và kết quả đánh giá |
| Thay đổi công nghệ | Kiểm soát bị vô hiệu hoặc không còn tương thích sau thay đổi | Change record, cấu hình trước/sau và kết quả kiểm thử |

Khi phát hiện, cần lưu thời điểm, nguồn, người phát hiện, phạm vi và bằng chứng gốc. Không sửa hoặc xóa log để làm sạch dữ liệu; việc bảo toàn bằng chứng phải tuân theo quy trình xử lý sự cố và chính sách lưu trữ.

## 5. Phân loại mức độ nghiêm trọng và ưu tiên phản ứng

Không phải mọi control failure đều có mức độ như nhau. Ưu tiên cần dựa trên rủi ro mà kiểm soát bảo vệ, phạm vi bị ảnh hưởng, thời gian tồn tại, khả năng khai thác, tác động và sự kiện đã xảy ra hay chưa.

Một ma trận tham khảo:

| Mức | Dấu hiệu | Hướng phản ứng gợi ý |
|---|---|---|
| Nghiêm trọng | Kiểm soát trọng yếu thất bại trên diện rộng; rủi ro vượt khẩu vị; có dấu hiệu sự cố hoặc nghĩa vụ bắt buộc bị ảnh hưởng | Kích hoạt phản ứng khẩn cấp, chuyển cấp ngay, áp dụng biện pháp cô lập/giảm phơi nhiễm và đánh giá sự cố |
| Cao | Kiểm soát quan trọng không hoạt động hoặc phạm vi lớn bị bỏ sót; nguy cơ tác động đáng kể | Giao owner và hành động ưu tiên, biện pháp tạm thời, báo cáo quản lý trong thời hạn ngắn |
| Trung bình | Failure có phạm vi giới hạn, có kiểm soát khác giảm bớt tác động và chưa có dấu hiệu sự cố | Khắc phục theo thời hạn quản lý, theo dõi chỉ báo và kiểm tra lại |
| Thấp | Sai lệch nhỏ, tác động hạn chế, có thể sửa nhanh và không làm thay đổi đáng kể residual risk | Ghi nhận, sửa chữa, theo dõi và xác minh theo quy trình |

Đây là mức tham khảo; tổ chức phải dùng tiêu chí phân loại và SLA đã phê duyệt. Một failure nhỏ về phạm vi có thể trở nên nghiêm trọng nếu kiểm soát đó là lớp bảo vệ duy nhất cho tài sản trọng yếu. Ngược lại, số lượng lỗi lớn không nhất thiết đồng nghĩa rủi ro cao nếu chúng không ảnh hưởng đến mục tiêu kiểm soát, nhưng cần phân tích nguyên nhân chung.

## 6. Phản ứng tức thời khi phát hiện kiểm soát thất bại

Mục tiêu ban đầu là hạn chế phơi nhiễm, bảo vệ con người và tài sản, duy trì hoạt động thiết yếu và ngăn failure tiếp tục lan rộng. Cần tránh thay đổi vội vàng làm mất bằng chứng hoặc gây gián đoạn lớn hơn.

Các bước phản ứng tức thời:

1. **Xác nhận tín hiệu:** kiểm tra cảnh báo, kết quả kiểm tra hoặc báo cáo; phân biệt lỗi dữ liệu với failure thực tế.
2. **Xác định kiểm soát và phạm vi:** kiểm soát nào thất bại, tài sản, môi trường, người dùng và khoảng thời gian nào bị ảnh hưởng?
3. **Bảo toàn bằng chứng:** lưu log, cấu hình, ticket, kết quả kiểm tra và timeline theo quy trình.
4. **Đánh giá nguy cơ tức thời:** có dấu hiệu xâm nhập, lộ dữ liệu, thay đổi trái phép hoặc gián đoạn không?
5. **Kích hoạt quy trình liên quan:** nếu có khả năng xảy ra sự cố, vi phạm hoặc nghĩa vụ thông báo, chuyển sang incident response và thông báo pháp chế/tuân thủ theo quy định.
6. **Áp dụng biện pháp tạm thời:** giới hạn quyền, cô lập thành phần, tăng giám sát, chuyển sang quy trình dự phòng hoặc dừng hoạt động có rủi ro khi cần thiết.
7. **Thông báo đúng người:** báo cho control owner, risk owner, quản lý dịch vụ và cấp chuyển cấp theo mức nghiêm trọng.
8. **Ghi nhận và giao trách nhiệm:** tạo hồ sơ failure, chỉ định người điều phối và đặt mốc cập nhật tiếp theo.

Biện pháp tạm thời phải có phạm vi, owner và điều kiện kết thúc. Không nên tạo một thay đổi khẩn cấp không được ghi nhận hoặc để quyền truy cập tạm thời tồn tại sau khi tình huống kết thúc.

## 7. Đánh giá ảnh hưởng đến rủi ro

Sau khi khống chế tình trạng tức thời, tổ chức cần xác định failure đã làm thay đổi rủi ro như thế nào. Cần xem xét cả khả năng xảy ra và tác động, không chỉ đếm số kiểm soát lỗi.

### Xác định thời gian và phạm vi phơi nhiễm

- Failure bắt đầu từ thời điểm nào và được phát hiện khi nào?
- Có tài sản, dữ liệu, tài khoản, giao dịch hoặc đơn vị nào bị ảnh hưởng?
- Có bản ghi hoặc nguồn nhật ký nào bị thiếu trong khoảng thời gian đó?
- Có sự kiện hoặc hành vi bất thường nào xảy ra trong thời gian kiểm soát không hoạt động?
- Failure có ảnh hưởng đến kiểm soát phụ thuộc hoặc kiểm soát khác không?

### Đánh giá likelihood và impact

Nếu kiểm soát phòng ngừa thất bại, likelihood của kịch bản có thể tăng. Nếu kiểm soát phát hiện thất bại, thời gian phát hiện có thể kéo dài và impact có thể tăng. Nếu kiểm soát phục hồi thất bại, thời gian gián đoạn hoặc mức mất dữ liệu có thể vượt mục tiêu.

| Loại kiểm soát thất bại | Ảnh hưởng rủi ro có thể xảy ra |
|---|---|
| Phòng ngừa | Tăng khả năng sự kiện xảy ra hoặc mở rộng bề mặt tấn công |
| Phát hiện | Tăng thời gian phát hiện, làm sự kiện kéo dài hoặc khó điều tra |
| Ứng phó/khắc phục | Tăng thời gian kiểm soát sự cố và phạm vi thiệt hại |
| Phục hồi | Tăng thời gian gián đoạn, mất dữ liệu hoặc không đạt RTO/RPO |
| Quản trị | Làm sai lệch trách nhiệm, quyết định, giám sát và khả năng chứng minh kiểm soát |

### Cập nhật residual risk

Residual risk phải phản ánh trạng thái kiểm soát thực tế tại thời điểm đánh giá. Nếu kiểm soát trọng yếu không hoạt động, không được tiếp tục dùng mức residual risk cũ mà không xem xét lại. Cần ghi rõ:

- Residual risk trước khi failure được phát hiện.
- Mức rủi ro trong thời gian kiểm soát thất bại.
- Mức rủi ro sau khi áp dụng biện pháp tạm thời.
- Mức rủi ro sau khi khắc phục và xác minh hiệu lực.

Các mốc này giúp phân biệt rủi ro đã phơi nhiễm trong quá khứ với trạng thái hiện tại và mục tiêu sau khắc phục.

## 8. Phân tích nguyên nhân gốc

Khắc phục triệu chứng có thể khôi phục hoạt động tạm thời nhưng không ngăn failure tái diễn. Tổ chức cần phân tích nguyên nhân gốc (root cause) ở mức phù hợp với tác động và tính lặp lại.

### Các nhóm nguyên nhân thường gặp

| Nhóm nguyên nhân | Câu hỏi cần xem xét | Ví dụ |
|---|---|---|
| Thiết kế | Kiểm soát có xử lý đúng kịch bản và phạm vi không? | Chính sách không bao gồm tài khoản dịch vụ |
| Quy trình | Quy trình có rõ, khả thi và được tích hợp với hoạt động khác không? | HR không gửi thông báo nghỉ việc đến IAM |
| Con người/năng lực | Người thực hiện có đủ kỹ năng, thời gian và hướng dẫn không? | Nhân viên không biết xử lý cảnh báo theo mức độ |
| Công nghệ/cấu hình | Công cụ, cấu hình hoặc tích hợp có lỗi không? | Agent giám sát bị mất kết nối sau nâng cấp |
| Dữ liệu | Dữ liệu đầu vào có đầy đủ, đúng và kịp thời không? | Danh sách tài khoản không cập nhật nhà thầu |
| Quản trị | Owner, thẩm quyền và cơ chế giám sát có rõ không? | Không ai chịu trách nhiệm kiểm tra ngoại lệ quá hạn |
| Nhà cung cấp | Có phụ thuộc, SLA hoặc thay đổi bên ngoài nào gây lỗi không? | Nhà cung cấp ngừng hỗ trợ phiên bản cũ |
| Văn hóa/động lực | Có áp lực hoặc khuyến khích khiến kiểm soát bị bỏ qua không? | Nhóm vận hành thường xuyên bỏ qua phê duyệt để đạt tiến độ |

### Kỹ thuật phân tích

- **5 Whys:** hỏi “vì sao” nhiều lần để lần từ triệu chứng đến nguyên nhân có thể kiểm soát.
- **Fishbone/Ishikawa:** nhóm nguyên nhân theo con người, quy trình, công nghệ, dữ liệu, quản trị và môi trường.
- **Timeline analysis:** dựng lại chuỗi sự kiện, thay đổi, cảnh báo và quyết định theo thời gian.
- **Fault tree hoặc dependency analysis:** phân tích các điều kiện kết hợp làm kiểm soát thất bại.
- **So sánh thiết kế với vận hành:** xác định khoảng cách giữa quy trình trên tài liệu và cách thực hiện thực tế.

Không nên dừng ở kết luận “lỗi con người” nếu nguyên nhân sâu hơn là giao diện khó dùng, thiếu phân tách nhiệm vụ, quy trình không khả thi hoặc áp lực vận hành. Phân tích cần tập trung vào điều kiện hệ thống có thể thay đổi, không chỉ tìm người để quy trách nhiệm.

## 9. Lựa chọn biện pháp khắc phục và kiểm soát bù đắp

Biện pháp cần xử lý nguyên nhân gốc và khôi phục mục tiêu kiểm soát. Trong khi giải pháp dài hạn chưa hoàn thành, tổ chức có thể áp dụng kiểm soát bù đắp để giảm phơi nhiễm.

### Khắc phục trực tiếp

- Sửa cấu hình, mã nguồn, quy tắc hoặc tích hợp gây failure.
- Khôi phục nguồn dữ liệu, kết nối, lịch chạy hoặc quyền cần thiết.
- Sửa quy trình, biểu mẫu, phân công và điểm kiểm tra.
- Bổ sung phạm vi còn thiếu vào danh mục tài sản, người dùng hoặc nhà cung cấp.

### Xử lý nguyên nhân gốc

- Thiết kế lại kiểm soát để bao phủ kịch bản và đối tượng thực tế.
- Tích hợp quy trình giữa các hệ thống nguồn để tránh bỏ sót dữ liệu.
- Làm rõ owner, người thực hiện, người rà soát và thẩm quyền phê duyệt.
- Tự động hóa hoạt động lặp lại nếu phù hợp, kèm giám sát lỗi tự động hóa.
- Đào tạo, cập nhật hướng dẫn và điều chỉnh nguồn lực.
- Thay thế công nghệ hoặc nhà cung cấp không còn đáp ứng yêu cầu.

### Kiểm soát bù đắp

Kiểm soát bù đắp được dùng khi kiểm soát chính chưa thể khôi phục ngay. Ví dụ, nếu hệ thống giám sát chưa thu thập được log từ một máy chủ, tổ chức có thể triển khai thu thập log thay thế, kiểm tra thủ công theo lịch ngắn hơn và giới hạn truy cập quản trị trong thời gian khắc phục.

Kiểm soát bù đắp cần:

- Xử lý đúng nguyên nhân hoặc giảm likelihood/impact của kịch bản.
- Bao phủ rõ tài sản, người dùng và khoảng thời gian.
- Có owner, tần suất và tiêu chí hiệu lực.
- Có bằng chứng cho thấy hoạt động thực tế.
- Có ngày hết hạn hoặc điều kiện kết thúc.
- Được rà soát khi bối cảnh hoặc mức rủi ro thay đổi.

Không nên coi biện pháp bù đắp là giải pháp lâu dài nếu nó phụ thuộc vào thao tác thủ công không bền vững hoặc không thể duy trì.

## 10. Kế hoạch hành động khắc phục (CAPA)

Corrective and Preventive Action (CAPA) là cách tổ chức quản lý hành động khắc phục và phòng ngừa để xử lý failure, nguyên nhân và nguy cơ tái diễn. Một kế hoạch tốt chuyển phát hiện thành đầu việc có thể theo dõi và xác minh.

| Trường | Nội dung |
|---|---|
| Failure ID | Mã định danh của control failure |
| Related risk/control ID | Liên kết đến rủi ro và kiểm soát liên quan |
| Finding/description | Mô tả failure và bằng chứng phát hiện |
| Root cause | Nguyên nhân gốc đã xác định hoặc đang điều tra |
| Immediate containment | Biện pháp khống chế tức thời |
| Corrective action | Hành động sửa lỗi hoặc khôi phục kiểm soát |
| Preventive action | Hành động ngăn tái diễn hoặc mở rộng phạm vi |
| Owner | Người chịu trách nhiệm thực hiện |
| Due date/milestone | Hạn và mốc hoàn thành |
| Priority | Mức ưu tiên dựa trên rủi ro |
| Success criteria | Tiêu chí đo được để xác minh kết quả |
| Evidence | Bằng chứng triển khai và kiểm tra |
| Verification owner | Người độc lập hoặc phù hợp để xác minh |
| Status | Open, In progress, Blocked, Pending verification, Closed |

Mỗi hành động cần mô tả đầu ra có thể kiểm tra. “Cải thiện giám sát” quá chung; có thể chuyển thành “khôi phục log của toàn bộ máy chủ thuộc phạm vi, cảnh báo khi agent mất kết nối trong 5 phút và kiểm tra mẫu trong 10 ngày vận hành”. Ngưỡng và thời hạn cụ thể phải dựa trên yêu cầu dịch vụ và tiêu chí nội bộ.

## 11. Quy trình xử lý control failure

Một quy trình thực tế có thể triển khai theo chín bước:

### Bước 1: Ghi nhận và xác nhận failure

Tạo hồ sơ với mã, thời điểm, nguồn phát hiện, kiểm soát liên quan, mô tả, bằng chứng và người phát hiện. Xác minh tín hiệu để loại trừ lỗi giám sát hoặc dữ liệu không chính xác.

### Bước 2: Phân loại mức độ và kích hoạt phản ứng

Đánh giá mức nghiêm trọng, phạm vi, thời gian và khả năng có sự cố. Chuyển cấp theo tiêu chí; nếu có dấu hiệu security incident, kích hoạt quy trình ứng phó sự cố.

### Bước 3: Khống chế và áp dụng biện pháp tạm thời

Giới hạn phơi nhiễm, bảo toàn bằng chứng và duy trì dịch vụ thiết yếu. Ghi rõ owner, thời hạn và điều kiện gỡ biện pháp tạm thời.

### Bước 4: Đánh giá ảnh hưởng đến rủi ro

Xác định tài sản, dữ liệu, đơn vị và khoảng thời gian bị ảnh hưởng. Đánh giá lại likelihood, impact và residual risk; xác định ngoại lệ hoặc nghĩa vụ cần xem xét.

### Bước 5: Phân tích nguyên nhân gốc

Điều tra thiết kế, triển khai, vận hành, con người, dữ liệu, công nghệ và phụ thuộc. Xác định nguyên nhân có thể khắc phục và phạm vi rộng hơn có nguy cơ tương tự.

### Bước 6: Lập kế hoạch CAPA

Chọn hành động khắc phục, phòng ngừa và kiểm soát bù đắp. Giao owner, thời hạn, nguồn lực, tiêu chí thành công và người xác minh.

### Bước 7: Triển khai và theo dõi

Thực hiện hành động, cập nhật tiến độ, quản lý thay đổi và theo dõi chỉ báo. Nếu kế hoạch trễ hoặc rủi ro tăng, chuyển cấp và đánh giá lại phương án.

### Bước 8: Kiểm tra hiệu lực

Xác minh kiểm soát đã khôi phục đúng thiết kế, bao phủ đủ phạm vi và vận hành ổn định trong khoảng thời gian phù hợp. Kiểm tra cả failure gốc lẫn nguyên nhân tái diễn.

### Bước 9: Đóng, cập nhật hồ sơ và rút kinh nghiệm

Chỉ đóng khi tiêu chí được đáp ứng, bằng chứng được lưu và người xác minh chấp thuận. Cập nhật risk register, control inventory, KRI, quy trình và bài học liên quan.

```mermaid
flowchart TD
    A[Phát hiện và ghi nhận failure] --> B[Xác minh và phân loại mức độ]
    B --> C{Có dấu hiệu sự cố an toàn thông tin?}
    C -- Có --> D[Kích hoạt incident response]
    C -- Không --> E[Khống chế và bảo toàn bằng chứng]
    D --> E
    E --> F[Đánh giá phạm vi và residual risk]
    F --> G[Phân tích nguyên nhân gốc]
    G --> H[Lập CAPA và kiểm soát bù đắp]
    H --> I[Triển khai và theo dõi]
    I --> J[Kiểm tra hiệu lực]
    J --> K{Đạt tiêu chí?}
    K -- Không --> G
    K -- Có --> L[Đóng failure và cập nhật hồ sơ]
```

## 12. Xác minh hiệu lực sau khắc phục

Khắc phục chỉ được coi là hoàn tất khi tổ chức có bằng chứng cho thấy kiểm soát đạt mục tiêu. Cần phân biệt ba mức:

- **Sửa xong (implemented):** thay đổi đã được thực hiện, ví dụ cấu hình đã được cập nhật.
- **Đã kiểm tra (tested):** kiểm soát đã vượt qua một phép kiểm tra phù hợp.
- **Có hiệu lực ổn định (effective):** kiểm soát hoạt động đúng trong phạm vi và khoảng thời gian đủ để tin cậy.

### Tiêu chí xác minh

| Chiều xác minh | Câu hỏi | Ví dụ bằng chứng |
|---|---|---|
| Thiết kế | Kiểm soát mới có xử lý đúng nguyên nhân và mục tiêu không? | Tài liệu thiết kế, tiêu chí kiểm soát và review kỹ thuật |
| Phạm vi | Tất cả tài sản, người dùng và môi trường cần thiết đã được bao phủ chưa? | Danh sách đối chiếu và báo cáo coverage |
| Cấu hình | Cấu hình thực tế có đúng chuẩn không? | Export cấu hình, kiểm tra độc lập và ảnh chụp có kiểm soát |
| Vận hành | Kiểm soát có chạy đúng tần suất và quy trình không? | Log, lịch chạy, ticket và hồ sơ rà soát |
| Phát hiện | Sai lệch có được phát hiện và chuyển đến đúng người không? | Kết quả thử cảnh báo và thời gian xử lý |
| Khả năng phục hồi | Kiểm soát phục hồi có đáp ứng mục tiêu không? | Kết quả restore test, RTO/RPO và đối soát dữ liệu |
| Bền vững | Kiểm soát có duy trì qua chu kỳ vận hành hoặc thay đổi không? | Kết quả kiểm tra lặp lại và trend theo thời gian |

Người xác minh nên đủ độc lập với người trực tiếp thực hiện hành động, đặc biệt với failure nghiêm trọng hoặc kiểm soát trọng yếu. Nếu tổ chức nhỏ không thể tách hoàn toàn, cần có rà soát bù đắp và ghi rõ giới hạn.

### Không đóng chỉ vì đã hoàn thành ticket

Ticket có thể được đóng khi công việc kỹ thuật kết thúc, nhưng failure chỉ nên đóng khi tiêu chí hiệu lực đạt. Nếu cần thời gian quan sát, có thể chuyển sang trạng thái “Pending verification” hoặc “Monitoring” với ngày đánh giá lại.

## 13. Chuyển cấp và truyền thông

Control failure cần được báo cáo cho đúng đối tượng theo mức độ và tác động. Việc chuyển cấp cần rõ thời hạn, kênh và nội dung tối thiểu.

Các tình huống thường cần chuyển cấp:

- Kiểm soát trọng yếu thất bại hoặc rủi ro vượt khẩu vị.
- Có dấu hiệu sự cố, xâm nhập, lộ dữ liệu hoặc gián đoạn dịch vụ.
- Failure ảnh hưởng nhiều BU hoặc dịch vụ thiết yếu.
- Có nghĩa vụ thông báo theo pháp luật, quy định hoặc hợp đồng.
- Biện pháp tạm thời không đủ hoặc không thể duy trì.
- Hành động khắc phục quá hạn nhiều lần hoặc owner không có nguồn lực.
- Failure tái diễn hoặc có nguyên nhân mang tính hệ thống.

Thông tin chuyển cấp nên nêu:

- Control ID và Failure ID.
- Mô tả failure, thời điểm và phạm vi ảnh hưởng.
- Mức độ nghiêm trọng và residual risk hiện tại.
- Sự cố hoặc nghĩa vụ liên quan đã được kích hoạt hay chưa.
- Biện pháp khống chế và kiểm soát bù đắp.
- Nguyên nhân đã biết và thông tin còn thiếu.
- Owner, hành động, thời hạn và quyết định cần hỗ trợ.

Không nên gửi rộng rãi chi tiết lỗ hổng, cấu hình hoặc dữ liệu nhạy cảm. Chỉ chia sẻ thông tin cần thiết qua kênh được phê duyệt.

## 14. Quản lý failure tái diễn và phạm vi ảnh hưởng rộng

Một failure lặp lại có thể cho thấy hành động trước chỉ sửa triệu chứng hoặc chưa xử lý nguyên nhân hệ thống. Khi failure tái diễn, cần xem xét:

- Có cùng nguyên nhân gốc ở nhiều lần không?
- Kiểm soát có được triển khai ở tất cả BU hoặc hệ thống tương tự không?
- Tiêu chí xác minh trước đây có đủ mạnh không?
- Có thay đổi nào làm vô hiệu biện pháp đã khắc phục không?
- Owner, nguồn lực hoặc cơ chế giám sát có thiếu hụt kéo dài không?
- Có cần đánh giá lại thiết kế kiểm soát hoặc mô hình vận hành không?

Nếu một failure ảnh hưởng nhiều hệ thống, tổ chức nên thực hiện rà soát ngang (horizontal review) trên các tài sản có cùng công nghệ, quy trình hoặc owner. Không nên chỉ sửa đúng một máy chủ hoặc một tài khoản nếu nguyên nhân có thể tồn tại ở toàn bộ nhóm tài sản.

## 15. Chỉ số theo dõi control failure

Các chỉ số giúp đánh giá mức độ và chất lượng xử lý. Mỗi chỉ số cần có định nghĩa, nguồn dữ liệu, tần suất, owner và ngưỡng chuyển cấp.

| Chỉ số | Cách đo | Ý nghĩa |
|---|---|---|
| Số failure đang mở | Đếm hồ sơ chưa đóng theo mức nghiêm trọng | Quy mô vấn đề tồn đọng |
| Failure nghiêm trọng | Số failure ở mức cao/khẩn cấp | Theo dõi sự suy giảm kiểm soát trọng yếu |
| Mean time to detect (MTTD) | Thời gian trung bình từ khi failure bắt đầu đến khi phát hiện, nếu xác định được | Khả năng phát hiện sớm |
| Mean time to remediate (MTTR) | Thời gian từ ghi nhận đến khắc phục theo định nghĩa nội bộ | Tốc độ xử lý |
| Tỷ lệ quá hạn | Failure/action quá hạn chia cho tổng failure/action đang mở | Kỷ luật thực hiện CAPA |
| Tỷ lệ tái diễn | Failure lặp lại trên tổng failure trong kỳ hoặc theo nhóm kiểm soát | Hiệu quả xử lý nguyên nhân gốc |
| Tỷ lệ xác minh đạt | Hành động vượt kiểm tra hiệu lực trên số hành động được xác minh | Chất lượng khắc phục |
| Tỷ lệ coverage failure | Số đối tượng bị ảnh hưởng / tổng đối tượng thuộc phạm vi kiểm soát | Mức độ lan rộng |
| Thời gian kiểm soát không hoạt động | Tổng thời gian kiểm soát trọng yếu ở trạng thái degraded/failed | Thời gian phơi nhiễm |
| Failure theo control family | Phân nhóm theo IAM, logging, backup, change management, vendor... | Nhận diện khu vực có vấn đề hệ thống |

MTTD và MTTR cần định nghĩa mốc bắt đầu/kết thúc nhất quán. Nếu thời điểm failure bắt đầu không xác định được, phải ghi cách ước tính hoặc loại khỏi thống kê có giải thích; không nên tạo độ chính xác giả.

Không nên dùng số failure thấp làm bằng chứng duy nhất rằng kiểm soát tốt. Số failure tăng có thể do giám sát và phát hiện tốt hơn; số failure giảm có thể do thiếu kiểm tra. Cần đọc chỉ số cùng phạm vi kiểm thử, nguồn phát hiện và xu hướng sự cố.

## 16. Hồ sơ và bằng chứng cần lưu

Một hồ sơ control failure cần đủ để người khác hiểu sự kiện, đánh giá ảnh hưởng, quyết định xử lý và xác minh kết quả.

Các thông tin nên lưu:

- Failure ID, Control ID và Risk ID liên quan.
- Tên kiểm soát, mục tiêu, owner và phạm vi thiết kế.
- Nguồn phát hiện, thời điểm, mô tả và mức nghiêm trọng.
- Tài sản, dữ liệu, đơn vị, người dùng và khoảng thời gian bị ảnh hưởng.
- Log, cấu hình, kết quả kiểm tra, ticket và bằng chứng gốc.
- Đánh giá ảnh hưởng và thay đổi residual risk.
- Biện pháp khống chế, kiểm soát bù đắp và người chịu trách nhiệm.
- Phân tích nguyên nhân gốc và các giả định/giới hạn.
- CAPA, owner, thời hạn, trạng thái và nguồn lực.
- Kết quả xác minh hiệu lực và người xác minh.
- Quyết định chuyển cấp, chấp nhận rủi ro, gia hạn hoặc đóng.
- Lịch sử cập nhật, thời điểm và người thay đổi.

Bằng chứng cần được bảo vệ khỏi sửa đổi trái phép, truy cập không phù hợp hoặc mất mát. Nếu failure có thể liên quan đến sự cố hoặc điều tra, tuân thủ quy tắc bảo toàn chứng cứ, chuỗi quản lý bằng chứng và thời hạn lưu áp dụng.

## 17. Ví dụ thực tế: kiểm soát sao lưu không khôi phục được dữ liệu

Một tổ chức có chính sách sao lưu cơ sở dữ liệu khách hàng hằng ngày. Dashboard cho thấy tác vụ sao lưu thành công, nhưng trong một bài kiểm thử phục hồi, nhóm vận hành phát hiện bản sao lưu không thể giải mã vì khóa mã hóa đã được luân chuyển mà quy trình lưu trữ khóa không được cập nhật.

### Ghi nhận failure

| Trường | Nội dung minh họa |
|---|---|
| Failure ID | CF-2026-021 |
| Control ID | BCP-BACKUP-03 |
| Control objective | Khôi phục dữ liệu khách hàng trong mục tiêu RTO/RPO đã phê duyệt |
| Failure type | Operating/recovery failure và phụ thuộc khóa mã hóa |
| Detection source | Kiểm thử khôi phục định kỳ |
| Scope | Cơ sở dữ liệu khách hàng và các bản sao lưu liên quan |
| Severity | Cao; có thể nâng lên nghiêm trọng nếu dịch vụ trọng yếu không có bản khôi phục khác |
| Evidence | Log backup, lịch sử luân chuyển khóa, kết quả restore test |

### Phản ứng và đánh giá

Nhóm xác nhận dữ liệu sao lưu chưa thể khôi phục bằng quy trình hiện tại, kiểm tra xem có bản sao độc lập hoặc bản sao còn khóa hợp lệ không, đồng thời tạm dừng việc xóa bản sao cũ theo chính sách bảo toàn. Risk owner đánh giá lại khả năng phục hồi và tác động nếu xảy ra mất dữ liệu hoặc ransomware. Nếu có dấu hiệu sự cố thực tế, quy trình incident response được kích hoạt.

### Nguyên nhân gốc

Phân tích cho thấy quy trình luân chuyển khóa được quản lý bởi một nhóm khác với nhóm sao lưu; không có kiểm tra xác nhận khả năng giải mã sau mỗi lần đổi khóa. Dashboard chỉ kiểm tra tác vụ ghi dữ liệu, không kiểm tra khả năng khôi phục end-to-end.

### CAPA và xác minh

| Hành động | Owner | Tiêu chí hoàn thành |
|---|---|---|
| Khôi phục khả năng truy cập khóa cho bản sao lưu trong phạm vi được phép | Quản lý khóa | Kiểm tra giải mã thành công, lưu bằng chứng và kiểm soát quyền |
| Bổ sung kiểm thử restore end-to-end sau luân chuyển khóa | Chủ sở hữu backup | Kết quả kiểm thử đạt RTO/RPO và đối soát tính toàn vẹn |
| Tích hợp quy trình backup với quản lý vòng đời khóa | Backup owner và KMS owner | Có trigger, owner, cảnh báo và quy trình xử lý lỗi |
| Kiểm tra các hệ thống khác dùng cùng cơ chế | Risk/GRC và vận hành | Hoàn thành rà soát ngang, ghi nhận các khoảng trống tương tự |

Failure chỉ được đóng khi kiểm soát khôi phục hoạt động, phạm vi được xác minh, bài kiểm thử đạt tiêu chí và quy trình mới được đưa vào vận hành. Việc sửa một khóa hoặc một tác vụ không đủ nếu thiết kế kiểm soát vẫn không kiểm tra được khả năng khôi phục thực tế.

## 18. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm trong xử lý control failure |
|---|---|
| Control owner | Xác nhận mục tiêu kiểm soát, đánh giá failure, triển khai khắc phục và cung cấp bằng chứng |
| Risk owner | Đánh giá ảnh hưởng đến rủi ro, quyết định xử lý trong thẩm quyền và theo dõi residual risk |
| Asset/service owner | Xác định phạm vi tài sản, tác động nghiệp vụ và yêu cầu duy trì dịch vụ |
| Information Security | Tư vấn rủi ro an ninh, kiểm soát kỹ thuật, điều tra và biện pháp bù đắp |
| IT/Operations | Khống chế, khôi phục dịch vụ, sửa cấu hình và vận hành kiểm soát |
| Incident response/SOC | Xác định dấu hiệu sự cố, bảo toàn bằng chứng và phối hợp ứng phó |
| Risk/GRC | Duy trì phương pháp, theo dõi failure, chuyển cấp và liên kết với risk register |
| Compliance/Legal | Đánh giá nghĩa vụ pháp lý, hợp đồng và yêu cầu thông báo |
| Internal Audit | Đánh giá độc lập thiết kế và vận hành của kiểm soát, cũng như tính hiệu lực của khắc phục |
| Management/risk committee | Giải quyết failure trọng yếu, phê duyệt nguồn lực và quyết định vượt thẩm quyền |

Control owner chịu trách nhiệm về kiểm soát; risk owner chịu trách nhiệm quản lý rủi ro. Hai vai trò có thể khác nhau. Người trực tiếp sửa lỗi không nhất thiết là người có thẩm quyền chấp nhận residual risk. Kiểm toán nội bộ duy trì tính độc lập và không nên vận hành CAPA mà sau đó phải tự kiểm toán.

## 19. Những sai lệch thường gặp

- **Chỉ sửa triệu chứng:** khởi động lại agent hoặc sửa một tài khoản nhưng không xử lý nguyên nhân khiến lỗi tái diễn.
- **Không đánh giá lại residual risk:** giữ nguyên rating dù kiểm soát trọng yếu đã ngừng hoạt động.
- **Không xác định phạm vi phơi nhiễm:** không biết failure bắt đầu khi nào hoặc tài sản nào bị ảnh hưởng.
- **Bỏ qua khả năng có sự cố:** xem failure như lỗi vận hành đơn giản dù có dấu hiệu xâm nhập hoặc mất dữ liệu.
- **Coi kiểm soát bù đắp là tương đương:** chấp nhận biện pháp tạm thời mà không đánh giá phạm vi và hiệu lực.
- **Đóng theo trạng thái ticket:** coi công việc đã làm là bằng chứng kiểm soát hoạt động ổn định.
- **Thiếu owner và thời hạn:** hành động tồn đọng mà không ai chịu trách nhiệm.
- **Không chuyển cấp:** failure nghiêm trọng không được báo cho cấp có thẩm quyền.
- **Không rà soát ngang:** sửa một hệ thống nhưng bỏ qua các hệ thống có cùng thiết kế hoặc phụ thuộc.
- **Quy trách nhiệm cá nhân quá sớm:** bỏ qua nguyên nhân từ quy trình, thiết kế, nguồn lực hoặc quản trị.
- **Không cập nhật risk register:** hồ sơ rủi ro vẫn phản ánh trạng thái trước failure.
- **Không bảo toàn bằng chứng:** log hoặc cấu hình bị ghi đè trước khi điều tra hoàn tất.

## 20. Liên hệ với các khung và tiêu chuẩn

Các khung và tiêu chuẩn cung cấp nguyên tắc về kiểm soát, đánh giá rủi ro, xử lý sai lệch và cải tiến:

- **ISO/IEC 27001** yêu cầu tổ chức vận hành, giám sát và đánh giá hệ thống quản lý an toàn thông tin, xử lý sự không phù hợp và thực hiện hành động khắc phục. Hồ sơ control failure có thể là đầu vào cho đánh giá hiệu lực và cải tiến.
- **ISO/IEC 27002** cung cấp hướng dẫn về các biện pháp kiểm soát an toàn thông tin. Khi kiểm soát không đạt mục tiêu, tổ chức cần xem xét thiết kế, triển khai và cách vận hành của biện pháp liên quan.
- **ISO/IEC 27005** hỗ trợ đánh giá, xử lý và theo dõi rủi ro; control failure là thông tin có thể làm thay đổi phân tích likelihood, impact và residual risk.
- **NIST SP 800-53** cung cấp tập kiểm soát và hướng dẫn đánh giá kiểm soát; các kết quả kiểm tra có thể giúp xác định thiếu hụt trong thiết kế hoặc vận hành.
- **NIST SP 800-53A** cung cấp hướng dẫn đánh giá kiểm soát thông qua kiểm tra, phỏng vấn và xem xét bằng chứng; cách tiếp cận này hữu ích khi xác minh hiệu lực sau khắc phục.
- **NIST Cybersecurity Framework 2.0** hỗ trợ quản trị, bảo vệ, phát hiện, ứng phó và phục hồi; việc xử lý failure cần liên kết với các hoạt động này và mục tiêu quản trị của tổ chức.
- **COBIT** hỗ trợ xác định trách nhiệm, giám sát hiệu quả và cải tiến quy trình quản lý công nghệ thông tin.

Các khung tham chiếu không thay thế quy trình nội bộ, tiêu chí severity, SLA hoặc ma trận thẩm quyền. Tổ chức cần xác định rõ cách ghi nhận, chuyển cấp, đánh giá lại rủi ro và xác minh hiệu lực phù hợp với môi trường của mình.

## Kết luận

Control failure cho thấy một kiểm soát không đạt mục tiêu do thiết kế, triển khai, vận hành, phát hiện, phục hồi hoặc phụ thuộc bị lỗi. Xử lý hiệu quả cần xác nhận failure, phân loại mức độ, khống chế phơi nhiễm, bảo toàn bằng chứng, đánh giá lại residual risk, tìm nguyên nhân gốc và triển khai CAPA có owner, thời hạn cùng tiêu chí xác minh.

Tổ chức chỉ nên đóng failure khi kiểm soát được khôi phục đúng phạm vi, vận hành có hiệu lực và có bằng chứng phù hợp. Nếu có dấu hiệu sự cố hoặc nghĩa vụ bị ảnh hưởng, cần kích hoạt quy trình liên quan và chuyển cấp theo thẩm quyền. Việc cập nhật risk register, theo dõi failure tái diễn và rà soát các hệ thống tương tự giúp giảm khả năng cùng một nguyên nhân tiếp tục làm suy yếu môi trường kiểm soát an toàn thông tin.
