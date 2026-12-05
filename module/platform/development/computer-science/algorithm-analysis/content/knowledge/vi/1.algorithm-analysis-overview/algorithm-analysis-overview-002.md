# Phân biệt tính đúng, khả năng giải và hiệu quả thực hiện

Khi đánh giá một thuật toán, ba câu hỏi thường xuất hiện cùng lúc nhưng cần được trả lời riêng: thuật toán có tạo ra kết quả đúng không, bài toán có thể được giải bằng một quy trình hữu hạn hay không, và việc thực hiện có tiêu tốn tài nguyên ở mức chấp nhận được không? Một chương trình có thể chạy rất nhanh nhưng trả lời sai. Một bài toán có thể có lời giải về mặt toán học nhưng chưa chắc có thuật toán tổng quát để tìm lời giải. Một thuật toán đúng và luôn kết thúc vẫn có thể cần thời gian hoặc bộ nhớ quá lớn để dùng với dữ liệu thực tế.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, ta học cách phân tích tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất. Ta cũng xem xét cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm. Những công cụ đó phục vụ ba câu hỏi nền tảng của bài học này: đúng hay không, có giải được hay không, và giải có hiệu quả hay không.

Sau bài học, bạn có thể:

- Phân biệt tính đúng đắn của một thuật toán với việc một trường hợp đầu vào có lời giải.
- Giải thích khả năng giải được ở mức thuật toán, gồm tính tính toán được và tính quyết định được.
- Phân biệt tính đúng từng phần, tính kết thúc và tính đúng toàn phần.
- Đánh giá hiệu quả bằng thời gian, bộ nhớ và các tài nguyên phù hợp với mô hình thực thi.
- Nhận biết vì sao tính đúng, khả năng giải và hiệu quả là ba tiêu chí độc lập nhưng có liên hệ.
- Áp dụng các tiêu chí này để so sánh thuật toán và chọn hướng giải phù hợp với quy mô dữ liệu.

## 1. Ba câu hỏi khác nhau khi đánh giá một thuật toán

Hãy xét một yêu cầu đơn giản: tìm một giá trị x trong một mảng số nguyên.

Ta cần tách ba câu hỏi:

1. **Tính đúng:** Nếu thuật toán trả về một chỉ số, chỉ số đó có nằm trong mảng và phần tử tại đó có bằng x không? Nếu thuật toán báo không tìm thấy, x có thực sự vắng mặt không?
2. **Khả năng giải:** Có một quy trình hữu hạn có thể xử lý mọi mảng thuộc miền đầu vào đã quy định và đưa ra câu trả lời theo yêu cầu không?
3. **Hiệu quả:** Quy trình đó cần bao nhiêu phép toán, bộ nhớ hoặc thao tác đọc ghi khi số phần tử tăng lên?

Ba tiêu chí không thay thế nhau:

- Một thuật toán có thể rất nhanh nhưng sai. Ví dụ, chỉ kiểm tra phần tử đầu tiên rồi kết luận không tìm thấy sẽ nhanh, nhưng không giải đúng bài toán tìm kiếm tổng quát.
- Một thuật toán có thể đúng nhưng không kết thúc trên một số đầu vào. Khi đó nó chưa đáp ứng yêu cầu của một thuật toán giải bài toán trên toàn bộ miền đầu vào.
- Một thuật toán có thể đúng và kết thúc nhưng quá chậm. Ví dụ, thử mọi hoán vị để sắp xếp một mảng có thể tạo ra kết quả đúng, nhưng số trường hợp tăng theo giai thừa và nhanh chóng vượt quá khả năng thực thi.
- Một bài toán có thể có đáp án cho từng trường hợp cụ thể, nhưng chưa chắc tồn tại thuật toán tổng quát luôn xác định được đáp án cho mọi đầu vào.

Khi đọc một mô tả thuật toán, hãy xác định rõ đang nói về tiêu chí nào. Từ “giải được” đôi khi chỉ việc tồn tại đáp án cho một trường hợp, đôi khi nói về sự tồn tại của thuật toán tổng quát. Hai cách dùng này cần được phân biệt.

## 2. Tính đúng đắn: kết quả có thỏa đặc tả không?

Tính đúng đắn (*correctness*) mô tả quan hệ giữa đầu vào, hành vi của thuật toán và đầu ra được yêu cầu. Ta không thể kết luận thuật toán đúng chỉ từ việc chương trình chạy không báo lỗi hoặc tạo ra một giá trị có vẻ hợp lý. Kết quả phải thỏa đặc tả trên toàn bộ miền đầu vào đã cam kết.

### 2.1. Mô hình hóa yêu cầu đúng

Gọi D là miền đầu vào hợp lệ. Với mỗi đầu vào x thuộc D, gọi R(x, y) là mệnh đề cho biết kết quả y có đáp ứng yêu cầu của bài toán đối với x hay không.

