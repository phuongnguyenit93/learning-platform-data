# Truy hồi tuyến tính không thuần nhất

Một dãy có thể được tạo ra từ các số hạng trước đó và một tác động bên ngoài thay đổi theo chỉ số. Ví dụ, số dư tài khoản ở kỳ tiếp theo có thể bằng số dư hiện tại cộng tiền lãi rồi cộng khoản nạp mới; trạng thái của một mô hình tính toán có thể phụ thuộc tuyến tính vào các trạng thái trước và một lượng đầu vào mới. Những quy tắc như vậy được mô tả bằng **truy hồi tuyến tính không thuần nhất**.

Để giải loại truy hồi này, ta thường tách bài toán thành hai phần: giải truy hồi thuần nhất tương ứng và tìm một nghiệm riêng cho phần tác động bên ngoài. Tổng của hai nghiệm đó tạo thành nghiệm tổng quát. Bài học tập trung vào truy hồi tuyến tính hệ số hằng, phương trình đặc trưng, cách chọn dạng nghiệm riêng và trường hợp cộng hưởng khi dạng dự đoán trùng với nghiệm thuần nhất.

## 1. Truy hồi tuyến tính là gì?

Một truy hồi tuyến tính bậc \(k\) có dạng tổng quát:

\[
a_n+c_1a_{n-1}+c_2a_{n-2}+\cdots+c_ka_{n-k}=g(n)
\]

với \(n\) từ một chỉ số đủ lớn trở đi. Trong bài này:

- \(a_n\) là số hạng cần xác định.
- \(c_1,\ldots,c_k\) là các hằng số, với \(c_k\ne0\) để bậc truy hồi thực sự là \(k\).
- \(g(n)\) là hàm đã biết, gọi là **số hạng không thuần nhất** hoặc **hàm cưỡng bức**.
- Cần có \(k\) điều kiện ban đầu liên tiếp để xác định duy nhất dãy, trong trường hợp hệ số của \(a_n\) đã được chuẩn hóa thành 1 và \(c_k\ne0\).

Truy hồi là **tuyến tính** vì các số hạng \(a_n,a_{n-1},\ldots,a_{n-k}\) chỉ xuất hiện ở lũy thừa một, không nhân với nhau và không nằm bên trong hàm phi tuyến.

Ví dụ tuyến tính:

\[
a_n=3a_{n-1}-2a_{n-2}+n
\]

Ví dụ không tuyến tính:

\[
a_n=a_{n-1}^2+1
\]

vì số hạng trước bị bình phương.

Nếu \(g(n)=0\) với mọi \(n\), ta có **truy hồi tuyến tính thuần nhất**. Nếu \(g(n)\) không đồng nhất bằng 0, truy hồi là **không thuần nhất**.

## 2. Vì sao tách thành phần thuần nhất và nghiệm riêng?

Xét truy hồi:

\[
a_n+c_1a_{n-1}+\cdots+c_ka_{n-k}=g(n)
\]

Trước hết xét phương trình thuần nhất tương ứng:

\[
a_n+c_1a_{n-1}+\cdots+c_ka_{n-k}=0
\]

Gọi \(a_n^{(h)}\) là một nghiệm của phương trình thuần nhất. Tiếp theo, tìm một dãy \(a_n^{(p)}\) thỏa phương trình không thuần nhất ban đầu:

\[
a_n^{(p)}+c_1a_{n-1}^{(p)}+\cdots+c_ka_{n-k}^{(p)}=g(n)
\]

Khi đó:

\[
a_n=a_n^{(h)}+a_n^{(p)}
\]

là nghiệm của truy hồi ban đầu, vì phép toán tuyến tính phân phối qua tổng:

\[
\begin{aligned}
&a_n+c_1a_{n-1}+\cdots+c_ka_{n-k}\\
={}&
\big(a_n^{(h)}+c_1a_{n-1}^{(h)}+\cdots+c_ka_{n-k}^{(h)}\big)\\
&+\big(a_n^{(p)}+c_1a_{n-1}^{(p)}+\cdots+c_ka_{n-k}^{(p)}\big)\\
={}&0+g(n)=g(n)
\end{aligned}
\]

