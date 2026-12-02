# Biểu diễn quan hệ bằng bảng, ma trận và đồ thị

Một quan hệ nhị phân cho biết những cặp đối tượng nào có liên hệ theo một ý nghĩa đã định nghĩa. Cùng một quan hệ có thể được viết thành danh sách cặp, bảng thành viên, ma trận 0–1 hoặc đồ thị có hướng.

Mỗi cách làm nổi bật một loại thông tin: bảng dễ đối chiếu bản ghi, ma trận làm rõ mọi cặp có thể có, còn đồ thị giúp nhìn hướng liên hệ và các mẫu kết nối. Muốn chuyển đổi đúng, phải giữ nguyên miền, thứ tự hai vị trí của cặp và ý nghĩa của từng hàng, cột hoặc cạnh.

Bài học thuộc chương **Quan hệ**, kết nối mô hình tập hợp với các cách biểu diễn dữ liệu thường gặp trong khoa học máy tính.

## 1. Nhắc lại quan hệ nhị phân

Cho hai tập \(A,B\). Một quan hệ từ \(A\) đến \(B\) là một tập con:

\[
R\subseteq A\times B.
\]

Viết \(aRb\) hoặc \((a,b)\in R\) để nói đối tượng \(a\) có quan hệ với đối tượng \(b\).

Cặp có thứ tự nên \((a,b)\) và \((b,a)\) có thể mang ý nghĩa khác nhau. Nếu \(R\) là “theo dõi”, việc An theo dõi Bình không tự bảo đảm Bình theo dõi An.

Khi hai miền giống nhau, \(R\subseteq A\times A\) được gọi là quan hệ trên \(A\). Trường hợp này thuận tiện để dùng một đồ thị có cùng tập đỉnh ở cả hai vai trò.

### Dữ kiện cần giữ trong mọi biểu diễn

- Tập đối tượng ở vị trí thứ nhất.
- Tập đối tượng ở vị trí thứ hai.
- Ý nghĩa của quan hệ.
- Những cặp thực sự thuộc quan hệ.

Chỉ có danh sách cặp có thể không cho biết toàn bộ đối tượng của miền, vì một đối tượng không tham gia cặp nào sẽ không xuất hiện trong danh sách.

## 2. Ví dụ xuyên suốt

Cho:

\[
X=\{a,b,c\},
\]

và quan hệ trên \(X\):

\[
R=\{(a,a),(a,b),(b,c),(c,b)\}.
\]

Quan hệ có bốn cặp. Không có quy tắc ngầm thêm các cặp khác. Chẳng hạn, từ \((a,b)\in R\) và \((b,c)\in R\), chưa được tự thêm \((a,c)\).

Trong các phần tiếp theo, thứ tự hàng và cột của \(X\) được chọn là \(a,b,c\). Tập hợp không có thứ tự nội tại; đây là thứ tự ta chọn để xây một biểu diễn cụ thể.

## 3. Bảng các cặp thuộc quan hệ

Một bảng có thể liệt kê một dòng cho mỗi cặp thuộc \(R\):

| Vị trí thứ nhất | Vị trí thứ hai |
|---|---|
| a | a |
| a | b |
| b | c |
| c | b |

Bảng này chỉ ghi những cặp có mặt. Một dòng tương ứng với một phần tử của \(R\).

Đổi thứ tự các dòng không làm đổi quan hệ. Viết lặp cùng một dòng cũng không tạo phần tử mới trong mô hình tập hợp, dù một hệ thống lưu bản ghi có thể cần xử lý sự lặp ở mức dữ liệu.

### Thông tin miền phải được cung cấp riêng

Nếu miền được mở rộng thành \(X'=\{a,b,c,d\}\) nhưng vẫn dùng đúng bốn cặp trên, bảng cặp không xuất hiện ký hiệu \(d\). Tuy vậy, \(d\) vẫn là một đối tượng cần được giữ nếu đang mô tả quan hệ trên \(X'\).

Các cặp cho biết nội dung của quan hệ; khai báo miền cho biết những đối tượng nào đang được xét và quan hệ có kiểu từ đâu đến đâu.

