# Bản đồ thuật ngữ: cận trên, cận dưới, tiệm cận, kỳ vọng và khấu hao

Phân tích thuật toán giúp trả lời hai câu hỏi gắn liền với nhau: một thuật toán có cho kết quả đúng hay không, và chi phí để tạo ra kết quả đó tăng như thế nào khi đầu vào lớn dần? Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, ta đánh giá tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng mô hình chi phí, ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất. Ta cũng cần hiểu cận dưới, độ khó của bài toán, thuật toán song song, chi phí I/O và đo thực nghiệm để chọn giải pháp phù hợp với quy mô đầu vào.

Bài này xây dựng bản đồ cho năm nhóm thuật ngữ thường xuất hiện cùng nhau: **cận trên**, **cận dưới**, **tiệm cận**, **kỳ vọng** và **khấu hao**. Chúng trả lời những câu hỏi khác nhau. Cận trên giới hạn mức tăng của chi phí; cận dưới cho biết chi phí không thể thấp hơn một mức nào đó; ký pháp tiệm cận mô tả tốc độ tăng khi kích thước đầu vào đủ lớn; kỳ vọng mô tả chi phí trung bình theo một phân phối xác suất; còn khấu hao phân tích chi phí trung bình trên một chuỗi thao tác, kể cả khi từng thao tác có chi phí rất khác nhau.

Sau bài học, người học có thể:

- Xác định đại lượng đầu vào và mô hình chi phí cần phân tích.
- Phân biệt \(O\), \(\Omega\) và \(\Theta\), đồng thời phát biểu rõ trường hợp đang xét.
- Giải thích vì sao \(O(n^2)\) vẫn là một cận trên hợp lệ cho một thuật toán có chi phí \(\Theta(n)\).
- Phân biệt chi phí kỳ vọng với chi phí khấu hao.
- Dùng ví dụ tìm kiếm, sắp xếp và mảng động để đọc đúng các kết luận về độ phức tạp.

## 1. Bắt đầu từ đại lượng cần đo

Trước khi viết \(O(n)\) hay \(\Theta(n\log n)\), cần xác định \(n\) đại diện cho điều gì. Với một mảng, \(n\) thường là số phần tử. Với đồ thị, kích thước đầu vào thường được mô tả bằng cả số đỉnh \(V\) và số cạnh \(E\). Với một số nguyên rất lớn, số bit biểu diễn số đó mới là thước đo thích hợp; giá trị số học của nó có thể lớn hơn rất nhiều so với độ dài đầu vào. Với chuỗi, kích thước thường là số ký tự hoặc số byte.

Một thuật toán có thể được đánh giá theo nhiều loại chi phí:

| Đại lượng | Ý nghĩa | Câu hỏi điển hình |
|---|---|---|
| Thời gian \(T(n)\) | Số phép toán cơ bản hoặc thời gian thực thi theo mô hình đã chọn | Khi đầu vào tăng gấp đôi, lượng công việc tăng ra sao? |
| Bộ nhớ \(S(n)\) | Lượng bộ nhớ thuật toán cần dùng | Cần bao nhiêu ô nhớ, byte hoặc khung ngăn xếp? |
| Chi phí I/O | Số lần đọc/ghi hoặc số khối dữ liệu phải truyền giữa các tầng lưu trữ | Dữ liệu lớn hơn bộ nhớ chính sẽ tốn bao nhiêu lần truy cập đĩa? |
| Chi phí song song | Công việc tổng cộng và độ dài đường thực thi phụ thuộc tuần tự | Có thể rút ngắn thời gian bằng cách dùng nhiều bộ xử lý đến mức nào? |

Trong phân tích lý thuyết, ta thường đếm số phép toán cơ bản thay vì đo giây. Một phép so sánh, phép gán hoặc phép truy cập phần tử có thể được xem là một đơn vị chi phí trong mô hình đơn giản. Đây là một giả định: trên máy thật, phép toán số nguyên lớn, truy cập bộ nhớ và đọc dữ liệu từ đĩa không có cùng thời gian. Mô hình phải phù hợp với câu hỏi cần trả lời.

