# Xây dựng thói quen luyện tập có phân tích và tổng kết

Giải nhiều bài chỉ có ý nghĩa khi bạn biết mình đã học được gì và điều gì vẫn chưa làm được một cách độc lập. Một lần được hệ thống chấm chấp nhận có thể đến từ thuật toán đã hiểu rõ, một mẫu mã quen thuộc hoặc lời giải vừa đọc. Những kết quả đó đều có thể hữu ích, nhưng chúng cung cấp bằng chứng khác nhau về năng lực.

Luyện tập có phân tích là tổ chức mỗi lần làm bài thành một vòng phản hồi: xác định mục tiêu, thử giải, thu thập bằng chứng, tìm nguyên nhân vướng mắc, thực hiện một thay đổi và kiểm tra lại thay đổi đó. Tổng kết không cần dài; nó cần dẫn đến một việc cụ thể trong lần luyện tiếp theo.

## 1. Tách kết quả bài làm khỏi năng lực đang luyện

Trong lập trình thi đấu, kết quả cuối cùng thường là số bài được chấp nhận, điểm hoặc thứ hạng. Để học hiệu quả, bạn cần theo dõi thêm những khả năng tạo ra kết quả đó:

- Đọc đúng yêu cầu, điều kiện biên và định dạng vào/ra.
- Dùng ràng buộc để loại bỏ thuật toán quá chậm hoặc quá tốn bộ nhớ.
- Tạo được mô hình, trạng thái hoặc bất biến phù hợp.
- Giải thích vì sao thuật toán đúng.
- Cài đặt nhất quán với ý tưởng.
- Tự tạo ca kiểm thử có khả năng phát hiện lỗi.
- Đọc phản hồi của hệ thống chấm và khoanh vùng nguyên nhân.
- Phân bổ thời gian và chọn bài khi thi có đồng hồ.

Một bài có thể thành công ở phần này nhưng thất bại ở phần khác. Ví dụ, bạn tìm đúng thuật toán `O(n log n)` nhưng dùng kiểu số không đủ lớn; vấn đề cần luyện tiếp là kiểm soát kiểu số và biểu thức trung gian, không nhất thiết phải học thêm một thuật toán mới.

Ngược lại, sửa được một dấu so sánh để bài được chấp nhận chưa bảo đảm bạn hiểu vì sao phải dùng dấu đó. Nếu không giải thích được điều kiện, lỗi có thể xuất hiện lại ở một bài có hình thức khác.

## 2. Đặt mục tiêu quan sát được cho từng buổi

Mục tiêu như “hôm nay học tốt hơn” khó dùng để đánh giá. Một mục tiêu có thể kiểm tra được thường chỉ rõ kỹ năng, phạm vi bài và bằng chứng cần tạo ra.

| Mục tiêu chung | Cách viết cụ thể hơn |
| --- | --- |
| Học quy hoạch động | Với hai bài nhỏ, tự xác định trạng thái, điều kiện đầu và thứ tự tính trước khi viết mã |
| Giảm nộp sai | Trước mỗi lần nộp, tự tạo ba ca gắn với những giả định dễ sai của chính lời giải |
| Cải thiện tốc độ | Đo riêng thời gian tìm ý tưởng và thời gian cài đặt trên một nhóm bài tương đương |
| Học đồ thị | Tự cài cách duyệt và giải thích cách tránh thăm lại đỉnh trên một bài cụ thể |
| Sửa lỗi tràn số | Tính cận của mọi tổng và tích quan trọng trước khi chọn kiểu dữ liệu |
| Thi tốt hơn | Làm một buổi có đồng hồ và ghi lại lúc đổi bài, cùng lý do đổi |

Chỉ nên chọn một trọng tâm chính cho buổi luyện ngắn. Bạn vẫn kiểm tra tính đúng, thời gian và bộ nhớ của lời giải, nhưng phần tổng kết sẽ tập trung vào điều đang muốn cải thiện.

Một mục tiêu nhỏ có thể là: “Sau buổi này, tôi giải thích được vì sao hai con trỏ dùng được khi các phần tử không âm, và tạo được một phản ví dụ khi giả định đó bị bỏ.” Nó rõ hơn việc chỉ ghi “đã làm một bài hai con trỏ”.

## 3. Chọn bài đủ để buộc phải suy nghĩ

