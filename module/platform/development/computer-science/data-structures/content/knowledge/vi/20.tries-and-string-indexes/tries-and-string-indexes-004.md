# Lưu nhánh bằng mảng, bảng băm hoặc tập cạnh có thứ tự

Trong **trie**, mỗi nút biểu diễn một tiền tố và các cạnh đi ra biểu diễn ký tự tiếp theo. Cách lưu các cạnh con ảnh hưởng trực tiếp tới bộ nhớ, tốc độ tìm kiếm, chèn/xóa và khả năng duyệt từ điển theo thứ tự. Ba lựa chọn thường gặp là **mảng cố định**, **bảng băm** và **map/tập cạnh có thứ tự**.

Không có cách lưu nào tốt nhất cho mọi bộ dữ liệu. Mảng cố định phù hợp khi bảng chữ cái nhỏ và được xác định trước; bảng băm phù hợp khi nhánh thưa và cần tra cứu nhanh; cấu trúc có thứ tự phù hợp khi cần liệt kê nhánh theo thứ tự hoặc tìm cạnh kế tiếp. Ta cần xét cả số nhánh thực tế của từng nút, kích thước bảng chữ cái và loại truy vấn mà ứng dụng thực hiện.

Bài học dùng ký hiệu:

- \(\sigma\): số ký tự có thể xuất hiện trong bảng chữ cái.
- \(m(v)\): số cạnh con thực tế của nút v.
- \(L\): độ dài chuỗi cần tìm/chèn.
- \(N\): số nút trie.

Sau bài học, bạn có thể:

1. Giải thích cách biểu diễn cạnh con bằng mảng, hash map và ordered map.
2. So sánh thời gian tra cứu, chèn, xóa và duyệt nhánh của từng cách.
3. Ước lượng bộ nhớ theo \(\sigma\), \(m(v)\) và số nút.
4. Chọn biểu diễn phù hợp cho autocomplete, từ điển và truy vấn tiền tố.
5. Cài đặt ba phiên bản trie và kiểm tra kết quả giống nhau.
6. Nhận biết ảnh hưởng của Unicode, chuẩn hóa chuỗi và thứ tự từ điển.

## 1. Trie lưu tiền tố như thế nào?

Trie là cây tìm kiếm dành cho chuỗi. Mỗi cạnh mang một ký tự; đường đi từ gốc tới một nút tạo thành một tiền tố. Nút có cờ terminal để đánh dấu một từ hoàn chỉnh. Một nút có thể vừa là cuối từ vừa có con tiếp theo.

Ví dụ lưu các từ an, anh, bao:

~~~text
                 (root)
                 /    \
               a        b
               |        |
               n        a
             terminal   |
               |        o*
               h*

* = terminal (đánh dấu cuối từ)
~~~

Trong hình, đường đi a → n là từ an, còn a → n → h là từ anh. Hai từ dùng chung tiền tố an, nên trie không phải lưu lặp toàn bộ tiền tố đó.

Một nút thường cần:

- children: ánh xạ từ ký tự cạnh tới nút con.
- terminal: cho biết đường đi tới nút hiện tại có tạo thành một từ trong tập hay không.

Các bất biến quan trọng:

1. Mỗi ký tự trên đường đi ứng với đúng một cạnh.
2. Mỗi nút (trừ gốc) có đúng một nút cha trong trie.
3. terminal chỉ đánh dấu kết thúc từ; không suy ra điều này từ việc nút có hay không có con.
4. Một từ được tìm thấy khi đi hết mọi ký tự và nút cuối có terminal = true.
5. Một tiền tố tồn tại khi đi hết tiền tố mà không gặp cạnh thiếu, dù nút cuối chưa phải terminal.

## 2. Bài toán lưu các cạnh con

Giả sử tại nút v, có thể có tối đa \(\sigma\) ký tự tiếp theo nhưng chỉ có \(m(v)\) ký tự thực sự xuất hiện. Ta cần cấu trúc trả lời câu hỏi:

> Với ký tự c, nút con theo cạnh c nằm ở đâu?

Ba lựa chọn:

1. **Mảng cố định:** vị trí của c được tính trực tiếp từ mã ký tự hoặc bảng ánh xạ.
2. **Bảng băm:** dùng ký tự c làm khóa, trả về nút con tương ứng.
3. **Map có thứ tự:** lưu cặp (ký tự, nút con) theo thứ tự ký tự.

Điểm khác nhau nằm ở cách đánh đổi giữa việc cấp chỗ cho mọi ký tự có thể có và việc chỉ lưu các ký tự thực tế.

## 3. Mảng cố định: truy cập trực tiếp theo bảng chữ cái

Nếu bảng chữ cái nhỏ và cố định, mỗi nút có thể lưu một mảng gồm \(\sigma\) ô. Ký tự được ánh xạ thành chỉ số:

\[
index(c)=code(c)-code('a')
\]

Với bảng chữ cái a đến z, mảng có 26 ô:

- children[0] là cạnh a.
- children[1] là cạnh b.
- ...
- children[25] là cạnh z.

Nếu cạnh không tồn tại, ô tương ứng chứa None hoặc con trỏ null.

### Tra cứu và cập nhật

Để tìm cạnh c, tính index(c) rồi đọc children[index]. Không cần duyệt qua các cạnh khác:

- Tra cứu cạnh: O(1).
- Thêm cạnh mới: O(1).
- Xóa cạnh: O(1) để đặt ô về null.
- Duyệt các cạnh theo alphabet: O(\(\sigma\)) nếu quét toàn bộ mảng.

Với một chuỗi dài L, tìm hoặc chèn cần O(L) thời gian, vì mỗi ký tự được xử lý trong O(1).

### Ví dụ

~~~text
children của một nút (alphabet a-z):

index:     0  1  2  3  4  5 ... 25
ký tự:     a  b  c  d  e  f ...  z
con:       -  B  -  -  E  - ...  -

Chỉ có cạnh b và e tồn tại.
~~~

### Ưu điểm và giới hạn

**Ưu điểm**

- Tra cứu cạnh rất nhanh và có thời gian ổn định.
- Cấu trúc đơn giản; không có va chạm hash.
- Duyệt theo thứ tự alphabet tự nhiên bằng cách quét chỉ số tăng dần.
- Mỗi cạnh có một vị trí xác định, dễ kiểm tra và cập nhật.

**Giới hạn**

- Mỗi nút phải dành \(\sigma\) ô, kể cả khi chỉ có một hoặc hai cạnh.
- Bộ nhớ tham chiếu là O(\(N\sigma\)), có thể rất lớn với bảng chữ cái rộng.
- Phải có ánh xạ ký tự sang chỉ số và kiểm tra ký tự ngoài bảng chữ cái.
- Mảng Unicode đầy đủ là lựa chọn không thực tế: không thể cấp hàng trăm nghìn hoặc hơn một triệu ô cho mọi nút.

Mảng cố định phù hợp với bảng chữ cái nhỏ, ví dụ chữ thường tiếng Anh, chữ số, mã lệnh hoặc tập ký hiệu đã giới hạn.

## 4. Bảng băm: chỉ lưu các cạnh đang tồn tại

Thay vì cấp \(\sigma\) ô cho mọi nút, ta dùng hash map:

~~~text
children = {
    'b': node_B,
    'e': node_E
}
~~~

Mỗi khóa là một ký tự cạnh; giá trị là nút con. Nút chỉ lưu những ký tự thực sự có cạnh.

### Độ phức tạp

Với hash map được triển khai tốt:

- Tra cứu cạnh: O(1) kỳ vọng.
- Thêm cạnh: O(1) kỳ vọng/khấu hao.
- Xóa cạnh: O(1) kỳ vọng/khấu hao.
- Duyệt toàn bộ cạnh: O(\(m(v)\)).

Vì mỗi bước đi theo một ký tự, tìm một chuỗi dài L có O(L) thời gian kỳ vọng; chèn cũng có O(L) thời gian kỳ vọng, chưa tính chi phí xử lý chuỗi đầu vào.

### Va chạm và trường hợp xấu

Hash map có thể gặp **va chạm** khi hai khóa được ánh xạ vào cùng vùng lưu trữ. Cấu trúc hash hiện đại dùng cơ chế xử lý va chạm và thay đổi kích thước bảng để giữ hiệu năng tốt trong điều kiện thông thường. Tuy vậy, O(1) là cận kỳ vọng/khấu hao theo giả định hash thích hợp; trường hợp xấu có thể kém hơn, tùy triển khai và phân bố khóa.

### Ưu điểm và giới hạn

**Ưu điểm**

- Chỉ lưu cạnh thực tế, phù hợp với nút có ít nhánh.
- Không cần biết trước alphabet cố định.
- Hỗ trợ ký tự Unicode nếu ngôn ngữ và hash map hỗ trợ khóa chuỗi/ký tự.
- API tra cứu, thêm và xóa thường đơn giản.

**Giới hạn**

- Không tự giữ thứ tự từ điển của khóa.
- Muốn liệt kê cạnh theo alphabet phải sắp xếp khóa, thường tốn O(\(m\log m\)) tại nút đó.
- Có overhead cho bảng băm, bucket và metadata.
- Thời gian O(1) là kỳ vọng/khấu hao, không phải bảo đảm worst-case cho mọi triển khai.

Hash map thường là lựa chọn mặc định tốt khi trie thưa và ứng dụng chủ yếu tìm kiếm hoặc chèn theo tiền tố.

