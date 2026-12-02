# Nút kết thúc khóa và sự khác biệt giữa tiền tố với khóa hoàn chỉnh

## 1. Một đường đi trong Trie chưa chắc là một khóa

Giả sử từ điển lưu các từ **car**, **cart**, **care** và **cat**. Khi chèn các từ này vào **Trie** (cây tiền tố), nhiều từ dùng chung các ký tự đầu:

~~~text
(root)
  |
  c
  |
  a
 / \
r*  t*
/ \
t* e*

* = nút kết thúc một khóa
~~~

Đường đi **c → a** tồn tại vì nó là tiền tố của nhiều từ, nhưng **ca** chưa chắc là một từ đã được lưu. Đường đi **c → a → r** vừa là tiền tố của **cart/care**, vừa có thể là một khóa hoàn chỉnh **car**. Nút ở cuối đường đi cần lưu thêm thông tin để phân biệt hai trường hợp.

Thông tin đó thường là một cờ boolean như **is_end**, **is_terminal** hoặc **end-of-word marker**:

- **is_end = True:** chuỗi kết thúc tại nút này là một khóa đã được chèn.
- **is_end = False:** đường đi tới nút chỉ là tiền tố hoặc nút trung gian; chưa khẳng định nó là khóa hoàn chỉnh.

Đây là ý chính của bài: **có đường đi tương ứng với một chuỗi không đồng nghĩa chuỗi đó đã được lưu như một khóa**.

Trong module **COMPUTER_SCIENCE_DATA_STRUCTURES**, người học xây dựng nền tảng qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; trọng tâm là bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để lựa chọn cấu trúc phù hợp. Bài thuộc chương **Trie và chỉ mục chuỗi** này tập trung vào nút kết thúc khóa, cách phân biệt truy vấn khóa đầy đủ với truy vấn tiền tố, và các thao tác phải giữ đúng thông tin đó.

Sau bài học, bạn có thể:

1. Mô tả cách Trie biểu diễn chuỗi bằng đường đi qua các ký tự.
2. Giải thích vai trò của terminal marker.
3. Phân biệt search(key) với starts_with(prefix).
4. Nhận diện một nút vừa là khóa hoàn chỉnh vừa là tiền tố của khóa dài hơn.
5. Cài đặt insert, search, prefix query, liệt kê gợi ý và delete.
6. Phân tích chi phí theo độ dài chuỗi và số nút được duyệt.
7. Xử lý chuỗi rỗng, ký tự Unicode và quy tắc chuẩn hóa.

## 2. Trie lưu chuỗi như thế nào?

Trie là một cây trong đó mỗi cạnh thường đại diện cho một ký tự hoặc một đơn vị ký hiệu. Một chuỗi được biểu diễn bằng đường đi từ root qua lần lượt các ký tự của chuỗi.

Ví dụ, với các khóa:

~~~text
to
tea
ten
in
inn
~~~

Một Trie có thể có dạng:

~~~text
(root)
├── t
│   ├── o*       ("to")
│   └── e
│       ├── a*   ("tea")
│       └── n*   ("ten")
└── i
    └── n*       ("in")
        └── n*   ("inn")
~~~

Sơ đồ chỉ minh họa ý tưởng chia sẻ tiền tố; một nút có thể có nhiều cạnh con và mỗi cạnh mang nhãn ký tự. Dấu * cho biết chuỗi kết thúc tại nút đó.

### 2.1. Mỗi ký tự đi theo một cạnh

Với chuỗi **ten**:

1. Bắt đầu ở root.
2. Đi theo cạnh **t**.
3. Từ nút t, đi theo cạnh **e**.
4. Từ nút te, đi theo cạnh **n**.
5. Kiểm tra terminal marker tại nút cuối.

Nếu nút cuối có is_end=True, **ten** là khóa đã lưu. Nếu không, chuỗi đó mới chỉ có đường đi.

### 2.2. Các từ chia sẻ tiền tố

Với **tea** và **ten**, đường đi **t → e** được chia sẻ. Trie không cần tạo hai bản sao riêng của các nút t và te.

Với **car**, **cart** và **care**, đường đi **c → a → r** cũng được chia sẻ. Nút r đánh dấu **car** là khóa, đồng thời có các con t và e để biểu diễn những khóa dài hơn.

## 3. Tiền tố và khóa hoàn chỉnh là hai khái niệm khác nhau

Một chuỗi p là **tiền tố** của chuỗi s nếu s bắt đầu bằng p. Tiền tố có thể bằng toàn bộ chuỗi hoặc ngắn hơn chuỗi.

Ví dụ với khóa **cart**:

| Chuỗi | Là tiền tố của cart? | Là khóa hoàn chỉnh nếu chỉ lưu cart? |
| --- | --- | --- |
| Chuỗi rỗng "" | Có | Không, trừ khi chèn riêng khóa rỗng |
| c | Có | Không |
| ca | Có | Không |
| car | Có | Không |
| cart | Có | **Có** |
| cars | Không | Không |

Điểm quan trọng: **car** là tiền tố của **cart**, nhưng trong ví dụ chỉ lưu **cart**, **car** không phải khóa hoàn chỉnh.

### 3.1. Một chuỗi có thể vừa là khóa vừa là tiền tố

Nếu từ điển lưu cả **car** và **cart**:

- **car** là khóa hoàn chỉnh vì nút r có terminal marker.
- **car** cũng là tiền tố của **cart** vì nút r có con t.
- **cart** là khóa hoàn chỉnh tại nút t.

Vì vậy, terminal marker không có nghĩa nút đó phải là lá. Một nút có thể **đánh dấu kết thúc khóa và vẫn có các nút con**.

~~~text
root
 |
 c
 |
 a
 |
 r*       <- "car" là khóa
 |
 t*       <- "cart" là khóa
~~~

### 3.2. Tiền tố không nhất thiết là khóa

Nếu chỉ lưu **application**, các chuỗi **a**, **ap**, **app**, **appli** đều có đường đi trong Trie. Nhưng không chuỗi nào trong số đó là khóa hoàn chỉnh, trừ khi được chèn riêng.

Do đó không thể triển khai search("app") bằng cách chỉ kiểm tra rằng đã đi hết các ký tự app. Phải kiểm tra terminal marker tại nút cuối.

## 4. Terminal marker: bất biến quyết định kết quả tìm kiếm

Mỗi nút Trie thường có:

- **children:** ánh xạ ký tự sang nút con.
- **is_end:** cờ cho biết có khóa kết thúc tại nút này.

Một nút có thể có bốn trạng thái:

| Có nút con? | is_end | Ý nghĩa |
| --- | --- | --- |
| Không | False | Nút không đại diện khóa nào; thường không nên tồn tại sau khi dọn Trie |
| Không | True | Lá và là khóa hoàn chỉnh |
| Có | False | Tiền tố của khóa dài hơn, chưa phải khóa |
| Có | True | Vừa là khóa hoàn chỉnh, vừa là tiền tố của khóa dài hơn |

Hai trạng thái cuối là lý do cần terminal marker riêng. Số lượng nút con không thể thay thế cờ này.

### 4.1. Nếu bỏ terminal marker thì sai ở đâu?

Giả sử Trie chỉ lưu **cart**. Khi tìm **car**, đường đi c, a, r đều tồn tại. Nếu hàm search trả True ngay khi đi hết chuỗi, nó sẽ báo **car** có trong từ điển dù chưa từng được chèn.

~~~text
Chỉ lưu "cart":

root - c - a - r - t*

Đường "car" tồn tại
Nhưng nút r chưa đánh dấu kết thúc
=> search("car") phải trả False
~~~

Terminal marker lưu thông tin mà cấu trúc cạnh không thể tự suy ra.

## 5. Hai API khác nhau: search và starts_with

Một Trie thường cung cấp ít nhất hai loại truy vấn:

### 5.1. search(key) — tìm khóa hoàn chỉnh

Trả True khi:

1. Tồn tại đường đi qua toàn bộ ký tự của key.
2. Nút cuối có is_end=True.

Nếu chỉ có đường đi nhưng is_end=False, kết quả là False.

### 5.2. starts_with(prefix) — kiểm tra tiền tố

Trả True khi tồn tại đường đi qua toàn bộ ký tự prefix. Không cần nút cuối là terminal.

Nếu Trie lưu **cart**:

- search("car") → False.
- starts_with("car") → True.
- search("cart") → True.
- starts_with("cars") → False.

### 5.3. Bảng phân biệt

Giả sử Trie lưu **car**, **cart**, **care**, **cat**:

| Truy vấn | search | starts_with | Giải thích |
| --- | --- | --- | --- |
| ca | False | True | Có đường đi, chưa đánh dấu kết thúc |
| car | True | True | Là khóa và là tiền tố |
| cart | True | True | Là khóa hoàn chỉnh |
| care | True | True | Là khóa hoàn chỉnh |
| cat | True | True | Là khóa hoàn chỉnh |
| cars | False | False | Không có đường đi đầy đủ |
| c | False | True | Chỉ là tiền tố |

Không nên dùng chung một hàm rồi bỏ qua điều kiện terminal. Tên API nên phản ánh rõ hợp đồng của truy vấn.

## 6. Chèn khóa: chỉ đánh dấu kết thúc sau ký tự cuối

Để chèn chuỗi word:

1. Bắt đầu ở root.
2. Với từng ký tự, nếu chưa có cạnh tương ứng thì tạo nút con.
3. Di chuyển sang nút con.
4. Sau khi xử lý **tất cả ký tự**, đặt is_end=True tại nút hiện tại.

Ví dụ chèn lần lượt **car**, sau đó **cart**:

~~~text
Sau insert("car"):

root - c - a - r*

Sau insert("cart"):

root - c - a - r* - t*
~~~

Khi chèn **cart**, không xóa terminal marker ở r. Nếu làm vậy, Trie sẽ quên rằng **car** cũng là một khóa.

### 6.1. Chèn khóa đã tồn tại

Nếu chèn **car** lần thứ hai, các nút đã tồn tại; chỉ đặt is_end=True lần nữa. Với Trie chỉ lưu tập khóa, thao tác này không làm thay đổi kết quả.

Nếu cần đếm số lần xuất hiện hoặc lưu nhiều bản ghi cùng khóa, phải bổ sung trường như count hoặc danh sách payload; boolean is_end chỉ biểu diễn sự tồn tại.

## 7. Cài đặt Node và Trie bằng Python

Ta dùng dictionary cho các cạnh con. Mỗi khóa dictionary là một ký tự; giá trị là nút con.

