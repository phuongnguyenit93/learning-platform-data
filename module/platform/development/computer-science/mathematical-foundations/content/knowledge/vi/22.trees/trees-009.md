# Đếm cây và các bài toán tổ hợp trên cây

Một cây có thể có rất nhiều hình dạng, nhưng cấu trúc của nó bị ràng buộc chặt bởi tính liên thông và không có chu trình. Với n đỉnh, cây luôn có đúng `n−1` cạnh. Tính chất này giúp ta đếm cây, suy ra số cạnh, và kiểm tra một cấu trúc có thể là cây hay không.

Khi các đỉnh được gắn nhãn, câu hỏi đếm trở nên thú vị hơn: có bao nhiêu cây khác nhau trên cùng một tập n nhãn? Định lý Cayley trả lời bằng công thức `n^(n−2)`. Mã Prüfer giải thích công thức đó bằng cách thiết lập một song ánh giữa cây có nhãn và dãy độ dài `n−2`. Với cây có thứ tự hoặc cây nhị phân, các số Catalan lại xuất hiện. Nếu cần đếm cây khung của một đồ thị bất kỳ, định lý ma trận-cây cung cấp một cách tính bằng định thức.

Bài học thuộc chương **Cây** của module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**. Nội dung kết nối tính chất cấu trúc của cây với các phương pháp đếm tổ hợp, mã hóa cây, dãy Catalan và ứng dụng trong mạng, cấu trúc dữ liệu và thuật toán.

Sau bài học, bạn có thể:

- Dùng các tính chất cơ bản của cây để suy ra số cạnh và số lá.
- Phân biệt cây có nhãn, cây có gốc, cây có thứ tự và cây nhị phân.
- Phát biểu và áp dụng định lý Cayley để đếm cây có nhãn.
- Mã hóa và giải mã cây bằng dãy Prüfer.
- Đếm cây có một dãy bậc cho trước bằng số lần xuất hiện trong mã Prüfer.
- Dùng số Catalan để đếm cây có thứ tự hoặc hình dạng cây nhị phân theo đúng quy ước.
- Áp dụng định lý ma trận-cây để đếm cây khung của một đồ thị nhỏ.

## 1. Cây và các tính chất dùng trong bài toán đếm

Một **cây** là đồ thị vô hướng, liên thông và không có chu trình. Nếu cây có n đỉnh và m cạnh thì:

\[
\boxed{m=n-1.}
\]

Đây là một trong những đặc trưng quan trọng nhất của cây hữu hạn.

Một số tính chất tương đương thường dùng:

- Giữa hai đỉnh bất kỳ của cây có đúng một đường đi đơn.
- Bỏ bất kỳ cạnh nào của cây sẽ làm đồ thị mất liên thông.
- Thêm một cạnh nối hai đỉnh vốn đã thuộc cùng một cây sẽ tạo ra đúng một chu trình.
- Nếu một đồ thị có n đỉnh, liên thông và có `n−1` cạnh thì nó là cây.
- Nếu một đồ thị có n đỉnh, không có chu trình và có `n−1` cạnh thì nó là cây.

### Chứng minh số cạnh bằng n−1

Ta có thể chứng minh bằng quy nạp theo số đỉnh.

- Cơ sở: cây có một đỉnh chỉ có 0 cạnh, đúng bằng `1−1`.
- Bước quy nạp: một cây có ít nhất hai đỉnh luôn có ít nhất một lá. Xóa một lá cùng cạnh duy nhất liên thuộc với nó, phần còn lại vẫn là cây. Theo giả thiết quy nạp, cây còn lại có `n−2` cạnh. Thêm lại lá và cạnh đã xóa, cây ban đầu có `n−1` cạnh.

### Lá và số lá

Một lá là đỉnh có bậc 1. Mọi cây hữu hạn có ít nhất hai đỉnh đều có ít nhất hai lá. Có thể thấy điều này bằng cách chọn một đường đi đơn dài nhất: hai đầu mút của đường đi phải là lá, nếu không ta có thể kéo dài đường đi.

