# Truy hồi kỳ vọng cho phân hoạch ngẫu nhiên

Trong mô-đun COMPUTER_SCIENCE_ALGORITHM_ANALYSIS, ta phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất. Nội dung còn bao gồm cận dưới, độ phức tạp, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào.

Bài học này thuộc chương **Thuật toán ngẫu nhiên**. Khi một thuật toán phân hoạch dữ liệu bằng cách chọn pivot ngẫu nhiên, kích thước các bài toán con không cố định. Vì vậy, ta không thể viết một truy hồi xác định duy nhất như trường hợp luôn chia đôi. Thay vào đó, ta điều kiện hóa theo kết quả lựa chọn ngẫu nhiên, lập truy hồi cho kỳ vọng chi phí rồi giải truy hồi đó.

Randomized Quicksort là ví dụ tiêu biểu. Với n khóa phân biệt, pivot được chọn đều từ n phần tử hiện tại. Nếu pivot có hạng k, hai vùng còn lại có kích thước k và n−1−k. Mỗi hạng có xác suất 1/n, nên kỳ vọng chi phí phải lấy trung bình qua tất cả các hạng pivot có thể.

Kết quả quan trọng là số phép so sánh kỳ vọng của Quicksort ngẫu nhiên:

\[
\mathbb E[C_n]=2(n+1)H_n-4n
\]

trong đó \(H_n=1+1/2+\cdots+1/n\) là số điều hòa. Vì \(H_n=\Theta(\log n)\), số phép so sánh kỳ vọng là \(\Theta(n\log n)\), dù worst-case vẫn là \(\Theta(n^2)\).

## 1. Thuật toán phân hoạch ngẫu nhiên

Cho mảng A gồm n khóa phân biệt. Randomized Quicksort chọn ngẫu nhiên một chỉ số trong đoạn hiện tại, dùng phần tử tại vị trí đó làm pivot, phân hoạch các phần tử còn lại thành vùng nhỏ hơn và lớn hơn pivot, rồi sắp xếp đệ quy hai vùng.

Mã giả khái quát:

~~~text
RANDOMIZED-QUICKSORT(A, low, high):
    if low >= high:
        return

    r = RANDOM-INDEX(low, high)
    swap A[r], A[high]

    p = PARTITION(A, low, high)
    RANDOMIZED-QUICKSORT(A, low, p - 1)
    RANDOMIZED-QUICKSORT(A, p + 1, high)
~~~

Giả sử RANDOM-INDEX chọn mỗi chỉ số trong đoạn với xác suất như nhau. Hàm PARTITION có chi phí tuyến tính theo độ dài đoạn và đặt pivot vào vị trí cuối cùng của nó.

### 1.1. Vì sao chọn pivot ngẫu nhiên?

Nếu luôn chọn phần tử đầu hoặc cuối làm pivot, một đầu vào có thứ tự đặc biệt có thể khiến phân hoạch liên tục lệch. Chọn ngẫu nhiên làm cho hạng pivot không phụ thuộc vào vị trí ban đầu của khóa trong mảng.

Với một đầu vào cố định có các khóa phân biệt, mỗi khóa có xác suất như nhau để trở thành pivot ở một lời gọi. Vì vậy, thứ tự đầu vào không buộc thuật toán phải luôn chọn pivot nhỏ nhất hoặc lớn nhất.

Ngẫu nhiên hóa cải thiện bảo đảm kỳ vọng, không loại bỏ mọi chuỗi lựa chọn xấu. Một lần chạy cụ thể vẫn có thể liên tục chọn pivot gần cực trị.

### 1.2. Các giả định của mô hình phân tích

Kết quả truy hồi trong bài học sử dụng các giả định:

- Có n khóa phân biệt, nên mỗi hạng pivot xác định duy nhất một khóa.
- Ở mỗi lời gọi, pivot được chọn đều từ các phần tử trong đoạn hiện tại.
- Các lựa chọn ngẫu nhiên mới được sinh độc lập với các bit ngẫu nhiên trước đó, có điều kiện theo đoạn hiện tại.
- Phân hoạch một đoạn m phần tử thực hiện đúng m−1 phép so sánh khóa với pivot.
- Chi phí ngoài phép so sánh của một lần phân hoạch là O(m), nên không làm thay đổi bậc kỳ vọng.

