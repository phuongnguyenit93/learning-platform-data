# Vendor incident notification

## Mục tiêu bài học

Sau bài học, người học có thể:

- Giải thích vai trò của thông báo sự cố từ nhà cung cấp trong quản trị rủi ro bên thứ ba.
- Phân biệt sự kiện an toàn thông tin, sự cố đã xác nhận và nghi ngờ sự cố cần thông báo.
- Xác định các điều khoản thông báo cần có trong hợp đồng và quy trình phối hợp.
- Thiết kế thời hạn, kênh, người nhận, nội dung thông báo và cơ chế cập nhật phù hợp với mức độ rủi ro.
- Đánh giá thông báo ban đầu, yêu cầu thông tin bổ sung và phối hợp xử lý sự cố với nhà cung cấp.
- Lưu bằng chứng, theo dõi hành động sau sự cố và cải thiện yêu cầu thông báo trong vòng đời nhà cung cấp.

## 1. Vendor incident notification là gì?

**Vendor incident notification là nghĩa vụ và quy trình để nhà cung cấp thông báo kịp thời cho tổ chức khi xảy ra hoặc có căn cứ nghi ngờ một sự kiện/sự cố có thể ảnh hưởng đến dịch vụ, dữ liệu, hệ thống, hoạt động hoặc nghĩa vụ của tổ chức.** Thông báo giúp tổ chức biết sự việc đang diễn ra, đánh giá tác động, kích hoạt quy trình ứng phó, thực hiện nghĩa vụ liên quan và phối hợp với nhà cung cấp để hạn chế thiệt hại.

Trong quản trị rủi ro an toàn thông tin, tổ chức có thể phụ thuộc vào nhà cung cấp đám mây, đơn vị xử lý dữ liệu, nền tảng thanh toán, dịch vụ định danh, trung tâm dữ liệu, nhà thầu phát triển phần mềm hoặc đơn vị hỗ trợ vận hành. Sự cố tại một bên có thể ảnh hưởng đến tính bảo mật, tính toàn vẹn, tính sẵn sàng, khả năng phục hồi và niềm tin của khách hàng.

Ví dụ, nhà cung cấp dịch vụ lưu trữ phát hiện tài khoản hỗ trợ của họ có thể đã bị truy cập trái phép. Dù chưa xác định dữ liệu của tổ chức có bị xem hoặc tải xuống hay không, thông tin này vẫn có thể cần được thông báo theo điều khoản hợp đồng vì có khả năng ảnh hưởng đến dữ liệu và dịch vụ của tổ chức.

Thông báo sớm giúp tổ chức có thời gian xác định phạm vi và hành động. Nếu nhà cung cấp chỉ báo sau khi điều tra xong, tổ chức có thể bỏ lỡ thời hạn báo cáo, không kịp bảo vệ người dùng hoặc không thể hạn chế việc truy cập tiếp tục. Vì vậy, quy trình cần xác định rõ khi nào phải thông báo, thông báo cho ai, bằng cách nào và phải cung cấp thông tin gì.

## 2. Phân biệt sự kiện, sự cố và nghi ngờ sự cố

Các thuật ngữ này cần được định nghĩa trong hợp đồng hoặc quy trình để tránh tranh luận về việc có phải thông báo hay không.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Sự kiện an toàn thông tin (security event) | Quan sát hoặc dấu hiệu liên quan đến trạng thái bảo mật, có thể bình thường hoặc bất thường. | Nhiều lần đăng nhập thất bại, cảnh báo mã độc hoặc thay đổi cấu hình. |
| Sự cố an toàn thông tin (security incident) | Một hoặc nhiều sự kiện có ảnh hưởng thực tế hoặc đe dọa đáng kể đến bảo mật, toàn vẹn, sẵn sàng hay hoạt động. | Tài khoản bị chiếm quyền và dùng để truy cập dữ liệu trái phép. |
| Nghi ngờ sự cố (suspected incident) | Có dấu hiệu đáng tin cậy cho thấy sự cố có thể đã xảy ra nhưng chưa đủ thông tin xác nhận. | Nhà cung cấp phát hiện dữ liệu xác thực bị lộ nhưng chưa xác định có truy cập thành công hay không. |
| Sự cố ảnh hưởng đến dịch vụ (service incident) | Sự kiện làm suy giảm hoặc gián đoạn dịch vụ, có thể do bảo mật, lỗi kỹ thuật hoặc nguyên nhân vận hành. | Lỗi hạ tầng làm dịch vụ không thể truy cập trong thời gian đáng kể. |
| Vi phạm dữ liệu (data breach) | Sự cố dẫn đến mất, truy cập, tiết lộ, thay đổi hoặc xử lý dữ liệu trái phép theo định nghĩa áp dụng. | Hồ sơ khách hàng bị truy cập bởi người không có thẩm quyền. |

Một sự kiện không phải lúc nào cũng là sự cố cần thông báo. Tuy nhiên, nếu ngưỡng thông báo được đặt quá cao, nhà cung cấp có thể chờ đến khi xác nhận toàn bộ tác động rồi mới báo. Điều đó làm chậm phản ứng của tổ chức.

Hợp đồng nên quy định ngưỡng thông báo bao gồm cả sự cố đã xác nhận và nghi ngờ có căn cứ khi sự kiện có thể ảnh hưởng đến dữ liệu, hệ thống, dịch vụ hoặc nghĩa vụ của tổ chức. Không nên chỉ dùng một thuật ngữ chung mà không định nghĩa phạm vi.

## 3. Vì sao thông báo từ nhà cung cấp quan trọng?

Thông báo từ nhà cung cấp là một đầu vào quan trọng của quy trình ứng phó sự cố và quản trị rủi ro bên thứ ba. Nó hỗ trợ:

- **Phát hiện phụ thuộc bị ảnh hưởng:** xác định dịch vụ, dữ liệu, hệ thống tích hợp hoặc quy trình nghiệp vụ có liên quan.
- **Kích hoạt ứng phó:** đưa đúng nhóm an toàn thông tin, vận hành, pháp chế, quyền riêng tư, truyền thông và chủ sở hữu dịch vụ vào xử lý.
- **Đánh giá nghĩa vụ:** xác định liệu tổ chức có phải thông báo cho cơ quan quản lý, khách hàng, đối tác hoặc cá nhân bị ảnh hưởng hay không.
- **Hạn chế tác động:** thu hồi quyền, cô lập kết nối, chuyển đổi dịch vụ, bảo vệ dữ liệu hoặc triển khai phương án dự phòng.
- **Bảo toàn bằng chứng:** phối hợp lưu giữ nhật ký, dữ liệu điều tra và hồ sơ chuỗi bàn giao.
- **Quản lý quan hệ hợp đồng:** sử dụng quyền yêu cầu thông tin, hỗ trợ điều tra, khắc phục và kiểm tra theo điều khoản.
- **Cập nhật đánh giá rủi ro:** xem xét lại mức độ tin cậy, hiệu lực kiểm soát và mức rủi ro còn lại của nhà cung cấp.
- **Học hỏi và cải tiến:** xác định nguyên nhân, hành động phòng ngừa tái diễn và thay đổi yêu cầu giám sát.

Nếu không có quy trình thông báo rõ, tổ chức có thể biết sự cố qua báo chí, khách hàng hoặc kênh không chính thức trước khi nhận được thông tin từ nhà cung cấp. Khi đó, thông tin có thể thiếu, chậm hoặc không đủ để đưa ra quyết định.

## 4. Xác định sự cố nào phải thông báo

Không phải mọi lỗi vận hành nhỏ đều cần thông báo như một sự cố an toàn thông tin nghiêm trọng. Ngưỡng thông báo cần dựa trên mức độ liên quan đến tổ chức và dịch vụ, thay vì chỉ dựa vào phân loại nội bộ của nhà cung cấp.

Các nhóm tình huống thường cần được xem xét gồm:

### Ảnh hưởng đến dữ liệu

- Truy cập, tiết lộ, sửa đổi, mất hoặc xóa dữ liệu trái phép.
- Mất thiết bị hoặc phương tiện lưu trữ có chứa dữ liệu của tổ chức.
- Mã hóa dữ liệu, phá hoại dữ liệu hoặc mất khả năng truy cập dữ liệu.
- Dữ liệu được gửi nhầm người nhận hoặc xử lý ngoài phạm vi được phép.
- Khóa mã hóa, thông tin xác thực hoặc bí mật có thể đã bị lộ.

### Ảnh hưởng đến dịch vụ và hệ thống

- Gián đoạn hoặc suy giảm đáng kể dịch vụ thuộc phạm vi hợp đồng.
- Xâm nhập vào môi trường cung cấp dịch vụ hoặc hệ thống quản trị.
- Mã độc, ransomware hoặc hoạt động trái phép ảnh hưởng đến nền tảng.
- Thay đổi cấu hình trái phép làm suy yếu bảo mật hoặc tính sẵn sàng.
- Mất bản sao lưu hoặc không thể khôi phục theo cam kết.

### Ảnh hưởng đến tài khoản và quyền truy cập

- Tài khoản đặc quyền hoặc tài khoản hỗ trợ bị xâm phạm.
- Nhân viên hoặc nhà thầu truy cập vượt quyền được giao.
- Quyền truy cập của người đã nghỉ việc không được thu hồi.
- Khóa, token hoặc thông tin xác thực dùng để kết nối với tổ chức bị lộ.

### Ảnh hưởng đến chuỗi cung ứng

- Sự cố tại nhà thầu phụ có thể lan đến dịch vụ của nhà cung cấp.
- Nhà thầu phụ làm mất dữ liệu hoặc gián đoạn một thành phần thiết yếu.
- Nhà cung cấp phát hiện lỗ hổng hoặc sự cố trong thành phần dùng chung có thể ảnh hưởng đến khách hàng.

### Ảnh hưởng đến nghĩa vụ hoặc cam kết

- Sự cố có thể làm phát sinh nghĩa vụ thông báo, điều tra hoặc bảo toàn bằng chứng.
- Nhà cung cấp phát hiện không thể đáp ứng yêu cầu bảo mật, lưu giữ hoặc phục hồi đã cam kết.
- Có dấu hiệu vi phạm điều khoản xử lý dữ liệu hoặc giới hạn sử dụng dữ liệu.

Danh sách trên là cơ sở thiết kế phạm vi, không phải kết luận pháp lý rằng mọi trường hợp đều là vi phạm dữ liệu. Tổ chức cần định nghĩa ngưỡng theo dịch vụ, hợp đồng và nghĩa vụ áp dụng.

## 5. Thiết kế điều khoản thông báo sự cố trong hợp đồng

Điều khoản hợp đồng là nền tảng để nhà cung cấp hiểu nghĩa vụ và tổ chức có quyền yêu cầu thông tin. Điều khoản nên cụ thể, có thể vận hành và nhất quán với quy trình ứng phó của hai bên.

### Phạm vi sự cố và ngưỡng thông báo

Nêu rõ sự kiện nào phải thông báo, gồm sự cố đã xác nhận và nghi ngờ có căn cứ. Xác định các đối tượng được bảo vệ: dữ liệu, hệ thống, dịch vụ, kết nối, tài khoản, môi trường hoặc thông tin của tổ chức và khách hàng.

Tránh điều khoản chỉ yêu cầu thông báo khi nhà cung cấp xác nhận “vi phạm nghiêm trọng” nếu không có định nghĩa. Ngưỡng quá hẹp có thể khiến thông tin quan trọng không được chuyển đến tổ chức kịp thời.

### Thời điểm bắt đầu tính thời hạn

