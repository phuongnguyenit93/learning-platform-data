# Chọn thông tin phụ dựa trên phép truy vấn cần hỗ trợ

> **Học phần:** COMPUTER_SCIENCE_DATA_STRUCTURES  
> **Phạm vi:** Xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị. Học bất biến, thao tác và độ phức tạp về thời gian, bộ nhớ để lựa chọn cấu trúc phù hợp với từng bài toán.  
> **Chương:** Cây tăng cường

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Bắt đầu thiết kế cây tăng cường từ loại truy vấn mà ứng dụng cần trả lời.
2. Chọn metadata tối thiểu cho truy vấn đếm, chọn phần tử thứ k, tổng đoạn, tìm theo ngưỡng và giao khoảng.
3. Phân biệt metadata dùng để trả lời truy vấn với metadata chỉ phục vụ cân bằng cây.
4. Xác định phép gộp, giá trị cơ sở và điều kiện để metadata được cập nhật cục bộ.
5. Nhận biết khi nào cần thêm subtree size, sum, min/max, max endpoint, weight hoặc max prefix.
6. Phân tích ảnh hưởng của khóa trùng, số âm, cập nhật thường xuyên và miền truy vấn.
7. So sánh augmented BST với prefix sum, Fenwick tree và segment tree.
8. Lập kế hoạch kiểm thử để bảo đảm metadata luôn khớp với nội dung cây.

## 1. Thiết kế từ câu hỏi, không bắt đầu từ một trường metadata

Một cây tìm kiếm cân bằng đã hỗ trợ tìm khóa, chèn, xóa, predecessor, successor và duyệt theo thứ tự. Nhưng khi ứng dụng hỏi những điều phức tạp hơn, ta cần thêm thông tin để tránh duyệt nhiều nút.

Ví dụ:

- “Có bao nhiêu đơn hàng có mã nhỏ hơn X?”
- “Đơn hàng đứng thứ 100 theo thời gian tạo là đơn nào?”
- “Tổng giá trị giao dịch trong khoảng khóa [L, R) là bao nhiêu?”
- “Giao dịch đầu tiên khiến tổng tiền tích lũy đạt 1 tỷ là giao dịch nào?”
- “Lịch hẹn nào giao với khung thời gian [a, b]?”
- “Trong cây con này, giá trị lớn nhất là bao nhiêu?”

Mỗi câu hỏi cần một loại thông tin khác nhau. Không nên thêm mọi trường có thể nghĩ ra vào mọi nút. Mỗi metadata làm tăng bộ nhớ và số công việc phải thực hiện sau insert, delete, update hoặc rotation.

Quy tắc thiết kế:

1. Viết chính xác truy vấn cần trả lời.
2. Xác định thông tin tối thiểu đủ để bỏ qua một phần cây hoặc tính kết quả.
3. Viết công thức metadata từ cây con trái, dữ liệu nút và cây con phải.
4. Xác định giá trị của cây rỗng.
5. Kiểm tra phép tính có chi phí cố định hay không.
6. Kiểm tra metadata có thể được duy trì sau mọi thay đổi cấu trúc hay không.
7. So sánh tổng chi phí cập nhật với lợi ích truy vấn.

## 2. Nhìn truy vấn theo hình dạng của kết quả

Có thể phân loại truy vấn trước khi chọn metadata:

| Dạng truy vấn | Câu hỏi ví dụ | Thông tin thường cần |
| --- | --- | --- |
| Đếm theo thứ tự khóa | Có bao nhiêu khóa nhỏ hơn x? | Subtree size |
| Chọn theo thứ tự | Phần tử thứ k là gì? | Subtree size |
| Tổng hợp theo đoạn khóa | Tổng value trong [L, R)? | Subtree aggregate như sum |
| Cực trị trong cây con | Min/max của value là bao nhiêu? | Subtree min/max |
| Tìm theo tổng tích lũy | Prefix đầu tiên đạt ngưỡng? | Subtree weight hoặc max prefix |
| Giao khoảng | Có interval nào giao truy vấn? | Subtree max endpoint |
| Tìm một nhánh còn khả năng thỏa | Có cây con nào chứa ứng viên? | Metadata dùng làm cận/pruning |

Đây là điểm xuất phát, không phải bảng ánh xạ cứng. Một truy vấn có thể cần nhiều metadata, và cùng một metadata có thể phục vụ nhiều truy vấn.

## 3. Trước hết, xác định cây có cần tăng cường hay không

Không phải truy vấn nào cũng cần metadata bổ sung.

