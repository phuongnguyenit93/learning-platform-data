# Trie nhị phân và đường đi theo các bit của khóa

Khi khóa là số nguyên, ta có thể khai thác trực tiếp biểu diễn nhị phân thay vì so sánh toàn bộ khóa như trong cây tìm kiếm nhị phân. **Trie nhị phân (binary trie)** lưu mỗi bit của khóa trên một nhánh: bit 0 đi sang con trái, bit 1 đi sang con phải. Một khóa có độ rộng cố định W bit tương ứng với một đường đi dài W cạnh từ gốc tới lá.

Ví dụ, với khóa 8 bit là 10110010, đường đi lần lượt chọn nhánh 1, 0, 1, 1, 0, 0, 1, 0. Các khóa có chung tiền tố bit sẽ dùng chung phần đường đi đó. Cách tổ chức này hỗ trợ tìm kiếm, chèn và xóa trong O(W), độc lập với số khóa đang lưu; đồng thời tạo nền tảng cho truy vấn tiền tố và bài toán tìm khóa có XOR lớn nhất.

Bài thuộc chương **Khóa số nguyên** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Học phần xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; đồng thời học bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để lựa chọn cấu trúc phù hợp. Bài này tập trung vào **trie nhị phân và đường đi theo các bit của khóa**, gồm cách biểu diễn khóa độ rộng cố định, bất biến cây, thao tác cơ bản, xử lý số nguyên có dấu và phân tích chi phí.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích cách trie nhị phân biểu diễn một khóa số nguyên bằng đường đi các bit.
2. Phân biệt trie nhị phân với BST và hash table.
3. Xác định vai trò của độ rộng W và thứ tự duyệt bit.
4. Mô tả bất biến của node, lá và bộ đếm số khóa trong subtree.
5. Thực hiện tìm kiếm, chèn, xóa và thu gọn các nhánh không còn khóa.
6. Truy vấn số khóa có chung một tiền tố bit.
7. Tìm khóa nhỏ nhất, lớn nhất hoặc khóa làm XOR với query đạt giá trị lớn nhất.
8. Chuyển đổi số nguyên có dấu thành thứ tự bit phù hợp để so sánh.
9. Phân tích thời gian O(W) và bộ nhớ O(UW), với U là số khóa phân biệt.
10. Nhận diện khi nào nên dùng Patricia trie hoặc cấu trúc khác.

## 2. Từ số nguyên đến chuỗi bit

Một số nguyên không âm có thể được biểu diễn bằng nhị phân. Ví dụ:

| Số thập phân | Nhị phân 8 bit |
|---:|---|
| 3 | 00000011 |
| 16 | 00010000 |
| 42 | 00101010 |
| 178 | 10110010 |

Với độ rộng cố định W, miền khóa không dấu là:

\[
0\le x<2^W.
\]

Mọi khóa đều được viết bằng đúng W bit, kể cả khi cần thêm các bit 0 ở đầu. Vì vậy, khóa 3 trong miền 8 bit là 00000011, không phải một chuỗi có độ dài 2 bit.

Độ rộng cố định rất quan trọng. Nếu bỏ qua các bit 0 đầu, biểu diễn 0011 và 11 trở thành cùng chuỗi, dù một hệ thống có thể muốn phân biệt độ rộng hoặc định dạng của khóa.

## 3. Trie nhị phân lưu khóa như thế nào?

Mỗi node có tối đa hai con:

- Nhánh 0 đại diện cho bit hiện tại bằng 0.
- Nhánh 1 đại diện cho bit hiện tại bằng 1.

Ta đọc bit từ quan trọng nhất (MSB) đến ít quan trọng nhất (LSB). Với W=4 và các khóa 0010, 0011, 1010, trie có cấu trúc khái niệm:

```text
                         root
                        /    \
                       0      1
                      /        \
                     0          0
                    / \          \
                   1   1          1
                  /     \          \
                 0       1          0
               [0010]  [0011]     [1010]
```

Sơ đồ rút gọn các node không có nhánh rẽ để dễ nhìn. Trong trie đầy đủ, mỗi mức tương ứng với một vị trí bit; các node trung gian có thể chỉ có một con.

Các khóa 0010 và 0011 dùng chung ba bit đầu 001. Khóa 1010 tách khỏi hai khóa kia ngay tại bit đầu tiên.

## 4. Đường đi có thứ tự bit cố định

