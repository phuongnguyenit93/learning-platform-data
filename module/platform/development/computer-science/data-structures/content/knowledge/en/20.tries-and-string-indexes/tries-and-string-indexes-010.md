# Cây hậu tố và biểu diễn các hậu tố bằng đoạn của chuỗi gốc

**Cây hậu tố** (*suffix tree*) là một trie nén chứa tất cả hậu tố của một chuỗi. Thay vì sao chép chuỗi ký tự trên từng cạnh, ta có thể lưu mỗi nhãn cạnh bằng một cặp chỉ số **[start, end)** tham chiếu trực tiếp vào chuỗi gốc đã thêm ký hiệu kết thúc. Cách biểu diễn này giữ số nút ở mức O(n), dù tổng độ dài tất cả hậu tố là O(n²). Sau khi xây dựng chỉ mục, ta có thể kiểm tra một mẫu con, tìm các vị trí xuất hiện và giải các bài toán như tìm chuỗi con lặp dài nhất.

Bài thuộc chương **Trie và chỉ mục chuỗi** của module **COMPUTER_SCIENCE_DATA_STRUCTURES**. Ta sẽ bắt đầu từ suffix trie chưa nén, hiểu vì sao cần ký hiệu kết thúc duy nhất, nén các đường một nhánh thành cạnh, biểu diễn nhãn cạnh bằng đoạn chuỗi gốc, rồi cài đặt một phiên bản xây dựng đơn giản bằng Python. Bài cũng phân tích tìm kiếm mẫu, truy vấn vị trí, chuỗi con lặp, so sánh với suffix array và những giới hạn của cách dựng đơn giản.

## 1. Hậu tố của một chuỗi là gì?

Với chuỗi S có độ dài n, **hậu tố** bắt đầu tại vị trí i là phần chuỗi từ i đến cuối:

\[
S[i:n],\quad 0\le i<n.
\]

Ví dụ với chuỗi `banana`:

| Vị trí bắt đầu i | Hậu tố S[i:n] |
| ---: | --- |
| 0 | banana |
| 1 | anana |
| 2 | nana |
| 3 | ana |
| 4 | na |
| 5 | a |

Có n hậu tố không rỗng. Nếu tính cả hậu tố rỗng S[n:n], ta có n + 1 hậu tố; trong suffix tree, một cách chuẩn là thêm một ký hiệu kết thúc riêng rồi lưu tất cả n + 1 hậu tố của chuỗi đã mở rộng.

Hậu tố rất hữu ích vì mọi chuỗi con của S đều là **tiền tố của ít nhất một hậu tố**. Cụ thể, chuỗi con bắt đầu ở i và kết thúc trước j là tiền tố của hậu tố S[i:n]. Do đó, nếu xây dựng chỉ mục cho mọi hậu tố, ta có thể tìm một mẫu con bằng cách đi theo các ký tự của mẫu từ gốc.

## 2. Từ trie của các hậu tố đến suffix tree

Nếu chèn mọi hậu tố vào một trie ký tự thông thường, mỗi cạnh chỉ mang một ký tự:

~~~text
Các hậu tố của "aba$":

aba$
ba$
a$
$

Trie ký tự:
root
├── "$"
├── "a"
│   ├── "$"
│   └── "b" ── "a" ── "$"
└── "b" ── "a" ── "$"
~~~

Trie này chia sẻ các tiền tố chung, nhưng có thể chứa rất nhiều nút trung gian chỉ có một con. Với chuỗi dài n, tổng độ dài tất cả hậu tố là:

\[
n+(n-1)+\dots+1=\frac{n(n+1)}2=O(n^2).
\]

Một trie không nén có thể cần O(n²) nút trong trường hợp xấu nhất. **Suffix tree** nén mọi đường liên tiếp mà nút trung gian chỉ có một con thành một cạnh mang nhiều ký tự.

~~~text
Trie nén:

root
├── "$"
├── "a"
│   ├── "$"
│   └── "ba$"
└── "ba$"
~~~

Hình trên chỉ minh họa ý tưởng nén; cấu trúc cụ thể phụ thuộc tập hậu tố. Trong suffix tree chuẩn, mỗi cạnh có nhãn không rỗng, các nhánh đi ra từ cùng một nút bắt đầu bằng ký tự khác nhau, và mỗi hậu tố kết thúc tại một lá riêng.

Với n hậu tố cộng ký hiệu kết thúc, suffix tree có O(n) lá và O(n) nút nội bộ. Vì vậy tổng số nút và cạnh là **O(n)**.

## 3. Vì sao cần ký hiệu kết thúc duy nhất?

