# Mệnh đề đảo, phản và phản đảo

## 1. Đổi chiều hoặc phủ định có thể làm thay đổi một định lý

Xét phát biểu:

> Nếu một số nguyên chia hết cho 4 thì nó chẵn.

Phát biểu này đúng. Nhưng câu “nếu một số nguyên chẵn thì nó chia hết cho 4” sai, vì số 6 là phản ví dụ. Việc đổi vị trí giả thiết và kết luận không tự bảo toàn tính đúng.

Ngược lại, câu:

> Nếu một số nguyên không chẵn thì nó không chia hết cho 4.

vẫn đúng và tương đương logic với phát biểu ban đầu.

Bài này phân biệt ba cách biến đổi một mệnh đề kéo theo: **đảo**, **phản** và **phản đảo**. Trong chương **Logic mệnh đề** của module `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS`, phân biệt này giúp tránh suy luận sai, lựa chọn cách chứng minh và đọc chính xác các quy tắc điều kiện trong phần mềm.

Sau bài học, bạn nên có thể viết đủ bốn dạng của một kéo theo, nhận ra các cặp tương đương và tìm đúng phản ví dụ khi một chiều không đúng.

## 2. Bốn dạng cần ghi nhớ

Cho mệnh đề gốc:

\[
P\Rightarrow Q.
\]

Trong bài này, các tên gọi được dùng theo bảng sau:

| Dạng | Công thức | Thao tác từ mệnh đề gốc |
| --- | --- | --- |
| Gốc | \(P\Rightarrow Q\) | Giữ nguyên |
| Đảo | \(Q\Rightarrow P\) | Đổi vị trí hai vế |
| Phản | \(\neg P\Rightarrow\neg Q\) | Phủ định cả hai vế, giữ thứ tự |
| Phản đảo | \(\neg Q\Rightarrow\neg P\) | Phủ định cả hai vế và đổi vị trí |

Tên tiếng Anh tương ứng thường gặp là “converse”, “inverse” và “contrapositive”. Khi đọc tài liệu dùng tên gọi khác, hãy đối chiếu công thức thay vì chỉ dựa vào tên.

Hai cặp tương đương quan trọng:

\[
\boxed{P\Rightarrow Q\equiv\neg Q\Rightarrow\neg P}
\]

và:

\[
\boxed{Q\Rightarrow P\equiv\neg P\Rightarrow\neg Q}.
\]

Mệnh đề gốc tương đương với phản đảo. Mệnh đề đảo tương đương với phản. Không có quy tắc chung cho phép kết luận cả bốn tương đương.

## 3. Xây dựng từng dạng trên cùng một ví dụ

Miền xét là \(n\in\mathbb{Z}\). Đặt:

\[
P(n):4\mid n,
\qquad
Q(n):2\mid n.
\]

### 3.1. Mệnh đề gốc

\[
4\mid n\Rightarrow2\mid n.
\]

Đọc: nếu \(n\) chia hết cho 4 thì \(n\) chia hết cho 2.

Phát biểu đúng vì từ \(n=4k\), \(k\in\mathbb{Z}\), suy ra \(n=2(2k)\), nên \(n\) chẵn.

### 3.2. Mệnh đề đảo

\[
2\mid n\Rightarrow4\mid n.
\]

Đọc: nếu \(n\) chẵn thì \(n\) chia hết cho 4.

Phát biểu sai. Chọn \(n=6\): giả thiết đúng nhưng kết luận sai.

Một định lý đúng không tự cung cấp định lý đảo. Muốn sử dụng chiều đảo, phải chứng minh riêng.

### 3.3. Mệnh đề phản

\[
4\nmid n\Rightarrow2\nmid n.
\]

Đọc: nếu \(n\) không chia hết cho 4 thì \(n\) không chẵn.

Phát biểu cũng sai với \(n=6\): số 6 không chia hết cho 4 nhưng vẫn chẵn.

Phủ định cả hai vế mà không đổi chiều không bảo toàn mệnh đề gốc.

### 3.4. Mệnh đề phản đảo

\[
2\nmid n\Rightarrow4\nmid n.
\]

Đọc: nếu \(n\) không chẵn thì \(n\) không chia hết cho 4.

Phát biểu đúng. Nếu một số không chẵn mà lại chia hết cho 4, mệnh đề gốc buộc nó phải chẵn, tạo mâu thuẫn.

Kết quả của ví dụ:

| Dạng | Đúng với mọi số nguyên không? |
| --- | --- |
| Gốc | Có |
| Đảo | Không, phản ví dụ 6 |
| Phản | Không, phản ví dụ 6 |
| Phản đảo | Có |

