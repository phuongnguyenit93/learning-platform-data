# Liệt kê khóa theo tiền tố và hỗ trợ gợi ý tìm kiếm

Khi người dùng gõ vài ký tự vào ô tìm kiếm, ứng dụng thường muốn hiển thị những khóa bắt đầu bằng phần văn bản đó. Ví dụ, khi nhập `"ca"`, danh mục có thể gợi ý `"camera"`, `"cafe"` và `"calendar"`. Nếu dùng cách duyệt toàn bộ khóa rồi kiểm tra `starts_with`, mỗi lần gõ phím có thể phải quét một lượng dữ liệu lớn.

**Trie (cây tiền tố)** lưu chuỗi theo từng ký tự hoặc đơn vị ký tự. Các chuỗi có chung tiền tố dùng chung đường đi từ root. Vì vậy, sau khi đi theo tiền tố cần tìm, ta chỉ cần duyệt cây con tại nút tương ứng để **liệt kê các khóa hoàn chỉnh** bắt đầu bằng tiền tố đó. Trie cũng là nền tảng cho autocomplete, từ điển, định tuyến theo tiền tố và chỉ mục chuỗi.

Bài thuộc chương **Trie và chỉ mục chuỗi** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Học phần xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; đồng thời học bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để lựa chọn cấu trúc phù hợp. Bài này tập trung vào **liệt kê khóa theo tiền tố và hỗ trợ gợi ý tìm kiếm**, từ thao tác duyệt cơ bản đến xếp hạng gợi ý và xử lý văn bản Unicode.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao Trie phù hợp với truy vấn tiền tố.
2. Phân biệt việc một đường đi tồn tại với việc một khóa hoàn chỉnh tồn tại.
3. Tìm nút đại diện cho tiền tố và liệt kê tất cả khóa hoàn chỉnh trong cây con đó.
4. Duyệt các nhánh theo thứ tự từ điển và giới hạn số kết quả trả về.
5. Phân tích chi phí theo độ dài tiền tố, số nút được duyệt và kích thước kết quả.
6. Phân biệt autocomplete theo thứ tự từ điển với gợi ý xếp hạng theo mức độ phổ biến hoặc điểm liên quan.
7. Thiết kế top-k suggestions, cache kết quả và xử lý cập nhật điểm xếp hạng.
8. Xử lý hoa/thường, dấu tiếng Việt và Unicode normalization một cách nhất quán.
9. Cài đặt các thao tác tìm kiếm, liệt kê, gợi ý và xóa khóa trong Trie.
10. Chọn giữa Trie, hash table, quét tuyến tính và các biến thể như radix trie theo workload.

## 2. Trie chia sẻ các tiền tố chung

Trong Trie, mỗi cạnh đại diện cho một ký tự (hoặc một đơn vị ký tự do ứng dụng chọn). Đường đi từ root tới một nút biểu diễn một tiền tố.

Ví dụ lưu các từ:

- `car`
- `cart`
- `care`
- `cat`
- `dog`

Trie có thể được hình dung:

```text
root
 ├─ c
 │   └─ a
 │       ├─ r*
 │       │   ├─ t*
 │       │   └─ e*
 │       └─ t*
 └─ d
     └─ o
         └─ g*

* = nút đánh dấu kết thúc một khóa hoàn chỉnh
```

Các từ `car`, `cart`, `care` dùng chung đường đi `c → a → r`. Mỗi nút không cần lưu toàn bộ chuỗi tiền tố; nó chỉ lưu các cạnh con và metadata cần thiết.

### Vì sao cấu trúc này hữu ích?

Nếu có `N` khóa và tổng cộng `L` ký tự, Trie có tối đa `O(L)` nút (bỏ qua root và các chi tiết nén). Một truy vấn tiền tố dài `p` đi theo tối đa `p` cạnh, không cần so sánh tiền tố với từng khóa trong tập dữ liệu.

Sau khi tới nút tiền tố, cây con của nút đó chứa đúng các khóa có tiền tố tương ứng, miễn là khóa và truy vấn được chuẩn hóa theo cùng một quy tắc.

## 3. Nút tồn tại không đồng nghĩa khóa hoàn chỉnh tồn tại

Đây là bất biến quan trọng nhất khi liệt kê khóa.

Với các khóa `car` và `cart`, đường đi `c → a → r` tồn tại. Nhưng nút `r` vừa là:

- Kết thúc khóa `car`.
- Tiền tố của khóa dài hơn `cart`.

Nếu Trie chỉ kiểm tra nút có tồn tại, truy vấn `car` sẽ trả `true` ngay cả khi `car` chưa được insert nhưng `cart` đã tồn tại.

Do đó, mỗi nút cần một cờ như:

- `is_word`: nút này đánh dấu kết thúc một khóa hoàn chỉnh.
- `terminal`: một tên khác cho cùng ý nghĩa.

Ví dụ:

