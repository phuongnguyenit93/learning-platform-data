# Phân tích quicksort ngẫu nhiên bằng số cặp phần tử được so sánh

Quicksort ngẫu nhiên chọn pivot bằng một lựa chọn ngẫu nhiên trong đoạn đang sắp xếp, phân hoạch các phần tử nhỏ hơn và lớn hơn pivot, rồi đệ quy xử lý hai phía. Số phép so sánh thay đổi theo các pivot được chọn, nên đây là một đại lượng ngẫu nhiên ngay cả khi đầu vào đã cố định.

Một cách phân tích chính xác là xét từng cặp khóa. Với các khóa phân biệt được sắp theo thứ tự \(z_1<z_2<\cdots<z_n\), cặp \((z_i,z_j)\) được so sánh khi một trong hai đầu mút trở thành pivot đầu tiên được chọn trong đoạn khóa từ \(z_i\) đến \(z_j\). Vì pivot được chọn đều, xác suất cặp này được so sánh là:

\[
\Pr[I_{ij}=1]=\frac{2}{j-i+1}.
\]

Dùng biến chỉ báo và tính tuyến tính của kỳ vọng, ta thu được số phép so sánh kỳ vọng chính xác:

\[
\boxed{\mathbb{E}[C_n]=2(n+1)H_n-4n=\Theta(n\log n),}
\]

trong đó \(H_n=1+\frac12+\cdots+\frac1n\) là số điều hòa. Bài học này xây dựng kết quả theo từng cặp, giải thích các giả định, đưa ra ví dụ, mã đếm phép so sánh và phân biệt chi phí kỳ vọng với trường hợp xấu nhất.

## 1. Quicksort ngẫu nhiên hoạt động như thế nào?

Quicksort sắp xếp một đoạn mảng bằng cách chọn một phần tử làm **pivot**, phân hoạch các phần tử còn lại thành các nhóm theo quan hệ với pivot, rồi đệ quy sắp xếp các nhóm.

Trong Quicksort ngẫu nhiên, pivot được chọn đều từ các vị trí của đoạn hiện tại. Sau khi phân hoạch, pivot nằm ở vị trí cuối cùng của nó trong mảng đã sắp xếp; thuật toán tiếp tục trên đoạn bên trái và bên phải.

Mô tả tổng quát:

1. Nếu đoạn có không quá một phần tử, trả về vì đoạn đã được sắp xếp.
2. Chọn ngẫu nhiên một vị trí trong đoạn và lấy phần tử tại đó làm pivot.
3. Phân hoạch đoạn theo pivot.
4. Đệ quy sắp xếp hai đoạn con nằm hai phía pivot.

Mỗi lần phân hoạch một đoạn có \(m\) phần tử, pivot được so sánh với các phần tử còn lại, thường là \(m-1\) phép so sánh khóa. Tổng số phép so sánh phụ thuộc vào kích thước các đoạn con, mà kích thước này phụ thuộc vào pivot ngẫu nhiên.

## 2. Mô hình và giả định phân tích

Gọi các khóa phân biệt trong đầu vào theo thứ tự tăng dần là:

\[
z_1<z_2<\cdots<z_n.
\]

Ta dùng các giả định sau:

- Mọi khóa đều phân biệt.
- Ở mỗi lời gọi đệ quy, pivot được chọn đồng đều trong đoạn hiện tại.
- Việc chọn pivot ở các đoạn con tiếp tục tuân theo quy tắc ngẫu nhiên đều.
- Mỗi phần tử trong đoạn được so sánh với pivot đúng một lần trong bước phân hoạch.
- Chỉ đếm phép so sánh giữa các khóa; bỏ qua chi phí hằng số của chọn pivot và cập nhật chỉ số.

Trong bài này, mô hình được hiểu trực tiếp là mỗi lời gọi đệ quy tự chọn một vị trí đồng đều trong đoạn hiện tại. Đây cũng là cách chọn pivot được sử dụng trong mã minh họa ở phần sau.

Kết quả kỳ vọng dưới đây đúng cho mỗi đầu vào cố định gồm \(n\) khóa phân biệt. Không cần giả định đầu vào ban đầu đã được sinh ngẫu nhiên.

## 3. Biến chỉ báo cho từng cặp khóa

Với mỗi cặp chỉ số \(i<j\), định nghĩa biến chỉ báo:

\[
I_{ij}=
\begin{cases}
1,&\text{nếu }z_i\text{ và }z_j\text{ được so sánh},\\
0,&\text{nếu chúng không được so sánh}.
\end{cases}
\]

Tổng số phép so sánh của Quicksort là tổng các biến chỉ báo trên mọi cặp:

\[
\boxed{
C_n=\sum_{1\le i<j\le n}I_{ij}.
}
\]

Lý do là với các khóa phân biệt, mỗi phép so sánh trong bước phân hoạch là phép so sánh giữa pivot và một khóa khác. Một cặp khóa có thể được so sánh nhiều nhất một lần: sau khi một trong hai trở thành pivot, chúng hoặc được so sánh với nhau, hoặc bị tách vào hai đoạn con khác nhau và không còn gặp lại nhau.

Vì vậy, thay vì phân tích toàn bộ cây đệ quy trong từng lần chạy, ta chỉ cần tìm xác suất mỗi cặp được so sánh rồi cộng các xác suất đó.

## 4. Khi nào hai khóa được so sánh?

Xét cặp \(z_i,z_j\), với \(i<j\). Các khóa có thứ hạng nằm giữa hai đầu mút tạo thành đoạn:

\[
S_{ij}=\{z_i,z_{i+1},\ldots,z_j\}.
\]

Đoạn này có:

\[
|S_{ij}|=j-i+1
\]

phần tử.

Hãy xét pivot đầu tiên được chọn trong số các khóa thuộc \(S_{ij}\). Trước thời điểm đó, các pivot nằm ngoài đoạn thứ hạng này không thể tách \(z_i\) và \(z_j\) ra hai đoạn con: cả hai vẫn nằm cùng một đoạn con và tiếp tục được xử lý cùng nhau.

Khi một khóa trong \(S_{ij}\) lần đầu được chọn làm pivot, có hai trường hợp:

- Nếu pivot là \(z_i\) hoặc \(z_j\), pivot được so sánh với khóa còn lại trong bước phân hoạch. Do đó cặp được so sánh.
- Nếu pivot là một khóa nằm giữa \(z_i\) và \(z_j\), hai đầu mút nằm ở hai phía khác nhau của pivot. Chúng đi vào hai đoạn con riêng và sẽ không được so sánh với nhau nữa.

Do đó:

\[
I_{ij}=1
\quad\Longleftrightarrow\quad
\text{pivot đầu tiên trong }S_{ij}\text{ là }z_i\text{ hoặc }z_j.
\]

Đây là quan sát quyết định của phép phân tích theo cặp.

## 5. Xác suất một cặp được so sánh

Vì pivot được chọn đồng đều, phần tử đầu tiên được chọn trong tập \(S_{ij}\) có xác suất như nhau cho mỗi khóa. Tập có \(j-i+1\) phần tử và có đúng hai đầu mút \(z_i,z_j\) làm cặp cần xét.

Vì thế:

\[
\boxed{
\Pr[I_{ij}=1]
=
\frac{2}{j-i+1}.
}
\]

Theo định nghĩa biến chỉ báo:

\[
\mathbb{E}[I_{ij}]
=
1\cdot\Pr[I_{ij}=1]
+
0\cdot\Pr[I_{ij}=0].
\]

Suy ra:

\[
\boxed{
\mathbb{E}[I_{ij}]
=
\frac{2}{j-i+1}.
}
\]

Xác suất chỉ phụ thuộc vào khoảng cách thứ hạng \(j-i\), không phụ thuộc giá trị cụ thể của hai khóa. Hai khóa đứng cạnh nhau có xác suất được so sánh bằng 1; hai khóa cách xa nhau hơn có xác suất nhỏ hơn.

## 6. Cộng kỳ vọng trên tất cả các cặp

Ta đã biểu diễn tổng số phép so sánh:

\[
C_n=\sum_{1\le i<j\le n}I_{ij}.
\]

Theo tính tuyến tính của kỳ vọng:

\[
\begin{aligned}
\mathbb{E}[C_n]
&=
\mathbb{E}\left[
\sum_{1\le i<j\le n}I_{ij}
\right]\\
&=
\sum_{1\le i<j\le n}\mathbb{E}[I_{ij}]\\
&=
\sum_{1\le i<j\le n}
\frac{2}{j-i+1}.
\end{aligned}
\]

Tính tuyến tính của kỳ vọng không yêu cầu các biến chỉ báo độc lập. Các sự kiện so sánh giữa các cặp có thể phụ thuộc nhau, nhưng ta vẫn được phép cộng kỳ vọng riêng của từng biến.

