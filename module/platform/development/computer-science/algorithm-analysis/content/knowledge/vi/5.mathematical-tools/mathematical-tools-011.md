# Quy nạp thường, quy nạp mạnh và chọn giả thuyết đủ mạnh

Quy nạp toán học là phương pháp chứng minh một mệnh đề đúng với mọi số nguyên trong một miền bắt đầu từ một giá trị xác định. Trong phân tích thuật toán, quy nạp được dùng để chứng minh công thức, cận thời gian và bộ nhớ, tính đúng đắn của thuật toán đệ quy, cũng như các thuộc tính được duy trì khi kích thước bài toán tăng.

Có hai cách trình bày thường gặp là **quy nạp thường** và **quy nạp mạnh**. Hai phương pháp có sức chứng minh tương đương trên tập số nguyên không âm, nhưng cách giả thiết trong bước quy nạp khác nhau. Một kỹ năng quan trọng là chọn mệnh đề quy nạp đủ mạnh: nếu giả thuyết chỉ mô tả một phần thông tin cần thiết, bước quy nạp có thể không chứng minh được kết luận dù kết luận vẫn đúng.

Bài học thuộc module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, nơi người học phân tích tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất. Phạm vi học tập còn kết hợp cận dưới, độ khó tính toán, thuật toán song song, chi phí I/O và đo thực nghiệm. Quy nạp là công cụ nền tảng để lập luận về các thuộc tính này theo kích thước đầu vào.

## 1. Ý tưởng của quy nạp toán học

Giả sử cần chứng minh mệnh đề \(P(n)\) đúng với mọi số nguyên \(n\ge n_0\). Ý tưởng của quy nạp là chứng minh hai điều:

1. Mệnh đề đúng tại điểm bắt đầu \(n_0\).
2. Mỗi khi mệnh đề đúng tại một giá trị \(k\), nó cũng đúng tại giá trị kế tiếp \(k+1\).

Nếu hai điều này được chứng minh, ta suy ra \(P(n)\) đúng với mọi \(n\ge n_0\).

Có thể hình dung các mệnh đề như những mắt xích liên tiếp. Bước cơ sở xác nhận mắt xích đầu tiên; bước quy nạp cho biết mỗi mắt xích kéo theo mắt xích tiếp theo. Vì vậy, không có vị trí đầu tiên nào mà mệnh đề sai.

Điều quan trọng là quy nạp chứng minh một phát biểu có lượng từ “với mọi” trên một miền số nguyên. Nó không chỉ kiểm tra vài giá trị đầu. Việc thử nghiệm các trường hợp nhỏ có thể giúp tìm quy luật hoặc phát hiện phản ví dụ, nhưng không thay thế được chứng minh quy nạp.

## 2. Quy nạp thường

### 2.1. Cấu trúc chứng minh

Để chứng minh \(P(n)\) đúng với mọi \(n\ge n_0\), quy nạp thường gồm hai phần.

**Bước cơ sở (base case):**

Chứng minh:

\[
P(n_0).
\]

**Bước quy nạp (inductive step):**

Lấy một số nguyên \(k\ge n_0\) tùy ý. Giả sử \(P(k)\) đúng, rồi chứng minh:

\[
P(k)\Longrightarrow P(k+1).
\]

Giả thiết \(P(k)\) được gọi là **giả thuyết quy nạp**. Trong bước quy nạp, ta được phép sử dụng giả thuyết này để chứng minh trường hợp kế tiếp. Không được giả định ngay \(P(k+1)\), vì đó chính là điều cần chứng minh.

Khi cả hai phần hoàn tất, kết luận:

\[
\forall n\ge n_0,\quad P(n).
\]

### 2.2. Ví dụ: tổng các số nguyên dương đầu tiên

Chứng minh:

\[
1+2+\cdots+n=\frac{n(n+1)}{2},
\qquad n\ge1.
\]

Đặt:

\[
P(n):\quad \sum_{i=1}^{n}i=\frac{n(n+1)}{2}.
\]

**Bước cơ sở.** Với \(n=1\):

\[
1=\frac{1(1+1)}{2}=1.
\]

Vậy \(P(1)\) đúng.

