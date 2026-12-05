# Lượng từ với mọi và lượng từ tồn tại

Trong toán học và khoa học máy tính, ta thường cần diễn đạt những phát biểu nói về nhiều đối tượng: “mọi phần tử trong danh sách đều hợp lệ”, “có ít nhất một người dùng là quản trị viên”, hoặc “mỗi nút trong mạng đều có một đường đi đến nút đích”. Logic mệnh đề chỉ xem mỗi phát biểu như một khối đúng hoặc sai. **Logic vị từ** đi sâu hơn bằng cách mô tả thuộc tính của từng đối tượng và dùng lượng từ để nói thuộc tính đó đúng với bao nhiêu đối tượng.

Hai lượng từ cơ bản là **lượng từ với mọi** và **lượng từ tồn tại**. Chúng giúp biến câu tự nhiên thành biểu thức logic chính xác, làm rõ phạm vi biến, điều kiện của đối tượng và cách chứng minh một phát biểu. Đây là nền tảng để mô hình hóa dữ liệu, đặc tả thuật toán và lập luận về tính đúng đắn trong khoa học máy tính.

## 1. Từ mệnh đề đến vị từ

### 1.1. Mệnh đề và vị từ

Mệnh đề là phát biểu có giá trị chân lý xác định: đúng hoặc sai. Ví dụ, “7 là số nguyên tố” là một mệnh đề đúng.

Vị từ là biểu thức mô tả một thuộc tính hoặc quan hệ, có chứa biến. Bản thân vị từ có thể chưa phải là mệnh đề cho đến khi ta gán giá trị cho biến hoặc lượng hóa biến đó.

Ví dụ, xét vị từ:

\[
P(x): x \text{ là số chẵn}.
\]

- \(P(4)\) là mệnh đề đúng.
- \(P(7)\) là mệnh đề sai.
- \(P(x)\) chưa có giá trị đúng sai cố định nếu chưa biết \(x\) hoặc chưa lượng hóa \(x\).

Vị từ có thể có nhiều biến. Chẳng hạn:

\[
R(x,y): x \text{ nhỏ hơn } y.
\]

Khi thay \(x=2\), \(y=5\), ta được mệnh đề đúng. Khi thay \(x=8\), \(y=3\), ta được mệnh đề sai.

### 1.2. Miền xác định

**Miền xác định** (domain of discourse) là tập các đối tượng mà biến được phép nhận. Miền này ảnh hưởng trực tiếp đến giá trị chân lý của biểu thức có lượng từ.

Với vị từ \(P(x): x>0\):

- Nếu miền là các số nguyên dương, \(P(x)\) đúng với mọi phần tử.
- Nếu miền là các số nguyên, \(P(x)\) sai với \(x=0\) và các số nguyên âm.
- Nếu miền là các số thực, có cả số dương, số âm và số 0.

Vì vậy, phát biểu “mọi \(x\) đều dương” không đầy đủ nếu chưa biết \(x\) thuộc miền nào. Khi mô hình hóa, hãy nêu miền ngay trong văn bản hoặc biểu thức.

Ta thường viết miền giới hạn ngay sau lượng từ:

\[
\forall x\in D,\; P(x)
\]

để nói \(P(x)\) đúng với mọi phần tử \(x\) thuộc tập \(D\).

## 2. Lượng từ với mọi

### 2.1. Ký hiệu và ý nghĩa

Lượng từ với mọi được ký hiệu là \(\forall\), đọc là “với mọi”, “đối với tất cả” hoặc “mọi phần tử đều”.

\[
\forall x\in D,\; P(x)
\]

phát biểu rằng với mỗi phần tử \(x\) trong miền \(D\), vị từ \(P(x)\) đều đúng.

Ví dụ:

\[
\forall n\in\mathbb{Z},\; n^2\geq 0.
\]

Phát biểu này đúng vì bình phương của mọi số nguyên đều không âm.

Nếu miền là các số nguyên dương, phát biểu:

\[
\forall n\in\{1,2,3,\ldots\},\; n\geq 1
\]

cũng đúng theo định nghĩa của miền số nguyên dương.

### 2.2. Cách kiểm tra phát biểu với mọi