Với khóa x và độ rộng W, bit ở vị trí i (đánh số từ 0 ở LSB) được lấy bằng:

\[
bit_i(x)=(x\gg i)\mathbin{\&}1.
\]

Nếu duyệt từ MSB tới LSB, thứ tự bit là:

\[
bit_{W-1}(x),bit_{W-2}(x),\ldots,bit_0(x).
\]

Ví dụ với W=8 và x=178:

```text
x = 10110010
    ||||||||
    76543210  (chỉ số bit)

Đường đi:
root -> 1 -> 0 -> 1 -> 1 -> 0 -> 0 -> 1 -> 0
```

Thứ tự MSB-first làm cho thứ tự từ điển của các đường đi lá tương ứng với thứ tự số nguyên không dấu. Nếu duyệt nhánh 0 trước nhánh 1, các khóa được liệt kê theo thứ tự tăng dần.

## 5. Bất biến của trie nhị phân

Một trie nhị phân độ rộng cố định duy trì các điều kiện:

1. Mỗi cạnh mang nhãn 0 hoặc 1.
2. Mỗi mức sâu tương ứng với đúng một vị trí bit, bắt đầu từ MSB.
3. Một khóa chỉ được đánh dấu kết thúc tại độ sâu W.
4. Đường đi từ root tới node kết thúc phải ghép thành đúng biểu diễn W bit của khóa.
5. Node không có khóa kết thúc và không có con là node rỗng, có thể loại bỏ.
6. Nếu lưu subtree_keys, giá trị này bằng số khóa phân biệt kết thúc trong subtree, kể cả khóa kết thúc ngay tại node.

Với fixed-width trie, mọi khóa có cùng độ sâu W. Cờ terminal vẫn hữu ích để xác định khóa tồn tại và hỗ trợ biến thể có tiền tố kết thúc sớm hoặc khóa độ dài thay đổi.

## 6. Trie khác BST và hash table ở điểm nào?

| Cấu trúc | Cách định vị khóa | Tìm kiếm điển hình | Điểm mạnh |
|---|---|---:|---|
| BST cân bằng | So sánh toàn bộ khóa tại mỗi node | O(log U) | Hỗ trợ thứ tự, predecessor và successor |
| Hash table | Hash toàn bộ khóa vào bucket | O(1) kỳ vọng | Membership và tra cứu chính xác nhanh |
| Binary trie | Đi theo từng bit của khóa | O(W) | Chi phí phụ thuộc độ rộng khóa; hỗ trợ tiền tố bit và XOR |
| Patricia trie | Trie nén các đường một nhánh | O(W) theo số bit kiểm tra | Giảm node và con trỏ trên đường dài |

U là số khóa phân biệt. O(W) không nhất thiết nhanh hơn O(log U): với khóa 64 bit và tập dữ liệu nhỏ, BST cân bằng có thể cần ít bước hơn. Binary trie đặc biệt hữu ích khi W cố định, cần thao tác theo bit, hoặc cần truy vấn XOR.

## 7. Chọn độ rộng W

Độ rộng W xác định miền khóa và chiều sâu tối đa:

\[
0\le x\le 2^W-1.
\]

Ví dụ:

| W | Miền số nguyên không dấu |
|---:|---|
| 8 | 0 đến 255 |
| 16 | 0 đến 65,535 |
| 32 | 0 đến 4,294,967,295 |
| 64 | 0 đến 18,446,744,073,709,551,615 |

Nếu W quá nhỏ, một số khóa không thể biểu diễn. Nếu W lớn hơn nhiều so với miền dữ liệu, đường đi có thêm nhiều mức nhưng những bit đầu thường giống nhau, tạo nhiều node một con.

Trong hệ thống thực tế, W thường đến từ kiểu dữ liệu hoặc giao thức: uint32, uint64, địa chỉ IP, ID đã mã hóa. Không nên tự thay đổi W theo từng khóa mà không xây lại trie hoặc có quy tắc mã hóa thống nhất.

## 8. Tìm kiếm một khóa

Để kiểm tra khóa x:

1. Bắt đầu ở root.
2. Đọc bit từ MSB tới LSB.
3. Ở mỗi mức, đi theo con 0 hoặc con 1 tương ứng.
4. Nếu con cần đi không tồn tại, khóa chắc chắn không có.
5. Sau W bước, trả về trạng thái terminal của node.

Mã giả:

```text
CONTAINS(x):
    node = root
    for bit_index from W-1 down to 0:
        bit = (x >> bit_index) & 1
        node = node.child[bit]
        if node is NIL:
            return false
    return node.terminal
```

Tìm kiếm tốn O(W) thời gian và O(1) bộ nhớ phụ nếu chỉ giữ node hiện tại.

## 9. Chèn một khóa

Để chèn x:

1. Xác thực x nằm trong miền W bit.
2. Bắt đầu từ root.
3. Với từng bit từ MSB tới LSB, tạo node con nếu chưa có.
4. Đi theo nhánh tương ứng.
5. Tại độ sâu W, đánh dấu terminal.
6. Nếu khóa mới, tăng subtree_keys trên toàn bộ đường đi.

Nếu trie biểu diễn một tập hợp, chèn lại khóa đã tồn tại không làm tăng số khóa phân biệt. Nếu ứng dụng cần multiset, phải lưu multiplicity riêng thay vì chỉ dùng cờ terminal.

Mã giả:

```text
INSERT(x):
    validate x
    node = root
    path = [root]

    for bit_index from W-1 down to 0:
        bit = (x >> bit_index) & 1
        if node.child[bit] is NIL:
            node.child[bit] = new Node()
        node = node.child[bit]
        append node to path

    if node.terminal:
        return ALREADY_PRESENT

    node.terminal = true
    for each item in path:
        item.subtree_keys += 1
    return INSERTED
```

Chèn tốn O(W) thời gian. Trong trường hợp xấu nhất, một khóa mới có thể tạo W node.

## 10. Xóa một khóa và thu gọn nhánh

Xóa cần bảo toàn các nhánh còn được khóa khác sử dụng:

1. Đi theo đường bit của khóa và lưu đường đi.
2. Nếu gặp nhánh không tồn tại hoặc node cuối không terminal, trả về không tìm thấy.
3. Bỏ cờ terminal tại node cuối.
4. Giảm subtree_keys trên đường đi một đơn vị.
5. Đi ngược từ lá lên root; xóa node con khi subtree_keys bằng 0.
6. Dừng khi gặp node còn chứa khóa hoặc còn subtree khác.

Ví dụ, hai khóa 1010 và 1011 chia sẻ ba bit đầu. Xóa 1010 chỉ xóa lá tương ứng; các node chung vẫn phải giữ vì 1011 còn cần chúng.

Mã giả:

```text
DELETE(x):
    tìm node cuối và lưu path + các cạnh đã đi
    nếu không tồn tại hoặc node cuối không terminal:
        return NOT_FOUND

    node cuối.terminal = false
    giảm subtree_keys trên mọi node trong path

    duyệt các cạnh từ cuối về đầu:
        nếu node con có subtree_keys = 0:
            bỏ liên kết từ cha tới node con
        ngược lại:
            dừng
    return DELETED
```

Xóa tốn O(W) thời gian và O(W) bộ nhớ phụ để lưu đường đi. Nếu không lưu subtree_keys, vẫn có thể đếm node terminal trong subtree nhưng việc xác định nhánh rỗng sẽ tốn thêm thời gian.

## 11. Truy vấn tiền tố bit

Một tiền tố bit mô tả một vùng khóa có chung một số bit đầu. Ví dụ tiền tố 101 với độ dài 3 đại diện cho mọi khóa 8 bit có dạng:

```text
101xxxxx
```

Trong đó mỗi x có thể là 0 hoặc 1.

Để đếm số khóa có tiền tố:

1. Đi từ root theo các bit của tiền tố.
2. Nếu nhánh không tồn tại, kết quả bằng 0.
3. Nếu tới node tiền tố, subtree_keys của node là số khóa có tiền tố đó.

Nếu tiền tố dài L bit, truy vấn tốn O(L). Khi L=0, node root đại diện cho toàn bộ tập khóa.

Tiền tố bit không đồng nghĩa với tiền tố chuỗi thập phân. Ví dụ các số 12 và 13 cùng tiền tố nhị phân 0000110 ở một số độ rộng, nhưng quy tắc tiền tố phụ thuộc W và vị trí bit, không phụ thuộc cách viết số thập phân.

## 12. Tìm khóa nhỏ nhất và lớn nhất

Với trie MSB-first, thứ tự nhánh quyết định thứ tự số nguyên không dấu:

- Muốn tìm khóa nhỏ nhất, ưu tiên nhánh 0 ở mỗi mức nếu nhánh đó chứa khóa.
- Nếu nhánh 0 không có khóa, đi nhánh 1.
- Muốn tìm khóa lớn nhất, làm ngược lại: ưu tiên nhánh 1.

