# Trie nén và việc gộp chuỗi cạnh một con

Một trie thông thường biểu diễn mỗi ký tự bằng một cạnh hoặc một bước xuống nút kế tiếp. Cách này dễ hiểu nhưng có thể tạo ra nhiều nút chỉ có đúng một con, nhất là khi lưu các từ dài có chung một tiền tố. **Trie nén** (*compressed trie*, thường gọi là radix tree) gộp các chuỗi cạnh trên đường đi thành một nhãn cạnh dài, nhờ đó giảm số nút và số lần chuyển qua nút.

Việc nén phải giữ nguyên ranh giới của từ. Nếu một nút đánh dấu kết thúc một từ, nút đó không thể bị xóa chỉ vì nó có một con: từ ngắn hơn vẫn là một khóa hợp lệ, đồng thời là tiền tố của từ dài hơn. Khi chèn một từ phân nhánh giữa một nhãn cạnh, ta phải tách nhãn tại tiền tố chung dài nhất. Khi xóa một từ, ta xóa dấu kết thúc, loại nhánh không còn từ nào và **gộp lại các cạnh nếu một nút trung gian không kết thúc từ chỉ còn một con**.

Bài thuộc chương **Trie và chỉ mục chuỗi** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Học phần xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; trọng tâm là **bất biến, thao tác và độ phức tạp thời gian/bộ nhớ**. Bài này trình bày biểu diễn trie bằng nhãn cạnh, quy tắc nén nút một con, tách cạnh khi chèn, gộp cạnh khi xóa, truy vấn tiền tố, cài đặt Python và cách kiểm tra bất biến.

## 1. Trie thông thường và vấn đề chuỗi một con

Trie lưu một tập chuỗi bằng cách chia sẻ các tiền tố chung. Với các từ **car**, **cart** và **cat**, trie theo từng ký tự có thể được rút gọn như sau:

~~~text
(root)
  |
  c
  |
  a
 / \
r   t
|
(terminal)
|
t
|
(terminal)
~~~

Sơ đồ trên rút gọn một số nút đánh dấu kết thúc; điểm quan trọng là các ký tự **c** và **a** được chia sẻ. Mỗi đường từ gốc đến một nút terminal tạo thành một từ.

Nếu chỉ lưu một từ dài, chẳng hạn **computer**, trie thông thường có một chuỗi dài các nút chỉ có một con:

~~~text
(root)
  |
  c
  |
  o
  |
  m
  |
  p
  |
  u
  |
  t
  |
  e
  |
  r (terminal)
~~~

Những nút trung gian này không tạo nhánh lựa chọn. Ta có thể gộp toàn bộ chuỗi ký tự thành một cạnh mang nhãn **computer**:

~~~text
(root) -------- "computer" --------> (terminal)
~~~

Trie nén giữ nguyên ngữ nghĩa tìm kiếm nhưng giảm số nút trung gian. Mỗi cạnh chứa một chuỗi không rỗng thay vì đúng một ký tự.

## 2. Biểu diễn trie nén bằng nhãn cạnh

Một nút trie nén thường lưu:

- **terminal:** có hay không một từ kết thúc chính xác tại nút này.
- **children:** các cạnh đi ra; mỗi cạnh có một nhãn chuỗi không rỗng và một nút con.

Ví dụ, với tập từ **car**, **cart**, **cat**:

~~~text
                  (root)
                     |
                    "ca"
                     |
                  (node)
                  /    \
                "r"    "t"
                 |      |
              (car*)  (cat*)
                 |
                "t"
                 |
              (cart*)
~~~

Dấu * biểu thị nút terminal. Nút sau nhãn **ca** không terminal vì **ca** chưa phải từ được lưu; nó có hai nhánh tiếp theo. Nút **car** là terminal và có một con **t**, vì cả **car** lẫn **cart** đều là từ.

Một cách cài đặt thuận tiện là mỗi nút giữ dictionary ánh xạ **ký tự đầu tiên của nhãn** tới cặp (label, child). Do các nhãn cạnh đi ra từ cùng một nút phải bắt đầu bằng các ký tự khác nhau, ký tự đầu đủ để chọn cạnh trong một lần tra cứu dictionary.

### 2.1. Các bất biến của trie nén

Một trie nén hợp lệ cần giữ:

1. Nhãn của mọi cạnh đều là chuỗi không rỗng.
2. Khóa dictionary của cạnh bằng ký tự đầu tiên của nhãn.
3. Từ một nút, không có hai cạnh đi ra bắt đầu bằng cùng một ký tự.
4. Mỗi nút terminal biểu diễn đúng một từ kết thúc tại đường đi tới nút đó.
5. **Mỗi nút không phải gốc, không terminal phải có ít nhất hai con.**
6. Nút terminal có thể có 0, 1 hoặc nhiều con.
7. Gốc là ngoại lệ: gốc có thể không terminal và chỉ có một con.
8. Không có chu trình hoặc một nút được gắn dưới nhiều cha.

