# Tiền nghi giả, tiền không đủ tiêu chuẩn và hồ sơ xử lý

Trong giao dịch tiền mặt, ngân hàng phải xác định tờ tiền nhận từ khách hàng có đủ điều kiện lưu thông và ghi nhận vào quỹ hay không. Tiền nghi giả, tiền giả đã được xác định và tiền không đủ tiêu chuẩn lưu thông là các trường hợp khác nhau, có cách quản lý, chứng từ và tác động số dư khác nhau. Nếu giao dịch viên gộp tất cả vào một nhóm “tiền lỗi”, ngân hàng có thể ghi Có sai cho khách hàng, đưa tiền không được phép vào quỹ chi, hoặc làm mất dấu vết xử lý một tờ tiền cần xác minh.

Bài học này thuộc module **BUSINESS_DOMAIN_BANKING**, chương **Giao dịch tiền mặt**. Nội dung tập trung vào cách nhận diện và xử lý tiền nghi giả, tiền giả và tiền không đủ tiêu chuẩn lưu thông; cách lập hồ sơ, bảo quản và bàn giao; cách xác định số tiền thực nhận, số tiền được ghi Có và số dư quỹ; cùng yêu cầu đối soát cuối ca/cuối ngày. Việc kết luận tiền giả, quyết định tạm giữ/thu giữ, đổi tiền không đủ tiêu chuẩn và thông báo cho cơ quan có thẩm quyền phải tuân theo quy định hiện hành của Ngân hàng Nhà nước và quy trình được ngân hàng phê duyệt. Nhân viên quầy không tự đặt ra tiêu chuẩn pháp lý hoặc tự kết luận vượt thẩm quyền.

## 1. Phân biệt các loại tiền khi tiếp nhận

Không phải tờ tiền bị rách, cũ, bẩn hoặc bạc màu đều là tiền giả. Cũng không phải tờ tiền có hình thức khác thường đều đương nhiên đủ điều kiện lưu thông. Cần phân loại theo bản chất và kết quả kiểm tra.

| Nhóm | Ý nghĩa nghiệp vụ | Hướng xử lý ban đầu |
|---|---|---|
| Tiền đủ tiêu chuẩn lưu thông | Tờ tiền được xác định là tiền thật, còn giá trị và đáp ứng điều kiện lưu thông | Kiểm đếm, ghi nhận vào giao dịch và quỹ theo quy trình |
| Tiền nghi giả | Có dấu hiệu cần xác minh nhưng chưa có kết luận chính thức | Tách riêng, lập hồ sơ và xử lý theo quy trình xác minh/tạm giữ áp dụng |
| Tiền giả đã được xác định | Có kết luận hoặc căn cứ xác định theo thẩm quyền và quy định | Thực hiện thu giữ, lập biên bản, báo cáo và bàn giao theo quy định; không ghi Có như tiền hợp lệ |
| Tiền không đủ tiêu chuẩn lưu thông | Tiền thật nhưng bị rách, bẩn, biến dạng, hư hỏng hoặc thuộc trường hợp không đáp ứng tiêu chuẩn lưu thông | Đánh giá khả năng đổi/thu hồi theo quy định; tách khỏi tiền đủ tiêu chuẩn |
| Tiền hư hỏng cần đánh giá thêm | Chưa đủ căn cứ xác định có được đổi hay không, ví dụ thiếu phần, cháy, biến dạng hoặc nghi bị can thiệp | Lập hồ sơ, bảo quản và chuyển cấp có thẩm quyền đánh giá |
| Ngoại tệ hoặc tiền không thuộc phạm vi dịch vụ | Không phải đồng tiền ngân hàng được phép nhận/đổi trong giao dịch đang thực hiện | Áp dụng quy trình ngoại tệ tương ứng hoặc từ chối tiếp nhận theo điều kiện dịch vụ |

**Tiền nghi giả** là trạng thái chưa có kết luận. Nhân viên ghi nhận dấu hiệu, bảo toàn tờ tiền và thực hiện quy trình xác minh. **Tiền giả đã được xác định** là kết quả xử lý sau khi có căn cứ/thẩm quyền phù hợp. Không được ghi nhận một tờ tiền là giả chỉ vì máy kiểm đếm phát cảnh báo hoặc vì tờ tiền khác màu, cũ hơn các tờ còn lại.

**Tiền không đủ tiêu chuẩn lưu thông** là vấn đề về tình trạng vật lý và điều kiện lưu thông của tiền thật. Một tờ tiền có thể thật nhưng không đủ điều kiện đưa trở lại quỹ chi; ngược lại, một tờ tiền còn mới cũng có thể bị nghi giả và phải xác minh. Hai nhóm này cần mã phân loại và hồ sơ riêng.

### Dấu hiệu cần kiểm tra

Việc kiểm tra phải theo quy trình nghiệp vụ và công cụ được ngân hàng phê duyệt. Các dấu hiệu có thể bao gồm:

- Chất liệu, kích thước, màu sắc hoặc cảm giác bề mặt khác thường so với mẫu tiền tương ứng.
- Hình ảnh, chi tiết in, yếu tố bảo an hoặc cửa sổ bảo an có dấu hiệu bất thường.
- Số sê-ri, vị trí in hoặc các chi tiết nhận dạng có biểu hiện bị sửa, ghép hoặc lặp bất thường.
- Tờ tiền có vết dán, tẩy xóa, in chồng, mất lớp phủ hoặc hư hỏng làm cản trở việc xác minh.
- Máy kiểm đếm/thiết bị kiểm tra báo cảnh báo cần kiểm tra lại.

Một dấu hiệu riêng lẻ không nhất thiết đủ để kết luận tiền giả. Kết quả máy là thông tin hỗ trợ, không thay thế kết luận theo quy trình và thẩm quyền. Tờ tiền bị rách hoặc dính bẩn cần được đánh giá theo tiêu chuẩn tiền không đủ điều kiện lưu thông, không tự động chuyển sang nhóm nghi giả.

## 2. Nguyên tắc tiếp nhận và kiểm đếm tiền mặt

Khi khách hàng nộp tiền, giao dịch viên cần kiểm đếm theo quy trình, xác định tổng tiền hợp lệ và tách riêng các tờ cần xử lý. Cần duy trì khả năng truy vết từ lệnh nộp tiền đến từng nhóm tiền đã nhận.

Các nguyên tắc nghiệp vụ:

1. Kiểm đếm tiền trước sự chứng kiến của khách hàng hoặc theo cơ chế kiểm soát của kênh tiếp nhận.
2. Phân loại theo mệnh giá, tình trạng và kết quả kiểm tra.
3. Không trộn tờ tiền nghi giả hoặc tiền không đủ tiêu chuẩn với tiền đủ tiêu chuẩn lưu thông.
4. Thông báo rõ số tiền được chấp nhận, số tiền cần xác minh/đánh giá và số tiền không được ghi nhận vào giao dịch.
5. Lập chứng từ phù hợp cho phần tiền bị tách riêng; giao khách hàng bản chứng từ theo quy định.
6. Chỉ ghi nhận số tiền vào tài khoản khách hàng khi điều kiện tiếp nhận và ghi Có của sản phẩm đã được đáp ứng.
7. Bảo quản, niêm phong và bàn giao tiền cần xác minh theo trách nhiệm, thời hạn và dấu vết kiểm soát.