| Truy vấn | BST có thứ tự đã đủ? | Metadata bổ sung |
| --- | --- | --- |
| Tìm khóa chính xác | Có | Không |
| Tìm predecessor/successor | Có | Không |
| Duyệt khóa tăng dần | Có | Không |
| Đếm số khóa nhỏ hơn x | Chưa đủ để đạt O(log n) | Subtree size |
| Tìm phần tử thứ k | Chưa đủ để đạt O(log n) | Subtree size |
| Tổng value theo đoạn khóa | Cần duyệt nhiều nút nếu không có tổng hợp | Subtree sum |
| Tìm khoảng giao truy vấn | Cần duyệt nhiều interval nếu không có cận | Subtree max endpoint |

Một BST không cân bằng có chiều cao O(n). Nếu mục tiêu là O(log n), trước tiên cần bảo đảm chiều cao bằng AVL, red-black tree hoặc một cấu trúc cân bằng phù hợp. Metadata không tự làm cây cân bằng.

## 4. Truy vấn đếm và chọn phần tử thứ k: lưu subtree size

Nếu ứng dụng cần biết có bao nhiêu phần tử nằm trước một khóa hoặc cần chọn phần tử thứ k, metadata phù hợp là số phần tử trong cây con.

### 4.1. Công thức

~~~text
size(null) = 0
size(x) = size(x.left) + count(x) + size(x.right)
~~~

Nếu mỗi khóa xuất hiện một lần, count(x) = 1. Nếu một node đại diện cho nhiều bản ghi cùng khóa, count(x) là số bản ghi ở node đó.

### 4.2. Truy vấn rank

rank(x) trả số bản ghi có khóa nhỏ hơn x.

Khi đi tại nút v:

- Nếu x <= v.key, đi sang trái.
- Nếu x > v.key, mọi bản ghi ở cây con trái và tại v đều nhỏ hơn x; cộng size(v.left) + count(v) rồi đi phải.

Mỗi bước đi xuống một tầng. Với cây cân bằng, rank tốn O(log n).

### 4.3. Truy vấn select

Muốn chọn bản ghi thứ k theo thứ tự tăng dần:

- Nếu k <= size(left), đi trái.
- Nếu size(left) < k <= size(left)+count(v), kết quả nằm tại v.
- Nếu k > size(left)+count(v), đi phải với k -= size(left)+count(v).

Điều kiện hợp lệ là 1 <= k <= size(root). Với cây cân bằng, select tốn O(log n).

### 4.4. Ví dụ ứng dụng

Một bảng xếp hạng lưu người chơi theo điểm. Nếu mỗi điểm là duy nhất, subtree size cho phép lấy người đứng thứ k và tính vị trí xếp hạng của một người. Nếu nhiều người có cùng điểm, có thể:

- Lưu count hoặc bucket người chơi tại node điểm.
- Hoặc dùng khóa ghép (score, player_id) để xác định thứ tự toàn phần.

Phải quyết định rank tính theo số mức điểm hay số người chơi. Hai câu hỏi này cần cách đếm khác nhau.

## 5. Truy vấn tổng hợp theo đoạn khóa: lưu subtree aggregate

Nếu cần tổng, min, max hoặc một phép gộp khác trên các khóa thuộc [L, R), có thể lưu aggregate của toàn cây con.

### 5.1. Tổng theo cây con

Với mỗi node:

~~~text
total(null) = 0
total(x) = total(x.left) + value(x) + total(x.right)
~~~

Ta tính tổng value của các khóa nhỏ hơn x bằng cách đi từ gốc:

~~~python
def total(node):
    return node.total if node is not None else 0


def prefix_total_less_than(node, key):
    result = 0

    while node is not None:
        if key <= node.key:
            node = node.left
        else:
            result += total(node.left) + node.value
            node = node.right

    return result
~~~

Tổng trên đoạn khóa nửa mở [L, R) là:

~~~text
range_sum(L, R) =
    prefix_total_less_than(R)
    - prefix_total_less_than(L)
~~~

Hai lần đi theo chiều cao cây. Với AVL/red-black tree, truy vấn O(log n), giả sử total được duy trì đúng.

Nếu một node đại diện cho nhiều bản ghi cùng khóa, value trong công thức phải là tổng value của bucket tại node, hoặc node phải lưu riêng bucket_sum. Khi đó total(left) + bucket_sum(node) + total(right) vẫn là công thức cục bộ.

### 5.2. Chọn phép gộp theo câu hỏi

| Truy vấn | Metadata | Giá trị cây rỗng |
| --- | --- | --- |
| Tổng | sum(left) + value + sum(right) | 0 |
| Tích | product(left) * value * product(right) | 1 |
| Min | min(min(left), value, min(right)) | +infinity |
| Max | max(max(left), value, max(right)) | -infinity |
| Bitwise OR | or(left), value, or(right) | 0 |
| GCD | gcd(gcd(left), value, gcd(right)) | 0 |

