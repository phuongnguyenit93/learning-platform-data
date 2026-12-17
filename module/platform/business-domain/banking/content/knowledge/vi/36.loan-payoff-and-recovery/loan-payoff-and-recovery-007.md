# Thu hồi nợ theo thỏa thuận và theo phương án được phê duyệt

Thu hồi nợ là quá trình ngân hàng xử lý nghĩa vụ chưa được khách hàng thanh toán đầy đủ, dựa trên hồ sơ khoản vay, tình trạng tài chính, khả năng trả nợ, tài sản bảo đảm, bên bảo lãnh và các quyền đã được xác lập trong hợp đồng. Một phương án thu hồi có thể là khách hàng tự nguyện trả theo lịch mới, thanh toán một khoản để được miễn phần nghĩa vụ còn lại theo điều kiện, cơ cấu thời hạn trả nợ, xử lý tài sản bảo đảm, yêu cầu bên bảo lãnh thực hiện nghĩa vụ hoặc chuyển hồ sơ sang quy trình pháp lý.

Bài học này thuộc module **BUSINESS_DOMAIN_BANKING**, chương **Tất toán và thu hồi**. Nội dung tập trung vào việc chuyển hồ sơ khoản vay thành phương án thu hồi có căn cứ, phê duyệt đúng thẩm quyền, ghi nhận thỏa thuận, theo dõi cam kết, phân bổ tiền thu hồi và cập nhật dư nợ. Mỗi quyết định phải chỉ rõ phần gốc, lãi, phí, chi phí xử lý và nghĩa vụ được miễn/giảm; điều kiện nào làm phát sinh hiệu lực; ngày giá trị nào được dùng; và điều gì xảy ra khi khách hàng vi phạm thỏa thuận.

Phân biệt phương án thu hồi được phê duyệt với việc khoản vay đã được thanh toán hoặc tất toán. Phê duyệt kế hoạch không làm giảm dư nợ. Chỉ tiền thực nhận và được phân bổ hợp lệ, hoặc quyết định miễn/giảm có hiệu lực theo đúng thẩm quyền và điều kiện, mới làm thay đổi nghĩa vụ phải thu. Khi khách hàng chuyển tiền trả nợ, cần phân biệt một lệnh chuyển tiền bị gửi lại với hai lệnh hợp lệ độc lập cùng ghi Nợ tài khoản nguồn. Trong tải cao, ngân hàng phải giữ đúng số dư, không thu trùng, không bỏ sót tiền, và đối soát được lệnh chưa rõ kết quả trước khi gửi lại hoặc phân bổ.

## 1. Thu hồi nợ và mục tiêu xử lý khoản vay

Thu hồi nợ không chỉ là nhắc khách hàng thanh toán. Đây là việc lựa chọn và thực hiện phương án phù hợp để thu được nghĩa vụ theo hợp đồng, giảm tổn thất, bảo vệ quyền lợi hợp pháp của ngân hàng và khách hàng, đồng thời tuân thủ chính sách nội bộ và quy định áp dụng.

Mục tiêu nghiệp vụ thường gồm:

- Thu được gốc, lãi, phí và chi phí hợp lệ theo hợp đồng hoặc thỏa thuận mới.
- Đánh giá khả năng khách hàng phục hồi dòng tiền và thực hiện lịch trả nợ.
- Chọn giải pháp tự nguyện, cơ cấu, thanh lý tài sản bảo đảm, yêu cầu bảo lãnh hoặc xử lý pháp lý phù hợp.
- Kiểm soát việc miễn/giảm nghĩa vụ, tránh vượt thẩm quyền.
- Theo dõi cam kết, mốc thanh toán, vi phạm và quyền xử lý tiếp theo.
- Ghi nhận đầy đủ tiền thu, phân bổ, bút toán, số dư còn lại và kết quả thu hồi.

### Thu hồi nợ khác với tất toán

| Khái niệm | Ý nghĩa | Tác động đến dư nợ |
|---|---|---|
| Phương án thu hồi được lập | Đề xuất cách xử lý khoản vay | Chưa làm thay đổi dư nợ |
| Phương án được phê duyệt | Người có thẩm quyền chấp thuận điều kiện xử lý | Chưa giảm dư nợ nếu chưa có tiền hoặc quyết định miễn/giảm có hiệu lực |
| Thỏa thuận thu hồi được ký | Khách hàng và ngân hàng ghi nhận nghĩa vụ/cam kết mới | Thay đổi lịch và điều kiện theo thỏa thuận; không tự xóa gốc |
| Khoản tiền được nhận | Ngân hàng đã nhận tiền có hiệu lực | Giảm các nghĩa vụ theo thứ tự phân bổ |
| Miễn/giảm có hiệu lực | Điều kiện miễn/giảm đã đạt và quyết định có hiệu lực | Giảm đúng khoản phải thu được duyệt |
| Tất toán khoản vay | Tất cả nghĩa vụ thuộc phạm vi tất toán đã được thanh toán hoặc xử lý hợp lệ | Dư nợ và nghĩa vụ liên quan về 0 theo xác nhận tất toán |
| Xóa nợ kế toán | Ghi giảm khoản mục theo chính sách kế toán/quy định | Không mặc nhiên chấm dứt nghĩa vụ pháp lý của khách hàng |

Không chuyển trạng thái khoản vay sang “đã tất toán” chỉ vì khách hàng ký cam kết hoặc phương án thu hồi được duyệt.

## 2. Hồ sơ cần có trước khi lập phương án thu hồi

Phương án thu hồi phải dựa trên số liệu khoản vay và bằng chứng có thể đối chiếu. Hồ sơ tối thiểu thường gồm:

| Nhóm hồ sơ | Nội dung cần kiểm tra | Vì sao quan trọng |
|---|---|---|
| Hợp đồng tín dụng | Số tiền vay, mục đích, lãi suất, kỳ hạn, điều khoản vi phạm, quyền thu hồi nợ | Xác định nghĩa vụ gốc và quyền của ngân hàng |
| Phụ lục/sửa đổi | Lịch trả nợ mới, điều chỉnh lãi suất, gia hạn, bảo đảm bổ sung | Xác định điều khoản hiện hành |
| Lịch sử giải ngân | Ngày giá trị, số tiền từng đợt, tài khoản/người thụ hưởng | Đối chiếu gốc đã phát sinh |
| Lịch sử thu nợ | Tiền đã nhận, ngày giá trị, phân bổ gốc/lãi/phí, hoàn tác | Xác định số dư đúng |
| Bảng tính lãi | Lãi trong hạn, quá hạn, lãi chậm trả, cơ sở ngày | Xác định khoản phải thu đến ngày chốt |
| Phí và chi phí | Phí hợp đồng, phí pháp lý, chi phí xử lý tài sản có căn cứ | Tránh cộng khoản không hợp lệ |
| Hồ sơ khách hàng | Thu nhập, dòng tiền, tình trạng kinh doanh, tài sản và nghĩa vụ khác | Đánh giá khả năng trả nợ |
| Tài sản bảo đảm | Quyền sở hữu, định giá, tình trạng pháp lý, đăng ký bảo đảm, bảo hiểm | Xác định khả năng thu hồi từ tài sản |
| Bên bảo lãnh/đồng nghĩa vụ | Phạm vi cam kết, thời hạn, điều kiện yêu cầu thực hiện | Xác định nguồn thu hồi khác |
| Hồ sơ xử lý nợ | Thông báo, biên bản làm việc, cam kết, khiếu nại, tranh chấp | Chứng minh quá trình và căn cứ quyết định |
| Thẩm quyền | Cấp phê duyệt, hạn mức miễn giảm, ngoại lệ được phép | Ngăn quyết định vượt quyền |

### Chốt số dư tại ngày lập phương án

Phải có một ngày chốt số liệu rõ ràng. Ví dụ, tại ngày 30/06:

| Thành phần nghĩa vụ | Số dư minh họa |
|---|---:|
| Gốc còn lại | 500.000.000 VND |
| Lãi trong hạn đã phát sinh | 18.000.000 VND |
| Lãi quá hạn | 12.000.000 VND |
| Phí phải thu | 3.000.000 VND |
| Chi phí pháp lý được ghi nhận | 2.000.000 VND |
| **Tổng nghĩa vụ tại ngày chốt** | **535.000.000 VND** |