```text
Khóa đã insert: "cart"

root → c → a → r → t*

Tìm tiền tố "car":
  đường đi tồn tại
  nhưng nếu không insert "car", nút r không terminal

Tìm khóa hoàn chỉnh "car":
  kết quả false
```

Khi liệt kê khóa bắt đầu bằng `car`, thuật toán phải:

1. Tìm được nút `car`.
2. Thêm `car` vào kết quả chỉ khi nút đó có `is_word=true`.
3. Tiếp tục duyệt các con để tìm `cart`, `care`, ...

Không được mặc định mọi nút tiền tố đều là một từ.

## 4. Hai bước của truy vấn tiền tố

Một truy vấn `keys_with_prefix(prefix)` gồm hai giai đoạn:

**Bước A — Đi tới nút tiền tố**

- Bắt đầu từ root.
- Với từng ký tự trong tiền tố, tìm cạnh con tương ứng.
- Nếu thiếu cạnh ở bất kỳ vị trí nào, không có khóa nào khớp.

**Bước B — Duyệt cây con**

- Bắt đầu tại nút tiền tố.
- Nếu nút hiện tại là terminal, đưa khóa hoàn chỉnh vào kết quả.
- Duyệt tiếp các con để tìm những khóa dài hơn.
- Dừng khi đã đủ giới hạn kết quả nếu API có `limit`.

```text
keys_with_prefix(prefix):
    node = find_node(prefix)
    if node does not exist:
        return []

    results = []
    DFS(node, prefix, results)
    return results
```

Điểm quan trọng: giai đoạn đầu chỉ tìm vị trí. Giai đoạn sau mới tìm các khóa hoàn chỉnh nằm trong cây con.

## 5. Liệt kê theo thứ tự từ điển

Nếu muốn kết quả theo thứ tự từ điển, duyệt các cạnh con theo thứ tự ký tự tăng dần. Tại mỗi nút:

1. Ghi nhận khóa hiện tại nếu nút terminal.
2. Sắp xếp hoặc lấy danh sách con theo thứ tự comparator.
3. Duyệt từng cây con theo thứ tự đó.

Ví dụ với các khóa `car`, `care`, `cart`, `cat`, thứ tự tăng dần là:

```text
car
care
cart
cat
```

Với một Trie có child map là hash map, thứ tự lặp qua children thường không phải hợp đồng từ điển. Cần sắp xếp các nhãn cạnh khi duyệt hoặc dùng cấu trúc con đã duy trì thứ tự.

### Thứ tự từ điển nào?

“Từ điển” có thể có nhiều ý nghĩa:

- Thứ tự code point Unicode.
- Thứ tự byte sau encoding.
- Thứ tự theo locale/ngôn ngữ, có quy tắc dấu và ký tự riêng.
- Thứ tự do comparator của ứng dụng quy định.

Ví dụ Python `sorted()` so sánh chuỗi theo thứ tự Unicode code point. Đây không nhất thiết là thứ tự tra từ điển tiếng Việt mà người dùng mong đợi. Nếu giao diện cần sắp xếp tiếng Việt theo quy tắc ngôn ngữ, hãy dùng collation phù hợp; đừng mặc định thứ tự code point là thứ tự locale.

## 6. DFS để liệt kê khóa

Một cách đơn giản là duyệt DFS từ nút tiền tố. Có thể truyền phần chuỗi đã xây dựng trong quá trình đi xuống:

```text
COLLECT(node, path, results):
    if node.is_word:
        results.append(path)

    for each child character ch in sorted(node.children):
        COLLECT(node.children[ch], path + ch, results)
```

Với mỗi nút terminal, `path` là một khóa hoàn chỉnh. Trie không cần lưu lại toàn bộ đường đi trong mỗi node; chuỗi có thể được dựng khi duyệt.

### Dùng buffer để tránh tạo quá nhiều chuỗi trung gian

Trong ngôn ngữ mà phép nối chuỗi tạo chuỗi mới, `path + ch` có thể sao chép nội dung đường đi ở mỗi bước. Với khóa dài hoặc nhiều nút, điều này làm tăng chi phí.

Một cách khác:

1. Dùng một buffer ký tự có thể thêm/xóa ở cuối.
2. Khi đi xuống, append ký tự cạnh.
3. Khi quay lui, pop ký tự vừa thêm.
4. Khi gặp terminal, nối buffer thành chuỗi kết quả.

Như vậy chỉ tạo chuỗi hoàn chỉnh khi thực sự cần xuất kết quả.

## 7. Độ phức tạp của tìm và liệt kê theo tiền tố

Đặt:

- `p`: độ dài tiền tố sau chuẩn hóa.
- `V_p`: số nút trong cây con được thuật toán thực sự thăm.
- `R`: số khóa được trả về.
- `S`: tổng độ dài của các chuỗi kết quả.
- `d(v)`: số cạnh con của nút `v`.

