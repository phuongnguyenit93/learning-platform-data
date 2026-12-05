# Chứng minh tồn tại không mang tính xây dựng

Trong toán học, một phát biểu có dạng \(\exists x\,P(x)\) khẳng định rằng có ít nhất một đối tượng \(x\) thỏa mãn tính chất \(P\). Có nhiều cách chứng minh phát biểu này. Ta có thể chỉ ra một đối tượng cụ thể rồi kiểm tra nó thỏa mãn điều kiện; cũng có thể chứng minh rằng nếu không có đối tượng nào như vậy thì sẽ dẫn đến mâu thuẫn, hoặc dùng một lập luận đếm để buộc phải có đối tượng thỏa mãn.

Một **chứng minh tồn tại không mang tính xây dựng** (nonconstructive existence proof) chứng minh rằng đối tượng cần tìm phải tồn tại, nhưng bản thân lập luận không đưa ra một đối tượng cụ thể hoặc một quy trình hữu hiệu để tìm đối tượng đó. Phương pháp này giúp chứng minh nhiều kết quả về số học, tổ hợp, đồ thị và cấu trúc dữ liệu. Tuy nhiên, khi chuyển kết quả toán học thành thuật toán, cần phân biệt việc biết một nghiệm tồn tại với việc thực sự tìm được nghiệm.

## 1. Chứng minh một đối tượng tồn tại

Xét phát biểu:

\[
\exists x\in D:\ P(x),
\]

trong đó \(D\) là miền đối tượng và \(P(x)\) là điều kiện cần thỏa mãn. Mục tiêu là chứng minh tập:

\[
\{x\in D\mid P(x)\}
\]

không rỗng.

Có hai hướng tiếp cận cơ bản:

- **Chứng minh xây dựng:** chọn một đối tượng \(c\in D\), sau đó chứng minh trực tiếp \(P(c)\). Đối tượng \(c\) là nhân chứng (witness) cho phát biểu tồn tại.
- **Chứng minh không mang tính xây dựng:** suy ra rằng ít nhất một đối tượng thỏa mãn \(P\), nhưng không xác định được nhân chứng cụ thể từ chính lập luận.

Ví dụ xây dựng đơn giản: phát biểu “tồn tại một số nguyên chẵn lớn hơn 10” được chứng minh bằng cách chọn \(12\). Ta có \(12>10\) và \(12=2\cdot6\), nên \(12\) là số chẵn thỏa mãn điều kiện.

Ví dụ này cho thấy một chứng minh xây dựng không chỉ khẳng định có đối tượng, mà còn cung cấp đối tượng để kiểm tra. Với chứng minh không mang tính xây dựng, ta có thể biết tập nghiệm không rỗng mà chưa có một phần tử cụ thể để đưa vào chương trình.

## 2. Chứng minh tồn tại bằng phản chứng

Để chứng minh \(\exists x\in D:P(x)\), một cách thường dùng là giả sử điều ngược lại:

\[
\neg\exists x\in D:P(x).
\]

Theo luật phủ định lượng từ, giả thiết này tương đương với:

\[
\forall x\in D:\neg P(x).
\]

Ta tìm cách suy ra mâu thuẫn với một định lý, giả thiết đã cho hoặc tính chất đã biết. Khi giả thiết “không tồn tại nhân chứng” dẫn đến mâu thuẫn, ta kết luận:

\[
\exists x\in D:P(x).
\]

Một khuôn mẫu lập luận:

1. Nêu rõ miền \(D\) và tính chất \(P\).
2. Giả sử không có \(x\in D\) nào thỏa mãn \(P(x)\).
3. Dùng giả thiết và các định lý đã biết để suy luận.
4. Chỉ ra mâu thuẫn cụ thể.
5. Bác bỏ giả sử và kết luận phát biểu tồn tại đúng.

**Lưu ý:** không phải mọi chứng minh phản chứng đều không mang tính xây dựng. Một số chứng minh phản chứng có thể giúp xác định hoặc khôi phục nhân chứng. Điểm phân biệt nằm ở việc chứng minh có cung cấp một nhân chứng cụ thể hay một cách tìm nhân chứng hữu hiệu hay không.

