# Trie bit cho khóa số nguyên và truy vấn theo bit

Trie thường được giới thiệu như cây lưu từ và tiền tố ký tự. Nhưng nếu thay bảng chữ cái bằng hai bit `0` và `1`, ta có **binary trie (bitwise trie)**: mỗi mức của cây biểu diễn một vị trí bit trong khóa số nguyên. Cấu trúc này cho phép đi theo biểu diễn nhị phân của một số, đếm khóa có chung tiền tố bit, và đặc biệt trả lời các truy vấn như tìm khóa tạo ra **XOR lớn nhất hoặc nhỏ nhất** với một giá trị cho trước.

Ví dụ, với khóa 4 bit, số `10` có biểu diễn `1010`. Khi truy vấn XOR với `0101`, ta muốn chọn một khóa sao cho kết quả XOR có giá trị lớn nhất. Vì bit cao có trọng số lớn hơn mọi tổ hợp bit thấp hơn, có thể tham lam chọn bit đối nghịch ở mỗi mức nếu nhánh đó tồn tại. Đây là điểm làm bitwise trie hữu ích trong các bài toán về XOR.

Bài thuộc chương **Trie và chỉ mục chuỗi** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Học phần xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; đồng thời học bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để lựa chọn cấu trúc phù hợp. Bài này tập trung vào **Trie bit cho khóa số nguyên và truy vấn theo bit**, với độ rộng khóa cố định, quản lý số lần xuất hiện và các truy vấn XOR.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích binary trie biểu diễn một khóa số nguyên bằng đường đi gồm các bit `0` và `1`.
2. Giải thích vì sao cần chọn độ rộng bit `W` cố định và duyệt từ bit cao xuống bit thấp.
3. Phân biệt một đường bit tồn tại với một khóa hoàn chỉnh đã được thêm.
4. Thiết kế node có `count` để hỗ trợ khóa trùng, xóa và đếm số khóa trong một nhánh.
5. Cài đặt `insert`, `contains`, `count`, `delete` và truy vấn tiền tố bit.
6. Tìm khóa tạo XOR lớn nhất hoặc nhỏ nhất với một số truy vấn trong `O(W)`.
7. Đếm số khóa thỏa `(x XOR y) < K` và tìm phần tử XOR nhỏ thứ `k`.
8. Phân tích độ phức tạp thời gian `O(W)` và bộ nhớ `O(WN)` trong trường hợp xấu.
9. Xử lý số nguyên âm, biểu diễn bù hai và quy tắc chuẩn hóa khóa nhất quán.
10. Nhận diện ứng dụng trong maximum XOR pair, maximum subarray XOR và các truy vấn trên tập số.

## 2. Binary trie là gì?

Binary trie là một cây có hai nhánh có thể có ở mỗi node:

- Nhánh `0`: bit tại vị trí đang xét bằng `0`.
- Nhánh `1`: bit tại vị trí đang xét bằng `1`.

Với khóa `W` bit, mỗi khóa đi qua đúng `W` mức nếu ta luôn giữ cả các bit `0` ở đầu. Root đại diện cho tiền tố rỗng; mỗi node ở độ sâu `d` đại diện cho `d` bit cao đã đọc.

Ví dụ dùng độ rộng `W=4` và lưu các số `3`, `6`, `9`:

| Số thập phân | Biểu diễn 4 bit |
|---:|---|
| 3 | `0011` |
| 6 | `0110` |
| 9 | `1001` |

Trie:

```text
                         root
                       /      \
                      0        1
                    /   \       \
                   0     1       0
                    \     \       \
                     1     1       0
                      \     \       \
                       1     0       1
                      [3]   [6]     [9]

Các đường đi:
3 = 0 → 0 → 1 → 1
6 = 0 → 1 → 1 → 0
9 = 1 → 0 → 0 → 1
```

Sơ đồ chỉ minh họa đường đi của từng khóa; các node có chung tiền tố được dùng chung trong một trie thực tế. Mỗi khóa được xác định bởi toàn bộ `W` bit, không phải chỉ bởi một node trung gian.

## 3. Vì sao phải chọn độ rộng bit cố định?

Binary trie thường dùng độ rộng `W` cố định cho toàn bộ khóa trong một cấu trúc. Ví dụ:

- `W=8`: biểu diễn số nguyên không dấu từ `0` đến `255`.
- `W=16`: biểu diễn từ `0` đến `65.535`.
- `W=32`: biểu diễn từ `0` đến `2^32−1`.
- `W=64`: biểu diễn từ `0` đến `2^64−1`.

Nếu một số được viết `11` và số khác `0011`, chúng có cùng giá trị nhưng độ dài chuỗi bit khác nhau. Với khóa có độ rộng cố định, cả hai luôn được biểu diễn `0011` khi `W=4`.

Lợi ích:

1. Mọi khóa có đúng `W` mức.
2. Vị trí bit có ý nghĩa thống nhất.
3. So sánh và truy vấn XOR có thể xử lý từ bit `W−1` tới bit `0`.
4. Chi phí mỗi truy vấn có cận `O(W)`.