Với child map hỗ trợ tra cạnh trung bình `O(1)`:

| Công việc | Chi phí |
|---|---:|
| Đi tới nút tiền tố | `O(p)` trung bình |
| DFS không sắp xếp children | `O(V_p)` |
| Tạo chuỗi kết quả | `O(S)` ký tự được xuất |
| Tổng liệt kê không sắp xếp | `O(p + V_p + S)` |

Nếu cần sắp xếp children tại mỗi nút trong quá trình duyệt, chi phí thêm là:

\[
O\left(\sum_{v\ \mathrm{visited}} d(v)\log d(v)\right).
\]

Vì vậy, với child map không có thứ tự và cần output từ điển, không nên luôn viết tổng chi phí đơn giản là `O(p + V_p + S)` mà bỏ qua việc sắp xếp.

Nếu alphabet có kích thước cố định nhỏ `Σ` và mỗi nút dùng mảng con có thứ tự, có thể xem việc duyệt tất cả cạnh là `O(Σ V_p)`; khi `Σ` là hằng số, cận là `O(V_p)`, đổi lại mỗi nút có thể tốn `O(Σ)` bộ nhớ.

### Vì sao không thể chỉ nói O(p)?

`O(p)` chỉ là chi phí tìm nút tiền tố. Nếu tiền tố `a` khớp với một triệu khóa, muốn trả tất cả khóa thì thuật toán phải đọc/duyệt phần dữ liệu tương ứng và xuất kết quả. Chi phí liệt kê phụ thuộc kích thước cây con và tổng kích thước kết quả.

## 8. Giới hạn kết quả với limit

Trong autocomplete, giao diện thường chỉ cần vài gợi ý đầu tiên. API có thể nhận:

```text
keys_with_prefix(prefix, limit=10)
```

DFS dừng ngay khi đã thu thập đủ `limit` khóa. Điều này tránh duyệt toàn bộ cây con nếu có rất nhiều kết quả.

Tuy nhiên:

- Nếu duyệt từ điển, thuật toán vẫn phải đi theo các nhánh trước đó để biết đâu là kết quả đầu tiên.
- Nếu dùng thứ tự không xác định, kết quả đầu tiên có thể thay đổi giữa các lần gọi.
- Nếu cần top-k theo điểm phổ biến, DFS từ điển có thể phải duyệt gần như toàn bộ cây con trước khi biết những khóa có điểm cao nhất.

`limit` giảm công việc khi có thể dừng sớm, nhưng không tự động biến truy vấn thành `O(p + limit)`.

## 9. Prefix search và autocomplete khác nhau

Hai chức năng liên quan nhưng không giống nhau:

| Chức năng | Câu hỏi | Kết quả |
|---|---|---|
| Prefix search | Có khóa nào bắt đầu bằng tiền tố này? | Boolean hoặc danh sách |
| Prefix enumeration | Những khóa hoàn chỉnh nào bắt đầu bằng tiền tố? | Danh sách khóa |
| Autocomplete | Nên gợi ý khóa nào tiếp theo? | Một số gợi ý được chọn |
| Ranked autocomplete | Gợi ý nào có điểm liên quan cao nhất? | Top-k theo score/ranking |

Trie giải quyết tốt việc tìm cây con theo tiền tố. Nhưng **xếp hạng gợi ý** cần thêm metadata hoặc một bước ranking.

Ví dụ:

```text
Prefix = "ca"

Các khóa khớp:
  camera       popularity = 90
  calendar     popularity = 75
  cafe         popularity = 98
  camping      popularity = 30

Thứ tự từ điển:
  cafe, calendar, camera, camping

Top theo popularity:
  cafe, camera, calendar
```

Một truy vấn prefix có thể trả nhiều khóa đúng nhưng chưa chắc là những gợi ý hữu ích nhất.

## 10. Xếp hạng gợi ý theo điểm

Mỗi khóa có thể gắn một score:

- Số lượt tìm kiếm.
- Tần suất chọn trong lịch sử.
- Mức độ phổ biến theo thời gian.
- Điểm liên quan từ mô hình xếp hạng.
- Điểm cá nhân hóa theo người dùng (nếu sản phẩm cho phép).

Một baseline:

1. Tìm nút prefix.
2. Duyệt toàn bộ khóa hoàn chỉnh trong cây con.
3. Lấy score của mỗi khóa.
4. Sắp xếp giảm dần theo score.
5. Trả `k` khóa đầu.

Nếu có `R` khóa khớp, chi phí ranking bằng sort toàn bộ là:

\[
O(R\log R)
\]

chưa tính chi phí duyệt và tạo kết quả.

Nếu chỉ cần top-k với `k` nhỏ, có thể dùng min-heap kích thước `k` để giữ những score lớn nhất:

\[
O(R\log k)
\]

thay vì sort toàn bộ `R` phần tử. Nhưng cách này vẫn phải duyệt tất cả `R` khóa khớp.