Điều khoản cần quy định thời hạn tính từ sự kiện nào, chẳng hạn khi nhà cung cấp phát hiện, khi có nhận thức hợp lý về sự cố hoặc khi xác định sự cố có khả năng ảnh hưởng đến dịch vụ của tổ chức. Cần làm rõ cách áp dụng với nghi ngờ sự cố và thông tin phát hiện qua nhà thầu phụ.

Không nên để thời hạn phụ thuộc vào việc hoàn tất điều tra. Thông báo ban đầu có thể được gửi khi thông tin còn chưa đầy đủ, sau đó cập nhật theo các mốc đã thỏa thuận.

### Thời hạn thông báo

Thời hạn phải phù hợp với mức độ quan trọng của dịch vụ, loại dữ liệu, khả năng ảnh hưởng và nghĩa vụ của tổ chức. Có thể phân biệt thông báo ban đầu, cập nhật tình hình và báo cáo sau sự cố.

Ví dụ minh họa cho điều khoản hợp đồng: thông báo ban đầu trong vòng 24 giờ kể từ khi nhà cung cấp có nhận thức hợp lý về sự cố có khả năng ảnh hưởng đến dịch vụ; cập nhật khi có thông tin trọng yếu mới; báo cáo nguyên nhân và hành động sau khi điều tra hoàn tất. Đây chỉ là ví dụ thương lượng, không phải thời hạn pháp luật áp dụng chung. Thời hạn thực tế cần được xác định theo hợp đồng và quy định liên quan, có xét thời gian mà tổ chức cần để thực hiện nghĩa vụ của mình.

### Kênh và đầu mối thông báo

Quy định kênh chính thức, địa chỉ hoặc hệ thống tiếp nhận, đầu mối trực, kênh dự phòng và cách xác nhận đã nhận thông báo. Không nên chỉ dựa vào email của một cá nhân có thể nghỉ phép hoặc thay đổi vị trí.

Đối với sự cố nghiêm trọng, có thể yêu cầu thông báo đồng thời qua kênh khẩn cấp đã thống nhất và kênh lưu hồ sơ chính thức. Kênh khẩn cấp không thay thế việc tạo hồ sơ có thể truy vết.

### Nghĩa vụ cập nhật và hợp tác

Điều khoản cần yêu cầu nhà cung cấp cập nhật thông tin khi có thay đổi trọng yếu, hỗ trợ điều tra, bảo toàn bằng chứng, cung cấp đầu mối kỹ thuật, phối hợp khắc phục và thông báo khi sự cố được kiểm soát. Cần quy định cách trao đổi thông tin nhạy cảm và cách xử lý khi nhà thầu phụ liên quan.

### Báo cáo sau sự cố và hành động khắc phục

Xác định nội dung báo cáo sau sự cố, thời hạn gửi, người phê duyệt, thông tin về nguyên nhân gốc, phạm vi ảnh hưởng, biện pháp đã thực hiện, bài học và hành động ngăn tái diễn. Nếu điều tra còn tiếp tục, nhà cung cấp cần nêu nội dung chưa kết luận và mốc cập nhật.

## 6. Xác định thời hạn và mức độ ưu tiên

Thời hạn thông báo cần phản ánh rủi ro của dịch vụ. Dịch vụ xử lý dữ liệu nhạy cảm hoặc hỗ trợ hoạt động trọng yếu có thể cần thời hạn ngắn hơn dịch vụ phụ trợ ít ảnh hưởng.

Một ma trận tham khảo:

| Mức | Ví dụ tác động | Cách thông báo tham khảo |
|---|---|---|
| Nghiêm trọng | Dữ liệu nhạy cảm có dấu hiệu bị lộ trên diện rộng; hệ thống trọng yếu bị xâm nhập; dịch vụ thiết yếu gián đoạn kéo dài. | Kích hoạt kênh khẩn cấp và thông báo ban đầu ngay khi có nhận thức hợp lý; cập nhật liên tục theo mốc đã thỏa thuận. |
| Cao | Tài khoản đặc quyền bị xâm phạm; dữ liệu hoặc dịch vụ của tổ chức có thể bị ảnh hưởng đáng kể. | Thông báo khẩn trong thời hạn ngắn được quy định trong hợp đồng; chỉ định đầu mối phối hợp. |
| Trung bình | Sự cố giới hạn phạm vi, có khả năng ảnh hưởng nhưng chưa xác định đầy đủ. | Thông báo theo thời hạn hợp đồng và cung cấp thông tin ban đầu cùng kế hoạch xác minh. |
| Thấp/theo dõi | Sự kiện chưa cho thấy ảnh hưởng trực tiếp nhưng có thể liên quan đến dịch vụ. | Ghi nhận và thông báo theo ngưỡng đã thỏa thuận; chuyển cấp nếu xuất hiện dấu hiệu mới. |

Đây là mô hình tham khảo. Không nên để nhà cung cấp tự hạ mức độ để kéo dài thời hạn thông báo. Hợp đồng có thể yêu cầu nhà cung cấp thông báo theo ngưỡng khách quan, sau đó hai bên phối hợp xác định mức độ và phạm vi.

Khi đặt thời hạn, cần kiểm tra các yếu tố:

- Nghĩa vụ thông báo của chính tổ chức theo luật, quy định, hợp đồng và cam kết.
- Thời gian cần để xác minh dữ liệu và phạm vi bị ảnh hưởng.
- Thời gian cần để ra quyết định bảo vệ dịch vụ, khách hàng và người dùng.
- Múi giờ, ngày nghỉ, ca trực và khả năng tiếp nhận ngoài giờ.
- Mức phụ thuộc vào nhà thầu phụ hoặc đơn vị xử lý khác.
- Khả năng nhà cung cấp cung cấp thông tin ban đầu trước khi điều tra hoàn tất.

Nếu thời hạn pháp lý hoặc hợp đồng của tổ chức ngắn hơn thời hạn nhà cung cấp cam kết, có thể phát sinh khoảng trống. Tổ chức cần thương lượng thời hạn phù hợp, bổ sung yêu cầu thông báo sớm và quy định cơ chế cập nhật.

