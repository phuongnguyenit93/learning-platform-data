# Các đẳng thức tập hợp và đối ngẫu với logic

Một người dùng thuộc nhóm “đang hoạt động và có quyền đọc hoặc quyền ghi” khi và chỉ khi người đó thuộc ít nhất một trong hai nhóm: “đang hoạt động và có quyền đọc”, “đang hoạt động và có quyền ghi”. Hai cách mô tả khác nhau nhưng chọn đúng cùng các phần tử. Đó là một đẳng thức tập hợp, đồng thời là một quy tắc phân phối trong logic.

Bài học thuộc chương **Tập hợp**, trong nền tảng toán học cho khoa học máy tính. Ta sẽ liên kết phép toán tập hợp với các phép nối logic, dùng sự liên kết ấy để chứng minh và rút gọn biểu thức, rồi tìm hiểu nguyên lý đối ngẫu giữa hợp và giao. Mục tiêu là thao tác bằng ký hiệu có căn cứ, thay vì ghi nhớ các công thức rời rạc.

## 1. Cố định tập vũ trụ trước khi dùng phần bù

Trong toàn bài, cố định tập vũ trụ \(U\), và các tập \(A,B,C\) đều là tập con của \(U\). Ký hiệu phần bù:

\[
A^c=U\setminus A.
\]

Với một phần tử \(x\in U\), đặt:

\[
p:\ x\in A,
\qquad
q:\ x\in B,
\qquad
r:\ x\in C.
\]

Khi ấy:

| Phép toán tập hợp | Điều kiện để \(x\) thuộc kết quả | Phép logic tương ứng |
|---|---|---|
| \(A\cup B\) | Thuộc ít nhất một trong hai tập | \(p\lor q\) |
| \(A\cap B\) | Thuộc cả hai tập | \(p\land q\) |
| \(A^c\) | Không thuộc \(A\), trong miền \(U\) | \(\neg p\) |
| \(A\setminus B\) | Thuộc \(A\), không thuộc \(B\) | \(p\land\neg q\) |
| \(U\) | Mọi \(x\) đang xét đều thuộc | Đúng |
| \(\varnothing\) | Không \(x\) nào đang xét thuộc | Sai |

Phép “hoặc” của hợp là hoặc bao hàm: phần tử thuộc cả hai tập vẫn thuộc hợp.

Điều kiện \(x\in U\) giúp phần bù tương ứng chính xác với phủ định. Nếu đổi tập vũ trụ giữa chừng, ý nghĩa của \(A^c\) có thể đổi.

## 2. Đẳng thức tập hợp tương ứng với tương đương logic

Hai tập bằng nhau khi và chỉ khi chúng có cùng phần tử:

\[
A=B
\iff
\forall x\in U,\quad x\in A\iff x\in B.
\]

Do đó, muốn chứng minh hai biểu thức tập hợp bằng nhau, ta có thể:

1. Lấy \(x\in U\) tùy ý.
2. Viết điều kiện thuộc biểu thức bên trái thành công thức logic.
3. Dùng các tương đương logic hợp lệ.
4. Viết lại thành điều kiện thuộc biểu thức bên phải.

Một đẳng thức như:

\[
A\cap(B\cup C)=(A\cap B)\cup(A\cap C)
\]

đúng với mọi \(A,B,C\subseteq U\) vì:

\[
p\land(q\lor r)
\iff
(p\land q)\lor(p\land r).
\]

Đẳng thức tập hợp mô tả cùng một nhóm phần tử; tương đương logic mô tả cùng một giá trị chân lý cho từng phần tử.

### 2.1. Phân biệt đẳng thức và bao hàm

Quan hệ bao hàm tương ứng với kéo theo:

\[
A\subseteq B
\iff
\forall x\in U,\quad x\in A\to x\in B.
\]

Đẳng thức cần hai chiều. Nếu chuỗi lập luận chỉ cho \(x\in E\Rightarrow x\in F\), ta mới có \(E\subseteq F\), chưa có \(E=F\).

## 3. Các luật giao hoán, kết hợp và lũy đẳng