Nếu dữ liệu có khóa trùng, cần xác định rõ cách phân hoạch và cách xử lý vùng bằng pivot. Công thức chính xác theo hạng ở phần sau được trình bày cho khóa phân biệt.

## 2. Từ hạng pivot đến kích thước hai bài toán con

Xét một lời gọi Quicksort trên đoạn có n phần tử phân biệt. Sắp các khóa theo thứ tự giá trị tăng dần và đánh số hạng từ 0 đến n−1.

Gọi R là hạng của pivot được chọn. Vì pivot được chọn đều từ n phần tử:

\[
P(R=k)=\frac1n,\qquad 0\leq k\leq n-1
\]

Nếu R = k:

- Có k khóa nhỏ hơn pivot.
- Có n−1−k khóa lớn hơn pivot.
- Phân hoạch thực hiện n−1 phép so sánh.
- Hai lời gọi đệ quy xử lý các đoạn có kích thước k và n−1−k.

Do đó, kích thước bài toán con là biến ngẫu nhiên phụ thuộc hạng pivot.

### 2.1. Trường hợp n = 4

Bốn hạng pivot có xác suất bằng nhau:

| Hạng pivot k | Kích thước trái | Kích thước phải | Số phần tử sau phân hoạch |
|---:|---:|---:|---:|
| 0 | 0 | 3 | 3 |
| 1 | 1 | 2 | 3 |
| 2 | 2 | 1 | 3 |
| 3 | 3 | 0 | 3 |

Dù pivot luôn được chọn từ bốn phần tử, kích thước hai đoạn con có thể là (0,3), (1,2), (2,1) hoặc (3,0). Không có cơ sở để mặc định mỗi lần phân hoạch đều chia thành hai nửa.

### 2.2. Chi phí có điều kiện theo pivot

Gọi \(C_n\) là biến ngẫu nhiên biểu diễn tổng số phép so sánh của Quicksort trên n khóa. Đặt:

\[
c_n=\mathbb E[C_n]
\]

Với điều kiện R = k, số phép so sánh ở mức hiện tại là n−1. Kỳ vọng chi phí ở hai lời gọi con là \(c_k\) và \(c_{n-1-k}\), vì mỗi lời gọi tiếp tục chọn pivot ngẫu nhiên theo cùng quy tắc.

Do đó:

\[
\mathbb E[C_n\mid R=k]
=n-1+c_k+c_{n-1-k}
\]

Đây là bước quan trọng: trước hết cố định kết quả ngẫu nhiên của pivot, sau đó viết chi phí của các phần việc phát sinh.

## 3. Lập truy hồi kỳ vọng bằng kỳ vọng toàn phần

Vì R nhận mỗi giá trị k từ 0 đến n−1 với xác suất 1/n, dùng định luật kỳ vọng toàn phần:

\[
\mathbb E[C_n]
=\sum_{k=0}^{n-1}P(R=k)\mathbb E[C_n\mid R=k]
\]

Thay xác suất và chi phí có điều kiện:

\[
c_n=\frac1n\sum_{k=0}^{n-1}
(n-1+c_k+c_{n-1-k})
\]

Tách tổng:

\[
c_n=n-1+\frac1n
\sum_{k=0}^{n-1}(c_k+c_{n-1-k})
\]

Hai tổng con đối xứng. Khi k chạy từ 0 đến n−1, chỉ số n−1−k cũng chạy qua đúng các giá trị từ n−1 về 0. Vì vậy:

\[
\sum_{k=0}^{n-1}c_{n-1-k}
=\sum_{k=0}^{n-1}c_k
\]

Suy ra truy hồi kỳ vọng:

\[
\boxed{
c_n=n-1+\frac2n\sum_{k=0}^{n-1}c_k
}
\]

với điều kiện cơ sở:

\[
c_0=c_1=0
\]

Đây là truy hồi tổng tiền tố. Nó khác truy hồi chia đôi \(2c_{n/2}+\Theta(n)\), vì kích thước các bài toán con thay đổi theo hạng pivot và được lấy trung bình.

### 3.1. Truy hồi dạng tổng hai nhánh

Có thể giữ dạng chưa rút gọn:

\[
c_n=n-1+\frac1n\sum_{k=0}^{n-1}
(c_k+c_{n-1-k})
\]

Dạng này thể hiện rõ nguồn gốc xác suất: trung bình chi phí của hai lời gọi con trên mọi hạng pivot. Dạng rút gọn giúp giải truy hồi thuận tiện hơn.

### 3.2. Vì sao cộng kỳ vọng của hai lời gọi con?

Chi phí toàn bộ một lần chạy là tổng:

\[
C_n=(n-1)+C_{\mathrm{left}}+C_{\mathrm{right}}
\]

Kỳ vọng của tổng bằng tổng các kỳ vọng:

\[
\mathbb E[C_n]=(n-1)+
\mathbb E[C_{\mathrm{left}}]+
\mathbb E[C_{\mathrm{right}}]
\]

Tính tuyến tính của kỳ vọng không đòi hỏi hai chi phí đệ quy độc lập. Chúng có thể phụ thuộc vào pivot gốc thông qua kích thước đoạn con; ta đã xử lý phụ thuộc đó bằng cách điều kiện hóa theo R rồi lấy trung bình.

Điều cần đúng là khi đã biết kích thước đoạn con, quy tắc chọn pivot bên trong đoạn tiếp tục có cùng phân bố phù hợp với mô hình đã giả định.

## 4. Giải truy hồi để có công thức chính xác

Ta có:

\[
c_n=n-1+\frac2n\sum_{k=0}^{n-1}c_k
\]

với \(c_0=c_1=0\).

Nhân hai vế với n:

\[
nc_n=n(n-1)+2\sum_{k=0}^{n-1}c_k
\]

Viết truy hồi tại n−1:

\[
(n-1)c_{n-1}
=(n-1)(n-2)+2\sum_{k=0}^{n-2}c_k
\]

Lấy phương trình thứ nhất trừ phương trình thứ hai. Các tổng chung triệt tiêu, còn lại:

\[
nc_n-(n-1)c_{n-1}
=2(n-1)+2c_{n-1}
\]

Sắp xếp:

\[
nc_n=(n+1)c_{n-1}+2(n-1)
\]

Chia cho n(n+1):

\[
\frac{c_n}{n+1}
=\frac{c_{n-1}}n+
\frac{2(n-1)}{n(n+1)}
\]

Đây là dạng thuận tiện để cộng dồn.

### 4.1. Khai triển tổng

Cộng hai vế qua các chỉ số từ 2 đến n:

\[
\frac{c_n}{n+1}
=\sum_{j=2}^{n}\frac{2(j-1)}{j(j+1)}
\]

Phân tích phân thức:

\[
\frac{2(j-1)}{j(j+1)}
=-\frac2j+\frac4{j+1}
\]

Do đó:

\[
\begin{aligned}
\frac{c_n}{n+1}
&=-2\sum_{j=2}^{n}\frac1j
+4\sum_{j=2}^{n}\frac1{j+1}\\
&=-2(H_n-1)+4(H_{n+1}-H_2)
\end{aligned}
\]

Vì \(H_2=3/2\) và \(H_{n+1}=H_n+1/(n+1)\), ta rút gọn được:

\[
\frac{c_n}{n+1}=2H_n-4+\frac4{n+1}
\]

Nhân với n+1:

\[
\boxed{c_n=2(n+1)H_n-4n}
\]

Công thức đúng với n ≥ 0 nếu quy ước \(H_0=0\). Với n = 0 hoặc 1, kết quả lần lượt bằng 0.

## 5. Suy ra bậc tiệm cận

Số điều hòa thứ n là:

\[
H_n=\sum_{i=1}^{n}\frac1i
\]

Ta biết:

\[
H_n=\ln n+\gamma+O(1/n)
\]

trong đó \(\gamma\) là hằng số Euler–Mascheroni. Thay vào công thức chính xác:

\[
c_n=2(n+1)H_n-4n
\]

ta được:

\[
c_n=2n\ln n+O(n)
\]

Vì vậy:

\[
\boxed{\mathbb E[C_n]=\Theta(n\log n)}
\]

Hệ số chính của số phép so sánh kỳ vọng là khoảng \(2n\ln n\) nếu dùng logarit tự nhiên, hoặc \(2\ln 2\cdot n\log_2n\) nếu dùng log cơ số 2.

