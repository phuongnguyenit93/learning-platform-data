# Xếp hạng cơ hội cải tiến dựa trên tác động và bằng chứng

Sau khảo sát, BA thường có nhiều đề xuất: sửa điều kiện phân luồng, giảm thao tác, làm rõ hồ sơ đầu vào hoặc bổ sung báo cáo chờ. Không phải đề xuất nào cũng giải quyết đúng nguyên nhân, có cùng độ chắc chắn hoặc có thể triển khai độc lập. Một danh sách được xếp theo người đề xuất hoặc theo cảm giác “nhanh, dễ làm” có thể bỏ qua vấn đề quan trọng.

Xếp hạng có căn cứ bắt đầu từ vấn đề, tác động và bằng chứng; sau đó mới dùng thang điểm để hỗ trợ so sánh. Điểm số giúp làm rõ lựa chọn và giả định, không thay thế quy tắc nghiệp vụ hoặc quyết định của người có trách nhiệm.

Bài học dùng tình huống phân luồng phiếu giả lập. Số lượng, thời gian, công sức và trọng số được thêm cho bài tập đều là giả định học tập, không phải chỉ tiêu, lịch triển khai hoặc chính sách của một tổ chức.

## 1. Biến một ý tưởng thành cơ hội có thể đánh giá

“Làm dashboard” hoặc “tự động hóa quy trình” mới là tên giải pháp. Để xếp hạng, cần nêu vấn đề nào sẽ thay đổi và bằng chứng nào cho thấy giải pháp có thể tạo ra thay đổi đó.

Một bản mô tả cơ hội ngắn có thể theo cấu trúc:

> Trong **phạm vi/nhóm công việc**, dữ liệu cho thấy **vấn đề**. Đề xuất **thay đổi** để tác động tới **cơ chế gây vấn đề**. Kỳ vọng cải thiện **chỉ số**, với **giả định và bằng chứng hiện có**. Cần **công sức/điều kiện** và còn **điều cần kiểm chứng**.

Ví dụ:

> Trong các lượt hợp lệ, đủ chứng từ ở mốc 20 triệu, có hai lần phân công sai cho trưởng bộ phận. Dấu vết và kiểm tra cùng phiên bản cho thấy điều kiện dùng dấu “nhỏ hơn hoặc bằng”. Đề xuất sửa biên để mốc 20 triệu thuộc giám đốc, kiểm tra lại các giá trị sát biên và theo dõi sai cấp lần đầu sau thay đổi.

Mô tả này rõ hơn “sửa quy trình duyệt”. Nó có phạm vi, cơ chế, bằng chứng và kết quả kiểm chứng. Nó chưa tuyên bố toàn bộ lỗi phân cấp sẽ biến mất.

## 2. Giữ quy tắc bắt buộc ngoài phép bù trừ điểm số

Tình huống học tập có các quy tắc:

1. Trước tiên kiểm tra số tiền phải là số nguyên dương.
2. Nếu tiền hợp lệ nhưng thiếu chứng từ, trả bổ sung trước khi chọn cấp duyệt.
3. Với phiếu hợp lệ và đủ chứng từ, trưởng bộ phận duyệt dưới 20.000.000 đồng; giám đốc duyệt từ 20.000.000 đồng.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Chưa có danh mục chứng từ, SLA, quyền duyệt thay hoặc điều kiện duyệt cuối cùng. Không được tự tạo những nội dung đó trong phương án.

Một phương án chuyển phiếu 20–25 triệu cho trưởng bộ phận có thể làm hàng đợi giám đốc ngắn hơn, nhưng trái quy tắc đang áp dụng. Không đưa nó vào bảng điểm rồi để lợi ích thời gian bù cho việc phân sai thẩm quyền.

Cũng không chọn cấp trước cho phiếu thiếu chứng từ với lý do “đỡ mất thời gian phân lại”. Điều kiện được chọn cấp chưa đạt, nên đây không phải một cải tiến phù hợp với quy tắc đã cho.