Ta cũng cần nêu rõ đang phân tích trường hợp nào:

- **Trường hợp tốt nhất**: chi phí nhỏ nhất trong các đầu vào có cùng kích thước.
- **Trường hợp xấu nhất**: chi phí lớn nhất trong các đầu vào có cùng kích thước.
- **Trường hợp trung bình**: chi phí trung bình theo một phân phối đầu vào được xác định.
- **Trường hợp kỳ vọng của thuật toán ngẫu nhiên**: lấy trung bình theo các lựa chọn ngẫu nhiên của thuật toán, có thể giữ cố định đầu vào hoặc lấy trung bình thêm trên phân phối đầu vào.

Các cụm từ này không thay thế cho ký pháp \(O\), \(\Omega\) hay \(\Theta\). Chẳng hạn, “thời gian xấu nhất là \(O(n^2)\)” nói về một hàm chi phí xấu nhất và một cận trên của hàm đó. “Thời gian tốt nhất là \(\Theta(n)\)” nói về một hàm chi phí tốt nhất có tốc độ tăng tuyến tính. Cần ghi rõ cả hàm và trường hợp để tránh kết luận mơ hồ.

## 2. Cận trên: \(O(g(n))\)

Ký pháp Big-O biểu diễn một **cận trên tiệm cận**. Với các hàm không âm kể từ một kích thước đủ lớn, ta nói

\[
f(n)\in O(g(n))
\]

nếu tồn tại các hằng số \(c>0\) và \(n_0\) sao cho

\[
0\le f(n)\le c\,g(n)\qquad\text{với mọi }n\ge n_0.
\]

Nói bằng lời: từ một kích thước đầu vào nào đó trở đi, \(f(n)\) không vượt quá một bội hằng số của \(g(n)\). Hằng số \(c\) và ngưỡng \(n_0\) không cần được nêu trong cách viết Big-O thông thường, nhưng chúng phải tồn tại.

Ví dụ, nếu một thuật toán thực hiện khoảng \(3n+7\) phép toán thì chi phí của nó là \(O(n)\). Với mọi \(n\ge1\), ta có \(3n+7\le10n\), nên có thể chọn \(c=10\) và \(n_0=1\). Big-O bỏ qua hệ số và các số hạng bậc thấp vì chúng không làm thay đổi tốc độ tăng khi \(n\) đủ lớn.

Một điểm quan trọng: cận trên không nhất thiết phải chặt. Nếu \(f(n)=3n+7\), cả hai phát biểu sau đều đúng:

\[
f(n)\in O(n),\qquad f(n)\in O(n^2).
\]

Phát biểu \(O(n)\) hữu ích hơn vì nó mô tả sát hơn tốc độ tăng của hàm. Phát biểu \(O(n^2)\) vẫn đúng về mặt toán học, nhưng quá lỏng để so sánh chính xác với một thuật toán tuyến tính khác.

### Ví dụ: vòng lặp tuyến tính

    count = 0
    for i = 0 .. n - 1:
        count = count + 1

Thân vòng lặp chạy đúng \(n\) lần. Nếu mỗi lượt có chi phí hằng số, ta có thể viết

\[
T(n)=an+b
\]

với các hằng số thích hợp \(a>0\), \(b\ge0\). Vì vậy \(T(n)\in O(n)\). Nếu vòng lặp luôn chạy đủ \(n\) lượt và mỗi lượt thực hiện công việc có chi phí hằng số dương, ta còn có thể chứng minh cận dưới tuyến tính; khi kết hợp hai phía, kết quả là \(\Theta(n)\).

## 3. Cận dưới: \(\Omega(g(n))\)

Ký pháp Big-Omega biểu diễn một **cận dưới tiệm cận**. Ta nói

\[
f(n)\in\Omega(g(n))
\]

nếu tồn tại các hằng số \(c>0\) và \(n_0\) sao cho

\[
0\le c\,g(n)\le f(n)\qquad\text{với mọi }n\ge n_0.
\]

