# Chứng minh trực tiếp từ định nghĩa và giả thiết

Trong toán học, một kết luận không trở thành đúng chỉ vì nhiều ví dụ cho kết quả phù hợp. Muốn xác lập một tính chất, ta cần chỉ ra vì sao kết luận phải đúng trong mọi trường hợp thuộc phạm vi đã nêu. **Chứng minh trực tiếp** thực hiện điều đó bằng cách bắt đầu từ giả thiết, khai triển các định nghĩa liên quan và dùng những quy tắc suy luận hợp lệ để đi đến kết luận.

Đây là phương pháp cơ bản khi học chứng minh trong nền tảng toán học cho khoa học máy tính. Nó rèn cách đọc chính xác điều kiện, xác định miền của biến, chọn định nghĩa phù hợp và trình bày từng bước lập luận. Những kỹ năng này được dùng khi chứng minh tính chất của số nguyên, tập hợp, quan hệ, hàm số và khi xác lập tính đúng đắn của chương trình.

## 1. Chứng minh trực tiếp là gì?

### 1.1. Cấu trúc của một phát biểu cần chứng minh

Một yêu cầu chứng minh thường có dạng:

\[
P\rightarrow Q,
\]

trong đó \(P\) là giả thiết và \(Q\) là kết luận. Chứng minh trực tiếp có cấu trúc:

1. Giả sử \(P\) đúng.
2. Từ \(P\), các định nghĩa và những kết quả đã được chấp nhận, suy ra các mệnh đề trung gian.
3. Chỉ ra rằng các mệnh đề trung gian dẫn đến \(Q\).
4. Kết luận \(P\rightarrow Q\).

Ví dụ, phát biểu “nếu \(n\) là số chẵn thì \(n^2\) là số chẵn” có:

- Giả thiết \(P\): \(n\) là số nguyên chẵn.
- Kết luận \(Q\): \(n^2\) là số chẵn.

Ta bắt đầu bằng định nghĩa số chẵn, thay biểu diễn đó vào \(n^2\), rồi biến đổi để nhận được dạng của một số chẵn.

### 1.2. Chứng minh một phát biểu có lượng từ

Nếu cần chứng minh:

\[
\forall x\in D,\;P(x),
\]

ta chọn một phần tử \(a\) bất kỳ thuộc \(D\), rồi chứng minh \(P(a)\). Vì \(a\) không có tính chất đặc biệt nào ngoài việc thuộc \(D\), kết luận đúng cho mọi phần tử của miền.

Nếu phát biểu là:

\[
\forall x\in D,\; A(x)\rightarrow B(x),
\]

ta chọn \(a\in D\), giả sử \(A(a)\) đúng và chứng minh \(B(a)\).

Điểm quan trọng là phải giữ nguyên phạm vi của giả thiết. Không được tự ý thêm điều kiện cho \(a\), chẳng hạn chọn \(a\) là số dương khi đề chỉ cho biết \(a\) là số nguyên.

### 1.3. Chứng minh tồn tại

Với phát biểu:

\[
\exists x\in D,\;P(x),
\]

ta có thể chứng minh trực tiếp bằng cách đưa ra một nhân chứng \(a\in D\) và xác nhận \(P(a)\) đúng. Đây là cách xây dựng cụ thể một đối tượng thỏa yêu cầu.

Ví dụ, để chứng minh tồn tại số nguyên chẵn lớn hơn 20, chọn \(a=22\). Ta có \(22\in\mathbb{Z}\), 22 chẵn và \(22>20\). Vì vậy, 22 là nhân chứng.

### 1.4. Phân biệt chứng minh với kiểm tra ví dụ

Kiểm tra một số trường hợp có thể giúp tìm quy luật hoặc phát hiện phản ví dụ, nhưng thường không đủ để chứng minh một phát biểu tổng quát.

Ví dụ, kiểm tra \(n=2,4,6\) cho thấy bình phương của các số này đều chẵn. Những phép thử đó không chứng minh rằng bình phương của mọi số nguyên chẵn đều chẵn. Chứng minh phải dùng một số nguyên chẵn tùy ý \(n\), rồi lập luận từ định nghĩa.

