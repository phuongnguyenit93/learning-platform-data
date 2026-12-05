# Nguyên lý quy nạp toán học và tập chỉ số áp dụng

Quy nạp toán học là phương pháp chứng minh một mệnh đề đúng cho mọi chỉ số trong một miền số nguyên có cấu trúc thích hợp. Phương pháp này thường được dùng để chứng minh công thức tổng, tính chất của dãy số, giới hạn vòng lặp và tính đúng đắn của thuật toán. Để áp dụng đúng, cần xác định rõ **tập chỉ số** mà mệnh đề đang nói đến, điểm bắt đầu của tập đó và bước chuyển quy nạp có thể đi đến những chỉ số nào.

Trong module COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS, quy nạp là công cụ để lập luận về các cấu trúc rời rạc và hành vi lặp. Một chứng minh quy nạp không chỉ có bước cơ sở và bước quy nạp; nó còn phải chứng minh đúng trên toàn bộ miền chỉ số được yêu cầu, kể cả các điểm bắt đầu và trường hợp biên.

## 1. Mệnh đề phụ thuộc vào chỉ số

Một bài toán quy nạp thường yêu cầu chứng minh mệnh đề \(P(n)\) đúng với mọi \(n\) thuộc một tập chỉ số. Ví dụ:

- \(P(n)\): tổng \(1+2+\cdots+n\) bằng \(n(n+1)/2\).
- \(P(n)\): một dãy được định nghĩa đệ quy thỏa mãn một công thức đóng.
- \(P(n)\): thuật toán xử lý đúng một mảng có \(n\) phần tử.
- \(P(n)\): vòng lặp đã duy trì một bất biến sau \(n\) lần lặp.

Điều quan trọng là viết rõ miền của \(n\). Hai phát biểu sau có điểm bắt đầu khác nhau:

\[
P(n)\text{ đúng với mọi }n\in\mathbb{N},\quad \mathbb{N}=\{0,1,2,\ldots\}
\]

và:

\[
P(n)\text{ đúng với mọi }n\in\mathbb{Z},\ n\ge1
\]

Một số tài liệu định nghĩa \(\mathbb{N}\) bắt đầu từ 1, trong khi tài liệu khác bao gồm 0. Vì quy ước có thể khác nhau, hãy nêu rõ tập chỉ số thay vì chỉ viết “với mọi số tự nhiên”.

Ví dụ, công thức:

\[
1+2+\cdots+n=\frac{n(n+1)}{2}
\]

có thể được phát biểu cho \(n\ge1\). Nếu mở rộng tổng rỗng bằng 0, ta cũng có thể phát biểu cho \(n\ge0\), với tổng từ 1 đến 0 được hiểu là 0. Cách chọn miền quyết định bước cơ sở phải chứng minh.

## 2. Nguyên lý quy nạp toán học cơ bản

Cho \(n_0\in\mathbb{Z}\). Nếu thỏa mãn cả hai điều kiện:

1. **Cơ sở:** \(P(n_0)\) đúng.
2. **Bước quy nạp:** với mọi số nguyên \(k\ge n_0\), nếu \(P(k)\) đúng thì \(P(k+1)\) cũng đúng.

thì:

\[
P(n)\text{ đúng với mọi }n\in\mathbb{Z},\ n\ge n_0.
\]

Có thể viết điều kiện thứ hai dưới dạng:

\[
\forall k\ge n_0,\quad P(k)\rightarrow P(k+1)
\]

Tập chỉ số được chứng minh là:

\[
S=\{n_0,n_0+1,n_0+2,\ldots\}
\]

Cơ sở xác lập mệnh đề tại phần tử đầu tiên. Bước quy nạp bảo đảm tính đúng được truyền từ một chỉ số sang chỉ số kế tiếp. Kết hợp hai điều kiện, ta lần lượt có \(P(n_0)\), \(P(n_0+1)\), \(P(n_0+2)\), và tiếp tục cho mọi chỉ số trong \(S\).