Nói cách khác, từ một kích thước đủ lớn trở đi, \(f(n)\) ít nhất bằng một bội hằng số của \(g(n)\). Ví dụ, \(3n+7\in\Omega(n)\), vì \(3n+7\ge3n\) với mọi \(n\ge1\).

Cần phân biệt **cận dưới của một thuật toán** với **cận dưới của một bài toán**. Cận dưới của một hàm chi phí cho biết chính hàm đó tăng ít nhất nhanh đến đâu. Cận dưới của bài toán mạnh hơn: nó chứng minh mọi thuật toán thuộc một mô hình tính toán đã xác định đều phải tốn ít nhất một mức chi phí nào đó trong trường hợp đang xét. Chẳng hạn, trong mô hình sắp xếp bằng so sánh, cận dưới \(\Omega(n\log n)\) cho biết không thuật toán sắp xếp dựa hoàn toàn vào so sánh nào có thể đạt thời gian xấu nhất tốt hơn bậc đó trên mọi đầu vào. Kết luận này phụ thuộc vào mô hình; nó không áp dụng nguyên xi cho mọi cách sắp xếp, chẳng hạn các thuật toán khai thác miền giá trị khóa bị giới hạn.

Big-Omega cũng không đồng nghĩa với “trường hợp tốt nhất”. Một hàm thời gian xấu nhất vẫn có thể có cận dưới \(\Omega(n\log n)\). Ngược lại, ta có thể dùng Big-Omega để mô tả cận dưới của hàm thời gian tốt nhất nếu đã định nghĩa hàm đó. Ký hiệu chỉ nói về quan hệ giữa các hàm; ý nghĩa tốt nhất, xấu nhất hay trung bình đến từ hàm chi phí được chọn.

### Ví dụ: tìm kiếm tuần tự

    for i = 0 .. n - 1:
        if A[i] == target:
            return i
    return NOT_FOUND

- Nếu phần tử cần tìm ở vị trí đầu tiên, thuật toán chỉ kiểm tra một phần tử: chi phí tốt nhất là \(\Theta(1)\).
- Nếu phần tử ở cuối hoặc không tồn tại, thuật toán kiểm tra gần như toàn bộ mảng: chi phí xấu nhất là \(\Theta(n)\).
- Nếu vị trí xuất hiện được phân bố đều và chắc chắn có phần tử cần tìm, số lần kiểm tra trung bình là \((n+1)/2\), cũng có bậc \(\Theta(n)\).

Do đó, chỉ nói “tìm kiếm tuần tự là \(O(n)\)” thường ngầm nói đến cận trên của trường hợp xấu nhất hoặc một mô hình chi phí cụ thể. Khi cần phân tích kỹ, hãy nêu rõ trường hợp.

## 4. Cận chặt: \(\Theta(g(n))\)

Ký pháp Big-Theta biểu diễn một **cận chặt tiệm cận**. Ta nói

\[
f(n)\in\Theta(g(n))
\]

nếu tồn tại các hằng số \(c_1,c_2>0\) và \(n_0\) sao cho

\[
0\le c_1g(n)\le f(n)\le c_2g(n)
\qquad\text{với mọi }n\ge n_0.
\]

Điều đó tương đương với việc \(f(n)\) vừa thuộc \(O(g(n))\), vừa thuộc \(\Omega(g(n))\). Hàm chi phí được chặn cả phía trên lẫn phía dưới bởi các bội hằng số của cùng một hàm \(g(n)\), nên hai hàm có cùng tốc độ tăng tiệm cận.

Ví dụ:

\[
5n^2+2n+9\in\Theta(n^2),
\qquad 4n\log_2 n+3n\in\Theta(n\log n).
\]

Với vòng lặp lồng nhau sau, số lượt thực hiện thân trong cùng một mô hình chi phí là

    for i = 1 .. n:
        for j = 1 .. n:
            do_constant_work()

Hai vòng lặp có tổng cộng \(n\times n=n^2\) lượt. Vì mỗi lượt làm công việc hằng số, tổng chi phí là \(\Theta(n^2)\). Nếu vòng lặp trong chỉ chạy từ \(1\) đến \(i\), tổng số lượt là

