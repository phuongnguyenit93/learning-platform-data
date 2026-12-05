# Biến tự do, biến bị ràng buộc và phạm vi lượng từ

Logic vị từ mở rộng logic mệnh đề bằng cách nói về đối tượng trong một miền xác định, thuộc tính của đối tượng và quan hệ giữa chúng. Để đọc một công thức vị từ chính xác, cần biết mỗi biến đang đại diện cho đối tượng nào, biến đó có được lượng từ ràng buộc hay không, và lượng từ tác động đến phần công thức nào. Ba khái niệm **biến tự do**, **biến bị ràng buộc** và **phạm vi lượng từ** quyết định ý nghĩa của công thức.

Đây là nền tảng để mô hình hóa các điều kiện như “mọi người dùng đang hoạt động đều có mã định danh”, “tồn tại một đường đi giữa hai đỉnh” hoặc “mỗi tác vụ phụ thuộc vào một tác vụ đã hoàn tất”. Trong module COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS, việc đọc đúng phạm vi biến giúp người học viết đặc tả rõ ràng và lập luận chính xác về dữ liệu, quan hệ và thuật toán.

## 1. Biến, vị từ và lượng từ

Trong logic vị từ, biến như \(x,y,z\) đại diện cho các phần tử của một **miền xác định** (domain of discourse). Miền xác định cho biết ta đang xét những đối tượng nào: số nguyên, người dùng, nút của đồ thị, tác vụ hoặc một tập đối tượng khác.

Một **vị từ** biểu diễn thuộc tính hoặc quan hệ có thể đúng hoặc sai tùy đối tượng được đưa vào. Ví dụ:

- \(Even(x)\): \(x\) là số chẵn.
- \(Active(u)\): người dùng \(u\) đang hoạt động.
- \(Connected(u,v)\): hai đỉnh \(u\) và \(v\) có kết nối.
- \(Owns(u,r)\): người dùng \(u\) sở hữu tài nguyên \(r\).

Biểu thức \(Even(x)\) chưa xác định đúng hay sai nếu chưa biết \(x\) là gì hoặc chưa có lượng từ ràng buộc \(x\). Nó là một công thức có biến tự do.

Hai lượng từ cơ bản là:

- **Lượng từ phổ quát** \(\forall x\): “với mọi \(x\)” trong miền xác định.
- **Lượng từ tồn tại** \(\exists x\): “tồn tại ít nhất một \(x\)” trong miền xác định.

Ví dụ:

\[
\forall x\; Even(x)
\]

nói rằng mọi phần tử trong miền đều chẵn; còn:

\[
\exists x\; Even(x)
\]

nói rằng có ít nhất một phần tử trong miền là số chẵn.

Lượng từ luôn đi cùng một biến và một công thức mà nó tác động lên. Vì vậy, khi đọc biểu thức có nhiều lượng từ hoặc nhiều cặp ngoặc, ta phải xác định phạm vi của từng lượng từ trước khi diễn giải nội dung.

## 2. Phạm vi của lượng từ

**Phạm vi** (scope) của một lượng từ là công thức mà lượng từ đó áp dụng. Trong ký hiệu \(\forall x\,\varphi\) hoặc \(\exists x\,\varphi\), lượng từ ràng buộc các lần xuất hiện tự do của biến \(x\) bên trong công thức \(\varphi\), trừ những lần xuất hiện đã được một lượng từ lồng bên trong cùng biến ràng buộc.

Thông thường, dấu ngoặc được dùng để làm rõ phạm vi:

\[
\forall x\;(P(x)\rightarrow Q(x))
\]

Ở đây, phạm vi của \(\forall x\) là toàn bộ công thức trong ngoặc:

\[
P(x)\rightarrow Q(x)
\]

Do đó, cả hai lần xuất hiện của \(x\) trong \(P(x)\) và \(Q(x)\) đều bị ràng buộc bởi \(\forall x\).

Nếu viết:

\[
(\forall x\;P(x))\rightarrow Q(x)
\]

thì phạm vi của \(\forall x\) chỉ là \(P(x)\). Lần xuất hiện của \(x\) trong \(Q(x)\) nằm ngoài phạm vi lượng từ, nên vẫn là biến tự do. Hai biểu thức có thể trông gần giống nhau nhưng cấu trúc và ý nghĩa khác nhau.

### 2.1. Phạm vi trong công thức có nhiều phép nối

Xét công thức:

\[
\forall x\;(P(x)\land R(x,y))
\]

