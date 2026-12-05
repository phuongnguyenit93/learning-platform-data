# Vì sao Big O không đồng nghĩa với trường hợp xấu nhất

Trong tài liệu thuật toán, ta thường đọc những câu như “tìm kiếm tuyến tính có độ phức tạp \(O(n)\)” hoặc “sắp xếp chèn có độ phức tạp \(O(n^2)\)”. Nhiều người hiểu ngay rằng Big O chính là thời gian chạy ở trường hợp xấu nhất. Cách hiểu đó không chính xác về mặt toán học. **Big O mô tả một cận trên tiệm cận của một hàm; trường hợp tốt nhất, trung bình hay xấu nhất cho biết hàm chi phí được tạo ra bằng cách nào từ các đầu vào.** Hai khái niệm trả lời hai câu hỏi khác nhau.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, ta dùng ký pháp tiệm cận để mô tả thời gian, bộ nhớ, số phép toán và các tài nguyên khác khi kích thước đầu vào tăng. Muốn đọc đúng một kết luận như \(O(n\log n)\), cần biết hàm nào đang được chặn: hàm chi phí tốt nhất, xấu nhất, trung bình hay kỳ vọng. Bài học này tách riêng hai trục đó, giải thích cách xây dựng từng hàm và đưa ra cách viết kết luận rõ ràng khi phân tích hoặc so sánh thuật toán.

## 1. Hai câu hỏi độc lập trong phân tích độ phức tạp

Khi phân tích một thuật toán, ta cần trả lời hai câu hỏi:

1. **Đang xét loại trường hợp nào?** Đầu vào thuận lợi nhất, bất lợi nhất, trung bình theo một phân phối, hay kỳ vọng theo tính ngẫu nhiên?
2. **Ta đang mô tả hàm chi phí bằng cận tiệm cận nào?** Cận trên \(O\), cận dưới \(\Omega\), cận chặt \(\Theta\), hay các quan hệ nghiêm ngặt \(o,\omega\)?

Đây là hai trục độc lập. Trường hợp xấu nhất có thể là \(O(n^2)\), \(\Theta(n^2)\) hoặc thậm chí chỉ có một cận trên \(O(n^3)\) nếu ta chưa chứng minh được cận chặt. Trường hợp tốt nhất cũng có thể được mô tả bằng \(O\), \(\Omega\) hoặc \(\Theta\). Không có ký hiệu nào trong \(O,\Omega,\Theta,o,\omega\) tự nó chọn trường hợp tốt nhất hay xấu nhất.

Ví dụ, nếu một thuật toán có thời gian xấu nhất \(\Theta(n^2)\), thì phát biểu “thời gian xấu nhất là \(O(n^2)\)” đúng. Nhưng \(O(n^2)\) là cách nêu cận trên cho hàm thời gian xấu nhất; cụm “xấu nhất” đến từ hàm đang xét, không đến từ ký hiệu \(O\).

## 2. Từ từng đầu vào đến hàm chi phí

Gọi \(\mathcal I_n\) là tập các đầu vào hợp lệ có kích thước \(n\). Với thuật toán \(A\), ký hiệu:

\[
C_A(x)
\]

là chi phí thực hiện thuật toán trên một đầu vào cụ thể \(x\). Chi phí có thể là số phép toán, số lần so sánh, số byte bộ nhớ cực đại, số lần truyền khối I/O hoặc một đại lượng khác. Cần xác định đơn vị trước khi phân tích.

Vì các đầu vào cùng kích thước \(n\) có thể khác nhau, \(C_A(x)\) không nhất thiết có cùng giá trị cho mọi \(x\in\mathcal I_n\). Ta có thể tạo ra các hàm theo \(n\) bằng những cách khác nhau.

### 2.1. Trường hợp tốt nhất

Chi phí tốt nhất là chi phí nhỏ nhất trong các đầu vào có kích thước \(n\):

\[
T_{\mathrm{best}}(n)
=\min_{x\in\mathcal I_n} C_A(x).
\]

Hàm này trả lời: trong những đầu vào hợp lệ có cùng kích thước, thuật toán có thể chạy nhanh đến mức nào? Nó mô tả tình huống thuận lợi nhất.