## 7. Nội dung tối thiểu của thông báo ban đầu

Thông báo ban đầu không cần có mọi câu trả lời. Mục tiêu là cung cấp đủ thông tin để tổ chức hiểu sự việc, xác định người phối hợp và bắt đầu đánh giá tác động.

Một mẫu nội dung có thể gồm:

| Trường | Nội dung cần cung cấp |
|---|---|
| Mã sự cố | Mã tham chiếu duy nhất của nhà cung cấp. |
| Thời điểm phát hiện | Ngày giờ, múi giờ và cách phát hiện. |
| Thời điểm bắt đầu ước tính | Thời điểm sự cố có thể bắt đầu; ghi rõ nếu chưa xác định. |
| Trạng thái | Đang điều tra, đã xác nhận, đã cô lập, đang khôi phục hoặc đã kết thúc. |
| Dịch vụ bị ảnh hưởng | Tên dịch vụ, môi trường, thành phần và khu vực liên quan. |
| Mô tả sự kiện | Điều đã biết, điều đang nghi ngờ và nguồn phát hiện. |
| Dữ liệu liên quan | Loại dữ liệu, phạm vi ước tính, tình trạng truy cập/mất/sửa đổi nếu biết. |
| Ảnh hưởng đến tổ chức | Tính bảo mật, toàn vẹn, sẵn sàng, khách hàng và quy trình nghiệp vụ. |
| Biện pháp đã thực hiện | Cô lập, khóa tài khoản, khôi phục, chặn kết nối hoặc hành động khác. |
| Rủi ro còn tồn tại | Hoạt động hoặc thành phần vẫn có nguy cơ bị ảnh hưởng. |
| Đầu mối phối hợp | Người liên hệ kỹ thuật và quản lý, kênh liên lạc khẩn cấp. |
| Mốc cập nhật tiếp theo | Thời điểm hoặc điều kiện gửi bản cập nhật tiếp theo. |

Nếu chưa biết số lượng hồ sơ, loại dữ liệu hoặc thời điểm bắt đầu, nhà cung cấp nên ghi “đang xác minh” và cho biết cách, người phụ trách và thời điểm dự kiến cập nhật. Không nên trì hoãn thông báo chỉ vì một số trường chưa có dữ liệu.

## 8. Các giai đoạn thông báo và cập nhật

Thông báo sự cố thường là quá trình nhiều giai đoạn, không phải một email duy nhất.

### Thông báo ban đầu

Mục tiêu là cảnh báo tổ chức sớm rằng một sự kiện có thể ảnh hưởng đến dịch vụ hoặc dữ liệu. Nội dung tập trung vào thông tin đã biết, phạm vi sơ bộ, biện pháp tức thời và đầu mối liên hệ.

### Cập nhật tình hình

Nhà cung cấp cập nhật khi có thông tin trọng yếu mới, thay đổi phạm vi, xác định dữ liệu bị ảnh hưởng, phát hiện nhà thầu phụ liên quan, thay đổi trạng thái dịch vụ hoặc cần tổ chức ra quyết định. Cập nhật cần nêu rõ điều gì mới, điều gì thay đổi so với bản trước và nội dung nào vẫn chưa xác minh.

### Thông báo kiểm soát sự cố

Khi sự cố đã được cô lập hoặc không còn lan rộng, nhà cung cấp cần nêu cơ sở xác nhận, thành phần đã được kiểm soát, hoạt động còn tiếp tục và rủi ro tồn tại. “Đã cô lập” không nhất thiết đồng nghĩa dịch vụ đã phục hồi hoặc toàn bộ rủi ro đã được loại bỏ.

### Báo cáo sau sự cố

Báo cáo cuối hoặc báo cáo điều tra theo giai đoạn cần tổng hợp dòng thời gian, nguyên nhân, phạm vi, tác động, kiểm soát thất bại, hành động khắc phục và kế hoạch ngăn tái diễn. Nếu một số kết luận chưa thể xác định, báo cáo cần ghi rõ giới hạn và ngày cập nhật dự kiến.

### Theo dõi hành động

Sau báo cáo, hai bên theo dõi hành động đến khi có bằng chứng hoàn thành và hiệu lực. Không nên đóng sự cố chỉ vì nhà cung cấp thông báo dịch vụ đã hoạt động trở lại nếu còn hành động về dữ liệu, quyền truy cập, nguyên nhân hoặc nghĩa vụ chưa giải quyết.

## 9. Quy trình tiếp nhận thông báo từ nhà cung cấp

Tổ chức cần có quy trình nội bộ để thông báo được chuyển đến đúng nhóm và không bị bỏ sót trong hộp thư cá nhân.

```mermaid
flowchart TD
    A[Nhà cung cấp gửi thông báo] --> B[Đầu mối tiếp nhận ghi nhận mã và thời điểm]
    B --> C[Phân loại mức độ và dịch vụ bị ảnh hưởng]
    C --> D[Kích hoạt nhóm ứng phó và chủ sở hữu dịch vụ]
    D --> E[Đánh giá dữ liệu, hệ thống, khách hàng và nghĩa vụ]
    E --> F[Yêu cầu thông tin và phối hợp hành động]
    F --> G[Theo dõi cập nhật và kiểm soát sự cố]
    G --> H[Đánh giá phục hồi và rủi ro còn lại]
    H --> I[Báo cáo, hành động khắc phục và đóng hồ sơ]
```

Các bước chính:

1. **Tiếp nhận và xác nhận:** ghi thời điểm nhận, người gửi, kênh, mã sự cố và xác nhận đã nhận thông báo.
2. **Kiểm tra tính xác thực:** xác minh thông báo đến từ đầu mối nhà cung cấp đã đăng ký, nhất là khi có liên kết hoặc tệp đính kèm.
3. **Phân loại và chuyển cấp:** xác định dịch vụ, dữ liệu và quy trình bị ảnh hưởng; kích hoạt nhóm ứng phó theo mức độ.
4. **Đánh giá nghĩa vụ:** pháp chế/tuân thủ và chức năng quyền riêng tư xác định nghĩa vụ thông báo, bảo toàn bằng chứng và yêu cầu hợp đồng.
5. **Yêu cầu thông tin bổ sung:** làm rõ phạm vi, thời điểm, dữ liệu, nhà thầu phụ, biện pháp và mốc cập nhật.
6. **Phối hợp hành động:** quyết định cô lập kết nối, thu hồi quyền, chuyển đổi dịch vụ, cảnh báo nội bộ hoặc hành động khác theo thẩm quyền.
7. **Theo dõi:** duy trì nhật ký quyết định, trạng thái, yêu cầu và cập nhật từ nhà cung cấp.
8. **Đánh giá sau sự cố:** xem xét tác động, nguyên nhân, rủi ro còn lại và hành động cải tiến.

Quy trình cần có đầu mối thay thế và cơ chế tiếp nhận ngoài giờ cho dịch vụ trọng yếu. Thông báo không nên chỉ được gửi cho một cá nhân mà không có kênh dự phòng.

## 10. Phân định trách nhiệm giữa tổ chức và nhà cung cấp

Sự cố bên thứ ba cần phối hợp nhưng không làm mờ trách nhiệm của từng bên. Một bảng phân vai tham khảo:

| Hoạt động | Nhà cung cấp | Tổ chức sử dụng dịch vụ |
|---|---|---|
| Phát hiện sự cố trong môi trường nhà cung cấp | Theo dõi và phát hiện theo trách nhiệm dịch vụ. | Theo dõi dấu hiệu trên hệ thống tích hợp và thông tin nhận được. |
| Thông báo ban đầu | Gửi theo ngưỡng, thời hạn và kênh đã thỏa thuận. | Tiếp nhận, xác nhận và kích hoạt quy trình nội bộ. |
| Điều tra môi trường nhà cung cấp | Bảo toàn bằng chứng, điều tra và cập nhật trong phạm vi kiểm soát. | Yêu cầu thông tin cần thiết, điều tra ảnh hưởng ở môi trường của mình. |
| Đánh giá dữ liệu/tài sản của tổ chức | Cung cấp thông tin về dữ liệu và thành phần dịch vụ liên quan. | Xác định dữ liệu, khách hàng, quy trình và nghĩa vụ bị ảnh hưởng. |
| Thông báo bên ngoài | Thực hiện nghĩa vụ riêng của nhà cung cấp theo luật/hợp đồng. | Tự đánh giá và thực hiện nghĩa vụ riêng của tổ chức theo vai trò và quy định áp dụng. |
| Khắc phục và phục hồi | Khắc phục hệ thống, dịch vụ và kiểm soát thuộc phạm vi nhà cung cấp. | Bảo vệ hệ thống nội bộ, điều chỉnh tích hợp và duy trì hoạt động. |
| Báo cáo sau sự cố | Cung cấp báo cáo và hành động khắc phục theo cam kết. | Đánh giá rủi ro còn lại, quyết định tiếp tục/chuyển đổi và theo dõi hành động. |

Hợp đồng cần xác định ai chịu trách nhiệm cho từng hoạt động, cách phối hợp và giới hạn thông tin. Nhà cung cấp có thể điều tra hạ tầng của họ, nhưng tổ chức vẫn cần đánh giá ảnh hưởng đến dữ liệu, khách hàng, hoạt động và nghĩa vụ của chính mình.

Không nên mặc định nhà cung cấp sẽ thực hiện mọi thông báo thay cho tổ chức. Trách nhiệm pháp lý phụ thuộc vai trò, loại dữ liệu, quy định và quan hệ hợp đồng. Tổ chức cần xác minh nghĩa vụ của mình với chuyên gia pháp chế/tuân thủ và không chờ nhà cung cấp quyết định thay.

## 11. Thông tin cần làm rõ trong quá trình điều tra

Thông báo ban đầu thường thiếu chi tiết. Tổ chức nên chuẩn bị nhóm câu hỏi để xác định ảnh hưởng và hành động.

### Phạm vi và thời gian

- Sự kiện bắt đầu khi nào, được phát hiện khi nào và có thể kéo dài bao lâu?
- Dịch vụ, môi trường, khu vực, tài khoản hoặc thành phần nào liên quan?
- Sự cố chỉ ảnh hưởng đến một khách hàng hay có thể ảnh hưởng nhiều khách hàng?
- Có nhà thầu phụ hoặc dịch vụ phụ thuộc nào liên quan không?

### Dữ liệu và quyền truy cập

- Loại dữ liệu nào có thể bị xem, tải xuống, sửa đổi, mất hoặc không thể truy cập?
- Dữ liệu của tổ chức có được tách biệt với dữ liệu khách hàng khác không?
- Có bằng chứng về truy cập thành công, truy vấn bất thường hoặc trích xuất dữ liệu không?
- Tài khoản, khóa, token hoặc phiên truy cập nào cần thu hồi hoặc thay thế?

### Biện pháp và trạng thái

- Nhà cung cấp đã thực hiện hành động nào và vào thời điểm nào?
- Sự cố đã được cô lập chưa? Cơ sở xác nhận là gì?
- Có nguy cơ tái diễn hoặc lan sang thành phần khác không?
- Dịch vụ có đang hoạt động đầy đủ hay chỉ phục hồi một phần?
- Cần tổ chức thực hiện hành động nào để giảm rủi ro?

### Nghĩa vụ và phối hợp

- Nhà cung cấp có phát hiện nghĩa vụ thông báo cho bên khác không?
- Có cần bảo toàn bằng chứng hoặc phối hợp với cơ quan có thẩm quyền không?
- Ai là đầu mối kỹ thuật và quản lý, thời gian trực và kênh liên hệ là gì?
- Khi nào có bản cập nhật tiếp theo và nội dung nào sẽ được xác minh?