Tie-break nên được định nghĩa rõ, ví dụ:

1. Score cao hơn trước.
2. Nếu score bằng nhau, khóa theo collation đã chọn.
3. Nếu vẫn bằng nhau, dùng ID ổn định.

## 11. Tối ưu top-k bằng metadata ở mỗi node

Nếu ứng dụng gọi autocomplete liên tục và score thay đổi ít, có thể lưu tại mỗi node một danh sách `top_k` khóa tốt nhất trong cây con.

Khi truy vấn:

1. Đi tới nút prefix trong `O(p)`.
2. Đọc danh sách `top_k` đã cache.
3. Trả kết quả trong `O(k)` hoặc chi phí sao chép tương ứng.

Đổi lại, khi insert, delete hoặc score thay đổi:

- Phải cập nhật metadata ở nút terminal.
- Lan truyền thay đổi lên các ancestor.
- Có thể phải hợp nhất danh sách top-k từ các nhánh con.

Nếu mỗi node lưu `k` khóa, bộ nhớ bổ sung có thể tăng tới `O(kV)` với `V` là số node Trie. Vì vậy cache top-k đổi bộ nhớ và chi phí cập nhật để lấy truy vấn nhanh hơn.

### Lưu max-score để pruning

Một biến thể chỉ lưu `max_score` của mọi khóa trong cây con:

- Nếu `max_score` của một nhánh thấp hơn score của ứng viên thứ k hiện tại, có thể bỏ qua nhánh đó.
- Nếu nhánh có score tối đa cao, cần thăm để xác định khóa cụ thể.

Cách này hỗ trợ branch-and-bound. Hiệu quả phụ thuộc score distribution và độ chặt của cận; trường hợp xấu vẫn có thể phải thăm toàn bộ cây con.

## 12. Cập nhật score và cache

Nếu score của một khóa thay đổi, metadata top-k hoặc max-score trên đường từ terminal về root có thể bị lỗi thời.

Các chiến lược:

- **Eager update:** cập nhật ngay các ancestor liên quan. Kết quả truy vấn luôn mới nhưng thao tác cập nhật có thể tốn `O(p × k)` nếu mỗi node giữ top-k.
- **Lazy recomputation:** đánh dấu cache stale, tính lại khi truy vấn tới nhánh. Truy vấn đầu sau cập nhật có thể chậm.
- **Batch rebuild:** gom nhiều cập nhật rồi dựng lại chỉ mục theo lịch. Phù hợp khi score cập nhật theo lô.
- **Versioned cache:** lưu version để biết metadata có còn hợp lệ không.

Không nên cập nhật score của terminal mà quên cập nhật các metadata dùng để prune; khi đó thuật toán có thể bỏ qua nhánh chứa kết quả thực sự tốt.

## 13. Unicode và tiếng Việt: chuẩn hóa trước khi đi vào Trie

Chuỗi Unicode có thể biểu diễn cùng một văn bản bằng nhiều dãy code point. Ví dụ chữ `é` có thể là:

- Một code point dựng sẵn `U+00E9`.
- Chữ `e` cộng dấu sắc kết hợp `U+0065 U+0301`.

Hai chuỗi có thể nhìn giống nhau nhưng so sánh code point trực tiếp lại khác. Tiếng Việt có nhiều nguyên âm và dấu kết hợp, nên đây là vấn đề thực tế.

Một quy trình thường dùng:

1. Chuẩn hóa Unicode về NFC.
2. Áp dụng `casefold()` nếu tìm kiếm không phân biệt hoa/thường.
3. Chuẩn hóa NFC lần nữa sau case folding.
4. Dùng cùng hàm chuẩn hóa cho insert, search, prefix và delete.

Ví dụ:

```python
import unicodedata


def normalize_key(text):
    text = unicodedata.normalize("NFC", text)
    text = text.casefold()
    return unicodedata.normalize("NFC", text)
```

Nếu chỉ chuẩn hóa lúc insert nhưng quên chuẩn hóa prefix query, người dùng có thể không tìm thấy khóa dù ký tự hiển thị giống nhau.

### Có nên bỏ dấu tiếng Việt không?

Đây là quyết định sản phẩm, không phải quy tắc bắt buộc của Trie.

- Nếu muốn tìm chính xác dấu, giữ nguyên dấu sau NFC.
- Nếu muốn truy vấn không dấu, cần một hàm bỏ dấu riêng và phải chấp nhận khả năng nhiều từ khác nhau trở thành cùng khóa.
- Có thể duy trì nhiều chỉ mục: một Trie chính xác và một chỉ mục phụ không dấu.

Ví dụ `ma`, `má`, `mà`, `mả`, `mã`, `mạ` là các chuỗi khác nhau nếu giữ dấu. Bỏ dấu sẽ làm chúng va vào cùng một dạng chuẩn hóa; khi đó cần lưu danh sách khóa gốc cho một khóa phụ.