Nếu node lưu subtree_keys, kiểm tra nhánh có khóa trong O(1). Sau W mức, ta có khóa nhỏ nhất hoặc lớn nhất.

Mỗi truy vấn tốn O(W). Nếu trie rỗng, trả về không có kết quả.

## 13. Tìm khóa có XOR lớn nhất

Một ứng dụng đặc trưng của binary trie là tìm khóa y trong tập sao cho:

\[
y\oplus x
\]

lớn nhất, với x là khóa truy vấn và XOR được áp dụng theo W bit.

Ở mỗi vị trí bit, ta muốn bit của kết quả XOR bằng 1. Vì vậy:

- Nếu bit hiện tại của x là 0, ưu tiên nhánh 1.
- Nếu bit hiện tại của x là 1, ưu tiên nhánh 0.
- Nếu nhánh đối lập không chứa khóa, buộc phải đi nhánh cùng bit.

Ta đi tham lam từ MSB xuống LSB. Quyết định tại bit quan trọng hơn không thể bị các bit thấp hơn đảo ngược, vì giá trị của bit cao hơn lớn hơn tổng mọi bit thấp hơn.

Mã giả:

```text
MAX_XOR(x):
    node = root
    chosen_key = 0

    for bit_index from W-1 down to 0:
        query_bit = (x >> bit_index) & 1
        preferred = 1 - query_bit

        if node.child[preferred] contains a key:
            chosen_bit = preferred
        else:
            chosen_bit = query_bit

        chosen_key = (chosen_key << 1) | chosen_bit
        node = node.child[chosen_bit]

    return chosen_key, chosen_key XOR x
```

Truy vấn tốn O(W). Nếu tập rỗng, không có khóa phù hợp.

## 14. Vì sao greedy XOR là đúng?

Xét hai kết quả XOR có bit đầu tiên khác nhau tại vị trí j tính từ MSB. Kết quả có bit 1 tại j lớn hơn kết quả có bit 0 tại j, bất kể các bit phía sau là gì, vì:

\[
2^j>\sum_{i=0}^{j-1}2^i=2^j-1.
\]

Do đó, ở mỗi mức, chọn nhánh tạo bit XOR bằng 1 nếu nhánh đó có ít nhất một khóa hợp lệ là lựa chọn tối ưu. Sau khi cố định bit này, ta tiếp tục tối ưu phần hậu tố. Lặp lại từ MSB đến LSB tạo ra kết quả XOR lớn nhất.

## 15. Số nguyên có dấu và thứ tự bit

Trie cơ bản trong bài dùng khóa không dấu. Nếu đưa trực tiếp biểu diễn bù hai của số âm vào trie, thứ tự từ điển bit không tương ứng thứ tự số nguyên có dấu:

```text
8-bit two's complement:
-128 = 10000000
  -1 = 11111111
   0 = 00000000
 127 = 01111111
```

Theo thứ tự bit không dấu, các số âm sẽ nằm sau các số không âm. Nếu cần thứ tự tăng dần theo giá trị signed, ta có thể biến đổi khóa bằng cách đảo bit dấu (XOR với sign bit):

\[
encoded=(raw\_bits)\oplus 2^{W-1}.
\]

Tương đương với miền signed W bit:

\[
encoded=x+2^{W-1}.
\]

Ánh xạ này đưa miền:

\[
[-2^{W-1},2^{W-1}-1]
\]

thành miền không dấu:

\[
[0,2^W-1]
\]

và bảo toàn thứ tự tăng dần. Ví dụ W=8: -128 thành 00000000, -1 thành 01111111, 0 thành 10000000, 127 thành 11111111.

Nếu chỉ cần tìm XOR trên bit pattern bù hai, không nhất thiết phải đảo bit dấu; hãy xác định rõ ứng dụng muốn so sánh giá trị signed hay muốn tối đa XOR theo biểu diễn bit.

## 16. Cài đặt Python: node và trie cố định độ rộng

Ví dụ dưới đây biểu diễn một tập hợp khóa không dấu. Mỗi node lưu hai con, cờ terminal và số khóa phân biệt trong subtree. Cài đặt hỗ trợ:

- insert và contains.
- delete có thu gọn nhánh rỗng.
- count_prefix theo tiền tố MSB.
- min_key và max_key.
- max_xor trả về cả khóa tìm được lẫn giá trị XOR.
- iter_keys duyệt khóa theo thứ tự tăng dần.

```python
class _TrieNode:
    __slots__ = ("child", "terminal", "subtree_keys")

    def __init__(self):
        self.child = [None, None]
        self.terminal = False
        self.subtree_keys = 0


class BinaryTrie:
    def __init__(self, width):
        if (not isinstance(width, int)
                or isinstance(width, bool)
                or width <= 0):
            raise ValueError("width must be a positive integer")
        self.width = width
        self.root = _TrieNode()

    def __len__(self):
        return self.root.subtree_keys

    def _validate_key(self, key):
        if not isinstance(key, int) or isinstance(key, bool):
            raise TypeError("key must be an integer")
        if not 0 <= key < (1 << self.width):
            raise ValueError("key does not fit the configured width")

    def contains(self, key):
        self._validate_key(key)
        node = self.root

        for bit_index in range(self.width - 1, -1, -1):
            bit = (key >> bit_index) & 1
            node = node.child[bit]
            if node is None:
                return False

        return node.terminal

    def insert(self, key):
        self._validate_key(key)
        node = self.root
        path = [node]

        for bit_index in range(self.width - 1, -1, -1):
            bit = (key >> bit_index) & 1
            if node.child[bit] is None:
                node.child[bit] = _TrieNode()
            node = node.child[bit]
            path.append(node)

        if node.terminal:
            return False

        node.terminal = True
        for item in path:
            item.subtree_keys += 1
        return True

    def delete(self, key):
        self._validate_key(key)
        node = self.root
        path = [node]
        edges = []

        for bit_index in range(self.width - 1, -1, -1):
            bit = (key >> bit_index) & 1
            child = node.child[bit]
            if child is None:
                return False
            edges.append((node, bit, child))
            node = child
            path.append(node)

        if not node.terminal:
            return False

        node.terminal = False
        for item in path:
            item.subtree_keys -= 1

        for parent, bit, child in reversed(edges):
            if child.subtree_keys == 0:
                parent.child[bit] = None
            else:
                break
        return True

    def count_prefix(self, prefix, prefix_length):
        if (not isinstance(prefix_length, int)
                or isinstance(prefix_length, bool)
                or not 0 <= prefix_length <= self.width):
            raise ValueError("invalid prefix length")
        if (not isinstance(prefix, int) or isinstance(prefix, bool)):
            raise TypeError("prefix must be an integer")
        if not 0 <= prefix < (1 << prefix_length):
            raise ValueError("prefix does not fit prefix_length")

        node = self.root
        for bit_index in range(prefix_length - 1, -1, -1):
            bit = (prefix >> bit_index) & 1
            node = node.child[bit]
            if node is None:
                return 0
        return node.subtree_keys

    def _extreme_key(self, prefer_bit):
        if len(self) == 0:
            return None

        node = self.root
        result = 0
        for _ in range(self.width):
            bit = prefer_bit
            if (node.child[bit] is None
                    or node.child[bit].subtree_keys == 0):
                bit = 1 - prefer_bit
            result = (result << 1) | bit
            node = node.child[bit]
        return result

    def min_key(self):
        return self._extreme_key(0)

    def max_key(self):
        return self._extreme_key(1)

    def max_xor(self, query):
        self._validate_key(query)
        if len(self) == 0:
            return None

        node = self.root
        chosen_key = 0
        for bit_index in range(self.width - 1, -1, -1):
            query_bit = (query >> bit_index) & 1
            preferred = 1 - query_bit
            child = node.child[preferred]

            if child is not None and child.subtree_keys > 0:
                chosen_bit = preferred
            else:
                chosen_bit = query_bit

            chosen_key = (chosen_key << 1) | chosen_bit
            node = node.child[chosen_bit]

        return chosen_key, chosen_key ^ query

    def iter_keys(self):
        stack = [(self.root, 0, 0)]
        while stack:
            node, depth, prefix = stack.pop()
            if depth == self.width:
                if node.terminal:
                    yield prefix
                continue

            one = node.child[1]
            zero = node.child[0]
            if one is not None:
                stack.append((one, depth + 1, (prefix << 1) | 1))
            if zero is not None:
                stack.append((zero, depth + 1, prefix << 1))
```

## 17. Ví dụ sử dụng

