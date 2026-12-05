# Quy tắc suy diễn với lượng từ và điều kiện sử dụng

Trong **Computer Science Mathematical Foundations**, logic vị từ cho phép diễn đạt thuộc tính của đối tượng và mối liên hệ giữa nhiều đối tượng. Lượng từ phổ dụng và lượng từ tồn tại giúp phát biểu các quy tắc áp dụng cho mọi phần tử hoặc ít nhất một phần tử trong miền. Để suy luận từ những phát biểu này một cách đúng đắn, ta cần nắm các quy tắc suy diễn tương ứng và điều kiện áp dụng của chúng.

Bài học tập trung vào bốn quy tắc cơ bản: phổ dụng hóa (universal generalization), phổ dụng hóa cụ thể hay phổ dụng thể hóa (universal instantiation), tồn tại hóa (existential generalization) và tồn tại thể hóa (existential instantiation/elimination). Ta cũng xét cách kết hợp lượng từ với kéo theo, cách dùng nhân chứng tồn tại, các lỗi suy luận thường gặp và quy trình kiểm tra một lập luận.

## 1. Nhắc lại miền, vị từ và lượng từ

Một **miền diễn giải** (domain) là tập các đối tượng đang được xét. Vị từ biểu diễn thuộc tính hoặc quan hệ của các đối tượng. Ví dụ, với miền là tất cả người trong một tổ chức:

- \(Employee(x)\): \(x\) là nhân viên.
- \(HasAccount(x)\): \(x\) có tài khoản.
- \(CanAccess(x, r)\): \(x\) có quyền truy cập tài nguyên \(r\).

Biểu thức \(Employee(x)\) chưa là mệnh đề có giá trị chân lý cố định nếu chưa xác định \(x\). Khi gắn lượng từ, ta có thể phát biểu một mệnh đề về toàn miền:

- **Lượng từ phổ dụng** \(\forall x\,P(x)\): mọi đối tượng \(x\) trong miền đều thỏa mãn \(P\).
- **Lượng từ tồn tại** \(\exists x\,P(x)\): có ít nhất một đối tượng \(x\) trong miền thỏa mãn \(P\).

Ví dụ:

\[
\forall x\,(Employee(x)\rightarrow HasAccount(x))
\]

nghĩa là mọi nhân viên đều có tài khoản. Còn:

\[
\exists x\,(Employee(x)\land HasAccount(x))
\]

nghĩa là có ít nhất một nhân viên có tài khoản.

Một biến nằm trong phạm vi của lượng từ tương ứng được gọi là **biến bị ràng buộc** (bound variable). Biến chưa bị lượng từ nào ràng buộc được gọi là **biến tự do** (free variable). Trong \(\forall x(P(x)\land Q(y))\), \(x\) là biến bị ràng buộc, còn \(y\) là biến tự do. Một công thức không còn biến tự do là một câu đóng và có thể được đánh giá trong một diễn giải đã cho.

Các quy tắc trong bài giả định miền và ý nghĩa của các vị từ đã được xác định. Trong logic vị từ cổ điển, miền thường được quy ước là không rỗng; nếu một hệ hình thức cho phép miền rỗng thì phải nêu rõ quy ước đó, vì mọi bước cần một nhân chứng đều đòi hỏi miền có phần tử. Khi dùng một hằng hoặc một nhân chứng, ta cũng giả định ký hiệu đó chỉ một phần tử hợp lệ của miền.

## 2. Bốn quy tắc suy diễn cơ bản

Bảng sau tóm tắt hướng suy luận của bốn quy tắc. \(c\) là một hằng chỉ một đối tượng trong miền; khi một quy tắc yêu cầu đối tượng tùy ý hoặc hằng mới, điều kiện đó phải được kiểm tra riêng.