Để chứng minh \(\forall x\in D,\;P(x)\), ta cần chứng minh \(P(x)\) đúng cho một phần tử bất kỳ của \(D\). Phần tử đó phải được chọn tùy ý, không dựa vào một tính chất đặc biệt khiến kết luận chỉ đúng cho riêng nó.

Quy trình thường dùng:

1. Lấy một phần tử tùy ý \(a\in D\).
2. Dựa trên giả thiết \(a\in D\) và các định nghĩa, lập luận để suy ra \(P(a)\).
3. Vì \(a\) được chọn tùy ý, kết luận \(P(x)\) đúng với mọi \(x\in D\).

Ví dụ, chứng minh tổng của hai số chẵn là số chẵn:

\[
\forall a,b\in\mathbb{Z},\;
(\operatorname{Even}(a)\land\operatorname{Even}(b))
\rightarrow \operatorname{Even}(a+b).
\]

Lấy \(a,b\) là hai số nguyên chẵn tùy ý. Khi đó tồn tại \(m,n\in\mathbb{Z}\) sao cho \(a=2m\) và \(b=2n\). Suy ra:

\[
a+b=2m+2n=2(m+n).
\]

Vì \(m+n\) là số nguyên, \(a+b\) là số chẵn. Lập luận đúng với mọi cặp \(a,b\) thỏa giả thiết, nên phát biểu được chứng minh.

### 2.3. Phản ví dụ để bác bỏ phát biểu với mọi

Một phát biểu dạng \(\forall x\in D,\;P(x)\) chỉ cần **một phản ví dụ** là đủ để chứng minh phát biểu sai. Phản ví dụ là một phần tử \(a\in D\) sao cho \(P(a)\) sai.

Ví dụ, phát biểu:

\[
\forall n\in\mathbb{Z},\; n^2>n
\]

là sai. Chọn \(n=0\), ta có \(0^2>0\) là sai. Do đó \(n=0\) là phản ví dụ.

Không cần kiểm tra tất cả số nguyên để bác bỏ phát biểu này. Một phản ví dụ hợp lệ đã đủ.

### 2.4. Phát biểu với mọi có điều kiện

Một câu như “mọi số nguyên chẵn đều chia hết cho 2” có thể được viết:

\[
\forall n\in\mathbb{Z},\;
\operatorname{Even}(n)\rightarrow 2\mid n.
\]

Điều kiện nằm trong mệnh đề kéo theo. Nó không nói rằng mọi số nguyên đều chẵn; nó nói rằng bất cứ số nguyên nào nếu chẵn thì sẽ chia hết cho 2.

Với tập con \(A\subseteq D\), ta cũng có thể viết:

\[
\forall x\in A,\;P(x).
\]

Hai cách viết tương ứng:

\[
\forall x\in D,\;(x\in A\rightarrow P(x))
\]

và

\[
\forall x\in A,\;P(x).
\]

Chúng diễn đạt cùng một ý khi miền và điều kiện thành viên được hiểu nhất quán.

## 3. Lượng từ tồn tại

### 3.1. Ký hiệu và ý nghĩa

Lượng từ tồn tại được ký hiệu là \(\exists\), đọc là “tồn tại”, “có ít nhất một” hoặc “có một phần tử”.

\[
\exists x\in D,\;P(x)
\]

phát biểu rằng có ít nhất một phần tử \(x\) trong miền \(D\) làm cho \(P(x)\) đúng.

Ví dụ:

\[
\exists n\in\mathbb{Z},\; n^2=9.
\]

Phát biểu đúng vì có các số nguyên \(n=3\) và \(n=-3\) thỏa mãn. Chỉ cần một nhân chứng là đủ để chứng minh sự tồn tại.

Ngược lại:

\[
\exists n\in\mathbb{Z},\; n^2=-1
\]

là sai vì không có số nguyên nào có bình phương bằng \(-1\).

### 3.2. Cách chứng minh phát biểu tồn tại

Để chứng minh \(\exists x\in D,\;P(x)\), hãy đưa ra một **nhân chứng** (witness) \(a\) thuộc \(D\), rồi xác nhận \(P(a)\) đúng.

Quy trình:

