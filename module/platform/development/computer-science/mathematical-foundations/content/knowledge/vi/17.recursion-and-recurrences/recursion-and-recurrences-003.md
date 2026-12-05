# Giải truy hồi bằng khai triển lặp

Một thuật toán đệ quy thường giải bài toán kích thước `n` bằng cách gọi lại chính nó trên những bài toán nhỏ hơn. Để phân tích thời gian chạy, ta mô tả chi phí bằng một **phương trình truy hồi** (*recurrence relation*). Giải truy hồi bằng khai triển lặp là phương pháp thay biểu thức ở vế phải nhiều lần, nhận ra mẫu xuất hiện, rồi tiếp tục cho đến khi chạm điều kiện cơ sở.

Phương pháp này giúp biến một định nghĩa đệ quy thành tổng các chi phí ở từng bước hoặc từng mức. Sau khi khai triển, ta có thể dùng tổng cấp số cộng, cấp số nhân và các cận tiệm cận để tìm công thức đóng hoặc bậc tăng trưởng. Đây là cầu nối giữa đệ quy, tổng dãy và phân tích thuật toán trong module `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS`.

## 1. Phương trình truy hồi và điều kiện cơ sở

Một phương trình truy hồi xác định một dãy hoặc hàm thông qua giá trị ở những đầu vào khác. Ví dụ:

\[
T(n)=T(n-1)+3,\qquad T(1)=2.
\]

Quy tắc nói rằng để tính `T(n)`, ta lấy giá trị trước đó `T(n-1)` rồi cộng 3. Giá trị `T(1)=2` là **điều kiện cơ sở** (*base case*), giúp xác định duy nhất dãy.

Trong phân tích thuật toán, `T(n)` thường là số phép toán hoặc thời gian chạy với đầu vào kích thước `n`. Một truy hồi cần có đủ thông tin:

- **Quan hệ truy hồi:** cách biểu diễn `T(n)` qua các giá trị nhỏ hơn.
- **Điều kiện cơ sở:** giá trị tại kích thước nhỏ mà quá trình đệ quy dừng.
- **Miền của `n`:** thường là số nguyên dương; cần nêu rõ khi dùng `n/2`, `n-1` hoặc các phép chia có làm tròn.

Nếu thiếu điều kiện cơ sở, thường có nhiều dãy cùng thỏa một quan hệ truy hồi. Vì vậy, không thể giải chính xác chỉ từ công thức đệ quy mà bỏ qua giá trị ban đầu.

## 2. Ý tưởng khai triển lặp

Khai triển lặp (*iteration* hoặc *repeated substitution*) gồm các bước:

1. Viết lại truy hồi bằng cách thay `T(n)` theo định nghĩa.
2. Tiếp tục thay các lời gọi `T` còn lại.
3. Quan sát các số hạng mới xuất hiện và dự đoán công thức sau `k` lần khai triển.
4. Xác định `k` để đối số chạm điều kiện cơ sở.
5. Thay điều kiện cơ sở vào công thức tổng quát.
6. Rút gọn tổng và xác định công thức đóng hoặc bậc tăng trưởng.
7. Thay kết quả vào truy hồi ban đầu để kiểm tra.

Điểm quan trọng là phải khai triển đủ đến điều kiện cơ sở. Một biểu thức còn chứa `T(n-k)` chưa phải nghiệm hoàn chỉnh nếu chưa xác định `k` và thay giá trị cơ sở.

## 3. Truy hồi giảm một đơn vị với chi phí hằng

Xét:

\[
T(n)=T(n-1)+c,\qquad T(1)=d,
\]

trong đó `c,d` là hằng số.

Khai triển:

\[
\begin{aligned}
T(n)&=T(n-1)+c\\
&=T(n-2)+c+c\\
&=T(n-3)+3c\\
&\ \vdots\\
&=T(n-k)+kc.
\end{aligned}
\]

Để đối số chạm 1, chọn `k=n-1`. Khi đó:

\[
T(n)=T(1)+(n-1)c=d+(n-1)c.
\]

Nếu `c>0`, ta có:

\[
\boxed{T(n)=\Theta(n).}
\]

**Ví dụ:** `T(n)=T(n-1)+4`, `T(1)=3`. Khi đó:

\[
T(n)=3+4(n-1)=4n-1.
\]

Mỗi bước chỉ thêm một lượng công việc cố định, nhưng có `n-1` bước nên tổng chi phí tăng tuyến tính.

## 4. Truy hồi giảm một đơn vị với chi phí phụ thuộc n

Xét:

\[
T(n)=T(n-1)+n,\qquad T(1)=1.
\]

Khai triển vài bước:

\[
\begin{aligned}
T(n)&=T(n-1)+n\\
&=T(n-2)+(n-1)+n\\
&=T(n-3)+(n-2)+(n-1)+n\\
&\ \vdots\\
&=T(1)+2+3+\cdots+n.
\end{aligned}
\]

Do `T(1)=1`, ta được:

\[
T(n)=1+2+\cdots+n=\frac{n(n+1)}2.
\]

Vì vậy:

\[
\boxed{T(n)=\Theta(n^2).}
\]

Ví dụ này cho thấy số bước đệ quy là tuyến tính nhưng chi phí tại mỗi bước không cố định. Không thể chỉ đếm số lần gọi đệ quy; phải cộng chi phí phát sinh ở tất cả các bước.

Tổng quát hơn, nếu:

\[
T(n)=T(n-1)+f(n),\qquad T(1)=d,
\]

thì khai triển cho:

\[
\boxed{T(n)=d+\sum_{i=2}^{n}f(i).}
\]

Bài toán giải truy hồi lúc này trở thành tính tổng của dãy `f(i)`.

## 5. Truy hồi chia đôi với chi phí hằng

Xét trường hợp đơn giản khi `n` là lũy thừa của 2:

\[
T(n)=T(n/2)+c,\qquad T(1)=d.
\]

Khai triển:

\[
\begin{aligned}
T(n)&=T(n/2)+c\\
&=T(n/4)+2c\\
&=T(n/8)+3c\\
&\ \vdots\\
&=T(n/2^k)+kc.
\end{aligned}
\]

Quá trình dừng khi `n/2^k=1`, tức:

\[
2^k=n\quad\Rightarrow\quad k=\log_2 n.
\]

Thay điều kiện cơ sở:

\[
T(n)=T(1)+c\log_2 n=d+c\log_2 n.
\]

Với `c>0`:

\[
\boxed{T(n)=\Theta(\log n).}
\]

Đây là mẫu thường gặp khi mỗi bước chỉ xử lý một bài toán con bằng một nửa kích thước và thực hiện thêm lượng công việc hằng số.

## 6. Truy hồi có nhiều bài toán con và chi phí hằng

Xét:

\[
T(n)=2T(n/2)+1,\qquad T(1)=d,
\]

với `n=2^k`.

Khai triển:

\[
\begin{aligned}
T(n)&=2T(n/2)+1\\
&=2\left(2T(n/4)+1\right)+1\\
&=4T(n/4)+3\\
&=8T(n/8)+7\\
&\ \vdots\\
&=2^kT(n/2^k)+(2^k-1).
\end{aligned}
\]

Khi `k=log₂n`, đối số đạt 1 và `2^k=n`:

\[
T(n)=nT(1)+n-1=nd+n-1.
\]

Do đó:

\[
\boxed{T(n)=\Theta(n).}
\]

Mặc dù mỗi lời gọi tạo ra hai lời gọi con, tổng số nút ở mức cuối chỉ tỷ lệ với `n`; tổng chi phí hằng tại các nút cũng tỷ lệ với `n`.

## 7. Truy hồi chia đôi với chi phí tuyến tính

Xét:

\[
T(n)=2T(n/2)+n,\qquad T(1)=d,
\]

với `n=2^k`.

