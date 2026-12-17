# Cập nhật dự báo khi bối cảnh hoặc hành vi sử dụng thay đổi

## Mục tiêu bài học

Trong quản lý lợi ích, bản dự báo ban đầu là một tập giả định có thể kiểm chứng, không phải lời cam kết rằng giá trị sẽ tự xuất hiện sau khi triển khai. Một hệ thống đã nghiệm thu vẫn có thể được dùng ít hơn dự kiến, bị dùng sai cách hoặc phục vụ một cơ cấu giao dịch khác trước.

Sau bài học này, bạn có thể:

- Phân biệt mục tiêu lợi ích, dự báo mới nhất và lợi ích đã được ghi nhận.
- Xác định thay đổi nào cần cập nhật dự báo thay vì chỉ giải thích sai lệch.
- Tính lại lợi ích theo sản lượng, mức sử dụng thực chất và hiệu quả trên từng trường hợp.
- Lập các kịch bản có điều kiện, giữ lại dấu vết quyết định và đề xuất hành động của BA.

Nội dung thuộc phạm vi BUSINESS_ANALYSIS: BA nối nhu cầu nghiệp vụ, quy trình, quy tắc, dữ liệu và cách nghiệm thu với giá trị thực sự sau thay đổi. Dự báo lợi ích không chỉ là một phép tính của bộ phận tài chính.

## 1. Bốn con số không được đánh đồng

| Khái niệm | Câu hỏi trả lời | Có được thay đổi không? |
|---|---|---|
| Đường cơ sở | Nếu chưa có thay đổi, kết quả so sánh được xác định thế nào? | Giữ bản gốc; nếu cần chuẩn hóa theo cơ cấu mới, lập thêm bản có giải thích |
| Mục tiêu lợi ích | Tổ chức muốn đạt mức nào, vào thời điểm nào? | Chỉ đổi qua quyết định có thẩm quyền, không âm thầm hạ mục tiêu |
| Dự báo mới nhất | Với thông tin hiện tại, nhiều khả năng sẽ đạt bao nhiêu? | Cần cập nhật khi giả định trọng yếu thay đổi |
| Lợi ích đã ghi nhận | Phần giá trị của kỳ đã qua được xác nhận theo cách đo nào? | Chỉ sửa khi có lỗi dữ liệu hoặc điều chỉnh được phê duyệt; phải có dấu vết |

Ví dụ: mục tiêu giảm thời gian chờ trung bình từ 8 giờ xuống 5 giờ có thể vẫn giữ nguyên, trong khi dự báo mới chỉ còn 6,5 giờ cho nhóm sử dụng quy trình mới. Khoảng cách này là thông tin để ra quyết định, không phải lý do sửa mục tiêu thành 6,5 giờ rồi tuyên bố thành công.

**Cập nhật dự báo không đồng nghĩa với nghiệm thu lại hệ thống, sửa quy tắc nghiệp vụ hoặc hợp thức hóa kết quả kém.** Một điều kiện nghiệm thu bắt buộc vẫn phải được đáp ứng dù mức lợi ích dự kiến đã giảm.

## 2. Vì sao dự báo mất hiệu lực?

Có ba lớp thay đổi cần kiểm tra riêng.

### 2.1. Bối cảnh kinh doanh thay đổi

- Sản lượng tăng, giảm hoặc chuyển sang nhóm hồ sơ phức tạp hơn.
- Tỷ trọng giao dịch cần cấp duyệt cao hơn tăng.
- Nhân sự, ca làm việc hoặc năng lực xử lý của cấp duyệt thay đổi.
- Một thay đổi khác diễn ra đồng thời, chẳng hạn tập trung bộ phận vận hành.
- Chi phí vận hành, đơn giá hoặc thời điểm đưa giải pháp vào sử dụng thay đổi.

Sản lượng tăng không bảo đảm lợi ích tăng. Khi hàng chờ vượt năng lực xử lý, thời gian chờ có thể tăng nhanh hơn sản lượng. Không nên kéo dài tuyến tính hiệu quả của một đợt thử nghiệm nhỏ sang giai đoạn tải cao mà không kiểm tra.