Phải giữ cùng miền xét khi so sánh các dạng. Không được chứng minh một dạng trên số nguyên rồi âm thầm chuyển dạng khác sang một miền khác.

## 4. Vì sao gốc và phản đảo tương đương?

### 4.1. Kiểm tra bằng bảng chân trị

Một kéo theo chỉ sai khi tiền đề đúng và kết luận sai.

| \(P\) | \(Q\) | Gốc \(P\Rightarrow Q\) | Đảo \(Q\Rightarrow P\) | Phản \(\neg P\Rightarrow\neg Q\) | Phản đảo \(\neg Q\Rightarrow\neg P\) |
| --- | --- | --- | --- | --- | --- |
| T | T | T | T | T | T |
| T | F | F | T | T | F |
| F | T | T | F | F | T |
| F | F | T | T | T | T |

Trong bảng:

- Cột gốc và cột phản đảo giống nhau ở mọi dòng.
- Cột đảo và cột phản giống nhau ở mọi dòng.
- Hai cặp có thể khác nhau ở dòng TF và FT.

Đó là bằng chứng cho các tương đương logic, độc lập với ý nghĩa cụ thể của \(P,Q\).

### 4.2. Kiểm tra bằng biến đổi công thức

Dùng quy tắc:

\[
A\Rightarrow B\equiv\neg A\lor B.
\]

Với phản đảo:

\[
\neg Q\Rightarrow\neg P
\equiv\neg(\neg Q)\lor\neg P
\equiv Q\lor\neg P
\equiv\neg P\lor Q
\equiv P\Rightarrow Q.
\]

Ta đã dùng phủ định kép và tính giao hoán của phép hoặc. Không có bước nào phụ thuộc vào một phép gán riêng lẻ.

### 4.3. Cùng loại trường hợp làm sai

Mệnh đề gốc sai khi:

\[
P=T,\quad Q=F.
\]

Khi đó, trong phản đảo:

\[
\neg Q=T,\quad\neg P=F,
\]

nên phản đảo cũng sai. Ngược lại, nếu phản đảo sai, ta lại nhận đúng tổ hợp \(P=T,Q=F\). Hai dạng vì vậy có cùng các phản ví dụ.

Tương tự, đảo và phản cùng sai khi \(P=F,Q=T\).

## 5. Mệnh đề phản không phải phủ định của mệnh đề gốc

Đây là một phân biệt quan trọng về thuật ngữ.

Mệnh đề phản của \(P\Rightarrow Q\) là:

\[
\neg P\Rightarrow\neg Q.
\]

Nhưng **phủ định của toàn bộ mệnh đề gốc** là:

\[
\neg(P\Rightarrow Q)
\equiv P\land\neg Q.
\]

Hai công thức khác nhau.

Ví dụ, phủ định của câu “nếu số nguyên này chia hết cho 4 thì nó chẵn” là:

> Số nguyên này chia hết cho 4 và không chẵn.

Không phải:

> Nếu số nguyên này không chia hết cho 4 thì nó không chẵn.

Với một định lý có lượng từ:

\[
\forall n\in\mathbb{Z},\quad P(n)\Rightarrow Q(n),
\]

phủ định đầy đủ là:

\[
\exists n\in\mathbb{Z}:P(n)\land\neg Q(n).
\]

Phản đảo của định lý vẫn giữ lượng từ phổ quát:

\[
\forall n\in\mathbb{Z},\quad\neg Q(n)\Rightarrow\neg P(n).
\]

Vì thế, “viết phản đảo” và “bác bỏ định lý” là hai công việc khác nhau. Phản đảo giữ nội dung logic; phủ định nói rằng nội dung đó không đúng.

## 6. Phủ định đúng toàn bộ từng vế

Nếu \(P\) hoặc \(Q\) là công thức ghép, cần xem toàn bộ vế như một khối trước khi phủ định.

### 6.1. Giả thiết là một phép hội

Xét:

\[
(A\land B)\Rightarrow C.
\]

Phản đảo là:

\[
\neg C\Rightarrow\neg(A\land B).
\]

Theo De Morgan:

\[
\neg C\Rightarrow(\neg A\lor\neg B).
\]

Không được đổi thành:

\[
\neg C\Rightarrow(\neg A\land\neg B).
\]

Không có \(C\) chỉ buộc ít nhất một trong hai điều kiện \(A,B\) không thỏa, chứ không buộc cả hai cùng không thỏa.

### 6.2. Kết luận là một phép tuyển

Xét:

\[
A\Rightarrow(B\lor C).
\]

Phản đảo là:

\[
\neg(B\lor C)\Rightarrow\neg A,
\]

