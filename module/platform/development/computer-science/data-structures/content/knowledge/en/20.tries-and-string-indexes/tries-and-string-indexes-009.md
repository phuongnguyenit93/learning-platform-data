# Cây tìm kiếm ba nhánh cho ký tự

## 1. Tìm kiếm chuỗi mà không phải lưu một mảng con trỏ rất rộng

Một trie thông thường biểu diễn chuỗi theo từng ký tự. Mỗi nút có thể có một nhánh cho mỗi ký tự tiếp theo trong bảng chữ cái. Cách này hỗ trợ tìm kiếm tiền tố rất tự nhiên, nhưng nếu bảng chữ cái lớn và mỗi nút chỉ có vài nhánh thực sự được dùng, một mảng con trỏ cố định cho mọi ký tự có thể lãng phí bộ nhớ.

**Cây tìm kiếm ba nhánh** (*Ternary Search Trie*, viết tắt **TST**) là một cách biểu diễn khác. Mỗi nút lưu một ký tự và có đúng ba liên kết có ý nghĩa:

- **left:** đi tới các ký tự nhỏ hơn ký tự tại nút, ở cùng vị trí trong chuỗi.
- **mid:** ký tự hiện tại đã khớp; đi tiếp tới ký tự kế tiếp trong chuỗi.
- **right:** đi tới các ký tự lớn hơn ký tự tại nút, ở cùng vị trí trong chuỗi.

Như vậy, TST kết hợp ý tưởng của trie và cây tìm kiếm nhị phân: left/right chọn ký tự thay thế tại cùng độ sâu, còn mid biểu diễn tiến sâu hơn theo chuỗi.

Một nút có thể đánh dấu rằng chuỗi kết thúc tại đó. Dấu kết thúc rất quan trọng vì một chuỗi có thể đồng thời là tiền tố của chuỗi dài hơn, chẳng hạn car và cart.

Trong chương **Trie và chỉ mục chuỗi** của module **COMPUTER_SCIENCE_DATA_STRUCTURES**, bài này giải thích cấu trúc ba nhánh, bất biến thứ tự ký tự, cách tìm kiếm/chèn/xóa và truy vấn tiền tố. Ta cũng xem xét cách TST tiết kiệm con trỏ so với trie có mảng nhánh rộng, các giới hạn về cân bằng và chi phí so sánh.

**Sau bài học, bạn có thể:**

1. Phân biệt vai trò của ba liên kết left, mid và right.
2. Mô tả một chuỗi được biểu diễn qua đường đi trong TST.
3. Phát biểu bất biến thứ tự tại cùng một vị trí ký tự và ý nghĩa của dấu kết thúc từ.
4. Thực hiện tìm kiếm, chèn, kiểm tra tiền tố, liệt kê từ theo tiền tố và xóa.
5. Phân tích ảnh hưởng của cây con trái/phải mất cân bằng tới thời gian tìm kiếm.
6. Chọn giữa TST, trie nhiều nhánh, BST lưu toàn bộ chuỗi và bảng băm theo kiểu truy vấn.

## 2. Ba nhánh có ba ý nghĩa khác nhau

Mỗi nút TST chứa một ký tự c. Ba liên kết của nút không phải ba ký tự kế tiếp tùy ý:

| Liên kết | Điều kiện | Ý nghĩa |
| --- | --- | --- |
| left | Ký tự cần xét nhỏ hơn c | Thử một ký tự khác tại cùng vị trí của chuỗi |
| mid | Ký tự cần xét bằng c | Ký tự đã khớp; chuyển sang vị trí kế tiếp |
| right | Ký tự cần xét lớn hơn c | Thử một ký tự khác tại cùng vị trí của chuỗi |

Ví dụ tại vị trí ký tự thứ nhất, nút lưu m:

```text
                    [m]
                  /  |  \
                 /   |   \
             < 'm'   =    > 'm'
              left  mid   right

left/right: vẫn xét ký tự ở vị trí hiện tại
mid:        xét ký tự tiếp theo sau khi đã khớp 'm'
```

Nếu đang tìm chuỗi map:

- Nếu ký tự cần xét là a, so sánh với m và đi left.
- Nếu ký tự cần xét là m, ký tự đã khớp; đi mid để xét a.
- Nếu ký tự cần xét là z, đi right để thử một ký tự lớn hơn m ở cùng vị trí.

Điểm cần nhớ: **chỉ nhánh mid làm tăng vị trí đang xét trong chuỗi**. Đi left hoặc right không tiêu thụ ký tự truy vấn.

## 3. Cấu trúc của một nút TST

Một nút cơ bản có thể lưu:

- char: ký tự được nút đại diện.
- left: gốc cây con chứa ký tự nhỏ hơn tại cùng vị trí.
- mid: gốc cây con của phần tiếp theo khi ký tự hiện tại khớp.
- right: gốc cây con chứa ký tự lớn hơn tại cùng vị trí.
- is_end: cho biết một từ hoàn chỉnh kết thúc tại nút này.

Sơ đồ lớp:

```text
TSTNode
  char
  is_end
  left ───► TSTNode
  mid  ───► TSTNode
  right───► TSTNode
```

TST không bắt buộc phải lưu cả chuỗi ở mọi nút. Mỗi nút chỉ giữ một ký tự; đường đi qua các nút mid ghép lại thành chuỗi.

### 3.1. Dấu kết thúc từ