### 3.1. Giao hoán

\[
A\cup B=B\cup A,
\]

\[
A\cap B=B\cap A.
\]

Thứ tự nêu hai điều kiện không thay đổi phần tử được chọn. Các luật tương ứng là:

\[
p\lor q\iff q\lor p,
\qquad
p\land q\iff q\land p.
\]

### 3.2. Kết hợp

\[
(A\cup B)\cup C=A\cup(B\cup C),
\]

\[
(A\cap B)\cap C=A\cap(B\cap C).
\]

Vì thế, có thể viết \(A\cup B\cup C\) hoặc \(A\cap B\cap C\) mà không gây nhập nhằng về cách đặt ngoặc giữa các phép cùng loại.

Không được dùng luật kết hợp này để bỏ tùy ý dấu ngoặc giữa hợp và giao. Hai phép khác loại cần được xử lý theo đúng biểu thức.

### 3.3. Lũy đẳng

\[
A\cup A=A,
\qquad
A\cap A=A.
\]

Đưa cùng một điều kiện vào hai lần không tạo thêm hoặc bớt phần tử. Tương ứng:

\[
p\lor p\iff p,
\qquad
p\land p\iff p.
\]

Điều này cũng phản ánh rằng tập hợp không đếm số lần xuất hiện của một phần tử.

## 4. Luật với tập rỗng, tập vũ trụ và phần bù

| Tên luật | Đẳng thức với hợp | Đẳng thức tương ứng với giao |
|---|---|---|
| Phần tử trung hòa | \(A\cup\varnothing=A\) | \(A\cap U=A\) |
| Phần tử hấp thụ của phép toán | \(A\cup U=U\) | \(A\cap\varnothing=\varnothing\) |
| Phần bù | \(A\cup A^c=U\) | \(A\cap A^c=\varnothing\) |

Các hằng Đúng và Sai trong logic có vai trò tương ứng:

\[
p\lor\text{Sai}\iff p,
\qquad
p\land\text{Đúng}\iff p,
\]

\[
p\lor\text{Đúng}\iff\text{Đúng},
\qquad
p\land\text{Sai}\iff\text{Sai}.
\]

Ngoài ra:

\[
(A^c)^c=A,
\]

\[
U^c=\varnothing,
\qquad
\varnothing^c=U.
\]

Luật phần bù kép tương ứng với phủ định kép \(\neg\neg p\iff p\). Tất cả các phần bù trong những công thức này phải được lấy đối với cùng \(U\).

## 5. Hai luật phân phối

Trong đại số tập hợp, cả giao qua hợp và hợp qua giao đều phân phối:

\[
\boxed{A\cap(B\cup C)=(A\cap B)\cup(A\cap C),}
\]

\[
\boxed{A\cup(B\cap C)=(A\cup B)\cap(A\cup C).}
\]

Luật thứ hai khác với trực giác từ phép cộng và phép nhân số học, nơi phép cộng không phân phối qua phép nhân theo cùng kiểu. Phải sử dụng quy tắc của phép toán đang xét, không chuyển máy móc từ một loại đại số khác.

### 5.1. Chứng minh luật thứ nhất bằng phần tử

Với \(x\in U\) tùy ý:

\[
\begin{aligned}
x\in A\cap(B\cup C)
&\iff x\in A\land(x\in B\lor x\in C)\\
&\iff (x\in A\land x\in B)\lor(x\in A\land x\in C)\\
&\iff x\in(A\cap B)\cup(A\cap C).
\end{aligned}
\]

Vì điều này đúng với mọi \(x\), hai tập bằng nhau.

### 5.2. Đọc theo bộ lọc dữ liệu

Nếu \(A\) là người dùng hoạt động, \(B\) là người có quyền đọc và \(C\) là người có quyền ghi, thì:

\[
A\cap(B\cup C)
\]

chọn người hoạt động có ít nhất một trong hai quyền. Biểu thức:

\[
(A\cap B)\cup(A\cap C)
\]