**Bước quy nạp.** Giả sử \(P(k)\) đúng, tức là:

\[
1+2+\cdots+k=\frac{k(k+1)}{2}.
\]

Ta cần chứng minh công thức với \(k+1\):

\[
\begin{aligned}
1+2+\cdots+k+(k+1)
&=\frac{k(k+1)}{2}+(k+1)\\
&=\frac{(k+1)(k+2)}{2}.
\end{aligned}
\]

Đây chính là công thức cần có khi thay \(n=k+1\). Do đó \(P(k)\Rightarrow P(k+1)\).

Từ bước cơ sở và bước quy nạp, công thức đúng với mọi \(n\ge1\).

### 2.3. Ví dụ: tổng cấp số nhân

Chứng minh:

\[
1+2+4+\cdots+2^{n-1}=2^n-1,
\qquad n\ge1.
\]

Đặt \(P(n)\) là đẳng thức trên.

Với \(n=1\), vế trái bằng 1 và vế phải bằng \(2-1=1\), nên cơ sở đúng.

Giả sử:

\[
1+2+\cdots+2^{k-1}=2^k-1.
\]

Thêm số hạng kế tiếp \(2^k\) vào hai vế của tổng:

\[
1+2+\cdots+2^{k-1}+2^k
=(2^k-1)+2^k
=2^{k+1}-1.
\]

Vậy \(P(k+1)\) đúng. Đẳng thức được chứng minh.

### 2.4. Quy nạp với nhiều trường hợp cơ sở

Không phải lúc nào chỉ cần một trường hợp cơ sở. Nếu công thức hoặc thuật toán ở bước \(k+1\) phụ thuộc vào hai trường hợp trước đó, ta thường phải chứng minh hai trường hợp đầu.

Ví dụ, dãy Fibonacci có:

\[
F_0=0,\qquad F_1=1,\qquad
F_n=F_{n-1}+F_{n-2}\quad(n\ge2).
\]

Nếu chứng minh một thuộc tính của mọi \(F_n\), cần xử lý cả \(F_0\) và \(F_1\) trước khi dùng quan hệ truy hồi. Việc chỉ chứng minh một cơ sở rồi áp dụng bước \(k\to k+1\) không đủ nếu bước đó cần thông tin ở \(k-1\).

Có thể dùng quy nạp thường với một mệnh đề được thiết kế để chứa thông tin của hai chỉ số liên tiếp. Đây là một cách làm quan trọng khi chọn giả thuyết đủ mạnh, được trình bày ở mục 5.

## 3. Quy nạp mạnh

### 3.1. Cấu trúc chứng minh

Quy nạp mạnh cũng chứng minh \(P(n)\) trên các số nguyên từ \(n_0\) trở đi. Khác biệt nằm ở giả thuyết quy nạp.

**Bước cơ sở:** chứng minh các trường hợp đầu cần thiết, bắt đầu từ \(P(n_0)\).

**Bước quy nạp mạnh:** lấy \(k\ge n_0\), giả sử tất cả các mệnh đề trước hoặc bằng \(k\) đều đúng:

\[
P(n_0),P(n_0+1),\ldots,P(k).
\]

Dùng toàn bộ các giả thiết đó để chứng minh \(P(k+1)\).

Nói cách khác, quy nạp mạnh cho phép sử dụng mọi trường hợp nhỏ hơn trường hợp đang chứng minh, thay vì chỉ sử dụng trường hợp ngay trước nó.

### 3.2. Ví dụ: mọi số nguyên lớn hơn 1 đều có thừa số nguyên tố

Ta chứng minh rằng mọi số nguyên \(n>1\) đều là số nguyên tố hoặc có thể viết thành tích các số nguyên tố.

Đặt \(P(n)\) là phát biểu: “\(n\) là số nguyên tố hoặc \(n\) có một phân tích thành tích các số nguyên tố”.

**Bước cơ sở.** Với \(n=2\), số 2 là số nguyên tố, nên \(P(2)\) đúng.

**Bước quy nạp mạnh.** Giả sử \(P(j)\) đúng với mọi số nguyên \(j\) thỏa \(2\le j\le k\). Xét \(k+1\).

