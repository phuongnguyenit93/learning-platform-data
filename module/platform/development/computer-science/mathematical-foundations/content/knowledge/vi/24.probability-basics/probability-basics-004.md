# Mô hình hữu hạn đồng khả năng và phép đếm

Nhiều bài toán xác suất bắt đầu bằng một thí nghiệm có số kết quả có thể liệt kê được: tung đồng xu, gieo xúc xắc, rút thẻ, chọn một nhóm người hoặc tạo một mã. Nếu mọi kết quả cơ bản có cùng khả năng xảy ra, xác suất của một biến cố được tính bằng cách đếm số kết quả thuận lợi rồi chia cho tổng số kết quả. Mô hình này gọi là **mô hình hữu hạn đồng khả năng**.

Phép đếm là phần cốt lõi của cách tính đó. Ta cần xác định đúng một kết quả cơ bản là gì, bảo đảm các kết quả được xét có khả năng như nhau, rồi dùng quy tắc cộng, quy tắc nhân, hoán vị hoặc tổ hợp để đếm mà không phải liệt kê từng trường hợp.

Bài học này thuộc module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**, xây dựng nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc. Mô hình xác suất hữu hạn đồng khả năng và kỹ thuật đếm hỗ trợ phân tích ngẫu nhiên, kiểm thử, lấy mẫu và đánh giá các cấu hình trong chương trình.

## 1. Không gian mẫu và biến cố

Một **thí nghiệm ngẫu nhiên** là quá trình mà kết quả cụ thể chưa biết trước, dù ta có thể mô tả các kết quả có thể xảy ra.

**Không gian mẫu** (sample space), ký hiệu \(\Omega\), là tập hợp tất cả kết quả cơ bản có thể xảy ra trong mô hình.

Ví dụ:

- Tung một đồng xu: \(\Omega=\{\text{Ngửa},\text{Sấp}\}\).
- Gieo một xúc xắc sáu mặt: \(\Omega=\{1,2,3,4,5,6\}\).
- Tung hai đồng xu phân biệt: \(\Omega=\{NN,NS,SN,SS\}\), với \(N\) là ngửa và \(S\) là sấp.
- Gieo hai xúc xắc phân biệt: có thể mô hình kết quả bằng các cặp có thứ tự \((i,j)\), trong đó \(i,j\in\{1,2,3,4,5,6\}\).

Trong bài học này, ta xét không gian mẫu hữu hạn, nghĩa là \(\Omega\) có số phần tử hữu hạn.

Một **biến cố** (event) là một tập con \(A\subseteq\Omega\). Biến cố xảy ra khi kết quả của thí nghiệm thuộc tập \(A\).

Ví dụ, khi gieo một xúc xắc:

\[
\Omega=\{1,2,3,4,5,6\}.
\]

Biến cố “ra số chẵn” là:

\[
A=\{2,4,6\}.
\]

Biến cố “ra số lớn hơn 4” là:

\[
B=\{5,6\}.
\]

Biến cố chắc chắn là \(\Omega\); biến cố không thể là tập rỗng \(\varnothing\).

## 2. Đồng khả năng là điều kiện quyết định

Một không gian mẫu hữu hạn là **đồng khả năng** (equiprobable) nếu mọi kết quả cơ bản có cùng xác suất:

\[
P(\{\omega\})=\frac{1}{|\Omega|}
\quad\text{với mọi }\omega\in\Omega.
\]

Khi điều kiện này đúng, ta có công thức:

\[
\boxed{P(A)=\frac{|A|}{|\Omega|}.}
\]

Trong đó:

- \(|\Omega|\) là tổng số kết quả cơ bản.
- \(|A|\) là số kết quả cơ bản thuận lợi cho biến cố \(A\).

Ví dụ, với một xúc xắc cân đối, sáu mặt có khả năng xuất hiện như nhau. Biến cố ra số chẵn có ba kết quả thuận lợi:

\[
P(A)=\frac{3}{6}=\frac{1}{2}.
\]

### Vì sao công thức là một tỉ số?

