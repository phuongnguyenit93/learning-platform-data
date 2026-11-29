# Phân biệt giá trị chính xác, xấp xỉ và cận tiệm cận

## 1. Một đại lượng có thể được mô tả ở nhiều mức

Cho \(n\) phần tử phân biệt. Số cặp không có thứ tự gồm hai phần tử khác nhau là:

\[
T(n)=\frac{n(n-1)}2.
\]

Ta có thể nói về cùng đại lượng này theo những cách sau:

\[
T(100)=4950,
\]

\[
T(n)\approx\frac{n^2}{2}\quad\text{khi }n\text{ lớn},
\]

\[
T(n)=\Theta(n^2).
\]

Ba dòng đều hữu ích nhưng trả lời các câu hỏi khác nhau:

- **Giá trị chính xác:** có đúng bao nhiêu cặp ở một đầu vào hoặc theo một công thức?
- **Xấp xỉ:** dùng một biểu thức đơn giản hơn thì lệch bao nhiêu và có đáp ứng độ chính xác cần thiết không?
- **Cận tiệm cận:** khi đầu vào đủ lớn, đại lượng bị chặn trên hoặc dưới bởi dạng tăng trưởng nào?

Nhầm các mức mô tả này có thể dẫn đến dự báo sai thời gian chạy, chọn sai kích thước bộ nhớ hoặc coi một chặn trên thô là chi phí chính xác. Bài học xây dựng cách đọc và chuyển đổi giữa chúng trong các mô hình toán học của khoa học máy tính.

## 2. Giá trị và công thức chính xác

### 2.1. Đẳng thức chính xác nói điều gì?

Một đẳng thức chính xác khẳng định hai vế biểu diễn cùng một giá trị trong miền điều kiện đã nêu. Chẳng hạn, với số nguyên \(n\ge0\):

\[
\binom n2=\frac{n(n-1)}2
\]

nếu quy ước số cách chọn hai phần tử bằng \(0\) khi \(n<2\). Ta cũng có đẳng thức biến đổi:

\[
\frac{n(n-1)}2=\frac{n^2}2-\frac n2.
\]

Không có sai số do phép biến đổi đại số này. Việc biểu thức chứa phép chia không làm nó trở thành xấp xỉ. Với \(n\) nguyên, một trong hai số liên tiếp \(n,n-1\) là chẵn, nên kết quả luôn nguyên.

Một giá trị chính xác cũng không nhất thiết phải được viết thành số thập phân hữu hạn. \(\sqrt2\), \(1/3\) và \(\log_2 3\) đều là những biểu thức chính xác. Các cách viết \(1.4142\), \(0.3333\), \(1.5850\) là các xấp xỉ tương ứng.

### 2.2. Công thức chính xác phụ thuộc mô hình đếm

Xét đoạn Java với \(n\ge0\):

```java
long pairs = 0;
for (int i = 0; i < n; i++) {
    for (int j = i + 1; j < n; j++) {
        pairs++;
    }
}
```

Với một \(i\) cố định, vòng trong thực hiện \(n-i-1\) lần tăng `pairs`. Tổng số lần tăng là:

\[
(n-1)+(n-2)+\cdots+1+0
=\frac{n(n-1)}2.
\]

Đây là số lần thực hiện **câu lệnh tăng `pairs`**. Nó không phải công thức chính xác cho toàn bộ số thao tác máy, vì chương trình còn có khởi tạo, kiểm tra điều kiện, tăng biến chỉ số và những chi phí khác.

Nếu muốn đếm thêm số lần kiểm tra điều kiện vòng trong, với một \(i\), có \(n-i\) lần kiểm tra, bao gồm lần cuối cho kết quả sai. Tổng số kiểm tra vòng trong là:

\[
n+(n-1)+\cdots+1=\frac{n(n+1)}2.
\]

Hai công thức đều đúng, nhưng đếm hai đại lượng khác nhau. Trước một khẳng định “chính xác”, luôn cần hỏi: chính xác đối với đại lượng nào, trong mô hình nào và với điều kiện đầu vào nào?

### 2.3. Chính xác về toán học và chính xác trong máy tính

