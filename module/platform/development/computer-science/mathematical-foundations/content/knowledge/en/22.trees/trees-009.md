# Đếm cây và các bài toán tổ hợp trên cây

## 1. Trước khi đếm, phải xác định đang đếm loại cây nào

Câu hỏi “có bao nhiêu cây với \(n\) đỉnh?” chưa có một đáp án duy nhất. Kết quả phụ thuộc vào các thông tin được giữ:

- Các đỉnh có nhãn phân biệt không?
- Có một gốc được chọn hay không?
- Các con của một đỉnh có thứ tự hay không?
- Có ràng buộc về bậc, số lá hoặc số con không?

Ngoài việc đếm số cấu trúc cây, ta còn có thể đếm các cấu hình trên một cây đã cho, chẳng hạn số tập đỉnh không có hai đỉnh kề nhau.

Trong chương **Cây**, bài học này giới thiệu công thức Cayley thông qua song ánh Prüfer, các hệ quả về bậc và lá, rồi minh họa cách phân rã cây để đếm cấu hình bằng quy hoạch động. Những lập luận đó kết nối nguyên lý đếm, hàm, song ánh và truy hồi trong nền tảng toán học cho khoa học máy tính.

## 2. Cây có nhãn và cây không nhãn

### Cây có nhãn

Cho trước tập đỉnh:

\[
V=\{1,2,\ldots,n\}.
\]

Mỗi cây được xác định bởi một tập cạnh trên chính các nhãn này. Đổi các cạnh gắn với các nhãn thường tạo cây khác, dù hình dạng có thể đẳng cấu.

### Cây không nhãn

Ta chỉ đếm hình dạng, tức xem hai cây là giống nhau nếu có đẳng cấu giữa chúng.

Ví dụ, với bốn đỉnh:

- Có hai dạng cây vô hướng không nhãn: đường bốn đỉnh và hình sao có ba lá.
- Có 16 cây trên tập nhãn cố định \(\{1,2,3,4\}\).

Không thể lấy số cây có nhãn chia tùy ý cho \(n!\) để có số cây không nhãn. Những hình dạng khác nhau có số tự đẳng cấu khác nhau, nên số cách gắn nhãn phân biệt lên mỗi dạng không đồng đều.

## 3. Công thức Cayley

Với \(n\ge2\), số cây vô hướng đơn trên tập nhãn \(\{1,\ldots,n\}\) là:

\[
\boxed{n^{n-2}.}
\]

Đây là **công thức Cayley**. Các cây ở đây chưa chọn gốc và không có thứ tự các láng giềng.

Các giá trị đầu:

| Số đỉnh \(n\) | Số cây có nhãn |
|---:|---:|
| 1 | 1, xét riêng |
| 2 | 1 |
| 3 | 3 |
| 4 | 16 |
| 5 | 125 |
| 6 | 1296 |

Cây một đỉnh có đúng một cấu trúc với tập cạnh rỗng. Ta xét riêng thay vì dùng biểu thức có số mũ âm trong công thức phát biểu cho \(n\ge2\).

Ý tưởng chứng minh Cayley là mã hóa mỗi cây bằng một dãy dài \(n-2\), trong đó mỗi vị trí có \(n\) lựa chọn. Nếu việc mã hóa là song ánh, số cây bằng \(n^{n-2}\).

## 4. Mã Prüfer: từ cây đến một dãy

Cho cây có nhãn \(\{1,\ldots,n\}\), với \(n\ge2\). Mã Prüfer được tạo bằng quy tắc:

1. Chọn lá có nhãn nhỏ nhất trong cây hiện tại.
2. Ghi nhãn của đỉnh kề lá đó vào dãy.
3. Xóa lá cùng cạnh nối nó.
4. Lặp lại cho đến khi còn hai đỉnh.

Mỗi bước xóa một đỉnh. Ta thực hiện \(n-2\) bước, nên dãy có đúng \(n-2\) phần tử.

Quy tắc chọn **lá nhỏ nhất** làm kết quả xác định duy nhất. Nếu tùy ý chọn một lá, cùng một cây có thể tạo nhiều dãy khác nhau theo lựa chọn của người thực hiện.

### Ví dụ

Cho cây với các cạnh:

\[
\{1,2\},\quad\{1,3\},\quad\{3,4\},\quad\{3,5\}.
\]

| Bước | Lá nhỏ nhất | Nhãn ghi lại | Cạnh bị xóa |
|---:|---:|---:|---|
| 1 | 2 | 1 | \(\{2,1\}\) |
| 2 | 1 | 3 | \(\{1,3\}\) |
| 3 | 4 | 3 | \(\{4,3\}\) |