## 5. Map hoặc tập cạnh có thứ tự

Một nút có thể lưu các cạnh trong **ordered map**: khóa là ký tự, giá trị là nút con, và các khóa được duy trì theo thứ tự. Cấu trúc bên dưới thường là cây tìm kiếm cân bằng hoặc một cấu trúc có thứ tự tương đương.

Với \(m(v)\) cạnh con:

- Tìm cạnh: O(\(\log m(v)\)).
- Thêm cạnh: O(\(\log m(v)\)).
- Xóa cạnh: O(\(\log m(v)\)).
- Duyệt cạnh theo thứ tự: O(\(m(v)\)).

Với chuỗi dài L, tìm hoặc chèn cần:

\[
O\left(\sum_{i=0}^{L-1}\log(m(v_i)+1)\right)
\]

và bị chặn trên bởi O(L log(\(\sigma+1\))).

### Vì sao cần thứ tự?

Ordered map hữu ích khi cần:

- Liệt kê các từ bắt đầu bằng một tiền tố theo thứ tự từ điển.
- Tìm cạnh kế tiếp hoặc cạnh gần nhất theo thứ tự.
- Duyệt kết quả ổn định, không phụ thuộc thứ tự chèn.
- Tạo đầu ra có thứ tự mà không phải sắp xếp lại các khóa ở mỗi nút.

### Ordered map và sorted vector không giống nhau

Một cách cài đặt đơn giản trong mảng là giữ danh sách cặp (ký tự, nút con) đã sắp xếp. Có thể tìm vị trí bằng tìm kiếm nhị phân O(log m), nhưng chèn hoặc xóa phải dịch phần tử, tốn O(m).

Nếu cần chèn/xóa O(log m), nên dùng balanced search tree hoặc ordered map thực thụ. Bảng dưới phân biệt rõ:

| Cấu trúc có thứ tự | Tìm cạnh | Chèn/xóa cạnh | Duyệt theo thứ tự |
| --- | --- | --- | --- |
| Balanced ordered map | O(log m) | O(log m) | O(m) |
| Sorted array/list | O(log m) | O(m) do dịch phần tử | O(m) |

Python chuẩn không có ordered map theo thứ tự khóa dạng cây cân bằng tích hợp sẵn. dict giữ thứ tự chèn trong các phiên bản Python hiện đại, nhưng **thứ tự chèn không phải thứ tự từ điển**. Phần cài đặt bên dưới dùng sorted list để minh họa lưu cạnh có thứ tự và ghi rõ chi phí chèn.

## 6. So sánh ba cách lưu

Gọi \(m\) là số cạnh con của một nút, \(\sigma\) là kích thước alphabet.

| Tiêu chí | Mảng cố định | Hash map | Ordered map |
| --- | --- | --- | --- |
| Chỗ lưu mỗi nút | \(\sigma\) ô | Khoảng O(m) mục + overhead | O(m) mục + overhead |
| Tra cứu cạnh | O(1) worst-case | O(1) kỳ vọng | O(log m) |
| Thêm cạnh | O(1) | O(1) kỳ vọng/khấu hao | O(log m) |
| Xóa cạnh | O(1) | O(1) kỳ vọng/khấu hao | O(log m) |
| Duyệt cạnh theo thứ tự | O(\(\sigma\)) | Cần sắp xếp: O(m log m) | O(m) |
| Alphabet | Nhỏ, cố định hoặc ánh xạ được | Linh hoạt | Linh hoạt |
| Hành vi thứ tự | Theo index alphabet | Không đảm bảo theo khóa | Có thứ tự |
| Phù hợp | Nhánh dày, alphabet nhỏ | Trie thưa, tra cứu thường xuyên | Cần duyệt có thứ tự |

### Bộ nhớ toàn trie

Nếu trie có N nút và mỗi nút có một mảng \(\sigma\) ô, phần dành cho ô con là O(\(N\sigma\)). Với hash map hoặc ordered map, tổng số cạnh trong một cây trie đơn gốc là N−1, nên số mục cạnh là O(N); overhead của từng map và từng nút vẫn đáng kể.

Không chỉ nhìn số cạnh tối đa. Hãy xem **mật độ nhánh**:

\[
density(v)=\frac{m(v)}{\sigma}.
\]

Nếu phần lớn nút có mật độ rất thấp, mảng cố định có thể lãng phí nhiều ô null. Nếu nhiều nút có gần đủ các cạnh có thể có, mảng có thể nhanh và đơn giản hơn hash map.

## 7. Ảnh hưởng đến các thao tác trie

### Tìm một từ

Bắt đầu từ root, lần lượt tìm cạnh cho từng ký tự. Nếu cạnh thiếu, từ không tồn tại. Nếu đi hết chuỗi, kiểm tra terminal.