Với miền hữu hạn nhỏ, liệt kê tất cả phần tử có thể là một chứng minh đầy đủ nếu đã xác nhận miền không còn trường hợp nào khác. Với miền vô hạn, kiểm tra hữu hạn ví dụ không thay thế được lập luận tổng quát.

## 2. Bắt đầu từ định nghĩa

Định nghĩa là cầu nối giữa cách diễn đạt bằng lời và dạng toán học có thể biến đổi. Khi đề bài sử dụng một thuật ngữ đã được định nghĩa, hãy viết lại thuật ngữ đó thành biểu thức cụ thể trước khi suy luận.

### 2.1. Một số định nghĩa thường gặp

| Khái niệm | Định nghĩa |
|---|---|
| \(n\) là số chẵn | Tồn tại \(k\in\mathbb{Z}\) sao cho \(n=2k\) |
| \(n\) là số lẻ | Tồn tại \(k\in\mathbb{Z}\) sao cho \(n=2k+1\) |
| \(a\mid b\) (\(a\) là ước của \(b\), với \(a\ne0\)) | Tồn tại \(k\in\mathbb{Z}\) sao cho \(b=ak\) |
| \(A\) là tập con của \(B\) | Mọi phần tử của \(A\) đều thuộc \(B\) |
| Hàm \(f\) là đơn ánh | Với mọi \(x,y\) trong miền xác định, \(f(x)=f(y)\) kéo theo \(x=y\) |
| Quan hệ \(R\) có tính phản xạ trên \(A\) | Với mọi \(a\in A\), \(aRa\) |

Định nghĩa cần được dùng đúng miền. Chẳng hạn, biểu diễn số chẵn \(n=2k\) giả định \(n\) và \(k\) là số nguyên. Không thể áp dụng nguyên xi định nghĩa này cho một số thực bất kỳ.

### 2.2. Tách giả thiết thành những thông tin có thể dùng

Giả sử đề cho \(a\) là số chẵn và \(b\) là số lẻ, với \(a,b\in\mathbb{Z}\). Từ định nghĩa, ta có thể viết:

\[
\exists m\in\mathbb{Z}: a=2m,
\qquad
\exists n\in\mathbb{Z}: b=2n+1.
\]

Đây là những thông tin cụ thể có thể thay vào biểu thức cần phân tích. Việc đặt tên \(m,n\) riêng giúp tránh nhầm lẫn giữa hai nhân chứng.

Khi có nhiều giả thiết, nên ghi lại từng giả thiết dưới dạng phù hợp trước khi bắt đầu biến đổi. Điều này giúp kiểm soát chính xác những gì được phép sử dụng.

## 3. Ví dụ chứng minh trực tiếp về số nguyên

### 3.1. Tổng của hai số chẵn là số chẵn

**Mệnh đề:** Với mọi \(a,b\in\mathbb{Z}\), nếu \(a\) và \(b\) đều chẵn thì \(a+b\) chẵn.

**Chứng minh.** Giả sử \(a,b\) là hai số nguyên chẵn. Theo định nghĩa số chẵn, tồn tại \(m,n\in\mathbb{Z}\) sao cho:

\[
a=2m,\qquad b=2n.
\]

Khi đó:

\[
a+b=2m+2n=2(m+n).
\]

Vì \(m,n\) là số nguyên nên \(m+n\in\mathbb{Z}\). Do đó \(a+b\) có dạng \(2k\) với \(k\) nguyên, nên \(a+b\) là số chẵn. \(\square\)

Điểm cốt lõi của chứng minh là đưa tổng về đúng dạng trong định nghĩa số chẵn. Ta không cần liệt kê các số chẵn cụ thể.

### 3.2. Tổng của một số chẵn và một số lẻ là số lẻ

**Mệnh đề:** Nếu \(a\) chẵn và \(b\) lẻ, với \(a,b\in\mathbb{Z}\), thì \(a+b\) lẻ.