Phép gộp nên kết hợp để kết quả toàn cây con không phụ thuộc cách cây được phân nhóm sau rotation. Phép gộp không nhất thiết giao hoán: nếu thứ tự inorder có ý nghĩa, hãy giữ đúng thứ tự left ⊗ value ⊗ right.

Lưu ý: dùng hiệu hai prefix như ở mục 5.1 cần một phép toán có phép nghịch đảo, chẳng hạn phép cộng trên số nguyên/số thực. Min và max không có phép trừ tương ứng. Vì vậy, không thể lấy prefix_min(R) trừ prefix_min(L) để tính min trên [L, R). Với min/max đoạn, cần truy vấn đệ quy kết hợp metadata của các cây con nằm trọn trong đoạn, hoặc dùng segment tree nếu miền truy vấn là chỉ số.

### 5.3. Min/max trên một đoạn khóa

Giả sử cây được sắp theo key và mỗi node lưu subtree_min/subtree_max của thuộc tính cần truy vấn. Khi truy vấn [L, R):

1. Bỏ qua cây con nếu toàn bộ miền khóa của nó nằm ngoài [L, R).
2. Nếu biết toàn bộ cây con nằm trong [L, R), trả trực tiếp subtree_min hoặc subtree_max.
3. Nếu cây con chỉ giao một phần với đoạn, tiếp tục đi xuống và gộp kết quả của các phần liên quan.

Để nhận biết cây con nằm trọn trong đoạn, có thể truyền cận khóa từ tổ tiên xuống hoặc lưu min_key/max_key của cây con. Trên cây cân bằng, truy vấn đoạn có thể chỉ phải đi theo hai đường biên và lấy aggregate của các cây con được bao phủ hoàn toàn. Nếu không có cách nhận biết cây con được bao phủ, truy vấn có thể phải thăm nhiều nút hơn.

Với cận khóa truyền xuống, ta xem cây con có miền ranh giới [lo, hi):

- Nếu hi <= L hoặc R <= lo, cây con nằm ngoài truy vấn và trả identity.
- Nếu L <= lo và hi <= R, toàn bộ cây con nằm trong truy vấn và trả metadata tại gốc.
- Nếu chỉ giao một phần, tiếp tục truy vấn trái, nút hiện tại và phải theo đúng thứ tự inorder.

Đối với min, identity là +infinity; đối với max, identity là -infinity. Cách này minh họa vì sao metadata toàn cây con có thể tránh duyệt mọi nút trong đoạn.

### 5.4. Min/max theo value khác min/max theo key

BST đã biết khóa nhỏ nhất và lớn nhất bằng cách đi trái/phải. Nhưng nếu truy vấn hỏi giá trị nhỏ nhất của một thuộc tính khác, chẳng hạn đơn hàng có amount nhỏ nhất trong cây con sắp theo created_at, cần lưu:

~~~text
subtree_min_amount(x) =
    min(amount(x),
        subtree_min_amount(x.left),
        subtree_min_amount(x.right))
~~~

Metadata này có thể giúp pruning khi truy vấn giới hạn amount. Cần định nghĩa chính xác truy vấn và cách kết hợp điều kiện theo key với điều kiện theo amount; một trường min đơn lẻ không tự giải quyết mọi truy vấn hai chiều.

## 6. Tìm theo tổng tích lũy: subtree weight

Giả sử mỗi node có một trọng số không âm weight. Ứng dụng muốn tìm phần tử chứa vị trí thứ k trong một dãy mà mỗi phần tử đại diện cho nhiều đơn vị.

Ví dụ:

~~~text
Khóa:       A   B   C   D
Weight:     2   0   3   1
Prefix:     2   2   5   6
~~~

Nếu k = 4, phần tử C chứa vị trí thứ 4.

### 6.1. Metadata cần lưu

~~~text
weight_sum(null) = 0
weight_sum(x) =
    weight_sum(x.left) + weight(x) + weight_sum(x.right)
~~~

Khi chọn vị trí k:

1. Nếu k <= weight_sum(left), đi trái.
2. Nếu weight_sum(left) < k <= weight_sum(left)+weight(x), chọn node hiện tại.
3. Nếu lớn hơn, trừ weight_sum(left)+weight(x) khỏi k rồi đi phải.

Điều kiện là mọi weight không âm và 1 <= k <= weight_sum(root). Nếu weight bằng 0, node không chứa vị trí nào nhưng vẫn có thể nằm trong cây.

### 6.2. Ví dụ ứng dụng