| Quy tắc | Dạng suy diễn | Ý nghĩa |
|---|---|---|
| Phổ dụng thể hóa (UI) | \(\forall x\,P(x)\Rightarrow P(c)\) | Từ điều đúng với mọi đối tượng, suy ra điều đúng với một đối tượng cụ thể trong miền. |
| Phổ dụng hóa (UG) | \(P(c)\Rightarrow\forall x\,P(x)\) khi \(c\) tùy ý | Từ một đối tượng đại diện tùy ý, suy ra điều đúng với mọi đối tượng. |
| Tồn tại hóa (EG) | \(P(c)\Rightarrow\exists x\,P(x)\) | Từ một trường hợp cụ thể, suy ra có ít nhất một trường hợp thỏa mãn. |
| Tồn tại thể hóa (EI/EE) | \(\exists x\,P(x)\) cho phép xét \(P(c)\) với \(c\) mới trong một chứng minh con | Tạm đặt tên cho một nhân chứng chưa biết để suy luận; kết luận cuối không được phụ thuộc vào tên nhân chứng. |

Ký hiệu \(\Rightarrow\) trong bảng diễn đạt hướng suy luận được cho phép theo quy tắc và điều kiện kèm theo. Nó không có nghĩa mọi cách bỏ qua điều kiện đều hợp lệ.

## 3. Phổ dụng thể hóa: từ mọi đối tượng đến một đối tượng

**Phổ dụng thể hóa** (Universal Instantiation, UI), còn được gọi là loại bỏ lượng từ phổ dụng, cho phép thay biến bị ràng buộc bởi một đối tượng cụ thể trong miền:

\[
\frac{\forall x\,P(x)}{P(c)}\quad (c\in D).
\]

Nếu biết mọi nhân viên đều có tài khoản, ta có thể kết luận một nhân viên cụ thể, chẳng hạn An, có tài khoản:

\[
\forall x\,(Employee(x)\rightarrow HasAccount(x))
\]

\[
Employee(An)
\]

\[
\therefore HasAccount(An).
\]

Lập luận gồm hai bước:

1. Áp dụng UI vào mệnh đề phổ dụng để có \(Employee(An)\rightarrow HasAccount(An)\).
2. Kết hợp với \(Employee(An)\) bằng modus ponens để suy ra \(HasAccount(An)\).

Điều kiện sử dụng UI:

- Đối tượng được thay vào phải thuộc miền đang xét và biểu thức thay thế phải có đúng kiểu/loại đối tượng của biến.
- Chỉ thay các lần xuất hiện tự do của biến trong phạm vi lượng từ tương ứng; không làm thay đổi biến bị ràng buộc bởi một lượng từ lồng bên trong.
- Việc thay thế phải tránh **bắt giữ biến** (variable capture). Nếu biểu thức thay thế chứa một biến tự do trùng tên với biến bị lượng từ bên trong ràng buộc, cần đổi tên biến bị ràng buộc trước.

Ví dụ, từ \(\forall x\,Likes(x,Tea)\) có thể suy ra \(Likes(Mai,Tea)\) nếu \(Mai\) là một đối tượng trong miền người. Ta không thể dùng UI để thay \(x\) bằng một giá trị không thuộc miền đã định nghĩa.

## 4. Phổ dụng hóa: từ một đối tượng tùy ý đến mọi đối tượng

**Phổ dụng hóa** (Universal Generalization, UG), còn gọi là đưa lượng từ phổ dụng vào, cho phép kết luận \(\forall x\,P(x)\) sau khi đã chứng minh \(P(c)\) cho một đối tượng \(c\) được chọn **tùy ý**:

\[
\frac{P(c)}{\forall x\,P(x)}\quad
\text{nếu }c\text{ là đối tượng tùy ý.}
\]

Từ “tùy ý” là điều kiện cốt lõi. Ta không chọn \(c\) vì biết trước nó có thuộc tính cần chứng minh; ta chọn một phần tử đại diện mà không giả định gì đặc biệt về nó, rồi chứng minh kết quả chỉ dựa trên những giả định chung hợp lệ.

### Ví dụ chứng minh một mệnh đề phổ dụng

Cho miền là các số nguyên và cần chứng minh:

\[
\forall n\in\mathbb{Z},\quad n+0=n.
\]

Ta lấy \(n\) là một số nguyên tùy ý. Theo tính chất phần tử đơn vị của phép cộng số nguyên, \(n+0=n\). Vì \(n\) không được chọn theo một thuộc tính đặc biệt nào, kết luận đúng với mọi số nguyên:

\[
\therefore \forall n\in\mathbb{Z},\quad n+0=n.
\]

### Khi nào không được phổ dụng hóa?

Giả sử miền là tất cả người trong một lớp và ta biết \(Student(Lan)\). Không thể suy ra \(\forall x\,Student(x)\), vì Lan là một đối tượng cụ thể được nêu trong tiền đề, không phải đại diện tùy ý cho mọi người trong miền.

Trong hệ chứng minh tự nhiên, một điều kiện thường được diễn đạt như sau: biến/hằng đại diện \(c\) không được xuất hiện tự do trong bất kỳ giả định chưa được loại bỏ nào mà kết luận phổ dụng sẽ phụ thuộc vào. Nếu chứng minh \(P(c)\) dựa trên giả định riêng \(R(c)\), ta chưa thể kết luận \(\forall x\,P(x)\).

Ví dụ, từ giả định \(Prime(c)\) và một phép suy luận cho ra \(c>1\), không thể kết luận mọi số nguyên đều lớn hơn 1. Kết quả chỉ được chứng minh cho một đối tượng đã bị ràng buộc bởi giả định riêng.

## 5. Tồn tại hóa: từ một trường hợp đến sự tồn tại

**Tồn tại hóa** (Existential Generalization, EG), còn gọi là đưa lượng từ tồn tại vào, cho phép từ một đối tượng cụ thể thỏa mãn vị từ suy ra có ít nhất một đối tượng thỏa mãn vị từ đó:

\[
\frac{P(c)}{\exists x\,P(x)}\quad (c\in D).
\]

Ví dụ, nếu đã biết \(Admin(An)\), ta có thể kết luận:

\[
\exists x\,Admin(x).
\]

Ta không cần biết còn ai là quản trị viên; chỉ một trường hợp đã đủ chứng minh sự tồn tại. Quy tắc này không đòi hỏi \(c\) phải tùy ý. \(c\) có thể là một đối tượng cụ thể miễn là nó thuộc miền và tiền đề \(P(c)\) đã được chứng minh.

Tồn tại hóa cũng áp dụng cho một mệnh đề phức hợp. Nếu biết \(Employee(An)\land Certified(An)\), ta có thể suy ra:

\[
\exists x\,(Employee(x)\land Certified(x)).
\]

Lưu ý rằng vị từ trong kết luận phải giữ đúng thuộc tính đã chứng minh. Từ \(Employee(An)\) chỉ suy ra \(\exists x\,Employee(x)\), không thể tự thêm điều kiện \(HasAccount(x)\) nếu chưa có bằng chứng.

## 6. Tồn tại thể hóa và cách dùng nhân chứng

**Tồn tại thể hóa** (Existential Instantiation, EI) thường được dùng trong một chứng minh như bước đưa ra một **nhân chứng** (witness) mới. Từ \(\exists x\,P(x)\), ta biết có ít nhất một đối tượng thỏa mãn \(P\), nhưng chưa biết đó là đối tượng nào. Ta đặt một ký hiệu mới, chẳng hạn \(c\), để đại diện cho nhân chứng đó và tạm xét \(P(c)\).

Điều này không cho phép chọn một hằng đã biết trước như \(An\) rồi khẳng định \(P(An)\). Nhân chứng \(c\) phải là ký hiệu mới, chưa mang thông tin riêng và không được xuất hiện trong kết luận cuối cùng theo cách khiến kết luận phụ thuộc vào danh tính của nó.

Trong hệ chứng minh tự nhiên, quy tắc thường được trình bày chính xác hơn dưới dạng **loại bỏ lượng từ tồn tại** (Existential Elimination, EE):

1. Có tiền đề \(\exists x\,P(x)\).
2. Mở một chứng minh con, giả sử \(P(c)\) với \(c\) là hằng mới.
3. Từ giả sử này và các tiền đề còn lại, suy ra kết luận \(Q\).
4. Kết luận \(Q\) không được chứa \(c\) tự do. Ngoài giả định tạm thời \(P(c)\) trong chứng minh con, \(c\) cũng không được xuất hiện tự do trong bất kỳ giả định nào còn hiệu lực bên ngoài chứng minh con.
5. Đóng chứng minh con và kết luận \(Q\) từ tiền đề tồn tại cùng các giả định bên ngoài còn hiệu lực.