1. Chọn hoặc xây dựng một giá trị \(a\).
2. Kiểm tra \(a\in D\).
3. Thay \(a\) vào vị từ và chứng minh \(P(a)\).
4. Kết luận tồn tại ít nhất một phần tử thỏa mãn.

Ví dụ, chứng minh tồn tại số nguyên chẵn lớn hơn 10:

\[
\exists n\in\mathbb{Z},\;
(\operatorname{Even}(n)\land n>10).
\]

Chọn \(n=12\). Ta có \(12\in\mathbb{Z}\), 12 là số chẵn và \(12>10\). Vậy 12 là nhân chứng và phát biểu đúng.

### 3.3. Bác bỏ phát biểu tồn tại

Để chứng minh \(\exists x\in D,\;P(x)\) sai, cần chứng minh rằng không có phần tử nào trong \(D\) thỏa mãn \(P\). Có thể diễn đạt thành:

\[
\forall x\in D,\;\neg P(x).
\]

Ví dụ, để chứng minh không tồn tại số nguyên có bình phương âm, ta dùng tính chất \(n^2\geq0\) với mọi số nguyên \(n\):

\[
\neg\exists n\in\mathbb{Z},\;n^2<0
\]

vì:

\[
\forall n\in\mathbb{Z},\;n^2\geq0.
\]

Không thể bác bỏ một phát biểu tồn tại chỉ bằng cách thử vài giá trị rồi không tìm thấy nhân chứng. Cần lập luận bao quát toàn bộ miền.

### 3.4. Tồn tại ít nhất một và tồn tại duy nhất

Lượng từ \(\exists\) có nghĩa là **ít nhất một**, không hàm ý chỉ có một. Nếu muốn nói tồn tại duy nhất một phần tử thỏa mãn, có thể dùng ký hiệu \(\exists!\).

\[
\exists!x\in D,\;P(x)
\]

được hiểu là có một phần tử \(a\in D\) thỏa \(P(a)\), và mọi phần tử \(b\in D\) thỏa \(P(b)\) đều phải bằng \(a\).

Có thể khai triển:

\[
\exists x\in D\left(
P(x)\land
\forall y\in D\;(P(y)\rightarrow y=x)
\right).
\]

Ví dụ, phương trình \(x+2=5\) có đúng một nghiệm trong tập số nguyên: \(x=3\). Trong khi đó, phương trình \(x^2=9\) có hai nghiệm nguyên, nên phát biểu tồn tại nghiệm đúng nhưng phát biểu tồn tại duy nhất nghiệm sai.

## 4. Phạm vi của lượng từ và biến tự do

### 4.1. Biến được lượng hóa và biến tự do

Một biến nằm trong phạm vi tác động của lượng từ tương ứng được gọi là **biến bị ràng buộc** (bound variable). Biến chưa được lượng hóa và chưa được gán giá trị là **biến tự do** (free variable).

Xét biểu thức:

\[
\forall x\in D,\;(x<y).
\]

Biến \(x\) bị ràng buộc bởi \(\forall x\), còn \(y\) là biến tự do. Biểu thức vẫn phụ thuộc vào giá trị của \(y\), nên chưa phải một mệnh đề có giá trị chân lý cố định nếu chưa xác định \(y\).

Khi viết:

\[
\forall x\in D,\;\exists y\in D,\;(x<y),
\]

cả \(x\) và \(y\) đều bị ràng buộc. Nếu miền \(D\) được xác định, biểu thức là một mệnh đề hoàn chỉnh.

### 4.2. Phạm vi tác động

Phạm vi của lượng từ là phần công thức mà lượng từ đó điều khiển. Dấu ngoặc giúp tránh cách hiểu mơ hồ.

Ví dụ:

\[
\forall x\;(P(x)\rightarrow Q(x))
\]

khác với:

\[
(\forall x\;P(x))\rightarrow Q(x).
\]

Ở biểu thức thứ nhất, cả \(P(x)\) và \(Q(x)\) đều nằm trong phạm vi của \(\forall x\). Ở biểu thức thứ hai, \(x\) chỉ bị ràng buộc trong \(P(x)\); nếu \(Q(x)\) vẫn chứa \(x\), biến đó là tự do. Cách viết thứ hai do đó cần xác định thêm giá trị của \(x\) hoặc sửa phạm vi lượng từ.

