# Ứng dụng top-k, ghép nhiều dãy và lập lịch tác vụ

Heap và **hàng đợi ưu tiên** (*priority queue*) rất hữu ích khi chương trình cần liên tục chọn một phần tử tốt nhất theo một tiêu chí: điểm cao nhất, thời điểm sớm nhất, chi phí thấp nhất hoặc mức khẩn cấp cao nhất. Ba ứng dụng tiêu biểu là **top-k** (giữ k phần tử tốt nhất), **ghép nhiều dãy đã sắp xếp** (luôn lấy phần tử nhỏ nhất kế tiếp) và **lập lịch tác vụ** (chọn công việc tiếp theo từ hàng đợi sẵn sàng).

Bài thuộc chương **Heap và hàng đợi ưu tiên** của module **COMPUTER_SCIENCE_DATA_STRUCTURES**. Ta sẽ xây dựng từng ứng dụng từ bất biến heap, cài đặt bằng Python, phân tích thời gian/bộ nhớ, xử lý phần tử đồng hạng và thay đổi ưu tiên. Điểm chung là heap giữ phần tử ưu tiên nhất ở gốc, nên mỗi lần chọn tốn O(1) để xem và O(log k) hoặc O(log n) để lấy rồi khôi phục heap.

## 1. Vì sao heap phù hợp với các bài toán chọn phần tử tốt nhất?

Một min-heap giữ phần tử nhỏ nhất ở root; một max-heap giữ phần tử lớn nhất ở root. Ta không cần sắp xếp toàn bộ dữ liệu nếu mục tiêu chỉ là lấy một vài phần tử đứng đầu hoặc lặp lại thao tác chọn phần tử tiếp theo.

| Bài toán | Phần tử cần lấy | Heap phù hợp |
| --- | --- | --- |
| Top-k điểm cao nhất | Điểm lớn nhất | Min-heap có tối đa k phần tử |
| Top-k chi phí thấp nhất | Chi phí nhỏ nhất | Max-heap có tối đa k phần tử |
| Ghép k dãy tăng dần | Phần tử nhỏ nhất tiếp theo | Min-heap chứa đầu mỗi dãy |
| Lập lịch theo deadline | Deadline gần nhất | Min-heap theo deadline |
| Lập lịch theo mức ưu tiên | Mức ưu tiên cao nhất | Heap theo khóa ưu tiên |
| Mô phỏng sự kiện | Thời điểm xảy ra sớm nhất | Min-heap theo timestamp |

Các ứng dụng có thể dùng cùng cấu trúc nhưng khác **khóa ưu tiên (priority key)**. Heap chỉ đảm bảo phần tử có khóa ưu tiên tốt nhất ở root; ý nghĩa nghiệp vụ của khóa, cách xử lý đồng hạng và chính sách công bằng do ứng dụng quyết định.

## 2. Top-k là bài toán gì?

Cho n phần tử và một số nguyên k, ta muốn tìm **k phần tử tốt nhất** theo một tiêu chí xếp hạng mà không nhất thiết sắp xếp toàn bộ n phần tử.

Ví dụ:

- 10 sản phẩm có doanh thu cao nhất.
- 5 lỗi xuất hiện nhiều nhất trong log.
- 20 kết quả tìm kiếm có điểm liên quan cao nhất.
- 100 giao dịch có giá trị lớn nhất trong một luồng dữ liệu.

Trước khi chọn thuật toán, cần làm rõ:

1. Muốn lấy **k phần tử lớn nhất** hay nhỏ nhất?
2. Nếu có nhiều phần tử đồng hạng tại vị trí k, có lấy tất cả hay chỉ đúng k phần tử?
3. Có cần kết quả cuối cùng được sắp xếp không?
4. Dữ liệu đã có sẵn hay đến liên tục theo luồng?
5. Có cần giữ bản gốc hoặc chỉ giữ các tham chiếu tới phần tử?

Những câu hỏi này quyết định cấu trúc heap, quy tắc tie-break và lượng bộ nhớ.

## 3. Top-k phần tử lớn nhất bằng min-heap kích thước k

Để giữ k phần tử lớn nhất, ta dùng **min-heap có tối đa k phần tử**. Root là phần tử nhỏ nhất trong nhóm top-k hiện tại, tức ngưỡng yếu nhất đang được giữ.

Quy trình:

1. Đọc từng giá trị x.
2. Nếu heap có ít hơn k phần tử, đưa x vào.
3. Nếu heap đã đủ k phần tử và x không lớn hơn root, bỏ qua x.
4. Nếu x lớn hơn root, thay root bằng x rồi sift-down.

