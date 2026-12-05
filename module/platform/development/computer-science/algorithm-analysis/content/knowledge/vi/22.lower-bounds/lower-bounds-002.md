# Phát biểu cận dưới phải chỉ rõ mô hình và phạm vi đầu vào

Một phát biểu như “sắp xếp cần ít nhất Ω(n log n) phép so sánh” chỉ có ý nghĩa khi ta biết thuật toán được phép sử dụng những thao tác nào, đầu vào thuộc họ nào và tài nguyên được đo ra sao. Nếu mỗi phép so sánh có chi phí hằng số trong mô hình đang xét, cận số phép so sánh cũng cho cận thời gian tương ứng. Cận dưới không phải là một con số tách rời khỏi mô hình tính toán; nó là giới hạn đã được chứng minh cho một bài toán hoặc một thuật toán dưới những giả định cụ thể.

Ví dụ, mọi thuật toán sắp xếp dựa hoàn toàn vào so sánh khóa cần Ω(n log n) phép so sánh trong trường hợp xấu nhất khi phải sắp xếp n khóa phân biệt tùy ý. Phát biểu này không nói rằng mọi cách sắp xếp trên mọi máy đều cần Ω(n log n) thời gian: counting sort có thể chạy tuyến tính khi khóa là số nguyên trong miền nhỏ và mô hình cho phép truy cập mảng theo chỉ số.

Để phát biểu cận dưới đúng, cần nêu rõ ít nhất năm thành phần: bài toán, họ đầu vào và kích thước đầu vào, mô hình tính toán, đại lượng chi phí, và kiểu bảo đảm đang xét. Bài học này xây dựng cách xác định từng thành phần, chứng minh một cận dưới bằng cây quyết định, rồi chỉ ra cách đọc cận dưới trong phân tích thời gian, bộ nhớ, thuật toán song song và chi phí I/O.

Bài học thuộc chương **Cận dưới** của module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module phân tích tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời kết hợp cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao cận dưới luôn gắn với mô hình tính toán và miền đầu vào.
- Viết một phát biểu cận dưới có đủ bài toán, kích thước, mô hình, tài nguyên và kiểu bảo đảm.
- Phân biệt cận dưới của bài toán với cận dưới của một thuật toán cụ thể.
- Dùng cây quyết định và lập luận đếm để chứng minh cận dưới cho comparison sorting.
- Nhận biết khi nào thay đổi mô hình hoặc giới hạn đầu vào làm cận dưới thay đổi.
- Phân biệt worst-case, average-case, expected và amortized bounds.
- Diễn giải cận dưới về thời gian, bộ nhớ, số phép so sánh, số bước song song và I/O.

## 1. Cận dưới nói điều gì?

Cận dưới mô tả lượng tài nguyên tối thiểu mà một thuật toán phải sử dụng để giải đúng một bài toán trong một mô hình đã xác định. Nếu cận dưới thời gian là Ω(f(n)), điều đó có nghĩa là với những điều kiện được nêu, không thể có thuật toán đúng nào luôn giải bài toán với thời gian tăng chậm hơn bậc f(n) trên phạm vi đang xét.

Ký hiệu Ω là ký hiệu tiệm cận dưới. Với các hàm không âm, phát biểu T(n) = Ω(f(n)) thường có nghĩa tồn tại hằng số c > 0 và n_0 sao cho:

~~~text
T(n) >= c * f(n), với mọi n >= n_0
~~~

Hằng số c và ngưỡng n_0 không cần giống nhau giữa các mô hình hoặc các họ đầu vào. Ký hiệu Ω bỏ qua hệ số hằng và các kích thước nhỏ, nhưng không bỏ qua giả định của bài toán.

### Cận dưới của bài toán và cận dưới của thuật toán

Hai phát biểu sau khác nhau:

- **Cận dưới của một thuật toán:** một cách cài đặt cụ thể cần ít nhất Ω(f(n)) thời gian trên một số đầu vào hoặc trong một kiểu bảo đảm nhất định.
- **Cận dưới của bài toán:** mọi thuật toán đúng trong mô hình đã nêu đều cần ít nhất Ω(f(n)) tài nguyên trên phạm vi đầu vào và kiểu bảo đảm đã nêu.

Cận dưới của bài toán mạnh hơn. Nếu một thuật toán cụ thể chạy trong Ω(n^2), điều đó không chứng minh mọi thuật toán giải bài toán đều cần Ω(n^2). Có thể tồn tại thuật toán khác nhanh hơn.

### Cận dưới không phải dự đoán thời gian chạy

Cận dưới là một giới hạn toán học. Nó không trực tiếp dự đoán thời gian thực tế trên một máy cụ thể. Nếu cận dưới là Ω(n log n), một thuật toán chạy O(n log n) là tiệm cận tối ưu theo mô hình và đại lượng chi phí đó. Tuy nhiên, hai thuật toán cùng bậc vẫn có thể khác nhau nhiều về hằng số, bộ nhớ, truy cập cache hoặc chi phí I/O.

## 2. Năm thành phần của một phát biểu cận dưới

Một phát biểu tốt nên trả lời năm câu hỏi sau.

### 2.1. Bài toán nào cần giải?

Nêu chính xác đầu ra và điều kiện đúng. Sắp xếp có thể là sắp xếp các khóa phân biệt, sắp xếp có khóa trùng, sắp xếp ổn định, hay sắp xếp bản ghi lớn theo một trường khóa. Các yêu cầu khác nhau có thể thay đổi những thao tác cần thực hiện.

Tương tự, tìm kiếm có thể là tìm một phần tử trong mảng chưa sắp xếp, tìm trong mảng đã sắp xếp, tìm một khóa trong cây cân bằng hoặc tìm một đường đi trong đồ thị. Không thể dùng một cận dưới chung mà không chỉ rõ bài toán.

### 2.2. Họ đầu vào và kích thước là gì?