Xét hai chuỗi car và cart. Sau khi khớp c, a, r, nút r phải đánh dấu is_end = True để ghi nhận car là một từ. Đồng thời nút r vẫn có thể có mid trỏ tới t, tạo thành cart.

Nếu chỉ xem một nút lá là kết thúc từ, ta sẽ không biểu diễn đúng trường hợp một từ là tiền tố của từ khác. Dấu kết thúc phải độc lập với việc nút có con hay không.

### 3.2. Xử lý chuỗi rỗng

Một nút ký tự không thể đại diện cho chuỗi rỗng vì chuỗi rỗng không có ký tự đầu tiên. Có nhiều quy ước:

- Không cho phép chèn chuỗi rỗng.
- Lưu một cờ riêng ở đối tượng TST để biểu diễn chuỗi rỗng.
- Dùng một sentinel riêng nếu kiểu dữ liệu và quy tắc so sánh cho phép.

Phần cài đặt trong bài chọn cách lưu cờ empty_is_word riêng. Cách này tránh phải giả vờ rằng có một ký tự thật đại diện cho chuỗi rỗng.

## 4. Bất biến thứ tự của TST

TST duy trì quan hệ thứ tự kiểu BST giữa các ký tự được xét tại cùng một vị trí.

Giả sử nút hiện tại chứa ký tự c, đang xét vị trí i trong chuỗi:

- Mọi ký tự tại vị trí i được biểu diễn trong cây con left đều nhỏ hơn c.
- Mọi ký tự tại vị trí i được biểu diễn trong cây con right đều lớn hơn c.
- Cây con mid biểu diễn phần tiếp theo của các chuỗi đã khớp c tại vị trí i.

Có thể hình dung:

```text
                 ký tự tại vị trí i
                         c
                       / | \
          ký tự < c    /  |  \   ký tự > c
                     left mid right
                           |
                    ký tự tại vị trí i+1
```

Hai nhánh left và right là hai phía của phép so sánh ký tự. Nhánh mid tương ứng với việc xác nhận ký tự hiện tại và tiến tới ký tự kế tiếp.

### 4.1. Bất biến áp dụng đệ quy

Mỗi cây con left hoặc right cũng có các nhánh left, mid, right riêng và vẫn phải giữ thứ tự tại vị trí ký tự mà nó đại diện. Vì vậy, thứ tự không chỉ được kiểm tra giữa ba nút trực tiếp; mọi nút trong cây con trái phải thuộc vùng ký tự nhỏ hơn, còn mọi nút trong cây con phải thuộc vùng lớn hơn tại cùng vị trí.

Khi đi theo mid, vị trí ký tự tăng lên một. Các so sánh tiếp theo áp dụng cho vị trí mới.

### 4.2. Thứ tự ký tự phải nhất quán

TST cần một phép so sánh ký tự có thứ tự nhất quán. Trong Python, phép so sánh chuỗi một ký tự dùng thứ tự mã Unicode. Ứng dụng có thể cần chuẩn hóa hoặc định nghĩa thứ tự riêng:

- Phân biệt chữ hoa và chữ thường hay không.
- Có chuẩn hóa Unicode NFC/NFKC trước khi chèn và tìm hay không.
- Có loại bỏ dấu hoặc khoảng trắng hay không.
- Một đơn vị ký tự là code point, byte hay grapheme cluster.

Nếu dữ liệu được chèn theo một quy tắc chuẩn hóa nhưng truy vấn dùng quy tắc khác, TST có thể không tìm thấy từ dù người dùng xem chúng là tương đương.

## 5. Một ví dụ TST nhỏ

Ta chèn các từ cat, car và dog. Một hình minh họa có thể là:

```text
                 [c]
                /   \
              ...   [d]
                    |
                   mid
                    |
                   [o]
                    |
                   mid
                    |
                   [g]*

Từ bắt đầu bằng c được biểu diễn qua nhánh mid của c.
Từ dog bắt đầu bằng d ở nhánh right của c.

Một phần cây cho nhóm c:

                 [c]
                  |
                 mid
                  |
                 [a]
                  |
                 mid
                  |
                 [t]*
                  |
                left
                  |
                 [r]*

* là is_end = True
```

Hình trên chỉ minh họa ý nghĩa đường mid và dấu kết thúc; vị trí cụ thể của r so với t phụ thuộc thứ tự ký tự và thứ tự chèn. Với một TST đúng, r và t là hai lựa chọn ký tự ở cùng vị trí thứ ba, nên chúng phải nằm trong quan hệ BST trái/phải, không nối r bằng mid của t.

Một dạng biểu diễn chính xác hơn cho nhóm ca:

```text
                   [t]*
                  /
                [r]*

Tại vị trí thứ ba:
  'r' < 't', vì vậy r nằm trong cây con left của t.

Đường mid trước đó:
  c → a → (cây lựa chọn ký tự thứ ba)
```

## 6. Tìm kiếm một chuỗi

Để tìm từ word, bắt đầu ở gốc với chỉ số ký tự i = 0:

1. So sánh word[i] với ký tự tại nút.
2. Nếu nhỏ hơn, đi left, giữ nguyên i.
3. Nếu lớn hơn, đi right, giữ nguyên i.
4. Nếu bằng và chưa phải ký tự cuối, đi mid và tăng i.
5. Nếu bằng ký tự cuối, trả về is_end của nút.

Giả mã:

```text
SEARCH(word):
    nếu word rỗng:
        trả trạng thái chuỗi rỗng

    node = root
    i = 0

    trong khi node khác null:
        nếu word[i] < node.char:
            node = node.left
        ngược lại nếu word[i] > node.char:
            node = node.right
        ngược lại nếu i là ký tự cuối:
            trả node.is_end
        ngược lại:
            i = i + 1
            node = node.mid

    trả false
```

Khi tìm thấy nút chứa ký tự cuối, vẫn phải kiểm tra is_end. Việc đường đi tồn tại chỉ chứng minh chuỗi là một tiền tố được biểu diễn, chưa chắc chuỗi đó đã được chèn như một từ hoàn chỉnh.

### 6.1. Phân biệt tìm từ và tìm tiền tố

Với từ car và cart:

- search("car") phải trả về True nếu car đã được chèn, nhờ is_end tại nút r.
- search("ca") có thể trả về False nếu ca chưa được chèn như một từ.
- starts_with("ca") vẫn trả về True vì có đường biểu diễn tiền tố ca.

Hai truy vấn có mục đích khác nhau và cần API riêng.

## 7. Chèn một chuỗi

Chèn chuỗi đi theo cùng quy tắc so sánh như tìm kiếm:

- Nếu ký tự truy vấn nhỏ hơn ký tự nút, chèn vào left.
- Nếu lớn hơn, chèn vào right.
- Nếu bằng và còn ký tự tiếp theo, đi mid.
- Nếu bằng ký tự cuối, đánh dấu is_end = True.

Nếu chưa có nút tại vị trí cần đi, tạo nút mới chứa ký tự đang xét.

### 7.1. Mã giả đệ quy

```text
INSERT(node, word, i):
    nếu node là null:
        node = nút mới chứa word[i]

    nếu word[i] < node.char:
        node.left = INSERT(node.left, word, i)
    ngược lại nếu word[i] > node.char:
        node.right = INSERT(node.right, word, i)
    ngược lại nếu i là ký tự cuối:
        node.is_end = true
    ngược lại:
        node.mid = INSERT(node.mid, word, i+1)

    trả node
```

Lưu ý chỉ tăng i khi đi mid. Nếu tăng chỉ số khi đi left hoặc right, thuật toán sẽ bỏ qua ký tự đang cần so sánh và đặt chuỗi sai vị trí.

### 7.2. Chèn trùng

Nếu một từ đã tồn tại, chèn lại thường không tạo thêm nút và không làm tăng số từ. Nó chỉ giữ is_end = True. Nếu ứng dụng cần đếm tần suất, có thể lưu thêm count hoặc payload tại nút kết thúc.

## 8. Ví dụ chèn và tìm kiếm

Giả sử chèn theo thứ tự car, cap, cat, dog:

1. car tạo đường ký tự c → a → r, đánh dấu r kết thúc từ.
2. cap dùng chung c → a; ký tự thứ ba p nhỏ hơn r nên được đặt ở cây con left của r.
3. cat dùng chung c → a; ký tự thứ ba t lớn hơn r nên được đặt ở cây con right của r.
4. dog bắt đầu bằng d, được so sánh với c tại cùng vị trí và đi sang nhánh right.

Vì p < r < t, các ký tự p, r, t ở vị trí thứ ba phải được sắp theo bất biến BST:

```text
               [r]
              /   \
            [p]*  [t]*

Tất cả đều được truy cập sau khi đã khớp tiền tố "ca".
```

Sau khi chèn, tìm car đi theo:

```text
c == c → mid
a == a → mid
r == r → is_end = True
```

Tìm can đi tới vị trí ký tự thứ ba nhưng không có nút n, nên trả về False.

## 9. Kiểm tra tiền tố và liệt kê từ

TST hỗ trợ truy vấn tiền tố vì các ký tự của một tiền tố được biểu diễn trên một đường mid, xen giữa các lựa chọn left/right ở từng vị trí.

### 9.1. Kiểm tra tiền tố tồn tại

starts_with(prefix) tìm nút khớp với ký tự cuối của tiền tố. Sau đó cần xác nhận nút đó đại diện cho ít nhất một từ hoàn chỉnh: hoặc chính nút có is_end, hoặc cây con mid của nó chứa một nút kết thúc từ.

Chi tiết này quan trọng sau thao tác xóa. Một nút ký tự có thể còn được giữ lại làm nút định tuyến cho các lựa chọn left/right cùng vị trí, dù từ từng đi qua chính ký tự đó đã bị xóa. Chỉ kiểm tra node khác null có thể trả lời nhầm True. Cài đặt bên dưới dùng phép duyệt _has_word để xác nhận có từ thực sự ở dưới nhánh mid.

### 9.2. Liệt kê tất cả từ có tiền tố

Sau khi tìm nút của ký tự cuối trong tiền tố:

1. Nếu nút có is_end, thêm chính tiền tố vào kết quả.
2. Duyệt cây con mid để tìm các phần tiếp theo.
3. Trong mỗi nút ở phần tiếp theo, duyệt left, nút hiện tại, mid, rồi right để giữ thứ tự từ điển theo thứ tự ký tự đã chọn.

Thứ tự duyệt:

```text
COLLECT(node, prefix):
    nếu node là null:
        trả về

    COLLECT(node.left, prefix)

    current = prefix + node.char
    nếu node.is_end:
        xuất current

    COLLECT(node.mid, current)
    COLLECT(node.right, prefix)
```

