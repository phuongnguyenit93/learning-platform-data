# Đánh giá quy mô cơ hội, độ chắc chắn và thời gian cần học hỏi

> **Trọng tâm bài học:** Ước lượng giá trị của một vấn đề theo đúng phân khúc, đơn vị và kỳ đo, đồng thời chỉ rõ bằng chứng đằng sau từng giả định. **Nguyên tắc cốt lõi:** Chọn việc cần học theo khả năng thay đổi quyết định, không theo con số cơ hội lớn nhất hoặc phép thử nhanh nhất; giá trị theo kịch bản chưa phải lợi ích đã được kiểm chứng.

## Mục tiêu học tập

- Phân biệt gánh nặng hiện tại, phần có thể tác động và giá trị giảm được theo kịch bản.
- Tính quy mô cơ hội từ dưới lên, kiểm tra đơn vị và tránh đếm trùng tiếp nhận hoặc lợi ích.
- Phân tích độ nhạy để xác định giả định có khả năng đảo chiều quyết định.
- Đánh giá độ chắc chắn theo từng giả định, dựa vào nguồn và giới hạn của bằng chứng.
- Lập lịch học hỏi có quan hệ phụ thuộc, điều kiện đủ bằng chứng và nhánh xử lý khi dữ liệu chưa đạt.

Một cơ hội sản phẩm có thể nghe rất hấp dẫn: nhiều người phàn nàn, công việc hiện tại tốn thời gian, thị trường có vẻ lớn. Nhưng để quyết định nên khám phá gì tiếp theo, Product Manager cần trả lời ba câu hỏi khác nhau:

1. **Quy mô:** Nếu vấn đề được giải quyết tốt, giá trị có thể tạo ra lớn đến đâu?
2. **Độ chắc chắn:** Những gì ta đang tin dựa trên bằng chứng nào, và điều gì vẫn có thể sai?
3. **Thời gian học hỏi:** Mất bao lâu để có bằng chứng đủ thay đổi một quyết định?

Ba câu trả lời phải được đặt cạnh nhau. Cơ hội lớn nhất trên giấy chưa chắc đáng nghiên cứu ngay nếu giả định cốt lõi chưa thể kiểm chứng. Ngược lại, một cơ hội nhỏ nhưng đo được nhanh không tự động đáng ưu tiên nếu không góp phần vào kết quả sản phẩm.

Trong quản lý sản phẩm, đánh giá này nối bước xác định vấn đề với kiểm chứng giả thuyết, định vị, ưu tiên và lập lộ trình. Mục tiêu không phải dự đoán chính xác tương lai mà là **chọn khoản đầu tư học hỏi tiếp theo có lý do và giới hạn rõ ràng**.

## 1. Định nghĩa cơ hội trước khi ước lượng

### 1.1. Cơ hội là khoảng cách giá trị, không phải danh sách tính năng

Một phát biểu cơ hội nên nêu rõ:

- **Ai:** phân khúc người dùng và đơn vị được tính.
- **Trong hoàn cảnh nào:** công việc, thời điểm hoặc sự kiện phát sinh vấn đề.
- **Vấn đề gì:** khó khăn hiện tại, không lồng sẵn giải pháp.
- **Hệ quả:** thời gian mất đi, sai sót, chi phí, rủi ro hoặc kết quả không đạt được.
- **Kết quả mong muốn:** thay đổi có thể quan sát nếu vấn đề được giảm bớt.

Ví dụ, thay vì nói “cần làm trang theo dõi đơn hàng thông minh”, hãy viết:

> Với cửa hàng đang dùng nền tảng quản lý bán hàng, việc xác định trạng thái một số đơn cần xử lý đang buộc nhân viên chuyển qua nhiều nơi kiểm tra. Cơ hội là giảm thời gian tìm trạng thái mà không làm tăng số quyết định xử lý sai.

Câu này cho phép khám phá nhiều hướng xử lý. Nếu ngay từ đầu coi trang theo dõi là cơ hội, nhóm rất dễ ước lượng mức sử dụng tính năng thay vì giá trị của vấn đề.

### 1.2. Khóa đơn vị và phạm vi

Trước mỗi phép tính, ghi một dòng phạm vi:

```text
Phân khúc: cửa hàng đang hoạt động trên nền tảng
Đơn vị người dùng: cửa hàng, không phải tài khoản nhân viên
Kỳ đo: một tháng 30 ngày
Phạm vi vấn đề: thời gian tìm trạng thái đơn cần xử lý
Kết quả chính: số phút tìm kiếm giảm mỗi tháng
Chỉ số bảo vệ: tỷ lệ xử lý sai không tăng
```

Không cộng số liệu theo tuần với số liệu theo tháng nếu chưa quy đổi; không nhân số cửa hàng với tần suất tính trên từng nhân viên. Nếu một cửa hàng có nhiều nhân viên, phải đo tổng thời gian ở cấp cửa hàng hoặc đưa số nhân viên vào công thức một cách tường minh, không tính hai lần.

## 2. Ước lượng quy mô từ dưới lên

### 2.1. Tách độ lớn của vấn đề khỏi giá trị có thể thu được

Một mô hình khởi đầu cho bài toán tiết kiệm thời gian:

```text
Gánh nặng hiện tại
  = Số đơn vị bị ảnh hưởng
  × Số lần vấn đề xảy ra trên mỗi đơn vị trong một kỳ
  × Thiệt hại trung bình trên mỗi lần

Phần gánh nặng thuộc phạm vi có thể tác động
  = Gánh nặng hiện tại × Tỷ lệ thuộc phạm vi có thể tác động

Giá trị giảm được theo kịch bản
  = Phần gánh nặng thuộc phạm vi có thể tác động
  × Tỷ lệ cải thiện giả định
```

Các tầng này trả lời những câu hỏi khác nhau:

| Tầng | Câu hỏi | Không được diễn giải thành |
|---|---|---|
| Gánh nặng hiện tại | Vấn đề đang gây tổn thất bao nhiêu? | Lợi ích chắc chắn khi xây sản phẩm |
| Phần có thể tác động | Bao nhiêu tổn thất nằm trong phạm vi nhóm xử lý được? | Mọi người đều sẽ dùng giải pháp |
| Giá trị theo kịch bản | Với mức cải thiện giả định, kết quả có thể là bao nhiêu? | Cam kết doanh thu hoặc cam kết lộ trình |

Tỷ lệ thuộc phạm vi có thể tác động có thể loại trừ những trường hợp do đối tác bên ngoài, dữ liệu chưa có quyền truy cập hoặc một quy trình khác gây ra. Tỷ lệ cải thiện là giả định về kết quả tương lai, không phải số đo của hiện trạng.

Nếu cần mô hình hóa mức tiếp nhận giải pháp, có thể tách tiếp:

```text
Giá trị giảm được
  = Gánh nặng hiện tại
  × Tỷ lệ thuộc phạm vi có thể tác động
  × Tỷ lệ tiếp nhận
  × Mức giảm gánh nặng ở nhóm tiếp nhận
```

Không vừa đưa tỷ lệ tiếp nhận riêng vừa dùng một tỷ lệ cải thiện đã bao gồm tiếp nhận. Ở giai đoạn chưa có giải pháp, nên trình bày gánh nặng và phần có thể tác động trước; mọi tỷ lệ tiếp nhận, hiệu quả giải pháp đều phải được gắn nhãn giả định.

### 2.2. Ví dụ tính xuyên suốt

Toàn bộ dữ kiện dưới đây là **tình huống minh họa giả định**, không phải số liệu thị trường hay kết quả nghiên cứu thực tế.

