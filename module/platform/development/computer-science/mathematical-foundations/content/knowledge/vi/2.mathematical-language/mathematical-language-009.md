# Đọc phát biểu có nhiều giả thiết và ràng buộc

Trong toán học, một phát biểu có thể đồng thời nêu miền của biến, nhiều giả thiết, điều kiện phụ và kết luận. Nếu bỏ sót một giả thiết hoặc hiểu sai quan hệ giữa các điều kiện, ta có thể chứng minh một điều khác với điều đề bài yêu cầu. Vì vậy, đọc chính xác cấu trúc của phát biểu là một kỹ năng nền tảng để học logic, tập hợp, quan hệ, hàm và chứng minh trong khoa học máy tính.

Bài học này hướng dẫn cách tách một phát biểu thành miền xét, giả thiết, ràng buộc và kết luận; diễn giải các từ nối logic và lượng từ; xác định phạm vi của từng điều kiện; rồi biểu diễn tập các trường hợp thỏa mãn. Các kỹ năng đó cũng được dùng khi đọc đặc tả chương trình, điều kiện đầu vào và yêu cầu về kết quả.

## 1. Phát biểu, mệnh đề và điều kiện

**Mệnh đề** là một câu khẳng định có giá trị đúng hoặc sai. Ví dụ:

- “Số 8 là số chẵn” là mệnh đề đúng.
- “Số 9 chia hết cho 2” là mệnh đề sai.

Một câu có biến chưa được xác định thường chưa có giá trị đúng hoặc sai cụ thể. Chẳng hạn, “\(n\) là số chẵn” phụ thuộc vào giá trị của \(n\). Ta gọi đây là một **mệnh đề chứa biến** hay một vị từ, có thể ký hiệu \(Even(n)\).

Để đọc một phát biểu có nhiều điều kiện, trước hết hãy xác định:

1. **Miền xét:** biến được lấy từ tập nào, chẳng hạn \(\mathbb{Z}\), \(\mathbb{N}\), hoặc một tập hữu hạn.
2. **Giả thiết:** những điều kiện được cho là đúng trong phạm vi phát biểu.
3. **Ràng buộc:** các giới hạn bổ sung đối với giá trị hoặc đối tượng đang xét.
4. **Kết luận hoặc yêu cầu:** điều cần chứng minh, tìm ra hoặc kiểm tra.

Không phải câu nào cũng nêu riêng cả bốn phần. Có khi miền xét được ngầm hiểu từ ngữ cảnh; có khi đề bài chỉ yêu cầu tìm các giá trị thỏa một nhóm ràng buộc mà không có kết luận dạng định lý.

Ví dụ:

> Cho \(n\) là số nguyên dương và chia hết cho 4. Chứng minh \(n\) là số chẵn.

Ta tách được:

- Miền xét: \(n\in\mathbb{Z}\).
- Ràng buộc về dấu: \(n>0\).
- Giả thiết về chia hết: \(4\mid n\).
- Kết luận: \(2\mid n\).

Phát biểu có thể viết gọn bằng ký hiệu:

\[
\forall n\in\mathbb{Z},\quad
((n>0)\land(4\mid n))\Rightarrow(2\mid n)
\]

Ký hiệu \(4\mid n\) có nghĩa là 4 chia hết \(n\). Hai điều kiện \(n>0\) và \(4\mid n\) được nối bằng \(\land\), tức là **đồng thời phải đúng**. Dấu \(\Rightarrow\) nối toàn bộ giả thiết với kết luận.

## 2. Phân biệt giả thiết và kết luận

Một phát biểu dạng “nếu ... thì ...” thường có cấu trúc:

\[
P\Rightarrow Q
\]

Trong đó \(P\) là giả thiết và \(Q\) là kết luận. Nếu \(P\) gồm nhiều điều kiện, cần đọc toàn bộ nhóm điều kiện trước dấu “thì”.

Ví dụ:

> Nếu \(n\) là số nguyên, \(n>0\) và \(n\) chia hết cho 4 thì \(n\) là số chẵn.