Con số 535 triệu là cơ sở đàm phán minh họa, không phải số dư bất biến. Nếu khách hàng trả tiền, lãi tiếp tục phát sinh, có khoản hoàn tác hoặc có chi phí mới được duyệt, ngân hàng phải cập nhật bảng số dư theo ngày giá trị trước khi ký hoặc thực hiện thỏa thuận.

Không lấy số dư từ một màn hình tổng hợp mà không kiểm tra sổ chi tiết gốc, lãi, phí và các giao dịch đang chờ.

## 3. Phân loại tình trạng nợ và lựa chọn hướng thu hồi

Phương án cần phù hợp nguyên nhân chậm trả, mức độ quá hạn, khả năng phục hồi dòng tiền và giá trị thu hồi dự kiến.

| Tình trạng | Dấu hiệu | Hướng xử lý có thể xem xét |
|---|---|---|
| Sắp đến hạn | Khách hàng báo khó khăn nhưng chưa quá hạn | Nhắc lịch, xác nhận nguồn tiền và kế hoạch thanh toán |
| Quá hạn ngắn | Trễ hạn do thiếu hụt tạm thời | Cam kết trả, thu tự động khi có tiền, theo dõi sát |
| Quá hạn kéo dài | Nhiều kỳ chưa trả, dòng tiền suy giảm | Đánh giá lại khả năng trả nợ, cơ cấu nếu đủ điều kiện, tăng cường biện pháp thu hồi |
| Có dấu hiệu mất khả năng trả | Ngừng hoạt động, mất nguồn thu, tài sản suy giảm | Phương án thu hồi toàn diện, bảo lãnh, tài sản bảo đảm, pháp lý |
| Có tranh chấp | Tranh chấp số dư, chất lượng tài sản, nghĩa vụ bảo lãnh | Đối chiếu hồ sơ, tạm xử lý phần tranh chấp theo quy trình, bảo toàn chứng cứ |
| Có tài sản bảo đảm có thể xử lý | Tài sản đủ căn cứ pháp lý và có giá trị thu hồi | Thỏa thuận tự nguyện xử lý hoặc phương án xử lý được phê duyệt |
| Có bên bảo lãnh | Cam kết bảo lãnh còn hiệu lực và đủ điều kiện yêu cầu | Gửi yêu cầu thực hiện bảo lãnh theo hồ sơ |
| Khách hàng có khả năng trả một phần | Có nguồn tiền cụ thể nhưng không đủ tất toán | Lịch trả từng đợt, thỏa thuận thanh toán một phần hoặc bán tài sản tự nguyện |

Không áp dụng cùng một phương án cho mọi khoản nợ quá hạn. Khách hàng có dòng tiền phục hồi có thể phù hợp với lịch trả mới; khách hàng mất khả năng thanh toán có thể cần xử lý tài sản hoặc thực hiện quyền theo hợp đồng.

## 4. Các phương án thu hồi thường gặp

### 4.1. Cam kết trả nợ tự nguyện

Khách hàng xác nhận số tiền và ngày sẽ trả. Cam kết cần ghi:

- Khoản vay và nghĩa vụ được cam kết.
- Số tiền từng lần, ngày đến hạn và tài khoản/nguồn thanh toán dự kiến.
- Thành phần nghĩa vụ được ưu tiên thanh toán theo hợp đồng.
- Bằng chứng nguồn tiền nếu chính sách yêu cầu.
- Hậu quả khi không thực hiện cam kết.

Cam kết trả nợ không làm giảm dư nợ. Khi tiền đến và có ngày giá trị, hệ thống mới phân bổ tiền và cập nhật số dư.

### 4.2. Thỏa thuận trả nợ nhiều đợt

Ngân hàng có thể chấp thuận khách hàng trả theo từng đợt trong một khoảng thời gian. Thỏa thuận phải quy định ngày, số tiền, cách phân bổ, điều kiện duy trì ưu đãi và cách xử lý vi phạm.

Ví dụ khách hàng cam kết trả 90 triệu trong ba tháng:

| Đợt | Ngày dự kiến | Số tiền |
|---|---|---:|
| 1 | 15/07 | 30.000.000 VND |
| 2 | 15/08 | 30.000.000 VND |
| 3 | 15/09 | 30.000.000 VND |
| **Tổng** |  | **90.000.000 VND** |

Mỗi khoản thực nhận được ghi nhận độc lập. Nếu đợt 1 chỉ trả 20 triệu, hệ thống ghi nhận 20 triệu; phần thiếu 10 triệu vẫn là nghĩa vụ chưa được thanh toán và được xử lý theo điều khoản.

### 4.3. Cơ cấu lại thời hạn trả nợ

Cơ cấu có thể bao gồm điều chỉnh kỳ hạn, gia hạn thời hạn trả nợ hoặc thay đổi lịch thanh toán theo chính sách và quy định áp dụng. Cần phân biệt:

- **Điều chỉnh kỳ hạn trả nợ:** thay đổi một hoặc nhiều kỳ trả nợ.
- **Gia hạn:** kéo dài thời hạn trả nợ cuối cùng.
- **Ân hạn gốc:** tạm hoãn trả gốc; lãi có thể vẫn phát sinh.
- **Điều chỉnh lịch trả:** thay đổi ngày thu hoặc tần suất trả.
- **Điều chỉnh lãi suất:** chỉ áp dụng nếu có căn cứ và phê duyệt tương ứng.

Cơ cấu không tự động giảm gốc. Phải lưu lịch cũ, lịch mới, ngày hiệu lực, lãi suất, phương pháp tính lãi, kỳ đầu/kỳ cuối và điều kiện vi phạm.

### 4.4. Thỏa thuận thanh toán một khoản để xử lý nghĩa vụ còn lại

Ngân hàng có thể xem xét thỏa thuận khách hàng trả một khoản tiền theo điều kiện, sau đó miễn/giảm một phần lãi hoặc phí trong phạm vi được duyệt. Đây là quyết định có điều kiện, không phải giảm nợ ngay khi phê duyệt.

Phương án cần nêu rõ:

- Tổng nghĩa vụ tại ngày chốt và cách cập nhật đến ngày thanh toán.
- Số tiền khách hàng phải trả và ngày cuối cùng.
- Thành phần tiền được phân bổ.
- Khoản nào được miễn/giảm, mức tối đa và thời điểm có hiệu lực.
- Điều kiện bắt buộc: thanh toán đủ, đúng hạn, hoàn tất chứng từ hoặc nghĩa vụ khác.
- Hậu quả nếu trả thiếu, trả muộn hoặc vi phạm điều kiện.

Nếu khách hàng không hoàn tất điều kiện, khoản miễn/giảm có điều kiện chưa có hiệu lực; phần nghĩa vụ còn phải thu được tính theo hợp đồng và quyết định đã duyệt.

### 4.5. Thu hồi từ tài sản bảo đảm

Có thể xử lý tài sản theo thỏa thuận tự nguyện hoặc theo phương án và trình tự pháp lý được phép. Trước khi ghi nhận nguồn thu từ tài sản, phải xác minh:

- Tài sản có thuộc phạm vi bảo đảm cho khoản vay không.
- Chủ sở hữu và quyền định đoạt.
- Tình trạng đăng ký, tranh chấp, kê biên hoặc quyền ưu tiên khác.
- Giá trị định giá và phương thức bán/xử lý được duyệt.
- Chi phí bảo quản, định giá, đấu giá, pháp lý và thuế/phí liên quan.
- Số tiền thực tế thu được, ngày nhận và tài khoản nhận.
- Thứ tự phân bổ tiền thu theo hợp đồng và quy định.

Giá trị định giá hoặc giá bán dự kiến không phải tiền thu hồi. Chỉ ghi giảm nghĩa vụ khi tiền bán tài sản đã được nhận và phân bổ, hoặc khi có căn cứ pháp lý/kế toán khác được phê duyệt.

### 4.6. Yêu cầu bên bảo lãnh hoặc đồng nghĩa vụ thực hiện

Phải kiểm tra phạm vi bảo lãnh, số tiền, thời hạn, điều kiện yêu cầu, sự kiện vi phạm và thủ tục thông báo. Khoản thu từ bên bảo lãnh được ghi nhận vào khoản vay theo nghĩa vụ mà bên đó thực hiện; không ghi nhận hai lần vừa từ khách hàng vừa từ bên bảo lãnh.

