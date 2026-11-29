# Nhận diện lập luận vòng quanh, thiếu giả thiết và suy diễn sai

Một kết luận đúng vẫn có thể đi kèm một chứng minh sai. Ngược lại, một chuỗi suy diễn hợp lệ chỉ bảo đảm kết luận khi các tiền đề của nó được chấp nhận. Vì vậy, kiểm tra chứng minh cần xem cả thông tin đầu vào lẫn từng bước đi đến kết luận.

Bài học thuộc chương **Phương pháp chứng minh**, trong nền tảng toán học cho khoa học máy tính. Mục tiêu là nhận diện ba nhóm vấn đề thường gặp: dùng chính kết luận làm cơ sở, thực hiện một bước khi chưa đủ điều kiện và áp dụng sai quy tắc suy diễn. Các ví dụ từ số học, tập hợp và đặc tả chương trình giúp xây dựng thói quen lập luận rõ ràng về tính đúng đắn.

## 1. Kiểm tra kết luận và kiểm tra lập luận là hai việc khác nhau

Một lập luận có dạng:

\[
P_1,P_2,\ldots,P_k\;\therefore\;C.
\]

Lập luận **hợp lệ** nếu không có tình huống nào làm tất cả tiền đề \(P_1,\ldots,P_k\) đúng mà kết luận \(C\) sai.

Để dùng lập luận như một chứng minh cho bài toán, còn cần các tiền đề có cơ sở: là giả thiết được cho, định nghĩa, tiên đề hoặc kết quả đã được chứng minh.

| Câu hỏi | Điều đang được kiểm tra |
|---|---|
| Các tiền đề có được phép sử dụng không? | Cơ sở của lập luận |
| Kết luận có theo từ các tiền đề không? | Tính hợp lệ của suy diễn |
| Có chứng minh đúng phát biểu được yêu cầu không? | Sự phù hợp với mục tiêu |

Một kết luận tình cờ đúng không sửa được một bước suy diễn sai. Ví dụ, từ “\(2\) chẵn” suy ra “mọi số nguyên chẵn” là sai; từ “\(2\) chẵn” suy ra “\(4\) chẵn” cũng chưa có cơ sở nếu chỉ dùng tiền đề ấy, dù bản thân câu “\(4\) chẵn” đúng.

Muốn chứng minh \(4\) chẵn, có thể dùng lý do độc lập: \(4=2\cdot2\), với \(2\in\mathbb Z\).

## 2. Lập luận vòng quanh: kết luận đã được dùng như tiền đề

Lập luận vòng quanh xảy ra khi điều đang cần chứng minh được dùng trực tiếp hoặc gián tiếp để bảo đảm cho chính nó, mà không có cơ sở độc lập.

### 2.1. Vòng quanh trực tiếp

Muốn chứng minh \(A=B\), một bài viết nói:

```text
Vì A = B nên A ⊆ B.
Vì A = B nên B ⊆ A.
Do đó A = B.
```

Hai bước bao hàm đều đúng nếu đã biết \(A=B\). Nhưng \(A=B\) chính là điều đang cần chứng minh, chưa phải một giả thiết được phép dùng. Lập luận chỉ cho thấy nếu đẳng thức đúng thì nó đúng.

Cách sửa là chứng minh từng chiều bao hàm từ các định nghĩa và giả thiết ban đầu:

```text
Lấy x tùy ý và giả sử x ∈ A.
Từ giả thiết ban đầu, suy ra x ∈ B.
Vậy A ⊆ B.

Lấy x tùy ý và giả sử x ∈ B.
Từ giả thiết ban đầu, suy ra x ∈ A.
Vậy B ⊆ A, nên A = B.
```

### 2.2. Vòng quanh qua nhiều bổ đề

Một vòng phụ thuộc có thể bị che trong các tên gọi:

```text
Định lý T được chứng minh bằng Bổ đề L.
Bổ đề L được chứng minh bằng Định lý T.
```

Nếu chưa có chứng minh độc lập cho ít nhất một cơ sở cần thiết, đổi tên kết quả không loại bỏ vòng quanh.

Để kiểm tra, hãy hỏi từng câu “vì sao?” và lần theo nguồn của kết quả được viện dẫn. Nếu quay lại chính điều cần chứng minh trước khi chạm đến giả thiết hoặc kết quả đã được thiết lập độc lập, chứng minh có lỗ hổng.