Với left và right, tiền tố chưa tăng vì chúng là lựa chọn ký tự khác ở cùng vị trí. Với mid, tiền tố tăng thêm ký tự hiện tại.

### 9.3. Vì sao không duyệt left/right của nút tiền tố cuối?

Khi đã tìm thấy chính xác ký tự cuối của tiền tố, cây con left và right tại nút đó chứa các ký tự thay thế ở cùng vị trí. Chúng không khớp tiền tố đã yêu cầu.

Ví dụ tiền tố ca đã khớp tới nút a. Các lựa chọn ký tự khác trong cây con left/right của a không bắt đầu bằng ca; chỉ mid của a mới chứa phần tiếp theo sau ca.

## 10. Xóa một từ

Xóa từ trong TST không thể xóa ngay toàn bộ nút cuối, vì nút đó có thể:

- Là tiền tố của từ dài hơn.
- Có cây con mid chứa phần tiếp theo.
- Có cây con left hoặc right chứa các từ khác tại cùng vị trí ký tự.

Quy trình an toàn:

1. Tìm đường biểu diễn từ cần xóa.
2. Nếu nút cuối không có is_end, từ không tồn tại.
3. Đặt is_end = False.
4. Khi quay lui, chỉ xóa một nút nếu nó không còn là kết thúc từ và cả ba liên kết đều rỗng.

### 10.1. Mã giả

```text
DELETE(node, word, i):
    nếu node là null:
        trả null, false

    nếu word[i] < node.char:
        node.left, removed = DELETE(node.left, word, i)
    ngược lại nếu word[i] > node.char:
        node.right, removed = DELETE(node.right, word, i)
    ngược lại nếu i là ký tự cuối:
        nếu node.is_end là false:
            trả node, false
        node.is_end = false
        removed = true
    ngược lại:
        node.mid, removed = DELETE(node.mid, word, i+1)

    nếu không node.is_end và cả left, mid, right đều null:
        trả null, removed

    trả node, removed
```

Chỉ nút không còn ý nghĩa mới được thu hồi. Thuật toán giữ nguyên các đường cần thiết cho những từ khác.

### 10.2. Ví dụ xóa từ là tiền tố

TST đang lưu car và cart. Xóa car:

- Bỏ dấu kết thúc ở nút r.
- Giữ nút r vì mid vẫn dẫn tới t.
- cart vẫn tìm được.

Ở tình huống ngược lại, nếu xóa cart trong khi car vẫn còn:

- Bỏ dấu kết thúc tại t.
- Nếu t không có con nào, có thể xóa nút t.
- Giữ nút r vì is_end của r vẫn là True cho từ car.

Nếu xóa cả hai từ, các nút không còn phục vụ từ nào có thể được thu hồi khi quay lui.

## 11. Cài đặt TST bằng Python

Phần cài đặt sau hỗ trợ:

- Chèn từ và từ chối tăng kích thước khi chèn trùng.
- Tìm một từ hoàn chỉnh.
- Kiểm tra tiền tố.
- Liệt kê từ theo tiền tố.
- Xóa một từ và thu hồi nút không còn cần thiết.
- Đếm số từ, bao gồm tùy chọn hỗ trợ chuỗi rỗng.

Mỗi nút lưu một ký tự, ba liên kết và cờ kết thúc. Python so sánh ký tự theo thứ tự Unicode mặc định.

