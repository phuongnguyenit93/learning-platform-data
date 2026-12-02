# Cây van Emde Boas và phân rã miền khóa đệ quy

**Cây van Emde Boas** (*vEB tree*) là cấu trúc dữ liệu có thứ tự dành cho khóa số nguyên trong một miền hữu hạn. Với miền khóa \(U=\{0,\ldots,2^w-1\}\), vEB tree hỗ trợ membership, predecessor, successor, insert và delete trong \(O(\log\log U)=O(\log w)\) thời gian. Cấu trúc đạt tốc độ này bằng cách chia biểu diễn bit của khóa thành hai phần, rồi đệ quy trên các miền có kích thước gần căn bậc hai.

Ở mỗi node vEB, miền khóa được chia thành nhiều **cluster**. Phần bit cao xác định cluster nào chứa khóa; phần bit thấp xác định vị trí bên trong cluster. Một cấu trúc **summary** lại lưu những cluster nào đang không rỗng. Khi tìm predecessor hoặc successor, cây kiểm tra phần còn lại trong cluster hiện tại; nếu không có, nó hỏi summary để tìm cluster lân cận tiếp theo.

Đánh đổi quan trọng là vEB tree có không gian \(O(U)\), phụ thuộc vào toàn bộ miền khóa chứ không chỉ số phần tử đang lưu. Vì vậy, nó rất nhanh khi miền số nguyên đủ nhỏ, nhưng có thể lãng phí bộ nhớ nếu miền rộng và dữ liệu thưa. X-fast trie và y-fast trie là các hướng tiếp cận khác cho miền số nguyên rộng, đặc biệt y-fast trie giảm bộ nhớ xuống \(O(n)\) kỳ vọng.

Bài thuộc chương **Khóa số nguyên** của học phần cấu trúc dữ liệu. Ta sẽ phân rã miền khóa bằng bit cao/thấp, hiểu cluster và summary, lần theo truy vấn predecessor/successor, xây dựng insert/delete, phân tích thời gian và bộ nhớ, rồi so sánh với các cấu trúc khóa số nguyên khác.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Xác định miền khóa \(U=2^w\) và vai trò của độ rộng bit w.
- Giải thích cách phân rã khóa thành phần cao và phần thấp.
- Tính high(x), low(x) và index(high, low).
- Mô tả cluster và summary trong một node vEB.
- Giải thích vì sao đệ quy trên căn bậc hai tạo ra \(O(\log\log U)\) mức.
- Mô tả cách tìm minimum, maximum, membership, predecessor và successor.
- Trình bày ý tưởng insert/delete và lý do cần lưu min/max ở mỗi node.
- Phân tích không gian \(O(U)\) và đánh đổi khi dữ liệu thưa.
- Nhận biết cách xử lý miền không phải lũy thừa hai và khóa có dấu.
- So sánh vEB tree với balanced BST, x-fast trie và y-fast trie.

## 1. Bài toán predecessor và successor trên khóa số nguyên

Cho một tập khóa nguyên phân biệt S nằm trong miền hữu hạn. Các truy vấn có thứ tự thường gặp là:

- **Membership:** x có nằm trong S không?
- **Minimum/maximum:** khóa nhỏ nhất/lớn nhất hiện có.
- **Successor(x):** khóa nhỏ nhất trong S lớn hơn x.
- **Predecessor(x):** khóa lớn nhất trong S nhỏ hơn x.
- **Insert/Delete:** thêm hoặc xóa một khóa.

Balanced BST hỗ trợ các thao tác này trong \(O(\log n)\), với n là số khóa đang lưu. Nhưng khi khóa thuộc miền hữu hạn có độ rộng bit w, ta có thể khai thác trực tiếp cấu trúc nhị phân của khóa để đạt \(O(\log w)\), tương đương \(O(\log\log U)\).

Vì \(w=\log_2 U\), khi U rất lớn, \(\log w\) có thể nhỏ hơn đáng kể so với \(\log n\). Ví dụ với miền 32-bit, w=32 nên số mức đệ quy chỉ khoảng \(\log_2 32=5\). Tuy nhiên, tốc độ này đi kèm chi phí bộ nhớ phụ thuộc U.

### Quy ước truy vấn

Trong bài này:

- successor(x) là phần tử **lớn hơn nghiêm ngặt** x.
- predecessor(x) là phần tử **nhỏ hơn nghiêm ngặt** x.
- Nếu không tồn tại phần tử phù hợp, kết quả là `None`.
- Tập S không chứa khóa trùng.