Những tính chất này giúp giảm bài toán đếm cây về các cấu trúc nhỏ hơn bằng cách xóa lá, đồng thời là nền tảng của mã Prüfer.

## 2. Phân biệt các loại cây khi đếm

Trước khi dùng công thức, cần xác định thế nào được xem là hai cây khác nhau.

| Loại cây | Thông tin được xem là một phần của cấu trúc | Khi nào hai cây được xem là khác nhau? |
|---|---|---|
| Cây không nhãn | Chỉ hình dạng liên kết | Khác kiểu cấu trúc, không phụ thuộc tên đỉnh |
| Cây có nhãn | Mỗi đỉnh mang nhãn phân biệt | Chỉ cần cách nối các nhãn khác nhau |
| Cây có gốc | Có một đỉnh được đánh dấu làm gốc | Khác nhãn gốc hoặc khác cấu trúc có gốc |
| Cây có thứ tự (plane/ordered) | Các cây con của mỗi đỉnh có thứ tự trái sang phải | Đổi thứ tự các cây con có thể tạo cây mới |
| Cây nhị phân | Mỗi nút có vị trí con trái và con phải | Đổi cây con trái/phải có thể tạo cây mới |

Ví dụ, một cây có ba nhánh con gắn với gốc có thể có `3!` thứ tự sắp xếp khác nhau nếu thứ tự các nhánh được xem là có ý nghĩa. Nếu không xét thứ tự, các cách liệt kê nhánh đó chỉ là cùng một cây.

Các công thức Cayley, Catalan và ma trận-cây đếm những đối tượng khác nhau. Không nên chọn công thức chỉ dựa vào từ “cây”; hãy xác định nhãn, gốc và thứ tự có được phân biệt hay không.

## 3. Định lý Cayley: đếm cây có nhãn

Cho tập n nhãn phân biệt `{1,2,...,n}`. **Định lý Cayley** phát biểu rằng số cây vô hướng có nhãn trên tập đỉnh này là:

\[
\boxed{n^{n-2}\quad(n\ge2).}
\]

Ví dụ:

| Số đỉnh n | Số cây có nhãn `n^(n−2)` |
|---:|---:|
| 2 | 1 |
| 3 | 3 |
| 4 | 16 |
| 5 | 125 |
| 6 | 1.296 |

Với n=1, có đúng một cây gồm một đỉnh và không có cạnh; trường hợp này được nêu riêng vì biểu thức `1^(−1)` không phải cách viết công thức Cayley thông thường.

### Ví dụ với ba đỉnh

Trên các nhãn `{1,2,3}`, cây phải có hai cạnh. Có ba khả năng:

- `{12,13}`: đỉnh 1 nối với 2 và 3.
- `{12,23}`: đỉnh 2 nối với 1 và 3.
- `{13,23}`: đỉnh 3 nối với 1 và 2.

Do đó có 3 cây, đúng với `3^(3−2)=3`.

### Cây khung của đồ thị đầy đủ

Đồ thị đầy đủ `Kₙ` có mọi cặp đỉnh phân biệt được nối bằng một cạnh. Mỗi cây có nhãn trên n đỉnh là một cây khung của `Kₙ`, và ngược lại. Vì vậy, số cây khung của đồ thị đầy đủ là:

\[
\tau(K_n)=n^{n-2}.
\]

Chẳng hạn, `K₄` có 16 cây khung khác nhau.

## 4. Mã Prüfer: biểu diễn một cây bằng dãy

Mã Prüfer là một cách mã hóa cây có nhãn thành một dãy số. Với cây có n đỉnh mang nhãn `{1,...,n}`, mã Prüfer có độ dài `n−2` và mỗi phần tử thuộc tập nhãn.

### Cách mã hóa cây thành dãy Prüfer

Lặp lại cho đến khi chỉ còn hai đỉnh:

1. Tìm lá có nhãn nhỏ nhất trong cây hiện tại.
2. Ghi nhãn của đỉnh kề với lá đó vào dãy.
3. Xóa lá cùng cạnh liên thuộc với nó.

Sau `n−2` lần xóa, dãy thu được là mã Prüfer của cây.

Ví dụ, xét cây có các cạnh:

\[
\{12,13,14,35\}.
\]

Các bậc là `deg(1)=3`, `deg(2)=1`, `deg(3)=2`, `deg(4)=1`, `deg(5)=1`.

- Lá nhỏ nhất là 2; ghi láng giềng 1, rồi xóa 2.
- Các lá còn lại là 4 và 5; lá nhỏ nhất là 4; ghi 1, rồi xóa 4.
- Còn hai đỉnh 1 và 3; dừng.

Mã Prüfer là:

\[
\boxed{(1,1,3).}
\]

### Cách giải mã dãy Prüfer thành cây

Cho một dãy Prüfer độ dài `n−2` trên các nhãn `{1,...,n}`. Ta khôi phục cây như sau:

1. Tạo tập đỉnh còn hoạt động gồm mọi nhãn `1,...,n`.
2. Trong các đỉnh còn hoạt động, tìm nhãn nhỏ nhất không xuất hiện trong dãy Prüfer hiện tại. Đỉnh đó là lá tiếp theo.
3. Nối lá vừa tìm với phần tử đầu tiên của dãy.
4. Xóa lá khỏi tập đỉnh hoạt động và xóa phần tử đầu tiên khỏi dãy.
5. Lặp lại cho đến khi dãy rỗng; nối hai đỉnh còn hoạt động bằng cạnh cuối cùng.

Ví dụ giải mã `(1,1,3)` trên nhãn `{1,2,3,4,5}`:

- Nhãn nhỏ nhất không có trong dãy là 2: thêm cạnh `2−1`, bỏ 2 và bỏ số 1 đầu tiên.
- Dãy còn `(1,3)`, nhãn nhỏ nhất không xuất hiện là 4: thêm cạnh `4−1`, bỏ 4 và bỏ số 1 đầu tiên.
- Dãy còn `(3)`, nhãn nhỏ nhất không xuất hiện là 5: thêm cạnh `5−3`, bỏ 5 và bỏ 3.
- Còn hai nhãn 1 và 3: thêm cạnh `1−3`.

Ta thu được đúng các cạnh `{12,14,35,13}` như cây ban đầu.

```text
pruferDecode(n, sequence):
    active = {1, 2, ..., n}
    edges = []

    while sequence is not empty:
        leaf = nhãn nhỏ nhất trong active
               không xuất hiện trong sequence
        v = phần tử đầu tiên của sequence
        thêm cạnh (leaf, v) vào edges
        xóa leaf khỏi active
        xóa phần tử đầu tiên của sequence

    nối hai nhãn còn lại trong active
    trả về edges
```

Mỗi bước xóa một lá và ghi lại duy nhất láng giềng của nó. Vì cây luôn có lá khi còn ít nhất hai đỉnh và quy tắc chọn lá là xác định, mã hóa là duy nhất. Thuật toán giải mã khôi phục lại đúng lá và cạnh đã bị xóa ở từng bước. Do đó hai phép biến đổi là nghịch đảo của nhau.

## 5. Chứng minh định lý Cayley bằng mã Prüfer

Mã Prüfer thiết lập một song ánh giữa:

- Các cây có nhãn trên n đỉnh `{1,...,n}`.
- Các dãy độ dài `n−2`, mỗi vị trí có n lựa chọn nhãn.

Số dãy như vậy là:

\[
\underbrace{n\cdot n\cdots n}_{n-2\text{ vị trí}}
=n^{n-2}.
\]

Vì mỗi cây tương ứng với đúng một dãy và mỗi dãy hợp lệ khôi phục được đúng một cây, hai tập đối tượng có cùng số phần tử. Suy ra:

\[
\boxed{\text{Số cây có nhãn trên n đỉnh}=n^{n-2}.}
\]

Đây là một chứng minh tổ hợp: thay vì đếm trực tiếp các tập cạnh có thể tạo cây, ta đếm các dãy dễ mô tả hơn.

## 6. Dãy bậc của cây qua mã Prüfer

Một tính chất rất hữu ích của mã Prüfer là:

\[
\boxed{\deg(v)=1+\text{số lần nhãn v xuất hiện trong mã Prüfer}.}
\]

Mỗi lần nhãn v xuất hiện, một lá kề với v bị xóa và cạnh nối nó với v được ghi vào mã. Sau cùng, khi v còn trong cây cuối gồm hai đỉnh, nó vẫn có một cạnh cuối cùng. Vì vậy bậc của v bằng số lần xuất hiện cộng 1.

### Đếm cây có dãy bậc cho trước

Giả sử các nhãn là `{1,...,n}` và dãy bậc được chỉ định là:

\[
d_1,d_2,\ldots,d_n.
\]

Nếu một cây như vậy tồn tại, mỗi `d_i≥1` và:

\[
\sum_{i=1}^{n}d_i=2(n-1).
\]

Trong mã Prüfer, nhãn i phải xuất hiện đúng `d_i−1` lần. Tổng số lần xuất hiện là:

\[
\sum_{i=1}^{n}(d_i-1)=n-2,
\]

đúng bằng độ dài mã. Số dãy có các tần suất xuất hiện này là hệ số đa thức:

\[
\boxed{
\frac{(n-2)!}{(d_1-1)!(d_2-1)!\cdots(d_n-1)!}.
}
\]

Đây là số cây có nhãn với đúng dãy bậc đã cho.

### Ví dụ

Với n=5 và dãy bậc theo nhãn là `(3,2,1,1,1)`, số lần xuất hiện trong mã Prüfer phải là `(2,1,0,0,0)`. Số mã như vậy là:

\[
\frac{3!}{2!1!0!0!0!}=3.
\]

Vậy có 3 cây có nhãn trên `{1,2,3,4,5}` có bậc đỉnh 1 bằng 3, đỉnh 2 bằng 2 và các đỉnh còn lại bằng 1.

Nếu dãy bậc chứa số 0, tổng bậc sai khác `2n−2`, hoặc có bậc lớn hơn `n−1` trong đồ thị đơn, không thể có cây tương ứng. Điều kiện tổng bậc là cần; với cây có nhãn, công thức mã Prüfer cho biết số cây nếu mọi bậc đều dương và tổng bằng `2n−2`.

## 7. Đếm cây có gốc

Một **cây có gốc** là cây có một đỉnh được chỉ định làm gốc. Gốc tạo ra quan hệ cha-con: mỗi đỉnh khác gốc có đúng một cha là đỉnh ngay trước nó trên đường đi duy nhất từ gốc đến đỉnh đó.

Nếu các đỉnh có nhãn và gốc được chọn tùy ý trong n đỉnh, mỗi cây có nhãn không gốc có n cách chọn gốc. Vì vậy, với `n≥2`:

\[
\boxed{n\cdot n^{n-2}=n^{n-1}}
\]

là số cây có nhãn có gốc được đánh dấu.

Nếu gốc đã được cố định là một nhãn cụ thể, chẳng hạn đỉnh 1, thì mỗi cây có nhãn có đúng một cách đặt gốc đó; số cây vẫn là:

\[
n^{n-2}.
\]

Điểm khác nhau là gốc được chọn tự do hay đã được quy định trước.

### Cây có gốc và cây có thứ tự

Chỉ đánh dấu gốc chưa đủ để tạo ra cây có thứ tự. Trong cây có thứ tự, các cây con của mỗi đỉnh còn được sắp xếp từ trái sang phải. Hai cây có cùng quan hệ cha-con nhưng đổi vị trí các cây con có thể được xem là hai cây khác nhau.

