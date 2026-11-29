# Ghép cặp trong đồ thị hai phía và điều kiện Hall

Một nhóm công việc cần được giao cho một nhóm nhân sự. Mỗi người chỉ thực hiện tối đa một công việc, mỗi công việc chỉ cần một người, và không phải người nào cũng phù hợp với mọi công việc. Khi nào có thể phân công đủ tất cả công việc?

Có đủ người là điều kiện cần, nhưng chưa đủ. Một nhóm ba công việc có thể chỉ có hai người đủ khả năng thực hiện, dù toàn hệ thống có hàng chục người khác. **Điều kiện Hall** diễn đạt chính xác loại thiếu hụt cục bộ này và cho biết khi nào một phương án phân công đầy đủ tồn tại.

Bài học dùng đồ thị hai phía để mô hình hóa bài toán, phân biệt các loại ghép cặp, và xây dựng lập luận về sự tồn tại của lời giải bằng tập hợp, phép đếm và đường tăng.

## 1. Mô hình đồ thị hai phía

Một đồ thị hai phía hữu hạn có dạng

\[
G=(L\cup R,E),
\]

trong đó:

\[
L\cap R=\varnothing,
\qquad
E\subseteq\{\{\ell,r\}:\ell\in L,\ r\in R\}.
\]

Mọi cạnh nối một đỉnh bên trái với một đỉnh bên phải. Không có cạnh nối hai đỉnh cùng phía. Trong bài, đồ thị là đơn: không có cạnh song song hoặc khuyên.

Ví dụ:

- \(L\): các công việc cần phân công.
- \(R\): các nhân sự có thể nhận việc.
- \(\{\ell,r\}\in E\): nhân sự \(r\) đủ điều kiện thực hiện công việc \(\ell\).

Một cạnh chỉ biểu diễn **khả năng kết hợp**, không có nghĩa cặp đó đã được lựa chọn.

### 1.1. Những giả thiết nằm trong mô hình

Mô hình ghép cặp cơ bản giả định:

- Một đỉnh trái cần tối đa một đỉnh phải.
- Một đỉnh phải được sử dụng tối đa một lần.
- Khi hai cặp không dùng chung đỉnh, việc chọn cặp này không làm cặp kia mất khả năng thực hiện.

Nếu một người nhận được nhiều việc, một công việc cần cả nhóm, hoặc có xung đột thời gian giữa các cặp dù không chung đỉnh, phải mở rộng mô hình. Không nên áp dụng điều kiện Hall của bài toán một–một mà bỏ qua các ràng buộc đó.

## 2. Ghép cặp là một tập cạnh không chung đầu mút

Một **ghép cặp**, hay matching, là tập cạnh \(M\subseteq E\) sao cho không hai cạnh nào trong \(M\) có chung đỉnh.

Tương đương, mỗi đỉnh thuộc nhiều nhất một cạnh được chọn. Kích thước ghép cặp là số cặp được chọn:

\[
|M|.
\]

Một đỉnh là **đã ghép** nếu nó thuộc một cạnh của \(M\), và **chưa ghép** nếu không thuộc cạnh nào của \(M\).

Ví dụ, với

\[
L=\{A,B,C\},\qquad R=\{x,y,z\},
\]

nếu có các cạnh thích hợp thì

\[
M=\{\{A,y\},\{B,x\},\{C,z\}\}
\]

là một ghép cặp kích thước \(3\). Tập \(\{\{A,x\},\{B,x\}\}\) không phải ghép cặp vì sử dụng \(x\) hai lần.

### 2.1. Ghép cặp phủ phía trái và ghép cặp hoàn hảo

Ghép cặp **phủ \(L\)**, hay bão hòa \(L\), nếu mọi đỉnh bên trái đều đã ghép. Khi đó

\[
|M|=|L|.
\]

Ghép cặp **hoàn hảo** nếu mọi đỉnh ở cả hai phía đều đã ghép. Điều này đòi hỏi

\[
|L|=|R|=|M|.
\]