Đẳng thức toán học không tự bảo đảm một cách cài đặt sẽ tính đúng giá trị đó. Với phép nhân trên kiểu số nguyên có giới hạn, giá trị trung gian có thể tràn trước khi phép chia được thực hiện. Với số dấu phẩy động, có thể xuất hiện sai số làm tròn.

Ví dụ, nếu `n` có kiểu `int`, biểu thức Java:

```java
long count = n * (n - 1) / 2;
```

vẫn thực hiện phép nhân hai toán hạng `int` trước khi gán sang `long`. Để phép nhân được thực hiện bằng `long`, có thể viết, với `n` là một `int` không âm:

```java
long count = (long) n * (n - 1) / 2;
```

Trong miền `int` không âm, tích sau khi chuyển sang `long` nằm trong miền biểu diễn của `long`. Nếu chuyển sang đầu vào lớn hơn hoặc một kiểu khác, phải kiểm tra lại giới hạn tương ứng.

## 3. Xấp xỉ cần đi kèm thông tin sai số

### 3.1. Giá trị thật và giá trị dùng thay

Gọi \(x\) là giá trị chính xác, \(\widehat x\) là giá trị xấp xỉ. **Sai số tuyệt đối** là:

\[
E_{\mathrm{abs}}=|\widehat x-x|.
\]

Nếu \(x\ne0\), **sai số tương đối** là:

\[
E_{\mathrm{rel}}=\frac{|\widehat x-x|}{|x|}.
\]

Nhân sai số tương đối với \(100\%\) để biểu diễn theo phần trăm. Khi \(x=0\), công thức sai số tương đối này không xác định; cần dùng sai số tuyệt đối hoặc một thước đo được định nghĩa riêng.

Ký hiệu \(x\approx y\) thường chỉ nói “gần bằng” mà không tự quy định mức gần. Một khẳng định xấp xỉ có thể kiểm tra được nên nêu rõ miền áp dụng hoặc sai số cho phép.

### 3.2. Xấp xỉ số cặp bằng hạng bậc cao nhất

Với:

\[
T(n)=\frac{n(n-1)}2,
\qquad A(n)=\frac{n^2}2,
\]

ta có, với \(n\ge2\):

\[
A(n)-T(n)=\frac n2.
\]

Sai số tuyệt đối là \(n/2\), còn sai số tương đối là:

\[
\frac{A(n)-T(n)}{T(n)}
=\frac{n/2}{n(n-1)/2}
=\frac1{n-1}.
\]

| \(n\) | Chính xác \(T(n)\) | Xấp xỉ \(A(n)\) | Sai số tuyệt đối | Sai số tương đối, làm tròn |
|---:|---:|---:|---:|---:|
| 10 | 45 | 50 | 5 | 11,11% |
| 100 | 4 950 | 5 000 | 50 | 1,01% |
| 1 000 | 499 500 | 500 000 | 500 | 0,10% |

Điểm đáng chú ý: sai số tuyệt đối tăng theo \(n\), nhưng sai số tương đối giảm về \(0\). Vì vậy, “xấp xỉ tốt hơn” cần gắn với thước đo nào đang được dùng.

### 3.3. Tìm miền để xấp xỉ đáp ứng yêu cầu

Muốn sai số tương đối không quá \(1\%\), ta cần:

\[
\frac1{n-1}\le0.01.
\]

Suy ra \(n-1\ge100\), tức là \(n\ge101\).

Đây là kết luận cụ thể hơn câu “\(n^2/2\) gần đúng khi \(n\) lớn”. Nó cho một ngưỡng kiểm tra được theo yêu cầu chính xác đã chọn.

Ngược lại, nếu yêu cầu sai số tuyệt đối không quá \(10\), điều kiện là \(n/2\le10\), tức \(n\le20\). Cùng một xấp xỉ có thể phù hợp với yêu cầu tương đối ở đầu vào lớn nhưng không phù hợp với yêu cầu tuyệt đối ở đầu vào đó.

## 4. Tương đương tiệm cận: một kiểu xấp xỉ có định nghĩa rõ

### 4.1. Ký hiệu ∼

Với \(f,g\) dương từ một ngưỡng, ta viết:

\[
\boxed{f(n)\sim g(n)}
\]

nếu:

\[
\boxed{\lim_{n\to\infty}\frac{f(n)}{g(n)}=1.}
\]

Đây là **tương đương tiệm cận**, một quan hệ chính xác giữa hai hàm. Nó nói rằng tỉ số tiến về \(1\), chứ không nói hai hàm bằng nhau tại một đầu vào hữu hạn.

Với ví dụ số cặp:

\[
\frac{T(n)}{n^2/2}=1-\frac1n\to1,
\]

nên:

\[
T(n)\sim\frac{n^2}2.
\]

Ta không có \(T(n)\sim n^2\), bởi:

\[
\frac{T(n)}{n^2}=\frac12-\frac1{2n}\to\frac12.
\]

Hệ số \(1/2\) phải được giữ khi nói về tương đương tiệm cận.

### 4.2. Liên hệ với sai số tương đối

Nếu \(f,g>0\) từ một ngưỡng, thì \(f\sim g\) tương đương với việc dùng \(g\) xấp xỉ \(f\) có sai số tương đối tiến về \(0\):

\[
\frac{|g-f|}{f}
=\left|\frac gf-1\right|\to0.
\]

Tuy nhiên, quan hệ \(\sim\) không tự cung cấp tốc độ giảm sai số hay một ngưỡng cho sai số dưới \(1\%\). Để có thông tin đó, cần một công thức sai số hoặc một chặn định lượng như \(1/(n-1)\) ở trên.

### 4.3. Tương đương tiệm cận không bảo toàn mọi phép biến đổi

Giả sử:

\[
f(n)=n+1,\qquad g(n)=n.
\]

Ta có \(f\sim g\). Nhưng sau khi lấy lũy thừa cơ số \(2\):

\[
\frac{2^{f(n)}}{2^{g(n)}}=2,
\]

nên \(2^{f(n)}\not\sim2^{g(n)}\).

Tương tự, phép trừ có thể làm các hạng dẫn đầu triệt tiêu. Từ \(n+1\sim n\), không thể thay \(n+1\) bằng \(n\) trong biểu thức \((n+1)-n\) rồi kết luận kết quả gần \(0\): kết quả chính xác luôn là \(1\).

Khi dùng xấp xỉ bên trong một biểu thức lớn hơn, cần xem phép biến đổi có khuếch đại sai số hoặc làm mất hạng quyết định hay không.

## 5. Cận tiệm cận mô tả độ lớn, không cho giá trị chính xác

### 5.1. Chặn trên, chặn dưới và chặn hai phía

Với các hàm không âm khi \(n\) đủ lớn, và \(g(n)>0\) từ một ngưỡng:

\[
f(n)=O(g(n))
\]

nếu tồn tại \(C>0\), \(n_0\) sao cho:

\[
f(n)\le Cg(n)\quad\text{với mọi }n\ge n_0.
\]

Tương tự:

\[
f(n)=\Omega(g(n))
\]

nếu tồn tại \(c>0\), \(n_0\) sao cho \(f(n)\ge cg(n)\) với mọi \(n\ge n_0\).

Ta có:

\[
f(n)=\Theta(g(n))
\]

nếu đồng thời có cả hai phía:

\[
cg(n)\le f(n)\le Cg(n)
\quad\text{với mọi }n\ge n_0,
\]

với \(c,C>0\) cố định. Những ký hiệu này bỏ qua các hệ số hằng và đoạn đầu hữu hạn của miền đầu vào.

### 5.2. Chứng minh cận cho số cặp

Với \(n\ge2\), ta có \(n-1\ge n/2\), nên:

\[
\frac{n^2}4\le\frac{n(n-1)}2\le\frac{n^2}2.
\]

Chọn \(c=1/4\), \(C=1/2\), \(n_0=2\), ta thu được:

\[
T(n)=\Theta(n^2).
\]

Khẳng định này không phân biệt \(T(n)\) với \(100n^2\): cả hai đều thuộc cùng lớp \(\Theta(n^2)\). Nó cũng không cho biết chính xác \(T(100)\), vì các hệ số và sai lệch đã bị lược bỏ khỏi mô tả.

