# Trie như cây các tiền tố của khóa

> **Học phần:** COMPUTER_SCIENCE_DATA_STRUCTURES  
> **Phạm vi:** Xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị. Học bất biến, thao tác và độ phức tạp về thời gian, bộ nhớ để lựa chọn cấu trúc phù hợp với từng bài toán.  
> **Chương:** Trie và chỉ mục chuỗi

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích trie là cây biểu diễn các khóa thông qua những **tiền tố chung**.
2. Phân biệt một đường đi tồn tại với một khóa hoàn chỉnh được đánh dấu kết thúc.
3. Cài đặt các thao tác **insert**, **search**, **starts_with** và **delete**.
4. Chọn cách lưu các cạnh con bằng dictionary, mảng cố định hoặc cấu trúc cạnh có thứ tự.
5. Phân tích thời gian theo độ dài khóa L, thay vì chỉ theo số khóa n.
6. Liệt kê các khóa có tiền tố cho trước và xây dựng chức năng autocomplete.
7. Xác định chính sách chuẩn hóa Unicode, chữ hoa/chữ thường và khóa trùng phù hợp với ứng dụng.
8. So sánh trie với hash map, BST và mảng đã sắp xếp.

## 1. Bài toán: tìm khóa theo tiền tố

Một ứng dụng tìm kiếm lưu các từ:

~~~text
to
tea
ten
in
inn
~~~

Ứng dụng cần trả lời hai loại câu hỏi:

- **Tìm chính xác:** khóa tea có tồn tại không?
- **Tìm theo tiền tố:** những khóa nào bắt đầu bằng te?

Hash map hỗ trợ tìm chính xác rất tốt, nhưng không trực tiếp tổ chức các khóa theo tiền tố. Nếu muốn tìm mọi khóa bắt đầu bằng te, ta thường phải duyệt tất cả khóa hoặc xây thêm chỉ mục.

**Trie** (đọc gần như “try”), còn gọi là **prefix tree**, tổ chức các khóa thành cây theo từng ký tự hoặc đơn vị ký hiệu. Các khóa có tiền tố chung sẽ dùng chung một đường đi từ root.

Với trie, đường đi t → e biểu diễn tiền tố te. Nếu có các khóa tea và ten, chúng chia sẻ hai cạnh đầu rồi tách ở ký tự tiếp theo.

## 2. Trie là cây các tiền tố

Mỗi cạnh của trie mang một ký tự. Một đường đi từ root xuống một nút tương ứng với chuỗi tạo bởi các ký tự trên đường đó.

Ví dụ với các khóa:

~~~text
to, tea, ten, in, inn
~~~

Một trie có thể được vẽ như sau:

~~~text
(root)
├── t
│   ├── o*
│   └── e
│       ├── a*
│       └── n*
└── i
    └── n*
        └── n*
~~~

Dấu * cho biết nút tương ứng với **một khóa hoàn chỉnh**. Nút không có dấu * vẫn có thể là tiền tố hợp lệ nhưng chưa phải khóa được lưu.

### 2.1. Đường đi không đồng nghĩa với khóa tồn tại

Trong trie trên:

- Đường đi t → e tồn tại, nên te là tiền tố của ít nhất một khóa.
- Nút e không có dấu *, nên khóa te chưa được lưu.
- Đường đi t → e → a có dấu *, nên tea là khóa hoàn chỉnh.
- Đường đi i → n có dấu *, nên in tồn tại; nút n đó vẫn có con n, tạo thành khóa inn.

Đây là lý do mỗi nút thường cần cờ **is_end** (hoặc terminal) để đánh dấu kết thúc khóa.

### 2.2. Một nút có thể vừa kết thúc khóa vừa có con

Với hai khóa:

~~~text
car
cart
~~~

Nút r vừa là cuối của car, vừa là tiền tố để đi tiếp tới cart:

~~~text
c → a → r* → t*
~~~

Nếu chỉ coi nút lá là khóa hoàn chỉnh, ta sẽ làm mất khóa car. Cờ terminal phải độc lập với việc nút có con hay không.

## 3. Bất biến của trie

Một trie lưu tập khóa chuỗi cần duy trì các điều kiện:

1. Root biểu diễn tiền tố rỗng.
2. Mỗi cạnh gắn với một ký tự hoặc đơn vị ký hiệu.
3. Đường đi từ root tới nút x tạo thành tiền tố ứng với x.
4. Nút terminal biểu diễn một khóa hoàn chỉnh đã được chèn.
5. Mỗi khóa được lưu có đúng một đường đi tương ứng và nút cuối được đánh dấu terminal.
6. Hai khóa chung tiền tố dùng chung phần đường đi đó.

Nếu trie lưu các khóa duy nhất, số nút terminal bằng số khóa phân biệt. Một nút không terminal vẫn có thể có nhiều hậu duệ terminal.

### 3.1. Trie không lưu thứ tự từ một cách tự động

Trie lưu quan hệ tiền tố. Nếu children là dictionary không có thứ tự được cam kết bởi hợp đồng của ứng dụng, việc duyệt các khóa có thể trả kết quả theo thứ tự bất kỳ.

