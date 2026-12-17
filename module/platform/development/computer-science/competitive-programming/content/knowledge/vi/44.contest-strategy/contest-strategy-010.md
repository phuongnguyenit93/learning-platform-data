# Tổng kết quyết định chiến thuật sau mỗi kỳ thi

Một kỳ thi không chỉ kiểm tra bạn biết bao nhiêu thuật toán. Nó còn kiểm tra cách bạn chọn bài, ước lượng độ khó, phân bổ thời gian, xử lý lần nộp sai và quyết định khi nào nên rời một hướng giải. Tổng kết chiến thuật là xem lại **những lựa chọn đó trong điều kiện thông tin lúc thi**, rồi biến điều rút ra thành một thay đổi có thể thử ở kỳ tiếp theo.

Mục tiêu không phải chứng minh rằng “giá như làm bài D trước thì đã thắng”. Mục tiêu là làm cho quyết định tiếp theo có căn cứ hơn, ít tốn thời gian vô ích hơn và phù hợp hơn với thể thức chấm điểm.

## 1. Sau bài học, bạn cần làm được gì?

- Dựng lại diễn biến kỳ thi từ thời gian, lần nộp và ghi chú thay vì chỉ dựa vào cảm giác.
- Phân biệt lỗi kiến thức, lỗi cài đặt và lỗi ra quyết định.
- Đánh giá một lựa chọn theo dữ kiện có sẵn lúc chọn, không chỉ theo kết quả cuối.
- Chọn một hoặc hai thay đổi chiến thuật có điều kiện áp dụng rõ ràng.
- Kiểm tra xem thay đổi đó có hữu ích qua các kỳ thi luyện tương đối tương đồng.

Bài học áp dụng cho cả thi cá nhân và thi đội. Với thi đội, cần ghi thêm người xử lý từng bài, việc chuyển giao thông tin và thời gian sử dụng máy.

## 2. Tổng kết cái gì, không chỉ tổng kết điểm số?

Điểm số là kết quả cuối, nhưng không tự giải thích được nguyên nhân.

| Tầng quan sát | Ví dụ | Câu hỏi cần trả lời |
|---|---|---|
| Kết quả | Giải được 3 bài, có 2 lần nộp sai | Điều gì đã xảy ra? |
| Diễn biến | Dành 55 phút cho C nhưng không có lời giải hoàn chỉnh | Thời gian đã đi đâu? |
| Quyết định | Tiếp tục C dù chưa chứng minh được ý tưởng | Vì sao đã chọn như vậy? |
| Quy tắc cần thử | Sau một khoảng không có tiến triển, dành vài phút xem lại bài khác | Lần sau sẽ thay đổi hành vi nào? |

Một bản tổng kết chỉ ghi “thiếu kiến thức đồ thị, cần luyện thêm” chưa đủ nếu vấn đề thực tế là bỏ qua một bài dễ hơn. Ngược lại, đổi chiến thuật cũng không thay thế được việc học thuật toán mà bạn chưa biết.

### Phân loại theo nguyên nhân, không theo mã lỗi

- **Kiến thức hoặc mô hình hóa:** không nhận ra điều kiện để dùng thuật toán, không hiểu cách biến đổi bài toán.
- **Cài đặt hoặc kiểm thử:** ý tưởng đúng nhưng sai chỉ số, tràn số, thiếu ca biên.
- **Chiến thuật:** chọn bài không có căn cứ, cố bám hướng đã bế tắc, nộp khi chưa kiểm tra tối thiểu.
- **Quy trình hoặc phối hợp:** không ghi ý tưởng khi bàn giao, hai người cùng làm một phần mà không biết, mất thời gian tìm mã nguồn.

Một lần Wrong Answer có thể liên quan đến nhiều nhóm. Chẳng hạn, lỗi ở phần tử đầu mảng là lỗi cài đặt; việc nộp ngay dù chưa chạy ca nhỏ nhất là điểm cần sửa trong quy trình. Hãy xác định cả lỗi trực tiếp lẫn điều kiện khiến lỗi lọt qua.

## 3. Giữ lại bằng chứng với chi phí thấp

Không cần biến lúc thi thành buổi ghi chép. Một vài dấu mốc ngắn là đủ:

```text
12: A accepted.
45: B accepted; WA do thiếu trường hợp n = 1.
45: Chọn C, ước lượng 20 phút, chưa có chứng minh tham lam.
65: C chưa có quy tắc chọn; tiếp tục vì nghĩ gần ra.
100: Chuyển D, cần sắp xếp + tổng tiền tố.
135: D WA; kiểm tra phần tử trùng nhau.
148: D accepted. Quay lại C.
```

Các con số là phút đã trôi qua từ đầu kỳ thi, không phải đồng hồ thực.

Những nguồn nên giữ lại:

1. Lịch sử nộp: thời gian, bài, ngôn ngữ và kết quả chấm.
2. Mã nguồn ở các lần nộp quan trọng nếu nền tảng còn lưu.
3. Ghi chú ngắn về bài đang làm và lý do đổi bài.
4. Thể thức tính điểm, hình phạt và thời lượng kỳ thi.

Lịch sử nộp không cho biết toàn bộ thời gian suy nghĩ. Không có lần nộp trong 40 phút không đồng nghĩa bạn không làm việc. Nếu phải nhớ lại một khoảng thời gian, ghi rõ “ước lượng”, đừng biến nó thành dữ liệu chính xác.

Với thi đội, có thể thêm dấu mốc “bắt đầu dùng máy”, “đang chờ máy”, “bàn giao cho ai”. Không cần ghi tên người để quy trách nhiệm; cần biết chỗ nào công việc bị nghẽn.

## 4. Quy trình tổng kết hai lượt

### Lượt 1: Chốt dữ kiện trước khi đọc lời giải

Thực hiện khi còn nhớ diễn biến và đã đủ bình tĩnh để mô tả sự việc.

- Ghi kết quả và quy tắc tính điểm.
- Dựng đường thời gian cho những khoảng đáng chú ý.
- Chọn tối đa vài quyết định ảnh hưởng lớn.
- Ghi điều mình tin vào lúc đó, kể cả ước lượng sai.

Làm bước này trước khi đọc editorial giúp tránh ký ức bị “sửa lại” bởi đáp án. Sau khi biết D chỉ cần một phép biến đổi quen thuộc, bạn rất dễ nghĩ rằng điều đó vốn hiển nhiên trong lúc thi.

### Lượt 2: Bổ sung kiến thức và chọn thay đổi

Sau đó mới đọc lời giải, xem lại mã, tái hiện lỗi và giải bù khi cần.

Tách rõ:

- **Biết trong lúc thi:** có thể dùng để đánh giá quyết định.
- **Biết sau kỳ thi:** dùng để bổ sung kiến thức và thiết kế cách nhận diện tốt hơn.
- **Chưa xác minh:** không dùng làm kết luận chắc chắn.

Không cần giải bù toàn bộ đề mới có thể tổng kết chiến thuật. Tuy nhiên, nếu nhận định phụ thuộc vào việc một bài có thực sự giải được bằng kiến thức hiện có hay không, cần kiểm tra điều đó trước khi khẳng định.

## 5. Phân tích một quyết định như một tình huống lựa chọn

Với mỗi quyết định quan trọng, dùng sáu câu hỏi:

1. **Thời điểm nào?** Còn bao nhiêu phút, đã đạt kết quả gì?
2. **Biết những gì?** Đã hiểu đề tới đâu, có chứng minh chưa, đã có mã hay chưa?
3. **Có lựa chọn nào thực sự khả thi?** Tiếp tục, đổi bài, kiểm thử, đọc lại đề hay nhờ đồng đội kiểm tra?
4. **Vì sao chọn phương án đó?** Dựa vào ràng buộc, tiến triển hay cảm giác?
5. **Kết quả và chi phí là gì?** Tiêu tốn thời gian nào, mở khóa được gì, bỏ lỡ việc gì?
6. **Cần thay đổi dấu hiệu hoặc quy tắc nào?** Viết thành hành động quan sát được.

Điểm quan trọng là đánh giá **chất lượng quyết định** riêng với **kết quả**:

| | Kết quả thuận lợi | Kết quả không thuận lợi |
|---|---|---|
| Có căn cứ tốt | Giữ cách làm, tiếp tục kiểm chứng | Kiểm tra giả định; không vội bỏ quy tắc chỉ vì một lần thất bại |
| Căn cứ yếu | Nhận diện yếu tố may mắn, không biến nó thành thói quen | Sửa điều kiện lựa chọn và cách theo dõi tiến triển |