Có thể đặt:

\[
P(n)=(n\in\mathbb{Z})\land(n>0)\land(4\mid n)
\]

\[
Q(n)=(2\mid n)
\]

Phát biểu là \(P(n)\Rightarrow Q(n)\). Điều đó có nghĩa: với mọi \(n\) thuộc miền xét, nếu tất cả điều kiện trong \(P(n)\) đều đúng thì \(Q(n)\) phải đúng.

### Không tự đảo chiều mệnh đề kéo theo

Từ \(P\Rightarrow Q\) không thể tự động suy ra \(Q\Rightarrow P\). Phát biểu đảo chiều là một khẳng định riêng và có thể sai.

Ví dụ:

- Đúng: nếu một số nguyên chia hết cho 4 thì số đó chẵn.
- Sai: nếu một số nguyên chẵn thì số đó chia hết cho 4.

Số 6 là số chẵn nhưng không chia hết cho 4, nên \(n=6\) là phản ví dụ cho phát biểu thứ hai.

Các cách diễn đạt gần nhau cần được phân biệt:

| Cách diễn đạt | Ký hiệu | Ý nghĩa |
|---|---|---|
| Nếu \(P\) thì \(Q\) | \(P\Rightarrow Q\) | \(P\) đủ để suy ra \(Q\) |
| \(P\) chỉ khi \(Q\) | \(P\Rightarrow Q\) | \(Q\) là điều kiện cần của \(P\) |
| \(P\) nếu \(Q\) | \(Q\Rightarrow P\) | \(Q\) là điều kiện đủ để có \(P\) |
| \(P\) khi và chỉ khi \(Q\) | \(P\Leftrightarrow Q\) | Cả hai chiều đều đúng |

Ví dụ, “một số nguyên chia hết cho 4 chỉ khi nó chẵn” khẳng định chiều từ chia hết cho 4 đến chẵn. Còn “một số nguyên chia hết cho 4 khi và chỉ khi nó chẵn” khẳng định cả hai chiều và là phát biểu sai.

## 3. Đọc các từ nối logic

Khi một phát biểu chứa nhiều giả thiết, những từ như “và”, “hoặc”, “không”, “nếu ... thì ...” quyết định cách kết hợp các điều kiện.

| Từ nối | Ký hiệu | Cách đọc |
|---|---|---|
| Và | \(P\land Q\) | Cả \(P\) và \(Q\) đều đúng |
| Hoặc | \(P\lor Q\) | Ít nhất một trong \(P,Q\) đúng |
| Không phải | \(\neg P\) | \(P\) sai |
| Nếu ... thì ... | \(P\Rightarrow Q\) | Khi \(P\) đúng, \(Q\) phải đúng |
| Khi và chỉ khi | \(P\Leftrightarrow Q\) | \(P,Q\) có cùng giá trị đúng sai |

Trong logic toán học, “hoặc” thường là **hoặc bao hàm**: cả hai điều kiện cùng đúng vẫn được chấp nhận. Nếu đề bài muốn đúng chính xác một trong hai điều kiện, cần diễn đạt rõ “một trong hai nhưng không đồng thời cả hai”.

Ví dụ, với \(x\in\mathbb{Z}\):

\[
(x<0)\lor(x>10)
\]

chấp nhận mọi số nguyên nhỏ hơn 0 hoặc lớn hơn 10. Trong khi đó:

\[
(x<0)\land(x>10)
\]

không có nghiệm, vì không số nguyên nào đồng thời nhỏ hơn 0 và lớn hơn 10.

### Phủ định của điều kiện ghép

Phủ định phải được áp dụng cho toàn bộ cấu trúc, không chỉ một phần tùy ý. Hai quy tắc De Morgan thường dùng là:

\[
\neg(P\land Q)\Leftrightarrow(\neg P)\lor(\neg Q)
\]

\[
\neg(P\lor Q)\Leftrightarrow(\neg P)\land(\neg Q)
\]