Một số thư viện định nghĩa successor/predecessor theo kiểu inclusive (có thể trả lại chính x nếu x tồn tại). Khi triển khai, cần ghi rõ quy ước và xử lý bằng membership trước khi gọi truy vấn strict.

## 2. Miền khóa và độ rộng bit

vEB tree cổ điển thường giả định miền khóa là:

\[
U=\{0,1,\ldots,2^w-1\}.
\]

Có \(2^w\) khóa có thể có và mỗi khóa được biểu diễn bằng đúng w bit. Ví dụ w=4 thì U={0,...,15}; w=8 thì U={0,...,255}.

Nếu khóa nằm trong đoạn [L,H], ta ánh xạ bằng offset:

\[
x'=x-L,\qquad U'=H-L+1.
\]

Chọn w sao cho:

\[
w=\lceil\log_2 U'\rceil.
\]

Miền vEB được đệm thành \(0,\ldots,2^w-1\); các giá trị offset từ U' đến \(2^w-1\) không hợp lệ đối với ứng dụng và phải bị từ chối. Cần tính offset và U' bằng kiểu đủ rộng để tránh tràn số.

### Ví dụ

Miền khóa [100, 129] có U'=30 giá trị. Ta cần w=5 vì \(2^4<30\le2^5\). Ánh xạ khóa 117 thành:

\[
x'=117-100=17=10001_2.
\]

vEB tree xử lý giá trị 17 trong miền 5-bit; lớp bao ngoài vẫn phải đảm bảo chỉ nhận các khóa từ 100 đến 129.

### Khóa có dấu

Nếu khóa là số nguyên có dấu trong một miền cố định, có thể chuyển thứ tự khóa sang một miền không dấu bằng offset hoặc phép biến đổi bit dấu phù hợp. Không được đơn giản ép số âm sang unsigned mà bỏ qua quy tắc chuyển đổi, vì thứ tự số học có thể không còn tương ứng với thứ tự unsigned. Một cách dễ kiểm soát là trừ L bằng kiểu rộng, kiểm tra miền, rồi mới chuyển thành số không dấu w-bit.

## 3. Phân rã khóa thành phần cao và phần thấp

Giả sử miền có \(U=2^w\) giá trị. Chia w bit thành hai nhóm:

- Phần cao (high): xác định cluster.
- Phần thấp (low): xác định vị trí trong cluster.

Khi w chẵn, mỗi phần có w/2 bit. Khi w lẻ, chia thành hai độ rộng gần nhau. Đặt:

\[
lowerBits=\lfloor w/2\rfloor,\qquad
upperBits=\lceil w/2\rceil.
\]

Kích thước cluster:

\[
lowerSize=2^{lowerBits},
\]

số cluster:

\[
upperSize=2^{upperBits}.
\]

Với khóa x:

\[
high(x)=\left\lfloor\frac{x}{lowerSize}\right\rfloor,
\qquad
low(x)=x\bmod lowerSize.
\]

Ghép ngược:

\[
index(h,l)=h\cdot lowerSize+l.
\]

Như vậy, x được biểu diễn duy nhất bởi cặp (high(x), low(x)).

### Ví dụ U=16

Với w=4, ta chia 2 bit cao và 2 bit thấp. Có 4 cluster, mỗi cluster chứa 4 giá trị:

| x | Nhị phân | high(x) | low(x) |
|---:|---|---:|---:|
| 2 | 0010 | 0 | 2 |
| 5 | 0101 | 1 | 1 |
| 9 | 1001 | 2 | 1 |
| 14 | 1110 | 3 | 2 |

Ví dụ x=11 có nhị phân 1011:

\[
high(11)=11_2=2,\qquad low(11)=11_2=3.
\]

Do đó x=11 nằm ở cluster 2, vị trí 3; \(index(2,3)=2\cdot4+3=11\).

~~~text
U = 16, lowerSize = 4, upperSize = 4

Cluster 0:  0  1  2  3
Cluster 1:  4  5  6  7
Cluster 2:  8  9 10 11
Cluster 3: 12 13 14 15

x = 11 -> high = 2, low = 3
~~~

Hàm Python nhỏ sau minh họa phép phân rã và ghép khóa. Nó chỉ thực hiện ánh xạ số học; cấu trúc cluster và summary được xây dựng ở các phần tiếp theo.

~~~python
def split_key(key, width):
    if width < 2:
        raise ValueError("width must be at least 2")
    if not 0 <= key < (1 << width):
        raise ValueError("key outside the universe")

    lower_bits = width // 2
    lower_size = 1 << lower_bits
    upper_size = 1 << (width - lower_bits)
    high, low = divmod(key, lower_size)
    return high, low, upper_size, lower_size


