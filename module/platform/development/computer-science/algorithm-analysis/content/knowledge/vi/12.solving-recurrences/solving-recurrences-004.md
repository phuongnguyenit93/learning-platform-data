# Độ cao cây, số lá và vai trò của điều kiện cơ sở

*Chương: Giải truy hồi*

Khi một thuật toán gọi đệ quy, ta có thể biểu diễn các lời gọi thành một cây: gốc là lời gọi ban đầu, mỗi nút con là một lời gọi được tạo ra, còn lá là những lời gọi đã chạm điều kiện dừng. Cây này cho biết hai đại lượng khác nhau: **độ cao** mô tả chuỗi lời gọi dài nhất; **số lá** mô tả có bao nhiêu bài toán con được giải trực tiếp ở điều kiện cơ sở.

Hai đại lượng không thể thay thế cho nhau. Một cây có thể rất cao nhưng chỉ có một lá, như đệ quy giảm một đơn vị với một lời gọi con. Một cây khác có độ cao nhỏ nhưng có rất nhiều lá, như chia bài toán thành hai nửa ở mỗi mức. Tổng thời gian còn phụ thuộc chi phí tại các nút trong và chi phí ở các lá.

Điều kiện cơ sở quyết định khi nào cây dừng, kích thước bài toán ở lá và số mức đệ quy. Nếu bỏ qua điều kiện cơ sở hoặc coi chi phí ở lá luôn bằng hằng số mà không kiểm tra, ta có thể đếm sai cả thời gian lẫn bộ nhớ.

Bài học này thuộc module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời kết hợp cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào. Cây đệ quy giúp chuyển cấu trúc lời gọi thành phép đếm nút, lá, độ sâu và tổng chi phí.

## 1. Cây đệ quy biểu diễn các lời gọi như thế nào?

Xét một hàm xử lý bài toán kích thước \(n\). Mỗi lần hàm gọi lại chính nó, ta tạo một nút con trong cây:

- Nút gốc biểu diễn lời gọi với kích thước ban đầu \(n\).
- Nút ở độ sâu \(j\) biểu diễn một bài toán con sau \(j\) lần phân rã.
- Nút trong là lời gọi còn tạo ra ít nhất một lời gọi con.
- Nút lá là lời gọi không tạo thêm lời gọi đệ quy, thường vì kích thước đã đạt điều kiện cơ sở.

Ví dụ, nếu:

\[
T(n)=2T(n/2)+\Theta(1),
\]

thì mỗi nút trong tạo hai nút con, mỗi bài toán con có kích thước bằng một nửa bài toán cha. Với \(n=8\) và điều kiện cơ sở \(n=1\), cây có dạng:

~~~text
                         8
                    /         \
                   4           4
                 /   \       /   \
                2     2     2     2
               / \   / \   / \   / \
              1   1 1   1 1   1 1   1
~~~

Độ cao tính theo số cạnh từ gốc đến lá là 3. Cây có 8 lá và 15 nút nếu tính cả nút trong lẫn nút lá.

Một cây đệ quy không nhất thiết cân bằng hoặc có cùng số con ở mọi nút. Khi đó, độ cao là độ dài của đường đi dài nhất từ gốc đến một lá; số lá là tổng số nút kết thúc trên mọi nhánh.

## 2. Phân biệt độ cao, độ sâu và số lá

Ba khái niệm thường được dùng khi phân tích cây:

- **Độ sâu của một nút:** số cạnh từ gốc đến nút đó.
- **Độ cao của cây:** độ sâu lớn nhất của một lá, tức số cạnh trên đường đi dài nhất từ gốc đến lá.
- **Số lá:** số nút không có con.

Nếu quy ước đếm số mức thay vì số cạnh, cây có độ cao \(h\) cạnh sẽ có \(h+1\) mức. Cần nêu quy ước để tránh lệch một đơn vị trong công thức.

Ví dụ, một chuỗi lời gọi:

~~~text
8
|
4
|
2
|
1
~~~

có độ cao 3 cạnh, 4 mức và đúng 1 lá. Cây nhị phân đầy đủ ở ví dụ trước cũng có độ cao 3 cạnh nhưng có 8 lá.

