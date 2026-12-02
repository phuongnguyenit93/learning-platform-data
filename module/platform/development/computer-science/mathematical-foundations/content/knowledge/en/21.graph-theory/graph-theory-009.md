# Đồ thị hai phía và các cách nhận biết về mặt toán học

## 1. Hai nhóm đối tượng và quan hệ giữa chúng

Nhiều hệ thống có hai loại đối tượng, và liên hệ chỉ xuất hiện giữa hai loại:

- Ứng viên và vị trí tuyển dụng phù hợp.
- Sinh viên và môn học đã đăng ký.
- Tác vụ và máy chủ có thể xử lý tác vụ đó.
- Người dùng và tài liệu mà họ đã xem.

**Đồ thị hai phía**, còn gọi là đồ thị lưỡng phân, mô tả cấu trúc này. Tuy nhiên, một đồ thị có thể là hai phía ngay cả khi đề bài chưa cho sẵn hai nhóm. Khi đó cần xác định xem có thể chia các đỉnh thành hai phía phù hợp hay không.

Trong chương **Lý thuyết đồ thị**, chủ đề này kết nối định nghĩa bằng tập hợp với tô màu, chu trình và chứng minh phản chứng. Nó cũng minh họa cách một điều kiện toán học tương đương dẫn trực tiếp đến thuật toán kiểm tra hiệu quả.

Bài này chủ yếu xét đồ thị vô hướng đơn hữu hạn. Các trường hợp khuyên và cạnh song song sẽ được nêu riêng.

## 2. Định nghĩa đồ thị hai phía

Một đồ thị \(G=(V,E)\) là **hai phía** nếu có thể viết:

\[
\boxed{V=L\cup R,\qquad L\cap R=\varnothing,}
\]

sao cho mọi cạnh đều có một đầu mút thuộc \(L\), đầu mút còn lại thuộc \(R\):

\[
\boxed{\{u,v\}\in E
\Longrightarrow
(u\in L,v\in R)\text{ hoặc }(u\in R,v\in L).}
\]

Cặp \((L,R)\) được gọi là một cách chia hai phía. Trong bài này cho phép một phía rỗng, nhờ đó đồ thị không có cạnh, kể cả đồ thị một đỉnh, vẫn là đồ thị hai phía.

Định nghĩa yêu cầu:

- Mọi đỉnh thuộc đúng một phía.
- Không có cạnh nối hai đỉnh cùng phía.
- Không yêu cầu mọi cặp đỉnh khác phía đều có cạnh.

Hai phía không bắt buộc có cùng số đỉnh.

### Cách viết bằng tích tập hợp

Với cách chia đã chọn, mỗi cạnh vô hướng có thể được ghi duy nhất dưới dạng \((\ell,r)\in L\times R\), bằng cách đặt đầu mút phía trái trước. Điều này chỉ là cách biểu diễn cạnh; đồ thị vẫn có thể vô hướng.

## 3. Ví dụ: khả năng xử lý tác vụ

Có ba tác vụ:

\[
L=\{j_1,j_2,j_3\}
\]

và hai máy chủ:

\[
R=\{m_1,m_2\}.
\]

Các cạnh thể hiện máy có thể xử lý tác vụ:

\[
E=\{\{j_1,m_1\},\{j_1,m_2\},\{j_2,m_2\},\{j_3,m_1\}\}.
\]

```mermaid
graph LR
    j1[Tác vụ j1] --- m1[Máy m1]
    j1 --- m2[Máy m2]
    j2[Tác vụ j2] --- m2
    j3[Tác vụ j3] --- m1
```

Đây là đồ thị hai phía: mọi cạnh nối một tác vụ với một máy. Không có cạnh tác vụ–tác vụ hoặc máy–máy trong mô hình này.

Việc đồ thị hai phía không bảo đảm có thể gán đồng thời mỗi tác vụ cho một máy khác nhau. Ví dụ, ba tác vụ và hai máy không thể tạo ba cặp với máy đôi một khác nhau. Đó là câu hỏi ghép cặp có thêm điều kiện, khác với việc nhận biết hai phía.

## 4. Tương đương với tô đỉnh bằng hai màu

Một cách tô màu đỉnh là **hợp lệ** nếu hai đầu mút của mọi cạnh có màu khác nhau.

Đồ thị hai phía khi và chỉ khi có cách tô hợp lệ bằng hai màu:

\[
\boxed{G\text{ hai phía}\Longleftrightarrow G\text{ tô được bằng hai màu}.}
\]

Chứng minh trực tiếp:

- Nếu đã có \((L,R)\), tô mọi đỉnh trong \(L\) màu 0, mọi đỉnh trong \(R\) màu 1. Mỗi cạnh nối hai phía nên hai màu khác nhau.
- Nếu đã có tô màu hợp lệ, lấy \(L\) là các đỉnh màu 0, \(R\) là các đỉnh màu 1. Không có cạnh trong cùng một phía.

“Tô được bằng hai màu” nghĩa là dùng không quá hai màu. Đồ thị không có cạnh có thể được tô một màu mà vẫn hợp lệ.

Màu ở đây là nhãn toán học cho hai phía, không liên quan đến màu trang trí trong một hình vẽ đã cho.

## 5. Chu trình trong đồ thị hai phía luôn có độ dài chẵn

Một chu trình đơn là dãy cạnh khép kín, trong đó các đỉnh không lặp ngoài việc đỉnh đầu cũng là đỉnh cuối. Với đồ thị đơn, chu trình có ít nhất ba cạnh. Độ dài là số cạnh.

Giả sử bắt đầu ở một đỉnh thuộc \(L\). Mỗi lần đi qua một cạnh, ta chuyển sang phía còn lại:

\[
L\to R\to L\to R\to\cdots.
\]

Sau số bước chẵn, ta ở phía \(L\); sau số bước lẻ, ta ở phía \(R\). Để trở về đỉnh ban đầu thuộc \(L\), số bước phải chẵn.

Do đó:

\[
\boxed{G\text{ hai phía}\Longrightarrow
G\text{ không chứa chu trình lẻ}.}
\]

Đặc biệt, đồ thị hai phía không thể chứa tam giác. Nhưng không có tam giác chưa đủ: một chu trình năm đỉnh không có tam giác mà vẫn là chu trình lẻ.

Đồ thị hai phía không bắt buộc phải có chu trình chẵn. Nó có thể không chứa chu trình nào.

## 6. Định lý nhận biết: không có chu trình lẻ là đủ

Định lý cơ bản là:

\[
\boxed{
G\text{ hai phía}
\quad\Longleftrightarrow\quad
G\text{ không chứa chu trình độ dài lẻ}.
}
\]

Chiều từ trái sang phải đã được chứng minh. Ta chứng minh chiều còn lại bằng cách xây dựng hai màu.

### Bước 1: xử lý một thành phần liên thông

Chọn một đỉnh gốc \(s\). Dùng một phép duyệt để tạo cây tìm kiếm phủ các đỉnh trong thành phần đó. Mỗi đỉnh ngoài gốc có một đỉnh cha; từ gốc đến mỗi đỉnh có duy nhất một đường trong cây.

Gọi \(d(v)\) là độ sâu của \(v\) trong cây, tức số cạnh trên đường cây từ \(s\) đến \(v\). Tô:

\[
c(v)=d(v)\bmod2.
\]

### Bước 2: giả sử có cạnh nối hai đỉnh cùng màu

Giả sử \(\{u,v\}\in E\) và \(d(u),d(v)\) cùng tính chẵn lẻ. Gọi \(w\) là tổ tiên chung gần nhất của \(u,v\) trong cây.

Đường cây từ \(u\) đến \(v\) có độ dài:

\[
d(u)+d(v)-2d(w).
\]

Vì \(d(u),d(v)\) cùng chẵn hoặc cùng lẻ, độ dài này chẵn. Cạnh \(\{u,v\}\) không thể là cạnh cây, vì một cạnh cha–con luôn nối hai độ sâu khác tính chẵn lẻ.

Ghép cạnh \(\{u,v\}\) với đường cây duy nhất từ \(u\) đến \(v\) tạo một chu trình đơn có độ dài:

\[
d(u)+d(v)-2d(w)+1,
\]

là số lẻ. Điều này mâu thuẫn với giả thiết không có chu trình lẻ.

### Bước 3: kết luận và mở rộng sang mọi thành phần

Vậy mọi cạnh đều nối hai đỉnh khác màu. Thành phần đang xét có cách chia hai phía. Lặp lại quá trình cho từng thành phần liên thông, kể cả các đỉnh cô lập, sẽ tạo cách chia cho toàn bộ đồ thị.

