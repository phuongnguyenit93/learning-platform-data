# Các phép toán trên biến cố và quan hệ với tập hợp

Một yêu cầu gửi tới hệ thống có thể thành công, chạy chậm, được phục vụ từ bộ nhớ đệm, hoặc có nhiều tính chất cùng lúc. Những câu hỏi như “thành công và chạy chậm”, “thành công hoặc có trong bộ nhớ đệm”, “không thành công” đều mô tả cách kết hợp các biến cố.

Trong xác suất, biến cố được biểu diễn bằng tập hợp. Vì thế các phép toán trên biến cố chính là các phép toán tập hợp: hợp, giao, phần bù, hiệu và hiệu đối xứng. Hiểu đúng lớp tập hợp giúp ta viết đúng điều kiện, tránh đếm trùng và suy ra các công thức xác suất có căn cứ.

## 1. Biến cố là một tập con của không gian mẫu

Một phép thử ngẫu nhiên có **không gian mẫu** \(\Omega\), chứa tất cả kết quả có thể xảy ra theo mô hình. Mỗi lần thực hiện phép thử cho một kết quả \(\omega\in\Omega\).

Một **biến cố** \(A\) là tập các kết quả mà ta quan tâm. Khi

\[
\omega\in A,
\]

ta nói biến cố \(A\) xảy ra.

Trong các mô hình hữu hạn của bài học, mọi tập con của \(\Omega\) đều được xem là biến cố. Với mô hình xác suất tổng quát, các biến cố được chọn từ một họ tập hợp thích hợp; các phép toán trình bày ở đây vẫn là những phép toán cơ bản trên họ biến cố đó.

### 1.1. Ví dụ dùng xuyên suốt

Gieo một con xúc xắc có sáu mặt, lấy

\[
\Omega=\{1,2,3,4,5,6\}.
\]

Định nghĩa:

\[
A=\{2,4,6\}:\text{ kết quả chẵn},
\]

\[
B=\{4,5,6\}:\text{ kết quả ít nhất là }4,
\]

\[
C=\{2,3,5\}:\text{ kết quả là số nguyên tố}.
\]

Nếu gieo được \(4\), cả \(A\) và \(B\) xảy ra, còn \(C\) không xảy ra. Nếu gieo được \(3\), chỉ \(C\) xảy ra trong ba biến cố đã nêu.

Tính chẵn, lớn hơn một ngưỡng, và là số nguyên tố là những điều kiện khác nhau trên cùng một kết quả. Chúng có thể đúng đồng thời.

### 1.2. Biến cố chắc chắn và biến cố không thể

Tập \(\Omega\) là biến cố chắc chắn: kết quả nào của mô hình cũng thuộc nó.

Tập rỗng \(\varnothing\) là biến cố không thể: không kết quả nào thỏa điều kiện đó.

Ví dụ, với xúc xắc sáu mặt, “kết quả không vượt quá 6” là \(\Omega\), còn “kết quả bằng 8” là \(\varnothing\).

Cần phân biệt một kết quả với một biến cố. Số \(4\) là một kết quả; \(\{4\}\) là biến cố chỉ chứa kết quả đó.

## 2. Giao: cả hai biến cố cùng xảy ra

**Giao** của \(A\) và \(B\), ký hiệu \(A\cap B\), là tập các kết quả thuộc cả hai:

\[
A\cap B=\{\omega\in\Omega:\omega\in A\text{ và }\omega\in B\}.
\]

Biến cố \(A\cap B\) xảy ra khi **cả \(A\) lẫn \(B\) đều xảy ra**.

Trong ví dụ:

\[
A\cap B=\{4,6\}.
\]

Đây là biến cố “kết quả chẵn và ít nhất là 4”.

Nếu gieo được \(5\), \(B\) xảy ra nhưng \(A\cap B\) không xảy ra, vì điều kiện chẵn không được đáp ứng.

Với nhiều biến cố:

\[
A\cap B\cap C
\]

có nghĩa tất cả ba biến cố cùng xảy ra. Trong ví dụ, tập này rỗng: không số nào trong \(\{4,6\}\) là số nguyên tố.

