# Định nghĩa B-tree và các quy ước về bậc hoặc bậc tối thiểu

Một **B-tree** là cây tìm kiếm nhiều nhánh được thiết kế để lưu nhiều khóa trong mỗi nút. Thay vì mỗi nút chỉ có một khóa và tối đa hai con như BST, một nút B-tree có thể chứa một dãy khóa đã sắp xếp và nhiều con trỏ tới các cây con. Cấu trúc này giúp cây có **độ cao nhỏ**, giảm số lần phải đọc nút khi dữ liệu nằm trên đĩa, trong trang bộ nhớ hoặc trong khối lưu trữ.

Khi học B-tree, khó khăn đầu tiên thường không nằm ở thuật toán tìm kiếm mà ở từ **bậc (order)**. Một số tài liệu dùng “bậc” để chỉ số con tối đa; tài liệu khác mô tả số khóa tối đa hoặc dùng **bậc tối thiểu (minimum degree)**. Nếu lấy công thức của hai quy ước trộn với nhau, ta có thể kết luận sai số khóa tối thiểu, số con hợp lệ hoặc điều kiện tách nút.

Bài thuộc chương **Cây nhiều nhánh** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Học phần xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; đồng thời học bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để lựa chọn cấu trúc phù hợp. Bài này xác định B-tree, nêu rõ hai quy ước phổ biến và cách chuyển đổi giữa chúng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao B-tree là **cây tìm kiếm nhiều nhánh tự cân bằng**.
2. Nêu các bất biến về số khóa, số con, thứ tự khóa và độ sâu lá.
3. Phân biệt quy ước **minimum degree `t`** với quy ước **order `m` = số con tối đa**.
4. Tính số khóa tối thiểu/tối đa và số con tối thiểu/tối đa theo từng quy ước.
5. Nhận biết ngoại lệ dành cho **root** so với các nút không phải root.
6. Giải thích tại sao B-tree có chiều cao logarithmic và giảm số lần truy cập trang.
7. Hiểu mối liên hệ giữa bậc lẻ, bậc chẵn và chiến lược tách nút.
8. Đọc được định nghĩa B-tree trong tài liệu hoặc API mà không nhầm ý nghĩa của “order”, “degree” và “minimum degree”.

## 2. Vì sao cần cây nhiều nhánh?

Trong BST, một nút thường chứa một khóa và có tối đa hai con. Khi cây lưu hàng triệu khóa, dù có cân bằng thì một lần tìm kiếm vẫn có thể phải đi qua nhiều tầng. Nếu mỗi nút được lưu trên một **disk page** hoặc một **block** có chi phí đọc đáng kể, số tầng là yếu tố quan trọng.

B-tree tăng số khóa và số con trong mỗi nút:

```text
BST:                         B-tree:

          8                  [ 10 | 20 | 30 ]
         / \                 /     |    |    \
        3  12            <10     10..20 20..30  >30
       / \                  các cây con có cùng chiều sâu lá
      ...

Một nút B-tree có thể chứa nhiều khóa đã sắp xếp và
chia miền khóa thành nhiều khoảng.
```

Nếu một nút chứa hàng chục hoặc hàng trăm khóa, nó có thể có nhiều con. **Mỗi lần đi xuống một tầng loại bỏ được một lượng lớn miền tìm kiếm**, nên chiều cao thường nhỏ hơn đáng kể so với BST lưu cùng số khóa.

B-tree thường được dùng trong:

- Chỉ mục cơ sở dữ liệu và các cấu trúc họ B-tree.
- Hệ thống tệp và thư mục cần truy cập theo khóa.
- Các cấu trúc lưu trữ ngoài bộ nhớ (external-memory data structures).
- Những ứng dụng cần số lần đọc block/page thấp và dữ liệu lớn hơn RAM.

## 3. B-tree là gì?

**B-tree** là cây tìm kiếm nhiều nhánh thỏa một tập bất biến:

1. Mỗi nút chứa một dãy khóa **được sắp xếp tăng dần**.
2. Một nút có `k` khóa thì nếu là nút trong, nó có `k+1` cây con.
3. Các cây con chứa những khoảng khóa được phân chia bởi các khóa trong nút.
4. Mọi nút lá nằm ở **cùng một độ sâu**.
5. Số khóa trong mỗi nút (trừ ngoại lệ root) nằm trong một khoảng tối thiểu và tối đa do quy ước B-tree quy định.

Ví dụ một nút có ba khóa:

```text
                  [ 20 | 40 | 70 ]
                 /      |     |      \
                C0     C1    C2       C3

C0: key < 20
C1: 20 < key < 40
C2: 40 < key < 70
C3: key > 70
```

Nếu cho phép khóa trùng, phải quy định khóa tương đương được đặt ở đâu hoặc gom thành một entry có danh sách/count. Bài này giả định **khóa phân biệt** để biểu diễn các khoảng bằng bất đẳng thức nghiêm ngặt.

Tên gọi B-tree không có nghĩa là “binary tree”. Chữ B thường được giữ như tên lịch sử của cấu trúc; một nút có thể có nhiều hơn hai con.

## 4. Ba khái niệm không nên đánh đồng

Trong tài liệu B-tree, ba từ sau có thể được dùng khác nhau:

| Thuật ngữ | Ý nghĩa trong bài |
|---|---|
| **Order `m`** | Số con tối đa của một nút theo quy ước order-max-children |
| **Minimum degree `t`** | Bậc tối thiểu theo định nghĩa thường dùng trong CLRS |
| **Fan-out** | Số nhánh/con thực tế hoặc số con tối đa mà một nút có thể trỏ tới; cần đọc đúng ngữ cảnh |

Không nên tự suy ra `m=t`, hoặc `m=2t`, nếu tài liệu chưa xác định quy ước. Với quy ước cụ thể dưới đây, khi `m=2t` thì hai hệ công thức tương thích trực tiếp.

## 5. Quy ước A: B-tree theo minimum degree t

Đây là định nghĩa phổ biến trong nhiều giáo trình thuật toán. Gọi **`t` là minimum degree**, với `t ≥ 2`.

Một B-tree minimum degree `t` thỏa:

| Thuộc tính | Nút không phải root | Root |
|---|---:|---:|
| Số khóa tối thiểu | `t − 1` | `1` nếu cây không rỗng |
| Số khóa tối đa | `2t − 1` | `2t − 1` |
| Số con tối thiểu nếu là nút trong | `t` | `2` nếu root là nút trong |
| Số con tối đa | `2t` | `2t` |

Ngoại lệ:

- Cây rỗng có thể biểu diễn bằng một root rỗng hoặc root sentinel tùy cài đặt.
- Nếu cây không rỗng, root có ít nhất một khóa.
- Root có thể có ít khóa hơn `t−1`; đây là ngoại lệ để cây nhỏ vẫn hợp lệ.
- Nếu root là nút trong, nó có ít nhất hai con.

Với nút trong có `k` khóa, số con là `k+1`. Vì thế:

\[
t-1 \le k \le 2t-1
\]

cho nút không phải root, và:

\[
t \le \text{children} \le 2t.
\]

### Ví dụ t = 2

Khi `t=2`:

- Nút không phải root có từ `1` đến `3` khóa.
- Nút trong không phải root có từ `2` đến `4` con.
- Root có từ `1` đến `3` khóa nếu cây không rỗng.
- Một nút có tối đa `4` con.

Đây chính là **2–3–4 tree** (một cách nhìn của B-tree minimum degree 2): mỗi nút có thể là 2-node, 3-node hoặc 4-node, tùy số con 2, 3 hoặc 4.

```text
t = 2:

1-key node: [ 20 ]             2 children
2-key node: [ 10 | 20 ]        3 children
3-key node: [ 10 | 20 | 30 ]   4 children
```

### Ví dụ t = 3

Khi `t=3`:

- Mỗi nút không phải root có từ `2` đến `5` khóa.
- Một nút trong không phải root có từ `3` đến `6` con.
- Root không rỗng có từ `1` đến `5` khóa.

Một nút chứa tối đa năm khóa nên chia miền tìm kiếm thành tối đa sáu khoảng.

## 6. Quy ước B: order m là số con tối đa

Một quy ước khác định nghĩa **order `m` là số con tối đa** của một nút. Khi đó:

- Số khóa tối đa là `m−1`.
- Nút trong không phải root có ít nhất `ceil(m/2)` con.
- Số khóa tối thiểu của nút không phải root là `ceil(m/2)−1`.
- Root không phải lá có ít nhất hai con; root không rỗng có ít nhất một khóa.

Bảng công thức:

| Thuộc tính | Nút không phải root | Root |
|---|---:|---:|
| Số con tối thiểu nếu là nút trong | `ceil(m/2)` | `2` nếu là nút trong |
| Số con tối đa | `m` | `m` |
| Số khóa tối thiểu | `ceil(m/2)−1` | `1` nếu cây không rỗng |
| Số khóa tối đa | `m−1` | `m−1` |