- Nếu \(k+1\) là số nguyên tố, kết luận đúng ngay.
- Nếu \(k+1\) không phải số nguyên tố, theo định nghĩa số hợp, tồn tại hai số nguyên \(a,b\) sao cho:
  \[
  k+1=ab,\qquad 1<a<k+1,\quad 1<b<k+1.
  \]
  Vì \(a,b\) đều nằm trong khoảng từ 2 đến \(k\), giả thuyết quy nạp mạnh cho biết mỗi số có thể được phân tích thành tích các số nguyên tố. Thay các phân tích đó vào \(ab\), ta thu được phân tích của \(k+1\) thành tích các số nguyên tố.

Vậy \(P(k+1)\) đúng. Theo quy nạp mạnh, mọi số nguyên lớn hơn 1 đều có phân tích thành tích các số nguyên tố.

Điểm mấu chốt là hai thừa số \(a,b\) có thể nhỏ hơn \(k\) nhiều đơn vị. Giả thiết chỉ biết \(P(k)\) không cung cấp trực tiếp thông tin về \(P(a)\) và \(P(b)\). Quy nạp mạnh phù hợp vì nó cho phép sử dụng tất cả các trường hợp nhỏ hơn.

### 3.3. Ví dụ: chứng minh tính đúng đắn của Merge Sort

Merge Sort chia một mảng thành hai nửa, sắp xếp đệ quy từng nửa rồi trộn hai nửa đã sắp xếp.

Ta cần chứng minh mệnh đề:

\[
P(n):\quad
\text{MergeSort sắp xếp đúng mọi mảng có }n\text{ phần tử.}
\]

Ở đây “sắp xếp đúng” có hai yêu cầu:

1. Kết quả có thứ tự không giảm.
2. Kết quả chứa đúng các phần tử ban đầu, kể cả số lần xuất hiện của từng giá trị.

**Bước cơ sở.** Mảng có 0 hoặc 1 phần tử đã được sắp xếp và không thay đổi tập phần tử. Vì vậy \(P(0)\) và \(P(1)\) đúng.

**Bước quy nạp mạnh.** Giả sử \(P(j)\) đúng với mọi \(0\le j<n\). Xét mảng có \(n\ge2\) phần tử.

Merge Sort chia mảng thành hai mảng con có kích thước nhỏ hơn \(n\). Theo giả thuyết quy nạp mạnh, hai lời gọi đệ quy sắp xếp đúng hai mảng con. Bước trộn hai dãy đã sắp xếp tạo ra một dãy có thứ tự không giảm và giữ nguyên toàn bộ phần tử của cả hai dãy. Do đó, kết quả là một hoán vị của mảng ban đầu và được sắp xếp đúng.

Suy ra \(P(n)\) đúng. Theo quy nạp mạnh, Merge Sort đúng với mọi kích thước mảng không âm.

Ví dụ này cho thấy quy nạp mạnh tự nhiên đối với thuật toán đệ quy có các bài toán con nhỏ hơn nhưng kích thước không nhất thiết là \(n-1\). Mỗi lời gọi chỉ cần giảm kích thước; giả thuyết mạnh bao phủ mọi kích thước nhỏ hơn.

## 4. Quan hệ giữa quy nạp thường và quy nạp mạnh

Quy nạp thường và quy nạp mạnh có cùng sức chứng minh đối với các mệnh đề trên một miền số nguyên bắt đầu từ \(n_0\). Quy nạp mạnh không chứng minh được một lớp mệnh đề mà quy nạp thường không thể chứng minh; nó chỉ tổ chức giả thiết theo cách thuận tiện hơn.

Có thể chuyển quy nạp mạnh thành quy nạp thường bằng cách định nghĩa một mệnh đề tích lũy:

\[
Q(k):\quad P(n_0)\land P(n_0+1)\land\cdots\land P(k).
\]

Bước cơ sở là \(Q(n_0)\), tương ứng với \(P(n_0)\).

Giả sử \(Q(k)\) đúng. Điều này có nghĩa mọi mệnh đề từ \(P(n_0)\) đến \(P(k)\) đều đúng. Nếu bước quy nạp mạnh cho biết các mệnh đề đó kéo theo \(P(k+1)\), ta suy ra:

\[
Q(k+1)=Q(k)\land P(k+1).
\]

Như vậy \(Q(k)\Rightarrow Q(k+1)\), và có thể áp dụng quy nạp thường cho \(Q\). Khi \(Q(k)\) đúng, riêng thành phần cuối cũng cho \(P(k)\).

Ngược lại, quy nạp thường là trường hợp đặc biệt của quy nạp mạnh: trong bước quy nạp mạnh, ta chỉ cần sử dụng giả thiết \(P(k)\) trong số các giả thiết \(P(n_0),\ldots,P(k)\).

### 4.1. Chọn phương pháp nào?

| Tình huống | Cách thường thuận tiện |
|---|---|
| Bước kế tiếp chỉ phụ thuộc trường hợp ngay trước | Quy nạp thường |
| Bước kế tiếp phụ thuộc nhiều trường hợp trước | Quy nạp mạnh hoặc mệnh đề ghép |
| Bài toán đệ quy chia thành các kích thước nhỏ hơn khác nhau | Quy nạp mạnh |
| Cần chứng minh công thức tổng hoặc bất đẳng thức tuần tự | Quy nạp thường |
| Cần phân tích một cấu trúc được xây từ các cấu trúc nhỏ hơn | Quy nạp mạnh hoặc quy nạp cấu trúc |

Không cần dùng quy nạp mạnh chỉ vì nó có vẻ tổng quát hơn. Hãy chọn cách làm cho giả thiết quy nạp khớp trực tiếp với những gì bước chứng minh cần sử dụng.

## 5. Chọn giả thuyết quy nạp đủ mạnh

Một trong những nguyên nhân phổ biến khiến chứng minh quy nạp bị bế tắc là mệnh đề được chọn quá yếu. Mệnh đề có thể đúng với mọi trường hợp, nhưng giả thiết của nó không cung cấp đủ thông tin để chứng minh trường hợp tiếp theo.

Cách khắc phục là **tăng cường mệnh đề**: bổ sung những thuộc tính liên quan mà ta có thể chứng minh đồng thời và cần dùng trong bước quy nạp.

### 5.1. Ví dụ: cận trên cho dãy Fibonacci

Xét dãy:

\[
F_0=0,\qquad F_1=1,\qquad
F_n=F_{n-1}+F_{n-2}.
\]

Ta muốn chứng minh:

\[
F_n\le 2^n,\qquad n\ge0.
\]

Nếu chỉ đặt \(P(n):F_n\le2^n\), bước quy nạp thường từ \(k\) sang \(k+1\) sẽ cần:

\[
F_{k+1}=F_k+F_{k-1}.
\]

Giả thiết \(P(k)\) chỉ cung cấp cận cho \(F_k\), chưa cung cấp cận cho \(F_{k-1}\). Vì vậy, phép chứng minh bị thiếu một thông tin.

Có hai cách xử lý.

**Cách 1 — Dùng quy nạp mạnh.**

Giả sử \(F_j\le2^j\) với mọi \(0\le j\le k\). Khi đó:

\[
\begin{aligned}
F_{k+1}
&=F_k+F_{k-1}\\
&\le2^k+2^{k-1}\\
&\le2^{k+1}.
\end{aligned}
\]

Các trường hợp cơ sở \(F_0=0\le1\) và \(F_1=1\le2\) đều đúng. Do đó cận được chứng minh.

**Cách 2 — Tăng cường mệnh đề để dùng quy nạp thường.**

Đặt:

\[
Q(k):\quad
F_k\le2^k
\quad\land\quad
F_{k-1}\le2^{k-1},
\qquad k\ge1.
\]

Với \(k=1\), ta có \(F_1=1\le2\) và \(F_0=0\le1\), nên \(Q(1)\) đúng.

Giả sử \(Q(k)\) đúng. Khi đó:

\[
F_{k+1}=F_k+F_{k-1}
\le2^k+2^{k-1}
\le2^{k+1}.
\]

Đồng thời, thành phần thứ hai của \(Q(k+1)\) chính là \(F_k\le2^k\), đã có từ giả thiết. Vì vậy \(Q(k+1)\) đúng.