Một thuật toán A đúng toàn phần khi:

- A kết thúc với mọi x thuộc D.
- Kết quả y do A trả về thỏa R(x, y).

Nếu bài toán có đúng một kết quả, R có thể mô tả y bằng giá trị hàm f(x). Nếu có nhiều kết quả hợp lệ, R cho phép nhiều giá trị y khác nhau. Chẳng hạn, một bài toán yêu cầu tìm một đường đi từ s đến t có thể chấp nhận bất kỳ đường đi hợp lệ nào; bài toán tìm đường đi ngắn nhất còn yêu cầu độ dài đường đi phải nhỏ nhất.

Điều này rất quan trọng khi kiểm tra tính đúng. Không nên yêu cầu hai cách cài đặt trả về cùng một dãy kết quả nếu đặc tả cho phép nhiều đáp án. Cần kiểm tra tính chất mà mọi đáp án hợp lệ đều phải thỏa.

### 2.2. Điều kiện trước, điều kiện sau và bộ ba Hoare

Điều kiện trước (*precondition*) mô tả giả định phải đúng trước khi thuật toán chạy. Điều kiện sau (*postcondition*) mô tả điều phải đúng khi thuật toán kết thúc.

Có thể biểu diễn hợp đồng bằng bộ ba Hoare:

    {P} A {Q}

Trong đó P là điều kiện trước, A là thuật toán, Q là điều kiện sau. Ý nghĩa của bộ ba là: nếu P đúng trước khi thực hiện A và A kết thúc, thì Q phải đúng sau khi thực hiện.

Ví dụ, với tìm kiếm nhị phân:

- P: mảng A đã được sắp xếp không giảm và chỉ số được đánh từ 0.
- Đầu vào bổ sung: giá trị cần tìm x.
- Q: nếu trả về k khác -1 thì 0 ≤ k < n và A[k] = x; nếu trả về -1 thì không có chỉ số i nào trong mảng thỏa A[i] = x.

Nếu đặc tả yêu cầu trả về chỉ số xuất hiện đầu tiên, Q phải bổ sung điều kiện mọi phần tử đứng trước k đều khác x. Chỉ yêu cầu A[k] = x là chưa đủ để chứng minh quy tắc chọn vị trí đầu tiên.

Điều kiện trước không phải cách né tránh trách nhiệm. Nó phải được công bố rõ để bên gọi biết cần cung cấp dữ liệu gì. Nếu mảng không được sắp xếp nhưng thuật toán vẫn được gọi, hợp đồng tìm kiếm nhị phân không còn được bảo đảm.

### 2.3. Đúng từng phần và đúng toàn phần

**Tính đúng từng phần** (*partial correctness*) nói rằng nếu thuật toán kết thúc trên một đầu vào thỏa điều kiện trước, thì kết quả thỏa điều kiện sau. Nó chưa khẳng định thuật toán có kết thúc hay không.

**Tính kết thúc** (*termination*) nói rằng thuật toán hoàn thành sau hữu hạn bước với đầu vào đang xét. Muốn chứng minh thuật toán giải được bài toán trên toàn bộ miền D, ta cần chứng minh nó kết thúc với mọi đầu vào thuộc D.

**Tính đúng toàn phần** (*total correctness*) kết hợp tính đúng từng phần với tính kết thúc trên mọi đầu vào hợp lệ.

Ví dụ, xét vòng lặp sau để đếm từ 1 đến n:

    i = 1
    count = 0
    while i <= n:
        count = count + 1
        i = i + 1
    return count

Với điều kiện trước n là số nguyên không âm, vòng lặp kết thúc vì i tăng thêm 1 sau mỗi lượt và cuối cùng lớn hơn n. Khi kết thúc, count bằng n. Ta cần cả hai lập luận: vòng lặp tạo ra kết quả đúng và vòng lặp thực sự dừng.

Ngược lại, chương trình sau không kết thúc khi n lớn hơn 0:

    i = 1
    while i <= n:
        i = i - 1

Biểu thức điều kiện vẫn đúng sau mỗi lượt vì i giảm dần. Chương trình có thể thực hiện vô hạn bước. Dù không trả về kết quả sai, nó cũng không hoàn thành nhiệm vụ.

### 2.4. Chứng minh, kiểm thử và độ bao phủ

Chứng minh tính đúng đắn dùng lập luận toán học để xác nhận thuật toán thỏa đặc tả cho mọi đầu vào trong miền đã định. Kiểm thử chạy chương trình trên một tập hữu hạn trường hợp để phát hiện lỗi trong cài đặt hoặc trong giả định.

