# Giới hạn của việc mã hóa đối tượng bằng chuỗi hữu hạn

Một máy tính lưu và truyền các chuỗi ký hiệu hữu hạn. Điều đó cho phép biểu diễn chính xác rất nhiều đối tượng, kể cả số nguyên lớn tùy ý hoặc những đối tượng vô hạn có quy luật mô tả ngắn. Tuy nhiên, một hệ mã hữu hạn không thể cung cấp một mô tả riêng cho mọi đối tượng của một tập không đếm được.

Giới hạn cần được phân biệt theo mục tiêu: mã có độ dài cố định hay được dài tùy ý nhưng hữu hạn, phải khôi phục chính xác hay chỉ xấp xỉ, và việc mã hóa–giải mã có cần thực hiện bằng thuật toán không.

Bài học thuộc chương **Lực lượng và vô hạn**, dùng hàm, song ánh và nguyên lý đếm để làm rõ những khả năng và giới hạn đó trong khoa học máy tính.

## 1. Mô hình một hệ mã

Cho bảng chữ cái hữu hạn \(\Sigma\). Tập:

\[
\Sigma^*
\]

gồm mọi chuỗi hữu hạn trên \(\Sigma\), kể cả chuỗi rỗng.

Giả sử \(A\) là tập đối tượng cần biểu diễn. Một hàm mã hóa có dạng:

\[
E:A\rightarrow\Sigma^*.
\]

Một hàm giải mã trên tập mã hợp lệ \(C\subseteq\Sigma^*\) có dạng:

\[
D:C\rightarrow A.
\]

Muốn khôi phục chính xác mọi đầu vào, cần:

\[
\boxed{D(E(a))=a\quad\text{với mọi }a\in A.}
\]

Điều này cũng đòi \(E(a)\in C\).

### Mã hóa không mất dữ liệu phải đơn ánh

Nếu \(E(a)=E(b)\), áp dụng \(D\) cho hai vế:

\[
a=D(E(a))=D(E(b))=b.
\]

Vì vậy \(E\) phải đơn ánh. Hai đối tượng khác nhau không được có cùng mã nếu chỉ dùng mã đó để khôi phục chính xác.

Một hàm biến đổi có mất dữ liệu có thể gộp nhiều đối tượng vào cùng kết quả, nhưng khi đó không có cùng cam kết khôi phục nguyên bản.

## 2. Mã có độ dài cố định và mã hữu hạn tùy ý

Với bảng chữ cái nhị phân, có:

\[
|\{0,1\}^b|=2^b
\]

chuỗi dài đúng \(b\) bit.

Tập mọi chuỗi dài không quá \(b\) bit, kể cả chuỗi rỗng, có:

\[
1+2+\cdots+2^b=2^{b+1}-1
\]

phần tử.

Nếu không có một cận chung cho độ dài, nhưng mỗi mã riêng vẫn hữu hạn, ta có tập:

\[
\{0,1\}^*.
\]

Tập này vô hạn đếm được: liệt kê theo độ dài tăng dần, rồi theo thứ tự từ điển trong từng độ dài.

| Ràng buộc mã | Số mã có thể có |
|---|---|
| Đúng \(b\) bit | \(2^b\), hữu hạn |
| Không quá \(b\) bit | \(2^{b+1}-1\), hữu hạn |
| Mỗi mã hữu hạn, không có cận độ dài chung | Vô hạn đếm được |

Bảng xét mỗi mã như một chuỗi độc lập có độ dài xác định. Nếu ghép nhiều mã thành một luồng, còn cần quy tắc nhận biết ranh giới từng mã.

Đổi sang một bảng chữ cái hữu hạn khác không làm thay đổi kết luận đếm được của tập mọi chuỗi hữu hạn. Một bảng chữ cái chỉ có một ký hiệu vẫn cho các chuỗi theo độ dài \(0,1,2,\ldots\); bảng chữ cái rỗng chỉ cho chuỗi rỗng.

## 3. Điều kiện về lực lượng để có mã hữu hạn chính xác

Giả sử \(\Sigma\) hữu hạn và không rỗng. Nếu có mã hóa không mất dữ liệu:

\[
E:A\rightarrow\Sigma^*,
\]

thì \(A\) có nhiều nhất đếm được phần tử, vì nó được nhúng đơn ánh vào một tập đếm được.

Ngược lại, nếu \(A\) có nhiều nhất đếm được phần tử, về mặt tập hợp có thể gán mã hữu hạn riêng cho từng đối tượng. Chẳng hạn, đánh số các phần tử bằng những số tự nhiên thích hợp, rồi dùng độ dài chuỗi một ký hiệu hoặc một biểu diễn nhị phân để mã hóa chỉ số.

Vì vậy, ở mức tồn tại tập hợp:

\[
\boxed{A\text{ có mã hữu hạn chính xác riêng biệt}
\quad\Longleftrightarrow\quad
A\text{ có nhiều nhất đếm được phần tử}.}
\]

Phát biểu này chưa bảo đảm có thuật toán hiệu quả để tìm mã, nhận biết mã hợp lệ hoặc giải mã. Những yêu cầu tính toán cần được đặt thêm.

### Cho phép nhiều mã cho một đối tượng không vượt được giới hạn

Một đối tượng có thể có nhiều cách viết, như số hữu tỉ \(1/2\) và \(2/4\). Điều đó không làm một mã có hai ý nghĩa cạnh tranh; mỗi cách viết vẫn được giải mã xác định.

Nhưng ảnh của tập mã đếm được qua một hàm giải mã vẫn có nhiều nhất đếm được phần tử. Cho phép nhiều mã cho cùng đối tượng không giúp phủ hết một tập không đếm được.

## 4. Những đối tượng có mã hữu hạn chính xác

### Số nguyên lớn tùy ý

Mỗi số nguyên có một biểu diễn dấu và chữ số hữu hạn. Không có cận chung cho độ dài, nhưng mỗi số cụ thể vẫn có một mã hữu hạn.

Điều này không có nghĩa một vùng lưu trữ \(b\) bit cố định chứa được mọi số nguyên. Mô hình cho phép độ dài mã tăng theo đối tượng.

### Số hữu tỉ

Một số hữu tỉ được biểu diễn bằng cặp số nguyên \((p,q)\), với \(q>0\), chẳng hạn dùng định dạng tử–mẫu.

Để có dạng chuẩn duy nhất, có thể yêu cầu \(\gcd(p,q)=1\). Dù \(1/3\) có khai triển thập phân vô hạn tuần hoàn, cặp \((1,3)\) vẫn là một mô tả hữu hạn chính xác.

### Tập con hữu hạn của N

Có thể sắp phần tử tăng dần và viết thành danh sách có dấu phân tách. Ví dụ, \(\{2,5,9\}\) có thể được mã hóa bằng chuỗi tương ứng với danh sách `[2,5,9]`; tập rỗng dùng `[]`.

Định dạng cần quy định rõ cú pháp và cách đọc. Khi đã có quy tắc cố định, mỗi tập hữu hạn có một mã hữu hạn.

### Một số đối tượng vô hạn có quy luật

Tập số chẵn có thể được mô tả bằng điều kiện:

\[
\{2n:n\in\mathbb N\}.
\]

Dãy toàn bit 0 cũng có một mô tả ngắn. Đối tượng vô hạn không nhất thiết cần ghi từng phần tử trong một mã; một quy tắc hữu hạn có thể xác định nó.

Tuy nhiên, từ những ví dụ này không được suy ra mọi đối tượng vô hạn đều có một quy tắc hữu hạn như vậy.

## 5. Vì sao không thể mã hóa mọi dãy bit vô hạn?

Tập dãy bit vô hạn:

\[
B=\{0,1\}^{\mathbb N}
\]

không đếm được. Nhắc lại ý tưởng chứng minh: nếu có danh sách \(b_0,b_1,\ldots\), định nghĩa:

\[
d(n)=1-b_n(n).
\]

Dãy \(d\) vẫn là một dãy bit nhưng khác dòng \(n\) ở tọa độ \(n\). Do đó mọi danh sách theo chỉ số tự nhiên đều bỏ sót một dãy.

