# Xử lý giá thay đổi sau khi sản phẩm đã được thêm vào giỏ

> **Trọng tâm bài học:** Xác định căn cứ giá được phép dùng, tính lại từng lớp tiền và giải thích đúng thay đổi theo dòng trước khi nhận đơn. **Nguyên tắc cốt lõi:** Đồng ý một tổng không thay thế đồng ý đúng nội dung; sau chấp nhận, giá danh mục mới, yêu cầu lặp và tiền đến muộn không được viết lại cam kết hoặc nhân quyền hoàn.

## Mục tiêu học tập

- Phân biệt giá lưu khi thêm giỏ, báo giá có điều kiện và tiền đã chốt của đơn.
- Lập bảng chênh lệch giá, giảm, phí và phân bổ từng đơn vị, kể cả khi tổng không đổi hoặc giá giảm làm tổng tăng.
- Thiết kế mốc kiểm tra, thời hạn bảo lưu và bằng chứng khách đồng ý đúng phiên bản.
- Kiểm chứng nhận đơn khi tranh món cuối, yêu cầu gửi lại hoặc kết quả cũ chưa xác định mà không nhân cam kết.
- Tính quyền hoàn từng phần từ phân bổ lịch sử, phân biệt đang hoàn với hoàn thành công và đối chiếu nhánh thu muộn.

## 1. Giá trong giỏ là dữ kiện có thời điểm, không phải lời hứa vô thời hạn

Khách thêm hai bình nước vào giỏ khi mỗi bình có giá 300.000đ. Sau đó người bán đổi giá thành 320.000đ. Khi khách quay lại, có ít nhất ba câu hỏi khác nhau: dòng giỏ phải hiển thị giá nào, tổng tiền cần xác nhận là bao nhiêu và đơn đã được chấp nhận trước đó có bị sửa giá không? Nếu chỉ viết “cập nhật theo giá mới”, nhóm phát triển vẫn có thể tạo ra nhiều hành vi trái ngược nhau.

Cần phân biệt **ý định mua được lưu trong giỏ**, **báo giá áp dụng cho một phiên bản giỏ** và **cam kết của đơn đã được chấp nhận**. Lưu ý định không tự tạo quyền mua theo giá cũ. Ngược lại, cập nhật giá danh mục không tự cho phép viết lại giá của một đơn đã được cửa hàng chấp nhận. Ranh giới giữa hai điều này phải được thể hiện bằng sự kiện nghiệp vụ rõ ràng.

Bài học tập trung vào việc phân tích thay đổi giá có thể làm khách trả khác đi, mất hoặc được thêm ưu đãi, phải xác nhận lại nội dung nào và sau này được hoàn bao nhiêu cho từng đơn vị. Đây không phải bài thiết kế công cụ quản lý bảng giá tổng quát. Thanh toán và tồn kho chỉ xuất hiện ở các điểm quyết định giá nào còn được chấp nhận, có thể giao hàng hay không và có phát sinh nghĩa vụ hoàn tiền hay không.

### 1.1. Bốn kết quả không được đánh đồng

| Kết quả | Ý nghĩa | Chưa có nghĩa là |
|---|---|---|
| Hiển thị giá cập nhật | Khách nhìn thấy dữ kiện giá hiện tại của một dòng | Khách đã chấp nhận thay đổi hoặc đã giữ được hàng |
| Tạo báo giá mới | Đã tính được một phương án gồm hàng, giảm, phí và tổng | Báo giá vô thời hạn hoặc đã thành đơn |
| Khách đồng ý báo giá | Khách xác nhận một phiên bản và phạm vi mua cụ thể | Tồn, lượt mã hay nguồn điểm chắc chắn đủ để nhận đơn |
| Chấp nhận đơn | Đã chốt cam kết theo chính sách và có kết quả đơn xác định | Hệ thống được phép tái tính đơn theo bảng giá hiện tại |

Một yêu cầu đặt hàng có thể đang chưa biết kết quả. Trường hợp ấy không được vội coi giỏ vẫn hoàn toàn tự do để tính và đặt lại theo giá mới. Trước tiên phải tra cứu đúng ý định đã gửi: đã có đơn, đã thất bại rõ ràng hay còn cần tiếp tục xác minh. Nếu đơn cũ đã được chấp nhận, yêu cầu lặp phải trả về chính đơn đó.

### 1.2. Thông báo phải phản ánh thay đổi thật sự

Thông báo “giá đã đổi” quá chung để khách quyết định. Một kết quả hữu ích nêu được dòng nào đổi, giá đơn vị trước và sau, lượng được chọn, khoản giảm hoặc phí chịu ảnh hưởng và tổng mới. Nếu tổng không đổi nhưng giá trị phân bổ của từng món thay đổi, khách vẫn cần thấy điều đó vì quyền hoàn từng phần có thể khác.

Không dùng giá gạch ngang, giá tham khảo hoặc số tiền tiết kiệm quảng bá làm căn cứ thu. Dữ liệu cần xác nhận là giá bán áp dụng cho cấu hình và điều kiện mua cụ thể, sau đó là kết quả các lớp tính tiền của đúng phạm vi đặt.

## 2. Nhận diện đúng giá và đúng đối tượng bị thay đổi

### 2.1. Cùng mã sản phẩm chưa chắc là cùng một giá áp dụng

Một bình 750 ml, màu đen, do nhà bán An cung cấp và giao thông thường không nhất thiết cùng điều kiện với bình cùng mã do nhà bán Bình cung cấp, bình có khắc tên hoặc bình mua theo bộ. Vì vậy, trước khi so giá cũ và mới, cần biết đang so cùng lựa chọn mua hay hệ thống đã ngầm đổi sang một lựa chọn khác.

Các khác biệt cần xét tùy mô hình kinh doanh:

- Mã biến thể, dung tích, màu và đơn vị tính như chiếc, cặp hoặc hộp.
- Nhà bán và chào bán cụ thể mà khách đã chọn.
- Cấu hình bổ sung có thu phí, như khắc tên hoặc phụ kiện kèm bắt buộc.
- Vai trò dòng: mua lẻ, thành phần bộ, quà giá 0 hoặc món mua kèm có điều kiện.
- Bậc số lượng, loại khách hoặc điều kiện giá đã được công bố cho phạm vi mua.
- Kênh, đồng tiền và vùng áp dụng nếu thực sự làm thay đổi giá của giao dịch.

Đổi nhà bán vì nhà bán cũ ngừng bán không phải chỉ “làm mới giá”. Cần báo thay thế và xin quyết định phù hợp. Tương tự, một món quà chuyển từ giá 0 sang giá bán lẻ không được âm thầm trở thành món khách phải mua.

### 2.2. Tách các lớp tiền để tìm đúng nguồn chênh lệch

| Lớp | Ví dụ | Câu hỏi phân tích |
|---|---|---|
| Giá tham khảo | Giá niêm yết dùng để so sánh | Chỉ đổi thông tin quảng bá hay đổi số phải thu? |
| Giá bán trước ưu đãi | 320.000đ mỗi bình | Giá nào áp dụng cho đúng biến thể và bậc lượng? |
| Giảm ở dòng hoặc bộ | Bộ được giảm 40.000đ | Thay giá có làm đổi giá bộ hoặc quyền kết hợp không? |
| Giảm cấp giỏ | Mã giảm 100.000đ | Nền xét ngưỡng, tập nhận giảm và trần có đổi không? |
| Phí khách phải trả | Phí giao sau hỗ trợ | Tổng hàng mới có còn đủ ngưỡng hỗ trợ không? |
| Nguồn thanh toán | Ngân hàng, số dư mua hàng | Đây là nguồn trả, không phải một lần giảm giá khác |

Báo cáo chênh lệch nên chỉ rõ “giá trước mã tăng 40.000đ, mã giữ nguyên, phí giữ nguyên, tổng tăng 40.000đ”, thay vì gán toàn bộ chênh lệch cho sản phẩm đầu tiên. Nếu giá mới làm mất mã, phần mất giảm phải được nêu riêng.

### 2.3. Phạm vi so sánh là phần khách đang tiến hành mua

Giỏ có thể lưu năm dòng nhưng chỉ ba dòng được chọn để đặt. Nếu chính sách xét mã trên phần đã chọn, giá hai dòng chưa chọn không được làm giỏ mua hiện tại vượt ngưỡng. Hệ thống có thể hiển thị thông tin mới cho các dòng ấy, nhưng phải tách rõ tổng của phần chọn và tổng tham khảo của toàn giỏ.

Một dòng bộ có thể đại diện nhiều thành phần vật lý. Thay giá một thành phần không tự cho phép đổi một phần giá bộ đã được chốt trong báo giá còn được bảo lưu. Cần nêu rõ bộ lấy giá chung cố định, tổng thành phần hay công thức khác và mốc nào được tính lại.

## 3. Chọn chính sách giá và xác định mức cam kết

Không có một kết quả duy nhất cho mọi cửa hàng. Đặc tả phải chọn chính sách, điều kiện và ngoại lệ của cửa hàng, không để mỗi màn hình tự quyết định. Các phương án dưới đây là lựa chọn nghiệp vụ mẫu, không phải quy định mặc định của mọi nền tảng.

### 3.1. Ba chính sách thường cần phân biệt

| Chính sách được chọn | Trước khi nhận đơn | Dữ liệu cần giữ | Điều phải nói rõ với khách |
|---|---|---|---|
| Giá tại lúc chấp nhận | Báo giá có thể phải làm mới trước khi nhận | Phiên bản giá, giỏ, báo giá và sự đồng ý | Lưu giỏ không giữ giá; tổng mới cần xác nhận khi có thay đổi đáng kể |
| Bảo lưu báo giá có hạn | Dùng giá đã được cấp nếu đủ điều kiện còn hiệu lực | Mã báo giá, nội dung, hạn, phạm vi, điều kiện vô hiệu | Giá được bảo lưu đến mốc nào, có bao gồm giảm/phí không |
| Bảo lưu có điều kiện | Giữ một số lớp, tính lại lớp khác theo hợp đồng đã nêu | Từng lớp được giữ, điều kiện và phiên bản | “Giữ giá hàng” có thể không đồng nghĩa giữ mã, phí hoặc quyền quà |

