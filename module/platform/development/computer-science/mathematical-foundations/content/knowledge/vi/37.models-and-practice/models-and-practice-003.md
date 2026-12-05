# Viết đặc tả bằng logic và tìm phản ví dụ

## 1. Từ yêu cầu tự nhiên đến mệnh đề có thể kiểm tra

Một yêu cầu phần mềm thường được diễn đạt bằng ngôn ngữ tự nhiên: “danh sách phải được sắp xếp”, “mỗi tài khoản chỉ có một chủ sở hữu”, “hàm tìm kiếm trả về vị trí của phần tử nếu phần tử tồn tại”. Những câu này dễ đọc nhưng có thể còn mơ hồ: danh sách rỗng có hợp lệ không, phần tử trùng lặp được xử lý thế nào, vị trí trả về tính từ 0 hay 1, và kết quả phải đúng trong những điều kiện đầu vào nào?

**Đặc tả hình thức** chuyển yêu cầu thành các mệnh đề logic xác định rõ miền đối tượng, điều kiện và kết quả mong đợi. Nhờ đó, ta có thể kiểm tra một thiết kế, chứng minh tính đúng đắn của thuật toán hoặc tìm ra đầu vào làm lộ ra một khẳng định sai.

Một công cụ quan trọng trong quá trình này là **phản ví dụ** (*counterexample*). Phản ví dụ là một trường hợp cụ thể thỏa mãn giả thiết của một khẳng định nhưng làm khẳng định đó sai. Một phản ví dụ hợp lệ đủ để bác bỏ một mệnh đề phổ quát; ngược lại, thử nhiều trường hợp mà chưa thấy lỗi không chứng minh được mệnh đề đúng.

Bài học này tập trung vào cách viết đặc tả bằng logic mệnh đề và logic vị từ, mô tả tiền điều kiện/hậu điều kiện, phủ định mệnh đề và tìm phản ví dụ có hệ thống.

## 2. Thành phần của một đặc tả

Một đặc tả tốt cần làm rõ bốn điều:

1. **Đối tượng**: ta đang nói về số nguyên, mảng, đồ thị, tài khoản hay trạng thái chương trình?
2. **Miền**: những giá trị nào được phép xuất hiện?
3. **Điều kiện**: đầu vào phải thỏa điều gì và đầu ra phải bảo đảm điều gì?
4. **Phạm vi bảo đảm**: mệnh đề đúng với mọi đầu vào hợp lệ, chỉ với một trường hợp, hay chỉ khi một giả thiết bổ sung được thỏa mãn?

Ví dụ, câu “hàm trả về phần tử nhỏ nhất” chưa phải một đặc tả đầy đủ. Ta cần biết đầu vào có thể là mảng rỗng hay không, mảng chứa kiểu giá trị nào, hàm trả về giá trị nhỏ nhất hay chỉ số của nó, và nếu có nhiều phần tử cùng nhỏ nhất thì chọn phần tử nào.

Một đặc tả rõ ràng giúp người triển khai, người kiểm thử và người sử dụng cùng hiểu một hành vi cần có.

## 3. Logic mệnh đề trong đặc tả

### 3.1. Mệnh đề và giá trị chân lý

**Mệnh đề** là câu khẳng định có giá trị đúng hoặc sai. Ta thường ký hiệu các mệnh đề bằng \(P,Q,R\).

Ví dụ:

- \(P\): “Số nguyên \(n\) là số chẵn”.
- \(Q\): “\(n\) chia hết cho 2”.
- \(R\): “Mảng đầu ra đã được sắp xếp không giảm”.

Trong một miền và một trạng thái đã xác định, mỗi mệnh đề có một giá trị chân lý. Một câu hỏi, mệnh lệnh hoặc biểu thức chứa biến chưa được gán giá trị thường chưa phải mệnh đề hoàn chỉnh.

### 3.2. Các phép nối logic

| Ký hiệu | Tên | Ý nghĩa |
|---|---|---|
| \(\neg P\) | Phủ định | \(P\) không đúng |
| \(P\land Q\) | Hội | Cả \(P\) và \(Q\) đều đúng |
| \(P\lor Q\) | Tuyển | Ít nhất một trong \(P,Q\) đúng |
| \(P\Rightarrow Q\) | Kéo theo | Nếu \(P\) đúng thì \(Q\) đúng |
| \(P\Leftrightarrow Q\) | Tương đương | \(P,Q\) có cùng giá trị chân lý |