Nếu đổi `W` sau khi đã insert khóa, cấu trúc hiện tại không còn dùng chung một quy ước. Vì vậy cần chọn `W` theo miền dữ liệu trước khi xây trie; nếu muốn tăng độ rộng, phải chuyển đổi hoặc xây lại toàn bộ khóa.

## 4. Duyệt bit từ cao xuống thấp

Với số không dấu `x`, bit tại vị trí `i` là:

\[
\operatorname{bit}(x,i)=\left\lfloor\frac{x}{2^i}\right\rfloor\bmod 2.
\]

Với `W` bit, ta xét:

\[
W-1,\ W-2,\ \ldots,\ 1,\ 0.
\]

Bit cao có trọng số lớn hơn. Ví dụ trong số 4 bit:

```text
1000₂ = 8
0111₂ = 7
```

Chỉ riêng bit cao nhất đã có trọng số `8`, lớn hơn tổng trọng số của ba bit thấp `1+2+4=7`. Tổng quát:

\[
2^i > 2^i-1=\sum_{j=0}^{i-1}2^j.
\]

Vì thế, khi tối ưu giá trị XOR, quyết định ở bit cao quan trọng hơn mọi quyết định ở các bit thấp còn lại. Đây là cơ sở cho chiến lược tham lam trong truy vấn max-XOR/min-XOR.

## 5. Cấu trúc node và các bất biến

Một node có thể lưu:

```text
BitTrieNode:
    child[0]       // nhánh có bit 0
    child[1]       // nhánh có bit 1
    count          // số khóa đi qua node, tính cả bản sao
    terminal_count // số lần khóa hoàn chỉnh kết thúc tại node
```

Với độ rộng cố định `W`, mọi khóa kết thúc ở độ sâu `W`. `terminal_count` cho biết số lần khóa đó đã được insert. Có thể dùng `terminal` dạng boolean nếu không cho phép khóa trùng, nhưng `terminal_count` tổng quát hơn.

Các bất biến:

1. Mỗi đường root tới độ sâu `W` biểu diễn đúng một giá trị `W` bit.
2. `count(node)` bằng tổng số lần xuất hiện của mọi khóa nằm trong cây con node.
3. `count(node) = count(child[0]) + count(child[1])` ở các mức chưa phải lá, nếu node chỉ chứa các khóa có đúng `W` bit.
4. Ở độ sâu `W`, `count(node) = terminal_count(node)`.
5. Node có `count=0` có thể được prune nếu không còn khóa nào dùng tới nó.
6. Một node trung gian tồn tại không có nghĩa khóa tương ứng đã được insert hoàn chỉnh.

`count` đặc biệt hữu ích cho khóa trùng: nếu số `5` được insert ba lần, truy vấn đếm phải trả `3`, và ba bản sao đó chiếm ba vị trí trong thứ tự thống kê XOR.

## 6. Insert một khóa W-bit

Để insert `x`:

1. Kiểm tra `x` là số nguyên không dấu trong miền `[0, 2^W)`.
2. Tăng `root.count`.
3. Với mỗi bit từ cao xuống thấp, đi vào nhánh `0` hoặc `1`; nếu node con chưa tồn tại thì tạo mới.
4. Tăng `count` ở từng node đi qua.
5. Tăng `terminal_count` ở node độ sâu `W`.

Mã giả:

```text
INSERT(x):
    node = root
    node.count += 1

    for bit from W-1 down to 0:
        b = (x >> bit) & 1
        if node.child[b] does not exist:
            node.child[b] = new node
        node = node.child[b]
        node.count += 1

    node.terminal_count += 1
```

Mỗi khóa đi qua đúng `W` mức, nên:

\[
T_{\mathrm{insert}}=O(W).
\]

Nếu insert một khóa đã có, trie tăng count thay vì tạo một đường mới. Bộ nhớ không tăng thêm node cho bản sao đó.

## 7. Tìm khóa chính xác và đếm số lần xuất hiện

Để kiểm tra `x` có trong trie:

1. Đi theo từng bit từ `W−1` xuống `0`.
2. Nếu thiếu nhánh ở bất kỳ mức nào, khóa không tồn tại.
3. Sau `W` mức, kiểm tra `terminal_count > 0`.

Không được trả `true` chỉ vì đường đi tồn tại; node ở độ sâu nhỏ hơn `W` mới chỉ đại diện cho một tiền tố bit.

Mã giả:

```text
COUNT-EXACT(x):
    node = follow all W bits of x
    if node does not exist:
        return 0
    return node.terminal_count

CONTAINS(x):
    return COUNT-EXACT(x) > 0
```

Độ phức tạp `O(W)`. Truy vấn này phân biệt rõ:

- `prefix exists`: có ít nhất một khóa bắt đầu bằng các bit đó.
- `key exists`: toàn bộ `W` bit đã được insert và terminal count dương.

## 8. Đếm khóa theo tiền tố bit

