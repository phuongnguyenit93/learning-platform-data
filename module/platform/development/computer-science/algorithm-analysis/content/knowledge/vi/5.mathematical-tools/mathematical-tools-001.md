# Lũy thừa, logarit và các quy tắc biến đổi cần dùng

Khi phân tích thuật toán, ta thường gặp những biểu thức như \(2^k\), \(n^3\), \(\log_2 n\) hoặc \(n^{\log_2 3}\). Các biểu thức này xuất hiện khi đếm số lần lặp, xác định chiều cao của cây đệ quy, tính số phần tử sau mỗi lần chia đôi và so sánh tốc độ tăng của các thuật toán. Nắm vững quy tắc về lũy thừa và logarit giúp biến đổi các biểu thức đó thành dạng dễ đọc, dễ so sánh và dễ chứng minh.

Bài học này trình bày định nghĩa, quy tắc tính, cách đổi cơ số, các quan hệ thường dùng trong phân tích độ phức tạp và những lỗi biến đổi dễ mắc phải. Trong các ví dụ thuật toán, \(n\) thường là kích thước đầu vào và các cơ số được xem là hằng số dương.

## 1. Quy ước và ký hiệu

- \(a^k\) là lũy thừa cơ số \(a\), số mũ \(k\). Chẳng hạn, \(2^4=16\).
- \(\log_a x\) là logarit cơ số \(a\) của \(x\), tức số \(y\) thỏa mãn \(a^y=x\).
- \(\ln x\) là logarit tự nhiên, có cơ số \(e\), trong đó \(e\approx 2{,}71828\).
- Trong phân tích thuật toán, ký hiệu \(\log n\) thường chỉ logarit theo một cơ số cố định lớn hơn 1. Khi chỉ quan tâm đến lớp tăng trưởng tiệm cận, ta thường không cần ghi cơ số.

Để logarit thực trong \(\log_a x\) được xác định, cần có \(a>0\), \(a\ne 1\) và \(x>0\). Với lũy thừa có số mũ nguyên, cơ số có thể âm; tuy nhiên, các phép biến đổi dùng logarit trong bài này giả sử cơ số và đối số đều nằm trong miền xác định nêu trên.

## 2. Lũy thừa và các quy tắc cơ bản

Với \(a\ne 0\), \(m,n\) là các số nguyên, ta có:

| Quy tắc | Công thức | Ý nghĩa |
|---|---|---|
| Nhân cùng cơ số | \(a^m\cdot a^n=a^{m+n}\) | Cộng các số mũ |
| Chia cùng cơ số | \(a^m/a^n=a^{m-n}\) | Trừ các số mũ |
| Lũy thừa của lũy thừa | \((a^m)^n=a^{mn}\) | Nhân các số mũ |
| Lũy thừa của tích | \((ab)^n=a^n b^n\) | Phân phối số mũ lên các thừa số |
| Lũy thừa của thương | \((a/b)^n=a^n/b^n\), \(b\ne0\) | Phân phối số mũ lên tử và mẫu |
| Số mũ bằng không | \(a^0=1\) | Với \(a\ne0\) |
| Số mũ âm | \(a^{-n}=1/a^n\) | Đổi thành nghịch đảo |

Ví dụ:

\[
2^3\cdot 2^5=2^{3+5}=2^8=256,
\qquad
\frac{5^7}{5^2}=5^{7-2}=5^5.
\]

\[
(3^2)^4=3^{2\cdot4}=3^8,
\qquad
4^{-2}=\frac{1}{4^2}=\frac{1}{16}.
\]

Với cơ số dương \(a>0\), có thể mở rộng số mũ sang số thực. Đặc biệt, nếu \(r=p/q\) với \(q>0\), thì \(a^{p/q}=\sqrt[q]{a^p}\). Cách mở rộng này hữu ích khi giải phương trình và biến đổi biểu thức, nhưng trong nhiều vòng lặp thuật toán số mũ vẫn là số nguyên.

### 2.1. Lũy thừa biểu diễn tăng trưởng

Nếu \(a>1\), dãy \(a^0,a^1,a^2,\ldots\) tăng theo số mũ. Nếu \(0<a<1\), các giá trị dương giảm dần về 0. Vì vậy, trong phân tích thời gian chạy, biểu thức \(a^n\) với \(a>1\) thường mô tả tăng trưởng theo hàm mũ.

Một tổng thường gặp là tổng cấp số nhân:

\[
1+r+r^2+\cdots+r^k=
\begin{cases}
\dfrac{r^{k+1}-1}{r-1}, & r\ne1,\\[6pt]
k+1, & r=1.
\end{cases}
\]

