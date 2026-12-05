# Định lý Akra–Bazzi cho một số truy hồi chia không đều

Nhiều thuật toán chia để trị không chia đầu vào thành các phần bằng nhau. Một lời gọi có thể tạo ra hai bài toán con kích thước \(n/3\) và \(2n/3\), hoặc ba bài toán con có kích thước \(n/2\), \(n/4\) và \(n/8\). Khi đó, dạng truy hồi quen thuộc của định lý Master:

\[
T(n)=aT(n/b)+g(n)
\]

không mô tả trực tiếp cấu trúc bài toán, vì các lời gọi con có kích thước khác nhau.

**Định lý Akra–Bazzi** mở rộng cách phân tích này cho một lớp truy hồi chia để trị có kích thước bài toán con không đồng đều. Thay vì chỉ so sánh số nhánh với một hệ số chia chung, ta tìm một số mũ \(p\) thỏa một phương trình đặc trưng của các tỷ lệ kích thước. Sau đó, một tích phân cho biết chi phí ngoài đệ quy đóng góp bao nhiêu vào tổng thời gian.

Bài học thuộc môn **Computer Science Algorithm Analysis**, nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán theo quy mô đầu vào. Ta sẽ xây dựng dạng truy hồi Akra–Bazzi, hiểu ý nghĩa của số mũ \(p\), áp dụng công thức tích phân, xử lý các phép làm tròn thường gặp và phân tích các ví dụ như phân hoạch không đều, tìm kiếm theo nhiều nhánh và thuật toán chia để trị.

Sau bài học, bạn có thể:

- Nhận biết khi truy hồi chia để trị không phù hợp với dạng Master cơ bản.
- Viết truy hồi với nhiều tỷ lệ kích thước bài toán con.
- Lập và giải phương trình xác định số mũ \(p\).
- Áp dụng công thức Akra–Bazzi để tính thời gian chạy.
- Phân tích chi phí ngoài đệ quy dạng đa thức và đa thức nhân logarit.
- Xử lý các sai khác làm tròn như floor, ceiling hoặc nhiễu cộng nhỏ.
- Kiểm tra giả thiết trước khi áp dụng định lý.
- Phân biệt tổng công việc tuần tự với độ sâu và bộ nhớ của thuật toán.

## 1. Vì sao cần Akra–Bazzi?

Định lý Master cơ bản thường được dùng cho truy hồi:

\[
T(n)=aT(n/b)+g(n),
\]

trong đó mỗi lời gọi tạo \(a\) bài toán con, mỗi bài toán có kích thước xấp xỉ \(n/b\).

Ví dụ:

\[
T(n)=2T(n/2)+n
\]

có hai bài toán con bằng nhau. Cây đệ quy cân bằng theo kích thước, nên chi phí ở từng mức dễ tính.

Nhưng hãy xét:

\[
T(n)=T(n/3)+T(2n/3)+n.
\]

Lời gọi hiện tại tạo hai bài toán con có kích thước khác nhau. Không thể chọn một \(b\) duy nhất để viết cả hai thành \(n/b\). Dùng trực tiếp định lý Master cơ bản sẽ làm mất thông tin về cấu trúc phân hoạch.

Akra–Bazzi cho phép mô hình hóa:

\[
T(n)=T(n/3)+T(2n/3)+g(n)
\]

và nhiều dạng tổng quát hơn:

\[
T(n)=\sum_{i=1}^{k}a_iT(b_i n)+g(n).
\]

Trong đó các tỷ lệ \(b_i\) có thể khác nhau. Định lý xác định số mũ \(p\) từ phương trình:

\[
\sum_{i=1}^{k}a_i b_i^p=1.
\]

Sau đó, thời gian chạy được xác định qua một tích phân phụ thuộc vào \(g(n)\).

### Khi nào nên nghĩ đến Akra–Bazzi?

- Một lời gọi tạo nhiều bài toán con với các tỷ lệ kích thước khác nhau.
- Kích thước con là \(n/3\) và \(2n/3\), hoặc các phân số cố định khác.
- Có nhiều nhánh với số lượng và tỷ lệ giảm không đồng nhất.
- Các kích thước con có sai khác làm tròn nhỏ so với tỷ lệ lý tưởng.
- Cần phân tích tổng thời gian của một thuật toán chia để trị không cân bằng.

Nếu mọi bài toán con có cùng kích thước \(n/b\), định lý Master thường ngắn gọn hơn. Akra–Bazzi hữu ích khi phải giữ lại các tỷ lệ khác nhau.

## 2. Dạng truy hồi Akra–Bazzi

Một dạng thường dùng của truy hồi Akra–Bazzi là:

\[
\boxed{
T(x)=\sum_{i=1}^{k}a_iT(b_i x+h_i(x))+g(x)
}
\]

với các điều kiện điển hình:

- \(a_i>0\) là các hệ số cố định.
- \(0<b_i<1\) là các tỷ lệ giảm kích thước cố định.
- \(h_i(x)\) là sai lệch cộng thêm, thường thỏa:

\[
h_i(x)=O\left(\frac{x}{\log^2 x}\right).
\]

- \(g(x)\) là chi phí ngoài đệ quy, không âm và bị chặn bởi một đa thức theo \(x\) trong phiên bản định lý thông dụng.
- Truy hồi đúng với \(x\) đủ lớn; các giá trị ở miền cơ sở được chặn thích hợp.

Đối với nhiều thuật toán, ta dùng dạng đơn giản:

\[
\boxed{
T(n)=\sum_{i=1}^{k}a_iT(b_i n)+g(n).
}
\]

Các hệ số \(a_i\) thường biểu diễn số lần xuất hiện của bài toán con có tỷ lệ tương ứng. Ví dụ, nếu có hai bài toán con kích thước \(n/3\) và một bài toán con kích thước \(n/2\), ta viết:

\[
T(n)=2T(n/3)+T(n/2)+g(n).
\]

Khi kích thước là số nguyên, truy hồi thực tế thường có dạng:

\[
T(n)=T(\lfloor n/3\rfloor)+T(\lceil 2n/3\rceil)+g(n).
\]

Sai khác do làm tròn là hằng số hoặc bị chặn nhỏ hơn nhiều so với \(n/\log^2 n\), nên thường nằm trong phạm vi xử lý của định lý.

### Ý nghĩa các thành phần

| Ký hiệu | Ý nghĩa |
|---|---|
| \(T(x)\) | Thời gian chạy trên bài toán kích thước \(x\) |
| \(k\) | Số nhóm bài toán con có tỷ lệ khác nhau |
| \(a_i\) | Hệ số số lượng bài toán con thuộc nhóm \(i\) |
| \(b_i\) | Tỷ lệ kích thước của nhóm bài toán con thứ \(i\) |
| \(h_i(x)\) | Sai lệch cộng thêm vào kích thước lý tưởng |
| \(g(x)\) | Chi phí ngoài đệ quy tại lời gọi hiện tại |

Trong mô hình thuật toán, \(g(x)\) có thể bao gồm phân hoạch, quét dữ liệu, sao chép, trộn, kiểm tra hoặc các thao tác khác được thực hiện tại lời gọi hiện tại.

## 3. Phương trình xác định số mũ \(p\)

Bước quan trọng nhất của Akra–Bazzi là tìm \(p\) thỏa:

\[
\boxed{
\sum_{i=1}^{k}a_i b_i^p=1.
}
\]

Đây là phương trình đặc trưng của các tỷ lệ phân chia.

Với \(a_i>0\) và \(0<b_i<1\), hàm:

\[
F(p)=\sum_{i=1}^{k}a_i b_i^p
\]

liên tục và giảm nghiêm ngặt theo \(p\), vì mỗi \(b_i^p\) giảm khi \(p\) tăng. Khi \(p\) tiến đến dương vô hạn, \(F(p)\) tiến về \(0\); khi \(p\) tiến đến âm vô hạn, \(F(p)\) tăng không giới hạn. Do đó có một nghiệm thực duy nhất.

Trong các truy hồi thuật toán thông thường, tổng số nhánh \(\sum_i a_i\) thường ít nhất bằng \(1\), nên nghiệm \(p\) thường không âm.

### Trực giác về phương trình

Nếu mọi bài toán con có cùng tỷ lệ \(1/b\) và có \(a\) nhánh, phương trình trở thành:

\[
a(1/b)^p=1.
\]

Suy ra:

\[
a=b^p
\quad\Longrightarrow\quad
p=\log_b a.
\]

Đây chính là số mũ xuất hiện trong định lý Master. Vì vậy, Akra–Bazzi tổng quát hóa số mũ \(\log_b a\) sang trường hợp nhiều tỷ lệ \(b_i\) khác nhau.

### Cách giải phương trình \(p\)

Có ba cách phổ biến:

1. **Phân tích đại số:** dùng khi các tỷ lệ là lũy thừa đơn giản hoặc phương trình có thể đặt ẩn phụ.
2. **Tìm nghiệm gần đúng:** dùng máy tính hoặc phương pháp số khi không có nghiệm đóng.
3. **Chặn nghiệm:** chọn hai giá trị \(p_1,p_2\), tính \(F(p_1)\) và \(F(p_2)\), rồi dùng tính giảm để xác định khoảng chứa nghiệm.

Để tìm nghiệm gần đúng bằng chia đôi:

- Chọn \(p_L,p_R\) sao cho \(F(p_L)\geq1\) và \(F(p_R)\leq1\).
- Tính \(p_M=(p_L+p_R)/2\).
- Nếu \(F(p_M)>1\), tăng cận trái lên \(p_M\).
- Nếu \(F(p_M)<1\), giảm cận phải xuống \(p_M\).
- Lặp đến khi khoảng đủ nhỏ.