### Phân loại trong quá trình kiểm đếm

| Kết quả kiểm tra | Cách xử lý tại quầy | Có được tính vào số tiền ghi Có ngay không? |
|---|---|---|
| Tiền thật, đủ tiêu chuẩn | Chấp nhận theo quy trình nộp tiền | Có, khi giao dịch được ghi sổ |
| Tiền nghi giả | Tách riêng và lập hồ sơ theo quy định | Không, cho đến khi có kết quả và căn cứ xử lý cho phép |
| Tiền giả đã xác định | Thực hiện quy trình thu giữ/báo cáo/bàn giao | Không |
| Tiền thật nhưng không đủ tiêu chuẩn, đủ điều kiện đổi/thu hồi | Thực hiện quy trình đổi/thu hồi và chứng từ tương ứng | Theo thời điểm ngân hàng chấp nhận đổi/ghi nhận nghĩa vụ theo quy định |
| Tiền thật nhưng chưa xác định được điều kiện đổi | Tách riêng, chờ đánh giá | Chưa ghi Có như tiền đủ tiêu chuẩn |
| Tiền không thuộc phạm vi nhận | Trả lại hoặc hướng dẫn kênh phù hợp theo chính sách | Không |

Nếu khách hàng nộp nhiều tờ và chỉ một phần cần xác minh, phải tách phần tiền được chấp nhận khỏi phần bị giữ/đánh giá. Không treo toàn bộ giao dịch nếu quy trình cho phép nhận phần hợp lệ; cũng không ghi Có toàn bộ số khách hàng khai báo khi chưa đủ căn cứ cho phần bị tách riêng.

## 3. Xử lý tiền nghi giả

Tiền nghi giả là trường hợp cần kiểm soát chặt vì tờ tiền chưa có kết luận cuối cùng nhưng không thể đưa vào quỹ tiền đủ tiêu chuẩn hoặc trả lại tùy tiện. Mục tiêu là bảo toàn bằng chứng, bảo đảm quyền lợi khách hàng theo quy định và ngăn tờ tiền tiếp tục lưu thông trái phép.

### Quy trình xử lý tại quầy

1. **Dừng phân loại thông thường đối với tờ có dấu hiệu**: không tiếp tục trộn tờ tiền này vào bó tiền đủ tiêu chuẩn.
2. **Kiểm tra lại theo quy trình**: dùng phương pháp và thiết bị được ngân hàng phê duyệt; nếu cần, yêu cầu kiểm tra bởi người có thẩm quyền.
3. **Thông báo khách hàng**: giải thích rằng tờ tiền có dấu hiệu cần xác minh, tránh khẳng định tiền giả khi chưa có kết luận.
4. **Thực hiện biện pháp xử lý theo quy định**: lập biên bản và thực hiện tạm giữ/thu giữ hoặc chuyển xác minh theo yêu cầu pháp luật và quy trình ngân hàng đang áp dụng.
5. **Lập hồ sơ đầy đủ**: ghi số lượng, mệnh giá, tổng giá trị, đặc điểm nhận dạng, thời gian, địa điểm, giao dịch liên quan và người xử lý.
6. **Bảo quản và niêm phong**: đặt tờ tiền trong bao bì/túi chuyên dụng, có mã hồ sơ, dấu niêm phong và người chịu trách nhiệm.
7. **Bàn giao đúng tuyến**: chuyển bộ phận kiểm soát tiền mặt/đơn vị được giao hoặc cơ quan có thẩm quyền theo quy trình; ghi nhận người giao, người nhận và thời điểm.
8. **Theo dõi kết quả**: cập nhật kết luận, chứng từ bàn giao, thông báo và cách xử lý số tiền liên quan.

Nhân viên không tự hủy, đánh dấu làm hỏng, cắt, viết lên hoặc tự ý trả tờ tiền đang thuộc quy trình xác minh. Không tự thỏa thuận với khách hàng để bỏ qua quy trình. Nếu khách hàng không đồng ý hoặc có tranh chấp, ghi nhận ý kiến và chuyển cấp xử lý; không dùng lời buộc tội hoặc đe dọa.

### Hồ sơ tiền nghi giả

Hồ sơ tối thiểu cần đủ thông tin để một người không trực tiếp tham gia vẫn có thể xác định tờ tiền nào được tiếp nhận, vì sao bị nghi ngờ và đang do ai quản lý.

| Trường thông tin | Nội dung cần ghi |
|---|---|
| Mã hồ sơ | Mã duy nhất để tra cứu và liên kết với chứng từ giao dịch |
| Ngày giờ, địa điểm | Thời điểm phát hiện, quầy/điểm giao dịch hoặc thiết bị liên quan |
| Nhân viên phát hiện | Mã nhân viên, vai trò và người kiểm tra lại |
| Khách hàng/giao dịch | Thông tin định danh cần thiết, mã giao dịch nộp tiền/đổi tiền; thu thập theo quy định bảo vệ dữ liệu |
| Số lượng và mệnh giá | Số tờ theo từng mệnh giá, tổng giá trị danh nghĩa |
| Đặc điểm tờ tiền | Loại tiền, sê-ri hoặc thông tin nhận dạng được phép ghi nhận, dấu hiệu bất thường quan sát được |
| Kết quả kiểm tra ban đầu | Kiểm tra bằng mắt, thiết bị, người kiểm tra và kết quả/cảnh báo |
| Biện pháp xử lý | Tạm giữ/thu giữ/chuyển xác minh theo căn cứ và quy trình áp dụng |
| Chứng từ khách hàng | Biên bản/biên nhận hoặc xác nhận đã được cung cấp theo quy định |
| Niêm phong và lưu giữ | Mã túi/niêm phong, nơi lưu, điều kiện bảo quản |
| Bàn giao | Người giao, người nhận, thời gian, đơn vị nhận và tình trạng niêm phong |
| Kết quả cuối | Kết luận xác minh, ngày nhận kết quả, người/cơ quan xác nhận |
| Xử lý tiếp theo | Thu giữ chính thức, trả/hoàn theo căn cứ, điều chỉnh giao dịch hoặc đóng hồ sơ |

Thông tin nhận dạng khách hàng phải được thu thập ở mức cần thiết và theo quy định. Không tự ý chụp, gửi hình ảnh giấy tờ hoặc thông tin cá nhân qua kênh không được phép. Nếu quy trình yêu cầu ảnh tờ tiền hoặc ảnh thiết bị, phải lưu đúng nơi, phân quyền truy cập và bảo đảm ảnh gắn với mã hồ sơ.