Tập nghiệm của phần thuần nhất tạo thành không gian nghiệm. Nếu \(a_n^{(p)}\) là một nghiệm riêng thì mọi nghiệm của truy hồi không thuần nhất đều có dạng \(a_n^{(p)}+a_n^{(h)}\), với \(a_n^{(h)}\) là nghiệm thuần nhất. Nghiệm riêng không nhất thiết duy nhất; hai nghiệm riêng bất kỳ chỉ khác nhau bởi một nghiệm thuần nhất.

## 3. Giải phần thuần nhất bằng phương trình đặc trưng

Xét truy hồi thuần nhất hệ số hằng:

\[
a_n+c_1a_{n-1}+\cdots+c_ka_{n-k}=0
\]

Ta thử nghiệm dạng:

\[
a_n=r^n
\]

Thay vào truy hồi:

\[
r^n+c_1r^{n-1}+\cdots+c_kr^{n-k}=0
\]

Nếu \(r\ne0\), chia cho \(r^{n-k}\), thu được **phương trình đặc trưng**:

\[
r^k+c_1r^{k-1}+\cdots+c_k=0
\]

Các nghiệm của đa thức đặc trưng quyết định dạng nghiệm thuần nhất.

### Các nghiệm đặc trưng phân biệt

Nếu phương trình đặc trưng có \(k\) nghiệm phân biệt \(r_1,\ldots,r_k\), nghiệm tổng quát của phần thuần nhất là:

\[
a_n^{(h)}=C_1r_1^n+C_2r_2^n+\cdots+C_kr_k^n
\]

Các hằng số \(C_i\) được xác định từ điều kiện ban đầu sau khi đã có nghiệm riêng.

### Nghiệm lặp

Nếu \(r\) là nghiệm bội \(m\), các thành phần tương ứng trong nghiệm thuần nhất là:

\[
(C_0+C_1n+\cdots+C_{m-1}n^{m-1})r^n
\]

Ví dụ, phương trình đặc trưng có nghiệm \(r=2\) bội 2 thì phần nghiệm tương ứng có dạng:

\[
(C_1+C_2n)2^n
\]

Nếu có nhiều nghiệm khác nhau, ta cộng các thành phần nghiệm ứng với từng nghiệm và bội của nó. Với nghiệm phức liên hợp, có thể ghép hai thành phần liên hợp thành biểu thức thực dùng sin và cos.

## 4. Tìm nghiệm riêng bằng cách dự đoán dạng

Sau khi giải phần thuần nhất, ta cần tìm một nghiệm riêng \(a_n^{(p)}\). Với truy hồi hệ số hằng, dạng của \(g(n)\) thường gợi ý dạng nghiệm riêng.

### Vế phải là hằng số hoặc đa thức

Nếu:

\[
g(n)=P_d(n)
\]

trong đó \(P_d\) là đa thức bậc \(d\), ta thường thử một đa thức tổng quát cùng bậc:

\[
a_n^{(p)}=A_dn^d+\cdots+A_1n+A_0
\]

Sau đó thay vào truy hồi và so sánh hệ số.

Nếu \(r=1\) là nghiệm của phương trình đặc trưng với bội \(s\), dạng dự đoán phải nhân thêm \(n^s\):

\[
a_n^{(p)}=n^sQ_d(n)
\]

với \(Q_d\) là đa thức bậc \(d\). Đây là trường hợp cộng hưởng.

### Vế phải là hàm mũ

Nếu:

\[
g(n)=C\lambda^n,\qquad \lambda\ne0
\]

ta thử:

\[
a_n^{(p)}=A\lambda^n
\]

Nếu \(\lambda\) không phải nghiệm của phương trình đặc trưng, dạng này thường dùng được. Nếu \(\lambda\) là nghiệm bội \(s\), cần nhân thêm \(n^s\):

\[
a_n^{(p)}=A n^s\lambda^n
\]

### Vế phải là đa thức nhân hàm mũ

Nếu:

\[
g(n)=P_d(n)\lambda^n
\]

ta thử:

\[
a_n^{(p)}=\lambda^nQ_d(n)
\]

với \(Q_d\) là đa thức bậc \(d\). Nếu \(\lambda\) là nghiệm đặc trưng bội \(s\), nhân thêm \(n^s\):

\[
a_n^{(p)}=n^s\lambda^nQ_d(n)
\]

### Vế phải là tổng nhiều dạng