### 5.3. Một chặn trên có thể rất thô

Vì \(T(n)\le n^2/2\) với \(n\ge1\), ta có \(T(n)=O(n^2)\). Đồng thời, do \(n^2\le n^3\) khi \(n\ge1\), cũng có \(T(n)=O(n^3)\).

Mệnh đề \(O(n^3)\) không sai, nhưng ít thông tin hơn trong trường hợp này. Ký hiệu \(O\) là một chặn trên, không tự tuyên bố đó là chặn chặt nhất có thể tìm được.

Vì thế, từ “thuật toán có chi phí \(O(n^2)\)” không thể suy ra “thuật toán thực hiện đúng \(n^2\) thao tác” hay “chi phí nhất thiết có cùng lớp \(\Theta(n^2)\)”.

## 6. Đặt các mức mô tả cạnh nhau

| Cách viết | Thông tin được khẳng định | Thông tin chưa được bảo đảm |
|---|---|---|
| \(T(n)=n(n-1)/2\) | Công thức chính xác trong mô hình đã nêu | Thời gian thực trên mọi máy |
| \(T(100)=4950\) | Giá trị chính xác tại một đầu vào | Quy luật ở mọi kích thước khác |
| \(T(n)\approx n^2/2\) | Một biểu thức được dùng để ước lượng | Sai số hoặc miền phù hợp, nếu không được nêu thêm |
| \(T(n)\sim n^2/2\) | Tỉ số với \(n^2/2\) tiến về \(1\) | Ngưỡng cho một mức sai số cụ thể |
| \(T(n)=\Theta(n^2)\) | Chặn trên và dưới tới các hệ số hằng | Hệ số dẫn đầu và giá trị cụ thể |
| \(T(n)=O(n^2)\) | Một chặn trên tới hệ số hằng | Chặn dưới tương ứng |
| \(T(n)=\Omega(n^2)\) | Một chặn dưới tới hệ số hằng | Chặn trên tương ứng |

Trong các điều kiện dương thích hợp:

\[
f\sim g\quad\Longrightarrow\quad f=\Theta(g).
\]

Chiều ngược lại sai. Ví dụ, \(2n=\Theta(n)\), nhưng \(2n\not\sim n\) vì tỉ số bằng \(2\).

Đẳng thức chính xác có thể được dùng để suy ra các mô tả ít chi tiết hơn. Còn chỉ từ một lớp tăng trưởng, nhìn chung không thể khôi phục hệ số, hạng bậc thấp hoặc giá trị chính xác.

## 7. Ký hiệu O trong phần sai số

### 7.1. Khác biệt giữa mô tả cả hàm và mô tả phần dư

Hai phát biểu sau không cùng ý nghĩa:

\[
f(n)=O(n^2),
\]

\[
f(n)=\frac12n^2+O(n).
\]

Dòng đầu chỉ chặn độ lớn của cả hàm. Dòng thứ hai nói rằng sau khi trừ hạng \(n^2/2\), phần dư có độ lớn bị chặn bởi một bội của \(n\).

Cụ thể, cách viết:

\[
f(n)=a(n)+O(r(n))
\]

có nghĩa tồn tại một hàm sai số \(e(n)\) sao cho:

\[
f(n)=a(n)+e(n),\qquad |e(n)|\le Cr(n)
\]

từ một ngưỡng, với \(C>0\) cố định và \(r(n)>0\). Trị tuyệt đối cần thiết vì sai số có thể âm.

### 7.2. Áp dụng vào ví dụ

Ta có đẳng thức:

\[
T(n)=\frac12n^2-\frac12n.
\]

Do \(|-n/2|\le n/2\), suy ra:

\[
T(n)=\frac12n^2+O(n).
\]

Đây là thông tin mạnh hơn chỉ nói \(T(n)=\Theta(n^2)\), vì nó giữ lại hệ số dẫn đầu và kiểm soát độ lớn phần dư.

Ta còn có thể viết:

\[
T(n)=\frac12n^2+o(n^2),
\]

vì phần dư chia cho \(n^2\) tiến về \(0\). Ký hiệu \(o(n^2)\) ở đây mô tả sai số nhỏ tương đối so với \(n^2\); nó không khẳng định sai số tuyệt đối tiến về \(0\).

