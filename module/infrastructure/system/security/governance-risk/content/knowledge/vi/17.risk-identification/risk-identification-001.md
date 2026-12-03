# Xác định risk source

## Mục tiêu bài học

Sau bài học, người học có thể:

- Giải thích được risk source (nguồn rủi ro) và vai trò của nó trong nhận diện rủi ro an toàn thông tin.
- Phân biệt nguồn rủi ro với threat, vulnerability, risk event, consequence và control.
- Xác định nguồn rủi ro bên trong, bên ngoài và các nguồn phát sinh từ sự phụ thuộc giữa tổ chức với bên thứ ba.
- Sử dụng các góc nhìn về tài sản, quy trình, mục tiêu và kịch bản để tìm nguồn rủi ro có căn cứ.
- Ghi nhận nguồn rủi ro thành thông tin có thể kiểm tra, liên kết với sự kiện và mục tiêu chịu ảnh hưởng.

## 1. Risk source là gì?

**Risk source (nguồn rủi ro) là yếu tố mà bản thân nó hoặc khi kết hợp với yếu tố khác có khả năng làm phát sinh rủi ro.** Nguồn rủi ro có thể là con người, tổ chức, quy trình, hệ thống, công nghệ, dữ liệu, điều kiện môi trường hoặc một mối quan hệ phụ thuộc. Nguồn có thể hữu hình, chẳng hạn máy chủ và thiết bị lưu trữ, hoặc vô hình, chẳng hạn kiến thức, uy tín, quyền truy cập và sự phụ thuộc vào một nhà cung cấp.

Trong quản trị rủi ro an toàn thông tin, xác định nguồn rủi ro giúp trả lời câu hỏi: **Yếu tố nào trong hoặc ngoài tổ chức có thể tạo ra sự không chắc chắn ảnh hưởng đến mục tiêu bảo vệ thông tin và duy trì hoạt động?** Mục tiêu có thể liên quan đến tính bảo mật, tính toàn vẹn, tính sẵn sàng, tuân thủ, khả năng phục hồi, niềm tin của khách hàng hoặc việc cung cấp dịch vụ.

Ví dụ về các nguồn rủi ro:

- Một tài khoản quản trị có quyền truy cập rộng và được dùng chung.
- Một quy trình phê duyệt thay đổi không yêu cầu kiểm tra độc lập.
- Một nền tảng đám mây là điểm phụ thuộc duy nhất của dịch vụ quan trọng.
- Một nhà cung cấp xử lý dữ liệu khách hàng nhưng tổ chức chưa có cơ chế giám sát phù hợp.
- Một khu vực đặt thiết bị có nguy cơ ngập nước hoặc mất điện kéo dài.
- Một hệ thống cũ không còn được nhà sản xuất hỗ trợ cập nhật bảo mật.

Các ví dụ trên là những yếu tố có thể tạo điều kiện cho nhiều kịch bản khác nhau. Chúng chưa tự động cho biết rủi ro cao hay thấp. Mức rủi ro còn phụ thuộc vào sự kiện có thể xảy ra, tài sản và mục tiêu bị ảnh hưởng, khả năng xảy ra, hậu quả cũng như hiệu lực của các biện pháp kiểm soát.

## 2. Phân biệt nguồn rủi ro với các khái niệm liên quan

Trong quá trình nhận diện, các khái niệm thường được ghi cùng một dòng nên dễ bị nhầm lẫn. Hãy tách chúng theo vai trò trong kịch bản:

| Khái niệm | Ý nghĩa | Ví dụ trong hệ thống nhân sự |
|---|---|---|
| Risk source — nguồn rủi ro | Yếu tố có khả năng làm phát sinh rủi ro, riêng lẻ hoặc kết hợp với yếu tố khác. | Tài khoản quản trị có quyền rộng; nhà cung cấp dịch vụ xác thực. |
| Threat source — nguồn đe dọa | Tác nhân hoặc nguồn có khả năng khởi phát một hành động hay sự kiện đe dọa. | Kẻ lừa đảo tìm cách đánh cắp thông tin đăng nhập; mã độc tống tiền. |
| Threat — mối đe dọa | Mối đe dọa hoặc sự kiện có khả năng gây tác động bất lợi. | Kẻ tấn công sử dụng thông tin đăng nhập bị đánh cắp để truy cập cổng nhân sự. |
| Vulnerability — điểm yếu | Điểm yếu có thể bị khai thác hoặc làm hậu quả nghiêm trọng hơn. | Tài khoản chưa bật xác thực đa yếu tố; cảnh báo đăng nhập bất thường chưa được theo dõi. |
| Risk event — sự kiện rủi ro | Điều có thể xảy ra và làm thay đổi tình trạng của mục tiêu. | Tài khoản quản trị bị chiếm quyền và dữ liệu bị truy cập trái phép. |
| Consequence — hậu quả | Ảnh hưởng của sự kiện đối với tài sản, dịch vụ hoặc mục tiêu. | Lộ dữ liệu cá nhân, gián đoạn công việc nhân sự, phát sinh chi phí xử lý. |
| Control — biện pháp kiểm soát | Biện pháp duy trì hoặc điều chỉnh rủi ro. | Xác thực đa yếu tố, rà soát quyền, giám sát nhật ký và quy trình ứng phó. |

**Nguồn rủi ro rộng hơn nguồn đe dọa.** Kẻ tấn công là một nguồn đe dọa có thể khởi phát hành động. Tuy nhiên, rủi ro còn có thể bắt nguồn từ lỗi vận hành, thay đổi công nghệ, phụ thuộc nhà cung cấp, thiên tai hoặc thiếu năng lực phục hồi. Những nguồn này không nhất thiết là một tác nhân cố ý tấn công.

**Điểm yếu có thể là một nguồn rủi ro trong một phân tích, đồng thời là điều kiện khiến nguồn khác tạo ra sự kiện.** Chẳng hạn, cấu hình lưu trữ sai có thể được ghi nhận như một nguồn hoặc điều kiện rủi ro. Khi phân tích kịch bản cụ thể, cấu hình đó là vulnerability có thể bị một tác nhân bên ngoài khai thác. Cách ghi nhận cần nhất quán với phương pháp của tổ chức và phải làm rõ vai trò của yếu tố trong kịch bản.

Không nên coi danh sách tài sản là danh sách nguồn rủi ro. Máy chủ, dữ liệu và ứng dụng là tài sản cần bảo vệ; chúng có thể đồng thời là nơi phát sinh rủi ro khi có lỗi, cấu hình yếu, hỏng hóc hoặc phụ thuộc không phù hợp. Hãy mô tả yếu tố hoặc điều kiện tạo ra sự không chắc chắn thay vì chỉ chép tên tài sản.

## 3. Các nhóm nguồn rủi ro trong an toàn thông tin

Phân nhóm giúp người đánh giá tránh bỏ sót. Một nguồn có thể thuộc nhiều nhóm cùng lúc; mục đích của phân nhóm là hỗ trợ tìm kiếm và phân công, không phải tạo ra ranh giới cứng.

### Nguồn từ con người

Con người có thể tạo ra rủi ro do hành động cố ý, sai sót, thiếu kỹ năng, quá tải hoặc hiểu nhầm trách nhiệm. Ví dụ gồm nhân viên chia sẻ mật khẩu, quản trị viên cấp quyền quá rộng, nhân sự nghỉ việc nhưng tài khoản chưa bị thu hồi, hoặc người có quyền truy cập cố ý lấy cắp dữ liệu.

Khi xem xét nhóm này, cần nhìn vào vai trò, quyền hạn, năng lực, khối lượng công việc, cơ chế thay thế và khả năng giám sát. Tránh quy mọi vấn đề cho “lỗi người dùng” nếu nguyên nhân thực tế nằm ở giao diện khó sử dụng, quy trình không rõ hoặc thiếu kiểm soát.

### Nguồn từ quy trình và quản trị

Quy trình không rõ ràng, trách nhiệm chồng chéo, phê duyệt thiếu độc lập, thay đổi không được kiểm soát, hoặc không có bước rà soát định kỳ đều có thể tạo ra rủi ro. Ví dụ, khi không có quy trình thu hồi quyền truy cập, tài khoản của nhân viên đã chuyển bộ phận có thể tiếp tục giữ quyền cũ.

Nguồn rủi ro ở nhóm này thường khó nhận ra nếu chỉ kiểm tra cấu hình kỹ thuật. Cần xem xét cách công việc được yêu cầu, phê duyệt, thực hiện, giám sát và lưu bằng chứng.