Yêu cầu thông tin cần ưu tiên điều tổ chức cần để ra quyết định. Không nên yêu cầu nhà cung cấp cung cấp dữ liệu không liên quan hoặc thông tin bí mật vượt quá quyền được thỏa thuận.

## 12. Bảo toàn bằng chứng và quản lý thông tin

Trong sự cố, dữ liệu điều tra có thể quan trọng cho việc xác định nguyên nhân, nghĩa vụ và trách nhiệm. Hợp đồng và quy trình nên yêu cầu hai bên phối hợp bảo toàn bằng chứng phù hợp.

Các nội dung cần thống nhất:

- Loại nhật ký, bản ghi, cấu hình và dữ liệu cần lưu giữ.
- Thời điểm bắt đầu bảo toàn và thời hạn lưu giữ theo yêu cầu áp dụng.
- Cách ghi nhận nguồn, thời gian, múi giờ và người trích xuất.
- Cơ chế bảo vệ tính toàn vẹn và hạn chế truy cập bằng chứng.
- Cách chia sẻ bằng chứng nhạy cảm, mã hóa và phân quyền người nhận.
- Quy trình yêu cầu bổ sung, xác nhận và bàn giao tài liệu.
- Cách xử lý khi bằng chứng nằm ở nhà thầu phụ hoặc bên thứ ba khác.

Nhật ký cần có ngữ cảnh và thời gian thống nhất. Khi đối chiếu nhiều hệ thống, phải ghi nhận múi giờ và sai lệch đồng hồ nếu có. Một bản tóm tắt sự cố không thay thế bản ghi nguồn khi cần xác minh chi tiết.

Không yêu cầu nhà cung cấp gửi mật khẩu, khóa bí mật hoặc token truy cập trong email thông thường. Nếu cần thông tin kỹ thuật nhạy cảm, hãy sử dụng kênh được phê duyệt, quyền truy cập giới hạn và cơ chế lưu trữ phù hợp.

## 13. Phân biệt thông báo nhà cung cấp với thông báo ra bên ngoài

Thông báo từ nhà cung cấp cho tổ chức là một luồng thông tin trong quan hệ dịch vụ. Thông báo của tổ chức cho cơ quan quản lý, khách hàng, đối tác hoặc cá nhân bị ảnh hưởng là luồng nghĩa vụ riêng.

Hai luồng này có thể liên quan nhưng không đồng nhất:

- Nhà cung cấp có thể phải thông báo cho tổ chức theo hợp đồng.
- Tổ chức có thể phải thông báo cho cơ quan quản lý hoặc cá nhân theo quy định áp dụng.
- Nhà cung cấp có thể có nghĩa vụ thông báo riêng đối với hoạt động và khách hàng khác của họ.
- Một bên không nên tự ý phát ngôn thay bên kia nếu chưa có thỏa thuận và thẩm quyền.

Khi nhận thông báo, tổ chức cần xác định vai trò của mình trong hoạt động xử lý dữ liệu, loại dữ liệu, phạm vi ảnh hưởng, địa bàn và nguồn nghĩa vụ. Thời hạn thông báo bên ngoài phải được xác minh theo văn bản và hợp đồng cụ thể. Không sử dụng thời hạn minh họa trong hợp đồng như thể đó là thời hạn pháp luật áp dụng chung.

Nếu cần thông báo ra bên ngoài, nội dung phải được phối hợp giữa người có thẩm quyền, pháp chế/tuân thủ, quyền riêng tư, an toàn thông tin và truyền thông theo quy trình. Thông tin chưa được xác minh cần được diễn đạt rõ; tránh suy đoán nguyên nhân hoặc phạm vi.

## 14. Mẫu thông báo và cập nhật sự cố

Mẫu dưới đây giúp chuẩn hóa thông tin. Có thể điều chỉnh theo hợp đồng và mức độ sự cố.

### Mẫu thông báo ban đầu

```text
Tiêu đề: [Thông báo sự cố] [Tên dịch vụ] [Mã sự cố]

1. Nhà cung cấp và dịch vụ:
2. Mã sự cố:
3. Thời điểm phát hiện (kèm múi giờ):
4. Thời điểm bắt đầu ước tính:
5. Trạng thái xác minh: Đã xác nhận / Nghi ngờ có căn cứ / Đang điều tra
6. Mô tả ngắn sự kiện:
7. Thành phần, môi trường và khu vực liên quan:
8. Dữ liệu/tài sản có thể bị ảnh hưởng:
9. Tác động đã biết và tác động đang đánh giá:
10. Biện pháp tức thời đã thực hiện:
11. Rủi ro còn tồn tại:
12. Đầu mối kỹ thuật và quản lý:
13. Yêu cầu phối hợp từ tổ chức:
14. Thời điểm cập nhật tiếp theo:
15. Nội dung chưa xác minh và người phụ trách:
```

### Mẫu cập nhật tình hình

```text
Tiêu đề: [Cập nhật sự cố] [Tên dịch vụ] [Mã sự cố] [Số phiên bản]

1. Thời điểm cập nhật:
2. Thay đổi so với thông báo trước:
3. Phạm vi đã xác nhận:
4. Phạm vi vẫn đang xác minh:
5. Dữ liệu và hệ thống liên quan:
6. Dòng thời gian mới:
7. Biện pháp đã hoàn thành:
8. Trạng thái dịch vụ và phục hồi:
9. Rủi ro còn tồn tại:
10. Hành động tiếp theo, người phụ trách và thời hạn:
11. Thời điểm cập nhật tiếp theo:
```

### Mẫu báo cáo sau sự cố