### 5.1. Kiểm tra bằng một số giá trị nhỏ

| n | \(H_n\) | \(c_n=2(n+1)H_n-4n\) | Xấp xỉ |
|---:|---:|---:|---:|
| 1 | 1 | 0 | 0 |
| 2 | 3/2 | 1 | 1 |
| 3 | 11/6 | 8/3 | 2,667 |
| 4 | 25/12 | 29/6 | 4,833 |
| 5 | 137/60 | 37/5 | 7,4 |

Số phép so sánh trong một lần chạy luôn là số nguyên, nhưng kỳ vọng có thể là số thực.

### 5.2. Vì sao kết quả không phải Θ(n)?

Mỗi mức phân hoạch có tổng chi phí tuyến tính nếu các đoạn ở mức đó phủ phần lớn phần tử. Nhưng cây đệ quy không có chiều cao hằng số. Kỳ vọng số mức có bậc logarithm, và tổng công việc tích lũy tạo thành n log n.

Không cần mọi nhánh đều cân bằng để có kết quả này. Truy hồi lấy trung bình qua mọi hạng pivot và đã tính cả những phân hoạch lệch.

## 6. Cách nhìn bằng xác suất một cặp khóa được so sánh

Có một cách khác để hiểu kết quả kỳ vọng. Xét hai khóa có hạng i và j, với i < j trong thứ tự tăng dần.

Hai khóa được so sánh với nhau khi phần tử đầu tiên được chọn làm pivot trong đoạn hạng từ i đến j là một trong hai khóa ở hai đầu. Nếu một khóa nằm giữa i và j được chọn trước, hai khóa sẽ đi vào hai vùng đệ quy khác nhau và không được so sánh trực tiếp.

Có j−i+1 khóa trong đoạn đó. Mỗi khóa có xác suất như nhau trở thành pivot đầu tiên, nên:

\[
P(\text{i và j được so sánh})
=\frac2{j-i+1}
\]

Gọi \(I_{ij}\) là chỉ báo hai khóa i và j được so sánh. Tổng số phép so sánh:

\[
C_n=\sum_{1\leq i<j\leq n}I_{ij}
\]

Dùng tính tuyến tính của kỳ vọng:

\[
\mathbb E[C_n]
=\sum_{1\leq i<j\leq n}
\frac2{j-i+1}
\]

Tổng này rút gọn thành:

\[
\mathbb E[C_n]=2(n+1)H_n-4n
\]

Kết quả trùng với truy hồi kỳ vọng.

### 6.1. Vì sao không cần các chỉ báo độc lập?

Các sự kiện “cặp i,j được so sánh” và “cặp r,s được so sánh” có thể phụ thuộc vì cùng chịu ảnh hưởng của các pivot. Tuy nhiên, để tính kỳ vọng tổng số phép so sánh, ta chỉ cần xác suất biên của từng cặp và tính tuyến tính của kỳ vọng.

Không cần giả định các chỉ báo \(I_{ij}\) độc lập. Nếu muốn tính phương sai của tổng số phép so sánh hoặc xác suất vượt một ngưỡng, khi đó quan hệ phụ thuộc giữa các chỉ báo trở nên quan trọng.

## 7. Truy hồi kỳ vọng tổng quát cho phân hoạch ngẫu nhiên

Ý tưởng không chỉ áp dụng cho Quicksort. Giả sử một thuật toán xử lý bài toán kích thước n bằng cách:

1. Trả chi phí c(n) ở bước hiện tại.
2. Sinh ra các bài toán con có kích thước ngẫu nhiên \(S_1,\ldots,S_r\).
3. Giải từng bài toán con bằng cùng một thuật toán.

Nếu \(T(n)\) là biến ngẫu nhiên biểu diễn chi phí, truy hồi kỳ vọng có dạng:

\[
\mathbb E[T(n)]
=c(n)+\mathbb E\left[
\sum_{i=1}^{r}T(S_i)
\right]
\]

Dùng tính tuyến tính:

\[
\mathbb E[T(n)]
=c(n)+\sum_{i=1}^{r}\mathbb E[T(S_i)]
\]

Nếu kích thước \(S_i\) nhận giá trị k với xác suất \(p_{i,k}\), ta có:

\[
\mathbb E[T(S_i)]
=\sum_k p_{i,k}\,\mathbb E[T(k)]
\]

Do đó truy hồi kỳ vọng có thể viết thành tổng có trọng số theo phân bố kích thước bài toán con.

### 7.1. Trường hợp phân hoạch thành hai phần

Nếu một pivot ngẫu nhiên tạo hai vùng có kích thước K và n−1−K, với K có phân bố \(p_k\), thì:

\[
t_n=c(n)+
\sum_{k=0}^{n-1}p_k(t_k+t_{n-1-k})
\]

Trong Quicksort chọn pivot đều, \(p_k=1/n\) và c(n)=n−1 phép so sánh. Nếu thuật toán chọn pivot theo một phân bố khác, các trọng số thay đổi và truy hồi cũng thay đổi.

### 7.2. Pivot lấy mẫu

Một số biến thể chọn pivot bằng cách lấy mẫu vài phần tử rồi chọn trung vị của mẫu. Khi đó pivot có xu hướng gần trung vị hơn so với chọn một phần tử đơn lẻ.

Ta vẫn lập truy hồi bằng cách tìm phân bố hạng pivot:

\[
p_k=P(\text{pivot có hạng }k)
\]

Sau đó:

\[
t_n=c(n)+\sum_kp_k(t_k+t_{n-1-k})
\]

Điểm khó chuyển sang phần tính xác suất \(p_k\), chứ cấu trúc truy hồi kỳ vọng vẫn giữ nguyên.

### 7.3. Nhiều bài toán con hoặc số bài toán con ngẫu nhiên

Nếu số bài toán con cũng là biến ngẫu nhiên, có thể viết tổng qua tất cả bài toán con phát sinh. Khi số lượng không cố định nhưng chi phí không âm và kỳ vọng hữu hạn, cần bảo đảm phép đổi thứ tự tổng và kỳ vọng hợp lệ.

Trong nhiều thuật toán đệ quy hữu hạn, ta có thể điều kiện hóa theo toàn bộ kết quả phân hoạch ở nút hiện tại, cộng chi phí có điều kiện của các lời gọi con, rồi lấy kỳ vọng theo kết quả đó.

## 8. Kỳ vọng, worst-case và xác suất cao là ba kết luận khác nhau

Với Quicksort ngẫu nhiên trên n khóa phân biệt:

- Best-case: \(\Theta(n\log n)\) nếu các phân hoạch cân bằng.
- Expected comparisons: \(\Theta(n\log n)\).
- Worst-case theo một chuỗi pivot: \(\Theta(n^2)\).

Kết quả kỳ vọng được tính theo các lựa chọn pivot ngẫu nhiên, với đầu vào cố định bất kỳ có khóa phân biệt. Nó không có nghĩa mọi lần chạy đều thực hiện O(n log n) phép so sánh.

### 8.1. Một chuỗi pivot xấu vẫn có xác suất dương

Nếu pivot liên tục là phần tử nhỏ nhất hoặc lớn nhất của đoạn, truy hồi của lần chạy đó là:

\[
T(n)=T(n-1)+\Theta(n)
\]

và tổng chi phí là Θ(n²). Xác suất chuỗi cực đoan cụ thể có thể rất nhỏ, nhưng không bằng 0 trong mô hình chọn đều.

### 8.2. Kỳ vọng không tự cho cận high-probability

Từ \(\mathbb E[C_n]=O(n\log n)\) không thể tự động kết luận rằng:

\[
P(C_n\leq K n\log n)\geq 1-\delta
\]

với mọi K, δ tùy ý. Muốn có cận xác suất cao, cần thêm phân tích xác suất như Markov, Chernoff, martingale hoặc một lập luận phù hợp với cấu trúc Quicksort.

Markov cho một cận đơn giản vì C_n không âm:

\[
P(C_n\geq a)\leq\frac{\mathbb E[C_n]}a
\]

Cận này thường lỏng. Những cận đuôi tốt hơn cần thêm thông tin về phân bố hoặc cấu trúc phụ thuộc.

### 8.3. Bảo đảm cho đầu vào cố định và đầu vào ngẫu nhiên