Muốn kết quả từ điển, ta duyệt các cạnh con theo thứ tự ký tự đã chọn. Với Python, có thể sắp xếp các khóa ký tự bằng sorted; cần nhớ chi phí sắp xếp này.

## 4. Cấu trúc một nút trie

Một nút thường chứa:

- **children:** ánh xạ ký tự tiếp theo tới nút con.
- **is_end:** cờ cho biết đường đi tới nút này là khóa hoàn chỉnh.

Ví dụ Python:

~~~python
class TrieNode:
    def __init__(self):
        self.children = {}
        self.is_end = False
~~~

Root được tạo mà không gắn ký tự. Mỗi cạnh trong children mới đại diện cho một ký tự.

### 4.1. Vì sao dùng dictionary?

Dictionary cho phép tìm nút con theo ký tự:

~~~python
child = node.children.get(char)
~~~

Trong mô hình hash map thông thường, thao tác tra cứu và thêm cạnh có thời gian O(1) trung bình. Cách này phù hợp khi bảng chữ cái lớn hoặc không biết trước tập ký tự.

### 4.2. Mảng con cố định

Nếu khóa chỉ gồm chữ cái thường a–z, có thể dùng mảng 26 phần tử:

~~~text
children[0] -> a
children[1] -> b
...
children[25] -> z
~~~

Ưu điểm:

- Chỉ số cạnh tính trực tiếp từ ký tự.
- Không cần hash cho mỗi bước.
- Thời gian truy cập cạnh O(1) worst-case với bảng chữ cái cố định.

Nhược điểm:

- Mỗi nút cấp phát 26 vị trí, kể cả khi chỉ có một hoặc hai con.
- Khó áp dụng trực tiếp cho Unicode hoặc bảng chữ cái rất lớn.
- Cần ánh xạ ký tự hợp lệ sang chỉ số và xác thực đầu vào.

### 4.3. Cạnh con có thứ tự

Một lựa chọn khác là lưu danh sách các cặp (ký tự, nút con) đã sắp xếp:

- Tìm cạnh bằng binary search: O(log d), với d là số con.
- Chèn cạnh có thể tốn O(d) do phải dịch phần tử trong mảng.
- Duyệt theo thứ tự có sẵn mà không cần sắp xếp lại.

Cách này hữu ích khi số con mỗi nút nhỏ và cần tiết kiệm bộ nhớ, nhưng dictionary thường dễ cài đặt hơn.

## 5. Chèn khóa: insert

Để chèn một chuỗi word:

1. Bắt đầu ở root.
2. Đọc từng ký tự từ trái sang phải.
3. Nếu cạnh cho ký tự đó chưa có, tạo nút con.
4. Đi sang nút con.
5. Sau ký tự cuối, đánh dấu nút hiện tại là terminal.

~~~text
insert("tea"):

root --t--> node --e--> node --a--> terminal
~~~

Nếu một phần của tiền tố đã tồn tại, ta tái sử dụng đường đi đó. Không tạo lại các nút chung.

~~~python
class Trie:
    def __init__(self):
        self.root = TrieNode()
        self._size = 0

    def insert(self, word):
        node = self.root

        for char in word:
            if char not in node.children:
                node.children[char] = TrieNode()
            node = node.children[char]

        if node.is_end:
            return False

        node.is_end = True
        self._size += 1
        return True
~~~

Hàm trả True nếu thêm một khóa mới; trả False nếu khóa đó đã tồn tại. Chính sách này coi trie như một **tập hợp chuỗi**, không lưu nhiều bản sao của cùng một khóa.

### 5.1. Chèn khóa rỗng

Chuỗi rỗng không có ký tự. Trong mô hình trie tổng quát, ta có thể biểu diễn nó bằng cách đánh dấu root là terminal:

~~~python
trie.insert("")
assert trie.search("")
~~~

Nếu ứng dụng không chấp nhận khóa rỗng, cần từ chối rõ ràng ở lớp API. Không nên vô tình xử lý khác nhau giữa insert và search.

### 5.2. Độ phức tạp insert

Gọi L là độ dài chuỗi được chèn:

- Ta duyệt đúng L ký tự.
- Mỗi ký tự tra cứu hoặc thêm một cạnh.
- Mỗi bước không phụ thuộc trực tiếp vào số khóa n nếu children hỗ trợ truy cập cạnh O(1) trung bình.

Vì vậy, insert có thời gian **O(L) trung bình** với dictionary children. Nếu dùng mảng con cố định, thời gian là O(L) worst-case trong mô hình bảng chữ cái cố định.

## 6. Tìm khóa chính xác: search

Tìm kiếm đi theo các ký tự của word:

1. Bắt đầu ở root.
2. Với mỗi ký tự, nếu cạnh tương ứng không tồn tại thì trả False.
3. Nếu đi hết chuỗi, chỉ trả True khi nút cuối có is_end = True.

~~~python
def search(self, word):
    node = self.root

    for char in word:
        node = node.children.get(char)
        if node is None:
            return False

    return node.is_end
~~~