Trong đặc tả, phép hội thường ghép nhiều điều kiện bắt buộc. Phép tuyển diễn tả các lựa chọn hợp lệ. Phép kéo theo thường nối một giả thiết với một bảo đảm.

Ví dụ, một hàm nhận số nguyên dương và trả về bình phương có thể được mô tả:

\[
P(n): n>0,\qquad Q(n,r):r=n^2.
\]

Khẳng định về hành vi là \(P(n)\Rightarrow Q(n,r)\): với đầu vào dương, kết quả phải bằng bình phương đầu vào.

### 3.3. Bảng chân trị của phép kéo theo

Mệnh đề \(P\Rightarrow Q\) chỉ sai trong trường hợp \(P\) đúng nhưng \(Q\) sai:

| \(P\) | \(Q\) | \(P\Rightarrow Q\) |
|---|---|---|
| Đúng | Đúng | Đúng |
| Đúng | Sai | Sai |
| Sai | Đúng | Đúng |
| Sai | Sai | Đúng |

Điều này rất quan trọng khi tìm phản ví dụ. Muốn bác bỏ \(P\Rightarrow Q\), phải tìm một trường hợp trong đó giả thiết \(P\) được thỏa mãn nhưng kết luận \(Q\) không đúng.

Nếu giả thiết sai, phép kéo theo vẫn đúng theo logic cổ điển. Đây gọi là **đúng rỗng** (*vacuous truth*). Vì vậy, một đặc tả có tiền điều kiện quá mạnh có thể đúng về mặt logic nhưng không bảo đảm điều gì cho nhiều đầu vào thực tế.

### 3.4. Phủ định các phép nối

Các quy tắc De Morgan:

\[
\boxed{\neg(P\land Q)\equiv\neg P\lor\neg Q}
\]

\[
\boxed{\neg(P\lor Q)\equiv\neg P\land\neg Q}
\]

Và:

\[
\neg(P\Rightarrow Q)\equiv P\land\neg Q.
\]

Quy tắc cuối giải thích chính xác hình dạng của một phản ví dụ cho mệnh đề kéo theo: giả thiết đúng, kết luận sai.

## 4. Vị từ và lượng từ

### 4.1. Vị từ

Một **vị từ** là biểu thức chứa biến, trở thành mệnh đề khi thay biến bằng một giá trị thuộc miền xác định.

Ví dụ:

\[
P(n): n\text{ là số chẵn}.
\]

Với \(n=4\), \(P(4)\) đúng; với \(n=5\), \(P(5)\) sai.

Khi viết đặc tả, cần nêu miền của biến. Cùng một công thức có thể mang ý nghĩa khác nhau trên \(\mathbb Z\), \(\mathbb N\), \(\mathbb R\) hoặc một tập dữ liệu cụ thể.

### 4.2. Lượng từ phổ quát

Ký hiệu \(\forall\) đọc là “với mọi”. Mệnh đề

\[
\forall x\in D,\ P(x)
\]

khẳng định vị từ \(P(x)\) đúng với mọi phần tử của miền \(D\).

Ví dụ, mảng \(a\) có \(n\) phần tử được sắp xếp không giảm khi:

\[
\boxed{
\forall i\in\mathbb Z,\ 0\le i<n-1,\quad a[i]\le a[i+1].
}
\]

Nếu \(n\) bằng 0 hoặc 1, không tồn tại chỉ số \(i\) trong tập chỉ số trên. Mệnh đề phổ quát khi đó đúng rỗng. Điều này phù hợp với quy ước một mảng rỗng hoặc một phần tử đã được sắp xếp.

### 4.3. Lượng từ tồn tại

Ký hiệu \(\exists\) đọc là “tồn tại ít nhất một”. Mệnh đề

\[
\exists x\in D,\ P(x)
\]

khẳng định có ít nhất một phần tử trong \(D\) thỏa mãn \(P\).

Ví dụ, một mảng có chứa giá trị \(v\) khi:

\[
\exists i\in\mathbb Z,\ 0\le i<n,\quad a[i]=v.
\]

Nếu mảng rỗng thì mệnh đề này sai, vì không có chỉ số nào làm chứng cho sự tồn tại.

### 4.4. Tồn tại duy nhất

Ký hiệu \(\exists!\) biểu thị “tồn tại duy nhất”. Mệnh đề

\[
\exists!x\in D,\ P(x)
\]

có nghĩa tồn tại một phần tử thỏa \(P\), và mọi phần tử thỏa \(P\) đều bằng phần tử đó.