Phân tích randomized Quicksort thường cố định mảng đầu vào rồi lấy kỳ vọng theo lựa chọn pivot. Đây là bảo đảm theo thuật toán ngẫu nhiên.

Một mô hình khác là thuật toán xác định chạy trên một hoán vị đầu vào ngẫu nhiên. Hai cách có thể tương đương về phân bố số phép so sánh trong những điều kiện nhất định, nhưng cần nêu rõ nguồn ngẫu nhiên. Không nên lẫn “đầu vào ngẫu nhiên” với “thuật toán ngẫu nhiên”.

## 9. Khóa trùng và giới hạn của truy hồi theo hạng

Công thức ở các phần trước giả định mọi khóa phân biệt. Khi có khóa trùng, nhiều phần tử có cùng giá trị và quy tắc phân hoạch quyết định chúng được đặt vào vùng nào.

Nếu dùng phân hoạch hai phía và mọi phần tử bằng pivot bị đưa về một phía, dữ liệu toàn phần tử bằng nhau có thể tạo ra vùng con kích thước n−1 lặp lại. Khi đó, ngẫu nhiên hóa chỉ số pivot không giúp nhiều vì mọi phần tử đều có cùng khóa.

### 9.1. Phân hoạch ba vùng

Phân hoạch ba vùng chia mảng thành:

- Các phần tử nhỏ hơn pivot.
- Các phần tử bằng pivot.
- Các phần tử lớn hơn pivot.

Chỉ hai vùng nhỏ hơn và lớn hơn được xử lý đệ quy. Nếu mọi phần tử bằng pivot, một lượt quét Θ(n) gom toàn bộ vào vùng giữa và không có lời gọi con.

### 9.2. Truy hồi phải phản ánh số lượng từng nhóm

Với khóa trùng, kích thước vùng trái, giữa và phải phụ thuộc phân bố giá trị trong đoạn và pivot. Nếu L, EQUAL, R là các kích thước ngẫu nhiên:

\[
L+EQUAL+R=n
\]

Truy hồi chi phí kỳ vọng có dạng:

\[
t_n=c(n)+
\mathbb E[t_L+t_R]
\]

Vùng bằng pivot không được gọi đệ quy nên không có hạng \(t_{EQUAL}\). Để giải truy hồi, cần mô hình phân bố L và R phù hợp với cách chọn pivot và dữ liệu đầu vào.

Không được áp dụng máy móc công thức \(2(n+1)H_n-4n\) cho mọi mảng có khóa trùng. Công thức chính xác đó được suy ra từ hạng pivot duy nhất của n khóa phân biệt và phân hoạch hai vùng.

## 10. Bộ nhớ ngăn xếp và độ sâu đệ quy kỳ vọng

Truy hồi thời gian không tự mô tả đầy đủ bộ nhớ. Quicksort dùng stack lời gọi đệ quy để lưu các đoạn đang chờ xử lý.

Nếu các phân hoạch cân bằng, độ sâu stack là O(log n). Với pivot ngẫu nhiên, độ sâu kỳ vọng có bậc O(log n), nhưng một chuỗi pivot lệch vẫn có thể tạo độ sâu O(n).

Có thể giới hạn stack bằng cách luôn đệ quy trên vùng nhỏ hơn và dùng vòng lặp để xử lý vùng lớn hơn. Cách này bảo đảm độ sâu stack O(log n) ngay cả khi phân hoạch lệch, nhưng không làm giảm worst-case thời gian Θ(n²).

### 10.1. Phân biệt bộ nhớ dữ liệu và bộ nhớ đệ quy

- Mảng được phân hoạch tại chỗ: phần dữ liệu chính không cần hai mảng con mới.
- Biến tạm và chỉ số phân hoạch: O(1) cho mỗi lời gọi.
- Stack đệ quy: phụ thuộc chiều cao cây phân hoạch.
- Nếu sao chép mỗi vùng con thành mảng mới: có thể phát sinh bộ nhớ bổ sung lớn hơn, tùy cách cài đặt.

Khi báo cáo độ phức tạp không gian, cần nói rõ đang tính bộ nhớ phụ của thuật toán tại chỗ hay cả vùng đệm được cấp phát để sao chép.

## 11. Quy trình lập và giải truy hồi kỳ vọng

