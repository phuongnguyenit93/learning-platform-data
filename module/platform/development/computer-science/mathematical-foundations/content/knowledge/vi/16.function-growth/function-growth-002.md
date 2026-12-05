# Các quy tắc logarit và phép đổi cơ số

Logarit xuất hiện khi ta cần tìm số mũ tạo ra một giá trị, giải phương trình tăng trưởng theo cấp số nhân hoặc phân tích số bước của thuật toán chia nhỏ bài toán. Các quy tắc logarit biến phép nhân thành phép cộng, phép chia thành phép trừ và lũy thừa thành phép nhân. Nhờ đó, những biểu thức tăng trưởng phức tạp có thể được rút gọn và so sánh dễ hơn.

Bài học này xây dựng logarit từ quan hệ với hàm mũ, nêu rõ điều kiện xác định trong tập số thực, trình bày các quy tắc cơ bản và công thức đổi cơ số. Các ví dụ liên hệ phép biến đổi logarit với phương trình, bất phương trình và phân tích tăng trưởng thuật toán.

## 1. Logarit là số mũ

Cho cơ số \(b\) thỏa:

\[
b>0,\qquad b\ne1
\]

Với \(x>0\), logarit cơ số \(b\) của \(x\) là số thực \(y\) sao cho:

\[
b^y=x
\]

Ta ký hiệu:

\[
\log_b x=y\quad\Longleftrightarrow\quad b^y=x
\]

Nói cách khác, \(\log_b x\) trả lời câu hỏi: “Phải nâng \(b\) lên lũy thừa nào để được \(x\)?”

Ví dụ:

\[
\log_2 8=3
\]

vì \(2^3=8\).

Tương tự:

\[
\log_{10}1000=3,\qquad \log_3 81=4
\]

### Điều kiện xác định

Trong tập số thực, biểu thức \(\log_b x\) chỉ xác định khi:

\[
b>0,\qquad b\ne1,\qquad x>0
\]

Trong đó:

- Cơ số \(b\) phải dương.
- Cơ số \(b\) không được bằng 1 vì \(1^y=1\) với mọi \(y\), nên không thể xác định duy nhất số mũ cho một giá trị bất kỳ.
- Đối số \(x\) phải dương vì lũy thừa thực của cơ số dương luôn dương.

Ví dụ, \(\log_2 0\), \(\log_2(-4)\) và \(\log_1 8\) không xác định trong tập số thực.

### Một số giá trị cơ bản

Với \(b>0\), \(b\ne1\):

\[
\log_b1=0,\qquad \log_bb=1
\]

Vì:

\[
b^0=1,\qquad b^1=b
\]

Ngoài ra, với \(x>0\):

\[
\log_b(b^x)=x
\]

và:

\[
b^{\log_bx}=x
\]

Logarit và hàm mũ cùng cơ số là hai phép toán ngược nhau.

## 2. Hai cơ số thường gặp

### Logarit thập phân

Logarit cơ số 10 thường được viết:

\[
\log x=\log_{10}x
\]

trong các ngữ cảnh quy ước logarit thập phân. Ví dụ:

\[
\log 100=2,\qquad \log 0.01=-2
\]

### Logarit tự nhiên

Logarit cơ số \(e\) được ký hiệu:

\[
\ln x=\log_e x
\]

Trong đó \(e\approx2.71828\) là hằng số Euler. Logarit tự nhiên xuất hiện nhiều trong giải tích, xác suất, mô hình tăng trưởng liên tục và các công thức toán học.

Trong khoa học máy tính, \(\log_2 n\) thường được dùng khi phân tích số lần chia đôi dữ liệu hoặc số bit cần để biểu diễn một số nguyên dương.

## 3. Quy tắc logarit của tích

Với \(x>0\), \(y>0\), và \(b>0,b\ne1\):

\[
\boxed{\log_b(xy)=\log_bx+\log_by}
\]

Logarit của tích bằng tổng các logarit.

### Giải thích từ định nghĩa

Đặt:

\[
u=\log_bx,\qquad v=\log_by
\]

Theo định nghĩa:

\[
x=b^u,\qquad y=b^v
\]

Do đó:

\[
xy=b^u b^v=b^{u+v}
\]

Suy ra:

\[
\log_b(xy)=u+v=\log_bx+\log_by
\]

### Ví dụ

\[
\log_2(8\cdot4)
=\log_2 8+\log_2 4
=3+2=5
\]

Kiểm tra trực tiếp: \(8\cdot4=32\) và \(\log_2 32=5\).