### Trạng thái hồ sơ

| Trạng thái | Ý nghĩa | Điều kiện chuyển tiếp |
|---|---|---|
| Mới phát hiện | Nhân viên ghi nhận dấu hiệu ban đầu | Có thông tin tối thiểu và người chịu trách nhiệm |
| Chờ kiểm tra lại | Chưa có kết quả kiểm tra bổ sung | Hoàn tất kiểm tra theo thẩm quyền |
| Đã lập biên bản/đang lưu giữ | Đã có hồ sơ và tờ tiền được quản lý riêng | Bàn giao hoặc gửi xác minh |
| Đã bàn giao xác minh | Có chứng từ giao nhận và nơi nhận | Chờ kết quả chính thức |
| Đã xác định là tiền giả | Có kết luận theo thẩm quyền | Thực hiện bước thu giữ/báo cáo tiếp theo theo quy định |
| Không phải tiền giả | Kết quả xác minh không xác định là tiền giả | Xử lý trả/ghi nhận/đổi theo điều kiện và chứng từ |
| Đã đóng hồ sơ | Các nghĩa vụ xử lý, hạch toán và thông báo đã hoàn tất | Lưu trữ theo thời hạn quy định |

Không chuyển hồ sơ từ “nghi giả” sang “tiền giả” chỉ vì nhân viên đã lập biên bản. Biên bản là bằng chứng về việc phát hiện và xử lý ban đầu, không thay thế kết luận xác minh.

## 4. Xử lý tiền giả đã được xác định

Khi đã có căn cứ xác định tiền giả theo thẩm quyền, ngân hàng phải thực hiện các bước thu giữ, báo cáo và bàn giao theo quy định hiện hành. Tờ tiền không được đưa trở lại lưu thông hoặc ghi nhận như tiền thật trong quỹ.

Các điểm kiểm soát:

- Kết luận phải gắn với đúng tờ tiền/mã hồ sơ và có nguồn xác định.
- Số lượng, mệnh giá và tổng giá trị phải khớp giữa biên bản, túi niêm phong và chứng từ bàn giao.
- Tình trạng niêm phong phải được kiểm tra ở mỗi lần chuyển giao.
- Người giao và người nhận xác nhận số lượng, thời điểm và tình trạng hồ sơ.
- Hạch toán hoặc ghi nhận ngoài bảng/ghi nhớ thực hiện theo chính sách kế toán và quy trình của ngân hàng; không ghi nhận khoản tiền giả như tài sản tiền mặt hợp lệ.
- Khách hàng được thông báo theo nội dung và hình thức được quy định; việc cung cấp thông tin phải bảo đảm không làm lộ dữ liệu hoặc ảnh hưởng quy trình xác minh.

Nếu tờ tiền được phát hiện trong giao dịch nộp tiền, không ghi Có giá trị danh nghĩa của tờ tiền giả vào tài khoản khách hàng. Nếu giao dịch đã ghi Có nhầm trước khi phát hiện, phải xử lý điều chỉnh theo quy trình có chứng từ và thẩm quyền; không xóa lịch sử giao dịch hoặc tự trừ tiền mà không có căn cứ.

Nếu tờ tiền được phát hiện trong quỹ nội bộ sau khi đã qua nhiều lần bàn giao, cần truy vết từ lần kiểm đếm gần nhất, ca giao dịch, bó tiền, người nhận/giao và chứng từ liên quan. Không mặc nhiên quy trách nhiệm cho nhân viên cuối cùng giữ bó tiền nếu chưa có kết quả điều tra/đối soát.

## 5. Tiền không đủ tiêu chuẩn lưu thông

Tiền không đủ tiêu chuẩn lưu thông là tiền thật nhưng tình trạng vật lý không đáp ứng yêu cầu đưa vào lưu thông. Việc đổi, thu hồi hoặc từ chối đổi phải dựa trên tiêu chuẩn và quy trình được áp dụng, không dựa trên cảm tính của giao dịch viên.

### Nhóm tình trạng thường gặp

| Tình trạng | Ví dụ | Hướng đánh giá |
|---|---|---|
| Hao mòn tự nhiên | Cũ, nhăn, bẩn, bạc màu do lưu thông | Kiểm tra khả năng nhận biết và tiêu chuẩn lưu thông; có thể thu hồi/đổi theo quy định |
| Rách hoặc mất góc | Rách mép, thủng, thiếu một phần | Xác định mức độ hư hỏng, phần còn lại và điều kiện đổi |
| Dính bẩn hoặc nhiễm màu | Mực, hóa chất, dầu hoặc chất bẩn khác | Xem mức ảnh hưởng đến nhận dạng, yếu tố bảo an và điều kiện xử lý |
| Cháy hoặc biến dạng | Cháy xém, co rút, biến dạng do nhiệt/nước | Đánh giá khả năng xác định tờ tiền và điều kiện đổi; có thể cần cấp chuyên môn |
| Dính, kết dính hoặc mục nát | Nhiều tờ dính vào nhau, giấy bị phân hủy | Không tự tách nếu có nguy cơ làm mất phần tiền; lập hồ sơ và chuyển đánh giá |
| Có dấu hiệu cố ý can thiệp | Cắt ghép, tẩy xóa, viết vẽ hoặc hủy hoại có chủ đích | Phân biệt hư hỏng thông thường với trường hợp thuộc diện không đủ điều kiện đổi; chuyển cấp có thẩm quyền |

Các ví dụ chỉ giúp nhận diện tình trạng, không phải tiêu chuẩn pháp lý đầy đủ. Tỷ lệ diện tích còn lại, khả năng nhận dạng, nguyên nhân hư hỏng, tính nguyên vẹn và các điều kiện đổi phải được đối chiếu quy định hiện hành. Không tự đặt tỷ lệ hoặc cam kết đổi tiền khi chưa có căn cứ.

### Quy trình tiếp nhận tiền không đủ tiêu chuẩn

1. Kiểm tra sơ bộ để phân biệt tiền thật bị hư hỏng với tiền nghi giả.
2. Xác định tình trạng, số lượng, mệnh giá và nguyên nhân nếu có thông tin.
3. Đối chiếu tiêu chuẩn đổi/thu hồi áp dụng cho loại tiền và tình trạng đó.
4. Nếu đủ điều kiện đổi ngay theo thẩm quyền, lập chứng từ nhận tiền và giao tiền đủ tiêu chuẩn theo quy trình.
5. Nếu cần đánh giá thêm, lập biên nhận/hồ sơ tiếp nhận, tách riêng và chuyển đơn vị có thẩm quyền.
6. Nếu không đủ điều kiện đổi, giải thích căn cứ và xử lý trả lại theo quy định; lưu dấu vết nếu quy trình yêu cầu.
7. Cập nhật kết quả, số tiền được đổi và bút toán liên quan; đóng hồ sơ sau khi hoàn tất.

