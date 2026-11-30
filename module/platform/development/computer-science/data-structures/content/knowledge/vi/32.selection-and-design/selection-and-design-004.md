# Dữ liệu tĩnh hay động, dày hay thưa, có thứ tự hay ngẫu nhiên

Không có một cấu trúc dữ liệu tốt nhất cho mọi bài toán. Lựa chọn đúng phụ thuộc vào **cách dữ liệu thay đổi**, **mật độ phần tử đang tồn tại**, **các thao tác cần thực hiện** và **việc có cần duy trì thứ tự hay không**. Dữ liệu tĩnh có thể được tối ưu để đọc và truy vấn; dữ liệu động cần hỗ trợ cập nhật thường xuyên. Dữ liệu dày thường phù hợp với mảng liên tục; dữ liệu thưa cần tránh cấp phát cho những vị trí không có phần tử. Dữ liệu có thứ tự hỗ trợ tìm min/max, predecessor và range query; dữ liệu không duy trì thứ tự có thể tối ưu cho membership hoặc truy cập theo khóa.

Bài thuộc chương **Lựa chọn và thiết kế** của module **COMPUTER_SCIENCE_DATA_STRUCTURES**. Module xây nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; đồng thời học bất biến, thao tác và độ phức tạp thời gian/bộ nhớ để chọn cấu trúc phù hợp. Bài này cung cấp một khung quyết định theo ba trục: tĩnh/động, dày/thưa và có thứ tự/không duy trì thứ tự. Ta sẽ phân biệt các trục này với random access và dữ liệu ngẫu nhiên theo xác suất, so sánh những cấu trúc thường gặp, rồi áp dụng vào các tình huống thực tế.

## 1. Bắt đầu từ workload, không bắt đầu từ tên cấu trúc

Trước khi chọn mảng, linked list, hash table hay cây, hãy mô tả workload: chương trình đọc, tìm, thêm, xóa, cập nhật và duyệt dữ liệu với tần suất nào.

Một cấu trúc cần được đánh giá trên ít nhất năm câu hỏi:

1. Dữ liệu có thay đổi sau khi khởi tạo không?
2. Có bao nhiêu vị trí có phần tử so với toàn bộ miền có thể có?
3. Có cần duy trì thứ tự theo khóa không?
4. Thao tác nào là thường xuyên và thao tác nào chỉ hiếm khi xảy ra?
5. Giới hạn RAM, latency, throughput và tính nhất quán là gì?

Ví dụ, danh sách sản phẩm có thể được nạp một lần rồi truy vấn hàng nghìn lần. Một hàng đợi công việc lại liên tục nhận và lấy phần tử. Cùng chứa các bản ghi, nhưng hai workload cần cấu trúc khác nhau.

## 2. Dữ liệu tĩnh và dữ liệu động

**Dữ liệu tĩnh** là dữ liệu mà tập phần tử hoặc nội dung ít thay đổi trong giai đoạn phục vụ truy vấn. Ta có thể xây dựng chỉ mục hoặc sắp xếp trước để tối ưu đọc.

**Dữ liệu động** là dữ liệu thường xuyên thêm, xóa hoặc cập nhật. Cấu trúc cần duy trì tính đúng đắn sau mỗi lần thay đổi và giữ chi phí cập nhật trong giới hạn chấp nhận được.

| Đặc điểm | Tĩnh | Động |
| --- | --- | --- |
| Thay đổi dữ liệu | Hiếm hoặc theo đợt | Thường xuyên |
| Xây dựng ban đầu | Có thể tốn công để tối ưu truy vấn | Cần hỗ trợ cập nhật liên tục |
| Truy vấn | Thường chiếm phần lớn workload | Xen kẽ với cập nhật |
| Ví dụ | Bảng tra cứu cấu hình, catalog theo ngày | Giỏ hàng, session, hàng đợi tác vụ |
| Cấu trúc thường cân nhắc | Mảng đã sắp xếp, index tĩnh, CSR/CSC | Dynamic array, hash map, balanced tree, linked structure |

