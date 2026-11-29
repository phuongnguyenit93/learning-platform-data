# Biến tự do, biến bị ràng buộc và phạm vi lượng từ

## 1. Cùng một tên biến có thể giữ những vai trò khác nhau

Xét hai công thức trên số nguyên:

\[
x>0
\]

và:

\[
\forall x\in\mathbb{Z},\quad x>0.
\]

Công thức đầu chưa có giá trị chân lý nếu chưa biết \(x\). Công thức sau đã khẳng định điều gì đó về mọi số nguyên; nó sai vì có số nguyên không dương.

Sự khác nhau nằm ở việc biến \(x\) có được một lượng từ ràng buộc hay không. Trong các công thức dài, còn phải xác định lượng từ nào ràng buộc lần xuất hiện nào của biến.

Trong chương **Logic vị từ** của module `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS`, kỹ năng này giúp đọc đúng các định nghĩa, phát biểu về hàm và quan hệ, cũng như các điều kiện dùng trong chứng minh và đặc tả chương trình.

Sau bài học, bạn nên có thể:

1. Xác định phạm vi của một lượng từ bằng cấu trúc công thức.
2. Phân loại từng lần xuất hiện của biến là tự do hay bị ràng buộc.
3. Tìm tập biến tự do của một công thức.
4. Đổi tên biến bị ràng buộc và thay thế biến tự do mà không làm thay đổi ý nghĩa ngoài dự định.

## 2. Vị từ và lượng từ: ngữ cảnh tối thiểu

Một vị từ như \(P(x)\) biểu diễn một tính chất phụ thuộc vào đối tượng \(x\). Ví dụ trên số nguyên:

\[
P(x):x\text{ chẵn}.
\]

Vị từ hai biến \(R(x,y)\) có thể biểu diễn một quan hệ, chẳng hạn \(x<y\).

Hai lượng từ cơ bản:

- \(\forall x\): với mọi đối tượng \(x\) trong miền xét.
- \(\exists x\): tồn tại ít nhất một đối tượng \(x\) trong miền xét.

Ví dụ:

\[
\exists x\in\mathbb{Z},\quad x^2=4
\]

là một phát biểu đúng, vì có thể chọn \(x=2\) hoặc \(x=-2\).

Trong các ví dụ dùng ký hiệu \(\forall x\in D\) hoặc \(\exists x\in D\), miền \(D\) được xem là đã cố định trong ngữ cảnh. Nếu chính miền được viết bằng một biến tham số, biến tham số đó cũng cần được xét riêng; lượng từ theo \(x\) không tự ràng buộc mọi tên xuất hiện trong ký hiệu miền.

## 3. Phạm vi lượng từ là phần nào của công thức?

### 3.1. Lượng từ gắn với một công thức con

Trong:

\[
\forall x\,(P(x)\land Q(x,y)),
\]

phạm vi của \(\forall x\) là toàn bộ:

\[
P(x)\land Q(x,y).
\]

Hai lần xuất hiện của \(x\) trong phạm vi này đều chịu sự ràng buộc của lượng từ. Lượng từ theo \(x\) không ràng buộc biến \(y\).

Có thể hình dung cấu trúc:

```text
         ∀x
          |
          ∧
        /   \
      P(x)  Q(x,y)
```

Phạm vi được xác định bởi cấu trúc công thức, không phải chỉ bởi khoảng cách giữa các ký hiệu khi chúng nằm trên cùng một dòng.

### 3.2. Ngoặc có thể làm thay đổi phạm vi

So sánh:

\[
(\forall x\,P(x))\land Q(x)
\tag{1}
\]

và:

\[
\forall x\,(P(x)\land Q(x)).
\tag{2}
\]

Trong (1), lượng từ chỉ bao phủ \(P(x)\). Biến \(x\) trong \(Q(x)\) không thuộc phạm vi lượng từ đó.

Trong (2), lượng từ bao phủ cả hai vế của phép hội. Cả hai lần xuất hiện của \(x\) đều bị ràng buộc.

