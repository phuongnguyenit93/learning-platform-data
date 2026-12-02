# Ký hiệu O, Omega, Theta và cách diễn giải giới hạn tiệm cận

Một thuật toán tìm kiếm có thể mất 100 phép so sánh trên một danh sách, trong khi thuật toán khác mất 10 phép. Liệu thuật toán thứ hai **luôn nhanh hơn**? Không nhất thiết: danh sách dài bao nhiêu, dữ liệu nằm trong RAM hay qua mạng, các phép so sánh có đắt như nhau không, và hai con số đó là trường hợp nào? Để trả lời có hệ thống, khoa học máy tính sử dụng **phân tích chi phí thuật toán** và các ký hiệu **giới hạn tiệm cận** (*asymptotic bounds*): \(O\), \(\Omega\), \(\Theta\).

Các ký hiệu này không phải đồng hồ đo thời gian thực; chúng mô tả **mức tăng của một hàm chi phí khi kích thước đầu vào tăng**. Nếu hiểu đúng, ta có thể so sánh thuật toán độc lập tương đối với máy chạy, phát hiện điểm nghẽn và lựa chọn cấu trúc dữ liệu phù hợp. Nếu hiểu sai, ta dễ nhầm “\(O(n)\)” thành “chạy đúng \(n\) bước”, hoặc cho rằng Big-O luôn đồng nghĩa với trường hợp xấu nhất.

Bài học tập trung vào bốn năng lực: **xác định hàm chi phí**, **đọc và chứng minh các giới hạn**, **phân biệt cận trên – cận dưới – cận chặt**, và **đặt kết quả tiệm cận vào bối cảnh hệ thống máy tính thực tế**.

## 1. Ta đang đo chi phí gì?

Trước khi đặt ký hiệu \(O\), \(\Omega\) hay \(\Theta\), hãy trả lời hai câu hỏi:

1. **Kích thước đầu vào** được đo bằng đại lượng nào?
2. **Chi phí** của thuật toán được đo bằng đại lượng nào?

Với một danh sách có \(n\) phần tử, ta thường dùng \(n\) làm kích thước. Với đồ thị, cần cả số đỉnh \(|V|\) và số cạnh \(|E|\). Với một số nguyên rất lớn được mã hóa nhị phân, độ dài biểu diễn chỉ khoảng \(\log_2 n\) bit, không phải chính giá trị số \(n\).

Chi phí có thể là:

| Loại chi phí | Cách đo trong mô hình | Ví dụ |
| --- | --- | --- |
| **Thời gian** | Số bước cơ bản hoặc số thao tác được quy ước | So sánh, gán, truy cập phần tử. |
| **Bộ nhớ phụ** | Số ô nhớ bổ sung khi xử lý | Mảng tạm, stack đệ quy, bảng băm. |
| **Bộ nhớ tổng** | Bao gồm đầu vào/đầu ra nếu mô hình yêu cầu | Lưu toàn bộ danh sách và bản kết quả. |
| **I/O** | Số lần đọc/ghi khối, trang hoặc truy vấn | Sắp xếp dữ liệu trên đĩa. |
| **Mạng** | Số thông điệp, byte truyền, lượt trao đổi | Tìm kiếm qua dịch vụ từ xa. |
| **Tài nguyên khác** | Bộ nhớ GPU, năng lượng, thao tác đĩa, số truy vấn | Ứng dụng nhúng hoặc hệ thống phân tán. |

**Mô hình chi phí** là phần của lập luận. Nếu ta giả định so sánh hai số nguyên có chi phí hằng số, kết quả có thể khác khi chuyển sang so sánh hai chuỗi dài hoặc hai số có hàng triệu bit.

### 1.1. Hàm chi phí là gì?

Gọi \(T(x)\) là số bước chạy trên đầu vào cụ thể \(x\). Các đầu vào khác nhau nhưng cùng kích thước \(n\) có thể có chi phí khác nhau. Ta thường xác định một hàm theo kích thước, chẳng hạn:

\[
T_{\max}(n)=\max_{\lvert x\rvert=n}T(x),
\]

là **chi phí trường hợp xấu nhất**, với giả thiết tập đầu vào cỡ \(n\) phù hợp để lấy giá trị lớn nhất. Tương tự, có thể xét chi phí tốt nhất hoặc trung bình dưới một phân phối đã chỉ định.

Ký hiệu \(O\), \(\Omega\), \(\Theta\) được đặt lên **một hàm chi phí cụ thể**. Nếu không nói đang xét hàm nào, câu “thuật toán này là \(O(n)\)” còn thiếu ngữ cảnh.

### 1.2. Phép toán đơn vị và phạm vi phân tích

Trong mô hình RAM thông dụng, một phép truy cập chỉ số và một phép so sánh trên giá trị có kích thước cố định thường được tính là \(O(1)\). Nhưng:

- So sánh hai chuỗi độ dài \(m\) có thể tốn \(O(m)\) trong trường hợp xấu nhất.
- Cộng hai số nguyên dài hàng triệu bit không có chi phí độc lập với số bit.
- Đọc dữ liệu từ một dịch vụ qua mạng có độ trễ, giới hạn băng thông và lỗi có thể xảy ra.

Một phân tích hợp lệ cần nêu giả thiết phù hợp; không phải mọi chi tiết phần cứng đều cần đưa vào từ đầu, nhưng không được âm thầm coi thao tác đắt tiền là miễn phí.

## 2. Ký hiệu Big-O: một cận trên tiệm cận

Cho hai hàm \(f,g:\mathbb N\to\mathbb R_{\ge0}\), với \(g(n)>0\) từ một ngưỡng đủ lớn. Ta viết:

\[
\boxed{f(n)\in O(g(n))}
\]

nếu tồn tại **hằng số** \(c>0\) và \(n_0\) sao cho với **mọi** \(n\ge n_0\):

\[
0\le f(n)\le c\,g(n).
\]

Trong tài liệu nhập môn, cách viết \(f(n)=O(g(n))\) cũng rất phổ biến; hiểu nó như cách nói “\(f\) thuộc lớp các hàm bị chặn trên theo \(g\)”, **không phải dấu bằng đại số thông thường**.

Big-O có nghĩa: **từ một ngưỡng đủ lớn trở đi, \(f\) không vượt quá một bội số hằng của \(g\)**.

### 2.1. Ví dụ: \(3n+7\) thuộc \(O(n)\)

Với \(n\ge1\):

\[
3n+7\le3n+7n=10n.
\]

Chọn \(c=10\), \(n_0=1\). Do đó:

\[
3n+7\in O(n).
\]

Không cần chứng minh \(3n+7\le n\); Big-O cho phép **hệ số hằng** \(c\) và có thể bỏ qua những giá trị đầu vào nhỏ hơn ngưỡng \(n_0\).

### 2.2. Cận trên không nhất thiết là cận chặt

Với \(n\ge1\), ta có:

\[
n\le n^2\le n^3\le2^n
\]

ở những ngưỡng đủ lớn thích hợp cho từng bất đẳng thức. Vì vậy:

\[
3n+7\in O(n),\quad O(n^2),\quad O(n^3),\quad O(2^n).
\]

Cả bốn đều là **cận trên đúng**, nhưng \(O(n)\) truyền đạt thông tin **sát hơn** về tốc độ tăng. Nếu chỉ nói một thuật toán tuyến tính là “\(O(n^3)\)”, ta không nói sai về cận trên nhưng bỏ đi một phần lớn thông tin hữu ích.

**Big-O không tự có nghĩa là “trường hợp xấu nhất”.** Nếu \(f(n)\) là chi phí **kỳ vọng**, ký hiệu \(f(n)\in O(n)\) mô tả cận trên của kỳ vọng đó. Nếu \(f(n)\) là bộ nhớ phụ, nó mô tả cận trên bộ nhớ. Phải nói rõ **hàm nào** đang được chặn.

## 3. Ký hiệu Omega: một cận dưới tiệm cận

Ta viết:

\[
\boxed{f(n)\in\Omega(g(n))}
\]

nếu tồn tại các hằng \(c>0\), \(n_0\) sao cho với mọi \(n\ge n_0\):

\[
f(n)\ge c\,g(n).
\]

Nghĩa là từ một kích thước đủ lớn, \(f(n)\) **ít nhất** bằng một bội số hằng của \(g(n)\).

### 3.1. Ví dụ: \(3n+7\) thuộc \(\Omega(n)\)

Với \(n\ge1\):

\[
3n+7\ge3n.
\]

Chọn \(c=3\), \(n_0=1\). Vậy \(3n+7\in\Omega(n)\).