## 4. Bảng thành viên và ma trận 0–1

Bảng thành viên bố trí một miền theo hàng và miền còn lại theo cột. Ô tương ứng với \((a,b)\) ghi có hoặc không tùy cặp đó thuộc \(R\) hay không.

Với ví dụ xuyên suốt:

| R | a | b | c |
|---|---|---|---|
| a | Có | Có | Không |
| b | Không | Không | Có |
| c | Không | Có | Không |

Thay “Có” bằng 1, “Không” bằng 0, ta có ma trận quan hệ:

\[
M_R=
\begin{pmatrix}
1&1&0\\
0&0&1\\
0&1&0
\end{pmatrix}.
\]

### Quy ước hàng–cột

Cho:

\[
A=\{a_1,\ldots,a_m\},
\qquad
B=\{b_1,\ldots,b_n\}.
\]

Theo thứ tự đã chọn:

\[
(M_R)_{ij}=
\begin{cases}
1 & \text{nếu }(a_i,b_j)\in R,\\
0 & \text{nếu }(a_i,b_j)\notin R.
\end{cases}
\]

Hàng chọn phần tử ở vị trí thứ nhất, cột chọn phần tử ở vị trí thứ hai. Ma trận có kích thước \(m\times n\), không bắt buộc vuông.

Trong mô hình đầy đủ này, ô 0 có nghĩa cặp không thuộc quan hệ, không phải “chưa biết”. Nếu dữ liệu có trạng thái chưa biết, phải mô hình hóa thông tin đó riêng.

## 5. Đọc ma trận đúng hướng

Trong \(M_R\) của ví dụ:

- Ô hàng \(a\), cột \(b\) bằng 1 nên \((a,b)\in R\).
- Ô hàng \(b\), cột \(a\) bằng 0 nên \((b,a)\notin R\).
- Ô hàng \(c\), cột \(b\) bằng 1 nên \((c,b)\in R\).

Đọc một cột như một hàng có thể biến quan hệ thành chiều ngược lại.

Ma trận chuyển vị \(M_R^{\mathsf T}\) đổi hàng thành cột. Nếu quan hệ ngược được định nghĩa bởi:

\[
R^{-1}=\{(b,a):(a,b)\in R\},
\]

thì, với thứ tự miền tương ứng:

\[
M_{R^{-1}}=M_R^{\mathsf T}.
\]

Đây là một phép đổi quan hệ, khác với việc chỉ đổi vị trí hiển thị của các đối tượng.

### Đổi thứ tự nhãn

Nếu dùng thứ tự \(c,a,b\) thay cho \(a,b,c\), các ô phải được sắp lại theo nhãn mới. Bảng số có thể thay đổi nhưng quan hệ vẫn giữ nguyên.

Vì vậy, một ma trận số không kèm thứ tự hàng và cột chưa mô tả đủ quan hệ trên các đối tượng có tên. Các nhãn là một phần của quy ước giải mã.

## 6. Đồ thị có hướng của quan hệ trên một tập

Với \(R\subseteq X\times X\):

- Mỗi phần tử của \(X\) là một đỉnh.
- Mỗi cặp \((x,y)\in R\) là một cạnh có hướng từ \(x\) đến \(y\).
- Cặp \((x,x)\) tạo một khuyên tại đỉnh \(x\).

Đồ thị của ví dụ có các cạnh:

```text
a → a
a → b
b → c
c → b
```

Có thể vẽ:

```mermaid
flowchart LR
    a((a)) --> a
    a --> b((b))
    b --> c((c))
    c --> b
```

Các đỉnh có thể được đặt ở nhiều vị trí trên hình mà không làm thay đổi quan hệ. Ý nghĩa nằm ở nhãn đỉnh, chiều cạnh và việc có khuyên hay không, không nằm ở vị trí trái–phải của đỉnh trên trang.

Mô hình ở đây có nhiều nhất một cạnh cho mỗi cặp có thứ tự, vì quan hệ là một tập. Nếu cần số lần tương tác hoặc trọng số, phải lưu thêm thông tin ngoài việc cặp có thuộc quan hệ hay không.