| Cách lưu cạnh | Chi phí tìm chuỗi dài L |
| --- | --- |
| Mảng cố định | O(L) |
| Hash map | O(L) kỳ vọng |
| Ordered map | O(L log(\(\sigma+1\))) |
| Sorted list | O(L log \(\sigma\)) cho tìm cạnh |

Các cận này giả định thao tác trên một ký tự có chi phí hằng số; với chuỗi Unicode dài theo byte hoặc comparator phức tạp, cần tính thêm chi phí xử lý ký tự.

### Chèn một từ

Đi theo các ký tự đã có; nếu thiếu cạnh thì tạo nút con và nối vào cấu trúc children. Cuối cùng đặt terminal = true.

Độ phức tạp tương tự tìm kiếm, nhưng việc thêm cạnh có chi phí khác nhau tùy biểu diễn. Với sorted list, chèn cạnh mới ở giữa danh sách có thể dịch O(m) mục tại nút đó.

### Xóa một từ

Xóa từ thường gồm hai bước:

1. Tìm nút cuối của từ và bỏ cờ terminal.
2. Đi ngược đường đã đi, xóa những nút không còn terminal và không còn con; dừng khi gặp nút còn được từ khác dùng chung.

Việc xóa cạnh khỏi children có chi phí theo cấu trúc đã chọn: O(1) với mảng, O(1) kỳ vọng với hash map, O(log m) với balanced ordered map và O(m) với sorted list.

### Tìm tiền tố và liệt kê gợi ý

starts_with(prefix) chỉ cần xác định đường đi của prefix có tồn tại hay không; không yêu cầu nút cuối là terminal. Độ phức tạp tìm đường đi giống tìm từ.

Nếu cần liệt kê các từ bắt đầu bằng prefix, trước hết đi tới nút prefix rồi duyệt cây con. Ordered map có thể phát kết quả theo thứ tự cạnh tự nhiên. Với hash map, cần sắp xếp các khóa con tại từng nút nếu muốn kết quả từ điển ổn định.

Gọi P là độ dài prefix, V là số nút được thăm trong phần cây con và R là tổng số ký tự của các từ trả về. Phần duyệt cơ bản tốn O(P + V + R) nếu mỗi nút có thể lặp qua đúng các cạnh đang tồn tại. Với mảng cố định phải quét tối đa \(\sigma\) ô tại mỗi nút, nên chi phí là O(P + \(\sigma V\) + R); nếu \(\sigma\) là hằng số nhỏ, phần này vẫn tuyến tính theo V. Với hash map cần cộng chi phí sắp xếp \(\sum_v O(m(v)\log(m(v)+1))\) trên các nút được duyệt để bảo đảm thứ tự từ điển.

## 8. Duyệt theo thứ tự từ điển

Một trie có thể trả về mọi từ theo thứ tự nếu duyệt các cạnh con theo thứ tự ký tự tăng dần:

~~~text
collect(node, path):
    nếu node.terminal:
        xuất path

    với mỗi cạnh (character, child) theo thứ tự tăng:
        collect(child, path + character)
~~~

Mỗi kiểu lưu cạnh hỗ trợ vòng lặp này khác nhau:

- **Mảng cố định:** duyệt index từ 0 đến \(\sigma-1\); thứ tự đúng nếu index phản ánh thứ tự alphabet mong muốn.
- **Hash map:** lấy danh sách khóa, sắp xếp rồi duyệt; việc sắp xếp tại một nút có m cạnh tốn O(m log m).
- **Ordered map:** iterator trả về cạnh theo thứ tự; không cần sắp xếp thêm.
- **Sorted list:** các cặp cạnh đã được giữ theo thứ tự; duyệt trực tiếp.

Thứ tự từ điển phụ thuộc quy tắc so sánh ký tự. Thứ tự mã Unicode/code point không nhất thiết trùng thứ tự ngôn ngữ tự nhiên, thứ tự không phân biệt hoa thường hoặc quy tắc collation của một locale.

## 9. Cài đặt Python với ba cách lưu cạnh

Ba lớp dưới đây có cùng API cơ bản: insert, contains, starts_with và words_with_prefix.

- ArrayTrie: mảng 26 ô, chỉ nhận a đến z.
- HashTrie: dictionary, hỗ trợ ký tự Unicode theo từng code point.
- OrderedListTrie: danh sách cạnh được giữ theo thứ tự ký tự; tìm cạnh bằng binary search, chèn có thể dịch O(m) phần tử.

~~~python
class ArrayNode:
    def __init__(self):
        self.children = [None] * 26
        self.terminal = False


