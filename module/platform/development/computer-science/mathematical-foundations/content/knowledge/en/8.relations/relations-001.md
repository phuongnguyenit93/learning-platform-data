# Quan hệ hai ngôi và biểu diễn bằng tập cặp

Một người dùng có thể đọc nhiều tài liệu; một tài liệu có thể được nhiều người dùng đọc. Để mô hình hóa thông tin ấy, ta cần ghi rõ những cặp người dùng–tài liệu nào có liên hệ. Quan hệ hai ngôi cung cấp đúng cấu trúc toán học này.

Bài học thuộc chương **Quan hệ**, trong nền tảng toán học cho khoa học máy tính. Mục tiêu là hiểu quan hệ hai ngôi như một tập cặp có thứ tự, đọc và xây dựng biểu diễn tập cặp, phân biệt miền xuất phát với những phần tử thực sự có liên hệ, đồng thời nhận ra quan hệ khác hàm ở điểm nào. Đây là cơ sở để mô hình hóa quyền truy cập, liên kết dữ liệu và phụ thuộc giữa các đối tượng.

## 1. Từ cặp có thứ tự đến quan hệ

Một cặp có thứ tự được viết \((a,b)\). Hai cặp bằng nhau khi từng thành phần ở đúng vị trí bằng nhau:

\[
(a,b)=(c,d)
\iff
(a=c\land b=d).
\]

Với hai tập \(A,B\), tích Descartes là:

\[
A\times B=\{(a,b)\mid a\in A\land b\in B\}.
\]

Tích chứa tất cả cách ghép một phần tử của \(A\) với một phần tử của \(B\). Một quan hệ sẽ chọn những cặp đáp ứng điều kiện đang được mô hình hóa.

Ví dụ, \(Users\times Documents\) chứa mọi cặp người dùng–tài liệu có thể xét. Quan hệ quyền đọc chỉ giữ các cặp mà người dùng thực sự có quyền đọc tài liệu tương ứng.

## 2. Định nghĩa quan hệ hai ngôi

Một **quan hệ hai ngôi từ \(A\) đến \(B\)** là một tập con của tích Descartes:

\[
\boxed{R\subseteq A\times B.}
\]

Mỗi phần tử của \(R\) là một cặp \((a,b)\), với \(a\in A\), \(b\in B\).

Ta có hai cách viết tương đương:

\[
(a,b)\in R
\qquad\text{hoặc}\qquad
aRb.
\]

Cả hai đều đọc là “\(a\) có quan hệ \(R\) với \(b\)”. Nếu không có liên hệ:

\[
(a,b)\notin R
\qquad\text{hoặc}\qquad
\neg(aRb).
\]

Từ “hai ngôi” nói rằng quan hệ được kiểm tra trên hai vị trí đối tượng. Nó không nói quan hệ có đúng hai cặp hay mỗi đối tượng phải liên hệ với hai đối tượng khác.

### 2.1. Quan hệ trên một tập

Khi hai miền giống nhau, ta nói \(R\) là quan hệ **trên \(A\)**:

\[
R\subseteq A\times A.
\]

Ví dụ, quan hệ “không lớn hơn” trên một tập số có cả hai đối tượng là số trong cùng miền.

Trong quan hệ trên \(A\), cặp \((a,a)\) hoàn toàn hợp lệ. Việc một đối tượng có liên hệ với chính nó hay không phụ thuộc định nghĩa quan hệ.

## 3. Ví dụ đầy đủ bằng tập cặp

Cho:

\[
A=\{\text{An},\text{Bình},\text{Chi}\},
\]

\[
B=\{d_1,d_2,d_3\}.
\]

Định nghĩa quan hệ \(R\) từ \(A\) đến \(B\) là “được phép đọc”, với:

\[
R=\{(\text{An},d_1),(\text{An},d_2),(\text{Bình},d_2)\}.
\]

Đọc từng cặp:

- An được phép đọc \(d_1\).
- An được phép đọc \(d_2\).
- Bình được phép đọc \(d_2\).

