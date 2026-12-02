# Tập rỗng, tập vũ trụ, tập con và tập con thực sự

Khi mô hình hóa một hệ thống, ta thường xét một tập đối tượng chung và những nhóm nằm trong đó: tất cả người dùng, người dùng đang hoạt động, người dùng có quyền quản trị. Để diễn đạt chính xác quan hệ giữa các nhóm, cần phân biệt phần tử thuộc tập, tập con của tập khác và trường hợp một nhóm không có phần tử nào.

Bài học thuộc chương **Tập hợp**, trong nền tảng toán học cho khoa học máy tính. Mục tiêu là hiểu tập rỗng, xác định tập vũ trụ theo ngữ cảnh, sử dụng đúng ký hiệu tập con và tập con thực sự, đồng thời lập luận bằng định nghĩa và phản ví dụ.

## 1. Nhắc lại: phần tử và tập hợp

Một tập hợp được xác định bởi các phần tử của nó. Ký hiệu:

\[
x\in A
\]

nghĩa là \(x\) là phần tử của \(A\), còn:

\[
x\notin A
\]

nghĩa là \(x\) không là phần tử của \(A\).

Ví dụ:

\[
A=\{1,2,3\}.
\]

Ta có \(2\in A\), \(5\notin A\).

Thứ tự liệt kê và việc viết lặp lại không tạo phần tử mới:

\[
\{1,2,3\}=\{3,2,1\}=\{1,1,2,3\}.
\]

Tập hợp khác với một danh sách có thứ tự hoặc một đa tập có đếm số lần xuất hiện. Khi so sánh các tập, ta quan tâm phần tử nào có mặt, không quan tâm vị trí hoặc số lần được viết.

## 2. Tập rỗng

### 2.1. Định nghĩa và ký hiệu

**Tập rỗng** là tập không có phần tử nào, ký hiệu:

\[
\varnothing
\qquad\text{hoặc}\qquad
\{\}.
\]

Đặc trưng của nó là:

\[
\forall x,\quad x\notin\varnothing.
\]

Số phần tử của tập rỗng bằng \(0\):

\[
|\varnothing|=0.
\]

Ví dụ:

\[
E=\{n\in\mathbb N\mid n<0\}=\varnothing,
\]

với quy ước \(\mathbb N=\{0,1,2,\ldots\}\).

Tập các bản ghi thỏa một điều kiện tìm kiếm cũng có thể rỗng khi không có bản ghi phù hợp.

### 2.2. Tập rỗng là duy nhất

Nếu hai tập đều không có phần tử, chúng có cùng các phần tử: không có phần tử nào thuộc riêng một trong hai tập. Theo tiêu chuẩn bằng nhau của tập hợp, chúng là cùng một tập.

Những cách mô tả khác nhau có thể tạo ra cùng tập rỗng. Ví dụ:

\[
\{n\in\mathbb N\mid n<0\}
=
\{n\in\mathbb Z\mid 0<n<1\}
=\varnothing.
\]

Miền của điều kiện rất quan trọng. Nếu thay \(\mathbb Z\) bằng \(\mathbb R\) trong tập thứ hai, tập không còn rỗng vì có những số thực nằm giữa \(0\) và \(1\).

### 2.3. Tập không có dữ liệu khác với dữ liệu chưa biết

Một kết quả tìm kiếm rỗng nói rằng không có phần tử đáp ứng điều kiện trong miền đã kiểm tra. Nó không tự có nghĩa phép tìm kiếm thất bại, nguồn dữ liệu không tồn tại hoặc kết quả chưa được tính.

Khi thiết kế kiểu dữ liệu hay hợp đồng hàm, cần diễn đạt riêng tình huống “có một tập kết quả và tập ấy rỗng” với tình huống “chưa có kết quả”. Toán học của tập rỗng mô tả trường hợp đầu tiên.

## 3. Tập rỗng và tập chứa tập rỗng

Hai tập sau khác nhau:

\[
\varnothing
\qquad\text{và}\qquad
\{\varnothing\}.
\]