Khi \(r>1\) là hằng số, tổng này có bậc \(\Theta(r^k)\), vì số hạng cuối chi phối tổng. Chẳng hạn:

\[
1+2+4+\cdots+2^k=2^{k+1}-1=\Theta(2^k).
\]

Nếu \(0<r<1\), tổng \(1+r+\cdots+r^k\) bị chặn trên bởi \(1/(1-r)\), nên có bậc \(\Theta(1)\) khi \(k\) tăng. Nếu \(r=1\), tổng có \(k+1\) số hạng bằng 1 và bằng \(\Theta(k)\).

## 3. Logarit và các quy tắc cơ bản

Logarit là phép toán ngược của lũy thừa. Với \(a>0\), \(a\ne1\), \(x>0\):

\[
y=\log_a x\quad\Longleftrightarrow\quad a^y=x.
\]

Ví dụ, \(\log_2 8=3\) vì \(2^3=8\); \(\log_{10}1000=3\) vì \(10^3=1000\). Một số giá trị cơ bản:

\[
\log_a 1=0,\qquad \log_a a=1,\qquad
\log_a(a^x)=x,\qquad a^{\log_a x}=x.
\]

Với \(x,y>0\), ta có các quy tắc:

| Quy tắc | Công thức |
|---|---|
| Logarit của tích | \(\log_a(xy)=\log_a x+\log_a y\) |
| Logarit của thương | \(\log_a(x/y)=\log_a x-\log_a y\) |
| Logarit của lũy thừa | \(\log_a(x^r)=r\log_a x\) |
| Logarit của 1 | \(\log_a 1=0\) |
| Logarit của cơ số | \(\log_a a=1\) |

Ví dụ:

\[
\log_2(8n^3)=\log_2 8+\log_2(n^3)
=3+3\log_2 n,\qquad n>0.
\]

Một điểm cần nhớ: logarit không biến tổng thành tổng logarit. Nói chung,

\[
\log_a(x+y)\ne \log_a x+\log_a y.
\]

Chẳng hạn, \(\log_2(2+2)=2\), trong khi \(\log_2 2+\log_2 2=2\) tình cờ bằng nhau; nhưng với \(x=1,y=2\), \(\log_2(1+2)=\log_2 3\) còn \(\log_2 1+\log_2 2=1\), hai kết quả khác nhau. Các quy tắc tách logarit chỉ áp dụng cho phép nhân, phép chia và lũy thừa như bảng trên.

## 4. Đổi cơ số logarit

Với hai cơ số hợp lệ \(a,b\) và \(x>0\), công thức đổi cơ số là:

\[
\boxed{\log_a x=\frac{\log_b x}{\log_b a}}.
\]

Ta có thể chọn \(b=10\) hoặc \(b=e\), do đó:

\[
\log_a x=\frac{\ln x}{\ln a}.
\]

Ví dụ:

\[
\log_2 n=\frac{\ln n}{\ln2},
\qquad
\log_3 n=\frac{\ln n}{\ln3}.
\]

Suy ra:

\[
\log_2 n=\frac{\ln3}{\ln2}\,\log_3 n.
\]

Hệ số \(\ln3/\ln2\) là một hằng số dương. Vì thế, với các cơ số cố định lớn hơn 1, hai hàm logarit chỉ khác nhau bởi một hệ số hằng số và có cùng lớp tăng trưởng tiệm cận:

\[
\log_a n=\Theta(\log_b n),\qquad a,b>1\text{ cố định}.
\]

Đây là lý do khi viết độ phức tạp, ta thường ghi \(O(\log n)\) mà không cần chỉ rõ cơ số. Tuy nhiên, điều kiện cơ số phải cố định rất quan trọng. Không thể tự ý xem \(\log_n x\) là tương đương với \(\log_2 x\), vì cơ số \(n\) thay đổi theo kích thước đầu vào.

## 5. Những phép biến đổi thường dùng trong phân tích thuật toán

### 5.1. Đổi lũy thừa của logarit thành lũy thừa của đầu vào

Với \(a>0\), \(b>1\), \(n>0\), ta có:

\[
\boxed{a^{\log_b n}=n^{\log_b a}}.
\]

Để thấy công thức này, đặt \(t=\log_b n\), suy ra \(b^t=n\). Theo đổi cơ số, \(\log_b a\) là một hằng số và:

\[
a^t=(b^t)^{\log_b a}=n^{\log_b a}.
\]

Ví dụ:

\[
8^{\log_2 n}=n^{\log_2 8}=n^3,
\qquad
3^{\log_9 n}=n^{\log_9 3}=n^{1/2}=\sqrt n.
\]

Phép biến đổi này giúp nhận ra một biểu thức trông giống hàm mũ theo logarit thực chất là một hàm lũy thừa theo \(n\).

### 5.2. Đưa số mũ xuống trước logarit

Với \(a>0\), \(a\ne1\), \(n>0\) và số thực \(c\):

\[
\log_a(n^c)=c\log_a n.
\]

Do đó, \(\log_2(n^5)=5\log_2 n\). Trong phân tích tiệm cận, việc nhân \(\log n\) với một hằng số dương không làm thay đổi lớp \(\Theta(\log n)\).

### 5.3. Tìm số lần cần nhân hoặc chia liên tiếp

Giả sử cần tìm số nguyên nhỏ nhất \(k\) sao cho \(a^k\ge n\), với \(a>1\) và \(n>0\). Lấy logarit cơ số \(a\) ở hai vế:

\[
a^k\ge n\quad\Longleftrightarrow\quad k\ge\log_a n.
\]

Vì \(k\) là số nguyên, giá trị nhỏ nhất là \(\lceil\log_a n\rceil\). Tương tự, để giảm một đại lượng từ \(n\) xuống không quá 1 bằng cách chia cho \(a\) sau mỗi bước, cần khoảng \(\log_a n\) bước.

Ví dụ, nếu mỗi bước một vòng lặp nhân biến \(i\) với 2, các giá trị của \(i\) là \(1,2,4,8,\ldots\). Sau \(k\) lần cập nhật, \(i=2^k\). Số lần cập nhật để \(i\) đạt hoặc vượt \(n\) là \(\lceil\log_2 n\rceil\), nên vòng lặp có thời gian \(\Theta(\log n)\).

### 5.4. Khoảng giữa hai lũy thừa liên tiếp

Với \(n\ge1\), đặt \(k=\lfloor\log_2 n\rfloor\). Khi đó:

\[
2^k\le n<2^{k+1}.
\]

Quan hệ này cho biết số mũ \(k\) là số nguyên lớn nhất sao cho \(2^k\) không vượt quá \(n\). Nó thường được dùng để xác định số bit cần biểu diễn một số nguyên dương, hoặc xác định mức của một cây có số nhánh tăng theo lũy thừa của 2.

## 6. So sánh tốc độ tăng

Trong phân tích thuật toán, ta cần biết hàm nào tăng nhanh hơn khi \(n\) lớn dần. Với các hằng số \(k>0\), \(\varepsilon>0\), \(c>0\), và \(a,b\) cố định thỏa mãn \(1<a<b\), các quan hệ thường dùng là:

\[
(\log n)^k=o(n^\varepsilon),
\qquad
n^c=o(a^n),
\qquad
a^n=o(b^n).
\]

Các quan hệ này diễn đạt ba điều:

1. Một lũy thừa cố định của logarit tăng chậm hơn mọi lũy thừa dương của \(n\).
2. Hàm mũ với cơ số cố định lớn hơn 1 cuối cùng tăng nhanh hơn mọi đa thức có bậc cố định.
3. Trong hai hàm mũ có cơ số cố định lớn hơn 1, cơ số lớn hơn tạo ra tốc độ tăng nhanh hơn.

Một thứ tự tăng trưởng quen thuộc, với \(0<\varepsilon<c\) và các tham số còn lại là hằng số phù hợp, là:

\[
1\ \prec\ \log n\ \prec\ (\log n)^k\ \prec\ n^\varepsilon\ \prec\ n^c\ \prec\ a^n\ \prec\ n!\ \prec\ n^n.
\]

Ký hiệu \(f\prec g\) ở đây có nghĩa là \(f(n)=o(g(n))\), tức tỷ số \(f(n)/g(n)\) tiến về 0 khi \(n\) tăng không giới hạn. Để so sánh một đa thức với hàm mũ, có thể lấy logarit tự nhiên: so sánh \(n^c\) với \(a^n\) tương đương so sánh \(c\ln n\) với \(n\ln a\). Vì \(\ln a>0\) và \(\ln n/n\) tiến về 0, số hạng \(n\ln a\) cuối cùng lớn hơn nhiều.

Không nên dùng thứ tự trên mà bỏ qua điều kiện về hằng số. Chẳng hạn, \(n^{100}\) có thể lớn hơn \(2^n\) ở nhiều giá trị \(n\) nhỏ, dù về lâu dài \(2^n\) sẽ vượt \(n^{100}\). Phân tích tiệm cận mô tả xu hướng khi đầu vào đủ lớn, không nhất thiết dự đoán chính xác thời gian chạy ở mọi kích thước thực tế.