### Code point không phải grapheme cluster

Một ký tự người dùng nhìn thấy có thể gồm nhiều code point. Trie theo Python `str` đi theo code point, không nhất thiết đi theo grapheme cluster. Với thao tác tiền tố chính xác trên chuỗi đã normalize, cách này thường đủ. Nếu UI cắt chuỗi theo ký tự hiển thị, cần dùng thư viện xử lý grapheme để tránh cắt giữa ký tự cơ sở và dấu kết hợp.

## 14. Cài đặt Trie hỗ trợ prefix enumeration bằng Python

Ví dụ sau:

- Dùng dictionary để lưu các cạnh con.
- Dùng `is_word` để phân biệt khóa hoàn chỉnh với tiền tố.
- Chuẩn hóa NFC và casefold nhất quán.
- Hỗ trợ `insert`, `contains`, `has_prefix`, `keys_with_prefix` và `delete`.
- Trả kết quả theo thứ tự code point của khóa đã chuẩn hóa.

```python
import unicodedata


class TrieNode:
    def __init__(self):
        self.children = {}
        self.is_word = False
        self.display_key = None


class Trie:
    def __init__(self):
        self.root = TrieNode()

    @staticmethod
    def normalize(text):
        text = unicodedata.normalize("NFC", text)
        text = text.casefold()
        return unicodedata.normalize("NFC", text)

    def _find_node(self, normalized):
        node = self.root
        for ch in normalized:
            node = node.children.get(ch)
            if node is None:
                return None
        return node

    def insert(self, key):
        if not isinstance(key, str) or key == "":
            raise ValueError("key must be a non-empty string")

        normalized = self.normalize(key)
        node = self.root
        for ch in normalized:
            node = node.children.setdefault(ch, TrieNode())

        node.is_word = True
        # Giữ cách viết gốc để hiển thị; khóa so sánh vẫn là normalized.
        node.display_key = key

    def contains(self, key):
        if not isinstance(key, str):
            return False
        node = self._find_node(self.normalize(key))
        return node is not None and node.is_word

    def has_prefix(self, prefix):
        if not isinstance(prefix, str):
            return False
        node = self._find_node(self.normalize(prefix))
        # Prefix rỗng chỉ khớp khi Trie có ít nhất một khóa.
        return node is not None and (node.is_word or bool(node.children))

    def keys_with_prefix(self, prefix, limit=None):
        if not isinstance(prefix, str):
            raise TypeError("prefix must be a string")
        if limit is not None and (not isinstance(limit, int) or limit < 0):
            raise ValueError("limit must be a non-negative integer")
        if limit == 0:
            return []

        normalized = self.normalize(prefix)
        start = self._find_node(normalized)
        if start is None:
            return []

        results = []

        def collect(node):
            if limit is not None and len(results) >= limit:
                return

            if node.is_word:
                results.append(node.display_key)
                if limit is not None and len(results) >= limit:
                    return

            for ch in sorted(node.children):
                collect(node.children[ch])
                if limit is not None and len(results) >= limit:
                    return

        collect(start)
        return results

    def delete(self, key):
        if not isinstance(key, str) or key == "":
            return False

        normalized = self.normalize(key)
        node = self.root
        path = []

        for ch in normalized:
            child = node.children.get(ch)
            if child is None:
                return False
            path.append((node, ch, child))
            node = child

        if not node.is_word:
            return False

        node.is_word = False
        node.display_key = None

        # Chỉ prune node không còn terminal và không còn con.
        for parent, ch, child in reversed(path):
            if child.is_word or child.children:
                break
            del parent.children[ch]

        return True
```

### Ví dụ sử dụng

```python
trie = Trie()
for word in ["car", "cart", "care", "cat", "dog"]:
    trie.insert(word)

print(trie.contains("car"))             # True
print(trie.contains("ca"))              # False
print(trie.has_prefix("ca"))            # True
print(trie.keys_with_prefix("car"))     # ['car', 'care', 'cart']
print(trie.keys_with_prefix("ca", 2))   # Hai khóa đầu theo thứ tự
print(trie.keys_with_prefix("z"))       # []

trie.delete("car")
print(trie.contains("car"))             # False
print(trie.contains("cart"))            # True
print(trie.keys_with_prefix("car"))     # ['care', 'cart']
```

Trong code này, nếu insert hai cách viết có cùng dạng sau NFC và casefold, node terminal sẽ giữ cách viết được insert sau cùng. Nếu sản phẩm cần giữ nhiều biến thể hiển thị, hãy lưu một tập alias hoặc danh sách bản ghi tại terminal thay vì một `display_key`.