“Tĩnh” không nhất thiết có nghĩa dữ liệu không bao giờ thay đổi. Nó có thể có nghĩa dữ liệu được xây dựng theo batch rồi chỉ đọc trong một khoảng thời gian. Một hệ thống có thể định kỳ tạo snapshot tĩnh mới từ nguồn dữ liệu động.

## 3. Cấu trúc tĩnh: tối ưu cho đọc và truy vấn

Khi dữ liệu không đổi, ta có thể trả chi phí ở giai đoạn xây dựng để giảm chi phí truy vấn:

- Sắp xếp khóa một lần rồi dùng binary search.
- Tạo index hoặc bảng tra cứu phụ.
- Nén dữ liệu theo thứ tự để tiết kiệm bộ nhớ.
- Tiền tính kết quả hoặc prefix aggregate nếu workload cần.
- Dùng mảng liên tục để tận dụng cache locality.

Ví dụ, một tập mã quốc gia được nạp lúc khởi động và không đổi trong ngày có thể lưu thành mảng đã sắp xếp. Tìm kiếm O(log n) và duyệt theo thứ tự đơn giản.

Đổi lại, nếu phải chèn một phần tử vào giữa mảng, các phần tử phía sau có thể phải dịch chuyển O(n). Vì vậy cấu trúc tĩnh phù hợp khi chi phí xây lại hoặc cập nhật theo batch là chấp nhận được.

## 4. Cấu trúc động: tối ưu cho cập nhật

Cấu trúc động được thiết kế để thêm, xóa hoặc cập nhật mà không phải xây lại toàn bộ dữ liệu.

Một số lựa chọn:
- Dynamic array: thêm cuối O(1) khấu hao; chèn/xóa giữa O(n).
- Linked list: chèn/xóa O(1) khi đã có node hoặc vị trí; tìm node vẫn O(n).
- Hash table: lookup/insert/delete O(1) kỳ vọng, không giữ thứ tự khóa.
- Balanced BST: tìm/chèn/xóa O(log n), duy trì thứ tự.
- Heap: thêm và lấy phần tử ưu tiên O(log n), xem phần tử ưu tiên nhất O(1).

Không nên chỉ nhìn độ phức tạp của một thao tác. Ví dụ linked list có chèn O(1) khi đã có node, nhưng nếu mỗi lần phải tìm vị trí theo khóa thì tổng chi phí vẫn O(n).

## 5. Tĩnh/động là thuộc tính workload, không phải tên kiểu dữ liệu

Một mảng có thể được dùng cho dữ liệu tĩnh hoặc động. Mảng cố định kích thước có thể chứa dữ liệu cập nhật tại các vị trí; dynamic array có thể tăng capacity khi append. Ngược lại, một cây cân bằng có thể được xây một lần rồi chỉ truy vấn, dù bản thân cấu trúc hỗ trợ cập nhật động.

Cần phân biệt:
- **Workload tĩnh:** tập dữ liệu không đổi hoặc thay đổi rất ít.
- **Workload động:** tập dữ liệu thường xuyên thay đổi.
- **Static array:** vùng chứa có kích thước cố định hoặc không tự mở rộng.
- **Dynamic array:** vùng chứa có khả năng thay đổi capacity.

Không suy ra workload chỉ từ tên container. Hãy xét tần suất cập nhật thực tế và chi phí xây lại.

## 6. Dữ liệu dày và dữ liệu thưa

Giả sử có một miền gồm U vị trí có thể có, nhưng chỉ N vị trí đang chứa phần tử.

- **Dày (dense):** N gần U; phần lớn vị trí có dữ liệu.
- **Thưa (sparse):** N nhỏ hơn U rất nhiều; phần lớn vị trí vắng mặt.

Mật độ có thể mô tả bằng:

\[
density=\frac{N}{U}.
\]

Nếu density gần 1, mảng liên tục thường hợp lý. Nếu density rất nhỏ và U lớn, cấp phát đủ U ô có thể lãng phí; hash map, sparse set hoặc danh sách các cặp chỉ số–giá trị có thể phù hợp hơn.

