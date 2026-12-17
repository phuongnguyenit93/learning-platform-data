# Xác định thời hạn hiệu lực của báo giá và điều kiện phải tính lại

> **Trọng tâm:** Thiết kế thời hạn báo giá gắn với đúng tập hàng, phạm vi bảo lưu và mốc quyết định nhận đơn, thay vì chỉ đặt một bộ đếm ngược. **Nguyên tắc cốt lõi:** Còn hạn không đồng nghĩa đã giữ hàng hoặc lượt ưu đãi; sau khi nhận đơn đúng điều kiện, phải dùng bản tiền đã chốt và đồng hồ của đơn để xử lý thu, giao và hoàn, không lấy báo giá mới viết lại giao dịch cũ.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt hiệu lực báo giá, hạn giữ nguồn lực và hạn chờ thu để chọn đúng đồng hồ cho từng quyết định.
- Lập hợp đồng hiệu lực có phạm vi bảo lưu, nguồn thời gian, quy ước biên và ma trận điều kiện tính lại.
- Tính tiền hàng, phân bổ ưu đãi theo đơn vị, phí ròng và tiền hoàn từ đúng phiên bản khách đồng ý.
- Đặc tả kết quả cho yêu cầu lặp, nội dung xung đột, nguồn lực cuối và kết quả nhận đơn chưa rõ mà không tạo nghĩa vụ trùng.
- Kiểm chứng chuỗi nhận đơn, thu tiền, hết giữ và trả một phần bằng tiêu chí nghiệm thu có dữ kiện và bằng chứng đối soát.

## 1. Hạn báo giá là giới hạn của một lời hứa có phạm vi

Khách mở bước chốt đơn lúc 09:00, thấy tổng 1.020.000đ và dòng “giá có hiệu lực trong 10 phút”. Đến 09:07, khách bấm xác nhận nhưng mã giảm đã hết lượt. Một người khác vừa giữ chiếc túi cuối cùng. Cửa hàng không thể kết luận rằng còn ba phút nên chắc chắn phải nhận cả hàng lẫn ưu đãi, cũng không thể mặc nhiên thu một tổng mới vì “giá chỉ là tham khảo”. Trước hết phải biết lời hứa mười phút bao gồm những gì, điều kiện nào vẫn phải kiểm tra và việc khách bấm nút đã trở thành đơn được chấp nhận hay chưa.

Bài toán của người phân tích là biến một nhãn đếm ngược thành hợp đồng nghiệp vụ có thể giải thích và nghiệm thu. Với mỗi báo giá, phải xác định được tập hàng, lượng mua, chủ thể, nơi nhận, phương thức giao và trả tiền, từng lớp giảm, phí, quyền quà, thời điểm bắt đầu, thời điểm kết thúc và những sự kiện làm bản đó không còn dùng để nhận đơn. Một tổng đúng không đủ nếu không biết tổng ấy đúng cho ai, cho phần hàng nào và tại mốc nào.

Có ba câu hỏi khác nhau cần trả lời:

- **Còn được dùng báo giá này để đề nghị mua không?** Đây là hiệu lực của bản báo giá.
- **Cửa hàng còn đủ nguồn lực để chấp nhận đề nghị ấy không?** Đây là khả năng giữ hàng, giữ lượt, giữ điểm hoặc thực hiện phương án đã chọn.
- **Cửa hàng đã chấp nhận đề nghị chưa?** Nếu đã có đơn và bản chốt hợp lệ, báo giá nguồn hết hạn sau đó không tự xóa cam kết của đơn.

Một thiết kế tốt không buộc mọi hệ thống dùng cùng số phút. Nó buộc mỗi chính sách nói rõ giới hạn, mốc phân xử và kết quả khi giới hạn bị vượt. Hạn cố định, hạn trượt hay giá được bảo lưu đều có thể dùng, nhưng không thể để giao diện, bộ tính giá và nơi nhận đơn tự diễn giải theo ba cách khác nhau.

## 2. Tách các đối tượng và các đồng hồ trước khi chọn thời hạn

### 2.1. Một con số trên màn hình có thể thuộc bốn mức khác nhau

| Đối tượng | Nội dung thực chất | Chưa chứng minh được điều gì? |
|---|---|---|
| Kết quả tính giỏ tạm thời | Phép tính theo đầu vào và dữ kiện đã đọc | Chưa hứa giữ giá, hàng hoặc quyền đến một mốc tương lai |
| Báo giá có hiệu lực | Một bản kết quả xác định, có phạm vi, điều kiện sử dụng và khoảng hiệu lực | Không tự chứng minh đã giữ tồn hoặc mọi quyền hữu hạn |
| Sự đồng ý của khách | Khách đồng ý đúng nội dung và phiên bản được trình bày | Không tự chứng minh cửa hàng đã nhận được hoặc chấp nhận đề nghị |
| Bản chốt của đơn | Nội dung mua được cửa hàng chấp nhận, làm căn cứ thực hiện và đối soát | Không tự chứng minh tiền đã thu, hàng đã giao hoặc hoàn đã thành công |

Báo giá phải có định danh riêng, chẳng hạn Q71 phiên bản 3. Giỏ có định danh và phiên bản riêng, chẳng hạn G71-v18. Ý định đặt có mã I71 để phân biệt gửi lại với mua thêm. Đơn O71 chỉ xuất hiện khi quy tắc nhận đơn hoàn tất. Không dùng cùng một trường “phiên bản mới nhất” thay cho cả bốn đối tượng này.

### 2.2. Các hạn có thể cùng chạy nhưng không thay thế nhau

| Đồng hồ | Bắt đầu từ đâu? | Khi đến hạn cần phân xử gì? |
|---|---|---|
| Hiệu lực báo giá | Lúc bản được phát hành theo chính sách | Bản có còn dùng cho một đề nghị mua mới không? |
| Hiệu lực chương trình hoặc hạng | Khoảng chính sách hoặc kỳ hạng đã định | Khách, dòng hàng và quyền có còn thỏa tại mốc xét không? |
| Hạn giữ nguồn lực | Lúc chỗ giữ cụ thể được chấp nhận | Chỗ giữ còn mở, đã chuyển sang thực hiện hay phải giải phóng? |
| Hạn chờ trả tiền | Mốc đơn chờ thu được xác lập | Tiền đã được ghi nhận đúng hạn chưa; có được tiếp tục hay phải xử lý ngoại lệ? |
| Hạn tồn tại hoặc tiếp tục giỏ | Lúc tạo hoặc lần hoạt động hợp lệ của giỏ | Giỏ còn được sửa hoặc phát sinh ý định mới không? |

Không cho rằng báo giá còn hạn thì mọi chỗ giữ cũng còn hạn. Ngược lại, một đơn được chấp nhận trước khi Q71 hết hiệu lực có thể có cửa sổ trả tiền dài hơn thời gian còn lại của Q71. Đó là hai lời hứa khác nhau nếu chính sách đã nói rõ.

Ví dụ: Q71 hết hiệu lực lúc 09:08; O71 được chấp nhận lúc 09:07:59 và chờ trả tiền đến trước 09:22:59. Đến 09:09, Q71 không dùng để tạo thêm đơn mới, nhưng O71 vẫn chờ tiền hợp lệ. Nếu hệ thống hủy O71 chỉ vì Q71 đã hết hiệu lực, nó đã dùng sai đồng hồ.

### 2.3. Thời điểm sự kiện và thời điểm biết sự kiện cũng khác nhau

Cần phân biệt lúc khách bấm nút, lúc nơi nhận đơn nhận được yêu cầu, lúc quyết định chấp nhận được xác lập, lúc khách nhìn thấy phản hồi, lúc tiền thực sự được xác nhận và lúc thông báo tiền được xử lý. Mốc được chọn để xét hạn phải là một quy tắc kinh doanh thống nhất, không phải mốc thuận tiện nhất trên mỗi thiết bị.

Trong các ví dụ chính của bài, **mốc xét hiệu lực báo giá là lúc quyết định chấp nhận được xác lập tại nơi nhận đơn**. Thời gian trên máy khách chỉ giúp hiển thị. Việc mạng chậm không tự kéo dài quyền dùng giá. Nếu doanh nghiệp chọn bảo vệ yêu cầu đã được tiếp nhận trước hạn, phải định nghĩa thêm bằng chứng tiếp nhận, thời hạn xử lý tiếp và cách giải quyết khi nguồn lực không còn. Không âm thầm trộn chính sách ấy vào ca chính.

## 3. Xây dựng hợp đồng hiệu lực cho một báo giá

Một báo giá dùng ở bước chốt đơn cần nhiều hơn `tổng tiền` và `hết hạn lúc`. Có thể mô tả yêu cầu bằng bảng sau, không nhất thiết biến mọi cột thành trường hiển thị cho khách.

| Nhóm dữ liệu | Cần xác định | Vì sao ảnh hưởng hiệu lực? |
|---|---|---|
| Chủ thể | Người mua, nhóm hoặc hạng được xét, căn cứ hưởng quyền | Đổi tài khoản có thể đổi quyền, hạn mức hoặc mã hợp lệ |
| Phạm vi hàng | Định danh dòng, nhà bán, cấu hình, đơn vị tính, lượng được chọn | Cùng SKU nhưng khác cấu hình hoặc nhà bán không phải cùng đề nghị |
| Thực hiện | Địa chỉ hoặc điểm nhận, kênh giao, nhóm giao được chọn | Đổi vùng có thể làm đổi giá, hàng phục vụ được và phí |
| Tiền | Đơn giá nền, giảm từng lớp, phân bổ đến đơn vị, phí và hỗ trợ | Cùng tổng nhưng khác phân bổ có thể làm quyền hoàn khác |
| Quyền kèm theo | Quà, lượt mã, điểm đổi, hỗ trợ giao, phạm vi cộng hưởng | Quyền có hạn hoặc số lượng có thể hết trước hạn hiển thị |
| Căn cứ | Phiên bản chính sách, giá được bảo lưu hay giá hiện hành, quy tắc làm tròn | Cần biết dữ kiện nào được giữ và dữ kiện nào phải đọc lại |
| Thời gian | Lúc phát hành, bắt đầu, kết thúc, múi giờ, quy ước biên | Tránh hai cách hiểu tại đúng giây hết hạn |
| Điều kiện phá hiệu lực | Thay đổi đầu vào, mất quyền, ngừng bán, hạn chế phục vụ | Không phải mọi thay đổi đều được phép bỏ qua vì còn thời gian |
| Nguồn lực đã giữ | Mã giữ, lượng, nguồn, chủ thể và hạn nếu thực sự có | Không được trình bày có giữ khi mới chỉ kiểm tra đủ |
| Dấu vết chấp thuận | Bản khách đã thấy và đồng ý, trường cần xác nhận lại | Không suy sự đồng ý từ việc đã mở trang hoặc bấm một nút cũ |