Vì \(F\) giảm nghiêm ngặt, quy trình này hội tụ đến nghiệm duy nhất.

## 4. Công thức Akra–Bazzi

Sau khi tìm được \(p\), phiên bản thông dụng của định lý cho:

\[
\boxed{
T(x)=
\Theta\left(
x^p\left(
1+\int_1^x\frac{g(u)}{u^{p+1}}\,du
\right)
\right).
}
\]

Trong đó:

- \(p\) là nghiệm của \(\sum_i a_i b_i^p=1\).
- \(g(u)\) là chi phí ngoài đệ quy tại kích thước \(u\).
- Tích phân cộng dồn ảnh hưởng của chi phí ngoài đệ quy trên các quy mô từ hằng số đến \(x\).
- Số hạng \(1\) giữ lại đóng góp của cấu trúc đệ quy và các mức cơ sở.

Công thức có thể đọc thành hai phần:

\[
T(x)=
\Theta\left(
x^p
+
x^p\int_1^x\frac{g(u)}{u^{p+1}}\,du
\right).
\]

Phần \(x^p\) phản ánh số lượng và cấu trúc của các bài toán con ở đáy cây. Phần tích phân phản ánh tổng chi phí ngoài đệ quy.

### Vì sao có tích phân?

Trong cây đệ quy, mỗi mức chứa các bài toán có kích thước khác nhau. Khi kích thước giảm theo tỷ lệ cố định, ta có thể nhóm chi phí theo quy mô \(u\). Tích phân đóng vai trò xấp xỉ tổng đóng góp của các mức, có trọng số theo số lượng bài toán ở quy mô đó.

Hệ số \(u^{-(p+1)}\) điều chỉnh chi phí \(g(u)\) theo số mũ đặc trưng \(p\). Nhờ đó, công thức có thể xử lý các chi phí ngoài đệ quy tăng nhanh, tăng chậm hoặc nằm đúng ngưỡng cân bằng.

### Cách sử dụng trong thực hành

Với truy hồi:

\[
T(n)=\sum_i a_iT(b_i n)+g(n),
\]

hãy làm theo:

1. Ghi các cặp \((a_i,b_i)\).
2. Giải \(\sum_i a_i b_i^p=1\).
3. Thay \(g(u)\) vào tích phân.
4. Tính bậc của tích phân khi \(u\) lớn.
5. Nhân với \(n^p\).
6. So sánh với số hạng \(n^p\) bên ngoài.
7. Kết luận \(\Theta\) theo giả thiết của định lý.

## 5. Trường hợp chi phí ngoài đệ quy là đa thức

Một dạng thường gặp là:

\[
g(n)=\Theta(n^d),
\]

với \(d\geq0\) là hằng số.

Thay vào tích phân:

\[
\int_1^n\frac{u^d}{u^{p+1}}\,du
=
\int_1^n u^{d-p-1}\,du.
\]

Kết quả phụ thuộc vào quan hệ giữa \(d\) và \(p\).

### Trường hợp 1: \(d<p\)

Khi \(d-p<0\), tích phân bị chặn bởi một hằng số khi \(n\) tăng:

\[
\int_1^n u^{d-p-1}\,du=\Theta(1).
\]

Vì vậy:

\[
\boxed{T(n)=\Theta(n^p).}
\]

Chi phí ngoài đệ quy tăng chậm hơn phần đóng góp từ cấu trúc phân nhánh. Số hạng \(n^p\) chi phối.

### Trường hợp 2: \(d=p\)

Khi \(d=p\):

\[
\int_1^n\frac{u^p}{u^{p+1}}\,du
=
\int_1^n\frac1u\,du
=
\ln n.
\]

Do đó:

\[
\boxed{T(n)=\Theta(n^p\log n).}
\]

Chi phí ở các quy mô khác nhau cân bằng, tạo thêm một thừa số logarit.

### Trường hợp 3: \(d>p\)

Khi \(d>p\):

\[
\int_1^n u^{d-p-1}\,du
=
\Theta(n^{d-p}).
\]

Nhân với \(n^p\):

\[
T(n)=\Theta(n^p n^{d-p})
=\boxed{\Theta(n^d)}.
\]

Chi phí ngoài đệ quy tăng nhanh hơn phần cấu trúc phân nhánh, nên nó chi phối tổng.

### Bảng tổng hợp

| So sánh số mũ | Tích phân | Thời gian chạy |
|---|---|---|
| \(d<p\) | \(\Theta(1)\) | \(\Theta(n^p)\) |
| \(d=p\) | \(\Theta(\log n)\) | \(\Theta(n^p\log n)\) |
| \(d>p\) | \(\Theta(n^{d-p})\) | \(\Theta(n^d)\) |

Bảng này có hình thức giống ba trường hợp của định lý Master. Điểm khác biệt là \(p\) được tính từ tất cả tỷ lệ \(b_i\), nên không cần các bài toán con có cùng kích thước.