Có thể khai triển:

\[
\exists x\in D:
P(x)\land
\forall y\in D\,(P(y)\Rightarrow y=x).
\]

Ví dụ, trong một cây tìm kiếm nhị phân có khóa phân biệt, nếu một khóa \(k\) xuất hiện thì có duy nhất một nút chứa khóa đó. Điều kiện “duy nhất” mạnh hơn điều kiện “có ít nhất một”.

## 5. Phủ định mệnh đề có lượng từ

Phủ định lượng từ là kỹ thuật thiết yếu để kiểm tra đặc tả và xây dựng phản ví dụ:

\[
\boxed{\neg(\forall x\in D,\ P(x))
\equiv\exists x\in D,\ \neg P(x)}
\]

\[
\boxed{\neg(\exists x\in D,\ P(x))
\equiv\forall x\in D,\ \neg P(x)}
\]

Nói cách khác:

- Muốn phủ định “mọi phần tử đều có tính chất \(P\)”, chỉ cần chỉ ra một phần tử không có \(P\).
- Muốn phủ định “có ít nhất một phần tử có tính chất \(P\)”, phải chứng minh không phần tử nào có \(P\).

Ví dụ, phủ định của:

\[
\forall i,\quad a[i]\ge0
\]

là:

\[
\exists i,\quad a[i]<0.
\]

Một phần tử âm là phản ví dụ đủ để bác bỏ khẳng định mọi phần tử không âm.

Ngược lại, phủ định của:

\[
\exists i,\quad a[i]=0
\]

là:

\[
\forall i,\quad a[i]\ne0.
\]

Chỉ tìm một phần tử khác 0 không đủ để chứng minh mảng không chứa số 0.

### 5.1. Thứ tự lượng từ có ý nghĩa

Hai mệnh đề sau không tương đương:

\[
\forall x\in X,\ \exists y\in Y,\ R(x,y)
\]

và

\[
\exists y\in Y,\ \forall x\in X,\ R(x,y).
\]

Mệnh đề thứ nhất cho phép mỗi \(x\) có một \(y\) khác nhau. Mệnh đề thứ hai yêu cầu một \(y\) duy nhất được chọn để thỏa điều kiện cho mọi \(x\).

Ví dụ, “mỗi người dùng có một mật khẩu” không có nghĩa là “có một mật khẩu chung cho tất cả người dùng”.

Khi phủ định nhiều lượng từ lồng nhau, phải đổi từng lượng từ và phủ định vị từ bên trong:

\[
\neg(\forall x\ \exists y\ R(x,y))
\equiv\exists x\ \forall y\ \neg R(x,y).
\]

Không được chỉ đổi lượng từ ngoài cùng rồi giữ nguyên phần còn lại.

## 6. Viết đặc tả tiền điều kiện và hậu điều kiện

### 6.1. Tiền điều kiện

**Tiền điều kiện** (*precondition*) là điều kiện phải đúng trước khi thao tác được thực hiện. Ký hiệu \(P\) thường mô tả những giả định về đầu vào và trạng thái ban đầu.

Ví dụ, hàm chia hai số thực có thể yêu cầu:

\[
P(a,b): b\ne0.
\]

Nếu hàm nhận một mảng và truy cập phần tử tại chỉ số \(i\), tiền điều kiện có thể là:

\[
0\le i<n.
\]

Tiền điều kiện phải đủ để các thao tác được định nghĩa và để hậu điều kiện có thể được bảo đảm.

### 6.2. Hậu điều kiện

**Hậu điều kiện** (*postcondition*) mô tả điều phải đúng sau khi thao tác kết thúc. Ký hiệu \(Q\) thường liên hệ kết quả với đầu vào ban đầu.

Ví dụ, với hàm bình phương:

\[
Q(a,r):r=a^2.
\]

Với hàm chia:

\[
Q(a,b,r):r\cdot b=a
\]

khi \(b\ne0\) và kiểu số học được chọn phù hợp. Trong số học dấu phẩy động, đặc tả cần nêu rõ sai số cho phép thay vì yêu cầu đẳng thức thực tuyệt đối.

### 6.3. Bộ ba Hoare

Một cách viết đặc tả chương trình là **bộ ba Hoare**:

\[
\boxed{\{P\}\ C\ \{Q\}}
\]

Trong đó:

- \(P\) là tiền điều kiện.
- \(C\) là chương trình hoặc thao tác.
- \(Q\) là hậu điều kiện.