chọn hợp của hai nhóm “hoạt động và đọc được”, “hoạt động và ghi được”. Luật phân phối bảo đảm hai cách chọn cùng kết quả.

## 6. Luật hấp thụ

Hai luật hấp thụ là:

\[
A\cup(A\cap B)=A,
\]

\[
A\cap(A\cup B)=A.
\]

Luật đầu đúng vì \(A\cap B\subseteq A\): hợp thêm một tập con không làm \(A\) lớn hơn.

Luật thứ hai đúng vì \(A\subseteq A\cup B\): giao \(A\) với một tập chứa nó vẫn giữ nguyên \(A\).

Tương ứng trong logic:

\[
p\lor(p\land q)\iff p,
\]

\[
p\land(p\lor q)\iff p.
\]

### Ví dụ loại bỏ điều kiện dư

Nhóm “người dùng có quyền đọc hoặc người dùng vừa có quyền đọc vừa có quyền ghi” chính là nhóm có quyền đọc. Điều kiện thêm ở nhánh thứ hai không mở rộng kết quả.

Tuy nhiên, không được suy từ luật này rằng \(A\cup B=A\) với \(B\) bất kỳ. Điều làm luật đúng là nhánh thêm có dạng \(A\cap B\), vốn đã nằm trong \(A\).

## 7. Hai luật De Morgan

Phần bù của một hợp là giao các phần bù:

\[
\boxed{(A\cup B)^c=A^c\cap B^c.}
\]

Phần bù của một giao là hợp các phần bù:

\[
\boxed{(A\cap B)^c=A^c\cup B^c.}
\]

Các luật logic tương ứng:

\[
\neg(p\lor q)\iff\neg p\land\neg q,
\]

\[
\neg(p\land q)\iff\neg p\lor\neg q.
\]

### 7.1. Chứng minh luật thứ nhất

Với \(x\in U\):

\[
\begin{aligned}
x\in(A\cup B)^c
&\iff\neg(x\in A\cup B)\\
&\iff\neg(x\in A\lor x\in B)\\
&\iff x\notin A\land x\notin B\\
&\iff x\in A^c\cap B^c.
\end{aligned}
\]

### 7.2. Ý nghĩa của “không thuộc cả hai”

Phát biểu “không thuộc giao \(A\cap B\)” nghĩa là thiếu ít nhất một trong hai điều kiện. Nó không yêu cầu thiếu cả hai.

Ví dụ, không phải người dùng vừa hoạt động vừa có quyền đọc nghĩa là người dùng không hoạt động **hoặc** không có quyền đọc. Một người chỉ thiếu một điều kiện đã nằm ngoài giao.

### 7.3. Kiểm tra một luật bằng bảng chân lý

| \(p\) | \(q\) | \(\neg(p\lor q)\) | \(\neg p\land\neg q\) |
|---|---|---|---|
| Sai | Sai | Đúng | Đúng |
| Sai | Đúng | Sai | Sai |
| Đúng | Sai | Sai | Sai |
| Đúng | Đúng | Sai | Sai |

Hai cột cuối trùng nhau ở mọi trường hợp. Vì mỗi phần tử có một trong bốn mẫu thuộc/không thuộc hai tập, bảng chân lý giải thích đẳng thức cho mọi phần tử.

## 8. Nguyên lý đối ngẫu

Trong các đẳng thức đại số tập hợp được lập từ hợp, giao, phần bù, \(U\) và \(\varnothing\), ta có thể tạo một đẳng thức **đối ngẫu** bằng cách đồng thời đổi:

\[
\cup\longleftrightarrow\cap,
\qquad
U\longleftrightarrow\varnothing.
\]

Các biến tập hợp và phép phần bù được giữ nguyên. Dấu bằng cũng được giữ nguyên.

Nếu biểu thức ban đầu là một đẳng thức đúng với mọi tập con của \(U\), đẳng thức đối ngẫu cũng đúng.