## 6. Ví dụ 1: Hai bài toán con kích thước \(n/3\) và \(2n/3\)

Xét:

\[
T(n)=T(n/3)+T(2n/3)+n.
\]

Ta có:

\[
a_1=a_2=1,\qquad
b_1=\frac13,\quad b_2=\frac23,
\]

và:

\[
g(n)=\Theta(n).
\]

### Bước 1 — Tìm \(p\)

Phương trình đặc trưng:

\[
\left(\frac13\right)^p+
\left(\frac23\right)^p=1.
\]

Thử \(p=1\):

\[
\frac13+\frac23=1.
\]

Vậy:

\[
p=1.
\]

### Bước 2 — So sánh chi phí \(g(n)\) với \(n^p\)

Ta có \(g(n)=\Theta(n)\), tức \(d=1=p\).

### Bước 3 — Áp dụng công thức

\[
T(n)=
\Theta\left(
n\left(
1+\int_1^n\frac{u}{u^2}\,du
\right)
\right).
\]

Rút gọn:

\[
\begin{aligned}
T(n)
&=\Theta\left(
n\left(1+\int_1^n\frac1u\,du\right)
\right)\\
&=\Theta(n(1+\ln n)).
\end{aligned}
\]

Do đó:

\[
\boxed{T(n)=\Theta(n\log n).}
\]

Ví dụ này rất hữu ích vì hai bài toán con có kích thước không bằng nhau, nhưng tổng kích thước của chúng bằng \(n\). Tổng chi phí phân hoạch tuyến tính được lặp qua khoảng \(\log n\) mức.

## 7. Ví dụ 2: Hai tỷ lệ \(1/2\) và \(1/4\), chi phí hằng số

Xét:

\[
T(n)=T(n/2)+T(n/4)+1.
\]

Ta có:

\[
a_1=a_2=1,\qquad
b_1=\frac12,\quad b_2=\frac14,
\]

và \(g(n)=\Theta(1)\).

### Bước 1 — Tìm \(p\)

Phương trình:

\[
\left(\frac12\right)^p+
\left(\frac14\right)^p=1.
\]

Đặt:

\[
y=2^{-p}.
\]

Khi đó:

\[
2^{-p}+4^{-p}=y+y^2=1.
\]

Giải phương trình bậc hai:

\[
y=\frac{-1+\sqrt5}{2}
=\frac1\varphi,
\]

với \(\varphi=(1+\sqrt5)/2\). Do đó:

\[
2^{-p}=\frac1\varphi.
\]

Suy ra:

\[
\boxed{p=\log_2\varphi.}
\]

Giá trị này xấp xỉ \(0.694\).

### Bước 2 — So sánh \(g(n)\) với \(n^p\)

Vì \(g(n)=\Theta(1)=\Theta(n^0)\), ta có \(d=0<p\).

### Bước 3 — Kết luận

Theo trường hợp \(d<p\):

\[
\boxed{
T(n)=\Theta(n^{\log_2\varphi}).
}
\]

Ví dụ cho thấy số mũ tăng trưởng không nhất thiết là số nguyên. Nó được quyết định bởi phương trình tổng các tỷ lệ lũy thừa.

## 8. Ví dụ 3: Hai bài toán con \(n/2\) và \(n/3\), chi phí tuyến tính

Xét:

\[
T(n)=T(n/2)+T(n/3)+n.
\]

Ta có:

\[
a_1=a_2=1,\qquad
b_1=\frac12,\quad b_2=\frac13.
\]

Phương trình đặc trưng:

\[
(1/2)^p+(1/3)^p=1.
\]

Không có nghiệm đóng đơn giản. Tuy nhiên, ta có thể xác định vị trí nghiệm bằng cách thử hai giá trị:

- Với \(p=0\), tổng bằng \(2>1\).
- Với \(p=1\), tổng bằng \(1/2+1/3=5/6<1\).

Vì hàm giảm nghiêm ngặt, nghiệm duy nhất thỏa:

\[
0<p<1.
\]

Chi phí ngoài đệ quy là \(g(n)=\Theta(n)\), nên \(d=1>p\). Theo trường hợp chi phí ngoài đệ quy trội:

\[
\boxed{T(n)=\Theta(n).}
\]

Không cần tìm \(p\) với nhiều chữ số thập phân để kết luận. Chỉ cần chứng minh \(p<1\) là đủ.

### Ý nghĩa thuật toán

Mỗi lời gọi chia thành hai bài toán con có tổng kích thước:

\[
\frac n2+\frac n3=\frac{5n}{6}<n.
\]

Tổng kích thước công việc ở các mức giảm theo một tỷ lệ nhỏ hơn \(1\). Vì vậy, tổng chi phí tuyến tính ở gốc cộng với các mức sau vẫn là \(\Theta(n)\).

## 9. Ví dụ 4: Chi phí ngoài đệ quy đúng ngưỡng \(n^p\)