**Chứng minh.** Vì \(a\) chẵn và \(b\) lẻ, tồn tại \(m,n\in\mathbb{Z}\) sao cho:

\[
a=2m,\qquad b=2n+1.
\]

Suy ra:

\[
a+b=2m+(2n+1)=2(m+n)+1.
\]

Do \(m+n\) là số nguyên, tổng \(a+b\) có dạng \(2k+1\), nên là số lẻ theo định nghĩa. \(\square\)

### 3.3. Tích của hai số lẻ là số lẻ

**Mệnh đề:** Nếu \(a,b\in\mathbb{Z}\) đều lẻ thì \(ab\) lẻ.

**Chứng minh.** Vì \(a,b\) lẻ, tồn tại \(m,n\in\mathbb{Z}\) sao cho:

\[
a=2m+1,\qquad b=2n+1.
\]

Nhân hai biểu thức:

\[
\begin{aligned}
ab
&=(2m+1)(2n+1)\\
&=4mn+2m+2n+1\\
&=2(2mn+m+n)+1.
\end{aligned}
\]

Vì \(2mn+m+n\) là số nguyên nên \(ab\) có dạng \(2k+1\). Vậy \(ab\) lẻ. \(\square\)

### 3.4. Tích hai số nguyên liên tiếp là số chẵn

**Mệnh đề:** Với mọi \(n\in\mathbb{Z}\), tích \(n(n+1)\) là số chẵn.

**Chứng minh.** Xét hai trường hợp theo tính chẵn lẻ của \(n\).

- Nếu \(n\) chẵn thì \(n=2k\) với \(k\in\mathbb{Z}\). Khi đó \(n(n+1)=2k(n+1)\), nên tích chẵn.
- Nếu \(n\) lẻ thì \(n=2k+1\) với \(k\in\mathbb{Z}\). Khi đó \(n+1=2(k+1)\), nên \(n(n+1)=2n(k+1)\), cũng là số chẵn.

Mọi số nguyên đều chẵn hoặc lẻ, nên hai trường hợp trên bao phủ toàn bộ miền \(\mathbb{Z}\). Do đó \(n(n+1)\) luôn chẵn. \(\square\)

Đây vẫn là chứng minh trực tiếp: ta chia các trường hợp theo định nghĩa, rồi trong mỗi trường hợp biến đổi giả thiết để đạt kết luận.

### 3.5. Tính bắc cầu của quan hệ chia hết

**Mệnh đề:** Nếu \(a\mid b\) và \(b\mid c\), với \(a,b,c\in\mathbb{Z}\), thì \(a\mid c\). Theo quy ước chia hết, số chia khác 0.

**Chứng minh.** Theo định nghĩa chia hết, từ \(a\mid b\) suy ra tồn tại \(k\in\mathbb{Z}\) sao cho:

\[
b=ak.
\]

Từ \(b\mid c\), tồn tại \(\ell\in\mathbb{Z}\) sao cho:

\[
c=b\ell.
\]

Thay biểu thức của \(b\) vào:

\[
c=(ak)\ell=a(k\ell).
\]

Vì \(k,\ell\in\mathbb{Z}\) nên \(k\ell\in\mathbb{Z}\). Theo định nghĩa chia hết, \(a\mid c\). \(\square\)

Ví dụ này cho thấy cách dùng hai giả thiết độc lập: khai triển từng định nghĩa, rồi kết hợp các biểu thức để tạo ra đúng dạng cần chứng minh.

## 4. Chứng minh trực tiếp về tập hợp và quan hệ

### 4.1. Chứng minh một tập là tập con

Theo định nghĩa:

\[
A\subseteq B
\quad\Longleftrightarrow\quad
\forall x\;(x\in A\rightarrow x\in B).
\]

Để chứng minh \(A\subseteq B\), ta lấy một phần tử tùy ý \(x\in A\), rồi chứng minh \(x\in B\).

Ví dụ, chứng minh:

\[
A\cap B\subseteq A.
\]

