# Chọn mô hình theo mục tiêu phân tích và công bố rõ giả định

Một kết quả như \(O(n\log n)\) chỉ có ý nghĩa khi ta biết đang đếm chi phí nào và thuật toán được đặt trong mô hình tính toán nào. Cùng một chương trình có thể được đánh giá theo số phép so sánh, số phép toán trên từ máy, số lần chuyển khối dữ liệu, tổng công việc song song hoặc thời gian kỳ vọng. Mỗi cách nhìn trả lời một câu hỏi khác nhau.

Vì vậy, phân tích thuật toán cần bắt đầu bằng câu hỏi: **Ta muốn biết điều gì về chi phí của giải pháp?** Nếu muốn so sánh hai cách sắp xếp các khóa tổng quát, mô hình phép so sánh có thể phù hợp. Nếu dữ liệu nằm trên đĩa và lớn hơn RAM, số lần đọc ghi khối có thể quan trọng hơn số phép so sánh. Nếu chương trình chạy trên nhiều bộ xử lý, cần phân biệt tổng công việc với độ sâu phụ thuộc. Nếu thao tác trên số nguyên rất lớn, phải tính đến độ dài bit của chúng.

Bài học này trình bày cách chọn mô hình theo mục tiêu, xác định giả định và giới hạn kết luận. Đây là nền tảng để đánh giá thời gian, bộ nhớ, I/O, xác suất và tính song song trong phân tích thuật toán.

## 1. Phân biệt mô hình tính toán và đại lượng chi phí

Hai quyết định thường bị gộp làm một:

- **Mô hình tính toán (computational model):** mô tả máy trừu tượng có những thao tác nào, thao tác nào được xem là cơ bản và thao tác đó có chi phí ra sao.
- **Đại lượng chi phí (cost measure):** xác định tài nguyên nào được đếm, chẳng hạn số phép toán, số phép so sánh, số bit bộ nhớ, số lần chuyển khối, tổng công việc hoặc thời gian chạy.

Ví dụ, mô hình RAM thường xem các phép toán cơ bản trên từ máy có chi phí hằng số. Trong mô hình đó, ta có thể chọn đếm số phép toán để mô tả thời gian và số ô nhớ để mô tả không gian. Mô hình I/O cũng có thể xét cùng một thuật toán, nhưng đại lượng chính là số khối dữ liệu được chuyển giữa bộ nhớ ngoài và bộ nhớ trong.

Một mô hình không phải bản sao hoàn chỉnh của máy tính thật. Nó giữ lại những đặc điểm có ảnh hưởng đến câu hỏi đang nghiên cứu và đơn giản hóa phần còn lại. Để kết quả có thể diễn giải được, cần ghi rõ phần nào đã được mô hình hóa và phần nào chưa được tính.

## 2. Các mô hình thường dùng và câu hỏi chúng trả lời

| Mô hình | Thao tác hoặc tài nguyên được chú ý | Phù hợp khi cần trả lời |
|---|---|---|
| RAM (Random Access Machine) | Phép toán cơ bản trên từ máy, truy cập ô nhớ theo địa chỉ | Thuật toán cần bao nhiêu bước và bao nhiêu ô nhớ trong mô hình tuần tự? |
| Mô hình phép so sánh | Số lần so sánh giữa các khóa | Có thể sắp xếp hoặc tìm kiếm nhanh đến mức nào nếu chỉ thu thập thứ tự bằng so sánh? |
| Mô hình I/O hoặc external-memory | Số khối dữ liệu chuyển giữa bộ nhớ ngoài và RAM | Thuật toán xử lý dữ liệu lớn hơn RAM cần bao nhiêu lần đọc/ghi? |
| Mô hình bộ nhớ đệm (cache) | Truy cập giữa các mức cache và bộ nhớ, tính cục bộ dữ liệu | Cách tổ chức dữ liệu có tận dụng cache hiệu quả không? |
| Mô hình song song | Tổng công việc, độ sâu phụ thuộc, số bộ xử lý và đồng bộ | Công việc có thể chạy đồng thời đến mức nào và thời gian giảm ra sao khi tăng bộ xử lý? |
| Mô hình bit hoặc độ phức tạp số học | Số bit của toán hạng và chi phí phép toán trên số lớn | Thuật toán xử lý số nguyên, phân số hoặc số chính xác tùy ý cần bao nhiêu thao tác bit? |
| Mô hình xác suất | Kỳ vọng hoặc xác suất của chi phí theo phân phối đầu vào hay lựa chọn ngẫu nhiên | Thuật toán thường tốn bao nhiêu chi phí và rủi ro vượt ngưỡng là bao nhiêu? |

