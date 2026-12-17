# Unification và thay thế biến trong suy luận

Trong một hệ thống AI dựa trên tri thức, ta thường có những phát biểu tổng quát như “nếu một học viên hoàn thành học phần nền tảng thì học viên đó đủ điều kiện đăng ký học phần tiếp theo”. Để áp dụng quy tắc này cho một người cụ thể, máy phải xác định **biến nào tương ứng với thực thể nào**, thay thế biến một cách nhất quán và kiểm tra xem các biểu thức có thể biểu diễn cùng một sự kiện hay không.

**Thay thế biến (substitution)** là thao tác thay các biến bằng những hạng tử thích hợp. **Unification (hợp nhất hạng tử/biểu thức)** là quá trình tìm một phép thế khiến hai biểu thức trở nên giống hệt nhau về cấu trúc và ký hiệu. Hai cơ chế này là nền tảng của suy luận logic bậc nhất, phép phân giải (resolution), suy diễn tiến/lùi và nhiều hệ thống lập trình logic.

Bài học thuộc chương **Tri thức và suy luận** của module **AI_MACHINE_LEARNING**. Theo mục tiêu của module, ta chuyển bài toán thực tế thành bài toán tìm kiếm, suy luận hoặc học máy; chuẩn bị dữ liệu, đặc trưng, đánh giá mô hình và khả năng khái quát hóa khi cần. Trong chủ đề này, **tri thức được phát biểu thành luật và sự kiện, kết quả được suy ra bằng thao tác ký hiệu**; không nhất thiết huấn luyện mô hình học máy. Chất lượng phụ thuộc vào cách biểu diễn tri thức, tính đúng của luật và thuật toán suy luận.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **biến, hằng, ký hiệu hàm, hạng tử và vị từ** trong biểu thức logic bậc nhất.
2. Thực hiện phép thế biến và giải thích khi nào các phép thế cần được hợp thành.
3. Xác định hai hạng tử hoặc nguyên tử có hợp nhất được không; tìm **most general unifier (MGU)** khi có thể.
4. Giải thích tác dụng của **occurs check** và các trường hợp hợp nhất thất bại.
5. Mô tả thuật toán unification cho hạng tử bậc nhất và kiểm tra từng bước bằng ví dụ.
6. Vận dụng phép hợp nhất trong suy luận tiến, suy luận lùi và một bước phân giải.
7. Nhận ra khác biệt giữa unification, so khớp mẫu, kiểm tra bằng nhau và suy luận theo luật.

## 2. Ngôn ngữ biểu diễn: ký hiệu và cấu trúc

Trước khi hợp nhất, cần biết **cái gì được phép thay** và **cái gì phải giữ nguyên**.

### 2.1. Hạng tử (term)

Trong logic bậc nhất với ký hiệu hàm, hạng tử được xây dựng đệ quy:

- **Biến (variable):** ví dụ \(x,y,z\); biểu diễn một đối tượng chưa xác định.
- **Hằng (constant):** ví dụ \(\mathrm{Lan},\mathrm{ML},\mathrm{AI}\); biểu diễn đối tượng có tên cố định trong ngôn ngữ.
- **Hạng tử hàm:** nếu \(f\) là ký hiệu hàm bậc \(n\) và \(t_1,\dots,t_n\) là hạng tử, thì \(f(t_1,\dots,t_n)\) cũng là hạng tử. Ví dụ \(\operatorname{Mentor}(x)\), \(\operatorname{Pair}(x,\mathrm{ML})\).

Một **nguyên tử (atomic formula)** có dạng \(P(t_1,\dots,t_n)\), trong đó \(P\) là **ký hiệu vị từ**, còn các đối số \(t_i\) là hạng tử. Ví dụ:

\[
\operatorname{Hoc}(\mathrm{Lan},\mathrm{ML}),\qquad
\operatorname{HoanThanh}(x,\operatorname{NenTang}(x)).
\]

Hạng tử \(\operatorname{NenTang}(x)\) biểu diễn một đối tượng theo ngôn ngữ ký hiệu; nguyên tử \(\operatorname{HoanThanh}(x,\operatorname{NenTang}(x))\) là một phát biểu có thể đúng hoặc sai. **Ký hiệu vị từ không phải biến**, nên unification chuẩn không được tự đổi vị từ \(\operatorname{Hoc}\) thành \(\operatorname{Day}\).

| Biểu thức | Loại | Có thể thay thế những gì? |
| --- | --- | --- |
| \(x\) | Biến | Có thể thế bằng một hạng tử phù hợp. |
| \(\mathrm{Lan}\) | Hằng | Không thể tự sửa thành hằng khác. |
| \(f(x,\mathrm{ML})\) | Hạng tử hàm | Có thể thế biến \(x\); phải giữ nguyên ký hiệu \(f\) và số đối số. |
| \(P(x,\mathrm{ML})\) | Nguyên tử | Có thể hợp nhất các đối số với nguyên tử có cùng ký hiệu \(P\) và cùng số đối số. |
| \(P(x)\land Q(x)\) | Công thức phức hợp | Phép thế có thể áp dụng cho biến trong cả công thức; thuật toán hợp nhất hạng tử cơ bản không tự chứng minh hai công thức logic tương đương. |

**Lưu ý về cách ghi:** trong bài học, tên biến dùng chữ thường \(x,y,z\), hằng dùng kiểu chữ \(\mathrm{Lan}\), \(\mathrm{ML}\). Đây là quy ước trình bày toán học. Trong một ngôn ngữ lập trình logic như Prolog, biến thường bắt đầu bằng chữ hoa hoặc dấu gạch dưới, còn atom thường bắt đầu bằng chữ thường.

### 2.2. Biểu thức có cấu trúc, không chỉ là chuỗi văn bản

Hai biểu thức:

\[
P(x,f(a))
\quad\text{và}\quad
P(b,f(a))
\]

có cùng vị từ \(P\), cùng số đối số và cùng cấu trúc hạng tử; thay \(x\) bằng \(b\) sẽ làm chúng bằng nhau.

Ngược lại, \(P(a)\) và \(Q(a)\) **không** hợp nhất được nếu \(P,Q\) là hai ký hiệu vị từ khác nhau, dù đối số đều là \(a\). Tương tự \(f(a)\) và \(g(a)\) không hợp nhất trong unification cú pháp chuẩn nếu \(f\ne g\).

Không có suy luận ngầm rằng tên “Lan”, “lan” và “học viên số 1” chỉ cùng người. Nếu hệ thống có tri thức về đồng nhất, thứ bậc khái niệm hoặc tính giao hoán của phép toán, cần biểu diễn và xử lý bằng cơ chế logic phù hợp; unification cú pháp đơn thuần không tự biết những điều đó.