Theo quy nạp thường, \(Q(k)\) đúng với mọi \(k\ge1\), suy ra \(F_n\le2^n\).

Hai cách đều hợp lệ. Cách thứ nhất mở rộng giả thiết cho tất cả trường hợp trước; cách thứ hai gộp thông tin cần thiết vào một mệnh đề duy nhất.

### 5.2. Ví dụ: chứng minh kết quả sắp xếp là hoán vị của đầu vào

Giả sử muốn chứng minh một thuật toán sắp xếp trả về một dãy tăng dần. Nếu mệnh đề chỉ nói “kết quả được sắp xếp”, nó không ngăn thuật toán trả về một dãy rỗng hoặc một dãy chỉ chứa một phần tử nhỏ nhất.

Đặc tả đúng phải có cả hai thuộc tính:

- Kết quả được sắp xếp.
- Kết quả là hoán vị của đầu vào, tức mỗi giá trị xuất hiện đúng số lần như ban đầu.

Khi chứng minh một thuật toán chia để trị, hai thuộc tính này cần được duy trì qua bước kết hợp. Việc thêm điều kiện hoán vị làm giả thuyết mạnh hơn, nhưng cũng làm kết luận đủ mạnh để chứng minh thuật toán giải đúng bài toán sắp xếp.

Đây là nguyên tắc tổng quát: **giả thuyết đủ mạnh phải bao gồm những thuộc tính trung gian cần thiết để suy ra toàn bộ hậu điều kiện**, không chỉ một phần dễ chứng minh.

### 5.3. Ví dụ: thêm một số hạng phụ vào cận truy hồi

Khi chứng minh cận cho một hệ thức truy hồi, giả thuyết có thể cần một số hạng phụ để hấp thụ chi phí phát sinh.

Xét truy hồi trên các lũy thừa của 2:

\[
T(1)=1,\qquad
T(n)=2T(n/2)+n,\quad n\ge2.
\]

Ta muốn chứng minh \(T(n)=O(n\log_2 n)\). Có thể đặt mệnh đề cụ thể:

\[
P(n):\quad T(n)\le2n\log_2 n,
\qquad n\ge2.
\]

Với \(n=2\), ta có \(T(2)=2T(1)+2=4\), đúng bằng \(2\cdot2\cdot1=4\).

Giả sử \(P(n/2)\) đúng, với \(n\ge4\) là lũy thừa của 2. Khi đó:

\[
\begin{aligned}
T(n)
&=2T(n/2)+n\\
&\le2\left(2\frac n2\log_2\frac n2\right)+n\\
&=2n(\log_2 n-1)+n\\
&=2n\log_2 n-n\\
&\le2n\log_2 n.
\end{aligned}
\]

Vậy cận được duy trì và \(T(n)=O(n\log n)\).

Trong những truy hồi khác, một giả thuyết chỉ có dạng \(T(n)\le c f(n)\) có thể chưa đủ do số hạng phụ hoặc hiệu ứng làm tròn. Khi đó có thể cần một cận mạnh hơn, chẳng hạn:

\[
T(n)\le c f(n)-d g(n)
\]

hoặc:

\[
T(n)\le c f(n)+d h(n),
\]

với các hằng số được chọn để bước quy nạp đóng lại. Việc thêm số hạng không phải thủ thuật tùy ý; phải chứng minh cận mới đúng ở cơ sở và được duy trì.

## 6. Quy nạp trong chứng minh tính đúng đắn của thuật toán

Quy nạp xuất hiện tự nhiên khi kích thước đầu vào giảm qua các lời gọi đệ quy hoặc khi thuật toán xây dựng kết quả từng phần.

### 6.1. Thuật toán đệ quy

Để chứng minh một thuật toán đệ quy đúng, thường thực hiện:

1. Xác định tham số đo kích thước bài toán.
2. Chọn mệnh đề \(P(n)\) mô tả kết quả đúng với mọi đầu vào có kích thước \(n\).
3. Chứng minh trường hợp cơ sở tương ứng với nhánh dừng của thuật toán.
4. Giả sử các lời gọi đệ quy trên bài toán nhỏ hơn trả kết quả đúng.
5. Chứng minh bước kết hợp biến các kết quả con thành kết quả đúng cho bài toán hiện tại.