### Liên hệ với điều kiện trong chương trình

Nếu `is_even` mô tả \(A\), còn `at_least_four` mô tả \(B\), thì:

```python
is_even and at_least_four
```

mô tả điều kiện thuộc \(A\cap B\).

Giao kết hợp các điều kiện trên cùng một kết quả. Nó không phải một phép nhân xác suất; muốn chuyển sang phép nhân cần những giả thiết hoặc công thức bổ sung.

## 3. Hợp: ít nhất một biến cố xảy ra

**Hợp** của \(A\) và \(B\), ký hiệu \(A\cup B\), là tập các kết quả thuộc ít nhất một trong hai:

\[
A\cup B=\{\omega\in\Omega:\omega\in A\text{ hoặc }\omega\in B\}.
\]

Từ “hoặc” ở đây bao gồm cả trường hợp hai biến cố cùng xảy ra.

Trong ví dụ:

\[
A\cup B=\{2,4,5,6\}.
\]

Kết quả \(2\) được nhận vì thuộc \(A\). Kết quả \(5\) được nhận vì thuộc \(B\). Kết quả \(4\) và \(6\) được nhận vì thuộc cả hai.

Điều kiện chương trình tương ứng là:

```python
is_even or at_least_four
```

Một phần tử dù thuộc cả hai tập vẫn chỉ xuất hiện một lần trong hợp. Vì vậy, cộng riêng số phần tử của \(A\) và \(B\) có thể đếm trùng phần giao.

### 3.1. “Ít nhất một” khác “đúng một”

- “Ít nhất một trong \(A,B\)” là \(A\cup B\).
- “Đúng một trong \(A,B\)” loại trừ trường hợp cả hai cùng xảy ra.

Đây là khác biệt quan trọng trong yêu cầu sản phẩm hoặc truy vấn dữ liệu. Nếu một bộ lọc yêu cầu “có quyền quản trị hoặc quyền chỉnh sửa”, thường người có cả hai quyền vẫn được chấp nhận; không nên tự hiểu thành “chỉ có đúng một quyền”.

## 4. Phần bù: biến cố không xảy ra

**Phần bù** của \(A\) trong \(\Omega\), ký hiệu \(A^c\), là

\[
A^c=\Omega\setminus A.
\]

Biến cố \(A^c\) xảy ra khi \(A\) không xảy ra.

Với \(A\) là kết quả chẵn:

\[
A^c=\{1,3,5\}.
\]

Với \(B\) là kết quả ít nhất bằng \(4\):

\[
B^c=\{1,2,3\}.
\]

Điều kiện chương trình tương ứng là `not condition`.

### 4.1. Phần bù phụ thuộc vào không gian mẫu

Không thể xác định phần bù chỉ bằng cách nhìn vào \(A\) mà bỏ qua \(\Omega\).

Ví dụ, cùng tập \(A=\{2,4\}\):

- Trong \(\Omega_1=\{1,2,3,4\}\), phần bù là \(\{1,3\}\).
- Trong \(\Omega_2=\{1,2,3,4,5,6\}\), phần bù là \(\{1,3,5,6\}\).

Trong hệ thống phần mềm, nếu \(S\) là biến cố “yêu cầu thành công”, thì \(S^c\) phải chứa mọi kết quả không thành công được mô hình cho phép: lỗi xử lý, hết thời gian chờ, hủy yêu cầu hoặc loại khác nếu chúng có trong không gian mẫu.

Chỉ gọi phần bù là “lỗi 500” khi đã có lý do để biết ngoài thành công, mô hình chỉ còn đúng loại kết quả đó.

### 4.2. Những đẳng thức cơ bản

\[
A\cup A^c=\Omega,
\qquad
A\cap A^c=\varnothing,
\]

\[
(A^c)^c=A,
\qquad
\Omega^c=\varnothing,
\qquad
\varnothing^c=\Omega.
\]

Một kết quả không thể vừa thuộc \(A\) vừa không thuộc \(A\), nhưng luôn thuộc một trong hai.

