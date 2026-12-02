# Kiểm tra bảo toàn phần tử, thứ tự và tính nhất quán giữa các chỉ mục

Trong module **COMPUTER_SCIENCE_DATA_STRUCTURES**, ta học cách xây dựng và lựa chọn mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị dựa trên thao tác, bất biến cùng chi phí thời gian và bộ nhớ. Một cấu trúc dữ liệu có thể chạy đúng với vài ví dụ nhưng vẫn âm thầm làm mất phần tử, tạo phần tử trùng, đảo sai thứ tự hoặc để chỉ mục phụ trỏ đến bản ghi đã bị xóa.

Kiểm chứng cấu trúc dữ liệu vì thế cần nhiều hơn việc so sánh một kết quả mẫu. Ta phải xác định điều gì cần được bảo toàn sau mỗi thao tác, thứ tự nào phải được duy trì và các cách tra cứu khác nhau có còn mô tả cùng một tập dữ liệu hay không. Ba nhóm kiểm tra quan trọng là **bảo toàn phần tử**, **bảo toàn thứ tự** và **nhất quán giữa các chỉ mục**.

## 1. Bắt đầu từ hợp đồng và bất biến

Trước khi viết kiểm thử, hãy mô tả hợp đồng của cấu trúc dữ liệu:

- Trạng thái hợp lệ của cấu trúc là gì?
- Mỗi thao tác nhận đầu vào nào và trả về kết quả gì?
- Thao tác được phép thay đổi phần nào của trạng thái?
- Những thuộc tính nào phải đúng trước và sau thao tác?
- Trường hợp phần tử không tồn tại, khóa trùng hoặc cấu trúc rỗng được xử lý thế nào?

**Bất biến** (invariant) là điều kiện phải luôn đúng đối với mọi trạng thái hợp lệ của cấu trúc. Ví dụ:

- Mảng có **size** phần tử hợp lệ và **capacity** chỗ chứa thì **0 ≤ size ≤ capacity**.
- Stack biểu diễn đúng thứ tự vào sau ra trước.
- Queue trả phần tử theo thứ tự enqueue.
- Cây tìm kiếm giữ quan hệ thứ tự giữa khóa của node và các cây con.
- Heap giữ tính chất cha ưu tiên hơn hoặc bằng các con trong min-heap.
- Chỉ mục phụ không chứa khóa trỏ đến bản ghi không tồn tại.

Một thao tác đúng phải bắt đầu từ trạng thái hợp lệ và đưa cấu trúc đến trạng thái hợp lệ tiếp theo, đồng thời trả kết quả phù hợp với hợp đồng.

Nên tách hai loại kiểm tra:

1. **Kiểm tra kết quả bên ngoài:** người dùng thấy đúng phần tử, đúng thứ tự và đúng giá trị trả về.
2. **Kiểm tra trạng thái bên trong:** các con trỏ, kích thước, bucket, metadata và chỉ mục phụ vẫn thỏa bất biến.

Một cấu trúc có thể trả đúng kết quả trong một lần gọi nhưng để lại trạng thái nội bộ hỏng, khiến lỗi chỉ xuất hiện ở thao tác sau.

## 2. Bảo toàn phần tử là gì?

Bảo toàn phần tử có nghĩa là một thao tác chỉ thêm, xóa, thay thế hoặc biến đổi phần tử theo đúng hợp đồng. Những phần tử không thuộc phạm vi thay đổi phải vẫn hiện diện với số lần xuất hiện thích hợp.

Cần phân biệt **tập hợp** (set) và **đa tập hợp** (multiset):

- Set chỉ quan tâm một giá trị có xuất hiện hay không; số lần xuất hiện không quan trọng.
- Multiset quan tâm cả số lần xuất hiện của mỗi giá trị.

Ví dụ:

~~~text
Trước: [A, B, A, C]
Sau khi sắp xếp đúng: [A, A, B, C]
~~~

Hai dãy có cùng phần tử và số lần xuất hiện, dù vị trí đã thay đổi. Nếu chỉ so sánh set, ta sẽ không phát hiện trường hợp một phần tử A bị mất và một phần tử khác bị nhân đôi theo cách làm tập giá trị không đổi.