class ArrayTrie:
    def __init__(self):
        self.root = ArrayNode()

    @staticmethod
    def _index(char):
        if len(char) != 1 or not ("a" <= char <= "z"):
            raise ValueError("ArrayTrie chỉ nhận ký tự a-z")
        return ord(char) - ord("a")

    def insert(self, word):
        node = self.root
        for char in word:
            index = self._index(char)
            if node.children[index] is None:
                node.children[index] = ArrayNode()
            node = node.children[index]
        node.terminal = True

    def _walk(self, text):
        node = self.root
        for char in text:
            node = node.children[self._index(char)]
            if node is None:
                return None
        return node

    def contains(self, word):
        node = self._walk(word)
        return node is not None and node.terminal

    def starts_with(self, prefix):
        return self._walk(prefix) is not None

    def words_with_prefix(self, prefix):
        node = self._walk(prefix)
        if node is None:
            return []

        result = []
        path = list(prefix)

        def visit(current):
            if current.terminal:
                result.append("".join(path))
            for index, child in enumerate(current.children):
                if child is not None:
                    path.append(chr(ord("a") + index))
                    visit(child)
                    path.pop()

        visit(node)
        return result


class HashNode:
    def __init__(self):
        self.children = {}
        self.terminal = False


class HashTrie:
    def __init__(self):
        self.root = HashNode()

    def insert(self, word):
        node = self.root
        for char in word:
            if char not in node.children:
                node.children[char] = HashNode()
            node = node.children[char]
        node.terminal = True

    def _walk(self, text):
        node = self.root
        for char in text:
            node = node.children.get(char)
            if node is None:
                return None
        return node

    def contains(self, word):
        node = self._walk(word)
        return node is not None and node.terminal

    def starts_with(self, prefix):
        return self._walk(prefix) is not None

    def words_with_prefix(self, prefix):
        node = self._walk(prefix)
        if node is None:
            return []

        result = []
        path = list(prefix)

        def visit(current):
            if current.terminal:
                result.append("".join(path))
            for char in sorted(current.children):
                path.append(char)
                visit(current.children[char])
                path.pop()

        visit(node)
        return result


class OrderedListNode:
    def __init__(self):
        # Danh sách (ký tự, nút con), luôn tăng theo ký tự.
        self.children = []
        self.terminal = False


class OrderedListTrie:
    def __init__(self):
        self.root = OrderedListNode()

    @staticmethod
    def _locate(children, char):
        low, high = 0, len(children)
        while low < high:
            mid = (low + high) // 2
            if children[mid][0] < char:
                low = mid + 1
            else:
                high = mid
        found = low < len(children) and children[low][0] == char
        return low, found

    def insert(self, word):
        node = self.root
        for char in word:
            index, found = self._locate(node.children, char)
            if not found:
                node.children.insert(index, (char, OrderedListNode()))
            node = node.children[index][1]
        node.terminal = True

    def _walk(self, text):
        node = self.root
        for char in text:
            index, found = self._locate(node.children, char)
            if not found:
                return None
            node = node.children[index][1]
        return node

    def contains(self, word):
        node = self._walk(word)
        return node is not None and node.terminal

    def starts_with(self, prefix):
        return self._walk(prefix) is not None

    def words_with_prefix(self, prefix):
        node = self._walk(prefix)
        if node is None:
            return []

        result = []
        path = list(prefix)

        def visit(current):
            if current.terminal:
                result.append("".join(path))
            for char, child in current.children:
                path.append(char)
                visit(child)
                path.pop()

        visit(node)
        return result


words = ["an", "anh", "bao", "ban", "bap"]
tries = [ArrayTrie(), HashTrie(), OrderedListTrie()]

for trie in tries:
    for word in words:
        trie.insert(word)

    assert trie.contains("an")
    assert trie.contains("anh")
    assert not trie.contains("a")
    assert trie.starts_with("an")
    assert not trie.starts_with("ca")
    assert trie.words_with_prefix("ba") == ["ban", "bao", "bap"]
~~~

### Điều cần quan sát trong mã

- Mảng cố định tính chỉ số trực tiếp; mã từ chối ký tự ngoài a-z để tránh truy cập sai ô.
- Hash trie chỉ tạo dictionary entry khi cạnh xuất hiện. Khi liệt kê từ, sorted() được gọi tại mỗi nút để có thứ tự từ điển.
- Ordered list trie tìm vị trí bằng binary search nhưng list.insert() vẫn cần dịch phần tử. Đây là ví dụ về cấu trúc **có thứ tự**, không phải balanced ordered map.
- Cả ba phiên bản đều dùng cờ terminal, nên từ an và anh cùng tồn tại mà không nhầm tiền tố với từ hoàn chỉnh.
- Hàm duyệt trong ví dụ dùng đệ quy cho dễ đọc. Nếu trie có đường đi rất dài, nên đổi sang DFS dùng stack tường minh để tránh giới hạn độ sâu đệ quy của runtime.