Để tính tổng, nhóm các cặp theo khoảng cách thứ hạng:

\[
d=j-i.
\]

Với một khoảng cách \(d\), có \(n-d\) cặp thỏa \(j-i=d\), và mỗi cặp có xác suất được so sánh bằng \(2/(d+1)\). Do đó:

\[
\mathbb{E}[C_n]
=
\sum_{d=1}^{n-1}
(n-d)\frac{2}{d+1}.
\]

## 7. Biến đổi tổng thành số điều hòa

Đặt \(k=d+1\). Khi \(d\) chạy từ 1 đến \(n-1\), \(k\) chạy từ 2 đến \(n\):

\[
\begin{aligned}
\mathbb{E}[C_n]
&=
2\sum_{k=2}^{n}\frac{n+1-k}{k}\\
&=
2\sum_{k=2}^{n}
\left(\frac{n+1}{k}-1\right)\\
&=
2\left(
(n+1)\sum_{k=2}^{n}\frac1k
-(n-1)
\right).
\end{aligned}
\]

Định nghĩa số điều hòa:

\[
H_n=\sum_{k=1}^{n}\frac1k,
\qquad H_0=0.
\]

Ta có:

\[
\sum_{k=2}^{n}\frac1k=H_n-1.
\]

Thay vào:

\[
\begin{aligned}
\mathbb{E}[C_n]
&=
2\left((n+1)(H_n-1)-(n-1)\right)\\
&=
2(n+1)H_n-4n.
\end{aligned}
\]

Vậy công thức chính xác là:

\[
\boxed{
\mathbb{E}[C_n]=2(n+1)H_n-4n.
}
\]

Công thức cũng cho kết quả 0 khi \(n=0\) hoặc \(n=1\), vì không có cặp khóa nào cần so sánh.

## 8. Suy ra bậc tăng trưởng Θ(n log n)

Số điều hòa có xấp xỉ:

\[
H_n=\ln n+\gamma+O(1/n),
\]

trong đó \(\gamma\) là hằng số Euler–Mascheroni. Do đó:

\[
\begin{aligned}
\mathbb{E}[C_n]
&=2(n+1)H_n-4n\\
&=2n\ln n+O(n).
\end{aligned}
\]

Suy ra:

\[
\boxed{
\mathbb{E}[C_n]=\Theta(n\log n).
}
\]

Cơ số logarit không ảnh hưởng bậc tiệm cận. Kết quả cho biết với mọi đầu vào cố định gồm các khóa phân biệt, nếu pivot được chọn đều, số phép so sánh kỳ vọng tăng theo \(n\log n\).

Đây là cận kỳ vọng theo lựa chọn ngẫu nhiên của thuật toán. Nó không khẳng định mọi lần chạy đều thực hiện \(O(n\log n)\) phép so sánh.

## 9. Ví dụ tính trực tiếp với bốn khóa

Xét bốn khóa:

\[
z_1<z_2<z_3<z_4.
\]

Có sáu cặp khóa. Ta nhóm theo khoảng cách:

| Cặp | Khoảng cách \(j-i\) | Xác suất được so sánh |
|---|---:|---:|
| \((z_1,z_2)\) | 1 | \(2/2=1\) |
| \((z_2,z_3)\) | 1 | \(2/2=1\) |
| \((z_3,z_4)\) | 1 | \(2/2=1\) |
| \((z_1,z_3)\) | 2 | \(2/3\) |
| \((z_2,z_4)\) | 2 | \(2/3\) |
| \((z_1,z_4)\) | 3 | \(2/4=1/2\) |

Kỳ vọng tổng số phép so sánh:

\[
\begin{aligned}
\mathbb{E}[C_4]
&=1+1+1+\frac23+\frac23+\frac12\\
&=3+\frac43+\frac12\\
&=\frac{29}{6}.
\end{aligned}
\]

Kiểm tra bằng công thức số điều hòa:

\[
H_4=1+\frac12+\frac13+\frac14=\frac{25}{12}.
\]

\[
\begin{aligned}
\mathbb{E}[C_4]
&=2(4+1)H_4-4\cdot4\\
&=10\cdot\frac{25}{12}-16\\
&=\frac{29}{6}.
\end{aligned}
\]

Hai cách tính cho cùng kết quả.

