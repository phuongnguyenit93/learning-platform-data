# Quan hệ truy hồi, điều kiện đầu và nghiệm

## 1. Mô tả một đại lượng thông qua những trường hợp nhỏ hơn

Giả sử một hệ thống có \(100\) bản ghi ở thời điểm ban đầu. Sau mỗi đợt, hệ thống thêm đúng \(20\) bản ghi. Gọi \(a_n\) là số bản ghi sau \(n\) đợt. Ta có thể mô tả quá trình bằng:

\[
a_0=100,
\qquad a_n=a_{n-1}+20\quad(n\ge1).
\]

Ta cũng có thể viết trực tiếp:

\[
a_n=100+20n\quad(n\ge0).
\]

Mô tả thứ nhất cho biết cách đi từ một trạng thái sang trạng thái tiếp theo. Mô tả thứ hai cho biết giá trị ở vị trí bất kỳ mà không cần ghi lại toàn bộ các bước trước. Cả hai biểu diễn cùng một dãy.

Trong khoa học máy tính, kiểu mô tả qua trường hợp nhỏ hơn xuất hiện khi đếm số cấu trúc, mô hình hóa trạng thái, phân tích thuật toán đệ quy và chứng minh tính đúng đắn. Để dùng nó chính xác, phải phân biệt ba thành phần: **quan hệ truy hồi**, **điều kiện đầu** và **nghiệm**.

## 2. Quan hệ truy hồi là gì?

### 2.1. Dãy số và chỉ số

Một dãy \((a_n)_{n\ge0}\) có thể xem là một hàm:

\[
a:\mathbb N_0\to S,
\]

với \(\mathbb N_0=\{0,1,2,\ldots\}\), còn \(S\) là miền giá trị, chẳng hạn số nguyên hoặc số thực. Ký hiệu \(a_n\) chỉ giá trị của dãy tại chỉ số \(n\).

Một **quan hệ truy hồi** liên hệ một số hạng với những số hạng khác của dãy, thường ở các chỉ số nhỏ hơn. Ví dụ:

\[
a_n=a_{n-1}+3\quad(n\ge1),
\]

\[
b_n=2b_{n-1}\quad(n\ge1),
\]

\[
c_n=c_{n-1}+c_{n-2}\quad(n\ge2).
\]

Quan hệ truy hồi mô tả một quy luật. Riêng quy luật đó chưa nhất thiết xác định được một dãy duy nhất.

### 2.2. Miền chỉ số là một phần của phát biểu

Công thức:

\[
a_n=a_{n-1}+3
\]

cần đi kèm miền áp dụng. Nếu dãy bắt đầu tại \(n=0\), quan hệ trên thường được áp dụng từ \(n=1\), vì khi \(n=0\) nó sẽ nhắc tới \(a_{-1}\), một giá trị chưa được định nghĩa.

Tương tự, quan hệ có \(a_{n-2}\) thường bắt đầu từ \(n=2\), trừ khi bài toán đã định nghĩa cả các chỉ số âm. Không được bỏ qua miền chỉ số rồi tự gán nghĩa cho những giá trị nằm ngoài miền của dãy.

### 2.3. Truy hồi không nhất thiết chỉ dùng số hạng liền trước

Ta có thể gặp:

\[
a_n=a_{n-2}+1,
\]

hoặc:

\[
T(n)=T\left(\left\lfloor\frac n2\right\rfloor\right)+1.
\]

Ở quan hệ thứ nhất, dãy tiến theo bước hai. Ở quan hệ thứ hai, đối số được thu nhỏ theo một tỉ lệ. Điều quan trọng là nêu rõ các giá trị nào được dùng và chúng có dẫn về các trường hợp đã biết hay không.

## 3. Điều kiện đầu chọn ra một dãy cụ thể

### 3.1. Cùng quy luật, nhiều dãy khác nhau

Xét quan hệ:

\[
a_n=a_{n-1}+3\quad(n\ge1).
\]

Nếu \(a_0=0\), ta có dãy:

\[
0,3,6,9,\ldots
\]

Nếu \(a_0=10\), ta có dãy:

\[
10,13,16,19,\ldots
\]

Cả hai đều thỏa quan hệ truy hồi. Điều kiện đầu phân biệt hai dãy này. Tổng quát, với \(a_0=c\):

\[
a_n=c+3n.
\]

Nếu chưa cho \(a_0\), nghiệm vẫn chứa một tham số tự do \(c\).

### 3.2. Bậc của truy hồi và số điều kiện đầu

Với dạng truy hồi theo các chỉ số liên tiếp:

\[
a_n=F(n,a_{n-1},a_{n-2},\ldots,a_{n-r}),
\]

người ta thường gọi \(r\) là bậc hoặc độ dài phụ thuộc của truy hồi, khi sự phụ thuộc vào số hạng cách \(r\) bước là thực sự có mặt. Một truy hồi bậc \(r\) theo dạng tường minh này thường cần \(r\) giá trị đầu liên tiếp để tính tiếp.

Ví dụ:

\[
a_n=a_{n-1}+a_{n-2}\quad(n\ge2)
\]

cần biết cả \(a_0\) lẫn \(a_1\). Biết riêng \(a_0=0\) chưa đủ, vì chọn \(a_1=1\) hoặc \(a_1=2\) cho hai dãy khác nhau.

Tuy nhiên, không nên biến nhận xét “cần \(r\) giá trị” thành quy tắc áp dụng cho mọi phương trình có chỉ số. Cấu trúc phương trình, miền giá trị, các điều kiện bổ sung và tính xác định của \(F\) đều quan trọng. Các kết luận đơn giản nhất áp dụng cho truy hồi tường minh, có giá trị xác định và sử dụng các chỉ số nhỏ hơn.

### 3.3. Ví dụ phụ thuộc vào tính chẵn lẻ

Xét:

\[
a_n=a_{n-2}\quad(n\ge2),\qquad a_0=0.
\]

Ta suy ra mọi số hạng có chỉ số chẵn đều bằng \(0\). Nhưng các số hạng có chỉ số lẻ phụ thuộc vào \(a_1\), một giá trị chưa được cho:

\[
a_{2k}=0,\qquad a_{2k+1}=a_1.
\]

Đây là cách nhìn rõ vì sao thiếu một điều kiện đầu có thể để lại cả một nhánh của dãy chưa được xác định.

## 4. Nghiệm của một bài toán truy hồi

### 4.1. Nghiệm là cả dãy, không chỉ một số

Một **nghiệm** của quan hệ truy hồi kèm điều kiện đầu là một dãy thỏa mãn:

1. Mọi điều kiện đầu đã cho.
2. Quan hệ truy hồi tại mọi chỉ số thuộc miền áp dụng.

Ví dụ, bài toán:

\[
a_0=2,\qquad a_n=3a_{n-1}\quad(n\ge1)
\]

có nghiệm:

\[
a_n=2\cdot3^n\quad(n\ge0).
\]

Giá trị \(a_4=162\) là một số hạng của nghiệm, không phải toàn bộ nghiệm.

### 4.2. Dạng truy hồi và công thức tường minh

Một nghiệm có thể được biểu diễn bằng bảng giá trị, một thuật toán tính hoặc một công thức tường minh. Công thức tường minh thường tính \(a_n\) trực tiếp từ \(n\) và các tham số đã biết, không còn tham chiếu các số hạng trước của chính dãy.

Ví dụ:

\[
a_0=c,\quad a_n=a_{n-1}+d
\quad\Longrightarrow\quad a_n=c+nd.
\]

Việc tìm công thức tường minh thường được gọi là giải truy hồi. Tuy nhiên, không phải mọi truy hồi đều có một công thức đơn giản bằng các phép toán quen thuộc. Một dãy vẫn có thể được xác định rõ và tính được dù chưa tìm ra dạng tường minh thuận tiện.

Ngoài ra, các mục tiêu khác nhau cần các kiểu nghiệm khác nhau:

- Muốn biết một giá trị cụ thể: tính các số hạng cần thiết có thể đủ.
- Muốn chứng minh một tính chất: quy nạp trực tiếp trên quan hệ có thể phù hợp.
- Muốn phân tích thuật toán: một chặn hoặc lớp tăng trưởng có thể đủ, dù chưa biết giá trị chính xác.

### 4.3. Nghiệm của quan hệ và nghiệm thỏa điều kiện đầu

Công thức \(a_n=C2^n\), với \(C\) là hằng số bất kỳ, đều thỏa:

\[
a_n=2a_{n-1}\quad(n\ge1).
\]

Khi thêm \(a_0=5\), chỉ còn \(C=5\). Do đó, một công thức có thể thỏa quy luật truy hồi nhưng vẫn không phải nghiệm của **bài toán đầy đủ** nếu không thỏa điều kiện đầu.

## 5. Vì sao có thể xác định duy nhất một dãy?

### 5.1. Các điều kiện đủ quen thuộc

Giả sử đã cho:

\[
a_0,a_1,\ldots,a_{r-1},
\]

và với mọi \(n\ge r\):

\[
a_n=F(n,a_{n-1},\ldots,a_{n-r}).
\]

Nếu \(F\) cho đúng một giá trị thuộc miền cần xét đối với mọi bộ dữ liệu xuất hiện trong quá trình tính, thì:

- **Tồn tại:** có thể lần lượt tạo \(a_r,a_{r+1},\ldots\).
- **Duy nhất:** không có hai dãy khác nhau cùng thỏa toàn bộ dữ liệu.

Điều kiện về miền giá trị cần được kiểm tra. Chẳng hạn, một công thức có phép chia cho số hạng trước có thể không dùng được nếu quá trình tính tạo ra mẫu số bằng \(0\).

### 5.2. Chứng minh tính duy nhất bằng quy nạp

Giả sử hai dãy \((a_n)\) và \((b_n)\) cùng thỏa điều kiện đầu và cùng quan hệ tường minh ở trên.

- Với \(0\le n<r\), hai dãy bằng nhau vì có cùng các giá trị đầu.
- Giả sử các giá trị cần dùng ở các chỉ số nhỏ hơn \(n\) đã bằng nhau. Khi tính số hạng thứ \(n\), hai dãy đưa cùng đối số vào cùng hàm \(F\), nên thu được cùng kết quả.

Theo quy nạp, \(a_n=b_n\) với mọi \(n\ge0\).

Lập luận này giải thích mối liên hệ giữa truy hồi và quy nạp: truy hồi tạo dữ liệu từ trường hợp nhỏ hơn, còn quy nạp chứng minh các khẳng định về toàn bộ dữ liệu đó.

### 5.3. Không phải phương trình nào cũng cho tồn tại và duy nhất

Xét ba tình huống:

| Dữ liệu | Vấn đề |
|---|---|
| \(a_n=a_{n-1}+1\) nhưng không cho giá trị đầu | Có nhiều nghiệm |
| \(a_0=0\) và đồng thời \(a_0=1\) | Các điều kiện mâu thuẫn, không có nghiệm |
| \(a_n^2=a_{n-1}^2\), \(a_0=1\), trên số thực | Khi tính tiếp có thể có nhiều lựa chọn; không phải truy hồi tường minh đơn trị |

Trong ví dụ cuối, \(a_1\) có thể bằng \(1\) hoặc \(-1\). Ở mỗi bước tiếp theo, ta vẫn có thể chọn một trong hai dấu vì bình phương của cả hai giá trị đều bằng \(1\). Vì vậy có nhiều dãy trên toàn miền cùng thỏa điều kiện đã cho; không thể áp dụng kết luận tính duy nhất của dạng truy hồi tường minh đơn trị.

## 6. Ví dụ đầy đủ: tổng các số nguyên đầu tiên

Xét:

\[
s_0=0,
\qquad s_n=s_{n-1}+n\quad(n\ge1).
\]

### 6.1. Tính vài số hạng