### 6.1. Vì sao phải kiểm tra is_end?

Giả sử trie chỉ lưu:

~~~text
tea
ten
~~~

Đường đi te tồn tại vì te là tiền tố chung. Nhưng nếu không chèn te như một khóa riêng, search("te") phải trả False.

Do đó:

- **search(word)** hỏi khóa hoàn chỉnh có tồn tại không.
- **starts_with(prefix)** hỏi có ít nhất một khóa bắt đầu bằng prefix không.

Hai câu hỏi có hợp đồng khác nhau.

### 6.2. Độ phức tạp search

Search đọc tối đa L ký tự:

- Nếu ký tự đầu tiên không có cạnh, có thể dừng sớm.
- Nếu mọi cạnh tồn tại, đi hết chuỗi và kiểm tra cờ terminal.

Thời gian xấu nhất O(L), bộ nhớ phụ O(1) với cài đặt lặp.

## 7. Kiểm tra tiền tố: starts_with

starts_with(prefix) chỉ cần xác định đường đi của prefix có tồn tại hay không. Không cần nút cuối là terminal.

~~~python
def starts_with(self, prefix):
    if prefix == "":
        return self._size > 0

    node = self.root

    for char in prefix:
        node = node.children.get(char)
        if node is None:
            return False

    return True
~~~

Ví dụ nếu trie lưu tea và ten:

~~~python
assert trie.starts_with("te")
assert not trie.search("te")
~~~

Theo hợp đồng của bài này, starts_with(prefix) hỏi **có ít nhất một khóa đã lưu bắt đầu bằng prefix hay không**. Vì thế starts_with("") trả True khi trie có ít nhất một khóa (kể cả khóa rỗng), và False khi trie chưa lưu khóa nào. Về mặt chuỗi, chuỗi rỗng là tiền tố của mọi chuỗi; điều kiện _size xử lý trường hợp tập khóa đang rỗng.

## 8. Tìm nút theo tiền tố và liệt kê khóa

Để liệt kê mọi khóa bắt đầu bằng prefix:

1. Đi theo prefix để tìm nút tương ứng.
2. Nếu không tìm thấy nút, trả danh sách rỗng.
3. Nếu tìm thấy, duyệt toàn bộ cây con của nút đó.
4. Mỗi lần gặp terminal, ghép đường đi hiện tại thành một khóa kết quả.

Ví dụ:

~~~text
Trie chứa: tea, ten, to, in, inn

prefix = "te"
Kết quả = ["tea", "ten"]
~~~

### 8.1. Cài đặt liệt kê theo thứ tự từ điển

~~~python
def words_with_prefix(self, prefix, limit=None):
    if limit is not None and limit <= 0:
        return []

    node = self.root

    for char in prefix:
        node = node.children.get(char)
        if node is None:
            return []

    results = []
    self._collect(node, list(prefix), results, limit)
    return results

def _collect(self, node, path, results, limit):
    if node.is_end:
        results.append("".join(path))
        if limit is not None and len(results) >= limit:
            return True

    for char in sorted(node.children):
        path.append(char)
        stop = self._collect(node.children[char], path, results, limit)
        path.pop()
        if stop:
            return True

    return False
~~~

Hàm _collect dùng DFS. Nó ghi nhận terminal trước khi đi xuống con, nên nếu một khóa là tiền tố của khóa khác thì khóa ngắn hơn xuất hiện trước.

### 8.2. Chi phí liệt kê

Gọi:

- P là độ dài prefix.
- V là số nút trong cây con được duyệt.
- K là số khóa được trả về.
- d(v) là số con của nút v.

Tìm nút prefix tốn O(P). Duyệt cây con tốn O(V), chưa tính sắp xếp cạnh và ghép chuỗi kết quả. Vì code gọi sorted ở mỗi nút, chi phí sắp xếp bổ sung là tổng O(d(v) log d(v)) trên các nút được thăm. Đường đi ký tự được giữ trong một list rồi join khi gặp terminal để tránh tạo lại toàn bộ chuỗi ở mọi cạnh.

Nếu chỉ cần một tập kết quả không yêu cầu thứ tự, có thể duyệt trực tiếp dictionary children và bỏ chi phí sắp xếp.

Giới hạn limit giúp dừng sớm sau khi tìm đủ số kết quả, nhưng vẫn phải đi qua các nhánh theo thứ tự đã chọn để biết kết quả nào đứng trước.

## 9. Xóa khóa: delete

Xóa một khóa cần phân biệt hai việc:

- Bỏ đánh dấu terminal của khóa cần xóa.
- Chỉ xóa những nút không còn tham gia biểu diễn bất kỳ khóa nào.

Ví dụ trie chứa car và cart:

~~~text
c → a → r* → t*
~~~

Khi xóa car, ta bỏ dấu * ở nút r nhưng phải giữ nút r và nhánh t vì cart vẫn tồn tại.

Khi xóa cart, ta có thể xóa nút t vì nó không còn là terminal và không có con. Nút r vẫn phải giữ vì car còn tồn tại.

### 9.1. Cài đặt xóa lặp và cắt nhánh không dùng