- Chọn một sản phẩm theo số lượng tồn kho tích lũy.
- Chọn người dùng theo trọng số xác suất rời rạc.
- Tìm phân vị trong dữ liệu tần suất đã nén tọa độ.
- Chọn một tác vụ theo tổng số đơn vị công việc mà nó đại diện.

Đây là weighted select. Nếu mọi weight đều bằng 1, nó trở thành select dựa trên subtree size.

### 6.3. Vì sao weight phải không âm?

Thuật toán đi trái/phải dựa vào việc tổng trọng số tiền tố không giảm. Nếu có weight âm, một tổng lớn ở cây con trái có thể bị bù trừ bởi giá trị âm ở phần sau; ý nghĩa “vị trí thứ k” không còn đúng.

Nếu bài toán thực sự hỏi prefix đầu tiên có tổng đạt ngưỡng khi có số âm, chỉ lưu tổng subtree là chưa đủ. Có thể cần lưu thêm max_prefix:

~~~text
total(x) = total(L) + value(x) + total(R)

max_prefix(x) =
    max(max_prefix(L),
        total(L) + value(x),
        total(L) + value(x) + max_prefix(R))
~~~

Ở đây max_prefix xét các prefix không rỗng; cây rỗng dùng -infinity. Metadata này cho biết cây con có prefix nào đạt ngưỡng sau khi cộng với tổng offset trước cây con hay không. Cách tìm phải truyền offset tích lũy khi đi xuống. Đây là metadata mạnh hơn subtree weight và có thể phục vụ truy vấn khác nhau.

Với offset là tổng các phần tử đứng trước cây con hiện tại, có thể tìm phần tử đầu tiên làm tổng đạt target như sau:

~~~python
def first_prefix_at_least(node, target, offset=0):
    if node is None:
        return None

    left_total = node.left.total if node.left else 0
    left_max = (
        node.left.max_prefix
        if node.left
        else float("-inf")
    )

    if node.left is not None and offset + left_max >= target:
        return first_prefix_at_least(
            node.left, target, offset
        )

    offset += left_total
    if offset + node.value >= target:
        return node

    offset += node.value
    return first_prefix_at_least(
        node.right, target, offset
    )
~~~

Nếu không có prefix nào đạt target, hàm trả None. Cây phải lưu total và max_prefix chính xác; với cây cân bằng, đường tìm kiếm có O(log n) nút. max_prefix ở đây là prefix **không rỗng**, nên một cây con rỗng không tự thỏa ngưỡng.

## 7. Truy vấn giao khoảng: subtree max endpoint

Khi lưu các khoảng thời gian, mỗi node có [start, end] và cây được sắp theo (start, unique_id).

Một truy vấn hỏi có khoảng nào giao với [q_start, q_end] không.

### 7.1. Metadata

Lưu endpoint lớn nhất trong mỗi cây con:

~~~text
max_end(null) = -infinity
max_end(x) = max(
    end(x),
    max_end(x.left),
    max_end(x.right)
)
~~~

Nếu left.max_end < q_start, mọi khoảng ở cây con trái kết thúc trước truy vấn và có thể bỏ qua nhánh đó.

Với khoảng đóng, hai khoảng [a, b] và [c, d] giao nhau khi:

~~~text
a <= d and c <= b
~~~

Nếu dùng khoảng nửa mở [a, b), điều kiện biên thay đổi; cần thống nhất quy ước trong toàn bộ hệ thống.

### 7.2. Tìm một khoảng giao

Với interval tree cân bằng:

1. Nếu khoảng ở node hiện tại giao truy vấn, trả về node.
2. Nếu cây con trái tồn tại và left.max_end >= q_start, đi trái.
3. Nếu không, đi phải.

Với cấu trúc interval tree chuẩn và khóa theo start, cách tìm một khoảng giao đi theo một đường xuống cây và có thời gian O(log n) khi cây cân bằng.

### 7.3. Khi nào max_end chưa đủ?

Nếu cần liệt kê tất cả khoảng giao truy vấn, một lần tìm một khoảng là chưa đủ. Thuật toán phải tiếp tục duyệt các nhánh còn khả năng giao và pruning bằng max_end. Chi phí phụ thuộc số nhánh đã thăm và số kết quả; không được mặc định mọi truy vấn liệt kê đều O(log n).

Nếu truy vấn còn thêm điều kiện khác như loại sự kiện, trạng thái hoặc owner, một max_end đơn lẻ có thể không đủ để prune. Có thể cần metadata bổ sung, chỉ mục riêng hoặc cấu trúc nhiều chiều.

## 8. Truy vấn cực trị và pruning

Một dạng truy vấn khác không yêu cầu tính tổng mà cần tìm một ứng viên có thể thỏa điều kiện.