### Không nhầm đổi tiền với nộp tiền vào tài khoản

Khi khách hàng mang tiền hư hỏng đến đổi, giao dịch có thể là nghiệp vụ đổi tiền: ngân hàng nhận tờ không đủ tiêu chuẩn và giao lại tiền đủ tiêu chuẩn theo điều kiện áp dụng. Đây không nhất thiết là khoản nộp tiền mới vào tài khoản.

Nếu khách hàng vừa nộp tiền vừa có tờ cần đánh giá, phải tách hai nghiệp vụ. Số tiền hợp lệ được ghi Có theo giao dịch nộp tiền; phần tiền hư hỏng chỉ được ghi nhận theo kết quả đổi/thu hồi hoặc quy trình chờ đánh giá. Không tự động cộng giá trị danh nghĩa của tất cả tờ khách hàng đưa ra vào tài khoản.

## 6. Chứng từ và hồ sơ đối với tiền không đủ tiêu chuẩn

Hồ sơ cần cho thấy ngân hàng đã nhận tờ tiền nào, tình trạng ra sao, căn cứ đổi/không đổi, ai quyết định và tiền thay thế được giao hoặc ghi nhận thế nào.

| Chứng từ | Nội dung chính |
|---|---|
| Phiếu kiểm đếm | Số lượng, mệnh giá, tổng giá trị và kết quả phân loại |
| Biên nhận tiếp nhận tiền hư hỏng | Thông tin khách hàng cần thiết, mô tả tình trạng, số lượng, mệnh giá, mã hồ sơ |
| Biên bản đánh giá | Kết quả kiểm tra, tiêu chuẩn áp dụng, lý do đủ/không đủ điều kiện đổi |
| Phiếu đổi/thu hồi tiền | Số tiền nhận, số tiền thay thế, chênh lệch nếu có và người duyệt |
| Chứng từ giao tiền | Mệnh giá, số lượng, tổng số tiền giao khách hàng và xác nhận nhận |
| Phiếu nhập kho/bàn giao | Túi/kiện tiền, mã niêm phong, người giao nhận, thời điểm và nơi lưu |
| Bảng kê tiền không đủ tiêu chuẩn | Tổng hợp theo mệnh giá, loại tình trạng và kết quả xử lý |
| Chứng từ kế toán | Bút toán nhận tiền, xuất tiền thay thế, khoản chờ xử lý hoặc điều chỉnh theo chính sách |

Biên bản đánh giá cần mô tả sự kiện quan sát được thay vì chỉ ghi “tiền xấu”. Ví dụ: tờ tiền rách ở mép, thiếu một phần, bị cháy, dính chất lạ hoặc không thể đọc được một số yếu tố nhận dạng. Nếu cần xác định nguyên nhân, phải ghi “chưa xác định” khi không đủ bằng chứng.

## 7. Ảnh hưởng đến giao dịch khách hàng và số dư quỹ

Phân loại tiền tác động trực tiếp đến số tiền được ghi Có cho khách hàng, số tiền xuất quỹ, lượng tiền đủ tiêu chuẩn lưu thông và số tiền đang được quản lý chờ xác minh.

### Ví dụ nộp tiền có phần cần xác minh

Khách hàng nộp 20.000.000 VND tiền mặt vào tài khoản. Khi kiểm đếm, giao dịch viên phân loại:

- 19.300.000 VND tiền thật, đủ tiêu chuẩn lưu thông.
- 500.000 VND tiền nghi giả, cần xác minh theo quy trình.
- 200.000 VND tiền thật nhưng hư hỏng, cần đánh giá điều kiện đổi.

| Nhóm tiền | Giá trị danh nghĩa | Trạng thái | Xử lý ghi nhận ban đầu |
|---|---:|---|---|
| Tiền đủ tiêu chuẩn | 19.300.000 VND | Được chấp nhận | Ghi Có tài khoản khi giao dịch ghi sổ |
| Tiền nghi giả | 500.000 VND | Chờ xác minh | Không ghi Có như tiền hợp lệ; lập hồ sơ và quản lý riêng |
| Tiền hư hỏng | 200.000 VND | Chờ đánh giá đổi/thu hồi | Chưa ghi Có như tiền đủ tiêu chuẩn; xử lý theo kết quả đánh giá |
| **Tổng khách hàng mang đến** | **20.000.000 VND** |  |  |

Giả sử tài khoản ban đầu có 5.000.000 VND và không có khoản giữ/phong tỏa:

| Chỉ tiêu | Số tiền |
|---|---:|
| Số dư trước giao dịch | 5.000.000 VND |
| Tiền đủ tiêu chuẩn được chấp nhận | +19.300.000 VND |
| Số dư sổ cái sau ghi sổ | 24.300.000 VND |
| Tiền nghi giả đang quản lý riêng | 500.000 VND |
| Tiền hư hỏng chờ đánh giá | 200.000 VND |

Nếu sau đó 200.000 VND tiền hư hỏng được xác định đủ điều kiện đổi và ngân hàng hoàn tất nghiệp vụ đổi/ghi nhận theo quy định, số tiền được xử lý sẽ được ghi nhận bằng chứng từ riêng. Khi đó số dư khách hàng chỉ tăng thêm nếu bản chất nghiệp vụ là nộp tiền hoặc hợp đồng/quy trình quy định ghi Có; nếu chỉ đổi tờ tiền lấy tờ khác thì số dư tài khoản không thay đổi.

Nếu 500.000 VND được xác định là tiền giả, khoản đó không được cộng vào số dư tài khoản. Hồ sơ và chứng từ phải cho thấy số tiền khách hàng thực nộp được chấp nhận là 19.300.000 VND, phần 500.000 VND đã được xử lý theo quy định và 200.000 VND đang chờ/đã xử lý theo kết quả đánh giá.

### Ví dụ đổi tiền hư hỏng đủ điều kiện

Khách hàng mang 1.000.000 VND tiền thật nhưng không đủ tiêu chuẩn lưu thông đến đổi. Sau khi đánh giá, ngân hàng xác nhận đủ điều kiện đổi theo quy định và giao 1.000.000 VND tiền đủ tiêu chuẩn:

| Chỉ tiêu | Số tiền |
|---|---:|
| Tiền hư hỏng nhận vào | 1.000.000 VND |
| Tiền đủ tiêu chuẩn giao ra | 1.000.000 VND |
| Chênh lệch tiền mặt thuần | 0 VND |
| Biến động tài khoản khách hàng | 0 VND, nếu chỉ là nghiệp vụ đổi tiền |

Quỹ tiền đủ tiêu chuẩn giảm 1.000.000 VND; kho/nhóm tiền hư hỏng chờ thu hồi tăng tương ứng theo cách quản lý nội bộ. Đây là luân chuyển giữa các nhóm tiền vật chất, không phải doanh thu hoặc khoản nộp mới của khách hàng. Cách ghi sổ chi tiết phụ thuộc hệ thống kế toán và quy trình quản lý tiền của ngân hàng.