## 5. Hiệu: biến cố này xảy ra, biến cố kia không xảy ra

**Hiệu** \(A\setminus B\) là

\[
A\setminus B=\{\omega\in\Omega:\omega\in A,\ \omega\notin B\}.
\]

Tương đương:

\[
\boxed{A\setminus B=A\cap B^c.}
\]

Đây là biến cố “\(A\) xảy ra nhưng \(B\) không xảy ra”.

Trong ví dụ:

\[
A\setminus B=\{2\},
\qquad
B\setminus A=\{5\}.
\]

Vì vậy hiệu không có tính giao hoán:

\[
A\setminus B\ne B\setminus A
\]

nói chung.

Phép toán này tương ứng với:

```python
condition_a and not condition_b
```

Ví dụ, “yêu cầu thành công nhưng không được phục vụ từ bộ nhớ đệm” là \(S\setminus H\), với \(H\) mô tả việc dùng bộ nhớ đệm.

## 6. Hiệu đối xứng: đúng một trong hai xảy ra

**Hiệu đối xứng** của \(A\) và \(B\), ký hiệu \(A\triangle B\), được định nghĩa bởi

\[
A\triangle B=(A\setminus B)\cup(B\setminus A).
\]

Tương đương:

\[
A\triangle B=(A\cup B)\setminus(A\cap B).
\]

Nó chứa các kết quả thuộc đúng một trong hai biến cố.

Trong ví dụ:

\[
A\triangle B=\{2,5\}.
\]

Kết quả \(4\) và \(6\) bị loại vì làm cả hai biến cố xảy ra.

Với hai giá trị Boolean, có thể biểu diễn điều kiện bằng:

```python
condition_a != condition_b
```

Cách viết đầy đủ, không dựa vào ký hiệu riêng của ngôn ngữ, là:

```python
(condition_a and not condition_b) or (
    condition_b and not condition_a
)
```

## 7. Bảng nối tập hợp với logic

Với một kết quả cố định \(\omega\), xem hai mệnh đề “\(\omega\in A\)” và “\(\omega\in B\)” là các giá trị đúng hoặc sai.

| Thuộc \(A\)? | Thuộc \(B\)? | Thuộc \(A\cap B\)? | Thuộc \(A\cup B\)? | Thuộc \(A\setminus B\)? | Thuộc \(A\triangle B\)? |
|---|---|---|---|---|---|
| Sai | Sai | Sai | Sai | Sai | Sai |
| Sai | Đúng | Sai | Đúng | Sai | Đúng |
| Đúng | Sai | Sai | Đúng | Đúng | Đúng |
| Đúng | Đúng | Đúng | Đúng | Sai | Sai |

Bảng này cho thấy phép toán biến cố và phép toán logic là hai cách diễn đạt cùng một điều kiện thành viên.

Muốn chứng minh hai biểu thức biến cố bằng nhau, ta có thể lấy một \(\omega\) bất kỳ và chứng minh điều kiện thuộc biểu thức thứ nhất tương đương điều kiện thuộc biểu thức thứ hai.

## 8. Quan hệ bao hàm giữa các biến cố

Viết

\[
A\subseteq B
\]

khi mọi kết quả thuộc \(A\) đều thuộc \(B\). Khi đó, nếu \(A\) xảy ra thì \(B\) cũng xảy ra.

Ví dụ, với xúc xắc:

\[
D=\{6\},
\qquad
D\subseteq A,
\qquad
D\subseteq B.
\]

Nếu kết quả bằng \(6\), nó chắc chắn vừa chẵn vừa ít nhất là \(4\). Nhưng kết quả chẵn chưa chắc bằng \(6\).

Các mô tả tương đương của quan hệ bao hàm là:

\[
A\subseteq B
\quad\Longleftrightarrow\quad
A\cap B=A,
\]

\[
A\subseteq B
\quad\Longleftrightarrow\quad
A\cup B=B,
\]

\[
A\subseteq B
\quad\Longleftrightarrow\quad
A\setminus B=\varnothing.
\]

Lấy phần bù sẽ đảo chiều bao hàm:

\[
A\subseteq B\quad\Longrightarrow\quad B^c\subseteq A^c.
\]

Nếu mọi trường hợp làm \(A\) đúng đều làm \(B\) đúng, thì một trường hợp làm \(B\) sai cũng buộc \(A\) sai. Đây chính là phép phản đảo trong logic.

## 9. Các quy tắc đại số của biến cố

Với các biến cố trong cùng một không gian mẫu, ta có:

| Quy tắc | Đẳng thức |
|---|---|
| Giao hoán | \(A\cup B=B\cup A\), \(A\cap B=B\cap A\) |
| Kết hợp | \((A\cup B)\cup C=A\cup(B\cup C)\), tương tự với giao |
| Lũy đẳng | \(A\cup A=A\), \(A\cap A=A\) |
| Phần tử đơn vị | \(A\cup\varnothing=A\), \(A\cap\Omega=A\) |
| Hấp thụ | \(A\cup(A\cap B)=A\), \(A\cap(A\cup B)=A\) |
| Phân phối | \(A\cap(B\cup C)=(A\cap B)\cup(A\cap C)\) |
| Phân phối đối ngẫu | \(A\cup(B\cap C)=(A\cup B)\cap(A\cup C)\) |

Các quy tắc này là công cụ biến đổi điều kiện. Chẳng hạn, “yêu cầu thành công và thuộc nhóm trả phí hoặc nhóm nội bộ” có thể được viết

\[
S\cap(P\cup I)
=(S\cap P)\cup(S\cap I).
\]

Cách đặt ngoặc quyết định ý nghĩa. Không nên bỏ ngoặc trong câu hoặc mã khi có khả năng gây hiểu nhầm thứ tự kết hợp.

### 9.1. Chứng minh một quy tắc phân phối

Với mọi \(\omega\in\Omega\):

\[
\omega\in A\cap(B\cup C)
\]

khi và chỉ khi \(\omega\in A\), đồng thời \(\omega\) thuộc \(B\) hoặc thuộc \(C\). Điều này tương đương với:

- \(\omega\) thuộc cả \(A,B\); hoặc
- \(\omega\) thuộc cả \(A,C\).

Đó chính là điều kiện

\[
\omega\in(A\cap B)\cup(A\cap C).
\]

Vì điều kiện thành viên trùng nhau cho mọi kết quả, hai tập bằng nhau.

## 10. Định luật De Morgan

Hai công thức đặc biệt hữu ích khi phủ định điều kiện là:

\[
\boxed{(A\cup B)^c=A^c\cap B^c,}
\]

\[
\boxed{(A\cap B)^c=A^c\cup B^c.}
\]

Diễn giải:

- Không có biến cố nào trong \(A,B\) xảy ra nghĩa là \(A\) không xảy ra và \(B\) không xảy ra.
- Không phải cả hai cùng xảy ra nghĩa là ít nhất một trong hai không xảy ra.

### 10.1. Kiểm tra bằng ví dụ

Ta có

\[
A\cup B=\{2,4,5,6\},
\]

nên

\[
(A\cup B)^c=\{1,3\}.
\]

Mặt khác,

\[
A^c\cap B^c
=\{1,3,5\}\cap\{1,2,3\}
=\{1,3\}.
\]

Hai phía đúng bằng nhau.

### 10.2. Phân biệt hai câu phủ định

“Không phải vừa chẵn vừa ít nhất bằng 4” mô tả

\[
(A\cap B)^c=\{1,2,3,5\}.
\]

“Vừa không chẵn vừa không ít nhất bằng 4” mô tả

\[
A^c\cap B^c=\{1,3\}.
\]

Hai câu không cùng nghĩa. Khi phủ định một phép giao, phải đổi sang hợp các phần bù.

Trong chương trình:

```python
not (condition_a and condition_b)
```

tương đương với:

```python
(not condition_a) or (not condition_b)
```

## 11. Xung khắc, phủ hết và phân hoạch

### 11.1. Hai biến cố xung khắc

Hai biến cố \(A,B\) **xung khắc**, hay rời nhau, khi

\[
A\cap B=\varnothing.
\]