Trước chấm điểm, có thể phân nhóm:

| Nhóm | Cách xử lý trong danh mục |
|---|---|
| Phương án trái quy tắc hoặc vượt phạm vi thẩm quyền đã biết | Loại khỏi lựa chọn hiện tại; chỉ xem lại khi có thay đổi quy tắc hợp lệ và rõ ràng |
| Thay đổi cần sửa vi phạm đã xác nhận | Ghi rõ trách nhiệm xử lý; xếp thứ tự thực hiện không có nghĩa được bỏ qua vi phạm còn lại |
| Cơ hội tối ưu có cơ chế và dữ liệu đủ để so sánh | Đánh giá tác động, công sức, phụ thuộc và bằng chứng |
| Cơ hội còn thiếu dữ liệu quyết định | Xác định bước khảo sát/thử nghiệm để giảm bất định |

Điểm số không tạo ra quyền thay đổi chính sách. Một cơ hội thiếu bằng chứng cũng không mặc định vô giá trị; có thể nó cần một thử nghiệm nhỏ trước khi quyết định triển khai lớn.

## 3. Đánh giá tác động trên cùng đơn vị và phạm vi

Tác động có thể là giảm sai cấp, giảm chọn cấp quá sớm, giảm chờ, giảm thao tác hoặc tăng khả năng phát hiện tồn việc. Không ép mọi loại tác động thành tiền khi chưa có căn cứ.

| Loại tác động | Cách mô tả có thể kiểm chứng | Điều cần tránh |
|---|---|---|
| Chất lượng | Số lượt có vi phạm có thể được ngăn, tỷ lệ sai cấp theo mẫu số rõ | Gọi mọi phiếu trả bổ sung là lỗi xử lý |
| Thời gian | Giảm phút thao tác hoặc phút chờ trong phạm vi xác định | Coi hai loại phút là một; suy giảm chờ từ giảm thao tác chưa kiểm chứng |
| Năng lực | Phút phục vụ được giải phóng tại nguồn lực thực sự giới hạn | Nhân phút tiết kiệm ở chặng không giới hạn rồi tuyên bố đầu ra tăng tương ứng |
| Minh bạch dữ liệu | Số trường hợp đang mở được nhìn thấy, độ đầy đủ dấu thời gian | Tuyên bố dashboard tự làm hàng đợi ngắn đi |
| Trải nghiệm xử lý | Giảm vòng bổ sung hoặc làm lại có căn cứ | Chuyển công việc ra ngoài phạm vi rồi gọi là tiết kiệm |

Cần tách **phạm vi tiếp cận** và **mức thay đổi trên mỗi trường hợp**. Một cải tiến nhỏ áp dụng nhiều lần có thể đáng kể; một lỗi hiếm nhưng làm sai quy tắc vẫn cần được xem xét đúng tính chất.

Công thức đơn giản cho một giả định thời gian có thể là:

> Phút thao tác có khả năng giảm trong kỳ = số lượt áp dụng × phút có thể giảm mỗi lượt.

Chỉ dùng khi hai thành phần có căn cứ. Nếu mới thử trên ba trường hợp, cần ghi khả năng tổng quát còn chưa chắc chắn. Phút công việc được giải phóng không tự trở thành tiền tiết kiệm thực chi; phải có cơ chế chuyển đổi và dữ liệu chi phí phù hợp nếu muốn kết luận tài chính.

## 4. Tách bằng chứng về vấn đề và bằng chứng về giải pháp

Một hàng đợi dài có thể được xác nhận rõ nhưng chưa biết dashboard, nhắc việc hay tăng thời gian phục vụ sẽ giải quyết nó thế nào. Nếu chấm “bằng chứng cao” chỉ vì vấn đề hiện hữu, có thể đánh giá quá mức hiệu quả của giải pháp.

Nên ghi hai nhận định riêng:

- **Vấn đề có thật và lớn tới đâu?** Dựa vào log, quan sát, số lượng và xác nhận phạm vi.
- **Vì sao thay đổi này có thể cải thiện nó?** Dựa vào cơ chế, tái hiện, thử nghiệm hoặc bằng chứng vận hành phù hợp.

Một thang bằng chứng minh họa cho cơ chế giải pháp:

| Mức | Mô tả làm việc đề xuất |
|---|---|
| 1 | Ý kiến hoặc giả định, chưa có kiểm tra cơ chế |
| 2 | Có lý do và dữ liệu liên quan nhưng chưa chứng minh tác động của giải pháp |
| 3 | Có thử nghiệm nhỏ hoặc bằng chứng cơ chế ban đầu, phạm vi tổng quát còn hạn chế |
| 4 | Tái hiện được cơ chế trong điều kiện đại diện và xác định được thay đổi cần làm |
| 5 | Có kết quả thử nghiệm/vận hành được kiểm chứng trên phạm vi phù hợp với quyết định |

Đây là thang tự thống nhất cho bài tập, không phải một chuẩn bắt buộc. Không biến mức 4 thành xác suất thành công 80% khi chưa có căn cứ hiệu chỉnh xác suất.

Mức bằng chứng phụ thuộc điều đang khẳng định. Có thể đủ bằng chứng để sửa một biểu thức sai biên, nhưng chưa đủ để hứa rằng thời gian chờ toàn quy trình sẽ giảm 30%.

## 5. Xem công sức, phụ thuộc và rủi ro triển khai

Một ước lượng “hai ngày” cần biết đó là ngày công hay thời gian lịch, có gồm phân tích, triển khai, kiểm thử, dữ liệu và xác nhận nghiệp vụ không. Hai cơ hội có cùng ngày công vẫn có thể khác thời gian chờ vì phụ thuộc đội khác hoặc quyết định chưa được chốt.

Nên xem:

- Phạm vi công việc và độ bất định của ước lượng.
- Nguồn lực/khả năng thực tế cần dùng.
- Phụ thuộc dữ liệu, quy tắc, hệ thống hoặc quyết định nghiệp vụ.
- Cách kiểm chứng sau thay đổi và điều kiện dừng thử nghiệm.
- Tác động tới người dùng, chất lượng, năng lực và lịch sử dữ liệu.

Không tự gán người phê duyệt hoặc lịch triển khai khi chưa được xác nhận. Có thể ghi vai trò cần tham gia và câu hỏi mở để lập kế hoạch tiếp theo.

Cũng cần phân biệt **thứ hạng giá trị** với **thứ tự thực hiện**. Một cải tiến điểm thấp hơn về giá trị trực tiếp có thể là điều kiện đo lường cho thử nghiệm điểm cao hơn. Có thể thực hiện phần dữ liệu tối thiểu trước mà không coi toàn bộ hạng mục đó là ưu tiên lớn nhất.

## 6. Tránh cộng trùng lợi ích

Hai giải pháp có thể cùng nhắm vào một loại thao tác hoặc cùng nhóm phiếu. Nếu mỗi giải pháp được ước tính giảm ba phút trên cùng bước, không tự cộng thành sáu phút khi làm cả hai.

Ví dụ giả lập độc lập về hai phương án chuẩn bị dữ liệu:

- Phương án A tự điền thông tin giúp giảm tối đa ba phút tìm dữ liệu.
- Phương án B trình bày bản tóm tắt cũng nhắm đúng ba phút tìm dữ liệu đó.

Cần xác định phần lợi ích giao nhau, phần độc lập và liệu đây là hai lựa chọn thay thế. Khi chưa rõ, đánh giá riêng hoặc thử nghiệm kết hợp, không cộng tổng hai con số.

Trong phân luồng, sửa sai cấp có thể giảm làm lại nhưng cũng đưa thêm phiếu tới đúng cấp vốn đang có hàng đợi. Kết quả đúng quy tắc là cần thiết; mức thay đổi thời gian chờ cần đo lại theo cơ cấu tải mới. Không lấy toàn bộ lợi ích chờ giả định từ sửa sai cấp cộng tiếp với lợi ích của một giải pháp khác trên cùng khoảng chờ.