Hai công thức vì thế có ý nghĩa khác nhau. Việc bỏ hoặc thêm ngoặc quanh phạm vi lượng từ có thể biến một tham số bên ngoài thành một đối tượng đang được xét qua toàn bộ miền.

### 3.3. Lượng từ không ràng buộc các biến khác tên

Trong:

\[
\forall x\,R(x,y),
\]

\(x\) bị ràng buộc, còn \(y\) vẫn tự do. Để ràng buộc cả hai, có thể viết:

\[
\forall y\,\forall x\,R(x,y),
\]

hoặc một tổ hợp lượng từ khác, tùy nội dung cần diễn đạt. Việc thêm \(\forall y\) hay \(\exists y\) là một thay đổi nội dung, không chỉ là hoàn thiện hình thức.

## 4. Biến tự do và biến bị ràng buộc

### 4.1. Phải xét từng lần xuất hiện

Một lần xuất hiện của biến trong thân công thức là **bị ràng buộc** nếu có lượng từ cùng tên bao quanh nó theo cấu trúc công thức. Nếu không có, lần xuất hiện đó là **tự do**.

Vì vậy, phân loại chính xác trước hết là phân loại **lần xuất hiện**, không chỉ phân loại một tên biến trên toàn công thức.

Ví dụ:

\[
P(x)\land(\exists x\,Q(x)).
\]

- \(x\) trong \(P(x)\) tự do.
- \(x\) trong \(Q(x)\) bị ràng buộc bởi \(\exists x\).

Tên \(x\) có cả lần xuất hiện tự do lẫn lần xuất hiện bị ràng buộc trong cùng một công thức.

### 4.2. Một ví dụ phân tích đầy đủ

Xét:

\[
F=(P(x)\land\forall y\,R(x,y))\lor\exists x\,S(x,z).
\]

| Lần xuất hiện trong thân công thức | Vai trò | Lý do |
| --- | --- | --- |
| \(x\) trong \(P(x)\) | Tự do | Không có lượng từ theo \(x\) bao quanh |
| \(x\) trong \(R(x,y)\) | Tự do | Lượng từ bao quanh là \(\forall y\), không phải theo \(x\) |
| \(y\) trong \(R(x,y)\) | Bị ràng buộc | Thuộc phạm vi \(\forall y\) |
| \(x\) trong \(S(x,z)\) | Bị ràng buộc | Thuộc phạm vi \(\exists x\) |
| \(z\) trong \(S(x,z)\) | Tự do | Không có lượng từ theo \(z\) bao quanh |

Công thức vẫn phụ thuộc vào các giá trị bên ngoài của \(x\) và \(z\), dù có một lượng từ theo \(x\) trong nhánh bên phải.

Lượng từ trong một nhánh không ràng buộc biến ở nhánh khác nằm ngoài phạm vi của nó.

## 5. Tập biến tự do và công thức đóng

### 5.1. Ký hiệu tập biến tự do

Gọi \(FV(F)\) là tập các biến có ít nhất một lần xuất hiện tự do trong công thức \(F\).

Ví dụ:

\[
FV(P(x,y))=\{x,y\},
\]

\[
FV(\forall x\,P(x,y))=\{y\},
\]

\[
FV(P(x)\land\exists x\,Q(x))=\{x\}.
\]

Với ví dụ đầy đủ ở phần trước:

\[
FV(F)=\{x,z\}.
\]

Tên biến xuất hiện trong một lượng từ là phần khai báo ràng buộc; nó không làm biến đó trở thành tự do.

### 5.2. Quy tắc tính theo cấu trúc

Với các công thức \(A,B\):

\[
FV(\neg A)=FV(A),
\]

\[
FV(A\land B)=FV(A)\cup FV(B).
\]

Công thức tương tự áp dụng cho \(\lor,\Rightarrow,\Leftrightarrow\): lấy hợp các tập biến tự do của hai vế.

Với lượng từ:

\[
FV(\forall x\,A)=FV(A)\setminus\{x\},
\]

\[
FV(\exists x\,A)=FV(A)\setminus\{x\}.
\]