### 2.1. Ví dụ: tồn tại số vô tỉ trong một khoảng

Ta chứng minh tồn tại một số vô tỉ trong khoảng \((0,1)\). Có thể dùng một nhân chứng trực tiếp là \(\sqrt{2}/2\), nhưng để minh họa phản chứng, giả sử không có số vô tỉ nào trong khoảng này.

Khi đó mọi số thực thuộc \((0,1)\) đều phải là số hữu tỉ. Tuy nhiên, \(\sqrt{2}/2\) thuộc \((0,1)\) vì \(1<\sqrt{2}<2\), và nó là số vô tỉ: nếu \(\sqrt{2}/2\) hữu tỉ thì nhân với 2 sẽ cho \(\sqrt{2}\) hữu tỉ, trái với tính vô tỉ của \(\sqrt{2}\).

Ta có mâu thuẫn. Vì vậy tồn tại ít nhất một số vô tỉ trong \((0,1)\).

Ví dụ này minh họa cấu trúc phản chứng, nhưng vẫn có thể đọc ra nhân chứng \(\sqrt{2}/2\) từ lập luận. Do đó, nó không phải ví dụ điển hình của chứng minh tồn tại không mang tính xây dựng.

## 3. Ví dụ kinh điển: hai số vô tỉ có lũy thừa là số hữu tỉ

Ta chứng minh phát biểu:

> Tồn tại hai số vô tỉ \(a,b\) sao cho \(a^b\) là số hữu tỉ.

Đặt:

\[
x=(\sqrt{2})^{\sqrt{2}}.
\]

Ta xét hai trường hợp, dựa trên nguyên lý bài trung (với một mệnh đề bất kỳ, mệnh đề đó hoặc đúng hoặc sai).

**Trường hợp 1: \(x\) là số hữu tỉ.**

Chọn:

\[
a=\sqrt{2},\qquad b=\sqrt{2}.
\]

Cả \(a\) và \(b\) đều vô tỉ, còn:

\[
a^b=(\sqrt{2})^{\sqrt{2}}=x
\]

là số hữu tỉ theo giả thiết của trường hợp này.

**Trường hợp 2: \(x\) là số vô tỉ.**

Chọn:

\[
a=x=(\sqrt{2})^{\sqrt{2}},\qquad b=\sqrt{2}.
\]

Theo giả thiết trường hợp, \(a\) vô tỉ; \(b=\sqrt{2}\) cũng vô tỉ. Khi đó:

\[
\begin{aligned}
a^b
&=\left((\sqrt{2})^{\sqrt{2}}\right)^{\sqrt{2}}\\
&=(\sqrt{2})^{\sqrt{2}\cdot\sqrt{2}}\\
&=(\sqrt{2})^2\\
&=2,
\end{aligned}
\]

là số hữu tỉ.

Trong cả hai trường hợp, ta đều chứng minh được có hai số vô tỉ mà lũy thừa của chúng là số hữu tỉ. Vậy phát biểu tồn tại là đúng.

Điểm đáng chú ý là lập luận không cần xác định trước \(x=(\sqrt{2})^{\sqrt{2}}\) là hữu tỉ hay vô tỉ. Nó chia thành hai khả năng và chỉ ra một cặp phù hợp trong mỗi khả năng. Vì không giải quyết nhánh nào thực sự xảy ra, đây là ví dụ tiêu biểu của chứng minh tồn tại không mang tính xây dựng theo cách trình bày cổ điển.

## 4. Chứng minh tồn tại bằng lập luận đếm

Một nguồn quan trọng của chứng minh tồn tại không mang tính xây dựng là nguyên lý Dirichlet, còn gọi là nguyên lý cái hộp (pigeonhole principle).

**Nguyên lý Dirichlet:** nếu phân \(n+1\) đối tượng vào \(n\) hộp, thì có ít nhất một hộp chứa từ hai đối tượng trở lên.

Nói cách khác, không thể đặt \(n+1\) đối tượng vào \(n\) hộp mà mỗi hộp chứa nhiều nhất một đối tượng. Nếu mọi hộp đều chứa nhiều nhất một đối tượng thì tổng số đối tượng không vượt quá \(n\), trái với giả thiết có \(n+1\) đối tượng.