Quy tắc này chỉ áp dụng khi cả hai đối số đều dương trong tập số thực. Không thể tách \(\log_b(xy)\) thành hai logarit thực nếu một trong \(x,y\) không dương.

## 4. Quy tắc logarit của thương

Với \(x>0\), \(y>0\):

\[
\boxed{\log_b\left(\frac{x}{y}\right)
=\log_bx-\log_by}
\]

Logarit của thương bằng hiệu logarit của tử và mẫu.

### Giải thích

Đặt \(u=\log_bx\), \(v=\log_by\). Khi đó:

\[
\frac{x}{y}=\frac{b^u}{b^v}=b^{u-v}
\]

Vì vậy:

\[
\log_b\left(\frac{x}{y}\right)=u-v
\]

### Ví dụ

\[
\log_3\left(\frac{81}{9}\right)
=\log_3 81-\log_3 9
=4-2=2
\]

Kết quả phù hợp vì \(81/9=9\) và \(\log_3 9=2\).

## 5. Quy tắc logarit của lũy thừa

Với \(x>0\) và số thực \(r\):

\[
\boxed{\log_b(x^r)=r\log_bx}
\]

Số mũ của đối số được đưa xuống phía trước logarit thành hệ số.

### Ví dụ

\[
\log_2(8^3)=3\log_2 8=3\cdot3=9
\]

Vì \(8^3=2^9\), nên kết quả bằng 9.

Một hệ quả thường dùng:

\[
\log_b\sqrt{x}=\log_b(x^{1/2})
=\frac12\log_bx
\]

với \(x>0\).

Nếu số mũ là số thực, điều kiện \(x>0\) bảo đảm \(x^r\) được xác định theo nghĩa lũy thừa thực thông thường. Khi biến đổi biểu thức có căn hoặc lũy thừa, cần giữ điều kiện xác định ban đầu.

## 6. Các quy tắc tổng hợp

Với \(x,y,z>0\), \(b>0,b\ne1\), ta có:

| Quy tắc | Công thức |
|---|---|
| Tích | \(\log_b(xy)=\log_bx+\log_by\) |
| Thương | \(\log_b(x/y)=\log_bx-\log_by\) |
| Lũy thừa | \(\log_b(x^r)=r\log_bx\) |
| Một | \(\log_b1=0\) |
| Cơ số | \(\log_bb=1\) |
| Hàm mũ và logarit | \(\log_b(b^x)=x\) |
| Logarit rồi hàm mũ | \(b^{\log_bx}=x\) |

Ví dụ rút gọn:

\[
\log_b\left(\frac{x^3\sqrt{y}}{z^2}\right)
=3\log_bx+\frac12\log_by-2\log_bz
\]

Điều kiện là \(x>0,y>0,z>0\), cùng với điều kiện hợp lệ của cơ số.

## 7. Phép đổi cơ số

Đôi khi ta biết cách tính logarit theo một cơ số, nhưng cần kết quả theo cơ số khác. Công thức đổi cơ số cho phép chuyển về một cơ số thuận tiện.

Với \(b>0,b\ne1\), \(x>0\), chọn cơ số mới \(c>0,c\ne1\):

\[
\boxed{\log_bx=\frac{\log_cx}{\log_cb}}
\]

Đặc biệt, có thể chọn \(c=e\):

\[
\boxed{\log_bx=\frac{\ln x}{\ln b}}
\]

Hoặc chọn \(c=10\):

\[
\log_bx=\frac{\log x}{\log b}
\]

Mẫu số khác 0 vì \(b\ne1\), nên \(\log_cb\ne0\).

### Chứng minh công thức đổi cơ số

Đặt:

\[
y=\log_bx
\]

Theo định nghĩa:

\[
b^y=x
\]

Lấy logarit cơ số \(c\) hai vế:

\[
\log_c(b^y)=\log_cx
\]

Dùng quy tắc lũy thừa:

\[
y\log_cb=\log_cx
\]

Suy ra:

\[
y=\frac{\log_cx}{\log_cb}
\]

Do \(y=\log_bx\), ta được công thức đổi cơ số.

### Ví dụ: tính logarit cơ số 2 bằng logarit tự nhiên

Ta có:

\[
\log_2 12=\frac{\ln12}{\ln2}
\approx\frac{2.4849}{0.6931}
\approx3.585
\]

Kiểm tra hợp lý: \(2^3=8<12<16=2^4\), nên \(3<\log_2 12<4\). Kết quả xấp xỉ 3.585 nằm trong khoảng này.

### Ví dụ: đổi giữa các cơ số