## 10. Chọn cấu trúc theo tình huống

### Chọn mảng cố định khi

- Alphabet nhỏ và được giới hạn rõ (ví dụ a-z, chữ số hoặc một bộ mã ký hiệu).
- Nhiều nút có nhiều nhánh, hoặc tốc độ tra cứu cạnh là ưu tiên hàng đầu.
- Bộ nhớ cho \(\sigma\) ô trên mỗi nút chấp nhận được.
- Cần duyệt theo thứ tự alphabet đã ánh xạ vào index.

### Chọn hash map khi

- Trie thưa, mỗi nút thường chỉ có vài cạnh.
- Alphabet lớn, linh hoạt hoặc chứa Unicode.
- Tìm kiếm/chèn là thao tác chính.
- Không cần kết quả theo thứ tự từ điển ở mọi lần duyệt.

### Chọn ordered map khi

- Ứng dụng thường xuyên liệt kê từ theo thứ tự.
- Cần tìm cạnh kế tiếp, cạnh lớn hơn/nhỏ hơn một ký tự.
- Muốn thời gian tìm/chèn/xóa cạnh O(log m) có bảo đảm từ cấu trúc cây cân bằng.
- Chi phí map có thứ tự chấp nhận được.

### Dùng biểu diễn lai

Không nhất thiết mọi nút phải dùng cùng một cách lưu cạnh. Có thể dùng:

- Mảng cố định ở nút có độ phân nhánh cao.
- Hash map hoặc sorted list ở nút chỉ có một vài cạnh.
- Chuyển biểu diễn khi số cạnh vượt một ngưỡng.

Biểu diễn lai có thể giảm bộ nhớ mà vẫn giữ truy cập nhanh, nhưng làm tăng độ phức tạp triển khai: cần quản lý chuyển đổi, bảo toàn thứ tự và kiểm tra tính nhất quán.

## 11. Unicode, chuẩn hóa và thứ tự chuỗi

Với văn bản thực tế, “một ký tự” có thể được hiểu theo nhiều cách:

- **Byte:** đơn vị lưu trữ; một ký tự Unicode có thể chiếm nhiều byte UTF-8.
- **Code point:** giá trị Unicode mà nhiều ngôn ngữ lập trình dùng khi lặp qua chuỗi.
- **Grapheme cluster:** ký tự mà người dùng nhìn thấy; có thể gồm nhiều code point kết hợp.

Ví dụ chữ có dấu có thể được biểu diễn bằng một code point dựng sẵn hoặc một ký tự cơ sở kèm dấu kết hợp. Hai chuỗi nhìn giống nhau nhưng có thể khác dãy code point.

Nếu trie dùng trực tiếp code point, các dạng biểu diễn khác nhau có thể đi theo hai nhánh khác nhau. Ứng dụng tìm kiếm thường cần chuẩn hóa trước khi chèn và tìm, ví dụ Unicode NFC; nếu không phân biệt hoa thường, có thể dùng thêm quy tắc case folding phù hợp.

### Mảng cố định với Unicode

Không nên tạo mảng có một ô cho mọi code point Unicode tại mỗi nút. Các lựa chọn thực tế:

- Ánh xạ tập ký tự thực tế của ứng dụng thành alphabet nhỏ.
- Dùng hash map hoặc ordered map cho nhánh thưa.
- Dùng radix trie/Patricia trie để nén chuỗi cạnh chung và giảm số nút.
- Lưu chuỗi ở dạng byte nếu bài toán định nghĩa rõ thứ tự và ranh giới byte; cần tránh coi byte UTF-8 là ký tự hiển thị.

### Thứ tự từ điển theo locale

Sắp xếp theo code point không nhất thiết cho kết quả như từ điển tiếng Việt. Thứ tự có thể phụ thuộc chuẩn hóa, dấu, hoa/thường và quy tắc collation. Nếu sản phẩm cần thứ tự ngôn ngữ tự nhiên, hãy định nghĩa comparator/collation cụ thể và dùng cùng quy tắc khi chèn, tìm và duyệt.

## 12. Bộ nhớ: số ô cấp phát và overhead

Giả sử trie có N nút, tổng số cạnh là N−1:

| Biểu diễn | Phần lưu cạnh gần đúng | Điểm cần cân nhắc |
| --- | --- | --- |
| Mảng cố định | N × \(\sigma\) ô tham chiếu | Nhiều ô null nếu nhánh thưa |
| Hash map | N−1 mục cạnh + overhead bảng băm tại các nút | Bucket, load factor, object và chi phí cấp phát |
| Balanced ordered map | N−1 mục cạnh + metadata/cấu trúc cân bằng | Mỗi cạnh có thể cần node/parent/child pointer riêng |
| Sorted list | N−1 cặp cạnh trong các mảng động | Ít metadata cây, nhưng chèn/xóa phải dịch mục |