Có thể hình dung nhân chứng như một đối tượng tạm đặt tên để phân tích. Sau khi chứng minh xong, ta phải bỏ tên tạm đó khỏi kết luận. Quy tắc này giúp tránh việc biến một thông tin “có ai đó” thành thông tin sai rằng “một người cụ thể đã biết” có thuộc tính ấy.

### Ví dụ dùng nhân chứng

Giả sử biết:

\[
\exists x\,(Employee(x)\land HasAccount(x))
\]

và:

\[
\forall x\,(HasAccount(x)\rightarrow CanUsePortal(x)).
\]

Ta muốn kết luận \(\exists x\,CanUsePortal(x)\). Chứng minh:

1. Từ tiền đề tồn tại, lấy một hằng mới \(c\) trong chứng minh con và giả sử \(Employee(c)\land HasAccount(c)\).
2. Tách hội để có \(HasAccount(c)\).
3. Phổ dụng thể hóa tiền đề thứ hai để có \(HasAccount(c)\rightarrow CanUsePortal(c)\).
4. Dùng modus ponens suy ra \(CanUsePortal(c)\).
5. Dùng tồn tại hóa suy ra \(\exists x\,CanUsePortal(x)\).
6. Kết luận cuối không chứa \(c\), nên có thể đóng chứng minh con và giữ kết luận tồn tại.

Điều ta chứng minh là có ít nhất một người dùng được cổng. Ta không xác định người đó là ai và cũng không kết luận mọi nhân viên đều dùng được cổng.

## 7. Kết hợp lượng từ với kéo theo

Nhiều phát biểu trong khoa học máy tính có dạng quy tắc: nếu một đối tượng thỏa mãn điều kiện đầu vào thì nó cũng thỏa mãn một thuộc tính khác. Dạng phổ biến là:

\[
\forall x\,(P(x)\rightarrow Q(x)).
\]

Nó nói rằng với mọi đối tượng trong miền, nếu \(P\) đúng thì \(Q\) cũng đúng. Từ quy tắc này và một trường hợp cụ thể \(P(c)\), ta suy ra \(Q(c)\) bằng UI và modus ponens.

### Suy diễn từ một đối tượng cụ thể

Cho các tiền đề:

\[
\forall x\,(ValidInput(x)\rightarrow Accepted(x)),
\]

\[
ValidInput(request_17).
\]

Suy ra:

\[
Accepted(request_17).
\]

Đây là mẫu suy luận thường gặp khi chứng minh một đầu vào cụ thể thỏa điều kiện mà hệ thống bảo đảm.

### Suy diễn từ một trường hợp tồn tại

Nếu biết có ít nhất một đối tượng thỏa mãn \(P\), và mọi đối tượng thỏa mãn \(P\) đều thỏa mãn \(Q\), ta có thể suy ra có ít nhất một đối tượng thỏa mãn \(Q\):

\[
\forall x(P(x)\rightarrow Q(x)),\quad \exists x\,P(x)
\]

\[
\therefore \exists x\,Q(x).
\]

Ta dùng nhân chứng mới từ tiền đề tồn tại, áp dụng quy tắc phổ dụng cho nhân chứng đó, suy ra \(Q\) và đưa lượng từ tồn tại trở lại. Mẫu này hữu ích trong chứng minh tính tồn tại của một kết quả sau khi đã biết một đối tượng đầu vào phù hợp.

### Suy ra mệnh đề phổ dụng từ hai quy tắc

Cho:

\[
\forall x(P(x)\rightarrow Q(x)),\qquad
\forall x(Q(x)\rightarrow R(x)).
\]

Ta có thể chứng minh:

\[
\forall x(P(x)\rightarrow R(x)).
\]

Lấy \(c\) tùy ý trong miền. Từ hai tiền đề bằng UI, có \(P(c)\rightarrow Q(c)\) và \(Q(c)\rightarrow R(c)\). Giả sử \(P(c)\), áp dụng modus ponens hai lần để suy ra \(R(c)\). Đóng giả sử điều kiện để được \(P(c)\rightarrow R(c)\). Vì \(c\) tùy ý và không phụ thuộc vào giả định riêng, dùng UG để kết luận công thức phổ dụng.