Một tiền tố bit dài `p` xác định một nhánh con trong trie. Ví dụ với `W=8`, prefix `101` tương ứng với tất cả khóa có ba bit cao là `101`, tức miền:

\[
10100000_2 \ \text{đến}\ 10111111_2.
\]

Sau khi đi theo `p` bit, `node.count` cho biết số khóa (tính cả bản sao) nằm trong nhánh đó.

Mã giả:

```text
COUNT-PREFIX(prefix, p):
    node = root
    for j from 0 to p-1:
        b = bit of prefix at position p-1-j
        node = node.child[b]
        if node does not exist:
            return 0
    return node.count
```

Truy vấn tốn `O(p)`. Cần xác định rõ `prefix` được mã hóa bằng đúng `p` bit; không được đọc nhầm các bit thấp hoặc bỏ mất số 0 ở đầu.

## 9. Xóa một khóa và prune node rỗng

Khi xóa một lần xuất hiện của `x`:

1. Lưu đường đi qua `W` node.
2. Nếu thiếu nhánh hoặc `terminal_count=0`, trả về `false`.
3. Giảm `terminal_count` tại lá.
4. Giảm `count` trên root và mọi node của đường đi.
5. Đi ngược đường đi, xóa node con có `count=0`.

Mã giả:

```text
DELETE(x):
    follow x while recording (parent, bit, child)
    if path is missing or leaf.terminal_count == 0:
        return false

    leaf.terminal_count -= 1
    decrement count on root and every node in path

    for each recorded edge in reverse:
        if child.count == 0:
            remove parent.child[bit]
        else:
            break

    return true
```

Mỗi thao tác chỉ đi qua tối đa `W` mức, nên xóa tốn `O(W)`. Nếu có nhiều bản sao, một lần delete chỉ giảm một bản sao; đường đi chỉ được prune khi count về `0`.

## 10. Truy vấn XOR lớn nhất

Cho một số truy vấn `x`, cần tìm khóa `y` trong trie sao cho:

\[
(x\oplus y)
\]

lớn nhất. Ký hiệu `⊕` là XOR theo từng bit:

| `x_i` | `y_i` | `(x XOR y)_i` |
|---:|---:|---:|
| 0 | 0 | 0 |
| 0 | 1 | 1 |
| 1 | 0 | 1 |
| 1 | 1 | 0 |

Để làm bit XOR hiện tại bằng `1`, bit của `y` phải **đối nghịch** với bit của `x`.

Thuật toán tham lam từ bit cao xuống:

1. Tại bit `i`, đọc `b = bit(x,i)`.
2. Ưu tiên nhánh `1−b`, vì XOR bit sẽ bằng `1`.
3. Chỉ chọn nhánh đó nếu nó tồn tại và có `count > 0`.
4. Nếu không, buộc phải chọn nhánh `b`, làm XOR bit bằng `0`.
5. Tiếp tục tới bit thấp nhất.

### Vì sao tham lam là đúng?

Tại bit `i`, đặt được bit XOR bằng `1` đóng góp `2^i`. Tổng mọi bit thấp hơn chỉ có thể đóng góp tối đa `2^i−1`. Vì vậy không lựa chọn nào ở các bit thấp có thể bù lại việc bỏ lỡ một bit `1` cao hơn. Chọn nhánh đối nghịch nếu có là tối ưu tại từng mức và tối ưu toàn cục.

Ví dụ:

```text
W = 4
Trie chứa: 0011 (3), 0110 (6), 1001 (9)
Query:     0101 (5)

Muốn XOR lớn nhất:
bit 3: x=0, ưu tiên y=1 → chọn 1001
bit 2: x=1, ưu tiên y=0
bit 1: x=0, ưu tiên y=0
bit 0: x=1, ưu tiên y=1

Kết quả: 0101 XOR 1001 = 1100 (12)
```

Trong ví dụ, nếu một nhánh đối nghịch không có khóa thì thuật toán chọn nhánh còn lại. Không được chỉ kiểm tra con trỏ khác `None`; khi hỗ trợ xóa, cần kiểm tra `child.count > 0`.

## 11. Truy vấn XOR nhỏ nhất

Để tối thiểu hóa `x XOR y`, ta muốn bit XOR bằng `0` ở vị trí cao nhất có thể. Do đó:

1. Ưu tiên nhánh có bit giống `x`.
2. Nếu nhánh đó không tồn tại hoặc `count=0`, chọn nhánh đối nghịch.
3. Tiếp tục từ bit cao xuống thấp.

Ví dụ, nếu `x` có bit cao `1`, nhánh `1` tạo XOR bit `0`; chỉ khi không có khóa trong nhánh đó mới phải chọn nhánh `0`.

Độ phức tạp vẫn là `O(W)`. `min_xor` và `max_xor` dùng cùng một trie, chỉ khác nhánh ưu tiên.

## 12. Truy vấn đếm số khóa có XOR nhỏ hơn K

Một truy vấn mạnh hơn là đếm số khóa `y` thỏa:

\[
(x\oplus y)<K.
\]

Ta duyệt các bit từ cao xuống và so sánh bit XOR với bit tương ứng của `K`.

Tại bit `i`:

- Nếu bit `K` bằng `0`, bit XOR bắt buộc phải bằng `0` để tiền tố chưa lớn hơn `K`; chỉ đi theo nhánh có bit `y_i=x_i`.
- Nếu bit `K` bằng `1`, mọi khóa có bit XOR `0` tại đây chắc chắn nhỏ hơn `K`, bất kể các bit sau. Cộng toàn bộ `count` của nhánh `y_i=x_i` vào đáp án; sau đó tiếp tục trên nhánh `y_i≠x_i`, nơi bit XOR bằng `1` và tiền tố vẫn bằng `K`.

Nếu nhánh tiếp tục không tồn tại, dừng và trả số đã cộng.

```text
COUNT-XOR-LESS(x, K):
    if K <= 0: return 0
    if K >= 2^W: return root.count

    node = root
    answer = 0

    for bit from W-1 down to 0:
        xb = bit(x, bit)
        kb = bit(K, bit)

        if kb == 1:
            same = node.child[xb]
            if same exists:
                answer += same.count
            node = node.child[1-xb]
        else:
            node = node.child[xb]

        if node does not exist:
            break

    return answer
```

Độ phức tạp `O(W)`, không phụ thuộc trực tiếp vào số khóa `N` ngoài count đã lưu ở các node.

### Ví dụ

Với `W=4`, `x=0101` và `K=1000₂=8`, ta đếm số khóa có XOR nhỏ hơn `8`. Khi bit cao nhất của `K` là `1`, mọi khóa tạo XOR bit cao `0` được cộng vào ngay; chỉ nhánh tạo XOR bit cao `1` cần xét tiếp các bit thấp.

## 13. Truy vấn XOR nhỏ thứ k

Nếu cần lấy giá trị XOR nhỏ thứ `k` (đánh số từ `0`, có tính cả bản sao), ta có thể dùng `count` để chọn nhánh:

1. Với mỗi bit, nhánh tạo XOR bit `0` luôn đứng trước nhánh tạo XOR bit `1`.
2. Gọi `same_count` là số khóa trong nhánh tạo XOR bit `0`.
3. Nếu `k < same_count`, đi nhánh đó.
4. Nếu không, trừ `same_count` khỏi `k`, đặt bit XOR hiện tại thành `1` và đi nhánh còn lại.

Sau `W` mức, ta có giá trị XOR thứ `k` và khóa `y` tạo ra nó. Nếu có khóa trùng, các bản sao chiếm các vị trí liên tiếp trong thứ tự thống kê.

Độ phức tạp `O(W)`. Cần kiểm tra `0 ≤ k < root.count`; nếu không, truy vấn nằm ngoài phạm vi.

## 14. Cài đặt Python hoàn chỉnh

Đoạn code sau hỗ trợ:

- Khóa không dấu có độ rộng `width` cố định.
- Khóa trùng thông qua `count` và `terminal_count`.
- `insert`, `count_exact`, `contains`, `delete`.
- `count_prefix` theo một chuỗi bit có độ dài đã cho.
- `max_xor`, `min_xor`.
- `count_xor_less_than` và `kth_xor`.