```python
trie = BinaryTrie(width=8)

trie.insert(0b10110000)
trie.insert(0b10110101)
trie.insert(0b00110000)
trie.insert(0b10110000)  # khóa trùng, không tăng số lượng

print(len(trie))
# 3

print(trie.contains(0b10110000))
# True
print(trie.contains(0b10110001))
# False

print(trie.count_prefix(0b101, 3))
# 2

print(trie.min_key(), trie.max_key())
# 48 181

print(trie.max_xor(0b10110010))
# (48, 130)

print(list(trie.iter_keys()))
# [48, 176, 181]

trie.delete(0b10110000)
print(trie.contains(0b10110000))
# False
print(trie.count_prefix(0b101, 3))
# 1
```

Trong ví dụ, các khóa có tiền tố 101 là 176 và 181. Truy vấn XOR với 178 chọn khóa 48 vì 48 XOR 178 bằng 130, lớn hơn XOR với hai khóa còn lại.

## 18. Chuyển đổi số nguyên có dấu

Nếu ứng dụng lưu số nguyên signed W bit nhưng cần trie có thứ tự tăng dần theo giá trị, hãy chuyển đổi trước khi insert và đảo ngược sau khi truy vấn:

```python
def encode_signed(value, width):
    if (not isinstance(width, int) or isinstance(width, bool)
            or width <= 0):
        raise ValueError("width must be a positive integer")
    if not isinstance(value, int) or isinstance(value, bool):
        raise TypeError("value must be an integer")
    minimum = -(1 << (width - 1))
    maximum = (1 << (width - 1)) - 1
    if not minimum <= value <= maximum:
        raise ValueError("signed value does not fit width")
    return value + (1 << (width - 1))


def decode_signed(encoded, width):
    if (not isinstance(width, int) or isinstance(width, bool)
            or width <= 0):
        raise ValueError("width must be a positive integer")
    if not isinstance(encoded, int) or isinstance(encoded, bool):
        raise TypeError("encoded value must be an integer")
    if not 0 <= encoded < (1 << width):
        raise ValueError("encoded value does not fit width")
    return encoded - (1 << (width - 1))


signed_values = [-128, -1, 0, 42, 127]
encoded_values = [encode_signed(x, 8) for x in signed_values]

signed_trie = BinaryTrie(width=8)
for encoded in encoded_values:
    signed_trie.insert(encoded)

ordered_signed = [
    decode_signed(value, 8)
    for value in signed_trie.iter_keys()
]
print(ordered_signed)
# [-128, -1, 0, 42, 127]
```

Phép biến đổi này chỉ dùng cho miền signed cố định W bit. Với số nguyên độ dài tùy ý, cần chọn miền và quy tắc mã hóa rõ ràng trước khi xây trie.

## 19. Độ phức tạp thời gian

Đặt:

- W: số bit cố định của mỗi khóa.
- U: số khóa phân biệt đang lưu.
- L: độ dài tiền tố cần truy vấn.

| Thao tác | Thời gian |
|---|---:|
| contains | O(W) |
| insert | O(W) |
| delete và prune | O(W) |
| count_prefix | O(L) |
| min_key / max_key | O(W) |
| max_xor | O(W) |
| Duyệt toàn bộ khóa | O(S), với S là số node được duyệt |

Mỗi thao tác đường đi kiểm tra tối đa W bit. Vì vậy, độ phức tạp không phụ thuộc trực tiếp U khi W cố định. Tuy nhiên, W có thể là 32, 64 hoặc lớn hơn; đây vẫn là chi phí phải tính khi so sánh với hash table hoặc BST.

## 20. Độ phức tạp bộ nhớ

Mỗi node có tối đa hai tham chiếu con, một cờ terminal và metadata tùy chọn. Trong trường hợp xấu nhất, mỗi khóa mới có thể tạo W node:

\[
S=O(UW).
\]

S cũng bị chặn bởi số node của cây nhị phân đầy đủ độ sâu W:

\[
S\le 2^{W+1}-1.
\]

Trong thực tế, các khóa chia sẻ tiền tố sẽ chia sẻ node, nhưng những tập khóa phân tán đều trên miền bit có thể tạo nhiều nhánh và node một con. Metadata subtree_keys giúp truy vấn nhanh hơn nhưng chiếm thêm bộ nhớ mỗi node.

Trie nhị phân thường tốn bộ nhớ nhiều hơn hash table lưu khóa trong bucket hoặc mảng compact. Nó đổi bộ nhớ lấy đường đi theo bit có độ dài cố định và các truy vấn chuyên biệt.

