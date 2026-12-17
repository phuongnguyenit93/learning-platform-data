# Kiểm tra chữ ký, sự đồng ý và tư cách người nộp hồ sơ

> Một hồ sơ có đủ hình chữ ký chưa chắc đã có đúng sự chấp thuận cần thiết: phải biết ai thực hiện, nhân danh ai, chấp thuận điều gì và trên phiên bản nào. Người chuyển tài liệu, người trả phí, người ký yêu cầu và người được bảo hiểm có thể là những người khác nhau; không được lấy sự hiện diện của một người để thay quyền quyết định của người khác.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt bên mua bảo hiểm, người được bảo hiểm, người thụ hưởng, người nộp hộ và người đại diện trong một bộ hồ sơ cụ thể.
- Lập ma trận chủ thể–hành vi–tài liệu–phiên bản để xác định chỗ nào thiếu chữ ký, thiếu sự đồng ý hoặc chưa chứng minh được tư cách.
- Tách kết quả xác thực kỹ thuật khỏi kết luận về thẩm quyền, phạm vi chấp thuận và điều kiện tiếp nhận nghiệp vụ.
- Đặc tả xử lý ký sai phiên bản, bổ sung tài liệu, gửi trùng, thay đổi đại diện và người ký phủ nhận hành vi.
- Thiết kế bản ghi kiểm tra đủ để bộ phận thẩm định, phát hành và quản lý hợp đồng truy nguyên mà không lộ mã xác thực hay dữ liệu không cần thiết.
- Viết tiêu chí nghiệm thu cho luồng điện tử và luồng giấy mà không đồng nhất việc nhận đủ hồ sơ với việc bảo hiểm đã có hiệu lực.
- Giữ đúng ranh giới giữa kiểm tra hồ sơ tham gia và xác định quyền lợi khi phát sinh sự kiện bảo hiểm.

## 1. Phạm vi và điểm xuất phát

Bài học thuộc chương Hồ sơ tham gia, tập trung vào phân tích nghiệp vụ bảo hiểm trước khi hồ sơ được chuyển sang thẩm định hoặc phát hành. Không trình bày lại cách viết yêu cầu BA cơ bản, thuật toán nhận dạng chữ viết hay cách triển khai hệ thống chứng thực.

Một nhân viên có thể nhìn thấy tệp PDF, dấu thời gian và trạng thái “đã ký”, nhưng vẫn chưa trả lời được ba câu hỏi quan trọng:

1. **Đúng người chưa?** Bằng chứng đang nói về bên mua, người được bảo hiểm hay chỉ tài khoản của người hỗ trợ?
2. **Đúng quyền chưa?** Người đó tự quyết định hay đại diện, và quyền đại diện có bao trùm hành vi đang thực hiện không?
3. **Đúng nội dung chưa?** Tài liệu vừa ký có còn là nội dung hồ sơ đang xin xét duyệt không?

Kết quả cần tạo ra không phải một cờ `signed=true`, mà là một kết luận có phạm vi: “Đã kiểm tra yêu cầu A của chủ thể B đối với bộ tài liệu C phiên bản D, bằng bằng chứng E, theo bộ quy tắc F; còn thiếu G hoặc được phép đi tiếp đến bước H”.

Tất cả tên người, sản phẩm, mã hồ sơ, số tiền và quy tắc vận hành trong ví dụ dưới đây đều là dữ liệu giả định để học. Quy tắc nội bộ mẫu không phải điều khoản của một doanh nghiệp thật và không thay thế thẩm định pháp lý đối với hồ sơ thực tế.

## 2. Năm việc thường bị gộp nhầm thành “ký hồ sơ”

| Việc cần xác định | Câu hỏi nghiệp vụ | Bằng chứng phù hợp cần truy vết | Không được tự suy ra |
|---|---|---|---|
| Định danh | Chủ thể đang được nói tới là ai? | Mã chủ thể và kết quả kiểm tra định danh theo kênh | Cùng số điện thoại thì là cùng người |
| Tư cách | Người này đang hành động với vai trò nào? | Vai trò trong hồ sơ, căn cứ đại diện nếu có | Người thân luôn được ký thay |
| Ý chí | Chủ thể đã chấp thuận mục đích nào? | Nội dung chấp thuận và hành vi ghi nhận | Đã mở tệp nghĩa là đã đồng ý |
| Liên kết tài liệu | Hành vi gắn với chính xác nội dung nào? | Mã tài liệu, phiên bản, dấu kiểm tra toàn vẹn | Ký một lần bao phủ mọi bản sửa về sau |
| Điều kiện chuyển bước | Bộ hồ sơ đủ cho thao tác nào? | Kết quả kiểm tra theo quy tắc có phiên bản | Đủ chữ ký nghĩa là đã phát hành, đã có bảo hiểm |

Ví dụ, một lần xác thực tài khoản có thể hữu ích để truy nguyên người thao tác. Nó chưa tự chứng minh người đó được thay đổi người thụ hưởng. Một ảnh chữ ký rõ nét có thể là phần của hồ sơ giấy được số hóa; riêng ảnh đó chưa giải thích ai thu nhận, ký trên trang nào và trang sau có bị thay hay không.

Tương tự, việc bên mua đã thanh toán phí tạm tính không cho phép đánh dấu người được bảo hiểm đã đồng ý với quyền lợi hoặc người thụ hưởng. Thanh toán là một sự kiện cần đối soát riêng.

## 3. Căn cứ cần đối chiếu, không biến thành suy đoán tự động

### 3.1 Những điểm pháp lý gắn trực tiếp với bài học

Khi áp dụng tại Việt Nam, phải xác định loại hợp đồng và hành vi cụ thể. Điều 39 Luật Kinh doanh bảo hiểm có yêu cầu riêng về sự đồng ý bằng văn bản khi giao kết bảo hiểm cho trường hợp chết của người khác; Điều 41 quy định việc chỉ định, thay đổi người thụ hưởng. Không gộp hai hành vi vào một ô đồng ý chung. Cần đọc cả điều kiện và ngoại lệ trong [Văn bản hợp nhất 31/VBHN-VPQH năm 2026](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf), thay vì suy rộng rằng mọi loại hồ sơ đều có cùng người ký.