### 3.2. Cận dưới có thể rất yếu

Vì \(n\ge1\), ta cũng có:

\[
3n+7\in\Omega(1).
\]

Phát biểu này đúng nhưng không cho biết mức tăng tuyến tính. Tương tự, một hàm \(\Theta(n^2)\) cũng có thể thuộc \(\Omega(n)\), dù cận dưới \(n\) chưa sát.

**Phân biệt hai cách dùng từ “cận dưới”:**

- \(T_A(n)\in\Omega(g(n))\): cận dưới của **hàm chi phí thuộc thuật toán A** trong tình huống đã nêu.
- “Mọi thuật toán thuộc một mô hình giải bài toán P đều cần \(\Omega(g(n))\) thao tác”: **cận dưới của bài toán** đối với cả một lớp thuật toán.

Chứng minh cận dưới cho **một thuật toán** chưa đủ để kết luận **không có thuật toán khác nhanh hơn**.

## 4. Ký hiệu Theta: cận chặt tiệm cận

Ta viết:

\[
\boxed{f(n)\in\Theta(g(n))}
\]

nếu tồn tại \(c_1,c_2>0\), \(n_0\) sao cho với mọi \(n\ge n_0\):

\[
0\le c_1g(n)\le f(n)\le c_2g(n).
\]

Nói cách khác, \(f\) **nằm giữa hai bội số hằng** của \(g\) từ một ngưỡng đủ lớn.

Vì thế:

\[
\boxed{\Theta(g)=O(g)\cap\Omega(g)}.
\]

Ký hiệu \(\Theta\) gọi là **cận chặt** (*tight asymptotic bound*) vì nó cung cấp cả cận trên lẫn cận dưới **cùng bậc tăng trưởng**.

### 4.1. Ví dụ có chứng minh đầy đủ

Xét:

\[
f(n)=3n^2+4n+7,\qquad n\ge1.
\]

Ta có cận dưới:

\[
f(n)\ge3n^2.
\]

Vì \(n\ge1\) nên \(n\le n^2\), \(1\le n^2\). Suy ra:

\[
f(n)=3n^2+4n+7\le(3+4+7)n^2=14n^2.
\]

Vậy với \(n\ge1\):

\[
3n^2\le f(n)\le14n^2.
\]

Chọn \(c_1=3\), \(c_2=14\), \(n_0=1\) và kết luận:

\[
\boxed{3n^2+4n+7\in\Theta(n^2)}.
\]

Đây là một **chứng minh**, không chỉ là quy tắc ghi nhớ “lấy số mũ lớn nhất”.

### 4.2. Trực quan ba loại cận

~~~text
Cận trên O(g):      f(n) nằm KHÔNG CAO HƠN c*g(n)
                    với mọi n đủ lớn.

Cận dưới Omega(g):  f(n) nằm KHÔNG THẤP HƠN c*g(n)
                    với mọi n đủ lớn.

Cận chặt Theta(g):  c1*g(n) <= f(n) <= c2*g(n)
                    với mọi n đủ lớn.

Lưu ý: các hằng số c, c1, c2 và ngưỡng n0
không nhất thiết giống nhau giữa các chứng minh.
~~~

Không cần \(f(n)\) và \(g(n)\) gần nhau ở tất cả đầu vào nhỏ. Giới hạn tiệm cận quan tâm đến hành vi **khi \(n\) tăng đủ lớn**.

## 5. Cách đọc đúng ký hiệu và các phát biểu tương đương

| Phát biểu | Diễn giải đúng | Diễn giải cần tránh |
| --- | --- | --- |
| \(f\in O(g)\) | \(f\) có **cận trên tiệm cận** theo \(g\). | “\(f\) luôn nhỏ hơn \(g\)” hoặc “chạy đúng \(g\) bước”. |
| \(f\in\Omega(g)\) | \(f\) có **cận dưới tiệm cận** theo \(g\). | “\(\Omega\) có nghĩa là trường hợp tốt nhất”. |
| \(f\in\Theta(g)\) | \(f\) tăng cùng **bậc tiệm cận** với \(g\). | “Hai hàm bằng nhau về giá trị”. |
| \(f\in O(g)\) nhưng \(f\notin\Theta(g)\) | Cận trên \(g\) không chặt với \(f\). | “Kết quả Big-O sai”. |
| \(f\in\Theta(g)\) | Đồng thời \(f\in O(g)\) và \(f\in\Omega(g)\). | “\(f\) phải bằng đúng \(g\)”. |

### 5.1. Đối xứng của Theta

Nếu \(f(n)\in\Theta(g(n))\) và cả hai dương từ một ngưỡng, thì cũng có:

\[
g(n)\in\Theta(f(n)).
\]

Vì nếu \(c_1g\le f\le c_2g\), ta suy ra:

\[
\frac{1}{c_2}f\le g\le\frac{1}{c_1}f.
\]

Ngược lại, Big-O **không đối xứng**: \(n\in O(n^2)\), nhưng \(n^2\notin O(n)\).

### 5.2. Quan hệ đảo giữa cận trên và cận dưới

Với \(f,g\) dương về sau:

\[
f\in O(g)\quad\Longleftrightarrow\quad g\in\Omega(f).
\]

Chẳng hạn \(n\in O(n^2)\) tương đương nói \(n^2\in\Omega(n)\). Hai phát biểu diễn đạt cùng bất đẳng thức với vai trò hai hàm được đổi chỗ.

### 5.3. Ký hiệu ít gặp hơn: \(o\) và \(\omega\)

Ngoài ba ký hiệu chính, một số tài liệu dùng:

- \(f\in o(g)\): \(f\) **nhỏ hơn nghiêm ngặt về bậc**, tức với mọi \(c>0\), đủ lớn sẽ có \(f(n)<c\,g(n)\).
- \(f\in\omega(g)\): \(f\) **lớn hơn nghiêm ngặt về bậc**, tức với mọi \(c>0\), đủ lớn sẽ có \(f(n)>c\,g(n)\).

Với \(g(n)>0\) đủ lớn, một điều kiện **đủ và tiện dùng** là:

\[
\lim_{n\to\infty}\frac{f(n)}{g(n)}=0
\Rightarrow f\in o(g),
\]

\[
\lim_{n\to\infty}\frac{f(n)}{g(n)}=\infty
\Rightarrow f\in\omega(g).
\]

Các giới hạn tương ứng còn là đặc trưng trong những điều kiện thông thường, nhưng không phải lúc nào tỷ số cũng có giới hạn. Ví dụ, \(n\log n\in o(n^2)\), trong khi \(n^2\in\omega(n\log n)\).

Đặc biệt:

\[
o(g)\subseteq O(g),\qquad \omega(g)\subseteq\Omega(g).
\]

Đừng dùng chữ **Omega viết hoa** cho “lớn hơn hẳn” khi thực ra chỉ cần cận dưới không nghiêm ngặt; đó là vai trò của \(\omega\) chữ thường.

## 6. Các hàm tăng trưởng thường gặp

Với \(n\ge2\), những dạng hàm sau xuất hiện rất nhiều trong phân tích thuật toán:

| Bậc | Tên thường gọi | Ví dụ |
| --- | --- | --- |
| \(\Theta(1)\) | Hằng số | Truy cập mảng theo chỉ số, với giả thiết thao tác cố định. |
| \(\Theta(\log n)\) | Logarit | Số vòng thu hẹp khoảng tìm kiếm khoảng một nửa. |
| \(\Theta(\sqrt n)\) | Căn bậc hai | Thử ước số tới \(\lfloor\sqrt n\rfloor\) trong một cách kiểm tra chia hết. |
| \(\Theta(n)\) | Tuyến tính | Duyệt một lượt mảng, tính tổng. |
| \(\Theta(n\log n)\) | Tuyến tính-logarit | Merge sort trong mô hình so sánh thông dụng. |
| \(\Theta(n^2)\) | Bậc hai | Duyệt mọi cặp chỉ số trong mảng. |
| \(\Theta(n^3)\) | Bậc ba | Ba vòng lặp lồng nhau với mỗi chiều cỡ \(n\). |
| \(\Theta(2^n)\) | Hàm mũ | Liệt kê toàn bộ \(2^n\) chuỗi bit dài \(n\). |
| \(\Theta(n!)\) | Giai thừa | Liệt kê mọi hoán vị của \(n\) phần tử phân biệt. |

Đây là **các dạng hàm**, không phải lời hứa mọi thuật toán trong ví dụ chỉ có đúng chi phí đó nếu tính cả thao tác hệ thống hoặc biểu diễn số lớn.