Nếu \(g(n)\) là tổng của nhiều thành phần, chẳng hạn:

\[
g(n)=P(n)+Q(n)\lambda^n
\]

ta có thể tìm một nghiệm riêng bằng tổng các nghiệm riêng tương ứng. Mỗi thành phần cần được kiểm tra cộng hưởng độc lập.

## 5. Ví dụ 1: vế phải là một hàm mũ không cộng hưởng

Giải truy hồi:

\[
a_n-3a_{n-1}=2^n,\qquad n\ge1
\]

với điều kiện ban đầu \(a_0=0\).

### Bước 1: giải phần thuần nhất

Truy hồi thuần nhất:

\[
a_n-3a_{n-1}=0
\]

Thử \(a_n=r^n\), ta có:

\[
r^n-3r^{n-1}=0
\]

Phương trình đặc trưng là:

\[
r-3=0\Rightarrow r=3
\]

Vậy:

\[
a_n^{(h)}=C3^n
\]

### Bước 2: tìm nghiệm riêng

Vế phải là \(2^n\). Vì 2 không phải nghiệm đặc trưng (nghiệm đặc trưng là 3), thử:

\[
a_n^{(p)}=A2^n
\]

Thay vào:

\[
A2^n-3A2^{n-1}=2^n
\]

\[
A2^{n-1}(2-3)=2^n
\]

Suy ra:

\[
-\frac{A}{2}=1\Rightarrow A=-2
\]

Do đó \(a_n^{(p)}=-2\cdot2^n\).

### Bước 3: nghiệm tổng quát và điều kiện đầu

\[
a_n=C3^n-2\cdot2^n
\]

Thay \(a_0=0\):

\[
0=C-2\Rightarrow C=2
\]

Vậy nghiệm là:

\[
\boxed{a_n=2\cdot3^n-2\cdot2^n}
\]

Kiểm tra hai số hạng đầu: \(a_0=0\), \(a_1=2\). Truy hồi tại \(n=1\) cho \(a_1-3a_0=2=2^1\), đúng.

## 6. Ví dụ 2: cộng hưởng với nghiệm đặc trưng

Giải:

\[
a_n-2a_{n-1}=2^n,\qquad n\ge1
\]

với \(a_0=1\).

Phần thuần nhất có phương trình đặc trưng:

\[
r-2=0
\]

nên nghiệm thuần nhất là \(a_n^{(h)}=C2^n\).

Vế phải cũng chứa \(2^n\). Nếu thử \(A2^n\), biểu thức ở vế trái sẽ bằng 0 vì \(2^n\) đã là nghiệm thuần nhất. Do đó, dạng dự đoán này không thể tạo ra vế phải \(2^n\). Ta nhân thêm \(n\) và thử:

\[
a_n^{(p)}=An2^n
\]

Thay vào:

\[
An2^n-2A(n-1)2^{n-1}
=A\big(n-(n-1)\big)2^n
=A2^n
\]

Để bằng \(2^n\), chọn \(A=1\). Nghiệm tổng quát:

\[
a_n=(C+n)2^n
\]

Điều kiện \(a_0=1\) cho \(C=1\). Vậy:

\[
\boxed{a_n=(n+1)2^n}
\]

Đây là **cộng hưởng**: dạng vế phải trùng với một thành phần của nghiệm thuần nhất, nên phải nhân dạng dự đoán với \(n\). Nếu nghiệm đặc trưng có bội \(s\), ta nhân với \(n^s\).

## 7. Ví dụ 3: vế phải là đa thức và cộng hưởng tại 1

Giải:

\[
a_n-a_{n-1}=n,\qquad n\ge1
\]

với \(a_0=0\).

Phần thuần nhất:

\[
a_n-a_{n-1}=0
\]

có phương trình đặc trưng \(r-1=0\), nên:

\[
a_n^{(h)}=C
\]

Vế phải \(n\) là đa thức bậc 1. Vì \(r=1\) là nghiệm đặc trưng bội 1, ta nhân đa thức dự đoán bậc 1 với \(n\):

\[
a_n^{(p)}=n(An+B)=An^2+Bn
\]

Thay vào:

\[
a_n^{(p)}-a_{n-1}^{(p)}
=A(n^2-(n-1)^2)+B(n-(n-1))
\]