Trong khi đó, tập mọi mã hữu hạn \(\Sigma^*\) đếm được. Vì vậy không có mã hóa hữu hạn không mất dữ liệu cho **toàn bộ** \(B\) trong cùng một hệ mã.

Tương tự, tập mọi tập con của \(\mathbb N\) tương ứng với các dãy đặc trưng 0–1, nên không thể tất cả đều có mô tả hữu hạn riêng biệt trong một hệ giải mã cố định.

Điều được loại bỏ là khả năng phủ hết toàn bộ tập. Một số dãy vô hạn riêng lẻ vẫn có mã ngắn, như dãy toàn 0 hoặc dãy luân phiên 0, 1.

## 6. Số thực và mô tả hữu hạn

Tập số thực không đếm được. Có thể nối điều này với dãy bit bằng cách gán:

\[
b\longmapsto r_b=\sum_{n=0}^{\infty}\frac{2b(n)}{3^{n+1}}.
\]

Mỗi giá trị nằm trong \([0,1]\). Hai dãy khác nhau cho hai số khác nhau: nếu vị trí khác đầu tiên là \(k\), chênh lệch do chữ số đó là \(2/3^{k+1}\), còn tổng mức bù tối đa của toàn bộ phần đuôi chỉ là \(1/3^{k+1}\). Vì vậy chênh lệch không thể bị triệt tiêu.

Ta có một đơn ánh từ tập dãy bit không đếm được vào \([0,1]\), nên \([0,1]\) và \(\mathbb R\) không đếm được.

Do đó một hệ mô tả hữu hạn trên bảng chữ cái hữu hạn không thể có một mã chính xác riêng cho mỗi số thực.

### Một số vô tỉ vẫn có biểu thức hữu hạn

Biểu thức `sqrt(2)` có thể xác định chính xác \(\sqrt2\) khi ngôn ngữ đã quy định ý nghĩa căn không âm. Việc số đó có khai triển thập phân vô hạn không ngăn một biểu thức hữu hạn xác định nó.

Nhưng tập tất cả biểu thức hữu hạn trong một ngôn ngữ cố định vẫn đếm được. Dù ngôn ngữ mô tả được nhiều số thực quen thuộc, nó không thể mô tả chính xác mọi số thực.

### Không thể giấu thông tin trong ngữ cảnh không được tính đến

Nếu cùng mã `x` được gán ý nghĩa khác nhau theo một bảng tra bên ngoài, bảng tra hoặc tham số ngữ cảnh là một phần của thông tin cần để giải mã. Muốn đánh giá giới hạn mã hóa, phải xác định cả hệ giải nghĩa đã cố định và những dữ liệu thay đổi được truyền kèm.

Một mã ngắn chỉ có ý nghĩa xác định khi người nhận có đủ quy tắc và dữ liệu mà nó dựa vào.

## 7. Biểu diễn bằng chương trình tạo xấp xỉ

Một số thực có thể được biểu diễn bằng một quy trình tạo xấp xỉ ngày càng chính xác, thay vì một chuỗi chứa toàn bộ chữ số.

Một yêu cầu điển hình là chương trình nhận \(n\in\mathbb N\) và trả số hữu tỉ \(q_n\) sao cho:

\[
|q_n-x|\le2^{-n}.
\]

Nếu một chương trình hữu hạn đáp ứng điều này và kết thúc với mọi \(n\), nó cung cấp một cách tính số thực \(x\) đến độ chính xác tùy ý.

Một chương trình đáp ứng ràng buộc như vậy không thể cùng xác định hai số thực khác nhau. Nếu nó dùng cho cả \(x\) và \(y\), ta có:

\[
|x-y|\le|x-q_n|+|q_n-y|\le2^{1-n}
\]

với mọi \(n\), buộc \(x=y\).

Chỉ có nhiều nhất đếm được chương trình hữu hạn. Vì vậy các số thực có thể được tính theo một mô hình chương trình hữu hạn như thế có nhiều nhất đếm được phần tử, trong khi \(\mathbb R\) không đếm được. Không phải mọi số thực đều có một chương trình tạo xấp xỉ với bảo đảm này.

