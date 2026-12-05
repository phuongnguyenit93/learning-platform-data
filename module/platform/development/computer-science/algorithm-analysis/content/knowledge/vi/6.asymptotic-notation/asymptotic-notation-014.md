# Vì sao Big Ω không đồng nghĩa với trường hợp tốt nhất

Trong mô-đun COMPUTER_SCIENCE_ALGORITHM_ANALYSIS, ta học cách phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất. Ta cũng xem xét cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào.

Bài học này thuộc chương **Ký hiệu tiệm cận**. Một nhầm lẫn phổ biến là cho rằng Big O luôn nói về trường hợp xấu nhất, Big Ω luôn nói về trường hợp tốt nhất và Big Θ luôn nói về trường hợp trung bình. Cách gán đó không chính xác. O, Ω và Θ mô tả quan hệ tăng trưởng giữa các hàm. Trường hợp tốt nhất, xấu nhất và trung bình mô tả cách ta tổng hợp chi phí trên các đầu vào có cùng kích thước.

Đây là hai lựa chọn độc lập. Ta có thể phân tích cận trên của trường hợp tốt nhất, cận dưới của trường hợp xấu nhất, hoặc cận chặt của trường hợp trung bình. Muốn đọc một kết luận đúng, cần xác định cả **hàm chi phí đang xét** lẫn **quan hệ tiệm cận được dùng**.

## 1. Big Ω là một quan hệ giữa hai hàm

Cho hai hàm không âm \(f(n)\) và \(g(n)\), với \(g(n)>0\) khi n đủ lớn. Ta nói:

\[
f(n)\in\Omega(g(n))
\]

nếu tồn tại hằng số \(c>0\) và số nguyên \(n_0\) sao cho:

\[
f(n)\geq c\,g(n),\quad \forall n\geq n_0
\]

Nói bằng lời, từ một kích thước đủ lớn trở đi, f không nhỏ hơn một bội dương cố định của g. Vì vậy, Ω biểu thị **cận dưới tiệm cận**.

Ba ký hiệu thường dùng có ý nghĩa:

| Ký hiệu | Điều kiện từ một kích thước đủ lớn | Cách đọc |
|---|---|---|
| \(f(n)\in O(g(n))\) | \(f(n)\leq c g(n)\) với một \(c>0\) | Cận trên tiệm cận |
| \(f(n)\in\Omega(g(n))\) | \(f(n)\geq c g(n)\) với một \(c>0\) | Cận dưới tiệm cận |
| \(f(n)\in\Theta(g(n))\) | \(c_1g(n)\leq f(n)\leq c_2g(n)\) với \(c_1,c_2>0\) | Cận chặt tiệm cận |

Các hằng số và ngưỡng n₀ có thể khác nhau giữa các quan hệ. Ký hiệu tiệm cận không yêu cầu hai hàm bằng nhau, cũng không mô tả chính xác số phép toán ở từng kích thước nhỏ.

Ví dụ, nếu:

\[
f(n)=3n^2+5n+7
\]

thì:

\[
f(n)\in O(n^2),\quad
f(n)\in\Omega(n^2),\quad
f(n)\in\Theta(n^2)
\]

Vì vậy, Ω không phải tên gọi của một loại đầu vào hay một cách chọn trường hợp. Nó là một mệnh đề toán học về tốc độ tăng của hàm f so với hàm g.

### 1.1. Cận dưới không nhất thiết là cận chặt

Nếu \(f(n)=n^2\), ta có cả:

\[
f(n)\in\Omega(n^2)
\]

và:

\[
f(n)\in\Omega(n)
\]

Cả hai đều đúng. Nhưng \(\Omega(n)\) là cận dưới yếu hơn vì nó không thể hiện đầy đủ tốc độ tăng của f.

Tương tự, một hàm thuộc \(O(n^3)\) không có nghĩa nó thực sự tăng theo bậc ba. Nếu hàm là \(n^2\), phát biểu \(O(n^3)\) vẫn đúng nhưng lỏng. Muốn mô tả đúng bậc tăng trưởng, thường tìm một cận chặt \(\Theta(g(n))\).