Một cách kiểm tra tổng quát là so sánh đa tập:

~~~python
from collections import Counter

before = ["A", "B", "A", "C"]
after = ["A", "A", "B", "C"]

assert Counter(before) == Counter(after)
~~~

Cách này phù hợp khi các phần tử có thể băm được. Với bản ghi phức tạp hoặc không hashable, có thể so sánh theo ID duy nhất, chuẩn hóa thành tuple hoặc dùng bộ đếm theo khóa định danh.

Không phải thao tác nào cũng phải bảo toàn toàn bộ phần tử. Cần xác định đúng quy tắc:

| Thao tác | Điều phải kiểm tra |
|---|---|
| Sắp xếp | Đa tập trước và sau bằng nhau |
| Đảo mảng | Đa tập không đổi; thứ tự là đảo ngược |
| Lọc theo điều kiện | Kết quả gồm đúng các phần tử thỏa điều kiện, giữ số lần xuất hiện |
| Chèn | Kết quả gồm toàn bộ phần tử cũ và đúng một phần tử mới |
| Xóa một phần tử | Chỉ giảm số lần xuất hiện của phần tử mục tiêu theo hợp đồng |
| Cập nhật giá trị | ID hoặc danh tính bản ghi được giữ; trường thay đổi đúng như yêu cầu |
| Hợp nhất hai tập dữ liệu | Mỗi phần tử xuất hiện đúng theo quy tắc trùng lặp đã chọn |

Ví dụ, xóa một giá trị khỏi multiset thường chỉ xóa một lần xuất hiện; xóa khỏi set loại bỏ sự hiện diện của giá trị đó. Hai hợp đồng này khác nhau và phải được thể hiện rõ trong kiểm thử.

## 3. Kiểm tra thứ tự sau thao tác

Thứ tự có thể là một phần của hợp đồng hoặc chỉ là đặc tính triển khai. Hãy xác định cấu trúc thuộc trường hợp nào trước khi kiểm thử.

### Thứ tự tuyến tính

Với mảng hoặc danh sách, thứ tự tuyến tính là vị trí trước/sau của các phần tử. Stack và queue cũng có quy tắc thứ tự riêng:

- Stack: phần tử được push sau cùng phải được pop trước.
- Queue: phần tử enqueue trước phải được dequeue trước.
- Deque: thêm và lấy phần tử ở cả hai đầu theo quy tắc đã định nghĩa.

Ví dụ, một queue nhận các phần tử A, B, C thì các lần dequeue thành công phải lần lượt trả A, B, C nếu không có thao tác xóa hoặc thay đổi khác.

### Thứ tự sắp xếp

Với cấu trúc có thứ tự, cần kiểm tra quan hệ giữa các phần tử kề nhau. Nếu dãy được sắp xếp tăng dần theo hàm so sánh **less**, điều kiện là:

~~~python
for i in range(1, len(values)):
    assert not less(values[i], values[i - 1])
~~~

Điều kiện này kiểm tra không có phần tử nào đứng sau lại nhỏ hơn phần tử đứng trước theo comparator. Với thứ tự giảm dần, đảo hướng so sánh tương ứng.

Không nên mặc định mọi kiểu dữ liệu đều có thể so sánh bằng toán tử nhỏ hơn. Nếu cấu trúc nhận comparator tùy chỉnh, bộ kiểm tra phải dùng đúng comparator đó. Comparator cũng cần có quy tắc nhất quán; nếu kết quả so sánh thay đổi tùy thời điểm hoặc vi phạm tính bắc cầu, thứ tự của cây và thuật toán sắp xếp có thể không còn xác định.

### Thứ tự ổn định

Một thuật toán sắp xếp **ổn định** giữ nguyên thứ tự tương đối của các phần tử có khóa bằng nhau. Ví dụ, các đơn hàng cùng ngày vẫn giữ thứ tự ban đầu khi sắp xếp theo ngày.

Để kiểm tra tính ổn định, có thể gắn chỉ số ban đầu vào mỗi phần tử:

~~~python
items = [
    ("Lan", 2),
    ("Minh", 1),
    ("An", 2),
    ("Binh", 1),
]