| Đẳng thức | Đẳng thức đối ngẫu |
|---|---|
| \(A\cup\varnothing=A\) | \(A\cap U=A\) |
| \(A\cup U=U\) | \(A\cap\varnothing=\varnothing\) |
| \(A\cup A^c=U\) | \(A\cap A^c=\varnothing\) |
| \(A\cup(A\cap B)=A\) | \(A\cap(A\cup B)=A\) |
| \(A\cap(B\cup C)=(A\cap B)\cup(A\cap C)\) | \(A\cup(B\cap C)=(A\cup B)\cap(A\cup C)\) |

Trong logic, phép đổi tương ứng là:

\[
\lor\longleftrightarrow\land,
\qquad
\text{Đúng}\longleftrightarrow\text{Sai}.
\]

### 8.1. Vì sao phép đổi này có cơ sở?

Một cách nhìn là thay mọi biến tập hợp bằng phần bù của nó trong một đẳng thức đúng, sau đó lấy phần bù hai vế. Các luật De Morgan sẽ đổi hợp thành giao, giao thành hợp và đổi \(U\) với \(\varnothing\).

Ví dụ, bắt đầu từ:

\[
A\cup(A\cap B)=A.
\]

Thay \(A\) bởi \(A^c\), \(B\) bởi \(B^c\):

\[
A^c\cup(A^c\cap B^c)=A^c.
\]

Lấy phần bù hai vế và dùng De Morgan, phần bù kép:

\[
A\cap(A\cup B)=A.
\]

Ta nhận được luật hấp thụ đối ngẫu.

### 8.2. Đối ngẫu không phải là lấy phần bù một vế

Chỉ thay \(\cup\) bằng \(\cap\) ở một chỗ có thể làm đẳng thức sai. Phép đổi phải được áp dụng nhất quán trên toàn đẳng thức, kể cả các hằng \(U\), \(\varnothing\).

Nguyên lý được nêu ở đây dành cho **đẳng thức**. Nếu làm việc với bao hàm, không được tự đổi phép toán rồi giữ nguyên hướng \(\subseteq\). Chẳng hạn:

\[
A\cap B\subseteq A
\]

tương ứng với:

\[
A\cup B\supseteq A,
\]

chứ không phải \(A\cup B\subseteq A\).

## 9. Phép hiệu cần được viết bằng giao và phần bù

Theo định nghĩa:

\[
A\setminus B=A\cap B^c.
\]

Vì vậy, có thể phân tích các công thức có hiệu bằng những luật đã học.

### 9.1. Bỏ hợp của hai tập

\[
A\setminus(B\cup C)
=(A\setminus B)\cap(A\setminus C).
\]

Chứng minh:

\[
\begin{aligned}
A\setminus(B\cup C)
&=A\cap(B\cup C)^c\\
&=A\cap B^c\cap C^c\\
&=(A\cap B^c)\cap(A\cap C^c)\\
&=(A\setminus B)\cap(A\setminus C).
\end{aligned}
\]

Ở dòng thứ ba, việc xuất hiện hai lần \(A\) không thay đổi kết quả nhờ luật lũy đẳng.

### 9.2. Bỏ giao của hai tập

\[
A\setminus(B\cap C)
=(A\setminus B)\cup(A\setminus C).
\]

Ta có:

\[
A\cap(B\cap C)^c
=A\cap(B^c\cup C^c),
\]

rồi dùng phân phối.

### 9.3. Không coi hiệu là phép toán kết hợp

Nói chung:

\[
(A\setminus B)\setminus C
\ne
A\setminus(B\setminus C).
\]

Ví dụ:

\[
A=\{1,2\},\quad B=\{2\},\quad C=\{2\}.
\]

Vế trái bằng \(\{1\}\), còn \(B\setminus C=\varnothing\), nên vế phải bằng \(A=\{1,2\}\).

Phép hiệu cũng không giao hoán. Các tính chất của hợp và giao không tự chuyển sang hiệu.

## 10. Rút gọn biểu thức có giải thích từng bước

Xét:

\[
E=(A\cap B)\cup(A\cap B^c).
\]

Dùng phân phối theo chiều gom nhân tử:

\[
E=A\cap(B\cup B^c).
\]