### 3.1. Độ khó cần được đánh giá theo điểm nghẽn của bạn

Bài quá quen có thể phù hợp để luyện tốc độ cài đặt. Bài mới vừa sức phù hợp để luyện phát hiện ý tưởng. Bài quá xa kiến thức hiện tại có thể cần một buổi học nền tảng trước khi thử tiếp.

Không có một mức độ khó duy nhất tốt cho mọi buổi. Hãy chọn theo mục tiêu:

- Muốn luyện thao tác: dùng bài đã hiểu hoặc cấu trúc quen, giới hạn thời gian cài đặt.
- Muốn học một kỹ thuật: chọn bài có thể tập trung vào kỹ thuật đó, rồi làm biến thể để kiểm tra mức hiểu.
- Muốn luyện nhận dạng: chọn nhóm bài trộn chủ đề, tránh biết sẵn nhãn thuật toán.
- Muốn luyện chiến thuật thi: dùng bộ đề với đồng hồ, thông tin và quy tắc gần hình thức thi mục tiêu.

Biết trước nhãn “quy hoạch động” đã là một gợi ý. Kết quả khi làm một danh sách theo chủ đề và kết quả khi tự nhận ra kỹ thuật trong đề thi trộn không nên được xem là bằng chứng giống nhau.

### 3.2. Chọn bài tiếp theo từ nguyên nhân vừa phát hiện

Sau một bài sai, đừng vội chọn một bài ngẫu nhiên chỉ để tăng số lượng. Nếu vấn đề là không hiểu tính đơn điệu, bài tiếp theo nên giúp kiểm tra tính đơn điệu. Nếu vấn đề là cài đặt chậm nhưng ý tưởng đã rõ, hãy luyện một bài tương đương với yêu cầu tự viết từ đầu.

Một hàng đợi bài luyện nhỏ có thể chứa:

| Loại việc | Mục đích |
| --- | --- |
| Bài mới | Kiểm tra khả năng tìm lời giải khi chưa biết hướng |
| Bài đã xem gợi ý | Hoàn thiện phần hiểu còn thiếu |
| Bài cần giải lại | Kiểm tra xem có tự tái tạo được lập luận và mã hay không |
| Bài biến thể | Kiểm tra khả năng chuyển kiến thức sang điều kiện mới |
| Bài trong bộ đề có đồng hồ | Luyện phân bổ thời gian và quyết định đổi bài |

Không cần xếp sẵn quá nhiều bài. Một danh sách ngắn được cập nhật theo kết quả thực tế thường dễ thực hiện hơn một kế hoạch dài nhưng không còn khớp với điểm yếu hiện tại.

## 4. Trước khi cài đặt: tạo một bản phân tích ngắn

Bản phân tích không phải bài giải hoàn chỉnh để xuất bản. Nó là công cụ kiểm tra xem bạn đã hiểu đủ để bắt đầu viết mã chưa.

Có thể dùng sáu câu hỏi:

1. Đầu vào mô tả những đối tượng nào? Cần tính, tìm hoặc in đại lượng gì?
2. Những điều kiện nào dễ đọc sót: đoạn rỗng, phần tử trùng, số âm, đồ thị rời rạc, chỉ số bắt đầu từ đâu?
3. Ràng buộc lớn nhất của một test và tổng dữ liệu là bao nhiêu?
4. Lời giải đơn giản nhất là gì, và vì sao nó chưa đủ nhanh hoặc đủ ít bộ nhớ?
5. Ý tưởng cải thiện dựa trên tính chất nào? Tính chất đó được đảm bảo ở đâu trong đề?
6. Thời gian, bộ nhớ và phạm vi giá trị trung gian của lời giải dự kiến là bao nhiêu?

Ví dụ, nếu có `200000` phần tử và mỗi phần tử có trị tuyệt đối không quá `10^9`, tổng có thể đạt trị tuyệt đối `2 × 10^14`. Thông tin này nên xuất hiện trước khi cài đặt, để tránh chọn kiểu số nguyên có dấu 32 bit cho biến tổng.

Nếu chưa có lời giải nhanh, vẫn có thể viết hoặc mô tả lời giải chậm cho dữ liệu nhỏ. Nó giúp bạn kiểm tra hiểu đề và có thể dùng làm đối chứng khi kiểm thử lời giải tối ưu sau đó.