Dùng lại truy hồi:

\[
T(n)=T(n/2)+T(n/4)+n^p,
\]

trong đó \(p\) là nghiệm của:

\[
(1/2)^p+(1/4)^p=1.
\]

Ta đã biết \(p=\log_2\varphi\). Bây giờ \(g(n)=\Theta(n^p)\), nên số mũ chi phí ngoài đệ quy bằng đúng nghiệm đặc trưng.

Theo trường hợp \(d=p\):

\[
\boxed{
T(n)=\Theta(n^p\log n).
}
\]

Ví dụ này thể hiện vai trò của ngưỡng cân bằng. Chỉ thay đổi chi phí ngoài đệ quy từ hằng số thành \(n^p\), kết quả tăng thêm một thừa số \(\log n\).

## 10. Chi phí ngoài đệ quy có thừa số logarit

Akra–Bazzi cũng xử lý được các dạng:

\[
g(n)=\Theta(n^d\log^q n)
\]

với các giá trị \(q\) phù hợp và dưới các giả thiết chính quy cần thiết.

Tích phân cần tính là:

\[
I(n)=
\int_1^n
u^{d-p-1}\log^q u\,du.
\]

### Nếu \(d>p\)

Lũy thừa dương chi phối phần tăng của tích phân:

\[
I(n)=\Theta(n^{d-p}\log^q n)
\]

với các trường hợp \(q\) thông dụng, nên:

\[
T(n)=\Theta(n^d\log^q n).
\]

### Nếu \(d<p\)

Tích phân hội tụ về một hằng số khi \(n\) tăng, trong các trường hợp \(q\) cố định thông dụng. Do đó:

\[
T(n)=\Theta(n^p).
\]

### Nếu \(d=p\)

Ta cần tính:

\[
I(n)=\int_1^n\frac{\log^q u}{u}\,du.
\]

Đặt \(v=\ln u\), ta được:

\[
I(n)=\int_0^{\ln n}v^q\,dv.
\]

Với \(q>-1\):

\[
I(n)=\Theta((\log n)^{q+1}).
\]

Vì vậy:

\[
\boxed{
T(n)=\Theta(n^p(\log n)^{q+1})
}
\]

trong trường hợp này.

### Ví dụ

Nếu:

\[
T(n)=T(n/3)+T(2n/3)+n\log n,
\]

ta có \(p=1\), \(d=1\), \(q=1\). Do đó:

\[
T(n)=\Theta(n(\log n)^2).
\]

Kết quả này cũng có thể suy ra bằng cách tính tổng chi phí mức: mức sâu hơn có tổng chi phí tỷ lệ với \(n\) nhân logarit kích thước còn lại.

## 11. Sai lệch làm tròn và nhiễu kích thước con

Trong thuật toán thực tế, kích thước bài toán con thường là số nguyên. Ví dụ:

\[
T(n)=T(\lfloor n/3\rfloor)+T(\lceil2n/3\rceil)+g(n).
\]

Ta có thể viết gần đúng:

\[
\lfloor n/3\rfloor=n/3+O(1),
\]

\[
\lceil2n/3\rceil=2n/3+O(1).
\]

Do đó, hai kích thước con có dạng:

\[
b_i n+h_i(n)
\]

với \(h_i(n)=O(1)\).

Đây là nhiễu nhỏ hơn nhiều so với:

\[
O(n/\log^2 n),
\]

nên phù hợp với dạng sai lệch được cho phép trong một phiên bản chuẩn của Akra–Bazzi.

### Ví dụ với ba phần không bằng nhau

Một thuật toán chia đầu vào thành các phần có kích thước:

\[
\lfloor n/2\rfloor,\quad
\lfloor n/3\rfloor,\quad
n-\lfloor n/2\rfloor-\lfloor n/3\rfloor.
\]

Phần thứ ba xấp xỉ \(n/6\), sai khác do làm tròn bị chặn bởi hằng số. Truy hồi lý tưởng là:

\[
T(n)=T(n/2)+T(n/3)+T(n/6)+g(n).
\]

Phương trình đặc trưng:

\[
(1/2)^p+(1/3)^p+(1/6)^p=1.
\]

Sau khi xác định \(p\), áp dụng công thức tích phân với \(g(n)\). Các phép làm tròn không làm thay đổi bậc tiệm cận khi chúng thỏa điều kiện nhiễu nhỏ.

### Không phải mọi sai lệch đều được phép

Nếu kích thước con là:

\[
n/2+n^{0.9}
\]

thì sai lệch \(n^{0.9}\) nhỏ hơn \(n\), nhưng không tự động thỏa \(O(n/\log^2 n)\) cho mọi \(n\) đủ lớn. Ta cần kiểm tra:

\[
\frac{n^{0.9}}{n/\log^2 n}
=
\frac{\log^2 n}{n^{0.1}}
\longrightarrow0.
\]