**Chứng minh.** Lấy \(x\) tùy ý thuộc \(A\cap B\). Theo định nghĩa giao của hai tập hợp, \(x\in A\) và \(x\in B\). Đặc biệt, \(x\in A\). Vì \(x\) được chọn tùy ý, suy ra \(A\cap B\subseteq A\). \(\square\)

### 4.2. Chứng minh tính bắc cầu của quan hệ

Một quan hệ \(R\) trên tập \(A\) có tính bắc cầu nếu:

\[
\forall x,y,z\in A,\;
(xRy\land yRz)\rightarrow xRz.
\]

Ví dụ, quan hệ \(\leq\) trên số nguyên có tính bắc cầu.

**Chứng minh.** Lấy \(x,y,z\in\mathbb{Z}\) tùy ý và giả sử \(x\leq y\), \(y\leq z\). Theo định nghĩa thứ tự:

\[
y-x\geq0,\qquad z-y\geq0.
\]

Cộng hai bất đẳng thức:

\[
z-x=(y-x)+(z-y)\geq0.
\]

Do đó \(x\leq z\). Vì \(x,y,z\) được chọn tùy ý, quan hệ \(\leq\) có tính bắc cầu trên \(\mathbb{Z}\). \(\square\)

Khi một tính chất đã được chứng minh hoặc là kết quả nền tảng đã được phép sử dụng, có thể viện dẫn nó. Không cần chứng minh lại mọi định lý cơ bản trong mỗi bài, nhưng phải tránh dùng chính kết luận đang cần chứng minh như một giả thiết.

### 4.3. Chứng minh hai tập hợp bằng nhau

Hai tập hợp bằng nhau khi và chỉ khi chúng có cùng phần tử:

\[
A=B
\quad\Longleftrightarrow\quad
\forall x\;(x\in A\leftrightarrow x\in B).
\]

Một cách chứng minh phổ biến là chứng minh hai bao hàm:

1. Chứng minh \(A\subseteq B\).
2. Chứng minh \(B\subseteq A\).

Ví dụ:

\[
A\cap B=B\cap A.
\]

Với mọi phần tử \(x\):

\[
\begin{aligned}
x\in A\cap B
&\leftrightarrow (x\in A\land x\in B)\\
&\leftrightarrow (x\in B\land x\in A)\\
&\leftrightarrow x\in B\cap A.
\end{aligned}
\]

Vì hai tập hợp có cùng phần tử, chúng bằng nhau. \(\square\)

## 5. Chứng minh trực tiếp về hàm số

### 5.1. Chứng minh một hàm là đơn ánh

Hàm \(f:A\rightarrow B\) được gọi là đơn ánh nếu:

\[
\forall x,y\in A,\;f(x)=f(y)\rightarrow x=y.
\]

Để chứng minh đơn ánh, ta bắt đầu bằng giả sử \(f(x)=f(y)\) với \(x,y\) tùy ý thuộc miền xác định, rồi biến đổi để suy ra \(x=y\).

Ví dụ, xét hàm \(f:\mathbb{Z}\rightarrow\mathbb{Z}\) xác định bởi:

\[
f(x)=3x+2.
\]

**Chứng minh \(f\) đơn ánh.** Lấy \(x,y\in\mathbb{Z}\) tùy ý và giả sử \(f(x)=f(y)\). Khi đó:

\[
3x+2=3y+2.
\]

Trừ 2 ở hai vế, rồi chia hai vế cho 3, ta được \(x=y\). Vì điều này đúng với mọi \(x,y\in\mathbb{Z}\), hàm \(f\) là đơn ánh. \(\square\)

Miền xác định là một phần của định nghĩa. Một biểu thức có thể đơn ánh trên miền này nhưng không đơn ánh trên miền khác. Ví dụ \(f(x)=x^2\) không đơn ánh trên \(\mathbb{Z}\), vì \(f(1)=f(-1)\) nhưng \(1\ne-1\).

### 5.2. Chứng minh một hàm bảo toàn tính chất

Giả sử \(f:\mathbb{Z}\rightarrow\mathbb{Z}\) được định nghĩa bởi \(f(n)=2n\). Ta chứng minh mọi giá trị đầu ra đều chẵn.

