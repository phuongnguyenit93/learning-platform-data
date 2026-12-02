# Quan hệ, tính tương đương và quan hệ thứ tự

Trong một hệ thống học tập, ta có thể hỏi “hai sinh viên có cùng lớp không?”, “môn A có phải học trước môn B không?” hoặc “quyền của vai trò X có nằm trong quyền của vai trò Y không?”. Đây đều là câu hỏi về **mối liên hệ giữa các đối tượng**. Một số mối liên hệ cho phép gom đối tượng thành nhóm tương đương; một số khác cho phép xếp trước–sau nhưng có thể để lại những cặp **không so sánh được**.

Lý thuyết **quan hệ (relations)** là một phần của toán học rời rạc, cung cấp ngôn ngữ chính xác để mô tả các tình huống này. Nó nối trực tiếp **logic** với **tập hợp**, **đồ thị**, **thuật toán**, **cấu trúc dữ liệu** và các hệ thống thật như cơ sở dữ liệu, bộ lập lịch và mạng máy tính.

Sau bài học, người đọc có thể nhận diện tính chất của quan hệ; chứng minh một quan hệ là tương đương hoặc thứ tự; tính lớp tương đương và phân hoạch; phân biệt thứ tự bộ phận với thứ tự toàn phần; diễn giải biểu đồ Hasse và lựa chọn cấu trúc dữ liệu/thuật toán khi triển khai.

## 1. Quan hệ là gì?

### 1.1. Tích Descartes và quan hệ hai ngôi

Cho hai tập hợp \(A\) và \(B\). **Tích Descartes** là tập các cặp có thứ tự:

\[
A\times B=\{(a,b)\mid a\in A,\ b\in B\}.
\]

Một **quan hệ hai ngôi** từ \(A\) đến \(B\) là một tập con \(R\subseteq A\times B\). Ký hiệu \(aRb\) có nghĩa \((a,b)\in R\). Nếu \(A=B\), ta nói đó là một quan hệ **trên** \(A\).

Ví dụ:

\[
A=\{1,2,3\},\quad B=\{x,y\},
\quad R=\{(1,x),(2,x),(3,y)\}.
\]

Ở đây, \(1Rx\) đúng, còn \(1Ry\) sai. **Thứ tự phần tử trong cặp có ý nghĩa**: từ \((1,x)\in R\) không được suy ra \((x,1)\in R\). Với quan hệ trên cùng một tập, việc \((a,b)\) và \((b,a)\) có cùng thuộc quan hệ hay không sẽ quyết định tính đối xứng.

Các quan hệ có thể mô tả nhiều điều:

- **Cùng nhóm:** hai tài khoản cùng thuộc một đơn vị.
- **Lớn hơn hoặc bằng:** \(a\geq b\) giữa hai số.
- **Chia hết:** \(a\mid b\) khi tồn tại số nguyên \(k\) sao cho \(b=ak\).
- **Phụ thuộc:** tác vụ A phải hoàn thành trước tác vụ B.
- **Có liên kết:** trang web A có đường dẫn tới trang B.

Quan hệ **không nhất thiết là hàm**. Một hàm \(f:A\to B\) phải gán cho mỗi \(a\in A\) đúng một \(b\in B\). Trong quan hệ tổng quát, một \(a\) có thể liên hệ với không, một hoặc nhiều phần tử \(b\). Ví dụ “sinh viên đăng ký môn học” thường là quan hệ nhiều–nhiều.

### 1.2. Ba cách biểu diễn quan hệ hữu hạn

Giả sử \(A=\{1,2,3\}\) và

\[
R=\{(1,1),(1,2),(2,2),(3,3)\}.
\]

**Cách 1 – Liệt kê cặp:** biểu diễn trực tiếp như tập \(R\) ở trên. Cách này dễ kiểm tra các cặp riêng lẻ, nhưng với dữ liệu lớn sẽ khó đọc.

**Cách 2 – Ma trận quan hệ:** theo thứ tự hàng/cột \(1,2,3\), ô \((i,j)\) bằng 1 khi \(iRj\), ngược lại bằng 0:

\[
M_R=
\begin{pmatrix}
1&1&0\\
0&1&0\\
0&0&1
\end{pmatrix}.
\]

**Cách 3 – Đồ thị có hướng:** mỗi phần tử là một đỉnh; mỗi cặp \((a,b)\) là cung \(a\to b\). Quan hệ trên có ba khuyên tại \(1,2,3\) và một cung \(1\to2\). Đồ thị giúp quan sát đường đi, chu trình và các mối phụ thuộc.

~~~text
Đỉnh:         1         2         3
Cung:         1 -> 1    2 -> 2    3 -> 3
              1 ------> 2
~~~

Nếu có \(n\) phần tử, ma trận dùng \(n^2\) ô ngay cả khi số cặp rất ít. Danh sách các cặp hoặc danh sách kề thường chỉ cần dung lượng bậc \(O(n+m)\) để mô tả đồ thị, với \(m\) là số cặp/cung, tùy cách triển khai. Vì vậy cách biểu diễn ảnh hưởng trực tiếp tới chi phí bộ nhớ và thao tác trên quan hệ.

## 2. Các tính chất cơ bản của quan hệ

Cho \(R\subseteq A\times A\). Các tính chất sau được định nghĩa bằng **lượng từ logic**, nên phải kiểm tra với *mọi* phần tử liên quan trong \(A\), không chỉ vài ví dụ thuận lợi.

| Tính chất | Định nghĩa | Cách nhận biết trên đồ thị |
| --- | --- | --- |
| **Phản xạ (reflexive)** | \(\forall a\in A,\ aRa\) | Mỗi đỉnh có khuyên |
| **Phi phản xạ (irreflexive)** | \(\forall a\in A,\ \neg(aRa)\) | Không đỉnh nào có khuyên |
| **Đối xứng (symmetric)** | \(aRb\Rightarrow bRa\) | Mỗi cung \(a\to b\) có cung ngược |
| **Phản đối xứng (antisymmetric)** | \(aRb\land bRa\Rightarrow a=b\) | Không có cặp cung hai chiều giữa hai đỉnh *khác nhau* |
| **Bất đối xứng (asymmetric)** | \(aRb\Rightarrow\neg(bRa)\) | Không có khuyên hoặc cặp cung ngược |
| **Bắc cầu (transitive)** | \(aRb\land bRc\Rightarrow aRc\) | Đường đi hai cung bắt buộc có cung nối trực tiếp |

### 2.1. Phản xạ khác phi phản xạ

Quan hệ \(\leq\) trên các số nguyên là phản xạ vì \(a\leq a\) luôn đúng. Quan hệ \(<\) là phi phản xạ vì không số nào nhỏ hơn chính nó.