~~~text
Tìm top-3 lớn nhất từ:
[8, 2, 10, 4, 12, 7]

Đọc 8, 2, 10:
min-heap giữ [2, 8, 10]
root = 2 (ngưỡng nhỏ nhất trong top-3)

Đọc 4:
4 > 2 -> thay root
heap giữ [4, 8, 10]

Đọc 12:
12 > 4 -> thay root
heap giữ [8, 12, 10]

Đọc 7:
7 không > 8 -> bỏ qua

Top-3: 8, 10, 12
~~~

Heap có tối đa k phần tử nên bộ nhớ phụ là O(k), kể cả khi n rất lớn.

## 4. Cài đặt top-k lớn nhất bằng Python

Python có module `heapq` cung cấp min-heap. Ta dùng `heappush` để thêm và `heapreplace` để thay root:

~~~python
import heapq


def top_k_largest(values, k):
    if k <= 0:
        return []

    heap = []
    for value in values:
        if len(heap) < k:
            heapq.heappush(heap, value)
        elif value > heap[0]:
            heapq.heapreplace(heap, value)

    return sorted(heap, reverse=True)


assert top_k_largest([8, 2, 10, 4, 12, 7], 3) == [12, 10, 8]
assert top_k_largest([5, 1, 9], 5) == [9, 5, 1]
assert top_k_largest([5, 1, 9], 0) == []
~~~

**Vì sao so sánh với `heap[0]`?** Root là phần tử nhỏ nhất trong k ứng viên đang giữ. Nếu x không lớn hơn root thì có k phần tử hiện tại lớn hơn hoặc bằng x; x không thể lọt vào top-k. Nếu x lớn hơn root, x phải thay phần tử yếu nhất đang giữ.

`heapreplace` luôn thay root rồi khôi phục heap. Ta chỉ gọi khi đã chứng minh phần tử mới tốt hơn root. Nếu gọi vô điều kiện, một phần tử kém hơn có thể đẩy mất ứng viên tốt.

Hàm trả kết quả đã sắp xếp giảm dần, vì vậy có thêm O(k log k) thời gian ở bước cuối. Nếu chỉ cần một tập k ứng viên không cần thứ tự, có thể trả heap trực tiếp; lưu ý mảng heap không phải một dãy đã sắp xếp.

## 5. Top-k nhỏ nhất bằng max-heap kích thước k

Muốn giữ k phần tử nhỏ nhất, ta cần biết phần tử **lớn nhất trong nhóm đang giữ** để quyết định có thay nó hay không. Do đó dùng max-heap kích thước k.

Python `heapq` là min-heap; với số nguyên hoặc số thực có thể đảo dấu:

~~~python
import heapq


def top_k_smallest(values, k):
    if k <= 0:
        return []

    heap = []
    for value in values:
        item = -value
        if len(heap) < k:
            heapq.heappush(heap, item)
        elif item > heap[0]:
            # -value lớn hơn root nghĩa là value nhỏ hơn
            # phần tử lớn nhất đang được giữ.
            heapq.heapreplace(heap, item)

    return sorted((-item for item in heap))


assert top_k_smallest([8, 2, 10, 4, 12, 7], 3) == [2, 4, 7]
~~~

Ở đây root của heap các số âm tương ứng với giá trị gốc lớn nhất. Nếu phần tử mới nhỏ hơn ngưỡng đó, số âm của nó lớn hơn root và có thể thay thế root.

Với đối tượng tùy ý, không nên mặc định có thể dùng phép đổi dấu. Hãy dùng một lớp đảo thứ tự, một comparator phù hợp hoặc thư viện có hỗ trợ `key` như `heapq.nsmallest`.

## 6. Top-k theo điểm xếp hạng và xử lý đồng hạng

Trong ứng dụng thực tế, phần tử có thể là một đối tượng, còn tiêu chí xếp hạng là một trường như score, revenue hoặc frequency. Ta có thể giữ cặp **(score, sequence, item)**:

- `score` là điểm xếp hạng; điểm cao hơn tốt hơn.
- `sequence` ghi thứ tự xuất hiện; phần tử đến trước được ưu tiên khi score bằng nhau.
- `item` là dữ liệu gốc.

Với min-heap, phần tử ở root là ứng viên yếu nhất: score thấp nhất; nếu bằng điểm, phần tử đến sau có sequence lớn hơn sẽ được coi là yếu hơn nếu dùng `-sequence` trong khóa.