## 7. Tập dữ liệu nền cho bài thực hành

### 7.1. Bối cảnh và số đếm

Dữ liệu giả lập gồm 20 lượt gửi trong một kỳ. Mỗi lượt được tính riêng; lượt bổ sung nếu có đã nằm trong 20, không cộng thêm ngoài bảng. Bằng chứng thứ tự và phân công được giả định đầy đủ cho những nhận định dưới đây.

| Nhóm lượt | Số lượng | Kết quả quan sát |
|---|---:|---|
| Tiền không phải số nguyên dương | 2 | Được chặn trước khi đi tiếp, chưa chọn cấp |
| Tiền hợp lệ nhưng thiếu chứng từ | 4 | Hai lượt trả trước chọn cấp; hai lượt đã chọn cấp rồi mới trả |
| Tiền hợp lệ, đủ chứng từ | 14 | Đã có phân công đầu tiên; ba lượt sai cấp |
| Tổng | 20 | Không cộng các nhóm lần nữa |

Trong ba lượt sai cấp của nhóm đủ điều kiện:

- Hai lượt đúng 20.000.000 đồng bị đưa tới trưởng bộ phận.
- Một lượt 25.000.000 đồng bị đưa tới trưởng bộ phận, chưa xác định được nguyên nhân.

Đối với hai lượt ở mốc 20 triệu, giả định đã đối chiếu phiên bản áp dụng, dấu vết và kiểm tra giá trị sát biên, xác nhận biểu thức đang dùng cho trưởng bộ phận là `<= 20.000.000`. Đó là bằng chứng về một cơ chế sai biên trong phạm vi này, không giải thích tự động lượt 25 triệu.

Hai lượt thiếu chứng từ bị chọn cấp sớm đã được xác nhận bằng thứ tự sự kiện đáng tin cậy. Giả định tái hiện cùng đường đi cho thấy chức năng cho phép chọn cấp trước khi hoàn tất điều kiện chứng từ.

### 7.2. Dữ liệu chờ

Trong 14 lượt hợp lệ, đủ chứng từ có phân công đầu tiên:

- 10 lượt đã có người nhận lần đầu bắt đầu xử lý, tổng thời gian chờ sau phân công là 300 phút.
- 4 lượt còn chưa bắt đầu tại mốc chốt, có tuổi chờ mở lần lượt 10, 20, 40 và 70 phút.
- Báo cáo hiện có chỉ trình bày trung bình của 10 lượt đã bắt đầu, không hiển thị 4 lượt còn chờ.

Định nghĩa chờ là lúc người nhận lần đầu bắt đầu trừ lúc phân công lần đầu. Các thời điểm được giả định cùng cơ sở thời gian và liên kết đúng lần phân công. Không có dữ liệu để tính chờ tới khi đúng cấp bắt đầu sau mọi lần chuyển lại.

Tỷ lệ sai cấp lần đầu là 3/14, xấp xỉ 21,43%. Tỷ lệ chọn cấp quá sớm trong nhóm thiếu chứng từ là 2/4 = 50%. Hai tỷ lệ có nhóm và ý nghĩa khác nhau, không cộng thành một tỷ lệ lỗi tổng.

Chờ trung bình đã hoàn tất là 300/10 = 30 phút. Bốn tuổi chờ mở phải được báo riêng; không thêm chúng vào tổng 300 như thể đã có sự kiện bắt đầu, cũng không điền bằng 0. Chưa có SLA để kết luận tuổi chờ 70 phút là vi phạm thời hạn.

## 8. Mô tả các cơ hội trước khi cho điểm

Các công sức dưới đây là ước lượng giả lập tính bằng ngày công, đã cùng một phạm vi ước lượng cho bài tập. Chúng không phải lịch cam kết.