Khi một thuật toán phân hoạch ngẫu nhiên, hãy làm theo các bước:

1. **Định nghĩa biến chi phí:** số phép so sánh, số lần đổi chỗ, thời gian hoặc số bước.
2. **Xác định trạng thái hiện tại:** thường là kích thước n và các thuộc tính liên quan.
3. **Xác định lựa chọn ngẫu nhiên:** pivot, mẫu, bucket hoặc nhánh.
4. **Tìm phân bố kết quả:** tính xác suất mỗi hạng hoặc mỗi kích thước bài toán con.
5. **Điều kiện hóa:** viết chi phí khi đã biết kết quả lựa chọn ở nút hiện tại.
6. **Cộng chi phí con:** dùng tổng chi phí của các lời gọi đệ quy.
7. **Lấy kỳ vọng toàn phần:** trung bình theo phân bố kết quả ngẫu nhiên.
8. **Rút gọn truy hồi:** tận dụng đối xứng hoặc tổng tiền tố nếu có.
9. **Giải truy hồi:** dùng biến đổi đại số, tổng điều hòa, cây đệ quy hoặc phương pháp thay thế.
10. **Kiểm tra điều kiện cơ sở:** xử lý n = 0, n = 1 và các đoạn nhỏ.
11. **Đối chiếu bậc tiệm cận:** dùng tổng, tích phân hoặc xấp xỉ phù hợp.
12. **Tách expected và worst-case:** ghi rõ biến ngẫu nhiên nằm ở đầu vào hay trong thuật toán.

### 11.1. Mẫu công thức cho hai nhánh

Nếu pivot tạo ra kích thước trái K và phải n−1−K, với xác suất \(p_k=P(K=k)\), và chi phí hiện tại là c(n), hãy bắt đầu từ:

\[
t_n=c(n)+
\sum_{k=0}^{n-1}p_k(t_k+t_{n-1-k})
\]

Sau đó mới thay phân bố cụ thể. Cách này tránh lỗi giả định hai nhánh luôn bằng nhau.

## 12. Những lỗi thường gặp

**Viết truy hồi chia đôi cho pivot ngẫu nhiên.** Pivot ngẫu nhiên có thể có mọi hạng; phải lấy trung bình qua kích thước bài toán con.

**Quên xác suất 1/n của từng hạng pivot.** Nếu chọn đều từ n khóa phân biệt, mỗi hạng có xác suất 1/n.

**Cộng hai lời gọi con nhưng bỏ chi phí phân hoạch.** Mỗi lần phân hoạch vẫn cần Θ(n) công việc, cụ thể n−1 phép so sánh trong mô hình chuẩn.

**Nhân kỳ vọng hai nhánh như thể chúng độc lập.** Truy hồi chỉ cần cộng chi phí và lấy kỳ vọng; tính tuyến tính không yêu cầu hai nhánh độc lập.

**Dùng công thức chính xác cho khóa trùng.** Công thức harmonic chuẩn giả định khóa phân biệt và phân hoạch hai vùng.

**Đồng nhất expected với worst-case.** Kỳ vọng Θ(n log n) không loại bỏ một lần chạy Θ(n²).

**Cho rằng pivot ngẫu nhiên làm mọi phân hoạch cân bằng.** Pivot có hạng đều; phân hoạch rất lệch vẫn có thể xảy ra.

**Quên điều kiện hóa theo pivot.** Truy hồi đúng bắt đầu từ chi phí có điều kiện khi hạng pivot đã biết, rồi lấy kỳ vọng toàn phần.

**Dùng O(n²) như kỳ vọng chỉ vì worst-case là O(n²).** Cận kỳ vọng cần giải truy hồi xác suất, không lấy trực tiếp cận xấu nhất làm kết quả trung bình.

**Bỏ qua nguồn ngẫu nhiên.** Phải nói rõ đang lấy kỳ vọng theo pivot ngẫu nhiên trên đầu vào cố định hay theo đầu vào ngẫu nhiên.

**Dùng cận kỳ vọng để kết luận xác suất cao.** Muốn có high-probability cần thêm một bất đẳng thức và giả định phù hợp.

## 13. Bài tập tự kiểm tra