## 3. Phép thế biến (substitution)

Một **phép thế** \(\sigma\) là ánh xạ hữu hạn từ **biến** sang **hạng tử**, thường ghi:

\[
\sigma=\{x\mapsto \mathrm{Lan},\quad y\mapsto \operatorname{Mentor}(\mathrm{Minh})\}.
\]

Ký hiệu \(t\sigma\) là kết quả áp dụng phép thế \(\sigma\) lên hạng tử hoặc biểu thức \(t\). Khi thay một biến, tất cả lần xuất hiện của biến đó trong phạm vi được phép phải được thay **nhất quán**.

Ví dụ với:

\[
P(x,f(y),x)
\]

và \(\sigma=\{x\mapsto \mathrm{Lan},y\mapsto \mathrm{ML}\}\), ta được:

\[
P(x,f(y),x)\sigma
=P(\mathrm{Lan},f(\mathrm{ML}),\mathrm{Lan}).
\]

Hai vị trí của \(x\) **không được thay bằng hai hằng khác nhau**. Nếu một biểu thức có \(P(x,x)\) thì hai đối số sau khi thế vẫn phải bằng nhau.

### 3.1. Quy tắc thế theo cấu trúc

Đối với hạng tử:

\[
x\sigma=
\begin{cases}
\sigma(x), & \text{nếu }x\text{ thuộc miền xác định của }\sigma,\\
x, & \text{nếu không},
\end{cases}
\]

\[
c\sigma=c,\qquad
f(t_1,\ldots,t_n)\sigma
=f(t_1\sigma,\ldots,t_n\sigma).
\]

Với nguyên tử \(P(t_1,\ldots,t_n)\), ta thế ở **các hạng tử đối số**, vẫn giữ nguyên vị từ \(P\). Với công thức chứa lượng từ \(\forall,\exists\), cần đặc biệt chú ý **biến tự do/biến bị ràng buộc** và tránh bắt biến (variable capture): chỉ thay trong phạm vi hợp lệ và đổi tên biến bị lượng từ ràng buộc nếu cần. Phần thuật toán bên dưới giả định đang hợp nhất **hạng tử/nguyên tử với biến tự do**, hoặc các mệnh đề đã được chuẩn hóa tên biến thích hợp.

### 3.2. Phép thế rỗng và phép thế đã chuẩn hóa

Phép thế rỗng \(\{\}\) không thay đổi biểu thức nào:

\[
P(x,a)\{\}=P(x,a).
\]

Một phép thế có thể chứa chuỗi phụ thuộc, ví dụ \(\{x\mapsto y,\ y\mapsto a\}\). Với **quy ước thế đồng thời của logic bậc nhất**, một lượt áp dụng cho \(P(x,y)\) cho \(P(y,a)\), vì vế phải \(y\) trong phép thế \(x\mapsto y\) không tự động bị thế tiếp **trong cùng lượt**. Áp dụng thêm một lượt nữa mới được \(P(a,a)\).

Trong thuật toán hợp nhất, ta thường **chuẩn hóa phép thế bằng hợp thành các ràng buộc mới**, sao cho kết quả cuối không còn chuỗi phụ thuộc ở vế phải. Ở ví dụ này, một dạng chuẩn tương đương sau khi hợp thành là:

\[
\{x\mapsto a,\ y\mapsto a\}.
\]

Phân biệt **phép thế đồng thời**, **áp dụng lặp** và **phép thế hợp thành** giúp tránh lỗi khi cài đặt.

## 4. Unification: tìm phép thế làm hai biểu thức trùng nhau

Hai hạng tử \(s,t\) được gọi là **hợp nhất được** nếu tồn tại một phép thế \(\sigma\) sao cho:

\[
\boxed{s\sigma=t\sigma}.
\]

Phép thế \(\sigma\) như vậy là **unifier** của cặp biểu thức. Đối với hai nguyên tử, ngoài điều kiện các đối số phải hợp nhất được cùng lúc, tên vị từ và số đối số cũng phải khớp.

### 4.1. Ví dụ từng mức

| Biểu thức trái | Biểu thức phải | Kết quả |
| --- | --- | --- |
| \(P(x)\) | \(P(a)\) | Hợp nhất: \(\{x\mapsto a\}\). |
| \(P(x,a)\) | \(P(b,y)\) | Hợp nhất: \(\{x\mapsto b,y\mapsto a\}\). |
| \(P(x,x)\) | \(P(a,a)\) | Hợp nhất: \(\{x\mapsto a\}\). |
| \(P(x,x)\) | \(P(a,b)\), \(a\ne b\) | **Thất bại**: một biến không thể đồng thời là hai hằng khác nhau. |
| \(P(x)\) | \(Q(x)\), \(P\ne Q\) | **Thất bại**: khác ký hiệu vị từ. |
| \(f(x,a)\) | \(f(b,y)\) | Hợp nhất: \(\{x\mapsto b,y\mapsto a\}\). |
| \(f(x)\) | \(f(a,b)\) | **Thất bại**: khác số đối số (arity). |
| \(x\) | \(f(x)\) | **Thất bại** trong hạng tử hữu hạn bậc nhất: lỗi occurs check. |

Hằng \(a,b\) trong bảng được hiểu là **hai ký hiệu khác nhau**; không có quy tắc bổ sung nói chúng bằng nhau.

### 4.2. Ví dụ hợp nhất nhiều ràng buộc

Xét:

\[
s=P(x,f(y),y),\qquad
t=P(f(z),f(a),a).
\]

Vì hai bên có cùng vị từ \(P\) và ba đối số, ta xét từng cặp:

1. \(x\overset{?}{=}f(z)\): chọn ràng buộc \(x\mapsto f(z)\).
2. \(f(y)\overset{?}{=}f(a)\): cùng ký hiệu \(f\), suy ra \(y\overset{?}{=}a\).
3. \(y\overset{?}{=}a\): chọn \(y\mapsto a\).

Phép thế:

\[
\sigma=\{x\mapsto f(z),\ y\mapsto a\}
\]

làm cả hai bên trở thành:

\[
s\sigma=P(f(z),f(a),a)=t\sigma.
\]

Biến \(z\) vẫn tự do. Không cần gán cho \(z\) một hằng cụ thể để hợp nhất hai biểu thức; gán thêm sẽ là một trường hợp riêng hơn.

### 4.3. Most General Unifier (MGU)