Cần phân biệt “có một chương trình cho mọi mức chính xác” với “có thể chọn một xấp xỉ hữu hạn tại một mức chính xác đã cho”. Câu thứ hai có yêu cầu yếu hơn.

## 8. Xấp xỉ hữu hạn không mâu thuẫn với tính không đếm được

Xét các số thực trong \([0,1]\). Với \(b\ge1\), chia đoạn thành \(2^b\) ô có độ dài \(2^{-b}\). Gán cho mỗi ô một mã \(b\) bit và giải mã về đầu mút trái của ô. Điểm 1 được gán vào ô cuối.

Mỗi số thực được đưa về một trong hữu hạn giá trị lưới, và sai số thỏa:

\[
|x-\widehat x|\le2^{-b}.
\]

Nhiều số trong cùng ô có cùng mã. Vì vậy đây là mã hóa có mất thông tin, không có cam kết khôi phục đúng \(x\).

Với \(b=2\), bốn giá trị giải mã có thể là:

\[
0,\frac14,\frac12,\frac34.
\]

Mã của một số như 0.87 có thể giải mã thành 0.75, với sai số 0.12 không vượt quá 0.25.

Bằng cách tăng \(b\), có thể giảm chặn sai số. Nhưng tại mỗi độ dài hữu hạn cố định, vẫn có nhiều đầu vào chung mã. Mức chính xác hữu hạn và biểu diễn chính xác mọi số thực là hai mục tiêu khác nhau.

## 9. Giới hạn số bit khi mã hóa một tập hữu hạn

Giả sử có \(M\ge1\) đối tượng phân biệt và mọi mã phải dài đúng \(b\) bit. Đơn ánh yêu cầu:

\[
M\le2^b.
\]

Do đó:

\[
\boxed{b\ge\lceil\log_2M\rceil.}
\]

Ví dụ, 300 đối tượng không thể có mã 8 bit khác nhau vì chỉ có 256 mã. Cần ít nhất 9 bit nếu dùng cùng một độ dài cố định.

Đây là một điều kiện về dung lượng. Một định dạng thực tế còn có thể cần bit cho cấu trúc, phát hiện lỗi hoặc những yêu cầu khác. Các phần đó cũng thuộc mã được lưu hoặc truyền theo đặc tả.

Nếu cho phép các mã có độ dài khác nhau, không được dùng nguyên xi số lượng \(2^b\) cho tập mọi mã dài không quá \(b\); số lượng khi ấy là \(2^{b+1}-1\), trước khi xét các ràng buộc bổ sung của định dạng.

## 10. Không thể nén ngắn hơn mọi chuỗi cùng độ dài

Xét một phép nén không mất dữ liệu cho tất cả chuỗi dài đúng \(n\ge1\) bit. Có \(2^n\) đầu vào khác nhau.

Giả sử mọi đầu ra đều ngắn hơn \(n\) bit. Số chuỗi đầu ra có thể có là:

\[
1+2+\cdots+2^{n-1}=2^n-1.
\]

Không thể ánh xạ đơn ánh \(2^n\) đầu vào vào chỉ \(2^n-1\) mã. Theo nguyên lý Dirichlet, có hai đầu vào chung đầu ra, làm việc giải nén chính xác cả hai trở nên không thể.

Vậy không tồn tại một bộ nén không mất dữ liệu làm mọi chuỗi \(n\) bit ngắn hơn \(n\) bit.

Kết luận không phủ nhận khả năng nén tốt nhiều loại dữ liệu có cấu trúc. Nó chỉ loại một bảo đảm áp dụng cho **mọi** chuỗi cùng độ dài.

Nếu thông tin bổ sung được dùng để phân biệt đầu vào, phải tính nó vào toàn bộ dữ liệu cần để giải mã, thay vì chỉ đếm một phần được gọi là nội dung nén.

## 11. Tồn tại mã chưa bảo đảm có bộ mã hóa hữu hiệu

Lực lượng trả lời câu hỏi có đủ chuỗi để gán mã hay không. Một hệ thực hiện được còn cần nhiều điều kiện:

- Có cách tính mã từ đối tượng đầu vào theo biểu diễn đang dùng.
- Có cách nhận biết hoặc xử lý những mã được phép.
- Có quy tắc giải mã xác định và kết thúc trên miền đã cam kết.
- Có biểu diễn đầu ra phù hợp với đối tượng được khôi phục.
- Có giới hạn tài nguyên đáp ứng yêu cầu của bài toán.

Việc một tập có nhiều nhất đếm được phần tử chỉ giải quyết trở ngại về lực lượng. Nó chưa tự tạo các thủ tục trên hoặc bảo đảm chúng nhanh.

Ngược lại, nếu tập đích không đếm được, không thể khắc phục giới hạn mã hữu hạn chính xác cho toàn bộ tập chỉ bằng việc chọn thuật toán tốt hơn, khi vẫn giữ cùng các giả thiết về hệ mã hữu hạn.

## 12. Mã chuẩn và nhiều cách biểu diễn

Một hàm giải mã có thể chấp nhận nhiều mã cho cùng đối tượng. Ví dụ, một định dạng số có thể cho cả `1/2` và `2/4` cùng giải mã về một số hữu tỉ.

Điều này vẫn xác định nếu mỗi mã riêng có một ý nghĩa duy nhất. **Dạng chuẩn** là một quy tắc chọn một mã đại diện cho mỗi đối tượng, chẳng hạn phân số tối giản có mẫu dương.

Dạng chuẩn hữu ích cho việc so sánh, lưu khóa hoặc loại cách viết lặp, nhưng nó không làm tăng số đối tượng có thể mô tả. Tập mã hữu hạn vẫn có nhiều nhất đếm được phần tử.

Cũng cần giữ khác biệt giữa mã và đối tượng: chuỗi `00` và `0` là hai chuỗi khác nhau, dù một cách giải nghĩa số có thể gán cả hai cùng giá trị 0.

## 13. Một khung đặc tả để tránh hiểu sai giới hạn

Trước khi thiết kế mã, có thể viết:

\[
E:A\rightarrow C,
\qquad D:C_{valid}\rightarrow A,
\]

và chọn mục tiêu:

### Khôi phục chính xác

\[
D(E(a))=a.
\]

Khi đó cần đơn ánh và đủ số mã.

### Khôi phục theo một quan hệ tương đương

Nếu chỉ cần giữ loại thông tin nào đó, có thể yêu cầu:

\[
D(E(a))\sim a.
\]

Những đối tượng cùng lớp được phép chung kết quả. Cần xác định rõ quan hệ \(\sim\) và thông tin bị bỏ.

### Xấp xỉ theo sai số

Với một khoảng cách hoặc sai số \(d\), có thể yêu cầu:

\[
d(D(E(a)),a)\le\varepsilon.
\]

Khi đó cần nêu miền đầu vào, cách đo sai số và \(\varepsilon\), thay vì diễn đạt như một mã chính xác.

Mỗi mục tiêu dẫn đến nghĩa vụ khác nhau. Một phép chuẩn hóa văn bản, một bộ nén không mất dữ liệu và một phép lượng tử hóa số không có cùng cam kết khôi phục.

## 14. Những lỗi thường gặp

### Đồng nhất hữu hạn mỗi mã với hữu hạn toàn hệ

Có vô hạn mã hữu hạn nếu không có cận chung cho độ dài. Chúng đủ cho một tập vô hạn đếm được, dù một độ dài cố định chỉ có hữu hạn mã.

### Cho rằng mọi đối tượng vô hạn đều cần mã vô hạn

Một quy tắc hữu hạn có thể mô tả một đối tượng vô hạn, như dãy toàn 0. Giới hạn lực lượng nói rằng không thể làm vậy cho mọi đối tượng trong một tập không đếm được.

### Cho rằng mọi số vô tỉ đều không có mô tả hữu hạn

Biểu thức căn bậc hai của 2 là một mô tả hữu hạn chính xác theo ngữ nghĩa đã quy định. Không đếm được là tính chất của cả tập số thực, không phải một quy tắc cấm mô tả từng số vô tỉ quen thuộc.