Một quan hệ có thể **không phản xạ mà cũng không phi phản xạ**. Ví dụ trên \(A=\{1,2\}\), quan hệ \(R=\{(1,1)\}\) có khuyên tại 1 nhưng thiếu khuyên tại 2: nó không thỏa điều kiện “tất cả có khuyên”, cũng không thỏa điều kiện “không có khuyên”.

### 2.2. Đối xứng không phải phản đối xứng

Quan hệ “có cùng ngày sinh” là đối xứng: nếu A cùng ngày sinh với B, B cũng cùng ngày sinh với A.

Quan hệ \(\leq\) là phản đối xứng: nếu \(a\leq b\) và \(b\leq a\) thì \(a=b\). **Phản đối xứng không nói rằng khi \(aRb\) thì không thể có \(bRa\)**; nó chỉ cấm trường hợp cả hai đúng với hai phần tử khác nhau.

Quan hệ bằng nhau \(=\) vừa **đối xứng**, vừa **phản đối xứng**, vì nếu \(a=b\) thì cả hai chiều đúng và luôn có \(a=b\). Đây là ví dụ bác bỏ suy luận sai rằng hai tính chất là phủ định của nhau.

Quan hệ \(<\) có tính **bất đối xứng**: nếu \(a<b\) thì không thể \(b<a\). Mọi quan hệ bất đối xứng đều phi phản xạ và phản đối xứng; chiều ngược lại không luôn đúng.

### 2.3. Bắc cầu: suy ra một liên hệ mới

Quan hệ \(\leq\) bắc cầu vì \(a\leq b\) và \(b\leq c\) thì \(a\leq c\).

Xét \(A=\{1,2,3\}\), \(R=\{(1,2),(2,3)\}\). Từ \(1R2\) và \(2R3\) phải suy ra \(1R3\) nếu \(R\) bắc cầu. Nhưng cặp \((1,3)\) không có trong \(R\), nên **R không bắc cầu**. Chỉ cần một phản ví dụ là đủ chứng minh một tính chất dạng “với mọi” bị vi phạm.

Lưu ý: nếu **không có** cặp \(aRb,bRc\) nào thỏa tiền đề, điều kiện kéo theo bắc cầu vẫn đúng (*đúng một cách hiển nhiên* do tiền đề sai). Không được tự kết luận “thiếu đường đi hai bước thì không bắc cầu”.

### 2.4. Bảng so sánh nhanh

Các ví dụ xét trên tập có ít nhất hai phần tử và dùng ý nghĩa thông thường.

| Quan hệ | Phản xạ | Đối xứng | Phản đối xứng | Bắc cầu |
| --- | :---: | :---: | :---: | :---: |
| Bằng nhau \(a=b\) | Có | Có | Có | Có |
| Nhỏ hơn hoặc bằng \(a\leq b\) trên \(\mathbb Z\) | Có | Không | Có | Có |
| Nhỏ hơn \(a<b\) trên \(\mathbb Z\) | Không | Không | Có | Có |
| Cùng phần dư modulo 3 | Có | Có | Không | Có |
| Khác nhau \(a\ne b\) | Không | Có | Không | Không (nói chung) |
| Chia hết \(a\mid b\) trên các số nguyên dương | Có | Không | Có | Có |

Tính chất có thể thay đổi nếu **đổi tập nền**: chẳng hạn trên một tập chỉ có một phần tử, nhiều phép kiểm tra khác với trên \(\mathbb Z\). Khi chứng minh, luôn viết rõ quan hệ xét trên tập nào.

## 3. Quan hệ tương đương

**Quan hệ tương đương (equivalence relation)** là quan hệ trên \(A\) đồng thời thỏa ba tính chất:

\[
\boxed{\text{Phản xạ}+\text{Đối xứng}+\text{Bắc cầu}}.
\]

Nó diễn đạt ý tưởng “hai đối tượng được xem là như nhau theo một tiêu chí đã định”, dù bản thân chúng không nhất thiết là cùng một đối tượng. Ví dụ hai sinh viên khác nhau có thể thuộc cùng một lớp; hai số khác nhau có thể có cùng phần dư khi chia cho 4.

### 3.1. Ví dụ quan trọng: đồng dư modulo

Trên \(\mathbb Z\), với số nguyên \(m\geq2\), định nghĩa:

\[
a\sim b\iff m\mid(a-b).
\]

Ký hiệu quen thuộc là \(a\equiv b\pmod m\). Chứng minh:

1. **Phản xạ:** \(a-a=0\), và \(m\mid0\), nên \(a\sim a\).
2. **Đối xứng:** Nếu \(m\mid(a-b)\) thì \(m\mid-(a-b)=b-a\), nên \(b\sim a\).
3. **Bắc cầu:** Nếu \(m\mid(a-b)\) và \(m\mid(b-c)\) thì \(m\mid[(a-b)+(b-c)]=a-c\), nên \(a\sim c\).

Vì có cả ba tính chất, đồng dư modulo \(m\) là quan hệ tương đương.

Lấy \(m=4\): \(2\sim6\), \(6\sim10\), và \(2\sim10\). Nhưng \(2\not\sim7\) vì hiệu \(2-7=-5\) không chia hết cho 4. Phần dư không âm theo 4 là một đặc trưng giúp phân nhóm số nguyên.

### 3.2. Lớp tương đương

**Lớp tương đương** của \(a\in A\) là:

\[
[a]=\{x\in A\mid x\sim a\}.
\]

Với đồng dư modulo 4:

\[
\begin{aligned}
[0]&=\{\ldots,-8,-4,0,4,8,\ldots\},\\
[1]&=\{\ldots,-7,-3,1,5,9,\ldots\},\\
[2]&=\{\ldots,-6,-2,2,6,10,\ldots\},\\
[3]&=\{\ldots,-5,-1,3,7,11,\ldots\}.
\end{aligned}
\]

Hai phần tử tương đương luôn có **cùng lớp**. Nếu không tương đương, hai lớp **rời nhau**. Cụ thể:

\[
[a]=[b]\iff a\sim b,\qquad
[a]\cap[b]\ne\varnothing\Rightarrow[a]=[b].
\]

Vì mỗi phần tử tương đương với chính nó, mọi phần tử thuộc ít nhất một lớp. Do đó các lớp tương đương tạo thành **phân hoạch** của \(A\).

### 3.3. Quan hệ tương đương và phân hoạch là hai cách nhìn của cùng cấu trúc

Một **phân hoạch** \(P=\{A_1,A_2,\dots\}\) của tập \(A\) gồm các tập con khác rỗng, đôi một rời nhau và có hợp bằng \(A\).