\[
1+2+\cdots+n=\frac{n(n+1)}2\in\Theta(n^2).
\]

Không nên kết luận rằng cứ có hai vòng lặp lồng nhau thì độ phức tạp luôn là \(O(n^2)\). Giới hạn của vòng lặp trong có thể phụ thuộc vào biến khác; vòng lặp có thể giảm một nửa miền tìm kiếm ở mỗi lượt; hoặc một vòng lặp có thể chạy theo kích thước khác \(m\). Hãy đếm số lượt thực tế rồi mới rút gọn biểu thức.

## 5. “Tiệm cận” nói về điều gì?

Trong phân tích thuật toán, “tiệm cận” nói đến hành vi của hàm chi phí khi kích thước đầu vào tiến tới vô hạn. Ta quan tâm xu hướng tăng dài hạn thay vì thời gian của một kích thước đơn lẻ. Các lớp thường gặp gồm:

| Lớp | Ví dụ tăng trưởng | Trực giác |
|---|---|---|
| Hằng số | \(\Theta(1)\) | Chi phí không tăng theo \(n\) trong mô hình đã chọn |
| Logarit | \(\Theta(\log n)\) | Mỗi bước thu nhỏ đáng kể không gian tìm kiếm |
| Tuyến tính | \(\Theta(n)\) | Mỗi phần tử được xử lý số lần hằng số |
| Tuyến tính nhân logarit | \(\Theta(n\log n)\) | Thường gặp khi chia để trị và xử lý toàn bộ dữ liệu ở mỗi mức |
| Bậc hai | \(\Theta(n^2)\) | Thường gặp khi xét mọi cặp phần tử |
| Lũy thừa cao hơn | \(\Theta(n^k)\), \(k>2\) | Chi phí tăng nhanh theo một lũy thừa của kích thước |
| Hàm mũ | \(\Theta(2^n)\) | Mỗi phần tử mới có thể làm số trường hợp tăng theo cấp số nhân |
| Giai thừa | \(\Theta(n!)\) | Liệt kê mọi hoán vị của \(n\) phần tử |

Với cơ số logarit cố định lớn hơn 1, các hàm logarit chỉ khác nhau bởi một hệ số hằng số. Vì vậy \(\log_2 n\), \(\log_{10}n\) và \(\ln n\) cùng thuộc lớp \(\Theta(\log n)\). Tương tự, trong Big-O, Big-Omega và Big-Theta, ta thường bỏ qua hệ số hằng số và các số hạng bậc thấp.

Ký pháp tiệm cận rất hữu ích để đánh giá khả năng mở rộng, nhưng không phải đồng hồ bấm giờ. Với đầu vào nhỏ, một thuật toán \(O(n^2)\) có thể chạy nhanh hơn thuật toán \(O(n\log n)\) vì hằng số triển khai, chi phí cấp phát, khả năng tận dụng bộ nhớ đệm hoặc cấu trúc dữ liệu. Khi đầu vào đủ lớn, tốc độ tăng thường trở thành yếu tố chi phối. Đo thực nghiệm vẫn cần thiết để kiểm tra hiệu năng trong môi trường triển khai thực tế.

## 6. Kỳ vọng: trung bình theo xác suất

Kỳ vọng là giá trị trung bình có trọng số theo một phân phối xác suất. Nếu biến ngẫu nhiên rời rạc \(X\) nhận các giá trị \(x_i\) với xác suất \(p_i\), thì

\[
\mathbb{E}[X]=\sum_i p_i x_i.
\]

Trong phân tích thuật toán, \(X\) có thể là số phép so sánh, số lần thử, thời gian chạy theo mô hình chi phí hoặc lượng bộ nhớ sử dụng. Để kết luận có ý nghĩa, cần nói rõ nguồn ngẫu nhiên đến từ đâu: dữ liệu đầu vào được lấy theo phân phối nào, thuật toán tự chọn ngẫu nhiên, hay cả hai.

### Ví dụ đơn giản: số lần tung đồng xu