- \(\varnothing\) không có phần tử.
- \(\{\varnothing\}\) có đúng một phần tử; phần tử ấy là tập rỗng.

Vì vậy:

\[
|\varnothing|=0,
\qquad
|\{\varnothing\}|=1.
\]

Ta có:

\[
\varnothing\in\{\varnothing\},
\]

nhưng:

\[
\varnothing\notin\varnothing.
\]

Một tập có thể chứa những tập khác làm phần tử. Dấu ngoặc nhọn bên ngoài làm thay đổi cấp độ đối tượng đang xét.

Tương tự:

\[
\{0\}\ne\varnothing.
\]

Tập \(\{0\}\) có một phần tử là số \(0\); số \(0\) không phải “không có phần tử”.

## 4. Tập vũ trụ phụ thuộc vào bài toán

**Tập vũ trụ**, thường ký hiệu \(U\), là tập các đối tượng đang được xem xét trong một ngữ cảnh.

Ví dụ:

| Ngữ cảnh | Một lựa chọn tập vũ trụ |
|---|---|
| Phân quyền trong một hệ thống | Tất cả người dùng của hệ thống |
| Phân loại số nguyên | \(\mathbb Z\) |
| Xét chữ số thập phân | \(\{0,1,\ldots,9\}\) |
| Xử lý một tập bản ghi | Các bản ghi thuộc nguồn dữ liệu đang xét |

Nếu các tập \(A,B\) trong bài là các nhóm lấy từ \(U\), ta có:

\[
A\subseteq U,
\qquad B\subseteq U.
\]

Tập vũ trụ ở đây không phải một tập tuyệt đối chứa mọi tập hợp có thể có. Nó là miền được chọn rõ cho bài toán.

### 4.1. Vì sao phải nêu U?

Một phát biểu như “những đối tượng không thuộc \(A\)” cần biết đang xét những đối tượng nào. Khi \(A\subseteq U\), phần bù của \(A\) trong \(U\) là:

\[
U\setminus A=\{x\in U\mid x\notin A\}.
\]

Với:

\[
A=\{1,2\},
\quad U_1=\{1,2,3\},
\quad U_2=\{1,2,3,4,5\},
\]

ta có:

\[
U_1\setminus A=\{3\},
\qquad
U_2\setminus A=\{3,4,5\}.
\]

Cùng tập \(A\), khác tập vũ trụ, phần bù có thể khác. Vì vậy, không nên bỏ qua miền ngữ cảnh khi mô hình hóa điều kiện phủ định.

## 5. Tập con

### 5.1. Định nghĩa

Tập \(A\) là **tập con** của \(B\), ký hiệu:

\[
A\subseteq B,
\]

khi mọi phần tử của \(A\) đều là phần tử của \(B\):

\[
A\subseteq B
\iff
\forall x,\quad x\in A\to x\in B.
\]

Cũng có thể đọc là “\(B\) chứa \(A\)” hoặc viết \(B\supseteq A\).

Ví dụ:

\[
\{1,2\}\subseteq\{1,2,3\}.
\]

Điều kiện không yêu cầu mọi phần tử của \(B\) phải thuộc \(A\). Các phần tử thêm của \(B\) được phép tồn tại.

### 5.2. Tập con cho phép hai tập bằng nhau

Ta luôn có:

\[
A\subseteq A.
\]

Do đó, từ \(A\subseteq B\), không được tự suy ra \(A\ne B\).

Chẳng hạn:

\[
\{1,2\}\subseteq\{2,1\},
\]

và hai tập này thực ra bằng nhau.

### 5.3. Cách bác bỏ một quan hệ tập con

Phủ định của định nghĩa là:

\[
A\nsubseteq B
\iff
\exists x,\quad x\in A\land x\notin B.
\]

Chỉ cần một phần tử của \(A\) thiếu trong \(B\).

Ví dụ:

\[
A=\{1,4\},\qquad B=\{1,2,3\}.
\]