### 2.2. Hành vi sử dụng thay đổi

Người dùng có thể đăng nhập nhưng vẫn xử lý hồ sơ qua email, chỉ dùng hệ thống cho hồ sơ dễ hoặc tiếp tục chọn cấp duyệt thủ công. Vì vậy, cần phân biệt:

- **Có quyền truy cập:** tài khoản đã được cấp.
- **Có sử dụng:** có hoạt động hoặc có giao dịch.
- **Sử dụng đủ quy trình:** đi qua các bước cần thiết.
- **Sử dụng thực chất:** thực hiện các bước của luồng mới, có nhật ký đủ và không đi vòng qua kiểm soát. Chất lượng đầu ra và lỗi định tuyến vẫn được đo riêng.

Chỉ số phù hợp với dự báo thường là tỷ lệ hồ sơ thuộc phạm vi thực sự đi qua luồng mới, không phải tỷ lệ người đã từng đăng nhập.

### 2.3. Cách đo hoặc chất lượng dữ liệu thay đổi

Một dashboard đột nhiên tốt lên có thể do đổi mốc bắt đầu đồng hồ, bỏ hồ sơ đang chờ hoặc bỏ nhóm trả lại bổ sung. Trước khi cập nhật dự báo, kiểm tra:

1. Quần thể và mẫu số có giữ nguyên không?
2. Đơn vị có thay đổi giữa phút, giờ lịch và giờ làm việc không?
3. Mã hồ sơ, sự kiện và thời điểm có đủ để loại bản ghi trùng không?
4. Các kỳ đã hoàn tất hay còn hồ sơ mở có thể làm sai lệch thời gian trung bình?
5. Phiên bản quy tắc đo và phạm vi trích xuất có được ghi lại không?

Nếu dữ liệu không đáng tin, kết luận đúng là “chưa đủ bằng chứng để thay dự báo”, kèm kế hoạch xử lý dữ liệu. Không dùng một điểm số sai để làm bản dự báo trông cập nhật hơn.

## 3. Mô hình dự báo đủ đơn giản để kiểm tra

Với một nhóm hồ sơ tương đối đồng nhất, có thể dùng mô hình:

~~~text
Lợi ích trong kỳ
= Số hồ sơ đủ điều kiện
× Tỷ lệ sử dụng thực chất quy trình mới
× Lợi ích tăng thêm trên mỗi hồ sơ sử dụng thực chất
~~~

Ba thừa số phải cùng kỳ và cùng phạm vi. Nếu có nhiều nhóm khác biệt, tính riêng từng nhóm rồi cộng:

~~~text
Lợi ích trong kỳ = tổng lợi ích của từng nhóm hồ sơ

Dự báo cả kỳ kế hoạch
= Lợi ích đã ghi nhận đến ngày chốt
+ Lợi ích dự báo cho phần thời gian còn lại
~~~

Không lấy lợi ích bình quân mới nhân với toàn bộ năm khi một phần năm đã có kết quả thực tế. Cũng không cộng phần thực tế vào một dự báo đã bao gồm chính các tháng đó.

### 3.1. Chọn công thức theo loại lợi ích

**Tổng thời gian chờ giảm:**

~~~text
Số hồ sơ sử dụng thực chất ×
(Thời gian chờ so sánh - Thời gian chờ theo quy trình mới)
~~~

Đơn vị là hồ sơ·giờ chờ. Đây là tổng mức giảm trải nghiệm chờ trên các hồ sơ, không phải số giờ làm việc của nhân viên.

**Năng lực xử lý được giải phóng:**

~~~text
Số hồ sơ sử dụng thực chất ×
(Số phút thao tác giảm trên mỗi hồ sơ) / 60
~~~