Lấy \(n\in\mathbb{Z}\) tùy ý. Theo định nghĩa:

\[
f(n)=2n.
\]

Vì \(n\) là số nguyên, biểu thức \(2n\) có dạng \(2k\) với \(k=n\in\mathbb{Z}\). Do đó \(f(n)\) là số chẵn. Kết luận đúng với mọi đầu vào của hàm.

## 6. Tổ chức một bài chứng minh rõ ràng

Một bài chứng minh dễ kiểm tra thường có bốn phần:

1. **Phát biểu mục tiêu:** nêu chính xác điều cần chứng minh, gồm miền biến và điều kiện.
2. **Giả thiết:** ghi lại những điều được phép sử dụng.
3. **Lập luận:** khai triển định nghĩa, thực hiện các phép biến đổi và giải thích các bước cần thiết.
4. **Kết luận:** liên hệ kết quả vừa thu được với phát biểu ban đầu.

Có thể dùng mẫu sau cho một phát biểu kéo theo:

    Chứng minh: Với mọi x thuộc D, nếu P(x) thì Q(x).

    Lấy x thuộc D tùy ý.
    Giả sử P(x) đúng.
    Theo định nghĩa ..., ta có ...
    Từ giả thiết và phép biến đổi ..., suy ra Q(x).
    Vì x tùy ý, kết luận phát biểu đúng với mọi x thuộc D.

Không phải bài nào cũng cần viết đủ các câu theo mẫu, nhưng người đọc phải xác định được đâu là giả thiết, đâu là bước suy luận và đâu là kết luận.

### 6.1. Chọn đúng định nghĩa để bắt đầu

Một số từ khóa trong đề thường gợi ý định nghĩa cần dùng:

| Cụm từ trong đề | Hướng khai triển |
|---|---|
| Số chẵn | Viết \(n=2k\), \(k\in\mathbb{Z}\) |
| Số lẻ | Viết \(n=2k+1\), \(k\in\mathbb{Z}\) |
| Chia hết | Viết một số bằng tích của số kia với số nguyên |
| Thuộc giao hai tập | Viết đồng thời thuộc cả hai tập |
| Tập con | Lấy phần tử tùy ý của tập thứ nhất |
| Đơn ánh | Giả sử hai ảnh bằng nhau và chứng minh hai đầu vào bằng nhau |
| Phản xạ | Lấy phần tử tùy ý và chứng minh nó có quan hệ với chính nó |

Nếu định nghĩa chứa một lượng từ tồn tại, hãy giới thiệu nhân chứng và nêu miền của nhân chứng. Nếu định nghĩa chứa lượng từ với mọi, hãy lấy đối tượng tùy ý và giữ tính tùy ý trong toàn bộ lập luận.

### 6.2. Khi cần chia trường hợp

Chia trường hợp phù hợp khi miền được bao phủ bởi một số trường hợp đã xác định và mỗi trường hợp có thể được xử lý riêng. Ví dụ, một số nguyên bất kỳ là chẵn hoặc lẻ.

Để lập luận đầy đủ, cần chứng minh:

- Các trường hợp bao phủ mọi khả năng trong miền.
- Trong mỗi trường hợp, kết luận đều đúng.

Không được bỏ sót trường hợp hoặc giả định hai trường hợp loại trừ nhau nếu điều đó không đúng.

### 6.3. Dùng kết quả đã biết

Trong chứng minh, có thể dùng định nghĩa, tiên đề và định lý đã được chứng minh trước đó. Khi viện dẫn một kết quả, cần bảo đảm:

- Kết quả thực sự đã được thiết lập hoặc được phép dùng.
- Các giả thiết của kết quả được thỏa trong bài hiện tại.
- Kết luận được viện dẫn đúng với miền đang xét.

Nếu định lý chỉ đúng với số nguyên dương, không thể áp dụng cho mọi số nguyên mà không kiểm tra điều kiện.

## 7. Ứng dụng trong khoa học máy tính

### 7.1. Chứng minh một hàm xử lý dữ liệu thỏa đặc tả