~~~python
class TrieNode:
    def __init__(self):
        self.children = {}
        self.is_end = False


class Trie:
    def __init__(self):
        self.root = TrieNode()

    def insert(self, word):
        node = self.root
        for char in word:
            if char not in node.children:
                node.children[char] = TrieNode()
            node = node.children[char]

        # Chỉ đánh dấu sau khi đã đi hết chuỗi.
        node.is_end = True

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
        return self._walk(prefix) is not None
~~~

### 7.1. Kiểm tra sự khác nhau

~~~python
trie = Trie()
trie.insert("cart")

assert trie.search("cart") is True
assert trie.search("car") is False
assert trie.starts_with("car") is True
assert trie.starts_with("ca") is True
assert trie.starts_with("cars") is False
~~~

Hàm _walk chỉ trả nút cuối của đường đi. search bổ sung điều kiện is_end, còn starts_with chỉ cần nút tồn tại. Việc tách hai bước này làm rõ sự khác biệt về ngữ nghĩa.

## 8. Một nút vừa kết thúc khóa vừa có con

Đây là trường hợp cần kiểm tra kỹ khi cài đặt Trie. Giả sử lưu cả **car**, **cart** và **care**:

~~~text
root
 |
 c
 |
 a
 |
 r*          <- is_end=True: "car"
 / \
t*  e*       <- is_end=True: "cart", "care"
~~~

Nút r:

- Có terminal marker vì **car** là một khóa hoàn chỉnh.
- Có hai nút con vì **cart** và **care** dài hơn.

Nếu cài đặt chỉ coi nút lá là khóa, nó sẽ bỏ sót **car**. Nếu cài đặt coi mọi nút có đường đi là khóa, nó sẽ nhận nhầm các tiền tố như **ca**. Chỉ terminal marker mới phân biệt đúng.

### 8.1. Thêm khóa dài hơn không thay đổi khóa ngắn hơn

Thứ tự chèn không làm thay đổi ngữ nghĩa:

- Chèn **car** rồi **cart**: nút r được đánh dấu trước, sau đó thêm con t.
- Chèn **cart** rồi **car**: đường đi r đã tồn tại, sau đó chỉ bật is_end tại r.

Kết quả cuối phải giống nhau. Đây là một tính chất hữu ích để thiết kế test: **cùng tập khóa, khác thứ tự insert, phải cho cùng kết quả search và prefix query**.

## 9. Liệt kê các khóa bắt đầu bằng một tiền tố

Sau khi tìm được nút cuối của prefix, ta có thể duyệt toàn bộ cây con bắt đầu tại nút đó. Chỉ những nút có terminal marker mới được đưa vào kết quả.

Ví dụ Trie lưu:

~~~text
car
cart
care
cat
dog
~~~

Truy vấn gợi ý với prefix **car**:

~~~text
Nút bắt đầu: r*
             / \
            t*  e*

Kết quả:
car
care
cart
~~~

Nút r được tính vào kết quả vì chính nó là khóa hoàn chỉnh; các hậu duệ t và e cũng được tính nếu terminal marker bật.

### 9.1. Cài đặt words_with_prefix

~~~python
class Trie:
    # Giữ nguyên __init__, insert, _walk, search, starts_with ở mục 7.

    def words_with_prefix(self, prefix):
        start = self._walk(prefix)
        if start is None:
            return []

        result = []
        stack = [(start, prefix)]

        while stack:
            node, word = stack.pop()
            if node.is_end:
                result.append(word)

            # Đẩy ngược thứ tự để khi pop ra có thứ tự từ điển tăng.
            for char in sorted(node.children, reverse=True):
                stack.append((node.children[char], word + char))

        return result
~~~

Với Trie lưu **car**, **cart**, **care**, **cat**, **dog**:

~~~python
trie = Trie()
for word in ["car", "cart", "care", "cat", "dog"]:
    trie.insert(word)

assert trie.words_with_prefix("car") == ["car", "care", "cart"]
assert trie.words_with_prefix("ca") == ["car", "care", "cart", "cat"]
assert trie.words_with_prefix("do") == ["dog"]
assert trie.words_with_prefix("z") == []
~~~

Ví dụ dùng thứ tự từ điển theo thứ tự Unicode của ký tự Python. Với ngôn ngữ có quy tắc sắp xếp riêng, thứ tự hiển thị có thể cần một comparator hoặc bước sort theo locale.

### 9.2. Prefix query không phải lúc nào cũng chỉ trả một boolean

Các ứng dụng thường cần:

- Kiểm tra có từ nào bắt đầu bằng prefix không.
- Gợi ý một số từ hoàn chỉnh.
- Đếm số khóa bắt đầu bằng prefix.
- Tìm khóa dài nhất có trong Trie và đồng thời là tiền tố của chuỗi đầu vào.

Các yêu cầu này đều bắt đầu bằng việc đi theo prefix, nhưng phần xử lý sau đó khác nhau. Terminal marker vẫn là điều kiện để đưa một chuỗi vào danh sách khóa.

## 10. Xóa khóa: bỏ terminal marker trước, dọn nút sau

Xóa một khóa khỏi Trie cần phân biệt ba trường hợp:

1. Nút kết thúc khóa không có con: có thể xóa nút và các nút trung gian không còn cần thiết.
2. Nút kết thúc khóa có con: chỉ tắt terminal marker; giữ các nút con vì chúng biểu diễn khóa dài hơn.
3. Chuỗi cần xóa không có đường đi hoặc nút cuối chưa terminal: không có khóa để xóa.

Ví dụ Trie lưu **car** và **cart**. Khi xóa **car**:

~~~text
Trước:
root - c - a - r* - t*

Sau:
root - c - a - r - t*

r không còn là khóa, nhưng phải giữ để đi tới cart.
~~~

Ngược lại, nếu xóa **cart** mà **car** vẫn được lưu:

~~~text
Trước:
root - c - a - r* - t*

Sau:
root - c - a - r*
~~~

Nút t có thể được dọn vì không còn đại diện cho khóa hoặc tiền tố cần thiết.

### 10.1. Cài đặt delete

~~~python
class Trie:
    # Giữ nguyên các phương thức ở mục 7.

    def delete(self, word):
        def remove(node, index):
            if index == len(word):
                if not node.is_end:
                    return False, False
                node.is_end = False
                should_prune = not node.children
                return True, should_prune

            char = word[index]
            child = node.children.get(char)
            if child is None:
                return False, False

            deleted, prune_child = remove(child, index + 1)
            if prune_child:
                del node.children[char]

            should_prune = not node.is_end and not node.children
            return deleted, should_prune

        deleted, _ = remove(self.root, 0)
        return deleted
~~~

Hàm trả về True nếu một khóa hoàn chỉnh đã được xóa. Giá trị thứ hai trong hàm đệ quy cho biết nút hiện tại có thể bị cha dọn hay không. Root luôn được giữ lại, kể cả khi Trie rỗng.

Phiên bản này dùng đệ quy nên ngăn xếp lời gọi có thể sâu O(L). Với khóa rất dài hoặc giới hạn recursion thấp, có thể thay bằng cách lưu đường đi vào một stack rồi prune ngược từ cuối lên.

### 10.2. Kiểm thử các trường hợp xóa

~~~python
trie = Trie()
trie.insert("car")
trie.insert("cart")
trie.insert("care")

assert trie.delete("car") is True
assert trie.search("car") is False
assert trie.starts_with("car") is True
assert trie.search("cart") is True
assert trie.search("care") is True

assert trie.delete("cart") is True
assert trie.search("cart") is False
assert trie.search("care") is True

assert trie.delete("missing") is False
assert trie.delete("car") is False
~~~

Không được xóa cả cây con chỉ vì một khóa ngắn hơn bị xóa. Nút trung gian vẫn cần thiết nếu nó còn terminal marker hoặc còn con.

## 11. Chuỗi rỗng và root terminal

Chuỗi rỗng là tiền tố của mọi chuỗi. Một Trie có thể hỗ trợ lưu chuỗi rỗng bằng cách dùng chính root làm nút kết thúc:

- insert("") đặt root.is_end = True.
- search("") trả root.is_end.
- starts_with("") kiểm tra đường đi rỗng; trong cách cài đặt ở mục 7, nó trả True vì root luôn tồn tại.

Nếu ứng dụng không cho phép khóa rỗng, hãy từ chối ở API insert thay vì vô tình xử lý không nhất quán.

### 11.1. Quy ước starts_with("") trong ứng dụng

Về mặt đường đi, prefix rỗng luôn tồn tại vì chưa cần đi qua cạnh nào. Vì vậy ví dụ này định nghĩa starts_with("") là True, kể cả khi Trie chưa có khóa.

Một API khác có thể định nghĩa câu hỏi là “có khóa nào đã lưu bắt đầu bằng prefix này không?”. Khi đó, với prefix rỗng, kết quả chỉ True nếu Trie có ít nhất một khóa:

~~~python
def has_any_key_with_prefix(self, prefix):
    node = self._walk(prefix)
    if node is None:
        return False
    return node.is_end or bool(node.children)
~~~

Hai hợp đồng này khác nhau ở Trie rỗng. Cần chọn và ghi rõ để người gọi API không nhầm lẫn.

## 12. Unicode và chuẩn hóa chuỗi

Trong Python, string được lặp theo code point Unicode. Một ký tự người dùng nhìn thấy có thể được biểu diễn bởi một code point dựng sẵn hoặc nhiều code point kết hợp.

Ví dụ, chữ tiếng Việt có dấu có thể xuất hiện dưới dạng:

- Một code point dựng sẵn.
- Chữ cái cơ sở cộng với dấu kết hợp.

Hai chuỗi có thể nhìn giống nhau nhưng không có cùng dãy code point. Nếu chèn một dạng và tìm bằng dạng còn lại, Trie theo ký tự thô có thể không khớp.

### 12.1. Chuẩn hóa trước khi insert/search

Một chính sách thường dùng là Unicode NFC:

~~~python
import unicodedata


def normalize_key(text):
    return unicodedata.normalize("NFC", text)
~~~

Nếu không phân biệt chữ hoa/chữ thường, có thể kết hợp casefold:

~~~python
def normalize_key_case_insensitive(text):
    normalized = unicodedata.normalize("NFC", text)
    return unicodedata.normalize("NFC", normalized.casefold())
~~~

Phải áp dụng **cùng một quy tắc** ở insert, search, starts_with, delete và prefix enumeration. Nếu chỉ chuẩn hóa khi tìm mà không chuẩn hóa khi chèn, các đường đi vẫn có thể khác nhau.