Đơn vị là giờ công. Chỉ quy đổi thành tiền tiết kiệm thực chi nếu có cơ chế thực hiện rõ ràng, như giảm chi phí thuê ngoài được xác nhận. Nhân số giờ công với đơn giá chỉ cho giá trị năng lực quy đổi, không tự tạo ra khoản giảm ngân sách.

**Số trường hợp sai cấp được tránh, theo kỳ vọng:**

~~~text
Số hồ sơ sử dụng thực chất ×
(Tỷ lệ sai cấp so sánh - Tỷ lệ sai cấp theo quy trình mới)
~~~

Kết quả có thể là số thập phân vì đây là số kỳ vọng, không phải khẳng định đã có một phần lẻ của hồ sơ thực tế. Không làm tròn từng thừa số quá sớm.

### 3.2. Khi mô hình đơn giản không còn đủ

Cần tách nhóm khi thời gian xử lý hoặc mức sử dụng khác nhau đáng kể, ví dụ theo cấp duyệt, đơn vị, độ phức tạp hoặc giai đoạn triển khai. Nếu tất cả hồ sơ dễ chuyển sang quy trình mới trước, mức tiết kiệm trung bình của chúng không đại diện cho các hồ sơ còn lại.

Ngoài ra, hiệu quả có thể không tuyến tính. Khi tỷ lệ sử dụng tăng, hệ thống có thể giảm thao tác lặp nhưng lại tạo nút thắt ở cấp duyệt. BA cần cập nhật giả định về năng lực, thay vì chỉ tăng tỷ lệ sử dụng trong công thức.

## 4. Ví dụ xuyên suốt: cập nhật dự báo cho quy trình duyệt phiếu

### 4.1. Quy tắc và phạm vi đo

Dữ liệu trong bài là giả lập. Quy trình có thứ tự kiểm tra bắt buộc:

1. Kiểm tra số tiền phải là **số nguyên dương**.
2. Nếu không hợp lệ, báo lỗi và chưa chọn cấp duyệt.
3. Nếu hợp lệ nhưng thiếu chứng từ, trả lại để bổ sung, cũng chưa chọn cấp duyệt.
4. Với phiếu hợp lệ và đủ chứng từ:
   - Dưới 20.000.000 đồng: trưởng bộ phận duyệt.
   - Từ 20.000.000 đồng: giám đốc duyệt.

Phiếu đúng 20.000.000 đồng thuộc cấp giám đốc. Không được hạ mức kiểm soát hay định tuyến phiếu thiếu chứng từ để cải thiện chỉ số tốc độ.

Trong mô hình dự báo dưới đây:

- “Đủ điều kiện” chỉ gồm phiếu có số tiền hợp lệ và đã đủ chứng từ.
- Đồng hồ chờ duyệt bắt đầu lúc phiếu đủ điều kiện, kết thúc ở quyết định duyệt hoặc từ chối có hiệu lực. Dùng giờ lịch nhất quán.
- Nếu đo tổng thời gian từ lần nộp đầu tiên, phải ghi thêm thời gian bổ sung chứng từ thành chỉ số riêng, không trộn với chờ duyệt.
- Tỷ lệ sử dụng thực chất bằng số phiếu đủ điều kiện có nhật ký đi qua các bước của luồng mới, không đi vòng, chia cho tổng phiếu đủ điều kiện trong cùng kỳ. Chỉ số này không khẳng định hệ thống định tuyến không còn lỗi; sai cấp là chỉ số chất lượng riêng.
- Tỷ lệ sai cấp bằng số phiếu được định tuyến sai theo quy tắc chia cho tổng phiếu đã định tuyến trong quần thể đo. Một phiếu có nhiều lỗi vẫn chỉ được tính một lần ở chỉ số cấp phiếu.

Việc định tuyến một phiếu chưa hợp lệ hoặc thiếu chứng từ còn phải được theo dõi như vi phạm cổng kiểm tra, không được biến thành “phiếu đủ điều kiện” chỉ để tính tỷ lệ sai cấp. Mẫu số của mỗi chỉ số phải được nêu rõ trong đặc tả đo.