Ví dụ:

- Tìm đơn hàng có amount lớn nhất.
- Tìm cây con có giá trị nhỏ nhất không nhỏ hơn X.
- Tìm một node có điểm ưu tiên vượt ngưỡng.

Nếu mỗi node lưu subtree maximum:

~~~text
subtree_max(x) =
    max(value(x), subtree_max(x.left), subtree_max(x.right))
~~~

Khi subtree_max(x) < threshold, có thể loại bỏ toàn bộ cây con x khỏi tìm kiếm ứng viên có value >= threshold.

Tương tự, subtree minimum có thể loại nhánh khi subtree_min(x) > threshold trong truy vấn tìm value <= threshold.

Nếu cần tìm một node bất kỳ có value >= threshold, có thể đi theo một đường:

~~~python
def find_value_at_least(node, threshold):
    while node is not None:
        if node.subtree_max < threshold:
            return None

        if (
            node.left is not None
            and node.left.subtree_max >= threshold
        ):
            node = node.left
        elif node.value >= threshold:
            return node
        else:
            node = node.right

    return None
~~~

Vì subtree_max bảo đảm rằng nhánh được chọn có ít nhất một ứng viên, thuật toán chỉ đi một đường và tốn O(h), tức O(log n) nếu cây cân bằng. Nếu truy vấn có thêm điều kiện mà subtree_max không phản ánh, thuật toán có thể phải thử nhiều nhánh; khi đó không còn cận một đường.

### 8.1. Metadata làm cận trên/cận dưới

Metadata dùng để pruning phải là cận đúng:

- Cận trên không được nhỏ hơn giá trị thực lớn nhất trong cây con.
- Cận dưới không được lớn hơn giá trị thực nhỏ nhất trong cây con.

Nếu metadata bị stale hoặc cập nhật thiếu, thuật toán có thể loại bỏ nhầm cây con chứa đáp án. Vì vậy, tính đúng của metadata là một phần của tính đúng thuật toán, không chỉ là tối ưu hiệu năng.

## 9. Từ truy vấn đến metadata: bảng quyết định

| Truy vấn cần hỗ trợ | Metadata gợi ý | Điều kiện quan trọng | Chi phí trên cây cân bằng |
| --- | --- | --- | --- |
| Đếm khóa nhỏ hơn x | subtree size/count | Xác định cách xử lý khóa trùng | O(log n) |
| Chọn phần tử thứ k | subtree size/count | k nằm trong [1, tổng count] | O(log n) |
| Tổng value trong [L, R) | subtree sum | Phép cộng có thể duy trì cục bộ | O(log n) |
| Min/max value trong cây con đã biết gốc | subtree min/max | Cây con được xác định sẵn | O(1) đọc metadata |
| Min/max value trên đoạn khóa | subtree min/max và cách nhận biết cây con phủ trọn đoạn | Phép gộp min/max không có phép trừ prefix | O(log n) khi chỉ thăm hai biên và các subtree phủ trọn |
| Chọn theo trọng số | subtree weight sum | Weight không âm; k không vượt tổng | O(log n) |
| Prefix đầu tiên đạt ngưỡng, có số âm | subtree total + max_prefix | Phải lưu đúng max prefix không rỗng và offset | O(log n) |
| Tìm một interval giao truy vấn | subtree max_end | Cây sắp theo start; quy ước endpoint nhất quán | O(log n) |
| Tìm một value >= threshold | subtree max | Metadata là cận đúng và không có bộ lọc phụ | O(h), O(log n) nếu cân bằng |
| Tìm ứng viên có nhiều điều kiện | Nhiều metadata/cận phù hợp | Các cận phải loại nhánh an toàn | Có thể O(n) nếu phải thăm nhiều nhánh |

Đọc metadata của một subtree có thể O(1), nhưng xác định subtree nào bao phủ truy vấn vẫn có thể cần đi O(log n) đường cây. Cần phân biệt chi phí đọc một trường với chi phí hoàn thành truy vấn.

## 10. Chọn augmented tree hay cấu trúc khác?

Metadata không phải lúc nào cũng là giải pháp tốt nhất. Cấu trúc dữ liệu nên phản ánh miền khóa, loại cập nhật và hình dạng truy vấn.

