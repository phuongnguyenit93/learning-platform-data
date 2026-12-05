# Quy ước xác suất cao và hằng số trong cận lỗi

*Chương: Cận xác suất*

Trong phân tích thuật toán ngẫu nhiên, ta thường muốn nói rằng một tính chất đúng “với xác suất rất cao”. Cụm từ này chỉ có ý nghĩa toán học khi xác định rõ xác suất lỗi giảm theo kích thước đầu vào như thế nào, xác suất được lấy trên nguồn ngẫu nhiên nào và các hằng số trong cận có phụ thuộc tham số nào hay không.

Một quy ước phổ biến là nói sự kiện \(E_n\) xảy ra **với xác suất cao** (with high probability — whp) nếu tồn tại hằng số \(c>0\) sao cho:

\[
\Pr(E_n)\ge 1-n^{-c}
\]

với mọi \(n\) đủ lớn. Tương đương, xác suất thất bại bị chặn bởi \(n^{-c}\). Trong ký pháp tiệm cận, cách viết thường gặp là:

\[
\Pr(\neg E_n)=n^{-\Omega(1)}.
\]

Quy ước này mạnh hơn phát biểu \(\Pr(E_n)=1-o(1)\), vì \(o(1)\) chỉ yêu cầu xác suất lỗi tiến về 0 mà không chỉ rõ tốc độ. Ví dụ, xác suất lỗi \(1/\log n\) tiến về 0 nhưng không bị chặn bởi \(n^{-c}\) với bất kỳ hằng số \(c>0\) cố định nào khi \(n\) đủ lớn.

Các hằng số trong cận cũng quan trọng. Trong phát biểu:

\[
\Pr[X_n\le C f(n)]\ge1-n^{-c},
\]

ta cần biết \(C\), \(c\) có cố định hay không, có phụ thuộc tham số như độ chính xác \(\varepsilon\) hay mức lỗi mục tiêu \(\delta\) hay không, và phát biểu đúng từ kích thước \(n_0\) nào. Những chi tiết này quyết định liệu cận có dùng được cho một hệ thống cụ thể hay chỉ mô tả xu hướng tiệm cận.

Bài học thuộc module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời kết hợp cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào. Quy ước xác suất cao giúp diễn đạt chính xác các bảo đảm xác suất khi đánh giá chi phí và độ tin cậy của thuật toán.

## 1. Sự kiện thành công và xác suất lỗi

Giả sử thuật toán nhận đầu vào kích thước \(n\), sử dụng ngẫu nhiên nội bộ và tạo ra một kết quả. Gọi \(E_n\) là sự kiện kết quả hoặc tính chất cần quan tâm xảy ra đúng.

Ta có:

\[
\Pr(E_n)=1-\Pr(\neg E_n).
\]

Trong phân tích xác suất, thường thuận tiện hơn khi chặn **xác suất lỗi**:

\[
\delta(n)=\Pr(\neg E_n).
\]

Nếu chứng minh được:

\[
\delta(n)\le n^{-c}
\]

với một hằng số \(c>0\) và mọi \(n\ge n_0\), thì:

\[
\Pr(E_n)\ge1-n^{-c}.
\]

Khi đó ta nói \(E_n\) xảy ra với xác suất cao theo quy ước đa thức.

Việc nêu rõ sự kiện \(E_n\) rất quan trọng. “Thuật toán đúng với xác suất cao”, “thời gian chạy \(O(n\log n)\) với xác suất cao” và “độ dài bucket lớn nhất là \(O(\log n)\) với xác suất cao” là ba phát biểu khác nhau. Mỗi phát biểu cần một biến cố và một chứng minh riêng.

## 2. Quy ước whp thường dùng

Một định nghĩa phổ biến:

\[
\boxed{
E_n\text{ xảy ra whp nếu }
\Pr(E_n)\ge1-n^{-c}
\text{ với một }c>0\text{ cố định.}
}
\]

Có thể viết tương đương:

\[
\Pr(\neg E_n)\le n^{-c}.
\]

Trong văn bản tiệm cận, ta thường thấy:

\[
\Pr(\neg E_n)=n^{-\Omega(1)}.
\]