### Nguồn từ công nghệ, hệ thống và dữ liệu

Nhóm này gồm phần mềm lỗi thời, kiến trúc thiếu khả năng dự phòng, cấu hình không an toàn, thiết bị không được quản lý, dữ liệu không được phân loại, tích hợp thiếu kiểm soát hoặc nhật ký không đầy đủ. Ví dụ, một ứng dụng cũ không còn được hỗ trợ có thể không nhận được bản vá cho lỗ hổng mới.

Khi ghi nhận nguồn, cần mô tả phiên bản, phạm vi hệ thống, cấu hình hoặc đặc tính liên quan nếu đã có bằng chứng. Không nên ghi chung “công nghệ cũ” khi chưa xác định được thành phần nào và ảnh hưởng ra sao.

### Nguồn từ bên thứ ba và chuỗi cung ứng

Tổ chức thường phụ thuộc vào nhà cung cấp dịch vụ đám mây, trung tâm dữ liệu, đơn vị xử lý thanh toán, nhà thầu phát triển phần mềm, dịch vụ xác thực hoặc đối tác có quyền truy cập dữ liệu. Sự cố tại một bên có thể lan sang hoạt động của tổ chức.

Ví dụ, một nhà cung cấp dịch vụ xác thực duy nhất bị gián đoạn có thể khiến nhân viên không đăng nhập được vào nhiều ứng dụng quan trọng. Một nhà thầu có tài khoản truy cập môi trường sản xuất nhưng không có cơ chế rà soát quyền có thể làm tăng nguy cơ truy cập trái phép.

Khi đánh giá nguồn bên thứ ba, cần xem xét dịch vụ được cung cấp, dữ liệu được chia sẻ, quyền truy cập, vị trí xử lý, các nhà thầu phụ, cam kết dịch vụ, khả năng thông báo sự cố, phương án thay thế và khả năng chuyển đổi nhà cung cấp.

### Nguồn từ môi trường vật lý và tự nhiên

Mất điện, cháy, ngập, nhiệt độ không phù hợp, hư hỏng thiết bị, trộm cắp hoặc gián đoạn kết nối vật lý có thể ảnh hưởng đến hệ thống và dữ liệu. Một trung tâm dữ liệu có nguồn điện dự phòng nhưng đặt thiết bị mạng tại khu vực dễ ngập vẫn có thể có điểm yếu về khả năng duy trì dịch vụ.

Đánh giá nhóm này cần xét vị trí, điều kiện cơ sở vật chất, nguồn điện, làm mát, kết nối, kiểm soát ra vào, khả năng dự phòng và thời gian phục hồi.

### Nguồn từ môi trường bên ngoài và thay đổi bối cảnh

Thay đổi pháp luật, yêu cầu của khách hàng, tình hình thị trường, phương thức tấn công mới, biến động địa chính trị hoặc thay đổi trong hệ sinh thái công nghệ có thể làm thay đổi mức phơi lộ của tổ chức. Ví dụ, một quy định mới có thể làm thay đổi yêu cầu lưu trữ hoặc xử lý dữ liệu; một lỗ hổng nghiêm trọng trong thư viện dùng chung có thể ảnh hưởng đồng thời đến nhiều ứng dụng.

Nhóm này cần được xem xét định kỳ vì nguồn rủi ro có thể xuất hiện hoặc thay đổi ngay cả khi tổ chức không chủ động thay đổi hệ thống nội bộ.

## 4. Quy trình xác định nguồn rủi ro

Có thể thực hiện theo các bước sau để biến việc tìm nguồn thành một hoạt động có phạm vi và có thể kiểm chứng.

### Bước 1: Xác định mục tiêu, phạm vi và bối cảnh

Làm rõ hoạt động, dịch vụ, đơn vị, hệ thống, dữ liệu và khoảng thời gian được đánh giá. Xác định mục tiêu cần duy trì, chẳng hạn bảo vệ dữ liệu khách hàng, xử lý giao dịch chính xác hoặc duy trì dịch vụ liên tục.

Nếu phạm vi quá rộng, nhóm đánh giá dễ tạo ra danh sách chung chung. Nếu phạm vi quá hẹp, các phụ thuộc quan trọng như nhà cung cấp, kết nối, nhân sự chủ chốt hoặc quy trình khôi phục có thể bị bỏ sót.