Khai triển:

\[
\begin{aligned}
T(n)&=2T(n/2)+n\\
&=2\left(2T(n/4)+n/2\right)+n\\
&=4T(n/4)+2n\\
&=8T(n/8)+3n\\
&\ \vdots\\
&=2^kT(n/2^k)+kn.
\end{aligned}
\]

Ở mỗi lần khai triển, tổng chi phí mới thêm là `n`: có `2^j` bài toán con kích thước `n/2^j`, mỗi bài toán trả chi phí `n/2^j`, nên tổng ở mức đó là:

\[
2^j\cdot\frac{n}{2^j}=n.
\]

Đặt `k=log₂n`:

\[
T(n)=nT(1)+n\log_2n.
\]

Vì thế:

\[
\boxed{T(n)=\Theta(n\log n).}
\]

Đây là truy hồi kinh điển của nhiều thuật toán chia để trị, trong đó mỗi mức thực hiện tổng cộng `Θ(n)` công việc và có `Θ(log n)` mức.

## 8. Truy hồi chia đôi với chi phí bình phương

Xét:

\[
T(n)=2T(n/2)+n^2,\qquad T(1)=d.
\]

Khai triển vài lần:

\[
\begin{aligned}
T(n)&=2T(n/2)+n^2\\
&=4T(n/4)+2(n/2)^2+n^2\\
&=4T(n/4)+\frac{n^2}{2}+n^2\\
&=8T(n/8)+\frac{n^2}{4}+\frac{n^2}{2}+n^2.
\end{aligned}
\]

Sau `k` lần:

\[
T(n)=2^kT(n/2^k)+n^2\sum_{j=0}^{k-1}\left(\frac12\right)^j.
\]

Với `k=log₂n`, ta có `2^k=n` và:

\[
\sum_{j=0}^{k-1}\left(\frac12\right)^j
=\frac{1-(1/2)^k}{1-1/2}<2.
\]

Do đó phần tổng chi phí không vượt quá `2n²`, đồng thời ngay mức đầu đã có chi phí `n²`. Suy ra:

\[
\boxed{T(n)=\Theta(n^2).}
\]

Ở truy hồi này, chi phí ở các mức trên lớn hơn các mức sâu hơn theo cấp số nhân giảm dần; tổng bị chi phối bởi chi phí ở mức đầu.

## 9. Công thức khai triển tổng quát cho `aT(n/b)+f(n)`

Xét truy hồi:

\[
T(n)=aT(n/b)+f(n),
\]

trong đó `a` là số bài toán con, `b>1` là hệ số giảm kích thước và tạm giả sử `n=b^k` để không phải xử lý phần làm tròn.

Khai triển:

\[
\begin{aligned}
T(n)
&=a\left(aT(n/b^2)+f(n/b)\right)+f(n)\\
&=a^2T(n/b^2)+a f(n/b)+f(n)\\
&=a^3T(n/b^3)+a^2f(n/b^2)+a f(n/b)+f(n).
\end{aligned}
\]

Sau `k` lần:

\[
\boxed{
T(n)=a^kT(n/b^k)
+\sum_{j=0}^{k-1}a^j f(n/b^j).
}
\]

Khi `k=log_b n`, đối số đạt 1:

\[
\boxed{
T(n)=a^{\log_b n}T(1)
+\sum_{j=0}^{\log_b n-1}a^j f\left(\frac{n}{b^j}\right).
}
\]

Đẳng thức `a^{log_b n}=n^{log_b a}` cho biết phần chi phí ở các lá có quy mô `n^{log_b a}`. Tổng còn lại cộng chi phí của tất cả mức bên trong.

Đây là công thức khai triển quan trọng nhất cho truy hồi chia để trị có cùng số bài toán con và cùng tỷ lệ giảm kích thước ở mỗi bước.

## 10. So sánh chi phí giữa các mức bằng cấp số nhân

Một trường hợp thường gặp là:

\[
T(n)=aT(n/b)+n^d,
\]