Không có mô hình nào luôn tốt nhất. Mô hình phù hợp là mô hình giữ lại các yếu tố quyết định đối với câu hỏi cụ thể, đồng thời đủ đơn giản để phân tích.

## 3. Mô hình RAM: lựa chọn nền tảng cho thuật toán tuần tự

Mô hình RAM giả định máy có một tập ô nhớ được đánh địa chỉ và có thể thực hiện các phép toán cơ bản như cộng, trừ, so sánh, gán và truy cập ô nhớ. Trong mô hình RAM đơn giản, mỗi thao tác cơ bản được tính là một đơn vị thời gian.

Nếu \(n\) là kích thước đầu vào và thuật toán thực hiện \(T(n)\) thao tác cơ bản, ta dùng \(T(n)\) làm thước đo thời gian. Nếu thuật toán cần \(S(n)\) ô nhớ phụ, ta dùng \(S(n)\) để mô tả không gian.

Ví dụ, với điều kiện mảng không rỗng, duyệt một mảng \(n\) phần tử để tìm giá trị lớn nhất cần một số thao tác hằng số cho mỗi phần tử. Thời gian là \(\Theta(n)\); nếu chỉ giữ biến lưu giá trị lớn nhất và chỉ số hiện tại, không gian phụ là \(\Theta(1)\).

~~~text
max_value = A[0]
for i = 1 đến n - 1:
    if A[i] > max_value:
        max_value = A[i]
return max_value
~~~

RAM phù hợp với nhiều phân tích thuật toán thông thường, nhưng giả định chi phí hằng số cần được hiểu đúng. Với mô hình word-RAM, từ máy có \(w\) bit; các phép toán trên một từ và địa chỉ vừa trong một từ được xem là hằng số. Nếu số nguyên có độ dài tùy ý, phép cộng hoặc nhân có thể cần nhiều thao tác theo số bit. Khi đó, phân tích chỉ đếm một phép nhân là một thao tác có thể đánh giá thấp chi phí thực.

### Khi nào cần mô hình bit?

Xét phép cộng hai số nguyên có \(b\) bit. Thuật toán cộng nhị phân cơ bản cần thời gian \(O(b)\), vì phải xử lý các bit và nhớ. Một phép nhân hai số nguyên lớn bằng phương pháp phổ thông cần \(O(b^2)\) thao tác bit. Các thuật toán nhân nhanh có thể giảm chi phí này.

Nếu bài toán nhận đầu vào là các số nguyên lớn, kích thước đầu vào không chỉ là số lượng số \(n\), mà còn phụ thuộc số bit của từng số. Một số nguyên có giá trị \(K\) cần khoảng \(\log_2(K+1)\) bit để biểu diễn. Do đó, hai đầu vào có cùng số lượng phần tử có thể có chi phí rất khác nhau nếu độ dài biểu diễn khác nhau.

Hãy dùng mô hình RAM với phép toán hằng số khi toán hạng có kích thước từ máy cố định hoặc khi đó là xấp xỉ phù hợp. Hãy dùng phân tích bit khi độ dài số có thể tăng theo đầu vào và chi phí xử lý từng bit ảnh hưởng đến kết quả.

## 4. Mô hình phép so sánh: khi thông tin thứ tự là trọng tâm

Trong mô hình phép so sánh, thuật toán chỉ thu thập thông tin về quan hệ thứ tự giữa các khóa thông qua phép so sánh. Ta đếm số phép so sánh, không tính trực tiếp các thao tác di chuyển hay tính toán chỉ số.

Mô hình này giúp chứng minh cận dưới cho sắp xếp tổng quát: với \(n\) khóa phân biệt, có \(n!\) hoán vị cần phân biệt. Cây quyết định nhị phân phải có ít nhất \(n!\) lá, nên chiều cao của cây ít nhất là \(\log_2(n!)=\Omega(n\log n)\).

Mô hình này phù hợp khi:

- Khóa có thể là các đối tượng tổng quát, chỉ có phép so sánh được cung cấp.
- Câu hỏi tập trung vào số lần thuật toán phải so sánh để xác định thứ tự.
- Ta muốn chứng minh cận dưới độc lập với cách cài đặt cụ thể.

Mô hình này không trực tiếp bao gồm Counting Sort hoặc Radix Sort khi chúng khai thác miền giá trị nguyên, chữ số hoặc biểu diễn khóa. Nó cũng không phản ánh đầy đủ chi phí so sánh chuỗi dài, di chuyển phần tử, bộ nhớ hoặc I/O. Nếu mục tiêu là thời gian thực tế, cần bổ sung các chi phí đó.

## 5. Mô hình I/O: khi dữ liệu lớn hơn bộ nhớ chính

Khi dữ liệu lớn hơn RAM, thuật toán không thể giữ toàn bộ dữ liệu trong bộ nhớ trong. Nó phải đọc và ghi dữ liệu qua thiết bị lưu trữ. Lúc này, chi phí truy cập đĩa thường lớn hơn nhiều so với phép toán số học trong RAM.

Mô hình I/O, còn gọi là mô hình bộ nhớ ngoài, dùng hai tham số chính:

- \(M\): dung lượng bộ nhớ trong, tính theo số phần tử có thể lưu.
- \(B\): số phần tử được chuyển trong một khối dữ liệu (block) giữa bộ nhớ ngoài và bộ nhớ trong.

Đại lượng chi phí chính là số lần chuyển khối, thường gọi là số I/O. Ta có thể giả định \(M\ge B\), dữ liệu được lưu thành các khối và một lần đọc/ghi khối chuyển được tối đa \(B\) phần tử.

### Ví dụ: quét dữ liệu

Nếu cần đọc tuần tự \(N\) phần tử, mỗi lần đọc được \(B\) phần tử, số lần chuyển khối xấp xỉ:

\[
\operatorname{Scan}(N)=\Theta\left(1+\frac{N}{B}\right).
\]

Với \(N\) lớn hơn nhiều so với \(B\), chi phí là \(\Theta(N/B)\) I/O. Một thuật toán có nhiều phép tính trên mỗi khối nhưng đọc tuần tự có thể tốt hơn thuật toán thực hiện ít phép tính nhưng liên tục nhảy đến các khối khác nhau.

### Ví dụ: sắp xếp ngoài

Một cách sắp xếp ngoài phổ biến là:

1. Đọc một lượng dữ liệu vừa bộ nhớ \(M\), sắp xếp trong RAM và ghi thành một run đã sắp xếp.
2. Lặp lại để tạo nhiều run.
3. Trộn nhiều run theo từng khối cho đến khi còn một run hoàn chỉnh.

Giả sử \(N\ge M\ge 2B\), một lượt trộn có thể giữ các bộ đệm đầu vào và đầu ra trong RAM, và thuật toán trộn tối đa \(\Theta(M/B)\) run cùng lúc. Khi đó, số I/O của sắp xếp ngoài tối ưu có bậc:

\[
\Theta\left(
\frac{N}{B}
\log_{M/B}\frac{N}{B}
\right).
\]

Công thức này mô tả chi phí chuyển khối trong mô hình external-memory chuẩn; nó phụ thuộc các giả định về kích thước khối, bộ nhớ và khả năng truy cập tuần tự. Nó không phải công thức thời gian chạy trực tiếp: tốc độ thiết bị, độ trễ, băng thông, bộ đệm hệ điều hành và cách triển khai vẫn ảnh hưởng đến thời gian thực tế.

Hãy ưu tiên mô hình I/O khi dữ liệu lớn hơn RAM, thao tác đọc/ghi là nút thắt hoặc thuật toán làm việc trên tệp, cơ sở dữ liệu và hệ thống lưu trữ ngoài.

## 6. Mô hình cache: quan tâm đến tính cục bộ truy cập

CPU thường có nhiều mức cache trước khi truy cập RAM. Dữ liệu được nạp theo dòng hoặc khối cache, nên hai thuật toán có cùng số phép toán có thể có tốc độ khác nhau do cách truy cập bộ nhớ.

Hai dạng tính cục bộ quan trọng:

- **Tính cục bộ không gian:** sau khi truy cập một địa chỉ, thuật toán có khả năng truy cập các địa chỉ lân cận.
- **Tính cục bộ thời gian:** dữ liệu vừa được truy cập có khả năng được dùng lại trong thời gian gần.

Ví dụ, duyệt ma trận theo từng hàng trong cách lưu row-major thường tận dụng tính cục bộ tốt hơn việc nhảy qua các cột với bước lớn. Tiling hoặc blocking chia ma trận thành các ô nhỏ để phần dữ liệu đang xử lý có thể nằm trong cache lâu hơn.

Mô hình cache phù hợp khi hiệu năng bị ảnh hưởng rõ bởi cache miss, băng thông bộ nhớ hoặc cách bố trí dữ liệu. Một phân tích RAM thuần túy có thể xem hai cách duyệt ma trận là cùng \(\Theta(n^2)\), trong khi mô hình cache giải thích vì sao thời gian đo được khác nhau đáng kể.

## 7. Mô hình song song: tách tổng công việc và độ sâu

Khi thuật toán có thể chạy trên nhiều bộ xử lý, chỉ đếm tổng số thao tác là chưa đủ để suy ra thời gian hoàn thành. Ta cần biết những thao tác nào phụ thuộc tuần tự và những thao tác nào có thể thực hiện đồng thời.

Hai đại lượng cơ bản:

- **Work \(W(n)\):** tổng số thao tác mà tất cả bộ xử lý thực hiện, tương đương tổng công việc.
- **Span \(S(n)\):** độ dài đường phụ thuộc dài nhất, tức số bước tuần tự tối thiểu trên đường găng của phép tính.

Với \(P\) bộ xử lý, thời gian chạy \(T_P(n)\) có cận dưới:

\[
T_P(n)\ge \max\left(\frac{W(n)}{P},S(n)\right).
\]

Cận dưới thứ nhất xuất phát từ việc \(P\) bộ xử lý không thể hoàn thành tổng công việc nhanh hơn \(W/P\). Cận dưới thứ hai xuất phát từ đường phụ thuộc: các bước trên đường găng phải chờ nhau.

Trong mô hình lập lịch lý tưởng, định lý Brent cho một cận trên thường được biểu diễn:

\[
T_P(n)=O\left(\frac{W(n)}{P}+S(n)\right).
\]

Cận này giả định có thể lập lịch công việc với chi phí điều phối phù hợp. Trên hệ thống thực, đồng bộ, truyền thông, tranh chấp bộ nhớ, phân phối tải và chi phí khởi chạy luồng có thể làm thời gian tăng thêm.

### Ví dụ: tổng các phần tử

Có thể chia mảng thành \(P\) đoạn, mỗi bộ xử lý tính tổng một đoạn, rồi kết hợp các tổng con bằng cây giảm (reduction). Tổng công việc là \(\Theta(n)\). Nếu chia tương đối đều và kết hợp theo cây cân bằng, span lý tưởng là \(\Theta(n/P+\log P)\).

Khi \(P\) tăng, phần quét mỗi đoạn giảm, nhưng chi phí kết hợp và truyền thông vẫn tồn tại. Nếu số bộ xử lý quá lớn so với dữ liệu, chi phí phối hợp có thể vượt lợi ích song song hóa.

Mô hình song song phù hợp khi câu hỏi là thuật toán mở rộng thế nào theo số bộ xử lý, có bao nhiêu công việc có thể thực hiện đồng thời hoặc đường găng giới hạn tốc độ ra sao. Cần nêu mô hình chia sẻ bộ nhớ hay truyền thông điệp, cách đồng bộ và giả định chi phí truyền dữ liệu.

## 8. Mô hình xác suất và phân tích trung bình

Một số thuật toán có chi phí phụ thuộc vào lựa chọn ngẫu nhiên hoặc vào cách dữ liệu xuất hiện. Khi đó, có thể phân tích kỳ vọng thay vì chỉ xét trường hợp xấu nhất.

Cần phân biệt hai nguồn ngẫu nhiên:

- **Đầu vào ngẫu nhiên:** thuật toán cố định, nhưng dữ liệu được lấy từ một phân phối xác suất.
- **Thuật toán ngẫu nhiên:** thuật toán tự đưa ra lựa chọn ngẫu nhiên, chẳng hạn chọn pivot ngẫu nhiên trong Quick Sort.