Ngưỡng “dày” hay “thưa” không cố định. Nó phụ thuộc kích thước mỗi giá trị, kích thước chỉ số, overhead của container, cache và thao tác cần thực hiện.

## 7. Biểu diễn dày: mảng liên tục

Mảng dày lưu mọi vị trí trong một vùng nhớ liên tục. Với chỉ số i, địa chỉ phần tử được tính trực tiếp từ base address và offset, nên truy cập chỉ số O(1).

Ưu điểm:
- Truy cập theo index O(1).
- Duyệt tuần tự có locality tốt.
- Ít metadata trên mỗi phần tử.
- Phù hợp cho vector, ma trận dày, bảng nhỏ có miền gần đầy.

Nhược điểm:
- Cần cấp phát theo toàn bộ kích thước miền.
- Nếu miền lớn nhưng ít phần tử được dùng, bộ nhớ bị lãng phí.
- Chèn/xóa giữa mảng cần dịch chuyển phần tử.
- Mở rộng dynamic array có thể cần cấp phát vùng mới và sao chép.

Với ma trận m × n, dense storage cần O(mn) ô dù phần lớn giá trị bằng 0.

## 8. Biểu diễn thưa: chỉ lưu phần tử đang tồn tại

Sparse representation chỉ lưu N phần tử thực tế cùng metadata xác định vị trí. Một số dạng thường gặp:

- Hash map: ánh xạ key hoặc coordinate tới value.
- Danh sách cặp (index, value): gọn khi chỉ cần duyệt.
- Sparse set: dùng dense array và sparse index cho miền khóa hữu hạn.
- COO/CSR/CSC: lưu ma trận thưa theo tọa độ, hàng hoặc cột.
- Adjacency list: lưu các cạnh thực sự có trong đồ thị.

Ví dụ miền ID từ 0 đến một tỷ nhưng chỉ có vài nghìn ID hoạt động. Một mảng một tỷ phần tử là không hợp lý; hash map hoặc danh sách ID đang hoạt động phù hợp hơn.

Sparse representation thường giảm bộ nhớ theo số phần tử có mặt, nhưng thêm chi phí chỉ số, con trỏ hoặc hash metadata. Nếu dữ liệu trở nên gần dense, biểu diễn sparse có thể tốn hơn mảng.

## 9. Dense hay sparse trong đồ thị?

Đồ thị có V đỉnh và E cạnh. Hai cách biểu diễn cơ bản:

**Adjacency matrix** dùng ma trận V × V:
- Bộ nhớ O(V²).
- Kiểm tra có cạnh (u,v) trong O(1).
- Duyệt hàng xóm của u cần O(V).

**Adjacency list** lưu danh sách hàng xóm của từng đỉnh:
- Bộ nhớ O(V+E) với đồ thị không hướng (mỗi cạnh thường xuất hiện hai lần trong danh sách).
- Duyệt hàng xóm của u tốn O(degree(u)).
- Kiểm tra một cạnh có thể O(degree(u)) nếu không có chỉ mục phụ.

| Đặc điểm | Adjacency matrix | Adjacency list |
| --- | --- | --- |
| Đồ thị dày | Thường phù hợp | Có thể vẫn dùng |
| Đồ thị thưa | Lãng phí O(V²) | Thường phù hợp |
| Kiểm tra cạnh | O(1) | O(degree(u)) thường gặp |
| Duyệt hàng xóm | O(V) | O(degree(u)) |
| Bộ nhớ | O(V²) | O(V+E) |

Với đồ thị có hướng, mỗi cạnh lưu trong danh sách của đỉnh nguồn; với đồ thị vô hướng, cần lưu cả hai chiều nếu dùng adjacency list thông thường.

## 10. Có thứ tự và không duy trì thứ tự

Dữ liệu **có thứ tự (ordered)** được lưu hoặc truy vấn theo một quan hệ thứ tự xác định, thường là thứ tự tăng dần của khóa. Dữ liệu **không duy trì thứ tự (unordered)** không cam kết thứ tự duyệt theo khóa.