Nếu đã có quan hệ tương đương, lấy tất cả **các lớp khác nhau** sẽ được một phân hoạch. Ngược lại, nếu có phân hoạch, định nghĩa \(a\sim b\) khi \(a,b\) cùng một khối \(A_i\); quan hệ mới tự động phản xạ, đối xứng và bắc cầu.

~~~text
Tập sinh viên A:
  {An, Bình, Chi, Dũng, Hà, Lan}

Phân hoạch theo lớp học:
  Lớp X = {An, Chi, Hà}
  Lớp Y = {Bình, Dũng, Lan}

An ~ Chi: đúng
Bình ~ Lan: đúng
An ~ Bình: sai

Các khối không giao nhau và phủ hết A.
~~~

**Tập thương (quotient set)** \(A/{\sim}\) là tập các *lớp tương đương* khác nhau, chứ không phải tập các phần tử đại diện tự chọn. Ví dụ \(\mathbb Z/{\equiv_4}\) có bốn lớp \([0],[1],[2],[3]\).

### 3.4. Một quan hệ “gần giống” chưa chắc là tương đương

Định nghĩa \(a\approx b\) khi \(|a-b|\leq1\) trên số thực. Quan hệ này phản xạ và đối xứng, nhưng **không bắc cầu**:

\[
0\approx0{,}8,\qquad 0{,}8\approx1{,}6,\qquad
0\not\approx1{,}6.
\]

Vì vậy không thể tự dùng “khoảng cách đủ gần” làm quan hệ tương đương để phân nhóm mà không xác định thêm một quy tắc gom cụm. Tính bắc cầu là điều kiện khiến việc phân hoạch có ý nghĩa ổn định.

Tương tự, “có quen biết nhau” có thể đối xứng nhưng không bắc cầu; “theo dõi tài khoản” thường không đối xứng. Việc một quan hệ có tên nghe như “giống nhau” chưa đủ để kết luận nó là tương đương.

## 4. Nhóm các phần tử tương đương bằng cấu trúc dữ liệu

Trong một bài toán hữu hạn, ta thường không muốn liệt kê toàn bộ \(n^2\) cặp tương đương. Nếu thông tin đầu vào cho biết “A tương đương B” và “B tương đương C”, tính bắc cầu cho phép kết luận A tương đương C. Cấu trúc dữ liệu **Disjoint Set Union (DSU, Union–Find)** quản lý hiệu quả các nhóm tương đương được tạo bởi các phép gộp.

### 4.1. Hai thao tác chính

- **find(x):** Tìm đại diện của nhóm hiện chứa x.
- **union(x,y):** Gộp hai nhóm có x và y nếu chúng khác nhau.

Một đại diện chỉ là cách định danh nhóm trong chương trình; **không có nghĩa đại diện là phần tử duy nhất có giá trị** hoặc phải nhỏ nhất theo một tiêu chí. Hai phần tử cùng nhóm khi **find(x) = find(y)**.

~~~python
class DSU:
    def __init__(self, n: int):
        self.parent = list(range(n))
        self.size = [1] * n

    def find(self, x: int) -> int:
        if self.parent[x] != x:
            self.parent[x] = self.find(self.parent[x])
        return self.parent[x]

    def union(self, a: int, b: int) -> bool:
        root_a, root_b = self.find(a), self.find(b)
        if root_a == root_b:
            return False

        if self.size[root_a] < self.size[root_b]:
            root_a, root_b = root_b, root_a

        self.parent[root_b] = root_a
        self.size[root_a] += self.size[root_b]
        return True


dsu = DSU(5)          # Phần tử 0, 1, 2, 3, 4
dsu.union(0, 1)
dsu.union(1, 2)
dsu.union(3, 4)

assert dsu.find(0) == dsu.find(2)
assert dsu.find(0) != dsu.find(3)
assert dsu.union(0, 2) is False  # Nhóm đã gộp.
~~~

Hai kỹ thuật trong ví dụ là **nén đường đi** và **gộp theo kích thước**. Với dãy thao tác liên tiếp, chúng cho thời gian khấu hao gần như hằng số mỗi thao tác: tổng \(O((n+q)\alpha(n))\) khi có \(n\) phần tử và \(q\) thao tác, với \(\alpha\) là hàm Ackermann nghịch đảo tăng cực chậm.

DSU thích hợp cho nhóm kết nối trong **đồ thị vô hướng**, xử lý các cạnh được thêm dần và một số thuật toán như Kruskal tìm cây khung nhỏ nhất. Tuy nhiên, DSU thông thường **không hỗ trợ tách nhóm hiệu quả khi xóa liên kết**. Nó cũng không đại diện trực tiếp cho quan hệ có hướng như “A đi tới được B”: chiều ngược lại có thể không tồn tại, nên quan hệ đó không nhất thiết đối xứng.

### 4.2. Kết nối đồ thị vô hướng là quan hệ tương đương

Xét đồ thị vô hướng \(G=(V,E)\). Định nghĩa \(u\sim v\) nếu tồn tại **đường đi** từ \(u\) đến \(v\), cho phép đường đi độ dài 0 từ đỉnh đến chính nó.

- Phản xạ: luôn có đường đi độ dài 0 từ \(u\) tới \(u\).
- Đối xứng: đảo ngược một đường đi vô hướng từ \(u\) tới \(v\) được đường đi từ \(v\) về \(u\).
- Bắc cầu: nối đường đi \(u\to v\) với \(v\to w\) được đường đi \(u\to w\).

Các lớp tương đương chính là **thành phần liên thông**. Với đồ thị có hướng, quan hệ “đi tới được theo cả hai chiều” mới là quan hệ tương đương tạo ra **thành phần liên thông mạnh**; điều kiện “chỉ đi tới được theo một chiều” không đối xứng.

## 5. Quan hệ thứ tự bộ phận và toàn phần

Một **quan hệ thứ tự bộ phận** (*partial order*) \(\preceq\) trên tập \(P\) có ba tính chất:

\[
\boxed{\text{Phản xạ}+\text{Phản đối xứng}+\text{Bắc cầu}}.
\]

Cặp \((P,\preceq)\) gọi là **tập được sắp thứ tự bộ phận (poset)**. Từ *bộ phận* không có nghĩa thiếu quy tắc, mà nghĩa là **có thể tồn tại các cặp khác nhau không so sánh được**.

Hai phần tử \(a,b\) **so sánh được** nếu \(a\preceq b\) hoặc \(b\preceq a\). Nếu mọi cặp đều so sánh được thì quan hệ là **thứ tự toàn phần** (*total/linear order*).

### 5.1. Ví dụ thứ tự toàn phần

Quan hệ \(\leq\) trên các số nguyên là một thứ tự toàn phần:

- \(a\leq a\) (phản xạ).
- \(a\leq b\) và \(b\leq a\) thì \(a=b\) (phản đối xứng).
- \(a\leq b\) và \(b\leq c\) thì \(a\leq c\) (bắc cầu).
- Với mọi \(a,b\), ít nhất một trong hai điều \(a\leq b\) hoặc \(b\leq a\) đúng (toàn phần).

Điều này giúp sắp các số trên một đường thẳng theo thứ tự tăng dần. Tuy nhiên, quan hệ “học trước” giữa các môn không nhất thiết cho phép so sánh mọi cặp môn.

### 5.2. Quan hệ tập con là thứ tự bộ phận

Trên một họ tập hợp, định nghĩa \(X\preceq Y\) khi \(X\subseteq Y\). Quan hệ này phản xạ, phản đối xứng và bắc cầu.

Cho \(U=\{a,b\}\). Tập lũy thừa \(\mathcal P(U)\) gồm:

\[
\varnothing,\ \{a\},\ \{b\},\ \{a,b\}.
\]

Ta có \(\varnothing\subseteq\{a\}\subseteq\{a,b\}\) và \(\varnothing\subseteq\{b\}\subseteq\{a,b\}\), nhưng **\(\{a\}\) và \(\{b\}\) không so sánh được** theo quan hệ tập con. Vì vậy đây không phải thứ tự toàn phần.

Ứng dụng: nếu tập quyền của vai trò A là \(\{read\}\) và của B là \(\{write\}\), không thể nói vai trò nào “bao trùm quyền” vai trò kia; chúng không so sánh được theo quan hệ tập con. Nếu C có \(\{read,write\}\), cả A và B đều là tập con của C.

### 5.3. Quan hệ chia hết trên số nguyên dương

Với \(a,b\in\mathbb Z_{>0}\), định nghĩa \(a\preceq b\) khi \(a\mid b\), tức tồn tại số nguyên dương \(k\) sao cho \(b=ak\).

- Phản xạ: \(a\mid a\), vì \(a=1\cdot a\).
- Bắc cầu: \(a\mid b\), \(b\mid c\) thì \(b=ak\), \(c=b\ell=a(k\ell)\), nên \(a\mid c\).
- Phản đối xứng: nếu \(a\mid b\) và \(b\mid a\) với \(a,b>0\), thì từ \(b=ak\), \(a=b\ell\) suy ra \(k\ell=1\). Vậy \(k=\ell=1\), \(a=b\).

Trên \(P=\{1,2,3,6\}\), ta có \(1\mid2\), \(1\mid3\), \(2\mid6\), \(3\mid6\). Nhưng **2 không chia hết cho 3 và 3 không chia hết cho 2**, nên đây là thứ tự bộ phận, không phải toàn phần.

### 5.4. Biểu đồ Hasse: vẽ thứ tự mà không làm rối đồ thị

**Biểu đồ Hasse** thể hiện một poset hữu hạn bằng các đỉnh và các cạnh ứng với quan hệ **phủ (cover)**. Ta đặt phần tử “lớn hơn” ở cao hơn và bỏ:

- Các khuyên do tính phản xạ.
- Các cạnh có thể suy ra bằng tính bắc cầu.
- Mũi tên nếu chiều đi lên đã được quy ước.

Với quan hệ chia hết trên \(P=\{1,2,3,6\}\):

~~~text
          6
         / \
        2   3
         \ /
          1

1 < 2 < 6, 1 < 3 < 6  (ở đây ký hiệu < chỉ thứ tự chia hết chặt)
2 và 3 không so sánh được.
~~~

Cạnh \(1\to6\) không vẽ vì có thể đi qua \(2\) hoặc \(3\), nhưng quan hệ \(1\mid6\) **vẫn đúng**. Hasse không phải đồ thị quan hệ đầy đủ: phải đọc theo đường đi hướng lên để khôi phục các cặp có thứ tự.

**Phần tử phủ:** \(y\) phủ \(x\) khi \(x\prec y\) và không tồn tại \(z\) thỏa \(x\prec z\prec y\), với \(\prec\) là thứ tự chặt tương ứng.

### 5.5. Nhỏ nhất, tối tiểu, lớn nhất và tối đại

Trong poset \(P\):

- **Nhỏ nhất (least):** \(m\preceq x\) với mọi \(x\in P\).
- **Tối tiểu (minimal):** Không có \(x\ne m\) nào thỏa \(x\preceq m\).
- **Lớn nhất (greatest):** \(x\preceq M\) với mọi \(x\in P\).
- **Tối đại (maximal):** Không có \(x\ne M\) nào thỏa \(M\preceq x\).

Nếu có phần tử **nhỏ nhất**, nó duy nhất và cũng tối tiểu. Nhưng có thể có **nhiều phần tử tối tiểu** và không có phần tử nhỏ nhất. Tương tự cho lớn nhất và tối đại.

Ví dụ trên họ \(P=\{\{a\},\{b\},\{a,b\}\}\) với thứ tự tập con, cả \(\{a\}\) và \(\{b\}\) là tối tiểu; **không có phần tử nhỏ nhất** vì không tập nào trong \(P\) là tập con của cả hai. Phần tử \(\{a,b\}\) là lớn nhất và cũng là tối đại.

Ngược lại, trên tập số \(\{1,2,3,6\}\) với quan hệ chia hết, 1 là nhỏ nhất; 6 là lớn nhất.

### 5.6. Cận và phép toán trên tập có thứ tự

Với một tập con \(S\subseteq P\), **cận trên** \(u\) thỏa \(s\preceq u\) cho mọi \(s\in S\), còn **cận dưới** \(l\) thỏa \(l\preceq s\) cho mọi \(s\in S\). Nếu tồn tại cận trên **nhỏ nhất**, nó là **supremum** hay **join** của \(S\); nếu tồn tại cận dưới **lớn nhất**, nó là **infimum** hay **meet**.

Trên \(\mathcal P(U)\) theo quan hệ \(\subseteq\):

\[
\operatorname{join}(X,Y)=X\cup Y,\qquad
\operatorname{meet}(X,Y)=X\cap Y.
\]

Trên các số nguyên dương theo quan hệ chia hết, nếu xét toàn bộ tập số nguyên dương, join của hai số là **BCNN** và meet là **ƯCLN**. Với một poset hữu hạn bất kỳ, join/meet **không nhất thiết tồn tại** cho mọi cặp. Poset mà mọi cặp đều có cả hai gọi là **dàn (lattice)**.

## 6. Thứ tự chặt, thứ tự không chặt và quan hệ tiền thứ tự

### 6.1. Từ \(\preceq\) đến \(\prec\)

Từ một thứ tự bộ phận không chặt \(\preceq\), định nghĩa **thứ tự chặt**:

\[
a\prec b\iff (a\preceq b)\land(a\ne b).
\]