Giả sử chuỗi là `banana`. Một hậu tố có thể là tiền tố của hậu tố khác nếu không có ký hiệu kết thúc riêng. Ta thêm một ký hiệu **sentinel** không xuất hiện trong chuỗi, thường ký hiệu `$`:

~~~text
S = banana
T = banana$

Các hậu tố của T:
banana$
anana$
nana$
ana$
na$
a$
$
~~~

Ký hiệu `$` chỉ xuất hiện một lần và đứng cuối. Không hậu tố nào của T là tiền tố của một hậu tố khác, nên mỗi hậu tố kết thúc tại một lá riêng. Ký hiệu này cũng giúp phân biệt phần dữ liệu thật với điểm kết thúc.

Trong mã Python ở bài này, ta dùng ký tự `\0` làm sentinel và yêu cầu đầu vào không chứa ký tự đó. Nếu ứng dụng cho phép mọi ký tự Unicode hoặc dữ liệu nhị phân tùy ý, có thể biểu diễn chuỗi dưới dạng dãy mã nguyên và dùng một giá trị sentinel ngoài miền dữ liệu thay vì giả định một ký tự cụ thể.

**Không đưa sentinel vào kết quả người dùng:** nó chỉ phục vụ cấu trúc chỉ mục. Khi trả vị trí xuất hiện, bỏ lá đại diện cho hậu tố chỉ gồm sentinel.

## 4. Mỗi cạnh là một đoạn của chuỗi gốc

Nếu lưu nguyên văn nhãn cạnh, cùng một đoạn ký tự có thể bị sao chép nhiều lần. Thay vào đó, suffix tree giữ một tham chiếu:

\[
[start,end)
\]

Nhãn cạnh chính là:

\[
T[start:end].
\]

**Quy ước chỉ số nửa mở:** start được tính, end không được tính. Độ dài nhãn cạnh bằng end − start.

Ví dụ:

~~~text
T = "banana$"
index: 0 1 2 3 4 5 6
char:  b a n a n a $

start = 1
end   = 4

T[1:4] = "ana"
độ dài = 4 - 1 = 3
~~~

Thay vì tạo một chuỗi mới `ana` cho mỗi cạnh, nút chỉ lưu hai số nguyên 1 và 4. Khi cần so sánh ký tự, ta đọc `T[start + offset]`.

Mỗi cạnh do đó cần O(1) metadata, không phụ thuộc độ dài nhãn. Tổng số cạnh O(n), nên phần metadata của cây là O(n); chuỗi nguồn T được lưu một lần với O(n) ký tự.

## 5. Cấu trúc một nút và một lá

Một nút trong suffix tree có thể được mô hình hóa bằng:

| Trường | Ý nghĩa |
| --- | --- |
| start | Vị trí bắt đầu nhãn cạnh trong T |
| end | Vị trí kết thúc nửa mở của nhãn cạnh trong T |
| children | Bản đồ ký tự đầu cạnh → nút con |
| suffix_start | Vị trí bắt đầu hậu tố nếu đây là lá; nếu không thì không có |

Root không có nhãn cạnh nên dùng đoạn rỗng. Mỗi nút con có nhãn cạnh không rỗng.

Các con của một nút được tra cứu bằng **ký tự đầu tiên của nhãn cạnh**. Điều này bảo đảm không có hai cạnh từ cùng một nút bắt đầu bằng cùng một ký tự; nếu hai hậu tố có tiền tố chung, phần tiền tố đó phải được biểu diễn bằng cạnh chung trước khi phân nhánh.

~~~text
                 root
                  |
             edge [2,5)
                  |
                node
               /    \
       edge [5,8)   edge [9,12)
           |             |
          leaf          leaf
      suffix_start   suffix_start
          = 2           = 7
~~~

Lưu ý: `suffix_start` của lá là chỉ số bắt đầu hậu tố trong T, không phải vị trí bắt đầu nhãn cạnh cuối cùng. Hai khái niệm này khác nhau.

## 6. Ví dụ các hậu tố cùng chia sẻ tiền tố

Xét T = `banana$`:

- `banana$`
- `anana$`
- `nana$`
- `ana$`
- `na$`
- `a$`
- `$`

Các hậu tố bắt đầu bằng `a` có thể chia sẻ nhãn đầu `a`; các hậu tố bắt đầu bằng `na` chia sẻ tiền tố `na`. Khi đi tới vị trí hai hậu tố khác nhau, cây tạo một nút phân nhánh.

~~~text
                  root
                /  |  \
              "a" "b" "n"
               |   |   |
             ...  ...  ...
                \
                 các nhánh tiếp theo
~~~