Kiểm thử rất hữu ích, nhưng một số lượng lớn ca kiểm thử vẫn không tự động chứng minh chương trình đúng với mọi đầu vào. Một lỗi có thể chỉ xuất hiện ở kích thước rất lớn, ở một giá trị biên hoặc ở một cấu trúc dữ liệu hiếm gặp.

Với thuật toán lặp, ta thường chứng minh bằng **bất biến vòng lặp**:

- Khởi tạo: bất biến đúng trước lượt lặp đầu tiên.
- Duy trì: nếu bất biến đúng trước một lượt và lượt đó thực hiện, bất biến vẫn đúng sau lượt.
- Kết thúc: khi vòng lặp dừng, bất biến kết hợp với điều kiện dừng suy ra kết quả cần thiết.

Với thuật toán đệ quy, ta thường dùng quy nạp theo kích thước bài toán hoặc cấu trúc dữ liệu. Ngoài tính đúng, cần chứng minh tham số đệ quy tiến về trường hợp cơ sở để bảo đảm kết thúc.

## 3. Khả năng giải: có tồn tại một thuật toán tổng quát không?

Cụm từ “bài toán giải được” có ít nhất hai ý nghĩa. Một trường hợp đầu vào có thể có hoặc không có đáp án. Ở mức lý thuyết tính toán, câu hỏi khác là có tồn tại thuật toán hữu hạn có thể xử lý mọi đầu vào hợp lệ và xác định đúng câu trả lời hay không.

### 3.1. Có lời giải cho một trường hợp

Ví dụ, bài toán tìm đường đi nhận một đồ thị G và hai đỉnh s, t. Có hai tình huống:

- Có một đường đi nối s với t.
- Không tồn tại đường đi nối s với t.

Cả hai đều là đầu vào hợp lệ. Một thuật toán tìm đường đi đúng cần trả về một đường đi khi tồn tại và báo không có đường đi khi không tồn tại. Việc không có đường đi không có nghĩa thuật toán thất bại; đó có thể chính là câu trả lời đúng.

Tương tự, bài toán giải phương trình có thể có một nghiệm, nhiều nghiệm hoặc không có nghiệm. Đặc tả phải cho biết thuật toán cần tìm một nghiệm, liệt kê mọi nghiệm hay xác định trường hợp vô nghiệm.

### 3.2. Bài toán có thể tính toán được

Một bài toán được xem là tính toán được (*computable*) nếu tồn tại một thuật toán thực hiện công việc được yêu cầu trên mọi đầu vào thuộc miền quy định, kết thúc và cho kết quả đúng.

Với bài toán quyết định, đầu ra thường là Có/Không. Một bài toán quyết định được (*decidable*) nếu tồn tại thuật toán luôn kết thúc và trả lời đúng cho mọi đầu vào hợp lệ.

Ví dụ, kiểm tra một số nguyên n có phải số chẵn hay không là bài toán quyết định được: kiểm tra phần dư của n khi chia cho 2 rồi trả lời Có hoặc Không. Quy trình luôn kết thúc.

Với bài toán hàm, đầu ra có thể là một giá trị được tính từ đầu vào. Với bài toán tìm kiếm, đầu ra có thể là một đối tượng thỏa điều kiện hoặc thông báo không tồn tại đối tượng như vậy. Dù hình thức đầu ra khác nhau, yêu cầu cốt lõi vẫn là thuật toán phải đáp ứng hợp đồng trên toàn bộ miền đầu vào.

### 3.3. Bài toán không quyết định được

Không phải mọi câu hỏi toán học hoặc về chương trình đều có thuật toán tổng quát luôn kết thúc để trả lời.

Một ví dụ kinh điển là **bài toán dừng** (*halting problem*): cho một chương trình bất kỳ và đầu vào của nó, hãy quyết định chương trình đó có kết thúc hay chạy mãi mãi. Không tồn tại thuật toán tổng quát có thể luôn kết thúc và trả lời chính xác câu hỏi này cho mọi cặp chương trình và đầu vào.

Kết quả này không nói rằng ta không thể xác định chương trình cụ thể nào đó có dừng hay không. Nhiều trường hợp có thể phân tích được. Điều không thể là xây dựng một bộ quyết định duy nhất, luôn đúng và luôn kết thúc cho tất cả chương trình tùy ý.

Một thuật toán có thể chỉ nhận diện được một phía của câu trả lời. Chẳng hạn, mô phỏng chương trình sẽ cho biết chương trình dừng nếu ta quan sát thấy nó dừng; nhưng nếu chương trình chạy mãi, việc mô phỏng không bao giờ cung cấp bằng chứng kết thúc rằng nó sẽ không dừng. Kiểu nhận diện một phía này khác với một thuật toán quyết định được cả Có lẫn Không.