Ở mọi phương án, giá đã được đơn chấp nhận phải được quản lý theo cam kết của đơn. Điều chỉnh đơn sau đó là một nghiệp vụ riêng có căn cứ và lịch sử. Không chạy lại quy tắc giá giỏ để âm thầm thay tiền của đơn.

### 3.2. Nếu bảo lưu báo giá, phải trả lời đủ các câu hỏi

1. Hạn được tính từ lúc nào và dùng múi giờ nào?
2. Tại đúng thời điểm kết thúc, báo giá còn hợp lệ hay đã hết?
3. Thay số lượng, biến thể, nhà bán, địa chỉ hoặc phương án giao có làm mất bảo lưu không?
4. Bảo lưu giá hàng có giữ cả mã giảm, hỗ trợ giao và quà không?
5. Nếu mặt hàng ngừng bán hoặc không còn nguồn đáp ứng, có được nhận đơn chỉ vì còn hạn giá không?
6. Khi đặt hàng đang chưa rõ kết quả và báo giá hết hạn, tra cứu ý định cũ như thế nào?
7. Một báo giá có được dùng cho nhiều đơn hay chỉ một lần chấp nhận?

Ví dụ định nghĩa hạn theo khoảng nửa mở: báo giá có hiệu lực từ 10:00 đến trước 10:05, tính theo UTC+7. Chấp nhận lúc 10:04:59 hợp lệ về thời gian; lúc 10:05:00 cần báo giá mới. Đó chỉ là kiểm tra hiệu lực giá, không tự chứng minh còn hàng. Không trộn đồng hồ báo giá với hạn giỏ hoặc hạn giữ hàng.

### 3.3. Đừng biến thông báo lỗi giá thành thay đổi đơn không minh bạch

Nếu phát hiện một mức giá có vấn đề trước nhận đơn, hệ thống cần thể hiện dòng bị chặn hoặc báo giá mới theo quy trình đã duyệt. Nếu phát hiện sau nhận đơn, phải đi theo quy trình xử lý cam kết của đơn và quyền khách hàng tương ứng. Bài này không đặt ra ngoại lệ cho phép tự hủy đơn hoặc tự thu thêm chỉ vì giá danh mục thay đổi.

## 4. Xác định lúc kiểm tra và lúc cần khách đồng ý lại

### 4.1. Ma trận mốc kiểm tra

| Mốc | Việc cần làm | Kết quả có thể có |
|---|---|---|
| Thêm hàng | Kiểm tra đúng lựa chọn, giá dự kiến và ràng buộc | Lưu ý định và bản giá tham chiếu có thời điểm |
| Mở lại giỏ | So với giá đủ điều kiện hiện tại hoặc bảo lưu còn hiệu lực | Không đổi; có chênh lệch; không còn mua được; chưa xác định |
| Sửa số lượng hoặc cấu hình | Tính lại bậc và các phụ thuộc | Báo giá phiên bản mới, có thể mất sự đồng ý cũ |
| Chọn phần giỏ để đặt | Tính trên đúng tập hàng được chọn | Ngưỡng mã/quà/phí của phần mua, không của toàn giỏ |
| Chuyển sang xác nhận | Có một báo giá nhất quán để khách đọc | Phiên bản có nội dung và tổng rõ ràng |
| Chấp nhận yêu cầu đặt | Kiểm tra bản được đồng ý và điều kiện chấp nhận | Một đơn đúng bản, hoặc chênh lệch/chặn/đang xác minh |
| Nhận tiền hoặc giao sau nhận đơn | Đối chiếu với cam kết đơn, không lấy giá mới | Giữ nguyên tiền đơn; xử lý thiếu hàng/tiền muộn theo nhánh riêng |

Kiểm tra càng nhiều lần không đồng nghĩa an toàn hơn nếu mỗi lần tạo một bản tiền khác mà không có quan hệ phiên bản. Mục tiêu là không thu theo nội dung khách chưa đồng ý và không bỏ lỡ điều kiện đã mất hiệu lực tại mốc nhận đơn.

### 4.2. Giá tăng, giảm và không đổi tổng

- **Giá tăng:** không tự thu mức mới bằng sự đồng ý cũ. Thể hiện tăng ở dòng nào, tác động lớp nào, tổng mới và quyền sửa hoặc bỏ mua.
- **Giá giảm:** có thể có chính sách tự làm mới báo giá dự kiến, nhưng phải thông báo đủ chênh lệch thực tế. Giảm giá đơn vị vẫn có thể làm mất mã hoặc quà; không mặc định toàn bộ thay đổi có lợi.
- **Tổng không đổi:** cần so cả dòng, thành phần, quyền và phí. Nếu một phần trả giảm đi còn phần khác tăng lên, tiền hoàn từng món sẽ khác dù tổng giống nhau.
- **Chỉ đổi giá tham khảo:** nếu số phải trả và mọi điều kiện cam kết thực sự không đổi, không cần giả lập một thay đổi tiền. Tuy nhiên, không để nhãn so sánh khiến khách hiểu sai mức được hưởng.

### 4.3. Sự đồng ý phải trỏ tới nội dung cụ thể

Một cờ `đã đồng ý = có` ở cấp giỏ là chưa đủ. Cần xác định khách đồng ý báo giá nào cho tập dòng nào, lượng nào, cấu hình nào, tổng nào và điều kiện quyền lợi nào. Khi một thành phần có ý nghĩa thay đổi, phải vô hiệu hóa sự đồng ý không còn phù hợp theo chính sách.

Nếu khách bấm xác nhận đúng lúc giá mới có hiệu lực, kết quả cần duy nhất: hoặc nhận đơn theo bản vẫn được chính sách cho phép, hoặc trả báo giá mới để xác nhận. Không được tạo đơn giá mới rồi báo giá cũ trên màn hình thành công.

## 5. Tính lại toàn bộ quan hệ tiền, không chỉ thay ô đơn giá

### 5.1. Chọn trình tự có thể kiểm tra

Một trình tự mẫu cho bài này:

1. Chốt tập dòng được mua, cấu hình, nhà bán và số lượng đang được xét.
2. Xác định giá hàng trước ưu đãi theo đúng phiên bản hoặc bảo lưu.
3. Áp dụng giá bộ/bậc và khoản giảm ở dòng nếu chính sách có.
4. Tính nền xét ngưỡng và tập hàng nhận giảm cấp giỏ.
5. Phân bổ khoản giảm đến dòng rồi đến đơn vị cần theo dõi.
6. Tính lại quyền quà, hỗ trợ giao và phí khách phải trả trên đúng nền.
7. Kiểm tra tổng các thành phần tiền bằng tổng phải trả.
8. So kết quả mới với bản trước, giải thích thay đổi và xin đồng ý đúng bản.

Trình tự thực tế có thể khác nhưng phải được nêu rõ. Không suy rằng cùng phần trăm giảm thì có thể đổi chỗ mọi phép tính. Một khoản giảm theo ngưỡng và một khoản đổi điểm có thể dùng các nền khác nhau.

### 5.2. Các bất biến cần giữ

- Tổng tiền hàng ròng của các đơn vị bằng tiền hàng ròng của các dòng và bằng tổng hàng sau giảm.
- Một khoản giảm cấp giỏ được phân bổ đúng một lần, chỉ vào các dòng đủ điều kiện.
- Giá trị ròng của mỗi đơn vị không âm và không vượt căn cứ trước giảm của chính đơn vị ấy.
- Tổng phải thu bằng hàng ròng cộng các khoản phí khách thực trả trong phạm vi.
- Số dư mua hàng dùng để thanh toán không bị trừ thêm như một khoản giảm giá khác.
- Tiền hoàn của một đơn vị sau nhận đơn dựa trên bản phân bổ của đơn và chính sách trả, không dựa vào giá đang hiển thị ở giỏ khác.

Với số tiền nguyên đồng, cần định nghĩa cách xử lý phần dư. Có thể dùng tỷ trọng, lấy phần nguyên rồi cấp đồng dư theo phần lẻ giảm dần, hòa thì theo định danh ổn định đã lưu. Đổi thứ tự hiển thị dòng không được đổi phần dư của đơn đã chốt.

### 5.3. Giá giảm có thể làm tổng tăng

Ca độc lập: A có hai chiếc, B một chiếc 400.000đ. Mã giảm 100.000đ nếu tiền hàng trước mã từ 900.000đ; phí cố định 30.000đ, không có ưu đãi khác.

| Giá một A | Nền trước mã | Quyền dùng mã | Hàng sau mã | Tổng khách trả |
|---:|---:|---|---:|---:|
| 250.000đ | 900.000đ | Có, giảm 100.000đ | 800.000đ | 830.000đ |
| 249.000đ | 898.000đ | Không, dưới ngưỡng | 898.000đ | 928.000đ |

Giá hai A giảm tổng cộng 2.000đ nhưng mất 100.000đ giảm, nên tổng tăng 98.000đ. Thông báo “sản phẩm đã giảm giá, tiếp tục thanh toán” che mất điều quan trọng. Khách cần thấy lý do mất mã và tổng mới, rồi tự chọn mua tiếp, sửa giỏ hoặc dừng.

## 6. Ví dụ hoàn chỉnh: giá A tăng và báo giá mới trước chấp nhận

### 6.1. Dữ kiện và chính sách mẫu

Toàn bộ thời điểm của ca này theo UTC+7. Các nhánh thay thế nêu sau không cộng dồn vào ca chính.