### Quản lý quỹ giao dịch viên

Khi chốt ca, cần tách:

- Tiền đủ tiêu chuẩn đang thuộc quỹ giao dịch viên.
- Tiền nghi giả được quản lý theo hồ sơ và niêm phong riêng.
- Tiền không đủ tiêu chuẩn đang chờ đánh giá/thu hồi.
- Tiền đã được xác nhận để bàn giao về kho hoặc đơn vị xử lý.
- Tiền khách hàng đã nộp nhưng giao dịch chưa ghi sổ hoặc đang chờ xác nhận theo quy tắc.

Không cộng tiền nghi giả vào tổng tiền đủ tiêu chuẩn có thể xuất quỹ. Cũng không được bỏ qua giá trị tiền đang giữ khi đối chiếu tài sản vật chất và hồ sơ. Báo cáo phải cho thấy rõ tổng tiền mặt vật chất theo từng trạng thái, tổng tiền được phép lưu thông và tổng tiền đang chờ xử lý.

## 8. Hạch toán và kiểm soát chứng từ

Hạch toán cụ thể tùy hệ thống kế toán và chính sách ngân hàng. Nguyên tắc nghiệp vụ là phân biệt tiền mặt đủ tiêu chuẩn, tiền đang giữ chờ xác minh, tiền hư hỏng chờ đổi/thu hồi và nghĩa vụ với khách hàng.

### Giao dịch nộp tiền hợp lệ

Khách hàng nộp 10.000.000 VND tiền đủ tiêu chuẩn vào tài khoản thanh toán:

| Tài khoản kế toán minh họa | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Tiền mặt tại quỹ | 10.000.000 |  |
| Tiền gửi khách hàng |  | 10.000.000 |

Tiền mặt tại quỹ tăng 10 triệu; nghĩa vụ tiền gửi của ngân hàng với khách hàng tăng 10 triệu. Tổng Nợ bằng tổng Có.

### Nộp tiền có tờ nghi giả

Nếu trong 10.000.000 VND khách hàng đưa có 500.000 VND bị tách để xác minh, số tiền ghi Có ban đầu theo ví dụ chỉ là 9.500.000 VND nếu quy trình cho phép ghi nhận phần hợp lệ ngay. Phần 500.000 VND không được ghi như tiền mặt hợp lệ hoặc tiền gửi khách hàng trước khi có căn cứ xử lý. Nếu ngân hàng phải quản lý tờ tiền như vật chứng/tài sản tạm giữ, cách ghi nhận phải theo chính sách kế toán và quy trình hiện hành; không tự tạo doanh thu, khoản phải thu hoặc số dư khách hàng để cân bằng.

### Tiền không đủ tiêu chuẩn được đổi

Khi đổi 1.000.000 VND tiền hư hỏng lấy 1.000.000 VND tiền đủ tiêu chuẩn, cần ghi nhận luân chuyển giữa các nhóm quản lý tiền mặt theo hệ thống tài khoản nội bộ. Không ghi tăng tiền gửi khách hàng nếu không có giao dịch nộp tiền. Nếu có phí dịch vụ được phép thu theo biểu phí, phải có căn cứ, thông báo và bút toán phí riêng; không tự khấu trừ từ mệnh giá đổi.

### Kiểm soát cân đối

- Mọi chứng từ tiền mặt phải có tổng Nợ/Có cân bằng theo quy tắc kế toán.
- Tổng tiền được ghi Có khách hàng phải khớp với số tiền đủ điều kiện được nhận hoặc nghĩa vụ ngân hàng phải ghi nhận theo quy trình.
- Tiền nghi giả và tiền hư hỏng không được gộp vào quỹ tiền đủ tiêu chuẩn.
- Tiền đổi/thu hồi phải có chứng từ nhập, xuất và bàn giao tương ứng.
- Bút toán điều chỉnh phải liên kết với giao dịch gốc, lý do và phê duyệt.
- Không sửa số dư khách hàng hoặc số dư quỹ bằng bút toán không có chứng từ để che chênh lệch kiểm đếm.

## 9. Bàn giao, niêm phong và quản lý chuỗi lưu giữ

Sau khi tờ tiền được tách khỏi giao dịch, trách nhiệm quản lý không kết thúc ở người phát hiện. Hồ sơ phải thể hiện liên tục ai giữ, ai kiểm tra, ai bàn giao và tờ tiền đang ở đâu.

### Quy tắc bàn giao

1. Đếm lại số lượng và mệnh giá trước khi niêm phong.
2. Đối chiếu tờ tiền với mã hồ sơ và bảng kê.
3. Dùng bao bì/niêm phong theo quy trình, ghi mã niêm phong và thời điểm.
4. Người giao và người nhận cùng kiểm tra số lượng, tình trạng và dấu niêm phong.
5. Ghi nhận địa điểm lưu, điều kiện bảo quản và người chịu trách nhiệm.
6. Khi mở niêm phong, phải có căn cứ, người được phép và biên bản mở.
7. Nếu phát hiện thiếu, rách niêm phong hoặc sai lệch, lập biên bản ngay và chuyển cấp kiểm soát.

### Sổ theo dõi tiền cần xử lý

Sổ theo dõi nên có các trường: mã hồ sơ, loại tiền, mệnh giá, số lượng, tổng giá trị, phân loại, ngày phát hiện, người phát hiện, mã niêm phong, vị trí lưu, người đang giữ, lịch sử bàn giao, hạn xử lý, kết quả xác minh/đánh giá và trạng thái đóng hồ sơ.

Không lưu tờ tiền nghi giả hoặc tiền hư hỏng trong ngăn tiền đủ tiêu chuẩn chỉ vì chưa có kho riêng. Nếu phải lưu tạm, cần khu vực có kiểm soát, niêm phong và sổ theo dõi rõ ràng. Không để tờ tiền mất mã hồ sơ hoặc không xác định được người chịu trách nhiệm.

## 10. Tình huống ngoại lệ