### 2.1. Vì sao phải chứng minh cả hai phần?

Nếu chỉ chứng minh bước quy nạp, ta mới chứng minh rằng tính đúng được truyền từ \(k\) sang \(k+1\). Ta chưa biết có điểm bắt đầu nào đúng để quá trình truyền đó khởi động.

Nếu chỉ chứng minh cơ sở, ta mới biết mệnh đề đúng tại một chỉ số. Điều đó không bảo đảm mệnh đề đúng ở các chỉ số tiếp theo.

Ví dụ, xét mệnh đề sai \(P(n)\): “\(n\) là số chẵn” với mọi \(n\ge0\). Cơ sở \(P(0)\) đúng, nhưng bước \(P(k)\rightarrow P(k+1)\) không đúng: từ \(k\) chẵn không suy ra \(k+1\) chẵn. Do đó không thể áp dụng nguyên lý quy nạp để kết luận mọi số không âm đều chẵn.

Một ví dụ khác cho thấy bước quy nạp có thể đúng nhưng cơ sở sai. Đặt \(P(n)\) là “\(n+1=0\)” trên các số nguyên không âm. Với mọi \(k\ge0\), \(P(k)\) sai, nên kéo theo \(P(k)\rightarrow P(k+1)\) đúng một cách rỗng vì tiền đề sai. Tuy nhiên, cơ sở \(P(0)\) cũng sai. Vì vậy, bước quy nạp đúng mà không có cơ sở đúng vẫn không chứng minh được mệnh đề cho miền chỉ số.

## 3. Cách tổ chức một chứng minh quy nạp

Một chứng minh quy nạp nên trình bày theo trình tự:

1. Phát biểu \(P(n)\) và tập chỉ số \(S\).
2. Chứng minh cơ sở tại chỉ số đầu tiên.
3. Giả sử \(P(k)\) đúng với một chỉ số tùy ý trong miền cho phép.
4. Từ giả thiết quy nạp, suy ra \(P(k+1)\).
5. Kết luận \(P(n)\) đúng với mọi chỉ số trong \(S\).

Giả sử \(P(k)\) đúng trong bước quy nạp không có nghĩa là ta đã giả định kết luận cần chứng minh cho mọi \(n\). Ta chỉ tạm giả sử mệnh đề đúng tại một chỉ số tùy ý \(k\), rồi chứng minh nó kéo theo trường hợp kế tiếp. Đây là một bước suy luận có điều kiện, không phải lập luận vòng tròn.

Trong phần chứng minh bước quy nạp, cần dùng đúng giả thiết \(P(k)\), cùng các định nghĩa và kết quả đã biết. Không được tự ý dùng \(P(k+1)\) khi đó chính là mục tiêu của bước đang chứng minh.

## 4. Ví dụ đầy đủ: công thức tổng các số nguyên dương đầu tiên

**Mệnh đề.** Với mọi số nguyên \(n\ge1\):

\[
1+2+\cdots+n=\frac{n(n+1)}{2}
\]

Đặt:

\[
P(n):\quad \sum_{i=1}^{n}i=\frac{n(n+1)}{2}
\]

**Cơ sở quy nạp.** Với \(n=1\):

\[
\sum_{i=1}^{1}i=1
\]

và:

\[
\frac{1(1+1)}{2}=1
\]

Hai vế bằng nhau, nên \(P(1)\) đúng.

**Bước quy nạp.** Giả sử \(P(k)\) đúng với một số nguyên tùy ý \(k\ge1\), tức là:

\[
\sum_{i=1}^{k}i=\frac{k(k+1)}{2}
\]

Ta cần chứng minh \(P(k+1)\):

\[
\begin{aligned}
\sum_{i=1}^{k+1}i
&=\sum_{i=1}^{k}i+(k+1)\\
&=\frac{k(k+1)}{2}+(k+1)\\
&=\frac{(k+1)(k+2)}{2}
\end{aligned}
\]