### 12.2. Lưu dạng hiển thị

Nếu cần trả lại đúng cách viết ban đầu của người dùng, có thể lưu payload hoặc chuỗi hiển thị tại nút terminal. Khóa dùng để định tuyến có thể là dạng đã chuẩn hóa, còn dữ liệu gốc được giữ riêng.

Đừng tự ý casefold nếu tên riêng hoặc mã định danh phân biệt hoa/thường. Chuẩn hóa là một phần của hợp đồng dữ liệu, không chỉ là chi tiết cài đặt.

## 13. Độ phức tạp theo độ dài chuỗi

Gọi:

- L: độ dài chuỗi được tìm/chèn/xóa.
- P: độ dài tiền tố.
- Vp: số nút được duyệt trong cây con bắt đầu tại prefix.
- d(v): số cạnh con của nút v.
- S: tổng số ký tự của tất cả khóa đã lưu.
- K': tổng số ký tự của các khóa được trả về.

Với dictionary children có tra cứu trung bình O(1):

| Thao tác | Chi phí điển hình | Giải thích |
| --- | --- | --- |
| Insert(key) | O(L) | Đi qua/tạo tối đa L cạnh |
| Search(key) | O(L) | Đi qua L ký tự và kiểm tra terminal |
| Starts_with(prefix) | O(P) | Chỉ cần đi qua prefix |
| Delete(key) | O(L) | Đi theo đường khóa, tắt terminal và dọn ngược |
| Tìm nút bắt đầu prefix | O(P) | Định vị nút cuối tiền tố |
| Liệt kê khóa theo prefix | O(P·Vp + Σ depth(v) + Σ d(v)log(d(v)+1) + K') với cách nối chuỗi trong ví dụ | depth(v) là độ sâu tương đối; hạng d(v)log(d(v)+1) là chi phí sắp con để trả kết quả theo thứ tự |
| Bộ nhớ Trie | O(S+1) nút trong cận trên | Các tiền tố chung giúp dùng chung nút |
| Ngăn xếp delete đệ quy | O(L) | Có thể dùng stack tường minh nếu khóa rất dài |

Trong bảng, P·Vp + Σ depth(v) phản ánh chi phí sao chép chuỗi đường đi khi tạo word + char tại mỗi cạnh được thăm. Nếu alphabet có kích thước cố định nhỏ, chi phí sắp children có thể xem là hằng số theo mỗi nút. Nếu dùng một buffer ký tự có push/pop khi DFS và chỉ join khi gặp terminal node, phần duyệt có thể là O(Vp), cộng chi phí sắp children và O(K') để tạo các kết quả.

### 13.1. Vì sao tìm kiếm không phụ thuộc trực tiếp số khóa n?

Với hash table, tìm một khóa thường được phân tích theo số phần tử n và giả định băm. Với Trie, đường đi phụ thuộc độ dài L của khóa. Khi khóa có độ dài giới hạn nhỏ, thời gian tìm có thể rất ổn định ngay cả khi số khóa lớn.

Tuy nhiên, bộ nhớ Trie có thể lớn vì mỗi ký tự mới có thể tạo một nút và một dictionary. Hiệu quả bộ nhớ phụ thuộc mạnh vào mức độ chia sẻ tiền tố.

### 13.2. Bảng chữ cái và cấu trúc children

Nếu bảng chữ cái cố định và nhỏ, children có thể là mảng con trỏ có kích thước cố định. Khi đó truy cập cạnh theo ký tự O(1), nhưng mỗi nút có thể lãng phí nhiều ô rỗng.

Dictionary/map tiết kiệm hơn khi mỗi nút chỉ có ít nhánh, nhưng có overhead cho hash table. Cấu trúc phù hợp phụ thuộc alphabet, mật độ nhánh và bộ nhớ.

## 14. So sánh Trie với hash table và BST

| Nhu cầu | Trie | Hash table | BST cân bằng |
| --- | --- | --- | --- |
| Tìm khóa hoàn chỉnh | O(L) | O(1) kỳ vọng, phụ thuộc hash | O(log n) theo số khóa |
| Kiểm tra tiền tố | O(P) để tới nút prefix | Không hỗ trợ tự nhiên; thường phải xét nhiều khóa | Có thể tìm range theo thứ tự nhưng không chuyên cho prefix |
| Gợi ý mọi khóa theo prefix | Duyệt cây con | Thường quét tất cả khóa hoặc cần chỉ mục phụ | Có thể dùng khoảng khóa theo thứ tự |
| Duyệt khóa theo thứ tự | Có thể duyệt children theo thứ tự | Không có thứ tự mặc định | Inorder O(n) |
| Bộ nhớ | Có thể nhiều nút, chia sẻ tiền tố | Thường gọn hơn cho khóa rời rạc | Một nút cho mỗi khóa cộng con trỏ |

Trie đặc biệt hữu ích cho autocomplete, routing theo tiền tố, từ điển và chỉ mục chuỗi. Hash table thường phù hợp cho exact lookup; BST cân bằng phù hợp khi cần thứ tự tổng quát và range theo comparator.

## 15. Terminal marker trong các biến thể Trie

Terminal marker có thể được biểu diễn theo nhiều cách:

- Boolean is_end.
- Số lần xuất hiện terminal_count.
- Payload hoặc danh sách record ID tại nút.
- Một sentinel riêng trong cấu trúc cạnh (ít trực quan hơn và cần tránh xung đột với alphabet).

Với bài toán tập từ duy nhất, boolean là đủ. Với từ điển có tần suất, autocomplete xếp hạng hoặc chỉ mục nhiều bản ghi, cần thêm metadata phù hợp.

### 15.1. Không dùng số con làm dấu kết thúc

Trong Trie hợp lệ sau khi hoàn tất insert/delete, một nút lá khác root thường phải là terminal; nút lá không terminal thường là dấu hiệu của đường đi thừa cần prune. Tuy nhiên, không dùng số con để thay terminal marker: một nút có con vẫn có thể là khóa hoàn chỉnh, còn root có thể không terminal khi Trie rỗng.

Do đó, các quy tắc sau đều sai:

- “Nút có con thì không thể là từ hoàn chỉnh.”
- “Nút lá nào cũng là từ hoàn chỉnh, kể cả root của Trie rỗng.”
- “Đi hết chuỗi là đủ để search trả True.”

Quy tắc đúng: **đi hết chuỗi và terminal marker bật**.

## 16. Biến thể nén: Radix Trie và Patricia Trie

Trie cơ bản có thể tạo một nút cho mỗi ký tự. Với nhiều khóa dài nhưng ít nhánh, một số nút chỉ có đúng một con và không mang terminal marker. Các nút trung gian này có thể được gộp thành cạnh mang một đoạn chuỗi.

~~~text
Trie ký tự:
root - c - o - m - p - u - t - e

Radix Trie:
root -------- "compute" -------- node
~~~

Trong Radix Trie, terminal marker vẫn cần thiết tại **điểm kết thúc khóa**, kể cả khi cạnh mang nhiều ký tự. Việc nén cạnh thay đổi cách biểu diễn đường đi, không thay đổi khác biệt giữa tiền tố và khóa hoàn chỉnh.

Ví dụ nếu chỉ lưu **compute**, đường đi qua **comp** có thể nằm giữa một cạnh nén. Truy vấn prefix phải xử lý cả trường hợp prefix kết thúc ở giữa nhãn cạnh; không thể chỉ kiểm tra node boundary như Trie ký tự đơn giản.

## 17. Ứng dụng thực tế

### 17.1. Autocomplete

Khi người dùng nhập **app**, Trie tìm nút tương ứng với prefix app rồi duyệt cây con để lấy các khóa hoàn chỉnh như **app**, **apple**, **apply**. Nếu **app** chưa terminal, nó vẫn là tiền tố hợp lệ nhưng không được trả như một gợi ý khóa.

### 17.2. Bộ định tuyến theo tiền tố

Một bảng định tuyến có thể chọn quy tắc dài nhất khớp với tiền tố địa chỉ. Nút lưu quy tắc phải có marker/payload riêng; đường đi tồn tại chưa đủ để kết luận có một quy tắc được cấu hình tại đúng độ dài đó.

### 17.3. Từ điển và kiểm tra chính tả

Trie có thể kiểm tra tiền tố để gợi ý từ. Exact word check phải yêu cầu terminal marker, nếu không các mảnh đầu từ cũng bị coi là từ hợp lệ.

### 17.4. Chỉ mục tên và mã

Trie có thể tìm tất cả mã bắt đầu bằng một tiền tố, ví dụ **VN-**, hoặc gợi ý tên theo những ký tự đầu người dùng nhập. Chính sách chuẩn hóa, chữ hoa/thường và dấu phải được xác định trước.

## 18. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách tránh |
| --- | --- | --- |
| Search chỉ kiểm tra đường đi | Tiền tố chưa chèn bị nhận nhầm là khóa | Kiểm tra is_end tại nút cuối |
| Chỉ coi nút lá là khóa | Bỏ sót khóa cũng là tiền tố của từ dài hơn | Terminal marker độc lập với số con |
| Chèn từ dài làm mất marker từ ngắn | Từ ngắn không còn tìm được | Insert chỉ bật marker ở nút cuối, không tắt marker cũ |
| Xóa khóa ngắn xóa cả cây con | Các từ dài hơn bị mất | Tắt marker; chỉ prune nút không terminal và không có con |
| Xóa khóa dài xóa nút cha terminal | Mất khóa ngắn hơn | Khi prune, kiểm tra is_end của từng nút |
| Dùng starts_with thay cho search | Chấp nhận chuỗi chỉ là tiền tố | Chọn API đúng ngữ nghĩa |
| Xử lý chuỗi rỗng không rõ | Search/prefix có kết quả bất ngờ | Quy định root terminal và hợp đồng prefix rỗng |
| Chuẩn hóa không nhất quán | Insert và search đi các đường khác nhau | Dùng cùng normalize ở mọi API |
| Đếm số lần insert bằng boolean | Không phân biệt số lần xuất hiện | Dùng terminal_count hoặc payload nếu cần |

## 19. Bộ kiểm thử nên có

Với một Trie lưu tập khóa, hãy kiểm tra:

1. Search khóa vừa insert phải True.
2. Search tiền tố chưa insert phải False.
3. Starts_with tiền tố đó phải True.
4. Một nút vừa terminal vừa có con phải vẫn search True.
5. Insert khóa dài không làm mất khóa ngắn đã lưu.
6. Xóa khóa ngắn không làm mất khóa dài.
7. Xóa khóa dài không làm mất khóa ngắn.
8. Xóa khóa không tồn tại trả False.
9. Insert cùng khóa hai lần không tạo kết quả trùng nếu cấu trúc là set.
10. Prefix không có đường đi trả danh sách rỗng.
11. Chuỗi rỗng tuân theo hợp đồng đã chọn.
12. Unicode chuẩn hóa nhất quán giữa insert và search.

~~~python
def test_terminal_and_prefix():
    trie = Trie()
    trie.insert("car")
    trie.insert("cart")
    trie.insert("care")

    assert trie.search("car")
    assert trie.search("cart")
    assert trie.starts_with("ca")

    assert trie.delete("car")
    assert not trie.search("car")
    assert trie.search("cart")
    assert trie.search("care")

    assert trie.delete("cart")
    assert not trie.search("cart")
    assert trie.search("care")


test_terminal_and_prefix()
~~~

## 20. Mini project: chỉ mục gợi ý từ

**Bối cảnh:** Xây một bộ gợi ý cho thanh tìm kiếm. Từ điển gồm các từ khóa sản phẩm; khi người dùng nhập vài ký tự, hệ thống trả các từ hoàn chỉnh bắt đầu bằng tiền tố đó.

### 20.1. Yêu cầu

- Thêm từ khóa.
- Kiểm tra một từ có tồn tại chính xác không.
- Kiểm tra có từ nào bắt đầu bằng prefix không.
- Trả danh sách gợi ý theo prefix.
- Xóa một từ mà không làm hỏng các từ chia sẻ đường đi.
- Có chính sách chuẩn hóa Unicode và chữ hoa/thường rõ ràng.

### 20.2. Bất biến

- Mỗi đường đi từ root đại diện cho một chuỗi tiền tố.
- is_end chỉ True tại chuỗi đã được insert.
- Nút terminal có thể có children.
- Nút không terminal và không có children có thể được prune sau delete.
- search chỉ True khi đường đi tồn tại và is_end=True.
- starts_with chỉ cần đường đi tồn tại theo hợp đồng đã công bố.

### 20.3. Dữ liệu thử

~~~text
car
cart
care
cat
catalog
dog
door
~~~

Kỳ vọng:

- search("ca") = False.
- starts_with("ca") = True.
- search("car") = True.
- words_with_prefix("car") = ["car", "care", "cart"].
- delete("car") không xóa cart hoặc care.
- words_with_prefix("do") = ["dog", "door"].

### 20.4. Tiêu chí hoàn thành

Project đạt yêu cầu khi mọi thao tác giữ đúng terminal marker, các test khóa ngắn/khóa dài đều qua, prefix enumeration không trả nút trung gian chưa terminal, và quy tắc chuẩn hóa được áp dụng thống nhất.

## 21. Bài tập tự luyện và gợi ý

### Bài 1 — Đường đi chưa phải khóa

Trie chỉ lưu **planet**. search("plan") và starts_with("plan") trả kết quả gì?

**Gợi ý:** False và True; plan là tiền tố nhưng chưa terminal.

### Bài 2 — Khóa đồng thời là tiền tố

Trie lưu **to** và **top**. Nút kết thúc chuỗi to có thể có con không? is_end của nó là gì?

**Gợi ý:** Có con p và is_end=True.

### Bài 3 — Terminal marker không thể suy ra từ số con

Vì sao API search vẫn phải kiểm tra is_end thay vì suy ra trạng thái khóa từ việc nút cuối có children hay không?

**Gợi ý:** Một nút có children vẫn có thể là khóa hoàn chỉnh, ví dụ car khi Trie còn lưu cart. Root cũng có thể không terminal trong Trie rỗng. Terminal marker biểu diễn ngữ nghĩa khóa một cách tường minh.

### Bài 4 — Chèn từ dài

Trie đang lưu **car**. Sau insert("cart"), search("car") phải trả gì? Vì sao?

**Gợi ý:** True; không được tắt marker tại r khi thêm con t.

### Bài 5 — Chèn từ ngắn

Trie đang lưu **cart**. Sau insert("car"), nút r cần thay đổi gì?

**Gợi ý:** Đặt is_end=True; giữ nguyên con t.

### Bài 6 — Xóa từ ngắn

Trie lưu **car** và **cart**. Sau delete("car"), đường đi tới t còn không?

**Gợi ý:** Còn; chỉ tắt marker tại r.

### Bài 7 — Xóa từ dài

Trie lưu **car** và **cart**. Sau delete("cart"), nút t có thể bị xóa không?

**Gợi ý:** Có; nó không terminal và không có con. Nút r vẫn phải giữ vì car terminal.

### Bài 8 — Search và starts_with

Cho Trie lưu **app**, **apple** và **apply**. Kết quả của search("ap") và starts_with("ap")?

**Gợi ý:** False và True.

### Bài 9 — Terminal marker

Một nút có children và is_end=True. Trạng thái đó có hợp lệ không? Cho ví dụ.

**Gợi ý:** Hợp lệ; nút car là khóa và tiền tố của cart.

### Bài 10 — Khóa trùng

Insert cùng một từ ba lần trong Trie dùng boolean is_end. Search trả gì và Trie có lưu số lần chèn không?

**Gợi ý:** Search True; không lưu số lần. Cần terminal_count nếu muốn đếm.

### Bài 11 — Độ phức tạp

Một khóa dài L. Insert và search đi qua tối đa bao nhiêu ký tự?

**Gợi ý:** L ký tự; chi phí O(L) với tra cứu children trung bình O(1).

### Bài 12 — Prefix enumeration

Vì sao words_with_prefix phải kiểm tra is_end khi duyệt cây con?

**Gợi ý:** Để không đưa các nút chỉ là tiền tố trung gian vào danh sách kết quả.

### Bài 13 — Chuỗi rỗng

Nếu insert("") thì nút nào được đánh dấu terminal?

**Gợi ý:** Root; nó đại diện chuỗi rỗng.

### Bài 14 — Chuẩn hóa Unicode

Vì sao hai chuỗi tiếng Việt nhìn giống nhau có thể không khớp khi tìm trong Trie?

**Gợi ý:** Chúng có thể dùng cách mã hóa Unicode khác nhau; chuẩn hóa cùng dạng, ví dụ NFC, trước mọi thao tác.

### Bài 15 — Chữ hoa/thường

Nếu muốn tìm không phân biệt hoa thường, nên xử lý chuỗi ở đâu?

**Gợi ý:** Chuẩn hóa/casefold nhất quán ở mọi API insert, search, starts_with, delete.

### Bài 16 — Nút không terminal và không con

Sau delete, một nút không terminal và không có children nên được xử lý thế nào?

**Gợi ý:** Có thể prune khỏi parent vì không còn đại diện khóa hay tiền tố hữu ích.

### Bài 17 — Hash table

Vì sao hash table thường không trả lời starts_with hiệu quả nếu không có chỉ mục phụ?

**Gợi ý:** Hash phân tán theo toàn khóa; không tổ chức dữ liệu theo tiền tố.

### Bài 18 — Radix Trie

Nén nhiều ký tự vào một cạnh có loại bỏ nhu cầu terminal marker không?

**Gợi ý:** Không; vẫn phải đánh dấu chính xác vị trí kết thúc khóa, có thể ở cuối cạnh hoặc node.

### Bài 19 — Prefix rỗng

Trong cài đặt mục 7, starts_with("") trả gì? Vì sao cần ghi rõ hợp đồng này?

**Gợi ý:** True vì root luôn tồn tại và đường đi rỗng hợp lệ; một API khác có thể yêu cầu ít nhất một khóa được lưu.

### Bài 20 — Thiết kế test

Hãy thiết kế test chứng minh xóa car không làm mất cart và xóa cart không làm mất car.

**Gợi ý:** Insert cả hai, xóa từng khóa theo hai thứ tự riêng, sau mỗi lần kiểm search và starts_with.

## 22. Checklist và tổng kết

Trước khi hoàn thiện một Trie, hãy kiểm:

1. **Đường đi:** mỗi ký tự được ánh xạ tới đúng cạnh con?
2. **Terminal marker:** chỉ bật sau khi insert hết chuỗi?
3. **Search:** có kiểm tra is_end tại nút cuối?
4. **Prefix:** starts_with có chấp nhận nút chưa terminal?
5. **Khóa đồng thời là tiền tố:** nút terminal có được phép có children?
6. **Insert:** chèn từ dài có giữ marker của từ ngắn?
7. **Delete:** xóa từ ngắn có giữ nhánh của từ dài?
8. **Prune:** chỉ xóa nút không terminal và không có children?
9. **Duplicate:** boolean, counter hay payload?
10. **Chuỗi rỗng:** root terminal và starts_with("") có hợp đồng rõ?
11. **Unicode:** chuẩn hóa/casefold có nhất quán ở mọi API?
12. **Prefix enumeration:** chỉ trả nút terminal?
13. **Độ phức tạp:** đã phân tích theo L/P thay vì chỉ số khóa n?
14. **Bộ nhớ:** children dùng dictionary hay mảng theo alphabet?

### Những điểm cần nhớ

- Đường đi tồn tại chỉ chứng minh một chuỗi là **tiền tố có thể có**, không chứng minh nó là khóa đã lưu.
- Terminal marker như is_end xác nhận một khóa kết thúc tại nút.
- Một nút có thể vừa terminal vừa có children.
- search(key) cần cả đường đi đầy đủ và terminal marker.
- starts_with(prefix) chỉ cần đường đi của prefix.
- Delete phải tắt marker trước; chỉ prune nút không terminal và không có con.
- Trie tìm kiếm theo độ dài chuỗi, thường O(L), và chia sẻ các tiền tố chung.
- Chuẩn hóa Unicode/casefold phải thống nhất giữa insert và mọi truy vấn.

**Kết luận:** Trie biểu diễn chuỗi bằng đường đi qua các cạnh ký tự, còn terminal marker xác định đường đi nào thực sự là một khóa hoàn chỉnh. Sự phân biệt này cho phép một nút vừa đại diện cho một từ, vừa tiếp tục làm tiền tố của các từ dài hơn. Khi cài đặt search, starts_with, insert và delete, hãy giữ terminal marker độc lập với cấu trúc children; đó là điều kiện để Trie không nhầm tiền tố với khóa và không làm mất các từ chia sẻ đường đi.