Một **most general unifier**, viết tắt **MGU** (phép hợp nhất tổng quát nhất), là unifier không đưa vào nhiều ràng buộc hơn mức cần thiết. Mọi unifier khác của cùng cặp biểu thức đều có thể thu được bằng cách **chuyên biệt hóa** MGU thêm qua một phép thế khác.

Ví dụ \(P(x)\) và \(P(y)\) có MGU \(\{x\mapsto y\}\) (hoặc dạng tương đương \(\{y\mapsto x\}\)). Phép thế \(\{x\mapsto a,y\mapsto a\}\) cũng hợp nhất được, nhưng **không tổng quát bằng**, vì đã tự chọn một hằng \(a\) không bắt buộc.

Về hình thức, nếu \(\sigma\) là MGU và \(\theta\) là unifier bất kỳ thì tồn tại phép thế \(\delta\) sao cho \(\theta\) tương đương với \(\delta\circ\sigma\) trên các biến đang xét. Các MGU có thể khác nhau ở việc **đổi tên biến** hoặc hướng gán của biến–biến nhưng tương đương về mức tổng quát.

**Ý nghĩa thực tế:** giữ MGU cho phép bộ suy luận bảo toàn nhiều khả năng suy diễn hơn. Gán sớm một hằng cụ thể khi chưa có căn cứ có thể làm mất những lời giải đúng khác.

## 5. Hợp thành phép thế và thứ tự áp dụng

Trong quá trình hợp nhất, ta thường tìm ra nhiều ràng buộc liên tiếp. Phải gộp chúng theo **đúng thứ tự**.

Trong bài này, quy ước:

\[
\boxed{t(\delta\circ\sigma)=(t\sigma)\delta}
\]

nghĩa là **áp dụng \(\sigma\) trước rồi \(\delta\) sau**.

Ví dụ:

\[
\sigma=\{x\mapsto y\},\qquad
\delta=\{y\mapsto \mathrm{Lan}\}.
\]

Khi đó:

\[
x\sigma=y,\qquad (x\sigma)\delta=\mathrm{Lan},
\]

và một dạng tường minh của phép hợp thành là:

\[
\delta\circ\sigma
=\{x\mapsto \mathrm{Lan},\ y\mapsto \mathrm{Lan}\}.
\]

Vì vậy, khi thuật toán vừa gán \(x\mapsto y\) rồi phát hiện \(y\mapsto \mathrm{Lan}\), kết quả cuối phải cho **cả \(x\) và \(y\) cùng giá trị Lan**. Nếu chỉ lưu hai ánh xạ mà không áp dụng chúng đúng thứ tự, một hệ thống có thể xuất ra kết quả chưa được giải hết hoặc thay sai.

### 5.1. Phép thế hợp thành thường không giao hoán

Nhìn vào cùng hai phép thế:

\[
(\delta\circ\sigma)(x)=\mathrm{Lan},
\]

nhưng:

\[
(\sigma\circ\delta)(x)=y,
\]

vì \(\delta\) không thay \(x\), rồi \(\sigma\) mới thay \(x\) thành \(y\). Do đó nói chung:

\[
\delta\circ\sigma\ne\sigma\circ\delta.
\]

Đừng dựa vào thứ tự chèn phần tử trong từ điển của một ngôn ngữ lập trình để suy ra ngữ nghĩa của phép thế. Cần định nghĩa rõ phép hợp thành, áp dụng vào phương trình còn lại, rồi chuẩn hóa kết quả đầu ra.

## 6. Thuật toán unification cho hạng tử bậc nhất

Ý tưởng chung: bắt đầu với một tập phương trình cần làm cho bằng nhau; mỗi bước rút một phương trình, áp dụng các ràng buộc biến đã biết, rồi **phân rã**, **gán biến** hoặc **báo thất bại**.

### 6.1. Các quy tắc biến đổi

| Tình huống | Hành động | Ví dụ |
| --- | --- | --- |
| Hai hạng tử giống hệt | Bỏ phương trình vì đã thỏa. | \(a\overset{?}{=}a\). |
| Biến \(x\) và hạng tử \(t\), \(x\notin\operatorname{Var}(t)\) | Thêm \(x\mapsto t\), áp dụng ràng buộc vào các phương trình còn lại. | \(x\overset{?}{=}f(a)\). |
| Hạng tử và biến | Đưa biến về một phía rồi xử lý như trên. | \(f(a)\overset{?}{=}x\). |
| Cùng ký hiệu hàm và cùng arity | Phân rã thành từng cặp đối số tương ứng. | \(f(x,a)=f(b,y)\) thành \(x=b,\ a=y\). |
| Hai hằng khác nhau | Thất bại. | \(a\overset{?}{=}b\), \(a\ne b\). |
| Khác ký hiệu hàm hoặc arity | Thất bại. | \(f(x)\overset{?}{=}g(x)\), \(f\ne g\). |
| Biến xuất hiện trong chính hạng tử cần gán (không phải trường hợp \(x=x\)) | Thất bại theo **occurs check**. | \(x\overset{?}{=}f(x)\). |

**Occurs check** kiểm tra một biến có xuất hiện **ở bất kỳ độ sâu nào** trong hạng tử ở vế kia, kể cả sau khi áp dụng những ràng buộc đã biết. Ví dụ, từ \(x=f(y)\) và \(y=g(x)\), nếu không theo dõi sự phụ thuộc giữa \(x,y\), thuật toán có thể tạo chu kỳ không có biểu diễn hạng tử hữu hạn.

### 6.2. Giả mã thuật toán

~~~text
UNIFY(left, right):
    equations = [(left, right)]
    substitution = {}

    while equations chưa rỗng:
        lấy một cặp (s, t) từ equations
        s = APPLY_AND_RESOLVE(s, substitution)
        t = APPLY_AND_RESOLVE(t, substitution)

        nếu s và t giống hệt:
            tiếp tục

        nếu s là biến:
            nếu s xuất hiện trong t:
                FAIL
            ghi nhận s -> t, hợp thành với substitution
            tiếp tục

        nếu t là biến:
            nếu t xuất hiện trong s:
                FAIL
            ghi nhận t -> s, hợp thành với substitution
            tiếp tục

        nếu s và t có cùng ký hiệu hàm và cùng số đối số:
            thêm các cặp đối số tương ứng vào equations
            tiếp tục

        FAIL

    trả về substitution đã chuẩn hóa (MGU)
~~~

Đầu vào có thể là hai hạng tử hoặc danh sách các cặp hạng tử cần thống nhất. Với **nguyên tử**, trước hết kiểm tra cùng ký hiệu vị từ và arity, rồi hợp nhất đồng thời toàn bộ đối số.