### 6.1. Quy tắc so sánh khi \(n\) tăng

Với các hằng \(k>0\), \(\varepsilon>0\), và cơ số \(a>1\):

\[
\log^k n=o(n^\varepsilon),
\]

\[
n^k=o(a^n).
\]

Hàm logarit tăng chậm hơn mọi lũy thừa dương, còn mọi lũy thừa cố định tăng chậm hơn hàm mũ cơ số lớn hơn 1.

Một chuỗi điển hình cho \(n\) đủ lớn:

\[
1\ \prec\ \log n\ \prec\ \sqrt n\ \prec\
n\ \prec\ n\log n\ \prec\ n^2\ \prec\ 2^n\ \prec\ n!.
\]

Ký hiệu \(\prec\) ở đây dùng để **minh họa** quan hệ tăng trưởng nghiêm ngặt; không phải một ký hiệu định nghĩa riêng cần dùng trong chứng minh.

### 6.2. Cơ số logarit

Với các cơ số \(a,b>1\):

\[
\log_a n=\frac{\log_b n}{\log_b a}.
\]

Vì \(\frac{1}{\log_b a}\) là hằng số, các hàm \(\log_2 n\), \(\log_{10}n\) và \(\ln n\) đều thuộc cùng lớp \(\Theta(\log n)\).

**Ngoại lệ cần chú ý:** nếu cơ số của logarit **phụ thuộc vào \(n\)**, không thể tự động coi hệ số đổi cơ số là hằng số.

### 6.3. Hệ số và số hạng bậc thấp

Với các hệ số dương và \(n\) đủ lớn:

\[
7n^3+100n^2+3n+1000\in\Theta(n^3).
\]

Nguyên nhân là các số hạng bậc thấp trở nên bị chặn bởi bội số của số hạng bậc cao nhất. Nhưng cách “chỉ giữ số mũ lớn nhất” chỉ an toàn khi **hàm có dạng phù hợp**, ví dụ đa thức với hệ số đầu khác 0. Không được áp dụng máy móc cho biểu thức có triệt tiêu, điều kiện rẽ nhánh phức tạp hoặc nhiều biến.

## 7. Một số cách chứng minh cận tiệm cận

### 7.1. Dùng bất đẳng thức và hằng số cụ thể

Đây là phương pháp gần với **định nghĩa** nhất.

Muốn chứng minh:

\[
f(n)=5n\log_2 n+8n+6\in\Theta(n\log n),
\]

xét \(n\ge2\), khi đó \(\log_2n\ge1\), nên:

\[
5n\log_2n\le f(n).
\]

Ngoài ra, \(8n\le8n\log_2n\), và \(6\le6n\log_2n\), suy ra:

\[
f(n)\le(5+8+6)n\log_2n=19n\log_2n.
\]

Do đó:

\[
5n\log_2n\le f(n)\le19n\log_2n
\]

với \(n\ge2\). Kết luận \(f(n)\in\Theta(n\log n)\).

### 7.2. Dùng giới hạn tỷ số khi áp dụng được

Nếu \(g(n)>0\) về sau và:

\[
\lim_{n\to\infty}\frac{f(n)}{g(n)}=c,
\qquad 0<c<\infty,
\]

thì:

\[
f(n)\in\Theta(g(n)).
\]

Ví dụ:

\[
\lim_{n\to\infty}\frac{3n^2+4n+7}{n^2}
=\lim_{n\to\infty}\left(3+\frac4n+\frac7{n^2}\right)=3.
\]

Tỷ số tiến tới một hằng dương hữu hạn, nên hai hàm cùng bậc tiệm cận.

Nhưng nếu tỷ số không có giới hạn, **không được kết luận hai hàm không cùng Theta**. Ví dụ:

\[
f(n)=n(2+\sin n)
\]

dao động trong khoảng \([n,3n]\), nên \(f\in\Theta(n)\) dù tỷ số \(f(n)/n=2+\sin n\) không hội tụ.

### 7.3. Dùng phép cộng và tích với điều kiện thích hợp

Với các hàm **không âm** về sau:

- Nếu \(f\in O(g)\), \(h\in O(k)\), thì \(f+h\in O(g+k)\).
- Nếu \(f\in\Theta(g)\), \(h\in\Theta(k)\), thì \(f+h\in\Theta(g+k)\).
- Nếu \(f\in O(g)\), \(h\in O(k)\), thì \(fh\in O(gk)\).
- Nếu \(f\in\Theta(g)\), \(h\in\Theta(k)\), thì \(fh\in\Theta(gk)\).

Với các hàm không âm, tổng của hai số hạng thường bị chi phối bởi số hạng có tốc độ tăng nhanh hơn. Chẳng hạn:

\[
n^2+n\log n\in\Theta(n^2).
\]

Không áp dụng máy móc nếu các số hạng **âm và có thể triệt tiêu nhau**. Ví dụ, \(n^2-n^2+n=n\), chứ không thuộc \(\Theta(n^2)\).

## 8. Phân tích mã nguồn: vòng lặp đơn

Một cách bắt đầu là đếm số lần thực hiện thao tác cơ bản.

~~~python
def sum_values(values):
    total = 0
    for value in values:
        total += value
    return total
~~~

Giả sử `values` có \(n\) số nguyên, phép cộng mỗi phần tử là \(O(1)\) trong mô hình, và việc lặp qua một phần tử có chi phí hằng số.

- Khởi tạo `total`: \(\Theta(1)\).
- Mỗi phần tử được xử lý đúng một lần: \(n\) lần.
- Mỗi lần thực hiện một lượng công việc hằng số.
- Trả giá trị cuối: \(\Theta(1)\).

Vì vậy, hàm thời gian có dạng:

\[
T(n)=an+b,\qquad a,b>0
\]

theo một phép đếm đơn giản, nên \(T(n)\in\Theta(n)\) cho \(n\) đủ lớn. Bộ nhớ **phụ** chỉ gồm vài biến, \(S(n)\in\Theta(1)\), **không tính** không gian chứa danh sách đầu vào.

### 8.1. Vì sao viết Big-O và Theta khác nhau?

Ta có thể nói \(T(n)\in O(n)\), nhưng chứng minh thực sự còn cho cận dưới: vòng lặp **duyệt đủ \(n\) phần tử**, mỗi lần có công việc dương, nên \(T(n)\in\Omega(n)\). Vì thế \(\Theta(n)\) diễn đạt đầy đủ hơn chi phí của **đúng cách triển khai đó**.

### 8.2. Một vòng lặp chưa chắc tuyến tính

~~~python
def count_halvings(n):
    if n <= 0:
        raise ValueError("n phải dương")
    count = 0
    while n > 0:
        n //= 2
        count += 1
    return count
~~~

Với \(n\ge1\), sau \(k\) lần chia nguyên cho 2, giá trị còn lại gần \(n/2^k\). Số lần cần để về 0 là:

\[
\lfloor\log_2 n\rfloor+1.
\]

Do đó số vòng và chi phí trong mô hình thao tác số nguyên cố định là:

\[
T(n)\in\Theta(\log(n+1)).
\]

Chỉ nhìn thấy từ khóa `while` không đủ để nói \(O(n)\); phải xem **biến điều khiển thay đổi ra sao**.

### 8.3. Kích thước biểu diễn đầu vào có thể thay đổi kết luận

Nếu `n` là một số nguyên rất lớn được nhập dưới dạng nhị phân với \(b\) bit, thì \(b\approx\log_2n\). Một vòng lặp chia `n` cho 2 có khoảng \(b\) lần, nên tuyến tính theo **độ dài biểu diễn \(b\)**. Vì vậy:

> \(\Theta(\log n)\) theo **giá trị số \(n\)** không đồng nghĩa với \(\Theta(\log b)\) theo **số bit \(b\)**.

Ngoài ra, phép toán trên số nguyên rất lớn có thể không còn \(O(1)\) nếu tính từng bit. Khi phân tích nghiêm ngặt, phải xác định rõ **tham số kích thước** và **mô hình phép toán**.

## 9. Phân tích vòng lặp lồng nhau và số lượt chạy không đều

### 9.1. Hai vòng lặp độc lập, mỗi vòng dài \(n\)

~~~python
def count_all_pairs(values):
    total = 0
    for left in values:
        for right in values:
            total += 1
    return total
~~~

Với \(n\) phần tử, thân vòng trong chạy \(n\) lần cho mỗi trong \(n\) vòng ngoài, tổng cộng \(n^2\) lần. Do đó:

\[
T(n)\in\Theta(n^2).
\]

Đây là **số cặp có thứ tự**, tính cả cặp \((i,i)\). Nếu yêu cầu chỉ xét cặp chỉ số phân biệt hoặc cặp không có thứ tự, số lần chạy có thể thay đổi nhưng thường vẫn cùng bậc \(n^2\).

### 9.2. Vòng trong phụ thuộc vòng ngoài

~~~python
def count_triangular(n):
    total = 0
    for i in range(n):
        for j in range(i):
            total += 1
    return total


assert count_triangular(4) == 6
~~~

Vòng ngoài đi qua \(i=0,\ldots,n-1\); vòng trong chạy đúng \(i\) lần. Tổng số lần thực thi:

\[
0+1+\cdots+(n-1)=\frac{n(n-1)}2.
\]

Vì thế:

\[
T(n)\in\Theta(n^2)\qquad (n\to\infty).
\]

Không nhất thiết phải có **đúng \(n^2\) lần lặp** mới thuộc \(\Theta(n^2)\). Hệ số \(1/2\) không thay đổi bậc tiệm cận.

### 9.3. Hai vòng lặp nối tiếp

~~~python
def two_passes(values):
    count = 0
    for x in values:
        count += 1
    for x in values:
        count += 1
    return count
~~~

Hai lượt duyệt độc lập có tổng khoảng \(2n\) thao tác, nên chi phí \(\Theta(n)\), **không phải** \(\Theta(n^2)\). Quy tắc gần đúng:

- **Nối tiếp:** thường **cộng** chi phí.
- **Lồng nhau độc lập:** thường **nhân** số lượt.
- **Lồng nhau phụ thuộc:** cần **tính tổng** số lượt thực tế, không nhân máy móc.

### 9.4. Có lệnh `break` thì sao?

~~~python
def find_index(values, target):
    for i, value in enumerate(values):
        if value == target:
            return i
    return -1
~~~

Nếu phần tử đầu tiên bằng mục tiêu, số lượt kiểm tra là 1. Nếu mục tiêu ở cuối hoặc không xuất hiện, có thể phải kiểm tra \(n\) phần tử.

| Loại chi phí | Số lượt so sánh | Bậc tăng trưởng, với \(n\ge1\) |
| --- | --- | --- |
| Tốt nhất | 1 | \(\Theta(1)\) |
| Xấu nhất | \(n\) | \(\Theta(n)\) |
| Trung bình | Tùy phân phối vị trí và tỷ lệ không có mục tiêu | Không xác định nếu thiếu giả thiết |

Không có mâu thuẫn khi một thuật toán có **trường hợp tốt nhất \(\Theta(1)\)** và **trường hợp xấu nhất \(\Theta(n)\)**: đây là hai **hàm chi phí khác nhau**.

## 10. Trường hợp tốt nhất, xấu nhất và trung bình

Giả sử \(\mathcal I_n\) là tập các đầu vào hợp lệ có kích thước \(n\), và \(T(x)\) là chi phí xử lý đầu vào \(x\).

Nếu các giá trị cực trị tồn tại:

\[
T_{\mathrm{best}}(n)=\min_{x\in\mathcal I_n}T(x),
\]

\[
T_{\mathrm{worst}}(n)=\max_{x\in\mathcal I_n}T(x).
\]

Nếu có một phân phối xác suất \(D_n\) trên các đầu vào kích thước \(n\):

\[
T_{\mathrm{avg}}(n)
=\mathbb E_{x\sim D_n}[T(x)].
\]

**Trường hợp trung bình** chỉ có nghĩa rõ khi đã nêu **đầu vào được phân phối thế nào**. “Lấy trung bình” không mặc nhiên có nghĩa mọi đầu vào đều có khả năng xuất hiện ngang nhau.

### 10.1. Ví dụ tìm kiếm tuyến tính

Giả sử `target` chắc chắn xuất hiện đúng một lần trong danh sách và vị trí của nó **phân phối đều** trong \(n\) vị trí. Số lần so sánh là \(1,2,\ldots,n\) với xác suất bằng nhau, nên:

\[
\mathbb E[C]
=\frac{1+2+\cdots+n}{n}
=\frac{n+1}{2}
\in\Theta(n).
\]

Nếu mục tiêu không xuất hiện với xác suất đáng kể, các lượt thất bại có thể cần \(n\) phép so sánh; kết luận trung bình vẫn phải được tính lại từ **phân phối mới**.

### 10.2. Big-O không chỉ định “worst-case”

Những câu sau có thể **đồng thời đúng** cho thuật toán tìm kiếm tuyến tính:

\[
T_{\mathrm{best}}(n)\in O(1),
\]

\[
T_{\mathrm{worst}}(n)\in O(n),
\]

\[
T_{\mathrm{avg}}(n)\in\Theta(n)
\]

trong mô hình trung bình vừa nêu.

Chữ **\(O\)** chỉ nói đó là **cận trên** của hàm được viết cạnh nó. Chữ “xấu nhất” hay “tốt nhất” đến từ cách **định nghĩa hàm chi phí**, không phải từ ký hiệu.

### 10.3. Ví dụ quicksort

Quicksort phân hoạch dữ liệu quanh một pivot rồi sắp xếp hai phần con.

- Nếu pivot khiến các phần **rất lệch**, một cách triển khai có thể gặp \(T(n)\in\Theta(n^2)\) ở trường hợp xấu nhất.
- Với việc chọn pivot ngẫu nhiên theo cách phù hợp và các giả thiết chuẩn, thời gian **kỳ vọng** thường là \(\Theta(n\log n)\) theo số phép so sánh.

Vì vậy, không thể diễn giải câu “quicksort là \(O(n\log n)\)” mà không nói rõ đang xét **bảo đảm nào**. Nếu ám chỉ trường hợp xấu nhất của quicksort phổ biến mà không có cơ chế kiểm soát phân hoạch, phát biểu đó có thể sai.

## 11. Truy hồi và giới hạn tiệm cận

Với thuật toán đệ quy, chi phí có thể được mô tả bằng một **hệ thức truy hồi**.

### 11.1. Tìm kiếm nhị phân

Mỗi vòng hoặc lời gọi thu hẹp miền tìm kiếm khoảng một nửa, với chi phí so sánh hằng số:

\[
T(n)=T(\lfloor n/2\rfloor)+\Theta(1)
\]

ở những đầu vào khiến thuật toán tiếp tục đệ quy. Với \(T(1)=\Theta(1)\), thời gian **trường hợp xấu nhất** là:

\[
T_{\mathrm{worst}}(n)\in\Theta(\log n),\qquad n\ge2.
\]

Nếu gặp mục tiêu ngay phần tử giữa ở bước đầu, thời gian tốt nhất là \(\Theta(1)\). Truy hồi “đi tiếp một nhánh” không nhất thiết mô tả mọi đầu vào, nên phải gắn với **trường hợp được phân tích**.

### 11.2. Merge sort

Với \(n\ge2\), hai nửa được sắp xếp và trộn bằng thao tác tuyến tính:

\[
T(n)
=T(\lfloor n/2\rfloor)
+T(\lceil n/2\rceil)
+\Theta(n).
\]

Với \(n\) là lũy thừa của 2 để minh họa:

\[
T(n)=2T(n/2)+\Theta(n).
\]

Ở mỗi độ sâu của cây truy hồi, tổng số phần tử tham gia trộn khoảng \(n\). Có \(\Theta(\log n)\) cấp, nên:

\[
T(n)\in\Theta(n\log n).
\]

Đây là **cận chặt** trong mô hình so sánh/trộn đã nêu, không phải phát biểu về thời gian mili-giây trên mọi máy.

### 11.3. Chỉ nhìn độ sâu đệ quy là chưa đủ

| Truy hồi mẫu | Bậc chi phí | Nguyên nhân trực giác |
| --- | --- | --- |
| \(T(n)=T(n/2)+\Theta(1)\) | \(\Theta(\log n)\) | Một nhánh, công việc hằng số mỗi cấp. |
| \(T(n)=2T(n/2)+\Theta(1)\) | \(\Theta(n)\) | Tổng số nút/lá tăng theo \(n\). |
| \(T(n)=2T(n/2)+\Theta(n)\) | \(\Theta(n\log n)\) | Mỗi cấp có công việc cộng lại khoảng \(n\). |
| \(T(n)=3T(n/2)+\Theta(n)\) | \(\Theta(n^{\log_2 3})\) | Phần công việc ở các cấp sâu/lá chi phối. |
| \(T(n)=T(n-1)+\Theta(n)\) | \(\Theta(n^2)\) | Cộng chi phí \(n+(n-1)+\cdots+1\). |

