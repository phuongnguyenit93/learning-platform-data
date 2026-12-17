# Các dạng bài, định dạng kỳ thi và cách tính kết quả

Một bài lập trình thi đấu không chỉ yêu cầu tìm ra thuật toán đúng. Bạn còn phải nhận biết cách bài tương tác với hệ thống chấm, tuân thủ giới hạn thời gian và bộ nhớ, rồi chọn cách làm bài phù hợp với luật tính kết quả của kỳ thi. Cùng một lời giải chưa xử lý được dữ liệu lớn có thể nhận điểm ở kỳ thi chia bài thành các nhóm kiểm thử, nhưng không giúp tăng số bài được chấp nhận ở kỳ thi chỉ tính bài giải trọn vẹn.

Bài học này giúp bạn phân biệt ba lớp thông tin: **dạng bài cần giải**, **cách tổ chức kỳ thi** và **cách hệ thống xếp hạng**. Từ đó, bạn có thể đọc thể lệ, phân bổ thời gian, tự tạo ca kiểm thử và diễn giải phản hồi từ hệ thống chấm mà không nhầm điểm của bài với thứ hạng của thí sinh.

## 1. Ba câu hỏi trước khi bắt đầu

Khi mở một kỳ thi, hãy tìm câu trả lời cho ba câu hỏi độc lập:

1. **Nộp gì và chấm như thế nào?** Mã nguồn, tệp kết quả, câu trả lời ngắn hay chương trình tương tác?
2. **Thi theo điều kiện nào?** Cá nhân hay đội, thời lượng bao lâu, có được dùng tài liệu và thư viện nào, có giai đoạn bổ sung hay không?
3. **Kết quả được tính ra sao?** Số bài được chấp nhận, tổng điểm, tổng thời gian phạt hay một chỉ số chất lượng khác?

Không nên suy toàn bộ thể lệ từ tên một nền tảng hoặc phong cách kỳ thi. Một hệ thống có thể tổ chức nhiều kiểu thi, và ban tổ chức có thể cấu hình luật riêng. Ví dụ, “có điểm từng bài” chưa cho biết điểm cuối cùng lấy từ lần nộp tốt nhất hay lần nộp cuối cùng.

| Thông tin | Ảnh hưởng trực tiếp |
| --- | --- |
| Giới hạn thời gian và bộ nhớ | Độ phức tạp khả thi và cách biểu diễn dữ liệu |
| Giới hạn kích thước dữ liệu | Thuật toán nào có thể chạy đủ nhanh |
| Cách chấm từng test hoặc nhóm test | Khi nào lời giải một phần có giá trị |
| Cách gộp các lần nộp | Có nên giữ bản lời giải đang đạt điểm và thử bản khác |
| Quy định phạt lần nộp sai | Chi phí của việc nộp để thử |
| Thời gian đóng băng bảng xếp hạng | Mức độ đầy đủ của thông tin đang nhìn thấy |

## 2. Các dạng bài theo cách nhận dữ liệu và trả kết quả

### 2.1. Bài vào/ra thông thường

Đây là dạng quen thuộc nhất: chương trình đọc dữ liệu đầu vào, tính toán và in kết quả theo định dạng đề bài. Hệ thống chạy chương trình với những bộ dữ liệu mà thí sinh thường không được biết trước.

Ví dụ, đề cho một dãy số và yêu cầu in tổng lớn nhất của một đoạn liên tiếp. Bạn phải xác định thuật toán từ ràng buộc, đọc đủ dữ liệu và in đúng kết quả. Với dãy có toàn số âm, đáp án có thể khác nhau tùy đề có cho phép chọn đoạn rỗng hay không; đây là chi tiết của đặc tả, không phải điều có thể đoán từ ví dụ mẫu.

Hai cách kiểm tra đầu ra thường gặp là:

- **So khớp với đáp án:** hệ thống đối chiếu kết quả bạn in với kết quả chuẩn, theo quy tắc xử lý khoảng trắng và định dạng đã cấu hình.
- **Dùng bộ kiểm tra riêng:** hệ thống kiểm tra điều kiện hợp lệ của đáp án. Một bài yêu cầu in bất kỳ thứ tự topo hợp lệ có thể có nhiều đáp án đúng; không cần trùng hệt một thứ tự mẫu.