def join_key(high, low, upper_size, lower_size):
    if not 0 <= high < upper_size:
        raise ValueError("invalid cluster index")
    if not 0 <= low < lower_size:
        raise ValueError("invalid offset inside cluster")
    return high * lower_size + low


high, low, upper_size, lower_size = split_key(11, width=4)
assert (high, low) == (2, 3)
assert join_key(high, low, upper_size, lower_size) == 11
~~~

## 4. Cấu trúc của một node vEB

Một node vEB quản lý một miền có kích thước u là lũy thừa hai. Nó lưu:

- `min`: khóa nhỏ nhất trong node.
- `max`: khóa lớn nhất trong node.
- `summary`: một vEB tree có miền `upperSize`, lưu chỉ số các cluster đang không rỗng.
- `clusters`: các vEB tree con, mỗi cây quản lý miền `lowerSize`.

`min` được lưu trực tiếp ở node thay vì nằm trong cluster. Đây là tối ưu quan trọng: mọi khóa khác `min` được phân rã và lưu đệ quy trong cluster tương ứng. `max` cũng được lưu trực tiếp để truy vấn maximum trong O(1), nhưng khóa max (nếu khác min) vẫn nằm trong một cluster.

### Ví dụ với tập {1, 4, 7, 11, 14}

Trong miền U=16:

- Cluster 0 rỗng vì khóa 1 được giữ riêng trong trường min của node gốc.
- Cluster 1 chứa khóa 4 và 7.
- Cluster 2 chứa khóa 11.
- Cluster 3 chứa khóa 14.
- Summary chứa các chỉ số cluster {1,2,3}, tức các cluster thực sự không rỗng.
- Node gốc lưu min=1 và max=14.

~~~text
                 vEB(U=16)
                min=1, max=14
                      |
          summary: vEB(U=4) -> {1,2,3}
             /       |       |       \
        cluster0 cluster1 cluster2 cluster3
          { }      {4,7}    {11}     {14}
       (min=1 được giữ tại node gốc)
~~~

Khóa 1 không nằm trong cluster 0 vì nó đã được giữ riêng ở node gốc. Vì vậy cluster 0 không xuất hiện trong summary; các khóa còn lại được lưu đệ quy.

### Vì sao cần summary?

Nếu muốn tìm successor của x mà cluster hiện tại không còn khóa lớn hơn low(x), ta cần biết cluster không rỗng tiếp theo. Summary giải quyết chính truy vấn này trên miền chỉ số cluster. Tìm successor trong summary lại là cùng một bài toán vEB nhưng với miền nhỏ hơn.

Đây là đệ quy hai tầng: cluster tìm khóa trong một phần miền; summary tìm phần miền tiếp theo.

## 5. Vì sao thời gian là O(log log U)?

Mỗi lần đi từ node vEB sang summary hoặc một cluster, kích thước miền giảm từ u xuống xấp xỉ \(\sqrt{u}\).

Sau một mức:

\[
u_1\approx u^{1/2}.
\]

Sau hai mức:

\[
u_2\approx u^{1/4}.
\]

Sau t mức:

\[
u_t\approx u^{1/2^t}.
\]

Dừng khi miền còn kích thước 2. Ta cần:

\[
u^{1/2^t}\le2.
\]

Lấy log cơ số 2:

\[
\frac{\log_2 u}{2^t}\le1
\quad\Rightarrow\quad
t\ge\log_2\log_2 u.
\]

Vì vậy độ sâu đệ quy là \(O(\log\log U)\). Nếu U=\(2^w\), ta có:

\[
O(\log\log U)=O(\log w).
\]

Các thao tác predecessor, successor, insert và delete chỉ đi qua một số nhánh đệ quy có độ sâu này, nên đạt \(O(\log\log U)\).

### Base case

Khi u=2, miền chỉ có hai khóa 0 và 1. Không cần tạo summary hay cluster con; chỉ cần min và max để biểu diễn trạng thái rỗng, một phần tử hoặc hai phần tử. Nếu ứng dụng có U=1, xử lý riêng bằng một trạng thái đơn giản.

## 6. Membership, minimum và maximum

### Minimum và maximum

Node lưu trực tiếp min và max, nên:

- minimum(): trả `min`.
- maximum(): trả `max`.

Cả hai thao tác O(1), không cần đi xuống cluster.

Nếu node rỗng, min và max đều là `None`.

### Membership

Trước khi gọi các thao tác đệ quy ở node gốc, API cần kiểm tra khóa nằm trong miền [0,u). Các lời gọi đệ quy nhận low(x), vốn luôn thuộc miền cluster tương ứng.