| \(n\) | Cách tính | \(s_n\) |
|---:|---|---:|
| 0 | Điều kiện đầu | 0 |
| 1 | \(0+1\) | 1 |
| 2 | \(1+2\) | 3 |
| 3 | \(3+3\) | 6 |
| 4 | \(6+4\) | 10 |
| 5 | \(10+5\) | 15 |

Các số hạng gợi ý rằng:

\[
s_n=1+2+\cdots+n=\frac{n(n+1)}2.
\]

Bảng giá trị giúp tìm giả thuyết, nhưng chưa chứng minh công thức đúng ở mọi \(n\).

### 6.2. Kiểm tra công thức bằng quy nạp

**Cơ sở:** tại \(n=0\), công thức cho \(0(0+1)/2=0=s_0\).

**Bước quy nạp:** giả sử:

\[
s_{n-1}=\frac{(n-1)n}2.
\]

Dùng quan hệ truy hồi:

\[
s_n=s_{n-1}+n
=\frac{(n-1)n}2+n
=\frac{n(n+1)}2.
\]

Vậy công thức đúng với mọi \(n\ge0\). Vì bài toán truy hồi xác định duy nhất dãy, đây chính là nghiệm của bài toán, không chỉ là một dãy có vài số hạng đầu trùng khớp.

## 7. Ví dụ có nhân và cộng: tách một hằng số bù

Xét:

\[
a_0=1,
\qquad a_n=3a_{n-1}+2\quad(n\ge1).
\]

Các giá trị đầu là \(1,5,17,53,\ldots\). Một cách biến đổi là cộng \(1\) vào hai vế:

\[
a_n+1=3a_{n-1}+3=3(a_{n-1}+1).
\]

Đặt \(b_n=a_n+1\). Ta có:

\[
b_0=2,
\qquad b_n=3b_{n-1}.
\]

Do đó:

\[
b_n=2\cdot3^n,
\]

và:

\[
\boxed{a_n=2\cdot3^n-1.}
\]

Kiểm tra điều kiện đầu: \(2\cdot3^0-1=1\). Kiểm tra quan hệ:

\[
3(2\cdot3^{n-1}-1)+2
=2\cdot3^n-1.
\]

Ví dụ này minh họa việc tìm một cách biểu diễn thuận lợi hơn cho cùng dãy. Không nhất thiết phải có một phương pháp giải giống nhau cho mọi loại truy hồi; cấu trúc của từng quan hệ quyết định biến đổi phù hợp.

## 8. Ví dụ bậc hai: dãy Fibonacci

Dãy Fibonacci được xác định bởi:

\[
F_0=0,\qquad F_1=1,
\]

\[
F_n=F_{n-1}+F_{n-2}\quad(n\ge2).
\]

Các số hạng đầu là:

\[
0,1,1,2,3,5,8,13,\ldots
\]

Ta có thể lập bảng tính từng số hạng từ hai số hạng gần nhất. Không cần có công thức tường minh mới xác định được dãy.

Nếu thay điều kiện đầu bằng \(G_0=1\), \(G_1=1\), nhưng giữ nguyên quan hệ:

\[
G_n=G_{n-1}+G_{n-2},
\]

thì dãy trở thành \(1,1,2,3,5,8,\ldots\). Hai dãy có liên hệ \(G_n=F_{n+1}\), nhưng không bằng nhau tại cùng một chỉ số nói chung.

Điều kiện đầu và quy ước đánh chỉ số là một phần của định nghĩa. Khi so sánh công thức từ hai tài liệu, phải kiểm tra cả hai yếu tố này trước khi kết luận có sai khác.

## 9. Truy hồi thu nhỏ đối số và điều kiện dừng

### 9.1. Một ví dụ trên số nguyên

Xét:

\[
T(0)=0,
\]

\[
T(n)=T\left(\left\lfloor\frac n2\right\rfloor\right)+1
\quad(n\ge1).
\]

Với mọi số nguyên \(n\ge1\):