## 21. Nén đường đi: Patricia trie

Nếu nhiều node chỉ có một con, có thể nén các đoạn đường đi không có nhánh rẽ. **Patricia trie** (radix trie nén) lưu vị trí bit phân nhánh thay vì tạo một node cho từng bit.

Ví dụ:

```text
Binary trie:
root -> 1 -> 0 -> 1 -> 1 -> 0 -> 0 -> ...

Compressed trie:
root -- kiểm tra bit 7, bit 4, bit 1 --> leaf
```

Patricia trie giảm đáng kể số node trong dữ liệu thưa hoặc các khóa có tiền tố dài giống nhau. Đổi lại, node cần lưu chỉ số bit cần kiểm tra và thao tác phải xác minh các bit bỏ qua để tránh nhận nhầm khóa.

Trie đầy đủ đơn giản hơn để học và cài đặt; Patricia trie thường đáng cân nhắc khi overhead con trỏ chiếm nhiều bộ nhớ.

## 22. Ứng dụng thực tế

**Tìm tiền tố địa chỉ mạng:** địa chỉ IPv4 là khóa 32 bit, IPv6 là 128 bit. Trie theo bit có thể biểu diễn prefix và hỗ trợ longest-prefix match. Bài toán routing thường cần tìm tiền tố dài nhất khớp địa chỉ đích, có thể đánh dấu route ở node kết thúc tiền tố thay vì chỉ ở độ sâu W.

**Tìm cặp có XOR lớn:** trong bài toán số nguyên, trie cho phép tìm khóa tạo XOR lớn nhất với query trong O(W), hữu ích cho các bài toán tối ưu XOR trên tập.

**Lưu ID nhị phân:** các ID có độ rộng cố định có thể chia sẻ tiền tố và hỗ trợ truy vấn theo prefix.

**Tách không gian khóa:** các nhánh đầu tiên phân hoạch miền số thành các khoảng nhị phân, hữu ích khi xử lý theo shard hoặc vùng.

## 23. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách đúng |
|---|---|---|
| Không cố định W | Cùng số có biểu diễn bit khác độ dài | Chọn width theo kiểu khóa hoặc giao thức |
| Duyệt LSB-first nhưng diễn giải như MSB-first | Thứ tự số và prefix bị đảo | Ghi rõ thứ tự bit và dùng nhất quán |
| Quên kiểm tra miền khóa | Bit vượt width hoặc key âm đi vào trie | Validate trước mọi thao tác |
| Dùng bool như integer | True/False bị nhận thành 1/0 ngoài ý muốn | Từ chối bool nếu API chỉ nhận số nguyên |
| Chèn khóa trùng rồi tăng count | Đếm số lần insert thay vì số khóa phân biệt | Chỉ tăng subtree count khi terminal chuyển false sang true |
| Xóa node chung của nhiều khóa | Các khóa còn lại mất đường đi | Chỉ prune subtree có count bằng 0 |
| Không giảm subtree_keys khi xóa | Prefix count và nhánh hợp lệ sai | Cập nhật toàn bộ đường đi |
| Dùng prefix thập phân thay prefix bit | Truy vấn sai miền khóa | Định nghĩa prefix theo bit và W |
| Dùng thứ tự unsigned cho khóa signed | Số âm nằm sau số không âm | Đảo sign bit hoặc cộng bias |
| Nhầm XOR lớn nhất với số lớn nhất | Chọn sai nhánh | Ưu tiên bit XOR bằng 1 từ MSB |
| Cho rằng O(W) luôn nhanh hơn O(log U) | Chọn cấu trúc không phù hợp | So sánh W thực tế, U và workload |
| Bỏ qua overhead node | Bộ nhớ tăng mạnh | Cân nhắc Patricia trie hoặc layout compact |

## 24. Bài tập vận dụng

**Bài 1 — Đường đi.** Với W=8 và khóa 10100110, hãy ghi thứ tự nhánh từ root tới lá.

**Gợi ý:** Đi theo các bit từ trái sang phải, tức MSB tới LSB.

**Bài 2 — Miền khóa.** Trie có W=12 lưu được các khóa không dấu trong khoảng nào?

**Gợi ý:** Từ 0 đến 2^12-1.

**Bài 3 — Prefix.** Tiền tố 101 với độ dài 3 đại diện cho bao nhiêu hậu tố bit trong trie W=8?

