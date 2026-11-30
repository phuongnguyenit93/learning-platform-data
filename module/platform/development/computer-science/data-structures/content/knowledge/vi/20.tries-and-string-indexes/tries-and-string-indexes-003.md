# Tìm, chèn và xóa một khóa trong trie

Khi lưu nhiều chuỗi có chung tiền tố, ta có thể tránh lặp lại phần ký tự giống nhau bằng **trie** (còn gọi là *prefix tree*). Mỗi đường đi từ gốc biểu diễn một tiền tố; một dấu đánh dấu tại nút cho biết tiền tố đó có phải là một khóa hoàn chỉnh đã được chèn hay không.

Trie thường được dùng cho từ điển, gợi ý khi nhập, tìm tất cả từ bắt đầu bằng một tiền tố và định tuyến theo chuỗi ký tự. Ba thao tác cơ bản là **chèn** một khóa, **tìm chính xác** một khóa và **xóa** một khóa. Điểm dễ nhầm nhất khi xóa là: bỏ một từ khỏi từ điển không có nghĩa phải xóa mọi nút trên đường đi, vì những nút đó có thể còn phục vụ các từ khác.

Bài học thuộc chương **Trie và chỉ mục chuỗi** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Học phần xây dựng nền tảng về mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; nhấn mạnh bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để lựa chọn cấu trúc phù hợp. Bài này tập trung vào **tìm, chèn và xóa một khóa trong trie**, gồm cấu trúc nút, dấu kết thúc từ, xử lý khóa là tiền tố của khóa khác, xóa và thu gọn đường đi, cài đặt Python và phân tích chi phí.

Sau bài học, bạn có thể:

- Giải thích một nút trie đại diện cho tiền tố nào.
- Phân biệt đường đi tồn tại với một khóa hoàn chỉnh được lưu.
- Chèn khóa bằng cách tạo các nút còn thiếu và đánh dấu nút kết thúc.
- Tìm chính xác một khóa và kiểm tra một tiền tố.
- Xóa khóa mà không làm mất các khóa khác có chung tiền tố.
- Thu hồi các nút không còn cần thiết từ dưới lên.
- Xử lý khóa rỗng, khóa trùng và khóa là tiền tố của khóa khác.
- Phân tích thời gian theo độ dài khóa và bộ nhớ theo số tiền tố phân biệt.

## 1. Trie lưu chuỗi như thế nào?

Trie là một cây có gốc. Mỗi cạnh mang một ký tự; đường đi từ gốc đến một nút tạo thành một chuỗi tiền tố.

Giả sử ta lưu các từ:

`to`, `tea`, `ten`, `in`, `inn`.

Một trie có thể được hình dung như sau:

```text
                 (root)
                 /   \
                t     i
               / \    |
              o*  e   n*
                 / \   |
                a*  n* n*

* = nút đánh dấu kết thúc một khóa
```

Ở đây:

- Đường `root -> t -> o` biểu diễn khóa `to`.
- Đường `root -> t -> e -> a` biểu diễn khóa `tea`.
- Đường `root -> t -> e -> n` biểu diễn khóa `ten`.
- Đường `root -> i -> n` biểu diễn khóa `in`.
- Đường `root -> i -> n -> n` biểu diễn khóa `inn`.

Các từ `tea` và `ten` dùng chung đường đi `t -> e`. Các từ `in` và `inn` dùng chung đường đi `i -> n`.

### 1.1. Nút không đồng nghĩa với khóa

Nút `t` biểu diễn tiền tố `t`, nhưng nếu từ điển chỉ chứa `to`, `tea`, `ten` thì `t` chưa chắc là một khóa hoàn chỉnh.

Tương tự, nút `te` là tiền tố của `tea` và `ten`, nhưng không phải khóa `te` trừ khi ta đã chèn chính chuỗi `te`.

Vì vậy mỗi nút cần một cờ như `is_word` hoặc `is_terminal`:

- `True`: đường từ gốc đến nút này là một khóa đã lưu.
- `False`: đường đi chỉ là tiền tố trung gian.

Không thể suy ra một từ đã được chèn chỉ bằng việc đường đi của nó tồn tại.

### 1.2. Bất biến của trie

Một trie hợp lệ cần giữ các điều kiện:

1. Gốc đại diện cho tiền tố rỗng.
2. Mỗi cạnh gắn với đúng một ký tự của bảng chữ cái mà ứng dụng chọn.
3. Đường đi từ gốc đến một nút xác định duy nhất tiền tố mà nút biểu diễn.
4. Nút kết thúc được đánh dấu riêng, không phụ thuộc vào việc nút có con hay không.
5. Mỗi khóa đã lưu tương ứng với đúng một nút được đánh dấu kết thúc.

Một nút kết thúc vẫn có thể có con. Ví dụ nếu lưu cả `in` và `inn`, nút `in` vừa kết thúc một khóa, vừa có con `n` để tạo khóa dài hơn.

## 2. Biểu diễn nút và bảng chữ cái

Một cách cài đặt phổ biến dùng:

- `children`: ánh xạ từ ký tự sang nút con.
- `is_word`: cờ cho biết nút có kết thúc một khóa hay không.

Ví dụ:

```python
class TrieNode:
    def __init__(self):
        self.children = {}
        self.is_word = False
```

`children` là dictionary nên mỗi nút chỉ lưu những ký tự thực sự xuất hiện tiếp theo. Đây là biểu diễn thưa (*sparse representation*).

### 2.1. Dictionary hay mảng con?

Giả sử bảng chữ cái có kích thước `Σ`:

| Biểu diễn `children` | Ưu điểm | Đánh đổi |
| --- | --- | --- |
| Dictionary/map | Chỉ lưu nhánh tồn tại; hợp với bảng chữ cái lớn hoặc thưa | Có overhead cho hash table, entry và đối tượng |
| Mảng có `Σ` ô | Truy cập con theo ký tự trực tiếp; không cần băm | Mỗi nút phải dành chỗ cho mọi ký tự, kể cả nhánh không tồn tại |
| Danh sách cạnh có thứ tự | Có thể tiết kiệm khi số con rất ít | Tìm cạnh có thể tốn `O(degree)` nếu duyệt tuần tự |

Nếu dùng dictionary, thao tác tra một cạnh thường có chi phí `O(1)` trung bình. Nếu dùng mảng theo bảng chữ cái cố định, truy cập con cũng là `O(1)`, nhưng bộ nhớ mỗi nút là `O(Σ)`.

### 2.2. Chọn đơn vị ký tự

Trie có thể lưu theo:

- Byte, phù hợp khi khóa được định nghĩa là chuỗi byte.
- Code point Unicode, phù hợp khi muốn đi qua từng ký tự Unicode trong chuỗi.
- Token, từ hoặc thành phần ngôn ngữ, nếu bài toán không làm việc ở mức ký tự.

Trong Python, vòng lặp `for char in word` đi qua các code point của chuỗi `str`. Một ký tự người dùng nhìn thấy có thể gồm nhiều code point (ví dụ chữ cái kèm dấu kết hợp), nên nếu ứng dụng cần so khớp theo ký tự hiển thị, phải chuẩn hóa hoặc phân đoạn grapheme trước khi đưa vào trie.

### 2.3. Chuẩn hóa chuỗi

Hai chuỗi có thể nhìn giống nhau nhưng có biểu diễn Unicode khác nhau. Ví dụ chữ `é` có thể được mã hóa thành một code point dựng sẵn hoặc thành `e` cộng dấu kết hợp.

Trie so sánh chính xác các đơn vị mà ứng dụng đưa vào. Nếu muốn tìm kiếm không phân biệt dạng Unicode hoặc không phân biệt hoa/thường, hãy chuẩn hóa nhất quán trước **cả chèn, tìm và xóa**. Chẳng hạn có thể dùng Unicode NFC và `casefold()` tùy yêu cầu sản phẩm.