Chúng không thể cùng xảy ra trong một lần thử. Ví dụ, “kết quả bằng 1” và “kết quả bằng 6” là xung khắc.

Xung khắc khác với việc hai biến cố khác nhau. Hai tập khác nhau vẫn có thể có giao khác rỗng; \(A\) và \(B\) trong ví dụ xúc xắc chính là trường hợp đó.

Xung khắc cũng khác độc lập. Độc lập là một quan hệ về xác suất. Nếu hai biến cố xung khắc đều có xác suất dương, chúng không độc lập: biết một biến cố xảy ra sẽ loại trừ biến cố kia.

### 11.2. Một họ biến cố phủ hết không gian mẫu

Các biến cố \(A_1,\ldots,A_k\) **phủ hết** \(\Omega\) khi

\[
\bigcup_{i=1}^{k}A_i=\Omega.
\]

Điều này chỉ bảo đảm mỗi kết quả thuộc ít nhất một nhóm. Các nhóm vẫn có thể chồng lấn.

### 11.3. Phân hoạch

Một phân hoạch hữu hạn của \(\Omega\) gồm các biến cố không rỗng \(A_1,\ldots,A_k\) sao cho:

\[
A_i\cap A_j=\varnothing\quad\text{với }i\ne j,
\]

\[
\bigcup_{i=1}^{k}A_i=\Omega.
\]

Mỗi kết quả thuộc đúng một nhóm.

Ví dụ, “lẻ” và “chẵn” phân hoạch không gian mẫu xúc xắc. Trong dữ liệu yêu cầu, các nhóm “thành công”, “thất bại xử lý”, “hết thời gian chờ”, “bị hủy” chỉ tạo thành phân hoạch nếu quy ước phân loại bảo đảm mọi yêu cầu nhận đúng một nhãn trong số đó.

Đối với ba biến cố trở lên, phải kiểm tra rời nhau từng đôi. Việc giao của tất cả các nhóm bằng rỗng chưa đủ: trong ví dụ xúc xắc, \(A\cap B\cap C=\varnothing\), nhưng \(A\cap B=\{4,6\}\ne\varnothing\).

## 12. Chuyển từ phép toán biến cố sang công thức xác suất

Các đẳng thức tập hợp đúng bất kể xác suất có đồng đều hay không. Muốn tính một con số xác suất, cần thêm mô hình xác suất.

### 12.1. Phần bù

Vì \(A\) và \(A^c\) rời nhau, đồng thời hợp bằng \(\Omega\), nên

\[
\boxed{P(A^c)=1-P(A).}
\]

Đây thường là cách thuận tiện để tính biến cố “ít nhất một”: tìm phần bù “không có trường hợp nào” trước.

### 12.2. Hợp hai biến cố

Với hai biến cố bất kỳ:

\[
\boxed{P(A\cup B)=P(A)+P(B)-P(A\cap B).}
\]

Lý do trừ phần giao là khi cộng \(P(A)\) và \(P(B)\), vùng thuộc cả hai đã được tính hai lần.

Nếu \(A,B\) xung khắc, phần giao rỗng, nên

\[
P(A\cup B)=P(A)+P(B).
\]

Không được dùng phép cộng đơn giản khi chưa có lý do loại bỏ phần giao.

### 12.3. Hiệu và hiệu đối xứng

Do \(A\) được chia thành hai phần rời nhau \(A\setminus B\) và \(A\cap B\):

\[
\boxed{P(A\setminus B)=P(A)-P(A\cap B).}
\]

Hai phần \(A\setminus B\), \(B\setminus A\) cũng rời nhau, nên

\[
\boxed{P(A\triangle B)=P(A)+P(B)-2P(A\cap B).}
\]

### 12.4. Bao hàm và tính đơn điệu

Nếu \(A\subseteq B\), ta có

\[
P(A)\le P(B).
\]

Vì thế:

\[
P(A\cap B)\le P(A),\qquad
P(A)\le P(A\cup B).
\]

Những bất đẳng thức đơn giản này giúp phát hiện kết quả tính sai. Chẳng hạn, xác suất “thành công và nhanh” không thể lớn hơn xác suất “thành công”.