Đây chính là công thức cần chứng minh khi thay \(n=k+1\). Do đó \(P(k)\rightarrow P(k+1)\) đúng với mọi \(k\ge1\).

Theo nguyên lý quy nạp, công thức đúng với mọi số nguyên \(n\ge1\).

**Những điểm cần kiểm tra trong ví dụ:**

- Tập chỉ số là \(\{1,2,3,\ldots\}\), nên cơ sở là \(n=1\).
- Giả thiết quy nạp được viết chính xác cho \(k\).
- Khi chuyển sang \(k+1\), tổng mới phải thêm đúng một số là \(k+1\).
- Biểu thức cuối phải trùng với công thức ban đầu tại \(n=k+1\).

Nếu định nghĩa tổng rỗng bằng 0 và muốn miền bắt đầu từ \(n=0\), có thể dùng cơ sở \(P(0)\). Khi đó bước quy nạp phải được chứng minh cho mọi \(k\ge0\). Cả hai cách đều hợp lệ nếu phát biểu và chứng minh dùng cùng một miền.

## 5. Quy nạp trên một khoảng chỉ số hữu hạn

Quy nạp cũng áp dụng cho một đoạn hữu hạn:

\[
S=\{a,a+1,\ldots,b\}
\]

với \(a\le b\). Để chứng minh \(P(n)\) đúng cho mọi \(n\in S\), ta cần:

1. Chứng minh \(P(a)\).
2. Chứng minh \(P(k)\rightarrow P(k+1)\) với mọi \(k\) thỏa \(a\le k<b\).

Không cần chứng minh bước chuyển tại \(k=b\), vì \(b+1\) nằm ngoài tập chỉ số cần xét.

Ví dụ, muốn chứng minh một thuộc tính đúng với mọi độ dài mảng từ 0 đến 100, ta chứng minh cơ sở tại 0 và bước chuyển từ \(k\) sang \(k+1\) cho \(0\le k<100\). Việc phát biểu rõ cận trên tránh phải chứng minh một trường hợp không thuộc yêu cầu.

Nếu \(a=b\), tập chỉ số chỉ có một phần tử. Khi đó chỉ cần chứng minh \(P(a)\); không có bước chuyển nào cần thực hiện.

## 6. Khi tập chỉ số không bắt đầu từ 0 hoặc 1

Nguyên lý quy nạp không bắt buộc điểm bắt đầu là 0 hay 1. Nếu bài toán yêu cầu \(P(n)\) đúng với mọi \(n\ge n_0\), ta chọn cơ sở đúng tại \(n_0\).

Ví dụ, xét bất đẳng thức:

\[
2^n\ge n+1
\]

với \(n\ge0\).

- Cơ sở \(n=0\): \(2^0=1\ge1\).
- Giả sử \(2^k\ge k+1\) với \(k\ge0\).
- Khi đó:

\[
2^{k+1}=2\cdot2^k
\ge2(k+1)
\ge k+2
\]

vì \(k\ge0\).

Vậy bất đẳng thức đúng với mọi \(n\ge0\).

Nếu bài toán chỉ yêu cầu \(n\ge3\), ta có thể chọn cơ sở \(n=3\) và chứng minh bước chuyển cho \(k\ge3\). Không cần chứng minh các trường hợp 0, 1 hoặc 2 nếu chúng nằm ngoài miền yêu cầu và không được dùng trong lập luận.

## 7. Bước nhảy lớn hơn một đơn vị

Không phải mọi chứng minh đều truyền tính chất từ \(k\) sang \(k+1\). Có thể gặp bước nhảy:

\[
P(k)\rightarrow P(k+d)
\]

với \(d>1\). Nếu chỉ có bước nhảy này, một cơ sở duy nhất thường chỉ bao phủ một lớp dư theo modulo \(d\).

Ví dụ, nếu chứng minh được:

\[
P(k)\rightarrow P(k+2)
\]

thì từ \(P(0)\) ta suy ra \(P(2),P(4),P(6),\ldots\), tức các chỉ số chẵn. Ta không thể suy ra \(P(1),P(3),P(5),\ldots\) nếu chưa có cơ sở cho lớp chỉ số lẻ.

Để chứng minh \(P(n)\) với mọi \(n\ge0\) bằng bước nhảy 2, có thể dùng hai cơ sở:

- \(P(0)\) để bao phủ các chỉ số chẵn.
- \(P(1)\) để bao phủ các chỉ số lẻ.

Sau đó chứng minh bước chuyển \(P(k)\rightarrow P(k+2)\) cho mọi \(k\ge0\). Hai dãy chỉ số bắt đầu từ 0 và 1 bao phủ toàn bộ các số nguyên không âm.

Tổng quát, với bước nhảy \(d\), nếu muốn bao phủ mọi số nguyên \(n\ge n_0\), ta thường cần chứng minh các trường hợp cơ sở:

\[
P(n_0),P(n_0+1),\ldots,P(n_0+d-1)
\]

và bước chuyển \(P(k)\rightarrow P(k+d)\) cho mọi \(k\ge n_0\). Mỗi cơ sở bao phủ một lớp dư khác nhau modulo \(d\).

Nếu tập chỉ số vốn chỉ gồm các bội của \(d\), chẳng hạn \(S=\{0,d,2d,\ldots\}\), chỉ cần một cơ sở và bước chuyển phù hợp trên chính tập đó. Có thể đặt \(m=n/d\) rồi quy nạp theo \(m\).

## 8. Quy nạp mạnh

Trong quy nạp cơ bản, bước chuyển chỉ giả sử \(P(k)\) để chứng minh \(P(k+1)\). Trong **quy nạp mạnh**, ta được giả sử tất cả trường hợp trước đó đều đúng.

Cho miền chỉ số \(n\ge n_0\). Một dạng quy nạp mạnh thường dùng yêu cầu:

1. Chứng minh các trường hợp cơ sở cần thiết. Nếu đã chứng minh các chỉ số từ \(n_0\) đến \(n_0+r-1\), đây là khối cơ sở gồm \(r\) trường hợp.
2. Với mỗi \(k\ge n_0+r-1\), giả sử \(P(j)\) đúng với mọi \(j\) từ \(n_0\) đến \(k\), rồi chứng minh \(P(k+1)\).

Khi đó \(P(n)\) đúng với mọi \(n\ge n_0\).

Dạng giả thiết quy nạp mạnh là:

\[
P(n_0)\land P(n_0+1)\land\cdots\land P(k)
\]

để chứng minh \(P(k+1)\).

Quy nạp mạnh hữu ích khi trường hợp hiện tại phụ thuộc vào nhiều chỉ số nhỏ hơn, không chỉ chỉ số ngay trước nó. Ví dụ, một thuật toán đệ quy có thể giải bài toán kích thước \(n\) bằng cách gọi các bài toán kích thước \(n-2\), \(n-3\) hoặc nhỏ hơn.

### 8.1. Ví dụ: biểu diễn số nguyên từ 12 trở lên bằng 4 và 5

**Mệnh đề.** Mọi số nguyên \(n\ge12\) có thể viết dưới dạng:

\[
n=4a+5b
\]

với \(a,b\) là các số nguyên không âm.

**Cơ sở.** Ta kiểm tra bốn giá trị đầu:

\[
\begin{aligned}
12&=4\cdot3+5\cdot0\\
13&=4\cdot2+5\cdot1\\
14&=4\cdot1+5\cdot2\\
15&=4\cdot0+5\cdot3
\end{aligned}
\]

Cả bốn số đều có biểu diễn cần thiết.