Chứng minh này đồng thời chỉ ra cách tìm một chu trình lẻ nếu quá trình tô hai màu gặp mâu thuẫn.

## 7. Các lớp đồ thị có thể nhận biết ngay

### Đường và cây

Một cây không chứa chu trình, nên không chứa chu trình lẻ. Vì vậy mọi cây là đồ thị hai phía. Một rừng, là hợp các cây rời nhau, cũng là hai phía.

Có thể chia theo độ sâu chẵn và lẻ từ một gốc trong mỗi cây.

### Chu trình \(C_n\)

Với \(n\ge3\):

\[
\boxed{C_n\text{ hai phía}\Longleftrightarrow n\text{ chẵn}.}
\]

- \(C_4\): đặt các đỉnh ở vị trí xen kẽ vào hai phía.
- \(C_6\): tương tự, mỗi phía có ba đỉnh.
- \(C_3\) và \(C_5\): không hai phía vì bản thân chúng là chu trình lẻ.

### Đồ thị đầy đủ

Trong đồ thị đầy đủ \(K_n\), mọi cặp đỉnh khác nhau đều có cạnh. Nếu \(n\ge3\), chọn ba đỉnh bất kỳ sẽ có tam giác, nên không hai phía.

Với \(n=1\) hoặc \(n=2\), đồ thị đầy đủ là hai phía theo quy ước cho phép phía rỗng khi cần.

## 8. Đồ thị hai phía đầy đủ

Đồ thị hai phía đầy đủ \(K_{r,s}\) có hai phía với kích thước \(r,s\), và có mọi cạnh giữa hai phía:

\[
|L|=r,\qquad|R|=s,
\]

\[
E=\{\{\ell,t\}:\ell\in L,\ t\in R\}.
\]

Khi đó:

\[
\boxed{|V|=r+s,\qquad|E|=rs.}
\]

Mỗi đỉnh phía \(L\) có bậc \(s\); mỗi đỉnh phía \(R\) có bậc \(r\).

Ví dụ, \(K_{2,3}\) có năm đỉnh và sáu cạnh. Hai đỉnh bên trái có bậc 3, ba đỉnh bên phải có bậc 2.

Không phải đồ thị hai phía nào cũng đầy đủ. Với một cách chia \((L,R)\) đã cho, một đồ thị hai phía đơn chỉ cần có một tập con các cạnh có thể có của \(K_{|L|,|R|}\).

## 9. Đếm cạnh theo hai phía

Mỗi cạnh có đúng một đầu mút ở \(L\) và đúng một đầu mút ở \(R\). Vì vậy:

\[
\boxed{\sum_{u\in L}\deg(u)=|E|
=\sum_{v\in R}\deg(v).}
\]

Đây là phiên bản theo hai phía của bổ đề bắt tay. Cộng cả hai phía thì tổng bậc bằng \(2|E|\).

Nếu \(|L|=r,|R|=s\), đồ thị đơn có tối đa \(rs\) cạnh. Với tổng số đỉnh \(n=r+s\):

\[
rs=\frac{(r+s)^2-(r-s)^2}{4}\le\frac{n^2}{4}.
\]

Do số cạnh nguyên:

\[
\boxed{|E|\le\left\lfloor\frac{n^2}{4}\right\rfloor.}
\]

Đạt giới hạn bằng cách lấy hai phía có kích thước chênh nhau không quá 1 và nối đầy đủ giữa hai phía.

Đây là một điều kiện cần hữu ích: nếu đồ thị đơn có nhiều cạnh hơn giới hạn này, nó không thể là hai phía. Nhưng có ít cạnh hơn giới hạn chưa đủ; một tam giác kèm các đỉnh cô lập vẫn không hai phía.

## 10. Cách kiểm tra bằng duyệt theo chiều rộng

Tô mỗi thành phần từ một gốc chưa được tô. Khi xét một cạnh, hai đầu mút phải có màu đối nhau:

```text
for each vertex v:
    color[v] = UNCOLORED

for each vertex start:
    if color[start] is already assigned:
        continue

    color[start] = 0
    put start into a queue

    while the queue is not empty:
        u = remove the next vertex from the queue
        for each neighbor v of u:
            if color[v] is UNCOLORED:
                color[v] = 1 - color[u]
                put v into the queue
            else if color[v] == color[u]:
                return NOT_BIPARTITE

return BIPARTITE with the two color classes
```

