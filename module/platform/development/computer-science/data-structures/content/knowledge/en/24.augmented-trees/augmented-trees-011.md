# Cây Cartesian và quan hệ với truy vấn cực trị trên đoạn

## 1. Tìm phần tử nhỏ nhất trên một đoạn

Cho mảng A có n phần tử. Một truy vấn cực tiểu trên đoạn (*Range Minimum Query*, viết tắt **RMQ**) yêu cầu tìm giá trị nhỏ nhất hoặc vị trí của giá trị nhỏ nhất trong đoạn:

\[
A[l..r],\qquad 0\le l\le r<n.
\]

Ví dụ, với:

```text
A = [4, 2, 2, 7, 1, 5]
```

ta có:

- RMQ(0, 3) trả về giá trị 2.
- RMQ(2, 5) trả về giá trị 1.
- RMQ(3, 5) trả về giá trị 1.

Nếu chỉ cần một truy vấn, quét đoạn là đủ. Nhưng nếu có hàng triệu truy vấn trên cùng mảng tĩnh, quét lại từng đoạn có thể tốn O(n) cho mỗi truy vấn. Ta cần tiền xử lý để trả lời nhanh.

**Cây Cartesian** (*Cartesian tree*) là một cây nhị phân gắn với một dãy, giữ đồng thời thứ tự các phần tử và thứ tự cực trị. Với min-Cartesian tree, thứ tự inorder của cây chính là thứ tự chỉ số trong mảng, còn mỗi nút có giá trị không lớn hơn các nút con. Nhờ hai tính chất này, RMQ trên đoạn có thể chuyển thành truy vấn **tổ tiên chung thấp nhất** (*Lowest Common Ancestor*, LCA) giữa hai nút đầu mút.

Trong chương **Cây tăng cường** của module **COMPUTER_SCIENCE_DATA_STRUCTURES**, bài này xây dựng cây Cartesian bằng ngăn xếp đơn điệu, phát biểu quan hệ RMQ–LCA, xử lý giá trị trùng bằng quy tắc phá hòa xác định, và so sánh các cách dùng cây Cartesian với sparse table và segment tree.

**Sau bài học, bạn có thể:**

1. Phát biểu hai bất biến của cây Cartesian: inorder và heap.
2. Xây min-Cartesian tree trong O(n) bằng monotonic stack.
3. Giải thích vì sao RMQ(l,r) tương ứng với LCA của hai nút l và r.
4. Xử lý phần tử trùng nhau bằng một thứ tự ưu tiên toàn phần.
5. Dùng binary lifting để trả lời RMQ thông qua LCA.
6. Chuyển từ min-Cartesian tree sang max-Cartesian tree.
7. Chọn giữa quét trực tiếp, sparse table, Cartesian tree và segment tree theo workload.

## 2. Hai bất biến định nghĩa cây Cartesian

Với mảng A[0..n-1], mỗi nút của cây Cartesian đại diện cho đúng một chỉ số của mảng.

Một **min-Cartesian tree** thỏa mãn hai bất biến:

### 2.1. Bất biến inorder

Duyệt cây theo thứ tự inorder (trái, nút, phải) phải thu được các chỉ số:

\[
0,1,2,\ldots,n-1.
\]

Nói cách khác, nếu nút có chỉ số i:

- Mọi nút trong cây con trái có chỉ số nhỏ hơn i.
- Mọi nút trong cây con phải có chỉ số lớn hơn i.

Do đó, thứ tự vị trí ban đầu trong mảng luôn được giữ nguyên.

### 2.2. Bất biến min-heap

Giá trị tại cha không lớn hơn giá trị tại con:

\[
A[parent(i)]\le A[i].
\]

Nếu mọi giá trị khác nhau, gốc của cây là vị trí có giá trị nhỏ nhất trong toàn mảng. Tương tự, gốc của mỗi cây con là vị trí nhỏ nhất trong đoạn chỉ số mà cây con đó đại diện.

### 2.3. Ví dụ

Với mảng:

```text
Chỉ số:  0  1  2  3  4  5
Giá trị:  4  2  2  7  1  5
```

Một min-Cartesian tree theo quy tắc chọn phần tử nhỏ nhất bên trái khi hòa có dạng:

```text
                 4:1
                /   \
             1:2     5:5
            /   \
          0:4   2:2
                   \
                    3:7
```

Nhãn i:v nghĩa là nút ở chỉ số i, có giá trị v. Duyệt inorder thu được 0,1,2,3,4,5; mỗi cha có giá trị không lớn hơn các con.