Quan hệ \(\prec\) là **phi phản xạ** và **bắc cầu**; do đó cũng **bất đối xứng**. Ví dụ: \(<\) là thứ tự chặt gắn với \(\leq\). Ngược lại, từ một thứ tự chặt phi phản xạ, bắc cầu, định nghĩa \(a\preceq b\) khi \(a\prec b\) hoặc \(a=b\) để thu được thứ tự bộ phận không chặt.

**Không gọi \(<\) là thứ tự bộ phận theo định nghĩa phản xạ của mục 5.** Nó là **thứ tự bộ phận chặt (strict partial order)**. Hai quy ước chặt và không chặt liên hệ với nhau nhưng có hệ tiên đề khác nhau.

### 6.2. Quan hệ tiền thứ tự (preorder) và trường hợp hòa

Một quan hệ **tiền thứ tự (preorder)** chỉ yêu cầu **phản xạ và bắc cầu**, chưa yêu cầu phản đối xứng. Ví dụ, trên tập người học, định nghĩa:

\[
a\precsim b\iff \operatorname{score}(a)\leq\operatorname{score}(b).
\]

Quan hệ này phản xạ và bắc cầu. Nếu hai người khác nhau có cùng điểm, ta có cả \(a\precsim b\) và \(b\precsim a\), nên không phản đối xứng trên tập **người học**.

Từ tiền thứ tự, định nghĩa:

\[
a\sim b\iff a\precsim b\ \land\ b\precsim a.
\]

Đây là một quan hệ tương đương (có thể chứng minh đủ ba tính chất). Trên **tập các lớp tương đương** sau khi gộp những người hòa điểm, tiền thứ tự tạo ra một thứ tự bộ phận. Nếu tiền thứ tự ban đầu còn có tính so sánh mọi cặp, thứ tự trên các lớp là toàn phần.

Phân biệt này quan trọng khi xếp hạng: **sắp thứ tự điểm số** không có nghĩa mọi người có một vị trí duy nhất. Để tạo thứ tự hoàn toàn xác định trên các bản ghi, có thể bổ sung khóa phụ duy nhất như mã học viên.

### 6.3. Thứ tự từ điển

Cho hai tập đã có thứ tự toàn phần, có thể xếp các cặp theo **thứ tự từ điển (lexicographic order)**:

\[
(a_1,a_2)<_{\mathrm{lex}}(b_1,b_2)
\]

khi \(a_1<b_1\), hoặc \(a_1=b_1\) và \(a_2<b_2\). Đây là cách sắp xếp “theo họ, rồi theo tên” hoặc “theo điểm, rồi theo mã” nếu các khóa đều có quy tắc so sánh đã xác định. Nếu nhiều bản ghi có cùng mọi khóa, chúng vẫn hòa; muốn thứ tự duy nhất cần khóa phân biệt hoặc quy tắc tie-break phù hợp.

## 7. Phép toán trên quan hệ và tính bao đóng

### 7.1. Quan hệ hợp, giao, đảo và hợp thành

Nếu \(R,S\subseteq A\times A\), ta có:

- **Hợp \(R\cup S\):** cặp thuộc ít nhất một trong hai quan hệ.
- **Giao \(R\cap S\):** cặp thuộc cả hai quan hệ.
- **Đảo \(R^{-1}\):** \((b,a)\in R^{-1}\) khi \((a,b)\in R\).
- **Hợp thành \(S\circ R\):** \((a,c)\in S\circ R\) khi tồn tại \(b\) sao cho \(aRb\) và \(bSc\).

Trên đồ thị, hợp thành hai quan hệ tương ứng với khả năng đi **hai bước theo đúng thứ tự**. Nếu muốn tìm mọi cặp có đường đi, cần xét nhiều bước, không chỉ hai bước.

### 7.2. Bao đóng phản xạ, đối xứng và bắc cầu

**Bao đóng** theo một tính chất là quan hệ nhỏ nhất (theo phép bao hàm) chứa quan hệ gốc và thỏa tính chất đó.

- **Bao đóng phản xạ:** thêm \((a,a)\) còn thiếu cho mọi \(a\in A\).
- **Bao đóng đối xứng:** thêm \((b,a)\) nếu đã có \((a,b)\).
- **Bao đóng bắc cầu:** thêm mọi \((a,c)\) buộc phải có vì tồn tại đường đi từ \(a\) tới \(c\) qua một hay nhiều cung.

Ví dụ \(R=\{(1,2),(2,3)\}\): bao đóng bắc cầu bổ sung \((1,3)\). Nếu đồ thị có chu trình, bao đóng bắc cầu có thể chứa các cặp \((a,a)\) do đường đi vòng trở lại. Tùy quy ước, quan hệ **đi tới được bằng không hoặc nhiều bước** là bao đóng **phản xạ–bắc cầu** \(R^*\); bằng một hoặc nhiều bước là bao đóng bắc cầu \(R^+\).

Nếu lấy **bao đóng tương đương** của các cặp liên hệ ban đầu, ta bổ sung tính phản xạ, đối xứng và bắc cầu. Kết quả chính là các nhóm liên thông của đồ thị **vô hướng hóa** các cặp ban đầu. Đây là cách giải thích vì sao DSU có thể tạo các lớp tương đương từ các sự kiện gộp.

### 7.3. Phân tích chi phí tính toán

Với tập \(n\) phần tử và \(m\) cặp ban đầu:

| Tác vụ | Hướng triển khai | Chi phí tham khảo |
| --- | --- | --- |
| Kiểm tra cặp có thuộc quan hệ? | Ma trận boolean | \(O(1)\) tra cứu, \(O(n^2)\) bộ nhớ |
| Kiểm tra cặp có thuộc quan hệ? | Hash set lưu cặp | \(O(1)\) trung bình, \(O(m)\) bộ nhớ |
| Tìm các thành phần liên thông vô hướng | DFS/BFS hoặc DSU | DFS/BFS \(O(n+m)\) |
| Tìm mọi cặp có đường đi | BFS/DFS từ từng đỉnh | \(O(n(n+m))\) trên danh sách kề |
| Tính bao đóng bắc cầu trên ma trận | Warshall | \(O(n^3)\) thời gian, \(O(n^2)\) bộ nhớ |

Warshall cập nhật ma trận với ý nghĩa: nếu \(i\to k\) và \(k\to j\) có thể đi được, thì \(i\to j\) cũng đi được. Đây là ứng dụng trực tiếp của tính bắc cầu.

~~~python
def transitive_closure(relation: list[list[bool]]) -> list[list[bool]]:
    n = len(relation)
    if any(len(row) != n for row in relation):
        raise ValueError("Ma trận quan hệ phải vuông")
    reach = [row.copy() for row in relation]

    for k in range(n):
        for i in range(n):
            if reach[i][k]:
                for j in range(n):
                    reach[i][j] = reach[i][j] or reach[k][j]
    return reach