Giả mã này là khung thuật toán, không áp dụng trực tiếp cho biểu thức với toán tử giao hoán hoặc nhiều phép biến đổi ngữ nghĩa không được khai báo. Việc tìm unifier **modulo một hệ phương trình lý thuyết**, chẳng hạn xem \(a+b\) và \(b+a\) là tương đương do tính giao hoán, là một bài toán khác với hợp nhất cú pháp chuẩn.

### 6.3. Mô phỏng các bước

Cho hệ:

\[
\begin{cases}
P(x,f(y),y)\overset{?}{=}P(f(z),f(a),a).
\end{cases}
\]

Các bước có thể diễn ra như sau (thứ tự xử lý phương trình không làm thay đổi khả năng hợp nhất):

| Bước | Phương trình đang xử lý | Thao tác | Ràng buộc đã biết |
| --- | --- | --- | --- |
| 1 | \(P(x,f(y),y)=P(f(z),f(a),a)\) | Phân rã vị từ ba đối số. | \(\{\}\) |
| 2 | \(x=f(z)\) | Gán \(x\mapsto f(z)\), không có chu kỳ. | \(\{x\mapsto f(z)\}\) |
| 3 | \(f(y)=f(a)\) | Phân rã thành \(y=a\). | Giữ nguyên. |
| 4 | \(y=a\) | Gán \(y\mapsto a\). | \(\{x\mapsto f(z),y\mapsto a\}\) |
| 5 | \(y=a\) còn lại | Áp dụng phép thế, nhận \(a=a\); bỏ. | Giữ nguyên. |

Kiểm tra cuối:

\[
P(x,f(y),y)\sigma
=P(f(z),f(a),a)
=P(f(z),f(a),a)\sigma.
\]

Nếu thay lá \(a\) ở vị trí cuối của vế phải bằng \(b\ne a\), ta nhận đồng thời \(f(y)=f(a)\) và \(y=b\), suy ra phải có \(a=b\). Do hai hằng khác nhau, **không có unifier**, dù thuật toán đã gán được một số biến ở các bước đầu.

## 7. Cài đặt Python minh họa có occurs check

Để giữ các đối tượng logic tách biệt với chuỗi văn bản, ta dùng ba lớp hạng tử **Var**, **Const**, **Func** và một lớp **Atom** cho nguyên tử vị từ. Mã sau minh họa unification cú pháp của các hạng tử **hữu hạn**, không hỗ trợ lượng từ, cú pháp toàn bộ logic bậc nhất hoặc những quan hệ đồng nhất ngoài cấu trúc ký hiệu.

~~~python
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Var:
    name: str


@dataclass(frozen=True)
class Const:
    name: str


@dataclass(frozen=True)
class Func:
    name: str
    args: tuple[Term, ...]


Term = Var | Const | Func


@dataclass(frozen=True)
class Atom:
    predicate: str
    args: tuple[Term, ...]


Substitution = dict[str, Term]


def apply(term: Term, subst: Substitution) -> Term:
    """Giải hết chuỗi ràng buộc biến đã phát hiện."""
    if isinstance(term, Var):
        replacement = subst.get(term.name)
        if replacement is None:
            return term
        return apply(replacement, subst)

    if isinstance(term, Func):
        return Func(
            term.name,
            tuple(apply(arg, subst) for arg in term.args),
        )

    return term  # Const


def occurs(name: str, term: Term, subst: Substitution) -> bool:
    """Biến name có xuất hiện sau khi giải các ràng buộc không?"""
    term = apply(term, subst)
    if isinstance(term, Var):
        return term.name == name
    if isinstance(term, Func):
        return any(occurs(name, arg, subst) for arg in term.args)
    return False


def unify_equations(
    equations: list[tuple[Term, Term]]
) -> Substitution | None:
    """Trả MGU đã chuẩn hóa, hoặc None khi không hợp nhất được."""
    pending = list(equations)
    subst: Substitution = {}

    while pending:
        left, right = pending.pop()
        left = apply(left, subst)
        right = apply(right, subst)

        if left == right:
            continue

        if isinstance(left, Var):
            if occurs(left.name, right, subst):
                return None
            subst[left.name] = right
            continue

        if isinstance(right, Var):
            if occurs(right.name, left, subst):
                return None
            subst[right.name] = left
            continue

        if isinstance(left, Func) and isinstance(right, Func):
            if left.name != right.name or len(left.args) != len(right.args):
                return None
            pending.extend(zip(left.args, right.args))
            continue

        # Hai hằng khác nhau, hoặc khác loại hạng tử:
        return None

    return {name: apply(Var(name), subst) for name in subst}


def unify_atoms(left: Atom, right: Atom) -> Substitution | None:
    if (
        left.predicate != right.predicate
        or len(left.args) != len(right.args)
    ):
        return None
    return unify_equations(list(zip(left.args, right.args)))


# Các trường hợp đối chiếu:
x, y, z = Var("x"), Var("y"), Var("z")
a, b = Const("a"), Const("b")

first = Atom("P", (x, Func("f", (y,)), y))
second = Atom("P", (Func("f", (z,)), Func("f", (a,)), a))

result = unify_atoms(first, second)
assert result is not None
assert result["x"] == Func("f", (z,))
assert result["y"] == a

assert unify_atoms(Atom("P", (x, x)), Atom("P", (a, b))) is None
assert unify_equations([(x, Func("f", (x,)))]) is None
assert unify_atoms(Atom("P", (a,)), Atom("Q", (a,))) is None
assert unify_equations([(x, a), (y, x)]) == {"x": a, "y": a}
~~~

**Phiên bản mã:** dùng cú pháp kiểu dữ liệu union của Python từ **3.10 trở lên**. Các lệnh assert là **điều kiện cần kiểm tra khi thực hành**; chúng không phải báo cáo đã chạy trên dữ liệu hoặc môi trường cụ thể. Việc dùng hằng, biến, tên ký hiệu và số đối số là hoàn toàn theo ngôn ngữ minh họa.

Giải thích một vài chi tiết:

- Hàm **apply** đi theo các ánh xạ đã có cho đến khi không còn biến cần giải; nhờ occurs check, những ràng buộc hợp lệ không tạo chu kỳ vô hạn.
- **unify_equations** xử lý đồng thời tất cả các phương trình. Nếu một phương trình bất kỳ mâu thuẫn, **toàn bộ phép hợp nhất thất bại**, dù các phương trình trước đã có gán biến.
- Giá trị **None** nghĩa là không hợp nhất được; phép thế rỗng **{}** lại là một kết quả thành công, vì hai biểu thức có thể vốn đã giống hệt nhau.
- Tên vị từ và arity được kiểm tra **trước** khi hợp nhất đối số. Trong lớp Func, tên hàm và arity cũng phải giống.
- Mã giả định mỗi biến mang tên duy nhất trong phạm vi đang hợp nhất. Khi lấy quy tắc từ những mệnh đề khác nhau, phải **đổi tên biến cục bộ cho mới** (standardize apart) trước khi hợp nhất để tránh nhập nhằng phạm vi.

Nếu mở rộng sang hệ thống lớn, cần thêm parser, kiểm tra cú pháp và kiểu dữ liệu, quản lý phạm vi biến, quy tắc lượng từ, cấu trúc dữ liệu tối ưu hơn và các trường hợp lỗi phù hợp. Không được coi bản minh họa là bộ chứng minh logic tổng quát hoặc bằng chứng hệ thống nguồn đã có tri thức chính xác.

## 8. Unification trong suy luận từ luật và sự kiện

Giả sử nền tảng học tập có:

- **Sự kiện F1:** \(\operatorname{HoanThanh}(\mathrm{Lan},\mathrm{NhapMon})\).
- **Luật R1:** Mọi học viên hoàn thành học phần nhập môn đều đủ điều kiện đăng ký học phần ML:

\[
\forall x\;\big(
\operatorname{HoanThanh}(x,\mathrm{NhapMon})
\rightarrow
\operatorname{DuDieuKien}(x,\mathrm{ML})
\big).
\]

Câu hỏi: có chứng minh được \(\operatorname{DuDieuKien}(\mathrm{Lan},\mathrm{ML})\) từ các giả định này không?

### 8.1. Suy diễn tiến (forward chaining)

Quá trình bắt đầu từ sự kiện đã biết:

1. Vế điều kiện của luật là \(\operatorname{HoanThanh}(x,\mathrm{NhapMon})\).
2. Hợp nhất nó với F1: \(\operatorname{HoanThanh}(\mathrm{Lan},\mathrm{NhapMon})\).
3. Tìm được \(\sigma=\{x\mapsto\mathrm{Lan}\}\).
4. Áp dụng \(\sigma\) vào vế kết luận của luật:

\[
\operatorname{DuDieuKien}(x,\mathrm{ML})\sigma
=\operatorname{DuDieuKien}(\mathrm{Lan},\mathrm{ML}).
\]

Vậy từ luật và sự kiện đã cho, ta suy ra Lan đủ điều kiện. Không có quá trình “dự đoán xác suất”; kết luận được suy từ **luật có điều kiện** và **sự kiện hiện có**.

### 8.2. Suy diễn lùi (backward chaining)

Quá trình bắt đầu từ mục tiêu:

1. Mục tiêu: \(\operatorname{DuDieuKien}(\mathrm{Lan},\mathrm{ML})\).
2. Tìm luật có vế kết luận \(\operatorname{DuDieuKien}(x,\mathrm{ML})\).
3. Hợp nhất với mục tiêu được \(\sigma=\{x\mapsto\mathrm{Lan}\}\).
4. Chuyển bài toán thành mục tiêu con \(\operatorname{HoanThanh}(\mathrm{Lan},\mathrm{NhapMon})\).
5. Mục tiêu con trùng khớp sự kiện F1 nên **chứng minh thành công**.

~~~mermaid
flowchart TD
    A["Mục tiêu: DuDieuKien(Lan, ML)"] --> B["Hợp nhất với kết luận R1: x = Lan"]
    B --> C["Mục tiêu con: HoanThanh(Lan, NhapMon)"]
    C --> D["Sự kiện F1 khớp"]
    D --> E["Suy ra mục tiêu ban đầu"]
~~~

Nếu có thêm nhiều điều kiện ở vế trái của luật, phép thế tìm được phải được áp dụng **nhất quán cho toàn bộ các mục tiêu con**. Một luật có biến \(x\) lặp ở ba điều kiện không cho phép dùng ba học viên khác nhau cho cùng biến đó.

### 8.3. Một bước phân giải (resolution)

Luật R1 có thể chuyển thành mệnh đề tuyển (dạng clause):

\[
\neg\operatorname{HoanThanh}(x,\mathrm{NhapMon})
\lor \operatorname{DuDieuKien}(x,\mathrm{ML}).
\]

Để chứng minh mục tiêu bằng phản chứng, thêm phủ định câu hỏi:

\[
\neg\operatorname{DuDieuKien}(\mathrm{Lan},\mathrm{ML}).
\]

Hợp nhất hai literal đối ngẫu \(\operatorname{DuDieuKien}(x,\mathrm{ML})\) và \(\operatorname{DuDieuKien}(\mathrm{Lan},\mathrm{ML})\) được \(\sigma=\{x\mapsto\mathrm{Lan}\}\). Sau một bước resolution, nhận:

\[
\neg\operatorname{HoanThanh}(\mathrm{Lan},\mathrm{NhapMon}).
\]

Phân giải tiếp với sự kiện \(\operatorname{HoanThanh}(\mathrm{Lan},\mathrm{NhapMon})\) thu được **mệnh đề rỗng** \(\square\), tức tập mệnh đề gồm tri thức và phủ định câu hỏi là không thỏa mãn. Do vậy câu hỏi đã được chứng minh từ các giả định ban đầu.

**Điểm cần nhớ:** Unification chỉ tìm phép thế để ghép các literal; **resolution** mới là quy tắc suy luận dùng phép thế đó để tạo mệnh đề mới. Không nên nói “hai biểu thức hợp nhất được nên kết luận của mọi luật đều đúng” mà bỏ qua cấu trúc và giả định logic.

## 9. Đổi tên biến cục bộ trước khi hợp nhất (standardize apart)

Tên biến giống nhau ở hai quy tắc **không mặc nhiên chỉ cùng một biến**. Các biến trong một quy tắc có phạm vi riêng. Nếu lấy nhiều bản sao của cùng một quy tắc để suy luận, cần gán tên biến mới cho mỗi bản sao để không vô tình liên kết những đối tượng độc lập.

Giả sử có luật:

\[
R:\quad \forall x\; \big(P(x)\rightarrow Q(x)\big)
\]

và muốn sử dụng **hai bản sao độc lập** của luật trong một quá trình chứng minh. Trước khi hợp nhất với những mục tiêu khác nhau, có thể đổi tên:

\[
R_1:\quad P(x_1)\rightarrow Q(x_1),
\]