~~~python
import heapq


def top_k_by_score(items, k, score_of):
    if k <= 0:
        return []

    heap = []
    for sequence, item in enumerate(items):
        score = score_of(item)
        entry = (score, -sequence, item)

        if len(heap) < k:
            heapq.heappush(heap, entry)
        elif entry[:2] > heap[0][:2]:
            heapq.heapreplace(heap, entry)

    # Điểm giảm dần; nếu bằng điểm, sequence đến trước đứng trước.
    best_first = sorted(heap, key=lambda e: (e[0], e[1]), reverse=True)
    return [item for _, _, item in best_first]


products = [
    {"name": "A", "score": 90},
    {"name": "B", "score": 95},
    {"name": "C", "score": 95},
    {"name": "D", "score": 80},
]

result = top_k_by_score(products, 2, lambda item: item["score"])
assert [item["name"] for item in result] == ["B", "C"]
~~~

Trong ví dụ, sequence duy nhất giúp Python không phải so sánh hai dictionary khi score trùng. `-sequence` khiến phần tử đến sau có khóa phụ nhỏ hơn, do đó nằm gần root hơn và bị thay trước khi một phần tử đồng điểm đến sớm.

Nếu yêu cầu lấy **mọi phần tử đồng hạng với vị trí k**, số kết quả có thể lớn hơn k. Khi đó cần xác định ngưỡng score thứ k rồi quét/đọc lại dữ liệu để lấy toàn bộ phần tử đạt ngưỡng; một heap giới hạn k phần tử không thể tự giữ tất cả phần tử đồng hạng đã bị loại.

## 7. Top-k trên dữ liệu đến liên tục

Giả sử dữ liệu được đọc từ file lớn, log hoặc stream mà ta không muốn giữ toàn bộ trong RAM. Bounded heap chỉ cần O(k) bộ nhớ:

~~~text
Stream:
x1 -> x2 -> x3 -> ... -> xn
       |
       v
  min-heap có tối đa k phần tử
       |
       v
  top-k hiện tại
~~~

Sau mỗi phần tử:

- Nếu heap chưa đủ k, thêm phần tử.
- Nếu heap đầy, so sánh với root.
- Thay root khi phần tử mới tốt hơn.

Tại mọi thời điểm, heap giữ k phần tử lớn nhất đã gặp (hoặc tất cả nếu đã gặp ít hơn k phần tử). Đây là một bất biến mạnh: sau khi đọc i phần tử, heap chứa top `min(i,k)` phần tử trong prefix đã đọc.

### Chứng minh bất biến

**Cơ sở:** trước khi đọc phần tử nào, heap rỗng; đó là top-0 của prefix rỗng.

**Bước quy nạp:** giả sử heap giữ đúng top-k của i phần tử đầu. Khi đọc x:

- Nếu heap chưa đủ k, mọi phần tử đã đọc đều được giữ.
- Nếu heap đã đủ k và x không lớn hơn root, có k phần tử đang giữ lớn hơn hoặc bằng x; bỏ x không làm thay đổi top-k.
- Nếu x lớn hơn root, root là phần tử yếu nhất trong top-k cũ. Thay root bằng x tạo đúng top-k mới.

Vì vậy bất biến được duy trì sau mỗi phần tử.

## 8. Độ phức tạp của top-k

Với n phần tử và k > 0:

| Cách làm | Thời gian | Bộ nhớ phụ | Khi phù hợp |
| --- | --- | --- | --- |
| Sắp xếp toàn bộ | O(n log n) | O(n) nếu tạo bản sao | Cần toàn bộ dãy đã sắp xếp |
| Bounded heap | O(n log k + k log k) nếu xuất có thứ tự | O(k) | k nhỏ so với n, dữ liệu dạng stream |
| Bounded heap, không sắp kết quả | O(n log k) | O(k) | Chỉ cần tập top-k |
| Quickselect rồi sắp k phần tử | Kỳ vọng O(n + k log k), worst-case tùy triển khai | Có thể O(1) phụ nếu làm tại chỗ | Dữ liệu nằm sẵn trong RAM, cần hiệu năng trung bình tốt |

Nếu k gần n, lợi thế của heap giảm; sắp xếp toàn bộ có thể đơn giản hơn. Nếu k rất nhỏ và n rất lớn, heap thường tiết kiệm bộ nhớ và tránh sắp xếp những phần tử chắc chắn bị loại.