### Vì sao phải bắt đầu lại ở đỉnh chưa tô?

Một lần duyệt chỉ đi được trong thành phần chứa gốc. Đồ thị có thể có một thành phần là đường, nhưng một thành phần khác chứa tam giác. Chỉ kiểm tra thành phần đầu sẽ bỏ sót mâu thuẫn.

### Vì sao mâu thuẫn là bằng chứng toán học?

Khi gặp một cạnh có hai đầu cùng màu, các đường cha trong cây tìm kiếm cùng cạnh xung đột tạo được chu trình lẻ như trong chứng minh định lý. Nếu lưu đỉnh cha, có thể truy vết chu trình đó làm bằng chứng cụ thể rằng đồ thị không hai phía.

### Chi phí

Với danh sách kề, mỗi đỉnh được đưa vào hàng đợi một lần và mỗi cạnh vô hướng được xét từ hai đầu. Thời gian là:

\[
\boxed{O(|V|+|E|),}
\]

bộ nhớ phụ là \(O(|V|)\). Nếu dùng ma trận kề và quét toàn bộ hàng để tìm láng giềng, chi phí thường là \(O(|V|^2)\).

## 11. Có bao nhiêu cách chia hai phía?

Trong một thành phần liên thông có ít nhất một đỉnh, khi chọn màu của một đỉnh gốc thì màu các đỉnh còn lại bị ép bởi các cạnh. Nếu thành phần hai phía, có đúng hai cách tô bằng hai màu đã đặt tên 0 và 1: một cách và cách đảo toàn bộ màu.

Điều này vẫn đúng cho một đỉnh cô lập: nó có thể mang màu 0 hoặc màu 1.

Nếu một đồ thị hai phía có \(c\) thành phần liên thông, tính cả đỉnh cô lập, số cách tô hợp lệ bằng hai màu có tên là:

\[
\boxed{2^c.}
\]

Mỗi thành phần được chọn độc lập xem có đảo màu hay không. Với đồ thị rỗng không có đỉnh, \(c=0\) và có một cách tô rỗng, đúng bằng \(2^0=1\).

Công thức đếm hai màu có tên, hay các cặp có thứ tự \((L,R)\). Nếu không phân biệt việc đổi tên hai phía, cần xét thêm việc đồng nhất các cách chia đó; không nên tự dùng cùng một số đếm cho hai câu hỏi.

## 12. Đỉnh cô lập, khuyên và cạnh song song

### Đỉnh cô lập

Đỉnh không có cạnh có thể được đưa vào bất kỳ phía nào. Nó không tạo mâu thuẫn và không làm mất tính hai phía.

### Khuyên

Một khuyên nối đỉnh với chính nó. Nó sẽ yêu cầu một đỉnh có màu khác chính màu của nó, điều không thể xảy ra. Vì vậy đồ thị có khuyên không thể chia hai phía theo định nghĩa cạnh luôn nối hai phía khác nhau.

### Cạnh song song

Nếu có nhiều cạnh giữa cùng hai đỉnh nhưng không có khuyên, chúng đều đặt cùng một điều kiện hai màu khác nhau. Bội cạnh không làm thay đổi khả năng chia hai phía của đồ thị thu được khi giữ một cạnh cho mỗi cặp có liên hệ.

Trong mô hình có cạnh song song, công thức tổng bậc theo mỗi phía vẫn đúng nếu đếm riêng từng cạnh. Nhưng giới hạn \(|E|\le|L||R|\) dành cho đồ thị đơn và không còn đúng khi có thể lặp cạnh tùy ý.

### Đồ thị có hướng

Nếu một mô hình có hướng được gọi là hai phía theo điều kiện mọi cạnh nối hai tập đỉnh rời nhau, có thể bỏ hướng để kiểm tra điều kiện này. Chiều cạnh vẫn là thông tin riêng của mô hình; chỉ việc chia hai phía không quyết định chiều của chúng.

## 13. Các dấu hiệu không đủ để kết luận