Một nhóm sản phẩm đang xem xét cơ hội giảm thời gian tìm trạng thái đơn hàng. Nhóm lập bản ước lượng ban đầu cho một tháng 30 ngày:

| Biến | Giá trị dùng để tính | Tình trạng bằng chứng giả định |
|---|---:|---|
| Cửa hàng hoạt động trong tháng | 10.000 cửa hàng | Có thể lấy từ dữ liệu hệ thống, cần thống nhất định nghĩa hoạt động |
| Tỷ lệ cửa hàng gặp vấn đề | 24% | Ước lượng ban đầu, chưa có mẫu đại diện |
| Tần suất ở cửa hàng bị ảnh hưởng | 3,2 lần/cửa hàng/tháng | Ước lượng ban đầu, cần nhật ký công việc |
| Thời gian mất trung bình | 9 phút/lần | Quan sát sơ bộ, chưa phủ đủ trường hợp |
| Tỷ lệ gánh nặng có thể tác động | 75% | Giả định về phạm vi, chưa kiểm tra đầy đủ nguyên nhân |
| Tỷ lệ cải thiện tổng thể trong phần đó | 40% | Giả định kịch bản, chưa có giải pháp được kiểm chứng |

Tính lần lượt:

```text
Số cửa hàng bị ảnh hưởng
  = 10.000 × 24% = 2.400 cửa hàng

Gánh nặng hiện tại
  = 2.400 × 3,2 × 9 = 69.120 phút/tháng
  = 1.152 giờ/tháng

Phần gánh nặng có thể tác động
  = 69.120 × 75% = 51.840 phút/tháng
  = 864 giờ/tháng

Giá trị giảm được theo kịch bản
  = 51.840 × 40% = 20.736 phút/tháng
  = 345,6 giờ/tháng
```

Cách trình bày phù hợp: “Theo các giả định hiện tại, cơ hội có thể giảm khoảng **346 giờ làm việc mỗi tháng** trên toàn bộ phân khúc đang xét.”

Cách trình bày sai: “Tính năng này chắc chắn tiết kiệm 346 giờ mỗi tháng.” Ta chưa biết tỷ lệ gặp vấn đề có đúng không, những phút mất đi có tránh được không, và một giải pháp cụ thể có tạo ra mức cải thiện đó không.

Giá trị tổng cũng cần được nhìn ở cấp người dùng. Trong kịch bản trên, gánh nặng hiện tại của một cửa hàng bị ảnh hưởng là `3,2 × 9 = 28,8 phút/tháng`; phần giảm được bình quân là `28,8 × 75% × 40% = 8,64 phút/tháng`. Tổng quy mô lớn không có nghĩa mỗi cửa hàng nhận được giá trị lớn. Chênh lệch giữa các nhóm cửa hàng có thể quyết định cách định vị và phân khúc ưu tiên.

### 2.3. Chọn thước đo theo loại giá trị

Không phải cơ hội nào cũng nên quy thành thời gian:

| Loại vấn đề | Thước đo gần với giá trị | Câu hỏi cần kiểm chứng |
|---|---|---|
| Công việc lặp lại mất thời gian | Phút thao tác tránh được/kỳ | Thời gian thực sự được giải phóng hay chuyển sang bước khác? |
| Người dùng không hoàn thành tác vụ | Tác vụ hoàn thành thêm/kỳ | Hoàn thành nhiều hơn có đem lại kết quả có ích không? |
| Sai sót cần xử lý lại | Số lỗi hoặc chi phí xử lý lại tránh được/kỳ | Có tạo lỗi mới ở bước sau không? |
| Chậm đạt kết quả ban đầu | Thời gian đến kết quả đầu tiên | Kết quả đó có chất lượng và duy trì được không? |
| Rời bỏ sản phẩm | Số tài khoản duy trì thêm trong một kỳ xác định | Vấn đề này có thật sự góp phần làm họ rời bỏ không? |

Để so sánh các cơ hội khác đơn vị, cần một cầu nối được nêu rõ, ví dụ chi phí thực tế hoặc đóng góp vào cùng một kết quả kinh doanh. Không cộng trực tiếp “giờ tiết kiệm”, “lỗi tránh được” và “người dùng giữ lại” thành một tổng giá trị.

Nếu quy thời gian thành tiền, kết quả chỉ là giá trị theo giả định chi phí thời gian. Nó không tự động trở thành doanh thu, tiền tiết kiệm thực nhận hay mức sẵn lòng trả. Một cửa hàng tiết kiệm vài phút nhưng không giảm chi phí nhân sự có thể nhận giá trị tiện lợi, chứ không thu về số tiền tương ứng.

### 2.4. Phân biệt quy mô cơ hội với quy mô thị trường

Quy mô thị trường trả lời một câu hỏi rộng về tổng khách hàng hoặc chi tiêu có thể phục vụ. Quy mô cơ hội cụ thể trả lời mức giá trị của một vấn đề, trong phân khúc và kỳ đo xác định.

Ước lượng từ trên xuống có thể dùng để kiểm tra giới hạn hợp lý, nhưng câu “ngành này có doanh thu rất lớn, chỉ cần chiếm một phần nhỏ” không chứng minh vấn đề đủ đau, người dùng có thể tiếp cận được, hoặc sản phẩm có quyền thắng.

Với cơ hội phục vụ người dùng chưa có trong hệ thống, cần tách riêng quy mô nhóm mục tiêu, khả năng tiếp cận và khả năng chuyển đổi. Không lấy tổng số khách hàng tiềm năng rồi giả định toàn bộ đều gặp cùng một vấn đề và sẵn sàng đổi cách làm.

## 3. Biểu diễn bất định thay vì che nó bằng một con số

### 3.1. Dùng khoảng và kịch bản có ý nghĩa

Với ví dụ đơn hàng, giữ số cửa hàng hoạt động ở mức 10.000 để minh họa; các biến còn lại có ba kịch bản:

| Biến | Kịch bản thấp | Kịch bản cơ sở | Kịch bản cao |
|---|---:|---:|---:|
| Tỷ lệ gặp vấn đề | 15% | 24% | 35% |
| Tần suất mỗi tháng | 2 | 3,2 | 5 |
| Phút mất mỗi lần | 6 | 9 | 12 |
| Tỷ lệ gánh nặng có thể tác động | 50% | 75% | 85% |
| Tỷ lệ cải thiện tổng thể | 25% | 40% | 50% |
| Phút giảm được mỗi tháng | 2.250 | 20.736 | 89.250 |
| Giờ giảm được mỗi tháng | 37,5 | 345,6 | 1.487,5 |

Khoảng rất rộng là một phát hiện hữu ích: quyết định đang nhạy với những giả định chưa được kiểm chứng. Không nên lấy số cơ sở rồi thêm hai chữ số thập phân để tạo cảm giác chính xác.

Đây là **ba kịch bản minh họa**, không phải khoảng tin cậy thống kê, cũng không hàm ý các kịch bản có xác suất bằng nhau. Kịch bản cao ghép nhiều điều kiện thuận lợi, nên không được gọi là dự báo có khả năng cao nhất.

Các biến có thể liên quan nhau. Ví dụ, nhóm có nhiều sự cố hơn có thể xử lý mỗi sự cố nhanh hơn vì đã quen. Nhân tất cả cận trên mà không kiểm tra mối liên hệ có thể phóng đại cơ hội. Khi có dữ liệu theo phân khúc, nên tính giá trị cho từng phân khúc rồi cộng các nhóm không trùng nhau, thay vì nhân những trung bình không tương thích.

### 3.2. Kiểm tra độ nhạy gắn với quyết định