Các giới hạn số con chỉ áp dụng cho **nút trong**; nút lá không có con nhưng vẫn phải tuân theo giới hạn số khóa.

### Ví dụ order m = 4

Nếu `m=4` là số con tối đa:

- Tối đa `3` khóa mỗi nút.
- Nút trong không phải root có tối thiểu `2` con, tương đương tối thiểu `1` khóa.
- Root trong có tối thiểu `2` con.

Vì `m=4=2t`, ta có `t=2`, khớp với định nghĩa minimum degree `t=2`.

### Ví dụ order m = 5

Nếu `m=5` là số con tối đa:

- Tối đa `4` khóa.
- Nút trong không phải root có tối thiểu `ceil(5/2)=3` con.
- Số khóa tối thiểu là `2`.

Một nút trong hợp lệ không phải root vì vậy có `2`, `3` hoặc `4` khóa, tương ứng `3`, `4` hoặc `5` con.

## 7. Chuyển đổi giữa hai quy ước

Với order `m` là **số con tối đa**, nếu `m` chẵn:

\[
m=2t \quad\Longleftrightarrow\quad t=\frac{m}{2}.
\]

Khi đó:

- Khóa tối đa: `m−1 = 2t−1`.
- Khóa tối thiểu: `ceil(m/2)−1 = t−1`.
- Con tối đa: `m = 2t`.
- Con tối thiểu: `ceil(m/2) = t`.

Hai quy ước cho cùng giới hạn.

Nếu `m` lẻ, không tồn tại số nguyên `t` để `m=2t`. Khi đó không nên ép công thức order `m` vào minimum degree `t` bằng cách làm tròn tùy ý. Hãy giữ nguyên định nghĩa của từng quy ước.

| Order `m` (max children) | Min keys của node thường | Max keys | Min children của node trong | Max children |
|---:|---:|---:|---:|---:|
| 3 | 1 | 2 | 2 | 3 |
| 4 | 1 | 3 | 2 | 4 |
| 5 | 2 | 4 | 3 | 5 |
| 6 | 2 | 5 | 3 | 6 |
| 7 | 3 | 6 | 4 | 7 |
| 8 | 3 | 7 | 4 | 8 |

Bảng giúp thấy rõ: công thức `ceil(m/2)−1` phụ thuộc cách định nghĩa `m` là **max children**. Nếu một tài liệu gọi `m` là max keys, bảng sẽ khác.

## 8. Vì sao bậc lẻ cần chú ý khi split?

Trong B-tree minimum degree `t`, một nút đầy có `2t−1` khóa. Khi tách, ta đưa khóa median thứ `t` lên cha, còn lại:

- `t−1` khóa ở nút trái.
- `t−1` khóa ở nút phải.

Hai nút con mới đều đạt đúng số khóa tối thiểu.

Với order `m` là max children lẻ, nút tối đa có `m−1` khóa. Nếu tách **ngay khi vừa đầy** trước khi chèn thêm khóa, sau khi đẩy một median lên chỉ còn `m−2` khóa để chia hai phía; không thể cho cả hai phía ít nhất `ceil(m/2)−1` khóa. Vì vậy một cách triển khai cho order lẻ thường **cho phép overflow tạm thời sau khi chèn**, rồi tách nút đã có `m` khóa thành hai nút, mỗi nút có đủ số khóa tối thiểu.

Ví dụ order `m=5`:

```text
Nút đầy hợp lệ:
    [ 10 | 20 | 30 | 40 ]     4 keys

Sau khi chèn thêm 50, overflow tạm:
    [ 10 | 20 | 30 | 40 | 50 ] 5 keys

Promote median 30:
        [ 30 ]
       /    \
 [10 | 20] [40 | 50]
    2 keys     2 keys

Mỗi nút con có ít nhất 2 khóa.
```

Đây là một lý do thực tế khiến thuật toán split và định nghĩa order trong sách có thể khác nhau. Với B-tree minimum degree `t`, thuật toán top-down thường **split nút con đầy trước khi đi xuống**, vì cấu trúc đầy có đúng `2t−1` khóa. Với một số quy ước order lẻ, thuật toán có thể cần **overflow rồi split** hoặc dùng một quy tắc phân phối khác được định nghĩa rõ.

## 9. Quy tắc về số khóa và số con

Với mọi nút trong B-tree:

\[
\boxed{\text{số con}=\text{số khóa}+1}
\]