### 4.2. Giả định ban đầu và thông tin mới

Để minh họa phép tính, giả sử đường cơ sở đã được đối chiếu trên nhóm tương đồng: chờ trung bình 8 giờ và tỷ lệ sai cấp 5%. Nhóm không dùng quy trình mới tiếp tục có các mức này. Các mức trong bảng là tham số dự báo, không phải số đếm thô của một mẫu khảo sát.

| Tham số theo tháng | Dự báo ban đầu | Dự báo cập nhật cho phần còn lại |
|---|---:|---:|
| Phiếu đủ điều kiện | 1.000 | 1.200 |
| Tỷ lệ sử dụng thực chất quy trình mới | 80% | 60% |
| Phiếu sử dụng thực chất, theo kỳ vọng | 800 | 720 |
| Chờ trung bình của nhóm sử dụng thực chất | 5 giờ | 6,5 giờ |
| Phút thao tác giảm trên mỗi phiếu sử dụng thực chất | 5 phút | 4 phút |
| Tỷ lệ sai cấp của nhóm sử dụng thực chất | 1% | 2% |

Thông tin mới cho thấy lượng phiếu tăng nhưng nhiều đơn vị vẫn dùng kênh cũ; cấp duyệt cũng bị dồn tải. BA cần xác minh bằng nhật ký xử lý và trao đổi với vận hành, không suy ra nguyên nhân chỉ từ tương quan của biểu đồ.

Tỷ lệ sai cấp 2% trong dự báo không có nghĩa 2% là mức lỗi được chấp nhận. Nếu quy tắc định tuyến là yêu cầu bắt buộc, các lỗi quan sát được vẫn phải được điều tra và khắc phục.

### 4.3. Tính lại lợi ích tháng

**Theo dự báo ban đầu:**

~~~text
Phiếu sử dụng thực chất = 1.000 × 80% = 800

Tổng chờ giảm = 800 × (8 - 5) = 2.400 hồ sơ·giờ/tháng

Giờ công được giải phóng = 800 × 5 / 60
                         ≈ 66,67 giờ/tháng

Sai cấp được tránh = 800 × (5% - 1%) = 32 phiếu/tháng
~~~

**Theo dự báo cập nhật:**

~~~text
Phiếu sử dụng thực chất = 1.200 × 60% = 720

Tổng chờ giảm = 720 × (8 - 6,5) = 1.080 hồ sơ·giờ/tháng

Giờ công được giải phóng = 720 × 4 / 60 = 48 giờ/tháng

Sai cấp được tránh = 720 × (5% - 2%) = 21,6 phiếu/tháng
~~~

Mức giảm tổng thời gian chờ chỉ còn 45% dự báo tháng ban đầu, dù lượng phiếu đủ điều kiện tăng 20%. Nếu chỉ thay sản lượng mà giữ nguyên các giả định khác, bản dự báo sẽ phóng đại lợi ích.

Có thể kiểm tra chéo chỉ số toàn quần thể:

~~~text
Chờ trung bình mới trên toàn bộ phiếu đủ điều kiện
= 60% × 6,5 + 40% × 8
= 7,1 giờ

Tổng chờ giảm = 1.200 × (8 - 7,1) = 1.080 hồ sơ·giờ

Tỷ lệ sai cấp toàn quần thể dự kiến
= 60% × 2% + 40% × 5%
= 3,2%

Sai cấp được tránh = 1.200 × (5% - 3,2%) = 21,6 phiếu
~~~

Các phép kiểm tra chéo chỉ đúng với giả định của ví dụ: nhóm không dùng vẫn ở đường cơ sở và các nhóm đã được chuẩn hóa đủ để so sánh. Trong thực tế, nếu nhóm không dùng cũng được hưởng thay đổi hoặc có cơ cấu khác, phải mô hình hóa lại.

### 4.4. Cập nhật cả năm, không viết lại quá khứ