```python
class _BitTrieNode:
    __slots__ = ("child", "count", "terminal_count")

    def __init__(self):
        self.child = [None, None]
        self.count = 0
        self.terminal_count = 0


class BinaryTrie:
    def __init__(self, width):
        if type(width) is not int or width <= 0:
            raise ValueError("width must be a positive integer")
        self.width = width
        self.limit = 1 << width
        self.root = _BitTrieNode()

    def _check_key(self, value):
        if type(value) is not int:
            raise TypeError("key must be an integer")
        if not 0 <= value < self.limit:
            raise ValueError("key does not fit the configured width")

    def __len__(self):
        return self.root.count

    def insert(self, value):
        self._check_key(value)
        node = self.root
        node.count += 1

        for bit in range(self.width - 1, -1, -1):
            b = (value >> bit) & 1
            if node.child[b] is None:
                node.child[b] = _BitTrieNode()
            node = node.child[b]
            node.count += 1

        node.terminal_count += 1

    def count_exact(self, value):
        self._check_key(value)
        node = self.root
        for bit in range(self.width - 1, -1, -1):
            b = (value >> bit) & 1
            node = node.child[b]
            if node is None:
                return 0
        return node.terminal_count

    def contains(self, value):
        return self.count_exact(value) > 0

    def count_prefix(self, prefix_bits):
        if not isinstance(prefix_bits, str):
            raise TypeError("prefix_bits must be a string")
        if len(prefix_bits) > self.width:
            raise ValueError("prefix is longer than the configured width")
        if any(ch not in "01" for ch in prefix_bits):
            raise ValueError("prefix_bits may contain only 0 and 1")

        node = self.root
        for ch in prefix_bits:
            node = node.child[int(ch)]
            if node is None:
                return 0
        return node.count

    def delete(self, value):
        self._check_key(value)
        node = self.root
        path = []

        for bit in range(self.width - 1, -1, -1):
            b = (value >> bit) & 1
            child = node.child[b]
            if child is None:
                return False
            path.append((node, b, child))
            node = child

        if node.terminal_count == 0:
            return False

        node.terminal_count -= 1
        self.root.count -= 1
        for _, _, child in path:
            child.count -= 1

        for parent, b, child in reversed(path):
            if child.count == 0:
                parent.child[b] = None
            else:
                break
        return True

    def _best_xor(self, value, maximize):
        self._check_key(value)
        if self.root.count == 0:
            raise IndexError("BinaryTrie is empty")

        node = self.root
        xor_value = 0
        partner = 0

        for bit in range(self.width - 1, -1, -1):
            xb = (value >> bit) & 1
            preferred = 1 - xb if maximize else xb
            other = 1 - preferred

            if (node.child[preferred] is not None
                    and node.child[preferred].count > 0):
                chosen = preferred
            else:
                chosen = other

            node = node.child[chosen]
            partner |= chosen << bit
            if chosen != xb:
                xor_value |= 1 << bit

        return xor_value, partner

    def max_xor(self, value):
        return self._best_xor(value, maximize=True)

    def min_xor(self, value):
        return self._best_xor(value, maximize=False)

    def count_xor_less_than(self, value, limit):
        self._check_key(value)
        if type(limit) is not int:
            raise TypeError("limit must be an integer")
        if limit <= 0 or self.root.count == 0:
            return 0
        if limit >= self.limit:
            return self.root.count

        node = self.root
        answer = 0
        for bit in range(self.width - 1, -1, -1):
            xb = (value >> bit) & 1
            kb = (limit >> bit) & 1

            if kb == 1:
                same = node.child[xb]
                if same is not None:
                    answer += same.count
                node = node.child[1 - xb]
            else:
                node = node.child[xb]

            if node is None:
                break
        return answer

    def kth_xor(self, value, k):
        self._check_key(value)
        if type(k) is not int:
            raise TypeError("k must be an integer")
        if not 0 <= k < self.root.count:
            raise IndexError("k is outside the stored XOR results")

        node = self.root
        xor_value = 0
        partner = 0

        for bit in range(self.width - 1, -1, -1):
            xb = (value >> bit) & 1
            same = node.child[xb]
            same_count = 0 if same is None else same.count

            if k < same_count:
                chosen = xb
                node = same
            else:
                k -= same_count
                chosen = 1 - xb
                node = node.child[chosen]
                xor_value |= 1 << bit

            partner |= chosen << bit

        return xor_value, partner
```

Các phương thức `max_xor`, `min_xor` và `kth_xor` trả về cặp `(xor_value, partner_key)`. Vì vậy ứng dụng vừa biết kết quả XOR vừa biết khóa trong trie đã tạo ra kết quả đó.

## 15. Ví dụ sử dụng

```python
trie = BinaryTrie(width=4)
for value in [3, 6, 9, 9]:
    trie.insert(value)

print(trie.count_exact(9))       # 2
print(trie.contains(6))          # True
print(trie.count_prefix("00"))   # 1: chỉ có khóa 0011

print(trie.max_xor(5))            # (12, 9), vì 0101 XOR 1001 = 1100
print(trie.min_xor(5))            # (3, 6), vì 0101 XOR 0110 = 0011

print(trie.count_xor_less_than(5, 8))
print(trie.kth_xor(5, 0))         # XOR nhỏ nhất và khóa tạo ra nó

trie.delete(9)                    # Xóa một bản sao của 9
print(trie.count_exact(9))       # 1
```

Kết quả của `count_prefix("00")` là số lần xuất hiện của mọi khóa có hai bit cao `00`, tính cả bản sao. Với tập trên, chỉ khóa `3 = 0011` thuộc prefix đó.

## 16. Truy vấn max-XOR giữa hai phần tử trong một tập

Một bài toán phổ biến: tìm hai phần tử `a`, `b` trong mảng sao cho:

\[
\max_{a\ne b}(a\oplus b).
\]

Ta duyệt mảng:

1. Insert phần tử đầu tiên vào trie.
2. Với mỗi phần tử tiếp theo `x`, truy vấn `max_xor(x)` trên các phần tử đã thấy.
3. Cập nhật đáp án.
4. Insert `x` để các phần tử sau có thể ghép với nó.

Mã giả:

```text
MAX-XOR-PAIR(values, W):
    if length(values) < 2:
        report "no pair"

    trie = empty binary trie of width W
    trie.insert(values[0])
    best = 0

    for x in values[1:]:
        xor_value, partner = trie.max_xor(x)
        best = max(best, xor_value)
        trie.insert(x)

    return best
```

Mỗi phần tử được insert một lần và mỗi phần tử sau phần tử đầu thực hiện một truy vấn `O(W)`, nên:

\[
T=O(NW),\qquad S=O(NW)
\]