Nếu lời gọi đệ quy có thể tạo ra nhiều kích thước con khác nhau, quy nạp mạnh thường thuận tiện. Cần xác nhận mỗi kích thước con thực sự nhỏ hơn kích thước hiện tại để giả thuyết áp dụng được.

### 6.2. Vòng lặp và quy nạp trên số lượt

Tính đúng đắn của vòng lặp thường được chứng minh bằng bất biến vòng lặp. Bản thân việc chứng minh bất biến cũng có cấu trúc quy nạp:

- Cơ sở: bất biến đúng trước lượt đầu.
- Bước quy nạp: nếu đúng trước một lượt, nó vẫn đúng sau lượt đó.
- Kết thúc: khi điều kiện lặp sai, bất biến cùng điều kiện dừng suy ra hậu điều kiện.

Có thể xem đây là quy nạp theo số lượt đã thực hiện. Tuy nhiên, cần phân biệt vai trò của bất biến với đại lượng biến thiên: bất biến chứng minh tính đúng đắn từng phần, còn đại lượng biến thiên giảm nghiêm ngặt được dùng để chứng minh vòng lặp dừng.

### 6.3. Cấu trúc dữ liệu đệ quy

Với cây, danh sách liên kết hoặc biểu thức đệ quy, quy nạp có thể được thực hiện trên cấu trúc:

- Cấu trúc rỗng là trường hợp cơ sở.
- Nếu thuộc tính đúng với các cấu trúc con, chứng minh thuộc tính đúng với cấu trúc được tạo từ chúng.

Đây là quy nạp cấu trúc. Nó có cùng tinh thần với quy nạp mạnh: chứng minh một đối tượng lớn từ những đối tượng nhỏ hơn đã được xử lý.

## 7. Quy nạp để chứng minh cận thời gian và bộ nhớ

Ngoài tính đúng đắn, quy nạp còn dùng để chứng minh một hàm là cận trên hoặc cận dưới của hệ thức truy hồi.

Quy trình cơ bản:

1. Đề xuất cận \(T(n)\le f(n)\) hoặc \(T(n)\ge f(n)\).
2. Kiểm tra các trường hợp cơ sở.
3. Thay giả thuyết quy nạp vào hệ thức truy hồi.
4. Biến đổi để thu được cận cần chứng minh.
5. Chọn hằng số đủ lớn hoặc bổ sung số hạng phụ nếu cần.

Ví dụ ở mục 5.3 đã chứng minh cận \(O(n\log n)\) cho một truy hồi chia đôi. Một chứng minh tương tự có thể dùng cho bộ nhớ đệ quy, số lần gọi hàm, số nút trong cây đệ quy hoặc tổng chi phí qua các mức.

Cần lưu ý rằng một cận trên không tự động là cận chặt. Chứng minh \(T(n)=O(n\log n)\) chưa đủ để kết luận \(T(n)=\Theta(n\log n)\); muốn có \(\Theta\), cần chứng minh thêm cận dưới \(\Omega(n\log n)\).

## 8. Chọn miền quy nạp và các trường hợp cơ sở

Một chứng minh đúng phải xác định rõ miền giá trị của tham số.

### 8.1. Bắt đầu từ giá trị phù hợp

Nếu đầu vào có kích thước tối thiểu là 0, mệnh đề có thể cần chứng minh từ \(n=0\). Nếu thuật toán chỉ nhận kích thước dương, có thể bắt đầu từ \(n=1\). Không nên tự ý bỏ qua trường hợp nhỏ vì đó có thể là đầu vào hợp lệ.

### 8.2. Nhiều trường hợp cơ sở

Nếu truy hồi phụ thuộc vào hai trường hợp trước, chứng minh hai cơ sở. Nếu thuật toán có nhiều nhánh dừng, mỗi nhánh cần được bao phủ bởi một trường hợp cơ sở thích hợp.

Ví dụ, với truy hồi:

\[
T(n)=T(n-1)+T(n-2)+1,
\]