Ta không cần dựng toàn bộ cây bằng tay. Điều quan trọng là: **tiền tố chung được lưu một lần; nhãn cạnh có thể dài nhiều ký tự; các hậu tố kết thúc tại các lá riêng**.

## 7. Cách tìm một mẫu trong suffix tree

Muốn kiểm tra mẫu P có xuất hiện trong T hay không:

1. Bắt đầu tại root.
2. Chọn cạnh có ký tự đầu trùng với ký tự tiếp theo của P.
3. So sánh P với nhãn cạnh, ký tự theo ký tự.
4. Nếu khớp hết nhãn cạnh, đi xuống nút con và tiếp tục.
5. Nếu P kết thúc ngay cả khi đang ở giữa nhãn cạnh, mẫu vẫn xuất hiện: mọi lá dưới cạnh đó đều có hậu tố bắt đầu bằng P.
6. Nếu có ký tự không khớp hoặc không có cạnh phù hợp, mẫu không xuất hiện.

Ví dụ tìm `ana` trong `banana`:

~~~text
P = "ana"

root
  |
  | chọn cạnh bắt đầu bằng 'a'
  v
so khớp các ký tự a-n-a trên nhãn cạnh/đường đi
  |
  v
P khớp -> tìm thấy
~~~

Không cần đi tới lá để xác nhận **tồn tại**. Khi toàn bộ P đã khớp, ta đã biết có ít nhất một hậu tố mang P làm tiền tố.

## 8. Tìm tất cả vị trí xuất hiện

Nếu mẫu P khớp tới một nút hoặc vị trí giữa cạnh, mọi lá trong cây con tương ứng đều là một hậu tố bắt đầu bằng P. Vì vậy:

1. Tìm vị trí kết thúc của P trong cây.
2. Duyệt mọi lá dưới vị trí đó.
3. Thu thập `suffix_start` của mỗi lá.
4. Bỏ vị trí sentinel (vị trí bằng n).
5. Sắp xếp các vị trí tăng dần nếu API cần kết quả theo thứ tự văn bản.

Với `banana`:

| Mẫu | Các vị trí bắt đầu |
| --- | --- |
| `ana` | 1, 3 |
| `na` | 2, 4 |
| `ban` | 0 |
| `apple` | Không có |

Nếu chỉ cần boolean, có thể dừng ngay khi tìm được vị trí khớp. Nếu cần mọi vị trí, chi phí còn phụ thuộc số lần xuất hiện z vì phải duyệt các lá tương ứng.

## 9. Cài đặt nút với đoạn tham chiếu

Ta bắt đầu bằng một lớp nút tối giản. Không lưu chuỗi nhãn cạnh; chỉ lưu khoảng [start,end):

~~~python
class SuffixNode:
    def __init__(self, start=0, end=0, suffix_start=None):
        self.start = start
        self.end = end
        self.suffix_start = suffix_start
        self.children = {}


root = SuffixNode()
~~~

Root dùng `start = end = 0`. Với nút con, `start < end` luôn đúng. Một nút lá có `suffix_start` là chỉ số hậu tố; nút nội bộ không có `suffix_start`.

Trong triển khai lớn, có thể lưu end bằng một tham chiếu dùng chung tới độ dài hiện tại hoặc dùng kiểu số nguyên phù hợp. Phiên bản học tập ở đây dùng hai chỉ số số nguyên cho mọi cạnh để làm rõ cách tham chiếu chuỗi nguồn.

## 10. Xây dựng suffix tree bằng cách chèn lần lượt các hậu tố

Có nhiều thuật toán xây suffix tree. Các thuật toán tuyến tính như **Ukkonen** dùng suffix link và cơ chế mở rộng trực tuyến, nhưng khá phức tạp. Để thấy rõ cách nén cạnh và cập nhật khoảng, ta dùng thuật toán đơn giản:

1. Thêm sentinel duy nhất vào cuối chuỗi.
2. Lần lượt chèn từng hậu tố vào trie nén hiện tại.
3. Nếu không có cạnh bắt đầu bằng ký tự cần tìm, tạo một lá với nhãn là phần hậu tố còn lại.
4. Nếu cạnh hiện tại khớp hoàn toàn, đi xuống nút con.
5. Nếu chỉ khớp một phần cạnh, tách cạnh thành tiền tố chung và hai nhánh riêng.

~~~text
Chèn hậu tố mới vào cạnh đang có:

          cạnh cũ: [start, end)
                 |
                 v
           so khớp l ký tự
                 |
           +-----+------+
           |            |
      prefix chung   phần còn lại
        [s,s+l)       [s+l,e)
           |
         node mới
           |
       thêm lá mới cho hậu tố đang chèn