| Dấu hiệu | Vì sao chưa đủ |
|---|---|
| Không có tam giác | \(C_5\) không có tam giác nhưng chứa chu trình lẻ |
| Mọi bậc đều chẵn | Tam giác có mọi đỉnh bậc 2 nhưng không hai phía |
| Số đỉnh chẵn | Có thể có tam giác và một đỉnh cô lập |
| Số cạnh ít | Một chu trình lẻ vẫn có thể xuất hiện trong đồ thị thưa |
| Hình vẽ đặt đỉnh thành hai cột | Nếu có cạnh trong cùng cột thì chưa tạo cách chia hợp lệ |
| Một lần tô màu tùy ý gặp xung đột | Cần dùng quy tắc tô ép theo cạnh hoặc chỉ ra chu trình lẻ |

Ngược lại, để chứng minh một đồ thị hai phía, chỉ cần đưa ra một cách chia \((L,R)\) hợp lệ. Để chứng minh không hai phía, chỉ cần đưa ra một chu trình lẻ.

Hai loại bằng chứng này cụ thể và có thể kiểm tra độc lập với việc đã dùng thuật toán nào để tìm ra chúng.

## 14. Chọn đúng mô hình trong ứng dụng

Một đồ thị được tạo từ hai loại thực thể thường có sẵn hai phía tự nhiên. Nhưng vẫn cần kiểm tra dữ liệu cạnh có đúng với ý nghĩa đó không.

Ví dụ, nếu một cạnh được định nghĩa là “sinh viên đăng ký môn”, đầu mút phải gồm một sinh viên và một môn học. Một bản ghi nối hai sinh viên không chỉ là một trường hợp tô màu khó; nó có thể là dữ liệu sai loại so với mô hình.

Mặt khác, một đồ thị tổng quát có thể tìm được một cách chia hai phía mới dù cách chia theo nhãn nghiệp vụ ban đầu không hợp lệ. Nếu các nhãn nghiệp vụ phải được giữ nguyên, không được tùy ý đổi một sinh viên sang phía môn học để sửa quan hệ.

Hãy tách hai câu hỏi:

1. Có tồn tại một cách chia hai phía nào đó của cấu trúc đồ thị không?
2. Một cách chia đã được chỉ định trước có được mọi cạnh tôn trọng không?

Câu hỏi thứ nhất dùng tô hai màu; câu hỏi thứ hai chỉ cần kiểm tra từng cạnh theo hai tập đã cho.

## 15. Bài tập tự kiểm tra

### Bài 1 — Đưa ra cách chia

Cho các cạnh \(AB,BC,CD,DA\). Tìm một cách chia hai phía.

**Lời giải.** Chọn \(L=\{A,C\}\), \(R=\{B,D\}\). Mỗi cạnh nối hai phía khác nhau. Đây là chu trình bốn đỉnh.

### Bài 2 — Chứng minh không hai phía

Một đồ thị chứa chu trình \(A-B-C-D-E-A\). Có thể là đồ thị hai phía không?

**Lời giải.** Không. Chu trình đã cho có năm cạnh, là chu trình lẻ. Các cạnh khác của đồ thị không làm mất đi chu trình lẻ này.

### Bài 3 — Đồ thị không liên thông

Một đồ thị gồm một đường ba đỉnh, một tam giác và hai đỉnh cô lập. Đồ thị có hai phía không?

**Lời giải.** Không, vì thành phần tam giác chứa chu trình lẻ. Các thành phần còn lại hai phía không khắc phục được mâu thuẫn đó.

### Bài 4 — Đếm cạnh

Đồ thị hai phía đơn có hai phía kích thước 4 và 7. Số cạnh tối đa là bao nhiêu?

**Lời giải.** Có tối đa \(4\cdot7=28\) cạnh, đạt được ở \(K_{4,7}\).

### Bài 5 — Đếm cách tô hai màu

Một đồ thị hai phía có ba thành phần liên thông, trong đó một thành phần là đỉnh cô lập. Có bao nhiêu cách tô hợp lệ bằng hai màu có tên?

**Lời giải.** Mỗi thành phần có hai lựa chọn đảo màu độc lập. Có \(2^3=8\) cách, đã tính lựa chọn màu cho đỉnh cô lập.

Đồ thị hai phía có ba mô tả tương đương: chia đỉnh thành hai tập không có cạnh nội bộ, tô đỉnh hợp lệ bằng hai màu, và không chứa chu trình lẻ. Việc chuyển đổi giữa ba mô tả giúp vừa xây dựng mô hình, vừa tìm chứng minh và thuật toán kiểm tra phù hợp.