Trong quan hệ đã được xác định đầy đủ này:

\[
(\text{Bình},d_1)\notin R,
\]

\[
(\text{Chi},d_2)\notin R,
\]

và không cặp nào có tài liệu \(d_3\) ở vị trí thứ hai.

### 3.1. Một đối tượng có thể xuất hiện trong nhiều cặp

An xuất hiện trong hai cặp ở vị trí đầu. Điều đó được phép: một người dùng có thể đọc nhiều tài liệu.

Tài liệu \(d_2\) xuất hiện trong hai cặp ở vị trí sau. Điều đó cũng được phép: nhiều người dùng có thể đọc cùng tài liệu.

### 3.2. Một đối tượng có thể không xuất hiện trong cặp nào

Chi thuộc miền xuất phát \(A\), nhưng không có cặp nào trong \(R\) bắt đầu bằng Chi. Tài liệu \(d_3\) thuộc tập đích \(B\), nhưng không có cặp nào kết thúc bằng \(d_3\).

Định nghĩa quan hệ không yêu cầu mọi phần tử của \(A\) hoặc \(B\) phải có liên hệ.

## 4. Cách biểu diễn bằng tập cặp

Biểu diễn tập cặp cần chỉ rõ:

1. Miền xuất phát \(A\).
2. Tập đích \(B\).
3. Ý nghĩa và thứ tự hai vị trí.
4. Những cặp thuộc \(R\), bằng liệt kê hoặc bằng điều kiện xác định.

Với một quan hệ hữu hạn, có thể liệt kê:

\[
R=\{(a_1,b_2),(a_3,b_1),\ldots\}.
\]

Thứ tự liệt kê các cặp không ảnh hưởng tập quan hệ. Viết một cặp nhiều lần cũng không tạo thêm phần tử mới:

\[
\{(a,b),(a,b)\}=\{(a,b)\}.
\]

Nhưng thứ tự bên trong cặp không được đổi tùy ý:

\[
(a,b)\quad\text{và}\quad(b,a)
\]

có thể biểu thị hai liên hệ khác nhau, hoặc cặp đảo thậm chí không thuộc đúng miền \(A\times B\).

### 4.1. Một bảng hai cột là cách liệt kê các cặp

Quan hệ quyền đọc ở trên có thể trình bày:

| Người dùng | Tài liệu |
|---|---|
| An | \(d_1\) |
| An | \(d_2\) |
| Bình | \(d_2\) |

Mỗi hàng là một cặp. Toàn bộ bảng biểu diễn tập ba cặp khi được hiểu theo ngữ nghĩa tập hợp.

Nếu một mô hình dữ liệu cần đếm số lần một liên hệ xảy ra hoặc ghi thời điểm, chỉ tập cặp này chưa chứa thông tin đó. Cần mở rộng mô hình, chẳng hạn bổ sung số lần hoặc thời gian thành dữ liệu riêng.

## 5. Xây dựng quan hệ bằng một vị từ

Một điều kiện Boolean \(P(a,b)\) có thể xác định quan hệ:

\[
R=\{(a,b)\in A\times B\mid P(a,b)\}.
\]

Khi đó:

\[
aRb\iff P(a,b)
\qquad(a\in A,b\in B).
\]

Quan hệ và vị từ là hai cách nhìn tương ứng:

- Quan hệ nêu tập các cặp làm điều kiện đúng.
- Vị từ nêu cách quyết định một cặp có thuộc quan hệ hay không.

### Ví dụ: chia hết giữa hai miền hữu hạn

Cho:

\[
A=\{1,2,3\},
\qquad
B=\{2,3,4\}.
\]

Đặt \(aRb\) khi \(a\) chia hết \(b\), tức có số nguyên \(k\) sao cho \(b=ak\). Khi ấy:

\[
R=\{
(1,2),(1,3),(1,4),
(2,2),(2,4),(3,3)
\}.
\]