Ký hiệu \(C(x,r)\) là chi phí khi đầu vào là \(x\) và các lựa chọn ngẫu nhiên là \(r\). Có thể xét kỳ vọng theo thuật toán:

\[
\mathbb{E}_{r}[C(x,r)]
\]

cho một đầu vào cố định, hoặc kỳ vọng theo cả đầu vào và lựa chọn ngẫu nhiên:

\[
\mathbb{E}_{x,r}[C(x,r)].
\]

Hai biểu thức trả lời hai câu hỏi khác nhau. Kỳ vọng trên mọi đầu vào theo một phân phối không bảo đảm chi phí thấp cho từng đầu vào riêng lẻ. Nếu cần bảo đảm mạnh hơn, có thể phân tích xác suất vượt ngưỡng hoặc cận xác suất cao (high probability).

Ví dụ, Quick Sort chọn pivot ngẫu nhiên có thời gian kỳ vọng \(O(n\log n)\) dưới mô hình phép so sánh, nhưng vẫn có trường hợp xấu nhất \(\Theta(n^2)\). Khi công bố kết quả, cần nói rõ đó là kỳ vọng theo lựa chọn ngẫu nhiên của thuật toán hay theo phân phối đầu vào.

## 9. Phân tích khấu hao không phải mô hình xác suất

Phân tích khấu hao (amortized analysis) thường được dùng khi một thao tác riêng lẻ đôi lúc rất tốn kém, nhưng một chuỗi thao tác dài có chi phí trung bình trên mỗi thao tác được kiểm soát.

Ví dụ, mảng động có thể phải cấp phát vùng nhớ mới và sao chép toàn bộ phần tử khi dung lượng đầy. Một lần thêm phần tử như vậy tốn \(O(n)\), nhưng nếu tăng dung lượng theo hệ số cố định, chi phí khấu hao của thao tác thêm là \(O(1)\) trong chuỗi thao tác.

Phân tích khấu hao có thể dùng phương pháp tổng hợp, phương pháp kế toán hoặc hàm thế năng. Nó không cần giả định thao tác xảy ra theo phân phối xác suất. Kết luận khấu hao bảo đảm chi phí trung bình trên một chuỗi thao tác theo cách phân tích đã chứng minh, kể cả khi chuỗi được chọn bất lợi.

Ngược lại, phân tích kỳ vọng dùng xác suất và phụ thuộc vào phân phối hoặc nguồn ngẫu nhiên đã nêu. Không nên gọi chi phí kỳ vọng là chi phí khấu hao, hoặc ngược lại.

## 10. Chọn mô hình theo mục tiêu: một quy trình thực tế

Có thể chọn mô hình theo trình tự sau.

### Bước 1: Xác định câu hỏi chính

Hãy diễn đạt câu hỏi thành một đại lượng cụ thể:

- Số phép so sánh tối thiểu cần có?
- Thời gian theo kích thước đầu vào?
- Số bit bộ nhớ phụ?
- Số lần đọc/ghi khối dữ liệu?
- Thời gian khi có \(P\) bộ xử lý?
- Chi phí kỳ vọng hay bảo đảm trong trường hợp xấu nhất?

Nếu chưa xác định được đại lượng, chưa nên chọn mô hình.

### Bước 2: Kiểm tra đặc điểm dữ liệu và môi trường

Xem xét:

- Dữ liệu có vừa RAM không?
- Khóa là số nguyên có độ dài cố định, chuỗi dài hay đối tượng tổng quát?
- Có thể dùng phép toán ngoài so sánh không?
- Bộ nhớ có nhiều mức cache và truy cập không đồng đều không?
- Có nhiều bộ xử lý, truyền thông hoặc đồng bộ không?
- Đầu vào có phân phối đã biết hay thuật toán có lựa chọn ngẫu nhiên không?

### Bước 3: Chọn mô hình giữ lại yếu tố chi phối