Vì \(4\in A\) và \(4\notin B\), suy ra \(A\nsubseteq B\).

Hướng của phản ví dụ phải đúng. Một phần tử thuộc \(B\) mà không thuộc \(A\) không bác bỏ \(A\subseteq B\).

## 6. Vì sao tập rỗng là tập con của mọi tập?

Với mọi tập \(A\):

\[
\boxed{\varnothing\subseteq A.}
\]

Theo định nghĩa, cần chứng minh:

\[
\forall x,\quad x\in\varnothing\to x\in A.
\]

Không có \(x\) nào thuộc \(\varnothing\), nên không có phần tử của tập bên trái làm điều kiện thất bại. Đây là một trường hợp chân lý rỗng.

Có thể nhìn qua phản ví dụ: muốn bác bỏ \(\varnothing\subseteq A\), phải tìm một phần tử thuộc \(\varnothing\) nhưng không thuộc \(A\), điều không thể có.

Đặc biệt:

\[
\varnothing\subseteq\varnothing.
\]

### 6.1. Thuộc và là tập con là hai quan hệ khác nhau

Từ \(\varnothing\subseteq A\), không được suy ra \(\varnothing\in A\).

Ví dụ, với \(A=\{1,2\}\):

\[
\varnothing\subseteq A
\]

đúng, nhưng:

\[
\varnothing\in A
\]

sai, vì hai phần tử của \(A\) chỉ là \(1\) và \(2\).

Tập rỗng là tập con của mọi tập; nó chỉ là phần tử của những tập thực sự liệt kê hoặc xác định nó là một phần tử.

## 7. Tập con thực sự

### 7.1. Định nghĩa

\(A\) là **tập con thực sự** của \(B\) khi \(A\) là tập con của \(B\) và hai tập khác nhau:

\[
A\subsetneq B
\iff
A\subseteq B\land A\ne B.
\]

Một cách diễn đạt tương đương:

\[
A\subsetneq B
\iff
A\subseteq B
\land
\exists x,\quad x\in B\land x\notin A.
\]

Nói cách khác, \(B\) có ít nhất một phần tử thêm ngoài những phần tử của \(A\).

Ví dụ:

\[
\{1,2\}\subsetneq\{1,2,3\},
\]

vì có bao hàm và phần tử \(3\) thuộc tập bên phải nhưng không thuộc tập bên trái.

### 7.2. Những quan hệ không phải tập con thực sự

- \(A\subsetneq A\) luôn sai.
- Hai tập khác nhau chưa chắc có quan hệ tập con.
- Có ít phần tử hơn chưa đủ kết luận là tập con.

Ví dụ, \(A=\{1\}\), \(B=\{2,3\}\) có \(|A|<|B|\), nhưng \(A\nsubseteq B\) vì \(1\notin B\).

### 7.3. Ký hiệu cần thống nhất

Một số tài liệu dùng \(\subset\) cho tập con, một số tài liệu dùng nó cho tập con thực sự. Để tránh nhập nhằng, bài học dùng:

- \(\subseteq\): tập con, cho phép bằng nhau.
- \(\subsetneq\): tập con thực sự, không cho phép bằng nhau.

Khi đọc tài liệu khác, cần kiểm tra quy ước ký hiệu trước khi suy luận.

## 8. Các trường hợp rỗng của tập con thực sự

Với một tập \(A\):

\[
\varnothing\subsetneq A
\iff
A\ne\varnothing.
\]

Lý do: quan hệ \(\varnothing\subseteq A\) luôn đúng, nên chỉ còn yêu cầu hai tập khác nhau.

Ví dụ:

\[
\varnothing\subsetneq\{0\}
\]

đúng, nhưng:

\[
\varnothing\subsetneq\varnothing
\]

sai.

Ngoài ra:

\[
A\subseteq\varnothing
\iff
A=\varnothing.
\]

Nếu \(A\) có một phần tử, phần tử đó không thể thuộc tập rỗng, nên bao hàm thất bại. Vì thế, không có tập nào là tập con thực sự của \(\varnothing\).