Đây là một cây tìm kiếm theo **chỉ số** và đồng thời là một heap theo **giá trị**. Nó không phải heap mảng thông thường: quan hệ cha–con được tạo sao cho cả hai bất biến cùng đúng.

## 3. Quan hệ với treap

Treap kết hợp:

- BST invariant theo khóa.
- Heap invariant theo priority.

Cây Cartesian của mảng có thể xem là một treap đặc biệt:

- Khóa BST là chỉ số i.
- Priority heap là giá trị A[i].
- Hình dạng cây được xác định bởi dãy chỉ số và dãy giá trị.

Với min-Cartesian tree, priority nhỏ hơn phải nằm cao hơn. Với treap thường, priority có thể là số ngẫu nhiên; ở đây priority đến trực tiếp từ mảng.

Điểm khác biệt thực tế là cây Cartesian biểu diễn một dãy cố định. Nếu thay đổi giá trị mảng, hình dạng cây có thể phải thay đổi đáng kể. Cây không tự hỗ trợ cập nhật điểm với chi phí logarithmic như một segment tree.

## 4. Giá trị trùng và quy tắc phá hòa

Nếu mảng có giá trị trùng, điều kiện heap không nghiêm ngặt parent <= child có thể cho phép nhiều hình dạng cây cùng hợp lệ. Để cây duy nhất và kết quả RMQ xác định, ta cần một quy tắc phá hòa.

Trong bài này, ta chọn **vị trí xuất hiện bên trái nhất** khi nhiều phần tử cùng là cực tiểu.

Định nghĩa priority toàn phần:

\[
priority(i)=(A[i],i).
\]

So sánh tuple theo thứ tự từ điển:

- So sánh giá trị trước.
- Nếu giá trị bằng nhau, chỉ số nhỏ hơn có priority nhỏ hơn.

Khi đó, cây thỏa min-heap theo priority tuple. Trong mỗi đoạn, nút có priority nhỏ nhất chính là phần tử có giá trị nhỏ nhất và chỉ số nhỏ nhất trong các vị trí đạt cực tiểu.

### 4.1. Ví dụ hòa

```text
A = [4, 2, 2, 7, 1, 5]

Trong đoạn [0, 3]:
  giá trị nhỏ nhất là 2
  xuất hiện ở chỉ số 1 và 2
  quy tắc leftmost chọn chỉ số 1
```

Nếu muốn chọn vị trí bên phải nhất, có thể dùng priority (A[i], -i) hoặc đảo điều kiện so sánh tương ứng. Quan trọng là dùng cùng một quy tắc trong lúc xây cây và khi diễn giải kết quả.

## 5. Vì sao RMQ trở thành LCA?

Định lý quan trọng:

> Với min-Cartesian tree được xây theo một thứ tự priority toàn phần nhất quán, nút LCA của hai nút có chỉ số l và r chính là vị trí có priority nhỏ nhất trong đoạn A[l..r].

Vì priority được định nghĩa là (A[i], i), điều này có nghĩa LCA trả về vị trí của phần tử nhỏ nhất bên trái nhất trong đoạn.

### 5.1. Trực giác từ inorder

Trong cây nhị phân có thứ tự inorder theo chỉ số, mọi cây con đại diện cho một đoạn chỉ số liên tiếp.

Với hai chỉ số l <= r, tổ tiên chung thấp nhất của hai nút l và r là nút thấp nhất có cây con chứa cả hai. Do thứ tự inorder được giữ, chỉ số của nút LCA nằm giữa l và r.

### 5.2. Trực giác từ min-heap

Toàn bộ các nút có chỉ số từ l tới r nằm trong cây con của LCA. Do LCA là cha hoặc tổ tiên của mọi nút trong cây con và cây giữ bất biến min-heap, priority của LCA không lớn hơn priority của bất kỳ nút nào trong đoạn.

Vì LCA cũng nằm trong đoạn, nó chính là phần tử có priority nhỏ nhất của đoạn.

Ngược lại, nút có priority nhỏ nhất trong đoạn phải là nút phân chia hai đầu mút trong cây có thứ tự; nó là tổ tiên chung thấp nhất của hai đầu mút. Vì vậy hai vị trí trùng nhau.

### 5.3. Ví dụ

Với:

```text
A = [4, 2, 2, 7, 1, 5]
```

Ta có:

| Truy vấn | Các giá trị | Vị trí cực tiểu theo quy tắc | LCA |
| --- | --- | ---: | ---: |
| [0,3] | [4,2,2,7] | 1 | 1 |
| [2,5] | [2,7,1,5] | 4 | 4 |
| [3,5] | [7,1,5] | 4 | 4 |
| [0,5] | [4,2,2,7,1,5] | 4 | 4 |
| [1,2] | [2,2] | 1 | 1 |