Ta ghi lại đường đi từ root để sau khi bỏ terminal có thể quay ngược và cắt những nút thừa:

~~~python
def delete(self, word):
    node = self.root
    path = []

    for char in word:
        child = node.children.get(char)
        if child is None:
            return False
        path.append((node, char, child))
        node = child

    if not node.is_end:
        return False

    node.is_end = False
    self._size -= 1

    for parent, char, child in reversed(path):
        if child.is_end or child.children:
            break
        del parent.children[char]

    return True
~~~

Nếu word là chuỗi rỗng, path rỗng và chỉ cờ terminal của root được bỏ. Không có cạnh nào cần cắt.

### 9.2. Điều kiện cắt một nút

Một nút chỉ có thể bị xóa khỏi parent khi:

~~~text
node.is_end == False
và
node.children rỗng
~~~

Nếu nút còn terminal, nó biểu diễn một khóa. Nếu còn con, nó là tiền tố của ít nhất một khóa dài hơn. Xóa nút trong hai trường hợp này sẽ làm mất dữ liệu.

### 9.3. Độ phức tạp delete

Gọi L là độ dài khóa:

- Duyệt đường đi cần O(L).
- Quay ngược tối đa L nút để cắt nhánh.
- Mỗi bước chỉ kiểm tra cờ terminal và số con.

Với dictionary children, thời gian trung bình O(L), bộ nhớ phụ O(L) để lưu đường đi. Nếu dùng đệ quy thay cho stack path, thời gian vẫn O(L), còn call stack O(L).

## 10. Lớp Trie Python đầy đủ

Các đoạn ở phần trước minh họa riêng từng phương thức. Dưới đây là phiên bản ghép lại để có thể dùng như một lớp hoàn chỉnh:

~~~python
class TrieNode:
    def __init__(self):
        self.children = {}
        self.is_end = False


class Trie:
    def __init__(self):
        self.root = TrieNode()
        self._size = 0

    def __len__(self):
        return self._size

    def insert(self, word):
        node = self.root

        for char in word:
            if char not in node.children:
                node.children[char] = TrieNode()
            node = node.children[char]

        if node.is_end:
            return False

        node.is_end = True
        self._size += 1
        return True

    def _walk(self, text):
        node = self.root
        for char in text:
            node = node.children.get(char)
            if node is None:
                return None
        return node

    def search(self, word):
        node = self._walk(word)
        return node is not None and node.is_end

    def starts_with(self, prefix):
        if prefix == "":
            return self._size > 0
        return self._walk(prefix) is not None

    def delete(self, word):
        node = self.root
        path = []

        for char in word:
            child = node.children.get(char)
            if child is None:
                return False
            path.append((node, char, child))
            node = child

        if not node.is_end:
            return False

        node.is_end = False
        self._size -= 1

        for parent, char, child in reversed(path):
            if child.is_end or child.children:
                break
            del parent.children[char]

        return True

    def words_with_prefix(self, prefix, limit=None):
        if limit is not None and limit <= 0:
            return []

        node = self._walk(prefix)
        if node is None:
            return []

        results = []
        self._collect(node, list(prefix), results, limit)
        return results

    def _collect(self, node, path, results, limit):
        if node.is_end:
            results.append("".join(path))
            if limit is not None and len(results) >= limit:
                return True

        for char in sorted(node.children):
            path.append(char)
            stop = self._collect(node.children[char], path, results, limit)
            path.pop()
            if stop:
                return True

        return False

    def longest_prefix_of(self, text):
        node = self.root
        best_length = 0 if node.is_end else None
        matched = 0

        for char in text:
            node = node.children.get(char)
            if node is None:
                break

            matched += 1
            if node.is_end:
                best_length = matched

        return None if best_length is None else text[:best_length]

    def __contains__(self, word):
        return self.search(word)
~~~

Lớp này lưu **tập khóa phân biệt**:

- Chèn khóa đã có trả False và không tăng size.
- Xóa khóa không tồn tại trả False.
- Xóa khóa tiền tố không làm mất khóa dài hơn.
- words_with_prefix trả kết quả theo thứ tự code point của Python, không phải quy tắc collation theo ngôn ngữ tự nhiên.
- Root có thể là terminal để hỗ trợ chuỗi rỗng.

### 10.1. Ví dụ sử dụng

~~~python
trie = Trie()

for word in ("to", "tea", "ten", "in", "inn"):
    trie.insert(word)

assert len(trie) == 5
assert trie.search("tea")
assert not trie.search("te")
assert trie.starts_with("te")
assert trie.words_with_prefix("te") == ["tea", "ten"]

assert trie.delete("in")
assert not trie.search("in")
assert trie.search("inn")
assert trie.starts_with("in")

assert trie.delete("inn")
assert not trie.starts_with("in")
~~~

### 10.2. Kiểm tra khóa là tiền tố của khóa khác

~~~python
trie = Trie()
trie.insert("car")
trie.insert("cart")

assert trie.search("car")
assert trie.search("cart")

trie.delete("car")
assert not trie.search("car")
assert trie.search("cart")