Khi đọc một phát biểu Ω, hãy hỏi: đây có phải cận dưới mạnh nhất đang được chứng minh không, hay chỉ là một cận dưới đúng nhưng yếu?

## 2. Trường hợp tốt nhất và xấu nhất là cách chọn đầu vào

Giả sử thuật toán A xử lý các đầu vào hợp lệ có kích thước n. Gọi \(I_n\) là tập các đầu vào thuộc kích thước đó, và \(C_A(x)\) là chi phí thực tế khi chạy A trên đầu vào x.

Ta định nghĩa hàm chi phí xấu nhất:

\[
T_A^{\mathrm{worst}}(n)
=\max_{x\in I_n}C_A(x)
\]

Đây là chi phí lớn nhất trong các đầu vào kích thước n.

Hàm chi phí tốt nhất là:

\[
T_A^{\mathrm{best}}(n)
=\min_{x\in I_n}C_A(x)
\]

Đây là chi phí nhỏ nhất trong các đầu vào kích thước n.

Nếu có phân phối xác suất D trên đầu vào, chi phí trung bình hoặc kỳ vọng được mô tả bởi:

\[
T_A^{\mathrm{avg}}(n)
=\mathbb{E}_{x\sim D_n}[C_A(x)]
\]

Kết quả trung bình chỉ có ý nghĩa khi phân phối \(D_n\) được xác định. Một phân phối đều trên mọi đầu vào, phân phối theo dữ liệu thực tế và phân phối do thuật toán ngẫu nhiên tạo ra có thể dẫn đến những hàm kỳ vọng khác nhau.

Ba hàm trên trả lời ba câu hỏi khác nhau:

- Tốt nhất: có đầu vào nào kích thước n giúp thuật toán chạy ít tốn kém nhất?
- Xấu nhất: đầu vào nào kích thước n làm thuật toán tốn kém nhất?
- Trung bình: theo phân phối đã chọn, chi phí kỳ vọng là bao nhiêu?

Sau khi xác định một trong các hàm này, ta mới dùng O, Ω hoặc Θ để mô tả tốc độ tăng của nó.

## 3. Kết hợp hai trục: trường hợp đầu vào và ký hiệu tiệm cận

Ta có thể kết hợp các loại hàm chi phí với các ký hiệu tiệm cận:

| Hàm chi phí | Cận trên | Cận dưới | Cận chặt |
|---|---|---|---|
| Tốt nhất \(T^{\mathrm{best}}(n)\) | \(O(g(n))\) | \(\Omega(g(n))\) | \(\Theta(g(n))\) |
| Xấu nhất \(T^{\mathrm{worst}}(n)\) | \(O(g(n))\) | \(\Omega(g(n))\) | \(\Theta(g(n))\) |
| Trung bình \(T^{\mathrm{avg}}(n)\) | \(O(g(n))\) | \(\Omega(g(n))\) | \(\Theta(g(n))\) |

Ví dụ, các phát biểu sau đều có ý nghĩa:

- Trường hợp xấu nhất có cận trên \(O(n^2)\).
- Trường hợp xấu nhất có cận dưới \(\Omega(n\log n)\).
- Trường hợp tốt nhất có cận chặt \(\Theta(n)\).
- Trường hợp trung bình có cận chặt \(\Theta(n\log n)\), với một phân phối đầu vào cụ thể.

Không có ký hiệu nào tự quyết định ta đang xét loại trường hợp nào. Phần mô tả hàm chi phí mới quyết định điều đó.

### 3.1. Cách hiểu chính xác một phát biểu

Xét câu:

> Thời gian xấu nhất của thuật toán thuộc \(\Omega(n)\).

Câu này có nghĩa là tồn tại c và n₀ sao cho với mọi n đủ lớn, chi phí xấu nhất ở kích thước n ít nhất là \(cn\). Vì chi phí xấu nhất là giá trị lớn nhất, phát biểu này đảm bảo rằng ở mỗi kích thước đủ lớn có ít nhất một đầu vào khiến thuật toán tốn ít nhất bấy nhiêu.