Cần nói đầu vào nào được phép xuất hiện và n đo điều gì. n có thể là số phần tử, số đỉnh, số cạnh, số bit, số ký tự hoặc số bản ghi. Với dữ liệu nhiều chiều, một tham số duy nhất có thể chưa đủ.

Ví dụ, kích thước của đồ thị thường được mô tả bằng cả V là số đỉnh và E là số cạnh. Cận Ω(V+E) cho việc đọc toàn bộ biểu diễn danh sách cạnh có ý nghĩa khác cận Ω(V^2) cho một thuật toán phải kiểm tra mọi cặp đỉnh trong ma trận.

Họ đầu vào cũng cần được nêu: mọi hoán vị, chỉ dãy đã sắp xếp, chỉ đồ thị liên thông, chỉ đồ thị thưa, khóa số nguyên bị chặn, hoặc dữ liệu có cấu trúc đặc biệt. Cận cho mọi đầu vào thường mạnh hơn cận chỉ cho một họ con.

### 2.3. Mô hình tính toán nào được phép?

Mô hình xác định những thao tác mà thuật toán có thể thực hiện và chi phí của từng thao tác. Ví dụ:

- Mô hình so sánh chỉ cho phép so sánh quan hệ giữa các khóa.
- Mô hình RAM thường xem truy cập ô nhớ, phép toán trên từ máy và thao tác cơ bản là chi phí hằng số trong giới hạn kích thước từ.
- Mô hình bit tính chi phí theo số bit phải xử lý, phù hợp với số nguyên rất lớn hoặc phép toán số học có độ dài thay đổi.
- Mô hình external-memory phân biệt bộ nhớ trong và dữ liệu lưu ngoài; chi phí chính có thể là số lần truyền khối dữ liệu.
- Mô hình song song quy định số bộ xử lý, cách giao tiếp và việc đo work, span hoặc thời gian thực thi.

Một cận dưới trong mô hình so sánh không tự động là cận dưới cho mọi mô hình RAM. Khi mô hình cho phép thao tác mạnh hơn, chẳng hạn dùng khóa nguyên làm chỉ số mảng, thuật toán có thể khai thác thông tin mà cây quyết định so sánh không mô tả.

### 2.4. Đo tài nguyên nào?

Từ chi phí phải được cụ thể hóa. Các đại lượng phổ biến gồm:

- Số phép so sánh khóa.
- Số phép toán RAM hoặc số bước máy.
- Số phép toán bit.
- Số ô nhớ hoặc số bit bộ nhớ phụ.
- Số lần đọc/ghi khối dữ liệu.
- Tổng công việc và độ dài đường găng trong thuật toán song song.

Một cận dưới số phép so sánh không nhất thiết là cận dưới cùng hệ số cho thời gian chạy nếu mỗi phép so sánh có chi phí khác nhau. Một cận dưới bộ nhớ cũng không thể được thay thế bằng cận thời gian.

### 2.5. Kiểu bảo đảm nào được xét?

Phát biểu phải nói rõ đang xét trường hợp xấu nhất, trung bình theo phân bố đầu vào, kỳ vọng theo ngẫu nhiên của thuật toán, hay chi phí khấu hao trên một chuỗi thao tác.

Ví dụ, expected comparisons are Ω(n log n) cần chỉ rõ kỳ vọng lấy theo lựa chọn ngẫu nhiên nào và đầu vào được cố định hay lấy từ phân bố nào. Amortized Ω(f(n)) cần xác định chuỗi thao tác hợp lệ và cách tính tổng chi phí.

## 3. Kích thước đầu vào và cách mã hóa

Chọn sai biến n có thể khiến cận dưới đúng về mặt đại số nhưng sai về diễn giải.

### Số phần tử không luôn là độ dài đầu vào

Một mảng có n số nguyên, mỗi số dùng b bit, có độ dài biểu diễn đầu vào xấp xỉ n*b bit. Nếu b tăng theo n, chi phí xử lý bit có thể khác đáng kể so với mô hình xem mỗi số là một từ máy.

Ví dụ, cộng hai số nguyên có b bit cần Ω(b) thời gian trong mô hình bit vì phải đọc thông tin của các bit đầu vào; trong mô hình RAM với từ đủ rộng và phép cộng từ máy là thao tác nguyên thủy, phép cộng có thể được tính là O(1) cho một từ. Hai kết luận không mâu thuẫn vì chúng dùng mô hình khác nhau.

### Đầu vào có nhiều tham số

Đối với đồ thị, n có thể được thay bằng V và E. Đối với ma trận, có thể cần số hàng, số cột và số phần tử khác không. Đối với chuỗi, có thể cần độ dài chuỗi và kích thước bảng chữ cái.

Nếu đầu vào là danh sách cạnh gồm V đỉnh và E cạnh, chỉ riêng việc đọc biểu diễn đã cần Ω(V+E) thời gian trong mô hình mỗi mục được đọc với chi phí hằng số. Viết cận chỉ theo V có thể che mất ảnh hưởng của E.

### Phạm vi đầu vào có thể làm đổi cận

Sắp xếp n khóa phân biệt tùy ý trong mô hình so sánh có cận Ω(n log n). Nhưng nếu các khóa là số nguyên trong miền {0,...,K-1}, counting sort có thể chạy O(n+K) thời gian và dùng O(n+K) bộ nhớ. Khi K = O(n), cận này là O(n). Điều đó không bác bỏ cận Ω(n log n) của comparison sorting; thuật toán đã sử dụng một mô hình và miền khóa khác.

Vì vậy, một cận dưới phải nói rõ liệu đầu vào có thể là mọi hoán vị, có khóa trùng hay không, miền giá trị có bị chặn hay không và thuật toán có được khai thác cấu trúc đó hay không.

## 4. Một số mô hình tính toán thường gặp

### Mô hình so sánh