- Giỏ G-21 có L-A: hai bình A cùng cấu hình, nhà bán An, đơn vị chiếc; L-B: một túi B, cùng nhà bán.
- Bản giá P1 áp dụng trước 10:00: A 300.000đ/chiếc, B 400.000đ/chiếc.
- Từ 10:00, P2 áp dụng A 320.000đ/chiếc; B vẫn 400.000đ.
- Mã M100 giảm cố định 100.000đ nếu hàng mua trước mã từ 900.000đ. Cả A và B đều nhận giảm theo tỷ trọng tiền trước mã. Không có giảm dòng hoặc giảm bộ.
- Phí giao khách trả 30.000đ, cố định trong ca; không nhận giảm từ M100.
- Cửa hàng dùng giá tại mốc chấp nhận, không bảo lưu P1 chỉ vì đã thêm giỏ. Khi kết quả tiền thay đổi, khách phải đồng ý báo giá mới.
- Ca chính chấp nhận toàn bộ hoặc không nhận phần nào; không tự bỏ B hoặc tự tăng phí để cứu một phương án.
- Khi đã chấp nhận O-21, giá và phân bổ được giữ cho đơn. Mã không được khôi phục chỉ vì khách trả một phần.
- Khi trả hợp lệ một đơn vị, bảo lưu giá ròng các đơn vị còn giữ, không thu hồi mã và không hoàn phí giao trong ca này. Đây là chính sách ví dụ, không suy thành mặc định cho mọi cửa hàng.

### 6.2. Bản Q1 khách từng xem

Lúc 09:50 khách thêm A:2 và B:1. Tiền trước mã là 600.000 + 400.000 = 1.000.000đ. M100 còn đủ điều kiện; giảm theo tỷ trọng 60:40.

| Dòng/đơn vị | Trước mã | Phân bổ M100 | Ròng |
|---|---:|---:|---:|
| A-1 | 300.000đ | 30.000đ | 270.000đ |
| A-2 | 300.000đ | 30.000đ | 270.000đ |
| B-1 | 400.000đ | 40.000đ | 360.000đ |
| Tổng hàng | 1.000.000đ | 100.000đ | 900.000đ |

Cộng phí 30.000đ, Q1 hiển thị 930.000đ. Đây là kết quả dự kiến của G-21 ở thời điểm ấy, chưa phải quyền được mua vô thời hạn theo P1.

### 6.3. Bản Q2 sau khi P2 có hiệu lực

Lúc 10:02 khách mở xác nhận. Giỏ vẫn gồm A:2 và B:1; chỉ giá A đổi. Nền trước mã mới là 640.000 + 400.000 = 1.040.000đ. M100 vẫn đủ ngưỡng và vẫn giảm 100.000đ.

Phân bổ tỷ trọng trước mã:

```text
Giảm cho L-A lý tưởng = 100.000 × 640.000 / 1.040.000
                      = 61.538,461538... đồng
Giảm cho L-B lý tưởng = 100.000 × 400.000 / 1.040.000
                      = 38.461,538461... đồng

Lấy phần nguyên: L-A 61.538; L-B 38.461, tổng 99.999
Đồng dư cấp L-B do phần lẻ lớn hơn
Chốt: L-A giảm 61.538; L-B giảm 38.462
```

L-A có hai đơn vị tương đương, chia đều 61.538đ giảm thành 30.769đ mỗi chiếc.

| Dòng/đơn vị | Trước mã P2 | Giảm đã chốt Q2 | Hàng ròng Q2 |
|---|---:|---:|---:|
| A-1 | 320.000đ | 30.769đ | 289.231đ |
| A-2 | 320.000đ | 30.769đ | 289.231đ |
| B-1 | 400.000đ | 38.462đ | 361.538đ |
| Tổng | 1.040.000đ | 100.000đ | 940.000đ |

Q2 phải thu 940.000 + 30.000 = **970.000đ**. So Q1: tiền trước mã tăng 40.000đ; tổng mã không đổi; phí không đổi; tổng phải trả tăng 40.000đ. Tuy nhiên, tiền ròng B cũng đổi từ 360.000đ thành 361.538đ do tỷ trọng phân bổ mã thay đổi. Chỉ nêu A tăng giá nhưng giữ phân bổ cũ sẽ khiến tổng hoặc quyền hoàn theo dòng không còn đúng quy tắc đã chọn.

### 6.4. Quyết định cần thể hiện cho khách

Kết quả xác nhận lại cần chỉ ra:

- A tăng từ 300.000đ lên 320.000đ mỗi chiếc; lượng hai chiếc không đổi.
- M100 vẫn giảm tổng cộng 100.000đ, nhưng phân bổ trên A/B được tính lại.
- Phí 30.000đ không đổi; tổng từ 930.000đ thành 970.000đ.
- Khách có thể đồng ý Q2, sửa lượng/cấu hình hoặc bỏ mua; chưa được tự thu theo Q2 khi chỉ có đồng ý Q1.
- Hàng có thể mua là kết quả kiểm tra hiện tại, không tự nghĩa là đã được giữ.

Lúc 10:04 khách đồng ý Q2. Cửa hàng kiểm tra đủ A:2, B:1, lượt M100 và các điều kiện đặt rồi chấp nhận O-21 theo Q2. Định danh ý định I-21 được liên kết với O-21. Bản Q2 và phân bổ của nó trở thành căn cứ tiền của đơn.

### 6.5. Sau nhận đơn và khi trả một phần

Ca chính: giữ hàng hợp lệ cho O-21, thực thu 970.000đ và giao đủ. Đến 10:05 danh mục tăng giá A lần nữa thành 330.000đ cũng không sửa O-21. Đơn phải còn A-1/A-2 mỗi chiếc ròng 289.231đ; B ròng 361.538đ; phí 30.000đ.

Khách được chấp nhận trả A-1. Theo chính sách mẫu, quyền hoàn tiền hàng là **289.231đ**, không phải 320.000đ, 330.000đ hoặc 270.000đ. Khi khoản hoàn thành công:

```text
Đã thu                           970.000đ
Hoàn A-1                         289.231đ
Tiền còn giữ                     680.769đ

A-2 còn giữ                      289.231đ
B-1 còn giữ                      361.538đ
Phí không hoàn                    30.000đ
Tổng nghĩa vụ còn lại            680.769đ
```

Yêu cầu trả được gửi lại khi hoàn đang chờ không làm tăng quyền hoàn. Khi cùng thông báo hoàn thành công tới hai lần, chỉ một khoản 289.231đ được ghi thành công. Nhận hàng về kho kiểm tra và hoàn tiền là hai trục riêng; hàng nhận lại không tự được cộng vào tồn có thể bán trước khi đủ điều kiện.

### 6.6. Sản phẩm bàn giao DG-G21: từ chênh lệch đến một quyền hoàn

Bộ DG-G21 dùng nguyên dữ kiện mục 6.1–6.5. Để nghiệm thu được cả tiền và lời hứa hàng, cố định thêm: nguồn W21 lúc bắt đầu có A:2/B:1 có thể cam kết, không có giao dịch khác trong ca chính; chấp nhận lúc 10:04 tạo giữ A:2/B:1 chờ thu đến trước 10:19. Thu đủ lúc 10:06 chuyển lượng ấy sang phục vụ O-21, không trừ thêm một lần khỏi khả dụng. Xuất/giao đủ diễn ra sau đó. Các nhánh hàng thiếu hoặc tiền muộn là ca thay thế độc lập, không nhập thêm vào ca chính.

**Bản quyết định hoàn chỉnh để bàn giao:**

| Thành phần của DG-G21 | Giá trị và quy tắc đã chốt | Bằng chứng cần đối chiếu |
|---|---|---|
| Phạm vi mua | G-21, L-A gồm A-1/A-2 cùng cấu hình và nhà bán An; L-B gồm B-1 | Không thay nhà bán/cấu hình, không tự bỏ B |
| Giá được xét | P1 trước 10:00; P2 từ 10:00; không bảo lưu P1 | Q1 dự kiến 930.000đ, Q2 cần đồng ý 970.000đ |
| Kết quả mới | A-1/A-2 ròng 289.231đ; B-1 ròng 361.538đ; phí 30.000đ | Tổng ròng hàng 940.000đ; tổng giảm 100.000đ |
| Đồng ý | Khách đồng ý Q2 lúc 10:04 cho đúng A:2/B:1 và các lớp tiền | Đồng ý Q1 hoặc cờ đồng ý không kèm phiên bản không đủ |
| Ý định và nhận đơn | I-21 cùng Q2 nhận một O-21 nếu đủ giá, hàng, quyền và điều kiện | Cùng I-21 khác nội dung trả xung đột; chưa rõ thì xác minh |
| Thực hiện | Giữ rồi chuyển phục vụ đúng A:2/B:1; thu một lần 970.000đ | Hạn chờ thu cũ không giải phóng lượng của đơn đã chuyển phục vụ |
| Trả và hoàn | R21-A1 nhận trả đúng A-1; RF21-A1 có quyền 289.231đ | Khi đang chờ phải chiếm quyền tương ứng; kết quả lặp không cộng thêm |
| Kết thúc | Sau RF21-A1 thành công, giữ ròng 680.769đ | Khớp A-2 289.231 + B-1 361.538 + phí 30.000; A-1 vào khu kiểm tra |

Trong sổ dưới đây, T là tiền thực thu của O-21, H là hoàn đã thành công, P là khoản hoàn đang xử lý. P không phải tiền đã trả khách nhưng phải chiếm hạn mức để ngăn lệnh lặp; khi thành công, cùng một khoản chuyển từ P sang H, không cộng vào cả hai.