\[
\log_4 64=\frac{\log_2 64}{\log_2 4}
=\frac{6}{2}=3
\]

Vì \(4^3=64\).

## 8. Một số hệ quả của đổi cơ số

### Đổi cơ số qua lại

Với \(a,b>0\), \(a,b\ne1\):

\[
\log_ab=\frac{1}{\log_ba}
\]

Đây là hệ quả của công thức đổi cơ số:

\[
\log_ab=\frac{\ln b}{\ln a},\qquad
\log_ba=\frac{\ln a}{\ln b}
\]

### Logarit của lũy thừa cơ số

Với \(b>0,b\ne1\), \(x>0\):

\[
\log_{b^m}x=\frac{1}{m}\log_bx
\]

với \(m\ne0\) và \(b^m\ne1\). Công thức này theo sau từ:

\[
\log_{b^m}x=\frac{\ln x}{\ln(b^m)}
=\frac{\ln x}{m\ln b}
\]

### Logarit liên tiếp

Với \(a,b>0\), \(a,b\ne1\), \(x>0\):

\[
\log_a(\log_bx)
\]

chỉ xác định trong tập số thực khi:

\[
\log_bx>0
\]

Không thể bỏ qua điều kiện này chỉ vì \(x>0\). Đối số của logarit ngoài cũng phải dương.

## 9. Giải phương trình logarit

Khi giải phương trình logarit, trước hết phải xác định điều kiện để mọi logarit có nghĩa. Sau đó mới biến đổi phương trình.

### Ví dụ 1: đưa về dạng mũ

Giải:

\[
\log_2(x-1)=3
\]

Điều kiện:

\[
x-1>0\Rightarrow x>1
\]

Theo định nghĩa logarit:

\[
x-1=2^3=8
\]

Suy ra \(x=9\). Giá trị này thỏa điều kiện, nên nghiệm là:

\[
\boxed{x=9}
\]

### Ví dụ 2: dùng quy tắc tích

Giải:

\[
\log_2x+\log_2(x-2)=3
\]

Điều kiện:

\[
x>0,\quad x-2>0\Rightarrow x>2
\]

Gộp logarit:

\[
\log_2(x(x-2))=3
\]

Đưa về dạng mũ:

\[
x(x-2)=8
\]

\[
x^2-2x-8=0
\]

\[
(x-4)(x+2)=0
\]

Hai nghiệm đại số là \(x=4\) và \(x=-2\), nhưng điều kiện \(x>2\) chỉ nhận \(x=4\).

## 10. Bất phương trình logarit và chiều đơn điệu

Chiều biến thiên của logarit phụ thuộc vào cơ số:

- Nếu \(b>1\), hàm \(y=\log_bx\) đồng biến trên \((0,+\infty)\).
- Nếu \(0<b<1\), hàm \(y=\log_bx\) nghịch biến trên \((0,+\infty)\).

Vì vậy, khi bỏ logarit khỏi hai vế của bất phương trình, cần giữ chiều bất đẳng thức nếu \(b>1\), và đổi chiều nếu \(0<b<1\).

### Ví dụ với cơ số lớn hơn 1

Giải:

\[
\log_2(x+1)\le3
\]

Điều kiện \(x+1>0\), tức \(x>-1\). Vì cơ số 2 lớn hơn 1:

\[
x+1\le2^3=8
\]

Suy ra \(x\le7\). Kết hợp điều kiện:

\[
\boxed{-1<x\le7}
\]

### Ví dụ với cơ số nằm giữa 0 và 1

Giải:

\[
\log_{1/2}x> -2
\]

Điều kiện: \(x>0\). Vì \(0<1/2<1\), hàm logarit nghịch biến nên đổi chiều:

\[
x<(1/2)^{-2}=4
\]

Kết hợp điều kiện:

\[
\boxed{0<x<4}
\]

Lỗi thường gặp là luôn giữ chiều bất đẳng thức mà không kiểm tra cơ số.

## 11. Logarit trong phân tích tăng trưởng

Logarit giúp mô tả số lần một đại lượng phải được nhân hoặc chia theo cùng một tỉ lệ để đạt đến một ngưỡng.

### Số lần chia đôi

Giả sử kích thước bài toán ban đầu là \(n\), và sau mỗi bước kích thước giảm một nửa. Sau \(k\) bước, kích thước còn:

\[
\frac{n}{2^k}
\]

Để giảm đến 1:

\[
\frac{n}{2^k}=1
\]

Suy ra:

\[
2^k=n\Rightarrow k=\log_2n
\]