Phạm vi của \(\forall x\) là toàn bộ phần \(P(x)\land R(x,y)\). Lượng từ ràng buộc các lần xuất hiện của \(x\), nhưng không ràng buộc \(y\). Vì vậy:

- \(x\) là biến bị ràng buộc.
- \(y\) là biến tự do.

Nếu chuyển lượng từ vào chỉ một vế:

\[
(\forall x\;P(x))\land R(x,y)
\]

thì \(x\) chỉ xuất hiện trong phạm vi lượng từ ở \(P(x)\); còn \(y\) vẫn tự do trong \(R(x,y)\). Nếu vế phải chứa \(x\), lần xuất hiện đó cũng tự do vì nó nằm ngoài phạm vi của \(\forall x\).

Để tránh hiểu nhầm, nên đặt ngoặc rõ ràng thay vì dựa vào xuống dòng hoặc khoảng trắng.

### 2.2. Phạm vi của lượng từ lồng nhau

Một công thức có thể chứa nhiều lượng từ:

\[
\forall x\;\exists y\;R(x,y)
\]

Theo cấu trúc thông thường, \(\forall x\) có phạm vi là toàn bộ công thức \(\exists y\,R(x,y)\), còn \(\exists y\) có phạm vi là \(R(x,y)\). Cả \(x\) và \(y\) đều bị ràng buộc.

Ví dụ, nếu \(R(x,y)\) có nghĩa là “người dùng \(x\) có quyền truy cập tài nguyên \(y\)”, công thức:

\[
\forall x\;\exists y\;R(x,y)
\]

nói rằng mỗi người dùng đều có ít nhất một tài nguyên mà họ có quyền truy cập. Tài nguyên được chọn có thể khác nhau tùy người dùng.

Để đọc công thức lồng nhau, hãy đi từ lượng từ ngoài vào trong:

1. Chọn một phần tử bất kỳ cho \(x\).
2. Với phần tử \(x\) đó, cần tìm ít nhất một phần tử \(y\).
3. Kiểm tra quan hệ \(R(x,y)\) với cặp phần tử đã chọn.

Thứ tự này là một phần quan trọng của ý nghĩa logic.

## 3. Biến tự do và biến bị ràng buộc

Một **lần xuất hiện của biến** là tự do nếu nó không nằm trong phạm vi của lượng từ ràng buộc biến đó. Một lần xuất hiện là bị ràng buộc nếu nó được một lượng từ tương ứng ràng buộc.

Cần phân biệt hai cách nói:

- **Tên biến** có thể xuất hiện ở cả vị trí tự do và vị trí bị ràng buộc trong cùng một công thức.
- **Lần xuất hiện của biến** mới là đối tượng được phân loại chính xác là tự do hay bị ràng buộc.

Ví dụ:

\[
P(x)\land\exists x\;Q(x)
\]

Trong công thức này:

- Lần xuất hiện của \(x\) trong \(P(x)\) là tự do.
- Lần xuất hiện của \(x\) trong \(Q(x)\) bị ràng buộc bởi \(\exists x\).
- Tên \(x\) vừa xuất hiện tự do vừa xuất hiện bị ràng buộc.

Vì vậy, nói “biến \(x\) là biến bị ràng buộc” đôi khi chưa đủ chính xác nếu cùng tên biến có nhiều lần xuất hiện. Cách diễn đạt rõ hơn là chỉ ra lần xuất hiện nào được lượng từ nào ràng buộc.

### 3.1. Ví dụ phân tích biến

Xét:

\[
\varphi(x)=P(x)\land\exists y\;R(x,y)
\]

Ta phân tích từng lần xuất hiện:

| Vị trí | Biến | Trạng thái | Lý do |
|---|---|---|---|
| \(P(x)\) | \(x\) | Tự do | Không có lượng từ \(\forall x\) hoặc \(\exists x\) bao quanh |
| \(R(x,y)\) | \(x\) | Tự do | Lượng từ trong công thức là \(\exists y\), không ràng buộc \(x\) |
| \(R(x,y)\) | \(y\) | Bị ràng buộc | Nằm trong phạm vi của \(\exists y\) |

Do đó, tập biến tự do của công thức là:

\[
FV(\varphi)=\{x\}
\]

Ký hiệu \(FV(\varphi)\) (free variables) là tập các biến có ít nhất một lần xuất hiện tự do trong công thức \(\varphi\).

### 3.2. Ví dụ có cả hai loại lần xuất hiện của cùng tên biến