Bất biến số 5 là quy tắc nén cốt lõi. Nếu nút trung gian không kết thúc từ mà chỉ có một con, nhãn cạnh đi vào và nhãn cạnh đi ra có thể gộp thành một nhãn dài hơn.

### 2.2. Vì sao nút terminal một con phải được giữ?

Với **car** và **cart**, nút **car** vừa đánh dấu một từ hợp lệ vừa có con đại diện cho phần tiếp theo **t**:

~~~text
(root) -- "car" --> (terminal: car)
                         |
                        "t"
                         |
                    (terminal: cart)
~~~

Nếu gộp xuyên qua nút **car**, ta sẽ mất khả năng nhận biết rằng **car** là một từ hoàn chỉnh. Vì vậy, chỉ gộp nút **không terminal** có đúng một con; không gộp nút terminal, kể cả khi nó chỉ có một con.

## 3. Tiền tố chung dài nhất (longest common prefix)

Khi chèn một từ mới, đường đi có thể trùng một phần với nhãn cạnh hiện có. Ta cần tìm độ dài tiền tố chung dài nhất giữa phần chuỗi còn lại và nhãn cạnh.

Ví dụ:

- Chuỗi còn lại: **cart**
- Nhãn cạnh hiện có: **carpet**
- Tiền tố chung dài nhất: **car**
- Phần còn lại của chuỗi mới: **t**
- Phần còn lại của nhãn cũ: **pet**

Ta tách cạnh **carpet** thành:

~~~text
Trước:
(parent) -- "carpet" --> (child)

Sau:
(parent) -- "car" --> (middle)
                       /    \
                    "pet"   "t"
                      |      |
                   (old)   (new terminal)
~~~

Nút giữa có hai con nên thỏa bất biến nén. Nếu một chuỗi kết thúc ngay tại điểm tách, nút giữa được đánh dấu terminal thay vì thêm cạnh mới.

### 3.1. Hàm tìm tiền tố chung

Với hai chuỗi a và b, tìm số ký tự liên tiếp giống nhau từ đầu:

~~~python
def common_prefix_length(a, b):
    i = 0
    limit = min(len(a), len(b))

    while i < limit and a[i] == b[i]:
        i += 1

    return i
~~~

Hàm có thời gian O(min(len(a), len(b))) và bộ nhớ phụ O(1).

## 4. Tìm kiếm chính xác một từ

Để tìm từ w:

1. Bắt đầu tại gốc, đặt phần còn lại là w.
2. Chọn cạnh có ký tự đầu trùng ký tự đầu của phần còn lại.
3. Nhãn cạnh phải khớp **toàn bộ** phần đầu của chuỗi còn lại.
4. Nếu nhãn chỉ khớp một phần rồi dừng, từ không tồn tại chính xác.
5. Nếu khớp toàn bộ nhãn, bỏ phần nhãn khỏi chuỗi còn lại và đi tới nút con.
6. Khi chuỗi còn lại rỗng, chỉ trả về true nếu nút hiện tại terminal.

Ví dụ trie có **computer**:

- Tìm **computer**: đi hết nhãn và tới nút terminal, kết quả true.
- Tìm **comp**: chuỗi kết thúc giữa nhãn **computer**, kết quả false.
- Tìm **computation**: nhãn **computer** không khớp toàn bộ phần đầu, kết quả false.
- Tìm **compute**: nếu chỉ có **computer**, đây là tiền tố nhưng chưa phải từ hoàn chỉnh, kết quả false.

**Kết thúc giữa một cạnh không có nghĩa từ đó tồn tại.** Nó chỉ cho biết chuỗi là tiền tố của một từ đã lưu.

## 5. Truy vấn tiền tố có thể kết thúc giữa nhãn cạnh

Truy vấn tiền tố có semantics khác tìm kiếm chính xác. Nếu muốn biết có từ nào bắt đầu bằng **comp**, trie có cạnh **computer** thì câu trả lời là có, dù **comp** kết thúc giữa nhãn cạnh.

Ví dụ:

~~~text
(root) -- "computer" --> (terminal)
~~~

- contains(**comp**) = false.
- starts_with(**comp**) = true.
- contains(**computer**) = true.
- starts_with(**computer**) = true.

Trong lúc kiểm tra tiền tố, nếu toàn bộ chuỗi truy vấn khớp với phần đầu của nhãn cạnh, ta có thể trả true ngay. Không cần có nút riêng tại đúng vị trí cuối tiền tố.