\[
0\le\left\lfloor\frac n2\right\rfloor<n.
\]

Vì đối số giảm nghiêm ngặt trong tập số nguyên không âm, việc áp dụng quan hệ cuối cùng dẫn đến \(T(0)\). Do đó, có thể xác định dãy theo quy nạp mạnh.

Ví dụ:

\[
T(13)=T(6)+1=T(3)+2=T(1)+3=T(0)+4=4.
\]

### 9.2. Nghiệm chính xác

Với \(n\ge1\), có số nguyên \(k=\lfloor\log_2 n\rfloor\) sao cho:

\[
2^k\le n<2^{k+1}.
\]

Sau \(k\) lần lấy phần nguyên của một nửa, đối số bằng \(1\); sau thêm một lần, nó bằng \(0\). Mỗi lần đóng góp \(1\), nên:

\[
\boxed{T(n)=\lfloor\log_2 n\rfloor+1\quad(n\ge1),}
\]

còn \(T(0)=0\) được xử lý riêng. Từ nghiệm chính xác, suy ra \(T(n)=\Theta(\log n)\) khi \(n\to\infty\).

### 9.3. Vì sao cần làm tròn hoặc giới hạn miền?

Nếu viết \(T(n)=T(n/2)+1\) trên số nguyên mà không có quy ước làm tròn, trường hợp \(n=3\) sẽ yêu cầu \(T(1.5)\), nằm ngoài miền đã định nghĩa.

Có hai cách phát biểu rõ ràng thường gặp:

- Dùng \(\lfloor n/2\rfloor\) hoặc \(\lceil n/2\rceil\) cùng trường hợp cơ sở phù hợp.
- Chỉ xét \(n\) là lũy thừa của \(2\), rồi nói rõ đó là miền của bài toán đang giải.

Không được bỏ qua chi tiết này khi cần nghiệm chính xác hoặc một định nghĩa hợp lệ.

## 10. Quan hệ truy hồi và chương trình đệ quy

### 10.1. Giá trị trả về và chi phí tính là hai dãy khác nhau

Xét mã giả:

```text
fib(n):
    nếu n = 0: trả về 0
    nếu n = 1: trả về 1
    trả về fib(n - 1) + fib(n - 2)
```

Với \(n\) nguyên không âm, **giá trị trả về** thỏa truy hồi Fibonacci:

\[
F_0=0,\quad F_1=1,\quad
F_n=F_{n-1}+F_{n-2}.
\]

Nhưng nếu \(C_n\) là **tổng số lần gọi hàm**, bao gồm cả lời gọi hiện tại, thì:

\[
C_0=C_1=1,
\]

\[
C_n=1+C_{n-1}+C_{n-2}\quad(n\ge2).
\]

Số \(1\) xuất hiện vì phải đếm chính lời gọi đang xét. Điều kiện đầu cũng khác: giá trị `fib(0)` là \(0\), nhưng để tính nó vẫn có một lời gọi hàm.

Từ các dữ liệu trên, có thể kiểm tra nghiệm:

\[
C_n=2F_{n+1}-1.
\]

Tại \(n=0,1\), công thức cho \(1\). Tại \(n\ge2\), thay vào quan hệ và dùng \(F_{n+1}=F_n+F_{n-1}\) sẽ thu được đúng vế trái. Ví dụ, \(F_3=2\), còn \(C_3=5\).

### 10.2. Một truy hồi giá trị có thể có nhiều cách tính

Dãy Fibonacci có thể được tính bằng đệ quy trực tiếp, bằng bảng từ dưới lên hoặc bằng cách lưu kết quả đã tính. Giá trị toán học của \(F_n\) không thay đổi, nhưng số thao tác và lượng bộ nhớ có thể khác.

Do đó, một quan hệ truy hồi định nghĩa dãy không tự quyết định phải cài đặt bằng lời gọi hàm đệ quy. Tương tự, thấy quan hệ có hai số hạng trước không đủ để kết luận một chương trình cụ thể phải tính lặp lại cả hai nhánh ở mọi bước.