| Mã | Cơ hội | Tác động có cơ sở hoặc giả thuyết | Bằng chứng cơ chế hiện có | Công sức giả lập |
|---|---|---|---|---:|
| O1 | Sửa biên 20 triệu và xác nhận lại phân luồng | Ngăn hai kiểu sai đã thấy tại đúng mốc; chưa giải quyết tự động lỗi 25 triệu | Biểu thức, phiên bản và dấu vết đã đối chiếu; tái hiện sát biên | 2 ngày công |
| O2 | Chặn chọn cấp khi chưa đạt điều kiện chứng từ | Ngăn việc chọn cấp sớm đã thấy ở hai lượt thiếu | Có dấu vết và tái hiện đường đi cho phép chọn sớm | 3 ngày công |
| O3 | Hiển thị lượt còn chờ và tuổi chờ, kèm cách xử lý đã xác nhận | Khắc phục thiếu minh bạch; giả thuyết phản ứng sớm có thể giảm chờ | Xác nhận báo cáo bỏ các lượt mở; chưa chứng minh dashboard làm giảm chờ | 2 ngày công |
| O4 | Chuẩn bị dữ liệu để giảm thao tác tại bước xử lý đủ điều kiện | Giả thuyết giảm 3 phút thao tác mỗi lượt trong nhóm áp dụng | Thử nghiệm nhỏ ba trường hợp trong điều kiện nhất quán; chưa đại diện toàn kỳ | 5 ngày công |
| X | Chuyển phiếu 20–25 triệu tới trưởng bộ phận để giảm tải giám đốc | Có thể chuyển tải nhưng trái quy tắc cấp duyệt | Không làm phương án trở nên hợp lệ | Không chấm |

O1 và O2 giải quyết vi phạm đã xác nhận. Việc xếp thứ tự không có nghĩa được bỏ qua một vi phạm chỉ vì điểm thấp hơn. X bị loại trước bảng chấm, không nhận điểm 0 để rồi vẫn có cơ hội thắng ở tiêu chí khác.

O3 cần phân biệt phần hiển thị dữ liệu với cơ chế hành động. Nếu chưa có trách nhiệm phản ứng hoặc năng lực xử lý, màn hình có thể giúp nhìn thấy hàng đợi mà chưa giảm nó. Không tự gán quyền hoặc thời hạn nhắc mới trong mô tả giải pháp.

O4 có thể giúp giảm thao tác, nhưng không tự chứng minh giảm ba phút chờ hoặc tăng đầu ra tương ứng. Cần xác nhận bước đó có liên quan tới giới hạn năng lực và việc chuẩn bị không tạo thêm công việc lớn ở nơi khác.

## 9. Dùng bảng điểm minh bạch để hỗ trợ so sánh

### 9.1. Tiêu chí và trọng số minh họa

Giả sử nhóm trong bài tập thống nhất bốn tiêu chí, điểm từ 1 đến 5:

| Tiêu chí | Trọng số | Điểm thấp và cao có ý nghĩa gì trong bài tập? |
|---|---:|---|
| Tác động chất lượng | 35% | Từ ảnh hưởng gián tiếp nhỏ tới ngăn vi phạm quy tắc đã xác định |
| Tiềm năng tác động chờ/luồng | 25% | Từ tác động hạn chế tới tiềm năng lớn trong phạm vi mục tiêu |
| Bằng chứng về cơ chế giải pháp | 25% | Theo thang làm việc tại phần 4 |
| Thuận lợi triển khai | 15% | Từ công sức/phụ thuộc cao tới thay đổi nhỏ, phạm vi đã rõ |

Các trọng số và điểm là lựa chọn giả lập để luyện cách lập luận. Không có bộ trọng số đúng cho mọi tổ chức. Cần thống nhất trước khi chấm và ghi lý do, tránh đổi trọng số chỉ để đưa phương án yêu thích lên đầu.

Trong ví dụ, điểm tác động thể hiện **tiềm năng trong kịch bản giả định**, chưa nhân với một hệ số tin cậy. Bằng chứng được đánh giá riêng. Nếu đã điều chỉnh tác động theo mức chắc chắn, cần xem có đang phạt cùng bất định thêm lần nữa ở tiêu chí bằng chứng không.