Từ “ngẫu nhiên” trong đề bài cần được hiểu theo nghĩa dữ liệu không được duy trì theo thứ tự khóa. Nó không đồng nghĩa với random access, cũng không có nghĩa các khóa phải tuân theo phân phối xác suất ngẫu nhiên.

Ordered structures hữu ích khi cần:
- Min/max.
- Predecessor/successor.
- Range query.
- Duyệt theo thứ tự.
- Lấy top-k theo khóa hoặc thời gian.

Unordered structures hữu ích khi:
- Chủ yếu cần membership hoặc lookup theo khóa.
- Không cần duyệt theo thứ tự.
- Muốn tối ưu lookup kỳ vọng hoặc append.

## 11. Hash table và balanced BST: không thứ tự so với có thứ tự

Hash table dùng hàm băm để ánh xạ khóa tới bucket. Nó thường hỗ trợ lookup, insert và delete O(1) kỳ vọng, nhưng không duy trì thứ tự khóa. Worst case có thể O(n) khi hash phân bố xấu hoặc va chạm bất lợi.

Balanced BST như AVL hoặc Red-Black Tree duy trì thứ tự giữa các khóa:
- Search, insert, delete O(log n).
- Min/max O(log n) hoặc O(1) nếu giữ con trỏ cực trị.
- Range query O(log n + r), với r là số kết quả.

| Nhu cầu | Hash table | Balanced BST |
| --- | --- | --- |
| Lookup theo khóa | O(1) kỳ vọng | O(log n) |
| Thêm/xóa | O(1) kỳ vọng | O(log n) |
| Duyệt tăng dần | Không đảm bảo | Có |
| Predecessor/successor | Không tự nhiên | O(log n) |
| Range query | Cần quét hoặc index phụ | O(log n + r) |
| Worst-case lookup | Có thể O(n) | O(log n) nếu cây luôn cân bằng |

Nếu chỉ cần ánh xạ ID sang bản ghi, hash table thường phù hợp. Nếu cần truy vấn tất cả khóa trong một khoảng, balanced BST hoặc sorted index phù hợp hơn.

## 12. Mảng đã sắp xếp: lựa chọn tốt cho dữ liệu tĩnh có thứ tự

Mảng đã sắp xếp giữ các khóa theo thứ tự tăng dần. Binary search tìm khóa trong O(log n), min/max ở hai đầu O(1), và range query có thể định vị hai biên rồi duyệt r kết quả trong O(log n + r).

Nhược điểm là chèn/xóa giữa mảng cần dịch chuyển O(n) phần tử. Vì vậy nó phù hợp khi:
- Dữ liệu chủ yếu đọc.
- Cập nhật có thể gom thành batch.
- Cần duyệt tuần tự hoặc range scan nhanh.
- Bộ nhớ liên tục và cache locality có lợi.

~~~python
from bisect import bisect_left


class StaticSortedIndex:
    def __init__(self, pairs):
        # Mỗi pair là (key, value); key phải duy nhất.
        ordered = sorted(pairs, key=lambda pair: pair[0])
        keys = [key for key, _ in ordered]
        if len(keys) != len(set(keys)):
            raise ValueError("Key phải duy nhất")

        self.keys = tuple(keys)
        self.values = tuple(value for _, value in ordered)

    def get(self, key, default=None):
        index = bisect_left(self.keys, key)
        if index == len(self.keys) or self.keys[index] != key:
            return default
        return self.values[index]

    def range_items(self, low, high):
        start = bisect_left(self.keys, low)
        end = bisect_left(self.keys, high)
        return list(zip(self.keys[start:end], self.values[start:end]))


catalog = StaticSortedIndex([
    ("A12", "Keyboard"),
    ("B04", "Mouse"),
    ("C20", "Monitor"),
])
assert catalog.get("B04") == "Mouse"
assert catalog.get("Z99") is None
~~~