Như vậy, thay vì quét đoạn để tìm min, ta có thể xây cây Cartesian một lần, rồi trả lời mỗi truy vấn bằng LCA.

## 6. Xây cây Cartesian bằng ngăn xếp đơn điệu

Ta cần xây cây sao cho:

- Thứ tự inorder là thứ tự chỉ số tăng dần.
- Priority tăng dần từ cha xuống con (min-heap).

Một **ngăn xếp đơn điệu** (*monotonic stack*) giữ các nút trên đường biên phải của cây. Khi đọc chỉ số mới i từ trái sang phải, ta loại khỏi đỉnh stack mọi nút có priority lớn hơn priority của i.

Các nút bị loại tạo thành một cây con sẽ trở thành cây con trái của nút i. Nếu stack vẫn còn phần tử, i trở thành cây con phải mới của đỉnh stack.

### 6.1. Thuật toán

Với mỗi chỉ số i:

1. Đặt last = null.
2. Trong khi stack không rỗng và priority của i nhỏ hơn priority ở đỉnh stack, pop nút đó và gán nó cho last.
3. Nếu stack còn phần tử, gán i làm con phải của đỉnh stack.
4. Nếu last tồn tại, gán last làm con trái của i.
5. Push i vào stack.

Sau khi xử lý hết mảng, phần tử ở đáy stack là gốc của cây.

### 6.2. Mã giả

```text
BUILD-CARTESIAN(A):
    left  = mảng n phần tử, ban đầu null
    right = mảng n phần tử, ban đầu null
    parent = mảng n phần tử, ban đầu null
    stack = rỗng

    với i từ 0 tới n-1:
        last = null

        trong khi stack không rỗng
          và priority(i) < priority(stack.top):
            last = stack.pop()

        nếu stack không rỗng:
            right[stack.top] = i
            parent[i] = stack.top

        nếu last khác null:
            left[i] = last
            parent[last] = i

        stack.push(i)

    root = stack.bottom nếu n > 0, ngược lại null
    trả left, right, parent, root
```

### 6.3. Vì sao mỗi nút chỉ bị push/pop một lần?

Mỗi chỉ số được push đúng một lần khi ta đọc nó. Sau đó, nó có thể bị pop tối đa một lần và không bao giờ quay lại stack.

Vì vậy, dù có một vòng while lồng trong vòng for, tổng số lần push và pop trên toàn bộ thuật toán là O(n), không phải O(n²).

Kết quả:

- Thời gian xây cây: O(n).
- Bộ nhớ cho các mảng liên kết và stack: O(n).

## 7. Theo dõi quá trình xây cây

Với mảng:

```text
Chỉ số:  0  1  2  3  4  5
Giá trị:  4  2  2  7  1  5
```

Dùng priority (value,index):

| Chỉ số đang đọc | Priority | Hành động chính | Stack sau bước |
| ---: | --- | --- | --- |
| 0 | (4,0) | Push 0 | [0] |
| 1 | (2,1) | Pop 0; 0 thành con trái của 1 | [1] |
| 2 | (2,2) | Không pop vì (2,2) > (2,1); 2 là con phải của 1 | [1,2] |
| 3 | (7,3) | 3 là con phải của 2 | [1,2,3] |
| 4 | (1,4) | Pop 3, 2, 1; cây gốc 1 thành con trái của 4 | [4] |
| 5 | (5,5) | 5 là con phải của 4 | [4,5] |

Gốc cuối cùng là chỉ số 4, có giá trị 1, cũng là cực tiểu toàn mảng.

### 7.1. Kiểm tra inorder

Từ cấu trúc thu được:

```text
          4
         / \
        1   5
       / \
      0   2
           \
            3
```

Các nhãn trong hình này là chỉ số; khi đọc inorder ta thu được 0,1,2,3,4,5.

## 8. Cài đặt min-Cartesian tree bằng Python

Implementation lưu ba mảng left, right, parent. Mỗi nút là một chỉ số của mảng. Quy tắc priority (value,index) bảo đảm phần tử cực tiểu bên trái nhất được chọn khi có giá trị trùng.

Các giá trị phải có một thứ tự toàn phần nhất quán để Python so sánh được các tuple priority. Nếu dữ liệu có NaN hoặc kiểu giá trị không so sánh trực tiếp được, hãy chuẩn hóa hoặc truyền một khóa so sánh riêng trước khi xây cây.