Quy tắc này rất hữu ích cho autocomplete, tìm kiếm theo prefix và định tuyến theo tiền tố.

## 6. Chèn từ mới: ba trường hợp

Khi chèn từ w tại nút hiện tại, xét cạnh có ký tự đầu giống w.

### 6.1. Không có cạnh phù hợp

Nếu không có cạnh bắt đầu bằng ký tự đầu của phần còn lại, thêm một cạnh mang toàn bộ phần còn lại và trỏ tới nút terminal mới.

~~~text
Trước:
(parent)

Chèn "dog"

Sau:
(parent) -- "dog" --> (terminal)
~~~

Không cần tạo từng nút cho d, o, g.

### 6.2. Nhãn cạnh khớp hoàn toàn

Nếu phần còn lại bắt đầu bằng toàn bộ nhãn cạnh, đi tới nút con và tiếp tục xử lý phần chuỗi chưa tiêu thụ.

Nếu chuỗi mới kết thúc tại nút con:
- Nếu nút đã terminal, từ đã tồn tại; không tăng số từ.
- Nếu chưa terminal, đánh dấu terminal để thêm từ mới.

Ví dụ đang có **computer**, chèn **computer** lần nữa không tạo thêm từ. Chèn **compute** không đi vào trường hợp khớp hoàn toàn vì chuỗi mới ngắn hơn nhãn cạnh; cần tách cạnh.

### 6.3. Chỉ khớp một phần: tách cạnh

Gọi p là tiền tố chung dài nhất, old_suffix là phần còn lại của nhãn cũ và new_suffix là phần còn lại của chuỗi mới.

Thay cạnh cũ bằng cạnh p tới nút giữa:

- Gắn old_suffix từ nút giữa tới cây con cũ.
- Nếu new_suffix không rỗng, thêm cạnh new_suffix tới nút terminal mới.
- Nếu new_suffix rỗng, đánh dấu nút giữa terminal.

Ví dụ chèn **car** vào trie chỉ có **cart**:

~~~text
Trước:
(root) -- "cart" --> (terminal)

Sau:
(root) -- "car" --> (terminal)
                       |
                      "t"
                       |
                   (terminal)
~~~

Nút mới ở cuối **car** là terminal và có một con. Đây là trường hợp hợp lệ, không được nén nút đó.

## 7. Xóa từ: bỏ terminal, prune và gộp cạnh

Xóa một từ w có ba giai đoạn:

1. Tìm chính xác đường đi của w; nếu chuỗi kết thúc giữa một nhãn cạnh hoặc nút cuối không terminal, từ không tồn tại.
2. Bỏ dấu terminal tại nút kết thúc.
3. Đi ngược lên các cạnh đã đi:
   - Nếu nút con không terminal và không có con, xóa cạnh đi tới nó.
   - Nếu nút con không terminal và chỉ còn một con, gộp nhãn cạnh đi vào với nhãn cạnh đi ra.
   - Nếu nút con terminal hoặc có từ hai con trở lên, giữ nguyên.

Ví dụ trước khi xóa **cart**:

~~~text
(root) -- "car" --> (terminal: car)
                         |
                        "t"
                         |
                    (terminal: cart)
~~~

Sau khi xóa **cart**, nút terminal cuối bị bỏ. Nút **car** vẫn terminal nên được giữ lại, nhưng không còn con:

~~~text
(root) -- "car" --> (terminal: car)
~~~

Ngược lại, nếu chỉ có **cart** và xóa **car** (mà **car** chưa terminal), không có gì thay đổi. Nếu **car** là terminal và xóa **car** trong khi **cart** còn tồn tại, nút **car** mất terminal nhưng chỉ còn một con **t**; hai nhãn được gộp thành **cart**.

### 7.1. Vì sao phải gộp từ dưới lên?

Sau khi xóa terminal ở sâu nhất, một nút cha có thể trở thành nút không terminal một con. Ta chỉ biết điều đó sau khi đã sửa cây con bên dưới. Vì vậy việc prune và nén diễn ra khi đệ quy quay lui hoặc khi đi ngược theo đường tìm kiếm.

Gộp từ trên xuống có thể bỏ qua việc một nút chỉ trở thành unary sau khi nhánh con đã bị xóa.

### 7.2. Gốc là ngoại lệ

Gốc không có cạnh đi vào để gộp với cạnh con. Vì vậy gốc được phép chỉ có một con và không terminal. Không tạo một nút gốc mới chỉ để nén cạnh duy nhất; có thể giữ gốc ổn định và để nhãn cạnh đầu tiên chứa toàn bộ chuỗi.

Nếu gốc terminal, điều đó biểu diễn chuỗi rỗng đã được lưu. Xóa chuỗi rỗng chỉ bỏ terminal ở gốc; không xóa các nhánh khác.