### Bước 2: Lập bản đồ tài sản, quy trình và phụ thuộc

Xác định dữ liệu, ứng dụng, hạ tầng, con người, quy trình và dịch vụ hỗ trợ cần thiết để đạt mục tiêu. Ghi lại ai sở hữu, ai vận hành, ai sử dụng, dữ liệu đi qua đâu và thành phần nào phụ thuộc vào thành phần khác.

Ví dụ, để cung cấp dịch vụ thanh toán trực tuyến, tổ chức có thể phụ thuộc vào ứng dụng bán hàng, cơ sở dữ liệu đơn hàng, dịch vụ định danh, cổng thanh toán, mạng Internet và nhà cung cấp hạ tầng. Mỗi phụ thuộc có thể là nơi phát sinh rủi ro.

### Bước 3: Tìm nguồn từ bên trong và bên ngoài

Xem xét từng nhóm nguồn ở phần 3. Đặt câu hỏi cụ thể:

- Con người hoặc vai trò nào có quyền truy cập quan trọng? Năng lực và cơ chế giám sát có phù hợp không?
- Quy trình nào có thể bị bỏ qua, thực hiện sai hoặc không có người thay thế?
- Hệ thống, dữ liệu hoặc cấu hình nào có thể lỗi thời, thiếu dự phòng hoặc khó khôi phục?
- Nhà cung cấp nào xử lý dữ liệu hoặc cung cấp dịch vụ thiết yếu? Có phụ thuộc đơn nhất không?
- Điều kiện vật lý, môi trường và thay đổi bên ngoài nào có thể ảnh hưởng đến hoạt động?

Không chỉ tìm nguồn đang có vấn đề. Một nguồn có thể chưa gây sự cố nhưng vẫn cần ghi nhận nếu nó có khả năng tạo ra rủi ro trong bối cảnh xác định.

### Bước 4: Mô tả cách nguồn có thể dẫn đến sự kiện

Với mỗi nguồn, mô tả ít nhất một đường dẫn có thể xảy ra: nguồn tạo ra hoặc kết hợp với điều kiện nào, sự kiện gì có thể phát sinh, tài sản hay mục tiêu nào chịu ảnh hưởng. Việc này giúp phân biệt nguồn có ý nghĩa với một quan sát không liên quan.

Ví dụ:

> Nguồn: tổ chức phụ thuộc vào một nhà cung cấp dịch vụ định danh duy nhất. Nếu nhà cung cấp bị gián đoạn, người dùng có thể không đăng nhập được vào hệ thống nghiệp vụ, làm gián đoạn xử lý đơn hàng.

Trong ví dụ này, nhà cung cấp và sự phụ thuộc đơn nhất là nguồn; gián đoạn dịch vụ định danh là sự kiện; ngừng xử lý đơn hàng là hậu quả đối với mục tiêu vận hành.

### Bước 5: Thu thập bằng chứng và xác nhận

Đối chiếu mô tả với sơ đồ hệ thống, danh sách tài sản, hợp đồng, cấu hình, kết quả kiểm tra, nhật ký, báo cáo sự cố, biên bản kiểm toán, phỏng vấn chủ quy trình và thông tin từ nhà cung cấp. Phân biệt điều đã xác minh với giả định hoặc nhận định cần kiểm tra.

Nếu chưa có bằng chứng, vẫn có thể ghi nhận một nguồn tiềm tàng nhưng phải ghi rõ mức độ chưa chắc chắn, người cần xác minh và thời hạn xác minh. Không biến giả định thành sự thật đã được xác nhận.

### Bước 6: Ghi nhận, phân công và cập nhật

Đưa nguồn vào danh mục hoặc sổ đăng ký theo mẫu của tổ chức. Gán người sở hữu hoặc đầu mối xác minh, ghi ngày đánh giá và liên kết với tài sản, quy trình, sự kiện cùng các rủi ro liên quan. Cập nhật khi hệ thống, nhà cung cấp, nhân sự, quy trình hoặc bối cảnh thay đổi.

## 5. Các phương pháp hỗ trợ tìm nguồn rủi ro

Không có một phương pháp duy nhất phù hợp cho mọi phạm vi. Có thể kết hợp nhiều cách để tăng khả năng phát hiện:

| Phương pháp | Cách sử dụng | Ví dụ đầu ra |
|---|---|---|
| Phân tích tài sản | Đi từ dữ liệu, hệ thống, thiết bị và quyền truy cập để tìm điều kiện có thể ảnh hưởng đến mục tiêu. | Máy chủ không còn được hỗ trợ; dữ liệu nhạy cảm được chia sẻ rộng. |
| Phân tích quy trình | Theo dõi các bước yêu cầu, phê duyệt, thực hiện, kiểm tra và kết thúc công việc. | Không có bước thu hồi quyền khi nhân viên nghỉ việc. |
| Phỏng vấn và hội thảo | Hỏi chủ sở hữu tài sản, vận hành, bảo mật, pháp chế, nhân sự và nhà cung cấp về điều kiện có thể gây gián đoạn hoặc mất kiểm soát. | Một cá nhân nắm giữ kiến thức vận hành quan trọng mà chưa có người thay thế. |
| Phân tích kịch bản | Đặt tình huống giả định và lần ngược các nguồn có thể tạo ra tình huống đó. | Sự cố nhà cung cấp khiến dịch vụ không thể xác thực người dùng. |
| Xem xét sự cố và tình huống suýt xảy ra | Tìm nguyên nhân, điều kiện góp phần và dấu hiệu lặp lại trong sự cố cũ. | Cấu hình sai quyền đã từng khiến tệp nội bộ bị chia sẻ công khai. |
| Đánh giá kỹ thuật và kiểm toán | Sử dụng kết quả rà soát cấu hình, quét lỗ hổng, kiểm thử, kiểm toán và giám sát. | Thiết bị chưa vá hoặc nhật ký không được lưu đủ thời gian. |
| Phân tích bên thứ ba | Rà soát hợp đồng, dịch vụ, quyền truy cập, nhà thầu phụ và khả năng thay thế. | Dịch vụ quan trọng phụ thuộc vào một nhà cung cấp duy nhất. |

Thông tin tình báo về mối đe dọa và cảnh báo lỗ hổng có thể giúp nhận diện nguồn hoặc điều kiện mới. Tuy nhiên, không nên sao chép mọi cảnh báo vào sổ rủi ro. Cần xác định tổ chức có sử dụng thành phần liên quan, có phơi lộ trước kịch bản hay không và mục tiêu nào có thể bị ảnh hưởng.

## 6. Ví dụ tổng hợp: phụ thuộc vào dịch vụ đám mây

Một doanh nghiệp lưu trữ ứng dụng quản lý đơn hàng trên nền tảng đám mây. Dịch vụ được cung cấp bởi một nhà cung cấp duy nhất. Nhóm vận hành có quyền truy cập quản trị, nhưng tổ chức chưa diễn tập chuyển đổi sang môi trường thay thế và chưa kiểm thử đầy đủ bản sao lưu độc lập.

| Thành phần | Nội dung nhận diện |
|---|---|
| Mục tiêu | Duy trì khả năng tiếp nhận và xử lý đơn hàng; bảo vệ dữ liệu khách hàng và đơn hàng. |
| Tài sản/quy trình | Ứng dụng quản lý đơn hàng, cơ sở dữ liệu, bản sao lưu và quy trình xử lý giao dịch. |
| Nguồn rủi ro | Sự phụ thuộc vào một nhà cung cấp đám mây; năng lực chuyển đổi môi trường thay thế còn hạn chế; quyền quản trị tập trung ở nhóm vận hành nhỏ. |
| Sự kiện có thể xảy ra | Nhà cung cấp bị gián đoạn; tài khoản quản trị bị chiếm quyền; lỗi cấu hình làm ứng dụng hoặc dữ liệu không thể truy cập. |
| Điểm yếu/điều kiện góp phần | Chưa diễn tập chuyển đổi; bản sao lưu độc lập chưa được kiểm thử; chưa có đủ người thay thế có năng lực vận hành. |
| Hậu quả | Đơn hàng không được tiếp nhận hoặc xử lý; dữ liệu có thể không khôi phục kịp thời; phát sinh chi phí và ảnh hưởng khách hàng. |

Ví dụ cho thấy một nguồn có thể liên quan đến nhiều sự kiện. Sự phụ thuộc vào nhà cung cấp có thể dẫn đến gián đoạn dịch vụ; quyền quản trị tập trung có thể làm tăng ảnh hưởng nếu tài khoản bị chiếm quyền; năng lực khôi phục hạn chế có thể làm hậu quả kéo dài. Vì vậy, nên ghi rõ từng nguồn và liên kết chúng với kịch bản phù hợp thay vì gộp tất cả thành một mục “rủi ro đám mây”.