### 3.1. Ghi rõ cái được bảo lưu và cái chỉ được tính theo hiện trạng

Một chính sách có thể bảo lưu đơn giá nền trong tám phút nhưng vẫn kiểm tra khả năng phục vụ tại nơi nhận đơn. Chính sách khác có thể bảo lưu cả phần giảm đã phân bổ nếu lượt ưu đãi đã được giữ hợp lệ. Hai chính sách này khác nhau về nghĩa vụ và chi phí.

Một bản mô tả đủ rõ có thể viết:

> Q71 bảo lưu đơn giá nền của đúng tập hàng và phương án đã ghi đến trước 09:08. Quyền theo hạng, lượt mã và hàng phải còn hợp lệ tại mốc chấp nhận, trừ khi có chỗ giữ cụ thể gắn với Q71. Thay đổi nội dung mua hoặc nơi nhận làm Q71 không còn dùng cho đề nghị đã thay đổi. Đơn đã chấp nhận lưu bản chốt riêng.

Câu này không hứa “mọi thứ giữ nguyên đến 09:08”. Nếu doanh nghiệp muốn lời hứa mạnh hơn, cần tổ chức đủ nguồn lực và nói rõ cơ chế thay thế khi không thực hiện được. Không để người học hiểu bảo lưu giá đồng nghĩa đặt giữ hàng.

### 3.2. Một hạn không biến mất sau khi đã dùng

Sau khi tạo O71, giữ lại Q71 cùng khoảng hiệu lực gốc để giải thích vì sao đơn được nhận. Không sửa hạn Q71 thành vô thời hạn để phản ánh rằng O71 vẫn còn cam kết. Cũng không tạo lại Q71 với giờ phát hành mới mỗi khi khách xem trang xác nhận, vì sẽ mất bằng chứng bản thực sự được khách đồng ý trước lúc nhận đơn.

## 4. Chọn cách tính hạn, quy ước biên và quy tắc gia hạn

### 4.1. Hạn cố định và hạn phụ thuộc điều kiện

Nếu chính sách cho báo giá tồn tại tối đa mười phút từ lúc phát hành, đó mới là hạn danh nghĩa. Một chương trình dùng trong bản có thể kết thúc sớm hơn. Khi quyền ấy không được bảo lưu qua ngày hoặc qua giờ kết thúc, hạn được phép sử dụng bản đầy đủ phải bị giới hạn bởi mốc sớm hơn.

Ví dụ phát hành 09:00:

| Thành phần hoặc điều kiện | Mốc kết thúc trong ca mẫu | Có giới hạn bản Q71 không? |
|---|---|---|
| Tuổi tối đa của bản | 09:10 | Có |
| Mã M100 chưa được bảo lưu qua hạn chương trình | 09:08 | Có |
| Biểu phí giao được bảo lưu | 09:12 | Có |
| Chương trình giảm theo hạng đang dùng | 09:20 | Có |
| Kỳ hạng Vàng của khách | 09:30 | Có, nếu vẫn phải thuộc hạng tại mốc nhận |

Với các giả định ấy, Q71 có hiệu lực trong **[09:00, 09:08)**. Dùng mốc 09:10 chỉ vì đó là “mười phút” sẽ cho phép áp M100 sau khoảng chương trình đã chốt.

Phép lấy mốc sớm nhất chỉ đúng đối với các ràng buộc thực sự giới hạn bản này. Nếu quyền giảm đã được giữ và chính sách cho phép dùng đến một hạn riêng, phải dùng chính hạn riêng ấy, không tự đưa ngày kết thúc quảng bá vào công thức. Ngược lại, đừng bỏ một hạn vì tên trường có chữ “bảo lưu” mà chưa biết phần được bảo lưu.

### 4.2. Khoảng nửa kín giúp quyết định đúng tại biên

Trong bài, dùng quy ước bắt đầu được bao gồm, kết thúc không bao gồm. Q71 hợp lệ ở 09:07:59,999 nếu độ chính xác hệ thống hỗ trợ đến đó; tại đúng 09:08:00 thì hết hiệu lực. Không thiết kế kiểm thử bằng một đơn vị thời gian nhỏ hơn độ chính xác được hợp đồng hệ thống công bố.

Tất cả mốc dùng để phân xử phải quy về cùng một trục thời gian. 09:08 theo UTC+7 là cùng thời điểm với 02:08 UTC. Không so chuỗi giờ địa phương của trình duyệt với chuỗi UTC của nơi nhận đơn. Không dùng giờ người nhận hàng làm múi giờ chương trình nếu chính sách đã chọn múi giờ của cửa hàng.

Tối thiểu cần ba ca kiểm tra: trước hạn một đơn vị độ chính xác, đúng hạn, sau hạn. Nếu bản chỉ bắt đầu có hiệu lực ở một thời điểm tương lai, kiểm tra thêm đúng mốc bắt đầu và ngay trước mốc ấy.

### 4.3. Xem lại trang không phải gia hạn

Hạn trượt chỉ phù hợp khi chính sách nói rõ hoạt động nào tạo lại lời hứa và cửa hàng chấp nhận hệ quả. Tự cộng thêm mười phút cho mỗi lần tải lại có thể kéo dài ưu đãi vô hạn, giữ giá lỗi hoặc chiếm lượt của khách khác. Nếu cần cho khách thêm thời gian, phát hành bản mới sau khi kiểm tra điều kiện hiện tại, ghi rõ bản thay thế và xin đồng ý lại khi có thay đổi thực chất.

Một lần làm mới có thể trả lại đúng Q71 chưa đổi, lập Q72 thay thế hoặc báo không thể tiếp tục. Nó không mặc nhiên được sửa `hết hạn` của Q71. Gia hạn chỗ giữ cũng là một quyết định riêng; gia hạn báo giá không tự gia hạn hàng hay điểm đang giữ.

## 5. Lập ma trận điều kiện phải tính lại

“Báo giá chưa hết hạn” và “báo giá vẫn phù hợp” là hai điều kiện khác nhau. Dưới đây là ma trận quyết định cho bước chốt đơn; cách xử lý cụ thể phải bám phạm vi bảo lưu của doanh nghiệp.

| Sự kiện phát hiện | Kiểm tra chính | Kết quả mong đợi |
|---|---|---|
| Khách đổi lượng hoặc tập chọn | Tập mua có còn đúng Q không? | Tính lại các lớp phụ thuộc lượng/ngưỡng; không dùng sự đồng ý cũ |
| Khách đổi cấu hình, nhà bán hoặc đơn vị bán | Có còn cùng chào bán và nghĩa vụ hàng không? | Lập bản cho cấu hình thực sự được chọn; không thay ngầm |
| Đổi địa chỉ, điểm nhận hoặc dịch vụ giao | Nguồn phục vụ, phí và quyền hỗ trợ có đổi không? | Tái đánh giá phương án, tiền, hạn và yêu cầu xác nhận |
| Đăng nhập, đổi tài khoản hoặc hạng hết hiệu lực | Chủ thể và mốc xét quyền | Tính lại quyền không được bảo lưu; bảo vệ bản đơn đã nhận |
| Mã hết hạn, hết lượt hoặc mất điều kiện | Có giữ lượt hợp lệ, chính sách có bảo lưu không? | Nếu không thực hiện được bản cũ, báo rõ và đưa bản mới cho khách chọn |
| Điểm đổi không còn đủ khả dụng | Điểm đã giữ cho chính ý định hay đang dùng ở nơi khác | Không giảm bằng lượng không còn quyền dùng; đề nghị lượng hợp lệ |
| Giá danh mục thay đổi | Phần giá đó có nằm trong phạm vi bảo lưu của Q không? | Trong bảo lưu thì giữ; ngoài bảo lưu hoặc đã hết hạn thì tính bản mới |
| Hàng bị ngừng bán hoặc không còn được phục vụ | Lý do chặn có ưu tiên hơn bảo lưu giá không? | Chặn hoặc đưa phương án thay thế cần chấp thuận, không bán chỉ vì còn hạn |
| Tồn khả dụng giảm | Có chỗ giữ nào thuộc chính ý định còn hiệu lực không? | Kiểm tra nguồn đúng; thiếu thì không hứa đủ hàng |
| Quà cuối đã được giữ bởi giao dịch khác | Quà có bắt buộc cho phương án khách đã đồng ý không? | Đưa lựa chọn theo chính sách, không tự xóa hay đổi quà |
| Phí giao thay đổi | Có bảo lưu phí, đổi đầu vào hay hết biểu phí không? | Giữ đúng phần hứa hoặc tính lại bản mới có giải thích |
| Khách chỉ đổi cách sắp xếp dòng hoặc mở chi tiết | Có thay đổi nội dung mua hay chỉ cách nhìn? | Không tự tính lại quyền đã chốt chỉ vì giao diện đổi thứ tự |
| Hệ thống sửa dữ liệu sai hoặc hủy một chính sách | Mức nghiêm trọng và quy tắc xử lý bản còn mở | Phân xử rõ, có lý do và lựa chọn; không bí mật đổi tổng |
| Đơn đã được chấp nhận, Q nguồn vừa hết hạn | Kết quả nhận đơn và bản chốt của O | Đọc kết quả O; không lập lại giao dịch chỉ để có Q mới |

### 5.1. Tính lại từ một tập đầu vào nhất quán

Tái tính không phải thay một ô rồi giữ nguyên tất cả ô khác. Nếu đổi lượng làm mất mã, phải xét lại tiền nhận giảm, phần phân bổ, ngưỡng quà và nền hỗ trợ giao theo đúng thứ tự. Nếu hai lần đọc trả về hai phiên bản khác nhau của cùng chính sách, không ghép giá mới với điều kiện cũ để tạo bản chưa từng tồn tại.

Kết quả cần chỉ ra ít nhất: trường thay đổi, lý do, phạm vi bị tác động, tiền trước/sau, quyền trước/sau, điều kiện còn phải giải quyết và hạn của bản mới. Không buộc khách tự tính chênh lệch từ hai trang khác nhau.

### 5.2. Không phải mọi thay đổi đều buộc cùng một kiểu xác nhận

Đổi cách viết tên hiển thị mà không đổi hàng hay quyền có thể chỉ cần thông báo. Đổi dòng mua, tổng, quyền quà, lịch hoặc nguồn trả có thể cần khách chọn lại. Việc doanh nghiệp cho phép tự áp một giá thấp hơn không có nghĩa được tự bỏ quà hoặc phân bổ lại quyền hoàn. Cần nêu rõ danh sách thay đổi được tự áp và những thay đổi luôn cần xác nhận chủ động.

Trong các ca chính của bài, thay đổi tiền, tập hàng, quà hoặc phân bổ quyền hoàn đều tạo bản xác nhận mới. Đây là lựa chọn thiết kế để kiểm tra rõ ranh giới, không phải khẳng định mọi cửa hàng đều phải có cùng màn hình.