```python
def build_min_cartesian(values):
    values = list(values)
    n = len(values)

    left = [-1] * n
    right = [-1] * n
    parent = [-1] * n
    stack = []

    for i in range(n):
        last = -1
        current_priority = (values[i], i)

        while stack:
            top = stack[-1]
            top_priority = (values[top], top)
            if current_priority >= top_priority:
                break
            last = stack.pop()

        if stack:
            p = stack[-1]
            right[p] = i
            parent[i] = p

        if last != -1:
            left[i] = last
            parent[last] = i

        stack.append(i)

    root = stack[0] if stack else -1
    return values, left, right, parent, root
```

### 8.1. Vì sao điều kiện so sánh là current_priority < top_priority?

Ta muốn priority nhỏ hơn nằm gần gốc hơn. Khi phần tử mới có priority nhỏ hơn đỉnh stack, các nút bị pop phải nằm bên dưới nút mới trong heap.

Với hai giá trị bằng nhau, chỉ số mới luôn lớn hơn chỉ số cũ. Do priority là tuple (value,index), phần tử cũ có priority nhỏ hơn và không bị pop. Vì thế phần tử bên trái được giữ làm cực tiểu khi hòa.

### 8.2. Kiểm tra kết quả

```python
values, left, right, parent, root = build_min_cartesian(
    [4, 2, 2, 7, 1, 5]
)

assert root == 4
assert left[4] == 1
assert right[4] == 5
assert left[1] == 0
assert right[1] == 2
assert right[2] == 3
```

## 9. Dùng LCA để trả lời RMQ

Sau khi có cây Cartesian, bài toán RMQ trở thành:

1. Xem hai đầu mút l và r là hai nút của cây.
2. Tìm tổ tiên chung thấp nhất của chúng.
3. Trả về giá trị tại nút LCA hoặc chính chỉ số của nút đó.

Ta cần một cấu trúc LCA. Có nhiều lựa chọn, tùy trade-off tiền xử lý, bộ nhớ và thời gian truy vấn.

### 9.1. Binary lifting

Với mỗi nút v, lưu:

\[
up[k][v]=\text{tổ tiên của v cách }2^k\text{ cạnh}.
\]

up[0][v] là cha trực tiếp. Các mức tiếp theo:

\[
up[k][v]=up[k-1][up[k-1][v]].
\]

Ta cũng lưu độ sâu depth[v].

Để tìm LCA(u,v):

1. Nâng nút sâu hơn lên cho hai nút cùng độ sâu.
2. Nếu hai nút đã bằng nhau, đó là LCA.
3. Từ mức nhảy lớn xuống nhỏ, nếu tổ tiên 2^k của hai nút khác nhau, nâng cả hai.
4. Cha trực tiếp của hai nút cuối cùng là LCA.

Chi phí:

- Tiền xử lý: O(n log n).
- Bộ nhớ: O(n log n).
- Mỗi truy vấn LCA: O(log n).

### 9.2. Cài đặt Cartesian RMQ với binary lifting

Lớp sau kết hợp xây Cartesian tree và bảng tổ tiên. Phần duyệt cây dùng stack để tránh đệ quy sâu.

```python
class CartesianRMQ:
    def __init__(self, values):
        (
            self.values,
            self.left,
            self.right,
            self.parent,
            self.root,
        ) = build_min_cartesian(values)

        n = len(self.values)
        self.depth = [0] * n

        if n == 0:
            self.up = [[]]
            return

        # Tính depth bằng duyệt cây từ gốc.
        todo = [self.root]
        while todo:
            node = todo.pop()
            for child in (self.left[node], self.right[node]):
                if child != -1:
                    self.depth[child] = self.depth[node] + 1
                    todo.append(child)

        # Root tự là tổ tiên ở mọi mức để tránh chỉ số -1.
        first = [
            p if p != -1 else v
            for v, p in enumerate(self.parent)
        ]
        self.up = [first]

        levels = max(1, n.bit_length())
        for _ in range(1, levels):
            previous = self.up[-1]
            self.up.append([
                previous[previous[v]]
                for v in range(n)
            ])

    def lca(self, u, v):
        n = len(self.values)
        if not (0 <= u < n and 0 <= v < n):
            raise IndexError("node index outside the tree")

        if self.depth[u] < self.depth[v]:
            u, v = v, u

        # Đưa u lên cùng độ sâu với v.
        difference = self.depth[u] - self.depth[v]
        bit = 0
        while difference:
            if difference & 1:
                u = self.up[bit][u]
            difference >>= 1
            bit += 1

        if u == v:
            return u

        # Nâng đồng thời, giữ hai nút ở hai nhánh khác nhau.
        for bit in range(len(self.up) - 1, -1, -1):
            if self.up[bit][u] != self.up[bit][v]:
                u = self.up[bit][u]
                v = self.up[bit][v]

        return self.parent[u]

    def query_index(self, left, right):
        n = len(self.values)
        if not (0 <= left < n and 0 <= right < n):
            raise IndexError("query endpoint outside the array")
        if left > right:
            left, right = right, left
        return self.lca(left, right)

    def query(self, left, right):
        index = self.query_index(left, right)
        return index, self.values[index]


rmq = CartesianRMQ([4, 2, 2, 7, 1, 5])
assert rmq.query(0, 3) == (1, 2)
assert rmq.query(2, 5) == (4, 1)
assert rmq.query(3, 5) == (4, 1)
assert rmq.query(0, 5) == (4, 1)
assert rmq.query(1, 2) == (1, 2)
```