Vì vậy, chỉ biết độ cao chưa đủ để biết tổng số lời gọi. Ta cần biết thêm cấu trúc phân nhánh hoặc số nút ở từng mức.

## 3. Độ cao khi kích thước giảm một đơn vị

Xét truy hồi:

\[
T(n)=T(n-1)+f(n),
\]

với điều kiện cơ sở khi \(n\le n_0\), trong đó \(n_0\) là hằng số.

Mỗi lời gọi tạo đúng một lời gọi con có kích thước nhỏ hơn 1. Kích thước dọc theo cây là:

\[
n,\ n-1,\ n-2,\ \ldots,\ n_0.
\]

Số cạnh từ gốc đến lá là:

\[
h=n-n_0.
\]

Do đó:

\[
h=\Theta(n).
\]

Cây chỉ có một nhánh, nên số lá bằng 1. Tổng số nút là \(h+1=\Theta(n)\).

Nếu chi phí mỗi nút là \(\Theta(1)\), tổng thời gian là \(\Theta(n)\). Nếu chi phí tại nút kích thước \(i\) là \(\Theta(i)\), tổng thời gian là:

\[
\sum_{i=n_0+1}^{n}\Theta(i)=\Theta(n^2).
\]

Độ cao vẫn là \(\Theta(n)\) trong cả hai trường hợp; điều thay đổi là chi phí tại mỗi nút.

## 4. Độ cao khi kích thước giảm theo hệ số

Xét một lời gọi con có kích thước xấp xỉ \(n/b\), với \(b>1\) là hằng số:

\[
T(n)=T(\lceil n/b\rceil)+f(n).
\]

Giả sử điều kiện cơ sở là \(n\le n_0\), và ngưỡng \(n_0\) được chọn sao cho mọi kích thước lớn hơn ngưỡng đều giảm thật sự sau một lời gọi.

Sau \(j\) mức, kích thước xấp xỉ:

\[
n_j\approx\frac{n}{b^j}.
\]

Ta dừng khi \(n_j\le n_0\):

\[
\frac{n}{b^j}\le n_0.
\]

Suy ra:

\[
j\ge\log_b(n/n_0).
\]

Vì vậy độ cao là:

\[
\boxed{h=\Theta(\log_b n)=\Theta(\log n)}
\]

khi \(b,n_0\) là các hằng số độc lập với \(n\).

Vì mỗi nút chỉ có một con, cây vẫn có đúng một lá. Tổng số nút là \(h+1=\Theta(\log n)\).

Đây là lý do truy hồi \(T(n)=T(n/2)+\Theta(1)\) có thời gian \(\Theta(\log n)\): không phải vì có nhiều lá, mà vì có một chuỗi dài \(\Theta(\log n)\) nút, mỗi nút tốn hằng số.

## 5. Độ cao và số lá của cây có a nhánh

Xét truy hồi chuẩn:

\[
T(n)=aT(n/b)+f(n),
\]

với \(a\ge2\) và \(b>1\) là các hằng số. Mỗi nút trong tạo \(a\) nút con có kích thước xấp xỉ \(n/b\).

Nếu kích thước giảm đều và tất cả nhánh dừng ở cùng độ sâu \(h\), số nút ở mức \(j\) là:

\[
N_j=a^j.
\]

Độ cao vẫn do kích thước bài toán con quyết định:

\[
h\approx\log_b(n/n_0).
\]

Ở mức cuối, số lá là:

\[
\boxed{L=a^h.}
\]

Thay \(h\approx\log_b(n/n_0)\):

\[
L\approx a^{\log_b(n/n_0)}
=\left(\frac{n}{n_0}\right)^{\log_b a}.
\]

Vì \(n_0\) là hằng số:

\[
\boxed{L=\Theta(n^{\log_b a}).}
\]

Đây là số lá của cây phân nhánh đều với các giả thiết vừa nêu. Nó không phải công thức áp dụng tự động cho cây có số nhánh thay đổi hoặc độ sâu lá không bằng nhau.

### 5.1. Ví dụ cây nhị phân

Với \(a=2,b=2,n_0=1\), ta có:

\[
h=\log_2 n,\qquad L=2^h=n.
\]

Số nút ở các mức lần lượt là:

\[
1,2,4,\ldots,n.
\]

Tổng số nút:

\[
N=1+2+4+\cdots+n=2n-1.
\]

Do đó cây có \(n\) lá, \(n-1\) nút trong và \(2n-1\) nút tổng cộng.

### 5.2. Ví dụ cây có ba nhánh

Nếu mỗi nút trong tạo 3 bài toán con, mỗi bài toán con giảm kích thước còn một nửa, thì:

\[
h=\Theta(\log_2 n),\qquad
L=\Theta(3^{\log_2 n})=\Theta(n^{\log_2 3}).
\]

Số lá tăng nhanh hơn tuyến tính theo \(n\), vì mỗi mức nhân số nhánh lên 3 trong khi kích thước mỗi bài toán chỉ giảm một nửa.

## 6. Số nút trong và tổng số nút

Với cây đầy đủ có \(a\) con ở mỗi nút trong và tất cả lá ở độ sâu \(h\):

- Mức 0 có \(1\) nút.
- Mức 1 có \(a\) nút.
- Mức 2 có \(a^2\) nút.
- Mức \(j\) có \(a^j\) nút.
- Mức \(h\) có \(a^h\) lá.

Tổng số nút là:

\[
N=1+a+a^2+\cdots+a^h.
\]

Với \(a>1\), tổng hình học cho:

\[
\boxed{N=\frac{a^{h+1}-1}{a-1}.}
\]

Số nút trong là tổng các mức từ 0 đến \(h-1\):

\[
I=1+a+\cdots+a^{h-1}
=\frac{a^h-1}{a-1}.
\]

Số lá:

\[
L=a^h.
\]

Do đó:

\[
N=I+L.
\]

Với \(a\) cố định lớn hơn 1, \(N=\Theta(a^h)=\Theta(L)\). Tổng số nút cùng bậc với số lá.

Trường hợp \(a=1\) là cây một nhánh, không dùng công thức chia cho \(a-1\). Khi đó có \(h+1\) nút, một lá và \(h\) nút trong.

## 7. Vì sao điều kiện cơ sở quyết định cây đệ quy?

Điều kiện cơ sở xác định thời điểm một lời gọi trở thành lá. Một định nghĩa thường gặp là:

\[
T(n)=
\begin{cases}
g(n),&n\le n_0,\\
\text{chi phí hiện tại}+\text{chi phí các lời gọi con},&n>n_0.
\end{cases}
\]

Trong đó:

- \(n_0\) là ngưỡng dừng.
- \(g(n)\) là chi phí giải trực tiếp bài toán ở kích thước cơ sở.
- Các lời gọi ở kích thước không vượt ngưỡng không tạo thêm con.

Điều kiện cơ sở có ba vai trò:

1. **Bảo đảm kết thúc:** mỗi đường đi phải đến một kích thước thỏa điều kiện dừng.
2. **Xác định độ cao:** thay đổi ngưỡng dừng làm thay đổi số mức đệ quy.
3. **Xác định chi phí lá:** mỗi lá có thể tốn hằng số hoặc chi phí phụ thuộc kích thước còn lại.

Không được chỉ ghi “khi \(n\) nhỏ thì dừng”. Cần định nghĩa ngưỡng cụ thể hoặc một điều kiện có thể kiểm tra, và chứng minh kích thước giảm sẽ đạt điều kiện đó.

## 8. Ngưỡng cơ sở hằng số và ngưỡng phụ thuộc n

Nếu \(n_0\) là hằng số độc lập với kích thước đầu vào, thay đổi \(n_0\) từ 1 thành 8 hoặc 32 thường chỉ thay đổi hằng số trong độ cao:

\[
\log_b(n/n_0)=\log_b n-\log_b n_0
=\Theta(\log n).
\]

Tuy nhiên, nếu ngưỡng cơ sở cũng tăng theo \(n\), độ cao có thể thay đổi về bậc.

Ví dụ, giả sử dừng khi:

\[
n_j\le n^\alpha,\qquad 0<\alpha<1.
\]

Với mỗi mức kích thước giảm theo \(b\), số mức xấp xỉ thỏa:

\[
\frac{n}{b^h}\le n^\alpha.
\]