## 7. Ứng dụng trong các cấu trúc thuật toán

### 7.1. Vòng lặp nhân hoặc chia biến điều khiển

Xét đoạn mã giả:

```text
i = 1
while i < n:
    xử_lý_một_công_việc()
    i = 2 * i
```

Sau lần cập nhật thứ \(j\), giá trị của \(i\) là \(2^j\). Vòng lặp dừng khi \(2^j\ge n\), do đó số lần lặp tăng theo \(\log_2 n\). Nếu phần xử lý bên trong mỗi lần lặp có chi phí hằng số, tổng thời gian là \(\Theta(\log n)\).

Tương tự, một vòng lặp giảm một biến theo phép chia nguyên cho 2 cũng thường có \(\Theta(\log n)\) lần lặp, miễn là mỗi bước đưa biến về một phần không đổi của giá trị trước đó và dừng khi biến đủ nhỏ.

### 7.2. Tìm kiếm nhị phân

Trong tìm kiếm nhị phân trên một dãy đã sắp xếp, mỗi bước loại bỏ ít nhất khoảng một nửa vùng tìm kiếm. Nếu ban đầu có \(n\) phần tử, sau \(t\) bước số phần tử còn lại không vượt quá khoảng \(n/2^t\). Muốn vùng còn lại có kích thước không quá 1, cần:

\[
\frac{n}{2^t}\le1
\quad\Longrightarrow\quad
t\ge\log_2 n.
\]

Vì vậy số bước là \(\Theta(\log n)\). Nếu mỗi bước chỉ thực hiện một số phép so sánh và cập nhật có chi phí hằng số, thời gian tìm kiếm nhị phân là \(O(\log n)\).

### 7.3. Cây phân nhánh đều

Một cây có hệ số phân nhánh cố định \(b>1\) và chiều cao \(h\) có tối đa \(b^h\) nút ở mức \(h\). Nếu số lượng nút ở mức cuối xấp xỉ \(n\), ta có \(b^h\approx n\), nên:

\[
h\approx\log_b n.
\]

Đây là nguồn gốc của nhiều biểu thức logarit trong cây tìm kiếm cân bằng, cây quyết định và thuật toán chia để trị. Cần phân biệt chiều cao của cây với tổng số nút: nếu mỗi mức đều có số nút tăng theo cấp số nhân, tổng số nút đến mức \(h\) thường được tính bằng tổng cấp số nhân ở mục 2.1.

## 8. Làm rõ ký hiệu dễ nhầm

Biểu thức \((\log n)^2\) có nghĩa là bình phương của logarit. Trong một số tài liệu, người viết dùng \(\log^2 n\) với cùng ý nghĩa. Trong khi đó, logarit lặp là \(\log(\log n)\), thường được viết rõ là \(\log\log n\). Hai biểu thức này tăng rất khác nhau:

\[
\log\log n\ll \log n\ll(\log n)^2.
\]

Khi đọc hoặc viết tài liệu, nên dùng dấu ngoặc để loại bỏ sự mơ hồ. Ngoài ra:

- \(\log_a(xy)\) được tách thành tổng vì bên trong là phép nhân; không được tách \(\log_a(x+y)\) theo cách tương tự.
- \((a^m)^n\) có số mũ là \(mn\); còn \(a^m a^n\) có số mũ là \(m+n\).
- Đổi cơ số chỉ tạo ra hệ số hằng số khi cả hai cơ số đều cố định. Nếu cơ số phụ thuộc vào \(n\), phải giữ lại sự phụ thuộc đó khi phân tích.
- Khi bỏ cơ số trong ký hiệu \(\log n\), cần hiểu ngầm rằng cơ số là một hằng số lớn hơn 1.
- Các công thức logarit yêu cầu đối số dương. Không áp dụng chúng cho biểu thức nằm ngoài miền xác định.

## 9. Ví dụ tổng hợp có lời giải

**Ví dụ 1 — Rút gọn biểu thức.** Với \(n>0\), rút gọn \(\log_2(32n^4)\).

Ta có \(32=2^5\), nên:

\[
\log_2(32n^4)=\log_2 32+\log_2(n^4)
=5+4\log_2 n.
\]

**Ví dụ 2 — Đưa về lũy thừa của \(n\).** Rút gọn \(16^{\log_2 n}\), với \(n>0\).

Vì \(16=2^4\), áp dụng công thức đổi dạng:

\[
16^{\log_2 n}=n^{\log_2 16}=n^4.
\]