Nếu \(|R|>|L|\), một ghép cặp có thể phủ toàn bộ \(L\) nhưng không hoàn hảo vì còn đỉnh bên phải chưa dùng.

Trong bài toán phân công, “mọi công việc có người nhận” thường chỉ yêu cầu phủ phía công việc, không bắt buộc dùng hết nhân sự.

### 2.2. Lớn nhất về kích thước và tối đại theo bao hàm

Hai thuật ngữ thường gặp là:

| Khái niệm | Ý nghĩa |
|---|---|
| Ghép cặp lớn nhất, maximum matching | Có kích thước lớn nhất trong mọi ghép cặp của đồ thị |
| Ghép cặp tối đại theo bao hàm, maximal matching | Không thể thêm trực tiếp một cạnh mới mà vẫn là ghép cặp |

Mọi ghép cặp lớn nhất đều tối đại theo bao hàm. Chiều ngược lại không đúng: có thể phải đổi những cặp đã chọn mới tăng được số lượng.

Ví dụ, cho các cạnh \(A-x\), \(A-y\), \(B-x\). Ghép cặp chỉ gồm \(A-x\) không thêm trực tiếp được cạnh nào, nhưng phương án \(A-y\), \(B-x\) có kích thước lớn hơn.

## 3. Tập láng giềng của một nhóm đỉnh

Với \(X\subseteq L\), định nghĩa tập láng giềng của \(X\):

\[
N(X)=\{r\in R:\exists\ell\in X,\ \{\ell,r\}\in E\}.
\]

Đây là tất cả đỉnh bên phải có thể kết hợp với ít nhất một đỉnh trong \(X\). Có thể viết

\[
N(X)=\bigcup_{\ell\in X}N(\{\ell\}).
\]

Phải lấy **hợp tập hợp**, không cộng số láng giềng một cách máy móc. Một nhân sự đủ điều kiện làm nhiều công việc vẫn chỉ là một người.

Ví dụ:

\[
N(\{A\})=\{x,y\},
\qquad
N(\{B\})=\{x\}.
\]

Khi đó

\[
N(\{A,B\})=\{x,y\},
\]

nên kích thước bằng \(2\), không phải \(2+1=3\).

Theo quy ước, \(N(\varnothing)=\varnothing\).

## 4. Vì sao điều kiện đếm theo nhóm là cần thiết?

Giả sử có ghép cặp phủ \(L\). Chọn bất kỳ nhóm \(X\subseteq L\).

Mỗi đỉnh trong \(X\) phải được ghép với một đỉnh thuộc \(N(X)\). Các đỉnh trong \(X\) phải nhận những đối tác khác nhau vì một ghép cặp không được dùng chung đầu mút.

Như vậy, ghép cặp xác định một hàm đơn ánh

\[
\varphi:X\to N(X).
\]

Vì các tập hữu hạn, suy ra

\[
\boxed{|N(X)|\ge|X|.}
\]

Nếu có nhóm \(X\) thỏa \(|N(X)|<|X|\), nguyên lý Dirichlet cho biết không thể ghép riêng mỗi đỉnh trong nhóm với một đối tác khác nhau.

Điểm quan trọng là điều kiện phải đúng cho **mọi nhóm**, không chỉ từng đỉnh hoặc toàn bộ phía trái.

## 5. Định lý Hall

**Định lý Hall cho ghép cặp trong đồ thị hai phía hữu hạn:**

> Tồn tại một ghép cặp phủ toàn bộ \(L\) khi và chỉ khi với mọi \(X\subseteq L\), ta có \(|N(X)|\ge|X|\).

Dạng ký hiệu:

\[
\boxed{
\exists M\text{ phủ }L
\quad\Longleftrightarrow\quad
\forall X\subseteq L,\ |N(X)|\ge|X|.
}
\]

Vế phải được gọi là **điều kiện Hall**.

Ta vừa chứng minh chiều cần. Chiều đủ mạnh hơn: chỉ từ những bất đẳng thức về kích thước tập hợp, ta suy ra luôn tồn tại một tập cạnh ghép đủ mọi đỉnh trái.