Với k = 1, top-k chỉ cần theo dõi một giá trị tốt nhất, có thể làm trong O(n) thời gian và O(1) bộ nhớ. Với k = 0 hoặc k âm, API ở ví dụ trả list rỗng.

## 9. Ghép nhiều dãy đã sắp xếp là gì?

Cho k dãy tăng dần:

~~~text
A = [1, 4, 9]
B = [2, 3, 10]
C = [0, 5, 8, 11]
~~~

Ta muốn tạo một dãy tăng dần chứa mọi phần tử:

~~~text
[0, 1, 2, 3, 4, 5, 8, 9, 10, 11]
~~~

Gọi thao tác này là **k-way merge**. Cách ngây thơ là nối tất cả dãy rồi sort, tốn O(N log N) với N là tổng số phần tử. Nhưng từng dãy đã có thứ tự; ta chỉ cần biết **phần tử kế tiếp nhỏ nhất trong k đầu dãy**.

Min-heap giải quyết đúng câu hỏi này: mỗi dãy đóng góp tối đa một phần tử đang chờ. Root heap là phần tử nhỏ nhất trong các đầu dãy.

## 10. Thuật toán k-way merge bằng min-heap

Quy trình:

1. Đưa phần tử đầu tiên của mỗi dãy không rỗng vào min-heap.
2. Lấy root nhỏ nhất và đưa vào kết quả.
3. Lấy phần tử kế tiếp từ chính dãy vừa cung cấp root.
4. Nếu dãy đó còn phần tử, đưa phần tử mới vào heap.
5. Lặp lại đến khi heap rỗng.

~~~text
A = [1, 4, 9]
B = [2, 3, 10]
C = [0, 5, 8, 11]

Heap khởi đầu: [0(C), 1(A), 2(B)]

Pop 0(C), push 5(C)
Pop 1(A), push 4(A)
Pop 2(B), push 3(B)
Pop 3(B), push 10(B)
Pop 4(A), push 9(A)
...
~~~

Heap không chứa mọi phần tử, chỉ chứa **đầu hiện tại của từng dãy còn dữ liệu**. Sau mỗi lần pop, ta chỉ bổ sung tối đa một phần tử từ nguồn vừa được chọn.

## 11. Cài đặt k-way merge cho các mảng tăng dần

Mỗi entry heap gồm:

- Giá trị phần tử.
- Chỉ số nguồn (dãy).
- Chỉ số vị trí trong dãy.

Chỉ số nguồn là tie-break ổn định khi các giá trị bằng nhau; chỉ số vị trí cho biết phần tử tiếp theo cần lấy.

~~~python
import heapq


def merge_sorted_arrays(arrays):
    heap = []

    # Đưa đầu mỗi dãy không rỗng vào heap.
    for source, values in enumerate(arrays):
        if values:
            heap.append((values[0], source, 0))

    heapq.heapify(heap)

    merged = []
    while heap:
        value, source, index = heapq.heappop(heap)
        merged.append(value)

        next_index = index + 1
        if next_index < len(arrays[source]):
            next_value = arrays[source][next_index]
            heapq.heappush(
                heap, (next_value, source, next_index)
            )

    return merged


arrays = [
    [1, 4, 9],
    [2, 3, 10],
    [0, 5, 8, 11],
    [],
]

assert merge_sorted_arrays(arrays) == [
    0, 1, 2, 3, 4, 5, 8, 9, 10, 11
]
~~~

Với mỗi nguồn chỉ có một entry trong heap tại một thời điểm, tuple (value, source, index) có thứ tự so sánh xác định ngay cả khi giá trị bằng nhau. Dãy rỗng được bỏ qua. Nếu các phần tử không tự so sánh được, cần đưa một khóa thứ tự có thể so sánh vào tuple thay vì dùng trực tiếp object.

## 12. Ghép nhiều iterator hoặc luồng dữ liệu

Không nhất thiết các dãy phải nằm trong list. Có thể ghép các iterator, file hoặc nguồn dữ liệu chỉ đọc tuần tự:

~~~python
import heapq


def merge_sorted_iterables(iterables):
    iterators = [iter(source) for source in iterables]
    heap = []

    for source_id, iterator in enumerate(iterators):
        try:
            first = next(iterator)
        except StopIteration:
            continue
        heap.append((first, source_id, iterator))

    heapq.heapify(heap)

    while heap:
        value, source_id, iterator = heapq.heappop(heap)
        yield value

        try:
            following = next(iterator)
        except StopIteration:
            continue

        heapq.heappush(heap, (following, source_id, iterator))