### 2.2. Trường hợp xấu nhất

Chi phí xấu nhất là chi phí lớn nhất trong các đầu vào có kích thước \(n\):

\[
T_{\mathrm{worst}}(n)
=\max_{x\in\mathcal I_n} C_A(x).
\]

Hàm này trả lời: với một đầu vào có kích thước \(n\), ta cần dự trù tối đa bao nhiêu chi phí? Đây là lựa chọn phổ biến khi muốn có bảo đảm cho mọi đầu vào hợp lệ.

### 2.3. Trường hợp trung bình

Nếu có một phân phối xác suất \(D_n\) trên các đầu vào kích thước \(n\), chi phí trung bình là:

\[
T_{\mathrm{avg}}(n)
=\mathbb E_{X\sim D_n}[C_A(X)].
\]

Với tập đầu vào hữu hạn và xác suất \(p_x\), biểu thức này là:

\[
T_{\mathrm{avg}}(n)
=\sum_{x\in\mathcal I_n}p_x C_A(x),
\qquad
\sum_{x\in\mathcal I_n}p_x=1.
\]

Không có một giá trị “trung bình” duy nhất nếu chưa nói rõ phân phối đầu vào. Trung bình trên các hoán vị đồng xác suất có thể khác trung bình trên dữ liệu gần như đã sắp xếp. Khi dùng thuật ngữ average-case, cần công bố giả định về phân phối hoặc mô hình sinh dữ liệu.

## 3. Big O là cận trên tiệm cận

Cho hai hàm \(f(n)\) và \(g(n)\), với \(g(n)>0\) từ một chỉ số đủ lớn. Ta nói:

\[
f(n)=O(g(n))
\]

nếu tồn tại các hằng số \(c>0\) và \(n_0\) sao cho:

\[
0\le f(n)\le c\,g(n)
\qquad\text{với mọi }n\ge n_0.
\]

Nói cách khác, từ một kích thước đủ lớn, \(g(n)\) nhân với một hệ số hằng số là cận trên của \(f(n)\). Hằng số \(c\) và ngưỡng \(n_0\) không cần áp dụng cho mọi giá trị nhỏ của \(n\).

Định nghĩa này không chứa phép lấy min, max hay kỳ vọng trên đầu vào. Nó chỉ nói về quan hệ giữa hai hàm. Vì vậy, ta có thể áp dụng Big O cho bất kỳ hàm chi phí nào đã xác định, chẳng hạn:

\[
T_{\mathrm{best}}(n)=O(g(n)),
\]

\[
T_{\mathrm{worst}}(n)=O(g(n)),
\]

\[
T_{\mathrm{avg}}(n)=O(g(n)).
\]

Mỗi dòng là một phát biểu khác nhau vì hàm ở vế trái khác nhau, dù cùng sử dụng ký hiệu \(O\).

### 3.1. Big O không nhất thiết là cận chặt

Nếu \(f(n)=\Theta(n)\), thì cũng đúng khi nói:

\[
f(n)=O(n),\qquad f(n)=O(n^2),\qquad f(n)=O(n^3).
\]

Các cận \(O(n^2)\) và \(O(n^3)\) đúng nhưng lỏng hơn. Do đó, khi muốn nói hàm tăng đúng theo bậc \(n\), ta thường dùng \(\Theta(n)\), vì ký hiệu này cho cả cận trên lẫn cận dưới.

Big O không có nghĩa là “bằng đúng” hàm được viết bên trong. Chẳng hạn, \(O(n^2)\) không có nghĩa thuật toán luôn thực hiện \(n^2\) phép toán; nó chỉ có nghĩa chi phí bị chặn trên bởi một bội hằng số của \(n^2\) khi \(n\) đủ lớn.

### 3.2. Quan hệ với các ký hiệu khác

| Ký hiệu | Vai trò |
|---|---|
| \(O(g(n))\) | Cận trên tiệm cận |
| \(\Omega(g(n))\) | Cận dưới tiệm cận |
| \(\Theta(g(n))\) | Cận trên và dưới cùng bậc |
| \(o(g(n))\) | Nhỏ hơn \(g\) theo nghĩa tỉ số tiến về 0 |
| \(\omega(g(n))\) | Lớn hơn \(g\) theo nghĩa tỉ số tiến đến vô cực |