Suy ra:

\[
h\ge(1-\alpha)\log_b n.
\]

Độ cao vẫn là \(\Theta(\log n)\) nếu \(\alpha\) là hằng số nhỏ hơn 1, nhưng hệ số trước logarit thay đổi. Nếu ngưỡng tăng gần bằng \(n\), số mức có thể rất nhỏ; khi ngưỡng bằng \(n\), lời gọi gốc đã là cơ sở và không có nhánh đệ quy.

Với cây có \(a\) nhánh đều, số lá khi dừng ở ngưỡng \(n^\alpha\) xấp xỉ:

\[
L=a^h
=n^{(1-\alpha)\log_b a}.
\]

Do đó ngưỡng cơ sở có thể ảnh hưởng cả số lá, không chỉ số mức.

## 9. Chi phí ở lá không phải lúc nào cũng là hằng số

Một giả thiết thường dùng là mỗi bài toán cơ sở có kích thước không vượt một hằng số, và được giải trong thời gian \(O(1)\). Khi đó tổng chi phí ở lá tỷ lệ với số lá:

\[
T_{\mathrm{lá}}=\Theta(L).
\]

Nhưng nếu thuật toán dừng ở kích thước \(n_0\) mà \(n_0\) không phải hằng số, hoặc lời giải cơ sở thực hiện một công việc phụ thuộc kích thước, ta phải tính riêng.

Gọi \(g(m)\) là chi phí giải trực tiếp một lá có kích thước \(m\). Tổng chi phí lá là:

\[
T_{\mathrm{lá}}=\sum_{u\in\mathcal L}g(m_u),
\]

trong đó \(\mathcal L\) là tập lá và \(m_u\) là kích thước bài toán tại lá \(u\).

Nếu mọi lá có cùng kích thước \(m_0\), công thức rút gọn thành:

\[
T_{\mathrm{lá}}=L\cdot g(m_0).
\]

Ví dụ, nếu có \(n\) lá và mỗi lá giải trực tiếp tối đa 32 phần tử bằng insertion sort, chi phí mỗi lá là hằng số theo \(n\), nên tổng chi phí lá là \(\Theta(n)\). Nếu ngưỡng cơ sở là \(\sqrt n\), chi phí mỗi lá có thể tăng theo \(n\), và không thể xem nó là hằng số.

## 10. Tổng chi phí trên cây đệ quy

Để tính thời gian, hãy cộng chi phí của mọi nút, không chỉ đếm lá hoặc độ cao.

Với truy hồi:

\[
T(n)=aT(n/b)+f(n),
\]

giả sử cây phân nhánh đều, dừng ở kích thước hằng số và \(h\) là số mức cạnh từ gốc đến lá. Ở mức \(j\):

- Có \(a^j\) nút.
- Mỗi nút xử lý bài toán kích thước xấp xỉ \(n/b^j\).
- Mỗi nút tốn \(f(n/b^j)\) ngoài các lời gọi con.

Chi phí của mức \(j\) là:

\[
C_j=a^j f(n/b^j).
\]

Tổng chi phí:

\[
\boxed{
T(n)=\sum_{j=0}^{h-1}a^j f(n/b^j)+L\cdot\Theta(1)
}
\]

với \(L=a^h\) nếu mọi lá có chi phí hằng số.

Công thức cho thấy ba thành phần phải được xét riêng:

1. Độ cao \(h\): có bao nhiêu mức.
2. Số nút mỗi mức \(a^j\): có bao nhiêu bài toán con ở mức đó.
3. Chi phí mỗi nút \(f(n/b^j)\): mỗi bài toán con làm bao nhiêu việc.

## 11. Ví dụ: hai nhánh, chi phí mỗi nút hằng số

Xét:

\[
T(n)=2T(n/2)+\Theta(1),\qquad T(1)=\Theta(1).
\]

Độ cao:

\[
h=\log_2 n.
\]

Số lá:

\[
L=2^h=n.
\]

Số nút trong:

\[
I=1+2+\cdots+2^{h-1}=n-1.
\]

Mỗi nút tốn hằng số, nên tổng chi phí tỷ lệ tổng số nút:

\[
T(n)=\Theta(I+L)=\Theta(n).
\]