Giả sử ngày chốt là cuối tháng 3. Sổ lợi ích của ba tháng đầu ghi nhận ước tính 6.000 hồ sơ·giờ chờ giảm, đã được chủ sở hữu lợi ích xác nhận theo phương pháp so sánh chuẩn hóa. Đây vẫn là ước tính so với đường cơ sở, không phải bằng chứng tự động rằng mọi chênh lệch đều do giải pháp gây ra.

Còn chín tháng và giả định mới được dùng cho cả chín tháng:

~~~text
Dự báo cả năm cập nhật
= 6.000 + 9 × 1.080
= 15.720 hồ sơ·giờ chờ giảm
~~~

Dự báo đầu năm là 12 × 2.400 = 28.800 hồ sơ·giờ. Mức hụt dự kiến là 13.080 hồ sơ·giờ, tương đương khoảng 45,4% dự báo gốc.

Không tính 12 × 1.080 vì cách đó thay cả kết quả của ba tháng đã qua. Không tính 6.000 + 12 × 1.080 vì cách đó đếm thêm ba tháng.

## 5. Giải thích sai lệch bằng cầu nối giả định

Một bản dự báo có ích phải trả lời “điều gì thay đổi?”, không chỉ đưa ra tổng số mới. Với lợi ích chờ giảm trong ví dụ, có thể lập cầu nối như sau:

| Bước thay giả định | Phép tính tháng | Lợi ích dự kiến |
|---|---|---:|
| Giữ toàn bộ giả định ban đầu | 1.000 × 80% × 3 | 2.400 hồ sơ·giờ |
| Chỉ cập nhật sản lượng | 1.200 × 80% × 3 | 2.880 hồ sơ·giờ |
| Thêm cập nhật sử dụng thực chất | 1.200 × 60% × 3 | 2.160 hồ sơ·giờ |
| Thêm cập nhật hiệu quả mỗi phiếu | 1.200 × 60% × 1,5 | 1.080 hồ sơ·giờ |

Theo thứ tự phân rã này:

- Sản lượng đóng góp +480 hồ sơ·giờ.
- Mức sử dụng thấp hơn đóng góp -720 hồ sơ·giờ.
- Hiệu quả trên mỗi phiếu thấp hơn đóng góp -1.080 hồ sơ·giờ.
- Tổng thay đổi là -1.320 hồ sơ·giờ/tháng.

Vì các thừa số tương tác với nhau, đổi thứ tự phân rã có thể đổi phần đóng góp của từng yếu tố. Cần công khai thứ tự và dùng nhất quán; không trình bày những phần này như bằng chứng nhân quả độc lập.

Cầu nối giúp phân biệt đòn bẩy BA có thể tác động: giảm đi vòng quy trình, làm rõ hướng dẫn, sửa lỗi định tuyến hoặc tháo nút thắt phê duyệt.

## 6. Lập kịch bản có điều kiện thay vì một con số chắc chắn

Khi chưa biết mức sử dụng có phục hồi hay không, lập các kịch bản cho cùng một kỳ và cùng phạm vi. Dưới đây là kịch bản cho một tháng còn lại, với 1.200 phiếu đủ điều kiện:

| Kịch bản | Tỷ lệ sử dụng thực chất | Chờ giảm mỗi phiếu sử dụng thực chất | Tổng chờ giảm/tháng | Điều kiện cần theo dõi |
|---|---:|---:|---:|---|
| Bất lợi | 50% | 1 giờ | 600 hồ sơ·giờ | Nhiều đơn vị tiếp tục dùng kênh cũ; hàng chờ chưa được xử lý |
| Cơ sở | 60% | 1,5 giờ | 1.080 hồ sơ·giờ | Giữ mức vận hành đã dùng trong dự báo cập nhật |
| Cải thiện | 75% | 2 giờ | 1.800 hồ sơ·giờ | Có hành động giảm đi vòng và kiểm tra được năng lực cấp duyệt |

Đây là các tổ hợp giả định, không phải khoảng tin cậy thống kê hay các kết quả có xác suất bằng nhau. Không lấy trung bình ba dòng để tạo “dự báo kỳ vọng” khi chưa có cơ sở gán xác suất.