Với kết quả số thực, đề có thể quy định sai số tuyệt đối, sai số tương đối hoặc kết hợp cả hai. Cần đọc đúng tiêu chí, tránh tự đặt số chữ số thập phân chỉ vì ví dụ mẫu in như vậy.

### 2.2. Bài nhiều bộ dữ liệu

Một chương trình có thể phải giải nhiều test trong cùng một lần chạy. Dữ liệu có thể bắt đầu bằng số lượng test, kết thúc bằng một dấu hiệu riêng hoặc kéo dài đến hết tệp.

Các lỗi điển hình gồm không đặt lại mảng hoặc biến trạng thái giữa hai test, xử lý sai điều kiện kết thúc và đánh giá độ phức tạp chỉ cho một test. Nếu đề cho tổng kích thước của mọi test không vượt quá một ngưỡng, hãy dùng chính ràng buộc tổng đó khi phân tích thời gian.

Ví dụ, mỗi test có kích thước `n`, và tổng `n` không quá `200000`. Thuật toán `O(n log n)` cho từng test thường có phân tích khác với trường hợp mỗi test đều có thể đạt `200000` mà số test cũng rất lớn. Dù vậy, còn phải kiểm tra hệ số thực thi, giới hạn thời gian và bộ nhớ cụ thể.

### 2.3. Bài tương tác

Ở bài tương tác, chương trình trao đổi câu hỏi và câu trả lời với một chương trình của ban tổ chức. Dữ liệu tiếp theo có thể phụ thuộc vào câu hỏi bạn vừa đưa ra. Vì vậy, bài không thể được xử lý bằng cách đọc toàn bộ đầu vào ngay từ đầu.

Chẳng hạn, có một số nguyên bí mật trong một khoảng. Mỗi lần hỏi một giá trị, bạn nhận được phản hồi rằng số bí mật lớn hơn, nhỏ hơn hay bằng giá trị đó. Ngoài tính đúng, lời giải phải tuân thủ giới hạn số lần hỏi và đúng giao thức.

Cần chú ý:

- In câu hỏi đúng cú pháp, sau đó đẩy dữ liệu khỏi bộ đệm khi giao thức yêu cầu để chương trình đối thoại nhận được.
- Đọc và xử lý phản hồi ngay sau mỗi câu hỏi.
- Dừng đúng lúc khi đã trả lời hoặc khi nhận tín hiệu kết thúc, lỗi giao thức.
- Không in thông tin gỡ lỗi vào luồng kết quả mà hệ thống đối thoại đang đọc.

Một chương trình có ý tưởng tìm kiếm nhị phân đúng vẫn có thể thất bại vì vượt số lần hỏi hoặc chờ dữ liệu trong lúc hệ thống đang chờ câu hỏi. Nếu có công cụ đối thoại cục bộ, nên dùng nó để kiểm tra cả thuật toán lẫn giao thức.

### 2.4. Bài chỉ nộp kết quả

Một số bài cung cấp sẵn các tệp đầu vào và yêu cầu nộp tệp kết quả thay vì mã nguồn. Bạn có thể thử nhiều cách xử lý cục bộ trong thời gian được phép, nhưng tệp nộp phải tuân thủ đúng cấu trúc và giới hạn.

Ở đây, thời gian chạy của công cụ tạo đáp án cục bộ và giới hạn mà hệ thống áp dụng cho tệp kết quả là hai vấn đề khác nhau. Cần kiểm tra rõ những gì được chấm: tính hợp lệ, chất lượng đáp án, hay cả hai. Không nên mặc định rằng có thể nộp mã nguồn như bài vào/ra thông thường.

### 2.5. Bài tối ưu hóa và bài chấm chất lượng

Bài tối ưu hóa có thể yêu cầu tìm một phương án hợp lệ với chi phí càng nhỏ càng tốt hoặc giá trị càng lớn càng tốt. Có bài vẫn đòi hỏi tìm tối ưu chính xác và chấm đúng/sai; có bài chấm điểm theo chất lượng phương án tìm được.