tagged = [(key, original_pos, name)
          for original_pos, (name, key) in enumerate(items)]

result = candidate_sort(tagged, key=lambda x: x[0])

for i in range(1, len(result)):
    previous = result[i - 1]
    current = result[i]
    if previous[0] == current[0]:
        assert previous[1] < current[1]
~~~

Chỉ kiểm tra ổn định khi hợp đồng yêu cầu. Một thuật toán sắp xếp không ổn định vẫn có thể hoàn toàn đúng nếu chỉ cam kết thứ tự theo khóa.

## 4. Kiểm tra các cấu trúc cơ bản

Mỗi cấu trúc có bất biến riêng. Kiểm tra chung về số phần tử nên đi cùng kiểm tra chuyên biệt cho cấu trúc đó.

| Cấu trúc | Bất biến cần kiểm tra | Kiểm tra sau thao tác |
|---|---|---|
| Mảng động | **0 ≤ size ≤ capacity**; các phần tử hợp lệ nằm trong vùng đã dùng | Chèn/xóa không mất phần tử; resize giữ nguyên thứ tự |
| Danh sách liên kết | Liên kết next/prev hợp lệ; head/tail nhất quán; không có chu trình nếu không cho phép | Duyệt đủ node, đếm đúng size, node hai chiều trỏ ngược chính xác |
| Stack | Thứ tự LIFO | Chuỗi pop khớp chuỗi push theo chiều ngược, bỏ qua phần tử đã xóa theo hợp đồng |
| Queue | Thứ tự FIFO | Chuỗi dequeue khớp thứ tự enqueue |
| Hash table | Mỗi khóa nằm ở vị trí/bucket phù hợp; không mất khóa khi resize | Tìm lại được mọi khóa; số lượng và quy tắc trùng lặp đúng |
| Cây tìm kiếm | Quan hệ thứ tự đúng trên toàn cây; node không vi phạm quy tắc trùng khóa | Duyệt inorder có thứ tự; số node và liên kết đúng |
| Heap | Cha thỏa quan hệ ưu tiên với từng con | Phần tử lấy liên tiếp theo thứ tự ưu tiên; số phần tử được bảo toàn |
| Đồ thị | Danh sách kề và metadata tuân thủ quy ước có hướng/vô hướng | Mọi cạnh có đầu mút hợp lệ; cạnh đối xứng nếu đồ thị vô hướng |

### Danh sách liên kết

Chỉ kiểm tra **head.next** hoặc **tail.prev** là chưa đủ. Với danh sách hai chiều, mỗi liên kết phải nhất quán ở cả hai hướng:

- Nếu **x.next = y** thì **y.prev = x**.
- Nếu **x.prev = y** thì **y.next = x**.
- **head.prev** và **tail.next** phải rỗng nếu danh sách không dùng sentinel.
- Số node duyệt được phải bằng **size**.
- Nếu danh sách không cho phép chu trình, duyệt phải kết thúc.

Có thể dùng thuật toán Floyd (slow/fast pointers) để phát hiện chu trình trong danh sách đơn với **O(n)** thời gian và **O(1)** bộ nhớ phụ.

### Cây tìm kiếm

Không chỉ so sánh node với hai con trực tiếp. Một node sâu trong cây con trái phải nhỏ hơn mọi khóa ở tổ tiên có ràng buộc phía trên. Bộ kiểm tra nên truyền cận dưới và cận trên xuống đệ quy:

~~~text
validate(node, lower, upper):
    nếu node rỗng:
        trả về hợp lệ

    nếu lower tồn tại và key(node) không lớn hơn lower:
        báo lỗi

    nếu upper tồn tại và key(node) không nhỏ hơn upper:
        báo lỗi

    kiểm tra cây trái với (lower, key(node))
    kiểm tra cây phải với (key(node), upper)
~~~

Đây là mô tả cho cây không cho phép khóa trùng. Nếu cây cho phép trùng, phải điều chỉnh cận và quy tắc đặt khóa trùng theo hợp đồng cụ thể.

### Heap