### 3.4. Tồn tại lời giải, tính tính toán được và hiệu quả là ba chuyện riêng

Xét bài toán tìm một tập con có tổng bằng mục tiêu T:

- Một đầu vào cụ thể có thể có tập con phù hợp hoặc không.
- Bài toán tổng quát có thuật toán tìm kiếm chính xác; vì vậy nó có thể giải được về mặt tính toán.
- Một cách thử mọi tập con có thể cần khoảng 2^n trường hợp, nên chi phí tăng rất nhanh khi n lớn.

Đây là ví dụ cho thấy một bài toán có thể tính toán được nhưng cách giải trực tiếp không hiệu quả với đầu vào lớn. Khả năng giải được không đồng nghĩa với khả năng giải trong thời gian thực tế.

## 4. Hiệu quả thực hiện: cần bao nhiêu tài nguyên?

Hiệu quả (*efficiency*) đánh giá tài nguyên mà thuật toán tiêu thụ khi xử lý đầu vào. Tài nguyên phổ biến nhất là thời gian và bộ nhớ, nhưng tùy môi trường còn có số lần đọc ghi, băng thông, số bộ xử lý, năng lượng hoặc chi phí giao tiếp.

### 4.1. Kích thước đầu vào quyết định cách đo

Trước khi viết độ phức tạp, phải xác định kích thước đầu vào. Một số ví dụ:

- Mảng có n phần tử: kích thước thường là n.
- Đồ thị có V đỉnh và E cạnh: thường cần giữ cả V và E.
- Ma trận có r hàng và c cột: kích thước có thể phụ thuộc vào r, c hoặc tích rc.
- Số nguyên N: nếu N được lưu dưới dạng nhị phân, số bit đầu vào xấp xỉ log₂(N), chứ không phải N.

Điểm cuối đặc biệt quan trọng. Một thuật toán chạy O(N) bước là tuyến tính theo giá trị số N, nhưng nếu đầu vào chỉ có log₂(N) bit thì chi phí đó là hàm mũ theo độ dài biểu diễn đầu vào. Vì vậy, khi đánh giá thuật toán trên số lớn, cần nói rõ kích thước được đo theo giá trị hay theo số bit.

### 4.2. Thời gian và bộ nhớ

**Độ phức tạp thời gian** mô tả tốc độ tăng của số phép toán hoặc chi phí thực thi theo kích thước đầu vào. **Độ phức tạp không gian** mô tả lượng bộ nhớ cần dùng theo kích thước đầu vào.

Một số lớp tăng trưởng thường gặp:

| Lớp | Ý nghĩa khái quát | Ví dụ điển hình |
|---|---|---|
| O(1) | Không tăng theo kích thước đầu vào | Đọc một phần tử theo chỉ số |
| O(log n) | Tăng chậm khi kích thước nhân lên | Tìm kiếm nhị phân |
| O(n) | Tăng tỷ lệ với số phần tử | Duyệt một mảng |
| O(n log n) | Thường gặp ở thuật toán sắp xếp hiệu quả dựa trên so sánh | Merge sort |
| O(n²) | Tăng theo bình phương kích thước | Hai vòng lặp lồng nhau trên n phần tử |
| O(2ⁿ) | Tăng theo hàm mũ | Duyệt mọi tập con |
| O(n!) | Tăng theo giai thừa | Duyệt mọi hoán vị |

Ký pháp O lớn mô tả một cận trên tiệm cận, bỏ qua hằng số và các thành phần bậc thấp. Nó không trực tiếp cho biết chương trình chạy mất bao nhiêu mili giây. Hai thuật toán cùng O(n) vẫn có thể có thời gian thực tế khác nhau do hằng số, truy cập bộ nhớ, cách tổ chức dữ liệu và môi trường chạy.

### 4.3. Trường hợp tốt nhất, trung bình và xấu nhất

Một thuật toán có thể tốn chi phí khác nhau trên các đầu vào cùng kích thước.

- **Trường hợp tốt nhất:** đầu vào thuận lợi nhất theo mô hình đang xét.
- **Trường hợp xấu nhất:** đầu vào gây chi phí lớn nhất.
- **Trường hợp trung bình:** chi phí kỳ vọng theo một phân phối xác suất đã xác định.

Ví dụ, tìm kiếm tuyến tính trong mảng có n phần tử:

- Nếu phần tử cần tìm ở vị trí đầu tiên, chỉ cần một lần so sánh.
- Nếu phần tử nằm cuối hoặc không xuất hiện, có thể cần n lần so sánh.
- Nếu vị trí xuất hiện được phân bố đều và chắc chắn có phần tử, số lần so sánh kỳ vọng là (n + 1) / 2.