## 10. Vì sao cặp kề nhau luôn được so sánh?

Nếu \(j=i+1\), tập:

\[
S_{i,i+1}=\{z_i,z_{i+1}\}
\]

chỉ có hai phần tử. Phần tử đầu tiên được chọn làm pivot trong tập này chắc chắn là một trong hai đầu mút. Khi một đầu mút được chọn làm pivot, đầu mút còn lại nằm trong đoạn được phân hoạch và được so sánh với pivot.

Do đó:

\[
\Pr[I_{i,i+1}=1]=\frac22=1.
\]

Với \(n\) khóa phân biệt, có \(n-1\) cặp kề nhau theo thứ hạng và tất cả đều được so sánh. Đây là một cận dưới trực tiếp cho số phép so sánh:

\[
C_n\ge n-1.
\]

Tuy nhiên, cận này chưa đủ để mô tả tốc độ tăng kỳ vọng. Các cặp cách xa nhau cũng có xác suất dương được so sánh; tổng đóng góp của chúng tạo ra nhân tử logarit.

## 11. Đối chiếu bằng hệ thức truy hồi

Có thể kiểm tra kết quả bằng cách phân tích theo pivot đầu tiên.

Giả sử pivot đầu tiên có thứ hạng \(k+1\), với \(k\) phần tử nhỏ hơn và \(n-1-k\) phần tử lớn hơn. Pivot được chọn đều nên mỗi \(k\in\{0,\ldots,n-1\}\) có xác suất \(1/n\).

Bước phân hoạch thực hiện \(n-1\) phép so sánh. Sau đó hai đoạn con được sắp xếp độc lập về mặt công việc, có kích thước \(k\) và \(n-1-k\). Gọi \(C_n\) là số phép so sánh và \(E_n=\mathbb{E}[C_n]\). Ta có:

\[
E_0=E_1=0
\]

và với \(n\ge2\):

\[
\boxed{
E_n
=
n-1+
\frac1n\sum_{k=0}^{n-1}
(E_k+E_{n-1-k}).
}
\]

Do tổng hai vế đối xứng:

\[
E_n
=
n-1+\frac2n\sum_{k=0}^{n-1}E_k.
\]

Giải hệ thức này cũng dẫn đến:

\[
E_n=2(n+1)H_n-4n.
\]

Phân tích bằng cặp chỉ báo có ưu điểm là cho thấy xác suất của từng cặp và không cần giải truy hồi. Hệ thức truy hồi lại hữu ích khi muốn liên hệ trực tiếp với cấu trúc đệ quy của Quicksort.

## 12. Cài đặt Quicksort ngẫu nhiên và đếm phép so sánh

Đoạn mã sau chọn pivot ngẫu nhiên trong từng đoạn, đưa pivot về cuối đoạn rồi dùng phân hoạch kiểu Lomuto. Biến comparisons đếm mỗi phép so sánh khóa giữa phần tử đang xét và pivot.

~~~python
import random


def randomized_quicksort(values, rng=None):
    if rng is None:
        rng = random.Random()

    a = list(values)
    comparisons = 0

    def sort(lo, hi):
        nonlocal comparisons

        if lo >= hi:
            return

        pivot_index = rng.randrange(lo, hi + 1)
        a[pivot_index], a[hi] = a[hi], a[pivot_index]
        pivot = a[hi]

        boundary = lo

        for j in range(lo, hi):
            comparisons += 1
            if a[j] < pivot:
                a[boundary], a[j] = a[j], a[boundary]
                boundary += 1

        a[boundary], a[hi] = a[hi], a[boundary]

        sort(lo, boundary - 1)
        sort(boundary + 1, hi)

    sort(0, len(a) - 1)
    return a, comparisons
~~~

Với các khóa phân biệt, mỗi vòng phân hoạch trên đoạn có \(m\) phần tử thực hiện đúng \(m-1\) phép so sánh khóa. Tổng số phép so sánh của một lần chạy chính là giá trị \(C_n\) trong mô hình.

Có thể chạy nhiều lần trên cùng một đầu vào cố định để quan sát biến động của số phép so sánh. Trung bình thực nghiệm có thể được so sánh với:

\[
2(n+1)H_n-4n.
\]

Kết quả của một số lần chạy không phải chứng minh toán học; nó chỉ là phép kiểm tra thực nghiệm cho công thức kỳ vọng.

## 13. Trường hợp xấu nhất vẫn là Θ(n²)