Ví dụ, một phương án giao hàng phải phục vụ đủ địa điểm và tôn trọng sức chứa xe. Phương án thiếu một địa điểm có thể bị xem là không hợp lệ, dù quãng đường rất ngắn. Chỉ sau khi đảm bảo tính hợp lệ mới có ý nghĩa so sánh chất lượng.

Phải đọc công thức điểm: mục tiêu là tối thiểu hóa hay tối đa hóa, có chuẩn hóa theo đáp án tham chiếu không, điểm có phụ thuộc kết quả của người khác không, và kết quả nào của bạn được giữ lại. Một lời giải tham lam hoặc tìm kiếm ngẫu nhiên có thể phù hợp với bài chấm chất lượng nhưng chưa đủ để giải một bài yêu cầu tối ưu chính xác.

## 3. Các nhóm nội dung thuật toán

Cách chấm không quyết định chủ đề thuật toán. Bài vào/ra thông thường có thể thuộc bất kỳ nhóm nào dưới đây, và một bài có thể kết hợp nhiều nhóm.

| Nhóm bài | Dấu hiệu thường gặp | Ví dụ nhiệm vụ |
| --- | --- | --- |
| Cài đặt và mô phỏng | Mô tả nhiều quy tắc chuyển trạng thái | Mô phỏng hàng đợi phục vụ theo thời điểm |
| Sắp xếp, tìm kiếm, xử lý dãy | Thứ tự, khoảng, tần suất, truy vấn | Tìm phần tử thứ `k`, đếm cặp thỏa điều kiện |
| Tham lam | Chuỗi quyết định cần chứng minh lựa chọn cục bộ | Chọn nhiều khoảng không giao nhau nhất |
| Quy hoạch động | Trạng thái con lặp lại, có cấu trúc chuyển tiếp | Tối ưu chi phí đi qua các bước |
| Đồ thị và cây | Quan hệ giữa đỉnh, đường đi, kết nối | Tìm đường ngắn nhất trong mạng đường |
| Số học và tổ hợp | Chia hết, số nguyên tố, đếm cấu hình | Đếm cách chọn theo một số dư |
| Chuỗi | Tiền tố, mẫu, đoạn con, so khớp | Tìm vị trí xuất hiện của một mẫu |
| Hình học | Điểm, đoạn, đa giác, khoảng cách | Kiểm tra hai đoạn thẳng giao nhau |
| Cấu trúc dữ liệu | Cập nhật và truy vấn lặp lại | Tính tổng trên đoạn sau nhiều thay đổi |

Bảng này là công cụ định hướng, không phải quy tắc chọn thuật toán tự động. Nhìn thấy “đường đi” chưa đủ để chọn một thuật toán cụ thể: cạnh có trọng số âm hay không, đồ thị có chu trình hay không và kích thước dữ liệu đều có thể làm thay đổi phương án.

Một quy trình hữu ích là: viết rõ đại lượng cần tính, phân tích ràng buộc, xây dựng lời giải đơn giản để đối chiếu trên dữ liệu nhỏ, rồi mới chọn cấu trúc hoặc thuật toán đủ nhanh cho toàn bộ dữ liệu.

## 4. Định dạng tổ chức kỳ thi

### 4.1. Thi cá nhân và thi theo đội

Thi cá nhân đánh giá công việc của một thí sinh theo thể lệ. Thi theo đội đòi hỏi phối hợp: chia người đọc đề, kiểm chứng ý tưởng, tạo test và cài đặt. Số máy được dùng, cách trao đổi và người được phép tham gia phải tuân thủ luật cụ thể.

Nếu đội có ít máy hơn số thành viên, thời gian sử dụng máy là một tài nguyên. Một thành viên có thể viết chứng minh hoặc chuẩn bị test trong lúc người khác cài đặt. Việc phân công này ảnh hưởng khả năng giải bài nhưng không thay đổi tiêu chí đúng/sai của từng lời giải.

### 4.2. Kỳ thi có thời lượng cố định

Mọi người làm bài trong một khoảng thời gian quy định. Thí sinh phải cân bằng giữa đọc đề mới, hoàn thiện bài đang làm, sửa lỗi và kiểm tra trước khi nộp. Hai kỳ thi có cùng số bài nhưng thời lượng khác nhau có thể đòi hỏi chiến lược rất khác.