Chẳng hạn, \((2,4)\in R\) vì \(4=2\cdot2\), còn \((2,3)\notin R\) vì không có số nguyên \(k\) thỏa \(3=2k\).

Điều kiện phải được đọc đúng chiều: ở đây vị trí đầu là số chia, vị trí sau là số được chia.

## 6. Quan hệ trên một miền số

Cho \(S=\{1,2,3\}\), định nghĩa:

\[
R=\{(a,b)\in S\times S\mid a\le b\}.
\]

Liệt kê:

\[
R=\{(1,1),(1,2),(1,3),(2,2),(2,3),(3,3)\}.
\]

Ta có \(1R2\) nhưng không có \(2R1\). Vì vậy, một quan hệ hai ngôi không mặc nhiên có tính đối xứng.

Ba cặp \((1,1),(2,2),(3,3)\) thuộc quan hệ vì mỗi số không lớn hơn chính nó.

Với miền vô hạn, không cần và không thể liệt kê hết từng cặp bằng một danh sách hữu hạn. Ví dụ:

\[
L=\{(m,n)\in\mathbb N\times\mathbb N\mid m<n\}
\]

là một mô tả đầy đủ bằng điều kiện. Một vài cặp mẫu chỉ minh họa, không thay thế định nghĩa của quan hệ vô hạn.

## 7. Miền xuất phát, miền thực sự có liên hệ và tập giá trị

Thuật ngữ “miền” có thể được dùng theo các quy ước khác nhau. Trong bài này, ta phân biệt rõ:

- \(A\): **miền xuất phát đã khai báo** của quan hệ từ \(A\) đến \(B\).
- \(B\): **tập đích đã khai báo**.
- \(dom(R)\): những phần tử ở vị trí đầu thực sự xuất hiện trong một cặp.
- \(ran(R)\): những phần tử ở vị trí sau thực sự xuất hiện trong một cặp.

Định nghĩa:

\[
dom(R)=\{a\in A\mid\exists b\in B,\ (a,b)\in R\},
\]

\[
ran(R)=\{b\in B\mid\exists a\in A,\ (a,b)\in R\}.
\]

Luôn có:

\[
dom(R)\subseteq A,
\qquad
ran(R)\subseteq B.
\]

Trong ví dụ quyền đọc:

\[
dom(R)=\{\text{An},\text{Bình}\},
\]

\[
ran(R)=\{d_1,d_2\}.
\]

Chi và \(d_3\) vẫn thuộc các miền đã khai báo, dù không xuất hiện trong tập cặp.

Khi đọc tài liệu khác, cần kiểm tra “domain” đang chỉ miền xuất phát hay tập \(dom(R)\). Việc nêu cả hai giúp tránh hiểu nhầm.

### 7.1. Tập cặp không luôn cho biết toàn bộ miền đã khai báo

Chỉ nhìn tập:

\[
\{(1,a)\}
\]

có thể nhận ra những phần tử đang xuất hiện, nhưng không biết liệu miền xuất phát được chọn là \(\{1\}\) hay \(\{1,2\}\), tập đích là \(\{a\}\) hay \(\{a,b\}\).

Vì thế, khi mô hình hóa quan hệ có kiểu từ \(A\) đến \(B\), cần ghi các miền bên cạnh tập cặp. Trong cách nhìn thuần tập hợp, tập cặp là đối tượng quan hệ; các miền được chọn bổ sung ngữ cảnh cho nó.

## 8. Quan hệ rỗng, quan hệ toàn phần tử và đường chéo

### 8.1. Quan hệ rỗng

\[
R=\varnothing
\]

là quan hệ từ \(A\) đến \(B\), vì tập rỗng là tập con của \(A\times B\). Không cặp nào có liên hệ:

\[
dom(R)=\varnothing,
\qquad
ran(R)=\varnothing.
\]

Điều này không buộc \(A\) hoặc \(B\) rỗng.

### 8.2. Quan hệ chứa mọi cặp

\[
R=A\times B
\]