trong trường hợp xấu. Nếu cho phép hai vị trí có cùng giá trị, hai bản sao vẫn có thể tạo thành một cặp hợp lệ vì chúng là hai phần tử khác nhau trong mảng.

## 17. Maximum subarray XOR bằng prefix XOR

XOR có tính chất:

\[
a_l\oplus a_{l+1}\oplus\cdots\oplus a_r
=P_r\oplus P_{l-1},
\]

trong đó `P_i` là XOR của các phần tử từ đầu mảng tới vị trí `i`, và `P_{-1}=0`.

Do đó, để tìm subarray XOR lớn nhất:

1. Insert prefix XOR ban đầu `0`.
2. Duyệt từng phần tử và cập nhật prefix XOR hiện tại `p`.
3. Tìm khóa `q` đã xuất hiện sao cho `p XOR q` lớn nhất.
4. Cập nhật đáp án rồi insert `p`.

Mỗi truy vấn và insert tốn `O(W)`, tổng `O(NW)`.

```text
values = [a0, a1, a2, ...]
prefix = 0
trie.insert(0)
best = 0

for value in values:
    prefix = prefix XOR value
    xor_value, partner = trie.max_xor(prefix)
    best = max(best, xor_value)
    trie.insert(prefix)
```

Việc insert `0` trước vòng lặp là cần thiết để xét các subarray bắt đầu tại chỉ số đầu tiên.

## 18. Số nguyên âm và biểu diễn bù hai

Binary trie cơ bản trong bài nhận khóa không dấu `0 ≤ x < 2^W`. Nếu ứng dụng dùng số nguyên có dấu, phải chọn một quy ước biểu diễn.

### Truy vấn theo bit pattern bù hai

Với số nguyên có dấu trong miền:

\[
-2^{W-1}\le x\le 2^{W-1}-1,
\]

có thể lấy biểu diễn `W` bit theo bù hai:

```python
mask = (1 << W) - 1
unsigned_bits = x & mask
```

Ví dụ `W=8`:

| Số có dấu | Bit pattern 8 bit |
|---:|---|
| `5` | `00000101` |
| `-1` | `11111111` |
| `-2` | `11111110` |
| `-128` | `10000000` |

Nếu mục tiêu là XOR trên bit pattern `W` bit, dùng cùng phép mask cho cả khóa lưu và giá trị truy vấn. Kết quả XOR được diễn giải như số không dấu `W` bit.

### Khi cần thứ tự số có dấu

Thứ tự unsigned của bit pattern bù hai không trùng thứ tự số nguyên có dấu: các số âm có bit cao `1` nên đứng sau các số không âm nếu so sánh unsigned.

Nếu cần ánh xạ thứ tự signed tăng dần sang unsigned, lật bit dấu:

\[
u=(x\ \&\ (2^W-1))\oplus 2^{W-1}.
\]

Phải áp dụng cùng phép biến đổi cho mọi khóa và mọi giá trị truy vấn. Vì cùng lật một bit ở cả hai toán hạng:

\[
(x\oplus 2^{W-1})\oplus(y\oplus 2^{W-1})=x\oplus y,
\]

nên giá trị XOR giữa hai toán hạng được bảo toàn. Tuy nhiên, hãy ghi rõ trie đang lưu raw bit pattern hay signed-order transform; không trộn hai quy ước trong một cấu trúc.

## 19. Độ phức tạp thời gian và bộ nhớ

Đặt:

- `W`: số bit cố định của mỗi khóa.
- `N`: tổng số lần insert hiện có, tính cả bản sao.
- `U`: số khóa phân biệt đang được lưu.
- `V`: số node thực tế trong trie.

Mỗi thao tác theo đường đi tối đa `W` bit:

| Thao tác | Độ phức tạp |
|---|---:|
| Insert | `O(W)` |
| Contains / count exact | `O(W)` |
| Delete | `O(W)` |
| Count prefix dài `p` | `O(p)` |
| Max-XOR / min-XOR | `O(W)` |
| Count XOR nhỏ hơn K | `O(W)` |
| K-th XOR | `O(W)` |

Mỗi khóa phân biệt tạo tối đa `W` node mới:

\[
V\le 1+UW\le 1+NW.
\]

Do đó:

\[
\boxed{S=O(UW)\subseteq O(NW).}
\]

Khóa trùng chỉ tăng `count` và `terminal_count`, không cần tạo thêm nhánh. Trong thực tế, số node có thể nhỏ hơn nhiều nhờ các tiền tố chung.

Với `W=32` hoặc `W=64` cố định, mỗi truy vấn có thể xem là `O(1)` theo `N`, nhưng vẫn nên giữ ký hiệu `O(W)` để thể hiện số bước phụ thuộc độ rộng khóa.

## 20. So sánh với hash table và sort