Các con số là mô hình số mục, không phải byte chính xác. Trong Python, mỗi nút, list, dict và tuple đều có overhead đối tượng đáng kể. Với dữ liệu lớn, hãy đo bằng profiler hoặc công cụ theo dõi bộ nhớ trên đúng runtime.

Một trie có thể tiết kiệm lưu trữ tiền tố chung nhưng vẫn dùng nhiều bộ nhớ hơn kỳ vọng nếu mỗi nút chứa một hash map nhỏ. Nếu dữ liệu lớn và alphabet cố định, mảng hoặc cấu trúc compact có thể cải thiện locality; nếu trie rất thưa, hash map hoặc danh sách cạnh thường tiết kiệm hơn.

## 13. Xóa từ và thu hồi nhánh không còn dùng

Khi xóa một từ, không được xóa ngay toàn bộ đường đi của nó. Những nút trên đường đi có thể còn phục vụ từ khác.

Ví dụ trie lưu an, anh và ao:

~~~text
          root
           |
           a
          / \
        n*   o*
        |
        h*
~~~

Khi xóa an:

1. Đi theo a rồi n.
2. Nếu n là terminal, bỏ cờ terminal.
3. Vì n còn cạnh h nên giữ nguyên nút n và nhánh anh.
4. Chỉ prune một nút khi nút đó không terminal và không còn con.

Mã giả:

~~~text
delete(word):
    tìm đường đi và lưu (parent, edge, child) trên stack
    nếu không tới được nút cuối hoặc terminal == false:
        return false

    bỏ terminal ở nút cuối

    duyệt stack từ cuối về đầu:
        nếu child không terminal và không có con:
            xóa edge khỏi parent.children
        ngược lại:
            dừng

    return true
~~~

Chi phí xóa gồm chi phí tìm đường đi O(L) theo biểu diễn cạnh và chi phí xóa cạnh ở mỗi nút được prune. Với mảng cố định, xóa ô là O(1); hash map là O(1) kỳ vọng; balanced ordered map là O(log m); sorted list có thể O(m) do dịch phần tử.

## 14. Lỗi thường gặp

| Lỗi | Hậu quả | Cách tránh |
| --- | --- | --- |
| Dùng mảng lớn cho alphabet rộng | Lãng phí ô trống ở hầu hết nút | Chọn hash/ordered map hoặc alphabet mapping |
| Dùng dict nhưng giả định khóa được duyệt theo alphabet | Gợi ý/autocomplete không có thứ tự từ điển | Sắp xếp khóa hoặc dùng ordered map |
| Nhầm thứ tự chèn với thứ tự khóa | Kết quả thay đổi theo lịch sử nhập dữ liệu | Dùng cấu trúc duy trì thứ tự theo ký tự |
| Cho rằng sorted list chèn O(log m) | Đánh giá thấp chi phí dịch phần tử | Tìm O(log m), nhưng insert/delete O(m) |
| Đánh dấu terminal chỉ khi nút không có con | Mất từ ngắn khi nó cũng là tiền tố từ dài | Lưu cờ terminal độc lập với children |
| Xóa nút ngay khi bỏ một từ | Làm mất nhánh còn được từ khác dùng chung | Chỉ prune nút không terminal và không còn con |
| Dùng index ký tự mà không kiểm tra alphabet | Truy cập sai ô hoặc lỗi chỉ số | Kiểm tra miền ký tự trước khi ánh xạ |
| Coi byte UTF-8 là ký tự | Prefix và độ dài không khớp khái niệm văn bản | Chọn rõ byte/code point/grapheme |
| Bỏ qua Unicode normalization | Hai chuỗi nhìn giống nhưng đi nhánh khác | Chuẩn hóa nhất quán trước insert/search |
| Cho rằng ordered map tự hiểu locale | Thứ tự không giống từ điển ngôn ngữ | Dùng comparator/collation đã định nghĩa |
| Xóa cạnh nhưng quên kiểm tra terminal của nút cha | Làm mất từ ngắn đang kết thúc ở nút cha | Chỉ prune khi nút không terminal và không có con |

## 15. Bài tập tự kiểm tra

### Bài 1 — Chọn mảng hay hash map

Trie lưu từ tiếng Anh viết thường a-z; phần lớn nút có 1–2 cạnh. Bạn chọn biểu diễn nào nếu ưu tiên tiết kiệm bộ nhớ?

**Đáp án:** Hash map hoặc danh sách cạnh thưa thường hợp lý hơn vì chỉ lưu 1–2 cạnh thực tế thay vì 26 ô ở mỗi nút. Nếu ưu tiên tốc độ truy cập tuyệt đối và bộ nhớ không đáng kể, mảng vẫn có thể được cân nhắc.