Một hạng \(O(n)\) không phải “một hằng số chưa biết” và cũng không phải “sai số bằng \(n\)”. Nó là một lớp các hàm sai số được chặn về độ lớn theo \(n\).

## 8. Làm tròn và đếm số bước nguyên

### 8.1. Một bất đẳng thức chính xác tạo ra xấp xỉ có sai số bị chặn

Với số thực \(x\), ta có:

\[
x-1<\lfloor x\rfloor\le x,
\]

\[
x\le\lceil x\rceil<x+1.
\]

Vì vậy, thay \(\lfloor x\rfloor\) hoặc \(\lceil x\rceil\) bằng \(x\) tạo sai số tuyệt đối nhỏ hơn \(1\).

Ví dụ, nếu một quy trình bắt đầu từ \(1\), mỗi bước nhân \(2\), thì số bước nhỏ nhất để đạt hoặc vượt số nguyên \(n\ge1\) là:

\[
K(n)=\lceil\log_2 n\rceil.
\]

Công thức chính xác chứa dấu trần vì số bước phải là số nguyên. Ta có:

\[
K(n)=\log_2 n+O(1),
\]

và khi \(n\to\infty\):

\[
K(n)\sim\log_2 n,
\qquad K(n)=\Theta(\log n).
\]

Các cách viết này giữ lại lượng thông tin khác nhau. Với \(n=20\), số bước chính xác là \(5\), trong khi \(\log_2 20\) chỉ là một giá trị thực nằm giữa \(4\) và \(5\).

### 8.2. Không bỏ làm tròn khi quyết định có đủ tài nguyên hay không

Nếu phải cấp đủ số khối để chứa \(N\) byte, mỗi khối chứa \(B>0\) byte, thì số khối cần là:

\[
\left\lceil\frac NB\right\rceil.
\]

Xấp xỉ bằng \(N/B\) có thể đủ để dự báo xu hướng dung lượng. Nhưng khi cấp phát thực tế, làm tròn xuống có thể thiếu khối. Sự khác biệt nhỏ về sai số tuyệt đối vẫn có thể thay đổi tính đúng đắn của quyết định.

Điều này giải thích vì sao một mô tả tiệm cận phù hợp cho phân tích khả năng mở rộng nhưng chưa đủ để làm công thức cấp phát hay điều kiện dừng chính xác.

## 9. Từ số thao tác đến thời gian thực

### 9.1. Một mô hình có thể chính xác nhưng chưa đầy đủ cho mục tiêu khác

Giả sử ta đếm chính xác \(T(n)=n(n-1)/2\) lần so sánh. Nếu mỗi so sánh có cùng chi phí \(c\), và bỏ qua các chi phí khác, thời gian mô hình là:

\[
R(n)=cT(n).
\]

Trong chương trình thực, thời gian có thể còn phụ thuộc kiểu dữ liệu, bộ nhớ đệm, phân bổ bộ nhớ, kích thước đối tượng và dữ liệu cụ thể. Chỉ biết số phép so sánh không bảo đảm mỗi phép so sánh đều tốn cùng thời gian.

Nếu so sánh hai chuỗi, chi phí một phép so sánh còn có thể phụ thuộc độ dài chuỗi và vị trí ký tự khác nhau đầu tiên. Khi đó, công thức chính xác cho **số lần gọi phép so sánh** vẫn đúng nhưng chưa phải công thức chính xác cho **tổng công việc xử lý ký tự**.

### 9.2. Dự báo bằng tỉ số tăng trưởng

Nếu mô hình thời gian bậc hai là phù hợp trong miền đang xét, tăng kích thước từ \(n\) lên \(2n\) thường gợi ý thời gian tăng gần \(4\) lần. Với công thức số cặp chính xác, khi \(n\ge2\):

\[
\frac{T(2n)}{T(n)}
=\frac{2n(2n-1)}{n(n-1)}
=4+\frac2{n-1}.
\]

Tỉ số tiến về \(4\), nhưng không bằng đúng \(4\) ở mọi \(n\). Nếu \(n=10\), tỉ số là \(190/45\), xấp xỉ \(4.22\).