### 9.2. Ma trận điểm minh họa

| Cơ hội | Chất lượng | Tiềm năng chờ/luồng | Bằng chứng cơ chế | Thuận lợi triển khai | Tổng có trọng số |
|---|---:|---:|---:|---:|---:|
| O1 | 5 | 2 | 4 | 5 | 4,00 |
| O2 | 5 | 2 | 4 | 4 | 3,85 |
| O3 | 2 | 3 | 2 | 5 | 2,70 |
| O4 | 2 | 4 | 3 | 3 | 2,90 |

Công thức:

> Tổng = 0,35 × chất lượng + 0,25 × chờ/luồng + 0,25 × bằng chứng + 0,15 × thuận lợi triển khai.

Ví dụ O1: 0,35×5 + 0,25×2 + 0,25×4 + 0,15×5 = 4,00.

Theo các điểm này, thứ hạng là O1, O2, O4, O3. Cần đọc cùng lý do:

- O1/O2 có tác động trực tiếp tới việc đưa quy trình về đúng quy tắc và cơ chế đã được kiểm chứng trong phạm vi.
- O4 có tiềm năng thao tác nhưng bằng chứng còn nhỏ, cần thử nghiệm tiếp trước khi hứa lợi ích rộng.
- O3 giải quyết khoảng trống quan sát rõ ràng; tác động giảm chờ còn cần cơ chế phản ứng và kiểm chứng.

Điểm 4,00 không có nghĩa lợi ích O1 gấp đôi một cơ hội điểm 2,00. Đây là phép tổng hợp các đánh giá trên thang quy ước, không phải tiền, phút hoặc xác suất thành công.

## 10. Kiểm tra độ nhạy và các quyết định dễ đổi

Một thứ hạng cách nhau ít có thể không bền trước thay đổi giả định.

Trong bảng, O4 hơn O3 là 0,20 điểm. Nếu đánh giá lại bằng chứng của O4 từ 3 xuống 2 vì thử nghiệm chưa đủ đại diện, tổng O4 giảm 0,25 còn 2,65, thấp hơn O3 là 2,70. Lựa chọn giữa hai cơ hội này vì thế nhạy với chất lượng bằng chứng.

O1 hơn O2 là 0,15. Nếu công sức/phụ thuộc khiến thuận lợi triển khai O1 từ 5 xuống 4, O1 còn 3,85 và bằng O2. Chênh lệch nhỏ không đủ để bỏ qua phụ thuộc, khả năng làm cùng đợt hoặc yêu cầu xử lý cả hai vi phạm.

Có thể dùng độ nhạy để xác định câu hỏi cần kiểm chứng:

- Kết quả ba trường hợp của O4 có lặp được trên các loại hồ sơ khác không?
- Ba phút giảm thao tác có giữ được chất lượng và không tăng việc ở chặng trước không?
- O3 cần một thay đổi dữ liệu tối thiểu nào để không bỏ phiếu còn chờ?
- O1/O2 có thể dùng chung phần kiểm thử hoặc phát hành mà vẫn tách được bằng chứng không?

Mục tiêu không phải tìm một bộ điểm “khách quan tuyệt đối”, mà là biết quyết định dựa vào giả định nào và giả định nào đáng được giảm bất định trước.

## 11. Từ thứ hạng tới lựa chọn thực hiện và đo kết quả

Một kế hoạch có căn cứ cho ví dụ có thể gồm:

1. Chuẩn bị thay đổi O1/O2 để sửa vi phạm, giữ ca biên, thứ tự kiểm tra và dấu vết phân công lần đầu.
2. Bổ sung phần dữ liệu tối thiểu để báo các lượt mở, định nghĩa mốc chốt và giữ mẫu số. Đây có thể là điều kiện đo cho thử nghiệm tiếp theo của O4, dù O3 thấp hơn trong bảng điểm trực tiếp.
3. Thử O4 trên phạm vi có thể so sánh, ghi cả phút thao tác, chờ, chất lượng và công việc chuyển sang nơi khác.
4. Đánh giá phần hiển thị và cơ chế phản ứng của O3 theo bằng chứng mới, không mặc định toàn bộ dashboard cần làm ngay cùng một kích thước.