Nếu chỉ nhìn độ cao, ta có thể nhầm kết quả là \(O(\log n)\). Nhưng ở mỗi mức, số lời gọi tăng gấp đôi; tổng số lời gọi là tuyến tính.

## 12. Ví dụ: hai nhánh, chi phí mỗi nút tuyến tính

Xét:

\[
T(n)=2T(n/2)+\Theta(n).
\]

Ở mức \(j\), có \(2^j\) nút, mỗi nút có kích thước \(n/2^j\). Tổng chi phí mức đó:

\[
C_j=2^j\cdot\Theta(n/2^j)=\Theta(n).
\]

Có \(\Theta(\log n)\) mức trong, mỗi mức tốn \(\Theta(n)\). Chi phí lá cũng là \(\Theta(n)\) nếu mỗi lá tốn hằng số:

\[
T(n)=\Theta(n\log n).
\]

Độ cao là logarit và số lá là tuyến tính, nhưng tổng chi phí còn có \(n\) công việc ở mỗi mức. Đây là dạng truy hồi quen thuộc của merge sort.

## 13. Ví dụ: một nhánh, độ cao logarit nhưng chỉ một lá

Xét:

\[
T(n)=T(n/2)+\Theta(1).
\]

Độ cao là \(\Theta(\log n)\). Mỗi nút chỉ tạo một nút con, nên số lá đúng bằng 1. Số nút tổng cộng là \(\Theta(\log n)\).

Tổng thời gian:

\[
T(n)=\Theta(\log n).
\]

So sánh với truy hồi hai nhánh \(2T(n/2)+\Theta(1)\): hai cây có cùng độ cao, nhưng số lá và tổng số nút khác nhau:

| Truy hồi | Độ cao | Số lá | Tổng thời gian |
|---|---:|---:|---:|
| \(T(n)=T(n/2)+1\) | \(\Theta(\log n)\) | 1 | \(\Theta(\log n)\) |
| \(T(n)=2T(n/2)+1\) | \(\Theta(\log n)\) | \(\Theta(n)\) | \(\Theta(n)\) |

## 14. Trường hợp chi phí mỗi nút là n^k

Với truy hồi:

\[
T(n)=aT(n/b)+\Theta(n^k),\qquad k>0,
\]

chi phí mức \(j\) là:

\[
C_j=\Theta\left(a^j(n/b^j)^k\right)
=\Theta\left(n^k(a/b^k)^j\right).
\]

Đặt \(q=a/b^k\). Tổng chi phí các mức phụ thuộc q:

- Nếu \(q<1\), chi phí giảm theo cấp số nhân; mức gốc chi phối và \(T(n)=\Theta(n^k)\).
- Nếu \(q=1\), mỗi mức tốn \(\Theta(n^k)\); có \(\Theta(\log n)\) mức nên \(T(n)=\Theta(n^k\log n)\).
- Nếu \(q>1\), chi phí tăng dần về các mức lá; tổng có cùng bậc với số lá, \(T(n)=\Theta(n^{\log_b a})\), khi chi phí lá là hằng số.

Đây là cách nhìn bằng cây đệ quy cho một trường hợp của định lý Master. Điều kiện về \(f(n)\), số nhánh, kích thước con và chi phí cơ sở phải phù hợp; không áp dụng bảng này máy móc cho mọi truy hồi.

## 15. Cây không cân bằng và số lá không đều

Không phải mọi bài toán con đều có kích thước \(n/b\). Một nút có thể tạo các bài toán con với kích thước khác nhau, ví dụ:

\[
T(n)=T(n/3)+T(2n/3)+f(n).
\]

Ở đây mỗi nút có hai con, nhưng một con lớn hơn con còn lại. Độ cao được quyết định bởi nhánh dài nhất. Nếu nhánh lớn nhất có kích thước không vượt \(\rho n\), với \(0<\rho<1\), thì sau \(h\) mức kích thước trên nhánh đó không vượt \(\rho^h n\). Để đạt ngưỡng hằng số, cần:

\[
h=O(\log n).
\]