## 6. Ví dụ hoàn chỉnh: một báo giá có nhiều hạn và một mã sắp hết hiệu lực

### 6.1. Dữ kiện của Q71

Khách K71 thuộc hạng Vàng đến trước 09:30, đã chọn đủ các dòng sau; tất cả số tiền là đồng. Không có thuế hoặc phí khác ngoài khoản đã nêu. Đơn vị bán là chiếc, mỗi dòng chỉ có một nhà bán và một cấu hình.

| Dòng | Lượng chọn | Giá trước giảm một đơn vị | Thành tiền trước giảm |
|---|---:|---:|---:|
| A — bình nước | 2 | 300.000 | 600.000 |
| B — túi giữ nhiệt | 1 | 400.000 | 400.000 |
| C — cốc | 1 | 200.000 | 200.000 |
| G — quà | 1 nếu đủ quyền | 0 | 0 |

Chính sách của ca:

1. Vàng giảm 10% tiền A và B; C không nhận giảm hạng. Chương trình này kết thúc 09:20.
2. M100 giảm 100.000đ nếu tiền hàng sau giảm hạng đạt ít nhất 1.000.000đ. Chỉ A/B nhận phần giảm mã; chia theo tiền sau giảm hạng và chốt đến từng chiếc.
3. M100 kết thúc lúc 09:08, không được bảo lưu qua hạn nếu đơn chưa được chấp nhận. Lượt mã vẫn phải còn tại mốc nhận đơn; phát hành Q chưa tự giữ lượt.
4. Phí giao tiêu chuẩn 40.000đ, hỗ trợ 20.000đ nếu tiền hàng sau tất cả giảm đạt ít nhất 1.000.000đ. Biểu phí của phương án này được bảo lưu đến 09:12.
5. Tặng một G giá 0đ nếu tiền hàng sau tất cả giảm đạt ít nhất 1.000.000đ. G dùng nguồn tồn riêng. Ca chính có đủ G; Q chưa tự giữ G.
6. Q phát hành 09:00, tuổi tối đa mười phút; đơn giá nền được bảo lưu trong hiệu lực của Q cho đúng tập mua/phương án. Hạn của bản đầy đủ vẫn bị giới hạn bởi M100.
7. Khi chấp nhận, cửa hàng phải giữ được toàn bộ A:2/B:1/C:1/G:1 và quyền hữu hạn liên quan. Ca chính không chấp nhận thiếu một phần và không tự thay hàng.
8. Sau khi nhận đơn, chờ thu 15 phút tính từ mốc chấp nhận. Thu đủ đúng hạn chuyển sang thực hiện; tác vụ hạn chờ thu cũ không được giải phóng phần đã chuyển.

### 6.2. Lập sổ tiền trước khi xét đồng hồ

| Đơn vị | Trước giảm | Giảm hạng | Sau giảm hạng | Giảm M100 | Tiền hàng đã chốt |
|---|---:|---:|---:|---:|---:|
| A-1 | 300.000 | 30.000 | 270.000 | 30.000 | 240.000 |
| A-2 | 300.000 | 30.000 | 270.000 | 30.000 | 240.000 |
| B-1 | 400.000 | 40.000 | 360.000 | 40.000 | 320.000 |
| C-1 | 200.000 | 0 | 200.000 | 0 | 200.000 |
| G-1 | 0 | 0 | 0 | 0 | 0 |
| Tổng hàng mua | 1.200.000 | 100.000 | 1.100.000 | 100.000 | 1.000.000 |

Nền nhận M100 là 900.000đ: A có 540.000đ và B có 360.000đ, nên phần giảm tương ứng 60.000đ/40.000đ. C tham gia xét ngưỡng theo chính sách nhưng không nhận phần giảm mã. Không lấy toàn bộ 1.100.000đ làm mẫu số phân bổ khi chính sách chỉ cho A/B nhận giảm.

Sau giảm còn đúng ngưỡng 1.000.000đ nên có G và hỗ trợ giao 20.000đ. Tiền khách phải trả:

```text
Tiền hàng sau các lớp giảm       1.000.000
Phí giao tiêu chuẩn                 40.000
Trừ hỗ trợ giao                     20.000
Tổng cần trả                    1.020.000
```

Q71 ghi cả tổng 1.020.000đ, năm đơn vị phải giao, các phần phân bổ và các căn cứ quyền. Không chỉ lưu “giảm 200.000đ” rồi để lần trả hàng sau tự tìm cách chia.

### 6.3. Dùng hạn đúng ở mốc chấp nhận

Q71 có hiệu lực đến **trước 09:08**, không phải 09:10. Hai ca sau độc lập:

| Ca | Diễn biến | Kết quả đúng |
|---|---|---|
| Nhận kịp | Quyết định nhận I71 được xác lập 09:07:59; đủ hàng, lượt và dữ liệu | Tạo một O71 theo Q71, cần thu 1.020.000đ; cửa sổ chờ thu kết thúc trước 09:22:59 |
| Đến biên | Khách bấm lúc 09:07:58 nhưng mốc quyết định là đúng 09:08:00 | Không nhận theo Q71; lập phương án mới nếu còn mua được, xin khách đồng ý |

Trong ca đến biên, giả sử giá nền, hạng, hàng và phí không đổi, chỉ M100 hết hiệu lực. Bản Q72 mới có A tổng 540.000đ, B 360.000đ, C 200.000đ; tiền hàng 1.100.000đ. Vẫn đủ ngưỡng quà/hỗ trợ giao, nên cần trả **1.120.000đ**. Khách có thể đồng ý Q72, sửa phần mua hoặc không tiếp tục. Không thu 1.120.000đ bằng sự đồng ý cũ với 1.020.000đ.

### 6.4. Biến thể có bảo lưu giá nhưng không có bảo lưu mọi điều kiện

Các nhánh dưới đây **không cộng dồn** với nhau hoặc với ca đến biên:

- **Giá A tăng trong hạn:** giá hiện hành tăng lên 320.000đ lúc 09:06, nhưng Q71 bảo lưu đơn giá nền của tập cũ. Nếu nhận Q71 trước 09:08 và đủ điều kiện khác, vẫn dùng A 300.000đ. Không tự thay bằng giá mới chỉ vì bộ tính giá biết giá mới.
- **Cùng nhánh giá tăng nhưng Q71 đã hết hạn:** khi phải phát hành bản mới sau 09:08, không còn bảo lưu Q71 và không còn M100. A sau giảm hạng là 576.000đ cho hai chiếc, B 360.000đ, C 200.000đ; hàng 1.136.000đ, phí ròng 20.000đ, tổng **1.156.000đ**. Đây không phải tổng 1.120.000đ của nhánh không tăng giá.
- **Lượt M100 hết trước 09:08:** Q71 chưa giữ lượt nên không thể chấp nhận đủ quyền chỉ dựa vào hạn. Nếu không có cơ chế bù ưu đãi đã được quy định, giải thích mất lượt và đưa bản không mã cho khách chọn. Không âm thầm chuyển sang mã khác có cùng số giảm nhưng khác tập nhận.
- **B cuối bị giao dịch khác giữ:** Q71 còn hạn nhưng chưa giữ B. Theo chính sách nhận đủ của ca, không nhận đơn thiếu B. Có thể đưa phương án phần hàng khác, nhưng phải lập bản và sự đồng ý mới.
- **G không còn:** quà là phần phương án khách đồng ý. Phải dùng chính sách thiếu quà và lấy lựa chọn cần thiết; không tự ghi “có quà” khi chưa giữ hoặc tự xóa G chỉ vì G có giá 0.

### 6.5. Sản phẩm mẫu bàn giao: hợp đồng Q71 và bộ quyết định

Sản phẩm phân tích hoàn chỉnh của ca là bộ quy tắc sau, đi cùng sổ tiền ở mục 6.2. Đây là chính sách giả định của cửa hàng trong bài, không phải quy tắc mặc định cho mọi nền tảng.

| Thành phần hợp đồng | Nội dung đã chốt để triển khai và nghiệm thu |
|---|---|
| Định danh và sự đồng ý | Q71-v3 cho G71-v18; khách K71 đồng ý đúng năm đơn vị A-1/A-2/B-1/C-1/G-1, phương án giao và sổ tiền 1.020.000đ; ý định nhận là I71 |
| Hiệu lực và nguồn thời gian | [09:00, 09:08) UTC+7; so mốc quyết định nhận đơn có thẩm quyền với hạn, không so giờ bấm hoặc giờ trả phản hồi |
| Bảo lưu và điều kiện còn phải xét | Giữ giá nền của đúng phương án trong hạn; chưa giữ hàng, quà hoặc lượt M100; vẫn kiểm tra khả năng phục vụ và quyền ưu đãi tại mốc nhận |
| Điều kiện chốt toàn bộ | Đúng nội dung khách đồng ý, còn hiệu lực, đủ A:2/B:1/C:1/G:1 và lượt mã; không tự nhận thiếu hay thay quà. Nếu một phần giữ thất bại, không công bố nhận đủ; giải quyết lượng đã giữ theo kết quả thực tế |
| Kết quả nhận và đồng hồ mới | Một I71 hợp lệ tạo tối đa một O71. Nhận 09:07:59 thì O71 cần thu 1.020.000đ đến trước 09:22:59; Q71 hết hạn không đổi bản tiền hoặc tự hủy O71 |
| Thay đổi cần chọn lại | Q72 không M100 là 1.120.000đ trong nhánh giá nền không đổi; phải hiển thị bản mới và lấy đồng ý, không tái sử dụng đồng ý Q71 để thu chênh |
| Căn cứ sau giao | Giữ sổ theo đơn vị và lịch sử quyền đã/đang hoàn; ca trả B-1 cùng G-1, không hoàn phí, cho quyền tiền 320.000đ một lần theo chính sách mục 9 |

**Nhật ký đầu-cuối của ca chính:** phát hành Q71 lúc 09:00 → khách đồng ý v3 → nhận I71 lúc 09:07:59, giữ đủ năm đơn vị và quyền mã → thu đủ 1.020.000đ lúc 09:15 → chuyển lượng giữ sang thực hiện, giao đủ → nhận hồ sơ trả B-1 và G-1 → ghi quyền hoàn 320.000đ → xác nhận hoàn thành công một lần → còn ròng 700.000đ. Mỗi chuyển tiếp phải có tham chiếu Q/I/O, sự kiện, thời điểm và lượng/tiền liên quan; việc quà về khu kiểm tra không tự tăng hàng bán được.

Bộ tiêu chí Given–When–Then dưới đây là đầu ra có thể giao thẳng cho người thiết kế kiểm thử. Các hàng là ca **độc lập** trừ chuỗi ca chính vừa nêu; không cộng nghĩa vụ của ca thu muộn vào ca đã giao rồi trả hàng.