## 13. Tính cụ thể khi xúc xắc công bằng

Nếu xúc xắc công bằng, sáu kết quả có cùng xác suất. Khi đó, với mọi biến cố \(D\subseteq\Omega\):

\[
P(D)=\frac{|D|}{6}.
\]

Suy ra:

\[
P(A)=\frac36=\frac12,
\qquad
P(B)=\frac36=\frac12,
\]

\[
P(A\cap B)=\frac26=\frac13.
\]

Vì vậy:

\[
P(A\cup B)
=\frac12+\frac12-\frac13
=\frac23.
\]

Kiểm tra trực tiếp bằng tập \(\{2,4,5,6\}\) cũng cho \(4/6=2/3\).

Tương tự:

\[
P(A\setminus B)=\frac16,
\qquad
P(A\triangle B)=\frac26=\frac13.
\]

Nếu xúc xắc không công bằng, các phép toán vẫn cho đúng các tập kết quả trên, nhưng không thể lấy số phần tử chia cho \(6\). Khi ấy phải cộng xác suất của từng kết quả trong biến cố.

Một phép toán tập hợp không tự xác định xác suất. Ví dụ, \(A\cap B\) luôn có nghĩa “cả hai xảy ra”, nhưng \(P(A\cap B)=P(A)P(B)\) chỉ đúng khi hai biến cố độc lập. Trong ví dụ đang xét, \(1/3\ne(1/2)(1/2)\), nên \(A,B\) không độc lập.

## 14. Kết hợp ba hoặc nhiều biến cố

Với \(A_1,\ldots,A_k\):

- Ít nhất một xảy ra: \(\bigcup_{i=1}^{k}A_i\).
- Tất cả cùng xảy ra: \(\bigcap_{i=1}^{k}A_i\).
- Không biến cố nào xảy ra: \(\bigcap_{i=1}^{k}A_i^c\).
- Ít nhất một không xảy ra: \(\bigcup_{i=1}^{k}A_i^c\).

De Morgan mở rộng thành:

\[
\left(\bigcup_{i=1}^{k}A_i\right)^c
=\bigcap_{i=1}^{k}A_i^c,
\]

\[
\left(\bigcap_{i=1}^{k}A_i\right)^c
=\bigcup_{i=1}^{k}A_i^c.
\]

Với ba biến cố, công thức cộng có dạng:

\[
\begin{aligned}
P(A\cup B\cup C)
={}&P(A)+P(B)+P(C)\\
&-P(A\cap B)-P(A\cap C)-P(B\cap C)\\
&+P(A\cap B\cap C).
\end{aligned}
\]

Phần giao ba được cộng lại vì quá trình trừ các giao đôi đã trừ nó quá nhiều.

Trong ví dụ xúc xắc:

\[
A\cap B=\{4,6\},\quad
A\cap C=\{2\},\quad
B\cap C=\{5\},
\]

còn giao ba rỗng. Vì vậy:

\[
P(A\cup B\cup C)
=\frac{3+3+3-2-1-1+0}{6}
=\frac56.
\]

Kiểm tra trực tiếp: hợp ba biến cố là \(\{2,3,4,5,6\}\), chỉ thiếu kết quả \(1\).

Với hữu hạn hoặc đếm được nhiều biến cố, ta còn có cận hợp:

\[
P\left(\bigcup_i A_i\right)\le\sum_i P(A_i).
\]

Cận này không cần giả thiết độc lập và vẫn đúng khi các biến cố chồng lấn. Nó là một cận trên; nếu cộng được lớn hơn \(1\), có thể kết hợp thêm giới hạn xác suất không vượt \(1\).

## 15. Biểu diễn biến cố hữu hạn bằng tập hợp trong mã

Ta có thể kiểm tra các phép toán của ví dụ bằng kiểu `set` trong Python:

```python
omega = {1, 2, 3, 4, 5, 6}
a = {2, 4, 6}
b = {4, 5, 6}

intersection = a & b       # {4, 6}
union = a | b              # {2, 4, 5, 6}
complement_a = omega - a   # {1, 3, 5}
difference = a - b         # {2}
symmetric_difference = a ^ b  # {2, 5}

assert omega - (a | b) == (omega - a) & (omega - b)
assert a - b == a & (omega - b)
assert a ^ b == (a | b) - (a & b)
```

Thứ tự hiển thị các phần tử của tập không phải một phần của ý nghĩa toán học. Điều quan trọng là các tập chứa đúng cùng phần tử.

Đoạn mã dùng một không gian mẫu nhỏ có thể liệt kê đầy đủ. Với mô hình lớn, biến cố thường được biểu diễn bằng điều kiện hoặc công thức, thay vì lưu mọi kết quả trong bộ nhớ.

Ví dụ, biến cố “chuỗi 100 bit có ít nhất một bit 1” có thể được mô tả bằng một điều kiện ngắn. Liệt kê mọi kết quả của không gian mẫu sẽ cần xét \(2^{100}\) chuỗi, trong khi phần bù của biến cố chỉ là chuỗi toàn bit 0. Việc chọn biểu diễn phù hợp có thể thay đổi rất lớn chi phí tính toán.

## 16. Phân tích một yêu cầu từ phần mềm

Giả sử một phép thử là “chọn ngẫu nhiên một yêu cầu trong phạm vi khảo sát đã xác định”. Đặt:

- \(S\): yêu cầu thành công.
- \(Q\): yêu cầu có thời gian phản hồi dưới ngưỡng quy định.
- \(H\): yêu cầu được phục vụ từ bộ nhớ đệm.

Khi đó:

| Câu hỏi | Biến cố |
|---|---|
| Thành công và nhanh | \(S\cap Q\) |
| Thành công hoặc dùng bộ nhớ đệm, có thể cả hai | \(S\cup H\) |
| Thành công nhưng không nhanh | \(S\setminus Q=S\cap Q^c\) |
| Không đồng thời thành công và nhanh | \((S\cap Q)^c=S^c\cup Q^c\) |
| Không thành công và cũng không nhanh | \(S^c\cap Q^c\) |
| Đúng một trong hai điều kiện thành công, dùng bộ nhớ đệm | \(S\triangle H\) |
| Cả thành công, nhanh và dùng bộ nhớ đệm | \(S\cap Q\cap H\) |

Phải định nghĩa ngưỡng “nhanh” rõ ràng. Nếu \(Q\) là thời gian nhỏ hơn \(100\) ms, thì \(Q^c\) bao gồm thời gian từ \(100\) ms trở lên trong mô hình có thời gian phản hồi xác định.

Nếu có yêu cầu hết thời gian chờ và không có thời gian phản hồi, cần quy định chúng thuộc nhóm nào hoặc bổ sung thông tin để điều kiện luôn xác định. Một thuộc tính bị thiếu trong dữ liệu không tự động có cùng ý nghĩa với phủ định của thuộc tính đó.

Ví dụ này cho thấy phần khó không chỉ là ký hiệu. Lựa chọn không gian mẫu và diễn đạt chính xác điều kiện quyết định liệu phép tính xác suất sau đó có trả lời đúng câu hỏi hay không.

## 17. Những nhầm lẫn cần tránh

### “Hoặc” luôn có nghĩa chỉ được chọn một

Hợp dùng “hoặc” bao hàm: hai biến cố cùng xảy ra vẫn thuộc hợp. Nếu muốn đúng một, dùng hiệu đối xứng.

### Phủ định “và” bằng “và” của hai phủ định

Theo De Morgan, phủ định phép giao phải đổi sang hợp. Hai biểu thức \((A\cap B)^c\) và \(A^c\cap B^c\) khác nhau nói chung.

### Hai biến cố có cùng xác suất thì bằng nhau

Không đúng. Với xúc xắc công bằng, \(\{1\}\) và \(\{6\}\) đều có xác suất \(1/6\), nhưng là hai tập khác nhau.

### Hai biến cố khác nhau thì không thể cùng xảy ra

Không đúng. Chỉ điều kiện \(A\cap B=\varnothing\) mới diễn đạt xung khắc.