### 10.3. Dừng và tính đúng đắn là hai nghĩa vụ riêng

Một chương trình đệ quy cần:

- Đường tính toán thực sự dẫn tới trường hợp cơ sở.
- Giá trị ở trường hợp cơ sở đúng.
- Quy tắc kết hợp các kết quả nhỏ hơn đúng.

Đối số giảm là một cách chứng minh dừng khi nó giảm trong một tập được sắp thứ tự tốt, chẳng hạn các số nguyên không âm. Sau đó, quy nạp giúp chứng minh giá trị trả về thỏa đặc tả. Chỉ viết ra một quan hệ đại số chưa thay thế được các kiểm tra này.

## 11. Những lỗi thường gặp khi lập hoặc đọc truy hồi

### Thiếu điều kiện đầu

Quan hệ \(a_n=2a_{n-1}\) không chọn ra một dãy duy nhất. Cần biết giá trị khởi đầu hoặc một điều kiện tương đương đủ để xác định tham số còn lại.

### Áp dụng công thức ở chỉ số không hợp lệ

Nếu \(a_n=a_{n-1}+a_{n-2}\) chỉ được định nghĩa từ \(n=2\), không thay \(n=1\) rồi yêu cầu \(a_{-1}\) khi dãy không có chỉ số âm.

### Chỉ khớp vài số hạng đầu

Nhiều công thức khác nhau có thể cùng khớp một bảng hữu hạn. Muốn xác nhận nghiệm tổng quát, phải kiểm tra điều kiện đầu và quan hệ tại mọi chỉ số, thường bằng quy nạp hoặc phép thế đại số kết hợp tính duy nhất.

### Gọi một chặn là nghiệm chính xác

Với \(a_n=2\cdot3^n-1\), phát biểu \(a_n=\Theta(3^n)\) là một mô tả tăng trưởng đúng nhưng không phải công thức giá trị chính xác. Phải nói rõ mục tiêu là tính giá trị hay chỉ cần phân tích độ lớn.

### Quên kiểm tra miền giá trị

Quan hệ \(a_n=1/a_{n-1}\) không dùng được nếu \(a_0=0\). Một truy hồi được viết đúng cú pháp vẫn có thể không tạo được dãy trong miền mong muốn.

### Trộn chi phí với kết quả bài toán

Một hàm tính \(F_n\) không có nghĩa số lần gọi hàm cũng bằng \(F_n\). Phải đặt tên riêng cho giá trị, số thao tác, độ sâu lời gọi hoặc lượng bộ nhớ đang được mô hình hóa.

## 12. Quy trình làm việc với một bài toán truy hồi

1. **Đặt tên đại lượng.** Nói rõ \(a_n\) hoặc \(T(n)\) đếm hay biểu diễn điều gì.
2. **Nêu miền chỉ số và miền giá trị.** Dãy bắt đầu ở \(0\) hay \(1\)? Có làm tròn đối số không?
3. **Ghi toàn bộ điều kiện đầu.** Kiểm tra chúng đủ để xử lý các nhánh phụ thuộc và không mâu thuẫn.
4. **Kiểm tra tính xác định.** Quy tắc có cho một giá trị hợp lệ và dẫn về dữ liệu đã biết không?
5. **Tính vài số hạng.** Dùng chúng để hiểu mô hình, tìm lỗi chỉ số hoặc gợi ý công thức.
6. **Tìm biểu diễn phù hợp mục tiêu.** Có thể là công thức tường minh, bảng tính, bất biến hay cận tăng trưởng.
7. **Xác minh kết quả.** Kiểm tra điều kiện đầu và quan hệ; dùng quy nạp khi cần chứng minh cho mọi chỉ số.

Quy trình này tách phần xây dựng mô hình khỏi phần giải, giúp tránh việc giải rất đúng một quan hệ lại không mô tả đúng vấn đề ban đầu.

## 13. Bài tập tự kiểm tra có lời giải

### Bài 1: Điều kiện đầu chọn nghiệm