| Mã | Given — Dữ kiện đã có | When — Sự kiện cần phân xử | Then — Kết quả phải quan sát được |
|---|---|---|---|
| Q71-01 | Đúng Q71-v3/G71-v18, khách đã đồng ý, đủ toàn bộ hàng và lượt mã | Quyết định nhận I71 tại 09:07:59 | Một O71, giữ A:2/B:1/C:1/G:1 và lượt M100, tổng 1.020.000đ, hạn chờ thu trước 09:22:59; sổ tiền theo mục 6.2 |
| Q71-02 | Chưa có kết quả nhận I71, khách bấm trước hạn | Quyết định nhận được xác lập đúng 09:08:00 | Không nhận bằng Q71; nếu chỉ mã hết và các đầu vào khác giữ nguyên, trình Q72 giá 1.120.000đ để khách chọn, chưa tự thu hoặc giữ như đơn đã nhận |
| Q71-03 | Q71 còn hạn nhưng B cuối đã thuộc giao dịch khác | Đánh giá đủ nguồn cho ý định mới | Không xác nhận đủ đơn hoặc lấy B của người khác; trả thiếu nguồn. Lượng đã giữ riêng cho lần thử này phải được giải quyết, không được báo khả dụng khi kết quả giải phóng chưa rõ |
| Q71-04 | I71 đã tạo O71 lúc 09:07:59 nhưng phản hồi bị mất | Gửi lại cùng I71 và cùng nội dung sau 09:08 | Trả đúng O71 và bản chốt cũ, không tạo đơn, giữ hàng hay chiếm lượt mã lần hai; nếu đổi nội dung dưới cùng I71 thì trả xung đột |
| Q71-05 | O71 đã thu đủ 09:15 và lượng đã chuyển sang thực hiện | Tác vụ hạn chờ thu cũ chạy tại 09:22:59 | Không giải phóng lượng của O71; bằng chứng thu và chuyển nghĩa vụ chi phối, không phải việc Q71 hoặc đồng hồ chờ cũ đã hết |
| Q71-06 | Ca chính đã giao đủ, nhận trả B-1/G-1; quyền 320.000đ đang chờ hoàn | Gửi lại hồ sơ hoặc nhận lặp xác nhận thành công | Quyền 320.000đ chỉ bị chiếm một lần; gửi lại hồ sơ không đổi trạng thái chờ thành thành công. Khi xác nhận hoàn thành công, tổng đã hoàn chỉ 320.000đ và ròng 700.000đ; G giá 0 không tạo khoản hoàn, hàng trả chưa tự thành lượng bán được |
| Q71-07 | Nhánh độc lập: hết chờ thu đã đối chiếu và giải phóng an toàn; B thuộc đơn khác, không tiếp tục thực hiện | Thực nhận 1.020.000đ lúc 09:24 | Ghi một khoản thu và một nghĩa vụ hoàn đủ 1.020.000đ; không lấy lại B và không cộng thêm quyền 320.000đ của ca trả hàng |

**Bốn lựa chọn thiết kế và lý do:**

1. **Lấy hạn sớm nhất trong các ràng buộc không được bảo lưu:** M100 kết thúc 09:08 làm lời hứa đầy đủ hết hiệu lực, dù tuổi Q và biểu phí còn. Cách này ngăn kéo dài quyền bằng một đồng hồ hiển thị dài hơn.
2. **Tách bảo lưu giá khỏi giữ lượng/quyền:** giữ giá A cũ không tạo thêm B hoặc lượt M100 cuối. Vì vậy phải có kết quả đủ nguồn tại nhận đơn, đồng thời phân biệt thất bại chắc chắn với kết quả chưa rõ để tránh bán vượt hoặc giải phóng nhầm.
3. **Chốt theo từng đơn vị và đúng tập nhận giảm:** C góp vào ngưỡng nhưng không nhận M100; lưu A-1/A-2/B-1 ngay lúc nhận làm quyền hoàn có căn cứ và không lệ thuộc giá hiện hành.
4. **Khóa kết quả theo ý định và chuyển sang đồng hồ đơn:** khách thử lại vì mất mạng vẫn chỉ có một giao dịch; Q hết sau đó không phá cam kết. Ngoại lệ tiền đến sau khi giữ đã giải phóng phải đi nhánh đối soát/hoàn riêng, không giả vờ rằng nhận đơn ban đầu vẫn còn nguyên nguồn lực.

## 7. Tái tính và xin đồng ý lại mà không đánh mất bản cũ

### 7.1. Quy trình tái tính ở bước chốt đơn

Khi một điều kiện phá hiệu lực xảy ra, xử lý theo một luồng có kết quả rõ:

1. Nhận diện đúng Q, giỏ, bản dữ liệu nhận/giao và ý định đang xét. Nếu I đã có kết quả, ưu tiên đọc kết quả của I trước khi coi đây là đề nghị mới.
2. Xác định phần dữ liệu còn được bảo lưu và phần phải đánh giá lại. Ghi lý do, không chỉ trả “báo giá lỗi”.
3. Xác định tập hàng còn mua được, phương án phục vụ và các lựa chọn bắt buộc. Không giảm lượng hoặc đổi nhà bán ngầm.
4. Tính các lớp giá, quyền và phí theo một tập đầu vào nhất quán; phân bổ đến đơn vị theo quy tắc đã chọn.
5. Phát hành Q mới với hạn mới được suy từ các điều kiện thực sự áp dụng. Liên kết Q mới với Q bị thay thế.
6. Trình bày khác biệt và nhận sự đồng ý đúng bản. Nếu trong lúc khách chọn lại có biến động mới, không gắn lựa chọn vào một bản khác chưa được khách thấy.
7. Tại mốc nhận đơn, kiểm tra lại các điều kiện chưa được bảo đảm. Nếu đủ, chốt một kết quả; nếu không đủ, trả đúng trạng thái và lựa chọn tiếp.

Không xóa Q71 chỉ vì đã có Q72. Q71 có thể là căn cứ của một I71 đã được xử lý nhưng phản hồi chưa tới. Việc hệ thống hiện Q72 không cho phép viết lại O71 nếu I71 thực ra đã được nhận theo Q71.

### 7.2. Cùng tổng vẫn có thể phải xin đồng ý lại

Ví dụ độc lập: hai món X 60.000đ và Y 40.000đ, cùng tổng trước giảm 100.000đ. Q-A giảm 10.000đ theo tỷ trọng, nên X trả 54.000đ và Y trả 36.000đ. Q-B cũng giảm 10.000đ nhưng chỉ Y nhận giảm, nên X trả 60.000đ, Y trả 30.000đ. Tổng hai bản đều 90.000đ, nhưng tiền hoàn một Y theo chính sách bảo lưu phân bổ sẽ khác nhau.

Nếu khách đồng ý Q-A mà hệ thống nhận Q-B chỉ vì tổng không đổi, quyền giao dịch đã thay đổi mà không có căn cứ chấp thuận. Bộ so sánh cần nhìn nội dung và phân bổ có ý nghĩa, không chỉ nhìn tổng.

### 7.3. Phần dư phải ổn định trong bản đã chốt

Một ví dụ độc lập khác có ba đơn vị X 50.001đ, Y 29.999đ, Z 20.000đ. Giảm 10.000đ theo tỷ trọng tổng 100.000đ, lấy phần nguyên rồi cấp phần dư cho phần lẻ lớn nhất:

| Đơn vị | Giảm lý tưởng | Phần giảm chốt | Ròng |
|---|---:|---:|---:|
| X | 5.000,1 | 5.000 | 45.001 |
| Y | 2.999,9 | 3.000 | 26.999 |
| Z | 2.000 | 2.000 | 18.000 |
| Tổng | 10.000 | 10.000 | 90.000 |

Nếu báo giá mới được lập hợp lệ, nó có thể có phân bổ mới theo đầu vào mới. Nhưng sau chấp nhận, đổi thứ tự hiển thị không được chuyển một đồng phần dư giữa các đơn vị của cùng bản. Khi hoàn Y phải dùng 26.999đ của bản chốt, không chạy lại theo giá hiện tại rồi làm tròn khác.

## 8. Ranh giới nhận đơn: cùng lúc kiểm tra hạn, phiên bản và nguồn lực

### 8.1. Bốn kết quả cần phân biệt

Một yêu cầu đặt dựa trên báo giá có thể có kết quả đã chấp nhận, đã từ chối, đang xử lý hoặc chưa rõ kết quả. Hai trạng thái cuối không tương đương “chưa có đơn”. Mất kết nối ở phía khách không cho phép tạo ý định mới và giữ thêm hàng chỉ để thử lại.

| Trạng thái của I71 | Cách xử lý khi khách gửi lại |
|---|---|
| Đã chấp nhận O71 | Trả cùng O71 và trạng thái hiện tại; không xét lại Q71 để tạo thêm đơn |
| Đã từ chối vì Q hết hạn | Trả lý do/kết quả cũ; muốn mua bản mới cần một đề nghị được xác nhận đúng nội dung |
| Đang xử lý | Cho biết đang xử lý và cách theo dõi; không tạo giao dịch song song |
| Chưa rõ kết quả | Đối chiếu chính I71 trước khi quyết định phát sinh mới hoặc giải phóng |

Gửi lại cùng I nhưng đổi từ Q71 sang Q72 là xung đột nội dung, không phải một lần gửi lại hợp lệ. Cần trả trạng thái xung đột hoặc hướng khách bắt đầu một ý định mới sau khi đã giải quyết ý định cũ. Không cho cùng khóa mang hai cam kết khác nhau.

### 8.2. Cạnh tranh với giây hết hạn

Thiết kế phải nói rõ thứ tự phân xử khi hết hạn và nhận đơn gần nhau. Trong chính sách ca mẫu, quyết định chấp nhận chỉ hợp lệ khi được xác lập trước thời điểm kết thúc của Q. Nếu quyết định đã hoàn tất đúng hạn, tác vụ đánh dấu Q hết hiệu lực đến sau chỉ ngăn dùng Q cho đề nghị mới. Nó không được xóa kết quả đã có.

Không kiểm tra Q còn hạn ở đầu xử lý rồi cho phép vô hạn thời gian để chốt. Cũng không lấy thời điểm phản hồi về máy khách làm mốc nhận đơn. Cần một dấu vết quyết định có thẩm quyền và có thể đối chiếu với khoảng hiệu lực.

### 8.3. Cạnh tranh hàng và quyền cuối

Hai khách cùng có Q còn hiệu lực không có nghĩa cả hai đều được nhận chiếc B cuối. Nếu báo giá chỉ giữ giá, nơi chấp nhận vẫn phải phân xử một nguồn B. Kết quả được nhận phải gắn một chỗ giữ hoặc một nghĩa vụ hàng có căn cứ; bên còn lại nhận kết quả thiếu nguồn, không phải một đơn báo thành công nhưng không có hàng.