Từ kết luận trừu tượng \(T(n)=\Theta(n^2)\) đơn thuần, thậm chí không luôn suy ra \(T(2n)/T(n)\to4\): hệ số của một hàm thuộc lớp này có thể dao động theo \(n\). Muốn dự báo tỉ số cụ thể, cần mô hình mạnh hơn, chẳng hạn \(T(n)\sim cn^2\) với \(c>0\) cố định.

### 9.3. Phân biệt chặn lý thuyết và số đo

Một số đo như “chạy hết 12 ms với \(n=1000\)” là một quan sát trên điều kiện cụ thể. Nó không tự chứng minh \(\Theta(n)\), \(\Theta(n\log n)\) hay \(\Theta(n^2)\).

Ngược lại, một chứng minh \(\Theta(n^2)\) không tự cho con số mili giây. Để liên hệ hai loại thông tin, cần mô hình chi phí, các phép đo đủ phù hợp và kiểm tra phạm vi mà mô hình dự báo có ích.

## 10. Cách chọn mức mô tả theo câu hỏi

| Câu hỏi cần trả lời | Mức mô tả thường cần |
|---|---|
| Cần duyệt đúng bao nhiêu cặp cho \(n=100\)? | Giá trị chính xác |
| Phải cấp bao nhiêu khối nhớ để chắc chắn chứa đủ dữ liệu? | Công thức nguyên chính xác hoặc chặn bảo đảm đủ |
| Dùng \(n^2/2\) thay số cặp có sai dưới \(1\%\) không? | Xấp xỉ kèm sai số tương đối |
| Hệ số dẫn đầu của chi phí là gì? | Công thức chính xác, khai triển hoặc tương đương tiệm cận |
| Dữ liệu tăng lớn thì công việc thuộc lớp nào? | Cận tiệm cận, ưu tiên \(\Theta\) nếu đã chứng minh được |
| Có thể chứng minh chương trình không vượt một lớp chi phí nào? | Chặn trên \(O\) với giả thiết rõ ràng |

Không có một mức mô tả luôn tốt nhất. Công thức chính xác có thể khó suy ra và quá chi tiết cho việc so sánh khả năng mở rộng. Cận tiệm cận gọn và hữu ích nhưng có thể quá thô cho việc tính tài nguyên cụ thể. Mục tiêu quyết định cần giữ bao nhiêu thông tin.

## 11. Những nhầm lẫn thường gặp

### “Bỏ hệ số và hạng thấp là một phép biến đổi bằng nhau”

Sai. Từ \(3n^2+5n+7\), bỏ các hạng thấp và hệ số cho \(n^2\) là chuyển sang một mô tả lớp tăng trưởng, không phải giữ nguyên giá trị. Cách viết đúng có thể là:

\[
3n^2+5n+7=\Theta(n^2)
\]

hoặc, nếu giữ hệ số dẫn đầu:

\[
3n^2+5n+7\sim3n^2.
\]

### “Cùng Θ nghĩa là xấp xỉ với sai số tương đối nhỏ”

Sai. \(100n=\Theta(n)\), nhưng dùng \(n\) xấp xỉ \(100n\) có sai số tương đối bằng \(99\%\), không giảm khi \(n\) tăng.

### “Sai số tương đối tiến về 0 thì sai số tuyệt đối cũng vậy”

Sai. Trong ví dụ số cặp, sai số tương đối là \(1/(n-1)\to0\), còn sai số tuyệt đối là \(n/2\to\infty\).

### “O mô tả trường hợp xấu nhất theo định nghĩa”

Sai. \(O\) là quan hệ chặn trên giữa các hàm. Ta có thể dùng nó cho hàm chi phí trường hợp tốt nhất, trung bình hoặc xấu nhất. Phải xác định đang xét hàm nào trước khi viết cận.

### “Đúng ở vài giá trị lớn là đủ để chứng minh tiệm cận”

Sai. Cận tiệm cận yêu cầu một mệnh đề đúng với mọi đầu vào từ một ngưỡng trở đi. Bảng số hoặc đồ thị hữu hạn chỉ hỗ trợ quan sát; cần lập luận để bảo đảm phát biểu tổng quát.