Vì vậy các thuật toán liên tục chia đôi dữ liệu thường có số tầng hoặc số bước tỷ lệ với \(\log_2n\).

### Đổi cơ số trong độ phức tạp

Với hai cơ số cố định \(a,b>1\):

\[
\log_an=\frac{\log_bn}{\log_ba}
\]

Vì \(\log_ba\) là hằng số dương không phụ thuộc vào \(n\), nên:

\[
\log_an=\Theta(\log_bn)
\]

Do đó, trong ký hiệu tiệm cận, cơ số của logarit không làm thay đổi lớp tăng trưởng khi cơ số là hằng số lớn hơn 1. Tuy vậy, trong tính toán số bước cụ thể, cơ số vẫn có ý nghĩa.

Ví dụ, \(\log_2n\) và \(\log_{10}n\) khác nhau một hệ số hằng:

\[
\log_2n=\frac{\log_{10}n}{\log_{10}2}
\]

### Logarit tăng chậm

Khi \(n\) tăng, \(\log n\) tăng chậm hơn các hàm tuyến tính và đa thức dương. Chẳng hạn:

\[
\log_2(1024)=10
\]

trong khi \(n=1024\). Đây là lý do thuật toán \(O(\log n)\) thường xử lý được đầu vào rất lớn, nếu chi phí mỗi bước và các giả thiết khác phù hợp.

## 12. Những lỗi thường gặp

- **Bỏ qua điều kiện cơ số:** cơ số phải dương và khác 1.
- **Bỏ qua điều kiện đối số:** logarit thực chỉ nhận đối số dương.
- **Nhầm logarit của tổng:** nói chung \(\log_b(x+y)\ne\log_bx+\log_by\).
- **Nhầm quy tắc tích và thương:** tích tạo phép cộng logarit; thương tạo phép trừ.
- **Đưa số mũ sai:** \(\log_b(x^r)=r\log_bx\), không phải \((\log_bx)^r\).
- **Đổi cơ số thiếu mẫu số:** \(\log_bx=\log_cx/\log_cb\), không chỉ là \(\log_cx\).
- **Chọn cơ số đổi bằng 1:** công thức đổi cơ số yêu cầu \(c>0,c\ne1\).
- **Không kiểm tra nghiệm sau khi biến đổi:** các nghiệm đại số có thể vi phạm điều kiện xác định ban đầu.
- **Quên tính đơn điệu:** với \(0<b<1\), logarit nghịch biến và bất phương trình đổi chiều.
- **Cho rằng logarit mọi cơ số đều giống hệt:** các cơ số khác nhau tạo giá trị khác nhau, dù logarit với hai cơ số cố định lớn hơn 1 có cùng lớp tăng trưởng tiệm cận.

## 13. Tự kiểm tra

**Bài 1.** Tính \(\log_2 64\).

Vì \(2^6=64\), nên:

\[
\log_2 64=6
\]

**Bài 2.** Rút gọn \(\log_3(9x^2/y)\), với \(x,y>0\).

\[
\log_3 9+\log_3x^2-\log_3y
=2+2\log_3x-\log_3y
\]

**Bài 3.** Viết \(\log_5 12\) theo logarit tự nhiên.

\[
\log_5 12=\frac{\ln12}{\ln5}
\]

**Bài 4.** Giải \(\log_3(x+2)=2\).

Điều kiện \(x>-2\). Ta có \(x+2=3^2=9\), nên \(x=7\), thỏa điều kiện.

**Bài 5.** Giải \(\log_{1/3}x\ge2\).

Điều kiện \(x>0\). Vì \(0<1/3<1\), logarit nghịch biến nên:

\[
x\le(1/3)^2=\frac19
\]

Kết hợp điều kiện:

\[
0<x\le\frac19
\]

**Bài 6.** Vì sao \(O(\log_2n)\) và \(O(\log_{10}n)\) biểu diễn cùng lớp tăng trưởng?

Vì:

\[
\log_2n=\frac{\log_{10}n}{\log_{10}2}
\]

Hai biểu thức chỉ khác nhau một hệ số hằng dương, nên cùng thuộc lớp \(\Theta(\log n)\).

Logarit là phép toán ngược của hàm mũ và có các quy tắc biến đổi dựa trên luật lũy thừa. Khi nắm chắc điều kiện xác định, quy tắc tích, thương, lũy thừa, đổi cơ số và tính đơn điệu, ta có thể biến đổi biểu thức, giải phương trình và bất phương trình, cũng như hiểu vì sao logarit xuất hiện tự nhiên trong phân tích tăng trưởng thuật toán.