Thuật toán chỉ thu được thông tin về thứ tự khóa thông qua các phép so sánh. Mỗi phép so sánh giữa hai khóa phân biệt cho biết khóa nào nhỏ hơn. Thuật toán không được xem trực tiếp biểu diễn bit của khóa để tính chỉ số hoặc phân loại theo chữ số.

Mô hình này phù hợp khi khóa là đối tượng tổng quát và thao tác được phép duy nhất để suy ra thứ tự là comparator. Cây quyết định là công cụ tự nhiên để chứng minh cận dưới trong mô hình này.

### Mô hình RAM và word-RAM

Mô hình RAM trừu tượng hóa máy tính bằng các ô nhớ được đánh địa chỉ và một tập phép toán cơ bản. Word-RAM giả định một từ máy chứa w bit và các phép toán trên một từ có chi phí hằng số, trong phạm vi giá trị và địa chỉ biểu diễn được bằng số từ đó.

Cận dưới trong word-RAM cần nêu quan hệ giữa w và kích thước đầu vào. Nếu w đủ lớn để chứa khóa và địa chỉ, thao tác truy cập trực tiếp có thể thay đổi độ khó so với mô hình chỉ so sánh. Không nên giả định một phép toán có thể xử lý số nguyên tùy ý dài trong O(1) nếu mô hình không cho phép.

### Mô hình bit

Mô hình bit tính công việc theo số bit được xử lý. Nó quan trọng với số học chính xác, số nguyên lớn, phân số, đa thức có hệ số lớn hoặc dữ liệu mã hóa. Một thuật toán có O(n) phép toán số học không nhất thiết có O(n) thời gian bit nếu mỗi phép toán xử lý số có độ dài tăng theo n.

### Mô hình external-memory

Mô hình external-memory xem dữ liệu lớn hơn bộ nhớ trong. Bộ nhớ trong có dung lượng M phần tử, mỗi lần truyền giữa bộ nhớ trong và thiết bị lưu trữ di chuyển một khối B phần tử. Đại lượng chi phí chính là số lần I/O, không phải số phép toán CPU.

Một thuật toán có thể dùng O(n log n) phép toán CPU nhưng chỉ O((n/B) log_{M/B}(n/B)) lần I/O, hoặc ngược lại có ít phép toán nhưng truy cập dữ liệu rời rạc gây nhiều I/O. Phải đo đúng tài nguyên mà hệ thống quan tâm.

### Mô hình song song

Trong mô hình song song, cần xác định số bộ xử lý P, chi phí giao tiếp và tài nguyên được đo. Hai đại lượng thường dùng là work W, tổng số thao tác của tất cả bộ xử lý, và span D, số bước trên đường phụ thuộc dài nhất nếu có bộ xử lý không giới hạn.

Một thuật toán chạy trên P bộ xử lý không thể nhanh hơn W/P bước vì tổng công việc phải được thực hiện, và cũng không thể nhanh hơn D bước vì các phụ thuộc trên đường găng phải diễn ra tuần tự. Do đó thời gian T_P có cận dưới:

~~~text
T_P >= max(W/P, D)
~~~

Đây là cận trong mô hình lập lịch lý tưởng. Giao tiếp, đồng bộ, mất cân bằng tải và giới hạn bộ nhớ có thể làm thời gian thực tế lớn hơn.

## 5. Phân biệt các kiểu bảo đảm

Một biểu thức Ω(f(n)) chưa cho biết cận dưới áp dụng cho đầu vào nào hoặc cách lấy trung bình nào. Các kiểu bảo đảm phổ biến cần được tách riêng.

### Worst-case lower bound

Worst-case xét đầu vào khó nhất trong họ đầu vào có kích thước n. Gọi T_A(x) là chi phí thuật toán A trên đầu vào x. Cận dưới worst-case có dạng:

~~~text
max_{x in I_n} T_A(x) = Omega(f(n))
~~~

Trong đó I_n là họ đầu vào hợp lệ có kích thước n. Khi chứng minh cận dưới cho bài toán, mục tiêu thường là chỉ ra mọi thuật toán đúng đều có một đầu vào trong I_n buộc nó trả ít nhất bậc f(n) chi phí.

### Average-case lower bound

Average-case cần một phân bố xác suất D_n trên đầu vào. Chi phí trung bình là:

~~~text
E_{x ~ D_n}[T_A(x)]
~~~

Một cận dưới trung bình chỉ đúng với phân bố đã nêu. Không thể kết luận nó đúng với mọi phân bố. Nếu D_n tập trung vào đầu vào dễ, chi phí trung bình có thể nhỏ hơn đáng kể worst-case.

### Expected lower bound cho thuật toán ngẫu nhiên

Với thuật toán ngẫu nhiên, T_A(x,r) còn phụ thuộc vào kết quả ngẫu nhiên r. Có thể xét đầu vào cố định x và lấy kỳ vọng theo r:

~~~text
E_r[T_A(x,r)]
~~~

Hoặc lấy kỳ vọng cả theo đầu vào và ngẫu nhiên:

~~~text
E_{x ~ D_n, r}[T_A(x,r)]
~~~

Phải nói rõ kỳ vọng lấy theo biến nào. Cận dưới cho mọi thuật toán ngẫu nhiên trên worst-case input không đồng nghĩa với cận dưới trung bình theo một phân bố đầu vào cụ thể.

### Amortized lower bound

Phân tích khấu hao xét tổng chi phí của một chuỗi thao tác hợp lệ. Nếu chuỗi có m thao tác, ta quan tâm:

~~~text
sum_{i=1}^{m} c_i
~~~

Một cận dưới khấu hao cần chỉ ra rằng các chuỗi thao tác trong phạm vi đã chọn buộc tổng chi phí ít nhất một bậc nào đó. Cận cho một thao tác riêng lẻ không tự động là cận cho chi phí khấu hao mỗi thao tác.

### Bảng so sánh