Ký hiệu \(n^{-\Omega(1)}\) có nghĩa xác suất lỗi giảm ít nhất theo một lũy thừa dương nào đó của \(n\). Cụ thể, tồn tại \(c>0\) và \(n_0\) sao cho xác suất lỗi không vượt \(n^{-c}\) với mọi \(n\ge n_0\).

Một số tài liệu dùng “with high probability” với quy ước mạnh hơn, chẳng hạn yêu cầu có thể đạt \(1-n^{-c}\) cho mọi hằng số \(c>0\) bằng cách điều chỉnh tham số thuật toán. Vì cách dùng không hoàn toàn thống nhất, bài viết hoặc chứng minh nên ghi trực tiếp lượng từ và cận lỗi thay vì chỉ dựa vào cụm từ whp.

## 3. Whp mạnh hơn xác suất tiến về 1

Phát biểu:

\[
\Pr(E_n)=1-o(1)
\]

chỉ nói rằng:

\[
\Pr(\neg E_n)\to0.
\]

Nó không chỉ rõ tốc độ hội tụ. Xác suất lỗi có thể giảm rất chậm.

Ví dụ:

\[
\Pr(\neg E_n)=\frac1{\log n}.
\]

Ta có:

\[
\frac1{\log n}\to0,
\]

nhưng với mọi \(c>0\) cố định:

\[
\frac1{\log n}\not=O(n^{-c}).
\]

Vì vậy, sự kiện xảy ra với xác suất \(1-1/\log n\) có xác suất tiến về 1 nhưng không đạt whp theo quy ước xác suất lỗi đa thức.

Ngược lại, nếu:

\[
\Pr(\neg E_n)\le n^{-c}
\]

thì xác suất lỗi tiến về 0, nên:

\[
\Pr(E_n)=1-o(1).
\]

Do đó:

\[
\text{whp theo cận đa thức}
\Longrightarrow
\text{xác suất tiến về 1},
\]

nhưng chiều ngược lại không đúng.

## 4. Xác suất lỗi đa thức và xác suất lỗi mũ

Hai dạng cận phổ biến:

**Cận đa thức:**

\[
\Pr(\text{lỗi})\le\frac{C}{n^a}
\]

với \(a,C>0\).

**Cận mũ:**

\[
\Pr(\text{lỗi})\le C e^{-k n^\alpha}
\]

với \(C,k,\alpha>0\).

Cận mũ giảm nhanh hơn mọi lũy thừa nghịch đảo của \(n\). Cụ thể, với mọi \(c>0\) cố định:

\[
e^{-k n^\alpha}=O(n^{-c}).
\]

Vì vậy, cận mũ kéo theo whp theo quy ước đa thức với mọi số mũ cố định \(c\), miễn là \(k,\alpha\) dương và không phụ thuộc vào \(n\).

Cận đa thức vẫn có thể rất mạnh trong thực tế. Chẳng hạn \(n^{-10}\) nhỏ hơn nhiều so với \(n^{-1}\) khi \(n\) lớn. Tuy nhiên, khi so sánh hai kết quả, cần ghi số mũ và hằng số thay vì chỉ nói cả hai đều là whp.

## 5. Cách hiểu các hằng số trong cận

Giả sử ta chứng minh:

\[
\Pr(\text{lỗi})\le C n^{-a}.
\]

Trong đó:

- \(C>0\) là hằng số nhân.
- \(a>0\) là số mũ suy giảm.
- Cận đúng từ một kích thước \(n_0\) trở đi.

Nếu \(C\) không bằng 1, ta không thể tùy tiện xóa nó mà vẫn giữ nguyên số mũ \(a\) cho mọi \(n\). Tuy nhiên, với bất kỳ \(b<a\), ta có thể hấp thụ \(C\) vào việc giảm số mũ:

\[
C n^{-a}\le n^{-b}
\]

khi:

\[
n\ge C^{1/(a-b)}.
\]

Vì thế, từ \(C n^{-a}\) ta suy ra \(n^{-b}\) với mọi \(b<a\), khi \(n\) đủ lớn.