| Mục tiêu hoặc bối cảnh | Mô hình nên cân nhắc | Đại lượng cần công bố |
|---|---|---|
| Phân tích thuật toán tuần tự thông thường | RAM hoặc word-RAM | Số thao tác cơ bản, số ô nhớ |
| Chứng minh cận dưới sắp xếp tổng quát | Phép so sánh | Số phép so sánh trong trường hợp xấu nhất |
| Xử lý tệp lớn hơn RAM | I/O hoặc external-memory | Số lần chuyển khối, \(M\), \(B\) |
| Tối ưu duyệt ma trận, xử lý mảng lớn | Cache hoặc ideal-cache | Cache miss, kích thước cache và khối |
| Tính toán đa lõi hoặc cụm máy | Mô hình song song | Work, span, \(P\), chi phí giao tiếp |
| Số nguyên lớn hoặc số chính xác tùy ý | Mô hình bit hoặc độ phức tạp số học | Độ dài bit, chi phí phép toán số học |
| Quick Sort ngẫu nhiên hoặc lấy mẫu | Mô hình xác suất | Phân phối, kỳ vọng, xác suất vượt ngưỡng |
| Chuỗi thao tác có thao tác hiếm nhưng đắt | Phân tích khấu hao | Tổng chi phí chuỗi và chi phí khấu hao mỗi thao tác |

### Bước 4: Ghi rõ giả định và đơn vị chi phí

Một mô hình tốt phải cho người đọc biết:

- Kích thước đầu vào được đo bằng gì: số phần tử, số bit, số bản ghi hay số khối.
- Thao tác nào được tính và chi phí của nó là bao nhiêu.
- Dữ liệu có đặc điểm gì: khóa phân biệt, miền giá trị, phân phối hoặc cách lưu trữ.
- Môi trường có bao nhiêu bộ xử lý, dung lượng RAM, kích thước block hoặc cache nếu liên quan.
- Kết quả là trường hợp xấu nhất, tốt nhất, trung bình, kỳ vọng hay khấu hao.
- Những chi phí nào bị bỏ qua và vì sao chúng không chi phối câu hỏi đang xét.

### Bước 5: Kiểm tra độ nhạy của kết luận

Nếu thay đổi giả định, kết luận có còn đúng không? Ví dụ:

- Nếu khóa dài gấp đôi, chi phí so sánh có còn được xem là hằng số không?
- Nếu dữ liệu không còn vừa RAM, thuật toán có phát sinh nhiều I/O ngẫu nhiên không?
- Nếu số bộ xử lý tăng, span hoặc giao tiếp có trở thành nút thắt không?
- Nếu phân phối đầu vào thay đổi, kỳ vọng có còn đại diện không?

Nếu kết luận thay đổi mạnh khi thay đổi một giả định, cần làm nổi bật giả định đó trong báo cáo.

## 11. Ví dụ tổng hợp: chọn mô hình để đánh giá thuật toán sắp xếp

Giả sử cần sắp xếp một tập \(N\) bản ghi theo khóa. Có ba tình huống triển khai khác nhau.

**Tình huống A: bản ghi nằm trong RAM, khóa là đối tượng tổng quát.**

Nếu mục tiêu là đánh giá số lần so sánh cần để sắp xếp, mô hình phép so sánh phù hợp. Có thể dùng cận dưới \(\Omega(N\log N)\) và so sánh với Merge Sort hoặc Heap Sort. Nếu cần đánh giá thời gian tổng thể, dùng RAM hoặc word-RAM và tính thêm chi phí di chuyển bản ghi, cấp phát bộ nhớ.

**Tình huống B: tập dữ liệu lớn hơn RAM và lưu trên SSD hoặc đĩa.**

Mô hình I/O phù hợp hơn để dự đoán số lần chuyển khối. Một thuật toán sắp xếp ngoài có thể giảm số lượt đọc ghi bằng cách tạo run và trộn nhiều run cùng lúc. Số phép so sánh vẫn có ích, nhưng không đủ để đánh giá hiệu năng nếu I/O là nút thắt.

**Tình huống C: khóa là số nguyên có miền nhỏ đã biết.**

Counting Sort có thể dùng bảng đếm và đạt \(O(N+k)\) thời gian với \(k\) giá trị trong miền. Cận dưới sắp xếp bằng so sánh không áp dụng trực tiếp vì thuật toán khai thác giá trị khóa qua chỉ số bảng. Mô hình RAM hoặc word-RAM có thể phù hợp, đồng thời cần tính bộ nhớ \(O(k)\).