## 8. Cài đặt Python: Radix Trie

Ví dụ dùng dictionary ánh xạ ký tự đầu tới (nhãn cạnh, nút con). Các nhãn là chuỗi Python; trie hỗ trợ cả chuỗi rỗng như một từ hợp lệ.

~~~python
class TrieNode:
    def __init__(self, terminal=False):
        self.terminal = terminal
        # first_char -> (edge_label, child_node)
        self.children = {}


class RadixTrie:
    def __init__(self):
        self.root = TrieNode()
        self.size = 0

    @staticmethod
    def _lcp_length(a, b):
        i = 0
        limit = min(len(a), len(b))
        while i < limit and a[i] == b[i]:
            i += 1
        return i

    def insert(self, word):
        if not isinstance(word, str):
            raise TypeError("word phải là chuỗi")

        node = self.root
        remaining = word

        while remaining:
            entry = node.children.get(remaining[0])

            # Không có cạnh cùng ký tự đầu: thêm phần còn lại.
            if entry is None:
                node.children[remaining[0]] = (
                    remaining,
                    TrieNode(terminal=True),
                )
                self.size += 1
                return True

            label, child = entry
            common = self._lcp_length(remaining, label)

            # Toàn bộ nhãn cạnh khớp; đi sâu hơn.
            if common == len(label):
                remaining = remaining[common:]
                node = child
                continue

            # Chỉ khớp một phần: tách cạnh cũ.
            prefix = label[:common]
            old_suffix = label[common:]
            middle = TrieNode()

            node.children[prefix[0]] = (prefix, middle)
            middle.children[old_suffix[0]] = (old_suffix, child)

            if common == len(remaining):
                # Từ mới kết thúc ngay tại nút giữa.
                middle.terminal = True
            else:
                new_suffix = remaining[common:]
                middle.children[new_suffix[0]] = (
                    new_suffix,
                    TrieNode(terminal=True),
                )

            self.size += 1
            return True

        # Chuỗi đã tiêu thụ hết tại node hiện tại.
        if node.terminal:
            return False

        node.terminal = True
        self.size += 1
        return True

    def contains(self, word):
        if not isinstance(word, str):
            raise TypeError("word phải là chuỗi")

        node = self.root
        remaining = word

        while remaining:
            entry = node.children.get(remaining[0])
            if entry is None:
                return False

            label, child = entry
            if not remaining.startswith(label):
                return False

            remaining = remaining[len(label):]
            node = child

        return node.terminal

    def starts_with(self, prefix):
        if not isinstance(prefix, str):
            raise TypeError("prefix phải là chuỗi")

        if prefix == "":
            return self.size > 0

        node = self.root
        remaining = prefix

        while remaining:
            entry = node.children.get(remaining[0])
            if entry is None:
                return False

            label, child = entry
            common = self._lcp_length(remaining, label)

            # Toàn bộ prefix khớp, kể cả khi kết thúc giữa edge.
            if common == len(remaining):
                return True

            # Có mismatch trước khi tiêu thụ hết một trong hai.
            if common < len(label):
                return False

            remaining = remaining[len(label):]
            node = child

        return True

    def _delete_from(self, node, remaining):
        if remaining == "":
            if not node.terminal:
                return False
            node.terminal = False
            return True

        entry = node.children.get(remaining[0])
        if entry is None:
            return False

        label, child = entry

        # Từ cần xóa phải đi hết nhãn cạnh.
        if not remaining.startswith(label):
            return False

        removed = self._delete_from(child, remaining[len(label):])
        if not removed:
            return False

        # Nén lại cạnh sau khi sửa cây con.
        if not child.terminal:
            if len(child.children) == 0:
                del node.children[label[0]]

            elif len(child.children) == 1:
                merged_label = label
                merged_node = child

                # Gộp cả chuỗi unary nếu có nhiều mức liên tiếp.
                while (
                    not merged_node.terminal
                    and len(merged_node.children) == 1
                ):
                    next_label, next_node = next(
                        iter(merged_node.children.values())
                    )
                    merged_label += next_label
                    merged_node = next_node

                if (
                    not merged_node.terminal
                    and len(merged_node.children) == 0
                ):
                    del node.children[label[0]]
                else:
                    node.children[label[0]] = (
                        merged_label,
                        merged_node,
                    )

        return True

    def delete(self, word):
        if not isinstance(word, str):
            raise TypeError("word phải là chuỗi")

        removed = self._delete_from(self.root, word)
        if removed:
            self.size -= 1
        return removed

    def iter_words(self):
        # Duyệt từ điển theo thứ tự từ điển.
        stack = [(self.root, "")]

        while stack:
            node, prefix = stack.pop()

            if node.terminal:
                yield prefix

            for first_char in sorted(node.children, reverse=True):
                label, child = node.children[first_char]
                stack.append((child, prefix + label))

    def validate(self):
        seen = set()
        terminal_count = 0
        stack = [(self.root, True)]

        while stack:
            node, is_root = stack.pop()

            if not isinstance(node, TrieNode):
                return False

            identity = id(node)
            if identity in seen:
                return False
            seen.add(identity)

            if not isinstance(node.children, dict):
                return False

            if node.terminal:
                terminal_count += 1

            # Nút không phải root, không terminal không được unary
            # hoặc là lá chết.
            if not is_root and not node.terminal:
                if len(node.children) < 2:
                    return False

            for first_char, entry in node.children.items():
                if not isinstance(first_char, str) or len(first_char) != 1:
                    return False

                if not isinstance(entry, tuple) or len(entry) != 2:
                    return False

                label, child = entry
                if not isinstance(label, str) or label == "":
                    return False
                if label[0] != first_char:
                    return False
                if not isinstance(child, TrieNode):
                    return False

                stack.append((child, False))

        return terminal_count == self.size