Ý nghĩa của bộ ba Hoare trong logic chương trình cơ bản là: nếu \(P\) đúng trước khi chạy \(C\), và \(C\) kết thúc, thì \(Q\) đúng sau khi chạy.

Đây là cách diễn đạt tính đúng đắn từng phần (*partial correctness*). Muốn kết luận chương trình luôn kết thúc và do đó đúng toàn phần (*total correctness*), cần chứng minh thêm tính kết thúc.

### 6.4. Ví dụ đặc tả hàm tìm kiếm

Cho mảng \(a\) có \(n\) phần tử và giá trị cần tìm \(v\). Hàm trả về chỉ số \(r\), hoặc \(-1\) nếu không tìm thấy.

Tiền điều kiện:

\[
P:\ n\ge0,\quad a\text{ là mảng có }n\text{ phần tử}.
\]

Hậu điều kiện:

\[
\begin{aligned}
Q:\quad&
(r=-1\Rightarrow
\forall i\in\mathbb Z,\ 0\le i<n,\ a[i]\ne v)\\
&\land\\
&(r\ne-1\Rightarrow
0\le r<n\land a[r]=v).
\end{aligned}
\]

Đặc tả này cho biết kết quả \(-1\) chỉ được trả về khi không có phần tử phù hợp, còn chỉ số hợp lệ phải trỏ đúng đến phần tử cần tìm.

Nếu yêu cầu trả về vị trí xuất hiện đầu tiên, hậu điều kiện phải bổ sung:

\[
\forall i\in\mathbb Z,\ 0\le i<r,\quad a[i]\ne v.
\]

Một chi tiết nhỏ trong yêu cầu tự nhiên có thể làm thay đổi đáng kể đặc tả.

## 7. Đặc tả một thuật toán sắp xếp

### 7.1. Hai thuộc tính độc lập

Giả sử thuật toán nhận mảng đầu vào \(a\) và trả về mảng \(b\). Một kết quả sắp xếp đúng cần thỏa ít nhất hai thuộc tính:

**Thứ nhất, thứ tự không giảm:**

\[
\boxed{
\forall i\in\mathbb Z,\ 0\le i<|b|-1,\quad b[i]\le b[i+1].
}
\]

**Thứ hai, bảo toàn các phần tử:**

\[
\boxed{\operatorname{multiset}(b)=\operatorname{multiset}(a).}
\]

Thuộc tính thứ hai yêu cầu mỗi giá trị xuất hiện với đúng số lần như trong đầu vào. Chỉ kiểm tra thứ tự là chưa đủ để bảo đảm kết quả là một hoán vị của đầu vào.

### 7.2. Một đặc tả đầy đủ hơn

Với hàm **sort(a)** trả về \(b\), ta có thể mô tả:

\[
\begin{aligned}
P &: a\text{ là một mảng hữu hạn gồm các phần tử so sánh được};\\
Q &: |b|=|a|\\
&\land\operatorname{multiset}(b)=\operatorname{multiset}(a)\\
&\land\forall i\in\mathbb Z,\ 0\le i<|b|-1,\ b[i]\le b[i+1].
\end{aligned}
\]

Nếu miền giá trị có thứ tự bộ phận hoặc phép so sánh không tạo ra một thứ tự nhất quán, cần nêu rõ giả định so sánh. Với số thực có giá trị NaN, chẳng hạn, quan hệ \(\le\) không có các tính chất thông thường trên mọi giá trị.

### 7.3. Phản ví dụ cho đặc tả thiếu

Giả sử ta chỉ yêu cầu đầu ra được sắp xếp. Với đầu vào:

\[
a=[1,2,4],
\]

đầu ra:

\[
b=[1,2,3]
\]

đã tăng không giảm, nhưng không bảo toàn phần tử 4 và tự thêm phần tử 3. Vì vậy, đầu ra thỏa điều kiện thứ tự nhưng thuật toán vẫn sai theo ý nghĩa sắp xếp.

Phản ví dụ này cho thấy đặc tả phải mô tả đầy đủ cả thứ tự lẫn tính bảo toàn dữ liệu.

## 8. Đặc tả vòng lặp bằng bất biến

Một **bất biến vòng lặp** (*loop invariant*) là mệnh đề phải đúng ở một số thời điểm xác định trong quá trình lặp, thường là trước mỗi lần kiểm tra điều kiện vòng lặp.

Để dùng bất biến chứng minh thuật toán, thường cần ba bước:

1. **Khởi tạo**: bất biến đúng trước lần lặp đầu tiên.
2. **Duy trì**: nếu bất biến đúng trước một lần lặp và vòng lặp tiếp tục, nó vẫn đúng sau lần lặp đó.
3. **Kết thúc**: kết hợp bất biến với điều kiện dừng để suy ra hậu điều kiện.

### 8.1. Ví dụ tổng các phần tử mảng

Giả sử đầu vào là mảng \(a\) có ít nhất \(n\) phần tử và \(n\ge0\). Xét thuật toán tính tổng \(n\) phần tử đầu:

~~~text
sum = 0
i = 0
while i < n:
    sum = sum + a[i]
    i = i + 1
return sum
~~~

Chọn bất biến tại đầu mỗi lần kiểm tra:

\[
\boxed{
sum=\sum_{j=0}^{i-1}a[j]
\quad\land\quad 0\le i\le n.
}
\]

**Khởi tạo:** trước vòng lặp, \(i=0\), \(sum=0\). Tổng rỗng bằng 0 nên bất biến đúng.

**Duy trì:** giả sử \(i<n\) và bất biến đúng. Sau lệnh cộng:

\[
sum_{\mathrm{mới}}
=\sum_{j=0}^{i-1}a[j]+a[i]
=\sum_{j=0}^{i}a[j].
\]

Sau khi tăng \(i\) lên 1, bất biến tiếp tục đúng.

**Kết thúc:** vòng lặp dừng khi \(i\ge n\). Kết hợp với \(i\le n\) trong bất biến, ta có \(i=n\), nên:

\[
sum=\sum_{j=0}^{n-1}a[j].
\]

Đây là hậu điều kiện mong muốn.

Nếu cần chứng minh thuật toán luôn kết thúc, có thể dùng đại lượng biến thiên \(n-i\). Đại lượng này không âm khi vòng lặp chạy và giảm 1 sau mỗi lần lặp, nên vòng lặp kết thúc sau hữu hạn bước.

## 9. Phản ví dụ và cách bác bỏ một khẳng định

### 9.1. Phản ví dụ cho mệnh đề phổ quát

Một khẳng định dạng:

\[
\forall x\in D,\ P(x)
\]

bị bác bỏ nếu tìm được \(x_0\in D\) sao cho:

\[
\boxed{\neg P(x_0).}
\]

Không cần tìm nhiều trường hợp. Một phản ví dụ hợp lệ là đủ.

Ví dụ, khẳng định “mọi số nguyên tố đều là số lẻ” bị bác bỏ bởi số 2: số 2 là số nguyên tố nhưng không phải số lẻ.

### 9.2. Phản ví dụ cho mệnh đề kéo theo

Với mệnh đề:

\[
\forall x,\quad P(x)\Rightarrow Q(x),
\]

phản ví dụ cần thỏa:

\[
P(x_0)\land\neg Q(x_0).
\]

Ví dụ, khẳng định “nếu \(n^2\) chia hết cho 2 thì \(n\) chia hết cho 4” sai. Chọn \(n=2\): \(n^2=4\) chia hết cho 2, nhưng \(n=2\) không chia hết cho 4.

### 9.3. Phản ví dụ cho khẳng định về thuật toán

Giả sử một hàm **contains(a, v)** được tuyên bố trả về **true** khi và chỉ khi \(v\) xuất hiện trong mảng. Một triển khai sai có thể chỉ kiểm tra phần tử đầu:

~~~text
contains(a, v):
    return a[0] == v
~~~

Với đầu vào \(a=[4,7,9]\), \(v=9\), phần tử cần tìm có tồn tại nhưng hàm trả về **false**. Đây là phản ví dụ cho tính đầy đủ của hàm.

Với đầu vào mảng rỗng, chương trình còn có thể truy cập ngoài phạm vi. Trường hợp này cho thấy phải xác định tiền điều kiện hoặc xử lý riêng đầu vào rỗng.

### 9.4. Phản ví dụ không phải là một ví dụ ngẫu nhiên

Một trường hợp chỉ là phản ví dụ khi nó:

- Thuộc đúng miền đã nêu.
- Thỏa tất cả giả thiết của khẳng định.
- Làm kết luận sai.

Nếu chọn đầu vào nằm ngoài miền hợp lệ, ta chưa bác bỏ được khẳng định trong phạm vi đặc tả. Ví dụ, nếu hàm chỉ được định nghĩa cho \(n>0\), đầu vào \(n=-1\) không phải phản ví dụ hợp lệ cho bảo đảm của hàm.