sources = [
    iter([1, 4, 9]),
    iter([2, 3, 10]),
    iter([0, 5, 8, 11]),
]

assert list(merge_sorted_iterables(sources)) == [
    0, 1, 2, 3, 4, 5, 8, 9, 10, 11
]
~~~

Mỗi iterator chỉ có tối đa một phần tử đang nằm trong heap. Vì source_id khác nhau giữa các nguồn, tuple không cần so sánh iterator khi các giá trị bằng nhau. Generator phát kết quả từng phần tử, không phải giữ toàn bộ N kết quả trong bộ nhớ.

**Điều kiện đầu vào:** mỗi nguồn phải được sắp xếp tăng dần theo cùng một quy tắc so sánh. Nếu một nguồn trả về phần tử giảm, kết quả ghép không còn bảo đảm có thứ tự.

## 13. Chứng minh k-way merge trả kết quả đúng

Trước mỗi lần pop:

1. Heap chứa phần tử nhỏ nhất **chưa được xuất** của mỗi nguồn còn phần tử.
2. Mọi phần tử chưa xuất của một nguồn đều lớn hơn hoặc bằng đầu hiện tại của nguồn đó vì nguồn đã tăng dần.
3. Root heap là nhỏ nhất trong tất cả các đầu nguồn.

Do đó root không lớn hơn bất kỳ phần tử chưa xuất nào ở bất kỳ nguồn nào. Nó chính là phần tử nhỏ nhất tiếp theo của hợp các dãy.

Sau khi xuất root, ta lấy phần tử tiếp theo từ đúng nguồn đó. Các đầu nguồn còn lại không đổi; bất biến heap được khôi phục bằng push. Vì vậy điều kiện đúng lại được giữ cho vòng tiếp theo.

Lặp đến khi không còn nguồn nào có phần tử, mọi phần tử đã được xuất đúng một lần và theo thứ tự không giảm.

## 14. Độ phức tạp của k-way merge

Đặt:

- k là số nguồn (số dãy).
- N là tổng số phần tử của tất cả nguồn.

| Công việc | Chi phí |
| --- | --- |
| Đọc đầu các nguồn và tạo heap ban đầu | O(k) đọc đầu + O(k) heapify |
| Một lần lấy phần tử nhỏ nhất | O(log k) |
| Đưa phần tử tiếp theo của nguồn vừa lấy vào | O(log k) |
| Ghép N phần tử | O(N log k) |
| Bộ nhớ heap | O(k) |
| Bộ nhớ kết quả dạng list | Thêm O(N) |

Nếu dùng generator, bộ nhớ phụ của thuật toán là O(k), chưa tính buffer bên trong mỗi nguồn. Nếu tạo list kết quả, tổng bộ nhớ là O(N + k).

Khi k = 1, không cần heap: có thể phát trực tiếp nguồn duy nhất trong O(N). Công thức O(N log k) thường được dùng cho k ≥ 2; cách viết tổng quát an toàn là O(N log(k + 1)).

**So sánh với nối rồi sort:** nối tất cả phần tử và sort tốn O(N log N), trong khi k-way merge tận dụng thứ tự sẵn có và tốn O(N log k). Khi k nhỏ hơn nhiều so với N, mức tiết kiệm đáng kể.

## 15. Lập lịch tác vụ bằng hàng đợi ưu tiên

Một **scheduler** phải chọn tác vụ tiếp theo trong số những tác vụ đã sẵn sàng. Mỗi tác vụ có thể mang:

- Thời điểm đến (arrival time).
- Mức ưu tiên (priority).
- Thời lượng chạy (duration).
- Hạn hoàn thành (deadline).
- ID hoặc dữ liệu cần xử lý.

Heap không tự quyết định chính sách lập lịch. Nó chỉ giúp lấy nhanh tác vụ có **khóa ưu tiên nhỏ nhất/lớn nhất**. Ứng dụng phải định nghĩa rõ:

- Số nhỏ hơn hay số lớn hơn có ưu tiên cao?
- Khi hai tác vụ cùng ưu tiên, ai được chạy trước?
- Tác vụ đang chạy có bị ngắt khi tác vụ mới ưu tiên cao hơn đến không?
- Tác vụ bị hủy hoặc đổi ưu tiên được xử lý ra sao?

Ví dụ sau dùng quy ước **priority nhỏ hơn được chọn trước**, rồi đến tác vụ đến trước nếu priority bằng nhau.