Nếu bên bảo lãnh chỉ trả một phần, phần nghĩa vụ còn lại tiếp tục được theo dõi. Quyền truy đòi giữa khách hàng và bên bảo lãnh được xử lý theo hồ sơ riêng, không tự tạo dư nợ mới của khách hàng nếu chưa có căn cứ.

### 4.7. Xử lý pháp lý hoặc chuyển giao khoản nợ

Khi giải pháp tự nguyện không đạt, ngân hàng có thể chuyển hồ sơ sang bộ phận pháp lý, khởi kiện, thi hành án hoặc chuyển nhượng khoản nợ theo điều kiện được phép. Cần phân biệt:

- Chuyển hồ sơ nội bộ: không làm thay đổi chủ nợ hoặc dư nợ.
- Ủy quyền thu hồi: đơn vị được ủy quyền thu hộ; nghĩa vụ vẫn theo hồ sơ gốc.
- Chuyển nhượng khoản nợ: thay đổi chủ thể có quyền đòi nợ theo giao dịch và quy định.
- Xóa nợ kế toán: ghi nhận kế toán; không mặc nhiên miễn nghĩa vụ pháp lý.

Mỗi hình thức cần chứng từ, phê duyệt và cách xử lý tiền thu sau ngày chuyển giao.

## 5. Lập phương án thu hồi và nội dung phải được phê duyệt

Một phương án có thể được trình bày thành bảng điều kiện để người có thẩm quyền hiểu rõ số dư, nguồn tiền, mức miễn giảm và rủi ro.

| Thành phần phương án | Nội dung bắt buộc |
|---|---|
| Nhận diện khoản vay | Mã hợp đồng, khách hàng, đồng tiền, tài sản bảo đảm, bên bảo lãnh |
| Số dư tại ngày chốt | Gốc, lãi trong hạn, lãi quá hạn, phí, chi phí hợp lệ |
| Nguyên nhân khó trả | Dòng tiền, sự kiện kinh doanh/cá nhân, tranh chấp hoặc lý do khác |
| Khả năng trả nợ | Thu nhập/dòng tiền dự kiến, nguồn tiền cụ thể, thời điểm |
| Biện pháp đề xuất | Trả một lần, trả nhiều đợt, cơ cấu, miễn giảm, xử lý tài sản, bảo lãnh, pháp lý |
| Giá trị thu hồi dự kiến | Số tiền, thời điểm, xác suất và chi phí thực hiện |
| Điều kiện tiên quyết | Hồ sơ, phê duyệt, chứng từ, bảo đảm bổ sung, nghĩa vụ kèm theo |
| Quy tắc phân bổ | Gốc/lãi/phí/chi phí và ngày giá trị |
| Miễn/giảm | Thành phần, số tiền, điều kiện và ngày có hiệu lực |
| Kịch bản vi phạm | Trả thiếu, trễ, bỏ cam kết, tài sản không bán được |
| Thẩm quyền | Người đề xuất, người thẩm định, cấp phê duyệt và giới hạn |
| Theo dõi | Chủ hồ sơ, lịch nhắc, bằng chứng thanh toán, đối soát và báo cáo |

### Các kịch bản cần so sánh

Phương án nên cho thấy kết quả nếu khách hàng trả đúng, trả thiếu hoặc không trả:

- Tổng số tiền thu ròng sau chi phí.
- Thời gian dự kiến thu hồi.
- Dư nợ còn lại theo từng thành phần.
- Giá trị tài sản bảo đảm có thể thu được và rủi ro pháp lý.
- Khoản miễn/giảm có điều kiện.
- Quyền và hành động tiếp theo nếu vi phạm.

Không chỉ so sánh tổng tiền danh nghĩa. Phải tính thời gian thu, chi phí, khả năng thực hiện và rủi ro thu hồi.

## 6. Thỏa thuận thu hồi và điều kiện có hiệu lực

Sau phê duyệt, thỏa thuận cần phản ánh chính xác nội dung được duyệt. Không tự thêm mức miễn giảm, lùi ngày giá trị hoặc thay đổi thứ tự phân bổ trong lúc ký.

### Các điều khoản quan trọng

- Số dư gốc/lãi/phí tại ngày chốt và cách tính phát sinh sau ngày đó.
- Lịch thanh toán, số tiền và tài khoản nhận.
- Đồng tiền thanh toán và tỷ giá áp dụng nếu có.
- Thứ tự phân bổ từng khoản thu.
- Điều kiện miễn/giảm và thời điểm có hiệu lực.
- Cơ chế xử lý khoản thanh toán đến muộn hoặc thiếu.
- Nghĩa vụ cung cấp chứng từ, tài sản hoặc thông tin.
- Hệ quả khi vi phạm thỏa thuận.
- Quyền tiếp tục thu hồi hoặc xử lý tài sản theo hợp đồng/pháp luật.
- Cách xác nhận hoàn thành và cấp văn bản tất toán.

### Phê duyệt và ký không đồng nghĩa đã thực hiện

Trạng thái nên được theo dõi tách biệt:

1. Dự thảo phương án.
2. Đang thẩm định.
3. Đã phê duyệt.
4. Chờ ký/hoàn tất điều kiện.
5. Thỏa thuận có hiệu lực.
6. Đang thực hiện.
7. Hoàn thành điều kiện thanh toán.
8. Miễn/giảm đã có hiệu lực.
9. Vi phạm/cần xem xét lại.
10. Đã tất toán hoặc đóng theo kết quả.

Một thỏa thuận được ký nhưng còn điều kiện tiên quyết chưa hoàn tất không nên được coi là đã có hiệu lực nếu điều khoản quy định hiệu lực phụ thuộc các điều kiện đó.

## 7. Phân bổ tiền thu hồi theo thỏa thuận

Mỗi khoản tiền thu được phải được phân bổ vào các thành phần nghĩa vụ theo hợp đồng, thỏa thuận và quy tắc được duyệt. Không mặc định mọi tiền thu hồi đều giảm gốc trước.

### Ví dụ thỏa thuận thanh toán 180 triệu

Tại ngày chốt, khoản vay có:

| Thành phần | Số dư |
|---|---:|
| Gốc | 500.000.000 VND |
| Lãi trong hạn | 18.000.000 VND |
| Lãi quá hạn | 12.000.000 VND |
| Phí | 3.000.000 VND |
| Chi phí pháp lý | 2.000.000 VND |
| **Tổng** | **535.000.000 VND** |

Phương án được duyệt cho phép khách hàng trả 180 triệu theo phân bổ cụ thể:

| Thành phần | Số tiền thu |
|---|---:|
| Gốc | 150.000.000 VND |
| Lãi trong hạn | 18.000.000 VND |
| Lãi quá hạn | 10.000.000 VND |
| Phí | 2.000.000 VND |
| Chi phí pháp lý | 0 VND |
| **Tổng** | **180.000.000 VND** |

Sau khi nhận đủ 180 triệu và phân bổ:

- Gốc còn 350 triệu.
- Lãi trong hạn còn 0.
- Lãi quá hạn còn 2 triệu.
- Phí còn 1 triệu.
- Chi phí pháp lý còn 2 triệu.
- Tổng nghĩa vụ còn lại trước miễn/giảm là 355 triệu.

Nếu quyết định phê duyệt quy định miễn 2 triệu lãi quá hạn còn lại chỉ sau khi khách hàng thực hiện đầy đủ điều kiện, thì sau khi điều kiện được xác nhận:

- Lãi quá hạn giảm từ 2 triệu về 0.
- Tổng nghĩa vụ còn lại là 353 triệu (gốc 350 triệu, phí 1 triệu, chi phí pháp lý 2 triệu).

Nếu khách hàng chỉ trả 100 triệu hoặc trả sau hạn làm mất điều kiện miễn, không được tự áp dụng miễn 2 triệu. Phải xử lý theo điều khoản vi phạm và quyết định được duyệt.

### Cầu nối số dư

| Thành phần | Trước thu | Thu hồi được phân bổ | Sau thu, trước miễn | Sau miễn đủ điều kiện |
|---|---:|---:|---:|---:|
| Gốc | 500.000.000 | 150.000.000 | 350.000.000 | 350.000.000 |
| Lãi trong hạn | 18.000.000 | 18.000.000 | 0 | 0 |
| Lãi quá hạn | 12.000.000 | 10.000.000 | 2.000.000 | 0 |
| Phí | 3.000.000 | 2.000.000 | 1.000.000 | 1.000.000 |
| Chi phí pháp lý | 2.000.000 | 0 | 2.000.000 | 2.000.000 |
| **Tổng** | **535.000.000** | **180.000.000** | **355.000.000** | **353.000.000** |