| Kiểu bảo đảm | Đối tượng lấy cực trị hoặc trung bình | Điều phải nêu rõ |
| --- | --- | --- |
| Worst-case | Đầu vào tốn kém nhất | Họ đầu vào I_n |
| Average-case | Trung bình theo đầu vào | Phân bố D_n |
| Expected randomized | Trung bình theo lựa chọn ngẫu nhiên | Nguồn ngẫu nhiên và đầu vào cố định hay ngẫu nhiên |
| Amortized | Tổng chi phí chuỗi thao tác | Tập chuỗi hợp lệ và số thao tác m |

## 6. Các kỹ thuật chứng minh cận dưới

Không có một kỹ thuật duy nhất phù hợp mọi bài toán. Một số phương pháp phổ biến là:

### Cây quyết định và đếm số khả năng

Mô hình hóa mỗi thao tác quan sát được như một nhánh của cây. Nếu thuật toán phải phân biệt nhiều trường hợp đầu vào khác nhau, cây cần đủ lá để biểu diễn các kết quả khác nhau. Chiều cao cây tạo ra cận dưới số thao tác quan sát.

### Lập luận đối kháng

Một đối thủ trả lời các truy vấn hoặc tiết lộ thông tin theo cách giữ lại nhiều khả năng nhất, cho đến khi thuật toán buộc phải thực hiện đủ thao tác để xác định đáp án. Đối thủ phải nhất quán với ít nhất một đầu vào hợp lệ; nếu không, lập luận không chứng minh được cận.

### Lập luận thông tin

Nếu thuật toán cần xác định một trong N khả năng và mỗi phép quan sát chỉ cung cấp tối đa b bit thông tin, cần ít nhất (log_2 N)/b phép quan sát trong mô hình phù hợp. Phải chứng minh rằng các khả năng thực sự phân biệt được và phép quan sát không cung cấp nhiều hơn lượng thông tin đã giả định.

### Quy dẫn

Nếu bài toán B khó ít nhất bằng bài toán A, một thuật toán giải B nhanh hơn cận đã biết cho A có thể được dùng để giải A nhanh hơn thông qua phép biến đổi đầu vào và đầu ra có chi phí được kiểm soát. Khi đó cận dưới của A chuyển sang B.

### Đếm lượng dữ liệu bắt buộc phải đọc hoặc xuất

Nếu thuật toán phải đọc mọi phần tử vì bất kỳ phần tử nào cũng có thể làm thay đổi kết quả, chỉ riêng việc đọc đầu vào đã cho một cận dưới tuyến tính. Tương tự, nếu đầu ra cần ghi n mục, việc xuất kết quả đã cần Ω(n) thao tác ghi trong mô hình mỗi mục được ghi với chi phí hằng số.

Mỗi phương pháp dựa trên một mô hình quan sát hoặc chi phí cụ thể. Một chứng minh cận dưới tốt phải giải thích vì sao mô hình đó bao phủ mọi thuật toán được phép trong phạm vi phát biểu.

## 7. Ví dụ kinh điển: cận dưới sắp xếp bằng so sánh

Xét bài toán sắp xếp n khóa phân biệt tùy ý trong mô hình so sánh. Thuật toán chỉ được hỏi kết quả so sánh giữa hai khóa. Ta muốn chứng minh mọi thuật toán đúng đều cần Ω(n log n) phép so sánh trong trường hợp xấu nhất.

### Cây quyết định của thuật toán

Mỗi nút trong cây biểu diễn một phép so sánh giữa hai khóa. Với hai khóa phân biệt, kết quả có hai khả năng: khóa thứ nhất nhỏ hơn hoặc lớn hơn khóa thứ hai. Mỗi kết quả dẫn đến một nhánh.

Một đường đi từ gốc đến lá mô tả chuỗi kết quả so sánh mà thuật toán đã nhận. Tại lá, thuật toán phải biết thứ tự cuối cùng của tất cả khóa và có thể xuất ra hoán vị đã sắp xếp.

### Vì sao cần ít nhất n! lá?

Có n! hoán vị đầu vào khác nhau của n khóa phân biệt. Xem mỗi khóa là một phần tử có định danh riêng, dù giá trị khóa được dùng để so sánh. Nếu hai hoán vị khác nhau đi đến cùng một lá, thuật toán đã nhận cùng chuỗi kết quả so sánh và phải đưa ra cùng hoán vị các định danh. Nhưng một hoán vị đầu ra không thể sắp xếp đúng các định danh cho cả hai thứ tự khóa đầu vào khác nhau.

Do đó mỗi hoán vị phải được phân biệt ở một lá riêng. Cây quyết định có ít nhất n! lá.

### Từ số lá đến chiều cao

Một cây nhị phân có chiều cao h có nhiều nhất 2^h lá. Nếu có ít nhất n! lá thì:

~~~text
2^h >= n!
h >= log_2(n!)
~~~

Dùng xấp xỉ Stirling:

~~~text
n! = sqrt(2*pi*n) * (n/e)^n * (1 + O(1/n))
log_2(n!) = n*log_2(n) - Theta(n)
~~~

Suy ra:

~~~text
h = Omega(n log n)
~~~

Chiều cao là số phép so sánh lớn nhất trên một đường đi. Vì vậy mọi thuật toán comparison sorting có worst-case comparisons là Ω(n log n).

### Kết luận cận dưới có phạm vi chính xác

Phát biểu đầy đủ là: **Trong mô hình so sánh, với đầu vào gồm n khóa phân biệt tùy ý và yêu cầu xuất thứ tự tăng dần, mọi thuật toán sắp xếp đúng đều cần Ω(n log n) phép so sánh trong trường hợp xấu nhất.**

Phát biểu này không khẳng định mọi thuật toán trên số nguyên hoặc mọi mô hình RAM đều cần Ω(n log n) thời gian. Nó cũng không nói mọi đầu vào riêng lẻ đều cần n log n phép so sánh. Cận worst-case nói rằng với mỗi thuật toán có một đầu vào khó trong họ đầu vào đã nêu.