Khi công thức có nhiều lượng từ, hãy đặt ngoặc và kiểm tra biến nào được lượng từ nào ràng buộc.

### 4.3. Đổi tên biến bị ràng buộc

Tên của biến bị ràng buộc có thể đổi nếu việc đổi tên không làm thay đổi phạm vi hoặc vô tình bắt một biến tự do khác. Chẳng hạn:

\[
\forall x\in D,\;P(x)
\]

và

\[
\forall z\in D,\;P(z)
\]

diễn đạt cùng một ý. Đây là phép đổi tên biến bị ràng buộc (alpha-renaming). Tên biến chỉ là ký hiệu; miền và vị từ mới quyết định nội dung.

## 5. Phủ định lượng từ

Phủ định của một phát biểu có lượng từ được chuyển thành lượng từ đối lập, đồng thời phủ định vị từ bên trong.

### 5.1. Phủ định lượng từ với mọi

Phủ định của “mọi phần tử đều thỏa \(P\)” là “có ít nhất một phần tử không thỏa \(P\)”:

\[
\neg(\forall x\in D,\;P(x))
\equiv
\exists x\in D,\;\neg P(x).
\]

Ví dụ, phủ định của:

\[
\forall x\in A,\;x\geq0
\]

là:

\[
\exists x\in A,\;x<0.
\]

Nói rằng “không phải mọi phần tử đều không âm” có nghĩa là có ít nhất một phần tử âm. Không được viết phủ định thành “mọi phần tử đều âm”, vì điều đó mạnh hơn nhiều.

### 5.2. Phủ định lượng từ tồn tại

Phủ định của “có ít nhất một phần tử thỏa \(P\)” là “mọi phần tử đều không thỏa \(P\)”:

\[
\neg(\exists x\in D,\;P(x))
\equiv
\forall x\in D,\;\neg P(x).
\]

Ví dụ, phủ định của:

\[
\exists n\in\mathbb{Z},\;n^2=2
\]

là:

\[
\forall n\in\mathbb{Z},\;n^2\ne2.
\]

### 5.3. Bảng ghi nhớ

| Phát biểu | Phủ định tương đương |
|---|---|
| \(\forall x\in D,\;P(x)\) | \(\exists x\in D,\;\neg P(x)\) |
| \(\exists x\in D,\;P(x)\) | \(\forall x\in D,\;\neg P(x)\) |
| \(\forall x\in D,\;P(x)\rightarrow Q(x)\) | \(\exists x\in D,\;P(x)\land\neg Q(x)\) |
| \(\exists x\in D,\;P(x)\land Q(x)\) | \(\forall x\in D,\;\neg P(x)\lor\neg Q(x)\) |

Khi phủ định một câu tự nhiên, nên chuyển câu thành biểu thức có lượng từ trước, rồi áp dụng quy tắc. Cách này giảm nguy cơ nhầm “không phải mọi” với “mọi đều không”.

## 6. Kết hợp và thứ tự lượng từ

Khi có nhiều biến, thứ tự lượng từ có thể làm thay đổi hoàn toàn ý nghĩa.

### 6.1. Ví dụ với số tự nhiên

Xét miền \(D=\mathbb{N}\) và quan hệ \(x<y\).

\[
\forall x\in\mathbb{N},\;\exists y\in\mathbb{N},\;x<y
\]

đúng: với mỗi số tự nhiên \(x\), ta có thể chọn \(y=x+1\).

Nhưng:

\[
\exists y\in\mathbb{N},\;\forall x\in\mathbb{N},\;x<y
\]

sai: không có một số tự nhiên \(y\) cố định nào lớn hơn tất cả số tự nhiên \(x\).

Khác biệt nằm ở cách chọn \(y\):

- Trong \(\forall x\,\exists y\), giá trị \(y\) có thể phụ thuộc vào \(x\).
- Trong \(\exists y\,\forall x\), phải tìm một giá trị \(y\) duy nhất dùng chung cho mọi \(x\).