Ví dụ dùng DFS đệ quy để dễ đọc. Với khóa cực dài có thể vượt giới hạn đệ quy của runtime, nên chuyển sang stack tường minh. Bộ nhớ phụ của Trie tỷ lệ với số node và cạnh; nếu có `V` node và `E=V−1` cạnh, phần cấu trúc là `O(V)`, chưa tính dung lượng chuỗi hiển thị, score và metadata cache.

## 15. Kiểm tra các trường hợp biên

Một bộ kiểm tra cho prefix enumeration nên có:

| Trường hợp | Ví dụ | Kết quả mong đợi |
|---|---|---|
| Prefix khớp một khóa và các khóa dài hơn | `car`, `cart`, `care` | Trả cả ba |
| Prefix là khóa nhưng không có khóa dài hơn | `dog` | Trả `dog` |
| Prefix tồn tại nhưng không terminal | Có `cart`, chưa có `car` | Trả `cart`, không trả `car` |
| Prefix không tồn tại | `zoo` | Danh sách rỗng |
| Prefix rỗng | `""` | Trả mọi khóa nếu API quy định hỗ trợ |
| Limit bằng 0 | `limit=0` | Danh sách rỗng |
| Limit lớn hơn số kết quả | `limit=100` | Trả tất cả kết quả |
| Khóa trùng sau normalization | `Café`, `café` | Cùng một khóa chuẩn hóa theo chính sách |
| Khác dấu tiếng Việt | `ma`, `má` | Khác khóa nếu không bỏ dấu |
| Xóa khóa cũng là prefix | Xóa `car`, vẫn có `cart` | Giữ các node cần cho `cart` |
| Xóa khóa cuối của nhánh | Xóa `dog`, không còn khóa `d...` | Prune nhánh không còn dùng |
| Nhiều kết quả trùng score | Các từ cùng popularity | Tie-break ổn định theo hợp đồng |

## 16. Xóa khóa và prune nhánh

Khi xóa một khóa, không được xóa toàn bộ đường đi nếu đường đó còn đại diện cho khóa khác.

Ví dụ:

```text
Đã lưu: "car", "cart", "care"

          c → a → r*
                  ├→ t*
                  └→ e*

Xóa "car":
          c → a → r
                  ├→ t*
                  └→ e*

Nút r vẫn cần vì còn cart và care.
```

Chỉ xóa ngược từ terminal khi nút:

- Không còn đánh dấu kết thúc khóa.
- Không còn child nào.

Quá trình prune có thể đi ngược tối đa độ dài khóa `L`, nên thời gian `O(L)` trung bình nếu child lookup là `O(1)`.

Nếu terminal lưu score, alias hoặc metadata ranking, thao tác delete cũng phải cập nhật những metadata đó ở các ancestor.

## 17. Trie và các cấu trúc khác cho prefix search

| Cấu trúc | Tìm khóa chính xác | Tìm theo prefix | Liệt kê prefix | Ghi chú |
|---|---:|---:|---:|---|
| Hash table | Trung bình `O(L)` với hash chuỗi | Thường phải quét khóa | `O(N)` cộng chi phí so sánh/xuất | Tốt cho exact lookup |
| Mảng khóa đã sort | `O(log N)` lần so sánh khóa, mỗi so sánh phụ thuộc độ dài | `O(log N)` để tìm cận đầu | Output-sensitive sau khi tìm range | Gọn, dễ dùng cho dữ liệu tĩnh |
| Trie | `O(L)` trung bình theo cạnh | `O(L)` | Duyệt cây con phù hợp | Chia sẻ prefix |
| Radix/compressed trie | Theo tổng độ dài nhãn cạnh được so sánh | Theo prefix và nhãn cạnh | Duyệt cây con | Ít node hơn |
| Suffix array/index | Theo loại chỉ mục | Hỗ trợ các truy vấn chuỗi khác nhau | Phụ thuộc chỉ mục | Hợp tìm substring/suffix |

`L` là độ dài khóa, `N` là số khóa. Mảng đã sắp xếp có thể tìm đoạn khóa theo prefix bằng hai phép binary search trên comparator prefix-aware, rồi duyệt đoạn kết quả. Nếu dữ liệu ít thay đổi, cách này có thể tiết kiệm bộ nhớ hơn Trie.

## 18. Radix trie và nén đường đi

Trie cơ bản tạo một node cho mỗi ký tự. Với nhiều khóa dài có các đoạn ít phân nhánh, có thể nén một chuỗi cạnh liên tiếp thành một nhãn:

```text
Trie thường:
    c → a → t → a → l → o → g

Radix trie:
    "catalog"
```

Trong radix trie, cạnh có thể chứa cả chuỗi thay vì một ký tự. Khi tìm prefix, cần so khớp prefix với nhãn cạnh:

- Nếu prefix kết thúc giữa một nhãn cạnh, cây con của cạnh đó vẫn là vùng chứa các khóa phù hợp.
- Nếu ký tự không khớp, không có kết quả.
- Nếu cần insert hoặc delete làm nhánh phân tách giữa nhãn, phải split/merge nhãn cạnh.