Các con số giả định không có lãi mới phát sinh trong thời gian thực hiện. Nếu có lãi tiếp tục phát sinh, phải cập nhật theo ngày giá trị và điều khoản.

## 8. Xử lý thanh toán thiếu, thừa hoặc muộn so với thỏa thuận

### Thanh toán thiếu

Nếu đợt cam kết là 30 triệu nhưng khách hàng chỉ trả 20 triệu:

- Ghi nhận đúng 20 triệu tiền đã nhận.
- Phân bổ 20 triệu theo thứ tự được duyệt.
- Còn thiếu 10 triệu của đợt cam kết.
- Chưa kích hoạt miễn/giảm có điều kiện nếu yêu cầu thanh toán đủ.
- Cập nhật trạng thái vi phạm hoặc chờ bổ sung theo điều khoản.

Không ghi nhận 30 triệu chỉ vì lịch thỏa thuận yêu cầu 30 triệu.

### Thanh toán thừa

Nếu khách hàng trả 35 triệu cho đợt 30 triệu, phần 5 triệu dư phải được xử lý theo chỉ thị và quy tắc:

- Phân bổ tiếp vào nghĩa vụ khác nếu thỏa thuận cho phép.
- Ghi nhận tiền chưa phân bổ/tiền thừa chờ xử lý.
- Hoàn lại khách hàng nếu có căn cứ và phê duyệt.

Không tự động coi 5 triệu là khoản miễn/giảm hoặc thu trước cho kỳ sau nếu thỏa thuận không cho phép.

### Thanh toán muộn

Ngày khách hàng tạo lệnh không nhất thiết là ngày ngân hàng nhận tiền. Cần xác định ngày giá trị theo tuyến thanh toán và điều khoản thỏa thuận. Nếu miễn/giảm yêu cầu nhận đủ tiền trước ngày 30/09, phải xác định ngày được coi là thanh toán có hiệu lực. Không tự cho miễn giảm chỉ dựa trên ảnh chụp lệnh chuyển.

### Hủy hoặc sửa thỏa thuận

Thay đổi ngày, số tiền, thứ tự phân bổ hoặc điều kiện miễn/giảm phải được phê duyệt theo thẩm quyền trước khi áp dụng. Lưu phiên bản thỏa thuận, người duyệt, ngày hiệu lực và các khoản thanh toán đã thực hiện theo phiên bản cũ.

## 9. Cơ cấu lại lịch trả nợ và tác động đến dư nợ

Khi khách hàng có khả năng trả nợ nhưng cần thêm thời gian, ngân hàng có thể cơ cấu theo chính sách và quy định. Cần thể hiện lịch cũ và lịch mới.

### Ví dụ

Khách hàng còn gốc 240 triệu, lãi suất theo hợp đồng 12%/năm. Lịch cũ yêu cầu trả 80 triệu gốc mỗi tháng trong ba tháng. Sau thẩm định, ngân hàng chấp thuận trả 40 triệu gốc mỗi tháng trong sáu tháng:

| Kỳ | Lịch cũ | Lịch mới |
|---|---:|---:|
| 1 | 80.000.000 | 40.000.000 |
| 2 | 80.000.000 | 40.000.000 |
| 3 | 80.000.000 | 40.000.000 |
| 4 | 0 | 40.000.000 |
| 5 | 0 | 40.000.000 |
| 6 | 0 | 40.000.000 |
| **Tổng gốc** | **240.000.000** | **240.000.000** |

Việc cơ cấu thay đổi thời hạn và số tiền từng kỳ, không tự làm giảm gốc 240 triệu. Lãi tiếp tục được tính theo dư nợ thực tế, lãi suất và ngày giá trị trong thỏa thuận mới.

### Các điểm phải cập nhật

- Lịch đến hạn mới và mã phiên bản lịch.
- Ngày hiệu lực cơ cấu.
- Lãi suất, biên độ, kỳ điều chỉnh và cách tính ngày.
- Kỳ trả lãi/gốc đầu tiên và kỳ cuối.
- Trạng thái quá hạn trước/sau cơ cấu theo quy định.
- Các khoản lãi/phí đã phát sinh trước ngày cơ cấu.
- Tài sản bảo đảm/bảo lãnh có cần bổ sung hoặc gia hạn không.
- Hệ thống thu tự động, nhắc nợ và báo cáo phải dùng lịch hiệu lực mới.

Không xóa lịch cũ; cần giữ lịch sử để đối chiếu các kỳ đã đến hạn và các quyết định cơ cấu.

## 10. Miễn, giảm lãi và phí trong phương án thu hồi

Miễn/giảm là quyết định làm giảm khoản phải thu, do đó phải tách khỏi khoản tiền thực nhận.

### Phân biệt các loại quyết định

| Loại | Tác động |
|---|---|
| Giảm lãi suất cho thời gian tương lai | Thay đổi lãi phát sinh từ ngày hiệu lực; không tự xóa lãi đã phát sinh |
| Miễn lãi đã phát sinh | Giảm khoản lãi phải thu theo quyết định |
| Giảm lãi quá hạn | Giảm một phần nghĩa vụ lãi quá hạn nếu được duyệt |
| Miễn phí | Giảm khoản phí phải thu; không thay đổi gốc |
| Hoãn thu | Dời ngày thu; nghĩa vụ có thể vẫn tồn tại và tiếp tục phát sinh theo điều khoản |
| Vốn hóa lãi | Chuyển lãi vào gốc nếu được phép và phê duyệt; làm thay đổi dư nợ gốc tính lãi |
| Xóa nợ kế toán | Xử lý kế toán; không mặc nhiên miễn nghĩa vụ pháp lý |

### Điều kiện miễn/giảm

Quyết định cần nêu:

- Khoản nào được miễn/giảm và số tiền tối đa.
- Áp dụng cho khoản vay/kỳ nào.
- Ngày hiệu lực.
- Điều kiện phải hoàn tất.
- Cách xử lý nếu thanh toán thiếu hoặc muộn.
- Người/cấp phê duyệt.
- Bút toán giảm khoản phải thu và tài khoản đối ứng.

Nếu quyết định miễn 2 triệu lãi quá hạn có hiệu lực khi khách hàng thanh toán đủ 180 triệu, chỉ ghi giảm 2 triệu sau khi xác nhận đủ tiền và điều kiện. Không giảm ngay tại ngày phê duyệt.

## 11. Thu hồi từ xử lý tài sản bảo đảm

Tiền thu từ tài sản bảo đảm có thể khác giá trị định giá, giá trúng bán và số tiền ròng sau chi phí. Cần đối chiếu dòng tiền thực nhận.

### Ví dụ bán tài sản

Khoản vay có nghĩa vụ tại ngày xử lý là 535 triệu. Tài sản được bán với giá 420 triệu; chi phí xử lý hợp lệ 15 triệu; tiền ròng còn 405 triệu:

| Thành phần | Số tiền |
|---|---:|
| Giá bán tài sản | 420.000.000 VND |
| Chi phí xử lý được chấp nhận | 15.000.000 VND |
| **Tiền ròng thu hồi** | **405.000.000 VND** |

Giả sử phương án được duyệt phân bổ 405 triệu:

| Thành phần nghĩa vụ | Số tiền thu |
|---|---:|
| Gốc | 380.000.000 VND |
| Lãi trong hạn | 18.000.000 VND |
| Lãi quá hạn | 5.000.000 VND |
| Phí | 2.000.000 VND |
| **Tổng** | **405.000.000 VND** |

Nếu trước xử lý nghĩa vụ là 535 triệu gồm gốc 500 triệu, lãi trong hạn 18 triệu, lãi quá hạn 12 triệu, phí 3 triệu và chi phí pháp lý 2 triệu, sau phân bổ:

- Gốc còn 120 triệu.
- Lãi trong hạn còn 0.
- Lãi quá hạn còn 7 triệu.
- Phí còn 1 triệu.
- Chi phí pháp lý còn 2 triệu.
- Tổng còn 130 triệu.

Chi phí bán tài sản 15 triệu trong ví dụ đã được trừ để ra tiền ròng; không trừ lần nữa khỏi khoản vay nếu khoản đó đã được xử lý riêng trong tài khoản chi phí.