Xét công thức đã đặt ngoặc rõ ràng:

\[
\psi=(\forall x\;P(x))\land Q(x)
\]

Ở đây, \(x\) trong \(P(x)\) bị ràng buộc, còn \(x\) trong \(Q(x)\) tự do. Việc đặt ngoặc làm rõ rằng phạm vi của lượng từ chỉ là \(P(x)\).

Nếu muốn cả hai lần xuất hiện bị ràng buộc, phải viết:

\[
\forall x\;(P(x)\land Q(x))
\]

Hai công thức không tương đương nói chung. Trong công thức thứ nhất, \(Q(x)\) phụ thuộc vào một giá trị \(x\) được cung cấp từ bên ngoài; trong công thức thứ hai, cả \(P\) và \(Q\) đều phải đúng với mọi phần tử của miền.

## 4. Xác định tập biến tự do bằng quy tắc đệ quy

Có thể xác định tập biến tự do của một công thức theo cấu trúc cú pháp. Với \(FV(\varphi)\) là tập biến tự do của \(\varphi\), các quy tắc cơ bản là:

### 4.1. Công thức nguyên tử

Với vị từ nguyên tử \(P(t_1,\ldots,t_n)\), các biến tự do là tất cả biến xuất hiện trong các hạng tử \(t_1,\ldots,t_n\).

Ví dụ:

\[
P(x,f(y),a)
\]

có tập biến tự do là \(\{x,y\}\), giả sử \(a\) là hằng và \(f\) là ký hiệu hàm. Hằng không phải biến.

### 4.2. Phủ định

Phủ định không tạo hoặc loại bỏ ràng buộc biến:

\[
FV(\neg\varphi)=FV(\varphi)
\]

Ví dụ, nếu \(FV(\varphi)=\{x,y\}\), thì \(FV(\neg\varphi)\) cũng bằng \(\{x,y\}\).

### 4.3. Các phép nối logic

Với hai công thức \(\varphi\) và \(\theta\):

\[
FV(\varphi\land\theta)=FV(\varphi)\cup FV(\theta)
\]

Tương tự:

\[
FV(\varphi\lor\theta)=FV(\varphi)\cup FV(\theta)
\]

\[
FV(\varphi\rightarrow\theta)=FV(\varphi)\cup FV(\theta)
\]

\[
FV(\varphi\leftrightarrow\theta)=FV(\varphi)\cup FV(\theta)
\]

Các phép nối chỉ kết hợp công thức; chúng không tự ràng buộc biến.

### 4.4. Lượng từ

Khi thêm lượng từ cho biến \(x\), ta loại \(x\) khỏi tập biến tự do của công thức nằm trong phạm vi:

\[
FV(\forall x\;\varphi)=FV(\varphi)\setminus\{x\}
\]

\[
FV(\exists x\;\varphi)=FV(\varphi)\setminus\{x\}
\]

Ví dụ, nếu:

\[
FV(P(x,y)\land Q(z))=\{x,y,z\}
\]

thì:

\[
FV(\forall x\;(P(x,y)\land Q(z)))=\{y,z\}
\]

và:

\[
FV(\exists z\;(P(x,y)\land Q(z)))=\{x,y\}
\]

Quy tắc đệ quy giúp phân tích công thức dài mà không cần đoán theo ý nghĩa câu văn. Chỉ cần xác định cấu trúc và lần lượt áp dụng từng quy tắc.

## 5. Công thức mở và công thức đóng

Một công thức được gọi là **đóng** (closed formula, hay câu trong logic vị từ) nếu không có biến tự do:

\[
FV(\varphi)=\varnothing
\]

Một công thức có ít nhất một biến tự do được gọi là **mở** (open formula).

Ví dụ:

- \(P(x)\) là công thức mở, vì \(FV(P(x))=\{x\}\).
- \(\forall x\;P(x)\) là công thức đóng, vì \(FV(\forall x\,P(x))=\varnothing\).
- \(\exists y\;R(x,y)\) là công thức mở, vì \(FV(\exists y\,R(x,y))=\{x\}\).
- \(\forall x\;\exists y\;R(x,y)\) là công thức đóng, vì cả \(x\) và \(y\) đều bị ràng buộc.

Công thức mở có thể được hiểu là một điều kiện phụ thuộc vào giá trị được gán cho các biến tự do. Công thức đóng có giá trị chân lý xác định theo miền và cách diễn giải các ký hiệu, không phụ thuộc vào cách gán giá trị cho biến tự do vì nó không có biến tự do.