| Workload | Cấu trúc nên cân nhắc | Lý do |
| --- | --- | --- |
| Khóa động, cần rank/select và range scan | Augmented balanced BST | Giữ thứ tự khóa và cập nhật động |
| Mảng tĩnh, nhiều truy vấn tổng đoạn | Prefix sum | Tiền xử lý O(n), truy vấn O(1) |
| Mảng có point update và range sum | Fenwick tree | Update/query O(log n), cấu trúc gọn |
| Mảng có nhiều loại range aggregate | Segment tree | Kết hợp metadata trên đoạn và hỗ trợ cập nhật |
| Dữ liệu động, cần interval overlap | Interval tree | max endpoint giúp pruning |
| Chỉ cần exact lookup, không cần thứ tự | Hash map/set | Tra cứu trung bình O(1) |
| Cần worst-case O(log n) theo khóa | AVL/Red-black tree, có thể tăng cường | Chiều cao được bảo đảm |

### 10.1. Augmented BST và Fenwick tree

Fenwick tree phù hợp khi chỉ số là miền rời rạc đã biết hoặc có thể nén tọa độ, và truy vấn tập trung vào tổng prefix/range. Nó không tự cung cấp predecessor/successor theo khóa tùy ý như balanced BST.

Augmented BST phù hợp khi khóa được thêm/xóa động và cần thứ tự, rank, select hoặc range scan theo khóa.

### 10.2. Augmented BST và segment tree

Segment tree lưu aggregate theo đoạn của một miền chỉ số. Nó phù hợp khi truy vấn theo index hoặc range cố định, có thể lưu nhiều aggregate.

Augmented BST lưu aggregate theo cây con của khóa đang tồn tại. Nó phù hợp khi tập khóa thay đổi động hoặc truy vấn dựa trên thứ tự khóa.

### 10.3. Không tăng cường nếu truy vấn không cần

Nếu ứng dụng chỉ cần tìm chính xác khóa, thêm subtree sum, max_end và count sẽ làm insert/delete phức tạp hơn mà không mang lại lợi ích. Metadata cần được biện minh bởi truy vấn thực tế.

## 11. Đánh đổi giữa tốc độ truy vấn và chi phí cập nhật

Mỗi metadata bổ sung tạo ra ít nhất ba loại chi phí:

1. **Bộ nhớ:** thêm trường tại mỗi node.
2. **Cập nhật:** pull thêm phép tính sau insert/delete/rotation hoặc update value.
3. **Độ phức tạp triển khai:** nhiều bất biến hơn và nhiều cơ hội phát sinh bug hơn.

Nếu một node lưu size, sum, min, max, max_end và max_prefix, mỗi lần pull phải tính lại tất cả trường. Điều này vẫn có thể O(1) nếu mỗi trường dùng số phép toán cố định, nhưng code và test sẽ phức tạp hơn.

Hãy thêm metadata theo nhu cầu có thể đo được:

- Tần suất truy vấn.
- Chi phí của truy vấn nếu không có metadata.
- Tần suất cập nhật.
- Kích thước bộ nhớ cho mỗi node.
- Số loại metadata cần kết hợp.
- Yêu cầu worst-case hay chỉ cần hiệu năng trung bình.

Nếu một truy vấn hiếm khi chạy nhưng metadata làm mọi thao tác cập nhật đắt hơn, có thể nên duyệt cây khi truy vấn thay vì duy trì chỉ mục liên tục.

## 12. Kiểm tra metadata theo truy vấn

Một validator cần tính lại metadata từ cấu trúc thực tế, không dùng lại trường metadata đang được kiểm tra.

Ví dụ với size và sum:

~~~python
def validate_size_sum(node):
    if node is None:
        return 0, 0

    left_size, left_sum = validate_size_sum(node.left)
    right_size, right_sum = validate_size_sum(node.right)

    expected_size = left_size + 1 + right_size
    expected_sum = left_sum + node.value + right_sum

    assert node.size == expected_size
    assert node.total == expected_sum

    return expected_size, expected_sum
~~~

Với max_end:

~~~python
def validate_max_end(node):
    if node is None:
        return float("-inf")

    left_max = validate_max_end(node.left)
    right_max = validate_max_end(node.right)
    expected = max(node.end, left_max, right_max)

    assert node.max_end == expected
    return expected
~~~

Các validator này tốn O(n) vì phải duyệt toàn bộ cây. Chúng phù hợp cho test/debug, không nhất thiết chạy sau mỗi truy vấn production.

### 12.1. Kiểm thử đối chiếu với cách làm đơn giản

Với mỗi truy vấn được tăng cường, hãy tạo một phiên bản chậm nhưng dễ tin cậy:

- rank: duyệt inorder và đếm khóa nhỏ hơn x.
- select: duyệt inorder rồi lấy phần tử thứ k.
- range sum: duyệt tất cả node, cộng value nếu khóa nằm trong [L, R).
- interval overlap: quét toàn bộ interval.
- weighted select: duyệt tuần tự và cộng weight tới khi đạt k.