## 8. Vì sao counting sort không mâu thuẫn với cận dưới?

Counting sort không sắp xếp bằng cách chỉ hỏi quan hệ nhỏ hơn/lớn hơn giữa từng cặp khóa. Nó dùng giá trị khóa nguyên để đánh chỉ số vào mảng đếm. Nếu khóa thuộc miền nhỏ 0 đến K-1, thuật toán có thể đếm số lần xuất hiện từng giá trị, tính vị trí và ghi các phần tử ra kết quả.

Với n phần tử và miền khóa K, thời gian thường là O(n+K). Khi K = O(n), thời gian là O(n). Đây là kết quả tốt hơn Ω(n log n) nếu chỉ so sánh hai bậc hàm.

Không có mâu thuẫn vì hai phát biểu dùng mô hình khác nhau:

| Thuộc tính | Comparison sorting | Counting sort |
| --- | --- | --- |
| Thông tin được phép dùng | Kết quả so sánh khóa | Giá trị nguyên làm chỉ số |
| Miền khóa | Khóa phân biệt tùy ý | Miền hữu hạn được biết hoặc bị chặn |
| Chi phí chính | Phép so sánh | Đếm và truy cập mảng |
| Cận/thời gian điển hình | Worst-case Ω(n log n) comparisons | O(n+K) time |

Nếu K rất lớn so với n, counting sort có thể không còn hiệu quả về thời gian hoặc bộ nhớ. Nếu khóa là đối tượng tổng quát không thể ánh xạ trực tiếp sang chỉ số, giả định của counting sort không áp dụng.

Radix sort cũng khai thác biểu diễn chữ số của khóa và thường có thời gian O(d(n+b)) với d lượt xử lý chữ số và cơ số b, tùy cách cài đặt. Nó không phải thuật toán comparison sorting thuần túy. Một lần nữa, cận dưới phải đi cùng mô hình và miền dữ liệu.

## 9. Ví dụ đối kháng: tìm phần tử lớn nhất

Xét bài toán tìm phần tử lớn nhất trong mảng n số phân biệt, trong mô hình so sánh. Ta chứng minh cần ít nhất n-1 phép so sánh.

Mỗi phần tử trừ phần tử lớn nhất phải bị chứng minh là không thể là cực đại. Một phép so sánh giữa hai phần tử chỉ có thể loại một trong hai khỏi tư cách cực đại: phần tử nhỏ hơn thua phép so sánh. Vì vậy, sau một phép so sánh, nhiều nhất một ứng viên bị loại.

Ban đầu có n phần tử đều có thể là lớn nhất. Để chỉ còn một ứng viên, thuật toán phải loại ít nhất n-1 ứng viên. Do đó cần ít nhất n-1 phép so sánh:

~~~text
T_max(n) >= n - 1 = Omega(n)
~~~

Thuật toán duyệt tuyến tính, giữ phần tử lớn nhất hiện tại và so sánh với từng phần tử còn lại, dùng đúng n-1 phép so sánh. Vì thế cận dưới là chặt trong mô hình này.

### Phát biểu chính xác

Trong mô hình so sánh, với đầu vào gồm n số phân biệt tùy ý và yêu cầu trả về phần tử lớn nhất, mọi thuật toán đúng cần ít nhất n-1 phép so sánh trong trường hợp xấu nhất; thuật toán quét tuyến tính đạt n-1 phép so sánh.

Ví dụ này cho thấy một cận dưới có thể được chứng minh bằng cách đếm số ứng viên cần loại. Nó cũng cho thấy phải nêu đầu ra: tìm một cực đại khác với sắp xếp toàn bộ dãy.

## 10. Quy dẫn giữa các bài toán

Quy dẫn dùng một bài toán đã biết là khó để chứng minh bài toán khác cũng khó. Giả sử có phép biến đổi R biến đầu vào của bài toán A thành đầu vào của B, và từ lời giải của B có thể khôi phục lời giải A.

Nếu phép biến đổi và bước khôi phục tốn O(g(n)) thời gian, còn một thuật toán cho B tốn T_B thời gian, ta có thể giải A với thời gian:

~~~text
T_A(n) <= O(g(n)) + T_B(size_after_reduction)
~~~

Nếu đã biết mọi thuật toán giải A cần Ω(f(n)) và chi phí biến đổi nhỏ hơn bậc f(n), thì thuật toán giải B phải chịu chi phí đủ lớn để không tạo ra thuật toán A nhanh hơn cận đã biết.

### Các điều phải kiểm tra

1. Phép biến đổi phải tạo ra đầu vào B hợp lệ.
2. Kích thước đầu vào sau biến đổi phải được chặn theo kích thước ban đầu.
3. Từ kết quả B phải khôi phục được đáp án A.
4. Chi phí biến đổi và khôi phục phải được tính.
5. Mô hình tính toán phải cho phép thực hiện phép biến đổi với chi phí đã giả định.

Nếu bỏ qua chi phí biến đổi, một quy dẫn có thể truyền cận dưới sai. Nếu đầu vào B sau biến đổi lớn hơn rất nhiều, cận theo kích thước B cũng cần được chuyển về biến kích thước của A một cách cẩn thận.

## 11. Cận dưới về bộ nhớ

Cận dưới không chỉ dành cho thời gian. Ta cũng có thể hỏi một thuật toán cần tối thiểu bao nhiêu bit hoặc ô nhớ phụ để giải bài toán.

### Phân biệt bộ nhớ đầu vào, đầu ra và bộ nhớ phụ

- **Bộ nhớ đầu vào:** nơi lưu dữ liệu được cung cấp cho thuật toán.
- **Bộ nhớ đầu ra:** nơi ghi kết quả; một số mô hình cho phép ghi tuần tự mà không tính toàn bộ đầu ra là bộ nhớ phụ.
- **Bộ nhớ phụ:** vùng nhớ thuật toán sử dụng ngoài đầu vào và đầu ra theo quy ước của mô hình.