liên hệ mọi phần tử của \(A\) với mọi phần tử của \(B\). Có thể gọi đây là quan hệ đầy đủ từ \(A\) đến \(B\).

Nếu \(A\) hoặc \(B\) rỗng, tích cũng rỗng. Khi ấy chỉ có một tập cặp có thể chọn: quan hệ rỗng.

### 8.3. Quan hệ đường chéo trên A

\[
\Delta_A=\{(a,a)\mid a\in A\}\subseteq A\times A.
\]

Nó liên hệ mỗi phần tử với chính nó và không liên hệ hai phần tử khác nhau. Đây là biểu diễn tập cặp của quan hệ bằng nhau trên \(A\).

Nếu \(A=\varnothing\), đường chéo cũng rỗng.

## 9. Số cặp và số quan hệ hữu hạn

Nếu \(|A|=m\), \(|B|=n\), thì tích có \(mn\) cặp. Mỗi quan hệ là một tập con của tích, nên:

\[
0\le|R|\le mn.
\]

Không có yêu cầu chung rằng \(|R|=m\), hoặc mỗi phần tử đầu phải xuất hiện đúng một lần.

Để chọn một quan hệ, với mỗi cặp của \(A\times B\), ta quyết định có đưa nó vào \(R\) hay không. Vì có \(mn\) quyết định độc lập, số quan hệ từ \(A\) đến \(B\) là:

\[
\boxed{2^{mn}.}
\]

Ví dụ, nếu mỗi miền có \(2\) phần tử, tích có \(4\) cặp và có \(2^4=16\) quan hệ khác nhau.

Nếu một miền rỗng, \(mn=0\), nên có \(2^0=1\) quan hệ, chính là tập rỗng. Công thức bao phủ cả trường hợp biên này.

## 10. Quan hệ khác hàm ở đâu?

Một hàm \(f:A\to B\) có thể được biểu diễn bằng đồ thị:

\[
G_f=\{(a,f(a))\mid a\in A\}\subseteq A\times B.
\]

Vì vậy, đồ thị của hàm là một quan hệ. Nhưng không phải quan hệ nào cũng là đồ thị của một hàm.

Muốn \(R\) biểu diễn một hàm xác định trên toàn bộ \(A\), cần:

\[
\forall a\in A\;\exists!b\in B,\quad(a,b)\in R.
\]

Có hai yêu cầu:

1. Mỗi \(a\) có ít nhất một đầu ra.
2. Mỗi \(a\) có nhiều nhất một đầu ra.

| Số đối tượng phía B liên hệ với một a | Quan hệ bất kỳ cho phép? | Hàm xác định trên A cho phép? |
|---|---|---|
| \(0\) | Có | Không |
| \(1\) | Có | Có |
| Nhiều hơn \(1\) | Có | Không |

Trong ví dụ quyền đọc, An có hai tài liệu và Chi không có tài liệu, nên quan hệ không là đồ thị của một hàm từ tập người dùng đã khai báo đến tập tài liệu.

Nhiều đầu vào có cùng một đầu ra vẫn được phép với hàm. Điều bị cấm là cùng một đầu vào có hai đầu ra khác nhau. Điều kiện một–một là một tính chất bổ sung, không phải định nghĩa cơ bản của hàm.

## 11. Đảo chiều cặp tạo quan hệ ngược

Từ \(R\subseteq A\times B\), định nghĩa quan hệ ngược:

\[
R^{-1}=\{(b,a)\in B\times A\mid(a,b)\in R\}.
\]

Nó mô tả cùng các liên hệ nhưng đọc từ phía đối tượng thứ hai.

Với quan hệ quyền đọc:

\[
R^{-1}=\{(d_1,\text{An}),(d_2,\text{An}),(d_2,\text{Bình})\}.
\]

Quan hệ này trả lời “tài liệu này liên hệ với những người dùng nào?” theo chiều đảo.