Sinh dữ liệu ngẫu nhiên, xen kẽ insert/delete/update và truy vấn; so sánh kết quả của cây tăng cường với phiên bản tham chiếu. Sau mỗi cập nhật, chạy validator để phát hiện lỗi ngay tại thao tác gây sai.

## 13. Ví dụ chọn metadata cho một hệ thống đặt lịch

Giả sử hệ thống lưu các lịch hẹn có:

~~~text
appointment_id
start_time
end_time
priority
owner_id
~~~

Các truy vấn:

1. Tìm lịch theo appointment_id.
2. Tìm mọi lịch giao với một khoảng thời gian.
3. Tìm lịch có priority lớn nhất.
4. Đếm lịch bắt đầu trước một thời điểm.

Có thể thiết kế:

- Hash map theo appointment_id cho exact lookup.
- Interval tree sắp theo (start_time, appointment_id), lưu max_end để tìm khoảng giao.
- Nếu cần top priority toàn cục, dùng heap hoặc một cây có metadata subtree max tùy việc có cần xóa/cập nhật theo thứ tự khác hay không.
- Nếu cần đếm lịch trước thời điểm t, lưu subtree size trong cây sắp theo start_time.

Không nhất thiết ép tất cả truy vấn vào một cây duy nhất. Một hệ thống có thể duy trì nhiều chỉ mục, mỗi chỉ mục phục vụ một dạng truy vấn, với chi phí đồng bộ khi lịch được thêm, sửa hoặc xóa.

Nếu start_time thay đổi, khóa BST thay đổi nên cần xóa và chèn lại trong interval tree. Nếu chỉ end_time thay đổi, có thể cập nhật max_end trên đường từ node đó lên gốc.

## 14. Quy trình lựa chọn metadata trong thực tế

Khi nhận một yêu cầu truy vấn mới:

1. Viết input và output chính xác, kể cả quy ước khóa trùng và biên đoạn.
2. Xác định truy vấn cần thứ tự khóa, tổng hợp, cực trị, đếm, chọn hay pruning.
3. Thử giải bằng cấu trúc hiện tại và đo chi phí.
4. Chọn thông tin tối thiểu giúp giảm số nhánh hoặc tổng hợp một cây con.
5. Viết công thức metadata và giá trị cơ sở cho cây rỗng.
6. Kiểm tra điều kiện toán học: phép gộp có kết hợp không, weight có âm không, endpoint là đóng hay nửa mở?
7. Xác định mọi thao tác làm metadata thay đổi.
8. Tính chi phí pull và bộ nhớ.
9. Viết validator độc lập và phiên bản truy vấn tham chiếu.
10. Đo workload thực tế trước khi thêm metadata tiếp theo.

## 15. Những lỗi thường gặp

1. **Chọn metadata trước khi xác định truy vấn:** dễ lưu trường không dùng tới.
2. **Nhầm size với height:** size đếm nút; height đo chiều dài đường đi dài nhất.
3. **Dùng subtree size để trả lời số bản ghi khi node gom nhiều khóa trùng:** phải lưu count hoặc bucket size.
4. **Dùng subtree sum để tìm phần tử thứ k:** sum không thay thế count nếu value không phải tần suất.
5. **Dùng weighted select khi weight âm:** prefix weight không còn đơn điệu.
6. **Chỉ lưu subtree total cho truy vấn prefix threshold có số âm:** cần metadata mạnh hơn như max_prefix để tìm lần đầu đạt ngưỡng.
7. **Dùng max_end nhưng sắp xếp cây theo một khóa không liên quan tới start:** quy tắc pruning của interval tree không còn đúng như mô tả.
8. **Dùng một metadata cho truy vấn liệt kê mọi kết quả mà không phân tích số nhánh thăm:** tìm một kết quả và liệt kê tất cả là hai bài toán khác nhau.
9. **Cho rằng min/max theo key đồng nghĩa min/max theo thuộc tính:** hai trường có thể khác nhau.
10. **Bỏ qua phép gộp không giao hoán:** cần giữ thứ tự inorder dù phép gộp không giao hoán.
11. **Không định nghĩa identity của cây rỗng:** pull có thể sai khi nút thiếu một hoặc hai con.
12. **Bỏ qua tần suất cập nhật:** metadata làm tăng chi phí mỗi lần insert/delete.
13. **Duy trì nhiều chỉ mục trùng lặp không có lý do:** làm tăng bộ nhớ và nguy cơ không đồng bộ.
14. **Không kiểm tra metadata sau rotation:** cấu trúc BST có thể đúng nhưng truy vấn tăng cường sai.
15. **Khẳng định O(log n) chỉ từ việc có metadata:** còn cần cây cân bằng và thuật toán truy vấn đi theo số đường có giới hạn.