Một phát biểu space lower bound phải nêu rõ có tính đầu vào và đầu ra hay không, có cho phép ghi đè đầu vào hay không, và thuật toán có được truy cập ngẫu nhiên hay chỉ đọc tuần tự.

### Cận dưới do thông tin phải lưu

Nếu thuật toán phải phân biệt N trạng thái hoặc kết quả có thể có trong một thời điểm và cần giữ đủ thông tin để xử lý phần còn lại, một trạng thái bộ nhớ có thể mã hóa tối đa 2^s trạng thái nếu dùng s bit. Nếu cần ít nhất N trạng thái phân biệt, ta có:

~~~text
2^s >= N
s >= log_2(N)
~~~

Đây là một khuôn mẫu lập luận thông tin. Để áp dụng, phải chứng minh các trạng thái thực sự không thể gộp lại mà vẫn cho kết quả đúng trên mọi phần tiếp theo hợp lệ.

### Ví dụ về đầu ra không tự động là bộ nhớ phụ

Sắp xếp cần tạo ra một thứ tự gồm n phần tử, nhưng điều đó không có nghĩa mọi thuật toán bắt buộc cần Ω(n) bộ nhớ phụ. Một thuật toán có thể sắp xếp tại chỗ và dùng bộ nhớ phụ nhỏ, đồng thời ghi đè mảng đầu vào. Nếu yêu cầu giữ nguyên đầu vào, xuất ra mảng riêng hoặc chạy theo luồng, bài toán bộ nhớ đã thay đổi.

## 12. Cận dưới trong mô hình I/O

Khi dữ liệu lớn hơn bộ nhớ chính, thời gian CPU có thể không còn là tài nguyên chi phối. Mô hình I/O thường dùng ba tham số:

- N: số phần tử dữ liệu.
- M: số phần tử có thể giữ trong bộ nhớ trong.
- B: số phần tử được truyền trong một khối I/O.

Một lần đọc hoặc ghi một khối B phần tử được tính là một I/O. Thuật toán có thể xử lý dữ liệu trong bộ nhớ trong với nhiều phép toán CPU giữa các lần truyền, nhưng mỗi lần truy cập dữ liệu ngoài bộ nhớ phải trả chi phí I/O.

### Cận dưới I/O cho sắp xếp

Trong mô hình external-memory comparison sorting chuẩn, với bộ nhớ trong M phần tử và khối B phần tử, dưới các điều kiện điển hình N >= M >= 2B, số lần I/O cần thiết để sắp xếp có cận dưới dạng:

~~~text
Omega((N/B) * log_(M/B)(N/B))
~~~

Biểu thức cho thấy dữ liệu được chuyển theo khối, nên có hệ số N/B thay vì N. Khả năng giữ M phần tử trong bộ nhớ cho phép tạo và trộn các dãy đã sắp xếp; vì vậy log cơ số M/B xuất hiện trong số mức xử lý.

Đây là cận cho mô hình external-memory và sắp xếp dựa trên so sánh với các giả định về M, B và N. Không nên áp dụng biểu thức này như cận CPU cho mọi thuật toán sắp xếp trong RAM.

### Vì sao phải ghi rõ tài nguyên I/O?

Hai thuật toán có thể có số phép so sánh tương tự nhưng số lần đọc/ghi khối khác nhau. Thuật toán truy cập tuần tự thường tận dụng tốt việc truyền theo khối; thuật toán truy cập ngẫu nhiên có thể gây nhiều lần đọc khối dù thực hiện ít phép toán số học.

Khi phát biểu cận dưới I/O, cần nêu kích thước khối, dung lượng bộ nhớ trong, dữ liệu có được lưu trữ ngoài hay không và mỗi lần truyền được tính như thế nào.

## 13. Cận dưới cho thuật toán ngẫu nhiên

Một thuật toán ngẫu nhiên có thể chạy nhanh trên hầu hết các kết quả ngẫu nhiên nhưng vẫn có một số lần chạy tốn kém. Vì vậy, khi chứng minh cận dưới, cần xác định rõ ta đang nói về thời gian lớn nhất theo mọi kết quả ngẫu nhiên hay thời gian kỳ vọng.

### Cận dưới worst-case theo đầu vào và ngẫu nhiên

Với thuật toán A, đầu vào x và chuỗi ngẫu nhiên r, ký hiệu T_A(x,r) là chi phí. Một dạng bảo đảm thường gặp là:

~~~text
max_x E_r[T_A(x,r)] = Omega(f(n))
~~~

Nghĩa là tồn tại đầu vào x khó sao cho chi phí kỳ vọng theo các lựa chọn ngẫu nhiên vẫn ít nhất bậc f(n). Đây là phát biểu khác với:

~~~text
E_{x ~ D_n, r}[T_A(x,r)] = Omega(f(n))
~~~

Phát biểu thứ hai còn phụ thuộc phân bố đầu vào x. Không được bỏ dấu max hoặc phân bố khi diễn giải một định lý.

### Nguyên lý Yao

Nguyên lý Yao là một công cụ phổ biến để chứng minh cận dưới kỳ vọng cho thuật toán ngẫu nhiên. Ý tưởng là chọn một phân bố D trên đầu vào sao cho mọi thuật toán xác định đều có chi phí trung bình ít nhất L dưới D. Khi đó mọi thuật toán ngẫu nhiên cũng phải có worst-case expected cost ít nhất L, trong mô hình và điều kiện của định lý.

Lập luận trực giác: thuật toán ngẫu nhiên có thể xem là chọn một thuật toán xác định theo hạt giống ngẫu nhiên. Nếu trung bình theo D của mọi thuật toán xác định đều không thấp hơn L, việc trộn các thuật toán xác định bằng ngẫu nhiên không thể làm trung bình thấp hơn L trên toàn bộ phân bố D. Do đó phải có ít nhất một đầu vào mà kỳ vọng theo ngẫu nhiên đạt ít nhất L.