Những ký hiệu này mô tả quan hệ tăng trưởng giữa các hàm. Chúng không mã hóa loại trường hợp đầu vào.

## 4. Bảng kết hợp hai trục

Ta có thể đặt loại trường hợp ở một trục và ký hiệu tiệm cận ở trục còn lại:

| Hàm chi phí được xét | Ví dụ phát biểu |
|---|---|
| Tốt nhất | \(T_{\mathrm{best}}(n)=O(n)\) |
| Xấu nhất | \(T_{\mathrm{worst}}(n)=O(n^2)\) |
| Trung bình | \(T_{\mathrm{avg}}(n)=\Theta(n\log n)\) |
| Kỳ vọng theo ngẫu nhiên | \(\mathbb E[T(n)]=O(n\log n)\) |

Các phát biểu trên có ý nghĩa khác nhau. Cụm “tốt nhất”, “xấu nhất”, “trung bình” hoặc “kỳ vọng” xác định cách tạo hàm chi phí. Ký hiệu \(O\) hoặc \(\Theta\) xác định mức độ chặt của cận.

Trong nhiều sách và bài tập, câu “thuật toán có độ phức tạp \(O(f(n))\)” thường được dùng theo quy ước ngầm là đang nói đến thời gian xấu nhất. Đó là quy ước trình bày phổ biến, không phải định nghĩa của Big O. Khi có khả năng gây nhầm lẫn, hãy viết rõ \(T_{\mathrm{worst}}(n)=O(f(n))\) hoặc \(T_{\mathrm{avg}}(n)=O(f(n))\).

## 5. Ví dụ 1: Tìm kiếm tuyến tính

Cho mảng \(A\) có \(n\) phần tử và cần tìm giá trị \(x\). Tìm kiếm tuyến tính kiểm tra lần lượt từ đầu mảng:

~~~text
linearSearch(A, x):
    for i = 0 to n - 1:
        if A[i] == x:
            return i
    return NOT_FOUND
~~~

Chi phí ở đây được đo bằng số lần so sánh \(A[i]==x\).

### Trường hợp tốt nhất

Nếu \(x\) nằm ở vị trí đầu tiên, thuật toán chỉ cần một phép so sánh:

\[
T_{\mathrm{best}}(n)=1=\Theta(1).
\]

Vì \(\Theta(1)\) cũng là \(O(n)\) với \(n\ge1\), ta có thể viết \(T_{\mathrm{best}}(n)=O(n)\), nhưng đó là một cận lỏng. Cận chặt hữu ích hơn là \(\Theta(1)\).

### Trường hợp xấu nhất

Nếu \(x\) nằm ở cuối mảng hoặc không xuất hiện, thuật toán có thể kiểm tra cả \(n\) phần tử:

\[
T_{\mathrm{worst}}(n)=n=\Theta(n).
\]

Do đó phát biểu “thời gian xấu nhất của tìm kiếm tuyến tính là \(O(n)\)” là chính xác. Nhưng \(O(n)\) không tự mang ý nghĩa xấu nhất; ta đã xác định hàm xấu nhất trước khi áp dụng cận trên.

### Trường hợp trung bình

Giả sử chắc chắn \(x\) có trong mảng và vị trí của nó được chọn đồng xác suất trong \(n\) vị trí. Số phép so sánh lần lượt là \(1,2,\ldots,n\), nên:

\[
T_{\mathrm{avg}}(n)
=\frac1n\sum_{i=1}^{n}i
=\frac{n+1}{2}
=\Theta(n).
\]

Trong mô hình này, thời gian trung bình cũng có bậc tuyến tính. Nếu phân phối vị trí khác, hoặc xác suất \(x\) không tồn tại khác 0, biểu thức trung bình thay đổi; tuy nhiên, với phân phối đồng đều vừa nêu, kết luận là \(\Theta(n)\).

| Trường hợp | Số phép so sánh | Cận chặt |
|---|---:|---|
| Tốt nhất | \(1\) | \(\Theta(1)\) |
| Xấu nhất | \(n\) | \(\Theta(n)\) |
| Trung bình, vị trí thành công đồng đều | \((n+1)/2\) | \(\Theta(n)\) |