```python
class TSTNode:
    def __init__(self, char):
        self.char = char
        self.left = None
        self.mid = None
        self.right = None
        self.is_end = False


class TernarySearchTrie:
    def __init__(self):
        self.root = None
        self.empty_is_word = False
        self.size = 0

    def __len__(self):
        return self.size

    def insert(self, word):
        if not isinstance(word, str):
            raise TypeError("word must be a string")

        if word == "":
            if self.empty_is_word:
                return False
            self.empty_is_word = True
            self.size += 1
            return True

        def add(node, index):
            char = word[index]

            if node is None:
                node = TSTNode(char)

            if char < node.char:
                node.left, added = add(node.left, index)
                return node, added

            if char > node.char:
                node.right, added = add(node.right, index)
                return node, added

            if index == len(word) - 1:
                if node.is_end:
                    return node, False
                node.is_end = True
                return node, True

            node.mid, added = add(node.mid, index + 1)
            return node, added

        self.root, added = add(self.root, 0)
        if added:
            self.size += 1
        return added

    def _find_node(self, text):
        if text == "":
            return None

        node = self.root
        index = 0

        while node is not None:
            char = text[index]

            if char < node.char:
                node = node.left
            elif char > node.char:
                node = node.right
            elif index == len(text) - 1:
                return node
            else:
                index += 1
                node = node.mid

        return None

    def contains(self, word):
        if not isinstance(word, str):
            raise TypeError("word must be a string")
        if word == "":
            return self.empty_is_word

        node = self._find_node(word)
        return node is not None and node.is_end

    def _has_word(self, node):
        if node is None:
            return False
        return (
            node.is_end
            or self._has_word(node.left)
            or self._has_word(node.mid)
            or self._has_word(node.right)
        )

    def starts_with(self, prefix):
        if not isinstance(prefix, str):
            raise TypeError("prefix must be a string")
        if prefix == "":
            return self.size > 0
        node = self._find_node(prefix)
        return node is not None and (
            node.is_end or self._has_word(node.mid)
        )

    def _collect(self, node, prefix, output):
        if node is None:
            return

        # left/right thay ký tự ở cùng vị trí, nên prefix không đổi.
        self._collect(node.left, prefix, output)

        extended = prefix + node.char
        if node.is_end:
            output.append(extended)

        # mid mới chuyển sang ký tự tiếp theo.
        self._collect(node.mid, extended, output)
        self._collect(node.right, prefix, output)

    def keys_with_prefix(self, prefix):
        if not isinstance(prefix, str):
            raise TypeError("prefix must be a string")

        output = []
        if prefix == "":
            if self.empty_is_word:
                output.append("")
            self._collect(self.root, "", output)
            return output

        node = self._find_node(prefix)
        if node is None:
            return output

        if node.is_end:
            output.append(prefix)

        # Chỉ đi mid: left/right là ký tự khác ở vị trí cuối prefix.
        self._collect(node.mid, prefix, output)
        return output

    def delete(self, word):
        if not isinstance(word, str):
            raise TypeError("word must be a string")

        if word == "":
            if not self.empty_is_word:
                return False
            self.empty_is_word = False
            self.size -= 1
            return True

        def remove(node, index):
            if node is None:
                return None, False

            char = word[index]

            if char < node.char:
                node.left, removed = remove(node.left, index)
            elif char > node.char:
                node.right, removed = remove(node.right, index)
            elif index == len(word) - 1:
                if not node.is_end:
                    return node, False
                node.is_end = False
                removed = True
            else:
                node.mid, removed = remove(node.mid, index + 1)

            if (
                not node.is_end
                and node.left is None
                and node.mid is None
                and node.right is None
            ):
                return None, removed

            return node, removed

        self.root, removed = remove(self.root, 0)
        if removed:
            self.size -= 1
        return removed


words = TernarySearchTrie()
for word in ["car", "cart", "cat", "cap", "dog"]:
    words.insert(word)

assert words.contains("car")
assert not words.contains("ca")
assert words.starts_with("ca")
assert words.keys_with_prefix("ca") == ["cap", "car", "cart", "cat"]

assert words.delete("car")
assert not words.contains("car")
assert words.contains("cart")
assert words.starts_with("car")
assert words.delete("cart")
assert not words.starts_with("car")
```

Lưu ý: hàm keys_with_prefix trả danh sách theo thứ tự ký tự mà Python sử dụng. Nếu ứng dụng cần thứ tự từ điển theo locale, cần cung cấp quy tắc chuẩn hóa/sắp xếp phù hợp thay vì giả định thứ tự Unicode mặc định tương đương mọi ngôn ngữ.

Cài đặt minh họa dùng đệ quy cho chèn, xóa và duyệt. Với chuỗi rất dài hoặc cây ký tự ngang bị lệch sâu, độ sâu lời gọi có thể chạm giới hạn đệ quy của Python. Hệ thống thực tế có thể dùng phiên bản lặp, giới hạn độ dài khóa hoặc cơ chế cân bằng phù hợp.

## 12. Kiểm tra bất biến bằng ví dụ

Sau khi chèn car, cart, cat, cap và dog, ta có thể kiểm tra:

| Truy vấn | Kết quả mong đợi | Lý do |
| --- | --- | --- |
| contains("car") | True | Nút r đánh dấu kết thúc từ |
| contains("cart") | True | Đường mid sau r tới t và t kết thúc từ |
| contains("ca") | False | Có tiền tố nhưng không có dấu kết thúc từ |
| starts_with("ca") | True | Đường biểu diễn tiền tố tồn tại |
| starts_with("cz") | False | Không có đường khớp đầy đủ tiền tố |
| keys_with_prefix("ca") | ["cap", "car", "cart", "cat"] | Liệt kê các từ có chung tiền tố |
| delete("car") | True | Bỏ dấu kết thúc ở r, giữ nhánh tới t |

Một TST đúng phải giữ:

- Thứ tự BST của ký tự trong left và right.
- Chuyển vị trí chuỗi chỉ qua mid.
- Dấu is_end chỉ đánh dấu từ thực sự được chèn.
- Xóa một từ không làm mất các từ có chung tiền tố.
- Chèn lặp không làm tăng số từ.

## 13. Độ phức tạp: cần xét cả độ dài từ và cân bằng cây ký tự

Gọi:

- L: độ dài chuỗi đang tìm/chèn/xóa.
- σ: kích thước bảng chữ cái hoặc số ký tự có thể xuất hiện.
- N: tổng số nút ký tự trong TST.
- K: số từ được lưu.

TST có hai kiểu chuyển động:

- Đi mid để tiến sang vị trí ký tự tiếp theo.
- Đi left/right để tìm đúng ký tự tại vị trí hiện tại.

Vì vậy, chi phí không chỉ phụ thuộc số ký tự L, mà còn phụ thuộc hình dạng các cây tìm ký tự ngang ở mỗi độ sâu.

### 13.1. Khi các cây ký tự ngang cân bằng

Nếu cây BST tạo bởi left/right ở mỗi vị trí được giữ cân bằng, tại mỗi vị trí ta cần khoảng O(log σ) phép so sánh để chọn ký tự. Với L ký tự:

\[
T_{search}=O(L\log\sigma).
\]

Nếu bảng chữ cái có kích thước cố định, log σ là hằng số, nên thường viết gọn là O(L).