Trong ngữ nghĩa hình thức, một phép gán biến ánh xạ mỗi biến vào một phần tử của miền xác định. Với công thức mở \(P(x)\), kết quả đúng hay sai có thể thay đổi khi thay giá trị được gán cho \(x\). Với công thức đóng, thay đổi phép gán biến không làm thay đổi giá trị chân lý của công thức.

### 5.1. Từ công thức mở thành công thức đóng

Có thể ràng buộc các biến tự do bằng lượng từ để tạo câu đóng. Ví dụ:

\[
P(x,y)
\]

có hai biến tự do. Ta có thể tạo các công thức đóng khác nhau:

\[
\forall x\;\forall y\;P(x,y)
\]

hoặc:

\[
\exists x\;\exists y\;P(x,y)
\]

hoặc:

\[
\forall x\;\exists y\;P(x,y)
\]

Các công thức này đều không còn biến tự do, nhưng ý nghĩa khác nhau vì cách lượng hóa khác nhau. Việc thêm lượng từ không chỉ là thao tác hình thức; nó thay đổi điều kiện mà ta đang khẳng định.

## 6. Lượng từ lồng nhau và sự khác biệt về phạm vi

Thứ tự lượng từ có thể làm thay đổi ý nghĩa đáng kể. Xét hai công thức:

\[
\forall x\;\exists y\;R(x,y)
\]

và:

\[
\exists y\;\forall x\;R(x,y)
\]

Cả hai đều có tập biến tự do rỗng, nhưng chúng không tương đương nói chung.

Giả sử biến \(x\) chạy trên miền người học, biến \(y\) chạy trên miền khóa học, và \(R(x,y)\) nghĩa là “người học \(x\) hoàn thành khóa học \(y\)”:

- \(\forall x\exists y\,R(x,y)\): mỗi người học hoàn thành ít nhất một khóa học; khóa học có thể khác nhau theo từng người.
- \(\exists y\forall x\,R(x,y)\): có một khóa học mà tất cả người học đều hoàn thành.

Công thức thứ hai mạnh hơn công thức thứ nhất. Nếu tồn tại một khóa học mà mọi người đều hoàn thành, thì mỗi người chắc chắn hoàn thành ít nhất một khóa học. Chiều ngược lại không nhất thiết đúng.

Có thể minh họa bằng một miền gồm hai người học \(A,B\) và hai khóa học \(C_1,C_2\):

| Người học | Khóa học đã hoàn thành |
|---|---|
| \(A\) | \(C_1\) |
| \(B\) | \(C_2\) |

Trong ví dụ này, mỗi người có một khóa học đã hoàn thành, nên \(\forall x\exists y\,R(x,y)\) đúng. Nhưng không có khóa học nào được cả hai người hoàn thành, nên \(\exists y\forall x\,R(x,y)\) sai.

### 6.1. Lượng từ cùng loại

Với cùng miền xác định, hai lượng từ phổ quát có thể đổi thứ tự:

\[
\forall x\forall y\;R(x,y)
\equiv
\forall y\forall x\;R(x,y)
\]

Tương tự, hai lượng từ tồn tại có thể đổi thứ tự:

\[
\exists x\exists y\;R(x,y)
\equiv
\exists y\exists x\;R(x,y)
\]

Nhưng không được suy ra rằng có thể tùy ý đổi thứ tự giữa \(\forall\) và \(\exists\). Ví dụ vừa xét cho thấy:

\[
\forall x\exists y\;R(x,y)
\not\equiv
\exists y\forall x\;R(x,y)
\]

Việc đổi thứ tự chỉ an toàn khi có cơ sở logic phù hợp, không phải vì tên biến có thể đổi cho đẹp.

## 7. Đổi tên biến bị ràng buộc và tránh bắt giữ biến

Tên của biến bị ràng buộc thường không quyết định ý nghĩa của công thức. Ta có thể đổi tên biến bị ràng buộc nếu thay đổi nhất quán tất cả lần xuất hiện do lượng từ đó ràng buộc và không làm một biến tự do bị bắt giữ.

Ví dụ:

\[
\forall x\;P(x)
\]

có thể đổi thành:

\[
\forall z\;P(z)
\]

Hai công thức tương đương vì \(x\) và \(z\) chỉ là tên biến dùng để duyệt qua cùng miền. Việc đổi tên này gọi là đổi tên biến bị ràng buộc (alpha-renaming).

Tuy nhiên, đổi tên không cẩn thận có thể làm thay đổi ý nghĩa. Xét:

\[
\forall x\;\exists y\;R(x,y)
\]

Nếu đổi tên biến \(x\) thành \(y\) mà không đổi tên biến \(y\) bên trong, ta có thể tạo ra:

\[
\forall y\;\exists y\;R(y,y)
\]

Công thức mới đã dùng cùng tên \(y\) cho hai lượng từ lồng nhau; lượng từ bên trong che khuất lượng từ bên ngoài trong phạm vi của nó. Đây không phải là phép đổi tên đúng để giữ nguyên cấu trúc ban đầu. Có thể đổi \(x\) thành \(z\) để được:

\[
\forall z\;\exists y\;R(z,y)
\]

### 7.1. Bắt giữ biến tự do

**Bắt giữ biến** (variable capture) xảy ra khi một thao tác đổi tên hoặc thay thế khiến một lần xuất hiện vốn tự do trở thành bị ràng buộc ngoài ý muốn.

Xét công thức:

\[
\varphi(x)=\exists y\;R(x,y)
\]

Trong công thức này, \(x\) tự do còn \(y\) bị ràng buộc. Nếu ta thay \(x\) bằng biến \(y\) một cách máy móc, ta nhận được:

\[
\exists y\;R(y,y)
\]

Lần xuất hiện \(y\) được đưa vào từ phép thay thế đã bị lượng từ \(\exists y\) bắt giữ. Kết quả không còn giữ ý nghĩa “có một \(y\) sao cho \(R(x,y)\)” với \(x\) được cung cấp từ bên ngoài.

Cách đúng là đổi tên biến bị ràng buộc trước, rồi mới thay thế:

\[
\exists z\;R(x,z)
\]

Thay \(x\) bằng \(y\):

\[
\exists z\;R(y,z)
\]

Lần xuất hiện \(y\) vẫn tự do, còn \(z\) bị ràng buộc. Đây là thay thế tránh bắt giữ (capture-avoiding substitution).

Khi thao tác với công thức hình thức, luôn kiểm tra xem biến được thay vào có trùng tên với biến bị ràng buộc trong phạm vi hay không. Nếu có, hãy đổi tên biến bị ràng buộc trước bằng một tên mới chưa xuất hiện trong công thức.

## 8. Ví dụ trong mô hình hóa khoa học máy tính

### 8.1. Mỗi người dùng đang hoạt động có ít nhất một vai trò

Gọi:

- \(User(u)\): \(u\) là người dùng.
- \(Active(u)\): \(u\) đang hoạt động.
- \(Role(r)\): \(r\) là một vai trò.
- \(HasRole(u,r)\): người dùng \(u\) có vai trò \(r\).

Có thể mô tả yêu cầu:

\[
\forall u\;((User(u)\land Active(u))
\rightarrow
\exists r\;(Role(r)\land HasRole(u,r)))
\]

Phạm vi của \(\forall u\) là toàn bộ công thức phía sau. Phạm vi của \(\exists r\) là phần \(Role(r)\land HasRole(u,r)\). Vì vậy, cả \(u\) và \(r\) đều bị ràng buộc, và tập biến tự do của công thức là rỗng.

Diễn giải theo thứ tự:

1. Xét mọi đối tượng \(u\).
2. Nếu \(u\) là người dùng đang hoạt động, phải tồn tại một đối tượng \(r\).
3. Đối tượng \(r\) phải là vai trò và phải được gán cho \(u\).

Nếu đặt \(\exists r\) ra ngoài \(\forall u\), ý nghĩa sẽ chuyển thành “có một vai trò tồn tại để mọi người dùng đang hoạt động đều có vai trò đó”, một yêu cầu khác.

### 8.2. Mọi đỉnh có thể đi đến chính nó

Trong một đồ thị có hướng, gọi \(Reachable(u,v)\) là quan hệ “có đường đi từ \(u\) đến \(v\)”. Tính chất mọi đỉnh đi đến chính nó có thể viết:

\[
\forall v\;(Vertex(v)\rightarrow Reachable(v,v))
\]

Biến \(v\) bị ràng buộc trong toàn bộ công thức. Đây là một mệnh đề đóng. Ở đây, ta giả sử định nghĩa đường đi cho phép đường đi độ dài 0 từ một đỉnh đến chính nó; nếu quy ước của bài toán không cho phép đường đi độ dài 0, cần đặc tả tính chất phản xạ này riêng. Nếu muốn diễn tả tính chất cho một đỉnh cụ thể \(s\), ta có thể viết:

\[
Vertex(s)\rightarrow Reachable(s,s)
\]

Ở biểu thức thứ hai, \(s\) là biến tự do nếu chưa được một lượng từ bên ngoài ràng buộc; công thức đúng hay sai phụ thuộc vào phần tử được gán cho \(s\).

### 8.3. Một tác vụ chỉ bắt đầu khi mọi phụ thuộc đã hoàn tất

Gọi \(DependsOn(t,d)\) nghĩa là tác vụ \(t\) phụ thuộc vào tác vụ \(d\), và \(Done(d)\) nghĩa là \(d\) đã hoàn tất. Điều kiện cho một tác vụ \(t\) là:

\[
\forall d\;(DependsOn(t,d)\rightarrow Done(d))
\]

Trong biểu thức này, \(d\) bị ràng buộc bởi \(\forall d\), còn \(t\) tự do. Công thức mở mô tả một điều kiện áp dụng cho tác vụ \(t\) đang được xét. Để phát biểu điều kiện này đúng với mọi tác vụ, có thể thêm lượng từ ngoài:

\[
\forall t\;\forall d\;(DependsOn(t,d)\rightarrow Done(d))
\]

Khi đó, cả \(t\) và \(d\) đều bị ràng buộc và công thức trở thành đóng.

## 9. Quy trình đọc và kiểm tra biến trong công thức

Khi gặp công thức vị từ, hãy thực hiện theo thứ tự sau:

1. **Xác định miền xác định:** biến đang chạy qua tập số, người dùng, đỉnh đồ thị hay đối tượng nào?
2. **Tìm từng lượng từ:** ghi lại \(\forall x\) và \(\exists x\), cùng vị trí bắt đầu và kết thúc phạm vi.
3. **Đánh dấu ngoặc:** xác định chính xác công thức con mà mỗi lượng từ tác động lên.
4. **Theo dõi từng lần xuất hiện:** lần xuất hiện nào được lượng từ gần nhất cùng tên ràng buộc, lần xuất hiện nào còn tự do?
5. **Tính tập biến tự do:** áp dụng quy tắc đệ quy cho phủ định, phép nối và lượng từ.
6. **Phân loại công thức:** nếu tập biến tự do rỗng thì công thức đóng; nếu không thì công thức mở.
7. **Kiểm tra thứ tự lượng từ:** đặc biệt khi \(\forall\) và \(\exists\) lồng nhau, hãy diễn giải bằng lời để xem đối tượng được chọn có phụ thuộc vào biến bên ngoài hay không.
8. **Kiểm tra đổi tên hoặc thay thế:** bảo đảm không làm thay đổi phạm vi và không bắt giữ biến tự do.

Một cách hữu ích là viết lại công thức với ngoặc đầy đủ và ghi chú cạnh từng lượng từ. Ví dụ:

\[
\forall x\;(\,P(x)\rightarrow
\exists y\;(\,Q(x,y)\land R(y,z)\,)\,)
\]

- \(\forall x\) bao trùm toàn bộ mệnh đề kéo theo.
- \(\exists y\) bao trùm \(Q(x,y)\land R(y,z)\).
- \(x\) bị ràng buộc bởi \(\forall x\).
- \(y\) bị ràng buộc bởi \(\exists y\).
- \(z\) tự do vì không có lượng từ \(\forall z\) hoặc \(\exists z\) bao quanh.

Do đó:

\[
FV(\varphi)=\{z\}
\]

## Kết luận

Phạm vi lượng từ xác định phần công thức mà một lượng từ tác động lên. Một lần xuất hiện của biến là bị ràng buộc nếu nằm trong phạm vi của lượng từ cùng tên và không bị một lượng từ lồng bên trong che khuất; nếu không, lần xuất hiện đó là tự do. Tập biến tự do cho biết công thức còn phụ thuộc vào những giá trị nào được gán từ bên ngoài.

Công thức đóng không có biến tự do, còn công thức mở có ít nhất một biến tự do. Thứ tự và phạm vi của các lượng từ ảnh hưởng trực tiếp đến ý nghĩa, đặc biệt khi \(\forall\) và \(\exists\) lồng nhau. Đổi tên biến bị ràng buộc và thay thế biến cần được thực hiện cẩn thận để tránh bắt giữ biến tự do. Nắm vững các quy tắc này giúp diễn đạt chính xác ràng buộc dữ liệu, quan hệ và điều kiện đúng đắn trong khoa học máy tính.