trie.insert("car")
trie.delete("cart")
assert trie.search("car")
assert not trie.search("cart")
~~~

## 11. Phân tích thời gian và bộ nhớ

Gọi:

- n là số khóa phân biệt.
- L là độ dài khóa đang được truy vấn.
- P là độ dài tiền tố.
- S là tổng số ký tự của tất cả khóa được lưu (tính cả phần tiền tố lặp).
- V là số nút trong cây con được duyệt khi liệt kê kết quả.

Với children là dictionary:

| Thao tác | Thời gian trung bình | Bộ nhớ phụ |
| --- | --- | --- |
| Insert một khóa dài L | O(L) | O(L) nút mới trong trường hợp không chia sẻ tiền tố |
| Search chính xác | O(L) | O(1) |
| Starts with | O(P) | O(1) |
| Delete | O(L) | O(L) cho đường đi |
| Tìm nút tiền tố | O(P) | O(1) |
| Liệt kê mọi khóa dưới tiền tố | O(P + V + tổng độ dài chuỗi kết quả) cộng chi phí sắp xếp cạnh | O(tổng độ dài chuỗi kết quả) cho kết quả, O(Lmax) cho đường đi/call stack và O(dmax) cho danh sách con đang sắp xếp |
| Đếm số khóa | O(1) nếu duy trì bộ đếm | O(1) |

### 11.1. Vì sao tìm kiếm không phụ thuộc trực tiếp vào n?

Hash map hoặc BST thường phải định vị khóa bằng cách xét khóa đầy đủ hoặc so sánh giữa các khóa. Trie đi theo từng ký tự của khóa cần tìm. Nếu mỗi ký tự có thể tra cạnh con trong O(1) trung bình, số bước tỷ lệ với L.

Vì thế, với chuỗi dài 12 ký tự, số bước tìm kiếm cơ bản xấp xỉ 12 cạnh, bất kể trie đang chứa vài chục hay vài triệu khóa (bỏ qua ảnh hưởng cache, cấp phát và độ lớn bảng children).

### 11.2. Bộ nhớ

Mỗi nút trie đại diện cho một tiền tố phân biệt. Nếu không nén đường đi, số nút tối đa là:

~~~text
1 + tổng độ dài của mọi khóa
~~~

Root là nút cộng thêm 1. Khi nhiều khóa chia sẻ tiền tố dài, trie tiết kiệm việc lưu lặp phần tiền tố; khi các khóa gần như không chia sẻ ký tự đầu, số nút có thể tiến gần tổng số ký tự.

Dictionary tại mỗi nút có overhead riêng. Với dữ liệu lớn, tổng bộ nhớ thực tế có thể cao hơn nhiều so với số ký tự thuần túy.

### 11.3. Nén trie

Nếu có nhiều chuỗi nút chỉ có đúng một con và không phải terminal, có thể gộp chuỗi cạnh thành một nhãn nhiều ký tự. Cấu trúc này thường gọi là **radix tree** hoặc compressed trie.

Ví dụ:

~~~text
Trie thường:
root → c → o → m → p → u → t → e → r

Compressed:
root → "computer"
~~~

Nén giúp giảm số nút và overhead con trỏ, nhưng thao tác phải so sánh chuỗi trên cạnh và xử lý trường hợp tiền tố kết thúc giữa một cạnh.

## 12. Unicode và chính sách chuẩn hóa khóa

Trie không tự quyết định hai chuỗi nào được xem là giống nhau. Ứng dụng cần quy định rõ:

- Có phân biệt chữ hoa/chữ thường không?
- Có phân biệt dấu không?
- Chuẩn hóa Unicode theo NFC hay NFKC?
- Một ký tự trong trie là code point, byte hay grapheme cluster?
- Thứ tự từ điển theo quy tắc nào?

### 12.1. Unicode có thể biểu diễn cùng văn bản bằng nhiều chuỗi code point

Ví dụ chữ é có thể được biểu diễn:

- Một code point dựng sẵn U+00E9.
- Chữ e U+0065 kết hợp dấu sắc U+0301.

Hai chuỗi có thể hiển thị giống nhau nhưng khác chuỗi code point. Nếu cần xem chúng là cùng khóa, hãy chuẩn hóa trước khi insert và trước khi search/delete.

~~~python
import unicodedata


def normalize_key(text):
    return unicodedata.normalize("NFC", text)
~~~

Mọi thao tác phải dùng cùng hàm chuẩn hóa:

~~~python
trie.insert(normalize_key("café"))
trie.search(normalize_key(user_query))
~~~

Không chuẩn hóa chỉ ở insert mà quên search, vì hai phía có thể tạo đường đi khác nhau.

### 12.2. Không phân biệt hoa thường

Nếu sản phẩm muốn tìm kiếm không phân biệt hoa thường:

~~~python
def normalize_key(text):
    return unicodedata.normalize("NFC", text).casefold()
~~~

casefold phù hợp cho so sánh không phân biệt hoa thường rộng hơn lower trong nhiều ngôn ngữ. Nhưng đây là quyết định nghiệp vụ: tên tài khoản, mã định danh và mật khẩu có thể cần phân biệt hoa thường.