## 7. Ghi nhận nguồn rủi ro trong sổ đăng ký

Mẫu dưới đây là cấu trúc tham khảo. Tổ chức có thể điều chỉnh theo phương pháp và công cụ quản trị đang sử dụng.

| Trường thông tin | Nội dung cần ghi |
|---|---|
| Mã nguồn | Mã định danh duy nhất để tham chiếu. |
| Tên và mô tả nguồn | Mô tả cụ thể yếu tố có khả năng làm phát sinh rủi ro. |
| Nhóm nguồn | Con người, quy trình, công nghệ, dữ liệu, bên thứ ba, môi trường hoặc bên ngoài. |
| Phạm vi liên quan | Đơn vị, hệ thống, tài sản, quy trình hoặc dịch vụ chịu ảnh hưởng. |
| Chủ sở hữu/đầu mối | Người hoặc bộ phận chịu trách nhiệm quản lý nguồn hay xác minh thông tin. |
| Sự kiện liên quan | Một hoặc nhiều sự kiện có thể phát sinh từ nguồn. |
| Điều kiện và kiểm soát hiện có | Điểm yếu, yếu tố góp phần và biện pháp đang áp dụng. |
| Bằng chứng và giả định | Tài liệu, cấu hình, nhật ký, kết quả phỏng vấn hoặc nội dung chưa xác minh. |
| Ngày đánh giá/cập nhật | Thời điểm thông tin được xác nhận gần nhất. |

Ví dụ ghi nhận ngắn:

| Trường | Giá trị minh họa |
|---|---|
| Mã nguồn | SRC-CLD-01 |
| Tên và mô tả | Phụ thuộc vào một nhà cung cấp đám mây để vận hành ứng dụng đơn hàng. |
| Nhóm nguồn | Bên thứ ba và công nghệ. |
| Phạm vi liên quan | Ứng dụng đơn hàng và cơ sở dữ liệu giao dịch. |
| Chủ sở hữu/đầu mối | Bộ phận vận hành dịch vụ. |
| Sự kiện liên quan | Nhà cung cấp gián đoạn; tài khoản quản trị bị chiếm quyền. |
| Điều kiện và kiểm soát | Chưa diễn tập chuyển đổi; có bản sao lưu nhưng chưa kiểm thử khôi phục độc lập. |
| Bằng chứng và giả định | Hợp đồng dịch vụ, sơ đồ kiến trúc; khả năng khôi phục cần được kiểm chứng qua diễn tập. |
| Ngày đánh giá/cập nhật | Ghi ngày thực tế khi đánh giá. |

Một nguồn có thể liên kết đến nhiều rủi ro và một rủi ro có thể hình thành từ nhiều nguồn kết hợp. Duy trì liên kết này giúp tổ chức biết một thay đổi ở nguồn nào có thể ảnh hưởng đến những kịch bản và quyết định nào.

## 8. Lỗi thường gặp khi xác định nguồn rủi ro

- **Ghi tên chung chung:** “hacker”, “hệ thống”, “con người” hoặc “nhà cung cấp” không mô tả yếu tố cụ thể. Hãy chỉ rõ vai trò, dịch vụ, quyền, điều kiện hoặc sự phụ thuộc liên quan.
- **Chỉ tìm nguồn bên ngoài:** tổ chức có thể bỏ sót quy trình, quyền truy cập, năng lực nhân sự, cấu hình và thay đổi nội bộ.
- **Chỉ kiểm tra công nghệ:** nhiều rủi ro xuất phát từ trách nhiệm không rõ, phê duyệt thiếu kiểm soát, nhà thầu phụ hoặc khả năng khôi phục chưa được kiểm chứng.
- **Nhầm tài sản với nguồn:** tên máy chủ hoặc cơ sở dữ liệu chưa giải thích điều gì có thể tạo ra rủi ro. Hãy mô tả lỗi, điều kiện, phụ thuộc hoặc thay đổi liên quan đến tài sản đó.
- **Nhầm nguồn với sự kiện và hậu quả:** “dịch vụ ngừng hoạt động” là sự kiện; “mất doanh thu” là hậu quả. Cần chỉ ra nguồn nào có thể dẫn đến sự kiện.
- **Ghi giả định như sự thật:** nếu chưa có bằng chứng, đánh dấu thông tin là giả định và giao người xác minh.
- **Không cập nhật:** nguồn rủi ro thay đổi khi tổ chức triển khai hệ thống mới, thay nhà cung cấp, thay đổi nhân sự, mở rộng dịch vụ hoặc xuất hiện điều kiện bên ngoài mới.