Min-heap chỉ bảo đảm khóa ở cha không lớn hơn khóa ở các con. Nó không bảo đảm toàn bộ mảng được sắp xếp. Vì vậy, kiểm tra **values[i] ≤ values[i+1]** là sai với heap nói chung. Hãy kiểm tra từng cạnh cha-con theo công thức chỉ số hoặc theo liên kết node.

## 5. Đối chiếu với mô hình tham chiếu

Một cách mạnh để kiểm chứng cấu trúc dữ liệu là so sánh nó với một mô hình đơn giản, dễ tin cậy hơn.

Ví dụ, ta kiểm thử một hash set bằng Python set; kiểm thử một priority queue bằng cách lưu danh sách rồi lấy phần tử nhỏ nhất; kiểm thử một cây có thứ tự bằng một danh sách được sắp xếp lại sau mỗi thao tác.

Mô hình tham chiếu không cần nhanh. Nó cần đơn giản và có ngữ nghĩa rõ ràng để làm chuẩn so sánh.

Ví dụ, kiểm thử một cấu trúc multiset có các thao tác thêm, xóa một lần xuất hiện và đếm:

~~~python
from collections import Counter

reference = Counter()
candidate = CandidateMultiset()

def add(value):
    reference[value] += 1
    candidate.add(value)
    assert candidate.count(value) == reference[value]

def remove_one(value):
    expected = reference[value] > 0
    result = candidate.remove_one(value)

    assert result == expected
    if expected:
        reference[value] -= 1
        if reference[value] == 0:
            del reference[value]

    assert candidate.total_size() == sum(reference.values())
~~~

**CandidateMultiset** là cấu trúc đang được kiểm thử. Sau mỗi thao tác, ta đối chiếu kết quả và kích thước với mô hình tham chiếu. Có thể bổ sung một phương thức xuất toàn bộ phần tử của candidate để so sánh **Counter** sau mỗi bước.

Mô hình tham chiếu đặc biệt hữu ích khi thao tác có tương tác phức tạp. Một lỗi có thể chỉ xuất hiện sau chuỗi chèn, xóa, resize và tìm kiếm; kiểm tra từng lời gọi riêng lẻ có thể bỏ sót trạng thái hỏng tích lũy.

## 6. Kiểm tra tính nhất quán giữa chỉ mục chính và chỉ mục phụ

Một ứng dụng thường lưu dữ liệu gốc theo ID và duy trì nhiều chỉ mục để tra cứu theo SKU, email, danh mục, thời gian hoặc giá. Các chỉ mục là những góc nhìn khác nhau của cùng một tập bản ghi.

Giả sử một catalog có:

- **records**: ID → bản ghi gốc.
- **by_sku**: SKU → ID.
- **by_category**: danh mục → tập ID.
- **by_price**: danh sách cặp (giá, ID) được sắp xếp.

Ta cần giữ các quan hệ:

1. Mỗi bản ghi trong **records** có đúng một SKU duy nhất và **by_sku** ánh xạ SKU về đúng ID.
2. Mỗi ID trong **by_category** phải tồn tại trong **records**, đồng thời bản ghi phải thuộc đúng danh mục đó.
3. Mỗi bản ghi phải xuất hiện đúng một lần trong **by_price** với giá hiện tại.
4. **by_price** phải được sắp xếp theo (giá, ID) để thứ tự giữa các bản ghi cùng giá có quy tắc xác định.

Có thể xây dựng bộ kiểm tra độc lập từ dữ liệu gốc:

~~~python
def validate_catalog(catalog):
    records = catalog.records

    # Dựng lại chỉ mục SKU từ dữ liệu gốc.
    expected_by_sku = {
        record["sku"]: record_id
        for record_id, record in records.items()
    }

    # Hợp đồng giả định SKU là duy nhất.
    assert len(expected_by_sku) == len(records)
    assert catalog.by_sku == expected_by_sku

    # Dựng lại chỉ mục danh mục.
    expected_by_category = {}
    for record_id, record in records.items():
        category = record["category_id"]
        expected_by_category.setdefault(category, set()).add(record_id)

    actual_by_category = {
        category: set(ids)
        for category, ids in catalog.by_category.items()
        if ids
    }
    assert actual_by_category == expected_by_category

    # Dựng lại danh sách giá có thứ tự.
    expected_by_price = sorted(
        (record["price"], record_id)
        for record_id, record in records.items()
    )
    assert catalog.by_price == expected_by_price