**Gợi ý:** Có 5 bit tự do, tức 2^5 mẫu bit.

**Bài 4 — Bất biến.** Vì sao một khóa fixed-width chỉ kết thúc ở độ sâu W?

**Gợi ý:** Mỗi mức tiêu thụ đúng một bit và mọi khóa có cùng độ rộng.

**Bài 5 — Duplicate.** Điều gì xảy ra khi insert cùng một khóa hai lần trong set trie?

**Gợi ý:** Lần hai không tạo khóa mới và không tăng subtree_keys.

**Bài 6 — Delete.** Khi xóa một khóa, khi nào một node trên đường đi có thể được prune?

**Gợi ý:** Khi subtree_keys của node bằng 0.

**Bài 7 — Prefix count.** Vì sao subtree_keys tại node tiền tố cho biết số khóa khớp tiền tố?

**Gợi ý:** Mọi khóa trong subtree đều có chung các bit trên đường đi tới node đó.

**Bài 8 — XOR.** Nếu query bit hiện tại là 0, nhánh nào được ưu tiên để tối đa XOR?

**Gợi ý:** Nhánh 1, nếu nhánh đó có khóa.

**Bài 9 — Greedy.** Vì sao không thể để bit thấp hơn bù lại một bit XOR cao hơn bị mất?

**Gợi ý:** Giá trị của bit j lớn hơn tổng tất cả bit thấp hơn.

**Bài 10 — Signed.** Với W=8, phép đổi signed sang unsigned đưa -1 thành giá trị nào?

**Gợi ý:** -1 + 128 = 127.

**Bài 11 — Complexity.** Trie 64 bit tìm kiếm một khóa trong bao nhiêu bước tối đa?

**Gợi ý:** 64 bước theo bit, tức O(W).

**Bài 12 — Compression.** Patricia trie giảm loại overhead nào của binary trie đầy đủ?

**Gợi ý:** Các node một con trên đoạn không có điểm phân nhánh.

## 25. Checklist thiết kế binary trie

Trước khi triển khai, hãy xác định:

1. **Key domain:** khóa không dấu hay signed?
2. **Width:** số bit W có cố định không?
3. **Bit order:** đi từ MSB hay LSB?
4. **Encoding:** số âm có cần đảo sign bit để giữ thứ tự không?
5. **Terminal:** node nào đánh dấu khóa tồn tại?
6. **Duplicates:** cấu trúc biểu diễn set hay multiset?
7. **Metadata:** có cần subtree_keys cho prefix count/pruning?
8. **Insert:** khóa trùng có làm count tăng không?
9. **Delete:** nhánh rỗng được prune đúng cách?
10. **Prefix:** prefix_length và quy tắc căn bit đã rõ?
11. **XOR:** greedy có ưu tiên nhánh đối lập từ MSB?
12. **Bounds:** mọi thao tác có validate miền khóa?
13. **Complexity:** W có đủ nhỏ để O(W) phù hợp?
14. **Memory:** số node và overhead con trỏ có chấp nhận được?
15. **Compression:** có nên dùng Patricia trie?
16. **Alternatives:** hash table, BST cân bằng hoặc mảng có phù hợp hơn?

## 26. Tổng kết

**Trie nhị phân biểu diễn mỗi khóa số nguyên bằng một đường đi qua W nhánh bit.** Các khóa có chung tiền tố chia sẻ node; tìm kiếm, chèn và xóa đều đi tối đa W mức. Với MSB-first, duyệt nhánh 0 trước nhánh 1 tạo thứ tự tăng dần cho khóa không dấu. Metadata subtree_keys hỗ trợ đếm khóa theo tiền tố và xác định nhánh còn dữ liệu khi xóa.

Trie còn hỗ trợ truy vấn chuyên biệt như tìm khóa nhỏ nhất, lớn nhất và khóa tạo XOR lớn nhất với query. Để giữ thứ tự số nguyên có dấu, có thể đảo sign bit hoặc cộng bias trước khi lưu. Chi phí thời gian là O(W), còn bộ nhớ xấu nhất O(UW); Patricia trie có thể nén các đường một nhánh để giảm số node.

Khi thiết kế, hãy xác định miền khóa, độ rộng, thứ tự bit và semantics duplicate ngay từ đầu. **Đường đi bit chỉ có ý nghĩa khi mọi worker và mọi thao tác dùng cùng một quy ước biểu diễn khóa.**