## 7. Đọc hàng, cột và cạnh theo cùng một ý nghĩa

Với ma trận có hàng là nguồn và cột là đích:

- Các ô 1 trên hàng \(x\) chỉ những đỉnh có cạnh đi từ \(x\) đến.
- Các ô 1 trên cột \(y\) chỉ những đỉnh có cạnh đi vào \(y\).

Trong ví dụ:

| Đỉnh | Đỉnh nhận cạnh từ nó | Đỉnh có cạnh đi vào nó |
|---|---|---|
| a | a, b | a |
| b | c | a, c |
| c | b | b |

Số ô 1 trên một hàng là bậc ra, số ô 1 trên một cột là bậc vào của đỉnh tương ứng trong đồ thị này. Một khuyên đóng góp một vào bậc ra và một vào bậc vào.

Một hàng toàn 0 chỉ cho biết không có cạnh đi ra. Đỉnh vẫn có thể có cạnh đi vào. Để một đỉnh cô lập, cả hàng và cột tương ứng phải toàn 0.

### Cạnh trực tiếp khác đường đi

Trong ví dụ có đường đi hai cạnh \(a\rightarrow b\rightarrow c\), nhưng không có cạnh \(a\rightarrow c\). Do đó \((a,c)\notin R\).

Quan hệ “đi đến được qua một đường đi” là một quan hệ khác được xây từ đồ thị. Không nên đọc mọi đường đi như thể nó đã là một cặp của quan hệ ban đầu.

## 8. Quan hệ giữa hai miền khác nhau

Cho:

\[
U=\{An,Bình\},
\qquad
P=\{read,write,admin\},
\]

và quan hệ cấp quyền:

\[
G=\{(An,read),(An,write),(Bình,read)\}
\subseteq U\times P.
\]

Bảng thành viên:

| Người dùng / Quyền | read | write | admin |
|---|---|---|---|
| An | 1 | 1 | 0 |
| Bình | 1 | 0 | 0 |

Ma trận có kích thước \(2\times3\):

\[
M_G=
\begin{pmatrix}
1&1&0\\
1&0&0
\end{pmatrix}.
\]

Một đồ thị hai phía giữ một nhóm đỉnh cho người dùng và một nhóm cho quyền:

```mermaid
flowchart LR
    subgraph Users[Người dùng]
        u1[An]
        u2[Bình]
    end
    subgraph Permissions[Quyền]
        p1[read]
        p2[write]
        p3[admin]
    end
    u1 --> p1
    u1 --> p2
    u2 --> p1
```

Đỉnh `admin` vẫn được vẽ dù không có cạnh đi vào, vì nó thuộc miền quyền đang xét.

### Khi hai miền có phần tử cùng nhãn

Giả sử \(A=\{1,2\}\), \(B=\{1,3\}\). Nếu dùng biểu diễn hai phía, cần phân biệt đỉnh “1 ở phía A” với đỉnh “1 ở phía B”. Cặp \((1,1)\in A\times B\) nối hai vai trò đó, không phải khuyên trong đồ thị hai phía.

Nếu bài toán thực sự là một quan hệ trên cùng một tập, có thể dùng một tập đỉnh chung và biểu diễn \((1,1)\) bằng khuyên. Cách vẽ phụ thuộc vào kiểu quan hệ đã chọn, nên không được nhập hai vai trò chỉ vì nhãn giống nhau.

## 9. Chuyển đổi giữa các biểu diễn

### 9.1. Từ bảng cặp sang ma trận

1. Ghi đầy đủ hai miền và chọn thứ tự hàng, cột.
2. Khởi tạo mọi ô bằng 0.
3. Với mỗi \((a_i,b_j)\in R\), đặt ô \((i,j)\) bằng 1.

Mỗi cặp được đặt đúng một vị trí, kể cả khi nó xuất hiện lặp trong một nguồn dữ liệu thô.

### 9.2. Từ ma trận sang bảng cặp

Với từng ô 1 ở hàng \(i\), cột \(j\), đưa \((a_i,b_j)\) vào quan hệ. Các ô 0 không tạo cặp.