Trong trường hợp này, sai lệch vẫn nhỏ hơn ngưỡng \(n/\log^2 n\) về tiệm cận. Nhưng nếu sai lệch là \(n/\log n\), điều kiện chuẩn nêu trên không được bảo đảm. Không nên áp dụng định lý mà bỏ qua điều kiện về \(h_i(n)\).

## 12. Ý nghĩa của số mũ \(p\) trong cây đệ quy

Phương trình:

\[
\sum_i a_i b_i^p=1
\]

có thể được hiểu như một quy tắc cân bằng trọng số.

Gán cho một bài toán kích thước \(m\) trọng số \(m^p\). Một lời gọi kích thước \(m\) tạo các bài toán con kích thước xấp xỉ \(b_i m\). Tổng trọng số của các con là:

\[
\sum_i a_i(b_i m)^p
=
m^p\sum_i a_i b_i^p.
\]

Vì \(p\) được chọn sao cho tổng trong bằng \(1\), ta có:

\[
\sum_i a_i(b_i m)^p=m^p.
\]

Nói cách khác, tổng trọng số của các bài toán con bằng trọng số của bài toán cha trong mô hình lý tưởng.

Điều này giúp giải thích vì sao \(n^p\) là quy mô tự nhiên của tổng cấu trúc cây. Nếu chi phí ngoài đệ quy nhỏ hơn \(n^p\), cấu trúc phân nhánh chi phối. Nếu chi phí ngoài đệ quy cùng bậc, mỗi mức đóng góp đáng kể và tạo thêm logarit. Nếu chi phí lớn hơn, công việc tại các nút trên chi phối.

Đây là trực giác hữu ích để hiểu định lý, không thay thế các giả thiết chính thức.

## 13. So sánh Akra–Bazzi với định lý Master

| Đặc điểm | Master cơ bản | Akra–Bazzi |
|---|---|---|
| Dạng điển hình | \(T(n)=aT(n/b)+g(n)\) | \(T(n)=\sum_i a_iT(b_i n+h_i(n))+g(n)\) |
| Kích thước bài toán con | Cùng tỷ lệ \(1/b\) | Có thể có nhiều tỷ lệ \(b_i\) |
| Số mũ đặc trưng | \(\log_b a\) | Nghiệm \(p\) của \(\sum_i a_i b_i^p=1\) |
| Chi phí ngoài đệ quy | So sánh với \(n^{\log_b a}\) | Dùng tích phân \(\int g(u)/u^{p+1}\,du\) |
| Sai lệch làm tròn | Thường được xử lý trong dạng chuẩn | Có điều kiện nhiễu \(h_i\) cụ thể |
| Trường hợp sử dụng | Chia đều | Chia không đều hoặc nhiều tỷ lệ |

Nếu truy hồi có dạng Master cơ bản, có thể dùng Master để giải nhanh. Akra–Bazzi cũng áp dụng cho nhiều truy hồi dạng đó, nhưng không cần dùng công cụ tổng quát khi bài toán đã có cấu trúc đơn giản.

### Akra–Bazzi không giải mọi truy hồi

Định lý không phải công cụ phổ quát cho mọi quan hệ đệ quy. Cần xem xét phương pháp khác khi:

- Kích thước bài toán con không phải tỷ lệ cố định của \(n\).
- Hệ số hoặc số nhánh thay đổi mạnh theo \(n\).
- Các nhánh chồng lặp trạng thái và có memoization.
- Truy hồi phụ thuộc nhiều tham số không thể quy về một biến.
- Chi phí ngoài đệ quy không thỏa điều kiện tăng trưởng của phiên bản định lý.
- Có phụ thuộc giữa các nhánh làm mô hình tổng độc lập không phù hợp.

Trong các trường hợp đó, có thể dùng cây đệ quy trực tiếp, thế và chứng minh, truy hồi nhiều tham số, hàm sinh hoặc một định lý chuyên biệt khác.

## 14. Quy trình áp dụng Akra–Bazzi

Khi gặp truy hồi chia không đều, hãy thực hiện theo thứ tự:

1. **Xác định kích thước đầu vào:** chọn biến \(n\) hoặc \(x\) đại diện cho quy mô bài toán.
2. **Đếm các nhóm bài toán con:** ghi hệ số \(a_i\) cho từng nhóm.
3. **Xác định tỷ lệ kích thước:** ghi \(b_i\) và các sai lệch \(h_i(n)\) nếu có.
4. **Tách chi phí ngoài đệ quy:** xác định \(g(n)\), bao gồm phân hoạch, sao chép và kết hợp.
5. **Kiểm tra giả thiết:** xác nhận \(a_i>0\), \(0<b_i<1\), sai lệch đủ nhỏ và \(g\) phù hợp.
6. **Lập phương trình đặc trưng:** \(\sum_i a_i b_i^p=1\).
7. **Tìm \(p\):** giải chính xác hoặc chặn nghiệm bằng tính đơn điệu.
8. **Lập tích phân:** \(\int_1^n g(u)/u^{p+1}\,du\).
9. **Tính bậc tích phân:** so sánh số mũ của \(g\) với \(p\), hoặc tính trực tiếp.
10. **Nhân với \(n^p\):** giữ số hạng \(1\) trong công thức và rút gọn.
11. **Nêu loại bảo đảm:** trường hợp xấu nhất, trung bình hay kỳ vọng nếu kích thước con phụ thuộc dữ liệu hoặc ngẫu nhiên.