hay:

\[
(\neg B\land\neg C)\Rightarrow\neg A.
\]

Muốn phủ định “ít nhất một trong hai đúng”, phải có cả hai đều sai.

### 6.3. Bất đẳng thức cần giữ cả trường hợp bằng

Trên số thực:

\[
\neg(x>1)\equiv x\le1,
\]

không phải \(x<1\).

Với mệnh đề:

\[
x>1\Rightarrow x^2>1,
\]

phản đảo đúng là:

\[
x^2\le1\Rightarrow x\le1.
\]

Còn đảo là \(x^2>1\Rightarrow x>1\), sai với \(x=-2\). Phản là \(x\le1\Rightarrow x^2\le1\), cũng sai với \(x=-2\).

Thiếu dấu bằng trong phủ định làm mất trường hợp biên và tạo ra một phát biểu khác.

## 7. Dùng phản đảo để chứng minh

### 7.1. Khi nào hướng chứng minh mới dễ hơn?

Để chứng minh \(P\Rightarrow Q\), có thể chuyển sang chứng minh:

\[
\neg Q\Rightarrow\neg P.
\]

Cách này có ích khi phủ định của kết luận cho một dạng biểu diễn cụ thể, dễ khai triển hơn giả thiết ban đầu.

Ví dụ cần chứng minh:

> Với mọi số nguyên \(n\), nếu \(n^2\) chẵn thì \(n\) chẵn.

Ở đây:

- \(P\): \(n^2\) chẵn.
- \(Q\): \(n\) chẵn.

Phản đảo là:

> Nếu \(n\) không chẵn thì \(n^2\) không chẵn.

Trên số nguyên, mỗi số hoặc chẵn hoặc lẻ, nên có thể viết:

> Nếu \(n\) lẻ thì \(n^2\) lẻ.

### 7.2. Chứng minh đầy đủ

Giả sử \(n\) lẻ. Theo định nghĩa, tồn tại \(k\in\mathbb{Z}\) sao cho:

\[
n=2k+1.
\]

Khi đó:

\[
n^2=(2k+1)^2
=4k^2+4k+1
=2(2k^2+2k)+1.
\]

Vì \(2k^2+2k\) là số nguyên, \(n^2\) lẻ. Phản đảo được chứng minh, nên mệnh đề ban đầu đúng.

Chứng minh này không tự giả sử \(n^2\) chẵn rồi lại kết luận điều đã giả sử. Nó bắt đầu từ \(\neg Q\) và đi đến \(\neg P\), đúng theo một mệnh đề tương đương đã được xác nhận bằng logic.

### 7.3. Phản đảo và phản chứng có liên hệ nhưng khác cách tổ chức

Để chứng minh \(P\Rightarrow Q\):

- Theo phản đảo: giả sử \(\neg Q\), suy ra \(\neg P\).
- Theo phản chứng: giả sử \(P\land\neg Q\), rồi suy ra mâu thuẫn.

Hai phương pháp có thể dùng cùng một ý tưởng toán học, nhưng giả thiết mở đầu và mục tiêu trực tiếp khác nhau. Khi trình bày, nên nói rõ mình đang dùng cách nào.

## 8. Khi nào cả bốn dạng cùng đúng?

Nếu cả mệnh đề gốc và mệnh đề đảo đều đúng trên miền xét, ta có:

\[
P\Leftrightarrow Q.
\]

Lúc đó phản đảo tương đương gốc và phản tương đương đảo, nên cả bốn đều đúng.

Ví dụ với \(n\in\mathbb{Z}\):

\[
n\text{ chẵn}\Leftrightarrow n^2\text{ chẵn}.
\]

Chiều từ trái sang phải được chứng minh bằng \(n=2k\), suy ra \(n^2=2(2k^2)\). Chiều ngược lại đã được chứng minh ở phần trước.

Ngược lại, gốc đúng chưa đủ để cả bốn đúng. Ví dụ chia hết cho 4 cho thấy gốc và phản đảo đúng, nhưng đảo và phản sai.

Nếu gốc sai, cũng không được kết luận đảo chắc chắn đúng. Xét trên số nguyên:

\[
P(n):n>0,\qquad Q(n):n\text{ chẵn}.
\]

- Gốc “dương thì chẵn” sai với \(n=1\).
- Đảo “chẵn thì dương” sai với \(n=0\).

Ở mức phát biểu cho mọi \(n\), cả hai đều có thể sai vì chúng thất bại ở những giá trị khác nhau. Do hai cặp tương đương, phản đảo và phản cũng lần lượt sai.

## 9. Liên hệ với điều kiện cần và đủ

Nếu có:

\[
P\Rightarrow Q,
\]

thì \(P\) là điều kiện đủ của \(Q\), còn \(Q\) là điều kiện cần của \(P\).

Phản đảo:

\[
\neg Q\Rightarrow\neg P
\]

cho cách đọc “thiếu điều kiện cần thì mục tiêu ban đầu không thể xảy ra”.

Ví dụ, nếu quy tắc của một hệ thống là:

> Một thao tác được chấp nhận chỉ khi yêu cầu đã được xác thực.

Đặt:

- \(A\): thao tác được chấp nhận.
- \(V\): yêu cầu đã được xác thực.

Ta có \(A\Rightarrow V\). Phản đảo là:

\[
\neg V\Rightarrow\neg A.
\]

Yêu cầu chưa xác thực thì không được chấp nhận. Nhưng từ \(V\) chưa thể suy ra \(A\): có thể còn điều kiện về quyền truy cập hoặc tính hợp lệ của dữ liệu.

Đi từ \(V\) đến \(A\) là sử dụng mệnh đề đảo, cần một bảo đảm bổ sung.

## 10. Đọc quy tắc chương trình mà không đảo nhầm

### 10.1. Một điều kiện cho phép không nhất thiết mô tả mọi trường hợp được phép

Xét mô hình đơn giản với quy tắc:

\[
Admin\Rightarrow CanEdit.
\]

Quy tắc này nói mọi quản trị viên trong miền xét đều có quyền sửa. Nó không nói chỉ quản trị viên mới có quyền sửa.

Các dạng tương ứng:

| Dạng | Diễn giải |
| --- | --- |
| Gốc | Là quản trị viên thì có quyền sửa |
| Đảo | Có quyền sửa thì là quản trị viên |
| Phản | Không là quản trị viên thì không có quyền sửa |
| Phản đảo | Không có quyền sửa thì không là quản trị viên |

Nếu chủ tài liệu cũng có quyền sửa, một người không phải quản trị viên vẫn có thể sửa tài liệu của họ. Trường hợp này bác bỏ đảo và phản nhưng không vi phạm gốc.

Nếu yêu cầu thực sự là “có quyền sửa khi và chỉ khi là quản trị viên”, phải đặc tả cả hai chiều. Không được tự thêm chữ “chỉ” vào một quy tắc một chiều.

### 10.2. Biểu thức logic và câu lệnh điều khiển khác vai trò

Có thể biểu diễn giá trị của kéo theo giữa hai giá trị Boolean trong Java bằng:

```java
static boolean implies(boolean p, boolean q) {
    return !p || q;
}
```

Khi `p` và `q` đã là các giá trị Boolean cố định, lời gọi `implies(p, q)` có cùng giá trị với `implies(!q, !p)`.

Nhưng câu lệnh:

```java
if (p) {
    performAction();
}
```

là mô tả hành vi thực thi, không đơn thuần là một công thức \(P\Rightarrow Q\) với `performAction()` đóng vai trò biến Boolean. Phản đảo không phải quy tắc tự động đổi một câu lệnh `if` thành câu lệnh đảo chiều.

Khi biểu thức đọc trạng thái thay đổi, gọi hàm có tác dụng phụ hoặc có thể phát sinh lỗi, còn phải xét thứ tự và điều kiện thực thi. Tương đương mệnh đề áp dụng cho các giá trị chân lý đã được xác định trong mô hình của nó.

## 11. Quy trình tạo và kiểm tra các dạng

### Bước 1: Cố định miền và hai vế

Viết rõ \(P\) là gì, \(Q\) là gì. Nếu vế chứa nhiều điều kiện, thêm ngoặc để đánh dấu toàn bộ khối.

### Bước 2: Viết dạng gốc bằng ký hiệu

Đừng chỉ dựa vào thứ tự từ trong câu. Chẳng hạn “\(P\) chỉ khi \(Q\)” là \(P\Rightarrow Q\).

### Bước 3: Tạo ba dạng theo đúng thao tác

- Đảo: đổi hai vế.
- Phản: phủ định hai vế, giữ thứ tự.
- Phản đảo: phủ định hai vế, đổi thứ tự.

### Bước 4: Đơn giản hóa phủ định một cách hợp lệ

Dùng De Morgan cho công thức ghép, đổi đúng dấu của bất đẳng thức và giữ lượng từ phù hợp nếu các vế có lượng từ.

### Bước 5: Phân biệt biến đổi với đánh giá đúng sai

Viết được mệnh đề đảo không có nghĩa đã chứng minh nó. Chỉ phản đảo tự động có cùng giá trị logic với gốc; đảo và phản cần được xét riêng.