Các quy tắc này áp dụng theo đúng cấu trúc ngoặc. Không thể thấy một lượng từ theo \(x\) ở đâu đó rồi xóa \(x\) khỏi tập biến tự do của toàn công thức.

### 5.3. Công thức đóng

Một công thức **đóng** nếu không có biến tự do:

\[
FV(F)=\varnothing.
\]

Công thức đóng cũng thường được gọi là một câu trong logic vị từ. Khi miền và cách diễn giải các ký hiệu đã cố định, nó có giá trị chân lý mà không cần gán thêm giá trị cho biến tự do.

Ví dụ trên số nguyên:

- \(\exists x\,(x^2=4)\) là công thức đóng và đúng.
- \(\forall x\,(x>0)\) là công thức đóng và sai.
- \(\forall x\,(x<y)\) còn tự do \(y\), nên chưa đóng.

“Đóng” không có nghĩa “đúng”. Nó chỉ nói về việc công thức có còn tham số biến tự do hay không. Giá trị chân lý còn phụ thuộc vào miền và cách hiểu các vị từ, hàm, hằng số.

## 6. Ý nghĩa ngữ nghĩa: biến tự do là tham số bên ngoài

### 6.1. Đánh giá khi còn biến tự do

Cố định miền:

\[
D=\{1,2,3\}.
\]

Xét:

\[
F(y):\forall x\in D,\quad x\le y.
\]

Ở đây \(x\) bị ràng buộc, còn \(y\) là tham số tự do.

- Nếu gán \(y=3\), công thức đúng.
- Nếu gán \(y=2\), công thức sai vì \(x=3\) vi phạm.

Lượng từ thay giá trị đang xét của \(x\) qua các phần tử của \(D\). Nó không tự thay giá trị bên ngoài của \(y\).

### 6.2. “Tự do” không có nghĩa là chưa biết

Một biến tự do có thể đã được gán một giá trị cụ thể trong ngữ cảnh. Từ “tự do” chỉ nói rằng lần xuất hiện ấy không được lượng từ trong công thức ràng buộc.

Tương tự, một biến bị ràng buộc không phải hằng số cố định. Nó là vị trí mà lượng từ điều khiển việc xét các phần tử của miền.

### 6.3. Đóng công thức bằng các lượng từ khác nhau tạo nội dung khác nhau

Từ \(F(y)\), có thể tạo:

\[
\forall y\in D,\quad\forall x\in D,\quad x\le y,
\]

hoặc:

\[
\exists y\in D,\quad\forall x\in D,\quad x\le y.
\]

Với \(D=\{1,2,3\}\), công thức đầu sai, công thức sau đúng với \(y=3\).

Vì vậy, không có một cách duy nhất để biến mọi công thức mở thành công thức đóng mà vẫn giữ nguyên mọi ý nghĩa có thể có. Phải chọn lượng từ theo điều muốn khẳng định.

## 7. Lượng từ lồng nhau và việc che tên biến

### 7.1. Lượng từ gần nhất cùng tên quyết định ràng buộc

Xét:

\[
\forall x\,(P(x)\lor\exists x\,Q(x)).
\]

- \(x\) trong \(P(x)\) thuộc lượng từ \(\forall x\) bên ngoài.
- \(x\) trong \(Q(x)\) thuộc lượng từ \(\exists x\) bên trong.

Trong phạm vi của lượng từ bên trong, tên \(x\) bên ngoài bị che đối với các lần xuất hiện tương ứng. Không được đọc công thức này như thể hai lượng từ cùng điều khiển một lần xuất hiện của \(x\).

Cách viết rõ hơn là:

\[
\forall x\,(P(x)\lor\exists z\,Q(z)).
\]

Đổi tên biến bên trong làm lộ rõ rằng đối tượng được tìm cho \(Q\) không nhất thiết là đối tượng đang xét cho \(P\).

### 7.2. Cách xác định khi có nhiều lớp ngoặc

Với một lần xuất hiện của biến:

1. Đi từ vị trí đó ra ngoài theo cây cấu trúc.
2. Tìm lượng từ đầu tiên có cùng tên biến.
3. Nếu tìm thấy, đó là lượng từ ràng buộc lần xuất hiện.
4. Nếu đi hết công thức mà không tìm thấy, lần xuất hiện tự do.

Lượng từ khác tên không chặn việc tìm lượng từ cùng tên ở lớp ngoài.

Ví dụ trong:

\[
\forall x\,\exists y\,R(x,y),
\]

\(x\) vẫn được \(\forall x\) ràng buộc dù giữa nó và \(R(x,y)\) có lượng từ \(\exists y\).

## 8. Đổi tên biến bị ràng buộc một cách an toàn

### 8.1. Tên biến ràng buộc không phải nội dung cốt lõi

Hai công thức:

\[
\forall x\,P(x)
\]

và:

\[
\forall z\,P(z)
\]

có cùng ý nghĩa nếu việc đổi tên không gây xung đột. Cả hai đều xét mọi đối tượng trong cùng miền và kiểm tra cùng tính chất.

Việc đổi tên nhất quán biến ràng buộc như vậy thường được gọi là đổi tên alpha.

### 8.2. Chỉ đổi những lần xuất hiện thuộc lượng từ đang xét

Với:

\[
(\forall x\,P(x))\land Q(x),
\]

đổi tên biến của \(\forall x\) thành \(z\) cho:

\[
(\forall z\,P(z))\land Q(x).
\]

Không được đổi cả \(Q(x)\) thành \(Q(z)\), vì \(x\) ở đó tự do và không thuộc lượng từ đang đổi tên.

Tương tự, khi có lượng từ bên trong cùng tên, phải giữ rõ những lần xuất hiện nào thuộc lượng từ ngoài và những lần nào thuộc lượng từ trong. Tìm và thay toàn bộ ký tự tên biến không phải phép đổi tên logic an toàn.

### 8.3. Tránh bắt biến tự do

Xét trên số thực:

\[
\exists x\,(x>y).
\]

Ở đây \(y\) tự do. Với mỗi giá trị thực đã gán cho \(y\), công thức đúng vì có thể chọn \(x=y+1\).

Nếu đổi tên \(x\) thành \(y\) một cách ngây thơ, ta nhận:

\[
\exists y\,(y>y).
\]

Công thức mới sai. Biến \(y\) vốn tự do đã bị lượng từ mới bắt vào phạm vi ràng buộc; quan hệ giữa hai đối tượng trở thành so sánh một đối tượng với chính nó.

Một cách đổi tên an toàn là chọn tên mới chưa xuất hiện trong công thức:

\[
\exists z\,(z>y).
\]

Chọn tên hoàn toàn mới là điều kiện đơn giản và đủ an toàn khi thực hiện thủ công. Trong các phép đổi tên tổng quát, còn phải bảo đảm không tạo xung đột với những lượng từ khác trong phạm vi liên quan.

## 9. Thay thế biến tự do và nguy cơ bắt biến

### 9.1. Chỉ thay các lần xuất hiện tự do được chỉ định

Xét:

\[
F(x)=P(x)\land\exists x\,Q(x).
\]

Nếu thay biến tự do \(x\) bằng một hằng số \(a\), kết quả là:

\[
P(a)\land\exists x\,Q(x).
\]

Không thay \(x\) trong \(Q(x)\) vì nó bị ràng buộc. Phép thay thế tham số khác với việc đổi tên biến lượng từ.

### 9.2. Biểu thức thay vào có thể chứa biến

Xét:

\[
F(y)=\exists x\,(x>y).
\]

Muốn thay tham số tự do \(y\) bằng biến tự do \(x\), không được viết ngay:

\[
\exists x\,(x>x).
\]

Biến \(x\) được đưa vào đã bị bắt bởi lượng từ có sẵn.

Cần đổi tên biến ràng buộc trước:

\[
F(y)\equiv\exists z\,(z>y),
\]

rồi thay \(y\) bằng \(x\):

\[
\exists z\,(z>x).
\]