### 4.1. Ví dụ: hai số có cùng số dư

Cho \(n+1\) số nguyên bất kỳ. Khi chia mỗi số cho \(n\), số dư chỉ có thể là một trong \(n\) giá trị:

\[
0,1,2,\ldots,n-1.
\]

Xem các số dư là \(n\) hộp và \(n+1\) số nguyên là các đối tượng. Theo nguyên lý Dirichlet, có ít nhất hai số có cùng số dư khi chia cho \(n\).

Nếu hai số đó là \(a\) và \(b\), ta có:

\[
a\equiv b\pmod n
\]

hay:

\[
n\mid(a-b).
\]

Lập luận chứng minh cặp số như vậy tồn tại mà không cần biết trước hai số nào trong danh sách có cùng số dư. Khi có dữ liệu cụ thể, ta có thể tìm cặp đó bằng cách tính và nhóm các số dư.

### 4.2. Ví dụ: có hai người trong nhóm cùng tháng sinh

Giả sử một nhóm có 13 người và chỉ xét tháng sinh, không xét ngày. Có 12 tháng trong năm. Xem mỗi tháng là một hộp; 13 người được đặt vào 12 hộp theo tháng sinh. Theo nguyên lý Dirichlet, có ít nhất hai người sinh cùng tháng.

Lập luận đảm bảo sự tồn tại của cặp người đó ngay cả khi chưa biết thông tin tháng sinh của từng người. Đây là kết luận về số lượng và không chỉ ra danh tính cụ thể.

## 5. Chứng minh tồn tại bằng lực lượng tập hợp

Một cách chứng minh tồn tại sâu hơn là so sánh lực lượng của các tập hợp. Ta dùng hai khái niệm:

- Một tập là **đếm được** nếu hữu hạn hoặc có thể liệt kê các phần tử thành một dãy \(a_1,a_2,\ldots\).
- Một tập là **không đếm được** nếu không thể liệt kê toàn bộ phần tử thành một dãy như vậy.

Tập số thực \(\mathbb{R}\) là không đếm được, trong khi tập số hữu tỉ \(\mathbb{Q}\) là đếm được. Từ đó có thể chứng minh tồn tại số thực không hữu tỉ. Tuy nhiên, ta muốn có kết quả mạnh hơn: tồn tại số thực siêu việt.

Một số thực được gọi là **đại số** nếu nó là nghiệm của một đa thức khác không có hệ số nguyên. Một số thực không phải số đại số được gọi là **siêu việt**.

### 5.1. Tập số đại số là đếm được

Mỗi đa thức có hệ số nguyên được xác định bởi một dãy hữu hạn các số nguyên:

\[
p(x)=a_0+a_1x+\cdots+a_dx^d.
\]

Tập các dãy hữu hạn số nguyên là đếm được, nên tập các đa thức hệ số nguyên cũng đếm được. Mỗi đa thức khác không có bậc hữu hạn và do đó chỉ có hữu hạn nghiệm thực.

Vì vậy, tập tất cả nghiệm thực của tất cả đa thức khác không hệ số nguyên là hợp đếm được của các tập hữu hạn. Hợp này vẫn đếm được. Nói cách khác, tập các số thực đại số là đếm được.

### 5.2. Suy ra tồn tại số siêu việt

Tập số thực \(\mathbb{R}\) không đếm được, còn tập số thực đại số chỉ đếm được. Do đó không thể mọi số thực đều là số đại số. Phải có ít nhất một số thực không đại số, tức là một số siêu việt:

\[
\exists x\in\mathbb{R}:\ x\text{ là số siêu việt}.
\]

Lập luận này không nêu ra một giá trị cụ thể của \(x\). Nó chứng minh rằng số siêu việt phải tồn tại bằng cách cho thấy tập số đại số quá nhỏ để chứa toàn bộ \(\mathbb{R}\). Đây là một ví dụ quan trọng của chứng minh tồn tại không mang tính xây dựng.