Trong nhiều mô tả thực hành, TST được xem là tìm kiếm theo độ dài khóa khi các nhánh ký tự không bị lệch đáng kể. Điều kiện cân bằng này cần được nói rõ.

### 13.2. Khi cây ký tự ngang mất cân bằng

TST cơ bản không tự cân bằng các cây left/right. Thứ tự chèn có thể tạo một cây BST ký tự dạng chuỗi ở cùng một vị trí. Khi đó việc tìm một ký tự có thể phải đi qua nhiều nút ngang trước khi chuyển mid.

Trong trường hợp xấu, một truy vấn có thể thăm O(N) nút ký tự. Do đó không nên khẳng định TST cơ bản luôn có worst-case O(L).

### 13.3. Chèn và xóa

Chèn và xóa đi theo đường tìm kiếm để xác định vị trí ký tự, rồi thay đổi một cờ hoặc thêm/thu hồi một số nút. Vì thế chi phí định vị có cùng dạng với tìm kiếm:

- O(L log σ) nếu các cây ký tự ngang cân bằng.
- Xóa có thể tới O(N) trong trường hợp xấu nếu cây ngang mất cân bằng.
- Chèn có thể tới O(N+L) trong trường hợp xấu: có thể phải đi qua O(N) nút hiện có trước khi tạo tối đa L nút mới.

Xóa còn cần quay lui trên đường đã đi để thu hồi nút không còn con và không còn đánh dấu kết thúc từ. Số nút cần kiểm tra khi quay lui không vượt quá đường đi đã tìm.

### 13.4. Chi phí kiểm tra tiền tố sau xóa

Trong cài đặt đơn giản ở bài này, starts_with trước tiên định vị nút cuối tiền tố, rồi kiểm tra xem chính nút đó hoặc cây con mid còn chứa từ hoàn chỉnh hay không. Vì thuật toán xóa giữ lại một số nút left/right làm nút định tuyến cho các ký tự khác, phép kiểm tra _has_word có thể phải duyệt một phần cây con. Chi phí bổ sung là O(V_p) trong trường hợp xấu.

Nếu cần starts_with nhanh với số lượng truy vấn lớn, có thể lưu thêm số từ kết thúc trong mỗi cây con hoặc metadata số từ dưới mỗi nút. Khi chèn/xóa phải cập nhật metadata này chính xác; đổi lại, kiểm tra còn từ dưới một nhánh có thể thực hiện trong O(1) sau khi định vị.

### 13.5. Liệt kê tiền tố

Gọi P là độ dài tiền tố, V_p là số nút được duyệt trong vùng các từ có tiền tố đó, và C_out là tổng số ký tự phải tạo trong kết quả. Chi phí liệt kê có dạng:

\[
O(\text{cost\_find}(P)+V_p+C_{out}).
\]

Phần V_p là công việc duyệt cây con; C_out tính chi phí tạo các chuỗi kết quả. Nếu chỉ đếm số kết quả mà không sao chép chuỗi, chi phí đầu ra có thể được mô hình hóa khác.

### 13.6. Bộ nhớ

Mỗi nút có một ký tự và ba liên kết, nên bộ nhớ là O(N) nút. N không vượt quá tổng số ký tự trong tất cả từ được chèn, nhưng nhiều từ chung tiền tố sẽ dùng chung các nút trên đường tương ứng.

## 14. TST so với trie nhiều nhánh

| Tiêu chí | Trie R-way | TST |
| --- | --- | --- |
| Nút lưu | Các nhánh theo ký tự có thể có | Một ký tự và ba liên kết |
| Số liên kết tối đa | Có thể bằng kích thước bảng chữ cái σ | 3 |
| Tìm ký tự kế tiếp | Truy cập nhánh theo ký tự | So sánh rồi đi left/mid/right |
| Bộ nhớ với bảng chữ cái lớn, thưa | Mảng con trỏ rộng có thể lãng phí | Thường tiết kiệm hơn mỗi nút |
| Độ sâu theo chuỗi | Một tầng cho mỗi ký tự | Mid tăng độ sâu chuỗi; left/right thêm tầng so sánh |
| Tiền tố | Hỗ trợ tự nhiên | Hỗ trợ tự nhiên |
| Tác động của thứ tự chèn | Không tạo BST ngang | Có thể làm cây left/right lệch |

Nếu trie dùng dictionary con thay vì mảng con trỏ cố định, khoảng cách bộ nhớ giữa hai cấu trúc có thể nhỏ hơn. Lựa chọn phụ thuộc bảng chữ cái, độ thưa của nhánh, ngôn ngữ triển khai và workload.

## 15. TST so với BST lưu toàn bộ chuỗi và hash table

### 15.1. BST lưu nguyên chuỗi

Một BST có thể lưu toàn bộ chuỗi làm khóa. Tìm kiếm dùng so sánh từ điển giữa chuỗi truy vấn và khóa tại nút. Nếu cây cân bằng, số lần so sánh khóa là O(log K), nhưng mỗi lần so sánh có thể phải xem nhiều ký tự chung tiền tố.

TST chia việc so sánh theo từng ký tự và chia sẻ các tiền tố. Nó có lợi khi nhiều chuỗi có chung tiền tố và ứng dụng thường truy vấn tiền tố.

### 15.2. Hash table

Hash table thường phù hợp cho tra cứu chính xác theo khóa với thời gian kỳ vọng O(1), nhưng không duy trì thứ tự từ điển và không trực tiếp hỗ trợ liệt kê mọi từ bắt đầu bằng một tiền tố.