```text
1. Tóm tắt sự cố và mã tham chiếu.
2. Dịch vụ, hệ thống, dữ liệu và bên liên quan bị ảnh hưởng.
3. Dòng thời gian từ phát hiện đến kiểm soát và phục hồi.
4. Nguyên nhân gốc và các yếu tố góp phần (nếu đã xác định).
5. Phạm vi tác động và phương pháp xác minh.
6. Kiểm soát đã thất bại hoặc chưa đủ hiệu lực.
7. Biện pháp ứng phó và kết quả.
8. Bằng chứng được bảo toàn và giới hạn điều tra.
9. Hành động khắc phục/phòng ngừa, người phụ trách và thời hạn.
10. Bài học, thay đổi kiểm soát và rủi ro còn lại.
11. Nội dung chưa kết luận và kế hoạch cập nhật nếu còn mở.
```

Các mẫu cần được dùng linh hoạt. Nếu chưa có thông tin, ghi trạng thái xác minh thay vì để trống hoặc suy đoán.

## 15. Ví dụ tổng hợp: sự cố tại nhà cung cấp dịch vụ đám mây

Một doanh nghiệp sử dụng nền tảng đám mây để vận hành ứng dụng đặt hàng và lưu thông tin khách hàng. Nhà cung cấp phát hiện tài khoản hỗ trợ có quyền truy cập vào môi trường quản trị đã có dấu hiệu đăng nhập bất thường. Nhà cung cấp chưa xác định có dữ liệu bị xem hoặc trích xuất hay không.

### Thông báo ban đầu

Nhà cung cấp gửi thông báo theo kênh khẩn cấp, nêu mã sự cố, thời điểm phát hiện, tài khoản liên quan, môi trường quản trị, trạng thái điều tra và hành động khóa phiên. Nhà cung cấp ghi rõ phạm vi dữ liệu đang xác minh và hẹn cập nhật tiếp theo.

### Hành động của tổ chức

Tổ chức xác nhận đã nhận thông báo, kích hoạt nhóm ứng phó và chủ sở hữu dịch vụ. Nhóm IAM rà soát các kết nối và thông tin xác thực tích hợp; vận hành kiểm tra nhật ký truy cập ứng dụng; pháp chế và quyền riêng tư đánh giá nghĩa vụ có thể phát sinh. Tổ chức yêu cầu nhà cung cấp bảo toàn nhật ký, làm rõ quyền tài khoản hỗ trợ, xác định có truy cập dữ liệu của tổ chức hay không và thông báo nếu phát hiện nhà thầu phụ liên quan.

Tùy kết quả ban đầu, tổ chức có thể tạm giới hạn quyền hỗ trợ, xoay vòng bí mật tích hợp hoặc chuyển một phần lưu lượng sang phương án dự phòng. Những hành động này cần được quyết định theo mức độ rủi ro và quy trình thay đổi/ứng phó của tổ chức.

### Cập nhật và kết thúc

Trong bản cập nhật tiếp theo, nhà cung cấp xác nhận tài khoản đã bị sử dụng trái phép nhưng chưa tìm thấy bằng chứng dữ liệu bị tải xuống. Điều tra tiếp tục rà soát nhật ký và các hành động trong phiên. Tổ chức không nên diễn giải “chưa tìm thấy bằng chứng tải xuống” thành “chắc chắn không có dữ liệu bị truy cập”. Cần ghi rõ phạm vi log, thời gian lưu và giới hạn điều tra.

Sau khi sự cố được kiểm soát, nhà cung cấp gửi báo cáo nguyên nhân, phạm vi, biện pháp khắc phục và hành động ngăn tái diễn. Tổ chức đánh giá hiệu lực của các hành động, cập nhật mức rủi ro nhà cung cấp và xác định có cần điều chỉnh quyền truy cập, điều khoản thông báo hoặc kế hoạch liên tục hay không.

## 16. Theo dõi chất lượng thông báo và phối hợp

Tổ chức có thể dùng chỉ số để đánh giá nhà cung cấp có thực hiện nghĩa vụ thông báo và phối hợp hiệu quả hay không.

| Chỉ số | Ý nghĩa | Lưu ý |
|---|---|---|
| Thời gian từ khi nhà cung cấp nhận thức sự cố đến thông báo | Đo độ trễ thông báo so với thời hạn hợp đồng. | Cần định nghĩa mốc bắt đầu và múi giờ. |
| Tỷ lệ thông báo đúng hạn | Số thông báo đúng thời hạn / tổng thông báo thuộc phạm vi. | Phân loại theo mức độ và dịch vụ. |
| Mức đầy đủ của thông báo ban đầu | Tỷ lệ trường thông tin trọng yếu được cung cấp hoặc ghi trạng thái xác minh. | Không yêu cầu mọi thông tin đã được điều tra xong. |
| Thời gian phản hồi yêu cầu bổ sung | Đo khả năng phối hợp điều tra. | Phân biệt yêu cầu khẩn và yêu cầu thông thường. |
| Tỷ lệ cập nhật đúng mốc | Đo việc duy trì thông tin trong suốt sự cố. | Theo dõi cả cập nhật khi có thay đổi trọng yếu. |
| Tỷ lệ hành động sau sự cố hoàn tất đúng hạn | Đo việc xử lý nguyên nhân và giảm nguy cơ tái diễn. | Cần xác minh bằng chứng hoàn thành. |
| Số sự cố tái diễn cùng nguyên nhân | Gợi ý hiệu lực của hành động khắc phục. | Phân tích theo dịch vụ và loại sự cố. |

Chỉ số cần có định nghĩa, nguồn dữ liệu, người sở hữu và tần suất rà soát. Không nên dùng thời gian thông báo đơn lẻ để đánh giá toàn bộ chất lượng nhà cung cấp; nội dung, độ chính xác, tính minh bạch và hiệu lực khắc phục cũng quan trọng.

## 17. Lỗi thường gặp trong quản lý thông báo sự cố nhà cung cấp