API query trả về cả chỉ số và giá trị. Nếu chỉ cần giá trị, có thể lấy phần tử thứ hai của tuple. Trả chỉ số cũng hữu ích khi caller cần truy cập payload hoặc xử lý trường hợp nhiều phần tử bằng nhau.

### 9.3. Mảng phải tĩnh sau tiền xử lý

Lớp CartesianRMQ sao chép mảng lúc khởi tạo. Nếu dữ liệu nguồn thay đổi sau đó, cây và bảng tổ tiên vẫn mô tả dữ liệu cũ. Muốn truy vấn trên mảng mới, hãy xây lại cấu trúc.

## 10. Có thể đạt truy vấn O(1) không?

Binary lifting trả lời LCA trong O(log n). Ta có thể thay bằng LCA dựa trên Euler tour:

1. Duyệt cây theo DFS.
2. Ghi nút mỗi lần đi vào và ghi lại cha khi quay về từ một cây con.
3. Mảng Euler có độ dài 2n-1.
4. Ghi vị trí xuất hiện đầu tiên của mỗi nút và độ sâu tương ứng.
5. LCA(u,v) là nút có độ sâu nhỏ nhất trong đoạn Euler giữa lần xuất hiện đầu tiên của u và v.

Khi truy vấn, chuẩn hóa hai vị trí xuất hiện đầu tiên thành a <= b. Sparse table lưu vị trí có độ sâu nhỏ nhất trong đoạn Euler [a,b]; nút ở vị trí đó mới là kết quả LCA. Chỉ lưu giá trị độ sâu nhỏ nhất là chưa đủ để trả về node ID.

Nếu xây sparse table trên mảng độ sâu Euler:

- Độ dài Euler: O(n).
- Tiền xử lý sparse table: O(n log n).
- Truy vấn min độ sâu: O(1).
- Suy ra LCA và RMQ: O(1).

Như vậy, Cartesian tree có thể kết hợp với Euler tour và sparse table để trả lời RMQ tĩnh trong O(1) sau O(n log n) tiền xử lý. Các thuật toán LCA chuyên biệt còn có thể đạt tiền xử lý tuyến tính với truy vấn hằng số, nhưng cần kỹ thuật nâng cao hơn.

### 10.1. Tại sao Euler tour lại tạo ra một RMQ khác?

Ta chuyển LCA thành truy vấn cực tiểu trên **độ sâu** của dãy Euler. Dãy này có độ dài tuyến tính theo số nút và mỗi bước giữa hai lần xuất hiện đầu tiên có tính chất đặc biệt: nút nông nhất trong đoạn chính là tổ tiên chung thấp nhất.

Sparse table giải bài toán cực tiểu một chiều trên dãy độ sâu. Đây là một phép giảm bài toán, không phải giả định rằng mọi truy vấn LCA tự giải quyết được mà không cần cấu trúc phụ.

## 11. So sánh các cách giải RMQ tĩnh

Với mảng tĩnh có n phần tử:

| Cấu trúc | Tiền xử lý | Mỗi truy vấn min | Cập nhật điểm |
| --- | ---: | ---: | ---: |
| Quét trực tiếp | O(1) | O(r-l+1), tối đa O(n) | Không cần xây lại |
| Sparse table | O(n log n) | O(1) | Không phù hợp; thường phải xây lại |
| Cartesian + binary lifting | O(n log n) | O(log n) | Phải xây lại |
| Cartesian + Euler + sparse table | O(n log n) | O(1) | Phải xây lại |
| Segment tree | O(n) | O(log n) | O(log n) |