## 16. Lập lịch không ngắt (non-preemptive)

Trong chính sách **không ngắt**, một khi tác vụ bắt đầu chạy, nó chạy đến hết thời lượng. Tác vụ mới đến trong lúc CPU bận phải chờ lần chọn kế tiếp.

~~~python
import heapq


def schedule_non_preemptive(tasks):
    """
    tasks: iterable các tuple (arrival, priority, duration, task_id)
    priority nhỏ hơn được chọn trước.
    Khi bằng priority, tác vụ đến trước được chọn trước.
    """
    arrivals = sorted(tasks, key=lambda task: task[0])
    ready = []
    schedule = []

    i = 0
    now = 0
    sequence = 0

    while i < len(arrivals) or ready:
        if not ready and i < len(arrivals) and now < arrivals[i][0]:
            now = arrivals[i][0]

        # Đưa mọi tác vụ đã đến vào hàng đợi sẵn sàng.
        while i < len(arrivals) and arrivals[i][0] <= now:
            arrival, priority, duration, task_id = arrivals[i]
            heapq.heappush(
                ready, (priority, sequence, duration, task_id)
            )
            sequence += 1
            i += 1

        priority, order, duration, task_id = heapq.heappop(ready)
        start = now
        finish = start + duration
        schedule.append({
            "task_id": task_id,
            "priority": priority,
            "start": start,
            "finish": finish,
        })
        now = finish

    return schedule


tasks = [
    (0, 2, 4, "A"),
    (1, 1, 2, "B"),
    (2, 1, 1, "C"),
]

result = schedule_non_preemptive(tasks)
assert [item["task_id"] for item in result] == ["A", "B", "C"]
~~~

Giải thích kết quả:

- Tại thời điểm 0, chỉ A đã đến nên A bắt đầu chạy từ 0 đến 4.
- B và C đến trong lúc A chạy; khi A hoàn thành, cả hai đã nằm trong ready queue.
- B và C cùng priority 1; B đến trước nên sequence của B nhỏ hơn, được chọn trước.

Đây là mô phỏng một CPU và tác vụ có duration dương. Scheduler thực tế còn cần xử lý CPU đa lõi, I/O wait, ngắt, deadline miss, tác vụ lỗi và các trạng thái khác.

## 17. Hai hàng đợi: sự kiện tương lai và tác vụ sẵn sàng

Nếu tác vụ đến trong tương lai, không nên đưa tất cả vào ready queue ngay từ đầu. Có thể dùng hai cấu trúc:

- **Future events:** min-heap theo arrival time, để biết sự kiện nào đến tiếp theo.
- **Ready queue:** heap theo priority, để chọn tác vụ sẵn sàng tốt nhất.

~~~text
Future events (min-heap theo thời điểm)
             |
       arrival <= now
             v
Ready queue (heap theo priority)
             |
       pop tác vụ ưu tiên nhất
             v
          CPU / worker
             |
          hoàn tất
~~~

Khi ready queue rỗng, scheduler tiến đồng hồ tới arrival time tiếp theo rồi chuyển các tác vụ đã đến sang ready queue. Khi CPU hoàn tất tác vụ, scheduler chọn tác vụ tốt nhất đang sẵn sàng.

Hai heap có khóa ưu tiên khác nhau vì chúng giải quyết hai câu hỏi khác nhau: **khi nào tác vụ đến** và **tác vụ nào được chạy trước**.

## 18. Thay đổi ưu tiên, hủy tác vụ và tránh starvation

### Ưu tiên thay đổi theo thời gian

Một tác vụ có thể được tăng ưu tiên khi chờ lâu. Chính sách này gọi là **aging** và giúp giảm nguy cơ tác vụ ưu tiên thấp bị bỏ đói (*starvation*).

Không nên chỉ thay đổi trường priority bên trong một entry đang nằm trong heap. Heap không tự biết khóa đã đổi, nên bất biến có thể bị phá. Cần:

- Xóa entry cũ bằng một cấu trúc hỗ trợ cập nhật vị trí, rồi chèn lại; hoặc
- Dùng **lazy invalidation**: tăng version của tác vụ và thêm entry mới; khi pop, bỏ qua entry có version cũ.

Ví dụ lazy invalidation:

~~~python
import heapq