đối với nút trong (internal node).

Ví dụ:

| Số khóa trong nút | Số con nếu là nút trong |
|---:|---:|
| 1 | 2 |
| 2 | 3 |
| 3 | 4 |
| 4 | 5 |

Nút lá không có con; công thức trên không áp dụng cho lá vì lá là điểm kết thúc của cây.

Một nút có `k` khóa:

```text
          [ k1 | k2 | ... | kk ]
         /    |          |     \
       C0    C1         Ck-1   Ck

key(C0) < k1
k1 < key(C1) < k2
...
key(Ck-1) < kk
key(Ck) > kk
```

Mỗi khóa phân cách một khoảng. Đây là cách tổng quát hóa bất biến BST từ hai nhánh thành nhiều nhánh.

## 10. Mọi lá ở cùng một độ sâu

B-tree là cây **cân bằng theo chiều sâu**: mọi nút lá nằm ở cùng một mức.

Ví dụ hợp lệ:

```text
                 [ 20 | 40 ]
                /     |     \
             [10]   [30]   [50 | 60]
              / \     ...      /  |  \
         (các lá ở cùng độ sâu)
```

Ví dụ không hợp lệ:

```text
                 [ 20 | 40 ]
                /     |     \
             [10]   [30]   [50]
              / \
            NIL  [5]

Một đường đã tới lá sớm hơn đường khác.
```

Trong ví dụ thứ hai, nếu một nhánh kết thúc trước các nhánh khác, bất biến độ sâu lá bị phá. B-tree không cân bằng bằng cách giữ hai con trái/phải có chiều cao tương đương như AVL; nó duy trì **tất cả lá cùng mức**, còn số khóa tối thiểu trong mỗi nút bảo đảm độ cao không tăng quá nhanh.

## 11. Root là ngoại lệ có chủ đích

Nếu áp dụng máy móc giới hạn tối thiểu của nút thường cho root, cây chỉ có một nút sẽ bị coi là không hợp lệ.

Quy tắc thường dùng:

- Nếu cây không rỗng, root có ít nhất một khóa.
- Root có thể có ít khóa hơn `t−1` (minimum degree) hoặc `ceil(m/2)−1` (order max children).
- Nếu root là nút trong, nó có ít nhất hai con.
- Nếu root là lá, nó có thể chứa từ một tới số khóa tối đa.
- Khi root trong chỉ còn một con sau khi xóa, có thể đưa con đó lên làm root mới.
- Nếu root lá bị xóa hết khóa, cây trở thành rỗng.

```text
Root một khóa:
        [ 20 ]
        /   \
      ...   ...

Root rỗng sau khi xóa khóa cuối:
        (empty tree)
```

Root có ngoại lệ vì nó không có cha để nhận khóa khi split hoặc để vay/gộp như nút con. Các thuật toán chèn/xóa phải xử lý root riêng.

## 12. Ví dụ một B-tree minimum degree 2

Với `t=2`, mỗi nút thường có từ một tới ba khóa. Một cây hợp lệ:

```text
                   [ 20 | 40 ]
                  /     |     \
           [ 5 | 10 ] [ 25 | 30 ] [ 50 | 60 | 70 ]

Các lá cùng độ sâu.
Nút root có 2 keys và 3 children.
Mỗi nút lá có từ 1 tới 3 keys.
```

Ta kiểm tra:

- Root có hai khóa, trong giới hạn `1..3`.
- Root có ba con, đúng `k+1`.
- Lá có hai, hai và ba khóa, đều trong `1..3`.
- Các khoảng khóa đúng thứ tự: trái nhỏ hơn 20, giữa nằm giữa 20 và 40, phải lớn hơn 40.
- Tất cả lá cùng độ sâu.

Với `t=2`, nếu một nút thường có ba khóa, nó đang **đầy**; nếu chỉ có một khóa, nó đang ở mức tối thiểu.

## 13. Ví dụ order 5 (max children = 5)

Theo quy ước order `m=5`:

- Nút thường có tối thiểu hai và tối đa bốn khóa.
- Nút trong thường có tối thiểu ba và tối đa năm con.
- Root có thể có một khóa nếu không rỗng.

Ví dụ:

```text
                     [ 30 | 60 ]
                   /      |      \
           [10 | 20] [40 | 50] [70 | 80 | 90]

Root: 2 keys, 3 children.
Các node lá: 2, 2, 3 keys.
Tất cả lá ở cùng độ sâu.
```