**Bước quy nạp mạnh.** Giả sử với một \(k\ge15\), mọi số nguyên \(j\) thỏa \(12\le j\le k\) đều có biểu diễn dạng \(4a+5b\). Ta cần chứng minh \(k+1\) cũng có biểu diễn.

Vì \(k\ge15\), ta có:

\[
12\le k-3\le k
\]

Theo giả thiết quy nạp mạnh, tồn tại \(a,b\ge0\) sao cho:

\[
k-3=4a+5b
\]

Do đó:

\[
k+1=(k-3)+4=4(a+1)+5b
\]

Vì \(a+1\) và \(b\) vẫn là các số nguyên không âm, \(k+1\) có biểu diễn mong muốn.

Theo quy nạp mạnh, mệnh đề đúng với mọi số nguyên \(n\ge12\).

Ví dụ này cần bốn trường hợp cơ sở vì phép xây dựng sử dụng \(k-3\). Nếu chỉ bắt đầu với \(P(12)\), bước chứng minh sẽ không có đủ căn cứ cho các chỉ số 13, 14 và 15.

## 9. Tập chỉ số và dạng truy hồi của dãy

Khi một dãy được định nghĩa bằng truy hồi, số lượng giá trị ban đầu phụ thuộc vào số phần tử trước đó được dùng để xác định phần tử tiếp theo.

Ví dụ, dãy Fibonacci được định nghĩa:

\[
F_0=0,\qquad F_1=1
\]

và:

\[
F_{n+2}=F_{n+1}+F_n,\quad n\ge0
\]

Muốn chứng minh một tính chất \(P(n)\) của mọi số hạng, thường cần hai cơ sở \(P(0)\), \(P(1)\), rồi bước quy nạp từ hai chỉ số liên tiếp để chứng minh \(P(n+2)\). Một cơ sở duy nhất không đủ vì công thức truy hồi cần hai giá trị trước.

Tổng quát, nếu truy hồi bậc \(r\) phụ thuộc vào \(r\) giá trị liên tiếp ngay trước đó, ta thường phải cung cấp \(r\) giá trị ban đầu và chứng minh bước quy nạp bắt đầu từ chỉ số đủ lớn để mọi chỉ số được tham chiếu đều nằm trong miền đã có. Nếu truy hồi bỏ qua một số chỉ số, cần kiểm tra thêm các lớp dư mà quy tắc đó tạo ra; số giá trị ban đầu không thể chỉ suy ra từ số hạng xuất hiện trong công thức.

Đây là lý do cần đọc kỹ chỉ số trong công thức truy hồi trước khi chọn cơ sở. Số cơ sở không phải lúc nào cũng bằng một.

## 10. Tập chỉ số là các số nguyên âm hoặc toàn bộ số nguyên

Nguyên lý quy nạp cơ bản được phát biểu trên một dãy chỉ số tăng từ \(n_0\). Nếu bài toán yêu cầu chứng minh cho các số nguyên âm, có thể đổi biến để đưa về số nguyên không âm.

Ví dụ, để chứng minh một tính chất \(P(n)\) đúng với mọi \(n\le0\), đặt \(m=-n\). Khi đó \(m\ge0\), và ta chứng minh mệnh đề tương ứng \(P(-m)\) bằng quy nạp theo \(m\).

Nếu cần chứng minh cho mọi số nguyên \(n\in\mathbb{Z}\), một cách tổ chức là:

- Chứng minh \(P(0)\).
- Chứng minh bước tiến: với mọi \(k\ge0\), \(P(k)\rightarrow P(k+1)\).
- Chứng minh bước lùi: với mọi \(k\le0\), \(P(k)\rightarrow P(k-1)\).

Khi đó, bước tiến bao phủ các số nguyên không âm và bước lùi bao phủ các số nguyên không dương. Cách làm này cần hai hướng suy luận vì một bước tiến từ 0 không thể tự bao phủ các chỉ số âm.