## 5. Trong lúc suy nghĩ: quản lý việc bị kẹt

### 5.1. Phân biệt đang khám phá với đang lặp lại

Thời gian chưa tìm ra lời giải không tự động là thời gian lãng phí. Bạn có thể đang tạo ví dụ, bác bỏ ý tưởng hoặc xây dựng một tính chất mới. Vấn đề xuất hiện khi bạn lặp lại cùng một suy nghĩ mà không tạo thêm bằng chứng.

Khi thấy mình bị kẹt, hãy viết rõ một trong các câu sau:

- “Tôi chưa tìm được cách mô hình hóa yêu cầu.”
- “Tôi có ý tưởng nhưng chưa chứng minh được bước này.”
- “Tôi có lời giải đúng cho dữ liệu nhỏ nhưng chưa giảm được độ phức tạp.”
- “Tôi đã biết thuật toán nhưng không cài đặt nhất quán được.”
- “Tôi có phản hồi sai nhưng chưa có ca tái hiện.”

Mỗi tình trạng cần một hành động khác nhau. Đọc thêm một thuật toán mới thường không giải quyết được việc bạn đang chạy nhầm tệp, cũng như tối ưu câu lệnh không giải quyết được thiếu một tính chất toán học.

### 5.2. Dùng mốc kiểm tra thay vì một thời hạn cứng cho mọi bài

Bạn có thể tự đặt mốc, chẳng hạn sau một khoảng thử độc lập sẽ dừng vài phút để đánh giá tiến độ. Khoảng này phải phù hợp với mục tiêu và độ khó; không có một số phút đúng cho mọi người.

Tại mốc kiểm tra, hỏi:

- Tôi vừa học thêm điều gì về bài?
- Ý tưởng nào đã bị bác bỏ bằng phản ví dụ?
- Tôi còn một hướng cụ thể để thử không?
- Đang thiếu kiến thức nền hay chỉ thiếu một bước suy luận?
- Tiếp tục bài này có phục vụ mục tiêu buổi luyện hơn lựa chọn khác không?

Nếu vẫn có hướng rõ ràng, có thể tiếp tục. Nếu thiếu một khái niệm nền tảng, chuyển sang học khái niệm đó có thể phù hợp hơn. Nếu đang mô phỏng thi, quyết định tiếp tục hay đổi bài còn phải tính đến thời gian còn lại và điểm có khả năng đạt.

### 5.3. Dùng gợi ý theo từng mức

Khi cần hỗ trợ, có thể tăng dần lượng thông tin:

1. Xác nhận lại cách hiểu đề hoặc một ví dụ.
2. Nhận một câu hỏi định hướng hoặc tính chất cần xem xét.
3. Biết nhóm thuật toán hoặc dạng trạng thái.
4. Đọc lập luận chính.
5. Đọc giả mã hoặc mã tham khảo khi phần cài đặt vẫn chưa rõ.

Đây là cách tổ chức học, không phải yêu cầu phải đi qua đủ năm mức. Nếu chủ đề hoàn toàn mới, đọc phần giải thích đầy đủ có thể hợp lý. Điều cần giữ là ghi đúng mức hỗ trợ đã dùng và sau đó kiểm tra xem bạn có thể tự tái tạo lời giải hay không.

Sau khi nhận được một gợi ý đủ hữu ích, hãy tạm dừng đọc và thử làm tiếp. Nếu chỉ đọc mã rồi chép lại, kết quả chạy đúng chưa cho biết bạn có khả năng tự suy luận hoặc cài đặt.

## 6. Trong lúc cài đặt: biến giả định thành điểm kiểm tra

Trước khi viết mã, ghi một vài bất biến hoặc quy ước quan trọng. Ví dụ:

- Đoạn đang xét là `[l, r)` hay `[l, r]`?
- Mảng có chỉ số từ `0` hay từ `1`?
- Biến tổng đại diện cho những phần tử nào?
- Trạng thái chưa tới được được biểu diễn bằng gì?
- Dữ liệu nào cần đặt lại khi sang test tiếp theo?

Khi cài đặt xong một phần, kiểm tra nó với ý nghĩa đã ghi. Việc này giúp phát hiện sự lệch nhau giữa ý tưởng và mã sớm hơn việc chờ một phản hồi sai từ hệ thống chấm.