class MutablePriorityQueue:
    def __init__(self):
        self.heap = []
        self.version = {}
        self.sequence = 0

    def put(self, task_id, priority):
        version = self.version.get(task_id, 0) + 1
        self.version[task_id] = version
        heapq.heappush(
            self.heap,
            (priority, self.sequence, task_id, version),
        )
        self.sequence += 1

    def cancel(self, task_id):
        # Làm mọi entry đang chờ của task_id trở thành cũ.
        self.version[task_id] = self.version.get(task_id, 0) + 1

    def pop(self):
        while self.heap:
            priority, order, task_id, version = heapq.heappop(self.heap)
            if self.version.get(task_id) == version:
                return task_id, priority
        raise IndexError("priority queue rỗng")


queue = MutablePriorityQueue()
queue.put("job-A", 5)
queue.put("job-B", 3)
queue.put("job-A", 1)  # Cập nhật A; entry priority 5 đã cũ.
assert queue.pop() == ("job-A", 1)
assert queue.pop() == ("job-B", 3)
~~~

`put` vừa thêm mới vừa cập nhật ưu tiên. `cancel` vô hiệu hóa các entry đang tồn tại; nếu task được thêm lại, `put` cấp version mới. Cách này đơn giản nhưng heap có thể chứa entry cũ cho tới khi chúng được pop; hệ thống chạy lâu cần **compaction/rebuild** định kỳ nếu số entry cũ tăng nhiều.

### Aging không tự xảy ra chỉ vì dùng heap

Nếu priority được tính từ thời gian chờ, chẳng hạn `effective_priority = base_priority - aging_rate * waiting_time`, thứ tự của hai tác vụ có thể đổi dù không có thao tác chèn mới. Heap không tự cập nhật vị trí khi thời gian trôi qua.

Một scheduler có aging cần một chính sách cập nhật rõ ràng, ví dụ:

- Tính lại priority theo từng chu kỳ và xây dựng lại heap.
- Cập nhật entry theo mốc thời gian định trước.
- Dùng các hàng đợi theo mức ưu tiên và chuyển tác vụ giữa hàng đợi theo quantum.

**Không sửa trực tiếp khóa so sánh của entry đang nằm trong heap.**

## 19. So sánh ba ứng dụng và các lỗi thường gặp

| Ứng dụng | Heap giữ gì? | Mỗi lần pop có ý nghĩa gì? | Độ phức tạp chính |
| --- | --- | --- | --- |
| Top-k | Tối đa k ứng viên tốt nhất | Lấy/thay ứng viên yếu nhất để xét phần tử mới | O(n log k), O(k) bộ nhớ |
| K-way merge | Một đầu hiện tại từ mỗi nguồn | Xuất phần tử nhỏ nhất kế tiếp | O(N log k), O(k) bộ nhớ |
| Scheduler | Các tác vụ đang sẵn sàng | Chọn tác vụ có priority tốt nhất | O(log r) mỗi enqueue/dequeue với r tác vụ ready |

### Các lỗi thường gặp

| Lỗi | Hậu quả | Cách tránh |
| --- | --- | --- |
| Dùng max-heap để giữ top-k lớn nhất mà không xét root | Có thể loại nhầm ứng viên tốt | Giữ min-heap để root là ứng viên yếu nhất trong top-k |
| Thay root top-k vô điều kiện | Phần tử kém có thể đẩy mất phần tử tốt | Chỉ thay khi candidate tốt hơn root |
| Nghĩ mảng heap đã có thứ tự | Trả top-k sai thứ tự | Sort riêng k kết quả nếu cần |
| Không định nghĩa tie-break | Kết quả đồng hạng không ổn định | Thêm sequence hoặc khóa phụ |
| Ghép k dãy bằng cách sort lại tất cả | Bỏ phí thứ tự đã có | Dùng heap chứa một đầu mỗi nguồn |
| Đưa mọi phần tử của mọi dãy vào heap | Tốn O(N) bộ nhớ | Chỉ giữ tối đa một đầu mỗi nguồn |
| Quên đưa phần tử kế tiếp từ nguồn vừa pop | Bỏ sót phần tử | Pop một đầu thì push đầu tiếp theo cùng nguồn |
| Nguồn đầu vào không tăng dần | K-way merge có thể phát sai thứ tự | Kiểm tra hợp đồng mỗi nguồn đã sắp xếp |
| Tuple heap có thể so sánh payload | TypeError khi khóa phụ trùng | Thêm source_id/sequence duy nhất trước payload |
| Đưa tác vụ chưa đến vào ready queue | Scheduler có thể chạy quá sớm | Tách future events khỏi ready queue |
| Đổi priority tại chỗ trong heap | Heap mất bất biến | Xóa/chèn lại hoặc lazy invalidation |
| Không có chính sách aging/fairness | Tác vụ ưu tiên thấp có thể starvation | Chọn chính sách công bằng và cập nhật priority có kiểm soát |
| Nhầm priority scheduling với deadline scheduling | Chọn sai tác vụ theo yêu cầu nghiệp vụ | Định nghĩa khóa ưu tiên rõ ràng |
| Dùng heap để tự xử lý phụ thuộc tác vụ | Chạy tác vụ trước khi prerequisite hoàn tất | Chỉ đưa task vào ready queue khi dependency đã thỏa |