~~~

### 8.1. Vì sao insert phải tách cạnh trước khi thêm nhánh?

Dictionary của nút chỉ có một cạnh cho mỗi ký tự đầu. Nếu nhãn cũ là **cart** và cần chèn **cat**, cả hai bắt đầu bằng **c** nhưng khác nhau sau **ca**. Không thể đặt hai cạnh **cart** và **cat** cùng dưới gốc vì chúng có cùng ký tự đầu; phải tạo nút giữa sau nhãn chung **ca**, rồi từ đó mới có hai cạnh **r** và **t**.

### 8.2. Vì sao delete không gộp nút terminal?

Trong code, điều kiện nén luôn kiểm tra **not child.terminal**. Một nút terminal đại diện cho một từ đã lưu. Dù chỉ có một con, nó vẫn là ranh giới của một khóa và phải được giữ lại.

## 9. Ví dụ chèn, tìm kiếm tiền tố và xóa

~~~python
trie = RadixTrie()

for word in ["car", "cart", "cat", "dog", "do", ""]:
    assert trie.insert(word) is True

assert trie.size == 6
assert trie.validate()

# Tìm chính xác.
assert trie.contains("car")
assert trie.contains("cart")
assert trie.contains("cat")
assert trie.contains("do")
assert trie.contains("dog")
assert trie.contains("")
assert not trie.contains("ca")
assert not trie.contains("comp")

# Tìm tiền tố; prefix có thể kết thúc giữa edge.
trie2 = RadixTrie()
trie2.insert("computer")

assert trie2.starts_with("comp")
assert trie2.starts_with("computer")
assert not trie2.contains("comp")
assert not trie2.starts_with("computation")

# Xóa từ dài, giữ lại từ ngắn là tiền tố.
assert trie.delete("cart")
assert trie.contains("car")
assert not trie.contains("cart")
assert trie.validate()

# Xóa từ ngắn, nén đường unary còn lại.
assert trie.delete("car")
assert trie.validate()
assert trie.contains("cat")

assert sorted(trie.iter_words()) == ["", "cat", "do", "dog"]
~~~

Trong ví dụ, xóa **cart** không làm mất **car**. Xóa **car** sau đó cho phép gộp lại đường dẫn nếu nút trung gian trở thành nonterminal một con. Các từ **cat**, **do**, **dog** và chuỗi rỗng vẫn tồn tại.

### 9.1. Kiểm tra split khi một từ là tiền tố của từ khác

~~~python
prefix_trie = RadixTrie()

assert prefix_trie.insert("foobar")
assert prefix_trie.starts_with("foo")
assert not prefix_trie.contains("foo")

assert prefix_trie.insert("foo")
assert prefix_trie.contains("foo")
assert prefix_trie.contains("foobar")
assert prefix_trie.validate()

# Xóa từ ngắn: nút terminal unary phải được nén đi.
assert prefix_trie.delete("foo")
assert not prefix_trie.contains("foo")
assert prefix_trie.contains("foobar")
assert prefix_trie.validate()
~~~

Khi chèn **foo** vào cạnh **foobar**, cạnh được tách tại **foo**; nút giữa trở thành terminal và có một con **bar**. Khi xóa **foo**, nút giữa mất terminal và còn một con, nên nhãn **foo** và **bar** được gộp thành **foobar**.

## 10. Duyệt và autocomplete

Để liệt kê mọi từ, duyệt từ gốc và nối nhãn cạnh trên đường đi. Khi tới node terminal, chuỗi tích lũy là một từ.

Nếu chỉ cần autocomplete cho prefix p:

1. Tìm vị trí p trong trie.
2. Nếu p kết thúc giữa một cạnh, hoàn tất phần còn lại của nhãn cạnh để có tiền tố đầy đủ tại nút con.
3. Duyệt các nút terminal trong cây con đó.
4. Trả về các từ với tiền tố p.

Nếu cần giới hạn kết quả, có thể dừng sau k từ. Chi phí ngoài phần tìm prefix phụ thuộc tổng độ dài chuỗi thực sự được xuất.

Trie nén đặc biệt hữu ích khi nhiều từ chia sẻ tiền tố dài, vì nhãn cạnh giữ cả đoạn chung. Tuy nhiên, nếu cần gợi ý sau từng ký tự, cần nhớ vị trí truy vấn có thể nằm giữa nhãn cạnh; API có thể biểu diễn vị trí bằng (edge, offset) thay vì chỉ một node.

## 11. Độ phức tạp thời gian

Gọi m là độ dài chuỗi truy vấn. Với dictionary tra cứu trung bình O(1) theo ký tự đầu và so sánh ký tự trên nhãn cạnh:

| Thao tác | Chi phí thường dùng | Ghi chú |
| --- | --- | --- |
| Tìm chính xác | O(m) | Mỗi ký tự truy vấn được đối chiếu trên đường đi |
| Tìm tiền tố | O(m) | Có thể kết thúc giữa nhãn cạnh |
| Chèn | O(m) theo mô hình ký tự | Có thể tách một cạnh tại tiền tố chung |
| Xóa | O(m) theo mô hình ký tự | Có thể prune/gộp trên đường đi |
| Tìm tiền tố chung | O(min(m, edge length)) | So sánh từ đầu hai chuỗi |
| Liệt kê k kết quả | O(m + output length) | Bỏ qua nhánh không liên quan |

Trong cài đặt Python dùng string slicing và nối chuỗi, tạo nhãn mới có thể sao chép thêm ký tự. Một lần split hoặc merge có thể tốn O(L_edge) cho nhãn bị sao chép, trong đó L_edge là độ dài nhãn đó. Nếu dùng string view/substring không sao chép hoặc biểu diễn nhãn bằng khoảng chỉ số trong buffer, có thể giảm chi phí sao chép; khi phân tích thực tế cần tính cả chi phí lưu nhãn.

### 11.1. Trie thường và trie nén

Nếu alphabet có kích thước σ và lưu tổng cộng S ký tự qua các từ:

- Trie thường có thể có O(S) nút ký tự.
- Trie nén giảm mạnh số nút unary; số nút phân nhánh và terminal thường O(k), với k là số từ phân biệt.
- Tổng chiều dài nhãn cạnh vẫn có thể O(S); nén giảm overhead nút và con trỏ chứ không xóa thông tin ký tự.

Nếu mỗi node dùng mảng σ con trỏ cố định, bộ nhớ có thể O(σ · số nút). Dùng dictionary/map thưa phù hợp hơn khi alphabet lớn hoặc số nhánh tại mỗi node ít.

### 11.2. Chi phí so sánh và bảng chữ cái

Nếu children là dictionary theo ký tự đầu, chọn cạnh thường O(1) kỳ vọng. Nếu dùng danh sách cạnh phải quét O(d) nhánh tại node có d con; nếu dùng mảng theo alphabet, truy cập O(1) nhưng có thể tốn O(σ) ô cho mỗi node.

Đối với Unicode, Python so sánh theo code point của chuỗi; chuẩn hóa Unicode (ví dụ NFC/NFD), phân biệt hoa thường và quy tắc locale là quyết định ở tầng ứng dụng. Trie không tự động coi hai cách mã hóa tương đương là cùng một từ.

## 12. Vì sao trie nén tiết kiệm bộ nhớ?

Trie thường có một nút cho mỗi tiền tố/ký tự trung gian. Với một từ dài L, có thể cần O(L) nút. Trie nén gộp các đoạn không có điểm phân nhánh, nên một chuỗi dài có thể chỉ cần một cạnh.

Ví dụ nhiều chuỗi có chung tiền tố dài có thể chia sẻ nhãn cạnh đầu, thay vì lặp lại các nút cho từng ký tự của tiền tố đó.

Tuy nhiên, trie nén không bảo đảm luôn dùng ít bộ nhớ hơn trong mọi trường hợp:
- Mỗi cạnh cần lưu nhãn chuỗi.
- Mỗi nút vẫn có overhead object và dictionary.
- Nếu các từ phân nhánh ở gần như mọi ký tự, số nút vẫn lớn.
- Sao chép nhãn khi split/merge có thể tốn bộ nhớ tạm.

Lợi ích lớn nhất là giảm số nút trung gian và pointer traversal trên các đoạn tuyến tính.