Ta biết riêng các ví dụ như \(\pi\) và \(e\) là số siêu việt nhờ những định lý sâu hơn. Tuy nhiên, lập luận đếm ở trên tự nó không xác định \(\pi\), \(e\) hay bất kỳ số cụ thể nào.

## 6. Vai trò của nguyên lý bài trung

Trong logic cổ điển, với một mệnh đề \(Q\), nguyên lý bài trung khẳng định:

\[
Q\lor\neg Q.
\]

Chứng minh hai trường hợp như ví dụ lũy thừa ở phần 3 sử dụng nguyên lý này. Ta không cần biết \(Q\) đúng hay sai; chỉ cần chứng minh mục tiêu trong cả hai trường hợp.

Đối với phát biểu tồn tại, cấu trúc thường gặp là:

\[
(Q\rightarrow\exists x\,P(x))
\land
(\neg Q\rightarrow\exists x\,P(x)).
\]

Kết hợp với \(Q\lor\neg Q\), suy ra \(\exists x\,P(x)\).

Trong logic cổ điển, ta cũng có:

\[
\neg\forall x\,\neg P(x)
\equiv
\exists x\,P(x).
\]

Trong các hệ logic xây dựng (constructive logic), phép suy luận từ \(\neg\forall x\,\neg P(x)\) sang \(\exists x\,P(x)\) nói chung không được chấp nhận nếu chưa có thêm thông tin. Vì thế, một chứng minh tồn tại cổ điển có thể không cung cấp được nhân chứng theo yêu cầu của toán học xây dựng.

Không cần áp dụng phân biệt nền tảng này trong mọi bài tập cơ bản, nhưng nó giải thích vì sao một số chứng minh tồn tại được gọi là không mang tính xây dựng.

## 7. Phân biệt tồn tại, tính duy nhất và khả năng tìm kiếm

Ba yêu cầu sau khác nhau:

1. **Tồn tại:** có ít nhất một \(x\) thỏa mãn \(P(x)\):
   \[
   \exists x\,P(x).
   \]
2. **Tồn tại duy nhất:** có đúng một \(x\) thỏa mãn \(P(x)\):
   \[
   \exists x\,(P(x)\land\forall y(P(y)\rightarrow y=x)).
   \]
3. **Tìm được nhân chứng:** có một phương pháp cụ thể tạo ra \(x\) và xác nhận \(P(x)\).

Chứng minh tồn tại không tự động chứng minh tính duy nhất. Tương tự, biết một nghiệm tồn tại không đồng nghĩa đã có thuật toán hiệu quả để tìm nghiệm.

Một chứng minh xây dựng thường cung cấp nhân chứng hoặc phương pháp tạo nhân chứng, nhưng không nhất thiết hiệu quả. Chẳng hạn, một thuật toán vét cạn có thể chắc chắn tìm được nghiệm trong thời gian rất dài. Ngược lại, một chứng minh không mang tính xây dựng có thể bảo đảm nghiệm tồn tại mà không đưa ra cách tính nghiệm.

| Câu hỏi | Điều cần chứng minh |
|---|---|
| Có nghiệm không? | Ít nhất một đối tượng thỏa mãn điều kiện |
| Có đúng một nghiệm không? | Có nghiệm và mọi nghiệm đều bằng nhau |
| Nghiệm là gì? | Xác định một nhân chứng cụ thể |
| Có tìm được nghiệm hiệu quả không? | Có thuật toán với bảo đảm về thời gian/tài nguyên |

## 8. Ứng dụng trong khoa học máy tính

Chứng minh tồn tại không mang tính xây dựng thường được dùng để chứng minh một cấu trúc hoặc một trường hợp đặc biệt buộc phải xuất hiện.

### 8.1. Chứng minh có va chạm trong hàm băm

Giả sử một hàm băm ánh xạ \(N+1\) khóa khác nhau vào \(N\) giá trị băm có thể có:

\[
h:K\rightarrow\{0,1,\ldots,N-1\}.
\]

Theo nguyên lý Dirichlet, tồn tại hai khóa khác nhau \(k_1,k_2\) sao cho:

\[
k_1\ne k_2,\qquad h(k_1)=h(k_2).
\]