| Mốc/sự kiện | Quyết định giá và cam kết | Hàng hoặc nguồn giữ | Sổ tiền T/H/P |
|---|---|---|---|
| CS00 — 09:50 thêm giỏ | Lưu Q1 dự kiến, chưa có cam kết giá P1 vô thời hạn | Chưa giữ A/B | 0/0/0 |
| CS01 — 10:02 làm mới | Lập Q2, giải thích tổng tăng 40.000đ và phân bổ B thay đổi | Kiểm tra khả dụng chưa bằng giữ | 0/0/0; đề xuất thu 970.000đ |
| CS02 — 10:04 đồng ý và chấp nhận | I-21 nhận O-21/Q2 đúng bản, một lượt M100 | W21 giữ A:2/B:1, khả dụng mới A:0/B:0 trong giả định | 0/0/0; nghĩa vụ 970.000đ |
| CS03 — gửi lại I-21 sau danh mục tăng tiếp | Trả O-21 cũ, không tái tính tiền hoặc tạo đơn khác | Giữ vẫn đúng A:2/B:1 | Không thêm nghĩa vụ hoặc lệnh thu |
| CS04 — 10:06 thu đủ, rồi xuất/giao | O-21 giữ phân bổ Q2, không nhận P3 | Chuyển phục vụ rồi xuất đủ một lần; không nhân giữ | 970.000/0/0 |
| CS05 — R21-A1 được nhận trả và RF21-A1 gửi đi | Duyệt tiền hàng theo Q2; không lấy giá hiện tại | Nhận một A-1 vào kiểm tra, chưa tự trở thành hàng có thể bán | 970.000/0/289.231 |
| CS06 — yêu cầu trả được gửi lại khi RF21-A1 chưa rõ | Trả trạng thái cùng hồ sơ; hồ sơ thứ hai nhắm A-1 cũng không được cấp trùng | Không nhận tăng lượng trả | Vẫn 970.000/0/289.231 |
| CS07 — RF21-A1 thành công, thông báo lặp | Một quyền hoàn được thực hiện xong | A-2/B-1 vẫn là lượng khách giữ | 970.000/289.231/0; ròng 680.769đ |

**Bốn lý do thiết kế:**

1. **So tiền ở từng lớp và từng đơn vị:** tổng tăng 40.000đ chưa cho biết B cũng đổi giá ròng do phân bổ. Lưu cả hai bản giúp giải thích chênh lệch và tránh dùng 360.000đ cũ khi xử lý B của đơn Q2.
2. **Gắn đồng ý với Q2 và I-21:** đây là ranh giới giữa khách đã nhìn thấy một đề xuất với cửa hàng đã nhận một giao dịch. Mất phản hồi không phải lý do thay I-21 để nhận đơn lần nữa.
3. **Tách quyền giá khỏi nguồn hàng:** giá hợp lệ là điều kiện cần, không cấp lại món cuối đã thuộc khách khác. Giữ, chuyển phục vụ và xuất là các bước nối tiếp của cùng lượng, không phải ba lần cam kết cộng dồn.
4. **Theo quyền hoàn bằng đơn vị và trạng thái tiền:** R21-A1 được chấp nhận xác định số phải hoàn; RF21-A1 đang chờ chưa là đã hoàn nhưng vẫn ngăn nhân khoản. Vì vậy vừa đối soát đúng tiền ròng vừa không hoàn lại một A-1 hai lần.

**Bộ Given–When–Then dùng nghiệm thu DG-G21:**

| Mã | Given — điều kiện | When — sự kiện | Then — kết quả kiểm chứng |
|---|---|---|---|
| CS-G1 | Q1/P1 đã được xem, P2 có hiệu lực, chưa có đơn | Mở xác nhận lúc 10:02 | Q2 970.000đ; chỉ rõ A tăng, giảm vẫn 100.000đ, B ròng 361.538đ; không tự nhận bằng đồng ý Q1 |
| CS-G2 | Khách đồng ý Q2, đủ A:2/B:1 và quyền M100 | Chấp nhận I-21 lúc 10:04 | Một O-21/Q2 với phân bổ 289.231/289.231/361.538, phí 30.000đ; giữ đúng lượng một lần |
| CS-G3 | O-21 đã nhận nhưng trình duyệt chưa biết; sau đó giá đổi | Gửi lại cùng I-21/Q2 | Trả O-21 hiện tại; không đổi phân bổ, thêm giữ/lượt/thu hoặc tạo đơn P3 |
| CS-G4 | O-21 thu đủ và chuyển phục vụ lúc 10:06 | Tác vụ hạn chờ thu cũ chạy lúc 10:19 | Không giải phóng A/B của nghĩa vụ đang phục vụ bằng dữ kiện cũ |
| CS-G5 | O-21 thu/giao đủ, A-1 đủ điều kiện trả và chưa có hồ sơ nhận trả trước | Chấp nhận R21-A1, gửi RF21-A1 rồi nhận lại yêu cầu | Một quyền 289.231đ; P vẫn 289.231đ, H vẫn 0đ, không tạo khoản thứ hai |
| CS-G6 | RF21-A1 đang chờ | Xác nhận thành công cùng giao dịch đến hai lần | H 289.231đ, P 0đ, ròng 680.769đ một lần; không tự tăng tồn bán cho A-1 |
| CS-G7 | Nhánh độc lập trước CS02: B cuối đã thuộc khách khác | I-21 yêu cầu nhận đủ Q2 | Không nhận đơn chỉ A hoặc tiếp tục dùng nền gồm B; giải quyết nguồn tạm, báo thiếu điều kiện |
| CS-G8 | Nhánh độc lập thay CS04: hết giữ hợp lệ 10:19, giải phóng, B thuộc đơn khác; không tiếp tục | Thực thu muộn 970.000đ lúc 10:22 và thông báo lặp | T 970.000đ một lần, mở P 970.000đ một lần; sau hoàn thành công lặp H 970.000đ/P 0đ, ròng 0đ; không khôi phục hàng |

CS-G7 và CS-G8 không phải bước tiếp theo sau CS07. Ở nhánh CS-G8, không phát sinh thêm khoản 289.231đ của A-1: đơn không được thực hiện, nên đối chiếu cuối là hoàn đúng khoản thực thu 970.000đ theo giả định mục 10.2.

## 7. Những biến thể giá làm lộ yêu cầu còn thiếu

### 7.1. Tổng giữ nguyên nhưng quyền hoàn thay đổi

Ca độc lập với P2: từ P1, A đổi thành 325.000đ, B đổi thành 350.000đ. Tổng trước mã vẫn 1.000.000đ; M100 vẫn 100.000đ; phí vẫn 30.000đ; tổng vẫn 930.000đ.

| Thành phần | Q1 theo P1 | Báo giá thay thế | Chênh lệch |
|---|---:|---:|---:|
| Hai A trước mã | 600.000đ | 650.000đ | +50.000đ |
| B trước mã | 400.000đ | 350.000đ | −50.000đ |
| Một A ròng | 270.000đ | 292.500đ | +22.500đ |
| B ròng | 360.000đ | 315.000đ | −45.000đ |
| Tổng phải trả | 930.000đ | 930.000đ | 0đ |

Dùng quy tắc “tổng không đổi thì khỏi cập nhật bản xác nhận” sẽ bỏ qua thay đổi quyền hoàn B từ 360.000đ xuống 315.000đ. Báo giá và sự đồng ý cần bao gồm nội dung theo dòng đủ để giải thích giao dịch, không chỉ con số tổng.

### 7.2. Một giá về 0 hoặc biến mất

Giá bằng 0 là một giá trị; không có giá là không xác định được số phải trả. Không dùng 0 để thay một kết quả tra giá thất bại. Nếu thiếu giá có thể chặn dòng hoặc chặn toàn bộ phần mua theo chính sách, nhưng không được bán miễn phí vì một nguồn dữ liệu chưa trả lời.

Nếu một món mua trở thành quà có điều kiện, cần làm rõ vai trò dòng và điều kiện tạo quyền. Không chỉ đổi ô giá thành 0 rồi giữ nguyên mọi quy tắc lượng và hoàn. Nếu quà mất điều kiện khi cập nhật giỏ, phải hiển thị mất quyền quà; không tự chuyển quà thành hàng bán có thu tiền.

### 7.3. Đổi bậc số lượng và giới hạn mua

Khách giảm A từ ba xuống hai có thể rời bậc giá. Khi đó mỗi đơn vị còn lại cũng có giá mới. Cần giải thích cả thay lượng và thay bậc, không chỉ lấy giá đơn vị cũ nhân lượng mới. Nếu dòng thuộc bộ, việc giảm một thành phần có thể làm cấu hình không hợp lệ; hệ thống phải xử lý phạm vi bộ theo chính sách thay vì giữ giá bộ cho cấu hình thiếu món.

### 7.4. Hết một phần dữ liệu khi làm mới

Một nguồn trả giá A mới, nguồn quyền mã chưa trả lời. Chưa đủ để công bố tổng cuối chắc chắn. Có thể hiển thị trạng thái đang tính lại hoặc phần dữ kiện đã biết, nhưng không cho khách hiểu rằng toàn bộ Q2 đã hoàn tất. Không ghép A của lần tính mới, giảm của lần cũ và phí của một địa chỉ khác thành một “báo giá” không có căn cứ chung.

## 8. Nhiều tab, yêu cầu gửi lại và phản hồi đến sai thứ tự

### 8.1. Giữ phiên bản để không hồi sinh giá cũ

Tab X gửi làm mới giỏ v7 và nhận Q2. Tab Y còn hiển thị Q1. Nếu Y gửi đặt theo Q1 sau khi P2 có hiệu lực và không có bảo lưu, không được nhận đơn giá mới mà vẫn xem đó là sự đồng ý giá cũ. Kết quả phải yêu cầu xử lý chênh lệch hoặc trả đơn đã tồn tại nếu đây là yêu cầu lặp của một ý định đã thành công.

Phản hồi Q1 đến muộn không được ghi đè màn hình Q2. Cần giữ quan hệ giữa yêu cầu, phiên bản đầu vào và kết quả. “Phản hồi đến sau” không có nghĩa “kết quả mới hơn về nghiệp vụ”.

### 8.2. Phân biệt gửi lại với ý định mua mới