Kịch bản cải thiện phải gắn với hành động và bằng chứng dẫn đường:

- Vận hành bổ sung hướng dẫn ngay tại bước trả lại chứng từ.
- Chủ quy trình rà soát năng lực và phân công cấp duyệt theo đúng thẩm quyền.
- BA phân tích nhật ký để tìm đơn vị bỏ dở hoặc đi vòng.
- Nhóm triển khai xác minh lỗi định tuyến và kiểm thử lại điều kiện biên.
- Chủ sở hữu lợi ích đánh giá lại khi đủ dữ liệu của kỳ đã thống nhất.

Nếu hành động cần thêm chi phí, tách chi phí đó khỏi lợi ích gộp. Chỉ tính lợi ích ròng bằng tiền khi các cấu phần đã được quy đổi hợp lệ về cùng đơn vị, cùng kỳ và không tính trùng.

## 7. Quy trình cập nhật do BA điều phối

### Bước 1: Chốt ngày và phiên bản dữ liệu

Ghi ngày chốt, kỳ đo, quần thể, quy tắc loại trừ, nguồn dữ liệu và phiên bản cách tính. Lưu kết quả gốc để có thể tái hiện.

Đối với thời gian chờ, xử lý rõ hồ sơ chưa có quyết định: báo riêng tuổi hàng chờ hoặc dùng phương pháp theo dõi phù hợp. Không lặng lẽ loại toàn bộ hồ sơ mở rồi kết luận thời gian chờ đã giảm.

### Bước 2: Kiểm tra tín hiệu có bền vững không

So sánh nhiều kỳ phù hợp với chu kỳ kinh doanh, xem quy mô mẫu và tách nhóm trước khi thay giả định. Một tuần nghỉ lễ hoặc một đợt nhập dữ liệu bù có thể tạo biến động tạm thời.

Không có một số kỳ tối thiểu chung cho mọi bài toán. Với thay đổi rủi ro cao, cần thận trọng hơn; khi chưa đủ bằng chứng, giữ dự báo cơ sở và mở rộng kịch bản bất định.

### Bước 3: Xác minh giả định với người sở hữu

Đối chiếu sản lượng với vận hành, hành vi sử dụng với nhật ký và quan sát quy trình, chi phí với người quản lý ngân sách. Làm rõ yếu tố nào là dữ kiện, yếu tố nào là giả định và yếu tố nào là quyết định chưa được duyệt.

Không ghi lợi ích của một thay đổi đang được đề xuất như thể nó đã triển khai.

### Bước 4: Tính lại phần còn lại và kiểm tra chéo

Tính theo nhóm nếu cần, đối chiếu tổng với chỉ số bình quân có trọng số, kiểm tra đơn vị và tránh cộng trùng. Nếu chờ giảm nhưng tỷ lệ sai cấp tăng, phải báo cả hai thay vì chỉ chọn chỉ số đẹp.

Với nguồn dữ liệu giao dịch, đối soát số lượng phiếu duy nhất giữa báo cáo và hệ thống nguồn trước khi tin vào tổng lợi ích.

### Bước 5: Đề xuất quyết định và chủ sở hữu

| Vai trò | Trách nhiệm chính |
|---|---|
| BA | Làm rõ cách đo, phân tích sai lệch, lập kịch bản và giữ truy vết yêu cầu với lợi ích |
| Chủ quy trình/vận hành | Xác nhận cách làm thực tế, năng lực xử lý và hành động cải thiện |
| Chủ sở hữu lợi ích | Chịu trách nhiệm về giả định nghiệp vụ, mức dự báo và kế hoạch hiện thực hóa |
| Tài chính hoặc người phụ trách ngân sách | Kiểm tra quy đổi tiền, chi phí tăng thêm và tránh ghi nhận tiết kiệm không có thực |
| Người có thẩm quyền đầu tư/thay đổi | Quyết định tiếp tục, điều chỉnh phạm vi, cấp nguồn lực hoặc dừng theo cơ chế quản trị |