Số lá không nhất thiết bằng \(2^h\), vì các nhánh có thể dừng ở độ sâu khác nhau. Nếu mỗi nút trong có tối đa \(a\) con và độ cao là \(h\), số lá không vượt quá \(a^h\). Cận này là cực đại có thể đạt trong cây phân nhánh đầy đủ đến độ sâu \(h\), không phải công thức chính xác cho mọi cây.

### 15.1. Ví dụ chia đoạn thành một phần ba và hai phần ba

Giả sử một đoạn gồm \(n\) phần tử được chia thành hai đoạn con rời nhau có kích thước xấp xỉ \(n/3\) và \(2n/3\). Quá trình tiếp tục đến khi mỗi đoạn có kích thước không vượt một hằng số.

Mỗi lá tương ứng với một đoạn con rời nhau; tổng kích thước các đoạn ở lá bằng \(n\). Nếu mỗi lá có kích thước từ 1 đến một hằng số \(n_0\), số lá nằm giữa \(n/n_0\) và \(n\), nên:

\[
L=\Theta(n).
\]

Độ cao là \(\Theta(\log n)\), nhưng số lá là \(\Theta(n)\). Cần dùng tính chất các đoạn con rời nhau và phủ toàn bộ đầu vào để suy ra số lá; không thể chỉ lấy \(2^h\) khi độ sâu lá khác nhau.

## 16. Điều kiện cơ sở và tính đúng đắn của đệ quy

Điều kiện cơ sở không chỉ là một chi tiết để công thức dừng. Nó là một phần của chứng minh tính đúng đắn.

Một định nghĩa đệ quy đúng thường cần:

1. **Trường hợp cơ sở đúng:** khi đầu vào nhỏ, kết quả trả về phải đúng theo đặc tả.
2. **Bước đệ quy giảm:** mỗi lời gọi con có thước đo nhỏ hơn theo một quan hệ well-founded, chẳng hạn số nguyên không âm giảm nghiêm ngặt.
3. **Bước kết hợp đúng:** nếu các kết quả con đúng, thao tác tại lời gọi hiện tại phải tạo ra kết quả đúng cho bài toán lớn hơn.
4. **Đạt cơ sở:** không có đường đi vô hạn mà kích thước không tiến đến miền dừng.

Ví dụ, hàm giai thừa:

~~~python
def factorial(n):
    if n <= 1:
        return 1
    return n * factorial(n - 1)
~~~

Điều kiện cơ sở \(n\le1\) xác định kết quả cho 0 và 1. Với \(n\ge2\), tham số giảm một đơn vị nên cuối cùng đạt cơ sở. Nếu bỏ điều kiện cơ sở, lời gọi tiếp tục giảm mãi và không trả về.

Một điều kiện cơ sở sai cũng có thể làm thuật toán kết thúc nhưng trả kết quả sai. Ví dụ trả 0 cho \(n=1\) trong hàm giai thừa sẽ làm sai mọi đầu vào dương.

## 17. Điều kiện cơ sở ảnh hưởng bộ nhớ ngăn xếp

Nếu mỗi nút tạo đúng một lời gọi con, số khung lời gọi đồng thời trên đường đi sâu nhất xấp xỉ độ cao cộng một:

\[
S_{\mathrm{stack}}(n)=\Theta(h)
\]

nếu mỗi khung chiếm bộ nhớ hằng số.

- Giảm một đơn vị đến ngưỡng hằng số: \(h=\Theta(n)\), ngăn xếp \(O(n)\).
- Giảm theo hệ số đến ngưỡng hằng số: \(h=\Theta(\log n)\), ngăn xếp \(O(\log n)\).

Với nhiều nhánh được gọi tuần tự, độ sâu ngăn xếp vẫn do đường đi sâu nhất quyết định, không phải tổng số lá. Ví dụ merge sort gọi sắp xếp nửa trái xong rồi mới gọi nửa phải, nên ngăn xếp có thể là \(O(\log n)\), dù cây có \(\Theta(n)\) lá.

Nếu các nhánh được thực thi song song, nhiều lời gọi ở cùng mức có thể đồng thời còn sống. Khi đó bộ nhớ đỉnh có thể phụ thuộc số nhánh đang chạy và dữ liệu trung gian, không chỉ độ cao.

## 18. Chọn ngưỡng cơ sở trong triển khai