~~~

Bộ kiểm tra trên dùng dữ liệu **records** làm nguồn sự thật rồi dựng lại các chỉ mục mong đợi. So sánh toàn bộ cấu trúc giúp phát hiện cả hai chiều sai lệch:

- **Thiếu mục:** bản ghi tồn tại nhưng không xuất hiện trong chỉ mục.
- **Mục mồ côi:** chỉ mục chứa ID không còn trong dữ liệu gốc.
- **Mục sai khóa:** SKU hoặc giá trong chỉ mục không khớp bản ghi.
- **Mục trùng:** cùng bản ghi xuất hiện nhiều lần trong một chỉ mục vốn yêu cầu duy nhất.
- **Sai thứ tự:** các mục có đủ nhưng không được sắp xếp theo quy tắc.

Trong hệ thống có khóa trùng, chỉ mục phải lưu danh sách hoặc tập ID cho mỗi khóa. Khi đó, bộ kiểm tra phải dựng lại đúng kiểu ánh xạ nhiều giá trị; không được dùng dictionary đơn giá trị rồi vô tình làm mất bản ghi trùng.

## 7. Kiểm tra sau chèn, xóa và cập nhật

Chỉ mục thường sai lệch khi một thao tác thay đổi dữ liệu gốc nhưng không cập nhật đầy đủ các góc nhìn phụ.

Giả sử thêm một sản phẩm mới. Thao tác logic cần:

1. Kiểm tra ID và SKU chưa tồn tại nếu chúng được yêu cầu duy nhất.
2. Thêm bản ghi vào **records**.
3. Thêm SKU vào **by_sku**.
4. Thêm ID vào nhóm của **by_category**.
5. Chèn cặp (giá, ID) vào **by_price**.

Xóa bản ghi phải loại bỏ các mục tương ứng khỏi mọi chỉ mục. Cập nhật SKU cần xóa khóa cũ và thêm khóa mới. Cập nhật giá cần loại bỏ cặp giá cũ rồi chèn cặp giá mới vào đúng vị trí.

Một lỗi thường gặp là chỉ kiểm tra chiều từ bản ghi sang chỉ mục: mỗi bản ghi tìm được trong chỉ mục. Điều đó chưa phát hiện mục mồ côi. Hãy kiểm tra cả chiều ngược lại: mỗi ID trong chỉ mục có tồn tại và khớp dữ liệu gốc không.

### Cập nhật nhiều chỉ mục như một giao dịch

Nếu thao tác cập nhật nhiều cấu trúc mà bị lỗi giữa chừng, dữ liệu có thể rơi vào trạng thái nửa cập nhật. Ví dụ, bản ghi đã đổi SKU nhưng **by_sku** vẫn giữ SKU cũ.

Có một số chiến lược:

- **Giao dịch:** cập nhật dữ liệu gốc và mọi chỉ mục trong cùng transaction; chỉ commit khi tất cả thay đổi thành công.
- **Khóa:** bảo vệ toàn bộ vùng cập nhật bằng mutex để luồng khác không quan sát trạng thái trung gian.
- **Rollback:** nếu một bước thất bại, hoàn tác các bước đã thực hiện.
- **Copy-on-write:** tạo trạng thái mới đầy đủ rồi công bố một lần khi đã sẵn sàng.
- **Tái dựng chỉ mục:** trong một số hệ thống, có thể dựng lại chỉ mục từ nguồn dữ liệu gốc sau sự cố.

Chọn cơ chế nào phụ thuộc yêu cầu đồng thời, độ lớn dữ liệu và khả năng phục hồi. Dù dùng cơ chế nào, hợp đồng phải xác định liệu người đọc có thể nhìn thấy trạng thái trung gian hay không.

## 8. Property-based testing và chuỗi thao tác ngẫu nhiên