Giả sử có \(N=|\Omega|\) kết quả cơ bản đồng khả năng. Mỗi kết quả có xác suất \(1/N\). Biến cố \(A\) chứa \(M=|A|\) kết quả rời nhau, nên:

\[
P(A)=\underbrace{\frac{1}{N}+\cdots+\frac{1}{N}}_{M\text{ lần}}
=\frac{M}{N}.
\]

Vì vậy, công thức tỉ số số trường hợp thuận lợi trên tổng số trường hợp xuất phát trực tiếp từ giả thiết đồng khả năng.

### Không phải cứ liệt kê được kết quả là có thể chia số lượng

Nếu các kết quả cơ bản có xác suất khác nhau, không thể dùng công thức \(|A|/|\Omega|\) một cách máy móc. Khi đó phải cộng xác suất của từng kết quả trong biến cố:

\[
P(A)=\sum_{\omega\in A}P(\{\omega\}).
\]

Ví dụ, một vòng quay có các vùng diện tích khác nhau có thể có kết quả nhìn thấy được là đỏ, xanh và vàng, nhưng ba màu không nhất thiết đồng khả năng. Đếm có ba màu và chọn một màu sẽ không tự động cho xác suất \(1/3\).

## 3. Xây dựng không gian mẫu đúng

Trước khi đếm, cần quyết định điều gì được xem là một kết quả cơ bản. Một mô hình tốt phải đáp ứng ba yêu cầu:

1. **Đầy đủ:** mọi kết quả có thể xảy ra đều được biểu diễn.
2. **Không trùng:** một kết quả thực tế không bị biểu diễn thành nhiều phần tử giống nhau trong không gian mẫu.
3. **Đồng khả năng:** các phần tử được dùng trong công thức tỉ số có xác suất bằng nhau.

### Giữ thứ tự khi thứ tự tạo ra kết quả khác

Khi gieo hai xúc xắc phân biệt, kết quả \((2,5)\) và \((5,2)\) là khác nhau vì xúc xắc thứ nhất và thứ hai cho kết quả khác nhau. Không gian mẫu gồm:

\[
\Omega=\{(i,j)\mid 1\leq i\leq6,\ 1\leq j\leq6\}.
\]

Do đó:

\[
|\Omega|=6\cdot6=36.
\]

Nếu chỉ ghi tổng hai mặt, các tổng từ 2 đến 12 không đồng khả năng. Tổng 7 có sáu cặp tạo ra, còn tổng 2 chỉ có một cặp. Vì thế không thể lấy xác suất của một tổng bằng \(1/11\).

### Bỏ thứ tự khi chỉ nhóm được chọn mới quan trọng

Nếu chọn hai người từ một nhóm và không phân vai trò, cặp An–Bình giống cặp Bình–An. Khi đó một kết quả cơ bản là một tập hợp gồm hai người, không phải một cặp có thứ tự.

Nếu chọn hai người để làm hai chức vụ khác nhau, người giữ từng chức vụ có ý nghĩa; khi đó phải dùng kết quả có thứ tự.

### Kết quả cơ bản cần phản ánh cơ chế ngẫu nhiên

Khi rút hai lá bài lần lượt từ bộ bài và không hoàn lại, có thể mô hình bằng cặp có thứ tự nếu quan tâm lá thứ nhất và lá thứ hai. Nếu chỉ quan tâm hai lá nào được rút ra, có thể dùng tập hợp hai lá. Cả hai mô hình đều có thể dùng nếu đếm nhất quán và xác suất các kết quả cơ bản trong mô hình tương ứng bằng nhau.

Không gian mẫu không phải lúc nào cũng có một cách biểu diễn duy nhất. Điều quan trọng là không làm thay đổi xác suất khi chuyển từ cách biểu diễn này sang cách khác.

## 4. Quy tắc cộng và quy tắc nhân

Hai nguyên lý đếm cơ bản giúp tính số kết quả mà không cần liệt kê từng phần tử.

### Quy tắc cộng

Nếu một kết quả được tạo theo một trong hai phương án loại trừ nhau:

- Phương án thứ nhất có \(m\) cách.
- Phương án thứ hai có \(n\) cách.