Một lần nộp đoán được Accepted không chứng minh rằng bỏ kiểm thử là đúng. Một quyết định đổi bài hợp lý vẫn có thể không mang lại bài giải mới.

### Tiến triển phải có thứ kiểm tra được

“Cảm thấy gần ra” rất khó đối chiếu. Dấu hiệu cụ thể hơn gồm:

- Có được bất biến hoặc mệnh đề cần chứng minh.
- Loại bỏ một hướng bằng phản ví dụ.
- Chốt thuật toán với độ phức tạp phù hợp giới hạn.
- Hoàn thành một phần mã đã kiểm tra độc lập.
- Tìm được ca nhỏ nhất làm chương trình sai.

Không có lời giải hoàn chỉnh chưa chắc là đứng yên. Nhưng lặp lại cùng một giả định mà không tạo thêm bằng chứng là dấu hiệu nên xem xét lại việc tiếp tục.

## 6. Ví dụ xuyên suốt: ba bài Accepted vẫn có điều cần sửa

Xét một kỳ thi giả định dài **180 phút**, có bốn bài A, B, C, D. Quy tắc trong ví dụ:

- Xếp hạng trước hết theo số bài Accepted, nhiều hơn là tốt hơn.
- Nếu số bài bằng nhau, tổng penalty nhỏ hơn là tốt hơn.
- Penalty mỗi bài đã giải bằng phút Accepted cộng 20 phút cho mỗi lần nộp sai trước đó.
- Bài chưa Accepted không đóng góp penalty. Ví dụ không có lỗi biên dịch.

Đây là quy tắc riêng của tình huống học tập; khi tổng kết kỳ thi thật, luôn dùng đúng quy tắc của kỳ thi đó.

### 6.1. Dựng lại diễn biến

| Khoảng thời gian | Hoạt động chính | Kết quả |
|---|---|---|
| 0–12 | Xem lướt đề và giải A | A Accepted phút 12 |
| 12–45 | Giải B | Wrong Answer phút 32, Accepted phút 45 |
| 45–65 | Tìm lời giải C | Chưa có quy tắc chọn được chứng minh |
| 65–100 | Tiếp tục C | Vẫn chưa chốt thuật toán |
| 100–148 | Giải D | Wrong Answer phút 135, Accepted phút 148 |
| 148–180 | Quay lại C | Chưa giải được khi hết giờ |

Penalty được tính như sau:

- A: (12).
- B: (45 + 20 = 65).
- D: (148 + 20 = 168).
- Tổng: (12 + 65 + 168 = 245).

Kết quả là **3 bài, penalty 245**. C không Accepted nên không cộng penalty, nhưng vẫn tiêu tốn thời gian thi. “Không bị phạt điểm” không có nghĩa là “không có chi phí”.

### 6.2. Nhìn lại quyết định tại phút 45

Ghi chú lúc thi cho thấy:

- C được ước lượng cần 20 phút nhưng mức tin cậy thấp, chưa có chứng minh cho hướng tham lam.
- D được ước lượng cần 30 phút, mức tin cậy trung bình; người thi nhận ra hướng sắp xếp và tổng tiền tố nhưng chưa kiểm tra hết chi tiết.
- Người thi chọn C vì con số 20 nhỏ hơn 30 và thấy nhiều người đã giải C.

Chọn C không tự động là sai. Hai ước lượng đều chưa chắc chắn. Điều thiếu là **điểm kiểm tra lại giả định**: sau 20 phút mà vẫn chưa có quy tắc chọn, dự báo “20 phút” đã không còn đáng tin.

Số người giải một bài là tín hiệu phụ. Nó có thể giúp ưu tiên việc đọc, nhưng không thay thế việc kiểm tra liệu bản thân đã có hướng giải phù hợp hay chưa.

### 6.3. Quyết định đáng sửa nằm ở phút 65

Tại phút 65:

- C đã dùng hết khoảng thời gian dự kiến.
- Chưa có tiến triển kiểm chứng được để xác nhận rằng lời giải sắp hoàn tất.
- D vẫn là một lựa chọn chưa được xem xét lại đầy đủ.
- Còn 115 phút, đủ để dành một khoảng ngắn đánh giá lại.