| Tình huống | Rủi ro | Cách xử lý |
|---|---|---|
| Máy kiểm đếm báo nghi giả nhưng kiểm tra trực quan chưa rõ | Kết luận vội hoặc bỏ qua cảnh báo | Tách tờ tiền, kiểm tra lại theo quy trình và chuyển cấp có thẩm quyền |
| Khách hàng phản đối việc tách giữ | Tranh chấp, mất dấu vết hoặc xử lý không đúng quy định | Giải thích trung lập, lập biên bản, ghi nhận ý kiến và thực hiện quy trình bắt buộc |
| Tiền nghi giả được phát hiện sau khi giao dịch đã ghi Có | Số dư khách hàng có thể đã tăng sai | Bảo toàn hồ sơ, xác minh giao dịch và điều chỉnh chỉ khi có căn cứ/thẩm quyền |
| Tờ tiền hư hỏng bị nhầm là tiền giả | Từ chối đổi sai hoặc thu giữ sai nhóm | Đánh giá riêng tình trạng vật lý và dấu hiệu xác thực |
| Tiền thật nhưng không đủ điều kiện đổi | Hứa đổi hoặc ghi Có trước khi đánh giá | Tiếp nhận chờ đánh giá, thông báo điều kiện và thời hạn |
| Tiền nghi giả bị lẫn vào bó tiền đủ tiêu chuẩn | Rủi ro đưa vào lưu thông và sai quỹ | Dừng bàn giao, kiểm đếm lại bó tiền, tách và lập biên bản |
| Sai số lượng khi bàn giao | Mất mát hoặc sai trách nhiệm | Kiểm đếm chung, lập biên bản chênh lệch, giữ nguyên niêm phong nếu cần |
| Niêm phong bị rách hoặc không khớp mã | Đứt chuỗi lưu giữ | Cách ly hồ sơ, lập biên bản, xác minh lịch sử bàn giao |
| Chưa nhận kết quả xác minh cuối | Hồ sơ tồn đọng và số tiền chưa rõ | Theo dõi hạn xử lý, đầu mối và trạng thái; không tự đóng hồ sơ |
| Khách hàng nộp nhiều loại tiền/mệnh giá | Nhầm tổng tiền hợp lệ và tổng tiền cần xử lý | Lập bảng kê theo từng mệnh giá và từng trạng thái |
| Chênh lệch quỹ cuối ca | Không xác định được tiền thiếu/thừa thuộc giao dịch nào | Đối chiếu chứng từ, bó tiền, hồ sơ nghi giả/hư hỏng và nhật ký bàn giao |
| Giao dịch tiền mặt qua ATM/CDM có cảnh báo | Tiền bị từ chối hoặc giữ nhưng trạng thái giao dịch chưa rõ | Đối chiếu nhật ký thiết bị, khay tiền, mã giao dịch và chứng từ khiếu nại |

Với giao dịch qua ATM/CDM, cần phân biệt tiền bị máy từ chối trả lại ngay, tiền được máy nhận nhưng giao dịch chưa ghi Có, và tiền được ghi Có nhưng có khiếu nại về mệnh giá/tình trạng. Mỗi trường hợp có bằng chứng thiết bị và cách đối soát riêng. Không suy ra máy đã nhận tiền chỉ từ việc khách hàng nhìn thấy tiền được đưa vào khe; cần kiểm tra nhật ký, trạng thái khay và dữ liệu giao dịch.

## 11. Đối soát cuối ca và cuối ngày

Đối soát phải nối dữ liệu giao dịch, tiền vật chất, hồ sơ tiền nghi giả/không đủ tiêu chuẩn và bút toán kế toán. Cần thực hiện tối thiểu:

1. Đối chiếu số dư quỹ đầu ca với số dư cuối ca trước đã xác nhận.
2. Cộng tiền mặt đủ tiêu chuẩn nhận vào, trừ tiền mặt đủ tiêu chuẩn xuất ra và các khoản điều chuyển quỹ.
3. Đối chiếu số tiền ghi Có khách hàng với chứng từ nộp tiền hợp lệ.
4. Đối chiếu tiền nghi giả với hồ sơ, số lượng, mệnh giá, mã niêm phong và vị trí lưu.
5. Đối chiếu tiền không đủ tiêu chuẩn với phiếu nhận, phiếu đổi/thu hồi, biên bản đánh giá và chứng từ bàn giao.
6. Đối chiếu số tiền đã giao khách hàng khi đổi với số tiền vật chất xuất quỹ.
7. Đối chiếu các bút toán điều chỉnh/hoàn với giao dịch gốc và phê duyệt.
8. Xác định mọi hồ sơ còn chờ, người phụ trách và thời hạn xử lý tiếp theo.

### Công thức kiểm tra quỹ tiền đủ tiêu chuẩn

**Tiền mặt đủ tiêu chuẩn cuối ca = Tiền mặt đủ tiêu chuẩn đầu ca + Tiền đủ tiêu chuẩn nhận vào − Tiền đủ tiêu chuẩn xuất ra ± Điều chuyển quỹ đã chứng từ hóa.**

Tiền nghi giả và tiền không đủ tiêu chuẩn được quản lý trong các nhóm riêng. Chúng có thể vẫn là tiền vật chất đang nằm trong sự kiểm soát của ngân hàng, nhưng không được cộng vào số tiền đủ tiêu chuẩn có thể xuất quỹ. Báo cáo tổng tài sản tiền mặt và báo cáo tiền đủ tiêu chuẩn phải có phạm vi rõ ràng, tránh vừa loại khỏi quỹ chi vừa làm mất dấu vết vật chất.

### Ví dụ đối soát

Giả sử đầu ca có 500.000.000 VND tiền đủ tiêu chuẩn. Trong ca:

- Nhận 120.000.000 VND tiền mặt từ khách hàng; trong đó 119.500.000 VND đủ tiêu chuẩn và 500.000 VND nghi giả được tách riêng.
- Xuất 80.000.000 VND tiền đủ tiêu chuẩn cho khách hàng.
- Điều chuyển vào quỹ 50.000.000 VND tiền đủ tiêu chuẩn, có chứng từ.
- Nhận 200.000 VND tiền hư hỏng chờ đánh giá, tách khỏi quỹ đủ tiêu chuẩn.

Tiền đủ tiêu chuẩn cuối ca theo phép tính là:

\[
500.000.000 + 119.500.000 - 80.000.000 + 50.000.000
= 589.500.000\text{ VND}
\]

Khoản 500.000 VND nghi giả và 200.000 VND hư hỏng không cộng vào số dư tiền đủ tiêu chuẩn. Chúng phải xuất hiện riêng trong sổ theo dõi và được kiểm đếm vật chất. Nếu khoản 200.000 VND sau đó đủ điều kiện đổi, nghiệp vụ đổi được ghi nhận bằng chứng từ riêng và làm thay đổi cơ cấu tiền vật chất, không tự động làm tăng số dư tài khoản khách hàng.

Nếu tiền đủ tiêu chuẩn thực đếm không khớp 589.500.000 VND, giao dịch viên và kiểm soát viên phải lập biên bản chênh lệch, kiểm tra chứng từ nhận/xuất, bó tiền, điều chuyển, tiền chờ xử lý và lịch sử bàn giao. Không tự ghi một khoản thu/chi điều chỉnh không có căn cứ để làm cho quỹ khớp.

## 12. Yêu cầu khi tải giao dịch cao

Trong giờ cao điểm, số lượng tờ tiền cần kiểm đếm lớn và nhiều giao dịch viên có thể cùng tiếp nhận tiền. Rủi ro gồm phân loại sai, bỏ sót tờ nghi giả, ghi Có vượt số tiền hợp lệ, thất lạc hồ sơ hoặc bàn giao thiếu tờ. Yêu cầu nghiệp vụ phải bảo đảm tốc độ phục vụ đi cùng tính chính xác và khả năng truy vết.