Ví dụ này cho thấy cùng một thuật toán có nhiều hàm chi phí. Big O chỉ mô tả cận trên của hàm mà ta chọn.

## 6. Ví dụ 2: Sắp xếp chèn

Sắp xếp chèn (Insertion Sort) xây dựng đoạn đã sắp xếp bằng cách lấy từng phần tử tiếp theo và chèn nó vào đúng vị trí:

~~~text
insertionSort(A):
    for i = 1 to n - 1:
        key = A[i]
        j = i - 1
        while j >= 0 and A[j] > key:
            A[j + 1] = A[j]
            j = j - 1
        A[j + 1] = key
~~~

### Trường hợp tốt nhất

Nếu mảng đã được sắp xếp tăng không giảm, điều kiện A[j] > key sai ngay ở lần kiểm tra đầu tiên của mỗi lượt. Vòng ngoài chạy \(n-1\) lần, nên:

\[
T_{\mathrm{best}}(n)=\Theta(n).
\]

### Trường hợp xấu nhất

Nếu mảng được sắp xếp theo thứ tự giảm nghiêm ngặt, phần tử ở lượt thứ \(i\) phải đi qua \(i\) phần tử trước đó. Tổng số lần dịch chuyển tỷ lệ với:

\[
1+2+\cdots+(n-1)
=\frac{n(n-1)}2
=\Theta(n^2).
\]

Vì vậy:

\[
T_{\mathrm{worst}}(n)=\Theta(n^2).
\]

### Trường hợp trung bình

Giả sử mọi hoán vị của \(n\) khóa phân biệt đều có xác suất như nhau. Số nghịch thế kỳ vọng của một hoán vị là:

\[
\mathbb E[I]=\frac{n(n-1)}4.
\]

Mỗi nghịch thế tạo ra một lần dịch chuyển trong quá trình chèn. Ngoài ra còn có chi phí tuyến tính để duyệt các phần tử. Do đó thời gian trung bình là:

\[
T_{\mathrm{avg}}(n)=\Theta(n^2).
\]

Ở ví dụ này, thời gian tốt nhất là \(\Theta(n)\), còn trung bình và xấu nhất đều là \(\Theta(n^2)\). Nói “Insertion Sort là \(O(n^2)\)” thường có nghĩa là cận trên cho trường hợp xấu nhất theo quy ước phổ biến. Nếu muốn mô tả đầy đủ, cần ghi rõ từng trường hợp.

## 7. Ví dụ 3: Tìm kiếm nhị phân

Tìm kiếm nhị phân yêu cầu mảng đã được sắp xếp. Mỗi lần so sánh, thuật toán loại bỏ khoảng một nửa vùng tìm kiếm còn lại.

~~~text
binarySearch(A, x):
    left = 0
    right = n - 1
    while left <= right:
        mid = left + floor((right - left) / 2)
        if A[mid] == x:
            return mid
        if x < A[mid]:
            right = mid - 1
        else:
            left = mid + 1
    return NOT_FOUND
~~~

Nếu phần tử ở chính giữa ngay lần kiểm tra đầu tiên, chi phí tốt nhất là \(\Theta(1)\). Nếu phải tiếp tục chia đôi cho đến khi vùng tìm kiếm rỗng hoặc chỉ còn một phần tử, số lần so sánh là \(\Theta(\log n)\). Vì vậy:

\[
T_{\mathrm{best}}(n)=\Theta(1),\qquad
T_{\mathrm{worst}}(n)=\Theta(\log n).
\]

Nếu chọn đồng đều một trong \(n\) vị trí thành công, hoặc đồng đều một trong \(n+1\) khoảng chèn cho truy vấn không thành công, thời gian trung bình cũng có bậc \(\Theta(\log n)\). Nhưng giá trị trung bình cụ thể phụ thuộc phân phối truy vấn.

Ta có thể nói thời gian xấu nhất là \(O(\log n)\), hoặc thời gian tốt nhất là \(O(1)\). Cũng đúng về mặt cận trên khi nói \(T_{\mathrm{best}}(n)=O(\log n)\), nhưng phát biểu đó không chặt bằng \(\Theta(1)\).