| Cấu trúc | Exact lookup | Max-XOR với một query | Prefix bit count | Bộ nhớ |
|---|---:|---:|---:|---:|
| Hash table | Trung bình `O(1)` | Không có cách tổng quát `O(1)`; có thể cần duyệt `O(N)` | Không tự nhiên | `O(U)` |
| Mảng đã sort | `O(log U)` | Có thể cần cấu trúc/truy vấn bổ sung | Binary search theo khoảng | `O(U)` |
| Binary trie | `O(W)` | `O(W)` | `O(p)` | `O(UW)` worst-case |
| Patricia/binary radix trie | Theo số bit/nút nén được duyệt | Theo số bit và nhãn cạnh | Theo prefix | Thường ít node hơn trie đầy đủ |

Hash table rất tốt cho kiểm tra thành viên, nhưng không lưu cấu trúc tiền tố bit nên không trực tiếp hỗ trợ truy vấn max-XOR theo chiến lược tham lam. Binary trie dùng thêm bộ nhớ để có thể đưa ra quyết định theo từng bit.

## 21. Nén trie: Patricia trie và binary radix tree

Binary trie cơ bản có thể tạo nhiều node một con liên tiếp. Nếu tập khóa thưa hoặc các khóa chỉ phân biệt ở vài vị trí bit, nhiều node trung gian không mang thông tin phân nhánh mới.

**Patricia trie** (một dạng compressed binary trie) nén các đường đi chỉ có một nhánh thành cạnh có thông tin về vị trí bit phân biệt hoặc đoạn bit cần so sánh.

Lợi ích:

- Giảm số node và pointer.
- Có thể tiết kiệm bộ nhớ đáng kể khi dữ liệu thưa.
- Giữ được khả năng tìm kiếm theo bit.

Đổi lại:

- Mỗi cạnh cần lưu vị trí bit hoặc nhãn bit.
- Truy vấn phải xử lý các đoạn bit bị nén.
- Insert/delete phức tạp hơn vì có thể phải tách hoặc gộp cạnh.
- Phân tích `O(W)` cần tính số bit/nhãn thực sự được kiểm tra.

Nếu `W` nhỏ và cố định, binary trie thường dễ triển khai và kiểm thử hơn. Nếu bộ nhớ là nút thắt, radix/Patricia trie đáng cân nhắc.

## 22. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách tránh |
|---|---|---|
| Không cố định `W` | Các khóa có độ dài khác nhau, vị trí bit lệch | Chọn width trước khi insert |
| Bỏ các bit `0` ở đầu | Không còn đường đi cùng độ sâu | Luôn duyệt đủ `W` bit |
| Duyệt từ bit thấp lên cao khi tìm max-XOR | Quyết định bit thấp trước có thể làm mất tối ưu ở bit cao | Duyệt MSB tới LSB |
| Chọn nhánh đối nghịch mà không kiểm tra count | Đi vào nhánh đã bị xóa hết khóa | Kiểm tra `child.count > 0` |
| Nhầm node tồn tại với khóa tồn tại | Prefix bị trả như một khóa hoàn chỉnh | Kiểm tra terminal count ở độ sâu `W` |
| Không lưu count | Không xử lý đúng khóa trùng và truy vấn thống kê | Lưu count trên mỗi node |
| Xóa một bản sao nhưng xóa cả đường | Mất các bản sao còn lại | Giảm count một đơn vị và chỉ prune khi bằng 0 |
| Không cập nhật count ancestor khi delete | Max-XOR/k-th có thể chọn nhánh rỗng | Giảm count trên toàn đường đi |
| Dùng XOR signed không rõ quy ước | Kết quả có thể khác do sign extension/width | Mask về `W` bit và ghi rõ cách diễn giải |
| Dùng signed transform cho khóa nhưng không transform query | Truy vấn đi sai nhánh | Áp dụng cùng phép biến đổi cho cả hai |
| Nghĩ max-XOR là tìm số lớn nhất | Chọn khóa sai vì mục tiêu là XOR, không phải giá trị khóa | Tham lam theo bit XOR |
| Đếm `x XOR y < K` bằng cách duyệt tất cả khóa | Tốn `O(NW)` | Dùng count ở nhánh để cộng cả subtree |
| Bỏ qua multiplicity trong k-th XOR | Sai thứ hạng khi có khóa trùng | Dùng `count` làm số phần tử mỗi nhánh |
| Đánh giá bộ nhớ chỉ theo số khóa | Bỏ qua node trung gian và pointer | Dùng cận `O(UW)` |

## 23. Bài tập vận dụng

**Bài 1 — Biểu diễn.** Với `W=5`, số `13` đi theo đường bit nào?

**Gợi ý:** `13 = 01101₂`, nên đường đi là `0 → 1 → 1 → 0 → 1`.

**Bài 2 — Prefix.** Với trie `W=8`, prefix bit `101` mô tả khoảng số nào?

**Gợi ý:** Từ `10100000₂` tới `10111111₂`, tức `160..191`.

**Bài 3 — Terminal.** Nếu đường đi 4 bit của `0011` tồn tại và `terminal_count=0`, `contains(3)` trả gì?

**Gợi ý:** `false`; chỉ có đường đi chưa đủ để kết luận khóa đã được insert.