### Độ trễ theo từng công đoạn

Cần đo riêng:

- Thời gian kiểm đếm và phân loại một bó tiền theo mệnh giá.
- Thời gian xử lý cảnh báo nghi giả và yêu cầu kiểm tra lại.
- Thời gian lập biên bản/biên nhận và hoàn tất giao dịch phần tiền hợp lệ.
- Thời gian bàn giao, niêm phong và cập nhật sổ theo dõi.
- Thời gian xử lý yêu cầu xác minh hoặc đánh giá tiền hư hỏng.
- Thời gian đối soát quỹ cuối ca và xử lý chênh lệch.

SLA cần xác định ngưỡng P95/P99 theo kênh, loại giao dịch và quy mô bó tiền. Ví dụ minh họa, kiểm đếm một bó tiền chuẩn có thể đặt mục tiêu P95 không quá 30 giây và P99 không quá 60 giây; xử lý một hồ sơ nghi giả có thời hạn riêng phụ thuộc tuyến xác minh và quy định. Đây không phải chuẩn chung, ngưỡng thực tế phải được ngân hàng phê duyệt theo thiết bị, quy trình và cam kết phục vụ.

### Tính đúng của số dư và quỹ

- Chỉ số tiền đủ điều kiện mới được ghi Có vào tài khoản khách hàng theo quy tắc.
- Tiền nghi giả và tiền hư hỏng được quản lý riêng, không làm tăng số dư khách hàng trước khi đủ căn cứ.
- Một lần nộp tiền có nhiều request do gửi lại không được ghi Có hai lần.
- Hai lần nộp tiền độc lập phải được ghi nhận riêng nếu có hai giao dịch hợp lệ.
- Tổng tiền đủ tiêu chuẩn cuối ca phải khớp công thức quỹ và chứng từ nhận/xuất/điều chuyển.
- Tổng tiền nghi giả/hư hỏng phải khớp sổ theo dõi, niêm phong và bàn giao.
- Không để hồ sơ chưa rõ kết quả biến mất khỏi danh sách chờ khi đổi ca hoặc khi hệ thống gián đoạn.

### Giao dịch chưa rõ kết quả

Nếu khách hàng nộp tiền qua CDM/ATM hoặc giao dịch tại quầy bị gián đoạn sau khi máy nhận tiền nhưng trước khi tài khoản được ghi Có, không được kết luận giao dịch thất bại chỉ vì màn hình không hiển thị biên nhận. Cần giữ mã giao dịch, thời điểm, thiết bị/quầy, số tiền khách khai báo, số tiền máy đếm, nhật ký khay và trạng thái ghi sổ. Đối chiếu tiền vật chất với giao dịch và chỉ ghi Có/điều chỉnh khi có căn cứ xác nhận.

Nếu một tờ nghi giả được phát hiện trong bó tiền sau khi giao dịch đã hoàn tất, cần truy vết bó tiền và các lần bàn giao, xác định giao dịch nguồn nếu có thể, đồng thời xử lý tờ tiền theo quy định. Không tự động đảo toàn bộ khoản nộp tiền của khách hàng khi chỉ một phần tờ tiền cần xác minh; việc điều chỉnh phải căn cứ số tiền thực tế và hồ sơ.

## 13. Tiêu chí nghiệm thu nghiệp vụ

| ID | Điều kiện | Kết quả cần đạt |
|---|---|---|
| CASH-01 | Khách hàng nộp bó tiền có nhiều mệnh giá | Kiểm đếm và bảng kê khớp số lượng, mệnh giá và tổng tiền |
| CASH-02 | Có tờ tiền nghi giả trong bó | Tách riêng, lập hồ sơ và không ghi Có giá trị đó như tiền hợp lệ trước khi có căn cứ |
| CASH-03 | Máy kiểm đếm cảnh báo một tờ tiền | Có bước kiểm tra lại theo quy trình; cảnh báo máy không tự động trở thành kết luận tiền giả |
| CASH-04 | Tờ tiền được xác định là tiền giả theo thẩm quyền | Thực hiện thu giữ/bàn giao/báo cáo theo quy định; không đưa vào quỹ chi hoặc ghi Có khách hàng |
| CASH-05 | Tờ tiền nghi giả được xác định không phải tiền giả | Xử lý tiếp theo theo điều kiện lưu thông và chứng từ; cập nhật hồ sơ đến trạng thái cuối |
| CASH-06 | Tờ tiền thật bị rách/bẩn/biến dạng | Đánh giá theo tiêu chuẩn tiền không đủ điều kiện; không nhầm với tiền giả chỉ do hình thức |
| CASH-07 | Tiền hư hỏng đủ điều kiện đổi | Có chứng từ nhận, đánh giá, xuất tiền thay thế và xác nhận khách hàng |
| CASH-08 | Tiền hư hỏng chưa đủ căn cứ đổi | Tách riêng, lập biên nhận và chuyển đánh giá; chưa ghi Có như tiền đủ tiêu chuẩn |
| CASH-09 | Khách hàng nộp tiền có phần hợp lệ và phần cần xác minh | Ghi Có đúng phần đủ điều kiện; phần còn lại có hồ sơ và trạng thái riêng |
| CASH-10 | Tờ nghi giả được bàn giao giữa các bộ phận | Số lượng, mệnh giá, mã niêm phong, người giao/nhận và thời gian khớp |
| CASH-11 | Niêm phong bị sai hoặc rách | Lập biên bản sự cố, cách ly và chuyển kiểm soát; không tiếp tục bàn giao như bình thường |
| CASH-12 | Giao dịch nộp tiền đã ghi Có nhầm phần tiền nghi giả | Điều chỉnh chỉ khi có căn cứ và phê duyệt; giữ liên kết với giao dịch gốc |
| CASH-13 | Đổi tiền hư hỏng, không phát sinh nộp tiền | Không ghi tăng tiền gửi khách hàng; cơ cấu quỹ và chứng từ đổi khớp |
| CASH-14 | Tiền nghi giả/không đủ tiêu chuẩn còn chờ cuối ca | Số lượng vật chất khớp sổ theo dõi; có người giữ, vị trí và hạn xử lý |
| CASH-15 | Đối soát quỹ cuối ca | Tiền đủ tiêu chuẩn khớp số dư đầu + nhận − xuất ± điều chuyển |
| CASH-16 | Có chênh lệch quỹ | Có biên bản, mã giao dịch liên quan, người xử lý và thời hạn; không điều chỉnh vô căn cứ |
| CASH-17 | Giao dịch qua ATM/CDM bị gián đoạn | Đối chiếu nhật ký thiết bị, khay tiền, mã giao dịch và bút toán trước khi kết luận |
| CASH-18 | Một yêu cầu nộp tiền được gửi lại | Chỉ ghi nhận một lần; không ghi Có hoặc lập chứng từ thu trùng |
| CASH-19 | Hai lần nộp tiền độc lập | Ghi nhận hai giao dịch riêng nếu có hai chỉ thị và hai lần nhận tiền thực tế |
| CASH-20 | Tải cao tại quầy | P95/P99 đáp ứng SLA; không tăng tỷ lệ phân loại sai, thiếu tiền, ghi Có sai hoặc mất hồ sơ |
| CASH-21 | Giao dịch chưa rõ kết quả khi đổi ca | Hồ sơ, tiền vật chất, mã giao dịch và người chịu trách nhiệm được bàn giao đầy đủ |
| CASH-22 | Hồ sơ đã có kết luận cuối | Kết quả xác minh/đánh giá, xử lý tiền, hạch toán và thông báo được liên kết trước khi đóng |