## 13. Các biến thể liên quan

- **Radix tree:** tên thường dùng cho trie có nhãn cạnh là chuỗi hoặc đoạn bit; compressed trie cho chuỗi ký tự là một dạng radix tree.
- **Patricia trie:** họ cấu trúc trie nén, thường dùng cho bit string hoặc khóa có biểu diễn nhị phân; chi tiết cách bỏ nút một nhánh tùy biến thể.
- **Adaptive Radix Tree (ART):** thay đổi cách lưu nhánh theo số con tại node để cân bằng bộ nhớ và tốc độ tra cứu.
- **Ternary search trie:** mỗi nút thường so sánh một ký tự với nhánh nhỏ hơn/bằng/lớn hơn; đây không phải cùng cách nén nhãn cạnh.
- **Suffix trie/tree:** lập chỉ mục các hậu tố của một chuỗi; mục tiêu và kích thước khác với trie lưu tập từ.

Không nên dùng tên Patricia, radix tree và ART như thể chúng luôn là một implementation giống hệt nhau. Chúng chia sẻ ý tưởng nén đường unary nhưng có cách biểu diễn và bảo đảm riêng.

## 14. Kiểm tra bất biến và các ca lỗi

Một validator cho compressed trie nên kiểm tra:

1. Nhãn cạnh không rỗng.
2. Khóa map khớp ký tự đầu nhãn.
3. Không có hai cạnh cùng ký tự đầu từ một node.
4. Node không phải root, không terminal không có đúng một con hoặc không có con.
5. Node terminal có thể có một con.
6. Root được miễn quy tắc unary.
7. Không có chu trình hoặc node dùng chung.
8. Số node terminal bằng bộ đếm size.
9. Duyệt các từ cho ra đúng tập từ mong muốn.

Code validate ở mục 8 kiểm tra cấu trúc và số terminal. Để kiểm tra nội dung, so sánh kết quả iter_words với một set tham chiếu sau từng thao tác.

### 14.1. Các phản ví dụ cần có

- Chèn một từ là tiền tố của nhãn cạnh.
- Chèn hai từ phân nhánh ở ký tự đầu, giữa nhãn và cuối nhãn.
- Xóa từ ngắn trong khi từ dài có cùng tiền tố vẫn tồn tại.
- Xóa từ dài trong khi từ ngắn là tiền tố vẫn tồn tại.
- Xóa một nhánh khiến nút cha trở thành unary.
- Xóa tất cả từ nhưng giữ trie rỗng hợp lệ.
- Lưu chuỗi rỗng.
- Prefix query kết thúc giữa nhãn cạnh.
- Nhiều từ có ký tự Unicode hoặc ký tự ngoài ASCII.
- Từ trùng được chèn nhiều lần nhưng size chỉ tăng một lần.

## 15. Những lỗi thường gặp

1. **Gộp mọi nút có một con.** Nút terminal một con phải được giữ để bảo toàn từ là tiền tố.
2. **Không tách cạnh khi chèn phân nhánh.** Hai nhãn cùng ký tự đầu không thể là hai cạnh riêng trong biểu diễn map theo ký tự đầu.
3. **Tách cạnh sai tại LCP.** Phần nhãn cũ và phần từ mới phải bắt đầu từ cùng nút giữa nhưng có ký tự đầu khác nhau.
4. **Quên đánh dấu terminal khi từ mới kết thúc tại điểm split.** Từ ngắn sẽ bị mất.
5. **Đánh dấu terminal cho mọi nút kết thúc đường tìm prefix.** Prefix không nhất thiết là từ đã lưu.
6. **Tìm chính xác chấp nhận kết thúc giữa edge.** Phải tới nút terminal đúng.
7. **Prefix search bắt buộc phải tới node.** Prefix có thể kết thúc giữa nhãn cạnh.
8. **Xóa mà không prune nhánh rỗng.** Cây giữ các nhánh không đại diện cho từ nào.
9. **Xóa mà không nén unary node.** Trie dần trở lại dạng không nén và tăng overhead.
10. **Gộp qua nút terminal.** Làm mất ranh giới của từ ngắn.
11. **Gộp root với con duy nhất mà không có quy ước.** Root là điểm bắt đầu ổn định, không có nhãn cạnh đi vào.
12. **Không cập nhật bộ đếm từ khi insert trùng hoặc delete thất bại.** size sẽ lệch số terminal thật.
13. **Dùng nhãn cạnh rỗng.** Có thể tạo vòng lặp không tiêu thụ ký tự và làm search sai.
14. **Giả định Unicode đã chuẩn hóa.** Hai chuỗi nhìn giống nhau có thể có dãy code point khác nhau.
15. **Bỏ qua chi phí sao chép chuỗi khi split/merge.** Độ phức tạp thực tế của string slicing/concatenation phụ thuộc độ dài nhãn.

