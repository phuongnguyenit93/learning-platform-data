# Quickselect ngẫu nhiên và phân tích tiến triển kỳ vọng

Quickselect tìm phần tử có thứ hạng \(k\) trong một dãy mà không cần sắp xếp toàn bộ dãy. Thuật toán chọn một pivot, phân hoạch các phần tử theo pivot rồi chỉ tiếp tục trên phía chứa phần tử cần tìm. Khi pivot được chọn ngẫu nhiên đều trong đoạn đang xét, kích thước bài toán con trở thành một biến ngẫu nhiên.

Điểm quan trọng trong phân tích là **mỗi vòng phân hoạch tốn thời gian tuyến tính theo kích thước đoạn hiện tại, nhưng đoạn tiếp theo thường nhỏ đi theo kỳ vọng**. Vì chỉ có một phía được xử lý tiếp, tổng thời gian kỳ vọng của Quickselect là \(O(n)\), dù một lần chạy riêng lẻ vẫn có thể mất \(\Theta(n^2)\).

Bài học này mô tả thuật toán, xây dựng mô hình tiến triển theo thứ hạng pivot, chứng minh cận kỳ vọng tuyến tính, rồi phân biệt cận kỳ vọng với trường hợp xấu nhất. Ta cũng xét dữ liệu trùng, bộ nhớ ngăn xếp, cách chọn pivot và các lỗi thường gặp khi phân tích.

## 1. Bài toán chọn phần tử thứ k

Cho mảng gồm \(n\) phần tử. Bài toán chọn (*selection*) yêu cầu tìm phần tử đứng ở vị trí \(k\) nếu sắp xếp mảng theo thứ tự tăng dần, với:

\[
1\leq k\leq n
\]

Ta gọi đây là phần tử nhỏ thứ \(k\) (*k-th smallest*). Ví dụ, với mảng:

\[
[8, 2, 5, 1, 9, 3, 7]
\]

sau khi sắp xếp ta được:

\[
[1,2,3,5,7,8,9]
\]

Phần tử nhỏ thứ 4 là 5. Quickselect tìm được 5 mà không cần xác định thứ tự của tất cả phần tử còn lại.

Nếu chỉ cần phần tử trung vị, ta chọn \(k=\lceil n/2\rceil\) theo quy ước trung vị dưới; với \(n\) chẵn, trung vị trên dùng \(k=n/2+1\). Quy ước cần được nêu rõ khi triển khai.

### Vì sao không sắp xếp toàn bộ?

Sắp xếp bằng thuật toán so sánh tốt thường tốn \(O(n\log n)\). Quickselect chỉ phân hoạch và giữ lại một phía, nên có thể đạt thời gian kỳ vọng tuyến tính:

\[
\mathbb{E}[T(n)]=O(n)
\]

Nếu cần nhiều thứ hạng hoặc cần toàn bộ thứ tự, sắp xếp có thể phù hợp hơn. Nếu chỉ cần một thứ hạng, selection tránh công việc sắp xếp không cần thiết.

## 2. Phân hoạch quanh pivot

Chọn một giá trị pivot \(p\). Với các khóa phân biệt, phân hoạch chia mảng thành hai vùng:

- Các phần tử nhỏ hơn \(p\).
- Các phần tử lớn hơn \(p\).

Pivot nằm ở vị trí cuối cùng của nó trong thứ tự đã sắp xếp. Gọi \(r\) là thứ hạng của pivot trong đoạn hiện tại, tính từ 1. Sau phân hoạch:

- Nếu \(k=r\), pivot chính là kết quả.
- Nếu \(k<r\), tiếp tục ở vùng bên trái.
- Nếu \(k>r\), tiếp tục ở vùng bên phải, với thứ hạng mới \(k-r\).

Ví dụ, đoạn hiện tại có 9 phần tử và pivot có thứ hạng \(r=4\). Sau phân hoạch có 3 phần tử nhỏ hơn pivot và 5 phần tử lớn hơn pivot. Nếu cần phần tử nhỏ thứ 2, ta chỉ xử lý 3 phần tử bên trái. Nếu cần phần tử nhỏ thứ 7, ta chỉ xử lý 5 phần tử bên phải và đổi thứ hạng thành \(7-4=3\).