### 5.1. Một số hệ quả trực tiếp

Lấy \(X=\{\ell\}\), điều kiện Hall đòi hỏi mỗi đỉnh trái có ít nhất một láng giềng.

Lấy \(X=L\), ta có

\[
|L|\le|N(L)|\le|R|.
\]

Vì thế, có đủ đỉnh phải và không có đỉnh trái cô lập đều là điều kiện cần. Nhưng chúng chưa đủ vì có thể có một tập con trung gian vi phạm Hall.

Nếu \(L=\varnothing\), ghép cặp rỗng phủ \(L\) và điều kiện Hall đúng. Nếu \(L\ne\varnothing\), \(R=\varnothing\), mọi tập gồm một đỉnh trái đều vi phạm điều kiện.

### 5.2. Khi nào Hall cho ghép cặp hoàn hảo?

Nếu \(|L|=|R|\), một ghép cặp phủ \(L\) sử dụng đúng \(|R|\) đỉnh phải, nên cũng phủ \(R\). Vì vậy, trong trường hợp hai phía bằng nhau:

\[
G\text{ có ghép cặp hoàn hảo}
\quad\Longleftrightarrow\quad
\forall X\subseteq L,\ |N(X)|\ge|X|.
\]

Không cần kiểm tra thêm một bản điều kiện đối xứng ở phía phải để áp dụng kết luận này. Sự bằng nhau về kích thước cùng với việc phủ hết một phía đã đủ.

## 6. Ví dụ có ghép cặp đầy đủ nhưng tham lam có thể thất bại

Cho:

\[
L=\{A,B,C\},\qquad R=\{x,y,z\},
\]

với các tập láng giềng:

\[
N(\{A\})=\{x,y\},
\]

\[
N(\{B\})=\{x\},
\]

\[
N(\{C\})=\{y,z\}.
\]

```mermaid
graph LR
    A((A)) --- x((x))
    A --- y((y))
    B((B)) --- x
    C((C)) --- y
    C --- z((z))
```

Vì chỉ có ba đỉnh trái, ta có thể liệt kê các tập con không rỗng:

| \(X\) | \(N(X)\) | So sánh |
|---|---|---|
| \(\{A\}\) | \(\{x,y\}\) | \(2\ge1\) |
| \(\{B\}\) | \(\{x\}\) | \(1\ge1\) |
| \(\{C\}\) | \(\{y,z\}\) | \(2\ge1\) |
| \(\{A,B\}\) | \(\{x,y\}\) | \(2\ge2\) |
| \(\{A,C\}\) | \(\{x,y,z\}\) | \(3\ge2\) |
| \(\{B,C\}\) | \(\{x,y,z\}\) | \(3\ge2\) |
| \(\{A,B,C\}\) | \(\{x,y,z\}\) | \(3\ge3\) |

Tập rỗng cũng thỏa \(0\ge0\). Điều kiện Hall đúng, nên có ghép cặp hoàn hảo:

\[
M=\{A-y,\ B-x,\ C-z\}.
\]

Nếu ban đầu chọn \(A-x\) và không cho phép đổi cặp cũ, \(B\) sẽ không có đối tác. Sự thất bại đó phản ánh hạn chế của cách chọn, không chứng minh bài toán vô nghiệm.

## 7. Ví dụ thiếu hụt cục bộ dù hai phía bằng nhau

Cho

\[
L=\{A,B,C,D\},\qquad R=\{1,2,3,4\},
\]

với:

\[
N(\{A\})=N(\{B\})=N(\{C\})=\{1,2\},
\]

\[
N(\{D\})=\{3,4\}.
\]

Mỗi đỉnh trái có hai lựa chọn. Hai phía đều có bốn đỉnh. Toàn bộ \(L\) có bốn láng giềng. Tuy nhiên, chọn

\[
X=\{A,B,C\}
\]

thì

\[
N(X)=\{1,2\},
\qquad
|N(X)|=2<3=|X|.
\]

Do vi phạm Hall, không tồn tại ghép cặp phủ \(L\).