Một thói quen hữu ích là tự giải thích bước cập nhật bằng lời. Nếu bạn nói “bỏ phần tử trái khỏi cửa sổ” nhưng mã lại tăng chỉ số trước khi trừ phần tử, hãy kiểm tra xem có đang trừ nhầm giá trị không. Mục tiêu là làm rõ quan hệ giữa trạng thái trước và sau câu lệnh.

Không cần viết ghi chú cho mọi dòng. Hãy ưu tiên các vị trí có quy ước dễ nhầm, điều kiện biên hoặc biểu thức có nguy cơ vượt phạm vi số.

## 7. Trước mỗi lần nộp: kiểm thử theo giả thuyết

“Chạy thêm vài test” là một chỉ dẫn quá mơ hồ. Một ca kiểm thử nên gắn với một lý do có thể làm lời giải sai.

| Giả thuyết lỗi | Ca kiểm thử có ích |
| --- | --- |
| Khởi tạo đáp án bằng 0 nhưng đáp án có thể âm | Dữ liệu toàn giá trị âm |
| Nhầm đoạn đóng và nửa mở | Đoạn một phần tử, đoạn chạm đầu hoặc cuối |
| Mất dữ liệu giữa nhiều test | Hai test liên tiếp có kích thước và cấu trúc rất khác nhau |
| Dùng sai tính đơn điệu | Ví dụ nhỏ có giá trị phá vỡ giả định đó, nếu đề cho phép |
| Tràn tổng hoặc tích | Nhiều giá trị gần cận lớn nhất |
| Cấu trúc đệ quy quá sâu | Cây hoặc chuỗi trạng thái có độ sâu lớn |
| Thuật toán chỉ nhanh trên dữ liệu thuận lợi | Dữ liệu gây nhiều thao tác nhất theo phân tích |

Các ca phải hợp lệ theo đề. Không dùng một dãy có số âm để kết luận thuật toán sai nếu đề chỉ cho số không âm; ca đó chỉ hữu ích khi đang nghiên cứu giới hạn áp dụng của thuật toán.

Với dữ liệu nhỏ, có thể so lời giải tối ưu với một lời giải chậm dễ kiểm chứng. Khi hai kết quả khác nhau, lưu đầu vào và tìm ví dụ nhỏ hơn vẫn giữ được lỗi. Ví dụ nhỏ thường làm giả định sai hiện ra rõ hơn.

## 8. Sau phản hồi của hệ thống chấm: ghi nguyên nhân, không chỉ ghi trạng thái

Các mã như WA, TLE, MLE, RE hoặc CE cho biết kiểu thất bại mà hệ thống quan sát được. Chúng chưa phải lời giải thích đầy đủ về nguyên nhân.

| Phản hồi hoặc biểu hiện | Câu hỏi chẩn đoán |
| --- | --- |
| Sai đáp án | Hiểu sai đề, thiếu trường hợp, lỗi mô hình hay lỗi cài đặt? |
| Vượt thời gian | Thuật toán quá chậm, có vòng lặp không dừng hay chi phí triển khai quá lớn? |
| Vượt bộ nhớ | Cấu trúc dữ liệu, bản sao, số đối tượng hay độ sâu lời gọi tăng ngoài dự kiến? |
| Lỗi khi chạy | Chỉ số ngoài phạm vi, chia cho 0, đệ quy sâu hay trạng thái không hợp lệ? |
| Lỗi biên dịch | Sai cú pháp, phiên bản, giao diện nộp bài hay thư viện không được hỗ trợ? |
| Được chấp nhận nhưng chưa hiểu | Có thể tự giải thích và cài lại hay mới chỉ tái hiện mã đã xem? |

Một ghi chú tốt đi từ biểu hiện đến giả thuyết và bằng chứng:

```text
Biểu hiện: sai trên một số dữ liệu có tổng lớn.
Giả thuyết: kiểu của biến cộng dồn không đủ rộng.
Ca tái hiện: ba giá trị 1000000000, tổng đúng là 3000000000.
Thay đổi: dùng kiểu đủ rộng cho biến tổng và kiểm tra phép toán trung gian.
Kiểm tra lại: ca tái hiện, dữ liệu nhỏ ngẫu nhiên và mẫu đều cho kết quả đúng.
```