Ở kết quả đúng, \(x\) vẫn là tham số tự do, còn \(z\) là biến đang được tìm. Trên số thực, công thức đúng với mọi giá trị của tham số \(x\), phù hợp với ý nghĩa ban đầu.

Quy tắc này có vai trò khi biến đổi công thức, áp dụng các kết quả tổng quát cho một đối tượng hoặc xử lý cú pháp trong một bộ phân tích biểu thức.

## 10. Phạm vi lượng từ thể hiện sự phụ thuộc

Xét trên số nguyên:

\[
\forall x\,\exists y\,(y>x).
\]

Cả hai biến đều bị ràng buộc. Khi xét từng \(x\), ta được phép chọn một \(y\) phù hợp, chẳng hạn \(y=x+1\). Đối tượng chọn cho \(y\) có thể thay đổi theo \(x\).

Còn:

\[
\exists y\,\forall x\,(y>x)
\]

đòi chọn một \(y\) duy nhất rồi kiểm tra nó lớn hơn mọi \(x\). Điều này sai trên số nguyên.

Hai công thức đều đóng nhưng có ý nghĩa khác nhau do thứ tự và phạm vi lượng từ. “Không còn biến tự do” chưa cho biết các lựa chọn phụ thuộc vào nhau như thế nào; cần đọc cả cấu trúc lồng nhau.

## 11. Liên hệ với tham số và biến cục bộ trong chương trình

Giả sử một mảng \(a\) và tập chỉ số hợp lệ \(I\) đã cố định. Điều kiện:

\[
\forall i\in I,\quad a_i<limit
\]

có \(i\) bị lượng từ ràng buộc, còn `limit` là tham số bên ngoài. Khi đổi `limit`, kết quả có thể thay đổi mà không cần thay cấu trúc công thức.

Một phương thức Java tương ứng:

```java
static boolean allLessThan(int[] values, int limit) {
    for (int value : values) {
        if (!(value < limit)) {
            return false;
        }
    }
    return true;
}
```

Có thể liên tưởng:

- `limit` cung cấp dữ liệu đầu vào cho điều kiện đang kiểm tra.
- `value` lần lượt nhận từng phần tử trong quá trình kiểm tra.
- Kết quả phụ thuộc vào các tham số của phương thức.

Đây là sự tương tự giúp hiểu, không phải đồng nhất lượng từ với vòng lặp. Lượng từ có thể xét một miền vô hạn, trong khi vòng lặp thực tế phải tuân theo điều kiện kết thúc và giới hạn tài nguyên. Ngôn ngữ lập trình còn có các quy tắc khai báo, phạm vi và thay đổi trạng thái riêng.

Nếu chưa cố định mảng hoặc tập chỉ số trong mô hình, chúng cũng là dữ liệu tham số cần được thể hiện trong đặc tả. Không nên chỉ theo dõi tên biến lượng từ mà bỏ quên các đầu vào khác.

## 12. Những lỗi thường gặp

| Lỗi | Cách hiểu đúng |
| --- | --- |
| Thấy một \(\forall x\) nên coi mọi \(x\) trong công thức đều bị ràng buộc | Chỉ các lần xuất hiện thuộc phạm vi và không bị lượng từ trong cùng tên che mới thuộc ràng buộc đó |
| Một tên biến chỉ có thể tự do hoặc bị ràng buộc trong toàn công thức | Một tên có thể có cả hai loại lần xuất hiện |
| Lượng từ theo \(x\) ràng buộc luôn \(y\) trong cùng vị từ | Lượng từ chỉ ràng buộc biến đúng tên được khai báo |
| Công thức đóng thì chắc chắn đúng | Đóng chỉ nghĩa không có biến tự do |
| Tự do nghĩa là chưa được gán giá trị trong ngữ cảnh | Tự do là thuộc tính cú pháp; giá trị có thể đã được gán từ bên ngoài |
| Đổi tên biến bằng thao tác thay toàn bộ tên trong văn bản | Phải chỉ đổi các lần xuất hiện thuộc đúng lượng từ |
| Đổi tên sang một tên đang tự do là vô hại | Có thể bắt biến và thay đổi ý nghĩa |
| Thêm bất kỳ lượng từ nào để đóng công thức cũng giữ nguyên ý | \(\forall\) và \(\exists\), cũng như thứ tự của chúng, đưa ra các khẳng định khác nhau |