Ví dụ, một gốc có hai cây con A và B:

```text
    r             r
   / \           / \
  A   B         B   A
```

Hai hình là cùng một cây có gốc nếu không xét thứ tự; chúng là hai cây có thứ tự khác nhau nếu vị trí trái/phải được phân biệt.

## 8. Số Catalan và cây có thứ tự

Số Catalan thứ n được định nghĩa:

\[
\boxed{C_n=\frac{1}{n+1}\binom{2n}{n}.}
\]

Các giá trị đầu:

\[
C_0=1,\quad C_1=1,\quad C_2=2,\quad
C_3=5,\quad C_4=14,\quad C_5=42.
\]

Số Catalan đếm nhiều họ cấu trúc tổ hợp. Hai mô hình cây thường gặp là cây có gốc có thứ tự gồm n cạnh và cây nhị phân đầy đủ có n nút trong.

### Cây có gốc có thứ tự với n cạnh

Số cây có gốc có thứ tự (cây phẳng) có đúng n cạnh là `Cₙ`.

Một cách giải thích là mã hóa cây thành đường đi Dyck độ dài `2n`: đi xuống một bước khi đi theo cạnh từ cha tới con, và đi lên một bước khi quay về cha. Đường đi không đi xuống dưới mức 0 và kết thúc ở mức 0. Số đường đi Dyck độ dài `2n` là:

\[
C_n=\frac1{n+1}\binom{2n}{n}.
\]

### Cây nhị phân đầy đủ

Một cây nhị phân đầy đủ (full binary tree) là cây có gốc trong đó mỗi nút có hoặc 0 hoặc 2 con. Nếu có n nút trong (nút có hai con), số lá bằng `n+1` và tổng số nút là `2n+1`.

Nếu vị trí con trái và con phải được phân biệt, số hình dạng cây nhị phân đầy đủ có n nút trong là:

\[
\boxed{C_n.}
\]

Ta có thể suy ra truy hồi bằng cách xét cây con trái và cây con phải của gốc. Nếu cây có n nút trong, giả sử cây con trái có i nút trong thì cây con phải có `n−1−i` nút trong. Do đó:

\[
\boxed{C_n=\sum_{i=0}^{n-1}C_iC_{n-1-i},\qquad C_0=1.}
\]

### Ví dụ

Với n=3 nút trong, số cây nhị phân đầy đủ có thứ tự là:

\[
C_3=C_0C_2+C_1C_1+C_2C_0
=2+1+2=5.
\]

Số 5 cũng là số cây có gốc có thứ tự với 3 cạnh. Hai cách diễn giải dùng tham số khác nhau về mặt cấu trúc; cần nói rõ n đang đếm cạnh hay nút trong.

## 9. Cây tìm kiếm nhị phân và số Catalan

Với n khóa phân biệt được cố định theo thứ tự tăng dần, số hình dạng cây tìm kiếm nhị phân (BST) khác nhau là `Cₙ`.

Lý do: nếu chọn khóa thứ k làm gốc, có `k−1` khóa nhỏ hơn phải nằm trong cây con trái và `n−k` khóa lớn hơn phải nằm trong cây con phải. Gọi `Bₙ` là số hình dạng BST trên n khóa, ta có:

\[
B_n=\sum_{k=1}^{n}B_{k-1}B_{n-k},
\qquad B_0=1.
\]

Đây chính là truy hồi Catalan sau khi đổi chỉ số, nên `Bₙ=Cₙ`.

Ví dụ, với ba khóa `1,2,3`, có 5 hình dạng BST khác nhau. Khóa gốc có thể là 1, 2 hoặc 3; các cây con được xác định bởi các khóa nhỏ hơn hoặc lớn hơn gốc.

Số Catalan đếm **hình dạng** cây khi thứ tự khóa đã cố định. Nếu tính cả cách gán các khóa tùy ý vào các nút, đó là một bài toán khác.