Giữ được A nhưng không giữ được B không đủ để nhận toàn bộ đề nghị trong ca chính. Các giữ tạm đã tạo cần được giải quyết theo chính sách, có kết quả theo dõi được. Không tuyên bố mọi thứ đã giải phóng trong khi một nguồn vẫn chưa rõ kết quả. Nếu doanh nghiệp cho phép nhận một phần, đó là phương án khác phải có tập tiền, quà, phí và sự đồng ý phù hợp.

### 8.4. Luồng quyết định nghiệp vụ

```mermaid
flowchart TD
    A["Nhận ý định và bản khách đồng ý"] --> B{"Cùng ý định đã có kết quả?"}
    B -- "Có" --> C["Đối chiếu nội dung và trả kết quả hiện có"]
    B -- "Chưa" --> D{"Đúng phiên bản và còn hiệu lực?"}
    D -- "Không" --> E["Nêu thay đổi và lập phương án mới"]
    E --> F["Khách chọn và đồng ý đúng bản mới"]
    F --> D
    D -- "Có" --> G{"Đủ điều kiện và nguồn lực tại mốc nhận?"}
    G -- "Không" --> H["Trả thiếu nguồn hoặc trạng thái cần đối chiếu"]
    G -- "Có" --> I["Chốt một đơn và bản tiền theo đơn vị"]
    I --> J["Theo hạn chờ thu của đơn"]
    J --> K["Thực hiện hoặc giải quyết ngoại lệ tiền và giữ"]
```

Sơ đồ không có nghĩa cứ có bản mới là đương nhiên được nhận. Vòng kiểm tra vẫn phải dùng phiên bản khách thực sự đồng ý và nguồn lực còn hợp lệ. Nhánh trả kết quả hiện có không bỏ qua kiểm tra cùng nội dung; một I bị sửa nội dung phải được nhận diện là xung đột.

## 9. Sau nhận đơn: báo giá hết hạn không được viết lại tiền hoặc hàng

### 9.1. Ca thành công và trả một phần

Tiếp ca O71 được nhận 09:07:59. Cửa hàng thu đủ 1.020.000đ lúc 09:15, trước hạn chờ thu. Lượng giữ chuyển sang thực hiện O71; đến 09:22:59, tác vụ chờ thu cũ không được trả hàng của O71 cho người khác. Sau đó giao đủ A:2/B:1/C:1/G:1.

Khách được chấp nhận trả B-1 và trả lại G. Chính sách nhánh này bảo lưu tiền ròng của hàng khách giữ, không hoàn phí giao đã thực hiện, không thu hồi giảm hạng hoặc M100 trên A/C, không phát hành lại lượt M100 cho một lần trả một phần. Quà giá 0 không có khoản hoàn riêng. Không có phí trả khác.

| Khoản | Trước trả | Điều chỉnh sau khi nhận trả hợp lệ | Còn lại |
|---|---:|---:|---:|
| A-1 và A-2 | 480.000 | 0 | 480.000 |
| B-1 | 320.000 | −320.000 | 0 |
| C-1 | 200.000 | 0 | 200.000 |
| G-1 | 0 | Nhận lại hiện vật, không sinh hoàn riêng | 0 |
| Phí giao khách đã trả | 20.000 | 0 | 20.000 |
| Tổng | 1.020.000 | −320.000 | 700.000 |

Số hoàn B là **320.000đ**, không phải giá nền 400.000đ hoặc giá sau giảm hạng 360.000đ. Q71 đã hết hiệu lực từ lâu nhưng vẫn là nguồn căn cứ của bản chốt O71. Không dùng Q72 không mã để tăng tiền B rồi hoàn 360.000đ.

Chấp nhận trả B tạo quyền hoàn. Lệnh hoàn đang chờ phải chiếm quyền 320.000đ để yêu cầu gửi lại hoặc hồ sơ khác cùng nhắm B-1 không được cấp thêm. Khi kết quả hoàn thành công tới hai lần, tổng hoàn vẫn 320.000đ, tiền ròng vẫn 700.000đ. Nhận B/G về khu kiểm tra cũng chưa chứng minh cả hai được bán lại ngay.

### 9.2. Tiền đến sau khi giữ đã hết là nhánh độc lập

Giả sử O71 chưa thu, hết hạn chờ thu hợp lệ lúc 09:22:59 và nguồn đã giải phóng. B đã thuộc giao dịch khác. Đến 09:24, nhận xác nhận thực thu 1.020.000đ của O71. Chính sách nhánh này không tiếp tục đơn khi không còn đủ hàng và không có sự đồng ý thay thế.

Kết quả cần có: ghi một khoản thực nhận 1.020.000đ, không lấy lại B của người khác, không phục hồi giữ chỉ vì tiền tới, tạo đúng một nghĩa vụ hoàn toàn bộ 1.020.000đ và theo dõi đến khi hoàn thành. Thông báo thu hoặc hoàn gửi lại không nhân khoản tiền. Nhánh này không có giao đủ rồi trả B, nên **không cộng thêm 320.000đ** của ca trả hàng.

Nếu doanh nghiệp cho phép thử giữ lại sau thu muộn, phải đặc tả kiểm tra, sự đồng ý và kết quả thất bại. Không suy ra quyền ấy từ việc Q71 đã từng hợp lệ.

### 9.3. COD và thu một phần phải có sổ riêng

Với COD chưa thu đồng nào, hủy trước giao không tạo khoản hoàn tiền mặt. Nó điều chỉnh nghĩa vụ cần thu, hàng và quyền theo chính sách. “Tổng đơn giảm 320.000đ” không chứng minh đã có 320.000đ để trả lại khách.

Ví dụ độc lập: đã thu thành công 400.000đ trên nghĩa vụ ban đầu 1.020.000đ. Trước thực hiện, chấp nhận bỏ B và bảo lưu A/C cùng phí ròng 20.000đ theo thỏa thuận mới, nghĩa vụ còn 700.000đ. Khi chưa có khoản hoàn hoặc phí khác, còn phải thu **300.000đ**, không phải hoàn B 320.000đ rồi lại đòi thu phần thiếu. Nếu bản thay đổi làm đổi phí hoặc quyền quà thì phải tính lại nghĩa vụ theo chính sách đó trước, không lấy con số 700.000đ của ví dụ áp cho mọi ca.

## 10. Dữ liệu đối soát và đầu ra bàn giao

Người phân tích cần bàn giao một bộ quy tắc mà đội giao diện, đặt hàng, giá, quyền lợi, kho và đối soát có thể dùng chung. Không cần quy định công nghệ lưu trữ, nhưng cần quy định kết quả quan sát được và các dấu vết không được mất.

| Đầu ra | Nội dung tối thiểu | Câu hỏi giải thích được |
|---|---|---|
| Bản báo giá | Q/version, tập mua, chủ thể, nơi nhận, tiền/quyền, căn cứ và hiệu lực | Khách đã được đề nghị mua gì và đến khi nào? |
| Hợp đồng bảo lưu | Thành phần được giữ, điều kiện phải kiểm tra, sự kiện phá hiệu lực | Vì sao giá mới có hoặc không thay bản cũ? |
| Bản so sánh | Q cũ/Q mới, trường thay đổi, lý do, tiền/quyền trước sau | Vì sao khách cần đồng ý lại dù tổng có thể không đổi? |
| Chấp thuận | Chủ thể thao tác, Q/version và nội dung được đồng ý | Nút bấm có thực sự ứng với bản đã nhận không? |
| Kết quả ý định | I, nội dung, trạng thái, mốc quyết định và O nếu có | Gửi lại có tạo thêm đơn hay chỉ đọc lại? |
| Giữ và chuyển nghĩa vụ | Nguồn/đơn vị/lượng, hạn, kết quả giữ, giải phóng hoặc chuyển | Hàng cuối thuộc về giao dịch nào? |
| Bản chốt đơn | Tiền và phân bổ theo đơn vị, quyền kèm theo, phí, hạn chờ thu | Trả một món phải dùng căn cứ nào? |
| Sổ thu và hoàn | Khoản thực thu, nghĩa vụ hoàn, phần chờ và thành công, liên kết nguồn | Đã hoàn bao nhiêu, còn chờ bao nhiêu và có bị trùng không? |

Thông báo cho khách cần nói được ba ý: bản nào vừa hết hiệu lực hoặc thay đổi; phần mua và quyền nào bị ảnh hưởng; khách có thể làm gì tiếp. “Vui lòng thử lại” không đủ khi có thể đã có đơn hoặc đã có tiền. Với trạng thái chưa rõ, hướng đọc kết quả của cùng ý định khác với việc xin đồng ý một báo giá mới.

Không đưa dữ liệu không cần thiết vào hồ sơ chỉ để “dễ điều tra”. Tên chủ thể, định danh giao dịch và phiên bản chính sách cần đủ để đối chiếu phạm vi; không cần sao chép toàn bộ hồ sơ khách hoặc thông tin trả tiền nhạy cảm vào mọi bản báo giá. Phân quyền xem và giải thích nên bám người cần xử lý giao dịch.

## 11. Ma trận tiêu chí nghiệm thu

Các ca gắn Q71 dùng đúng chính sách của mục 6. Những ca biến thể là độc lập trừ khi dòng mô tả nói tiếp từ một kết quả trước đó.