Cho \(a_n=a_{n-1}+4\) với \(n\ge1\). Nếu \(a_0=7\), tìm công thức \(a_n\).

**Lời giải:** \(a_n=7+4n\). Công thức cho đúng \(a_0=7\), và hiệu giữa hai số hạng liên tiếp bằng \(4\).

### Bài 2: Kiểm tra công thức

Có phải \(a_n=2^n\) là nghiệm của \(a_0=3\), \(a_n=2a_{n-1}\) với \(n\ge1\) không?

**Lời giải:** Không. Công thức thỏa quan hệ nhưng cho \(a_0=1\), trái điều kiện đầu. Nghiệm đầy đủ là \(a_n=3\cdot2^n\).

### Bài 3: Thiếu một giá trị đầu

Cho \(a_n=a_{n-2}+2\) với \(n\ge2\), \(a_0=0\). Có xác định được \(a_5\) duy nhất không?

**Lời giải:** Không. Ta có \(a_3=a_1+2\), \(a_5=a_1+4\), nhưng chưa biết \(a_1\). Các số hạng chẵn đã được xác định từ \(a_0\), còn các số hạng lẻ cần dữ liệu bổ sung.

### Bài 4: Giải một truy hồi có hằng số cộng

Cho \(b_0=0\), \(b_n=2b_{n-1}+1\) với \(n\ge1\). Tìm và kiểm tra nghiệm.

**Lời giải:** Đặt \(c_n=b_n+1\), khi đó \(c_0=1\), \(c_n=2c_{n-1}\). Suy ra \(b_n=2^n-1\). Công thức đúng tại \(n=0\), và \(2(2^{n-1}-1)+1=2^n-1\).

### Bài 5: Đối số phải giảm về trường hợp cơ sở

Quan hệ \(T(0)=0\), \(T(n)=T(\lceil n/2\rceil)+1\) với mọi \(n\ge1\) có hợp lệ không?

**Lời giải:** Không. Tại \(n=1\), quan hệ thành \(T(1)=T(1)+1\), không có nghiệm hữu hạn thông thường. Có thể phát biểu một bài toán khác bằng cách cho thêm trường hợp cơ sở \(T(1)\) và chỉ áp dụng quan hệ từ \(n\ge2\).

### Bài 6: Phân biệt giá trị với số lời gọi

Với mã giả `fib` trong bài, tại \(n=2\), giá trị trả về và tổng số lời gọi là bao nhiêu?

**Lời giải:** Giá trị là \(F_2=F_1+F_0=1\). Số lời gọi là \(C_2=1+C_1+C_0=3\), gồm lời gọi gốc cùng hai lời gọi cơ sở.

### Bài 7: Truy hồi bậc hai nhưng nghiệm đơn giản

Cho \(a_0=0\), \(a_1=1\), \(a_n=2a_{n-1}-a_{n-2}\) với \(n\ge2\). Kiểm tra công thức \(a_n=n\).

**Lời giải:** Công thức thỏa hai điều kiện đầu. Với \(n\ge2\), \(2(n-1)-(n-2)=n\), nên nó thỏa quan hệ. Tính duy nhất của truy hồi tường minh cho biết đây là nghiệm cần tìm.

## 14. Các điểm cần nắm chắc

- Quan hệ truy hồi mô tả quy luật liên hệ giữa các số hạng; điều kiện đầu chọn ra dãy cụ thể.
- Nghiệm của bài toán đầy đủ phải thỏa cả quy luật lẫn mọi điều kiện đầu trong đúng miền chỉ số.
- Truy hồi tường minh dựa trên chỉ số nhỏ hơn, cùng dữ liệu đầu hợp lệ, cho phép xây dựng và chứng minh tính duy nhất bằng quy nạp.
- Công thức tường minh là một cách biểu diễn nghiệm, không phải điều kiện bắt buộc để một dãy được xác định rõ.
- Khi áp dụng trong khoa học máy tính, cần phân biệt dãy giá trị trả về với dãy chi phí, số lời gọi và độ sâu tính toán.