Cuối cùng còn hai đỉnh 3 và 5. Mã Prüfer là:

\[
\boxed{(1,3,3).}
\]

## 5. Từ dãy Prüfer khôi phục lại cây

Cho một dãy bất kỳ:

\[
P=(p_1,p_2,\ldots,p_{n-2}),\qquad p_i\in\{1,\ldots,n\}.
\]

Khởi tạo:

\[
d(v)=1+\text{số lần nhãn }v\text{ xuất hiện trong }P.
\]

Sau đó:

1. Đọc phần tử tiếp theo \(a\) của dãy.
2. Chọn nhãn nhỏ nhất \(v\) hiện có \(d(v)=1\).
3. Thêm cạnh \(\{v,a\}\).
4. Giảm \(d(v)\) và \(d(a)\) mỗi giá trị đi 1.
5. Sau khi hết dãy, nối hai đỉnh còn có giá trị \(d=1\).

Đỉnh đã được xử lý có \(d=0\), nên không được chọn lại.

### Giải mã ví dụ \((1,3,3)\)

Giá trị ban đầu:

\[
d(1)=2,\quad d(2)=1,\quad d(3)=3,\quad d(4)=1,\quad d(5)=1.
\]

- Đọc 1: chọn lá nhỏ nhất 2, thêm cạnh \(\{2,1\}\).
- Đọc 3: chọn lá nhỏ nhất 1, thêm cạnh \(\{1,3\}\).
- Đọc 3: chọn lá nhỏ nhất 4, thêm cạnh \(\{4,3\}\).
- Còn hai đỉnh 3 và 5: thêm cạnh \(\{3,5\}\).

Ta nhận lại đúng cây ban đầu.

Với \(n=2\), dãy rỗng. Giải mã chỉ cần nối hai đỉnh, tạo cây duy nhất trên hai nhãn.

## 6. Vì sao mã hóa Prüfer là song ánh?

Một tính chất quan trọng là:

\[
\boxed{\text{Số lần }v\text{ xuất hiện trong mã}=\deg(v)-1.}
\]

Trong quá trình xóa lá, mỗi lần một lá kề \(v\) bị xóa thì nhãn \(v\) được ghi lại và bậc của \(v\) giảm 1. Trước khi chính \(v\) bị xóa, hoặc trước khi nó nằm trong hai đỉnh cuối, nó còn đúng một cạnh chưa được xử lý. Vì vậy có đúng \(\deg(v)-1\) lần ghi nhãn \(v\).

Tính chất cũng đúng ở mỗi giai đoạn với phần dãy còn lại và cây còn lại. Do đó một đỉnh đang là lá khi và chỉ khi nó không xuất hiện trong phần dãy chưa đọc và vẫn chưa bị xóa.

Vì vậy, trong cả mã hóa và giải mã, lá nhỏ nhất ở bước tiếp theo là cùng một nhãn. Nhãn ghi trong dãy xác định đúng hàng xóm của lá đó. Bỏ bước đầu rồi áp dụng lập luận cho phần còn lại cho thấy hai quy trình đảo ngược nhau.

Mỗi dãy dài \(n-2\) trên \(n\) nhãn tạo đúng một cây, và mỗi cây tạo đúng một dãy. Số dãy là:

\[
\underbrace{n\cdot n\cdots n}_{n-2\text{ vị trí}}=n^{n-2}.
\]

Đây là chứng minh bằng song ánh cho công thức Cayley.

### Góc nhìn thuật toán

Nếu mỗi bước quét mọi nhãn để tìm lá nhỏ nhất, mã hóa hoặc giải mã có thể dùng \(O(n^2)\) bước. Dùng cấu trúc lấy phần tử nhỏ nhất để quản lý các lá giúp thực hiện các thao tác thêm và lấy lá trong \(O(\log n)\) mỗi lần, cho cách triển khai \(O(n\log n)\).

Ý nghĩa của song ánh không phụ thuộc vào việc dùng cách triển khai nào: quy tắc toán học vẫn là chọn lá nhỏ nhất.

## 7. Đếm cây có gốc trên các nhãn cố định

Mỗi cây có nhãn \(n\) đỉnh có \(n\) lựa chọn gốc. Với \(n\ge2\), số cây có nhãn kèm một gốc được chọn là:

\[
\boxed{n\cdot n^{n-2}=n^{n-1}.}
\]

Cần phân biệt:

- **Gốc được chọn như một phần của kết quả:** có thêm \(n\) lựa chọn.
- **Gốc đã cố định trước, chẳng hạn luôn là đỉnh 1:** mỗi cây có đúng một cách dùng gốc đó, nên số lượng vẫn là \(n^{n-2}\).