Không chuẩn hóa chỉ ở thao tác tìm kiếm: nếu chèn và xóa dùng một dạng nhưng tìm dùng dạng khác, các đường đi có thể không khớp.

## 3. Chèn một khóa

Để chèn chuỗi `word`:

1. Bắt đầu từ gốc.
2. Đọc từng ký tự từ trái sang phải.
3. Nếu cạnh mang ký tự đó chưa tồn tại, tạo nút con.
4. Đi xuống nút con.
5. Sau ký tự cuối cùng, đánh dấu nút hiện tại là kết thúc khóa.

Ví dụ chèn `tea` vào trie đang có `to`:

```text
Trước:

        (root)
           |
           t
           |
           o*

Chèn t: cạnh t đã có, đi xuống.
Chèn e: tạo nút e.
Chèn a: tạo nút a.
Đánh dấu a là kết thúc:

        (root)
           |
           t
          / \
         o*  e
             |
             a*
```

Không tạo lại nút `t`, vì tiền tố đó đã tồn tại. Trie chia sẻ các tiền tố chung giữa nhiều khóa.

### 3.1. Chèn khóa trùng

Nếu chèn lại một khóa đã tồn tại:

- Đường đi đã có.
- Nút cuối đã có `is_word=True`.
- Không cần tạo nút mới hoặc thay đổi cấu trúc.

Nếu API cần biết khóa có mới hay không, `insert` có thể trả về:

- `True` nếu trước đó khóa chưa tồn tại.
- `False` nếu khóa đã tồn tại.

Nếu trie lưu số lần xuất hiện thay vì tập khóa duy nhất, thay cờ boolean bằng bộ đếm hoặc danh sách giá trị; đó là một hợp đồng dữ liệu khác.

### 3.2. Khóa rỗng

Chuỗi rỗng `""` không có ký tự. Đường đi của nó chỉ là gốc. Nếu ứng dụng cho phép lưu khóa rỗng, chèn khóa này bằng cách đánh dấu `root.is_word=True`.

Nếu không muốn cho phép khóa rỗng, hãy từ chối nó rõ ràng tại API. Đừng vô tình xử lý khác nhau giữa `insert("")`, `search("")` và `delete("")`.

## 4. Tìm kiếm chính xác một khóa

Để tìm `word`:

1. Bắt đầu từ gốc.
2. Với từng ký tự, đi theo cạnh tương ứng.
3. Nếu thiếu cạnh ở bất kỳ bước nào, trả về `False`.
4. Sau ký tự cuối, trả về giá trị `is_word` của nút hiện tại.

Bước cuối rất quan trọng. Đường đi tồn tại chỉ chứng minh chuỗi là tiền tố của một khóa nào đó; nó không chứng minh chuỗi đã được chèn.

Ví dụ nếu trie chứa `tea` và `ten`:

- `search("te")` trả về `False` nếu chưa chèn `te`.
- `starts_with("te")` trả về `True`.
- `search("tea")` trả về `True`.

### 4.1. Tìm tiền tố

`starts_with(prefix)` chỉ cần xác nhận đường đi của `prefix` tồn tại. Không cần nút cuối có `is_word=True`.

Nếu tiền tố rỗng, đường đi luôn ở gốc; theo quy ước thông dụng, `starts_with("")` trả về `True`.

| Truy vấn | Điều kiện thành công |
| --- | --- |
| `search(word)` | Đi hết chuỗi và nút cuối được đánh dấu kết thúc |
| `starts_with(prefix)` | Đi hết tiền tố; không yêu cầu nút cuối là kết thúc khóa |

## 5. Xóa một khóa: bỏ dấu trước, thu gọn sau

Xóa là thao tác dễ làm hỏng trie nếu ta xóa tất cả nút trên đường đi một cách máy móc.

Nguyên tắc:

1. Tìm đường đi của khóa.
2. Nếu đường không tồn tại hoặc nút cuối không được đánh dấu kết thúc, trả về `False`.
3. Bỏ dấu kết thúc tại nút cuối.
4. Đi ngược từ dưới lên, xóa nút con khi nó không kết thúc khóa nào và không còn con.
5. Dừng ngay khi gặp nút còn được dùng bởi khóa khác.

### 5.1. Xóa từ không phải tiền tố của từ khác

Trie có `to`, `tea`, `ten`. Xóa `to`:

```text
Trước:

              root
                |
                t
              /   \
             o*    e
                  / \
                 a*  n*

Bỏ dấu kết thúc tại o.
o không có con và không kết thúc khóa nào -> xóa o.

Sau:

              root
                |
                t
                |
                e
               / \
              a*  n*
```

Nút `t` không bị xóa vì vẫn dẫn đến `tea` và `ten`.

### 5.2. Xóa khóa là tiền tố của khóa khác

Giả sử trie chứa cả `in` và `inn`:

```text
root
 |
 i
 |
 n*       <- khóa "in"
 |
 n*       <- khóa "inn"
```

Khi xóa `in`, chỉ bỏ cờ kết thúc tại nút `n` thứ nhất. Không xóa nút đó vì nó vẫn có con `n` để tạo khóa `inn`:

```text
root
 |
 i
 |
 n        <- không còn là khóa
 |
 n*       <- khóa "inn" vẫn tồn tại
```

Ngược lại, nếu xóa `inn`, nút cuối cùng có thể bị thu hồi; nhưng nút `in` phải được giữ lại vì nó vẫn là một khóa.

### 5.3. Xóa khóa không tồn tại

Có hai trường hợp:

- Một ký tự trên đường đi không có cạnh tương ứng.
- Đường đi tồn tại nhưng nút cuối `is_word=False` (chuỗi chỉ là tiền tố).

Cả hai đều trả về `False` và không thay đổi trie.

## 6. Cài đặt Python đầy đủ

Ví dụ sau lưu một tập chuỗi duy nhất. `insert` và `delete` trả về boolean để cho biết tập khóa có thực sự thay đổi hay không.

```python
class TrieNode:
    __slots__ = ("children", "is_word")

    def __init__(self):
        self.children: dict[str, TrieNode] = {}
        self.is_word = False


class Trie:
    def __init__(self):
        self.root = TrieNode()

    def insert(self, word: str) -> bool:
        node = self.root

        for char in word:
            child = node.children.get(char)
            if child is None:
                child = TrieNode()
                node.children[char] = child
            node = child

        # Đánh dấu khóa, kể cả khi word là chuỗi rỗng.
        if node.is_word:
            return False

        node.is_word = True
        return True

    def search(self, word: str) -> bool:
        node = self.root

        for char in word:
            node = node.children.get(char)
            if node is None:
                return False

        return node.is_word

    def starts_with(self, prefix: str) -> bool:
        node = self.root

        for char in prefix:
            node = node.children.get(char)
            if node is None:
                return False

        return True

    def delete(self, word: str) -> bool:
        node = self.root
        path: list[tuple[TrieNode, str, TrieNode]] = []

        # Lưu cha, ký tự cạnh và nút con để có thể đi ngược lên.
        for char in word:
            child = node.children.get(char)
            if child is None:
                return False

            path.append((node, char, child))
            node = child

        # Đường đi có thể chỉ là tiền tố, không phải khóa đã lưu.
        if not node.is_word:
            return False

        # Xóa khóa bằng cách bỏ dấu kết thúc.
        node.is_word = False

        # Thu hồi các nút thừa từ dưới lên.
        for parent, char, child in reversed(path):
            if child.is_word or child.children:
                break
            del parent.children[char]

        # Không bao giờ xóa gốc; path rỗng khi word == "".
        return True


trie = Trie()
assert trie.insert("tea")
assert trie.insert("ten")
assert trie.insert("to")
assert trie.insert("in")
assert trie.insert("inn")

assert trie.search("tea")
assert not trie.search("te")
assert trie.starts_with("te")
assert trie.starts_with("")

# Chèn trùng không tạo một khóa mới.
assert not trie.insert("tea")

# Xóa khóa là tiền tố, khóa dài hơn vẫn còn.
assert trie.delete("in")
assert not trie.search("in")
assert trie.search("inn")

# Xóa một nhánh không làm mất nhánh dùng chung tiền tố.
assert trie.delete("tea")
assert not trie.search("tea")
assert trie.search("ten")
assert trie.search("to")

# Đường đi còn nhưng không phải khóa thì không xóa được.
assert not trie.delete("t")

# Khóa rỗng được lưu tại gốc.
assert trie.insert("")
assert trie.search("")
assert trie.delete("")
assert not trie.search("")
```