Cần phân biệt giờ bắt đầu chung với thời lượng tính từ lúc mỗi người mở bài. Một số hình thức cho phép chọn thời điểm bắt đầu trong một cửa sổ lớn, nhưng mỗi lượt vẫn có đồng hồ riêng.

### 4.3. Bài dài ngày và luyện tập không giới hạn

Cuộc thi dài ngày thường cho phép dành nhiều thời gian nghiên cứu, thử nghiệm hoặc cải thiện chất lượng. Tuy nhiên, việc được dùng tài liệu, mã nguồn có sẵn hay trao đổi với người khác vẫn phụ thuộc thể lệ; thời lượng dài không tự động cho phép mọi hình thức hỗ trợ.

Chế độ luyện tập thường ưu tiên học tập và có thể cho nộp lại nhiều lần. Kết quả luyện tập không nhất thiết được đưa vào bảng xếp hạng hoặc điểm đánh giá của một kỳ thi chính thức.

### 4.4. Thi lại có đồng hồ và kỳ thi chính thức

Ở chế độ thi lại có đồng hồ, thường được gọi là thi ảo, người học cố gắng tái tạo áp lực thời gian của một kỳ thi đã diễn ra. Nếu bạn đã xem lời giải hoặc nhớ đáp án, kết quả vẫn hữu ích để luyện thao tác nhưng không còn phản ánh đầy đủ năng lực giải bài mới.

Kỳ thi có tính vào điểm đánh giá của nền tảng và kỳ thi không tính điểm đánh giá cũng cần phân biệt. **Điểm đánh giá năng lực** và **điểm trong một kỳ thi** không phải cùng một đại lượng: cách cập nhật điểm đánh giá là quy tắc riêng của hệ thống.

### 4.5. Kỳ thi có nhiều giai đoạn

Một cuộc thi có thể gồm vòng sơ loại, vòng tiếp theo, giai đoạn thử thách lời giải, kiểm tra bổ sung hoặc đánh giá thủ công. Kết quả hiển thị sau lúc đóng thời gian nộp bài có thể còn tạm thời.

Nếu có giai đoạn thử thách, người tham gia có thể được quyền cung cấp dữ liệu nhằm làm lộ lỗi trong lời giải theo quy định. Quyền xem mã, phạm vi thử thách và ảnh hưởng đến điểm phải được đọc trong thể lệ; không phải kỳ thi nào cũng có cơ chế này.

## 5. Cách tính kết quả theo số bài được chấp nhận

Một mô hình phổ biến ưu tiên số bài giải trọn vẹn. Đội hoặc cá nhân giải được nhiều bài hơn đứng trước; khi số bài bằng nhau, hệ thống dùng đại lượng phụ như tổng thời gian phạt. Một ví dụ thường được gọi là phong cách ICPC, nhưng luật áp dụng cụ thể phải lấy từ kỳ thi bạn đang tham gia.

Để tính toán minh họa, **giả sử** kỳ thi có luật sau:

- Một bài chỉ được tính là đã giải khi có lần nộp được chấp nhận.
- Thời gian giải bài là số phút từ lúc bắt đầu đến lần nộp được chấp nhận đầu tiên.
- Mỗi lần nộp bị phạt trước thời điểm đó cộng thêm `20` phút cho chính bài đó.
- Bài chưa được chấp nhận không đóng góp vào tổng thời gian phạt.
- Xếp theo số bài đã giải giảm dần, rồi tổng thời gian phạt tăng dần.

Trong ví dụ này, “lần nộp bị phạt” đã được định nghĩa bởi thể lệ. Không tự tính mọi lỗi biên dịch, lần nộp sau khi đã được chấp nhận hoặc mọi trạng thái khác thành một lần phạt.

Với bài `i` đã giải:

```text
Phạt của bài i = thời điểm chấp nhận đầu tiên + 20 × số lần nộp bị phạt trước đó
Tổng phạt = tổng phạt của các bài đã giải
```

Xét ba đội với các thời điểm tính bằng phút:

| Đội | Bài A | Bài B | Số bài đã giải | Tổng phạt |
| --- | --- | --- | --- | --- |
| Lan | Chấp nhận ở phút 35, trước đó sai 1 lần | Chấp nhận ở phút 90, không sai | 2 | `(35 + 20) + 90 = 145` |
| Minh | Chấp nhận ở phút 50, không sai | Chấp nhận ở phút 80, trước đó sai 1 lần | 2 | `50 + (80 + 20) = 150` |
| Nam | Chấp nhận ở phút 10, không sai | Chưa giải, đã sai 3 lần | 1 | `10` |

Theo luật giả định, Lan đứng trước Minh vì cùng giải hai bài nhưng tổng phạt thấp hơn. Nam vẫn đứng sau cả hai dù tổng phạt chỉ là `10`, bởi số bài đã giải là tiêu chí ưu tiên trước.

Từ ví dụ này, có hai hệ quả thực hành:

- Một lời giải gần đúng nhưng chưa được chấp nhận chưa làm tăng số bài đã giải.
- Nộp khi chưa kiểm tra có thể tạo thêm thời gian phạt nếu bài sau đó được giải, nên cần cân nhắc giữa tốc độ và độ tin cậy.

Nếu hai người bằng cả số bài lẫn tổng phạt, có thể còn tiêu chí phụ hoặc đồng hạng. Không được tự thêm quy tắc phá hòa khi thể lệ chưa nêu.

## 6. Cách tính kết quả bằng điểm và nhóm kiểm thử

Một mô hình khác cho mỗi bài một số điểm tối đa và cộng điểm nhiều bài để có tổng điểm. Phong cách thường gắn với IOI sử dụng các bài có thể nhận điểm một phần; cấu hình chấm thực tế vẫn cần đọc riêng.

### 6.1. Điểm từng test và điểm từng nhóm

Có hai cách thiết kế khác nhau:

- **Chấm từng test độc lập:** mỗi test đạt được đóng góp số điểm được quy định.
- **Chấm theo nhóm:** một nhóm có thể chỉ cho điểm khi tất cả test của nhóm đều đạt. Nhóm còn có thể phụ thuộc vào việc đạt nhóm khác.

Vì vậy, vượt qua một nửa số test không nhất thiết được một nửa số điểm. Test có thể có trọng số khác nhau, và trong cách chấm nhóm, chỉ một test sai cũng có thể làm mất toàn bộ điểm của nhóm.

Ví dụ một bài tối đa `100` điểm có ba nhóm độc lập:

| Nhóm | Ràng buộc | Điểm nhóm | Điều kiện nhận điểm |
| --- | --- | --- | --- |
| 1 | `n ≤ 20` | 20 | Đúng toàn bộ test của nhóm |
| 2 | `n ≤ 2000` | 30 | Đúng toàn bộ test của nhóm |
| 3 | `n ≤ 200000` | 50 | Đúng toàn bộ test của nhóm |

Một lời giải vét cạn có thể đủ cho nhóm 1. Một lời giải `O(n²)` có thể phù hợp với nhóm 2 nếu hằng số và giới hạn cho phép. Để giải nhóm 3, thường cần cải thiện độ phức tạp. Những đánh giá này phải được xác nhận bằng phân tích và kiểm thử, không thể kết luận chỉ từ ký hiệu `O(...)`.

Nếu một lần nộp vượt qua nhóm 1 và 2 nhưng thất bại ở nhóm 3, lần nộp đó được `50` điểm theo bảng giả định. Không cộng điểm vì các test riêng lẻ đạt được trong nhóm 3 nếu luật nhóm yêu cầu đạt toàn bộ.

### 6.2. Cách gộp nhiều lần nộp

Đây là chi tiết có thể thay đổi chiến lược rất mạnh. Các quy tắc khác nhau gồm:

- Giữ điểm cao nhất trong các lần nộp hợp lệ của bài.
- Chỉ tính điểm của lần nộp cuối cùng hoặc một lần nộp được chọn.
- Giữ kết quả tốt nhất theo từng nhóm, nếu kỳ thi cho phép cách gộp đó.

Giả sử một bài có hai nhóm, mỗi nhóm `50` điểm. Lần nộp thứ nhất chỉ đạt nhóm 1; lần thứ hai chỉ đạt nhóm 2. Nếu lấy lần nộp có tổng điểm cao nhất, kết quả vẫn là `50`. Nếu luật cho phép cộng kết quả tốt nhất của từng nhóm giữa các lần nộp, kết quả là `100`. Nếu chỉ tính lần cuối, kết quả cũng là `50`, nhưng các rủi ro khi nộp tiếp sẽ khác.