### Bài 2 — Tra cứu cạnh trong mảng

Với alphabet a-z, index của ký tự f là bao nhiêu nếu a có index 0?

**Đáp án:** ord('f') - ord('a') = 5.

### Bài 3 — Bộ nhớ mảng cố định

Trie có N=10.000 nút, alphabet có \(\sigma=26\). Mảng cố định cấp bao nhiêu ô tham chiếu cho children?

**Đáp án:** \(10.000 \times 26 = 260.000\) ô, chưa tính object và cờ terminal.

### Bài 4 — Ordered map

Một nút có m=16 cạnh. Tra cứu cạnh bằng balanced ordered map cần độ phức tạp bao nhiêu?

**Đáp án:** O(log m), tức O(log 16) mức so sánh theo cận tiệm cận; cụ thể khoảng một số ít bước, tùy cấu trúc.

### Bài 5 — Sorted list

Vì sao tìm cạnh trong sorted list có thể O(log m) nhưng chèn cạnh mới vẫn O(m)?

**Đáp án:** Binary search tìm vị trí trong O(log m), nhưng mảng động phải dịch các phần tử phía sau để tạo chỗ, có thể cần O(m) thao tác.

### Bài 6 — Hash map và thứ tự

Hash map lưu các cạnh b, a, c. Có thể dựa vào thứ tự duyệt để kết luận luôn nhận a, b, c không?

**Đáp án:** Không. Hash map không bảo đảm thứ tự khóa; cần sắp xếp khóa khi duyệt hoặc dùng cấu trúc có thứ tự.

### Bài 7 — Tìm từ hay tìm tiền tố

Trie có từ cart. Nút ứng với tiền tố car tồn tại nhưng terminal=false. starts_with("car") và contains("car") trả kết quả gì?

**Đáp án:** starts_with("car") là true; contains("car") là false vì chưa đánh dấu kết thúc từ.

### Bài 8 — Xóa từ ngắn

Trie lưu an và anh. Khi xóa an, có được xóa nút n không?

**Đáp án:** Không. Bỏ cờ terminal ở nút n, nhưng giữ nút vì nó còn cạnh h phục vụ từ anh.

### Bài 9 — Độ phức tạp tìm chuỗi

Một từ dài L được tìm trong trie dùng hash map. Độ phức tạp kỳ vọng là bao nhiêu?

**Đáp án:** O(L) kỳ vọng, vì mỗi ký tự cần một lần tra cứu cạnh O(1) kỳ vọng.

### Bài 10 — Duyệt từ điển

Bạn cần trả về mọi từ có tiền tố pre theo thứ tự ký tự. Vì sao ordered map thuận tiện hơn hash map?

**Đáp án:** Ordered map duyệt cạnh theo thứ tự mà không cần sắp xếp lại ở mỗi nút. Hash map phải lấy khóa và sort trước khi duyệt.

### Bài 11 — Unicode

Hai chuỗi hiển thị giống nhau nhưng một chuỗi dùng ký tự dựng sẵn, chuỗi kia dùng ký tự cơ sở cộng dấu kết hợp. Vì sao trie có thể coi chúng là hai đường đi khác nhau?

**Đáp án:** Chúng có thể có dãy code point khác nhau. Chuẩn hóa Unicode nhất quán (ví dụ NFC) trước khi insert và search giúp hai biểu diễn tương đương dùng cùng đường đi.

### Bài 12 — Chọn cấu trúc theo truy vấn

Một trie cần tra cứu tiền tố nhanh và thường xuyên xuất danh sách gợi ý theo thứ tự từ điển. Có thể chọn hash map không? Cần thêm chi phí nào?

**Đáp án:** Có thể chọn hash map, nhưng khi duyệt gợi ý phải sắp xếp các cạnh tại những nút được thăm, thêm chi phí O(m log m) cho mỗi nút có m cạnh. Ordered map giúp duyệt theo thứ tự trực tiếp; mảng cố định cũng có thứ tự nếu alphabet nhỏ.

---

**Ghi nhớ:** Mảng cố định cho tra cứu cạnh O(1) nhưng tốn O(\(N\sigma\)) ô; hash map lưu nhánh thưa với O(1) kỳ vọng cho tra cứu/chèn/xóa nhưng không giữ thứ tự; ordered map cho các thao tác cạnh O(log m) và duyệt có thứ tự. Sorted list cũng có thứ tự, nhưng chèn/xóa có thể O(m). Hãy chọn theo kích thước alphabet, mật độ nhánh, nhu cầu autocomplete và thứ tự kết quả; với văn bản Unicode, chuẩn hóa chuỗi và định nghĩa rõ đơn vị ký tự trước khi xây trie.