Vì vậy, khi nói thuật toán tìm kiếm tuyến tính có thời gian O(n), thường ta đang nói về cận trên trường hợp xấu nhất. Nếu n lớn, trường hợp xấu nhất giúp xác định giới hạn bảo đảm. Nếu phân phối đầu vào thực tế được biết rõ, phân tích trung bình có thể bổ sung thông tin hữu ích.

### 4.4. Phân tích khấu hao và thời gian kỳ vọng

Một thao tác riêng lẻ có thể đắt nhưng chuỗi thao tác dài lại có chi phí trung bình thấp. Phân tích khấu hao (*amortized analysis*) đánh giá tổng chi phí của một chuỗi thao tác trong trường hợp xấu nhất, rồi phân bổ chi phí đó cho mỗi thao tác.

Ví dụ, một mảng động đôi khi phải cấp phát vùng nhớ lớn hơn và sao chép toàn bộ phần tử khi hết chỗ. Lần thêm phần tử gây sao chép có thể tốn O(n), nhưng nếu dung lượng được nhân đôi mỗi lần mở rộng, tổng số phần tử được sao chép qua m thao tác thêm chỉ là O(m). Do đó chi phí khấu hao cho mỗi lần thêm là O(1).

Cần phân biệt chi phí khấu hao với chi phí trung bình theo xác suất. Khấu hao không cần giả định một phân phối ngẫu nhiên của đầu vào; nó phân tích tổng chi phí của mọi chuỗi thao tác hợp lệ trong mô hình đã chọn. Thời gian kỳ vọng dùng xác suất để tính giá trị trung bình của chi phí theo một mô hình ngẫu nhiên.

## 5. So sánh ba tiêu chí qua các ví dụ

### 5.1. Tìm kiếm tuyến tính và tìm kiếm nhị phân

Với mảng chưa sắp xếp, tìm kiếm tuyến tính lần lượt kiểm tra các phần tử:

    for i = 0 to n - 1:
        if A[i] == x:
            return i
    return -1

Thuật toán đúng nếu trả về một chỉ số có A[i] = x khi tìm thấy và trả về -1 khi không có phần tử phù hợp. Nó kết thúc sau tối đa n lần kiểm tra. Thời gian xấu nhất là O(n), bộ nhớ phụ trợ là O(1).

Tìm kiếm nhị phân giảm một nửa vùng tìm kiếm sau mỗi bước nên có thời gian O(log n). Tuy nhiên, nó yêu cầu mảng được sắp xếp theo đúng thứ tự. Nếu tiền điều kiện này không đúng, việc bỏ qua một nửa mảng có thể loại bỏ vị trí chứa x.

Hai thuật toán đều có thể đúng và đều kết thúc trên miền đầu vào tương ứng. Khác biệt về hiệu quả là tìm kiếm nhị phân nhanh hơn khi mảng đã sắp xếp. Nếu phải sắp xếp mảng từ đầu cho mỗi truy vấn, chi phí chuẩn bị thường là O(n log n), nên cần tính cả chi phí này vào so sánh. Nếu một mảng được sắp xếp một lần và nhận nhiều truy vấn, chi phí chuẩn bị có thể được chia sẻ giữa các truy vấn.

### 5.2. Một thuật toán đúng nhưng quá chậm

Để tìm một tập con có tổng bằng T, ta có thể liệt kê tất cả 2^n tập con và kiểm tra tổng từng tập. Nếu thực hiện đúng, thuật toán trả lời chính xác và luôn kết thúc với n hữu hạn.

Nhưng với n tăng thêm một đơn vị, số tập con tăng gấp đôi. Khi n đủ lớn, cách làm này không còn phù hợp với giới hạn thời gian thông thường.

Ví dụ này cho thấy “có thuật toán” chưa đủ để kết luận giải pháp hữu ích. Ta phải đánh giá quy mô đầu vào, giới hạn tài nguyên và yêu cầu thời gian. Với những bài toán có độ khó cao, có thể cần thuật toán gần đúng, heuristic, tham số hóa, hoặc chấp nhận giới hạn kích thước đầu vào.

### 5.3. Chương trình nhanh nhưng sai

Giả sử một hàm kiểm tra mảng có tăng dần hay không chỉ so sánh phần tử đầu và cuối. Nó chạy trong O(1), nhưng mảng [1, 5, 3, 8] sẽ bị kết luận sai là đã sắp xếp tăng dần.

Tăng tốc một chương trình không làm cho nó đúng. Nếu tối ưu hóa làm thay đổi kết quả trên bất kỳ đầu vào hợp lệ nào, nó đã thay đổi hành vi được đặc tả và cần được xem là lỗi.

### 5.4. Đúng trên miền hẹp không có nghĩa đúng trên miền rộng