Trong lý thuyết, ngưỡng cơ sở thường được xem là hằng số. Trong cài đặt thực tế, ngưỡng có thể được chọn để giảm chi phí gọi hàm và quản lý bộ nhớ.

Ví dụ, một thuật toán chia để trị có thể tiếp tục chia khi kích thước lớn hơn 32, rồi dùng insertion sort trực tiếp cho đoạn có tối đa 32 phần tử.

Nếu 32 là hằng số cố định, số phần tử ở mỗi lá bị chặn bởi 32; chi phí giải mỗi lá là hằng số theo \(n\). Việc thay ngưỡng 16 thành 32 có thể thay đổi hằng số chạy thực tế nhưng không đổi bậc tiệm cận.

Tuy nhiên, ngưỡng cần được chọn phù hợp với thuật toán:

- Nếu điều kiện dừng quá nhỏ, chi phí lời gọi đệ quy và cấp phát có thể lớn.
- Nếu điều kiện dừng quá lớn, thuật toán cơ sở có thể làm nhiều công việc hơn ở mỗi lá.
- Nếu ngưỡng phụ thuộc \(n\), phải đưa sự phụ thuộc đó vào phép tính độ cao, số lá và chi phí lá.

Không được kết luận số lá là \(n^{\log_b a}\) nếu chưa xác định độ sâu dừng và giả thiết phân nhánh đều.

## 19. Quy trình phân tích một cây đệ quy

Khi gặp một truy hồi, hãy làm theo thứ tự:

1. **Viết điều kiện cơ sở.** Xác định ngưỡng dừng và chi phí giải trực tiếp.
2. **Xác định số nhánh.** Mỗi nút tạo một, hai hay nhiều lời gọi con?
3. **Xác định kích thước con.** Mỗi nhánh có kích thước \(n/b\), \(n-1\), hay kích thước khác nhau?
4. **Tính độ cao.** Xét đường đi dài nhất cho đến khi kích thước đạt ngưỡng.
5. **Đếm số nút mỗi mức.** Với cây đều có \(a\) con, mức \(j\) có \(a^j\) nút.
6. **Đếm số lá.** Dùng số nhánh và độ sâu nếu cây đều; nếu không, xét cấu trúc và độ sâu từng nhánh.
7. **Tính chi phí ở nút trong.** Cộng \(f(\text{kích thước nút})\) trên mọi nút.
8. **Tính chi phí lá.** Nhân số lá với chi phí mỗi lá chỉ khi các lá có chi phí cùng bậc; nếu khác, phải cộng riêng.
9. **Tính bộ nhớ ngăn xếp.** Dựa vào độ sâu đường đi; nếu chạy song song, xét số nhánh sống đồng thời.
10. **Kiểm tra giả thiết.** Xác nhận ngưỡng là hằng số hay biến thiên, phép làm tròn, số nhánh và chi phí phép toán.

## 20. Những lỗi thường gặp

| Lỗi | Vì sao sai | Cách sửa |
|---|---|---|
| Đồng nhất độ cao với số lá | Cây cao có thể chỉ có một lá hoặc rất nhiều lá | Đếm độ sâu và phân nhánh riêng |
| Chỉ tính số mức để suy ra tổng thời gian | Bỏ qua số nút ở mỗi mức và chi phí tại mỗi nút | Cộng chi phí toàn bộ mức |
| Cho rằng cây nhị phân cao \(h\) luôn có \(2^h\) lá | Chỉ đúng khi cây phân nhánh đầy đủ đến cùng độ sâu | Xét cấu trúc cây và độ sâu lá |
| Bỏ qua điều kiện cơ sở | Không xác định được cây dừng ở đâu | Nêu ngưỡng và chi phí cơ sở |
| Mặc định mỗi lá tốn \(O(1)\) | Kích thước hoặc công việc tại lá có thể tăng | Viết \(g(m)\) và cộng chi phí các lá |
| Dùng ngưỡng phụ thuộc \(n\) như hằng số | Có thể làm đổi độ cao và số lá | Thay ngưỡng vào phương trình dừng |
| Dùng số lá để suy ra bộ nhớ ngăn xếp | Các nhánh có thể được thực thi tuần tự | Dùng độ sâu cho stack; phân tích bộ nhớ sống riêng |
| Bỏ qua nhánh lớn nhất trong cây không cân bằng | Độ cao do đường đi dài nhất quyết định | Tính kích thước theo từng nhánh |
| Nhầm một nhánh với nhiều nhánh | Số nút và tổng chi phí khác nhau | Giữ hệ số số lời gọi con trong truy hồi |