## 10. Đếm cây khung bằng định lý ma trận-cây

Định lý Cayley chỉ áp dụng trực tiếp cho đồ thị đầy đủ. Với một đồ thị vô hướng bất kỳ, ta có thể đếm số **cây khung** bằng định lý ma trận-cây (Matrix-Tree Theorem).

Cho đồ thị vô hướng có n đỉnh. Xây dựng ma trận Laplace:

\[
L=D-A,
\]

trong đó:

- D là ma trận đường chéo, phần tử `Dᵢᵢ` bằng bậc của đỉnh i.
- A là ma trận kề; `Aᵢⱼ` là số cạnh nối i và j trong đồ thị đơn.

Xóa một hàng và cột có cùng chỉ số khỏi L, thu được ma trận con `L'`. Nếu đồ thị liên thông, định lý ma trận-cây cho biết:

\[
\boxed{\tau(G)=\det(L'),}
\]

trong đó `τ(G)` là số cây khung của G. Với đồ thị không liên thông, số cây khung bao trùm tất cả đỉnh bằng 0 và định thức tương ứng cũng bằng 0.

### Ví dụ: đồ thị tam giác

Đồ thị `K₃` có ma trận Laplace:

\[
L=\begin{bmatrix}
2&-1&-1\\
-1&2&-1\\
-1&-1&2
\end{bmatrix}.
\]

Bỏ hàng 3 và cột 3:

\[
L'=\begin{bmatrix}2&-1\\-1&2\end{bmatrix}.
\]

Định thức:

\[
\det(L')=2\cdot2-(-1)(-1)=3.
\]

Vậy `K₃` có 3 cây khung, khớp với định lý Cayley `3^(3−2)=3`.

Định lý ma trận-cây cũng áp dụng cho đồ thị có trọng số với cách hiểu định thức là tổng trọng số của các cây khung, trong đó trọng số của một cây là tích trọng số cạnh. Trong bài này, ta chỉ dùng trường hợp đồ thị vô hướng không trọng số.

## 11. Chọn phương pháp đếm phù hợp

| Đối tượng cần đếm | Phương pháp/công thức |
|---|---|
| Cây vô hướng có nhãn trên n đỉnh | Cayley: `n^(n−2)` |
| Cây có nhãn với dãy bậc chỉ định | Mã Prüfer và hệ số đa thức |
| Cây có nhãn, gốc được chọn tự do | `n^(n−1)` với `n≥2` |
| Cây có nhãn, gốc cố định trước | `n^(n−2)` với `n≥2` |
| Cây có gốc có thứ tự với n cạnh | Catalan `Cₙ` |
| Cây nhị phân đầy đủ có n nút trong, trái/phải phân biệt | Catalan `Cₙ` |
| Hình dạng BST trên n khóa đã có thứ tự | Catalan `Cₙ` |
| Cây khung của đồ thị G | Định lý ma trận-cây |

Một bài toán có thể chứa nhiều lớp đối tượng. Ví dụ, nếu đỉnh có nhãn nhưng cây còn có gốc và thứ tự con, cần tính tất cả các đặc điểm được xem là phân biệt; không thể dùng trực tiếp công thức Catalan không nhãn hoặc công thức Cayley mà bỏ qua các điều kiện đó.

## 12. Ứng dụng trong khoa học máy tính

### Cây khung trong mạng

Một mạng liên thông có thể chứa nhiều chu trình. Cây khung giữ tất cả đỉnh nhưng chỉ chọn một tập cạnh đủ để kết nối mạng mà không có chu trình. Cây khung có đúng `n−1` cạnh.

Trong mạng truyền thông, cây khung có thể được dùng để tạo cấu trúc kết nối không có vòng lặp. Đếm số cây khung cho biết có bao nhiêu cách chọn cấu trúc kết nối tối thiểu theo số cạnh.

### Cây cú pháp và biểu thức

Một biểu thức có thể được biểu diễn bằng cây cú pháp. Nếu thứ tự toán hạng và loại nút được phân biệt, việc đếm cây cú pháp liên quan đến các họ cây có thứ tự hoặc cây nhị phân. Số Catalan xuất hiện trong số cách đặt ngoặc một tích có n toán hạng hoặc số hình dạng cây nhị phân có n nút trong.

Ví dụ, số cách đặt ngoặc đầy đủ cho tích `a·b·c·d` là `C₃=5`. Mỗi cách đặt ngoặc tương ứng với một hình dạng cây nhị phân khác nhau.

### Cây tìm kiếm nhị phân

Với n khóa đã sắp xếp, `Cₙ` là số hình dạng BST có thể có. Số hình dạng ảnh hưởng đến chiều cao cây và hiệu năng tìm kiếm; không phải mọi hình dạng đều cân bằng như nhau.

### Không gian trạng thái và mã hóa

Mã Prüfer cho phép biểu diễn cây có nhãn bằng dãy ngắn hơn: cây có n đỉnh được mã hóa bằng `n−2` nhãn. Cách biểu diễn này hữu ích trong các thuật toán sinh cây, duyệt không gian cây và các bài toán tối ưu hóa trên cây.

### Kiểm thử thuật toán cây

Các công thức đếm giúp ước lượng số cấu trúc đầu vào cần kiểm tra. Chẳng hạn, có `n^(n−2)` cây có nhãn trên n đỉnh; nếu n tăng, số trường hợp tăng rất nhanh. Một chương trình duyệt toàn bộ cây có thể chỉ phù hợp với n nhỏ, còn với n lớn cần khai thác cấu trúc hoặc dùng thuật toán chuyên biệt.

## 13. Những lỗi thường gặp

- **Nhầm cây có nhãn với cây không nhãn:** Cayley đếm cây trên các nhãn cố định; đổi nhãn có thể tạo cây mới.
- **Dùng `n^(n−2)` cho cây có thứ tự:** công thức Cayley không đếm vị trí trái/phải hay thứ tự các cây con.
- **Quên trường hợp n=1:** cây một đỉnh có đúng một cấu trúc, nhưng công thức Cayley được phát biểu thông thường cho `n≥2`.
- **Nhầm gốc cố định với gốc tùy chọn:** gốc tùy chọn tạo thêm n lựa chọn; gốc cố định không nhân thêm n.
- **Mã hóa Prüfer đến khi còn một đỉnh:** cần thực hiện đúng `n−2` lần, dừng khi còn hai đỉnh.
- **Chọn lá bất kỳ khi ví dụ yêu cầu mã chuẩn:** quy tắc mã Prüfer chuẩn chọn lá có nhãn nhỏ nhất để mã hóa duy nhất.
- **Giải mã bằng lá xuất hiện trong dãy:** ở mỗi bước phải chọn nhãn nhỏ nhất không xuất hiện trong phần dãy còn lại.
- **Quên cạnh cuối:** sau khi dãy Prüfer rỗng, phải nối hai đỉnh còn hoạt động.
- **Nhầm số lần xuất hiện với bậc:** bậc của nhãn v bằng số lần xuất hiện của v cộng 1.
- **Nhầm tham số Catalan:** cây có thứ tự thường đếm theo số cạnh; cây nhị phân đầy đủ đếm theo số nút trong.
- **Đếm cây nhị phân mà không nói rõ trái/phải:** vị trí con trái và con phải thường được xem là phân biệt.
- **Dùng Cayley cho đồ thị bất kỳ:** với đồ thị không đầy đủ, cần phương pháp như định lý ma trận-cây.
- **Cho rằng tổng bậc hợp lệ đủ để có cây:** còn cần các điều kiện về cấu trúc và dãy bậc.

## 14. Quy trình giải bài toán đếm cây

Khi gặp một bài toán đếm cây, hãy thực hiện:

1. **Xác định đối tượng:** cây có nhãn hay không nhãn; có gốc hay không; có thứ tự con hay không; cây nhị phân hay cây tổng quát.
2. **Xác định kích thước:** số đỉnh, số cạnh, số nút trong hay số lá đang được cho.
3. **Dùng tính chất cây:** với n đỉnh, cây có `n−1` cạnh; cây có ít nhất hai lá nếu `n≥2`.
4. **Chọn công cụ:** Cayley/Prüfer cho cây có nhãn; Catalan cho các họ cây có thứ tự phù hợp; ma trận-cây cho cây khung của đồ thị tổng quát.
5. **Kiểm tra điều kiện:** xác nhận miền n, dãy bậc và quy ước gốc/thứ tự.
6. **Đếm:** áp dụng song ánh, truy hồi, hệ số đa thức hoặc định thức.
7. **Kiểm tra ví dụ nhỏ:** thử n=2,3 hoặc 4 bằng liệt kê để phát hiện nhầm mô hình.
8. **Diễn giải kết quả:** nêu rõ công thức đếm đối tượng nào và những khác biệt nào được xem là một cấu hình mới.

## 15. Bài tập tự kiểm tra

**Bài 1 – Tính chất cơ bản.** Một cây có 12 đỉnh. Có bao nhiêu cạnh? Nếu cây có ít nhất hai đỉnh, điều gì có thể kết luận về số lá?

**Bài 2 – Cayley.** Tính số cây có nhãn trên 4, 5 và 6 đỉnh. Giải thích vì sao đổi nhãn có thể tạo ra cây khác.

**Bài 3 – Mã Prüfer.** Mã hóa cây có các cạnh `{12,13,14,35}` thành dãy Prüfer. Sau đó giải mã dãy vừa tìm để kiểm tra.

**Bài 4 – Dãy bậc.** Có bao nhiêu cây có nhãn trên `{1,2,3,4,5}` có dãy bậc theo nhãn `(3,2,1,1,1)`? Dùng số lần xuất hiện trong mã Prüfer để tính.

**Bài 5 – Cây có gốc.** Với 5 nhãn, tính số cây có nhãn nếu gốc được chọn tùy ý. So sánh với trường hợp gốc cố định là nhãn 1.

**Bài 6 – Catalan.** Tính `C₄` bằng công thức đóng và bằng truy hồi. Diễn giải kết quả như số cây nhị phân đầy đủ có 4 nút trong.

**Bài 7 – Đặt ngoặc.** Có bao nhiêu cách đặt ngoặc đầy đủ cho tích `a·b·c·d·e` nếu thứ tự các toán hạng được giữ nguyên? Dùng số Catalan.

**Bài 8 – Ma trận-cây.** Lập ma trận Laplace của đồ thị tam giác `K₃`, xóa một hàng và cột, rồi tính định thức để đếm cây khung.

**Bài tập tổng hợp:** Một đồ thị có nhãn gồm 5 đỉnh có dãy bậc `(2,2,2,1,1)`. Hãy xác định số lần xuất hiện của mỗi nhãn trong mã Prüfer; tính số mã có tần suất đó; giải thích vì sao mỗi mã xác định đúng một cây; sau đó so sánh kết quả với tổng số cây có nhãn trên 5 đỉnh theo định lý Cayley và cho biết nhóm cây có dãy bậc đã cho chiếm bao nhiêu phần trong toàn bộ các cây.

Đếm cây bắt đầu bằng việc xác định rõ loại cây và những đặc điểm được xem là khác nhau. Với cây có nhãn, mã Prüfer biến cây thành dãy và cho định lý Cayley cùng công thức đếm theo dãy bậc. Với cây có thứ tự hoặc cây nhị phân, số Catalan mô tả các hình dạng; với cây khung của đồ thị tổng quát, định lý ma trận-cây chuyển bài toán thành một định thức. Hãy chọn đúng mô hình trước khi tính để công thức phản ánh chính xác đối tượng cần đếm.