\[
=A(2n-1)+B
=2An+(B-A)
\]

So sánh với \(n\):

\[
2A=1,\qquad B-A=0
\]

Suy ra \(A=B=\frac12\). Vì vậy:

\[
a_n^{(p)}=\frac{n(n+1)}{2}
\]

Nghiệm tổng quát:

\[
a_n=C+\frac{n(n+1)}{2}
\]

Thay \(a_0=0\), ta được \(C=0\). Kết quả:

\[
\boxed{a_n=\frac{n(n+1)}{2}}
\]

Có thể kiểm tra bằng cách lấy hiệu hai số hạng liên tiếp:

\[
\frac{n(n+1)}2-\frac{(n-1)n}2=n
\]

## 8. Cộng hưởng và bội của nghiệm đặc trưng

Quy tắc nhân thêm \(n\) không chỉ áp dụng khi nghiệm đặc trưng xuất hiện một lần.

Giả sử vế phải có dạng:

\[
g(n)=P_d(n)\lambda^n
\]

và \(\lambda\) là nghiệm của đa thức đặc trưng với bội \(s\). Khi đó dạng nghiệm riêng thử là:

\[
a_n^{(p)}=n^s\lambda^nQ_d(n)
\]

trong đó \(Q_d(n)\) là đa thức chưa biết có bậc \(d\).

Ví dụ:

- Nếu \(\lambda\) không phải nghiệm đặc trưng, dùng \(\lambda^nQ_d(n)\).
- Nếu \(\lambda\) là nghiệm đơn, dùng \(n\lambda^nQ_d(n)\).
- Nếu \(\lambda\) là nghiệm bội 2, dùng \(n^2\lambda^nQ_d(n)\).
- Nếu \(\lambda\) là nghiệm bội 3, dùng \(n^3\lambda^nQ_d(n)\).

Nhân thêm \(n^s\) giúp dạng dự đoán thoát khỏi không gian nghiệm thuần nhất và có thể tạo ra số hạng cưỡng bức cần thiết.

## 9. Nguyên lý chồng chất

Toán tử sai phân tuyến tính:

\[
L[a]_n=a_n+c_1a_{n-1}+\cdots+c_ka_{n-k}
\]

có tính tuyến tính:

\[
L[u+v]=L[u]+L[v]
\]

Do đó, nếu:

\[
g(n)=g_1(n)+g_2(n)
\]

và \(p_n^{(1)}\), \(p_n^{(2)}\) lần lượt là nghiệm riêng ứng với \(g_1\), \(g_2\), thì:

\[
a_n^{(p)}=p_n^{(1)}+p_n^{(2)}
\]

là nghiệm riêng ứng với \(g\).

Ví dụ, nếu vế phải là:

\[
g(n)=3+2^n
\]

ta tìm riêng một nghiệm cho phần hằng 3 và một nghiệm cho phần \(2^n\), rồi cộng hai kết quả. Cần kiểm tra riêng xem 1 hoặc 2 có phải nghiệm đặc trưng hay không để xử lý cộng hưởng.

Nguyên lý chồng chất áp dụng cho phần nghiệm của phương trình tuyến tính. Nó không có nghĩa có thể cộng tùy ý các nghiệm của một phương trình phi tuyến.

## 10. Điều kiện ban đầu xác định các hằng số

Với truy hồi tuyến tính bậc \(k\), nghiệm tổng quát thường chứa \(k\) hằng số tùy ý, tính theo số bậc tự do của nghiệm thuần nhất. Ta dùng \(k\) điều kiện ban đầu thích hợp để xác định chúng.

Ví dụ, với:

\[
a_n-4a_{n-1}+4a_{n-2}=5
\]

phương trình đặc trưng của phần thuần nhất là:

\[
r^2-4r+4=(r-2)^2=0
\]

Nghiệm thuần nhất:

\[
a_n^{(h)}=(C_1+C_2n)2^n
\]

Vế phải là hằng số 5. Vì 1 không phải nghiệm đặc trưng, ta thử nghiệm riêng \(A\) không đổi:

\[
A-4A+4A=5\Rightarrow A=5
\]

Nghiệm tổng quát:

\[
a_n=5+(C_1+C_2n)2^n
\]