\[
R_2:\quad P(x_2)\rightarrow Q(x_2).
\]

Lúc này \(\{x_1\mapsto a\}\) cho bản sao thứ nhất và \(\{x_2\mapsto b\}\) cho bản sao thứ hai đều hợp lệ. Nếu giữ chung tên \(x\) trong một môi trường phép thế toàn cục, việc dùng \(R_1\) có thể khiến \(R_2\) bị ép dùng cùng hằng \(a\), gây mất lời giải.

**Standardize apart** chỉ là đổi **tên biến bị ràng buộc trong từng quy tắc** để tránh trùng phạm vi; nó không thay đổi nội dung logic của quy tắc. Trong phép phân giải hoặc lập trình logic, thao tác này thường được thực hiện mỗi lần chọn một mệnh đề mới để dùng.

### 9.1. Ví dụ với luật có hai điều kiện

Cho luật:

\[
\operatorname{CoTaiKhoan}(x)\land
\operatorname{HoanThanh}(x,\mathrm{NhapMon})
\rightarrow \operatorname{DuDieuKien}(x,\mathrm{ML}).
\]

Và dữ liệu:

\[
\operatorname{CoTaiKhoan}(\mathrm{Lan}),\qquad
\operatorname{HoanThanh}(\mathrm{Lan},\mathrm{NhapMon}).
\]

Hợp nhất điều kiện thứ nhất cho \(x\mapsto\mathrm{Lan}\). **Phải áp dụng cùng phép thế** cho điều kiện thứ hai, nên cần chứng minh \(\operatorname{HoanThanh}(\mathrm{Lan},\mathrm{NhapMon})\), điều đã có. Kết luận \(\operatorname{DuDieuKien}(\mathrm{Lan},\mathrm{ML})\) là hợp lệ.

Nếu chỉ có \(\operatorname{CoTaiKhoan}(\mathrm{Lan})\) và \(\operatorname{HoanThanh}(\mathrm{Minh},\mathrm{NhapMon})\), **không được** lấy hai sự kiện đó để suy ra Lan hoặc Minh đủ điều kiện từ luật trên, vì cùng một biến \(x\) phải chỉ cùng một người xuyên suốt luật.

## 10. Phân biệt unification với các thao tác gần giống

| Khái niệm | Câu hỏi chính | Ví dụ | Điểm khác biệt |
| --- | --- | --- | --- |
| **Kiểm tra bằng nhau** | Hai hạng tử đã giống hệt nhau chưa? | \(P(a)\) và \(P(a)\): có. | Không tìm phép thế mới. |
| **So khớp mẫu (pattern matching)** | Có thể gán **biến ở phía mẫu** để khớp với biểu thức đích không? | Mẫu \(P(x)\) khớp dữ liệu \(P(a)\). | Thường chỉ biến phía mẫu được gán; biến trong dữ liệu đích không bị gán. |
| **Unification** | Có phép thế đồng thời trên các biến hai phía khiến chúng bằng nhau không? | \(P(x)\) và \(P(y)\) có MGU \(\{x\mapsto y\}\). | Có thể gán biến từ cả hai phía, tôn trọng cấu trúc. |
| **Suy luận theo luật** | Từ các giả định và luật, kết luận nào suy ra được? | \(P(a)\), \(P(x)\to Q(x)\) suy ra \(Q(a)\). | Unification là công cụ kết hợp biểu thức, chưa phải toàn bộ quy tắc suy luận. |
| **Kiểm tra tương đương ngữ nghĩa** | Hai biểu thức có cùng ý nghĩa trong mô hình/lý thuyết không? | \(a+b=b+a\) nếu phép cộng có tính giao hoán. | Có thể cần tri thức đại số hoặc lý thuyết bổ sung, ngoài unification cú pháp. |
| **So khớp gần đúng/độ tương đồng ML** | Hai dữ liệu có giống về mặt ý nghĩa hoặc đặc trưng đến mức nào? | Hai câu diễn đạt gần nghĩa. | Có thể trả điểm tương đồng và sai số; không yêu cầu đồng nhất ký hiệu chính xác. |

Ví dụ nhỏ cho sự khác biệt giữa pattern matching và unification: nếu **mẫu** là \(P(a)\) và **đích** là \(P(y)\), so khớp mẫu một chiều sẽ thất bại khi \(y\) ở phía đích không được phép thay. Nhưng unification hai chiều thành công với \(\{y\mapsto a\}\).

## 11. Các giới hạn và lỗi triển khai thường gặp

### 11.1. Thất bại do sai cấu trúc

- **Khác tên vị từ:** \(P(x)\) và \(Q(y)\) không hợp nhất bằng cách đổi biến.
- **Khác arity:** \(P(x)\) và \(P(x,y)\) không cùng dạng.
- **Hằng xung đột:** \(P(a)\) và \(P(b)\) với \(a\ne b\) không hợp nhất.
- **Một biến bị ép hai giá trị:** \(P(x,x)\) và \(P(a,b)\) không hợp nhất nếu \(a\ne b\).
- **Chu kỳ hạng tử:** \(x=f(x)\) không có nghiệm là hạng tử hữu hạn trong logic bậc nhất chuẩn.

### 11.2. Tránh “bỏ quên” occurs check

Nếu hệ thống chấp nhận \(x=f(x)\) mà không kiểm tra, nó có thể đang dùng **cây vô hạn có chu kỳ (rational trees)** hoặc một ngữ nghĩa đặc biệt khác. Một số hệ lập trình logic vì lý do hiệu năng có thể không thực hiện occurs check mặc định trong mọi trường hợp.

Điều đó **không** có nghĩa phương trình \(x=f(x)\) có nghiệm hạng tử **hữu hạn** theo logic bậc nhất chuẩn. Khi trình bày bài toán hoặc thiết kế thuật toán, phải nói rõ đang dùng **finite-term unification có occurs check** hay một biến thể hỗ trợ cấu trúc chu kỳ.

### 11.3. Không lẫn biến của luật với tên hằng

Trong ngôn ngữ Prolog thường gặp:

~~~prolog
hoan_thanh(lan, nhap_mon).
du_dieu_kien(X, ml) :- hoan_thanh(X, nhap_mon).

% Câu truy vấn mẫu:
% ?- du_dieu_kien(lan, ml).
~~~

**X** là biến; **lan**, **nhap_mon** và **ml** là atom. Một truy vấn hợp nhất đầu luật với mục tiêu rồi kiểm tra điều kiện ở thân luật. Chữ hoa/thường ở đây là **quy tắc cú pháp Prolog**, không phải quy tắc chung của mọi ngôn ngữ biểu diễn tri thức.