| Tình huống | Kết quả cần đạt |
|---|---|
| Cùng I-21, cùng nội dung, O-21 đã nhận | Trả O-21 với tiền đã chốt; không đặt lại theo giá mới |
| Cùng I-21 nhưng đổi từ Q2 sang Q3 | Báo xung đột nội dung; không âm thầm thay cam kết của I-21 |
| Ý định mới I-22 sau khi I-21 thất bại rõ ràng | Đánh giá theo báo giá và chính sách đủ điều kiện cho I-22 |
| Chưa rõ I-21 có đơn hay không | Tra cứu/tiếp tục xác minh; không tạo I-22 chỉ để né trạng thái chưa biết |

Việc kiểm tra kết quả ý định cũ phải được ưu tiên trước quyết định rằng giỏ/báo giá cũ đã hết hiệu lực nên có thể tạo mới. Hết hạn ngăn hành động mới không có căn cứ; không xóa kết quả chấp nhận đã tồn tại.

### 8.3. Không dùng mã giá mới để che lỗi lượng

Hai lần bấm tăng số lượng là hai ý định hợp lệ có thể khác với một lần tăng được gửi lại. Nếu lượng bị cộng hai lần, báo giá mới đúng về phép nhân vẫn tính tiền cho lượng khách không định mua. Phân tích thay giá phải giữ được ý nghĩa sửa giỏ, không coi mọi thay tổng đều do bảng giá.

### 8.4. Luồng quyết định khi gửi đặt theo một báo giá

```mermaid
flowchart TD
    A["Nhận ý định đặt cùng phiên bản báo giá"] --> B{"Đã biết ý định này?"}
    B -->|Có| C{"Nội dung có khớp?"}
    C -->|Không| D["Trả xung đột nội dung, không đổi cam kết"]
    C -->|Có| E{"Đã có kết quả xác định?"}
    E -->|Không| F["Tiếp tục xác minh, không tạo ý định thay thế"]
    E -->|Có| G["Trả kết quả cũ hoặc trạng thái của đúng đơn"]
    B -->|Chưa| H{"Căn cứ giá còn được phép nhận?"}
    H -->|Không| I["Tính báo giá mới và giải thích chênh lệch"]
    I --> J["Khách chọn xác nhận bản mới, sửa hoặc dừng"]
    H -->|Có| K{"Đã đồng ý đúng bản và tập mua?"}
    K -->|Không| L["Yêu cầu quyết định trước khi chấp nhận"]
    K -->|Có| M{"Đủ hàng và quyền theo chính sách?"}
    M -->|Không| N["Trả thiếu điều kiện, giải quyết nguồn tạm"]
    M -->|Có| O["Chấp nhận một đơn, lưu tiền và phân bổ đã chốt"]
```

Sơ đồ chỉ mô tả quyết định nghiệp vụ của lần nhận đơn, không coi thông báo giá là một lần giữ hàng. Nhánh J không tự quay về nhận đơn: khi khách chọn bản mới, lần tiếp tục vẫn phải kiểm tra đủ điều kiện của đúng nội dung ấy. Nhánh G giữ nguyên kết quả đã nhận kể cả khi báo giá ban đầu nay đã hết hạn.

## 9. Giá còn hiệu lực không đồng nghĩa còn hàng hoặc còn lượt ưu đãi

### 9.1. Ba nguồn lực phải phân biệt

- **Căn cứ giá:** phiên bản hoặc quyền bảo lưu cho biết số tiền nào có thể được nhận.
- **Tồn có thể cam kết:** lượng hàng thật có thể dành cho đơn tại nguồn phù hợp.
- **Quyền hữu hạn:** lượt mã, điểm hoặc suất quà cần được phân xử, không chỉ nhìn nhãn còn hiệu lực.

Một báo giá 970.000đ còn được chấp nhận không bảo đảm còn B. Nếu có hai khách cùng mua B cuối, chỉ một cam kết hợp lệ được dùng lượng ấy. Khách còn lại nhận kết quả thiếu hàng và phương án xử lý theo chính sách; không được lấy B đã dành cho người khác chỉ vì khách đã thấy giá trước.

### 9.2. Thiếu một món khi giá vừa đổi

Ca thay thế từ Q2 trước nhận O-21: A còn đủ hai nhưng B cuối đã thuộc giao dịch khác. Theo chính sách nhận toàn bộ của ví dụ, không tạo một đơn chỉ A, không giữ lại M100 cho một đơn chưa được chấp nhận rồi thu 970.000đ. Nếu có giữ tạm trong lúc kiểm tra, phải giải quyết phần tạm đúng trạng thái, không để tài nguyên bị treo vô hạn.

Nếu cửa hàng hỗ trợ đặt phần còn hàng, đó là phương án mới có tập dòng khác, phải tính ngưỡng và phí lại. A:2 giá P2 chỉ có 640.000đ trước mã, không đủ M100; không được lấy tổng cũ gồm B để tiếp tục giảm. Khách phải được xem và đồng ý nội dung mới; đây không phải thành công mặc định của I-21 ban đầu.

### 9.3. Đừng giải phóng chỉ vì đồng hồ cũ đến hạn

Nếu O-21 đã thu đủ và được chuyển sang nghĩa vụ chuẩn bị giao hợp lệ trước hạn chờ thu, tác vụ hết hạn dựa vào trạng thái cũ không được tự giải phóng A/B. Phải phân biệt hạn báo giá, hạn giỏ, hạn chờ thanh toán và trạng thái thực hiện đơn. Một đồng hồ hết không có quyền ghi đè mọi kết quả nghiệp vụ đến trước nó.

## 10. Thanh toán muộn, thu thêm và hoàn phải theo cam kết đúng

### 10.1. Không tự thu thêm khi giá danh mục tăng sau nhận đơn

Ca chính đã nhận O-21 theo Q2 970.000đ. Nếu A tăng tiếp trước khách trả tiền, khoản phải thu vẫn theo O-21 trong phạm vi cam kết đó. Không lấy mức P3 nhân lượng để thu thêm. Nếu cần thay đổi đơn vì một lý do khác, phải tạo phương án thay đổi có căn cứ, tác động và chấp thuận cần thiết, không ngụy trang bằng “làm mới giỏ”.

Nếu hệ thống thực nhận ít hoặc nhiều hơn nghĩa vụ đơn, phải có kết quả chênh lệch cần đối soát. Không đổi giá hàng để ép tổng khớp một khoản tiền đã đến. Đồng thời, số báo trên màn hình quay về từ thanh toán chưa thay thế xác nhận thu có căn cứ của giao dịch.

### 10.2. Nhánh thu muộn sau hết giữ

Nhánh độc lập thay cho ca O-21 thu/giao thành công: đơn chờ thu theo Q2 được giữ A:2/B:1 đến trước 10:19. Đến hạn, hệ thống đã xác định chưa thu thành công và không còn kết quả chưa rõ cần tiếp tục giữ để xác minh; đơn được xử lý hết hạn theo chính sách và giải phóng lượng. Sau đó B được cam kết cho khách khác.

Lúc 10:22 thực nhận 970.000đ của giao dịch cũ. Chính sách nhánh này không tự tiếp tục đơn khi thiếu B và không có chấp thuận phương án khác. Kết quả phải là:

1. Ghi nhận đúng một khoản thực thu muộn 970.000đ gắn O-21/giao dịch cũ.
2. Không giành B từ giao dịch khác, không coi giá Q2 là quyền lấy lại tồn đã giải phóng.
3. Tạo đúng một nghĩa vụ hoàn đủ khoản không thể thực hiện 970.000đ.
4. Khi hoàn đang chờ, không tạo thêm khoản hoàn toàn bộ do khách gửi lại hoặc thông báo thu lặp.
5. Chỉ xác nhận đã hoàn sau khi có kết quả thành công; hai thông báo thành công cho cùng khoản chỉ ghi một lần.

Nếu cửa hàng cho xin lại hàng và tiếp tục, phải đặc tả riêng điều kiện nhận lại, giá nào được bảo lưu, thời hạn và quyết định khách cần đưa ra. Không trộn số học của nhánh tiếp tục với nhánh hoàn toàn bộ.

### 10.3. Giá hiện tại không quyết định tiền hoàn của đơn cũ

Một A ở O-21 có tiền ròng 289.231đ. Khách mở giỏ khác thấy A 250.000đ hoặc 350.000đ không làm đổi quyền hoàn của A ấy. Việc tính lại điều kiện ưu đãi khi trả hàng, nếu chính sách có, phải dùng hợp đồng của đơn và nguyên nhân trả, không lấy chính sách danh mục mới làm mặc định.

Với COD chưa thu tiền, giảm nghĩa vụ cần thu không đồng nghĩa đã hoàn tiền. Với đơn mới thu một phần, số có thể hoàn cần dựa vào thực thu ròng, nghĩa vụ còn lại và các khoản hoàn thành công/đang thực hiện. Không lấy chênh lệch báo giá trước–sau rồi luôn ghi thành tiền hoàn.

## 11. Dữ liệu và tiêu chí nghiệm thu theo kết quả quan sát được

### 11.1. Bộ dữ kiện tối thiểu để giải thích một thay đổi

| Nhóm | Dữ liệu cần giữ | Mục đích |
|---|---|---|
| Ý định | Giỏ, dòng, đơn vị, tập được chọn, cấu hình và lượng | Không đổi hàng hoặc phạm vi mà khách không biết |
| Căn cứ giá | Bản giá/chào bán, thời điểm hiệu lực, bảo lưu nếu có | Giải thích vì sao chọn giá cũ hoặc mới |
| Báo giá | Định danh/phiên bản, tiền từng lớp, giảm từng đơn vị, phí, tổng | Đối chiếu số trước–sau và quyền hoàn |
| Chênh lệch | Giá, lượng, mã, phí, quà thay đổi cùng lý do | Khách hiểu tổng mới chứ không chỉ thấy cảnh báo |
| Đồng ý | Bản được chấp thuận, phạm vi và thời điểm | Không lấy đồng ý Q1 thu Q2 |
| Chấp nhận | Ý định đặt, kết quả đơn, trạng thái chưa rõ hoặc thất bại | Tránh tạo đơn lặp khi tra cứu kết quả |
| Thực hiện | Nguồn/lượng giữ, nghĩa vụ giao, thu và hoàn liên quan | Không đồng nhất giá với hàng hoặc tiền đã xử lý |