Hãy hỏi: “Nếu biến này thay đổi trong khoảng hợp lý, lựa chọn tiếp theo có đổi không?”

Giữ các biến khác ở kịch bản cơ sở và chỉ thay tỷ lệ gặp vấn đề:

```text
Ở mức 15%:
10.000 × 15% × 3,2 × 9 × 75% × 40%
  = 12.960 phút = 216 giờ/tháng

Ở mức 35%:
10.000 × 35% × 3,2 × 9 × 75% × 40%
  = 30.240 phút = 504 giờ/tháng
```

Giả sử nhóm đặt một **ngưỡng nội bộ minh họa**: chỉ đầu tư khám phá giải pháp sâu hơn nếu phần giảm được có triển vọng đạt 300 giờ/tháng, trong khi các điều kiện khác vẫn chấp nhận được. Khoảng 216–504 giờ đi qua ngưỡng này, nên tỷ lệ gặp vấn đề là biến đáng kiểm chứng.

Có thể tính ngược ngưỡng tỷ lệ gặp vấn đề, với điều kiện giữ nguyên các giả định còn lại:

```text
Tỷ lệ tối thiểu
  = (300 × 60) / (10.000 × 3,2 × 9 × 75% × 40%)
  ≈ 20,8%
```

Kết quả không nói “chỉ cần tỷ lệ trên 20,8% là nên xây”. Nó nói: dưới các giả định đang dùng, tỷ lệ này là một ranh giới có ích để thiết kế việc học tiếp. Nếu mức cải thiện 40% không thực tế, ranh giới phải được tính lại.

## 4. Đánh giá độ chắc chắn theo từng giả định

### 4.1. Không gom mọi thứ thành một nhãn “đã xác thực”

Nhóm có thể rất chắc về số tài khoản hoạt động nhưng rất ít chắc về nguyên nhân khiến người dùng mất thời gian. Một số cuộc phỏng vấn tốt có thể giúp hiểu cơ chế của vấn đề, nhưng chưa đủ để ước lượng tỷ lệ phổ biến trong toàn bộ tập người dùng.

Hãy tách ít nhất các câu hỏi sau:

- **Tồn tại:** vấn đề có thật trong bối cảnh cụ thể không?
- **Phổ biến:** có bao nhiêu đơn vị gặp nó trong kỳ đo?
- **Mức độ:** mỗi lần gây hệ quả lớn đến đâu, phân bố ra sao?
- **Khả năng tác động:** phần nào nằm trong tầm kiểm soát của sản phẩm?
- **Hành vi:** người dùng có thay đổi cách làm và duy trì thay đổi không?
- **Giá trị kinh doanh:** cải thiện cho người dùng có nối được với mục tiêu sản phẩm không?

Một giải pháp còn cần được xem xét về khả năng thực hiện và vận hành. Tuy nhiên, bằng chứng “làm được về kỹ thuật” không thay thế bằng chứng “đáng làm đối với người dùng”.

### 4.2. Lập sổ giả định và bằng chứng

Với mỗi biến quan trọng, ghi tối thiểu:

| Trường | Nội dung cần ghi |
|---|---|
| Phát biểu giả định | Một câu có thể bị bác bỏ, gắn với phân khúc và kỳ đo |
| Vai trò trong quyết định | Nếu sai, quy mô hoặc lựa chọn thay đổi thế nào? |
| Bằng chứng hiện có | Nguồn, thời điểm, cách lấy mẫu, định nghĩa đo |
| Giới hạn | Thiên lệch chọn mẫu, thiếu sự kiện, tự khai, dữ liệu cũ, yếu tố gây nhiễu |
| Mức chắc chắn hiện tại | Thấp/vừa/cao kèm lý do, không chỉ gắn nhãn |
| Bằng chứng còn cần | Quan sát nào đủ để giữ, sửa hoặc bác bỏ giả định? |

Ví dụ một dòng sổ giả định:

> **Giả định:** ít nhất khoảng một phần năm cửa hàng hoạt động gặp việc tìm trạng thái đơn trong tháng. **Bằng chứng hiện tại:** các trao đổi định tính cho thấy vấn đề có thật, nhưng người tham gia được tuyển qua nhóm hỗ trợ nên dễ thiên về người có sự cố. **Độ chắc chắn:** thấp đối với tỷ lệ phổ biến. **Việc cần học:** lấy mẫu từ tập cửa hàng hoạt động, không chỉ người từng liên hệ hỗ trợ; thống nhất sự kiện được tính là một lần gặp vấn đề.

Đừng ghi “độ chắc chắn 80%” chỉ vì nhóm thấy khá tự tin. Nếu cần xác suất cho một mô hình quyết định, hãy nêu đó là ước lượng chủ quan, giải thích cách hình thành và kiểm tra quyết định ở các xác suất khác. Điểm tự tin từ một thang chấm nội bộ không tự động là xác suất đúng.

### 4.3. Đánh giá sự phù hợp của bằng chứng với câu hỏi

Không có một loại bằng chứng tốt nhất cho mọi giả định:

| Câu hỏi | Cách thu thập có thể phù hợp | Giới hạn cần chú ý |
|---|---|---|
| Người dùng làm gì, vì sao khó? | Quan sát tác vụ, phỏng vấn về sự việc đã xảy ra | Mẫu nhỏ không cho biết tỷ lệ phổ biến |
| Vấn đề xảy ra bao nhiêu? | Nhật ký tác vụ, dữ liệu sự kiện, khảo sát mẫu phù hợp | Dữ liệu chỉ tốt khi định nghĩa và ghi nhận đúng |
| Có tác động được nguyên nhân không? | Đối chiếu sự cố với luồng dữ liệu và quy trình | Có thể bỏ sót nguyên nhân ngoài sản phẩm |
| Người dùng có chấp nhận cách làm mới? | Thử quy trình hỗ trợ thủ công hoặc mẫu thử có tác vụ rõ | Hành vi trong thử nghiệm có thể khác dùng thật |
| Kết quả có được cải thiện do thay đổi không? | So sánh có đối chứng phù hợp, hoặc thiết kế kiểm tra nguyên nhân khác | Trước–sau đơn thuần dễ lẫn mùa vụ và thay đổi khác |

Cần phân biệt **thiếu dữ liệu** với **dữ liệu phủ định giả định**. Không quan sát thấy vấn đề trong một bộ log chưa ghi được hành vi đó không phải bằng chứng vấn đề không tồn tại. Ngược lại, không nên tiếp tục gọi một giả định là “chưa chắc” để né dữ liệu đáng tin đang phủ định nó.

### 4.4. Chọn bất định nguy hiểm nhất, không chỉ dễ đo nhất

Một bất định đáng ưu tiên học khi thỏa nhiều điều kiện:

- Nó có thể khiến nhóm đổi quyết định.
- Nhóm hiện có ít bằng chứng phù hợp.
- Đặt cược sai sẽ tốn nhiều thời gian, chi phí hoặc gây hại.
- Có thể thu bằng chứng có ích trong điều kiện hiện tại.

Trong ví dụ đơn hàng, nếu hầu hết thời gian mất đi do đối tác chưa cung cấp dữ liệu, đo thật chính xác số lần bấm vào màn hình có thể không giải quyết điều quan trọng nhất. Cần học khả năng tác động trước khi đầu tư một màn hình mới.

## 5. Ước lượng thời gian đến bằng chứng hữu ích

### 5.1. Thời gian học hỏi không phải thời gian làm tính năng