Thay vì kết luận “phải bỏ C”, bản tổng kết nên viết:

> Khi hết ước lượng ban đầu mà chưa chốt được mô hình, tôi đã tiếp tục thêm 35 phút chỉ vì cảm giác gần ra. Lần tới, tôi sẽ dành tối đa 5 phút đọc lại một bài thay thế trước khi quyết định tiếp tục.

Khoảng 65–100 là **35 phút cần xem xét**, không được mặc định là 35 phút hoàn toàn vô ích. Nếu trong khoảng đó có phản ví dụ quan trọng hoặc một bổ đề có thể dùng tiếp, phải ghi nhận giá trị ấy.

Cũng không thể khẳng định “đổi sang D ở phút 65 chắc chắn sẽ Accepted ở phút 113”. Phép tính đó giả định thời gian giải D luôn là 48 phút và trạng thái tập trung không đổi. Ta chỉ có căn cứ để thử một quy trình đánh giá lại sớm hơn, không có dữ liệu để khẳng định một kết quả phản thực tế chính xác.

### 6.4. Hai lần Wrong Answer cần kết luận riêng

- B sai vì thiếu trường hợp (n = 1). Cần bổ sung ca nhỏ nhất vào bộ kiểm thử trước nộp.
- D sai khi có phần tử trùng nhau. Cần kiểm tra lại điều kiện so sánh và tạo một ca có nhiều giá trị bằng nhau.

Nếu cả hai lần đều do nộp trước khi chạy bộ kiểm thử tối thiểu, có thể thử một thay đổi quy trình chung. Nhưng không nên gộp mọi Wrong Answer thành “cần cẩn thận hơn”.

Việc quay lại C ở phút 148 cũng không nhất thiết là sai. Nếu A, B, D đều đã Accepted, không có lựa chọn khác và còn 32 phút, thử tiếp C có thể là hành động hợp lý dù cuối cùng không thành công.

## 7. Tôn trọng thể thức khi đánh giá chiến thuật

Không có một tiêu chí duy nhất đúng cho mọi kỳ thi.

### Thi theo số bài và penalty

Cần xem cả thời điểm có bài Accepted, số lần sai của bài đã giải và cơ hội lấy thêm bài. Giảm vài phút penalty không nhất thiết đáng đổi lấy việc bỏ qua cơ hội giải thêm một bài.

Khi so sánh hai phương án, xét mục tiêu theo đúng thứ tự của bảng xếp hạng, không cộng tùy ý số bài với số phút thành một điểm tổng hợp.

### Thi theo điểm và nhóm kiểm thử

Cần xem điểm chắc chắn, phần điểm tăng thêm dự kiến và rủi ro mất phần đang có. Một bài chưa đạt toàn bộ điểm vẫn có thể là khoản đầu tư hợp lý.

Ví dụ, dành thêm 20 phút để có cơ hội tăng từ 40 lên 70 điểm phải được so với các cơ hội tăng điểm khác. Không thể kết luận “bài chưa giải trọn là thời gian bỏ phí”.

### Thi có trừ điểm hoặc nhiều lần nộp

Phải ghi chính xác cách lần nộp ảnh hưởng đến điểm, lần nào được tính, và nền tảng lấy kết quả tốt nhất hay kết quả sau cùng. Cùng hành vi nộp thử có thể có chi phí rất khác nhau giữa hai thể thức.

## 8. Biến phát hiện thành một thử nghiệm nhỏ

Một thay đổi tốt có bốn phần:

```text
Dấu hiệu kích hoạt → Hành động → Giới hạn áp dụng → Cách kiểm tra
```

Ví dụ:

| Phát hiện | Quy tắc cần thử | Cách kiểm tra sau thi |
|---|---|---|
| Bám bài dù chưa có mô hình | Sau 15 phút không tạo thêm mốc tiến triển, dành tối đa 5 phút xem lại bài thay thế | Ghi thời điểm kích hoạt, có đổi lựa chọn không và lý do |
| Nộp thiếu ca biên | Trước lần nộp đầu, chạy ca nhỏ nhất, ca có giá trị trùng và một ca tự tính được | Đối chiếu loại lỗi lọt qua, ghi thêm thời gian kiểm thử |
| Ước lượng quá tự tin | Ghi khoảng thời gian dự kiến và mức tin cậy thay vì một con số đơn lẻ | So sánh với thời gian thực tế, tách phần suy nghĩ và sửa lỗi nếu có thể |
| Đội bị chờ máy | Người chuẩn bị lên máy ghi ngắn ý tưởng và ca kiểm thử trước khi nhận máy | Ghi thời gian chờ và số lần phải dừng để hỏi lại |