Giả sử tung một đồng xu công bằng cho đến khi xuất hiện mặt ngửa đầu tiên. Gọi \(X\) là số lần tung. Xác suất lần đầu xuất hiện mặt ngửa ở lượt \(k\) là \((1/2)^k\), nên

\[
\mathbb{E}[X]=\sum_{k=1}^{\infty}k\left(\frac12\right)^k=2.
\]

Kết quả kỳ vọng bằng 2 không có nghĩa mọi lần thử đều dừng sau hai lượt. Một lần thử cụ thể có thể dừng ngay lượt đầu hoặc kéo dài hơn nhiều. Kỳ vọng mô tả mức trung bình trên nhiều lần thử theo giả định xác suất đã nêu.

### Ví dụ trong thuật toán: QuickSort ngẫu nhiên

QuickSort chọn một phần tử làm chốt, phân hoạch các phần tử nhỏ hơn và lớn hơn chốt, rồi sắp xếp đệ quy hai phần. Nếu chọn chốt ngẫu nhiên, thứ tự đầu vào cố định vẫn có thể dẫn đến nhiều cây phân hoạch khác nhau. Trong mô hình chuẩn, số phép so sánh kỳ vọng của QuickSort ngẫu nhiên là \(\Theta(n\log n)\), trong khi trường hợp xấu nhất vẫn có thể là \(\Theta(n^2)\) nếu các lần chọn chốt liên tục tạo phân hoạch rất lệch.

Hai kết luận này không mâu thuẫn: một kết luận nói về trung bình theo lựa chọn ngẫu nhiên của thuật toán; kết luận kia nói về một diễn biến bất lợi có thể xảy ra. Kỳ vọng tốt không tự động bảo đảm mọi lần chạy đều nhanh. Khi hệ thống có yêu cầu thời gian đáp ứng nghiêm ngặt, cần xem thêm xác suất đuôi, giới hạn trường hợp xấu nhất và chính sách xử lý khi thời gian chạy vượt ngưỡng.

## 7. Khấu hao: trung bình trên một chuỗi thao tác

Phân tích khấu hao (amortized analysis) nghiên cứu tổng chi phí của một chuỗi thao tác. Một thao tác riêng lẻ có thể rất tốn kém, nhưng nếu thao tác đó hiếm khi xảy ra thì chi phí trung bình trên cả chuỗi vẫn có thể thấp. Kết quả khấu hao là một bảo đảm tất định cho mọi chuỗi thao tác hợp lệ theo mô hình phân tích; nó không cần giả định xác suất.

### Ví dụ: thêm phần tử vào mảng động

Mảng động giữ một vùng nhớ liên tục với hai đại lượng:

- **size**: số phần tử hiện có.
- **capacity**: số phần tử tối đa có thể chứa trước khi phải cấp phát vùng nhớ lớn hơn.

Khi còn chỗ, thao tác thêm phần tử ghi giá trị mới vào ô kế tiếp, có chi phí hằng số. Khi mảng đầy, thao tác phải cấp phát vùng nhớ mới, sao chép các phần tử cũ rồi thêm phần tử mới. Một lần tăng kích thước có thể tốn \(\Theta(n)\), nhưng nếu dung lượng được nhân đôi mỗi lần đầy thì việc sao chép không xảy ra ở mọi lần thêm.

Giả sử mảng bắt đầu có dung lượng 1 và tăng gấp đôi khi đầy. Sau \(m\) lần thêm, tổng số lần sao chép bị chặn bởi

\[
1+2+4+\cdots+2^k < 2m,
\]

với \(2^k\) là dung lượng lớn nhất đã được sao chép và nhỏ hơn \(m\) theo chuỗi tăng trưởng tương ứng. Ngoài chi phí sao chép, mỗi lần thêm còn ghi một phần tử, tổng cộng \(m\) lần ghi. Vì vậy tổng chi phí của \(m\) lần thêm là \(O(m)\). Chi phí khấu hao trên mỗi lần thêm là

\[
\frac{O(m)}{m}=O(1).
\]