Không nên áp dụng máy móc nguyên lý quy nạp trên \(\mathbb{N}\) cho toàn bộ \(\mathbb{Z}\) mà không xác định cách đi qua các chỉ số âm.

## 11. Nguyên lý quy nạp và tính chất thứ tự tốt

Một nền tảng của quy nạp là tính chất thứ tự tốt của các số nguyên không âm: mọi tập con không rỗng của \(\mathbb{N}\) đều có phần tử nhỏ nhất.

Có thể hiểu quy nạp bằng lập luận phản chứng dựa trên tính chất này. Giả sử \(P(n_0)\) đúng và bước quy nạp hợp lệ, nhưng vẫn tồn tại một chỉ số \(n\ge n_0\) mà \(P(n)\) sai. Xét tập các chỉ số sai:

\[
B=\{n\ge n_0\mid P(n)\text{ sai}\}
\]

Tập \(\{n-n_0\mid n\in B\}\) là tập con không rỗng của \(\mathbb{N}\), nên có phần tử nhỏ nhất; do đó \(B\) có phần tử nhỏ nhất \(m\). Vì \(P(n_0)\) đúng nên \(m>n_0\). Do \(m\) là phần tử sai nhỏ nhất, \(P(m-1)\) phải đúng. Bước quy nạp suy ra \(P(m)\) đúng, mâu thuẫn với \(m\in B\). Vì vậy không tồn tại chỉ số sai.

Lập luận này giải thích vì sao việc kiểm tra cơ sở và bước kế tiếp đủ để chứng minh trên toàn bộ dãy chỉ số liên tiếp. Nếu tập chỉ số không có cấu trúc thứ tự phù hợp hoặc bước chuyển không bao phủ nó, lập luận phần tử sai nhỏ nhất có thể không áp dụng được.

## 12. Quy nạp trên cấu trúc và đối tượng không phải số

Ý tưởng quy nạp không chỉ áp dụng cho số nguyên. Với một cấu trúc được xây dựng đệ quy, ta có thể chứng minh tính chất theo cách cấu trúc được tạo ra. Phương pháp này gọi là **quy nạp cấu trúc**.

Ví dụ, một cây nhị phân có thể được định nghĩa đệ quy:

- Cây rỗng là một cây.
- Nếu \(L\) và \(R\) là hai cây, thì nút mới kết hợp với \(L\) và \(R\) tạo thành một cây.

Để chứng minh một tính chất cho mọi cây nhị phân:

1. Chứng minh tính chất đúng với cây rỗng hoặc các cấu trúc cơ sở được định nghĩa.
2. Giả sử tính chất đúng với hai cây con \(L\) và \(R\).
3. Chứng minh tính chất đúng với cây mới tạo từ một nút cùng hai cây con đó.

Đây là phiên bản quy nạp theo cách sinh cấu trúc. Tập chỉ số ở đây là tập các cây được tạo bởi quy tắc đệ quy, không phải một đoạn số nguyên liên tiếp. Nghĩa vụ cơ sở và bước xây dựng phải khớp với chính định nghĩa cấu trúc.

## 13. Lỗi thường gặp khi chọn tập chỉ số và cơ sở

1. **Không nêu điểm bắt đầu:** viết “với mọi \(n\)” mà không xác định \(n\) thuộc \(\mathbb{N}\), \(\mathbb{Z}\) hay một đoạn hữu hạn.
2. **Chọn cơ sở sai:** chứng minh tại \(n=1\) trong khi miền yêu cầu bắt đầu từ \(n=0\), hoặc ngược lại.
3. **Thiếu cơ sở cho bước nhảy:** dùng bước \(k\rightarrow k+2\) nhưng chỉ chứng minh một giá trị ban đầu.
4. **Bước quy nạp không đúng miền:** chứng minh cho một vài \(k\) cụ thể thay vì mọi \(k\) thuộc miền cần thiết.
5. **Bước quy nạp dùng mục tiêu:** giả sử luôn \(P(k+1)\) để chứng minh \(P(k+1)\), khiến lập luận vòng tròn.
6. **Bỏ qua chỉ số của truy hồi:** dãy phụ thuộc hai hoặc nhiều giá trị trước nhưng chỉ có một cơ sở.
7. **Dùng quy nạp tiến cho miền âm:** không có lập luận bao phủ các chỉ số nhỏ hơn điểm bắt đầu.
8. **Quên cận trên trong đoạn hữu hạn:** cố chứng minh bước chuyển ra ngoài miền hoặc bỏ sót một trường hợp cuối.
9. **Nhầm kiểm tra nhiều ví dụ với chứng minh:** các giá trị đầu tiên đúng không thay thế cho bước quy nạp.