thì tổng số cách là:

\[
m+n.
\]

Điều kiện loại trừ nhau rất quan trọng: một kết quả không được bị tính trong cả hai phương án.

Ví dụ, một mã một ký tự được chọn từ 4 chữ cái hoặc 6 chữ số, và hai nhóm ký hiệu không giao nhau. Số mã là:

\[
4+6=10.
\]

Nếu hai phương án có phần giao, phải loại phần bị đếm hai lần:

\[
|A\cup B|=|A|+|B|-|A\cap B|.
\]

### Quy tắc nhân

Nếu một kết quả được tạo qua nhiều bước:

- Bước thứ nhất có \(m_1\) lựa chọn.
- Với mỗi lựa chọn trước đó, bước thứ hai có \(m_2\) lựa chọn.
- Tiếp tục đến bước thứ \(k\), có \(m_k\) lựa chọn.

thì số chuỗi lựa chọn là:

\[
\boxed{m_1m_2\cdots m_k.}
\]

Ví dụ, mã gồm hai chữ cái rồi ba chữ số, cho phép lặp, có:

\[
26^2\cdot10^3
=676.000
\]

mã.

Nếu không cho phép lặp chữ cái, số lựa chọn cho hai vị trí đầu lần lượt là 26 và 25. Nếu các chữ số cũng không được lặp, ba vị trí số có 10, 9 và 8 lựa chọn. Khi đó số mã là:

\[
26\cdot25\cdot10\cdot9\cdot8.
\]

Quy tắc nhân vẫn dùng được khi số lựa chọn ở bước sau phụ thuộc vào các bước trước, miễn là ta nhân đúng số lựa chọn tương ứng cho mỗi nhánh hoặc phân loại các trường hợp phù hợp.

## 5. Hoán vị và chỉnh hợp

Khi sắp xếp các phần tử phân biệt, thứ tự có ý nghĩa.

### Hoán vị của n phần tử

Số cách sắp xếp \(n\) phần tử phân biệt thành một hàng là:

\[
\boxed{n!=n(n-1)\cdots2\cdot1.}
\]

Quy ước \(0!=1\).

Ví dụ, xếp 5 cuốn sách khác nhau lên một kệ có:

\[
5!=120
\]

cách.

### Chọn và sắp xếp k phần tử từ n phần tử

Nếu chọn \(k\) phần tử phân biệt từ \(n\) phần tử rồi xếp chúng vào \(k\) vị trí, số cách là:

\[
\boxed{P(n,k)=\frac{n!}{(n-k)!}},
\qquad 0\leq k\leq n.
\]

Đây là số chỉnh hợp chập \(k\) của \(n\) phần tử.

Ví dụ, từ 8 ứng viên chọn trưởng nhóm, thư ký và thủ quỹ. Ba vai trò khác nhau, một người không thể giữ hai vai trò:

\[
P(8,3)=8\cdot7\cdot6=336.
\]

Nếu chỉ chọn ba người vào một nhóm không phân vai trò, dùng tổ hợp ở phần tiếp theo.

## 6. Tổ hợp: chọn mà không xét thứ tự

Nếu chọn \(k\) phần tử phân biệt từ \(n\) phần tử và không quan tâm thứ tự chọn, số cách là:

\[
\boxed{\binom{n}{k}=\frac{n!}{k!(n-k)!}},
\qquad 0\leq k\leq n.
\]

Đây là số tổ hợp chập \(k\) của \(n\) phần tử.

### Vì sao phải chia cho k!?

Nếu ta chọn rồi sắp xếp \(k\) phần tử, mỗi nhóm gồm \(k\) phần tử phân biệt có đúng \(k!\) thứ tự. Nhưng bài toán không phân biệt những thứ tự đó. Vì thế:

\[
\binom{n}{k}=\frac{P(n,k)}{k!}.
\]

Ví dụ, chọn 3 người từ 8 người để lập một đội không phân vai trò:

\[
\binom{8}{3}
=\frac{8!}{3!\,5!}
=56.
\]

### Đối xứng của hệ số tổ hợp

Ta có:

\[
\boxed{\binom{n}{k}=\binom{n}{n-k}.}
\]

Chọn \(k\) phần tử để đưa vào nhóm tương đương với chọn \(n-k\) phần tử để ở ngoài nhóm. Hai cách nhìn xác định cùng một cách chia tập.

## 7. Chọn có lặp và tổ hợp lặp

Hai câu hỏi cần được tách riêng:

- Thứ tự của các lựa chọn có quan trọng không?
- Một phần tử hoặc một loại có thể được chọn nhiều lần không?

### Chuỗi có thứ tự và được lặp

Nếu mỗi vị trí có \(n\) lựa chọn độc lập và được phép lặp, chuỗi dài \(k\) có:

\[
\boxed{n^k}
\]

cách.

Ví dụ, mã PIN 4 chữ số cho phép chữ số lặp và cho phép chữ số đầu là 0 có:

\[
10^4=10.000
\]

mã.

### Chọn không thứ tự và được lặp

Nếu chọn \(k\) vật từ \(n\) loại, có thể lấy nhiều vật cùng loại và không quan tâm thứ tự, số cách là:

\[
\boxed{\binom{n+k-1}{k}.}
\]

Đây là tổ hợp lặp. Có thể giải thích bằng cách đếm nghiệm nguyên không âm:

\[
x_1+x_2+\cdots+x_n=k,
\]

trong đó \(x_i\) là số lần chọn loại thứ \(i\). Phương pháp ngôi sao và vạch ngăn cho kết quả trên.

Ví dụ, chọn 4 viên kẹo từ 3 loại, được chọn nhiều viên cùng loại và không phân biệt thứ tự:

\[
\binom{3+4-1}{4}=\binom{6}{4}=15.
\]

## 8. Tính xác suất bằng cách đếm

Khi đã có không gian mẫu hữu hạn đồng khả năng, quy trình tính xác suất gồm:

1. Mô tả thí nghiệm và các kết quả cơ bản.
2. Kiểm tra các kết quả cơ bản có đồng khả năng không.
3. Xác định biến cố cần tính dưới dạng tập con \(A\subseteq\Omega\).
4. Tính tổng số kết quả \(|\Omega|\).
5. Đếm số kết quả thuận lợi \(|A|\).
6. Tính \(P(A)=|A|/|\Omega|\) và rút gọn phân số nếu cần.

### Ví dụ 1: tung ba đồng xu

Tung ba đồng xu phân biệt, mỗi đồng xu có hai kết quả ngửa hoặc sấp. Không gian mẫu có:

\[
|\Omega|=2^3=8
\]

kết quả đồng khả năng.

Biến cố “đúng hai lần ngửa” cần chọn 2 trong 3 vị trí để đặt ngửa. Số kết quả thuận lợi:

\[
|A|=\binom{3}{2}=3.
\]

Vậy:

\[
\boxed{P(A)=\frac{3}{8}.}
\]

### Ví dụ 2: tổng hai xúc xắc bằng 8

Gieo hai xúc xắc cân đối và phân biệt. Có:

\[
|\Omega|=6\cdot6=36
\]

cặp có thứ tự đồng khả năng.

Các cặp có tổng bằng 8 là:

\[
(2,6),(3,5),(4,4),(5,3),(6,2).
\]

Có 5 kết quả thuận lợi, nên:

\[
\boxed{P(\text{tổng bằng }8)=\frac{5}{36}.}
\]

Nếu đếm các tổng từ 2 đến 12 như 11 kết quả đồng khả năng, ta sẽ tính sai vì các tổng không xuất hiện với tần suất bằng nhau.

### Ví dụ 3: rút một lá bài

Rút ngẫu nhiên một lá từ bộ bài tiêu chuẩn 52 lá, giả sử mọi lá đều có khả năng được chọn như nhau. Có 4 lá Át, do đó:

\[
P(\text{rút được Át})=\frac{4}{52}=\frac{1}{13}.
\]

### Ví dụ 4: chọn hai người khác giới tính từ hai nhóm có kích thước đã cho