Có thể ghép \(A-1\), \(B-2\), \(D-3\), đạt kích thước \(3\). Không thể ghép thêm \(C\) mà vẫn giữ mọi đỉnh được sử dụng tối đa một lần.

Tập \(X\) là một **chứng nhận không thể phân công đầy đủ**. Người kiểm tra chỉ cần xác nhận láng giềng của ba đỉnh đó nằm trong hai đỉnh phải, thay vì xét mọi phương án phân công.

## 8. Đường luân phiên và đường tăng

Để tìm ghép cặp tốt hơn, ta cần khả năng thay đổi những cặp đã chọn.

Với một ghép cặp \(M\), một **đường luân phiên** là đường có các cạnh xen kẽ giữa:

- Cạnh không thuộc \(M\).
- Cạnh thuộc \(M\).

Một **đường tăng** là đường luân phiên có hai đầu mút chưa ghép. Với bài toán hai phía, có thể bắt đầu ở đỉnh trái chưa ghép và kết thúc ở đỉnh phải chưa ghép.

Trên đường tăng, cạnh đầu và cạnh cuối đều không thuộc \(M\). Số cạnh chưa chọn nhiều hơn số cạnh đã chọn đúng một.

### 8.1. Đảo trạng thái các cạnh

Nếu \(P\) là đường tăng, đặt

\[
M'=M\mathbin{\triangle}E(P),
\]

trong đó \(\triangle\) là hiệu đối xứng: bỏ các cạnh của \(P\) đang thuộc \(M\), thêm những cạnh của \(P\) chưa thuộc \(M\).