Ví dụ cố định dữ liệu sau khi xây dựng. Nếu cần cập nhật thường xuyên, phải tạo index mới hoặc dùng cấu trúc hỗ trợ mutation hiệu quả hơn.

## 13. Dynamic array và linked list: cập nhật theo vị trí

Dynamic array lưu phần tử liên tục và dành capacity lớn hơn size hiện tại. Append thường O(1) khấu hao; khi hết capacity, cần cấp phát và sao chép O(n). Truy cập theo index O(1), nhưng chèn/xóa giữa O(n).

Linked list lưu node riêng lẻ với liên kết next (và có thể prev):
- Chèn/xóa O(1) nếu đã có node hoặc vị trí liên kết.
- Tìm phần tử theo index hoặc khóa O(n).
- Bộ nhớ có thêm pointer và allocation overhead.
- Locality thường kém hơn array do node phân tán.

| Thao tác | Dynamic array | Linked list |
| --- | --- | --- |
| Truy cập index i | O(1) | O(n) |
| Append cuối | O(1) khấu hao | O(1) nếu giữ tail |
| Chèn/xóa đầu | O(n) với array thường | O(1) |
| Chèn/xóa sau node đã biết | O(n) do dịch chuyển | O(1) |
| Duyệt tuần tự | Cache locality tốt | Theo pointer |
| Bộ nhớ phụ | Capacity chưa dùng | Pointer/node overhead |

Chọn theo vị trí cập nhật và cách truy cập, không chỉ theo việc “có thêm/xóa hay không”.

## 14. Heap: có ưu tiên nhưng không phải cấu trúc sắp xếp toàn phần

Heap là lựa chọn khi cần truy xuất phần tử ưu tiên nhất, ví dụ task có deadline sớm nhất hoặc phần tử có priority nhỏ nhất.

Với binary min-heap:
- Xem min ở root: O(1).
- Insert: O(log n).
- Extract-min: O(log n).
- Build heap từ n phần tử: O(n).
- Tìm một khóa tùy ý: O(n) nếu không có index phụ.

Heap duy trì quan hệ cha–con, không duy trì thứ tự toàn phần giữa mọi phần tử. Vì vậy không thể dùng heap thay balanced BST nếu cần range query hoặc predecessor/successor.

Heap phù hợp với priority queue động; nếu chỉ cần lấy min liên tục từ dữ liệu tĩnh đã sắp xếp, mảng đã sắp xếp có thể đơn giản hơn.

## 15. Bảng quyết định theo ba trục

| Workload | Mật độ | Cần thứ tự? | Cấu trúc nên cân nhắc |
| --- | --- | --- | --- |
| Tĩnh, đọc nhiều | Dày | Không | Mảng/array hoặc hash index được build trước |
| Tĩnh, đọc nhiều | Dày | Có | Mảng đã sắp xếp |
| Tĩnh, đọc nhiều | Thưa | Có | Sorted list of entries, sparse index, CSR/CSC |
| Tĩnh, đọc nhiều | Thưa | Không | Hash map hoặc compact key-value array |
| Động, cập nhật cuối | Dày | Không | Dynamic array |
| Động, chèn/xóa tại node đã biết | Bất kỳ | Không | Linked list hoặc intrusive list |
| Động, lookup theo khóa | Thưa | Không | Hash table |
| Động, range query | Bất kỳ | Có | Balanced BST hoặc ordered index |
| Động, lấy ưu tiên liên tục | Bất kỳ | Theo priority | Heap/priority queue |
| Đồ thị lớn ít cạnh | Thưa | Không | Adjacency list |
| Đồ thị nhỏ nhiều cạnh | Dày | Không | Adjacency matrix |

Bảng chỉ là điểm bắt đầu. Kích thước dữ liệu, phân bố khóa, tỷ lệ đọc/ghi, cache, concurrency và API cụ thể có thể làm lựa chọn thay đổi.

## 16. Độ phức tạp chưa đủ: locality, allocation và overhead