Giả sử yêu cầu của hàm là: với danh sách số nguyên không rỗng, trả về một phần tử nhỏ nhất của danh sách.

Để chứng minh kết quả \(m\) là phần tử nhỏ nhất, cần xác lập hai thuộc tính:

\[
m\in A
\]

và

\[
\forall x\in A,\;m\leq x.
\]

Thuộc tính thứ nhất bảo đảm kết quả thực sự là phần tử trong danh sách. Thuộc tính thứ hai bảo đảm không có phần tử nào nhỏ hơn nó. Chỉ chứng minh một trong hai thuộc tính là chưa đủ.

Khi thiết kế thuật toán duyệt danh sách không rỗng, ta có thể khởi tạo giá trị nhỏ nhất bằng phần tử đầu tiên. Bất biến vòng lặp khi đó nói rằng sau khi xử lý \(i\) phần tử đầu tiên (với \(i\geq1\)), biến lưu giá trị nhỏ nhất trong đoạn đã xử lý. Bất biến được chứng minh bằng quy nạp theo số lần lặp; ở bước cập nhật, so sánh phần tử mới với giá trị nhỏ nhất hiện tại để duy trì tính chất.

### 7.2. Chứng minh điều kiện tiền đề và hậu điều kiện

Một chương trình hoặc hàm có thể được mô tả bằng:

- **Tiền điều kiện:** điều phải đúng trước khi thực thi.
- **Hậu điều kiện:** điều phải đúng sau khi thực thi nếu chương trình kết thúc theo giả định.

Để chứng minh tính đúng đắn một phần, ta giả sử tiền điều kiện đúng, rồi dùng các câu lệnh và quy tắc ngữ nghĩa của chúng để suy ra hậu điều kiện.

Ví dụ, hàm tăng một số nguyên:

    def increment(x):
        return x + 1

Nếu tiền điều kiện là \(x\in\mathbb{Z}\), hậu điều kiện cần chứng minh là kết quả \(r\) thuộc \(\mathbb{Z}\) và \(r>x\). Theo định nghĩa hàm, \(r=x+1\). Vì \(x\) nguyên nên \(x+1\) nguyên; đồng thời \(x+1>x\). Do đó hậu điều kiện được thỏa mãn.

Đây là một chứng minh trực tiếp: lấy tiền điều kiện, khai triển hành vi chương trình và suy ra hậu điều kiện.

### 7.3. Chứng minh bất biến vòng lặp

Một bất biến vòng lặp là mệnh đề phải được duy trì qua các lần lặp. Chứng minh bất biến thường có ba bước:

1. **Khởi tạo:** chứng minh bất biến đúng trước lần lặp đầu tiên.
2. **Duy trì:** giả sử bất biến đúng ở đầu một lần lặp và chứng minh nó vẫn đúng sau thân vòng lặp.
3. **Kết thúc:** kết hợp bất biến với điều kiện dừng để suy ra hậu điều kiện.

Hai bước đầu là những chứng minh trực tiếp từ trạng thái hiện tại và quy tắc cập nhật. Bước kết thúc kết nối thông tin đã được duy trì với kết quả cần chứng minh.

### 7.4. Kiểm thử và chứng minh

Kiểm thử chạy chương trình trên các đầu vào cụ thể. Nó có thể phát hiện lỗi và cung cấp bằng chứng rằng một số trường hợp hoạt động đúng. Chứng minh toán học lập luận trên toàn bộ miền đầu vào đã nêu và các giả định của mô hình.

Vì vậy, kiểm thử và chứng minh có vai trò bổ sung:

- Kiểm thử giúp phát hiện phản ví dụ thực tế, lỗi triển khai và sai lệch so với đặc tả.
- Chứng minh xác lập tính chất tổng quát nếu các giả thiết và lập luận đều hợp lệ.

Một bộ kiểm thử vượt qua không tự động chứng minh chương trình đúng với mọi đầu vào.

## 8. Những lỗi thường gặp khi chứng minh trực tiếp