Ví dụ, trên bốn nhãn cố định:

- Cây chưa chọn gốc: 16.
- Cây với gốc cố định là 1: 16.
- Cây kèm một gốc tùy chọn: \(4\cdot16=64\).

Các công thức này không gán thứ tự cho các con. Nếu cần thứ tự con, lớp đối tượng đã thay đổi.

## 8. Đếm cây theo dãy bậc đã gắn với nhãn

Giả sử muốn đỉnh \(i\) có bậc \(d_i\), với \(n\ge2\). Điều kiện cần là:

\[
d_i\ge1,\qquad\sum_{i=1}^{n}d_i=2(n-1).
\]

Trong mã Prüfer, nhãn \(i\) phải xuất hiện đúng \(d_i-1\) lần. Tổng số lần là:

\[
\sum_i(d_i-1)=2(n-1)-n=n-2.
\]

Số dãy có các số lần xuất hiện đó là hệ số đa thức:

\[
\boxed{
\#\text{cây với bậc đã cho}
=\frac{(n-2)!}{\prod_{i=1}^{n}(d_i-1)!}.
}
\]

Nếu các điều kiện trên không thỏa, số cây bằng 0. Ngược lại, nếu mọi \(d_i\) nguyên dương và tổng đúng, có một dãy với số lần xuất hiện yêu cầu; giải mã cho một cây. Vì vậy các điều kiện này cũng đủ cho dãy bậc của cây trên các nhãn đã cho.

### Ví dụ

Với năm nhãn, yêu cầu:

\[
(d_1,d_2,d_3,d_4,d_5)=(2,1,3,1,1).
\]

Mã dài 3 phải có một số 1 và hai số 3. Có:

\[
\frac{3!}{1!0!2!0!0!}=3
\]

dãy: \((1,3,3),(3,1,3),(3,3,1)\), nên có ba cây.

Nếu chỉ cho một đa tập bậc mà chưa chỉ rõ bậc nào thuộc nhãn nào, cần tính thêm những cách gán bậc cho các nhãn, có xử lý các giá trị bậc trùng nhau.

## 9. Đếm theo số lá

Với cây từ hai đỉnh trở lên, lá là đỉnh bậc 1. Theo tính chất Prüfer:

\[
\boxed{v\text{ là lá}\Longleftrightarrow
v\text{ không xuất hiện trong mã Prüfer}.}
\]

Muốn có đúng \(\ell\) lá:

1. Chọn \(\ell\) nhãn không xuất hiện: \(\binom n\ell\) cách.
2. Dãy Prüfer dài \(n-2\) chỉ dùng \(n-\ell\) nhãn còn lại.
3. Mỗi nhãn còn lại phải xuất hiện ít nhất một lần, để không trở thành lá.

Nếu \(S(a,b)\) là số Stirling loại hai, số dãy dùng hết \(b\) nhãn phân biệt ở \(a\) vị trí là \(b!S(a,b)\). Do đó:

\[
\boxed{
\#\text{cây có đúng }\ell\text{ lá}
=\binom n\ell (n-\ell)!S(n-2,n-\ell).
}
\]

Dùng các quy ước \(S(0,0)=1\), \(0!=1\), công thức cũng xử lý cây hai đỉnh có hai lá.

### Ví dụ: năm đỉnh

| Số lá | Số cây có nhãn |
|---:|---:|
| 2 | \(5!/2=60\) |
| 3 | \(\binom53\cdot2!\cdot S(3,2)=60\) |
| 4 | \(5\) |
| Tổng | \(125=5^{5-2}\) |

Cây có đúng hai lá là một đường. Với \(n\ge2\), xếp \(n\) nhãn thành một dãy tạo một đường, nhưng dãy và dãy đảo chiều cho cùng tập cạnh. Vì vậy số đường có nhãn là \(n!/2\).

Với \(n\ge3\), cây có \(n-1\) lá là hình sao, được xác định bởi lựa chọn đỉnh trung tâm, nên có \(n\) cây.

## 10. Đếm cây chứa một cạnh đã chỉ định

Cho hai nhãn khác nhau \(u,v\). Có bao nhiêu cây có nhãn chứa cạnh \(\{u,v\}\)?

Mọi cặp nhãn có vai trò đối xứng. Gọi \(t\) là số cây chứa một cạnh cụ thể. Đếm các cặp “cây, một cạnh của cây” theo hai cách:

- Có \(n^{n-2}\) cây, mỗi cây có \(n-1\) cạnh.
- Có \(\binom n2\) cạnh có thể có, mỗi cạnh nằm trong \(t\) cây.