Dùng luật phần bù:

\[
E=A\cap U.
\]

Dùng luật trung hòa:

\[
\boxed{E=A.}
\]

Ý nghĩa: chia \(A\) thành nhóm thuộc \(B\) và nhóm không thuộc \(B\), rồi hợp lại, sẽ thu được toàn bộ \(A\).

Đẳng thức đối ngẫu là:

\[
(A\cup B)\cap(A\cup B^c)=A.
\]

Có thể rút gọn trực tiếp:

\[
(A\cup B)\cap(A\cup B^c)
=A\cup(B\cap B^c)
=A\cup\varnothing
=A.
\]

Cách ghi tên luật hoặc nêu rõ phép biến đổi giúp người đọc kiểm tra chuỗi đẳng thức. Không nên bỏ qua một bước quan trọng chỉ vì biểu thức cuối nhìn có vẻ đơn giản.

## 11. Ứng dụng vào các điều kiện lựa chọn dữ liệu

Gọi \(U\) là tập người dùng, \(A\) là người đang hoạt động và \(B\) là người có quyền đọc.

Hai bộ lọc:

```text
active(user) or (active(user) and can_read(user))
```

và:

```text
active(user)
```

chọn cùng tập người dùng theo luật hấp thụ.

Hai bộ lọc:

```text
not (active(user) and can_read(user))
```

và:

```text
not active(user) or not can_read(user)
```

chọn cùng tập theo De Morgan.

Sự tương ứng này giả sử các điều kiện có giá trị Boolean xác định và mô tả các thuộc tính nhất quán của cùng đối tượng trong cùng ngữ cảnh. Đẳng thức tập hợp cho sự bằng nhau về tập kết quả; nó không tự cho rằng hai cách thực thi có cùng số phép tính hoặc cùng thứ tự đánh giá.

### Ví dụ giảm nhánh lựa chọn dư

Nếu một quy tắc chọn:

\[
(A\cap B)\cup(A\cap B^c)\cup C,
\]

thì hai nhánh đầu hợp thành \(A\), nên toàn bộ quy tắc tương đương:

\[
A\cup C.
\]

Muốn sử dụng điều này trong đặc tả, cần kiểm tra \(B^c\) thực sự là phần bù của \(B\) trong cùng miền \(U\). Hai nhóm được gọi bằng những tên có vẻ đối lập chưa chắc đã là phần bù chính xác.

## 12. Những lỗi thường gặp

### 12.1. Nhầm hợp với hoặc loại trừ

Phần tử thuộc cả \(A\) và \(B\) vẫn thuộc \(A\cup B\). Nếu chỉ muốn thuộc đúng một tập, phải dùng một điều kiện khác, chẳng hạn:

\[
(A\setminus B)\cup(B\setminus A).
\]

### 12.2. Phủ định nhưng không đổi phép nối

\((A\cup B)^c\) là \(A^c\cap B^c\), không phải \(A^c\cup B^c\). Khi đẩy phần bù qua hợp hoặc giao, phải đổi loại phép toán.

### 12.3. Đổi tập vũ trụ

Hai phần bù chỉ có thể được thao tác theo các công thức chung khi chúng lấy đối với cùng một miền đã cố định.

### 12.4. Bỏ ngoặc giữa các phép khác loại

\(A\cap(B\cup C)\) không phải \((A\cap B)\cup C\) nói chung. Luật kết hợp không cho phép bỏ ngoặc tùy ý giữa hợp và giao.

### 12.5. Kiểm tra một ví dụ rồi kết luận đẳng thức tổng quát

Một ví dụ hữu hạn có thể minh họa luật. Nó chưa chứng minh luật đúng với mọi tập. Muốn chứng minh tổng quát, dùng phần tử tùy ý, bao hàm hai chiều, bảng chân lý đầy đủ hoặc các đẳng thức đã được thiết lập.

### 12.6. Coi đối ngẫu là sự thay ký hiệu tùy tiện