Nếu cần một cận số cụ thể cho \(n\) hữu hạn, phải giữ \(C\), \(a\) và \(n_0\) trong phát biểu. Không nên chỉ ghi \(n^{-\Omega(1)}\) khi hệ thống cần biết xác suất lỗi ở một kích thước đầu vào cụ thể.

## 6. Hằng số trong cận thời gian với xác suất cao

Cho \(T_n\) là thời gian hoặc số phép toán của thuật toán. Phát biểu:

\[
T_n=O(f(n))\quad\text{whp}
\]

thường được hiểu là tồn tại các hằng số \(C,c>0\) và \(n_0\) sao cho:

\[
\boxed{
\Pr[T_n\le C f(n)]\ge1-n^{-c}
}
\]

với mọi \(n\ge n_0\).

Các hằng số \(C,c,n_0\) không được thay đổi theo \(n\) trong phát biểu đó. Chúng có thể phụ thuộc vào thuật toán, mô hình xác suất hoặc tham số đã được giữ cố định.

Ví dụ, nếu:

\[
\Pr[T_n\le 12n\log n]\ge1-n^{-3}
\]

cho mọi \(n\ge n_0\), ta có cận thời gian \(O(n\log n)\) whp. Cận này cụ thể hơn phát biểu “thời gian gần \(n\log n\) với xác suất cao”.

Nếu muốn chứng minh cận dưới để có:

\[
T_n=\Theta(f(n))\quad\text{whp},
\]

phải chứng minh cả:

\[
\Pr[T_n\le C_2f(n)]\ge1-\delta_2(n)
\]

và:

\[
\Pr[T_n\ge C_1f(n)]\ge1-\delta_1(n),
\]

với \(C_1,C_2>0\). Dùng union bound, xác suất cả hai bất đẳng thức cùng đúng ít nhất là:

\[
1-\delta_1(n)-\delta_2(n).
\]

## 7. Thứ tự lượng từ phải được viết rõ

Một phát biểu whp thường có cấu trúc:

\[
\exists C>0,\exists c>0,\exists n_0,\ 
\forall n\ge n_0:
\Pr(E_n)\ge1-n^{-c}.
\]

Thứ tự lượng từ này nói rằng ta chọn các hằng số trước, sau đó bảo đảm xác suất cho mọi kích thước đủ lớn.

Nếu có tham số đầu vào khác, chẳng hạn độ chính xác \(\varepsilon\), phát biểu có thể là:

\[
\Pr[E_{n,\varepsilon}]
\ge1-n^{-c}
\]

với \(c\) độc lập với \(n\), nhưng hằng số thời gian có thể phụ thuộc \(\varepsilon\).

Nếu \(c\) được phép phụ thuộc vào \(n\), nó không còn là hằng số trong nghĩa tiệm cận. Ví dụ \(c=1/\log n\) cho:

\[
n^{-c}=e^{-1},
\]

không tiến về 0. Do đó số mũ trong cận whp phải là một hằng số dương không phụ thuộc \(n\).

## 8. Hằng số có thể phụ thuộc tham số nào?

Giả sử một thuật toán cần độ chính xác \(\varepsilon\) và xác suất lỗi tối đa \(\delta\). Cận thời gian có thể có dạng:

\[
T(n,\varepsilon,\delta)
=O\left(\frac{n}{\varepsilon^2}
\log\frac1\delta\right).
\]

Khi viết \(O(n)\) cho \(n\to\infty\), nếu \(\varepsilon,\delta\) được giữ cố định thì hằng số ẩn có thể phụ thuộc vào chúng. Nhưng nếu \(\varepsilon=\varepsilon(n)\) hoặc \(\delta=\delta(n)\), không thể giấu sự phụ thuộc đó mà vẫn kết luận cận theo \(n\) như cũ.

Nên viết rõ:

- Hằng số độc lập với \(n\).
- Hằng số có thể phụ thuộc \(\varepsilon\).
- Số mũ lỗi \(c\) là cố định hay được chọn theo yêu cầu.
- Tham số nào thay đổi cùng kích thước đầu vào.

Đây là điểm quan trọng khi chuyển một định lý tiệm cận thành ngân sách tài nguyên cho ứng dụng.

## 9. Xác suất cao cho mọi đầu vào hay trung bình theo đầu vào?