Hai cấu trúc có cùng Big-O có thể có hiệu năng thực tế rất khác.

Mảng thường có locality tốt vì phần tử nằm liên tục. CPU cache có thể nạp trước các phần tử kế tiếp khi duyệt tuần tự. Linked list có thể phải đi theo pointer tới các node nằm rải rác, gây cache miss.

Hash table có lookup kỳ vọng O(1), nhưng cần tính:
- Load factor và số lần resize.
- Hash computation.
- Collision handling.
- Bucket metadata và unused capacity.
- Cache misses khi truy cập bucket.

Tree có O(log n) nhưng mỗi bước có thể là pointer traversal và branch. Một sorted array có O(log n) binary search nhưng locality và footprint có thể tốt hơn với dữ liệu vừa cache.

Hãy đo cả latency, throughput, memory footprint và chi phí cập nhật; Big-O là công cụ loại trừ và định hướng, không phải benchmark.

## 17. Thay đổi workload và chuyển đổi cấu trúc

Một hệ thống có thể bắt đầu tĩnh rồi trở thành động, hoặc dữ liệu thưa dần trở nên dày. Không nhất thiết phải giữ một định dạng duy nhất suốt vòng đời.

Ví dụ:
- Nạp dữ liệu vào COO, sau đó chuyển CSR để chạy nhiều phép A×x.
- Xây mảng đã sắp xếp từ batch, rồi thay bằng balanced tree khi cần cập nhật thường xuyên.
- Dùng hash map cho dữ liệu thưa; nếu miền nhỏ và mật độ tăng cao, cân nhắc chuyển sang array/bitset.
- Giữ heap cho lịch công việc, nhưng dùng map phụ để tìm task theo ID.

Chuyển đổi có chi phí xây dựng và cần thời điểm nhất quán. Nếu hệ thống vẫn phục vụ truy vấn trong lúc chuyển, có thể cần snapshot, copy-on-write hoặc cơ chế publish phiên bản mới sau khi xây xong.

## 18. Ví dụ: chọn cấu trúc cho ba bài toán

**Bảng tra cứu mã sản phẩm theo batch**
- Dữ liệu được nạp mỗi đêm, ban ngày chủ yếu đọc.
- Cần tìm theo mã và duyệt theo thứ tự.
- Sorted array phù hợp nếu range scan quan trọng; hash map phù hợp nếu chỉ lookup chính xác.

**Giỏ hàng đang thay đổi**
- Người dùng thêm/xóa sản phẩm liên tục.
- Cần tra số lượng theo product ID.
- Hash map phù hợp cho lookup/update theo khóa; nếu cần thứ tự hiển thị, có thể giữ thêm danh sách ID hoặc sắp xếp khi render.

**Đồ thị quan hệ có hàng triệu đỉnh nhưng ít cạnh**
- Miền đỉnh lớn, số cạnh trên mỗi đỉnh nhỏ.
- Adjacency list tiết kiệm bộ nhớ và duyệt hàng xóm theo degree.
- Adjacency matrix chỉ phù hợp nếu đồ thị đủ dày hoặc cần kiểm tra cạnh O(1) với miền nhỏ.

Mỗi bài toán có thể dùng nhiều cấu trúc cùng lúc. Một cấu trúc chính lưu dữ liệu, cấu trúc phụ làm index cho thao tác thường xuyên.

## 19. Lỗi thường gặp khi lựa chọn