Một lần thêm đúng lúc mảng đầy vẫn có thể tốn \(\Theta(n)\). Kết luận \(O(1)\) khấu hao có nghĩa là tổng chi phí của bất kỳ chuỗi \(m\) lần thêm nào trong mô hình này tăng tuyến tính theo \(m\), không có nghĩa mỗi thao tác đều mất thời gian hằng số.

### Ba cách chứng minh chi phí khấu hao

1. **Phương pháp tổng hợp (aggregate)**: tính trực tiếp tổng chi phí của \(m\) thao tác rồi chia cho \(m\). Với mảng động, tổng số lần sao chép là tuyến tính theo số lần thêm.
2. **Phương pháp ghi công (accounting)**: thu một khoản “tín dụng” lớn hơn chi phí thực ở các thao tác rẻ, giữ phần dư để trả cho thao tác đắt trong tương lai. Tín dụng không được phép âm.
3. **Phương pháp thế năng (potential)**: gán một hàm thế năng \(\Phi(D)\) cho trạng thái cấu trúc dữ liệu \(D\). Chi phí khấu hao của thao tác thứ \(i\) được định nghĩa là

   \[
   \widehat c_i=c_i+\Phi(D_i)-\Phi(D_{i-1}),
   \]

   trong đó \(c_i\) là chi phí thực. Nếu thế năng ban đầu bằng 0 và luôn không âm, tổng chi phí khấu hao từ thao tác 1 đến \(m\) không nhỏ hơn tổng chi phí thực; do đó một cận trên cho tổng chi phí khấu hao cũng cho ta cận trên tương ứng cho tổng chi phí thực.

Phân tích khấu hao đặc biệt hữu ích cho cấu trúc dữ liệu có chi phí biến động theo trạng thái, chẳng hạn mảng động, ngăn xếp có thao tác lấy nhiều phần tử liên tiếp, hàng đợi ưu tiên hoặc cấu trúc hợp nhất tập hợp rời nhau. Khi áp dụng, phải xác định rõ chuỗi thao tác được phép và trạng thái ban đầu.

## 8. Kỳ vọng và khấu hao khác nhau ở đâu?

Hai khái niệm đều có thể tạo ra một con số trung bình, nhưng trung bình theo hai cơ sở khác nhau.

| Tiêu chí | Chi phí kỳ vọng | Chi phí khấu hao |
|---|---|---|
| Cơ sở lấy trung bình | Phân phối xác suất của đầu vào hoặc lựa chọn ngẫu nhiên | Chuỗi thao tác hợp lệ và trạng thái cấu trúc dữ liệu |
| Có cần ngẫu nhiên không? | Có, cần một biến ngẫu nhiên và phân phối xác suất | Không; phân tích có thể hoàn toàn tất định |
| Bảo đảm nói về | Giá trị trung bình theo mô hình xác suất | Tổng chi phí trên chuỗi thao tác, thường được chặn bởi số thao tác nhân một cận khấu hao |
| Một thao tác đắt có thể xuất hiện không? | Có; kỳ vọng không giới hạn riêng từng lần chạy | Có; thao tác đắt được bù bởi các thao tác rẻ trong chuỗi |
| Ví dụ | Số phép so sánh kỳ vọng của QuickSort ngẫu nhiên | Chi phí khấu hao \(O(1)\) cho thao tác thêm vào mảng động tăng gấp đôi dung lượng |

Có thể kết hợp cả hai phương pháp. Một cấu trúc dữ liệu ngẫu nhiên có thể cần phân tích kỳ vọng trên các lựa chọn ngẫu nhiên và khấu hao trên chuỗi thao tác. Khi đó phải chỉ rõ đang lấy kỳ vọng của chi phí khấu hao, hay đang chứng minh một cận khấu hao cho từng kết quả ngẫu nhiên; hai phát biểu có lượng từ và mức bảo đảm khác nhau.

## 9. Đọc các ký hiệu qua những ví dụ quen thuộc