**Ví dụ 3 — Đếm số vòng lặp.** Một vòng lặp bắt đầu với \(i=1\), sau mỗi lần lặp gán \(i=3i\), và dừng khi \(i\ge n\). Sau \(k\) lần cập nhật, \(i=3^k\). Điều kiện dừng tương đương \(k\ge\log_3 n\). Vì mỗi lần lặp có chi phí hằng số, thời gian chạy là \(\Theta(\log_3 n)=\Theta(\log n)\).

**Ví dụ 4 — So sánh hai cơ số logarit.** Xét \(\log_2 n\) và \(\log_{10}n\). Theo công thức đổi cơ số:

\[
\log_2 n=\frac{\ln10}{\ln2}\log_{10}n.
\]

Tỷ lệ giữa hai biểu thức là một hằng số, nên chúng cùng bậc \(\Theta(\log n)\).

**Ví dụ 5 — Tính tổng công việc theo các mức.** Một thuật toán thực hiện \(1,2,4,\ldots,2^k\) thao tác ở các mức liên tiếp. Tổng số thao tác là:

\[
1+2+4+\cdots+2^k=2^{k+1}-1.
\]

Nếu \(2^k\) có cùng bậc với \(n\), tổng số thao tác có bậc \(\Theta(n)\). Không cần cộng từng mức riêng lẻ sau khi nhận ra đây là cấp số nhân.

## 10. Cách áp dụng khi phân tích một thuật toán

Khi gặp biểu thức có lũy thừa hoặc logarit, có thể xử lý theo trình tự sau:

1. **Xác định miền xác định và cơ số.** Kiểm tra đối số logarit dương, cơ số logarit hợp lệ và cơ số có phải hằng số hay không.
2. **Chuẩn hóa biểu thức.** Dùng quy tắc lũy thừa để gộp hoặc tách số mũ; dùng quy tắc logarit cho tích, thương và lũy thừa.
3. **Đổi cơ số khi cần so sánh.** Chuyển về \(\ln\) hoặc một cơ số thuận tiện, đồng thời nhận diện hệ số nào là hằng số.
4. **Liên hệ với số bước của thuật toán.** Nếu một đại lượng nhân hoặc chia cho một hằng số ở mỗi bước, lập phương trình dạng \(a^k\approx n\) để suy ra \(k\approx\log_a n\).
5. **So sánh tốc độ tăng.** Đưa các biểu thức về những dạng quen thuộc như \(\log n\), \((\log n)^k\), \(n^c\) hoặc \(a^n\), rồi áp dụng quan hệ tiệm cận phù hợp.

Kết quả biến đổi cần được diễn giải theo cấu trúc thực tế của thuật toán. Một biểu thức \(\log n\) thường xuất hiện khi kích thước bài toán giảm theo tỷ lệ cố định; một biểu thức \(a^n\) thường xuất hiện khi số trường hợp tăng theo số mũ. Việc nhận ra nguồn gốc của biểu thức giúp kiểm tra xem phép tính có mô tả đúng số bước hoặc lượng công việc hay không.

## 11. Tự kiểm tra

1. Rút gọn \(5^3\cdot5^4/5^2\).
2. Viết \(\log_2(4n^3)\) dưới dạng một hằng số cộng với một bội của \(\log_2 n\).
3. Đổi \(9^{\log_3 n}\) thành một lũy thừa của \(n\).
4. Giải thích vì sao vòng lặp nhân biến điều khiển với 2 sau mỗi lần lặp có số lần lặp là \(\Theta(\log n)\), nếu biến bắt đầu từ 1 và dừng khi đạt ít nhất \(n\).
5. Vì sao có thể thay \(\log_2 n\) bằng \(\log_{10}n\) khi chỉ xét lớp \(\Theta\), nhưng không thể áp dụng lập luận đó cho cơ số thay đổi theo \(n\)?

**Đáp án gợi ý:**

1. \(5^{3+4-2}=5^5\).
2. \(2+3\log_2 n\), vì \(4=2^2\).
3. \(n^{\log_3 9}=n^2\).
4. Sau \(k\) lần cập nhật, biến có giá trị \(2^k\); điều kiện dừng cho \(k\) cỡ \(\log_2 n\), và mỗi lần lặp có chi phí hằng số.
5. Hai cơ số cố định chỉ làm thay đổi logarit bởi một hệ số hằng số. Nếu cơ số phụ thuộc vào \(n\), hệ số đổi cơ số cũng có thể phụ thuộc vào \(n\), nên không thể bỏ qua nó như một hằng số.