Nếu chuyển sang đồ thị trên cùng miền, mỗi ô 1 tạo một mũi tên từ nhãn hàng đến nhãn cột. Ô 1 trên đường chéo tạo khuyên.

### 9.3. Từ đồ thị sang ma trận

Giữ thứ tự đỉnh đã chọn. Nếu có cạnh từ \(x_i\) đến \(x_j\), đặt \(M_{ij}=1\); nếu không có, đặt 0.

Phải giữ cả đỉnh không có cạnh. Nếu bỏ một đỉnh cô lập trước khi tạo ma trận, ta đã thay đổi miền đang mô tả.

### Vì sao chuyển đổi không làm mất cặp?

Theo quy tắc, một ô bằng 1 khi và chỉ khi cặp tương ứng thuộc quan hệ. Một cạnh xuất hiện cũng theo đúng điều kiện ấy. Vì vậy ba biểu diễn mã hóa cùng các phát biểu thành viên, với điều kiện miền và các nhãn được giữ nhất quán.

## 10. Đọc một số tính chất quan hệ từ biểu diễn

Phần này xét \(R\subseteq X\times X\), với ma trận dùng cùng thứ tự \(X\) cho hàng và cột.

| Tính chất | Điều kiện trên ma trận | Dấu hiệu trên đồ thị |
|---|---|---|
| Phản xạ | Mọi ô đường chéo bằng 1 | Mọi đỉnh có khuyên |
| Phi phản xạ | Mọi ô đường chéo bằng 0 | Không đỉnh nào có khuyên |
| Đối xứng | \(M_{ij}=M_{ji}\) với mọi \(i,j\) | Mỗi cạnh có cạnh ngược tương ứng |
| Phản đối xứng | Nếu \(M_{ij}=M_{ji}=1\) thì \(i=j\) | Không có hai đỉnh khác nhau nối hai chiều |
| Bắc cầu | \(M_{ij}=M_{jk}=1\Rightarrow M_{ik}=1\) | Mỗi đường đi hai cạnh có cạnh trực tiếp nối đầu đến cuối |

Phản đối xứng không có nghĩa mọi cạnh đều phải một chiều theo cách cấm khuyên. Khuyên vẫn được phép; điều bị cấm là hai cạnh ngược nhau giữa hai đỉnh khác nhau.

Với ví dụ xuyên suốt:

- Không phản xạ vì thiếu \((b,b)\), \((c,c)\).
- Không phi phản xạ vì có \((a,a)\).
- Không đối xứng vì có \((a,b)\) nhưng không có \((b,a)\).
- Không phản đối xứng vì \((b,c)\) và \((c,b)\) cùng có, trong khi \(b\ne c\).
- Không bắc cầu vì có \((a,b),(b,c)\) nhưng thiếu \((a,c)\).

Một phản ví dụ đủ bác bỏ một tính chất phổ quát. Muốn khẳng định tính chất đúng bằng biểu diễn hữu hạn, phải kiểm tra toàn bộ những vị trí hoặc tổ hợp liên quan.

Không nên dùng các dấu hiệu đường chéo của quan hệ trên một tập cho ma trận chữ nhật giữa hai miền khác nhau mà chưa xác định một cách đồng nhất hai vai trò.

## 11. Quan hệ rỗng và miền rỗng

Nếu \(R=\varnothing\) nhưng \(X\ne\varnothing\), ma trận quan hệ trên \(X\) có toàn ô 0. Đồ thị vẫn có toàn bộ đỉnh trong \(X\), nhưng không có cạnh nào.

Điều này khác với đồ thị không có đỉnh. Một bảng cặp rỗng không đủ để phân biệt hai tình huống nếu thiếu khai báo miền.

Với quan hệ từ \(A\) đến \(B\), nếu một miền rỗng thì \(A\times B=\varnothing\), nên chỉ có quan hệ rỗng. Ma trận có thể được xem là có kích thước \(0\times|B|\) hoặc \(|A|\times0\), tùy miền nào rỗng. Các khai báo kích thước vẫn giữ thông tin kiểu của quan hệ.