Giả sử một nhóm có 5 nữ và 3 nam. Chọn ngẫu nhiên 2 người không phân vai trò, không hoàn lại. Mọi cặp người đều đồng khả năng, nên số cặp tổng cộng là:

\[
|\Omega|=\binom{8}{2}=28.
\]

Để có đúng một nữ và một nam, chọn một người trong 5 nữ và một người trong 3 nam:

\[
|A|=\binom{5}{1}\binom{3}{1}=15.
\]

Vậy:

\[
\boxed{P(A)=\frac{15}{28}.}
\]

Ví dụ này dùng quy tắc nhân để đếm các cặp thuận lợi và tổ hợp để bỏ qua thứ tự chọn.

## 9. Biến cố đối và nguyên lý bù

Với biến cố \(A\), biến cố đối \(A^c\) gồm mọi kết quả trong \(\Omega\) không thuộc \(A\). Hai biến cố \(A\) và \(A^c\) rời nhau và hợp của chúng là toàn bộ không gian mẫu.

Do đó:

\[
\boxed{P(A^c)=1-P(A).}
\]

Trong mô hình đồng khả năng:

\[
|A^c|=|\Omega|-|A|.
\]

Đếm biến cố đối thường dễ hơn đếm trực tiếp biến cố ban đầu.

### Ví dụ: ít nhất một lần xuất hiện mặt 6

Gieo hai xúc xắc cân đối. Biến cố “ít nhất một xúc xắc ra 6” có thể đếm trực tiếp, nhưng đếm biến cố đối thường ngắn hơn.

Biến cố đối là “không xúc xắc nào ra 6”. Mỗi xúc xắc có 5 lựa chọn không phải 6, nên:

\[
P(A^c)=\frac{5\cdot5}{6\cdot6}=\frac{25}{36}.
\]

Vậy:

\[
\boxed{P(A)=1-\frac{25}{36}=\frac{11}{36}.}
\]

## 10. Hợp của hai biến cố và đếm phần giao

Với hai biến cố \(A,B\):

\[
\boxed{P(A\cup B)=P(A)+P(B)-P(A\cap B).}
\]

Trong mô hình hữu hạn đồng khả năng, đây là hệ quả của công thức đếm tập hợp:

\[
|A\cup B|=|A|+|B|-|A\cap B|.
\]

Ta trừ phần giao vì các kết quả thuộc cả hai biến cố đã bị đếm hai lần.

Nếu \(A\) và \(B\) xung khắc, nghĩa là \(A\cap B=\varnothing\), thì:

\[
P(A\cup B)=P(A)+P(B).
\]

Ví dụ, gieo một xúc xắc:

- \(A\): ra số chẵn, \(A=\{2,4,6\}\).
- \(B\): ra số lớn hơn 4, \(B=\{5,6\}\).

Khi đó \(A\cap B=\{6\}\), nên:

\[
P(A\cup B)=\frac{3}{6}+\frac{2}{6}-\frac{1}{6}
=\frac{4}{6}=\frac{2}{3}.
\]

## 11. Không gian mẫu sau khi biết một điều kiện

Nếu biết một biến cố \(B\) đã xảy ra và \(P(B)>0\), xác suất có điều kiện của \(A\) khi biết \(B\) là:

\[
P(A\mid B)=\frac{P(A\cap B)}{P(B)}.
\]

Trong không gian mẫu hữu hạn đồng khả năng, có thể hiểu rằng ta chỉ xét các kết quả còn lại trong \(B\). Khi đó:

\[
\boxed{P(A\mid B)=\frac{|A\cap B|}{|B|}.}
\]

Ví dụ, gieo một xúc xắc cân đối và biết kết quả lớn hơn 3. Không gian mẫu sau điều kiện là:

\[
B=\{4,5,6\}.
\]

Trong các kết quả này, biến cố “ra số chẵn” có hai kết quả \(\{4,6\}\). Do đó:

\[
P(\text{số chẵn}\mid\text{số lớn hơn }3)=\frac{2}{3}.
\]

Ta không chia cho 6 nữa vì thông tin đã biết loại bỏ các kết quả 1, 2 và 3.