### Bước 6: Tìm phản ví dụ theo đúng kiểu

| Dạng cần bác bỏ | Tổ hợp cần tìm |
| --- | --- |
| Gốc \(P\Rightarrow Q\) | \(P\) đúng, \(Q\) sai |
| Đảo \(Q\Rightarrow P\) | \(Q\) đúng, \(P\) sai |
| Phản \(\neg P\Rightarrow\neg Q\) | \(P\) sai, \(Q\) đúng |
| Phản đảo \(\neg Q\Rightarrow\neg P\) | \(Q\) sai, \(P\) đúng |

Bảng này cũng cho thấy gốc và phản đảo có chung phản ví dụ, còn đảo và phản có chung phản ví dụ.

## 12. Những lỗi thường gặp

- **Định lý đúng nên định lý đảo đúng.** Chiều đảo cần chứng minh riêng hoặc có phản ví dụ bác bỏ.
- **Gọi mệnh đề phản là phủ định của toàn bộ kéo theo.** Phủ định của \(P\Rightarrow Q\) là \(P\land\neg Q\).
- **Chỉ phủ định một vế khi viết phản đảo.** Phản đảo phải phủ định cả hai vế và đổi vị trí.
- **Phủ định phép hội vẫn giữ phép hội.** \(\neg(A\land B)\) tương đương \(\neg A\lor\neg B\).
- **Phủ định \(x>0\) thành \(x<0\).** Trên số thực, phủ định đúng là \(x\le0\).
- **Dùng một trường hợp có tiền đề sai làm phản ví dụ.** Để bác bỏ kéo theo, tiền đề phải đúng và kết luận sai.
- **Thay đổi miền giữa các dạng.** Tương đương yêu cầu cùng cách hiểu các biến và cùng miền xét.

## 13. Tự kiểm tra

### Câu 1

Viết đảo, phản và phản đảo của: “Nếu một số nguyên chia hết cho 10 thì nó chia hết cho 5”.

**Gợi ý trả lời:**

- Đảo: nếu chia hết cho 5 thì chia hết cho 10.
- Phản: nếu không chia hết cho 10 thì không chia hết cho 5.
- Phản đảo: nếu không chia hết cho 5 thì không chia hết cho 10.

Gốc và phản đảo đúng. Đảo và phản sai với số 5.

### Câu 2

Mệnh đề \(\neg P\Rightarrow\neg Q\) có tương đương với \(P\Rightarrow Q\) không?

**Gợi ý trả lời:** Không nói chung. Nó tương đương với \(Q\Rightarrow P\). Phép gán \(P=F,Q=T\) làm phản sai nhưng gốc đúng.

### Câu 3

Viết phủ định và phản đảo của \((A\lor B)\Rightarrow C\).

**Gợi ý trả lời:** Phủ định là \((A\lor B)\land\neg C\). Phản đảo là \(\neg C\Rightarrow\neg(A\lor B)\), tương đương \(\neg C\Rightarrow(\neg A\land\neg B)\).

### Câu 4

Với \(x\in\mathbb{R}\), viết phản đảo của \(x>3\Rightarrow x>1\).

**Gợi ý trả lời:** \(x\le1\Rightarrow x\le3\). Phản đảo cùng đúng với gốc.

### Câu 5

Một người lập luận: “Nếu thao tác thành công thì đã có kết nối. Hiện đã có kết nối, vậy thao tác thành công.” Người đó đã dùng dạng nào chưa được bảo đảm?

**Gợi ý trả lời:** Đã dùng mệnh đề đảo. Có kết nối có thể còn chưa đủ để thao tác thành công.

### Câu 6

Nếu đã tìm được một phản ví dụ cho mệnh đề gốc, có cần tìm một phản ví dụ khác để chứng minh phản đảo sai không?

**Gợi ý trả lời:** Không. Cùng phép gán hoặc cùng đối tượng làm gốc sai cũng làm phản đảo sai, vì hai công thức tương đương.

### Câu 7

Muốn chứng minh một mệnh đề “khi và chỉ khi”, chỉ chứng minh mệnh đề gốc và phản đảo có đủ không?

**Gợi ý trả lời:** Không. Gốc và phản đảo là cùng một chiều về nội dung logic. Cần chứng minh cả gốc lẫn đảo; khi đó mới có hai chiều của tương đương.

Hãy bắt đầu từ công thức \(P\Rightarrow Q\), thực hiện đúng thao tác rồi mới dịch lại thành câu chữ. Cách làm này giúp giữ rõ sự khác nhau giữa một phát biểu tương đương, một phát biểu cần kiểm tra thêm và phủ định dùng để tìm phản ví dụ.