Khi áp dụng Yao, phải nêu phân bố D, lớp thuật toán xác định được xét, đại lượng chi phí và điều kiện minimax. Chỉ nói “ngẫu nhiên không thể nhanh hơn” mà không đưa ra phân bố và lập luận không phải là chứng minh.

## 14. Từ cận dưới đến thuật toán tiệm cận tối ưu

Cận dưới cho biết điều tốt nhất có thể đạt trong mô hình. Cận trên của một thuật toán cụ thể cho biết thuật toán đó làm được đến mức nào. Khi hai cận khớp nhau về bậc, ta có kết luận tiệm cận chặt.

Ví dụ với comparison sorting:

~~~text
Lower bound for every algorithm: Omega(n log n)
Upper bound of mergesort:       O(n log n)
Upper bound of heapsort:        O(n log n)
~~~

Do đó mergesort và heapsort là tối ưu tiệm cận theo worst-case number of comparisons trong mô hình so sánh. Điều này không có nghĩa chúng giống nhau về bộ nhớ, tính ổn định, locality hay thời gian thực tế.

### Ba tình huống khi so sánh cận

1. **Cận dưới và cận trên khớp:** nếu bài toán có lower bound Ω(f(n)) và thuật toán có upper bound O(f(n)), độ phức tạp tối ưu tiệm cận là Θ(f(n)) trong mô hình đã nêu.
2. **Cận trên chưa khớp cận dưới:** nếu lower bound là Ω(n) nhưng thuật toán tốt nhất đang biết là O(n log n), chưa thể kết luận thuật toán tối ưu. Có thể còn thuật toán tốt hơn hoặc chứng minh cận dưới chưa đủ mạnh.
3. **Cận dưới yếu hơn nhiều:** cận Ω(n) không chứng minh thuật toán O(n^2) là tối ưu. Nó chỉ loại trừ thuật toán nhanh hơn tuyến tính trong phạm vi đã nêu.

Không nên gọi một thuật toán là tối ưu tuyệt đối nếu chỉ chứng minh tối ưu trong mô hình so sánh hoặc theo một đại lượng chi phí cụ thể.

## 15. Cận dưới và chi phí thực nghiệm

Đo thực nghiệm giúp đánh giá một cài đặt, nhưng không thay thế chứng minh cận dưới. Benchmark có thể cho thấy thời gian tăng gần n log n trên dữ liệu đã thử; nó không chứng minh mọi thuật toán trong mô hình đều cần Ω(n log n).

Khi đối chiếu lý thuyết với thực nghiệm, hãy:

- Ghi rõ loại dữ liệu và miền giá trị đã dùng.
- Ghi mô hình máy, kích thước từ, bộ nhớ và cách đo thời gian.
- Đo đúng đại lượng mà cận dưới nói đến, chẳng hạn số phép so sánh hoặc số lần I/O.
- Tách thời gian khởi tạo, đọc dữ liệu, tính toán và ghi kết quả khi chúng có ý nghĩa.
- Thử nhiều kích thước n và nhiều dạng đầu vào đại diện.
- So sánh tốc độ tăng trưởng thay vì chỉ so một kích thước nhỏ.

Một thuật toán có thể đạt cận dưới về số phép so sánh nhưng chạy chậm do truy cập bộ nhớ kém. Ngược lại, một thuật toán có nhiều phép so sánh hơn vẫn có thể nhanh hơn nhờ cache, vector hóa hoặc giảm chi phí nhánh. Cận dưới chỉ áp dụng cho đại lượng và mô hình đã chứng minh.

## 16. Quy trình viết và kiểm tra một phát biểu cận dưới

Trước khi sử dụng một kết quả Ω trong báo cáo hoặc thiết kế thuật toán, hãy hoàn thành các bước sau:

1. **Viết bài toán:** mô tả đầu vào hợp lệ, đầu ra yêu cầu và điều kiện đúng.
2. **Chốt họ đầu vào:** mọi đầu vào hay chỉ một lớp có cấu trúc; khóa có phân biệt; miền giá trị có bị chặn.
3. **Định nghĩa kích thước:** n là số phần tử, V và E của đồ thị, độ dài bit hay một bộ tham số.
4. **Chọn mô hình:** comparison, RAM, word-RAM, bit, external-memory, streaming hay parallel.
5. **Chọn đại lượng chi phí:** thời gian, so sánh, bit, bộ nhớ phụ, I/O, work hoặc span.
6. **Nêu kiểu bảo đảm:** worst-case, average-case theo phân bố, expected theo ngẫu nhiên hay amortized trên chuỗi.
7. **Chọn phương pháp chứng minh:** cây quyết định, đếm thông tin, đối kháng, quy dẫn hoặc lượng dữ liệu bắt buộc phải đọc.
8. **Kiểm tra lượng từ:** cận áp dụng cho mọi thuật toán hay một thuật toán; cho mọi đầu vào hay tồn tại đầu vào khó.
9. **Kiểm tra điều kiện của mô hình:** thuật toán có được phép dùng phép toán mạnh hơn, truy cập chỉ số, bảng tra hoặc bộ nhớ ngoài hay không.
10. **So sánh với cận trên:** chỉ kết luận tối ưu khi có thuật toán đạt cùng bậc trong đúng mô hình và đại lượng.

### Mẫu phát biểu có thể tái sử dụng

~~~text
Bài toán: [đầu vào, đầu ra và điều kiện đúng].
Họ đầu vào: [mọi đầu vào / họ con cụ thể].
Kích thước: [n, V, E, số bit, ...].
Mô hình: [comparison / RAM / bit / I/O / parallel / ...].
Chi phí: [so sánh / thời gian / bộ nhớ / I/O / work / span].
Bảo đảm: [worst-case / average theo D / expected theo r / amortized].
Kết luận: mọi thuật toán đúng trong phạm vi trên cần Omega(f(size)) [đơn vị].
~~~