## 13. Cách phân tích một công thức khi học hoặc làm bài

Bạn có thể dùng quy trình sau:

1. Thêm ngoặc đủ rõ để thấy công thức con gắn với từng lượng từ.
2. Ghi miền xét và những ký hiệu nào là biến, hằng số, hàm hoặc vị từ.
3. Với mỗi lần xuất hiện của biến trong thân công thức, tìm lượng từ gần nhất cùng tên bao quanh nó.
4. Đánh dấu những lần không có lượng từ phù hợp là tự do.
5. Gom tên của các lần tự do thành tập \(FV\).
6. Nếu đổi tên, chọn một tên mới và chỉ đổi các lần thuộc đúng ràng buộc.
7. Nếu thay thế, kiểm tra biểu thức được đưa vào có bị lượng từ nào bắt biến không.

Cách phân tích theo cấu trúc này có thể thực hiện bằng tay hoặc trong một công cụ xử lý công thức. Nó cũng giải thích vì sao biểu diễn công thức bằng cây cú pháp phù hợp hơn việc chỉ thao tác trên chuỗi ký tự.

## 14. Tự kiểm tra

### Câu 1

Tìm các biến tự do trong:

\[
\forall x\,(P(x,y)\Rightarrow\exists z\,R(x,z)).
\]

**Gợi ý trả lời:** Chỉ \(y\) tự do. Các lần xuất hiện của \(x\) thuộc \(\forall x\); \(z\) thuộc \(\exists z\).

### Câu 2

Trong \((\exists x\,P(x))\lor Q(x)\), có phải mọi \(x\) đều bị ràng buộc không?

**Gợi ý trả lời:** Không. \(x\) trong \(P(x)\) bị ràng buộc, còn \(x\) trong \(Q(x)\) tự do. Tập biến tự do là \(\{x\}\).

### Câu 3

Đổi tên biến của lượng từ trong \((\forall x\,P(x,y))\land Q(x)\) thành \(t\).

**Gợi ý trả lời:** \((\forall t\,P(t,y))\land Q(x)\). Giữ nguyên \(x\) tự do trong \(Q(x)\).

### Câu 4

Vì sao đổi \(\forall x\,R(x,y)\) thành \(\forall y\,R(y,y)\) không phải một phép đổi tên an toàn?

**Gợi ý trả lời:** \(y\) vốn tự do đã bị bắt bởi lượng từ mới. Cần chọn một tên không gây xung đột, chẳng hạn \(\forall z\,R(z,y)\).

### Câu 5

Tìm \(FV\) của:

\[
(\forall x\,P(x,z))\land(\exists z\,Q(y,z)).
\]

**Gợi ý trả lời:** \(\{y,z\}\). \(z\) trong nhánh trái tự do; lượng từ \(\exists z\) ở nhánh phải không bao phủ nhánh trái.

### Câu 6

Công thức \(\forall x\,\exists y\,R(x,y)\) có biến tự do không? Có thể kết luận nó đúng chỉ từ hình thức đó không?

**Gợi ý trả lời:** Không có biến tự do. Chưa thể kết luận đúng; còn cần miền và cách diễn giải quan hệ \(R\).

### Câu 7

Trong \(\forall x\,(P(x)\land\exists x\,Q(x,y))\), lần xuất hiện của \(x\) trong \(Q\) thuộc lượng từ nào?

**Gợi ý trả lời:** Thuộc \(\exists x\) bên trong. Có thể đổi lượng từ trong thành \(\exists z\,Q(z,y)\) để làm rõ. \(y\) vẫn tự do.

Khi đọc một công thức vị từ, hãy nhìn vào từng lần xuất hiện của biến và phạm vi bao quanh nó. Cách đọc này cho biết đâu là tham số bên ngoài, đâu là đối tượng do lượng từ điều khiển và những phép biến đổi nào giữ được đúng ý nghĩa.