Các mốc 15 phút, 5 phút ở đây chỉ là **tham số thử nghiệm**, không phải quy luật. Một bài cần chứng minh sâu có thể đòi hỏi khối suy nghĩ dài hơn; đổi bài liên tục cũng làm mất tập trung.

Khi báo động xuất hiện, hành động là **đánh giá lại**, không phải buộc bỏ bài. Nếu vừa tìm được bất biến quan trọng và đã biết bước tiếp theo, việc tiếp tục có căn cứ khác với lặp lại hướng cũ.

Chỉ chọn một hoặc hai thay đổi cho kỳ tới. Đổi đồng thời thứ tự đọc đề, cách ghi chú, cách kiểm thử và cách dùng thời gian khiến bạn khó biết điều gì thực sự có tác dụng.

## 9. Đo đúng thứ để tránh tự đánh lừa

Có thể theo dõi một số chỉ dấu, nhưng luôn đọc cùng bối cảnh:

- Thời gian đến bài Accepted đầu tiên.
- Tổng khoảng thời gian chưa tạo được tiến triển kiểm chứng được.
- Số lần nộp sai theo nguyên nhân.
- Chênh lệch giữa khoảng thời gian dự kiến và thực tế.
- Số lần quy tắc mới được kích hoạt và hành động đã thực hiện.
- Với thi đội: thời gian chờ máy và số lần bàn giao thiếu thông tin.

Không dùng riêng số lần nộp sai làm mục tiêu tối ưu. Không nộp gì sẽ có số lần sai bằng không, nhưng không giúp giải bài. Tương tự, Accepted đầu tiên chậm hơn có thể chấp nhận được nếu tổng thể lấy thêm bài.

Có thể thử quy tắc qua ba kỳ luyện tương đối tương đồng, rồi đọc lại cả số liệu lẫn ghi chú. Ba kỳ chỉ là một đợt quan sát ban đầu, không đủ để chứng minh quan hệ nhân quả. Đề khác độ khó, kiến thức mới học, sức khỏe và đồng đội đều có thể làm kết quả đổi khác.

Nếu muốn đánh giá quy trình thi, ưu tiên đề chưa biết lời giải. Giải lại chính đề đã xem editorial phù hợp để luyện kỹ năng, nhưng không còn là phép đo công bằng cho khả năng chọn bài trong điều kiện chưa biết.

## 10. Mẫu tổng kết có thể dùng ngay

```text
KỲ THI:
Thời lượng, thể thức, mục tiêu cá nhân/đội:
Kết quả chính thức:

1. Dữ kiện
- Các lần Accepted và lần nộp sai đáng chú ý:
- Các khoảng suy nghĩ/cài đặt/kiểm thử:
- Phần thời gian nào là ước lượng:

2. Quyết định quan trọng
- Thời điểm, trạng thái hiện tại:
- Thông tin biết lúc đó:
- Lựa chọn khả thi:
- Lựa chọn đã làm và lý do:
- Kết quả thực tế:
- Điều chỉ biết sau thi:

3. Nguyên nhân
- Kiến thức/mô hình hóa:
- Cài đặt/kiểm thử:
- Chiến thuật/quy trình:
- Bằng chứng cho kết luận:

4. Thay đổi cho kỳ tới
- Chỉ chọn 1–2 thay đổi:
- Dấu hiệu kích hoạt:
- Hành động và giới hạn:
- Dữ liệu cần ghi:
- Khi nào xem lại, giữ, sửa hoặc bỏ quy tắc:

5. Việc học riêng
- Bài cần giải bù hoặc kiến thức cần bổ sung:
- Ca kiểm thử/lỗi cần lưu lại:
```

Với thi đội, mỗi người có thể ghi điều mình thấy trước rồi mới tổng hợp. Dùng câu “Từ phút 70 đến 85, lời giải không được bàn giao nên người cài đặt phải đọc lại” thay cho “Bạn X phối hợp kém”. Câu đầu chỉ ra một cơ chế có thể sửa.