### Xác suất bằng không luôn đồng nghĩa với tập rỗng

Tập rỗng luôn có xác suất \(0\). Chiều ngược lại không đúng trong mọi mô hình xác suất. Trong ví dụ hữu hạn mà mọi kết quả có xác suất dương, một biến cố không rỗng sẽ có xác suất dương; không nên tự mở rộng đặc điểm đó sang tất cả mô hình.

### Mọi điều kiện đều có thể lấy phần bù mà không cần xác định phạm vi

Phần bù luôn tính tương đối với \(\Omega\). Thay đổi tập yêu cầu được khảo sát hoặc thêm loại kết quả mới có thể làm thay đổi phần bù.

## 18. Bài tập tự kiểm tra

### Bài 1: phép toán trực tiếp

Trong không gian mẫu xúc xắc, cho \(D=\{1,2,3\}\), \(E=\{3,4,5\}\). Tìm \(D\cap E\), \(D\cup E\), \(D\setminus E\), \(D\triangle E\).

**Gợi ý lời giải:** Lần lượt là \(\{3\}\), \(\{1,2,3,4,5\}\), \(\{1,2\}\), \(\{1,2,4,5\}\).

### Bài 2: diễn đạt phủ định

Cho \(S\) là “yêu cầu thành công”, \(Q\) là “yêu cầu nhanh”. Viết biến cố “ít nhất một trong hai điều kiện không được đáp ứng”.

**Gợi ý lời giải:** \(S^c\cup Q^c=(S\cap Q)^c\). Câu này bao gồm cả trường hợp cả hai điều kiện đều không được đáp ứng.

### Bài 3: phân biệt hợp và hiệu đối xứng

Gieo hai đồng xu, với kết quả có thứ tự \(\Omega=\{NN,NS,SN,SS\}\), trong đó \(N\) là ngửa, \(S\) là sấp. Cho \(A\) là đồng thứ nhất ngửa, \(B\) là đồng thứ hai ngửa. Tìm \(A\cup B\) và \(A\triangle B\).

**Gợi ý lời giải:** \(A\cup B=\{NN,NS,SN\}\) là ít nhất một mặt ngửa. \(A\triangle B=\{NS,SN\}\) là đúng một mặt ngửa.

### Bài 4: tính xác suất từ phần giao

Cho \(P(A)=0{,}6\), \(P(B)=0{,}5\), \(P(A\cap B)=0{,}3\). Tính \(P(A\cup B)\), \(P(A\setminus B)\), \(P(A\triangle B)\), và xác suất không biến cố nào xảy ra.

**Gợi ý lời giải:** Các giá trị lần lượt là \(0{,}8\), \(0{,}3\), \(0{,}5\), và \(0{,}2\).

### Bài 5: kiểm tra phát biểu phân hoạch

Ba biến cố có hợp bằng \(\Omega\) và giao của cả ba bằng rỗng. Có thể kết luận chúng tạo thành một phân hoạch không?

**Gợi ý lời giải:** Chưa. Cần kiểm tra giao của từng cặp đều rỗng, đồng thời các phần trong phân hoạch không rỗng. Giao ba rỗng không loại trừ khả năng hai biến cố vẫn chồng lấn.

## 19. Những điều cần nắm vững

Biến cố là tập các kết quả. Giao mô tả “và”, hợp mô tả “ít nhất một”, phần bù mô tả “không”, hiệu mô tả “có điều kiện này nhưng không có điều kiện kia”, và hiệu đối xứng mô tả “đúng một”.

Các quy tắc tập hợp cho phép biến đổi và kiểm tra điều kiện trước khi tính xác suất. Đặc biệt, De Morgan giúp phủ định đúng một yêu cầu, còn phân tích các vùng rời nhau giải thích vì sao công thức cộng phải trừ phần giao.

Khi làm bài hoặc xây mô hình phần mềm, hãy xác định cùng một không gian mẫu, viết biến cố bằng tập hợp hoặc điều kiện rõ ràng, rồi mới chuyển sang công thức xác suất phù hợp.