## 8. Phủ định lượng từ

Phủ định của một phát biểu có lượng từ cần đổi lượng từ và phủ định vị từ bên trong:

\[
\neg\forall x\,P(x)\equiv\exists x\,\neg P(x),
\]

\[
\neg\exists x\,P(x)\equiv\forall x\,\neg P(x).
\]

Hai tương đương này là dạng mở rộng của luật De Morgan cho lượng từ.

- “Không phải mọi phần tử đều có tính chất \(P\)” có nghĩa là có ít nhất một phần tử không có tính chất \(P\).
- “Không tồn tại phần tử nào có tính chất \(P\)” có nghĩa là mọi phần tử đều không có tính chất \(P\).

Ví dụ, phủ định của “mọi yêu cầu đều hợp lệ” là “có ít nhất một yêu cầu không hợp lệ”, không phải “mọi yêu cầu đều không hợp lệ”.

Nếu miền là tập số nguyên, phát biểu “mọi số nguyên đều lớn hơn 0” có phủ định:

\[
\exists n\in\mathbb{Z},\quad n\leq 0.
\]

Phát biểu “có một số nguyên âm” có phủ định:

\[
\forall n\in\mathbb{Z},\quad n\geq 0.
\]

Để phủ định một công thức có nhiều lượng từ, đi từ ngoài vào trong, đổi từng lượng từ và phủ định phần thân:

\[
\neg\forall x\exists y\,R(x,y)
\equiv \exists x\forall y\,\neg R(x,y).
\]

Cần giữ nguyên thứ tự lượng từ sau khi đổi. Nói “với mọi \(x\), tồn tại \(y\)” khác với “tồn tại một \(y\) dùng được cho mọi \(x\)”.

## 9. Phạm vi lượng từ và thứ tự lượng từ

Thứ tự của các lượng từ có thể làm thay đổi ý nghĩa phát biểu.

\[
\forall x\exists y\,R(x,y)
\]

nghĩa là với mỗi \(x\), có thể tìm một \(y\) phù hợp; giá trị \(y\) có thể khác nhau tùy \(x\).

Trong khi đó:

\[
\exists y\forall x\,R(x,y)
\]

nghĩa là có một đối tượng \(y\) cố định sao cho quan hệ đúng với mọi \(x\).

Ví dụ, trên miền các số nguyên, phát biểu \(\forall x\exists y(y>x)\) đúng: với mỗi số nguyên \(x\), chọn \(y=x+1\). Nhưng \(\exists y\forall x(y>x)\) sai: không có một số nguyên cố định nào lớn hơn mọi số nguyên.

Khi áp dụng UI hoặc UG trong công thức có nhiều lượng từ, phải theo dõi phạm vi của từng biến. Chỉ thay biến đang được lượng từ ngoài cùng ràng buộc theo đúng phạm vi; không vô tình thay biến cùng tên nằm trong một lượng từ lồng nhau.

## 10. Những suy luận sai thường gặp

| Suy luận | Đánh giá | Lý do |
|---|---|---|
| \(\forall x\,P(x)\Rightarrow P(c)\) với \(c\) thuộc miền | Hợp lệ | Đây là phổ dụng thể hóa. |
| \(P(c)\Rightarrow\forall x\,P(x)\) với \(c\) là đối tượng cụ thể | Không hợp lệ nói chung | Một trường hợp không chứng minh được mọi trường hợp. Chỉ dùng UG khi \(c\) tùy ý và đáp ứng điều kiện giả định. |
| \(P(c)\Rightarrow\exists x\,P(x)\) với \(c\) thuộc miền | Hợp lệ | Một nhân chứng cụ thể đủ chứng minh tồn tại. |
| \(\exists x\,P(x)\Rightarrow P(c)\) với \(c\) đã biết trước | Không hợp lệ nói chung | Nhân chứng có thể là đối tượng khác \(c\). Chỉ được dùng ký hiệu mới trong chứng minh con theo quy tắc tồn tại thể hóa. |
| \(\exists x(P(x)\land Q(x))\Rightarrow\exists x\,P(x)\land\exists x\,Q(x)\) | Hợp lệ | Cùng một nhân chứng thỏa cả hai thuộc tính nên mỗi mệnh đề tồn tại đều đúng. |
| \(\exists x\,P(x)\land\exists x\,Q(x)\Rightarrow\exists x(P(x)\land Q(x))\) | Không hợp lệ nói chung | Hai mệnh đề tồn tại có thể có hai nhân chứng khác nhau. |
| \(\neg\forall x\,P(x)\equiv\forall x\neg P(x)\) | Không tương đương | Phủ định phổ dụng phải đổi thành tồn tại: \(\exists x\neg P(x)\). |