**Phụ thuộc giữa tác vụ:** nếu B chỉ được chạy sau A, heap không tự bảo đảm thứ tự đó. Hệ thống cần đồ thị phụ thuộc, đếm số prerequisite chưa hoàn thành (indegree) và chỉ đưa tác vụ vào ready queue khi bộ đếm về 0. Heap chỉ chọn trong tập tác vụ đã đủ điều kiện.

## 20. Quy trình chọn heap và câu hỏi tự kiểm tra

Khi áp dụng heap cho một bài toán:

1. **Xác định câu hỏi cần trả lời:** phần tử lớn nhất/nhỏ nhất, đầu dãy kế tiếp hay tác vụ sẵn sàng tốt nhất?
2. **Chọn chiều heap:** min-heap nếu phần tử nhỏ nhất cần đứng đầu; max-heap nếu phần tử lớn nhất cần đứng đầu.
3. **Định nghĩa khóa ưu tiên:** score, value, timestamp, deadline hay priority.
4. **Định nghĩa tie-break:** FIFO, source order, ID hoặc một quy tắc ổn định khác.
5. **Giới hạn kích thước nếu có thể:** top-k chỉ giữ k ứng viên; merge k dãy chỉ giữ tối đa k đầu nguồn.
6. **Xử lý cập nhật/hủy:** không sửa khóa so sánh trực tiếp khi phần tử đang nằm trong heap.
7. **Xác định điều kiện sẵn sàng:** scheduler chỉ đưa tác vụ đã đến và đã thỏa phụ thuộc vào ready queue.
8. **Đo đúng chi phí:** n tổng phần tử, k số ứng viên/nguồn, r số tác vụ sẵn sàng và lượng dữ liệu đầu ra.

### Câu hỏi tự kiểm tra

1. Vì sao top-k lớn nhất dùng min-heap kích thước k?
2. Root của heap top-k biểu diễn ngưỡng nào?
3. Khi nào một phần tử mới được phép thay root?
4. Vì sao bounded heap chỉ cần O(k) bộ nhớ khi đọc stream n phần tử?
5. Nếu cần tất cả phần tử đồng hạng với vị trí k, tại sao heap kích thước k có thể chưa đủ?
6. K-way merge giữ bao nhiêu phần tử trong heap từ mỗi nguồn?
7. Vì sao root của heap trong k-way merge luôn là phần tử tiếp theo nhỏ nhất toàn cục?
8. K-way merge có thời gian O(N log k) và bộ nhớ O(k) trong điều kiện nào?
9. Vì sao cần source_id trong tuple heap khi giá trị có thể trùng?
10. Phân biệt future events queue và ready queue trong scheduler.
11. Non-preemptive khác preemptive ở điều gì?
12. Vì sao thay đổi priority tại chỗ có thể phá bất biến heap?
13. Lazy invalidation dùng version để bỏ entry cũ như thế nào?
14. Aging giúp giảm starvation ra sao, và tại sao phải cập nhật heap khi priority thay đổi?
15. Vì sao heap không thể tự bảo đảm prerequisite giữa các tác vụ?

**Ghi nhớ:** top-k lớn nhất dùng **min-heap tối đa k phần tử**, để root là ứng viên yếu nhất và chỉ thay root khi gặp phần tử tốt hơn; k-way merge dùng **min-heap tối đa một đầu mỗi nguồn**, pop phần tử nhỏ nhất rồi nạp phần tử tiếp theo từ cùng nguồn; scheduler dùng **ready queue theo priority**, chỉ chứa tác vụ đã sẵn sàng. Ba ứng dụng đều khai thác thao tác peek O(1), push/pop O(log kích thước heap), nhưng cần quy định tie-break, cập nhật/hủy và công bằng riêng. Heap chọn phần tử tốt nhất trong tập hợp hiện tại; chính sách ứng dụng quyết định tập nào được phép tham gia và thế nào là “tốt nhất”.