## 8. Ví dụ 4: Bảng băm và thời gian kỳ vọng

Bảng băm lưu khóa trong một số ô hữu hạn bằng cách áp dụng hàm băm. Nếu hệ số tải được giữ ở mức phù hợp và hàm băm phân phối khóa đủ đều theo mô hình giả định, thao tác tìm kiếm, chèn hoặc xóa thường có thời gian kỳ vọng \(O(1)\).

Tuy nhiên, nếu nhiều khóa va chạm vào cùng một vị trí và được lưu trong một chuỗi dài, một thao tác có thể phải kiểm tra đến \(n\) khóa. Vì vậy, thời gian xấu nhất của tra cứu có thể đạt:

\[
T_{\mathrm{worst}}(n)=\Theta(n).
\]

Trong mô hình băm tốt, thời gian kỳ vọng có thể là:

\[
\mathbb E[T(n)]=O(1).
\]

Hai phát biểu không mâu thuẫn vì chúng mô tả hai hàm khác nhau. Khi nói “bảng băm có \(O(1)\)”, người viết thường đang nói đến thời gian kỳ vọng hoặc thời gian khấu hao của một thao tác dưới những giả định cụ thể. Nếu không nêu giả định, câu đó có thể gây hiểu nhầm là mọi thao tác đều có cận xấu nhất hằng số.

## 9. Trung bình theo đầu vào và kỳ vọng theo ngẫu nhiên là gì?

Hai khái niệm thường bị gọi chung là “average” nhưng có thể khác nhau.

### 9.1. Trung bình theo phân phối đầu vào

Với thuật toán xác định, cùng một đầu vào luôn tạo ra cùng một đường thực thi. Ta chọn ngẫu nhiên đầu vào \(X\) theo phân phối \(D_n\), rồi tính:

\[
\mathbb E_{X\sim D_n}[C_A(X)].
\]

Đây là phân tích trung bình theo đầu vào. Kết quả phụ thuộc vào \(D_n\). Nếu thay đổi cách dữ liệu được sinh, thời gian trung bình có thể thay đổi.

### 9.2. Kỳ vọng theo lựa chọn ngẫu nhiên của thuật toán

Với thuật toán ngẫu nhiên, một đầu vào cố định có thể tạo ra các đường thực thi khác nhau tùy kết quả tung đồng xu, chọn pivot hoặc lấy mẫu. Khi giữ đầu vào \(x\) cố định, ta có thể xét:

\[
\mathbb E_R[C_A(x,R)],
\]

trong đó \(R\) đại diện cho các lựa chọn ngẫu nhiên nội bộ của thuật toán.

Ví dụ, Quick Sort ngẫu nhiên chọn pivot ngẫu nhiên. Với một đầu vào cố định gồm các khóa phân biệt, kỳ vọng theo lựa chọn pivot có thể là \(\Theta(n\log n)\), trong khi vẫn tồn tại chuỗi lựa chọn pivot làm số phép so sánh đạt \(\Theta(n^2)\).

### 9.3. Kết hợp cả hai nguồn ngẫu nhiên

Nếu cả đầu vào và thuật toán đều ngẫu nhiên, ta có thể lấy kỳ vọng theo cả hai:

\[
\mathbb E_{X\sim D_n,R}[C_A(X,R)].
\]

Nếu muốn bảo đảm cho mọi đầu vào nhưng vẫn cho phép thuật toán ngẫu nhiên, một đại lượng khác là kỳ vọng xấu nhất:

\[
\max_{x\in\mathcal I_n}\mathbb E_R[C_A(x,R)].
\]

Khi trình bày kết quả kỳ vọng, hãy nói rõ ngẫu nhiên đến từ đầu vào, từ thuật toán hay từ cả hai.

### 9.4. Phân tích khấu hao không phải phân tích trung bình theo xác suất

Phân tích khấu hao (amortized analysis) cũng nói về chi phí trung bình trên nhiều thao tác, nhưng không cần giả định đầu vào được chọn ngẫu nhiên. Ta xét tổng chi phí của một chuỗi thao tác bất kỳ rồi chia cho số thao tác để thu được cận khấu hao trên mỗi thao tác.