Tránh ghi “do bất cẩn” như nguyên nhân cuối cùng. Cụm từ đó không cho biết thói quen nào cần thay đổi. Hãy thay bằng hành động quan sát được: chưa tính cận số, chưa kiểm tra dữ liệu toàn âm, chưa đặt lại mảng giữa các test hoặc chưa xác nhận biên dịch thành công.

Cũng cần tránh quy mọi lỗi về một nguyên nhân duy nhất quá sớm. Một chương trình có thể vừa tràn số vừa có thuật toán chưa đúng. Sau khi sửa một lỗi, cần kiểm tra các giả định còn lại.

## 9. Một ví dụ tổng kết từ bài sai đến hành động luyện tiếp

Xét bài tìm tổng lớn nhất của một đoạn con liên tiếp **không rỗng** trong dãy số nguyên. Giả sử `1 ≤ n ≤ 200000` và mỗi phần tử có trị tuyệt đối không quá `10^9`.

Một người học dùng ý tưởng duy trì tổng tốt nhất của đoạn kết thúc tại vị trí hiện tại, nhưng khởi tạo đáp án chung bằng `0`. Chương trình cho kết quả đúng ở mẫu có cả số dương và số âm, rồi bị sai trên hệ thống chấm.

### 9.1. Tìm ca tái hiện

Thử dãy:

```text
-5 -2 -8
```

Đáp án đúng là `-2`, vì đoạn phải không rỗng. Chương trình trả `0`, tương ứng với việc vô tình cho phép bỏ hết phần tử.

Ca nhỏ này chỉ ra mâu thuẫn giữa yêu cầu bài và giá trị khởi tạo. Không cần đổi sang một thuật toán phức tạp hơn để sửa nguyên nhân đó.

### 9.2. Viết lại ý nghĩa của trạng thái

Gọi `ending` là tổng lớn nhất của đoạn không rỗng kết thúc tại phần tử hiện tại. Với phần tử `x`, có hai khả năng: bắt đầu đoạn mới chỉ gồm `x`, hoặc nối `x` vào đoạn tốt nhất kết thúc ở vị trí trước.

```text
ending = max(x, ending + x)
best = max(best, ending)
```

Vì đoạn không rỗng và `n ≥ 1`, khởi tạo cả `ending` và `best` bằng phần tử đầu tiên, rồi xử lý các phần tử còn lại. Dùng kiểu đủ rộng cho tổng theo ràng buộc đã cho.

Điểm cần học không chỉ là “đừng khởi tạo bằng 0”. Trong bài cho phép đoạn rỗng, `0` có thể lại là giá trị hợp lý. Thói quen cần hình thành là gắn khởi tạo với ý nghĩa trạng thái và điều kiện của đề.

### 9.3. Tổng kết thành một việc có thể kiểm chứng

Một bản tổng kết ngắn có thể là:

```text
Điểm vướng: biến đáp án không khớp yêu cầu đoạn không rỗng.
Bằng chứng: dãy [-5, -2, -8] cho kết quả 0 thay vì -2.
Điều đã sửa: khởi tạo theo phần tử đầu; nêu rõ ý nghĩa trạng thái.
Thiếu sót kiểm thử: chỉ chạy ca có số dương.
Việc tiếp theo: làm một bài tối ưu có đáp án âm và tự xác định giá trị khởi tạo.
Lần ôn lại: giải thích công thức và cài lại mà không xem mã cũ.
```

Sau đó, kiểm tra cả `n = 1`, dãy toàn âm, toàn không âm, đáp án nằm giữa dãy và dữ liệu có tổng lớn. Đây là những ca liên quan đến các giả định của lời giải, không phải danh sách phải áp dụng nguyên xi cho mọi bài.

## 10. Phân biệt giải bù, xem lời giải và giải lại

### Giải bù sau buổi thi

Giải bù là tiếp tục những bài chưa hoàn thành sau khi hết giờ. Bạn có thể dành thêm thời gian, đọc gợi ý hoặc học kiến thức còn thiếu. Kết quả này giúp học tập, nhưng không nên cộng vào số bài đã giải trong thời gian thi khi đánh giá chiến thuật.