Không nên tự coi hai lời giải riêng biệt là một lời giải `100` điểm khi thể lệ không cho phép gộp theo nhóm.

### 6.3. Hòa điểm và chiến lược thời gian

Một kỳ thi tính tổng điểm có thể dùng thời gian, số lần nộp hoặc tiêu chí khác để phá hòa, hoặc có thể để đồng hạng. Điểm một phần không đồng nghĩa việc nộp sai luôn miễn phí.

Khi chỉ còn ít thời gian, hãy ước lượng số điểm có thể bổ sung, khả năng hoàn thành và nguy cơ làm giảm kết quả đang có theo luật gộp lần nộp. Một bản đạt `50` điểm đã được kiểm chứng có giá trị khác với một ý tưởng hứa hẹn `100` điểm nhưng chưa cài đặt xong.

## 7. Điểm thay đổi theo thời gian và các biến thể

Có kỳ thi cho từng bài một lượng điểm thay đổi theo thời điểm giải, số lần nộp sai hoặc mức độ phổ biến của bài. Khi đó, giải sớm có thể ảnh hưởng trực tiếp đến điểm bài, khác với mô hình chỉ dùng thời gian làm tiêu chí phụ.

Để minh họa cơ chế, giả sử một kỳ thi tự định nghĩa:

```text
Điểm bài = max(200, 1000 − 2 × t − 50 × w)
```

Trong đó `t` là phút được chấp nhận đầu tiên và `w` là số lần nộp bị phạt trước đó. Đây chỉ là **công thức giả định dùng để tính ví dụ**, không đại diện cho một nền tảng cụ thể.

Nếu giải ở phút `100` sau một lần bị phạt, điểm là:

```text
max(200, 1000 − 2 × 100 − 50 × 1) = 750
```

Một công thức khác có thể cho kết quả khác hoàn toàn. Cần đọc cả giá trị tối thiểu, quy tắc làm tròn, đơn vị thời gian và ảnh hưởng của lần nộp sai. Không dùng công thức nhớ từ cuộc thi trước cho kỳ thi hiện tại.

Với bài chấm chất lượng, bảng xếp hạng còn có thể thay đổi khi điểm được chuẩn hóa theo một mốc cập nhật. Do đó, cần phân biệt giá trị mục tiêu bạn tạo ra với số điểm mà hệ thống quy đổi từ giá trị đó.

## 8. Đọc phản hồi từ hệ thống chấm

Tên và ý nghĩa chi tiết của trạng thái có thể khác nhau giữa các hệ thống. Những trạng thái dưới đây là cách gọi thường gặp:

| Phản hồi | Ý nghĩa thường gặp | Hướng kiểm tra đầu tiên |
| --- | --- | --- |
| Accepted / AC | Đạt tiêu chí chấm được áp dụng | Xem điểm và trạng thái cuối cùng nếu có nhiều giai đoạn |
| Wrong Answer / WA | Kết quả không thỏa yêu cầu | Kiểm tra hiểu đề, trường hợp biên, định dạng và chứng minh |
| Time Limit Exceeded / TLE | Vượt giới hạn thời gian | Xem độ phức tạp, vòng lặp, dữ liệu xấu và thao tác vào/ra |
| Memory Limit Exceeded / MLE | Vượt giới hạn bộ nhớ | Tính kích thước mảng, cấu trúc phụ, bản sao và ngăn xếp |
| Runtime Error / RE | Chương trình lỗi khi chạy | Kiểm tra chỉ số, chia cho 0, đệ quy và lỗi cấp phát |
| Compilation Error / CE | Không biên dịch được | Kiểm tra ngôn ngữ, phiên bản, cú pháp và thư viện |
| Partial score | Đạt một phần điểm | Xem nhóm nào đạt và nhóm nào còn thất bại |
| Pending / Judging | Chưa có kết quả hoàn tất | Chờ kết quả cuối trước khi kết luận |