Nó không nói mọi đầu vào kích thước n đều cần ít nhất \(cn\) thao tác. Cũng không nói đầu vào tốt nhất cần tuyến tính thời gian.

Ngược lại, nếu nói:

> Thời gian tốt nhất thuộc \(\Omega(n)\).

Vì thời gian tốt nhất là giá trị nhỏ nhất trên mọi đầu vào kích thước n, phát biểu này mạnh hơn: từ một kích thước đủ lớn, ngay cả đầu vào thuận lợi nhất cũng cần ít nhất \(cn\) thao tác. Khi đó mọi đầu vào cùng kích thước cũng có chi phí ít nhất như vậy.

## 4. Ví dụ: tìm kiếm tuyến tính

Xét thuật toán tìm giá trị x trong mảng A có n phần tử:

~~~text
LINEAR-SEARCH(A, n, x):
    for i = 0 to n - 1:
        if A[i] == x:
            return i
    return NOT_FOUND
~~~

Giả sử mỗi phép so sánh giữa A[i] và x có chi phí hằng số.

**Trường hợp tốt nhất:** x nằm ở vị trí đầu tiên. Thuật toán chỉ thực hiện một phép so sánh, nên:

\[
T^{\mathrm{best}}(n)=\Theta(1)
\]

**Trường hợp xấu nhất:** x nằm ở vị trí cuối cùng hoặc không tồn tại. Thuật toán phải kiểm tra n phần tử, nên:

\[
T^{\mathrm{worst}}(n)=\Theta(n)
\]

Từ đây, ta có thể nói:

\[
T^{\mathrm{worst}}(n)\in\Omega(n)
\]

và:

\[
T^{\mathrm{best}}(n)\in\Omega(1)
\]

Nhưng ta cũng có:

\[
T^{\mathrm{worst}}(n)\in\Omega(1)
\]

Phát biểu cuối cùng đúng về mặt toán học nhưng quá yếu để mô tả hành vi xấu nhất. Nó không biến trường hợp xấu nhất thành trường hợp tốt nhất.

Ví dụ này cho thấy hai ý độc lập:

- Trường hợp tốt nhất hay xấu nhất được xác định bằng vị trí hoặc đặc điểm đầu vào.
- Ω cho biết một hàm chi phí đã chọn bị chặn dưới bởi tốc độ tăng nào.

Nếu viết “tìm kiếm tuyến tính có Ω(n)”, cần nói rõ đang nói về hàm chi phí nào. Trong ngữ cảnh phân tích thông thường, người viết thường muốn nói cận dưới cho trường hợp xấu nhất, nhưng cần ghi rõ thay vì để người đọc tự đoán.

## 5. Một cận dưới của trường hợp xấu nhất không mô tả trường hợp tốt nhất

Với tìm kiếm tuyến tính, ta đã thấy:

\[
T^{\mathrm{worst}}(n)=\Theta(n)
\]

Trong khi:

\[
T^{\mathrm{best}}(n)=\Theta(1)
\]

Do đó, phát biểu \(T^{\mathrm{worst}}(n)\in\Omega(n)\) hoàn toàn tương thích với việc có những đầu vào mà thuật toán chỉ cần một phép so sánh.

Đây là điểm quan trọng khi đọc sách hoặc tài liệu: cụm từ “lower bound” thường được dùng để nói về cận dưới của một hàm chi phí, và nhiều bài toán tập trung vào hàm chi phí xấu nhất. Điều đó không có nghĩa Ω là ký hiệu của best case.

### 5.1. Ví dụ sắp xếp bằng insertion sort

Insertion sort chèn từng phần tử vào đúng vị trí trong phần đã sắp xếp:

~~~text
INSERTION-SORT(A, n):
    for i = 1 to n - 1:
        key = A[i]
        j = i - 1

        while j >= 0 and A[j] > key:
            A[j + 1] = A[j]
            j = j - 1

        A[j + 1] = key
~~~