| Mã | Điều kiện và hành động | Kết quả phải quan sát được |
|---|---|---|
| HL01 | Phát hành Q71 09:00 với các hạn 09:10/09:08/09:12/09:20/09:30 | Hiệu lực kết thúc trước 09:08; lưu căn cứ M100 giới hạn bản |
| HL02 | Nhận đủ điều kiện tại 09:07:59 | Một O71 theo Q71, tổng 1.020.000đ, đúng A:2/B:1/C:1/G:1 |
| HL03 | Mốc quyết định đúng 09:08:00 | Không nhận theo Q71; không dùng giờ bấm sớm hơn để lách biên |
| HL04 | Biểu diễn cùng mốc bằng 09:08 UTC+7 và 02:08 UTC | Cho cùng kết luận hết hiệu lực |
| HL05 | Tải lại trang 09:07, không đổi đầu vào | Không tự sửa hạn Q71 hoặc giữ thêm hàng/lượt |
| HL06 | Sau 09:08, giá/hạng/phí không đổi, chỉ M100 hết | Q72 tổng 1.120.000đ; không thu bằng sự đồng ý Q71 |
| HL07 | A tăng 320.000đ lúc 09:06, Q71 còn hạn và bảo lưu nền | Nhận hợp lệ theo giá A 300.000đ, nếu đủ các điều kiện còn lại |
| HL08 | Tiếp nhánh A tăng, lập Q mới sau 09:08 không mã | Tổng 1.156.000đ; không lẫn tổng của nhánh giá không tăng |
| HL09 | Q71 chưa hết nhưng lượt M100 không còn, chưa giữ lượt | Không áp lượt vượt quyền; giải thích và đưa phương án phù hợp |
| HL10 | Hai khách có Q còn hạn cùng xin B cuối | Chỉ một cam kết có nguồn B; bên còn lại không được báo nhận đủ |
| HL11 | Giữ được A nhưng B không giữ được theo chính sách nhận đủ | Không chấp nhận âm thầm phần A; giữ tạm được giải quyết có trạng thái |
| HL12 | Khách đổi địa chỉ hoặc chọn nhận tại điểm | Tái đánh giá đúng phạm vi hàng/phí/quyền; lấy đồng ý đúng bản |
| HL13 | Khách đổi lượng hoặc cấu hình sau khi đã xem Q | Không nhận theo fingerprint nội dung cũ; tiền/ngưỡng được tính trên phần mới |
| HL14 | Hai bản cùng tổng 90.000đ nhưng Y ròng 36.000đ/30.000đ | Nhận diện thay đổi quyền hoàn; không xem hai bản là tương đương chỉ vì tổng |
| HL15 | I71 đã chấp nhận đúng hạn, khách gửi lại sau 09:08 | Trả cùng O71 và bản chốt, không tạo thêm giữ/đơn hoặc bắt trả giá mới |
| HL16 | Cùng I71 nhưng thay nội dung Q71 thành Q72 | Báo xung đột; không gắn khóa cũ với cam kết thứ hai |
| HL17 | Mất phản hồi, I71 chưa rõ kết quả | Đối chiếu I71; không tự coi thất bại để tạo I mới/giải phóng tùy tiện |
| HL18 | O71 chấp nhận 09:07:59, Q hết 09:08 | O71 vẫn theo hạn chờ thu 09:22:59; không hủy vì Q hết |
| HL19 | Thu đủ 09:15 rồi tác vụ hạn chờ thu cũ chạy | Không giải phóng lượng đã chuyển sang thực hiện O71 |
| HL20 | Ca giao đủ, nhận trả B và G theo mục 9.1 | B quyền hoàn 320.000đ; quà không hoàn riêng; ròng sau thành công 700.000đ |
| HL21 | R-B đang chờ hoặc thông báo thành công tới lặp | Quyền bị chiếm một lần, tổng hoàn tối đa 320.000đ cho B-1 |
| HL22 | Nhánh hết/giải phóng giữ rồi thực thu muộn, không tiếp tục | Một nghĩa vụ hoàn 1.020.000đ; không phục hồi B hoặc cộng nhánh hoàn B |
| HL23 | COD chưa thu, hủy trước giao | Không ghi hoàn tiền chưa thu; điều chỉnh nghĩa vụ/hàng/quyền có căn cứ |
| HL24 | Ví dụ thu 400.000đ, nghĩa vụ mới 700.000đ | Còn phải thu 300.000đ; không mặc định hoàn 320.000đ của ca đã thu đủ |

Ma trận không phải lời tuyên bố đã chạy trên một hệ thống thật. Đây là bộ kết quả kỳ vọng để người học chuyển thành kiểm thử với dữ liệu nguồn, mốc quyết định và bằng chứng tương ứng. Mỗi ca phải ghi rõ đang chạy nhánh nào; không ghép số tiền giữa hai lịch sử loại trừ nhau.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hệ quả trên giao dịch | Cách đặc tả lại |
|---|---|---|
| Chọn mười phút cho mọi Q mà không đọc hạn thành phần | Dùng mã hoặc hạng ngoài phạm vi được phép | Lập bảng hạn thực sự ràng buộc và cách bảo lưu từng thành phần |
| Coi đếm ngược là giữ được hàng | Hai khách đều được hứa chiếc cuối | Tách hiệu lực giá với kết quả giữ theo nguồn/đơn vị |
| Dùng giờ máy khách làm mốc xét | Chỉnh đồng hồ hoặc lệch múi giờ làm khác quyền | Chọn mốc có thẩm quyền, quy đổi cùng thời điểm và kiểm tra biên |
| Gia hạn bằng cách tải lại trang | Kéo dài giá/lượt không giới hạn và mất vết bản cũ | Chỉ gia hạn theo chính sách; phát hành bản thay thế có kiểm tra |
| Đọc giá mới rồi ghi đè giá đã bảo lưu trong hạn | Phá lời hứa của bản còn dùng được | Lưu phạm vi bảo lưu và chỉ đọc lại phần chưa được bảo đảm |
| Giữ giá nên bỏ qua ngừng bán hoặc không phục vụ vùng | Nhận một nghĩa vụ không thể hoặc không được thực hiện | Định nghĩa các điều kiện chặn độc lập với giá |
| Chỉ so tổng để quyết định có thay đổi không | Cùng tổng nhưng quyền hoàn/quà khác | So nội dung có ý nghĩa và phân bổ theo đơn vị |
| Tính lại một lớp nhưng giữ các ngưỡng cũ | Tổng hàng, quà và hỗ trợ giao mâu thuẫn | Tái tính chuỗi phụ thuộc trên cùng tập đầu vào |
| Xem mất phản hồi là chưa có đơn | Gửi lại tạo hai đơn và giữ gấp đôi | Lưu kết quả theo ý định, phân biệt chưa rõ với đã từ chối |
| Cùng ý định nhưng chấp nhận nội dung khác | Không biết khách mua theo Q nào | So nội dung gửi lại và trả xung đột khi bị thay |
| Hủy đơn đã nhận khi Q nguồn vừa hết | Mất hàng/ưu đãi dù khách đã được nhận đúng hạn | Đổi từ đồng hồ Q sang cam kết và hạn của đơn đúng mốc |
| Thu đủ rồi vẫn để tác vụ cũ giải phóng hàng | Bán lại lượng đang phục vụ đơn đã trả tiền | Chuyển rõ nghĩa vụ, kiểm tra trạng thái trước giải phóng |
| Dùng báo giá mới để tính hoàn của đơn cũ | Hoàn 360.000đ thay vì 320.000đ của B | Dùng bản chốt và lịch sử quyền đã/đang hoàn |
| Cộng tiền hoàn của ca giao đủ vào ca thu muộn không giao | Hoàn quá khoản thực nhận | Tách nhánh độc lập, đối chiếu nghĩa vụ và nguồn thu riêng |

## Bài thực hành

Các bài dưới đây độc lập với Q71 và độc lập với nhau. Người học nên lập bảng mốc, tập mua, tiền và kết quả trước khi mở phần gợi ý.

### Bài 1. Chọn hạn và phân xử đúng giây kết thúc

Q-A phát hành 14:00 theo UTC+7, tuổi tối đa 12 phút. Mã đang dùng kết thúc 14:09, chưa được giữ qua hạn. Biểu phí được bảo lưu đến 14:15; hạng khách còn đến 14:20. Giá nền được bảo lưu trong hạn Q. Q không giữ hàng. Mốc xét là lúc quyết định nhận đơn được xác lập; khoảng kết thúc không bao gồm.

1. Xác định khoảng hiệu lực của Q-A và biểu diễn mốc kết thúc bằng UTC.
2. Tại 14:08, khách tải lại trang không đổi dữ liệu. Q có tự đến hạn mới 14:20 không? Vì sao?
3. So sánh quyết định nhận ở 14:08:59 với đúng 14:09:00, giả sử các điều kiện khác đủ.
4. O-A được nhận 14:08:59 và có hạn chờ thu 18 phút. Q hết hiệu lực sau đó có làm O-A mất giá không? Tính hạn chờ thu theo cùng quy ước.
5. Q còn hạn nhưng món cuối đã thuộc giao dịch khác. Có thể nhận đủ chỉ vì khách đã thấy đếm ngược không?

<details>
<summary>Gợi ý tự đối chiếu bài 1</summary>

1. Hạn danh nghĩa 14:12 nhưng mã giới hạn ở 14:09, nên khoảng [14:00, 14:09) UTC+7. Mốc kết thúc tương đương 07:09 UTC.
2. Không. Xem lại không tự tạo lời hứa hoặc giữ thêm nguồn. Chỉ được gia hạn theo quy tắc riêng, sau kiểm tra và lập bản đúng phạm vi; không sửa lùi lịch sử Q-A.
3. 14:08:59 còn trong khoảng, có thể nhận nếu đủ nguồn và đúng nội dung. Đúng 14:09:00 thì không nhận theo Q-A; cần phương án mới và sự đồng ý cần thiết.
4. O-A theo bản chốt đã nhận đúng hạn. Hạn chờ thu kết thúc trước 14:26:59; Q hết lúc 14:09 chỉ ngăn đề nghị mới, không tự hủy O-A.
5. Không. Q-A chỉ bảo lưu giá, không giữ món. Theo chính sách nhận đủ phải trả thiếu nguồn hoặc đưa phương án khác cần khách chọn. Không tước hàng của giao dịch đã được nhận.

</details>

### Bài 2. Tính bản mới và tiền hoàn theo đúng bản đã nhận

Q-B có A × 2 giá 250.000đ/chiếc, B × 1 giá 300.000đ; cả hai nhận mã M80 giảm 80.000đ theo tỷ trọng tiền hàng. Phí giao ròng 20.000đ. Không có hạng, điểm hoặc quà. Q-B có hạn danh nghĩa bảo lưu nền đến trước 10:10, nhưng mã M80 kết thúc 10:06 và không có bảo lưu mã qua hạn. Bảo lưu nền chỉ dùng trong chính bản Q-B còn đủ hiệu lực, không được chuyển sang Q mới sau khi bản đầy đủ đã hết hiệu lực. Q phát hành 10:00. Mốc nhận đơn vẫn như bài học.

Lúc 10:04 giá A hiện hành tăng lên 260.000đ. Nhánh S: O-B được nhận theo Q-B lúc 10:05, đủ nguồn, thu/giao đủ rồi khách trả một A; chính sách bảo lưu giá món giữ, không hoàn phí giao, không thu phí khác. Nhánh T độc lập: chưa nhận đơn trước 10:06, đến 10:07 phải lập bản mới theo giá hiện hành và không mã.

1. Tính hạn hiệu lực của bản Q-B đầy đủ và sổ phân bổ M80 đến từng đơn vị.
2. Tính tổng O-B trong nhánh S. Giá hiện hành A tăng có làm thay số đã nhận không?
3. Tính quyền hoàn một A và tiền ròng còn lại sau hoàn thành công trong nhánh S. Nếu khoản ấy đang chờ, yêu cầu gửi lại có được sinh thêm quyền không?
4. Tính tổng bản mới trong nhánh T và mô tả điều kiện để thu theo bản ấy.
5. Vì sao không dùng tiền A của nhánh T để tính hoàn cho nhánh S?