## 9. Phân biệt phần tử với tập con trong tập lồng nhau

Ký hiệu \(\in\) so sánh một đối tượng với các phần tử của tập. Ký hiệu \(\subseteq\) so sánh phần tử của hai tập.

Với \(A=\{1,2\}\):

\[
1\in A,
\qquad
\{1\}\subseteq A.
\]

Đây là hai phát biểu khác nhau. Tập \(\{1\}\) không phải là phần tử được liệt kê của \(A\).

Trong một ví dụ riêng cho phép phần tử là tập, xét:

\[
B=\{\varnothing,\{1\}\}.
\]

Tập \(B\) có hai phần tử: tập rỗng và tập \(\{1\}\).

| Phát biểu | Giá trị | Lý do |
|---|---|---|
| \(\varnothing\in B\) | Đúng | Được liệt kê là một phần tử |
| \(\varnothing\subseteq B\) | Đúng | Tập rỗng là tập con của mọi tập |
| \(\{\varnothing\}\subseteq B\) | Đúng | Phần tử duy nhất là \(\varnothing\), thuộc \(B\) |
| \(\{\varnothing\}\in B\) | Sai | Không phải một trong hai phần tử của \(B\) |
| \(\{1\}\in B\) | Đúng | Được liệt kê là một phần tử |
| \(\{1\}\subseteq B\) | Sai | \(1\notin B\) |
| \(1\in B\) | Sai | Phần tử là \(\{1\}\), không phải \(1\) |

Một quy tắc thực hành: khi kiểm tra \(X\subseteq B\), mở tập \(X\) để xem từng phần tử của nó có thuộc \(B\) không. Khi kiểm tra \(X\in B\), giữ nguyên toàn bộ \(X\) làm một đối tượng và so với các phần tử của \(B\).

## 10. Tính chất của quan hệ tập con

### 10.1. Phản xạ

\[
A\subseteq A.
\]

Mọi phần tử của \(A\) hiển nhiên thuộc \(A\).

### 10.2. Phản đối xứng

\[
A\subseteq B
\quad\land\quad
B\subseteq A
\quad\Longrightarrow\quad
A=B.
\]

Hai bao hàm bảo đảm hai tập có cùng phần tử. Chiều ngược lại cũng đúng, nên:

\[
A=B
\iff
A\subseteq B\land B\subseteq A.
\]

Đây là cách thường dùng để chứng minh đẳng thức tập hợp.

### 10.3. Bắc cầu

\[
A\subseteq B
\quad\land\quad
B\subseteq C
\quad\Longrightarrow\quad
A\subseteq C.
\]

**Chứng minh:** xét \(x\) tùy ý và giả sử \(x\in A\). Bao hàm thứ nhất cho \(x\in B\); bao hàm thứ hai cho \(x\in C\). Vì vậy mọi phần tử của \(A\) thuộc \(C\). \(\square\)

### 10.4. Không phải lúc nào hai tập cũng so sánh được bằng bao hàm

Với:

\[
A=\{1,2\},\qquad B=\{2,3\},
\]

cả \(A\subseteq B\) lẫn \(B\subseteq A\) đều sai. Hai tập có phần tử chung nhưng mỗi tập cũng có phần tử riêng.

Vì vậy, quan hệ tập con không xếp mọi tập thành một hàng từ nhỏ đến lớn theo bao hàm.

### 10.5. Tính chất của tập con thực sự

Quan hệ \(\subsetneq\) không phản xạ và có tính bắc cầu:

\[
A\subsetneq B\land B\subsetneq C
\Longrightarrow A\subsetneq C.
\]

Nếu \(A\subsetneq B\), không thể đồng thời \(B\subsetneq A\), vì hai chiều bao hàm sẽ ép \(A=B\), trái với tính thực sự.

## 11. Số phần tử và giới hạn của trực giác “nhỏ hơn”

Với các tập **hữu hạn**:

\[
A\subseteq B\Longrightarrow |A|\le|B|,
\]