Đoạn Prolog minh họa khái niệm, không ngầm nói có cơ sở dữ liệu thật hoặc một hệ thông tin học viên đã tích hợp. Nếu công cụ lập trình logic cho phép nhiều lời giải hoặc quay lui (backtracking), mỗi lựa chọn luật/sự kiện có thể tạo một nhánh tìm kiếm; cần quản lý phép thế của từng nhánh đúng cách.

### 11.4. Không suy diễn thiếu dữ liệu thành sai

Ví dụ không có sự kiện \(\operatorname{HoanThanh}(\mathrm{Minh},\mathrm{NhapMon})\) trong cơ sở tri thức, ta **chưa thể chứng minh** Minh đủ điều kiện chỉ với luật R1. Nhưng điều này không tự chứng minh Minh **không** hoàn thành học phần. Để đi đến kết luận phủ định từ việc không tìm thấy sự kiện, hệ thống phải có giả định hoặc quy tắc bổ sung phù hợp, chẳng hạn **closed-world assumption** trong một ngữ cảnh cơ sở dữ liệu cụ thể.

Tương tự, hai hạng tử unification thất bại không đồng nghĩa hai sự kiện không thể cùng đúng trong mọi mô hình: thất bại chỉ nói **không có phép thế cú pháp đang xét** khiến hai biểu thức trùng nhau.

### 11.5. Giới hạn đối với hệ thống thực tế

Unification không giải quyết các vấn đề sau chỉ bằng thao tác thay biến:

1. **Tri thức sai hoặc thiếu:** nếu sự kiện đầu vào không đúng, suy luận đúng cú pháp vẫn có thể tạo kết luận sai trong thực tế.
2. **Quy tắc mâu thuẫn:** logic cổ điển và cơ chế suy luận có thể cần chiến lược phát hiện/giải quyết mâu thuẫn tùy ứng dụng.
3. **Không chắc chắn xác suất:** unification là quan hệ cấu trúc, không tự đánh giá xác suất một sự kiện đúng.
4. **Thông tin theo thời gian:** cùng người và học phần có thể có trạng thái khác ở những thời điểm khác; cần biểu diễn thêm mốc thời gian hoặc phiên bản dữ kiện.
5. **Phạm vi và phân quyền:** kết luận suy ra được không có nghĩa hệ thống được phép sử dụng dữ liệu hoặc tự động thực hiện hành động liên quan.
6. **Hiệu năng trên tập luật lớn:** số cách khớp hoặc số nhánh suy luận có thể tăng nhanh; cần chỉ mục, chiến lược chọn mục tiêu, kiểm soát quay lui và tránh lặp suy luận.

Đối với module AI_MACHINE_LEARNING, bài học này là một ví dụ của **giải bài toán bằng biểu diễn tri thức và suy luận**, bổ sung cho các cách tiếp cận dự đoán hoặc tìm kiếm. Nếu hệ thống kết hợp logic với ML, cần nêu rõ phần nào là **điều được suy ra từ luật**, phần nào là **ước lượng từ dữ liệu**, và đánh giá lỗi của từng thành phần.

## 12. Quy trình kiểm tra một bài toán unification

Khi gặp hai biểu thức cần hợp nhất, có thể làm theo trình tự:

1. **Xác định loại:** đây là hạng tử hay nguyên tử? Nếu là nguyên tử, so tên vị từ và arity trước.
2. **Làm rõ phạm vi biến:** những biến nào thuộc cùng quy tắc, có cần standardize apart không?
3. **Tạo hệ phương trình:** ghép các đối số tương ứng theo vị trí.
4. **Giải từng phương trình:** áp dụng phép thế đang có, bỏ đẳng thức hiển nhiên, phân rã cấu trúc, gán biến hợp lệ.
5. **Kiểm tra occurs check:** trước khi gán \(x\mapsto t\), bảo đảm \(x\) không xuất hiện trong \(t\) đã thay các biến liên quan.
6. **Ghi mọi mâu thuẫn:** một hằng khác hằng khác, tên hàm khác hoặc ràng buộc chu kỳ thì kết luận thất bại.
7. **Chuẩn hóa MGU:** đẩy ràng buộc mới vào ánh xạ cũ để phép thế cuối có kết quả nhất quán.
8. **Thử lại:** tính \(s\sigma\) và \(t\sigma\) để kiểm tra có thật sự bằng nhau không.
9. **Tách unification khỏi bước suy luận:** nếu đang giải luật, chỉ áp dụng quy tắc suy diễn sau khi ràng buộc biến được xác nhận.

### 12.1. Sơ đồ quyết định đơn giản

~~~mermaid
flowchart TD
    A["Hai biểu thức cần hợp nhất"] --> B{"Cùng loại và cấu trúc đầu?"}
    B -->|Không| X["Thất bại"]
    B -->|Có hoặc có biến| C["Tạo các cặp hạng tử"]
    C --> D{"Còn cặp cần giải?"}
    D -->|Không| OK["Trả MGU đã chuẩn hóa"]
    D -->|Có| E["Áp dụng các phép thế hiện có"]
    E --> F{"Hai vế giống nhau?"}
    F -->|Có| D
    F -->|Không| G{"Có một vế là biến?"}
    G -->|Có| H{"Occurs check hợp lệ?"}
    H -->|Không| X
    H -->|Có| I["Gán biến, hợp thành phép thế"]
    I --> D
    G -->|Không| J{"Cùng ký hiệu hàm và arity?"}
    J -->|Không| X
    J -->|Có| K["Phân rã đối số tương ứng"]
    K --> D
~~~

Sơ đồ là khái quát logic của unification cho **hạng tử và nguyên tử cú pháp**, không mô tả tất cả chi tiết triển khai của bộ suy luận có lượng từ hoặc lý thuyết đại số.

## 13. Bài tập thực hành

Hãy tự giải trước, sau đó đối chiếu phần đáp án. Các hằng ký hiệu bằng chữ \(a,b,c\) được hiểu là phân biệt trừ khi đề nói khác.

### Bài A — Thay thế biến nhất quán

Cho:

\[
s=R(x,f(y),x),\qquad
\sigma=\{x\mapsto b,\ y\mapsto a\}.
\]

Tính \(s\sigma\). Có thể thay lần xuất hiện thứ nhất của \(x\) bằng \(b\), lần thứ hai bằng \(c\) không?

### Bài B — Tìm MGU

Tìm MGU nếu có:

\[
P(x,g(y),y)
\quad\text{và}\quad
P(f(a),g(b),b).
\]

Xác nhận bằng cách áp dụng phép thế lên cả hai vế.

### Bài C — Xác định nguyên nhân thất bại

Hãy cho biết mỗi cặp dưới đây hợp nhất được hay không và vì sao:

1. \(P(x,x)\) với \(P(a,b)\).
2. \(P(x)\) với \(Q(a)\).
3. \(x\) với \(h(x)\).
4. \(f(x,a)\) với \(f(b,y)\).
5. \(f(x)\) với \(f(a,b)\).

### Bài D — Hợp thành phép thế

Cho \(\sigma=\{x\mapsto y\}\), \(\delta=\{y\mapsto a\}\). Theo quy ước \(t(\delta\circ\sigma)=(t\sigma)\delta\), tính:

- \(x(\delta\circ\sigma)\).
- \(P(x,y)(\delta\circ\sigma)\).
- \(x(\sigma\circ\delta)\).

Từ đó giải thích vì sao thứ tự hợp thành là quan trọng.

### Bài E — Truy vấn tri thức

Cho luật:

\[
\forall z\;\big(
\operatorname{HoanThanh}(z,\mathrm{NhapMon})
\rightarrow \operatorname{DuDieuKien}(z,\mathrm{ML})
\big)
\]

và sự kiện \(\operatorname{HoanThanh}(\mathrm{Minh},\mathrm{NhapMon})\). Hãy viết phép thế để chứng minh \(\operatorname{DuDieuKien}(\mathrm{Minh},\mathrm{ML})\) bằng suy diễn tiến. Nếu không có sự kiện hoàn thành cho Lan, có thể kết luận Lan không đủ điều kiện không?

### Bài F — Hai bản sao quy tắc

Hai mục tiêu cần dùng cùng luật \(P(x)\to Q(x)\) nhưng với các sự kiện \(P(a)\) và \(P(b)\). Giải thích vì sao nên đổi tên biến cho hai lần dùng luật, và viết hai phép thế riêng.

### Bài G — Kiểm tra code minh họa

Một chương trình gọi hàm hợp nhất và nhận kết quả là từ điển rỗng **{}**. Chương trình kiểm tra bằng điều kiện “nếu kết quả là truthy thì thành công” và báo thất bại. Vì sao điều này sai? Hãy đề xuất cách phân biệt **thất bại thực sự** với **hợp nhất thành công không cần gán biến**.

## 14. Gợi ý đáp án và giải thích

**Bài A.** \(s\sigma=R(b,f(a),b)\). Hai vị trí của cùng biến \(x\) phải được thay cùng một hạng tử; \(R(b,f(a),c)\) không phải kết quả của một phép thế hợp lệ chỉ định \(x\) duy nhất.

**Bài B.** Ràng buộc \(x=f(a)\), \(g(y)=g(b)\Rightarrow y=b\) và \(y=b\) tương thích. Một MGU:

\[
\{x\mapsto f(a),y\mapsto b\}.
\]

Hai biểu thức sau thế đều thành \(P(f(a),g(b),b)\).

**Bài C.**

1. Thất bại vì cùng \(x\) bị ép bằng hai hằng phân biệt \(a,b\).
2. Thất bại vì khác ký hiệu vị từ \(P,Q\).
3. Thất bại vì **occurs check**: \(x\) nằm trong \(h(x)\), không có nghiệm hạng tử hữu hạn.
4. Thành công với \(\{x\mapsto b,y\mapsto a\}\).
5. Thất bại vì ký hiệu hàm có số đối số khác nhau.

**Bài D.** \(x(\delta\circ\sigma)=a\), \(P(x,y)(\delta\circ\sigma)=P(a,a)\), còn \(x(\sigma\circ\delta)=y\). Khi đổi thứ tự, ràng buộc truyền qua biến khác nhau nên kết quả có thể khác.

**Bài E.** Hợp nhất điều kiện của luật với sự kiện qua \(\{z\mapsto\mathrm{Minh}\}\); áp dụng vào kết luận được \(\operatorname{DuDieuKien}(\mathrm{Minh},\mathrm{ML})\). Nếu chưa có thông tin về Lan, **không chứng minh được** Lan đủ điều kiện chỉ từ luật và sự kiện đã nêu, nhưng cũng **chưa chứng minh được** Lan không đủ điều kiện; cần quy tắc/giả định khác.

**Bài F.** Đổi hai bản sao thành \(P(x_1)\to Q(x_1)\) và \(P(x_2)\to Q(x_2)\). Phép thế thứ nhất \(\{x_1\mapsto a\}\) suy ra \(Q(a)\); phép thế thứ hai \(\{x_2\mapsto b\}\) suy ra \(Q(b)\). Mỗi biến của bản sao có phạm vi riêng.

**Bài G.** Phép thế rỗng là unifier hợp lệ khi hai biểu thức đã trùng khớp. Trong ví dụ Python, **None** mới biểu thị thất bại. Kiểm tra **result is not None**, thay vì dựa vào tính truthy/falsy của từ điển.

## 15. Ghi nhớ

- **Phép thế** gắn biến với hạng tử và áp dụng nhất quán trên mọi vị trí của biến trong phạm vi hợp lệ.
- **Unification** tìm phép thế \(\sigma\) để hai hạng tử hoặc nguyên tử có cùng cấu trúc sau khi thế; ký hiệu hàm/vị từ và arity phải khớp.
- **MGU** giữ kết quả tổng quát nhất: chỉ ràng buộc điều cần thiết, để những phép thế cụ thể hơn có thể xây dựng từ đó.
- **Occurs check** ngăn phép gán biến vào hạng tử chứa chính biến, bảo đảm không tạo chu kỳ khi đang xét hạng tử hữu hạn.
- **Hợp thành phép thế có thứ tự**; cần chuẩn hóa ánh xạ để không bỏ sót ràng buộc gián tiếp.
- **Standardize apart** tránh dùng chung tên biến giữa những quy tắc độc lập; còn trong **một** quy tắc, một biến lặp phải giữ cùng giá trị.
- **Unification hỗ trợ suy luận**, nhưng chỉ thay biến chưa đủ tạo kết luận: cần luật logic, sự kiện đáng tin cậy và quy tắc suy diễn phù hợp.
- Trong hệ thống AI_MACHINE_LEARNING, biết lúc nào dùng **suy luận ký hiệu** thay vì dự đoán từ dữ liệu giúp định nghĩa đúng bài toán, kiểm chứng từng bước và tránh đánh đồng một chứng minh logic với một ước lượng xác suất.