Các hệ thức là mô hình của những thuật toán **có đúng cấu trúc gọi và chi phí ngoài lời gọi** tương ứng. Không được suy ra chi phí chỉ từ việc thấy “hai lần gọi đệ quy” nếu chúng có thể cùng trỏ đến **một bài toán con được lưu cache**.

### 11.4. Định lý Master dùng khi nào?

Một dạng phổ biến:

\[
T(n)=aT(n/b)+f(n),
\]

với \(a\ge1\), \(b>1\) là hằng số, giúp phân loại theo so sánh giữa \(f(n)\) và \(n^{\log_b a}\).

Ví dụ với \(a=b=2\), \(f(n)=\Theta(n)\), ta được \(T(n)=\Theta(n\log n)\). Nhưng những truy hồi như:

\[
T(n)=T(n/3)+T(2n/3)+\Theta(n)
\]

không có dạng chuẩn với **các bài toán con cùng kích thước \(n/b\)**, nên không thể áp dụng nguyên xi phiên bản Master cơ bản. Ta có thể dùng cây truy hồi, thế và quy nạp hoặc công cụ phù hợp khác.

## 12. Cận dưới của một bài toán khác cận dưới của một thuật toán

Một thuật toán sắp xếp chậm \(\Theta(n^2)\) **không** chứng minh bài toán sắp xếp bắt buộc tốn \(\Omega(n^2)\). Có các thuật toán sắp xếp khác có cận thời gian tốt hơn.

Để phát biểu **bài toán sắp xếp cần bao nhiêu phép so sánh**, cần xác định **mô hình thuật toán**. Một kết quả cơ bản:

> Mọi thuật toán sắp xếp **dựa chỉ vào so sánh** phải dùng \(\Omega(n\log n)\) phép so sánh ở **trường hợp xấu nhất** để phân biệt mọi hoán vị của \(n\) khóa phân biệt.

### 12.1. Ý tưởng chứng minh bằng cây quyết định

Giả sử có \(n\) khóa phân biệt. Có:

\[
n!
\]

thứ tự đầu vào khác nhau tương ứng với các hoán vị.

Mỗi phép so sánh giữa hai khóa (khác nhau) tạo một trong hai kết quả thứ tự. Có thể mô hình hóa thuật toán bằng một **cây quyết định nhị phân**. Để phân biệt đủ \(n!\) khả năng, cây phải có ít nhất \(n!\) lá tương ứng với các thứ tự có thể xảy ra.

Một cây nhị phân có chiều cao \(h\) có tối đa \(2^h\) lá, nên:

\[
2^h\ge n!
\quad\Longrightarrow\quad
h\ge\log_2(n!).
\]

Với \(n\) đủ lớn, có thể lấy ít nhất \(n/2\) thừa số trong \(n!\) đều lớn hơn hoặc bằng \(n/2\), từ đó:

\[
n!\ge(n/2)^{n/2}.
\]

Suy ra:

\[
\log_2(n!)\ge\frac n2\log_2(n/2)
\in\Omega(n\log n).
\]

Vậy chiều cao cây quyết định — tức số phép so sánh trường hợp xấu nhất — có cận dưới \(\Omega(n\log n)\).

### 12.2. Vì sao merge sort có thể gọi là tiệm cận tối ưu trong mô hình này?

Merge sort có **cận trên** \(O(n\log n)\) phép so sánh ở trường hợp xấu nhất. Kết quả vừa chứng minh cho thấy mọi thuật toán sắp xếp **chỉ dựa trên so sánh** đều có cận dưới \(\Omega(n\log n)\) cho trường hợp xấu nhất. Hai kết luận kết hợp lại:

> Merge sort đạt **bậc tiệm cận tối ưu về số phép so sánh ở trường hợp xấu nhất** trong lớp thuật toán so sánh.

Không được từ đó suy ra merge sort có **ít phép so sánh nhất ở mọi kích thước**, hoặc **nhanh nhất theo mili-giây** trên mọi máy.

### 12.3. Vì sao vẫn có counting sort và radix sort?

Các thuật toán như **counting sort** hoặc **radix sort** tận dụng **cấu trúc của khóa**, ví dụ số nguyên trong miền hữu hạn hoặc các chữ số của khóa. Chúng **không chỉ dựa vào so sánh hai phần tử**, nên không bị cận dưới của mô hình sắp xếp bằng so sánh áp đặt nguyên xi.

Ví dụ counting sort có thể chạy trong \(O(n+k)\) thời gian với \(k\) là kích thước miền khóa, cùng những yêu cầu bộ nhớ tương ứng. Nếu \(k\) rất lớn so với \(n\), đây chưa chắc là phương án tốt.

**Cận dưới luôn đi kèm mô hình và điều kiện.** Khi thay đổi mô hình tính toán hoặc các giả định về dữ liệu, giới hạn có thể thay đổi.

## 13. Phân tích không gian: không chỉ nhìn thời gian

Ký hiệu \(O\), \(\Omega\), \(\Theta\) có thể mô tả **bất kỳ hàm tài nguyên nào**, không chỉ thời gian.

### 13.1. Sắp xếp bằng thuật toán lặp và bằng trộn

| Thuật toán | Thời gian trong mô hình tiêu chuẩn | Bộ nhớ phụ điển hình |
| --- | --- | --- |
| Duyệt tuyến tính để tìm giá trị lớn nhất | \(\Theta(n)\) | \(\Theta(1)\) |
| Binary search dạng lặp trên mảng đã sắp | \(O(\log n)\), xấu nhất \(\Theta(\log n)\) | \(\Theta(1)\) |
| Merge sort trên mảng dùng mảng tạm | \(\Theta(n\log n)\) | \(O(n)\), thường \(\Theta(n)\) ở cách triển khai chuẩn |
| DFS trên đồ thị với cấu trúc visited/stack | \(O(|V|+|E|)\) | Có thể \(O(|V|)\) phụ thuộc biểu diễn và cách triển khai |
| Liệt kê toàn bộ \(2^n\) chuỗi bit dài \(n\) | Ít nhất phụ thuộc mạnh vào lượng đầu ra | Nếu lưu toàn bộ đầu ra, cần không gian lớn tương ứng |

Nếu hàm trả một **danh sách mới**, phải xác định kết quả đầu ra có được tính vào **bộ nhớ phụ** hay không. Có tài liệu tách “bộ nhớ phụ” khỏi “bộ nhớ lưu kết quả”; khi so sánh các thuật toán cần cùng quy ước.

### 13.2. Bộ nhớ đệ quy

Một hàm đệ quy với độ sâu \(d\) thường cần ngăn xếp có kích thước tăng theo \(d\) nếu mỗi khung lời gọi dùng bộ nhớ hằng số.

- Tìm nhị phân đệ quy: độ sâu \(O(\log n)\).
- Đếm từ \(n\) về 0 bằng lời gọi đệ quy: độ sâu \(O(n)\).
- Merge sort: độ sâu \(O(\log n)\), nhưng **mảng tạm để trộn** có thể chiếm \(O(n)\), nên tổng bộ nhớ phụ không thể kết luận chỉ từ stack.

Một hàm có thời gian tốt nhưng đệ quy quá sâu vẫn có thể **vượt giới hạn stack**. Phân tích không gian phải xét cả các cấu trúc lưu trữ và giới hạn runtime.

### 13.3. Đánh đổi thời gian – bộ nhớ

Ví dụ, để kiểm tra nhiều lần một mã bài học có nằm trong danh sách hay không:

- Duyệt tuyến tính: ít bộ nhớ phụ, mỗi truy vấn có thể \(O(n)\).
- Xây bảng băm: tốn \(O(n)\) bộ nhớ để lưu chỉ mục, đổi lại tra cứu thường **kỳ vọng** \(O(1)\) trong những giả thiết thích hợp.
- Sắp xếp trước: có chi phí tiền xử lý và sử dụng binary search \(O(\log n)\) mỗi truy vấn.

Không có phương án tối ưu tuyệt đối nếu chưa biết **số truy vấn, khả năng cập nhật, bộ nhớ sẵn có và yêu cầu độ trễ**.

## 14. Phân tích khấu hao: đừng nhầm với trung bình

**Phân tích khấu hao** (*amortized analysis*) nghiên cứu tổng chi phí của **một chuỗi thao tác**, ngay cả khi một số thao tác riêng lẻ rất đắt.

Ví dụ một **mảng động** có dung lượng tăng gấp đôi khi đầy:

- Thêm phần tử khi còn chỗ: công việc hằng số.
- Khi đầy: cấp phát mảng mới lớn hơn và sao chép toàn bộ phần tử cũ; một lần thêm có thể tốn \(\Theta(n)\) với \(n\) phần tử đang có.

Nhưng nếu dung lượng tăng theo hệ số cố định lớn hơn 1, tổng số phần tử phải sao chép qua \(N\) lần thêm, bắt đầu từ một mảng nhỏ, bị chặn bởi một chuỗi hình học.

Với dung lượng \(1,2,4,8,\ldots\), tổng số phần tử được sao chép trước khi chứa được \(N\) phần tử nhỏ hơn khoảng:

\[
1+2+4+\cdots+2^{\lfloor\log_2N\rfloor}
<2N
\]

theo một cận đủ dùng. Cộng \(N\) thao tác chèn cơ bản, tổng công việc qua \(N\) lần thêm là \(O(N)\). Do vậy, chi phí **khấu hao mỗi lần thêm** là \(O(1)\).

### 14.1. Ba phát biểu không giống nhau

| Phát biểu | Ý nghĩa |
| --- | --- |
| Một lần `append` có **trường hợp xấu nhất \(O(n)\)** | Đúng khi cần sao chép \(n\) phần tử lúc mở rộng. |
| Chi phí khấu hao `append` là **\(O(1)\)** | Tổng chi phí của một chuỗi \(N\) lần thêm là \(O(N)\) trong chiến lược mở rộng đã nêu. |
| Chi phí kỳ vọng là **\(O(1)\)** | Cần **mô hình xác suất**; không đồng nghĩa với lập luận khấu hao. |

Phân tích khấu hao không đòi phải giả định đầu vào ngẫu nhiên. Nó có thể cho cận tổng chi phí **trên mọi chuỗi thao tác hợp lệ** theo các giả thiết của cấu trúc dữ liệu.

### 14.2. Ý nghĩa với hệ thống thực

Một thao tác có chi phí khấu hao \(O(1)\) vẫn có thể xuất hiện **đỉnh độ trễ lớn** khi cấp phát lại bộ nhớ. Nếu ứng dụng cần phản hồi trong hạn rất chặt, cận khấu hao không thay thế **cận trường hợp xấu nhất của từng thao tác**.

## 15. Khi đầu vào có nhiều biến kích thước

Không phải bài toán nào cũng chỉ có một \(n\). Với đồ thị:

\[
T(|V|,|E|)\in O(|V|+|E|)
\]

là một phát biểu thông dụng cho BFS hoặc DFS trên danh sách kề trong mô hình thao tác phù hợp.

Không nên tự ý viết thành \(O(n)\) nếu chưa định nghĩa \(n\) là **tổng số đỉnh và cạnh** hay một đại lượng khác.

### 15.1. Hai danh sách khác độ dài

Nếu cần duyệt một lần hai danh sách dài \(n\) và \(m\):

\[
T(n,m)\in\Theta(n+m).
\]

Nếu với mỗi phần tử của danh sách thứ nhất ta đối chiếu mọi phần tử thứ hai:

\[
T(n,m)\in\Theta(nm)
\]

trong mô hình vòng lặp đầy đủ và thao tác so sánh hằng số.

Không thể tự động thay \(n+m\) bằng \(2n\) hoặc \(nm\) bằng \(n^2\) trừ khi có giả thiết quan hệ giữa \(n\) và \(m\).

### 15.2. Cận theo số đỉnh và cạnh

Trong một đồ thị đơn vô hướng với \(|V|=v\), số cạnh có cận \(0\le |E|\le v(v-1)/2\). Do đó \(O(v+|E|)\) cho thời gian duyệt đồ thị có thể là \(O(v)\) với đồ thị rất thưa và tới \(O(v^2)\) ở đồ thị dày.

Nhưng nếu biểu diễn bằng **ma trận kề**, thao tác tìm các đỉnh kề có thể phải quét \(v\) ô cho mỗi đỉnh, khiến thời gian thực thi của một phép duyệt thông dụng trở thành \(O(v^2)\) ngay cả khi số cạnh ít. **Cấu trúc dữ liệu** là một phần thiết yếu của mô hình chi phí.

## 16. Tiệm cận và hiệu năng thực tế không phải một

Giả sử hai cách xử lý có thời gian gần đúng:

\[
T_A(n)=1000n,\qquad T_B(n)=n^2.
\]

Thuật toán A có bậc \(\Theta(n)\), B có bậc \(\Theta(n^2)\). Với \(n=10\):

\[
T_A(10)=10\,000,\qquad T_B(10)=100,
\]

nên B có thể ít bước hơn trong mô hình giả định. Với \(n=10\,000\):

\[
T_A(10\,000)=10^7,\qquad T_B(10\,000)=10^8,
\]

A có thể ít bước hơn.

Điều này minh họa vì sao **bậc tiệm cận nhỏ hơn không bảo đảm nhanh hơn ở mọi kích thước**. Hệ số hằng, điểm giao nhau và phạm vi kích thước thực tế vẫn quan trọng.

### 16.1. Hệ số hằng không “vô nghĩa”

Trong phân tích bậc tăng, \(1000n\) và \(n\) đều thuộc \(\Theta(n)\). Nhưng khi triển khai, chênh lệch hệ số 1000 có thể quyết định độ trễ của sản phẩm. Ký hiệu tiệm cận **cố ý bỏ qua** hằng số để tập trung vào tốc độ tăng; nó không khẳng định hằng số không quan trọng về hiệu năng.

### 16.2. Cache, cấp phát và đặc tính dữ liệu

Hai thuật toán cùng \(\Theta(n)\) có thể có hiệu năng khác nhau do:

- **Tính cục bộ bộ nhớ (locality):** truy cập tuần tự thường tận dụng cache tốt hơn truy cập ngẫu nhiên.
- **Cấp phát và sao chép:** tạo nhiều mảng tạm tốn thời gian và RAM.
- **Dự đoán nhánh và vector hóa:** cấu trúc điều khiển ảnh hưởng khả năng tối ưu của CPU.
- **Ngôn ngữ và runtime:** chi phí interpreter, garbage collector, trình biên dịch và thư viện.
- **Phân phối dữ liệu:** đầu vào đã sắp, trùng lặp, rất thưa hoặc rất dày.

Chọn thuật toán nên kết hợp **chứng minh giới hạn** và **đo trên dữ liệu đại diện**, không dựa duy nhất vào một bảng Big-O.

### 16.3. Khi dữ liệu nằm trên mạng hoặc trong cơ sở dữ liệu

Giả sử ta muốn tìm mã bài học trong cơ sở dữ liệu. Một đoạn mã gọi API một lần có thể trông như “\(O(1)\) theo số câu lệnh Python”, nhưng truy vấn bên dưới có thể cần:

- Quét nhiều trang dữ liệu.
- Truy cập một chỉ mục B-tree/B+tree.
- Chờ tài nguyên khóa hoặc giao dịch.
- Truyền kết quả qua mạng.

Chi phí đầu cuối có thể phụ thuộc vào số bản ghi, số trang, loại chỉ mục, độ chọn lọc, độ trễ mạng và số lượt trao đổi. Vì vậy, muốn phân tích hệ thống cần chọn **đại lượng đo thích hợp**: số thao tác I/O, số byte qua mạng, độ trễ truy vấn hoặc tổng công việc CPU.

### 16.4. Độ phức tạp thuật toán và giới hạn tài nguyên

Một chương trình có thời gian \(O(n\log n)\) và bộ nhớ phụ \(O(n)\) vẫn có thể không chạy được khi \(n\) quá lớn so với RAM. Ngược lại, một chương trình dùng ít bộ nhớ hơn đôi khi phải đánh đổi bằng nhiều lần đọc dữ liệu.

Big-O nói về **mức tăng lý thuyết**; quyết định triển khai còn cần xem **giới hạn tài nguyên và yêu cầu nghiệp vụ**.

## 17. Các lỗi diễn giải thường gặp