### 11.1. Khi nào sparse table đơn giản hơn?

Nếu chỉ cần min/max trên mảng tĩnh, sparse table thường là lựa chọn trực tiếp:

- Xây các mức đoạn có độ dài lũy thừa hai.
- Truy vấn đoạn bằng hai khối chồng lấn có độ dài 2^k.
- Với phép min/max có tính idempotent, phần giao bị lấy hai lần không làm đổi kết quả.

Cartesian tree hữu ích khi ta muốn khai thác quan hệ giữa RMQ và LCA, cần một biểu diễn cây của cấu trúc cực trị, hoặc bài toán đã có sẵn cây Cartesian/LCA.

### 11.2. Khi nào segment tree phù hợp hơn?

Nếu mảng có cập nhật điểm xen kẽ truy vấn, segment tree thường phù hợp hơn:

- Xây cây: O(n).
- Cập nhật điểm: O(log n).
- Truy vấn min: O(log n).

Cây Cartesian của toàn mảng có thể thay đổi hình dạng lớn sau một cập nhật giá trị. Không nên giả định có thể sửa một vài metadata để giữ cấu trúc cũ.

## 12. Cây Cartesian cho truy vấn cực đại

Để tìm phần tử lớn nhất trên đoạn, ta xây **max-Cartesian tree**:

- Inorder vẫn là 0,1,...,n-1.
- Giá trị cha không nhỏ hơn giá trị con.

Nếu cần chọn vị trí lớn nhất bên trái khi hòa, dùng priority:

\[
priority_{max}(i)=(-A[i],i)
\]

với giá trị số có thể đổi dấu.

Khi đó LCA(l,r) là vị trí của phần tử lớn nhất bên trái nhất trong đoạn. Nếu giá trị không hỗ trợ đổi dấu, có thể định nghĩa comparator đảo chiều thay vì dùng số âm.

Một cấu trúc có thể lưu cả min-Cartesian và max-Cartesian nếu workload cần cả hai loại truy vấn, nhưng mỗi cây cần O(n) nút và chỉ mục LCA riêng.

## 13. Cây Cartesian và các đoạn cực trị

Cartesian tree thể hiện quan hệ cực trị phân cấp:

- Gốc là phần tử nhỏ nhất toàn mảng.
- Cây con trái biểu diễn đoạn bên trái gốc.
- Cây con phải biểu diễn đoạn bên phải.
- Đệ quy, mỗi cây con có gốc là cực tiểu của đoạn con tương ứng.

Điều này tạo ra một phân rã tự nhiên của mảng theo các vị trí cực tiểu.

### 13.1. Ứng dụng vào Largest Rectangle in Histogram

Cho histogram có chiều cao h[i]. Diện tích hình chữ nhật lớn nhất có thể được tìm qua phân rã theo thanh thấp nhất:

\[
best(l,r)=\max\left(
best(l,k-1),
best(k+1,r),
h[k]\cdot(r-l+1)
\right),
\]

trong đó k là vị trí có chiều cao nhỏ nhất trong đoạn [l,r].

Cây Cartesian theo min cho biết trực tiếp vị trí k ở mỗi đoạn con tự nhiên. Duyệt cây theo hậu tự có thể tính diện tích tốt nhất của từng cây con.

Trong thực tế, bài toán histogram cũng có lời giải O(n) bằng monotonic stack. Cây Cartesian giải thích cấu trúc phân rã và mối liên hệ với RMQ, nhưng không phải lúc nào cũng là implementation ngắn nhất.

### 13.2. Phân rã đệ quy có thể sâu

Nếu mảng đã tăng hoặc giảm đơn điệu, Cartesian tree có thể gần như một danh sách liên kết. Duyệt đệ quy trên cây có thể sâu O(n). Khi n lớn, hãy dùng stack tường minh hoặc thuật toán lặp để tránh tràn call stack.

## 14. Các bất biến cần kiểm tra

Một min-Cartesian tree hợp lệ phải thỏa:

1. Mỗi chỉ số từ 0 tới n-1 xuất hiện đúng một lần.
2. Mỗi nút có tối đa một con trái và một con phải.
3. left[i] có chỉ số nhỏ hơn i.
4. right[i] có chỉ số lớn hơn i.
5. Cha của gốc là -1.
6. Mọi nút không phải gốc có đúng một cha.
7. Priority của cha không lớn hơn priority của con.
8. Inorder của cây bằng dãy chỉ số ban đầu.