- **Dùng điều cần chứng minh làm giả thiết:** đây là lập luận vòng quanh. Mỗi bước phải dựa trên giả thiết ban đầu hoặc kết quả đã được chứng minh.
- **Chỉ đưa ví dụ:** một vài trường hợp đúng không chứng minh phát biểu tổng quát trên miền vô hạn.
- **Bỏ qua miền của biến:** định nghĩa số chẵn, tính thứ tự hoặc tính đơn ánh phải được áp dụng trên đúng miền.
- **Không khai báo nhân chứng:** từ định nghĩa tồn tại cần nêu rõ số nguyên hoặc đối tượng nào được chọn.
- **Chọn phần tử có tính chất đặc biệt:** khi chứng minh với mọi, phần tử phải tùy ý trong miền.
- **Nhảy bước suy luận:** người đọc cần thấy vì sao biểu thức sau được suy ra từ biểu thức trước.
- **Chia trường hợp thiếu:** các trường hợp phải bao phủ toàn bộ miền đang xét.
- **Dùng định lý sai điều kiện:** luôn kiểm tra giả thiết của kết quả được viện dẫn.
- **Chứng minh chưa đủ đặc tả:** chẳng hạn chứng minh một kết quả là nhỏ nhất nhưng quên chứng minh nó thuộc tập đầu vào.

Một cách tự kiểm tra hữu ích là đọc lại chứng minh theo chiều từ đầu đến cuối và hỏi ở mỗi bước: “Thông tin này đến từ giả thiết, định nghĩa hay kết quả nào?”. Nếu không trả lời được, bước đó cần được giải thích hoặc thay thế.

## 9. Tự kiểm tra

1. Trong chứng minh trực tiếp \(P\rightarrow Q\), ta bắt đầu từ đâu và cần đạt đến điều gì?
2. Theo định nghĩa, một số nguyên chẵn có dạng nào?
3. Vì sao từ \(a=2m\), \(b=2n+1\) có thể kết luận \(a+b\) là số lẻ?
4. Muốn chứng minh \(A\cap B\subseteq A\), ta cần chọn phần tử từ tập nào?
5. Muốn chứng minh hàm \(f\) đơn ánh, cần bắt đầu từ giả thiết nào?
6. Vì sao kiểm tra một nghìn đầu vào không tự động chứng minh một hàm đúng với mọi đầu vào?
7. Ba bước chính để chứng minh bất biến vòng lặp là gì?

**Gợi ý trả lời:**

1. Giả sử giả thiết \(P\) đúng, rồi dùng định nghĩa và quy tắc suy luận để suy ra \(Q\).
2. \(n=2k\) với \(k\in\mathbb{Z}\).
3. Tổng bằng \(2m+2n+1=2(m+n)+1\), có dạng định nghĩa số lẻ.
4. Lấy \(x\) tùy ý thuộc \(A\cap B\), rồi dùng định nghĩa giao để suy ra \(x\in A\).
5. Giả sử \(f(x)=f(y)\) với \(x,y\) tùy ý trong miền xác định, rồi suy ra \(x=y\).
6. Vì vẫn có thể còn đầu vào chưa kiểm tra; chứng minh tổng quát phải bao phủ toàn bộ miền theo giả thiết.
7. Khởi tạo, duy trì và kết thúc.

## 10. Kết nối với các chủ đề tiếp theo

Chứng minh trực tiếp là nền tảng để học các phương pháp chứng minh khác, bởi mọi phương pháp đều cần xác định giả thiết, miền xét và kết luận. Việc khai triển định nghĩa giúp biến những khái niệm như số chẵn, chia hết, tập con hoặc đơn ánh thành các điều kiện cụ thể có thể suy luận.

Trong khoa học máy tính, cùng cách lập luận được dùng để chứng minh đặc tả hàm, tính chất cấu trúc dữ liệu, bất biến vòng lặp và hậu điều kiện. Khi gặp một yêu cầu chứng minh, hãy bắt đầu bằng việc viết rõ miền và giả thiết, chọn định nghĩa liên quan, rồi tạo một chuỗi suy luận có thể kiểm tra đến kết luận.