### 12.3. Code point không phải ký tự người dùng nhìn thấy

Trong Python, lặp qua str duyệt các Unicode code point, không nhất thiết là grapheme cluster mà người dùng cảm nhận là một ký tự. Một emoji có thể gồm nhiều code point kết hợp.

Với autocomplete thông thường, code point thường đủ nếu hệ thống chuẩn hóa nhất quán. Nếu thao tác theo ký tự hiển thị, cần một lớp phân đoạn grapheme phù hợp.

## 13. Trie so với các cấu trúc chỉ mục khác

| Nhu cầu | Trie | Hash map | BST cân bằng | Mảng đã sắp xếp |
| --- | --- | --- | --- | --- |
| Tìm khóa chính xác | O(L) theo ký tự | O(L) để hash/so sánh chuỗi, trung bình | O(log n) lần so sánh, mỗi so sánh phụ thuộc độ dài tiền tố chung | O(log n) lần so sánh |
| Kiểm tra tiền tố | Tự nhiên, O(P) để tới nút | Không trực tiếp; thường phải duyệt khóa | Cần tìm biên và duyệt dải khóa | Có thể binary search biên rồi duyệt dải |
| Liệt kê khóa theo tiền tố | Duyệt cây con | Thường phải quét tất cả khóa | Có thể duyệt range theo thứ tự | Có thể duyệt đoạn liên tiếp |
| Thứ tự từ điển | Có nếu duyệt children có thứ tự | Không tự bảo đảm | Có | Có |
| Bộ nhớ | Có thể lớn do nhiều nút/map | Thường gọn hơn với khóa ít chia sẻ tiền tố | Cần node và liên kết | Lưu liên tục, locality tốt |
| Cập nhật | O(L) trung bình | O(L) trung bình | O(log n) lần so sánh | Chèn/xóa O(n) do dịch phần tử |

### 13.1. Khi nào nên chọn trie?

- Autocomplete hoặc gợi ý từ theo tiền tố.
- Từ điển, kiểm tra chính tả và tìm từ bắt đầu bằng chuỗi cho trước.
- Chỉ mục tên, đường dẫn hoặc mã có cấu trúc tiền tố.
- Tra cứu tiền tố bit trong định tuyến hoặc bảng phân loại địa chỉ.

### 13.2. Khi nào hash map phù hợp hơn?

Nếu ứng dụng chỉ hỏi “khóa đầy đủ này có tồn tại không?” và không cần tiền tố, hash map thường đơn giản, ít nút và tiết kiệm bộ nhớ hơn.

### 13.3. Khi nào mảng đã sắp xếp hoặc BST phù hợp hơn?

Nếu cần nhiều thao tác range query, predecessor/successor hoặc duyệt toàn bộ khóa theo thứ tự, cấu trúc có thứ tự có thể tự nhiên hơn. Trie vẫn làm được duyệt từ điển nhưng chi phí bộ nhớ và overhead nút có thể cao.

## 14. Ứng dụng: longest prefix match

Một số bài toán không chỉ hỏi có tiền tố hay không, mà cần tìm **tiền tố dài nhất của truy vấn cũng là một khóa đã lưu**.

Ví dụ bảng định tuyến có các tiền tố:

~~~text
10
101
10110
~~~

Với truy vấn 1011011, tiền tố dài nhất khớp là 10110.

Trong trie, ta đi theo ký tự từ đầu truy vấn và ghi nhớ vị trí terminal gần nhất:

~~~python
def longest_prefix_of(self, text):
    node = self.root
    best_length = 0 if node.is_end else None
    matched = 0

    for char in text:
        node = node.children.get(char)
        if node is None:
            break

        matched += 1
        if node.is_end:
            best_length = matched

    return None if best_length is None else text[:best_length]
~~~

Thời gian O(L) theo độ dài text. Kết quả None nghĩa là không có khóa nào là tiền tố của text; chuỗi rỗng có thể là kết quả nếu root terminal.

Trong định tuyến IP, trie thường lưu bit thay vì ký tự văn bản. Quy tắc chọn tiền tố dài nhất là cơ sở của longest-prefix matching.

## 15. Các ứng dụng thường gặp

### 15.1. Autocomplete

Khi người dùng gõ thêm ký tự, ứng dụng gọi words_with_prefix để tìm những từ bắt đầu bằng phần văn bản hiện tại. Giới hạn limit giúp chỉ trả một số gợi ý đầu tiên.

Nếu gợi ý cần xếp hạng theo độ phổ biến hoặc mức liên quan, mỗi terminal có thể lưu thêm payload như tần suất, điểm xếp hạng hoặc ID bản ghi. Trie chỉ cung cấp cấu trúc tiền tố; chính sách xếp hạng là phần riêng.

### 15.2. Từ điển và kiểm tra chính tả

Search kiểm tra một từ có nằm trong từ điển không. Starts_with hỗ trợ gợi ý phần đầu từ. Có thể bổ sung các cấu trúc hoặc thuật toán khác để tìm từ gần giống khi sai chính tả; trie cơ bản không tự giải quyết khoảng cách chỉnh sửa.