## 10. Chiến lược tìm phản ví dụ có hệ thống

Thay vì thử đầu vào hoàn toàn ngẫu nhiên, hãy phân tích cấu trúc mệnh đề và tìm trường hợp có khả năng làm lộ giả định bị bỏ sót.

### 10.1. Thử kích thước nhỏ nhất

Với thuật toán trên mảng hoặc chuỗi, hãy thử:

- Kích thước 0.
- Kích thước 1.
- Kích thước 2.

Các trường hợp nhỏ giúp phát hiện lỗi chỉ số, giả định về phần tử đầu tiên/cuối cùng và điều kiện vòng lặp.

### 10.2. Thử giá trị biên

Với miền số, kiểm tra:

- Giá trị nhỏ nhất và lớn nhất được phép.
- Số âm, số 0 và số dương nếu miền cho phép.
- Giá trị ngay sát ngưỡng.
- Giá trị có thể gây tràn số hoặc mất chính xác.

Với ràng buộc \(x>0\), các giá trị như \(x=0\), \(x=\varepsilon\) và \(x\) rất lớn giúp kiểm tra cách mô hình xử lý biên và quy mô.

### 10.3. Thử dữ liệu trùng lặp và thứ tự đặc biệt

Với mảng, nên kiểm tra:

- Tất cả phần tử giống nhau.
- Mảng đã tăng sẵn.
- Mảng giảm hoàn toàn.
- Nhiều giá trị trùng nhau.
- Phần tử cần tìm nằm ở đầu, giữa, cuối hoặc không tồn tại.

Các dữ liệu này thường làm lộ giả định ẩn về tính duy nhất, thứ tự hoặc số lần xuất hiện.

### 10.4. Tìm điểm làm giả thiết đúng nhưng kết luận sai

Đối với \(P\Rightarrow Q\), hãy chia bài toán thành hai câu hỏi:

1. Có đầu vào nào làm \(P\) đúng không?
2. Trong các đầu vào đó, có trường hợp nào làm \(Q\) sai không?

Đây là cách chuyển trực tiếp từ logic sang chiến lược tìm kiếm.

### 10.5. Thu nhỏ phản ví dụ

Khi đã tìm thấy đầu vào làm lỗi xuất hiện, hãy thử đơn giản hóa nó mà vẫn giữ lỗi:

- Giảm kích thước mảng.
- Giảm độ lớn số.
- Bỏ các phần tử không cần thiết.
- Rút ngắn chuỗi hoặc đường đi trong đồ thị.
- Loại bỏ các điều kiện không ảnh hưởng đến lỗi.

Phản ví dụ nhỏ thường dễ hiểu, dễ tái hiện và dễ chuyển thành kiểm thử hồi quy.

## 11. Phân biệt phản ví dụ, kiểm thử và chứng minh

Ba hoạt động này có quan hệ nhưng vai trò khác nhau:

| Hoạt động | Mục tiêu | Kết luận có thể rút ra |
|---|---|---|
| Kiểm thử | Chạy chương trình trên một số đầu vào | Có thể phát hiện lỗi ở các trường hợp đã chạy |
| Tìm phản ví dụ | Tìm một trường hợp bác bỏ khẳng định phổ quát | Một phản ví dụ hợp lệ đủ chứng minh khẳng định sai |
| Chứng minh | Lập luận cho mọi trường hợp trong miền đã nêu | Bảo đảm mệnh đề đúng theo giả thiết và mô hình |

Kiểm thử không tìm thấy lỗi không đồng nghĩa chương trình đúng với mọi đầu vào. Tuy nhiên, kiểm thử dựa trên đặc tả giúp biến các yêu cầu trừu tượng thành các trường hợp có thể chạy tự động.

Một phản ví dụ toán học có thể trở thành một ca kiểm thử hồi quy. Sau khi sửa lỗi, ta giữ ca kiểm thử đó để bảo đảm lỗi cũ không xuất hiện lại.

## 12. Viết đặc tả tốt hơn bằng cách làm rõ lượng từ

### 12.1. “Mọi” và “một số”

Câu “mọi người dùng đều có quyền truy cập” khác câu “một số người dùng có quyền truy cập”. Câu đầu dùng lượng từ phổ quát, câu sau dùng lượng từ tồn tại.

Trong hệ thống:

\[
\forall u\in Users,\ HasAccess(u)
\]