matrix = [
    [False, True, False],
    [False, False, True],
    [False, False, False],
]
closure = transitive_closure(matrix)
assert closure[0][2] is True  # 1 -> 2 -> 3
~~~

Hàm trên thực hiện **bao đóng bắc cầu theo đường đi có độ dài ít nhất một**, không tự thêm đường đi độ dài 0 khi không có chu trình. Nếu yêu cầu \(R^*\), hãy đặt các phần tử đường chéo là **True** trước hoặc sau thuật toán. Điều này cũng minh họa vì sao đặc tả toán học phải rõ: “đi tới được” có thể bao gồm hoặc không bao gồm đường đi độ dài 0.

## 8. Thứ tự và đồ thị phụ thuộc: sắp xếp tôpô

Trong một chương trình đào tạo, môn Logic phải học trước Thuật toán; môn Cấu trúc dữ liệu phải học trước Cơ sở dữ liệu nâng cao. Trong hệ thống build, một thư viện phải được tạo xong trước khi biên dịch thành phần phụ thuộc vào nó. Các ràng buộc này thường được biểu diễn bằng **đồ thị có hướng không chu trình (DAG)**.

### 8.1. Cạnh trực tiếp và quan hệ “trước” đầy đủ

Đặt cung \(A\to B\) khi A là **điều kiện trực tiếp** phải hoàn thành trước B. Bản thân tập cạnh trực tiếp **có thể chưa bắc cầu**. Nếu \(A\to B\) và \(B\to C\), không nhất thiết có cạnh trực tiếp \(A\to C\), dù rõ ràng A cần hoàn thành trước C.

Để thu được **quan hệ trước–sau theo phụ thuộc**, ta xét **bao đóng bắc cầu** (có đường đi độ dài từ một trở lên). Nếu đồ thị là DAG, quan hệ đi tới được ấy có tính phi phản xạ và bắc cầu, tức một **thứ tự bộ phận chặt**. Nếu đồ thị có chu trình \(A\to B\to A\), sẽ xuất hiện yêu cầu A trước B và B trước A, mâu thuẫn với giả định rằng các tác vụ cần hoàn thành một lần theo thứ tự.

~~~text
   Logic ------> Thuật toán --------+
      |                            |
      +-------> Cấu trúc dữ liệu ---+---> Dự án
      |
      +-------> Mạng máy tính

Một số môn không phụ thuộc nhau:
  Mạng máy tính và Thuật toán có thể được học theo hai thứ tự.
~~~

**Sắp xếp tôpô (topological sorting)** tìm một thứ tự toàn phần của các đỉnh sao cho mọi cạnh \(u\to v\) đều đặt \(u\) trước \(v\). Đây là cách chọn **một thứ tự tuyến tính tương thích** với quan hệ bộ phận. DAG có thể có nhiều thứ tự tôpô hợp lệ, vì một số cặp không so sánh được.

### 8.2. Thuật toán Kahn

Thuật toán Kahn lưu **bậc vào** của từng đỉnh, đưa các đỉnh có bậc vào 0 vào hàng đợi, rồi lần lượt loại chúng khỏi đồ thị:

~~~python
from collections import deque


def topological_sort(tasks: list[str],
                     dependencies: list[tuple[str, str]]) -> list[str]:
    """Mỗi cặp (a, b) nghĩa là phải hoàn thành a trước b."""
    if len(set(tasks)) != len(tasks):
        raise ValueError("Tên tác vụ phải duy nhất")

    incoming = {task: 0 for task in tasks}
    outgoing = {task: [] for task in tasks}

    for before, after in dependencies:
        if before not in incoming or after not in incoming:
            raise ValueError("Cạnh tham chiếu tác vụ không tồn tại")
        outgoing[before].append(after)
        incoming[after] += 1

    ready = deque(task for task in tasks if incoming[task] == 0)
    order = []

    while ready:
        task = ready.popleft()
        order.append(task)

        for next_task in outgoing[task]:
            incoming[next_task] -= 1
            if incoming[next_task] == 0:
                ready.append(next_task)

    if len(order) != len(tasks):
        raise ValueError("Có chu trình phụ thuộc, không thể sắp xếp tôpô")
    return order


tasks = ["Logic", "Thuật toán", "Dữ liệu", "Dự án"]
edges = [
    ("Logic", "Thuật toán"),
    ("Logic", "Dữ liệu"),
    ("Thuật toán", "Dự án"),
    ("Dữ liệu", "Dự án"),
]

order = topological_sort(tasks, edges)
assert order.index("Logic") < order.index("Thuật toán")
assert order.index("Logic") < order.index("Dữ liệu")
assert order.index("Thuật toán") < order.index("Dự án")
assert order.index("Dữ liệu") < order.index("Dự án")
~~~

Với danh sách kề, thuật toán có độ phức tạp thời gian \(O(|V|+|E|)\), bộ nhớ \(O(|V|+|E|)\) nếu tính cả lưu đồ thị và kết quả. Trên đồ thị có chu trình, không thể xóa hết các đỉnh bằng cách chọn bậc vào 0; kiểm tra độ dài kết quả giúp phát hiện. Thêm một cạnh trùng có thể khiến bậc vào tăng rồi giảm hai lần; thuật toán vẫn xử lý được nếu danh sách chứa cả hai bản ghi, nhưng trong mô hình quan hệ là tập hợp thì nên chuẩn hóa cạnh để tránh biểu diễn trùng.

### 8.3. Tại sao không chỉ dùng hàm sort?

Một hàm **sort** thông thường mong có quy tắc so sánh phù hợp để quyết định thứ tự phần tử. Trong quan hệ bộ phận, A và B có thể không so sánh được; việc tùy tiện trả về “A nhỏ hơn B” hoặc “B nhỏ hơn A” có thể tạo quan hệ không nhất quán. Khi bài toán là **ràng buộc tiền nhiệm trên DAG**, nên dùng sắp xếp tôpô để tìm một thứ tự hợp lệ; chỉ khi có tiêu chí phá hòa riêng mới chọn giữa các thứ tự hợp lệ.

Các bộ lập lịch có thể thêm mục tiêu tối ưu như thời gian hoàn thành, độ ưu tiên hoặc số tài nguyên. Một thứ tự tôpô bảo đảm **đúng về phụ thuộc**, nhưng không tự bảo đảm **thời gian thực thi tối ưu**.

## 9. Ứng dụng trong chương trình và hệ thống thực tế

### 9.1. Cơ sở dữ liệu quan hệ

Một bảng liên kết giữa sinh viên và lớp học có thể được xem là quan hệ:

\[
R\subseteq \text{Students}\times\text{Classes},
\]