Hai điều kiện ban đầu, chẳng hạn \(a_0\) và \(a_1\), sẽ tạo thành hệ hai phương trình để tìm \(C_1,C_2\).

## 11. Quy trình giải truy hồi tuyến tính không thuần nhất

Với truy hồi hệ số hằng, có thể dùng quy trình:

1. **Chuẩn hóa truy hồi:** đưa hệ số của \(a_n\) về 1 nếu hệ số đó khác 0.
2. **Tách phần thuần nhất:** thay \(g(n)\) bằng 0.
3. **Lập phương trình đặc trưng:** thử nghiệm \(r^n\) và tìm các nghiệm cùng bội.
4. **Viết nghiệm thuần nhất:** dùng \(C r^n\), hoặc đa thức theo \(n\) nhân \(r^n\) khi nghiệm lặp.
5. **Phân tích vế phải:** nhận diện hằng số, đa thức, hàm mũ hoặc tổng các dạng.
6. **Kiểm tra cộng hưởng:** nếu cơ số mũ của vế phải là nghiệm đặc trưng, nhân dạng dự đoán với \(n^s\), trong đó \(s\) là bội của nghiệm đó.
7. **Tìm nghiệm riêng:** thay dạng dự đoán vào truy hồi và so sánh hệ số.
8. **Cộng hai phần:** nghiệm tổng quát là nghiệm thuần nhất cộng nghiệm riêng.
9. **Dùng điều kiện ban đầu:** giải các hằng số chưa biết.
10. **Thế kiểm tra:** thay nghiệm tìm được vào truy hồi và kiểm tra điều kiện ban đầu.

Nếu vế phải không thuộc các dạng quen thuộc, phương pháp dự đoán hệ số có thể không thuận tiện. Khi đó có thể cần phương pháp hàm sinh, biến đổi hoặc tổng tích lũy phù hợp với cấu trúc truy hồi.

## 12. Liên hệ với mô hình và thuật toán

### Mô hình có đầu vào ở mỗi bước

Giả sử lượng tài nguyên \(R_n\) ở kỳ \(n\) được cập nhật theo:

\[
R_n=\alpha R_{n-1}+\beta
\]

Trong đó \(\alpha\) là tỉ lệ tài nguyên còn lại hoặc tăng theo tỷ lệ, còn \(\beta\) là lượng bổ sung cố định mỗi kỳ. Khi \(\beta\ne0\), đây là truy hồi tuyến tính không thuần nhất.

Nếu \(\alpha\ne1\), nghiệm có dạng:

\[
R_n=\alpha^nR_0+\beta\frac{\alpha^n-1}{\alpha-1}
\]

Nếu \(\alpha=1\), ta có:

\[
R_n=R_0+n\beta
\]

Nghiệm cho biết tác động tích lũy của trạng thái ban đầu và lượng bổ sung qua nhiều kỳ.

### Đếm số cách khi có thêm lựa chọn mới

Một dãy đếm có thể có dạng:

\[
C_n=C_{n-1}+g(n)
\]

Trong đó \(g(n)\) là số cách mới được thêm ở bước \(n\). Đây là truy hồi tuyến tính không thuần nhất bậc một. Ta có thể khai triển:

\[
C_n=C_0+\sum_{i=1}^{n}g(i)
\]

Việc chuyển truy hồi thành tổng giúp nhìn rõ phần đóng góp tích lũy của từng bước.

### Phân biệt với truy hồi chia để trị

Không phải mọi truy hồi phân tích thuật toán đều là truy hồi tuyến tính hệ số hằng. Ví dụ:

\[
T(n)=2T(n/2)+n
\]

là truy hồi chia để trị với chỉ số bài toán con \(n/2\), không phải dạng tuyến tính theo các số hạng liền trước \(T(n-1),T(n-2),\ldots\) đang xét trong bài này.

Khi chọn phương pháp giải, cần nhận diện đúng cấu trúc truy hồi thay vì áp dụng phương trình đặc trưng cho mọi công thức có đệ quy.

## 13. Những lỗi thường gặp