Để kiểm tra x:

1. Nếu node rỗng, trả false.
2. Nếu x bằng min hoặc max, trả true.
3. Nếu x nằm ngoài [0,u), trả false.
4. Nếu u=2, các trường hợp còn lại không tồn tại.
5. Tính h=high(x), l=low(x).
6. Nếu cluster h chưa được tạo hoặc rỗng, trả false.
7. Đệ quy kiểm tra l trong cluster h.

Pseudocode:

~~~text
member(V, x):
    if V is empty:
        return false
    if x == V.min or x == V.max:
        return true
    if x < 0 or x >= V.u:
        return false
    if V.u == 2:
        return false

    h = high(x)
    l = low(x)

    if V.cluster[h] is empty:
        return false
    return member(V.cluster[h], l)
~~~

Mỗi lời gọi giảm miền xuống khoảng căn bậc hai, nên membership O(log log U). Nếu cài đặt hash table thay vì mảng cluster, cần tính thêm chi phí tra cứu tương ứng; vEB cổ điển thường dùng mảng chỉ số cluster.

## 7. Successor: tìm khóa kế tiếp

Successor(x) là khóa nhỏ nhất lớn hơn x.

Ý tưởng: trước tiên kiểm tra xem có thể tìm khóa lớn hơn x ngay trong cluster chứa x hay không. Nếu không, hỏi summary để tìm cluster không rỗng tiếp theo, rồi lấy min của cluster đó.

Các bước:

1. Nếu node rỗng hoặc x≥max, không có successor.
2. Nếu x<min, successor chính là min.
3. Với u=2, nếu x=0 và max=1 thì successor là 1; nếu không thì không có.
4. Tính h=high(x), l=low(x).
5. Nếu cluster h không rỗng và l nhỏ hơn max của cluster đó, successor nằm ngay trong cluster h. Gọi successor đệ quy và ghép lại bằng index(h, lowResult).
6. Nếu không, tìm cluster kế tiếp bằng successor(summary, h).
7. Nếu summary không có cluster tiếp theo, trả max của node hiện tại.
8. Nếu tìm được cluster j, successor là index(j, cluster[j].min).

Pseudocode:

~~~text
successor(V, x):
    if V is empty or x >= V.max:
        return NONE
    if x < V.min:
        return V.min
    if V.u == 2:
        return 1

    h = high(x)
    l = low(x)

    if cluster[h] exists and l < cluster[h].max:
        y = successor(cluster[h], l)
        return index(h, y)

    j = successor(summary, h)
    if j is NONE:
        return V.max
    return index(j, cluster[j].min)
~~~

### Ví dụ

Với S={1,4,7,11,14}, U=16 và truy vấn x=9:

- high(9)=2, low(9)=1.
- Cluster 2 có khóa 11, tức low=3.
- Vì 1<3, successor nằm ngay trong cluster 2.
- Kết quả ghép lại là index(2,3)=11.

Do đó successor(9)=11.

Nếu cluster hiện tại không có khóa lớn hơn low(x), summary tìm cluster không rỗng kế tiếp; min của cluster đó là successor gần nhất vì mọi khóa trong cluster trước đều nhỏ hơn mọi khóa trong cluster sau.

## 8. Predecessor: tìm khóa đứng trước

Predecessor(x) là khóa lớn nhất nhỏ hơn x. Logic đối xứng với successor:

1. Nếu node rỗng hoặc x≤min, không có predecessor.
2. Nếu x>max, predecessor là max.
3. Với u=2, nếu còn hai khóa thì predecessor của 1 là 0.
4. Tính h=high(x), l=low(x).
5. Nếu cluster h không rỗng và l lớn hơn min của cluster đó, predecessor nằm trong cluster h. Gọi đệ quy rồi ghép bằng index(h, lowResult).
6. Nếu không, tìm cluster không rỗng trước đó bằng predecessor(summary, h).
7. Nếu không có cluster trước, trả min của node hiện tại.
8. Nếu có cluster j, predecessor là index(j, cluster[j].max).

Pseudocode:

~~~text
predecessor(V, x):
    if V is empty or x <= V.min:
        return NONE
    if x > V.max:
        return V.max
    if V.u == 2:
        return 0

    h = high(x)
    l = low(x)

    if cluster[h] exists and l > cluster[h].min:
        y = predecessor(cluster[h], l)
        return index(h, y)

    j = predecessor(summary, h)
    if j is NONE:
        return V.min
    return index(j, cluster[j].max)
~~~

Với S={1,4,7,11,14}, truy vấn x=9:

- high(9)=2, low(9)=1.
- Cluster 2 có min=3, nên không có khóa nào trong cluster 2 nhỏ hơn low=1.
- Summary tìm cluster không rỗng trước cluster 2, đó là cluster 1.
- max của cluster 1 là 7.

Do đó predecessor(9)=7.

Cả successor và predecessor đều chỉ đi qua O(log log U) mức đệ quy.

## 9. Insert: thêm một khóa

Khi thêm x vào vEB tree, ta cần giữ bất biến: `min` nằm trực tiếp ở node; mọi khóa khác `min` nằm trong đúng cluster; summary chứa chính xác chỉ số của các cluster không rỗng.

Các trường hợp:

1. Nếu node rỗng, đặt `min=max=x` và dừng.
2. Nếu x đã tồn tại, không thay đổi tập.
3. Nếu x nhỏ hơn `min`, hoán đổi x với `min`. Khóa nhỏ nhất mới được giữ ở node; giá trị x lúc này là min cũ và phải được đưa xuống cluster.
4. Nếu u=2, cập nhật `max` và dừng.
5. Tính h=high(x), l=low(x).
6. Nếu cluster h đang rỗng, thêm h vào summary rồi tạo cluster h.
7. Đệ quy insert l vào cluster h.
8. Cập nhật `max` nếu x lớn hơn max hiện tại.

Pseudocode:

~~~text
insert(V, x):
    if V is empty:
        V.min = V.max = x
        return

    if member(V, x):
        return

    if x < V.min:
        swap(x, V.min)

    if V.u == 2:
        V.max = x
        return

    h = high(x)
    l = low(x)

    if V.cluster[h] is empty:
        insert(V.summary, h)
        create V.cluster[h]

    insert(V.cluster[h], l)

    if x > V.max:
        V.max = x
~~~

Việc đưa cluster mới vào summary là cần thiết: nếu cluster không được đánh dấu, truy vấn predecessor/successor ở node cha sẽ bỏ qua nó. Ngược lại, khi cluster trở thành rỗng sau xóa, phải xóa chỉ số của nó khỏi summary.

Ở mỗi mức chỉ có một lời gọi đệ quy không tầm thường: nếu cluster đã có dữ liệu thì insert đi xuống cluster; nếu cluster đang rỗng thì thao tác insert vào summary là đệ quy, còn cluster mới chỉ được khởi tạo với phần tử đầu tiên trong O(1). Nhờ vậy chi phí không trở thành hai nhánh đệ quy ở mỗi mức.

Mỗi lần insert chỉ đi theo một đường cluster và có thể cập nhật summary trên đường đó. Độ sâu đệ quy là O(log log U), nên insert có O(log log U) thời gian.

## 10. Delete: xóa một khóa

Xóa phức tạp hơn vì `min` được lưu riêng. Nếu xóa đúng min, cần lấy khóa nhỏ nhất trong cluster không rỗng đầu tiên để thay thế min.

Các bước:

1. Nếu x không tồn tại, không thay đổi.
2. Nếu node chỉ có một khóa (`min == max`), đặt node về trạng thái rỗng.
3. Nếu u=2 và node có hai khóa, xóa một khóa và giữ khóa còn lại làm cả min lẫn max.
4. Nếu x bằng min, tìm cluster đầu tiên có dữ liệu qua `summary.min`; lấy `cluster[first].min`, ghép thành khóa đầy đủ và đưa lên làm min mới. Khóa vừa được đưa lên cần xóa khỏi cluster.
5. Xóa phần low của x khỏi cluster tương ứng.
6. Nếu cluster trở thành rỗng, xóa chỉ số cluster đó khỏi summary và giải phóng cluster.
7. Nếu x là max cũ, cập nhật max bằng max của cluster có chỉ số lớn nhất trong summary; nếu summary rỗng thì max mới chính là min.

Pseudocode:

~~~text
delete(V, x):
    if not member(V, x):
        return

    if V.min == V.max:
        V.min = V.max = NONE
        return

    if V.u == 2:
        remaining = 1 - x
        V.min = V.max = remaining
        return

    if x == V.min:
        first = V.summary.min
        x = index(first, V.cluster[first].min)
        V.min = x

    h = high(x)
    l = low(x)
    delete(V.cluster[h], l)

    if V.cluster[h] is empty:
        delete(V.summary, h)
        release V.cluster[h]

    if x == V.max:
        if V.summary is empty:
            V.max = V.min
        else:
            last = V.summary.max
            V.max = index(last, V.cluster[last].max)
~~~