trong đó \((s,c)\in R\) nghĩa là sinh viên \(s\) đã đăng ký lớp \(c\).

~~~sql
CREATE TABLE enrollment (
    student_id VARCHAR(32) NOT NULL,
    class_id VARCHAR(32) NOT NULL,
    PRIMARY KEY (student_id, class_id)
);
~~~

Khóa chính ghép giúp ngăn **cặp đăng ký trùng**. Đây là ví dụ quan hệ hai tập, chưa phải quan hệ tương đương hoặc thứ tự: không thể hỏi “phản xạ?” nếu không định nghĩa một quan hệ trên **cùng một tập**.

Khái niệm “cơ sở dữ liệu quan hệ” có nền tảng mô hình tập hợp và logic, nhưng một DBMS thực tế còn có **bag semantics** (kết quả truy vấn có thể chứa dòng trùng), giá trị NULL và logic ba giá trị. Vì thế, các phép so sánh SQL liên quan NULL không được suy diễn đơn giản như quan hệ trên tập toán học với logic hai giá trị. Muốn chứng minh bất biến nghiệp vụ phải nêu rõ schema, điều kiện NOT NULL, khóa và quy tắc so sánh.

### 9.2. Phân quyền theo tập quyền

Đặt \(P(r)\) là tập quyền của vai trò \(r\). Quan hệ

\[
r_1\preceq r_2\iff P(r_1)\subseteq P(r_2)
\]

luôn **phản xạ** và **bắc cầu**. Tuy nhiên, trên tập các **vai trò khác nhau**, nó có thể không phản đối xứng nếu hai vai trò có **cùng tập quyền**. Lúc đó đây là một **tiền thứ tự**. Nếu gộp các vai trò có cùng quyền thành lớp tương đương, ta thu được thứ tự bộ phận trên các **tập quyền khác nhau**.

Điều này cho thấy muốn dùng một thứ tự để so sánh đối tượng, phải xác định **đối tượng là vai trò, tập quyền hay lớp các vai trò cùng quyền**. Thay đổi tập nền có thể thay đổi tính chất quan hệ.

### 9.3. Biên dịch, build và lịch trình công việc

Hệ thống build quản lý các thành phần theo quan hệ phụ thuộc. Nếu thư viện A là đầu vào của B thì A phải sẵn sàng trước B. Đồ thị phụ thuộc hợp lệ giúp xác định thứ tự xây dựng và tìm các phần có thể chạy song song. Các phần không liên hệ bằng đường phụ thuộc có thể thực hiện đồng thời **nếu không tranh chấp tài nguyên hoặc có các ràng buộc khác**.

Trong lập lịch công việc, tính bắc cầu cho phép suy ra các phụ thuộc gián tiếp, còn việc phát hiện chu trình giúp báo lỗi cấu hình trước khi chạy.

### 9.4. Hệ phân tán: thứ tự nhân quả không phải thứ tự thời gian tuyệt đối

Trong hệ thống phân tán, quan hệ **happens-before** giữa các sự kiện thường được mô tả từ thứ tự trong mỗi tiến trình, hành động gửi/nhận thông điệp và tính bắc cầu. Theo dạng chặt phổ biến, quan hệ này phi phản xạ, bắc cầu và có thể có **hai sự kiện không so sánh được** (đồng thời về mặt nhân quả).

Hai máy có đồng hồ chỉ những mốc khác nhau chưa đủ chứng minh sự kiện nào đã ảnh hưởng nhân quả đến sự kiện nào. Các kỹ thuật như **Lamport clock** hoặc **vector clock** giúp suy luận thứ tự sự kiện theo những mức thông tin khác nhau. Đây là ví dụ quan trọng vì một hệ thống có thể cần xác định **thứ tự bộ phận của nguyên nhân–kết quả**, chứ không phải một danh sách thời gian tổng duy nhất.

### 9.5. Phân nhóm và nhận diện đối tượng

Các đối tượng có cùng một khóa chuẩn hóa có thể được xem là tương đương nếu quy tắc chuẩn hóa là một hàm xác định:

\[
a\sim b\iff f(a)=f(b).
\]

Quan hệ này tự động phản xạ, đối xứng và bắc cầu, miễn \(f\) được xác định trên mọi đối tượng trong tập xét. Tuy nhiên, **đúng về mặt toán học chưa đồng nghĩa đúng về nghiệp vụ**. Hai hồ sơ trùng tên hoặc cùng địa chỉ email chưa được xác minh có thể thuộc hai người khác nhau; gộp chúng có thể làm mất dữ liệu. Cần tách quy tắc tương đương dùng cho nhóm kỹ thuật khỏi quy tắc khẳng định danh tính.

## 10. Những nhầm lẫn cần tránh

**“Phản đối xứng nghĩa là không đối xứng.”** Sai. Quan hệ bằng nhau vừa đối xứng vừa phản đối xứng. Phản đối xứng chỉ hạn chế hai chiều giữa các phần tử khác nhau.

**“Không phản xạ tức phi phản xạ.”** Sai. Một quan hệ có thể có khuyên tại một số phần tử nhưng không có ở phần tử khác; khi đó không thỏa cả hai.

**“Quan hệ tương đương là bằng nhau.”** Sai. Tương đương cho phép hai đối tượng khác nhau thuộc cùng một lớp vì một tiêu chí cụ thể. Đồng dư modulo là ví dụ.

**“Gần nhau là tương đương.”** Không chắc. Quan hệ khoảng cách nhỏ hơn một ngưỡng thường không bắc cầu. Cần kiểm tra cả ba tiên đề.

**“Thứ tự bộ phận thì mọi cặp đều xếp được trước–sau.”** Sai. Đó là điều kiện của thứ tự **toàn phần**. Hai phần tử không so sánh được không nhất thiết là bằng nhau hoặc bị lỗi.

**“Tối tiểu chính là nhỏ nhất.”** Không luôn đúng. Một poset có thể có nhiều tối tiểu nhưng không có nhỏ nhất; tương tự với tối đại và lớn nhất.

**“Cạnh phụ thuộc trực tiếp tự động bắc cầu.”** Sai. Muốn quan hệ có mọi phụ thuộc gián tiếp cần bao đóng bắc cầu. Với DAG, đồ thị cạnh trực tiếp chỉ là một cách biểu diễn gọn.

**“Dùng sort là giải được mọi bài toán thứ tự.”** Sai. Với quan hệ bộ phận, cần thuật toán phù hợp như sắp xếp tôpô; có thể còn nhiều kết quả hợp lệ.

**“Gộp nhóm bằng DSU rồi xóa liên kết vẫn đúng.”** Không luôn đúng. DSU thông thường chỉ hỗ trợ gộp, không tự tách thành phần sau khi xóa cạnh.