Ba tình huống có cùng mục tiêu đầu ra là sắp xếp, nhưng giả định về dữ liệu và môi trường khác nhau nên mô hình phân tích cũng khác nhau. Chọn một mô hình duy nhất cho cả ba có thể che khuất yếu tố quyết định hiệu năng.

## 12. Cách công bố một kết quả phân tích

Một báo cáo phân tích nên giúp người đọc tái tạo cách hiểu về kết quả. Có thể dùng cấu trúc sau:

| Thành phần | Nội dung cần nêu |
|---|---|
| Bài toán | Đầu vào, đầu ra, tiền điều kiện và giới hạn |
| Mục tiêu phân tích | Thời gian, bộ nhớ, phép so sánh, I/O, work/span hoặc kỳ vọng |
| Mô hình | RAM, word-RAM, comparison, I/O, cache, parallel hoặc bit model |
| Kích thước đầu vào | Số phần tử \(n\), số bit \(b\), số khối \(N/B\), hoặc đại lượng phù hợp |
| Giả định | Chi phí thao tác, cấu trúc dữ liệu, phân phối, \(M\), \(B\), \(P\), kích thước từ máy |
| Kết quả | Công thức, ký pháp tiệm cận và trường hợp phân tích |
| Giới hạn | Chi phí bị bỏ qua, điều kiện không còn áp dụng và yếu tố môi trường |

Ví dụ về một kết luận có thể kiểm chứng:

> Với \(N\) khóa phân biệt nằm trong RAM, giả sử thuật toán chỉ thu thập thông tin thứ tự qua phép so sánh hai khóa và mỗi phép so sánh có chi phí đơn vị, mọi thuật toán sắp xếp đúng cần \(\Omega(N\log N)\) phép so sánh trong trường hợp xấu nhất. Kết luận này không tính chi phí di chuyển bản ghi, bộ nhớ phụ hoặc thời gian I/O.

Cách viết này nêu rõ bài toán, mô hình, giả định, đại lượng đo và giới hạn. Người đọc sẽ không nhầm cận dưới phép so sánh với một khẳng định về mọi dạng sắp xếp hoặc thời gian chạy trên mọi phần cứng.

## 13. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Một thuật toán có \(O(n\log n)\) trong mọi mô hình. | Ký pháp phải gắn với đại lượng và mô hình cụ thể; số phép so sánh, số I/O và số phép toán RAM là các chi phí khác nhau. |
| Mô hình RAM xem mọi phép toán trên mọi số nguyên là \(O(1)\). | Giả định hằng số thường áp dụng cho toán hạng vừa một từ máy; số nguyên dài tùy ý cần phân tích theo số bit. |
| Cận dưới \(\Omega(n\log n)\) cấm sắp xếp tuyến tính. | Cận dưới áp dụng cho sắp xếp tổng quát chỉ dựa trên so sánh; Counting Sort và Radix Sort khai thác thêm cấu trúc miền khóa. |
| Ít phép toán hơn luôn có nghĩa chạy nhanh hơn. | Cache miss, I/O, truyền thông, đồng bộ và di chuyển dữ liệu có thể chi phối thời gian. |
| Tăng số bộ xử lý lên gấp đôi thì thời gian luôn giảm một nửa. | Work, span, tải không đều và chi phí giao tiếp giới hạn mức tăng tốc. |
| Chi phí kỳ vọng và chi phí khấu hao giống nhau. | Kỳ vọng dựa trên phân phối xác suất; khấu hao bảo đảm chi phí trung bình trên chuỗi thao tác bằng lập luận tất định. |
| Một kết quả đo thực nghiệm đủ để chứng minh cận tiệm cận. | Đo thực nghiệm phản ánh các kích thước và môi trường đã thử; phân tích tiệm cận cần lập luận về mô hình và quy mô tổng quát. |

Khi chọn mô hình, hãy bắt đầu từ câu hỏi cần trả lời, xác định tài nguyên chi phối, rồi nêu thao tác được tính và giả định về dữ liệu, máy tính cùng phân phối. Sau đó mới phân tích cận trên, cận dưới hoặc kỳ vọng. Một kết quả có giá trị không chỉ nằm ở công thức tiệm cận, mà còn ở việc người đọc hiểu chính xác công thức đó đang đo điều gì và áp dụng trong điều kiện nào.