Với thuật toán ngẫu nhiên, xác suất có thể lấy theo bit ngẫu nhiên nội bộ \(R\), theo đầu vào ngẫu nhiên \(X\), hoặc theo cả hai.

Một bảo đảm mạnh cho từng đầu vào cố định có dạng:

\[
\boxed{
\forall x\in\mathcal X_n,\quad
\Pr_R[\text{lỗi}\mid X=x]\le n^{-c}.
}
\]

Nghĩa là dù chọn đầu vào hợp lệ nào có kích thước \(n\), xác suất lỗi theo ngẫu nhiên nội bộ vẫn bị chặn.

Một bảo đảm trung bình theo phân phối đầu vào chỉ nói:

\[
\Pr_{X,R}[\text{lỗi}]\le n^{-c}.
\]

Phát biểu thứ hai có thể che khuất một số đầu vào khó nếu chúng có xác suất rất nhỏ. Khi công bố cận, phải nói rõ xác suất được lấy theo nguồn nào và cận có đồng đều trên mọi đầu vào cố định hay không.

## 10. Union bound và sự kiện đồng thời

Giả sử cần nhiều tính chất \(E_1,\ldots,E_q\) cùng đúng. Nếu:

\[
\Pr(\neg E_i)\le\delta_i
\]

cho từng \(i\), thì union bound cho:

\[
\boxed{
\Pr\left(\bigcap_{i=1}^{q}E_i\right)
\ge1-\sum_{i=1}^{q}\delta_i.
}
\]

Không cần giả định các sự kiện độc lập.

Nếu có \(q(n)\le n^d\) sự kiện và mỗi sự kiện có xác suất lỗi không vượt:

\[
\delta_i\le n^{-a},
\]

thì:

\[
\Pr(\text{có ít nhất một lỗi})
\le n^d n^{-a}
=n^{-(a-d)}.
\]

Muốn xác suất lỗi hợp không vượt \(n^{-c}\), có thể chọn \(a\ge c+d\), với điều chỉnh hằng số hoặc chọn số mũ lớn hơn một chút nếu cận có hệ số nhân.

Đây là lý do một thuật toán có nhiều thành phần phải có cận lỗi từng thành phần đủ mạnh. Một xác suất lỗi nhỏ cho từng bước chưa chắc đủ nếu số bước tăng theo \(n\).

## 11. Ví dụ: nhiều phép kiểm tra đồng thời

Giả sử một cấu trúc có \(n\) bucket và ta muốn bảo đảm một tính chất \(E_i\) cho từng bucket. Nếu:

\[
\Pr(\neg E_i)\le n^{-4}
\]

cho mỗi bucket, union bound cho:

\[
\Pr(\exists i:\neg E_i)
\le n\cdot n^{-4}
=n^{-3}.
\]

Do đó tất cả \(n\) tính chất cùng đúng với xác suất ít nhất:

\[
1-n^{-3}.
\]

Nếu chỉ biết xác suất lỗi từng bucket là \(1/n\), union bound chỉ cho cận trên 1, không tạo ra bảo đảm whp hữu ích cho toàn bộ \(n\) bucket.

Khi mục tiêu là một tính chất đồng thời trên nhiều phần tử, phải tính chi phí xác suất của phép hợp chứ không chỉ trình bày xác suất riêng của một phần tử.

## 12. Ví dụ: cận Hoeffding và số mẫu

Cho \(X_1,\ldots,X_m\) độc lập, mỗi biến nằm trong \([0,1]\), và:

\[
\mu=\frac1m\sum_{i=1}^{m}\mathbb E[X_i].
\]

Đặt trung bình mẫu:

\[
\overline X=\frac1m\sum_{i=1}^{m}X_i.
\]

Bất đẳng thức Hoeffding cho:

\[
\boxed{
\Pr(|\overline X-\mu|\ge\varepsilon)
\le2e^{-2m\varepsilon^2}.
}
\]

Muốn xác suất sai không vượt \(\delta\), yêu cầu:

\[
2e^{-2m\varepsilon^2}\le\delta.
\]

Lấy log và giải theo \(m\):

\[
\boxed{
m\ge\frac{\ln(2/\delta)}{2\varepsilon^2}.
}
\]