Trong pseudocode, `x` được thay bằng khóa nhỏ nhất lấy từ cluster khi cần xóa min. Sau đó thuật toán xóa khóa thay thế này khỏi cluster vì nó đã được chuyển lên trường min của node hiện tại.

Giống insert, delete chỉ đi qua một đường đệ quy ở cluster và một đường ở summary tại mỗi mức. Do đó thời gian là O(log log U).

Tương tự, nếu cluster còn phần tử sau khi xóa thì chỉ lời gọi delete trong cluster tiếp tục đệ quy. Nếu cluster vừa trở thành rỗng, lời gọi trong cluster kết thúc ở trạng thái rỗng và việc xóa chỉ số khỏi summary là lời gọi đệ quy duy nhất còn lại ở mức đó.

## 11. Vì sao phải giữ min và max riêng?

Việc giữ min riêng có hai vai trò:

- Trả minimum trong O(1), không cần tìm cluster đầu tiên.
- Khi successor/predecessor đi ra ngoài miền cluster, có thể dùng min hoặc max của node làm kết quả biên.

Nó cũng giúp base case u=2 rất gọn. Một node có thể biểu diễn rỗng, một phần tử hoặc cả hai phần tử chỉ bằng hai trường min/max.

`max` được cache để trả maximum trong O(1) và xử lý trường hợp không còn cluster tiếp theo. Trong cách cài đặt cổ điển, `min` được loại khỏi cluster; `max` thường vẫn được lưu trong cluster trừ khi nó đồng thời là min. Khi xóa max, ta có thể lấy max của cluster cuối trong summary.

Nếu không giữ các trường này, thuật toán vẫn có thể tìm min/max bằng cách đi xuống summary và cluster, nhưng truy vấn biên và các thao tác cập nhật sẽ phức tạp hơn.

## 12. Phân tích độ phức tạp thời gian

Mỗi lời gọi vEB xử lý một miền u. Nó thực hiện số phép toán O(1) ở node hiện tại rồi gọi đệ quy tối đa một lần xuống một cluster hoặc summary có miền kích thước xấp xỉ \(\sqrt{u}\).

Do đó:

\[
T(u)=T(\sqrt{u})+O(1).
\]

Sau t lần:

\[
u_t=u^{1/2^t}.
\]

Dừng khi \(u_t\le2\), nên số mức là \(O(\log\log u)\). Vì vậy:

| Thao tác | Thời gian |
|---|---:|
| Minimum | O(1) |
| Maximum | O(1) |
| Membership | O(log log U) |
| Successor | O(log log U) |
| Predecessor | O(log log U) |
| Insert | O(log log U) |
| Delete | O(log log U) |

Các cận trên áp dụng cho vEB tree chuẩn trên miền lũy thừa hai, với thao tác truy cập cluster theo chỉ số O(1). Nếu dùng cấu trúc lưu cluster thưa bằng hash map, cần cộng chi phí kỳ vọng của hash map.

### So sánh theo w

Vì U=\(2^w\), ta có \(\log\log U=\log w\). Với w=32, cây chỉ có khoảng 5 mức đệ quy; với w=64, khoảng 6 mức. Số mức nhỏ không đồng nghĩa bộ nhớ nhỏ: số cluster và node tiềm năng vẫn phụ thuộc U.

## 13. Phân tích bộ nhớ

Trong cách triển khai cổ điển, mỗi node có một summary và tối đa \(\sqrt{u}\) cluster con, mỗi cluster quản lý miền \(\sqrt{u}\). Gọi S(u) là số ô nhớ cần cho toàn bộ cấu trúc khi khai triển đầy đủ:

\[
S(u)\le \sqrt{u}\,S(\sqrt{u})+S(\sqrt{u})+O(\sqrt{u}).
\]

Với U là lũy thừa hai, nghiệm của recurrence này là O(U). Vì vậy vEB tree chuẩn có:

\[
Space=O(U).
\]

Đây là điểm hạn chế lớn nhất. Nếu miền có \(2^{32}\) khóa nhưng chỉ lưu vài nghìn phần tử, một cấu trúc cấp phát theo toàn bộ miền có thể quá tốn bộ nhớ. Một số biến thể cấp phát cluster lười hoặc dùng bảng thưa giảm phần bộ nhớ thực tế cho dữ liệu ít, nhưng cần phân tích riêng overhead và cận của biến thể đó.

### So sánh theo số phần tử n

- vEB tree: O(U) bộ nhớ.
- x-fast trie: O(nw) bộ nhớ vì mỗi khóa có tối đa w tiền tố.
- y-fast trie: O(n) bộ nhớ kỳ vọng nhờ chỉ lưu khoảng n/w đại diện trong x-fast trie và giữ khóa còn lại trong bucket.