Vì vậy, nói “với mỗi người dùng đều có một tài nguyên họ truy cập được” khác với “có một tài nguyên mà mọi người dùng đều truy cập được”.

### 6.2. Thứ tự cùng loại lượng từ

Với hai biến, hai lượng từ phổ quát có thể đổi thứ tự:

\[
\forall x\in A,\;\forall y\in B,\;R(x,y)
\equiv
\forall y\in B,\;\forall x\in A,\;R(x,y).
\]

Hai lượng từ tồn tại cũng có thể đổi thứ tự:

\[
\exists x\in A,\;\exists y\in B,\;R(x,y)
\equiv
\exists y\in B,\;\exists x\in A,\;R(x,y).
\]

Nhưng không thể tùy ý đổi chỗ \(\forall\) và \(\exists\). Ví dụ ở mục trước cho thấy \(\forall x\exists y\) không tương đương với \(\exists y\forall x\).

### 6.3. Ví dụ về người dùng và quyền

Gọi \(U\) là tập người dùng, \(R\) là tập tài nguyên và \(CanAccess(u,r)\) là vị từ “người dùng \(u\) truy cập được tài nguyên \(r\)”.

Phát biểu:

\[
\forall u\in U,\;\exists r\in R,\;CanAccess(u,r)
\]

nói rằng mỗi người dùng có thể truy cập ít nhất một tài nguyên, và tài nguyên đó có thể khác nhau theo từng người.

Trong khi đó:

\[
\exists r\in R,\;\forall u\in U,\;CanAccess(u,r)
\]

nói rằng có một tài nguyên chung mà mọi người dùng đều truy cập được.

Hai quy tắc nghiệp vụ này rất khác nhau. Khi thiết kế phân quyền, nếu nhầm thứ tự lượng từ, ta có thể đặc tả quyền rộng hơn hoặc hẹp hơn yêu cầu.

## 7. Ứng dụng trong khoa học máy tính

### 7.1. Kiểm tra toàn bộ phần tử trong một tập dữ liệu

Giả sử \(A\) là một danh sách số nguyên. Phát biểu “mọi phần tử đều không âm” là:

\[
\forall x\in A,\;x\geq0.
\]

Trong Python, phép kiểm tra tương ứng có thể viết:

    values = [0, 4, 7, 2]
    all_non_negative = all(x >= 0 for x in values)

Phát biểu “có ít nhất một phần tử âm” là:

\[
\exists x\in A,\;x<0.
\]

Có thể kiểm tra bằng:

    has_negative = any(x < 0 for x in values)

Hai phép kiểm tra có quan hệ phủ định:

\[
\neg(\forall x\in A,\;x\geq0)
\equiv
\exists x\in A,\;x<0.
\]

Trong Python, với một iterable hữu hạn và điều kiện Boolean hai giá trị, phủ định của all tương ứng với any của điều kiện phủ định.

### 7.2. Trường hợp tập rỗng

Theo định nghĩa logic, mệnh đề:

\[
\forall x\in\varnothing,\;P(x)
\]

đúng vì không có phần tử nào trong tập rỗng vi phạm \(P\). Đây được gọi là **đúng rỗng** (vacuous truth).

Ngược lại:

\[
\exists x\in\varnothing,\;P(x)
\]

sai vì không có phần tử nào làm nhân chứng.

Điều này cũng được phản ánh trong Python:

    all([])  # True
    any([])  # False

Nếu nghiệp vụ yêu cầu danh sách phải có ít nhất một phần tử, chỉ kiểm tra all là chưa đủ. Cần kết hợp điều kiện không rỗng:

    is_valid = len(values) > 0 and all(x >= 0 for x in values)

Ví dụ này cho thấy cần chuyển đúng toàn bộ yêu cầu nghiệp vụ thành logic, bao gồm cả điều kiện về số lượng phần tử.

### 7.3. Mô hình hóa đồ thị

Với đồ thị có hướng \(G=(V,E)\), ký hiệu \(Out(v)\) là tập các đỉnh mà \(v\) có cạnh đi tới. Phát biểu:

\[
\forall v\in V,\;\exists u\in V,\;(v,u)\in E
\]

nói rằng mọi đỉnh đều có ít nhất một cạnh đi ra.