| Bài toán hoặc thao tác | Kết luận điển hình | Điều kiện cần nhớ |
|---|---|---|
| Truy cập phần tử mảng theo chỉ số | \(\Theta(1)\) | Mô hình giả định truy cập chỉ số có chi phí hằng số |
| Tìm kiếm tuần tự, trường hợp xấu nhất | \(\Theta(n)\) | Có thể phải kiểm tra toàn bộ phần tử |
| Tìm kiếm nhị phân, trường hợp xấu nhất | \(\Theta(\log n)\) | Dữ liệu đã được sắp xếp và truy cập giữa có chi phí phù hợp |
| MergeSort, trường hợp xấu nhất | \(\Theta(n\log n)\) | Chia bài toán thành hai nửa và trộn tuyến tính ở mỗi mức |
| Sắp xếp bằng so sánh, cận dưới trong trường hợp xấu nhất | \(\Omega(n\log n)\) | Áp dụng cho mô hình so sánh khóa tổng quát |
| Thêm phần tử vào mảng động | \(O(1)\) khấu hao | Dung lượng tăng theo cấp số nhân; một lần mở rộng vẫn có thể tốn tuyến tính |

Với tìm kiếm nhị phân, mỗi lần so sánh loại bỏ khoảng một nửa miền còn có thể chứa đáp án. Sau \(k\) bước, kích thước miền còn lại xấp xỉ \(n/2^k\). Để miền này còn không quá một phần tử, cần \(2^k\ge n\), tương đương \(k\ge\log_2 n\). Vì thế số bước là \(\Theta(\log n)\) trong trường hợp xấu nhất. Nếu phần tử cần tìm nằm ngay giữa ở lần kiểm tra đầu tiên, trường hợp tốt nhất là \(\Theta(1)\).

Các dòng trong bảng mô tả những hàm chi phí hoặc bảo đảm khác nhau. Ví dụ, \(\Omega(n\log n)\) của sắp xếp bằng so sánh là cận dưới cho cả lớp thuật toán trong một mô hình; còn \(\Theta(n\log n)\) của MergeSort mô tả tốc độ tăng của một thuật toán cụ thể. Khi một thuật toán đạt cả cận dưới của bài toán và cận trên tương ứng, ta có bằng chứng rằng nó tối ưu tiệm cận trong mô hình đó.

## 10. Các lỗi diễn giải thường gặp

**Cho rằng \(O\) luôn là độ phức tạp chính xác.** \(O\) chỉ nêu cận trên. Nếu biết cả cận trên và cận dưới cùng bậc, dùng \(\Theta\) để diễn đạt cận chặt.

**Cho rằng Big-Omega luôn là trường hợp tốt nhất.** Big-Omega là ký hiệu cận dưới của một hàm. Trường hợp tốt nhất và xấu nhất là cách chọn hàm chi phí trước khi áp dụng ký hiệu.

**Nói một thuật toán là \(O(n^2)\) mà không nêu trường hợp.** Hãy cho biết đó là thời gian xấu nhất, trung bình, kỳ vọng hay một hàm chi phí khác; đồng thời nêu mô hình đầu vào khi cần.

**Nhầm kỳ vọng với bảo đảm cho từng lần chạy.** Kỳ vọng là trung bình theo phân phối. Một lần chạy có thể chậm hơn nhiều so với giá trị kỳ vọng.

**Nhầm khấu hao với trung bình thực nghiệm.** Khấu hao là chứng minh toán học về tổng chi phí của chuỗi thao tác. Đo nhiều lần rồi lấy trung bình là một phép đo thống kê và phụ thuộc dữ liệu, môi trường đo.

**Bỏ qua mô hình tính toán.** \(O(1)\) cho một phép nhân số nguyên có thể không còn đúng nếu số nguyên có độ dài bit tăng theo \(n\). Tương tự, một thuật toán đọc dữ liệu từ đĩa cần tính chi phí I/O nếu dữ liệu không nằm trong bộ nhớ chính.

**Dùng kết quả tiệm cận để dự đoán thời gian cụ thể.** Ký pháp tiệm cận cho biết xu hướng tăng. Để dự đoán thời gian trên một máy cụ thể, cần đo thực nghiệm hoặc xây dựng mô hình chi phí chi tiết hơn.

## 11. Quy trình chọn đúng thuật ngữ