Một hệ quả của cách nhìn ma trận: với \(|A|=m,|B|=n\), có \(mn\) ô, mỗi ô chọn độc lập 0 hoặc 1. Vì vậy có:

\[
2^{mn}
\]

quan hệ khác nhau từ \(A\) đến \(B\). Khi một miền rỗng, công thức cho đúng một quan hệ.

## 12. Biểu diễn một quan hệ vô hạn

Một bảng hoặc hình hữu hạn thường chỉ trình bày được một phần của quan hệ vô hạn. Khi đó nên kết hợp với quy tắc xác định cặp.

Ví dụ, trên \(\mathbb N=\{0,1,2,\ldots\}\), đặt:

\[
xRy\quad\Longleftrightarrow\quad x\le y.
\]

Bảng con trên miền \(\{0,1,2\}\) là:

\[
\begin{pmatrix}
1&1&1\\
0&1&1\\
0&0&1
\end{pmatrix}.
\]

Đây là biểu diễn của phần hạn chế của quan hệ lên ba đối tượng, không phải toàn bộ quan hệ trên \(\mathbb N\).

Để chứng minh một tính chất trên toàn miền vô hạn, cần lập luận từ điều kiện \(x\le y\) hoặc một mô tả tổng quát khác. Kiểm tra một góc hữu hạn của ma trận chưa bao phủ mọi cặp.

## 13. Chọn biểu diễn cho một mục đích tính toán

Với các miền hữu hạn, một số lựa chọn thường gặp là:

| Biểu diễn | Thông tin được lưu trực tiếp | Điểm thuận lợi |
|---|---|---|
| Bảng cặp | Những cặp thuộc quan hệ | Dễ nhập, trao đổi và liệt kê cặp có mặt |
| Ma trận | Một ô cho mỗi cặp có thể có | Dễ kiểm tra một cặp bằng chỉ số hàng, cột |
| Danh sách kề | Với mỗi nguồn, các đích liên quan | Dễ duyệt những liên hệ đi ra từ một đối tượng |
| Hình đồ thị | Đỉnh và cạnh theo bố trí trực quan | Dễ nhận ra mẫu kết nối trong ví dụ nhỏ |

Nếu có \(m\) đối tượng hàng và \(n\) đối tượng cột, ma trận dùng \(mn\) ô. Một bảng cặp chỉ cần ghi các cặp có mặt, cùng thông tin miền. Với quan hệ có ít cặp so với \(mn\), lựa chọn này có thể tránh việc ghi nhiều ô 0.

Trong mô hình mảng với ánh xạ nhãn sang chỉ số đã có, kiểm tra một ô ma trận là truy cập trực tiếp. Trong bảng cặp chưa có chỉ mục, có thể phải tìm qua nhiều dòng. Danh sách kề giúp lấy các đích của một nguồn mà không quét mọi cột; cách kiểm tra riêng một cặp còn phụ thuộc cấu trúc lưu danh sách đó.

Hình vẽ phù hợp cho hiểu và trao đổi ý tưởng. Để máy tính xử lý, vẫn cần một biểu diễn dữ liệu có quy tắc mã hóa rõ ràng.

## 14. Những lỗi thường gặp

### Đảo hàng và cột

Nếu hàng là nguồn, cột là đích, ô hàng \(a\), cột \(b\) biểu diễn \(aRb\). Đọc ngược sẽ thay quan hệ bằng chiều đảo trong những trường hợp không đối xứng.

### Bỏ đỉnh không có cạnh

Một đối tượng thuộc miền vẫn cần được giữ dù nó không xuất hiện trong cặp nào. Miền không được suy hoàn toàn từ các cặp đã ghi.

### Vẽ cạnh không hướng cho quan hệ bất kỳ

Một đường không hướng thường gợi hai chiều được đối xử như nhau. Với quan hệ không đối xứng, cần mũi tên để giữ đúng thông tin. Nếu dùng cạnh không hướng cho quan hệ đối xứng, phải nói rõ quy ước đó.

### Nhầm đường đi với cặp thuộc quan hệ