## 11. Cách chứng minh hoặc bác bỏ một tính chất

Khi được giao một quan hệ \(R\) trên tập \(A\), có thể làm theo quy trình:

1. **Viết rõ tập nền và điều kiện \(aRb\).** Ví dụ các số nguyên dương với “\(a\mid b\)”.
2. **Kiểm tra phản xạ:** Chứng minh \(aRa\) cho mọi \(a\), hoặc tìm một \(a\) làm nó sai.
3. **Kiểm tra đối xứng/phản đối xứng:** Viết rõ hai chiều \(aRb\), \(bRa\). Với phản đối xứng, kiểm tra liệu cả hai chiều có thể cùng đúng khi \(a\ne b\) hay không.
4. **Kiểm tra bắc cầu:** Bắt đầu từ giả thiết \(aRb\) và \(bRc\), biến đổi để suy ra \(aRc\); nếu không đúng, nêu bộ ba phản ví dụ.
5. **Kết luận theo đúng định nghĩa:** Tương đương cần phản xạ, đối xứng, bắc cầu; thứ tự bộ phận không chặt cần phản xạ, phản đối xứng, bắc cầu.
6. **Nếu hữu hạn:** Dùng ma trận hoặc đồ thị để dò phản ví dụ, nhưng sau đó phải trình bày lập luận đầy đủ khi đề yêu cầu chứng minh tổng quát.

### Bài tập 1 — Quan hệ cùng phần dư

Trên \(\mathbb Z\), đặt \(aRb\iff a-b\) chia hết cho 5. Hãy chứng minh \(R\) là quan hệ tương đương, liệt kê năm lớp khác nhau và xác định \(12\) thuộc lớp nào.

**Gợi ý:** Dùng tính chia hết của 0, phép lấy đối và phép cộng. Năm lớp là \([0],[1],[2],[3],[4]\), và \(12\in[2]\) vì \(12\equiv2\pmod5\).

### Bài tập 2 — Phản ví dụ bắc cầu

Trên \(\mathbb R\), đặt \(aRb\iff |a-b|<2\). \(R\) có phản xạ và đối xứng không? Có bắc cầu không?

**Đáp án gợi ý:** Phản xạ vì \(|a-a|=0<2\); đối xứng vì \(|a-b|=|b-a|\). Không bắc cầu: \(0R1{,}5\) và \(1{,}5R3\) nhưng \(0\not R3\).

### Bài tập 3 — Tập con và phần tử tối tiểu

Xét \(P=\{\{a\},\{b\},\{a,b\}\}\) với quan hệ \(\subseteq\). Tìm các phần tử tối tiểu, tối đại, nhỏ nhất và lớn nhất.

**Đáp án:** Hai phần tử tối tiểu là \(\{a\},\{b\}\); phần tử tối đại duy nhất là \(\{a,b\}\), đồng thời là lớn nhất. Không có phần tử nhỏ nhất.

### Bài tập 4 — Đồ thị phụ thuộc

Cho các tác vụ \(A,B,C,D\) với cạnh \(A\to C\), \(B\to C\), \(C\to D\). Có bao nhiêu thứ tự tôpô? Nếu thêm cạnh \(D\to A\), điều gì xảy ra?

**Đáp án:** Ban đầu có hai thứ tự: \(A,B,C,D\) và \(B,A,C,D\). Sau khi thêm \(D\to A\), có chu trình \(A\to C\to D\to A\), nên không tồn tại thứ tự tôpô.

### Bài tập 5 — Phân biệt thứ tự trên vai trò và trên quyền

Có ba vai trò \(r_1,r_2,r_3\) với tập quyền \(P(r_1)=\{read\}\), \(P(r_2)=\{read\}\), \(P(r_3)=\{read,write\}\). Đặt \(r_iRr_j\iff P(r_i)\subseteq P(r_j)\). Quan hệ trên tập ba vai trò có phản đối xứng không? Làm sao sửa mô hình thành poset?

**Đáp án:** Không phản đối xứng vì \(r_1Rr_2\), \(r_2Rr_1\) nhưng \(r_1\ne r_2\). Hãy lấy các **lớp vai trò có cùng quyền** làm phần tử của tập nền, rồi áp dụng quan hệ bao hàm giữa các tập quyền phân biệt.

### Bài tập 6 — Tự mô hình hóa một tình huống thực

Hãy chọn một trong hai bài toán:

- **Quản lý chuyên đề học:** Các chuyên đề có tiền điều kiện; lập đồ thị phụ thuộc, phát hiện chu trình, xác định những chuyên đề có thể học song song và tạo một thứ tự tôpô.
- **Nhóm thiết bị mạng:** Các thiết bị được liên kết bằng kết nối hai chiều; mô hình hóa quan hệ đi tới được, tìm thành phần liên thông và giải thích việc kết nối thêm hai thiết bị ở hai thành phần khác nhau thay đổi phân hoạch ra sao.

Với bài chọn, viết rõ tập nền, định nghĩa quan hệ, ba tính chất cần kiểm tra, dữ liệu đầu vào, kết quả đầu ra và độ phức tạp của thuật toán dự kiến.

## 12. Tổng kết

**Quan hệ** là một tập các cặp có thứ tự. Sáu tính chất thường gặp — phản xạ, phi phản xạ, đối xứng, phản đối xứng, bất đối xứng và bắc cầu — giúp xác định cấu trúc logic của mối liên hệ.

- **Tương đương:** phản xạ + đối xứng + bắc cầu; tạo các **lớp tương đương** và một **phân hoạch**. Trong thuật toán, Union–Find quản lý hiệu quả các nhóm tạo bởi phép gộp.
- **Thứ tự bộ phận không chặt:** phản xạ + phản đối xứng + bắc cầu; cho phép các phần tử **không so sánh được**. Biểu đồ Hasse và DAG giúp nhìn, lưu trữ, xử lý phụ thuộc.
- **Thứ tự toàn phần:** là thứ tự bộ phận mà mọi cặp đều so sánh được. Sắp xếp tôpô chọn một thứ tự toàn phần **phù hợp với** các ràng buộc của DAG.
- **Bao đóng:** bổ sung những cặp bắt buộc để đạt tính chất mong muốn, ví dụ bao đóng bắc cầu biểu diễn mọi phụ thuộc gián tiếp.

Từ toán học cốt lõi đến ứng dụng, việc ghi rõ **tập nền, chiều của quan hệ, loại thứ tự, tính bắc cầu và các bất biến** giúp tránh những lỗi thiết kế khó phát hiện. Những khái niệm này là nền tảng để học logic, đồ thị, cấu trúc dữ liệu, lập lịch trên hệ điều hành, mô hình quan hệ trong cơ sở dữ liệu và thứ tự sự kiện trong hệ phân tán.