Nếu một tài liệu khác gọi “order 5” là **tối đa năm khóa**, không được dùng trực tiếp ví dụ này. Phải hỏi rõ hoặc đọc định nghĩa đầu tài liệu.

## 14. B-tree lưu khóa và con trỏ như thế nào?

Một nút trong có thể được hình dung như:

```text
Node:
    keys[0 .. k-1]       // đã sắp xếp
    children[0 .. k]     // k+1 con nếu là nút trong
    leaf                // có phải lá không
```

Trong cơ sở dữ liệu, mỗi khóa có thể kèm:

- Row identifier hoặc record pointer.
- Con trỏ tới trang con (child page pointer).
- Giá trị nhỏ gọn đủ để phân vùng khóa.
- Metadata như số khóa, cờ lá, mức độ sử dụng.

Một nút thường được bố trí để vừa một **page/block** có kích thước xác định. Khi đó số khóa tối đa phụ thuộc kích thước page, kích thước khóa, kích thước con trỏ và header.

Nếu page có dung lượng byte `P`, header chiếm `H`, mỗi khóa/record entry chiếm trung bình `K`, mỗi child pointer chiếm `C`, số khóa `q` phải thỏa gần đúng:

\[
H + qK + (q+1)C \le P
\]

Đây là mô hình ước lượng đơn giản; bố trí thực tế có thể có slot array, prefix compression, variable-length key và alignment.

**Bậc của B-tree trong triển khai thực tế thường là hệ quả của kích thước page và entry**, không chỉ là một con số lý thuyết tùy ý.

## 15. Vì sao B-tree có chiều cao logarithmic?

Xét B-tree minimum degree `t`, với `t ≥ 2`. Gọi `h` là số cạnh từ root tới một lá (root ở độ sâu 0).

Để cây có chiều cao `h` mà vẫn có ít nút nhất:

- Root có ít nhất một khóa và, nếu `h>0`, ít nhất hai con.
- Mỗi nút trong ở các mức tiếp theo có ít nhất `t` con.
- Mỗi nút không phải root có ít nhất `t−1` khóa.

Số khóa tối thiểu theo mức:

| Mức | Số nút tối thiểu | Số khóa tối thiểu ở mức |
|---:|---:|---:|
| 0 (root) | 1 | 1 |
| 1 | 2 | `2(t−1)` |
| 2 | `2t` | `2t(t−1)` |
| 3 | `2t²` | `2t²(t−1)` |
| ... | ... | ... |
| h | `2t^(h−1)` | `2t^(h−1)(t−1)` |

Cộng lại:

\[
n \ge 1 + 2(t-1)(1+t+\cdots+t^{h-1})
\]

Vì tổng cấp số nhân là `(t^h−1)/(t−1)`:

\[
\boxed{n \ge 2t^h-1.}
\]

Suy ra:

\[
\boxed{h \le \log_t\left(\frac{n+1}{2}\right).}
\]

Do đó chiều cao là `O(log_t n)`. Giá trị `t` càng lớn, fan-out càng cao và số tầng thường càng thấp.

## 16. Chi phí tìm kiếm và số lần đọc trang

Để tìm khóa `q`, bắt đầu ở root:

1. Tìm vị trí của `q` trong dãy khóa của nút hiện tại.
2. Nếu thấy khóa, trả kết quả.
3. Nếu không thấy và nút là lá, kết luận không tồn tại.
4. Nếu không thấy và nút là nút trong, chọn con tương ứng với khoảng khóa rồi đi xuống.

Mã giả:

```text
search(node, q):
    i = first index such that node.keys[i] >= q

    if i < node.key_count and node.keys[i] == q:
        return FOUND

    if node.is_leaf:
        return NOT_FOUND

    return search(node.children[i], q)
```

Mỗi tầng cần đọc một nút. Vì chiều cao `h=O(log_t n)`, số lần truy cập nút/page là:

\[
O(\log_t n).
\]

Chi phí so sánh bên trong một nút phụ thuộc cách tìm:

- Quét tuyến tính `k` khóa: `O(k)` so sánh mỗi nút.
- Binary search trong mảng khóa đã sắp xếp: `O(log k)` so sánh mỗi nút.

Nếu node có fan-out lớn và nằm trong một page, **một lần đọc page** có thể lấy được nhiều khóa cùng lúc. B-tree tối ưu số lần truy cập page; nó không làm mọi phép so sánh CPU biến mất.

## 17. B-tree và BST: khác nhau ở đâu?