Quyền đại diện cần được đối chiếu theo căn cứ, thời hạn và phạm vi của giao dịch; không chỉ theo tên quan hệ gia đình hoặc chức danh trên danh thiếp. Xem các điều 134–143 của [Bộ luật Dân sự 91/2015/QH13](https://datafiles.chinhphu.vn/cpp/files/vbpq/2016/01/91.signed.pdf). Trường hợp chưa rõ hoặc có xung đột cần được chuyển người có thẩm quyền xem xét, không để ứng dụng tự kết luận hậu quả pháp lý.

[Luật Giao dịch điện tử 20/2023/QH15, Điều 22–23](https://datafiles.chinhphu.vn/cpp/files/vbpq/2023/8/luat20-2023-qh15..pdf) phân biệt các loại chữ ký điện tử và giá trị pháp lý tương ứng. Vì vậy, không gọi mọi lần nhập OTP hoặc mọi ảnh chữ ký là chữ ký số, cũng không mặc định tất cả có cùng giá trị thay thế chữ ký trên giấy. Cách xác nhận được chấp nhận cho từng giao dịch phải được bộ phận pháp chế và chủ quy trình phê duyệt.

### 3.2 Biểu mẫu là bằng chứng của một quy trình cụ thể

Biểu mẫu thật giúp BA nhận ra một hồ sơ có thể có nhiều vị trí xác nhận. Chẳng hạn, [hồ sơ Prudential phiên bản V.07/2025](https://www.prudential.com.vn/content/dam/prudential-aem-lbu/pva/vi_VN/pdf/bieu-mau/hsycbhnt-mau-15.pdf) thể hiện các phần xác nhận của khách hàng, phần cha/mẹ hoặc người giám hộ trong tình huống áp dụng và cam kết riêng của tư vấn viên. Đây là ví dụ về phân tách trách nhiệm trong biểu mẫu đó, không phải mẫu chung bắt buộc cho mọi sản phẩm.

Trong dự án, mỗi quy tắc kiểm tra nên có:

- Chủ sở hữu nghiệp vụ và người phê duyệt.
- Loại sản phẩm, đối tượng, hành vi và kênh áp dụng.
- Tài liệu căn cứ hoặc điều khoản nội bộ đã được duyệt.
- Ngày bắt đầu, ngày kết thúc áp dụng và cách xử lý hồ sơ chuyển tiếp.
- Mức tự động hóa được phép cùng nhánh ngoại lệ.

Những cấu trúc dữ liệu, luồng và ma trận tiếp theo là đề xuất thiết kế học tập được suy luận từ nhu cầu truy vết của quy trình, không phải trích nội dung một văn bản luật.

## 4. Phân biệt các chủ thể trước khi kiểm tra chữ ký

| Chủ thể | Vai trò trong bài toán | Cần làm rõ khi kiểm tra | Nhầm lẫn dễ xảy ra |
|---|---|---|---|
| Bên mua bảo hiểm | Đề nghị giao kết và thực hiện trách nhiệm theo hợp đồng | Cá nhân hay tổ chức; ai hành động cho bên mua | Đồng nhất với người được bảo hiểm |
| Người được bảo hiểm | Người hoặc đối tượng có rủi ro được bảo hiểm theo sản phẩm | Có phải chủ thể cần chấp thuận hành vi đang xét không | Lấy đồng ý của bên mua thay mọi đồng ý của người này |
| Người thụ hưởng | Người được xác định để nhận quyền lợi trong trường hợp áp dụng | Danh tính, nội dung chỉ định, cơ sở thay đổi | Nghĩ người thụ hưởng được sửa hồ sơ tham gia |
| Người nộp hồ sơ | Trực tiếp đưa tệp hoặc bản giấy vào kênh tiếp nhận | Nộp cho ai; được chuyển tài liệu hay được quyết định | Có quyền tải lên thì có quyền ký |
| Người đại diện | Hành động nhân danh chủ thể khác trong phạm vi xác định | Căn cứ, chủ thể được đại diện, phạm vi, thời điểm | Có một giấy ủy quyền thì làm được mọi việc |
| Tư vấn viên/đại lý | Hỗ trợ theo trách nhiệm được phân công | Phần giải thích, tiếp nhận, xác nhận của chính họ | Ký cam kết tư vấn thay khách hàng |
| Nhân viên kiểm tra | Kết luận việc hồ sơ đáp ứng quy tắc tiếp nhận | Nguồn căn cứ và quyền kết luận | Tự sửa câu trả lời hoặc ký hộ để đóng thiếu sót |
| Người phê duyệt ngoại lệ | Xử lý trường hợp được quy trình cho phép | Phạm vi quyền duyệt và giới hạn không được vượt | Duyệt ngoại lệ nội bộ có thể thay yêu cầu pháp luật |

Một người có thể mang nhiều vai trò, nhưng dữ liệu không vì thế được gộp. Khi bên mua đồng thời là người được bảo hiểm, bản ghi phải thể hiện hành vi nào của người đó đáp ứng yêu cầu nào. Nếu hệ thống cho phép một phiên xác nhận bao phủ nhiều mục, danh sách mục đó phải rõ ràng và thuộc cơ chế đã được duyệt; không tự nhân bản một dấu xác nhận sang các mục chưa được trình bày.

### 4.1 Phân biệt tư cách nộp và tư cách ký

Trong quy trình mẫu, ông Tuấn có thể được bà Lan giao chuyển hồ sơ đến doanh nghiệp. Hệ thống ghi ông Tuấn là người nộp hộ, bà Lan là bên mua. Nếu phạm vi chỉ là chuyển tài liệu, Tuấn không trở thành người đã khai báo, chấp thuận phương án hay chỉ định người thụ hưởng.

Màn hình tiếp nhận nên hỏi hai câu riêng:

- Người đang gửi hồ sơ là ai và gửi với tư cách nào?
- Từng nội dung trong hồ sơ đã được ai xác nhận bằng cách thức được chấp nhận?

Câu thứ nhất không thay được câu thứ hai.

### 4.2 Bên mua là tổ chức

Đối với tổ chức, không chỉ lưu tên công ty và tên người bấm gửi. Cần biết mã tổ chức, người đại diện hoặc người được ủy quyền, phạm vi hành vi, hồ sơ được phép thực hiện và căn cứ đang dùng. Chứng từ có dấu hoặc tệp ký số của tổ chức vẫn cần được đối chiếu với yêu cầu chủ thể và thẩm quyền của giao dịch.

Trong bảo hiểm nhóm, danh sách được doanh nghiệp gửi không tự trả lời tất cả yêu cầu xác nhận của từng thành viên. Phải lập bộ quy tắc riêng cho loại hợp đồng và hành vi, không sao chép ma trận của bảo hiểm cá nhân.

## 5. Tách sự đồng ý theo mục đích và nội dung

Không nên dùng một trường duy nhất mang tên “Khách hàng đồng ý”. Một hồ sơ có thể chứa nhiều mục đích khác nhau:

| Mục đích trong hệ thống mẫu | Nội dung cần liên kết | Câu hỏi kiểm tra |
|---|---|---|
| Xác nhận hồ sơ yêu cầu | Những khai báo và tài liệu thuộc phiên bản nộp | Chủ thể có được xem đúng bản hoàn chỉnh trước xác nhận? |
| Chấp thuận bảo hiểm cho người khác | Phạm vi theo loại sản phẩm, người liên quan và nội dung bắt buộc | Đúng chủ thể và đúng số tiền/quyền lợi đang đề nghị? |
| Chỉ định hoặc thay đổi người thụ hưởng | Danh sách, thứ tự hoặc tỷ lệ và phạm vi quyền lợi | Xác nhận thuộc bản chỉ định nào? |
| Chấp thuận phương án sau thẩm định | Phí, quyền lợi và điều kiện đã thay đổi | Có tái xác nhận phần thay đổi hay vẫn dùng bản cũ? |
| Đồng ý cho thu thập thông tin theo quy trình | Mục đích, bên liên quan, phạm vi thông tin được phép | Đã có căn cứ phù hợp và nội dung đúng mẫu được duyệt? |
| Lựa chọn nhận thông tin tiếp thị | Lựa chọn tùy chọn trong sản phẩm mẫu | Có bị tự tích hoặc gộp bắt buộc vào yêu cầu tham gia? |
| Xác nhận nhận tài liệu | Bộ tài liệu đã được bàn giao | Chỉ là đã nhận hay còn một hành vi chấp thuận khác? |

Đây là cách phân tách mô hình nghiệp vụ. Đối với dữ liệu cá nhân, dự án phải xác định căn cứ xử lý và yêu cầu áp dụng với chuyên gia phù hợp; không mặc định mọi xử lý chỉ có một căn cứ là sự đồng ý, cũng không lấy đồng ý tiếp thị thay cho đồng ý về giao kết.

Một câu xác nhận phải đủ cụ thể để kiểm tra được. “Tôi đồng ý tất cả” không cho biết người đó đã thấy bảng quyền lợi nào, có thấy phụ lục loại trừ vừa thêm không, hay chỉ đồng ý cho nhân viên liên hệ.

Trong mẫu học tập, bản ghi ý chí chứa mã mục đích, phiên bản câu xác nhận và những tài liệu đi kèm. Nội dung hiển thị phải có thể tái hiện từ bản lưu, thay vì phụ thuộc vào câu chữ hiện đang chạy trên website.

## 6. Lập ma trận yêu cầu trước khi mở cổng ký

Ma trận không nên được tạo bằng cách đếm vị trí chữ ký trong PDF. Nó được xây dựng từ loại giao dịch, vai trò, sản phẩm và điều kiện hồ sơ.

Ví dụ ma trận dưới đây là cấu hình giả định `RULE-SIGN-006/v3` cho sản phẩm cá nhân An Gia 006, không áp dụng chung:

| Mã yêu cầu | Hành vi | Chủ thể phải đáp ứng trong cấu hình mẫu | Đối tượng xác nhận | Chuyển bước khi thiếu |
|---|---|---|---|---|
| REQ-A | Gửi yêu cầu tham gia | Bên mua hoặc chủ thể được chấp nhận theo căn cứ đã kiểm tra | Đơn yêu cầu và danh mục tài liệu phiên bản nộp | Chờ hoàn thiện |
| REQ-B | Đồng ý cho trường hợp bảo hiểm liên quan đến người khác | Người được bảo hiểm trưởng thành trong case chính | Phạm vi quyền lợi, số tiền và người thụ hưởng trên bản chốt | Chặn bàn giao đầy đủ |
| REQ-C | Xác nhận bản khai sức khỏe của Minh | Minh theo quy trình mẫu | Bản khai đã hoàn thành của chính Minh | Chờ xác nhận bản khai |
| REQ-D | Xác nhận tư vấn | Tư vấn viên Hạnh | Phần cam kết thuộc trách nhiệm Hạnh | Chờ hoàn thiện phần tư vấn |
| REQ-E | Chấp thuận phương án điều chỉnh | Các chủ thể được ma trận thay đổi xác định | Bộ điều chỉnh sau thẩm định | Chặn phát hành từ bản điều chỉnh |

Quy tắc chọn người ký còn phải xét nhánh khác: chủ thể chưa thành niên, tổ chức, người đại diện, loại sản phẩm không có quyền lợi đang xét hoặc kênh không hỗ trợ cách xác nhận đó. Không tự thêm một trường “người giám hộ” rồi cho qua mọi trường hợp. Khi pháp luật có giới hạn về giao dịch hoặc chủ thể, phải chặn đúng giới hạn, không coi chữ ký bổ sung là cách chữa được mọi vấn đề.

Cấu hình được dùng phải được lưu vào kết quả kiểm tra. Nếu ngày hôm sau bộ quy tắc đổi sang v4, vẫn phải biết hồ sơ hôm nay đã được kiểm tra theo v3 và liệu có cần đánh giá lại theo quy tắc chuyển tiếp đã duyệt hay không.

## 7. Kiểm tra từng lớp bằng chứng

### 7.1 Hồ sơ giấy và tài liệu số hóa

Đối với bản giấy trong quy trình mẫu, danh sách kiểm tra có thể gồm:

1. Tài liệu có đủ trang và đúng phiên bản biểu mẫu được chấp nhận.
2. Những phần bắt buộc đã được điền và không có mâu thuẫn cần làm rõ.
3. Vị trí xác nhận gắn đúng chủ thể, có thông tin thời điểm theo yêu cầu của mẫu.
4. Những sửa chữa nhìn thấy được được xử lý theo quy trình đã duyệt, không tự chỉnh ảnh.
5. Bản quét liên kết với lần tiếp nhận, người tiếp nhận, nguồn tài liệu và tình trạng đối chiếu bản gốc nếu quy trình yêu cầu.
6. Nếu hình chữ ký khác dữ liệu đối chiếu hoặc có dấu hiệu bất thường, chuyển xác minh với lý do cụ thể; không để nhân viên tự kết luận giả mạo chỉ vì nhìn không giống.

Tệp có thể bị mờ, thiếu trang hoặc xoay ngược. Đây trước hết là vấn đề khả năng kiểm tra. Trạng thái phù hợp là “không đủ rõ để xác minh” cùng yêu cầu bổ sung, không phải “khách hàng từ chối ký” hay “hồ sơ gian lận”.

### 7.2 Hồ sơ điện tử

Đối với điện tử, tách các câu hỏi sau:

- Cơ chế xác nhận nào được chấp nhận cho giao dịch này?
- Bằng chứng nhận diện chủ thể hoặc quan hệ với tài khoản được tham chiếu ở đâu?
- Chủ thể đã được trình bày bộ tài liệu nào, theo ngôn ngữ và kênh nào?
- Hành vi xác nhận gắn với yêu cầu ký và phiên bản nào?
- Việc kiểm tra kỹ thuật trả về thành công, thất bại hay chưa xác định?
- Có dấu hiệu tài liệu thay đổi sau xác nhận hoặc bằng chứng không truy cập được không?
- Ai có thẩm quyền kết luận đối với trường hợp chưa xác định?

Một phản hồi “thành công” từ nhà cung cấp là dữ kiện đầu vào. Hệ thống vẫn phải kiểm tra nó có thuộc đúng người, yêu cầu ký và phiên bản hồ sơ đang xử lý hay không. Nếu phản hồi của lần trước đến muộn, không được đóng thiếu sót của một phiên bản mới.

Không lưu mã OTP thô, khóa bí mật hay thông tin xác thực có thể tái sử dụng vào nhật ký nghiệp vụ. Lưu mã giao dịch và kết quả kiểm tra đủ để truy xuất bằng chứng qua quyền truy cập thích hợp. Ví dụ hiển thị `EVT-602` thay vì in mã xác thực khách hàng đã nhập.

### 7.3 Ba kết quả khác nhau

| Lớp kết quả | Ví dụ kết quả | Ý nghĩa giới hạn |
|---|---|---|
| Kỹ thuật | Bằng chứng toàn vẹn và kiểm tra được | Không tự kết luận phạm vi đại diện |
| Tư cách | Người ký được chấp nhận cho hành vi A ở thời điểm T | Không tự bao phủ hành vi B |
| Nghiệp vụ | REQ-A của hồ sơ v2 đã đáp ứng | Không thay quyết định thẩm định hay điều kiện hiệu lực |

Nếu dịch vụ xác minh tạm lỗi, giữ `CHƯA_XÁC_ĐỊNH` và lịch sử thử lại. Không biến sự cố kỹ thuật thành khách hàng đã từ chối hoặc tự chuyển `ĐẠT` để kịp chỉ tiêu.

## 8. Mô hình dữ liệu tối thiểu để truy nguyên

Có thể mô hình hóa các nhóm sau; tên trường chỉ mang tính minh họa:

| Nhóm bản ghi | Trường nghiệp vụ quan trọng | Lý do cần tách |
|---|---|---|
| Hồ sơ tham gia | Mã hồ sơ, sản phẩm, phiên bản hồ sơ, trạng thái tiếp nhận | Một hồ sơ có nhiều lần bổ sung |
| Vai trò chủ thể | Mã chủ thể, vai trò, hiệu lực vai trò, nguồn xác minh | Vai trò không đồng nhất với tài khoản đăng nhập |
| Căn cứ đại diện | Người đại diện, người được đại diện, phạm vi, thời hạn, trạng thái xác minh, mã tài liệu căn cứ | Một người có thể chỉ được nộp hộ |
| Bộ tài liệu chốt | Mã bộ, từng tài liệu và phiên bản, dấu toàn vẹn, ngày chốt | Không phụ thuộc thư mục “mới nhất” |
| Yêu cầu xác nhận | Mã yêu cầu, mục đích, chủ thể/ vai trò đích, bộ tài liệu, quy tắc áp dụng | Một bộ tài liệu cần nhiều xác nhận |
| Sự kiện xác nhận | Mã sự kiện, yêu cầu liên quan, người thực hiện, thời điểm, kênh, mã bằng chứng, kết quả kỹ thuật | Không gộp gửi yêu cầu với đã xác nhận |
| Kết quả kiểm tra | Yêu cầu, kết luận, lý do, người hoặc cơ chế kiểm tra, thời điểm, phiên bản quy tắc | Có thể kiểm tra lại mà vẫn giữ lịch sử |
| Thiếu sót | Mã thiếu sót, đối tượng, nội dung cần bổ sung, người chịu trách nhiệm, trạng thái | Một tệp mới không tự đóng mọi thiếu sót |
| Bản bàn giao | Mã bản bàn giao, phiên bản hồ sơ, kết quả kiểm tra, phần còn chặn, phạm vi bước được phép | Thẩm định biết chính xác điều gì đã được kiểm tra |

Ba quan hệ phải nhìn thấy được từ bản ghi:

- **Người thực hiện → tư cách → chủ thể được đại diện**, nếu có.
- **Sự kiện xác nhận → mục đích → đúng bộ tài liệu**, không chỉ mã hồ sơ chung.
- **Kết luận kiểm tra → bằng chứng → quy tắc và người kết luận**.

Không cần đưa toàn bộ hồ sơ định danh hoặc bệnh án vào mọi bản bàn giao. Bản bàn giao có thể dẫn mã bằng chứng và kết quả đã kiểm tra; người cần xem chi tiết phải qua kiểm soát truy cập theo nhiệm vụ.

## 9. Trạng thái và luồng xử lý

Nên tách trạng thái của yêu cầu xác nhận khỏi trạng thái chung hồ sơ. Ví dụ, REQ-A đã đạt nhưng REQ-B còn chờ không có nghĩa cả hồ sơ đã đủ.

| Trạng thái yêu cầu mẫu | Khi nào dùng | Cách rời trạng thái |
|---|---|---|
| CHƯA_TẠO | Chưa xác định nhu cầu xác nhận | Sinh từ ma trận áp dụng |
| CHỜ_THỰC_HIỆN | Đã có đối tượng và nội dung cần xác nhận | Nhận bằng chứng hoặc hết thời gian theo cấu hình |
| CHỜ_KIỂM_TRA | Có bằng chứng nhưng chưa có kết luận | Kiểm tra đủ ba lớp |
| CẦN_BỔ_SUNG | Có thiếu sót cụ thể có thể hoàn thiện | Nhận bổ sung đúng thiếu sót, rồi kiểm tra lại |
| CẦN_XEM_XÉT | Tư cách hoặc bằng chứng có vấn đề cần người có thẩm quyền | Kết luận có căn cứ, không tự vượt chặn |
| ĐẠT | Đã đáp ứng đúng phạm vi của yêu cầu | Giữ lịch sử; đánh giá tác động nếu nội dung thay đổi |
| KHÔNG_CÒN_ÁP_DỤNG | Yêu cầu bị thay thế hoặc hồ sơ chuyển sang nhánh khác | Gắn lý do và yêu cầu thay thế, không xóa lịch sử |

```mermaid
flowchart TD
    A["Tiếp nhận hồ sơ và người nộp"] --> B["Khóa phiên bản cần kiểm tra"]
    B --> C["Lập ma trận chủ thể và hành vi"]
    C --> D{"Đủ căn cứ tư cách?"}
    D -- "Chưa" --> E["Yêu cầu bổ sung hoặc chuyển xem xét"]
    E --> B
    D -- "Có" --> F["Thu nhận bằng chứng đúng nội dung"]
    F --> G["Kiểm tra kỹ thuật và liên kết phiên bản"]
    G --> H{"Đúng người, đúng quyền, đúng phạm vi?"}
    H -- "Chưa xác định" --> E
    H -- "Đạt" --> I["Ghi kết quả cho từng yêu cầu"]
    I --> J{"Còn yêu cầu bắt buộc chưa đạt?"}
    J -- "Có" --> E
    J -- "Không" --> K["Chốt bản bàn giao có dấu vết"]
    K --> L["Chuyển bước được phép, chưa suy ra hiệu lực"]
```

Nếu quy trình cho phép thẩm định sơ bộ trước khi hoàn tất một số giấy tờ, phải có quyền chuyển riêng, nhãn “chưa đủ điều kiện phát hành” và danh sách chặn đi kèm. Không thay nhãn hồ sơ đủ bằng một ngoại lệ không thể truy vết.

## 10. Thay đổi phiên bản, bổ sung và gửi trùng

### 10.1 Xác định tác động của thay đổi

Một bản sửa tạo ra câu hỏi: những xác nhận nào còn phù hợp? Không phải mọi thay đổi đều bắt buộc ký lại toàn bộ, nhưng không được mặc định giữ mọi xác nhận cũ.

| Thay đổi trong hồ sơ mẫu | Tác động cần đánh giá | Hành động thiết kế mẫu |
|---|---|---|
| Tăng số tiền bảo hiểm | Nội dung quyền lợi đã chấp thuận thay đổi | Tạo phiên bản mới; tạo lại yêu cầu bị tác động |
| Thay người thụ hưởng | Chủ thể và nội dung chỉ định thay đổi | Kiểm tra đúng quy trình chỉ định/thay đổi, thu xác nhận cần thiết |
| Thêm phụ lục điều kiện sau thẩm định | Bộ tài liệu khách hàng cần chấp thuận khác trước | Chặn phát hành từ bản mới khi thiếu chấp thuận tương ứng |
| Sửa lỗi liên hệ không ảnh hưởng nội dung chấp thuận | Cần biết lỗi gì, có làm thay kênh xác nhận không | Áp dụng ma trận tác động đã duyệt; không tự ghi đè bằng chứng |
| Thay người đại diện | Chủ thể hành động và căn cứ khác | Kiểm tra lại căn cứ cho hành vi tiếp theo; giữ sự kiện cũ |
| Đổi tệp quét do mờ nhưng khai báo không đổi | Bằng chứng rõ hơn, có thể vẫn là cùng văn bản giấy | Liên kết lần bổ sung, kiểm tra nội dung và nguồn, không coi tự động là ký mới |

Lưu cả thời điểm khách hàng xác nhận, thời điểm hệ thống nhận và thời điểm nhân viên kết luận. Chúng có thể khác nhau. Không sửa lùi một thời điểm để làm bằng chứng trông phù hợp.

### 10.2 Bổ sung phải đóng đúng thiếu sót

Ví dụ thiếu sót `DEF-006-02` yêu cầu căn cứ đại diện cho bà Lan. Tệp khách hàng gửi thêm lại là bản khai sức khỏe của Minh. Hệ thống tiếp nhận được tệp nhưng không được tự đóng `DEF-006-02` vì “đã có bổ sung”. Nhân viên cần gắn tệp đúng loại hoặc nêu rõ nó không giải quyết thiếu sót này.

Nếu nội dung bổ sung thay câu trả lời đã xác nhận, sinh phiên bản thay đổi và đánh giá lại xác nhận chịu ảnh hưởng. Không chèn trang mới vào bộ đã chốt mà vẫn giữ nguyên định danh bộ tài liệu cũ.

### 10.3 Gửi trùng và phản hồi lặp

Trong thiết kế mẫu, dùng mã sự kiện bên gửi kết hợp mã yêu cầu và phiên bản để nhận biết cùng một sự kiện được gửi lại. Hệ thống có thể ghi nhận lần nhận lại nhưng chỉ áp dụng một lần cho cùng yêu cầu.

Không dùng số điện thoại làm khóa chống trùng toàn bộ. Hai người có thể có thông tin liên hệ chung nhưng vẫn là hai chủ thể; một người có thể có hai yêu cầu hợp lệ trên hai phiên bản. Cùng tên tệp cũng không chứng minh cùng nội dung.

Phản hồi xác nhận cho v1 đến sau khi đã chốt v2 phải được lưu với v1 và đánh giá đúng phạm vi. Nó không tự hoàn tất yêu cầu của v2, kể cả trạng thái kỹ thuật là thành công.

## 11. Ví dụ hoàn chỉnh: có người nộp hộ, đổi quyền lợi và xác nhận đến muộn

### 11.1 Dữ kiện và quy tắc riêng của tình huống

Sản phẩm giả định An Gia 006 là bảo hiểm cá nhân có quyền lợi cho trường hợp chết của người được bảo hiểm trưởng thành. Bộ phận pháp chế của doanh nghiệp giả định đã duyệt ma trận `RULE-SIGN-006/v3` dùng cho tình huống này; không có tranh chấp năng lực hành vi hay quan hệ được khai.

| Đối tượng | Dữ kiện giả định |
|---|---|
| Hồ sơ | `APP-006`, lần đề nghị mới, chưa phát hành |
| Bên mua | Bà Lan, mã `P-LAN`, tự thực hiện các xác nhận thuộc trách nhiệm của mình |
| Người được bảo hiểm | Ông Minh, mã `P-MINH`, người trưởng thành; là người cần thể hiện sự đồng ý theo ma trận tình huống |
| Người thụ hưởng | Bà Chi, mã `P-CHI`, nhận 100% quyền lợi tử vong trong bản đề nghị |
| Người nộp hộ | Ông Tuấn, mã `P-TUAN`; căn cứ `AUTH-01` chỉ cho chuyển, bổ sung tài liệu và nhận thông báo thiếu sót, không cho ký hay đổi nội dung thay Lan hoặc Minh |
| Tư vấn viên | Chị Hạnh, mã `AG-HANH` |
| Bản hồ sơ v1 | Bộ `PACK-006/v1`: đơn yêu cầu, bản khai, danh sách người thụ hưởng, quyền lợi tử vong 1 tỷ đồng |
| Điều chỉnh được đề nghị sau thẩm định | v2 tăng quyền lợi tử vong lên 1,2 tỷ đồng; Chi vẫn 100%; có bảng phí và chấp thuận điều chỉnh riêng |
| Quy tắc chuyển bước | Chỉ gắn nhãn “đủ hồ sơ cho phát hành v2” khi các yêu cầu bắt buộc của v2 đạt; quyết định phát hành và hiệu lực còn thuộc bước riêng |

### 11.2 Chuỗi sự kiện

1. Tuấn tải `PACK-006/v1` lên bằng tài khoản của Tuấn và cung cấp `AUTH-01`.
2. Lan xác nhận phần yêu cầu của mình; Minh xác nhận các mục áp dụng cho Minh trên `PACK-006/v1`; Hạnh hoàn tất phần tư vấn.
3. Nhân viên kiểm tra xác nhận Tuấn chỉ nộp hộ. Kết quả kiểm tra v1 được lưu, không đổi Tuấn thành bên mua hay người được bảo hiểm.
4. Bộ phận thẩm định đưa ra phương án điều chỉnh. Lan chọn đề nghị v2 với quyền lợi 1,2 tỷ; hệ thống chốt `PACK-006/v2` và xác định những yêu cầu bị tác động.
5. Lan hoàn tất chấp thuận điều chỉnh v2. Minh chưa thực hiện xác nhận cho nội dung v2.
6. Nhà cung cấp gửi lại một sự kiện thành công cũ của Minh. Sự kiện mang mã `EVT-M1`, liên kết yêu cầu `SIGN-MINH-v1`, không phải `SIGN-MINH-v2`.
7. Tuấn gửi ảnh chữ ký của Minh từ một trang v1 và đề nghị “lấy chữ ký này cho đủ hồ sơ”.
8. Nhân viên giữ chặn v2, nêu đúng thiếu sót, không ghép ảnh vào tài liệu mới. Minh được hướng dẫn thực hiện xác nhận đúng `PACK-006/v2` qua cơ chế đã duyệt.
9. Khi bằng chứng v2 của Minh được kiểm tra đạt và các yêu cầu liên quan khác không còn thiếu, nhân viên chốt bản bàn giao `HANDOFF-006/v2`.

### 11.3 Kết luận từng bằng chứng

| Bằng chứng/sự kiện | Kết luận trong case | Lý do và tác động |
|---|---|---|
| Tuấn tải bộ hồ sơ | Ghi nhận tiếp nhận hợp lệ trong phạm vi nộp hộ | Không đáp ứng REQ-A hoặc REQ-B thay người khác |
| Lan chấp thuận v1 | Lưu đạt cho đúng yêu cầu v1 | Không tự bao phủ tăng quyền lợi v2 |
| Minh xác nhận v1 | Lưu đạt cho các mục v1 đã trình bày | V2 cần được đánh giá theo nội dung thay đổi |
| `EVT-M1` gửi lặp | Nhận diện sự kiện lặp của v1 | Không tạo lần chấp thuận mới, không đóng thiếu sót v2 |
| Ảnh chữ ký từ trang v1 | Không dùng làm xác nhận cho v2 | Không có hành vi chấp thuận v2 tương ứng |
| Lan xác nhận điều chỉnh v2 | Đạt phần của Lan trong v2 | REQ liên quan Minh vẫn chờ |
| Minh xác nhận đúng v2, kiểm tra đạt | Đạt yêu cầu bị tác động của Minh | Cho phép đóng đúng thiếu sót tương ứng |

Một hồ sơ có thể chứa nhiều bằng chứng đúng nhưng vẫn thiếu một hành vi bắt buộc. Tính đầy đủ được đánh giá trên ma trận của phiên bản cần chuyển bước, không trên tổng số chữ ký hoặc tổng số tệp.

### 11.4 Ba quyết định thiết kế cần giải thích

**Quyết định 1: giữ bản chốt riêng cho v1 và v2.** Nếu chỉ thay nội dung trong cùng tệp, nhân viên sau này sẽ không biết Minh đã nhìn thấy 1 tỷ hay 1,2 tỷ. Dùng bản chốt riêng giúp tái hiện đúng nội dung mà không cần suy đoán từ lịch sử email.

**Quyết định 2: căn cứ đại diện gắn hành vi.** `AUTH-01` giúp xác định Tuấn có thể chuyển hồ sơ; nó không được dùng như một cờ “đại diện hợp lệ” áp dụng toàn bộ. Khi xuất hiện hành vi ký thay hoặc đổi người thụ hưởng, hệ thống không tự mở quyền dựa trên căn cứ chỉ nộp hộ.

**Quyết định 3: bằng chứng được áp dụng theo yêu cầu và phiên bản.** `EVT-M1` là dữ kiện đúng về v1. Không cần xóa nó hoặc đánh dấu giả, nhưng phải ngăn việc áp dụng sang v2. Cách này giữ lịch sử trung thực và không biến phản hồi muộn thành chấp thuận mới.

### 11.5 Bản bàn giao đã hoàn thành

Bảng dưới là sản phẩm đầu ra sau bước 9 của chuỗi sự kiện, không phải bản bàn giao được lập ngay khi Lan xác nhận v2. Các mã bằng chứng và người kiểm tra bổ sung ở đây là nhãn giả lập cho chính kịch bản; chúng không khẳng định có tài liệu hay chữ ký ngoài đời.

| Trường của `HANDOFF-006/v2` | Giá trị được ghi trong tình huống |
|---|---|
| Phiên bản hồ sơ và lần chốt | `APP-006/v2`, revision `r2`; bản bàn giao có mã duy nhất `HANDOFF-006/v2` |
| Bộ tài liệu | `PACK-006/v2`, manifest `MAN-006-v2`: đơn `FORM-006/v2`, bản khai sức khỏe `HEALTH-M/v1` không đổi, chỉ định `BEN-006/v2` ghi Chi 100% và phương án điều chỉnh `ADJUST-006/v2`, bảng phí `PREMIUM-006/v2`, phần cam kết tư vấn `ADVISORY-006/v2` |
| Kiểm tra nội dung chốt | `CHECK-PACK-2`: đủ tài liệu trong `MAN-006-v2`, dấu toàn vẹn của từng tài liệu khớp bản đã trình bày; không có trang bị thay sau xác nhận |
| Chủ thể và vai trò | `P-LAN`: bên mua; `P-MINH`: người được bảo hiểm; `P-CHI`: người thụ hưởng; `P-TUAN`: nộp hộ |
| Căn cứ người nộp | `AUTH-01`, kết luận `CHECK-AUTH-1` đã đạt, chỉ chuyển/bổ sung và nhận thông báo; không có quyền ký hoặc thay đổi nội dung |
| Nội dung quyền lợi đề nghị | Tử vong 1,2 tỷ đồng; Chi 100%, theo bản v2; đây là phương án đề nghị, chưa phải quyền lợi đang hiệu lực |
| Kết quả Lan | `SIGN-LAN-v2` → sự kiện `EVT-L2` → bằng chứng `EV-L2` → kết luận `CHECK-L2` đạt cho REQ-A/REQ-E của Lan trên `PACK-006/v2`, trong phạm vi các mục đã được trình bày rõ khi xác nhận |
| Kết quả Minh | `SIGN-MINH-v2` → `EVT-M2` → `EV-M2` → `CHECK-M2` đạt cho nội dung bị tác động thuộc REQ-B/REQ-E; bản khai sức khỏe v1 không đổi và xác nhận tương ứng được giữ theo ma trận tác động |
| Phần tư vấn | `CHECK-H2` kết luận phần của `AG-HANH` đáp ứng ma trận áp dụng cho bản chốt; không dùng phần này thay xác nhận của Lan hoặc Minh |
| Sự kiện lặp | `EVT-M1` giữ ở `SIGN-MINH-v1`, không áp dụng cho v2; lần nhận lại không tạo một lần đạt mới |
| Thiếu sót | `DEF-M-v2` đóng bằng `CHECK-M2`; danh sách chặn bắt buộc cho bước bàn giao v2 rỗng sau kiểm tra đủ ma trận, không chỉ sau khi nhận tệp |
| Bộ quy tắc | `RULE-SIGN-006/v3`; ma trận tác động giả lập `IMPACT-006/v2` xác định phần thay đổi cần xác nhận lại và phần sức khỏe không đổi được giữ |
| Người kết luận và điểm nhận | `NV-KT01`, người kiểm tra được phân quyền trong kịch bản; điểm nhận là bộ phận xem xét phát hành, không phải hệ thống tự kích hoạt bảo vệ |
| Phạm vi kết luận | Đủ hồ sơ cho bước xem xét phát hành `APP-006/v2@r2`; không phải xác nhận hợp đồng đã hiệu lực |

Ngay trước khi ghi nhận bàn giao, cơ chế kiểm soát phải đối chiếu lại rằng phiên bản, revision, manifest và ma trận áp dụng vẫn đúng bộ vừa được kết luận. Nếu một người khác đã chốt v3 hoặc sửa bản đang xét trong lúc kiểm tra, không xuất kết luận “đủ” cho nội dung mới từ bằng chứng của v2; giữ lịch sử v2, đánh giá tác động và lập bản bàn giao đúng phiên bản tiếp theo. Đây là điều kiện nghiệp vụ cần nghiệm thu, không buộc dự án dùng một giải pháp kỹ thuật khóa cụ thể.

### 11.6 Nhánh ngoại lệ

- **Minh phủ nhận đã thực hiện xác nhận v1:** mở hồ sơ xem xét bằng chứng, bảo toàn dữ liệu và chặn bước bị ảnh hưởng theo quy trình. Không xóa lịch sử hoặc ép Minh xác nhận lại để coi tranh chấp cũ đã được giải quyết.
- **Căn cứ của Tuấn không kiểm tra được:** vẫn lưu việc tài liệu đã đến, nhưng không trao quyền xem chi tiết hoặc thay đổi nội dung vượt mức đã xác minh. Yêu cầu đúng căn cứ hoặc chuyển kênh thích hợp.
- **Dịch vụ xác minh v2 bị gián đoạn:** yêu cầu ở trạng thái chờ kiểm tra, có cơ chế thử lại; không đánh dấu Minh chưa đồng ý và cũng không tự cho đạt.
- **Minh không chọn v2:** v2 không đủ điều kiện chuyển bước theo cấu hình mẫu. Nếu khách hàng muốn quay lại phương án cũ, xử lý thành quyết định nghiệp vụ có kiểm tra hiệu lực và quy trình phù hợp, không tự khôi phục mọi trạng thái v1.

### 11.7 Tiêu chí nghiệm thu mẫu

| Mã | Given: điều kiện | When: hành động | Then: kết quả |
|---|---|---|---|
| AC-01 | Tuấn chỉ có quyền chuyển tài liệu | Tuấn bấm chức năng ký thay Minh | Không hoàn tất yêu cầu Minh; hiển thị lý do thiếu quyền, ghi nhận sự kiện |
| AC-02 | Minh đã đạt v1, v2 tăng số tiền bảo hiểm | Chốt v2 | Tạo yêu cầu bị tác động cho v2; không tự sao trạng thái đạt của v1 |
| AC-03 | `EVT-M1` thuộc v1 đã áp dụng | Nhận lại cùng sự kiện | Không áp dụng lần hai và không đóng thiếu sót v2 |
| AC-04 | Lan đạt v2, Minh còn chờ | Nhân viên xin bàn giao đầy đủ để phát hành | Chặn với danh sách yêu cầu còn thiếu, không hiển thị “đủ hồ sơ” |
| AC-05 | Có bằng chứng mới đúng v2, dịch vụ kiểm tra chưa trả kết quả | Nhân viên xem tiến độ | Hiển thị chờ kiểm tra, không gán từ chối hoặc đạt |
| AC-06 | Các yêu cầu bắt buộc v2 đã đạt | Chốt bàn giao | Lưu `HANDOFF-006/v2` cùng quy tắc, bằng chứng và phạm vi bước được phép |
| AC-07 | Hồ sơ chỉ vừa được bàn giao | Khách hàng xem trạng thái | Không hiển thị “đã được bảo hiểm” chỉ từ kết quả kiểm tra chữ ký |
| AC-08 | Các xác nhận đã kiểm tra thuộc v2 revision r2 nhưng một thay đổi mới vừa được chốt | Hệ thống ghi nhận bàn giao | Không gắn kết luận đủ của v2 cho bản mới; giữ dấu vết v2 và yêu cầu đánh giá lại phần chịu tác động |

## 12. Nối với thay đổi hợp đồng và giải quyết quyền lợi

Chuỗi truy vết không dừng ở lúc kiểm tra hồ sơ. Bản bàn giao giúp bước phát hành lấy đúng nội dung đã được chấp thuận. Tuy vậy, khi đã có hợp đồng, một tài liệu vừa nộp không tự trở thành sửa đổi có hiệu lực.

Trong sản phẩm sức khỏe giả định khác, hợp đồng `POL-S006` có:

- Phiên bản A hiệu lực từ 01/01: hạn mức nội trú năm 100 triệu đồng, khấu trừ 2 triệu cho mỗi yêu cầu độc lập.
- Phiên bản B tăng hạn mức lên 150 triệu, hiệu lực từ 01/07 theo phụ lục đã hoàn tất đúng quy trình.
- Sự kiện điều trị phát sinh ngày 20/06; ngày 05/07 khách hàng bổ sung chứng từ và giấy tờ người đại diện.

Ngày nộp bổ sung không làm sự kiện 20/06 chuyển sang phiên bản B. Bộ phận giải quyết quyền lợi phải xác định phạm vi, khấu trừ, giới hạn và số còn lại theo phiên bản có hiệu lực tại ngày sự kiện, cùng các điều kiện sản phẩm. Chữ ký đúng của người bổ sung giúp kiểm tra tư cách thực hiện; nó không tự tăng quyền lợi hoặc làm khoản chi phí thành được bảo hiểm.

Nếu sản phẩm mẫu quy định chi trả bằng chi phí đủ điều kiện sau khấu trừ, trong hạn mức còn lại, và trước hồ sơ đang xét đã sử dụng 70 triệu của hạn mức 100 triệu, thì số còn lại là 30 triệu. Với chi phí đủ điều kiện 40 triệu cho một yêu cầu độc lập, phép tính minh họa là `min(40 - 2, 30) = 30` triệu. Không dùng mức 150 triệu chỉ vì hồ sơ được bổ sung vào tháng 7.

Đối với cùng một yêu cầu, chứng từ bổ sung không tạo một yêu cầu mới để áp dụng lại khấu trừ hoặc giữ thêm hạn mức. Hai yêu cầu độc lập dùng chung hạn mức năm phải đi qua sổ theo dõi chung và thứ tự xử lý được sản phẩm quy định; không để hai nhân viên cùng chi dựa trên số dư cũ.

Tình huống này chỉ minh họa điểm nối giữa tư cách hồ sơ và quyền lợi, không mở rộng kiểm tra chữ ký thành quyền quyết định bồi thường.

## 13. Phân quyền, màn hình và thông báo thiếu sót

Màn hình nên hiển thị vấn đề theo yêu cầu, không theo một màu trạng thái chung:

| Nội dung trên màn hình kiểm tra | Ví dụ hữu ích |
|---|---|
| Phiên bản đang xin chuyển bước | `APP-006/v2`, không chỉ `APP-006` |
| Người cần xác nhận | Minh, vai trò người được bảo hiểm |
| Nội dung cần xác nhận | Điều chỉnh quyền lợi từ 1 tỷ lên 1,2 tỷ, bộ `PACK-006/v2` |
| Tình trạng | Chờ xác nhận đúng phiên bản |
| Bằng chứng đang có | Có bằng chứng v1, không áp dụng tự động cho v2 |
| Hành động hợp lệ tiếp theo | Gửi yêu cầu xác nhận đúng chủ thể qua kênh đã duyệt |
| Hạn chế | Người nộp hộ không có quyền ký thay |

Thông báo không nên viết “chữ ký sai” nếu thực tế là thiếu liên kết phiên bản. Một thông báo mẫu rõ hơn:

> Hồ sơ APP-006/v2 còn thiếu xác nhận của ông Minh đối với bộ tài liệu PACK-006/v2. Bằng chứng hiện có thuộc v1, chưa đáp ứng nội dung điều chỉnh. Người nộp hộ có thể chuyển tài liệu, không thực hiện xác nhận thay theo căn cứ đang lưu.

Nếu gửi thông báo cho người nộp hộ, chỉ đưa nội dung họ được phép biết. Không gửi toàn bộ bản khai sức khỏe hoặc hình ảnh giấy tờ định danh chỉ vì họ đã chuyển một tệp. Nội dung chi tiết có thể được dẫn đến kênh được kiểm soát dành cho đúng chủ thể.

Nhật ký phải ghi được ai xem, tải hoặc thay đổi kết luận ở phạm vi cần kiểm soát. Quyền sửa kết luận không đồng nghĩa quyền sửa nội dung chấp thuận của khách hàng. Trường hợp cần điều chỉnh kết luận, lưu bản mới và lý do, không âm thầm ghi đè bản cũ.

## 14. Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả nghiệp vụ | Cách sửa trong đặc tả |
|---|---|---|
| Dùng một cờ “đã ký” cho cả hồ sơ | Không biết thiếu hành vi của ai | Theo dõi từng yêu cầu theo chủ thể, mục đích và phiên bản |
| Đồng nhất người nộp với bên mua | Nộp hộ trở thành quyết định thay | Lưu hai vai trò riêng và phạm vi được phép |
| Người trả phí được coi là người chấp thuận | Bỏ sót chủ thể cần thể hiện ý chí | Đối soát thanh toán riêng với kiểm tra chấp thuận |
| Thấy chữ ký thì bỏ qua căn cứ đại diện | Đúng hình nhưng sai quyền | Kiểm tra căn cứ, hành vi và thời điểm |
| Ký v1 được sao sang v2 | Nội dung mới chưa được chấp thuận | Lập ma trận tác động và tạo yêu cầu thay thế |
| Gộp đồng ý tiếp thị với yêu cầu tham gia | Không rõ ý chí từng mục đích | Tách lựa chọn theo mục đích và quy tắc đã duyệt |
| OTP thành công được gọi là chữ ký số | Sai mô tả pháp lý và kỹ thuật | Ghi đúng cơ chế, kiểm tra theo giao dịch được chấp nhận |
| Gửi bổ sung bất kỳ là đóng thiếu sót | Thiếu căn cứ vẫn được cho qua | Liên kết tài liệu với đúng thiếu sót và kiểm tra lại |
| Phản hồi gửi lặp làm tăng số lần đạt | Lịch sử sai hoặc hoàn tất yêu cầu khác | Chống áp dụng lặp theo mã sự kiện và đúng yêu cầu |
| Dịch vụ lỗi được gán khách hàng từ chối | Báo cáo và trải nghiệm sai | Có trạng thái chưa xác định/chờ kiểm tra |
| Nhân viên ghép ảnh chữ ký vào bản mới | Mất bằng chứng về nội dung thực sự đã được chấp thuận | Giữ nguyên tài liệu và lấy xác nhận đúng quy trình |
| Đủ hồ sơ được hiển thị đã có bảo hiểm | Khách hàng hiểu sai phạm vi bảo vệ | Phân biệt tiếp nhận, thẩm định, phát hành và hiệu lực |
| Dùng ngày bổ sung để chọn điều khoản | Tính sai quyền lợi sự kiện trước thay đổi | Chọn phiên bản hiệu lực tại ngày sự kiện và truy vết phụ lục |

## 15. Bài thực hành

Các bài dưới đây độc lập. Không cộng sự kiện, hạn mức hoặc bằng chứng của bài này sang bài khác.

### Bài 1: Ai đã thực hiện việc gì?

**Dữ kiện:** Hồ sơ cá nhân `EX-01` có bên mua An, người được bảo hiểm Bình, người thụ hưởng Cúc. Dũng có văn bản đã được kiểm tra, chỉ cho chuyển hồ sơ và nhận thông báo thiếu sót. Dũng tải tệp lên; An xác nhận đơn yêu cầu; Bình chưa xác nhận mục áp dụng cho Bình. Cấu hình sản phẩm của bài bắt buộc có xác nhận riêng của An và Bình trước bàn giao đầy đủ.

**Yêu cầu:** Lập bảng bốn người–vai trò–hành vi đã có; kết luận có thể bàn giao đầy đủ không; viết thông báo thiếu sót không dùng câu “khách hàng chưa ký” chung chung.

<details>
<summary>Gợi ý tự đối chiếu bài 1</summary>

| Người | Vai trò | Hành vi đã có hoặc còn thiếu |
|---|---|---|
| An | Bên mua | Đã xác nhận phần đơn yêu cầu của An |
| Bình | Người được bảo hiểm | Chưa có xác nhận bắt buộc của Bình |
| Cúc | Người thụ hưởng | Được nêu trong hồ sơ; không có dữ kiện về quyền ký thay người khác |
| Dũng | Nộp hộ trong phạm vi đã kiểm tra | Đã chuyển tệp, không đáp ứng yêu cầu của Bình |

Chưa đủ điều kiện bàn giao đầy đủ. Thông báo mẫu: “EX-01 còn thiếu xác nhận của Bình cho nội dung bắt buộc thuộc vai trò người được bảo hiểm. Xác nhận của An và lần chuyển tệp của Dũng đã được ghi nhận riêng; không thay thế yêu cầu này.” Không yêu cầu Cúc ký nếu ma trận bài không đặt yêu cầu đó.

</details>

### Bài 2: Xác nhận đúng nhưng sai phiên bản

**Dữ kiện:** Hồ sơ `EX-02/v1` có quyền lợi 500 triệu, người thụ hưởng Hòa 100%; cả hai chủ thể bắt buộc đã xác nhận đúng v1. Bản v2 tăng quyền lợi lên 700 triệu và thay người thụ hưởng thành Khang 100%. Theo ma trận được duyệt của bài, hai chủ thể đều phải xác nhận các thay đổi này. Chỉ bên mua đã xác nhận v2. Có một phản hồi thành công gửi lại từ yêu cầu cũ của người được bảo hiểm cho v1.

**Yêu cầu:** Chỉ ra yêu cầu còn thiếu, cách lưu phản hồi đến lại và hai điều kiện phải kiểm tra trước khi cho v2 đi tiếp.

<details>
<summary>Gợi ý tự đối chiếu bài 2</summary>

- Còn thiếu chấp thuận của người được bảo hiểm đối với nội dung v2 theo đúng ma trận bài.
- Phản hồi cũ được lưu ở yêu cầu v1; nhận diện gửi lại nếu cùng mã sự kiện. Không chuyển nó sang v2 và không gọi đó là bằng chứng giả chỉ vì nó không đáp ứng v2.
- Trước chuyển bước, kiểm tra các yêu cầu bắt buộc v2 có bằng chứng đúng chủ thể, đúng nội dung và được kết luận đạt; đồng thời bộ hồ sơ bàn giao phải là bản v2 đã chốt, không phải bản đã bị sửa sau xác nhận.
- Lưu lịch sử v1 để truy nguyên, không xóa nhằm làm danh sách gọn hơn.

</details>

### Bài 3: Bổ sung và tư cách đại diện

**Dữ kiện:** Công ty mẫu Sao Mai là bên mua của hồ sơ `EX-03`. Nhân viên Hà được giao chuyển hồ sơ. Tệp `AUTH-X` chỉ thể hiện quyền chuyển tài liệu, không thể hiện quyền ký thay công ty. Khi bị yêu cầu bổ sung căn cứ cho người ký, Hà gửi thêm bản quét rõ hơn của đơn có chữ ký của Hà. Quy trình bài chỉ cho bàn giao đầy đủ khi căn cứ cho hành vi ký đã được kiểm tra đạt.

**Yêu cầu:** Phân biệt lỗi chất lượng ảnh với thiếu căn cứ đại diện; xác định thiếu sót đã được đóng chưa; nêu dữ liệu tối thiểu cần làm rõ tiếp mà không tự yêu cầu tài liệu ngoài phạm vi.

<details>
<summary>Gợi ý tự đối chiếu bài 3</summary>

Ảnh rõ hơn chỉ giải quyết khả năng đọc tài liệu. Nó chưa bổ sung căn cứ để Hà ký nhân danh công ty. Thiếu sót về căn cứ ký chưa được đóng.

Cần làm rõ chủ thể có quyền ký cho Sao Mai, căn cứ và phạm vi đối với đúng hành vi/hồ sơ, thời điểm áp dụng và trạng thái kiểm tra của căn cứ đó theo danh mục được quy trình chấp nhận. Không tự kết luận Hà giả mạo hoặc hợp đồng vô hiệu; chuyển phần chưa rõ cho người có thẩm quyền. Không coi chức danh hoặc việc Hà đã gửi tài liệu nhiều lần là đủ quyền ký.

</details>

### Bài 4: Kết quả kỹ thuật không phải kết luận đầy đủ

**Dữ kiện:** Yêu cầu `SIG-44` dành cho Phương, bộ `PACK-44/v3`. Ba thông điệp đến: A liên kết đúng yêu cầu nhưng dịch vụ tạm chưa xác minh được; B báo thành công nhưng thuộc `SIG-43`, bộ v2; C báo thành công cho `SIG-44`, bộ v3, song bản ghi người thực hiện là một người hỗ trợ chưa có căn cứ đại diện cho hành vi này. Cấu hình bài yêu cầu cả ba lớp kỹ thuật, tư cách và phạm vi đều đạt.

**Yêu cầu:** Kết luận có thông điệp nào đủ đóng `SIG-44` không; ghi trạng thái/lý do cho A, B, C; viết một tiêu chí Given–When–Then ngăn “thành công kỹ thuật” tự hoàn tất.

<details>
<summary>Gợi ý tự đối chiếu bài 4</summary>

Không thông điệp nào đủ để đóng `SIG-44`:

- A: chờ kiểm tra/chưa xác định; không gán từ chối.
- B: lưu đúng `SIG-43` và v2; không đáp ứng v3.
- C: dữ kiện kỹ thuật có thể thành công nhưng chưa chứng minh tư cách cho hành vi, nên chuyển xem xét/cần bổ sung theo quy trình, không cho đạt đầy đủ.

AC mẫu: Given bằng chứng kỹ thuật thành công cho đúng bộ v3 nhưng chủ thể thực hiện không phải Phương và chưa có căn cứ đại diện phù hợp, When hệ thống đánh giá yêu cầu `SIG-44`, Then yêu cầu không được đánh dấu đạt; lý do thiếu tư cách và đường xử lý được ghi lại.

</details>

### Bài 5: Thiết kế bản bàn giao và điểm nối quyền lợi

**Dữ kiện độc lập:** Hồ sơ thay đổi của hợp đồng sức khỏe giả định `EX-05` có phiên bản A hiệu lực từ 01/01, hạn mức nội trú năm 80 triệu, khấu trừ 1 triệu cho mỗi yêu cầu độc lập. Phiên bản B tăng hạn mức lên 120 triệu, chỉ hiệu lực từ 01/09 sau khi hoàn tất quy trình. Sự kiện thuộc một yêu cầu độc lập xảy ra 25/08, chi phí đủ điều kiện 25 triệu; trước yêu cầu này, năm đó đã sử dụng 65 triệu. Ngày 03/09, người nộp hộ gửi thêm chứng từ cho chính yêu cầu 25/08. Căn cứ đã kiểm tra của người này chỉ cho bổ sung tài liệu. Quy tắc chi trả mẫu là chi phí đủ điều kiện trừ khấu trừ, không vượt số hạn mức còn lại; không có điều kiện khác trong bài. Cùng lúc xuất hiện một bản gửi lặp của chính chứng từ bổ sung đó.

Quy ước mã riêng cho bài: yêu cầu gốc `CL-05`, lần bổ sung `SUP-05`, tài liệu `DOC-05`, sự kiện gửi `EVT-S05`; bản gửi lặp giữ nguyên các mã này. Hai nhân viên cùng đang xem revision `r7` của bản xử lý, nhưng một người có thể cập nhật sang `r8` trước lúc người còn lại chốt kết quả. Đây vẫn là cùng yêu cầu `CL-05`, không phải hai sự kiện bảo hiểm độc lập.

**Yêu cầu:** Thiết kế và điền một bản bàn giao bổ sung tối thiểu 8 trường từ dữ kiện; chỗ chưa có kết quả kiểm tra phải ghi rõ chờ kiểm tra, không tự điền đạt. Nêu phiên bản dùng cho sự kiện và tính số chi trả tối đa trong dữ kiện; viết ba AC để không cấp quyền thay đổi hợp đồng cho người nộp hộ, không tạo yêu cầu/giữ hạn mức thứ hai vì bản gửi lặp và không chốt kết quả từ revision cũ sau cập nhật đồng thời.

<details>
<summary>Gợi ý tự đối chiếu bài 5</summary>

Tám trường hợp lý gồm: mã hợp đồng/yêu cầu gốc; phiên bản hợp đồng gắn ngày sự kiện; mã lần bổ sung; người nộp và tư cách; căn cứ cùng phạm vi đã kiểm tra; tài liệu và dấu toàn vẹn; thiếu sót được giải quyết cùng kết quả kiểm tra; mã liên kết đến bản bàn giao và sổ theo dõi hạn mức của yêu cầu gốc. Có thể tách thêm trường khi triển khai, nhưng không thiếu liên kết cốt lõi.

Một bản điền được từ đầu vào là:

| Trường bàn giao | Giá trị mẫu có căn cứ trong đề |
|---|---|
| Hợp đồng và yêu cầu gốc | `EX-05` / `CL-05` |
| Ngày sự kiện và phiên bản hợp đồng | 25/08, phiên bản A; B chưa hiệu lực tại ngày đó |
| Lần bổ sung và sự kiện gửi | `SUP-05` / `EVT-S05`; lần nhận lặp không sinh lần bổ sung nghiệp vụ mới |
| Người nộp và phạm vi | Người nộp hộ có căn cứ đã kiểm tra, chỉ bổ sung tài liệu; đề chưa cho danh tính cụ thể nên không tự đặt tên |
| Tài liệu và toàn vẹn | `DOC-05`; chưa có kết quả đối chiếu nội dung/dấu toàn vẹn trong đề, ghi chờ kiểm tra |
| Thiếu sót được giải quyết | Chưa có mã và kết quả đối chiếu thiếu sót, ghi chờ người có thẩm quyền xác nhận; không đóng chỉ từ sự kiện nhận |
| Liên kết quyền lợi và hạn mức | `CL-05`, hạn mức năm phiên bản A; 15 triệu là trần tính toán từ dữ kiện, chưa phải lệnh trả tiền |
| Revision xử lý và điểm chốt | Đã đọc `r7`; phải kiểm tra lại revision hiện hành trước khi chốt, không ghi đè `r8` |

Bản trên đủ để chuyển phần việc kiểm tra bổ sung theo phạm vi được phép, chưa chứng minh đã hoàn tất xét chi trả. Không tự tạo mã căn cứ đại diện hay kết quả kiểm tra tài liệu mà đề chưa cung cấp.

Sự kiện 25/08 thuộc A, không phải B. Hạn mức còn lại là `80 - 65 = 15` triệu. Chi phí sau khấu trừ là `25 - 1 = 24` triệu. Số chi trả tối đa theo giả định là `min(24, 15) = 15` triệu. Ngày bổ sung 03/09 không đổi ngày sự kiện; chứng từ bổ sung cho cùng yêu cầu không làm phát sinh khấu trừ lần hai.

Ba AC mẫu:

1. Given người nộp chỉ có quyền bổ sung tài liệu, When họ yêu cầu đổi quyền lợi hoặc xác nhận thay chủ thể cần thiết, Then hệ thống không thực hiện thay đổi đó; giữ đúng phạm vi và hướng dẫn thủ tục riêng.
2. Given một lần bổ sung đã liên kết yêu cầu gốc và mã sự kiện đã được áp dụng, When nhận lại cùng bản gửi, Then không sinh yêu cầu quyền lợi hoặc bút toán giữ hạn mức mới; có thể lưu dấu nhận lặp để truy vết.
3. Given nhân viên đang dựa trên revision `r7` nhưng bản xử lý đã là `r8`, When họ chốt bản bàn giao hoặc cập nhật hạn mức cho `CL-05`, Then hệ thống không áp dụng kết quả cũ; yêu cầu đọc lại trạng thái hiện hành và kiểm tra xung đột, đồng thời không tạo một lần giữ hạn mức mới cho cùng yêu cầu.

Nếu có nhiều yêu cầu độc lập cùng dùng hạn mức năm, phép tính số dư và cập nhật phải qua cơ chế dùng chung nhất quán. Không cho từng màn hình tự quyết định từ số dư đã đọc trước đó.

</details>

## 16. Câu hỏi tự kiểm tra

1. Vì sao người có tài khoản tải hồ sơ lên chưa chắc là người có quyền ký yêu cầu?
2. Một người đồng thời là bên mua và người được bảo hiểm có làm mất nhu cầu phân tách mục đích chấp thuận không?
3. Bằng chứng kỹ thuật thành công còn phải gắn với những đối tượng nào trước khi dùng kết luận nghiệp vụ?
4. Tại sao không nên dùng trạng thái “gian lận” cho tài liệu mờ hoặc chữ ký nhìn khác?
5. Khi tăng quyền lợi sau thẩm định, vì sao không mặc định sao mọi xác nhận cũ?
6. Một căn cứ đại diện hợp lệ cho nộp tài liệu có tự cho phép thay người thụ hưởng không?
7. Kiểm tra chữ ký đạt có đủ để thông báo hợp đồng đang bảo vệ khách hàng chưa?
8. Tại sao bổ sung hồ sơ sau khi có phụ lục mới không tự làm sự kiện cũ hưởng hạn mức mới?

<details>
<summary>Gợi ý trả lời câu hỏi tự kiểm tra</summary>

1. Tài khoản cho biết kênh hoặc người thao tác; quyền ký còn phụ thuộc vai trò, căn cứ, phạm vi và giao dịch đang thực hiện.
2. Không. Một người có thể đáp ứng nhiều vai trò nhưng cần biết họ đã chấp thuận nội dung nào; cơ chế bao phủ nhiều mục phải minh bạch và được duyệt.
3. Phải đúng yêu cầu, chủ thể/tư cách, mục đích, bộ tài liệu và phiên bản; sau đó mới đối chiếu các điều kiện áp dụng để kết luận.
4. Đó là dữ kiện chưa đủ để kiểm tra hoặc dấu hiệu cần xác minh. Không tự biến nghi vấn thành kết luận về ý chí hay hành vi gian dối.
5. Nội dung được chấp thuận đã thay đổi. Cần ma trận tác động và thu xác nhận lại đối với yêu cầu bị ảnh hưởng, giữ lịch sử phần còn phù hợp.
6. Không. Phải đối chiếu phạm vi cho đúng hành vi và các yêu cầu của quy trình/sản phẩm; khi chưa rõ thì chuyển xem xét.
7. Chưa. Đó là kết quả của một phần quy trình; thẩm định, phát hành, điều kiện và thời điểm hiệu lực phải được xác định riêng.
8. Quyền lợi phải đối chiếu với phiên bản hiệu lực tại ngày xảy ra sự kiện và điều kiện liên quan. Ngày gửi bổ sung là sự kiện xử lý hồ sơ, không tự thay đổi phạm vi bảo hiểm trong quá khứ.

</details>

## 17. Checklist nghiệm thu đặc tả

- [ ] Đã phân biệt bên mua, người được bảo hiểm, người thụ hưởng và người nộp.
- [ ] Vai trò có liên kết đến đúng chủ thể, không suy từ số điện thoại chung.
- [ ] Có ma trận hành vi–chủ thể–nội dung–cách xác nhận áp dụng cho từng nhánh.
- [ ] Tư cách đại diện có căn cứ, phạm vi, thời điểm và trạng thái kiểm tra.
- [ ] Đã phân biệt nộp hộ, ký thay, chấp thuận điều chỉnh và thay người thụ hưởng.
- [ ] Mục đích xác nhận được tách đủ rõ; không dùng một cờ đồng ý chung.
- [ ] Bộ tài liệu chốt có mã, phiên bản, danh mục và dấu kiểm tra toàn vẹn.
- [ ] Lần xác nhận liên kết đúng chủ thể, yêu cầu, mục đích và phiên bản.
- [ ] Kết quả kỹ thuật được tách khỏi kết quả tư cách và kết luận nghiệp vụ.
- [ ] Có nhánh chưa xác định khi dịch vụ kiểm tra gián đoạn.
- [ ] Thay đổi nội dung kích hoạt đánh giá tác động, không sao trạng thái cũ vô điều kiện.
- [ ] Tài liệu bổ sung đóng đúng thiếu sót sau kiểm tra, không chỉ vì đã tải lên.
- [ ] Bản gửi trùng/phản hồi đến muộn không hoàn tất nhầm yêu cầu khác.
- [ ] Tài liệu mờ hoặc nghi vấn có cách xác minh, không tự gán gian lận.
- [ ] Có kết luận kiểm tra và bản bàn giao cùng quy tắc áp dụng, bằng chứng và người kết luận.
- [ ] Không lưu mã xác thực thô hoặc phát tán dữ liệu ngoài phạm vi được phép.
- [ ] Thông báo đủ hồ sơ không bị nhầm với thông báo hợp đồng có hiệu lực.
- [ ] Phiên bản hợp đồng tại ngày sự kiện được giữ để xử lý quyền lợi sau này.
- [ ] Chứng từ bổ sung/trùng không tạo quyền lợi mới hoặc tiêu hao hạn mức lặp.
- [ ] Có tiêu chí nghiệm thu cho luồng đạt, thiếu tư cách, sai phiên bản và sự cố kỹ thuật.

## 18. Tài liệu tham khảo

1. [Văn phòng Quốc hội, Văn bản hợp nhất 31/VBHN-VPQH ngày 13/03/2026: Luật Kinh doanh bảo hiểm](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/31-vbhn-vpqh.pdf). Đọc đầy đủ các điều liên quan đến loại hợp đồng và hành vi đang phân tích; bài tập không thay thế việc đối chiếu trường hợp áp dụng.
2. [Quốc hội, Bộ luật Dân sự 91/2015/QH13](https://datafiles.chinhphu.vn/cpp/files/vbpq/2016/01/91.signed.pdf). Nguồn đối chiếu về đại diện, phạm vi và thời hạn; không suy quyền đại diện chỉ từ quan hệ cá nhân hoặc chức danh.
3. [Quốc hội, Luật Giao dịch điện tử 20/2023/QH15](https://datafiles.chinhphu.vn/cpp/files/vbpq/2023/8/luat20-2023-qh15..pdf). Đối chiếu loại cơ chế điện tử, điều kiện và giá trị pháp lý tương ứng; không đồng nhất OTP, chữ ký điện tử và chữ ký số.
4. [Prudential Việt Nam, Hồ sơ yêu cầu bảo hiểm nhân thọ V.07/2025](https://www.prudential.com.vn/content/dam/prudential-aem-lbu/pva/vi_VN/pdf/bieu-mau/hsycbhnt-mau-15.pdf). Chỉ dùng như một ví dụ biểu mẫu có các phần xác nhận khác nhau, không dùng làm quy trình chung cho doanh nghiệp khác.