Ví dụ, một mảng động có sức chứa tăng gấp đôi khi đầy. Hầu hết thao tác thêm phần tử chỉ ghi vào ô kế tiếp, chi phí \(O(1)\). Khi mảng đầy, thao tác thêm phải cấp phát vùng mới và sao chép \(n\) phần tử, nên riêng thao tác đó tốn \(O(n)\). Tuy vậy, trong \(m\) lần thêm liên tiếp, các lần sao chép xảy ra ở sức chứa 1, 2, 4, 8, ...; tổng số phần tử được sao chép bị chặn bởi một cấp số nhân có tổng \(O(m)\). Vì thế tổng chi phí của \(m\) thao tác là \(O(m)\), và chi phí khấu hao mỗi thao tác là \(O(1)\).

Đây là bảo đảm trên chuỗi thao tác, không phải kỳ vọng theo một phân phối xác suất. Một thao tác riêng lẻ vẫn có thể tốn \(O(n)\). Khi nói “thao tác thêm vào mảng động có chi phí khấu hao \(O(1)\)”, Big O đang chặn hàm chi phí khấu hao; nó không khẳng định mọi lần thêm đều có thời gian xấu nhất \(O(1)\), cũng không nói dữ liệu được chọn ngẫu nhiên.

## 10. Vì sao cách dùng Big O thường gắn với trường hợp xấu nhất?

Trong các bài nhập môn, người ta thường chọn trường hợp xấu nhất vì một số lý do:

- Nó đưa ra bảo đảm cho mọi đầu vào hợp lệ có cùng kích thước.
- Nó không cần giả định phân phối xác suất của dữ liệu.
- Nó giúp dự trù giới hạn thời gian và bộ nhớ trong tình huống bất lợi.
- Nó tạo cơ sở để so sánh thuật toán một cách thận trọng.

Vì vậy, nhiều tài liệu rút gọn câu “hàm thời gian xấu nhất thuộc \(O(g(n))\)” thành “độ phức tạp thời gian là \(O(g(n))\)”. Cách rút gọn này tiện khi ngữ cảnh đã quy ước phân tích xấu nhất.

Nhưng nếu ngữ cảnh chưa rõ, câu “thuật toán là \(O(n^2)\)” chưa xác định được đang nói đến:

- thời gian tốt nhất;
- thời gian xấu nhất;
- thời gian trung bình;
- thời gian kỳ vọng;
- bộ nhớ phụ;
- hay một đại lượng khác.

Do đó, cách trình bày đầy đủ nên ghi cả hàm chi phí lẫn loại cận.

## 11. Cách viết kết luận không gây nhầm lẫn

Thay vì chỉ viết:

> Thuật toán có độ phức tạp \(O(n^2)\).

Hãy viết cụ thể hơn:

- “Số phép so sánh ở trường hợp xấu nhất là \(T_{\mathrm{worst}}(n)=O(n^2)\).”
- “Với đầu vào đã sắp xếp, thời gian tốt nhất của Insertion Sort là \(\Theta(n)\).”
- “Nếu các hoán vị đầu vào đồng xác suất, thời gian trung bình của Insertion Sort là \(\Theta(n^2)\).”
- “Với giả định băm đều và hệ số tải bị chặn, thời gian kỳ vọng cho một lần tra cứu là \(O(1)\).”
- “Bộ nhớ phụ của thuật toán là \(O(n)\), không phụ thuộc vào việc đang xét thời gian tốt nhất hay xấu nhất nếu lượng bộ nhớ cấp phát không đổi theo đường thực thi.”

Một báo cáo tốt cũng cần ghi:

1. Kích thước đầu vào được đo bằng gì.
2. Tài nguyên được đếm là thời gian, phép so sánh, bộ nhớ hay I/O.
3. Hàm chi phí thuộc loại trường hợp nào.
4. Ký hiệu tiệm cận là cận trên, cận dưới hay cận chặt.
5. Các giả định về phân phối dữ liệu hoặc tính ngẫu nhiên.

## 12. Những lỗi thường gặp