### 2.3. Chứng minh hai chiều không tự chứng minh một vế

Từ \(P\to Q\) và \(Q\to P\), ta chứng minh được \(P\iff Q\). Điều đó chưa chứng minh \(P\) đúng hoặc \(Q\) đúng.

Hai mệnh đề cùng sai vẫn có thể tương đương. Chẳng hạn, với giá trị cố định \(n=1\), hai câu “\(n=0\)” và “\(n^2=0\)” đều sai, dù phép tương đương giữa chúng đúng trên miền số nguyên.

Một chuỗi tương đương chỉ hoàn thành chứng minh mục tiêu khi nó nối mục tiêu với một điều đã biết đúng.

## 3. Giả thiết tạm không đồng nghĩa với lập luận vòng quanh

Không phải cứ thấy câu “giả sử” là có lỗi. Cần xem giả thiết đó được dùng để chứng minh loại mệnh đề nào và có được giải phóng đúng cách không.

### 3.1. Chứng minh mệnh đề kéo theo

Để chứng minh \(P\to Q\), ta được giả sử \(P\), suy ra \(Q\), rồi kết luận \(P\to Q\). Kết quả cuối không khẳng định \(Q\) đúng vô điều kiện.

Ví dụ:

\[
n\text{ chẵn}\to n^2\text{ chẵn}.
\]

Ta được giả sử \(n\) chẵn. Việc dùng giả thiết này không vòng quanh, vì mục tiêu là mối liên hệ kéo theo, còn kết luận \(n^2\) chẵn chưa được giả sử.

### 3.2. Chứng minh phản chứng

Trong logic cổ điển, để chứng minh \(Q\), có thể giả sử \(\neg Q\), suy ra mâu thuẫn, rồi giải phóng giả thiết \(\neg Q\). Đây là một quy tắc suy diễn hợp lệ, không phải dùng \(Q\) để chứng minh \(Q\).

### 3.3. Quy nạp không vòng quanh khi phụ thuộc đi về trường hợp nhỏ hơn

Trong quy nạp trên số tự nhiên, bước quy nạp có thể giả sử \(P(k)\) để chứng minh \(P(k+1)\). Cùng với trường hợp cơ sở, quy tắc này cho phép kết luận phổ dụng.

Điểm khác biệt là giả thiết quy nạp áp dụng cho trường hợp trước theo một thứ tự có cơ sở. Nếu đang chứng minh \(P(k+1)\) mà tự dùng chính \(P(k+1)\), đó vẫn là lỗi.

Do đó, cần kiểm tra **vai trò và phạm vi của giả thiết**, thay vì cấm mọi giả thiết tạm hoặc mọi tham chiếu đến một mệnh đề có cùng dạng.

## 4. Thiếu giả thiết: phép biến đổi chỉ đúng khi có điều kiện

Nhiều chứng minh sai ở một thao tác đại số có vẻ quen thuộc nhưng chưa được bảo đảm điều kiện.

### 4.1. Chia cho một biểu thức có thể bằng \(0\)

Xét chuỗi sau với \(a=b=1\):

\[
a=b,
\]

\[
a^2=ab,
\]

\[
a^2-b^2=ab-b^2,
\]

\[
(a-b)(a+b)=b(a-b).
\]

Đến đây các đẳng thức vẫn đúng. Nếu “khử \(a-b\)” hai vế, sẽ có:

\[
a+b=b,
\]

rồi thay \(a=b=1\) để nhận \(2=1\).

Bước khử là sai vì \(a-b=0\). Quy tắc:

\[
cx=cy\Longrightarrow x=y
\]

trên số thực cần điều kiện \(c\ne0\). Trong ví dụ, chính giả thiết ban đầu bảo đảm điều kiện ấy không được đáp ứng.

### 4.2. Nhân bất đẳng thức mà không kiểm tra dấu

Từ \(a<b\), chỉ được suy ra \(ac<bc\) khi \(c>0\). Nếu \(c<0\), chiều phải đổi:

\[
ac>bc.
\]

Ví dụ, \(1<2\), nhưng nhân với \(-1\) cho \(-1>-2\), không phải \(-1<-2\).

### 4.3. Đồng nhất \(\sqrt{x^2}\) với \(x\)

Với \(x\in\mathbb R\):

\[
\sqrt{x^2}=|x|.
\]

Để thay bằng \(x\), cần \(x\ge0\). Nếu \(x=-3\), ta có \(\sqrt{x^2}=3\ne-3\).