Không cần lưu mọi dữ kiện hồ sơ khách nếu không phục vụ quyết định giá. Khi hạng ảnh hưởng quyền, giữ căn cứ hạng và khoảng hiệu lực đủ để giải thích giao dịch; không sao chép thông tin không cần thiết vào lịch sử giỏ.

### 11.2. Ma trận nghiệm thu

Các kết quả tiền dùng đúng ca và chính sách đã nêu; những nhánh độc lập không cộng dồn.

| Mã | Tình huống | Kết quả cần quan sát |
|---|---|---|
| AC01 | Mở G-21 trước 10:00, P1 còn áp dụng | A 300.000đ/chiếc, hàng 1.000.000đ, mã 100.000đ, phí 30.000đ, tổng 930.000đ |
| AC02 | Mở xác nhận 10:02 sau P2 | Q2 tổng 970.000đ, chỉ rõ giá A và phân bổ thay đổi |
| AC03 | Khách chỉ từng đồng ý Q1 | Không tự thu 970.000đ hoặc nhận đơn Q2 mà không có đồng ý phù hợp |
| AC04 | Khách đồng ý Q2, đủ điều kiện | Một O-21 nhận đúng A:2/B:1, đúng tiền từng đơn vị Q2 |
| AC05 | Kiểm tra phân bổ Q2 | Giảm A tổng 61.538đ, B 38.462đ; tổng giảm đúng 100.000đ |
| AC06 | Đổi thứ tự hiển thị A/B sau Q2 | Không đổi đồng dư và tiền đơn vị của cùng bản đã chốt |
| AC07 | Giá A tăng tiếp sau O-21 được nhận | O-21 không bị sửa tiền theo bảng giá mới |
| AC08 | Hai thay đổi bù nhau, tổng vẫn 930.000đ như mục 7.1 | Bản dòng phản ánh A ròng 292.500đ/chiếc, B 315.000đ; không giữ phân bổ cũ |
| AC09 | A từ 250.000đ xuống 249.000đ trong ca ngưỡng | Nêu mất M100; tổng từ 830.000đ lên 928.000đ; cần xử lý đồng ý theo bản mới |
| AC10 | Chỉ giá tham khảo đổi, tiền và quyền thật không đổi | Không báo tăng tiền hoặc tự thay giá bán |
| AC11 | Không lấy được giá B | Không dùng 0 làm giá, không công bố tổng cuối thiếu căn cứ |
| AC12 | Khách đổi biến thể/nhà bán | Tính theo lựa chọn mới và thể hiện khác biệt, không gọi là cùng hàng chỉ đổi giá |
| AC13 | Dòng chưa chọn đổi giá, chính sách xét trên phần chọn | Không dùng dòng chưa chọn để đủ ngưỡng của phần đặt |
| AC14 | Khách giảm lượng rời bậc giá | Giá từng đơn vị còn lại và ưu đãi được tính lại đúng trình tự |
| AC15 | Phản hồi Q1 đến sau Q2 | Không ghi đè Q2 hoặc khôi phục đồng ý không còn phù hợp |
| AC16 | I-21 cùng nội dung gửi lại sau O-21 nhận | Trả một O-21, không thêm đơn/giữ/lượt mã/thu |
| AC17 | I-21 được gửi với Q3 khác nội dung | Báo xung đột; không ghi lại O-21 hoặc coi là ý định mới |
| AC18 | Chưa rõ I-21 có được nhận hay không | Xác minh đúng I-21; không tự tạo đơn khác chỉ vì báo giá hết hạn |
| AC19 | Hai người tranh B cuối theo nhánh toàn bộ | Chỉ một cam kết có B; bên thiếu không có đơn thiếu tự chấp nhận và không treo nguồn tạm |
| AC20 | O-21 đã thu đủ hợp lệ trước hạn, tác vụ hết hạn cũ chạy | Không giải phóng hàng chỉ vì đồng hồ chờ thu cũ đến hạn |
| AC21 | Nhánh hết giữ và thực thu muộn, B đã thuộc đơn khác | Ghi một thu muộn và một nghĩa vụ hoàn 970.000đ; không tự tiếp tục hoặc giành tồn |
| AC22 | Ca chính trả A-1 hợp lệ | Hoàn đúng 289.231đ, giữ phí; sau hoàn ròng 680.769đ |
| AC23 | Yêu cầu hoàn A-1 lặp khi đang chờ, sau đó kết quả thành công lặp | Không thêm quyền/lệnh hoàn; tổng thành công chỉ 289.231đ |
| AC24 | Báo giá bảo lưu [10:00,10:05) trong ca độc lập | 10:04:59 có thể hợp lệ về giá; 10:05:00 hết; vẫn kiểm tra tồn/quyền riêng |

## Lỗi thường gặp và cách sửa

| Sai lầm | Hệ quả | Cách sửa trong đặc tả |
|---|---|---|
| Coi thêm giỏ là giữ giá | Khách và hệ thống hiểu hai lời hứa khác nhau | Nêu chính sách giá, mốc nhận và điều kiện bảo lưu |
| Chỉ thay đơn giá rồi nhân lượng | Mất ngưỡng, phân bổ hoặc phí không được tính đúng | Tái tính theo trình tự và kiểm tra các tổng |
| Dùng tổng không đổi làm bằng chứng không đổi quyền | Hoàn từng món theo bản chưa được chấp thuận | So cả nội dung dòng, phân bổ và quyền lợi |
| Giá giảm thì tự coi là có lợi | Mất mã có thể làm tổng tăng | Hiển thị cả giảm giá hàng và mất ưu đãi |
| Lấy 0 thay giá chưa xác định | Có thể nhận bán miễn phí ngoài ý định | Phân biệt giá 0 hợp lệ với thiếu dữ liệu |
| Một cờ đồng ý ở cấp giỏ | Đồng ý cũ bị dùng cho nội dung mới | Gắn đồng ý với đúng phiên bản và tập mua |
| Ghép giá mới với giảm/phí cũ | Báo giá không tương ứng một trạng thái nghiệp vụ nào | Dùng một đầu vào và kết quả nhất quán có phiên bản |
| Đổi nhà bán/cấu hình mà chỉ báo đổi giá | Khách nhận khác hàng, bảo hành hoặc điều kiện | Tách thay lựa chọn khỏi làm mới giá cùng lựa chọn |
| Phản hồi đến sau luôn ghi đè | Giá và tổng lùi về bản cũ | Kiểm tra quan hệ phiên bản đầu vào–kết quả |
| Gửi lại được tính và đặt lại | Nhân đơn, giữ hàng, lượt mã hoặc thu tiền | Tra kết quả ý định trước, xử lý xung đột nội dung |
| Giá còn hạn thì chắc chắn giao được | Tranh hàng cuối làm cam kết vượt tồn | Kiểm tra giá, nguồn hàng và quyền hữu hạn riêng nhưng nhất quán |
| Hết hạn giỏ/báo giá xóa luôn đơn cũ | Mất dấu cam kết và phát sinh đơn thay thế | Tách vòng đời giỏ, báo giá và đơn |
| Dùng giá hiện tại để hoàn đơn cũ | Hoàn quá hoặc thiếu so phần khách thực trả | Dùng phân bổ đơn và chính sách xử lý phần trả |
| Tiền đến muộn thì tự khôi phục đơn theo giá cũ | Giành hàng đã cam kết hoặc tạo nghĩa vụ không đáp ứng | Nhánh tiếp tục/hoàn rõ ràng, chống lặp và đối soát thực thu |

## Bài thực hành

Các bài độc lập với ca G-21 và độc lập với nhau. Hãy tự tính trước khi mở phần đối chiếu. Trừ khi đề nói khác, mọi số tiền là đồng Việt Nam; chỉ hoàn tiền hàng ròng của đơn vị trả, bảo lưu giá các món giữ và không hoàn phí giao.

### Bài 1. Giá giảm nhưng mã mất ngưỡng

Giỏ C1 gồm X:2, Y:1. Giá Y là 250.000đ. Ban đầu X 200.000đ/chiếc; sau đó X còn 190.000đ/chiếc. Mã V65 giảm 65.000đ nếu tiền hàng trước mã từ 650.000đ; mọi hàng đều nhận giảm theo tỷ trọng. Phí khách trả cố định 20.000đ. Cửa hàng không bảo lưu giá chỉ vì thêm giỏ, và khách chưa có đơn được nhận.

Yêu cầu:

1. Tính trước mã, giảm và tổng cũ/mới.
2. Giải thích vì sao đơn giá X giảm nhưng tổng có thể tăng.
3. Viết nội dung thông báo đủ để khách quyết định, không chỉ “giá giảm”.
4. Nếu một tab gửi đặt theo báo giá cũ, cần trả kết quả gì trước khi nhận đơn?

<details>
<summary>Tự đối chiếu bài 1</summary>

1. Cũ: X 400.000đ + Y 250.000đ = 650.000đ, đủ ngưỡng; trừ 65.000đ còn 585.000đ, cộng phí thành **605.000đ**. Mới: X 380.000đ + Y 250.000đ = 630.000đ, không đủ ngưỡng; giảm 0đ, tổng **650.000đ**.
2. Hai X giảm tổng cộng 20.000đ nhưng mất 65.000đ giảm, nên tổng tăng **45.000đ**. Đây không phải lỗi cộng tiền nếu đúng chính sách; vấn đề là phải giải thích rõ.
3. Thông báo mẫu: “X giảm từ 200.000đ còn 190.000đ mỗi chiếc, lượng 2. Tiền hàng mới 630.000đ không đạt ngưỡng 650.000đ của V65 nên không còn giảm 65.000đ. Phí vẫn 20.000đ; tổng từ 605.000đ thành 650.000đ. Bạn có thể xác nhận bản mới, sửa giỏ hoặc dừng.”
4. Không nhận đơn 650.000đ bằng đồng ý 605.000đ. Nếu chưa có kết quả ý định cũ, trả chênh lệch/báo giá mới và yêu cầu đồng ý phù hợp; nếu cùng ý định đang chưa rõ kết quả, xác minh ý định ấy trước khi nghĩ đến đặt mới.