Một thuật toán có thể đúng nếu n luôn nhỏ hơn 100, nhưng sai khi n lớn hơn do tràn số hoặc chỉ số vượt giới hạn. Nếu đặc tả cho phép n đến một triệu, việc chỉ kiểm tra các đầu vào nhỏ không chứng minh được tính đúng trên miền đó.

Ngược lại, nếu miền đầu vào được giới hạn rõ ràng, một thuật toán có thể hợp lệ trong phạm vi ấy. Phạm vi đúng đắn luôn gắn với điều kiện trước và giới hạn đã công bố.

## 6. Khả năng giải và độ khó tính toán

Sau khi biết bài toán có thể giải được về mặt tính toán, ta vẫn cần hỏi chi phí để giải tăng nhanh đến mức nào. Lý thuyết độ phức tạp tính toán nghiên cứu câu hỏi này bằng cách phân loại bài toán theo tài nguyên cần thiết.

### 6.1. Thời gian đa thức và thời gian hàm mũ

Với n là kích thước biểu diễn đầu vào, một thuật toán có thời gian đa thức thường có dạng O(n^k), trong đó k là hằng số. Ví dụ O(n), O(n²) và O(n³) đều là đa thức.

Thời gian hàm mũ có thể có dạng O(2^n) hoặc O(3^n). Khi n tăng, chi phí thường tăng rất nhanh. Một thuật toán O(2^n) có thể dùng được với đầu vào nhỏ nhưng trở nên bất khả thi khi n tăng vừa phải.

Đây là cách phân loại tiệm cận, không phải bảo đảm mọi thuật toán đa thức đều nhanh trong thực tế. O(n^100) là đa thức nhưng không hữu ích với kích thước lớn; O(2^n) có thể vẫn phù hợp khi n rất nhỏ. Hằng số, cấu trúc dữ liệu, phần cứng và yêu cầu thời gian đều ảnh hưởng đến quyết định thực tế.

### 6.2. P và NP ở mức khái quát

Với bài toán quyết định:

- **P** là lớp các bài toán có thể được giải bằng thuật toán tất định trong thời gian đa thức theo kích thước đầu vào.
- **NP** là lớp các bài toán mà nếu câu trả lời là Có, có thể kiểm tra một chứng cứ hoặc lời chứng nhận phù hợp trong thời gian đa thức.

Mọi bài toán thuộc P cũng thuộc NP, vì nếu có thể tìm câu trả lời nhanh thì ta cũng có thể kiểm tra câu trả lời nhanh. Câu hỏi liệu P có bằng NP hay không vẫn là một vấn đề mở lớn của khoa học máy tính.

Không nên hiểu NP là “không thể giải” hoặc “không có thuật toán”. Một bài toán NP vẫn có thể có thuật toán chính xác, nhưng chưa biết có thuật toán đa thức cho mọi trường hợp hay không. Các thuật toán vét cạn vẫn có thể giải được đầu vào hữu hạn, chỉ là chi phí có thể tăng quá nhanh.

### 6.3. Cận dưới và tối ưu trong một mô hình

Cận trên mô tả một thuật toán cụ thể cần tối đa bao nhiêu tài nguyên theo kích thước đầu vào. Cận dưới mô tả lượng tài nguyên tối thiểu mà bất kỳ thuật toán nào trong một mô hình tính toán nhất định cũng phải dùng cho bài toán.

Ví dụ, trong mô hình so sánh, sắp xếp n phần tử phân biệt cần ít nhất Ω(n log n) phép so sánh trong trường hợp xấu nhất. Merge sort có thời gian O(n log n), nên đạt cùng bậc với cận dưới này và là tối ưu tiệm cận trong mô hình so sánh.

Cận dưới luôn gắn với giả định và mô hình. Nếu cho phép tận dụng miền giá trị nhỏ, phép toán đặc biệt hoặc cấu trúc đầu vào bổ sung, thuật toán có thể tránh một số giới hạn của mô hình so sánh. Do đó, khi nói một thuật toán tối ưu, phải nêu rõ tối ưu theo tiêu chí nào và trong mô hình nào.

## 7. Hiệu quả trong các mô hình thực thi khác nhau

Thời gian CPU và bộ nhớ không phải lúc nào cũng là toàn bộ chi phí. Một thuật toán chạy trên đĩa, trên nhiều máy hoặc trên bộ xử lý song song có thể bị giới hạn bởi tài nguyên khác.

### 7.1. Chi phí I/O

Với dữ liệu lớn hơn bộ nhớ chính, thời gian đọc ghi khối dữ liệu có thể chi phối thời gian thực thi. Khi đó, đếm phép toán CPU không phản ánh đầy đủ hiệu quả.

Trong mô hình I/O, ta thường quan tâm số lần chuyển khối giữa bộ nhớ ngoài và bộ nhớ trong. Một thuật toán xử lý tuần tự dữ liệu có thể hiệu quả hơn thuật toán liên tục truy cập ngẫu nhiên, dù số phép toán tính toán tương đương.