Nếu mảng đã được sắp xếp tăng dần, điều kiện của vòng lặp trong thất bại ngay ở mỗi lượt. Với cách cài đặt trên, số lần kiểm tra và công việc là tuyến tính theo n:

\[
T^{\mathrm{best}}(n)=\Theta(n)
\]

Nếu mảng được sắp xếp theo thứ tự ngược, mỗi phần tử mới có thể phải dịch chuyển qua phần lớn các phần tử trước nó. Tổng số lần dịch chuyển tỷ lệ với:

\[
1+2+\cdots+(n-1)=\frac{n(n-1)}2
\]

Vì thế:

\[
T^{\mathrm{worst}}(n)=\Theta(n^2)
\]

Cả hai hàm đều có thể được mô tả bằng Ω:

\[
T^{\mathrm{best}}(n)\in\Omega(n)
\]

\[
T^{\mathrm{worst}}(n)\in\Omega(n^2)
\]

Ở đây, cận dưới Ω(n) của trường hợp tốt nhất và Ω(n²) của trường hợp xấu nhất không mâu thuẫn. Chúng áp dụng cho hai hàm khác nhau.

## 6. Hiểu lượng từ khi chứng minh Ω

Định nghĩa lượng từ giúp tránh nhầm lẫn.

Với hàm xấu nhất:

\[
T^{\mathrm{worst}}(n)
=\max_{x\in I_n}C_A(x)
\]

Nếu chứng minh:

\[
T^{\mathrm{worst}}(n)\in\Omega(g(n))
\]

thì tồn tại \(c>0\) và \(n_0\) sao cho với mọi \(n\geq n_0\):

\[
\max_{x\in I_n}C_A(x)\geq c g(n)
\]

Theo định nghĩa của giá trị lớn nhất, điều đó có nghĩa là ở mỗi kích thước đủ lớn, có ít nhất một đầu vào đạt chi phí từ \(cg(n)\) trở lên.

Với hàm tốt nhất:

\[
T^{\mathrm{best}}(n)
=\min_{x\in I_n}C_A(x)
\]

Nếu chứng minh:

\[
T^{\mathrm{best}}(n)\in\Omega(g(n))
\]

thì:

\[
\min_{x\in I_n}C_A(x)\geq c g(n)
\]

Do đó, mọi đầu vào kích thước n đều có chi phí ít nhất \(cg(n)\). Đây là một bảo đảm mạnh: không có đầu vào thuận lợi nào giúp thuật toán chạy nhanh hơn bậc g(n).

Sự khác biệt nằm ở phép lấy max hay min trước khi áp dụng Ω. Ký hiệu Ω không thay đổi ý nghĩa của phép lấy cực trị đó.

## 7. Cận dưới của thuật toán và cận dưới của bài toán

Một phân biệt khác cũng quan trọng là cận dưới cho một thuật toán cụ thể và cận dưới cho chính bài toán.

### 7.1. Cận dưới của một thuật toán

Khi nói thuật toán A có thời gian xấu nhất \(\Omega(n)\), ta đang mô tả hành vi của A. Một thuật toán khác giải cùng bài toán có thể nhanh hơn hoặc chậm hơn.

Ví dụ, tìm kiếm tuyến tính trên mảng không sắp xếp có thời gian xấu nhất \(\Theta(n)\). Nếu dữ liệu đã được sắp xếp và có thể dùng tìm kiếm nhị phân, thời gian truy vấn có thể là \(\Theta(\log n)\), không tính chi phí chuẩn bị dữ liệu.

### 7.2. Cận dưới của bài toán

Cận dưới của bài toán cố gắng chứng minh rằng **mọi thuật toán** trong một mô hình tính toán đã xác định đều cần ít nhất một lượng tài nguyên nhất định trong trường hợp được xét.

Ví dụ, trong mô hình so sánh, sắp xếp n phần tử phân biệt có cận dưới xấu nhất \(\Omega(n\log n)\) phép so sánh. Đây là kết quả về bài toán sắp xếp bằng so sánh, không chỉ về một cài đặt cụ thể.