| Sai lầm | Hậu quả | Cách tránh |
| --- | --- | --- |
| Đồng nhất workload tĩnh với static array | Bỏ qua khả năng dùng tree/hash cho dữ liệu đọc-only | Phân biệt workload và container |
| Dùng mảng theo toàn bộ miền dù dữ liệu thưa | Lãng phí bộ nhớ | Tính N/U và metadata |
| Dùng sparse structure cho dữ liệu gần dense | Pointer/index overhead lớn | Ước lượng memory crossover |
| Dùng hash table khi cần range query | Phải quét hoặc sort bổ sung | Chọn ordered index |
| Dùng linked list chỉ vì có insert/delete | Tìm vị trí vẫn O(n), locality kém | Xem vị trí cập nhật có được biết trước không |
| Dùng heap để tìm predecessor | Heap không duy trì thứ tự toàn phần | Dùng balanced BST hoặc sorted index |
| Chỉ nhìn Big-O | Bỏ qua cache, allocation và resize | Benchmark workload đại diện |
| Không tính chi phí chuyển đổi | Rebuild gây latency hoặc memory spike | Lập kế hoạch batch/snapshot |
| Hiểu “ngẫu nhiên” là random access | Chọn sai tiêu chí | Phân biệt unordered, random distribution và random access |

## 20. Quy trình thiết kế và câu hỏi tự kiểm tra

### Quy trình chọn

1. **Mô tả workload:** liệt kê lookup, scan, insert, delete, update, range và priority operations.
2. **Đánh giá tính động:** dữ liệu có đổi từng thao tác, theo batch hay hầu như bất biến?
3. **Đo mật độ:** xác định miền U, số phần tử N và tỷ lệ N/U.
4. **Xác định yêu cầu thứ tự:** có cần min/max, predecessor, successor, range scan hoặc ordered iteration không?
5. **Chọn ứng viên:** array, dynamic array, linked list, hash table, balanced tree, heap, sparse representation hoặc graph representation.
6. **So sánh chi phí:** thời gian trung bình/worst-case, bộ nhớ, khởi tạo, resize và cập nhật.
7. **Xét locality:** dữ liệu liên tục hay pointer-heavy; có vừa cache không?
8. **Xem xét kết hợp:** dùng cấu trúc chính và index phụ nếu workload có nhiều kiểu truy vấn.
9. **Đo trên dữ liệu thật:** benchmark cả tỷ lệ thao tác, phân bố khóa và kích thước dữ liệu.
10. **Định kỳ đánh giá lại:** workload thay đổi có thể khiến cấu trúc từng phù hợp trở thành nút thắt.

### Câu hỏi tự kiểm tra

1. Dữ liệu tĩnh khác dữ liệu động ở đặc điểm workload nào?
2. Vì sao workload tĩnh có thể hưởng lợi từ mảng đã sắp xếp?
3. Mật độ N/U giúp quyết định dense hay sparse như thế nào?
4. Vì sao sparse representation có thể tốn hơn dense khi dữ liệu gần đầy?
5. Adjacency matrix và adjacency list khác nhau về bộ nhớ và thao tác nào?
6. Hash table có ưu thế gì so với balanced BST khi chỉ lookup theo khóa?
7. Balanced BST cung cấp truy vấn nào mà hash table không tự nhiên hỗ trợ?
8. Vì sao linked list chèn O(1) nhưng tìm theo khóa vẫn O(n)?
9. Heap duy trì bất biến nào và không hỗ trợ tốt loại truy vấn nào?
10. “Không duy trì thứ tự” khác random access ra sao?
11. Vì sao Big-O chưa đủ để dự đoán latency thực tế?
12. Khi nào nên dùng nhiều cấu trúc dữ liệu kết hợp?
13. Chi phí chuyển đổi từ COO sang CSR cần được tính vào workload thế nào?
14. Nếu tỷ lệ đọc/ghi thay đổi, khi nào nên xem xét thiết kế lại cấu trúc?

**Ghi nhớ:** Hãy chọn cấu trúc theo workload. Tĩnh/động mô tả tần suất thay đổi; dày/thưa mô tả số phần tử thực tế so với miền có thể có; có thứ tự/không duy trì thứ tự mô tả khả năng truy vấn và duyệt theo khóa. Mảng liên tục phù hợp dữ liệu dày và truy cập index; sparse representation tiết kiệm khi phần tử thưa; hash table phù hợp lookup không cần thứ tự; balanced BST phù hợp range query; heap phù hợp truy xuất theo ưu tiên. Luôn tính cả độ phức tạp, bộ nhớ, locality và chi phí cập nhật trên workload thực tế.