Khi đọc hoặc viết một kết luận về độ phức tạp, hãy đi theo thứ tự sau:

1. **Chọn kích thước đầu vào.** \(n\) là số phần tử, số bit, số đỉnh/cạnh hay một đại lượng khác?
2. **Chọn đại lượng chi phí.** Đang đếm phép toán, bộ nhớ phụ, I/O hay thời gian thực thi?
3. **Xác định trường hợp.** Tốt nhất, xấu nhất, trung bình theo đầu vào hay kỳ vọng theo lựa chọn ngẫu nhiên?
4. **Lập hàm chi phí.** Đếm vòng lặp, thiết lập hệ thức truy hồi hoặc mô tả chuỗi thao tác.
5. **Chọn loại cận.** Dùng \(O\) cho cận trên, \(\Omega\) cho cận dưới, \(\Theta\) khi có cả hai cận cùng bậc.
6. **Kiểm tra giả định.** Mô hình có bỏ qua chi phí truy cập bộ nhớ, I/O, phép toán trên số lớn hoặc phân phối xác suất nào không?
7. **Diễn giải phạm vi kết luận.** Nêu rõ kết quả áp dụng cho thuật toán cụ thể hay cho mọi thuật toán giải cùng bài toán trong một mô hình.

Nếu chi phí của từng thao tác thay đổi theo trạng thái và một vài thao tác đắt được bù bởi nhiều thao tác rẻ, hãy cân nhắc phân tích khấu hao. Nếu thuật toán có lựa chọn ngẫu nhiên hoặc dữ liệu được mô hình hóa bằng phân phối xác suất, hãy xác định biến ngẫu nhiên và tính kỳ vọng. Hai kỹ thuật này bổ sung cho phân tích tiệm cận, chứ không thay thế việc xác định đầu vào và mô hình chi phí.

## 12. Tự kiểm tra cách hiểu

**Tình huống 1.** Một thuật toán có hàm chi phí \(f(n)=7n+20\). Có thể phát biểu \(f(n)\in O(n^2)\) không? Có, vì \(n^2\) cuối cùng lớn hơn mọi bội tuyến tính cố định. Tuy nhiên, \(\Theta(n)\) là mô tả chặt hơn và hữu ích hơn.

**Tình huống 2.** Một thao tác có thể tốn \(n\) bước, nhưng tổng chi phí của \(n\) thao tác liên tiếp luôn không quá \(5n+10\). Có thể kết luận chi phí khấu hao là \(O(1)\) trên mỗi thao tác không? Có. Cận tổng tuyến tính chia cho số thao tác cho cận khấu hao hằng số; điều đó không làm cho thao tác đắt riêng lẻ trở thành \(O(1)\).

**Tình huống 3.** Một thuật toán ngẫu nhiên có thời gian chạy kỳ vọng \(O(n\log n)\). Điều đó có chứng minh mọi lần chạy đều không quá \(O(n\log n)\) không? Không. Cần phân tích thêm trường hợp xấu nhất hoặc xác suất xảy ra các lần chạy rất chậm.

**Tình huống 4.** Một bài toán có cận dưới \(\Omega(n\log n)\) trong mô hình so sánh và một thuật toán giải nó có cận trên \(O(n\log n)\). Kết luận gì có thể rút ra? Thuật toán đạt độ phức tạp tối ưu tiệm cận trong mô hình đó, vì cận trên của thuật toán khớp với cận dưới của bài toán.

## Kết luận

Cận trên, cận dưới và cận chặt là các cách mô tả quan hệ tăng trưởng giữa hàm chi phí và một hàm tham chiếu. Kỳ vọng đưa xác suất vào phân tích để mô tả chi phí trung bình theo một phân phối đã nêu. Khấu hao nhìn vào cả chuỗi thao tác để chứng minh chi phí trung bình trên mỗi thao tác, kể cả khi có những bước riêng lẻ rất đắt. Dùng đúng thuật ngữ đòi hỏi phải xác định kích thước đầu vào, đại lượng chi phí, trường hợp đang xét và mô hình tính toán trước khi đưa ra ký hiệu.