Đây là chứng minh rằng va chạm tồn tại khi số khóa đầu vào lớn hơn số giá trị băm đầu ra. Lập luận không chỉ ra trước cặp khóa va chạm. Trong hệ thống thực tế, ta có thể lưu các khóa theo giá trị băm để phát hiện một cặp cụ thể.

### 8.2. Chứng minh có hai phần tử trùng giá trị

Nếu lưu \(n+1\) giá trị nguyên trong một miền chỉ có \(n\) giá trị khác nhau, ít nhất hai phần tử phải trùng giá trị. Đây là kết luận trực tiếp từ nguyên lý Dirichlet.

Kết quả này hữu ích khi kiểm tra giới hạn của mã định danh, phân vùng dữ liệu hoặc ánh xạ từ tập đầu vào lớn sang không gian nhãn nhỏ. Nếu cần phát hiện cặp trùng trong chương trình, ta vẫn phải thiết kế cấu trúc dữ liệu hoặc thuật toán để tìm cặp đó.

### 8.3. Chứng minh một đồ thị có đỉnh bậc cao

Trong đồ thị vô hướng đơn có \(n\) đỉnh và \(m\) cạnh, tổng bậc các đỉnh bằng \(2m\):

\[
\sum_{v\in V}\deg(v)=2m.
\]

Do đó, bậc trung bình là \(2m/n\). Phải tồn tại ít nhất một đỉnh có bậc không nhỏ hơn bậc trung bình:

\[
\exists v\in V:\deg(v)\ge\frac{2m}{n}.
\]

Nếu mọi đỉnh đều có bậc nhỏ hơn \(2m/n\), tổng bậc sẽ nhỏ hơn \(2m\), trái với định lý bắt tay. Lập luận này đảm bảo có một đỉnh đủ bậc mà không cần xác định trước đỉnh nào.

## 9. Khi nào nên dùng và giới hạn của phương pháp

Chứng minh tồn tại không mang tính xây dựng phù hợp khi mục tiêu là khẳng định một cấu trúc phải có mặt, chứng minh giới hạn hoặc loại trừ khả năng “không có đối tượng nào”. Một số tình huống thường gặp:

- Dùng nguyên lý Dirichlet để chứng minh có va chạm hoặc có hai đối tượng cùng thuộc một nhóm.
- Dùng phản chứng để chứng minh một nghiệm hoặc một cấu trúc phải tồn tại.
- Dùng so sánh lực lượng để chứng minh một tập hợp không thể được liệt kê hết bởi một dãy.
- Dùng lập luận chia trường hợp để chứng minh một trong nhiều khả năng phải thỏa mãn mục tiêu.

Phương pháp này có giới hạn khi bài toán yêu cầu triển khai:

- Nếu cần một giá trị cụ thể, phải có thêm bước tìm hoặc xác định nhân chứng.
- Nếu cần thuật toán, phải chứng minh quy trình tìm kiếm dừng và trả về kết quả đúng.
- Nếu cần hiệu năng, phải phân tích thời gian và bộ nhớ của quy trình tìm nhân chứng.
- Nếu cần tính duy nhất, phải chứng minh mọi nhân chứng đều trùng nhau.

Trong đặc tả phần mềm, câu “tồn tại một bản ghi phù hợp” là một điều kiện logic. Nhưng để xử lý bản ghi đó, chương trình cần truy vấn hoặc thuật toán tìm kiếm cụ thể. Chứng minh tồn tại không thay thế phần thiết kế này.

## 10. Quy trình viết một chứng minh tồn tại không mang tính xây dựng

Khi giải một bài toán, có thể thực hiện theo các bước:

1. **Viết rõ mục tiêu:** xác định miền \(D\) và tính chất \(P(x)\) trong phát biểu \(\exists x\in D:P(x)\).
2. **Kiểm tra khả năng xây dựng:** xem có thể chọn ngay một nhân chứng hoặc tạo nhân chứng bằng một quy trình đơn giản không.
3. **Chọn nguyên lý phù hợp:** phản chứng, nguyên lý Dirichlet, chia trường hợp, so sánh lực lượng hoặc một định lý tồn tại đã biết.
4. **Nêu đầy đủ giả thiết:** số lượng đối tượng, miền giá trị, điều kiện hữu hạn/vô hạn và các định lý được phép dùng.
5. **Nối lập luận với mục tiêu:** chỉ ra vì sao kết quả trung gian buộc phải có đối tượng thỏa mãn \(P\).
6. **Đánh giá nhân chứng:** nói rõ chứng minh có chỉ ra nhân chứng hay chỉ đảm bảo sự tồn tại.
7. **Liên hệ yêu cầu tính toán:** nếu cần triển khai, xác định thêm cách tìm, điều kiện dừng và độ phức tạp.

Một bài chứng minh tốt phải làm rõ bước nào tạo ra mâu thuẫn hoặc bước nào buộc số lượng vượt quá giới hạn. Chỉ viết “theo nguyên lý Dirichlet” mà không nêu số đối tượng và số hộp sẽ khiến lập luận thiếu căn cứ.

## 11. Bài tập tự kiểm tra

**Câu 1.** Phân biệt chứng minh xây dựng và chứng minh tồn tại không mang tính xây dựng. Chứng minh tồn tại có nhất thiết phải chứng minh tính duy nhất không?

**Câu 2.** Có 25 số nguyên bất kỳ. Hãy chứng minh tồn tại hai số có cùng số dư khi chia cho 24.

**Câu 3.** Một hệ thống ánh xạ 101 mã người dùng khác nhau vào 100 mã nhóm. Hãy chứng minh có ít nhất hai người dùng nhận cùng mã nhóm.

**Câu 4.** Giải thích vì sao lập luận tập số đại số đếm được còn tập số thực không đếm được dẫn đến kết luận tồn tại số siêu việt.

**Câu 5.** Trong đồ thị vô hướng đơn có \(n\) đỉnh và \(m\) cạnh, hãy chứng minh tồn tại đỉnh có bậc ít nhất \(2m/n\).

**Câu 6.** Một chứng minh đã cho biết có ít nhất một phần tử trong mảng thỏa mãn điều kiện \(P\), nhưng không nêu chỉ số. Có thể kết luận chương trình đã biết phần tử đó ở vị trí nào không? Vì sao?

### Gợi ý đáp án

1. Chứng minh xây dựng đưa ra nhân chứng cụ thể hoặc cách tạo nhân chứng; chứng minh không mang tính xây dựng chỉ suy ra sự tồn tại. Tồn tại không kéo theo duy nhất.
2. Có 24 số dư có thể có: \(0\) đến \(23\). Đưa 25 số vào 24 nhóm theo số dư; nguyên lý Dirichlet bảo đảm hai số cùng nhóm.
3. Có 101 đối tượng và 100 hộp mã nhóm, nên ít nhất hai đối tượng vào cùng một hộp.
4. Nếu mọi số thực đều đại số thì \(\mathbb{R}\) sẽ đếm được, trái với tính không đếm được của \(\mathbb{R}\). Vì vậy phần bù của tập số đại số trong \(\mathbb{R}\) không rỗng.
5. Tổng bậc bằng \(2m\). Nếu mọi đỉnh có bậc nhỏ hơn \(2m/n\), tổng bậc sẽ nhỏ hơn \(2m\), mâu thuẫn.
6. Không. Kết quả chỉ khẳng định một chỉ số thỏa mãn tồn tại; cần thêm thuật toán hoặc dữ liệu để tìm và xác định chỉ số đó.

## Kết luận

Chứng minh tồn tại không mang tính xây dựng cho phép kết luận rằng một đối tượng thỏa mãn điều kiện phải tồn tại mà không cần chỉ ra ngay đối tượng đó. Ta có thể dùng phản chứng, chia trường hợp, nguyên lý Dirichlet hoặc so sánh lực lượng tập hợp để thiết lập kết luận. Trong khoa học máy tính, những chứng minh này hữu ích để khẳng định có va chạm, phần tử trùng hoặc cấu trúc có tính chất nhất định. Khi cần triển khai, vẫn phải giải quyết riêng việc tìm nhân chứng, kiểm tra tính đúng và đánh giá hiệu năng.