| Tiêu chí | BST | B-tree |
|---|---|---|
| Số khóa mỗi nút | Thường 1 | Nhiều khóa đã sắp xếp |
| Số con tối đa | 2 | Nhiều, phụ thuộc bậc/fan-out |
| Cân bằng | BST thường không tự cân bằng; AVL/RB có quy tắc riêng | Mọi lá cùng độ sâu và có occupancy bounds |
| Chiều cao | Có thể `Θ(n)` nếu lệch | `O(log_t n)` khi thỏa quy tắc |
| Truy cập bộ nhớ | Thường qua nhiều node nhỏ | Nút lớn, phù hợp page/block |
| Tìm kiếm | Đi trái/phải theo từng khóa | Tìm khoảng trong node rồi chọn một trong nhiều con |
| Ứng dụng điển hình | Cấu trúc trong RAM | Chỉ mục và lưu trữ có block/page lớn |

B-tree không chỉ là BST có thêm con. **Quy tắc số khóa tối thiểu/tối đa và độ sâu lá bằng nhau** là phần tạo nên bảo đảm chiều cao.

## 18. Định nghĩa occupancy và tỷ lệ lấp đầy

Trong một nút, số khóa hiện tại có thể được so với số khóa tối đa để đo mức lấp đầy:

\[
\mathrm{occupancy}(v)=
\frac{\mathrm{key\_count}(v)}{\mathrm{max\_keys}}.
\]

Ví dụ B-tree minimum degree `t=3` có tối đa năm khóa:

- Nút có hai khóa: occupancy `2/5 = 40%` và đang ở mức tối thiểu.
- Nút có ba khóa: occupancy `3/5 = 60%`.
- Nút có năm khóa: occupancy `100%`, đã đầy.

Occupancy là mô tả mức sử dụng một nút; nó không đồng nghĩa với load factor của hash table. B-tree cần giữ **mức tối thiểu** để tránh cây cao quá mức và **mức tối đa** để bảo đảm một node/page có giới hạn kích thước.

Một cây có nhiều nút ở sát mức tối thiểu vẫn hợp lệ, miễn các bất biến được giữ. Việc phân phối khóa trong thực tế phụ thuộc lịch sử insert/delete và chiến lược split/borrow/merge.

## 19. Liên hệ với thao tác chèn và split

Định nghĩa occupancy quyết định khi nào một nút phải tách.

Với minimum degree `t`, một nút đầy có `2t−1` khóa. Khi cần chèn vào một nút con đầy:

1. Tạo hai nút con từ các khóa hai bên median.
2. Đẩy khóa median thứ `t` lên cha.
3. Mỗi nút mới giữ `t−1` khóa.
4. Nếu cha đầy, việc tách có thể tiếp tục lên trên.
5. Nếu root đầy, tạo root mới với một khóa median và hai con.

```text
Ví dụ t=2, split node đầy:

       [ 10 | 20 | 30 ]
                │
              promote 20
                ▼
              [ 20 ]
             /      \
          [10]      [30]
```

Trong cách chèn top-down, thuật toán split một con đầy **trước khi đi xuống con đó**, để nút nhận khóa mới còn chỗ. Vì vậy một node có đúng `2t−1` khóa là trạng thái đầy rõ ràng.

Với order `m` lẻ theo quy ước max children, như mục 8 đã giải thích, chiến lược split có thể cần cho phép overflow tạm rồi phân chia. Do đó hãy đọc cả **định nghĩa occupancy và thuật toán split** trong cùng một tài liệu.

## 20. Liên hệ với xóa, borrow và merge

Khi xóa, một nút không phải root có thể giảm xuống dưới số khóa tối thiểu. B-tree khôi phục occupancy bằng:

- **Borrow/redistribute:** mượn một khóa từ sibling qua cha, đồng thời chuyển một child pointer tương ứng nếu là nút trong.
- **Merge:** gộp node thiếu khóa với một sibling và đưa khóa phân cách từ cha xuống node mới.
- **Root shrink:** nếu root mất khóa cuối cùng và chỉ còn một con, đưa con đó lên làm root mới.

Ví dụ ở minimum degree `t=2`, một node thường cần ít nhất một khóa. Nếu node con trở thành rỗng, nó không còn hợp lệ; phải mượn hoặc gộp. Bài này tập trung vào định nghĩa và quy ước bậc, nhưng **giới hạn occupancy chính là điều kiện nền cho thuật toán xóa**.

## 21. Chọn bậc B-tree trong thực tế

