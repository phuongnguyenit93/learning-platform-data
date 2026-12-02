# Hàm sinh thông thường của một dãy

## 1. Mã hóa một dãy thành một biểu thức

Một dãy số thường được viết dưới dạng:

\[
a_0,a_1,a_2,\ldots
\]

Ta có thể lưu toàn bộ dãy vào một chuỗi lũy thừa bằng cách đặt mỗi số vào hệ số của một lũy thừa khác nhau:

\[
A(x)=a_0+a_1x+a_2x^2+a_3x^3+\cdots.
\]

Biểu thức này là **hàm sinh thông thường** của dãy, thường viết tắt là **OGF**, từ tiếng Anh *ordinary generating function*.

Vai trò ban đầu của \(x\) là đánh dấu chỉ số. Hệ số trước \(x^n\) chứa giá trị ở vị trí \(n\). Ta chưa cần thay một số cụ thể vào \(x\).

Ví dụ, dãy:

\[
1,3,5,7,\ldots
\]

có hàm sinh:

\[
A(x)=1+3x+5x^2+7x^3+\cdots.
\]

Trong module nền tảng toán học cho khoa học máy tính, hàm sinh nối dãy số và nguyên lý đếm với đại số. Các thao tác như cộng số phương án, ghép hai thành phần hay cộng dồn một dãy có thể được chuyển thành thao tác trên biểu thức. Từ đó, ta có thêm một công cụ để giải truy hồi và mô hình hóa số lượng cấu hình theo kích thước.

## 2. Định nghĩa và ký hiệu lấy hệ số

Cho dãy \((a_n)_{n\ge0}\). Hàm sinh thông thường của dãy là:

\[
\boxed{A(x)=\sum_{n=0}^{\infty}a_nx^n.}
\]

Ta viết:

\[
\boxed{[x^n]A(x)=a_n.}
\]

Ký hiệu \([x^n]\) được đọc là “hệ số của \(x^n\)”. Nó không phải phép thay \(x=n\) và cũng không phải phép tính \(A(n)\).

Ví dụ:

\[
[x^2](4+7x+9x^2+2x^4)=9,
\]

\[
[x^3](4+7x+9x^2+2x^4)=0.
\]

Hạng tử không được viết ra có hệ số bằng 0. Hệ số hằng chính là \(a_0\):

\[
[x^0]A(x)=a_0.
\]

### Dãy hữu hạn

Nếu dãy hữu hạn \(a_0,\ldots,a_N\) được hiểu là bằng 0 ở mọi chỉ số lớn hơn \(N\), hàm sinh là đa thức:

\[
A(x)=\sum_{n=0}^{N}a_nx^n.
\]

Ví dụ, dãy \(2,0,3,0,0,\ldots\) có OGF là \(2+3x^2\).

### Dãy bắt đầu từ chỉ số 1

Có hai cách mã hóa thường gặp:

\[
\sum_{n=1}^{\infty}a_nx^n
\quad\text{và}\quad
\sum_{n=1}^{\infty}a_nx^{n-1}.
\]

Hai biểu thức khác nhau một thừa số \(x\). Vì vậy phải công bố quy ước chỉ số. Trong bài này, OGF mặc định dùng chỉ số bắt đầu từ 0, và \(a_n\) gắn với \(x^n\).

## 3. Chuỗi lũy thừa hình thức và vấn đề hội tụ

Có hai cách nhìn một hàm sinh.

### 3.1. Cách nhìn hình thức

Ta xem \(A(x)\) là một chuỗi lũy thừa hình thức, tức một cách ghi dãy hệ số. Hai chuỗi bằng nhau khi và chỉ khi mọi hệ số tương ứng bằng nhau:

\[
\sum_{n\ge0}a_nx^n=\sum_{n\ge0}b_nx^n
\quad\Longleftrightarrow\quad
a_n=b_n\text{ với mọi }n\ge0.
\]

Không cần hỏi chuỗi hội tụ tại những giá trị số nào của \(x\) để cộng, nhân hoặc so sánh các hệ số theo định nghĩa hình thức.

Chẳng hạn, dãy \(a_n=n!\) vẫn có OGF hình thức:

\[
\sum_{n\ge0}n!x^n,
\]

dù chuỗi số này không hội tụ tại bất kỳ \(x\ne0\) nào. Với \(x\ne0\), độ lớn của các số hạng cuối cùng không tiến về 0 vì tỉ số độ lớn hai số hạng liên tiếp là \((n+1)|x|\).

### 3.2. Cách nhìn giải tích

Nếu chuỗi hội tụ với một số giá trị \(x\), nó cũng xác định một hàm số trên miền hội tụ. Khi thay số, lấy giới hạn hoặc dùng kết quả giải tích, cần xét các điều kiện hội tụ liên quan.

Trong các bài toán đếm cơ bản, cách nhìn hình thức thường đã đủ. Đây là lý do ta có thể thao tác với hàm sinh để tìm hệ số mà không cần chọn một giá trị số cho \(x\).

### Một ví dụ quan trọng

Đẳng thức:

\[
1+x+x^2+\cdots=\frac{1}{1-x}
\]

có nghĩa hình thức vì nhân vế trái với \(1-x\) cho hệ số hằng bằng 1 và mọi hệ số bậc dương bằng 0. Nếu hiểu như tổng của chuỗi số với \(x\) thực hoặc phức, đẳng thức tổng vô hạn áp dụng khi \(|x|<1\).

Không được thay \(x=1\) vào chuỗi này để kết luận tổng vô hạn bằng \(1/(1-1)\).

## 4. Các hàm sinh cơ bản cần nhận diện

### 4.1. Dãy hằng bằng 1

Từ cấp số nhân hình thức:

\[
\boxed{\sum_{n\ge0}x^n=\frac{1}{1-x}.}
\]

OGF của \(1,1,1,\ldots\) là \(1/(1-x)\).

Nếu dãy hằng bằng \(c\), OGF là \(c/(1-x)\).

### 4.2. Dãy cấp số nhân

Thay \(x\) bằng \(rx\):

\[
\boxed{\sum_{n\ge0}r^nx^n=\frac{1}{1-rx}.}
\]

Ví dụ, dãy \(1,2,4,8,\ldots\) có OGF \(1/(1-2x)\).

Nếu dãy là \(c,cr,cr^2,\ldots\), OGF là \(c/(1-rx)\).

### 4.3. Dãy \(0,1,2,3,\ldots\)

Lấy đạo hàm hình thức của \(1/(1-x)\):

\[
\sum_{n\ge1}nx^{n-1}=\frac{1}{(1-x)^2}.
\]

Nhân với \(x\):

\[
\boxed{\sum_{n\ge0}nx^n=\frac{x}{(1-x)^2}.}
\]

Do đó dãy \(1,3,5,7,\ldots\), tức \(a_n=2n+1\), có OGF:

\[
A(x)=\frac{2x}{(1-x)^2}+\frac{1}{1-x}
=\frac{1+x}{(1-x)^2}.
\]

### 4.4. Dãy \(1,2,3,4,\ldots\)

Cộng hai dãy \(n\) và 1:

\[
\boxed{\sum_{n\ge0}(n+1)x^n=\frac{1}{(1-x)^2}.}
\]

Đây là khác biệt một chỉ số so với OGF của dãy \(n\). Kiểm tra hệ số hằng giúp phát hiện nhầm lẫn: \(1/(1-x)^2\) có hệ số hằng 1, còn \(x/(1-x)^2\) có hệ số hằng 0.

### 4.5. Dãy hữu hạn từ hệ số nhị thức

Với số nguyên \(N\ge0\), định lý nhị thức cho:

\[
\boxed{(1+x)^N=\sum_{n=0}^{N}\binom Nn x^n.}
\]

Đây là OGF của dãy \(\binom N0,\binom N1,\ldots,\binom NN\), sau đó là các số 0.

## 5. Phép cộng và phép nhân với hằng số

Nếu:

\[
A(x)=\sum_{n\ge0}a_nx^n,
\qquad B(x)=\sum_{n\ge0}b_nx^n,
\]

thì:

\[
\boxed{\alpha A(x)+\beta B(x)
=\sum_{n\ge0}(\alpha a_n+\beta b_n)x^n.}
\]

Ví dụ, \(a_n=2^n+n\) có hàm sinh:

\[
A(x)=\frac{1}{1-2x}+\frac{x}{(1-x)^2}.
\]

Trong bài toán đếm, phép cộng có thể biểu diễn lựa chọn giữa hai loại đối tượng rời nhau, với cùng cách đo kích thước. Nếu hai loại có phần giao mà vẫn cộng thẳng, một số đối tượng sẽ bị tính nhiều lần.

Hàm sinh cũng có thể có hệ số âm hoặc hệ số thực. Khi đó nó vẫn mã hóa một dãy hợp lệ, nhưng các hệ số không nhất thiết mang nghĩa số lượng đối tượng.

## 6. Dịch chỉ số bằng cách nhân với lũy thừa của \(x\)

Với \(r\ge0\):

\[
x^rA(x)=\sum_{n\ge0}a_nx^{n+r}.
\]

Dãy hệ số của \(x^rA(x)\) được thêm \(r\) số 0 ở đầu:

\[
\underbrace{0,\ldots,0}_{r\text{ số}},a_0,a_1,a_2,\ldots.
\]

Do đó:

\[
\boxed{[x^n]x^rA(x)=
\begin{cases}
a_{n-r},&n\ge r,\\
0,&0\le n<r.
\end{cases}}
\]

Ngược lại, OGF của dãy bỏ phần tử đầu là:

\[
\boxed{\sum_{n\ge0}a_{n+1}x^n=\frac{A(x)-a_0}{x}.}
\]

Tử số có hệ số hằng bằng 0 nên chia cho \(x\) chỉ hạ mọi số mũ xuống một bậc, không tạo số mũ âm.

Tổng quát:

\[
\sum_{n\ge0}a_{n+r}x^n
=
\frac{A(x)-a_0-a_1x-\cdots-a_{r-1}x^{r-1}}{x^r}.
\]

Đây là thao tác xuất hiện thường xuyên khi chuyển truy hồi sang phương trình hàm sinh. Các số hạng ban đầu không được bỏ quên.

## 7. Tích hai hàm sinh và phép chập

Phép nhân chuỗi lũy thừa được định nghĩa bằng cách gom các tích có cùng tổng số mũ:

\[
\boxed{
A(x)B(x)=
\sum_{n\ge0}
\left(\sum_{k=0}^{n}a_kb_{n-k}\right)x^n.
}
\]

Vì vậy:

\[
\boxed{[x^n]A(x)B(x)=\sum_{k=0}^{n}a_kb_{n-k}.}
\]

Dãy hệ số tích là **phép chập** của hai dãy hệ số. Nó không phải dãy \(a_nb_n\).

Mỗi hệ số của tích chỉ cần một tổng hữu hạn gồm \(n+1\) số hạng, nên phép nhân hình thức được xác định ngay cả khi không bàn đến hội tụ.

### Diễn giải tổ hợp

Giả sử \(a_k\) đếm số đối tượng loại A có kích thước \(k\), còn \(b_j\) đếm số đối tượng loại B có kích thước \(j\). Nếu một đối tượng mới là cặp có thứ tự gồm một thành phần A và một thành phần B, kích thước tổng bằng tổng kích thước hai thành phần, thì số đối tượng mới kích thước \(n\) là:

\[
\sum_{k=0}^{n}a_kb_{n-k}.
\]

Do đó OGF của loại mới là \(A(x)B(x)\), với điều kiện cách ghép và cách tách thành hai thành phần là duy nhất theo mô hình.

### Ví dụ: nghiệm không âm của \(u+v=n\)

Mỗi biến nhận giá trị không âm có một lựa chọn ở mỗi kích thước, nên đóng góp \(1/(1-x)\). Hai biến cho:

\[
\frac{1}{(1-x)^2}.
\]

Hệ số của \(x^n\) là \(n+1\), tương ứng với các nghiệm:

\[
(0,n),(1,n-1),\ldots,(n,0).
\]