và

\[
\exists u\in Users,\ HasAccess(u)
\]

là hai yêu cầu hoàn toàn khác nhau.

### 12.2. “Có ít nhất một” và “có đúng một”

Nếu một tài khoản phải có đúng một hồ sơ chính, có thể viết:

\[
\forall a\in Accounts,\quad
\exists!p\in Profiles,\ PrimaryOf(p,a).
\]

Nếu chỉ viết \(\exists p\), đặc tả cho phép nhiều hồ sơ chính cùng thuộc một tài khoản.

### 12.3. Ràng buộc quan hệ giữa các phần tử

Yêu cầu “mỗi đơn hàng phải thuộc về một khách hàng hợp lệ” có thể biểu diễn:

\[
\forall o\in Orders,\quad
\exists c\in Customers,\ BelongsTo(o,c).
\]

Nếu còn yêu cầu mỗi đơn hàng chỉ thuộc về một khách hàng, cần thêm tính duy nhất:

\[
\forall o\in Orders,\ \exists!c\in Customers,\ BelongsTo(o,c).
\]

Đặc tả phải diễn tả đúng số lượng quan hệ được phép, không chỉ nói chung rằng “có liên kết”.

## 13. Chuyển yêu cầu thành đặc tả theo từng bước

Một quy trình thực hành có thể dùng cho bài toán toán học, thuật toán hoặc phần mềm:

1. **Trích xuất danh từ và đại lượng**: xác định đối tượng, biến đầu vào, kết quả và trạng thái.
2. **Chốt miền**: ghi rõ kiểu, miền giá trị, kích thước và các ràng buộc.
3. **Viết giả thiết**: dùng phép hội để gom các điều kiện đầu vào.
4. **Viết bảo đảm**: mô tả kết quả phải đúng sau khi thao tác kết thúc.
5. **Chọn lượng từ**: xác định yêu cầu áp dụng cho mọi phần tử, tồn tại một phần tử hay tồn tại duy nhất.
6. **Làm rõ thứ tự lượng từ**: kiểm tra biến nào phụ thuộc vào biến nào.
7. **Xét biên**: đầu vào rỗng, phần tử trùng, giá trị cực trị và trường hợp không có nghiệm.
8. **Phủ định yêu cầu**: xác định chính xác hình dạng của một trường hợp vi phạm.
9. **Tìm phản ví dụ**: thử các trường hợp nhỏ và biên, rồi thu nhỏ trường hợp làm lỗi.
10. **Chuyển phản ví dụ thành kiểm thử**: ghi lại đầu vào, kết quả thực tế và kết quả mong đợi.
11. **Chứng minh phần còn lại**: sau khi xử lý các phản ví dụ đã tìm, vẫn cần chứng minh nếu yêu cầu là bảo đảm phổ quát.

## 14. Những lỗi thường gặp

1. **Không nêu miền của biến.** Một mệnh đề có thể đúng trên số nguyên nhưng sai trên số thực, hoặc ngược lại.
2. **Dùng lượng từ sai.** “Mọi” và “tồn tại” không thể thay thế cho nhau.
3. **Đảo thứ tự lượng từ.** \(\forall x\exists y\) thường khác \(\exists y\forall x\).
4. **Phủ định sai lượng từ.** Phủ định \(\forall\) thành \(\exists\) và phải phủ định vị từ bên trong.
5. **Bỏ sót một điều kiện hậu quả.** Đầu ra sắp xếp đúng chưa chắc bảo toàn dữ liệu đầu vào.
6. **Dùng phản ví dụ ngoài miền.** Trường hợp không thỏa tiền điều kiện không bác bỏ bảo đảm có điều kiện.
7. **Coi một số ca kiểm thử thành chứng minh.** Kiểm thử hữu hạn không chứng minh khẳng định đúng với vô hạn đầu vào.
8. **Nhầm đúng rỗng với bảo đảm hữu ích.** Tiền điều kiện không bao giờ đúng khiến bộ ba Hoare đúng rỗng nhưng thao tác không được áp dụng cho đầu vào thực tế nào.
9. **Bỏ qua tính kết thúc.** Hậu điều kiện của tính đúng đắn từng phần chỉ được yêu cầu khi chương trình kết thúc; cần chứng minh riêng rằng chương trình kết thúc nếu muốn bảo đảm đầy đủ.

## 15. Bài tập tự kiểm tra

**Bài 1.** Viết phủ định của mệnh đề:

\[
\forall n\in\mathbb Z,\quad n^2\ge0.
\]

Phủ định là:

\[
\exists n\in\mathbb Z,\quad n^2<0.
\]

Không có số nguyên nào thỏa điều kiện này, vì bình phương của số nguyên luôn không âm. Do đó mệnh đề ban đầu đúng.

**Bài 2.** Tìm phản ví dụ cho khẳng định “mọi số nguyên tố đều là số lẻ”.

Chọn \(n=2\). Số 2 là số nguyên tố nhưng là số chẵn, nên khẳng định sai.

**Bài 3.** Tìm phản ví dụ cho mệnh đề “nếu \(n^2\) chẵn thì \(n\) chia hết cho 4”, với \(n\in\mathbb Z\).

Chọn \(n=2\). Khi đó \(n^2=4\) chẵn, nhưng \(2\) không chia hết cho \(4\). Giả thiết đúng và kết luận sai.

**Bài 4.** Viết hậu điều kiện cho hàm trả về giá trị nhỏ nhất của mảng không rỗng \(a\).

Nếu hàm trả về \(m\), hậu điều kiện là:

\[
\boxed{
m\in\{a[0],\ldots,a[n-1]\}
\land
\forall i\in\{0,\ldots,n-1\},\ m\le a[i].
}
\]

Tiền điều kiện cần có \(n>0\). Hai phần của hậu điều kiện bảo đảm \(m\) vừa là một phần tử của mảng, vừa không lớn hơn bất kỳ phần tử nào.

**Bài 5.** Vì sao điều kiện “mảng đầu ra được sắp xếp” chưa đủ để đặc tả thuật toán sắp xếp?

Vì thuật toán có thể trả về một mảng khác nhưng vẫn được sắp xếp. Ví dụ đầu vào \([1,2,4]\), đầu ra \([1,2,3]\) thỏa thứ tự nhưng không bảo toàn các phần tử. Cần thêm điều kiện đa tập đầu ra bằng đa tập đầu vào.

**Bài 6.** Phủ định mệnh đề:

\[
\forall x\in X,\ \exists y\in Y,\ R(x,y).
\]

Phủ định là:

\[
\boxed{\exists x\in X,\ \forall y\in Y,\ \neg R(x,y).}
\]

Nghĩa là tồn tại ít nhất một \(x\) không có bất kỳ \(y\) nào làm quan hệ \(R(x,y)\) đúng.

**Bài 7.** Một chương trình có bộ ba Hoare \(\{P\}C\{Q\}\). Điều đó có tự động chứng minh \(C\) luôn kết thúc không?

Không. Bộ ba Hoare theo cách hiểu tính đúng đắn từng phần bảo đảm \(Q\) nếu chương trình bắt đầu ở trạng thái thỏa \(P\) và kết thúc. Muốn chứng minh tính đúng đắn toàn phần, cần chứng minh thêm chương trình luôn kết thúc.

**Bài 8.** Một hàm tìm kiếm trả về chỉ số \(r\). Viết điều kiện để bảo đảm nếu \(r=-1\) thì giá trị \(v\) không xuất hiện trong mảng.

\[
\boxed{
r=-1\Rightarrow
\forall i\in\mathbb Z,\ 0\le i<n,\ a[i]\ne v.
}
\]

Đây là điều kiện không bỏ sót: nếu hàm báo không tìm thấy, không được có phần tử nào bằng \(v\).

**Bài 9.** Cho mệnh đề “tồn tại một phần tử âm trong mảng”. Phủ định của mệnh đề này là gì?

\[
\exists i,\ a[i]<0
\]

có phủ định:

\[
\boxed{\forall i,\ a[i]\ge0.}
\]

Muốn chứng minh mảng không có phần tử âm, phải kiểm tra hoặc chứng minh mọi phần tử đều không âm.

**Bài 10.** Một kiểm thử chạy thành công trên 1.000 đầu vào. Có thể kết luận thuật toán đúng với mọi đầu vào không?

Không. Các ca kiểm thử chỉ xác nhận hành vi trên những đầu vào đã chạy. Muốn bảo đảm cho mọi đầu vào thuộc miền, cần một chứng minh hoặc một phương pháp kiểm tra hình thức có bảo đảm tương đương.

Các bài tập kiểm tra phủ định lượng từ, phản ví dụ cho mệnh đề phổ quát và kéo theo, viết tiền/hậu điều kiện, đặc tả thuật toán và giới hạn của kiểm thử.