Nếu workload chỉ là kiểm tra một chuỗi có tồn tại hay không, hash table có thể đơn giản và hiệu quả hơn. Nếu cần autocomplete, prefix lookup hoặc duyệt chuỗi theo thứ tự, TST/trie thường phù hợp hơn.

## 16. Cải thiện hiệu năng và các lựa chọn thiết kế

### 16.1. Cân bằng cây ký tự ngang

TST cơ bản dùng quan hệ BST ở left/right, nhưng không tự cân bằng. Nếu cần bảo đảm thời gian tốt hơn, có thể dùng biến thể cân bằng các cây ký tự ngang hoặc xây dựng lại cấu trúc theo dữ liệu đã sắp xếp.

Việc cân bằng phải bảo toàn ngữ nghĩa:

- left/right chỉ sắp xếp lựa chọn ký tự tại cùng vị trí.
- mid luôn giữ phần tiếp theo sau ký tự đã khớp.
- Mọi từ kết thúc vẫn gắn với đúng ký tự cuối.

Không thể tùy tiện xoay các liên kết như một BST lưu khóa đơn giản nếu không giữ đúng vai trò của mid.

### 16.2. Chọn đơn vị ký tự

Với tiếng Việt hoặc ngôn ngữ có dấu, một ký tự người dùng nhìn thấy có thể gồm nhiều code point. Python duyệt str theo code point, không theo grapheme cluster. Nếu yêu cầu tìm kiếm theo ký tự hiển thị, cần chuẩn hóa và có thể phân đoạn grapheme trước khi đưa vào TST.

Ví dụ hai chuỗi có thể nhìn giống nhau nhưng được mã hóa khác nhau:

- Một chữ cái có dấu được mã hóa thành một code point dựng sẵn.
- Chữ cái và dấu kết hợp được mã hóa thành nhiều code point.

Chuẩn hóa Unicode (chẳng hạn NFC) trước khi chèn và tìm giúp tránh một số trường hợp tương đương nhưng khác biểu diễn. Cần áp dụng cùng một quy tắc cho cả dữ liệu và truy vấn.

### 16.3. Không tự ý đổi chữ hoa/thường

Nếu tìm kiếm không phân biệt hoa thường, hãy chuẩn hóa cả từ khi chèn và khi truy vấn, ví dụ dùng casefold() theo chính sách của ứng dụng. Nếu yêu cầu phân biệt, giữ nguyên chuỗi. Không nên chỉ chuyển chữ thường ở một phía.

### 16.4. Payload và tần suất

Nút kết thúc từ có thể lưu thêm:

- Tần suất xuất hiện.
- Danh sách ID bản ghi.
- Điểm xếp hạng gợi ý.
- Payload của từ.

Các trường này thuộc về từ hoàn chỉnh, vì vậy chỉ có ý nghĩa khi is_end = True. Không nên đặt payload của từ vào mọi nút tiền tố nếu ứng dụng không có nhu cầu.

## 17. Các lỗi thường gặp

### Lỗi 1 — Nhầm left/right với ký tự tiếp theo

left và right là ký tự thay thế tại cùng vị trí; chỉ mid mới chuyển sang vị trí kế tiếp.

### Lỗi 2 — Tăng chỉ số khi đi left/right

Nếu đi left hoặc right, ký tự truy vấn vẫn chưa được khớp. Phải giữ nguyên chỉ số chuỗi.

### Lỗi 3 — Không có dấu kết thúc từ

Không thể phân biệt một từ hoàn chỉnh với tiền tố của từ dài hơn. Hãy dùng is_end hoặc sentinel rõ ràng.

### Lỗi 4 — Xem nút không có con là từ kết thúc

Một nút có thể kết thúc từ dù vẫn có mid; ngược lại, một nút có thể tồn tại để dẫn tới từ dài hơn nhưng không phải từ hoàn chỉnh.

### Lỗi 5 — Xóa nút cuối một cách mù quáng

Xóa từ ngắn có thể phá đường của từ dài hơn. Chỉ thu hồi nút khi nó không còn đánh dấu kết thúc và cả ba liên kết đều rỗng.

### Lỗi 6 — Duyệt left/right khi liệt kê tiền tố đã khớp

Sau khi đã tìm đúng nút ký tự cuối của tiền tố, left/right của nút đó là ký tự khác tại vị trí cuối tiền tố và không thuộc tiền tố. Chỉ thu thập chính nút và cây mid của nó.

### Lỗi 7 — Cho rằng TST tự cân bằng

TST cơ bản có thể bị lệch ở cây ký tự ngang. Thời gian tìm kiếm xấu nhất không luôn là O(L).

### Lỗi 8 — Dùng thứ tự ký tự không nhất quán

Chuẩn hóa Unicode, phân biệt hoa thường và quy tắc so sánh phải giống nhau khi chèn, tìm, xóa và liệt kê.

### Lỗi 9 — Không xử lý chuỗi rỗng

Chuỗi rỗng không có nút ký tự đầu tiên. Hãy từ chối hoặc lưu trạng thái riêng.

### Lỗi 10 — Không phân biệt prefix query với exact lookup

Một tiền tố có thể tồn tại nhưng chưa phải từ hoàn chỉnh. starts_with và contains cần trả lời hai câu hỏi khác nhau.

## 18. Kiểm tra bất biến và bài tập

Khi kiểm tra một TST, hãy xác minh:

1. Mỗi nút chứa đúng một đơn vị ký tự theo quy ước của ứng dụng.
2. Các nút trong cây left có ký tự nhỏ hơn nút hiện tại tại cùng vị trí.
3. Các nút trong cây right có ký tự lớn hơn nút hiện tại tại cùng vị trí.
4. Chỉ mid làm tăng vị trí ký tự.
5. is_end đánh dấu chính xác những từ đã chèn.
6. Xóa một từ không làm mất đường của các từ khác.
7. Số từ đếm được khớp metadata size.

### Bài tập tự kiểm tra

**Bài 1 — Ý nghĩa nhánh.** Đang xét ký tự thứ ba của từ. Ký tự truy vấn nhỏ hơn ký tự tại nút. Đi nhánh nào và chỉ số chuỗi có tăng không?

**Bài 2 — Đường tìm kiếm.** Với từ map, hãy mô tả lúc nào thuật toán đi left, mid hoặc right.

**Bài 3 — Dấu kết thúc.** TST lưu car và cart. Nút nào đánh dấu kết thúc cho từng từ?

**Bài 4 — Prefix và exact.** Nếu car đã được chèn nhưng ca chưa được chèn, kết quả của contains("ca") và starts_with("ca") là gì?

**Bài 5 — Chèn.** Khi chèn một ký tự nhỏ hơn ký tự nút, vì sao chỉ số ký tự phải giữ nguyên?

**Bài 6 — Xóa.** Khi xóa car trong khi cart vẫn tồn tại, vì sao không thể thu hồi nút r?

**Bài 7 — Liệt kê.** Sau khi tìm thấy nút cuối của tiền tố ca, nên duyệt liên kết nào để liệt kê phần tiếp theo? Vì sao?

**Bài 8 — Cân bằng.** Tại một vị trí chuỗi, các ký tự được chèn theo thứ tự tăng dần. Cây ký tự ngang có thể trở thành dạng nào và ảnh hưởng ra sao?

**Bài 9 — Độ phức tạp.** Nếu các cây ký tự ngang cân bằng và bảng chữ cái có kích thước σ, ước lượng chi phí tìm một từ dài L.

**Bài 10 — So sánh cấu trúc.** Khi nào hash table phù hợp hơn TST? Khi nào TST có lợi thế?

**Bài 11 — Unicode.** Vì sao hai chuỗi nhìn giống nhau vẫn có thể không khớp trong TST? Nêu cách giảm vấn đề.

**Bài 12 — Bất biến.** Nêu ba bất biến cần giữ khi chèn hoặc xóa trong TST.

### Gợi ý đáp án chọn lọc

- **Bài 1:** Đi left; chỉ số không tăng vì ký tự hiện tại chưa khớp.
- **Bài 2:** So sánh từng ký tự tại nút; nhỏ hơn đi trái, lớn hơn đi phải, bằng thì đi giữa và chỉ tăng chỉ số nếu còn ký tự.
- **Bài 3:** Nút r có is_end=True cho car; nút t có is_end=True cho cart.
- **Bài 4:** contains("ca") là False; starts_with("ca") là True.
- **Bài 5:** left/right thử ký tự khác tại cùng vị trí, chưa xác nhận ký tự đang xét.
- **Bài 6:** r vẫn là một phần của từ cart và có thể vẫn đánh dấu kết thúc của car trước khi xóa.
- **Bài 7:** Duyệt nút khớp và mid; left/right của nút cuối là ký tự khác tại vị trí cuối tiền tố.
- **Bài 8:** Có thể thành một chuỗi BST lệch, làm số so sánh ngang tăng.
- **Bài 9:** Khoảng O(L log σ); nếu σ cố định thì có thể xem là O(L).
- **Bài 10:** Hash table tốt cho exact lookup; TST tốt khi cần tiền tố, autocomplete và duyệt theo thứ tự.
- **Bài 11:** Khác biểu diễn code point hoặc dạng chuẩn Unicode; chuẩn hóa cùng một cách trước khi chèn và tìm.
- **Bài 12:** Bất biến thứ tự left/right, chỉ mid tăng vị trí, và is_end đánh dấu từ hoàn chỉnh; xóa chỉ thu hồi nút không còn dùng.

## 19. Ghi nhớ

TST lưu một ký tự tại mỗi nút cùng ba liên kết: left chọn ký tự nhỏ hơn ở cùng vị trí, right chọn ký tự lớn hơn ở cùng vị trí, còn mid xác nhận ký tự hiện tại và chuyển sang vị trí tiếp theo. Dấu is_end phân biệt một từ hoàn chỉnh với tiền tố của từ dài hơn. Cấu trúc hỗ trợ exact lookup, prefix lookup, liệt kê từ theo tiền tố và xóa có thu hồi nút an toàn. TST dùng ba liên kết mỗi nút nên có thể tiết kiệm bộ nhớ so với trie mảng nhánh rộng trên bảng chữ cái lớn và thưa; đổi lại, các cây ký tự left/right có thể mất cân bằng. Khi chúng cân bằng, tìm từ dài L có chi phí khoảng O(L log σ) và là O(L) với bảng chữ cái cố định; trường hợp xấu của TST cơ bản có thể tới O(N). Hãy chọn TST khi truy vấn tiền tố và chia sẻ tiền tố có giá trị, đồng thời giữ nhất quán quy tắc ký tự và Unicode.