Các điều kiện về miền, dấu, tính khác \(0\) và sự tồn tại đều là thông tin toán học. Không thể bỏ chúng chỉ vì phép biến đổi quen thuộc.

## 5. Tập rỗng làm lộ giả thiết tồn tại bị dùng ngầm

Xét suy luận:

\[
\forall x\in D\;P(x)
\quad\therefore\quad
\exists x\in D\;P(x).
\]

Suy luận này cần \(D\ne\varnothing\). Nếu \(D=\varnothing\), tiền đề phổ dụng đúng còn kết luận tồn tại sai.

Lỗi thường được che trong câu:

> Lấy một phần tử \(d\in D\). Vì mọi phần tử thỏa \(P\), nên \(P(d)\).

Việc lấy \(d\) là hợp lệ khi đã có cơ sở rằng \(D\) có phần tử. Nó không được bảo đảm chỉ từ phát biểu phổ dụng.

Tương tự, muốn nói \(m\) là phần tử lớn nhất của \(D\), phải có cả:

\[
m\in D
\qquad\text{và}\qquad
\forall x\in D\;(x\le m).
\]

Chỉ có điều kiện thứ hai không đủ. Khi \(D\) rỗng, mọi số thực đều thỏa điều kiện cận trên, nhưng tập không có phần tử lớn nhất.

## 6. Hai mẫu suy diễn sai rất phổ biến

### 6.1. Khẳng định hệ quả

Mẫu sai:

\[
P\to Q,
\qquad Q
\quad\therefore\quad P.
\]

Ví dụ:

```text
Nếu một số chia hết cho 4 thì số đó chẵn.
Số 6 chẵn.
Vậy số 6 chia hết cho 4.
```

Hai tiền đề đúng nhưng kết luận sai. Kết luận \(Q\) có thể được bảo đảm bởi nhiều nguyên nhân; biết \(Q\) không đủ khẳng định riêng \(P\).

Quy tắc đúng gần giống nó là modus ponens:

\[
P\to Q,
\qquad P
\quad\therefore\quad Q.
\]

### 6.2. Phủ định tiền đề

Mẫu sai:

\[
P\to Q,
\qquad\neg P
\quad\therefore\quad\neg Q.
\]

Ví dụ:

```text
Nếu một số chia hết cho 4 thì số đó chẵn.
Số 6 không chia hết cho 4.
Vậy số 6 không chẵn.
```

Kết luận lại sai. Không đáp ứng một điều kiện đủ không có nghĩa là thuộc tính kết quả không thể xảy ra.

Quy tắc đúng là modus tollens:

\[
P\to Q,
\qquad\neg Q
\quad\therefore\quad\neg P.
\]

Ví dụ, nếu một số không chẵn, nó không thể chia hết cho \(4\).

### 6.3. Cách bác bỏ bằng giá trị chân lý

Cả hai mẫu sai đều có thể bị bác bỏ bằng cách gán \(P\) sai và \(Q\) đúng. Khi đó \(P\to Q\) đúng, các tiền đề bổ sung của từng mẫu đúng, nhưng kết luận tương ứng sai.

Đây là một phản mô hình: tất cả tiền đề đúng trong khi kết luận sai.

## 7. Đảo chiều kéo theo và nhầm điều kiện cần, đủ

Nếu đã có:

\[
P\to Q,
\]

thì \(P\) là điều kiện đủ cho \(Q\), còn \(Q\) là điều kiện cần cho \(P\).

Không được tự đổi thành \(Q\to P\). Muốn có tương đương \(P\iff Q\), phải chứng minh thêm chiều ngược lại.

Ví dụ:

\[
A=B\Longrightarrow A\subseteq B
\]

đúng. Nhưng:

\[
A\subseteq B\Longrightarrow A=B
\]

sai. Chọn \(A=\{1\}\), \(B=\{1,2\}\): có bao hàm nhưng không có đẳng thức.

Một cách kiểm tra nhanh là hỏi: điều kiện đang dùng có đủ mạnh để loại mọi trường hợp phản ví dụ cho kết luận không?

## 8. Suy từ một điều đúng về mỗi đối tượng sang một đối tượng chung

Xét:

\[
\forall x\in X\;\exists y\in Y\;R(x,y).
\]

Phát biểu cho phép \(y\) phụ thuộc vào \(x\). Nó không tự kéo theo:

\[
\exists y\in Y\;\forall x\in X\;R(x,y).
\]

Ví dụ, với mỗi số tự nhiên \(x\), có số \(y=x+1\) lớn hơn nó. Nhưng không có một số tự nhiên \(y\) lớn hơn mọi số tự nhiên.

Lỗi trong một chứng minh thường có dạng:

```text
Lấy x tùy ý.
Chọn y phù hợp với x.
Vì x tùy ý nên y này phù hợp với mọi x.
```

Câu cuối bỏ qua việc lựa chọn \(y\) đang phụ thuộc vào \(x\). “Tùy ý” không xóa sự phụ thuộc của nhân chứng.

### 8.1. Hai nhân chứng tồn tại không tự trùng nhau

Từ:

\[
\exists x\;P(x),
\qquad
\exists x\;Q(x),
\]

không được suy ra:

\[
\exists x\;(P(x)\land Q(x)).
\]

Có thể có một máy nhanh và một máy có nhiều bộ nhớ, nhưng không máy nào có cả hai thuộc tính.

Nếu mở các chứng minh con, dùng các tên mới riêng cho hai nhân chứng. Không tự đồng nhất chúng trước khi có lý do bảo đảm chúng là cùng đối tượng.

## 9. Một phép biến đổi một chiều không phải phép tương đương

Từ \(x=1\), ta có thể bình phương để suy ra \(x^2=1\). Nhưng từ \(x^2=1\), không được suy ra riêng \(x=1\), vì \(x=-1\) cũng thỏa phương trình bình phương.

Vì vậy, chuỗi:

```text
Muốn chứng minh x = 1.
Bình phương điều đó thì x² = 1.
Ta biết x² = 1.
Vậy x = 1.
```

là sai nếu không có thêm điều kiện như \(x\ge0\).

Điều đã biết chỉ là một điều kiện cần cho mục tiêu, chưa đủ cho mục tiêu.

### 9.1. Suy nghĩ ngược được phép, nhưng phải kiểm tra chiều

Khi tìm ý tưởng, có thể bắt đầu từ mục tiêu và xem nó dẫn đến dạng nào dễ xử lý. Để trình bày thành chứng minh, cần:

- Chứng minh các bước là tương đương và nối đến một điều đã biết đúng; hoặc
- Viết lại chuỗi theo chiều từ giả thiết đến kết luận bằng các suy ra hợp lệ.

Ví dụ, với số thực \(a,b\):

\[
a^2+b^2\ge2ab
\iff
(a-b)^2\ge0.
\]

Mọi bước ở đây đều đảo được, và vế phải đã biết đúng. Do đó, chuỗi tương đương này có thể hoàn thành chứng minh.

Vấn đề không nằm ở vị trí viết mục tiêu trên giấy, mà nằm ở việc hướng suy ra đã được bảo đảm hay chưa.

## 10. Kiểm thử nhiều ví dụ không tự chứng minh mọi trường hợp

Giả sử một hàm trả kết quả đúng trên \(100\) đầu vào. Kết quả đó không tự cho:

\[
\forall i\in Inputs\;Correct(i)
\]

khi miền đầu vào còn nhiều trường hợp chưa xét.

Một phản ví dụ hợp lệ đủ bác bỏ phát biểu phổ dụng. Nhưng không tìm thấy phản ví dụ trong phạm vi kiểm tra chỉ bảo đảm rằng các trường hợp đã kiểm tra không làm phát biểu thất bại.

Có thể chứng minh bằng kiểm tra đầy đủ khi miền hữu hạn đã được xác định và mọi trường hợp thực sự được bao phủ. Khi dùng cách này, phải nêu rõ vì sao danh sách trường hợp là đầy đủ; không được thay “mọi” bằng “nhiều”.

## 11. Thiếu một phần của đặc tả: đầu ra sắp xếp chưa đủ

Một thuật toán sắp xếp đúng thường cần đáp ứng ít nhất hai điều kiện:

1. Đầu ra có thứ tự không giảm.
2. Đầu ra chứa đúng các phần tử của đầu vào với đúng số lần xuất hiện.

Điều kiện thứ hai có thể diễn đạt bằng việc hai dãy có cùng đa tập phần tử, tức cùng giá trị và cùng số lần lặp của từng giá trị.

Xét hàm:

```text
function sort_values(input):
    return []
```