- **Chỉ yêu cầu thông báo sau khi xác nhận hoàn toàn:** làm chậm phản ứng khi sự cố còn đang điều tra. Nên xác định ngưỡng nghi ngờ có căn cứ.
- **Không định nghĩa thời điểm bắt đầu tính thời hạn:** hai bên có thể hiểu khác nhau về thời điểm nhà cung cấp “biết” sự cố.
- **Chỉ nêu thời hạn mà không có kênh và đầu mối:** thông báo có thể gửi nhầm hoặc không được tiếp nhận ngoài giờ.
- **Yêu cầu báo cáo đầy đủ ngay lần đầu:** khiến nhà cung cấp trì hoãn vì chưa có đủ thông tin. Cần cho phép thông báo ban đầu và cập nhật theo giai đoạn.
- **Không yêu cầu thông báo từ nhà thầu phụ:** sự cố trong chuỗi cung ứng có thể bị chuyển đến tổ chức quá muộn.
- **Không phân biệt thông báo nội bộ và thông báo ra bên ngoài:** dẫn đến hiểu nhầm trách nhiệm pháp lý và hợp đồng.
- **Tin rằng dịch vụ phục hồi đồng nghĩa sự cố kết thúc:** dữ liệu, nguyên nhân hoặc quyền truy cập có thể vẫn còn rủi ro.
- **Không bảo toàn bằng chứng:** nhật ký bị ghi đè hoặc mất ngữ cảnh, gây khó khăn cho điều tra.
- **Không ghi nhận nội dung chưa xác minh:** người nhận có thể hiểu giả định là kết luận.
- **Không theo dõi hành động sau sự cố:** báo cáo cuối được nhận nhưng nguyên nhân và thiếu sót không được xử lý.
- **Không kiểm tra điều khoản định kỳ:** đầu mối, kênh, dịch vụ và thời hạn có thể đã thay đổi.

## 18. Bài tập áp dụng

Một tổ chức tài chính sử dụng nhà cung cấp bên ngoài để xử lý thông báo giao dịch và lưu trữ nhật ký. Hợp đồng hiện tại yêu cầu nhà cung cấp thông báo “sự cố nghiêm trọng” nhưng không định nghĩa thuật ngữ, không nêu thời điểm bắt đầu tính thời hạn và chỉ cung cấp một địa chỉ email liên hệ. Nhà cung cấp có sử dụng một đơn vị phụ để vận hành nền tảng giám sát.

**Yêu cầu:**

1. Chỉ ra các điểm chưa rõ trong điều khoản thông báo hiện tại.
2. Xác định các tình huống cần thông báo, bao gồm nghi ngờ sự cố và sự cố tại nhà thầu phụ.
3. Đề xuất cách định nghĩa ngưỡng, thời điểm bắt đầu tính thời hạn, thời hạn ban đầu và các mốc cập nhật.
4. Thiết kế danh sách người nhận, kênh chính, kênh khẩn cấp và kênh dự phòng.
5. Xây dựng nội dung tối thiểu của thông báo ban đầu và báo cáo sau sự cố.
6. Phân định trách nhiệm giữa nhà cung cấp, nhà thầu phụ và tổ chức sử dụng dịch vụ.
7. Đề xuất ít nhất bốn chỉ số để theo dõi chất lượng thông báo và phối hợp.

**Gợi ý phân tích:**

- “Sự cố nghiêm trọng” cần được gắn với tác động đến dữ liệu, dịch vụ, tài khoản, hệ thống và nghĩa vụ của tổ chức; cần bao gồm nghi ngờ có căn cứ theo ngưỡng đã thống nhất.
- Thời hạn nên tính từ khi nhà cung cấp có nhận thức hợp lý về sự cố có khả năng ảnh hưởng, không chờ hoàn tất điều tra. Mốc và số giờ cụ thể phải được thương lượng theo rủi ro và nghĩa vụ áp dụng.
- Kênh liên hệ cần có đầu mối trực và cơ chế dự phòng ngoài giờ; email cá nhân đơn lẻ là điểm lỗi đơn.
- Nhà cung cấp cần chịu trách nhiệm chuyển tiếp nghĩa vụ thông báo từ nhà thầu phụ và cập nhật khi sự cố tại bên phụ có thể ảnh hưởng dịch vụ.
- Tổ chức tự đánh giá nghĩa vụ thông báo của mình; không mặc định nhà cung cấp thực hiện thay.
- Báo cáo cần phân biệt thông tin đã xác nhận, ước lượng và nội dung đang điều tra.

## Ghi nhớ

- Vendor incident notification là cơ chế nhà cung cấp thông báo sự cố hoặc nghi ngờ có căn cứ có thể ảnh hưởng đến dữ liệu, dịch vụ, hệ thống hoặc nghĩa vụ của tổ chức.
- Phạm vi thông báo cần phân biệt security event, security incident, suspected incident, service incident và data breach.
- Hợp đồng phải xác định ngưỡng, thời điểm bắt đầu tính thời hạn, thời hạn, kênh, người nhận, nội dung, cập nhật và nghĩa vụ hợp tác.
- Thông báo ban đầu cần được gửi sớm với thông tin đã biết; phần chưa xác minh phải được ghi rõ và cập nhật sau.
- Tổ chức cần có quy trình tiếp nhận, xác thực, chuyển cấp, đánh giá nghĩa vụ, phối hợp và bảo toàn bằng chứng.
- Thông báo từ nhà cung cấp cho tổ chức khác với nghĩa vụ thông báo của tổ chức cho cơ quan quản lý, khách hàng hoặc cá nhân.
- Báo cáo sau sự cố cần dẫn đến hành động khắc phục có người phụ trách, thời hạn và bằng chứng hiệu lực.
- Theo dõi chất lượng thông báo và rà soát điều khoản trong suốt vòng đời nhà cung cấp.

Vendor incident notification giúp tổ chức nhận biết sớm sự cố phát sinh từ các phụ thuộc bên ngoài và phối hợp hành động trước khi tác động lan rộng. Điều khoản rõ ràng, quy trình tiếp nhận có trách nhiệm và thông tin có thể kiểm chứng là nền tảng để bảo vệ dữ liệu, duy trì dịch vụ và quản lý rủi ro bên thứ ba.