Radix trie giảm số node và pointer, nhưng logic prefix traversal phức tạp hơn.

## 19. Pagination và truy vấn lớn

Nếu một prefix khớp hàng trăm nghìn khóa, trả toàn bộ trong một request có thể tốn bộ nhớ và độ trễ lớn. API có thể hỗ trợ phân trang:

```text
list(prefix, limit=20, cursor=...)
```

Cursor nên đại diện cho vị trí tiếp tục trong thứ tự duyệt, ví dụ:

- Khóa cuối cùng đã trả về trong thứ tự comparator.
- Một đường dẫn node và vị trí child tiếp theo (nếu cursor nội bộ được phép sống qua các request).
- Một token chứa prefix, comparator version và khóa cuối.

Nếu dữ liệu thay đổi giữa các trang, kết quả có thể bị trùng hoặc bỏ sót. Cần chọn semantics:

- Snapshot pagination: mọi trang nhìn cùng một phiên bản dữ liệu.
- Live pagination: mỗi trang nhìn dữ liệu mới nhất, chấp nhận thay đổi vị trí.

Với keyset pagination theo khóa cuối, cần comparator nhất quán và tie-break duy nhất để tránh mơ hồ.

## 20. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách tránh |
|---|---|---|
| Xem node tồn tại là khóa đã tồn tại | Trả prefix chưa insert như một kết quả | Kiểm tra `is_word`/terminal |
| Chỉ tìm nút prefix mà không DFS | Chỉ biết prefix tồn tại, không liệt kê khóa | Duyệt cây con tại nút prefix |
| Duyệt children theo thứ tự hash map rồi tuyên bố kết quả từ điển | Thứ tự không được bảo đảm | Sort children hoặc duy trì child order |
| Quên thêm chính prefix nếu nó terminal | Bỏ sót khóa bằng đúng prefix | Kiểm tra terminal tại node bắt đầu DFS |
| Quét toàn bộ Trie cho mọi prefix | Mất lợi thế chia sẻ prefix | Đi theo `p` cạnh rồi chỉ duyệt subtree |
| Khẳng định mọi truy vấn có `limit` là `O(p+k)` | Một prefix có thể có subtree lớn hoặc nhiều nhánh phải thăm | Phân tích theo `V_p`, output và khả năng dừng sớm |
| Xếp hạng top-k sau khi chỉ lấy k khóa từ DFS từ điển | Có thể bỏ sót khóa có score cao hơn | Duyệt hết, dùng heap top-k hoặc metadata pruning |
| Cập nhật score nhưng không cập nhật cache | Gợi ý xếp hạng sai | Eager update, version hoặc rebuild cache |
| Chuẩn hóa insert và query khác nhau | Không tìm thấy chuỗi nhìn giống nhau | Dùng cùng normalization pipeline |
| Bỏ dấu mà không xử lý collision | Nhiều khóa gốc nhập thành một | Lưu aliases hoặc dùng index phụ |
| Xóa node terminal nhưng xóa luôn con | Làm mất khóa dài hơn | Chỉ prune node không terminal và không có child |
| Dùng Trie như thể nó tự hỗ trợ substring search | Không tìm được chuỗi nằm giữa khóa | Dùng suffix index hoặc cấu trúc phù hợp |
| Trả hàng nghìn kết quả không có pagination | Tăng bộ nhớ và độ trễ | Dùng limit/cursor hoặc streaming |

## 21. Bài tập vận dụng

**Bài 1 — Terminal.** Trie chỉ chứa `cart`. Truy vấn `contains("car")` và `has_prefix("car")` trả gì?

**Gợi ý:** `contains` là false; `has_prefix` là true.

**Bài 2 — Prefix enumeration.** Trie chứa `car`, `cart`, `care`, `cat`. `keys_with_prefix("car")` phải trả những khóa nào?

**Gợi ý:** `car`, `care`, `cart` nếu sắp theo thứ tự code point thông thường.

**Bài 3 — Prefix chính là khóa.** Trie chứa `app` và `apple`. Khi liệt kê prefix `app`, vì sao phải kiểm tra terminal ngay tại nút prefix?

**Gợi ý:** Để đưa `app` vào kết quả trước khi duyệt nhánh `apple`.

**Bài 4 — Độ phức tạp.** Prefix dài `p` nhưng khớp với một triệu khóa. Vì sao không thể kết luận truy vấn liệt kê chỉ tốn `O(p)`?

**Gợi ý:** Phải duyệt phần cây con và xuất các kết quả; chi phí phụ thuộc `V_p` và tổng kích thước output.

**Bài 5 — Limit.** Nếu chỉ cần 5 gợi ý đầu theo từ điển, DFS có thể dừng khi nào?

**Gợi ý:** Khi đã thu thập đủ 5 terminal; nhưng vẫn phải đi qua các nhánh trước đó theo thứ tự.