Mỗi đỉnh trong đường mất một cạnh ghép và nhận một cạnh ghép mới. Hai đầu mút từ chưa ghép thành đã ghép. Do đó \(M'\) vẫn là ghép cặp và

\[
|M'|=|M|+1.
\]

### 8.2. Ví dụ đổi cặp để cứu lựa chọn ban đầu

Trong ví dụ trước, giả sử \(M=\{A-x\}\). Đỉnh \(B\) chưa ghép, nhưng đối tác duy nhất \(x\) đang được dùng.

Ta tìm được đường

\[
B\to x\to A\to y.
\]

Trạng thái các cạnh lần lượt là:

\[
B-x\notin M,
\qquad
x-A\in M,
\qquad
A-y\notin M.
\]

Đảo trạng thái cho kết quả

\[
M'=\{B-x,\ A-y\}.
\]

Sau đó có thể ghép \(C-z\). Một lựa chọn ban đầu chưa phù hợp được sửa bằng cách chuyển chỗ có hệ thống.

## 9. Không còn đường tăng thì đã đạt kích thước lớn nhất

Một ghép cặp \(M\) có kích thước lớn nhất khi và chỉ khi không có đường tăng đối với \(M\).

Chiều dễ: nếu có đường tăng, đảo trạng thái sẽ tạo ghép cặp lớn hơn một cạnh. Vì vậy \(M\) chưa thể lớn nhất.

Để hiểu chiều ngược lại, giả sử tồn tại ghép cặp \(M^*\) lớn hơn \(M\). Xét các cạnh thuộc đúng một trong hai tập, tức

\[
M\triangle M^*.
\]

Mỗi đỉnh kề nhiều nhất một cạnh của \(M\) và một cạnh của \(M^*\), nên mỗi thành phần không tầm thường trong đồ thị này là một đường hoặc chu trình luân phiên.

- Trên chu trình, số cạnh của hai ghép cặp bằng nhau.
- Trên một đường, số cạnh của hai ghép cặp chênh nhau nhiều nhất một.
- Vì \(|M^*|>|M|\), phải có ít nhất một đường nhiều hơn một cạnh của \(M^*\).

Đường đó bắt đầu và kết thúc bằng cạnh của \(M^*\), nên hai đầu chưa ghép trong \(M\). Nó là đường tăng đối với \(M\), trái với giả thiết không còn đường tăng.

Kết quả này giải thích vì sao thuật toán tăng từng cặp có thể tìm nghiệm lớn nhất, còn việc chỉ thêm cạnh giữa hai đỉnh đang rảnh thì chưa đủ.

## 10. Chứng minh chiều đủ của Hall bằng tìm kiếm luân phiên

Giả sử mọi \(X\subseteq L\) đều thỏa

\[
|N(X)|\ge|X|.
\]

Chọn một ghép cặp \(M\) lớn nhất. Ta sẽ chứng minh nó phủ \(L\).

### Bước 1: giả sử vẫn còn đỉnh trái chưa ghép

Giả sử \(\ell_0\in L\) chưa được ghép. Bắt đầu tìm kiếm từ \(\ell_0\), với quy tắc:

- Từ đỉnh trái, đi sang phải bằng cạnh không thuộc \(M\).
- Từ đỉnh phải đã ghép, đi sang trái bằng cạnh duy nhất thuộc \(M\).

Gọi \(X\) là tập đỉnh trái tới được và \(Y\) là tập đỉnh phải tới được.

### Bước 2: mọi đỉnh trong \(Y\) đều đã ghép

Nếu có đỉnh phải chưa ghép trong \(Y\), đường tìm kiếm từ \(\ell_0\) tới đó tạo thành đường tăng. Khi ấy \(M\) chưa lớn nhất, mâu thuẫn.

Vì vậy, mọi \(y\in Y\) có một đối tác trong \(X\).

### Bước 3: xác định quan hệ giữa \(X\) và \(Y\)

Ta có

\[
N(X)=Y.
\]

Thật vậy, mỗi đỉnh phải được tìm thấy là láng giềng của một đỉnh thuộc \(X\). Ngược lại, với một láng giềng của đỉnh trái trong \(X\): nếu cạnh nối chưa thuộc \(M\), tìm kiếm sẽ đi qua cạnh đó; nếu cạnh nối thuộc \(M\), đỉnh phải ấy đã nằm trên đường dẫn tới đỉnh trái được ghép tương ứng.

Ngoài đỉnh gốc \(\ell_0\), mỗi đỉnh trái trong \(X\) được tìm thấy bằng cách đi từ một đỉnh phải theo cạnh ghép. Các cạnh ghép tạo một song ánh giữa \(Y\) và \(X\setminus\{\ell_0\}\). Do đó

\[
|Y|=|X|-1.
\]

### Bước 4: thu được một tập vi phạm Hall

Từ \(N(X)=Y\), suy ra

\[
|N(X)|=|X|-1<|X|,
\]

mâu thuẫn với điều kiện Hall.

Vậy không thể có đỉnh trái chưa ghép. Ghép cặp lớn nhất phải phủ \(L\), hoàn thành chứng minh chiều đủ.

Chứng minh này còn chỉ cách chẩn đoán thất bại: nếu không ghép thêm được từ một đỉnh trái chưa ghép, vùng tìm kiếm luân phiên cho ra một tập thiếu đối tác.

## 11. Thuật toán tìm ghép cặp bằng đường tăng

Một cách triển khai đơn giản là duyệt các đỉnh trái. Với mỗi đỉnh, tìm một đường tăng bằng cách thử các đối tác và cho phép chuyển đối tác hiện tại sang lựa chọn khác.

```python
def maximum_bipartite_matching(adjacency):
    # adjacency[left] là danh sách các đỉnh phải kề left.
    # Mỗi đỉnh trái, kể cả đỉnh cô lập, có một khóa riêng.
    owner = {}  # owner[right] = đỉnh trái đang ghép với right

    def augment(left, seen_right):
        for right in adjacency[left]:
            if right in seen_right:
                continue
            seen_right.add(right)

            if right not in owner or augment(owner[right], seen_right):
                owner[right] = left
                return True
        return False

    for left in adjacency:
        augment(left, set())

    return {left: right for right, left in owner.items()}


adjacency = {
    "A": ["x", "y"],
    "B": ["x"],
    "C": ["y", "z"],
}

matching = maximum_bipartite_matching(adjacency)
print(matching)
# Với thứ tự duyệt này: {'B': 'x', 'A': 'y', 'C': 'z'}
print(len(matching) == len(adjacency))
# True: ghép cặp phủ phía trái.
```

Tập `seen_right` phải được làm mới cho mỗi lần tìm đường tăng. Nó ngăn tìm kiếm lặp lại cùng một đỉnh phải trong một lượt; không cấm xét lại đỉnh ấy trong những lượt sau với một trạng thái ghép cặp đã thay đổi.

Khi gặp đỉnh phải đã có chủ, lời gọi đệ quy cố chuyển chủ cũ sang một đối tác khác. Chỉ sau khi việc chuyển thành công, đỉnh phải mới được giao cho đỉnh trái hiện tại.

Sau mỗi lượt xử lý, ghép cặp có kích thước lớn nhất cho các đỉnh trái đã xử lý. Khi thêm một đỉnh trái mới, kích thước tối ưu tăng nhiều nhất một. Nếu có thể tăng, sẽ có đường tăng bắt đầu từ đỉnh mới; các đường tăng không dùng đỉnh mới sẽ mâu thuẫn với tính tối ưu ở lượt trước. Vì vậy một lần tìm kiếm từ mỗi đỉnh mới là đủ cho thuật toán này.

### 11.1. Chi phí tính toán

Một lượt tìm kiếm duyệt tối đa số cạnh của đồ thị theo bậc lớn \(O(|E|+1)\). Với một lượt cho mỗi đỉnh trái, thời gian của cách đơn giản là

\[
O\bigl(|L|(|E|+1)\bigr).
\]

Thường biểu diễn là \(O(|L||E|)\) khi đồ thị có cạnh và bỏ qua chi phí xử lý đỉnh cô lập. Trường hợp đồ thị hoàn toàn không có cạnh vẫn cần duyệt các đỉnh trái.

Việc liệt kê mọi \(X\subseteq L\) để kiểm tra Hall trực tiếp có \(2^{|L|}\) tập con, nên không phù hợp khi \(|L|\) lớn. Định lý mô tả điều kiện tồn tại; thuật toán đường tăng cho cách tìm lời giải mà không cần liệt kê toàn bộ các tập con đó.

Đoạn mã là minh họa cho cách tìm kiếm đệ quy. Với đồ thị lớn hoặc đường tìm kiếm sâu, cần lưu ý giới hạn ngăn xếp và có thể chuyển sang cách duyệt lặp hoặc thuật toán hiệu quả hơn.

## 12. Liên hệ với mạng luồng

Có thể chuyển bài toán ghép cặp thành bài toán luồng:

1. Thêm nguồn \(s\), nối \(s\to\ell\) với mọi \(\ell\in L\), sức chứa \(1\).
2. Với mỗi cạnh \(\ell-r\), tạo cung \(\ell\to r\), sức chứa \(1\).
3. Thêm đích \(t\), nối \(r\to t\) với mọi \(r\in R\), sức chứa \(1\).

Các cung từ nguồn bảo đảm một đỉnh trái được dùng tối đa một lần. Các cung vào đích bảo đảm một đỉnh phải được dùng tối đa một lần. Bảo toàn luồng nối lựa chọn ở hai đầu của từng cặp.

Một luồng nguyên chọn cung \(\ell\to r\) mang giá trị \(1\) tương ứng với một cặp được chọn. Ngược lại, mỗi ghép cặp tạo ra luồng nguyên có cùng giá trị. Vì sức chứa nguyên, tồn tại một luồng cực đại nguyên, nên:

\[
\text{kích thước ghép cặp lớn nhất}
=
\text{giá trị luồng cực đại của mạng chuyển đổi}.
\]

Ghép cặp phủ \(L\) tương ứng với luồng giá trị \(|L|\). Đường tăng trong ghép cặp chính là việc chuyển lại các lựa chọn để gửi thêm một đơn vị.

Cần tính nguyên để diễn giải từng cung được chọn hay không được chọn. Một luồng phân số có thể chia một đơn vị giữa nhiều đối tác, còn một ghép cặp thông thường phải lựa chọn các cặp rời rạc.

## 13. Đo chính xác mức thiếu hụt

Điều kiện Hall không chỉ phân biệt có hoặc không có lời giải đầy đủ. Có thể dùng nó để đo số đỉnh trái ít nhất phải để lại chưa ghép.

Đặt

\[
d=\max_{X\subseteq L}\bigl(|X|-|N(X)|\bigr).
\]

Vì tập rỗng cho hiệu bằng \(0\), ta có \(d\ge0\). Khi đó kích thước ghép cặp lớn nhất là

\[
\boxed{\nu(G)=|L|-d.}
\]

### 13.1. Vì sao không thể ghép nhiều hơn?

Với một tập \(X\), nhiều nhất \(|N(X)|\) đỉnh của \(X\) nhận được đối tác. Vì vậy ít nhất

\[
|X|-|N(X)|
\]

đỉnh trong \(X\) phải chưa ghép. Chọn tập đạt thiếu hụt lớn nhất, toàn mạng có ít nhất \(d\) đỉnh trái chưa ghép, nên \(\nu(G)\le|L|-d\).

### 13.2. Vì sao giới hạn đạt được?

Thêm \(d\) đỉnh phải mới và nối mỗi đỉnh mới với mọi đỉnh trái. Với mọi tập \(X\ne\varnothing\), số láng giềng mới là

\[
|N(X)|+d\ge|X|.
\]

Đồ thị mở rộng thỏa Hall, nên có ghép cặp phủ \(L\). Ghép cặp đó sử dụng nhiều nhất \(d\) đỉnh phải mới. Bỏ các cặp dùng đỉnh mới đi, còn ít nhất \(|L|-d\) cặp trong đồ thị gốc.

Kết hợp hai chiều cho công thức trên.

Trong ví dụ \(A,B,C\) chỉ nối tới \(1,2\), thiếu hụt lớn nhất là \(1\), nên ghép cặp lớn nhất có \(4-1=3\) cặp.

Công thức này thể hiện một cách dùng chứng minh sự tồn tại: bổ sung các đối tác giả để làm điều kiện Hall đúng, rồi loại chúng khỏi lời giải để suy ra giới hạn cho bài toán ban đầu.

## 14. Những điều kiện gần giống nhưng không thay thế được Hall

### 14.1. “Mỗi đỉnh trái có nhiều lựa chọn”

Nhiều lựa chọn trên từng đỉnh vẫn có thể tập trung vào cùng một nhóm nhỏ đỉnh phải. Hall quan tâm độ lớn của hợp các lựa chọn, không chỉ số lựa chọn riêng lẻ.

### 14.2. “Tổng số cạnh lớn”

Nhiều cạnh không bảo đảm phân bố phù hợp. Một số đỉnh trái có thể có rất nhiều cạnh trong khi một đỉnh khác bị cô lập hoặc một nhóm bị thiếu đối tác.

### 14.3. “Ghép tham lam không tìm được thì không tồn tại”

Một lựa chọn trước đó có thể đang giữ đối tác duy nhất của đỉnh khác. Phải cho phép đổi cặp bằng đường tăng hoặc có một chứng nhận vi phạm Hall trước khi kết luận không thể phủ hết.

### 14.4. “Hall chọn phương án tốt nhất theo chi phí”

Hall trả lời về sự tồn tại của ghép cặp phủ một phía. Nếu cạnh có điểm phù hợp, chi phí hoặc mức ưu tiên, có thể có nhiều ghép cặp đầy đủ với chất lượng khác nhau. Tối ưu tổng trọng số là một bài toán bổ sung.

### 14.5. “Thêm cạnh luôn làm tăng số cặp tối ưu”

Thêm cạnh không thể làm giảm kích thước ghép cặp lớn nhất, vì mọi ghép cặp cũ vẫn dùng được. Nhưng giá trị có thể giữ nguyên nếu cạnh mới không giải quyết được thiếu hụt đang giới hạn bài toán.

Ví dụ, trong mạng có \(A,B,C\) chỉ có đối tác \(1,2\), thêm cạnh từ \(D\) tới \(1\) vẫn không sửa được bất đẳng thức cho \(X=\{A,B,C\}\).

## 15. Bài tập tự kiểm tra

### Bài 1: hai lựa chọn bị trùng

Cho \(L=\{A,B\}\), \(R=\{x,y\}\), cả \(A\) và \(B\) chỉ nối tới \(x\). Mỗi đỉnh trái đều có láng giềng. Có ghép cặp hoàn hảo không?

**Gợi ý lời giải:** Không. Với \(X=\{A,B\}\), \(|N(X)|=1<2\). Kích thước ghép cặp lớn nhất bằng \(1\).

### Bài 2: phủ một phía nhưng không hoàn hảo

Cho \(L=\{A,B\}\), \(R=\{x,y,z\}\), với các cạnh \(A-x\), \(A-y\), \(B-y\), \(B-z\). Có ghép cặp phủ \(L\) không? Có ghép cặp hoàn hảo không?

**Gợi ý lời giải:** Có thể chọn \(A-x\), \(B-y\), nên phủ \(L\). Không có ghép cặp hoàn hảo vì hai phía có kích thước khác nhau.

### Bài 3: tìm một đường tăng

Cho các cạnh \(A-x\), \(A-y\), \(B-y\), \(B-z\), \(C-x\). Ghép cặp hiện tại là \(M=\{A-x,B-y\}\). Hãy tăng kích thước lên \(3\).

**Gợi ý lời giải:** Dùng đường tăng \(C\to x\to A\to y\to B\to z\). Đảo trạng thái thu được \(C-x,A-y,B-z\).

### Bài 4: chứng nhận bằng một nhóm thiếu đối tác

Bốn công việc \(A,B,C,D\) đều chỉ có thể giao cho ba người \(x,y,z\). Ngoài ra còn công việc \(E\) chỉ có thể giao cho người \(w\). Giả sử mỗi công việc trong bốn công việc đầu có cạnh tới cả ba người đầu. Kích thước ghép cặp lớn nhất là bao nhiêu?

**Gợi ý lời giải:** Nhóm bốn công việc đầu thiếu một đối tác, nên không thể ghép quá \(4\) trong tổng số năm công việc. Có thể ghép ba công việc đầu cho \(x,y,z\), và \(E\) cho \(w\), đạt \(4\).

### Bài 5: diễn đạt Hall bằng hàm

Giả sử một ghép cặp phủ \(L\). Hãy giải thích vì sao nó xác định hàm đơn ánh từ \(L\) vào \(R\), và vì sao ảnh của \(X\subseteq L\) nằm trong \(N(X)\).

**Gợi ý lời giải:** Mỗi đỉnh trái có đúng một đối tác, nên có một giá trị hàm xác định. Hai đỉnh trái không thể có cùng đối tác, nên hàm đơn ánh. Cặp được chọn là một cạnh của đồ thị, vì vậy đối tác của mọi đỉnh trong \(X\) thuộc \(N(X)\). Suy ra \(|X|\le|N(X)|\).

## 16. Những điều cần nắm vững

Ghép cặp chọn các cạnh không chung đầu mút để biểu diễn phân công một–một. Phủ toàn bộ một phía khác với phủ cả hai phía; ghép cặp không thêm trực tiếp được cạnh cũng chưa chắc đã lớn nhất.

Điều kiện Hall yêu cầu mọi nhóm đỉnh trái có ít nhất số đối tác khả dụng bằng số đỉnh trong nhóm. Điều kiện đó vừa cần vừa đủ để ghép đủ phía trái. Một tập vi phạm Hall giải thích sự bất khả thi; một ghép cặp đầy đủ chứng minh tính khả thi.

Đường tăng cho phép sửa các lựa chọn đã có và tăng số cặp. Khi tìm kiếm không thể tăng tiếp, cấu trúc các đỉnh tới được giúp nối cách tính toán với chứng minh bằng tập hợp và phép đếm.