### Tiền bán vượt nghĩa vụ

Nếu tiền ròng thu được lớn hơn toàn bộ nghĩa vụ được bảo đảm, phần dư phải được xử lý theo quyền của chủ sở hữu, bên nhận bảo đảm và các quyền ưu tiên khác. Không ghi nhận phần dư thành thu nhập của ngân hàng chỉ vì tiền đã vào tài khoản.

### Tiền bán thấp hơn nghĩa vụ

Phần nghĩa vụ còn lại tiếp tục được theo dõi và thu hồi từ khách hàng/bên bảo lãnh theo hợp đồng và quy định. Không tự đóng khoản vay chỉ vì tài sản đã được xử lý.

## 12. Thu hồi từ bên bảo lãnh hoặc bên thứ ba

Khoản tiền từ bên bảo lãnh phải được gắn với nghĩa vụ mà bên đó thực hiện. Cần xác định:

- Bên bảo lãnh có cam kết cho khoản vay và phạm vi nào.
- Điều kiện yêu cầu bảo lãnh đã xảy ra và được chứng minh chưa.
- Số tiền tối đa được yêu cầu.
- Thời hạn và phương thức gửi yêu cầu.
- Ngày ngân hàng thực nhận tiền.
- Phân bổ vào gốc/lãi/phí theo hợp đồng và thỏa thuận.
- Quyền truy đòi hoặc thế quyền sau khi bên bảo lãnh thanh toán.

Ví dụ dư nợ còn 130 triệu; bên bảo lãnh trả 50 triệu theo cam kết. Nếu số tiền được phân bổ 45 triệu gốc, 5 triệu lãi:

- Gốc còn 75 triệu.
- Lãi còn giảm 5 triệu theo thành phần tương ứng.
- Nghĩa vụ còn lại được tiếp tục theo dõi.

Không ghi nhận 50 triệu vừa là tiền thu từ bên bảo lãnh vừa là tiền thu từ khách hàng nếu chỉ có một dòng tiền.

## 13. Một khoản thu hồi có nhiều nguồn hoặc nhiều khoản vay

Khách hàng có thể trả tiền từ tài khoản cá nhân, tài khoản doanh nghiệp, bên thứ ba hoặc từ tiền bán tài sản. Mỗi nguồn cần có chứng từ và liên kết đến khoản vay.

### Một khoản tiền phân bổ cho nhiều khoản vay

Nếu khách hàng có hai khoản vay và thỏa thuận cho phép phân bổ 100 triệu theo chỉ thị:

| Khoản vay | Gốc | Lãi/phí | Tổng |
|---|---:|---:|---:|
| LN-A | 50.000.000 | 10.000.000 | 60.000.000 |
| LN-B | 30.000.000 | 10.000.000 | 40.000.000 |
| **Tổng** | **80.000.000** | **20.000.000** | **100.000.000** |

Phải lưu từng dòng phân bổ theo khoản vay, kỳ và thành phần nghĩa vụ. Không chỉ ghi một khoản thu 100 triệu ở cấp khách hàng rồi tự suy ra khoản vay nào đã được thanh toán.

### Nhiều nguồn trả cùng một khoản vay

Ví dụ trong cùng ngày có 30 triệu từ khách hàng và 20 triệu từ bên bảo lãnh. Hai nguồn có chứng từ, ngày giá trị và mã giao dịch riêng. Tổng tiền thu là 50 triệu, nhưng mỗi dòng phải truy vết được nguồn, quyền thanh toán và nghĩa vụ được phân bổ.

### Thanh toán của bên thứ ba

Nếu người chuyển tiền không phải người vay, cần kiểm tra chỉ thị, nội dung chuyển, quyền nhận tiền và quy tắc xác minh nguồn tiền. Việc nhận tiền từ bên thứ ba không tự động làm bên đó trở thành người vay hoặc bên bảo lãnh.

## 14. Retry một lệnh chuyển tiền và hai lệnh hợp lệ cùng ghi Nợ

Khi khách hàng trả nợ bằng chuyển khoản, có thể xảy ra timeout sau khi ngân hàng đã ghi Nợ tài khoản nguồn hoặc sau khi ngân hàng thụ hưởng đã nhận tiền. Cần phân biệt gửi lại cùng một lệnh với hai lệnh độc lập.

### Một lệnh bị gửi lại

Khách hàng gửi lệnh PAY-001 trả 40 triệu cho khoản vay LN-01. Tài khoản nguồn bị ghi Nợ 40 triệu và ngân hàng nhận đã ghi Có, nhưng ứng dụng không nhận được phản hồi nên gửi lại cùng lệnh:

| Dấu vết | Lần đầu | Lần gửi lại |
|---|---|---|
| Mã lệnh nghiệp vụ | PAY-001 | PAY-001 |
| Khóa chống gửi trùng | IDEM-PAY-001 | IDEM-PAY-001 |
| Mã request | REQ-01 | REQ-02 |
| Tài khoản nguồn | ACC-01 | ACC-01 |
| Tài khoản nhận thu nợ | REC-01 | REC-01 |
| Số tiền | 40.000.000 VND | 40.000.000 VND |
| Mã tham chiếu thanh toán | BANK-REF-001 | BANK-REF-001 |
| Tác động đến tài khoản nguồn | Ghi Nợ 40 triệu | 0 VND bổ sung |
| Tác động đến khoản vay | Phân bổ một lần | Trả trạng thái giao dịch gốc |

Lần gửi lại phải trả trạng thái PAY-001 hiện có, không ghi Nợ tài khoản nguồn thêm lần nữa, không tạo khoản thu mới và không phân bổ giảm dư nợ lần hai.

### Hai lệnh hợp lệ độc lập

Khách hàng chủ động tạo hai lệnh khác nhau:

- PAY-101: 25 triệu, thanh toán khoản vay LN-01.
- PAY-102: 15 triệu, thanh toán khoản vay LN-01.

Hai lệnh có mã nghiệp vụ, mã tham chiếu thanh toán và chỉ thị riêng. Nếu mỗi lệnh được khách hàng xác nhận hợp lệ và tài khoản có đủ số dư:

| Chỉ tiêu | Sau PAY-101 | Sau PAY-102 |
|---|---:|---:|
| Tổng tiền ghi Nợ tài khoản nguồn | 25.000.000 | 40.000.000 |
| Tổng tiền ngân hàng nhận | 25.000.000 | 40.000.000 |
| Tổng tiền phân bổ vào khoản vay | 25.000.000 | 40.000.000 |

Hai lệnh độc lập được ghi nhận hai lần. Không được gộp chúng thành retry chỉ vì cùng tài khoản nguồn, cùng người nhận hoặc cùng ngày.

### Hai lệnh đồng thời trên cùng tài khoản nguồn

Giả sử số dư khả dụng của tài khoản là 30 triệu. Hai lệnh độc lập 20 triệu và 15 triệu được gửi gần như đồng thời. Ngân hàng phải kiểm soát tổng ghi Nợ theo số dư khả dụng và các khoản giữ chỗ:

- Nếu lệnh 20 triệu được xác nhận trước, số dư còn 10 triệu; lệnh 15 triệu phải bị từ chối hoặc chờ theo chính sách.
- Nếu lệnh 15 triệu được xác nhận trước, số dư còn 15 triệu; lệnh 20 triệu phải bị từ chối hoặc chờ.
- Không được chấp nhận cả hai dựa trên cùng số dư ban đầu 30 triệu.
- Nếu số dư khả dụng thực tế là 40 triệu, cả hai có thể được chấp nhận và ghi Nợ tổng 35 triệu.

Kết quả phụ thuộc quy tắc ưu tiên và thời điểm giữ chỗ, nhưng tổng ghi Nợ không được vượt số dư khả dụng/hạn mức thấu chi được phép.

### Dấu hiệu nhận diện

- Mã lệnh nghiệp vụ và khóa chống gửi trùng.
- Mã tham chiếu của hệ thống thanh toán.
- Tài khoản nguồn, tài khoản nhận và người thụ hưởng.
- Số tiền, đồng tiền, nội dung và ngày giá trị.
- Thời điểm xác nhận/ghi Nợ và trạng thái quyết toán.
- Chứng từ/chỉ thị của khách hàng.
- Mã khoản vay và dòng phân bổ thu nợ.