## 14. Quy trình chọn và kiểm tra miền quy nạp

Trước khi viết chứng minh, hãy thực hiện các bước sau:

1. **Ghi chính xác tập chỉ số:** ví dụ \(n\ge0\), \(n\ge1\), \(a\le n\le b\), các bội của 3 hoặc toàn bộ số nguyên.
2. **Xác định cách các chỉ số liên kết:** bước chuyển là \(+1\), \(+d\), phụ thuộc nhiều chỉ số trước hay theo quy tắc sinh cấu trúc.
3. **Chọn đủ cơ sở:** một cơ sở cho bước \(+1\); nhiều cơ sở nếu bước nhảy hoặc truy hồi yêu cầu.
4. **Phát biểu giả thiết quy nạp:** chỉ giả sử các trường hợp được phương pháp cho phép, như \(P(k)\) hoặc mọi \(P(j)\) từ đầu miền đến \(k\).
5. **Chứng minh bước chuyển trên đúng miền:** ghi rõ cận của \(k\), bảo đảm mọi chỉ số được dùng đều hợp lệ.
6. **Đối chiếu miền kết luận:** kiểm tra các cơ sở và các lớp chỉ số do bước chuyển tạo ra có bao phủ toàn bộ tập cần chứng minh.
7. **Kết luận chính xác:** nhắc lại mệnh đề và miền chỉ số đã được chứng minh.

Một bảng kiểm nhanh:

| Câu hỏi | Điều cần xác nhận |
|---|---|
| Tập chỉ số là gì? | Miền được viết rõ, gồm cận và quy ước bắt đầu |
| Cơ sở có đúng không? | Mọi chỉ số cơ sở cần thiết đều đã được kiểm tra |
| Bước quy nạp có đúng không? | Giả thiết tại chỉ số trước suy ra mục tiêu tại chỉ số sau |
| Bước có bao phủ miền không? | Không bỏ sót lớp dư hoặc chỉ số đầu/cuối |
| Truy hồi cần bao nhiêu giá trị ban đầu? | Số cơ sở đáp ứng đúng số phần tử phụ thuộc |
| Kết luận có đúng phạm vi không? | Không khẳng định rộng hơn miền đã chứng minh |

## Kết luận

Nguyên lý quy nạp toán học chứng minh một mệnh đề trên dãy chỉ số bắt đầu tại \(n_0\) bằng cách xác lập trường hợp cơ sở và chứng minh bước chuyển cho mọi chỉ số hợp lệ. Tập chỉ số quyết định điểm bắt đầu, cận trên, số lượng cơ sở và dạng bước quy nạp cần dùng.

Với bước nhảy lớn hơn một, cần bảo đảm mọi lớp chỉ số đều được bao phủ. Với truy hồi phụ thuộc nhiều giá trị trước, cần đủ các cơ sở hoặc dùng quy nạp mạnh. Với số nguyên âm hay cấu trúc đệ quy, phải chọn cách quy nạp phù hợp với miền và quy tắc tạo đối tượng. Xác định đúng miền trước khi chứng minh giúp tránh lỗi thiếu trường hợp và tạo lập luận đáng tin cậy cho công thức, dãy số và thuật toán.