Nếu dùng parent, left và right arrays, cần bảo đảm chúng nhất quán. Một lỗi gán right[parent] nhưng quên cập nhật parent[child] có thể khiến LCA trả kết quả sai.

### 14.1. Kiểm tra inorder

Có thể dùng stack để duyệt inorder trong O(n), rồi so sánh kết quả với dãy 0..n-1.

### 14.2. Kiểm tra heap

Với mỗi cạnh cha–con, so sánh priority tuple:

\[
(A[parent],parent)\le(A[child],child).
\]

Kiểm tra cả hai loại bất biến sẽ phát hiện được lỗi mà chỉ kiểm tra gốc có giá trị nhỏ nhất không thể phát hiện.

## 15. Độ phức tạp tổng thể

Gọi n là số phần tử mảng.

### 15.1. Xây cây

Mỗi nút được push một lần và pop tối đa một lần:

\[
T_{build}=O(n),\qquad S_{build}=O(n).
\]

### 15.2. Dùng binary lifting

| Thành phần | Thời gian | Bộ nhớ |
| --- | ---: | ---: |
| Cartesian tree | O(n) | O(n) |
| Depth và parent base | O(n) | O(n) |
| Bảng tổ tiên | O(n log n) | O(n log n) |
| Một truy vấn LCA/RMQ | O(log n) | O(1) phụ |

### 15.3. Dùng Euler tour + sparse table

| Thành phần | Thời gian | Bộ nhớ |
| --- | ---: | ---: |
| Cartesian tree | O(n) | O(n) |
| Euler tour và first occurrence | O(n) | O(n) |
| Sparse table trên depth | O(n log n) | O(n log n) |
| Một truy vấn RMQ | O(1) | O(1) phụ |

Không tính dữ liệu mảng gốc, các cấu trúc trên vẫn cần lưu chỉ số và liên kết cây. Nếu mảng thay đổi, phải xây lại Cartesian tree và cấu trúc LCA tương ứng.

## 16. Lỗi thường gặp

### Lỗi 1 — Chỉ giữ heap property mà quên inorder

Một heap thông thường không giữ thứ tự chỉ số của dãy. RMQ–LCA chỉ đúng khi cả hai bất biến Cartesian đều đúng.

### Lỗi 2 — Nhầm min-heap với max-heap

Min-Cartesian tree đặt phần tử nhỏ nhất ở trên. Muốn truy vấn cực đại, phải đảo quy tắc ưu tiên và comparator.

### Lỗi 3 — Không định nghĩa tie-breaking

Khi giá trị trùng, nhiều cây có thể hợp lệ. Hãy chọn leftmost hoặc rightmost một cách rõ ràng và giữ nhất quán.

### Lỗi 4 — Pop khi priority bằng nhau dù muốn leftmost

Với quy tắc (value,index), phần tử mới có chỉ số lớn hơn. Nó không được pop phần tử cũ có cùng value; nếu pop khi chỉ so sánh value theo điều kiện >=, quy tắc hòa sẽ đổi.

### Lỗi 5 — Nhầm root với phần tử cuối stack

Sau khi xử lý toàn bộ mảng, đáy stack là gốc của cây Cartesian. Đỉnh stack là nút ngoài cùng bên phải của đường biên phải.

### Lỗi 6 — Cho rằng vòng while lồng nhau làm thuật toán O(n²)

Mỗi nút chỉ push một lần và pop tối đa một lần. Tổng số thao tác stack là O(n).

### Lỗi 7 — Dùng LCA trên chỉ số không phải nút

Trong Cartesian tree, nút đại diện cho chỉ số mảng. Phải xây ánh xạ đúng chỉ số sang node ID nếu implementation dùng ID riêng.

### Lỗi 8 — Dùng cấu trúc tĩnh cho dữ liệu động

Cartesian tree và LCA tiền xử lý mô tả mảng tại thời điểm xây. Cập nhật giá trị có thể làm thay đổi cây; dùng segment tree hoặc cấu trúc động phù hợp nếu cần cập nhật thường xuyên.

### Lỗi 9 — Quên kiểm tra đoạn rỗng hoặc ngoài miền

RMQ đóng yêu cầu 0 <= l <= r < n. API có thể tự đổi chỗ hai đầu mút, nhưng phải công bố rõ; code trong bài đổi chỗ nếu l > r và từ chối chỉ số ngoài miền.

### Lỗi 10 — Đệ quy trên cây lệch

Mảng đơn điệu có thể tạo cây sâu O(n). Duyệt lặp với stack tường minh an toàn hơn cho dữ liệu lớn.