## 21. Bài tập tự kiểm tra

### Bài 1

Một thuật toán gọi đúng một bài toán con có kích thước \(n-1\) cho đến khi \(n=1\). Độ cao, số lá và số nút là bao nhiêu?

**Đáp án:** Độ cao \(n-1=\Theta(n)\) cạnh, một lá và \(n\) nút nếu tính cả gốc và lá.

### Bài 2

Một cây đầy đủ có 2 con ở mỗi nút trong và mọi lá ở độ sâu 4. Hãy tính số lá và tổng số nút.

**Đáp án:** Số lá \(2^4=16\). Tổng số nút \(1+2+4+8+16=31\).

### Bài 3

Với \(T(n)=2T(n/2)+1\), điều kiện cơ sở \(T(1)=1\), hãy nêu độ cao, số lá và bậc thời gian.

**Đáp án:** Độ cao \(\log_2 n\), số lá \(n\), tổng số nút \(2n-1\). Mỗi nút tốn hằng số nên thời gian \(\Theta(n)\).

### Bài 4

Với \(T(n)=T(n/2)+1\), vì sao số lá bằng 1 dù độ cao là \(\Theta(\log n)\)?

**Đáp án:** Mỗi nút chỉ tạo đúng một nút con. Cây là một chuỗi lời gọi, không phân nhánh; chỉ có một lời gọi đạt điều kiện cơ sở.

### Bài 5

Một cây có tối đa 3 con ở mỗi nút và độ cao \(h\). Cận trên đơn giản cho số lá là gì?

**Đáp án:** Không vượt \(3^h\), nếu độ sâu được tính bằng số cạnh và mọi lá đều có độ sâu không vượt \(h\). Cận đạt được khi cây có 3 con ở mọi nút cho đến độ sâu \(h\).

### Bài 6

Một thuật toán chia đều đầu vào thành các đoạn con đến khi mỗi đoạn có kích thước không vượt 16. Nếu mỗi nút tạo hai con và \(n\) là lũy thừa của 2, độ cao có bậc nào?

**Đáp án:** \(h=\log_2(n/16)=\Theta(\log n)\). Ngưỡng 16 là hằng số nên không đổi bậc độ cao.

### Bài 7

Vì sao số lá không đủ để xác định bộ nhớ ngăn xếp của merge sort?

**Đáp án:** Các nhánh thường được gọi tuần tự. Số lá tổng cộng là \(\Theta(n)\), nhưng tại một thời điểm chỉ có một đường đệ quy sâu khoảng \(\Theta(\log n)\) cùng các khung cha còn sống. Vì vậy stack là \(O(\log n)\), không phải \(O(n)\).

## 22. Kết luận

Độ cao của cây đệ quy đếm số bước trên đường đi dài nhất từ lời gọi gốc đến điều kiện cơ sở. Số lá đếm số bài toán được giải trực tiếp ở các điểm dừng. Với một nhánh giảm một đơn vị, cây có độ cao tuyến tính và một lá; với một nhánh giảm theo hệ số, cây có độ cao logarit và vẫn chỉ một lá; với \(a\) nhánh đều giảm theo hệ số, độ cao là \(\Theta(\log n)\) còn số lá có thể là \(\Theta(n^{\log_b a})\).

Điều kiện cơ sở xác định khi nào cây dừng, kích thước ở lá và chi phí giải trực tiếp. Để tính thời gian, phải cộng chi phí ở mọi nút và mọi lá; để tính bộ nhớ ngăn xếp, phải xét độ sâu và số lời gọi còn sống đồng thời. Luôn phân biệt độ cao, số lá, tổng số nút và chi phí mỗi nút, đặc biệt khi cây không cân bằng hoặc ngưỡng dừng phụ thuộc kích thước đầu vào.