Kiểm thử ví dụ cố định thường chỉ bao phủ một số trường hợp đã nghĩ đến. **Property-based testing** tạo nhiều đầu vào hoặc chuỗi thao tác để kiểm tra các thuộc tính tổng quát.

Ví dụ, thay vì chỉ kiểm tra một lần sort với năm phần tử, ta tạo nhiều dãy gồm số âm, số dương, phần tử trùng và dãy rỗng. Các thuộc tính có thể gồm:

- Kết quả có cùng đa tập với đầu vào.
- Kết quả được sắp xếp theo comparator.
- Kích thước không đổi.
- Sắp xếp hai lần cho cùng kết quả như một lần.
- Sắp xếp một dãy đã sắp xếp không làm thay đổi nó.

Một bài kiểm thử đơn giản có thể dùng bộ sinh dữ liệu có seed cố định:

~~~python
import random
from collections import Counter

rng = random.Random(2026)

for _ in range(500):
    values = [rng.randint(-20, 20)
              for _ in range(rng.randint(0, 100))]

    result = candidate_sort(values)

    assert Counter(result) == Counter(values)
    assert all(result[i - 1] <= result[i]
               for i in range(1, len(result)))
    assert candidate_sort(result) == result
~~~

Seed cố định giúp tái tạo lỗi. Khi tìm được một chuỗi thao tác làm cấu trúc hỏng, hãy lưu chuỗi đó thành một ca kiểm thử hồi quy.

Với cấu trúc trạng thái như hash table, cây hoặc queue, có thể sinh chuỗi lệnh:

~~~text
insert(A)
insert(B)
remove(A)
insert(C)
find(B)
resize()
remove(B)
find(C)
~~~

Sau mỗi thao tác, thực hiện ba việc:

1. So sánh kết quả trả về với mô hình tham chiếu.
2. Kiểm tra bất biến nội bộ của cấu trúc.
3. Kiểm tra tính nhất quán giữa các chỉ mục liên quan.

Kiểm tra sau mỗi bước giúp xác định chính xác thao tác đầu tiên làm trạng thái sai, thay vì chỉ phát hiện lỗi ở cuối một chuỗi dài.

## 9. Metamorphic testing: kiểm tra quan hệ giữa nhiều lần chạy

Có những bài toán khó biết trước kết quả đúng cho mọi đầu vào. **Metamorphic testing** kiểm tra quan hệ phải đúng giữa kết quả của các đầu vào có liên hệ với nhau.

Một số quan hệ hữu ích:

| Phép biến đổi | Quan hệ cần đúng |
|---|---|
| Sắp xếp hai lần | Kết quả không đổi sau lần đầu |
| Đảo dãy hai lần | Khôi phục dãy ban đầu |
| Chèn rồi xóa cùng phần tử tại vị trí tương ứng | Khôi phục trạng thái ban đầu nếu không có tác động phụ |
| Xây dựng lại chỉ mục từ dữ liệu gốc | Kết quả truy vấn trước và sau tương đương |
| Resize hash table | Tập khóa và giá trị không đổi |
| Duyệt inorder cây tìm kiếm | Cho cùng dãy khóa có thứ tự trước và sau thao tác cân bằng |
| Hợp nhất hai tập rồi đếm | Tổng số lần xuất hiện khớp với quy tắc hợp nhất |

Ví dụ, sau khi resize một hash table, vị trí bucket có thể thay đổi nhưng tập cặp khóa-giá trị phải giữ nguyên. Vì vậy, không nên kiểm tra rằng bucket ở cùng vị trí; hãy kiểm tra rằng mọi khóa vẫn tìm được và ánh xạ đến cùng giá trị.

Metamorphic testing đặc biệt hữu ích khi có thể kiểm tra quan hệ nhưng không dễ viết một kết quả mong đợi độc lập cho mỗi trường hợp.

## 10. Kiểm tra số lượng, ID và dấu vết thao tác

Đếm số phần tử là một kiểm tra cần thiết nhưng không đủ. Hai cấu trúc có thể cùng **size** nhưng chứa các phần tử khác nhau. Nên kết hợp:

- **Kích thước:** số phần tử hiện có bằng số mong đợi.
- **Đa tập ID:** mọi ID xuất hiện đúng số lần theo hợp đồng.
- **Giá trị bản ghi:** các trường của từng ID khớp nguồn dữ liệu.
- **Dấu vết thao tác:** kết quả trả về theo đúng thứ tự lịch sử.

Với queue, ghi lại các phần tử enqueue thành công rồi so sánh chuỗi dequeue. Với stack, so sánh chuỗi pop với thứ tự push đảo ngược. Với cây, so sánh dãy inorder với mô hình tham chiếu đã sắp xếp. Với hash table, so sánh toàn bộ ánh xạ khóa-giá trị sau một chuỗi thao tác.

Nếu ID có thể được tái sử dụng sau khi xóa, cần định nghĩa cách phân biệt một đối tượng cũ và đối tượng mới. Một generation number hoặc ID không tái sử dụng có thể giúp kiểm thử phát hiện tham chiếu cũ.

## 11. Kiểm tra dữ liệu trùng và các trường hợp biên

Nhiều lỗi chỉ xuất hiện ở trường hợp biên:

- Cấu trúc rỗng.
- Chỉ có một phần tử.
- Nhiều phần tử có cùng khóa sắp xếp.
- Chèn khóa nhỏ nhất hoặc lớn nhất.
- Xóa phần tử đầu, cuối hoặc phần tử duy nhất.
- Resize đúng lúc bảng gần đầy.
- Xóa rồi chèn lại cùng khóa.
- Khóa có giá trị rỗng, số 0 hoặc chuỗi Unicode.
- Nhiều bản ghi dùng chung một thuộc tính không duy nhất.
- Chỉ mục chứa nhiều mục cùng trỏ đến một bản ghi theo hợp đồng một-nhiều.

Hãy phân biệt **khóa duy nhất** và **thuộc tính không duy nhất**. Ví dụ, **user_id** có thể duy nhất, nhưng **city** không duy nhất. Chỉ mục **city → user_id** phải hỗ trợ nhiều ID trong cùng thành phố. Nếu dùng một ô đơn giá trị, bản ghi thêm sau có thể ghi đè bản ghi trước.

Khi kiểm tra dữ liệu trùng, cần xác định quy tắc so sánh. Hai chuỗi có thể giống nhau theo cách hiển thị nhưng khác biểu diễn Unicode; hai số thực có thể không bằng nhau chính xác do sai số. Hợp đồng phải quy định chuẩn hóa hoặc comparator trước khi kiểm thử.

## 12. Kiểm chứng tính nhất quán khi có truy cập đồng thời

Nếu cấu trúc được nhiều luồng sử dụng, kiểm tra chỉ mục cần xem xét thời điểm quan sát. Một thao tác cập nhật nhiều chỉ mục có thể tạo trạng thái trung gian; một bộ kiểm tra chạy đồng thời có thể đọc một nửa trạng thái cũ và một nửa trạng thái mới rồi báo lỗi giả, hoặc bỏ sót lỗi thật.

Một số cách tổ chức:

- Chạy bộ kiểm tra dưới cùng mutex bảo vệ cập nhật.
- Tạo snapshot nhất quán rồi kiểm tra snapshot.
- Dùng version counter: đọc phiên bản trước và sau khi quét; nếu phiên bản thay đổi hoặc đang ở trạng thái cập nhật, thử lại.
- Dùng transaction snapshot nếu hệ thống lưu trữ hỗ trợ.
- Tạm dừng writer trong môi trường kiểm thử để có trạng thái ổn định.

Bộ kiểm tra đồng thời cũng cần phân biệt an toàn dữ liệu với tính đúng đắn logic. Không có data race chưa chắc chỉ mục nhất quán; các thao tác atomic riêng lẻ vẫn có thể tạo quan hệ sai giữa nhiều cấu trúc.

## 13. Chi phí và vị trí chạy bộ kiểm tra

Một bộ kiểm tra đầy đủ thường phải duyệt toàn bộ cấu trúc và các chỉ mục, nên có thể tốn **O(n)** thời gian và bộ nhớ phụ. Ví dụ, dựng lại chỉ mục danh mục và so sánh với chỉ mục hiện tại cần xem qua mọi bản ghi.