| Phát biểu dễ sai | Vấn đề | Cách diễn giải chính xác |
| --- | --- | --- |
| “Big-O là tốc độ chạy trong trường hợp xấu nhất.” | \(O\) là **cận trên** của bất kỳ hàm chi phí nào được chỉ định. | Ghi rõ `T_worst(n) ∈ O(n)` nếu đang nói worst-case. |
| “Omega là best-case.” | \(\Omega\) là **cận dưới**, không chọn loại đầu vào. | `T_worst(n) ∈ Ω(n)` cũng hoàn toàn có thể đúng. |
| “Theta nghĩa là chạy đúng \(n^2\) bước.” | \(\Theta\) bỏ qua hằng số và phần bậc thấp. | \(\Theta(n^2)\) nghĩa là bị kẹp giữa hai bội số của \(n^2\) về sau. |
| “Thuật toán \(O(n)\) không thể là \(O(n^2)\).” | Cận trên có thể không chặt. | Thuật toán tuyến tính cũng thuộc \(O(n^2)\). |
| “Hai vòng lặp nên luôn là \(O(n^2)\).” | Có thể nối tiếp hoặc số lượt phụ thuộc nhau. | Đếm số lượt thực tế. |
| “Có một `for` nên chắc chắn \(O(n)\).” | Thao tác bên trong có thể tốn \(O(n)\). | Phân tích toàn bộ thân vòng. |
| “Lấy số mũ lớn nhất cho mọi biểu thức.” | Không đúng nếu có triệt tiêu hoặc nhiều tham số. | Dùng bất đẳng thức và miền giá trị cụ thể. |
| “\(O(\log n)\) nghĩa là log luôn nhỏ về thời gian thật.” | Chi phí thao tác và I/O có thể lớn. | Phân biệt số bước và thời gian thực. |
| “Hash lookup luôn \(O(1)\).” | Có thể va chạm, mở rộng bảng, chi phí băm khóa. | Nêu giả thiết kỳ vọng/khấu hao và trường hợp xấu. |
| “Quicksort luôn \(O(n\log n)\).” | Trường hợp xấu của cách phân hoạch phổ biến có thể \(\Theta(n^2)\). | Nói rõ worst-case hoặc expected-case. |
| “Có cận dưới của thuật toán A nên bài toán tối ưu đến đó.” | Thuật toán B có thể tốt hơn. | Chứng minh cận dưới cho **mọi thuật toán trong mô hình**. |
| “Bộ nhớ là \(O(1)\) vì chỉ có vài biến.” | Hàm có thể tạo mảng tạm hoặc stack sâu. | Tính cả cấp phát, đệ quy và quy ước đầu ra. |
| “Tốc độ tăng nhỏ hơn nên luôn nhanh hơn.” | Hằng số và kích thước nhỏ có thể đảo kết quả. | Đo trên dữ liệu thật, cân nhắc điểm giao nhau. |

### 17.1. Cẩn thận khi dùng “nhanh hơn” từ kết quả Big-O

Giả sử:

\[
T_A(n)\in O(n),\qquad T_B(n)\in O(n^2).
\]

Chỉ từ hai **cận trên** này, ta **chưa chắc** suy ra thuật toán A tăng chậm hơn thuật toán B: \(T_B(n)\) cũng có thể thực chất thuộc \(\Theta(1)\) hoặc \(\Theta(n)\) mà vẫn thỏa \(O(n^2)\).

Để khẳng định về bậc tăng trưởng, nên dùng **cận chặt**, ví dụ:

\[
T_A(n)\in\Theta(n),\qquad T_B(n)\in\Theta(n^2).
\]

Khi đó \(T_A\) tăng chậm hơn \(T_B\) về tiệm cận, dù không nhất thiết nhanh hơn trên mọi kích thước nhỏ.

### 17.2. “Cận trên” không có nghĩa “không bao giờ vượt”

Định nghĩa Big-O cho phép chọn \(n_0\). Với những kích thước \(n<n_0\), bất đẳng thức đã dùng trong chứng minh **không bắt buộc đúng**. Và ngay cả khi \(n\ge n_0\), cận là \(c\,g(n)\), **không nhất thiết là \(g(n)\) nguyên dạng**.

### 17.3. Các lớp hàm không phải một thứ tự hoàn toàn

Một vài hàm có tốc độ tăng khác nhau theo các dãy con của \(n\), khiến không thể so sánh đơn giản bằng quan hệ \(\Theta\).

Ví dụ, đặt:

\[
f(n)=
\begin{cases}
n,&n\text{ chẵn},\\
n^2,&n\text{ lẻ}.
\end{cases}
\]

Ta có \(f\in O(n^2)\) và \(f\in\Omega(n)\), nhưng không có:

\[
f\in\Theta(n)\quad\text{hoặc}\quad f\in\Theta(n^2).
\]

Trên các \(n\) lẻ, \(f(n)/n=n\) tăng không giới hạn; trên các \(n\) chẵn, \(f(n)/n^2=1/n\) tiến về 0. Điều này cho thấy **cận trên và cận dưới không nhất thiết gặp nhau ở cùng một bậc**.

## 18. Quy trình phân tích một thuật toán từ đầu

Khi nhận một đoạn chương trình, có thể áp dụng quy trình sau.

**Bước 1 — Chọn tham số kích thước.** Đó là \(n\) phần tử, \(|V|+|E|\), số bit, số ký tự hay số truy vấn? Có cần hơn một biến không?

**Bước 2 — Chọn loại chi phí.** Thời gian CPU, số phép so sánh, bộ nhớ phụ, I/O hay độ trễ đầu cuối?

**Bước 3 — Nêu loại đầu vào.** Xấu nhất, tốt nhất, trung bình theo phân phối nào, hay kỳ vọng qua các lựa chọn ngẫu nhiên?

**Bước 4 — Chọn các thao tác cơ bản.** Phép truy cập, so sánh, thao tác cấu trúc dữ liệu có thực sự \(O(1)\) trong mô hình không?

**Bước 5 — Đếm công việc.** Xét các đoạn chạy nối tiếp, vòng lặp lồng nhau, nhánh điều kiện, thao tác tiền xử lý và lời gọi hàm.

**Bước 6 — Nếu đệ quy, lập truy hồi.** Ghi số bài toán con, kích thước từng bài toán con, chi phí chia/kết hợp và cơ sở.

**Bước 7 — Chứng minh cận.** Tìm một \(g(n)\) hợp lý, rồi dùng bất đẳng thức, phép cộng/tích, giới hạn hoặc cây truy hồi. Nếu cần \(\Theta\), phải có **cả cận trên lẫn cận dưới**.

**Bước 8 — Phân tích bộ nhớ.** Tính mảng tạm, cấu trúc dữ liệu, stack, bộ đệm và quy ước về đầu vào/đầu ra.

**Bước 9 — Kiểm tra các trường hợp biên.** \(n=0,1\), dữ liệu trùng, chưa sắp xếp, đồ thị dày/thưa, nguồn dữ liệu ngoài RAM và kiểu số lớn.

**Bước 10 — Diễn giải kết quả.** Nói rõ cận nào, của đại lượng nào, áp dụng trong mô hình nào và không kết luận quá phạm vi chứng minh.

### 18.1. Mẫu báo cáo ngắn gọn

~~~text
Tên thuật toán:
  ...

Đầu vào và kích thước:
  ...

Đại lượng đo:
  Số phép so sánh / thời gian / bộ nhớ phụ / I/O.

Giả thiết:
  Ví dụ: mảng đã sắp, truy cập theo chỉ số O(1).

Loại tình huống:
  Worst-case / best-case / expected / amortized.

Mô hình công việc:
  Vòng lặp / phép đếm / truy hồi.

Chứng minh cận trên:
  Chọn c, n0 hoặc lập luận đếm công việc.

Chứng minh cận dưới:
  Nếu cần Theta, chỉ ra số thao tác không thể ít hơn.

Kết luận:
  T(n) thuộc O(...), Omega(...) hay Theta(...).
  Bộ nhớ phụ S(n) thuộc ...

Giới hạn áp dụng:
  Những giả thiết nào có thể sai trong triển khai thật?
~~~

## 19. Bài tập có hướng dẫn giải

### Bài 1 — Nhận diện cận trên, cận dưới và cận chặt

**Đề:** Với \(f(n)=7n^2+2n+9\), hãy chứng minh \(f\in\Theta(n^2)\).

**Gợi ý giải:** Với \(n\ge1\), \(f(n)\ge7n^2\). Đồng thời \(2n\le2n^2\) và \(9\le9n^2\), nên \(f(n)\le18n^2\). Chọn \(c_1=7,c_2=18,n_0=1\). Kết luận \(\Theta(n^2)\).

### Bài 2 — Big-O có thể không chặt

**Đề:** \(f(n)=n\). Các phát biểu \(f\in O(n)\), \(f\in O(n^2)\), \(f\in\Omega(n)\), \(f\in\Theta(n^2)\) đúng hay sai?