Đây là cận có hằng số cụ thể trong mô hình các biến độc lập, bị chặn trong \([0,1]\).

Nếu đặt \(\delta=n^{-c}\), số mẫu cần thiết thỏa:

\[
m\ge\frac{c\ln n+\ln2}{2\varepsilon^2}.
\]

Với \(\varepsilon,c\) cố định, số mẫu là \(O(\log n)\). Hằng số ẩn phụ thuộc \(1/\varepsilon^2\) và \(c\).

## 13. Ví dụ: tung đồng xu và cận xác suất cao

Tung \(n\) đồng xu công bằng, độc lập. Gọi \(X_i=1\) nếu lần tung thứ \(i\) ra mặt ngửa, ngược lại \(X_i=0\). Tổng số mặt ngửa:

\[
S=\sum_{i=1}^{n}X_i.
\]

Ta có:

\[
\mathbb E[S]=\frac n2.
\]

Mỗi \(X_i\in[0,1]\). Theo Hoeffding:

\[
\Pr\left(\left|S-\frac n2\right|
\ge\frac n6\right)
\le2\exp\left(-\frac{n}{18}\right).
\]

Vì hàm mũ giảm nhanh hơn mọi đa thức nghịch đảo, với mọi \(c>0\) cố định, tồn tại \(n_0\) sao cho:

\[
2e^{-n/18}\le n^{-c}
\]

với mọi \(n\ge n_0\).

Do đó:

\[
\frac n3\le S\le\frac{2n}{3}
\]

với xác suất cao. Ví dụ này minh họa cách một cận mũ kéo theo whp với bất kỳ số mũ đa thức cố định nào.

## 14. Markov không tự động cho cận whp cùng bậc

Với biến ngẫu nhiên không âm \(X\), Markov cho:

\[
\Pr(X\ge t)\le\frac{\mathbb E[X]}t.
\]

Nếu:

\[
\mathbb E[X]\le C f(n),
\]

thì chọn \(t=n^c f(n)\) cho:

\[
\Pr(X\ge n^c f(n))\le Cn^{-c}.
\]

Điều này chứng minh:

\[
X=O(n^c f(n))\quad\text{whp}
\]

với một số điều chỉnh hằng số hoặc giảm số mũ như phần trước.

Nhưng nó **không** chứng minh \(X=O(f(n))\) whp. Để có cận cùng bậc với kỳ vọng, thường cần một bất đẳng thức tập trung mạnh hơn, một cấu trúc phụ thuộc đặc biệt hoặc lập luận trực tiếp.

Ví dụ, một biến có thể bằng \(n f(n)\) với xác suất \(1/n\) và bằng 0 trong các trường hợp còn lại. Kỳ vọng của nó là \(f(n)\), nhưng xác suất nó vượt \(C f(n)\) vẫn là \(1/n\) với mọi \(C<n\). Cận kỳ vọng không loại bỏ được các lần chạy đắt.

## 15. Cận lỗi có hệ số nhân

Trong chứng minh, kết quả thường có dạng:

\[
\Pr(\text{lỗi})\le C_1e^{-C_2n}
\]

hoặc:

\[
\Pr(\text{lỗi})\le C_1n^{-a}.
\]

Không nên bỏ qua các hệ số nếu cần đánh giá kích thước hữu hạn.

Với cận đa thức, nếu muốn:

\[
C_1n^{-a}\le n^{-c},
\]

chọn \(c<a\) và yêu cầu:

\[
n\ge C_1^{1/(a-c)}.
\]

Với cận mũ, để có:

\[
C_1e^{-C_2n}\le n^{-c},
\]

ta cần \(n\) đủ lớn để:

\[
C_2n\ge c\ln n+\ln C_1.
\]

Hệ số \(C_1\) và tốc độ suy giảm \(C_2\) ảnh hưởng kích thước ngưỡng \(n_0\), dù không làm thay đổi bản chất cận mũ.

## 16. Hằng số trong bất đẳng thức tập trung

Các bất đẳng thức tập trung thường có hằng số cụ thể. Chẳng hạn Hoeffding cho biến độc lập \(X_i\in[a_i,b_i]\):