Với \(n\ge3\):

\[
\binom n2t=n^{n-2}(n-1),
\]

suy ra:

\[
\boxed{t=2n^{n-3}.}
\]

Với \(n=2\), có một cây và cạnh duy nhất của nó luôn xuất hiện.

Nếu chọn đều một cây trong toàn bộ các cây có nhãn, xác suất một cạnh đã chỉ định xuất hiện là \(2/n\). Việc một cạnh xuất hiện không có nghĩa các cạnh khác được chọn độc lập; toàn bộ tập cạnh phải tạo thành cây.

## 11. Đếm hình dạng cây có gốc có thứ tự

Nếu bỏ nhãn nhưng giữ gốc và thứ tự các con, ta có một lớp khác với cây trong công thức Cayley.

Một cây có gốc có thứ tự với \(n\) đỉnh có \(n-1\) cạnh. Duyệt các con từ trái sang phải:

- Ghi một bước lên khi đi từ cha xuống một con.
- Ghi một bước xuống khi quay từ con về cha.

Mỗi cạnh được đi một lần theo mỗi chiều. Ta được một dãy gồm \(n-1\) bước lên và \(n-1\) bước xuống, với tổng độ cao của mọi đoạn đầu không âm và kết thúc ở 0.

Ngược lại, từ một dãy bước như vậy có thể dựng cây: bước lên tạo con tiếp theo của đỉnh hiện tại và đi xuống con đó; bước xuống quay về cha. Hai quy trình khôi phục nhau.

Đây là song ánh với các đường Dyck. Số dãy với \(k\) bước mỗi loại là số Catalan:

\[
C_k=\frac1{k+1}\binom{2k}{k}.
\]

Vì \(k=n-1\), số hình dạng cây có gốc có thứ tự là:

\[
\boxed{C_{n-1}=\frac1n\binom{2n-2}{n-1}.}
\]

Các giá trị cho \(n=1,2,3,4,5\) là \(1,1,2,5,14\).

Công thức Catalan ở đây không đếm cây vô hướng có nhãn của Cayley, cũng không tự đếm cây có gốc không thứ tự. Thay đổi quy tắc nhận diện đối tượng làm thay đổi số đếm.

## 12. Một bài toán khác: đếm cấu hình trên cây đã cho

Từ đây, giả sử cây đã cố định. Ta không đếm bao nhiêu cây nữa mà đếm các lựa chọn đỉnh thỏa điều kiện.

Một **tập độc lập** là tập đỉnh không chứa hai đỉnh kề nhau. Muốn đếm các tập độc lập của cây, có thể chọn một gốc bất kỳ rồi xử lý từ lá lên.

Với mỗi đỉnh \(v\), đặt:

- \(I(v)\): số tập độc lập trong cây con gốc \(v\) có chọn \(v\).
- \(O(v)\): số tập độc lập trong cây con gốc \(v\) không chọn \(v\).

Nếu chọn \(v\), không được chọn bất kỳ đứa con nào. Do đó:

\[
\boxed{I(v)=\prod_{u\text{ là con của }v}O(u).}
\]

Nếu không chọn \(v\), ở mỗi cây con có thể chọn hoặc không chọn gốc của cây con đó:

\[
\boxed{O(v)=\prod_{u\text{ là con của }v}\bigl(I(u)+O(u)\bigr).}
\]

Các lựa chọn giữa những cây con độc lập vì không có cạnh nối trực tiếp giữa hai cây con khác nhau. Nếu có cạnh như vậy, nó cùng các đường qua \(v\) sẽ tạo chu trình.

Với lá:

\[
I(v)=O(v)=1.
\]

Có một cách chọn lá và một cách không chọn nó. Kết quả cho toàn cây là:

\[
\boxed{I(r)+O(r).}
\]

Quy ước tích trên tập rỗng bằng 1 làm các công thức tự xử lý lá.

## 13. Ví dụ đếm tập độc lập

Xét cây có gốc \(r\) và hai con \(a,b\), cả hai là lá.

Ở các lá:

\[
I(a)=O(a)=I(b)=O(b)=1.
\]

Tại gốc:

\[
I(r)=O(a)O(b)=1,
\]

\[
O(r)=(I(a)+O(a))(I(b)+O(b))=2\cdot2=4.
\]

Tổng cộng có năm tập độc lập:

\[
\varnothing,\quad\{a\},\quad\{b\},\quad\{a,b\},\quad\{r\}.
\]

Phân rã theo “chọn hay không chọn gốc cây con” tránh thử mọi tập con của toàn bộ \(n\) đỉnh. Mỗi đỉnh chỉ cần ghép kết quả của các con, nên dùng \(O(n)\) phép toán số học và \(O(n)\) bộ nhớ nếu lưu kết quả cho mọi đỉnh.