Phát biểu:

\[
\exists v\in V,\;\forall u\in V,\;(u\ne v\rightarrow (v,u)\in E)
\]

lại nói rằng có một đỉnh có cạnh đi tới mọi đỉnh khác trong \(V\). Đây là điều kiện mạnh và khác hẳn.

Các lượng từ cũng hữu ích khi đặc tả tính chất đường đi, tính liên thông, nút nguồn, nút đích hoặc quan hệ phụ thuộc. Hãy xác định rõ cạnh có hướng hay vô hướng, đường đi có cho phép độ dài bằng 0 hay không và miền đỉnh đang xét.

### 7.4. Đặc tả và kiểm chứng thuật toán

Một thuật toán sắp xếp danh sách tăng dần có thể được đặc tả bằng:

\[
\forall i,j\in\mathbb{Z},\;(0\leq i<j<n)\rightarrow A[i]\leq A[j].
\]

Biểu thức này nói rằng mọi cặp vị trí hợp lệ theo thứ tự đều có giá trị không giảm. Tuy nhiên, chỉ tính chất thứ tự chưa đủ chứng minh thuật toán sắp xếp đúng: kết quả cũng cần giữ nguyên các phần tử của đầu vào, thường được diễn đạt qua tính chất hoán vị hoặc đa tập phần tử.

Một điều kiện tiền đề và hậu điều kiện có thể chứa lượng từ để nói về mọi phần tử, một phần tử tồn tại hoặc quan hệ giữa các vị trí. Khi chứng minh thuật toán, ta cần kiểm tra cả miền chỉ số và trường hợp biên như danh sách rỗng hoặc có một phần tử.

### 7.5. Truy vấn dữ liệu

Các câu truy vấn thường diễn đạt ý tưởng tương tự lượng từ:

- “Có ít nhất một bản ghi thỏa điều kiện” tương ứng với \(\exists\).
- “Mọi bản ghi đều thỏa điều kiện” tương ứng với \(\forall\).
- “Không có bản ghi nào thỏa điều kiện” tương ứng với \(\neg\exists\), hay \(\forall\neg\).

Khi viết truy vấn, cần chú ý khác biệt giữa việc lọc ra các bản ghi phù hợp, kiểm tra sự tồn tại và kiểm tra tất cả phần tử của một nhóm. Đặc biệt, phép nối dữ liệu có thể làm thay đổi tập phần tử được xét; miền lượng từ phải là tập bản ghi đúng theo yêu cầu.

## 8. Chiến lược chứng minh và bác bỏ

Lượng từ gợi ý trực tiếp cách chọn chiến lược lập luận:

| Dạng phát biểu | Để chứng minh đúng | Để chứng minh sai |
|---|---|---|
| \(\forall x\in D,\;P(x)\) | Lấy \(x\) tùy ý và chứng minh \(P(x)\) | Đưa ra một phản ví dụ \(a\in D\) với \(\neg P(a)\) |
| \(\exists x\in D,\;P(x)\) | Đưa ra nhân chứng \(a\in D\) và chứng minh \(P(a)\) | Chứng minh \(\forall x\in D,\;\neg P(x)\) |

Một số lưu ý:

- Nhân chứng phải thuộc đúng miền xác định.
- Phản ví dụ phải thỏa điều kiện miền và làm vị từ sai.
- Một vài ví dụ kiểm tra được không chứng minh được phát biểu với mọi trên miền vô hạn.
- Không tìm thấy nhân chứng sau khi thử hữu hạn giá trị không chứng minh được rằng nhân chứng không tồn tại.
- Khi vị từ chứa điều kiện kéo theo, cần xét cả trường hợp giả thiết của kéo theo sai.

Với miền hữu hạn nhỏ, có thể liệt kê tất cả phần tử. Với miền vô hạn, cần dùng định nghĩa, tính chất toán học, quy nạp hoặc các kỹ thuật chứng minh phù hợp.

## 9. Những nhầm lẫn thường gặp