\[
\Pr\left(\sum_i(X_i-\mathbb E[X_i])\ge t\right)
\le
\exp\left(
-\frac{2t^2}{\sum_i(b_i-a_i)^2}
\right).
\]

Đổi một giả định có thể làm thay đổi hằng số hoặc thậm chí làm bất đẳng thức không còn áp dụng:

- Nếu biến không độc lập, không thể dùng trực tiếp phiên bản Hoeffding độc lập.
- Nếu khoảng giá trị rộng hơn, mẫu số tăng và cận yếu đi.
- Nếu biến không bị chặn, cần công cụ khác hoặc giả thiết đuôi.
- Nếu các biến có trọng số, phải dùng đúng độ rộng khoảng sau khi nhân trọng số.

Khi trích một cận xác suất, cần ghi các giả thiết đi kèm chứ không chỉ ghi tên bất đẳng thức.

## 17. Chọn số mũ lỗi theo số lượng thành phần

Giả sử có \(q(n)\) thành phần và cần tất cả cùng thỏa một tính chất. Nếu:

\[
q(n)\le n^d,
\]

ta có thể cấp cho mỗi thành phần ngân sách lỗi:

\[
\delta_i\le n^{-(c+d+1)}.
\]

Khi đó:

\[
\sum_{i=1}^{q(n)}\delta_i
\le n^d n^{-(c+d+1)}
=n^{-(c+1)}
\le n^{-c}.
\]

Ta đã dành thêm một bậc dự phòng để hấp thụ hệ số hoặc các sai khác nhỏ trong cận.

Nếu số thành phần là \(q(n)=O(n^d)\) với hệ số nhân \(K\), có thể tăng số mũ riêng thêm một lượng dương hoặc giữ \(K\) trong cận và chọn \(n_0\) đủ lớn.

Nếu \(q(n)\) tăng theo hàm mũ, ngân sách lỗi từng thành phần phải giảm đủ nhanh để tổng vẫn nhỏ. Một cận đa thức cho từng thành phần có thể không đủ.

## 18. “Với xác suất cao” không có nghĩa là “luôn luôn”

Một phát biểu whp cho phép tồn tại các lần chạy thất bại. Xác suất thất bại giảm theo \(n\), nhưng với mỗi \(n\) hữu hạn, xác suất đó có thể vẫn dương.

Phân biệt:

- **Luôn đúng:** không có kết quả ngẫu nhiên nào dẫn đến vi phạm.
- **Whp:** xác suất vi phạm bị chặn bởi một hàm nhỏ như \(n^{-c}\).
- **Với xác suất hằng số:** xác suất thành công ít nhất một hằng số dương, không nhất thiết tiến đến 1.
- **Gần như chắc chắn (almost surely):** một khái niệm về xác suất 1 trên không gian mẫu; không đồng nghĩa với cận whp theo kích thước hữu hạn.

Nếu thuật toán có xác suất sai nhỏ nhưng đầu ra sai gây hậu quả nghiêm trọng, có thể cần kiểm tra xác minh độc lập, lặp khuếch đại hoặc một thuật toán xác định để bảo đảm đúng tuyệt đối.

## 19. Cận xác suất cao và tham số độ chính xác

Nhiều thuật toán có tham số độ chính xác \(\varepsilon\) và xác suất lỗi mục tiêu \(\delta\). Một phát biểu tốt nên giữ cả hai tham số:

\[
\Pr(\text{sai})\le\delta
\]

và:

\[
T(n,\varepsilon,\delta)
=O\left(g(n,\varepsilon,\log(1/\delta))\right).
\]

Ví dụ, với Hoeffding:

\[
m=O\left(\frac{\log(1/\delta)}{\varepsilon^2}\right).
\]

Nếu chọn \(\delta=n^{-c}\), ta được:

\[
m=O\left(\frac{c\log n}{\varepsilon^2}\right).
\]

Nếu \(c\) là một hằng số cố định, có thể viết \(O(\log n/\varepsilon^2)\), nhưng nên nói rõ hằng số ẩn phụ thuộc \(c\). Nếu người dùng yêu cầu \(c\) rất lớn, chi phí tăng tương ứng.