Một số lỗi có thể biểu hiện bằng nhiều trạng thái khác nhau. Tràn số nguyên có thể tạo WA; truy cập ngoài mảng có thể gây RE hoặc chỉ tạo kết quả sai. Đừng suy rằng một mã phản hồi duy nhất đã chỉ ra chính xác nguyên nhân.

“Đúng ví dụ mẫu” chỉ chứng minh rằng chương trình tạo kết quả phù hợp trên những mẫu đã chạy. Nó chưa chứng minh tính đúng trên dữ liệu ẩn hay đáp ứng giới hạn tài nguyên.

Khi tự kiểm thử, nên bổ sung dữ liệu nhỏ nhất, dữ liệu sát giới hạn, các giá trị trùng nhau, trường hợp không có đáp án hoặc nhiều đáp án nếu đề cho phép, và dữ liệu làm lộ điểm yếu của thuật toán. Với lời giải tối ưu, có thể so kết quả với lời giải chậm nhưng đơn giản trên nhiều dữ liệu nhỏ để tìm phản ví dụ.

## 9. Bảng xếp hạng tạm thời, đóng băng và chấm lại

Bảng xếp hạng đang hiển thị có thể chưa là kết quả cuối cùng vì:

- Một số lần nộp còn trong hàng đợi.
- Kết quả mới bị ẩn trong thời gian đóng băng bảng xếp hạng.
- Lời giải mới vượt bộ kiểm thử ban đầu và còn phải chạy bộ kiểm thử bổ sung.
- Ban tổ chức chấm lại sau khi sửa dữ liệu, bộ kiểm tra hoặc xử lý sự cố.
- Kỳ thi còn giai đoạn thử thách hoặc xét kết quả theo thể lệ.

Đóng băng bảng xếp hạng không nhất thiết có nghĩa là dừng chấm hoặc dừng nhận bài. Phần nào bị ẩn, ai còn thấy kết quả gì và lúc nào được mở lại đều do kỳ thi quy định.

Khi luyện tập, hãy ghi cả điểm hoặc số bài ở cuối thời gian làm bài và kết quả cuối sau chấm bổ sung nếu có. Việc lời giải thất bại ở kiểm thử bổ sung là tín hiệu cần tìm ca lỗi và xem lại chứng minh, không chỉ là thay đổi một con số trên bảng xếp hạng.

## 10. Chọn cách làm bài theo thể lệ

Không có một thứ tự làm bài luôn tối ưu, nhưng luật tính kết quả giúp bạn đặt câu hỏi đúng.

| Tình huống | Cách cân nhắc |
| --- | --- |
| Ưu tiên số bài được chấp nhận | Chọn bài có khả năng hoàn thành cao, kiểm tra kỹ trước khi nộp |
| Có điểm theo nhóm | Xác định lời giải cho từng mức ràng buộc và giá trị điểm có thể đạt |
| Chỉ tính lần nộp cuối | Theo dõi rõ bản đang có điểm trước khi nộp bản mới |
| Điểm giảm theo thời gian | Cân bằng lợi ích giải sớm với rủi ro lỗi và chi phí nộp sai |
| Có bài chấm chất lượng | Tạo đáp án hợp lệ trước, rồi đo và cải thiện mục tiêu |
| Có bài tương tác | Kiểm tra giao thức, số lượt hỏi và thao tác đồng bộ dữ liệu |
| Bảng xếp hạng bị đóng băng | Dựa nhiều hơn vào kế hoạch và tiến độ của chính mình |

Với mọi hình thức, vòng làm việc vẫn xoay quanh các bước: đọc ràng buộc, chọn thuật toán, chứng minh hoặc giải thích vì sao đúng, ước lượng tài nguyên, cài đặt, tự tạo test, rồi dùng phản hồi của hệ thống để sửa nguyên nhân lỗi.

Một lần nộp nên trả lời được một câu hỏi cụ thể. Ví dụ: bản mới đã xử lý trường hợp dãy toàn số âm chưa; cách dùng số nguyên lớn hơn có khắc phục tràn số không; thuật toán mới có thực sự loại bỏ vòng lặp bậc hai không. Nộp lại mà chưa xác định giả thuyết sửa lỗi dễ làm mất thời gian và tăng số lần bị phạt.

## 11. Bài tập tự kiểm tra

### Đề bài