<details>
<summary>Gợi ý tự đối chiếu bài 2</summary>

1. Q-B đầy đủ kết thúc trước 10:06, dù hạn bảo lưu nền là 10:10. Hàng trước giảm 800.000đ; A tổng 500.000đ nhận 50.000đ giảm, mỗi chiếc nhận 25.000đ và trả 225.000đ. B nhận 30.000đ giảm, trả 270.000đ. Tổng hàng ròng 720.000đ.
2. Tổng O-B là 720.000 + 20.000 = 740.000đ. Nhận 10:05 hợp lệ và nền A 250.000đ được bảo lưu, nên giá mới 260.000đ không sửa bản chốt.
3. Một A có quyền 225.000đ; hoàn thành công để tiền ròng 515.000đ = A còn 225.000 + B 270.000 + phí 20.000. Khoản chờ đã chiếm đúng quyền; yêu cầu lặp hoặc hồ sơ trùng không tạo thêm 225.000đ.
4. Nhánh T: A hai chiếc 520.000đ, B 300.000đ, không mã; cộng phí 20.000đ thành 840.000đ. Phải đưa bản tiền/phạm vi/hạn mới và nhận sự đồng ý tương ứng, rồi kiểm tra đủ điều kiện ở mốc nhận. Không thu 840.000đ từ sự đồng ý 740.000đ.
5. S đã tạo nghĩa vụ theo bản lịch sử có M80; T là đề nghị chưa nhận sau khi mã hết và giá đổi. Dùng T cho S sẽ thay tiền của giao dịch đã cam kết và hoàn quá phần A từng trả.

</details>

### Bài 3. Thiết kế kết quả cho hai thiết bị, món cuối và tiền đến muộn

Khách K có Q-C phát hành 16:00, hiệu lực [16:00, 16:10), bảo lưu tiền đúng tập M × 2 và N × 1. Hai M giá 180.000đ/chiếc, N giá 240.000đ. Mã giảm 60.000đ trên cả M/N theo tỷ trọng. Phí giao ròng 10.000đ. Không có quyền khác. Q không giữ hàng hoặc lượt mã. Chính sách nhận đủ và yêu cầu đúng phiên bản khách đồng ý.

Thiết bị thứ nhất gửi I-C lúc 16:09, nơi nhận đơn chấp nhận lúc 16:09:05, giữ M:2/N:1 và cho chờ thu 15 phút. Phản hồi bị mất. Lúc 16:11, thiết bị thứ hai có một báo giá mới Q-D không còn mã; khách chưa đồng ý Q-D. Xét hai nhánh sau:

- Nhánh H: tiền O-C thành công 16:15, giao đủ; khách sau đó được nhận trả một M, không hoàn phí giao, bảo lưu tiền món giữ.
- Nhánh L độc lập: chưa có tiền trước hết hạn chờ thu, đã đối chiếu chắc chắn và giải phóng; N được cam kết cho khách khác. Đến 16:25 nhận xác nhận khoản thu đủ của O-C. Chính sách không tiếp tục khi thiếu N và chưa có thỏa thuận thay thế.

1. Tính sổ tiền của O-C, tổng cần thu và hạn chờ thu.
2. Tại 16:11, gửi lại I-C cùng nội dung Q-C phải trả gì? Gửi cùng I-C nhưng đổi thành Q-D khác nội dung phải trả gì?
3. Trong nhánh H, tác vụ cũ đến hạn có được giải phóng M/N không? Một M được hoàn bao nhiêu và ròng còn lại là bao nhiêu?
4. Trong nhánh L, cần ghi nhận khoản thu, hàng và nghĩa vụ hoàn thế nào? Khi xác nhận thu lặp hoặc hoàn đang chờ thì điều gì không được nhân?
5. Viết bốn tiêu chí Given–When–Then phân biệt gửi lại sau Q hết hạn, xung đột nội dung, thu đủ trước hạn và thu sau giải phóng. Nêu bằng chứng cần giữ cho mỗi tiêu chí.
6. Vì sao không cộng quyền hoàn một M của H vào nghĩa vụ hoàn của L?

<details>
<summary>Gợi ý tự đối chiếu bài 3</summary>

1. Hàng 600.000đ. Hai M nhận 36.000đ giảm, mỗi M giảm 18.000đ và trả 162.000đ. N giảm 24.000đ, trả 216.000đ. Hàng ròng 540.000đ, cộng phí 10.000đ cần thu 550.000đ. Hạn chờ thu kết thúc trước 16:24:05.
2. Cùng I-C và nội dung phải trả cùng O-C cùng bản chốt, dù Q-C hết hiệu lực lúc 16:10. Đổi nội dung sang Q-D dưới cùng I là xung đột; không tạo O mới hoặc thay giá O-C. Muốn đề nghị mới phải giải quyết ý định cũ và có sự đồng ý đúng bản.
3. Đã thu đủ trước hạn nên lượng chuyển sang thực hiện không bị tác vụ chờ thu cũ giải phóng. Hoàn một M đúng 162.000đ một lần; ròng 388.000đ = M còn 162.000 + N 216.000 + phí 10.000. Nhận hàng trả vẫn cần kiểm tra trước tăng lượng bán được.
4. Ghi một khoản thực thu 550.000đ và một nghĩa vụ hoàn toàn bộ 550.000đ. Không lấy lại N đã thuộc người khác, không phục hồi giữ theo giá cũ và không tuyên bố hoàn thành công khi mới gửi lệnh. Thông báo trùng không nhân khoản thu; khoản chờ chiếm nghĩa vụ để không tạo thêm hoàn.
5. Có thể viết: (a) Given I-C đã nhận 16:09:05, When gửi cùng nội dung 16:11, Then trả O-C một lần; bằng chứng là I, nội dung, mốc quyết định, O. (b) Given I-C đã có nội dung Q-C, When nhận Q-D cùng khóa, Then báo xung đột; giữ cả tham chiếu nội dung để đối chiếu. (c) Given tiền thành công 16:15 và lượng chuyển thực hiện, When tác vụ 16:24:05 chạy, Then không giải phóng; bằng chứng là mốc thu, chuyển nghĩa vụ và lượng theo nguồn. (d) Given hết giữ đã được giải quyết, N thuộc giao dịch khác, When thực thu 16:25, Then ghi nghĩa vụ hoàn 550.000đ một lần và không nhận lại N; bằng chứng là kết quả hết giữ, khoản thu, nghĩa vụ hoàn và trạng thái hiện tại.
6. H có giao đủ rồi trả một đơn vị, L không thực hiện vì mất nguồn sau hết giữ. Hai lịch sử loại trừ nhau; cộng 162.000đ của H vào 550.000đ của L sẽ vượt khoản thực nhận và tạo hoàn không có hàng trả tương ứng.

</details>

### Bài 4. Đặc tả tổng hợp có làm tròn, hai hồ sơ trả và nhánh thu muộn

Q-E phát hành 20:55 UTC+7, tuổi tối đa 10 phút. Mã M60 giảm 60.000đ trên toàn bộ U × 2 giá 200.001đ/chiếc và V × 1 giá 199.998đ; chia theo tỷ trọng tiền trước giảm của từng đơn vị, lấy phần nguyên xuống rồi cấp đồng dư cho phần lẻ lớn nhất, hòa phần lẻ thì theo mã đơn vị cố định. M60 hết lúc 21:02 và chưa được giữ qua hạn; phí ròng 20.000đ được bảo lưu đến 21:07. Không có hạng, quà, thuế hoặc phí khác. Nền giá được bảo lưu trong đúng Q-E còn hiệu lực; Q không giữ hàng/lượt mã. Mốc quyết định nhận có thẩm quyền và quy ước nửa kín giữ như bài học.

O-E được nhận lúc 21:01:59, đủ U-1/U-2/V-1 và lượt mã, chờ thu 12 phút. Xét hai nhánh độc lập:

- **Nhánh P:** thu đủ lúc 21:10 rồi giao đủ. Chính sách nhận trả từng đơn vị theo tiền đã chốt, giữ giá món còn lại, không hoàn phí giao hay thu phí khác. Hồ sơ R-U cho U-1 có quyền hoàn đang chờ; sau đó R-V cho V-1 cũng có quyền đang chờ. Xác nhận hoàn R-V thành công đến trước R-U, rồi cả hai thông báo thành công bị gửi lặp. Chưa có khoản hoàn nào trước hai hồ sơ này.
- **Nhánh L:** không thu trước hạn, đã đối chiếu chắc chắn và giải phóng an toàn; V được nhận cho khách khác. Thực nhận đủ lúc 21:15; chính sách không tiếp tục khi thiếu V, không có đồng ý thay thế và không giao hàng.

1. Tính khoảng hiệu lực Q-E, mốc kết thúc bằng UTC, phần giảm và tiền ròng từng đơn vị, tổng cần thu.
2. Tính hạn chờ thu O-E. So kết quả nhận tại 21:01:59 với đúng 21:02:00; giải thích vì sao tải lại lúc 21:01 không gia hạn.
3. Với nhánh P, lập bảng ba thời điểm: cả hai hồ sơ đang chờ, R-V đã thành công/R-U còn chờ, cả hai thành công. Nêu tổng quyền đang chờ, tổng đã hoàn và tiền ròng thực thu trừ hoàn thành công; kiểm tra khớp món giữ và phí khi kết thúc.
4. Thiết kế kết quả cho ba sự kiện lặp: gửi lại ý định nhận cùng nội dung sau 21:02, gửi lại R-U khi đang chờ, nhận lặp thành công R-V. Với mỗi sự kiện, nêu khóa/tham chiếu và bất biến cần đối chiếu.
5. Với nhánh L, nêu khoản thu, nghĩa vụ hoàn, quyền với V và số tiền không được cộng thêm từ P. Giải thích vì sao chưa có xác nhận hoàn thành công không được báo khách là đã hoàn.
6. Viết ba tiêu chí Given–When–Then riêng cho: biên Q-E, hai quyền trả đang chờ và thông báo hoàn trùng. Chỉ rõ bằng chứng cần có, không chỉ kiểm tra tổng hiển thị.

<details>
<summary>Gợi ý tự đối chiếu bài 4</summary>