\[
A\subsetneq B\Longrightarrow |A|<|B|.
\]

Nếu \(A\subseteq B\), \(A,B\) hữu hạn và \(|A|=|B|\), thì \(A=B\).

Nhưng chỉ biết \(|A|\le|B|\) không cho quan hệ bao hàm: phải kiểm tra các phần tử cụ thể có thuộc tập bên phải hay không.

Với tập vô hạn, không được tự chuyển “tập con thực sự” thành “có lực lượng nhỏ hơn”. Chẳng hạn:

\[
E=\{0,2,4,6,\ldots\}\subsetneq\mathbb N,
\]

nhưng phép ghép \(n\mapsto2n\) tạo một tương ứng một–một giữa \(\mathbb N\) và \(E\). Tập con thực sự vẫn có thể có cùng lực lượng với tập vô hạn chứa nó.

Ở giai đoạn này, điều cần nhớ là định nghĩa của \(\subsetneq\) dựa vào bao hàm và khác nhau, không dựa vào một phép so sánh số lượng áp dụng máy móc cho mọi tập.

## 12. Ứng dụng: mô hình hóa các nhóm người dùng

Gọi:

- \(U\): tất cả người dùng trong hệ thống.
- \(A\): người dùng đang hoạt động.
- \(R\): người dùng được giao vai trò quản trị.

Ta luôn có \(A\subseteq U\) và \(R\subseteq U\), theo cách định nghĩa các nhóm.

Nếu yêu cầu nghiệp vụ nói “mọi quản trị viên đều đang hoạt động”, ta viết:

\[
R\subseteq A.
\]

Điều này không nói mọi người đang hoạt động đều là quản trị viên. Muốn có đẳng thức hai nhóm, cần thêm \(A\subseteq R\).

Nếu cần “quản trị viên chỉ là một phần thực sự của nhóm đang hoạt động”, phải có:

\[
R\subsetneq A.
\]

Yêu cầu này bảo đảm có ít nhất một người đang hoạt động không phải quản trị viên.

Nếu \(R=\varnothing\), quan hệ \(R\subseteq A\) vẫn đúng. Vì vậy, yêu cầu “mọi quản trị viên đang hoạt động” không tự bảo đảm hệ thống có quản trị viên. Muốn có ít nhất một người trong vai trò đó, cần thêm:

\[
R\ne\varnothing.
\]

## 13. Kiểm tra tập con bằng thuật toán

Với các tập hữu hạn, một cách kiểm tra trực tiếp là:

```text
function is_subset(A, B):
    for each x in A:
        if x is not in B:
            return false
    return true
```

Thuật toán phản ánh đúng định nghĩa:

- Tìm thấy một \(x\in A\) không thuộc \(B\) thì có phản ví dụ, nên trả Sai.
- Nếu đã kiểm tra mọi phần tử của \(A\) và không có phản ví dụ, quan hệ bao hàm đúng.
- Nếu \(A\) rỗng, vòng lặp không chạy và kết quả là Đúng.

Có thể kiểm tra tập con thực sự bằng:

```text
is_proper_subset(A, B) = is_subset(A, B) and not is_subset(B, A)
```

Sau khi đã biết \(A\subseteq B\), điều kiện không bao hàm ngược loại trường hợp bằng nhau. Cách viết này bám sát định nghĩa và không nhầm số phần tử với quan hệ bao hàm.

Nếu dữ liệu đầu vào là danh sách có phần tử lặp, cần xác định đang xét tập các giá trị hay còn quan tâm số lần xuất hiện. Hai cách hiểu dẫn đến các quan hệ khác nhau.

## 14. Bài tập có lời giải

### Bài 1: Tập rỗng và tập một phần tử

Tính số phần tử của:

\[
A=\varnothing,
\qquad
B=\{\varnothing\},
\qquad
C=\{0\}.
\]

**Lời giải:** \(|A|=0\), \(|B|=1\), \(|C|=1\). Tập \(B\) có phần tử là tập rỗng; tập \(C\) có phần tử là số \(0\). Cả \(B\) lẫn \(C\) đều không rỗng.