Vì vậy, vEB tree hợp khi U vừa phải hoặc miền đủ dày; y-fast trie thường hấp dẫn hơn khi miền rất lớn nhưng n nhỏ so với U.

## 14. Ví dụ tổng hợp: tìm predecessor và successor

Cho miền U=16 và tập:

\[
S=\{1,4,7,11,14\}.
\]

Ta có w=4, lowerSize=4 và upperSize=4. Phân cụm:

| Cluster | Miền khóa | Các khóa đang có |
|---:|---|---|
| 0 | 0..3 | rỗng (1 được giữ ở min gốc) |
| 1 | 4..7 | 4, 7 |
| 2 | 8..11 | 11 |
| 3 | 12..15 | 14 |

Summary chứa {1,2,3}; node gốc có min=1 và max=14.

Truy vấn x=9:

\[
high(9)=\lfloor9/4\rfloor=2,\qquad low(9)=9\bmod4=1.
\]

- Trong cluster 2, khóa 11 có low=3, lớn hơn low(x)=1. Vì vậy successor nằm trong cluster hiện tại và bằng 11.
- Cluster 2 không có khóa nhỏ hơn low(x)=1. Summary tìm cluster không rỗng trước cluster 2, đó là cluster 1. Khóa lớn nhất ở cluster 1 là 7, nên predecessor bằng 7.

Kết quả:

- predecessor(9)=7.
- successor(9)=11.

Truy vấn không phải duyệt tuần tự các khóa 1,4,7,11,14. Nó chỉ kiểm tra cluster hiện tại và dùng summary để nhảy sang cluster lân cận khi cần.

## 15. So sánh vEB tree với các cấu trúc khác

| Cấu trúc | Membership | Predecessor/successor | Insert/delete | Bộ nhớ |
|---|---:|---:|---:|---:|
| Hash table | O(1) kỳ vọng | Không hỗ trợ trực tiếp | O(1) kỳ vọng | O(n) |
| Balanced BST | O(log n) | O(log n) | O(log n) | O(n) |
| Binary trie | O(w) | O(w) | O(w) | O(nw) tối đa |
| X-fast trie | O(log w) kỳ vọng | O(log w) kỳ vọng | O(w) kỳ vọng | O(nw) |
| Y-fast trie | O(log w) kỳ vọng | O(log w) kỳ vọng | O(log w) kỳ vọng/amortized | O(n) kỳ vọng |
| vEB tree | O(log w) | O(log w) | O(log w) | O(U) |

vEB tree cho thời gian phụ thuộc độ rộng khóa thay vì số phần tử, nhưng chi phí bộ nhớ phụ thuộc toàn miền. X-fast trie đạt thời gian tương tự bằng hash table tiền tố nhưng dùng O(nw) bộ nhớ. Y-fast trie kết hợp x-fast trie với bucket cân bằng để đạt O(n) bộ nhớ kỳ vọng.

Balanced BST thường là lựa chọn đơn giản và thực tế khi miền khóa không nhỏ, hoặc khi cần lưu khóa tùy ý không bị giới hạn trong một universe cố định.

## 16. Các lỗi thường gặp

1. **Nhầm U với n:** vEB tree phân rã miền khóa U, không phân rã số phần tử đang lưu.
2. **Quên ánh xạ khóa ngoài miền về offset:** khóa âm hoặc miền bắt đầu khác 0 phải được chuyển đổi an toàn.
3. **Dùng high/low sai kích thước:** high chia cho lowerSize; low lấy modulo lowerSize.
4. **Ghép khóa sai thứ tự:** index(h,l)=h·lowerSize+l.
5. **Không xử lý w lẻ:** số bit cao và thấp có thể khác nhau một bit.
6. **Quên cập nhật summary:** cluster rỗng nhưng vẫn được đánh dấu không rỗng sẽ làm predecessor/successor đi sai.
7. **Quên thêm cluster mới vào summary:** truy vấn ở node cha có thể bỏ qua khóa mới.
8. **Lưu min trong cluster như một khóa bình thường mà không điều chỉnh thuật toán:** nhiều bước successor/delete dựa trên bất biến min được giữ riêng.
9. **Xóa min mà không thay bằng min của cluster đầu tiên:** node có thể mất khóa nhỏ nhất hoặc làm hỏng cấu trúc.
10. **Xóa cluster cuối nhưng không cập nhật max:** maximum có thể trỏ đến khóa đã bị xóa.
11. **Không xử lý node rỗng và base case u=2:** các phép chia cluster không áp dụng ở miền nhỏ nhất.
12. **Cho rằng thời gian O(log log U) đồng nghĩa bộ nhớ O(log log U):** vEB tree chuẩn dùng O(U) bộ nhớ.
13. **Dùng vEB cho miền 64-bit thưa mà không cân nhắc bộ nhớ:** universe \(2^{64}\) không thể khai triển trực tiếp.
14. **Không kiểm tra offset trước khi chuyển kiểu:** phép trừ hoặc chuyển đổi có thể tràn.
15. **Dùng successor inclusive trong khi thuật toán cần strict:** phải thống nhất quy ước biên truy vấn.