Ký hiệu \(R^{-1}\) ở đây không đòi \(R\) là một hàm và không bảo đảm quan hệ ngược là hàm. Một tài liệu có thể liên hệ với nhiều người dùng.

Đảo hai lần trả về quan hệ ban đầu:

\[
(R^{-1})^{-1}=R.
\]

## 12. Từ tập cặp sang bảng chỉ báo

Với \(A,B\) hữu hạn, có thể lập bảng với hàng là phần tử \(A\), cột là phần tử \(B\). Ghi \(1\) nếu cặp thuộc quan hệ, \(0\) nếu không.

Ví dụ quyền đọc:

| Người dùng / Tài liệu | \(d_1\) | \(d_2\) | \(d_3\) |
|---|---|---|---|
| An | 1 | 1 | 0 |
| Bình | 0 | 1 | 0 |
| Chi | 0 | 0 | 0 |

Mỗi ô \(1\) tương ứng đúng một cặp trong tập cặp. Bảng cũng cho thấy rõ những phần tử thuộc miền đã khai báo nhưng không có liên hệ.

Có thể hình dung mỗi cặp \((a,b)\) như một mũi tên từ \(a\) đến \(b\). Với quan hệ trên cùng một tập, cách nhìn này dẫn đến đồ thị có hướng. Dù thay cách trình bày, nội dung toán học vẫn là tập những cặp thuộc quan hệ.

## 13. Xây dựng và kiểm tra bằng mã giả

Nếu quan hệ được xác định bằng một vị từ trên các miền hữu hạn:

```text
function build_relation(A, B, predicate):
    R = empty set
    for each a in A:
        for each b in B:
            if predicate(a, b):
                add (a, b) to R
    return R
```

Thuật toán xét mọi cặp trong tích và chọn đúng các cặp làm điều kiện đúng. Nó thực hiện \(|A||B|\) lần đánh giá vị từ khi hai miền được duyệt đầy đủ.

Nếu đã có tập cặp \(R\), kiểm tra một liên hệ là kiểm tra thành viên:

```text
has_relation(a, b) = ((a, b) is in R)
```

Một cách thu thập các đối tượng liên hệ với \(a\):

```text
related = empty set
for each (x, y) in R:
    if x == a:
        add y to related
```

Định nghĩa toán học tương ứng:

\[
R[a]=\{b\in B\mid(a,b)\in R\}.
\]

Trong ví dụ:

\[
R[\text{An}]=\{d_1,d_2\},
\qquad
R[\text{Chi}]=\varnothing.
\]

Tập \(R[a]\) có thể rỗng, có một hoặc nhiều phần tử. Điều đó phản ánh đúng tính tổng quát của quan hệ.

## 14. Những nhầm lẫn thường gặp

### 14.1. Nhầm quan hệ với tích đầy đủ

\(R\subseteq A\times B\) không có nghĩa \(R=A\times B\). Tích là toàn bộ không gian cặp, quan hệ chọn một phần trong đó.

### 14.2. Nhầm hai ngôi với hai phần tử

Quan hệ hai ngôi có hai vị trí trong mỗi cặp. Nó có thể không chứa cặp nào hoặc chứa rất nhiều cặp.

### 14.3. Tự cho phép đổi thứ tự

Một cặp người dùng–tài liệu khác cặp tài liệu–người dùng. Với quan hệ trên cùng một tập, tính đối xứng vẫn cần được chứng minh hoặc đưa vào định nghĩa.

### 14.4. Cho rằng mọi phần tử phải có liên hệ

Điều kiện ấy không nằm trong định nghĩa quan hệ bất kỳ. Cần nêu thêm nếu bài toán yêu cầu mọi đối tượng đầu có ít nhất một đối tượng liên hệ.

### 14.5. Nhầm tập đích với tập giá trị thực sự

\(B\) có thể chứa đối tượng không xuất hiện trong \(ran(R)\). Tương tự, \(A\) có thể lớn hơn \(dom(R)\).

### 14.6. Coi mọi quan hệ ngược là hàm ngược