Đây là thứ tự thảo luận cho tình huống giả lập, chưa tự chỉ định người phê duyệt, lịch hoặc chức năng hệ thống cụ thể.

### Dự kiến tác động khác với kết quả đã đạt

Nếu O1 thực sự ngăn đúng hai lỗi ở mốc 20 triệu và mọi điều kiện của tập 14 lượt được giữ nguyên, một kịch bản phản thực đơn giản là số sai cấp còn 1/14, xấp xỉ 7,14%, thay cho 3/14, xấp xỉ 21,43%.

Chênh lệch là 2/14, xấp xỉ 14,29 điểm phần trăm; giảm tương đối số lỗi là 2/3, xấp xỉ 66,67%. Đây là kịch bản ước tính dựa trên giả định, không phải tỷ lệ sau triển khai đã quan sát. Lỗi 25 triệu chưa rõ nguyên nhân vẫn cần xử lý riêng.

Nếu O4 giảm được ba phút trên cả 14 lượt áp dụng, con số giả định là 14×3 = 42 phút thao tác trong kỳ tương đương. Chưa được gọi là 42 phút chờ giảm, lợi ích thực chi hoặc đầu ra tăng. Cần xác minh phạm vi áp dụng, cơ cấu công việc và giới hạn năng lực.

## 12. Bài thực hành

### Đề bài

Sử dụng dữ liệu và các cơ hội O1–O4/X trong bài. Không thay quy tắc tiền, chứng từ hoặc cấp duyệt. Thực hiện:

1. Tính tỷ lệ sai cấp lần đầu và tỷ lệ chọn cấp sớm trong nhóm thiếu chứng từ. Giải thích vì sao không cộng hai tỷ lệ.
2. Tính chờ trung bình đã hoàn tất và nêu cách trình bày bốn lượt còn chờ.
3. Viết lại O3 thành mô tả vấn đề–cơ chế–chỉ số–giả định; tách bằng chứng có hàng đợi khỏi bằng chứng dashboard làm giảm hàng đợi.
4. Tính tổng điểm O1–O4 và xếp hạng theo trọng số đã cho.
5. Tính lại O4 khi bằng chứng từ 3 xuống 2. Lựa chọn nào đang nhạy với dữ liệu?
6. Giải thích vì sao X không được đưa vào bảng điểm, và vì sao O2 không bị bỏ chỉ vì thấp hơn O1.
7. Tính kịch bản tỷ lệ sai cấp nếu O1 ngăn đúng hai lỗi đã nêu, giữ nguyên tập 14 lượt. Phân biệt dự kiến với kết quả thực tế.
8. Tính tiềm năng phút thao tác của O4 trên 14 lượt và nêu ít nhất ba giả định cần xác minh.
9. Đề xuất một kế hoạch kiểm chứng nhỏ cho O4, chỉ số theo dõi và dữ liệu cần giữ.
10. Một đề xuất khác cũng hứa giảm ba phút trên đúng phần tìm dữ liệu của O4. Có được cộng hai lợi ích thành sáu phút mỗi lượt không?

### Gợi ý tự đối chiếu

**Chất lượng và chờ.** Sai cấp lần đầu là 3/14 ≈ 21,43%. Chọn cấp sớm trong nhóm thiếu chứng từ là 2/4 = 50%. Mẫu số khác và bản chất khác nên không cộng. Hai lượt tiền sai được chặn đúng không phải lỗi phân cấp. Chờ trung bình của 10 lượt đã bắt đầu là 30 phút; bốn lượt mở có tuổi chờ 10, 20, 40, 70 phút, cần trình bày riêng cùng mốc chốt. Chưa có SLA để gọi chúng là vi phạm thời hạn.