Hai request ID khác nhau có thể vẫn là retry của một lệnh. Hai khoản tiền cùng số tiền cũng có thể là hai lệnh hợp lệ. Cần đối chiếu danh tính chỉ thị và tham chiếu tài chính.

## 15. Bút toán ghi nhận tiền thu hồi và giảm nghĩa vụ

Bút toán phụ thuộc kênh thu, đồng tiền và sơ đồ kế toán. Ví dụ dưới đây thể hiện nguyên tắc: ghi nhận tiền thực nhận, giảm các khoản phải thu tương ứng và không ghi nhận miễn/giảm như tiền thu.

### Thu hồi qua chuyển khoản

Khách hàng trả 180 triệu theo phân bổ: gốc 150 triệu, lãi trong hạn 18 triệu, lãi quá hạn 10 triệu, phí 2 triệu:

| Journal | Tài khoản minh họa | Nợ (VND) | Có (VND) |
|---|---|---:|---:|
| JRN-RECOV-001 | Tiền thanh toán/nostro | 180.000.000 |  |
| JRN-RECOV-001 | Phải thu gốc cho vay |  | 150.000.000 |
| JRN-RECOV-001 | Lãi phải thu trong hạn |  | 18.000.000 |
| JRN-RECOV-001 | Lãi quá hạn phải thu |  | 10.000.000 |
| JRN-RECOV-001 | Phí phải thu |  | 2.000.000 |
| **Tổng** |  | **180.000.000** | **180.000.000** |

### Ghi nhận miễn lãi có điều kiện sau khi đạt điều kiện

Sau khi khách hàng hoàn tất điều kiện, ngân hàng miễn 2 triệu lãi quá hạn còn lại theo quyết định được duyệt. Bút toán minh họa:

| Journal | Tài khoản minh họa | Nợ (VND) | Có (VND) |
|---|---|---:|---:|
| JRN-WAIVE-001 | Chi phí miễn giảm/chi phí xử lý nợ theo chính sách | 2.000.000 |  |
| JRN-WAIVE-001 | Lãi quá hạn phải thu |  | 2.000.000 |
| **Tổng** |  | **2.000.000** | **2.000.000** |

Tài khoản đối ứng thực tế phải theo chính sách kế toán và quy định. Không ghi nhận bút toán miễn giảm trước khi điều kiện có hiệu lực.

### Thu từ tài sản bảo đảm

Tiền ròng 405 triệu từ bán tài sản được nhận và phân bổ:

| Journal | Tài khoản minh họa | Nợ (VND) | Có (VND) |
|---|---|---:|---:|
| JRN-COLL-001 | Tiền thanh toán/tiền thu từ xử lý tài sản | 405.000.000 |  |
| JRN-COLL-001 | Phải thu gốc cho vay |  | 380.000.000 |
| JRN-COLL-001 | Lãi phải thu |  | 18.000.000 |
| JRN-COLL-001 | Lãi quá hạn phải thu |  | 5.000.000 |
| JRN-COLL-001 | Phí phải thu |  | 2.000.000 |
| **Tổng** |  | **405.000.000** | **405.000.000** |

Chi phí xử lý 15 triệu cần được hạch toán theo chứng từ và chính sách riêng. Nếu tiền ròng 405 triệu đã là số sau khi trừ chi phí, không được khấu trừ lần hai.

### Thu từ bên bảo lãnh

Nếu bên bảo lãnh thanh toán 50 triệu, ghi nhận tiền thu từ bên bảo lãnh và phân bổ vào khoản vay theo nghĩa vụ được thực hiện. Cần giữ nguồn thanh toán và quyền truy đòi riêng; không ghi nhận một khoản thu thứ hai từ khách hàng.

## 16. Theo dõi cam kết và vi phạm thỏa thuận

Thỏa thuận thu hồi phải được theo dõi theo từng mốc. Mỗi đợt thanh toán cần có:

- Số tiền phải trả.
- Ngày đến hạn.
- Số tiền đã nhận và ngày giá trị.
- Phần còn thiếu.
- Dòng phân bổ gốc/lãi/phí.
- Điều kiện miễn/giảm có liên quan.
- Trạng thái đạt/chưa đạt.
- Người phụ trách và bằng chứng.

### Trạng thái một đợt cam kết

| Trạng thái | Điều kiện |
|---|---|
| Chưa đến hạn | Chưa tới ngày thanh toán |
| Đến hạn | Đã tới ngày cam kết |
| Đã thanh toán đủ | Tiền thực nhận đủ và phân bổ thành công |
| Thanh toán một phần | Tiền thực nhận thấp hơn số phải trả |
| Quá hạn cam kết | Hết thời hạn nhưng chưa thanh toán đủ |
| Đang tra soát | Có lệnh thanh toán nhưng chưa rõ kết quả |
| Được miễn theo quyết định | Có phê duyệt miễn/giảm và điều kiện đã đạt |
| Vi phạm thỏa thuận | Không đạt điều kiện trọng yếu theo thỏa thuận |

### Khi khách hàng vi phạm

Ngân hàng cần xác định vi phạm cụ thể:

- Không trả hoặc trả thiếu.
- Trả sau ngày cuối cùng để được hưởng miễn/giảm.
- Không cung cấp chứng từ hoặc tài sản theo cam kết.
- Vi phạm điều kiện bảo đảm hoặc nghĩa vụ thông tin.
- Có thông tin sai lệch làm thay đổi căn cứ phê duyệt.

Hậu quả có thể là mất ưu đãi có điều kiện, chuyển về lịch/điều khoản đã thỏa thuận trước, yêu cầu bổ sung bảo đảm hoặc chuyển sang biện pháp thu hồi khác. Chỉ áp dụng hậu quả đã được quy định và phê duyệt; không tự động cộng lại khoản đã miễn hợp lệ nếu thỏa thuận không cho phép.

## 17. Quyền phê duyệt và giới hạn thẩm quyền

Thu hồi nợ có thể làm thay đổi số tiền phải thu, lịch thanh toán, lãi, phí, quyền xử lý tài sản và trạng thái pháp lý. Thẩm quyền cần dựa trên loại quyết định và giá trị ảnh hưởng.

| Quyết định | Nội dung cần phê duyệt |
|---|---|
| Lịch trả nợ tự nguyện | Mức tiền, ngày và thời hạn cam kết theo chính sách |
| Cơ cấu/gia hạn | Lịch mới, lãi suất, ngày hiệu lực và điều kiện |
| Miễn/giảm lãi | Thành phần, số tiền, điều kiện, ngày hiệu lực |
| Miễn/giảm phí | Loại phí, số tiền và căn cứ |
| Thanh toán một lần để xử lý nợ | Số tiền chấp nhận, phân bổ và nghĩa vụ được miễn |
| Xử lý tài sản bảo đảm | Phương thức, giá, chi phí, thẩm quyền ký và phân bổ tiền |
| Yêu cầu bên bảo lãnh | Căn cứ, số tiền và thời hạn yêu cầu |
| Chuyển pháp lý/khởi kiện | Hồ sơ, thời điểm và chiến lược xử lý |
| Chuyển nhượng khoản nợ | Giá, đối tác, ngày chuyển giao và trách nhiệm sau chuyển |
| Xóa nợ kế toán | Căn cứ kế toán, phê duyệt và theo dõi quyền thu hồi còn lại |

Người đề xuất, người thẩm định và người phê duyệt cần phân tách theo chính sách. Nếu phương án thực tế khác quyết định đã duyệt, phải trình điều chỉnh trước khi ghi nhận ngoại lệ.

## 18. Đối soát số dư và kết quả thu hồi

Đối soát phải nối hồ sơ khoản vay, thỏa thuận, dòng tiền, phân bổ, bút toán và trạng thái pháp lý.

### Dữ liệu cần đối chiếu