~~~

Ký hiệu kết thúc duy nhất bảo đảm không có hậu tố mới kết thúc đúng giữa một nhãn cạnh đã tồn tại. Nếu không dùng sentinel, thuật toán cần xử lý riêng trường hợp một hậu tố kết thúc tại nút nội bộ.

## 11. Tách một cạnh khi gặp điểm khác nhau

Giả sử cạnh hiện tại tham chiếu [a,b) và hậu tố mới bắt đầu tại vị trí p. Hai chuỗi khớp l ký tự đầu, với 0 < l < b − a:

- Tạo nút giữa có nhãn [a,a+l).
- Dời đầu cạnh cũ thành [a+l,b).
- Gắn cạnh cũ dưới nút giữa.
- Tạo một lá mới với nhãn [p+l, |T|).

~~~text
Trước:
parent
  |
  | [a,b) = "abcdef"
  v
 old_child

Hậu tố mới bắt đầu bằng "abcXYZ..."

Sau:
parent
  |
  | [a,a+3) = "abc"
  v
 middle
  | \
  |  \ [p+3, |T|) = "XYZ..."
  |   v
  |  new_leaf
  |
  | [a+3,b) = "def"
  v
 old_child
~~~

Hai cạnh mới phải bắt đầu bằng ký tự khác nhau; nếu không, tiền tố chung chưa được tính đủ.

Đây là thao tác cốt lõi để duy trì trie nén. Nút middle có ít nhất hai con sau khi tách, vì vậy nó là nút phân nhánh hợp lệ.

## 12. Cài đặt suffix tree đơn giản bằng Python

Mã sau xây dựng suffix tree bằng cách chèn từng hậu tố. Tất cả nhãn cạnh là đoạn nửa mở trong cùng một chuỗi `self.text`; không tạo bản sao nhãn cạnh.

~~~python
class SuffixNode:
    def __init__(self, start=0, end=0, suffix_start=None):
        self.start = start
        self.end = end
        self.suffix_start = suffix_start
        self.children = {}


class SuffixTree:
    def __init__(self, text):
        if "\0" in text:
            raise ValueError("Đầu vào không được chứa ký tự sentinel NUL")

        self.original = text
        self.length = len(text)
        self.text = text + "\0"
        self.root = SuffixNode()

        for suffix_start in range(len(self.text)):
            self._insert_suffix(suffix_start)

    def _insert_suffix(self, suffix_start):
        node = self.root
        pos = suffix_start
        text_length = len(self.text)

        while pos < text_length:
            first_char = self.text[pos]
            child = node.children.get(first_char)

            if child is None:
                node.children[first_char] = SuffixNode(
                    pos, text_length, suffix_start
                )
                return

            edge_length = child.end - child.start
            matched = 0

            while (
                matched < edge_length
                and pos + matched < text_length
                and self.text[child.start + matched]
                    == self.text[pos + matched]
            ):
                matched += 1

            if matched == edge_length:
                pos += matched
                node = child
                continue

            # Hai hậu tố khớp một tiền tố chung rồi rẽ nhánh.
            if matched == 0 or pos + matched >= text_length:
                raise AssertionError("Không thể tách cạnh với sentinel duy nhất")

            middle = SuffixNode(
                child.start,
                child.start + matched,
            )
            node.children[first_char] = middle

            # Phần còn lại của cạnh cũ chuyển xuống dưới middle.
            child.start += matched
            middle.children[self.text[child.start]] = child

            # Phần còn lại của hậu tố mới tạo thành một lá.
            new_leaf_start = pos + matched
            middle.children[self.text[new_leaf_start]] = SuffixNode(
                new_leaf_start,
                text_length,
                suffix_start,
            )
            return

        # Với sentinel duy nhất, hai hậu tố khác nhau không thể trùng hoàn toàn.
        raise AssertionError("Hậu tố đã tồn tại hoặc thiếu ký hiệu kết thúc")

    def _match_subtree(self, pattern):
        if "\0" in pattern:
            return None

        node = self.root
        pattern_pos = 0

        while pattern_pos < len(pattern):
            child = node.children.get(pattern[pattern_pos])
            if child is None:
                return None

            edge_pos = child.start
            while edge_pos < child.end and pattern_pos < len(pattern):
                if self.text[edge_pos] != pattern[pattern_pos]:
                    return None
                edge_pos += 1
                pattern_pos += 1

            if pattern_pos == len(pattern):
                # Mẫu có thể kết thúc ngay giữa nhãn cạnh.
                return child

            if edge_pos != child.end:
                return None

            node = child

        return node

    def contains(self, pattern):
        if pattern == "":
            return True
        return self._match_subtree(pattern) is not None

    def _collect_suffix_starts(self, subtree):
        starts = []
        stack = [subtree]

        while stack:
            node = stack.pop()
            if node.suffix_start is not None:
                starts.append(node.suffix_start)
            stack.extend(node.children.values())

        return starts

    def occurrences(self, pattern):
        if pattern == "":
            return list(range(self.length + 1))

        subtree = self._match_subtree(pattern)
        if subtree is None:
            return []

        starts = self._collect_suffix_starts(subtree)
        # Loại hậu tố chỉ chứa sentinel, rồi trả vị trí theo thứ tự văn bản.
        return sorted(pos for pos in starts if pos < self.length)

    def longest_repeated_substring(self):
        # Duyệt hậu thứ tự không đệ quy: stats[node] = (số lá, vị trí nhỏ nhất).
        stats = {}
        stack = [(self.root, 0, False)]
        best_length = 0
        best_start = 0

        while stack:
            node, depth, expanded = stack.pop()

            if not expanded:
                stack.append((node, depth, True))
                for child in node.children.values():
                    child_depth = depth + child.end - child.start
                    stack.append((child, child_depth, False))
                continue

            if node.suffix_start is not None:
                leaf_count = 1
                first_start = node.suffix_start
            else:
                leaf_count = 0
                first_start = None
                for child in node.children.values():
                    child_count, child_first = stats[child]
                    leaf_count += child_count
                    if child_first is not None:
                        if first_start is None or child_first < first_start:
                            first_start = child_first

            stats[node] = (leaf_count, first_start)

            if (
                node is not self.root
                and leaf_count >= 2
                and depth > best_length
                and first_start is not None
                and first_start < self.length
            ):
                best_length = depth
                best_start = first_start

        return self.original[best_start:best_start + best_length]