Với các đối tượng có nhãn cần phân phối nhãn cho các thành phần, phép nhân OGF thông thường có thể chưa phản ánh đúng yếu tố chọn nhãn; hàm sinh mũ là công cụ khác thường xuất hiện trong tình huống đó.

## 8. Tổng tiền tố của một dãy

Đặt:

\[
s_n=a_0+a_1+\cdots+a_n.
\]

Nhân \(A(x)\) với \(1/(1-x)=\sum_{j\ge0}x^j\), công thức phép chập cho:

\[
[x^n]\frac{A(x)}{1-x}=\sum_{k=0}^{n}a_k.
\]

Vậy OGF của dãy tổng tiền tố là:

\[
\boxed{S(x)=\frac{A(x)}{1-x}.}
\]

Ví dụ, \(a_n=n\) có OGF \(x/(1-x)^2\). Vì thế dãy:

\[
s_n=0+1+\cdots+n=\frac{n(n+1)}2
\]

có OGF:

\[
\boxed{S(x)=\frac{x}{(1-x)^3}.}
\]

Phép nhân với \(1-x\) thực hiện thao tác ngược theo hệ số: nếu quy ước \(s_{-1}=0\), hệ số của \(x^n\) trong \((1-x)S(x)\) là \(s_n-s_{n-1}=a_n\).

## 9. Thay biến và đánh dấu những chỉ số được phép

Với số nguyên \(d\ge1\):

\[
A(x^d)=\sum_{n\ge0}a_nx^{dn}.
\]

Các hệ số xuất hiện ở những số mũ là bội của \(d\), và bằng 0 tại các vị trí còn lại.

Ví dụ:

\[
\frac{1}{1-x^2}=1+x^2+x^4+x^6+\cdots
\]

mã hóa một lựa chọn cho mỗi kích thước chẵn không âm, và không có lựa chọn cho kích thước lẻ.

Một số mô hình số lượng thường gặp:

| Số lượng được phép | Hàm sinh của một loại lựa chọn |
|---|---|
| Không âm tùy ý | \(1+x+x^2+\cdots=1/(1-x)\) |
| Chỉ 0 hoặc 1 | \(1+x\) |
| Từ 0 đến \(b\) | \(1+x+\cdots+x^b=(1-x^{b+1})/(1-x)\) |
| Ít nhất \(r\) | \(x^r/(1-x)\) |
| Bội không âm của \(d\) | \(1/(1-x^d)\) |

Trong bảng, mỗi số lượng được phép có hệ số 1. Nếu có nhiều cách tạo một số lượng, cần dùng hệ số tương ứng với số cách đó.

## 10. Ví dụ đếm tổ hợp bằng hệ số

Có các đồng xu mệnh giá 1, 2 và 3, mỗi loại được dùng không giới hạn. Không xét thứ tự các đồng xu. Đếm số cách tạo tổng bằng \(n\).

Gọi \(u,v,w\) là số đồng xu từng mệnh giá. Ta cần số nghiệm nguyên không âm của:

\[
u+2v+3w=n.
\]

Ba loại xu đóng góp lần lượt:

\[
1+x+x^2+\cdots,
\quad1+x^2+x^4+\cdots,
\quad1+x^3+x^6+\cdots.
\]

OGF của số cách là:

\[
\boxed{C(x)=\frac{1}{(1-x)(1-x^2)(1-x^3)}.}
\]

Hệ số \([x^n]C(x)\) đếm số bộ \((u,v,w)\) hợp lệ. Khi \(n=4\), có bốn cách:

\[
1+1+1+1,\quad2+1+1,\quad2+2,\quad3+1.
\]

Do đó \([x^4]C(x)=4\).

Không nhân thêm số hoán vị của các đồng xu, vì đề không xét thứ tự. Nếu các dãy đồng xu theo thứ tự khác nhau được coi là phương án khác, cần xây dựng hàm sinh khác.

### Chỉ cần hệ số đến bậc \(N\)

Để tính hệ số đến bậc \(N\), có thể cắt bỏ mọi số hạng bậc lớn hơn \(N\). Chẳng hạn, khi tìm \([x^4]C(x)\), chỉ cần nhân:

\[
(1+x+x^2+x^3+x^4)(1+x^2+x^4)(1+x^3)
\]

và giữ hệ số đến bậc 4. Các số mũ đều không âm, nên số hạng bậc lớn hơn 4 không thể góp phần vào hệ số bậc 4 sau phép nhân.

## 11. Ví dụ giải truy hồi bằng OGF

Gọi \(a_n\) là số cách lát một đoạn dài \(n\) bằng viên có độ dài 1 hoặc 2, trong đó thứ tự các viên dọc đoạn có ý nghĩa.

Điều kiện đầu:

\[
a_0=1,\qquad a_1=1.
\]

Giá trị \(a_0=1\) biểu diễn một cách lát rỗng. Với \(n\ge2\), phân loại theo viên cuối cùng cho:

\[
a_n=a_{n-1}+a_{n-2}.
\]

Đặt \(A(x)=\sum_{n\ge0}a_nx^n\). Nhân truy hồi với \(x^n\), cộng từ \(n=2\):

\[
\sum_{n\ge2}a_nx^n
=
\sum_{n\ge2}a_{n-1}x^n
+
\sum_{n\ge2}a_{n-2}x^n.
\]

Từng tổng được chuyển như sau:

\[
\sum_{n\ge2}a_nx^n=A(x)-1-x,
\]

\[
\sum_{n\ge2}a_{n-1}x^n=x(A(x)-1),
\]

\[
\sum_{n\ge2}a_{n-2}x^n=x^2A(x).
\]

Suy ra:

\[
A(x)-1-x=x(A(x)-1)+x^2A(x),
\]

nên:

\[
\boxed{A(x)=\frac{1}{1-x-x^2}.}
\]

Các hệ số đầu là:

\[
A(x)=1+x+2x^2+3x^3+5x^4+8x^5+\cdots.
\]

Biểu thức hữu tỉ mã hóa trọn vẹn truy hồi và điều kiện đầu. Mẫu số \(1-x-x^2\) có hệ số hằng 1, nên có nghịch đảo hình thức duy nhất.

Nếu dùng dãy Fibonacci với quy ước \(F_0=0,F_1=1\), OGF lại là \(x/(1-x-x^2)\). Cùng truy hồi nhưng khác điều kiện đầu có thể tạo tử số khác nhau.

## 12. Đạo hàm hình thức và trọng số theo chỉ số

Đạo hàm hình thức được định nghĩa từng hệ số:

\[
A'(x)=\sum_{n\ge1}na_nx^{n-1}.
\]

Vì vậy:

\[
\boxed{xA'(x)=\sum_{n\ge0}na_nx^n.}
\]

Toán tử \(x\,d/dx\) nhân hệ số thứ \(n\) với \(n\). Áp dụng hai lần cho:

\[
x\frac{d}{dx}\left(xA'(x)\right)
=\sum_{n\ge0}n^2a_nx^n.
\]

Ví dụ, từ \(\sum_{n\ge0}nx^n=x/(1-x)^2\), ta thu được:

\[
\boxed{\sum_{n\ge0}n^2x^n=\frac{x(1+x)}{(1-x)^3}.}
\]

Các phép đạo hàm này có ý nghĩa hệ số, không đòi hỏi trước rằng chuỗi phải hội tụ trên một khoảng. Nếu chuyển sang phát biểu về hàm số và giá trị tại điểm cụ thể, cần xét điều kiện giải tích tương ứng.

## 13. OGF khác hàm sinh mũ

Hàm sinh mũ, viết tắt EGF, của cùng dãy là:

\[
\widehat A(x)=\sum_{n\ge0}a_n\frac{x^n}{n!}.
\]

Hai cách mã hóa khác nhau ở thừa số \(n!\):

| Loại | Định nghĩa | Khôi phục \(a_n\) |
|---|---|---|
| OGF | \(A(x)=\sum_n a_nx^n\) | \(a_n=[x^n]A(x)\) |
| EGF | \(\widehat A(x)=\sum_n a_nx^n/n!\) | \(a_n=n![x^n]\widehat A(x)\) |

Ví dụ, dãy hằng 1 có OGF \(1/(1-x)\), nhưng EGF là \(e^x\). Không thể đổi hai biểu thức cho nhau mà vẫn giữ nguyên ý nghĩa của hệ số.

OGF là cách mã hóa mặc định trong bài này. Khi tài liệu nói “hàm sinh” mà chưa chỉ rõ loại, cần đọc định nghĩa thay vì đoán theo hình thức của kết quả.

## 14. Kiểm tra một hàm sinh tìm được

Sau khi biến đổi, nên thực hiện các kiểm tra ngắn:

- Hệ số hằng có đúng \(a_0\) không?
- Một vài hệ số đầu có khớp dãy hoặc các trường hợp đếm trực tiếp không?
- Những vị trí bắt buộc có hệ số 0, chẳng hạn chỉ số lẻ khi chỉ cho kích thước chẵn, có được giữ đúng không?
- Truy hồi có bắt đầu ở đúng chỉ số đã dùng khi lấy tổng không?
- Mọi phép chia trong chuỗi hình thức có hợp lệ không?

Với hệ số thực hoặc hữu tỉ, một chuỗi có nghịch đảo nhân dưới dạng chuỗi lũy thừa thông thường khi và chỉ khi hệ số hằng khác 0. Vì vậy \(1/(1-x)\) và \(1/(1-x-x^2)\) là những OGF hình thức hợp lệ, còn \(1/x\) có số mũ âm và không phải OGF dạng \(\sum_{n\ge0}a_nx^n\).

Đối với biểu thức như \((A(x)-a_0)/x\), phép chia vẫn hợp lệ vì tử số đã có thừa số \(x\).

## 15. Bài tập tự kiểm tra

### Bài 1 — Đọc hệ số

Cho \(A(x)=3+2x^2+5x^4\). Tìm \(a_0,a_1,a_2,a_3,a_4\).

**Lời giải.** Dãy hệ số là \(3,0,2,0,5\). Mọi hệ số sau \(a_4\) bằng 0.

### Bài 2 — Dãy cấp số nhân có hệ số đầu

Tìm OGF của \(a_n=3\cdot2^n\) với \(n\ge0\).

**Lời giải.**

\[
A(x)=\frac{3}{1-2x}.
\]

Hệ số hằng là 3, phù hợp với \(a_0=3\).

### Bài 3 — Dịch và hệ số lẻ

Tìm OGF của dãy có \(a_n=1\) nếu \(n\) lẻ, và \(a_n=0\) nếu \(n\) chẵn.

**Lời giải.** Các số mũ xuất hiện là \(1,3,5,\ldots\), nên:

\[
A(x)=x+x^3+x^5+\cdots=\frac{x}{1-x^2}.
\]

### Bài 4 — Nhân hai hàm sinh

Tìm hệ số của \(x^n\) trong \(\dfrac{1}{1-x}\dfrac{1}{1-2x}\).

**Lời giải.** Hai dãy hệ số là 1 và \(2^n\). Phép chập cho:

\[
[x^n]\frac{1}{(1-x)(1-2x)}
=\sum_{k=0}^{n}2^{n-k}=2^{n+1}-1.
\]

Không phải \(1\cdot2^n\), vì tích OGF không phải phép nhân từng cặp hệ số cùng chỉ số.

### Bài 5 — Một biến bị giới hạn

Đếm nghiệm nguyên không âm của \(u+v=n\) với \(0\le u\le2\), và viết OGF.

**Lời giải.** Biến \(u\) đóng góp \(1+x+x^2\), còn \(v\) đóng góp \(1/(1-x)\). Do đó:

\[
A(x)=\frac{1+x+x^2}{1-x}.
\]

Dãy số nghiệm là \(1,2,3,3,3,\ldots\): khi \(n\ge2\), có ba lựa chọn \(u=0,1,2\), và \(v=n-u\) được xác định duy nhất.

Hàm sinh thông thường giữ nguyên thông tin của một dãy nhưng đặt thông tin ấy vào một dạng có thể thao tác bằng đại số. Ý nghĩa của hệ số, quy ước chỉ số và cách ghép đối tượng là ba điểm cần xác định trước khi sử dụng các công thức biến đổi.