1. Hợp đồng và các phụ lục có hiệu lực.
2. Bảng dư nợ tại ngày chốt phương án.
3. Quyết định phê duyệt và phiên bản thỏa thuận.
4. Lịch cam kết và số tiền từng đợt.
5. Tài khoản nguồn, người chuyển tiền, người thụ hưởng và mã thanh toán.
6. Ngày ghi Nợ tài khoản nguồn, ngày giá trị và ngày tiền thực nhận.
7. Mã giao dịch thu và các dòng phân bổ.
8. Số dư gốc, lãi trong hạn, lãi quá hạn, phí và chi phí sau thu.
9. Điều kiện miễn/giảm và bằng chứng điều kiện đã đạt.
10. Bút toán thu, bút toán miễn/giảm và tài khoản đối ứng.
11. Tiền ròng từ xử lý tài sản, chi phí và phân bổ.
12. Khoản thu từ bên bảo lãnh/bên thứ ba.
13. Lịch trả nợ cũ/mới và trạng thái quá hạn.
14. Các lệnh bị gửi lại, lệnh độc lập, lệnh trả lại hoặc đang tra soát.
15. Số dư cuối ngày và trạng thái khoản vay.

### Câu hỏi đối soát

- Số dư tại ngày chốt có khớp sổ chi tiết và journal không?
- Phương án được thực hiện có đúng phiên bản được duyệt không?
- Tiền đã thực sự nhận hay chỉ có thông báo/lệnh chuyển?
- Ngày giá trị có đúng thỏa thuận và tuyến thanh toán không?
- Mỗi khoản thu có được phân bổ đúng thành phần không?
- Miễn/giảm đã đủ điều kiện và đúng thẩm quyền chưa?
- Tiền từ tài sản bảo đảm đã trừ chi phí đúng một lần chưa?
- Tiền từ bên bảo lãnh có bị ghi nhận trùng với tiền khách hàng không?
- Có lệnh retry làm tài khoản nguồn bị ghi Nợ hoặc khoản vay bị giảm hai lần không?
- Hai lệnh độc lập có bị gộp hoặc bỏ sót không?
- Dư nợ còn lại có khớp tổng nghĩa vụ sau phân bổ và miễn/giảm không?
- Trạng thái quá hạn, lịch trả nợ và trạng thái tất toán có đúng không?

### Cầu nối số dư theo thành phần

Với từng thành phần nghĩa vụ \(k\):

\[
\begin{aligned}
\text{Số dư cuối kỳ}_k ={}&
\text{Số dư đầu kỳ}_k\\
&+\text{Nghĩa vụ phát sinh}_k\\
&-\text{Tiền thu hồi được phân bổ}_k\\
&-\text{Miễn/giảm có hiệu lực}_k\\
&+\text{Hoàn tác khoản thu}_k
\end{aligned}
\]

Tiền thu hồi, miễn/giảm và hoàn tác là ba loại tác động khác nhau. Không cộng khoản miễn/giảm vào tiền mặt đã thu; không giảm gốc bằng khoản tiền mới chỉ được phê duyệt nhưng chưa nhận.

## 19. Tải cao, chuyển tiền đồng thời và giao dịch chưa rõ kết quả

Trong ngày cao điểm, nhiều khách hàng có thể thanh toán theo cùng thỏa thuận, nhiều lệnh cùng trừ một tài khoản hoặc nhiều giao dịch thu hồi được phân bổ đồng thời vào một khoản vay.

### Yêu cầu về độ trễ

Ngân hàng cần đo riêng:

- Thời gian xác thực lệnh và kiểm tra số dư khả dụng tài khoản nguồn.
- Thời gian giữ chỗ/ghi Nợ và trả trạng thái cho khách hàng.
- Thời gian xác nhận thanh toán liên ngân hàng.
- Thời gian phân bổ tiền vào khoản vay.
- Thời gian cập nhật dư nợ, lịch trả nợ và điều kiện miễn/giảm.
- Thời gian đối soát giao dịch timeout, return và settlement.

Ví dụ ngưỡng nội bộ minh họa: sau khi lệnh đã được xác nhận trong hệ thống nội bộ, phản hồi ghi nhận trạng thái và cập nhật số dư có thể đặt P95 không quá 2 giây, P99 không quá 5 giây ở tải mục tiêu. Thời gian xác nhận liên ngân hàng phụ thuộc tuyến thanh toán và phải có SLA riêng. Đây là ví dụ để xây dựng tiêu chí, không phải chuẩn chung.

### Tính đúng của số dư

- Một lệnh chuyển tiền chỉ ghi Nợ tài khoản nguồn một lần.
- Hai lệnh độc lập chỉ được ghi Nợ nếu mỗi lệnh hợp lệ và tổng tiền nằm trong số dư khả dụng/hạn mức.
- Một khoản thu chỉ được phân bổ vào khoản vay một lần.
- Tổng tiền phân bổ không vượt tiền thực nhận và không vượt số tiền của chỉ thị.
- Miễn/giảm chỉ có hiệu lực khi điều kiện được xác nhận.
- Hai khoản thu đồng thời phải cộng dồn vào số dư cuối; không ghi đè giá trị cũ.
- Tiền đang chờ settlement không được coi là tiền đã thu hồi cuối cùng nếu quy tắc yêu cầu xác nhận.

### Giao dịch chưa rõ kết quả sau timeout

1. Giữ mã lệnh nghiệp vụ, khóa chống gửi trùng, mã request và mã tham chiếu thanh toán.
2. Tra cứu trạng thái ghi Nợ tài khoản nguồn và khoản giữ chỗ.
3. Tra cứu trạng thái ngân hàng nhận/clearing/settlement.
4. Tra cứu journal thu hồi và các dòng phân bổ vào khoản vay.
5. Nếu đã ghi Nợ và đã nhận tiền, trả trạng thái lệnh gốc; không gửi lệnh mới.
6. Nếu chưa ghi Nợ và chưa có hiệu ứng tài chính, tiếp tục xử lý theo lệnh gốc nếu còn hiệu lực.
7. Nếu đã ghi Nợ nhưng chưa rõ tiền đến nơi, giữ trạng thái chờ/tra soát; không tự gửi lại như một lệnh độc lập.
8. Nếu có hai lệnh độc lập, xác minh từng chỉ thị và kiểm tra số dư tổng trước khi ghi Nợ.
9. Sau khi có kết quả, đối chiếu tiền, journal, phân bổ và dư nợ.

### Đối soát cuối ngày

Các nhóm số liệu phải khớp:

- Tổng ghi Nợ tài khoản nguồn cho các lệnh trả nợ.
- Tổng tiền settlement/tiền vào tài khoản nhận.
- Tổng tiền phân bổ vào khoản vay.
- Tổng tiền chưa phân bổ/chờ xử lý.
- Tổng tiền trả lại/hoàn tác.
- Tổng miễn/giảm có hiệu lực.
- Thay đổi dư nợ gốc, lãi, phí và chi phí.

Mọi chênh lệch cần có mã ngoại lệ, số tiền, nguyên nhân, người phụ trách và thời hạn xử lý. Không đóng hồ sơ thu hồi nếu còn giao dịch chưa rõ ảnh hưởng đến số dư hoặc điều kiện miễn/giảm.

## 20. Tiêu chí nghiệm thu nghiệp vụ