Nếu các số đếm lớn, cần số nguyên đủ lớn và phải tính thêm chi phí của các phép toán theo số chữ số. Việc chọn gốc khác không đổi tổng số tập độc lập của cây; gốc chỉ hỗ trợ cách tổ chức truy hồi.

## 14. Phân biệt các công cụ đếm

| Câu hỏi | Công cụ phù hợp trong bài |
|---|---|
| Bao nhiêu cây trên \(n\) nhãn cố định? | Cayley và mã Prüfer |
| Bao nhiêu cây có gốc được chọn trong kết quả? | Nhân số cây có nhãn với \(n\) |
| Bao nhiêu cây có bậc từng nhãn đã cho? | Số lần xuất hiện trong Prüfer và hệ số đa thức |
| Bao nhiêu cây có đúng số lá đã cho? | Các nhãn vắng trong Prüfer và số toàn ánh |
| Bao nhiêu hình dạng cây có gốc có thứ tự? | Song ánh đường Dyck và số Catalan |
| Bao nhiêu tập độc lập trên một cây cụ thể? | Truy hồi theo cây con |

Một công thức đếm phải đi kèm mô tả chính xác lớp đối tượng. Cùng một số đỉnh chưa đủ xác định công thức cần dùng.

## 15. Những lỗi thường gặp

- Dùng \(n^{n-2}\) cho cây không nhãn: Cayley giữ tập nhãn cố định.
- Nhân thêm \(n\) khi gốc đã được cố định trước: không có thêm lựa chọn gốc trong trường hợp đó.
- Cho rằng mọi hoán vị nhãn tạo dạng không nhãn mới: đẳng cấu có thể đồng nhất nhiều cách gắn nhãn.
- Đếm lá bằng số lần xuất hiện trong Prüfer: lá là nhãn xuất hiện **0 lần**, bậc chung bằng số lần xuất hiện cộng 1.
- Bỏ quy tắc chọn lá nhỏ nhất: mã hóa không còn được xác định duy nhất như đã phát biểu.
- Dùng công thức cho dãy bậc đã gắn nhãn khi đề chỉ cho đa tập bậc: có thể còn thiếu cách phân bậc cho nhãn.
- Nhầm đếm số cây với đếm cấu hình trên một cây: bài toán thứ hai phụ thuộc vào cấu trúc cụ thể của cây đầu vào.

## 16. Bài tập tự kiểm tra

### Bài 1 — Cayley

Có bao nhiêu cây vô hướng trên sáu nhãn cố định? Có bao nhiêu cây nếu còn chọn thêm một gốc?

**Lời giải.** Số cây là \(6^{6-2}=1296\). Nếu gốc được chọn trong kết quả, số lượng là \(6\cdot1296=7776\).

### Bài 2 — Bậc từ mã

Một cây trên năm nhãn có mã Prüfer \((2,2,4)\). Tìm bậc từng đỉnh và các lá.

**Lời giải.** Bậc bằng số lần xuất hiện cộng 1:

\[
(d_1,d_2,d_3,d_4,d_5)=(1,3,1,2,1).
\]

Các lá là 1, 3 và 5.

### Bài 3 — Dãy bậc

Có bao nhiêu cây trên năm nhãn với bậc lần lượt \((2,2,2,1,1)\)?

**Lời giải.** Mã dài 3 phải có mỗi nhãn 1, 2, 3 đúng một lần, nên có \(3!=6\) cây.

### Bài 4 — Hình dạng có thứ tự

Có bao nhiêu hình dạng cây có gốc có thứ tự với bốn đỉnh?

**Lời giải.**

\[
C_3=\frac14\binom63=5.
\]

Đây là số hình dạng không nhãn, không phải 16 cây có nhãn của Cayley.

### Bài 5 — Tập độc lập trên hình sao

Một cây hình sao có một đỉnh trung tâm và ba lá. Có bao nhiêu tập độc lập?

**Lời giải.** Nếu chọn trung tâm thì không chọn lá nào, có một cách. Nếu không chọn trung tâm thì mỗi lá được chọn hoặc không chọn độc lập, có \(2^3=8\) cách. Tổng là \(1+8=9\).

Các bài toán đếm trên cây khai thác hai ý tưởng chính: tìm một mã hóa có thể đảo ngược, hoặc phân rã lựa chọn theo các cây con độc lập. Việc xác định rõ nhãn, gốc, thứ tự và điều kiện lựa chọn là bước quyết định để dùng đúng công thức và truy hồi.