BA không tự thay mục tiêu đầu tư và không tự phê duyệt khoản tiết kiệm ngân sách.

### Bước 6: Ghi quyết định và ngày xem lại

Bản cập nhật cần đủ ngắn để ra quyết định, đủ chi tiết để kiểm tra:

~~~text
Mã lợi ích: BEN-APPROVAL-WAIT
Phiên bản dự báo: F02
Ngày chốt: cuối tháng 3 của năm kế hoạch
Phạm vi: phiếu có số tiền hợp lệ, đủ chứng từ
Đơn vị: hồ sơ·giờ chờ giảm
Bản gốc F01: 28.800 cho cả năm
Đã ghi nhận đến ngày chốt: 6.000, theo phương pháp đã thống nhất
Dự báo phần còn lại: 9.720
Dự báo cả năm F02: 15.720
Giả định thay đổi: sản lượng 1.200/tháng; sử dụng thực chất 60%;
                  chờ giảm 1,5 giờ/phiếu sử dụng thực chất
Rủi ro: tải cấp duyệt; hành vi đi vòng; cơ cấu hồ sơ thay đổi
Hành động: chỉ định người phụ trách và hạn hoàn thành cụ thể
Phê duyệt dự báo: ghi người xác nhận và ngày xác nhận
Xem lại: cuối kỳ đo tiếp theo hoặc khi có thay đổi trọng yếu
~~~

Ngày xem lại không chỉ để “họp báo cáo”. Cần chỉ rõ bằng chứng nào sẽ làm tăng, giảm hoặc giữ nguyên từng giả định.

## 8. Khi nào nên cập nhật sớm?

Có thể thống nhất ngưỡng kích hoạt trong kế hoạch quản lý lợi ích, ví dụ:

- Tỷ lệ sử dụng thực chất thấp hơn giả định cơ sở ít nhất 10 điểm phần trăm trong hai kỳ đo liên tiếp.
- Sản lượng hoặc cơ cấu hồ sơ thay đổi đủ lớn để làm lệch dự báo vượt ngưỡng quản trị.
- Lùi ngày triển khai hoặc thay đổi năng lực làm giảm số kỳ còn có thể tạo lợi ích.
- Thay đổi quy trình làm cách đo cũ không còn so sánh được.
- Phát hiện lỗi dữ liệu có thể thay đổi quyết định.

Các ngưỡng trên chỉ là ví dụ thiết kế, không phải tiêu chuẩn bắt buộc. “Giảm 10 điểm phần trăm” khác “giảm 10%”: từ 80% xuống 70% là giảm 10 điểm phần trăm, tương đương giảm 12,5% tương đối.

Riêng lỗi định tuyến hoặc vượt cổng kiểm tra bắt buộc cần được xử lý theo mức rủi ro của lỗi; không chờ đủ hai kỳ chỉ vì đó là ngưỡng cập nhật dự báo lợi ích.

## 9. Bài thực hành

### Đề bài

Tiếp tục dùng quy tắc duyệt phiếu ở mục 4.1. Không thay đổi thứ tự kiểm tra hoặc ngưỡng duyệt.

Một bản cập nhật khác có các giả định cho sáu tháng còn lại:

- Có 900 phiếu đủ điều kiện mỗi tháng.
- 70% thực sự đi qua luồng mới, có nhật ký đủ và không đi vòng.
- Chờ trung bình ở nhóm sử dụng thực chất là 6 giờ; nhóm còn lại là 8 giờ.
- Giảm được 3 phút thao tác trên mỗi phiếu sử dụng thực chất.
- Tỷ lệ sai cấp ở nhóm sử dụng thực chất dự kiến 1,5%; nhóm còn lại 5%.
- Mức so sánh là 8 giờ chờ và 5% sai cấp cho cùng phạm vi.
- Lợi ích chờ giảm đã ghi nhận trước sáu tháng còn lại là 6.000 hồ sơ·giờ.
- Chưa có quyết định giảm nhân sự, giảm thuê ngoài hoặc cắt ngân sách.