**O3.** Vấn đề có bằng chứng là báo cáo bỏ các lượt mở. Thay đổi hiển thị tuổi chờ giúp tăng khả năng quan sát; tác động giảm chờ cần cơ chế phản ứng đã xác nhận và khả năng xử lý. Chỉ số có thể gồm độ đầy đủ dữ liệu mở, tuổi chờ và thời gian phản ứng theo định nghĩa phù hợp. Không tự tạo người chịu trách nhiệm hoặc thời hạn mới.

**Điểm số.** O1 = 4,00; O2 = 3,85; O4 = 2,90; O3 = 2,70. Nếu bằng chứng O4 xuống 2, O4 còn 2,65 và đứng sau O3. Điều đó gợi ý kiểm chứng thêm phạm vi hiệu quả của O4 có thể có giá trị quyết định.

**Ràng buộc.** X trái quy tắc từ 20 triệu do giám đốc duyệt, nên loại trước điểm số. O1/O2 đều sửa vi phạm đã xác nhận; điểm chỉ hỗ trợ thứ tự và phân bổ thực hiện, không biến vi phạm còn lại thành chấp nhận được.

**Kịch bản O1.** Còn 1/14 ≈ 7,14% nếu ngăn đúng hai lỗi và các điều kiện khác giữ nguyên. Giảm khoảng 14,29 điểm phần trăm, tương đương 66,67% số lỗi ban đầu. Đây là ước tính phản thực của tập giả lập, chưa là kết quả sau thay đổi và chưa giải thích lỗi 25 triệu.

**Kịch bản O4.** 14×3 = 42 phút thao tác nếu tác động áp dụng cho cả 14 lượt. Cần xác nhận mức giảm lặp được, chất lượng giữ nguyên, phạm vi áp dụng phù hợp và công việc không bị đẩy sang chặng khác. Cũng cần xem nguồn lực nào được giải phóng và có phải giới hạn đầu ra không.

**Kiểm chứng.** Có thể chọn các trường hợp có cơ cấu số tiền/hồ sơ được mô tả rõ, đo cùng định nghĩa thời gian trước/sau hoặc cách so sánh phù hợp, giữ các lượt bị loại và đang mở, theo dõi sai cấp/vi phạm thứ tự cùng thao tác. Phạm vi và điều kiện dừng cần được thống nhất theo yêu cầu thực tế. Nếu chỉ đo ba trường hợp thuận lợi, không hứa lợi ích cho toàn bộ quy trình.

**Lợi ích giao nhau.** Hai đề xuất cùng giảm đúng ba phút tìm dữ liệu có khả năng thay thế hoặc giao nhau. Cần phân tích phần độc lập và thử nghiệm kết hợp; không cộng thành sáu phút khi chưa chứng minh.

## 13. Hồ sơ quyết định cần để lại gì?

Một danh sách cơ hội đã xếp hạng nên giữ được:

- Vấn đề, phạm vi và bằng chứng nguồn của từng cơ hội.
- Điều kiện bắt buộc và các phương án đã loại, kèm lý do.
- Tác động dự kiến, giả định, công sức và phụ thuộc.
- Tiêu chí, trọng số, điểm và lý do, cùng kết quả độ nhạy quan trọng.
- Các lợi ích giao nhau và điều chưa đủ căn cứ.
- Quyết định thực hiện, thử nghiệm, khảo sát thêm hoặc xem lại khi có dữ liệu mới.
- Chỉ số và cách kiểm chứng kết quả sau thay đổi.

Xếp hạng có căn cứ giúp người quyết định thấy vì sao một cơ hội đáng làm và điều gì có thể làm thay đổi lựa chọn. Khi BA giữ riêng quy tắc bắt buộc, tác động dự kiến và mức bằng chứng, bảng điểm trở thành công cụ trao đổi có thể kiểm tra lại thay vì một con số che các giả định.