## 11. Bài tập tự đối chiếu

### Tình huống

Trong kỳ thi theo số bài và penalty 20 phút cho mỗi lần sai trước Accepted:

- Kỳ thi dài 120 phút.
- A Accepted phút 18, không có lần nộp sai.
- B Wrong Answer phút 48, Accepted phút 66.
- Từ phút 66 đến 106, bạn làm C nhưng không nộp.
- Ở phút 81, ghi chú là “chưa có bất biến, thử lại cùng hướng”.
- D đã được đọc sơ; bạn cho rằng cần 15–25 phút nhưng chưa kiểm tra chi tiết.
- Từ phút 106 đến 120, bạn chuyển D, chưa hoàn thành.

Hãy làm bốn việc trước khi đọc phần gợi ý:

1. Tính kết quả và tổng penalty.
2. Chọn một thời điểm nên xem xét lại quyết định.
3. Nêu một kết luận không thể rút ra từ dữ liệu.
4. Viết một quy tắc thử nghiệm cho kỳ tới, có dấu hiệu kích hoạt và cách ghi nhận.

### Gợi ý tự đối chiếu

1. Có 2 bài Accepted. Penalty là (18 + (66 + 20) = 104). C và D chưa Accepted nên không góp penalty theo quy tắc đã cho.
2. Phút 81 là một điểm hợp lý để đánh giá lại: đã làm C được 15 phút, chưa có bất biến và đang lặp hướng cũ. Có thể đọc kỹ D trong một khoảng ngắn rồi so sánh lựa chọn; không bắt buộc đổi ngay.
3. Không thể kết luận đổi D ở phút 81 chắc chắn sẽ có 3 bài. Ước lượng 15–25 phút chưa được xác minh và có thể bỏ sót phần khó.
4. Một quy tắc phù hợp: “Nếu 15 phút chưa tạo thêm mốc tiến triển, dành tối đa 5 phút đánh giá một bài thay thế. Ghi thông tin mới và lý do tiếp tục hay đổi.” Sau thi, kiểm tra quy tắc có được thực hiện không, có giảm các khoảng lặp hướng hay không và đã tiêu tốn bao nhiêu thời gian chuyển ngữ cảnh.

Một đáp án khác vẫn hợp lý nếu dựa vào dữ kiện và không biến điều chưa biết thành chắc chắn.

## 12. Những kết luận nên tránh

- **“Đáng lẽ phải biết bài đó dễ.”** Hãy chỉ ra dấu hiệu nào có thể nhận ra trước khi biết đáp án.
- **“Đã bỏ 40 phút thì phải làm tiếp.”** Thời gian đã dùng không tự làm tăng giá trị của phút tiếp theo; kiến thức hoặc mã đã có mới có thể làm điều đó.
- **“Cứ 15 phút là đổi bài.”** Báo động để xem xét lại khác với lịch đổi bài máy móc.
- **“Lần này thứ hạng tăng nên chiến thuật mới chắc chắn đúng.”** Cần xem mức độ đề, đối thủ và việc thực hiện quy tắc.
- **“Tôi thiếu bình tĩnh.”** Hãy chuyển thành dấu hiệu quan sát được, chẳng hạn nộp lại mà không có giả thuyết lỗi hoặc đọc scoreboard nhiều lần nhưng không đổi kế hoạch.
- **“Lần tới sẽ cẩn thận hơn.”** Thay bằng một bước cụ thể, như chạy ca nhỏ nhất trước khi nộp.

## Kết luận

Một bản tổng kết chiến thuật hữu ích đi theo chuỗi:

**Dữ kiện → Quyết định lúc đó → Nguyên nhân có bằng chứng → Thay đổi nhỏ → Kiểm chứng ở kỳ tiếp theo.**

Đừng chỉ lưu đáp án đúng của bài toán. Hãy lưu cả lý do bạn chọn bài, dấu hiệu bạn đã bỏ qua và quy tắc bạn muốn thử. Nhờ vậy, mỗi kỳ thi vừa tạo thêm kiến thức, vừa cải thiện cách sử dụng thời gian, bộ nhớ và hệ thống chấm để đạt kết quả tốt hơn trong kỳ sau.