Quicksort ngẫu nhiên có số phép so sánh kỳ vọng \(\Theta(n\log n)\), nhưng một chuỗi lựa chọn pivot rất bất lợi vẫn có thể tạo phân hoạch cực lệch.

Nếu mỗi lần pivot là phần tử nhỏ nhất hoặc lớn nhất của đoạn hiện tại, một phía có \(n-1\) phần tử và phía còn lại rỗng. Số phép so sánh thỏa:

\[
C_n=(n-1)+(n-2)+\cdots+1
=\frac{n(n-1)}2.
\]

Vì vậy:

\[
\boxed{C_{\mathrm{worst}}(n)=\Theta(n^2).}
\]

Ngẫu nhiên hóa làm cho chuỗi pivot bất lợi khó xuất hiện khi lựa chọn đều, nhưng không loại bỏ khả năng đó. Phát biểu đúng là cận kỳ vọng \(O(n\log n)\) trên mọi đầu vào cố định có khóa phân biệt, không phải cận xấu nhất \(O(n\log n)\) cho mọi lần chạy.

## 14. Randomized Quicksort khác phân tích đầu vào ngẫu nhiên như thế nào?

Có hai cách tạo tính ngẫu nhiên:

- **Đầu vào ngẫu nhiên:** thuật toán chọn pivot xác định, còn thứ tự đầu vào được lấy từ một phân phối.
- **Thuật toán ngẫu nhiên:** đầu vào được cố định, thuật toán tự chọn pivot ngẫu nhiên.

Phân tích theo cặp ở đây dùng cách thứ hai. Với bất kỳ thứ tự đầu vào cố định gồm các khóa phân biệt, pivot được chọn đều trong từng đoạn. Do đó kỳ vọng trên các lựa chọn pivot có cùng công thức.

Một thuật toán xác định với đầu vào ngẫu nhiên cũng có thể có số phép so sánh là biến ngẫu nhiên, nhưng phân phối kỳ vọng khi đó phụ thuộc vào phân phối đầu vào. Hai mô hình có thể cho cùng một kết quả trong một số trường hợp, nhưng cần nêu rõ nguồn ngẫu nhiên trước khi kết luận.

## 15. Khóa trùng ảnh hưởng đến phân tích ra sao?

Chứng minh theo cặp ở trên giả sử các khóa phân biệt và phân hoạch đưa khóa nhỏ hơn sang một phía, lớn hơn sang phía còn lại. Khi có khóa trùng, một số chi tiết thay đổi:

- So sánh theo nhỏ hơn hay nhỏ hơn hoặc bằng có thể làm nhóm khóa bằng pivot dồn về một phía.
- Một cặp phần tử có giá trị bằng nhau không còn có thứ tự hạng duy nhất như \(z_i<z_j\).
- Phân hoạch hai phía có thể mất cân bằng khi có nhiều khóa trùng.

Một cách xử lý phổ biến là phân hoạch ba phía: nhỏ hơn pivot, bằng pivot và lớn hơn pivot. Phân tích số phép so sánh khi đó cần xét số lượng khóa bằng nhau và cách chọn pivot; không thể áp dụng nguyên xi xác suất \(2/(j-i+1)\) dựa trên thứ hạng phân biệt.

Vì vậy, khi dùng công thức chính xác:

\[
\mathbb{E}[C_n]=2(n+1)H_n-4n,
\]

hãy kiểm tra giả định khóa phân biệt hoặc biến đổi dữ liệu thành các khóa có thứ tự toàn phần duy nhất, chẳng hạn ghép giá trị với chỉ số ban đầu nếu điều đó phù hợp với bài toán.

## 16. Ý nghĩa đối với thời gian và bộ nhớ

Nếu phép so sánh khóa có chi phí hằng số và chi phí phân hoạch tuyến tính theo số phần tử của đoạn, số phép so sánh kỳ vọng \(\Theta(n\log n)\) dẫn đến thời gian chạy kỳ vọng:

\[
T_{\mathrm{expected}}(n)=\Theta(n\log n).
\]

Trường hợp xấu nhất vẫn có thời gian \(\Theta(n^2)\). Độ sâu đệ quy kỳ vọng của Quicksort ngẫu nhiên là \(O(\log n)\), còn trường hợp xấu nhất có thể là \(O(n)\). Do đó, bộ nhớ stack phụ thuộc vào hình dạng cây đệ quy và cách cài đặt.