Vì vậy, cần phân biệt:

- **Kiểm tra đầy đủ:** chạy trong unit test, property test, debug build, migration hoặc sau khi phục hồi dữ liệu.
- **Kiểm tra gia tăng:** chỉ kiểm tra vùng bị tác động bởi thao tác gần nhất.
- **Kiểm tra lấy mẫu:** chọn một phần bản ghi để kiểm tra nhanh khi dữ liệu rất lớn; có thể bỏ sót lỗi ở phần không được lấy mẫu.

Không nên đưa một phép kiểm tra toàn bộ **O(n)** vào mỗi thao tác production có yêu cầu độ trễ thấp, trừ khi đó là chủ đích thiết kế. Có thể giữ assertion rẻ trong đường chạy thường xuyên và chạy validator đầy đủ ở thời điểm kiểm soát.

Bộ kiểm tra cũng nên độc lập với logic cập nhật. Nếu cả thao tác và validator dùng chung một hàm tính chỉ mục bị sai, chúng có thể cùng tạo ra và cùng chấp nhận một lỗi. Dựng lại kết quả từ nguồn dữ liệu gốc bằng một cách đơn giản khác giúp giảm nguy cơ này.

## 14. Quy trình kiểm chứng thực tế

Có thể áp dụng quy trình sau cho một cấu trúc dữ liệu hoặc một nhóm chỉ mục:

1. **Viết hợp đồng.** Xác định thao tác, kết quả, quy tắc khóa trùng, thứ tự và hành vi với dữ liệu không tồn tại.
2. **Liệt kê bất biến.** Ghi rõ điều kiện về size, con trỏ, thứ tự, heap property, quan hệ khóa và chỉ mục.
3. **Tạo mô hình tham chiếu.** Dùng cấu trúc đơn giản, có ngữ nghĩa rõ ràng để mô phỏng các thao tác.
4. **Kiểm tra bảo toàn.** So sánh đa tập hoặc tập ID trước/sau theo đúng hợp đồng của thao tác.
5. **Kiểm tra thứ tự.** Dùng comparator chuẩn, kiểm tra FIFO/LIFO, sorted order và stability nếu được yêu cầu.
6. **Dựng lại chỉ mục.** Tạo các ánh xạ mong đợi từ dữ liệu gốc rồi so sánh hai chiều với từng chỉ mục phụ.
7. **Sinh chuỗi thao tác.** Kết hợp ca cố định, dữ liệu ngẫu nhiên có seed và các phép biến đổi metamorphic.
8. **Kiểm tra trường hợp biên.** Bao gồm dữ liệu rỗng, trùng khóa, resize, xóa phần tử cuối và cập nhật nhiều trường.
9. **Lưu lỗi thành regression test.** Thu nhỏ chuỗi thao tác gây lỗi và giữ nó để ngăn lỗi quay lại.
10. **Đo chi phí validator.** Chọn kiểm tra đầy đủ, gia tăng hoặc lấy mẫu tùy vị trí thực thi.

## 15. Kết luận

Một cấu trúc dữ liệu đáng tin cậy phải giữ đúng những gì hợp đồng yêu cầu sau mọi thao tác: phần tử không bị mất hoặc nhân đôi ngoài ý muốn, thứ tự được duy trì theo quy tắc và mọi chỉ mục đều mô tả cùng một tập dữ liệu gốc.

Hãy kết hợp kiểm tra đa tập, kiểm tra thứ tự, validator bất biến, mô hình tham chiếu và kiểm tra hai chiều giữa chỉ mục chính/phụ. Property-based testing cùng chuỗi thao tác ngẫu nhiên giúp tìm lỗi tích lũy; metamorphic testing kiểm tra các quan hệ giữa nhiều lần chạy. Khi có cập nhật đồng thời, cần snapshot hoặc đồng bộ phù hợp để bộ kiểm tra quan sát một trạng thái nhất quán. Cách kiểm chứng có hệ thống giúp phát hiện sớm lỗi cấu trúc, bảo vệ dữ liệu và làm cho các quyết định lựa chọn cấu trúc dựa trên bằng chứng đáng tin cậy hơn.