### Mẫu trình bày lời giải

Với:

\[
T(n)=\sum_{i=1}^{k}a_iT(b_i n)+g(n),
\]

ta trình bày:

**Bước 1.** Ghi các cặp \((a_i,b_i)\).

**Bước 2.** Giải:

\[
\sum_{i=1}^{k}a_i b_i^p=1
\]

để tìm nghiệm duy nhất \(p\).

**Bước 3.** Dùng công thức:

\[
T(n)=
\Theta\left(
n^p\left(
1+\int_1^n\frac{g(u)}{u^{p+1}}\,du
\right)
\right).
\]

**Bước 4.** Tính tích phân và kết luận bậc tiệm cận.

Cách trình bày này giúp người đọc kiểm tra riêng phần mô hình hóa, phần giải phương trình và phần tính tích phân.

## 15. Những lỗi thường gặp

**Ép mọi bài toán con về cùng một tỷ lệ.** Với các kích thước \(n/3\) và \(2n/3\), không có một \(b\) duy nhất đại diện cho cả hai. Hãy giữ từng tỷ lệ riêng.

**Dùng sai phương trình xác định \(p\).** Phương trình là \(\sum_i a_i b_i^p=1\), không phải tổng \(a_i/b_i^p\) hoặc tổng các tỷ lệ không có lũy thừa.

**Quên hệ số số lượng bài toán con.** Nếu có hai bài toán con kích thước \(n/3\), thành phần tương ứng là \(2(1/3)^p\), không phải chỉ \((1/3)^p\).

**So sánh sai \(d\) với \(p\).** Với \(g(n)=\Theta(n^d)\), phải so sánh số mũ \(d\) với nghiệm \(p\), không phải với số lượng nhánh hoặc một tỷ lệ đơn lẻ.

**Bỏ số hạng \(1\) trong công thức tích phân.** Số hạng này giữ lại đóng góp của cấu trúc đệ quy. Trong trường hợp \(d<p\), nó quyết định kết quả \(\Theta(n^p)\).

**Tính sai tích phân tại trường hợp cân bằng.** Khi \(d=p\), tích phân là \(\int du/u=\Theta(\log n)\), không phải hằng số.

**Áp dụng định lý khi sai lệch quá lớn.** Floor và ceiling thường tạo sai lệch \(O(1)\), nhưng một sai lệch phụ thuộc \(n\) cần được kiểm tra với điều kiện của định lý.

**Bỏ qua chi phí ngoài đệ quy.** Phân hoạch, sao chép hoặc trộn có thể chi phối thời gian. Phải đưa tất cả vào \(g(n)\).

**Nhầm tổng thời gian với thời gian song song.** Akra–Bazzi ở dạng trên mô hình hóa tổng công việc hoặc thời gian tuần tự. Đường găng của thực thi song song cần một truy hồi khác.

**Tìm nghiệm số quá chính xác khi không cần thiết.** Nếu chỉ cần biết \(p<1\), có thể chứng minh bằng cách đánh giá phương trình tại \(p=1\). Không nhất thiết phải tính nhiều chữ số thập phân.

## 16. Bài tập tự kiểm tra

### Bài 1 — Hai tỷ lệ không đều

Cho:

\[
T(n)=T(n/3)+T(2n/3)+1.
\]

Tìm \(p\) và xác định thời gian chạy.

**Gợi ý:** Thử \(p=1\), rồi so sánh \(g(n)=\Theta(1)\) với \(n^p\).

**Đáp án:** \(1/3+2/3=1\), nên \(p=1\). Vì \(d=0<p\), \(T(n)=\Theta(n)\).

### Bài 2 — Chi phí tuyến tính ở ví dụ trên

Cho:

\[
T(n)=T(n/3)+T(2n/3)+n.
\]

Tìm \(p\) và tính tích phân.

**Đáp án:** \(p=1\), và:

\[
T(n)=\Theta\left(n\left(1+\int_1^n\frac1u\,du\right)\right)
=\Theta(n\log n).
\]

### Bài 3 — Hai bài toán con \(n/2\) và \(n/4\)

Cho:

\[
T(n)=T(n/2)+T(n/4)+1.
\]

Tìm \(p\) bằng cách đặt \(y=2^{-p}\).

**Đáp án:** \(y+y^2=1\), nên \(y=1/\varphi\). Do đó \(p=\log_2\varphi\). Vì chi phí ngoài đệ quy là hằng số, \(T(n)=\Theta(n^{\log_2\varphi})\).