Đảo cặp luôn tạo được một quan hệ. Để là hàm trên một miền đã chọn, nó còn phải đáp ứng điều kiện tồn tại duy nhất của đầu ra.

## 15. Bài tập có lời giải

### Bài 1: Đọc tập cặp

Cho \(A=\{1,2,3\}\), \(B=\{a,b\}\), \(R=\{(1,a),(1,b),(3,b)\}\). Có \(1Rb\), \(2Ra\), \(3Rb\) không?

**Lời giải:** lần lượt là Có, Không, Có, theo việc các cặp tương ứng có nằm trong \(R\) hay không.

### Bài 2: Tìm miền thực sự có liên hệ

Với quan hệ ở bài 1, tính \(dom(R)\) và \(ran(R)\).

**Lời giải:** \(dom(R)=\{1,3\}\), \(ran(R)=\{a,b\}\). Phần tử \(2\) thuộc miền xuất phát nhưng không có cặp bắt đầu bằng nó.

### Bài 3: Xây quan hệ bằng điều kiện

Cho \(S=\{0,1,2\}\), đặt \(xRy\) khi \(x+y=2\). Liệt kê \(R\).

**Lời giải:**

\[
R=\{(0,2),(1,1),(2,0)\}.
\]

Mỗi cặp phải có cả hai thành phần thuộc \(S\) và thỏa tổng bằng \(2\).

### Bài 4: Có phải hàm không?

Quan hệ ở bài 1 có biểu diễn một hàm từ \(A\) đến \(B\) không?

**Lời giải:** không. Đầu vào \(1\) có hai đầu ra khác nhau, còn đầu vào \(2\) không có đầu ra. Cả tính duy nhất lẫn yêu cầu xác định trên toàn \(A\) đều không được đáp ứng.

### Bài 5: Quan hệ rỗng

Nếu \(A\ne\varnothing\) và \(B\ne\varnothing\), \(R=\varnothing\) có vẫn là quan hệ từ \(A\) đến \(B\) không?

**Lời giải:** có. Tập rỗng là tập con của mọi tích. Tuy nhiên, nó không biểu diễn hàm xác định trên toàn \(A\) không rỗng vì mọi đầu vào đều thiếu đầu ra.

### Bài 6: Đảo cặp

Với \(R=\{(1,a),(2,a),(2,b)\}\), viết \(R^{-1}\).

**Lời giải:**

\[
R^{-1}=\{(a,1),(a,2),(b,2)\}.
\]

Phải đổi vị trí trong từng cặp, không chỉ đổi thứ tự liệt kê các cặp.

### Bài 7: Đếm quan hệ

Nếu \(|A|=2\), \(|B|=3\), có bao nhiêu quan hệ từ \(A\) đến \(B\)?

**Lời giải:** tích có \(2\cdot3=6\) cặp. Mỗi quan hệ là một tập con, nên có \(2^6=64\) quan hệ.

### Bài 8: Quan hệ và đối xứng

Trên \(S=\{1,2,3\}\), quan hệ \(aRb\iff a\le b\) có bảo đảm \(aRb\Rightarrow bRa\) không?

**Lời giải:** không. \(1R2\) đúng nhưng \(2R1\) sai. Quan hệ hai ngôi không mặc nhiên đối xứng.

## 16. Điều cần giữ khi mô hình hóa quan hệ

Quan hệ hai ngôi là tập các cặp có thứ tự nằm trong một tích Descartes. Miền xuất phát, tập đích và ý nghĩa từng vị trí phải rõ ràng; bản thân tập cặp cho biết những liên hệ nào có mặt.

Khi đọc một quan hệ, hãy kiểm tra cặp cụ thể, các phần tử có thể không xuất hiện và số đối tượng liên hệ với từng đầu vào. Từ mô hình cơ bản này, ta có thể tiếp tục nghiên cứu tính chất của quan hệ, các lớp tương đương, thứ tự và hàm bằng những điều kiện chính xác trên tập cặp.