| ID | Điều kiện | Kết quả cần đạt |
|---|---|---|
| REC-PLAN-01 | Lập phương án thu hồi | Có hồ sơ khoản vay, ngày chốt, gốc/lãi/phí/chi phí và căn cứ |
| REC-PLAN-02 | Số dư tại ngày chốt | Khớp sổ chi tiết, journal và giao dịch đang chờ |
| REC-PLAN-03 | Đề xuất phương án | Nêu nguồn tiền, lịch, thời hạn, chi phí, rủi ro và kịch bản vi phạm |
| REC-PLAN-04 | Phương án được phê duyệt | Lưu cấp duyệt, người duyệt, ngày và phạm vi quyết định |
| REC-PLAN-05 | Thỏa thuận được ký | Nội dung khớp quyết định; có phiên bản và ngày hiệu lực |
| REC-PLAN-06 | Chỉ phê duyệt, chưa nhận tiền | Không giảm dư nợ và không chuyển trạng thái tất toán |
| REC-PLAN-07 | Cam kết trả nhiều đợt | Theo dõi số tiền/ngày từng đợt và số dư còn lại |
| REC-PLAN-08 | Thanh toán thiếu | Ghi đúng tiền thực nhận; không ghi đủ cam kết |
| REC-PLAN-09 | Thanh toán thừa | Phân bổ hoặc treo/hoàn phần dư theo thỏa thuận |
| REC-PLAN-10 | Thanh toán muộn | Áp dụng ngày giá trị và điều kiện ưu đãi đúng thỏa thuận |
| REC-PLAN-11 | Cơ cấu thời hạn | Lưu lịch cũ/mới, ngày hiệu lực, lãi suất và kỳ trả |
| REC-PLAN-12 | Ân hạn gốc | Không mặc định miễn lãi; tính lãi theo điều khoản |
| REC-PLAN-13 | Miễn/giảm có điều kiện | Chỉ ghi giảm khi điều kiện được xác nhận đạt |
| REC-PLAN-14 | Vi phạm điều kiện miễn/giảm | Không áp dụng ưu đãi chưa có hiệu lực; xử lý theo thỏa thuận |
| REC-PLAN-15 | Xử lý tài sản bảo đảm | Có hồ sơ quyền sở hữu, định giá, phê duyệt, giá bán và chi phí |
| REC-PLAN-16 | Tiền bán tài sản | Chỉ ghi nhận theo tiền thực nhận ròng và phân bổ đúng một lần |
| REC-PLAN-17 | Tiền bán thấp hơn nghĩa vụ | Giữ số dư còn lại để tiếp tục thu hồi |
| REC-PLAN-18 | Tiền bán vượt nghĩa vụ | Xử lý phần dư theo quyền ưu tiên và quy định |
| REC-PLAN-19 | Thu từ bên bảo lãnh | Có căn cứ bảo lãnh, số tiền, ngày nhận và phân bổ |
| REC-PLAN-20 | Thu từ bên thứ ba | Xác minh nguồn, chỉ thị và không tự biến bên trả thành người vay |
| REC-PLAN-21 | Một khoản thu cho nhiều khoản vay | Lưu từng dòng phân bổ theo hợp đồng/kỳ/thành phần |
| REC-PLAN-22 | Miễn/giảm lãi hoặc phí | Có số tiền, loại nghĩa vụ, điều kiện, ngày hiệu lực và người duyệt |
| REC-PLAN-23 | Xóa nợ kế toán | Không tự động xóa nghĩa vụ pháp lý nếu chưa có căn cứ |
| REC-PLAN-24 | Một lệnh chuyển tiền bị gửi lại | Chỉ ghi Nợ và phân bổ một lần; retry trả trạng thái gốc |
| REC-PLAN-25 | Hai lệnh chuyển tiền độc lập | Ghi nhận cả hai nếu hợp lệ và số dư khả dụng đủ |
| REC-PLAN-26 | Hai lệnh đồng thời cùng tài khoản | Tổng ghi Nợ không vượt số dư khả dụng/hạn mức |
| REC-PLAN-27 | Lệnh timeout chưa rõ | Tra cứu ghi Nợ, settlement và journal trước khi gửi lại |
| REC-PLAN-28 | Bút toán thu hồi | Cân Nợ/Có, có mã khoản vay và tham chiếu phương án |
| REC-PLAN-29 | Cập nhật dư nợ | Gốc/lãi/phí/chi phí khớp tiền thu, phân bổ và miễn/giảm |
| REC-PLAN-30 | Đối soát cuối ngày | Tiền nguồn, settlement, phân bổ, hoàn tác và dư nợ khớp hoặc có ngoại lệ |

### Các tình huống kiểm tra trọng tâm

**Tình huống 1 — phương án được duyệt nhưng chưa thanh toán**

- Khoản vay có tổng nghĩa vụ 535 triệu; phương án cho phép thanh toán 180 triệu và miễn 2 triệu lãi quá hạn sau khi hoàn tất điều kiện.
- Khách hàng mới ký thỏa thuận, chưa chuyển tiền.
- Kết quả đạt: dư nợ vẫn giữ nguyên; chưa ghi nhận tiền thu hoặc miễn 2 triệu.

**Tình huống 2 — thanh toán đủ và miễn có điều kiện**

- Khách hàng trả 180 triệu, phân bổ 150 triệu gốc, 18 triệu lãi trong hạn, 10 triệu lãi quá hạn và 2 triệu phí.
- Sau khi điều kiện được xác nhận, miễn 2 triệu lãi quá hạn còn lại.
- Kết quả đạt: gốc còn 350 triệu, phí còn 1 triệu, chi phí pháp lý còn 2 triệu; tổng còn 353 triệu.

**Tình huống 3 — trả thiếu**

- Đợt cam kết 30 triệu nhưng khách hàng chỉ trả 20 triệu.
- Kết quả đạt: chỉ ghi nhận 20 triệu, còn thiếu 10 triệu; không kích hoạt miễn/giảm yêu cầu trả đủ.

**Tình huống 4 — xử lý tài sản bảo đảm**

- Giá bán 420 triệu, chi phí xử lý 15 triệu, tiền ròng 405 triệu.
- Phân bổ 380 triệu gốc, 18 triệu lãi trong hạn, 5 triệu lãi quá hạn, 2 triệu phí.
- Kết quả đạt: dư nợ còn 130 triệu theo cơ cấu đã nêu; chi phí không bị trừ hai lần.

**Tình huống 5 — retry một lệnh chuyển tiền**

- PAY-001 trị giá 40 triệu đã ghi Nợ tài khoản nguồn và phân bổ cho khoản vay; ứng dụng timeout rồi gửi lại PAY-001.
- Kết quả đạt: không ghi Nợ hoặc phân bổ thêm; trả trạng thái giao dịch gốc.

**Tình huống 6 — hai lệnh chuyển tiền độc lập cùng tài khoản**

- PAY-101 là 25 triệu và PAY-102 là 15 triệu, có hai chỉ thị và tham chiếu riêng; số dư khả dụng là 40 triệu.
- Kết quả đạt: cả hai lệnh được ghi Nợ tổng 40 triệu và phân bổ đúng một lần mỗi lệnh.

**Tình huống 7 — hai lệnh đồng thời vượt số dư**

- Số dư khả dụng 30 triệu; hai lệnh độc lập là 20 triệu và 15 triệu đến đồng thời.
- Kết quả đạt: chỉ chấp nhận tối đa một lệnh theo thứ tự xử lý/giữ chỗ; không để tổng ghi Nợ vượt 30 triệu.

## 21. Checklist rà soát phương án thu hồi

Trước khi thực hiện hoặc đóng một phương án thu hồi, xác nhận:

1. Hợp đồng và phụ lục nào đang có hiệu lực?
2. Số dư gốc, lãi trong hạn, lãi quá hạn, phí và chi phí tại ngày chốt là bao nhiêu?
3. Số dư có khớp journal và sổ chi tiết không?
4. Khách hàng có nguồn tiền nào và thời điểm có thể trả?
5. Có tài sản bảo đảm/bên bảo lãnh không; hồ sơ có đủ điều kiện xử lý không?
6. Phương án đã được đúng cấp phê duyệt chưa?
7. Thỏa thuận ký có khớp nội dung được duyệt không?
8. Ngày hiệu lực và điều kiện tiên quyết đã đạt chưa?
9. Lịch trả từng đợt và tài khoản nhận tiền đã rõ chưa?
10. Thứ tự phân bổ gốc/lãi/phí/chi phí là gì?
11. Khoản miễn/giảm nào có điều kiện và điều kiện đã đạt chưa?
12. Thanh toán thiếu, thừa hoặc muộn được xử lý thế nào?
13. Cơ cấu có lịch cũ/mới và cách tính lãi rõ ràng không?
14. Tiền bán tài sản là giá gộp hay tiền ròng sau chi phí?
15. Chi phí xử lý tài sản đã được ghi nhận đúng một lần chưa?
16. Tiền từ bên bảo lãnh/bên thứ ba có nguồn và chứng từ riêng không?
17. Có phân biệt retry cùng lệnh với hai lệnh chuyển tiền độc lập không?
18. Số dư khả dụng có đủ cho các lệnh đồng thời không?
19. Giao dịch timeout đã được tra cứu settlement và journal chưa?
20. Số dư sau thu, miễn/giảm và đối soát cuối ngày đã khớp chưa?

Phương án thu hồi chỉ hoàn tất khi ngân hàng chứng minh được **quyết định đúng thẩm quyền, thỏa thuận đúng điều kiện, tiền thực nhận được phân bổ đúng, miễn/giảm có hiệu lực đúng thời điểm, số dư còn lại được tính chính xác và mọi nguồn thu được đối soát**. Phê duyệt kế hoạch không thay thế thanh toán; retry cùng lệnh không tạo lần ghi Nợ thứ hai; hai lệnh độc lập hợp lệ phải được ghi nhận riêng nếu tài khoản đủ khả năng thanh toán.