### 6.1. Vì sao dùng `path` khi xóa?

Trie node chỉ giữ các cạnh đi xuống. Khi đã đến cuối từ, ta cần quay ngược để xem nút nào trở nên thừa. Danh sách `path` lưu các bộ ba:

`(parent, char, child)`.

Đi ngược danh sách:

- Nếu `child.is_word=True`, phải giữ nút.
- Nếu `child.children` không rỗng, phải giữ nút.
- Chỉ khi cả hai điều kiện đều sai mới xóa `parent.children[char]`.

Khi gặp nút cần giữ, có thể dừng vì mọi nút phía trên vẫn đang dẫn đến nút đó và do vậy vẫn còn được sử dụng.

### 6.2. Tại sao không xóa gốc?

Gốc đại diện cho tiền tố rỗng và là điểm bắt đầu của mọi khóa. Ngay cả khi trie không còn khóa nào, giữ một gốc rỗng giúp các thao tác sau luôn có cùng điểm bắt đầu.

Nếu hỗ trợ khóa rỗng, chỉ cờ `root.is_word` thay đổi khi chèn/xóa khóa này. Danh sách `path` rỗng nên vòng thu gọn không đụng đến gốc.

## 7. Phân tích độ phức tạp

Gọi `L` là độ dài khóa đang thao tác, tính theo đơn vị ký tự mà trie sử dụng. Với dictionary con có thời gian tra cứu `O(1)` trung bình:

| Thao tác | Thời gian trung bình |
| --- | --- |
| `insert(word)` | `O(L)` |
| `search(word)` | `O(L)` |
| `starts_with(prefix)` | `O(L)` |
| `delete(word)` | `O(L)` |

Mỗi thao tác đi qua tối đa một cạnh cho mỗi ký tự. Khi xóa, tạo path và thu gọn path đều chỉ đi qua tối đa `L` nút, nên tổng vẫn là `O(L)`.

### 7.1. Trường hợp xấu và giả định

Các cận trên giả định thao tác dictionary có chi phí `O(1)` trung bình. Nếu dùng cấu trúc con khác:

- Mảng theo bảng chữ cái cố định: tra con `O(1)`, nhưng mỗi nút có thể tốn `O(Σ)` ô nhớ.
- Danh sách cạnh duyệt tuần tự: mỗi bước tốn `O(degree)`; tổng chi phí phụ thuộc số con trên đường đi.
- Cây tìm kiếm cân bằng cho các cạnh: mỗi bước có thể tốn `O(log degree)`.

Độ phức tạp thực tế còn phụ thuộc vào chi phí băm ký tự/chuỗi, cấp phát nút và cách biểu diễn Unicode.

### 7.2. Bộ nhớ

Gọi `P` là số tiền tố phân biệt của các khóa đã chèn, tính cả tiền tố rỗng. Trie cần:

- `O(P)` nút.
- Một cạnh cho mỗi nút khác gốc.
- Một bảng `children` và cờ kết thúc cho mỗi nút.

Nếu tổng độ dài các khóa là `S`, ta có `P <= S+1`, nên cận trên bộ nhớ là `O(S)` nút trong trie không nén. Các khóa có chung tiền tố giúp chia sẻ nút và tiết kiệm phần ký tự lặp.