Phân hoạch có thể thực hiện tại chỗ bằng hai con trỏ hoặc một biến thể của partition trong Quicksort. Với mảng có \(m\) phần tử, một lượt phân hoạch tốn \(O(m)\) thời gian.

## 3. Quickselect ngẫu nhiên

Trong Quickselect ngẫu nhiên, mỗi vòng chọn một vị trí ngẫu nhiên đều trong đoạn đang xét. Nếu đoạn có \(m\) phần tử, mỗi phần tử có xác suất \(1/m\) trở thành pivot.

Pseudocode với các khóa phân biệt:

~~~text
RANDOMIZED-SELECT(A, left, right, k):
    while left <= right:
        m = right - left + 1
        pivot_index = chọn ngẫu nhiên đều trong [left, right]
        r = PARTITION(A, left, right, pivot_index)

        pivot_rank = r - left + 1

        if k == pivot_rank:
            return A[r]
        else if k < pivot_rank:
            right = r - 1
        else:
            left = r + 1
            k = k - pivot_rank
~~~

Ở đây, \(k\) là thứ hạng tương đối trong đoạn hiện tại. Sau khi bỏ phần bên trái cùng pivot, ta phải trừ đi số phần tử đã bị loại khỏi thứ hạng cần tìm.

Một cài đặt có thể dùng đệ quy thay cho vòng lặp. Dạng lặp thường dùng bộ nhớ phụ \(O(1)\) nếu partition tại chỗ và bộ sinh số ngẫu nhiên dùng trạng thái hằng kích thước.

### Tính ngẫu nhiên nằm ở đâu?

Phân tích giả định pivot được chọn đều trong các vị trí của đoạn hiện tại ở mỗi vòng. Với đầu vào cố định, ngẫu nhiên đến từ thuật toán. Vì vậy, kỳ vọng:

\[
\mathbb{E}_R[T(A,k,R)]
\]

lấy theo các lựa chọn ngẫu nhiên \(R\), trong khi mảng \(A\) và thứ hạng \(k\) có thể được cố định.

Điều này khác với việc giả định đầu vào được xáo trộn ngẫu nhiên. Chọn pivot ngẫu nhiên làm cho bảo đảm kỳ vọng đúng với mọi đầu vào cố định có cùng tập khóa phân biệt.

## 4. Kích thước bài toán con là biến ngẫu nhiên

Giả sử đoạn hiện tại có \(m\) khóa phân biệt. Sắp chúng theo thứ tự hạng:

\[
z_1<z_2<\cdots<z_m
\]

Cần tìm khóa hạng \(k\). Gọi \(J\) là thứ hạng của pivot ngẫu nhiên. Vì pivot được chọn đều:

\[
P(J=j)=\frac1m,\qquad j=1,\ldots,m
\]