**Thời gian học hỏi** là thời gian lịch từ lúc bắt đầu đến khi nhóm có bằng chứng đủ dùng để ra quyết định đã xác định. Nó không phải chỉ số giờ thực hiện một khảo sát hay thời gian viết một mẫu thử.

Một kế hoạch học thường gồm:

```mermaid
flowchart TD
    A["Chốt quyết định, định nghĩa và ngưỡng"] --> B["Tuyển người đúng phân khúc"]
    A --> C["Chuẩn bị cách đo và quyền truy cập"]
    B --> D["Thu thập đủ cơ hội quan sát"]
    C --> D
    D --> E{"Chất lượng và độ phủ đủ dùng?"}
    E -->|Chưa đủ| F["Sửa cách đo hoặc điều chỉnh kế hoạch học"]
    F --> D
    E -->|Đủ| G["Phân tích quy mô và bất định"]
    G --> H["Ra quyết định và ghi giới hạn kết luận"]
```

Hai nhánh tuyển người và chuẩn bị đo chỉ chạy song song khi có nguồn lực riêng; thu thập phải chờ cả hai nhánh sẵn sàng. Nhánh sửa kế hoạch phải đi kèm kiểm tra giới hạn đầu tư, không phải vòng lặp nghiên cứu vô hạn. Thời gian lịch phải dựa trên các quan hệ phụ thuộc và đường găng, không cộng máy móc toàn bộ công sức. Khi lập kế hoạch một vòng nghiên cứu, cần dành thời gian cho cả chuẩn bị lẫn phân tích; xem [GOV.UK: Plan a round of user research](https://www.gov.uk/service-manual/user-research/plan-round-of-user-research).

Ví dụ lịch minh họa theo ngày làm việc:

| Việc | Thời lượng | Quan hệ phụ thuộc |
|---|---:|---|
| Chốt định nghĩa sự cố và quyết định cần đưa ra | 1 ngày | Bắt đầu trước |
| Tuyển cửa hàng tham gia | 4 ngày | Sau khi chốt định nghĩa |
| Chuẩn bị nhật ký và kiểm tra ghi nhận | 2 ngày | Chạy song song với tuyển |
| Quan sát một chu kỳ tác vụ | 5 ngày | Khi cả tuyển và chuẩn bị đã xong |
| Phân tích và ra quyết định | 2 ngày | Sau quan sát |

Nếu mọi việc diễn ra đúng giả định, thời gian lịch là `1 + max(4, 2) + 5 + 2 = 12 ngày làm việc`, còn tổng công sức của các đầu việc là 14 ngày-người nếu mỗi đầu việc dùng một người toàn thời gian. Hai đại lượng này không được dùng thay nhau. Đội hình khác hoặc làm bán thời gian sẽ làm ước lượng công sức thay đổi.

### 5.2. Chờ sự kiện xảy ra thường là giới hạn thật

Một cơ hội liên quan đến tác vụ hằng ngày có thể cho bằng chứng nhanh. Một cơ hội liên quan đến gia hạn hợp đồng, sử dụng theo mùa hoặc sự cố hiếm có thể cần nhiều thời gian lịch dù mẫu thử được dựng rất nhanh.

Cần kiểm tra:

- Tần suất tự nhiên của hành vi và độ dài chu kỳ cần quan sát.
- Số người đủ điều kiện và tỷ lệ có thể tuyển được.
- Khả năng đo ngay, hay phải chờ bổ sung ghi nhận sự kiện.
- Thời gian để kết quả xuất hiện sau hành vi.
- Ràng buộc quyền riêng tư, chấp thuận tham gia và vận hành.
- Khoảng thời gian tối thiểu để tránh kết luận từ một thời điểm bất thường.

Không cam kết “học được trong ba ngày” chỉ vì ba ngày là đủ dựng giao diện. Cũng không đổi chỉ số mục tiêu thành chỉ số dễ đo rồi coi như đã kiểm chứng cùng một giả định.

### 5.3. Chỉ số thay thế giúp học sớm nhưng có giới hạn

Ví dụ, tỷ lệ hoàn thành tác vụ trên mẫu thử có thể cho biết người dùng hiểu luồng thao tác. Nó chưa chứng minh thời gian vận hành thật sẽ giảm trong một tháng. Ý định đăng ký dùng thử có thể cho tín hiệu quan tâm, nhưng chưa chứng minh họ tiếp nhận và duy trì cách làm mới.

Mỗi khi dùng chỉ số thay thế, ghi hai câu:

1. “Bằng chứng này giúp ta kết luận được điều gì?”
2. “Bằng chứng này chưa giúp ta kết luận điều gì?”

Một phép học nhanh vẫn có giá trị nếu nó loại được một phương án kém hoặc phát hiện lỗi trước khi đầu tư lớn. Giá trị đó không đòi hỏi phải tuyên bố toàn bộ cơ hội đã được xác thực.

## 6. Ghép quy mô, độ chắc chắn và thời gian để chọn bước tiếp theo

### 6.1. So sánh các khoản đầu tư học hỏi

Thay vì hỏi ngay “xây cơ hội nào?”, hãy hỏi “học điều gì trước để chọn đúng hơn?”. Bảng dưới là một cách xem, không phải công thức chấm điểm bắt buộc:

| Quy mô tiềm năng | Bằng chứng | Thời gian có bằng chứng hữu ích | Hướng xử lý có thể phù hợp |
|---|---|---|---|
| Lớn | Còn yếu ở giả định quyết định | Ngắn, chi phí chấp nhận được | Ưu tiên phép học hẹp để giảm bất định |
| Lớn | Còn yếu | Dài | Chia nhỏ giả định; tìm tín hiệu sớm và giới hạn mức đầu tư |
| Vừa hoặc nhỏ | Tương đối vững | Ngắn | Cân nhắc nếu phù hợp mục tiêu và chi phí cơ hội thấp |
| Nhỏ | Còn yếu | Dài | Thường nên hoãn, trừ nghĩa vụ hoặc giá trị chiến lược rõ ràng |
| Lớn | Tương đối vững | Đã đủ cho quyết định hiện tại | Chuyển sang khám phá giải pháp, không nghiên cứu vô hạn |

Mọi hướng xử lý còn phụ thuộc mức phù hợp chiến lược, các ràng buộc và tác hại có thể có. Yêu cầu bắt buộc về an toàn, quyền riêng tư hoặc tuân thủ không nên bị loại chỉ vì chưa quy đổi được thành một số điểm giá trị.

### 6.2. Giá trị của thông tin nằm ở quyết định nó có thể thay đổi

Trước một nghiên cứu, viết rõ:

> Nếu kết quả là A, ta sẽ làm gì khác so với khi kết quả là B?

Nếu cả A lẫn B đều dẫn đến cùng một hành động, nghiên cứu đó có thể chưa đáng làm lúc này, hoặc câu hỏi được đặt quá rộng.

Ví dụ quyết định minh họa:

- Nếu dữ liệu cho thấy đa số thời gian mất do nguyên nhân ngoài khả năng tác động, dừng giả thuyết cải thiện bằng luồng hiển thị hiện có và xem lại ranh giới cơ hội.
- Nếu vấn đề phổ biến nhưng tập trung ở một phân khúc, thu hẹp đối tượng thay vì dùng trung bình toàn bộ thị trường.
- Nếu các giả định quy mô vẫn hợp lý, chuyển sang kiểm chứng hướng giải pháp với khoản đầu tư nhỏ.

Có thể hiểu giá trị thông tin là khả năng tránh một quyết định sai hoặc mở ra quyết định tốt hơn, trừ chi phí nghiên cứu và chi phí chờ. Không nhất thiết phải quy tất cả thành tiền để lập luận có ích. Khi dùng mô hình số, các xác suất và kết quả giả định phải được công khai; không lấy “quy mô × điểm tự tin ÷ số ngày” làm thước đo phổ quát.

### 6.3. Định trước mức đủ để quyết định

“Cần chắc chắn hơn” không phải tiêu chí kết thúc. Một phiếu quyết định ngắn nên có:

```text
Quyết định cần đưa ra:
  Có đầu tư khám phá giải pháp giảm thời gian tìm trạng thái đơn hay không?

Giả định có thể đảo chiều quyết định:
  Tỷ lệ gặp vấn đề; phần thời gian thuộc phạm vi có thể tác động.

Bằng chứng cần thu:
  Ghi nhận tác vụ và nguyên nhân trên mẫu phù hợp, cùng định nghĩa một sự cố.

Ranh giới tham chiếu:
  Kiểm tra triển vọng đạt 300 giờ/tháng theo các giả định đã công bố.
  Đây là ngưỡng nội bộ minh họa, không phải chuẩn ngành.

Hành động sau kết quả:
  Tiếp tục khám phá giải pháp / thu hẹp phân khúc / sửa mô hình / tạm dừng.

Giới hạn đầu tư:
  Tối đa 12 ngày làm việc cho vòng học ban đầu trong lịch giả định trên.
  Nếu chưa đủ bằng chứng, nêu đúng phần chưa biết rồi quyết định có gia hạn hay không.
```

Không diễn giải một ước lượng rất sát ngưỡng thành kết luận chắc chắn. Cần xem độ bất định quanh kết quả, chất lượng mẫu và chi phí của sai lầm. Nếu bằng chứng chưa phân biệt được hai lựa chọn, có thể cần mở rộng phép học hoặc chọn hành động dễ đảo ngược hơn.

## 7. Dùng kết quả đánh giá trong quản lý sản phẩm

### Từ cơ hội đến định vị

Quy mô theo phân khúc giúp tránh một thông điệp chung chung. Nếu giá trị tập trung ở cửa hàng xử lý nhiều ngoại lệ, định vị ban đầu nên nhấn đúng công việc và nhóm đó, thay vì hứa mọi cửa hàng đều tiết kiệm nhiều thời gian.

### Từ cơ hội đến ưu tiên và lộ trình

Trên lộ trình, phân biệt cam kết tạo ra bằng chứng với cam kết phát hành. “Hoàn tất vòng kiểm chứng phạm vi vấn đề” khác “phát hành trung tâm theo dõi đơn”. Trước khi bằng chứng đủ mạnh, giữ các phương án mở và giới hạn mức đầu tư không thể thu hồi.

### Từ ra mắt đến đo lường

Sau khi có giải pháp và ra mắt, quay lại mô hình cơ hội để so sánh giả định với kết quả thực tế: bao nhiêu cửa hàng thật sự gặp vấn đề, bao nhiêu người tiếp nhận, mức giảm gánh nặng là bao nhiêu, chỉ số bảo vệ có xấu đi không. Đây là cơ sở điều chỉnh hướng phát triển, không chỉ báo cáo số lượt mở tính năng.

Một sai lệch không tự động có nghĩa giải pháp thất bại. Nó có thể đến từ ước lượng quy mô sai, tiếp cận sai phân khúc, tiếp nhận thấp, hiệu quả thấp hoặc cách đo sai. Tách các tầng giúp nhóm biết cần điều chỉnh ở đâu.

## 8. Sản phẩm mẫu: phiếu quyết định đầu tư học hỏi

### Bối cảnh và đầu vào

Tiếp nối **cùng ca đơn hàng giả định** ở mục 2, PM phải chọn giữa dựng ngay một màn hình và kiểm tra quy mô vấn đề trước. Đầu vào là 10.000 cửa hàng hoạt động/tháng, tỷ lệ gặp vấn đề 24%, tần suất 3,2 lần/tháng, 9 phút/lần, phần có thể tác động 75% và cải thiện tổng thể giả định 40%. Nhóm dùng ngưỡng nội bộ 300 giờ/tháng; lịch học ban đầu có giới hạn 12 ngày làm việc. Không có dữ liệu thực tế mới nào được ngầm thêm vào ca này.

### Đầu ra hoàn chỉnh để bàn giao

**Phiếu CH-DON-01: Giảm thời gian tìm trạng thái đơn cần xử lý**

| Trường quyết định | Nội dung đã điền |
|---|---|
| Người chịu trách nhiệm | PM chốt quyết định; người nghiên cứu phụ trách tuyển và nhật ký; người phân tích phụ trách định nghĩa, khử trùng và tính lại mô hình |
| Đơn vị và kỳ | Cửa hàng hoạt động; một tháng 30 ngày; tổng phút tìm trạng thái ở cấp cửa hàng |
| Ước lượng hiện tại | Gánh nặng 1.152 giờ; phần tác động được 864 giờ; giá trị theo kịch bản 345,6 giờ/tháng, không phải cam kết tiết kiệm |
| Bất định ưu tiên | Tỷ lệ phổ biến và phần thời gian thực sự thuộc khả năng tác động; chưa kiểm chứng hiệu quả 40% |
| Lý do chưa dựng màn hình | Chỉ thay tỷ lệ phổ biến 15%–35% đã làm giá trị đổi từ 216 đến 504 giờ/tháng, đi qua ngưỡng 300 |
| Việc học được chọn | Tuyển từ tập cửa hàng hoạt động, phân tầng theo quy mô xử lý đơn; ghi nhận tác vụ và phân loại nguyên nhân, không chỉ lấy người từng phàn nàn |
| Dữ liệu cần bàn giao | Mã cửa hàng ẩn danh, phân tầng, kỳ đủ điều kiện, mức đầy đủ ghi nhận, số sự cố hợp lệ, tổng phút mất, phút thuộc phạm vi tác động và lý do phân loại |
| Lịch và điều kiện | 1 ngày chốt định nghĩa; tuyển 4 ngày song song chuẩn bị 2 ngày; quan sát 5 ngày; phân tích 2 ngày. Tổng 12 ngày nếu đủ nguồn lực và có dữ liệu đủ kỳ như điều kiện bên dưới |
| Giới hạn quyền riêng tư | Chỉ thu trường cần cho phép tính; không chép thông tin người mua trong đơn hàng; xin chấp thuận phù hợp và giới hạn người truy cập dữ liệu gốc |
| Quyết định ngay lúc bàn giao | Chọn vòng học có giới hạn, chưa cam kết xây giao diện hay đưa lợi ích 346 giờ vào lời hứa ra mắt |

**Điều kiện về kỳ đo:** Năm ngày nhật ký giúp kiểm tra tác vụ và cơ chế mất thời gian, không tự xác định tỷ lệ cửa hàng gặp vấn đề trong một tháng. Lịch 12 ngày chỉ đủ cho quyết định quy mô tháng nếu đã có dữ liệu lịch sử đủ 30 ngày, đúng định nghĩa và có thể đối chiếu. Nếu không có, nhóm phải sửa lịch hoặc ghi rõ vòng này chỉ học về cơ chế; không nhân tỷ lệ gặp vấn đề trong năm ngày lên thành tỷ lệ tháng.

**Quy tắc ra quyết định sau vòng học:** Các khoảng dưới đây là khoảng kịch bản có cơ sở từ bằng chứng, không tự gọi là khoảng tin cậy thống kê. Khi tính lại phải cập nhật đồng thời các giả định có liên quan, không chỉ giữ tỷ lệ cải thiện thuận lợi.

| Điều kiện quan sát và mô hình sau cập nhật | Hành động của PM | Giới hạn kết luận |
|---|---|---|
| Bằng chứng phù hợp, khoảng kịch bản còn hợp lý đều đạt từ 300 giờ/tháng, chưa phát hiện trở ngại nghiêm trọng về xử lý sai | Chuyển sang khám phá nhiều hướng giải pháp với mức đầu tư nhỏ; kiểm chứng tiếp nhận và hiệu quả | Chỉ đủ lý do đi tiếp, chưa xác thực mức cải thiện 40% hoặc an toàn của một giải pháp chưa có |
| Bằng chứng phù hợp, ngay cả kịch bản cao còn có cơ sở cũng dưới 300 giờ/tháng | Tạm dừng đầu tư giải pháp cho phạm vi này; xem có phân khúc riêng đáng đánh giá không | Không kết luận vấn đề không tồn tại; chỉ kết luận chưa đạt ngưỡng đầu tư đang dùng |
| Khoảng còn đi qua 300 giờ/tháng | Chỉ đề xuất vòng học hẹp có câu hỏi phân biệt rõ và giới hạn mới, hoặc chọn hoãn nếu chi phí chờ lớn | Không dùng điểm cơ sở sát ngưỡng để ép thành kết luận chắc chắn |
| Mẫu chỉ gồm người từng liên hệ hỗ trợ, thiếu dữ liệu đủ kỳ, hoặc nhiều dòng không rõ có ghi nhận đầy đủ hay không | Đánh dấu chưa kết luận, sửa cách lấy mẫu/ghi nhận trước khi suy rộng | Thiếu ghi nhận không được biến thành không gặp vấn đề |

**Nghiệm thu phiếu theo Given–When–Then:**

- **Cho trước** cùng bộ giả định đầu vào, **khi** người phân tích tính lại, **thì** tái tạo được ba tầng 1.152 / 864 / 345,6 giờ mỗi tháng và biết 40% đã bao gồm hiệu ứng tiếp nhận.
- **Cho trước** năm ngày quan sát nhưng không có dữ liệu đủ tháng, **khi** PM rà soát, **thì** phiếu không được ghi tỷ lệ phổ biến tháng là đã kiểm chứng và lịch phải nêu lại phần chưa đủ.
- **Cho trước** đầu ra rơi vào một hàng của bảng quyết định, **khi** PM chốt bước tiếp theo, **thì** ghi cả hành động, bằng chứng, giả định còn mở và điều kiện cần xem lại; không chuyển thẳng thành cam kết phát hành.

### Phân tích lựa chọn thiết kế và ngoại lệ

1. **Giữ ba tầng giá trị riêng:** Nhóm có thể thấy gánh nặng lớn nhưng phần tác động nhỏ; thiết kế phiếu ngăn dùng toàn bộ 1.152 giờ làm lợi ích của một màn hình.
2. **Tách giả định theo vai trò trong quyết định:** Tuyển đúng phân khúc và kiểm tra nguyên nhân giúp học về quy mô, còn thử giao diện về sau giúp học khả năng sử dụng. Hai loại bằng chứng không thay thế nhau.
3. **Đặt điểm dừng kèm hành động:** Bảng quyết định khiến mỗi kết quả dẫn đến bước cụ thể, thay vì tiếp tục nghiên cứu vì muốn “chắc hơn”. Ngưỡng là lựa chọn nội bộ của ca minh họa, không phải chuẩn áp dụng cho mọi sản phẩm.
4. **Xử lý ngoại lệ dữ liệu thiếu trước khi tính:** Một cửa hàng bỏ nhật ký ba ngày không phải cửa hàng có ba ngày không gặp vấn đề. Đánh dấu độ đầy đủ, kiểm tra thiên lệch của nhóm thiếu dữ liệu, sửa hoặc thu bổ sung và công bố mẫu thực dùng; không âm thầm loại nhóm đó rồi coi mẫu còn lại đại diện.

## Lỗi thường gặp và cách sửa

| Lỗi | Vì sao gây quyết định sai | Cách sửa |
|---|---|---|
| Nhân số người dùng toàn hệ thống với nỗi đau của nhóm phàn nàn nhiều nhất | Phóng đại mức phổ biến và mức độ | Tách phân khúc, kiểm tra cách chọn mẫu |
| Dùng lượt liên hệ hỗ trợ làm số người gặp vấn đề | Một người có thể liên hệ nhiều lần; nhiều người không liên hệ | Khử trùng theo đơn vị, đo thêm ở tập người dùng phù hợp |
| Cộng hai cơ hội cùng loại bỏ một khoảng thời gian | Ghi nhận trùng lợi ích | Vẽ phần chồng lấp, chỉ cộng phần gia tăng không trùng |
| Dùng điểm trung bình che nhóm chịu tác động nặng | Bỏ lỡ phân khúc có giá trị cao hoặc nhóm bị hại | Xem phân bố, trung vị và các nhóm liên quan |
| Coi lời đồng ý trong phỏng vấn là tiếp nhận thật | Nhầm thái độ với hành vi | Kiểm chứng bằng tác vụ hoặc cam kết phù hợp |
| Gán một phần trăm tự tin cho toàn cơ hội | Che khuất giả định yếu nhất | Ghi độ chắc chắn theo từng giả định và lý do |
| Chọn phép thử nhanh nhất | Có thể học điều không ảnh hưởng quyết định | Chọn giả định có khả năng đảo chiều lựa chọn |
| Coi không đủ mẫu là kết quả bằng không | Đánh đồng thiếu bằng chứng với bằng chứng không có hiệu quả | Báo rõ giới hạn và phần chưa kết luận |
| Nghiên cứu không có điểm dừng | Tiêu tốn thời gian dù quyết định không đổi | Đặt quyết định, ngưỡng, giới hạn đầu tư từ trước |
| Biến giá trị theo kịch bản thành lời hứa ra mắt | Tạo cam kết trước khi giải pháp được kiểm chứng | Tách cơ hội, giả thuyết giải pháp và cam kết triển khai |

## Bài thực hành

Mỗi bài dưới đây là một tình huống giả định độc lập. Không cộng các tập người dùng hoặc lợi ích giữa các bài.

### Bài 1. Khóa đơn vị và tính ba tầng quy mô

**Đầu vào:** Một sản phẩm có 1.200 tài khoản tổ chức hoạt động/tháng; 20% gặp vấn đề, mỗi tổ chức bị ảnh hưởng gặp 2 lần/tháng, mỗi lần mất tổng 15 phút ở cấp tổ chức. Phần có thể tác động là 50%; cải thiện tổng thể giả định 40%, đã gồm tiếp nhận. Mỗi tổ chức có trung bình 6 nhân viên.

**Đầu ra yêu cầu:** Tính số tổ chức bị ảnh hưởng và ba tầng gánh nặng / phần có thể tác động / giá trị theo kịch bản bằng giờ/tháng; giải thích có nhân thêm 6 hay không. Viết một câu báo cáo không biến giả định thành lời hứa.

### Bài 2. Xác định giả định có thể đảo chiều lựa chọn

**Đầu vào:** Có 2.000 cửa hàng/tháng, tỷ lệ gặp vấn đề chưa chắc chắn từ 10% đến 30%; mỗi cửa hàng bị ảnh hưởng gặp 3 lần/tháng, mất 8 phút/lần. Phần có thể tác động 50%, cải thiện tổng thể giả định 50%. Ngưỡng nội bộ để khám phá giải pháp là 40 giờ/tháng. Một đồng nghiệp đề nghị chỉ thử giao diện với 5 người tự nguyện để kết luận tỷ lệ phổ biến.

**Đầu ra yêu cầu:** Tính hai đầu khoảng giá trị và tỷ lệ gặp vấn đề hòa ngưỡng khi giữ các giả định khác. Chọn giả định cần học trước; chỉ ra giới hạn của phương án 5 người và đề xuất một cách thu bằng chứng phù hợp hơn.

### Bài 3. Xử lý chu kỳ hiếm và dữ liệu thiếu

**Đầu vào:** Cơ hội liên quan đến đối soát định kỳ. Chốt định nghĩa mất 1 ngày làm việc; sau đó tuyển mất 4 ngày, chuẩn bị đo mất 2 ngày với hai người riêng nên được chạy song song. Cơ hội quan sát hợp lệ sớm nhất bắt đầu ở mốc 18 ngày làm việc sau khởi động; quan sát kéo dài 2 ngày rồi phân tích thêm 2 ngày. Khi thu thập, một phần ba người tham gia bỏ trống nhật ký; hệ thống chưa đo được sự kiện tương ứng.

**Đầu ra yêu cầu:** Tính thời gian lịch sớm nhất đến kết quả phân tích, không chỉ thời gian dựng công cụ. Viết cách xử lý các dòng trống và một điều kiện kết thúc vòng học nếu dữ liệu vẫn không đủ; không giả định dòng trống bằng không xảy ra sự cố.

### Bài 4. Tổng hợp: chọn việc cần học trước

Các dữ kiện sau là một ca minh họa độc lập, không cộng với ca đơn hàng ở trên.

Một sản phẩm hỗ trợ công việc có 8.000 nhóm hoạt động trong mỗi tháng. Nhóm sản phẩm phát hiện cơ hội giảm thời gian đối chiếu trạng thái công việc giữa các công cụ. Dùng các giả định sau:

- 30% nhóm gặp vấn đề trong tháng.
- Mỗi nhóm bị ảnh hưởng gặp vấn đề 4 lần/tháng.
- Mỗi lần mất tổng cộng 10 phút ở cấp nhóm, đã cộng thời gian của những người tham gia; không nhân tiếp với số thành viên.
- 60% gánh nặng nằm trong phạm vi sản phẩm có thể tác động.
- Một kịch bản giả định giảm được 25% phần gánh nặng đó, đã bao gồm hiệu ứng tiếp nhận.
- Tỷ lệ gặp vấn đề có thể chỉ là 15% hoặc lên tới 40%. Các tỷ lệ này chưa phải kết quả của mẫu đại diện.
- Quyết định nội bộ minh họa: chỉ khám phá giải pháp sâu hơn nếu triển vọng giảm được ít nhất 200 giờ/tháng và không làm tăng lỗi đối chiếu.

Nhóm có hai phương án học, với thời lượng lịch tính từ cùng một ngày bắt đầu và không chạy song song vì dùng cùng một người nghiên cứu:

| Phương án | Thời gian lịch | Bằng chứng dự kiến |
|---|---:|---|
| A: Thử một mẫu giao diện với 5 người tự nguyện | 3 ngày làm việc | Tìm lỗi hiểu và thao tác ở mẫu thử; không ước lượng được tỷ lệ vấn đề của toàn bộ nhóm |
| B: Ghi nhận tác vụ trên mẫu nhóm được tuyển từ tập hoạt động, phân loại nguyên nhân | 10 ngày làm việc | Làm rõ tỷ lệ gặp vấn đề và phần gánh nặng có thể tác động; mức chính xác phụ thuộc mẫu và chất lượng ghi nhận |

**Yêu cầu tự làm:**

1. Tính gánh nặng hiện tại, phần có thể tác động và phần giảm được trong kịch bản cơ sở.
2. Chỉ thay tỷ lệ gặp vấn đề bằng 15% rồi 40%; tính khoảng giá trị theo hai kịch bản.
3. Tính tỷ lệ gặp vấn đề tối thiểu để đạt 200 giờ/tháng nếu giữ mọi giả định khác.
4. Chọn phương án học đầu tiên và giải thích bằng quyết định cần đưa ra, không chỉ bằng thời lượng.
5. Nêu một điều mà phương án được chọn chưa thể xác thực.

<details>
<summary>Đáp án gợi ý Bài 1–4</summary>

**Bài 1:** Có `1.200 × 20% = 240` tổ chức bị ảnh hưởng. Gánh nặng là `240 × 2 × 15 = 7.200 phút = 120 giờ/tháng`; phần tác động được là `120 × 50% = 60 giờ`; giá trị theo kịch bản là `60 × 40% = 24 giờ/tháng`. Không nhân 6 vì 15 phút đã là tổng ở cấp tổ chức; nhân thêm sẽ đếm trùng. Có thể báo: “Theo giả định hiện tại, cơ hội có thể giảm 24 giờ/tháng trên phân khúc này; tỷ lệ cải thiện chưa được kiểm chứng.”

**Bài 2:** Giá trị là `2.000 × p × 3 × 8 × 50% × 50% / 60 = 200p` giờ/tháng, với `p` là tỷ lệ dạng thập phân. Hai đầu là 20 và 60 giờ; hòa ngưỡng khi `p = 40/200 = 20%`. Khoảng đi qua ngưỡng nên tỷ lệ phổ biến đáng học trước. Năm người tự nguyện có thể lộ lỗi thao tác, nhưng không cho phép suy tỷ lệ cho 2.000 cửa hàng. Nên ghi nhận sự cố đủ kỳ trên mẫu tuyển từ tập hoạt động có phủ các phân khúc, kiểm tra định nghĩa và độ đầy đủ trước khi tính tỷ lệ; cỡ mẫu cần theo độ chính xác phục vụ quyết định, không lấy mặc định là 5.

**Bài 3:** Chuẩn bị xong sau `1 + max(4, 2) = 5` ngày; phải chờ đến mốc 18 mới bắt đầu quan sát. Thời gian sớm nhất là `max(5, 18) + 2 + 2 = 22 ngày làm việc`, chỉ là thời gian có kết quả phân tích, không bảo đảm đủ bằng chứng. Đánh dấu nhật ký trống là thiếu, kiểm tra vì sao bỏ ghi và đối chiếu nhóm có/không ghi; không suy ra họ không gặp sự cố. Tại mốc 22 ngày, nếu thiếu dữ liệu vẫn có thể làm đổi lựa chọn, ghi “chưa kết luận” và chốt hoãn hoặc xin một vòng bổ sung có ngân sách, mục tiêu và điểm dừng mới. Không tự kéo dài vô hạn hoặc khẳng định vấn đề bằng không.

**Bài 4 — Câu 1:**

```text
Nhóm bị ảnh hưởng = 8.000 × 30% = 2.400 nhóm
Gánh nặng hiện tại = 2.400 × 4 × 10 = 96.000 phút = 1.600 giờ/tháng
Phần có thể tác động = 96.000 × 60% = 57.600 phút = 960 giờ/tháng
Phần giảm được = 57.600 × 25% = 14.400 phút = 240 giờ/tháng
```

**Câu 2:**

```text
Kịch bản tỷ lệ 15%:
8.000 × 15% × 4 × 10 × 60% × 25%
  = 7.200 phút = 120 giờ/tháng

Kịch bản tỷ lệ 40%:
8.000 × 40% × 4 × 10 × 60% × 25%
  = 19.200 phút = 320 giờ/tháng
```

**Câu 3:**

```text
Tỷ lệ tối thiểu
  = (200 × 60) / (8.000 × 4 × 10 × 60% × 25%)
  = 25%
```

Khoảng 15%–40% đi qua ngưỡng 25%, nên tỷ lệ phổ biến có khả năng làm thay đổi quyết định. Ngưỡng 25% chỉ đúng khi giữ các giả định khác, đặc biệt 60% và 25% trong mô hình giá trị.

**Câu 4:** Trong bối cảnh đã cho, chọn **B** trước là hợp lý hơn: nó nhắm trực tiếp vào hai giả định về quy mô và khả năng tác động, trong khi A chủ yếu học về một hướng giao diện chưa được chọn. B mất nhiều ngày hơn nhưng có khả năng thay đổi quyết định đầu tư. Không được hứa B chắc chắn đưa ra kết luận chỉ vì kéo dài 10 ngày; cần chốt cách đo và mức bằng chứng đủ dùng trước khi bắt đầu.

**Câu 5:** B chưa chứng minh một giải pháp sẽ tạo ra mức giảm tổng thể 25%, cũng chưa xác thực khả năng sử dụng của giao diện cụ thể. Sau B, nhóm có thể cần thu hẹp phân khúc, dừng, hoặc chuyển sang thử hướng giải pháp. “Chọn B trước” không có nghĩa A không bao giờ hữu ích.

</details>

## Câu hỏi tự kiểm tra

1. Quy mô cơ hội khác quy mô thị trường ở đơn vị và câu hỏi ra quyết định như thế nào?
2. Vì sao không nên gộp số tài khoản hoạt động đáng tin với hiệu quả giải pháp chưa đo thành một nhãn “cơ hội đã xác thực”?
3. Ba kịch bản thấp, cơ sở, cao có phải khoảng tin cậy thống kê không? Điều gì dễ sai khi nhân mọi cận trên?
4. Khi nào việc nhân thêm tỷ lệ tiếp nhận làm thấp sai giá trị cơ hội?
5. Vì sao phép học mất nhiều ngày hơn đôi khi đáng làm trước phép thử nhanh? Khi nào một nghiên cứu không có nhiều giá trị thông tin?
6. Chỉ số hoàn thành tác vụ trên mẫu thử tăng có đủ để cam kết giảm thời gian vận hành cả tháng và không tăng xử lý sai không?

<details>
<summary>Đáp án gợi ý câu hỏi tự kiểm tra 1–6</summary>

1. **Quy mô cơ hội** gắn với một vấn đề, phân khúc và kỳ đo, như số giờ mất vì tìm trạng thái đơn trong tháng. **Quy mô thị trường** gắn với tập khách hàng hoặc chi tiêu có thể phục vụ; thị trường lớn không chứng minh vấn đề cụ thể đủ phổ biến hay tác động được.
2. Mỗi giả định đòi bằng chứng riêng. Số tài khoản đúng không chứng minh người dùng gặp vấn đề, sẽ tiếp nhận hoặc được lợi từ giải pháp; gộp nhãn che mất giả định có thể làm quyết định sai.
3. Không, trừ khi có phương pháp thống kê phù hợp và công bố rõ cách tính. Các biến có thể phụ thuộc hoặc các cận trên thuộc những nhóm khác nhau, nên nhân chung dễ tạo một trường hợp lạc quan không tương thích.
4. Khi tỷ lệ cải thiện tổng thể đang dùng đã bao gồm tiếp nhận. Nhân tiếp sẽ tính ảnh hưởng của tiếp nhận hai lần; phải dùng một tỷ lệ tổng thể hoặc tách riêng tiếp nhận và hiệu quả ở nhóm tiếp nhận.
5. Phép học dài hơn có thể đánh trúng giả định đảo chiều quyết định, còn phép nhanh chỉ học điều ít liên quan. Nếu mọi kết quả khả dĩ đều dẫn đến cùng hành động, cần xem lại câu hỏi hoặc không nghiên cứu lúc này vì thông tin khó đổi được quyết định.
6. Chưa đủ. Chỉ số đó chủ yếu nói về khả năng hoàn thành trong điều kiện thử; tác động vận hành cần dữ liệu tiếp nhận, thời gian thực tế và lỗi xử lý qua kỳ phù hợp. Giữ chỉ số bảo vệ khi kiểm chứng giải pháp, không suy “an toàn” từ tốc độ thao tác.

</details>

## Checklist nghiệm thu

- [ ] Phát biểu cơ hội nêu người dùng, hoàn cảnh, vấn đề và kết quả, không cài sẵn tên tính năng.
- [ ] Mỗi phép tính ghi phân khúc, đơn vị người dùng, kỳ đo và đơn vị kết quả nhất quán.
- [ ] Gánh nặng hiện tại, phần có thể tác động và giá trị theo kịch bản được trình bày riêng và tái tính được.
- [ ] Không đếm trùng người dùng, thời gian giữa các cơ hội, hoặc tỷ lệ tiếp nhận đã nằm trong mức cải thiện.
- [ ] Có khoảng kịch bản, ghi quan hệ giữa các giả định và không gọi đó là khoảng tin cậy khi chưa có căn cứ thống kê.
- [ ] Sổ giả định ghi nguồn, cách chọn mẫu, thời điểm, giới hạn và độ chắc chắn riêng cho các biến quyết định.
- [ ] Phép học được chọn có ít nhất hai kết quả dẫn đến hành động khác nhau, gắn với ngưỡng nội bộ đã công bố.
- [ ] Lịch học tính tuyển người, chuẩn bị, chu kỳ quan sát và phân tích; không suy tỷ lệ tháng từ vài ngày thiếu dữ liệu đủ kỳ.
- [ ] Có nhánh xử lý thiếu ghi nhận, mẫu lệch, kết quả sát ngưỡng và giới hạn đầu tư nếu chưa kết luận được.
- [ ] Kế hoạch thu dữ liệu nêu chấp thuận phù hợp, trường dữ liệu tối thiểu và người được phép truy cập; theo dõi cả lỗi xử lý, không chỉ thời gian.

## Kết luận

Một đánh giá cơ hội có ích phải giữ được ba lớp thông tin: **giá trị có thể lớn đến đâu, cơ sở để tin từng giả định, và thời gian cần để có bằng chứng thay đổi quyết định**. Hãy dùng đơn vị nhất quán, tách gánh nặng hiện tại khỏi giá trị có thể thu được, trình bày khoảng hợp lý và chọn phép học nhắm vào bất định có khả năng đảo chiều lựa chọn. Kết quả tốt không phải bảng tính có con số lớn nhất, mà là quyết định tiếp theo rõ ràng hơn với mức đầu tư phù hợp.

## Tài liệu tham khảo

- [GOV.UK Service Manual — Measuring the benefits of your service](https://www.gov.uk/service-manual/measuring-success/measuring-service-benefits)
  Tra cách xác lập đường cơ sở và ước lượng độ lớn vấn đề trong discovery, rồi kiểm chứng giả định lợi ích qua các giai đoạn phát triển.
- [GOV.UK Service Manual — Plan a round of user research](https://www.gov.uk/service-manual/user-research/plan-round-of-user-research)
  Tra cách đặt mục tiêu nghiên cứu phục vụ quyết định, chọn phương pháp và dành thời gian cho chuẩn bị, thu thập, phân tích.
- [GOV.UK Service Manual — Finding participants for user research](https://www.gov.uk/service-manual/user-research/find-user-research-participants)
  Tra tiêu chí tuyển đúng nhóm, giới hạn thiên lệch tuyển người và bảo vệ dữ liệu người tham gia khi đánh giá độ chắc chắn.

Các công thức, dữ kiện, ngưỡng và lịch cụ thể trong bài là mô hình giảng dạy giả định; không phải định mức hoặc ngưỡng khuyến nghị do các nguồn trên quy định.