Dãy rỗng luôn có thứ tự không giảm, vì không có cặp kề nhau vi phạm. Nếu chỉ chứng minh đầu ra có thứ tự rồi kết luận thuật toán sắp xếp đúng, ta đã bỏ sót yêu cầu bảo toàn dữ liệu.

Với đầu vào `[2, 1]`, hàm trả `[]`. Điều kiện thứ tự đúng nhưng điều kiện giữ nguyên các phần tử sai.

Đây là lỗi suy từ một phần của hậu điều kiện sang toàn bộ hậu điều kiện. Để sửa, cần viết đủ đặc tả:

\[
Sorted(output)
\land
SameMultiset(input,output).
\]

Sau đó chứng minh từng thành phần. Đặt tên một điều kiện là `Correct` không làm nó tự mang đầy đủ nội dung đúng đắn; định nghĩa phải được nêu rõ.

## 12. Cách kiểm tra một chứng minh theo từng dòng

Một quy trình thực hành:

1. **Chép lại mục tiêu.** Giữ nguyên miền, lượng từ, giả thiết và kết luận.
2. **Liệt kê cơ sở được phép dùng.** Tách giả thiết chung, định nghĩa, kết quả đã biết và giả thiết tạm.
3. **Đánh dấu mỗi bước suy ra.** Ghi bước đó dùng dòng nào và quy tắc nào.
4. **Kiểm tra điều kiện phụ.** Có cần khác \(0\), không âm, không rỗng, thuộc miền hoặc tên nhân chứng mới không?
5. **Theo dõi phạm vi giả thiết.** Sau khi đóng chứng minh con, điều gì còn được giữ lại?
6. **Theo dõi sự phụ thuộc.** Nhân chứng hoặc hằng số có thay đổi theo biến mà nó phải độc lập không?
7. **Tìm dòng sai đầu tiên.** Các dòng sau có thể sai do kế thừa lỗi, nên sửa từ điểm bắt đầu hỏng.
8. **Thử phản mô hình.** Có thể làm mọi giả thiết đúng mà kết luận sai không?

Có thể dùng một bảng nhỏ khi chứng minh dài:

| Dòng | Khẳng định | Cơ sở | Điều kiện cần |
|---|---|---|---|
| 1 | \(a=b\) | Giả thiết | \(a,b\in\mathbb R\) |
| 2 | \((a-b)(a+b)=b(a-b)\) | Biến đổi từ dòng 1 | Các phép tính trên số thực |
| 3 | \(a+b=b\) | Khử \(a-b\) | \(a-b\ne0\) |

Bảng làm lộ rằng điều kiện ở dòng 3 không được đáp ứng khi đã có \(a=b\).

## 13. Sửa lập luận theo đúng loại lỗi

| Loại lỗi | Hướng sửa |
|---|---|
| Dùng kết luận làm cơ sở | Tìm chuỗi suy ra từ giả thiết hoặc kết quả độc lập |
| Viện dẫn bổ đề có vòng phụ thuộc | Chứng minh bổ đề bằng cơ sở khác hoặc tổ chức lại thứ tự chứng minh |
| Thiếu điều kiện của phép biến đổi | Bổ sung điều kiện vào phát biểu nếu phù hợp, hoặc đổi cách lập luận |
| Đảo chiều kéo theo | Chứng minh thêm chiều ngược hoặc giữ đúng kết luận một chiều |
| Đồng nhất các nhân chứng | Giữ tên và phạm vi riêng; bổ sung điều kiện nếu cần chúng trùng nhau |
| Đổi thứ tự lượng từ | Theo dõi nhân chứng được phép phụ thuộc vào biến nào |
| Chỉ chứng minh một phần đặc tả | Viết đầy đủ hậu điều kiện và chứng minh từng phần |
| Khái quát từ ví dụ | Chứng minh cho đối tượng tùy ý hoặc kiểm tra đầy đủ miền hữu hạn |

Thêm một giả thiết có thể làm một phát biểu mới đúng, nhưng nó cũng thay đổi nội dung bài toán. Sau khi sửa, cần phát biểu lại rõ ràng và kiểm tra rằng phiên bản mới đáp ứng yêu cầu cần giải quyết.

## 14. Bài tập có lời giải

### Bài 1: Chỉ ra dòng sai đầu tiên

Cho \(a=b=2\). Một lập luận từ \((a-b)(a+b)=b(a-b)\) suy ra \(a+b=b\). Lỗi ở đâu?