Một cận dưới của bài toán thường khó chứng minh hơn vì phải bao quát cả lớp thuật toán được phép sử dụng. Phát biểu cũng cần nêu mô hình: thuật toán so sánh, mô hình RAM, mô hình I/O hay một mô hình khác.

### 7.3. Vì sao cận dưới hữu ích?

Cận dưới giúp đánh giá một thuật toán đã gần tối ưu hay chưa. Nếu một thuật toán có cận trên \(O(n\log n)\), còn bài toán có cận dưới \(\Omega(n\log n)\) trong cùng mô hình và cùng trường hợp, ta có thể kết luận bậc tối ưu là:

\[
\Theta(n\log n)
\]

Nếu cận trên và cận dưới còn cách xa nhau, có thể vẫn còn khoảng trống để cải thiện thuật toán hoặc mô hình phân tích chưa đủ chặt.

Không thể kết luận tối ưu chỉ từ việc thuật toán có một cận dưới Ω nào đó. Cần so sánh cận trên của thuật toán với cận dưới của bài toán trong cùng điều kiện.

## 8. Cận dưới có thể đúng nhưng không hữu ích

Vì cận dưới không cần chặt, một thuật toán có thể có nhiều phát biểu Ω đúng.

Với insertion sort trong trường hợp xấu nhất:

\[
T^{\mathrm{worst}}(n)=\Theta(n^2)
\]

Từ đó, tất cả các phát biểu sau đều đúng:

\[
T^{\mathrm{worst}}(n)\in\Omega(1)
\]

\[
T^{\mathrm{worst}}(n)\in\Omega(n)
\]

\[
T^{\mathrm{worst}}(n)\in\Omega(n\log n)
\]

\[
T^{\mathrm{worst}}(n)\in\Omega(n^2)
\]

Nhưng chỉ cận cuối cùng là chặt theo bậc tăng trưởng. Các cận yếu hơn không sai; chúng chỉ không cho ta nhiều thông tin.

Khi báo cáo phân tích, nên tìm cận dưới mạnh nhất có thể chứng minh. Nếu chưa đủ cơ sở để chứng minh cận chặt, hãy ghi rõ cận hiện có là cận dưới hoặc cận trên, không tự nâng thành Θ.

## 9. Trường hợp trung bình cũng cần phân phối

Trường hợp trung bình không phải là một mức nằm giữa tốt nhất và xấu nhất theo nghĩa số học đơn giản. Nó là kỳ vọng trên một phân phối đầu vào.

Với tìm kiếm tuyến tính, giả sử:

- Mảng có n phần tử.
- Giá trị cần tìm luôn tồn tại.
- Mỗi vị trí có xác suất như nhau là vị trí chứa giá trị.
- Thuật toán duyệt từ trái sang phải.

Số phép so sánh kỳ vọng là:

\[
E[C]
=\frac{1+2+\cdots+n}{n}
=\frac{n+1}{2}
\]

Vì vậy:

\[
T^{\mathrm{avg}}(n)=\Theta(n)
\]

Nếu xác suất phần tử nằm ở đầu mảng cao hơn nhiều, kỳ vọng có thể nhỏ hơn. Nếu phần tử thường không tồn tại, mỗi truy vấn không tìm thấy phải duyệt hết mảng. Phân phối thay đổi thì hàm trung bình cũng có thể thay đổi.

Ta có thể nói:

\[
T^{\mathrm{avg}}(n)\in\Omega(n)
\]

trong mô hình phân phối đều nói trên. Đây là cận dưới của hàm kỳ vọng, không phải khẳng định rằng ta đang xét trường hợp tốt nhất.

## 10. Cách đọc và viết kết luận độ phức tạp

Một kết luận rõ ràng cần có ba thành phần:

1. **Thuật toán và tài nguyên:** đang xét thuật toán nào, thời gian hay bộ nhớ, số phép so sánh hay số lần I/O?
2. **Hàm chi phí:** tốt nhất, xấu nhất, trung bình hay kỳ vọng theo phân phối nào?
3. **Quan hệ tiệm cận:** cận trên O, cận dưới Ω hay cận chặt Θ?