Khi so sánh, cần nêu rõ dữ liệu nằm ở đâu, kích thước khối, dung lượng bộ nhớ và chi phí đọc ghi được tính như thế nào.

### 7.2. Thuật toán song song

Một thuật toán song song dùng nhiều bộ xử lý để thực hiện công việc đồng thời. Hai khái niệm hữu ích:

- **Work** là tổng số công việc tính toán nếu cộng tất cả thao tác của các bộ xử lý.
- **Span** là độ dài đường phụ thuộc dài nhất, tức thời gian lý tưởng tối thiểu khi có số bộ xử lý đủ lớn và bỏ qua một số chi phí điều phối.

Tăng số bộ xử lý không bảo đảm thời gian giảm tỷ lệ thuận. Các thao tác phụ thuộc tuần tự, đồng bộ, tranh chấp bộ nhớ và giao tiếp có thể giới hạn tốc độ tăng tốc. Một thuật toán song song còn phải bảo đảm kết quả đúng trong mọi lịch thực thi được phép, tránh lỗi tranh chấp và thứ tự cập nhật.

### 7.3. Đo thực nghiệm

Phân tích tiệm cận giúp dự đoán xu hướng khi đầu vào tăng, còn đo thực nghiệm cho biết hành vi trên phần cứng, dữ liệu và môi trường cụ thể.

Một phép đo có ý nghĩa nên:

- Dùng các bộ dữ liệu đại diện và ghi rõ cách sinh dữ liệu.
- Đo nhiều kích thước đầu vào để quan sát xu hướng.
- Tách thời gian khởi tạo, đọc dữ liệu, tiền xử lý và phần thuật toán khi cần.
- Chạy lặp lại và báo cáo cách tổng hợp như trung vị hoặc phân vị.
- Ghi lại môi trường phần cứng, phiên bản trình biên dịch hoặc runtime và cấu hình liên quan.
- Kiểm tra kết quả đầu ra để chắc rằng phiên bản được đo vẫn đúng.
- Tránh kết luận tổng quát chỉ từ một lần chạy hoặc một bộ dữ liệu.

Đo thực nghiệm không thay thế chứng minh tính đúng hay phân tích độ phức tạp. Nó bổ sung bằng chứng về hằng số, hiệu ứng bộ nhớ đệm, I/O, tối ưu của trình biên dịch và các đặc điểm môi trường mà mô hình lý thuyết có thể giản lược.

## 8. Một quy trình đánh giá có thứ tự

Khi lựa chọn hoặc đánh giá thuật toán, có thể làm theo quy trình sau:

1. **Viết đặc tả.** Xác định đầu vào hợp lệ, đầu ra, điều kiện trước, điều kiện sau và cách xử lý trường hợp không có đáp án.
2. **Xác định khả năng giải.** Làm rõ bài toán có lời giải cho từng trường hợp hay không và có thuật toán tổng quát luôn kết thúc hay không.
3. **Chứng minh tính đúng.** Chỉ ra vì sao thuật toán trả kết quả thỏa đặc tả và vì sao nó kết thúc trên mọi đầu vào hợp lệ.
4. **Chọn mô hình chi phí.** Xác định kích thước đầu vào, tài nguyên cần đo và giả định về máy hoặc môi trường.
5. **Phân tích tiệm cận.** Đếm phép toán, phân tích vòng lặp hoặc hệ thức truy hồi; đánh giá trường hợp xấu nhất, trung bình hoặc khấu hao khi thích hợp.
6. **So sánh với cận dưới và ràng buộc.** Xem thuật toán có gần tối ưu trong mô hình đã chọn không, và chi phí có phù hợp giới hạn thực tế không.
7. **Đo và kiểm chứng thực nghiệm.** Dùng dữ liệu đại diện, đo có kiểm soát và kiểm tra đầu ra.
8. **Đánh giá đánh đổi.** Cân nhắc thời gian, bộ nhớ, I/O, khả năng song song, độ phức tạp cài đặt và mức độ dễ bảo trì.

Thứ tự này giúp tránh tối ưu một chương trình trước khi biết nó cần tính gì. Nó cũng tránh nhầm lẫn giữa một thuật toán có thể chạy và một thuật toán đáp ứng được yêu cầu thực tế.