với `a≥1`, `b>1`, `d>0` cố định và `n=b^k`.

Thay `f(n)=n^d` vào công thức khai triển:

\[
\begin{aligned}
T(n)
&=a^kT(1)+\sum_{j=0}^{k-1}a^j\left(\frac{n}{b^j}\right)^d\\
&=a^kT(1)+n^d\sum_{j=0}^{k-1}\left(\frac{a}{b^d}\right)^j.
\end{aligned}
\]

Tổng cuối là tổng cấp số nhân với tỷ số `r=a/b^d`. Ta xét ba trường hợp.

### Trường hợp 1: `a < b^d`

Khi đó `0<r<1`. Tổng cấp số nhân bị chặn bởi hằng số:

\[
\sum_{j=0}^{k-1}r^j=\Theta(1).
\]

Phần tổng chi phí là `Θ(n^d)`. Đồng thời `a^k=n^{log_b a}` và `log_b a<d`, nên chi phí ở lá có bậc thấp hơn. Vì vậy:

\[
\boxed{T(n)=\Theta(n^d).}
\]

### Trường hợp 2: `a = b^d`

Khi đó `r=1`, mỗi mức đóng góp cùng một lượng `n^d`. Có `k=log_b n` mức:

\[
\sum_{j=0}^{k-1}1=k=\Theta(\log n).
\]

Suy ra:

\[
\boxed{T(n)=\Theta(n^d\log n).}
\]

### Trường hợp 3: `a > b^d`

Khi đó `r>1`. Tổng cấp số nhân có bậc `Θ(r^k)`. Ta có:

\[
n^d r^k=n^d\left(\frac{a}{b^d}\right)^{\log_b n}
=n^{\log_b a}.
\]

Phần chi phí ở lá cũng có bậc `a^k=n^{log_b a}`. Do đó:

\[
\boxed{T(n)=\Theta(n^{\log_b a}).}
\]

Ba trường hợp này là cách suy ra trực tiếp một dạng quen thuộc của định lý Master từ khai triển lặp. Các giả thiết về `f(n)` và dạng truy hồi phải được kiểm tra trước khi áp dụng; không nên dùng kết luận này cho mọi truy hồi tùy ý.

## 11. Ví dụ áp dụng ba trường hợp

| Truy hồi | So sánh | Kết quả |
|---|---|---|
| `T(n)=2T(n/2)+n²` | `a=2 < b^d=4` | `Θ(n²)` |
| `T(n)=2T(n/2)+n` | `a=2 = b^d=2` | `Θ(n log n)` |
| `T(n)=4T(n/2)+n` | `a=4 > b^d=2` | `Θ(n²)` |

Ví dụ thứ ba có bốn bài toán con, mỗi bài toán có kích thước một nửa. Số lá tăng thành `4^{log₂n}=n²`, nên chi phí ở lá đã có bậc hai và chi phối tổng.

## 12. Truy hồi bậc nhất có hệ số nhân

Không phải truy hồi nào cũng giảm kích thước bằng phép chia. Xét:

\[
T(n)=aT(n-1)+c,\qquad T(1)=d.
\]

Khai triển:

\[
\begin{aligned}
T(n)&=aT(n-1)+c\\
&=a(aT(n-2)+c)+c\\
&=a^2T(n-2)+ac+c\\
&=a^3T(n-3)+a^2c+ac+c\\
&\ \vdots\\
&=a^{n-1}T(1)+c\sum_{j=0}^{n-2}a^j.
\end{aligned}
\]

Nếu `a≠1`, tổng cấp số nhân cho:

\[
\boxed{T(n)=a^{n-1}d+c\frac{a^{n-1}-1}{a-1}.}
\]

Nếu `a=1`, ta có:

\[
\boxed{T(n)=d+c(n-1).}
\]