Chọn bài giải bù theo giá trị học được. Bài gần hoàn thành có thể giúp sửa một lỗ hổng rõ ràng; bài ở mức khó hơn có thể giúp học một kỹ thuật mới. Không bắt buộc hoàn thành toàn bộ bộ đề nếu điều đó chưa phù hợp với nền tảng hiện tại.

### Xem lời giải có chủ đích

Khi đọc lời giải, hãy tìm câu trả lời cho ba việc: tính chất then chốt là gì, vì sao cách làm đúng, và ràng buộc nào khiến độ phức tạp đó cần thiết. Sau đó đóng tài liệu và tự viết lại lập luận bằng lời của mình.

Nếu vẫn phải nhìn mã ở từng bước, hãy ghi bài ở trạng thái “đã tham khảo, chưa tự cài lại”. Cách ghi này giúp bạn chọn đúng việc cần ôn mà không làm sai ý nghĩa của kết quả.

### Giải lại để kiểm tra mức hiểu

Giải lại có ích khi không chỉ lặp lại thao tác vừa nhớ. Sau một khoảng phù hợp, thử phân tích và cài từ đầu. Nếu nhớ công thức nhưng không giải thích được, hãy quay lại ý nghĩa trạng thái hoặc chứng minh.

Bài biến thể là một phép kiểm tra khác: đổi điều kiện rỗng thành không rỗng, thêm số âm vào một bài vốn dùng tính không âm, hoặc thay truy vấn tĩnh bằng cập nhật. Không phải biến thể nào cũng dùng được thuật toán cũ; mục tiêu là phát hiện điều kiện áp dụng.

Giải lại thành công một bài đã biết vẫn chưa chứng minh bạn sẽ tự nhận dạng được kỹ thuật ở đề mới. Vì vậy, nên kết hợp ôn lại với bài mới có cùng ý tưởng nhưng cách trình bày khác.

## 11. Dùng nhật ký đủ ngắn để duy trì

Nhật ký không nên trở thành một công việc lớn hơn việc luyện bài. Một bản ghi có thể chỉ cần các trường sau:

```text
Bài / ngày:
Mục tiêu kỹ năng:
Kết quả trong thời gian tự đặt:
Mức hỗ trợ đã dùng:
Ý tưởng chính và điều kiện áp dụng:
Thời gian / bộ nhớ dự kiến:
Vướng mắc quan trọng nhất:
Ca lỗi hoặc bằng chứng:
Thay đổi đã kiểm tra:
Một việc tiếp theo:
```

Với bài giải suôn sẻ, có thể ghi rất ngắn. Với một lỗi mới hoặc một ý tưởng mới, ghi sâu hơn ở đúng phần có giá trị tái sử dụng.

Cố gắng dùng ngôn ngữ mô tả được kiểm chứng. “Không nghĩ ra” có thể được thay bằng “đã thử vét cạn `O(n²)` nhưng chưa tìm được cách trả lời truy vấn nhanh”. “Code chậm” có thể được thay bằng “mất phần lớn thời gian để sửa quy ước chỉ số không nhất quán”.

Khi một lỗi tái diễn, nối các lần xảy ra bằng cùng một mô tả nguyên nhân. Điều đó giúp bạn thấy một hành động phòng ngừa có thực sự hiệu quả hay chưa.

## 12. Tổng kết tuần bằng ít chỉ số có ý nghĩa

Số bài được chấp nhận là một chỉ số hoạt động, nhưng dễ bị ảnh hưởng bởi độ khó và lượng hỗ trợ. Bạn có thể dùng thêm một số quan sát sau, tùy mục tiêu:

| Chỉ số hoặc câu hỏi | Cách đọc hợp lý |
| --- | --- |
| Số bài tự giải trong một nhóm tương đương | Có tự tạo ý tưởng và hoàn thiện được nhiều hơn không? |
| Thời gian từ đọc đề đến có mô hình đúng | Khả năng phân tích có tiến bộ trên bài tương đương không? |
| Thời gian từ ý tưởng đúng đến chương trình ổn định | Điểm nghẽn có nằm ở cài đặt và kiểm thử không? |
| Các lỗi lặp lại | Hành động phòng ngừa có làm lỗi giảm hoặc biến mất không? |
| Số bài giải lại độc lập thành công | Kiến thức đã tham khảo có được chuyển thành khả năng tự làm không? |
| Cách dùng thời gian trong thi mô phỏng | Có dành quá lâu cho một bài chưa có hướng rõ ràng không? |