**Lời giải:** bước khử \(a-b\) không hợp lệ vì \(a-b=0\). Đẳng thức trước đó chỉ là \(0=0\), không cung cấp đẳng thức giữa các thừa số còn lại.

### Bài 2: Nhận diện mẫu suy diễn

“Những số chia hết cho \(6\) đều chia hết cho \(3\). Số \(9\) chia hết cho \(3\). Vậy \(9\) chia hết cho \(6\).”

**Lời giải:** khẳng định hệ quả: \(P\to Q,Q\therefore P\). Hai tiền đề đúng nhưng kết luận sai. Tính chia hết cho \(3\) không đủ bảo đảm tính chia hết cho \(6\).

### Bài 3: Thiếu giả thiết về dấu

Một chứng minh dùng \(\sqrt{x^2}=x\) với \(x\in\mathbb R\). Cần sửa thế nào?

**Lời giải:** dùng \(\sqrt{x^2}=|x|\), hoặc bổ sung điều kiện \(x\ge0\) nếu bài toán cho phép. Phản ví dụ \(x=-1\) cho thấy đẳng thức ban đầu không đúng trên toàn bộ số thực.

### Bài 4: Có vòng quanh không?

Để chứng minh \(P\to Q\), ta giả sử \(P\), suy ra \(Q\), rồi kết luận \(P\to Q\). Việc giả sử \(P\) có phải vòng quanh không?

**Lời giải:** không. Đó là cách chứng minh mệnh đề kéo theo. Giả thiết tạm \(P\) được giải phóng ở kết luận \(P\to Q\); ta không kết luận \(Q\) đúng vô điều kiện.

### Bài 5: Hai tài nguyên tồn tại

“Có máy hỗ trợ GPU. Có máy đủ bộ nhớ. Vậy có máy vừa hỗ trợ GPU vừa đủ bộ nhớ.” Điều gì chưa được bảo đảm?

**Lời giải:** hai mệnh đề tồn tại có thể có hai nhân chứng khác nhau. Có thể một máy có GPU nhưng thiếu bộ nhớ, máy kia đủ bộ nhớ nhưng không có GPU. Cần thông tin rằng cùng một máy có cả hai thuộc tính.

### Bài 6: Thiếu một thành phần của hậu điều kiện

Một hàm sắp xếp luôn trả dãy chỉ chứa phần tử nhỏ nhất của đầu vào không rỗng. Người viết chứng minh đầu ra có thứ tự nên kết luận hàm đúng. Lỗi gì xảy ra?

**Lời giải:** chỉ chứng minh thứ tự, chưa chứng minh bảo toàn đa tập phần tử. Với đầu vào `[3, 1, 2]`, đầu ra `[1]` có thứ tự nhưng làm mất dữ liệu. Hậu điều kiện của sắp xếp chưa được chứng minh đầy đủ.

### Bài 7: Tìm giả thiết không rỗng

“Mọi tệp trong thư mục đều đã kiểm tra. Lấy một tệp trong đó, suy ra có tệp đã kiểm tra.” Điều kiện nào còn thiếu?

**Lời giải:** thư mục phải có ít nhất một tệp. Khi thư mục rỗng, tiền đề phổ dụng đúng nhưng không có tệp để chọn và kết luận tồn tại sai.

### Bài 8: Kiểm tra chiều biến đổi

Biết \(x^2=4\), một người kết luận \(x=2\) vì “bình phương \(2\) bằng \(4\)”. Kết luận đã đủ cơ sở chưa?

**Lời giải:** chưa. Trên số thực, \(x=-2\) cũng thỏa \(x^2=4\). Cần kết luận \(x\in\{-2,2\}\), hoặc có thêm điều kiện như \(x\ge0\) để chọn \(x=2\).

## 15. Thói quen giúp lập luận đáng tin cậy

Hãy phân biệt điều được cho, điều đang giả sử tạm và điều đang cần chứng minh. Với mỗi bước quan trọng, nêu nguồn và điều kiện áp dụng. Khi nghi ngờ một suy diễn, thử tìm tình huống làm toàn bộ tiền đề đúng nhưng kết luận sai.

Một chứng minh tốt không chỉ dẫn đến đáp án đúng mà còn cho thấy vì sao kết luận bắt buộc theo từ giả thiết. Thói quen kiểm tra phạm vi, miền, dấu, nhân chứng và chiều suy ra giúp phát hiện lỗi trong cả bài toán toán học lẫn lập luận về chương trình.