### Bài 2: Tập con hay tập con thực sự?

Cho \(A=\{1,2\}\), \(B=\{1,2,3\}\), \(C=\{2,1\}\). Đánh giá \(A\subseteq B\), \(A\subsetneq B\), \(A\subseteq C\), \(A\subsetneq C\).

**Lời giải:** lần lượt là Đúng, Đúng, Đúng, Sai. Hai tập \(A,C\) bằng nhau vì thứ tự liệt kê không ảnh hưởng tập hợp.

### Bài 3: Phần tử và tập con

Cho \(A=\{1,2\}\). Đánh giá:

1. \(1\in A\).
2. \(\{1\}\subseteq A\).
3. \(\{1\}\in A\).
4. \(\varnothing\subseteq A\).
5. \(\varnothing\in A\).

**Lời giải:** lần lượt là Đúng, Đúng, Sai, Đúng, Sai. Cần phân biệt một đối tượng được liệt kê làm phần tử với một tập có các phần tử nằm trong \(A\).

### Bài 4: Bác bỏ bao hàm

Cho \(A=\{2,5\}\), \(B=\{1,2,3\}\). Tìm một nhân chứng cho \(A\nsubseteq B\).

**Lời giải:** \(5\in A\) nhưng \(5\notin B\). Phần tử \(1\in B\setminus A\) không phải nhân chứng đúng hướng cho quan hệ đang cần bác bỏ.

### Bài 5: Bao hàm trong tập rỗng

Chứng minh nếu \(A\subseteq\varnothing\), thì \(A=\varnothing\).

**Lời giải:** theo định nghĩa bao hàm, mọi phần tử của \(A\) phải thuộc tập rỗng. Vì tập rỗng không có phần tử, \(A\) cũng không có phần tử. Vậy \(A=\varnothing\).

### Bài 6: Có suy ra tồn tại không?

Từ \(R\subseteq A\), có suy ra \(R\ne\varnothing\) không?

**Lời giải:** không. Lấy \(R=\varnothing\), khi đó \(R\subseteq A\) đúng với mọi \(A\). Bao hàm không tự cung cấp nhân chứng thuộc tập bên trái.

### Bài 7: Xác định tập vũ trụ

Cho \(A=\{a,b\}\). Nếu \(U=\{a,b,c\}\), phần bù của \(A\) là gì? Nếu đổi thành \(U'=\{a,b,c,d\}\), kết quả có đổi không?

**Lời giải:** \(U\setminus A=\{c\}\), còn \(U'\setminus A=\{c,d\}\). Phần bù phụ thuộc tập vũ trụ.

### Bài 8: Tập lồng nhau

Cho \(B=\{\varnothing,\{1\}\}\). Vì sao \(\{1\}\in B\) đúng nhưng \(\{1\}\subseteq B\) sai?

**Lời giải:** toàn bộ tập \(\{1\}\) được liệt kê như một phần tử của \(B\), nên quan hệ thuộc đúng. Nhưng để là tập con, phần tử \(1\) của \(\{1\}\) phải thuộc \(B\); điều này sai vì các phần tử của \(B\) chỉ là \(\varnothing\) và \(\{1\}\).

## 15. Điều cần giữ khi sử dụng các khái niệm

Tập rỗng không có phần tử nhưng là tập con của mọi tập. Tập vũ trụ xác định miền đối tượng đang xét. Quan hệ \(A\subseteq B\) nói mọi phần tử của \(A\) có mặt trong \(B\), còn \(A\subsetneq B\) yêu cầu thêm một phần tử của \(B\) nằm ngoài \(A\).

Khi gặp một phát biểu, hãy xác định nó đang nói về phần tử hay tập con, có cho phép hai tập bằng nhau không và có cần khẳng định một tập không rỗng không. Viết lại bằng định nghĩa hoặc tìm một phần tử phản ví dụ là cách kiểm tra rõ ràng nhất.