Không cần đo tất cả. Chọn một hoặc hai chỉ số gắn với trọng tâm hiện tại và dùng ghi chú định tính để giải thích chúng.

So sánh phải xét bối cảnh. Làm ít bài hơn trong một tuần nhiều chủ đề mới không tự động là thụt lùi. Thời gian giải nhanh hơn sau khi đã biết nhãn thuật toán không tương đương việc giải nhanh hơn trên một đề chưa gặp.

Nếu một chỉ số khiến bạn né bài cần học chỉ để giữ số đẹp, hãy điều chỉnh cách dùng nó. Mục đích là cung cấp phản hồi cho việc học, không phải thay mục tiêu học bằng một bảng đếm.

## 13. Một lịch luyện mẫu có cả thử thách và phản hồi

Giả sử bạn có khoảng sáu giờ mỗi tuần. Lịch dưới đây là một ví dụ để điều chỉnh, không phải mức bắt buộc:

| Hoạt động | Thời lượng minh họa | Sản phẩm mong đợi |
| --- | --- | --- |
| Một buổi theo kỹ thuật đang học | 90 phút | Một phân tích và lời giải cho bài phù hợp |
| Một buổi bài trộn chủ đề | 90 phút | Ghi lại cách nhận dạng hoặc điểm bị kẹt |
| Một buổi thi có đồng hồ | 120 phút | Kết quả trong giờ và các quyết định phân bổ thời gian |
| Giải bù hoặc giải lại một bài trọng tâm | 45 phút | Kiểm tra lỗ hổng đã phát hiện |
| Tổng kết tuần | 15 phút | Một ưu tiên cụ thể cho tuần sau |

Tổng thời gian là `360` phút. Nếu không đủ thời gian hoàn thành một bài, hãy lưu trạng thái để tiếp tục: hướng đã thử, điều chưa chứng minh, ca lỗi và bước kế tiếp. Một buổi ngắn vẫn có thể tạo ra tiến bộ rõ ràng mà chưa có lần nộp được chấp nhận.

Nếu lịch thực tế thay đổi, ưu tiên giữ vòng phản hồi thay vì cố bù toàn bộ số bài còn thiếu. Chẳng hạn, một buổi ngắn có thể chỉ dùng để tái hiện một lỗi và xác nhận bản sửa, hoặc tự giải thích lại một ý tưởng đã tham khảo.

## 14. Những thói quen cần điều chỉnh

| Thói quen | Vì sao làm phản hồi kém rõ | Điều chỉnh cụ thể |
| --- | --- | --- |
| Chỉ làm bài đã quen để tăng số lượng | Ít kiểm tra khả năng xử lý điều mới | Thêm bài mới hoặc bài trộn phù hợp mục tiêu |
| Đọc lời giải ngay khi thấy khó | Không biết phần nào mình có thể tự phát hiện | Thử độc lập có ghi nhận, rồi dùng hỗ trợ theo nhu cầu |
| Không bao giờ dùng gợi ý | Có thể mắc quá lâu ở kiến thức nền còn thiếu | Đánh giá điểm bị kẹt và học đúng phần thiếu |
| Chỉ ghi “WA rồi AC” | Không lưu được nguyên nhân và cách phòng ngừa | Ghi ca tái hiện, thay đổi và kết quả kiểm tra |
| Nộp lại sau sửa ngẫu nhiên | Không kiểm tra được một giả thuyết cụ thể | Nêu rõ lỗi nghi ngờ trước mỗi lần sửa |
| Đọc mã tham khảo rồi coi như đã tự giải | Không biết khả năng tái tạo độc lập | Ghi mức hỗ trợ và hẹn một lần giải lại |
| Lập lịch quá dày, bỏ phần tổng kết | Lỗi dễ lặp mà không được nhận ra | Dành một khoảng ngắn cố định để chọn hành động tiếp theo |
| Tổng kết chỉ bằng tự trách | Không tạo ra thay đổi có thể kiểm chứng | Mô tả thao tác đã thiếu và thêm điểm kiểm tra tương ứng |

Các điều chỉnh này không nhằm làm buổi luyện trở nên nặng nề. Chỉ cần giữ lại những bước giúp bạn thấy rõ hơn vì sao một lời giải thành công hoặc thất bại.