Yêu cầu:

1. Tính lợi ích tháng về chờ, giờ công và sai cấp được tránh.
2. Tính chờ bình quân và tỷ lệ sai cấp dự kiến trên toàn quần thể.
3. Tính dự báo lợi ích chờ giảm cho cả kỳ kế hoạch.
4. Nêu có thể báo cáo giờ công được giải phóng thành tiền tiết kiệm thực chi hay chưa.
5. Đề xuất hai bằng chứng cần thu thập trước kỳ cập nhật tiếp theo.
6. Nêu cách xử lý khi người dùng gửi phiếu 20.000.000 đồng nhưng thiếu chứng từ.

Hãy tự tính trước khi xem phần đối chiếu.

### Tự đối chiếu

~~~text
Phiếu sử dụng thực chất/tháng = 900 × 70% = 630

Tổng chờ giảm/tháng = 630 × (8 - 6)
                    = 1.260 hồ sơ·giờ

Giờ công được giải phóng/tháng = 630 × 3 / 60
                               = 31,5 giờ

Sai cấp được tránh/tháng = 630 × (5% - 1,5%)
                         = 22,05 phiếu theo kỳ vọng

Chờ bình quân toàn quần thể = 70% × 6 + 30% × 8
                            = 6,6 giờ

Tỷ lệ sai cấp toàn quần thể = 70% × 1,5% + 30% × 5%
                            = 2,55%

Dự báo chờ giảm cả kỳ = 6.000 + 6 × 1.260
                     = 13.560 hồ sơ·giờ
~~~

Chưa đủ căn cứ gọi 31,5 giờ/tháng là tiền tiết kiệm thực chi. Có thể báo cáo đây là năng lực được giải phóng, kèm kế hoạch sử dụng năng lực và cách kiểm chứng.

Hai bằng chứng phù hợp là tỷ lệ đi đủ quy trình từ nhật ký phiếu duy nhất và phân bố thời gian chờ theo cấp duyệt, có kiểm tra hồ sơ đang mở. Nếu nhóm dùng quy trình mới có hồ sơ dễ hơn, cần thêm dữ liệu để chuẩn hóa so sánh.

Phiếu 20.000.000 đồng có số tiền hợp lệ nhưng thiếu chứng từ phải trả lại để bổ sung trước khi chọn cấp duyệt. Chỉ sau khi đủ chứng từ mới chuyển giám đốc; không chuyển trưởng bộ phận và cũng không chuyển giám đốc ngay khi còn thiếu chứng từ.

## 10. Checklist trước khi phát hành dự báo mới

- [ ] Giữ được mục tiêu và bản dự báo gốc để đối chiếu.
- [ ] Tách phần đã ghi nhận khỏi phần còn dự báo.
- [ ] Nêu rõ quần thể, mẫu số, đơn vị, kỳ đo và ngày chốt.
- [ ] Đo sử dụng thực chất theo giao dịch, không thay bằng số tài khoản hoặc lượt đăng nhập.
- [ ] Kiểm tra cơ cấu hồ sơ, hàng chờ đang mở và yếu tố ngoài giải pháp.
- [ ] Tách thời gian chờ khỏi giờ công và tiền tiết kiệm.
- [ ] Nêu điều kiện của từng kịch bản, không gán xác suất tùy ý.
- [ ] Không sửa quy tắc bắt buộc để làm chỉ số tốt lên.
- [ ] Có chủ sở hữu giả định, quyết định, hành động và lần xem lại.
- [ ] Các tổng số có thể tính lại từ dữ liệu và công thức đã công bố.

**Điểm cốt lõi:** cập nhật dự báo là thay kỳ vọng bằng thông tin mới có căn cứ, không phải xóa dấu vết của kỳ vọng cũ. Công việc của BA là làm rõ giá trị còn có thể đạt, vì sao thay đổi và hành động nào đáng thực hiện tiếp.