### Phản ví dụ cho lỗi đổi hai lượng từ

Xét miền \(D=\{1,2\}\) và vị từ \(P(x)\) đúng khi \(x=1\), còn \(Q(x)\) đúng khi \(x=2\). Khi đó:

\[
\exists x\,P(x)\land\exists x\,Q(x)
\]

là đúng: \(1\) là nhân chứng cho \(P\) và \(2\) là nhân chứng cho \(Q\). Nhưng:

\[
\exists x(P(x)\land Q(x))
\]

là sai vì không có phần tử nào vừa bằng 1 vừa bằng 2. Phản ví dụ này cho thấy phải theo dõi xem các mệnh đề tồn tại có cùng nhân chứng hay không.

## 11. Quy trình kiểm tra một phép suy diễn

Khi đánh giá một lập luận có lượng từ, hãy thực hiện lần lượt:

1. **Xác định miền.** Ghi rõ đối tượng nào đang được xét, miền có rỗng hay không theo quy ước và các hằng đang chỉ đối tượng nào.
2. **Xác định vị từ và phạm vi biến.** Đánh dấu biến tự do, biến bị ràng buộc và lượng từ chi phối từng biến.
3. **Xác định quy tắc cần dùng.** Phân biệt UI, UG, EG và EI/EE; chọn đúng hướng suy diễn.
4. **Kiểm tra điều kiện riêng.** Với UI/EG, đối tượng thay thế phải thuộc miền. Với UG, đối tượng phải tùy ý. Với EI/EE, nhân chứng phải mới và không được rò rỉ vào kết luận cuối.
5. **Kết hợp quy tắc mệnh đề.** Dùng modus ponens, tách hội, thêm tuyển hoặc các quy tắc khác sau khi đã thể hóa lượng từ phù hợp.
6. **Thử tìm phản ví dụ.** Nếu nghi ngờ một bước suy luận, xây dựng miền nhỏ và gán thuộc tính sao cho tiền đề đúng nhưng kết luận sai. Một phản ví dụ như vậy đủ bác bỏ tính hợp lệ của dạng suy luận.

### Ví dụ tổng hợp

Cho miền là tất cả tài khoản trong hệ thống và các tiền đề:

\[
\forall x(Verified(x)\rightarrow Active(x)),
\]

\[
\exists x\,Verified(x).
\]

Ta cần chứng minh \(\exists x\,Active(x)\).

- Từ tiền đề tồn tại, mở chứng minh con với nhân chứng mới \(c\) và giả sử \(Verified(c)\).
- Từ tiền đề phổ dụng, dùng UI để có \(Verified(c)\rightarrow Active(c)\).
- Dùng modus ponens suy ra \(Active(c)\).
- Dùng EG suy ra \(\exists x\,Active(x)\).
- Nhân chứng \(c\) không xuất hiện trong kết luận cuối, nên đóng chứng minh con.

Lập luận này hợp lệ vì quy tắc phổ dụng áp dụng cho nhân chứng, còn quy tắc tồn tại bảo đảm có ít nhất một tài khoản thỏa mãn thuộc tính \(Active\).

## 12. Kết nối với chứng minh và khoa học máy tính

Quy tắc suy diễn với lượng từ xuất hiện trong nhiều nhiệm vụ của khoa học máy tính:

- **Đặc tả yêu cầu:** \(\forall x(Request(x)\rightarrow Authenticated(x))\) mô tả một điều kiện áp dụng cho mọi yêu cầu thuộc miền.
- **Kiểm tra dữ liệu:** \(\exists x\,Invalid(x)\) biểu diễn rằng có ít nhất một phần tử dữ liệu không hợp lệ.
- **Chứng minh tính đúng đắn:** từ một quy tắc phổ dụng và dữ kiện về đầu vào cụ thể, ta suy ra thuộc tính của đầu ra hoặc trạng thái cụ thể.
- **Chứng minh tồn tại:** dùng nhân chứng để chỉ ra có ít nhất một nghiệm, trạng thái hoặc phần tử đáp ứng điều kiện.
- **Phản biện đặc tả:** phủ định một khẳng định phổ dụng bằng cách tìm một phản ví dụ tồn tại.

Trong chứng minh thuật toán, mệnh đề “với mọi đầu vào hợp lệ, thuật toán trả về kết quả đúng” có dạng phổ dụng. Để bác bỏ nó, chỉ cần một đầu vào hợp lệ làm thuật toán sai. Ngược lại, một vài lần chạy thành công không đủ để chứng minh mệnh đề phổ dụng; cần lập luận tổng quát cho một đầu vào tùy ý.

## 13. Tự kiểm tra

**Câu 1.** Từ \(\forall x(P(x)\rightarrow Q(x))\) và \(P(a)\), có thể suy ra điều gì?

**Gợi ý:** Dùng UI để có \(P(a)\rightarrow Q(a)\), sau đó modus ponens suy ra \(Q(a)\).

**Câu 2.** Từ \(P(a)\) có thể suy ra \(\exists x\,P(x)\) không? Điều kiện là gì?

**Gợi ý:** Có, nếu \(a\) chỉ một phần tử thuộc miền và \(P(a)\) đã được chứng minh. Đây là tồn tại hóa.

**Câu 3.** Từ \(\exists x\,P(x)\) có thể kết luận \(P(a)\) với một hằng \(a\) đã biết trước không?

**Gợi ý:** Không. Nhân chứng có thể là một đối tượng khác. Trong chứng minh con, cần dùng một hằng mới để đại diện cho nhân chứng chưa biết.

**Câu 4.** Vì sao từ \(P(a)\) không thể luôn suy ra \(\forall x\,P(x)\)?

**Gợi ý:** \(a\) có thể là đối tượng được chọn vì một thuộc tính riêng. Chỉ được phổ dụng hóa khi đã chứng minh cho đối tượng tùy ý và không dựa vào giả định riêng về đối tượng đó.

**Câu 5.** Phủ định của \(\forall x\exists yR(x,y)\) là gì?

**Gợi ý:** Đổi từng lượng từ và phủ định vị từ: \(\exists x\forall y\neg R(x,y)\).

**Câu 6.** Từ \(\exists x\,P(x)\) và \(\forall x(P(x)\rightarrow Q(x))\), có thể suy ra \(\exists x\,Q(x)\) không?

**Gợi ý:** Có. Dùng nhân chứng mới cho mệnh đề tồn tại, UI cho quy tắc phổ dụng, modus ponens để có \(Q\) của nhân chứng, rồi EG để đưa lượng từ tồn tại trở lại.

## 14. Kết luận

Các quy tắc suy diễn với lượng từ cho phép chuyển đổi giữa phát biểu về mọi đối tượng và phát biểu về một đối tượng cụ thể, cũng như giữa một trường hợp đã biết và khẳng định có ít nhất một trường hợp. Phổ dụng thể hóa và tồn tại hóa thường dễ áp dụng; phổ dụng hóa và tồn tại thể hóa đòi hỏi kiểm soát chặt chẽ tính tùy ý của đối tượng và tính mới của nhân chứng.

Khi lập luận, hãy luôn ghi rõ miền, theo dõi phạm vi biến, giữ đúng nhân chứng và kiểm tra giả định chưa được loại bỏ. Những điều kiện này bảo đảm một phép suy diễn thực sự bảo toàn tính đúng của tiền đề và kết luận, qua đó hỗ trợ việc đặc tả, phân tích và chứng minh thuật toán.