## 20. Mẫu viết một phát biểu whp đầy đủ

Một phát biểu nên cho biết:

1. Biến cố hoặc đại lượng được chặn.
2. Nguồn xác suất.
3. Các hằng số.
4. Kích thước ngưỡng.
5. Phụ thuộc tham số.

Ví dụ:

> Với mọi đầu vào cố định \(x\) có kích thước \(n\ge n_0\), xác suất lấy theo các bit ngẫu nhiên nội bộ của thuật toán. Tồn tại các hằng số \(C>0\), \(c>0\) và \(n_0\), độc lập với \(n\) và \(x\), sao cho:
>
> \[
> \Pr_R[T(x;R)\le Cn\log n]\ge1-n^{-c}.
> \]
>
> Các hằng số có thể phụ thuộc vào tham số cấu hình đã cố định. Đây là cận thời gian với xác suất cao cho từng đầu vào, không phải cận worst-case trên mọi chuỗi bit ngẫu nhiên.

Nếu cận chỉ đúng trung bình theo phân phối đầu vào, thay lượng từ “với mọi đầu vào cố định” bằng mô tả phân phối và ghi xác suất trên cả \(X,R\).

## 21. Những lỗi thường gặp

| Lỗi | Vì sao sai | Cách sửa |
|---|---|---|
| Đồng nhất \(1-o(1)\) với whp | \(o(1)\) có thể giảm chậm hơn mọi đa thức nghịch đảo | Ghi cận lỗi \(n^{-c}\) với \(c>0\) |
| Không nêu số mũ \(c\) | Không biết xác suất lỗi giảm nhanh đến đâu | Nêu \(c\) hoặc ít nhất \(c>0\) cố định |
| Cho phép \(c\) thay đổi theo \(n\) | Có thể làm cận không còn tiến về 0 | Giữ \(c\) độc lập với \(n\) |
| Bỏ hệ số \(C\) trong cận lỗi | Có thể sai ở kích thước hữu hạn | Giữ \(C\), hoặc giảm số mũ và nêu \(n_0\) |
| Giấu phụ thuộc \(\varepsilon,\delta\) trong \(O\) | Cận có thể không đồng đều khi tham số thay đổi | Ghi rõ tham số nào được giữ cố định |
| Dùng cận từng thành phần cho kết luận đồng thời | Xác suất lỗi tổng có thể tăng theo số thành phần | Áp dụng union bound và phân bổ ngân sách lỗi |
| Dùng Markov để kết luận cùng bậc với kỳ vọng whp | Markov thường cần ngưỡng lớn hơn một hệ số \(n^c\) | Dùng cận tập trung hoặc lập luận đuôi mạnh hơn |
| Không nói xác suất lấy theo đầu vào hay ngẫu nhiên nội bộ | Hai bảo đảm có thể rất khác nhau | Viết rõ \(\Pr_R\), \(\Pr_X\) hoặc \(\Pr_{X,R}\) |
| Xem whp là luôn đúng | Cận cho phép xác suất lỗi dương | Nêu mức lỗi và cơ chế xác minh nếu cần |
| Dùng định lý tập trung sai giả thiết | Cận có thể không còn đúng | Kiểm tra độc lập, giới hạn và các điều kiện của định lý |

## 22. Quy trình kiểm tra một cận xác suất

Khi đọc hoặc tự chứng minh một cận whp:

1. **Xác định sự kiện:** chính xác điều gì phải đúng?
2. **Định nghĩa biến ngẫu nhiên:** chi phí, số lần va chạm, số mẫu hay một đại lượng khác?
3. **Xác định nguồn ngẫu nhiên:** đầu vào, bit nội bộ hay cả hai?
4. **Viết xác suất lỗi:** \(\Pr(\neg E_n)\) hoặc \(\Pr[X_n>Cf(n)]\).
5. **Giữ các hằng số:** không bỏ hệ số hoặc số mũ khi chưa có lập luận.
6. **Kiểm tra lượng từ:** các hằng số có độc lập với \(n\) không?
7. **Kiểm tra tham số:** \(\varepsilon,\delta\) được cố định hay thay đổi theo \(n\)?
8. **Kiểm tra ngưỡng:** cận đúng từ \(n_0\) nào?
9. **Kết hợp sự kiện:** nếu cần nhiều tính chất cùng đúng, dùng union bound.
10. **So sánh tốc độ:** phân biệt \(1-o(1)\), \(1-n^{-c}\) và \(1-e^{-\Omega(n^\alpha)}\).
11. **Kiểm tra giả thiết định lý:** độc lập, giới hạn biến, kỳ vọng hữu hạn và các điều kiện khác.
12. **Viết kết luận đủ nghĩa:** nêu rõ expected, worst-case hay whp.