Có đường đi \(a\rightarrow b\rightarrow c\) chưa bảo đảm cạnh \(a\rightarrow c\). Tính bắc cầu, nếu cần, là một điều kiện phải kiểm tra hoặc chứng minh.

### Quên khuyên

Một cặp \((a,a)\) không xuất hiện như một đường nối hai đỉnh khác nhau, nhưng vẫn là cạnh có ý nghĩa và ô 1 trên đường chéo.

### Đọc ma trận mà không giữ nhãn

Hai ma trận số khác nhau có thể biểu diễn cùng quan hệ dưới hai thứ tự nhãn. Hai ma trận số giống nhau cũng có thể biểu diễn các quan hệ trên những đối tượng khác nhau. Cần đọc cả dữ liệu nhãn lẫn ô số.

## 15. Bài tập có lời giải

### Bài 1: Từ cặp sang ma trận

Cho \(X=\{1,2\}\), theo thứ tự 1, 2, và \(R=\{(1,2),(2,2)\}\). Viết ma trận và mô tả đồ thị.

**Lời giải:**

\[
M_R=\begin{pmatrix}0&1\\0&1\end{pmatrix}.
\]

Đồ thị có cạnh \(1\rightarrow2\) và một khuyên tại 2.

### Bài 2: Từ ma trận chữ nhật sang cặp

Cho hàng là \(a,b\), cột là \(x,y,z\), với:

\[
M=\begin{pmatrix}1&0&1\\0&1&0\end{pmatrix}.
\]

**Lời giải:** Quan hệ là \(\{(a,x),(a,z),(b,y)\}\). Ma trận \(2\times3\) mô tả quan hệ từ miền hai phần tử đến miền ba phần tử.

### Bài 3: Hàng toàn 0

Một đỉnh có hàng ma trận toàn 0. Có thể kết luận đỉnh cô lập không?

**Lời giải:** Chưa. Hàng toàn 0 chỉ nói không có cạnh đi ra. Phải kiểm tra cả cột để biết có cạnh đi vào hay không. Đỉnh cô lập cần cả hàng và cột toàn 0.

### Bài 4: Đường đi hai cạnh

Cho \(R=\{(a,b),(b,c)\}\). Việc có đường đi từ \(a\) đến \(c\) có làm \((a,c)\in R\) không?

**Lời giải:** Không. Quan hệ được cho chỉ có hai cặp. Nếu muốn biểu diễn sự đi đến được qua đường đi, cần định nghĩa quan hệ tương ứng riêng. Quan hệ ban đầu này cũng không bắc cầu.

### Bài 5: Trùng nhãn ở hai phía

Với \(A=\{1,2\}\), \(B=\{1,3\}\), tại sao trong đồ thị hai phía cặp \((1,1)\) không được vẽ thành khuyên?

**Lời giải:** Hai vị trí giữ hai vai trò: phần tử 1 của miền nguồn và phần tử 1 của miền đích. Đồ thị hai phía biểu diễn chúng bằng hai đỉnh theo vai trò, nên cạnh nối từ phía A sang phía B. Khuyên chỉ phù hợp nếu đã chọn biểu diễn trên một tập đỉnh chung theo mô hình khác.

### Bài 6: Đếm quan hệ

Có bao nhiêu quan hệ từ một tập 2 phần tử đến một tập 3 phần tử?

**Lời giải:** Có 6 cặp có thể có. Mỗi cặp độc lập được chọn có hoặc không trong quan hệ, nên có \(2^6=64\) quan hệ.

## 16. Kiểm tra tính nhất quán khi chuyển biểu diễn

Hãy chọn một vài cặp cụ thể và đối chiếu: cặp thuộc bảng phải có ô 1 và cạnh đúng hướng; cặp không thuộc phải có ô 0 và không có cạnh tương ứng. Sau đó kiểm tra các khuyên, đối tượng không có cạnh và đầy đủ nhãn của hai miền.

Quy tắc cốt lõi là giữ nguyên điều kiện \((a,b)\in R\). Khi hàng, cột, cặp và hướng cạnh cùng mã hóa đúng điều kiện đó, các biểu diễn trở thành những cách nhìn bổ sung của cùng một quan hệ.