Ví dụ, phủ định của “\(x\ge 0\) và \(x<5\)” là “\(x<0\) hoặc \(x\ge 5\)”. Phủ định này mô tả mọi giá trị nằm ngoài khoảng \([0,5)\).

## 4. Lượng từ: “mọi” và “tồn tại”

Các từ “mọi”, “với mỗi”, “có ít nhất một” và “tồn tại” cho biết phát biểu áp dụng cho bao nhiêu phần tử trong miền xét.

- **Lượng từ với mọi** \(\forall x\in A,\ P(x)\): mọi phần tử \(x\) của tập \(A\) đều phải thỏa \(P(x)\).
- **Lượng từ tồn tại** \(\exists x\in A,\ P(x)\): có ít nhất một phần tử \(x\) trong \(A\) thỏa \(P(x)\).

Ví dụ:

\[
\forall n\in\mathbb{Z},\quad n+n\text{ là số chẵn}
\]

Phát biểu này nói rằng với mọi số nguyên \(n\), tổng \(n+n\) đều chẵn.

\[
\exists n\in\mathbb{Z},\quad n^2=9
\]

Phát biểu này đúng vì có các số nguyên \(n=3\) và \(n=-3\) thỏa điều kiện.

### Thứ tự lượng từ làm thay đổi ý nghĩa

Khi có nhiều lượng từ, thứ tự của chúng rất quan trọng. Hai phát biểu sau không tương đương:

\[
\forall x\in\mathbb{R},\ \exists y\in\mathbb{R}: y>x
\]

\[
\exists y\in\mathbb{R},\ \forall x\in\mathbb{R}: y>x
\]

Phát biểu thứ nhất đúng: với mỗi số thực \(x\), ta có thể chọn \(y=x+1\). Giá trị \(y\) được phép thay đổi theo \(x\).

Phát biểu thứ hai sai: không tồn tại một số thực cố định lớn hơn mọi số thực.

Vì vậy, khi đọc câu có nhiều lượng từ, hãy xác định phần tử nào được chọn trước, phần tử nào có thể phụ thuộc vào lựa chọn trước đó, và mỗi lượng từ áp dụng trên miền nào.

### Phủ định của lượng từ

Phủ định của một phát biểu có lượng từ được chuyển như sau:

\[
\neg(\forall x\in A,\ P(x))
\Leftrightarrow
\exists x\in A,\ \neg P(x)
\]

\[
\neg(\exists x\in A,\ P(x))
\Leftrightarrow
\forall x\in A,\ \neg P(x)
\]

Nói cách khác:

- “Không phải mọi phần tử đều thỏa \(P\)” có nghĩa là “có ít nhất một phần tử không thỏa \(P\)”.
- “Không tồn tại phần tử thỏa \(P\)” có nghĩa là “mọi phần tử đều không thỏa \(P\)”.

Để bác bỏ một phát biểu dạng “mọi phần tử đều thỏa”, chỉ cần tìm một phản ví dụ. Để chứng minh phát biểu dạng “tồn tại”, cần chỉ ra ít nhất một phần tử cụ thể thỏa điều kiện.

## 5. Kết hợp nhiều ràng buộc thành miền nghiệm

Khi một biến phải thỏa nhiều ràng buộc đồng thời, miền giá trị hợp lệ là giao của các tập giá trị tương ứng. Nếu các điều kiện được nối bằng “hoặc”, miền giá trị là hợp của các tập đó.

Ví dụ, tìm các số nguyên \(n\) thỏa:

\[
n>0,\qquad n\le 10,\qquad 3\mid n
\]

Ta lần lượt có:

- \(n\in\mathbb{Z}\): miền ban đầu là các số nguyên.
- \(n>0\) và \(n\le 10\): chỉ còn các số \(1,2,\ldots,10\).
- \(3\mid n\): chỉ giữ các bội của 3.

Do đó tập nghiệm là:

\[
\{3,6,9\}
\]

Có thể biểu diễn việc kết hợp điều kiện bằng giao tập hợp:

\[
\{n\in\mathbb{Z}\mid n>0\}
\cap\{n\in\mathbb{Z}\mid n\le 10\}
\cap\{n\in\mathbb{Z}\mid 3\mid n\}
=\{3,6,9\}
\]

Nếu thay điều kiện cuối bằng “\(3\mid n\) hoặc \(4\mid n\)”, ta lấy hợp các tập bội của 3 và bội của 4 trong miền từ 1 đến 10, được \(\{3,4,6,8,9\}\).

### Kiểm tra tính nhất quán

Không phải nhóm ràng buộc nào cũng có nghiệm. Ví dụ:

\[
x\in\mathbb{Z},\quad x>5,\quad x<3
\]

Không có số nguyên nào đồng thời lớn hơn 5 và nhỏ hơn 3. Tập nghiệm là tập rỗng \(\varnothing\). Đây là một kết quả hợp lệ của bài toán ràng buộc, không phải lý do để tự ý bỏ một điều kiện.

Khi có nhiều biến, cần chú ý điều kiện nào áp dụng cho biến nào. Chẳng hạn \(x>y\), \(y\ge 0\) và \(x\le 10\) là các quan hệ liên kết hai biến; không thể xử lý từng biến độc lập mà bỏ qua quan hệ \(x>y\).

## 6. Quy trình phân tích một phát biểu nhiều điều kiện

Có thể dùng quy trình sau để tránh bỏ sót hoặc đảo nhầm điều kiện:

1. **Khoanh miền xét.** Ghi rõ từng biến thuộc tập nào. Nếu miền không được nêu tường minh, xác định xem ngữ cảnh có quy định hay không.
2. **Tách từng điều kiện.** Viết riêng các giả thiết, giới hạn, quan hệ giữa biến và yêu cầu cần đạt.
3. **Đánh dấu từ nối.** Xác định điều kiện được kết hợp bằng “và”, “hoặc”, “không”, “nếu ... thì ...” hay “khi và chỉ khi”.
4. **Xác định phạm vi.** Kiểm tra mỗi điều kiện thuộc về biến nào, lượng từ nào chi phối nó và dấu ngoặc nhóm những phần nào.
5. **Viết lại bằng ký hiệu.** Dùng \(\land,\lor,\neg,\Rightarrow,\Leftrightarrow,\forall,\exists\) để làm lộ rõ cấu trúc logic.
6. **Kiểm tra miền thỏa mãn.** Lấy giao hoặc hợp các điều kiện, xét xem chúng có mâu thuẫn hay không.
7. **Đối chiếu kết luận.** Nếu cần chứng minh, chỉ dùng các giả thiết đã cho để suy ra đúng kết luận; không tự dùng chiều đảo hoặc giả thiết chưa được nêu.

## 7. Liên hệ với đặc tả và kiểm tra chương trình

Trong khoa học máy tính, một yêu cầu phần mềm thường có nhiều điều kiện đầu vào và nhiều thuộc tính đầu ra. Cách đọc phát biểu toán học giúp chuyển yêu cầu tự nhiên thành điều kiện có thể kiểm tra.

Ví dụ, một hàm nhận số nguyên \(n\) và trả về căn bậc hai nguyên dưới của \(n\). Đặc tả có thể gồm:

**Tiền điều kiện:**

\[
n\in\mathbb{Z}\land n\ge 0
\]

**Hậu điều kiện:**

\[
r\in\mathbb{Z}\land r\ge 0
\land r^2\le n
\land n<(r+1)^2
\]

Tiền điều kiện giới hạn đầu vào. Hậu điều kiện gồm nhiều ràng buộc mà kết quả \(r\) phải thỏa đồng thời. Chỉ kiểm tra \(r^2\le n\) là chưa đủ, vì nhiều giá trị nhỏ hơn căn bậc hai cũng thỏa điều kiện đó; bất đẳng thức \(n<(r+1)^2\) giúp xác định đúng giá trị nguyên lớn nhất có bình phương không vượt quá \(n\).

Trong mã nguồn, các điều kiện thường xuất hiện trong câu lệnh if, vòng lặp, kiểm tra dữ liệu và xác nhận kết quả. Ví dụ:

~~~text
if (n >= 0 && n <= 100 && n % 2 == 0) {
    // n là số nguyên chẵn trong đoạn từ 0 đến 100
}
~~~

Ba điều kiện được kết hợp bằng AND (&&), nên nhánh chỉ chạy khi cả ba đều đúng. Nếu đổi && thành ||, nhánh có thể chạy với giá trị không đáp ứng hai điều kiện còn lại. Đọc chính xác phép kết hợp là yêu cầu quan trọng khi kiểm tra tính đúng đắn của chương trình.

Đặc tả cũng có thể dùng lượng từ. Ví dụ, “mọi phần tử của mảng đều không âm” có thể viết:

\[
\forall i\in\mathbb{Z},\quad 0\le i<length(A)\Rightarrow A[i]\ge 0
\]

Phát biểu này áp dụng cho mọi chỉ số hợp lệ của mảng. Nếu chỉ tìm một phần tử không âm, lượng từ phải là tồn tại; hai yêu cầu đó có ý nghĩa rất khác nhau.

## 8. Lỗi thường gặp khi đọc phát biểu

- **Bỏ sót miền xét:** không phân biệt biến là số thực, số nguyên hay phần tử của một tập hữu hạn.
- **Đọc “và” thành “hoặc”:** chấp nhận trường hợp chỉ thỏa một trong nhiều điều kiện dù đề bài yêu cầu tất cả.
- **Đảo chiều kéo theo:** cho rằng \(P\Rightarrow Q\) đồng nghĩa với \(Q\Rightarrow P\).
- **Nhầm điều kiện cần và điều kiện đủ:** không xác định đúng chiều của “chỉ khi” và “nếu”.
- **Bỏ qua phạm vi lượng từ:** không biết điều kiện áp dụng cho mọi phần tử hay chỉ cần một phần tử.
- **Đổi thứ tự lượng từ:** giả sử một giá trị tồn tại có thể thay đổi theo từng biến trong khi đề bài yêu cầu một giá trị cố định dùng chung.
- **Chỉ kiểm tra từng ràng buộc riêng:** quên rằng các điều kiện phải được thỏa đồng thời và có thể mâu thuẫn khi kết hợp.
- **Dùng giả thiết ngoài đề:** thêm một điều kiện thuận tiện nhưng chưa được phát biểu hoặc chứng minh.

## 9. Tự kiểm tra

**Bài 1.** Viết bằng ký hiệu phát biểu: “Với mọi số nguyên \(n\), nếu \(n\) chia hết cho 6 thì \(n\) chia hết cho 2 và 3”.

Một cách viết là:

\[
\forall n\in\mathbb{Z},\quad
(6\mid n)\Rightarrow((2\mid n)\land(3\mid n))
\]

**Bài 2.** Phủ định phát biểu “Mọi số nguyên \(n\) đều không âm”.

Phủ định là “Tồn tại một số nguyên \(n\) âm”, có thể viết:

\[
\exists n\in\mathbb{Z},\quad n<0
\]

**Bài 3.** Các số nguyên \(x\) thỏa \(x\ge -2\), \(x<3\) và \(x\) là số lẻ là những số nào?

Các số nguyên trong đoạn \([-2,3)\) là \(-2,-1,0,1,2\). Lọc các số lẻ, ta được tập nghiệm \(\{-1,1\}\).

**Bài 4.** Phát biểu “Nếu một số nguyên chia hết cho 4 thì nó chẵn” có cho phép kết luận ngược lại không?

Không. Chiều ngược lại cần được chứng minh riêng và sai; chẳng hạn 6 là số chẵn nhưng không chia hết cho 4.

Đọc đúng phát biểu có nhiều giả thiết và ràng buộc giúp xác định chính xác miền đối tượng, phạm vi của từng điều kiện và quan hệ giữa giả thiết với kết luận. Đây là cơ sở để lập luận logic, chứng minh tính đúng đắn và chuyển yêu cầu thành đặc tả có thể kiểm tra trong các hệ thống máy tính.