Trong Python, dictionary và mỗi đối tượng nút có overhead đáng kể. Trie có thể dùng nhiều bộ nhớ hơn hash set cho tập từ nhỏ, dù có lợi thế truy vấn tiền tố.

### 7.3. So sánh với hash set

| Nhu cầu | Trie | Hash set |
| --- | --- | --- |
| Tìm chính xác khóa | `O(L)` trung bình | `O(L)` để băm/so sánh chuỗi, trung bình |
| Kiểm tra tiền tố | `O(L)` | Thường phải duyệt các khóa hoặc dùng cấu trúc phụ |
| Liệt kê từ có tiền tố chung | Tự nhiên: đi đến nút tiền tố rồi DFS | Không tự nhiên |
| Chia sẻ tiền tố | Có | Không chia sẻ cấu trúc tiền tố một cách tường minh |
| Bộ nhớ | Nhiều nút/map con; phụ thuộc số tiền tố | Thường ít cấu trúc nút hơn, tùy runtime |

Nếu chỉ cần kiểm tra membership của chuỗi và không cần truy vấn tiền tố, hash set thường đơn giản hơn. Nếu cần autocomplete, prefix search hoặc tìm chuỗi theo từng ký tự, trie phù hợp hơn.

## 8. Liệt kê khóa bắt đầu bằng một tiền tố

Sau khi đi đến nút biểu diễn `prefix`, có thể duyệt DFS các nhánh bên dưới để liệt kê mọi khóa có tiền tố đó.

Ví dụ nếu tiền tố là `te`, trie chỉ cần đi hai cạnh `t`, `e`, sau đó duyệt các hậu tố `a`, `n` để tìm `tea`, `ten`.

Quy trình:

1. Đi theo tiền tố; nếu thiếu cạnh thì kết quả rỗng.
2. Lưu nút cuối tiền tố và chuỗi tiền tố hiện tại.
3. Nếu nút là kết thúc từ, đưa tiền tố vào kết quả.
4. Duyệt từng con, nối ký tự cạnh vào chuỗi hiện tại.

Nếu có `K` khóa kết quả với tổng độ dài đầu ra `R`, việc tạo toàn bộ chuỗi kết quả cần ít nhất `Ω(R)` thời gian để xuất dữ liệu. Thời gian duyệt còn phụ thuộc số nút được thăm dưới tiền tố.

Thứ tự kết quả không được bảo đảm nếu `children` là dictionary không được yêu cầu sắp xếp. Nếu cần thứ tự từ điển, duyệt ký tự con theo thứ tự tăng dần hoặc dùng cấu trúc con có thứ tự.

## 9. Những biến thể giúp giảm bộ nhớ

Trie cơ bản tạo một nút cho mỗi tiền tố. Với các khóa dài và ít tiền tố chung, số nút có thể gần tổng số ký tự của tất cả khóa.

### 9.1. Radix tree / compressed trie

Radix tree gộp một đường đi chỉ có một con và không kết thúc khóa thành một cạnh mang nhiều ký tự. Ví dụ đường `c -> o -> m -> p` có thể được nén thành cạnh `comp`.

Ưu điểm:

- Giảm số nút và con trỏ.
- Giảm overhead đối tượng.
- Có thể cải thiện locality trong một số workload.

Đổi lại, thao tác tìm/chèn/xóa phải so khớp chuỗi nhãn cạnh và có thể tách một cạnh khi chèn khóa mới.

### 9.2. Ternary Search Trie

Ternary search trie dùng ba liên kết cho ký tự tại một vị trí: nhỏ hơn, bằng và lớn hơn. Nó kết hợp cách duyệt ký tự của trie với phép so sánh kiểu BST.

Biểu diễn này có thể giảm số nhánh phải cấp phát khi bảng chữ cái lớn nhưng mỗi nút chỉ có ít lựa chọn. Đổi lại, tìm kiếm có thể đi qua nhiều nút so sánh hơn.