## 23. Bài tập tự kiểm tra

### Bài 1

Một sự kiện có xác suất xảy ra ít nhất \(1-1/n^3\) với mọi \(n\) đủ lớn. Có thể gọi là xảy ra whp theo quy ước đa thức không?

**Đáp án:** Có. Chọn \(c=3\).

### Bài 2

Xác suất lỗi là \(1/\log n\). Nó có phải là \(n^{-\Omega(1)}\) không?

**Đáp án:** Không. Nó tiến về 0 nhưng chậm hơn mọi \(n^{-c}\) với \(c>0\) cố định.

### Bài 3

Nếu \(\Pr(\text{lỗi})\le 20n^{-5}\), hãy cho một cận dạng \(n^{-c}\) đơn giản hơn với \(c<5\).

**Đáp án:** Chọn \(c=4\). Khi \(n\ge20\), \(20n^{-5}\le n^{-4}\).

### Bài 4

Có \(n^2\) sự kiện, mỗi sự kiện có xác suất lỗi không vượt \(n^{-5}\). Union bound cho xác suất có ít nhất một lỗi không vượt bao nhiêu?

**Đáp án:**

\[
n^2n^{-5}=n^{-3}.
\]

### Bài 5

Hoeffding cho \(m\) mẫu độc lập trong \([0,1]\) có:

\[
\Pr(|\overline X-\mu|\ge\varepsilon)
\le2e^{-2m\varepsilon^2}.
\]

Muốn xác suất lỗi không vượt \(\delta\), cần \(m\) ít nhất bao nhiêu?

**Đáp án:**

\[
m\ge\frac{\ln(2/\delta)}{2\varepsilon^2}.
\]

### Bài 6

Nếu \(\mathbb E[X]\le f(n)\), có thể kết luận \(X=O(f(n))\) whp chỉ bằng Markov không?

**Đáp án:** Không. Markov chỉ cho \(\Pr[X\ge n^c f(n)]\le n^{-c}\) với ngưỡng lớn hơn theo \(n^c\), chứ không cho cận cùng bậc \(f(n)\).

### Bài 7

Phát biểu nào mạnh hơn: “đúng với xác suất \(1-o(1)\)” hay “đúng với xác suất ít nhất \(1-n^{-2}\)”?

**Đáp án:** Cận \(1-n^{-2}\) mạnh hơn vì nó chỉ rõ tốc độ giảm của xác suất lỗi. Nó cũng kéo theo \(1-o(1)\).

## 24. Kết luận

“Với xác suất cao” cần được định nghĩa bằng một cận lỗi cụ thể. Theo quy ước đa thức phổ biến, sự kiện \(E_n\) xảy ra whp nếu xác suất lỗi không vượt \(n^{-c}\) với một hằng số \(c>0\) cố định khi \(n\) đủ lớn. Điều này mạnh hơn việc chỉ nói xác suất tiến về 1, nhưng yếu hơn bảo đảm đúng tuyệt đối.

Một phát biểu xác suất đầy đủ phải giữ các hằng số nhân, số mũ lỗi, ngưỡng \(n_0\), nguồn ngẫu nhiên và phụ thuộc tham số. Khi kết hợp nhiều sự kiện, phải tính tổng ngân sách lỗi bằng union bound; khi dùng bất đẳng thức tập trung, phải kiểm tra đúng các giả thiết và hằng số. Viết rõ lượng từ và cận lỗi giúp phân biệt bảo đảm theo từng đầu vào với trung bình theo phân phối, đồng thời biến một cụm từ định tính thành một kết quả có thể kiểm tra và áp dụng.