### 15.3. Chỉ mục đường dẫn

Các đường dẫn có chung thư mục đầu có thể chia sẻ phần tiền tố. Trie có thể tìm nhanh các đường dẫn nằm dưới một prefix như /users/ hoặc /images/.

Với đường dẫn, cần chuẩn hóa dấu phân cách, dấu chấm, phân biệt hoa thường và quy tắc bảo mật trước khi chèn hoặc tìm kiếm. Không nên coi mọi chuỗi có cùng tiền tố văn bản là cùng thư mục nếu thiếu ranh giới segment.

### 15.4. Định tuyến và tiền tố bit

Trie nhị phân có hai cạnh 0 và 1 ở mỗi nút. Nó có thể biểu diễn các tiền tố bit và hỗ trợ tìm tiền tố dài nhất, chẳng hạn trong bảng định tuyến.

## 16. Kiểm thử trie theo bất biến

Một bộ test nên kiểm tra cả việc tìm chính xác, tiền tố, chèn trùng, xóa và liệt kê.

### 16.1. Test cơ bản

~~~python
trie = Trie()
assert len(trie) == 0
assert not trie.starts_with("")

assert trie.insert("tea")
assert trie.insert("ten")
assert trie.insert("to")
assert not trie.insert("tea")

assert len(trie) == 3
assert trie.search("tea")
assert not trie.search("te")
assert trie.starts_with("te")
assert not trie.starts_with("tx")

assert trie.words_with_prefix("te") == ["tea", "ten"]
assert trie.words_with_prefix("te", limit=1) == ["tea"]
~~~

### 16.2. Test khóa rỗng và tiền tố

~~~python
trie = Trie()
trie.insert("")
trie.insert("a")
trie.insert("ab")

assert trie.search("")
assert trie.starts_with("")
assert trie.search("a")
assert trie.search("ab")
assert trie.words_with_prefix("") == ["", "a", "ab"]

trie.delete("")
assert not trie.search("")
assert trie.search("a")
assert trie.search("ab")
~~~

### 16.3. Test xóa không làm mất khóa khác

~~~python
trie = Trie()
for word in ("car", "cart", "cat", "dog"):
    trie.insert(word)

assert trie.delete("car")
assert not trie.search("car")
assert trie.search("cart")
assert trie.search("cat")
assert trie.search("dog")

assert trie.delete("cart")
assert trie.words_with_prefix("ca") == ["cat"]
assert not trie.delete("car")
~~~

### 16.4. Test Unicode sau chuẩn hóa

~~~python
trie = Trie()
trie.insert(normalize_key("café"))

assert trie.search(normalize_key("cafe\u0301"))
~~~

Test này giả định normalize_key dùng NFC như phần 12. Không có chuẩn hóa, hai cách mã hóa có thể đi theo các đường khác nhau.

### 16.5. Test longest prefix match

~~~python
trie = Trie()
for key in ("10", "101", "10110"):
    trie.insert(key)

assert trie.longest_prefix_of("1011011") == "10110"
assert trie.longest_prefix_of("111") is None
~~~

### 16.6. Đối chiếu với set

Với trie lưu khóa duy nhất, có thể dùng Python set làm mô hình tham chiếu trong kiểm thử:

~~~python
expected = set()
trie = Trie()

for word in ("ant", "ante", "bee", "ant", "bat"):
    added = trie.insert(word)
    assert added == (word not in expected)
    expected.add(word)

for word in ("ant", "ante", "bee", "bat", "bad"):
    assert trie.search(word) == (word in expected)

assert len(trie) == len(expected)
~~~

## 17. Những lỗi thường gặp

1. **Coi mọi nút có đường đi là một khóa:** phải kiểm tra is_end.
2. **Chỉ coi nút lá là khóa:** một nút terminal vẫn có thể có con vì một khóa có thể là tiền tố của khóa khác.
3. **Nhầm search với starts_with:** search cần terminal; starts_with chỉ cần đường đi.
4. **Không tái sử dụng tiền tố chung:** sẽ tạo các nhánh trùng và mất lợi ích của trie.
5. **Xóa cả nhánh khi xóa một khóa:** có thể làm mất những khóa dài hơn dùng chung tiền tố.
6. **Không cắt nút thừa sau delete:** dữ liệu vẫn đúng nhưng trie giữ bộ nhớ không cần thiết.
7. **Cho rằng kết quả dictionary tự có thứ tự từ điển:** cần duyệt children theo thứ tự rõ ràng.
8. **Bỏ qua chi phí tạo chuỗi kết quả:** autocomplete phải trả dữ liệu thực, chi phí xuất kết quả phụ thuộc tổng độ dài kết quả.
9. **Không chuẩn hóa Unicode nhất quán:** insert và search có thể nhìn cùng văn bản thành hai khóa khác nhau.
10. **Nhầm code point với grapheme cluster:** một ký tự hiển thị có thể gồm nhiều code point.
11. **Cho rằng trie luôn tiết kiệm bộ nhớ:** nhiều nút và dictionary nhỏ có overhead lớn.
12. **Dùng trie cho exact lookup mà không có truy vấn tiền tố:** hash map có thể đơn giản và gọn hơn.
13. **Quên quy tắc khóa trùng:** code mẫu lưu tập khóa; nếu cần nhiều bản ghi cùng khóa, terminal phải lưu count hoặc danh sách payload.
14. **Đệ quy quá sâu khi liệt kê:** khóa rất dài có thể vượt giới hạn recursion của Python; khi đó dùng DFS iterative.
15. **Nhầm trie với radix tree:** radix tree nén nhiều ký tự trên một cạnh, nên thuật toán phải xử lý khớp một phần nhãn cạnh.