tree = SuffixTree("banana")
assert tree.contains("ana")
assert tree.contains("banana")
assert not tree.contains("apple")
assert tree.occurrences("ana") == [1, 3]
assert tree.occurrences("na") == [2, 4]
assert tree.occurrences("ban") == [0]
assert tree.occurrences("apple") == []
assert tree.occurrences("") == list(range(7))
assert tree.longest_repeated_substring() == "ana"
~~~

Đây là bản cài đặt giáo khoa nhằm làm rõ cách tách cạnh và tham chiếu nhãn. Nó không dùng suffix link nên không phải thuật toán dựng tuyến tính. Các hàm `contains` và `occurrences` đọc trực tiếp khoảng cạnh trong chuỗi nguồn.

## 13. Vì sao thuật toán chèn từng hậu tố là O(n²)?

Có n + 1 hậu tố trong chuỗi đã thêm sentinel. Khi chèn một hậu tố:

- Ta đi theo một đường trong cây.
- Mỗi lần đi xuống, số ký tự đã so khớp tăng lên.
- Tổng số ký tự được so sánh trên đường không vượt quá độ dài hậu tố, tức O(n).
- Tra cứu một cạnh bằng ký tự đầu trong dictionary có chi phí kỳ vọng O(1).

Do đó, mỗi lần chèn tốn O(n) thời gian trong trường hợp xấu nhất; chèn n + 1 hậu tố tốn **O(n²) thời gian kỳ vọng** theo mô hình dictionary tra cứu kỳ vọng O(1).

Số nút vẫn là O(n): mỗi hậu tố tạo tối đa một lá mới và một lần tách tạo tối đa một nút nội bộ mới. Một cây nén có L lá thì số nút phân nhánh nội bộ không phải root không vượt L − 1 vì mỗi nút nội bộ có ít nhất hai con.

Vì vậy:

| Thành phần | Độ phức tạp của bản dựng đơn giản |
| --- | --- |
| Số hậu tố | O(n) |
| Thời gian dựng | O(n²) kỳ vọng |
| Số nút/cạnh | O(n) |
| Metadata đoạn cạnh | O(n) |
| Chuỗi nguồn | O(n) |

Không được kết luận mọi suffix tree đều cần O(n²) để xây dựng. Các thuật toán như **Ukkonen** hoặc **McCreight** có thể dựng suffix tree trong O(n) thời gian với các giả định thích hợp về bảng chữ cái và cấu trúc tra cứu; chúng phức tạp hơn đáng kể.

## 14. Độ phức tạp tìm kiếm mẫu

Với pattern P có độ dài m:

- Mỗi ký tự của P được so khớp tối đa theo đường đi trong cây.
- Dictionary chọn cạnh theo ký tự đầu.
- Nếu có mismatch hoặc thiếu cạnh, kết luận không tìm thấy ngay.
- Nếu P kết thúc giữa cạnh, toàn bộ cây con dưới cạnh đó là các hậu tố khớp.

Vì vậy, **kiểm tra tồn tại** tốn O(m) thời gian kỳ vọng với dictionary tra cứu kỳ vọng O(1), không tính chi phí chuẩn hóa chuỗi đầu vào.

Nếu cần trả mọi vị trí xuất hiện:

- Gọi z là số lần xuất hiện.
- Duyệt các lá thuộc cây con khớp tốn O(z) trong cây nén vì số nút nội bộ của cây con bị chặn bởi số lá.
- Sắp xếp vị trí để trả kết quả tăng dần tốn O(z log z).

Do đó, hàm `occurrences` trong ví dụ tốn **O(m + z log z)** thời gian kỳ vọng và O(z) bộ nhớ cho danh sách kết quả. Nếu không cần sắp thứ tự vị trí, có thể phát các lá bằng generator và giảm phần xử lý kết quả xuống O(m + z).

## 15. Tìm chuỗi con lặp dài nhất

Một chuỗi con xuất hiện ít nhất hai lần tương ứng với tiền tố chung của ít nhất hai hậu tố. Trong suffix tree:

- Mỗi lá đại diện cho một hậu tố.
- Một nút nội bộ có ít nhất hai con nên có ít nhất hai hậu tố trong cây con.
- Độ sâu chuỗi của nút là tổng độ dài các nhãn cạnh trên đường từ root tới nút.
- Nút nội bộ sâu nhất có ít nhất hai lá cho một **chuỗi con lặp dài nhất**.

Với `banana`, chuỗi `ana` xuất hiện tại vị trí 1 và 3:

~~~text
Suffixes:
banana$
anana$
nana$
ana$
na$
a$
$

"ana" là tiền tố chung của hậu tố bắt đầu tại 1 và 3.
~~~

Hai lần xuất hiện được phép **chồng lấn**. Ví dụ `aaa` xuất hiện hai lần trong `aaaa` tại vị trí 0 và 1; đây vẫn là một chuỗi con lặp.

Hàm `longest_repeated_substring` ở mục 12 duyệt hậu thứ tự để đếm số lá dưới mỗi nút và tính độ sâu chuỗi. Nó chạy O(n) trên suffix tree đã dựng, dùng O(n) bộ nhớ phụ cho bảng thống kê.

## 16. Suffix tree và suffix array

Một cách biểu diễn chỉ mục hậu tố khác là **suffix array**: lưu các vị trí bắt đầu hậu tố theo thứ tự từ điển của chính hậu tố đó.

Với `banana$`, các hậu tố theo thứ tự từ điển:

| Thứ tự | Hậu tố | Vị trí |
| ---: | --- | ---: |
| 1 | `$` | 6 |
| 2 | `a$` | 5 |
| 3 | `ana$` | 3 |
| 4 | `anana$` | 1 |
| 5 | `banana$` | 0 |
| 6 | `na$` | 4 |
| 7 | `nana$` | 2 |

Suffix array lưu dãy chỉ số `[6, 5, 3, 1, 0, 4, 2]` thay vì một cây nút-con. So sánh:

| Tiêu chí | Suffix tree | Suffix array |
| --- | --- | --- |
| Biểu diễn | Cây nén các hậu tố | Mảng vị trí hậu tố đã sắp |
| Bộ nhớ lý thuyết | O(n) nút/cạnh, nhưng overhead con trỏ lớn | O(n) số nguyên, thường gọn hơn |
| Tìm mẫu | O(m + z) để tìm và báo các lá, tùy cách xuất vị trí | O(m log n + z) với tìm nhị phân cơ bản |
| Truy vấn tiền tố chung | Thể hiện qua độ sâu nút | Thường kết hợp LCP array |
| Dựng chỉ mục | Có thuật toán tuyến tính nhưng phức tạp | Có nhiều thuật toán O(n log n) hoặc tuyến tính |
| Phù hợp | Nhiều truy vấn cấu trúc trên hậu tố | Chỉ mục gọn, lưu trữ tuần tự, cache tốt |

Suffix tree thuận tiện để biểu diễn cấu trúc chia sẻ tiền tố và các bài toán trên cây con. Suffix array thường có hệ số bộ nhớ nhỏ hơn và dễ lưu tuần tự; kết hợp **LCP array** có thể hỗ trợ nhiều truy vấn chuỗi mạnh mẽ.

## 17. Ứng dụng của suffix tree

Suffix tree có thể hỗ trợ:

- **Tìm mẫu con:** xác định một chuỗi có xuất hiện trong văn bản hay không.
- **Liệt kê vị trí:** lấy tất cả vị trí bắt đầu của mẫu.
- **Chuỗi con lặp dài nhất:** tìm tiền tố chung dài nhất của ít nhất hai hậu tố.
- **So sánh chuỗi:** tìm tiền tố chung dài nhất giữa các hậu tố hoặc đoạn văn bản.
- **Tìm chuỗi con chung dài nhất:** dựng chỉ mục tổng hợp từ nhiều chuỗi với sentinel riêng và phân biệt nguồn của lá.
- **Phát hiện mẫu lặp:** tìm motif hoặc đoạn ký tự xuất hiện nhiều lần trong dữ liệu.

Với nhiều văn bản, cần dùng **sentinel khác nhau** cho từng văn bản và lưu thông tin lá thuộc nguồn nào. Không dùng cùng một sentinel cho nhiều chuỗi nếu cần phân biệt ranh giới giữa chúng; nếu không, đường đi có thể vô tình nối qua ranh giới dữ liệu.

## 18. Ký tự, byte và Unicode

Trong Python, chỉ số của `str` đếm **Unicode code point**, không phải byte UTF-8 và cũng không nhất thiết là ký tự người dùng nhìn thấy. Một ký tự hiển thị có thể gồm nhiều code point (ví dụ chữ cái kết hợp dấu).

Khi xây suffix tree, cần thống nhất đơn vị:

- Nếu dữ liệu là văn bản Unicode, có thể lập chỉ mục trên code point của Python `str`.
- Nếu cần chỉ mục byte chính xác cho file nhị phân hoặc giao thức, dùng `bytes` và sentinel byte riêng.
- Nếu muốn truy vấn theo ký tự hiển thị, cần chuẩn hóa/segment grapheme cluster trước rồi lập chỉ mục trên dãy token tương ứng.

Chuẩn hóa Unicode (NFC/NFD), phân biệt hoa thường và quy tắc locale là quyết định của ứng dụng. Không tự động chuẩn hóa ở trong suffix tree vì việc đó có thể làm thay đổi chỉ số so với chuỗi gốc.

## 19. Lỗi thường gặp và cách kiểm tra

### Lỗi thường gặp

| Sai lầm | Hậu quả | Cách tránh |
| --- | --- | --- |
| Lưu nhãn cạnh bằng cách sao chép mọi substring | Bộ nhớ có thể tăng tới O(n²) | Lưu đoạn [start,end) trên chuỗi nguồn |
| Dùng end inclusive nhưng tính độ dài như nửa mở | Đọc thừa hoặc thiếu ký tự | Dùng thống nhất [start,end) |
| Quên sentinel duy nhất | Hậu tố có thể kết thúc giữa cạnh/nút | Thêm ký hiệu không xuất hiện trong dữ liệu |
| Trả sentinel như một vị trí xuất hiện | Kết quả chứa vị trí n không phải ký tự gốc | Lọc suffix_start < n |
| Chỉ so sánh ký tự đầu cạnh | Bỏ sót mismatch ở giữa nhãn dài | So sánh toàn bộ đoạn cần khớp |
| Nghĩ pattern phải kết thúc đúng tại nút | Báo không tìm thấy khi pattern kết thúc giữa cạnh | Trả cây con của cạnh khi pattern đã khớp hết |
| Sau khi tách cạnh quên dời start của cạnh cũ | Hai cạnh chồng lấn hoặc nhãn sai | Tăng child.start thêm số ký tự chung |
| Tạo hai con bắt đầu cùng ký tự | Mất bất biến trie nén | Tách đúng tại ký tự mismatch |
| Nghĩ thuật toán chèn từng hậu tố chạy O(n) | Ước lượng sai thời gian dựng | Bản đơn giản này là O(n²) kỳ vọng |
| Nhầm suffix tree với suffix array | Dùng sai cách truy vấn và bộ nhớ | Phân biệt cây nhãn đoạn với mảng vị trí |
| Không xác định đơn vị ký tự | Chỉ số lệch khi làm việc với Unicode/bytes | Chọn code point, byte hoặc token rõ ràng |
| Dùng sentinel đã có trong dữ liệu | Ranh giới hậu tố không còn duy nhất | Kiểm tra đầu vào hoặc dùng token ngoài miền |

### Ca kiểm tra nên có

~~~python
# Chuỗi rỗng.
empty_tree = SuffixTree("")
assert empty_tree.contains("")
assert empty_tree.occurrences("") == [0]
assert empty_tree.occurrences("a") == []
assert empty_tree.longest_repeated_substring() == ""