**Bài 6 — Ranking.** Có 10.000 khóa cùng prefix nhưng chỉ cần top 10 theo popularity. Min-heap kích thước 10 giúp gì?

**Gợi ý:** Duyệt 10.000 khóa nhưng chỉ giữ 10 score tốt nhất, chi phí ranking `O(R log k)` thay vì sort `O(R log R)`.

**Bài 7 — Cache.** Vì sao cập nhật popularity ở terminal mà không cập nhật `max_score` của ancestor có thể làm mất gợi ý tốt nhất?

**Gợi ý:** Pruning dựa trên cận cũ có thể bỏ qua nhánh chứa khóa vừa tăng điểm.

**Bài 8 — Unicode.** Vì sao hai cách biểu diễn NFC và NFD của cùng một từ có thể không tìm thấy nhau nếu so sánh code point trực tiếp?

**Gợi ý:** Chúng có dãy code point khác nhau; cần normalize nhất quán.

**Bài 9 — Dấu tiếng Việt.** Nếu bỏ dấu, các từ `ma`, `má`, `mà` có thể trở thành gì?

**Gợi ý:** Cùng một khóa phụ `ma`; cần lưu alias hoặc dùng chỉ mục phụ.

**Bài 10 — Delete.** Trie chứa `car` và `cart`. Sau khi xóa `car`, nút `r` có được prune không?

**Gợi ý:** Không, vì nó vẫn có child `t` đại diện cho `cart`.

**Bài 11 — Radix trie.** Prefix kết thúc ở giữa nhãn cạnh `catalog`. Có thể trả cây con đó không?

**Gợi ý:** Có, nếu toàn bộ prefix khớp phần đầu nhãn cạnh; mọi khóa dưới cạnh đều chia sẻ prefix đó.

**Bài 12 — Pagination.** Vì sao cursor chỉ chứa khóa cuối có thể không đủ nếu comparator cho phép nhiều entry cùng khóa?

**Gợi ý:** Cần tie-break duy nhất hoặc ID ổn định để xác định vị trí tiếp theo.

## 22. Checklist thiết kế prefix search và autocomplete

Trước khi đưa Trie vào sản phẩm, hãy xác định:

1. **Đơn vị cạnh:** byte, code point, grapheme hay token?
2. **Normalization:** NFC/NFD, casefold và xử lý dấu có nhất quán?
3. **Terminal:** có phân biệt prefix node với khóa hoàn chỉnh?
4. **Prefix semantics:** tiền tố rỗng có trả mọi khóa không?
5. **Enumeration order:** code point, locale collation hay comparator riêng?
6. **Limit:** có dừng sớm và trả ít kết quả khi được yêu cầu?
7. **Ranking:** từ điển, popularity, relevance hay cá nhân hóa?
8. **Top-k:** quét toàn bộ, heap kích thước k, cache top-k hay branch-and-bound?
9. **Cache invalidation:** score thay đổi thì metadata ancestor được cập nhật thế nào?
10. **Deletion:** chỉ prune node không terminal và không có child?
11. **Pagination:** cursor có ổn định khi dữ liệu thay đổi?
12. **Memory:** Trie thường, radix trie hay mảng đã sort phù hợp hơn?
13. **Complexity:** đã tính cả subtree visited, sorting và kích thước output?
14. **Privacy:** nếu ranking cá nhân hóa, dữ liệu người dùng và thời gian lưu được kiểm soát?

## 23. Tổng kết

Trie hỗ trợ liệt kê theo tiền tố bằng hai bước: **đi theo các ký tự của prefix để tìm nút bắt đầu**, rồi **duyệt cây con để thu thập các nút terminal**. Một nút tồn tại chỉ cho biết tiền tố đó xuất hiện trên đường đi; nó chỉ là một khóa hoàn chỉnh khi được đánh dấu terminal. Nếu cần thứ tự từ điển, phải xác định comparator và duyệt children theo đúng thứ tự.

Chi phí tìm nút prefix thường là `O(p)`. Chi phí liệt kê phụ thuộc số nút được thăm và tổng độ dài kết quả; nếu sắp xếp children tại mỗi node, phải tính thêm chi phí sắp xếp. `limit` giúp dừng sớm khi có thể, nhưng không tự bảo đảm `O(p+k)` trong mọi trường hợp.

Autocomplete còn cần quyết định thứ tự gợi ý. Có thể duyệt rồi xếp hạng, dùng heap top-k, cache top-k tại node hoặc lưu cận score để pruning. Mỗi cách đổi chi phí truy vấn, cập nhật và bộ nhớ. Với tiếng Việt, cần normalize nhất quán và quyết định rõ có phân biệt dấu hay không. **Thiết kế tốt bắt đầu từ hợp đồng prefix, terminal, comparator, ranking và cập nhật**, sau đó mới chọn Trie thường, radix trie hoặc một chỉ mục khác.