### 9.3. Trie tĩnh và chỉ mục chuỗi

Nếu từ điển không thay đổi sau khi xây dựng, có thể dùng cấu trúc tĩnh như:

- Trie nén.
- Double-array trie.
- Minimal acyclic deterministic finite automaton (DAWG/FST) để chia sẻ cả hậu tố/trạng thái tương đương.

Các cấu trúc này có thể tiết kiệm bộ nhớ hoặc tăng tốc truy vấn, nhưng cập nhật động thường phức tạp hơn trie cơ bản.

## 10. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách tránh |
| --- | --- | --- |
| Coi mọi nút có đường đi là một từ | Truy vấn tiền tố bị nhầm thành tìm thấy khóa | Dùng cờ `is_word` riêng |
| Chỉ đánh dấu nút lá là kết thúc | Không lưu đúng từ cũng là tiền tố của từ khác | Nút kết thúc có thể đồng thời có con |
| Xóa toàn bộ đường đi khi xóa một từ | Làm mất các từ chung tiền tố | Bỏ cờ kết thúc rồi prune từ dưới lên |
| Không prune nút thừa | Trie giữ nhiều nhánh không còn khóa nào | Xóa nút không terminal và không có con |
| Prune cả nút đang kết thúc khóa khác | Làm mất khóa ngắn hơn | Dừng khi `is_word=True` |
| Chỉ kiểm tra đường đi khi search | `te` có thể bị báo tồn tại dù chỉ là tiền tố | Kiểm tra `is_word` ở cuối |
| Không kiểm tra `is_word` khi delete | Có thể báo xóa thành công một tiền tố chưa được lưu | Chỉ xóa khi nút cuối đang terminal |
| Không định nghĩa xử lý chuỗi rỗng | Root có trạng thái không nhất quán | Chọn rõ có cho phép khóa rỗng hay không |
| Chuẩn hóa khác nhau giữa insert/search/delete | Chuỗi nhìn giống nhau nhưng đi theo nhánh khác | Chuẩn hóa nhất quán tại biên API |
| Dùng mảng con đầy đủ cho bảng chữ cái quá lớn | Tốn bộ nhớ ở các nhánh không dùng | Cân nhắc dictionary hoặc cấu trúc thưa |
| Cho rằng trie luôn tiết kiệm bộ nhớ hơn hash set | Overhead nút và map có thể lớn | Đo theo số tiền tố và kích thước dữ liệu |

## 11. Bài tập vận dụng

**Bài 1 — Nút và khóa.** Trie chứa `car` và `cart`. Nút biểu diễn tiền tố `car` có phải là nút kết thúc không? Nó có thể có con không?

**Bài 2 — Tìm chính xác.** Trie chứa `tea` và `ten`, nhưng không chứa `te`. Kết quả của `search("te")` và `starts_with("te")` là gì?

**Bài 3 — Chèn.** Trie đang chứa `to`. Mô tả các nút cần tạo khi chèn `tea`. Nút nào được tái sử dụng?

**Bài 4 — Xóa tiền tố.** Trie chứa `in` và `inn`. Khi xóa `in`, nút nào bị bỏ dấu kết thúc? Nút nào phải được giữ?

**Bài 5 — Thu gọn.** Trie chứa `tea`, `ten`, `to`. Xóa `tea`. Những nút nào có thể bị xóa và vì sao nút `t`, `e` phải được giữ?

**Bài 6 — Khóa rỗng.** Nếu trie cho phép khóa rỗng, trạng thái nào của gốc biểu diễn việc khóa này đã được chèn?

**Bài 7 — Độ phức tạp.** Một khóa dài `L` được chèn vào trie dùng dictionary con. Vì sao insert là `O(L)` trung bình? Delete có cần đi qua đường nhiều hơn `L` không?

**Bài 8 — Bộ nhớ.** Vì sao trie chia sẻ tiền tố có thể dùng ít nút hơn việc tạo một cây riêng cho từng chuỗi? Số nút phụ thuộc đại lượng nào?