cần xử lý ít nhất hai giá trị đầu trước khi áp dụng bước quy nạp cho \(n\ge2\).

### 8.3. Quy nạp trên các giá trị không liên tiếp

Một số thuật toán chỉ xử lý kích thước là lũy thừa của 2. Khi đó, có thể đặt \(n=2^k\) và quy nạp theo \(k\), thay vì quy nạp trực tiếp theo mọi số nguyên \(n\).

Tương tự, nếu tham số thay đổi theo bội của một hằng số hoặc theo một dãy tăng, hãy chọn chỉ số quy nạp sao cho bước chuyển phản ánh đúng cách thuật toán tiến triển.

## 9. Cách tránh các lỗi lập luận

### 9.1. Không kiểm tra bước cơ sở

Bước quy nạp có thể đúng nhưng mệnh đề vẫn sai nếu trường hợp bắt đầu không đúng. Luôn kiểm tra giá trị đầu tiên và mọi cơ sở cần thiết.

### 9.2. Dùng giả thuyết sai phạm vi

Trong quy nạp thường, chỉ được giả sử \(P(k)\) trong bước từ \(k\) sang \(k+1\). Trong quy nạp mạnh, được giả sử \(P(j)\) với mọi chỉ số trong miền đã nêu đến \(k\). Không được sử dụng một trường hợp lớn hơn \(k\) hoặc một kết luận chưa chứng minh.

### 9.3. Không chứng minh trường hợp kế tiếp

Việc kiểm tra \(P(k)\) đúng không chứng minh \(P(k+1)\). Phải viết rõ phép biến đổi từ giả thuyết quy nạp đến kết luận.

### 9.4. Giả thuyết quá yếu

Nếu công thức truy hồi cần hai giá trị trước mà giả thuyết chỉ cho một, hoặc bước kết hợp cần bảo toàn thêm một thuộc tính mà mệnh đề không nêu, hãy tăng cường mệnh đề hoặc dùng quy nạp mạnh.

### 9.5. Giả thuyết quá mạnh nhưng không đúng ở cơ sở

Bổ sung thuộc tính có thể giúp bước quy nạp, nhưng mệnh đề mới vẫn phải đúng ở mọi trường hợp cơ sở. Nếu không, cần điều chỉnh miền quy nạp hoặc chọn một thuộc tính mạnh khác.

### 9.6. Nhầm kết quả thử nghiệm với chứng minh

Kiểm tra nhiều giá trị nhỏ có thể phát hiện lỗi, nhưng không chứng minh một phát biểu đúng với mọi \(n\). Quy nạp phải lập luận cho một chỉ số \(k\) tùy ý trong miền, không chỉ cho một danh sách ví dụ.

### 9.7. Không xác định rõ biến quy nạp

Khi thuật toán có nhiều tham số như số phần tử, số đỉnh và độ sâu cây, cần chọn biến quy nạp phù hợp. Nếu chứng minh theo số phần tử nhưng lời gọi đệ quy chỉ giảm độ sâu, bước quy nạp có thể không khớp. Có thể cần dùng một đại lượng đo khác hoặc kết hợp nhiều tham số.

## 10. Mẫu viết chứng minh quy nạp

Có thể dùng mẫu sau để trình bày rõ ràng và dễ kiểm tra.

**Mệnh đề cần chứng minh**

\[
P(n):\quad \text{[phát biểu chính xác]}
\]

**Miền áp dụng:** \(n\ge n_0\), với \(n\) là số nguyên.

**Bước cơ sở:** Thay \(n=n_0\) vào \(P(n)\), tính hoặc lập luận để chứng minh mệnh đề đúng. Nếu cần nhiều cơ sở, liệt kê đầy đủ.

**Giả thuyết quy nạp:** Giả sử \(P(k)\) đúng với \(k\ge n_0\). Nếu dùng quy nạp mạnh, ghi rõ \(P(j)\) đúng với mọi \(n_0\le j\le k\).

**Bước quy nạp:** Dùng đúng các giả thiết đã nêu để chứng minh \(P(k+1)\). Giải thích từng bước biến đổi và chỉ ra nơi sử dụng giả thuyết.