## 9. Những nhầm lẫn cần tránh

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Chương trình chạy xong thì chương trình đúng | Chạy xong chỉ cho biết đã kết thúc; cần kiểm tra kết quả có thỏa đặc tả không |
| Có đáp án nghĩa là luôn tìm được đáp án bằng thuật toán | Một trường hợp có thể có đáp án; bài toán tổng quát còn cần thuật toán xử lý mọi đầu vào |
| Bài toán tính toán được thì chắc chắn chạy nhanh | Tính tính toán được không đặt giới hạn thời gian thực tế |
| O(n) luôn nhanh hơn O(n log n) trong mọi kích thước | Hằng số và kích thước thực tế có thể khiến thuật toán khác bậc chạy nhanh hơn ở một khoảng đầu vào |
| NP nghĩa là không thể giải | NP mô tả khả năng kiểm tra chứng cứ trong thời gian đa thức cho câu trả lời Có |
| Kiểm thử nhiều ca chứng minh đúng tuyệt đối | Kiểm thử hữu hạn có thể phát hiện lỗi nhưng không bao phủ mọi đầu vào |
| Cận dưới của một mô hình áp dụng cho mọi mô hình | Cận dưới phụ thuộc mô hình tính toán và giả định |
| Thêm bộ xử lý luôn làm thuật toán nhanh tương ứng | Phụ thuộc công việc tuần tự, đồng bộ, giao tiếp và chi phí điều phối |

## 10. Bài tập tự kiểm tra

### Bài 1: Phân loại tiêu chí

Một chương trình duyệt tất cả phần tử của mảng và trả về giá trị lớn nhất. Chương trình chạy hết nhưng khởi tạo biến lớn nhất bằng 0. Hãy nêu một đầu vào khiến chương trình sai và giải thích ba tiêu chí cần xem xét.

**Gợi ý:** Với mảng gồm toàn số âm, kết quả 0 không phải phần tử lớn nhất. Chương trình có thể kết thúc và có thời gian tuyến tính, nhưng vi phạm tính đúng đắn. Cần xác định điều kiện trước có cho phép số âm không.

### Bài 2: Khả năng giải và hiệu quả

Một thuật toán thử mọi tập con của một mảng hữu hạn để tìm tập con có tổng bằng T. Bài toán có tính toán được không? Thuật toán có hiệu quả với mọi kích thước không?

**Đáp án tham khảo:** Thuật toán vét cạn kết thúc sau khi kiểm tra hữu hạn 2^n tập con và có thể trả lời chính xác, nên đây là một cách giải tính toán được. Tuy nhiên, thời gian hàm mũ khiến nó không phù hợp với nhiều đầu vào lớn. Tính tính toán được không kéo theo tính khả thi về tài nguyên.

### Bài 3: Đúng từng phần và đúng toàn phần

Một vòng lặp chỉ tăng biến i khi i nhỏ hơn n, nhưng thân vòng lặp lại có nhánh khiến i không thay đổi. Hãy giải thích vì sao chứng minh kết quả đúng khi vòng lặp dừng chưa đủ để chứng minh thuật toán đúng toàn phần.

**Gợi ý:** Cần chứng minh thêm vòng lặp luôn kết thúc. Có thể dùng một đại lượng giảm nghiêm ngặt, không âm sau mỗi lượt, gọi là hàm biến thiên hoặc hàm kết thúc. Nếu có nhánh khiến đại lượng không giảm, lập luận kết thúc chưa hoàn chỉnh.

### Bài 4: Đánh đổi tiền xử lý

Một mảng được truy vấn tìm kiếm nhiều lần. So sánh hai lựa chọn: tìm kiếm tuyến tính trên mảng gốc và sắp xếp mảng một lần rồi dùng tìm kiếm nhị phân. Những chi phí nào cần được tính?

**Đáp án tham khảo:** Nếu có q truy vấn, tìm tuyến tính có tổng chi phí xấp xỉ O(qn). Sắp xếp một lần rồi tìm kiếm nhị phân có chi phí O(n log n + q log n), chưa kể bộ nhớ phụ trợ hoặc chi phí sao chép nếu cần giữ mảng gốc. Lựa chọn phụ thuộc số truy vấn, kích thước mảng, chi phí tiền xử lý và yêu cầu bảo toàn thứ tự ban đầu.

## 11. Kết luận

Tính đúng đắn trả lời thuật toán có đáp ứng đặc tả hay không. Khả năng giải trả lời có tồn tại quy trình hữu hạn tổng quát để xử lý bài toán hay không, đồng thời cần phân biệt sự tồn tại đáp án của một trường hợp với khả năng tính toán của bài toán. Hiệu quả đánh giá chi phí thời gian, bộ nhớ và các tài nguyên khác khi quy mô đầu vào tăng.

Một giải pháp đáng tin cậy cần được xem xét trên cả ba phương diện. Trước hết, xác định chính xác bài toán và miền đầu vào; tiếp theo, bảo đảm thuật toán kết thúc và cho kết quả đúng; cuối cùng, phân tích và đo tài nguyên để biết giải pháp có phù hợp với quy mô và môi trường sử dụng hay không.