Danh mục nguồn rủi ro cần đủ cụ thể để hỗ trợ phân tích và phân công, đồng thời đủ linh hoạt để cập nhật khi bối cảnh thay đổi. Không cần cố liệt kê mọi khả năng tưởng tượng; hãy ưu tiên nguồn có liên hệ rõ với phạm vi và mục tiêu đang đánh giá.

## 9. Bài tập áp dụng

Một bệnh viện sử dụng hệ thống hồ sơ bệnh án điện tử do nhà cung cấp bên ngoài vận hành. Nhân viên y tế truy cập hệ thống qua tài khoản cá nhân. Một số khoa dùng máy tính chung; quyền truy cập được cấp theo yêu cầu qua email. Hệ thống có sao lưu hằng ngày nhưng bệnh viện chưa tổ chức diễn tập khôi phục trong năm vừa qua. Nhà cung cấp cũng sử dụng một đơn vị khác để gửi thông báo và mã xác thực.

**Yêu cầu:**

1. Xác định ít nhất năm nguồn rủi ro thuộc các nhóm khác nhau.
2. Với mỗi nguồn, nêu tài sản, quy trình hoặc mục tiêu có liên quan.
3. Chỉ ra ít nhất một sự kiện có thể phát sinh từ từng nguồn.
4. Phân biệt nguồn rủi ro, điểm yếu, sự kiện và hậu quả trong một kịch bản.
5. Nêu bằng chứng cần thu thập để xác minh hai nguồn mà nhóm đánh giá cho là quan trọng.

**Gợi ý phân tích:**

- Nguồn từ bên thứ ba: nhà cung cấp vận hành hệ thống và đơn vị phụ trách gửi mã xác thực; có thể phát sinh gián đoạn hoặc sự cố tại chuỗi cung ứng.
- Nguồn từ con người và quy trình: máy tính dùng chung, quy trình cấp quyền qua email và khả năng chia sẻ phiên đăng nhập; cần kiểm tra cách xác thực người yêu cầu và thu hồi quyền.
- Nguồn từ khả năng phục hồi: chưa diễn tập khôi phục; cần kiểm tra bản sao lưu có thể sử dụng được và thời gian khôi phục thực tế.
- Mục tiêu liên quan gồm bảo mật hồ sơ bệnh án, tính chính xác của thông tin điều trị và khả năng truy cập khi cần chăm sóc bệnh nhân.
- Bằng chứng có thể gồm hợp đồng và danh sách nhà thầu phụ, cấu hình phân quyền, nhật ký truy cập, quy trình cấp quyền, kết quả kiểm tra bản sao lưu và biên bản diễn tập.

## Ghi nhớ

- Risk source là yếu tố có khả năng làm phát sinh rủi ro, riêng lẻ hoặc khi kết hợp với yếu tố khác.
- Nguồn rủi ro có thể đến từ con người, quy trình, công nghệ, dữ liệu, bên thứ ba, môi trường vật lý và bối cảnh bên ngoài.
- Xác định nguồn phải bắt đầu từ mục tiêu và phạm vi; sau đó xem xét tài sản, quy trình, phụ thuộc, sự kiện có thể xảy ra và hậu quả.
- Hãy phân biệt nguồn, threat, vulnerability, sự kiện, hậu quả và control để mô tả kịch bản rõ ràng.
- Ghi nhận nguồn cùng chủ sở hữu, phạm vi, bằng chứng, giả định và ngày cập nhật để hỗ trợ các bước đánh giá và xử lý rủi ro tiếp theo.

Việc xác định nguồn rủi ro tạo đầu vào cho phân tích kịch bản, ước lượng khả năng và tác động, lựa chọn phương án ứng phó, giao trách nhiệm và theo dõi rủi ro còn lại trong chương trình quản trị rủi ro an toàn thông tin.