**Bài 4 — Khóa trùng.** Insert `7` ba lần rồi delete `7` một lần. `count_exact(7)` còn bao nhiêu?

**Gợi ý:** Hai bản sao.

**Bài 5 — Max-XOR.** Trie chứa `0011`, `0110`, `1001`; query `0101`. Khóa nào tạo XOR lớn nhất?

**Gợi ý:** `1001`, vì `0101 XOR 1001 = 1100₂ = 12`.

**Bài 6 — Min-XOR.** Cùng tập trên và query `0101`, khóa nào tạo XOR nhỏ nhất?

**Gợi ý:** `0110`, vì XOR bằng `0011₂ = 3`.

**Bài 7 — Greedy proof.** Vì sao không thể chọn XOR bit thấp trước rồi sửa lại sau?

**Gợi ý:** Một bit cao `i` có trọng số `2^i`, lớn hơn tổng mọi bit thấp `2^i−1`; quyết định bit cao chi phối tối ưu.

**Bài 8 — Count XOR.** Khi bit `K` tại vị trí hiện tại bằng `1`, vì sao có thể cộng toàn bộ nhánh tạo XOR bit `0`?

**Gợi ý:** Tiền tố XOR đã nhỏ hơn tiền tố K tại bit cao nhất khác nhau; mọi hậu tố thấp hơn đều giữ kết quả nhỏ hơn K.

**Bài 9 — K-th XOR.** Vì sao khi chọn thứ tự XOR tăng dần, phải xét nhánh tạo XOR bit `0` trước?

**Gợi ý:** Với cùng tiền tố cao, bit hiện tại bằng 0 tạo giá trị nhỏ hơn bit 1.

**Bài 10 — Signed.** Trong biểu diễn bù hai 8 bit, `-1` có bit pattern nào?

**Gợi ý:** `11111111`.

**Bài 11 — Độ phức tạp.** Có `U` khóa phân biệt, mỗi khóa rộng `W` bit. Cận bộ nhớ xấu nhất là gì?

**Gợi ý:** `O(UW)` node, cộng một root.

**Bài 12 — Maximum subarray XOR.** Vì sao phải insert prefix XOR `0` trước khi duyệt mảng?

**Gợi ý:** Để truy vấn được các subarray bắt đầu tại phần tử đầu tiên, vì `P_r XOR 0 = P_r`.

## 24. Checklist khi thiết kế bitwise trie

Trước khi triển khai, hãy xác định:

1. **Width:** khóa rộng bao nhiêu bit và miền giá trị hợp lệ?
2. **Bit order:** có duyệt từ MSB tới LSB không?
3. **Leading zeros:** mọi khóa có cùng độ dài biểu diễn?
4. **Signedness:** lưu unsigned, raw two's complement hay sign-bit transform?
5. **Duplicates:** có cho phép bản sao và có lưu count?
6. **Terminal:** node độ sâu `W` có phân biệt khóa đã insert?
7. **Delete:** count trên toàn đường đi có giảm đúng và prune đúng lúc?
8. **XOR objective:** max-XOR hay min-XOR; nhánh ưu tiên có đúng?
9. **Empty trie:** truy vấn cực trị trả lỗi hay kết quả tùy chọn?
10. **Statistical query:** count XOR nhỏ hơn K và k-th có tính multiplicity?
11. **Memory:** `O(UW)` có phù hợp; có cần Patricia/radix compression?
12. **Normalization:** mọi khóa và query có cùng phép mask/transform?
13. **Complexity:** `O(W)` có được tách khỏi `O(NW)` tổng xây dựng?
14. **Applications:** có thể dùng prefix XOR cho maximum subarray XOR không?

## 25. Tổng kết

**Binary trie lưu khóa số nguyên bằng đường đi gồm `W` bit, từ bit cao xuống bit thấp.** Mỗi node có hai nhánh `0/1`; trường `count` cho biết số khóa đi qua node, còn `terminal_count` phân biệt khóa hoàn chỉnh và hỗ trợ bản sao. Với độ rộng cố định, insert, tìm, xóa và truy vấn theo bit đều đi qua tối đa `W` mức.

Trong truy vấn max-XOR, tại mỗi bit ta ưu tiên nhánh đối nghịch với bit của query nếu nhánh đó có khóa. Với min-XOR, ưu tiên nhánh cùng bit. Tính chất bit cao có trọng số lớn hơn tổng các bit thấp chứng minh chiến lược tham lam này. Lưu count còn cho phép đếm khóa có XOR nhỏ hơn `K` hoặc tìm XOR nhỏ thứ `k` trong `O(W)`.

Bộ nhớ xấu nhất là `O(UW)` với `U` khóa phân biệt; khóa trùng chỉ tăng count. Với số nguyên có dấu, phải cố định độ rộng và thống nhất cách diễn giải bù hai hoặc phép lật sign bit. **Chọn đúng width, bit order, duplicate semantics và signedness** là điều kiện để các truy vấn bit cho kết quả chính xác.