Không phải cứ chọn `t` lớn nhất là luôn tốt. Bậc/fan-out phụ thuộc:

1. **Kích thước page/block:** nút cần vừa trong đơn vị I/O mong muốn.
2. **Kích thước khóa:** khóa dài làm số entry trong một page giảm.
3. **Kích thước con trỏ:** child page ID hoặc pointer chiếm dung lượng.
4. **Compression:** prefix compression hoặc key truncation có thể tăng fan-out.
5. **Tỷ lệ insert/delete:** occupancy trung bình ảnh hưởng số split/merge và độ ổn định.
6. **Cache CPU:** node quá lớn có thể gây chi phí quét khóa hoặc cache miss khác nhau.
7. **Workload:** tìm kiếm, range scan, chèn, xóa và cập nhật có tỷ lệ khác nhau.

Trong hệ quản trị cơ sở dữ liệu, bậc thực tế thường được suy ra từ page size và kích thước entry, rồi đo trên workload. Công thức lý thuyết giải thích xu hướng, nhưng benchmark và thiết kế page mới quyết định cấu hình phù hợp.

## 22. Những nhầm lẫn thường gặp

| Nhầm lẫn | Vì sao sai? | Cách hiểu đúng |
|---|---|---|
| “Bậc 5 luôn nghĩa là tối đa 5 khóa” | Có tài liệu dùng bậc là số con tối đa | Kiểm tra định nghĩa `order` ở tài liệu |
| “Order `m` bằng minimum degree `t`” | Hai tham số có nghĩa khác nhau | Ghi rõ `m=max children`, `t=minimum degree` |
| “Nút nào cũng cần tối thiểu `t−1` khóa, kể cả root” | Root có ngoại lệ | Root không rỗng cần ít nhất một khóa |
| “Nút có `k` khóa thì có `k` con” | Với nút trong, số con là `k+1` | Một khóa phân chia hai khoảng |
| “Mọi nút lá có thể ở độ sâu khác nhau” | Phá bất biến cân bằng B-tree | Tất cả lá cùng độ sâu |
| “B-tree là cây nhị phân” | Nút có thể có nhiều hơn hai con | B-tree là cây tìm kiếm nhiều nhánh |
| “Bậc càng lớn thì mọi thao tác đều miễn phí hơn” | Node lớn hơn và xử lý nhiều khóa hơn | Fan-out giảm chiều cao nhưng có chi phí trong node |
| “B-tree chỉ tối ưu so sánh CPU” | Mục tiêu quan trọng là giảm page I/O | Đo cả node/page access và so sánh trong node |
| “Order lẻ split y hệt minimum degree `t`” | Occupancy và số khóa overflow khác | Xem thuật toán split của đúng quy ước |
| “Cây chỉ cần đúng thứ tự khóa” | Có thể vi phạm occupancy hoặc leaf depth | Kiểm tra toàn bộ bất biến |

## 23. Bài tập vận dụng

**Bài 1 — Minimum degree.** Với B-tree minimum degree `t=3`, một nút không phải root có tối thiểu và tối đa bao nhiêu khóa? Nút trong có bao nhiêu con tối thiểu/tối đa?

**Gợi ý:** `2..5` khóa; `3..6` con.

**Bài 2 — Root exception.** Một B-tree `t=4` chỉ có root chứa một khóa. Cây có hợp lệ không?

**Gợi ý:** Có. Root không rỗng cần ít nhất một khóa; giới hạn `t−1` áp dụng cho nút không phải root.

**Bài 3 — Order max children.** Với `m=6`, số khóa tối đa và số khóa tối thiểu của nút thường là bao nhiêu?

**Gợi ý:** Tối đa `5`; tối thiểu `ceil(6/2)−1=2`.

**Bài 4 — So sánh hai quy ước.** Khi `m=8` là số con tối đa, minimum degree tương ứng là bao nhiêu?

**Gợi ý:** `m=2t`, nên `t=4`.

**Bài 5 — Order lẻ.** Với `m=5` max children, vì sao split một nút đang có bốn khóa ngay trước khi chèn có thể không tạo được hai nút con đều đủ hai khóa?

**Gợi ý:** Đưa một median lên chỉ còn ba khóa để chia hai bên; không thể chia thành hai phía mỗi bên hai khóa. Cần overflow tạm thành năm khóa rồi split median để hai phía có hai khóa.

**Bài 6 — Số con.** Một nút trong có ba khóa. Nó phải có bao nhiêu con?