**Bài 9 — Unicode.** Vì sao hai chuỗi nhìn giống nhau vẫn có thể đi theo hai đường khác nhau trong trie? Ứng dụng cần làm gì nếu muốn coi chúng tương đương?

**Bài 10 — Chọn cấu trúc.** Một ứng dụng chỉ cần kiểm tra một từ có tồn tại trong tập từ hay không, không cần prefix search. Khi nào hash set có thể phù hợp hơn trie?

**Bài 11 — Lỗi xóa.** Một hàm delete xóa nút cuối và mọi nút cha cho đến gốc mà không kiểm tra con khác hoặc cờ terminal. Hãy nêu một ví dụ làm hàm này xóa nhầm khóa.

**Bài 12 — Biến thể.** Khi trie có rất nhiều nút chỉ có một con, cấu trúc nào có thể giảm số nút? Đổi lại thao tác cập nhật phải xử lý gì?

<details>
<summary>Gợi ý đáp án</summary>

1. Có, nếu `car` đã được chèn thì nút `car` có `is_word=True`; nó vẫn có con `t` để tạo `cart`.
2. `search("te")` là `False`; `starts_with("te")` là `True`.
3. Tái sử dụng nút `t`; tạo nút `e` và `a`; đánh dấu nút `a` kết thúc.
4. Bỏ `is_word` ở nút `in`; giữ nút đó vì còn con `n` tạo `inn`.
5. Nút `a` và cạnh đi vào nó có thể bị xóa. Nút `t` và `e` phải giữ vì vẫn dẫn đến `ten`; nhánh `o` cũng giữ vì `to` còn tồn tại.
6. Đặt `root.is_word=True`; gốc đại diện cho chuỗi rỗng.
7. Mỗi ký tự cần một lần tra cạnh dictionary trung bình `O(1)`, tổng `L` bước. Delete đi xuống tối đa `L` bước và đi ngược tối đa `L` bước, vẫn `O(L)`.
8. Những tiền tố chung dùng chung nút. Số nút là số tiền tố phân biệt `P`, không vượt tổng số ký tự cộng gốc.
9. Unicode có thể biểu diễn cùng ký tự hiển thị bằng nhiều chuỗi code point. Chuẩn hóa nhất quán (ví dụ NFC) trước insert, search và delete.
10. Hash set thường đơn giản và ít overhead cấu trúc hơn khi chỉ cần membership chính xác; trie có lợi thế khi cần truy vấn tiền tố.
11. Xóa `tea` trong trie có `tea` và `ten`: nếu xóa cả nút `t` hoặc `e`, khóa `ten` bị mất.
12. Radix tree/compressed trie gộp đường một con thành nhãn cạnh nhiều ký tự. Khi chèn, có thể phải tách nhãn cạnh tại điểm chung; khi xóa, có thể gộp lại các cạnh.

</details>

## 12. Ghi nhớ

**Trie phân biệt đường đi của tiền tố với khóa hoàn chỉnh bằng một dấu kết thúc riêng.** Chèn đi theo từng ký tự, tạo cạnh còn thiếu và đánh dấu nút cuối. Tìm chính xác phải kiểm tra cả đường đi lẫn cờ kết thúc; tìm tiền tố chỉ cần đường đi tồn tại.

Khi xóa, bỏ dấu kết thúc trước rồi đi ngược từ dưới lên, chỉ thu hồi nút không còn là khóa và không còn con. Cách này giữ nguyên các khóa có chung tiền tố, kể cả khi một khóa là tiền tố của khóa khác. Với dictionary con, insert, search, starts-with và delete đều có thời gian trung bình `O(L)` theo độ dài khóa; bộ nhớ phụ thuộc số tiền tố phân biệt. Nếu chỉ cần membership chính xác, hash set có thể đơn giản hơn; nếu cần prefix search, trie thể hiện cấu trúc tiền tố trực tiếp.