- **Nói Big O chính là worst-case.** Big O là cận trên; worst-case là cách lấy cực đại trên các đầu vào cùng kích thước.
- **Bỏ qua hàm đang được chặn.** \(T_{\mathrm{best}}\), \(T_{\mathrm{avg}}\) và \(T_{\mathrm{worst}}\) là các hàm khác nhau.
- **Xem \(O(g(n))\) là cận chặt.** Nếu muốn mô tả đúng bậc, cần chứng minh cả cận trên và cận dưới để dùng \(\Theta(g(n))\).
- **Dùng “trung bình” mà không nêu phân phối.** Giá trị trung bình không được xác định nếu không biết xác suất của các đầu vào.
- **Nhầm kỳ vọng theo đầu vào với kỳ vọng theo thuật toán.** Một bên ngẫu nhiên hóa dữ liệu, bên kia ngẫu nhiên hóa đường thực thi.
- **So sánh các đại lượng không cùng loại.** Ví dụ số phép so sánh của thuật toán này với số byte I/O của thuật toán khác.
- **Suy ra thời gian thực chỉ từ bậc tiệm cận.** Hằng số, bộ nhớ đệm, truy cập dữ liệu và phần cứng vẫn có thể quyết định kết quả ở quy mô thực tế.
- **Quên điều kiện tiền đề của thuật toán.** Tìm kiếm nhị phân chỉ đúng khi dữ liệu được sắp xếp theo cùng quy tắc so sánh.

## 13. Tự kiểm tra

**Câu 1.** Big O mô tả điều gì?

**Đáp án:** Big O mô tả cận trên tiệm cận của một hàm. Nó không tự xác định hàm đó là thời gian tốt nhất, xấu nhất, trung bình hay kỳ vọng.

**Câu 2.** Nếu \(T_{\mathrm{worst}}(n)=\Theta(n^2)\), có thể viết \(T_{\mathrm{worst}}(n)=O(n^2)\) không?

**Đáp án:** Có. \(\Theta(n^2)\) bao gồm cả cận trên và cận dưới, nên kéo theo \(O(n^2)\).

**Câu 3.** Vì sao phát biểu \(T_{\mathrm{best}}(n)=O(n^2)\) có thể đúng nhưng không hữu ích?

**Đáp án:** Vì một hàm tốt nhất \(\Theta(n)\) cũng là \(O(n^2)\). Cận đó đúng nhưng quá lỏng; \(\Theta(n)\) mô tả chính xác hơn.

**Câu 4.** Tìm kiếm tuyến tính có thời gian tốt nhất và xấu nhất lần lượt là bao nhiêu?

**Đáp án:** Nếu tìm thấy ngay phần tử đầu tiên, tốt nhất là \(\Theta(1)\). Nếu phần tử ở cuối hoặc không tồn tại, xấu nhất là \(\Theta(n)\).

**Câu 5.** Có thể nói thời gian trung bình của một thuật toán là \(\Theta(n)\) mà không nêu phân phối đầu vào không?

**Đáp án:** Không nên. Cần chỉ rõ phân phối xác suất hoặc mô hình đầu vào dùng để lấy trung bình.

**Câu 6.** Thời gian kỳ vọng của Quick Sort ngẫu nhiên có nhất thiết bằng thời gian xấu nhất trên mọi lựa chọn pivot không?

**Đáp án:** Không. Kỳ vọng lấy trung bình trên các lựa chọn ngẫu nhiên của thuật toán; trường hợp xấu nhất xét lựa chọn bất lợi nhất. Hai đại lượng có thể khác bậc.

---

Big O là ngôn ngữ mô tả cận trên của một hàm chi phí. Trường hợp tốt nhất, xấu nhất, trung bình và kỳ vọng là những cách khác nhau để xác định hàm chi phí đó. Khi viết hoặc đọc một kết luận độ phức tạp, hãy xác định rõ hàm đang xét trước, rồi mới chọn \(O\), \(\Omega\), \(\Theta\), \(o\) hoặc \(\omega\). Cách tách bạch này giúp kết luận chính xác, dễ kiểm chứng và có ý nghĩa khi so sánh thuật toán theo quy mô đầu vào.