Nếu không thể điền một trong các dòng trên, phát biểu cận dưới vẫn chưa đủ rõ để so sánh hoặc áp dụng.

## 17. Những lỗi thường gặp khi phát biểu cận dưới

- **Bỏ qua mô hình:** nói mọi thuật toán sắp xếp cần Ω(n log n) thời gian mà không giới hạn ở mô hình so sánh.
- **Không nêu họ đầu vào:** dùng cận cho mọi hoán vị để kết luận cho một tập đầu vào đã sắp xếp hoặc có cấu trúc đặc biệt.
- **Dùng sai kích thước:** đo n là số phần tử trong khi độ dài mã hóa hoặc độ dài bit của từng phần tử cũng tăng.
- **Nhầm cận của thuật toán với cận của bài toán:** một cài đặt O(n^2) không chứng minh bài toán cần Ω(n^2).
- **Nhầm worst-case với average-case:** cận trung bình phụ thuộc phân bố đầu vào; cận worst-case không cần phân bố.
- **Nhầm kỳ vọng với khấu hao:** expected lấy trung bình theo biến ngẫu nhiên; amortized chặn tổng chi phí của chuỗi thao tác.
- **Không nêu đại lượng chi phí:** số phép so sánh, thời gian CPU, I/O và bộ nhớ là các tài nguyên khác nhau.
- **Bỏ chi phí quy dẫn:** phép biến đổi đầu vào có thể làm mất cận nếu chi phí hoặc kích thước sau biến đổi không được kiểm soát.
- **Kết luận tối ưu quá sớm:** chỉ có lower bound Ω(n) và upper bound O(n log n) thì chưa đủ để kết luận Θ(n log n).
- **Dùng kết quả thực nghiệm như chứng minh:** benchmark trên hữu hạn dữ liệu không chứng minh cận dưới cho mọi thuật toán.

## 18. Bài tập tự kiểm tra

### Bài 1: Viết lại phát biểu

Phát biểu sau chưa đủ rõ: “Tìm kiếm cần Ω(n) thời gian.” Hãy nêu những thông tin còn thiếu.

**Gợi ý trả lời:** cần nói tìm kiếm trong cấu trúc nào, dữ liệu có được sắp xếp không, truy vấn là tìm khóa có tồn tại hay không, n đo số phần tử hay độ dài biểu diễn, mô hình cho phép thao tác nào, và cận là worst-case hay average-case. Trong mảng chưa sắp xếp và mô hình chỉ đọc từng phần tử, tìm một khóa có thể cần Ω(n) trong worst-case; trong mảng đã sắp xếp có thể dùng binary search với O(log n) phép so sánh.

### Bài 2: Cận dưới tìm cực đại

Trong mô hình so sánh, tại sao tìm phần tử lớn nhất trong n phần tử cần ít nhất n-1 phép so sánh?

**Gợi ý trả lời:** ban đầu mọi phần tử đều có thể là cực đại. Một phép so sánh chỉ loại được nhiều nhất một ứng viên vì phần tử nhỏ hơn không thể là cực đại. Cần loại n-1 ứng viên. Quét tuyến tính đạt đúng n-1 phép so sánh nên cận là chặt.

### Bài 3: Counting sort

Counting sort chạy O(n+K) với n khóa nguyên trong miền 0 đến K-1. Điều này có bác bỏ cận Ω(n log n) cho comparison sorting không?

**Gợi ý trả lời:** không. Counting sort dùng giá trị khóa làm chỉ số và không thuộc mô hình so sánh thuần túy. Ngoài ra, miền khóa bị giới hạn bởi K. Phát biểu cận dưới comparison sorting không bao phủ thuật toán khai thác trực tiếp miền giá trị.

### Bài 4: Cận dưới song song

Một thuật toán có work W và span D, chạy trên P bộ xử lý. Hãy nêu hai lý do thời gian không thể nhỏ hơn max(W/P,D).

**Gợi ý trả lời:** P bộ xử lý thực hiện tối đa P đơn vị công việc mỗi bước nên cần ít nhất W/P bước; các thao tác trên đường phụ thuộc dài nhất phải thực hiện theo thứ tự nên cần ít nhất D bước.

### Bài 5: Kiểm tra tính chặt

Một bài toán có lower bound Ω(n log n) trong mô hình so sánh và có thuật toán chạy O(n log n) phép so sánh. Có thể kết luận điều gì?

**Gợi ý trả lời:** thuật toán đạt tối ưu tiệm cận về số phép so sánh worst-case trong mô hình so sánh và phạm vi đầu vào của cận dưới. Không thể tự động kết luận nó tối ưu về bộ nhớ, I/O hoặc thời gian trên mọi mô hình.

## Kết luận

Cận dưới luôn là một phát biểu có điều kiện. Để hiểu đúng một kết quả Ω, phải xác định bài toán, họ đầu vào, kích thước và cách mã hóa, mô hình tính toán, đại lượng chi phí và kiểu bảo đảm. Bỏ một trong các thành phần này có thể khiến ta áp dụng một định lý ngoài phạm vi của nó.

Cây quyết định chứng minh rằng sắp xếp n khóa phân biệt tùy ý bằng so sánh cần Ω(n log n) phép so sánh trong trường hợp xấu nhất: thuật toán phải phân biệt n! hoán vị, nên cây nhị phân cần ít nhất n! lá và chiều cao ít nhất log_2(n!). Counting sort không mâu thuẫn với cận này vì nó dùng mô hình và miền khóa khác.

Cùng nguyên tắc áp dụng cho cận dưới bộ nhớ, I/O và song song. Khi cận dưới và cận trên khớp nhau trong cùng mô hình, cùng họ đầu vào và cùng đại lượng chi phí, ta mới có thể kết luận độ phức tạp tiệm cận chặt và thuật toán đạt tối ưu trong phạm vi đó.