**Bài 1 — Phân biệt các lớp thông tin.** Một kỳ thi diễn ra trong hai giờ, mỗi người làm độc lập, mã nguồn được chạy trên dữ liệu ẩn. Có năm bài, mỗi bài tối đa `100` điểm. Hãy xác định thông tin nào mô tả dạng bài, thông tin nào mô tả tổ chức thi và thông tin nào mô tả cách tính điểm. Đã đủ để biết điểm cuối cùng của một bài được lấy từ lần nộp nào chưa?

**Bài 2 — Tính số bài và thời gian phạt.** Dùng đúng luật giả định ở mục 5. Một đội được chấp nhận bài A ở phút `40` sau hai lần nộp bị phạt; bài B ở phút `110` sau một lần nộp bị phạt. Bài C chưa được chấp nhận và đã có bốn lần nộp bị phạt. Kết quả của đội là bao nhiêu bài và tổng phạt bao nhiêu?

**Bài 3 — Phân biệt gộp lần nộp.** Một bài có ba nhóm độc lập, lần lượt `20`, `30`, `50` điểm. Lần nộp X đạt nhóm 1 và 2; lần nộp Y đạt nhóm 1 và 3. Điểm bài là bao nhiêu nếu lấy tổng điểm của lần nộp tốt nhất? Kết quả sẽ ra sao nếu thể lệ cho lấy tốt nhất theo từng nhóm?

**Bài 4 — Đọc trạng thái.** Chương trình vượt ví dụ mẫu nhưng bị TLE ở dữ liệu ẩn. Có đủ cơ sở kết luận rằng chỉ cần tối ưu thao tác đọc dữ liệu là được chấp nhận không? Bạn cần kiểm tra những yếu tố nào?

**Bài 5 — Tệp kết quả và mã nguồn.** Một bài cung cấp các đầu vào cố định, yêu cầu nộp một phương án cho mỗi đầu vào và tính điểm theo chi phí phương án. Trước khi làm, hãy nêu ít nhất ba điều cần tìm trong đặc tả.

### Gợi ý tự đối chiếu

1. Chạy mã nguồn trên dữ liệu ẩn là cơ chế chấm bài; hai giờ và làm độc lập mô tả tổ chức; năm bài tối đa `100` điểm mô tả cấu trúc điểm. Chưa biết quy tắc gộp các lần nộp và tiêu chí hòa điểm.
2. Đội giải được `2` bài. Tổng phạt là `(40 + 2 × 20) + (110 + 1 × 20) = 210`. Bài C không đóng góp vào tổng phạt theo luật đã cho.
3. X được `50`, Y được `70`. Lấy lần nộp tốt nhất cho `70`; lấy tốt nhất theo từng nhóm cho `100` vì ba nhóm đều từng đạt. Cách thứ hai chỉ hợp lệ khi thể lệ cho phép.
4. Chưa đủ. Cần kiểm tra độ phức tạp theo tổng dữ liệu, tình huống xấu, vòng lặp vô hạn hoặc dư thừa, hệ số triển khai và thao tác vào/ra. Đồng thời vẫn phải xem lại tính đúng, vì sửa TLE không tự chứng minh thuật toán đúng.
5. Cần biết định dạng tệp nộp, điều kiện hợp lệ, mục tiêu tối thiểu hay tối đa, công thức quy đổi điểm, cách gộp các lần nộp và giới hạn liên quan đến quá trình tạo hoặc nộp đáp án theo thể lệ.

## 12. Những điều cần nắm trước kỳ thi tiếp theo

Trước lúc đồng hồ chạy, bạn nên tự mô tả được kỳ thi trong vài câu: ai được làm cùng ai; nộp loại sản phẩm nào; giới hạn tài nguyên là gì; bài có điểm một phần không; nhiều lần nộp được gộp thế nào; thời gian và lỗi nộp ảnh hưởng ra sao; khi nào kết quả được coi là cuối cùng.

Hiểu các điểm đó giúp bạn biến công việc giải thuật thành một quy trình có mục tiêu: chọn bài phù hợp, kiểm tra đúng loại lỗi, sử dụng phản hồi từ hệ thống chấm và dành thời gian cho thay đổi có khả năng cải thiện kết quả thực tế.