### Bài 4 — Chặn nghiệm

Cho \(p\) thỏa:

\[
(1/2)^p+(1/3)^p=1.
\]

Chứng minh \(0<p<1\) mà không cần tính gần đúng.

**Đáp án:** Tại \(p=0\), tổng bằng \(2>1\). Tại \(p=1\), tổng bằng \(5/6<1\). Hàm giảm nghiêm ngặt nên nghiệm nằm giữa \(0\) và \(1\).

### Bài 5 — Chi phí ngoài đệ quy bậc hai

Cho:

\[
T(n)=T(n/2)+T(n/3)+n^2.
\]

Dựa vào kết quả bài 4, xác định thời gian chạy.

**Đáp án:** \(0<p<1<2=d\), nên chi phí ngoài đệ quy trội và \(T(n)=\Theta(n^2)\).

### Bài 6 — Chi phí đúng ngưỡng

Với truy hồi:

\[
T(n)=T(n/2)+T(n/4)+n^p,
\]

trong đó \(p\) là nghiệm của phương trình đặc trưng, hãy xác định thời gian chạy.

**Đáp án:** \(d=p\), nên \(T(n)=\Theta(n^p\log n)\).

### Bài 7 — Có hai nhánh cùng tỷ lệ

Một lời gọi tạo hai bài toán con kích thước \(n/3\), một bài toán con kích thước \(n/2\), và làm công việc tuyến tính. Hãy viết phương trình xác định \(p\).

**Đáp án:**

\[
2(1/3)^p+(1/2)^p=1.
\]

Sau khi tìm \(p\), so sánh \(d=1\) với \(p\) để áp dụng công thức.

### Bài 8 — Kiểm tra sai lệch làm tròn

Một truy hồi có kích thước con \(\lfloor n/3\rfloor\) và \(\lceil2n/3\rceil\). Sai lệch so với tỷ lệ lý tưởng có bậc nào? Có phù hợp với điều kiện nhiễu nhỏ của Akra–Bazzi không?

**Đáp án:** Mỗi sai lệch là \(O(1)\), nhỏ hơn \(O(n/\log^2 n)\) khi \(n\) đủ lớn, nên phù hợp với điều kiện nhiễu chuẩn.

### Bài 9 — Phân biệt Master và Akra–Bazzi

Với:

\[
T(n)=3T(n/2)+n,
\]

nên dùng công cụ nào? Còn với:

\[
T(n)=T(n/3)+T(2n/3)+n,
\]

nên dùng công cụ nào?

**Đáp án:** Truy hồi đầu có cùng tỷ lệ \(n/2\), nên định lý Master cơ bản phù hợp. Truy hồi sau có hai tỷ lệ khác nhau, nên Akra–Bazzi phù hợp.

### Bài 10 — Chi phí có logarit

Cho:

\[
T(n)=T(n/3)+T(2n/3)+n\log n.
\]

Xác định \(p\) và thời gian chạy.

**Đáp án:** \(p=1\). Vì \(g(n)=\Theta(n\log n)\) và số mũ \(d=p=1\), tích phân là \(\Theta((\log n)^2)\). Do đó:

\[
T(n)=\Theta(n(\log n)^2).
\]

## 17. Tiêu chí hoàn thành bài học

Bạn đã nắm được định lý Akra–Bazzi khi có thể:

- Nhận ra truy hồi có nhiều tỷ lệ kích thước bài toán con.
- Viết dạng \(T(n)=\sum_i a_iT(b_i n+h_i(n))+g(n)\).
- Kiểm tra điều kiện về hệ số, tỷ lệ và sai lệch kích thước.
- Lập phương trình \(\sum_i a_i b_i^p=1\).
- Tìm nghiệm \(p\) bằng đại số, chặn nghiệm hoặc phương pháp số.
- Áp dụng công thức tích phân Akra–Bazzi.
- Phân tích ba trường hợp \(d<p\), \(d=p\) và \(d>p\).
- Xử lý chi phí ngoài đệ quy có thừa số logarit.
- Giải các truy hồi với kích thước con không bằng nhau.
- Giải thích vì sao phép làm tròn thường không đổi bậc tiệm cận.
- Phân biệt phạm vi Akra–Bazzi với định lý Master cơ bản.
- Nêu rõ khi nào cần cây đệ quy hoặc phương pháp khác.

Akra–Bazzi mở rộng phân tích chia để trị bằng cách giữ riêng từng tỷ lệ kích thước bài toán con. Phương trình \(\sum_i a_i b_i^p=1\) xác định số mũ đặc trưng của cấu trúc phân nhánh; tích phân của \(g(u)/u^{p+1}\) đo đóng góp của công việc ngoài đệ quy. Khi mô hình truy hồi và các giả thiết được kiểm tra đúng, ta có thể phân tích cả những thuật toán chia không đều mà định lý Master cơ bản không biểu diễn trực tiếp.