## 17. Bài tập tự kiểm tra

**Bài 1 — Hai bất biến.** Phát biểu hai bất biến mà một min-Cartesian tree phải giữ.

**Bài 2 — Gốc.** Với mảng có các giá trị khác nhau, gốc của min-Cartesian tree đại diện cho phần tử nào?

**Bài 3 — Thứ tự inorder.** Vì sao thứ tự inorder phải là 0,1,...,n-1?

**Bài 4 — Tie-breaking.** Với priority (A[i],i), khi hai giá trị bằng nhau thì vị trí nào được chọn làm cực tiểu?

**Bài 5 — RMQ và LCA.** RMQ trên đoạn [l,r] tương ứng với cặp nút nào trong Cartesian tree?

**Bài 6 — Monotonic stack.** Vì sao tổng số lần push/pop khi xây cây là O(n)?

**Bài 7 — Độ sâu.** Mảng tăng dần có thể tạo hình dạng Cartesian tree như thế nào với min-heap?

**Bài 8 — Binary lifting.** Bảng up[k][v] lưu thông tin gì?

**Bài 9 — Cập nhật.** Vì sao cập nhật một giá trị trong mảng không được xem là thao tác O(log n) đơn giản trên Cartesian tree tĩnh?

**Bài 10 — Max query.** Cần đổi bất biến heap ra sao để dùng cây Cartesian cho truy vấn cực đại?

**Bài 11 — Lựa chọn cấu trúc.** Mảng tĩnh có nhiều truy vấn min nên dùng sparse table hay segment tree? Mảng có cập nhật điểm thường xuyên nên cân nhắc cấu trúc nào?

**Bài 12 — Histogram.** Cartesian tree giúp nhìn ra phép phân rã nào trong bài toán hình chữ nhật lớn nhất trong histogram?

### Gợi ý đáp án chọn lọc

- **Bài 1:** Inorder giữ thứ tự chỉ số; min-heap giữ priority của cha không lớn hơn con.
- **Bài 2:** Chỉ số có giá trị nhỏ nhất toàn mảng; nếu có hòa thì theo tie-breaking đã chọn.
- **Bài 3:** Vì cây phải biểu diễn lại đúng thứ tự phần tử trong dãy ban đầu.
- **Bài 4:** Vị trí bên trái nhất, vì chỉ số nhỏ hơn làm tuple priority nhỏ hơn.
- **Bài 5:** Hai nút có ID là l và r; LCA của chúng là chỉ số cực tiểu.
- **Bài 6:** Mỗi nút được push đúng một lần và pop tối đa một lần.
- **Bài 7:** Với mảng tăng dần, cây là một nhánh phải bắt đầu ở chỉ số 0; với mảng giảm dần, mỗi nút mới trở thành cha của cây trước đó, tạo một nhánh trái. Cả hai có thể sâu O(n).
- **Bài 8:** Tổ tiên cách v đúng 2^k cạnh.
- **Bài 9:** Một cập nhật có thể thay đổi thứ tự priority và làm nhiều liên kết cây thay đổi; cấu trúc tĩnh cần xây lại hoặc dùng thiết kế động khác.
- **Bài 10:** Dùng max-heap property: giá trị cha không nhỏ hơn giá trị con.
- **Bài 11:** Mảng tĩnh nhiều truy vấn min: sparse table thường đơn giản; có cập nhật điểm: segment tree.
- **Bài 12:** Chọn vị trí thanh thấp nhất làm gốc, rồi chia bài toán thành phần bên trái, bên phải và hình chữ nhật trải qua thanh thấp nhất.

## 18. Ghi nhớ

Cây Cartesian biểu diễn một dãy bằng hai bất biến: inorder giữ nguyên thứ tự chỉ số, còn heap đặt phần tử cực trị lên cao. Min-Cartesian tree có thể được xây trong O(n) bằng monotonic stack vì mỗi nút chỉ push một lần và pop tối đa một lần. Với quy tắc phá hòa xác định, LCA của hai nút l và r chính là vị trí phần tử nhỏ nhất trong đoạn [l,r]; do đó RMQ được chuyển thành LCA. Binary lifting cho truy vấn O(log n), còn Euler tour kết hợp sparse table có thể cho O(1) sau O(n log n) tiền xử lý. Max-Cartesian tree xử lý truy vấn cực đại bằng cách đảo bất biến heap. Cấu trúc phù hợp với mảng tĩnh và làm rõ quan hệ RMQ–LCA; nếu cần cập nhật điểm thường xuyên, segment tree thường là lựa chọn thực tế hơn.