## 18. Bài tập tự luyện

**Bài 1.** Trie là gì và vì sao còn được gọi là prefix tree?

**Bài 2.** Vì sao trie cần cờ terminal ở mỗi nút?

**Bài 3.** Nếu trie lưu tea và ten, search("te") và starts_with("te") trả kết quả gì?

**Bài 4.** Một nút vừa terminal vừa có con có hợp lệ không? Cho ví dụ.

**Bài 5.** Với khóa dài L, insert và search có thời gian bao nhiêu nếu mỗi cạnh tra cứu O(1) trung bình?

**Bài 6.** Tại sao xóa car không được xóa nhánh r nếu cart vẫn tồn tại?

**Bài 7.** Điều kiện nào cho phép cắt một nút sau khi xóa?

**Bài 8.** Vì sao children dạng dictionary phù hợp với bảng chữ cái lớn?

**Bài 9.** Khi nào mảng 26 con có thể tốt hơn dictionary?

**Bài 10.** Trie có tự bảo đảm liệt kê khóa theo thứ tự từ điển không?

**Bài 11.** Tổng số nút trie thường được chặn bởi đại lượng nào?

**Bài 12.** Vì sao autocomplete cần tính thêm chi phí duyệt cây con và tạo kết quả?

**Bài 13.** Hai cách mã hóa Unicode nhìn giống nhau có chắc là cùng khóa không?

**Bài 14.** Khi nào hash map phù hợp hơn trie?

**Bài 15.** Longest prefix match trả về gì nếu không có khóa nào là tiền tố của truy vấn?

**Bài 16.** Nếu ứng dụng cần nhiều bản ghi có cùng một khóa, cần thay đổi terminal như thế nào?

<details>
<summary>Gợi ý đáp án</summary>

1. Là cây biểu diễn các khóa theo từng ký tự; các khóa chung tiền tố dùng chung đường đi.
2. Một đường đi có thể chỉ là tiền tố, chưa chắc là khóa đã được chèn.
3. search("te") trả False nếu te chưa được chèn; starts_with("te") trả True.
4. Có. Với car và cart, nút r vừa kết thúc car vừa có cạnh t.
5. O(L) trung bình với dictionary children; O(L) với bảng chữ cái cố định và mảng con.
6. Vì r vẫn là tiền tố và là nút terminal hoặc tổ tiên của khóa cart; cắt nó sẽ làm mất cart.
7. Nút không terminal và không còn con.
8. Không phải cấp phát trước mọi ký tự trong một bảng lớn; chỉ lưu cạnh thực sự xuất hiện.
9. Khi bảng chữ cái nhỏ, cố định và muốn truy cập cạnh bằng chỉ số trực tiếp.
10. Không. Cần duyệt children theo thứ tự ký tự đã chọn.
11. 1 cộng tổng độ dài các khóa; chia sẻ tiền tố có thể làm số nút nhỏ hơn nhiều.
12. Vì phải thăm các nút dưới tiền tố và materialize các chuỗi kết quả; số kết quả và tổng độ dài của chúng là một phần chi phí đầu ra.
13. Không. Có thể khác chuỗi code point; chuẩn hóa Unicode nếu nghiệp vụ muốn coi chúng tương đương.
14. Khi chủ yếu cần exact lookup, không cần truy vấn tiền tố và muốn cấu trúc đơn giản, ít overhead nút.
15. None (hoặc một giá trị biểu diễn “không có kết quả” theo hợp đồng API).
16. Lưu count, danh sách payload hoặc nhiều bản ghi tại terminal thay vì chỉ một cờ is_end.

</details>

## Ghi nhớ

**Trie là cây các tiền tố của khóa.** Mỗi cạnh biểu diễn một ký tự; đường đi từ root tạo thành tiền tố; cờ **terminal/is_end** phân biệt tiền tố với khóa hoàn chỉnh. Nhờ chia sẻ đường đi chung, trie hỗ trợ tìm chính xác và truy vấn tiền tố theo độ dài chuỗi.

Với children truy cập O(1) trung bình, insert, search và delete một khóa dài L có thời gian O(L); starts_with một tiền tố dài P có thời gian O(P). Liệt kê autocomplete còn phụ thuộc số nút được duyệt, thứ tự cạnh và tổng độ dài kết quả. Trie rất phù hợp cho autocomplete, từ điển và longest-prefix matching; cần cân nhắc overhead bộ nhớ, chuẩn hóa Unicode và chính sách khóa trùng trước khi triển khai.