- **Bỏ mất số hạng cưỡng bức:** truy hồi không thuần nhất phải giữ \(g(n)\) khi tìm nghiệm riêng.
- **Chỉ giải phương trình thuần nhất:** nghiệm thuần nhất chưa phải nghiệm đầy đủ của bài toán ban đầu.
- **Quên cộng nghiệm riêng:** nghiệm tổng quát phải gồm phần thuần nhất và phần riêng.
- **Dự đoán sai dạng nghiệm riêng:** dạng dự đoán phải phù hợp với loại hàm ở vế phải.
- **Không kiểm tra cộng hưởng:** nếu cơ số của hàm mũ là nghiệm đặc trưng, cần nhân thêm \(n^s\).
- **Nhầm bội của nghiệm đặc trưng:** nghiệm bội \(s\) yêu cầu nhân \(n^s\), không chỉ nhân một lần \(n\).
- **Dùng điều kiện ban đầu quá sớm:** nên tìm nghiệm tổng quát trước, sau đó mới giải các hằng số.
- **Thiếu điều kiện ban đầu:** truy hồi bậc \(k\) thông thường cần \(k\) giá trị ban đầu liên tiếp.
- **Nhầm tuyến tính với hệ số hằng:** truy hồi tuyến tính có thể có hệ số phụ thuộc \(n\); phương trình đặc trưng đơn giản trong bài này áp dụng cho hệ số hằng.
- **Áp dụng sai cho truy hồi chia để trị:** \(T(n)=2T(n/2)+n\) không có cùng dạng với truy hồi tuyến tính theo các chỉ số liền trước.
- **Không thế lại nghiệm:** phép kiểm tra giúp phát hiện sai dấu, sai hệ số và lỗi điều kiện ban đầu.

## 14. Tự kiểm tra

**Bài 1.** Truy hồi nào là tuyến tính không thuần nhất?

\[
a_n=2a_{n-1}+n
\]

Đây là truy hồi tuyến tính vì số hạng dãy xuất hiện ở lũy thừa một; nó không thuần nhất vì vế phải có thành phần \(n\) khác 0.

**Bài 2.** Tìm nghiệm tổng quát của:

\[
a_n-4a_{n-1}=0
\]

Phương trình đặc trưng \(r-4=0\), nên:

\[
a_n^{(h)}=C4^n
\]

**Bài 3.** Giải:

\[
a_n-3a_{n-1}=2^n,\qquad a_0=0
\]

Nghiệm thuần nhất là \(C3^n\). Thử nghiệm riêng \(A2^n\), thay vào cho \(A=-2\). Do đó \(a_n=C3^n-2\cdot2^n\). Từ \(a_0=0\), suy ra \(C=2\):

\[
a_n=2\cdot3^n-2\cdot2^n
\]

**Bài 4.** Vì sao truy hồi \(a_n-2a_{n-1}=2^n\) cần thử nghiệm riêng dạng \(An2^n\)?

Vì 2 là nghiệm của phương trình đặc trưng \(r-2=0\). Dạng \(A2^n\) đã nằm trong nghiệm thuần nhất nên không tạo được vế phải khác 0; nhân thêm \(n\) để xử lý cộng hưởng.

**Bài 5.** Giải:

\[
a_n-a_{n-1}=n,\qquad a_0=0
\]

Nghiệm thuần nhất là \(C\). Do 1 là nghiệm đặc trưng bội 1 và vế phải là đa thức bậc 1, thử nghiệm riêng \(An^2+Bn\). Thay vào:

\[
2An+B-A=n
\]

Suy ra \(A=B=1/2\), và điều kiện đầu cho \(C=0\). Vậy:

\[
a_n=\frac{n(n+1)}2
\]

**Bài 6.** Nếu vế phải là \(3+2^n\), có thể tìm nghiệm riêng bằng cách nào?

Tìm riêng cho thành phần hằng 3 và riêng cho thành phần \(2^n\), kiểm tra cộng hưởng cho từng thành phần, rồi cộng hai nghiệm riêng theo nguyên lý chồng chất.

Truy hồi tuyến tính không thuần nhất mô tả một hệ thống vừa phụ thuộc vào trạng thái trước vừa chịu tác động đã biết ở mỗi bước. Tách nghiệm thuần nhất và nghiệm riêng, dùng phương trình đặc trưng, nhận diện cộng hưởng và áp dụng điều kiện ban đầu giúp tìm công thức tường minh, kiểm tra mô hình và hiểu cách ảnh hưởng bên ngoài tích lũy theo thời gian.