## 12. Bài tập tự kiểm tra có lời giải

### Bài 1: Phân loại các phát biểu

Với \(S(n)=1+2+\cdots+n\), phân loại:

1. \(S(n)=n(n+1)/2\).
2. \(S(n)\sim n^2/2\).
3. \(S(n)=\Theta(n^2)\).

**Lời giải:** Dòng 1 là công thức chính xác với số nguyên \(n\ge1\). Dòng 2 là tương đương tiệm cận vì tỉ số với \(n^2/2\) bằng \(1+1/n\to1\). Dòng 3 mô tả lớp tăng trưởng tới các hệ số hằng.

### Bài 2: Tính sai số

Dùng \(A(n)=n^2/2\) để xấp xỉ \(S(n)=n(n+1)/2\). Tìm sai số tuyệt đối và tương đối.

**Lời giải:** Sai số tuyệt đối là \(n/2\). Với \(n\ge1\), sai số tương đối là:

\[
\frac{n/2}{n(n+1)/2}=\frac1{n+1}.
\]

Xấp xỉ này thấp hơn giá trị chính xác.

### Bài 3: Kiểm tra hệ số trong ký hiệu ∼

Có đúng \(7n+3\sim n\) không?

**Lời giải:** Không, vì tỉ số tiến về \(7\). Các phát biểu đúng là \(7n+3\sim7n\) và \(7n+3=\Theta(n)\).

### Bài 4: Đọc O trong phần dư

Phát biểu \(f(n)=5n^2+O(n)\) có nói rằng \(f(n)=5n^2+n\) không?

**Lời giải:** Không. Nó nói phần dư \(f(n)-5n^2\) có độ lớn không vượt một bội hằng của \(n\) từ một ngưỡng. Chẳng hạn, cả \(5n^2+2n\) và \(5n^2-n+3\) đều phù hợp.

### Bài 5: Làm tròn chính xác

Một bộ đệm cần chứa \(1000\) byte, mỗi khối chứa \(256\) byte. Cần bao nhiêu khối?

**Lời giải:** Cần \(\lceil1000/256\rceil=4\) khối. Giá trị thực \(1000/256\) có thể dùng để ước lượng nhưng không phải số khối nguyên đủ dùng.

### Bài 6: Kiểm tra một kết luận từ O

Biết \(T(n)=O(n^2)\), có thể suy ra \(T(100)=10\,000\) không?

**Lời giải:** Không. Cận không nêu hệ số, ngưỡng áp dụng hay chi phí chính xác. Các hàm \(n\), \(3n^2\) và \(n^2+n\) đều thỏa \(O(n^2)\) nhưng cho các giá trị khác nhau.

### Bài 7: Chuyển từ công thức sang ba mức mô tả

Cho \(G(n)=2^{k+1}-1\) với \(n=2^k\), \(k\) là số nguyên không âm. Viết công thức chính xác theo \(n\), một tương đương tiệm cận và lớp \(\Theta\).

**Lời giải:** Công thức chính xác là \(G(n)=2n-1\) trên miền các lũy thừa của \(2\). Khi \(n\) tăng trên miền này, \(G(n)\sim2n\), và \(G(n)=\Theta(n)\). Dùng \(2n\) xấp xỉ có sai số tuyệt đối bằng \(1\).

## 13. Cách diễn đạt để người đọc hiểu đúng kết luận

Một phân tích rõ ràng nên nêu đại lượng đang đếm, điều kiện đầu vào và mức thông tin thu được. Chẳng hạn: “Số lần xử lý cặp là chính xác \(n(n-1)/2\). Dùng \(n^2/2\) để ước lượng có sai số tương đối \(1/(n-1)\) khi \(n\ge2\). Vì thế, số lần xử lý cặp thuộc \(\Theta(n^2)\).”

Mỗi câu trên có vai trò riêng: công thức cho giá trị, sai số cho chất lượng ước lượng, còn cận tiệm cận cho quy luật tăng trưởng. Giữ rõ ba vai trò này giúp các lập luận toán học và các quyết định triển khai dựa trên cùng một ý nghĩa chính xác.