## 17. Bài tập tự kiểm tra

**Câu 1.** Với miền U=256, độ rộng khóa w bằng bao nhiêu?

**Câu 2.** Với w=6, lowerBits và upperBits bằng bao nhiêu? Có bao nhiêu cluster và mỗi cluster có bao nhiêu khóa?

**Câu 3.** Với U=16 và x=11, tính high(x), low(x) và index(high, low).

**Câu 4.** Vì sao summary cần lưu chỉ số của các cluster không rỗng?

**Câu 5.** Nếu cluster hiện tại không có successor lớn hơn low(x), summary giúp tìm kết quả như thế nào?

**Câu 6.** Vì sao predecessor(9)=7 và successor(9)=11 với S={1,4,7,11,14}?

**Câu 7.** Vì sao vEB tree lưu min riêng ở mỗi node?

**Câu 8.** Nếu xóa min của node, khóa nào sẽ được đưa lên thay thế?

**Câu 9.** Giải thích vì sao mỗi mức đệ quy làm universe giảm từ u xuống xấp xỉ căn bậc hai.

**Câu 10.** Từ recurrence \(T(u)=T(\sqrt u)+O(1)\), suy ra thời gian nào?

**Câu 11.** Vì sao vEB tree có O(U) bộ nhớ dù mỗi truy vấn chỉ đi qua O(log log U) mức?

**Câu 12.** Khi nào y-fast trie có thể phù hợp hơn vEB tree?

### Gợi ý đáp án

1. w=8 vì \(2^8=256\).
2. lowerBits=3, upperBits=3; có 8 cluster, mỗi cluster có 8 khóa.
3. lowerSize=4; high=2, low=3; index=2·4+3=11.
4. Để tìm nhanh cluster tiếp theo hoặc trước đó có dữ liệu mà không quét qua các cluster rỗng.
5. Gọi successor(summary, high(x)) để tìm cluster không rỗng kế tiếp, rồi lấy min của cluster đó.
6. Cluster 2 chứa 11; cluster 1 chứa 4 và 7. 11 là khóa nhỏ nhất lớn hơn 9, còn 7 là khóa lớn nhất nhỏ hơn 9.
7. Để trả minimum O(1), đơn giản hóa base case và làm cho việc tìm successor/predecessor ở biên dễ hơn.
8. Min của cluster không rỗng đầu tiên, ghép chỉ số cluster với min nội bộ bằng index.
9. w bit được chia gần một nửa cho high và low; mỗi miền con có khoảng \(2^{w/2}=\sqrt U\) giá trị.
10. O(log log U), tương đương O(log w).
11. Số node/cluster tiềm năng được cấp phát theo toàn universe; số mức đệ quy chỉ mô tả đường đi của một thao tác, không mô tả tổng số vị trí lưu trữ.
12. Khi universe rất lớn nhưng chỉ có n khóa thưa; y-fast trie dùng O(n) bộ nhớ kỳ vọng thay vì O(U).

## Ghi nhớ

vEB tree xử lý khóa trong miền hữu hạn \(U=2^w\). Mỗi khóa được chia thành high và low: high chọn cluster, low chọn vị trí trong cluster. Summary lưu các cluster không rỗng; min và max được cache ở mỗi node.

Successor tìm phần tử lớn hơn x trong cluster hiện tại, hoặc dùng summary để nhảy đến cluster tiếp theo rồi lấy min. Predecessor làm tương tự theo chiều ngược lại. Insert/delete duy trì cluster, summary, min và max. Vì mỗi bước đệ quy giảm universe xuống gần căn bậc hai, thời gian membership, predecessor, successor, insert và delete là \(O(\log\log U)=O(\log w)\); minimum/maximum là O(1).

Đổi lại, vEB tree chuẩn dùng O(U) bộ nhớ. Khi miền khóa rất rộng nhưng dữ liệu thưa, x-fast trie dùng O(nw) bộ nhớ và y-fast trie dùng O(n) bộ nhớ kỳ vọng là các lựa chọn đáng cân nhắc.