</details>

### Bài 2. Hai đơn giá đổi nhưng tổng không đổi

Giỏ C2 gồm P:2, Q:1, tất cả đủ điều kiện mã V90 giảm 90.000đ khi tiền hàng trước mã từ 800.000đ. Phí 20.000đ. Bản cũ P 250.000đ/chiếc, Q 400.000đ; bản mới P 275.000đ/chiếc, Q 350.000đ. Phân bổ V90 theo tỷ trọng tiền trước mã, đến từng đơn vị. Cửa hàng không bảo lưu bản cũ; đơn O-C2 được nhận theo bản mới, thu và giao đủ.

Yêu cầu:

1. Tính tổng cũ/mới và tiền ròng từng đơn vị ở hai bản.
2. Vì sao chỉ so tổng không đủ để quyết định dùng lại sự đồng ý cũ?
3. Khách trả Q đúng điều kiện: hoàn bao nhiêu theo O-C2 và tiền còn giữ bao nhiêu?
4. Khi hoàn Q đang chờ, yêu cầu được gửi lại và giá Q trên danh mục đổi thành 500.000đ: điều gì không được thay đổi?

<details>
<summary>Tự đối chiếu bài 2</summary>

1. Hai bản đều trước mã 900.000đ; sau mã 810.000đ; cộng phí thành **830.000đ**. Bản cũ: mỗi P giảm 25.000đ, ròng 225.000đ; Q giảm 40.000đ, ròng 360.000đ. Bản mới: mỗi P giảm 27.500đ, ròng 247.500đ; Q giảm 35.000đ, ròng **315.000đ**. Tổng ròng mới 247.500 × 2 + 315.000 = 810.000đ.
2. Q giảm quyền hoàn 45.000đ, P tăng quyền hoàn mỗi đơn vị 22.500đ. Nội dung tiền của từng món thay đổi dù tổng không đổi. Sự đồng ý cần bao gồm đúng bản dòng và phân bổ theo chính sách.
3. Hoàn Q **315.000đ**, không phải giá trước mã 350.000đ hoặc tiền ròng bản cũ 360.000đ. Tiền còn giữ 830.000 − 315.000 = **515.000đ**, bằng hai P 495.000đ cộng phí 20.000đ.
4. Khoản đang chờ vẫn chiếm quyền hoàn Q; không thêm lệnh hoặc thêm quyền vì gửi lại. Giá danh mục 500.000đ không sửa phân bổ O-C2. Khi kết quả hoàn thành công lặp, chỉ một khoản 315.000đ được ghi nhận.

</details>

### Bài 3. Báo giá bảo lưu, món cuối và tiền đến muộn

Ca độc lập C3: một U 600.000đ, một V 400.000đ; không có mã; phí 30.000đ. Báo giá Q3 tổng 1.030.000đ có quyền bảo lưu nội dung giá trong khoảng [14:00,14:05), UTC+7. Chỉ nhận toàn bộ U:1/V:1; báo giá không bao gồm cam kết giữ tồn. Từ 14:03 danh mục tăng U thành 650.000đ nhưng chính sách vẫn nhận Q3 nếu đủ điều kiện trong hạn.

Hai nhánh độc lập:

- **Nhánh A:** I3 được chấp nhận 14:04, giữ đủ hàng và trả O3 theo Q3; khách mất phản hồi rồi gửi lại I3 lúc 14:06.
- **Nhánh B:** cùng cấu hình giá, một đơn đã được nhận trong hạn nhưng chưa thu; hạn chờ thu/giữ của nó kết thúc trước 14:19. Sau khi xác định điều kiện hết hạn, hệ thống đã giải phóng; V cuối được dành cho khách khác. Lúc 14:22 thực thu 1.030.000đ từ giao dịch cũ. Chính sách không tự tiếp tục khi thiếu V, không có phương án thay thế được khách chấp thuận.

Yêu cầu:

1. Ở nhánh A, lần gửi lại 14:06 phải trả giá và kết quả gì?
2. Nếu một ý định hoàn toàn mới chỉ đến lúc 14:05:00, quyền bảo lưu Q3 còn không? Có được suy rằng V vẫn còn không?
3. Ở nhánh B, cần ghi thu, tồn và nghĩa vụ hoàn thế nào?
4. Đưa ra ba kết quả nghiệm thu để chống lặp ở nhánh B, gồm lúc hoàn đang chờ và lúc kết quả thành công tới hai lần.

<details>
<summary>Tự đối chiếu bài 3</summary>

1. Trả **chính O3 tổng 1.030.000đ** và trạng thái hiện tại của nó; không lấy giá danh mục mới, không tạo đơn 1.080.000đ, không thêm giữ hàng. Q3 hết hạn ngăn chấp nhận mới, không xóa O3 đã được nhận hợp lệ.
2. Q3 hết hạn tại 14:05:00 do dùng khoảng nửa mở; ý định mới cần căn cứ giá đủ điều kiện mới và sự đồng ý phù hợp. Báo giá còn hay hết hạn đều không chứng minh còn V. Phải kiểm tra nguồn hàng thật và quyền khác riêng.
3. Ghi một khoản thực thu muộn **1.030.000đ**; không lấy lại V của người khác; mở đúng một nghĩa vụ hoàn **1.030.000đ** theo nhánh không thực hiện. Không trừ phí 30.000đ của một dịch vụ chưa thực hiện trong giả định hoàn toàn bộ này, cũng không thu bù 50.000đ chỉ vì U đã tăng giá.
4. Ba kết quả có thể kiểm tra: (a) thông báo thực thu lặp vẫn chỉ một khoản thu gắn giao dịch cũ; (b) khi nghĩa vụ hoàn 1.030.000đ đang xử lý, yêu cầu lặp không tạo thêm một khoản toàn bộ; (c) hai thông báo thành công cùng khoản hoàn chỉ ghi thành công một lần, tiền ròng về 0đ và không khôi phục cam kết hàng. Nếu chưa có kết quả thành công, phải hiển thị đang xử lý chứ không ghi đã hoàn.

</details>

### Bài 4. Thiết kế tái xác nhận khi tổng không đổi và hai khoản hoàn khác trạng thái

Ca độc lập G-88 có X-1/X-2 cùng dòng X và Y-1 ở dòng Y, tất cả cùng nhà bán, đơn vị chiếc. Q0 trước 09:00 dùng giá X 220.000đ/chiếc và Y 360.000đ. Từ 09:00, P2 đổi X thành 240.000đ/chiếc, Y thành 320.000đ. M80 giảm 80.000đ nếu nền trước mã từ 800.000đ; cả hai dòng nhận giảm theo tỷ trọng tiền trước mã, chia đều các đơn vị cùng dòng. Phí cố định 20.000đ, không nhận giảm. Không có quyền lợi khác.

Khách được cấp Q1 theo P2 và bảo lưu **cả giá hàng, M80 và phí** cho đúng X:2/Y:1 trong khoảng [09:00,09:05), UTC+7; báo giá không giữ hàng. Từ 09:03, P3 là X 250.000đ/chiếc, Y 330.000đ, nhưng không vô hiệu quyền bảo lưu Q1 đã cấp trong giả định. Tại lúc chấp nhận còn đủ X:2/Y:1 và lượt mã. Khách đồng ý Q1, gửi I-88 lúc 09:04:59; hai tab gửi lại cùng nội dung, tab thứ nhất mất phản hồi. Đơn được nhận, thu và giao đủ. Khi trả hợp lệ, bảo lưu giá ròng món giữ, không thu hồi mã và không hoàn phí.

Sau giao, R-X nhận trả X-1, khoản hoàn của nó còn chờ; nhân viên khác đề nghị nhận trả cùng X-1 bằng hồ sơ mới. R-Y độc lập nhận trả Y-1 hợp lệ trong khi khoản X-1 vẫn chờ. Sau đó cả hai khoản hoàn thành công, mỗi khoản nhận hai thông báo thành công.

Yêu cầu:

1. Tính Q0, Q1 và phân bổ ròng từng đơn vị. Lập nội dung so sánh để khách quyết định dù hai tổng có thể bằng nhau.
2. Nêu kết quả cho I-88 gửi lại 09:06; đối chiếu với ý định mới chỉ xin dùng Q1 lúc 09:05:00. Nếu tính lại ý định mới theo P3, tổng là bao nhiêu và có được dùng sự đồng ý Q1 không?
3. Tính quyền hoàn, phần đang chờ, hoàn thành công và tiền ròng qua R-X, hồ sơ trùng X-1 và R-Y. Giải thích vì sao R-Y không phải yêu cầu lặp của R-X.
4. Đề xuất tối thiểu năm ca Given–When–Then phủ bản giá/sự đồng ý, gửi lại, biên bảo lưu, tranh hàng và hai khoản hoàn. Mỗi ca nêu đầu ra quan sát được.
5. Chỉ ra bốn nhóm bằng chứng phải bàn giao để kiểm chứng không dùng P3 sửa tiền O-88 và không hoàn quá số đã nhận.

<details>
<summary>Tự đối chiếu bài 4</summary>