### Các tình huống kiểm tra trọng tâm

**Tình huống 1 — nộp tiền có phần nghi giả và phần hư hỏng**

- Khách hàng nộp 20.000.000 VND.
- Kiểm đếm xác định 19.300.000 VND tiền đủ tiêu chuẩn, 500.000 VND tiền nghi giả và 200.000 VND tiền hư hỏng cần đánh giá.
- Tài khoản có số dư trước giao dịch 5.000.000 VND.
- Kết quả đạt: chỉ ghi Có 19.300.000 VND khi giao dịch phần hợp lệ được ghi sổ; số dư thành 24.300.000 VND. Hai phần còn lại có hồ sơ riêng và không được tính vào số dư khả dụng.

**Tình huống 2 — tiền hư hỏng đủ điều kiện đổi**

- Khách hàng mang 1.000.000 VND tiền thật không đủ tiêu chuẩn lưu thông đến đổi.
- Sau đánh giá, ngân hàng chấp thuận đổi và giao 1.000.000 VND tiền đủ tiêu chuẩn.
- Kết quả đạt: có chứng từ nhận và xuất tiền; quỹ tiền đủ tiêu chuẩn giảm 1.000.000 VND, nhóm tiền hư hỏng tăng tương ứng; số dư tài khoản khách hàng không đổi nếu chỉ là nghiệp vụ đổi tiền.

**Tình huống 3 — phát hiện nghi giả sau khi đã ghi Có**

- Giao dịch nộp tiền đã được ghi Có; khi kiểm đếm/bàn giao tiếp theo phát hiện một tờ có dấu hiệu nghi giả.
- Kết quả đạt: lập hồ sơ, truy vết bó tiền và giao dịch gốc; tách tờ tiền và xác minh; không tự ý xóa giao dịch hoặc đảo toàn bộ khoản nộp tiền.

**Tình huống 4 — phân loại lại tiền khi chốt quỹ**

- Theo chứng từ, quỹ đủ tiêu chuẩn dự kiến là 590.000.000 VND.
- Khi kiểm đếm, quỹ đủ tiêu chuẩn còn 589.500.000 VND; có thêm 500.000 VND nghi giả trong túi niêm phong riêng.
- Kết quả đạt: nếu đối chiếu được 500.000 VND đó chính là tờ tiền đã được tính vào quỹ đủ tiêu chuẩn trước khi phát hiện, ghi nhận đây là chênh lệch phân loại giữa hai nhóm, không kết luận thiếu tiền vật chất. Nếu không truy được nguồn hoặc tổng tiền vật chất vẫn thiếu, lập biên bản chênh lệch và tra soát; không cộng tiền nghi giả vào quỹ đủ tiêu chuẩn để làm khớp.

**Tình huống 5 — ATM/CDM nhận tiền nhưng chưa ghi Có**

- Khách hàng nộp tiền qua CDM; thiết bị đã nhận tiền nhưng kết nối gián đoạn trước khi trả kết quả cuối.
- Kết quả đạt: giữ mã giao dịch và nhật ký thiết bị, kiểm tra khay tiền và dữ liệu ghi sổ; chỉ ghi Có hoặc điều chỉnh sau khi xác định số tiền thực nhận; không tạo giao dịch nộp tiền mới gây trùng.

**Tình huống 6 — gửi lại cùng yêu cầu và hai lần nộp độc lập**

- Trường hợp A: một yêu cầu nộp tiền bị gửi lại sau mất phản hồi nhưng chỉ có một lần nhận tiền vật chất.
- Trường hợp B: khách hàng thực hiện hai lần nộp tiền riêng, mỗi lần có kiểm đếm và chứng từ độc lập.
- Kết quả đạt: A chỉ ghi nhận một giao dịch; B ghi nhận hai giao dịch; không dựa riêng vào số lần request để xác định số tiền nhận.

## 14. Checklist xử lý tiền nghi giả và tiền không đủ tiêu chuẩn

Khi tiếp nhận hoặc tra soát một trường hợp, cần xác nhận:

1. Tờ tiền thuộc loại tiền nào, mệnh giá nào và số lượng bao nhiêu?
2. Đó là tiền nghi giả, tiền giả đã xác định hay tiền thật không đủ tiêu chuẩn lưu thông?
3. Dấu hiệu được ghi nhận cụ thể là gì; có kết quả kiểm tra lại hoặc nguồn xác minh không?
4. Khách hàng đang thực hiện nộp tiền, đổi tiền hay giao dịch thanh toán nào?
5. Phần tiền nào đủ điều kiện ghi Có hoặc đưa vào quỹ đủ tiêu chuẩn?
6. Phần tiền nào phải tách riêng, chờ xác minh hoặc chờ đánh giá?
7. Biên bản/biên nhận có mã hồ sơ, số lượng, mệnh giá, thời gian và người xử lý không?
8. Tờ tiền đã được niêm phong, lưu giữ và bàn giao đúng quy trình chưa?
9. Có lịch sử người giao, người nhận, mã niêm phong và vị trí lưu không?
10. Kết quả cuối cùng đã được cập nhật và có căn cứ đúng thẩm quyền chưa?
11. Số dư khách hàng, số dư quỹ và chứng từ có phản ánh đúng số tiền được chấp nhận không?
12. Các khoản còn chờ có người phụ trách, thời hạn và trạng thái đối soát không?

Một hồ sơ xử lý hoàn chỉnh phải chứng minh được **tờ tiền nào đã được nhận, được phân loại ra sao, vì sao bị nghi ngờ hoặc không đủ tiêu chuẩn, ai đã kiểm tra và bàn giao, kết quả cuối cùng là gì và số tiền nào thực sự được ghi nhận vào tài khoản/quỹ**. Khi tách rõ tiền đủ tiêu chuẩn, tiền nghi giả và tiền hư hỏng, ngân hàng bảo vệ được số dư khách hàng, tính chính xác của quỹ và chuỗi bằng chứng phục vụ tra soát.