Ví dụ diễn đạt tốt:

- “Số phép so sánh trong trường hợp xấu nhất của tìm kiếm tuyến tính là \(\Theta(n)\).”
- “Với vị trí mục tiêu phân bố đều và luôn tồn tại, số phép so sánh kỳ vọng là \(\Theta(n)\).”
- “Trường hợp tốt nhất của tìm kiếm tuyến tính là \(\Theta(1)\).”
- “Trong mô hình so sánh, mọi thuật toán sắp xếp n phần tử phân biệt đều cần \(\Omega(n\log n)\) phép so sánh ở trường hợp xấu nhất.”

Những câu như “Big Ω là best case” hoặc “Big O là worst case” không đủ chính xác vì thiếu hàm chi phí và phạm vi áp dụng.

### 10.1. Một mẫu ký hiệu nên dùng

Khi ghi chép, có thể dùng các ký hiệu có chỉ số để tránh mơ hồ:

\[
T_A^{\mathrm{best}}(n),\quad
T_A^{\mathrm{worst}}(n),\quad
T_A^{\mathrm{avg}}(n)
\]

Sau đó viết cận tương ứng, ví dụ:

\[
T_A^{\mathrm{best}}(n)\in\Theta(1)
\]

\[
T_A^{\mathrm{worst}}(n)\in\Theta(n)
\]

Cách ghi này cho biết rõ hàm nào đang được chặn. Nếu không dùng chỉ số, hãy nêu bằng lời ngay trong câu.

## 11. Quy trình tránh nhầm lẫn khi phân tích

Khi gặp một câu hỏi về Big Ω, hãy làm theo thứ tự:

1. **Xác định miền đầu vào:** đầu vào hợp lệ kích thước n là những gì?
2. **Định nghĩa chi phí:** đếm thao tác, thời gian, bộ nhớ hay tài nguyên nào?
3. **Chọn hàm trường hợp:** lấy nhỏ nhất, lớn nhất hay kỳ vọng theo phân phối?
4. **Viết hàm tường minh:** chẳng hạn \(T^{\mathrm{worst}}(n)\), không chỉ ghi T(n) nếu có nguy cơ mơ hồ.
5. **Chứng minh cận:** tìm hằng số c và ngưỡng n₀ theo định nghĩa O, Ω hoặc Θ.
6. **Kiểm tra độ chặt:** có thể chứng minh cả cận trên và cận dưới cùng bậc hay không?
7. **Nêu mô hình:** nếu kết quả phụ thuộc mô hình RAM, so sánh, I/O hoặc số bit, hãy nói rõ.

Một cách tự kiểm tra nhanh là thay cụm từ “Big Ω” bằng “ít nhất một bội hằng số của hàm g từ một kích thước đủ lớn”. Nếu câu diễn giải không khớp với hàm chi phí đang xét, có thể bạn đã nhầm cận dưới với trường hợp đầu vào.

## 12. Những ngộ nhận thường gặp

**“Ω là trường hợp tốt nhất.”** Sai. Ω là cận dưới của một hàm. Hàm đó có thể là tốt nhất, xấu nhất hoặc trung bình.

**“O luôn là trường hợp xấu nhất.”** Sai. O có thể chặn trên bất kỳ hàm chi phí nào đã chọn, kể cả hàm tốt nhất hoặc hàm kỳ vọng.

**“Nếu thời gian xấu nhất là Ω(n), mọi đầu vào đều cần Ω(n).”** Không đúng. Vì hàm xấu nhất lấy giá trị lớn nhất, cận đó chỉ đảm bảo có đầu vào đủ tốn kém ở mỗi kích thước đủ lớn.

**“Ω(n) có nghĩa thời gian chạy đúng bằng n.”** Không đúng. Ω(n) chỉ nói thời gian không tăng chậm hơn một bội hằng số của n; hàm có thể tăng như \(n\log n\), \(n^2\) hoặc nhanh hơn.