## 12. Khi nào mô hình hữu hạn đồng khả năng không phù hợp?

Không phải mọi thí nghiệm ngẫu nhiên đều có thể dùng trực tiếp công thức tỉ số số phần tử.

### Các kết quả cơ bản có xác suất không bằng nhau

Nếu đồng xu bị lệch, hai kết quả ngửa và sấp không đồng khả năng. Khi đó:

\[
P(\text{Ngửa})\neq\frac{1}{2}
\]

nếu xác suất ngửa khác \(1/2\).

### Gộp các kết quả cơ bản thành nhóm có kích thước khác nhau

Khi gieo hai xúc xắc, 36 cặp có thứ tự đồng khả năng. Nhưng nếu gộp chúng thành các tổng 2, 3, ..., 12, 11 tổng này không đồng khả năng. Số cách tạo tổng 7 là 6, trong khi số cách tạo tổng 2 là 1.

### Chọn sai cơ chế lấy mẫu

Rút hai lá bài không hoàn lại và rút hai lá có hoàn lại là hai thí nghiệm khác nhau. Không gian mẫu và số kết quả thuận lợi có thể thay đổi. Phải mô hình hóa đúng cơ chế trước khi đếm.

### Nhầm các kết quả có nhãn

Khi chọn ngẫu nhiên hai người để làm hai vai trò khác nhau, các phân công An–Bình và Bình–An là khác nhau. Nếu dùng tổ hợp thay vì chỉnh hợp, ta sẽ gộp hai kết quả thực tế khác nhau.

## 13. Dùng liệt kê có hệ thống để kiểm tra phép đếm

Với không gian mẫu nhỏ, có thể liệt kê tất cả kết quả để kiểm tra công thức. Với không gian lớn, dùng quy tắc đếm để tránh phải tạo toàn bộ danh sách.

Ví dụ, có thể liệt kê các cặp kết quả khi gieo hai xúc xắc:

~~~text
for first in 1..6:
    for second in 1..6:
        record (first, second)
~~~

Có 36 cặp. Đếm những cặp có tổng bằng 8 sẽ thu được 5 trường hợp.

Đoạn mã Python sau minh họa cách kiểm tra ví dụ:

~~~python
outcomes = [
    (first, second)
    for first in range(1, 7)
    for second in range(1, 7)
]

favorable = [
    pair for pair in outcomes
    if sum(pair) == 8
]

probability = len(favorable) / len(outcomes)
print(len(outcomes), len(favorable), probability)
~~~

Kết quả là 36 kết quả cơ bản, 5 kết quả thuận lợi và xác suất \(5/36\). Chương trình giúp kiểm tra việc liệt kê và đếm; lập luận toán học vẫn cần giải thích vì sao 36 cặp là đồng khả năng.

## 14. Những lỗi thường gặp

- **Không xác định rõ kết quả cơ bản:** nếu một kết quả thực tế xuất hiện nhiều lần trong cách liệt kê, tỉ số đếm có thể sai.
- **Dùng công thức đồng khả năng khi các kết quả không đều:** phải kiểm tra giả thiết trước khi lấy số trường hợp thuận lợi chia tổng số trường hợp.
- **Gộp các kết quả có xác suất khác nhau:** tổng hai xúc xắc không phải 11 kết quả đồng khả năng.
- **Bỏ thứ tự khi vai trò hoặc vị trí khác nhau:** chọn nhóm và phân công chức vụ là hai bài toán khác nhau.
- **Giữ thứ tự khi thứ tự không có ý nghĩa:** nếu chọn một nhóm không phân vai trò, các hoán vị của cùng nhóm không phải kết quả mới.
- **Quên điều kiện lặp:** mã PIN cho phép lặp có số trường hợp khác mã cấm lặp.
- **Dùng quy tắc cộng cho các trường hợp giao nhau:** phải trừ phần giao để tránh đếm trùng.
- **Quên biến cố đối:** đôi khi đếm “ít nhất một” dễ hơn bằng cách đếm “không có lần nào”.
- **Nhầm lấy mẫu có hoàn lại và không hoàn lại:** hai cơ chế tạo ra không gian mẫu khác nhau.
- **Coi kết quả chạy chương trình là chứng minh:** liệt kê hữu hạn hỗ trợ kiểm tra, nhưng không thay thế việc chứng minh mô hình và công thức đếm.