**Gợi ý:** Bốn con, vì số con bằng số khóa cộng một.

**Bài 7 — Khoảng khóa.** Nút chứa `[20 | 40 | 70]`. Khóa `55` phải đi vào cây con nào?

**Gợi ý:** Khoảng `(40,70)`, tức child `C2` nếu đánh chỉ số từ 0.

**Bài 8 — Leaf depth.** Một cây có mọi nút thỏa occupancy nhưng một lá ở độ sâu 2, lá khác ở độ sâu 3. Đây có phải B-tree hợp lệ không?

**Gợi ý:** Không. Mọi lá phải cùng độ sâu.

**Bài 9 — Height bound.** Với `t=2`, nếu cây có chiều cao `h=3` (số cạnh root tới lá), số khóa tối thiểu theo cận `2t^h−1` là bao nhiêu?

**Gợi ý:** `2·2³−1=15`.

**Bài 10 — Page layout.** Nếu page có `P=4096` byte, header `H=64`, mỗi khóa entry `K=16`, mỗi child pointer `C=8`, hãy tìm số khóa `q` lớn nhất thỏa `H+qK+(q+1)C≤P`.

**Gợi ý:** `72+24q≤4096`, nên `q≤167` (vì `24·167=4008`, còn `q=168` vượt giới hạn).

**Bài 11 — Root shrink.** Sau khi xóa, root trong chỉ còn một child và không còn khóa. Điều gì nên xảy ra?

**Gợi ý:** Đưa child duy nhất lên làm root mới, đặt parent của nó thành NIL/None theo cài đặt.

**Bài 12 — Đọc tài liệu.** Tài liệu ghi “order 5” nhưng không nói order là max keys hay max children. Có nên áp dụng công thức `ceil(5/2)−1` ngay không?

**Gợi ý:** Chưa. Phải xác định ý nghĩa order trước; công thức trong bài chỉ áp dụng khi `m` là số con tối đa.

## 24. Checklist đọc hoặc thiết kế một B-tree

Trước khi dùng công thức bậc trong sách, API hoặc mã nguồn, hãy hỏi:

1. **Order đang chỉ điều gì?** Số con tối đa hay số khóa tối đa?
2. **Có tham số minimum degree `t` không?** Nếu có, `t` là bậc tối thiểu theo công thức nào?
3. **Số khóa tối đa là bao nhiêu?** `2t−1` hay `m−1` theo quy ước đã chọn?
4. **Số khóa tối thiểu của node thường là bao nhiêu?**
5. **Root có ngoại lệ nào?** Root lá, root trong và cây rỗng được biểu diễn ra sao?
6. **Số con có bằng số khóa cộng một không?** Với node trong, phải là `k+1`.
7. **Mọi lá có cùng độ sâu không?**
8. **Khóa trong node và khoảng của các child có được sắp đúng không?**
9. **Nếu bậc lẻ, split diễn ra trước hay sau overflow?**
10. **Kích thước node có vừa page/block không?**
11. **Chi phí đang đo là so sánh CPU, node visit hay page I/O?**
12. **Thuật toán insert/delete có dùng đúng cùng quy ước occupancy không?**

## 25. Tổng kết

**B-tree là cây tìm kiếm nhiều nhánh có các nút chứa nhiều khóa đã sắp xếp, các cây con chia miền khóa, và mọi lá ở cùng độ sâu.** Giới hạn số khóa tối thiểu/tối đa giúp giữ cây cân bằng và bảo đảm chiều cao logarithmic; fan-out lớn làm giảm số nút/page phải truy cập khi tìm kiếm.

Khi nói về bậc, cần ghi rõ quy ước. Với **minimum degree `t`**, nút thường có `t−1..2t−1` khóa và `t..2t` con nếu là nút trong. Với **order `m` là số con tối đa**, nút thường có `ceil(m/2)−1..m−1` khóa và `ceil(m/2)..m` con nếu là nút trong. Root có ngoại lệ: cây không rỗng cần ít nhất một khóa; root trong có ít nhất hai con. Hai quy ước khớp trực tiếp khi `m=2t`.

Đặc biệt, order lẻ có thể yêu cầu chiến lược split sau overflow, trong khi minimum degree `t` thường dùng split-before-descent trên nút đầy `2t−1` khóa. **Đừng áp dụng công thức chỉ dựa trên từ “bậc”**: hãy xác định số con tối đa, số khóa tối đa, mức tối thiểu và ngoại lệ root trước khi phân tích hoặc cài đặt B-tree.