**“Một cận dưới yếu cũng mô tả đầy đủ thuật toán.”** Không đúng. Nếu thời gian là \(\Theta(n^2)\), phát biểu \(\Omega(1)\) đúng nhưng không hữu ích bằng \(\Omega(n^2)\).

**“Trường hợp trung bình là trung bình của tốt nhất và xấu nhất.”** Không đúng. Trung bình phụ thuộc phân phối đầu vào và chi phí trên từng trường hợp.

**“Cận dưới của một thuật toán là cận dưới của bài toán.”** Không đúng. Cận của một thuật toán chỉ nói về thuật toán đó. Cận dưới bài toán phải áp dụng cho mọi thuật toán trong mô hình đã nêu.

**“Có cận trên và cận dưới là đủ để kết luận Θ mà không cần kiểm tra.”** Chỉ khi cả hai cận áp dụng cho cùng hàm, cùng tài nguyên, cùng miền đầu vào và có cùng bậc tăng trưởng.

## 13. Bài tập tự kiểm tra

**Bài 1.** Phát biểu \(f(n)\in\Omega(n)\) có nghĩa gì theo định nghĩa hằng số và ngưỡng n₀?

**Bài 2.** Một thuật toán có thời gian tốt nhất \(\Theta(1)\) và thời gian xấu nhất \(\Theta(n)\). Phát biểu “thời gian xấu nhất thuộc \(\Omega(n)\)” có mâu thuẫn với trường hợp tốt nhất hay không? Giải thích.

**Bài 3.** Nếu \(f(n)=n^2\), những phát biểu nào đúng trong các phát biểu \(f\in\Omega(1)\), \(f\in\Omega(n)\), \(f\in\Omega(n^2)\), \(f\in\Omega(n^3)\)?

**Bài 4.** Với tìm kiếm tuyến tính, hãy xác định hàm chi phí tốt nhất và xấu nhất khi mục tiêu luôn tồn tại trong mảng.

**Bài 5.** Vì sao chứng minh cận dưới \(\Omega(n\log n)\) cho mọi thuật toán sắp xếp bằng so sánh mạnh hơn chứng minh cùng cận cho một cài đặt cụ thể?

**Bài 6.** Một tài liệu viết “thuật toán có Big Ω là \(n^2\)”. Hãy liệt kê thông tin cần bổ sung để phát biểu có ý nghĩa rõ ràng.

### Gợi ý đáp án

1. Tồn tại \(c>0\) và \(n_0\) sao cho với mọi \(n\geq n_0\), \(f(n)\geq c n\).
2. Không mâu thuẫn. Hai phát biểu nói về hai hàm khác nhau: hàm xấu nhất và hàm tốt nhất.
3. Ba phát biểu đầu đúng; \(n^2\notin\Omega(n^3)\) vì \(n^2/n^3=1/n\) tiến về 0.
4. Nếu mục tiêu ở vị trí đầu tiên, tốt nhất là \(\Theta(1)\). Nếu ở cuối, xấu nhất là \(\Theta(n)\).
5. Cận cho mọi thuật toán bao quát cả lớp thuật toán trong mô hình so sánh. Cận cho một cài đặt chỉ mô tả hành vi của riêng cài đặt đó.
6. Cần nêu thuật toán hoặc bài toán, tài nguyên đang đo, hàm chi phí tốt nhất/xấu nhất/trung bình, miền đầu vào và mô hình tính toán.

## Kết luận

Big Ω biểu thị cận dưới tiệm cận của một hàm. Trường hợp tốt nhất, xấu nhất và trung bình là những cách xây dựng hàm chi phí từ tập đầu vào. Vì vậy, Ω không đồng nghĩa với trường hợp tốt nhất; nó có thể được áp dụng cho bất kỳ hàm chi phí nào đã xác định.

Khi phân tích, hãy xác định hàm chi phí trước, rồi mới chọn O, Ω hoặc Θ để mô tả tốc độ tăng. Cách viết rõ ràng như “cận dưới của thời gian xấu nhất” hoặc “cận chặt của thời gian trung bình theo phân phối đều” giúp kết luận chính xác, có thể kiểm tra và không gây nhầm lẫn.