## 15. Bài tập tự kiểm tra

**Bài 1.** Gieo một xúc xắc cân đối. Tính xác suất ra số nguyên tố.

**Bài 2.** Tung 4 đồng xu phân biệt. Tính xác suất có đúng 3 lần ngửa.

**Bài 3.** Gieo hai xúc xắc cân đối và phân biệt. Tính xác suất tổng bằng 9.

**Bài 4.** Từ 10 sinh viên, chọn 3 người vào một nhóm không phân vai trò. Có bao nhiêu nhóm?

**Bài 5.** Từ 10 sinh viên, chọn trưởng nhóm, thư ký và thủ quỹ, mỗi người giữ tối đa một vai trò. Có bao nhiêu cách phân công?

**Bài 6.** Một mã gồm 3 chữ số, cho phép lặp và cho phép chữ số đầu là 0. Có bao nhiêu mã? Nếu cấm lặp thì có bao nhiêu mã?

**Bài 7.** Chọn ngẫu nhiên 2 người từ nhóm có 4 nữ và 6 nam. Tính xác suất chọn được đúng một nữ và một nam.

**Bài 8.** Gieo một xúc xắc cân đối. Gọi \(A\) là biến cố ra số chẵn, \(B\) là biến cố ra số lớn hơn 3. Tính \(P(A\cup B)\).

**Bài 9.** Gieo hai xúc xắc cân đối. Tính xác suất có ít nhất một mặt 6 bằng cách dùng biến cố đối.

**Bài 10.** Khi gieo hai xúc xắc, vì sao 11 tổng từ 2 đến 12 không phải là 11 kết quả đồng khả năng?

### Đáp án gợi ý

1. Các số nguyên tố là 2, 3, 5; xác suất \(3/6=1/2\).
2. Chọn 3 trong 4 vị trí để ngửa: \(\binom{4}{3}=4\) kết quả thuận lợi trên \(2^4=16\), nên xác suất \(1/4\).
3. Các cặp có tổng 9 là \((3,6),(4,5),(5,4),(6,3)\). Xác suất \(4/36=1/9\).
4. \(\binom{10}{3}=120\) nhóm.
5. \(P(10,3)=10\cdot9\cdot8=720\) cách.
6. Cho phép lặp: \(10^3=1000\). Cấm lặp: \(10\cdot9\cdot8=720\).
7. Tổng số cặp là \(\binom{10}{2}=45\). Cặp thuận lợi là \(\binom{4}{1}\binom{6}{1}=24\). Xác suất \(24/45=8/15\).
8. \(A=\{2,4,6\}\), \(B=\{4,5,6\}\), \(A\cap B=\{4,6\}\). Vậy \(P(A\cup B)=(3+3-2)/6=2/3\).
9. Xác suất không có mặt 6 là \((5/6)^2=25/36\). Xác suất có ít nhất một mặt 6 là \(1-25/36=11/36\).
10. Mỗi tổng có số cặp có thứ tự tạo ra khác nhau. Tổng 2 chỉ có \((1,1)\), trong khi tổng 7 có sáu cặp; do đó xác suất các tổng không bằng nhau.

## Kết luận

Trong mô hình hữu hạn đồng khả năng, xác suất của biến cố bằng số kết quả cơ bản thuận lợi chia cho tổng số kết quả cơ bản. Công thức này chỉ đúng khi không gian mẫu được xây dựng đầy đủ, không đếm trùng và các kết quả cơ bản có xác suất bằng nhau. Quy tắc cộng, quy tắc nhân, hoán vị, chỉnh hợp và tổ hợp giúp đếm hiệu quả; biến cố đối và nguyên lý bao hàm–loại trừ giúp xử lý các trường hợp khó đếm trực tiếp. Chất lượng của phép tính phụ thuộc trước hết vào việc mô hình hóa đúng thí nghiệm và chọn đúng đơn vị kết quả.