1. Q0: hàng 440.000 + 360.000 = 800.000đ; M80 80.000đ, phí 20.000đ nên tổng 740.000đ. X được giảm 44.000đ, mỗi chiếc giảm 22.000đ/ròng 198.000đ; Y giảm 36.000đ/ròng 324.000đ. Q1: hàng 480.000 + 320.000 = 800.000đ; vẫn giảm 80.000đ, phí 20.000đ, tổng 740.000đ. X giảm 48.000đ, mỗi chiếc ròng 216.000đ; Y giảm 32.000đ, ròng 288.000đ. Thông báo cần nêu X tăng 20.000đ/chiếc, Y giảm 40.000đ, tổng không đổi nhưng mỗi X ròng tăng 18.000đ và Y ròng giảm 36.000đ; khách xác nhận nội dung Q1, không chỉ lại cùng số 740.000đ.
2. I-88 đã được nhận đúng 09:04:59 trong hạn, nên 09:06 trả chính O-88 tổng 740.000đ và trạng thái hiện tại; không tạo đơn lần nữa hoặc áp P3. Ý định mới tới 09:05:00 không dùng Q1 do khoảng nửa mở. Theo P3, nền 500.000 + 330.000 = 830.000đ, đủ M80; tổng mới 830.000 − 80.000 + 20.000 = 770.000đ. Cần sự đồng ý mới cho bản đủ điều kiện, không lấy đồng ý Q1 thu thêm 30.000đ; vẫn kiểm tra hàng/quyền riêng.
3. T là thực thu 740.000đ. Sau R-X, quyền của X-1 là 216.000đ, P = 216.000đ, H = 0đ; chưa được ghi đã hoàn. Hồ sơ trùng X-1 không tạo thêm quyền hay lệnh. R-Y là một đơn vị khác, tăng quyền thêm 288.000đ: khi cả hai đang chờ P = 504.000đ/H = 0đ. Nếu X thành công trước, H = 216.000đ/P = 288.000đ; nếu Y trước thì H = 288.000đ/P = 216.000đ. Hai thứ tự hợp lệ đều kết thúc H = 504.000đ/P = 0đ một lần, tiền ròng 236.000đ = X-2 216.000đ + phí 20.000đ. Giá P3 không sửa các khoản ấy. Cần gắn từng khoản vào đơn vị, nguồn thu và hồ sơ để không lấy tổng 504.000đ làm khoản tăng thêm lần hai.
4. Có thể nghiệm thu: (a) Given chỉ đồng ý Q0, When tính được Q1 cùng tổng, Then yêu cầu xác nhận đúng nội dung ròng mới; (b) Given I-88 đã nhận, When gửi lại 09:06, Then một O-88 740.000đ và giữ đúng lượng một lần; (c) Given ý định mới ở 09:05:00, When xin Q1, Then hết quyền bảo lưu và đề xuất P3 770.000đ chưa tự nhận; (d) Given nhánh độc lập Y cuối đã thuộc người khác trước nhận I-88, When đề nghị toàn bộ Q1, Then không tự nhận chỉ X hoặc thu 740.000đ cho giỏ thiếu; (e) Given RF-X còn chờ, When hồ sơ khác nhắm X-1, Then không thêm 216.000đ; (f) Given X đang chờ và Y chưa trả, When R-Y được nhận hợp lệ, Then tăng đúng 288.000đ, tổng chờ 504.000đ; (g) Given hai khoản đã gửi, When mỗi kết quả đến hai lần, Then H 504.000đ/P 0đ và ròng 236.000đ. Ca d độc lập với nhánh giao/trả thành công, không cộng tồn hoặc tiền vào ca chính.
5. Bốn nhóm là: (a) bản lựa chọn và các dòng/đơn vị X-1/X-2/Y-1; (b) Q0/Q1/P3, quy tắc M80, bảo lưu, phân bổ và bảng chênh lệch; (c) sự đồng ý Q1, I-88/O-88, thời điểm nhận và giữ/chuyển phục vụ/xuất; (d) thực thu 740.000đ, hồ sơ R-X/R-Y, liên kết đơn vị, hạn mức đang chờ và kết quả từng giao dịch hoàn. Đủ các nhóm mới giải thích được cả vì sao dùng Q1 lẫn vì sao H + P không cấp trùng một đơn vị.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một giỏ còn hiện đúng giá từng lưu không chứng minh khách còn quyền mua giá ấy?
2. Khi nào tổng không đổi vẫn cần cập nhật nội dung xác nhận, và khác gì với chỉ đổi giá tham khảo?
3. Vì sao kiểm tra kết quả ý định cũ phải đứng trước việc cho rằng báo giá hết hạn nên có thể đặt lại?
4. Bảo lưu giá hàng có tự giữ mã, phí và tồn kho không? Cần mô tả những phạm vi nào?
5. Trong Q2 của O-21, vì sao giá ròng B đổi dù giá B trước mã không đổi, và giá danh mục P3 có thay nó không?
6. Khoản RF21-A1 đang chờ khác hoàn thành công thế nào, và tại sao nhận lại hàng chưa đủ để tăng tồn có thể bán?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra</summary>

1. Đó có thể chỉ là bản lưu của ý định mua. Phải có căn cứ giá còn hợp lệ hoặc quyền bảo lưu đúng điều kiện tại mốc nhận; giá được đọc lại không tự sinh lời hứa mới.
2. Khi giá/phân bổ từng món, cấu hình hay quyền có ý nghĩa đã đổi, cùng một tổng có thể che quyền hoàn khác. Chỉ thay giá tham khảo mà tiền và quyền thật không đổi thì không giả lập tăng/giảm tiền, nhưng nhãn vẫn phải trung thực.
3. Ý định đã thành công phải trả đúng đơn, còn chưa rõ phải tiếp tục xác minh. Hết hạn chỉ chặn chấp nhận mới thiếu căn cứ, không xóa cam kết đã tồn tại; đảo thứ tự dễ nhân đơn, giữ và thu.
4. Không tự động. Phải chỉ rõ từng lớp được giữ, tập dòng/lượng/cấu hình, khoảng thời gian và sự kiện vô hiệu. Tồn và quyền hữu hạn vẫn cần kiểm tra/cam kết riêng; không suy chúng từ thời hạn giá.
5. Tỷ trọng A trong nền tăng nên M100 phân bổ sang A/B khác: B giảm 38.462đ thay vì 40.000đ, ròng 361.538đ. O-21 đã nhận Q2 giữ số ấy; P3 không phải căn cứ để chạy lại phân bổ lịch sử.
6. Đang chờ chiếm hạn mức nhưng chưa chứng minh tiền đã tới khách; chỉ kết quả thành công xác định mới ghi H và bỏ P tương ứng, một lần. Hàng trả cần kiểm nhận/đánh giá khả năng bán theo chính sách, không lấy kết quả hoàn tiền thay cho quyết định tồn.

</details>

## Checklist nghiệm thu

- [ ] Xác định đúng biến thể, nhà bán, cấu hình, vai trò và phần lượng được mua trước khi so giá.
- [ ] Ghi rõ chính sách giá tại chấp nhận hoặc phạm vi bảo lưu, mốc đầu/cuối và điều kiện vô hiệu.
- [ ] Tái tính đúng giá hàng, giảm theo dòng/bộ, nền mã, phân bổ, quà và phí trên cùng phiên bản.
- [ ] Đối chiếu tiền từng đơn vị cộng đúng tổng, quy tắc phần dư ổn định không phụ thuộc thứ tự màn hình.
- [ ] Hiển thị chênh lệch từng lớp khi giá tăng, giá giảm làm mất mã hoặc tổng không đổi mà quyền hoàn đổi.
- [ ] Bằng chứng đồng ý trỏ đúng bản/tập mua; không dùng đồng ý cũ thu nội dung mới.
- [ ] Kiểm thử cùng ý định/cùng nội dung, xung đột nội dung và chưa rõ kết quả mà không tạo đơn thay thế.
- [ ] Kiểm thử bảo lưu còn/hết tại biên; giá hợp lệ không được thay thế kiểm tra tồn cuối và lượt hữu hạn.
- [ ] Đơn đã nhận giữ tiền lịch sử; tác vụ hạn cũ không giải phóng lượng đã chuyển phục vụ hợp lệ.
- [ ] Nhánh thu muộn không thực hiện ghi một thu và một nghĩa vụ hoàn đúng khoản; không giành hàng hoặc tự tăng giá.
- [ ] Quyền hoàn theo đúng đơn vị, phần đang chờ chặn khoản lặp; hai kết quả thành công không nhân H.
- [ ] Ca O-21 khớp Q2 970.000đ, hoàn A-1 289.231đ, ròng 680.769đ; nhận hàng trả chưa tự tăng tồn bán.

## Kết luận

Xử lý giá thay đổi đòi hỏi một chuỗi quyết định nhất quán: giữ đúng ý định mua, chọn đúng căn cứ giá, tính lại các lớp tiền, giải thích chênh lệch và lấy sự đồng ý cho đúng bản trước khi nhận cam kết. Sau khi đơn đã được chấp nhận, giá danh mục hiện tại không được tự viết lại tiền của đơn. Phân tích đạt yêu cầu khi có thể theo từng đơn vị để trả lời giá nào đã được nhận, vì sao tổng đổi, nguồn nào đã cam kết và số nào còn được hoàn, kể cả khi giỏ cũ, tab cũ hay thông báo muộn xuất hiện.

## Tài liệu tham khảo

Các tài liệu sau giúp tra cứu cách mô hình hóa và đối chiếu nền tảng; chính sách, số tiền và tiêu chí của G-21 cùng các bài tập là giả định nghiệp vụ trong bài, không phải quy tắc mặc định của các nhà cung cấp.

1. [commercetools — Carts API](https://docs.commercetools.com/api/projects/carts). Tra mục Recalculate, Freeze Cart và Unfreeze Cart để phân biệt làm mới giá/giảm với giữ ổn định các lớp tiền.
2. [commercetools — Carts and Orders overview](https://docs.commercetools.com/api/carts-orders-overview). Tra Cart lifetime, Frozen Carts và Orders để đối chiếu dữ liệu giỏ, phạm vi giữ giá và bản giao dịch sau checkout.
3. [Shopify — Create and update a cart with the Storefront API](https://shopify.dev/docs/storefronts/headless/building-with-the-storefront-api/cart/manage). Tra CartCost, quan hệ dòng giỏ và checkout để phân biệt chi phí dự kiến có thể thay đổi với kết quả cần kiểm tra lại.