**Kết luận:** Theo nguyên lý quy nạp tương ứng, \(P(n)\) đúng với mọi \(n\) trong miền đã xác định.

Với bài toán thuật toán, nên bổ sung:

- Tiền điều kiện và hậu điều kiện.
- Ý nghĩa của mệnh đề quy nạp đối với trạng thái hoặc kết quả thuật toán.
- Mối liên hệ giữa kích thước bài toán hiện tại và kích thước các bài toán con.
- Cơ sở dừng của thuật toán và lý do mỗi lời gọi tiến gần đến cơ sở.

## 11. Bài tập tự kiểm tra

1. Nêu hai nghĩa vụ chứng minh của quy nạp thường.
2. Trong quy nạp mạnh, giả thuyết quy nạp ở bước chứng minh \(P(k+1)\) gồm những mệnh đề nào?
3. Vì sao chứng minh tính chất của dãy Fibonacci thường cần hai trường hợp cơ sở?
4. Trong chứng minh mọi số nguyên lớn hơn 1 có phân tích thành tích số nguyên tố, vì sao quy nạp mạnh phù hợp?
5. Nếu bước quy nạp cần cả \(P(k)\) và \(P(k-1)\), có thể xử lý bằng cách nào?
6. Khi chứng minh Merge Sort đúng với mảng có \(n\) phần tử, vì sao giả thuyết về mọi kích thước nhỏ hơn \(n\) thuận tiện?
7. Một chứng minh đã có bước quy nạp đúng nhưng bỏ qua cơ sở. Có thể kết luận mệnh đề đúng với mọi \(n\) không?
8. Chứng minh cận trên \(O(f(n))\) cho một truy hồi có tự động chứng minh cận chặt \(\Theta(f(n))\) không?

**Đáp án gợi ý**

1. Chứng minh mệnh đề đúng ở cơ sở và chứng minh \(P(k)\Rightarrow P(k+1)\) với \(k\) tùy ý trong miền.
2. Giả sử \(P(n_0),P(n_0+1),\ldots,P(k)\) đều đúng, rồi dùng chúng để chứng minh \(P(k+1)\).
3. Vì công thức Fibonacci dùng hai giá trị trước đó, nên cần có đủ hai giá trị ban đầu để bắt đầu lập luận.
4. Một số hợp có thể tách thành hai thừa số bất kỳ nhỏ hơn nó, không nhất thiết là số ngay trước đó; giả thuyết mạnh cung cấp tính chất cho cả hai thừa số.
5. Dùng quy nạp mạnh hoặc tăng cường mệnh đề để chứa đồng thời thuộc tính của hai chỉ số liên tiếp.
6. Hai mảng con sau khi chia đều có kích thước nhỏ hơn \(n\), nên giả thuyết mạnh áp dụng cho cả hai lời gọi.
7. Không. Nếu cơ sở không đúng hoặc chưa được chứng minh, chuỗi suy luận không có điểm bắt đầu được xác nhận.
8. Không. Cận trên chỉ chứng minh \(T(n)=O(f(n))\); cần thêm cận dưới \(\Omega(f(n))\) để kết luận \(\Theta(f(n))\).

## 12. Ghi nhớ

Quy nạp thường sử dụng một giả thiết ở chỉ số hiện tại để chứng minh chỉ số kế tiếp. Quy nạp mạnh sử dụng tất cả các trường hợp nhỏ hơn hoặc bằng chỉ số hiện tại, nên phù hợp với truy hồi nhiều nhánh và thuật toán đệ quy chia bài toán thành các kích thước con khác nhau. Hai phương pháp tương đương về sức chứng minh, nhưng cách chọn giả thuyết ảnh hưởng lớn đến độ rõ ràng của lời giải.

Khi bước quy nạp không khép lại, hãy kiểm tra xem mệnh đề đã nêu có chứa đủ thông tin cần thiết chưa. Có thể chuyển sang quy nạp mạnh hoặc bổ sung thuộc tính trung gian để tạo một giả thuyết đủ mạnh. Sau đó, vẫn phải kiểm tra đầy đủ cơ sở, phạm vi giả thiết và bước suy ra trường hợp kế tiếp.