### Dùng xấp xỉ như thể có thể giải mã nguyên bản

Một mã lưới có thể cung cấp chặn sai số nhưng gộp nhiều đầu vào. Không có đủ thông tin để xác định duy nhất số ban đầu trong ô.

### Quên thông tin phụ của định dạng

Độ dài, bảng tra, tham số mô hình hoặc dữ liệu phục hồi có thể mang thông tin phân biệt đầu vào. Khi phân tích dung lượng, cần xác định toàn bộ những gì người giải mã nhận.

### Suy hiệu quả thuật toán từ tính đếm được

Có đủ mã về mặt số lượng chưa chứng minh một quy trình tìm mã, giải mã hoặc kiểm tra hợp lệ có thể được thực hiện với tài nguyên mong muốn.

## 15. Bài tập có lời giải

### Bài 1: Mã cố định

Có thể gán mã 8 bit khác nhau cho 300 đối tượng không?

**Lời giải:** Không, vì \(2^8=256<300\). Với độ dài cố định, ít nhất cần 9 bit vì \(2^9=512\).

### Bài 2: Nén mọi chuỗi 3 bit

Có thể nén không mất dữ liệu mọi chuỗi 3 bit thành chuỗi ngắn hơn 3 bit không?

**Lời giải:** Không. Có 8 đầu vào, nhưng chỉ có \(1+2+4=7\) chuỗi ngắn hơn 3 bit. Hai đầu vào phải trùng mã, trái với khôi phục chính xác.

### Bài 3: Chuỗi hữu hạn và vô hạn

Có thể dùng chính chuỗi hữu hạn làm mã cho nó. Vì sao điều này không tạo mã hữu hạn cho mọi dãy bit vô hạn?

**Lời giải:** Hai tập đối tượng khác nhau. Tập chuỗi hữu hạn đếm được và có mã đồng nhất. Tập dãy bit vô hạn không đếm được, nên không thể có đơn ánh vào tập mã hữu hạn.

### Bài 4: Hai mã cùng một số

Một bộ giải mã đọc `1/2` và `2/4` đều thành cùng số hữu tỉ. Điều đó có làm nó không xác định không?

**Lời giải:** Không. Mỗi mã riêng vẫn có đúng một ý nghĩa. Điều bị cấm với khôi phục chính xác là hai đối tượng đầu vào khác nhau được bộ mã hóa gán cùng một mã. Nhiều mã cùng giải về một đối tượng có thể được cho phép.

### Bài 5: Số vô tỉ có biểu thức ngắn

Biểu thức `sqrt(2)` có bác bỏ giới hạn về mô tả hữu hạn số thực không?

**Lời giải:** Không. Nó mô tả một số cụ thể. Tập mọi biểu thức hữu hạn vẫn đếm được, trong khi tập mọi số thực không đếm được, nên còn những số không có mô tả trong cùng hệ đó.

### Bài 6: Sai số của mã lưới

Dùng bốn mã 2 bit cho các giá trị \(0,1/4,1/2,3/4\), giải mã 0.87 về 0.75. Đây có phải khôi phục chính xác không?

**Lời giải:** Không. Sai số là 0.12, đáp ứng chặn 0.25 của mô hình lưới nhưng không bằng 0. Nhiều số trong ô cuối có cùng mã, nên không thể biết duy nhất đầu vào gốc.

## 16. Cách dùng giới hạn mã hóa trong một bài toán cụ thể

Hãy xác định tập đối tượng, tập mã, độ dài cho phép và cam kết khôi phục. Nếu cần chính xác, kiểm tra đơn ánh và lực lượng; nếu chỉ cần xấp xỉ hoặc giữ một lớp thông tin, viết rõ sai số hoặc quan hệ tương đương được chấp nhận.

Sau đó kiểm tra riêng các thủ tục mã hóa, giải mã và chi phí thực hiện. Cách tách các câu hỏi này giúp nhận ra một thiết kế đang gặp giới hạn số lượng mã, đang làm mất thông tin theo chủ đích hay còn thiếu một thuật toán đáp ứng đặc tả.