Kích thước đoạn tiếp theo \(M'\) phụ thuộc vào \(J\):

\[
M'=
\begin{cases}
m-J,&J<k\\
0,&J=k\\
J-1,&J>k
\end{cases}
\]

Giải thích:

- Nếu \(J<k\), pivot và toàn bộ phần bên trái bị loại; còn \(m-J\) phần tử bên phải.
- Nếu \(J=k\), đã tìm đúng phần tử, không còn bài toán con.
- Nếu \(J>k\), pivot và phần bên phải bị loại; còn \(J-1\) phần tử bên trái.

Như vậy, Quickselect luôn chỉ đi vào một phía của phân hoạch. Kích thước bài toán con không cố định mà phụ thuộc thứ hạng pivot.

## 5. Chặn kỳ vọng kích thước đoạn tiếp theo

Ta cần một cận không phụ thuộc thứ hạng cần tìm \(k\). Với mọi pivot hạng \(j\), kích thước phần được giữ lại không vượt quá phần lớn hơn trong hai phía của pivot:

\[
M'\leq\max(m-j,j-1)
\]

Do \(J\) phân bố đều:

\[
\mathbb{E}[M']
\leq
\frac1m\sum_{j=1}^{m}\max(m-j,j-1)
\]

Tổng ở vế phải đối xứng quanh giữa dãy. Các số hạng lớn nhất nằm ở hai đầu, còn các số hạng gần giữa nhỏ hơn. Có thể chặn tổng này bởi:

\[
\sum_{j=1}^{m}\max(m-j,j-1)
\leq \frac{3m^2}{4}
\]

Có thể kiểm tra cận bằng đẳng thức:

\[
\begin{aligned}
\sum_{j=1}^{m}\max(m-j,j-1)
&=\frac12\left(m(m-1)+\sum_{j=1}^{m}|m+1-2j|\right)
\end{aligned}
\]

Nếu \(m\) chẵn, tổng trị tuyệt đối bằng \(m^2/2\); nếu \(m\) lẻ, tổng đó bằng \((m^2-1)/2\). Thay vào biểu thức trên đều cho kết quả không vượt quá \(3m^2/4\).

Suy ra:

\[
\boxed{\mathbb{E}[M']\leq\frac{3m}{4}}
\]

Cận này hơi lỏng ở một số \(m\) nhỏ nhưng đủ cho phân tích tiệm cận. Nó nói rằng kích thước đoạn tiếp theo trung bình không quá ba phần tư kích thước hiện tại, bất kể cần tìm phần tử hạng nào.

### Diễn giải trực quan

Nếu pivot rơi gần giữa, một phần lớn dữ liệu bị loại ngay. Nếu pivot rơi gần đầu hoặc cuối, bài toán con có thể gần bằng kích thước ban đầu. Những lần chọn pivot xấu có thể xảy ra, nhưng các lần chọn pivot ở vùng giữa đủ thường xuyên để kích thước giảm theo kỳ vọng.

Không cần mọi vòng đều giảm đúng một phần tư. Điều cần chứng minh là mức giảm trung bình đủ mạnh để tổng công việc qua nhiều vòng vẫn tuyến tính.

## 6. Chứng minh thời gian kỳ vọng là O(n)

Gọi \(T(m)\) là số phép toán kỳ vọng để tìm một thứ hạng cố định trong đoạn có \(m\) phần tử.

Một vòng phân hoạch tốn không quá \(cm\) thời gian với một hằng số \(c>0\). Sau phân hoạch, thuật toán tiếp tục trên đoạn có kích thước ngẫu nhiên \(M'\). Do đó:

\[
\mathbb{E}[T(m)]
\leq cm+\mathbb{E}[T(M')]
\]

Ta chứng minh bằng quy nạp rằng tồn tại hằng số \(a\) sao cho:

\[
\mathbb{E}[T(m)]\leq am
\]

Với \(m=0\), không cần làm gì và \(T(0)=0\). Giả sử cận đúng với mọi kích thước nhỏ hơn \(m\). Khi đó:

\[
\begin{aligned}
\mathbb{E}[T(m)]
&\leq cm+\mathbb{E}[aM']\\
&=cm+a\mathbb{E}[M']\\
&\leq cm+\frac{3am}{4}
\end{aligned}
\]

Chọn \(a\geq4c\), ta có:

\[
cm+\frac{3am}{4}\leq am
\]

Vì vậy:

\[
\boxed{\mathbb{E}[T(n)]=O(n)}
\]

Với bài toán chọn chính xác trên một mảng chưa sắp xếp tùy ý, thuật toán phải xem xét mọi phần tử: một phần tử chưa được đọc vẫn có thể nhỏ hơn hoặc lớn hơn các ứng viên hiện tại và làm thay đổi đáp án. Vì vậy, chi phí đọc đầu vào đã là \(\Omega(n)\). Kết hợp với cận trên, trong mô hình chuẩn:

\[
\boxed{\mathbb{E}[T(n)]=\Theta(n)}
\]

Đây là thời gian kỳ vọng theo lựa chọn pivot ngẫu nhiên, cho mọi đầu vào cố định có các khóa phân biệt.

## 7. Một cách nhìn khác: pivot tốt và chuỗi pivot xấu

Ta cũng có thể giải thích tiến triển bằng khái niệm pivot tốt.

Gọi pivot là **tốt** nếu thứ hạng của nó nằm trong vùng giữa, chẳng hạn từ khoảng một phần tư đến ba phần tư của đoạn hiện tại. Với \(m\) đủ lớn, xác suất chọn pivot tốt được chặn dưới bởi một hằng số dương, có thể lấy gần \(1/2\).

Khi pivot tốt, dù thuật toán giữ phía nào, kích thước đoạn mới không vượt quá khoảng \(3m/4\). Một pivot xấu có thể chỉ loại được rất ít phần tử.

Do xác suất có pivot tốt luôn bị chặn dưới bởi hằng số, số vòng cần chờ để gặp một pivot tốt có kỳ vọng bị chặn bởi một hằng số (mô hình chờ hình học). Sau mỗi pivot tốt, kích thước đoạn giảm theo một hệ số hằng nhỏ hơn 1.

Các kích thước ở đầu mỗi giai đoạn vì thế có dạng gần:

\[
n,\quad \frac34n,\quad
\left(\frac34\right)^2n,\quad\ldots
\]

Tổng chi phí phân hoạch theo các giai đoạn có dạng cấp số nhân:

\[
cn+c\frac34n+c\left(\frac34\right)^2n+\cdots
\]

Do:

\[
\sum_{i=0}^{\infty}\left(\frac34\right)^i
=\frac{1}{1-\frac34}=4
\]

tổng kỳ vọng là \(O(n)\).

Lập luận này mang tính trực quan và dùng xác suất chờ để giải thích vì sao các lần pivot tốt xuất hiện đủ thường xuyên. Chứng minh ở phần trước dùng trực tiếp kỳ vọng kích thước đoạn tiếp theo và quy nạp, nên cho một cận đại số rõ ràng hơn.

## 8. Trường hợp xấu nhất vẫn là Θ(n²)

Quickselect ngẫu nhiên không loại bỏ khả năng chọn pivot cực đoan. Nếu mỗi vòng pivot là phần tử nhỏ nhất hoặc lớn nhất trong đoạn, phân hoạch chỉ loại được một phần tử và tiếp tục với \(m-1\) phần tử.

Chi phí khi đó là:

\[
T(n)=cn+c(n-1)+\cdots+c
\]

Suy ra:

\[
T(n)=c\frac{n(n+1)}2=\Theta(n^2)
\]

Chuỗi lựa chọn pivot như vậy có xác suất nhỏ nhưng khác 0. Vì thế, không được kết luận worst-case là \(O(n)\) chỉ vì kỳ vọng tuyến tính.

Cần phân biệt:

| Thước đo | Quickselect ngẫu nhiên |
|---|---:|
| Best-case | \(\Theta(n)\) |
| Expected-time | \(\Theta(n)\) |
| Worst-case | \(\Theta(n^2)\) |

Worst-case của một lần chạy xét lựa chọn pivot bất lợi nhất. Expected-time lấy trung bình theo các lựa chọn ngẫu nhiên của thuật toán.

## 9. Ví dụ tiến triển với một dãy nhỏ

Xét 8 khóa phân biệt và cần tìm khóa nhỏ thứ 3. Mỗi pivot có thứ hạng từ 1 đến 8 với xác suất \(1/8\).

| Hạng pivot \(J\) | Kết quả | Kích thước đoạn tiếp theo \(M'\) |
|---:|---|---:|
| 1 | Bỏ pivot, giữ bên phải | 7 |
| 2 | Bỏ pivot, giữ bên phải | 6 |
| 3 | Tìm thấy ngay | 0 |
| 4 | Giữ bên trái | 3 |
| 5 | Giữ bên trái | 4 |
| 6 | Giữ bên trái | 5 |
| 7 | Giữ bên trái | 6 |
| 8 | Giữ bên trái | 7 |

Kỳ vọng kích thước đoạn tiếp theo là:

\[
\mathbb{E}[M']
=\frac{7+6+0+3+4+5+6+7}{8}
=\frac{38}{8}=4.75
\]

Trong khi kích thước hiện tại là 8. Ta có:

\[
4.75\leq\frac34\cdot8=6
\]

Ví dụ cho thấy có một số pivot giữ lại đoạn lớn, nhưng trung bình kích thước giảm đủ mạnh. Các giá trị trong bảng là kích thước tiếp theo, chưa phải tổng thời gian; mỗi vòng còn tốn chi phí phân hoạch tuyến tính theo kích thước hiện tại.

## 10. Xử lý phần tử trùng nhau bằng phân hoạch ba vùng

Giả định khóa phân biệt giúp mô hình thứ hạng pivot đơn giản. Trong dữ liệu thực tế, có thể có nhiều phần tử bằng pivot. Nếu dùng partition hai vùng không xử lý nhóm bằng nhau rõ ràng, thuật toán có thể lặp lại không cần thiết trên các giá trị trùng.

Một cách phù hợp là phân hoạch ba vùng:

- Vùng \(L\): phần tử nhỏ hơn pivot.
- Vùng \(E\): phần tử bằng pivot.
- Vùng \(G\): phần tử lớn hơn pivot.

Gọi:

\[
\ell=|L|,\qquad e=|E|,\qquad g=|G|
\]

với:

\[
\ell+e+g=m
\]

Nếu \(k\leq\ell\), tiếp tục trong \(L\). Nếu:

\[
\ell<k\leq\ell+e
\]

thì pivot là giá trị cần tìm. Nếu \(k>\ell+e\), tiếp tục trong \(G\) với thứ hạng mới:

\[
k'=k-\ell-e
\]

Phân hoạch ba vùng vẫn tốn \(O(m)\) thời gian. Khi mọi phần tử đều bằng nhau, \(e=m\), thuật toán kết thúc sau một lượt phân hoạch thay vì lặp lại trên đoạn gần như không đổi.

Với dữ liệu có nhiều giá trị trùng, phân hoạch ba vùng giúp tránh công việc lặp lại và làm rõ điều kiện dừng.

## 11. Bộ nhớ và độ sâu đệ quy

Nếu cài Quickselect bằng vòng lặp, thuật toán có thể thực hiện partition tại chỗ và chỉ cập nhật hai biên của đoạn đang xét:

- Bộ nhớ phụ của thuật toán: \(O(1)\), không tính bộ sinh số ngẫu nhiên.
- Mảng đầu vào có thể bị thay đổi thứ tự do partition.

Nếu cài bằng đệ quy:

- Mỗi lời gọi chỉ tạo đúng một lời gọi đệ quy tiếp theo.
- Độ sâu đệ quy worst-case có thể là \(O(n)\), khi pivot liên tục ở một đầu.
- Độ sâu kỳ vọng là \(O(\log n)\): sau \(t\) vòng, từ cận co kỳ vọng ta có \(\mathbb{E}[M_t]\leq(3/4)^t n\). Vì \(M_t\) là số nguyên không âm, \(P(M_t>0)\leq\min(1,n(3/4)^t)\). Cộng các xác suất sống sót theo \(t\) cho kỳ vọng số vòng là \(O(\log n)\). Dù vậy, độ sâu worst-case của ngăn xếp vẫn là \(O(n)\).

Khi cần tránh tràn ngăn xếp, dạng lặp là lựa chọn an toàn hơn. Nếu API phải giữ nguyên mảng, cần sao chép đầu vào; chi phí sao chép là \(O(n)\) thời gian và \(O(n)\) bộ nhớ, vẫn cùng bậc với thời gian kỳ vọng của thuật toán.

## 12. Chọn pivot ngẫu nhiên so với pivot cố định

Quickselect có thể chọn pivot theo nhiều cách:

| Cách chọn pivot | Đặc điểm | Bảo đảm điển hình |
|---|---|---|
| Phần tử đầu/cuối | Đơn giản, phụ thuộc thứ tự đầu vào | Worst-case \(\Theta(n^2)\) |
| Phần tử giữa theo chỉ số | Tránh một số mẫu xấu nhưng không bảo đảm thứ hạng cân bằng | Worst-case \(\Theta(n^2)\) |
| Chọn ngẫu nhiên đều | Không phụ thuộc thứ tự đầu vào cố định | Expected \(\Theta(n)\), worst-case \(\Theta(n^2)\) |
| Median of medians | Chọn pivot có bảo đảm phân hoạch cân bằng | Worst-case \(O(n)\) |

Chọn pivot ngẫu nhiên làm cho phân tích kỳ vọng đơn giản và thường có hằng số tốt. Median of medians phức tạp hơn nhưng cung cấp bảo đảm tuyến tính worst-case trong mô hình chuẩn.

Không nên nói “pivot ở giữa mảng” là pivot có thứ hạng trung vị. Vị trí giữa theo chỉ số không đảm bảo giá trị ở giữa theo thứ tự.

## 13. Quan hệ với Quicksort

Quickselect và Quicksort dùng cùng ý tưởng phân hoạch quanh pivot:

- Quicksort đệ quy trên cả hai phía.
- Quickselect chỉ đệ quy trên một phía chứa thứ hạng cần tìm.

Vì Quicksort xử lý cả hai phía, thời gian kỳ vọng của nó là \(O(n\log n)\). Quickselect bỏ qua một phía ở mỗi vòng, nên thời gian kỳ vọng có thể là \(O(n)\).

Mô hình chi phí:

\[
T_{\text{Quicksort}}(n)
\approx cn+
T(L)+T(R)
\]

trong khi Quickselect có dạng:

\[
T_{\text{Quickselect}}(n)
\approx cn+T(M')
\]

với \(M'\) là kích thước của một phía được giữ lại. Chính việc chỉ giữ một bài toán con làm thay đổi tổng chi phí.

## 14. Cách đo thực nghiệm tiến triển

Khi kiểm tra cài đặt Quickselect, chỉ đo tổng thời gian chưa đủ để hiểu vì sao thuật toán nhanh hoặc chậm. Có thể ghi lại ở mỗi vòng:

- Kích thước đoạn trước phân hoạch \(m_i\).
- Hạng pivot trong đoạn hiện tại \(r_i\).
- Kích thước đoạn được giữ lại \(m_{i+1}\).
- Số lần so sánh và đổi chỗ trong partition.
- Số vòng phân hoạch trước khi tìm thấy kết quả.

Với mỗi lần chạy, tổng kích thước các đoạn đã phân hoạch:

\[
W=\sum_i m_i
\]

là một đại lượng gần với số thao tác tuyến tính của thuật toán. Nếu \(W\) tăng theo \(n\), dữ liệu quan sát phù hợp với hành vi tuyến tính. Nếu có nhiều lần chạy gần \(\Theta(n^2)\), cần kiểm tra bộ chọn pivot, tính ngẫu nhiên, cách phân hoạch và dữ liệu trùng.

Một thí nghiệm có thể dùng cùng một đầu vào cố định nhưng thay seed ngẫu nhiên để quan sát ảnh hưởng của pivot. Khi so sánh theo kích thước đầu vào, nên chạy nhiều lần và báo cáo trung bình, trung vị, phân vị cao cùng trường hợp lớn nhất quan sát được. Những số đo này không thay thế chứng minh expected-time hoặc worst-case.

## 15. Quy trình phân tích Quickselect

Có thể dùng quy trình sau khi phân tích một biến thể Quickselect:

1. Xác định \(n\), thứ hạng \(k\), và dữ liệu có khóa trùng hay không.
2. Xác định cách chọn pivot và phân phối của thứ hạng pivot.
3. Chứng minh mỗi vòng phân hoạch tốn \(O(m)\) với \(m\) là kích thước đoạn hiện tại.
4. Viết kích thước đoạn tiếp theo theo thứ hạng pivot và \(k\).
5. Tính hoặc chặn \(\mathbb{E}[M']\).
6. Lập bất đẳng thức kỳ vọng hoặc recurrence cho \(T(m)\).
7. Chứng minh cận kỳ vọng bằng quy nạp hoặc tổng cấp số nhân.
8. Phân tích riêng worst-case khi pivot liên tục cực đoan.
9. Tính bộ nhớ phụ, đặc biệt là độ sâu đệ quy.
10. Kiểm tra xử lý khóa trùng và điều chỉnh thứ hạng sau mỗi phân hoạch.

Kết luận phải nêu rõ kỳ vọng lấy theo ngẫu nhiên nào và mô hình chi phí nào được dùng.

## 16. Những lỗi thường gặp

**Nhầm Quickselect với Quicksort.** Quickselect chỉ xử lý một phía sau phân hoạch; Quicksort xử lý cả hai phía.

**Kết luận worst-case tuyến tính từ kỳ vọng tuyến tính.** Pivot có thể liên tục rơi vào đầu hoặc cuối, tạo tổng chi phí \(\Theta(n^2)\).

**Giả định mọi pivot đều chia đôi.** Pivot ngẫu nhiên có thể lệch mạnh; phân tích phải dùng phân phối hoặc một cận xác suất.

**Dùng kỳ vọng kích thước nhưng quên chi phí phân hoạch.** Mỗi vòng vẫn phải đọc hoặc xử lý đoạn hiện tại, tốn \(O(m)\).

**Không cập nhật thứ hạng \(k\).** Khi giữ phía phải, cần trừ số phần tử ở phía trái và pivot đã bị loại.

**Nhầm vị trí giữa với giá trị trung vị.** Chỉ số giữa không bảo đảm pivot có thứ hạng giữa.

**Bỏ qua khóa trùng.** Cần xác định rõ vùng bằng pivot và điều kiện trả kết quả; partition hai vùng có thể lặp không cần thiết.

**Nói expected-time tuyến tính đồng nghĩa mọi lần chạy đều tuyến tính.** Kỳ vọng là trung bình theo lựa chọn pivot, không phải bảo đảm cho từng seed.

**Bỏ qua bộ nhớ đệ quy.** Cài đặt đệ quy có thể sâu tuyến tính trong trường hợp xấu nhất dù thời gian kỳ vọng tuyến tính.

**Không nêu nguồn ngẫu nhiên.** Bảo đảm của pivot ngẫu nhiên trên đầu vào cố định khác với giả định đầu vào đã được xáo trộn.

## 17. Tự kiểm tra

**Câu 1.** Quickselect khác Quicksort ở bước đệ quy nào?

**Gợi ý:** Quickselect chỉ tiếp tục ở phía chứa thứ hạng cần tìm; Quicksort tiếp tục ở cả hai phía.

**Câu 2.** Nếu đoạn hiện tại có \(m\) phần tử và pivot được chọn đều, xác suất một phần tử cụ thể được chọn làm pivot là bao nhiêu?

**Gợi ý:** \(1/m\).

**Câu 3.** Với mục tiêu hạng \(k\), nếu pivot có hạng \(J<k\), kích thước bài toán con là bao nhiêu?

**Gợi ý:** \(m-J\), tức vùng bên phải pivot.

**Câu 4.** Vì sao có thể chặn \(\mathbb{E}[M']\) bởi \(3m/4\)?

**Gợi ý:** Với mỗi pivot hạng \(j\), phần được giữ lại không lớn hơn \(\max(m-j,j-1)\); lấy trung bình trên các hạng pivot đều.

**Câu 5.** Vì sao thời gian kỳ vọng của Quickselect là \(O(n)\)?

**Gợi ý:** Một vòng tốn \(O(m)\), còn kích thước đoạn tiếp theo có kỳ vọng không quá \(3m/4\); dùng quy nạp để chặn tổng kỳ vọng tuyến tính.

**Câu 6.** Quickselect ngẫu nhiên có worst-case bao nhiêu?

**Gợi ý:** \(\Theta(n^2)\), nếu mỗi pivot liên tục là phần tử nhỏ nhất hoặc lớn nhất.

**Câu 7.** Phân hoạch ba vùng xử lý khóa trùng như thế nào?

**Gợi ý:** Tách thành nhỏ hơn, bằng và lớn hơn pivot; nếu \(k\) nằm trong vùng bằng thì trả kết quả ngay.

**Câu 8.** Cài đặt lặp và đệ quy khác nhau thế nào về bộ nhớ phụ?

**Gợi ý:** Bản lặp có thể dùng \(O(1)\) bộ nhớ phụ; bản đệ quy dùng ngăn xếp có worst-case \(O(n)\).