Một số cài đặt xử lý trước nhánh lớn bằng vòng lặp hoặc luôn đệ quy trên nhánh nhỏ hơn để giới hạn độ sâu stack; đây là tối ưu cài đặt riêng và không làm thay đổi công thức số phép so sánh.

Khi đánh giá một triển khai thực tế, ngoài số phép so sánh còn cần xét chi phí sinh số ngẫu nhiên, hoán đổi, truy cập bộ nhớ, cách phân hoạch và xử lý khóa trùng. Công thức cặp khóa là mô hình chính xác cho số phép so sánh theo giả định đã nêu.

## 17. Quy trình phân tích số cặp được so sánh

Khi gặp bài toán tương tự, có thể làm theo các bước:

1. **Sắp thứ hạng khóa:** biểu diễn khóa phân biệt thành \(z_1<\cdots<z_n\).
2. **Định nghĩa biến chỉ báo:** \(I_{ij}=1\) nếu cặp \(z_i,z_j\) được so sánh.
3. **Xác định điều kiện xảy ra:** tìm sự kiện ngẫu nhiên quyết định cặp có được so sánh hay không.
4. **Tính xác suất cặp:** với Quicksort ngẫu nhiên, pivot đầu tiên trong đoạn hạng \(i\) đến \(j\) phải là một trong hai đầu mút.
5. **Cộng kỳ vọng:** dùng tính tuyến tính, không cần giả định các biến chỉ báo độc lập.
6. **Nhóm tổng:** gom các cặp theo khoảng cách \(d=j-i\).
7. **Dùng số điều hòa:** biến tổng thành công thức đóng.
8. **Suy ra tiệm cận:** dùng \(H_n=\Theta(\log n)\).
9. **Nêu phạm vi:** phân biệt kỳ vọng theo pivot ngẫu nhiên với cận xấu nhất và phân phối đầu vào.
10. **Kiểm tra giả định:** xác nhận khóa phân biệt, cách phân hoạch và quy tắc chọn pivot.

## 18. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Quicksort ngẫu nhiên luôn dùng \(O(n\log n)\) phép so sánh. | Đây là số phép so sánh kỳ vọng; một lần chạy vẫn có thể tốn \(\Theta(n^2)\). |
| Hai khóa bất kỳ luôn được so sánh. | Chỉ các cặp có pivot đầu tiên trong đoạn hạng rơi vào một trong hai đầu mút mới được so sánh. |
| Xác suất cặp được so sánh là \(2/n\) cho mọi cặp. | Xác suất là \(2/(j-i+1)\), phụ thuộc khoảng cách thứ hạng. |
| Có thể cộng xác suất cặp rồi cần giả định độc lập. | Dùng tính tuyến tính của kỳ vọng, không cần độc lập giữa các biến chỉ báo. |
| Pivot ngẫu nhiên chỉ hữu ích khi đầu vào được xáo trộn. | Với đầu vào cố định, chọn pivot đều trong từng đoạn cũng tạo kỳ vọng tương tự. |
| Công thức số điều hòa áp dụng nguyên vẹn cho khóa trùng. | Chứng minh cơ bản giả sử các khóa phân biệt; khóa trùng cần mô hình phân hoạch riêng. |
| Kỳ vọng số phép so sánh và thời gian thực tế luôn giống nhau. | Chúng cùng bậc khi chi phí mỗi phép so sánh và phân hoạch được mô hình hóa phù hợp; phần cài đặt khác vẫn cần tính. |
| Quicksort và Merge Sort đều có cùng bảo đảm xấu nhất. | Quicksort có trường hợp xấu nhất \(\Theta(n^2)\); Merge Sort chuẩn có thời gian \(\Theta(n\log n)\) trong mọi trường hợp. |

Phân tích theo cặp biến một cây đệ quy ngẫu nhiên thành các sự kiện đơn giản: mỗi cặp khóa có một xác suất được so sánh. Xác suất đó bằng \(2/(j-i+1)\), vì pivot đầu tiên được chọn trong đoạn thứ hạng giữa hai khóa phải là một trong hai đầu mút. Cộng các xác suất bằng tính tuyến tính của kỳ vọng cho kết quả \(2(n+1)H_n-4n=\Theta(n\log n)\). Kết quả áp dụng cho khóa phân biệt và pivot được chọn đều; trường hợp xấu nhất của một lần chạy vẫn là \(\Theta(n^2)\).