## 15. Bài tập tự kiểm tra

### Đề bài

**Bài 1 — Viết lại mục tiêu.** Chuyển câu “tuần này làm thật nhiều bài tìm kiếm nhị phân” thành một mục tiêu có thể kiểm chứng. Mục tiêu cần bao gồm tính chất cần hiểu, việc phải tự làm và bằng chứng hoàn thành.

**Bài 2 — Phân loại điểm vướng.** Bạn đã viết đúng thuật toán `O(n log n)` nhưng chương trình sai khi tổng vượt `2 × 10^9`. Nhật ký ghi “cần học thuật toán tốt hơn”. Nhận định này còn thiếu gì? Hãy đề xuất một hành động tiếp theo sát với bằng chứng hơn.

**Bài 3 — Đọc lời giải.** Sau 40 phút chưa có mô hình, bạn đọc một gợi ý và biết phải chuyển bài toán sang đồ thị. Bạn tự tìm tiếp cách giải và cài đặt thành công. Nên ghi mức hỗ trợ thế nào? Cần một hoạt động gì để kiểm tra khả năng tự nhận dạng về sau?

**Bài 4 — Tổng kết một lỗi.** Với bài tổng đoạn con không rỗng ở mục 9, hãy viết một bản ghi tối đa sáu dòng có đủ: yêu cầu bị bỏ sót, ca tái hiện, nguyên nhân, thay đổi, cách kiểm tra và việc cần luyện tiếp.

**Bài 5 — Đọc chỉ số.** Tuần trước bạn giải mười bài quen không cần gợi ý; tuần này giải bốn bài chủ đề mới, hai bài cần tham khảo. Có đủ dữ liệu để kết luận bạn học kém đi không? Cần thông tin gì để đánh giá sát mục tiêu hơn?

**Bài 6 — Lập vòng phản hồi.** Chọn một bài gần đây bạn chưa hoàn thành. Không cần giải ngay; trước hết viết rõ điểm bị kẹt, bằng chứng đã có, một hành động tiếp theo và cách biết hành động đó có hiệu quả.

### Gợi ý tự đối chiếu

1. Có thể đặt mục tiêu: tự xác định điều kiện đơn điệu, quy ước khoảng tìm kiếm và chứng minh hướng cập nhật ở hai bài chưa xem lời giải; dùng ca biên để kiểm tra. Không chỉ đếm số lần nộp được chấp nhận.
2. Cần xác nhận nguyên nhân bằng ca nhỏ có tổng lớn, kiểm tra kiểu của biến và biểu thức trung gian. Hành động phù hợp là tính cận trước khi chọn kiểu và kiểm tra lại ca lỗi, thay vì mặc định đổi thuật toán.
3. Ghi rằng đã dùng gợi ý mô hình hóa sang đồ thị, còn phần lựa chọn thuật toán và cài đặt đã tự làm. Sau đó thử một bài mới có mô hình liên quan nhưng không biết sẵn nhãn, đồng thời giải thích vì sao mô hình đúng.
4. Bản ghi nên chỉ ra rằng đoạn phải không rỗng, dãy `[-5, -2, -8]` cho đáp án `-2`, khởi tạo `0` đã ngầm cho phép đoạn rỗng, và cần khởi tạo theo trạng thái hợp lệ. Kèm kiểm tra `n = 1`, toàn âm và một bài biến thể để ôn.
5. Chưa đủ. Cần xét độ khó, độ mới, mục tiêu tuần, thời gian, mức hỗ trợ và khả năng giải lại độc lập. Hai tập bài không tương đương nên không thể chỉ so số lượng.
6. Hành động nên cụ thể như “tạo phản ví dụ cho lựa chọn tham lam đang nghi ngờ” hoặc “đối chiếu hai lời giải trên mọi dãy nhỏ trong một phạm vi”. “Cố nghĩ thêm” chưa chỉ ra việc sẽ làm và bằng chứng cần thu được.

Khi kết thúc một buổi luyện, điều quan trọng là bạn biết bước tiếp theo của mình. Một ca lỗi đã hiểu, một tính chất đã chứng minh hoặc một lời giải đã tự tái tạo đều có thể trở thành nền cho lần luyện sau, nếu được gắn với hành động rõ ràng và kiểm tra lại.