**Gợi ý giải:** ba phát biểu đầu **đúng** (với \(n\ge1\)); \(\Theta(n^2)\) **sai** vì \(f(n)/n^2=1/n\to0\), nên không tồn tại cận dưới \(c\,n^2\) với \(c>0\) cho mọi \(n\) đủ lớn.

### Bài 3 — Hai vòng nối tiếp và lồng nhau

**Đề:** Một hàm duyệt mảng dài \(n\) hai lần nối tiếp; hàm khác duyệt \(n\) phần tử và trong mỗi lượt lại duyệt \(n\) phần tử. Bậc thời gian là gì nếu thân vòng tốn hằng số?

**Gợi ý giải:** hàm đầu chạy khoảng \(2n\) bước, \(\Theta(n)\); hàm thứ hai chạy \(n^2\) bước, \(\Theta(n^2)\). “Có hai vòng `for`” không đủ xác định độ phức tạp.

### Bài 4 — Vòng lặp tam giác

**Đề:** Tính số lần chạy thân:

~~~python
for i in range(n):
    for j in range(i + 1):
        work()
~~~

**Gợi ý giải:** tổng là \(1+2+\cdots+n=n(n+1)/2\), nên \(\Theta(n^2)\) nếu `work()` có chi phí \(\Theta(1)\).

### Bài 5 — Vòng lặp nhân đôi

**Đề:** Với \(n\ge1\), xét:

~~~python
i = 1
while i < n:
    i *= 2
~~~

**Gợi ý giải:** sau \(k\) vòng, \(i=2^k\). Số vòng nhỏ nhất để \(2^k\ge n\) là \(\lceil\log_2n\rceil\). Với \(n\ge2\), thời gian là \(\Theta(\log n)\); với \(n=1\) không có vòng nào. Nếu muốn một biểu thức thuận tiện cả ở miền nhỏ, dùng \(O(\log(n+1))\) hoặc mô tả thêm chi phí cố định của kiểm tra ban đầu.

### Bài 6 — Best-case và worst-case

**Đề:** Tìm tuần tự phần tử trong mảng \(n\) phần tử, dừng khi thấy mục tiêu. Hãy nêu bậc thời gian tốt nhất và xấu nhất.

**Gợi ý giải:** trường hợp tốt nhất, mục tiêu ở vị trí đầu: \(\Theta(1)\). Trường hợp xấu nhất, mục tiêu ở cuối hoặc không xuất hiện: \(\Theta(n)\). Không cần kết luận trung bình nếu chưa chỉ định phân phối.

### Bài 7 — Giải truy hồi

**Đề:** Cho:

\[
T(n)=2T(n/2)+\Theta(n),\quad T(1)=\Theta(1),
\]

với \(n\) là lũy thừa của 2. Chứng minh bậc tăng.

**Gợi ý giải:** mỗi cấp có tổng công việc \(\Theta(n)\), độ sâu cây \(\Theta(\log n)\), nên tổng \(\Theta(n\log n)\). Đây là mô hình cơ bản của merge sort.

### Bài 8 — Hai tham số độc lập

**Đề:** Cho hai danh sách có \(n\) và \(m\) phần tử. Thuật toán kiểm tra tất cả cặp gồm một phần tử từ mỗi danh sách. Thời gian nào đúng?

**Gợi ý giải:** có \(nm\) cặp, chi phí \(\Theta(nm)\) nếu kiểm tra mỗi cặp hằng số. Không nên viết \(\Theta(n^2)\) trừ khi biết \(m=\Theta(n)\).

### Bài 9 — Bộ nhớ đệ quy

**Đề:** Một hàm đệ quy chia đôi mảng và chỉ giải một nửa, mỗi lời gọi dùng \(O(1)\) biến cục bộ. Hãy ước lượng bộ nhớ stack.

**Gợi ý giải:** độ sâu đệ quy \(O(\log n)\), nên stack \(O(\log n)\). Nếu có cận dưới tương ứng cho số khung và mỗi khung có chi phí dương, có thể nói \(\Theta(\log n)\). Nếu hàm tạo bản sao mảng con, phải **tính thêm** bộ nhớ bản sao; cận stack không tự cho toàn bộ bộ nhớ phụ.

### Bài 10 — Cận dưới sắp xếp

**Đề:** Một sinh viên nói: “Merge sort có \(O(n\log n)\), nên mọi thuật toán sắp xếp đều cần \(\Omega(n\log n)\).” Lập luận thiếu gì?

**Gợi ý giải:** một cận trên của **một thuật toán** không chứng minh cận dưới của **toàn bộ bài toán**. Cần chứng minh riêng rằng mọi thuật toán trong một mô hình, ví dụ **sắp xếp dựa trên so sánh**, phải thực hiện ít nhất \(\Omega(n\log n)\) phép so sánh ở trường hợp xấu nhất.

### Bài 11 — Khấu hao và thao tác đắt

**Đề:** Mảng động tăng gấp đôi dung lượng khi đầy. Một lần thêm có thể cần sao chép \(n\) phần tử. Vì sao vẫn nói có chi phí khấu hao \(O(1)\) mỗi lần thêm?

**Gợi ý giải:** các lần mở rộng xảy ra ở những mức dung lượng tăng hình học. Tổng số phần tử được sao chép trong \(N\) lần thêm là \(O(N)\), nên tổng chi phí là \(O(N)\), chia cho \(N\) thao tác cho cận khấu hao \(O(1)\). Điều này **không** biến trường hợp xấu nhất của từng lần thêm thành \(O(1)\).

### Bài 12 — Phát biểu đúng phạm vi hệ thống

**Đề:** Một ứng dụng gọi API tìm bài học đúng một lần và nói “thời gian tìm kiếm \(O(1)\) vì chỉ có một lệnh gọi”. Phát biểu có đủ không?

**Gợi ý giải:** chưa đủ. Một lệnh gọi từ phía ứng dụng có thể kích hoạt truy vấn cơ sở dữ liệu, đọc đĩa, xử lý mạng và chờ khóa; chi phí đầu cuối phụ thuộc các tham số phía sau. Chỉ có thể nói **số lượt gọi API tại vị trí mã đó là hằng số** nếu thật sự như vậy; không được suy ra thời gian tìm kiếm của toàn hệ thống \(O(1)\) theo số bản ghi.

## 20. Khung rà soát cuối bài

~~~text
[ ] Tôi đã xác định kích thước đầu vào (n, m, |V|, |E|, số bit...).
[ ] Tôi biết đang đo thời gian, bộ nhớ hay tài nguyên nào.
[ ] Tôi đã ghi rõ best-case, worst-case, expected hay amortized.
[ ] Tôi xác định chi phí của các thao tác cơ bản trong mô hình.
[ ] Tôi không nhầm O với worst-case hay Omega với best-case.
[ ] Tôi phân biệt cận trên, cận dưới và cận chặt.
[ ] Nếu dùng Theta, tôi có cả chứng minh O và Omega.
[ ] Tôi đã đếm đúng vòng lặp nối tiếp/lồng nhau/phụ thuộc.
[ ] Với đệ quy, tôi có truy hồi và trường hợp cơ sở hợp lệ.
[ ] Tôi tính cả bộ nhớ tạm, stack, tiền xử lý và đầu ra khi cần.
[ ] Tôi không suy cận dưới của toàn bài toán từ một thuật toán.
[ ] Tôi chỉ so sánh những kết quả có cùng mô hình và tham số.
[ ] Tôi đã lưu ý hằng số, kích thước thực, cache, I/O và mạng.
~~~

**Kết luận:** Ký hiệu **\(O\)** cho một **cận trên** tiệm cận, **\(\Omega\)** cho một **cận dưới**, còn **\(\Theta\)** cho **cận chặt** khi hai phía cùng bậc. Chúng mô tả hành vi của **một hàm chi phí đã xác định** từ một kích thước đủ lớn, chứ không cho biết thời gian chạy chính xác, không tự chỉ định trường hợp tốt/xấu, và không thay thế điều kiện đầu vào hoặc mô hình tính toán.

Biết cách chứng minh và diễn giải các cận này giúp ta chuyển từ quan sát “chương trình chạy có vẻ nhanh” sang một lập luận có cấu trúc về **thuật toán, cấu trúc dữ liệu, bộ nhớ và độ phức tạp**. Khi kết hợp với phép đo trên hệ điều hành, cơ sở dữ liệu, mạng và tải thực tế, phân tích tiệm cận trở thành công cụ ra quyết định: chọn phương pháp **đúng**, **có khả năng mở rộng** và **phù hợp chi phí hệ thống**.