1. Hạn danh nghĩa 21:05 nhưng M60 ràng buộc 21:02, nên Q-E là [20:55, 21:02) UTC+7, hết tại 14:02 UTC. Nền hàng 600.000đ. Phần giảm lý tưởng U-1/U-2 là 20.000,1đ mỗi chiếc và V-1 là 19.999,8đ; lấy nguyên được 59.999đ, một đồng dư vào V-1. Mỗi đơn vị giảm 20.000đ; U-1/U-2 ròng 180.001đ/chiếc, V-1 ròng 179.998đ, tổng hàng 540.000đ; cộng phí 20.000đ thành 560.000đ. Tổng phần phân bổ đúng 60.000đ.
2. Nhận lúc 21:01:59 còn hợp lệ nếu đủ điều kiện, hạn chờ thu kết thúc trước 21:13:59. Đúng 21:02:00 không nhận theo Q-E vì mốc kết thúc bị loại; phải đánh giá bản mới, không tự thu theo đồng ý cũ. Tải lại không tạo bản có kiểm tra và không giữ mã qua hạn, nên không dời hạn.
3. Hai quyền thuộc hai đơn vị khác nhau nên có thể cùng chiếm quyền, không phải hai yêu cầu trùng một món. Bảng đối chiếu như sau; tiền đang chờ hoàn chưa bị trừ khỏi thực thu ròng, nhưng phải được tính là nghĩa vụ đang chiếm quyền.

   | Thời điểm P | Đang chờ hoàn | Đã hoàn thành công | Thực thu ròng sau hoàn thành công |
   |---|---:|---:|---:|
   | R-U và R-V cùng chờ | 359.999 | 0 | 560.000 |
   | R-V thành công, R-U chờ | 180.001 | 179.998 | 380.002 |
   | Cả hai thành công | 0 | 359.999 | 200.001 |

   Kết thúc ròng 200.001đ = U-2 còn lại 180.001đ + phí 20.000đ. Tổng quyền chờ cộng quyền đã hoàn là 359.999đ trong cả ba thời điểm; không được còn đồng thời một khoản chờ sau khi chính khoản ấy thành công. Hàng trả vẫn phải qua kiểm tra trước khi đưa về lượng bán được.
4. (a) Ý định nhận đã có O-E: dùng tham chiếu ý định và nội dung được đồng ý, trả lại O-E/bản chốt/hạn cũ dù Q hết; bất biến một ý định chỉ một đơn và một lần giữ/lượt. (b) R-U đang chờ: dùng O-E, U-1 và quyền/hồ sơ gốc để trả lại nghĩa vụ 180.001đ, không thêm một quyền cho U-1. (c) R-V thành công lặp: đối chiếu giao dịch hoàn gốc và trạng thái quyền V-1, giữ tổng đã hoàn cho V-1 ở 179.998đ. Không chỉ dựa mã thông báo mới do nơi gửi thay đổi để tạo một giao dịch tiền mới.
5. Một khoản thu thực 560.000đ và một nghĩa vụ hoàn toàn bộ 560.000đ; không chiếm lại V của khách khác. Không cộng 359.999đ của P vì L không giao rồi trả U/V. Khoản hoàn đang chờ là nghĩa vụ, chưa phải tiền đã hoàn thành công; phải mô tả đúng trạng thái, đối soát kết quả trước khi ghi nhận hoàn tất và tránh gửi lệnh trùng khi chưa rõ.
6. Có thể đặc tả: (a) Given chưa có kết quả nhận và Q-E kết thúc 21:02, When mốc quyết định đúng 21:02:00, Then không nhận bản cũ; bằng chứng là bản Q, nội dung đồng ý và mốc quyết định, không phải giờ bấm. (b) Given đã thu 560.000đ, không hoàn trước đó, R-U/R-V cho hai đơn vị riêng đủ điều kiện, When cùng ở trạng thái chờ, Then chờ 359.999đ, đã hoàn 0 và không còn quyền trống trên hai đơn vị đó; bằng chứng là sổ phân bổ và liên kết từng quyền. (c) Given R-V đã hoàn 179.998đ, When nhận lại thông báo cùng giao dịch hoàn, Then giữ nguyên trạng thái thành công và tổng tiền, không tạo lệnh mới; bằng chứng là mã hoàn gốc, lịch sử trạng thái và sổ thu/hoàn.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một báo giá còn hạn vẫn có thể không được nhận đủ, ngay cả khi không đổi giá?
2. Mốc nào nên phân xử khi giờ bấm, giờ quyết định nhận và giờ hiển thị phản hồi nằm ở hai phía của hạn? Cần lưu gì để kiểm tra?
3. Hai bản có cùng tổng cần trả nhưng phân bổ mã xuống từng món khác nhau có được mặc nhiên coi là cùng nội dung không?
4. Vì sao “chưa biết kết quả nhận đơn” không được tự chuyển thành “chưa có đơn”, dù khách sẵn sàng bấm mua lại?
5. Sau khi đơn được nhận hợp lệ, vì sao không chạy lại đồng hồ báo giá để quyết định giải phóng hàng hoặc tính tiền hoàn?
6. Có thể thấy tiền ròng thực thu chưa giảm trong lúc một khoản hoàn đang chờ. Điều đó có nghĩa khách vẫn còn nguyên quyền để xin hoàn thêm không?

<details>
<summary>Đáp án câu hỏi tự kiểm tra</summary>

1. Hiệu lực chỉ cam kết các thành phần được ghi rõ. Nếu chưa giữ món cuối, quà hoặc lượt mã thì chúng có thể đã thuộc giao dịch khác; các điều kiện ngừng bán/khả năng phục vụ cũng có thể chặn nhận. Phải kiểm tra phạm vi bảo lưu và đủ nguồn tại mốc nhận, không chỉ kiểm tra đếm ngược.
2. Dùng mốc quyết định nhận có thẩm quyền đã được quy định, trên cùng cơ sở thời gian và quy ước khoảng. Lưu thời điểm, múi giờ/biểu diễn chuẩn, bản Q, sự đồng ý và kết quả nhận; giờ bấm hoặc độ trễ phản hồi không tự tạo ngoại lệ cho hạn.
3. Không. Khác phân bổ có thể đổi quyền hoàn khi chỉ trả một món, dù tổng lúc mua bằng nhau. Phải so nội dung có ý nghĩa, giữ phiên bản và xin đồng ý theo quy tắc thay đổi, thay vì chỉ so một con số tổng.
4. Có thể đã nhận đơn và giữ nguồn nhưng phản hồi thất lạc. Tạo ý định mới ngay sẽ nhân đơn/giữ/thu; cần đối chiếu ý định cũ và trạng thái nguồn liên quan, chỉ hành động tiếp theo kết quả xác định, không suy diễn từ việc màn hình chưa hiện đơn.
5. Báo giá giới hạn quyền tạo cam kết mới; đơn hợp lệ đã chuyển sang bản tiền lịch sử và hạn chờ thu/thực hiện riêng. Giải phóng phải xét nghĩa vụ hiện tại; hoàn phải xét phần tiền đơn vị từng trả và quyền đã/đang dùng, không xét giá mới hoặc hạn Q cũ.
6. Không. Tiền ròng chỉ trừ phần đã hoàn thành công; quyền đang chờ vẫn chiếm nghĩa vụ tương ứng. Cần theo dõi cả đã hoàn và đang chờ theo đơn vị/nguồn thu để không cấp thêm quyền trùng; nếu trạng thái chưa rõ phải đối soát chứ không mặc định thất bại.

</details>

## Checklist nghiệm thu

- [ ] Ghi được tập mua, phiên bản Q/giỏ, phương án giao và nội dung khách đã đồng ý, không chỉ tổng tiền.
- [ ] Tách rõ hiệu lực báo giá, hạn giữ nguồn và hạn chờ thu; mỗi quyết định dùng đúng đồng hồ.
- [ ] Liệt kê thành phần được bảo lưu và thành phần phải kiểm tra lại; hạn đầy đủ không vượt hạn ràng buộc không được bảo lưu.
- [ ] Chỉ rõ mốc quyết định có thẩm quyền, múi giờ và quy ước biên; có ca ngay trước hạn và đúng hạn.
- [ ] Không tự gia hạn khi tải lại; bản thay thế lưu căn cứ tính lại, liên hệ bản cũ và sự đồng ý cần thiết.
- [ ] Sổ giá/giảm/phí theo đơn vị cộng khớp tổng và phần dư; so cả phân bổ, quà và quyền, không chỉ tổng trả.
- [ ] Nhận đủ đòi hỏi đủ hàng/quà/lượt mã cùng nội dung; ca nguồn cuối không tạo hai cam kết cho cùng lượng.
- [ ] Yêu cầu lặp cùng ý định/nội dung trả lại cùng kết quả; nội dung khác trả xung đột và kết quả chưa rõ được đối soát trước hành động tiếp.
- [ ] Khi giữ một phần thất bại, có kết quả giải quyết từng nguồn và không báo nhận đủ hoặc giải phóng thành công khi chưa xác định.
- [ ] Đơn đã thu đúng hạn chuyển sang thực hiện; tác vụ chờ thu cũ không giải phóng nghĩa vụ đang phục vụ đơn.
- [ ] Quyền hoàn dựa bản chốt và đơn vị đã trả, xét cả khoản chờ/thành công; thông báo lặp không tăng tổng thu hoặc hoàn.
- [ ] Ca thu muộn sau giải phóng tách khỏi ca giao rồi trả; có khoản thực thu, nghĩa vụ hoàn, trạng thái xác nhận và quy tắc không lấy nguồn của giao dịch khác.

## Ghi nhớ

Kết luận: thời hạn báo giá chỉ có ý nghĩa khi gắn với đúng phạm vi bảo lưu, mốc chấp nhận và điều kiện phải đánh giá lại. Trước nhận đơn, bảo vệ lựa chọn của khách bằng bản nhất quán và chấp thuận đúng nội dung; sau nhận đơn, bảo vệ giao dịch bằng bản tiền theo đơn vị, đồng hồ của đơn và lịch sử giữ, thu, hoàn không bị nhân bởi yêu cầu lặp.

## Tài liệu tham khảo

Ba nguồn dưới đây là tài liệu chính thức của một nền tảng để đối chiếu cách tách khái niệm và hành vi. Không suy từ chính sách của sản phẩm đó thành quy tắc bắt buộc của ca Q71; tuổi báo giá, giữ nguồn và tiền hoàn trong bài phải do nghiệp vụ cửa hàng xác lập.

1. [commercetools — Quotes](https://docs.commercetools.com/api/projects/quotes): Tra cứu định danh, phiên bản và trường `validTo` của báo giá; đối chiếu việc báo giá đã hết hạn không dùng để tạo đơn mới trong mô hình này.
2. [commercetools — Carts and Orders overview](https://docs.commercetools.com/api/carts-orders-overview): Tra cứu ranh giới giỏ/đơn/thanh toán và phần Frozen Carts để phân tích phạm vi giữ giá, ưu đãi, phí cùng các điều kiện vẫn có thể làm tạo đơn thất bại.
3. [commercetools — Carts](https://docs.commercetools.com/api/projects/carts): Tra cứu sự khác nhau giữa đọc giỏ, Recalculate, Freeze Cart và Unfreeze Cart để đặt câu hỏi rõ ràng về lúc đọc lại giá hoặc thay bản trong bước chốt đơn.