## 16. Bài tập tự luyện và gợi ý

**Bài 1.** Trie nén chỉ chứa **network**. Cấu trúc tối giản có bao nhiêu cạnh từ root tới terminal?

*Gợi ý:* Một cạnh mang toàn bộ nhãn **network**.

**Bài 2.** Trie chứa **car** và **cart**. Vì sao nút biểu diễn **car** phải giữ dù chỉ có một con?

*Gợi ý:* Nó đánh dấu một từ hoàn chỉnh; gộp qua nút này sẽ làm mất từ **car**.

**Bài 3.** Trie có cạnh **compression**. Chèn **compact**. Tiền tố chung dài nhất là gì và cạnh được tách thế nào?

*Gợi ý:* **comp** là tiền tố chung; tạo nút giữa sau **comp**, hai cạnh tiếp theo là **ression** và **act**.

**Bài 4.** Tìm chính xác **comp** trong trie chỉ lưu **computer** trả gì? Tìm tiền tố **comp** trả gì?

*Gợi ý:* contains trả false vì kết thúc giữa edge; starts_with trả true.

**Bài 5.** Khi xóa **cart** khỏi trie chứa **car** và **cart**, điều gì còn lại?

*Gợi ý:* Terminal của **cart** bị bỏ; nút **car** vẫn terminal và được giữ.

**Bài 6.** Khi xóa **car** khỏi trie chứa **car** và **cart**, có thể gộp nhãn nào?

*Gợi ý:* Nút **car** mất terminal, còn một con **t**; gộp nhãn đi vào với **t** thành **cart**.

**Bài 7.** Một nút không terminal có hai con nhưng một con là nhánh không terminal không có con. Cấu trúc có hợp lệ không?

*Gợi ý:* Không. Nhánh chết phải được prune; mỗi từ phải kết thúc tại terminal.

**Bài 8.** Vì sao không cần tạo node riêng khi prefix query kết thúc giữa nhãn cạnh?

*Gợi ý:* Toàn bộ prefix đã khớp với phần đầu nhãn; mọi từ dưới cạnh đó đều chia sẻ prefix này.

**Bài 9.** Trie lưu 1000 từ, số node terminal là bao nhiêu nếu mỗi từ là duy nhất?

*Gợi ý:* Có 1000 node terminal, kể cả trường hợp một từ là tiền tố của từ khác; root có thể terminal nếu lưu chuỗi rỗng.

**Bài 10.** Sau một chuỗi insert/delete, validator báo cấu trúc hợp lệ nhưng danh sách từ khác mô hình tham chiếu. Cần kết luận gì?

*Gợi ý:* Bất biến cấu trúc chưa đủ; có thể đã mất hoặc thêm sai từ. Cần so sánh nội dung và tìm thao tác làm lệch tập từ.

## 17. Ghi nhớ trọng tâm

- Trie nén gộp các đoạn đường đi chỉ có một nhánh thành **nhãn cạnh dài**, giảm số nút trung gian.
- Mỗi cạnh có nhãn không rỗng; các cạnh đi ra từ cùng một nút có ký tự đầu khác nhau.
- **Nút không phải root, không terminal phải có ít nhất hai con** trong trie đã nén hoàn toàn.
- Nút terminal có thể có một con vì nó đánh dấu một từ là tiền tố của từ dài hơn.
- Khi chèn, tìm tiền tố chung dài nhất và tách nhãn cạnh nếu chuỗi mới phân nhánh hoặc kết thúc giữa cạnh.
- Khi xóa, bỏ terminal, prune nhánh rỗng và gộp cạnh qua nút unary không terminal từ dưới lên.
- Tìm chính xác phải kết thúc tại terminal; truy vấn prefix có thể kết thúc giữa nhãn cạnh.
- Root là ngoại lệ vì không có cạnh đi vào để gộp.
- Với map theo ký tự đầu, tìm kiếm và prefix query thường O(m) theo độ dài chuỗi; Python slicing/concatenation có thể thêm chi phí sao chép nhãn.
- Validator cần kiểm tra nhãn, ký tự đầu, nút unary, terminal count, chu trình và nội dung so với mô hình tham chiếu.

Trie nén tiết kiệm nút bằng cách gộp đường đi tuyến tính, nhưng chỉ đúng khi vẫn giữ ranh giới của mọi từ. Hãy nhớ quy tắc cốt lõi: **gộp nút trung gian không terminal có một con; giữ nút terminal dù nó chỉ có một con**. Khi chèn, tách tại tiền tố chung dài nhất; khi xóa, prune và gộp lại từ dưới lên.