**Bài 1.** Trong một đoạn có n khóa phân biệt, nếu pivot được chọn đều, xác suất pivot có hạng k (đánh số từ 0) là bao nhiêu?

**Bài 2.** Nếu pivot có hạng k, kích thước hai đoạn con của Quicksort là bao nhiêu?

**Bài 3.** Viết truy hồi kỳ vọng số phép so sánh của randomized Quicksort với khóa phân biệt.

**Bài 4.** Vì sao tổng hai hạng kỳ vọng của các đoạn con có thể rút gọn thành hai lần tổng tiền tố?

**Bài 5.** Với điều kiện cơ sở c0 = c1 = 0, công thức chính xác cho c_n là gì?

**Bài 6.** Số phép so sánh kỳ vọng có bậc tiệm cận nào?

**Bài 7.** Vì sao một lần chạy cụ thể vẫn có thể tốn Θ(n²) dù kỳ vọng là Θ(n log n)?

**Bài 8.** Tính c4 từ công thức harmonic. Kết quả có phải số nguyên không?

**Bài 9.** Vì sao tính tuyến tính của kỳ vọng cho phép cộng chi phí hai nhánh mà không cần độc lập?

**Bài 10.** Với phân hoạch ba vùng và khóa trùng, truy hồi cần thay đổi như thế nào?

**Bài 11.** Phân biệt kỳ vọng theo pivot ngẫu nhiên với đầu vào là hoán vị ngẫu nhiên.

**Bài 12.** Làm thế nào giới hạn stack Quicksort xuống O(log n) ngay cả khi phân hoạch lệch?

### Gợi ý đáp án

1. \(1/n\), vì mọi khóa đều có xác suất như nhau được chọn làm pivot.
2. k và n−1−k.
3. \(c_n=n-1+\frac1n\sum_{k=0}^{n-1}(c_k+c_{n-1-k})\), hay \(c_n=n-1+\frac2n\sum_{k=0}^{n-1}c_k\).
4. Khi k chạy từ 0 đến n−1, chỉ số n−1−k cũng chạy qua đúng tập chỉ số đó theo thứ tự ngược.
5. \(c_n=2(n+1)H_n-4n\).
6. \(\Theta(n\log n)\), vì \(H_n=\Theta(\log n)\).
7. Chuỗi pivot liên tục gần cực trị có xác suất dương và tạo truy hồi \(T(n)=T(n-1)+\Theta(n)\).
8. \(c_4=2\cdot5\cdot25/12-16=29/6\), là số thực vì đây là kỳ vọng; mỗi lần chạy có số so sánh nguyên.
9. Kỳ vọng tuyến tính qua phép cộng với các biến có kỳ vọng hữu hạn, không cần giả định độc lập.
10. Dùng kích thước ngẫu nhiên L và R của vùng nhỏ hơn/lớn hơn; vùng bằng pivot không đệ quy, nên \(t_n=c(n)+\mathbb E[t_L+t_R]\).
11. Mô hình thứ nhất cố định đầu vào và lấy ngẫu nhiên ở lựa chọn pivot; mô hình thứ hai cố định thuật toán và lấy ngẫu nhiên ở thứ tự đầu vào.
12. Luôn gọi đệ quy trên vùng nhỏ hơn và xử lý vùng lớn hơn bằng vòng lặp.

## Kết luận

Truy hồi kỳ vọng của phân hoạch ngẫu nhiên được lập bằng cách điều kiện hóa theo kết quả lựa chọn ở nút hiện tại. Với randomized Quicksort trên n khóa phân biệt, pivot có hạng k với xác suất 1/n và tạo hai đoạn con kích thước k, n−1−k. Vì thế:

\[
c_n=n-1+\frac2n\sum_{k=0}^{n-1}c_k
\]

Giải truy hồi với \(c_0=c_1=0\) cho:

\[
c_n=2(n+1)H_n-4n=\Theta(n\log n)
\]

Kết quả kỳ vọng này đúng với đầu vào cố định có khóa phân biệt khi pivot được chọn đều trong mỗi đoạn. Worst-case của một chuỗi pivot vẫn là Θ(n²). Khi có khóa trùng hoặc cách phân hoạch khác, phải lập lại phân bố kích thước vùng con và truy hồi tương ứng; không áp dụng máy móc công thức harmonic chuẩn.