Với `a>1` và `c,d` không âm, chi phí thường tăng theo hàm mũ `Θ(a^n)` nếu hệ số của phần mũ khác 0. Với `0≤a<1`, phần lũy thừa giảm và tổng có thể bị chặn. Cần xét dấu và giá trị ban đầu trước khi kết luận bậc tăng trưởng.

## 13. Kiểm tra công thức bằng thay thế và quy nạp

Khai triển lặp giúp đoán công thức; quy nạp toán học có thể xác minh công thức đó.

Xét:

\[
T(n)=T(n-1)+n,\qquad T(1)=1.
\]

Ta đoán:

\[
T(n)=\frac{n(n+1)}2.
\]

**Cơ sở:** với `n=1`, hai vế đều bằng 1.

**Bước quy nạp:** giả sử công thức đúng tại `n-1`:

\[
T(n-1)=\frac{(n-1)n}{2}.
\]

Theo truy hồi:

\[
\begin{aligned}
T(n)&=T(n-1)+n\\
&=\frac{(n-1)n}{2}+n\\
&=\frac{n(n+1)}2.
\end{aligned}
\]

Vậy công thức đúng với mọi `n≥1`.

Quy trình này tách hai nhiệm vụ: khai triển để tìm ra dạng ứng viên, sau đó dùng quy nạp để chứng minh ứng viên thỏa truy hồi và điều kiện cơ sở.

## 14. Xử lý cận làm tròn và kích thước không phải lũy thừa

Các khai triển trên dùng `n=b^k` để biểu thức gọn. Trong thuật toán thật, kích thước có thể không chia hết cho `b`. Khi đó truy hồi thường có dạng:

\[
T(n)=aT(\lceil n/b\rceil)+f(n)
\]

hoặc:

\[
T(n)=aT(\lfloor n/b\rfloor)+f(n).
\]

Số mức vẫn thường có bậc `Θ(log_b n)` khi mỗi lần kích thước giảm theo tỷ lệ cố định. Tuy nhiên, công thức chính xác có thể cần xét riêng `floor`, `ceiling`, điều kiện dừng và kích thước nhỏ.

Ví dụ, nếu mỗi lần thay `n` bằng `⌈n/2⌉`, số bước để về 1 vẫn là `⌈log₂ n⌉`. Vì vậy, với truy hồi `T(n)=T(⌈n/2⌉)+c`, ta vẫn có `T(n)=Θ(log n)`.

Không nên bỏ dấu làm tròn khi cần công thức chính xác. Chúng thường không thay đổi bậc tiệm cận trong truy hồi chia đều chuẩn, nhưng có thể ảnh hưởng đến giá trị ở các kích thước cụ thể.

## 15. Đệ quy tuyến tính và dãy Fibonacci

Một ví dụ truy hồi quen thuộc là dãy Fibonacci:

\[
F_0=0,\quad F_1=1,\quad F_n=F_{n-1}+F_{n-2}.
\]

Khai triển vài số hạng:

\[
0,1,1,2,3,5,8,13,\ldots
\]

Đây là truy hồi tuyến tính bậc hai, vì giá trị mới phụ thuộc hai giá trị trước. Có thể giải bằng phương trình đặc trưng:

\[
r^2-r-1=0,
\]

có hai nghiệm:

\[
\varphi=\frac{1+\sqrt5}{2},\qquad
\psi=\frac{1-\sqrt5}{2}.
\]

Với điều kiện đầu đã cho, công thức đóng là:

\[
F_n=\frac{\varphi^n-\psi^n}{\sqrt5}.
\]

Vì `|ψ|<1` và `φ>1`, ta có `F_n=Θ(φ^n)`. Ví dụ này minh họa rằng với truy hồi bậc cao hơn một, khai triển vài bước giúp nhận ra cấu trúc nhưng để tìm công thức tổng quát có thể cần phương pháp bổ sung như phương trình đặc trưng.

## 16. Ứng dụng vào phân tích thuật toán đệ quy

### Tìm kiếm nhị phân

Mỗi bước chỉ giữ lại một nửa dữ liệu và làm thêm một lượng công việc hằng:

\[
T(n)=T(n/2)+\Theta(1).
\]

Khai triển tạo `Θ(log n)` mức, mỗi mức có chi phí hằng, nên:

\[
T(n)=\Theta(\log n).
\]

### Merge sort

Merge sort chia dữ liệu thành hai nửa, sắp xếp đệ quy rồi trộn hai nửa trong thời gian tuyến tính:

\[
T(n)=2T(n/2)+\Theta(n).
\]

Mỗi mức có tổng chi phí `Θ(n)` và có `Θ(log n)` mức, nên:

\[
T(n)=\Theta(n\log n).
\]

### Duyệt cây nhị phân đầy đủ

Nếu mỗi nút xử lý trong thời gian hằng và thuật toán thăm mọi nút, thời gian tỷ lệ với số nút. Với cây nhị phân đầy đủ có chiều cao `h`, số nút là:

\[
1+2+4+\cdots+2^h=2^{h+1}-1.
\]

Nếu kích thước đầu vào được đo bằng số nút `n`, thời gian là `Θ(n)`. Nếu được đo bằng chiều cao `h`, số nút là `Θ(2^h)`. Cần nêu rõ biến đầu vào đang đo đại lượng nào.

## 17. Những lỗi thường gặp

**Dừng khai triển quá sớm.** Biểu thức còn chứa `T(n/2^k)` chưa phải nghiệm hoàn chỉnh. Cần giải phương trình để tìm `k` khi đối số đạt điều kiện cơ sở.

**Quên điều kiện cơ sở.** Hai truy hồi giống nhau nhưng có giá trị ban đầu khác nhau có thể cho công thức khác nhau. Phải thay đúng giá trị cơ sở.

**Đếm số mức sai.** Với `T(n)=T(n/2)+c`, số mức là `log₂n` khi `n` là lũy thừa của 2; với `n` bất kỳ thường cần `⌈log₂n⌉` hoặc một biểu thức làm tròn tương ứng.

**Bỏ hệ số số bài toán con.** `T(n)=2T(n/2)+f(n)` có số nút mỗi mức khác `T(n)=T(n/2)+f(n)`. Không được bỏ hệ số 2 khi khai triển.

**Cộng chi phí các mức không chính xác.** Ở mức `j`, cần nhân chi phí mỗi bài toán con với số bài toán con ở mức đó. Với `aT(n/b)+f(n)`, số bài toán con là `a^j` và kích thước mỗi bài toán là `n/b^j`.

**Nhầm tổng cấp số nhân giảm với tăng.** Cần kiểm tra tỷ số `r=a/b^d`: nếu `r<1`, tổng bị chặn; nếu `r=1`, tổng tỷ lệ số mức; nếu `r>1`, các mức sâu hơn chi phối.

**Áp dụng công thức khi giả thiết không đúng.** Công thức cho `n=b^k` không tự động là công thức chính xác khi có floor/ceiling. Cần nêu rõ miền và cách làm tròn.

**Dùng công thức đóng mà không kiểm tra.** Thay công thức vào truy hồi và kiểm tra điều kiện cơ sở bằng quy nạp là cách phát hiện sai hệ số hoặc sai cận tổng.

## 18. Quy trình giải truy hồi bằng khai triển lặp

1. **Ghi đầy đủ truy hồi:** xác định số bài toán con, kích thước mỗi bài toán, chi phí ngoài lời gọi đệ quy và điều kiện cơ sở.
2. **Khai triển 2–3 bước:** viết các biểu thức trung gian để nhìn ra hệ số và mẫu số hạng.
3. **Dự đoán dạng sau `k` bước:** kiểm tra số lời gọi con và chi phí tích lũy.
4. **Tìm `k` dừng:** giải phương trình kích thước còn lại bằng kích thước cơ sở.
5. **Thay điều kiện cơ sở:** loại bỏ lời gọi truy hồi còn lại.
6. **Nhận dạng tổng:** tổng hằng, cấp số cộng, cấp số nhân hoặc tổng lũy thừa.
7. **Rút gọn và so sánh:** xác định hạng tử chi phối và bậc tăng trưởng.
8. **Kiểm tra lại:** thế công thức vào truy hồi, xác minh điều kiện cơ sở; dùng quy nạp nếu cần chứng minh chặt chẽ.