## 16. Bài tập tự luyện

**Câu 1.** Vì sao nên bắt đầu thiết kế cây tăng cường từ truy vấn cần hỗ trợ?

**Câu 2.** Truy vấn “đếm số khóa nhỏ hơn x” cần metadata nào?

**Câu 3.** Truy vấn “phần tử thứ k” dùng subtree size ra sao?

**Câu 4.** Nếu một node đại diện cho nhiều bản ghi cùng khóa, công thức size cần thay đổi thế nào?

**Câu 5.** Muốn tính tổng value trên đoạn khóa [L, R), cần lưu gì?

**Câu 6.** Vì sao min/max theo value khác min/max theo key?

**Câu 7.** Weighted select cần điều kiện gì về weight?

**Câu 8.** Nếu weight có thể âm, vì sao thuật toán chọn theo tổng tích lũy không còn đúng?

**Câu 9.** Muốn tìm prefix đầu tiên đạt ngưỡng khi phần tử có thể âm, có thể cần thêm metadata nào ngoài total?

**Câu 10.** Interval tree lưu max_end để pruning ra sao?

**Câu 11.** Vì sao tìm một interval giao truy vấn khác với liệt kê tất cả interval giao truy vấn?

**Câu 12.** Khi nào Fenwick tree phù hợp hơn augmented BST?

**Câu 13.** Khi nào segment tree phù hợp hơn augmented BST?

**Câu 14.** Vì sao một cây có metadata vẫn cần AVL hoặc Red-black để có cận O(log n)?

**Câu 15.** Kể ba loại chi phí phát sinh khi thêm metadata.

**Câu 16.** Validator metadata nên tính giá trị kỳ vọng từ đâu?

**Câu 17.** Trong hệ thống đặt lịch, nếu start_time thay đổi thì cần thao tác gì với interval tree?

<details>
<summary>Gợi ý đáp án</summary>

1. Vì metadata phải phục vụ một truy vấn cụ thể; chọn trước dễ lưu thông tin dư thừa hoặc không đủ.
2. Subtree size hoặc tổng count.
3. So sánh k với size(left); nếu vượt qua left và node thì trừ phần đó rồi đi phải.
4. size(x) = size(left) + count(x) + size(right), với count là số bản ghi tại node.
5. Subtree sum; lấy prefix sum nhỏ hơn R trừ prefix sum nhỏ hơn L.
6. BST sắp theo key; value là thuộc tính khác có thể không theo thứ tự key.
7. Weight phải không âm và k phải nằm trong [1, tổng weight].
8. Prefix sum có thể giảm, nên không thể loại nhánh dựa trên tổng tích lũy đơn điệu.
9. Subtree total và max_prefix (cùng offset tích lũy khi đi xuống).
10. Nếu max_end của cây con trái nhỏ hơn query_start thì mọi khoảng ở trái kết thúc quá sớm và có thể bỏ qua.
11. Tìm một kết quả có thể đi theo một đường; liệt kê tất cả phải thăm mọi nhánh còn khả năng chứa kết quả.
12. Khi miền là chỉ số/tọa độ rời rạc và truy vấn chủ yếu là prefix/range sum với point update.
13. Khi truy vấn theo đoạn chỉ số và cần nhiều loại aggregate hoặc cập nhật điểm.
14. Metadata không giới hạn chiều cao; cây lệch vẫn có đường đi O(n).
15. Bộ nhớ, chi phí cập nhật/pull và độ phức tạp triển khai/kiểm thử.
16. Tính lại độc lập từ cấu trúc con và dữ liệu nút, không dựa vào trường metadata đang kiểm tra.
17. Xóa node theo khóa cũ và chèn lại theo khóa mới (start_time, appointment_id), đồng thời cập nhật max_end.

</details>

## Ghi nhớ

Hãy chọn metadata từ truy vấn: subtree size cho rank/select; subtree sum hoặc phép gộp khác cho truy vấn đoạn; subtree weight cho chọn theo trọng số không âm; max_end cho interval overlap; min/max cho pruning; total kết hợp max_prefix cho một số truy vấn ngưỡng khi dữ liệu có số âm.

Metadata chỉ có ích khi công thức cập nhật cục bộ, giá trị cây rỗng rõ ràng và mọi insert/delete/update/rotation đều duy trì được bất biến. Để đạt O(log n), còn cần cây cân bằng và thuật toán truy vấn đi theo số đường có giới hạn. So sánh chi phí cập nhật, bộ nhớ và workload thực tế trước khi thêm trường mới; đôi khi prefix sum, Fenwick tree, segment tree hoặc hash map phù hợp hơn.