# Một ký tự.
single_tree = SuffixTree("a")
assert single_tree.occurrences("a") == [0]
assert single_tree.occurrences("aa") == []

# Ký tự lặp.
repeat_tree = SuffixTree("aaaa")
assert repeat_tree.occurrences("a") == [0, 1, 2, 3]
assert repeat_tree.occurrences("aa") == [0, 1, 2]
assert repeat_tree.longest_repeated_substring() == "aaa"

# Không có ký tự lặp.
plain_tree = SuffixTree("abc")
assert plain_tree.longest_repeated_substring() == ""

# Mẫu kết thúc giữa nhãn cạnh.
banana_tree = SuffixTree("banana")
assert banana_tree.contains("ban")
assert banana_tree.contains("ana")
assert banana_tree.occurrences("ana") == [1, 3]
~~~

## 20. Quy trình xây dựng và câu hỏi tự kiểm tra

Khi xây dựng hoặc sử dụng suffix tree:

1. **Chọn đơn vị dữ liệu:** code point, byte hay token; xác định chuẩn hóa văn bản.
2. **Thêm sentinel duy nhất:** bảo đảm sentinel không xuất hiện trong dữ liệu và không đưa nó vào kết quả.
3. **Định nghĩa đoạn cạnh:** dùng khoảng nửa mở [start,end) tham chiếu cùng chuỗi nguồn.
4. **Duy trì trie nén:** các cạnh từ một nút phải bắt đầu bằng ký tự khác nhau; nút nội bộ không phải root có ít nhất hai con.
5. **Lưu suffix_start tại lá:** phân biệt vị trí hậu tố với vị trí nhãn cạnh.
6. **Tìm mẫu:** so khớp từng ký tự trên nhãn cạnh; mẫu có thể kết thúc giữa cạnh.
7. **Liệt kê vị trí:** duyệt các lá của cây con khớp, bỏ hậu tố sentinel và sắp xếp nếu cần.
8. **Chọn thuật toán dựng:** bản chèn từng hậu tố dễ học nhưng O(n²); dùng Ukkonen/McCreight khi cần xây dựng tuyến tính.
9. **Kiểm thử biên:** chuỗi rỗng, một ký tự, ký tự lặp, mẫu không tồn tại, mẫu trùng và Unicode.

### Câu hỏi tự kiểm tra

1. Hậu tố bắt đầu tại i của chuỗi S được định nghĩa thế nào?
2. Vì sao mọi chuỗi con đều là tiền tố của một hậu tố?
3. Trie hậu tố chưa nén có thể cần O(n²) nút vì lý do nào?
4. Suffix tree nén giảm số nút xuống O(n) nhờ quy tắc nào?
5. Vì sao cần sentinel duy nhất ở cuối chuỗi?
6. Nhãn cạnh [start,end) được đọc như thế nào và có độ dài bao nhiêu?
7. Lưu đoạn tham chiếu tiết kiệm bộ nhớ ra sao so với sao chép nhãn?
8. Khi chèn hậu tố mới, lúc nào phải tách một cạnh?
9. Sau khi tách cạnh, vì sao cần cập nhật start của cạnh cũ?
10. Vì sao mẫu có thể kết thúc giữa một nhãn cạnh mà vẫn được xem là tìm thấy?
11. Làm thế nào thu thập mọi vị trí xuất hiện của một mẫu từ cây con khớp?
12. Vì sao bản dựng chèn từng hậu tố có O(n²) thời gian nhưng chỉ O(n) nút?
13. Nút nội bộ sâu nhất có ít nhất hai lá liên quan thế nào tới chuỗi con lặp dài nhất?
14. Suffix tree khác suffix array ở cách biểu diễn và hệ số bộ nhớ ra sao?
15. Khi xử lý Unicode, chỉ số Python str đại diện cho đơn vị nào?

**Ghi nhớ:** suffix tree là **trie nén của mọi hậu tố** sau khi thêm sentinel duy nhất. Mỗi cạnh lưu một đoạn **[start,end)** của cùng chuỗi nguồn, nhờ đó nhãn không bị sao chép và số nút chỉ **O(n)**. Tìm mẫu đi theo các cạnh và có thể kết thúc giữa cạnh; mọi lá dưới vị trí khớp cho biết các vị trí xuất hiện. Bản dựng từng hậu tố trong bài giúp hiểu thao tác tách cạnh nhưng tốn **O(n²) thời gian kỳ vọng**; các thuật toán chuyên sâu như Ukkonen mới đạt thời gian tuyến tính dưới các giả định thích hợp.