- **Không nêu miền xác định:** cùng một vị từ có thể đúng với mọi phần tử của miền này nhưng sai trong miền khác.
- **Coi vị từ chưa lượng hóa là mệnh đề:** \(P(x)\) còn phụ thuộc vào \(x\) nếu biến chưa được gán hoặc ràng buộc.
- **Nhầm \(\forall\) với \(\exists\):** “mọi phần tử” yêu cầu tất cả cùng thỏa; “tồn tại” chỉ cần một nhân chứng.
- **Đổi thứ tự lượng từ tùy ý:** \(\forall x\exists y\) và \(\exists y\forall x\) thường có ý nghĩa khác nhau.
- **Phủ định sai lượng từ:** phủ định của “mọi phần tử đều đúng” là “có phần tử sai”, không phải “mọi phần tử đều sai”.
- **Nhầm tồn tại với tồn tại duy nhất:** \(\exists\) cho phép nhiều nhân chứng; muốn khẳng định đúng một nhân chứng cần diễn đạt thêm tính duy nhất.
- **Bỏ qua tập rỗng:** mệnh đề với mọi trên tập rỗng đúng rỗng, còn mệnh đề tồn tại trên tập rỗng sai.
- **Dùng phép thử hữu hạn để kết luận cho miền vô hạn:** kiểm tra nhiều giá trị không thay thế được chứng minh tổng quát.

## 10. Tự kiểm tra

1. Vị từ \(P(x):x^2\geq0\) có phải là mệnh đề khi chưa xác định \(x\) không? Vì sao?
2. Viết câu “mọi số nguyên chẵn đều chia hết cho 2” bằng lượng từ.
3. Muốn chứng minh tồn tại số nguyên có bình phương bằng 16, cần đưa ra nhân chứng nào?
4. Phủ định của \(\forall x\in A,\;P(x)\) là gì?
5. Phân biệt ý nghĩa của \(\forall x\in\mathbb{N}\exists y\in\mathbb{N},x<y\) và \(\exists y\in\mathbb{N}\forall x\in\mathbb{N},x<y\).
6. Vì sao all([]) trả về True nhưng điều đó chưa chắc đáp ứng yêu cầu “danh sách không rỗng và mọi phần tử hợp lệ”?
7. Để bác bỏ phát biểu mọi phần tử trong một tập đều thỏa \(P\), cần tìm loại phần tử nào?

**Gợi ý trả lời:**

1. Chưa, vì giá trị đúng sai còn phụ thuộc vào \(x\); khi \(x\) được gán hoặc lượng hóa, ta mới có mệnh đề hoàn chỉnh.
2. \(\forall n\in\mathbb{Z},\;\operatorname{Even}(n)\rightarrow 2\mid n\).
3. Chọn \(n=4\) hoặc \(n=-4\), rồi xác nhận bình phương bằng 16.
4. \(\exists x\in A,\;\neg P(x)\).
5. Biểu thức thứ nhất cho phép chọn \(y\) tùy theo từng \(x\); biểu thức thứ hai đòi hỏi một \(y\) cố định lớn hơn mọi số tự nhiên, điều không tồn tại.
6. Vì tập rỗng không có phần tử vi phạm nên mệnh đề với mọi đúng rỗng; cần kiểm tra riêng điều kiện danh sách có phần tử.
7. Một phản ví dụ thuộc tập đó nhưng làm \(P\) sai.

## 11. Kết nối với các chủ đề tiếp theo

Lượng từ với mọi và lượng từ tồn tại mở rộng logic mệnh đề thành công cụ mô tả thuộc tính của từng đối tượng và quan hệ giữa nhiều đối tượng. Việc xác định miền, phạm vi biến, thứ tự lượng từ và quy tắc phủ định giúp chuyển yêu cầu tự nhiên thành đặc tả có thể kiểm tra.

Những kỹ năng này được dùng xuyên suốt khi học tập hợp, quan hệ, hàm, chứng minh và quy nạp. Trong khoa học máy tính, chúng hỗ trợ mô tả bất biến, điều kiện tiền/hậu, tính chất của đồ thị, truy vấn dữ liệu và tính đúng đắn của thuật toán. Hãy tập thói quen nêu miền trước, viết rõ lượng từ và kiểm tra xem mình đang chứng minh mọi trường hợp hay chỉ đưa ra một nhân chứng.