Phải đổi đồng thời hợp/giao và vũ trụ/rỗng trên toàn đẳng thức. Với phép hiệu, nên khai triển thành giao với phần bù trước khi tìm dạng đối ngẫu theo nguyên lý đã nêu.

## 13. Bài tập có lời giải

### Bài 1: Chuyển sang logic

Với \(x\in U\), viết điều kiện \(x\in(A\cup B)\cap C^c\) bằng các mệnh đề \(p:x\in A\), \(q:x\in B\), \(r:x\in C\).

**Lời giải:** \((p\lor q)\land\neg r\).

### Bài 2: Rút gọn bằng hấp thụ

Rút gọn:

\[
A\cup(A\cap B)\cup(A\cap C).
\]

**Lời giải:** hai lần áp dụng hấp thụ cho kết quả \(A\). Mỗi tập được hợp thêm đều là tập con của \(A\).

### Bài 3: Phần bù của một biểu thức

Viết không có phần bù phủ toàn bộ biểu thức:

\[
(A\cap B^c)^c.
\]

**Lời giải:** theo De Morgan và phần bù kép:

\[
(A\cap B^c)^c=A^c\cup(B^c)^c=A^c\cup B.
\]

### Bài 4: Tìm đẳng thức đối ngẫu

Tìm đối ngẫu của:

\[
A\cup\varnothing=A.
\]

**Lời giải:** đổi hợp thành giao và tập rỗng thành tập vũ trụ:

\[
A\cap U=A.
\]

Nếu chỉ đổi \(\cup\) thành \(\cap\) mà giữ \(\varnothing\), sẽ có \(A\cap\varnothing=A\), vốn sai khi \(A\) không rỗng.

### Bài 5: Dùng phân phối theo chiều gom

Rút gọn:

\[
(A\cup B)\cap(A\cup B^c).
\]

**Lời giải:**

\[
(A\cup B)\cap(A\cup B^c)
=A\cup(B\cap B^c)
=A\cup\varnothing
=A.
\]

### Bài 6: Bác bỏ một công thức sai

Một người viết \((A\cup B)^c=A^c\cup B^c\). Tìm phản ví dụ.

**Lời giải:** lấy \(U=\{1,2\}\), \(A=\{1\}\), \(B=\{2\}\). Vế trái là \(U^c=\varnothing\); vế phải là \(\{2\}\cup\{1\}=U\). Hai tập khác nhau.

### Bài 7: Đẳng thức hay bao hàm?

Nếu chỉ chứng minh \(x\in E\Rightarrow x\in F\) với mọi \(x\in U\), đã đủ kết luận \(E=F\) chưa?

**Lời giải:** chưa. Mới có \(E\subseteq F\). Cần thêm chiều \(x\in F\Rightarrow x\in E\), hoặc một chuỗi tương đương đúng ở mọi bước.

### Bài 8: Hiệu của một hợp

Chứng minh:

\[
A\setminus(B\cup C)=(A\setminus B)\cap(A\setminus C)
\]

bằng logic thành viên.

**Lời giải:** với \(x\in U\), đặt \(p,q,r\) như trên. Điều kiện vế trái là \(p\land\neg(q\lor r)\), tương đương \(p\land\neg q\land\neg r\), rồi tương đương \((p\land\neg q)\land(p\land\neg r)\), chính là điều kiện vế phải.

## 14. Điều cần giữ khi biến đổi tập hợp

Mỗi phép toán tập hợp có một phép nối logic tương ứng trên điều kiện thuộc. Nhờ đó, đẳng thức tập hợp có thể được chứng minh bằng tương đương logic cho phần tử tùy ý. Hợp/giao, vũ trụ/rỗng tạo các cặp đối ngẫu; phần bù nối chúng qua các luật De Morgan.

Khi rút gọn, hãy giữ cùng tập vũ trụ, theo dõi dấu ngoặc và phân biệt chiều kéo theo với tương đương. Khi nghi ngờ một công thức, chuyển nó thành điều kiện thành viên hoặc tìm một phần tử làm hai vế khác nhau. Cách làm này giúp các phép biến đổi vừa rõ nghĩa vừa có thể kiểm chứng.