## 19. Tự kiểm tra

1. Giải `T(n)=T(n-1)+2`, `T(1)=5` bằng khai triển lặp.
2. Giải `T(n)=T(n-1)+n`, `T(1)=1` và xác định lớp Θ.
3. Với `n=2^k`, giải `T(n)=T(n/2)+3`, `T(1)=2`.
4. Với `n=2^k`, giải `T(n)=2T(n/2)+1`, `T(1)=1`.
5. Với `n=2^k`, giải `T(n)=2T(n/2)+n`, `T(1)=1`.
6. Với `n=2^k`, xác định bậc tăng trưởng của `T(n)=2T(n/2)+n²`.
7. Trong `T(n)=aT(n/b)+n^d`, vì sao phải so sánh `a` với `b^d`?
8. Vì sao công thức `T(n)=T(1)+c log₂n` cần giả thiết kích thước giảm chính xác một nửa hoặc phải xử lý dấu làm tròn?
9. Giải `T(n)=3T(n-1)+2`, `T(1)=1`.
10. Tại sao công thức khai triển lặp nên được kiểm tra lại bằng thay thế hoặc quy nạp?

**Gợi ý trả lời:**

1. `T(n)=5+2(n-1)=2n+3`, nên `Θ(n)`.
2. `T(n)=1+2+3+...+n=n(n+1)/2`, nên `Θ(n²)`.
3. Có `log₂n` bước: `T(n)=2+3log₂n`, nên `Θ(log n)`.
4. Khai triển được `T(n)=nT(1)+n-1=2n-1`, nên `Θ(n)`.
5. Mỗi mức thêm `n`, có `log₂n` mức và `n` lá: `T(n)=n+nlog₂n`, nên `Θ(nlog n)`.
6. Chi phí ở mức `j` là `n²/2^j`; tổng hình học bị chặn bởi `2n²`, còn mức đầu đã là `n²`, nên `Θ(n²)`.
7. Tỷ số các số hạng chi phí theo mức là `a/b^d`; nó quyết định tổng cấp số nhân bị chặn, tăng theo số mức hay bị chi phối bởi mức sâu.
8. Số bước chính xác phụ thuộc cách chia và làm tròn. Với `n=2^k`, số bước là `log₂n`; với kích thước bất kỳ cần dùng cận làm tròn thích hợp.
9. `T(n)=3^{n-1}T(1)+2(1+3+...+3^{n-2})=3^{n-1}+ (3^{n-1}-1)=2·3^{n-1}-1`.
10. Khai triển có thể sai chỉ số, hệ số hoặc điều kiện dừng; thay vào truy hồi và kiểm tra cơ sở xác nhận công thức thực sự thỏa bài toán.

## Kết luận

Giải truy hồi bằng khai triển lặp là thay quan hệ truy hồi nhiều lần cho đến khi chạm điều kiện cơ sở, rồi rút gọn tổng chi phí đã tích lũy. Với truy hồi giảm một đơn vị, kết quả thường là tổng các chi phí theo chỉ số; với truy hồi chia kích thước, kết quả là tổng chi phí qua các mức. Khi số bài toán con là `a`, kích thước giảm theo hệ số `b` và chi phí mỗi nút có dạng lũy thừa `n^d`, tỷ số `a/b^d` quyết định mức nào chi phối. Sau khi tìm được công thức, cần kiểm tra lại bằng cách thế vào truy hồi và xác minh điều kiện cơ sở. Phương pháp này giúp phân tích các thuật toán đệ quy như tìm kiếm nhị phân, merge sort và nhiều thuật toán chia để trị.
